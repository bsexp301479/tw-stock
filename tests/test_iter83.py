"""第 83 輪（不連網、不連資料庫）：單季 EPS 換成最新股數（F82-1）、殖利率含配股（F82-2）、近一年現金股利合計（F82-9）。
匯出函式用合成資料執行，畫面取出 app.js、stock.js 的函式或片段在 node 執行；改前程式由現行原始碼把本輪的字串換回去重建。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗；不靠版號與整檔雜湊。
實際資料只檢查規則，不寫死檔數與日期，匯出前後都適用。

  python3 tests/test_iter83.py
"""
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, STK, APP, HTML, README, ITER = (SRC(p) for p in ("twstock/export.py", "site/stock.js", "site/app.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, _grab_py = T56._grab, T56._node, T52._mut, T52._grab_py
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
VER = {"export.py": ("a430983d", "57bcce99"), "app.js": ("6f3d79d9", "1d155a44"), "stock.js": ("3ca867be", "bd584331")}   # 改前、本輪

# ─── 逐字（02-pm.md 二之一）：(改後, 改前)，每個改後字串在檔案內正好 1 次 ─────────────────
CONST = 'EPS_ADJ_MIN, EPS_EV_DAYS, EPS_SIGN_TOL = 0.03, 100, Decimal("0.02")   # 第 83 輪 F82-1：股數變動未滿 3% 不換算；減資、面額變更最晚到申報截止後幾天；捨入造成的正負相反（元）不算\n'
HEAD = "# ─── 第 83 輪 F82-1：每股盈餘換成最新股數（配股、面額變更、彌補虧損減資會回頭改算以前各季的 EPS，累計相減前要先換成同一個股數）───\n"
WIRE = ("        if code in fin:\n"
        "            fin[code], eadj = eps_rebase(fin[code], (bal or {}).get(code, {}), eps_old(events.get(code, []), d_[0], ev))   # 第 83 輪 F82-1：以下的季報 EPS 都用換算後的值\n")
ADJ, DYK = ', **({"adj": eadj} if eadj else {})}}', ' "dyk": dy_mark(ev, latest_date),   # 第 83 輪 F82-2'
R_EXP = [(CONST, ""), (HEAD + _grab_py(EXP, "eps_jump") + _grab_py(EXP, "eps_old") + _grab_py(EXP, "eps_rebase").split("# ─── 第 10 輪")[0], ""), (_grab_py(EXP, "dy_mark"), ""), (WIRE, ""), (ADJ, "}}"), (DYK, ""), ('"cap", "dyk", ', '"cap", ')]
FOOT = "    (by === 'dy' ? '官方殖利率把配股用面額折成股利一起算，近一年有配股的標「含配股」；近一年股本變動 10% 以上的，每股股利和現在的股價不是同一個股數，不列入。' : '') +\n"
COL = """(v, x) => fmt(v, 2) + '%' + (x.dyk ? `<span class="sub2">${x.dyk === 2 ? '股本變動' : '含配股'}</span>` : '') + (x.dy1 != null ? `<span class="sub2" title="近 365 天除息的現金股利合計 ÷ 收盤">近一年 ${fmt(x.dy1, 2)}%</span>` : '') + (x.dyo ? '<span class="sub2">股利高於EPS</span>' : '')],   // 第 83 輪 F82-2\n """
R_APP = [(FOOT, ""), (COL, "spct],"), (" && x.cap !== 1 && x.dyk !== 2,", " && x.cap !== 1,"), (" && (!st.xc || x.dyk !== 2)", "")]
CARD = "fund.dy > 0 && dyMk ? dyMk : valSub('dy', fund.dy)"
SUM = "  if (dvh && !E && data.dv) dvh.parentElement.insertAdjacentHTML('afterend', dvSumHTML(data.dv, data.ev, P.c.filter(isNum).at(-1)));   // 第 83 輪 F82-9\n"
CALL = "  if (tab === 'fund' && F && F.adj) renderAdj(F, data.bs, pn);                            // 第 83 輪 F82-1\n"


def _cut(src, a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]


R_STK = [(_cut(STK, "// 第 83 輪 F82-2、F82-9", "// 第 40 輪 F40-3：股利卡"), ""), (_cut(STK, "// ─── 第 83 輪 F82-1：季報卡", "// ─── 第 63 輪 F63-3"), ""), (CARD, "valSub('dy', fund.dy)"), (SUM, ""), (CALL, "")]
README_T = "python3 tests/test_iter83.py                     # 第 83 輪測試（單季 EPS 換成最新股數、殖利率含配股、近一年現金股利合計）"


def check_src():
    """驗收 6、26（前半）、35：本輪字串換回去就是改前檔案；只在檔案等於本輪版本時比對雜湊。"""
    ok = True
    for f, src, rep in (("export.py", EXP, R_EXP), ("app.js", APP, R_APP), ("stock.js", STK, R_STK)):
        old = src
        for new, was in rep:
            assert old.count(new) == 1, (f, new[:60])
            old = old.replace(new, was)
        ok = ok and (SHA(src) != VER[f][1] or SHA(old) == VER[f][0])
    return ok


# ─── 換算（驗收 7～20、22）：合成資料。A = 100 萬千股，淨利千元 ─────────────────────
A = 1_000_000


def _ns(src):
    ns = dict(vars(export))
    exec(re.search(r"^EPS_ADJ_MIN, .*$", src, re.M).group(0), ns)
    for n in ("eps_jump", "eps_rebase", "dy_mark"):
        exec(_grab_py(src, n), ns)
    return ns


def _mk(rows, sh):
    """rows：季 → (累計淨利, 特別股股利一類的扣除, 加權股數)；sh：季 → 季底股數（每股淨值 20 元）。單位都是 A。"""
    return ({k: (9 * A * k[1], 3 * A * k[1], A * k[1], round(n * A), Decimal(str(round((n - d) / w, 2)))) for k, (n, d, w) in rows.items()},
            {k: (9 * A, A, round(s * A * 20), round(s * A * 20), Decimal("20.00")) for k, s in sh.items()})


def _e(d, m, t="權息", k="s"):
    return {"d": d, "t": t, "p": 100 * m, "r": 100.0, **({"k": k} if k else {})}


Q = lambda q, y=2026: (y, q)
BASE = {Q(1): (3, 0, 1), Q(2): (6.5, 1, 1.06), Q(3): (9.7, 1, 1.06)}                     # 特別股股利集中在第 2 季
S6 = {Q(1): 1, Q(2): 1, Q(3): 1.06}
RE = [_e("2026-07-15", 1.08)]
two = lambda w2, n1=3, n2=6.5: {Q(1): (n1, 0, 1), Q(2): (n2, 0, w2)}                      # 只有兩季、沒有扣除
Y25 = {Q(1, 2025): (3, 0, 1), Q(2, 2025): (6.5, 0, 1.2), Q(3, 2025): (9.7, 0, 1.2)}
CASES = [   # 名稱、累計、季底股數、事件、預期 adj
    ("沒有變動", {Q(1): (3, 0, 1), Q(2): (6.5, 0, 1), Q(3): (9.7, 0, 1)}, {Q(1): 1, Q(2): 1, Q(3): 1}, [], []),
    ("配股 1:2", two(2), {}, [_e("2026-05-10", 2, "權")], [[202602, 2.0]]),
    ("上櫃面額變更 1:10", two(10, 30, 65), {}, [_e("2026-08-01", 10, "調", None)], [[202602, 10.0]]),
    ("虧損公司減資 0.5", two(.5, -3, -6.5), {}, [_e("2026-05-10", .5, "減", None)], [[202602, .5]]),
    ("季底後、申報前除權", {Q(1): (3, 0, 1), Q(2): (6.5, 0, 1.1), Q(3): (9.7, 0, 1.1)}, {Q(1): 1, Q(2): 1, Q(3): 1.1}, [_e("2026-07-10", 1.1, "權")], [[202602, 1.1]]),
    ("權息含現金：用 r", two(1.06), {}, [_e("2026-07-15", 1.09)], [[202602, 1.06]]),
    ("sc 也用 r", two(1.06), {}, [_e("2026-07-15", 1.09, "權", "sc")], [[202602, 1.06]]),
    ("特別股股利＋配股 6%", BASE, S6, RE, [[202602, 1.06]]),
    ("同上、還沒有下一季", {k: v for k, v in BASE.items() if k[1] < 3}, {Q(1): 1, Q(2): 1}, RE, []),
    ("下一季財報還沒有、資產負債表先有", {k: v for k, v in BASE.items() if k[1] < 3}, S6, RE, []),
    ("只有特別股股利、沒有配股", BASE, {**S6, Q(3): 1}, RE, []),
    ("特別股股利、沒有事件", BASE, S6, [], []),
    ("特別股股利、同時配股又增資", BASE, S6, [_e("2026-07-15", 1.08, k="sc")], []),
    ("特別股股利、只有現金增資", BASE, S6, [_e("2026-07-15", 1.08, "權", "c")], []),
    ("下一季股數比超過 m", BASE, {**S6, Q(3): 1.12}, RE, []),
    ("下一季股數比超過 m、仍未滿 10%", BASE, {**S6, Q(3): 1.095}, RE, []),
    ("下一季股數比未滿 3%", BASE, {**S6, Q(3): 1.025}, RE, []),
    ("現金增資 r 剛好等於 m", two(1.2), {}, [_e("2026-04-01", 1.2, "權", "c")], []),
    ("現金減資按天數加權", {Q(1): (3, 0, 1), Q(2): (6.5, 0, .9)}, {Q(1): 1, Q(2): .8}, [_e("2026-05-15", .8, "減", None)], []),
    ("季底後現金增資 20%、當季 r 不動", {Q(1, 2025): (3, 0, 1), Q(2, 2025): (6.5, 0, 1), Q(3, 2025): (9.7, 0, 1.06)}, {Q(1, 2025): 1, Q(2, 2025): 1, Q(3, 2025): 1.2}, [], []),
    ("沒有事件、本季季底股數比吻合", {Q(2, 2025): (5, 0, 1), Q(3, 2025): (7.5, 0, 1.2)}, {Q(2, 2025): 1, Q(3, 2025): 1.2}, [], [[202503, 1.2]]),
    ("季底 1.6 倍、加權 1.2 倍", {Q(2, 2025): (5, 0, 1), Q(3, 2025): (7.5, 0, 1.2)}, {Q(2, 2025): 1, Q(3, 2025): 1.6}, [], []),
    ("跨年度 40%", {Q(4, 2024): (9, 0, 1), Q(1, 2025): (3, 0, 1.4)}, {Q(4, 2024): 1, Q(1, 2025): 1.4}, [], []),
    ("跨年度 60%", {Q(4, 2024): (9, 0, 1), Q(1, 2025): (3, 0, 1.6)}, {Q(4, 2024): 1, Q(1, 2025): 1.6}, [], [[202501, 1.6]]),
    ("季底後配股 20%、沒有事件", Y25, {Q(1, 2025): 1, Q(2, 2025): 1, Q(3, 2025): 1.2}, [], [[202502, 1.2]]),
    ("第 4 季改算、次年第 1 季登記", {Q(3, 2024): (6.5, 0, 1), Q(4, 2024): (9, 0, 1.2), Q(1, 2025): (3, 0, 1.2)}, {Q(3, 2024): 1, Q(4, 2024): 1, Q(1, 2025): 1.2}, [], [[202404, 1.2]]),
    ("第 3 季才改算、r 看得出來", {Q(1): (3, 0, 1), Q(2): (6.5, 1, 1), Q(3): (9.7, 1.5, 1.06)}, S6, [_e("2026-08-20", 1.08)], [[202603, 1.06]]),
    ("第 3 季才改算、被扣除額蓋住", {Q(1): (3, 0, 1), Q(2): (6.5, 1, 1), Q(3): (9.7, 1, 1.06)}, S6, [_e("2026-08-20", 1.08)], [[202602, 1.06]]),
    ("同一次登記兩季都像", {Q(2, 2025): (5, 0, 1), Q(3, 2025): (7.5, 0, 1.1), Q(4, 2025): (10, 0, 1.21)}, {Q(2, 2025): 1, Q(3, 2025): 1, Q(4, 2025): 1.1}, [], [[202504, 1.1]]),
    ("沒有依據又正負相反", {Q(4, 2025): (9, 0, 1), Q(1): (3, 0, 1), Q(2): (6.5, 0, 3), Q(3): (9.7, 0, 3)}, {}, [], [[202602, None]]),
    ("正負相反在 0.02 元", {Q(1): (3, 0, 1), Q(2): (3.01, .03, 1)}, {}, [], []),
    ("正負相反超過 0.02 元", {Q(1): (3, 0, 1), Q(2): (3.01, .04, 1)}, {}, [], [[202602, None]]),
    ("不顯示之後、更早的不再換算", {Q(1, 2025): (3, 0, 1), Q(2, 2025): (6.5, 0, 2), Q(3, 2025): (9.7, 0, 2), Q(4, 2025): (13, 0, 2), Q(1): (3, 0, 2), Q(2): (6.5, 0, 6)}, {}, [_e("2025-05-10", 2, "權")], [[202602, None]]),
    ("兩次變動", {Q(3, 2025): (9, 0, 1), Q(4, 2025): (12, 0, 2), Q(1): (3, 0, 2), Q(2): (6, 0, 2), Q(3): (9, 0, 2.4)}, {}, [_e("2025-11-10", 2, "權"), _e("2026-09-10", 1.2, "權")], [[202504, 2.0], [202603, 1.2]]),
    ("只有 1 季", {Q(1): (3, 0, 1)}, {Q(1): 1}, RE, []),
    ("變動 2.9%", two(1.029, 300, 650), {}, [_e("2026-05-10", 1.029, "權")], []),
    ("變動 3.1%", two(1.031, 300, 650), {}, [_e("2026-05-10", 1.031, "權")], [[202602, 1.03]]),
    ("EPS 接近 0：捨入誤差太大", two(1.2, .03, .06), {}, [_e("2026-05-10", 1.2, "權")], []),
    ("EPS 接近 0、面額變更：用季底股數驗證", {Q(4, 2025): (-.62, 0, 1), Q(1): (-.1, 0, 10)}, {Q(4, 2025): 1, Q(1): 10}, [_e("2026-04-20", 10, "面", None)], [[202601, 10.0]]),
    ("EPS 接近 0、面額變更：季底股數不吻合", {Q(4, 2025): (-.62, 0, 1), Q(1): (-.1, 0, 10)}, {Q(4, 2025): 1, Q(1): 5}, [_e("2026-04-20", 10, "面", None)], []),
    ("面額變更、淨值已換而 EPS 還沒換", {Q(4, 2025): (-6.2, 0, 1), Q(1): (-7, 0, 2)}, {Q(4, 2025): 1, Q(1): 10}, [_e("2026-04-20", 10, "面", None)], []),
    ("EPS 接近 0：權息", two(1.2, .03, .06), {}, [_e("2026-05-10", 1.3)], []),
    ("r 和純配股的 m 不吻合", two(1.2), {}, [_e("2026-05-10", 1.3, "權")], []),
    *[(f"除權日 {d}", two(1.2), {}, [_e(d, 1.2, "權")], [[202602, 1.2]] if ok else []) for d, ok in (("2026-03-31", 0), ("2026-04-01", 1), ("2026-08-31", 1), ("2026-09-01", 0))],
    *[(f"減資日 {d}", two(.5), {}, [_e(d, .5, "減", None)], [[202602, .5]] if ok else []) for d, ok in (("2026-03-31", 0), ("2026-12-09", 1), ("2026-12-10", 0))],
]


def _singles(cum):
    return {k: export.fin_single(cum, *k)[3:] for k in cum}


def check_cases(src=EXP, out=False):
    f, bad = _ns(src)["eps_rebase"], []
    for name, rows, sh, ev, want in CASES:
        cum, bal = _mk(rows, sh)
        keep = dict(cum)
        new, adj = f(cum, bal, ev)
        ks, k1 = sorted(cum), max(cum)
        ok = adj == want and cum == keep and sorted(new) == ks and new[k1] == cum[k1] and all(new[k][:4] == cum[k][:4] for k in ks) and (bool(adj) or new == cum)
        # 之前各季 = 原值 ÷（之後各次倍數相乘）；不顯示那一季之前都是 None
        cut = max((a[0] for a in want if a[1] is None), default=0)
        for k in ks:
            m, q = 1.0, k[0] * 100 + k[1]
            for a in want:
                m *= a[1] if a[1] and a[0] > q else 1
            e = new[k][4]
            ok = ok and ((e is None) if q < cut else e is not None and abs(float(e) - float(cum[k][4]) / m) <= abs(float(cum[k][4])) / m * .005 + 1e-9)
        if not ok:
            bad.append((name, adj))
    if out and bad:
        print(bad)
    return not bad


def check_single(src=EXP):
    """驗收 8：換算後的單季 EPS = 單季淨利 ÷ 新股數（三種變動）；驗收 18：倍數相乘。"""
    f, by = _ns(src)["eps_rebase"], {c[0]: c for c in CASES}
    for name, w in (("配股 1:2", 2), ("上櫃面額變更 1:10", 10), ("虧損公司減資 0.5", .5)):
        _, rows, sh, ev, _ = by[name]
        n = f(*_mk(rows, sh), ev)[0]
        s = export.fin_single(n, 2026, 2)
        if round(float(s[4]), 2) != round(s[3] / A / w, 2):
            return False
    _, rows, sh, ev, _ = by["兩次變動"]
    return [round(float(v[4]), 4) for _, v in sorted(f(*_mk(rows, sh), ev)[0].items())] == [3.75, 5.0, 1.25, 2.5, 3.75]


def check_holes(src=EXP):
    """驗收 19：淨利或 EPS 缺、為 0、正負不同（上一季、本季、下一季），資產負債表缺：不出錯、不換算。"""
    f = _ns(src)["eps_rebase"]
    for rows, sh, ev, ks in ((BASE, S6, RE, (1, 2, 3)), (two(2), {}, [_e("2026-05-10", 2, "權")], (1, 2))):
        for q in ks:
            for n, e in ((None, None), (None, Decimal("1")), (A, None), (0, Decimal("0")), (A, Decimal("0.00")), (-A, Decimal("3"))):
                cum, bal = _mk(rows, sh)
                cum[Q(q)] = (*cum[Q(q)][:3], n, e)
                if any(m for _, m in f(cum, bal, ev)[1]):
                    return False
    cum, bal = _mk(BASE, S6)
    hole = [{}, {Q(1): bal[Q(1)]}, {k: (*v[:4], None) for k, v in bal.items()}, {k: (*v[:2], None, None, v[4]) for k, v in bal.items()}, {k: (*v[:4], Decimal("0")) for k, v in bal.items()}]
    return all(f(cum, b, RE) == (cum, []) for b in hole) and f({}, {}, []) == ({}, [])


def check_down(src=EXP):
    """驗收 21、22：後面的函式拿到換算後的值；「轉盈」改成年增；ROE、負債比、每股淨值不變。"""
    cum, bal = _mk({Q(1, 2025): (3, 0, 1), Q(2, 2025): (6, 0, 1), Q(3, 2025): (9, 0, 4), Q(4, 2025): (12, 0, 4), Q(1): (4, 0, 4), Q(2): (9, 0, 4), Q(3): (15, 0, 4)}, {Q(3, 2025): 4, Q(3): 4})
    new, adj = _ns(src)["eps_rebase"](cum, bal, [_e("2025-08-10", 4, "面", None)])
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(30)]
    hl = lambda c: [h[0] for h in export.highlight_eps(c, (date(2026, 11, 14), datetime(2026, 11, 14)), Q(3), days)]
    a, b, sa, sb = export.fin_screen(cum), export.fin_screen(new), export.fin_stock(cum, "ci", None), export.fin_stock(new, "ci", None)
    return (adj == [[202503, 4.0]] and export.fin_base(cum) == -3.75 and export.fin_base(new) == .75 and (a["ey"], b["ey"]) == (None, 100.0) and (a["eh"], b["eh"]) == (4, 6)
            and (hl(cum), hl(new)) == (["et"], ["eg"]) and sa["e4p"] == sb["e4p"] and [r[3:6] for r in sa["q"]] == [r[3:6] for r in sb["q"]] and sa["nm"] == sb["nm"]
            and export.bs_stock(cum, bal, "ci") == export.bs_stock(new, bal, "ci") is not None and export.bt_stock(cum, bal, "ci") == export.bt_stock(new, bal, "ci"))


def check_wire(src=EXP):
    """驗收 21、24：export() 的接線取出來執行；有換算才有 adj；dyk 緊接 cap。"""
    part = _cut(src, '            **({"fin": {**fb, "c"', '            **({"bs": bs_all[code]}')
    wire = re.search(r"^        if code in fin:\n            fin\[code\], eadj = .*\n", src, re.M)
    if not wire:
        return False
    ns, ev, got = _ns(src), [_e("2026-05-10", 2, "權")], []
    for bal, e in (({"X": {}}, ev), (None, ev), (None, [])):
        ns.update(fin={"X": _mk(two(2), {})[0]}, fin_meta={"X": ("ci", None)}, code="X", bal=bal, ev=e, events={}, d_=[__import__("datetime").date(2025, 10, 30)])
        exec(wire.group(0).replace("\n            ", "\n    ").strip(), ns)
        x = eval("{" + part.strip() + "}", ns)["fin"]
        got.append((x.get("adj", "無"), x["q"][0][1]))
    ns.update(fin={}, code="Y")
    exec(wire.group(0).replace("\n            ", "\n    ").strip(), ns)
    keys, w = re.search(r"^SCREEN_KEYS = \((.*?)\)$", src, re.M | re.S).group(1), src.index(wire.group(0))
    at = [src.index(s, w) for s in ("        sj = {", "highlight_eps(fin.get(code", "**fin_screen(fin.get(code))", '"eb": fin_base(fin.get(code))')]
    return (got == [([[202602, 2.0]], 1.5), ([[202602, 2.0]], 1.5), ("無", 3.0)] and eval("{" + part.strip() + "}", ns) == {} and '"cap", "dyk", "mb"' in keys and len(at) == 4
            and '"cap": int(cap is not None), "dyk": dy_mark(ev, latest_date),' in src)


def check_mark(src=EXP):
    """驗收 23。"""
    f, t = _ns(src)["dy_mark"], date(2026, 12, 14)
    ago = lambda n: str(t - timedelta(days=n))
    rows = [([], None), ([_e(ago(9), 1.2, "息", None)], None), ([_e(ago(9), 1.05, "權")], 1), ([_e(ago(9), 1.05, "權", "sc")], 1), ([_e(ago(9), 1.05, "權", "c")], None),
            ([_e(ago(9), 1.25, "權")], 2), ([_e(ago(300), 1.25)], 2), ([_e(ago(365), 10, "面", None)], 2), ([_e(ago(366), 10, "面", None)], None), ([_e(ago(9), .5, "減", None)], 2),
            ([{"d": ago(9), "t": "權", "p": 100.0, "r": 90.0, "k": "s"}], 2), ([{"d": ago(9), "t": "權", "p": 100.0, "r": 90.5, "k": "s"}], 1), ([_e(ago(9), 1.05, "權"), _e(ago(5), 1.25, "權")], 2)]
    return all(f(ev, t) == w for ev, w in rows)


def test_export():
    assert check_src()
    assert check_cases(out=True) and check_single() and check_holes()
    assert check_down()
    assert check_wire() and check_mark()


# ─── 畫面：季報卡說明（驗收 25、26）────────────────────────────────────────
T_M, T_N = "（配股、面額變更或減資）：之前各季 EPS 已換成最新股數，和公司當時公告的數字不同", "的單季 EPS 和淨利正負相反（可能是股數變動），這一季與之前各季的 EPS 不顯示"
T_B = "每股淨值沒有換算，不能直接和去年同季比較"
ADJS = [   # adj、去年同季每股淨值、預期
    ([[202603, 2.98]], None, "2026 Q3 起股數變為 2.98 倍" + T_M),
    ([[202603, 2.98]], 12.3, "2026 Q3 起股數變為 2.98 倍" + T_M + "；" + T_B),
    ([[202504, 2.0], [202603, 1.2]], None, "2025 Q4 起股數變為 2.00 倍；2026 Q3 起股數變為 1.20 倍" + T_M),
    ([[202503, None]], 12.3, "2025 Q3 " + T_N),
    ([[202503, None], [202603, .547]], 12.3, "2026 Q3 起股數變為 0.55 倍" + T_M + "；2025 Q3 " + T_N + "；" + T_B),
    ([[202504, 2.0]], 12.3, "2025 Q4 起股數變為 2.00 倍" + T_M + "；" + T_B),
    ([[202403, 1.2], [202503, 4.0]], 12.3, "2025 Q3 起股數變為 4.00 倍" + T_M),
    ([[202403, 1.2]], 12.3, None), ([[202304, None]], 12.3, None)]


def check_adj(stk=STK):
    call = "".join(l + "\n" for l in stk.splitlines() if "renderAdj(F, data.bs, pn)" in l)
    o = _node(T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "isNum")) + "\n" + "\n".join(_grab(stk, n) for n in ("qName", "renderAdj")) + r"""
let got; const pn = ''; const mk = i => ({ insertAdjacentHTML: (w, h) => { got.push([i, w, h]); } }), document = { querySelectorAll: s => s === '#finBox .fin-bars' ? [mk(0), mk(1)] : [] };
const q = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603].map(k => [k, 1]), run = (tab, F, data) => { got = []; """ + call + r""" return got; };
const R = """ + json.dumps([a[:2] for a in ADJS]) + r""".map(([adj, bvp]) => run('fund', { q, adj }, { bs: { q: 202603, bvp } }));
console.log(JSON.stringify([R, run('fund', { q }, {}), run('chip', { q, adj: [[202603, 2]] }, {}), run('fund', null, {}), run('fund', { q, adj: [[202603, 2]] }, {}).length]));""")
    if o in (None, "ERR"):
        return o is None
    want = [[[1, "afterend", f'<div class="small val-note">{t}</div>']] if t else [] for _, _, t in ADJS]
    return o == [want, [], [], [], 1]


