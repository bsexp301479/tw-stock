"""第 116 輪（不連網、不連資料庫）：連續 20 秒沒有收到資料算連線失敗、離開再回來重新讀（R551）、比較頁略過讀不到的那檔（R552）、快捷鈕同類排前面與移除鈕（R553）。
在 node 執行 app.js 的讀取與換頁函式（假的 fetch；計時縮短 100 倍，20 秒 = 200 毫秒）與整份 compare.js（沿用第 48 輪的假畫面）；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter116.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter48 as T48  # noqa: E402
import test_iter109 as T109  # noqa: E402

APP, CMP, CSS, HTML, README = T109.APP, T109.CMP, (ROOT / "site/app.css").read_text(encoding="utf-8"), T109.HTML, T109.README
_grab, _node, _mut, RETRY = T109._grab, T109._node, T109._mut, T109.RETRY
NET, MISS = (f'<div class="empty" role="alert">{t}　{RETRY}</div>' for t in ("連線失敗，請檢查網路", "資料暫時讀不到，可能正在更新"))

# RULE[網址] = [[毫秒, 內容], …]：依序送出各段，null = 結束；沒有 null 就停在那裡不回應。第一段之前的毫秒 = 等回應開頭的時間
FETCH = r"""
const RT = setTimeout, W0 = ms => new Promise(r => RT(r, ms)), cuts = [];
setTimeout = (f, ms) => RT(f, ms === 20000 ? 200 : ms);
fetch = (u, o) => new Promise((ok, no) => { reqs.push(u); const R = RULE[u] || [[0, '{"u":1}'], [0, null]], enc = new TextEncoder(); let c = null;
  o.signal.addEventListener('abort', () => { cuts.push(u); const e = new Error('中斷'); no(e); try { c.error(e); } catch (x) { /* 已結束 */ } });
  (async () => { for (const [i, [ms, s]] of R.entries()) { await W0(ms); if (s === 'HANG') return; if (!i) ok({ ok: true, status: 200, headers: { get: () => 'application/json' }, body: new ReadableStream({ start(x) { c = x; } }) });
    try { s === null ? c.close() : c.enqueue(typeof s === 'string' ? enc.encode(s) : new Uint8Array(s)); } catch (e) { return; } } })(); });
