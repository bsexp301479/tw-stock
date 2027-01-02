"""第 121 輪（不連網、不連資料庫）：族群成分股的「表現」「基本面」欄位（R574～R576）、標示剛看的那一檔（R577）、從選股、排行、新訊號、族群看上一檔／下一檔（R578、R579）、選取狀態（R580）。
在 node 載入整份 app.js（假的瀏覽紀錄與表格，沿用第 117 輪的 open()）；最後的 test_contrast 把原始碼改壞（反證），確認對應的情境會失敗。

  python3 tests/test_iter121.py
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter117 as T117  # noqa: E402

APP, STK, TOOLS, HTML, README = T117.APP, T117.STK, T117.TOOLS, T117.HTML, T117.README
_mut = T117._mut

JS = T117.JS[:T117.JS.index("// 假的持股表")] + r"""
const tr = (c, hid) => ({ dataset: { code: c }, offsetParent: hid ? null : {} });
// 清單頁：T.rows = 畫面上的列
function lists() { const T = open(); T.rows = []; T.sel = []; T.view.querySelectorAll = s => { T.sel.push(s); return s === 'tr[data-code]:not(.hl-sub)' ? T.rows : []; };
  T.run('routes.rank = routes.bubble = () => {}'); T.on = () => T.run("App.wOn && App.wOn.n + ' ' + App.wOn.c.join()"); return T; }
// 成分股表：box 只認得「哪一欄排序」與整張表
function cols() { const T = open(); T.key = []; T.c.document.createElement = () => { const b = { innerHTML: '', querySelector: () => t }, t = { get innerHTML() { return b.innerHTML.replace(/^.*?<table.*?>|<\/table>.*$/gs, ''); }, querySelector: q => { const k = q.match(/data-k="(\w+)"/)[1]; return { cellIndex: [...b.innerHTML.matchAll(/<th[ >]/g)].findIndex(m => b.innerHTML.slice(m.index).split('>')[0].includes(`data-k="${k}"`)) }; } }; return b; };
  T.c.__k = i => T.key.push(i); T.run('keyCol = __k');
  T.run(`App.screen = { d: '2026-12-22', rmd: { 202611: 9 }, fqd: { 202603: 9 }, rows: { A: { pe: 30, r5: 1, cap: 1 }, B: { pe: null, r5: 9 }, C: { pe: 10, r5: -2 }, D: { pe: 20, r5: null } } };
    App.latest.stocks = { A: { n: '甲', c: 10, p: 1, tv: 5, n1: 1, n5: 1 }, B: { n: '乙', c: 10, p: 2, tv: 9, n1: 0, n5: 0 }, C: { n: '丙', c: 10, p: 3, tv: 1, n1: 1, n5: 3 }, D: { n: '丁', c: 10, p: 4, tv: 7, n1: 1, n5: 2 } };`);
  T.g = "{ name: '族', codes: ['A', 'B', 'C', 'D', 'X'], quadrant: '漲潮', net_5d: 1, streak: 1, frames: [[1, 0, 0, 1, 0, 0]] }"; T.html = () => T.run(`groupRows(${T.g})`);
  T.ord = () => (T.key.length = 0, [...T.html().matchAll(/<tr data-code="(\w)"/g)].map(m => m[1]).join('') + (T.key.length ? ' ' + T.key.pop() : '')); T.th = () => [...T.html().matchAll(/<th(?: .*?)?>(.*?)<\/th>/g)].map(m => m[1]).join();
  T.click = (v, k) => { T.c.__e = { target: { closest: s => s.startsWith('#gColSeg') ? (v ? { dataset: { v } } : null) : k ? { dataset: { k } } : null } }; T.run('gDraw = () => {}; gClick(__e)'); }; return T; }
