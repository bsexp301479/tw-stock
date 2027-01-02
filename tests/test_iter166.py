"""第 166 輪測試（不連網、不連資料庫）：深色模式提示框（R970）、橫向手機泡泡圖高度（R971）、鍵盤焦點（R972）、主動 ETF 連結（R973）、報讀名稱與狀態（R974～R977）、文字對比（R978、R979）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter166.py"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CSS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/app.css", "site/index.html", "README.md"))
_grab, _node = T56._grab, T56._node
HL = "hoverlabel: { bgcolor: css('--card2'), bordercolor: css('--border2'), font: { color: css('--text') } },"
FOC = ":where(#view,.foot) :focus-visible{scroll-margin:calc(var(--top-h,56px) + 64px) 0 80px}:where(.pt-stick,.scr-panel>summary) :focus-visible{scroll-margin-top:0}"


def ratio(css, theme, fg, bg):
    """某個主題下兩個顏色變數的對比。"""
    b = css[css.index({"light": ":root{", "dark": ':root[data-theme="dark"]{'}[theme]):]
    def lum(v):
        h = re.search(v + r":#(\w+)", b).group(1)
        h = h if len(h) == 6 else "".join(c * 2 for c in h)
        f = [(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))]
        return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]
    x, y = sorted((lum(fg), lum(bg)))
    return (y + .05) / (x + .05)


def check_color(css=CSS, stk=STK, app=APP):
    fn = [_grab(stk, n) for n in ("renderRevenueYoY", "drawRevenue")]
    return (all(f.count(HL) == 1 for f in fn) and ".updatemenu-button:hover rect{fill:var(--card2)!important}" in css
            and "::placeholder{color:var(--text2);opacity:1}" in css and "night-old" not in css + app
            and all(ratio(css, t, *p) >= 4.5 for t in ("light", "dark") for p in (("--text", "--card2"), ("--text2", "--card"), ("--text2", "--bg"), ("--up", "--card"), ("--dn", "--card"))))


def check_css(css=CSS, app=APP):
    a, b = "#bubble{width:100%;height:clamp(480px,72vh,680px)}", "@media (max-width:720px){#bubble{height:680px}}"
    return (0 <= css.find(a) < css.find(b) and css.count(":focus-visible{scroll-margin") == 2 and FOC in css
            and "@media (max-width:720px){.act-l{line-height:28px}.act-l a{padding:6px 0}}" in css and app.count(' act-l"') == 4 and _grab(app, "renderActive").count(' act-l"') == 2)


def check_aria(app=APP):
    """名稱與狀態：在假的畫面上跑 ariaMore、ariaList。"""
    o = _node("""
