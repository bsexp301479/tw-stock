"""第 307 輪測試：未實現損益寫明不含已領的股利；「折價」「收益平準金」搜尋得到。不連網、不連資料庫。執行：python3 tests/test_iter307.py"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP, HELP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "help.js"))


def test_note():
    """個股頁頁首、自選頁、今日頁的自選卡三處都寫。"""
    rows = [l for l in APP.splitlines() if "已扣出售手續費與" in l]
    assert len(rows) == 3 and all("稅，不含已領的股利" in l for l in rows)


def test_search():
    assert "SYN.push(['pm', '折價'], ['issuer', '收益平準金']);" in APP
    row = next(l for l in HELP.splitlines() if l.startswith("    ['issuer'"))
    assert "收益平準金是申購價金裡" in row and "不是額外的獲利" in row and "本站沒有收錄" in row


if __name__ == "__main__":
    for f in (test_note, test_search):
        f()
    print("test_iter307 OK")
