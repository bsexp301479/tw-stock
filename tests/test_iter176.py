"""第 176 輪測試（U173-B1～B4）：網頁開著時重新匯出，不把新資料和舊的 latest.json 一起顯示；只有一個市場有行情時先不匯出；
資料日不是今天時「今天」改寫日期；1 月初的「今年以來」改寫年份。不連網、不連資料庫、不執行真的 collect／export。"""
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.dont_write_bytecode = True
import test_iter03 as t3  # noqa: E402
import test_iter56 as T56  # noqa: E402
from test_iter61 import WORDS  # noqa: E402
from twstock.collectors import catchup  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, CAT, HEA, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "twstock/collectors/catchup.py", "twstock/health.py", "README.md"))
_grab, _node, D, T = T56._grab, T56._node, t3.D, t3.T

# ─── U173-B1（R1050～R1053）：checkNew ───
ENV = r"""
const out = {}, box = { q: '' }, scrollAt = { k1: 500 }; let store = {}, blocked = false, loads = 0, bars = 0, F = null, gets = 0, G = null;
const sessionStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { if (blocked) throw 1; store[k] = v; } }, location = { reload: () => { loads++; } };
const $ = () => ({ value: box.q }), renderStatus = () => { bars++; }, H = (lm, date) => ({ get: k => k === 'last-modified' ? lm : k === 'date' ? date : null });
const getJSON = async u => { gets++; if (!F) throw new Error('x'); await checkNew(u, F, H(G, null), 3); return F; };
const LT = (d, x) => ({ date: d, flow_date: d, updated_at: d, status: { exported_at: x }, holdings: { E: { d: '2026-12-23' } } });
const OLD = LT('2026-12-24', 'a'), LMO = 'Thu, 24 Dec 2026 10:00:00 GMT', LMN = 'Mon, 28 Dec 2026 12:00:00 GMT', AT = 'Mon, 28 Dec 2026 09:00:00 GMT';
let App;
const px = d => ({ prices: { d: ['2026-12-20', d] } });
// 開好網頁（latest = OLD）後讀一個檔；回傳 [結果, 重新載入次數, 重讀 latest 次數]：結果 ok 可以顯示、1 更新中、2 要重新整理、load 重新載入中
const go = async (url, d, lm, o = {}) => {
  App = { nav: 3, slow: 1, reAt: 0, latest: null }; loads = gets = 0; F = o.F === undefined ? OLD : o.F; G = o.g || null; box.q = o.q || ''; blocked = !!o.blocked;
  await checkNew('data/latest.json', OLD, H(o.nolm ? null : LMO, AT), 3); App.latest = OLD; Object.assign(App, o.App);
  const r = await Promise.race([checkNew(url, d, H(lm, null), 3).then(() => 'ok', e => e.stale), new Promise(r => setTimeout(() => r('load'), 20))]);
  return [r, loads, gets];
};
"""


