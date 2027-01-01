"""第 158 輪測試（不連網、不連資料庫）：重編去年營收的累計年增、減資後的每股數字、股利高於 EPS、Plotly 用到才下載、選股欄位名稱、選股說明收合（R931～R943）。
實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter158.py"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter126 as T126  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md", "twstock/export.py"))
_grab, _node, STOCKS = T56._grab, T56._node, ROOT / "site/data/stocks"
J = lambda x: json.dumps(x, ensure_ascii=False)
FMT = "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "isNum", "noteHTML")) + "\n"


# ── R931～R933：累計年增 ──
def rev_ns(src):
    ns = {}
    exec("REV_OFF = " + re.search(r"^REV_OFF = (\d+)", src, re.M)[1] + "\n" + src[src.index("def rev_prev("):src.index("def _alert_status(")], ns)
    return ns


def check_rev(src=EXP):
    ns = rev_ns(src)
    p, r = ns["rev_prev"], ns["_revenue_rows"]
    same = [(110, 100, 10.0), (110, 100, 14.99), (50, -100, 150.0), (-50, -100, 50.0), (-50, 100, -150.0), (110, 100, None), (110, 0, 5.0), (110, None, 5.0), (900, 100, 800.0)]
    back = [(120, 100, 50.0, 80), (30, 100, -40.0, 50), (85, -126, -36.0, 132.8125), (200, 150, 100.0, 100)]
    none = [(120, 100, 100.01), (330, -120, 219.8), (120, 100, 9e6), (-50, 100, -10.0), (0, 100, 5.0), (1, -5, -99.0), (1, -5, -99.99)]
    if [p(*x) for x in same] != [x[1] for x in same] or [round(p(*x[:3]), 6) for x in back] != [x[3] for x in back] or any(p(*x) is not None for x in none):
        return False
    y = lambda a, g: [[2025, m, 100, None, None] for m in (1, 2, 3)] + [[2026, m, v, None, z] for m, v, z in zip((1, 2, 3), a, g)]
    cum = lambda *x: [k[5] for k in r(y(*x))[3:]]
    return (cum((110, 120, 130), (10.0, 20.0, 30.0)) == [10.0, 15.0, 20.0] and cum((110, 120, 130), (10.0, 50.0, 30.0)) == [10.0, 27.78, 28.57]
            and cum((110, 250, 130), (10.0, 300.0, 30.0)) == [10.0, None, None])


def page_cum(rows, stk=STK):
    """{代號: rows} → {代號: 今年 vs 去年表格的累計列與說明}。"""
    return T126._node(FMT + _grab(stk, "renderRevenueYoY") + r"""
