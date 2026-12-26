"""第 133 輪：F130-5 ETF 類型篩選（R660～R663）、F130-6 搜尋列出功能頁（R664～R666）、F130-7 小成交額（R667、R668）、F130-8 殖利率寫法（R669）。
取出函式在 node 執行，並用 site/data 的全部 ETF 核對；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_iter52 as T52
import test_iter56 as T56
import test_iter61 as T61
import test_iter122 as T122

SRC = lambda p: (Path(__file__).parent.parent / p).read_text(encoding="utf-8")
APP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node, _mut = T122._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]
run = T122.run


# ── R660～R663：ETF 類型 ──
E = lambda n, tv, **k: {"n": n, "m": "TWSE", "c": 10, "ch": 0.1, "p": 1.0, "v": 1000, "tv": tv, **k}
ROWS = {"0050": E("元大台灣50", 9), "00625K": E("富邦上証+R", 0.0), "00980T": E("平衡凱基美國TOP", 7), "00981A": E("主動統一台股增長", 6), "00679B": E("元大美債20年", 5, m="TPEx", dvc=1),
        "00687C": E("國泰20年美債+櫃U", 0.0, m="TPEx", v=25), "00982D": E("主動富邦動態入息", 0.05, dvc=2), "00631L": E("元大台灣50正2", 3), "00632R": E("元大台灣50反1", 0.0, v=4), "00635U": E("期元大S&P黃金", 0.0, v=0)}
ETF_JS = """
const store = {}, out = [], App = { norm: s => s, latest: { date: '2026-12-23', etfs: { rows: ROWS, dates: {} } } }, L = {}, keyCol = () => {}, holdTag = () => '', onEtfRow = 0;
const location = { hash: '#/etf' }, history = { state: null, replaceState: (a, b, u) => { location.hash = u; } };
const localStore = (k, d, v) => { if (v !== undefined) store[k] = v; return store[k] ?? d; };
const trs = {}, none = () => el['#etfNone'].innerHTML.replace(/<.*?>/g, '');
const view = { innerHTML: '', addEventListener() {}, querySelectorAll: () => { trs.a = rows().map(c => ({ dataset: { etf: c }, cells: [{ textContent: ROWS[c].n + c }] })); return trs.a; }, querySelector: () => trs.a.find(t => !t.hidden) }, el = {}, $ = s => s === '#view' ? view : view.innerHTML.includes(`id="${s.slice(1)}"`) || s.endsWith('Seg') ? el[s] ??= { value: '', addEventListener(t, f) { L[s === '#etfQ' && t === 'change' ? 'chg' : s] = f; } } : null;
const pick = v => L['#etfKind']({ target: { value: v } }), rows = () => [...view.innerHTML.matchAll(/<tr data-etf="(\\w+)"/g)].map(m => m[1]), amt = () => Object.fromEntries([...view.innerHTML.matchAll(/<tr data-etf="(\\w+)"[^]*?<td class="num">[\\d,]+<\\/td><td class="num">([^<]*)</g)].map(m => [m[1], m[2]]));
"""


def _etf(body, app=APP):
    names = ("esc", "fmt", "pfmt", "sgn", "cls", "md", "segHTML", "onSeg", "ETF_SORT", "etfDiv", "EX_TIP", "etfPct", "ETF_DIV_NOTE", "dvmTxt", "dvmSub", "EPF_COLS", "ETF_PF_NOTE", "etfPerfHTML", "ETF_KIND", "ETF_KIND_NOTE", "ETF_N", "noteHTML", "renderEtf")
    return _node("const ROWS = " + json.dumps(ROWS, ensure_ascii=False) + ";\n" + "\n".join(_grab(app, n) for n in names) + ETF_JS + "try {" + body + "} catch (e) { out.length = 0; out.push('ERR ' + e.message); } console.log(JSON.stringify(out));")


KIND = {"all": list(ROWS), "s": ["0050", "00980T", "00981A", "00625K"], "b": ["00679B", "00982D", "00687C"], "lr": ["00631L", "00632R"], "u": ["00635U"], "act": ["00981A", "00982D"]}


def check_kind(app=APP):
    """各類的檔案；主動式以外的四類不重疊、相加是全部；說明只在選了類型時出現。"""
    o = _etf("renderEtf(); out.push([rows(), view.innerHTML.includes(ETF_KIND_NOTE)]); for (const [k] of ETF_KIND) { pick(k); out.push([k, rows(), view.innerHTML.includes(ETF_KIND_NOTE), view.innerHTML.includes(`共 ${rows().length} 檔`), view.innerHTML.includes(`<option value=\"${k}\" selected>`)]); }", app)
    if o is None:
        return True
    return (not str(o[0]).startswith("ERR") and len(o[0][0]) == 10 and not o[0][1] and [x[0] for x in o[1:]] == list(KIND) and all(set(r) == set(KIND[k]) and n == (k != "all") and c and s for k, r, n, c, s in o[1:]))


def check_mix(app=APP):
    """和市場、排序、欄組一起用；選擇存在瀏覽器，再畫一次還在；沒有符合的寫明；存了不認得的類型當作全部。"""
    o = _etf("""renderEtf(); pick('b'); store.etfMkt = 'TPEx'; renderEtf(); out.push(rows()); store.etfMkt = 'all'; store.etfSort = 'dvr'; renderEtf(); out.push(rows(), store.etfKind); App.latest.etfs.rows['0050'].r20 = 1; App.etfCols = 'perf'; renderEtf(); out.push(rows());
      store.etfMkt = 'TPEx'; pick('u'); out.push(rows(), none()); store.etfKind = 'zz'; store.etfMkt = 'all'; renderEtf(); out.push(rows().length, none());
      const q = v => { el['#etfQ'].value = v; L['#etfQ'](); return none(); }; out.push(q('美債'), q('zzz')); pick('b'); out.push(q('0050'), q(''));""", app)
    return o is None or o == [["00679B", "00687C"], ["00982D", "00679B", "00687C"], "b", ["00982D", "00679B", "00687C"], [], "沒有符合的 ETF（目前只看上櫃、期貨）", 10, "", "", "沒有符合的 ETF", "沒有符合的 ETF（目前只看債券）", ""]


def check_site(app=APP):
    """現有的全部 ETF：四類相加等於全部；槓桿／反向、期貨、主動式的名稱和類型一致。"""
    p = Path(__file__).parent.parent / "site/data/latest.json"
    if not p.exists():
        return True
    rows = json.loads(p.read_text(encoding="utf-8"))["etfs"]["rows"]
    o = _node(_grab(app, "ETF_KIND") + "\nconst C = " + json.dumps(list(rows)) + ";\nconsole.log(JSON.stringify(Object.fromEntries(ETF_KIND.map(([k, , r]) => [k, C.filter(c => r.test(c))]))));")
    if o is None:
        return True
    n = lambda k: {c: rows[c]["n"] for c in o[k]}
    return (sorted(o["s"] + o["b"] + o["lr"] + o["u"]) == sorted(rows) and all(re.search(r"正2|反1", x) for x in n("lr").values()) and all(x.startswith("期") for x in n("u").values())
            and set(o["act"]) == {c for c, r in rows.items() if r["n"].startswith("主動")} and not any(re.search(r"正2|反1", x) for x in n("s").values()))


# ── R664～R666：搜尋 ──
WANT = {"選股": ["#/rank/screen", "#/watch"], "條件選股": ["#/rank/screen"], "自選": ["#/watch"], "泡泡圖": ["#/bubble"], "比較": ["#/compare"], "債券": ["#/etf"], "債券ETF": ["#/etf"], "ＥＴＦ": ["#/help/aetf", "#/etf", "#/etf"], "漲幅": ["#/rank/p+"],
        "外資買超": ["#/rank/f+"], "投信買超": ["#/help/hl", "#/rank/t+"], "排行": ["#/rank/n+", "#/rank/f+", "#/rank/t+"], "零股": ["#/tools/dt"], "升降單位": ["#/tools/dt"], "股": T122.WANT["股"], "配息": T122.WANT["配息"], "台積": ["2330"]}


def check_pages(app=APP):
    """功能頁排在最後、最多 3 筆、一個字不找；標「功能」；沒選取時按 Enter 不動作，↓ 再 Enter 進入。"""
    o = run(f"const A = tab(), r = {json.dumps(list(WANT), ensure_ascii=False)}.map(A.type); A.key('Enter'); A.type('漲幅'); r.push(A.list.innerHTML); A.key('Enter'); r.push(A.out.hash); A.key('ArrowDown'); A.key('Enter'); r.push(A.out.hash); return r;", app)
    if o is None:
        return True
    want = [v for k, v in WANT.items() if k not in ("ＥＴＦ", "投信買超")]
    got = dict(zip(WANT, o))
    return (o[:3] != "ERR" and [v for k, v in got.items() if k not in ("ＥＴＦ", "投信買超")] == want and got["ＥＴＦ"][-3:] == ["#/etf"] * 3 and got["投信買超"][-1] == "#/rank/t+" and got["投信買超"][0].startswith("#/help/")
            and '<span class="qn">漲幅排行</span><span class="px muted small">功能</span>' in o[-3] and o[-2:] == ["", "#/rank/p+"])


def check_bond(app=APP):
    """債券 ETF：設成債券、清掉市場與文字篩選；ETF 列表不動類型。"""
    o = run("""const A = tab(); store.set('tw.etfKind', 'u'); store.set('tw.etfMkt', 'TPEx'); A.App.etfQ = 'zzz'; const S = () => [store.get('tw.etfKind'), store.get('tw.etfMkt'), A.App.etfQ, A.out.hash], r = [];
      A.type('ETF 列表'); A.key('ArrowDown'); A.key('Enter'); r.push(S()); A.type('債券'); A.key('ArrowDown'); A.key('Enter'); r.push(S()); return r;""", app)
    return o is None or o == [["u", "TPEx", "zzz", "#/etf"], ["b", "all", "", "#/etf"]]


def check_ids(app=APP):
    """功能頁的排行代號和名稱與 RANKS 相同；約 12 個；類型代號存在；其他說法用比對後的寫法。"""
    fn = _grab(app, "setupSearch")
    P = re.findall(r"\['(#/[^']+)', '([^']+)', '([^']*)'(?:, '(\w+)')?(?:, '\w+')?\]", fn[fn.index("const PAGES = "):fn.index("]];", fn.index("const PAGES = ")) + 2])
    ranks = dict(re.findall(r"\['([^']+)', '([^']+)', '[^']+', -?1", _grab(app, "RANKS")))
    rk = [(u[7:], n) for u, n, _, _ in P if re.match(r"#/rank/..?$", u)]
    return len(P) == 26 and len(rk) == 14 and all(ranks.get(c) == n[:-2] and n.endswith("排行") for c, n in rk) and all(not k or f"['{k}', '" in _grab(app, "ETF_KIND") for *_, k in P) and all(s == s.lower() and "臺" not in s for _, _, s, _ in P)


# ── R667～R669：小成交額、殖利率 ──
def check_amt(app=APP, stk=STK):
    o = _node(_grab(app, "fmt") + "\n" + _grab(app, "md") + "\n" + _grab(app, "dvmTxt") + "\n" + _grab(stk, "etfCards") + """
