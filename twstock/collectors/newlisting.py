"""第 91 輪 F87-7：最近上市公司（new_listing）：證交所 OpenAPI /v1/company/newlisting 的上市日期、承銷價、備註。

全量清單 1 次請求；有寫入日線的收集在產業別之後抓（也可單獨執行 python3 -m twstock newlisting）。
只寫 stocks 已有的代號；失敗只印 ⚠️，不算異常（不列入 undated_errors），舊資料照用。
"""
from decimal import Decimal

import pyodbc

from .. import db
from ..config import tw_now
from ..fetch import SchemaError, clean_number, request
from .profile import roc, text

URL = "https://openapi.twse.com.tw/v1/company/newlisting"
# 實測 2026-12-18：797 列、每列 13 鍵；ListingDate 只有 2011～2012 年的 43 列有值且不是上市日，上市買賣日期在 ApprovedListingDate（民國 7 碼）
KEYS = {"code": "Code", "listed": "ApprovedListingDate", "price": "UnderwritingPrice", "note": "Note"}
MIN_RAW, MIN_DATED = 500, 300       # 回應列數、有上市日期的列數下限（實測 797、420）：全量清單不會突然變少
NOTE_LEN = 60
NO_TABLE = "  ℹ️  最近上市公司：尚未建立 new_listing，請執行一次 python3 -m twstock setup-db"


def parse_newlisting(raw) -> tuple:
    """回應 → ([{"code", "listed", "price", "note"}], 略過列數)。結構不符 → SchemaError（整份不寫）。"""
    if not isinstance(raw, list) or any(not isinstance(r, dict) or any(k not in r for k in KEYS.values()) for r in raw):
        raise SchemaError(f"newlisting 欄位不符（應有 {'、'.join(KEYS.values())}）")
    rows, seen, skipped = [], set(), 0
    for r in raw:
        code, listed = text(r[KEYS["code"]]), roc(r[KEYS["listed"]])
        if not code or listed is None or (code, listed) in seen:      # 空白代號、還沒有上市日期、同代號同日重複 → 略過
            skipped += 1
            continue
        seen.add((code, listed))
        price = clean_number(text(r[KEYS["price"]]), Decimal)
        if price is not None and price.as_tuple().exponent < -2:
            raise SchemaError(f"newlisting 承銷價小數超過 2 位：{code} {r[KEYS['price']]}")
        note = text(r[KEYS["note"]])
        rows.append({"code": code, "listed": listed, "price": price if price and price > 0 else None, "note": note and note[:NOTE_LEN]})
    if len(raw) < MIN_RAW or len(rows) < MIN_DATED:
        raise SchemaError(f"newlisting 列數過少：回應 {len(raw)} 列、有上市日期 {len(rows)} 列（下限 {MIN_RAW}、{MIN_DATED}）")
    return rows, skipped


MERGE_SQL = """
    MERGE new_listing AS t
    USING (SELECT st.stock_id, j.listed, j.price, j.note
           FROM OPENJSON(?) WITH (code NVARCHAR(10), listed DATE, price DECIMAL(10,2), note NVARCHAR(60)) AS j
           JOIN stocks st ON st.stock_code = j.code) AS s
    ON t.stock_id = s.stock_id AND t.listed = s.listed
    WHEN MATCHED THEN UPDATE SET seen_date = ?, ipo_price = s.price, note = s.note,
        updated_at = CASE WHEN (t.ipo_price = s.price OR t.ipo_price IS NULL AND s.price IS NULL)
                          AND (t.note = s.note OR t.note IS NULL AND s.note IS NULL) THEN t.updated_at ELSE GETDATE() END
    WHEN NOT MATCHED THEN INSERT (stock_id, listed, ipo_price, note, seen_date) VALUES (s.stock_id, s.listed, s.price, s.note, ?)
    OUTPUT $action, IIF(inserted.updated_at <> deleted.updated_at, 1, 0);
"""


def collect_newlisting(today=None):
    """抓 1 次、解析、MERGE；回傳 (新增, 承銷價或備註更新) 或 None（表不存在，不發請求）。抓取、欄位、資料庫錯誤往外丟，由 _guard 印 ⚠️。"""
    today = today or tw_now().date()
    conn = db.connect()
    try:
        cur = conn.cursor()
        if (cur.execute("SELECT OBJECT_ID('new_listing')").fetchone() or (None,))[0] is None:
            print(NO_TABLE)
            return None
        raw = request("GET", URL)
        rows, skipped = parse_newlisting(raw)
        j = db.to_json([{**x, "listed": x["listed"].isoformat()} for x in rows])
        out = cur.execute(MERGE_SQL, j, today, today).fetchall()
        conn.commit()
    except pyodbc.Error as e:           # 資料庫錯誤也只 ⚠️（_guard 攔 RuntimeError），不中斷收集
        raise RuntimeError(f"new_listing 寫入失敗：{str(e).splitlines()[0][:120]}") from e
    finally:
        conn.close()
    n, m = sum(a == "INSERT" for a, _ in out), sum(a == "UPDATE" and u == 1 for a, u in out)
    print(f"  🏷️  最近上市公司：{len(raw):,} 列（新增 {n:,}、承銷價或備註更新 {m:,}），不在股票清單 {len(rows) - len(out):,} 列，略過 {skipped:,} 列")
    return n, m
