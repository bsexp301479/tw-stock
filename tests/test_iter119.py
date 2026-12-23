"""第 119 輪（不連網、不連資料庫）：手機、平板看得到說明（R563～R567）。
在 node 執行實際的程式片段：個股頁首的處置／注意文字（逐檔比對 site/data）、觸控的說明方塊、確認列的 Esc。版面用原始碼檢查，實際寬度見 03-design.md。
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter119.py
"""
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, CSS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/app.css", "site/index.html", "README.md"))
_mut = T52._mut


def node(js, data=None):
    r = subprocess.run(["node", "-e", js], input=json.dumps(data), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


# ── R563：頁首的處置、注意文字 ──
def al_html(stk, alerts):
    """執行頁首那一行樣板，回傳每檔的 HTML。"""
    tpl = re.search(r"\n +(\$\{\(data\.alerts \|\| \[\]\)\.map\(a => `<div class=\"small al-txt\">.*)\n", stk)[1]
    fns = "\n".join(re.search(rf"^const {n} = .*$", APP, re.M)[0] for n in ("esc", "md"))
    return node(fns + "\nconst A = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nconsole.log(JSON.stringify(A.map(alerts => { const data = { alerts }; return `" + tpl + "`; })));", alerts)


FAKE = [None, [], [dict(t="disposal", a="2026-12-15", s="2026-12-16", e="2026-12-22", m="約每2分鐘撮合一次、預收款券", r="原因<b>"), dict(t="notice", a="2026-12-22", s=None, e=None, m=None, r="當日週轉率達5.51%")],
        [dict(t="disposal", a="2026-12-15", s="2026-12-16", e="2026-12-22", m=None, r=None)]]


def check_text(stk=STK):
    o = al_html(stk, FAKE)
    txt = [[html.unescape(x) for x in re.findall(r'<div class="small al-txt"><div>(.*?)</div><button class="pill more" type="button" aria-expanded="false" hidden>展開</button></div>', h)] for h in o]
    return (o[:2] == ["", ""] and "<b>" not in o[2]                        # 沒有處置、注意：頁首不多任何東西
            and txt[2] == ["處置 12/16～12/22（12/15 公告）：約每2分鐘撮合一次、預收款券。原因：原因<b>", "注意（12/22 公布）：當日週轉率達5.51%"]
            and txt[3] == ["處置 12/16～12/22（12/15 公告）：--。原因：--"])


def test_text_all():
    """site/data 裡每一檔有處置、注意的股票，官方原文都完整出現。"""
    assert check_text()
    A = [d["alerts"] for d in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "site/data/stocks").glob("*.json"))) if d.get("alerts")]
    for al, h in zip(A, al_html(STK, A)):
        t = html.unescape(h)
        assert h.count("al-txt") == len(al) and all((a["r"] or "--") in t and (a["m"] or "") in t for a in al), al
    print("   處置、注意", len(A), "檔")


WIRE = r"""
const mk = () => ({ h: {}, addEventListener(t, f) { this.h[t] = f; }, setAttribute(k, v) { this[k] = v; } });
let C = new Set(), ro; const t = { scrollHeight: 54, clientHeight: 36 }, b = Object.assign(mk(), { hidden: true, textContent: '展開' });
const d = { children: [t, b], classList: { contains: c => C.has(c), toggle: c => C.has(c) ? !C.delete(c) : !!C.add(c) } };
const document = { querySelectorAll: () => [d] }; class ResizeObserver { constructor(f) { ro = f; } observe() {} }
const o = [], see = () => o.push([b.hidden, b.textContent, b['aria-expanded'] ?? null]);
%s
see(); t.scrollHeight = 36; ro(); see(); t.scrollHeight = 54; ro(); see();
b.h.click(); t.clientHeight = 54; ro(); see(); b.h.click(); t.clientHeight = 36; ro(); see();
console.log(JSON.stringify(o));
"""


