"""第 59 輪（不連網、不連資料庫）：公司基本資料（F59-1 資料表、F59-2 收集、F59-3 匯出 co、F59-4 新上市判斷、F59-5「本站資料」列、F59-6 公司資料卡）。
解析用內嵌的官方回應片段（2026-12-01／12-02 實際回應節錄）；寫入用假連線檢查 SQL 順序與輸出；匯出測純函式；卡片有 node 時逐字執行。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter59.py
"""
import contextlib
import hashlib
import io
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import db, export  # noqa: E402
from twstock.collectors import industry, profile  # noqa: E402
import test_iter11 as T11  # noqa: E402
import test_iter34 as T34  # noqa: E402
import test_iter50 as T50  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter57 as T57  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
PRO, IND, EXP, DBS, STK, APP, HTML, README, DBL = (SRC(p) for p in (
    "twstock/collectors/profile.py", "twstock/collectors/industry.py", "twstock/export.py", "twstock/db.py", "site/stock.js", "site/app.js",
    "site/index.html", "README.md", "docs/dblayout.md"))
ADVICE = T57.WORDS | T52.ADVICE
_grab_py, _fn, _fns, _mut = T52._grab_py, T52._fn, T52._fns, T52._mut
sha = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
D = date
TODAY = D(2026, 12, 3)
L = [{"出表日期": "1151201", "公司代號": "2330", "公司名稱": "台灣積體電路製造股份有限公司", "外國企業註冊地國": "－ ", "產業別": "24", "住址": "新竹科學園區力行六路8號",
      "營利事業統一編號": "22099131", "董事長": "魏哲家", "總經理": "總裁: 魏哲家", "發言人": "黃仁昭", "發言人職稱": "資深副總經理暨財務長", "成立日期": "19870221",
      "上市日期": "19940905", "普通股每股面額": "新台幣                 10.0000元", "實收資本額": "259323649700", "私募股數": "0", "特別股": "0",
      "網址": "https://www.tsmc.com", "已發行普通股數或TDR原股發行股數": "25932364970"},
     {"出表日期": "1151130", "公司代號": "1473", "公司名稱": "台南企業股份有限公司", "外國企業註冊地國": "－ ", "產業別": "04", "董事長": "楊青&#23791;",
      "總經理": "蘇炯忠", "發言人": "吳建德", "發言人職稱": "財務長", "成立日期": "19610826", "上市日期": "20000911", "普通股每股面額": "新台幣                 10.0000元",
      "實收資本額": "1461535340", "私募股數": "0", "特別股": "200000000", "網址": "https://www.tai-nan.com/"},
     {"出表日期": "1151201", "公司代號": "9103", "公司名稱": "美德向邦醫療國際股份有限公司", "外國企業註冊地國": "BM 百慕達群島                    ", "產業別": "91",
      "董事長": "楊克誠", "總經理": "楊威遠", "成立日期": "19971126", "上市日期": "20021213", "普通股每股面額": "美金0.05元", "實收資本額": "827042000", "網址": "www.medtecs.com"},
     {"出表日期": "1151201", "公司代號": "6969", "公司名稱": "成信實業股份有限公司", "產業別": "35", "成立日期": "2023011", "上市日期": "20240909", "普通股每股面額": "無面額"},
     {"出表日期": "1151201", "公司代號": "911608", "公司名稱": "明輝環球企業有限公司", "產業別": "91", "總經理": "-", "成立日期": "20231340", "上市日期": "",
      "普通股每股面額": "不適用", "發言人職稱": "不適用", "實收資本額": "", "網址": "http://www.bhglobal.com.sg/"},
     {"出表日期": "1151201", "公司代號": "5236", "公司名稱": "凌陽創新科技股份有限公司", "產業別": "24", "上市日期": "20260716", "普通股每股面額": "新台幣 5.0000元"},
     {"出表日期": "1151201", "公司代號": "  ", "公司名稱": "沒有代號", "產業別": "24"}]
O = [{"Date": "1151202", "SecuritiesCompanyCode": "8291", "CompanyName": "尚茂電子材料股份有限公司", "Registration": "－ ", "SecuritiesIndustryCode": "28",
      "Address": "No.208, Sec. 2, Binhai Rd., Dayuan Dist.,Taoyuan City 337, Taiwan (R.O.C.)", "UnifiedBusinessNo.": "16431363", "Chairman": "佐佐木Beji",
      "GeneralManager": "何新斌&#160;", "Spokesman": "胡志強", "TitleOfSpokesman": "生物管經理", "DateOfIncorporation": "19971203", "DateOfListing": "20111129",
      "ParValueOfCommonStock": "新台幣                 10.0000元", "Paidin.Capital.NTDollars": "85,644,400", "PrivateStock.shares": "3535453",
      "PreferredStock.shares": "0", "WebAddress": "www.shinemore.com.tw　", "IssueShares": "8564440"},
     {"Date": "1151202", "SecuritiesCompanyCode": "5236", "CompanyName": "凌陽創新科技股份有限公司", "SecuritiesIndustryCode": "24", "DateOfListing": "20140101",
      "ParValueOfCommonStock": "0.1"},
     {"Date": "1151202", "SecuritiesCompanyCode": "9999", "CompanyName": "超" * 61, "SecuritiesIndustryCode": "24"}]
LINE = "  🏢  公司基本資料：上市 6 家（出表 12/01）、上櫃 1 家（出表 12/02）；新增 5、內容更新 1 家；略過 1 家（沒有全名或欄位過長）\n"
MISSING = "  ⚠️  公司基本資料：尚未建立 company_profile（請執行 setup-db），本次不寫入\n"
FAILED = "  ⚠️  公司基本資料寫入失敗（產業別、股數照常更新）："


