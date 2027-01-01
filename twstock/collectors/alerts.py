"""
處置股與注意股（證交所、櫃買 OpenAPI，加上兩邊網站可指定日期的注意股查詢）。OpenAPI 只提供最近的公告，每天收一次、保留歷史。
"""
import re
from datetime import date, timedelta

from .. import db
from ..fetch import FetchError, is_valid_stock_code, request

# (網址, 類型, 代號欄, 公告日欄, 處置期間欄, 長文欄, 簡短原因欄)
_SOURCES = (
    ("https://openapi.twse.com.tw/v1/announcement/punish", "disposal",
     "Code", "Date", "DispositionPeriod", "Detail", "ReasonsOfDisposition"),
    ("https://openapi.twse.com.tw/v1/announcement/notice", "notice",
     "Code", "Date", None, "TradingInfoForAttention", None),
    ("https://www.tpex.org.tw/openapi/v1/tpex_disposal_information", "disposal",
     "SecuritiesCompanyCode", "Date", "DispositionPeriod", "DisposalCondition", "DispositionReasons"),
    ("https://www.tpex.org.tw/openapi/v1/tpex_trading_warning_information", "notice",
     "SecuritiesCompanyCode", "Date", None, "TradingInformation", None),
)
# 第 16 輪：上市注意股另查證交所網站「公布注意交易資訊」（上面的 OpenAPI notice 第 1～15 輪實測都只回傳空白佔位列）。
# 可指定日期區間，每天查最近 NOTICE_DAYS 天，漏收的日子會自動補上
TWSE_NOTICE = ("https://www.twse.com.tw/rwd/zh/announcement/notice", "notice", "證券代號", "日期", None, "注意交易資訊", None)
# 第 220 輪 C220-1（R1243）：上櫃也加查櫃買中心網站（OpenAPI 只有最近一天，隔天才收會漏；2026-12-30 就整天沒收到）
TPEX_NOTICE = ("https://www.tpex.org.tw/www/zh-tw/bulletin/attention", "notice", "證券代號", "公告日期", None, "注意交易資訊", None)
NOTICE_DAYS = 30
_TAG = re.compile(r"<[^>]+>")
_REASON = re.compile(r"處置原因：(.+?)。")
_MATCHING = re.compile(r"約每[^，。；;()（）]{1,5}分鐘撮合一次")


def roc_date(s):
    """民國日期 1151029、115/10/29、115.10.29 或 115年10月29日 → date；空白或格式不符回傳 None。"""
    s = str(s or "").strip().replace("年", "/").replace("月", "/").replace("日", "").replace(".", "/")
    if "/" in s:
        parts = s.split("/")
    elif s.isdigit() and len(s) == 7:
        parts = (s[:3], s[3:5], s[5:])
    else:
        return None
    try:
        y, m, d = (int(x) for x in parts)
        return date(y if y > 1911 else y + 1911, m, d)
    except ValueError:
        return None


def roc_period(s):
    """處置期間「115/10/28～115/11/03」或「1151030~1151105」→ (起日, 迄日)；無法解析為 (None, None)。"""
    parts = re.split(r"[～~]", str(s or ""))
    return (roc_date(parts[0]), roc_date(parts[1])) if len(parts) == 2 else (None, None)


def parse_alert(row, kind, code_f, date_f, period_f, text_f, reason_f):
    """單筆公告 → 寫入用 dict；非一般股票、佔位資料、日期無法解析時回傳 None。"""
    code, announce = str(row.get(code_f) or "").strip(), roc_date(row.get(date_f))
    if not is_valid_stock_code(code) or announce is None:
        return None
    text = _TAG.sub("", str(row.get(text_f) or ""))
    item = {"stock_code": code, "alert_type": kind, "announce_date": announce.isoformat(),
            "start_date": None, "end_date": None, "reason": None, "measure": None}
    if kind == "notice":
        item["reason"] = text.strip()[:1000] or None
        return item
    start, end = roc_period(row.get(period_f))
    if start is None or end is None:
        return None
    m = _REASON.search(text)
    matching = _MATCHING.search(text)
    item.update(start_date=start.isoformat(), end_date=end.isoformat(),
                reason=(m.group(1) if m else str(row.get(reason_f) or "").strip())[:1000] or None,
                measure="、".join(x for x in (matching and matching.group(0),
                                               "預收款券" if "全部之買進價金" in text else None) if x) or None)
    return item


