"""第 79 輪（不連網、不連資料庫）：單季 EPS 柱數字（F79-1）、非一般業用字（F79-2）、重大訊息直達（F79-3）、兩處名詞連結（F79-4）。
畫面取出 stock.js、app.js、compare.js 的函式或片段在 node 執行；改前程式由現行原始碼把本輪的字串換回去重建，和改後逐項對照。
整檔雜湊只在檔案等於本輪版本時比對，之後輪次改 js、css 不會因此失敗；反證都由逐字或執行結果擋下，不靠版號與整檔雜湊。
實際資料只檢查規則，不寫死檔數。

  python3 tests/test_iter79.py
"""
import hashlib
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter53 as T53  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter65 as T65  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
STK, APP, CMP, CSS, HTML, README, ITER = (SRC(p) for p in ("site/stock.js", "site/app.js", "site/compare.js", "site/app.css", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, WORDS = T56._grab, T56._node, T52._mut, T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]
VER = {"app.css": ("edca4e43", "c6af4eda"), "app.js": ("33e4658c", "882bd4e9"), "stock.js": ("4c516b0f", "3ca867be"), "compare.js": ("2c5349d0", "2c6932ed")}   # 改前、本輪

# ─── 逐字（02-pm.md 二之一）：(改後, 改前)，每個改後字串在檔案內正好 1 次 ─────────────────
GO = "  const mnGo = sub === 'mn';   // 第 79 輪 F79-3：#/stock/代號/mn = 走勢分頁並捲到重大訊息卡（下面會把網址換回 /k，返回與重新整理不再捲）\n"
TAB = "  if (mnGo || STOCK_TABS.some(t => t[0] === sub)) localStore('stockTab', null, mnGo ? 'k' : sub); else if "
MGN, MGN_OLD = "mgNote ? '次一營業日' + mgNote + (/停止融/.test(mgNote) ? '　' + helpA('mstop') : '') : ''", "mgNote ? '次一營業日' + mgNote : ''"
SCR = "  if (mnGo) requestAnimationFrame(() => $('#view .card.mn')?.scrollIntoView());   // 第 79 輪 F79-3：route() 捲到頂端之後\n"
NUM, NUM_OLD = "<div class=\"fb-v num\">${fmt(e, e >= 100 || e <= -10 ? 1 : 2)}</div>", "<div class=\"fb-v num\">${fmt(e, 2)}</div>"
R_STK = [(GO, ""), (TAB, "  if (STOCK_TABS.some(t => t[0] === sub)) localStore('stockTab', null, sub); else if "), (MGN, MGN_OLD), (SCR, ""), (NUM, NUM_OLD),
         ("['不適用', '只計算一般業', '" + T52.T_NA + "'];", "['不適用', '金融、保險等業別不計算', '" + T52.T_NA + "'];")]
ROW, ROW_OLD = 'href="#/stock/${esc(c)}/mn" data-c="${esc(c)}">${inner}</a>`', 'href="#/stock/${esc(c)}" data-c="${esc(c)}">${inner}</a>`'
CLK = ("  const m = e.target.closest('.w-ev .nw');\n  if (m && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); location.hash = m.closest('a').hash + '/mn'; return; }"
       "   // 第 79 輪 F79-3：自選事件卡「重大訊息 N 則」→ 個股頁重大訊息卡\n")
CAP = '90 天內<a href="#/help/cchg" style="color:var(--blue)">股本變動</a>（已確認官方值調整過的除外，還沒換算的到 180 天）的股票'
R_APP = [(ROW, ROW_OLD), (CLK, ""), (CAP, "90 天內股本變動（已確認官方值調整過的除外，還沒換算的到 180 天）的股票")]   # 第 269 輪 QA268-2
R_CMP = [("${fq.join('、')} 不是一般業，不計算負債比。` : ''}", "${fq.join('、')} 是金融、保險等業別，不計算負債比。` : ''}")]
CSS1 = "@media (max-width:344px){.fin-bars{gap:2px}.fb{font-size:10px}}   /* 第 79 輪 F79-1：320 寬 8 根柱的數字與季別不截斷 */\n"
CSS2 = "#view .card.mn{scroll-margin-top:calc(var(--top-h,56px) + 60px)}.w-ev .nw{color:var(--blue)}   /* 第 79 輪 F79-3：讓出固定的分頁列 */\n"
CSS_A = (".fb{flex:1;min-width:0;text-align:center;font-size:11px;color:var(--text2)}\n", "#view .card,#scrRes{scroll-margin-top:calc(var(--top-h,56px) + 8px)}\n")   # 各自的前一行
CSS_KEEP = (".fin-bars{display:flex;gap:4px;margin-top:4px}\n", CSS1 + ".fb-a{position:relative}\n", ".fb-v{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n")
HELP_A = '<a class="muted small nw" href="#/help/mstop">名詞說明 →</a>'
README_T = "python3 tests/test_iter79.py                     # 第 79 輪測試（單季 EPS 柱數字、非一般業用字、重大訊息直達、兩處名詞連結）"
README_R = ("- 第 79 輪網站小項：單季 EPS 柱上數字在 100 以上或 −10 以下時只寫一位小數（滑過文字與上方格子仍是兩位，所以同一排可能同時有一位與兩位小數），畫面寬 344 px 以下時柱上字級 10 px。"
            "負債比不適用的小字改為「只計算一般業」，比較頁改為「不是一般業，不計算負債比」。網址 `#/stock/{代號}/mn` 開走勢分頁並停在重大訊息卡，網址隨即換成 `/k`，所以返回與重新整理不會再捲；"
            "自選頁事件卡的「重大訊息 N 則」與今日頁重大訊息清單都連到這裡，ETF 沒有這張卡，停在頁面上方。排行頁的「股本變動」、個股頁融資使用率的「停止融資、停止融券」連到名詞說明。"
            "只改網站，不改匯出、資料表、收集與 check。")
ITER_H = "- 第 79 輪（2026-12-14 自動模式照傾向選網站小項整理：EPS 柱數字、非一般業用字、重大訊息直達、兩處名詞連結，五角色）。"


def _old(src, rep):
    for new, old in rep:
        assert src.count(new) == 1, new
        src = src.replace(new, old)
    return src


# ─── 清單以外沒有改動（驗收 3、15～18、20）：改前整檔雜湊只在檔案等於本輪版本時比對 ──────────────
def check_src(stk=STK, app=APP, cmp=CMP):
    js = {"stock.js": (stk, STK, R_STK), "app.js": (app, APP, R_APP), "compare.js": (cmp, CMP, R_CMP)}
    ok = all(SHA(cur) != VER[f][1] or SHA(_old(s, rep)) == VER[f][0] for f, (s, cur, rep) in js.items() if _old(s, rep))
    everyjs = stk + app + cmp + "".join(SRC(f"site/{f}") for f in ("tools.js", "help.js"))
    return (ok and "業別不計算" not in everyjs and "等業別，不計算" not in everyjs                                      # 驗收 7
            and not any(w in "".join(n for _, _, rep in js.values() for n, _ in rep) for w in T61.NODE14)
            and GO + TAB in stk and "mnShowAll); }   // 第 53 輪 F53-5：走勢分頁最下方\n" + SCR in stk and "\n" + CLK + "  const tr = e.target.closest('tr[data-code]');\n" in app
            and "const STOCK_TABS = [['k', '走勢'], ['chip', '籌碼'], ['fund', '基本面']];" in stk)


def check_css(css=CSS):
    old = css.replace(CSS1, "").replace(CSS2, "")
    return (css.count(CSS_A[0] + CSS1) == 1 and css.count(CSS_A[1] + CSS2) == 1 and all(css.count(s) == 1 for s in CSS_KEEP)
            and not any(s in old for s in (".card.mn", ".w-ev .nw", "344px")) and (SHA(CSS) != VER["app.css"][1] or SHA(old) == VER["app.css"][0]))


# ─── F79-1、F79-2 季報卡（驗收 1～3、5）────────────────────────────────────────
VALS = [(99.99, "99.99"), (100, "100.0"), (138.06, "138.1"), (-9.99, "-9.99"), (-10, "-10.0"), (-39.34, "-39.3"), (0, "0.00"), (None, "--"), (68.8, "68.80"), (29.42, "29.42")]
FIN_JS = r"""
let box = {}; const $ = s => box[s] = box[s] || { innerHTML: '', insertAdjacentHTML(w, h) { this.innerHTML += h; } };
const draw = (f, F) => { box = {}; f(F); return box['#finBox'].innerHTML; }, labs = h => [...h.matchAll(/<div class="fb-v num">([^<]*)</g)].map(m => m[1]);
const same = (a, b) => { const l = labs(b); let i = 0; return a.replace(/(<div class="fb-v num">)[^<]*/g, (m, p) => p + l[i++]) === b; };   // 只差柱上數字
"""


def _fin_js(stk):
    was = _old(STK, R_STK)
    return (T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "isNum", "REV_BASE", "epsLow", "noteHTML")) + "\n" + "\n".join(_grab(stk, n) for n in ("qName", "qShort", "renderFin", "renderBs"))
            + "\nconst WAS = (() => { " + _grab(was, "renderFin") + "\nreturn renderFin; })();" + FIN_JS)


