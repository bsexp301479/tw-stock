"""第 247 輪測試：只賣一部分持股的成本、K 線換算前的當天收盤、損益兩平的搜尋。不連網、不連資料庫。執行：python3 tests/test_iter247.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter41 as T41  # noqa: E402

TL, STK, APP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("tools.js", "stock.js", "app.js"))


def check_part(src=TL):
    """A247-1：持股 3,000 股、成本 200。賣 1,000 股不再加買入手續費；股數比持股多、價格不同照一般買入；存回按鈕只在第 1 筆是全部持股時出現。"""
    st = lambda *rows: {**T41._st(rows=rows, cur="224.5"), "h": "200|3000"}
    o = T41._out([st(("200", "3000")), st(("200", "1000")), st(("200.00", "3000"), ("210", "1000")), st(("200", "1000"), ("210", "1000")), st(("200", "4000")), st(("201", "1000"))], src, {"code": "2317"})
    if o is None:
        return True
    big = lambda h: re.search(r'平均成本（含手續費）.*?<b class="tl-big">([\d.,]+)', h).group(1)
    r = [(big(h), 'id="tlAcS"' in h, "持股的一部分" in h, "不再加計" in h, "不含部分出售" in h) for h in o]
    want = [("200.00", False, False, True, True), ("200.00", False, True, True, False), ("202.57", True, False, True, True),
            ("205.15", False, True, True, False), ("200.29", False, False, False, True), ("201.29", False, False, False, True)]
    left = ["出售後還有 2,000 股，平均成本不變" in h for h in o]
    return (r == want and left == [False, True, False, False, False, False]) or (r, left)


def test_all():
    assert check_part() is True, check_part()
    assert check_part(TL.replace(" || !i && left > 0]", "]")) is not True and check_part(TL.replace("(!left && held && ", "(held && ")) is not True
    assert "rc: k === 1 ? null : P.c[i]," in STK and "mode === '日' && raw[i].rc != null && pfmt(raw[i].rc) !== pfmt(C[i]) ? `（當天 " in STK      # A247-2（數字在瀏覽器核對）
    assert "['#/tools/dt', '損益兩平、試算', '交易成本'], ['#/tools/ac', '賣掉、賣一部分', '平均成本']" in APP


if __name__ == "__main__":
    test_all()
    print("OK")