# ─── 畫面：殖利率（驗收 27～31）─────────────────────────────────────────────
def check_dy(app=APP):
    foot = _cut(app, "  if (!foot) foot = '金額 = ", "  $('#view').innerHTML = `<section class=\"sec\">\n      <div class=\"sec-h\">${modeSeg('rank')}")
    cond = [l for l in _grab(app, "SCREEN_CONDS").splitlines() if re.match(r"  \{ id: '(dy|pe|pb)'", l)]
    col = next(l for l in _grab(app, "SCR_COLS").splitlines() if "dy: ['殖利率'" in l).split("   //")[0]
    o = _node("\n".join(_grab(app, n) for n in ("fmt", "sgn", "isNum", "spct", "valGuard")) + "\nconst revMonth = () => 0, MARGIN_BASE = 1, DV_NOTE = '', DY1_NOTE = '', CORE_NOTE = '', DT_RANK_NOTE = () => '';\n" + _grab(app, "RANK_FILTER")
              + "\nconst C = [\n" + "\n".join(cond) + "\n], COLS = {\n" + col + "\n};\n" + r"""
const X = [2, 1, null, undefined].map(dyk => ({ dy: 6, pe: 10, pb: 1, pbp: 1, cap: 0, ...(dyk === undefined ? {} : { dyk }) })), ft = by => { let foot; const S = null, src = 'v'; """ + foot + r""" return foot; };
const on = { xc: true }, off = { xc: false }, at = id => C.find(c => c.id === id), f = (id, st, x) => !!at(id).f(x, at(id).def, st);
console.log(JSON.stringify({ rk: X.map(RANK_FILTER.dy), pe: X.map(RANK_FILTER.pe), cap: RANK_FILTER.dy({ dy: 6, pe: 10, cap: 1 }), loss: RANK_FILTER.dy({ dy: 6, pe: null }),
  on: X.map(x => f('dy', on, x)), off: X.map(x => f('dy', off, x)), lo: f('dy', on, { dy: 1 }), c90: f('dy', on, { dy: 6, cap: 1 }), same: C.filter(c => c.id !== 'dy').map(c => new Set(X.map(x => f(c.id, on, x))).size), n: C.length,
  col: X.map(x => COLS.dy[2](COLS.dy[1](x), x)), ft: ['dy', 'pe', 'ry', 'dv', 'p+', 'dtr'].map(ft) }));""")
    if o in (None, "ERR"):
        return o is None
    s = FOOT.split("'")[3]
    sub = lambda t: f'6.00%<span class="sub2">{t}</span>'
    return (o["rk"] == [False, True, True, True] and o["pe"] == [True] * 4 and not o["cap"] and not o["loss"] and o["on"] == o["rk"] and o["off"] == [True] * 4 and not o["lo"] and not o["c90"]
            and o["n"] >= 2 and set(o["same"]) == {1} and o["col"] == [sub("股本變動"), sub("含配股"), "6.00%", "6.00%"] and o["ft"][0].count(s) == 1 and not any(s in x for x in o["ft"][1:])
            and s == "官方殖利率把配股用面額折成股利一起算，近一年有配股的標「含配股」；近一年股本變動 10% 以上的，每股股利和現在的股價不是同一個股數，不列入。")


