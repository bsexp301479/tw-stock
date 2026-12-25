"""第 170 輪測試（不連網、不連資料庫）：上櫃的 52 週跌幅與波動對照櫃買指數（U169-A1）、暫停交易的文字與官方主旨（U169-A2）、減資後 EPS 與淨值的界線（U169-A3）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter170.py"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, EXP, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "twstock/export.py", "site/index.html", "README.md"))
_grab, _node = T56._grab, T56._node
J = lambda x: json.dumps(x, ensure_ascii=False)
PURE = lambda cmp: cmp.split("// ─── 畫面")[0].replace("'use strict';", "")


# ── U169-A1（R1000）：個股頁 ──
def check_risk(stk=STK, cmp=CMP):
    o = _node("const window = {}, App = {}, sgn = v => v;\n" + "\n".join([_grab(APP, "fmt"), _grab(stk, "adjFactors"), _grab(stk, "riskLine"), PURE(cmp)]) + """
const D = [...Array(400)].map((_, i) => new Date(Date.UTC(2025, 10, 1) + i * 864e5).toISOString().slice(0, 10)), v = D.map((_, i) => 100 + 10 * Math.sin(i / 9) + i % 3);
const T = v.map((x, i) => 300 - i / 4 + 9 * Math.sin(i / 5)), ix = { d: D, TAIEX: v.map(x => x * 2 + 5) }, b = D.indexOf(cmpBase(D, 'w')), hole = i => T.map((x, k) => k === i ? null : x);
const run = async (market, TPEX) => { delete App.cmpIx; let h = ''; globalThis.getJSON = async () => TPEX ? { ...ix, TPEX } : ix;
  await riskLine({ querySelector: () => ({ insertAdjacentHTML: (w, s) => { h += s.replace(/<[^>]+>/g, ''); } }) }, 'A', { market, ev: [], prices: { d: D, c: v } }); return h; };
