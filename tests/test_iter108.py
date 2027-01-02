"""第 108 輪（不連網、不連資料庫）：手機自選資金表的法人欄（R515）、右緣淡出（R516）、選股條件的篩選（R517）。
取出 app.js 的函式在 node 執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter108.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter47 as T47  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, CSS, HTML, README = (SRC(p) for p in ("site/app.js", "site/app.css", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
between = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]


# ─── R515 法人欄 ───────────────────────────────────────────────────
def _cells(h):
    """[(class, 文字)…]：表頭與第一列。"""
    t = h[h.index('<div class="tbl-wrap">'):]
    cut = lambda tag, x: [(" ".join(c for c in (m[0] or "").split() if c in ("w-m", "w-c")), re.sub("<[^>]+>", "", m[1])) for m in re.findall(rf'<{tag}(?: class="([^"]*)")?>(.*?)</{tag}>', x, re.S)]
    return cut("th", between(t, "<thead>", "</thead>")), cut("td", between(t, "<tbody>", "</tr>"))


def check_col(app=APP):
    v = {"n": "甲", "i": "半導體", "c": 10, "p": 1, "ch": 0.1, "tv": 9, "fs": 1, "ts": -2, "s": 3}
    v.update({k + d: x for d, y in (("1", 1), ("5", 5)) for k, x in zip("ftdn", (11 * y, 12 * y, 13 * y, 14 * y))})
    try:
        o = T47._watch(f"""const s = {json.dumps(v, ensure_ascii=False)};
console.log(JSON.stringify([stockTable([['1', s]], '1', true), stockTable([['1', s]], '5', true), stockTable([['1', s]], '1'), stockTable([['1', s]], '5')]));""", app)
    except Exception:  # noqa: BLE001 反證讓程式丟例外
        return False
    if o is None:
        return True
    ok = []
    for h, d, rm in ((o[0], "1", True), (o[1], "5", True), (o[2], "1", False), (o[3], "5", False)):
        th, td = _cells(h)
        phone, desk = ([[x[1] for x in r if x[0] != hide] for r in (th, td)] for hide in ("w-c", "w-m"))
        D = [f"{x}{d}日" for x in ("外資", "投信", "自營", "法人")]
        ok.append(len(th) == len(td) and desk[0] == ["股票", "收盤", "漲跌", "成交額", *D, "外資連", "投信連", "法人連"] and desk[1][4:8] == [f"+{n * int(d):.1f}億" if n * int(d) < 100 else f"+{n * int(d)}億" for n in (11, 12, 13, 14)])
        if rm:                                                                              # 自選頁：手機的法人欄在漲跌後面，數字和原位置相同
            ok.append(phone[0] == ["股票", "收盤", "漲跌", D[3], "成交額", *D[:3], "外資連", "投信連", "法人連"] and phone[1][3] == desk[1][7] and sorted(phone[1]) == sorted(desk[1]) and '<td class="num up w-m">' in h)          # QA108-5
        else:                                                                               # 排行頁不變
            ok.append("w-m" not in h and "w-c" not in h)
    return all(ok)


def test_col():
    assert check_col()


# ─── R516 右緣淡出 ─────────────────────────────────────────────────
def check_more(app=APP):
    o = _node(_grab(app, "moreRight") + """
const W = [[633, 309, 0], [633, 309, 324], [633, 309, 323.5], [633, 309, 100], [309, 309, 0]].map(([scrollWidth, clientWidth, scrollLeft]) => ({ scrollWidth, clientWidth, scrollLeft, classList: { toggle(c, v) { this.r = [c, v]; } } }));
const document = { querySelectorAll: s => s === '#view .tbl-wrap:not(.panel-list)' ? W : [] }; moreRight(); console.log(JSON.stringify(W.map(w => w.classList.r)));""")
    return o is None or o == [["more", x] for x in (True, False, False, True, False)]


def check_css(css=CSS, app=APP):
    m = re.search(r"^\.w-m\{display:none\}@media \(max-width:720px\)\{(.*)\}", css, re.M)      # 桌機：.w-m 不顯示；第 292 輪起淡出也適用
    return (bool(m) and m[1].startswith(".w-m{display:table-cell}.w-c{display:none}}.tbl-wrap.more{-webkit-mask-image:linear-gradient(to right,#000 calc(100% - 24px),transparent);mask-image:")
            and css.count("w-m{") == 2 and css.count(".tbl-wrap.more") == 1 and ".scr-c[hidden],.scr-grp[hidden]{display:none}@media (max-width:720px){.scr-f input{font-size:16px}}" in css
            and "new MutationObserver(moreRight).observe($('#view'), { childList: true, subtree: true, attributeFilter: ['class'] }); addEventListener('resize', moreRight); document.addEventListener('scroll', moreRight, { passive: true, capture: true });" in app)


def test_more():
    assert check_more() and check_css()


# ─── R517 條件篩選 ─────────────────────────────────────────────────
Q = ["漲停", "ＫＤ", "rsi", "融 資", "信用", "上櫃", "MA60", "{v}", "zzz", "", "臺", "外資 買超", "融資 zzz"]


def check_filter(app=APP):
    norm = between(app, "App.norm = ", ", nm = s")
    body = between(app, "    const filt = () => {", "    $('#scrQ').addEventListener")
    js = "const App = {}; " + norm + ";\n" + "\n".join(_grab(app, n) for n in ("isNum", "scrGe", "scrPos", "DVS_TITLE", "DV_TITLE", "epsTurn", "SCREEN_CONDS", "SCREEN_GROUPS", "scrFind")) + f"""