const window = {}, box = { '#revBox': {} }, $ = k => box[k], D = JSON.parse(require('fs').readFileSync(0, 'utf8')), O = {}, amt = v => v == null ? '--' : fmt(v, 2), pc = v => `<td>${v == null ? '--' : v}</td>`;
for (const k in D) { renderRevenueYoY(D[k], amt, pc); const h = box['#revBox'].innerHTML, r = h.match(/<tr><td><b>.*?<\/tr>/)[0].match(/<td[^>]*>.*?<\/td>/g).map(x => x.replace(/<[^>]*>/g, '')); O[k] = [r[2], r[4], h.includes('這些月份用官方年增反推'), h.includes('無法從官方年增反推，所以寫「--」')]; }
process.stdout.write(JSON.stringify(O));""", rows)


def check_page(stk=STK):
    y = lambda g: [[2025, m, 100, None, None, None, 0] for m in (1, 2)] + [[2026, 1, 110, None, 10.0, None, 0], [2026, 2, 120, None, g, None, 0]]
    D = {"n": y(20.0), "b": y(50.0), "x": y(300.0), "p": [[2024, 12, 100, None, None, None, 0], [2025, 12, 100, None, 50.0, None, 0], *y(20.0)[:1], *y(20.0)[2:3]]}
    o = page_cum(D, stk)
    return o is None or (o["n"] == ["200.00", str((230 / 200 - 1) * 100), False, False] and o["b"][0] == "180.00反推" and abs(float(o["b"][1]) - 27.7778) < 1e-3 and o["b"][2:] == [True, False]
                         and o["x"] == ["--", "--", False, True] and o["p"][2:] == [False, False])


def check_data():
    """每一檔：匯出值 = 依規則重算、頁面的累計列 = 匯出值；沒有重編月份的公司 = 直接用兩年營收算。"""
    p, R, n = rev_ns(EXP)["rev_prev"], {f.stem: r for f in sorted(STOCKS.glob("*.json")) if (r := json.loads(f.read_text(encoding="utf-8")).get("revenue"))}, 0
    if R.get("2883", [[0] * 6])[-1][:2] == [2026, 11] and R["2883"][-1][5] == 69.86:
        print("  （site/data 是第 158 輪以前匯出的，略過）")
        return True
    page = page_cum(R)
    for c, rows in R.items():
        by, (Y, M) = {(r[0], r[1]): r for r in rows}, rows[-1][:2]
        P = [(by.get((Y, m)), by.get((Y - 1, m))) for m in range(1, M + 1)]
        if len(rows[-1]) <= 7 and any(a is None or b is None for a, b in P):
            continue
        P = [] if len(rows[-1]) > 7 else P
        q, s = [p(a[2], b[2], a[4]) for a, b in P], sum(a[2] for a, _ in P)
        n += q != [b[2] for _, b in P]
        want = None if None in q or sum(q) <= 0 else (s / sum(q) - 1) * 100
        got = rows[-1][5]
        if len(rows[-1]) > 7:                                               # 第 168 輪：有官方累計的月份用官方值
            want = (rows[-1][7] / rows[-1][8] - 1) * 100 if rows[-1][8] > 0 else None
        if (want is None) != (got is None) or want is not None and abs(want - got) > 0.0051:
            print("  ", c, want, got)
            return False
        if page and (page[c][1] == "--") != (want is None) or page and want is not None and abs(float(page[c][1]) - want) > 1e-6:
            print("  ", c, page[c], want)
            return False
    print(f"  核對 {len(R):,} 檔，累計有重編月份 {n} 檔")
    return True


# ── R934～R936：減資 ──
def check_cut(stk=STK):
    Q = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603]
    T = lambda *bv: {"q": Q, "bv": [10, 10, *bv]}
    e = lambda d, t="減", p=50, r=100: {"d": d, "t": t, "p": p, "r": r}
    jump = lambda i: T(*[10 if k < i else 20 for k in range(6)])
    C = [("季底後恢復交易", {}, jump(5), [e("2026-11-16")], "2026/11/16 減資，股數減少：2026 Q2 以前各季的 EPS 與每股淨值沒有換算；2026 Q3 的每股淨值已用減少後的股數，EPS 可能還是減少前的股數，不能直接和現在比較"), ("季中", {}, jump(5), [e("2026-08-24")], "2026/08/24 減資，股數減少：2026 Q2 以前各季的 EPS 與"), ("還沒反映", {}, T(*[10] * 6), [e("2026-11-16")], ""),
         ("去年同季已反映", {}, jump(1), [e("2025-11-24")], ""), ("去年第 4 季才反映", {}, jump(2), [e("2025-12-08")], "2025/12/08 減資，股數減少：2025 Q3 以前各季的 EPS 與"), ("反推的調", {}, jump(4), [e("2026-06-30", "調")], "2026/06/30 股本變動，股數減少：2026 Q1 以前各季的 EPS 與"),
         ("調降", {}, jump(4), [e("2026-06-30", "調", 100, 50)], ""), ("除息", {}, jump(4), [e("2026-06-30", "息", 50, 49)], ""), ("已有說明", {"adj": [[202603, 0.5]]}, jump(5), [e("2026-09-07")], ""),
         ("較早的換算", {"adj": [[202403, 2.2]]}, jump(5), [e("2026-09-07")], "2026/09/07 減資，股數減少：2026 Q2 以前各季的 EPS 與"), ("沒有事件", {}, jump(5), None, ""),
         ("EPS 已換算", {"adj": [[202503, 0.6]]}, jump(2), [e("2025-12-22")], "2025/12/22 減資，股數減少：2025 Q3 以前各季的")]
    o = _node(_grab(stk, "EV_LABEL") + "\n" + _grab(stk, "qName") + "\n" + _grab(stk, "renderCut") + f"\nconst C = {J([[f, t, ev] for _, f, t, ev, _ in C])}, B = {{ q: 202603, bvp: 10, bv: 20 }};\n" + r"""
