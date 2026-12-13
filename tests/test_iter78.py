"""第 78 輪（不連網、不連資料庫）：走勢柱放不下時左右滑動看 12 季（F78-1）、柱上三位數取整數（F78-2）。
只改 stock.js renderBt 與 app.css 3 行。畫面取出 renderFin、renderBs、renderBt 在 node 執行（沿用 test_iter63／75 的替身）；
改前程式由現行原始碼把本輪的字串換回去重建（雜湊須等於改前），8 季以下的畫面和改前逐字比對。
實際資料只檢查規則，不寫死檔數。最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗；js、css 的反證都直接檢查改壞的內容，不靠版號。

  python3 tests/test_iter78.py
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
import test_iter61 as T61  # noqa: E402
import test_iter63 as T63  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
STK, CSS, HTML, README, ITER = (SRC(p) for p in ("site/stock.js", "site/app.css", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, WORDS, Q12 = T63._grab, T63._node, T52._mut, T75.WORDS, T75.Q12
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]

# ─── 逐字（02-pm.md 二之一）：(改後, 改前)，每個改後字串在檔案內正好 1 次 ─────────────────
HINT = '<span class="bt-h">← 左右滑動看更早的季別</span>'
S_LINE = "  const S = n > 8;   // 第 78 輪 F78-1：超過 8 季時柱區最窄 420px（12 根每根約 31px），放不下就左右滑動；靠 app.css 的 .bt-s 預設停在最新一季\n"
F1, F1_OLD = "（畫面寬度不足時一次只看得到較近的幾季，左右滑動可看更早的季別；", "（畫面寬度不足時只畫最近 8 季；"
F2, F2_OLD = "每一根是該季的數字（100 以上或 −100 以下時柱上只寫整數），高度", "每一根是該季的數字，高度"
HEAD = "function renderBt(T, F, B) {\n"
W_OLD = ("  const bw = ($('#finBox > .metrics.bs') || {}).clientWidth;   // 第 75 輪 F75-3：柱區不到 404px（12 根柱每根不到 30px）時只畫最近 8 季\n"
         "  if (T.q && T.q.length > 8 && bw < 404) T = Object.fromEntries(Object.keys(T).map(k => [k, T[k].slice(-8)]));\n")
NUM, OPEN, CLOSE = "fmt(e, Math.abs(e) >= 100 ? 0 : 1)", """${S ? '<div class="bt-s">' : ''}""", "${S ? '</div>' : ''}"
R_STK = [(HEAD, HEAD + W_OLD), (NUM, "fmt(e, k === 'bv' && Math.abs(e) >= 100 ? 0 : 1)"), (S_LINE, ""), (F1, F1_OLD), (F2, F2_OLD),
         ("${S ? '" + HINT + "' : ''}", ""), (OPEN, ""), (CLOSE, "")]
CSS_A = ".fb-v{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\n"
CSS_N = ("/* 第 78 輪 F78-1：走勢柱放不下時在柱區內左右滑動；外層 rtl 讓起點在最右（最新一季），轉向、改寬度也一樣 */\n"
         ".bt-s{direction:rtl;overflow-x:auto;overscroll-behavior-x:contain}.bt-s>.fin-bars{direction:ltr;min-width:420px}\n"
         ".bt-box{container-type:inline-size}.bt-box>.ch-label{margin:0}.bt-h{display:none}"
         "@container (max-width:419.98px){.bt-h{display:inline}.bt-s{padding-bottom:4px}}\n")
CSS_KEEP = (".fin-bars{display:flex;gap:4px;margin-top:4px}\n", ".fb{flex:1;min-width:0;text-align:center;font-size:11px;color:var(--text2)}\n")   # EPS 柱共用
VER = {"stock.js": ("b288acdd", "4c516b0f"), "app.css": ("d1508f41", "edca4e43")}         # (改前, 本輪套用後)
README_T = "python3 tests/test_iter78.py                     # 第 78 輪測試（ROE、負債比、每股淨值走勢柱：放不下時左右滑動看 12 季、三位數取整數）"
README_R = ("- 第 78 輪走勢柱左右滑動：基本面分頁的 ROE、負債比、每股淨值走勢柱不再依寬度少畫季數，最多都畫近 12 季；超過 8 季而且柱區不到 420 px 時，在柱區內左右滑動，"
            "打開時停在最新一季，頁面本身不會橫向捲動。柱上數字在 100 以上或 −100 以下時只寫整數（滑過文字與上方格子仍有小數）。只改網站的 js 與 css，不改匯出、資料表、收集與 check。")
ITER_H = "- 第 78 輪（2026-12-14 自動模式照傾向選 F75-延伸b＋Q77-2 走勢柱左右滑動與三位數取整數，五角色）。"
VALS = [99.9, 100, -99.9, -100, -184.9, 341.5, 1464.41, None, 0.04, -460, 109.1, 13.8]        # 整數規則的邊界
LABS = ["99.9", "100", "-99.9", "-100", "-185", "342", "1,464", "--", "0.0", "-460", "109", "13.8"]
SEG2 = '<div class="seg" id="btSeg"><button data-v="roe" class="{}">ROE</button><button data-v="bv" class="{}">每股淨值</button></div>'


def _old(src, rep):
    for new, old in rep:
        assert src.count(new) == 1, new
        src = src.replace(new, old)
    return src


# ─── 程式與樣式（驗收 1、2、10、11、14、15）─────────────────────────────────
def check_src(stk=STK):
    """只有上面列出的改動：換回改前後整檔雜湊 = 改前（之後輪次再改檔案時略過整檔比對）；新行 node 14 可跑。"""
    fn, old = _grab(stk, "renderBt"), _old(stk, R_STK)
    return (all(n in fn for n, _ in R_STK) and not any(s in fn for s in ("clientWidth", "404", "slice(-8)")) and S_LINE + "  const short = " in fn
            and (SHA(STK) != VER["stock.js"][1] or SHA(old) == VER["stock.js"][0]) and not any(w in "".join(n for n, _ in R_STK) for w in T61.NODE14)
            and F1 in T63.FULL and F2 in T63.FULL)


def check_css(css=CSS):
    old = css.replace(CSS_N, "")
    return (css.count(CSS_A + CSS_N) == 1 and not re.search(r"\.bt-(s|h|box)\b", old) and all(css.count(s) == 1 for s in CSS_KEEP)
            and (SHA(CSS) != VER["app.css"][1] or SHA(old) == VER["app.css"][0]))


# ─── 畫面（驗收 2～13）───────────────────────────────────────────────
def _page(stk):
    run = T75.RUN.split("const out = [at(undefined)")[0] + f"const VX = {json.dumps(VALS)};" + r"""
