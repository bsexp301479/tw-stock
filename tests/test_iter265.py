"""第 265 輪測試：搜尋「轉盈」找得到選股條件。不連網、不連資料庫。執行：python3 tests/test_iter265.py"""
import re
from pathlib import Path

APP = (Path(__file__).resolve().parent.parent / "site/app.js").read_text(encoding="utf-8")


def test_search():
    m = re.search(r"\['#/rank/screen\?et=1', '([^']+)', '([^']+)'\]", APP)
    assert m and "轉盈" in m.group(1) and {"轉虧為盈", "由虧轉盈", "開始賺錢"} <= set(m.group(2).split("、"))
    assert re.search(r"id: 'et'", APP), "選股沒有 et 條件"


if __name__ == "__main__":
    test_search()
    print("test_iter265 OK")
