"""第 146 輪測試（不連網、不連資料庫）：F145-2、4、5、12～18、23～25（泡泡圖、持股、今日、自選、搜尋、選股、比較）；F145-27 補 9 個舊測試缺口。
實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter146.py"""
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock.collectors import catchup  # noqa: E402
import test_iter28 as T28  # noqa: E402
import test_iter34 as T34  # noqa: E402
import test_iter35 as T35  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter58 as T58  # noqa: E402
import test_iter60 as T60  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter63 as T63  # noqa: E402
import test_iter122 as T122  # noqa: E402
import test_iter132 as T132  # noqa: E402
import test_iter133 as T133  # noqa: E402
import test_iter140 as T140  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, CMP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/compare.js", "site/stock.js", "site/index.html", "README.md"))
EXP, HEA, CAT = (SRC(p) for p in ("twstock/export.py", "twstock/health.py", "twstock/collectors/catchup.py"))
_grab = T28._grab


def node(js):
    return T56._node("(async () => { try { console.log(JSON.stringify(await (async () => {" + js + "})())); } catch (e) { console.log(JSON.stringify('ERR ' + e.message)); } })();")


def cut(s, a, z):
    i = s.index(a)
    return s[i:s.index(z, i) + len(z)]


# ── R770：泡泡圖跌的用粗框 ──
def check_ring(app=APP):
    ln = re.search(r"^ +line: \{ width: .*?\},", app, re.M)
    o = ln and node("const gs = [3, 0, -0.01, -4, null].map(p => ({ frames: { K: [1, 1, p, 1] } })), k = 'K', text = '#111', x = { " + ln[0] + " }; return [x.line.width, x.line.color];")
    g = _grab(app, "bubbleLegend")
    return bool(ln) and (o is None or o == [[1, 1, 2.5, 2.5, 1], ["rgba(255,255,255,.45)"] * 2 + ["#111"] * 2 + ["rgba(255,255,255,.45)"]]) and "border:2.5px solid;border-radius:50%" in g and "粗框 = 跌</span>" in g


# ── R771、R772：持股頁重疊，讀取中換排序 ──
def check_ov(app=APP):
    e = re.search(r"const ov = (\[App\.hOv, .*?\)\));", app)[1]
    o = node("const code = 'A', S = { d: '1' }; const f = (h, n, nav) => { const App = { hOv: h && { dataset: h }, nav }, $ = () => n && { dataset: n }; const r = " + e + """; return r ? r.dataset : null; };
      return [f(null, { n: 'A5' }, 5), f(null, { n: 'A4' }, 5), f(null, { n: 'B5' }, 5), f({ ok: 'A1' }, {}, 5), f({ ok: 'A0' }, {}, 5), f({ ok: 'B1' }, { n: 'A5' }, 5), f(null, null, 5)];""")
    return "d.dataset.n = code + App.nav;" in _grab(app, "holdOv") and (o is None or o == [{"n": "A5"}, None, None, {"ok": "A1"}, None, {"n": "A5"}, None])


# ── R773：長卡片最下面的「收合」──
def check_fold(app=APP):
    seg = cut(app, "  $('#view').querySelectorAll('details.al-box').forEach(d => {", "}; });\n")
    o = node("""const log = [], b = {}, d = { open: true, insertAdjacentHTML: (w, h) => log.push(w, /data-fold.*>收合</.test(h)), lastElementChild: b, parentNode: { scrollIntoView: x => log.push('see', x.block, d.open) }, firstElementChild: { focus: x => log.push('focus', x.preventScroll) } };
      const $ = () => ({ querySelectorAll: () => [d] });\n""" + seg + "b.onclick(); return [log, d.open];")
    return "querySelectorAll('details.al-box')" in _grab(app, "renderToday") and (o is None or o == [["beforeend", True, "see", "nearest", False, "focus", True], False])


# ── R774、R775：執行指令只給本機；第一層標題 ──
def check_home(app=APP, html=HTML):
    ln = re.search(r"^  const lines = freshLines.*$", app, re.M)[0]
    o = node("const freshLines = () => ['資料停在 12/23，可能尚未收集。請在收集資料的電腦執行 python3 -m twstock collect', '匯出比資料庫舊'], L = 0, App = { now() {} }, esc = s => s; const f = hostname => { const location = { hostname };\n"
             + _grab(app, "atHome") + "\n" + ln + " return lines.join('').includes('python3'); }; return ['localhost', '127.0.0.1', '[::1]', 'tw-marketflow.pages.dev', 'localhost.example.com', '127x0.0.1'].map(f);")
    sites = [app[m.start() - 90:m.start()] for m in re.finditer(r"python3 -m twstock (?:export|history)", app)]
    return ((o is None or o == [True, True, True, False, False, False]) and len(sites) == 4 and all("atHome()" in s or "e.net ? failHTML" in s for s in sites) and "!atHome() || e.net ? failHTML(e)" in app
            and html.count("<h1") == 1 and '<h1 id="pageH"' in html and "new MutationObserver(() => { $('#pageH').textContent = document.title.split('｜')[0]; })" in _grab(app, "init"))


