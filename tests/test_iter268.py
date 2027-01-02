"""第 268 輪測試：兩段處置的標籤、股本變動後核對官方值、ETF 的 KD 與 RSI。不連網、不連資料庫。執行：python3 tests/test_iter268.py"""
import sys
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock import export  # noqa: E402

APP, STK, EXP = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/app.js", "site/stock.js", "twstock/export.py"))


def check_cap(f=export.cap_done):
    """每股淨值：收盤 50 ÷ 淨值比 2 = 25；權益 25,000 千元 ÷ 100 萬股 = 25。"""
    return (f(D("50"), D("2"), 1_000_000, 25_000) and f(50, 2, 1_040_000, 25_000) and not f(50, 2, 1_100_000, 25_000) and not f(50, 2, 4_000_000, 25_000)
            and not any(f(*a) for a in ((None, 2, 10**6, 25_000), (50, None, 10**6, 25_000), (50, 2, None, 25_000), (50, 2, 10**6, None), (50, 2, 10**6, -5), (50, 0, 10**6, 25_000))))


def check_wire(app=APP, stk=STK, src=EXP):
    return ("if x <= fund[code][3] and y), None), fund[code][1]," in src and "if not cap and not done and (uw :=" in src and src.index("cap = _cap_event(ev, latest_date)") < src.index("cap = None if done else cap") < src.index('{"capchg": cap}')
            and ": App.dspOver?.(e) ? `處置已結束" in app and "if (!E) onSeg('oscSeg'" not in stk and "E ? 'MACD'" not in stk)


def check_listed(f=export.cap_listed):
    """配股：新股上市前（沒有股數增加、或增加在事件以前）不算；減資、面額變更不看。"""
    g, k = {"d": "2026-09-01", "t": "權"}, {"d": "2026-09-01", "t": "權息"}
    return (not f(g, ()) and not f(k, [("2026-07-01", 1.5)]) and not f(g, [("2026-10-01", 1.02)]) and f(k, [("2026-10-01", 1.1)]) and f(g, [("2026-09-01", 1.1)])
            and f({"d": "2026-09-01", "t": "減"}, ()) and f({"d": "2026-09-01", "t": "調"}, ()) and "cap_listed(cap, jumps.get(code, ()))" in EXP)


if __name__ == "__main__":
    assert check_cap() and check_wire() and check_listed() and not check_listed(lambda c, j: True)
    assert not check_cap(lambda px, pb, n, e: True) and not check_wire(app=APP.replace(": App.dspOver?.(e) ?", ": e === end && App.dspOver?.(e) ?"))
    print("test_iter268 OK")
