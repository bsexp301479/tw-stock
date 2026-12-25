"""第 163 輪測試（不連網、不連資料庫）：月營收更正寫回上個月（R952）、產業鏈頁面空白不清資料（R953）、除權息預告 0 筆不記抓取日（R954）。
查詢在 sqlite 執行（假連線），請求用假函式。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter163.py"""
import contextlib
import io
import json
import sqlite3
import sys
import types
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter61 as T61  # noqa: E402
import test_iter87 as T87  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
REV, CHN, CAT, README = (SRC(p) for p in ("twstock/collectors/revenue.py", "twstock/collectors/chains.py", "twstock/collectors/catchup.py", "README.md"))


class _Cur:
    """MERGE／OPENJSON 只記參數，其他在 sqlite 執行。"""
    def __init__(self, sq):
        self.sq, self.json, self.rows = sq, [], []

    def execute(self, sql, *args):
        if "OPENJSON" in sql:
            self.json.append(json.loads(args[0]))
        else:
            self.rows = self.sq.execute(sql, tuple(str(a) if isinstance(a, datetime) or hasattr(a, "isoformat") else a for a in args)).fetchall()
        return self

    def fetchall(self):
        return self.rows


def _db(sq, log):
    cur = _Cur(sq)
    return cur, types.SimpleNamespace(connect=lambda: types.SimpleNamespace(cursor=lambda: cur, commit=lambda: log.append("commit"), close=lambda: None), to_json=json.dumps)


#        代號: (10 月營收, 月增, 年增), 官方 11 月檔的上月營收
CASES = {"8092": ((41334, 10.0, 27.48), "26995", (26995, -28.16, -16.74)),   # 更正
         "2330": ((500, 1.5, 2.5), "500", (500, 1.5, 2.5)),                    # 沒有更正
         "1101": ((500, 1.5, 2.5), "", (500, 1.5, 2.5)),                       # 官方空白
         "1102": ((500, 1.5, 2.5), "0", (500, 1.5, 2.5)),                      # 官方寫 0：不當更正
         "2882": ((-100, 50.0, 20.0), "300", (300, None, None)),               # 由負轉正：比例沒有意義
         "1103": ((1, 5.0, 2.5), "300000000", (300000000, None, None)),       # 換算後超過欄位上限
         "2881": ((100, None, 20.0), "150", (150, None, 80.0))}                # 原本沒有月增


def check_revise(src=REV):
    sq, log, calls = sqlite3.connect(":memory:"), [], []
    sq.executescript("CREATE TABLE stocks (stock_id, stock_code, market_type, created_at); CREATE TABLE monthly_revenue (stock_id, revenue_year, revenue_month, revenue, revenue_mom, revenue_yoy, ytd_revenue);")
    for i, (c, (old, _, _)) in enumerate(CASES.items()):
        sq.execute("INSERT INTO stocks VALUES (?, ?, 'TWSE', '2026-01-01')", (i, c))
        sq.executemany("INSERT INTO monthly_revenue VALUES (?, ?, ?, ?, ?, ?, NULL)", [(i, 2026, 10, *old), (i, 2025, 10, *old), (i, 2026, 9, *old)])
    rev = T87._mod(src, "twstock.collectors.revenue", "twstock.collectors")
    cur, rev.db = _db(sq, log)
    rev.request = lambda m, u, **k: calls.append(u) or [{"資料年月": "11511", "公司代號": c, "營業收入-當月營收": "900", "營業收入-上月營收": p} for c, (_, p, _) in CASES.items()]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rev.collect_monthly_revenue(2026, 11)
    get = lambda y, m: {c: tuple(r) for c, *r in sq.execute("SELECT s.stock_code, revenue, revenue_mom, revenue_yoy FROM monthly_revenue r JOIN stocks s ON s.stock_id = r.stock_id WHERE revenue_year = ? AND revenue_month = ?", (y, m))}
    return (get(2026, 10) == {c: w for c, (_, _, w) in CASES.items()} and get(2025, 10) == get(2026, 9) == {c: o for c, (o, _, _) in CASES.items()}
            and len(cur.json[0]) == 7 and log == ["commit"] and len(calls) == 1 and "更正營收 4 家（千元）：8092 41,334→26,995" in out.getvalue())