DV_JS = "const App = { latest: { date: '2026-12-14' } }, D = (d, c, t = '息', k) => ({ d, t, c, ...(k ? { k } : {}) });\n"


def check_card(stk=STK):
    """驗收 31：基本面殖利率小卡；註記由 loadStock 算好（第 130 輪）。"""
    line = next(l for l in stk.splitlines() if l.startswith("         ['殖利率', fund.dy != null ? fmt(fund.dy, 2) + '%'"))
    cell = line.strip().split("]])}")[0] + "]"
    o = _node(_grab(APP, "fmt") + "\n" + DV_JS + _grab(stk, "dvYear") + r"""
const fundSub = () => 'F', valSub = (k, v) => 'V' + k, subs = (...a) => a.join('|'), f = (dy, dyk) => { const fund = { dy }, dyMk = dyk; return """ + cell + r"""; };
const s = '含配股'; console.log(JSON.stringify([f(5, s), f(5, '股本變動'), f(0, s), f(null, s), f(5, undefined)].map(x => x[3])));""")
    return o is None or (o == ["F|含配股", "F|股本變動", "F|Vdy", "F|Vdy", "F|Vdy"] and stk.count("dvYear(") == 3)


SUMS = [   # 除權息、股本事件、收盤、預期
    ("[D('2025-03-18', 9), D('2025-12-11', 9), D('2025-12-14', 9), D('2025-12-15', 6), D('2026-03-17', 6.000035), D('2026-06-11', 7.000001), D('2026-09-16', 7.000035)]", "[{ d: '2025-12-15', t: '息' }]", "2015", "近一年現金股利合計 <b>26</b> 元（4 次），以收盤計算 1.29%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）"),
    ("[D('2026-07-10', 144.3915, '權息', 'sc')]", "[{ d: '2026-07-10', t: '權息', k: 'sc' }]", "1500", "近一年現金股利合計 <b>144.3915</b> 元（1 次）；期間有配股或其他股本變動，每股基準不同，不計算比率"),
    ("[D('2026-07-10', 1)]", "[{ d: '2026-05-10', t: '減' }]", "50", "近一年現金股利合計 <b>1</b> 元（1 次）；期間有配股或其他股本變動，每股基準不同，不計算比率"),
    ("[D('2026-07-10', 1)]", "[{ d: '2026-05-10', t: '權', k: 'c' }]", "50", "近一年現金股利合計 <b>1</b> 元（1 次），以收盤計算 2.00%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）"),
    ("[D('2026-07-10', 1)]", "[{ d: '2025-05-10', t: '減' }]", "50", "近一年現金股利合計 <b>1</b> 元（1 次），以收盤計算 2.00%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）"),
    ("[D('2026-07-10', 1), D('2026-08-10', null, '權', 's')]", "undefined", "undefined", "近一年現金股利合計 <b>1</b> 元（1 次）"),
    ("[D('2026-07-10', 1), D('2026-08-10', null, '權息', 's')]", "[]", "50", "近一年有除權息的官方表沒有拆開現金與配股，不計算現金股利合計"),
    ("[D('2026-04-29', 1.90885)]", "[]", "50", "近一年現金股利合計 <b>1.9089</b> 元（1 次），以收盤計算 3.82%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）"),
    ("[D('2025-12-14', 1)]", "[]", "50", None), ("[]", "[]", "50", None), ("[D('2026-08-10', null, '權', 's')]", "[]", "50", None)]