const cut = (t, n) => Object.fromEntries(Object.entries(t).map(([k, a]) => [k, a.slice(-n)])), bx = { q: 202603, roe: 13.8, bv: 13.8 }, TX = { q: Q12, roe: VX, dr: VX, bv: VX };
const FT = { q: Q12, roe: T12.roe, bv: T12.bv }, out = {};
for (const w of [320, 403, 404, 1024]) out['w' + w] = at(w)(G, T12, F('ci'));
for (const k of ['dr', 'bv']) out[k] = at(375)(G, T12, F('ci'), k);
for (const k of ['roe', 'dr', 'bv']) out['x' + k] = at(1024)({ ...G, ...bx }, TX, F('ci'), k);
for (const n of [2, 7, 8, 9, 11]) out['n' + n] = at(375)(G, cut(T12, n), F('ci'));
Object.assign(out, { n10: at(375)(G, T10, F('ci')), fh: at(375)(bx, FT, F('fh'), 'dr'), old: at(1024)(G, TO, F('ci')),
  len: at(375)(G, { ...T12, dr: T12.dr.slice(1) }, F('ci')), bq: at(375)({ ...G, q: 202602 }, T12, F('ci')), n1: at(375)(G, cut(T12, 1), F('ci')),
  nul: at(375)(G, { q: Q12, roe: Array(12).fill(null), dr: Array(12).fill(null), bv: Array(12).fill(null) }, F('ci')) });
