"""第 59 輪 F59-2：公司基本資料（company_profile）。

沿用 update_industry 已拿到的上市 t187ap03_L、上櫃 mopsfin_t187ap03_O 回應（0 個新增請求）；只存最新一份，
業務欄有變動才更新 updated_at（out_date 每次都更新），回應沒有的代號（已下市）不動。失敗只印 ⚠️，不影響產業別、股數。
"""
import html
import re
from datetime import date
from decimal import Decimal

from .. import db
from ..health import err_line
from ..fetch import clean_number

# 欄位：(欄名, OPENJSON 型別, 上市欄名, 上櫃欄名, 種類 t 文字／d 西元 8 碼／n 整數)；順序 = 業務欄 3～18（par 由 par_text 算）
FIELDS = (
    ("full_name", "NVARCHAR(60)", "公司名稱", "CompanyName", "t"),
    ("founded", "DATE", "成立日期", "DateOfIncorporation", "d"),
    ("listed", "DATE", "上市日期", "DateOfListing", "d"),
    ("capital", "BIGINT", "實收資本額", "Paidin.Capital.NTDollars", "n"),
    ("par_text", "NVARCHAR(30)", "普通股每股面額", "ParValueOfCommonStock", "t"),
    ("preferred", "BIGINT", "特別股", "PreferredStock.shares", "n"),
    ("private_sh", "BIGINT", "私募股數", "PrivateStock.shares", "n"),
    ("chairman", "NVARCHAR(40)", "董事長", "Chairman", "t"),
    ("president", "NVARCHAR(40)", "總經理", "GeneralManager", "t"),
    ("spokesman", "NVARCHAR(30)", "發言人", "Spokesman", "t"),
    ("spokes_title", "NVARCHAR(30)", "發言人職稱", "TitleOfSpokesman", "t"),
    ("tax_id", "NVARCHAR(10)", "營利事業統一編號", "UnifiedBusinessNo.", "t"),
    ("address", "NVARCHAR(150)", "住址", "Address", "t"),
    ("website", "NVARCHAR(100)", "網址", "WebAddress", "t"),
    ("foreign_reg", "NVARCHAR(80)", "外國企業註冊地國", "Registration", "t"),
)
KEYS = {"TWSE": ("公司代號", "出表日期"), "TPEx": ("SecuritiesCompanyCode", "Date")}
COLS = [("code", "NVARCHAR(10)"), ("market", "NVARCHAR(4)")] + [(f[0], f[1]) for f in FIELDS[:5]] + \
       [("par", "DECIMAL(10,4)")] + [(f[0], f[1]) for f in FIELDS[5:]] + [("out_date", "DATE")]
BIZ = [c for c, _ in COLS if c not in ("code", "out_date")]          # 業務欄 2～18：任一不同才算「內容更新」
WIDTH = {c: int(t[9:-1]) for c, t in COLS if t.startswith("NVARCHAR")}
PAR = re.compile(r"新台幣 ?(\d+(?:\.\d+)?) ?元")
RESULT = {}            # 第 69 輪 F69-2：最近一次寫入結果（catch-up 存進 detail.undated.profile）：{"n", "m"} 或 {"err"}


def text(v):
    """html.unescape → 去頭尾空白（含全形）；空字串、－、- → None。"""
    s = html.unescape(str(v)).strip() if v is not None else ""
    return None if s in ("", "－", "-") else s


def ymd(v):
    """西元 8 碼 → date；不是 8 碼或日期不合法 → None。"""
    s = text(v) or ""
    try:
        return date(int(s[:4]), int(s[4:6]), int(s[6:])) if len(s) == 8 and s.isdigit() else None
    except ValueError:
        return None


def roc(v):
    """民國 7 碼（1151201）→ date；解析失敗 → None。"""
    s = text(v) or ""
    try:
        return date(int(s[:3]) + 1911, int(s[3:5]), int(s[5:])) if len(s) == 7 and s.isdigit() else None
    except ValueError:
        return None


def par_value(t):
    """面額原文 → 新台幣元（Decimal）；外幣、無面額、只有數字、不適用 → None（R158）。"""
    m = PAR.fullmatch(t or "")
    return Decimal(m.group(1)) if m else None