# ── R776、R777：持股「已改好」的紀錄（0053：1 股變 8 股；4747：1 股變 2 股，換算後成本仍高於界線）──
HOLD_JS = r"""
S.r146 = () => { const o = [], imp = (T, c, h) => T.run(`(() => { const H = holdLoad(); holdSwap('${c}', H['${c}'], ${JSON.stringify(h)}); H['${c}'] = ${JSON.stringify(h)}; holdSave(H); })()`), again = T => T.run('holdSp.b = holdSp.q = null'), ok = T => T.store.get('tw.holdOk') ?? null;
  const T = mk({ 4747: [1000, 9000], 2330: [1000, 95000] }); o.push(!!T.sp('4747'));
  imp(T, '4747', [2000, 4500]); o.push([ok(T), T.sp('4747')]); again(T); o.push(T.sp('4747'));                       // 匯入換算後的：不提醒，重新整理也不提醒
  imp(T, '4747', [3000, 4600]); o.push([T.sp('4747'), ok(T)]);                                                        // 已換算的再換成另一個換算後的：不提醒
  imp(T, '4747', [1000, 9000]); o.push([!!T.sp('4747'), ok(T)]); again(T); o.push(!!T.sp('4747'));                    // 再匯入變更前的：照樣提醒
  imp(T, '4747', [2000, 4500]); T.run(`(() => { const H = holdLoad(); delete H[4747]; holdSwap('4747'); holdSave(H); })()`); o.push(ok(T));   // 移除就忘記
  T.set('4747', 1000, 9000); o.push(!!T.sp('4747')); imp(T, '2330', [5, 100]); o.push(T.store.get('tw.hold'));        // 沒有變更的照存
  const U = mk({ '0053': [1000, 15000] }); U.sp('0053'); U.set('0053', 8000, 15000); U.sp('0053'); o.push(ok(U)); imp(U, '0053', [1000, 15000]); o.push([U.sp('0053').includes('應改為 8,000 股、成本 18.75'), ok(U)]); return o; };
"""


def check_hold(app=APP):
    js = T132.JS
    i = js.index("const S = {\n")
    j = js.index("\n};\n", i) + 4
    old, T132.JS = T132.JS, js[:j] + HOLD_JS + js[j:]
    try:
        o = T132.run(app, ["r146"])
    except FileNotFoundError:                                                # 沒有 node
        return True
    finally:
        T132.JS = old
    d = '{"4747":"2026-08-31"}'
    return (o.get("r146") == [True, [d, ""], "", ["", d], [True, "{}"], True, "{}", True, '{"2330":[5,100],"4747":[1000,9000]}', '{"0053":"2026-12-08q"}', [True, "{}"]]
            and "holdSwap(c, H[c], h); H[c] = h;" in app and "App.holdUndo[2] = holdOk()[c]; holdSwap(c); }" in app and "holdSave(H); holdMark(c, App.holdUndo[2]); }" in app
            and "if (e.target.matches('[data-ok]') && !App.watch.has(c)) holdSwap(c);" in app)


# ── R778、R779：搜尋 ──
def check_search(app=APP):
    fn = _grab(app, "setupSearch")
    Q = ["周轉率", "殖利率", "營收年增", "備份", "營收創新高", "漲幅", "自選", "排行"]
    a = app.replace("  const RS = {", "  const RANKS = [['to', '週轉率'], ['dy', '殖利率'], ['ry', '營收年增'], ['p+', '漲幅']];\n  const RS = {", 1)
    o = T122.run(f"const A = tab(); return {json.dumps(Q, ensure_ascii=False)}.map(A.type);", a)
    ids = {x for x, _ in re.findall(r"\['([^']+)', '([^']+)', '[^']+', -?1", _grab(app, "RANKS"))}
    new = [["#/rank/to"], ["#/help/dy", "#/rank/dy"], ["#/help/rev", "#/rank/ry"], ["#/watch"], ["#/rank/screen?rh=1&tv=0.5&xd=1&xn=1&xc=1&o=tv"], ["#/rank/p+"], ["#/watch"], ["#/rank/n+", "#/rank/f+", "#/rank/t+"]]
    rs = set(re.findall(r"(\w+): '", re.search(r"const RS = \{.*\}", fn)[0]))
    return ((o is None or o == new) and rs <= ids and fn.index("PAGES.push(") > fn.index("const PAGES = ") and "const nm = " not in fn[fn.index("PAGES.push("):fn.index("App.seen = ")])


