"""第 168 輪測試（不連網、不連資料庫）：月營收累計年增改用官方累計（R990～R995）。
收集的查詢在 sqlite 執行（假連線），請求用假函式。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter168.py"""
import contextlib
import hashlib
import io
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter87 as T87  # noqa: E402
import test_iter93 as T93  # noqa: E402
import test_iter163 as T163  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
REV, EXP, DBS, APP, STK, HTML, README, DBL = (SRC(p) for p in ("twstock/collectors/revenue.py", "twstock/export.py", "twstock/db.py", "site/app.js", "site/stock.js", "site/index.html", "README.md", "docs/dblayout.md"))
_grab, _node = T56._grab, T56._node
CUR, PRV = "累計營業收入-當月累計營收", "累計營業收入-去年累計營收"


# ── R990：收集時存官方累計；R992：更正上個月營收 ──
def check_collect(src=REV):
    """10 月：8092 更正、2330 沒更正、1101 沒有官方累計、2882 更正（更正後是負數）。11 月：累計取自同一份檔。"""
    C = {"8092": ("26995", "500", "400"), "2330": ("41334", "600", "-7"), "1101": ("26995", "", ""), "2882": ("-10", "0", "0")}
    sq, log, calls = sqlite3.connect(":memory:"), [], []
    sq.executescript("CREATE TABLE stocks (stock_id, stock_code, market_type, created_at); CREATE TABLE monthly_revenue (stock_id, revenue_year, revenue_month, revenue, revenue_mom, revenue_yoy, ytd_revenue, ytd_prev);")
    for i, c in enumerate(C):
        sq.execute("INSERT INTO stocks VALUES (?, ?, 'TWSE', '2026-01-01')", (i, c))
        a = (None, None) if c == "1101" else (400000, 390000)
        sq.executemany("INSERT INTO monthly_revenue VALUES (?, 2026, ?, 41334, 1, 2, ?, ?)", [(i, 10, *a), (i, 9, *a)])
    rev = T87._mod(src, "twstock.collectors.revenue", "twstock.collectors")
    cur, rev.db = T163._db(sq, log)
    rev.request = lambda m, u, **k: calls.append(u) or [{"資料年月": "11511", "公司代號": c, "營業收入-當月營收": "900", "營業收入-上月營收": p, CUR: a, PRV: b} for c, (p, a, b) in C.items()]
    with contextlib.redirect_stdout(io.StringIO()):
        rev.collect_monthly_revenue(2026, 11)
    get = lambda m: [r for r in sq.execute("SELECT ytd_revenue, ytd_prev FROM monthly_revenue WHERE revenue_month = ? ORDER BY stock_id", (m,))]
    return ([(r["ytd_revenue"], r["ytd_prev"]) for r in cur.json[0]] == [(500, 400), (600, -7), (None, None), (0, 0)] and len(calls) == 1
            and get(10) == [(385661, 390000), (400000, 390000), (None, None), (358656, 390000)] and get(9) == [(400000, 390000)] * 2 + [(None, None), (400000, 390000)])


def check_csv(src=REV):
    """舊網站 CSV 同名欄位：每家的累計都讀到，相除和官方「前期比較增減(%)」相同。"""
    rev = T87._mod(src, "twstock.collectors.revenue", "twstock.collectors")
    rev.request = lambda *a, **k: T87._Resp(T93.SII9)
    import csv
    want = {r["公司代號"].strip(): r for r in csv.DictReader(io.StringIO(T93.SII9))}
    got = rev._csv("TWSE", 115, 9)
    return len(got) == len(want) > 3 and all(str(got[c]["ytd_revenue"]) == r[CUR] and str(got[c]["ytd_prev"]) == r[PRV] and (not got[c]["ytd_prev"] or abs((got[c]["ytd_revenue"] / got[c]["ytd_prev"] - 1) * 100 - float(r["累計營業收入-前期比較增減(%)"])) < 0.01) for c, r in want.items())


