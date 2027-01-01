"""第 109 輪（不連網、不連資料庫）：較慢的舊頁面不蓋掉新頁面（R518）、200 毫秒後才顯示「載入中…」（R519）、
失敗訊息與重新載入（R520）、screen.json 失敗不記住（R521）、圖表程式庫不擋網站啟動（R522）。
取出 app.js 等檔的函式在 node 執行，用假的 fetch 控制快慢與失敗；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter109.py
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, TOOLS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/tools.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
RETRY = '<button type="button" class="chip" data-retry>重新載入</button>'

ENV = r"""
const W = ms => new Promise(r => setTimeout(r, ms)), view = { innerHTML: '舊' }, scrolls = [], reqs = [], out = {};
let hash = '', RULE = {};                                            // RULE[網址] = [毫秒, 狀態, 內容型別]；狀態 0 = 連不上，'cut' = 內容中斷
const fetch = async u => { reqs.push(u); const [ms = 0, s = 200, t = 'application/json'] = RULE[u] || []; await W(ms); if (!s) throw new TypeError('Failed to fetch');
  return { ok: s === 200 || s === 'cut', status: s === 'cut' ? 200 : s, headers: { get: () => t }, body: new Response(s === 'cut' ? '{' : JSON.stringify({ u, codes: [], prices: {} })).body }; };
const location = { get hash() { return hash; } }, history = { state: null, replaceState(s, t, u) { this.state = s; if (u) hash = u; } };
const window = { renderStock: 1, renderTools: 1, renderHelp: 1, renderCompare: 1, scrollY: 0, scrollTo: (x, y) => { window.scrollY = y; scrolls.push(y); } }, document = { title: '', querySelectorAll: () => [] }, console_ = console;
const App = { nav: 0, stockCache: {}, latest: { stocks: { A: 1, B: 1 }, gone: {} } }, listNow = () => null, disposeFuturesChart = () => {}, $ = s => s === '#view' ? view : null;
console.error = () => {};
const checkNew = async () => {};                                       // 第 176 輪：新舊資料的核對在 test_iter176
const put = async (p, name) => { const d = await p; view.innerHTML = name; return d; };
const routes = { stock: c => put(loadStock(c), c), etf: c => put(getJSON(`data/etfs/${c}.json`), c), watch: () => { view.innerHTML = '自選'; }, bad: () => { throw new Error('<x>'); },
  rank: async a => { const S = await loadScreen(); view.innerHTML = a + (S ? '有' : '無'); } }, renderToday = routes.watch;
