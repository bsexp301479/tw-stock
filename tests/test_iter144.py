"""第 144 輪測試（不連網、不連資料庫）：F142-6 主動 ETF 持股重疊、沒有持股資料的 ETF、F142-7 泡泡圖顏色圖例。
實際資料只讀 site/data/etfs。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter144.py"""
import hashlib
import json
import re
import sys
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter133 as T133  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node = T133._grab, T133._node
TXT = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", h)).strip()


# ── R744～R748：重疊 ──
def R(c, pw, tw=1, n=None):
    return {"c": c, "n": n or "名" + c, "tw": tw, "pw": pw}


def E(code, d, *rows):
    return {"code": code, "n": "主動<" + code, "sum": {"d": d, "fl": 9, "fa": 9}, "rows": list(rows)}


FILES = {"A": E("A", "2026-12-23", R("2330", 10), R("0050", 5), R("TSM US", 4, 0), R("2317", 0), R("9999", None), *[R(str(i), 1) for i in range(1, 11)]),
         "B": E("B", "2026-12-23", R("2330", 6), R("TSM US", 9, 0), R("1111", 50)),                         # 6 ＋ 4
         "C": E("C", "2026-12-22", R("TSM LN", 9, 0), R("0050", 7), R("2317", 3), R("9999", 1)),            # 5 ＋ 0 ＋ 0，日期不同、交易所不同
         "D": E("D", "2026-12-23", R("8888", 9)),                                                          # 沒有共同
         "F": E("F", "2026-12-23", R("2330", 20), R("2317", 1), *[R(str(i), .5) for i in range(1, 11)])}    # 10 ＋ 5 ＋ 0，12 檔


def flow(app=APP):
    js = T28.HELPERS + "\n" + "\n".join(_grab(app, n) for n in ("ovCalc", "holdOv")) + """
const FILES = %s; let log = [], miss = 0; const App = { latest: { holdings: Object.fromEntries(Object.keys(FILES).map(c => [c, {}])) } };
const getJSON = async u => { log.push(u); if (miss && u.includes('/C.')) throw 1; return FILES[u.match(/etfs\\/(.*)\\.json/)[1]]; };
const box = { innerHTML: '' }, d = { open: false, dataset: { e: 'A' }, querySelector: () => box }, o = [];
(async () => { miss = 1; await holdOv(d); o.push([box.innerHTML, d.dataset.ok ?? null, App.hOv === d]); d.open = true; log = []; await holdOv(d); o.push(log.length); d.open = false; miss = 0;
  const p = holdOv(d); o.push(box.innerHTML); await p; o.push([box.innerHTML, d.dataset.ok, App.hOv === d, log]); log = []; await holdOv(d); o.push(log.length); console.log(JSON.stringify(o)); })();""" % json.dumps(FILES, ensure_ascii=False)
    return _node(js)


def check_flow(app=APP):
    """展開才讀、收合不讀、讀不到可以再試、讀過不再讀；由高到低；0 的寫在一起；日期不同才註明；前 10 檔與其餘。"""
    o = flow(app)
    if o is None:
        return True
    if o == "ERR":
        return False
    fail, shut, wait, (h, ok, keep, log), again = o
    D = re.findall(r"<details.*?</details>", h, re.S)
    if len(D) != 3 or "收合後再展開會重新讀取" not in fail[0] or fail[1:] != [None, False] or shut or "載入中" not in wait or again or ok != "A2026-12-23" or not keep or len(log) != 5:
        return False
    S = [TXT(x[:x.index("</summary>")]) for x in D]
    rows = lambda x: [[TXT(c) for c in re.findall(r"<td.*?</td>", r)] for r in re.findall(r"<tr[^>]*><td.*?</tr>", x)]
    f = rows(D[0])
    return (S == ["F 主動&lt;F 重疊 15.0% 共同 12 檔", "B 主動&lt;B 重疊 10.0% 共同 2 檔", "C 主動&lt;C 重疊 5.0% 共同 3 檔 持股日 12/22"]
            and len(f) == 10 and f[0] == ["名23302330", "10.00%", "20.00%"] and f[1][1:] == ["1.00%", "0.50%"] and "共同持股前 10 檔" in D[0] and "其餘 2 檔合計 0.5%" in D[0]
            and rows(D[1]) == [["名23302330", "10.00%", "6.00%"], ["名TSM USTSM US（海外）", "4.00%", "9.00%"]] and 'data-code="TSM' not in h and 'data-code="2330"' in D[1] and "前 10" not in D[1] and "其餘" not in D[1]
            and "沒有共同持股：D<" in h and '<a href="#/etf/B"' in D[1] and "undefined" not in h and "NaN" not in h
            and all(x in h for x in ("各取較小的權重後相加", "現金與期貨不算", "不放大成 100%", "不拆開", "代號與交易所都相同", "日期不同的另外註明")))