const Q = {json.dumps(Q)}, by = Q.map(q => SCREEN_CONDS.filter(c => scrFind(c, q)).map(c => c.id));
function run(fq, fOn, on) {{
  const G = SCREEN_GROUPS.map(g => {{ const L = SCREEN_CONDS.filter(c => c.g === g).map(c => {{ const row = {{ hidden: false }}; return {{ dataset: {{ c: c.id }}, checked: on.includes(c.id), row, closest: () => row }}; }});
    return {{ g, L, hidden: false, querySelector: () => L.find(e => !e.row.hidden) || null }}; }});
  const key = '', no = {{}}, btn = {{ classList: {{ toggle: (c, v) => {{ btn[c] = v; }} }}, setAttribute: (k, v) => {{ btn[k] = String(v); }} }};
  const $ = s => s === '#scrNo' ? no : btn, det = {{ querySelectorAll: s => s === '.scr-grp' ? G : G.flatMap(g => g.L) }};
  {body}
  return [G.filter(g => !g.hidden).map(g => g.g), G.flatMap(g => g.L).filter(e => !e.row.hidden).map(e => e.dataset.c), no.textContent, btn.on, btn['aria-pressed']];
}}
console.log(JSON.stringify([by, SCREEN_CONDS.length, run('', false, ['s']), run('', true, ['s', 'xd']), run('法人', true, ['s', 'xd']), run('RSI', false, []), run('zzz', false, ['s']), run(' ', true, []), run('x', true, [])]));"""
    o = _node(js)
    if o is None:
        return True
    if o == "ERR":
        return False
    by, n, every, on, both, rsi, none, zero, zq = o
    b = dict(zip(Q, by))
    return (b["漲停"] == ["lm"] and b["ＫＤ"] == ["kx"] and b["rsi"] == ["rl", "ru"] and b["融 資"] == ["m5d", "m5u", "sr", "mu"] and b["信用"] == ["m5d", "m5u", "sr", "mu", "lp", "l5"]
            and b["上櫃"] == ["mk"] and b["MA60"] == ["ma"] and b["{v}"] == b["zzz"] == b["臺"] == b["融資 zzz"] == [] and len(b["外資 買超"]) == 1 and len(b[""]) == n
            and len(every[0]) == 8 and len(every[1]) == n and every[2:] == ["", False, "false"] and on == [["法人", "排除"], ["s", "xd"], "", True, "true"]
            and both[:2] == [["法人"], ["s"]] and rsi[:2] == [["技術"], ["rl", "ru"]] and none[:3] == [[], [], "沒有符合篩選的條件"] and zero[2] == "還沒有勾選條件" and zq[2] == "沒有符合篩選的條件")


def check_wire(app=APP):
    """篩選只影響顯示：輸入與按鈕只呼叫 filt，不存檔、不重畫；重畫（勾選後）保留篩選字；列在條件面板內、第一組之前。"""
    r = _grab(app, "renderScreen")
    i = [r.find(x) for x in (
        "let [fq, fOn] = App.scrF?.[2] === k0 ? App.scrF : ['', false];", "const draw = () => {",
        '</summary>\n        <div class="scr-f"><input id="scrQ" class="sel" type="search" placeholder="篩選條件名稱" aria-label="篩選條件名稱" value="${esc(fq)}">',
        '<div class="muted small" id="scrNo" role="status"></div>', "${SCREEN_GROUPS.map(",
        "    filt();\n    $('#scrQ').addEventListener('input', e => { fq = e.target.value; filt(); });\n    $('#scrOn').addEventListener('click', () => { fOn = !fOn; filt(); });")]
    return (i[0] > -1 and i == sorted(i) and -1 not in i
            and "fq" not in _grab(app, "scrQuery") and "JSON.stringify(st))" in r and r.count("fq") == 10 and r.count("fOn") == 11)


def test_filter():
    assert check_filter() and check_wire()


def check_files(html=HTML, readme=README):
    return (all(f'{f}?v={SHA(s)}"' in html for f, s in (("app.js", APP), ("app.css", CSS))) and html.count("?v=") == 6
            and readme.count("python3 tests/test_iter108.py ") == 1 and readme.count("- 第 108 輪手機自選與選股：") == 1)


def test_files():
    assert check_files()


def test_contrast():
    rows = [
        ("法人欄沒有漲跌色", check_col, APP, "amt(s['n' + k], ' w-m')", "amt(s['n' + k], ' w-m').replace(' up', '')"), ("手機沒有法人欄", check_col, APP, "${rm ? amt(s['n' + k], ' w-m') : ''}", ""), ("放錯數字", check_col, APP, "amt(s['n' + k], ' w-m')", "amt(s['f' + k], ' w-m')"), ("固定用 1 日", check_col, APP, "amt(s['n' + k], ' w-m')", "amt(s.n1, ' w-m')"),
        ("原位置沒有標記", check_col, APP, "rm ? ' w-c' : ''", "''"), ("排行頁也多一欄", check_col, APP, "${rm ? `<th class=\"w-m\">法人${lbl}</th>` : ''}", "<th class=\"w-m\">法人${lbl}</th>"), ("表頭沒有標記", check_col, APP, "<th${rm ? ' class=\"w-c\"' : ''}>法人", "<th>法人"),
        ("捲到底仍淡出", check_more, APP, " - w.scrollLeft > 1", " > 1"), ("沒有小數容差", check_more, APP, "w.scrollLeft > 1", "w.scrollLeft > 0"), ("只套自選頁", check_more, APP, "#view .tbl-wrap:not(.panel-list)').forEach(w => w.classList", ".watch .tbl-wrap').forEach(w => w.classList"),
        ("桌機也顯示", check_css, CSS, ".w-m{display:none}@media", ".w-m{display:table-cell}@media"), ("手機有兩個法人欄", check_css, CSS, ".w-c{display:none}", ""), ("藏不掉條件", check_css, CSS, ".scr-c[hidden],", ""),
        ("只比對名稱", check_filter, APP, "[c.g, c.kw || '', c.label", "[c.label"), ("沒比對選項", check_filter, APP, "c.opts.map(o => o[1] || '')", "[]"), ("輸入沒統一寫法", check_filter, APP, "s.includes(App.norm(w))", "s.includes(w)"), ("不拆開多個詞", check_filter, APP, "q.trim().split(/\\s+/)", "[q]"), ("沒勾選的說明不對", check_filter, APP, "fOn && !fq.trim() ?", "false ?"), ("{v} 也比對到", check_filter, APP, "c.label.replace('{v}', '')", "c.label"),
        ("只看已勾選無效", check_filter, APP, "(fOn && !el.checked) || ", ""), ("空的分組還在", check_filter, APP, "g.hidden = !g.querySelector('.scr-c:not([hidden])');", ""), ("沒有找不到的說明", check_filter, APP, ": '沒有符合篩選的條件' : ''", ": '' : ''"), ("按鈕狀態不對", check_filter, APP, "setAttribute('aria-pressed', fOn)", "setAttribute('aria-pressed', !fOn)"),
        ("重畫後篩選字不見", check_wire, APP, 'value="${esc(fq)}"', ""), ("重畫後沒套用", check_wire, APP, "    filt();\n    $('#scrQ')", "    $('#scrQ')"), ("篩選時重畫", check_wire, APP, "fq = e.target.value; filt();", "fq = e.target.value; draw();"),
    ]
    assert not check_css(app=APP.replace("passive: true, capture: true", "passive: true")) and not check_files(readme="")
    assert not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(HTML.replace("app.css?v=", "app.css?v=0"))
    if _node("console.log(1)") is None:
        return
    miss = [name for name, f, s, a, b in rows if f(_mut(s, a, b))]
    assert not miss, miss
    print(f"  反證 {len(rows) + 4} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
