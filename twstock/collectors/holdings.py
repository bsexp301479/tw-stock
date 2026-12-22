"""
主動型 ETF 每日持股（第 5 輪）：統一投信 GetPCF（申購買回清單）。

日期語意：參數 date 是清單「生效日」= 持股公布日的下一個交易日；回應的 TranDate 才是持股日。
國內 ETF 當天公布當天的持股（生效日 = 持股日後第 1 個交易日）；跨境 ETF 落後 1 天（第 2 個交易日）。
資料表以持股日為準；回應的 TranDate 與要求的持股日不同（尚未公布、連假）一律不寫入。
第 6 輪：投信確定沒有這天的明細時記成 Gap（etf_holding_gaps），不算缺、不再請求：
  A：清單已公布（PostDate = 要求的生效日），持股日卻是別天 → 這天沒有持股清單（海外休市、春節前）
  B：彙總的持股日就是這天，明細卻是空的 → 只有彙總（臺股臨時休市前一日）；公布當晚可能只是還沒寫完，到生效日才確定
尚未公布的回應 pcf 日期都是西元 1 年、金額 0，不會落入 A、B。
第 7 輪：群益投信 buyback（parse_capital）。日期語意相同（date1 生效日、date2 持股日）；明細只有股數與權重（沒有市值）。
尚未公布與非交易日都回 code 400「沒有查詢到」，只請求 tradingcal 算出的生效日，所以一律當成尚未公布。
第 103 輪：復華投信每日 Excel（parse_fuh）。直接用持股日查詢，檔案沒有生效日，post_date 由 tradingcal 推算。
海外休市日有兩種回應：「查無資料」，或有持股但淨資產、單位數是 0（沒有估值）→ 都記成 Gap A。
兩者都可能只是還沒公布，過了生效日才確定。
"""
import io
from collections import namedtuple
from datetime import date, datetime, timedelta

import openpyxl

from .. import db
from ..fetch import SchemaError, request
from ..health import HOLDINGS
from ..tradingcal import trading_days

URL = "https://www.ezmoney.com.tw/ETF/Transaction/GetPCF"
CAP_URL = "https://www.capitalfund.com.tw/CFWeb/api/etf/buyback"
CAP_NONE = "沒有查詢到"                                   # 群益「沒有查詢到該條件的數據」：尚未公布或非交易日
FUH_URL = "https://www.fhtrust.com.tw/api/assetsExcel/{}/{:%Y%m%d}"
FUH_NONE = "查無資料"                                     # 復華：尚未公布、非交易日或海外休市
FUH_KIND = {("證券代號", "證券名稱", "股數"): "ST", ("ETF代號", "ETF名稱", "單位數"): "ST",    # D811：持有的 ETF 和股票列在一起
            ("期貨代號", "期貨名稱", "口數"): "GD"}
Gap = namedtuple("Gap", "reason src_date post_date nav")
GAP_REASON = {"A": "投信當日無持股清單", "B": "投信只公布彙總、沒有明細"}
_EPOCH = datetime(1970, 1, 1) + timedelta(hours=8)      # /Date(毫秒)/ 是 UTC，換成台灣時間


def ez_time(s: str) -> datetime:
    """'2026-11-03T16:56:43' 或 '/Date(1761753600000)/'（歷史日期的格式）→ 台灣時間。"""
    if s.startswith("/Date("):
        return _EPOCH + timedelta(milliseconds=int(s[6:-2]))
    return datetime.fromisoformat(s[:19])


def ez_date(s: str) -> date:
    return ez_time(s).date()


def post_date(d: date, delay: int, closed) -> date:
    """持股日 d 的清單生效日：d 之後第 delay + 1 個交易日。"""
    return trading_days(d + timedelta(days=1), d + timedelta(days=40), closed)[delay]


