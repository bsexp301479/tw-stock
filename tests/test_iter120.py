"""第 120 輪（不連網、不連資料庫）：主動 ETF 持股表的 20 日增減與近 60 個持股日小圖（R568～R572）、從個股頁過來時捲到那一檔並標示（R573）。
取出 app.js 的函式在 node 執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter120.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CSS, HTML, README = SRC("site/app.js"), SRC("site/stock.js"), SRC("site/app.css"), SRC("site/index.html"), SRC("README.md")
_grab, _node, _mut = T56._grab, T56._node, T52._mut
TXT = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", h)).strip()

DATES = lambda n: [f"2026-{11 + (i // 30):02d}-{i % 30 + 1:02d}" for i in range(n)]


def _row(c, s, pw=1.0, tw=1, **k):
    """和匯出 holding_table 同一個算法的一列。"""
    at = lambda i: (s[i] or 0) if len(s) >= -i else None
    d = lambda i: None if at(i) is None else s[-1] - at(i)
    return {"c": c, "n": "名" + c, "tw": tw, "s": s, "w": [pw] * len(s), "l": s[-1], "pw": pw, "d1": d(-2), "w1": 0.1, "d5": d(-6), **k}


def _case(n, rows, **k):
    ds = DATES(n)
    return {"n": "主動測試", "m": "TWSE", "delay": 0, "trust": "統一", "dates": ds, "sum": {"d": ds[-1], "nav": 1, "nu": 1, "n": len(rows), "sw": 1, "fl": 0, "fa": 0}, "rows": rows, "out": [], **k}


def _run(cases, app=APP):
    """cases：[持股檔, 排序, hit, go] → [畫面, 捲動的選擇器, App.holdAll, 換排序後的畫面, 換排序後又捲動的次數, 換網址的紀錄, 讀檔失敗時換網址的紀錄]。"""
    js = T28.HELPERS + "\n" + "\n".join(_grab(app, n) for n in ("HOLD_SORT", "pmT", "noteHTML", "renderHoldings")) + """
