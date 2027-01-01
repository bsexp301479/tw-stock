"""第 237 輪測試：期交所官方 OpenAPI（R1303）、投信門檻（R1304）、圖例日期（R1305）、名詞（R1306）。執行：python3 tests/test_iter237.py"""
import contextlib
import io
import sys
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import test_iter28 as T28  # noqa: E402
from twstock.collectors import futures as F  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402

STK, HELP, EXP, APP = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/stock.js", "site/help.js", "twstock/export.py", "site/app.js"))
DAY = {"Date": "20261231", "Contract": "TX", "ContractMonth(Week)": "202701", "Open": "38425", "High": "39205", "Low": "38424", "Last": "38870", "Change": "-320",
       "Volume": "38445", "SettlementPrice": "38875", "OpenInterest": "122518", "TradingSession": "一般"}
DAY6 = [{**DAY, "ContractMonth(Week)": m} for m in ("202701", "202702", "202703", "202706", "202709", "202712")]   # 第 241 輪：日盤固定 6 個月份
NIGHT = {**DAY, "TradingSession": "盤後", "SettlementPrice": "NULL", "OpenInterest": "-", "High": "-"}
OI = {"Date": "20261231", "ContractCode": "小型臺指期貨", "Item": "外資及陸資", "TradingVolume(Long)": "98028", "TradingVolume(Short)": "97410", "TradingVolume(Net)": "618",
      "OpenInterest(Long)": "5", "OpenInterest(Short)": "83", "OpenInterest(Net)": "-78", "ContractValueofOpenInterest(Net)(Thousands)": "-160283"}


def check_parse():
    r = F.parse_daily([DAY, NIGHT, {**DAY, "ContractMonth(Week)": "202701W1"}, {**DAY, "ContractMonth(Week)": "202701/202702"}, {**DAY, "Contract": "MTX"}])
    o = F.parse_institutional([OI, {**OI, "ContractCode": "電子期貨"}])
    return (len(r) == 2 and r[0] == {"trade_date": "2026-12-31", "commodity_id": "TX", "contract_month": "202701", "session": "DAY", "open_price": 38425.0, "high_price": 39205.0,
                                     "low_price": 38424.0, "close_price": 38870.0, "change": -320.0, "volume": 38445, "settlement": 38875.0, "open_interest": 122518}
            and (r[1]["session"], r[1]["settlement"], r[1]["open_interest"], r[1]["high_price"]) == ("NIGHT", None, None, None)
            and o == [{"trade_date": "2026-12-31", "commodity_id": "MXF", "investor": "foreign", "long_trade": 98028, "short_trade": 97410, "net_trade": 618,
                       "long_oi": 5, "short_oi": 83, "net_oi": -78, "net_oi_amount": -160283}])


def check_format():
    for bad in ([], {"x": 1}, [DAY, {**DAY, "Date": "20261230"}]):
        with mock.patch.object(F, "request", lambda *a, **k: bad):
            try:
                F.fetch_openapi(F.API_DAILY)
                return False
            except FetchError:
                pass
    return True


def _run(start, end, old=None):
    """→ (寫入的日期, 向原網站問的起迄, 是否失敗)"""
    wrote, asked = [], []

    def req(method, url, **k):
        if "openapi" in url:
            return DAY6
        assert k["isolated"] is True
        asked.append((k["data"]["queryStartDate"], k["data"]["queryEndDate"]))
        raise FetchError("403")
    with mock.patch.object(F, "request", req), mock.patch.object(F.db, "connect", mock.MagicMock()), mock.patch.object(F, "load_closed", lambda c: {date(2027, 1, 1)}), \
            mock.patch.object(F, "merge_futures", lambda c, rows: wrote.extend(sorted({r["trade_date"] for r in rows}))), contextlib.redirect_stdout(io.StringIO()):
        try:
            F.collect_futures(start, end, older=True)
            return wrote, asked, False
        except FetchError:
            return wrote, asked, True


def check_flow():
    D = date
    return (_run(D(2026, 12, 31), D(2026, 12, 31)) == (["2026-12-31"], [], False)
            and _run(D(2026, 12, 30), D(2027, 1, 4)) == (["2026-12-31"], [("2026/12/30", "2026/12/30")], True)        # 先寫入最新一天，再補舊的
            and _run(D(2027, 1, 1), D(2027, 1, 4)) == ([], [], False)                                                    # 官方還沒更新：不寫、不問
            and _run(D(2026, 12, 29), D(2026, 12, 30)) == ([], [("2026/12/29", "2026/12/30")], True))


def check_legend():
    i = STK.index("  const at = (a, i) =>")
    line = STK[i:STK.index("\n", i)]
    o = T28._node("const last = 3;\n" + line + "\nconsole.log(JSON.stringify([at([null, null, null, null], 3), at([1, 2, null, null], 3), at([1, null, 2, 3], 1)]));")
    return o is None or o == [3, 1, 1]


def check_night(app=APP):
    i = app.index("    const from = [...F.d")
    line = app[i:app.index("\n", i)]
    o = T28._node("""const g = (d, all, n) => { const F = { d }, N = { date: n }, App = { latest: all && { dates: all } };
""" + line + """
  return from; };
console.log(JSON.stringify([g(['2026-12-29', '2026-12-31'], ['2026-12-30', '2026-12-31'], '2026-12-31'), g(['2026-12-29'], null, '2026-12-31'), g(['2026-12-31'], ['2026-12-31'], '2026-12-31') ?? null]));""")
    return o is None or o == ["2026-12-30", "2026-12-29", None]


def test_all():
    assert check_night()
    assert check_parse() and check_format() and check_flow() and check_legend()
    assert "L.dates.filter(d => d > O.prev && d < O.date)" in APP and "沒有收到資料，增減是和 ${md(O.prev)} 比" in APP
    assert "t5, a5 = float(sum(trust[i5:i + 1])), sum(float(x or 0)" in EXP
    for w in ("EPS 是每股盈餘", "毛利率 =（營收 − 營業成本）÷ 營收", "ROE 是股東權益報酬率", "1 張 = 1,000 股", "ETF 列表寫「中斷」", "之後的假日公告也算入"):
        assert w in HELP, w


if __name__ == "__main__":
    test_all()
    print("OK")