at(375)(G, T12, F('ci')); const h0 = html; CLICK({ target: { closest: () => ({ dataset: { v: 'bv' } }) } }); out.sw = { set: SET, same: html === h0 };
console.log(JSON.stringify([out, { T12, T10, TO }]));"""
    return _node(T75._js(stk)[:-len(T75.RUN)] + run)


def _box_ok(r, k, vals, qs, seg):
    """整個走勢區塊逐字（柱的內容另外由 T63._bars_ok 獨立計算）：超過 8 季才有外層與提示；說明文字在外層之外。"""
    b, big = T63._box(r) or "", len(qs) > 8
    head = (f'<div class="bt-box" style="margin-top:8px"><div class="ch-label">{seg}<span id="btT">{T63.TITLE[k].format(n=len(qs))}</span>{HINT if big else ""}</div>'
            + ('<div class="bt-s">' if big else "") + '<div class="fin-bars" id="btBars">')
    tail = "</div>" + ("</div>" if big else "") + T63.NOTE + "</div>"
    return r["err"] is None and b.startswith(head) and b.endswith(tail) and "".join(m.group(0) for m in T63.BAR.finditer(b)) == b[len(head):-len(tail)] and T63._bars_ok(b, k, vals, qs)


def check_card(stk=STK):
    res, was = _page(stk), _page(_old(STK, R_STK))
    if res in (None, "ERR") or was in (None, "ERR"):
        return res is None
    (o, D), p = res, was[0]
    T12, T10, TO = D["T12"], D["T10"], D["TO"]
    seg = {k: T63.SEG.format(*("on" if k == x else "" for x in ("roe", "dr", "bv"))) for k in ("roe", "dr", "bv")}
    cut, labs = (lambda n: _box_ok(o[f"n{n}"], "roe", T12["roe"][-n:], Q12[-n:], seg["roe"])), lambda r: [m[1] for m in T63.BAR.findall(T63._box(r) or "")]
    tips = [m[0] for m in T63.BAR.findall(T63._box(o["xroe"]) or "")]
    txt = lambda s: s.replace(F1, F1_OLD).replace(F2, F2_OLD)
    return (_box_ok(o["w1024"], "roe", T12["roe"], Q12, seg["roe"]) and all(o[f"w{w}"] == o["w1024"] for w in (320, 403, 404))
            and all(_box_ok(o[k], k, T12[k], Q12, seg[k]) for k in ("dr", "bv")) and all(cut(n) for n in (2, 7, 8, 9, 11))
            and _box_ok(o["n10"], "roe", T10["roe"], T10["q"], seg["roe"]) and _box_ok(o["fh"], "roe", T12["roe"], Q12, SEG2.format("on", "")) and o["fh"]["ls"] == "dr"
            and _box_ok(o["old"], "roe", TO["roe"], Q12[-8:], seg["roe"]) and all(txt(o[k]["after"]) == p[k]["after"] for k in ("n2", "n7", "n8", "old"))
            and all(r["after"] == r["before"] and r["err"] is None for r in (o["len"], o["bq"], o["n1"], o["nul"]))
            and all(labs(o["x" + k]) == LABS for k in ("roe", "dr", "bv")) and tips[4] == "2024 Q4 ROE（近 4 季）-184.9%" and tips[6].endswith("1,464.4%")
            and set(o["sw"]["set"]) == {"#btT", "#btBars"} and o["sw"]["same"] and o["sw"]["set"]["#btT"] == T63.TITLE["bv"].format(n=12)
            and T63._bars_ok(o["sw"]["set"]["#btBars"], "bv", T12["bv"], Q12) and "bt-s" not in o["sw"]["set"]["#btBars"]
            and all(w not in json.dumps(o, ensure_ascii=False) for w in ("undefined", "NaN", "null%")))


def test_page():
    assert check_src()
    assert check_css()
    assert check_card()


# ─── ?v=、文件、用詞（驗收 16～18、26）─────────────────────────────────────
def check_files(html=HTML):
    v = {f: SHA(SRC(f"site/{f}")) for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")}
    return all(f"{f}?v={h}" in html for f, h in v.items()) and html.count("?v=") == 6 and html.count("https://") == 2 and not any(f"{f}?v={o}" in html for f, (o, _) in VER.items())


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: next(i for i, l in enumerate(ls) if l.startswith(p))
    return (rl[at(rl, "python3 tests/test_iter77.py") + 1] == README_T and rl[at(rl, "- 第 77 輪金融、保險等業別的 ROE：") + 1] == README_R
            and rl.count(README_T) == rl.count(README_R) == 1 and il[at(il, "- 第 77 輪（") + 1].startswith(ITER_H) and sum(l.startswith("- 第 78 輪") for l in il) == 1)


def check_words(stk=STK, css=CSS, readme=README, it=ITER):
    s = [_grab(stk, "renderBt")] + [l for f in (css, readme, it) for l in f.splitlines() if l.startswith(("/* 第 78 輪", "- 第 78 輪", "python3 tests/test_iter78.py"))]
    return sorted(w for w in WORDS if w in "\n".join(s).replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == []
    assert sorted(w for w in WORDS if w in SRC("tests/test_iter78.py").split("# ─── 反證")[0].replace("借券賣出", "")) == []


# ─── 實際資料（驗收 25：每一檔、三種指標都畫一次，只檢查規則）─────────────────────────
def _fmt(v, nd):
    """同 app.js fmt：依十進位字面四捨五入（Python 的 format 遇到 56.25 會寫 56.2）。"""
    return "--" if v is None else f"{Decimal(repr(v)).quantize(Decimal(1).scaleb(-nd), ROUND_HALF_UP):,}"


def test_data():
    D = ROOT / "site" / "data"
    if not all((D / f).exists() for f in ("latest.json", "stocks")):
        print("  （沒有 site/data，略過實際資料）")
        return
    t0 = (D / "latest.json").stat().st_mtime - 3600                        # 同 test_iter63：不在這次匯出的舊檔略過
    o = _node(T75._js(STK)[:-len(T75.RUN)] + T75.RUN.split("const out = [at(undefined)")[0] + f"const DIR = {json.dumps(str(D / 'stocks'))}, T0 = {t0 * 1000};" + r"""