def check_sql(src=REV, dbs=DBS, exp=EXP, dbl=DBL):
    m = src[src.index("MERGE monthly_revenue"):src.index("db.to_json(rows)")]
    return ("ytd_revenue BIGINT, ytd_prev BIGINT" in m and "ytd_revenue = s.ytd_revenue, ytd_prev = s.ytd_prev" in m and "revenue_yoy, ytd_revenue, ytd_prev)" in m and "s.revenue_yoy, s.ytd_revenue, s.ytd_prev);" in m
            and all(f"\"IF COL_LENGTH('monthly_revenue', '{c}') IS NULL ALTER TABLE monthly_revenue ADD {c} BIGINT NULL\"" in dbs and f"| `{c}` | BIGINT | Y |" in dbl for c in ("ytd_revenue", "ytd_prev"))
            and "m.created_at, m.ytd_revenue, m.ytd_prev\n" in exp and "if r[7] is not None and r[8] is not None:\n            rev_ytd[r[0]][(r[1], r[2])] = (r[7], r[8])" in exp
            and "_revenue_rows(revenue.get(code, []), rev_ytd.get(code))" in exp)


# ── R991：匯出 ──
def check_rows(src=EXP):
    x = T87._mod(src, "twstock.export", "twstock")
    R = [[2025, m, 100, None, None] for m in (1, 2, 3)] + [[2026, 1, 110, None, 10.0], [2026, 2, 120, None, 20.0], [2026, 3, 130, None, 30.0]]
    plain, off = x._revenue_rows(R), x._revenue_rows(R, {(2026, 3): (500, 400)})
    one = lambda a, b: x._revenue_rows(R[-1:], {(2026, 3): (a, b)})[0]
    big = [[y, m, 100, None, 1.0] for y in (2023, 2024, 2025) for m in range(1, 13)] + [[2026, 1, 900, None, 800.0]]
    hi = x._revenue_rows(big, {(2026, 1): (900, 90)})
    return (plain == x._revenue_rows(R, {}) and plain[-1] == [2026, 3, 130, None, 30.0, 20.0, 0] and off[:-1] == plain[:-1] and off[-1] == [2026, 3, 130, None, 30.0, 25.0, 0, 500, 400]
            and one(500, 400)[5] == 25.0 and [one(*k)[5] for k in ((5, 0), (0, 0), (5, -9))] == [None] * 3 and one(5, -9)[7:] == [5, -9]
            and x.revenue_stats(off)["rc"] == 25.0 and x.revenue_stats(plain)["rc"] == 20.0 and x.rev_base(off) == 100
            and x.highlight_revenue(hi, {(2026, 1): date(2026, 2, 5)}, date(2026, 2, 1)) == [["rv", "2026-02-05", 202601]] and x.revenue_stats(hi)["rc"] == 900.0)


# ── R993、R994：個股頁 ──
FMT = "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "isNum", "noteHTML")) + "\n"
Y = lambda *o: [[2025, 1, 100e5, None, None, None, 0], [2025, 2, 100e5, None, None, None, 0], [2026, 1, 110e5, None, 10.0, 10.0, 0], [2026, 2, 120e5, None, 90.0, 15.0, 0, *o]]
CASES = {"自算": Y(), "官方不同": [*Y()[:3], [2026, 2, 120e5, None, 90.0, 42.86, 0, 250e5, 175e5]], "官方相同": [*Y()[:3], [2026, 2, 120e5, None, 20.0, 15.0, 0, 230e5, 200e5]],
         "沒有去年": [[2026, 2, 120e5, None, 5.0, 25.0, 0, 250e5, 200e5]], "去年 0": [[2026, 2, 120e5, None, 5.0, None, 0, 250e5, 0]]}


def check_page(stk=STK):
    o = _node(FMT + _grab(stk, "renderRevenueYoY") + "\n" + _grab(stk, "renderRevenue") + f"\nconst D = {json.dumps(CASES)};" + r"""
let v = 'yoy'; const box = { '#revBox': {}, '#revSegBox': {} }, window = {}, $ = k => box[k], localStore = () => v, segHTML = () => '', onSeg = () => {}, drawRevenue = () => {}, O = {};
for (const k in D) { O[k] = ['yoy', '36'].map(x => { v = x; renderRevenue(D[k]); return box['#revBox'].innerHTML; }); }
console.log(JSON.stringify(O));""")
    if o is None:
        return True
    if o == "ERR":
        return False
    tot = {k: [re.sub("<.*?>", "", c) for c in re.findall(r"<td.*?</td>", re.search(r"<tr><td><b>.*?</tr>", h[0])[0])] for k, h in o.items()}
    d, h6 = "累計與去年同期是官方公布的累計營收，和表上各月相加不同", {k: h[1] for k, h in o.items()}
    return (tot["自算"] == ["2026 年累計1～2 月", "230", "163反推", "", "+40.97%"] and tot["官方不同"] == ["2026 年累計1～2 月", "250", "175", "", "+42.86%"] and tot["官方相同"] == ["2026 年累計1～2 月", "230", "200", "", "+15.00%"]
            and tot["沒有去年"] == ["2026 年累計1～2 月", "250", "200", "", "+25.00%"] and tot["去年 0"] == ["2026 年累計1～2 月", "250", "0", "", "--"] and "2026 年 1～2 月累計 <b>250</b> 億，去年同期 200 億" in o["沒有去年"][0]
            and [k for k, h in o.items() if d in h[0]] == ["官方不同", "沒有去年", "去年 0"] and [k for k, h in o.items() if "累計只算兩年都有資料的月份" in h[0]] == ["自算"]
            and "這些月份用官方年增反推" in o["自算"][0] and "這些月份用官方年增反推" not in o["官方不同"][0]
            and [k for k, h in h6.items() if "累計年增從 2026/02 起用官方公布的累計營收計算；沒有收錄官方累計的月份由本站各月營收加總" in h] == list(CASES)[1:] and "算法" not in h6["自算"])