def check_fin(stk=STK):
    o = _node(_fin_js(stk) + f"const V = {json.dumps([v for v, _ in VALS])};" + r"""
const q = V.map((v, i) => [202401 + i, v, -5, 30, 10, 100, 1]), F = (t, e) => ({ t, q: e == null ? q : [[202503, 1, 1, 1, 1, 1, 1], [202603, e, -6767.8, 1, 1, 1, 1]], c: { e: -138.06, ey: 3 }, e4: -39.34, e4p: 123.45 });
const a = draw(renderFin, F('ci')), b = draw(WAS, F('ci')), c = draw(renderFin, F('ci', -39.34)), d = draw(WAS, F('ci', -39.34));
box = {}; renderBs({ q: 202603, roe: 1, bv: 1 }, F('fh', 1)); const n = box['#finBox > .metrics'].innerHTML;
console.log(JSON.stringify({ l: labs(a), was: labs(b), s: same(a, b) && same(c, d), c, n }));""")
    if o in (None, "ERR"):
        return o is None
    return (o["l"] == [x for _, x in VALS] and o["was"] == ["--" if v is None else f"{v:.2f}" for v, _ in VALS] and o["s"] and 'title="2026 Q3 單季 EPS -39.34，年增 -6,767.8%"' in o["c"]
            and all(f'font-size:16px">{x}</div>' in o["c"] for x in ("-39.34", "-138.06")) and "一年前 123.45" in o["c"]
            and f'<div class="card stat" title="{T52.T_NA}"><div class="l">負債比</div><div class="v num " style="font-size:16px">不適用</div><div class="s">只計算一般業</div></div>' in o["n"])


