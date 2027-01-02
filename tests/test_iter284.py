"""第 284 輪測試：處置／注意股、除權息事件連續收不到時，網站與 check 說清楚停在哪一天；補到後拿掉。不連網、不連資料庫。執行：python3 tests/test_iter284.py"""
import json
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
from twstock import export, health  # noqa: E402
from twstock.collectors import catchup  # noqa: E402

APP = (ROOT / "site/app.js").read_text(encoding="utf-8")
HEA = (ROOT / "twstock/health.py").read_text(encoding="utf-8")
CAT = (ROOT / "twstock/collectors/catchup.py").read_text(encoding="utf-8")
D = [date(2026, 12, x) for x in (28, 29, 30, 31)]
AT = lambda d, h: datetime(2026, 12, d, h)  # noqa: E731


def check_sources(f=health.late_sources):
    """R1416：處置／注意股少 2 天以上才列（只少當天 = 還沒公告）；除權息事件少 1 天就列；沒有紀錄不列。"""
    s = lambda at, ev: f({"alerts_at": at, "events_to": ev}, D)  # noqa: E731
    return (s(AT(31, 22), D[3]) == [] and s(AT(31, 15), D[3]) == [] and s(AT(30, 22), D[3]) == [] and s(AT(30, 15), D[3]) == ["處置／注意股停在 12/29"]
            and s(AT(28, 22), D[0]) == ["處置／注意股停在 12/28", "除權息事件停在 12/28"] and s(AT(31, 22), D[2]) == ["除權息事件停在 12/30"]
            and f({"alerts_at": None, "events_to": None}, D) == [] and f({"alerts_at": AT(28, 22), "events_to": D[0]}, []) == [])


def check_alert_late(f=export.alert_late):
    """R1416：最後收得到的那一天，不是一律前一個交易日。"""
    m = ("TWSE", "TPEx")
    return (f({}, m, AT(31, 15), D) == {"m": list(m), "d": "2026-12-30"} and f({}, m, AT(28, 22), D) == {"m": list(m), "d": "2026-12-28", "n": 1}
            and f({}, m, AT(20, 22), D) == {"m": list(m), "d": "2026-12-28", "n": 1} and f({}, m, None, D) == {"m": list(m), "d": "2026-12-30"} and f({}, m, AT(31, 20), D) is None)


def check_fixed(f=catchup.status_changed):
    """網站的提醒和現況不同 → 要匯出（第 285 輪 QA284-2：上一次補到卻沒有匯出成功，也會補）。"""
    with tempfile.TemporaryDirectory() as t, mock.patch.object(catchup, "SITE_DATA_DIR", Path(t)):
        out = []
        for late in ({}, {"late": ["除權息事件停在 12/28"]}):
            (Path(t) / "latest.json").write_text(json.dumps({"status": {"datasets": [], **late}}), encoding="utf-8")
            out += [f([], None), f([], None, []), f([], None, ["除權息事件停在 12/28"])]
        return out == [False, False, True, False, True, False]


def check_wire(app=APP, hea=HEA, cat=CAT):
    return (".map(x => x.m).concat(st.late || []);" in app and "之後的處置與注意公告沒有收到，這裡會少列" in app and '**({"late": late} if late else {}),' in hea
            and "if ev_to and len(days) > 1 and ev_to < days[-2]:" in hea and "if old := old_gaps(snap, now, n, closed):" in hea
            and "late = health.late_sources(load_state(cur), [d for d in days_ if d >= days_[-1] - timedelta(days=45)])" in cat and "health.site_closed(closed, data_date), late)" in cat)


class Cur:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, *a):
        return self

    def fetchall(self):
        return self.rows


def check_back(f=health.load_state):
    """第 285 輪 QA284-1：收齊後再補舊日期，除權息事件的日期、時間、筆數都留在最晚那一筆。"""
    row = lambda h, d, n: (AT(31, h), 1, json.dumps({"undated": {"events_to": d, "events": {"stocks": n}}}), "x", "new", 1.0)  # noqa: E731
    s = f(Cur([row(23, "2026-12-28", 1), row(22, "2026-12-31", 9), row(21, "2026-12-30", 5)]))
    return (s["events_to"], s["events_at"], s["events_n"]) == (D[3], AT(31, 22), {"stocks": 9})


if __name__ == "__main__":
    assert check_sources() and check_alert_late() and check_fixed() and check_wire() and check_back()
    assert not check_sources(lambda s, d: []) and not check_alert_late(lambda b, m, at, d: {"m": list(m), "d": str(d[-2])}) and not check_fixed(lambda *a: False) and not check_wire(app=APP.replace("(st.late || [])", "([])"))
    print("test_iter284 OK")
