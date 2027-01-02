"""第 117 輪（不連網、不連資料庫）：手機持股表的欄序（R554）、今日頁的自選事件捲到對應的卡片（R555）、從自選頁進個股頁時的上一檔／下一檔（R556）。
在 node 載入整份 app.js、tools.js（假的表格、瀏覽紀錄），上一檔／下一檔那一段從 stock.js 取出執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的情境會失敗。

  python3 tests/test_iter117.py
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
APP, STK, TOOLS, CSS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/tools.js", "site/app.css", "site/index.html", "README.md"))
_mut = T52._mut

JS = r"""
const vm = require('vm'), SRC = JSON.parse(require('fs').readFileSync(0, 'utf8')), cut = (s, a, b) => { const i = s.indexOf(a); return s.slice(i, s.indexOf(b, i)); };
function open() {
  const T = { els: {}, raf: [], draws: [] }, H = [{ url: '#/today/ov', state: null }]; let at = 0;
  const view = { innerHTML: '', addEventListener() {}, querySelectorAll: () => [] };
  const history = { get state() { return H[at].state; }, replaceState(s, t, u) { H[at].state = s; if (u) H[at].url = u; } };
  const location = { get hash() { return H[at].url; }, replace(u) { H[at] = { url: u, state: null }; T.rep = (T.rep || 0) + 1; } };
  const c = vm.createContext({ document: { title: '', addEventListener() {}, querySelector: s => T.els[s] || (s === '#view' ? view : null), querySelectorAll: () => [], documentElement: { dataset: {} } }, localStorage: { getItem: k => k === 'tw.watch' ? '["0050","2330","9999","2317","00878"]' : null, setItem() {} },
    location, history, console, matchMedia: () => ({ matches: false }), addEventListener() {}, requestAnimationFrame: f => T.raf.push(f), setTimeout: () => 1, clearTimeout() {}, scrollTo: (x, y) => { T.y = y; }, scrollY: 0 });
  c.window = c; T.run = s => vm.runInContext(s, c); T.view = view; T.c = c; T.H = H;
  T.run('{ let i = 0; Math.random = () => (i = (i + 1) % 1000) / 1000; }'); T.run(SRC.app); T.run(SRC.tools);   // 第 244 輪：同一毫秒換兩次頁時鍵不可相同
  T.run(`App.latest = { date: '2026-12-22', flow_date: '2026-12-22', nx: { '0050': ['2027-01-04', '息', null] }, stocks: { 2330: { n: '台積電', c: 100, ch: 1, mnr: ['2026-12-20', 2] }, 2317: { n: '鴻海', c: 200, ch: 1, dsp: ['a', 'b'] } }, etfs: { rows: { '0050': { n: '元大台灣50', c: 90, ch: 0 }, '00878': { n: '國泰永續高股息', c: 20, ch: 0 } } } }`);
  c.__d = s => T.draws.push(s);
  T.run("disposeFuturesChart = () => {}; renderWatch = () => __d('watch'); routes.today = routes.tools = () => {}; window.renderStock = code => { if (window.FAIL) throw Error('x'); App.stockCode = code; __d(code + App.wOn); };");
  T.go = async u => { H.splice(at + 1, 9, { url: u, state: null }); at++; await T.run('route()'); return T.run('!!App.wOn'); };
  T.move = async n => { at += n; await T.run('route()'); return location.hash + T.run('!!App.wOn'); };
  T.step = async (u, d) => { T.run(`App.wStep = '${d}'`); location.replace(u); await T.run('route()'); return T.run('!!App.wOn'); };
  return T;
}
// 假的持股表：每格只有字和 class
const cell = (t, k = []) => { const s = new Set(k), x = { t, classList: { add: c => s.add(c), remove: c => s.delete(c), contains: c => s.has(c) }, cloneNode: () => cell(t, [...s]) }; return x; };
const row = pre => { const r = { cells: [0, 1, 2, 3, 4, 5, 6, 7].map(i => cell(pre + i)) }; const bind = x => { x.remove = () => r.cells.splice(r.cells.indexOf(x), 1); x.after = m => { r.cells.splice(r.cells.indexOf(x) + 1, 0, m); bind(m); }; }; r.cells.forEach(bind); return r; };
const table = foot => { const h = row('h'), b = row('b'), f = foot ? [row('f')] : []; return { rows: [h, b, ...f], tFoot: { rows: f } }; };
const sec = (tabs, on) => { const s = { on, h: {}, classList: { contains: () => s.on, add: () => { s.on = true; } }, addEventListener: (t, f) => { s.h[t] = f; }, querySelector: () => ({ focus() {} }), querySelectorAll: q => { const c = q.split('.')[2]; return c ? tabs.flatMap(t => t.rows.flatMap(r => r.cells.filter(x => x.classList.contains(c)))) : tabs; } }; return s; };
const see = (t, hide) => t.rows.map(r => r.cells.filter(x => !x.classList.contains(hide)).map(x => x.t).join('')).join(' ');   // 手機藏 .w-c、桌機藏 .w-m
const S = {
  // 手機、桌機看到的欄；編輯中、重算時、還沒填持股的表是原欄序；重複執行結果相同
  mob() { const T = open(), o = []; T.run('holdHide = () => {}'); const a = table(1), b = table(0), s = sec([a, b], false); T.c.__s = s; const p = () => o.push([see(a, 'w-c'), see(a, 'w-m'), see(b, 'w-c'), a.rows[1].cells.length].join('|'));
    T.run('holdMob(__s)'); p(); T.run('holdMob(__s)'); p(); T.run('holdMob(__s, true)'); p(); s.on = true; T.run('holdMob(__s)'); p(); return o; },
  // 接線：畫好、按「編輯／完成」、按「填入」時重排；輸入時先還原欄序才重算，再排回
  wire() { const T = open(), a = table(1), s = sec([a], false), o = [], n = () => a.rows[1].cells.length; let k; T.c.__s = s; T.els['#watchEdit'] = { addEventListener: (t, f) => { k = f; } }; T.c.__n = () => o.push('edit' + n());
    T.run('holdHide = () => {}; holdEdit = () => __n(); holdWire(__s)'); o.push(n()); s.h.change({ target: { dataset: { hq: '2330' } } }); o.push(n()); s.on = true; k(); o.push(n()); s.on = false; k(); o.push(n()); s.h.click({ target: { closest: () => ({ dataset: { hfill: '2330' } }) }, stopPropagation() {} }); o.push(n()); return o; },
  // 今日頁兩個連結；只有一種時只有一個
  today() { const T = open(), f = () => [...T.run('watchToday(App.latest, () => "")').matchAll(/<a class="w-ev-l" href="(.*?)">(.*?)<\/a>/g)].map(m => m[1] + ' ' + m[2]); const a = f(); T.run('App.latest.nx = {}'); const b = f(); T.run("App.latest.nx = { 2330: ['2027-01-04', '息', 1] }; App.latest.stocks[2330].mnr = null; App.latest.stocks[2317].dsp = null"); return [a, b, f()]; },
  // 換頁：網址換回 #/watch，捲到頂端之後才捲到卡片；一般進自選頁、返回時不捲到卡片
  async jump() { const T = open(), o = []; for (const k of ['ev', 'nx']) T.els['#view .w-' + k] = { scrollIntoView: () => o.push('to ' + k) }; for (const u of ['#/watch/ev', '#/watch/nx', '#/watch']) { await T.go(u); o.push(T.H.at(-1).url, T.y, T.raf.length); T.raf.splice(0).forEach(f => f()); } await T.go('#/today/ov'); await T.move(-1); o.push(T.raf.length); await T.move(-2); o.push(T.raf.length); return o; },
  // 從自選進來才有；換檔、同一檔換分頁、返回與前進都記得；今日、搜尋、工具進來的沒有
  async from() { const T = open(), o = []; o.push(await T.go('#/stock/2330')); await T.go('#/watch'); o.push(await T.go('#/stock/2330'), await T.step('#/stock/2317/chip', 1), await T.go('#/stock/2317/mn'), await T.go('#/stock/2330'), T.run('App.wStep'), await T.move(-1), await T.go('#/tools/dt'), await T.move(-1), await T.move(-3), await T.move(2)); return o; },
  // 讀取失敗後重新載入仍在；換檔失敗不影響之後從別處進來的
  async fail() { const T = open(); T.run('console.error = () => {}'); await T.go('#/watch'); await T.go('#/stock/2330'); T.c.FAIL = 1; await T.step('#/stock/2317/k', 1); T.c.FAIL = 0; await T.run('route()'); return [T.run('!!App.wOn'), await T.go('#/stock/2330')]; },
  // 個股頁那一列：順序、頭尾停用、名稱、換頁用 replace、焦點
  nav() { const T = open(), src = cut(SRC.stk, '  const S = App.latest.stocks, { n: wn', '  const ptab = '), o = [];
    const draw = (code, step, dead) => { let h = '', f, foc = ''; T.view.insertAdjacentHTML = (p, s) => { h = p + s; }; const el = k => ({ focus: x => { foc = `${k}${x.preventScroll}`; } }); T.els['#view .w-nav'] = { addEventListener: (t, g) => { f = g; } }; T.els['#view .w-nav :enabled'] = el('first'); [-1, 1].forEach(d => { T.els[`#view .w-nav [data-go="${d}"]:enabled`] = d === dead ? null : el(d); });
      T.c.__x = [code, 'chip']; T.run(`App.wStep = ${step ? `'${step}'` : null}; { const [code, tab0] = __x; ${src} }`); return { t: h.replace(/<.*?>/g, ' ').trim(), l: [...h.matchAll(/aria-label="(.*?)"/g)].map(m => m[1]).join(), x: [...h.matchAll(/data-go="(-?1)" disabled/g)].map(m => m[1]).join(), foc, click: d => { f({ target: { closest: () => d ? { dataset: { go: d } } : null } }); return T.run('location.hash + App.wStep'); } }; };
    const p = r => o.push([r.t, r.l, r.x, r.foc].join(' / ')); const W = T.run("document.title = '自選｜x'; App.page = 'watch'; App.wOn = listNow()"); const a = draw('2330'); p(a); o.push(a.click('-1'), a.click(''), a.click('1')); const b = draw('0050', '1'); p(b); o.push(b.click('-1')); p(draw('00878', '1', 1)); p(draw('9999')); p(draw('1101')); T.run('App.wOn = null'); p(draw('2330')); T.run("App.watch = new Set(['2330', '9999']); App.wOn = listNow()"); p(draw('2330')); o.push(T.rep); return o; },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
_R = lambda o: " ".join("".join(p + i for i in o) for p in "hbf")
_M, _D = _R("05671234"), _R("01234567")
_N = " ".join("".join(p + i for i in "01234567") for p in "hb")
WANT = {
    "mob": [f"{_M}|{_D}|{_N}|11"] * 2 + [f"{_D}|{_D}|{_N}|8"] * 2,
    "wire": [11, "edit8", 11, 8, 11, 8],
    "today": [["#/watch/ev 12/22 新出現：鴻海；處置／注意 1 檔、重大訊息 1 檔 →", "#/watch/nx 01/04 元大台灣50 除息 →"], ["#/watch/ev 12/22 新出現：鴻海；處置／注意 1 檔、重大訊息 1 檔 →"], ["#/watch/nx 01/04 台積電 除息 →"]],
    "jump": ["#/watch", 0, 1, "to ev", "#/watch", 0, 1, "to nx", "#/watch", 0, 0, 0, 0],
    "from": [False, True, True, True, False, None, "#/stock/2317/mntrue", False, "#/stock/2317/mntrue", "#/stock/2330false", "#/stock/2317/chiptrue"],
    "fail": [True, False],
    "nav": ["afterbegin  ‹ 上一檔  自選 1／4  下一檔 › / 自選,下一檔：鴻海 / -1 / ", "#/today/ovnull", "#/today/ovnull", "#/stock/2317/chip1", "afterbegin  ‹ 上一檔  自選 3／4  下一檔 › / 自選,上一檔：鴻海,下一檔：國泰永續高股息 /  / 1true",
            "#/stock/2317/chip-1", "afterbegin  ‹ 上一檔  自選 4／4  下一檔 › / 自選,上一檔：元大台灣50 / 1 / firsttrue"] + [" /  /  / "] * 4 + [2],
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


def check_css(css=CSS):
    """手機只顯示 .w-m、桌機只顯示 .w-c（沿用第 108 輪，沒有另外寫）；那一列在手機左右分開、一列高。"""
    return (css.count(".w-m{display:none}@media (max-width:720px){.w-m{display:table-cell}.w-c{display:none}") == 1 and css.count(".w-m{") == 2
            and css.count(".w-nav{display:flex;") == 1 and "@media (max-width:720px){.w-nav{justify-content:space-between}}" in css)


def test_files():
    sha = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    for f, s in (("app.js", APP), ("stock.js", STK), ("app.css", CSS)):
        assert f'{f}?v={sha(s)}"' in HTML, f
    assert check_css() and STK.index("  starShow();  ") < STK.index("class=\"w-nav\"") < STK.index("  if (App.ptStuck)")   # 在捲動位置計算之前放進去
    assert README.count("python3 tests/test_iter117.py ") == 1 and README.count("- 第 117 輪手機看持股：") == 1


def test_contrast():
    assert not check_css(CSS.replace(".w-c{display:none}", "")) and not check_css(CSS.replace("{.w-nav{justify", "{.x{justify"))
    if run(only=[]) is None:
        return
    rows = [
        ("搬錯欄", "mob", "app", "tr.cells[7], m", "tr.cells[6], m"), ("手機出現兩次", "mob", "app", " td.classList.add('w-c');", ""), ("重複執行多出欄", "mob", "app", "  sec.querySelectorAll('.h-tbl .w-m').forEach(td => td.remove());\n", ""),
        ("編輯時也搬", "mob", "app", "off || sec.classList.contains('editing')", "off"), ("還原後手機少三欄", "mob", "app", "  sec.querySelectorAll('.h-tbl .w-c').forEach(td => td.classList.remove('w-c'));\n", ""), ("沒填持股也搬", "mob", "app", "if (t.tFoot.rows[0]) for", "for"),
        ("畫好時沒排", "wire", "app", "  holdMob(sec);\n}", "}"), ("重算前沒還原", "wire", "app", "holdMob(sec, true); ", ""), ("重算後沒排回", "wire", "app", "holdEdit(sec, c); holdMob(sec);", "holdEdit(sec, c);"), ("按完成沒排", "wire", "app", "  $('#watchEdit').addEventListener('click', () => holdMob(sec));\n", ""), ("按填入沒還原", "wire", "app", "= '完成'; holdMob(sec);", "= '完成';"),
        ("除權息指到事件卡", "today", "app", "go(xt, 'nx')", "go(xt, 'ev')"), ("沒有除權息也列", "today", "app", "n && [n[0], s.n, nxKind(n[1])]", "[n?.[0] || '', s.n, nxKind(n?.[1])]"),
        ("沒捲到卡片", "jump", "app", "if (to) requestAnimationFrame", "if (0) requestAnimationFrame"), ("捲錯卡片", "jump", "app", "to === 'nx' ?", "to !== 'nx' ?"), ("每次都捲", "jump", "app", "if (to) requestAnimationFrame", "requestAnimationFrame"),
        ("從哪裡來都有", "from", "app", "if (App.page === 'watch') return", "return"), ("換檔後不見", "from", "app", "(App.wStep || App.stockCode === arg)", "App.stockCode === arg"), ("換分頁後不見", "from", "app", "(App.wStep || App.stockCode === arg)", "App.wStep"), ("搜尋別檔也有", "from", "app", "App.wOn && (App.wStep || App.stockCode === arg)", "App.wOn"),
        ("返回後不見", "from", "app", "k ? scrollAt['w' + k] : ", "k ? null : "), ("沒記住", "fail", "app", "  scrollAt['w' + nk] = w;", " "), ("換檔記號沒清掉", "fail", "app", " App.wStep = null;", ""),
        ("照加入順序", "nav", "app", ".filter(c => S[c]).concat(", ".filter(c => S[c] || App.latest.etfs.rows[c]).concat("), ("含沒有行情的", "nav", "app", "!S[c] && App.latest.etfs?.rows[c]", "!S[c]"), ("只有 1 檔也列", "nav", "stk", "wi > -1 && wl[1]", "wi > -1"), ("不在自選也列", "nav", "stk", "wi > -1 && wl[1]", "wl[1]"), ("不是從自選來也列", "nav", "stk", "= App.wOn || { c: [] }", "= App.wOn || listNow()"),
        ("每換一檔多一筆紀錄", "nav", "stk", "location.replace(`#/stock/${c}/${tab0}`)", "(location.hash = `#/stock/${c}/${tab0}`)"), ("沒保留分頁", "nav", "stk", "${c}/${tab0}", "${c}"), ("焦點不見", "nav", "stk", "    if (App.wStep) (", "    if (0) ("), ("頭尾沒停用", "nav", "stk", "' disabled'", "''"),
    ]
    src = {"app": APP, "stk": STK}
    miss = [n for n, k, f, a, b in rows if run(**{f: _mut(src[f], a, b)}, only=[k]).get(k) == WANT[k]]
    assert not miss, miss
    print(f"  反證 {len(rows) + 2} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