console.log(JSON.stringify([[0.01, 5, 1], [0.09, 5, 1], [0.1, 5, 1], [0.05, 5, 2], [0.1, 5, 2], [12.34, 5, 1], [0, 5, 1], [0, 0, 1], [0, 0, 2], [null, 0, 1], [undefined, 5, 1]].map(a => tvf(...a)).concat([[1, 5, '0050'], [0.02, 5, '0051'], [0, 5, '0052'], [0, 5, '00687C'], [0, 0, '0053'], [null, 0, '0054']].map(([tv, v, c]) => etfCards({ tv, v }, c).at(-1)[1]))));""")
    return o is None or o == ["100萬", "900萬", "0.1億", "500萬", "0.10億", "12.3億", "不到50萬", "0.0億", "0.00億", "--億", "--億", "1.00 億", "200 萬", "不到 50 萬", "0.00 億", "0.00 億", "--"]


def check_cells(app=APP):
    """每一處成交額都用 tvf；外幣 ETF（K、C）沒有成交到 0.01 億的照舊；排序用的欄位不變。"""
    o = _etf("renderEtf(); out.push(amt());", app)
    fx = "${tvf(r.tv, /[KC]$/.test(c) ? 0 : r.v, 2)}"
    return (not re.search(r"fmt\([srx]\.tv", app) and _grab(app, "renderEtf").count(fx) == _grab(app, "etfWatchTable").count(fx) == 1 and _grab(app, "stockTable").count("${tvf(s.tv, s.v, 1)}") == 1
            and all(_grab(app, f).count("${tvf(x.tv, x.v, 1)}") == 1 for f in ("marginTable", "sblTable", "screenTable")) and "a20: ['20日均額', x => x.a20, v => tvf(v, 1, 2)]" in app and "成交額為億元（不到 0.1 億寫萬）" in app
            and (o is None or not str(o[0]).startswith("ERR") and [o[0][k] for k in ("0050", "00982D", "00632R", "00625K", "00687C", "00635U")] == ["9.00億", "500萬", "不到50萬", "0.00億", "0.00億", "0.00億"]))


def check_dy(app=APP):
    """殖利率不帶正號、不上漲跌色；其他百分比欄照舊。"""
    col = next(l for l in _grab(app, "SCR_COLS").splitlines() if "dy: ['殖利率'" in l).split("   //")[0]
    td = re.search(r'return `<td class="num (\$\{.*?: cls\(v\)\})">', _grab(app, "screenTable"))
    o = td and _node("\n".join(_grab(app, n) for n in ("fmt", "sgn", "cls", "spct")) + "\nconst C = {\n" + col + "\n};\nconsole.log(JSON.stringify([C.dy[2](1.07, {}), C.dy[2](0, {}), C.dy[2](5, { dyk: 1 }), ...['dy', 'r5', 'ry', 'pe', 'fh', 'dv'].map(k => { const v = 1; return `" + td[1] + "`; })]));")
    return bool(td) and (o is None or o == ["1.07%", "0.00%", '5.00%<span class="sub2">含配股</span>', "", "up", "up", "", "", ""]) and "r5: ['5日報酬', x => x.r5, spct]" in app


def check_files(html=HTML, readme=README):
    return all(f'{n}?v={SHA(s)}"' in html for n, s in (("app.js", APP), ("stock.js", STK))) and readme.count("python3 tests/test_iter133.py ") == 1 and sum(l.startswith("- 第 133 輪") for l in readme.splitlines()) == 1


def test_etf():
    assert check_kind() and check_mix() and check_site()


def test_search():
    assert check_pages() and check_bond() and check_ids()


def test_amount():
    assert check_amt() and check_cells() and check_dy()


def test_files():
    assert check_files()
    new = [l for l in (APP + STK + README).splitlines() if "第 133 輪" in l or "ETF_KIND_NOTE =" in l]
    bad = [w for w in T61.WORDS if any(w in l for l in new)]
    assert len(new) >= 5 and not bad, bad


def test_contrast():
    assert not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(readme="")
    if _node("console.log(1)") is None:
        return
    R = [
        ("外幣債券漏掉", check_kind, "/[BCD]$/]", "/[BD]$/]"), ("主動債券漏掉", check_kind, "/[BCD]$/]", "/[BC]$/]"), ("反向漏掉", check_kind, "/[LR]$/]", "/L$/]"), ("槓桿混進股票", check_site, "/[^BCDLRU]$/]", "/[^BCDRU]$/]"), ("主動式只有股票", check_site, "/[AD]$/]", "/A$/]"),
        ("沒有篩選", check_kind, ".filter(([c]) => kind[2].test(c))", ""), ("說明不見", check_kind, "${ETF_KIND_NOTE}</div>`}`;", "</div>`}`;"), ("選單沒跟著", check_kind, "${x === kind ? ' selected' : ''}", ""), ("沒存", check_mix, "localStore('etfKind', null, e.target.value); renderEtf();", "renderEtf();"),
        ("不認得的類型出錯", check_mix, "=== localStore('etfKind', 'all')) || ETF_KIND[0]", "=== localStore('etfKind', 'all'))"), ("空的沒說明", check_mix, "$('#etfNone').innerHTML = ", "$('#etfNone').x = "), ("沒寫目前的篩選", check_mix, "`（目前只看${only}）`", "''"), ("換回有結果還寫", check_mix, "$('#view').querySelector('tr[data-etf]:not([hidden])') ? '' : ", ""),
        ("功能頁沒接上", check_pages, "hits = hits.concat(PAGES", "hits.concat(PAGES"), ("排到最前面", check_pages, "hits = hits.concat(PAGES", "hits = [].concat.call([], PAGES"), ("一個字也找", check_pages, "q[1] && (norm(p[1])", "(norm(p[1])"), ("不限 3 筆", check_pages, "p[2].includes(q))).slice(0, 3)", "p[2].includes(q)))"),
        ("沒標功能", check_pages, "t: '功能'", "t: '工具'"), ("名稱沒統一寫法", check_pages, "(norm(p[1]).includes(q)", "(p[1].includes(q)"), ("工具沒加零股", check_pages, "證交稅、零股、升降單位'", "證交稅'"), ("沒設類型", check_bond, "localStore('etfKind', null, s.ek); ", ""), ("沒清市場", check_bond, "localStore('etfMkt', null, 'all'); App", "App"),
        ("沒清文字", check_bond, "App.etfQ = ''; if (", "if ("), ("代號對錯排行", check_ids, "['#/rank/f+', '外資買超排行'", "['#/rank/f-', '外資買超排行'"),
        ("0.1 億也寫萬", check_amt, "tv > 0 && tv < 0.1", "tv > 0 && tv <= 0.1"), ("無成交也寫不到", check_amt, "tv === 0 && v > 0", "tv === 0"), ("差 10 倍", check_amt, "fmt(tv * 1e4) + '萬'", "fmt(tv * 1e3) + '萬'"), ("沒有資料變 0", check_amt, "tv === 0 && v > 0", "!tv && v > 0"),
        ("外幣也改寫", check_cells, "/[KC]$/.test(c) ? 0 : r.v", "r.v"), ("自選漏改", check_cells, "${tvf(s.tv, s.v, 1)}", "${fmt(s.tv, 1)}億"), ("均額漏改", check_cells, "v => tvf(v, 1, 2)", "v => fmt(v, 2) + '億'"),
        ("殖利率又帶正號", check_dy, "(v, x) => fmt(v, 2) + '%' + (x.dyk", "(v, x) => spct(v) + (x.dyk"), ("殖利率又上色", check_dy, "${k === 'dy' || ", "${"),
    ]
    miss = [n for n, f, a, b in R if f(_mut(APP, a, b))]
    if check_amt(stk=STK.replace("/[KC]$/.test(code) ? 0 : E.v", "E.v")):
        miss.append("個股頁外幣")
    assert not miss, miss
    print(f"  反證 {len(R) + 3} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print("OK", n)
    print("全部通過")