def check_words(app=APP):
    """有空白時每個詞都有的也算；原本找得到的不變。"""
    o = T122.run("const A = tab(); return ['甲1', '甲 1', '主動 台股', '台積 zz', '台 積電'].map(A.type);", app)
    return o is None or o == [["1102"], ["1102"], ["00981A"], [], ["2330"]]


def check_keep(app=APP):
    """收起後 Enter 不進入；Cmd、Ctrl、Shift＋點交給瀏覽器，類型先存好。"""
    o = T122.run("""const A = tab(), r = []; A.type('甲'); A.key('ArrowDown'); A.App.qHide(); A.key('Enter'); r.push(A.out.hash); return r;""", app)
    c = re.search(r"    \} else if \(a\) \{\n(.*?\n)      e\.preventDefault\(\); go\(", app, re.S)
    p = c and node("""const f = (s, e) => { const o = {}, hits = [[0, s]], a = { dataset: { x: 0 } }, localStore = (k, d, v) => { o[k] = v; }; let go = 1; (() => {""" + c[1] + """ go = 2; })(); return [go, o]; };
      return [f({ ek: 'b' }, { metaKey: true }), f({ gk: 'chain', n: 'x' }, { ctrlKey: true }), f({ so: 'dvr', ek: 'all' }, { shiftKey: true }), f({}, { metaKey: true }), f({ ek: 'b' }, {})];""")
    return (o is None or o == [""]) and bool(c) and "$('#qList').hidden = true; App.qHide?.();" in _grab(app, "tipTap") and (p is None or p == [
        [1, {"etfKind": "b", "etfMkt": "all"}], [1, {"group": "chain", "focus": "x"}], [1, {"etfKind": "all", "etfMkt": "all", "etfSort": "dvr"}], [1, {}], [2, {}]])


# ── R780、R781：自選表格先留位置、個股頁的清單來源 ──
def check_place(app=APP):
    fn = _grab(app, "watchColTable")
    b = cut(fn, "  if (!S) {", "`; }\n")
    o = node("let n = 0; const list = [1], wc = 'perf', loadScreen = () => new Promise(() => {}), App = { latest: { date: 'D' } }, watchColTable = (l, w, S) => { n++; return '<table>' + JSON.stringify([l, w, S]) + '</table>'; }; const f = S => { "
             + b + " return 'T'; }; return [f(null), f({}), n];")
    r = _grab(app, "route")
    w = re.search(r"  const w = App\.wOn = .*?\n.*?\n", r)[0]
    p = node("const run = (page, k, wOn, slow, step, cur) => { const scrollAt = { w7: ['old'] }, App = { wOn, slow, wStep: step, stockCode: cur }, arg = 'A', listNow = () => ['now']; let st = null; const history = { replaceState: x => { st = x; } };\n" + w
             + " return [App.wOn, scrollAt['w' + nk], st && st.k === nk]; }; return [run('stock'), run('stock', 7), run('stock', undefined, ['prev'], 5), run('stock', undefined, ['prev']), run('stock', undefined, ['prev'], 0, 0, 'A'), run('watch', undefined, ['prev'])];")
    return ((o is None or o[1:] == ["T", 1] and "visibility:hidden" in o[0] and 'aria-hidden="true"' in o[0] and '<div class="empty">載入中…</div>' in o[0] and '[[1],"perf",{"d":"D","rows":{}}]' in o[0])
            and (p is None or p == [[["now"], ["now"], True], [["old"], ["old"], None], [["prev"], ["prev"], True], [["now"], ["now"], True], [["prev"], ["prev"], True], [None, None, None]]) and "scrollKey = nk;" in r)


# ── R782：填到一半的持股 ──
def check_draft(app=APP):
    s = cut(app, "  if (!App.watchEdit) App.dr = null;\n", "} });\n")
    o = node("class Event { constructor(t) { this.t = t; } } const f = (edit, dr) => { const log = [], el = {}, App = { watchEdit: edit, dr }, sec = { querySelector: q => q.includes('9999') ? null : el[q] ??= { dispatchEvent: e => log.push(e.t) } };\n" + s
             + " return [App.dr, Object.fromEntries(Object.entries(el).map(([k, v]) => [k, v.value])), log.length]; }; const d = { 2330: ['300', ''], 9999: ['1', ''], 2317: null }; return [f(true, d), f(false, d), f(true, null)];")
    k = [{"2317": None, "2330": ["300", ""], "9999": ["1", ""]}, {'[data-hq="2330"]': "300", '[data-hc="2330"]': ""}, 1]
    return "(App.dr ||= {})[c] = m && App.watchEdit && [a, b];" in _grab(app, "holdEdit") and "if (App.dr) delete App.dr[c];" in app and "App.dr = App.bak = " in _grab(app, "route") and "toggle('editing'); if (!App.watchEdit) App.dr = null;" in app and (o is None or o == [k, [None, {}, 0], [None, {}, 0]])