Array.prototype.at = function (i) { return this[i < 0 ? this.length + i : i]; };
let sort, seg, scr, H, log, miss; const history = { state: 1, replaceState: (...a) => log.push(a) }; const view = { innerHTML: '', addEventListener() {}, querySelectorAll: () => [] };
const $ = s => s === '#view' ? view : s === '#holdMore' ? null : { scrollIntoView(o) { scr.push([s, o.block]); } };
const document = { title: '' }, location = { replace() {} }, onRowClick = () => {}, onSeg = (id, f) => { seg = f; }, requestAnimationFrame = f => f();
const segHTML = (id, o, v) => `<div id="${id}">${o.map(x => x.join(':')).join('|')}</div>`, localStore = (k, d, v) => { if (v !== undefined) sort = v; return sort; };
const App = { latest: { date: '2026-12-22', holdings: { X: 1 }, etfs: { rows: {} } } }, getJSON = async () => { if (miss) throw 1; return H; };
(async () => { const out = []; for (const [h, by, hit, go] of CASES) { App.holdAll = false; scr = []; log = []; sort = by; H = h; await renderHoldings('X', hit, go);
  const r = [view.innerHTML, [...scr], App.holdAll]; seg('d1'); await new Promise(f => setTimeout(f, 0)); const l = [...log]; log = []; miss = 1; await renderHoldings('X', hit, go).catch(() => {}); miss = 0; out.push([...r, view.innerHTML, scr.length, l, log]); } console.log(JSON.stringify(out)); })();""".replace("CASES", json.dumps(cases))
    return _node(js)


def _cells(h):
    """{代號: 各欄文字}（持股表）。"""
    t = h[h.index("<h2>持股</h2>"):]
    return {re.search(r"<span>(\w+)", r)[1]: [TXT(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in re.findall(r"<tr[^>]*><td class=\"nm\">.*?</tr>", t, re.S)}


def check_d20(app=APP):
    """往前第 20 個持股日；當時沒有持有以 0 計；中途出清再持有只比兩端；20 個持股日（第 20 天前不存在）寫 --；可依 20 日排序。"""
    flat, neg = [900] * 5 + [500] + [300] * 19 + [200], [1000] * 6 + [100] * 20
    new, gap = [None] * 20 + [70] * 6, [50] * 6 + [None] * 10 + [80] * 10
    a = _case(26, [_row("1111", flat), _row("2222", neg), _row("3333", new), _row("4444", gap)])
    o = _run([[a, "pw"], [a, "d20"], [_case(20, [_row("1111", [1] * 19 + [5])]), "pw"], [_case(21, [_row("1111", [1] * 20 + [5])]), "pw"]], app)
    if o is None:
        return True
    if o == "ERR":
        return False
    c = [_cells(x[0]) for x in o]
    return ([c[0][k][-1] for k in ("1111", "2222", "3333", "4444")] == ["-300", "-900", "+70", "+30"] and list(c[1]) == ["3333", "4444", "1111", "2222"]
            and c[2]["1111"][-2:] == ["+4", "--"] and c[3]["1111"][-1] == "+4" and "20 日：" not in o[2][0] and f"；20 日：相對 {DATES(26)[-21][5:].replace('-', '/')}" in o[0][0]
            and "d1:1 日增減|d20:20 日增減" in o[0][0] and "<th>5 日增減</th><th>20 日增減</th></tr>" in o[0][0])


def check_line(app=APP):
    """由 0 畫起：最多 = 頂、一半 = 中間、沒有持有 = 底；全 0 不出錯；文字有起訖、最多最少、沒有持有的日數與單位；只有一個持股日不畫。"""
    o = _run([[_case(5, [_row("1111", [1000, 2000, None, 0, 1000]), _row("2222", [0] * 5), _row("33", [7000] * 5, tw=0)]), "pw"], [_case(1, [{**_row("1111", [5]), "d1": None, "d5": None}]), "pw"]], app)
    if o is None:
        return True
    if o == "ERR":
        return False
    h, sp = o[0][0], re.findall(r'<span class="h-sp" role="img" title="([^"]*)"><svg class="spark"[^>]*aria-hidden="true"><polyline points="([^"]*)"', o[0][0])
    return (len(sp) == 3 and sp[0] == ("近 5 個持股日：11/01 1,000 張，11/05 1,000 張；最多 2,000、最少 0，其中 1 日沒有持有", "0.0,17.0 25.0,2.0 50.0,32.0 75.0,32.0 100.0,17.0")
            and {p.split(",")[1] for p in sp[1][1].split()} == {"32.0"} and {p.split(",")[1] for p in sp[2][1].split()} == {"2.0"} and sp[2][0] == "近 5 個持股日：11/01 7,000 股，11/05 7,000 股；最多 7,000、最少 7,000"
            and "持有，近 5 日</th>" in h and "h-sp" not in o[1][0] and "<th>持有</th>" in o[1][0] and all(x not in h + o[1][0] for x in ("NaN", "undefined", "Infinity")))


def check_tiny(app=APP):
    """收合的低權重持股：20 日有增減的檔數寫在按鈕下方；都沒有時不寫。"""
    z = lambda c, first: _row(c, [first] * 6 + [1] * 20, 0.0)
    o = _run([[_case(26, [_row("1111", [5] * 26), z("2222", 900), z("3333", 1)]), "pw"], [_case(26, [_row("1111", [5] * 26), z("3333", 1)]), "pw"]], app)
    if o is None:
        return True
    return (o != "ERR" and '另有 2 檔權重未滿 0.005%　展開 ▾</button><div class="muted small">其中 1 檔 20 日有增減</div></td>' in o[0][0]
            and "檔 20 日有增減" not in o[1][0] and "展開 ▾</button></td>" in o[1][0])


def check_hit(app=APP):
    """帶代號：標示那一列並捲過去；在收合的低權重裡要先展開；換排序時標示留著、不再捲；沒有這一檔、沒帶代號時不標示。讀到檔案後網址換回 #/etf/代號一次；讀檔失敗（QA120-1）、沒帶代號時不動網址。"""
    a = _case(26, [_row("1111", [5] * 26), _row("2222", [1] * 26, 0.0)])
    o = _run([[a, "pw", "1111", "1111"], [a, "pw", "2222", "2222"], [a, "pw", "9999", "9999"], [a, "pw"]], app)
    if o is None:
        return True
    if o == "ERR":
        return False
    hit = lambda h: re.findall(r'<tr data-code="(\d+)" class="([^"]*q-hit)"( hidden)?>', h)
    go = [["#view tr.q-hit", "center"]]
    return ([hit(x[0]) for x in o] == [[("1111", "q-hit", "")], [("2222", "hold-z q-hit", "")], [], []]
            and [x[2] for x in o] == [False, True, False, False] and o[0][1] == go and o[1][1] == go and o[3][1] == []
            and len(hit(o[0][3])) == 1 and o[0][4] == 1
            and [x[5] for x in o] == [[[1, "", "#/etf/X"]]] * 3 + [[]] and not any(x[6] for x in o))