const own = cmpLine(D, D, v, D[b]), n = (k, x, i) => k + ' ' + fmt(cmpR(x), 2) + '%' + (i ? `（${i[0]} ${fmt(cmpR(i[1]), 2)}%）` : ''), all = (nm, L) => n('52 週最大跌幅', own.dd[0], L && [nm, L.dd[0]]) + '　' + n('年化波動', own.vol, L && [nm, L.vol]) + '　名詞說明 →';
const O = cmpLine(D, D, T, D[b]), tw = all('加權指數', cmpLine(D, D, ix.TAIEX, D[b])), no = all();
(async () => console.log(JSON.stringify([await run('TPEx', T) === all('櫃買指數', O), await run('TWSE', T) === tw, await run('TWSE') === tw, await run('TPEx') === no, await run('TPEx', hole(b)) === no, await run('TPEx', hole(399)) === no,
  await run('TPEx', hole(200)) === all('櫃買指數', cmpLine(D, D, hole(200), D[b])), no.includes('（'), O.dd[0] < -20])))();""")
    return o is None or o == [True] * 7 + [False, True]


# ── U169-A1（R1001）：比較頁有上櫃股票才多一列；沒有 TPEX 時畫面不變 ──
def check_cmp(cmp=CMP):
    import test_iter48 as T48
    dom = T48.DOM.replace("mk(0.03, { ev: [] })", "mk(0.03, { ev: [], market: 'TPEx' })").replace("const App = {", "if (OTC) IX.TPEX = DD.map((_, i) => 200 - i);\nconst App = {")
    js = "\n".join([_grab(APP, n) for n in ("fmt", "sgn", "cls", "esc", "md")] + [_grab(STK, "adjFactors")]) + "\n"
    run = lambda otc: _node(js + f"const OTC = {otc}, LL = {J(T48.NL)}, CASES = {J([('#/compare/2330,2454/w', '2330,2454', 'w', True), ('#/compare/2330,0050/w', '2330,0050', 'w', True)])};" + dom + cmp + T48.DOM_RUN)
    a, b = run("true"), run("false")
    if a is None:
        return True
    if "ERR" in (a, b):
        return False
    row = '<tr><td><i class="cmp-dot"></i><b>櫃買指數（不含息）</b><div class="muted small">上櫃股票的對照，圖上不畫</div></td><td class="num dn">-14.50%</td>'
    h, h2, o, o2 = a[0][0], a[1][0], b[0][0], b[1][0]
    return (h.count(row) == 1 and h.index("<b>加權指數（不含息）</b></td>") < h.index(row) and "這裡圖上的虛線一律是加權指數，表格另列櫃買指數（同樣不含股息）。債券" in h
            and all("櫃買指數（不含息）" not in x and "，這裡一律對照加權指數。債券" in x for x in (h2, o, o2)) and h2 == o2)


def check_export(exp=EXP):
    return (exp.count('_write(SITE_DATA_DIR / "ix.json", {**ix_export(p_days, idx_close["TWSE"]), "TPEX": [_f(idx_close["TPEx"].get(d)) for d in p_days]})') == 1
            and exp.index('("TPEx", "TPEX"))}') < exp.index('"TPEX": [_f('))


def check_site():
    f = ROOT / "site/data/ix.json"
    x = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if "TPEX" not in x:
        print("  （ix.json 還沒有 TPEX，重新匯出後才核對）")
        return True
    L = json.loads(SRC("site/data/latest.json"))["index"]["TPEX"]
    return len(x["TPEX"]) == len(x["d"]) and x["TPEX"][0] is not None and x["TPEX"][-1] == L["c"]


from test_iter52 import _grab_py   # noqa: E402


# ── 第 173 輪 QA170-3（R1030）：30 天以前的終止上市（櫃）公告 ──
def check_ended(exp=EXP):
    import datetime as dt
    ns = {"re": __import__("re"), "date": dt.date, "mn_line": lambda s: s}
    exec(_grab_py(exp, "mn_ended"), ns)
    D, T, w = dt.date, dt.time(7, 5), dt.date(2026, 11, 25)
    R = [("TWSE", "1", "", D(2026, 11, 25), T, "公告終止上市"), ("TWSE", "2", "", D(2026, 11, 20), T, "公告本公司終止上櫃"), ("TWSE", "2", "", D(2026, 11, 10), T, "接獲通知停止買賣日期"),
         ("TWSE", "3", "", D(2026, 11, 9), T, "公司債終止上櫃"), ("TWSE", "4", "", D(2026, 11, 9), T, "公告董事會決議"), ("TPEx", "5", "", D(2026, 11, 8), T, "接獲通知停止買賣日期")]
    return ns["mn_ended"](R, w) == {"2": ["2026-11-20", "07:05", "公告本公司終止上櫃"], "5": ["2026-11-08", "07:05", "接獲通知停止買賣日期"]}


# ── U169-A2（R1002、R1003）──
def check_gone(app=APP, stk=STK):
    S = lambda d, s: [d, "07:00", s]
    par = "公告本公司股票面額由「新台幣10元」變更為「新台幣2.5元」，公告期間：115年12月01日至116年02月28日。"
    C = [([S("2026-12-23", par), S("2026-12-01", par)], [], par, False), ([S("2026-12-23", par)], [], None, None), ([S("2026-12-10", par)], [{"t": "面"}], None, None),
         ([S("2026-12-10", par)], [{"t": "息"}], par, False), ([S("2026-12-01", "公告本公司減資換股作業計畫")], [], "公告本公司減資換股作業計畫", False),
         ([S("2026-12-18", "公告董事會改選"), S("2026-12-01", "公告臺灣證券交易所核准本公司股票終止上市")], [], "公告臺灣證券交易所核准本公司股票終止上市", True),
         ([S("2026-12-20", "公告本公司接獲櫃買中心通知股票停止買賣日期")], [], "公告本公司接獲櫃買中心通知股票停止買賣日期", True),
         ([S("2026-12-16", "本公司因有重大訊息待公布，經證交所同意自115年12月17日起暫停交易")], [], "本公司因有重大訊息待公布，經證交所同意自115年12月17日起暫停交易", False),
         ([S("2026-12-10", "本公司因有重大訊息待公布，經證交所同意自115年12月11日起暫停交易")], [], None, None)]
    C += [([S("2026-12-01", s)], [], None, None) for s in (
        "公告本公司董事會決議辦理限制員工權利新股收回註銷減資事宜", "公告本公司辦理庫藏股註銷減資變更登記完成", "代重要子公司橘子支行動支付股份有限公司公告訂定減資基準日及減資換發股票",
        "本公司國內第三次無擔保轉換公司債到期還本暨終止上櫃公告", "代子公司廈門燦坤實業股份有限公司公告股票可能被終止上市風險提示", "公告本公司董事會通過115年第三季合併財務報告(每股面額10.0元)",
        "本公司特別股終止上市公告", "公告本公司辦理減資完成實收資本額變更登記", "公告本公司115年11月營收")]
    o = _node("const App = { latest: { date: '2026-12-24' } };\n" + _grab(app, "GONE_OLD") + "\n" + _grab(stk, "goneMn") + f"\nconst C = {J(C)};\n"
              "console.log(JSON.stringify([C.map(([r, ev]) => { const g = goneMn({ r }, '2026-12-16', ev); return g ? [g[2], g[3]] : [null, null]; }), goneMn(undefined, '2026-12-16') ?? null, ['2026-12-16', '2026-11-24', '2026-11-23', '', undefined].map(goneWhy)]));")
    old = "可能已停止買賣、下市或改代號"
    new = "可能是減資、面額變更、合併等原因暫停交易，也" + old
    return ((o is None or o == [[[c[2], c[3]] for c in C], None, [new, new, old, old, old]])
            and "const GM = gone && !E && goneMn({ r: [...data.mn?.r || [], ...data.mne ? [data.mne] : []] }, P.d[lt], data.ev) ||" in stk and "${GM?.[3] || E ? GONE_OLD : goneWhy(P.d[lt])}，以下是" in stk and "「${esc(GM[2])}」" in stk)


def check_watch(app=APP):
    o = _node("\n".join(_grab(app, n) for n in ("esc", "fmt", "md", "GONE_OLD", "watchGone")) + """