# ── R783、R784：鍵盤焦點 ──
FOC = r"""
const CSS = { escape: s => s }, body = {}, log = [];
let els = [], App = { kb: true }; const document = { activeElement: body, body, querySelectorAll: s => els.filter(e => m(e, s)) }, $ = () => ({ querySelectorAll: s => els.filter(e => s.split(', ').some(x => m(e, x))) });
const m = (e, s) => { if (s[0] === '#' && !s.includes(' ')) return '#' + e.id === s; const q = /^(?:#(\S+) )?(\w*)(?:\.([\w-]+))?(?:\[([\w-]+)(?:="(.*)")?\])?$/.exec(s); return !!q && (!q[1] || e.box === q[1]) && (!q[2] || e.localName === q[2]) && (!q[3] || e.cls === q[3]) && (!q[4] || e.at[q[4]] !== undefined && (q[5] === undefined || e.at[q[4]] === q[5])); };
const mk = (localName, at, o = {}) => { const e = { localName, at, id: '', offsetParent: 1, box: 'view', attributes: Object.keys(at).map(name => ({ name })), getAttribute: n => at[n], focus: x => { log.push([o.n || JSON.stringify(at), x.preventScroll]); document.activeElement = e; }, ...o }; e.parentNode = { closest: () => ({ id: e.box }) }; e.closest = () => localName === 'input' ? null : e; return e; };
const press = (a, b, i, kb = true) => { log.length = 0; els = a; App = { kb, foc: null }; focMark({ target: a[i] }); els = b; document.activeElement = body; focBack(); return log.map(x => x.join()).join(';'); };
"""


def check_focus(app=APP):
    o = node(FOC + _grab(app, "focMark") + "\n" + _grab(app, "focBack") + r"""
      const B = (v, o) => mk('button', { 'data-v': v }, o), X = c => mk('button', { 'data-x': c }, { cls: 'cmp-x' }), r = [];
      r.push(press([B('a'), B('b')], [B('a'), B('b')], 1), press([B('a'), B('b')], [B('a'), B('b')], 1, false), press([mk('input', { 'data-v': 'q' })], [mk('input', { 'data-v': 'q' })], 0));
      r.push(press([X('1'), X('2'), X('3')], [X('1'), X('3')], 1), press([X('1')], [mk('input', {}, { id: 'cmpQ', n: 'cmpQ' })], 0), press([B('a', { id: 'go' })], [B('z', { id: 'go', n: 'go' })], 0), press([B('a', { box: 'k2' })], [B('a', { n: '別的' }), B('a', { box: 'k2', n: '同一塊' })], 0));
      r.push(press([mk('th', { 'data-k': 'tv' })], [mk('th', { 'data-k': 'tv' })], 0), press([B('a')], [B('a', { disabled: true }), B('c')], 0)); return r;""")
    i = _grab(app, "init")
    return ((o is None or o == ['{"data-v":"b"},true', "", "", '{"data-x":"3"},true', "cmpQ,true", "go,true", "同一塊,true", '{"data-k":"tv"},true', '{"data-v":"c"},true'])
            and 0 < i.index("new MutationObserver(focBack).observe($('#view'), { childList: true, subtree: true });") < i.index("'pointerdown', () => { App.kb = false; App.foc = null; }")
            and "forEach(t => { t.tabIndex = 0; })" in _grab(app, "rowTabs") and "if (t.localName === 'th' && !e.defaultPrevented && (e.key === 'Enter' || e.key === ' '))" in app
            and "if ($('#cmpQ')?.disabled && App.kb) [...document.querySelectorAll('.cmp-x')].pop()?.focus({ preventScroll: true });" in CMP and "if (!App.touch) el.closest?.('.search')" in _grab(app, "starAsk"))


# ── R785：選股改數字後直接點別處 ──
def check_num(app=APP):
    seg = cut(app, "      if (!App.down || App.down === el) return changed();", "{ once: true });\n")
    o = node("""const f = async (down, slow, conn = true, hash = '#/rank/screen?x') => { const log = [], el = { isConnected: conn }, App = { down: down === 'el' ? el : down, slow }, st = { ps: 9 }, det = { open: 7 }, location = { hash }, history = { replaceState: (a, b, u) => log.push(u) }; let open = 0, up;
      const save = () => log.push('save' + st.ps), changed = () => log.push('draw' + open), scrQuery = () => 'Q', addEventListener = (t, g, o) => { up = g; log.push(t + o.once); }; (() => {\n""" + seg + """ })(); if (up) { up(); log.push('up'); await new Promise(r => setTimeout(r, 2)); } return log.join(); };
      return [await f(null), await f('el'), await f({}), await f({}, 1), await f({}, 0, false), await f({}, 0, true, '#/stock/2330')];""")
    w = "saveundefined,#/rank/screen?Q,mouseuptrue,up"
    return (o is None or o == ["draw0", "draw0", w + ",draw7", "saveundefined", w, w]) and "if ($('#scrCopy')) $('#scrCopy').textContent = t;" in app