def check_real(app=APP):
    """實際的 etfs/*.json：兩兩都和另外算的一樣、交換結果相同、不超過較低的股票權重合計。"""
    J = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "site/data/etfs").glob("*.json"))}
    slim = {c: {"code": c, "sum": d["sum"], "rows": [{k: r[k] for k in ("c", "pw")} for r in d["rows"]]} for c, d in J.items()}
    o = _node(_grab(app, "ovCalc") + f"\nconst J = {json.dumps(slim)}, o = {{}}; for (const a in J) for (const b in J) if (a !== b) {{ const r = ovCalc(J[a], J[b]); o[a + b] = [r.X.length, r.v]; }} console.log(JSON.stringify(o));")
    if o is None or o == "ERR":
        return o is None
    W = {c: {r["c"]: r["pw"] or 0 for r in d["rows"]} for c, d in J.items()}
    for a, b in permutations(J, 2):
        X = W[a].keys() & W[b].keys()
        if o[a + b][0] != len(X) or abs(o[a + b][1] - sum(min(W[a][c], W[b][c]) for c in X)) > 1e-9 or o[a + b][1] > min(J[a]["sum"]["sw"], J[b]["sum"]["sw"]) + .1:
            return False
    return True


def check_wire(app=APP):
    h, c = _grab(app, "renderHoldings"), _grab(app, "onRowClick")
    return (h.index('id="hOv" data-e="${code}"') < h.index("<h2>持股異動</h2>") and "const ov = [App.hOv, $('#hOv')].find(o => o?.dataset && (o.dataset.ok === code + S.d || o.dataset.n === code + App.nav));" in h and "if (ov) $('#hOv').replaceWith(ov);" in h and "holdOv(" not in h
            and "e.target.closest('#hOv > summary');\n  if (ov) return holdOv(ov.parentNode);" in c
            and "看各檔持股，以及和其他主動 ETF 的重疊：${Object.keys(App.latest.holdings || {}).sort().map(c => `<a href=\"#/etf/${c}\"" in _grab(app, "renderActive"))


# ── R749：沒有持股資料的 ETF、搜尋 ──
def check_head(stk=STK):
    m = re.search(r"^ +(\$\{E && App\.latest\.holdings && .*本站沒有這檔的持股資料.*\})$", stk, re.M)
    if not m:
        return False
    o = _node("const f = (E, code, holdings) => { const App = { latest: { holdings } }; return `" + m[1] + "`; }; console.log(JSON.stringify([f({}, '0050', { A: 1, B: 1 }), f({}, 'A', { A: 1 }), f(null, '2330', { A: 1 }), f({}, '0050')]));")
    return o is None or o != "ERR" and TXT(o[0]) == "本站沒有這檔的持股資料，只收錄 2 檔主動 ETF →" and 'href="#/etf/active"' in o[0] and o[1:] == ["", "", ""]


def check_search(app=APP):
    qs = ["ETF持股", "ETF 持股", "成分股", "重疊", "持股重疊", "ETF重疊", "債券", "法說會", "籌碼"]
    o = T133.run(f"const A = tab(); return {json.dumps(qs, ensure_ascii=False)}.map(A.type);", app)
    return o is None or o != "ERR" and all("#/etf/active" in x for x in o[:6]) and o[6:] == [["#/etf"], ["#/today/ov"], ["#/help/chip"]]


# ── R750～R752：圖例 ──
def check_legend(app=APP):
    o = _node("let dark = false; const isDark = () => dark;\n" + _grab(app, "bubbleLegend") + "\nconst a = bubbleLegend(); dark = true; console.log(JSON.stringify([a, bubbleLegend()]));")
    if o is None:
        return True
    if o == "ERR":
        return False
    d, r = _grab(app, "drawBubble"), _grab(app, "renderBubble")
    C = re.findall(r"'(#\w{6})'", re.search(r"colorscale: \[.*\]\]", d)[0])
    G = [re.findall(r"#\w{6,8}", re.search(r"linear-gradient\(90deg,(.*?)\)", x)[1]) for x in o]
    return (len(C) == 3 and G == [C, [c + "d1" for c in C]] and round(.82 * 255) == 0xd1 and "opacity: isDark() ? .82 : 1" in d and "cmin: -4, cmax: 4" in d
            and re.findall(r"<span>(.*?)</span>", o[0]) == ["綠 跌 4% 以上", "灰 0%", "紅 漲 4% 以上"] and "位置看法人買賣超，顏色看股價；漲跌幅的數字在「清單」" in o[0]
            and r.count("${bubbleLegend()}<div id=\"bubble\"></div>") == r.count("bubbleLegend()") == 1 and "position" not in o[0])


