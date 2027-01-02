"""第 297 輪測試：主動 ETF 持有的股票配股除權時，除權日以前的股數換成配股後的股數。不連網、不連資料庫。執行：python3 tests/test_iter297.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twstock.export import hold_adjust  # noqa: E402

D = [date(2026, 9, i) for i in (1, 2, 3)]


def run(*evs, q=(1000, 1100, 1100), dates=D, kind="ST"):
    held = {d: {(kind, "6669"): ("緯穎", x, 5.0)} for d, x in zip(D, q)}
    hold_adjust({"00981A": (dates, None, held)}, {"6669": list(evs)})
    return [held[d][(kind, "6669")][1] for d in D]


def ev(d=D[1], t="權", k="s", a=(10.0, None, None), p=110.0):
    return {"d": d, "t": t, "k": k, "p": p, "r": 100.0, "a": a, "src": "TWT49U"}


def test_adjust():
    assert run(ev()) == [1100] * 3                                                       # 上市純配股：110 ÷ (110 − 10) = 1.1 倍，增減變成 0
    assert run(ev(t="權息", a=(12.0, 2.0, 100.0))) == [1100] * 3                          # 有每千股配股（上櫃，或用預告補到的）
    assert run(ev(), ev(d=D[2], a=(0, 0.0, 200.0)), q=(1000, 1100, 1320)) == [1320] * 3   # 連續兩次配股，倍數相乘
    assert run(ev(), q=(1000, 970, 970)) == [1100, 970, 970]                             # 真的減持看得出來


def test_keep():
    old = [1000, 1100, 1100]
    assert run(ev(t="權息")) == old and run(ev(k="sc")) == old and run(ev(k="c", t="權")) == old   # 沒有拆開、含現金增資、只有現金增資：不能確定倍數
    assert run(ev(t="息", k=None)) == old and run() == old
    assert run(ev(d=date(2026, 9, 4))) == old and run(ev(d=D[0])) == old                  # 最新持股日還沒到除權日；除權日在範圍之前
    assert run(ev(), kind="FS") == old                                                    # 海外股票同代號不換算


def test_wire():
    exp, app, stk = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/app.js", "site/stock.js"))
    assert "    holdings = _load_holdings(cur)\n    hold_adjust(holdings, events)\n" in exp
    assert app.count("配股除權前的張數已換成配股後的") == 4 and stk.count("配股除權前的張數已換成配股後的") == 1
    assert "配股會讓張數跳增" not in app + stk and "張數變化不全是買賣" not in stk          # 第 298 輪 R1443
    assert app.count("${by === 's-' ? '股東會、除權息等日子之前會停止融券") == 1                        # 第 299 輪 R1444：只有「融券減少」排行寫


if __name__ == "__main__":
    for f in (test_adjust, test_keep, test_wire):
        f()
    print("test_iter297 OK")
