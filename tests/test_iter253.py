"""第 253 輪測試：上漲機率的回測說法與門檻。不連網、不連資料庫。執行：python3 tests/test_iter253.py"""
import random
import sys
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter31 as T31  # noqa: E402
from twstock.analysis import forecast as FC  # noqa: E402
from twstock.tradingcal import trading_days  # noqa: E402


def _data(seed=1):
    days, r = trading_days(date(2025, 1, 1), date(2026, 6, 30), set()), random.Random(seed)
    return days, {d: {k: r.randint(-30000, 30000) for k in ("foreign", "trust", "dealer")} for d in days}, [r.choice((-1, 1, 1)) for _ in days]


def check_numbers():
    """R1353：新欄位和逐日的回測結果相同（攔下全部預測自己數）。"""
    days, oi, ch = _data()
    probs, real = [], FC._prob
    with mock.patch.object(FC, "_prob", lambda w, x: probs.append(real(w, x)) or probs[-1]):
        B = FC.build_forecast(oi, days, ch)["backtest"]
    ps = probs[:B["n"]]
    ys = [1 if c > 0 else 0 for c in ch[-B["n"]:]]
    i0 = days.index(date.fromisoformat(B["from"]))
    ys = [1 if ch[i0 + 1 + i] > 0 else 0 for i in range(B["n"])]
    hi = [y for p, y in zip(ps, ys) if p >= 0.55]
    return (B["up"], B["guess_up"], B["high_n"], B["high_up"], B["acc"]) == (
        round(sum(ys) / len(ys), 3), sum(p >= 0.5 for p in ps), len(hi), round(sum(hi) / len(hi), 3), round(sum((p >= 0.5) == bool(y) for p, y in zip(ps, ys)) / len(ys), 3)) or B


def check_future():
    """把後面的口數與漲跌改成亂數，前面的回測預測不變（沒有用到未來的資料）。"""
    days, oi, ch = _data()
    cut, n, got, real = len(days) - 40, [], [], FC._prob
    _, oi2, ch2 = _data(9)
    for o, c in ((oi, ch), ({d: (oi if i < cut else oi2)[d] for i, d in enumerate(days)}, [(ch if i < cut else ch2)[i] for i in range(len(days))])):
        probs = []
        with mock.patch.object(FC, "_prob", lambda w, x: probs.append(real(w, x)) or probs[-1]):
            n.append(FC.build_forecast(o, days, c)["backtest"]["n"])
        got.append(probs)
    k = n[0] - 41
    return n[0] == n[1] and k > 30 and got[0][:k] == got[1][:k] and got[0][k:] != got[1][k:]


def check_page():
    """R1352：602 天的門檻約 4.1 個百分點；高一點不算勝過，寫「沒有明顯勝過」；舊資料沒有新欄位時不寫那一句。"""
    h = [T31._run(a, 0.54) for a in (0.53, 0.545, 0.58, 0.60)]
    if h[0] is None:
        return True
    return ([("籌碼因子觀察" in x, "沒有勝過" in x, "沒有明顯勝過" in x, "未明顯勝過基準" in x, "大盤漲跌預測" in x) for x in h]
            == [(True, True, False, False, False), (True, False, True, True, False), (True, False, True, True, False), (False, False, False, False, True)]
            and "。機率寫 55% 以上的 370 天，實際上漲 <b>51.6%</b>（全部日子是 54.0%）" in h[0] and "共 602 天（580 天猜漲）：" in h[0] and "也不適用個股" in h[0] and "起點是平常的上漲比例" in h[3])


def test_all():
    for f in (check_numbers, check_future, check_page):
        r = f()
        assert r is True, (f.__name__, r)


if __name__ == "__main__":
    test_all()
    print("OK")
