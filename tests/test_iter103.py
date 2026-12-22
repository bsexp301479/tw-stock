"""第 103 輪：復華投信主動 ETF 持股（parse_fuh、設定、請求網址、畫面文字）。數字取自 2026-12-22 抓到的實際檔案，只刪減列數。"""
import io
import sys
from datetime import date
from pathlib import Path
from unittest import mock

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twstock import health  # noqa: E402
from twstock.collectors import holdings  # noqa: E402
from twstock.fetch import SchemaError  # noqa: E402

D, POST, LATER = date(2026, 4, 15), date(2026, 4, 17), date(2026, 4, 20)
HEAD = ["證券代號", "證券名稱", "股數", "金額", "權重(%)"]


def book(day="2026/04/15", nav="2,868,893,696", units="178,609,000", body=None):
    wb, buf = openpyxl.Workbook(), io.BytesIO()
    for r in [["復華（證劵代碼：00998A）"], [], [f"日期: {day}"], ["基金資產淨值"], [nav], ["基金在外流通單位數"], [units], ["基金每單位淨值"], [16.06], []] + (body or [
            HEAD, ["2890", "永豐金融", 311, "11,087", "0.007%"], ["GLE FP", "法國興業銀行", "26,000", "62,690,367", "0.973%"], [],
            ["ETF代號", "ETF名稱", "單位數", "金額", "權重(%)"], ["REM US", "iShares", "440,000", "229,334,279", "3.561%"], [],
            ["期貨代號", "期貨名稱", "口數", "金額", "權重(%)"], ["FESB202606", "202606 歐盟STOXX銀行指數期貨", "1,017", "501,603,689", "17.480%"]]):
        wb.active.append(r)
    wb.save(buf)
    return buf.getvalue()


def raises(content):
    try:
        holdings.parse_fuh(content, D, POST, LATER)
    except SchemaError:
        return True
    return False


def test_parse():
    s, rows = holdings.parse_fuh(book(), D, POST, LATER)
    assert s == {"hold_date": "2026-04-15", "post_date": "2026-04-17", "nav": 2868893696.0, "units": 178609000, "nav_unit": 16.06, "n_stocks": 3,
                 "stock_weight": 4.54, "futures_lots": 1017, "futures_amount": 501603689.0, "edited_at": None}
    assert [(r["asset_type"], r["code"], r["month"], r["shares"], r["amount"], r["weight"]) for r in rows] == [
        ("ST", "2890", "", 311, 11087.0, 0.01), ("ST", "GLE FP", "", 26000, 62690367.0, 0.97),
        ("ST", "REM US", "", 440000, 229334279.0, 3.56), ("GD", "FESB", "2026/06", 1017, 501603689.0, 17.48)]


def test_gap():
    none = '"查無資料"'.encode()
    for content in (none, book(nav="0", units="0"), book(units="0")):                    # 海外休市的兩種回應
        assert holdings.parse_fuh(content, D, POST, POST) is None         # 生效日當天還不能確定
        assert holdings.parse_fuh(content, D, POST, LATER) == holdings.Gap("A", D, POST, None)


def test_schema():
    assert raises(b"<html>Forbidden</html>") and raises(book(day="2026/04/14"))
    assert raises(book()[:len(book()) // 2]) and raises("<html>查無資料</html>".encode())                # QA103-1、6
    assert raises(book(body=[HEAD, ["2330", None, "1", "1", "1%"]])) and raises(book(body=[[HEAD[0], HEAD[1], HEAD[3], HEAD[2], HEAD[4]], ["2330", "台積電", "1", "1", "1%"]]))
    assert raises(book(body=[["期貨代號", "期貨名稱", "口數", "金額", "權重(%)"], ["TX202612", "台指期", "1", "1", "1%"]]))    # 沒有股票
    assert raises(book(body=[HEAD])) and raises(book(body=[["債券代號", "債券名稱", "面額", "金額", "權重(%)"]]))
    assert raises(book(body=[HEAD, ["2330", "台積電", "1", "1", "1%"], ["債券代號", "債券名稱", "面額", "金額", "權重(%)"]]))


def test_config_and_request():
    H = {c: f for c, f in health.HOLDINGS.items() if f.trust == "復華"}
    assert {c: (f.fund, f.delay, f.since) for c, f in H.items()} == {
        "00991A": ("ETF23", 0, date(2025, 12, 18)), "00998A": ("ETF24", 1, date(2026, 4, 15)),
        "00409A": ("ETF26", 1, date(2026, 9, 2)), "00418A": ("ETF27", 0, date(2026, 11, 11))}
    with mock.patch.object(holdings, "request", return_value=mock.Mock(content=book())) as req:
        s, _ = holdings.fetch_holdings("00998A", D, set())
    assert req.call_args == mock.call("GET", "https://www.fhtrust.com.tw/api/assetsExcel/ETF24/20260415", expect_json=False)
    assert s["post_date"] == "2026-04-17"
    with mock.patch.object(holdings, "request", return_value=mock.Mock(content='"查無資料"'.encode())):
        assert holdings.fetch_holdings("00998A", D, set()) == holdings.Gap("A", D, POST, None)            # 有傳今天的日期


def test_weight_sum():
    rows = [[str(c), "名", "1", "1", "0.004%"] for c in range(1101, 1111)]
    s, got = holdings.parse_fuh(book(body=[HEAD] + rows), D, POST, LATER)
    assert s["stock_weight"] == 0.04 and got[0]["weight"] == 0.0                                       # 先加總再捨入


def test_export_name():
    assert "COALESCE(s.stock_name, h.name)" in (ROOT / "twstock" / "export.py").read_text(encoding="utf-8")


def test_text():
    n = len(health.HOLDINGS)
    stk = (ROOT / "site" / "stock.js").read_text(encoding="utf-8")
    assert f"目前只含統一、群益、復華投信 {n} 檔主動 ETF" in stk and "只含統一、群益、復華已收的國內主動 ETF" in stk
    assert "目前是統一、群益、復華）" in (ROOT / "site" / "help.js").read_text(encoding="utf-8")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("✅", name)
