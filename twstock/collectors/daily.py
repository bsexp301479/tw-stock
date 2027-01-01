"""
每日資料：上市 + 上櫃的收盤行情、本益比/殖利率、三大法人買賣超、ETF 行情、融資融券、借券賣出、官方漲跌家數、主動 ETF 持股。

寫入採批次：整批資料序列化成一個 JSON 參數，由 OPENJSON 展開後 MERGE；
每張表一次資料庫往返，取代逐筆查詢/更新的上萬次往返。
"""
import json
import re
from datetime import date

import pyodbc

from .. import db
from ..fetch import FetchError, SchemaError, clean_number, is_etf_code, is_valid_stock_code, request
from ..config import tw_now
from ..health import HOLDINGS, t2_day
from ..tradingcal import load_closed
from .holdings import GAP_REASON, Gap, fetch_holdings, merge_gap, merge_holdings

TWSE = "https://www.twse.com.tw/rwd/zh"
TPEX = "https://www.tpex.org.tw/www/zh-tw"

# history --only 的資料集名稱；INDEX = 加權指數（抓行情時會一併寫入），TPEX_INDEX = 櫃買指數（月查詢）
PRICES, PE, INSTI, INDEX, AMOUNT, TPEX_INDEX = "prices", "pe", "insti", "index", "amount", "tpex_index"
ETF, MARGIN, HOLDINGS_DS, SBL = "etf", "margin", "holdings", "sbl"
QFII = "qfii"                   # 第 29 輪 F29-4：外資及陸資持股
DT = "dt"                       # 第 55 輪 F55-1：當沖（只有 history --only dt 才補，不在 ALL_DATASETS）
ALL_DATASETS = (PRICES, PE, INSTI, ETF, MARGIN)
HOLDINGS_KEYS = tuple(f"holdings.{c}" for c in HOLDINGS)
# 每個資料集對應的細項（分市場），也是 collect_for_date 與 health.SPECS 共用的鍵
DATASET_KEYS = {PRICES: ("prices.TWSE", "prices.TPEx"), PE: ("pe.TWSE", "pe.TPEx"),
                INSTI: ("insti.TWSE", "insti.TPEx"), INDEX: ("index.TAIEX",), AMOUNT: ("amount", "amount.TPEx"),
                ETF: ("etf.TWSE", "etf.TPEx"), MARGIN: ("margin.TWSE", "margin.TPEx"), HOLDINGS_DS: HOLDINGS_KEYS,
                SBL: ("sbl.TWSE", "sbl.TPEx"), QFII: ("qfii.TWSE", "qfii.TPEx"),
                DT: ("dt.TWSE", "dt.TPEx")}
# 一天之內的收集順序：行情先於本益比、法人；ETF 行情先於融資融券、借券與持股（都只寫入 etfs 已有的 ETF）
# 漲跌家數不補歷史（health.BREADTH_FROM），所以不在 DATASET_KEYS；上市家數與行情共用同一個 MI_INDEX 回應
DAY_KEYS = ("prices.TWSE", "prices.TPEx", "index.TAIEX", "etf.TWSE", "etf.TPEx", "pe.TWSE", "pe.TPEx",
            "insti.TWSE", "insti.TPEx", "amount", "amount.TPEx", "margin.TWSE", "margin.TPEx", "sbl.TWSE", "sbl.TPEx", "qfii.TWSE", "qfii.TPEx",
            "dt.TWSE", "dt.TPEx",                                   # 第 55 輪 F55-1
            "breadth.TWSE", "breadth.TPEx") + HOLDINGS_KEYS
PARSE_ERRORS = (SchemaError, KeyError, IndexError, TypeError, ValueError, AttributeError, pyodbc.DataError)   # DataError（第 209 輪 A209-1）：官方的值放不進欄位，只影響那個資料集；斷線是 OperationalError，不在這裡


# ─── 上市 ─────────────────────────────────────────────────
def parse_taiex(data: dict, d: date):
    """MI_INDEX 回應中的發行量加權股價指數；找不到或欄位格式不符回傳 None（不可影響個股寫入）。"""
    need = ("指數", "收盤指數", "漲跌(+/-)", "漲跌點數")
    for table in data.get("tables", []):
        if "價格指數(臺灣證券交易所)" not in (table.get("title") or ""):
            continue
        idx = {f: i for i, f in enumerate(table.get("fields", []))}
        if not set(need) <= idx.keys():
            continue                                    # 欄位改名：視為找不到指數表
        for row in table.get("data", []):
            if len(row) <= max(idx[f] for f in need):
                continue                                # 列太短：略過
            if str(row[idx["指數"]]).strip() != "發行量加權股價指數":
                continue
            # 漲跌點數是絕對值，正負號在「漲跌(+/-)」欄（HTML 片段），與個股相同
            change = _signed(row[idx["漲跌點數"]], row[idx["漲跌(+/-)"]])
            close = clean_number(row[idx["收盤指數"]])
            return {"index_code": "TAIEX", "trade_date": d.isoformat(),
                    "close_price": close, "change": change} if close is not None else None
    return None


# 第 51 輪 F51-2（R80）：證交所兩張指數表；第一欄名稱依表不同（價格指數表「指數」、報酬指數表「報酬指數」），其餘欄同 parse_taiex
TWSE_INDEX_TABLES = (("P", "價格指數(臺灣證券交易所)", "指數", "類股指數"), ("R", "報酬指數(臺灣證券交易所)", "報酬指數", "報酬指數"))


def parse_twse_indices(data: dict, d: date) -> dict:
    """
    MI_INDEX 回應 → {"P": 列, "R": 列}；找不到表（title 包含即可）或缺必要欄 → 該表為 None，另一張照常。
    列 = {trade_date, kind, seq（官方列順序）, index_name, close_price, change（帶正負號）, note（特殊處理註記，沒有這欄為空字串）}；
    列太短、收盤無法解析或 ≤ 0、名稱空白或超過 40 字 → 略過；同表同名只留第一列。parse_taiex 不改（加權指數照舊另寫 market_index）。
    """
    out = {}
    for kind, title, first, _ in TWSE_INDEX_TABLES:
        table = next((t for t in data.get("tables", []) if title in (t.get("title") or "")), None)
        idx = {f: i for i, f in enumerate((table or {}).get("fields", []))}
        need = (first, "收盤指數", "漲跌(+/-)", "漲跌點數")
        if not set(need) <= idx.keys():
            out[kind] = None
            continue
        rows, seen, k = [], set(), idx.get("特殊處理註記")
        for i, row in enumerate(table.get("data", [])):
            if len(row) <= max(idx[f] for f in need):
                continue
            name, close = str(row[idx[first]]).strip(), clean_number(row[idx["收盤指數"]])
            if not name or len(name) > 40 or name in seen or close is None or close <= 0:
                continue
            change = _signed(row[idx["漲跌點數"]], row[idx["漲跌(+/-)"]])
            seen.add(name)
            rows.append({"trade_date": d.isoformat(), "kind": kind, "seq": i, "index_name": name, "close_price": close, "change": change,
                         "note": str(row[k]).strip() if k is not None and len(row) > k else ""})
        out[kind] = rows
    return out


def _signed(val, mark):
    """漲跌點數是絕對值，正負號另在一欄（HTML 片段）。去掉標籤後不是 + 或 -，而漲跌不是 0 → None（不猜方向）。"""
    n, s = clean_number(val), re.sub(r"<[^>]*>|&nbsp;|\s", "", str(mark))
    return n if not n or s == "+" else -n if s == "-" else None


def _filled(rows: list, cols, name: str) -> list:
    """某一欄超過一半讀不出來 → 官方寫法改過，當作沒收到。"""
    bad = [c for c in cols if sum(r[c] is None for r in rows) * 2 > len(rows)]
    if bad:
        raise SchemaError(f"{name}的 {'、'.join(bad)} 超過一半讀不出來，官方寫法可能改過")
    return rows


QUOTE_COLS = ("open_price", "high_price", "low_price", "close_price", "volume", "trade_value", "trade_count", "change")


def _twse_quote(row: list, idx: dict) -> dict:
    """MI_INDEX 行情表的一列（股票與 ETF 共用）。"""
    # 漲跌價差是絕對值，正負號在「漲跌(+/-)」欄（HTML 片段，如 <p style= color:green>-</p>）
    change = _signed(row[idx["漲跌價差"]], row[idx["漲跌(+/-)"]])
    return {
        "stock_code": str(row[idx["證券代號"]]).strip(), "stock_name": str(row[idx["證券名稱"]]).strip(),
        "open_price":  clean_number(row[idx["開盤價"]]),
        "high_price":  clean_number(row[idx["最高價"]]),
        "low_price":   clean_number(row[idx["最低價"]]),
        "close_price": clean_number(row[idx["收盤價"]]),
        "volume":      clean_number(row[idx["成交股數"]], int),
        "trade_value": clean_number(row[idx["成交金額"]], int),
        "trade_count": clean_number(row[idx["成交筆數"]], int),
        "change":      change,
    }


def _of_day(data: dict, d: date) -> dict:
    """第 243 輪 R1326：回應寫的日期不是要的那天（尚未公布時給前一個交易日）→ 當作尚無資料；那天已經過去還這樣 → 報錯（QA243-2：不可當成臨時休市）。沒有日期、或寫法不認得時照舊放行。"""
    s = re.sub(r"\D", "", str(data.get("date") or ""))
    s = str(int(s) + 19110000) if len(s) == 7 else s
    if not re.fullmatch(r"20\d{6}", s) or s == f"{d:%Y%m%d}":
        return data
    what = f"官方給的是 {s[4:6]}/{s[6:]} 的資料，不是 {d:%m/%d}"
    if d < tw_now().date() and (data.get("data") or any(t.get("data") for t in data.get("tables") or [])):
        raise SchemaError(what)
    print(f"    ℹ️  {what}，當作還沒公布")
    return {}


