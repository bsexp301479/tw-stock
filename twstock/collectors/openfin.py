"""
第 148 輪：每晚收集的季報、資產負債表改用證交所／櫃買 OpenAPI（t187ap06 損益、t187ap07 資產負債；每個市場 6 個業別各 1 份）。
和 mopsov 彙總表同一份資料（年初至今累計，千元；每股為元），但只有最新一期，所以手動回補（history）仍用 financials、balance 原本的函式。
每列有自己的年度、季別，只取要收的那一季；資料集還停在別季 → 視為還沒有公司公布。沒有公司的業別回 1 列空白，略過。
寫入、訊息、失敗處理都沿用 collect_financials、collect_balance：任一業別失敗，該市場整份不寫入。
"""
from ..fetch import SchemaError, clean_number, request
from . import balance, financials
from .financials import GROSS, NET_ALONE

URL = {"TWSE": "https://openapi.twse.com.tw/v1/opendata/t187ap{}_L_{}", "TPEx": "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap{}_O_{}"}
TBLS = ("ci", "fh", "basi", "bd", "ins", "mim")
CODE, YEAR, SEASON = ("公司代號", "SecuritiesCompanyCode"), ("年度", "Year"), ("季別", "Season")        # 各份中英混用
EPS = ("基本每股盈餘（元）", "基本每股盈餘")
NET = ("淨利（淨損）歸屬於母公司業主", "淨利（損）歸屬於母公司業主")
# 金控另外判斷（_fh_revenue）；銀行沒有合計欄 → NULL。保險的「營業收入」不是收入：115Q3 的 5 家都是
# 營業收入 + 營業成本 + 營業費用 = 營業利益（IFRS 17 的保險服務結果等），只有同期月營收的 11%～19% → 維持 NULL
REVENUE = {"ci": "營業收入", "bd": "收益", "mim": "收入"}
OP_INCOME = {"ci": "營業利益（損失）", "bd": "營業利益", "ins": "營業利益（損失）"}


def _int(v):
    """官方寫成 "5410830.00"（clean_number(v, int) 會得到 None）；空字串 → None。"""
    return clean_number(v, lambda s: int(float(s)))


def _pick(r: dict, names, what: str):
    k = next((n for n in names if n in r), None)
    if k is None:
        raise SchemaError(f"OpenAPI {what}：找不到欄位「{names[0]}」")
    return r[k]


def _fh_revenue(r: dict, what: str):
    """
    金控的淨收益 = 利息淨收益 + 利息以外淨收益。115Q3 上市檔的欄名錯開一格：「利息以外淨收益」放的是淨收益，「淨收益」放的是呆帳費用
    （13 家都和 mopsov 對過）。兩種放法都用加總確認（差 2 千元以內算進位），都不符 → SchemaError。
    """
    base = _int(_pick(r, ("利息淨收益",), what))
    for total, part in (("淨收益", "利息以外淨收益"), ("利息以外淨收益", "其他收益及費損淨額")):
        t, p = _int(r.get(total)), _int(r.get(part))
        if None not in (base, t, p) and abs(base + p - t) <= 2:
            return t
    raise SchemaError(f"OpenAPI {what}：{_pick(r, CODE, what)} 的利息淨收益加利息以外淨收益不等於淨收益")


def income_row(tbl: str, r: dict, what: str) -> dict:
    need = lambda name: _int(_pick(r, (name,), what)) if name else None
    net, alone = _int(_pick(r, NET, what)), _int(_pick(r, NET_ALONE, what))
    return {"industry_tbl": tbl, "revenue": _fh_revenue(r, what) if tbl == "fh" else need(REVENUE.get(tbl)),
            "gross_profit": need(GROSS if tbl == "ci" else None), "op_income": need(OP_INCOME.get(tbl)),
            "net_income": alone if net is None else net, "eps": clean_number(_pick(r, EPS, what))}


def balance_row(tbl: str, r: dict, what: str) -> dict:
    return {k: (clean_number if k == "bvps" else _int)(_pick(r, names, what)) for k, names in balance.COLS}


def _fetch(no: str, to_row, market: str, year: int, quarter: int) -> dict:
    out, other = {}, {}
    for tbl in TBLS:
        what = f"t187ap{no}（{market} {tbl}）"
        data = request("GET", URL[market].format(no, tbl))
        if not isinstance(data, list):
            raise SchemaError(f"OpenAPI {what}：回應不是陣列")
        for r in data:
            code = str(_pick(r, CODE, what)).strip()
            if not code:
                continue
            yq = int(_pick(r, YEAR, what)) + 1911, int(_pick(r, SEASON, what))
            if yq == (year, quarter):
                out[code] = to_row(tbl, r, what)
            else:
                other[yq] = other.get(yq, 0) + 1
    if other:
        print(f"    ℹ️  {market} t187ap{no}：略過其他季 " + "、".join(f"{y}Q{q} {n:,} 家" for (y, q), n in sorted(other.items())))
    return out


def fetch_financials(market: str, year: int, quarter: int) -> dict:
    return _fetch("06", income_row, market, year, quarter)


def fetch_balance(market: str, year: int, quarter: int) -> dict:
    out = _fetch("07", balance_row, market, year, quarter)
    bad = [c for c, x in out.items() if None not in (v := (x["total_assets"], x["total_liab"], x["total_equity"])) and abs(v[0] - v[1] - v[2]) > 2]
    if len(bad) * 10 > len(out):        # 第 243 輪 R1330：差 2 千元以內是進位；一成以上對不上多半是欄位放錯
        raise SchemaError(f"OpenAPI {market} 資產負債表 {len(bad)} 家的負債加權益不等於資產（例如 {bad[0]}），欄位可能改過")
    return out


def collect_financials(year: int, quarter: int, first_seen=None, markets=("TWSE", "TPEx")) -> int:
    return financials.collect_financials(year, quarter, first_seen, markets, fetch_financials, fetch_balance)


def collect_balance(year: int, quarter: int, first_seen=None, markets=("TWSE", "TPEx")) -> int:
    return balance.collect_balance(year, quarter, first_seen, markets, fetch_balance)