def _mod(src):
    """在 twstock.collectors 套件下執行（可能改壞的）profile.py 原始碼。"""
    ns = {"__name__": "twstock.collectors._p59", "__package__": "twstock.collectors"}
    exec(compile(src, "profile.py", "exec"), ns)
    return ns


# ─── F59-1 資料表（驗收 1～5）──────────────────────────────────────
def check_ddl(src=DBS):
    blk = re.search(r"\n    IF OBJECT_ID\('company_profile'\) IS NULL.*?\n    \)\n", src, re.S).group(0)
    want = ["id            INT IDENTITY(1,1) PRIMARY KEY,", "code          NVARCHAR(10)   NOT NULL,",
            "market        NVARCHAR(4)    NOT NULL CHECK (market IN ('TWSE','TPEx')),", "full_name     NVARCHAR(60)   NOT NULL,",
            "founded       DATE           NULL,", "listed        DATE           NULL,", "capital       BIGINT         NULL,",
            "par_text      NVARCHAR(30)   NULL,", "par           DECIMAL(10,4)  NULL,", "preferred     BIGINT         NULL,",
            "private_sh    BIGINT         NULL,", "chairman      NVARCHAR(40)   NULL,", "president     NVARCHAR(40)   NULL,",
            "spokesman     NVARCHAR(30)   NULL,", "spokes_title  NVARCHAR(30)   NULL,", "tax_id        NVARCHAR(10)   NULL,",
            "address       NVARCHAR(150)  NULL,", "website       NVARCHAR(100)  NULL,", "foreign_reg   NVARCHAR(80)   NULL,",
            "out_date      DATE           NOT NULL,", "first_seen    DATE           NOT NULL,", "updated_at    DATETIME       NOT NULL DEFAULT GETDATE(),",
            "CONSTRAINT UQ_company_profile UNIQUE (code)"]
    cols = [l.strip() for l in blk.splitlines()[3:-1]]
    assert [re.sub(r"\s+--.*$", "", c) for c in cols] == want, cols
    assert "REFERENCES" not in blk and "description" not in src
    assert '"day_trades、etf_day_trades、day_trade_market（第 55 輪）、"\n          "company_profile（第 59 輪）、"\n          "sbl_trades、' in src
    assert src.index("CREATE TABLE share_distribution (") < src.index("CREATE TABLE company_profile (") < src.index("ALTER TABLE stocks ADD shares")
    return True


def test_ddl():
    assert check_ddl()
    blk = next(x for x in db.DDL if "CREATE TABLE company_profile (" in x)
    assert blk.strip().startswith("IF OBJECT_ID('company_profile') IS NULL") and db.DDL.count(blk) == 1
    stocks = next(x for x in db.DDL if "CREATE TABLE stocks " in x or "CREATE TABLE stocks(" in x or "CREATE TABLE stocks\n" in x)
    from twstock.collectors import daily
    import inspect
    assert sha(stocks) == "43b97b7d422a" and sha(inspect.getsource(daily.merge_stocks)) == "d28bae2c4262"   # stocks、merge_stocks 不動（D317）


# ─── F59-2 解析與清理（驗收 6～13）──────────────────────────────────
def check_parse(src=PRO):
    P = _mod(src)
    assert P["text"]("楊青&#23791;") == "楊青峯" and P["text"]("何新斌&#160;") == "何新斌" and P["text"]("www.x.com　") == "www.x.com"
    assert [P["text"](x) for x in ("", "－ ", "-", None, "不適用")] == [None, None, None, None, "不適用"]
    assert [P["ymd"](x) for x in ("20230101", "2023011", "", "20231340", None)] == [D(2023, 1, 1), None, None, None, None]
    assert P["roc"]("1151201") == D(2026, 12, 1) and P["roc"]("11512xx") is None
    assert P["par_value"]("新台幣 10.0000元") == 10 and P["par_value"]("新台幣 5.0000元") == 5 and P["par_value"]("新台幣 0.4000元") == Decimal("0.4")
    assert all(P["par_value"](x) is None for x in ("美金0.05元", "無面額", "0.1", "不適用", "HKD 0.1", None))
    a, sa = P["parse_profiles"](L, "TWSE", TODAY)
    b, sb = P["parse_profiles"](O, "TPEx", TODAY)
    by = {x["code"]: x for x in a}
    assert (len(a), sa, len(b), sb) == (6, 0, 2, 1)
    x = by["2330"]
    assert (x["full_name"], x["founded"], x["listed"], x["capital"], x["par_text"], x["par"], x["preferred"], x["private_sh"], x["president"],
            x["spokes_title"], x["foreign_reg"], x["out_date"], x["market"]) == \
        ("台灣積體電路製造股份有限公司", D(1987, 2, 21), D(1994, 9, 5), 259323649700, "新台幣 10.0000元", 10, 0, 0, "總裁: 魏哲家", "資深副總經理暨財務長",
         None, D(2026, 12, 1), "TWSE")
    assert by["1473"]["chairman"] == "楊青峯" and by["1473"]["preferred"] == 200000000 and by["9103"]["foreign_reg"] == "BM 百慕達群島"
    assert (by["9103"]["par"], by["9103"]["par_text"], by["6969"]["par"], by["6969"]["par_text"], by["6969"]["founded"]) == (None, "美金0.05元", None, "無面額", None)
    y = by["911608"]
    assert (y["par_text"], y["par"], y["spokes_title"], y["president"], y["founded"], y["listed"], y["capital"], y["out_date"]) == \
        ("不適用", None, None, None, None, None, None, D(2026, 12, 1))
    assert P["parse_profiles"]([{"出表日期": "11512xx", "公司代號": "1", "公司名稱": "甲", "成立日期": "19870221", "上市日期": "19940905", "實收資本額": "1"}], "TWSE", TODAY)[0][0]["out_date"] == TODAY   # 出表日期無法解析 → 今天
    z = {x["code"]: x for x in b}["8291"]
    assert (z["capital"], z["private_sh"], z["president"], z["website"], z["address"][:6], z["tax_id"]) == (85644400, 3535453, "何新斌", "www.shinemore.com.tw", "No.208", "16431363")
    assert {x["code"]: x for x in b}["5236"]["par_text"] == "0.1" and {x["code"]: x for x in b}["5236"]["par"] is None
    rows = {x["code"]: x for x in P["pick"](a, b)}
    assert len(rows) == 7 and rows["5236"]["market"] == "TWSE" and rows["5236"]["listed"] == D(2026, 7, 16)   # 同代號取 listed 較晚
    assert P["pick"]([{"code": "1", "listed": None, "market": "TWSE"}], [{"code": "1", "listed": None, "market": "TPEx"}])[0]["market"] == "TWSE"
    assert P["parse_profiles"](T11_L, "TWSE", TODAY) == ([], 1) and P["BIZ"][0] == "market" and P["BIZ"][-1] == "foreign_reg" and len(P["BIZ"]) == 17
    return True


