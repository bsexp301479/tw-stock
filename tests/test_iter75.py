"""第 75 輪（不連網、不連資料庫）：ROE、負債比、每股淨值走勢延長到近 12 季（F63-延伸a）。
F75-2 匯出 bt 自帶季別 q（export.bt_stock）；F75-3 個股頁 renderBt 讀 bt.q、柱區不到 404px 只畫 8 季，比較頁 cmpQtr 依 bt.q 對齊、最多 12 季。
匯出以假資料直接執行純函式；畫面取出 app.js、stock.js 的函式與整個 compare.js 在 node 執行（node 14 可跑，$、clientWidth 用替身）。
site/data 還沒有 bt.q（第 75 輪以前的匯出）時，實際資料檢查印「略過」。最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter75.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter63 as T63  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, STK, CMP, APP, HTML, README, ITER, DBL = (SRC(p) for p in ("twstock/export.py", "site/stock.js", "site/compare.js", "site/app.js", "site/index.html",
                                                                "README.md", "docs/iterations/README.md", "docs/dblayout.md"))
_grab, _grab_py, _node, _mut = T63._grab, T52._grab_py, T63._node, T52._mut
WORDS = T61.WORDS | {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "保證", "穩賺", "建議", "便宜", "亮點",
                     "低估", "高估", "跑贏", "跑輸", "贏過", "輸給", "領先", "落後", "超額報酬"}
C, B = T63.C, T63.B                          # 累計 (…, 淨利, …)；資產負債表 (資產, 負債, 母公司權益, 權益總計, 每股淨值)

# ─── 逐字（02-pm.md 二之一）──────────────────────────────────────────
PY_FQ = "FIN_QUARTERS = 8                # 第 10 輪 B5：個股季報卡的季數\n"
PY_BQ = "BT_QUARTERS = 12                # 第 75 輪 F75-2：個股 bt（ROE、負債比、每股淨值走勢）的季數\n"
PY_FN = ('def bt_stock(cum: dict, bal: dict, tbl: str) -> dict:\n'
         '    """第 75 輪 F75-2：個股 bt = {q, roe, dr, bv}；q = 最新一季（同 bs.q）往前 BT_QUARTERS 個日曆季中有資產負債表的季別（舊到新），各陣列和 q 逐季對齊。"""\n'
         '    k, qs = max(cum), []\n    for _ in range(BT_QUARTERS):\n        if k in bal:\n            qs.insert(0, k[0] * 100 + k[1])\n'
         '        k = prev_quarter(*k)\n    return {"q": qs, **bs_trend(cum, bal, tbl, qs)}\n')
JS_BT3 = ("  const bw = ($('#finBox > .metrics.bs') || {}).clientWidth;   // 第 75 輪 F75-3：柱區不到 404px（12 根柱每根不到 30px）時只畫最近 8 季\n"
          "  if (T.q && T.q.length > 8 && bw < 404) T = Object.fromEntries(Object.keys(T).map(k => [k, T[k].slice(-8)]));\n"
          "  const Q = T.q ? T.q.map(k => [k]) : F.q, n = Q.length, ok = a => Array.isArray(a) && a.length === n, box = $('#finBox > .metrics.bs');\n")
JS_OLD = "  const Q = F.q, n = Q.length, ok = a => Array.isArray(a) && a.length === n, box = $('#finBox > .metrics.bs');\n"
FULL = T63.FULL                              # test_iter63 已改成二之一 C-2 定稿
CMP_C = ("// 第 65 輪 F65-2：季線依季別對齊（不用位置）：有 bt 的各檔季別聯集取最近 12 季（第 75 輪：季別用 bt.q，沒有 q 時用 fin.q）；"
         "該季沒有、ETF、業別沒有這一項 → null\n")
CMP_F = ("function cmpQtr(xs, k) {\n  const qs = x => x.bt.q || x.fin.q.map(r => r[0]);\n"
         "  const Q = [...new Set([].concat(...xs.map(x => x.bt ? qs(x) : [])))].sort((a, b) => a - b).slice(-12);\n"
         "  return { Q, v: xs.map(x => Q.map(q => { const i = x.bt && x.bt[k] ? qs(x).indexOf(q) : -1; return i < 0 ? null : x.bt[k][i]; })) };\n}")
CMP_H = '<div class="muted small">季線最多近 12 季，不跟上方期間切換；'
README_T = "python3 tests/test_iter75.py                     # 第 75 輪測試（ROE、負債比、每股淨值走勢延長到近 12 季，bt 自帶季別 q）"
README_R = ("- 第 75 輪 ROE、負債比走勢延長到 12 季：回補 2023 全年季報（python3 -u -m twstock history --start 2023-01-01 --end 2023-12-31 --only financials，16 個請求，"
            "含同季資產負債表）與 2022 年第 4 季資產負債表（python3 -u -m twstock history --start 2022-10-01 --end 2023-12-31 --only balance，2 個請求）。"
            "匯出時個股檔的 `bt` 多一個季別陣列 `q`（最新一季往前 12 個季別中有資產負債表的各季），`roe`、`dr`、`bv` 改和 `bt.q` 逐季對齊、最多 12 季；`bs` 不變。"
            "多了 2023 年資料後，季報卡第一季的 EPS 年增算得出來，`screen.json` 的 EPS 創 N 季新高可往前比到 2023 年（選股 4、8 季門檻的結果不變）。"
            "網站：基本面分頁走勢柱電腦寬畫近 12 季、手機寬畫近 8 季；比較頁季線最多近 12 季。不新增資料表、不改收集與 check。")
ITER_H = "- 第 75 輪（2026-12-10 使用者選 F63-延伸a ROE、負債比走勢延長到 12 季，五角色）。"
ITER_17 = "季報（`quarterly_financials`，112Q1 起累計值"
DBL_F = re.compile(r"^季報（年初至今累計）。約 [\d,]+ 筆（2023 Q1～2026 Q3；2023 年是第 75 輪回補）。$", re.M)
DBL_TF = re.compile(r"^\| 基本面 \| \[`quarterly_financials`\]\(#quarterly_financials\) \| 季報（年初至今累計） \| 10 \| [\d,]+ \|$", re.M)


# ─── 匯出（驗收 1～8）────────────────────────────────────────────────
def _bt(src):
    """取出（可能改壞的）BT_QUARTERS、bs_trend、bt_stock，在模組名稱空間的複本執行。"""
    ns = dict(vars(export))
    exec(re.search(r"^BT_QUARTERS = .*$", src, re.M).group(0), ns)
    for n in ("bs_trend", "bt_stock"):
        exec(_grab_py(src, n), ns)
    return ns["bt_stock"]


def _world(skip=(), first=(2022, 4), last=(2026, 3), cum_only=()):
    """first～last 每季：累計淨利（年初至今）與資產負債表；skip 的季沒有資產負債表；cum_only 的季只有損益表。"""
    cum, bal, (y, q), i = {}, {}, first, 0
    while (y, q) <= last:
        cum[(y, q)] = C(100 * q + i)
        if (y, q) not in skip:
            bal[(y, q)] = B(1000 + 37 * i, a=3000 + i, l=1000 + 11 * i, bv=10 + i / 7)
        y, q, i = y + (q == 4), q % 4 + 1, i + 1
    for k in cum_only:
        cum[k] = C(7)
    return cum, bal


Q12 = [202304, 202401, 202402, 202403, 202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603]


def check_export(src=EXP):
    bt = _bt(src)
    cum, bal = _world()
    a, f = bt(cum, bal, "ci"), bt(cum, bal, "fh")
    sk = bt(*_world(skip={(2024, 1), (2025, 1)}), "ci")
    c5, b5 = _world(first=(2025, 3))
    co, bo = _world(skip={(2026, 3)}, cum_only=((2026, 3),))
    c4, b4 = cum, {k: v for k, v in bal.items() if k != (2022, 4)}     # 沒有 2022Q4
    s, f8 = export.bs_stock(cum, bal, "ci"), [r[0] for r in export.fin_stock(cum, "ci", None)["q"]]
    each = lambda r, c, b: all(r["roe"][j] == export.bs_roe(c, b, *divmod(k, 100))[0] and r["dr"][j] == export.bs_dr(b[divmod(k, 100)])
                              and r["bv"][j] == export._f(b[divmod(k, 100)][4]) for j, k in enumerate(r["q"]))
    return (a["q"] == Q12 and list(a) == ["q", "roe", "dr", "bv"] and all(len(a[k]) == 12 for k in a) and each(a, cum, bal)
            and a == {"q": Q12, **export.bs_trend(cum, bal, "ci", Q12)} and None not in a["roe"] and a["roe"][0] == export.bs_roe(cum, bal, 2023, 4)[0]
            and f == {"q": Q12, "roe": a["roe"], "bv": a["bv"]} and all(bt(cum, bal, t) == f for t in ("basi", "bd", "ins", "mim"))
            and sk["q"] == [q for q in Q12 if q not in (202401, 202501)] and all(len(sk[k]) == 10 for k in sk) and each(sk, *_world(skip={(2024, 1), (2025, 1)}))
            and bt(c5, b5, "ci")["q"] == [202503, 202504, 202601, 202602, 202603]
            and bt(co, bo, "ci")["q"] == [202304, 202401, 202402, 202403, 202404, 202501, 202502, 202503, 202504, 202601, 202602]
            and bt(c4, b4, "ci")["roe"][0] is None and bt(c4, b4, "ci")["roe"][1:] == a["roe"][1:] and bt(c4, b4, "ci")["dr"] == a["dr"]
            and all(a[k][-1] == s[k] and a[k][-5] == s[k + "p"] for k in ("roe", "dr", "bv")) and a["q"][-1] == s["q"] and a["q"][-8:] == f8)


def check_wiring(src=EXP):
    lines = src.splitlines(keepends=True)
    return (T63.check_wiring(src) and PY_FQ in lines and lines[lines.index(PY_FQ) + 1] == PY_BQ and src.count("BT_QUARTERS") == 3
            and src.count(PY_FN) == 1 and src.index("def bs_trend(") < src.index(PY_FN) < src.index("def bs_note(")
            and sum("第 75 輪" in l for l in lines) == 3)


def test_export():
    assert check_export()
    assert check_wiring()


# ─── 個股頁（驗收 9～16）──────────────────────────────────────────────
RUN = "let W;\n" + T63.RUN.split("const Q8 =")[0].replace("addEventListener: (ev, fn) => { CLICK = fn; },",
                                                         "clientWidth: s === '#finBox > .metrics.bs' ? W : undefined, addEventListener: (ev, fn) => { CLICK = fn; },") + \
    "const run" + T63.RUN.split("const run")[1].split("const out =")[0] + r"""
