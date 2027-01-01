"""第 238 輪測試：期貨補不到的日子（R1307）、futures 指令（R1308）、不完整的官方資料（R1309）、籌碼因子的缺口（R1310）、畫面（R1311）。執行：python3 tests/test_iter238.py"""
import contextlib
import io
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import test_iter237 as T  # noqa: E402
from twstock import __main__ as M  # noqa: E402
from twstock import export, health as H  # noqa: E402
from twstock.analysis import forecast as FC  # noqa: E402
from twstock.collectors import futures as F  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402
from twstock.tradingcal import trading_days  # noqa: E402

APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")


def _snap(days, **skip):
    full = lambda s: {d: H.Row(10 ** 6, 10 ** 6, 10 ** 6, 10 ** 6) for d in trading_days(days[0] - timedelta(days=40), days[-1], set()) if d not in skip.get(s.key, ())}
    return {s.key: full(s) for s in H.SPECS}


def check_gone(h=H):
    now = datetime(2026, 12, 11, 18)
    D = H.due_days(now, 10, set())
    a, b = D[-3], D[-1]
    s = _snap(D, futures=(a,), futures_oi=(a,))
    line = h.gone_line(D, s)
    ok = h.outcome(h.evaluate(D, s, now)) == h.OK and h.missing_keys(a, ("futures",), s, H.medians(s)) == () and line.endswith(f"台指期、期貨法人 {a:%m/%d}") and "不算異常" in line
    s = _snap(D, futures=(a, b))                                                    # 最新一天缺：照舊，22:00 前尚未公布、之後異常、要查
    ok = ok and h.outcome(h.evaluate(D, s, now)) == h.PENDING and h.outcome(h.evaluate(D, s, now.replace(hour=23))) == h.ABNORMAL
    ok = ok and h.missing_keys(b, ("futures",), s, H.medians(s)) == ("futures",) and h.gone_line(D, s).endswith(f"：台指期 {a:%m/%d}")
    s = _snap(D, **{"sbl.TWSE": (a,)})                                              # 其他資料集不適用
    return ok and h.gone_line(D, s) is None and h.outcome(h.evaluate(D, s, now)) == h.ABNORMAL


def check_reject():
    oi9 = [{**T.OI, "ContractCode": c, "Item": w} for c in F.API_INSTI_NAME for w in F.INVESTOR]
    no = lambda d, *k: {x: v for x, v in d.items() if x not in k}
    if len(F.openapi_institutional(oi9)) != 9 or len(F.openapi_daily(T.DAY6 + [T.NIGHT])) != 7:
        return False
    for fn, bad in ((F.openapi_daily, []), (F.openapi_daily, [T.NIGHT]), (F.openapi_daily, [{**d, "Last": ""} for d in T.DAY6]), (F.openapi_daily, T.DAY6[1:]), (F.openapi_daily, [no(d, "Last") for d in T.DAY6]),
                    (F.openapi_daily, [{**d, "Contract": "TXX"} for d in T.DAY6]), (F.openapi_institutional, oi9[:8]), (F.openapi_institutional, oi9[:8] + [{**oi9[8], "OpenInterest(Net)": ""}]),
                    (F.openapi_institutional, [no(x, "Item") for x in oi9])):
        try:
            fn(bad)
            return False
        except FetchError as e:
            if "沒有寫入" not in str(e):
                return False
    with mock.patch.object(F, "request", lambda *a, **k: [{**T.DAY, "Date": "2026/12/31"}]):
        try:
            F.fetch_openapi(F.API_DAILY)
            return False
        except FetchError:
            return True


def check_nightly():
    """收集不問原網站；指令才問。"""
    asked = []
    req = lambda m, url, **k: T.DAY6 if "openapi" in url else asked.append(url)
    with mock.patch.object(F, "request", req), mock.patch.object(F.db, "connect", mock.MagicMock()), mock.patch.object(F, "load_closed", lambda c: set()), \
            mock.patch.object(F, "merge_futures", lambda *a: None), contextlib.redirect_stdout(io.StringIO()):
        return F.collect_futures(date(2026, 12, 28), date(2026, 12, 31)) == 6 and not asked


def check_cmd():
    got = []

    def bad(*a, older):
        raise FetchError("甲")
    with mock.patch.object(F, "collect_futures", bad), mock.patch.object(F, "collect_futures_institutional", lambda *a, older: got.append((a, older))):
        try:
            M.cmd_futures(SimpleNamespace(date=None, start=date(2026, 12, 28), end=date(2026, 12, 31), commodity="TX"))
            return False
        except FetchError as e:
            return got == [((date(2026, 12, 28), date(2026, 12, 31)), True)] and str(e).startswith("甲。官方 OpenAPI 只給最新一天")


def check_forecast():
    cur = [(d, c, i, None if (d, c) == (2, "MXF") else 10) for d in (1, 2) for c in ("TXF", "MXF", "TMF") for i in ("foreign", "trust", "dealer")]
    if FC.load_oi(SimpleNamespace(execute=lambda q: cur)) != {1: {k: 13.0 for k in ("foreign", "trust", "dealer")}}:
        return False
    days = trading_days(date(2025, 1, 1), date(2026, 3, 31), set())
    lost = days[-2]
    have = [d for d in days if d != lost]
    oi = {d: {"foreign": (i * 37) % 101, "trust": (i * 53) % 97, "dealer": (i * 29) % 89} for i, d in enumerate(have)}
    ch = [1 if (i * 7) % 5 > 2 else -1 for i in range(len(have))]
    a, b = FC.build_forecast(oi, have, ch), FC.build_forecast(oi, have, ch, [lost])
    return ("gap" not in a and b["gap"] == [str(lost)] and b["date"] == a["date"] == str(days[-1]) and [f["value"] for f in a["factors"]] == [f["value"] for f in b["factors"]]
            and a["backtest"]["n"] - b["backtest"]["n"] == 1 and a["backtest"]["to"] == str(days[-3]) != b["backtest"]["to"])


def check_gaps():
    D = [date(2026, 12, d) for d in (28, 29, 30, 31)]
    cur = SimpleNamespace(execute=lambda q: SimpleNamespace(fetchall=lambda: [(d,) for d in D]))
    return export.futures_gaps(cur, [str(d) for d in D if d.day != 30], {D[0]: 1, D[1]: 1, D[3]: 1}) == [D[2]] and export.futures_gaps(cur, [], {}) == []


def test_all():
    for f in (check_gone, check_reject, check_nightly, check_cmd, check_forecast, check_gaps):
        assert f(), f.__name__
    for w in ("・沒有收到 ${lost.map(md).join('、')}", "（和 ${md(L.futures_oi.prev)} 比）", "增減是和再前一天比", "rvs(rv.slice(0, 12))"):
        assert w in APP, w


if __name__ == "__main__":
    test_all()
    print("OK")
