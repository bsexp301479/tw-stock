"""第 295 輪測試：上市除權息的現金股利與配股，用和官方參考價對得上的除權息預告補。不連網、不連資料庫。執行：python3 tests/test_iter295.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twstock.export import div_years, notice_fill  # noqa: E402

D = date(2026, 12, 11)


def ev(**k):
    """除權息前收盤 100，現金 2 元、每股配 0.1 股 → 參考價 (100 − 2) ÷ 1.1 = 89.09，權值＋息值 10.909091。"""
    return {"d": D, "t": "權息", "p": 100.0, "r": 89.09, "src": "TWT49U", "k": "s", "a": (10.909091, None, None), **k}


def fill(e, *rows):
    notice_fill({"1101": [e]}, rows)
    return e["a"]


def test_fill():
    ok, old = ("1101", D, 2, .1, None, None), (10.909091, None, None)
    assert fill(ev(), ok) == (10.909091, 2.0, 100.0)
    for a, hit in ((10.90913, 1), (10.90917, 0), (None, 0)):                                               # 和官方的權值＋息值差 0.00005 元以內才補
        assert (fill(ev(a=(a, None, None)), ok) == (a, 2.0, 100.0)) == bool(hit)
    assert fill(ev(), ("1101", D, 1.995, .1, None, None)) == old                                           # 現金差半分錢也不補
    assert fill(ev(), ("1101", D, 2, 100, None, None)) == old and fill(ev(), ("1101", D, 2, None, None, None)) == old   # 單位弄錯、漏掉配股
    assert fill(ev()) == old and fill(ev(), ("1102", D, 2, .1, None, None)) == old and fill(ev(), ("1101", date(2026, 12, 10), 2, .1, None, None)) == old
    assert fill(ev(), ("1101", D, None, .1, None, None)) == old and fill(ev(), ("1101", D, 2, .1, .05, None)) == old    # 現金、認購價空白
    assert fill(ev(a=(12.173913, None, None), k="sc"), ("1101", D, 2, .1, .05, 60)) == (12.173913, 2.0, 100.0)   # 同時有現金增資
    assert fill(ev(k="c"), ok) == old and fill(ev(k=None), ok) == old                                      # 只有現金增資、只有現金
    assert fill(ev(src="exDailyQ", a=(10.91, 1.9, 99.0)), ok) == (10.91, 1.9, 99.0)                       # 上櫃照官方


def test_round():
    """第 296 輪 R1441：配股數不留浮點尾數、現金最多 6 位小數（試算頁帶入的上限）。"""
    for cash, ratio, want in ((2, .1888, (2.0, 188.8)), (1.01209612, .05388213, (1.012096, 53.88213))):
        a = round(100 - (100 - cash) / (1 + ratio), 6)
        assert fill(ev(a=(a, None, None)), ("1101", D, cash, ratio, None, None))[1:] == want


def test_years():
    y = lambda a: div_years([ev(a=a)])  # noqa: E731
    new, old = str(y((10.91, 2.0, 100.0))), str(y((10.91, None, None)))
    assert new != old and "100" in new and "2.0" in new


def test_wire():
    exp, stk = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/stock.js"))
    assert exp.count("    notice_fill(events, cur.execute(") == 1 and "market = 'TWSE' AND is_etf = 0 AND ex_date <= ?" in exp
    assert stk.count("和除權息預告對得上的用預告的") == 2 and "r.t === '權息' && r.c == null ?" in stk


if __name__ == "__main__":
    for f in (test_fill, test_round, test_years, test_wire):
        f()
    print("test_iter295 OK")
