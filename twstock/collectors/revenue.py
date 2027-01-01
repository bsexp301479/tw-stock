"""
月營收（整批下載：每個市場每月 1 個請求，單位千元）。

最新月份：證交所 / 櫃買 OpenAPI（t187ap05）
歷史月份：mopsov 彙總 CSV t21sc03_{民國年}_{月}.csv（同一檔含國內與外國企業）
"""
import csv
import io
from datetime import date

from .. import db
from ..fetch import FetchError, SchemaError, clean_number, request

_OPENAPI = {
    "TWSE": "https://openapi.twse.com.tw/v1/opendata/t187ap05_L",
    "TPEx": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O",
}
_MOPSOV_MARKET = {"TWSE": "sii", "TPEx": "otc"}


def _pct(val):
    v = clean_number(val)
    return round(v, 2) if v is not None and -99999999.99 <= v <= 99999999.99 else None      # 第 209 輪 A209-1（R1209）：超過 DECIMAL(10,2) 存 NULL，不讓一家公司停掉整次收集


def _record(r: dict) -> dict:
    return {
        "revenue":     clean_number(r.get("營業收入-當月營收"), int),
        "revenue_mom": _pct(r.get("營業收入-上月比較增減(%)")),
        "revenue_yoy": _pct(r.get("營業收入-去年同月增減(%)")),
        "prev":        clean_number(r.get("營業收入-上月營收"), int),       # 第 163 輪：公司更正過的上月營收，只給 _revise 用
        "ytd_revenue": clean_number(r.get("累計營業收入-當月累計營收"), int),   # 第 168 輪 R990：官方累計，累計年增在匯出時相除
        "ytd_prev":    clean_number(r.get("累計營業收入-去年累計營收"), int),
    }


def fetch_monthly_revenue(market: str, year: int, month: int, need=()) -> dict:
    """{股票代號: {revenue, revenue_mom, revenue_yoy}}；尚未公布回傳 {}。
    need = 上個月有、這個月還沒有的代號：OpenAPI 已是這個月但缺這些公司或營收空白時，再抓同月 CSV 只補這些（第 87 輪 R429）；
    第 93 輪 R469：該月結束後才加入本站、這個月還沒有的代號也算（OpenAPI 只列申報時已上市櫃的公司，CSV 依目前名單產生）。"""
    roc = year - 1911
    rows = request("GET", _OPENAPI[market])
    if not (rows and rows[0].get("資料年月") == f"{roc}{month:02d}"):
        return _csv(market, roc, month)
    got = {r["公司代號"].strip(): _record(r) for r in rows}
    miss = {c for c in need if (got.get(c) or {}).get("revenue") is None}
    if miss:            # 2026/11 實測：OpenAPI 少 7 家金控、保險，同月 CSV 都有
        try:
            extra = _csv(market, roc, month)
        except FetchError as e:
            print(f"    ⚠️  {market} {year}/{month:02d} 補抓 CSV 失敗，先寫 OpenAPI 的部分：{e}")
            extra = {}
        got.update({c: extra[c] for c in miss if c in extra})
    return got


def _csv(market: str, roc: int, month: int) -> dict:
    url = f"https://mopsov.twse.com.tw/nas/t21/{_MOPSOV_MARKET[market]}/t21sc03_{roc}_{month}.csv"
    raw = request("GET", url, expect_json=False).content
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp950", errors="replace")
    if not text.startswith("出表日期"):
        if "SECURITY" in text.upper():
            raise FetchError("mopsov 回傳安全性封鎖頁面")
        raise FetchError(f"mopsov 月營收 CSV 格式不符：{url}")
    return {r["公司代號"].strip(): _record(r)
            for r in csv.DictReader(io.StringIO(text)) if r.get("公司代號")}   # 未公布只有標題列


def revenue_month_for(d: date):
    """d 所在月份的上一個月（第 9 輪：月初起就收已公布的公司，不再等 10 日；何時停由 make_plan 的 98% 判斷）。"""
    return (d.year - 1, 12) if d.month == 1 else (d.year, d.month - 1)