def parse_profiles(rows: list, market: str, today) -> tuple:
    """一個市場的回應 → ([列 dict], 略過家數)。沒有代號、沒有全名或文字超過欄寬的列略過；出表日期無法解析用 today。"""
    ck, dk = KEYS[market]
    out, skipped = [], 0
    for r in rows:
        code = text(r.get(ck))
        if not code:
            continue
        x = {"code": code, "market": market}
        for name, _, lk, ok, kind in FIELDS:
            v = r.get(lk if market == "TWSE" else ok)
            x[name] = ymd(v) if kind == "d" else clean_number(text(v), int) if kind == "n" else text(v)
            if kind == "t" and x[name] == "不適用" and name != "par_text":     # 「不適用」只在 par_text 保留原文
                x[name] = None
        x["par_text"] = x["par_text"] and " ".join(x["par_text"].split())      # 連續空白（含全形）壓成一個半形空白
        x["par"] = par_value(x["par_text"])
        x["out_date"] = roc(r.get(dk)) or today
        if not x["full_name"] or any(len(x[c] or "") > w for c, w in WIDTH.items()):
            skipped += 1
            continue
        out.append(x)
    bad = [c for c in ("founded", "listed", "capital") if out and all(x[c] is None for x in out)]
    if bad:
        raise ValueError(f"{market} 的 {'、'.join(bad)} 整欄讀不出來，官方欄位可能改過，沿用原本的資料")
    return out, skipped


def pick(twse: list, tpex: list) -> list:
    """同代號在兩個市場都出現（轉換市場當天）→ 取 listed 較晚的一筆；相同或都沒有 → 上市那筆。"""
    by = {}
    for x in twse + tpex:
        y = by.get(x["code"])
        if y is None or (x["listed"] or date.min) > (y["listed"] or date.min):
            by[x["code"]] = x
    return list(by.values())


MERGE_SQL = f"""
    MERGE company_profile AS t
    USING (SELECT * FROM OPENJSON(?) WITH ({", ".join(f"{c} {ty}" for c, ty in COLS)})) AS s
    ON t.code = s.code
    WHEN MATCHED AND EXISTS (SELECT {", ".join(f"s.{c}" for c in BIZ)} EXCEPT SELECT {", ".join(f"t.{c}" for c in BIZ)})
        THEN UPDATE SET {", ".join(f"{c} = s.{c}" for c in BIZ)}, out_date = s.out_date, updated_at = GETDATE()
    WHEN NOT MATCHED THEN
        INSERT ({", ".join(c for c, _ in COLS)}, first_seen) VALUES ({", ".join(f"s.{c}" for c, _ in COLS)}, ?)
    OUTPUT $action;
"""
OUT_SQL = """
    UPDATE t SET out_date = j.out_date
    FROM company_profile t JOIN OPENJSON(?) WITH (code NVARCHAR(10), out_date DATE) AS j ON j.code = t.code
    WHERE t.out_date <> j.out_date
"""


def save_profiles(twse: list, tpex: list, today):
    """解析兩個回應並寫入；回傳 (新增, 內容更新) 或 None（表不存在、失敗）。任何例外只印 ⚠️，不往外丟（R161）。"""
    try:
        (a, sa), (b, sb) = parse_profiles(twse, "TWSE", today), parse_profiles(tpex, "TPEx", today)
        rows = pick(a, b)
        n = m = 0
        if rows:
            conn = db.connect()
            try:
                cur = conn.cursor()
                if cur.execute("SELECT OBJECT_ID('company_profile')").fetchone()[0] is None:
                    print("  ⚠️  公司基本資料：尚未建立 company_profile（請執行 setup-db），本次不寫入")
                    return None
                j = db.to_json([{k: v.isoformat() if isinstance(v, date) else v for k, v in x.items()} for x in rows])
                acts = [r[0] for r in cur.execute(MERGE_SQL, j, today).fetchall()]
                cur.execute(OUT_SQL, j)
                conn.commit()
            finally:
                conn.close()
            n, m = acts.count("INSERT"), acts.count("UPDATE")
            RESULT.update(n=n, m=m)
        mk = {k: [x for x in rows if x["market"] == k] for k in ("TWSE", "TPEx")}
        od = lambda k: max(x["out_date"] for x in mk[k]).strftime("%m/%d") if mk[k] else "--"
        print(f"  🏢  公司基本資料：上市 {len(mk['TWSE']):,} 家（出表 {od('TWSE')}）、上櫃 {len(mk['TPEx']):,} 家（出表 {od('TPEx')}）；"
              f"新增 {n:,}、內容更新 {m:,} 家" + (f"；略過 {sa + sb:,} 家（沒有全名或欄位過長）" if sa + sb else ""))
        return n, m
    except Exception as e:      # 解析、資料庫錯誤都攔：產業別、股數照常更新
        print(f"  ⚠️  公司基本資料寫入失敗（產業別、股數照常更新）：{e}")
        RESULT["err"] = err_line(e)
        return None