def check_new(app=APP):
    js = "\n".join(_grab(app, n) for n in ("newKey", "checkNew", "reloadKeep")) + "\n" + re.search(r"^const reloadSave = .*$", app, re.M)[0] + "\n" + ENV + r"""(async () => {
  const S = 'data/stocks/A.json', N = LT('2026-12-28', 'b'), n = px('2026-12-28'), same = LT('2026-12-24', 'b');
  out.same = [await go(S, px('2026-12-24'), LMO), await go(S, px('2026-10-01'), LMO)];                                          // 沒有更新；沒有最新行情的股票日期較舊
  out.new_ = [await go(S, n, LMN, { F: N }), await go(S, n, null, { F: N, nolm: 1 }), await go(S, px('2026-10-01'), LMN, { F: N })];
  out.kinds = []; for (const [u, d] of [['data/ix.json', { d: ['2026-12-28'] }], ['data/screen.json', { d: '2026-12-28' }], ['data/etfs/E.json', { code: 'E', sum: { d: '2026-12-24' } }], ['data/etfp/E.json', n]]) out.kinds.push((await go(u, d, null, { F: N }))[0]);
  out.copy = [await go(S, px('2026-12-24'), LMN, { g: LMN }), await go(S, px('2026-12-24'), LMN, { g: LMO }), await go(S, n, LMN, { g: LMN })];   // QA176-1：整份重新複製（latest 也一樣新、內容相同）照常顯示；latest 還是舊的、資料日比較晚照擋
  out.etf = await go('data/etfs/E.json', { code: 'E', sum: { d: '2026-12-23' } }, LMO);
  out.day = [await go(S, px('2026-12-24'), LMN, { F: same }), await go(S, px('2026-12-24'), null, { F: same, nolm: 1, App: { readAt: 0 } }), await go(S, px('2026-12-24'), null, { F: same, nolm: 1 })];   // 同一天重新匯出
  out.mid = [await go(S, n, LMN), await go(S, n, LMN, { F: null }), await go(S, px('2026-12-24'), LMN), await go(S, px('2026-12-24'), 'Mon, 28 Dec 2026 08:00:00 GMT')];     // 匯出中、latest 讀不到、同一天匯出中、開頁前就比較新（例如複製過的檔）
  out.keep = []; for (const o of [{ App: { typed: true } }, { App: { slow: undefined } }, { App: { redraw: 3 } }, { q: '23' }, { blocked: 1 }, { App: { reAt: Date.now() - 60000 } }, { App: { nav: 4 } }]) { const r = await go(S, n, LMN, { F: N, ...o }); out.keep.push(r.slice(0, 2)); }
  store = {}; await go(S, n, LMN, { F: N }); const s = JSON.parse(store['tw.re']); out.save = [Date.now() - s[0] < 5000, s[1], App.newDate, bars > 0];
  console.log(JSON.stringify(out)); process.exit(0); })().catch(() => { console.log('"ERR"'); process.exit(0); });"""
    o = _node(js)
    return o is None or o != "ERR" and o["same"] == [["ok", 0, 0]] * 2 and o["new_"] == [["load", 1, 1]] * 3 and o["kinds"] == ["load"] * 4 and o["etf"] == ["ok", 0, 0] and o["copy"] == [["ok", 0, 1], [1, 0, 1], [1, 0, 1]] \
        and o["day"] == [["load", 1, 1], ["load", 1, 1], ["ok", 0, 0]] and o["mid"] == [[1, 0, 1], [1, 0, 1], [1, 0, 1], ["ok", 0, 1]] and o["keep"] == [[2, 0]] * 7 \
        and o["save"] == [True, {"k1": 500}, "2026-12-28", True]


def check_back(app=APP):
    """重新載入後放回捲動位置，只放一次；自動重新載入的時間留著；內容壞掉當作沒有。"""
    o = _node("let store = { 'tw.re': '[123,{\"k1\":500}]' }; const sessionStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } }, App = {}, scrollAt = {}, out = [], document = { documentElement: { style: {} } }, addEventListener = () => {};\n" + _grab(app, "reloadBack")
              + "\nreloadBack(); out.push({ ...scrollAt }, App.reAt, store['tw.re']); store = { 'tw.re': '{' }; reloadBack(); out.push(App.reAt); console.log(JSON.stringify(out));")
    return o is None or o == [{"k1": 500}, 123, "[123,{}]", 0]


def check_wire(app=APP):
    """每個檔都經過 readJSON 核對；兩種提示；持股、試算、篩選的輸入會改用提示；背景檢查也看匯出時間。"""
    rd, ini, chk = _grab(app, "readJSON"), _grab(app, "init"), _grab(app, "recheckLatest")
    o = _node("const md = d => d.slice(5).replace('-', '/'), esc = s => s, atHome = () => home, App = { newDate: '2026-12-28', typed: false }; let home = true;\n" + _grab(app, "failHTML") + "\n" + _grab(app, "staleHTML")
              + "\nconst a = [failHTML({ stale: 1, net: true }), failHTML({ stale: 2, net: true })]; home = false; App.typed = true; a.push(failHTML({ stale: 1 }), failHTML({ stale: 2 })); console.log(JSON.stringify(a));")
    return ("    const d = JSON.parse(s);\n    await checkNew(url, d, r.headers, nav);" in rd and app.count("await fetch(") == 1 and "if (newKey(fresh) !== App.key) App.newDate" in chk
            and ini.index("reloadBack();") < ini.index("App.latest = await getJSON") and "closest('[data-reload]')) reloadKeep();" in ini and "closest('#tlForm button')) App.typed = true;" in ini
            and "if (e.target.closest('#view') && e.target.id !== 'cmpQ' && !e.target.matches('select, .scr-c input')) App.typed = true;" in ini and "App.redraw = App.nav + 1;" in _grab(app, "redrawKeepScroll") and "location.reload());" not in app
            and (o is None or o != "ERR" and "正在更新" in o[0] and "twstock export" in o[0] and "data-retry" in o[0] and "資料日 12/28" in o[1] and "data-reload" in o[1] and "輸入" not in o[1]
                 and "twstock" not in o[2] and "還沒存的輸入會清掉" in o[3]))