def parse_twse_notice(data) -> list:
    """證交所網站注意股查詢回應（{stat, fields, data}）→ 寫入用 dict。
    stat 不是 OK（例如「沒有符合條件的資料」）當作 0 筆，由 alert_summary 提醒；回應不是 dict 才丟 FetchError。"""
    if not isinstance(data, dict) or not isinstance(data.get("data") or [], list):
        raise FetchError("上市注意股回應格式不符")
    if data.get("stat") != "OK":
        return []
    fields = data.get("fields") or []
    if data.get("data") and TWSE_NOTICE[5] not in fields:
        raise FetchError(f"上市注意股找不到「{TWSE_NOTICE[5]}」欄，官方欄位可能改過")
    return [a for a in (parse_alert(dict(zip(fields, r)), *TWSE_NOTICE[1:]) for r in data.get("data") or []) if a]


def fetch_twse_notice(end: date, days: int = NOTICE_DAYS) -> list:
    data = request("GET", TWSE_NOTICE[0], params={
        "querytype": "1", "stockNo": "", "selectType": "", "proceType": "", "sortKind": "STKNO", "response": "json",
        "startDate": f"{end - timedelta(days=days):%Y%m%d}", "endDate": f"{end:%Y%m%d}"})
    return parse_twse_notice(data)


def fetch_tpex_notice(end: date, days: int = NOTICE_DAYS) -> list:
    data = request("GET", TPEX_NOTICE[0], params={
        "startDate": f"{end - timedelta(days=days):%Y/%m/%d}", "endDate": f"{end:%Y/%m/%d}", "code": "", "type": "all", "response": "json"})
    t = (data.get("tables") or [None])[0] if isinstance(data, dict) else None
    if not isinstance(t, dict) or not isinstance(t.get("data"), list):
        raise FetchError("上櫃注意股回應格式不符")
    if t["data"] and TPEX_NOTICE[5] not in (t.get("fields") or []):
        raise FetchError(f"上櫃注意股找不到「{TPEX_NOTICE[5]}」欄，官方欄位可能改過")
    got = [a for a in (parse_alert(dict(zip(t.get("fields") or [], r)), *TPEX_NOTICE[1:]) for r in t["data"]) if a]
    if not got:          # QA221-1：30 天內一定有；讀不出來多半是欄名或日期寫法改了
        raise FetchError("上櫃注意股近 30 天沒有讀到任何一筆，官方欄位可能改過")
    return got


def fetch_alerts() -> list:
    """6 個來源全部抓完才回傳；每筆加上 market 供輸出分市場。
    上市注意（證交所網站）失敗只略過它並印警告，其他 4 個來源照常（第 17 輪 F17-1：每次查 30 天，下次收集會補上）；
    OpenAPI 4 個來源任一失敗仍整批不寫。"""
    try:
        rows = [dict(a, market="TWSE") for a in fetch_twse_notice(date.today())]
    except FetchError as e:
        print(f"  ⚠️ 上市注意股抓取失敗，本次略過（其他來源照常寫入；下次收集會補最近 {NOTICE_DAYS} 天）：{e}")
        rows = []
    try:
        rows += [dict(a, market="TPEx") for a in fetch_tpex_notice(date.today())]
    except FetchError as e:
        print(f"  ⚠️ 上櫃注意股（近 {NOTICE_DAYS} 天）抓取失敗，只寫入最新一天；下次收集會補：{e}")
    fetch_alerts.bad = []      # 第 209 輪 A209-2（R1210）：有資料、但欄名或日期寫法改了而讀不出來的處置股來源
    for url, kind, *fields in _SOURCES:
        data = request("GET", url)
        if not isinstance(data, list):
            raise FetchError(f"處置／注意股回應格式不符：{url}")
        market = "TWSE" if "twse" in url else "TPEx"
        got = [a for a in (parse_alert(r, kind, *fields) for r in data) if a]
        if kind == "disposal" and data and (any(f not in data[0] for f in fields[:3]) or
                                            not got and any(is_valid_stock_code(str(r.get(fields[0]) or "").strip()) for r in data)):
            fetch_alerts.bad.append("上市" if market == "TWSE" else "上櫃")
        rows += [dict(a, market=market) for a in got]
    # 同一檔同一天同類型只留一筆，避免 MERGE 同一列被更新兩次
    return list({(a["stock_code"], a["alert_type"], a["announce_date"]): a for a in sorted(rows, key=lambda a: bool(a["reason"]))}.values())      # 第 244 輪 R1335：同一筆時留下有原因的