const App = { latest: { date: '2026-12-24', gone: { 6870: { n: '騰雲', d: '2026-12-16' }, 2867: { n: '三商壽', d: '2026-08-19' }, '00986B': { n: 'x', e: 1, d: '2026-12-16' } } } }, holdLoad = () => ({});
console.log(JSON.stringify([['2867', '6870'], ['2867'], ['2867', '00986B', '9999'], ['9999']].map(g => /，(可能.*?)<\\/span>/.exec(watchGone(g))[1])));""")
    old = "可能已停止買賣、下市或改代號"
    return o is None or o == ["可能是減資、面額變更、合併等原因暫停交易，也" + old, old, old, old]


# ── U169-A3（R1004）──
def check_cut(stk=STK):
    Q = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603]
    T = lambda i: {"q": Q, "bv": [10 if k < i else 20 for k in range(8)]}
    e = lambda d: [{"d": d, "t": "減", "p": 50, "r": 100}]
    C = [({}, T(7), e("2026-11-16")), ({}, T(7), e("2026-08-24")), ({"adj": [[202603, 0.5]]}, T(7), e("2026-11-16")), ({"adj": [[202503, 0.6]]}, T(4), e("2026-01-12"))]
    o = _node("\n".join(_grab(stk, n) for n in ("EV_LABEL", "qName", "renderCut")) + f"\nconst C = {J(C)};\n" + r"""