# ─── U173-B2（R1054～R1056）───
def _one(src=CAT):
    ns = dict(catchup.__dict__)
    i = src.index("def one_sided(")
    exec(src[i:src.index("\n\n\n", i)], ns)
    return ns


def check_one(src=CAT):
    f, R = _one(src), t3.Row
    A, B, now = D(10, 30), D(11, 2), T(11, 2, 21, 30)
    snap = lambda tw, tp: {"prices.TWSE": {d: R(n) for d, n in tw.items()}, "prices.TPEx": {d: R(n) for d, n in tp.items()}}
    one, err = snap({A: 1, B: 1}, {A: 1, B: 0}), {("prices.TPEx", B): 1}
    with tempfile.TemporaryDirectory() as tmp:
        f["SITE_DATA_DIR"] = Path(tmp)
        c = lambda s, latest=A, e=(), t=now: f["one_sided"](s, latest, e, t)
        o = [c(one), c(snap({A: 1}, {A: 1, B: 1})), c(snap({A: 1, B: 1}, {A: 1, B: 1})), c(snap({A: 1}, {A: 1})), c(snap({}, {})), c(one, None), c(one, D(11, 5)),       # 兩邊都有、都沒有（休市）、空的、第一次收集、補較早的日子
             c(one, B, (), T(11, 3, 1, 0)), c(one, B, (), T(11, 3, 15, 0)), c(one, B, err, T(11, 4, 18, 0)), c(one, B, {"prices.TPEx": 1}, T(11, 4, 18, 0)), c(one, B, {("prices.TWSE", B): 1}, T(11, 4, 18, 0))]
        (Path(tmp) / "latest.json").write_text('{"date": "2026-11-02"}', encoding="utf-8")
        o.append(c(one))                                                                                         # 手動 export 過
    h, r = (B, "TWSE", "TPEx"), (B, "TPEx", "TWSE")
    return o == [h, r, None, None, None, h, None, h, None, h, h, None, None]


def _site(w, now, site):
    return t3.run_site(w, now, site)


def test_flow():
    """假的官方回應與資料庫跑完整流程：先不匯出 → 收到上櫃後自動匯出；官方一直沒有時隔天下午匯出；颱風假照舊；history 不受影響。"""
    HOLD = "⏸️  11/02 只有上市行情，還沒有上櫃行情：先不匯出"
    with tempfile.TemporaryDirectory() as tmp:
        w = t3.World(D(10, 30))
        w.publish(t3.FIRST_DAY, "dailyQuotes")
        rc, out, L = _site(w, T(11, 2, 21, 30), Path(tmp))
        assert rc == 0 and w.exports == 0 and L["date"] == "2026-10-30" and HOLD in out and "collect --catch-up，收到上櫃行情後會自動匯出" in out and "請執行 python3 -m twstock export" in out
        assert json.loads(w.runs[-1][2])["export_held"] == ["2026-11-02", "TPEx"] and "沒有新資料，不匯出" not in out
        rc, out, L = _site(w, T(11, 3, 1, 0), Path(tmp))                      # 半夜再跑：還是沒有，仍不匯出
        assert w.exports == 0 and HOLD in out
        w.published["dailyQuotes"].add(t3.FIRST_DAY)
        rc, out, L = _site(w, T(11, 3, 9, 0), Path(tmp))
        assert rc == 0 and w.exports == 1 and L["date"] == "2026-11-02" and "先不匯出" not in out
    with tempfile.TemporaryDirectory() as tmp:                                # 官方一直沒有（單一市場休市）：隔天 15:00 後匯出
        w = t3.World(D(10, 30))
        w.publish(t3.FIRST_DAY, "dailyQuotes")
        _site(w, T(11, 2, 21, 30), Path(tmp))
        rc, out, L = _site(w, T(11, 3, 15, 30), Path(tmp))
        assert w.exports == 1 and L["date"] == "2026-11-02" and "先不匯出" not in out
    with tempfile.TemporaryDirectory() as tmp:                                # 颱風假：兩個市場都沒有，照舊匯出休市日
        w = t3.World(D(10, 30))
        _site(w, T(10, 30, 22, 0), Path(tmp))
        rc, out, L = _site(w, T(11, 3, 9, 0), Path(tmp))
        assert w.exports == 1 and "判定為臨時休市" in out and "2026-11-02" in L["status"]["closed"]
    w = t3.World(D(10, 30))                                                   # --no-export：不寫這一行
    w.publish(t3.FIRST_DAY, "dailyQuotes")
    buf = io.StringIO()
    with t3.env(w), contextlib.redirect_stdout(buf):
        catchup.run(now=T(11, 2, 21, 30), no_export=True)
    assert "先不匯出" not in buf.getvalue() and "export_held" not in w.runs[-1][2]
    assert "export_all" not in SRC("twstock/collectors/history.py") and "one_sided" not in SRC("twstock/__main__.py") + SRC("twstock/export.py")