const el = (t, d = {}) => ({ textContent: t, dataset: d, attr: {}, hidden: false, setAttribute(k, v) { this.attr[k] = v; }, removeAttribute(k) { delete this.attr[k]; } });
const row = n => ({ querySelector: () => ({ textContent: n }) }), a = el('✕'), b = el('≡'); a.parentNode = b.parentNode = row('台<泥');
const M = { 'th.sort': [el('漲跌 ▼'), el('5 日 ▲'), el('20 日')], '[data-unwatch]': [a], '[data-drag]': [b], '.scr-tags [data-x]': [el('收盤 ≥ 10 元 ✕')] };
let res = { textContent: '符合 188 檔' }, sets = 0; const say = { get textContent() { return this.t || ''; }, set textContent(v) { this.t = v; sets++; } };
const q = el(''), l = el(''), L = [0, 1, 2].map(i => ({ ...el('x'), classList: { contains: () => i === l.on } })); l.querySelectorAll = () => L; l.querySelector = () => null; const App = {};
const $ = s => ({ '#view': { querySelectorAll: s => M[s] }, '#say': say, '#scrRes h2': res, '#q': q, '#qList': l })[s];
""" + _grab(app, "ariaMore") + "\n" + _grab(app, "ariaList") + """
const R = []; ariaMore(); ariaMore(); R.push(M['th.sort'].map(t => t.attr['aria-sort'] ?? null), a.attr['aria-label'], b.attr['aria-label'], M['.scr-tags [data-x]'][0].attr['aria-label'], say.t, sets); res = null; ariaMore(); R.push(say.t);
const st = () => { ariaList(); R.push([q.attr['aria-expanded'], q.attr['aria-activedescendant'] ?? null, l.attr.role ?? null, L.map(x => x.attr['aria-selected']).join()]); };
st(); l.on = 1; st(); R.push([L[1].id, L[1].attr.role]); l.hidden = true; st();
console.log(JSON.stringify(R));""")
    return o is None or o == [["descending", "ascending", None], "從自選移除 台<泥", "調整順序 台<泥", "移除條件 收盤 ≥ 10 元", "符合 188 檔", 1, "",
                              ["true", None, "listbox", "false,false,false"], ["true", "qo1", "listbox", "false,true,false"], ["qo1", "option"], ["false", None, None, "false,true,false"]]


def check_sort(app=APP):
    """沒有箭頭的表（選股、成分股）由 screenTable 標目前排序的那一欄與方向。"""
    o = _node("const SCR_COLS = { r5: ['5日', x => x.r5, v => v] }, revMonth = () => null, finQ = () => null;\n" + _grab(app, "screenTable")
              + "\nconsole.log(JSON.stringify([{ sort: 'r5', dir: -1 }, { sort: 'tv', dir: 1 }, {}].map(o => (screenTable([], ['r5'], o).match(/<th[^>]*aria-sort[^>]*>[^<]*/g) || []).join())));")
    return (o is None or o == ['<th class="sort" data-k="r5" aria-sort="descending">5日 ▼', '<th class="sort" data-k="tv" aria-sort="ascending">成交額 ▲', ""]) \
        and "{ sort: o, dir, cap: " in app and "{ sort: k, dir: d, cap: " in app


def check_files(html=HTML, app=APP, readme=README):
    new = "\n".join(x for x in (APP + STK + CSS + readme).splitlines() if "第 166 輪" in x)
    return ('role="combobox" aria-expanded="false" aria-controls="qList" aria-autocomplete="list"' in html and '<div id="say" role="status"' in html
            and "new MutationObserver(ariaMore).observe($('#view'), { childList: true, subtree: true }); new MutationObserver(ariaList).observe($('#qList'), { childList: true, attributeFilter: ['hidden'] });" in app
            and all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "stock.js", "app.css"))
            and "- 第 166 輪" in readme and "python3 tests/test_iter166.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_color, check_css, check_aria, check_sort, check_files):
        assert f(), f.__name__


def test_contrast():
    L = [("月營收對照圖沒有指定提示框", check_color, "stk", STK, HL + "   //", "//"), ("近 36 個月圖沒有指定提示框", check_color, "stk", STK, "dragmode: false,\n    " + HL + "\n", "dragmode: false,\n"),
         ("回放鈕滑過變白", check_color, "css", CSS, ".updatemenu-button:hover rect{fill:var(--card2)!important}", ""), ("提示字沒有指定", check_color, "css", CSS, "::placeholder{color:var(--text2)", "::placeholder{color:var(--text3)"),
         ("前一夜盤又淡化", check_color, "css", CSS, ".updatemenu-button:hover", ".night-old{opacity:.7}.updatemenu-button:hover"),
         ("泡泡圖沒有下限", check_css, "css", CSS, "clamp(480px,72vh,680px)", "min(72vh,680px)"), ("焦點沒有留距離", check_css, "css", CSS, ":where(#view,.foot) :focus-visible{scroll-margin:calc(var(--top-h,56px) + 64px) 0 80px}", ""),
         ("連結沒有加高", check_css, "css", CSS, ".act-l a{padding:6px 0}", ""), ("12 個代號沒有加", check_css, "app", APP, '<div class="small act-l">看', '<div class="small">看'),
         ("選股沒有給方向", check_sort, "app", APP, "{ sort: o, dir, cap: ", "{ sort: o, cap: "),
         ("沒有掛上", check_files, "app", APP, "new MutationObserver(ariaMore)", "new MutationObserver(rowTabs)"), ("搜尋框沒有角色", check_files, "html", HTML, ' role="combobox"', ""), ("沒有念檔數的地方", check_files, "html", HTML, '<div id="say" role="status"', '<div id="say"'),
         ("README 沒寫", check_files, "readme", README, "- 第 166 輪", "- ")]
    if _node("console.log(1)") is not None:
        L += [("排序方向相反", check_aria, "app", APP, "d[0] === '▼' ? 'descending'", "d[0] === '▲' ? 'descending'"), ("移除鈕沒有股名", check_aria, "app", APP, "'從自選移除 ' + nm(b)", "'從自選移除'"), ("排序鈕沒有股名", check_aria, "app", APP, "'調整順序 ' + nm(b)", "'調整順序'"),
              ("條件沒有文字", check_aria, "app", APP, "'移除條件 ' + b.textContent.replace(' ✕', '')", "'移除條件'"), ("每次都重寫檔數", check_aria, "app", APP, "if ($('#say') && $('#say').textContent !== t) ", ""),
              ("沒有指出選到哪一筆", check_aria, "app", APP, "q.setAttribute('aria-activedescendant', 'qo' + i)", "0"), ("收起後還是展開", check_aria, "app", APP, "l.hidden ? [] : ", ""), ("screenTable 沒標", check_sort, "app", APP, "k === o.sort ? ` aria-sort", "0 ? ` aria-sort")]
    for name, f, k, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(**{k: src.replace(a, b)}), name
    print(f"  反證 {len(L)} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter166 OK")