def parse_pcf(data: dict, d: date, post: date = None, today: date = None):
    """
    GetPCF 回應 → (彙總, 明細列)；尚未公布或持股日不是 d 回傳 None；投信確定沒有 d 的明細回傳 Gap
    （要給 post = 要求的生效日才判斷；B 另外要 today ≥ post）。欄位不符 → SchemaError。
    """
    if not isinstance(data, dict) or not {"pcf", "asset"} <= data.keys():
        raise SchemaError("GetPCF 回應缺少 pcf 或 asset")
    pcf = {p["PCFCode"]: p for p in data["pcf"]}
    nav = pcf.get("NAV")
    if not data["asset"]:
        if (nav and post and today and today >= post and nav["Amount"]
                and ez_date(nav["TranDate"]) == d and ez_date(nav["PostDate"]) == post):
            return Gap("B", d, post, nav["Amount"])
        return None                                     # 尚未公布：pcf 全是 0、asset 為空
    if nav is None:
        raise SchemaError("GetPCF 的 pcf 缺少 NAV")
    if ez_date(nav["TranDate"]) != d:
        if post and ez_date(nav["PostDate"]) == post:
            return Gap("A", ez_date(nav["TranDate"]), post, None)
        return None
    rows, edited = [], None
    for a in data["asset"]:
        for x in a["Details"] or []:
            if ez_date(x["TranDate"]) != d:
                raise SchemaError(f"GetPCF 明細持股日 {x['TranDate']} 與彙總不同")
            rows.append({"asset_type": a["AssetCode"], "code": str(x["DetailCode"]).strip(),
                         "month": (x.get("MTH") or "").strip(), "name": str(x["DetailName"]).strip(),
                         "shares": int(x["Share"]), "amount": x["Amount"], "weight": x["NavRate"],
                         "currency": x["MoneyType"]})
            edited = edited or x.get("EditTime")
    stocks = [r for r in rows if r["asset_type"] == "ST"]
    futures = [r for r in rows if r["asset_type"] == "GD"]
    amount = lambda p: pcf[p]["Amount"] if p in pcf else None
    summary = {"hold_date": d.isoformat(), "post_date": ez_date(pcf["NAV"]["PostDate"]).isoformat(),
               "nav": amount("NAV"), "units": amount("OUT_UNIT"), "nav_unit": amount("P_UNIT"),
               "n_stocks": len(stocks), "stock_weight": round(sum(r["weight"] or 0 for r in stocks), 2),
               "futures_lots": sum(r["shares"] for r in futures), "futures_amount": sum(r["amount"] or 0 for r in futures),
               "edited_at": ez_time(edited).isoformat() if edited else None}
    return summary, rows


def cap_date(post: date) -> str:
    """群益的日期參數：官網送的是 JavaScript Date（台灣時間 0 點）的 ISO 字串，生效日 6/2 → '2026-06-01T16:00:00.000Z'。"""
    return f"{post - timedelta(days=1)}T16:00:00.000Z"


def parse_capital(data: dict, d: date, post: date, today: date = None):
    """
    群益 buyback 回應 → 與 parse_pcf 相同的 (彙總, 明細列)／None／Gap。
    code 400 且訊息是「沒有查詢到」→ None（尚未公布）；其他 code、缺欄位、有期貨部位（欄位尚未對應）→ SchemaError。
    明細沒有市值：amount 為 None、currency 為空字串；權重四捨五入到 2 位（資料表 DECIMAL(7,2)）。
    """
    if not isinstance(data, dict) or "code" not in data:
        raise SchemaError("群益 buyback 回應缺少 code")
    if data["code"] == 400 and CAP_NONE in (data.get("message") or ""):
        return None
    D = data.get("data")
    if data["code"] != 200 or not isinstance(D, dict) or not {"pcf", "stocks"} <= D.keys() or not D["pcf"]:
        raise SchemaError(f"群益 buyback 回應 code {data['code']}：{data.get('message')}")
    p = D["pcf"]
    hold, eff = date.fromisoformat(p["date2"][:10]), date.fromisoformat(p["date1"][:10])
    if hold != d:
        return Gap("A", hold, post, None) if eff == post else None
    if not D["stocks"]:
        if eff == post and today and today >= post and p["nav"]:
            return Gap("B", d, post, p["nav"])
        return None
    if D.get("futures"):
        raise SchemaError("群益 buyback 有期貨部位，欄位尚未對應")
    rows = [{"asset_type": "ST", "code": str(s["stocNo"]).strip(), "month": "", "name": str(s["stocName"]).strip(),
             "shares": int(s["share"]), "amount": None, "weight": round(s["weight"], 2), "currency": ""} for s in D["stocks"]]
    summary = {"hold_date": d.isoformat(), "post_date": eff.isoformat(), "nav": p["nav"], "units": int(p["totUnit"]),
               "nav_unit": p["pUnit"], "n_stocks": len(rows), "stock_weight": round(sum(s["weight"] for s in D["stocks"]), 2),
               "futures_lots": 0, "futures_amount": 0, "edited_at": None}
    return summary, rows