def check_state(src=HEA):
    """check 不把先不匯出當成匯出失敗；真的匯出失敗照舊。"""
    import types
    m = types.ModuleType("twstock.health_x")
    m.__package__, m.__file__ = "twstock", str(ROOT / "twstock/health.py")
    exec(compile(src, "health_x", "exec"), m.__dict__)
    row = lambda d: [(T(11, 2, 23).replace(tzinfo=None), 1, json.dumps(d), "catch-up", "abnormal", None)]
    cur = lambda rows: mock.Mock(execute=lambda *a: mock.Mock(fetchall=lambda: rows))
    a, b = m.load_state(cur(row({"export_held": ["2026-11-02", "TPEx"]}))), m.load_state(cur(row({})))
    return a["export_errors"] == [] and a["export_failed"] is True and len(b["export_errors"]) == 1


# ─── U173-B3、B4（R1057、R1058）───
def check_day(app=APP, stk=STK):
    J = lambda x: json.dumps(x, ensure_ascii=False)
    L = {"date": "2026-12-31", "flow_date": "2026-12-31", "groups": {"industry": [{"name": "甲", "chg_1d": 1, "frames": [[0, 0, 0, 0, 3, 2]]}]}, "index": {}, "stocks": {}}
    js = "\n".join(_grab(app, n) for n in ("esc", "fmt", "sgn", "cls", "md", "twParts", "dayOf", "groupDay")) + "\n" + _grab(stk, "dayHTML") + f"\nconst App = {{ latest: {J(L)} }}, X = s => s.replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|');\n"
    o = _node(js + "console.log(JSON.stringify(['2026-12-31T23:59:00+08:00', '2027-01-02T03:00:00+08:00', '2026-12-31T16:30:00Z'].map(t => { App.now = () => new Date(t); return [X(groupDay(App.latest)), X(dayHTML('TWSE', '甲', false))]; })));")
    if o is None:
        return True
    if o == "ERR":
        return False
    a, b, c = o
    return "|今天漲最多的類股|" in a[0] and "今天沒有跌的類股" in a[0] and "|今天　|" in a[1] and "|12/31 漲最多的類股|" in b[0] and "12/31 沒有跌的類股" in b[0] and "今天" not in b[0] + b[1] and "|12/31　|" in b[1] and c == b


def check_year(app=APP, stk=STK, cmp=CMP):
    js = "const App = {}, window = { renderStock: 1, renderCompare: 1 };\n" + "\n".join([_grab(app, "twParts"), _grab(app, "ETF_SORT"), _grab(app, "EPF_COLS"), _grab(app, "yearNames"), _grab(stk, "PF_NAME"), next(x for x in cmp.splitlines() if x.startswith("const CMP_MAX"))])
    o = _node(js + "\nconst N = () => [PF_NAME.y, EPF_COLS[2][2], CMP_KEYS[3][1], ETF_SORT.find(x => x[0] === 'ry')[1], PF_NAME.w, CMP_KEYS.length]; App.now = () => new Date('2026-12-31T23:00:00+08:00'); yearNames('2026-12-31'); const a = N();"
              " App.now = () => new Date('2027-01-04T10:00:00+08:00'); yearNames('2026-12-31'); console.log(JSON.stringify([a, N()]));")
    return ("  yearNames(App.latest.date);\n" in _grab(app, "init") and stk.count("${PF_NAME.y}從 ${at('y')} 收盤起算") == 2 and "今年以來從" not in stk + cmp
            and (o is None or o == [["今年以來", "今年以來", "今年以來", "含息今年以來", "52 週", 5], ["2026 年", "2026 年", "2026 年", "含息 2026 年", "52 週", 5]]))