def _mi_index(d: date) -> dict:
    return _of_day(request("GET", f"{TWSE}/afterTrading/MI_INDEX",
                   params={"response": "json", "date": f"{d:%Y%m%d}", "type": "ALLBUT0999"}), d)


def fetch_twse_daily(d: date, data=None):
    """
    上市每日收盤行情、加權指數、ETF 原始列 → (股票列, 指數, (欄位索引, ETF 原始列))；休市回傳 ([], None, ({}, []))。
    data：已取得的 MI_INDEX 回應（與漲跌家數共用），None 時才發請求。
    """
    data = _mi_index(d) if data is None else data
    if data.get("stat") != "OK":
        return [], None, ({}, [])
    taiex = parse_taiex(data, d)
    for table in data.get("tables", []):
        fields = table.get("fields", [])
        if "證券代號" not in fields:
            continue
        idx = {f: i for i, f in enumerate(fields)}
        code = lambda row: str(row[idx["證券代號"]]).strip()
        rows = table.get("data", [])
        odd = [r for r in rows if clean_number(r[idx["漲跌價差"]]) and _signed(r[idx["漲跌價差"]], r[idx["漲跌(+/-)"]]) is None]
        if len(odd) * 20 > len(rows):          # 第 244 輪 R1334：只改寫一邊（+ 或 -）時
            raise SchemaError("上市行情的漲跌符號超過 5% 不認得，官方寫法可能改過")
        results = _filled([_twse_quote(r, idx) for r in rows if is_valid_stock_code(code(r))], QUOTE_COLS, "上市行情")
        return results, taiex, (idx, [r for r in rows if is_etf_code(code(r))])
    raise SchemaError("MI_INDEX 找不到含「證券代號」的個股表")


def fetch_twse_pe(d: date) -> dict:
    data = _of_day(request("GET", f"{TWSE}/afterTrading/BWIBBU_d",
                   params={"response": "json", "date": f"{d:%Y%m%d}", "selectType": "ALL"}), d)
    if data.get("stat") != "OK":
        return {}
    idx = {f: i for i, f in enumerate(data.get("fields", []))}
    return {
        str(row[idx["證券代號"]]).strip(): {
            "pe_ratio":       clean_number(row[idx["本益比"]]),
            "pb_ratio":       clean_number(row[idx["股價淨值比"]]),
            "dividend_yield": clean_number(row[idx["殖利率(%)"]]),
        }
        for row in data.get("data", [])
    }


def _check_insti(rows: dict, name: str) -> dict:
    """第 209 輪 A209-3（R1211）：外資 + 投信 + 自營商要等於三大法人合計，整個市場也不會全是 0；不符 = 官方欄位改過，當作沒收到。
    QA209-2：不符的在一成以內只提醒、照存（官方合計可能不含外資自營商，個別股票有這種買賣時會不等）。"""
    bad = [c for c, r in rows.items() if r["foreign_net"] + r["trust_net"] + r["dealer_net"] != r["total_net"]]
    if bad and len(bad) * 10 <= len(rows):
        print(f"  ⚠️ {name}法人買賣超 {len(bad)} 檔的外資、投信、自營商相加不等於合計（例如 {bad[0]}），照官方數字寫入")
    elif bad:
        raise SchemaError(f"{name}法人買賣超 {len(bad)} 檔的外資、投信、自營商相加不等於合計（例如 {bad[0]}），欄位可能改過")
    if rows and not any(r["total_net"] or r["foreign_net"] or r["trust_net"] for r in rows.values()):
        raise SchemaError(f"{name}法人買賣超 {len(rows)} 檔全部是 0，欄位可能改過")
    return rows


def fetch_twse_insti(d: date) -> dict:
    """上市三大法人買賣超（股）。外資 = 外陸資（不含外資自營商）+ 外資自營商。"""
    data = _of_day(request("GET", f"{TWSE}/fund/T86",
                   params={"response": "json", "date": f"{d:%Y%m%d}", "selectType": "ALLBUT0999"}), d)
    if data.get("stat") != "OK":
        return {}
    idx = {f: i for i, f in enumerate(data["fields"])}
    num = lambda row, f: clean_number(row[idx[f]], int) or 0
    result = {}
    for row in data["data"]:
        code = str(row[idx["證券代號"]]).strip()
        if is_valid_stock_code(code):
            result[code] = {
                "foreign_net": num(row, "外陸資買賣超股數(不含外資自營商)") + num(row, "外資自營商買賣超股數"),
                "trust_net":   num(row, "投信買賣超股數"),
                "dealer_net":  num(row, "自營商買賣超股數"),
                "total_net":   num(row, "三大法人買賣超股數"),
            }
    return _check_insti(result, "上市")


def _count(text) -> tuple:
    """'1,000(33)' → (1000, 33)；沒有括號 → (數字, None)。"""
    head, _, tail = str(text).partition("(")
    return clean_number(head, int), clean_number(tail.rstrip(")"), int) if tail else None


def parse_twse_breadth(data: dict, d: date):
    """MI_INDEX 的「漲跌證券數合計」股票欄 → 一列；休市回傳 None；有行情卻沒有這張表 → SchemaError。"""
    if data.get("stat") != "OK":
        return None
    for table in data.get("tables", []):
        if (table.get("title") or "").strip() != "漲跌證券數合計":
            continue
        fields = table.get("fields", [])
        if "股票" not in fields or "類型" not in fields:
            raise SchemaError("漲跌證券數合計 缺少「類型」或「股票」欄")
        rows = {str(r[fields.index("類型")]).strip(): r[fields.index("股票")] for r in table.get("data", [])}
        (up, up_limit), (down, down_limit) = _count(rows["上漲(漲停)"]), _count(rows["下跌(跌停)"])
        return {"trade_date": d.isoformat(), "market": "TWSE", "up": up, "up_limit": up_limit, "down": down,
                "down_limit": down_limit, "flat": _count(rows["持平"])[0], "no_trade": _count(rows["未成交"])[0]}
    raise SchemaError("MI_INDEX 找不到「漲跌證券數合計」表")


# ─── 上櫃 ─────────────────────────────────────────────────
def _tpex_tables(path: str, d: date) -> list:
    data = request("POST", f"{TPEX}/{path}", data={"date": f"{d:%Y/%m/%d}", "response": "json"})
    if path != "indexInfo/inx":             # 櫃買指數一次一個月，每列有自己的日期
        data = _of_day(data, d)
    return [t for t in data.get("tables", []) if t.get("fields") and t.get("data")]


def _tpex_quote(row: list, idx: dict) -> dict:
    """dailyQuotes 行情表的一列（股票與 ETF 共用）。"""
    return {
        "stock_code": str(row[idx["代號"]]).strip(), "stock_name": str(row[idx["名稱"]]).strip(),
        "close_price": clean_number(row[idx["收盤"]]),
        "open_price":  clean_number(row[idx["開盤"]]),
        "high_price":  clean_number(row[idx["最高"]]),
        "low_price":   clean_number(row[idx["最低"]]),
        "change":      clean_number(row[idx["漲跌"]]),          # 上櫃的漲跌本身帶正負號；除權息日官方是文字（除息／除權／除權息）→ None，匯出以事件參考價補
        "volume":      clean_number(row[idx["成交股數"]], int),
        "trade_value": clean_number(row[idx["成交金額(元)"]], int),
        "trade_count": clean_number(row[idx["成交筆數"]], int),
    }


def fetch_tpex_daily(d: date) -> tuple:
    """上櫃每日行情 → (股票列, None, (欄位索引, ETF 原始列))；與 fetch_twse_daily 同形。"""
    tables = _tpex_tables("afterTrading/dailyQuotes", d)
    for table in tables:
        idx = {f: i for i, f in enumerate(table["fields"])}
        if "代號" not in idx:
            continue
        code = lambda row: str(row[idx["代號"]]).strip()
        return (_filled([_tpex_quote(r, idx) for r in table["data"] if is_valid_stock_code(code(r))], QUOTE_COLS, "上櫃行情"), None,
                (idx, [r for r in table["data"] if is_etf_code(code(r))]))
    if tables:
        raise SchemaError("dailyQuotes 找不到含「代號」的行情表")
    return [], None, ({}, [])


def parse_tpex_breadth(tables: list, d: date):
    """afterTrading/highlight 的「上櫃股票當日彙總資訊」→ 一列；未公布（沒有資料表）回傳 None。"""
    if not tables:
        return None
    idx = {f: i for i, f in enumerate(tables[0]["fields"])}
    row = tables[0]["data"][0]
    get = lambda f: clean_number(row[idx[f]], int)
    return {"trade_date": d.isoformat(), "market": "TPEx", "up": get("上漲家數"), "up_limit": get("漲停家數"),
            "down": get("下跌家數"), "down_limit": get("跌停家數"), "flat": get("平盤家數"),
            "no_trade": get("未成交(含暫停交易)家數")}


def fetch_tpex_breadth(d: date):
    return parse_tpex_breadth(_tpex_tables("afterTrading/highlight", d), d)


