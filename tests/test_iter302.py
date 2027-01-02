"""第 302 輪測試：除權息前要持有到哪一天、個股頁標籤的字搜尋得到。不連網、不連資料庫。執行：python3 tests/test_iter302.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter39 as T39  # noqa: E402

T = T39.T
TOOLS, APP, HELP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("tools.js", "app.js", "help.js"))


def test_hold():
    """預告的三種寫法（有金額、金額待公告、含現金增資）都寫當天才買入的沒有。"""
    N = [{"d": "2027-01-05", "t": "息", "c": 2.8}, {"d": "2027-01-05", "t": "息", "c": None}, {"d": "2027-01-05", "t": "權", "c": 0, "sr": 0.1}, {"d": "2027-01-05", "t": "權息", "c": 2, "sr": 0.1}]
    o = T._node(T.HELPERS + "\n" + "const window = {};\n" + TOOLS + f"\nconsole.log(JSON.stringify({json.dumps(N, ensure_ascii=False)}.map(n => tlNx(n, true, false))));")
    if o is None:
        return
    for (ok, t), w in zip(o, ("股利", "股利", "認購權", "股利與認購權")):
        assert t.endswith(f"；01/05 當天才買入的沒有這次{w}，要在前一個交易日收盤時持有"), t
    assert [x[0] for x in o] == [True, False, False, False]
    assert "除權息日當天才買入的沒有這次股利，要在前一個交易日收盤時持有。" in APP


def test_search():
    for k, w in (("mstop", "停止融資、停止融券"), ("dt", "暫停先賣後買"), ("alert", "變更交易方法、全額交割")):
        assert APP.count(f"['{k}', '{w}']") == 1
    assert "原有的融券通常也要先買回來還" in HELP and "變更交易方法（俗稱全額交割）是另一種限制" in HELP


if __name__ == "__main__":
    for f in (test_hold, test_search):
        f()
    print("test_iter302 OK")