def check_cmp(cmp=CMP):
    """驗收 6：一檔、多檔、一般業。"""
    data = {**T65.FIX, "N1": T65.FIX["F1"]}
    o, p = T65._page(cmp), T65._page(cmp, data)
    if o is None:
        return True
    return ("ERR" not in (o, p) and "</details>F1 不是一般業，不計算負債比。E1 是 ETF" in o["mix"]["h"] and "</details>F1、N1 不是一般業，不計算負債比。E1 是 ETF" in p["mix"]["h"]
            and all("不是一般業" not in o[k]["h"] for k in ("r20", "rw", "etf", "none", "gap", "empty")) and all("等業別" not in x["h"] for r in (o, p) for x in r.values()))


# ─── F79-3 直達（驗收 8～16）───────────────────────────────────────────────
def _go_js(stk):
    """renderStock 決定分頁到換網址那一段、以及捲動那一行，取出來執行。"""
    a = stk.index("// 第 25 輪 D25-08：網址有分頁就用網址的")
    return stk[a:stk.index("  const fd = md(App.latest.flow_date);", a)], "".join(l + "\n" for l in stk.splitlines() if l.startswith("  if (mnGo)"))


def check_go(stk=STK):
    (new, scroll), (old, _) = _go_js(stk), _go_js(_old(STK, R_STK))
    o = _node("\n".join([_grab(APP, "pageTab"), _grab(stk, "STOCK_TABS")]) + r"""
let ls, url, raf, hit, card; const localStore = (k, f, v) => { if (v === undefined) return ls[k] ?? f; ls[k] = v; }, history = { state: 7, replaceState: (s, t, u) => { url.push([s, u]); } };
const requestAnimationFrame = f => { raf.push(f); }, $ = s => s === '#view .card.mn' && card ? { scrollIntoView: () => { hit++; } } : null;
const mk = (go) => (sub, prev, tab0, E, c = 1) => { ls = { stockTab: tab0 }; url = []; raf = []; hit = 0; card = c; const App = { stockCode: prev }, r = go(App, '2330', sub, E); const now = hit; raf.forEach(f => f()); return [r, ls.stockTab, url, App.stockCode, raf.length, now, hit]; };
const N = mk((App, code, sub, E) => { """ + new + scroll + r"""  return tab; }), W = mk((App, code, sub, E) => { """ + old + r"""  return tab; });
const out = { mn: N('mn', '2330', 'fund', false), other: N('mn', '1101', 'chip', false), etf: N('mn', '1101', 'chip', true, 0), same: true };
for (const s of ['k', 'chip', 'fund', '', undefined, 'zz']) for (const p of ['2330', '1101']) for (const t of ['k', 'chip', 'fund']) for (const E of [false, true]) out.same = out.same && JSON.stringify(N(s, p, t, E)) === JSON.stringify(W(s, p, t, E));
console.log(JSON.stringify(out));""")
    go = ["k", "k", [[7, "#/stock/2330/k"]], "2330", 1, 0]
    return o is None or (o != "ERR" and o["mn"] == o["other"] == go + [1] and o["etf"] == go + [0] and o["same"] and '<section class="sec card mn">' in _grab(stk, "mnCard"))