"""
A, B = "data/stocks/A.json", "data/stocks/B.json"


def _run(app, body):
    keep, T109.ENV = T109.ENV, T109.ENV.replace("const fetch = async", "let fetch = async") + FETCH
    try:
        return T109._run(app, body)
    finally:
        T109.ENV = keep


def check_time(app=APP):
    """沒有回應、送到一半停住 → 連線失敗；重新載入後恢復；慢但一直有在傳、回應較晚 → 不誤判；結束後不留計時。"""
    o = _run(app, f"""
  RULE = {{ '{A}': [[0, 'HANG']] }}; let p = go('#/stock/A'); await W0(60); out.wait = view.innerHTML; await Promise.race([p, W0(400)]); out.hang = view.innerHTML; out.cut = cuts.join();
  RULE = {{}}; await go('#/stock/A'); out.ok = view.innerHTML;
  App.stockCache = {{}}; RULE = {{ '{A}': [[0, '{{"u"'], [0, 'HANG']] }}; p = go('#/stock/A'); await Promise.race([p, W0(400)]); out.stall = view.innerHTML;
  RULE = {{ '{A}': [[110, '{{"u":['], [110, '1,'], [110, '2,'], [110, '3]}}'], [0, null]] }}; await go('#/stock/A'); out.slow = [view.innerHTML, App.stockCache.A];
  RULE = {{ '{B}': [[0, '{{"n":"'], [0, [0xE5, 0x8F]], [5, [0xB0]], [0, '"}}'], [0, null]] }}; await go('#/stock/B'); out.utf = App.stockCache.B; cuts.length = 0; await W0(300); out.left = [cuts.length, reads.size, Object.keys(files).length];
  App.latest.x = 0; RULE = {{ 'data/latest.json': [[0, 'HANG']] }}; await Promise.race([getJSON('data/latest.json', true).catch(e => {{ out.bg = e.net; }}), W0(400)]);""")
    return o is None or o != "ERR" and o["wait"] == "舊" and o["hang"] == o["stall"] == NET and o["cut"] == A and o["ok"] == "A" and o["slow"] == ["A", {"u": [1, 2, 3]}] \
        and o["utf"] == {"n": "台"} and o["left"] == [0, 0, 0] and o.get("bg") is True


def check_back(app=APP):
    """離開再回來：中斷舊的、重新讀；同一頁同時要同一個檔只讀一次；讀完留著的持股檔不重讀；背景讀取不因換頁中斷。"""
    o = _run(app, f"""
  RULE = {{ '{A}': [[0, 'HANG']] }}; go('#/stock/A'); await W0(10); await go('#/watch'); RULE = {{ '{A}': [[40, '{{}}'], [0, null]] }}; go('#/stock/A'); await W0(10); getJSON('{A}'); await W0(60); out.back = [view.innerHTML, reqs.length, cuts.join()];
  reqs.length = 0; await Promise.all([getJSON('{B}'), getJSON('{B}')]); out.once = reqs.length;
  cuts.length = 0; await go('#/etf/E'); await go('#/watch'); await go('#/etf/E'); out.etf = [reqs.length, cuts.length];
  RULE = {{ 'data/latest.json': [[40, '{{}}'], [0, null]] }}; let bg = 0; getJSON('data/latest.json', true).then(() => {{ bg = 1; }}); await go('#/stock/B'); await W0(80); out.bg = [bg, cuts.length];""")
    return o is None or o != "ERR" and o["back"] == ["A", 2, A] and o["once"] == 1 and o["etf"] == [2, 0] and o["bg"] == [1, 0]


def test_time():
    assert check_time() and check_back()


# ─── 比較頁 ──────────────────────────────────────────────────────
def _page(cmp, cases):
    """cases = [代號, 讀不到的代號, 自選]；回傳各次的畫面、網址與丟出的錯誤。"""
    js = "\n".join([_grab(APP, n) for n in ("fmt", "sgn", "cls", "esc", "md")] + [_grab(T48.STK, "adjFactors")]) + "\n"
    dom = T48.DOM.replace("const loadStock = async (c, dir) => DATA[c];", "let BAD = []; const loadStock = async (c, dir) => { if (BAD.includes(c)) throw Object.assign(new Error('讀不到 ' + c), { net: true }); return DATA[c]; };")
    assert dom != T48.DOM
    return _node(js + f"const LL = {json.dumps(T48.NL)}, CASES = {json.dumps(cases)};" + dom + cmp + r"""