def check_sum(stk=STK):
    a = stk.index("  const dvh = ")
    lines = [l for l in stk[a:stk.index("  const pfh = ", a)].splitlines() if l.startswith("  if (dvh")]
    o = _node(T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "isNum")) + "\n" + DV_JS + "\n".join(_grab(stk, n) for n in ("dfmt", "dvYear", "dvSumHTML")) + r"""
const esc = s => s, nxText = n => n, code = '2330', put = (E, data) => { const out = [], side = [], P = { c: [40, 50, null] }, dvh = { insertAdjacentHTML: (w, h) => side.push(h), parentElement: { insertAdjacentHTML: (w, h) => { if (w === 'afterend' && h) out.unshift(h); } } };
""" + "\n".join(lines) + r"""
return [out, side]; };
const dv = [D('2026-07-10', 1)];
console.log(JSON.stringify([[""" + ", ".join(f"dvSumHTML({d}, {e}, {c})" for d, e, c, _ in SUMS) + r"""], put(false, { dv, ev: [], nx: ['甲', '乙'] }), put(true, { dv, ev: [] }), put(false, {})]));""")
    if o in (None, "ERR"):
        return o is None
    go = ['<span class="sp"></span><a class="small dv-go" href="#/tools/dv?c=2330">試算 →</a>']
    note = lambda t: f'<div class="small val-note">{t}</div>' if t else ""
    nx = "".join(f'<div class="small dv-nx">{x}</div>' for x in "甲乙")
    return o == [[note(t) for *_, t in SUMS], [[nx, note("近一年現金股利合計 <b>1</b> 元（1 次），以收盤計算 2.00%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）")], go], [[], go], [[], go]]