const Q8 = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603], Q12 = [202304, 202401, 202402, 202403].concat(Q8);
const Q10 = [202304, 202402, 202403, 202404, 202502, 202503, 202504, 202601, 202602, 202603];
const F = (t, qs = Q8) => ({ t, q: qs.map(k => [k, 1.5, 3, 30, 15, 1000, 1.2]), c: { e: 3, ey: 10 }, e4: 6, e4p: 5 });
const G = { q: 202603, roe: 42.5, roep: 35.3, dr: 29.9, drp: 31.5, bv: 269.85, bvp: 192.74 };
const V = (n, b, s) => Array.from({ length: n }, (_, i) => i === 1 ? null : Math.round((b + s * i) * 100) / 100);
const T12 = { q: Q12, roe: V(12, 20.1, 1.9), dr: V(12, 37, -0.6), bv: V(12, 133.38, 12.04) };
const T10 = { q: Q10, roe: V(10, 3.1, 1.2), dr: V(10, 50, 0.4), bv: V(10, 28.5, 0.31) };
const T7 = { q: Q12.slice(-7), roe: V(7, 5, 1), dr: V(7, 40, 1), bv: V(7, 20, 1) };
const TO = { roe: V(8, 30.3, 1.5), dr: V(8, 35.4, -0.7), bv: V(8, 165.37, 13.1) };
const at = w => (...a) => { W = w; return run(...a); };
const out = [at(undefined)(G, T12, F('ci')), at(404)(G, T12, F('ci')), at(403)(G, T12, F('ci')), at(403)(G, T12, F('ci'), 'dr'), at(403)(G, T12, F('ci'), 'bv'),
  at(1024)(G, T10, F('ci')), at(375)(G, T10, F('ci')), at(300)(G, T7, F('ci')),
  at(1024)({ q: 202603, bv: 269.85, bvp: 192.74 }, { q: Q12, bv: T12.bv }, F('fh')), at(320)({ q: 202603, bv: 269.85, bvp: 192.74 }, { q: Q12, bv: T12.bv }, F('fh')),
  at(300)(G, TO, F('ci')), at(undefined)(G, TO, F('ci')),
  at(1024)({ ...G, q: 202602 }, T12, F('ci')), at(1024)(G, { ...T12, dr: T12.dr.slice(1) }, F('ci')), at(undefined)(G, { ...T12, bv: T12.bv.slice(1) }, F('ci')),
  at(1024)(G, { q: Q12, roe: Array(12).fill(null), dr: Array(12).fill(null), bv: Array(12).fill(null) }, F('ci'))];
