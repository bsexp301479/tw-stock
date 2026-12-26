"""第 174 輪測試（不連網、不連資料庫）：持股表藏起沒填的列（R1031～R1033）、今日頁自選漲跌檔數與最大漲跌幅（R1034）、有持股時的「試算」（R1035）、手機 ★ 與「試算」（R1036）、移除後加回原位（R1037）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter174.py"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter42 as T42  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, TOOLS, CSS, HTML, README, DOCS = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/tools.js", "site/app.css", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node = T56._grab, T56._node

# 每張表是一串列：'x' 沒填、'h' 有填、'!' 沒填而且有錯誤標示
DOM = r"""
const mk = c => { const s = new Set(); return { s, classList: { toggle: (k, on) => { on ? s.add(k) : s.delete(k); }, contains: k => s.has(k) } }; };
const table = (t, k) => { const w = mk(), box = { nextElementSibling: null, insertAdjacentHTML(p, h) { this.nextElementSibling = { h, matches: q => q === '.h-more', remove: () => { this.nextElementSibling = null; } }; } }; w.nextElementSibling = box;
  const rows = [...t].map((x, i) => ({ ...mk(), x, dataset: { [k]: k + i }, querySelector(q) { return q === '.h-fill' ? this.x !== 'h' || null : this.x === '!' || null; } }));
  return { w, box, rows, tBodies: [{ rows }], closest: () => w }; };
const sec = (...a) => { const T = a.map((t, i) => table(t, i ? 'etf' : 'code')); return { T, querySelectorAll: () => T }; };
const see = s => s.T.map(t => [t.w.s.has('h-0') ? '藏' : '', t.rows.map(r => r.s.has('h-0') ? '-' : r.x).join(''), (t.box.nextElementSibling?.h || '').replace(/<button.*?data-hfill="(.*?)".*?>(.*?)<.button>/, '$2:$1').replace(/<.*?>/g, '')].join('|'));
"""


def check_hide(app=APP):
    o = _node(DOM + _grab(app, "holdHide") + """
const f = (...a) => { const s = sec(...a); holdHide(s); return see(s); }, s = sec('xhx'), o = [f('xhxx', 'hx'), f('xx', 'x'), f('xx', 'h'), f('hh'), f('x!h')];
holdHide(s); holdHide(s); const n = see(s); s.T[0].rows[0].x = 'h'; holdHide(s); o.push(n, see(s)); s.T[0].rows.forEach(r => { r.x = 'x'; }); holdHide(s); o.push(see(s));
console.log(JSON.stringify(o));""")
    return o is None or o == [["|-h--|另有 3 檔沒填持股　填入:code0", "|h-|另有 1 檔沒填持股　填入:etf1"], ["|xx|", "|x|"], ["藏|--|這 2 檔都沒填持股　填入:code0", "|h|"], ["|hh|"], ["|-!h|另有 1 檔沒填持股　填入:code0"],
                              ["|-h-|另有 2 檔沒填持股　填入:code0"], ["|hh-|另有 1 檔沒填持股　填入:code2"], ["|xxx|"]]


def check_hide_wire(app=APP, css=CSS):
    """編輯中全部列出；holdMob 的每個呼叫（畫好、存檔後、按完成）都跟著更新；重算儲存格時不動。"""
    return ("  if (!off) holdHide(sec);\n  if (off || sec.classList.contains('editing')) return;" in _grab(app, "holdMob") and ".watch:not(.editing) .h-0,.watch.editing .h-more{display:none}" in css)


def check_list(app=APP):
    o = _node("""const App = { page: 'watch', latest: { stocks: { A: 1, B: 1, C: 1 }, etfs: { rows: { E: 1, F: 1 } } }, watch: new Set(['E', 'A', 'B', 'X', 'C', 'F']) }, document = { title: '自選｜x' }, location = { hash: '' };
let HID = []; const $ = () => ({ querySelectorAll: () => HID.map(c => ({ dataset: 'EF'.includes(c) ? { etf: c } : { code: c } })) });\n""" + _grab(app, "listNow") + """
const f = (h, c) => { HID = h; location.hash = '#/stock/' + c; const r = listNow(); return r.n + r.c.join(''); }; console.log(JSON.stringify([f([], 'A'), f(['B', 'E'], 'A'), f(['B', 'E'], 'B')]));""")
    return o is None or o == ["自選ABCEF", "持股ACF", "自選ABCEF"]


def check_today(app=APP):
    st = {"c": 10, "ch": 0.1, "p": 1.0, "n1": 0.3, "i": "x"}
    nt = {"c": 10, "ch": None, "p": None, "nt": "2026-11-09", "i": "x"}
    S = {"1": {**st, "n": "甲<", "p": 1.5}, "2": {**st, "n": "乙", "p": -2.0}, "3": {**st, "n": "丙", "p": 0.0}, "4": {**nt, "n": "丁"}, "5": {**st, "n": "戊", "p": 1.5}, "6": {**st, "n": "己", "p": 0.4}, "7": {**st, "n": "庚", "p": 9.0, "rel": "2026-11-17"},
         "8": {**nt, "n": "停", "p": 0.0}, "9": {**st, "n": "辛", "p": 0.2}}
    R = {"E1": {"n": "除息檔", "c": 20, "ch": 0, "p": 0, "dvd": T42.DATE}, "E2": {"n": "沒成交", "c": None, "ch": 0.0, "p": None}, "E3": {"n": "跌檔", "c": 20, "ch": -1, "p": -4.5}, "E4": {"n": "平檔", "c": 20, "ch": 0, "p": 0}}
    lat = {"date": T42.DATE, "flow_date": T42.DATE, "alerts": {}, "etfs": {"rows": R}, "stocks": S}
    o = T42._run(T42.ROWS + "\n" + _grab(app, "nxKind") + "\n" + _grab(app, "twParts") + "\nApp.now = () => new Date('2026-11-21T09:00:00+08:00');\n" + _grab(app, "irUp") + """