def check_fold(stk=STK, css=CSS):
    """超過兩行才有「展開」；寬度改變時重算；展開後可以收合。"""
    i = stk.index("  document.querySelectorAll('#view .al-txt')")
    return (node(WIRE % stk[i:stk.index("  // 第 117 輪 F114-8", i)]) == [[False, "展開", None], [True, "展開", None], [False, "展開", None], [False, "收合", True], [False, "展開", False]]
            and ".al-txt:not(.open)>div{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.al-txt>[hidden]{display:none}" in css)   # .pill 有 display，hidden 要另外寫


# ── R564、R565：觸控的說明；R567：Esc ──
TIP = r"""
const esc = s => s; let App = {}, tipEl = null, foc = null, ask = null; const ql = {}; const innerWidth = 375, innerHeight = 812;
const tipBox = () => ({ offsetWidth: 300, offsetHeight: 40, style: {}, remove() { tipEl = null; } });
const document = { body: { insertAdjacentHTML: (p, s) => { tipEl = Object.assign(tipBox(), { html: s }); } } };
const $ = s => s === '#tip' ? tipEl : s === '#qList' ? ql : s === '.star-ask' ? ask : { focus() { foc = s; } };
%s
const el = (title, up = '', top = 100, left = 200) => { const e = { title, getBoundingClientRect: () => ({ left, top, bottom: top + 20 }),
  closest: s => s.startsWith('[title]') ? (title ? e : null) : up && s.split(', ').includes(up) ? {} : null }; return e; };
let stop; const down = (p, box) => tipDown({ pointerType: p, target: { closest: () => box } }), tap = (e, p = 'touch') => { stop = 0; down(p); tipTap({ target: e, stopPropagation() { stop = 1; } }); return [tipEl && tipEl.html, stop]; };
const o = {}, a = el('說明A'), b = el('說明B', '', 710);
o.show = tap(a); o.pos = [tipEl.style.left, tipEl.style.top]; o.again = tap(a); o.third = tap(a); o.other = tap(b); o.low = tipEl.style.top;
o.list = ql.hidden; down('touch', 1); o.box = !!tipEl; tipEl?.onclick(); o.box2 = tipEl;   // 點方塊本身：按下時還在，點擊才收起
o.plain = tap(el('')); o.mouse = tap(a, 'mouse'); o.act = ['a', 'button', 'label', 'select', 'summary'].map(u => tap(el('x', u)));
tap(a); tipHide(); o.scroll = tipEl; o.after = tap(a);
const esckey = (key, inSearch, at = false, seen = true) => { let n = 0; foc = null; if (inSearch != null) ask = { offsetParent: seen ? {} : null, closest: () => inSearch, remove() { ask = null; } }; askEsc({ key, target: { closest: () => at }, preventDefault() { n++; }, stopPropagation() { n++; } }); return [!!ask, foc, n]; };
o.esc = [esckey('Enter', false), esckey('Escape', false), esckey('Escape', true, true), esckey('Escape'), esckey('Escape', false, true), esckey('Escape', true, false, false)];
console.log(JSON.stringify(o));
"""
SHOW = lambda t: [f'<div id="tip" role="status">說明{t}</div>', 1]
WANT = {"show": SHOW("A"), "pos": ["67px", "126px"], "again": [None, 1], "third": SHOW("A"), "other": SHOW("B"), "low": "664px", "list": True, "box": True, "box2": None, "plain": [None, 0], "mouse": [None, 0], "act": [[None, 0]] * 5,
        "scroll": None, "after": SHOW("A"), "esc": [[True, None, 0], [False, "#starBtn", 2], [False, "#q", 2], [False, None, 0], [True, None, 0], [True, None, 0]]}


def check_tip(app=APP):
    return node(TIP % app[app.index("function tipDown(e)"):app.index("// ─── 啟動 ─")]) == WANT


def check_wire(app=APP):
    return ("document.addEventListener('pointerdown', tipDown, true); $('#view').addEventListener('click', tipTap, true); document.addEventListener('keydown', askEsc, true);" in app
            and "document.addEventListener('scroll', tipHide, { passive: true, capture: true }); ['resize', 'hashchange'].forEach(t => addEventListener(t, tipHide));" in app)