const go = h => { hash = h; history.state = null; return route(); };
"""


def _run(app, body):
    js = "\n".join(_grab(app, n) for n in ("esc", "files", "readJSON", "getJSON", "failHTML", "loadStock", "loadScreen", "scrollAt", "route", "redrawKeepScroll"))
    try:
        return _node(js + "\nlet scrollKey = null;\n" + ENV + "(async () => {" + body + "\nconsole.log(JSON.stringify(out)); process.exit(0); })().catch(() => { console.log('\"ERR\"'); process.exit(0); });")
    except Exception:  # noqa: BLE001 反證讓程式丟例外
        return "ERR"


# ─── R518 後來開的頁面才算數；R519 載入中 ──────────────────────────
def check_order(app=APP):
    o = _run(app, r"""
  const S = u => `data/stocks/${u}.json`, k0 = () => [view.innerHTML, hash, scrolls.length];
  RULE = { [S('A')]: [120], [S('B')]: [20] }; go('#/stock/A'); await W(10); go('#/stock/B'); await W(200); out.ab = k0();
  App.stockCache = {}; go('#/stock/A'); await W(10); go('#/watch'); await W(200); out.leave = k0(); out.key = !!scrollKey && history.state.k === scrollKey;
  RULE = { 'data/etfs/E.json': [60] }; go('#/etf/E'); await W(10); go('#/watch'); await W(100); out.etf = k0();
  RULE = { [S('A')]: [60, 0] }; App.stockCache = {}; go('#/stock/A'); await W(10); go('#/watch'); await W(100); out.fail = k0();          // 舊頁面的失敗也不蓋
  RULE = { 'data/screen.json': [60] }; App.screen = undefined; go('#/rank/x'); await W(10); go('#/rank/y'); await W(100); out.rank = k0();
  RULE = { [S('A')]: [100] }; App.stockCache = {}; reqs.length = 0; go('#/stock/A'); await W(20); go('#/watch'); await W(5); go('#/stock/A'); await W(120); out.again = [view.innerHTML, reqs.length];   // 第 116 輪：走開再回來會重新讀
  reqs.length = 0; await go('#/etf/E'); await go('#/etf/E'); await go('#/stock/A'); out.reuse = reqs.length;
  const n = App.nav; let bg = 0; getJSON('data/latest.json', true).then(() => { bg = 1; }); App.nav++; await W(20); out.bg = bg;""")
    if o is None:
        return True
    return o != "ERR" and [o[k][:2] for k in ("ab", "leave", "etf", "fail", "rank")] == [["B", "#/stock/B"], ["自選", "#/watch"], ["自選", "#/watch"], ["自選", "#/watch"], ["y有", "#/rank/y"]] \
        and [o[k][2] for k in ("ab", "leave", "etf", "fail", "rank")] == [1, 2, 3, 4, 5] and o["key"] and o["again"] == ["A", 2] and o["reuse"] == 0 and o["bg"] == 1


def check_loading(app=APP):
    o = _run(app, r"""
  RULE = { 'data/stocks/A.json': [450], 'data/stocks/B.json': [30] }; const p = go('#/stock/A'); await W(100); out.a = view.innerHTML; out.key = scrollKey; await W(180); out.b = view.innerHTML; await p; out.c = view.innerHTML; await W(250); out.d = view.innerHTML;
  await go('#/stock/B'); await W(250); out.fast = view.innerHTML; App.stockCache = {}; go('#/stock/A'); await W(5); await go('#/watch'); await W(250); out.left = view.innerHTML;
  window.scrollY = 700; await redrawKeepScroll(); out.y = window.scrollY;                                           // 換色調：位置不變
  App.stockCache = {}; RULE = { 'data/stocks/B.json': [60] }; window.scrollY = 700; go('#/stock/B'); await W(10); await redrawKeepScroll(); out.y2 = [view.innerHTML, window.scrollY];""")
    if o is None:
        return True
    L = '<div class="loading" role="status">載入中…</div>'
    return o != "ERR" and [o[k] for k in "abcd"] == ["舊", L, "A", "A"] and o["key"] is None and o["fast"] == "B" and o["left"] == "自選" and o["y"] == 700 and o["y2"] == ["B", 0]


def test_order():
    assert check_order() and check_loading()


# ─── R520 失敗訊息；R521 screen.json ─────────────────────────────
def check_fail(app=APP):
    o = _run(app, r"""
  const u = 'data/stocks/A.json', t = async (...r) => { RULE = { [u]: [0, ...r] }; App.stockCache = {}; await go('#/stock/A'); return view.innerHTML; };
  out.net = [await t(0), await t(500), await t(503), await t('cut')]; out.miss = [await t(404), await t(200, 'text/html; charset=utf-8')]; await go('#/bad'); out.bug = view.innerHTML; out.ok = await t(200);
  RULE = { 'data/screen.json': [0, 0] }; App.screen = undefined; await go('#/rank/x'); out.s1 = [view.innerHTML, App.screen, App.screenErr.net]; reqs.length = 0; await loadScreen(); out.once = reqs.length;
  RULE = {}; await go('#/rank/x'); out.s2 = view.innerHTML; out.slow = App.slow === undefined;""")
    if o is None:
        return True
    box = lambda s: f'<div class="empty" role="alert">{s}　{RETRY}</div>'
    return o != "ERR" and o["net"] == [box("連線失敗，請檢查網路")] * 4 and o["miss"] == [box("資料暫時讀不到，可能正在更新")] * 2 and o["bug"] == box("載入失敗：&lt;x&gt;") \
        and o["ok"] == "A" and o["s1"] == ["x無", None, True] and o["once"] == 0 and o["s2"] == "x有" and o["slow"]


def check_pages(app=APP, stk=STK, cmp=CMP, tools=TOOLS):
    """各頁接上：清單有的股票不寫「找不到」；排行不換成別的；比較頁、工具頁、類股走勢、自選都能重新載入。"""
    rk, init, tl = _grab(app, "renderRank"), _grab(app, "init"), _grab(tools, "tlLoad")
    order = lambda s, *a: all(x in s for x in a) and [s.index(x) for x in a] == sorted(s.index(x) for x in a)
    return (order(stk, "if (e.net || s || App.latest.gone?.[code]) throw e;", "找不到 ${esc(q)} 的資料")
            and "const avail = RANKS; " in rk and order(rk, "if (!src) {", "} else if (!S) {\n    table = failHTML(App.screenErr);", "} else {")
            and "${!S ? failHTML(App.screenErr)" in _grab(app, "renderHl") and "${failHTML(App.screenErr)}</section>" in _grab(app, "renderScreen")
            and "if (!H && App.err?.net) { box.innerHTML = failHTML(App.err); return; }" in _grab(app, "sxDraw") and "data-retry" in _grab(app, "renderWatch")
            and "closest('[data-retry]')) App.latest ? route() : init(true);" in init and "e.net ? failHTML(e) : '<div class=\"empty\">找不到 data/latest.json" in init
            and "['click', 'change'].forEach(t => document.addEventListener(t, e => { if (App.slow && e.target.closest('#view .seg, #view select')) { e.preventDefault(); e.stopPropagation(); } }, true));" in init
            and "  if (again !== true) {" in init and "getJSON('data/latest.json', true)" in _grab(app, "recheckLatest") and "if (e.net) throw e; return null;" in cmp and "window.redrawKeepScroll?.();" in cmp and "'#/compare//' + v" in cmp
            and order(tl, "TL.code = TL.info = null;", "if (e.net || e.miss) throw e;", "TL.code = code;"))


def test_fail():
    assert check_fail() and check_pages()


# ─── R522 圖表程式庫 ────────────────────────────────────────────
def check_lib(app=APP):
    js = _grab(app, "libGo") + "\n" + _grab(app, "libWait") + r"""