def check_files(html=HTML, readme=README):
    new = "\n".join([*(x for x in (REV + EXP + DBS + STK + DBL + readme).splitlines() if "第 168 輪" in x), _grab(STK, "renderRevenue"), _grab(STK, "renderRevenueYoY"), SRC("docs/iterations/168/01-design.md")])
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK))) and "- 第 168 輪" in readme and "python3 tests/test_iter168.py" in readme
            and "累計年增：用官方公布的累計營收計算；沒有收錄官方累計的股票由各月營收加總" in APP and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_collect, check_csv, check_sql, check_rows, check_page, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("stock.js?v=", "stock.js?v=0"))
    assert not check_sql(dbs=DBS.replace("'ytd_prev') IS NULL ALTER", "'ytd_prev') IS NOT NULL ALTER")) and not check_sql(dbl=DBL.replace("| `ytd_prev` |", "| `x` |")) and not check_sql(exp=EXP.replace(", rev_ytd.get(code))", ")"))
    L = [("累計讀錯欄", check_collect, REV, 'r.get("累計營業收入-去年累計營收")', 'r.get("累計營業收入-當月累計營收")'), ("更正沒有調整累計", check_collect, REV, "ytd_revenue = ytd_revenue + ?", "ytd_revenue = ytd_revenue + 0 * ?"),
         ("差額方向相反", check_collect, REV, "yoy, new - old, sid", "yoy, old - new, sid"), ("CSV 沒有讀累計", check_csv, REV, 'r.get("累計營業收入-當月累計營收")', "None"), ("MERGE 沒有更新", check_sql, REV, "ytd_revenue = s.ytd_revenue, ytd_prev = s.ytd_prev", "ytd_revenue = s.ytd_revenue"),
         ("去年累計 ≤ 0 也算", check_rows, EXP, "if off[1] > 0 else None", "if off[1] else None"), ("不用官方值", check_rows, EXP, "        if off:\n", "        if 0:\n"), ("沒有帶出數字", check_rows, EXP, "cum, hi, *off]", "cum, hi]"),
         ("選股拆不開", check_rows, EXP, "cum, hi = rows[-1][:7]", "cum, hi = rows[-1]"), ("新訊號拆不開", check_rows, EXP, "_, hi = rows[-1][:7]", "_, hi = rows[-1]")]
    if _node("console.log(1)") is not None:
        L += [("頁面不用官方累計", check_page, STK, "sc = ofc ? last[7]", "sc = 0 ? last[7]"), ("頁面不用官方去年", check_page, STK, "sp = ofc ? last[8]", "sp = 0 ? last[8]"), ("仍標反推", check_page, STK, "re = !ofc && both", "re = both"), ("不同沒說明", check_page, STK, "(dif ?", "(0 ?"),
              ("相同也說明", check_page, STK, "(dif ?", "(ofc ?"), ("月份範圍", check_page, STK, "rng = ofc || both", "rng = both"), ("沒有去年就不寫", check_page, STK, "none = !both.length && !ofc", "none = !both.length"), ("起算月份寫錯", check_page, STK, "rows.findIndex(r => r[7] != null)", "rows.findIndex(r => r[7] == null)"),
              ("沒寫兩種算法", check_page, STK, "${oi < 0 ? ''", "${1 ? ''")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 5} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter168 OK")