def check_files(readme=README):
    tx = "\n".join(x for x in (readme + APP + CAT + SRC("docs/iterations/README.md")).splitlines() if "第 176 輪" in x) + "".join(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/176").glob("*.md"))
    return readme.count("python3 tests/test_iter176.py ") == 1 and readme.count("- 第 176 輪") == 1 and not [w for w in WORDS if w in tx.replace("借券賣出", "")]


def test_all():
    for f in (check_new, check_back, check_wire, check_one, check_state, check_day, check_year, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files("")
    L = [("只看交易日", check_one, CAT, "or (latest_price and d < latest_price) ", ""), ("只看上櫃", check_one, CAT, 'if d in n["TWSE"] else ("TPEx", "TWSE")', 'if 1 else ("TPEx", "TWSE")'), ("失敗也放行", check_one, CAT, "if not failed and now", "if now"),
         ("一直不放行", check_one, CAT, "if not failed and now", "if 0 and now"), ("半夜就放行", check_one, CAT, "health.COLLECT_FROM):\n        return None\n    try", "health.time.min):\n        return None\n    try"), ("手動匯出後仍擋", check_one, CAT, '.get("date") == str(d)', '.get("date") == d'),
         ("當成匯出失敗", check_state, HEA, 'not d.get("export_held") and ', "")]
    if _node("console.log(1)") is not None:
        L += [("只看日期", check_new, APP, "if (!late && (lm ? lm <= App.lm : !App.newDate && Date.now() - App.readAt < 60000)) return;", "if (!late) return;"), ("較舊也算", check_new, APP, "day > (own", "day !== (own"), ("持股日比資料日", check_new, APP, "own ? L.holdings?.[d.code]?.d : L.date", "L.date"),
              ("匯出中照畫", check_new, APP, "if (late || lm > App.at && !(lm <= App.lmNow) && !(lm > t('date'))) throw", "if (0) throw"), ("複製過的檔一直擋", check_new, APP, "if (late || lm > App.at && !(lm <= App.lmNow) && !(lm > t('date'))) throw", "throw"), ("整份重新複製一直擋", check_new, APP, " && !(lm <= App.lmNow)", ""), ("匯出中也重新載入", check_new, APP, "if (f && newKey(f) !== App.key) {", "if (f) {"), ("沒看匯出時間", check_new, APP, ", L.status?.exported_at]", "]"),
              ("輸入過仍載入", check_new, APP, "!App.typed && ", ""), ("頁內讀取也載入", check_new, APP, "App.slow && App.redraw", "App.redraw"), ("重畫也載入", check_new, APP, "App.redraw !== nav && ", ""), ("搜尋中也載入", check_new, APP, "!$('#q').value && ", ""),
              ("一直重新載入", check_new, APP, "Date.now() - App.reAt > 600000 && ", ""), ("換頁後還載入", check_new, APP, "nav === App.nav && App.slow", "App.slow"), ("存不進去也載入", check_new, APP, "catch (e) { if (at) return false; }", "catch (e) { /* 略 */ }"), ("捲動沒帶", check_new, APP, "JSON.stringify([App.reAt, scrollAt, App.watchCols])", "JSON.stringify([App.reAt])"),
              ("捲動沒放回", check_back, APP, "  Object.assign(scrollAt, r?.[1]);", ""), ("沒接上", check_wire, APP, "    await checkNew(url, d, r.headers, nav);\n", ""), ("公開網站寫指令", check_wire, APP, "${atHome() ? '。如果沒有在匯出", "${1 ? '。如果沒有在匯出"),
              ("永遠寫今天", check_day, APP, "d === twParts(App.now()).date ? '今天' : md(d)", "'今天'"), ("個股頁沒換", check_day, STK, 'id="sDay">${dayOf(L.date)}　', 'id="sDay">今天　'), ("年份沒換", check_year, APP, "if (window.renderStock) PF_NAME.y = y;", ""), ("平常也換", check_year, APP, "  if (d.slice(0, 4) === twParts(App.now()).date.slice(0, 4)) return;\n", "")]
    for name, f, s, a, b in L:
        assert s.count(a) == 1, (name, s.count(a))
        t = s.replace(a, b)
        assert not (f(APP, t) if s is STK else f(t)), name
    print(f"  反證 {len(L) + 1} 項")


if __name__ == "__main__":
    test_all()
    test_flow()
    test_contrast()
    print("test_iter176 OK")