def parse_etf_quotes(raw: tuple, market: str) -> list:
    """(欄位索引, ETF 原始列) → 寫入用 dict（鍵與股票行情相同）。股票列存在卻沒有任何 ETF 列 → SchemaError。"""
    idx, rows = raw
    if not rows:
        raise SchemaError(f"{market} 行情回應沒有任何 ETF 列")
    quote = _twse_quote if market == "TWSE" else _tpex_quote
    return [quote(r, idx) for r in rows]


def parse_tpex_index(tables: list) -> list:
    """櫃買指數月查詢（日期為西元 2026/10/30，漲跌本身帶正負號）→ 寫入用 dict。"""
    need = ("日期", "開市", "最高", "最低", "收市", "漲/跌")
    for table in tables:
        idx = {f: i for i, f in enumerate(table["fields"])}
        if not set(need) <= idx.keys():
            continue
        rows = []
        for r in table["data"]:
            close = clean_number(r[idx["收市"]])
            if close is not None:
                rows.append({"index_code": "TPEX", "trade_date": str(r[idx["日期"]]).strip().replace("/", "-"),
                             "open_price": clean_number(r[idx["開市"]]), "high_price": clean_number(r[idx["最高"]]),
                             "low_price": clean_number(r[idx["最低"]]), "close_price": close,
                             "change": clean_number(r[idx["漲/跌"]])})
        return rows
    if tables:
        raise SchemaError("indexInfo/inx 欄位不符：" + "、".join(map(str, tables[0]["fields"])))
    return []


def fetch_tpex_index(year: int, month: int) -> list:
    """櫃買指數：可查歷史，一次一個月（尚未有資料的月份回傳 []）。"""
    return parse_tpex_index(_tpex_tables("indexInfo/inx", date(year, month, 1)))


def parse_tpex_pe(tables: list) -> dict:
    """櫃買本益比表 → {代號: {pe_ratio, pb_ratio, dividend_yield}}。有資料但欄位不符丟 SchemaError；空表回傳 {}。"""
    need = ("股票代號", "本益比", "殖利率(%)", "股價淨值比")
    for table in tables:
        idx = {f: i for i, f in enumerate(table["fields"])}
        if not set(need) <= idx.keys():
            continue
        return {
            str(row[idx["股票代號"]]).strip(): {
                "pe_ratio":       clean_number(row[idx["本益比"]]),
                "dividend_yield": clean_number(row[idx["殖利率(%)"]]),
                "pb_ratio":       clean_number(row[idx["股價淨值比"]]),
            }
            for row in table["data"] if is_valid_stock_code(str(row[idx["股票代號"]]))
        }
    if tables:
        raise SchemaError("peQryDate 欄位不符：" + "、".join(map(str, tables[0]["fields"])))
    return {}


def fetch_tpex_pe(d: date) -> dict:
    return parse_tpex_pe(_tpex_tables("afterTrading/peQryDate", d))


def fetch_tpex_insti(d: date) -> dict:
    """
    上櫃三大法人買賣超（股）。欄位名稱重複，依位置取值：
    4 外資(不含外資自營商) / 7 外資自營商 / 10 外資合計 / 13 投信 /
    16 自營商自行買賣 / 19 自營商避險 / 22 自營商合計 / 23 三大法人合計
    """
    data = _of_day(request("GET", f"{TPEX}/insti/dailyTrade",
                   params={"type": "Daily", "sect": "EW", "date": f"{d:%Y/%m/%d}", "response": "json"}), d)
    tables = data.get("tables") or [{}]
    num = lambda row, i: clean_number(row[i], int) or 0
    rows = [r for r in tables[0].get("data", []) if is_valid_stock_code(r[0])]
    bad = [r[0] for r in rows if num(r, 4) + num(r, 7) != num(r, 10) or num(r, 11) - num(r, 12) != num(r, 13) or num(r, 16) + num(r, 19) != num(r, 22)]
    if len(bad) * 10 > len(rows):
        raise SchemaError(f"上櫃法人買賣超 {len(bad)} 檔的分項和合計對不上（例如 {bad[0]}），欄位順序可能改過")
    return _check_insti({
        row[0].strip(): {
            "foreign_net": num(row, 10), "trust_net": num(row, 13),
            "dealer_net": num(row, 22), "total_net": num(row, 23),
        }
        for row in rows
    }, "上櫃")


# ─── 融資融券（上市 MI_MARGN、上櫃 margin/balance；張；股票、ETF、其他證券同一個回應）──
TWSE_MARGIN_GROUPS = [("股票", 2), ("融資", 6), ("融券", 6)]
# 上市明細表欄名重複，依位置取值；位置 → 欄名（用來驗證沒有改版）
TWSE_MARGIN_POS = {0: "代號", 2: "買進", 3: "賣出", 4: "現金償還", 5: "前日餘額", 6: "今日餘額", 7: "次一營業日限額",
                   8: "買進", 9: "賣出", 10: "現券償還", 11: "前日餘額", 12: "今日餘額", 13: "次一營業日限額",
                   14: "資券互抵", 15: "註記"}
MARGIN_COLS = ("margin_buy", "margin_sell", "margin_redeem", "margin_prev", "margin_balance", "margin_limit",
               "short_sell", "short_buy", "short_redeem", "short_prev", "short_balance", "short_limit", "offset_lots")
TPEX_MARGIN_COLS = dict(zip(MARGIN_COLS, ("資買", "資賣", "現償", "前資餘額(張)", "資餘額", "資限額",
                                          "券賣", "券買", "券償", "前券餘額(張)", "券餘額", "券限額", "資券相抵(張)")))
TWSE_MARGIN_IDX = dict(zip(MARGIN_COLS, (2, 3, 4, 5, 6, 7, 9, 8, 10, 11, 12, 13, 14)))   # 融券：9 賣出、8 買進


def _margin_row(code: str, get, note) -> dict:
    """get(欄) → 原始字串；前日餘額或今日餘額無法解析的列回傳 None（略過）。"""
    row = {"stock_code": code, **{c: clean_number(get(c), int) for c in MARGIN_COLS},
           "note": str(note or "").strip()[:20] or None}
    if None in (row["margin_prev"], row["margin_balance"], row["short_prev"], row["short_balance"]):
        return None
    return row


def _margin_total(mp, mb, sp, sb, ap, ab) -> dict:
    vals = [clean_number(v, int) for v in (mp, mb, sp, sb, ap, ab)]
    if None in vals:
        raise SchemaError("融資融券官方合計有空值：" + "、".join(map(str, (mp, mb, sp, sb, ap, ab))))
    return dict(zip(("margin_prev", "margin_balance", "short_prev", "short_balance", "amount_prev", "amount_balance"), vals))


def parse_twse_margin(data: dict) -> tuple:
    """
    MI_MARGN（selectType=ALL）→ (列, 官方合計)。列含股票、ETF、其他證券，由呼叫端分流；
    官方合計 = 信用交易統計（含 ETF）：融資、融券（張）、融資金額（仟元）的前日與今日餘額。
    stat 不是 OK 或明細沒有列 → ([], None)（官方尚無資料）；明細欄位、groups 或統計表不符 → SchemaError。
    """
    if data.get("stat") != "OK":
        return [], None
    tables = data.get("tables") or []
    detail = next((t for t in tables if (t.get("fields") or [None])[0] == "代號"), None)
    if detail is None:
        if any(t.get("data") for t in tables):
            raise SchemaError("MI_MARGN 找不到「代號」開頭的明細表")
        return [], None
    if not detail.get("data"):
        return [], None
    fields = detail["fields"]
    groups = [(g.get("title"), g.get("span")) for g in detail.get("groups") or []][:3]
    bad = [f"{i}:{name}" for i, name in TWSE_MARGIN_POS.items() if i >= len(fields) or fields[i] != name]
    if groups != TWSE_MARGIN_GROUPS or bad:
        raise SchemaError(f"MI_MARGN 欄位不符：groups {groups}，位置 {'、'.join(bad) or '正常'}")
    rows = []
    for r in detail["data"]:
        if len(r) < 16:
            continue
        row = _margin_row(str(r[0]).strip(), lambda c: r[TWSE_MARGIN_IDX[c]], r[15])
        if row:
            rows.append(row)
    total_t = next((t for t in tables if (t.get("fields") or [None])[0] == "項目"), None)
    if total_t is None or not {"前日餘額", "今日餘額"} <= set(total_t["fields"]):
        raise SchemaError("MI_MARGN 找不到信用交易統計")
    i, j = total_t["fields"].index("前日餘額"), total_t["fields"].index("今日餘額")
    by = {}
    for r in total_t.get("data") or []:
        label = str(r[0])
        key = "amount" if label.startswith("融資金額(仟元") else "margin" if label.startswith("融資(") else \
            "short" if label.startswith("融券(") else None
        if key and len(r) > max(i, j):
            by[key] = (r[i], r[j])
    if set(by) != {"margin", "short", "amount"}:
        raise SchemaError("MI_MARGN 信用交易統計列不符：" + "、".join(str(r[0]) for r in total_t.get("data") or []))
    return rows, _margin_total(*by["margin"], *by["short"], *by["amount"])


