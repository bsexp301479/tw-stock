"""第 113 輪（不連網、不連資料庫）：可點的列用鍵盤操作（R535、R536）、開新分頁（R537）、清單列重畫後的焦點（R538）、
選取狀態（R539）、比較頁與選股的焦點（R540、R541）、泡泡與清單同一族群（R542）。
取出 app.js、compare.js 的程式在 node 用假畫面執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter113.py
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, CMP, CSS, HTML, README = (SRC(p) for p in ("site/app.js", "site/compare.js", "site/app.css", "site/index.html", "README.md"))
_node, _mut = T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def _cut(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


ROWS = r"""
let foc = null; const opened = [], window = { open: u => opened.push(u) };
class MouseEvent { constructor(type, o) { Object.assign(this, { type, button: 0 }, o); } }
const mk = (kind, v, o = {}) => ({ kind, dataset: { [kind]: v }, tabIndex: -1, offsetParent: {}, attr: {}, clicks: [], sub: false, edit: false, ...o,
  matches(s) { return s.split(', ').some(p => p.includes(`[data-${kind}]`) && !(this.sub && p.includes(':not(.hl-sub)'))); },
  closest(s) { return s === '.editing' ? (this.edit ? {} : null) : s.startsWith('#view tr') ? (s.includes(`tr[data-${kind}]`) ? this : null) : null; },
  focus() { foc = this; }, dispatchEvent(e) { this.clicks.push([e.type, !!e.metaKey, !!e.ctrlKey, e.bubbles, e.cancelable]); } });
const group = rs => { const p = { children: rs }; rs.forEach(r => { r.parentNode = p; }); return rs; };
const btn = on => ({ classList: { contains: () => on }, attr: {}, setAttribute(k, v) { this.attr[k] = String(v); } });
const T = group([mk('code', '1101', { offsetParent: null }), mk('code', '2330'), mk('code', '2330', { sub: true }), mk('code', '2317'), mk('code', '2454')]);
const B = group([mk('bl', '甲'), mk('bl', '乙')]), F = group([mk('group', '丙')]), E = group([mk('etf', '0050')]), seg = [btn(true), btn(false)], nav = [btn(false), btn(true)];
const view = { querySelectorAll: s => s.startsWith('.seg button') ? seg : [...T, ...B, ...F, ...E].filter(r => r.matches(s)) }, $ = () => view, document = { querySelectorAll: () => nav };
const ev = (t, o) => { const e = { target: t, button: 0, type: 'click', p: 0, s: 0, preventDefault() { this.p++; }, stopPropagation() { this.s++; }, ...o }; return e; };
const key = (t, k, o) => { const e = ev(t, { key: k, ...o }); rowKey(e); return e.p; }, ti = rs => rs.map(r => r.tabIndex).join();
const inner = tr => ({ matches: () => false, closest: s => s.startsWith('a,') ? {} : tr.closest(s) }), cell = tr => ({ closest: s => s.startsWith('a,') ? null : tr.closest(s) });
"""


def check_rows(app=APP):
    """R535～R537、R539：一組列一個停靠點、上下鍵、Enter、開新分頁、選取狀態。"""
    o = _node(ROWS + _cut(app, "const ROW = ", "// ─── 啟動 ─") + r"""