T11_L = [{"公司代號": "2330", "產業別": "24", "已發行普通股數或TDR原股發行股數": "25932370067"}]     # test_iter11 的 3 個鍵：沒有全名 → 略過，不丟例外


def test_parse():
    assert check_parse()


# ─── F59-2 寫入與失敗隔離（驗收 14～22）───────────────────────────────
class Cur:
    def __init__(self, w):
        self.w, self.rowcount, self.r = w, 3, []

    def execute(self, sql, *p):
        self.w["sql"].append((sql, p))
        if "OBJECT_ID('company_profile')" in sql:
            self.r = [(self.w["exists"],)]
        elif "MERGE company_profile" in sql:
            if self.w.get("boom"):
                raise RuntimeError("資料庫連線中斷")
            self.r = [("INSERT",)] * 5 + [("UPDATE",)]
        elif "UPDATE st SET" in sql:
            json.loads(p[0])
        return self

    def fetchone(self):
        return self.r[0] if self.r else None

    def fetchall(self):
        return self.r


def _run(ind=IND, pro=PRO, twse=L, tpex=O, **w):
    w = {"sql": [], "exists": 1, "conn": 0, "commit": [], **w}

    class Conn:
        def __init__(self):
            w["conn"] += 1

        def cursor(self):
            return Cur(w)
        commit = lambda self: w["commit"].append(len(w["sql"]))      # QA59-01：記錄 commit 時已執行幾條 SQL
        close = rollback = lambda self: None
    ns = {"__name__": "twstock.collectors._i59", "__package__": "twstock.collectors"}
    exec(compile(ind, "industry.py", "exec"), ns)
    ns["save_profiles"] = _mod(pro)["save_profiles"]
    req = mock.Mock(side_effect=[twse, tpex])
    ns["request"], buf = req, io.StringIO()
    with mock.patch.object(db, "connect", lambda **k: Conn()), contextlib.redirect_stdout(buf):
        rc = ns["update_industry"]()
    return rc, buf.getvalue(), w, req.call_count


def check_save(ind=IND, pro=PRO):
    rc, out, w, n = _run(ind, pro)
    sqls = [s for s, _ in w["sql"]]
    assert n == 2 and rc == 3 and out.index(LINE) < out.index("  🏷️  產業別、股數：更新 3 檔") and LINE in out
    assert [("OBJECT_ID" in s, "MERGE company_profile" in s, "SET out_date" in s, "ISNULL(j.shares, st.shares)" in s) for s in sqls] == \
        [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)]
    m = w["sql"][1][1]
    rows = json.loads(m[0])
    assert isinstance(m[1], date) and len(m) == 2 and len(rows) == 7 and {"founded", "par", "out_date"} <= set(rows[0])
    assert w["sql"][2][1] == (m[0],) and all(isinstance(r["out_date"], str) for r in rows)
    assert w["commit"][0] == 3                                                   # QA59-01：MERGE、out_date UPDATE 之後有 commit（在 stocks UPDATE 之前）
    rc, out, w, n = _run(ind, pro, exists=None)                                   # 表不存在
    assert out.startswith(MISSING) and "🏢" not in out and rc == 3 and "ISNULL(j.shares" in w["sql"][-1][0] and len(w["sql"]) == 2
    rc, out, w, n = _run(ind, pro, boom=True)                                     # 資料庫例外：只 ⚠️，stocks 照常而且是最後一次
    assert out.startswith(FAILED + "資料庫連線中斷\n") and rc == 3 and "ISNULL(j.shares" in w["sql"][-1][0] and n == 2
    rc, out, w, n = _run(ind, pro, twse=[], tpex=[])                              # 第 3 輪假世界：兩個回應都是 []
    assert out.startswith("  🏢  公司基本資料：上市 0 家（出表 --）、上櫃 0 家（出表 --）；新增 0、內容更新 0 家\n") and w["conn"] == 1
    P, buf = _mod(pro), io.StringIO()                                             # 解析例外也攔
    P["parse_profiles"] = mock.Mock(side_effect=ValueError("欄位格式不符"))
    with contextlib.redirect_stdout(buf):
        assert P["save_profiles"](L, O, TODAY) is None
    assert buf.getvalue() == FAILED + "欄位格式不符\n"
    return True