def parse_tpex_margin(data: dict) -> tuple:
    """
    櫃買 margin/balance → (列, 官方合計)。欄名不重複，依名稱取值；官方合計在 summary（實測是陣列，
    舊格式可能是字串化陣列，兩種都接受），與 fields 同欄位對齊：「合計(張)」列、「融資金(仟元)」列。
    沒有資料列 → ([], None)；欄位或 summary 不符 → SchemaError。
    """
    tables = [t for t in data.get("tables") or [] if t.get("data")]
    if not tables:
        return [], None
    t = tables[0]
    idx = {f: i for i, f in enumerate(t.get("fields") or [])}
    need = ("代號", "備註", *TPEX_MARGIN_COLS.values())
    miss = [f for f in need if f not in idx]
    if miss:
        raise SchemaError("margin/balance 欄位不符，缺：" + "、".join(miss))
    rows = []
    for r in t["data"]:
        if len(r) < len(idx):
            continue
        row = _margin_row(str(r[idx["代號"]]).strip(), lambda c: r[idx[TPEX_MARGIN_COLS[c]]], r[idx["備註"]])
        if row:
            rows.append(row)
    summary = t.get("summary") or []
    if isinstance(summary, str):
        summary = json.loads(summary)
    lots = next((s for s in summary if any("合計" in str(x) for x in s)), None)
    amount = next((s for s in summary if any("融資金(仟元" in str(x) for x in s)), None)
    if lots is None or amount is None or min(len(lots), len(amount)) < len(idx):
        raise SchemaError(f"margin/balance summary 不符：{str(summary)[:200]}")
    mp, mb, sp, sb = (idx[f] for f in ("前資餘額(張)", "資餘額", "前券餘額(張)", "券餘額"))
    return rows, _margin_total(lots[mp], lots[mb], lots[sp], lots[sb], amount[mp], amount[mb])


def fetch_twse_margin(d: date) -> tuple:
    return parse_twse_margin(_of_day(request("GET", f"{TWSE}/marginTrading/MI_MARGN",
                                     params={"response": "json", "date": f"{d:%Y%m%d}", "selectType": "ALL"}), d))


def fetch_tpex_margin(d: date) -> tuple:
    return parse_tpex_margin(_of_day(request("POST", f"{TPEX}/margin/balance", data={"date": f"{d:%Y/%m/%d}", "response": "json"}), d))


# ─── 借券賣出（第 11 輪 B14；上市 TWT93U、上櫃 margin/sbl；股；股票、ETF、其他證券同一個回應）──
# 兩個回應都是「融券 6 欄＋借券賣出 6 欄」，欄名重複，依位置取值；位置 → 欄名（用來驗證沒有改版）。只存借券賣出那 6 欄
SBL_COLS = ("sbl_prev", "sbl_sell", "sbl_return", "sbl_adjust", "sbl_balance", "sbl_limit")
SBL_POS = {"TWSE": {0: "代號", 8: "前日餘額", 9: "當日賣出", 10: "當日還券", 11: "當日調整", 12: "當日餘額", 13: "次一營業日可限額", 14: "備註"},
           "TPEx": {0: "股票代號", 8: "前日餘額", 9: "當日賣出", 10: "當日還券", 11: "當日調整數額", 12: "當日餘額",
                    13: "次一營業日可借券賣出限額", 14: "備註"}}
TWSE_SBL_GROUPS = [("股票", 2), ("融券", 6), ("借券賣出", 6)]


def parse_sbl(data: dict, d: date, market: str) -> list:
    """
    TWT93U（上市）／margin/sbl（上櫃）→ [{stock_code, sbl_prev…sbl_limit（股）, note}]，含股票、ETF、其他證券，由呼叫端分流。
    回應日期不是 d（20:30 第一次更新前可能還是前一個交易日）、stat 不是 OK、沒有資料列 → []（尚未公布，不算失敗）。
    欄位（上市另驗 groups）不符 → SchemaError。上市最後一列「合計」（代號空白）不是個股，略過。
    """
    if str(data.get("stat", "")).upper() != "OK" or str(data.get("date")) != f"{d:%Y%m%d}":
        return []
    t = data if market == "TWSE" else next(iter(data.get("tables") or []), {})
    if not t.get("data"):
        return []
    fields, pos = t.get("fields") or [], SBL_POS[market]
    bad = [f"{i}:{name}" for i, name in pos.items() if i >= len(fields) or fields[i] != name]
    groups = [(g.get("title"), g.get("span")) for g in t.get("groups") or []][:3] if market == "TWSE" else None
    if bad or (market == "TWSE" and groups != TWSE_SBL_GROUPS):
        raise SchemaError(f"借券賣出（{market}）欄位不符：groups {groups}，位置 {'、'.join(bad) or '正常'}")
    rows = []
    for r in t["data"]:
        code = str(r[0]).strip() if r else ""
        if len(r) < 15 or not code:
            continue                                    # 合計列、短列
        row = {"stock_code": code, **{c: clean_number(r[8 + i], int) for i, c in enumerate(SBL_COLS)},
               "note": str(r[14] or "").strip()[:20] or None}
        if row["sbl_prev"] is not None and row["sbl_balance"] is not None:
            rows.append(row)
    return rows


def sbl_mismatch(rows: list) -> list:
    """「前日餘額 + 當日賣出 − 當日還券 + 當日調整 ≠ 當日餘額」的代號（官方公式；只印警告，照存）。"""
    v = lambda r, c: r[c] or 0
    return [r["stock_code"] for r in rows
            if r["sbl_prev"] + v(r, "sbl_sell") - v(r, "sbl_return") + v(r, "sbl_adjust") != r["sbl_balance"]]


def fetch_sbl(d: date, market: str) -> list:
    if market == "TWSE":
        data = request("GET", f"{TWSE}/marginTrading/TWT93U", params={"date": f"{d:%Y%m%d}", "response": "json"})
    else:
        data = request("POST", f"{TPEX}/margin/sbl", data={"date": f"{d:%Y/%m/%d}", "response": "json"})
    return parse_sbl(data, d, market)


# ─── 外資及陸資持股（第 29 輪 F29-4；上市 MI_QFIIS、上櫃 insti/qfii；股數為股、比率為 %；股票、ETF 同一個回應）──
QFII_COLS = ("issued", "fh_shares", "fh_ratio", "avail_ratio", "limit_ratio")
QFII_POS = {"TWSE": {0: "證券代號", 3: "發行股數", 5: "全體外資及陸資持有股數", 6: "外資及陸資尚可投資比率",
                     7: "全體外資及陸資持股比率", 8: "外資及陸資共用法令投資上限比率"},
            "TPEx": {1: "代號", 3: "發行股數(A)", 5: "僑外資及陸資持有股數(C)", 6: "僑外資及陸資尚可投資比率(D=B/A)",
                     7: "僑外資及陸資持股比率(E=C/A)", 8: "法令投資上限比率(F)"}}


def parse_qfii(data: dict, d: date, market: str) -> list:
    """
    MI_QFIIS（上市）／insti/qfii（上櫃）→ [{stock_code, issued, fh_shares（股）, fh_ratio, avail_ratio, limit_ratio（%）}]，含 ETF，由呼叫端只留股票。
    回應日期不是 d、stat 不是 OK、沒有資料列 → []（尚未公布，不算失敗）；欄位不符 → SchemaError。
    """
    if str(data.get("stat", "")).upper() != "OK" or str(data.get("date")) != f"{d:%Y%m%d}":
        return []
    t = data if market == "TWSE" else next(iter(data.get("tables") or []), {})
    if not t.get("data"):
        return []
    fields, pos = t.get("fields") or [], QFII_POS[market]
    bad = [f"{i}:{name}" for i, name in pos.items() if i >= len(fields) or fields[i] != name]
    if bad:
        raise SchemaError(f"外資持股（{market}）欄位不符：{'、'.join(bad)}")
    k, pct = min(pos), lambda v: clean_number(str(v).replace("%", ""))      # 代號欄：上市第 0 欄、上櫃第 1 欄（第 0 欄是排行）
    rows = []
    for r in t["data"]:
        if len(r) <= 8:
            continue
        row = {"stock_code": str(r[k]).strip(), "issued": clean_number(r[3], int), "fh_shares": clean_number(r[5], int),
               "fh_ratio": pct(r[7]), "avail_ratio": pct(r[6]), "limit_ratio": pct(r[8])}
        if row["stock_code"] and row["fh_ratio"] is not None:
            rows.append(row)
    return rows


def fetch_qfii(d: date, market: str) -> list:
    if market == "TWSE":
        data = request("GET", f"{TWSE}/fund/MI_QFIIS", params={"date": f"{d:%Y%m%d}", "selectType": "ALLBUT0999", "response": "json"})
    else:
        data = request("POST", f"{TPEX}/insti/qfii", data={"date": f"{d:%Y/%m/%d}", "response": "json"})
    return parse_qfii(data, d, market)


# ─── 批次寫入 ─────────────────────────────────────────────
def merge_stocks(cursor, rows: list, trade_date: date):
    """
    rows: [{stock_code, stock_name, market_type}]。新股票新增；既有股票的名稱與市場別
    只在 trade_date ≥ 資料庫最新日線日期時更新（補抓舊日期不可蓋掉最新值）。
    """
    latest = cursor.execute("SELECT MAX(trade_date) FROM daily_prices").fetchone()[0]
    cursor.execute("""
        MERGE stocks AS t
        USING OPENJSON(?) WITH (
            stock_code NVARCHAR(10), stock_name NVARCHAR(50), market_type NVARCHAR(10)
        ) AS s
        ON t.stock_code = s.stock_code
        WHEN MATCHED AND ? = 1 THEN
            UPDATE SET stock_name = s.stock_name, market_type = s.market_type, updated_at = GETDATE()
        WHEN NOT MATCHED THEN
            INSERT (stock_code, stock_name, market_type)
            VALUES (s.stock_code, s.stock_name, s.market_type);
    """, db.to_json(rows), 1 if latest is None or trade_date >= latest else 0)