const R = {}; rowTabs(); rowTabs(); T[1].offsetParent = null; rowTabs(); R.hide = ti(T); T[1].offsetParent = {}; rowTabs(); R.show = ti(T); T[3].tabIndex = -1; T[1].tabIndex = 0; R.init = [ti(T), ti(B), ti(F), ti(E)]; R.aria = [...seg, ...nav].map(b => Object.values(b.attr).join());
R.down = [key(T[1], 'ArrowDown'), foc === T[3], ti(T)]; R.down2 = [key(T[3], 'ArrowDown'), foc === T[4], key(T[4], 'ArrowDown'), foc === T[4], ti(T)]; rowTabs(); R.keep = ti(T);
R.up = [key(T[4], 'ArrowUp'), foc === T[3], ti(T)]; R.mod = [key(T[3], 'ArrowDown', { altKey: true }), foc === T[3]];
R.enter = [key(T[3], 'Enter'), key(T[3], 'Enter', { metaKey: true }), key(T[3], 'Enter', { ctrlKey: true }), T[3].clicks]; R.space = [key(T[3], ' '), T[3].clicks.length, key(B[0], ' '), B[0].clicks.length, key(T[3], 'Tab')];
R.inner = [key(inner(T[1]), 'Enter'), key(inner(T[1]), 'ArrowDown')];
const nt = (t, o) => { opened.length = 0; const e = ev(t, o); rowNewTab(e); return [opened.join(), e.p, e.s].join('|'); }, c = cell(T[1]), M = { metaKey: true }, ed = mk('code', '9999', { edit: true });
R.nt = [nt(c, M), nt(c, { ctrlKey: true }), nt(c, { type: 'auxclick', button: 1 }), nt(c, { type: 'mousedown', button: 1 }), nt(cell(E[0]), M), nt(cell(T[2]), M)];
R.no = [nt(c, {}), nt(c, { type: 'auxclick', button: 2 }), nt(inner(T[1]), M), nt(cell(ed), M), nt(cell(B[0]), M), nt(cell(F[0]), M), nt(c, { shiftKey: true })];
console.log(JSON.stringify(R));""")
    if o in (None, "ERR"):
        return o is None
    s = "#/stock/2330|1|1"
    return (o["hide"] == o["show"] == "-1,-1,-1,0,-1" and o["init"] == ["-1,0,-1,-1,-1", "0,-1", "0", "0"] and o["aria"] == ["true", "false", "false", "page"]
            and o["down"] == [1, True, "-1,-1,-1,0,-1"] and o["down2"] == [1, True, 1, True, "-1,-1,-1,-1,0"] and o["keep"] == "-1,-1,-1,-1,0"
            and o["up"] == [1, True, "-1,-1,-1,0,-1"] and o["mod"] == [0, True]
            and o["enter"] == [1, 1, 1, [["click", False, False, True, True], ["click", True, False, True, True], ["click", False, True, True, True]]]
            and o["space"] == [0, 3, 1, 1, 0] and o["inner"] == [0, 0]
            and o["nt"] == [s, s, s, "|1|1", "#/stock/0050|1|1", s] and o["no"] == ["|0|0"] * 7)


def check_wire(app=APP):
    """監聽掛在 document 一次；開新分頁在 capture；換列後畫面更新也會補。"""
    i = _cut(app, "async function init(again)", "document.addEventListener('DOMContentLoaded'")
    return ("new MutationObserver(rowTabs).observe($('#view'), { childList: true, subtree: true, attributeFilter: ['class', 'hidden'] });" in i
            and "document.addEventListener('keydown', rowKey);" in i and "['mousedown', 'click', 'auxclick'].forEach(t => document.addEventListener(t, rowNewTab, true));" in i)


def check_link(app=APP):
    """QA113-3：點列內的連結不換成該列的個股頁；點列的其他地方照原本。"""
    o = _node("const location = { hash: '' }, tr = { dataset: { code: '2330' } };\n" + _cut(app, "function onRowClick(e) {", "// ─── 泡泡圖 ─") + r"""
const run = a => { location.hash = ''; onRowClick({ target: { closest: s => s === 'tr[data-code]' ? tr : s === 'a' && a ? {} : null } }); return location.hash; };
console.log(JSON.stringify([run(false), run(true)]));""")
    return o is None or o == ["#/stock/2330", ""]


def check_list(app=APP):
    """R538：用鍵盤展開／收合後焦點留在同一列；用滑鼠點時不聚焦。"""
    o = _node(r"""