def check_click(app=APP):
    """點「重大訊息 N 則」；輔助鍵不攔截；列內其他位置與既有 4 種點擊和改前相同。"""
    js = r"""
const run = (f, hit, key) => { const ev = []; location = { hash: '#/watch' }; App = { watch: new Set(['1', '2']), watchUndo: hit === '#watchUndo' ? ['1'] : null }; DO = ev;
  const A = { hash: '#/stock/1216', closest: () => A }, EL = { '.w-ev .nw': { closest: s => s === 'a' ? A : null }, '[data-unwatch]': { dataset: { unwatch: '2' } }, '#watchUndo': {}, 'tr[data-code]': { dataset: { code: '2330' } }, '[data-group]': { dataset: { group: 'g' } } };
  f({ target: { closest: s => s === hit || s === 'a' && hit === '.al-row' ? EL[s] || A : null }, preventDefault: () => ev.push('pd'), stopImmediatePropagation: () => ev.push('stop'), [key]: true }); return [location.hash, ev, [...App.watch], App.watchUndo]; };
let location, App, DO; const saveWatch = () => DO.push('save'), renderWatch = () => DO.push('draw'), localStore = (...a) => DO.push(a), holdLoad = () => ({});
const N = (() => { %s
return onRowClick; })(), W = (() => { %s
return onRowClick; })();
const K = ['metaKey', 'ctrlKey', 'shiftKey'], H = ['.al-row', '[data-unwatch]', '#watchUndo', 'tr[data-code]', '[data-group]', null];
console.log(JSON.stringify({ go: run(N, '.w-ev .nw'), key: K.map(k => run(N, '.w-ev .nw', k)), same: H.every(h => ['', ...K].every(k => JSON.stringify(run(N, h, k)) === JSON.stringify(run(W, h, k)))), tr: run(N, 'tr[data-code]')[0] }));"""
    o = _node(js % (_grab(app, "onRowClick"), _grab(_old(APP, R_APP), "onRowClick")))
    keep = [["1", "2"], None]
    return o is None or o == {"go": ["#/stock/1216/mn", ["pd"]] + keep, "key": [["#/watch", []] + keep] * 3, "same": True, "tr": "#/stock/2330"}


