"""第 93 輪（不連網、不連資料庫）：F92-3 新上市（櫃）月營收補收（R469：OpenAPI 是當月時，該月結束後才加入本站的代號也補抓同月 CSV）。
collect_monthly_revenue 的查詢在 sqlite 執行（假連線），請求用假函式；CSV 片段取自 SA 2026-12-19 實際抓到的
sii t21sc03_115_9.csv、otc t21sc03_115_6.csv（只取幾列，備註欄改成 -）。最後的 test_contrast 把原始碼改壞（反證），確認檢查會失敗。

  python3 tests/test_iter93.py
"""
import contextlib
import csv
import io
import json
import sqlite3
import sys
import types
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402
import test_iter87 as T87  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
REV, README = SRC("twstock/collectors/revenue.py"), SRC("README.md")
_mut, _mod = T52._mut, T87._mod
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
README_T = "python3 tests/test_iter93.py                     # 第 93 輪測試（新上市（櫃）月營收補收）"
HEAD = ("出表日期,資料年月,公司代號,公司名稱,產業別,營業收入-當月營收,營業收入-上月營收,營業收入-去年當月營收,"
        "營業收入-上月比較增減(%),營業收入-去年同月增減(%),累計營業收入-當月累計營收,累計營業收入-去年累計營收,累計營業收入-前期比較增減(%),備註\n")
SII9 = HEAD + (   # 7710、6467 10 月才上市、8058 12 月才上市，9 月 CSV 都有；5236、8908 櫃轉市，在上市 CSV
    '"115/12/19","115/9","5236","凌陽創新","半導體業","141777","176977","204733","-19.88959017273431","-30.75029428572824","1667025","1535870","8.539459719898169","-"\n'
    '"115/12/19","115/9","6467","泰合","生技醫療業","1185","1725","0","-31.304347826086957","","5932","7837","-24.307770830675004","-"\n'
    '"115/12/19","115/9","7710","東擎科技","電腦及週邊設備業","296265","310636","153968","-4.626315043974298","92.41985347604697","2717911","1382783","96.55368919056714","-"\n'
    '"115/12/19","115/9","8058","耐特","其他電子業","250247","261212","172389","-4.197739766932607","45.16413460255585","2137029","1815655","17.700168809603145","-"\n'
    '"115/12/19","115/9","8908","欣雄","油電燃氣業","1057830","1024179","846775","3.285656120658596","24.924566738507867","8227396","7896578","4.189384313053072","-"\n')
OTC6 = HEAD + (   # 6 月時 5236、8908 還是上櫃，但目前的上櫃 CSV 沒有它們（D708：R468 不做）
    '"115/12/18","115/6","4565","宏偉","電機機械","189326","194055","148808","-2.43693798150009","27.22837481855814","1015749","945648","7.4130120298462","-"\n'
    '"115/12/18","115/6","7848","騏億鑫","其他電子業","319307","238244","129677","34.02520105438122","146.23256244360988","1387320","849082","63.39057947288954","-"\n')
API = lambda ym: [{"資料年月": ym, "公司代號": "2330", "營業收入-當月營收": "511857399", "營業收入-上月比較增減(%)": "-0.57", "營業收入-去年同月增減(%)": "54.65"}]
#           代號      建立時間（UTC）          有營收的年月
STOCKS = [("2330", "2026-05-14 14:27:59", [(2026, 8)]),
          ("6467", "2026-10-28 15:06:01", [(2026, 8)]),       # 上個月有（第 87 輪 R429）
          ("7710", "2026-10-28 15:06:02", []),                 # 9 月結束後才加入（R469）
          ("8058", "2026-10-01 00:00:00", []),                 # 剛好次月 1 日 00:00：算新代號
          ("5236", "2026-09-30 23:59:59", []),                 # 9 月內就有：不是新代號
          ("9103", "2026-05-14 14:28:11", [])]                 # 存託憑證：長期沒有營收，不算（D710）


class _Cur:
    def __init__(self, conn):
        self.conn, self.rows, self.merged = conn, [], []

    def execute(self, sql, *args):
        args = tuple(a.strftime("%Y-%m-%d %H:%M:%S") if isinstance(a, date) else a for a in args)
        if "MERGE" in sql:
            self.merged += [r["stock_code"] for r in json.loads(args[0])]
        else:
            self.rows = self.conn.execute(sql, args).fetchall()
        return self

    def fetchall(self):
        return self.rows