def parse_fuh(content: bytes, d: date, post: date, today: date = None):
    """
    復華每日 Excel → 與 parse_pcf 相同的 (彙總, 明細列)／None／Gap。不認得的段落、日期不是 d → SchemaError。
    權重 3 位小數，round() 到 2 位（二進位小數，可能差 0.01，D816）；期貨代號 FESB202612 拆成 FESB 與 2026/12。
    """
    gap = Gap("A", d, post, None) if today and today > post else None
    if content[:2] != b"PK":
        if content.decode("utf-8", "replace").strip().strip('"') != FUH_NONE:
            raise SchemaError("復華持股檔不是 Excel")
        return gap
    try:
        R = [r[:5] for r in openpyxl.load_workbook(io.BytesIO(content)).active.iter_rows(values_only=True)]
    except Exception as e:                              # 下載不完整：BadZipFile 等，不可中斷整次收集（QA103-1）
        raise SchemaError(f"復華持股檔無法讀取：{e}")
    num = lambda v: float(str(v).replace(",", "").rstrip("%"))
    label = {str(a[0]).strip(): b[0] for a, b in zip(R, R[1:]) if a[0]}
    if not any(str(r[0]).strip() == f"日期: {d:%Y/%m/%d}" for r in R):
        raise SchemaError(f"復華持股檔的日期不是 {d}")
    if not {"基金資產淨值", "基金在外流通單位數", "基金每單位淨值", "證券代號"} <= label.keys():
        raise SchemaError("復華持股檔缺少欄位")
    nav, units = num(label["基金資產淨值"]), int(num(label["基金在外流通單位數"]))
    if not nav or not units:
        return gap
    rows, kind = [], None
    for code, name, qty, amount, weight in R:
        if name is None and not (kind and code):
            continue
        if name is None:
            raise SchemaError(f"復華持股檔的 {code} 沒有名稱")
        code, name = str(code).strip(), str(name).strip()
        if code.endswith("代號"):
            kind = FUH_KIND.get((code, name, qty)) if (amount, weight) == ("金額", "權重(%)") else None
            if kind is None:
                raise SchemaError(f"復華持股檔有不認得的段落：{code}、{name}、{qty}、{amount}、{weight}")
            continue
        month = ""
        if kind == "GD":
            code, month = code[:-6], f"{code[-6:-2]}/{code[-2:]}"
        rows.append({"asset_type": kind, "code": code, "month": month, "name": name, "shares": int(num(qty)),
                     "amount": num(amount), "weight": num(weight), "currency": "NTD"})
    stocks, futures = ([r for r in rows if r["asset_type"] == k] for k in ("ST", "GD"))
    if not stocks:
        raise SchemaError("復華持股檔沒有股票")
    summary = {"hold_date": d.isoformat(), "post_date": post.isoformat(), "nav": nav, "units": units,
               "nav_unit": num(label["基金每單位淨值"]), "n_stocks": len(stocks), "stock_weight": round(sum(r["weight"] for r in stocks), 2),
               "futures_lots": sum(r["shares"] for r in futures), "futures_amount": sum(r["amount"] for r in futures), "edited_at": None}
    for r in rows:
        r["weight"] = round(r["weight"], 2)
    return summary, rows