let h, foc = []; const App = { blOpen: null }, localStore = () => {}, bubbleList = () => 'L', CSS = { escape: x => x }, groups = [], window = { scrollBy() {} }, document = {};
const row = { dataset: { bl: '甲' }, tabIndex: -1, getBoundingClientRect: () => ({ top: 0 }), closest: s => s === 'tr[data-bl]' ? row : null }, neu = { ...row, focus: o => foc.push([neu.tabIndex, o.preventScroll]) };
const box = { addEventListener: (t, f) => { h = f; }, innerHTML: '' }, $ = s => s === '#blBox' ? box : neu;
""" + _cut(app, "    $('#blBox').addEventListener('click', e => {", "    if (App.blJump)") + r"""
document.activeElement = {}; h({ target: row }); const a = foc.length, o1 = App.blOpen; document.activeElement = row; h({ target: row });
console.log(JSON.stringify([a, o1, foc, App.blOpen]));""")
    return o is None or o == [0, "甲", [[0, True]], None]


def check_bubble(app=APP):
    """R542：點泡泡後清單展開同一個族群。"""
    o = _node(r"""
let h; const App = { blOpen: '乙', blAll: true }, groups = [{ name: '甲' }], out = [], localStore = (k, d, v) => out.push(k + v), showGroup = g => out.push(g.name), narrow = false, gd = { on: (t, f) => { h = f; } };
""" + _cut(app, "    gd.on('plotly_click', ev => {", "\n  });\n}") + "\nh({ points: [{ customdata: ['甲'] }] }); h({ points: [{ customdata: ['無'] }] }); console.log(JSON.stringify([App, out]));")
    return o is None or o == [{"blOpen": "甲", "blAll": False}, ["focus甲", "甲"]]


def check_screen(app=APP):
    """R541：重畫後焦點回到同一個勾選框或門檻；焦點已不在條件上時不聚焦；換頁中（QA113-2）不重畫。"""
    o = _node(r"""
let st = { ps: 1 }, drawn = 0; const App = {}; const foc = [], save = () => {}, draw = () => { drawn++; document.activeElement = { dataset: {} }; }, document = {};
const $ = s => /"(undefined|z)"/.test(s) ? null : { focus: o => foc.push([s, drawn, o.preventScroll]) };
""" + _cut(app, "    const changed = () => {", "    onModeSeg();") + r"""
for (const d of [{ c: 'to' }, { v: 'cg' }, {}, { x: 'z' }]) { document.activeElement = { dataset: d }; changed(); }
App.slow = 1; changed(); console.log(JSON.stringify([foc, st, drawn]));""")
    return o is None or o == [[['#view .scr-c [data-c="to"]', 1, True], ['#view .scr-c [data-v="cg"]', 2, True]], {}, 4]


def check_cmp(cmp=CMP):
    """R540：Enter 加入後，有滑鼠的裝置焦點回到輸入框；觸控裝置不聚焦。"""
    go, line = _cut(cmp, "  const go = (l, v) =>", "\n"), _cut(cmp, "      if (h) go(list.concat(h[0]), k)", "\n")
    o = _node(r"""
