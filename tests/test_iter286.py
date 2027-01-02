"""第 286 輪測試：先跑 collect 再 --catch-up 也會補中間的除權息；手動指令打錯日期要說清楚、跑完提醒匯出。不連網、不連資料庫。執行：python3 tests/test_iter286.py"""
import contextlib
import io
import sys
from datetime import date, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
import twstock.__main__ as M  # noqa: E402
from twstock import db  # noqa: E402
from twstock.collectors import catchup, events, futures, revenue  # noqa: E402

NOW = datetime(2027, 1, 4, 22, 0)
CLOSED = {date(2026, 12, 25), date(2027, 1, 1)}


def check_plan(f=catchup.make_plan):
    """R1422：events_to 已到今天，但更早的行情還缺 → 從最早要補的那天往回 7 天查；只缺今天、或都不缺 → 不查。"""
    def plan(gap):
        with mock.patch.object(catchup, "medians", lambda s: {}), mock.patch.object(catchup, "missing_keys", lambda d, keys, *a: [k for k in keys if k in gap.get(d, ())]):
            return f(NOW, 10, {}, {"alerts_at": NOW, "events_to": date(2027, 1, 4), "revenue_on": NOW.date(), "financials_on": None, "balance_on": None}, CLOSED, None)["events"]
    P = ("prices.TWSE", "prices.TPEx")
    return (plan({date(2026, 12, 21): P, date(2026, 12, 22): P}) == (date(2026, 12, 14), date(2027, 1, 4)) and plan({}) is None
            and plan({date(2027, 1, 4): P}) is None and plan({date(2026, 12, 30): ("margin.TWSE",)}) is None)


def run(*argv):
    """(結束碼, 有沒有真的去抓, 輸出)"""
    hit, out = [], io.StringIO()
    fake = lambda *a, **k: hit.append(a)  # noqa: E731
    with mock.patch.object(events, "collect_events", fake), mock.patch.object(revenue, "collect_monthly_revenue", fake), mock.patch.object(futures, "collect_futures", fake), \
            mock.patch.object(futures, "collect_futures_institutional", fake), mock.patch.object(db, "acquire_lock", lambda *a: 1), mock.patch.object(db, "release_lock", lambda *a: None), \
            mock.patch.object(M, "tw_now", lambda: NOW), contextlib.redirect_stdout(out):
        try:
            rc = M.main(list(argv))
        except SystemExit as e:
            rc = e.code
    return rc or 0, bool(hit), out.getvalue()


def check_cli():
    """R1424：打錯的不發請求、回傳 1；正確的照跑，最後提醒匯出。"""
    bad = (("events", "--start", "2099-12-28"), ("events", "--start", "2026-12-28", "--end", "2026-12-20"), ("futures", "--start", "2099-12-28"), ("futures", "--end", "2026-12-20"),
           ("revenue", "--year", "2026", "--month", "13"), ("revenue", "--year", "115", "--month", "11"), ("revenue", "--year", "2027", "--month", "1"))
    good = (("events", "--start", "2026-01-05", "--end", "2026-01-09"), ("futures", "--date", "2026-01-05"), ("futures",), ("revenue", "--year", "2026", "--month", "12"))
    return (all(rc == 1 and not hit and "❌" in t and "export" not in t for rc, hit, t in (run(*a) for a in bad))
            and all(rc == 0 and hit and M.SITE_HINT in t for rc, hit, t in (run(*a) for a in good)))


if __name__ == "__main__":
    assert check_plan() and check_cli()
    assert not check_plan(lambda *a: {"events": None})
    print("test_iter286 OK")