let got, note; const bar = { get nextElementSibling() { return note; }, insertAdjacentHTML: (w, h) => { got = w + h; } }, document = { querySelectorAll: () => [{}, bar] };
const run = (F, B, T, ev, n) => { got = ''; note = n ? { classList: { contains: () => true }, append: s => { got = '接' + s; } } : null; renderCut(F, B, T, ev); return got; };
console.log(JSON.stringify([C.map(([F, T, ev]) => run(F, B, T, ev, !!F.adj)), run({}, undefined, undefined, C[0][2]), run({}, { ...B, q: 202504 }, C[4][1], [{ ...C[0][2][0], d: '2026-01-20' }])]));""")
    if o is None:
        return True
    tail = "每股淨值沒有換算，不能直接和現在比較"
    want = ["" if not w else "接；" + w + tail if f else f'afterend<div class="small val-note">{w}{"" if w.endswith("比較") else tail}</div>' for _, f, _, _, w in C]   # 第 170 輪 U169-A3：上一季淨值已反映時多一句
    return o == [want, "", f'afterend<div class="small val-note">2026/01/20 減資，股數減少：2025 Q3 以前各季的 EPS 與每股淨值沒有換算；2025 Q4 的每股淨值已用減少後的股數，EPS 可能還是減少前的股數，不能直接和現在比較</div>'] and stk.index("renderAdj(F, data.bs, pn);") < stk.index("renderCut(F, data.bs, data.bt, data.ev);") < stk.index("renderGap(F, data.revenue);")


# ── R937～R939：股利高於 EPS ──
def check_over(stk=STK):
    q = lambda *e: [[202403, 9], *[[202501 + i, x] for i, x in enumerate(e)], [202601, 1], [202602, 1], [202603, 1]]
    F = lambda e4=2.0, e=(0.5, 0.5, 1.0, 1.0), **k: {"q": q(*e), "e4": e4, **k}
    d = lambda c, day="2026-07-13", t="息", **k: {"d": day, "t": t, "c": c, **k}
    s = lambda a, b: f'<div class="small val-note">現金股利合計高於近 4 季 EPS {a} 元，也高於 2025 全年 EPS {b} 元；多出的部分可能來自更早的盈餘或公積</div>'
    C = [([d(3.5)], [], F(), s("2.00", "3.00")), ([d(2.5)], [], F(), ""), ([d(3.5)], [], F(4.0), ""), ([d(3.0)], [], F(), ""), ([d(1.0)], [], F(-0.12, (0, 0, 0.2, 0.12)), s("-0.12", "0.32")), ([d(2.0), d(1.5, "2026-10-01")], [], F(), s("2.00", "3.00")),
         ([d(3.5)], [], F(e=(0.5, 0.5, None, 1.0)), ""), ([d(3.5)], [], F(None), ""), ([d(3.5)], [], F(adj=[[202504, 2]]), ""), ([d(3.5)], [], F(adj=[[202501, None]]), ""), ([d(3.5)], [], F(adj=[[202503, 2]]), s("2.00", "3.00")), ([d(3.5)], [{"d": "2026-08-01", "t": "減"}], F(), ""), ([d(3.5)], [{"d": "2026-08-01", "t": "權", "k": "c"}], F(), s("2.00", "3.00")),
         ([d(3.5, "2025-07-13")], [], F(), ""), ([d(3.5), d(None, "2026-08-01", "權息")], [], F(), ""), ([d(3.5, o=35)], [], F(), ""), ([d(3.5)], [], None, ""), (None, None, F(), "")]
    o = _node(FMT + "const App = { latest: { date: '2026-12-24' } };\n" + _grab(stk, "dvYear") + "\n" + _grab(stk, "dvOver") + f"\nconsole.log(JSON.stringify({J([c[:3] for c in C])}.map(c => dvOver(...c))));")
    return o is None or (o == [c[3] for c in C] and "if (dvh && !E && data.dv) dvh.closest('section').querySelector('.val-note')?.insertAdjacentHTML('afterend', dvOver(" in stk)


# ── R940：Plotly ──
def check_lazy(app=APP, html=HTML):
    o = _node("""const App = { nav: 1 }; let n = 0; const S = { dataset: { src: 'u' }, addEventListener: () => { n++; } }, L = { dataset: {}, addEventListener: () => {} }, box = { isConnected: true }, $ = s => s === '#lib' ? S : s === '#lc' ? L : s === '#none' ? null : box;