def check_lists(app=APP, real=None):
    """今日頁清單：只有「有個股頁」的列連到 /mn，其餘和改前相同；自選事件卡每列最多一處 nw，都是「重大訊息 N 則」。"""
    run = lambda src, L: _node(T53._js(STK, src, f"let App = {{ watch: new Set() }}; console.log(JSON.stringify(newsBoard({json.dumps(L, ensure_ascii=False)})));"))
    for L in (T53.L0, *([real] if real else [])):
        n, w = run(app, L), run(_old(APP, R_APP), L)
        if n is None:
            return True
        if n == "ERR" or re.sub(r'(<a class="al-row mn-r" href="#/stock/\w+)/mn"', r'\1"', n) != w:
            return False
        want = [("a", f"#/stock/{r[0]}/mn") if r[0] in L["stocks"] else ("div", "") for r in L["mn"]["r"]]
        if [(t, h) for t, h in re.findall(r'<(a|div) class="al-row mn-r"(?: href="([^"]*)")?', n)] != want:
            return False
    o = T56._run_watch(f"const A = {json.dumps(T56._lat(True), ensure_ascii=False)}; console.log(JSON.stringify(run(['2330', '2454', '1437', '2881', '0050'], {{}}, null, A)));", app)
    if o in (None, "ERR"):
        return o is None
    ev = T56._ev(o)
    rows = T56._rows(ev)
    nw = {c: re.findall(r'class="(?:[^"]* )?nw(?: [^"]*)?">([^<]*)<', r) for c, r in rows.items()}
    return len(rows) == 3 and all(len(x) == 1 and re.fullmatch(r"重大訊息 \d+ 則（最近 \d\d/\d\d）", x[0]) for x in nw.values()) and len(re.findall(r'[" ]nw[" ]', ev)) == 3


# ─── F79-4 名詞連結（驗收 18～20）────────────────────────────────────────────
def check_links(stk=STK, app=APP):
    line = [l for l in app.splitlines() if "殖利率、本益比排行已排除虧損" in l]
    was = [l for l in _old(APP, R_APP).splitlines() if "殖利率、本益比排行已排除虧損" in l]
    ids = re.findall(r"^    \['(\w+)', '([^']*)'", SRC("site/help.js"), re.M)
    seg = lambda s: s[s.index("  const MG = data.margin;"):s.index("  // 第 11 輪 B14：借券賣出")]
    js = "\n".join([_grab(app, "helpA")] + [_grab(stk, n) for n in ("MARGIN_NOTE",)]) + """
const fmt = x => String(x), sgn = fmt, subs = (...a) => a.join(''), runTxt = () => '', balStreak = () => 0, P = { d: [] }, E = false;
const f = (data, g) => g(data).pop()[3], N = data => { %s return mgCards; }, W = data => { %s return mgCards; };
console.log(JSON.stringify([['O', 'TWSE'], ['X', 'TWSE'], ['OX', 'TWSE'], ['OX!', 'TWSE'], ['@', 'TWSE'], ['%%', 'TWSE'], ['!', 'TWSE'], ['', 'TWSE'], ['OX', 'TPEx']].map(([nt, market]) => {
  const d = { market, margin: { nt, mu: 1, mb: 1, sb: 1 } }; return [f(d, N), f(d, W)]; })));""" % (seg(stk), seg(_old(STK, R_STK)))
    o = _node(js)
    add = "　" + HELP_A
    return (len(line) == 1 and line[0].count("#/help/cchg") == 1 and [re.sub(r"</?a\b[^>]*>", "", line[0])] == was and ("cchg", "股本變動") in ids and ("mstop", "停資、停券") in ids
            and (o is None or (o != "ERR" and all(n == w + (add if i < 4 else "") for i, (n, w) in enumerate(o[:8])) and o[8][0] == o[2][0] == "次一營業日停止融資、停止融券" + add and o[4][0] == "次一營業日融資分配" and o[7] == ["", ""])))