def check_sql(src=PRO):
    P = _mod(src)
    s, biz = " ".join(P["MERGE_SQL"].split()), ", ".join(P["BIZ"])
    assert f"WHEN MATCHED AND EXISTS (SELECT {', '.join('s.' + c for c in P['BIZ'])} EXCEPT SELECT {', '.join('t.' + c for c in P['BIZ'])}) THEN UPDATE SET" in s
    assert "out_date = s.out_date, updated_at = GETDATE() WHEN NOT MATCHED THEN INSERT (code, market, " in s and ", out_date, first_seen) VALUES (" in s
    assert s.endswith(", s.out_date, ?) OUTPUT $action;")                         # QA59-01：first_seen 是 Python 傳入的今天（最後一個 ?）
    assert s.endswith("OUTPUT $action;") and "DELETE" not in s and "BY SOURCE" not in s and "out_date" not in biz and "code" not in biz
    assert "first_seen" not in s[:s.index("WHEN NOT MATCHED")]
    o = " ".join(P["OUT_SQL"].split())
    assert o == "UPDATE t SET out_date = j.out_date FROM company_profile t JOIN OPENJSON(?) WITH (code NVARCHAR(10), out_date DATE) AS j ON j.code = t.code WHERE t.out_date <> j.out_date"
    assert "except Exception as e:" in src and "request" not in src
    return True


def test_save():
    assert check_save() and check_sql()
    T11.test_f111_shares()                                                        # 驗收 19：test_iter11 一字不改
    assert IND.count("request(") == 2 and "save_profiles(twse, tpex, tw_now().date())" in IND


# ─── F59-4 新上市判斷（驗收 23～32）─────────────────────────────────
HOL = {D(2026, 1, 1), D(2026, 2, 16), D(2026, 2, 17), D(2026, 2, 18), D(2026, 2, 19), D(2026, 2, 20), D(2026, 2, 27), D(2026, 10, 23), D(2026, 10, 26)}
CAL = [D(2025, 10, 30) + timedelta(days=i) for i in range(420)]
CAL = [d for d in CAL if d.weekday() < 5 and d not in HOL and d <= D(2026, 12, 8)]
upto = lambda d: CAL[:CAL.index(d) + 1]
nxt = lambda d, k: CAL[CAL.index(d) + k]


def check_new(src=EXP):
    f = _fn(export, src, "is_new_listing")
    assert f(None, D(2026, 12, 1), upto(D(2026, 12, 1)), True) is True and f(None, D(2025, 10, 30), upto(D(2026, 12, 1)), False) is False
    for k in range(5):                                                            # 8291、2832：停止交易後恢復（現行條件為 True）
        assert f(D(2011, 11, 29), D(2026, 2, 25), upto(nxt(D(2026, 2, 25), k)), True) is False
        assert f(D(1997, 9, 30), D(2025, 11, 3), upto(nxt(D(2025, 11, 3), k)), True) is False
    for l in (D(2026, 7, 16), D(2026, 10, 16), D(2026, 1, 22)):                  # 5236、8908、6423：轉換市場
        assert not any(f(l, D(2025, 10, 30), upto(nxt(l, k)), False) for k in range(6))
    d0 = D(2026, 10, 27)                                                          # 6898、6938：上櫃日 10/23 不是交易日
    assert [f(D(2026, 10, 23), d0, upto(nxt(d0, k)), False) for k in range(6)] == [True] * 5 + [False]
    d0 = D(2026, 12, 1)                                                           # 7889：一般新上市（含今天上市）
    assert [f(d0, d0, upto(nxt(d0, k)), False) for k in range(6)] == [True] * 5 + [False]
    assert f(D(2026, 12, 9), D(2026, 12, 1), upto(D(2026, 12, 8)), True) is False     # listed 晚於資料日
    assert "limit_flag(" not in _grab_py(src, "is_new_listing") + _grab_py(src, "pf_listed")
    return True


def check_snapshot(src=EXP):
    assert T50.LM_LINE in src and src.count("limit_flag(") == 2 and "d_[0] > db_first and len(d_) <= 5" in T50.LM_LINE
    assert "is_new_listing(listed.get(code), d_[0], p_days, d_[0] > db_first and len(d_) <= 5)" in T50.LM_LINE
    assert "    prof = _load_profile(cur)" in src and "    co_all, listed, co_out = profile_export(prof)\n" in src
    assert src.index("    co_all, listed, co_out = profile_export(prof)") < src.index("    conn.close()\n    mlast")
    return True


def test_new_listing():
    assert check_new() and check_snapshot()
    ex = export.profile_export(None)
    assert ex == ({}, {}, {})                                                     # 表不存在 → 全部退回現行條件（驗收 31）
    old = lambda d_, first: d_[0] > first and len(d_) <= 5
    for d_ in ([D(2026, 12, 1)], CAL[:3], CAL[-3:]):
        assert export.is_new_listing(ex[1].get("7889"), d_[0], CAL, old(d_, CAL[0])) == old(d_, CAL[0])


# ─── F59-3 匯出 co、F59-5 pf 改鍵（驗收 33～43）──────────────────────────
PROW = [("2330", "TWSE", "台灣積體電路製造股份有限公司", D(1987, 2, 21), D(1994, 9, 5), 259323649700, "新台幣 10.0000元", Decimal("10.0000"), 0,
         "魏哲家", "總裁: 魏哲家", "黃仁昭", "資深副總經理暨財務長", "https://www.tsmc.com", None, D(2026, 12, 1)),
        ("9103", "TWSE", "美德向邦醫療國際股份有限公司", None, D(2002, 12, 13), None, "美金0.05元", None, 3, None, None, None, None, None, "BM 百慕達群島", D(2026, 11, 30)),
        ("8291", "TPEx", "尚茂電子材料股份有限公司", D(1997, 12, 3), D(2011, 11, 29), 85644400, "新台幣 5.0000元", Decimal("5.0000"), None,
         "佐佐木Beji", "佐佐木Beji", "胡志強", None, "www.shinemore.com.tw", None, D(2026, 12, 2))]