# ── R566：平板三處改一欄 ──
def check_css(css=CSS):
    return "@media (min-width:721px) and (max-width:1020px){.g2:has(#gTable,.oi-tbl,#revBox){grid-template-columns:minmax(0,1fr)}}" in css and re.search(r"#tip\{position:fixed;.*white-space:pre-line", css) is not None


def test_logic():
    assert check_fold() and check_tip() and check_wire() and check_css()


def test_source():
    assert "最大跌幅滑過或點一下可看高點與低點日期" in CMP
    for n, s in (("app.js", APP), ("stock.js", STK), ("compare.js", CMP), ("app.css", CSS)):
        assert f'{n}?v={hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]}"' in HTML, n
    assert README.count("python3 tests/test_iter119.py ") == 1 and README.count("- 第 119 輪手機、平板看說明：") == 1


def test_contrast():
    miss = [n for n, f, src, a, b in (
        ("沒有 escape", check_text, STK, "<div>${esc(a.t === 'disposal'", "<div>${(a.t === 'disposal'"), ("少了措施", check_text, STK, "）：${a.m || '--'}。原因", "）。原因"), ("空值", check_text, STK, "。原因：${a.r || '--'}`", "。原因：${a.r}`"),
        ("一直有展開", check_fold, STK, "b.hidden = t.scrollHeight <= t.clientHeight + 1;", "b.hidden = false;"), ("寬度改變不重算", check_fold, STK, "new ResizeObserver(fit).observe(t);", "new ResizeObserver(() => 0).observe(t);"),
        ("展開後鈕不見", check_fold, STK, "if (!d.classList.contains('open')) b.hidden", "b.hidden"), ("aria", check_fold, STK, "b.setAttribute('aria-expanded', on);", ""),
        ("滑鼠也跳", check_tip, APP, "App.touch = e.pointerType !== 'mouse';", "App.touch = true;"), ("還是進個股頁", check_tip, APP, "e.stopPropagation(); $('#qList')", "$('#qList')"), ("搜尋清單沒收", check_tip, APP, "$('#qList').hidden = true;", ""), ("點方塊點到底下", check_tip, APP, "if (e.target.closest('#tip')) return;", ""),
        ("再點不收", check_tip, APP, "  if (t === App.tipOld) return;", "  if (0) return;"), ("擋到連結", check_tip, APP, "closest('a, button, label,", "closest('button, label,"), ("擋到條件標籤", check_tip, APP, "a, button, label, input", "a, button, input"),
        ("超出右邊", check_tip, APP, "Math.min(r.left, innerWidth - p.offsetWidth - 8)", "r.left"), ("蓋到底部選單", check_tip, APP, "innerHeight - 70 ?", "innerHeight ?"),
        ("Esc 焦點", check_tip, APP, "$(a.closest('.search') ? '#q' : '#starBtn').focus();", ""), ("Esc 清掉輸入", check_tip, APP, "e.preventDefault(); e.stopPropagation();\n  $(a.closest", "$(a.closest"),
        ("搜尋框的 Esc", check_tip, APP, " || !a.closest('.search') && e.target.closest('.search')", ""), ("看不到的確認列", check_tip, APP, "!a?.offsetParent", "!a"),
        ("捲動不收", check_wire, APP, "document.addEventListener('scroll', tipHide", "document.addEventListener('x', tipHide"),
    ) if f(_mut(src, a, b))]
    miss += [n for n, f in (("平板兩欄", lambda: check_css(_mut(CSS, "max-width:1020px", "max-width:900px"))), ("hidden 沒作用", lambda: check_fold(css=_mut(CSS, ".al-txt>[hidden]{display:none}", "")))) if f()]
    assert not miss, miss


if __name__ == "__main__":
    if not shutil.which("node"):
        print("沒有 node，略過"); sys.exit(0)
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
