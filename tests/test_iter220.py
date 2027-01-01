"""第 220 輪測試：上櫃注意股加查櫃買中心網站近 30 天（R1243）。不連網、不連資料庫。
執行：python3 tests/test_iter220.py"""
import io
import sys
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from twstock.collectors import alerts as A
from twstock.fetch import FetchError

F = ["編號", "證券代號", "證券名稱", "累計", "注意交易資訊", "公告日期", "收盤價", "本益比", "link"]
ROW = lambda c, d, t="累積漲幅達46%(第一款)<br>週轉率(第十款)": [1, c, "甲", 2, t, d, "1", "N/A", ""]
OK = {"tables": [{"fields": F, "data": [ROW("5353", "115/12/30"), ROW("5353", "115/12/31"), ROW("70001P", "115/12/31")]}], "stat": "ok"}


def run(tpex, old=None):
    """假官網：tpex = 櫃買網站的回應（FetchError 就丟出），其他來源照常。回傳 (列, 輸出, 櫃買網站的參數)。"""
    seen = []

    def req(method, url, **k):
        if url == A.TPEX_NOTICE[0]:
            seen.append(k["params"])
            if isinstance(tpex, Exception):
                raise tpex
            return tpex
        if url == A.TWSE_NOTICE[0]:
            return {"stat": "OK", "fields": ["證券代號", "日期", "注意交易資訊"], "data": [["2330", "115.12.30", "x(第一款)"]]}
        return old or [{"SecuritiesCompanyCode": "8272", "Date": "1151231", "TradingInformation": "y(第一款)"}] if "trading_warning" in url else []
    keep, A.request = A.request, req
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            rows = A.fetch_alerts()
            print("\n".join(A.alert_summary(rows, days_label=True)))
    finally:
        A.request = keep
    return rows, buf.getvalue(), seen


def test_rows():
    rows, out, seen = run(OK)
    got = sorted((a["market"], a["stock_code"], a["announce_date"]) for a in rows)
    assert got == [("TPEx", "5353", "2026-12-30"), ("TPEx", "5353", "2026-12-31"), ("TPEx", "8272", "2026-12-31"), ("TWSE", "2330", "2026-12-30")]      # 權證不寫；OpenAPI 的那一筆還在
    assert next(a for a in rows if a["stock_code"] == "5353")["reason"] == "累積漲幅達46%(第一款)週轉率(第十款)"
    assert "上市 1（近 30 天）／上櫃 3（近 30 天） 筆" in out and "⚠️" not in out
    a, b = (date(*map(int, seen[0][k].split("/"))) for k in ("startDate", "endDate"))
    assert len(seen) == 1 and (b - a).days == 30 and b == date.today()


def test_fail():
    """失敗、格式不符：印警告，其他來源照常；30 天內一筆都讀不出來（欄名改了、空清單）也算失敗。"""
    for bad in (FetchError("逾時"), {"tables": []}, [], {"stat": "ok"}, {"tables": [{"fields": F, "data": []}]}, {"tables": [{"fields": ["代號"] * 9, "data": OK["tables"][0]["data"]}]}):
        rows, out, _ = run(bad)
        assert sorted(a["stock_code"] for a in rows) == ["2330", "8272"] and "上櫃注意股（近 30 天）抓取失敗" in out, bad
    assert "抓取失敗" not in run(OK)[1]


if __name__ == "__main__":
    test_rows()
    test_fail()
    print("OK")
