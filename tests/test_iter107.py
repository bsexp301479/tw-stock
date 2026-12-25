"""第 107 輪（不連網、不連資料庫）：比較頁入口（R512）、配息率與最近除息（R513）、輸入框寫法統一（R514）。
取出 app.js、compare.js、stock.js、tools.js 的函式在 node 執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter107.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter47 as T47  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, TOOLS, CSS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/tools.js", "site/app.css", "site/index.html", "README.md"))
DATA = ROOT / "site" / "data"
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]

# ─── R513 配息率與最近除息 ───────────────────────────────────────────
D = "2026-12-22"
PX = lambda first="2025-10-30", c=(100, 50): {"d": [first, D], "c": list(c)}
DV = lambda d, c, t="息", **k: {"d": d, "t": t, "c": c, "p": 60, **k}
STOCK = {   # 代號: (個股檔, [配息率, 第二行, 最近除息, 填息狀態])
    "S1": ({"prices": PX(), "dv": [DV("2025-12-22", 9), DV("2025-12-23", 1.00005), DV("2026-07-01", 1.5, n=3)]}, [5.0002, "", "2026-07-01", "3 天填息"]),        # 去年同一天不算；每次四捨五入到 4 位
    "S2": ({"prices": PX(c=(40, None)), "dv": [DV("2026-07-01", 1)]}, [2.5, "", "2026-07-01", "未填息"]),                                                    # 今天無成交用最後成交的收盤
    "S3": ({"prices": PX(), "dv": [DV("2026-03-01", 1, x=["2026-08-01", "減資"])], "ev": [{"d": "2026-08-01", "t": "減"}]}, [None, "股本變動", "2026-03-01", "中斷"]),
    "S4": ({"prices": PX(), "dv": [DV("2026-07-01", None, "權息", a=3)], "ev": [{"d": "2026-07-01", "t": "權息"}]}, [None, "未拆現金", "2026-07-01", "未填息"]),
    "S5": ({"prices": PX(), "dv": [DV("2026-07-01", 1)], "ev": [{"d": "2026-05-01", "t": "權", "k": "c"}, {"d": "2025-12-01", "t": "減"}]}, [2, "", "2026-07-01", "未填息"]),   # 現金增資、一年以前的減資不擋
    "S6": ({"prices": PX(), "dv": [DV("2026-07-01", 0, "權", k="s")]}, [None, "", None, None]), "S7": ({"prices": PX()}, [None, "", None, None]),
    "S8": ({"prices": PX("2026-03-02"), "dv": [DV("2026-07-01", 1)]}, [2, "未滿一年", "2026-07-01", "未填息"])}
ETF = {
    "E1": ({"c": 50, "dvc": 4, "dvd": "2026-10-22", "dvn": None, "dvx": None}, [8, "", "2026-10-22", "未填息"]), "E2": ({"c": None, "dvc": 4, "dvd": "2026-10-22", "dvn": 1, "dvx": None}, [None, "無成交", "2026-10-22", "1 天填息"]),
    "E3": ({"c": 50}, [None, "", None, None]), "E4": ({"c": 50, "dvc": 1, "dvd": "2026-10-22", "dvn": None, "dvx": "分割"}, [2, "", "2026-10-22", "中斷"])}
LT = {"date": D, "stocks": {c: {"n": c} for c in STOCK}, "etfs": {"rows": {c: v[0] for c, v in ETF.items()}}}


def check_div(cmp=CMP, stk=STK):
    js = "\n".join([_grab(stk, "dvYear"), _grab(cmp, "cmpDiv")]) + f"\nconst L = {json.dumps(LT)}, App = {{ latest: L }}, X = {json.dumps({**{c: v[0] for c, v in STOCK.items()}, **{c: {'prices': PX()} for c in ETF}})};" + \
        "console.log(JSON.stringify(Object.keys(X).map(c => { const v = cmpDiv(c, X[c], L); return [v.r == null ? null : Math.round(v.r * 1e6) / 1e6, v.s, v.d || null, v.f || null]; })));"
    o = _node(js)
    return o is None or o == [v[1] for v in (*STOCK.values(), *ETF.values())]


def test_div():
    assert check_div()


def test_real_data():
    """實際匯出的每一檔：ETF 的配息率、未滿一年、最近除息等於 ETF 列表的格子；股票等於個股頁股利卡的「以收盤計算」。"""
    if not (DATA / "latest.json").exists():
        return
    js = "\n".join([_grab(APP, n) for n in ("fmt", "isNum", "md", "etfDiv")] + [_grab(STK, n) for n in ("dfmt", "dvYear", "dvSumHTML")] + [_grab(CMP, "cmpDiv")]) + f"""
