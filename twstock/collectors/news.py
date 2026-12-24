"""
第 53 輪 F53-1：上市、上櫃重大訊息（證交所 OpenAPI t187ap04_L、櫃買 OpenAPI mopsfin_t187ap04_O）。
官方每次只提供一天的公告（不能回補）；collect --catch-up 依「出表日期」判斷要不要抓，休市日、週末也抓，寫入 material_news。
只存發言日、時間、主旨等短欄位，不讀、不存「說明」。鍵 = (市場, 代號, 發言日, 發言時間, 主旨)；不刪除，first_seen 只在新增時寫。
"""
import re
import unicodedata
from datetime import time, timedelta
from html import unescape

import pyodbc

from .. import db
from ..fetch import SchemaError, request
from .alerts import roc_date

_URLS = {"TWSE": "https://openapi.twse.com.tw/v1/opendata/t187ap04_L",
         "TPEx": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap04_O"}
# (代號, 名稱, 出表日期)；其餘欄名兩市場相同。上市「主旨 」欄名結尾有空白，比對前每個鍵先 strip()
_FIELDS = {"TWSE": ("公司代號", "公司名稱", "出表日期"), "TPEx": ("SecuritiesCompanyCode", "CompanyName", "Date")}
_LABEL = {"TWSE": "上市", "TPEx": "上櫃"}


def _time(s):
    """1～6 碼數字（補 0 到 6 碼）或 HH:MM:SS → time；其他寫法或超出範圍 → None。"""
    s = str(s or "").strip()
    if re.fullmatch(r"\d{1,6}", s):
        s = s.zfill(6)
        h, m, x = int(s[:2]), int(s[2:4]), int(s[4:])
    elif re.fullmatch(r"\d{2}:\d{2}:\d{2}", s):
        h, m, x = (int(v) for v in s.split(":"))
    else:
        return None
    return time(h, m, x) if h < 24 and m < 60 and x < 60 else None


def parse_news(market: str, data) -> tuple:
    """官方回應 → (出表日期, rows, 略過列數)。空陣列 → (None, [], 0)；不是陣列、缺必要欄、出表日期全部解析不到 → SchemaError。
    rows = [{code, name, speak_date, speak_time, subject, clause, fact_date}]；同一則（主旨以 NFKC＋casefold 比較）只留最後一列。"""
    c_code, c_name, c_out = _FIELDS[market]
    if not isinstance(data, list):
        raise SchemaError(f"{market} 重大訊息回應不是陣列")
    if not data:
        return None, [], 0
    if not isinstance(data[0], dict):
        raise SchemaError(f"{market} 重大訊息欄位不符：{data[0]!r}"[:200])
    first = {k.strip() for k in data[0]}
    if not all(k in first for k in (c_code, "發言日期", "發言時間", "主旨", c_out)):
        raise SchemaError(f"{market} 重大訊息欄位不符：{list(data[0])}")
    outs, out, skipped = [], {}, 0
    for raw in data:
        if not isinstance(raw, dict):
            skipped += 1
            continue
        r = {k.strip(): v for k, v in raw.items()}
        if (o := roc_date(r.get(c_out))) is not None:
            outs.append(o)
        code, subject = str(r.get(c_code) or "").strip(), str(r.get("主旨") or "").strip()
        sd, st = roc_date(r.get("發言日期")), _time(r.get("發言時間"))
        if not code or len(code) > 10 or not subject or len(subject) > 400 or sd is None or st is None:
            skipped += 1
            continue
        name, clause = str(r.get(c_name) or "").strip(), str(r.get("符合條款") or "").strip()
        fd = roc_date(r.get("事實發生日"))
        out[(code, sd, st, unicodedata.normalize("NFKC", subject).casefold())] = {
            "code": code, "name": name if 0 < len(name) <= 40 else None, "speak_date": sd, "speak_time": st, "subject": subject,
            "clause": clause if 0 < len(clause) <= 40 else None,
            "fact_date": fd if fd is not None and (fd - sd).days <= 366 else None}        # 1201123 這種年份打錯的日子存 NULL
    if not outs:
        raise SchemaError(f"{market} 重大訊息出表日期無法解析")
    if min(outs) != max(outs):
        print(f"  ⚠️  {_LABEL[market]}重大訊息的出表日期不一致（{min(outs)} ～ {max(outs)}），以最晚的為準")
    return max(outs), list(out.values()), skipped


def fetch_news(market: str) -> tuple:
    return parse_news(market, request("GET", _URLS[market], isolated=True))


def collect_news(market: str, seen):
    """抓一個市場並 MERGE；seen = 抓取日（台灣日期）。官方沒有資料 → None（不記錄，下次執行再抓）；
    否則回傳 {"on": 抓取日, "t": 出表日期, "d": 最新發言日, "n": 筆數, "new": 新增筆數}。寫入失敗包成 RuntimeError（_guard 只印 ⚠️）。"""
    out_date, rows, skipped = fetch_news(market)
    if not rows and skipped:                                       # 第 53 輪 QA53-02：有資料但每一列都無法解析
        print(f"  ⚠️  {_LABEL[market]}重大訊息 {skipped:,} 筆都無法解析，下次執行再抓")
        return None
    if not rows:
        print(f"  📰 {_LABEL[market]}重大訊息：官方目前沒有資料（0 筆），下次執行再抓")
        return None
    j = db.to_json([{**r, "speak_date": r["speak_date"].isoformat(), "speak_time": r["speak_time"].isoformat(),
                     "fact_date": r["fact_date"] and r["fact_date"].isoformat()} for r in rows])
    try:
        conn = db.connect()
        try:
            got = conn.cursor().execute("""
                MERGE material_news AS t
                USING (SELECT * FROM OPENJSON(?) WITH (code NVARCHAR(10), name NVARCHAR(40), speak_date DATE, speak_time TIME(0),
                       subject NVARCHAR(400), clause NVARCHAR(40), fact_date DATE)) AS s
                ON t.market = ? AND t.code = s.code AND t.speak_date = s.speak_date AND t.speak_time = s.speak_time AND t.subject = s.subject
                WHEN MATCHED THEN UPDATE SET name = s.name, clause = s.clause, fact_date = s.fact_date, out_date = ?
                WHEN NOT MATCHED THEN INSERT (market, code, name, speak_date, speak_time, subject, clause, fact_date, out_date, first_seen)
                     VALUES (?, s.code, s.name, s.speak_date, s.speak_time, s.subject, s.clause, s.fact_date, ?, ?)
                OUTPUT $action;
            """, j, market, out_date, market, out_date, seen).fetchall()
            conn.commit()
        finally:
            conn.close()
    except pyodbc.Error as e:
        raise RuntimeError(f"material_news 寫入失敗（請確認已執行 setup-db）：{str(e).splitlines()[0][:120]}") from e
    new = sum(r[0] == "INSERT" for r in got)
    lo, hi = min(r["speak_date"] for r in rows), max(r["speak_date"] for r in rows)
    print(f"  📰 {_LABEL[market]}重大訊息 {len(rows):,} 筆（出表 {out_date}，發言日 {lo}{f' ～ {hi}' if hi != lo else ''}，新增 {new:,} 筆"
          + (f"，略過 {skipped:,} 筆無法解析" if skipped else "") + "）")
    return {"on": str(seen), "t": str(out_date), "d": str(hi), "n": len(rows), "new": new}


# ─── 第 54 輪 F54-1：公開資訊觀測站依日期查詢（t05st02，網頁自己用的 API，沒有說明文件；外層與欄名逐一檢查）─────
_MOPS_URL = "https://mops.twse.com.tw/mops/api/t05st02"
_MOPS_TITLES = ["發言日期", "發言時間", "公司代號", "公司名稱", "主旨", "詳細資料"]
_MOPS_MARKET = {"sii": "TWSE", "otc": "TPEx"}           # 興櫃 rotc、公開發行 pub 不收（D248）


def parse_mops_day(d, data) -> tuple:
    """依日期查詢的回應 → (rows, 略過列數)。只留上市、上櫃、發言日 = d 的列；興櫃、公開發行、DR（t59sb01_detail）、前一日晚上的列不收也不算略過。
    外層或欄名不符 → SchemaError；data 是空清單 → ([], 0)。rows = [{market, code, name, speak_date, speak_time, subject}]，欄位處理同 parse_news。"""
    res = data.get("result") if isinstance(data, dict) and data.get("code") == 200 else None
    tt = res.get("titles") if isinstance(res, dict) else None
    if not isinstance(tt, list) or [t.get("main") if isinstance(t, dict) else None for t in tt] != _MOPS_TITLES or not isinstance(res.get("data"), list):
        why = f"欄名 {tt!r}" if isinstance(res, dict) else f"code={data.get('code')!r}、message={data.get('message')!r}" if isinstance(data, dict) else type(data).__name__
        raise SchemaError(f"依日期查詢重大訊息格式不符：{why}"[:200])
    out, skipped = {}, 0
    for row in res["data"]:
        if not isinstance(row, list) or len(row) != 6 or not isinstance(row[5], dict) or not isinstance(row[5].get("parameters"), dict):
            skipped += 1
            continue
        mk, sd, st = _MOPS_MARKET.get(row[5]["parameters"].get("marketKind")), roc_date(row[0]), _time(row[1])
        if mk is None or row[5].get("apiName") == "t59sb01_detail" or (sd is not None and sd != d):
            continue
        code, name, s = (str(x or "").strip() for x in row[2:5])
        if not code or len(code) > 10 or not s or len(s) > 400 or sd is None or st is None:
            skipped += 1
            continue
        out[(mk, code, sd, st, unicodedata.normalize("NFKC", s).casefold())] = {
            "market": mk, "code": code, "name": name if 0 < len(name) <= 40 else None, "speak_date": sd, "speak_time": st, "subject": s}
    return list(out.values()), skipped


def fetch_mops_day(d) -> tuple:
    body = {"year": str(d.year - 1911), "month": f"{d.month:02d}", "day": f"{d.day:02d}"}
    return parse_mops_day(d, request("POST", _MOPS_URL, json=body, isolated=True))


def collect_news_day(d, seen, trading) -> dict:
    """依日期補抓一天（1 個請求、兩市場一起），只新增、不覆蓋（MERGE 沒有 WHEN MATCHED；條款、事實發生日存 NULL，出表日期存 d）。
    seen = 抓取日；trading = d 是否為交易日。回傳 {"n": 筆數, "new": 新增筆數, "ok": 可記錄}；交易日某市場 0 筆 → ok = False（下次再查）。"""
    rows, skipped = fetch_mops_day(d)
    new = 0
    if rows:
        j = db.to_json([{**r, "speak_date": r["speak_date"].isoformat(), "speak_time": r["speak_time"].isoformat()} for r in rows])
        try:
            conn = db.connect()
            try:
                got = conn.cursor().execute("""
                    MERGE material_news AS t
                    USING (SELECT * FROM OPENJSON(?) WITH (market NVARCHAR(4), code NVARCHAR(10), name NVARCHAR(40), speak_date DATE,
                           speak_time TIME(0), subject NVARCHAR(400))) AS s
                    ON t.market = s.market AND t.code = s.code AND t.speak_date = s.speak_date AND t.speak_time = s.speak_time AND t.subject = s.subject
                    WHEN NOT MATCHED THEN INSERT (market, code, name, speak_date, speak_time, subject, clause, fact_date, out_date, first_seen)
                         VALUES (s.market, s.code, s.name, s.speak_date, s.speak_time, s.subject, NULL, NULL, ?, ?)
                    OUTPUT $action;
                """, j, d, seen).fetchall()
                conn.commit()
            finally:
                conn.close()
        except pyodbc.Error as e:
            raise RuntimeError(f"material_news 寫入失敗（請確認已執行 setup-db）：{str(e).splitlines()[0][:120]}") from e
        new = sum(r[0] == "INSERT" for r in got)
    a, b = (sum(r["market"] == mk for r in rows) for mk in ("TWSE", "TPEx"))
    print(f"  📰 依日期補抓重大訊息 {d}：上市 {a:,} 筆、上櫃 {b:,} 筆，新增 {new:,} 筆" + (f"，略過 {skipped:,} 筆無法解析" if skipped else ""))
    zero = [_LABEL[mk] for mk, n in (("TWSE", a), ("TPEx", b)) if not n]
    if trading and zero:
        print(f"  ⚠️  依日期補抓重大訊息 {d} 是交易日，但{'、'.join(zero)} 0 筆，先不記錄，下次執行再查")
    return {"n": a + b, "new": new, "ok": not (trading and zero)}


# ─── 第 147 輪：依日期補抓的公告沒有條款與事實發生日；法說會的公告逐則查詳細資料，只補這兩欄 ─────
_IR_SUBJECT = re.compile("法人說明會|法說會|受邀|邀請參加|投資論壇|投資人說明會|投資人會議|法人投資說明會|法人座談會|業績發表會|Roadshow", re.I)      # 主旨先解碼（&#12040; 這類字）再比對
_DETAIL_TITLES = ["序號", "發言日期", "發言時間", "發言人", "發言人職稱", "發言人電話", "主旨", "符合條款", "事實發生日", "說明"]


def parse_mops_detail(data) -> tuple:
    """一則公告的詳細資料 → (條款, 事實發生日)，寫法同 parse_news；格式不符 → SchemaError。發言人、電話、說明不讀、不存。"""
    res = data.get("result") if isinstance(data, dict) and data.get("code") == 200 else None
    tt, rows = (res.get("titles"), res.get("data")) if isinstance(res, dict) else (None, None)
    if not isinstance(tt, list) or [t.get("main") if isinstance(t, dict) else None for t in tt] != _DETAIL_TITLES or not isinstance(rows, list) or not rows \
            or not isinstance(rows[0], list) or len(rows[0]) != 10 or not (c := str(rows[0][7] or "").strip()).isdigit():
        raise SchemaError("重大訊息詳細資料格式不符")
    sd, fd = roc_date(rows[0][1]), roc_date(rows[0][8])
    return f"第{int(c)}款", fd if fd is not None and sd is not None and (fd - sd).days <= 366 else None


def fill_ir_dates(today, days=14) -> int:
    """近 days 天依日期補抓、沒有條款的法說會公告：每個發言日查 1 次清單、每則查 1 次詳細資料，補 clause、fact_date。回傳補了幾則。
    每則各自寫入；某一則格式不符先跳過、最後才丟出；連線失敗立刻丟出。已補的留著，之後有收重大訊息的那次（通常是隔天）只查剩下的。資料庫錯誤包成 RuntimeError（_guard 只印 ⚠️）。"""
    try:
        return _fill_ir_dates(today, days)
    except pyodbc.Error as e:
        raise RuntimeError(f"material_news 讀寫失敗：{str(e).splitlines()[0][:120]}") from e


def _fill_ir_dates(today, days) -> int:
    conn, bad = db.connect(), None
    try:
        cur = conn.cursor()
        need = {}
        for i, mk, code, sd, st, s in cur.execute("SELECT id, market, code, speak_date, speak_time, subject FROM material_news WHERE clause IS NULL AND speak_date >= ? ORDER BY speak_date, id",
                                                  today - timedelta(days=days)).fetchall():
            if _IR_SUBJECT.search(unicodedata.normalize("NFKC", unescape(s))):
                need.setdefault(sd, {})[(mk, code, st, unicodedata.normalize("NFKC", s.strip()).casefold())] = i
        conn.rollback()
        n = 0
        for d, want in need.items():
            data = request("POST", _MOPS_URL, json={"year": str(d.year - 1911), "month": f"{d.month:02d}", "day": f"{d.day:02d}"}, isolated=True)
            parse_mops_day(d, data)                                 # 檢查格式
            for r in data["result"]["data"]:
                if not isinstance(r, list) or len(r) != 6 or not isinstance(r[5], dict) or r[5].get("apiName") != "t05st02_detail" or roc_date(r[0]) != d:
                    continue
                q = r[5].get("parameters") or {}
                i = want.pop((_MOPS_MARKET.get(q.get("marketKind")), str(r[2]).strip(), _time(r[1]), unicodedata.normalize("NFKC", str(r[4]).strip()).casefold()), None)
                if i is None:
                    continue
                x = request("POST", _MOPS_URL + "_detail", json=q, isolated=True)
                try:
                    clause, fd = parse_mops_detail(x)
                    if str(x["result"].get("companyId") or q.get("companyId")) != str(r[2]).strip():
                        raise SchemaError(f"重大訊息詳細資料不是 {r[2]} 的")
                except SchemaError as e:
                    bad = e
                    continue
                cur.execute("UPDATE material_news SET clause = ?, fact_date = ? WHERE id = ? AND clause IS NULL AND fact_date IS NULL", clause, fd, i)
                conn.commit()
                n += 1
    finally:
        conn.close()
    if need:
        print(f"  📰 補法說會日期 {n:,} 則" + (f"，{k:,} 則在官方清單找不到" if (k := sum(map(len, need.values()))) else ""))
    if bad:
        raise bad
    return n
