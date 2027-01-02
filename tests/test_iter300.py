"""第 300 輪測試：加權本益比的市值用當天的發行股數，面額變更前不放大。不連網、不連資料庫。執行：python3 tests/test_iter300.py"""
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twstock import export  # noqa: E402

DAYS = [date(2026, 1, 1) + timedelta(days=i) for i in range(4)]


def wpe(issued, shares=1000):
    """甲：第 3 天 1 拆 10（股價 100 → 10、本益比 50）；乙：不變，股價 10、100 股、本益比 10。"""
    rows = [(d, "TPEx", "A", 50.0, 1.0, 0.0, 100.0 if i < 2 else 10.0, issued[i]) for i, d in enumerate(DAYS)]
    rows += [(d, "TPEx", "B", 10.0, 1.0, 0.0, 10.0, None) for d in DAYS]

    class Cur:
        def execute(self, sql, *a):
            return iter([(d,) for d in reversed(DAYS)] if "DISTINCT TOP" in sql else rows[::-1])     # 查詢沒有排序，順序不影響結果
    return export._load_valuation(Cur(), {"A": shares, "B": 1000})[0]["TPEx"]["wpe"]


def test_split():
    w = wpe([100, 100, 1000, 1000])
    assert w["v"] == w["lo"] == w["hi"] == round(20000 / (10000 / 50 + 10000 / 10), 2)              # 拆分前後市值都是 1 萬，每天相同
    old = wpe([None] * 4)
    assert old["v"] == w["v"] and old["hi"] > w["hi"]                                               # 沒有發行股數照舊：拆分前放大成 10 倍，現值不變
    assert wpe([100, 100, 1000, None]) == w                                                         # 最後一天剛好沒有發行股數


def test_text():
    app = (ROOT / "site/app.js").read_text(encoding="utf-8")
    assert "本站以當時的發行股數計算" in app and "本站以目前股數計算" not in app


if __name__ == "__main__":
    for f in (test_split, test_text):
        f()
    print("test_iter300 OK")
