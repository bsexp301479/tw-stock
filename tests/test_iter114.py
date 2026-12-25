"""第 114 輪（不連網、不連資料庫）：兩個分頁互相改自選與持股不會蓋掉（R543～R545）、有持股時按 ★ 先確認（R546）。
在 node 開兩個各自獨立的執行環境（分頁 A、B），載入整份 app.js、tools.js，共用同一份假的 localStorage；寫入後的 storage 通知由測試決定何時送達。
最後的 test_contrast 把原始碼改壞（反證），確認對應的情境會失敗。

  python3 tests/test_iter114.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, TOOLS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/tools.js", "site/index.html", "README.md"))
_mut = T52._mut

JS = r"""
const vm = require('vm'), SRC = JSON.parse(require('fs').readFileSync(0, 'utf8')), cut = (s, a, b) => { const i = s.indexOf(a); return s.slice(i, s.indexOf(b, i)); };
let store, mode, queue, tabs, keys;
const flush = () => { while (queue.length) { const [from, key] = queue.shift(); tabs.forEach(t => t !== from && t.on.storage.forEach(f => f({ key }))); } };
function tab(hash) {
  const T = { on: { storage: [], pageshow: [], doc: [] }, draws: [], els: {}, active: null, inputs: [] };
  const ls = { getItem: k => { if (mode === 'none') throw Error('x'); return store.has(k) ? store.get(k) : null; },
    setItem: (k, v) => { if (mode) throw Error('x'); keys.add(k); if (store.get(k) !== String(v)) { store.set(k, String(v)); queue.push([T, k]); } } };
  const document = { addEventListener: (t, f) => { if (t === 'click') T.on.doc.push(f); }, querySelector: s => T.els[s] || null, querySelectorAll: s => s === '#view .h-in' ? T.inputs : [], get activeElement() { return T.active; },
    createElement: () => ({ set innerHTML(h) { this.firstChild = { value: /value="(.*?)"/.exec(h)[1] }; } }), documentElement: { dataset: {} } };
  const c = vm.createContext({ document, localStorage: ls, location: { hash }, history: {}, console, matchMedia: () => ({ matches: false }), addEventListener: (t, f) => T.on[t] && T.on[t].push(f) });
  c.window = c; T.run = s => vm.runInContext(s, c);
  T.run(SRC.app); T.run(SRC.tools);
  c.__draw = p => T.draws.push(p);
  T.run(`App.latest = { date: '2026-12-22', stocks: { 2330: { n: '台積電', c: 100, ch: 1 }, 2317: { n: '鴻海', c: 200, ch: 1 }, 2409: { n: '友達', c: 20, ch: 1 }, 2412: { n: '中華電', c: 100, ch: 0 }, 1101: { n: '台泥', c: 30, ch: 0 } }, etfs: { rows: { '0050': { n: '元大台灣50', c: 90, ch: 0 } } } };
    App.starShow = () => {}; App.todayTab = 'ov'; renderWatch = () => { __draw('watch'); holdLoad(); }; renderToday = t => { __draw('today' + t); holdLoad(); };`);
  T.run(cut(SRC.app, "  addEventListener('storage'", "  route();\n}"));
  Object.assign(T, { watch: () => T.run('[...App.watch].join()'), add: x => T.run(`App.watch.add('${x}'); saveWatch();`), del: x => T.run(`App.watch.delete('${x}'); saveWatch();`),
    hold: (x, q, k) => T.run(`{ const H = holdLoad(); H['${x}'] = [${q}, ${k}]; holdSave(H); }`), click: () => T.on.doc.forEach(f => f({})) });
  c.__ev = null;
  T.row = x => { c.__ev = { stopImmediatePropagation() {}, target: { closest: s => s === '[data-unwatch]' && x ? { dataset: { unwatch: x } } : s === '#watchUndo' && !x ? {} : null } }; T.run('onRowClick(__ev)'); };
  T.set = (k, v) => { c.__v = v; T.run(`${k} = __v`); };
  return T;
}
const W = () => store.get('tw.watch') ?? null, H = () => store.get('tw.hold') ?? null;
function open(m, w = '["2330","2317","0050"]', h = '{"2330":[1000,95000],"2317":[2000,20000]}') {
  store = new Map(w ? [['tw.watch', w], ['tw.hold', h]] : []); mode = m; queue = []; tabs = []; keys = new Set();
  tabs.push(tab('#/watch'), tab('#/watch')); return tabs;
}
const input = (t, k, c, v, d = v) => { const e = { dataset: { ['h' + k]: c }, value: v, defaultValue: d, matches: s => s === '#view input' || s !== '#view input' && !!e.bad, setAttribute() { e.bad = 1; }, removeAttribute() { e.bad = 0; } }; t.inputs.push(e); return e; };
function edit(t, c) {                       // 執行 holdEdit；q、k 為這一檔的兩個輸入框
  const [q, k] = t.inputs, box = { querySelector: () => null, insertAdjacentHTML() {} }; q.closest = () => ({ nextElementSibling: box });
  t.set('__sec', { querySelector: s => s.startsWith('[data-hq') ? q : s.startsWith('[data-hc') ? k : s === '.h-cap' ? {} : null }); t.run(`holdEdit(__sec, '${c}')`);
}
const S = {
  // 通知還沒送到：分頁 A 用舊名單讀持股、加入、移除
  late() { const [A, B] = open(); B.add('2409'); B.hold('2409', 3000, 1550); A.run('holdLoad()'); const h = H(); A.add('2412'); const w = W(); B.add('1101'); A.del('2317'); const x = W(); B.add('9999'); return [h, w, x, W(), A.watch() + '/' + B.watch()]; },
  // 通知送到後畫面更新；不在今日總覽、自選頁不重畫；其他設定的通知不處理
  draw() { const [A, B] = open(), o = []; for (const [h, t] of [['#/watch', 'ov'], ['', 'ov'], ['#/today/ov', 'ov'], ['#/today/flow', 'flow'], ['#/stock/2330', 'ov']]) { A.run(`location.hash = '${h}'; App.todayTab = '${t}'`); A.draws.length = 0; B.watch().includes('2409') ? B.del('2409') : B.add('2409'); flush(); o.push(A.draws.join()); }
    A.run("location.hash = '#/watch'"); A.draws.length = 0; B.run("localStore('rspan', null, '5')"); flush(); o.push(A.draws.length); B.hold('2330', 5, 100); flush(); o.push(A.draws.join()); store.set('tw.watch', '["1101"]'); A.on.pageshow.forEach(f => f({ persisted: false })); o.push(A.watch()); A.on.pageshow.forEach(f => f({ persisted: true })); o.push(A.watch()); return o; },
  // B 按「✕」後 A 重畫（清掉持股），B 按「復原」：自選與持股都回來，順序不變；通知全部送完後仍在
  undo() { const [A, B] = open(); B.row('2317'); flush(); const a = [W(), H()]; A.add('2412'); flush(); B.row(null); flush(); return [...a, W(), H(), A.watch(), B.run('App.watchUndo')]; },
  // A 按「✕」後 B 移除另一檔、改了順序：A 的「復原」只還原自己的那一檔；同一分頁之後加入的也留著；別的分頁已加回時不再顯示復原
  undo2() { const [A, B] = open(); A.row('2317'); flush(); B.del('2330'); B.add('1101'); flush(); const u = A.run('App.watchUndo.join()'); A.add('2412'); A.row(null); const w = W(); A.row('1101'); flush(); B.add('1101'); flush(); return [u, w, A.run('App.watchUndo'), H()]; },
  // 同一個分頁按「✕」後又移除別檔、改順序、加入：「復原」只還原那一檔；自己加回就不再顯示復原，持股不會回來（QA114-1）
  undo3() { const [A] = open(); A.row('2317'); const h = H(); A.del('2330'); A.run('holdLoad()'); A.add('2412'); A.run("App.watch = new Set(['2412', '0050']); saveWatch()"); const u = A.run('App.watchUndo.join()'); A.row(null); const w = [W(), H()]; A.row('2317'); A.add('2317'); return [h, u, ...w, A.run('App.watchUndo'), H()]; },
  // 自選的內容壞掉（QA114-2）：開著時收到通知、讀持股都不出錯，持股不清掉，下次改自選存回好的；載入時當作沒有自選
  bad() { return ['{bad', 'null', '5', '{"a":1}', '"2330"'].map(v => { const [A] = open(); store.set('tw.watch', v); A.run('watchChanged()'); const h = H(); A.add('2409'); const w = W(); store.set('tw.watch', v); const C = tab('#/watch'); C.run('holdLoad()'); return [h === '{"2317":[2000,20000],"2330":[1000,95000]}' && H() === h, w, C.watch()].join('|'); }); },
  // 只填了一格（有錯誤訊息）時，另一格不換成別的分頁的值（QA114-4）；重畫後說明維持展開（QA114-5）
  half() { const [A, B] = open(), q = input(A, 'q', '0050', '7', ''), k = input(A, 'c', '0050', ''); A.set('App.watchEdit', true); edit(A, '0050'); B.hold('0050', 5, 1000); flush(); const d = A.els['.h-cap details'] = { open: true }; A.run("renderWatch = () => { __d.open = false; }", A.set('__d', d)); A.set('App.watchEdit', false); A.click(); return [q.value, k.value, d.open]; },
  // 編輯中：列還在畫面上，但名單已被別的分頁改過
  stale() { const [A, B] = open(); const R = ['2317', '2330'].map(code => ({ dataset: { code } })); R[0].nextElementSibling = R[1]; A.set('__tb', { rows: R }); B.del('2330'); B.add('2409'); flush(); A.run('saveWatchOrder(__tb, __tb.rows[0], true)'); const w = W(); A.row('2330'); return [w, W(), A.run('App.watchUndo')]; },
  // 編輯中不重畫；沒動過的輸入框換成新的值，動過的與正在輸入的留著；按「完成」（點擊）後才重畫
  edit() { const [A, B] = open(), q = input(A, 'q', '2330', '3000', '1000'), k = input(A, 'c', '2330', '950.00'), n = input(A, 'q', '2409', ''); A.set('App.watchEdit', true); A.active = q; A.draws.length = 0;
    B.add('2409'); B.hold('2330', 1000, 90000); B.hold('2409', 5, 1550); flush(); const o = [q.value, k.value, n.value, A.draws.length, A.watch()]; edit(A, '2330'); o.push(H(), q.defaultValue); A.active = null; A.click(); A.active = q; o.push(A.draws.length); A.set('App.watchEdit', false); A.click(); o.push(A.draws.length); A.active = null; A.els['#view [aria-invalid="true"]'] = {}; A.click(); o.push(A.draws.length); delete A.els['#view [aria-invalid="true"]']; A.click(); A.click(); o.push(A.draws.length); return o; },
  // 編輯中被別的分頁移除：填了持股就放回自選，不會存完又被清掉
  back() { const [A, B] = open(); input(A, 'q', '2317', '700', ''); input(A, 'c', '2317', '210', ''); A.set('App.watchEdit', true); B.del('2317'); flush(); edit(A, '2317'); flush(); return [W(), H()]; },
  // ★：有持股先問（A5、A7），取消不變；沒有持股直接執行（A6）；詢問中別的分頁已移除就不再切換
  star() { const [A, B] = open(), o = []; let h; const mk = () => ({ querySelector: () => ({ focus() { o.push('focus'); } }), insertAdjacentHTML: (p, s) => { o.push(p + s.replace(/<.*?>/g, '')); A.els['.star-ask'] = { addEventListener: (t, f) => { h = f; }, remove() { delete A.els['.star-ask']; } }; } });
    const btn = ok => ({ stopPropagation() {}, target: { closest: () => ({}), matches: s => ok && s === '[data-ok]' } }); let go; const st = () => { const b = {}; A.set('__b', { addEventListener: (t, f) => { b.f = f; }, classList: { toggle() {} } }); A.els['#starBtn'] = A.run('__b'); A.els['#view .s-head'] = mk(); A.run(`{ const code = '${st.c}'; location.hash = '#/stock/' + code; ${cut(SRC.stk, "  $('#starBtn')?.addEventListener('click'", "  if (tab === 'fund') { renderRevenue")} }`); b.f(); };
    st.c = '2317'; st(); o.push(W()); h(btn(false)); o.push(W(), H(), !!A.els['.star-ask']); A.on.doc.pop()({ detail: 2, preventDefault: () => o.push('擋'), stopPropagation() {} }); st(); h(btn(true)); o.push(W(), H(), A.run('__b').textContent); st(); o.push(W(), A.run('__b').textContent); st(); o.push(W());
    st.c = '2330'; st(); B.del('2330'); flush(); h(btn(true)); o.push(W()); return o; },
  // 搜尋清單的 ★ 走同一個確認
  search() { const [A] = open(), o = [], L = {}, el = { addEventListener: (t, f) => { L[t] = f; }, style: {} }; A.els['#q'] = { addEventListener() {}, value: '' }; A.els['#qList'] = el; A.run('setupSearch()');
    const go = c => { const a = { insertAdjacentHTML: (p, s) => { o.push(s.replace(/<.*?>/g, '')); A.els['.star-ask'] = { addEventListener() {}, remove() {} }; } }; L.click({ preventDefault() {}, stopPropagation() {}, target: { closest: s => s === 'a' ? a : { dataset: { w: c } } } }); o.push(W()); }; go('2330'); go('0050'); go('2409'); return o; },
  // localStorage 完全不能用、只能讀不能寫：照舊只記在這個分頁，不丟例外
  none() { return ['none', 'full'].map(m => { const [A] = open(m); if (m === 'none') { A.add('2330'); A.add('2317'); } A.add('2412'); A.row('2317'); const a = A.watch(); A.row(null); A.run('watchChanged()'); return [a, A.watch(), A.run('holdSave({})')]; }); },
  // 舊資料照讀、第一次使用；只寫 tw.watch、tw.hold，格式不變
  fmt() { const [A] = open(null, null); const a = [A.watch(), W()]; A.add('2330'); A.hold('2330', 1, 100); return [...a, W(), H(), [...keys].join()]; },
};
const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } }
console.log(JSON.stringify(out));
"""
H0 = '{"2317":[2000,20000],"2330":[1000,95000]}'
ASK = lambda n, q: f"要從自選移除{n}嗎？會一起刪除持股 {q} 股與平均成本。　移除 取消"
WANT = {
    "late": ['{"2317":[2000,20000],"2330":[1000,95000],"2409":[3000,1550]}', '["2330","2317","0050","2409","2412"]', '["2330","0050","2409","2412","1101"]',
             '["2330","0050","2409","2412","1101","9999"]', "2330,0050,2409,2412,1101/2330,0050,2409,2412,1101,9999"],
    "draw": ["watch", "todayov", "todayov", "", "", 0, "watch", "2330,2317,0050,2409", "1101"],
    "undo": ['["2330","0050"]', '{"2330":[1000,95000]}', '["2330","2317","0050","2412"]', H0, "2330,2317,0050,2412", None],
    "undo2": ["0050,2317,1101", '["0050","2317","1101","2412"]', None, '{"2317":[2000,20000]}'],
    "undo3": ['{"2330":[1000,95000]}', "2412,2317,0050", '["2412","2317","0050"]', '{"2317":[2000,20000]}', None, "{}"],
    "bad": ['true|["2330","2317","0050","2409"]|'] * 5,
    "half": ["7", "", True],
    "stale": ['["2317","0050","2409"]', '["2317","0050","2409"]', None],
    "edit": ["3000", "900.00", "5", 0, "2330,2317,0050,2409", '{"2317":[2000,20000],"2330":[3000,90000],"2409":[5,1550]}', "3000", 0, 0, 0, 1],
    "back": ['["2330","0050","2317"]', '{"2317":[700,21000],"2330":[1000,95000]}'],
    "star": ["afterend" + ASK("鴻海", "2,000"), '["2330","2317","0050"]', "focus", '["2330","2317","0050"]', H0, False, "擋", "afterend" + ASK("鴻海", "2,000"), "focus", '["2330","0050"]', '{"2330":[1000,95000]}', "☆ 加入自選",
             '["2330","2317","0050"]', "★ 已加入自選", '["2330","0050"]', "afterend" + ASK("台積電", "1,000"), "focus", '["0050"]'],
    "search": [ASK("台積電", "1,000"), '["2330","2317","0050"]', '["2330","2317"]', '["2330","2317","2409"]'],
    "none": [["2330,2412", "2330,2317,2412", False], ["2330,0050,2412", "2330,2317,0050,2412", False]],
    "fmt": ["", None, '["2330"]', '{"2330":[1,100]}', "tw.watch,tw.hold"],
}


def run(app=APP, stk=STK, only=None):
    node = shutil.which("node")
    if not node:
        return None
    p = subprocess.run([node, "-e", JS], input=json.dumps({"app": app, "stk": stk, "tools": TOOLS, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-300:]}


def test_tabs():
    o = run()
    if o is None:
        print("  （沒有 node，略過執行）")
        return
    bad = {k: (o.get(k), v) for k, v in WANT.items() if o.get(k) != v}
    assert not bad and "ERR" not in o, bad or o


def test_entries():
    """改自選的地方只有這幾個，都經過 saveWatch；移除用的 ★ 都經過 starAsk。"""
    assert APP.count("localStore('watch', null, ") == 1 and APP.count("localStore('hold', null, ") == 1 and "localStore('watch'" not in STK + TOOLS
    assert STK.count("App.watch.delete(") == 1 == STK.count("starAsk(") and APP.count("App.watch.delete(") == 2 and APP.count("starAsk(") == 2


def test_files():
    sha = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    assert f'app.js?v={sha(APP)}"' in HTML and f'stock.js?v={sha(STK)}"' in HTML
    assert README.count("python3 tests/test_iter114.py ") == 1 and README.count("- 第 114 輪自選與持股不會默默不見：") == 1


def test_contrast():
    if run(only=[]) is None:
        return
    rows = [
        ("存檔前沒有先讀", "late", "function saveWatch() { syncWatch(); ", "function saveWatch() { "), ("持股用舊名單清", "late", " || !Array.isArray(W) || W.includes(c)", ""),
        ("移除的又回來", "late", "now.has(c) || !was.includes(c)", "true"), ("自己加的不見", "late", ", ...[...now].filter(c => !was.includes(c))]", "]"),
        ("沒有監聽", "draw", "watchChanged(); });   // 第 114 輪 F114-1", "0; });"), ("其他設定也處理", "draw", "if (!e.key || e.key === 'tw.watch' || e.key === 'tw.hold') ", ""), ("別頁也重畫", "draw", " && App.todayTab === 'ov') renderToday", ") renderToday"),
        ("返回快取沒更新", "draw", "if (e.persisted) ", "if (0) "), ("復原少了持股", "undo", "else if (h && r && !H[c]) {", "else if (0) {"),
        ("先放持股才存自選", "undo", "    saveWatch();\n    const [c, h] = App.holdUndo || [], H = holdLoad();", "    const [c, h] = App.holdUndo || [], H = holdLoad(); setTimeout(saveWatch);"),
        ("復原帶回別人移除的", "undo2", "syncWatch(); undoWatch(); App.starShow()", "syncWatch(); App.starShow()"), ("別處加回還顯示復原", "undo2", "App.watch.has(c) ? null : U", "U"),
        ("復原帶回自己移除的", "undo3", "syncWatch(); undoWatch(); localStore", "syncWatch(); localStore"), ("✕ 沒有刪持股", "undo3", "{ delete H[c]; holdSave(H); }", "{}"),
        ("壞內容出錯", "bad", "catch (e) { return null; } }   // QA114-2", "finally {} }   // QA114-2"), ("不是陣列", "bad", "Array.isArray(a) ? a : null", "a"), ("壞內容清掉持股", "bad", " || !Array.isArray(W) || W.includes(c)", " || Array.isArray(W) && W.includes(c)"),
        ("只填一格就被補上", "half", " && !el.matches('[aria-invalid=\"true\"]')", ""), ("說明被收合", "half", "if (op && $('.h-cap details'))", "if (0)"),
        ("排到別人移除的旁邊", "stale", "while (s && !App.watch.has(id(s)))", "while (0)"), ("空的復原", "stale", "if (App.watch.has(c)) { App.holdUndo", "{ App.holdUndo"),
        ("編輯中重畫", "edit", "!App.watchLate || App.watchEdit || ", "!App.watchLate || "), ("輸入中重畫", "edit", "document.activeElement?.matches('#view input') || ", ""), ("錯誤訊息被清", "edit", " || $('#view [aria-invalid=\"true\"]')", ""),
        ("蓋掉輸入內容", "edit", "el.value === el.defaultValue && ", ""), ("舊成本蓋掉新成本", "edit", "el.value = el.defaultValue = t.firstChild.value;", ""), ("存過的不再更新", "edit", " qi.defaultValue = qi.value;", ""),
        ("完成後沒更新", "edit", "  document.addEventListener('click', watchDraw);\n", ""), ("填好又被清掉", "back", "App.watch.add(c); saveWatch(); }              // 第 114 輪", "}  //"),
        ("★ 不問", "star", "  if (!h) return go();", "  return go();"), ("沒有持股也問", "star", "holdLoad()[c], L = App.latest;", "(holdLoad()[c] || [0, 0]), L = App.latest;"), ("取消也刪", "star", "e.target.matches('[data-ok]') && ", ""),
        ("詢問後又加回", "star", " && App.watch.has(c)) { go(); holdLoad(); }", ") { go(); holdLoad(); }"), ("確認後沒刪持股", "star", "{ go(); holdLoad(); }", "{ go(); }"), ("搜尋不問", "search", "starAsk(w.dataset.w, a, () => {", "(f => f())(() => {"),
        ("不能存就清空", "none", "if (!list || raw === watchRaw) return;", "if (raw && raw === watchRaw) return;"), ("連點沒有擋", "star", "if (x.detail > 1)", "if (0)"),
        ("焦點沒有回到 ★", "star", "el.querySelector('#starBtn')?.focus(", "(() => {})("),
    ]
    miss = [n for n, k, a, b in rows if run(_mut(APP, a, b), only=[k]).get(k) == WANT[k]]
    if run(stk=_mut(STK, "starAsk(code, $('#view .s-head'), () => {", "(f => f())(() => {"), only=["star"]).get("star") == WANT["star"]:
        miss.append("個股頁不問")
    assert not miss, miss


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