def check_co(src=EXP):
    pe, note = _fns(export, src, ["profile_export", "co_note"])
    co, listed, out = pe(PROW)
    assert co["2330"] == {"n": "台灣積體電路製造股份有限公司", "f": "1987-02-21", "l": "1994-09-05", "c": 259323649700, "ch": "魏哲家", "pr": "總裁: 魏哲家",
                          "sp": "黃仁昭", "st": "資深副總經理暨財務長", "w": "https://www.tsmc.com", "d": "2026-12-01"}
    assert co["9103"] == {"n": "美德向邦醫療國際股份有限公司", "l": "2002-12-13", "pv": "美金0.05元", "ps": 3, "fr": "BM 百慕達群島", "d": "2026-11-30"}
    assert co["8291"]["pv"] == "新台幣 5.0000元" and "ps" not in co["8291"] and "st" not in co["8291"] and list(co["8291"])[-1] == "d"
    assert listed == {"2330": D(1994, 9, 5), "9103": D(2002, 12, 13), "8291": D(2011, 11, 29)} and out == {"TWSE": D(2026, 12, 1), "TPEx": D(2026, 12, 2)}
    assert json.dumps(co).count("null") == 0
    assert note(True, 1980, out, 1) == "  📌 公司基本資料：個股 1,980 檔有 co（出表 上市 12/01、上櫃 12/02）；新上市判斷沿用本站日線 1 檔"
    assert note(False, 0, {}, 0) == "  📌 公司基本資料：尚未建立 company_profile（請執行 setup-db），co 不輸出，新上市判斷沿用本站日線"
    assert note(True, 0, {}, 5) == "  📌 公司基本資料：company_profile 還沒有資料，co 不輸出，新上市判斷沿用本站日線"
    assert note(True, 3, {"TPEx": D(2026, 12, 2)}, 0).endswith("（出表 上市 --、上櫃 12/02）；新上市判斷沿用本站日線 0 檔")
    return True


def check_export_src(src=EXP):
    i = src.index('            **({"dt": dts} if (dts := dt_stock(')
    seg = src[i:src.index("        if dts and dts", i)]
    assert seg.splitlines()[1:] == [
        '            **({"co": co_all[code]} if code in co_all else {}),         # 第 59 輪 F59-3：公司基本資料（沒有該代號不輸出）', "        }",
        '        pf_listed(sj.get("pf"), listed.get(code), d_[0], p_days)       # 第 59 輪 F59-5：「上市以來」不是官方上市日 → "r"（本站資料）',
        '        _write(SITE_DATA_DIR / "stocks" / f"{code}.json", sj)']
    assert src.count("co_all") == 6 and src.count("sj = {") == 1 and '"pf": stock_perf(' in src
    j = src.index("    print(dt_note(dtx and dtm, dt_seen))")
    assert src.index("    print(co_note(prof is not None, sum(c in co_all for c in prices if c in stocks), co_out, sum(c not in listed for c in snapshot)))", j) < src.index('    print(f"✅ 匯出完成')
    assert "OBJECT_ID('company_profile')" in _grab_py(src, "_load_profile") and "tax_id" not in _grab_py(src, "_load_profile")
    for fn in ("etf_export", "screen_row", "snapshot_row"):
        if re.search(rf"^def {fn}\(", src, re.M):
            assert "co" not in re.findall(r"\b\w+\b", _grab_py(src, fn))
    return True


def check_pf(src=EXP):
    f = _fn(export, src, "pf_listed")
    s = lambda d: [[5, "x", 1, 1, 0], ["s", str(d), 1.0, 2.0, -1.0]]
    assert f(s(D(2026, 2, 25)), D(2011, 11, 29), D(2026, 2, 25), CAL)[-1][0] == "r"          # 8291：上櫃日早於本站日曆
    assert f(s(D(2026, 10, 27)), D(2026, 10, 23), D(2026, 10, 27), CAL)[-1][0] == "s"        # 6898：非交易日上櫃，首筆是之後第一個交易日
    assert f(s(D(2026, 12, 1)), D(2026, 12, 1), D(2026, 12, 1), CAL)[-1][0] == "s"           # 7889
    assert f(s(D(2026, 12, 2)), D(2026, 12, 1), D(2026, 12, 2), CAL)[-1][0] == "r"           # 首筆晚於上市後第一個交易日（本站漏收）
    assert f(s(D(2026, 1, 2)), D(2026, 7, 16), D(2026, 1, 2), CAL)[-1][0] == "r"             # 本站在上市日之前已有日線
    assert f(s(D(2026, 2, 25)), None, D(2026, 2, 25), CAL)[-1][0] == "s" and f(None, D(2011, 1, 1), D(2026, 1, 2), CAL) is None
    assert f([[5, "x", 1, 1, 0]], D(2011, 1, 1), D(2026, 2, 25), CAL) == [[5, "x", 1, 1, 0]]
    return True


def test_export():
    assert check_co() and check_export_src() and check_pf()
    assert sha(_grab_py(EXP, "stock_perf")) == sha(T52._grab_py(EXP, "stock_perf"))