def merge_daily_prices(cursor, trade_date, rows: list):
    cursor.execute("""
        MERGE daily_prices AS t
        USING (
            SELECT st.stock_id, j.*
            FROM OPENJSON(?) WITH (
                stock_code  NVARCHAR(10),
                open_price  DECIMAL(10,2), high_price  DECIMAL(10,2),
                low_price   DECIMAL(10,2), close_price DECIMAL(10,2),
                volume      BIGINT,        trade_value BIGINT,
                trade_count INT,           change      DECIMAL(10,2)
            ) AS j
            JOIN stocks st ON st.stock_code = j.stock_code
        ) AS s
        ON t.stock_id = s.stock_id AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            open_price = s.open_price, high_price = s.high_price,
            low_price  = s.low_price,  close_price = s.close_price,
            volume = s.volume, trade_value = s.trade_value,
            trade_count = s.trade_count, change = s.change
        WHEN NOT MATCHED THEN
            INSERT (stock_id, trade_date, open_price, high_price, low_price, close_price,
                    volume, trade_value, trade_count, change)
            VALUES (s.stock_id, ?, s.open_price, s.high_price, s.low_price, s.close_price,
                    s.volume, s.trade_value, s.trade_count, s.change);
    """, db.to_json(rows), trade_date, trade_date)


def merge_fundamentals(cursor, trade_date, rows: list):
    """只寫入當天有行情列的股票（與拆分前相同），所以要先寫行情。"""
    cursor.execute("""
        MERGE stock_fundamentals AS t
        USING (
            SELECT st.stock_id, j.*
            FROM OPENJSON(?) WITH (
                stock_code NVARCHAR(10),
                eps        DECIMAL(10,2), pe_ratio       DECIMAL(10,2),
                pb_ratio   DECIMAL(10,2), dividend_yield DECIMAL(10,4)
            ) AS j
            JOIN stocks st ON st.stock_code = j.stock_code
            JOIN daily_prices dp ON dp.stock_id = st.stock_id AND dp.trade_date = ?
        ) AS s
        ON t.stock_id = s.stock_id AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            eps = s.eps, pe_ratio = s.pe_ratio, pb_ratio = s.pb_ratio, dividend_yield = s.dividend_yield
        WHEN NOT MATCHED THEN
            INSERT (stock_id, trade_date, eps, pe_ratio, pb_ratio, dividend_yield)
            VALUES (s.stock_id, ?, s.eps, s.pe_ratio, s.pb_ratio, s.dividend_yield);
    """, db.to_json(rows), trade_date, trade_date, trade_date)


def merge_institutional(cursor, trade_date, rows: list):
    """只寫入 stocks 表已有的股票（新股票由當天行情建立）。"""
    cursor.execute("""
        MERGE institutional_trades AS t
        USING (
            SELECT st.stock_id, j.*
            FROM OPENJSON(?) WITH (
                stock_code NVARCHAR(10),
                foreign_net BIGINT, trust_net BIGINT, dealer_net BIGINT, total_net BIGINT
            ) AS j
            JOIN stocks st ON st.stock_code = j.stock_code
        ) AS s
        ON t.stock_id = s.stock_id AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            foreign_net = s.foreign_net, trust_net = s.trust_net,
            dealer_net = s.dealer_net, total_net = s.total_net
        WHEN NOT MATCHED THEN
            INSERT (stock_id, trade_date, foreign_net, trust_net, dealer_net, total_net)
            VALUES (s.stock_id, ?, s.foreign_net, s.trust_net, s.dealer_net, s.total_net);
    """, db.to_json(rows), trade_date, trade_date)


def merge_etfs(cursor, rows: list, market: str, trade_date: date):
    """ETF 清單（與 stocks 分開）。名稱、市場別只在 trade_date ≥ ETF 日線最新日期時更新（同 merge_stocks）。"""
    cursor.execute("""
        DECLARE @latest DATE = (SELECT MAX(trade_date) FROM etf_daily);
        MERGE etfs AS t
        USING OPENJSON(?) WITH (stock_code NVARCHAR(10), stock_name NVARCHAR(50)) AS s
        ON t.etf_code = s.stock_code
        WHEN MATCHED AND (@latest IS NULL OR ? >= @latest) THEN
            UPDATE SET etf_name = s.stock_name, market_type = ?, updated_at = GETDATE()
        WHEN NOT MATCHED THEN
            INSERT (etf_code, etf_name, market_type) VALUES (s.stock_code, s.stock_name, ?);
    """, db.to_json([{"stock_code": r["stock_code"], "stock_name": r["stock_name"]} for r in rows]),
        trade_date, market, market)


def merge_etf_daily(cursor, trade_date, rows: list):
    cursor.execute("""
        MERGE etf_daily AS t
        USING (
            SELECT e.etf_id, j.*
            FROM OPENJSON(?) WITH (
                stock_code  NVARCHAR(10),
                open_price  DECIMAL(10,2), high_price  DECIMAL(10,2),
                low_price   DECIMAL(10,2), close_price DECIMAL(10,2),
                volume      BIGINT,        trade_value BIGINT,
                trade_count INT,           change      DECIMAL(10,2)
            ) AS j
            JOIN etfs e ON e.etf_code = j.stock_code
        ) AS s
        ON t.etf_id = s.etf_id AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            open_price = s.open_price, high_price = s.high_price,
            low_price  = s.low_price,  close_price = s.close_price,
            volume = s.volume, trade_value = s.trade_value,
            trade_count = s.trade_count, change = s.change
        WHEN NOT MATCHED THEN
            INSERT (etf_id, trade_date, open_price, high_price, low_price, close_price,
                    volume, trade_value, trade_count, change)
            VALUES (s.etf_id, ?, s.open_price, s.high_price, s.low_price, s.close_price,
                    s.volume, s.trade_value, s.trade_count, s.change);
    """, db.to_json(rows), trade_date, trade_date)


# 融資融券個股表：股票寫 margin_trades（只寫 stocks 已有的），ETF 寫 etf_margin（只寫 etfs 已有的）
_MARGIN_TABLE = {"stock": ("margin_trades", "stocks", "stock_id", "stock_code"),
                 "etf": ("etf_margin", "etfs", "etf_id", "etf_code")}


def merge_margin(cursor, trade_date, rows: list, kind: str):
    table, ref, key, code = _MARGIN_TABLE[kind]
    cols = ", ".join(MARGIN_COLS)
    cursor.execute(f"""
        MERGE {table} AS t
        USING (
            SELECT r.{key}, j.*
            FROM OPENJSON(?) WITH (
                stock_code NVARCHAR(10),
                margin_buy INT, margin_sell INT, margin_redeem INT, margin_prev INT, margin_balance INT, margin_limit INT,
                short_sell INT, short_buy INT, short_redeem INT, short_prev INT, short_balance INT, short_limit INT,
                offset_lots INT, note NVARCHAR(20)
            ) AS j
            JOIN {ref} r ON r.{code} = j.stock_code
        ) AS s
        ON t.{key} = s.{key} AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            {", ".join(f"{c} = s.{c}" for c in MARGIN_COLS)}, note = s.note
        WHEN NOT MATCHED THEN
            INSERT ({key}, trade_date, {cols}, note)
            VALUES (s.{key}, ?, {", ".join(f"s.{c}" for c in MARGIN_COLS)}, s.note);
    """, db.to_json(rows), trade_date, trade_date)


_SBL_TABLE = {"stock": ("sbl_trades", "stocks", "stock_id", "stock_code"), "etf": ("etf_sbl", "etfs", "etf_id", "etf_code")}


def merge_sbl(cursor, trade_date, rows: list, kind: str):
    """借券賣出個股表：股票寫 sbl_trades（只寫 stocks 已有的），ETF 寫 etf_sbl（只寫 etfs 已有的）；同一天重抓 = 覆寫。"""
    table, ref, key, code = _SBL_TABLE[kind]
    cursor.execute(f"""
        MERGE {table} AS t
        USING (
            SELECT r.{key}, j.*
            FROM OPENJSON(?) WITH (
                stock_code NVARCHAR(10), sbl_prev BIGINT, sbl_sell BIGINT, sbl_return BIGINT, sbl_adjust BIGINT,
                sbl_balance BIGINT, sbl_limit BIGINT, note NVARCHAR(20)
            ) AS j
            JOIN {ref} r ON r.{code} = j.stock_code
        ) AS s
        ON t.{key} = s.{key} AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            {", ".join(f"{c} = s.{c}" for c in SBL_COLS)}, note = s.note
        WHEN NOT MATCHED THEN
            INSERT ({key}, trade_date, {", ".join(SBL_COLS)}, note)
            VALUES (s.{key}, ?, {", ".join(f"s.{c}" for c in SBL_COLS)}, s.note);
    """, db.to_json(rows), trade_date, trade_date)


def merge_qfii(cursor, trade_date, rows: list):
    """外資持股（第 29 輪 F29-4）：只寫 stocks 已有的股票；同一天重抓 = 覆寫。"""
    cursor.execute(f"""
        MERGE foreign_holdings AS t
        USING (
            SELECT r.stock_id, j.*
            FROM OPENJSON(?) WITH (
                stock_code NVARCHAR(10), issued BIGINT, fh_shares BIGINT,
                fh_ratio DECIMAL(6,2), avail_ratio DECIMAL(6,2), limit_ratio DECIMAL(6,2)
            ) AS j
            JOIN stocks r ON r.stock_code = j.stock_code
        ) AS s
        ON t.stock_id = s.stock_id AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            {", ".join(f"{c} = s.{c}" for c in QFII_COLS)}
        WHEN NOT MATCHED THEN
            INSERT (stock_id, trade_date, {", ".join(QFII_COLS)})
            VALUES (s.stock_id, ?, {", ".join(f"s.{c}" for c in QFII_COLS)});
    """, db.to_json(rows), trade_date, trade_date)