# ── R788（D1371）：持股編輯填完直接點別處，先存檔、點完再重算 ──
def check_edit(app=APP):
    seg = cut(app, "  if (App.down && App.down !== qi && App.down !== ki)", "{ once: true });\n")
    o = node("""const f = async (down, conn = true) => { const log = [], qi = { isConnected: conn }, ki = {}, App = { down: down === 'q' ? qi : down === 'k' ? ki : down }, sec = {}, c = '2330'; let up;
      const addEventListener = (t, g, o) => { up = g; log.push(t + o.once); }, holdMob = (s, off) => log.push('mob' + !!off), holdEdit = (s, x) => log.push('edit' + x); (() => {\n""" + seg + """ log.push('draw'); })();
      if (up) { up(); log.push('up'); await new Promise(z => setTimeout(z, 5)); } return log.join(); };
      return [await f(null), await f('q'), await f('k'), await f({}), await f({}, false)];""")
    e = _grab(app, "holdEdit")
    return (o is None or o == ["draw"] * 3 + ["mouseuptrue,up,mobtrue,edit2330,mobfalse", "mouseuptrue,up"]) and 0 < e.index("ok = holdSave(H)") < e.index("if (App.down && App.down !== qi") < e.index("const V = holdView();")


def check_up(app=APP):                                                         # QA146-2：按右鍵、拖曳連結沒有 mouseup，也要算放開
    seg = cut(app, "  document.addEventListener('mousedown', e => { App.down", "\n") + cut(app, "  ['contextmenu', 'dragend']", "\n")
    o = node("""const h = {}, App = {}, log = [], fire = t => h[t]?.({ target: 1 }), document = { addEventListener: (t, g) => { h[t] = g; }, dispatchEvent: e => { log.push(e.t + e.o.bubbles); fire(e.t); } };
      class MouseEvent { constructor(t, o) { this.t = t; this.o = o; } }\n""" + seg + " for (const t of ['contextmenu', 'dragend']) { fire(t); fire('mousedown'); fire(t); log.push(App.down); } return log;")
    return o is None or o == ["mouseuptrue", None] * 2


def test_edit():
    assert check_edit() and check_up()


# ── R786、R787：比較頁 ──
def check_cmp(cmp=CMP):
    P = {"d": ["2025-01-02", "2026-12-23"], "c": [10, 10]}
    X = [{"dyk": k, "prices": P, "dv": [1], "ev": [{"t": "權", "d": "2026-08-01"}]} for k in ("含配股", "股本變動", None)] + [{"dyk": "含配股", "prices": P, "dv": [1], "ev": []}]
    o = node(f"const L = {{ date: '2026-12-23', stocks: {{ A: {{}} }} }}, dvYear = () => ({{ y: [{{ t: '息', c: 1, d: '2026-08-01' }}] }});\n" + _grab(cmp, "cmpDiv") + f"\nreturn {json.dumps(X, ensure_ascii=False)}.map(x => {{ const v = cmpDiv('A', x, L); return [v.r, v.s]; }});")
    ln = re.search(r"^  const ixr = X && .*$", cmp, re.M)[0]
    p = node("let n = 0, now = 1e6, bad = 1; const Date = { now: () => now }, X = 1, App = {}, getJSON = async () => { n++; if (bad) throw 1; return 'ok'; }; const f = async () => {" + ln + "\n return [ixr, n]; };"
             "const r = [await f(), await f()]; now += 59000; r.push(await f()); now += 2000; bad = 0; r.push(await f(), await f()); return r;")
    return (o is None or o == [[None, "含配股"], [None, "股本變動"], [None, "股本變動"], [10, ""]]) and (p is None or p == [[None, 1], [None, 1], [None, 1], ["ok", 2], ["ok", 2]])


def test_site():
    for f in (check_ring, check_ov, check_fold, check_home, check_hold, check_search, check_words, check_keep, check_place, check_draft, check_focus, check_num, check_cmp):
        assert f(), f.__name__


# ── F145-27：舊測試的 9 個缺口 ──
def gap_keys(exp=EXP):                                                       # QA56-02：重大訊息只在 latest.json，不進選股檔
    return "mnr" not in T60._keys(exp)


def gap_fail(hea=HEA):                                                       # QA58-01：剛好 3 次不寫「等 3 次」，4 次才寫
    f = T58._hns(hea)["run_fail_lines"]
    L = lambda n: f({"run_errors": [(datetime(2026, 12, 1, 20 - i), {"chains": "c"}) for i in range(n)], "ok_at": {}}, date(2026, 12, 1))
    return L(3) == ["⚠️  最近收集失敗：產業鏈，12/01 18:00、12/01 19:00、12/01 20:00，訊息：c"] and L(4) == ["⚠️  最近收集失敗：產業鏈，12/01 17:00、12/01 18:00、12/01 19:00 等 4 次，訊息：c"]