""" + _grab(app, "libGo") + "\n" + _grab(app, "libWait") + """
libWait('lib', '#none', () => {}); const a = S.src; libWait('lib', '#c', () => {}); const b = S.src; S.src = 'keep'; libWait('lib', '#c', () => {}); libWait('lc', '#c', () => {});
console.log(JSON.stringify([a ?? null, b, S.src, n, 'src' in L])); process.exit(0);""")
    return ((o is None or o == [None, "u", "keep", 4, False]) and html.count('<script data-src="https://cdn.jsdelivr.net/npm/plotly.js-basic-dist-min@2.35.2/plotly-basic.min.js" id="libPlotly" ') == 1
            and html.count('<script src="https://') == 0)   # 第 180 輪：線圖程式庫也改成要畫圖時才下載


def check_store(app=APP, stk=STK):                                             # QA158-3、4：瀏覽器存的值壞掉時用預設值
    g = next(x for x in app.splitlines() if x.startswith("  group: [")).strip()
    o = _node("let v; const localStore = () => v;\n" + _grab(stk, "kMode") + "\nconsole.log(JSON.stringify([undefined, 'x', '週', 'chain'].map(x => { v = x; return [kMode(), ({ " + g + "\n }).group]; })));")
    return "localStore('kmode', '日')" not in stk and (o is None or o == [["日", "industry"], ["日", "industry"], ["週", "industry"], ["日", "chain"]])


# ── R941～R943：選股頁 ──
def check_aria(app=APP):
    cond = _grab(app, "SCREEN_CONDS")
    C = [(m[1], m[2]) for m in re.finditer(r"label: '([^']*\{v\}[^']*)'.*?opts: ('num'|'grp'|\[\[|\[)", cond, re.S)]
    o = _node(_grab(app, "scrAria") + f"\nconsole.log(JSON.stringify({J([[a, b] for a, b in C])}.map(([label, k]) => scrAria({{ label, opts: k[0] === '[' ? (k === '[[' ? [[1]] : [1]) : k.slice(1, -1) }}))));")
    if o is None:
        return True
    if o == "ERR" or len(o) != 57 or cond.count("{v}") != 57:
        return False
    D = dict(zip((c[0] for c in C), o))
    ok = all(not re.search(r"[≥≤<>{}]", x) and ("以上" in x) == ("≥" in l) and ("以下" in x) == ("≤" in l) and ("超過幾" in x) == ("> {v}" in l) for l, x in D.items())
    W = {"成交額 ≥ {v} 億": "成交額 幾億以上", "負債比 ≤ {v}%": "負債比 幾%以下", "0 < 本益比 ≤ {v}": "大於 0 的本益比 幾以下", "KD 黃金交叉（K < {v}）": "KD 黃金交叉（K 低於幾）",
         "融資 5 日增加 ≥ {v}%（5 日前 ≥ 1,000 張）": "融資 5 日增加 幾%以上（5 日前 1,000 張以上）", "近 {v} 天內除息": "近 幾 天內除息", "均線 {v}": "均線 哪一種"}
    return ok and all(D.get(k) == v for k, v in W.items()) and "只看 哪個族群" in o and len(re.findall(r'data-v="(?:\$\{c\.id\}|gp)" aria-label="\$\{scrAria\(c\)\}"', app)) == 3


def check_note(app=APP):
    m = re.search(r'<div class="muted small" style="margin-top:6px">(篩選結果只是.*?)\$\{noteHTML\(SCR_NOTE, `(.*?)`\)\}</div></section>`;', app)
    return bool(m) and "不是投資建議。" in m[1] and "預設排除。" in m[1] and len(m[1]) < 100 and all(x in m[2] for x in ("量比 =", "法人金額為", "營收條件以", "ROE = ", "融資融券為張", "${DV_NOTE}")) \
        and "'rc' in st ? '<div class=\"flow-note\">累計年增：用官方公布的累計營收計算；沒有收錄官方累計的股票由各月營收加總，公司重編過去年營收的月份" in app


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + STK + EXP + readme).splitlines() if "第 158 輪" in x) + "".join(_grab(STK, n) for n in ("renderCut", "dvOver")) + _grab(APP, "scrAria") + _grab(APP, "SCR_NOTE")
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK))) and readme.count("python3 tests/test_iter158.py ") == 1
            and sum(x.startswith("- 第 158 輪") for x in readme.splitlines()) == 1 and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_rev, check_page, check_data, check_cut, check_over, check_lazy, check_store, check_aria, check_note, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_lazy(html=HTML.replace("data-src=", "src="))
    L = [("門檻改掉", check_rev, EXP, "REV_OFF = 5", "REV_OFF = 1"), ("超過 100% 也反推", check_rev, EXP, "-99 < yoy <= 100", "-99 < yoy"), ("接近 −100% 也反推", check_rev, EXP, "-99 < yoy <= 100", "-100 < yoy <= 100"),
         ("當月 ≤ 0 也反推", check_rev, EXP, "if rev > 0 and -99", "if -99"), ("去年負數不用絕對值", check_rev, EXP, "/ abs(prev) * 100", "/ prev * 100"), ("用原本的去年", check_rev, EXP, "base.get((y, k))", "by_month.get((y - 1, k))"),
         ("說明一律不寫反推", check_note, APP, "'rc' in st ?", "'xx' in st ?"), ("說明沒收合", check_note, APP, "${noteHTML(SCR_NOTE, `", "")]
    if _node("console.log(1)") is not None:
        L += [("頁面超過 100% 也反推", check_page, STK, " && cur(m)[4] <= 100 ?", " ?"), ("頁面沒有反推", check_page, STK, "!off(m) ? prev(m)[2]", "true ? prev(m)[2]"), ("沒標反推", check_page, STK, '<span class="sub2">反推</span>', ""),
              ("只有去年月份也寫累計", check_page, STK, "(!re ? ''", "(0 ? ''"),
              ("去年已反映也寫", check_cut, STK, ">= Math.sqrt(e.r / e.p) ? pre(k) : k;", ">= Math.sqrt(e.r / e.p) ? k : k;"), ("沒看季底", check_cut, STK, "&& at <= B.q; });", "; });"), ("重複說明", check_cut, STK, "a[1] != null && a[0] > B.q - 100)", "0)"),
              ("調降也寫", check_cut, STK, "e.t === '調' && e.r > e.p", "e.t === '調'"), ("分成兩段", check_cut, STK, "if (F.adj && n?.", "if (0 && n?."), ("第 1 季的上一季", check_cut, STK, "k % 100 === 1 ? k - 97 : k - 1;", "k - 1;"),
              ("只比近 4 季", check_over, STK, "Math.max(e, F.e4)", "F.e4"), ("只比全年", check_over, STK, "Math.max(e, F.e4)", "e"), ("缺季也算", check_over, STK, "q.length === 4 &&", "q.length &&"), ("一樣也寫", check_over, STK, ">= 0.01 ?", ">= 0 ?"),
              ("換算過也寫", check_over, STK, "a[1] == null || a[0] > F.q.at(-1)[0] - 100", "a[1] == null"), ("更早換算過就不寫", check_over, STK, " || a[0] > F.q.at(-1)[0] - 100", " || 1"), ("股本變動也寫", check_over, STK, "e.t !== '息' && e.k !== 'c' && t - Date.parse(e.d) < 365 * 864e5)) return '';\n  const Y", "0)) return '';\n  const Y"),
              ("EPS 已換算仍寫沒有", check_cut, STK, "${had ? '' : ' EPS 與'}", " EPS 與"), ("寫到減資後那一季", check_cut, STK, "${qName(pre(at))} 以前", "${qName(at)} 以前"),
              ("壞的週期", check_store, STK, "localStore('kmode')) || '日'", "localStore('kmode')) || 'x'"), ("壞的族群", check_store, APP, "localStore('group')) || 'industry'", "localStore('group'))"),
              ("沒有下載", check_lazy, APP, "s.src = s.dataset.src; delete", "delete"), ("每次重設", check_lazy, APP, " delete s.dataset.src; }", " }"),
              ("以下念成以上", check_aria, APP, "m + v + u + '以下'", "m + v + u + '以上'"), ("少一個欄位", check_aria, APP, 'data-v="gp" aria-label="${scrAria(c)}"', 'data-v="gp"'), ("沒有單位", check_aria, APP, "百分點|[億元倍日年張]", "百分點")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(**{"stk" if src is STK else "src" if src is EXP else "app": src.replace(a, b)})
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 3} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter158 OK")