const fs = require('fs'), DIR = {json.dumps(str(DATA))}, rd = p => JSON.parse(fs.readFileSync(DIR + '/' + p + '.json')), L = rd('latest'), App = {{ latest: L }}, bad = [], n = {{}};
const p2 = v => v == null ? '--' : fmt(v, 2) + '%', add = k => {{ n[k] = (n[k] || 0) + 1; }};
for (const [c, r] of Object.entries(L.etfs.rows)) {{ const v = cmpDiv(c, rd('etfp/' + c), L); etfDiv(r, L.date);
  if (p2(v.r) !== p2(r.dvr) || (v.s === '未滿一年') !== !!(r.y1 && r.dvr != null) || (v.d || null) !== (r.dvd || null)) bad.push([c, v, r.dvr, r.y1]); add(v.r == null ? 'ETF --' : 'ETF 有配息率'); }}
for (const c of Object.keys(L.stocks)) {{ const x = rd('stocks/' + c), v = cmpDiv(c, x, L), h = x.dv ? dvSumHTML(x.dv, x.ev, x.prices.c.filter(isNum).pop()) : '';
  const m = h.match(/以收盤計算 ([\\d.,]+%)/); if (p2(v.r) !== (m ? m[1] : '--') || !h !== !v.d) bad.push([c, v, h]); add(v.r != null ? '股票有配息率' : v.s || '股票沒有配息'); }}
console.log(JSON.stringify([bad.slice(0, 5), bad.length, n]));"""
    o = _node(js)
    if o is None:
        return
    assert o != "ERR" and o[1] == 0, o
    print("  全部檔數和 ETF 列表、個股頁一致：" + json.dumps(o[2], ensure_ascii=False))


# ─── 比較頁畫面與輸入框（R513、R514）────────────────────────────────────
DAYS = [f"2026-11-{d:02d}" for d in range(1, 31)] + [D]
PG = {"date": D, "stocks": {"2330": {"n": "台積電", "tv": 9, "i": "半導體"}, "2317": {"n": "鴻海", "tv": 5, "i": "其他電子"}},
      "etfs": {"rows": {"0050": {"n": "元大台灣50", "tv": 8, "c": 50, "dvc": 1, "dvd": "2026-07-21", "dvn": 1}, "00987A": {"n": "主動臺新優勢", "tv": 1, "c": 10}, "00632R": {"n": "元大台灣50反1", "tv": 3, "c": 11}}}}
FILE = {"prices": {"d": DAYS, "c": [40] * 31, "ch": [0] * 31}, "ev": [], "dv": [DV("2026-06-11", 0.5, n=2)]}
QS = ["臺灣50", "２３１７", "2317.TW", " 00987a.two ", "台新", "臺 新", "台積電", "　", "x<b"]


def _page(cmp=CMP):
    js = T28.HELPERS + "\n" + "\n".join([_grab(APP, n) for n in ("segHTML", "onSeg", "noteHTML")] + [_grab(STK, n) for n in ("adjFactors", "dvYear")]) + f"""