const f = (...W) => { App.watch = new Set(W); const h = (watchToday(App.latest, rows).match(/<div class="w-mv">(.*?)<\\/div>/) || [])[1]; return h == null ? null : h.replace(/<a href="#.stock.(.*?)">/g, '$1:').replace(/<.*?>/g, ''); };
console.log(JSON.stringify([f('1', '2', '3', '5', '6'), f('1', '2', '3', '4', '5', '6', 'E1', 'E2', '8'), f('1', '5', '6', '9', '3', 'E4'), f('2', 'E3', '3', '4', 'E4', '8'), f('3', 'E4', '4', '8', 'E1', 'E2'), f('4', '8', 'E1', 'E2', 'X', 'Y', 'Z'), f('1', '2', '3', '5', '6', '7', 'GONE')]));""", app, T42.TOOLS, latest=lat)
    return o is None or o == [None, "漲 3　跌 1　平 1　漲幅最大 1:甲&lt; +1.50%　跌幅最大 2:乙 -2.00%　4 檔無成交或除息，不列入", "漲 4　跌 0　平 2　漲幅最大 1:甲&lt; +1.50%", "漲 0　跌 2　平 2　跌幅最大 E3:跌檔 -4.50%　2 檔無成交或除息，不列入",
                              "漲 0　跌 0　平 2　4 檔無成交或除息，不列入", None, "漲 4　跌 1　平 1　漲幅最大 7:庚 +9.00%（相對 11/17 收盤）　跌幅最大 2:乙 -2.00%"]


def check_calc(app=APP, tools=TOOLS):
    o = _node("""let H = { 2330: [1, 1], '0050': [1, 1], 6870: [1, 1] }; const g = {}, App = { watch: new Set(), latest: { stocks: { 2330: 1, 2317: 1 }, etfs: { rows: { '0050': 1 } } } }, location = {}, holdHead = () => '', holdLoad = () => H, $ = s => s === '#view .tl-go' ? g : null;\n"""
              + _grab(app, "starShow") + """\nconst f = c => { location.hash = '#/stock/' + c + '/chip'; starShow(); return g.href; }, o = ['2330', '0050', '2317', '6870'].map(f); H = {}; console.log(JSON.stringify([...o, f('2330')]));""")
    return ((o is None or o == ["#/tools/ac?c=2330", "#/tools/ac?c=0050", "#/tools/dt?c=2317", "#/tools/dt?c=6870", "#/tools/dt?c=2330"])
            and "tlIn('cur', TL.hold ? '目前價格（元，可改成想出售的價格）' : '目前價格（元）', st.cur, '選填')" in tools)


def check_back(app=APP, stk=STK):
    i = stk.index("    const W = [...App.watch], was = App.starWas;")
    seg = stk[i:stk.index("    saveWatch(); starShow();", i)]
    o = _node(_grab(app, "starBack") + "\nconst b = (n, w, c) => starBack([...n], [...w], c).join(''), App = { nav: 1, watch: new Set('ABCD') }, code = 'B', tog = () => {" + seg + """ return [...App.watch].join(''); };
