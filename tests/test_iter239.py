"""第 239 輪測試：期貨的收集期限（R1312）。執行：python3 tests/test_iter239.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twstock import health as H  # noqa: E402
from twstock.collectors import catchup as C  # noqa: E402

D, N, W = date(2027, 1, 4), date(2027, 1, 5), "；期貨官方只給最新一天，最晚 01/05 中午前要收到，之後補不回來"


def line(key, status, day=D, **k):
    it = H.Item(key, H.SPEC[key].label, day, status, 0, ("missing", ""))
    return C.last_lines(**{**dict(result=status, items=[it], days=[date(2026, 12, 31), D], n=10, undated=0, aux=[], gap=None, offline=False, export="done", data_date=D, nxt=N), **k})[0]


def test_all():
    for key in H.LATEST_ONLY:
        assert line(key, H.PENDING).endswith(W) and line(key, H.ABNORMAL).endswith(W) and W in line(key, H.ABNORMAL, offline=True)
    assert W not in line("futures", H.OK) and W not in line("margin.TWSE", H.ABNORMAL) and W not in line("futures", H.ABNORMAL, day=date(2026, 12, 31))
    assert W not in line("futures", H.PENDING, nxt=None)
    src = (ROOT / "twstock" / "collectors" / "catchup.py").read_text(encoding="utf-8")
    assert "export, data_date, nxt)))" in src
    from twstock.tradingcal import trading_days
    assert next(iter(trading_days(date(2027, 1, 30), date(2027, 2, 28), {date(2027, 2, 1)}))) == date(2027, 2, 2)


if __name__ == "__main__":
    test_all()
    print("OK")