def check_route(app=APP, stk=STK):
    """個股頁的連結帶代號；路由把代號傳給持股頁。"""
    m = re.search(r"^  etf: (.*?),   // 第 7 輪", app, re.M)
    o = m and _node("const renderActive = () => 'A', renderEtf = () => 'E', renderHoldings = (...a) => a;"
                    f"const f = {m[1]}; console.log(JSON.stringify([f('X', '2330'), f('X'), f('active', '1'), f()]));")
    return 'href="#/etf/${a.e}/${code}"' in stk and (o is None and m is not None or o == [["X", "2330", "2330"], ["X", None, None], "A", "E"])


def check_view(app=APP, css=CSS):
    """手機不顯示 1 日權重變化（依它排序時顯示）；小圖在手機換到數字下方；標示只用在有代號的列；頁尾寫清楚口徑；小圖用中性色。"""
    a = _case(26, [_row("1111", [5] * 26)])
    o = _run([[a, "pw"], [a, "w1"]], app)
    ok = o is None or o != "ERR" and [len(re.findall(r'class="w-c[ "]', x[0])) for x in o] == [2, 0] and 'stroke="var(--blue)"' in o[0][0] and all(s in o[0][0] for s in (
        "1 日、5 日、20 日與小圖都數持股日（投信有公布持股清單的日子）；基準日沒有持有以 0 計", "小圖由 0 畫起。配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算，數量會跳動而權重幾乎不變。", "申購多的日子增持會偏多"))
    return (ok and "@media (max-width:720px){.h-sp{float:none;display:block;" in css and "@media (min-width:721px) and (max-width:1020px){.tbl:has(.h-sp) td.nm{white-space:normal}}" in css
            and ".tbl tr[data-code].q-hit>td:first-child{box-shadow:inset 3px 0 0 var(--blue)}" in css)


def check_files(html=HTML, readme=README):
    sha = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    line = [x for x in readme.splitlines() if x.startswith("- 第 120 輪主動 ETF 持股變化：")]
    return (all(f'{f}?v={sha(s)}"' in html for f, s in (("app.js", APP), ("stock.js", STK), ("app.css", CSS))) and len(line) == 1
            and readme.count("python3 tests/test_iter120.py ") == 1 and not [w for w in T75.WORDS if w in line[0]])


def test_d20():
    assert check_d20()


def test_line_tiny():
    assert check_line() and check_tiny()


def test_hit_route():
    assert check_hit() and check_route()


def test_view_files():
    assert check_view() and check_files()