def test_page():
    assert check_adj()
    assert check_dy()
    assert check_card()
    assert check_sum()


# ─── 版本、文件、用詞（驗收 34、35、39）─────────────────────────────────────
def check_files(html=HTML):
    return (all(f"{f}?v={SHA(SRC('site/' + f))}" in html for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")) and html.count("?v=") == 6 and html.count("https://") == 2
            and not any(f"{f}?v={VER[f][0]}" in html for f in ("app.js", "stock.js")))


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: [i for i, l in enumerate(ls) if l.startswith(p)]
    r, n = at(rl, "- 第 83 輪每股數字修正："), at(il, "- 第 83 輪（")
    return (rl[at(rl, "python3 tests/test_iter81.py")[0] + 1] == README_T and len(r) == len(n) == 1 and r[0] == at(rl, "- 第 81 輪 check 顯示")[0] + 1 and n[0] > at(il, "- 第 81 輪（")[0]
            and all(s in rl[r[0]] for s in ("資料庫不改", "現金增資、現金減資不換算", "adj = [[季別, 股數倍數；null = 不顯示], …]", "每股淨值沒有換算", "dyk（近 365 天股本變動 10% 以上 = 2、其他配股 = 1）", "近 365 天，不含去年同一天")))


def check_words(txt=None):
    s = txt or "\n".join([n for rep in (R_EXP, R_APP, R_STK) for n, _ in rep] + [l for f in (README, ITER) for l in f.splitlines() if l.startswith(("- 第 83 輪", "python3 tests/test_iter83.py"))] + [SRC("tests/test_iter83.py")])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == [], check_words()


# ─── 實際資料：只檢查規則；還沒有用本輪程式匯出時只確認舊格式 ─────────────────────────
def test_data():
    D = ROOT / "site" / "data"
    if not all((D / f).exists() for f in ("latest.json", "screen.json", "stocks")):
        print("  （沒有 site/data，略過實際資料）")
        return
    L, S = (json.loads((D / f).read_text(encoding="utf-8")) for f in ("latest.json", "screen.json"))
    day, t0, n, adjs = date.fromisoformat(L["date"]), (D / "latest.json").stat().st_mtime - 3600, 0, 0      # 不在這次匯出的舊檔略過
    if "dyk" not in S:
        print("  （site/data 是改前的匯出，略過 dyk、adj）")
        return
    ks = list(S)
    assert ks[ks.index("cap") + 1] == "dyk" and len(S["dyk"]) == len(S["codes"])
    for i, c in enumerate(S["codes"]):
        p = D / "stocks" / f"{c}.json"
        if not p.exists() or p.stat().st_mtime < t0:
            continue
        x, n = json.loads(p.read_text(encoding="utf-8")), n + 1
        assert S["dyk"][i] == export.dy_mark(x["ev"], day), c
        F = x.get("fin") or {}
        if "adj" not in F:
            continue
        a, q, adjs = F["adj"], {r[0]: r for r in F["q"]}, adjs + 1
        assert a and [r[0] for r in a] == sorted({r[0] for r in a}) and a[-1][0] <= F["q"][-1][0], c
        assert all(m is None or m > 0 and abs(m - 1) >= export.EPS_ADJ_MIN - .006 for _, m in a), c
        assert all(m is not None for _, m in a[1:]), c                                     # 不顯示之後，更早的不再記
        if a[0][1] is None:
            assert all(r[1] is None for k, r in q.items() if k <= a[0][0] and k % 10 > 1 or k < a[0][0]), c
        assert (S["eq"][i], S["ey"][i], S["e4"][i], S["eb"][i]) == (F["q"][-1][1], F["q"][-1][2], F["e4"], F["q"][-1][6]), c
    print(f"  核對 {n:,} 檔；有換算或不顯示 {adjs} 檔")
    assert n


# ─── 反證：原始碼改壞，對應的檢查要失敗（都不靠版號；改壞的內容直接執行）──────────────────────
def test_contrast():
    ok_ = "ok = lambda m: er < abs(m - 1) / 2 and abs(r - m) <= 0.1 * abs(m - 1) + er"
    nxt = "        if x == b and (nr <= 0 or (nr - 1) * (m - 1) >= EPS_ADJ_MIN * abs(m - 1)):\n            return None\n"
    last = "return m if 1 + EPS_ADJ_MIN <= m <= top else None"
    top = 'top = m if e.get("k") == "s" else top'
    rows = [
        ("只看 r", check_cases, EXP, ok_, "ok = lambda m: True"), ("拿掉捨入誤差的條件", check_cases, EXP, "er < abs(m - 1) / 2 and ", ""), ("權息拿掉捨入誤差的條件", check_cases, EXP, "elif er < (r - 1) / 2:", "elif r > 1:"),
        ("現金增資也換算", check_cases, EXP, ' or e.get("k") == "c"', ""), ("權息用 m", check_cases, EXP, "                return r\n", "                return m\n"),
        ("倍數乘成除", check_cases, EXP, "f *= m", "f /= m"), ("EPS 用乘的", check_cases, EXP, "cum[a][4] / Decimal(str(f))", "cum[a][4] * Decimal(str(f))"), ("倍數方向反", check_single, EXP, "cum[a][4] / Decimal(str(f))", "cum[a][4] * Decimal(str(f))"),
        ("只改上一季", check_cases, EXP, "elif f != 1 and", "elif m and"), ("連最新一季也改", check_cases, EXP, "return {**cum, **out}, adj", "return {k: (*v[:4], v[4] and v[4] * 2) for k, v in {**cum, **out}.items()}, adj"),
        ("不看事件日期", check_cases, EXP, 'not lo <= e["d"] <= ', 'not "" <= e["d"] <= "9" + '), ("第一天不算", check_cases, EXP, 'not lo <= e["d"]', 'not lo < e["d"]'),
        ("減資只看到截止日", check_cases, EXP, "EPS_SIGN_TOL = 0.03, 100,", "EPS_SIGN_TOL = 0.03, 0,"), ("除權也加 100 天", check_cases, EXP, '(e["t"] in ("減", "面", "調"))', "1"), ("只用較早的截止日", check_cases, EXP, "fin_due_dates(b[0] * 100 + b[1])[-1]", "fin_due_dates(b[0] * 100 + b[1])[0]"),
        ("門檻 3% 改 2%", check_cases, EXP, "EPS_SIGN_TOL = 0.03,", "EPS_SIGN_TOL = 0.02,"), ("門檻 3% 改 5%", check_cases, EXP, "EPS_SIGN_TOL = 0.03,", "EPS_SIGN_TOL = 0.05,"),
        ("跨年度門檻改 10%", check_cases, EXP, "(0.095 if b[1] > 1 else 0.5)", "0.1"), ("不看下一季", check_cases, EXP, "((a, b), (b, c))", "((a, b),)"), ("不看本季", check_cases, EXP, "((a, b), (b, c))", "((b, c),)"),
        ("不看下一季的 r", check_cases, EXP, nxt, ""), ("沒有下一季也換算", check_cases, EXP, "nr <= 0 or ", ""),
        ("甲不看事件", check_cases, EXP, "(b[0] + b[1] // 4, b[1] % 4 + 1), 0\n", "(b[0] + b[1] // 4, b[1] % 4 + 1), 9\n"), ("甲讓 sc 通過", check_cases, EXP, top, "top = m"), ("甲讓 c 通過", check_cases, _mut(EXP, ' or e.get("k") == "c"', ""), top, "top = m"),
        ("甲用 r", check_cases, EXP, last, last.replace("return m", "return r")), ("甲用 m", check_cases, EXP, last, last.replace("return m", "return top")), ("甲拿掉下限", check_cases, EXP, last, "return m if 1 < m <= top else None"), ("甲拿掉上限", check_cases, EXP, last, "return m if top and 1 + EPS_ADJ_MIN <= m else None"),
        ("正負相反仍顯示", check_cases, EXP, "s[3] * s[4] < 0 and", "False and"), ("0.02 元也算", check_cases, EXP, "abs(s[4]) > EPS_SIGN_TOL", "abs(s[4]) >= EPS_SIGN_TOL"), ("連淨利也清掉", check_cases, EXP, "(*cum[a][:4], None)", "(*cum[a][:3], None, None)"),
        ("不顯示之後仍換算", check_cases, EXP, "None if cut else eps_jump", "eps_jump"), ("adj 新到舊", check_cases, EXP, "adj.insert(0, [b[0] * 100 + b[1], float", "adj.append([b[0] * 100 + b[1], float"), ("季別記成上一季", check_cases, EXP, "adj.insert(0, [b[0] * 100 + b[1], float", "adj.insert(0, [a[0] * 100 + a[1], float"),
        ("不擋缺值", check_holes, EXP, "if None in (na, ea, nb, eb) or na", "if na"), ("上一季 0 不擋", check_holes, EXP, "na * ea <= 0 or ", ""), ("本季 0 不擋", check_holes, EXP, " or nb * eb <= 0:", ":"), ("不擋每股淨值 0", check_holes, EXP, "if bal.get(k) and bal[k][4] and", "if bal.get(k) and"),
        ("連營收也改", check_down, EXP, "out[a] = (*cum[a][:4], cum[a][4] /", "out[a] = (0, 0, 0, 0, cum[a][4] /"),
        ("adj 一律輸出", check_wire, EXP, '{"adj": eadj} if eadj else {}', '{"adj": eadj}'), ("沒有接線", check_wire, EXP, WIRE, ""), ("沒有資產負債表時出錯", check_wire, EXP, "eps_rebase(fin[code], (bal or {})", "eps_rebase(fin[code], (bal)"),
        ("換算放在輸出之後", check_wire, _mut(EXP, WIRE, ""), "        screen[code] = {**price_stats(", WIRE + "        screen[code] = {**price_stats("), ("dyk 位置不對", check_wire, EXP, '"cap", "dyk", "mb"', '"cap", "mb", "dyk"'),
        ("dyk 用 90 天", check_mark, EXP, ".days <= 365]", ".days <= CAP_DAYS]"), ("第 365 天不算", check_mark, EXP, ".days <= 365]", ".days < 365]"), ("10% 改大於", check_mark, EXP, '>= 0.1 * e["p"] for e in y)', '> 0.1 * e["p"] for e in y)'),
        ("現金增資算含配股", check_mark, EXP, 'in ("s", "sc") for e in y)', 'in ("s", "sc", "c") for e in y)'), ("sc 不算配股", check_mark, EXP, 'in ("s", "sc") for e in y)', 'in ("s",) for e in y)'),
        ("寫出圖上沒有的季別", check_adj, STK, "F.adj.filter(a => a[0] >= F.q[0][0])", "F.adj"), ("null 寫成倍數", check_adj, STK, "A.filter(a => a[1] != null)", "A"), ("放在第一個柱圖", check_adj, STK, "].pop().insertAdj", "][0].insertAdj"), ("沒有 adj 也呼叫", check_adj, STK, "F && F.adj) renderAdj", "F) renderAdj"),
        ("每股淨值一律寫", check_adj, STK, "a[0] > B.q - 100", "true"), ("每股淨值含去年同季", check_adj, STK, "a[0] > B.q - 100", "a[0] >= B.q - 100"), ("沒有去年同季也寫", check_adj, STK, "B && B.bvp != null && A", "B && A"), ("倍數 1 位", check_adj, STK, "fmt(a[1], 2)} 倍", "fmt(a[1], 1)} 倍"),
        *[(f"說明改字：{t[:6]}", check_adj, STK, t, t[:-1]) for t in (T_M[:T_M.index("最新")], T_M[T_M.index("股數，和"):], T_N, T_B)],
        ("排行沒有排除 2", check_dy, APP, " && x.cap !== 1 && x.dyk !== 2,", " && x.cap !== 1,"), ("排行連 1 也排除", check_dy, APP, "x.dyk !== 2, pe:", "!x.dyk, pe:"), ("選股不看開關", check_dy, APP, "(!st.xc || x.dyk !== 2)", "x.dyk !== 2"), ("選股沒有排除", check_dy, APP, " && (!st.xc || x.dyk !== 2)", ""),
        ("小字對調", check_dy, APP, "x.dyk === 2 ? '股本變動' : '含配股'", "x.dyk === 1 ? '股本變動' : '含配股'"), ("小字一律有", check_dy, APP, "(x.dyk ? `", "(true ? `"), ("排行說明每頁都有", check_dy, APP, "(by === 'dy' ? '官方殖利率", "(by ? '官方殖利率"), ("排行說明改字", check_dy, APP, "不是同一個股數，不列入。", "不是同一個股數。"),
        ("殖利率 0 也寫", check_card, STK, "fund.dy > 0 && dyMk ? dyMk", "dyMk ? dyMk"), ("小卡一律含配股", check_card, STK, "dyMk ? dyMk", "dyMk ? '含配股'"), ("小卡不寫註記", check_card, STK, "dyMk ? dyMk :", "false ? dyMk :"),
        ("去年同一天也算", check_sum, STK, "t - Date.parse(r.d) < 365 * 864e5", "t - Date.parse(r.d) <= 365 * 864e5"), ("金額不齊仍加總", check_sum, STK, "if (c.some(r => r.c == null)) return", "if (false) return"), ("合計沒有先取 4 位", check_sum, STK, "a + Math.round(r.c * 1e4 + 1e-6) / 1e4", "a + r.c"), ("第 5 位是 5 的捨入和表格不同", check_sum, STK, "Math.round(r.c * 1e4 + 1e-6) / 1e4", "Number(r.c.toFixed(4))"), ("純配股也算一次", check_sum, STK, "y.filter(r => r.t !== '權')", "y"),
        ("有股本變動仍寫比率", check_sum, STK, "const chg = (ev || []).some(", "const chg = false && (ev || []).some("), ("現金增資不寫比率", check_sum, STK, "e.t !== '息' && e.k !== 'c' &&", "e.t !== '息' &&"), ("一年前的變動也算", check_sum, STK, " && t - Date.parse(e.d) < 365 * 864e5)", ")"),
        ("ETF 也出現", check_sum, STK, "if (dvh && !E && data.dv)", "if (dvh && data.dv)"), ("排在即將除權息之前", check_sum, STK.replace(SUM, ""), "  const pfh = ", SUM + "  const pfh = "), ("合計改字", check_sum, STK, "每股基準不同，不計算比率", "不計算比率"), ("不齊改字", check_sum, STK, "不計算現金股利合計", "不計算合計"),
        ("app.js 版本沒更新", check_files, HTML, SHA(APP), VER["app.js"][0]), ("stock.js 版本沒更新", check_files, HTML, SHA(STK), VER["stock.js"][0]),
        ("README 少測試行", check_docs, README, README_T, ""), ("README 少一段", check_docs, README, "每股淨值沒有換算", "每股淨值"), ("輪次紀錄少一行", lambda s: check_docs(README, s), ITER, "- 第 83 輪（", "- 第 83 輪 "),
    ]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (ArithmeticError, AttributeError, IndexError, KeyError, NameError, SyntaxError, TypeError, UnboundLocalError, ValueError, StopIteration):
            bad = True
        if not bad:
            miss.append(name)
    assert not miss, miss
    assert all(check_words(w) for w in WORDS)
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