def fetch_holdings(code: str, d: date, closed):
    f = HOLDINGS[code]
    post = post_date(d, f.delay, closed)
    if f.trust == "群益":
        return parse_capital(request("POST", CAP_URL, json={"fundId": f.fund, "date": cap_date(post)}), d, post, date.today())
    if f.trust == "復華":
        return parse_fuh(request("GET", FUH_URL.format(f.fund, d), expect_json=False).content, d, post, date.today())
    data = request("POST", URL, json={"fundCode": f.fund, "date": f"{post.year - 1911}/{post:%m/%d}", "specificDate": True})
    return parse_pcf(data, d, post, date.today())


def merge_holdings(cursor, code: str, summary: dict, rows: list) -> bool:
    """同一檔同一持股日整批取代（持股會出清，不能只 MERGE）。etfs 沒有這檔回傳 False。"""
    row = cursor.execute("SELECT etf_id FROM etfs WHERE etf_code = ?", code).fetchone()
    if not row:
        return False
    etf_id, d = row[0], summary["hold_date"]
    cursor.execute("DELETE FROM etf_holdings WHERE etf_id = ? AND hold_date = ?", etf_id, d)
    cursor.execute("DELETE FROM etf_holding_gaps WHERE etf_id = ? AND hold_date = ?", etf_id, d)
    cursor.execute("""
        INSERT INTO etf_holdings (etf_id, hold_date, asset_type, code, month, name, shares, amount, weight, currency)
        SELECT ?, ?, asset_type, code, month, name, shares, amount, weight, currency FROM OPENJSON(?) WITH (
            asset_type NVARCHAR(10), code NVARCHAR(20), month NVARCHAR(10), name NVARCHAR(100), shares BIGINT,
            amount DECIMAL(20,2), weight DECIMAL(7,2), currency NVARCHAR(5))
    """, etf_id, d, db.to_json(rows))
    cursor.execute("""
        MERGE etf_holding_summary AS t
        USING OPENJSON(?) WITH (
            hold_date DATE, post_date DATE, nav DECIMAL(20,2), units BIGINT, nav_unit DECIMAL(12,4), n_stocks INT,
            stock_weight DECIMAL(7,2), futures_lots INT, futures_amount DECIMAL(20,2), edited_at DATETIME2(0)
        ) AS s
        ON t.etf_id = ? AND t.hold_date = s.hold_date
        WHEN MATCHED THEN UPDATE SET
            post_date = s.post_date, nav = s.nav, units = s.units, nav_unit = s.nav_unit, n_stocks = s.n_stocks,
            stock_weight = s.stock_weight, futures_lots = s.futures_lots, futures_amount = s.futures_amount, edited_at = s.edited_at
        WHEN NOT MATCHED THEN
            INSERT (etf_id, hold_date, post_date, nav, units, nav_unit, n_stocks, stock_weight, futures_lots, futures_amount, edited_at)
            VALUES (?, s.hold_date, s.post_date, s.nav, s.units, s.nav_unit, s.n_stocks, s.stock_weight, s.futures_lots,
                    s.futures_amount, s.edited_at);
    """, db.to_json([summary]), etf_id, etf_id)
    return True


def merge_gap(cursor, code: str, d: date, gap: Gap) -> bool:
    """記下投信確定沒有明細的持股日（可重複執行）。etfs 沒有這檔回傳 False。"""
    row = cursor.execute("SELECT etf_id FROM etfs WHERE etf_code = ?", code).fetchone()
    if not row:
        return False
    cursor.execute("""
        MERGE etf_holding_gaps AS t
        USING (SELECT ? AS etf_id, ? AS hold_date) AS s ON t.etf_id = s.etf_id AND t.hold_date = s.hold_date
        WHEN MATCHED THEN UPDATE SET reason = ?, src_date = ?, post_date = ?, nav = ?
        WHEN NOT MATCHED THEN INSERT (etf_id, hold_date, reason, src_date, post_date, nav) VALUES (?, ?, ?, ?, ?, ?);
    """, row[0], d, gap.reason, gap.src_date, gap.post_date, gap.nav,
        row[0], d, gap.reason, gap.src_date, gap.post_date, gap.nav)
    return True