const App = { nav: 1 }, document = { createElement: () => ({ dataset: {}, addEventListener() {} }) }, W = ms => new Promise(r => setTimeout(r, ms)), out = {}; let box, s, n = 0;
const $ = q => q === '#lib' ? s : q === '#box' ? box : null, reset = () => { box = { innerHTML: '', isConnected: true }; s = { dataset: {}, on: {}, addEventListener(t, f) { (this.on[t] = this.on[t] || []).push(f); }, fire(t) { (this.on[t] || []).forEach(f => f()); } }; n = 0; };
const w = () => libWait('lib', '#box', () => { n++; box.innerHTML += '圖'; });
(async () => {
  reset(); w(); out.a = box.innerHTML; await W(230); out.b = box.innerHTML; s.fire('load'); out.c = [box.innerHTML, n];
  reset(); w(); s.fire('load'); await W(230); out.d = box.innerHTML;
  reset(); w(); s.fire('error'); await W(230); out.e = [box.innerHTML, n]; reset(); s.dataset.bad = s.dataset.nav = '1'; w(); await W(230); out.f = box.innerHTML; reset(); s.dataset.ran = s.dataset.nav = '1'; w(); await W(230); out.h = box.innerHTML;
  reset(); w(); box.isConnected = false; s.fire('load'); out.g = n; libWait('lib', '#none', w);
  reset(); s.dataset.bad = '1'; s.dataset.nav = '0'; s.getAttribute = () => 'u'; s.replaceWith = x => { s = x; }; w(); out.i = [s.src, s.id, s.dataset.nav, box.innerHTML]; s.onerror(); w(); out.j = box.innerHTML; console.log(JSON.stringify(out)); process.exit(0);
})().catch(() => { console.log('"ERR"'); process.exit(0); });"""
    try:
        o = _node(js)
    except Exception:  # noqa: BLE001
        return False
    if o is None:
        return True
    bad = '<div class="empty">圖表元件載入失敗，請檢查網路　<button type="button" class="chip" data-reload>重新整理</button></div>'
    return o != "ERR" and o["a"] == "" and "圖表載入中…" in o["b"] and o["c"] == ["圖", 1] and o["d"] == "圖" and o["e"] == [bad, 0] and o["f"] == o["h"] == o["j"] == bad and o["i"] == ["u", "lib", 1, ""] and o["g"] == 0


def check_wire(app=APP, stk=STK, cmp=CMP, html=HTML):
    """每一處畫圖的地方都會等；兩個程式庫用 async，網站自己的程式仍用 defer。"""
    calls = [(app, "drawFutures", "'libLC', '#fC'"), (app, "drawOI", "'libLC', '#oiC'"), (app, "drawBubble", "'libPlotly', '#bubble'"), (app, "sxDraw", "'libLC', '#sxC'"),
             (stk, "renderBand", "'libLC', '#bandC'"), (stk, "buildCharts", "'libLC', '#kC'"), (stk, "buildChip", "'libLC', '#view .chart-box'"),
             (stk, "renderRevenueYoY", "'libPlotly', '#revC'"), (stk, "drawRevenue", "'libPlotly', '#revC'")]
    tag = re.findall(r'<script data-src="(https://[^"]+)"([^>]*)>', html)   # 第 180 輪：兩個都是要畫圖時才下載
    return (all(_grab(s, f).count(x) == 1 for s, f, x in calls) and cmp.count("'libLC', '#cmpC', () => { App.cmpMsg = msg; redrawKeepScroll(); }") == 1
            and [(("plotly" in u), a) for u, a in tag] == [(True, ' id="libPlotly" onload="this.dataset.ran=1" onerror="this.dataset.bad=1" async integrity="sha384-wQ3lfCxuvLfhHGiSdHF5+e3NZ1zNwEMd8/nII+K7VKChF9llO/OwOcn/aVRkB7az" crossorigin="anonymous"'), (False, ' id="libLC" onload="this.dataset.ran=1" onerror="this.dataset.bad=1" async integrity="sha384-OK7vELvjHdhUFi31JYioPIcRHTROLdcDa6ZsNWgvgLaKj+9JqhU0Ad8g4wz3CXjA" crossorigin="anonymous"')]
            and len(re.findall(r'<script src="\w+\.js\?v=\w{8}" defer>', html)) == 5)


def test_lib():
    assert check_lib() and check_wire()


def check_files(html=HTML, readme=README):
    return (all(f'{f}?v={SHA(s)}"' in html for f, s in (("app.js", APP), ("stock.js", STK), ("compare.js", CMP), ("tools.js", TOOLS))) and html.count("?v=") == 6
            and readme.count("python3 tests/test_iter109.py ") == 1 and readme.count("- 第 109 輪網路慢或中斷時：") == 1)


def test_files():
    assert check_files()


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("舊頁面蓋掉新頁面", check_order, APP, "if (!bg && nav !== App.nav)", "if (false)"), ("換頁沒加序號", check_order, APP, "  App.nav++;", "  "), ("背景讀取也停住", check_order, APP, "!bg && nav", "nav"),
        ("重複讀同一個檔", check_order, APP, "files[url] = files[url] || readJSON(url, bg)", "readJSON(url, bg)"), ("持股檔沒留著", check_order, APP, "keep = url.startsWith('data/etfs/');", ""),
        ("沒有載入中", check_loading, APP, "view.innerHTML = '<div class=\"loading\" role=\"status\">載入中…</div>'; }, 200)", "}, 200)"), ("立刻顯示載入中", check_loading, APP, "</div>'; }, 200);   // F109-2", "</div>'; }, 0);   // F109-2"),
        ("畫好後又蓋掉", check_loading, APP, "App.slow = clearTimeout(App.slow);", ""), ("換頁沒清計時", check_loading, APP, "  clearTimeout(App.slow);\n", ""), ("位置用到舊頁面的", check_loading, APP, "App.slow ? null : window.scrollY", "window.scrollY"),
        ("5xx 當作沒有檔", check_fail, APP, "net = r.status >= 500;", "net = false;"), ("內容中斷當作沒有檔", check_fail, APP, "    net = true;\n    const d", "    const d"), ("首頁 HTML 當作連線失敗", check_fail, APP, " || /html/.test(r.headers.get('content-type'))", ""),
        ("失敗後一直沒有排行", check_fail, APP, "if (App.screen === null) App.screen = undefined;", ""), ("同一頁一直重讀", check_fail, APP, "App.screen = null; App.screenErr", "App.screenErr"), ("沒有按鈕", check_fail, APP, " data-retry>", ">"),
        ("沒有跳脫", check_fail, APP, "'載入失敗：' + esc(e?.message)", "'載入失敗：' + e?.message"), ("失敗沒處理", check_fail, APP, "view.innerHTML = failHTML(e);", ""),
        ("排行換成別的", check_pages, APP, "const avail = RANKS; ", "const avail = RANKS.filter(r => !r[4] || S); "), ("latest 不能重試", check_pages, APP, " : init(true);", " : 0;"),
        ("程式庫載完沒畫", check_lib, APP, "box.innerHTML = ''; draw();", "box.innerHTML = '';"), ("載入中的字還在", check_lib, APP, "box.innerHTML = ''; draw();", "draw();"), ("已換頁還畫", check_lib, APP, "if (!box.isConnected) return; const k", "const k"),
        ("先失敗的沒說明", check_lib, APP, "if (s.dataset.bad || s.dataset.ran) return", "if (s.dataset.ran) return"), ("載完卻不能用沒說明", check_lib, APP, "if (s.dataset.bad || s.dataset.ran) return", "if (s.dataset.bad) return"), ("換頁後不再試", check_lib, APP, "+s.dataset.nav !== App.nav", "false"), ("同一頁一直重試", check_lib, APP, "+s.dataset.nav !== App.nav", "true"),
        ("重試時重複註冊", check_pages, APP, "if (again !== true) {", "{"),
        ("舊畫面的切換按鈕還會改網址", check_pages, APP, "'click', 'change'].forEach", "'x'].forEach"), ("失敗沒說明", check_lib, APP, "clearTimeout(t); bad(); });", "clearTimeout(t); });"), ("期貨圖不等", check_wire, APP, "'libLC', '#fC'", "'', ''"),
    ]
    miss = [name for name, f, s, a, b in rows if f(_mut(s, a, b))]
    assert not miss, miss
    kw = [("清單有卻寫找不到", check_pages, "stk", STK, "e.net || s || ", "e.net || "), ("比較頁連不上寫沒有檔", check_pages, "cmp", CMP, "if (e.net) throw e; ", ""), ("清空後期間不見", check_pages, "cmp", CMP, "'#/compare//' + v", "'#/compare'"),
          ("工具頁重試不重讀", check_pages, "tools", TOOLS, "TL.code = TL.info = null;", "TL.code = code; TL.info = null;"), ("K 線不等", check_wire, "stk", STK, "'libLC', '#kC'", "'', ''"),
          ("比較圖不等", check_wire, "cmp", CMP, "'libLC', '#cmpC'", "'', ''"), ("程式庫擋住啟動", check_wire, "html", HTML, ' id="libLC" onload="this.dataset.ran=1" onerror="this.dataset.bad=1" async', " defer"),
          ("版號不對", check_files, "html", HTML, "app.js?v=", "app.js?v=0"), ("README 沒寫", check_files, "readme", README, "- 第 109 輪", "- ")]
    miss = [name for name, f, k, s, a, b in kw if f(**{k: _mut(s, a, b)})]
    assert not miss, miss
    print(f"  反證 {len(rows) + len(kw)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