def gap_plan(cat=CAT):                                                       # QA58-01：家數照傳入的寫
    return T58._plan(T58.TM(12, 1, 22), {"financials_on": T58.D(11, 27), "balance_on": None}, 7, cat).get("balance") == (2026, 3, 7)


def gap_year(app=APP):                                                       # QA60-01、QA64-02：滿幾年的邊界；第二行照滿幾年寫，不看天數
    T = [("2025-12-03", "2026-12-02"), ("2025-12-02", "2026-12-02"), ("2024-02-29", "2025-02-28"), ("2022-12-03", "2026-12-02"), ("2022-12-31", "2026-12-02"), ("2024-12-31", "2027-01-01")]
    ld = re.search(r"^  ld: (\['上市櫃日期'.*?, 1\]),", app, re.M)[1]
    o = T60._node("\n".join(T60._grab(app, n) for n in T35.NAMES) + "\n" + T35.HEAD + f"\nconst LDC = {ld};\nconsole.log(JSON.stringify({json.dumps(T)}.map(([l, d]) => {{ const x = screenRow('A', {{ c: 1, ld: l }}, {{ d, rows: {{}} }}); return [x.ly, x.lda, LDC[2](1, x).split('>')[1].split('<')[0]]; }})));")
    return o is None or o == [[0, 364, "未滿 1 年"], [1, 365, "滿 1 年"], [0, 365, "未滿 1 年"], [3, 1460, "滿 3 年"], [3, 1432, "滿 3 年"], [2, 731, "滿 2 年"]]


def gap_since(exp=EXP):                                                      # QA61-01：每檔多列時，起點仍是最早的一列
    line = next(l for l in exp.splitlines() if l.startswith("    dtx = _load_dt("))
    P = {"A": [(date(2025, 10, 30), 1), (date(2026, 12, 3), 1)], "B": [(date(2026, 1, 5), 1), (date(2026, 12, 2), 1)]}
    return eval(line.split("=", 1)[1].split("#")[0], {"prices": P, "latest_date": date(2026, 12, 3), "timedelta": timedelta, "cur": None, "_load_dt": lambda c, s: s}) == date(2025, 10, 30)


def gap_zero(stk=STK):                                                       # QA61-01：0% 照畫、圖例寫 0.00%；空白剛好在當沖資料日也要說明
    ra, cs = T61.RA, T61.CASES
    T61.RA, T61.CASES = [0 if i in (100, 110, T61.N - 2) else v for i, v in enumerate(ra)], [["空白在資料日當天", {"d": "2026-10-05", "ra": [10, 15, 20, 30, None]}]]
    try:
        return T61.check_html(stk) == [] and T61.check_chart(stk) == []
    finally:
        T61.RA, T61.CASES = ra, cs


def gap_bt(stk=STK):                                                         # QA63-01：只有 2 季也畫；負債比長度不同不畫；沒有切換鈕時不綁
    run = T63.RUN[:T63.RUN.index("const out = [")].replace("? null : el(s);", "|| s === '#btSeg' && !html.includes('id=\"btSeg\"') ? null : el(s);") + """
const out = [run({ ...G, q: 202503 }, { roe: [1, 2], dr: [5, 6], bv: [1, 2] }, F('ci', [202502, 202503])), run(G, { ...T, dr: T.dr.slice(1) }, F('ci')), run({ q: 202603, bv: 1, bvp: 1 }, { bv: T.bv }, F('fh'))].map(r => [(r.after.match(/class="fb"/g) || []).length - (r.before.match(/class="fb"/g) || []).length, r.err]);
console.log(JSON.stringify(out));"""
    o = T63._node(T63.AT + "\n".join(_grab(APP, n) for n in ("localStore", "fmt", "sgn", "cls", "isNum", "REV_BASE", "epsLow", "noteHTML", "segHTML", "onSeg")) + "\n" + "\n".join(_grab(stk, n) for n in ("qName", "qShort", "renderFin", "renderBs", "renderBt")) + run)
    return o is None or o == [[2, None], [0, None], [8, None]]


def rd(p):
    f = ROOT / "site" / "data" / p
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def gap_ld(S, xs):                                                           # QA60-02：上市日期不能整批沒有
    return S is None or sum(v is not None for v in S["ld"]) >= len(S["codes"]) * .95 and all(x is None or x.get("co") for x in xs)


def gap_ra(x):                                                               # QA61-02：2330 的當沖比率前段也要有
    return x is None or all(sum(v is not None for v in x["dt"]["ra"][i:i + 40]) >= 36 for i in range(0, len(x["dt"]["ra"]) - 40, 40))