const S = {
  // 離開時畫面上的順序；收起來的列不算；頁名、族群名；今日、換頁中沒有
  async from() { const T = lists(), o = []; T.rows = [tr('9'), tr('2317', 1), tr('2330'), tr('1')]; for (const u of ['#/rank/p+', '#/rank/screen?tv=1', '#/rank/hl', '#/bubble', '#/today/ov', '#/etf/active']) { await T.go(u); await T.go('#/stock/2330'); o.push(T.on()); }
    T.els['#gTitle, #blBox tr.on b'] = { textContent: '半導體' }; await T.go('#/bubble'); await T.go('#/stock/2330'); o.push(T.on()); await T.go('#/rank/p+'); T.run('App.slow = 1'); await T.go('#/stock/2330'); o.push(T.on()); return o; },
  // 換檔、換分頁、返回、前進都是同一份；清單頁之後重排不影響已記下的
  async keep() { const T = lists(), o = []; T.rows = [tr('1'), tr('2')]; await T.go('#/rank/p+'); await T.go('#/stock/1'); T.rows = [tr('2'), tr('1')]; await T.step('#/stock/2/chip', 1); o.push(T.on()); await T.go('#/stock/2/k'); o.push(T.on()); await T.go('#/tools/dt'); o.push(T.on()); await T.move(-1); o.push(T.on()); await T.move(-2); await T.go('#/stock/1'); o.push(T.on()); return o; },
  // 自選照舊由自選清單算；另一個分頁移除下一檔後仍在這份清單裡（QA117-1）
  async watch() { const T = lists(); await T.go('#/watch'); await T.go('#/stock/2330'); const a = T.on(); T.run("App.watch.delete('2317')"); await T.step('#/stock/2317', 1); return [a, T.on()]; },
  // 個股頁那一列：清單的名稱與位置
  nav() { const T = open(), src = cut(SRC.stk, '  const S = App.latest.stocks, { n: wn', '  const ptab = '); let h = ''; T.view.insertAdjacentHTML = (p, s) => { h = s; }; T.els['#view .w-nav'] = { addEventListener() {} };
    const d = w => { h = ''; T.c.__w = w; T.run(`App.wOn = __w; { const code = '2330', tab0 = 'k'; ${src} }`); return h.replace(/<.*?>/g, ' ').trim() + '|' + (h.match(/nav class="w-nav" aria-label="(.*?)"/) || [])[1]; }; return [d({ n: 'A&B', c: ['2317', '2330', '0050'] }), d({ n: '選股', c: ['2317'] }), d({ n: '選股', c: ['2330'] }), d(null), d(undefined)]; },
  // 欄位、預設排序、點欄名、沒有數字排最後、換欄位組回預設
  cols() { const T = cols(), o = [T.ord(), T.th()]; T.click('fund'); o.push(T.ord(), T.th()); T.click(0, 'pe'); o.push(T.ord()); T.click(0, 'pe'); o.push(T.ord()); T.click(0, 'p'); o.push(T.ord()); T.click('perf'); o.push(T.ord(), T.th()); T.click(0, 'r5'); o.push(T.ord()); T.click(0, 0); o.push(T.ord()); T.click('flow'); o.push(T.ord(), T.run('[App.gCols, App.gSort].join()')); return o; },
  // 標示剛看的那一檔：收起來的列也顯示；兩種欄位都有；股本變動只在基本面標
  hit() { const T = cols(), f = () => [...T.html().matchAll(/<tr data-code="(\w)" (.*?)>/g)].map(m => m[1] + m[2]).join(); T.run("App.gHit = 'B'"); const o = [f()]; T.click('fund'); o.push(f(), T.html().includes('股本變動')); T.click('perf'); o.push(T.html().includes('股本變動')); return o; },
  async mark() { const T = lists(), o = [], g = () => o.push(T.run('App.gHit')); await T.go('#/stock/2330'); await T.go('#/bubble'); g(); await T.run('route()'); g(); await T.go('#/today/ov'); g(); await T.go('#/bubble'); g(); await T.go('#/stock/1'); T.run("App.stockCode = '9'"); await T.go('#/bubble'); g(); return o; },   // QA121-1：原頁重畫時留著；沒讀到檔案的那一檔也算
  // 選股資料：還沒讀到、讀不到、讀到後重畫（已離開就不畫）
  async load() { const T = cols(), o = [], txt = s => s.replace(/<.*?>/g, ''); T.c.__r = () => o.push('draw'); T.run("for (const k of ['renderStock', 'renderTools', 'renderHelp', 'renderCompare']) window[k] = 1; App.gCols = 'fund'; gDraw = __r; App.page = 'bubble'; const __s = App.screen; App.screen = undefined; loadScreen = async () => {}"); o.push(txt(T.html())); await 0; await 0; T.run("App.page = 'stock'"); T.html(); await 0; await 0; o.push(T.run('gCap()')); T.run("App.screen = null; App.screenErr = { net: 1 }"); o.push(txt(T.html())); T.run('App.screen = __s'); o.push(txt(T.run('gCap()')).slice(0, 11)); T.run("App.gCols = 'perf'"); o.push(txt(T.run('gCap()')).slice(0, 12)); T.run('App.gCols = null'); o.push(T.run('gCap()')); return o; },
  // 切換鈕在圖與清單都有；重畫後焦點留在切換鈕；圖模式占滿整列、清單模式重畫清單
  draw() { const T = cols(), o = [T.run(`segHTML ? (groupMeta(${T.g}).match(/data-v="\\w+" class="\\w*"/g) || []).join() : 0`)], card = { style: {} }, gt = { innerHTML: '', closest: () => card, querySelectorAll: () => [], classList: { toggle() {} } }; let foc = 1; T.c.document.activeElement = { closest: () => foc };
    Object.assign(T.els, { '#gTable': gt, '#gTitle': { textContent: '族' }, '#gMeta': {}, '#gZ': {}, '#gColSeg .on': { focus: x => o.push('focus' + x.preventScroll) } }); T.run(`App.group = 'x'; App.latest.groups = { x: [{ name: '別' }, ${T.g}] }; App.gCols = 'fund'; gDraw()`); o.push(card.style.gridColumn, T.els['#gZ'].innerHTML.includes('營收、EPS')); foc = 0; T.run('App.gCols = null; gDraw()'); o.push(card.style.gridColumn); T.els['#blBox'] = {}; T.run("bubbleList = g => 'L' + g.length; gDraw()"); o.push(T.els['#blBox'].innerHTML); return o; },
  aria() { const T = lists(), b = on => ({ classList: { contains: () => on }, setAttribute(k, v) { this.v = k + v; } }), B = [b(true), b(false)]; let s; T.view.querySelectorAll = q => q.startsWith('.seg') ? (s = q, B) : []; T.run('rowTabs()'); return [s, ...B.map(x => x.v)]; },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
_L = "9,2330,1"
_F = "營收年增（11 月）,EPS年增（Q3）,本益比,殖利率,淨值比位置,上市櫃日期,重大訊息"
_H = 'class="q-hit" style="display:table-row"'
WANT = {
    "from": [f"排行 {_L}", f"選股 {_L}", f"新訊號 {_L}", f"泡泡圖 {_L}", None, None, f"半導體 {_L}", None],
    "keep": ["排行 1,2", "排行 1,2", None, "排行 1,2", "排行 2,1"],
    "watch": ["自選 2330,2317,0050,00878"] * 2,
    "nav": ["‹ 上一檔  A&amp;B 2／3  下一檔 ›|A&amp;B"] + ["|undefined"] * 4,
    "cols": ["CDAB", "股票,收盤,漲跌,法人1日,法人5日", "BDAC 3", f"股票,收盤,漲跌,成交額 ▼,{_F}", "CDAB 6", "ADCB 6", "DCBA 2",
             "BDAC 3", "股票,收盤,漲跌,成交額 ▼,5日報酬,20日報酬,60日報酬,距52週高,MA20乖離,重大訊息", "BACD 4", "BACD 4", "CDAB", ","],
    "hit": [f"B{_H}", f"B{_H}", True, False],
    "mark": ["2330", "2330", None, None, "1"],
    "load": ["載入中…", "draw", "", "連線失敗，請檢查網路　重新載入", "營收、EPS 為各股最", "報酬、乖離為 12/22", ""],
    "draw": ['data-v="flow" class="on",data-v="perf" class="",data-v="chip" class="",data-v="fund" class=""', "focustrue", "1/-1", True, "", "L2"],
    "aria": [".seg button, [data-rk], [data-ps], #starBtn", "aria-pressedtrue", "aria-pressedfalse"],
}


def run(app=APP, stk=STK, only=None):
    node = shutil.which("node")
    if not node:
        return None
    p = subprocess.run([node, "-e", JS], input=json.dumps({"app": app, "tools": TOOLS, "stk": stk, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-300:]}


def test_scenarios():
    o = run()
    if o is None:
        print("  （沒有 node，略過執行）")
        return
    bad = {k: (o.get(k), v) for k, v in WANT.items() if o.get(k) != v}
    assert not bad and "ERR" not in o, "\n".join(map(str, bad.items())) or o


def check_wire(app=APP):
    """接在每次重畫的元素上（#view 會累積監聽）；剛看的那一檔捲進表格可見範圍；清單模式說明在按鈕後面。"""
    b = app[app.index("function renderBubble()"):app.index("function drawBubble(")]
    return ("['#blBox', '#gMeta', '#gTable'].forEach(s => $(s)?.addEventListener('click', gClick));" in b
            and re.search(r"showGroup\(groups\.find.*\n  const hit = \$\('#gTable tr\.q-hit'\);\n  if \(hit\) \$\('#gTable'\)\.parentNode\.scrollTop = hit\.offsetTop - 150;", b) is not None
            and "'') + gCap() + '</td></tr>'" in app and app.count("class=\"w-nav\"") == 0 and STK.count("class=\"w-nav\"") == 1)


def test_files():
    sha = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    assert f'app.js?v={sha(APP)}"' in HTML and f'stock.js?v={sha(STK)}"' in HTML
    assert check_wire() and "localStore" not in "".join(l for l in APP.splitlines() if "gCols" in l or "gSort" in l)   # 只在這次瀏覽記住
    assert README.count("python3 tests/test_iter121.py ") == 1 and README.count("- 第 121 輪同族群比較與逐檔看：") == 1


def check_open(app=APP):
    """QA121-2：選股的條件收合狀態在這次瀏覽記住（按預設、手動開關都記），返回時版面高度相同。"""
    return ("let open = App.scrOpen ?? matchMedia('(min-width:721px)').matches;" in app and "open = App.scrOpen = false; save(); draw();" in app
            and "det.addEventListener('toggle', () => { open = App.scrOpen = det.open; });" in app)


def test_open():
    assert check_open() and not any(check_open(_mut(APP, a, b)) for a, b in (("App.scrOpen ?? ", ""), ("open = App.scrOpen = false", "open = false"), ("open = App.scrOpen = det.open", "open = det.open")))


def test_contrast():
    assert not check_wire(APP.replace("'#gMeta', ", "")) and not check_wire(APP.replace("hit.offsetTop - 150", "0")) and not check_wire(APP.replace("'') + gCap() + '</td>", "'') + '</td>"))
    if run(only=[]) is None:
        return
    rows = [
        ("收起來的列也算", "from", "app", ".filter(r => r.offsetParent).map(r => r.dataset.code)", ".map(r => r.dataset.code)"), ("今日頁也有", "from", "app", "App.slow || App.page !== 'rank' && App.page !== 'bubble'", "App.slow"), ("換頁中也記", "from", "app", "App.slow || App.page", "App.page"),
        ("泡泡圖沒有", "from", "app", "App.page !== 'rank' && App.page !== 'bubble'", "App.page !== 'rank'"), ("沒寫族群名", "from", "app", "$('#gTitle, #blBox tr.on b')?.textContent || n", "n"), ("新訊號重複列", "from", "app", "querySelectorAll('tr[data-code]:not(.hl-sub)')].filter", "querySelectorAll('tr[data-code]')].filter"),
        ("換檔後不見", "keep", "app", "(App.wStep || App.stockCode === arg)", "App.stockCode === arg"), ("返回後不見", "keep", "app", "k ? scrollAt['w' + k] : ", "k ? null : "), ("返回後重算", "keep", "app", "k ? scrollAt['w' + k] : ", ""),
        ("自選用畫面的列", "watch", "app", "if (App.page === 'watch') return", "if (0) return"), ("每次照目前自選", "watch", "app", "App.wOn && (App.wStep || App.stockCode === arg) ? App.wOn", "App.wOn && (App.wStep || App.stockCode === arg) ? { n: '自選', c: [...App.watch] }"),
        ("名稱寫死", "nav", "stk", "num\">${esc(wn)} ${wi", "num\">自選 ${wi"), ("名稱沒跳脫", "nav", "stk", "aria-label=\"${esc(wn)}\"", "aria-label=\"${wn}\""), ("只有 1 檔也列", "nav", "stk", "wi > -1 && wl[1]", "wi > -1"), ("沒有清單時出錯", "nav", "stk", "App.wOn || { c: [] }", "App.wOn"),
        ("預設不是成交額", "cols", "app", "box = document.createElement('div');\n", "box = document.createElement('div'); if (!App.gSort) return groupCols.call(App.gSort = ['p', -1], codes);\n"), ("空值排前面", "cols", "app", "return !isNum(x) - !isNum(y) ||", "return !isNum(y) - !isNum(x) ||"),
        ("方向不換", "cols", "app", "k === k0 ? -d :", "k === k0 ? d :"), ("本益比由大到小", "cols", "app", "SCR_COLS[k]?.[3] || -1]; else return;", "-1]; else return;"), ("換欄位組沿用排序", "cols", "app", " App.gSort = null; } else if (k)", " } else if (k)"),
        ("排序欄沒移", "cols", "app", "  keyCol(t.querySelector(`[data-k=\"${k}\"]`).cellIndex, t);\n", ""), ("欄位組錯", "cols", "app", "screenTable(X, WATCH_COLS[App.gCols]", "screenTable(X, WATCH_COLS.perf"), ("沒有行情的也列", "cols", "app", "groupCols(g.codes.filter(c => S[c]))", "groupCols(g.codes)"),
        ("資金沒標示", "hit", "app", "c === App.gHit ? G_HIT : ", ""), ("基本面沒標示", "hit", "app", ".replace(`<tr data-code=\"${App.gHit}\"`, '$&' + G_HIT)", ""), ("收起來的不顯示", "hit", "app", " style=\"display:table-row\"';", "';"), ("表現也標股本變動", "hit", "app", "cap: App.gCols === 'fund'", "cap: true"),
        ("從哪裡來都標示", "mark", "app", "App.gHit = App.page === 'stock' ? App.gCode : App.page === page ? App.gHit : null;", "App.gHit = App.gCode;"), ("重畫後不見", "mark", "app", "App.page === page ? App.gHit : null", "null"), ("標成上一檔", "mark", "app", "? App.gCode : App.page", "? App.stockCode : App.page"),
        ("沒去讀選股資料", "load", "app", "  if (S === undefined) loadScreen()", "  if (0) loadScreen()"), ("離開後還重畫", "load", "app", "App.page === 'bubble' && gDraw()", "gDraw()"), ("讀不到沒說明", "load", "app", "S === null ? failHTML(App.screenErr)", "0 ? ''"), ("資金也寫說明", "load", "app", "App.gCols && App.screen ? watchColTable([], App.gCols)", "App.screen ? watchColTable([], App.gCols || 'perf')"),
        ("沒有切換鈕", "draw", "app", "], App.gCols || 'flow')}`;", "], 'x')}`;"), ("焦點不見", "draw", "app", "  if (f) $('#gColSeg .on')", "  if (0) $('#gColSeg .on')"), ("沒占滿整列", "draw", "app", "App.gCols ? '1/-1' : ''", "''"), ("換成別的族群", "draw", "app", "g.name === $('#gTitle').textContent", "1"),
        ("沒標選取", "aria", "app", ", [data-rk], [data-ps], #starBtn", ""),
    ]
    src = {"app": APP, "stk": STK}
    miss = [n for n, k, f, a, b in rows if run(**{f: _mut(src[f], a, b)}, only=[k]).get(k) == WANT[k]]
    assert not miss, miss
    print(f"  反證 {len(rows) + 3} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