def _revise(cursor, market: str, year: int, month: int, prev: dict) -> int:
    """第 163 輪 F163-1（R952）：公司在下個月申報時更正的上月營收寫回 (year, month)；只改已有而且不同的列，回傳家數。
    官方檔沒有更正後的月增、年增，依營收比例換算（比較基期不變）；新舊營收不是都大於 0 時比例沒有意義，存 NULL。官方寫 0 視為沒有資料。
    第 168 輪 R992：那個月的官方累計含更正前的營收，加上差額（去年累計不變）；沒有官方累計的維持 NULL。"""
    if not any(prev.values()):
        return 0
    cursor.execute("""
        SELECT s.stock_code, mr.stock_id, mr.revenue, mr.revenue_mom, mr.revenue_yoy
        FROM monthly_revenue mr JOIN stocks s ON s.stock_id = mr.stock_id
        WHERE mr.revenue_year = ? AND mr.revenue_month = ? AND s.market_type = ?
    """, year, month, market)
    fixed, seen = [], 0
    for code, sid, old, *pct in cursor.fetchall():
        new = prev.get(code)
        seen += bool(new and old is not None)
        if not new or old is None or new == old:
            continue
        mom, yoy = (round((100 + float(p)) * new / old - 100, 2) if p is not None and new > 0 < old else None for p in pct)
        mom, yoy = (v if v is None or abs(v) < 1e8 else None for v in (mom, yoy))      # QA163-3：超過 DECIMAL(10,2) 存 NULL
        cursor.execute("""
            UPDATE monthly_revenue SET revenue = ?, revenue_mom = ?, revenue_yoy = ?, ytd_revenue = ytd_revenue + ?
            WHERE stock_id = ? AND revenue_year = ? AND revenue_month = ?
        """, new, mom, yoy, new - old, sid, year, month)
        fixed.append(f"{code} {old:,}→{new:,}")
    if len(fixed) > max(10, seen // 20):      # 第 243 輪 R1327：平常一次最多十幾家，超過半成多半是整份檔案的單位或欄位錯了
        raise SchemaError(f"{market} {len(fixed)} 家的上月營收和本站 {year}/{month:02d} 不同，單位或欄位可能改過，這次不寫入")
    if fixed:
        print(f"    ✏️  {market} {year}/{month:02d} 公司更正營收 {len(fixed)} 家（千元）：{'、'.join(fixed)}")
    return len(fixed)


def collect_monthly_revenue(year: int, month: int, force: bool = False) -> int:
    """
    寫入指定月份營收，只補資料庫還沒有的公司（ETF 不在 stocks 表，不會寫入）；同一份檔案裡更正過的上月營收一併寫回（第 163 輪）。
    force=True 時已有的資料也以最新抓到的數字覆寫。
    """
    conn = db.connect()
    cursor = conn.cursor()
    total, err = 0, None
    try:
        for market in ("TWSE", "TPEx"):
            cursor.execute("""
                SELECT s.stock_code,
                       CASE WHEN EXISTS (
                           SELECT 1 FROM monthly_revenue mr
                           WHERE mr.stock_id = s.stock_id
                             AND mr.revenue_year = ? AND mr.revenue_month = ?
                       ) THEN 1 ELSE 0 END,
                       CASE WHEN EXISTS (
                           SELECT 1 FROM monthly_revenue mr
                           WHERE mr.stock_id = s.stock_id
                             AND mr.revenue_year = ? AND mr.revenue_month = ?
                       ) OR s.created_at >= ? THEN 1 ELSE 0 END
                FROM stocks s WHERE s.market_type = ?
            """, year, month, *revenue_month_for(date(year, month, 1)), date(year + month // 12, month % 12 + 1, 1), market)   # 第 93 輪 R469
            got = cursor.fetchall()
            pending = {code for code, has_row, _ in got if force or not has_row}
            if not pending:
                print(f"    ℹ️  {market} {year}/{month:02d} 營收已齊全，略過")
                continue

            revenue = fetch_monthly_revenue(market, year, month, {c for c, has_row, had in got if had and not has_row})
            rows = [{"stock_code": c, **r} for c, r in revenue.items()
                    if c in pending and r["revenue"] is not None]
            if rows:
                cursor.execute("""
                    MERGE monthly_revenue AS t
                    USING (
                        SELECT st.stock_id, j.*
                        FROM OPENJSON(?) WITH (
                            stock_code NVARCHAR(10), revenue BIGINT,
                            revenue_mom DECIMAL(10,2), revenue_yoy DECIMAL(10,2),
                            ytd_revenue BIGINT, ytd_prev BIGINT
                        ) AS j
                        JOIN stocks st ON st.stock_code = j.stock_code
                    ) AS s
                    ON t.stock_id = s.stock_id AND t.revenue_year = ? AND t.revenue_month = ?
                    WHEN MATCHED THEN UPDATE SET
                        revenue = s.revenue, revenue_mom = s.revenue_mom, revenue_yoy = s.revenue_yoy,
                        ytd_revenue = s.ytd_revenue, ytd_prev = s.ytd_prev
                    WHEN NOT MATCHED THEN
                        INSERT (stock_id, revenue_year, revenue_month, revenue, revenue_mom, revenue_yoy, ytd_revenue, ytd_prev)
                        VALUES (s.stock_id, ?, ?, s.revenue, s.revenue_mom, s.revenue_yoy, s.ytd_revenue, s.ytd_prev);
                """, db.to_json(rows), year, month, year, month)
            try:
                _revise(cursor, market, *revenue_month_for(date(year, month, 1)), {c: r["prev"] for c, r in revenue.items()})
            except SchemaError as e:            # QA243-1：這個市場整批不寫，另一個市場照收，最後再報錯
                conn.rollback()
                err = e
                continue
            conn.commit()
            print(f"    📋 {market} {year}/{month:02d}：{'重抓' if force else '待補'} {len(pending)} 家，寫入 {len(rows)} 家")
            total += len(rows)
    finally:
        conn.close()
    if err:
        raise err
    return total