def test_source():
    assert check_src()
    assert check_css()


def test_page():
    for f in (check_fin, check_cmp, check_go, check_click, check_lists, check_links):
        assert f(), f.__name__


# ─── ?v=、文件、用詞（驗收 21～23、31）─────────────────────────────────────
def check_files(html=HTML):
    v = {f: SHA(SRC(f"site/{f}")) for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")}
    return all(f"{f}?v={h}" in html for f, h in v.items()) and html.count("?v=") == 6 and html.count("https://") == 2 and not any(f"{f}?v={o}" in html for f, (o, _) in VER.items())


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: next(i for i, l in enumerate(ls) if l.startswith(p))
    return (rl[at(rl, "python3 tests/test_iter78.py") + 1] == README_T and rl[at(rl, "- 第 78 輪走勢柱左右滑動：") + 1] == README_R
            and rl.count(README_T) == rl.count(README_R) == 1 and il[at(il, "- 第 78 輪（") + 1].startswith(ITER_H) and sum(l.startswith("- 第 79 輪") for l in il) == 1)


def check_words(txt=None):
    s = txt or "\n".join([n for rep in (R_STK, R_APP, R_CMP) for n, _ in rep] + [CSS1, CSS2] + [l for f in (README, ITER) for l in f.splitlines() if l.startswith(("- 第 79 輪", "python3 tests/test_iter79.py"))]
                         + [SRC("tests/test_iter79.py").split("# ─── 反證")[0]])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == []


# ─── 實際資料（驗收 3、12、29：只檢查規則）──────────────────────────────────────
def test_data():
    D = ROOT / "site" / "data"
    if not all((D / f).exists() for f in ("latest.json", "stocks")):
        print("  （沒有 site/data，略過實際資料）")
        return
    L = json.loads((D / "latest.json").read_text(encoding="utf-8"))
    if L.get("mn"):
        assert check_lists(APP, {"mn": L["mn"], "stocks": {c: {"n": s["n"]} for c, s in L["stocks"].items()}})
    t0 = (D / "latest.json").stat().st_mtime - 3600                        # 同 test_iter63：不在這次匯出的舊檔略過
    o = _node(_fin_js(STK) + f"const DIR = {json.dumps(str(D / 'stocks'))}, T0 = {t0 * 1000};" + r"""
const fs = require('fs'), res = [], NF = {};      // 數字格式物件重複使用（結果相同，只為了快）
Number.prototype.toLocaleString = function (l, o) { const k = l + JSON.stringify(o); return (NF[k] || (NF[k] = new Intl.NumberFormat(l, o))).format(this); };
for (const f of fs.readdirSync(DIR).filter(f => f.endsWith('.json')).map(f => DIR + '/' + f)) { if (fs.statSync(f).mtimeMs < T0) continue;
  const x = JSON.parse(fs.readFileSync(f, 'utf8')); if (!x.fin) continue; const a = draw(renderFin, x.fin), b = draw(WAS, x.fin); res.push([x.code, x.fin.q.map(r => r[1]), labs(a), labs(b), same(a, b)]); }
console.log(JSON.stringify(res));""")
    if o is None:
        return
    assert o != "ERR" and o
    far = lambda v: v is not None and (v >= 100 or v <= -10)
    f = lambda v, nd: "--" if v is None else f"{Decimal(repr(v)).quantize(Decimal(1).scaleb(-nd), ROUND_HALF_UP):,}"     # 同 app.js fmt：依十進位字面四捨五入
    n = 0
    for code, vals, new, old, ok in o:
        assert ok and new == [f(v, 1 if far(v) else 2) for v in vals], code
        assert [a != b for a, b in zip(new, old)] == [far(v) for v in vals] and len(new) == len(old), code
        n += any(map(far, vals))
    print(f"  有季報 {len(o):,} 檔；EPS 曾在 100 以上或 −10 以下、柱上改一位小數的 {n} 檔")


# ─── 反證：原始碼改壞，對應的檢查要失敗（都不靠版號；js 的改壞內容直接執行）──────────────────────
def test_contrast():
    cond = "e >= 100 || e <= -10 ? 1 : 2"
    rows = [
        ("EPS 門檻 > 100", check_fin, STK, cond, "e > 100 || e <= -10 ? 1 : 2"),
        ("EPS 門檻 < -10", check_fin, STK, cond, "e >= 100 || e < -10 ? 1 : 2"),
        ("EPS 用絕對值 10", check_fin, STK, cond, "Math.abs(e) >= 10 ? 1 : 2"),
        ("EPS 取整數", check_fin, STK, cond, "e >= 100 || e <= -10 ? 0 : 2"),
        ("EPS 是舊寫法", check_fin, STK, NUM, NUM_OLD),
        ("title 也改一位", check_fin, STK, "單季 EPS ${fmt(e, 2)}，", "單季 EPS ${fmt(e, " + cond + ")}，"),
        ("上方單季格也改一位", check_fin, STK, "['單季 EPS', fmt(L[1], 2)", "['單季 EPS', fmt(L[1], 1)"),
        ("上方近 4 季格也改一位", check_fin, STK, "['近 4 季 EPS', fmt(F.e4, 2)", "['近 4 季 EPS', fmt(F.e4, 1)"),
        ("負債比小字是舊句", check_fin, STK, R_STK[5][0], R_STK[5][1]),
        ("滑過文字被改", check_fin, STK, T52.T_NA, "負債比只計算一般業"),
        ("比較頁是舊句", check_cmp, CMP, *R_CMP[0]),
        ("比較頁一律寫", check_cmp, CMP, "${fq.length ? `", "${true ? `"),
        ("少 mnGo ||", check_go, STK, "if (mnGo || STOCK_TABS", "if (STOCK_TABS"),
        ("stockTab 存成 mn", check_go, STK, "mnGo ? 'k' : sub)", "sub)"),
        ("分頁存成別的", check_go, STK, "mnGo ? 'k' : sub)", "mnGo ? 'fund' : sub)"),
        ("zz 也捲動", check_go, STK, "const mnGo = sub === 'mn';", "const mnGo = sub === 'mn' || sub === 'zz';"),
        ("不用 requestAnimationFrame", check_go, STK, "if (mnGo) requestAnimationFrame(() => $('#view .card.mn')?.scrollIntoView());", "if (mnGo) $('#view .card.mn')?.scrollIntoView();"),
        ("?. 拿掉", check_go, STK, "$('#view .card.mn')?.scroll", "$('#view .card.mn').scroll"),
        ("找錯卡片", check_go, STK, "$('#view .card.mn')?.scroll", "$('#view .mn-box')?.scroll"),
        ("重大訊息卡沒有 mn class", check_go, STK, '<section class="sec card mn">', '<section class="sec card">'),
        ("捲動寫在加卡片之前", check_src, STK.replace(SCR, ""), "  if (!E && data.mn) { $('#view')", SCR + "  if (!E && data.mn) { $('#view')"),
        ("STOCK_TABS 多一個", check_src, STK, "['fund', '基本面']];", "['fund', '基本面'], ['mn', '重大訊息']];"),
        ("今日頁少 /mn", check_lists, APP, ROW, ROW_OLD),
        ("沒有個股頁的列也加連結", check_lists, APP, "`<div class=\"al-row mn-r\" data-c=\"${esc(c)}\">${inner}</div>`", "`<a class=\"al-row mn-r\" " + ROW),
        ("事件卡標籤也用 nw", check_lists, APP, '<span class="small num">${App.dspSoon?.(d[0])', '<span class="small num nw">${App.dspSoon?.(d[0])'),
        ("事件卡加名詞連結", check_lists, APP, "${r ? `<div class=\"muted small al-why\">注意：", "${helpA('mn')}${r ? `<div class=\"muted small al-why\">注意："),
        ("自選攔截整列", check_click, APP, "e.target.closest('.w-ev .nw')", "e.target.closest('.al-row')"),
        ("少 preventDefault", check_click, APP, "e.preventDefault(); location.hash = m.closest", "location.hash = m.closest"),
        ("少 return", check_click, APP, "+ '/mn'; return; }", "+ '/mn'; } localStore('x');"),
        ("連結少 /mn", check_click, APP, "m.closest('a').hash + '/mn'", "m.closest('a').hash"),
        ("原本的列點擊壞掉", check_click, APP, "location.hash = '#/stock/' + tr.dataset.code", "location.hash = '#/stock/' + tr.dataset.code + '/mn'"),
        *[(f"少 {k}", check_click, APP, f" && !e.{k}", "") for k in ("metaKey", "ctrlKey", "shiftKey")],
        ("停止融 改成 停止", check_links, STK, "/停止融/", "/停止/"),
        ("只認停止融資", check_links, STK, "/停止融/", "/停止融資/"),
        ("mstop 代號寫錯", check_links, STK, "helpA('mstop')", "helpA('mstp')"),
        ("少全形空格", check_links, STK, "'　' + helpA('mstop')", "helpA('mstop')"),
        ("cchg 代號寫錯", lambda s: check_links(STK, s), APP, "#/help/cchg", "#/help/cap"),
        ("排行頁少字", lambda s: check_links(STK, s), APP, "股本變動</a>（已確認官方值調整過的除外，還沒換算的到 180 天）的股票", "股本變動</a>股票"),
        ("CSS 344 改 360", check_css, CSS, "(max-width:344px)", "(max-width:360px)"),
        ("CSS 只改字級", check_css, CSS, "344px){.fin-bars{gap:2px}", "344px){"),
        ("CSS 少 60 px", check_css, CSS, " + 60px)}.w-ev", ")}.w-ev"),
        ("CSS 少藍字", check_css, CSS, ".w-ev .nw{color:var(--blue)}", ""),
        ("CSS 第 1 行移到檔尾", check_css, CSS + CSS1, CSS_A[0] + CSS1, CSS_A[0]),
        ("CSS 第 2 行移到檔尾", check_css, CSS + CSS2, CSS_A[1] + CSS2, CSS_A[1]),
        ("CSS 檔尾再覆寫", check_css, CSS + "#view .card.mn{scroll-margin-top:0}\n", CSS1, CSS1),
        ("CSS 改到 .fb 原規則", check_css, CSS, CSS_A[0], CSS_A[0].replace("11px", "10px")),
        *[(f"{f} ?v= 沒更新", check_files, HTML, f"{f}?v={SHA(SRC('site/' + f))}", f"{f}?v={VER[f][0]}") for f in VER],
        ("README 測試行位置", check_docs, README, README_T + "\n", ""),
        ("README 說明行改字", check_docs, README, "畫面寬 344 px 以下", "畫面寬 360 px 以下"),
        ("README 說明行重複", check_docs, README, README_R + "\n", README_R + "\n" + README_R + "\n"),
        ("第 79 輪行不在第 78 輪之後", lambda s: check_docs(README, s), ITER, "\n" + ITER_H, "\n- x\n" + ITER_H),
        ("用詞（任一詞）", lambda s: check_words(s) == [], README_R, "網站小項", max(WORDS, key=len)),
        ("用詞（單字詞）", lambda s: check_words(s) == [], README_R, "網站小項", min(w for w in WORDS if len(w) == 1)),
    ]
    for name, check, src, old, new in rows:
        bad = _mut(src, old, new)
        try:
            ok = check(bad) is True
        except (AssertionError, StopIteration, ValueError, IndexError, KeyError, TypeError):
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