# ─── F59-5、F59-6 網站（驗收 42～51）────────────────────────────────
CO = {"n": "台灣積體電路製造股份有限公司", "f": "1987-02-21", "l": "1994-09-05", "c": 259323649700, "ch": "魏哲家", "pr": "總裁: 魏哲家", "sp": "黃仁昭",
      "st": "資深副總經理暨財務長", "w": "https://www.tsmc.com", "d": "2026-12-01"}
CO2 = {"n": "<b>\"甲\"</b>", "l": "2026-12-01", "f": "2025-12-03", "pv": "美金0.05元", "ps": 1234567, "fr": "BM 百慕達群島", "w": "javascript:alert(1)", "d": "2026-12-02"}
CARD = ('<section class="sec card"><div class="sec-h"><h2>公司資料</h2><span class="muted small">官方基本資料 12/01</span></div>' +
        "".join(f'<div class="al-near al-l"><span class="muted" style="flex:none;min-width:7.5em">{k}</span><span>{v}</span></div>' for k, v in (
            ("公司全名", "台灣積體電路製造股份有限公司"), ("董事長", "魏哲家"), ("總經理", "總裁: 魏哲家"), ("發言人", "黃仁昭（資深副總經理暨財務長）"),
            ("成立日期", "1987/02/21（滿 39 年）"), ("上市日期", "1994/09/05（滿 32 年）"), ("實收資本額", "2,593.24 億元"),
            ("公司網址", '<a href="https://www.tsmc.com" target="_blank" rel="noopener noreferrer" style="overflow-wrap:anywhere">https://www.tsmc.com</a>'))) +
        '<div class="muted small">依證交所、櫃買中心每日公開的公司基本資料；姓名、職稱照官方原文。</div></section>')
R_NOTE = {"TWSE": "；本站資料從本站第一個成交日 2026-02-25 的收盤起算，不是上市以來：官方上市日期之後的第一個交易日不是這一天（停止交易後恢復、轉換市場，或在本站日線起始日 2025-10-30 之前就已上市）。",
          "TPEx": "；本站資料從本站第一個成交日 2026-02-25 的收盤起算，不是上櫃以來：官方上櫃日期之後的第一個交易日不是這一天（停止交易後恢復、轉換市場，或在本站日線起始日 2025-10-30 之前就已上櫃）。"}


def _web(stk=STK):
    js = "\n".join(T34._grab(APP, n) for n in ("fmt", "sgn", "cls", "esc", "md", "noteHTML")) + "\n" + \
        "\n".join(T34._grab(stk, n) for n in ("PF_NAME", "perfHTML", "coLink", "coYears", "coHTML")) + "\nconst App = { latest: { date: '2026-12-02' } };\n" + """
const pf = [[5, '2026-11-25', 1, 2, -1], ['y', '2025-12-31', null, null, null], ['r', '2026-02-25', 3, 4, -1]];
const yrs = [['1987-02-21', '2026-12-02'], ['2026-12-01', '2026-12-02'], ['2025-12-02', '2026-12-02'], ['2025-12-03', '2026-12-02'], ['2000-02-29', '2026-02-28'], ['2000-02-29', '2026-03-01']].map(([a, b]) => coYears(a, b));
const links = ['www.tsmc.com', 'javascript:alert(1)', 'http://x', 'HTTP://A.B', 'data:text/html,1', 'triocean', 'a b.com'].map(coLink);
console.log(JSON.stringify([perfHTML(pf, 'TWSE', null), perfHTML(pf, 'TPEx', null), coHTML(""" + json.dumps(CO) + ", 'TWSE'), coHTML(" + json.dumps(CO2) + """, 'TPEx'),
  coHTML({ n: '甲', d: '2026-12-02' }, 'TPEx'), yrs, links, coHTML({ n: '乙', sp: '丙', f: '2025-12-02', d: '2026-11-30' }, 'TWSE')]));"""
    return T34._node(js)


def check_web(stk=STK):
    o = _web(stk)
    if o is None:
        return True
    p1, p2, c1, c2, c3, yrs, links, c4 = o
    assert "<tr><td>本站資料<span>02/25 收盤起</span></td>" in p1 and p1.endswith(R_NOTE["TWSE"] + "</div></details></div></section>") and R_NOTE["TPEx"] in p2
    assert "以來<span>" not in p1 + p2 and c1 == CARD
    assert '<span class="muted" style="flex:none;min-width:7.5em">上櫃日期</span><span>2026/12/01（未滿 1 年）</span>' in c2
    assert "<span>2025/12/03（未滿 1 年）</span>" in c2 and "&lt;b&gt;&quot;甲&quot;&lt;/b&gt;" in c2 and "<b>" not in c2
    for k, v in (("每股面額", "美金0.05元"), ("特別股", "1,234,567 股"), ("外國企業註冊地", "BM 百慕達群島"), ("公司網址", "javascript:alert(1)"), ("董事長", "--"),
                 ("發言人", "--"), ("實收資本額", "--")):
        assert f'min-width:7.5em">{k}</span><span>{v}</span>' in c2, k
    assert all(k not in c3 for k in ("每股面額", "特別股", "外國企業註冊地", "公司網址")) and c3.count("al-near") == 7 and "<span>--</span>" in c3
    assert yrs == [39, 0, 1, 0, 25, 26]
    assert '7.5em">發言人</span><span>丙</span>' in c4 and '7.5em">成立日期</span><span>2025/12/02（滿 1 年）</span>' in c4   # QA59-01：沒有職稱不加括號；滿 N 年以資料日（不是出表日）計
    assert links[0] == '<a href="https://www.tsmc.com" target="_blank" rel="noopener noreferrer" style="overflow-wrap:anywhere">www.tsmc.com</a>'
    assert links[1:3] == ["javascript:alert(1)", "http://x"] and links[3].startswith('<a href="HTTP://A.B"') and links[4:] == ["data:text/html,1", "triocean", "a b.com"]
    return True