# ─── 當沖（第 55 輪 F55-1；上市 TWTB4U、上櫃 intraday/stat；股、元；官方 T+2 日為最終數字）──
DT_FIELDS = ["證券代號", "證券名稱", "暫停現股賣出後現款買進當沖註記", "當日沖銷交易成交股數", "當日沖銷交易買進成交金額", "當日沖銷交易賣出成交金額"]
DT_TOTAL = ["當日沖銷交易總成交股數", "當日沖銷交易總成交股數占市場比重", "當日沖銷交易總買進成交金額", "當日沖銷交易總買進成交金額占市場比重",
            "當日沖銷交易總賣出成交金額", "當日沖銷交易總賣出成交金額占市場比重"]
DT_COLS = ("dt_volume", "buy_value", "sell_value")


def parse_daytrade(data: dict, d: date, market: str) -> tuple:
    """
    第 55 輪：→ (detail, total)。detail = [{stock_code, dt_volume, buy_value, sell_value, no_sell_first}]（含 ETF、其他證券，由呼叫端分流）；
    total = {dt_volume, vol_pct, buy_value, buy_pct, sell_value, sell_pct, n_rows}。stat 含「參數」→ SchemaError；
    stat 不是 ok、日期不是 d、沒有資料列 → ([], None)（尚未公布；週日的回應欄位不同，不檢查）。有資料列時才檢查欄位。
    """
    stat = str(data.get("stat", ""))
    if "參數" in stat:
        raise SchemaError(f"當沖（{market}）格式不符：{stat[:200]}")
    tables = data.get("tables") or []
    if stat.lower() != "ok" or str(data.get("date")) != f"{d:%Y%m%d}" or not any(t.get("data") for t in tables):
        return [], None
    head = [str(f).replace("%", "") for f in (tables[0].get("fields") or [])] if tables else []
    if len(tables) < 2 or tables[1].get("fields") != DT_FIELDS or head != DT_TOTAL or len(tables[0].get("data") or []) != 1:
        why = f"表 {len(tables)} 張，明細欄位 {tables[1].get('fields') if len(tables) > 1 else None}，合計欄位 {head}"
        raise SchemaError(f"當沖（{market}）格式不符：{why[:200]}")
    detail = []
    for r in tables[1].get("data") or []:
        if len(r) < 6:
            continue
        row = {"stock_code": str(r[0]).strip(), **{c: clean_number(r[3 + i], int) for i, c in enumerate(DT_COLS)},
               "no_sell_first": int(bool(str(r[2] or "").strip()))}
        if all(row[c] is not None for c in DT_COLS):
            detail.append(row)                          # 無法解析的列略過
    t = tables[0]["data"][0]
    total = {"dt_volume": clean_number(t[0], int), "vol_pct": clean_number(str(t[1]).replace("%", "")),
             "buy_value": clean_number(t[2], int), "buy_pct": clean_number(str(t[3]).replace("%", "")),
             "sell_value": clean_number(t[4], int), "sell_pct": clean_number(str(t[5]).replace("%", "")),
             "n_rows": len(tables[1].get("data") or [])}
    if any(v is None for v in total.values()):          # 第 55 輪 QA55-01（D276）：合計列無法解析 → 格式不符
        raise SchemaError(f"當沖（{market}）格式不符：合計列無法解析 {t}"[:200])
    return detail, total


def fetch_daytrade(d: date, market: str) -> tuple:
    if market == "TWSE":
        data = request("GET", f"{TWSE}/dayTrading/TWTB4U", params={"date": f"{d:%Y%m%d}", "selectType": "All", "response": "json"})
    else:
        data = request("POST", f"{TPEX}/intraday/stat", data={"type": "Daily", "date": f"{d:%Y/%m/%d}", "response": "json"})
    return parse_daytrade(data, d, market)


_DT_TABLE = {"stock": ("day_trades", "stocks", "stock_id", "stock_code"), "etf": ("etf_day_trades", "etfs", "etf_id", "etf_code")}


def merge_daytrade(cursor, trade_date, rows: list, kind: str, market: str):
    """第 55 輪：當沖個股表（只寫 stocks／etfs 已有的代號）；覆蓋整天：同一天、同市場這次沒有的代號刪除（只在這次有資料列時呼叫）。"""
    table, ref, key, code = _DT_TABLE[kind]
    data = db.to_json(rows)
    cursor.execute(f"""
        DELETE x FROM {table} x JOIN {ref} r ON r.{key} = x.{key}
        WHERE x.trade_date = ? AND r.market_type = ?
          AND r.{code} NOT IN (SELECT stock_code FROM OPENJSON(?) WITH (stock_code NVARCHAR(10)))""", trade_date, market, data)
    cursor.execute(f"""
        MERGE {table} AS t
        USING (
            SELECT r.{key}, j.*
            FROM OPENJSON(?) WITH (
                stock_code NVARCHAR(10), dt_volume BIGINT, buy_value BIGINT, sell_value BIGINT, no_sell_first BIT
            ) AS j
            JOIN {ref} r ON r.{code} = j.stock_code
        ) AS s
        ON t.{key} = s.{key} AND t.trade_date = ?
        WHEN MATCHED THEN UPDATE SET
            dt_volume = s.dt_volume, buy_value = s.buy_value, sell_value = s.sell_value, no_sell_first = s.no_sell_first, updated_at = GETDATE()
        WHEN NOT MATCHED THEN
            INSERT ({key}, trade_date, dt_volume, buy_value, sell_value, no_sell_first)
            VALUES (s.{key}, ?, s.dt_volume, s.buy_value, s.sell_value, s.no_sell_first);
    """, data, trade_date, trade_date)


def merge_daytrade_market(cursor, trade_date, market: str, total: dict, today: date, fin: int):
    """第 55 輪：官方合計一天一市場一列；fetched_on = 抓取的台灣日期，重抓覆寫全部欄位。"""
    cursor.execute("""
        MERGE day_trade_market AS t
        USING OPENJSON(?) WITH (
            trade_date DATE, market NVARCHAR(10), dt_volume BIGINT, vol_pct DECIMAL(5,2), buy_value BIGINT, buy_pct DECIMAL(5,2),
            sell_value BIGINT, sell_pct DECIMAL(5,2), n_rows INT, fetched_on DATE, fin BIT
        ) AS s
        ON t.trade_date = s.trade_date AND t.market = s.market
        WHEN MATCHED THEN UPDATE SET
            dt_volume = s.dt_volume, vol_pct = s.vol_pct, buy_value = s.buy_value, buy_pct = s.buy_pct, sell_value = s.sell_value,
            sell_pct = s.sell_pct, n_rows = s.n_rows, fetched_on = s.fetched_on, fin = s.fin, updated_at = GETDATE()
        WHEN NOT MATCHED THEN
            INSERT (trade_date, market, dt_volume, vol_pct, buy_value, buy_pct, sell_value, sell_pct, n_rows, fetched_on, fin)
            VALUES (s.trade_date, s.market, s.dt_volume, s.vol_pct, s.buy_value, s.buy_pct, s.sell_value, s.sell_pct, s.n_rows, s.fetched_on, s.fin);
    """, db.to_json([{"trade_date": str(trade_date), "market": market, **total, "fetched_on": str(today), "fin": fin}]))


def dt_final(d: date, market: str, today: date, closed, cur) -> int:
    """第 55 輪（R117）：抓取日晚於 T+2，或等於 T+2 而且 day_trade_market 已有同市場 T+2 那天的列（官方當晚已公布）→ 1。"""
    t2 = t2_day(d, closed)
    if today != t2:
        return int(today > t2)
    return int(cur.execute("SELECT COUNT(*) FROM day_trade_market WHERE trade_date = ? AND market = ?", t2, market).fetchone()[0] > 0)


def collect_daytrade(d: date, market: str, cache: dict, today=None, fix=False) -> int:
    """第 55 輪：抓取並寫入一市場一天的當沖，回傳股票筆數（0 = 官方尚無資料）。fix = catch-up 的 dt_fix 重抓（印 🔁／ℹ️）。"""
    detail, total = fetch_daytrade(d, market)
    stocks = [r for r in detail if is_valid_stock_code(r["stock_code"])]
    etfs = [r for r in detail if is_etf_code(r["stock_code"])]
    name = "上市" if market == "TWSE" else "上櫃"
    if not stocks:
        if fix:
            print(f"  ℹ️  當沖重抓 {d} {name}：官方這次沒有資料，保留原本的數字")
        return 0
    if sum(r["dt_volume"] for r in detail) != total["dt_volume"]:
        print(f"  ⚠️  dt.{market} 明細股數合計 {sum(r['dt_volume'] for r in detail):,} 和官方合計 {total['dt_volume']:,} 不同（照存）")
    today = today or tw_now().date()

    def write(cur):
        closed = cache["closed"] if "closed" in cache else cache.setdefault("closed", load_closed(cur))
        fin = dt_final(d, market, today, closed, cur)
        merge_daytrade(cur, d, stocks, "stock", market)
        if etfs:
            merge_daytrade(cur, d, etfs, "etf", market)
        merge_daytrade_market(cur, d, market, total, today, fin)
        return fin
    fin = _save(write)
    if fix:
        print(f"  🔁 當沖重抓 {d} {name}：股票 {len(stocks):,} 筆、ETF {len(etfs):,} 筆，{'最終版' if fin else '參考值'}")
    return len(stocks)