def test_real_data():
    """實際匯出的每一檔：用每日數量 s 另外算 1、5、20 日，三欄都和畫面一致；每列都有小圖，終點 = 目前持有。"""
    hs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "site/data/etfs").glob("*.json"))]
    o = _run([[h, "pw"] for h in hs]) if hs else None
    if o is None:
        return
    assert o != "ERR"
    k = 0
    for h, x in zip(hs, o):
        rows = re.findall(r"<tr[^>]*><td class=\"nm\">.*?</tr>", x[0][x[0].index("<h2>持股</h2>"):].split("<h2>出清</h2>")[0], re.S)
        by = {TXT(re.search(r"<span>(.*?)</span>", r)[1]).replace("（海外）", ""): r for r in rows}
        assert len(by) == len(h["rows"]), h["code"]
        for r in h["rows"]:
            td, s = [TXT(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", by[r["c"]], re.S)], r["s"]
            want = [f"{s[-1] - (s[-n - 1] or 0):+,}".replace("+0", "0") if len(s) > n else "--" for n in (1, 5, 20)]
            assert [td[3], td[5], td[6]] == want, (h["code"], r["c"], td, want)
            assert len(s) < 2 or f" {s[-1]:,} {'張' if r['tw'] else '股'}；最多" in by[r["c"]], (h["code"], r["c"])
            k += 1
    print(f"  {len(hs)} 檔 ETF、{k} 列和每日數量一致")


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("20 日差一天", check_d20, "r.l - (r.s.at(-21) || 0)", "r.l - (r.s.at(-20) || 0)"), ("新進不以 0 計", check_d20, "(r.s.at(-21) || 0) : null", "(r.s.at(-21) || r.l) : null"),
        ("不足 20 日用第一天", check_d20, "N > 20 ? H.dates.at(-21) : null", "H.dates.at(-21) || H.dates[0]"), ("排序沒有 20 日", check_d20, "['d20', '20 日增減'], ", ""), ("沒寫基準日", check_d20, "${d20 ? `；20 日：相對 ${md(d20)}` : ''}", ""),
        ("小圖不從 0 起", check_line, "32 - x / (hi || 1) * 30", "32 - (x - Math.min(...v)) / (hi - Math.min(...v) || 1) * 30"), ("沒有持有的日子略過", check_line, "r.s.map(x => x || 0)", "r.s.filter(x => x != null)"),
        ("全 0 出錯", check_line, "(hi || 1)", "hi"), ("沒寫沒有持有的日數", check_line, "${no ? `，其中 ${no} 日沒有持有` : ''}", ""), ("沒有文字替代", check_line, ' role="img" title="近', ' data-t="近'), ("一天也畫", check_line, "if (!(r.s?.length > 1)) return '';", ""),
        ("沒寫收合的有增減", check_tiny, "${nz20 ? `<div", "${0 ? `<div"), ("收合的檔數算錯", check_tiny, "tiny(r) && r.d20", "tiny(r)"),
        ("沒標示", check_hit, " : r.c === hit ? ' class=\"q-hit\"' : ''", " : ''"), ("低權重沒展開", check_hit, "if (go && rows.some(r => r.c === hit && tiny(r))) App.holdAll = true;", ""), ("沒捲", check_hit, "  if (go) requestAnimationFrame", "  if (0) requestAnimationFrame"),
        ("換排序又捲", check_hit, "renderHoldings(code, hit); });", "renderHoldings(code, hit, hit); });"), ("換排序標示不見", check_hit, "renderHoldings(code, hit); });", "renderHoldings(code); });"),
        ("網址沒換回", check_hit, "if (go) history.replaceState(history.state, '', '#/etf/' + code);", ""), ("讀檔前就換網址", check_hit, "  // 不在支援清單就不請求", "  if (go) history.replaceState(history.state, '', '#/etf/' + code); go = go;  // 不在支援清單就不請求"), ("路由沒傳代號", check_route, "renderHoldings(code, hit, hit)", "renderHoldings(code)"),
        ("手機沒隱藏", check_view, "by === 'w1' ? '' : 'w-c '", "''"), ("依它排序也隱藏", check_view, "by === 'w1' ? '' : 'w-c '", "'w-c '"), ("沒寫分割", check_view, "配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算，數量會跳動而權重幾乎不變。", ""),
    ]
    miss = [n for n, f, a, b in rows if f(_mut(APP, a, b))]
    miss += [n for n, ok in (("連結沒帶代號", check_route(stk=_mut(STK, "#/etf/${a.e}/${code}", "#/etf/${a.e}"))), ("手機小圖沒換行", check_view(css=_mut(CSS, ".h-sp{float:none;display:block;", ".h-sp{"))),
                             ("平板名稱不換行", check_view(css=_mut(CSS, ".tbl:has(.h-sp) td.nm{white-space:normal}", ""))), ("版號", check_files(HTML.replace("app.css?v=", "app.css?v=0"))), ("README", check_files(readme=""))) if ok]
    assert not miss, miss
    print(f"  反證 {len(rows) + 5} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