const o = [b('ACD', 'ABCD', 'B'), b('BCD', 'ABCD', 'A'), b('ABC', 'ABCD', 'D'), b('CDX', 'ABCD', 'B'), b('XDCA', 'ABCD', 'B'), b('XDC', 'ABCD', 'B'), b('XY', 'ABCD', 'B'), b('', 'B', 'B')];
o.push(tog(), tog(), tog()); App.watch = new Set('DAX'); o.push(tog()); tog(); App.nav = 2; o.push(tog()); console.log(JSON.stringify(o));""")
    return o is None or o == ["ABCD", "ABCD", "ABCD", "BCDX", "XDCAB", "XDBC", "XYB", "B", "ACD", "ABCD", "ACD", "DABX", "DAXB"]


def check_css(css=CSS):
    m = [x for x in css.splitlines() if ".s-head .star{" in x or ".s-head .tl-go{" in x or ".s-head .s-nm{" in x]
    star, go, nm = (re.search(re.escape(k) + r"\{(.*?)\}", "\n".join(m)) for k in (".s-head .star", ".s-head .tl-go", ".s-head .s-nm"))
    n = lambda r, k: int(re.search(rf"(?:^|;){k}:(\d+)", r[1])[1]) if r and re.search(rf"(?:^|;){k}:(\d+)", r[1]) else -1
    return n(star, "height") >= 36 and n(go, "height") >= 36 and n(go, "top") - n(star, "top") - n(star, "height") >= 10 and n(nm, "min-height") >= n(go, "top")


def check_files(html=HTML, readme=README, docs=DOCS):
    new = "\n".join(x for x in (APP + STK + CSS + readme + docs).splitlines() if "第 174 輪" in x)
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "stock.js", "tools.js", "app.css")) and "- 第 174 輪" in readme and "- 第 174 輪" in docs
            and "python3 tests/test_iter174.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_hide, check_hide_wire, check_list, check_today, check_calc, check_back, check_css, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.css?v=", "app.css?v=0")) and not check_files(docs="")
    P = [("★ 太矮", CSS, "right:0;height:36px;padding:0 10px", "right:0;height:30px;padding:0 10px", check_css), ("太近", CSS, ".tl-go{position:absolute;top:46px", ".tl-go{position:absolute;top:42px", check_css),
         ("蓋到下一列", CSS, ".s-head .s-nm{min-height:46px}", ".s-head .s-nm{min-height:33px}", check_css), ("編輯中也藏", CSS, ".watch:not(.editing) .h-0", ".watch .h-0", lambda s: check_hide_wire(css=s)),
         ("沒有接線", APP, "  if (!off) holdHide(sec);\n", "", check_hide_wire), ("沒帶持股也寫", TOOLS, "TL.hold ? '目前價格（元，", "1 ? '目前價格（元，", lambda s: check_calc(tools=s))]
    if _node("console.log(1)") is not None:
        P += [("都沒填也藏", APP, "const E = any ?", "const E = 1 ?", check_hide), ("有錯的列也藏", APP, " && !r.querySelector('[aria-invalid=\"true\"]')", "", check_hide), ("空表留著表頭", APP, "w.classList.toggle('h-0', all);", "", check_hide),
              ("檔數重複", APP, "    if (m.nextElementSibling?.matches('.h-more')) m.nextElementSibling.remove();\n", "", check_hide),
              ("藏的列也列入", APP, "const A = hd ?", "const A = 0 ?", check_list), ("沒填的進不了清單", APP, "z[0] && !z.includes(location.hash.split('/')[2])", "z[0]", check_list),
              ("5 檔也寫", APP, "const P = W.length > 5 ?", "const P = W.length > 4 ?", check_today), ("停牌當 0%", APP, "s.p != null && !s.nt &&", "s.p != null &&", check_today), ("沒有漲跌當 0%", APP, "s.c != null && s.p != null && !s.nt", "!s.nt", check_today),
              ("除息當 0%", APP, " && (L.stocks[c] || (s.p || s.dvd !== L.date) && !(L.etfs.dates?.[s.m] < L.date))", "", check_today), ("全部上漲也寫跌幅", APP, "return k * s.p > 0 ?", "return 1 ?", check_today), ("同幅取後面的", APP, "k * (x[1].p - a[1].p) > 0 ? x : a", "k * (x[1].p - a[1].p) >= 0 ? x : a", check_today),
              ("名稱沒有跳脫", APP, '${t}最大 <a href="#/stock/${c}">${esc(s.n)}', '${t}最大 <a href="#/stock/${c}">${s.n}', check_today), ("沒寫和哪天比", APP, "（相對 ${md(s.rel)} 收盤）</span>` : ''}</span>`", "</span>` : ''}</span>`", check_today),
              ("停牌也到平均成本", APP, "holdLoad()[c] && (L.stocks[c] || L.etfs?.rows[c])", "holdLoad()[c]", check_calc), ("沒持股也到平均成本", APP, "holdLoad()[c] && (L.stocks[c] || L.etfs?.rows[c])", "(L.stocks[c] || L.etfs?.rows[c])", check_calc),
              ("放回舊名單的位置編號", APP, "const k = a ? now.indexOf(a) + 1 : b ? now.indexOf(b) : now.length;", "const k = i;", check_back), ("蓋掉別的分頁", APP, "return [...now.slice(0, k), c, ...now.slice(k)];", "return was;", check_back),
              ("離開後也放回", STK, "was?.W.includes(code) && was.nav === App.nav", "was", lambda s: check_back(stk=s)), ("沒有放回", STK, "App.watch = new Set(starBack(W, was.W, code));", "App.watch.add(code);", lambda s: check_back(stk=s))]
    for name, src, a, b, f in P:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:                                                      # 改壞後 node 執行失敗也算
            ok = False
        assert not ok, name
    print(f"  反證 {len(P) + 3} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter174 OK")