const fs = require('fs'), res = [], NF = {};      // 數字格式物件重複使用（結果相同，只為了快）
Number.prototype.toLocaleString = function (l, o) { const k = l + JSON.stringify(o); return (NF[k] || (NF[k] = new Intl.NumberFormat(l, o))).format(this); };
for (const f of fs.readdirSync(DIR).filter(f => f.endsWith('.json')).map(f => DIR + '/' + f)) { if (fs.statSync(f).mtimeMs < T0) continue;
  const x = JSON.parse(fs.readFileSync(f, 'utf8')); if (!x.bs || !x.bt) continue;
  for (const k of ['roe', 'dr', 'bv']) { if (!x.bt[k]) continue; const r = run(x.bs, x.bt, x.fin, k), i = r.after.indexOf('<div class="bt-box"');
    const h = i < 0 ? '' : r.after.slice(i, r.after.indexOf('<details', i)), m = /<div class="fb" title="([^"]*)"><div class="fb-v num">([^<]*)</g, bars = []; let a; while ((a = m.exec(h))) bars.push([a[1], a[2]]);
    res.push([x.code, k, x.bt.q || x.fin.q.map(y => y[0]), x.bt[k], h.includes('<div class="bt-s"><div class="fin-bars" id="btBars">'), h.includes('<span class="bt-h">'), bars, r.err]); } }