def check_files(html=HTML, readme=README):
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK)))
            and readme.count("python3 tests/test_iter144.py ") == 1 and sum(x.startswith("- 第 144 輪") for x in readme.splitlines()) == 1)


def test_all():
    for f in (check_flow, check_real, check_wire, check_head, check_search, check_legend, check_files):
        assert f(), f.__name__
    new = "".join(_grab(APP, n) for n in ("ovCalc", "holdOv", "bubbleLegend")) + "".join(x for x in README.splitlines() if x.startswith("- 第 144 輪"))
    assert not [w for w in WORDS if w in new], [w for w in WORDS if w in new]


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    L = [
        ("取較大的", check_flow, APP, "m: Math.min(r.pw || 0", "m: Math.max(r.pw || 0"), ("只算這一檔的權重", check_real, APP, "m: Math.min(r.pw || 0, M.get(r.c))", "m: r.pw || 0"), ("沒有由高到低", check_flow, APP, "sort((x, y) => y.v - x.v), no", "slice(), no"),
        ("共同持股沒排序", check_flow, APP, ".sort((x, y) => y.m - x.m);", ";"), ("海外不看交易所", check_flow, APP, "new Map(B.rows.map(r => [r.c, r.pw || 0]))", "new Map(B.rows.map(r => [r.c.replace('LN', 'US'), r.pw || 0]))"),
        ("日期不同沒寫", check_flow, APP, "B.sum.d === A.sum.d ? ''", "1 ? ''"), ("收合也讀", check_flow, APP, "if (d.open || d.dataset.ok) return;", "if (d.dataset.ok) return;"), ("每次都重讀", check_flow, APP, "if (d.open || d.dataset.ok) return;", "if (d.open) return;"),
        ("讀不到沒說明", check_flow, APP, "收合後再展開會重新讀取", ""), ("海外可點", check_flow, APP, "${r.tw ? ` data-code=\"${esc(r.c)}\"` : ''}><td class=\"nm\"><b>${esc(r.n)}</b>", "${` data-code=\"${esc(r.c)}\"`}><td class=\"nm\"><b>${esc(r.n)}</b>"), ("名稱沒跳脫", check_flow, APP, "${esc(B.n)}　<b", "${B.n}　<b"),
        ("沒寫沒有共同的", check_flow, APP, "沒有共同持股：${no.join('、')}", ""), ("其餘算錯", check_flow, APP, "X.slice(10).reduce", "X.slice(9).reduce"), ("沒接點擊", check_wire, APP, "if (ov) return holdOv(ov.parentNode);", ""),
        ("換排序就收合", check_wire, APP, "$('#hOv').replaceWith(ov);", ";"), ("換檔也放回", check_wire, APP, "o.dataset.ok === code + S.d", "1"), ("彙總頁沒寫", check_wire, APP, "以及和其他主動 ETF 的重疊：", ""),
        ("有持股的也寫", check_head, STK, "App.latest.holdings && !App.latest.holdings[code] ?", "App.latest.holdings ?"), ("股票也寫", check_head, STK, "${E && App.latest.holdings && !", "${App.latest.holdings && !"), ("搜尋少成分股", check_search, APP, "etf成分股、", ""),
        ("圖例顏色不同", check_legend, APP, "90deg,#17804a", "90deg,#17804b"), ("紅綠寫反", check_legend, APP, "綠 跌 4% 以上", "綠 漲 4% 以上"), ("深色沒變", check_legend, APP, "isDark() ? 'd1' : ''", "''"), ("改了分級", check_legend, APP, "cmin: -4, cmax: 4", "cmin: -6, cmax: 6"), ("圖例沒放", check_legend, APP, "${bubbleLegend()}<div", "<div"),
        ("放大成 100%", check_real, APP, "v: X.reduce((s, r) => s + r.m, 0) }", "v: X.reduce((s, r) => s + r.m, 0) / Math.min(A.sum.sw, B.sum.sw) * 100 }"), ("清單也放圖例", check_legend, APP, "${bubbleList(groups)}</div>`", "${bubbleLegend()}${bubbleList(groups)}</div>`"), ("彙總頁連到個股頁", check_wire, APP, ".sort().map(c => `<a href=\"#/etf/", ".sort().map(c => `<a href=\"#/stock/"),
    ]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name
    print(f"  反證 {len(L) + 2} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