(async () => { const out = []; for (const [a, bad, w] of CASES) { location.hash = '#/compare/' + a + '/20'; BAD = bad; App.watch = new Set(w); el('#view').innerHTML = ''; let e = ''; await window.renderCompare(a, '20').catch(x => { e = x.message + x.net; }); out.push([E['#view'].innerHTML, location.hash, e]); }
  console.log(JSON.stringify(out)); })().catch(() => console.log('"ERR"'));""")


ALL = ["2330", "2454", "0050", "0056"]
W = ["2330", "2303", "0056", "3711", "00878"]


def check_skip(cmp=CMP):
    o = _page(cmp, [["2330,2454,0050", ["2454"], []], ["2330,2454,0050", [], []], ["2330,2454", ["2330", "2454"], []], [",".join(ALL), ["2330", "0050"], []], ["2330,2454,00981A", ["2454"], []]])
    if o is None or o == "ERR":
        return o is None
    chips = lambda h: re.findall(r'<span class="chip cmp-c">(?:<i class="cmp-dot" style="background:var\((--cmp\d)\)"></i>)?(\w+) .*?data-x="(\w+)"', h)
    rows = lambda h: re.findall(r'<tr><td><i class="cmp-dot" style="background:var\((--cmp\d)\)"></i><a href="#/stock/\w+"><b>[^<]+</b></a> <span class="muted small">(\w+)</span>', h)
    say = lambda s: f'<div class="small cmp-msg" role="alert">暫時讀不到 {s} 的資料，先比較其他檔　{RETRY}</div>'
    one, ok, none, two, no = o
    return (chips(one[0]) == [("--cmp1", "2330", "2330"), ("", "2454", "2454"), ("--cmp2", "0050", "0050")] and rows(one[0]) == [("--cmp1", "2330"), ("--cmp2", "0050")] and say("2454 聯發科") in one[0]
            and [x[1] for x in o] == ["#/compare/2330,2454,0050/20", "#/compare/2330,2454,0050/20", "#/compare/2330,2454/20", f"#/compare/{','.join(ALL)}/20", "#/compare/2330,2454/20"]
            and "暫時讀不到" not in ok[0] and len(rows(ok[0])) == 3 and none[0] == "" and none[2] == "讀不到 2330true" and [x[2] for x in (one, ok, two, no)] == [""] * 4
            and say("2330 台積電、0050 元大台灣50") in two[0] and rows(two[0]) == [("--cmp1", "2454"), ("--cmp2", "0056")] and "已滿 4 檔" in two[0]
            and "本站無法確認 00981A 的價格調整" in no[0] and rows(no[0]) == [("--cmp1", "2330")])


def check_quick(cmp=CMP):
    """已選的都是 ETF → ETF 在前；都是股票 → 股票在前；混合或空白 → 自選的順序。"""
    o = _page(cmp, [["0050", [], W], ["2454", [], W], ["2454,0050", [], W], ["", [], W], ["0050", [], ["2330", "2303", "3711", "2454", "00981A", "0056"]]])
    return o is None or o != "ERR" and [re.findall(r'data-add="(\w+)"', x[0]) for x in o] == [["0056", "00878", "2330", "2303", "3711"], ["2330", "2303", "3711", "0056", "00878"], W, W, ["00981A", "0056", "2330", "2303", "3711", "2454"]]


def check_css(css=CSS):
    r = re.search(r"\.cmp-x\{([^}]*)\}", css).group(1)
    return "min-width:36px;min-height:32px" in r and "align-self:stretch" in r and "margin:-3px -10px -3px 0" in r


def test_compare():
    assert check_skip() and check_quick() and check_css()


def test_files():
    for f, s in (("app.js", APP), ("compare.js", CMP), ("app.css", CSS)):
        assert f'{f}?v={hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]}"' in HTML, f
    assert README.count("python3 tests/test_iter116.py ") == 1 and README.count("- 第 116 輪資料沒回應時能恢復：") == 1


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("沒有逾時", check_time, APP, "t = setTimeout(stop, 20000)", "t = 0"), ("從頭算 20 秒", check_time, APP, "while (wait(), !(", "while (!("), ("收到回應就不再計時", check_time, APP, "while (wait(), !(", "while (clearTimeout(t), !("),
        ("逾時沒有中斷連線", check_time, APP, "delete files[url]; ac.abort(); };", "delete files[url]; };"), ("分段切到中文字", check_time, APP, ", { stream: true }", ""), ("結束後還在計時", check_time, APP, "finally { clearTimeout(t); reads", "finally { reads"),
        ("登記沒清掉", check_time, APP, "reads.delete(stop);", ""),
        ("離開後共用沒完成的", check_back, APP, "if (n !== nav) stop();", ""), ("同一頁也中斷", check_back, APP, "if (n !== nav) stop();", "stop();"), ("舊的清掉新的", check_back, APP, "!keep && !ac.signal.aborted", "!keep"),
        ("背景讀取被中斷", check_back, APP, "if (!bg) reads.set", "reads.set"),
        ("一檔失敗整頁失敗", check_skip, CMP, ".catch(e => { bad[c] = e; })", ""), ("全部失敗沒說明", check_skip, CMP, "  if (lost.length && !got.length) throw bad[lost[0]];\n", ""), ("顏色對錯檔", check_skip, CMP, "S.findIndex(s => s.c === c)", "list.indexOf(c)"),
        ("讀不到的從網址消失", check_skip, CMP, "list = list.filter(c => !no.includes(c));", "list = S.map(s => s.c);"), ("沒寫哪一檔", check_skip, CMP, "${lost.map(c => c + ' ' + esc(nm(c))).join('、')}", "一檔"),
        ("沒有同類在前", check_quick, CMP, ".sort((a, b) => same(b) - same(a))", ""), ("先取 8 檔才排", check_quick, CMP, ".sort((a, b) => same(b) - same(a)).slice(0, 8)", ".slice(0, 4).sort((a, b) => same(b) - same(a))"), ("混合也重排", check_quick, CMP, "list.every(x => st(x)", "[list[0]].every(x => st(x)"),
        ("移除鈕太小", check_css, CSS, "min-width:36px;min-height:32px", "min-height:32px"),
    ]
    miss = [name for name, f, s, a, b in rows if f(_mut(s, a, b))]
    assert not miss, miss
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
