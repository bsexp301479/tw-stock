"""第 192 輪測試：歷年股利句子、虧損的本益比、掛牌後沒有除權息的殖利率、最新一季虧損、投信買超已中斷；
下拉不算輸入、排行網址帶篩選、排行不等選股檔、排行標題、套用預設清掉篩選字。用法：python3 tests/test_iter192.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402

APP, STK = ((ROOT / "site" / f).read_text() for f in ("app.js", "stock.js"))
_node, _grab = T52._node, T52._grab


def _line(src, head):
    return next(ln for ln in src.splitlines() if ln.startswith(head))


def check_sub(stk=STK):
    """A192-2、A192-3：近 4 季 EPS ≤ 0 才寫原因；近 365 天有除權息、官方殖利率 0、ETF 都不加說明。"""
    o = _node("const App = { latest: { date: '2026-12-24' } }, md = d => d.slice(5);\n" + _grab(stk, "dvYear") + "\nconst f = (fund, F, data, E, cap, capSub = '') => {\n"
              + "\n".join(_line(stk, h) for h in ("  const fundSub = ", "  const peNo = ", "  const dyMk = ")) + "\n return [fundSub(fund.pe, true, peNo), fundSub(fund.pb, false), dyMk]; };\n"
              "const d = '2026-12-24', dv = [{ d: '2025-12-25' }], old = [{ d: '2025-12-24' }];\n"
              "console.log(JSON.stringify([f({ date: d }, { e4: -0.6 }, {}), f({ date: d }, { e4: 0 }, {}), f({ date: d }, { e4: 0.01 }, {}), f({ date: d }, { e4: null }, {}), f({ date: d }, null, {}), f({ date: d, pe: 5, pb: 1 }, { e4: -1 }, {}),"
              " f({ dy: 5 }, null, { co: { l: '2026-10-30' } }), f({ dy: 5 }, null, { co: { l: '1992-02-17' }, dv: old }), f({ dy: 5 }, null, { dv }), f({ dy: 0 }, null, {}), f({ dy: 5 }, null, {}, {}), f({ dy: 5 }, null, { dyk: '含配股' })]));")
    N, U, T = "近 4 季 EPS ≤ 0，官方不計算；資料 12-24", "官方未提供；資料 12-24", "沒有除權息；官方用最近一個所屬年度的股利，可能還沒除息"
    V = "官方未提供"                                                     # 第 240 輪 R1314：沒有日期（官方完全沒有資料）也寫原因
    return o is None or o == [[N, U, ""], [N, U, ""], [U, U, ""], [U, U, ""], [U, U, ""], ["資料 12-24"] * 2 + [""],
                              [V, V, "掛牌後" + T], [V, V, "近一年" + T], [V, V, ""], [V, V, ""], [V, V, ""], [V, V, "含配股"]]


def check_eps(stk=STK):
    ln = next(x for x in stk.splitlines() if x.startswith("    ${finUp ? "))
    o = _node("const finUp = true, fmt = (v, n) => v.toFixed(n);\n" + _grab(stk, "qName") + "\nconst f = e => { const F = { e4: 2.4, e4p: 0.56, q: [[202602, 1], [202603, e]] }; return `" + ln.strip() + "`; };\nconsole.log(JSON.stringify([-0.07, 0, 0.01, null].map(f)));")
    return o is None or (all(f"但最新一季（2026 Q3）EPS {v} 元，近 4 季的獲利來自之前幾季。" in x and "是否已經轉弱" not in x for x, v in zip(o, ("-0.07", "0.00")))
                         and all("請看下方季報卡的單季 EPS 是否已經轉弱。" in x and "最新一季" not in x for x in o[2:]))


def check_tag(app=APP):
    o = _node("const md = d => d;\n" + _grab(app, "HL_KINDS") + "\n" + _grab(app, "hlTag") + "\nconsole.log(JSON.stringify([-1, 0, 1, null].map(t5 => hlTag(['t5', '12/22'], { t5, hl: [] }).includes('已中斷'))));")
    return (o is None or o == [True, True, False, False]) and "或投信最新 5 日合計已不是買超（或金額接近 0）；" in _grab(app, "renderHl")


def check_typed(app=APP):
    """B192-1：只有打字算「還沒存的輸入」。"""
    m = re.search(r"document\.addEventListener\('input', (e => \{.*?\}), true\);", app)
    o = _node("const App = {}, f = " + m[1] + ";\nconst t = (sel, id) => { App.typed = false; f({ target: { id, closest: () => ({}), matches: s => s.split(', ').includes(sel) } }); return App.typed; };\n"
              "console.log(JSON.stringify([t('select'), t('.scr-c input'), t('input', 'cmpQ'), t('input', 'scrQ'), t('input')]));")
    return o is None or o == [False, False, False, True, True]


def check_rank(app=APP):
    """B192-2～4：執行 renderRank 開頭到標題為止。"""
    r = _grab(app, "renderRank")
    head = r[:r.index("  const field = ")]
    o = _node(_grab(app, "RANKS") + r"""