console.log(JSON.stringify(res));""")
    if o is None:
        return
    assert o != "ERR"
    big = set()
    for code, k, qs, vals, s, h, bars, err in o:
        assert err is None and s == h == (len(qs) > 8) and bool(bars) == (len(qs) > 1), (code, k, err)
        if bars:
            assert ["0.0" if b[1] == "-0.0" else b[1] for b in bars] == [_fmt(v, 0 if v is not None and abs(v) >= 100 else 1) for v in vals], (code, k)
            assert all(t.endswith("--" if v is None else _fmt(v, 2) + " 元" if k == "bv" else _fmt(v, 1) + "%") for (t, _), v in zip(bars, vals)), (code, k)
        if k == "roe" and any(v is not None and abs(v) >= 100 for v in vals):
            big.add(code)
        if code == "2905" and k == "roe" and qs == Q12:
            assert bars[-1] == ["2026 Q3 ROE（近 4 季）-184.9%", "-185"]
    print(f"  有走勢 {len({r[0] for r in o if r[6]}):,} 檔，超過 8 季 {len({r[0] for r in o if r[4]}):,} 檔；ROE 曾在 100 以上或 −100 以下 {len(big)} 檔")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    note = '<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div>'
    ret = "    return A.map((e, i) => {"
    rows = [
        ("外層條件改 n > 9", check_card, STK, "const S = n > 8;", "const S = n > 9;"),
        ("外層條件改 n >= 8", check_card, STK, "const S = n > 8;", "const S = n >= 8;"),
        ("一律加外層", check_card, STK, "const S = n > 8;", "const S = true;"),
        ("提示不看條件", check_card, STK, "${S ? '" + HINT + "' : ''}", HINT),
        ("沒有提示", check_card, STK, "${S ? '" + HINT + "' : ''}", ""),
        ("提示改字", check_card, STK, "← 左右滑動看更早的季別", "← 左右滑動"),
        ("提示放到標題列外", check_card, STK, HINT + "' : ''}</div>`", "' : ''}</div>" + HINT + "`"),
        ("少 </div>", check_card, STK, CLOSE, ""),
        ("外層包到說明文字", check_card, STK, CLOSE + note, note + CLOSE),
        ("加回寬度判斷", check_card, STK, HEAD, HEAD + W_OLD),
        ("加回寬度判斷（不同寫法）", check_card, STK, HEAD, HEAD + W_OLD.replace("slice(-8)", "slice(T[k].length - 8)").replace("404", "420")),
        ("取最早 8 季", check_card, STK, HEAD, HEAD + "  if (T.q) T = Object.fromEntries(Object.keys(T).map(k => [k, T[k].slice(0, 8)]));\n"),
        ("一律最近 8 季", check_card, STK, HEAD, HEAD + "  if (T.q) T = Object.fromEntries(Object.keys(T).map(k => [k, T[k].slice(T[k].length > 8 ? -8 : 0)]));\n"),
        ("順序反過來", check_card, STK, "${bars(cur)}</div>", "${bars(cur).split('<div class=\"fb\"').slice(1).reverse().map(x => '<div class=\"fb\"' + x).join('')}</div>"),
        ("整數門檻改 > 100", check_card, STK, NUM, NUM.replace(">= 100", "> 100")),
        ("整數門檻改 99.9", check_card, STK, NUM, NUM.replace(">= 100", ">= 99.9")),
        ("拿掉 Math.abs", check_card, STK, NUM, "fmt(e, e >= 100 ? 0 : 1)"),
        ("只限每股淨值", check_card, STK, NUM, R_STK[1][1]),
        ("負債比不取整數", check_card, STK, NUM, "fmt(e, k !== 'dr' && Math.abs(e) >= 100 ? 0 : 1)"),
        ("title 也取整數", check_card, STK, ": fmt(e, 1) + '%';", ": " + NUM + " + '%';"),
        ("切換時重建外層", check_card, STK, "$('#btBars').innerHTML = bars(v);", "$('.bt-box').innerHTML = bars(v);"),
        ("切換時把外層放進柱區", check_card, STK, "$('#btBars').innerHTML = bars(v);", "$('#btBars').innerHTML = '<div class=\"bt-s\">' + bars(v) + '</div>';"),
        ("說明全文第 1 處是舊句", check_card, STK, F1, F1_OLD),
        ("說明全文第 2 處是舊句", check_card, STK, F2, F2_OLD),
        ("renderBt 以外多改一處", check_src, STK, "function renderBs(", "\nfunction renderBs("),
        ("註解改字", check_src, STK, "預設停在最新一季\n", "停在最新一季\n"),
        ("外層少 direction:rtl", check_css, CSS, ".bt-s{direction:rtl;", ".bt-s{"),
        ("內層少 direction:ltr", check_css, CSS, ".fin-bars{direction:ltr;", ".fin-bars{"),
        ("min-width 改 404px", check_css, CSS, "min-width:420px}", "min-width:404px}"),
        ("少 overflow-x:auto", check_css, CSS, "direction:rtl;overflow-x:auto;", "direction:rtl;"),
        ("少 overscroll-behavior-x", check_css, CSS, ";overscroll-behavior-x:contain}.bt-s", "}.bt-s"),
        ("提示預設顯示", check_css, CSS, ".bt-h{display:none}", ".bt-h{display:inline}"),
        ("@container 門檻改字", check_css, CSS, "@container (max-width:419.98px)", "@container (max-width:404px)"),
        ("bt-box 不是容器", check_css, CSS, ".bt-box{container-type:inline-size}", ""),
        ("3 行移到檔尾", check_css, CSS + CSS_N, CSS_A + CSS_N, CSS_A),
        ("檔尾再覆寫 .bt-s", check_css, CSS + ".bt-s{direction:ltr}\n", CSS_A, CSS_A),
        ("改到 .fin-bars 原規則", check_css, CSS, CSS_KEEP[0], CSS_KEEP[0].replace("gap:4px", "gap:2px")),
        ("改到 .fb 原規則", check_css, CSS, CSS_KEEP[1], CSS_KEEP[1].replace("11px", "9px")),
        ("stock.js ?v= 沒更新", check_files, HTML, "stock.js?v=" + SHA(STK), "stock.js?v=" + VER["stock.js"][0]),
        ("app.css ?v= 沒更新", check_files, HTML, "app.css?v=" + SHA(CSS), "app.css?v=" + VER["app.css"][0]),
        ("README 測試行位置", check_docs, README, README_T + "\n", ""),
        ("README 說明行改字", check_docs, README, "柱區不到 420 px", "柱區不到 404 px"),
        ("README 說明行重複", check_docs, README, README_R + "\n", README_R + "\n" + README_R + "\n"),
        ("第 78 輪行不在第 77 輪之後", lambda s: check_docs(README, s), ITER, "\n" + ITER_H, "\n- x\n" + ITER_H),
        ("用詞（清單中的任一詞）", lambda s: check_words(s) == [], STK, "左右滑動可看", f"{max(WORDS, key=len)}左右滑動可看"),
        ("用詞（單字詞，README）", lambda s: check_words(STK, CSS, s) == [], README, "- 第 78 輪走勢柱", f"- 第 78 輪{min(w for w in WORDS if len(w) == 1)}走勢柱"),
    ]
    if SHA(STK) != VER["stock.js"][1]:                                        # 之後輪次改 stock.js 時整檔雜湊不比對，這一項也略過
        rows = [r for r in rows if r[0] != "renderBt 以外多改一處"]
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