def check_page(stk=STK, html=HTML):
    assert "    ${data.co ? coHTML(data.co, data.market, data.mn) : ''}\n    ${bandHTML(data, capSub)}" in stk   # 第 162 輪 U162-2：排在一年位置的提醒之後
    assert "perfHTML(data.pf, data.market, noTrade ? P.d[lt] : null)" in stk and "coHTML" not in stk[stk.index("function perfHTML"):stk.index("function coLink")]
    v = re.search(r'stock\.js\?v=(\w+)"', html).group(1)
    assert v == hashlib.sha1(stk.encode()).hexdigest()[:8] and "app.css?v=e3fbd921" in html
    return True


def test_web():
    assert check_web() and check_page()


# ─── 文件、用詞（驗收 52～57）─────────────────────────────────────
def _new_text(pro=PRO, exp=EXP, stk=STK, readme=README):
    seg = [pro[:pro.index('"""', 3)], _grab_py(pro, "save_profiles")]
    seg += [_grab_py(exp, "co_note"), T34._grab(stk, "coHTML"), T34._grab(stk, "coLink")]
    seg += [l for l in stk.splitlines() if "at('r')" in l or "k === 'r'" in l]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 59 輪公司基本資料：", "python3 tests/test_iter59.py"))]
    return seg


def check_words(pro=PRO, exp=EXP, stk=STK, readme=README):
    seg = _new_text(pro, exp, stk, readme)
    return [w for s in seg for w in ADVICE if w in s] + ([] if len(seg) == 9 else ["段落數"])


def check_docs(readme=README, dbl=DBL):
    line = next(l for l in readme.splitlines() if l.startswith("- 第 59 輪公司基本資料："))
    for s in ("company_profile", "t187ap03_L", "mopsfin_t187ap03_O", "每晚新增 0 個請求", "setup-db", "`co`", "上市日期", "新上市前 5 個交易日", "本站資料", "公司資料", "地址只存不顯示"):
        assert s in line, s
    assert not re.search(r"第 (?!59 輪)\d+ 輪", line)
    assert "python3 tests/test_iter59.py                     # 第 59 輪測試（公司基本資料、新上市判斷、公司資料卡）\n" in readme
    for s in ("第 59 輪的 company_profile 依 DDL 補寫", "| 基本資料 | [`company_profile`](#company_profile) | 公司基本資料（上市、上櫃官方每日快照） | 59 |",
              "`company_profile.code`（官方代號原樣，含 DR 與已下市，不關聯 `stocks`）", "上市櫃日期（不使用，全為 NULL；上市、上櫃日期見 company_profile.listed）",
              "### company_profile", "- UNIQUE `UQ_company_profile`：(code)", "| 22 | `updated_at` | DATETIME |  | GETDATE() |",
              "第 55 輪的 day_trades、etf_day_trades、day_trade_market 依 DDL 補寫"):
        assert s in dbl, s
    sec = dbl[dbl.index("### company_profile"):dbl.index("## 二、行情")]
    assert len(re.findall(r"^\| \d+ \| `", sec, re.M)) == 22
    return True


def test_docs_words():
    assert check_words() == [] and check_docs()