const E = {{}}, el = k => E[k] || (E[k] = {{ innerHTML: '', value: '', on: {{}}, addEventListener(t, f) {{ this.on[t] = f; }}, blur() {{}} }}), $ = s => el(s), document = {{}}, window = {{}};
const location = {{ hash: '' }}, history = {{ state: null, replaceState(a, b, u) {{ location.hash = u; }} }}, disposeKCharts = () => {{}}, css = () => ''; let charts = [];
const IX = {{ d: {json.dumps(DAYS)}, TAIEX: {json.dumps(list(range(100, 131)))} }}, FILE = {json.dumps(FILE)};
const getJSON = async u => u === 'data/ix.json' ? IX : {{ d: IX.d, TAIEXR: IX.TAIEX }}, loadStock = async (c, dir) => dir === 'stocks' ? FILE : {{ prices: FILE.prices, dv: [], epf: [] }};
const App = {{ latest: {json.dumps(PG)}, watch: new Set() }};
{re.search(r"  const norm = (App.norm = .*?), nm = ", APP).group(1)};
""" + cmp + f"""
(async () => {{ await window.renderCompare('2330,0050', '20'); const h = E['#view'].innerHTML, i = E['#cmpQ'], out = [];
  for (const q of {json.dumps(QS)}) {{ i.value = q; i.on.input(); out.push(E['#cmpList'].innerHTML); }}
  i.value = '００９８７Ａ.TWO'; i.on.input(); i.on.keydown({{ key: 'Enter', preventDefault() {{}} }}); await new Promise(r => setTimeout(r, 20));
  console.log(JSON.stringify([h, out, location.hash])); }})();"""
    return _node(js)


def check_page(cmp=CMP):
    o = _page(cmp)
    if o is None:
        return True
    if o == "ERR":
        return False
    h, L, go = o
    hits = [re.findall(r'<span class="code">(\w+)</span><span class="qn">([^<]+)</span>', x) for x in L]
    a = [("00987A", "主動臺新優勢")]
    dash, rows = '<td class="num">--</td>' * 2, h[h.index("<tbody>"):h.index("</tbody>")].split("</tr>")
    return ("<th>年化波動</th><th>配息率</th><th>最近除息</th></tr></thead>" in h and len(rows) == 5 and all(r.count("<td") == 6 for r in rows[:4])
            and rows[0].endswith('<td class="num">1.25%<span class="sub2">未滿一年</span></td><td class="num">06/11<span class="sub2">2 天填息</span></td>')
            and rows[1].endswith('<td class="num">2.00%<span class="sub2">未滿一年</span></td><td class="num">07/21<span class="sub2">1 天填息</span></td>')
            and rows[2].endswith(dash) and rows[3].endswith(dash) and "不跟上方期間切換" in h and "和官方殖利率（用最近一個股利所屬年度）算法不同" in h
            and hits == [[("00632R", "元大台灣50反1")], [("2317", "鴻海")], [("2317", "鴻海")], a, a, a, [], [], []]          # 顯示官方名稱；已加入的不再列出
            and L[7] == "" and "找不到「x&lt;b」" in L[8] and go == "#/compare/2330,0050,00987A/20")


def test_page():
    assert check_page()


# ─── R512 入口 ─────────────────────────────────────────────────────
LINK = lambda i, codes, t: f'<a class="chip" id="{i}" href="#/compare/{codes}">{t} →</a>'


def check_watch(app=APP):
    S = list(T47.LATEST["stocks"])[:5]
    R = list(T47.LATEST["etfs"]["rows"]); F, G = R[:2], R[:5]
    js = _grab(app, "saveWatchOrder") + f"""