BT = {"1101": ("roe", 202304, 3.6), "2317": ("dr", 202402, 56.6)}


def gap_mid(c, x):                                                           # QA63-02：中間幾季的數字（季別不在範圍內就不比）
    k, q, v = BT[c]
    return x is None or q not in x["bt"]["q"] or x["bt"][k][x["bt"]["q"].index(q)] == v


GAPS = (gap_keys, gap_fail, gap_plan, gap_year, gap_since, gap_zero, gap_bt)


def test_gaps():
    for f in GAPS:
        assert f(), f.__name__
    S, X = rd("screen.json"), {c: rd(f"stocks/{c}.json") for c in ("2330", "1101", "2317")}
    assert gap_ld(S, X.values()) and gap_ra(X["2330"]) and gap_mid("1101", X["1101"]) and gap_mid("2317", X["2317"])
    if S and all(X.values()):                                                # 資料改壞要擋下
        ra = X["2330"]["dt"]["ra"]
        assert not gap_ld({**S, "ld": [None] * len(S["ld"])}, []) and not gap_ld(S, [{}]) and not gap_ra({"dt": {"ra": [None] * 200 + ra[200:]}})
        for c, (k, q, v) in BT.items():
            b = X[c]["bt"]
            assert q not in b["q"] or not gap_mid(c, {"bt": {**b, k: [y + 1.2 if y else 9 for y in b[k]]}})


def check_files(html=HTML, readme=README):
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("compare.js", CMP)))
            and readme.count("python3 tests/test_iter146.py ") == 1 and sum(l.startswith("- 第 146 輪") for l in readme.splitlines()) == 1)