# ─── 反證 ──────────────────────────────────────────────────────────
def test_contrast():
    rows = [
        ("DDL 少 UNIQUE", check_ddl, DBS, "        CONSTRAINT UQ_company_profile UNIQUE (code)\n", ""),
        ("DDL 加外鍵", check_ddl, DBS, "code          NVARCHAR(10)   NOT NULL,", "code          NVARCHAR(10)   NOT NULL REFERENCES stocks(stock_code),"),
        ("setup-db 訊息沒加", check_ddl, DBS, '          "company_profile（第 59 輪）、"\n', ""),
        ("拿掉 html.unescape", check_parse, PRO, "html.unescape(str(v)).strip()", "str(v).strip()"),
        ("「－」不轉 NULL", check_parse, PRO, 'None if s in ("", "－", "-") else s', 'None if s in ("", "-") else s'),
        ("面額外幣也解析", check_parse, PRO, 'r"新台幣 ?(\\d+(?:\\.\\d+)?) ?元"', 'r"\\D*(\\d+(?:\\.\\d+)?)\\D*"'),
        ("面額空白沒壓縮", check_parse, PRO, '" ".join(x["par_text"].split())', 'x["par_text"]'),
        ("同代號取較早 listed", check_parse, PRO, '> (y["listed"] or date.min)', '< (y["listed"] or date.min)'),
        ("不適用每欄都保留", check_parse, PRO, 'x[name] == "不適用" and name != "par_text"', "False"),
        ("日期不合法丟例外", check_parse, PRO, "    except ValueError:\n        return None\n\n\ndef roc", "    except KeyError:\n        return None\n\n\ndef roc"),
        ("過長不略過", check_parse, PRO, ' or any(len(x[c] or "") > w for c, w in WIDTH.items())', ""),
        ("只改 out_date 也算內容更新", check_sql, PRO, 'BIZ = [c for c, _ in COLS if c not in ("code", "out_date")]', 'BIZ = [c for c, _ in COLS if c != "code"]'),
        ("下市代號被刪", check_sql, PRO, "    OUTPUT $action;", "    WHEN NOT MATCHED BY SOURCE THEN DELETE\n    OUTPUT $action;"),
        ("更新時覆寫 first_seen", check_sql, PRO, ", out_date = s.out_date, updated_at = GETDATE()", ", out_date = s.out_date, first_seen = ?, updated_at = GETDATE()"),
        ("保護只攔 KeyError", check_save, (IND, PRO), "    except Exception as e:", "    except KeyError as e:"),
        ("寫在 stocks UPDATE 之後", check_save, (IND, PRO), "    save_profiles(twse, tpex, tw_now().date())     #", "    pass  #"),
        ("拿掉 commit（QA59-01）", check_save, (IND, PRO), "                conn.commit()\n", "                pass\n"),
        ("first_seen 改寫出表日期（QA59-01）", check_sql, PRO, "for c, _ in COLS)}, ?)", "for c, _ in COLS)}, s.out_date)"),
        ("表不存在仍寫入", check_save, (IND, PRO), "                    return None\n                j = db.to_json", "                j = db.to_json"),
        ("出表日期取最早", check_save, (IND, PRO), 'max(x["out_date"] for x in mk[k])', 'min(x["out_date"] for x in mk[k])'),
        ("拿掉 d0 < listed（5236 誤判）", check_new, EXP, "    if d0 < listed or listed < days[0]:\n        return False\n    return 1",
         "    if listed < days[0]:\n        return False\n    return 1"),
        ("listed 早於日曆改退回條件", check_new, EXP, "    if d0 < listed or listed < days[0]:\n        return False\n    return 1",
         "    if listed < days[0]:\n        return fallback\n    if d0 < listed:\n        return False\n    return 1"),
        ("第 1 天改成 listed 當天", check_new, EXP, "return 1 <= len(days) - bisect_left(days, listed) <= 5",
         "return listed in days and 1 <= len(days) - bisect_left(days, listed) <= 5"),
        ("<= 5 改 < 5", check_new, EXP, "bisect_left(days, listed) <= 5", "bisect_left(days, listed) < 5"),
        ("快照不用新函式", check_snapshot, EXP, "limit_flag(c[-1], chs[-1], is_new_listing(listed.get(code), d_[0], p_days, d_[0] > db_first and len(d_) <= 5), ex_ref))",
         "limit_flag(c[-1], chs[-1], d_[0] > db_first and len(d_) <= 5))"),
        ("pv 在 10 元也輸出", check_co, EXP, '"pv": pvt if pvt and pv != 10 else None', '"pv": pvt'),
        ("ps 0 也輸出", check_co, EXP, '"ps": ps if ps and ps > 0 else None', '"ps": ps'),
        ("NULL 輸出成 null", check_co, EXP, "co[code] = {k: v for k, v in x.items() if v is not None}", "co[code] = x"),
        ("📌 出表取最早", check_co, EXP, "out[mk] = max(out.get(mk, d), d)", "out[mk] = min(out.get(mk, d), d)"),
        ("co 寫在 dt 之前", check_export_src, EXP, '            **({"co": co_all[code]} if code in co_all else {}),         # 第 59 輪 F59-3：公司基本資料（沒有該代號不輸出）\n', ""),
        ("r 改鍵不看 listed None", check_pf, EXP, 'if pf and pf[-1][0] == "s" and listed is not None:', 'if pf and pf[-1][0] == "s":'),
        ("r 改鍵不比第一個交易日", check_pf, EXP, " or i == len(days) or days[i] != d0:", ":"),
        ("網址不檢查主機名稱的「.」", check_web, STK, "u.hostname.includes('.') && ", ""),
        ("少了 rel", check_web, STK, 'target="_blank" rel="noopener noreferrer"', 'target="_blank"'),
        ("滿 N 年用年份相減", check_web, STK, "return ty - y - (tm < m || (tm === m && tn < n) ? 1 : 0);", "return ty - y;"),
        ("拿掉 esc", check_web, STK, "const v = x => x == null ? '--' : esc(x)", "const v = x => x == null ? '--' : x"),
        ("發言人沒有職稱也加括號（QA59-01）", check_web, STK, "(co.st ? `（${esc(co.st)}）` : '')", "`（${esc(co.st)}）`"),
        ("滿 N 年以出表日計（QA59-01）", check_web, STK, "coYears(d, App.latest.date) >= 1 ? `滿 ${coYears(d, App.latest.date)} 年`", "coYears(d, co.d) >= 1 ? `滿 ${coYears(d, co.d)} 年`"),
        ("沒有 r 列文字", check_web, STK, " : k === 'r' ? `本站資料<span>${md(b)} 收盤起</span>`", ""),
        ("co 不存在仍輸出卡片", check_page, STK, "${data.co ? coHTML(data.co, data.market, data.mn) : ''}", "${coHTML(data.co || {}, data.market)}"),
        ("?v= 沒更新", lambda h: check_page(STK, h), HTML, re.search(r"stock\.js\?v=\w+", HTML).group(0), "stock.js?v=c5d8e024"),
        ("README 少「地址只存不顯示」", lambda r: check_docs(r, DBL), README, "地址只存不顯示", "地址不顯示"),
        ("dblayout 少 UNIQUE", lambda d: check_docs(README, d), DBL, "- UNIQUE `UQ_company_profile`：(code)", "- UNIQUE：(code)"),
        ("用詞（清單中的任一詞）", lambda s: check_words(pro=s), PRO, "新增 {n:,}、內容更新 {m:,} 家", f"新增 {{n:,}}、內容更新 {{m:,}} 家，{sorted(ADVICE)[0]}"),
    ]
    for name, check, src, old, new in rows:
        try:
            if isinstance(src, tuple):
                bad = (_mut(src[0], old, new), src[1]) if old in src[0] else (src[0], _mut(src[1], old, new))
                ok = check(*bad) in ([], True)
            else:
                ok = check(_mut(src, old, new)) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