const syncWatch = () => {{}};
const S = {json.dumps(S)}, F = {json.dumps(F)}, out = [run(S.concat(F), {{}}), run(S.slice(0, 4), {{}}), run(F, {{}}), run([], {{}}), run(S.concat({json.dumps(G)}), {{}})];
const el = {{}}, tb = (k, a) => ({{ rows: a.map(c => ({{ dataset: {{ [k]: c }} }})), closest: () => ({{ querySelector: s => ({{ setAttribute(a, v) {{ el[s] = [a, v]; }} }}) }}) }});
const T = tb('code', [S[1], S[0], ...S.slice(2)]), U = tb('etf', F.slice().reverse()); [T, U].forEach(t => {{ t.rows[0].nextElementSibling = t.rows[1]; App.watch = new Set([...S, ...F]); saveWatchOrder(t, t.rows[0], true); }});   // 第 178 輪：只移動一檔
console.log(JSON.stringify([out, el]));"""
    try:
        o = T47._watch(js, app)
    except Exception:  # noqa: BLE001 反證讓程式丟例外
        return False
    if o is None:
        return True
    (a, b, c, d, g), e = o
    j = ",".join
    return (LINK("cmpS", j(S[:4]), "比較股票前 4 檔") + LINK("cmpE", j(F), "比較 ETF") + '<button class="chip" id="watchEdit">' in a
            and LINK("cmpS", j(S[:4]), "比較") in b and "cmpE" not in b and LINK("cmpE", j(F), "比較") in c and "cmpS" not in c and "#/compare" not in d and LINK("cmpE", j(G[:4]), "比較 ETF 前 4 檔") in g      # QA107-3
            and e == {"#cmpS": ["href", "#/compare/" + j([S[1], S[0], S[2], S[3]])], "#cmpE": ["href", "#/compare/" + j(F[::-1])]})


def check_links(app=APP, tools=TOOLS, css=CSS):
    return ('<span class="sp"></span><a class="chip" href="#/compare">比較 →</a>\n        ${segHTML(\'etfMktSeg\'' in _grab(app, "renderEtf")
            and '${tlInfo(I)}<span class="sp"></span><a class="chip" href="#/compare${I && I.code ? \'/\' + I.code : \'\'}">報酬率比較 →</a></div>' in _grab(tools, "tlDraw")
            and ".cmp-tbl td:first-child{white-space:normal;min-width:8.5em}" in css
            and 'a.chip[href^="#/compare"]{display:inline-flex;align-items:center}' in css and ".qnone{overflow-wrap:anywhere;" in css)      # QA107-5、QA104-4


def test_entry():
    assert check_watch() and check_links()


def check_files(html=HTML, readme=README):
    return (all(f'{f}?v={SHA(s)}"' in html for f, s in (("app.js", APP), ("compare.js", CMP), ("tools.js", TOOLS), ("app.css", CSS))) and html.count("?v=") == 6
            and readme.count("python3 tests/test_iter107.py ") == 1 and readme.count("- 第 107 輪比較 ETF 更容易：") == 1)


def test_files():
    assert check_files()


def test_contrast():
    rows = [
        ("純配股也算", check_div, CMP, ".filter(r => r.t !== '權')", ""), ("股本變動照算", check_div, CMP, "chg ? '股本變動' : ''", "''"), ("現金增資也擋", check_div, CMP, " && e.k !== 'c'", ""),
        ("一年以前的變動也擋", check_div, CMP, " && t - Date.parse(e.d) < Y", ""), ("沒拆開現金照算", check_div, CMP, "y.some(r => r.c == null) ? '未拆現金' : ", ""), ("用未成交的收盤", check_div, CMP, ".filter(v => v != null).pop()", ".pop()"),
        ("沒有未滿一年", check_div, CMP, "'未滿一年'", "''"), ("ETF 無成交沒寫", check_div, CMP, "'無成交'", "''"), ("沒有中斷", check_div, CMP, "brk ? '中斷'", "false ? '中斷'"), ("每次沒有四捨五入", check_div, CMP, "Math.round(r.c * 1e4 + 1e-6) / 1e4", "r.c"),
        ("最近除息取最舊", check_div, CMP, "l = y[y.length - 1]", "l = y[0]"),
        ("指數列少兩格", check_page, CMP, "${td(X.ix)}${no2}", "${td(X.ix)}"), ("含息指數列少兩格", check_page, CMP, "${td(XR)}${no2}", "${td(XR)}"), ("各檔配息同一檔", check_page, CMP, "tdv(S[j].dv,", "tdv(S[0].dv,"),
        ("輸入沒統一", check_page, CMP, "'input', () => { const q = App.norm(input.value);", "'input', () => { const q = input.value.trim().toLowerCase();"), ("名稱沒統一", check_page, CMP, "n: App.norm(s.n)", "n: s.n"),
        ("Enter 沒統一", check_page, CMP, "const q = App.norm(input.value), h", "const q = input.value.trim().toLowerCase(), h"), ("清單顯示統一後的名稱", check_page, CMP, "esc(nm(c))}</span><span class=\"muted small\">${esc(s.i", "esc(s.n)}</span><span class=\"muted small\">${esc(s.i"),
        ("自選帶超過 4 檔", check_watch, APP, "l.slice(0, 4).map(x => x[0])", "l.map(x => x[0])"), ("沒寫前 4 檔", check_watch, APP, "l.length > 4 ? '前 4 檔'", "false ? '前 4 檔'"), ("只有一種也寫種類", check_watch, APP, "list.length && etfs.length ? t", "true ? t"),
        ("清單空也有入口", check_watch, APP, "cmpGo = (id, l, t) => l.length ?", "cmpGo = (id, l, t) => true ?"), ("拖曳後連結沒更新", check_watch, APP, "?.setAttribute('href', '#/compare/'", "?.getAttribute?.('href', '#/compare/'"),
        ("ETF 前 4 檔沒空格", check_watch, APP, ".replace('F前', 'F 前')", ""), ("入口文字沒置中", lambda s: check_links(css=s), CSS, 'a.chip[href^="#/compare"]{display:inline-flex;', 'a.chip[href^="#/compare"]{'),
        ("ETF 列表沒有入口", check_links, APP, '<a class="chip" href="#/compare">比較 →</a>', ""),
    ]
    assert not check_files(HTML.replace("compare.js?v=", "compare.js?v=0")) and not check_files(HTML.replace("app.css?v=", "app.css?v=0")) and not check_files(readme="")
    assert not check_links(tools=TOOLS.replace("'/' + I.code", "''")) and not check_links(css="")
    if _node("console.log(1)") is None:
        return
    miss = [name for name, f, s, a, b in rows if f(_mut(s, a, b))]
    assert not miss, miss
    print(f"  反證 {len(rows) + 5} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