def merge_margin_market(cursor, trade_date, market: str, total: dict):
    cursor.execute("""
        MERGE margin_market AS t
        USING OPENJSON(?) WITH (
            trade_date DATE, market NVARCHAR(10),
            margin_prev BIGINT, margin_balance BIGINT, short_prev BIGINT, short_balance BIGINT,
            amount_prev BIGINT, amount_balance BIGINT
        ) AS s
        ON t.trade_date = s.trade_date AND t.market = s.market
        WHEN MATCHED THEN UPDATE SET
            margin_prev = s.margin_prev, margin_balance = s.margin_balance, short_prev = s.short_prev,
            short_balance = s.short_balance, amount_prev = s.amount_prev, amount_balance = s.amount_balance
        WHEN NOT MATCHED THEN
            INSERT (trade_date, market, margin_prev, margin_balance, short_prev, short_balance, amount_prev, amount_balance)
            VALUES (s.trade_date, s.market, s.margin_prev, s.margin_balance, s.short_prev, s.short_balance,
                    s.amount_prev, s.amount_balance);
    """, db.to_json([{"trade_date": str(trade_date), "market": market, **total}]))


def merge_market_index(cursor, rows: list):
    cursor.execute("""
        MERGE market_index AS t
        USING OPENJSON(?) WITH (
            index_code NVARCHAR(10), trade_date DATE,
            open_price DECIMAL(10,2), high_price DECIMAL(10,2), low_price DECIMAL(10,2),
            close_price DECIMAL(10,2), change DECIMAL(10,2)
        ) AS s
        ON t.index_code = s.index_code AND t.trade_date = s.trade_date
        WHEN MATCHED THEN UPDATE SET
            open_price = s.open_price, high_price = s.high_price, low_price = s.low_price,
            close_price = s.close_price, change = s.change
        WHEN NOT MATCHED THEN
            INSERT (index_code, trade_date, open_price, high_price, low_price, close_price, change)
            VALUES (s.index_code, s.trade_date, s.open_price, s.high_price, s.low_price,
                    s.close_price, s.change);
    """, db.to_json(rows))


def merge_twse_index(cursor, rows: list):
    """第 51 輪 F51-2：證交所價格／報酬指數（MERGE，同一天重抓 = 覆寫）。"""
    cursor.execute("""
        MERGE twse_index AS t
        USING OPENJSON(?) WITH (
            trade_date DATE, kind CHAR(1), seq SMALLINT, index_name NVARCHAR(40), close_price DECIMAL(12,2), change DECIMAL(12,2)
        ) AS s
        ON t.trade_date = s.trade_date AND t.kind = s.kind AND t.index_name = s.index_name
        WHEN MATCHED THEN UPDATE SET seq = s.seq, close_price = s.close_price, change = s.change
        WHEN NOT MATCHED THEN
            INSERT (trade_date, kind, seq, index_name, close_price, change)
            VALUES (s.trade_date, s.kind, s.seq, s.index_name, s.close_price, s.change);
    """, db.to_json(rows))


def _amount_unit(name: str):
    """BFI82U 單位名稱 → 代碼。「外資及陸資(不含外資自營商)」也含「外資自營商」字樣，判斷順序不可對調。"""
    if name.startswith("外資及陸資"):
        return "foreign"
    if name.startswith("外資自營商"):
        return "foreign_dealer"
    if name.startswith("自營商"):
        return "dealer_hedge" if "避險" in name else "dealer_self"
    if name.startswith("投信"):
        return "trust"
    if name.startswith("合計"):
        return "total"
    return None


def parse_insti_amount(data: dict, d: date) -> list:
    """BFI82U 回應 → [{trade_date, unit, buy_amount, sell_amount, net_amount}]（元）；休市或欄位不符回傳 []。"""
    if data.get("stat") != "OK":
        return []
    idx = {f: i for i, f in enumerate(data.get("fields", []))}
    need = ("單位名稱", "買進金額", "賣出金額", "買賣差額")
    if not set(need) <= idx.keys():
        return []
    rows = {}
    for row in data.get("data", []):
        if len(row) <= max(idx[f] for f in need):
            continue
        unit = _amount_unit(str(row[idx["單位名稱"]]).strip())
        if unit:
            rows[unit] = {"trade_date": d.isoformat(), "unit": unit,
                          "market": "TWSE", "buy_amount": clean_number(row[idx["買進金額"]], int),
                          "sell_amount": clean_number(row[idx["賣出金額"]], int),
                          "net_amount": clean_number(row[idx["買賣差額"]], int)}
    return list(rows.values())


def fetch_twse_insti_amount(d: date) -> list:
    data = _of_day(request("GET", f"{TWSE}/fund/BFI82U",
                   params={"response": "json", "type": "day", "dayDate": f"{d:%Y%m%d}"}), d)
    return parse_insti_amount(data, d)


# 上櫃 insti/summary 的單位名稱（去掉前面的全形空白與「*」）→ 代碼；「外資及陸資合計」「自營商合計」不存（避免重複）
TPEX_AMOUNT_UNIT = {"外資及陸資(不含自營商)": "foreign", "外資自營商": "foreign_dealer", "投信": "trust",
                    "自營商(自行買賣)": "dealer_self", "自營商(避險)": "dealer_hedge", "三大法人合計": "total"}


def parse_tpex_insti_amount(data: dict, d: date) -> list:
    """
    上櫃 insti/summary 回應 → 與 parse_insti_amount 同形的 6 列（market = TPEx，元）。
    休市、stat 不是 ok、回應日期不是 d、欄位不符或 6 個單位不齊 → []（不寫入）。
    「三大法人合計」不含外資自營商（官方 notes），與上市「合計」口徑相同。
    """
    if str(data.get("stat", "")).lower() != "ok" or data.get("date") not in (None, f"{d:%Y%m%d}"):
        return []
    need = ("單位名稱", "買進金額(元)", "賣出金額(元)", "買賣超(元)")
    for table in data.get("tables", []):
        idx = {f: i for i, f in enumerate(table.get("fields", []))}
        if not set(need) <= idx.keys():
            continue
        rows = {}
        for row in table.get("data", []):
            if len(row) <= max(idx[f] for f in need):
                continue
            unit = TPEX_AMOUNT_UNIT.get(str(row[idx["單位名稱"]]).strip().rstrip("*"))
            if unit:
                rows[unit] = {"trade_date": d.isoformat(), "market": "TPEx", "unit": unit,
                              "buy_amount": clean_number(row[idx["買進金額(元)"]], int),
                              "sell_amount": clean_number(row[idx["賣出金額(元)"]], int),
                              "net_amount": clean_number(row[idx["買賣超(元)"]], int)}
        return list(rows.values()) if len(rows) == len(TPEX_AMOUNT_UNIT) else []
    return []


def fetch_tpex_insti_amount(d: date) -> list:
    data = request("POST", f"{TPEX}/insti/summary", data={"date": f"{d:%Y/%m/%d}", "response": "json"})
    return parse_tpex_insti_amount(data, d)


def merge_insti_amount(cursor, rows: list):
    """rows 每列都要有 market（TWSE／TPEx）；同一天、同一市場、同一單位重複寫入 = 更新。"""
    cursor.execute("""
        MERGE insti_amount AS t
        USING OPENJSON(?) WITH (
            trade_date DATE, market NVARCHAR(10), unit NVARCHAR(20), buy_amount BIGINT, sell_amount BIGINT, net_amount BIGINT
        ) AS s
        ON t.trade_date = s.trade_date AND t.market = s.market AND t.unit = s.unit
        WHEN MATCHED THEN UPDATE SET
            buy_amount = s.buy_amount, sell_amount = s.sell_amount, net_amount = s.net_amount
        WHEN NOT MATCHED THEN
            INSERT (trade_date, market, unit, buy_amount, sell_amount, net_amount)
            VALUES (s.trade_date, s.market, s.unit, s.buy_amount, s.sell_amount, s.net_amount);
    """, db.to_json(rows))


def merge_breadth(cursor, row: dict):
    cursor.execute("""
        MERGE market_breadth AS t
        USING OPENJSON(?) WITH (
            trade_date DATE, market NVARCHAR(10), up INT, up_limit INT, down INT, down_limit INT, flat INT, no_trade INT
        ) AS s
        ON t.trade_date = s.trade_date AND t.market = s.market
        WHEN MATCHED THEN UPDATE SET
            up = s.up, up_limit = s.up_limit, down = s.down, down_limit = s.down_limit, flat = s.flat, no_trade = s.no_trade
        WHEN NOT MATCHED THEN
            INSERT (trade_date, market, up, up_limit, down, down_limit, flat, no_trade)
            VALUES (s.trade_date, s.market, s.up, s.up_limit, s.down, s.down_limit, s.flat, s.no_trade);
    """, db.to_json([row]))


def _save(fn, *args):
    conn = db.connect()
    try:
        result = fn(conn.cursor(), *args)
        conn.commit()
        return result
    finally:
        conn.close()


def collect_tpex_index(year: int, month: int) -> int:
    """寫入該月全部日期（MERGE，可重複執行）。"""
    rows = fetch_tpex_index(year, month)
    if rows:
        _save(merge_market_index, rows)
    print(f"  📈 櫃買指數 {year}/{month:02d}：{len(rows)} 天")
    return len(rows)