def alert_summary(rows, days_label=False) -> list:
    """收集輸出：分市場筆數；某個來源 0 筆時加一行提醒（只提醒，不算失敗）。
    days_label：上市、上櫃注意數字後加「（近 30 天）」（第 17 輪 F17-1；collect_alerts 用，預設關閉讓輸出格式相容）。"""
    n = {(m, k): sum(a["market"] == m and a["alert_type"] == k for a in rows)
         for m in ("TWSE", "TPEx") for k in ("disposal", "notice")}
    out = [f"  🚨 處置 上市 {n['TWSE', 'disposal']}／上櫃 {n['TPEx', 'disposal']} 筆、"
           f"注意 上市 {n['TWSE', 'notice']}{f'（近 {NOTICE_DAYS} 天）' if days_label else ''}／上櫃 {n['TPEx', 'notice']}{f'（近 {NOTICE_DAYS} 天）' if days_label else ''} 筆（未在股票清單的代號不寫入）"]
    if n["TWSE", "notice"] == 0:
        out.append(f"  ⚠️ 上市注意股最近 {NOTICE_DAYS} 天 0 筆，來源可能異常，請檢查")
    if n["TPEx", "notice"] == 0:
        out.append("  ⚠️ 上櫃注意股 0 筆：若今天是交易日，請留意來源是否異常")
    return out


def write_alerts(rows) -> None:
    """MERGE 進 stock_alerts；只寫入 stocks 表已有的股票。"""
    if rows:
        conn = db.connect()
        try:
            conn.cursor().execute("""
                MERGE stock_alerts AS t
                USING (
                    SELECT st.stock_id, j.*
                    FROM OPENJSON(?) WITH (
                        stock_code NVARCHAR(10), alert_type NVARCHAR(10), announce_date DATE,
                        start_date DATE, end_date DATE, reason NVARCHAR(1000), measure NVARCHAR(200)
                    ) AS j
                    JOIN stocks st ON st.stock_code = j.stock_code
                ) AS s
                ON t.stock_id = s.stock_id AND t.alert_type = s.alert_type AND t.announce_date = s.announce_date
                WHEN MATCHED THEN UPDATE SET
                    start_date = s.start_date, end_date = s.end_date, reason = COALESCE(s.reason, t.reason), measure = COALESCE(s.measure, t.measure)
                WHEN NOT MATCHED THEN
                    INSERT (stock_id, alert_type, announce_date, start_date, end_date, reason, measure)
                    VALUES (s.stock_id, s.alert_type, s.announce_date, s.start_date, s.end_date, s.reason, s.measure);
            """, db.to_json(rows))
            conn.commit()
        finally:
            conn.close()


def collect_alerts(day=None) -> int:
    """6 個來源全部抓完才寫入。day（第 196 輪 B196-1，R1158）：這個交易日應該已有注意股；有市場是 0 筆 → 寫入收到的部分後丟 FetchError，不記成功，下次執行再抓。"""
    rows = fetch_alerts()
    write_alerts(rows)
    print("\n".join(alert_summary(rows, days_label=True)))
    miss = [n for m, n in (("TWSE", "上市"), ("TPEx", "上櫃")) if day and not any(a["market"] == m and a["alert_type"] == "notice" and str(a["announce_date"]) == str(day) for a in rows)]
    if bad := getattr(fetch_alerts, "bad", None):
        raise FetchError(f"{'、'.join(bad)}處置股有資料但讀不出來，官方欄位可能改過（其他部分已寫入），需要修改程式")
    if miss:
        raise FetchError(f"{'、'.join(miss)}注意股沒有 {day:%m/%d} 的資料，視為沒收到（收到的部分已寫入），下次執行 collect 會再抓")
    return len(rows)