def _chains(pages, src):
    sq, log = sqlite3.connect(":memory:"), []
    sq.execute("CREATE TABLE industry_chains (chain_id)")
    sq.executemany("INSERT INTO industry_chains VALUES (?)", [("A000",), ("B000",), ("D000",), ("E000",), ("Z000",)])       # Z000：官方首頁已經拿掉
    m = T87._mod(src, "twstock.collectors.chains", "twstock.collectors")
    cur, m.db = _db(sq, log)
    page = lambda c: f'id="companyList_{c}1" title="x"' + "".join(f' stk_code={k}"' for k in pages[c])
    m._get = lambda u: page(u[-4:]) if "ic=" in u else "".join(f'introduce.php?ic={c}">{c}鏈</a>' for c in pages)
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            return m.update_chains(), sq.execute("SELECT COUNT(*) FROM industry_chains").fetchone()[0], log
        except RuntimeError as e:
            return str(e), sq.execute("SELECT COUNT(*) FROM industry_chains").fetchone()[0], log


def check_chains(src=CHN):
    full = {"A000": ["2330"], "B000": ["1101"], "D000": ["1102"], "E000": ["1103"], "C000": []}       # C000 本來就沒有公司：照寫
    return (_chains(full, src) == (4, 0, ["commit"]) and _chains({**full, "B000": []}, src) == ("產業鏈頁面沒有公司：B000鏈，沿用上次的資料", 5, [])
            and _chains({"A000": ["2330"]}, src) == ("產業鏈只抓到 1 條（原本 5 條），沿用上次的資料", 5, []))


def check_notices(src=CAT):
    c = T87._mod(src, "twstock.collectors.catchup", "twstock.collectors")
    c.collect_notices = lambda mk, on: {"TWSE": 0, "TPEx": 15}[mk]
    i = src.index('    for mk in ("TWSE", "TPEx") if plan.get("notices")')
    ns = {**vars(c), "plan": {"notices": True}, "errors": {}, "undated": {}, "now": datetime(2026, 12, 28, 21)}
    exec("if 1:\n" + src[i:src.index("    # 第 43 輪 F43-1", i)], ns)
    return ns["undated"] == {"notices": {"TPEx": {"on": "2026-12-28", "n": 15}}} and ns["errors"] == {}


def check_docs(readme=README):
    new = "\n".join(x for x in (REV + CHN + CAT + readme).splitlines() if "第 163 輪" in x)
    return "- 第 163 輪收集修正：" in readme and "python3 tests/test_iter163.py" in readme and not [w for w in T61.WORDS if w in new]


def test_all():
    for f in (check_revise, check_chains, check_notices, check_docs):
        assert f(), f.__name__


def test_contrast():
    L = [(check_revise, REV, "if not new or old", "if new is None or old"), (check_revise, REV, "and new > 0 < old", ""), (check_revise, REV, "(100 + float(p)) * new / old - 100", "float(p)"),
         (check_revise, REV, "WHERE stock_id = ? AND revenue_year = ? AND revenue_month = ?", "WHERE stock_id = ? AND revenue_year >= ? AND revenue_month <= ?"), (check_revise, REV, "or new == old", ""),
         (check_chains, CHN, "if lost:", "if 0:"), (check_chains, CHN, "* 0.8:", "* 0:"), (check_revise, REV, "abs(v) < 1e8", "abs(v) < 1e99"), (check_chains, CHN, "for c, n in chains.items() if c in had -", "for c, n in chains.items() if c in set(chains) -"),
         (check_notices, CAT, "now.date()))) and n[0]:", "now.date()))):")]
    for f, src, a, b in L:
        assert src.count(a) == 1, (a, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:
            ok = False
        assert not ok, a
    assert not check_docs("")
    print(f"  反證 {len(L) + 1} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter163 OK")