def test_docs():
    assert check_files()
    new = "\n".join(l for l in (APP + CMP + README).splitlines() if "第 146 輪" in l or "F145-" in l)
    assert not [w for w in T61.WORDS if w in new], [w for w in T61.WORDS if w in new]


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    A, C = APP, CMP
    L = [
        ("平盤也粗框", check_ring, A, "width: gs.map(g => g.frames[k][2] < 0", "width: gs.map(g => g.frames[k][2] <= 0"), ("框仍是白色", check_ring, A, "color: gs.map(g => g.frames[k][2] < 0 ? text", "color: gs.map(g => g.frames[k][2] < 0 ? '#fff'"), ("圖例沒寫", check_ring, A, " 粗框 = 跌</span>", "</span>"),
        ("換頁仍放回", check_ov, A, "o.dataset.n === code + App.nav)", "o.dataset.n)"), ("沒記讀取中", check_ov, A, "d.dataset.n = code + App.nav;", ""), ("收合沒回標題", check_fold, A, "d.parentNode.scrollIntoView({ block: 'nearest' });", ""), ("沒有收合", check_fold, A, "d.lastElementChild.onclick = () => { d.open = false;", "d.lastElementChild.onclick = () => {"),
        ("公開站顯示指令", check_home, A, "esc(atHome() ? x : x.replace(", "esc(1 ? x : x.replace("), ("網址判斷太寬", check_home, A, r"/^(localhost|127\.0\.0\.1|\[::1\])$/", r"/^(localhost|127\.0\.0\.1|\[::1\])/"), ("標題沒跟著換", check_home, A, "$('#pageH').textContent = document.title", "$('#pageX').textContent = document.title"),
        ("移除還記得", check_hold, A, "  holdMark(c);\n  if (h) holdSp", "  if (h) holdSp"), ("匯入正確的還提醒", check_hold, A, "holdSp.b[c] = [o[0] / k, was.endsWith('q') ? o[1] : o[1] * k];", "delete holdSp.b?.[c];"), ("匯入沒先存紀錄", check_hold, A, "  if (h) holdSp(L, c, h, e);\n}", "}"), ("只改股數的算錯", check_hold, A, "was.endsWith('q') ? o[1] : o[1] * k", "o[1] * k * k"),
        ("周轉率找不到", check_search, A, "to: '周轉率'", "to: ''"), ("備份連錯", check_search, A, "['#/watch', '備份、匯入'", "['#/etf', '備份、匯入'"), ("新的排在前面", check_search, A, "PAGES.push(...(typeof", "PAGES.unshift(...(typeof"),
        ("只要一個詞", check_words, A, "ws.every(w => c.toLowerCase() === w || nm(s).includes(w))", "ws.some(w => c.toLowerCase() === w || nm(s).includes(w))"), ("收起仍選取", check_keep, A, "list.hidden = true; active = -1; };", "list.hidden = true; };"), ("新分頁沒帶類型", check_keep, A, "...s?.ek && { etfKind: s.ek, etfMkt: 'all' }, ", ""), ("Shift 沒交給瀏覽器", check_keep, A, "if (e.metaKey || e.ctrlKey || e.shiftKey) {                ", "if (e.metaKey || e.ctrlKey) {                "),
        ("沒留高度", check_place, A, '<div style="visibility:hidden" aria-hidden="true">', '<div hidden>'), ("讀取中去別頁沒記", check_place, A, "if (w && !k) history.replaceState({ k: nk }, '');", ""), ("連點兩列沒有清單", check_place, A, ": App.slow && App.wOn || listNow()", ": listNow()"),
        ("草稿不見", check_draft, A, "if (q) { q.value = v[0];", "if (0) { q.value = v[0];"), ("完成後還留著", check_draft, A, "  if (!App.watchEdit) App.dr = null;\n", "  if (!App.watchEdit) App.dr = null;\n".replace("!App", "0 && App")), ("匯入的被蓋掉", check_draft, A, "if (App.dr) delete App.dr[c];", ""),
        ("滑鼠也移焦點", check_focus, A, "if (!App.kb || !el) return;", "if (!el) return;"), ("會捲動", check_focus, A, "ok('.cmp-x').pop())?.focus({ preventScroll: true });", "ok('.cmp-x').pop())?.focus({});"), ("移除後不見", check_focus, A, " || near[Math.min(foc.i, near.length - 1)]", ""), ("別塊的同名鈕", check_focus, A, "id === 'view' ? '' : '#' + id + ' '", "''"),
        ("改數字先重畫", check_num, A, "if (!App.down || App.down === el) return changed();", "return changed();"), ("換頁了還畫", check_num, A, "el.isConnected && !App.slow && location.hash.startsWith('#/rank/screen')", "el.isConnected"),
        ("離開後還留著", check_draft, A, "toggle('editing'); if (!App.watchEdit) App.dr = null;", "toggle('editing');"), ("右鍵不算放開", check_up, A, "['contextmenu', 'dragend'].forEach", "['dragend'].forEach"),
        ("填完先重算", check_edit, A, "if (App.down && App.down !== qi && App.down !== ki)", "if (0)"), ("不在畫面上還算", check_edit, A, "if (qi.isConnected) { holdMob", "if (1) { holdMob"),
        ("含配股寫成股本變動", check_cmp, C, "chg && x.dyk || ", ""), ("沒有變動也寫", check_cmp, C, "chg && x.dyk || ", "x.dyk || "), ("每次都等", check_cmp, C, "Date.now() - App.ixrBad < 60000", "0"), ("不再重試", check_cmp, C, "< 60000 ?", "< 6e9 ?"),
        ("選股檔多一欄", gap_keys, EXP, 'SCREEN_KEYS = (', 'SCREEN_KEYS = ("mnr", '), ("3 次也寫等", gap_fail, HEA, 'ts[:3]) + (f" 等 {len(ts)} 次" if len(ts) > 3', 'ts[:3]) + (f" 等 {len(ts)} 次" if len(ts) >= 3'), ("家數寫死", gap_plan, CAT, "(*fq, bal)", "(*fq, 3)"),
        ("用 365.25 天", gap_year, A, "x.ly = S.d.slice(0, 4) - x.ld.slice(0, 4) - (S.d.slice(5) < x.ld.slice(5) ? 1 : 0);", "x.ly = Math.floor(x.lda / 365.25);"), ("只看年份", gap_year, A, " - (S.d.slice(5) < x.ld.slice(5) ? 1 : 0);", ";"), ("第二行看天數", gap_year, A, "(x.ly >= 1 ? '滿 '", "(x.lda >= 365 ? '滿 '"),
        ("起點用最後一列", gap_since, EXP, "min(rows[0][0] for rows in prices.values()))   # 第 55 輪", "min(rows[-1][0] for rows in prices.values()))   # 第 55 輪"), ("0% 變空白", gap_zero, STK, "data.dt.ra[i]])), R = raw.map(r => m[r.d] ?? null)", "data.dt.ra[i]])), R = raw.map(r => m[r.d] || null)"), ("0% 圖例空白", gap_zero, STK, "${R[j] == null ? '--'", "${!R[j] ? '--'"), ("當天不說明", gap_zero, STK, "data.prices.d[i] <= DT.d", "data.prices.d[i] < DT.d"),
        ("2 季不畫", gap_bt, STK, "|| n < 2 ||", "|| n < 3 ||"), ("負債比長度沒檢查", gap_bt, STK, "(T.dr && !ok(T.dr)) || ", ""), ("沒有鈕也綁", gap_bt, STK, "if (opts.length > 1) onSeg('btSeg'", "onSeg('btSeg'"),
    ]
    for name, f, src, a, b in L:
        assert a in src, name
        try:
            good = f(src.replace(a, b))
        except Exception:  # noqa: BLE001 反證讓程式丟例外也算擋下
            good = False
        assert not good, name
    print(f"  反證 {len(L) + 2} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