# ─── 單日收集 ─────────────────────────────────────────────
def _save_twse_indices(d: date, cache: dict):
    """
    第 51 輪 F51-2（D194、R74）：從同一份 MI_INDEX 回應寫入 twse_index（0 個新請求）。同一次 collect_for_date 只做一次（cache 旗標：
    prices.TWSE 寫過後 index.TAIEX 不再寫、不再印）。解析或資料庫錯誤（含 setup-db 前資料表不存在）只印 ⚠️，不影響個股與加權指數。
    """
    if cache.get("tidx"):
        return
    cache["tidx"] = True
    try:
        got = parse_twse_indices(cache["MI_INDEX"], d)
        for kind, title, _, what in TWSE_INDEX_TABLES:
            if got[kind] is None:
                print(f"  ⚠️  MI_INDEX 找不到{title}表或欄位不符，{what}未寫入（個股與加權指數照常）")
        rows = (got["P"] or []) + (got["R"] or [])
        notes = [f"{r['index_name']}（{r['note']}）" for r in rows if r["note"]]
        if notes:
            print(f"  ℹ️  證交所指數特殊處理註記：{'、'.join(notes[:3])}{f'…等 {len(notes)} 個' if len(notes) > 3 else ''}")
        if rows:
            _save(merge_twse_index, [{k: v for k, v in r.items() if k != "note"} for r in rows])
    except db.pyodbc.Error as e:
        print(f"  ⚠️  twse_index 寫入失敗（請確認已執行 setup-db）：{str(e).splitlines()[0][:120] if str(e) else type(e).__name__}")
    except PARSE_ERRORS as e:
        print(f"  ⚠️  MI_INDEX 證交所指數表解析失敗，類股指數與報酬指數未寫入（個股與加權指數照常）：{str(e)[:120]}")


def _quotes(market: str, d: date, cache: dict) -> tuple:
    """同一市場的行情回應只抓一次：股票行情、加權指數、ETF 共用；失敗也快取，同一次執行不重打。"""
    if market not in cache:
        try:
            if market == "TWSE":
                cache["MI_INDEX"] = _mi_index(d)                # 漲跌家數也從這個回應解析
                cache[market] = fetch_twse_daily(d, cache["MI_INDEX"])
            else:
                cache[market] = fetch_tpex_daily(d)
        except (FetchError, *PARSE_ERRORS) as e:
            cache[market] = e
    if isinstance(cache[market], Exception):
        raise cache[market]
    return cache[market]


def _collect_key(key: str, d: date, cache: dict) -> int:
    """抓取並寫入一個資料集，回傳筆數（0 = 官方尚無資料）。"""
    dataset, _, market = key.partition(".")
    if dataset in (PRICES, INDEX, ETF):
        rows, taiex, etf_raw = _quotes("TPEx" if market == "TPEx" else "TWSE", d, cache)
    if dataset == ETF:
        if not rows:
            return 0                                # 行情未公布
        etfs = parse_etf_quotes(etf_raw, market)    # 有股票列卻沒有 ETF 列 → SchemaError，只影響 etf.*
        _save(lambda cur: (merge_etfs(cur, etfs, market, d), merge_etf_daily(cur, d, etfs)))
        return len(etfs)
    if key == "prices.TWSE" or key == "index.TAIEX":
        if taiex:
            _save(merge_market_index, [taiex])
        elif rows:
            print("  ⚠️  MI_INDEX 找不到加權指數表")
        if rows:
            _save_twse_indices(d, cache)                # 第 51 輪 F51-2：同一份回應寫證交所類股、報酬指數（失敗只 ⚠️；同一次只寫一次）
        if key == "index.TAIEX":
            return 1 if taiex else 0
    if dataset == "prices":
        if rows:
            stocks = [{"stock_code": r["stock_code"], "stock_name": r["stock_name"], "market_type": market} for r in rows]
            _save(lambda cur: (merge_stocks(cur, stocks, d), merge_daily_prices(cur, d, rows)))
        return len(rows)
    if dataset == "pe":
        pe = (fetch_twse_pe if market == "TWSE" else fetch_tpex_pe)(d)
        if pe:
            _save(merge_fundamentals, d, [{"stock_code": c, **r} for c, r in pe.items()])
        return len(pe)
    if dataset == "insti":
        insti = (fetch_twse_insti if market == "TWSE" else fetch_tpex_insti)(d)
        if insti:
            _save(merge_institutional, d, [{"stock_code": c, **r} for c, r in insti.items()])
        return len(insti)
    if dataset == "breadth":
        if market == "TWSE":
            _quotes("TWSE", d, cache)                   # 行情抓取失敗時這裡丟出同一個例外
            row = parse_twse_breadth(cache["MI_INDEX"], d)
        else:
            row = fetch_tpex_breadth(d)
        if row:
            _filled([row], ("up", "up_limit", "down", "down_limit", "flat"), "漲跌家數")
            _save(merge_breadth, row)
        return 1 if row else 0
    if dataset == HOLDINGS_DS:
        if "closed" not in cache:
            conn = db.connect()
            try:
                cache["closed"] = load_closed(conn.cursor())
            finally:
                conn.close()
        got = fetch_holdings(market, d, cache["closed"])
        if isinstance(got, Gap):                        # 投信確定沒有這天的明細：記下來，不算缺、不再請求
            _save(merge_gap, market, d, got)
            cache.setdefault("gaps", {})[key] = got
            return 0
        if not got:
            return 0                                    # 尚未公布，或回應的持股日不是 d
        summary, rows = got
        if not _save(merge_holdings, market, summary, rows):
            print(f"  ⚠️  etfs 沒有 {market}，持股未寫入")
            return 0
        return summary["n_stocks"]
    if dataset == MARGIN:
        rows, total = (fetch_twse_margin if market == "TWSE" else fetch_tpex_margin)(d)
        stocks = [r for r in rows if is_valid_stock_code(r["stock_code"])]
        etfs = [r for r in rows if is_etf_code(r["stock_code"])]
        if not stocks:
            return 0
        _save(lambda cur: (merge_margin(cur, d, stocks, "stock"), etfs and merge_margin(cur, d, etfs, "etf"),
                           merge_margin_market(cur, d, market, total)))
        return len(stocks)
    if dataset == SBL:
        rows = fetch_sbl(d, market)
        stocks = [r for r in rows if is_valid_stock_code(r["stock_code"])]
        etfs = [r for r in rows if is_etf_code(r["stock_code"])]
        if not stocks:
            return 0                                    # 尚未公布（日期不符或沒有資料列）
        bad = sbl_mismatch(stocks + etfs)
        if bad:
            print(f"  ⚠️  {key} 有 {len(bad)} 檔不符「前日 + 賣出 − 還券 + 調整 = 餘額」（照存）：{'、'.join(bad[:5])}")
        _save(lambda cur: (merge_sbl(cur, d, stocks, "stock"), etfs and merge_sbl(cur, d, etfs, "etf")))
        return len(stocks)
    if dataset == DT:
        return collect_daytrade(d, market, cache)       # 第 55 輪 F55-1
    if dataset == QFII:
        stocks = [r for r in fetch_qfii(d, market) if is_valid_stock_code(r["stock_code"])]
        if stocks:
            _filled(stocks, ("issued", "fh_shares"), "外資持股")
            _save(merge_qfii, d, stocks)
        return len(stocks)                              # 0 = 尚未公布
    amount = (fetch_tpex_insti_amount if market == "TPEx" else fetch_twse_insti_amount)(d)    # "amount" = 上市、"amount.TPEx" = 上櫃
    if amount:
        _filled(amount, ("buy_amount", "sell_amount", "net_amount"), "法人金額")
        _save(merge_insti_amount, amount)
    return len(amount)


def collect_for_date(d: date, keys=DAY_KEYS) -> tuple:
    """
    收集單日，各資料集獨立抓取、寫入：一個失敗或未公布不影響其他。
    回傳 (written, errors)：written = {鍵: 筆數}（0 = 官方尚無資料）；errors = {鍵: 例外}。
    資料庫錯誤（pyodbc.Error）不攔截，由呼叫端處理。
    """
    print(f"\n📅 {d}  [{' + '.join(keys)}]")
    written, errors, cache = {}, {}, {}
    for key in keys:
        dataset, _, market = key.partition(".")
        # "amount"（上市法人金額）partition 後市場是空字串：視為 TWSE（第 10 輪 P24；鍵名不改）
        if dataset in ("pe", "insti", MARGIN, SBL, QFII, DT, "breadth", AMOUNT) and written.get(f"prices.{market or 'TWSE'}") == 0:
            continue                # 同市場行情還沒有：本益比、法人、融資融券、借券、外資持股、漲跌家數、法人金額不可能先有，不發請求
        if dataset == "pe" and f"prices.{market}" in errors:
            continue                # 本益比只寫入有行情列的股票
        try:
            written[key] = _collect_key(key, d, cache)
        except (FetchError, *PARSE_ERRORS) as e:
            errors[key] = e
            print(f"  ⚠️  {key} 失敗：{e}")
    gaps = cache.get("gaps", {})
    done = "、".join(f"{k} {v} 筆" for k, v in written.items() if v)
    none = "、".join(k for k, v in written.items() if not v and k not in gaps)
    if done:
        print(f"  ✅ 寫入：{done}")
    if none:
        print(f"  ℹ️  官方尚無資料：{none}")
    if gaps:
        print("  ℹ️  來源無持股明細（不算缺）：" + "、".join(f"{k}（{GAP_REASON[g.reason]}）" for k, g in gaps.items()))
    return written, errors


__all__ = ["collect_for_date", "FetchError", "PRICES", "PE", "INSTI", "ETF", "MARGIN", "HOLDINGS_DS", "SBL", "QFII", "DT", "ALL_DATASETS"]
