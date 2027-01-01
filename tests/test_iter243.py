"""第 243 輪測試（不連網、不連資料庫）：官方改寫法時寧可報錯，也不寫進錯的數字（R1325～R1331）。python3 tests/test_iter243.py"""
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock.collectors import alerts, daily, openfin, profile, revenue  # noqa: E402
from twstock.fetch import FetchError, SchemaError  # noqa: E402

D = date(2026, 12, 31)


def raises(err, f, *a):
    try:
        f(*a)
    except err:
        return True
    return False


def patched(mod, resp, f, *a):
    old, mod.request = mod.request, lambda *x, **k: resp(*x, **k) if callable(resp) else resp
    try:
        return f(*a)
    finally:
        mod.request = old


def check_signed():
    s = daily._signed
    return ([s("1.5", m) for m in ("<p style= color:green>-</p>", "<p style= color:red>+</p>", "<p>▼</p>", "－", '<p class="text-red"></p>', " ")] == [-1.5, 1.5, None, None, None, None]
            and s("0.00", "X") == 0 and s("--", "-") is None and s('5', '<p class="text-red">+</p>') == 5)


def check_day():
    f, old = daily._of_day, daily.tw_now
    row, late = {"data": [["x"]]}, [{"date": "20261230"}, {"date": "115/12/30"}]
    try:
        daily.tw_now = lambda: datetime(2026, 12, 31, 18, 30)          # 當天：還沒公布
        today = all(f({**x, **row}, D) == {} for x in late) and patched(daily, {"date": "20261230", "stat": "OK"}, daily.fetch_twse_insti, D) == {}
        daily.tw_now = lambda: datetime(2027, 1, 2, 9)                 # 已經過去：有資料列就報錯（QA243-2），沒有資料列照舊當作尚無資料
        past = (all(raises(SchemaError, f, {**x, **row}, D) for x in late) and raises(SchemaError, f, {"date": "20261230", "tables": [{"data": [["x"]]}]}, D)
                and f({"date": "20261230", "data": []}, D) == {})
        ok = all(f({"date": x, **row}, D) for x in ("20261231", "115/12/31", "2026-12-31", None, "", "20261201~20261231", 20261231)) and f(row, D) == row
    finally:
        daily.tw_now = old
    return today and past and ok


def check_filled():
    rows = lambda n: [{"v": None if i < n else 1} for i in range(10)]
    return daily._filled(rows(5), ("v",), "x") == rows(5) and raises(SchemaError, daily._filled, rows(6), ("v",), "x") and daily._filled([], ("v",), "x") == []


def check_revise():
    """20 家裡 11 家不同 → 整個市場不寫；10 家 → 照常更正。"""
    class Cur:
        def execute(self, *a):
            return self

        def fetchall(self):
            return [(str(i), i, 100, 1.0, 1.0) for i in range(20)]
    go = lambda k: revenue._revise(Cur(), "TWSE", 2026, 11, {str(i): 101 if i < k else 100 for i in range(20)})
    return go(10) == 10 and raises(SchemaError, go, 11)


def check_markets():
    """QA243-1：上市整批報錯時不寫入（rollback），上櫃照收，最後才報錯。"""
    log = []

    class Cur:
        rows = []

        def execute(self, sql, *a):
            if "mr.revenue_mom" in sql:
                self.rows = [(f"{a[-1]}{i}", i, 100, 1.0, 1.0) for i in range(20)]
            elif "SELECT s.stock_code" in sql:
                self.rows = [(f"{a[-1]}{i}", 0, 1) for i in range(20)]
            return self

        def fetchall(self):
            return self.rows
    conn = SimpleNamespace(cursor=Cur, commit=lambda: log.append("commit"), rollback=lambda: log.append("rollback"), close=lambda: None)
    R = {"revenue": 5, "revenue_mom": 1, "revenue_yoy": 1, "ytd_revenue": 1, "ytd_prev": 1}
    old = revenue.db, revenue.fetch_monthly_revenue
    revenue.db = SimpleNamespace(connect=lambda: conn, to_json=str)
    revenue.fetch_monthly_revenue = lambda m, *a: {f"{m}{i}": {**R, "prev": 100000 if m == "TWSE" else 100} for i in range(20)}
    try:
        return raises(SchemaError, revenue.collect_monthly_revenue, 2026, 12) and log == ["rollback", "commit"]
    finally:
        revenue.db, revenue.fetch_monthly_revenue = old


def check_alerts():
    r = alerts.roc_date
    no = {"stat": "OK", "fields": ["證券代號", "日期"], "data": [["2330", "115.12.31"]]}
    tp = {"tables": [{"fields": ["證券代號", "公告日期"], "data": [["3085", "115/12/31"]]}]}
    src = (ROOT / "twstock/collectors/alerts.py").read_text(encoding="utf-8")
    return (r("115/12/31") == r("2026/12/31") == D and raises(FetchError, alerts.parse_twse_notice, no) and raises(FetchError, patched, alerts, tp, alerts.fetch_tpex_notice, D)
            and "reason = COALESCE(s.reason, t.reason), measure = COALESCE(s.measure, t.measure)" in src)


def check_profile():
    row = {"公司代號": "1", "公司名稱": "甲", "成立日期": "19870221", "上市日期": "19940905", "實收資本額": "1"}
    f = lambda **k: profile.parse_profiles([{**row, **k}, {**row, "公司代號": "2"}], "TWSE", D)
    lost = [{k: v for k, v in row.items() if k != "上市日期"}] * 2
    return len(f()[0]) == 2 and len(f(上市日期="")[0]) == 2 and raises(ValueError, profile.parse_profiles, lost, "TWSE", D)


def check_balance():
    def go(bad):
        out = {str(i): {"total_assets": 10, "total_liab": 4, "total_equity": 9 if i < bad else 6} for i in range(20)}
        old, openfin._fetch = openfin._fetch, lambda *a: out
        try:
            return len(openfin.fetch_balance("TWSE", 2026, 3))
        finally:
            openfin._fetch = old
    return go(2) == 20 and raises(SchemaError, go, 3)


def check_insti():
    row = ["3085"] + ["0"] * 23
    for i, v in {4: 500, 7: 100, 10: 600, 11: 150, 12: 50, 13: 100, 16: 20, 19: 10, 22: 30, 23: 730}.items():
        row[i] = str(v)
    swap = row[:]
    swap[10], swap[13] = row[13], row[10]
    go = lambda r: patched(daily, {"tables": [{"data": [r]}]}, daily.fetch_tpex_insti, D)
    return go(row)["3085"]["foreign_net"] == 600 and raises(SchemaError, go, swap)


def check_wired():
    s = (ROOT / "twstock/collectors/daily.py").read_text(encoding="utf-8")
    return s.count("_filled(") == 6 and s.count("_of_day(") == 9 and '"融資金額(仟元"' in s and '"融資金(仟元"' in s and '"-" in str(' not in s and all(
        t in (ROOT / p).read_text(encoding="utf-8") for p, t in (("twstock/__main__.py", "except (FetchError, SchemaError, OSError) as e:"), ("twstock/collectors/history.py", "# QA243-3")))


def test_all():
    for f in (check_signed, check_day, check_filled, check_revise, check_markets, check_alerts, check_profile, check_balance, check_insti, check_wired):
        assert f() is True, f.__name__


if __name__ == "__main__":
    test_all()
    print("OK")