let LS = {}, load = 0, hist = []; const App = {}, document = {}, location = {}, loadScreen = async () => { load++; return {}; };
const localStore = (k, d, v) => v === undefined ? LS[k] ?? d : void (LS[k] = v), history = { state: null, replaceState: (a, b, u) => { hist.push(u); location.hash = u; } };
""" + head + r"""  return [by, mkt, span, minTv, unit]; }
const go = async (arg, ls, k) => { LS = { ...ls }; load = 0; hist = []; history.state = k ? { k } : null; location.hash = '#/rank' + (arg ? '/' + arg : ''); return [await renderRank(arg), location.hash, load, document.title.split('｜')[0], hist.length]; };
(async () => console.log(JSON.stringify([await go('f+?m=TPEx&d=5&tv=5', {}), await go('f+', { mkt: 'TWSE', rspan: '5' }), await go('f+', { mkt: 'TWSE', rspan: '5' }, 7), await go('f+?m=x&d=9&tv=2', { mkt: 'TPEx' }),
  await go('m+?u=lot', { rspan: '5' }), await go('ry', {}), await go(undefined, { rtv: '0' }, 7), await go('zz', {})])))();
""")
    return o is None or o == [[["f+", "TPEx", "5", "5", "amt"], "#/rank/f+?m=TPEx&d=5&tv=5", 0, "外資買超排行", 0], [["f+", "TWSE", "5", "0.5", "amt"], "#/rank/f+?m=TWSE&d=5", 0, "外資買超排行", 1],
                              [["f+", "all", "1", "0.5", "amt"], "#/rank/f+", 0, "外資買超排行", 0], [["f+", "all", "1", "0.5", "amt"], "#/rank/f+", 0, "外資買超排行", 1],
                              [["m+", "all", "1", "0.5", "lot"], "#/rank/m+?u=lot", 1, o[4][3], 0], [["ry", "all", "1", "0.5", "amt"], "#/rank/ry", 1, o[5][3], 0],
                              [["ry", "all", "1", "0", "amt"], "#/rank/ry?tv=0", 1, o[5][3], 1], [["ry", "all", "1", "0.5", "amt"], "#/rank/ry", 1, o[5][3], 1]] and "(S || !src ? '量比、創新高" in r


def check_link(app=APP):
    """QA192-1、4：按目前這一種不換網址；整段被編碼的排行網址還原，選股的不動。"""
    ln = _line(app, "  if (/^#\\/rank\\/(?!screen|hl)")
    o = _node("const history = { state: null, replaceState: (a, b, u) => { location.hash = u; } }, location = {}; const f = h => { location.hash = h;\n" + ln + "\n return location.hash; };\n"
              "console.log(JSON.stringify(['#/rank/f+%3Fm%3DTPEx%26d%3D5', '#/rank/f+?m=TPEx%26tv=5', '#/rank/f+?m=TPEx', '#/rank/screen?gp=a%26b', '#/rank/n+'].map(f)));")
    return (o is None or o == ["#/rank/f+?m=TPEx&d=5", "#/rank/f+?m=TPEx&tv=5", "#/rank/f+?m=TPEx", "#/rank/screen?gp=a%26b", "#/rank/n+"]) and "if (b.dataset.rk !== by) location.hash = '#/rank/' + b.dataset.rk;" in app


def check_preset(app=APP):
    r = _grab(app, "renderScreen")
    return all("fq = ''" in r[r.index(a):r.index(a) + 420] for a in ("querySelectorAll('[data-ps]')", "querySelectorAll('[data-rc]')"))


def test_all():
    for f in (check_sub, check_eps, check_tag, check_typed, check_rank, check_link, check_preset):
        assert f(), f.__name__


def test_contrast():
    for name, f, src, a, b in [("沒寫虧損", check_sub, STK, "no || '官方未提供'", "'官方未提供'"), ("0 不算", check_sub, STK, "F.e4 <= 0 ? '近", "F.e4 < 0 ? '近"), ("ETF 也寫", check_sub, STK, "(!E && fund.dy > 0", "(fund.dy > 0"),
                               ("轉弱照舊", check_eps, STK, "F.q.at(-1)[1] <= 0 ?", "false ?"), ("沒有值也中斷", check_tag, APP, "s.t5 != null && s.t5 <= 0", "s.t5 <= 0"), ("下拉算輸入", check_typed, APP, "'select, .scr-c input'", "'.scr-c input'"),
                               ("返回不照網址", check_rank, APP, "if (q || arg && history.state?.k)", "if (q)"), ("一律等選股檔", check_rank, APP, "[4] ? await loadScreen() : null", "[4] ? await loadScreen() : await loadScreen()"),
                               ("標題不分", check_rank, APP, "[1] + '排行｜", "[0] + '排行｜"), ("選股也還原", check_link, APP, "(?!screen|hl).*%26", ".*%26"), ("篩選字留著", check_preset, APP, "() => { fq = ''; fOn = false; st = ", "() => { st = ")]:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