def run(y, m, api_ym, stocks=STOCKS, csv_text=SII9, src=REV):
    """回傳（寫入的代號、請求數）；全部代號放上市。"""
    rev, calls = _mod(src, "twstock.collectors.revenue", "twstock.collectors"), []
    sq = sqlite3.connect(":memory:")
    sq.executescript("CREATE TABLE stocks (stock_id, stock_code, market_type, created_at);"
                     "CREATE TABLE monthly_revenue (stock_id, revenue_year, revenue_month, revenue, revenue_mom, revenue_yoy);")
    for i, (c, ca, ms) in enumerate(stocks):
        sq.execute("INSERT INTO stocks VALUES (?, ?, 'TWSE', ?)", (i, c, ca))
        sq.executemany("INSERT INTO monthly_revenue (stock_id, revenue_year, revenue_month) VALUES (?, ?, ?)", [(i, *ym) for ym in ms])
    cur = _Cur(sq)
    rev.db = types.SimpleNamespace(connect=lambda: types.SimpleNamespace(cursor=lambda: cur, commit=lambda: None, close=lambda: None), to_json=json.dumps)

    def req(method, url, expect_json=True, **kw):
        calls.append(url)
        return API(api_ym) if "openapi" in url else T87._Resp(csv_text)
    with mock.patch.object(rev, "request", req), contextlib.redirect_stdout(io.StringIO()):
        rev.collect_monthly_revenue(y, m)
    return sorted(cur.merged), len(calls)


def check_collect(src=REV):
    return (run(2026, 9, "11509", src=src) == (["2330", "6467", "7710", "8058"], 2)            # OpenAPI 當月：新代號 7710、8058 也補，5236、9103 不補
            and run(2026, 9, "11510", src=src) == (["5236", "6467", "7710", "8058"], 2)  # 舊月份：整份 CSV（8908 不在 stocks）
            and run(2026, 9, "11509", stocks=[STOCKS[0], STOCKS[5]], src=src) == (["2330"], 1)    # 沒有新代號：不多抓 CSV
            and run(2026, 12, "11512", stocks=[("7710", "2026-12-31 10:00:00", []), ("8058", "2027-01-02 09:00:00", [])], src=src) == (["8058"], 2))   # 跨年


def test_collect():
    assert check_collect()


def check_csv():
    """SA 實測（D708）：CSV 依抓取當下的名單；轉市場的 5236、8908 在上市 CSV、不在 6 月上櫃 CSV。"""
    codes = lambda t: {r["公司代號"] for r in csv.DictReader(io.StringIO(t))}
    return ({"5236", "6467", "7710", "8058", "8908"} <= codes(SII9) and not {"5236", "8908"} & codes(OTC6)
            and run(2026, 6, "11511", stocks=[("7848", "2026-11-16 14:45:16", []), ("5236", "2026-05-14 14:28:17", [])], csv_text=OTC6) == (["7848"], 2))


def test_csv():
    assert check_csv()


def check_docs(readme=README):
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter92.py ")]
    r = [ln for ln in rl if ln.startswith("- 第 93 輪新上市（櫃）月營收補收：")]
    return (len(t) == 1 and rl[t[0] + 1] == README_T and len(r) == 1
            and all(s in r[0] for s in ("`stocks.created_at`", "次月 1 日", "7710", "5236、8908", "不新增或修改資料表")))


def check_words(txt=None):
    ds = [ROOT / "docs" / "iterations" / "93" / n for n in ("02-pm.md", "03-design.md")]
    new = [ln for ln in REV.splitlines() + README.splitlines() if "第 93 輪" in ln] + [SRC("tests/test_iter93.py")]
    s = txt or "\n".join(new + [d.read_text(encoding="utf-8") for d in ds if d.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_docs_words():
    assert check_docs() and check_words() == []


# ─── 反證 ─────────────────────────────────────────────────────────────
def test_contrast():
    NEW = " OR s.created_at >= ?"
    rows = [
        ("不看新代號", check_collect, REV, [(NEW, ""), ("date(year + month // 12, month % 12 + 1, 1), market)", "market)")]),
        ("次月 1 日 00:00 不算", check_collect, REV, [(NEW, " OR s.created_at > ?")]),
        ("用該月 1 日", check_collect, REV, [("month % 12 + 1, 1), market)", "month, 1), market)")]),
        ("跨年沒進位", check_collect, REV, [("date(year + month // 12,", "date(year,")]),
        ("新代號整份 CSV", check_collect, REV, [("{c: extra[c] for c in miss if c in extra}", "extra")]),
        ("長期沒有營收的舊代號也算", check_collect, REV, [(NEW, NEW + " OR 1 = 1")]),
        ("README 少測試行", check_docs, README, [(README_T, "")]),
        ("README 少轉市場說明", check_docs, README, [("5236、8908", "5236")]),
    ]
    miss = []
    for name, f, src, subs in rows:
        for a, b in subs:
            src = _mut(src, a, b)
        try:
            bad = not f(src)
        except (sqlite3.Error, ArithmeticError, KeyError, TypeError, ValueError, SyntaxError):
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