console.log(JSON.stringify(out.concat([{ T12, T10, T7, TO }])));"""


def _old(stk):
    """改前寫法（只換回 3 行程式；說明全文用現行版本），舊格式 bt 的輸出必須和它相同。"""
    return stk.replace(JS_BT3, JS_OLD)


def _js(stk):
    return T63.AT + "\n".join(_grab(APP, n) for n in ("localStore", "fmt", "sgn", "cls", "isNum", "REV_BASE", "epsLow", "noteHTML", "segHTML", "onSeg")) + "\n" + \
        "\n".join(_grab(stk, n) for n in ("qName", "qShort", "renderFin", "renderBs", "renderBt")) + RUN


def check_card(stk=STK):
    o, old = _node(_js(stk)), _node(_js(_old(STK)))
    if o is None or o == "ERR" or old in (None, "ERR"):
        return o is None
    (full, w404, w403, w403d, w403b, t10w, t10n, t7, fh, fhn, ow, ou, badq, baddr, badbv, nulls), D = o[:-1], o[-1]
    if any(r["err"] for r in o[:-1]):
        return False
    box = lambda r: T63._box(r) or ""
    ok = lambda r, k, t, n: (T63.TITLE[k].format(n=n) in box(r) and T63._bars_ok(box(r), k, t[k][-n:], t["q"][-n:])
                             and box(r).endswith("</div>" + T63.NOTE + "</div>"))
    T12, T10, T7, TO = D["T12"], D["T10"], D["T7"], D["TO"]
    return (ok(full, "roe", T12, 12) and ok(w404, "roe", T12, 12) and ok(w403, "roe", T12, 8) and ok(w403d, "dr", T12, 8) and ok(w403b, "bv", T12, 8)
            and ok(t10w, "roe", T10, 10) and ok(t10n, "roe", T10, 8) and ok(t7, "roe", T7, 7)
            and T63.TITLE["fh"].format(n=12) in box(fh) and T63._bars_ok(box(fh), "bv", T12["bv"], Q12) and T63.TITLE["fh"].format(n=8) in box(fhn)
            and T63._bars_ok(box(fhn), "bv", T12["bv"][-8:], Q12[-8:]) and "btSeg" not in box(fh)
            and ow["after"] == old[10]["after"] and ou["after"] == old[11]["after"] and T63._bars_ok(box(ow), "roe", TO["roe"], Q12[-8:])
            and all(r["after"] == r["before"] for r in (badq, baddr, badbv, nulls))
            and all(w not in json.dumps(o, ensure_ascii=False) for w in ("undefined", "NaN", "null%")))


def check_src(stk=STK):
    fn = _grab(stk, "renderBt")
    return (stk.count(JS_BT3) == 1 and JS_BT3 in fn and T63.check_src(stk) and sum("第 75 輪" in l for l in stk.splitlines()) == 1
            and not any(s in JS_BT3 for s in T61.NODE14) and f"const full = '{FULL[:FULL.index('負債比 = ')]}' +" in fn
            and f"'{FULL[FULL.index('「--」：'):]}';" in fn and "const short = '" + T63.SHORT + "';" in fn)


def test_page():
    assert check_card()
    assert check_src()
    assert T63.check_card()                                       # 舊格式（沒有 q）＋clientWidth 量不到：第 63 輪的畫面照舊


# ─── 比較頁（驗收 17～21）──────────────────────────────────────────────
PURE = r"""
const N = (q, bt) => ({ fin: { q: Q8.map(x => [x]) }, bt: { q, ...bt } }), O = (q, bt) => ({ fin: { q: q.map(x => [x]) }, bt });
const Q8 = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603];
const A = [202304, 202401, 202402, 202403].concat(Q8), P = [202304, 202402, 202403, 202404, 202502, 202503, 202504, 202601, 202602, 202603];
const Y = [202203, 202204].concat(A), num = qs => qs.map(q => q % 10000);
console.log(JSON.stringify([
  cmpQtr([N(A, { roe: num(A), dr: num(A) }), N(P, { roe: num(P), dr: num(P) })], 'roe'),
  cmpQtr([N(P, { dr: num(P) }), O([202502, 202503], { roe: [1, 2], dr: [3, 4] })], 'dr'),
  cmpQtr([N(Y, { roe: num(Y) }), { prices: {} }, N(A, { bv: num(A) }), O(A.slice(-3), undefined)], 'roe')]));"""


def _q_want():
    Q8 = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603]
    A, P = [202304, 202401, 202402, 202403] + Q8, [202304, 202402, 202403, 202404, 202502, 202503, 202504, 202601, 202602, 202603]
    Y = [202203, 202204] + A
    num = lambda qs: [q % 10000 for q in qs]
    return [{"Q": A, "v": [num(A), [q % 10000 if q in P else None for q in A]]},
            {"Q": sorted(set(P) | {202502, 202503})[-12:], "v": [[q % 10000 if q in P else None for q in sorted(set(P))],
                                                                  [{202502: 3, 202503: 4}.get(q) for q in sorted(set(P))]]},
            {"Q": Y[-12:], "v": [num(Y[-12:]), [None] * 12, [None] * 12, [None] * 12]}]


def check_cmp(cmp=CMP):
    o = _node("const window = {};\n" + cmp + PURE)
    return (o is None or o == _q_want()) and cmp.count(CMP_C + CMP_F) == 1 and cmp.count(CMP_H) == 1 and "近 8 季" not in cmp \
        and sum("第 75 輪" in l for l in cmp.splitlines()) == 1 and not any(s in CMP_F for s in T61.NODE14)


def test_compare():
    assert check_cmp()


# ─── ?v=、文件、用詞（驗收 22～25、30）─────────────────────────────────────
def check_files(html=HTML):
    v = {f: hashlib.sha1((ROOT / "site" / f).read_bytes()).hexdigest()[:8] for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")}
    return all(f"{f}?v={h}" in html for f, h in v.items()) and html.count("?v=") == 6 and html.count("https://") == 2 \
        and "stock.js?v=049b4b33" not in html and "compare.js?v=4e7e7d19" not in html


def check_docs(readme=README, it=ITER, dbl=DBL):
    rl, il = readme.splitlines(), it.splitlines()
    t74 = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter74.py"))
    r74 = next(i for i, l in enumerate(rl) if l.startswith("- 第 74 輪收集錯誤訊息整理："))
    i74 = next(i for i, l in enumerate(il) if l.startswith("- 第 74 輪（"))
    return (rl[t74 + 1] == README_T and rl[r74 + 1] == README_R and readme.count(README_T) == 1 and readme.count(README_R) == 1 and T63.README_R in rl
            and il[i74 + 1].startswith(ITER_H) and it.count(ITER_17) == 1 and "113Q1" not in it
            and len(DBL_F.findall(dbl)) == 1 and len(DBL_TF.findall(dbl)) == 1 and len(T63.DBL_R.findall(dbl)) == 1 and len(T63.DBL_T.findall(dbl)) == 1
            and "約 21,498 筆" not in dbl and "| 10 | 21,498 |" not in dbl)


def _segs(exp=EXP, stk=STK, cmp=CMP, readme=README, it=ITER, dbl=DBL):
    s = [l for f in (exp, stk, cmp) for l in f.splitlines() if "第 75 輪" in l] + [_grab_py(exp, "bt_stock"), _grab(stk, "renderBt"), _grab(cmp, "cmpQtr"), FULL, CMP_H, *T63.TITLE.values()]
    s += [m.group(0) for m in re.finditer(r"季線最多近 12 季.*", cmp)]
    s += [l for l in readme.splitlines() if l.startswith("- 第 75 輪") or l.startswith("python3 tests/test_iter75.py")]
    s += [l for l in it.splitlines() if l.startswith("- 第 75 輪")] + DBL_F.findall(dbl) + T63.DBL_R.findall(dbl)
    return "\n".join(s)


def check_words(*a):
    return sorted(w for w in WORDS if w in _segs(*a).replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == []
    own = SRC("tests/test_iter75.py").split("# ─── 反證")[0].split("# ─── 逐字")[1]           # 本檔字串（詞表本身與反證以外）
    assert sorted(w for w in WORDS if w in own.replace("借券賣出", "")) == []


# ─── 實際資料（PG 回補、匯出後；驗收 41～46）──────────────────────────────
def test_data():
    D, L = ROOT / "site" / "data" / "stocks", ROOT / "site" / "data" / "latest.json"
    fs = sorted(D.glob("*.json")) if D.exists() and L.exists() else []
    t0 = L.stat().st_mtime - 3600 if fs else 0                     # 同 test_iter63：不在這次匯出的舊檔略過
    xs = [json.loads(f.read_text(encoding="utf-8")) for f in fs if f.stat().st_mtime >= t0]
    if not any("q" in x.get("bt", {}) for x in xs):
        print("  （site/data 還沒有 bt.q，尚未用第 75 輪匯出，略過實際資料）")
        return
    nt, n12, diff8 = 0, 0, []
    for x in xs:
        if "bt" not in x:
            assert "bs" not in x, x["code"]
            continue
        nt, bt, bs = nt + 1, x["bt"], x["bs"]
        qs, last = bt["q"], divmod(bs["q"], 100)
        win = [(last[0] * 4 + last[1] - 1 - i) for i in range(12)]
        assert list(bt) == ["q", *(["roe"] if "roe" in bt else []), *(["dr"] if x["fin"]["t"] == "ci" else []), "bv"] and qs[-1] == bs["q"], x["code"]
        assert all(a < b for a, b in zip(qs, qs[1:])) and all(q // 100 * 4 + q % 100 - 1 in win for q in qs), x["code"]
        for k in list(bt)[1:]:
            assert len(bt[k]) == len(qs) and bt[k][-1] == bs[k], (x["code"], k)
            if len(qs) >= 5 and qs[-5] == qs[-1] - 100:
                assert bt[k][-5] == bs[k + "p"], (x["code"], k)
        n12 += len(qs) == 12
        fq = [r[0] for r in x["fin"]["q"]]
        if len(fq) == 8 and len(qs) >= 8 and fq[-1] == qs[-1] and qs[-8:] != fq:
            diff8.append(x["code"])
        if qs == Q12 and x["code"] == "2330":
            assert bt["roe"][-8:] == [30.3, 31.9, 34.9, 35.3, 35.4, 36.9, 40.6, 42.5] and bt["dr"] == [37.0, 36.7, 36.1, 34.8, 35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9]
        if qs == Q12 and x["code"] == "2881":
            assert bt["bv"] == [54.91, 61.34, 64.15, 61.64, 62.3, 59.88, 53.47, 61.8, 62.96, 65.3, 81.22, 85.91]
    assert nt == sum("bs" in x for x in xs)
    print(f"  有 bt：{nt:,} 檔（= 有 bs）；bt.q 12 季 {n12:,} 檔；最後 8 季和 fin.q 不同 {len(diff8)} 檔 {diff8[:10]}")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    ins = "            qs.insert(0, k[0] * 100 + k[1])\n"
    rows = [
        ("q 拿掉", check_export, EXP, 'return {"q": qs, **bs_trend(', 'return {**bs_trend('),
        ("q 補滿 12 個日曆季", check_export, EXP, "        if k in bal:\n" + ins, "        if True:\n" + ins),
        ("q 改用有損益表的季", check_export, EXP, "        if k in bal:\n", "        if k in cum:\n"),
        ("BT_QUARTERS 改 8", check_export, EXP, "BT_QUARTERS = 12 ", "BT_QUARTERS = 8 "),
        ("q 新到舊", check_export, EXP, ins, "            qs.append(k[0] * 100 + k[1])\n"),
        ("起點不是最新一季", check_export, EXP, "k, qs = max(cum), []", "k, qs = prev_quarter(*max(cum)), []"),
        ("非一般業也輸出 dr", check_export, EXP, 'for r in rows]} if tbl == "ci" else {}),', 'for r in rows]}),'),
        ("組裝行退回 fin.q 季別", check_wiring, EXP, 'bt_stock(fin[code], bal[code], fb["t"])}', 'bs_trend(fin[code], bal[code], fb["t"], [r[0] for r in fb["q"]])}'),
        ("組裝行業別寫死 ci", check_wiring, EXP, 'bal[code], fb["t"])} if', 'bal[code], "ci")} if'),
        ("bt 不限有 bs 的檔", check_wiring, EXP, 'fb["t"])} if code in bs_all else {})', 'fb["t"])} if fb else {})'),
        ("BT_QUARTERS 換位置", check_wiring, EXP, PY_FQ + PY_BQ, PY_BQ + PY_FQ),
        ("門檻改 <= 404", check_card, STK, "bw < 404", "bw <= 404"),
        ("門檻改 < 403", check_card, STK, "bw < 404", "bw < 403"),
        ("條件拿掉 T.q.length > 8", check_src, STK, "T.q && T.q.length > 8 && bw", "T.q && bw"),
        ("取最早 8 季", check_card, STK, "T[k].slice(-8)", "T[k].slice(0, 8)"),
        ("只切 q", check_card, STK, "T = Object.fromEntries(Object.keys(T).map(k => [k, T[k].slice(-8)]));", "T = { ...T, q: T.q.slice(-8) };"),
        ("const Q 退回 F.q", check_card, STK, "const Q = T.q ? T.q.map(k => [k]) : F.q,", "const Q = F.q,"),
        ("舊格式也走 q（沒有 q 時出錯）", check_card, STK, "if (T.q && T.q.length > 8", "if (T.q.length > 8"),
        ("寬度量錯元素", check_card, STK, "const bw = ($('#finBox > .metrics.bs') || {}).clientWidth;", "const bw = ($('#finBox') || {}).clientWidth;"),
        ("說明全文改字", check_src, STK, "畫面寬度不足時只畫最近 8 季", "畫面寬度不足時只畫 8 季"),
        ("說明收錄起點改字", check_card, STK, "資產負債表從 2022 年第 4 季起收錄", "資產負債表從 2023 年第 4 季起收錄"),
        ("noteHTML 改字面", check_src, STK, "${noteHTML(short, full)}</div></div>`", "${noteHTML('x', full)}</div></div>`"),
        ("cmpQtr 只用 fin.q", check_cmp, CMP, "const qs = x => x.bt.q || x.fin.q.map(r => r[0]);", "const qs = x => x.fin.q.map(r => r[0]);"),
        ("cmpQtr 仍取 8 季", check_cmp, CMP, ".slice(-12);", ".slice(-8);"),
        ("cmpQtr 依位置取值", check_cmp, CMP, "qs(x).indexOf(q)", "Q.indexOf(q) - Q.length + qs(x).length"),
        ("比較頁說明仍寫近 8 季", check_cmp, CMP, "季線最多近 12 季，", "季線最多近 8 季，"),
        ("stock.js ?v= 沒更新", check_files, HTML, "stock.js?v=", "stock.js?v=0"),
        ("compare.js ?v= 沒更新", check_files, HTML, "compare.js?v=", "compare.js?v=0"),
        ("README 測試行改位置", check_docs, README, README_T + "\n", ""),
        ("README 說明行改字", check_docs, README, "手機寬畫近 8 季", "手機寬畫 8 季"),
        ("113Q1 沒改", lambda s: check_docs(README, s), ITER, ITER_17, ITER_17.replace("112Q1", "113Q1")),
        ("第 75 輪行不在第 74 輪之後", lambda s: check_docs(README, s), ITER, "\n" + ITER_H, "\n- x" + ITER_H),
        ("dblayout 季報範圍沒改", lambda s: check_docs(README, ITER, s), DBL, "（2023 Q1～2026 Q3；2023 年是第 75 輪回補）", ""),
        ("dblayout 資產負債表範圍沒改", lambda s: check_docs(README, ITER, s), DBL, "2022 Q4～2026 Q3；", "2023 Q4～2026 Q3；"),
        ("用詞（清單中的任一詞）", lambda s: check_words(EXP, s) == [], STK, "畫面寬度不足時", f"畫面寬度不足時{sorted(WORDS)[0]}"),
        ("用詞（單字詞）", lambda s: check_words(EXP, STK, s) == [], CMP, "（第 75 輪：季別用 bt.q", f"（第 75 輪：{min(w for w in WORDS if len(w) == 1)}季別用 bt.q"),
    ]
    for name, check, src, old, new in rows:
        bad = _mut(src, old, new)
        try:
            ok = check(bad) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
