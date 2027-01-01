"""第 254 輪測試：資金象限用沒有四捨五入的金額分類、說法。不連網、不連資料庫。執行：python3 tests/test_iter254.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock.analysis import flow  # noqa: E402

APP, HELP, FLOW = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/app.js", "site/help.js", "twstock/analysis/flow.py"))


def test_all():
    assert [flow.quadrant(x, y) for x, y in ((0, 0), (-0.004, -0.001), (-0.004, 0.001), (1, -1))] == ["漲潮", "退潮", "觀望", "輪動"]
    assert '"quadrant": quadrant(x, y),' in FLOW and "last[0]" not in FLOW
    assert "加速流" not in APP and "流入加速" not in APP and "流出加速" not in APP and "且加速" not in HELP
    assert "常常一兩天就換類，不代表之後的漲跌。</div>" in APP and "常常一兩天就換類，不代表之後的漲跌。" in HELP
    assert APP.count("主動 ETF 合計增減了什麼") == 2                       # 標題和名詞連結要一樣


if __name__ == "__main__":
    test_all()
    print("OK")