let fine, log; const history = { replaceState() {} }, cmpUrl = () => '', window = { redrawKeepScroll: async () => { log.push('draw'); } }, list = ['a'], k = 'x', h = ['b'];
const matchMedia = q => ({ matches: q === '(hover:hover) and (pointer:fine)' && fine }), $ = s => ({ focus: o => log.push(s + o.preventScroll) });
""" + go + "\nconst run = async f => { fine = f; log = [];\n" + line + "\n await new Promise(r => setTimeout(r, 5)); return log.join(); };\n(async () => console.log(JSON.stringify([await run(true), await run(false)])))();")
    return o is None or o == ["draw,#cmpQtrue", "draw"]


def check_css(css=CSS):
    return (".tbl tr:focus-visible>td{box-shadow:inset 0 2px var(--blue),inset 0 -2px var(--blue)}" in css
            and ".tbl tr[tabindex],.bar-row[tabindex]{scroll-margin:calc(var(--top-h,56px) + 90px) 0 80px}" in css)


def test_checks():
    for f in (check_rows, check_wire, check_link, check_list, check_bubble, check_screen, check_cmp, check_css):
        assert f(), f.__name__


def test_files():
    assert all(f'{n}?v={SHA(s)}"' in HTML for n, s in (("app.js", APP), ("compare.js", CMP), ("app.css", CSS)))
    assert README.count("python3 tests/test_iter113.py ") == 1 and README.count("- 第 113 輪鍵盤操作與開新分頁：") == 1


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("每列都停", check_rows, "if (r !== s && r.tabIndex === 0) r.tabIndex = -1;", "r.tabIndex = 0;"), ("篩選後兩個停靠點", check_rows, "[...p.children].forEach(r => { if (r !== s", "R.forEach(r => { if (r !== s"), ("換頁中重畫", check_screen, "if (App.slow) return; draw();", "draw();"), ("副列也停", check_rows, "tr[data-code]:not(.hl-sub), tr[data-etf]", "tr[data-code], tr[data-etf]"),
        ("隱藏的列也算", check_rows, " && r.offsetParent)", ")"), ("清單列沒有停靠點", check_rows, "tr[data-bl], .bar-row", ".bar-row"), ("舊列沒有取消", check_rows, "R.forEach(r => { r.tabIndex = -1; }); ", ""),
        ("上下相反", check_rows, "ArrowDown: 1, ArrowUp: -1", "ArrowDown: -1, ArrowUp: 1"), ("列內元件被攔", check_rows, "if (!t.matches(ROW)) return;", ""), ("股票列空白鍵也開", check_rows, "e.key === ' ' && t.dataset.bl", "e.key === ' '"),
        ("Enter 沒帶 Cmd", check_rows, "metaKey: e.metaKey, ", ""), ("連結被攔", check_rows, "e.target.closest('a, button, input') || ", ""), ("編輯模式也開", check_rows, " || tr.closest('.editing')", ""),
        ("右鍵也開", check_rows, "e.button === 1 ||", "e.button ||"), ("按下就開", check_rows, "if (e.type !== 'mousedown') window.open", "window.open"), ("原分頁也換頁", check_rows, "e.preventDefault(); e.stopPropagation();\n  if (e.type", "e.preventDefault();\n  if (e.type"),
        ("沒有按下狀態", check_rows, "b.classList.contains('on')))", "false))"), ("沒有目前頁", check_rows, "? 'page' : 'false'", "? 'true' : 'false'"),
        ("不是 capture", check_wire, "document.addEventListener(t, rowNewTab, true)", "document.addEventListener(t, rowNewTab)"), ("篩選後不補", check_wire, "attributeFilter: ['class', 'hidden'] });   // 第 113 輪", "attributeFilter: ['class'] });"),
        ("列內連結被搶", check_link, "if (!e.target.closest('a')) location.hash", "location.hash"), ("清單焦點不見", check_list, "r.tabIndex = 0; r.focus({ preventScroll: true });", ""), ("滑鼠也聚焦", check_list, "foc = tr === document.activeElement", "foc = true"),
        ("清單不同族群", check_bubble, "App.blOpen = name; App.blAll = false; showGroup", "showGroup"), ("選股焦點不見", check_screen, "?.focus({ preventScroll: true }); };   // 第 113 輪 D880", "; };"),
        ("門檻焦點錯", check_screen, "[data-${c ? 'c' : 'v'}=", "[data-c="),
    ]
    cmp_rows = [("手機也聚焦", "if (matchMedia('(hover:hover) and (pointer:fine)').matches) $('#cmpQ')", "$('#cmpQ')"), ("沒有等重畫", "return window.redrawKeepScroll?.();", "window.redrawKeepScroll?.();")]
    bad = [(n, f, _mut(APP, a, b)) for n, f, a, b in rows] + [(n, check_cmp, _mut(CMP, a, b)) for n, a, b in cmp_rows] + [("沒有框線", check_css, _mut(CSS, "inset 0 2px var(--blue),", ""))]
    miss = []
    for name, f, src in bad:
        try:
            ok = f(src)
        except (IndexError, KeyError, AttributeError, TypeError, ValueError):   # 改壞後輸出不成形也算擋下
            ok = False
        if ok:
            miss.append(name)
    assert not miss, miss


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