let got; const bar = { nextElementSibling: null, insertAdjacentHTML: (w, h) => { got = h.replace(/<[^>]+>/g, ''); } }, document = { querySelectorAll: () => [bar] };
console.log(JSON.stringify(C.map(([F, T, ev]) => { got = ''; renderCut(F, { q: 202603, bvp: 10, bv: 20 }, T, ev); return got; })));""")
    end = "，不能直接和現在比較"
    return o is None or o == ["2026/11/16 減資，股數減少：2026 Q2 以前各季的 EPS 與每股淨值沒有換算；2026 Q3 的每股淨值已用減少後的股數，EPS 可能還是減少前的股數" + end,
                              "2026/08/24 減資，股數減少：2026 Q2 以前各季的 EPS 與每股淨值沒有換算" + end, "", "2026/01/12 減資，股數減少：2025 Q3 以前各季的 EPS 與每股淨值沒有換算；2025 Q4 的每股淨值已用減少後的股數，EPS 可能還是減少前的股數" + end]


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + STK + CMP + EXP + readme).splitlines() if "第 170 輪" in x) + _grab(STK, "goneMn") + _grab(APP, "GONE_OLD")
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "stock.js", "compare.js")) and "- 第 170 輪" in readme
            and "python3 tests/test_iter170.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_risk, check_cmp, check_export, check_site, check_gone, check_ended, check_watch, check_cut, check_files):
        assert f(), f.__name__


MUT = [
    ("上櫃仍用加權", check_risk, "stk", STK, "(otc ? cmpOtc(ix, X) : X.ix)", "X.ix"), ("名稱寫死", check_risk, "stk", STK, "otc ? '櫃買指數' : '加權指數'", "'加權指數'"),
    ("舊檔退回加權", check_risk, "stk", STK, "cmpOtc(ix, X) : X.ix", "cmpOtc(ix, X) || X.ix : X.ix"), ("起點缺值不擋", check_risk, "cmp", CMP, "[X.b, X.end].every", "[X.end].every"),
    ("終點缺值不擋", check_risk, "cmp", CMP, "[X.b, X.end].every", "[X.b].every"),
    ("比較頁不列", check_cmp, "cmp", CMP, "${OX ? `<tr>", "${0 ? `<tr>"), ("一律列", check_cmp, "cmp", CMP, "got.some((c, j) => L.stocks[c] && data[j].market === 'TPEx')", "true"), ("說明不改", check_cmp, "cmp", CMP, "${OX ? '這裡圖上", "${0 ? '這裡圖上"),
    ("匯出用錯市場", check_export, "exp", EXP, '"TPEX": [_f(idx_close["TPEx"]', '"TPEX": [_f(idx_close["TWSE"]'),
    ("不排除子公司", check_gone, "stk", STK, "/子公司|公司債", "/公司債"), ("不排除公司債", check_gone, "stk", STK, "|公司債|", "|"), ("不排除特別股", check_gone, "stk", STK, "|特別股|", "|"),
    ("減資不看換發", check_gone, "stk", STK, "/減資.*換[股發]|", "/減資|"), ("停止後才公告也引用", check_gone, "stk", STK, "swap(r[2]) && r[0] <= lt", "swap(r[2])"), ("已完成的也引用", check_gone, "stk", STK, "e.t === '減' || e.t === '面'", "false"),
    ("舊的暫停交易", check_gone, "stk", STK, " && r[0] >= lt)", ")"), ("沒有 esc", check_gone, "stk", STK, "「${esc(GM[2])}」", "「${GM[2]}」"), ("一律寫暫停", check_gone, "app", APP, "<= 30 * 864e5 ?", "<= 1e15 ?"),
    ("ETF 也算", check_watch, "app", APP, "G[c] && !G[c].e ?", "G[c] ?"), ("看最舊的", check_watch, "app", APP, ".sort().at(-1)", ".sort().at(0)"),
    ("沒有分開寫", check_cut, "stk", STK, "${had || at !== ep ?", "${true ?"), ("一律分開寫", check_cut, "stk", STK, "${had || at !== ep ?", "${had ?"),
    ("README 沒寫", check_files, "readme", README, "- 第 170 輪", "- 第 X 輪"),
]


def test_contrast():
    for x, y in (("d < w and", ""), ("公司債|權證", "權證"), ("|停止買賣", ""), ("code not in out and", "")):   # 第 173 輪
        assert EXP.count(x) >= 1 and not check_ended(EXP.replace(x, y)), x
    for name, f, k, src, a, b in MUT:
        assert src.count(a) >= 1, name
        assert not f(**{k: src.replace(a, b)}), name
    print(f"  反證 {len(MUT)} 項都會失敗")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print("OK", n)
