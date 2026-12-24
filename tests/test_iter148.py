"""第 148 輪測試（不連網、不連資料庫）：每晚收集的季報、資產負債表改用 OpenAPI。
fixture：tests/fixtures/openfin_115_03_mini.json（2026-12-25 的 24 份回應，每個業別留 1～2 家；欄位不變；上櫃沒有公司的業別是官方的 1 列空白）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter148.py"""
import contextlib
import copy
import io
import json
import sys
import types
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter10 as T10  # noqa: E402
import test_iter58 as T58  # noqa: E402
from twstock.collectors import balance, catchup, financials, history, openfin  # noqa: E402
from twstock.fetch import FetchError, SchemaError  # noqa: E402

t3, D, TM = T58.t3, T58.D, T58.TM
SRC, README = (ROOT / "twstock/collectors/openfin.py").read_text(encoding="utf-8"), (ROOT / "README.md").read_text(encoding="utf-8")
FIX = ROOT / "tests/fixtures"
DATA = json.loads((FIX / "openfin_115_03_mini.json").read_text(encoding="utf-8"))
HTML = lambda n: (FIX / f"{n}_mini.html").read_text(encoding="utf-8")
TW, OTC = {"1215", "2330", "2880", "5876", "2820", "2855", "2816", "2851", "1409"}, {"1240", "6488", "5864"}
key = lambda url: f"{'TWSE' if 'twse.com' in url else 'TPEx'}_{url.split('t187ap')[1][:2]}_{url.rsplit('_', 1)[1]}"


def load(src=SRC):
    m = types.ModuleType("twstock.collectors.openfin_t")
    m.__package__ = "twstock.collectors"
    exec(compile(src, "openfin.py", "exec"), vars(m))
    return m


def grab(m, data, no="06", market="TWSE", yq=(2026, 3)):
    """回傳 (結果或例外, 輸出, 請求)；data[鍵] 是例外就丟出。"""
    reqs, out = [], io.StringIO()

    def req(method, url):
        reqs.append((method, url))
        if isinstance(data[key(url)], Exception):
            raise data[key(url)]
        return data[key(url)]
    with mock.patch.object(m, "request", req), contextlib.redirect_stdout(out):
        try:
            r = (m.fetch_financials if no == "06" else m.fetch_balance)(market, *yq)
        except Exception as e:
            r = e
    return r, out.getvalue(), reqs


def with_(**kw):
    return {**copy.deepcopy(DATA), **kw}


def season(d, k, q, n=None):
    """把某一份的前 n 列（None = 全部）改成第 q 季。"""
    for r in d[k][:n]:
        for f in ("季別", "Season"):
            if r.get(f):
                r[f] = q
    return d


# ─── 解析 ───
def check_parse(src=SRC):
    m = load(src)
    (a, o, reqs), (b, _, r2) = grab(m, DATA), grab(m, DATA, market="TPEx")
    (c, _, r3), (d, _, r4) = grab(m, DATA, "07"), grab(m, DATA, "07", "TPEx")
    if any(isinstance(x, Exception) for x in (a, b, c, d)):
        return False
    old, bal = financials.parse_financials(HTML("t163sb04_sii_115_03")), {**balance.parse_balance(HTML("t163sb05_sii_115_03")), **balance.parse_balance(HTML("t163sb05_otc_115_03"))}
    both = {**c, **d}
    urls = [u for x in (reqs, r2, r3, r4) for _, u in x]
    return (set(a) == set(c) == TW and set(b) == set(d) == OTC and o == "" and len(set(urls)) == 24
            and urls[0] == "https://openapi.twse.com.tw/v1/opendata/t187ap06_L_ci" and urls[-1] == "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap07_O_mim"
            and all(a[k] == old[k] for k in ("1215", "5876"))                                     # 和 mopsov 同一季的解析結果相同
            and all(both[k] == bal[k] for k in ("2330", "2820", "2855", "2880", "2816", "2851", "1409", "5864", "1240", "6488"))
            and {k: v["industry_tbl"] for k, v in a.items()} == {"1215": "ci", "2330": "ci", "2880": "fh", "5876": "basi", "2820": "basi", "2855": "bd",
                                                                "2816": "ins", "2851": "ins", "1409": "mim"}
            and a["2880"] == {"industry_tbl": "fh", "revenue": 61792379, "gross_profit": None, "op_income": None, "net_income": 26367091, "eps": 1.88}
            and a["2816"] == {"industry_tbl": "ins", "revenue": None, "gross_profit": None, "op_income": 2557439, "net_income": 2262236, "eps": 10.12}   # 個體報表：本期淨利
            and a["2851"]["revenue"] is None and a["1409"]["revenue"] == 33537396 and a["1409"]["op_income"] is None
            and b["5864"] == {"industry_tbl": "bd", "revenue": 5410830, "gross_profit": None, "op_income": 5037639, "net_income": 5019680, "eps": 9.95}
            and c["2816"]["parent_equity"] is None and c["2816"]["total_equity"] == 10109589)


def test_parse():
    assert check_parse()
    f = lambda r, n: int(float(r[n]))
    for r in DATA["TWSE_06_ins"]:       # 保險的「營業收入」不是收入：加上成本、費用才是營業利益
        assert f(r, "營業收入") + f(r, "營業成本") + f(r, "營業費用") == f(r, "營業利益（損失）") != f(r, "營業收入") - f(r, "營業成本") - f(r, "營業費用")


def check_fh(src=SRC):
    """金控：欄名錯開（現況）、官方改正之後都取到淨收益；加總對不上 → SchemaError。"""
    m, d = load(src), with_()
    r = d["TWSE_06_fh"][0]
    r["利息以外淨收益"], r["淨收益"] = r["其他收益及費損淨額"], r["利息以外淨收益"]
    fixed = grab(m, d)[0]
    del r["其他收益及費損淨額"]
    gone = grab(m, d)[0]
    r["淨收益"] = "1881161.00"
    bad = grab(m, d)[0]
    return (not isinstance(fixed, Exception) and fixed["2880"]["revenue"] == 61792379 and not isinstance(gone, Exception) and gone["2880"]["revenue"] == 61792379
            and isinstance(bad, SchemaError) and "2880" in str(bad))


def test_fh():
    assert check_fh()


def check_seasons(src=SRC):
    """資料集停在上一季、混兩季、一個業別先換季、已換到下一年：只收自己那一季的列。"""
    m, old, mix, one = load(src), with_(), with_(), with_()
    for k in old:
        season(old, k, "2")
    season(mix, "TWSE_06_ci", "2", 1)
    season(one, "TWSE_06_fh", "4")
    a, b, c = grab(m, old), grab(m, mix), grab(m, one, yq=(2026, 4))
    return (a[0] == {} and a[1] == "    ℹ️  TWSE t187ap06：略過其他季 2026Q2 9 家\n" and grab(m, old, "07", "TPEx")[0] == {}
            and grab(m, old, yq=(2026, 2))[0].keys() == TW and grab(m, DATA, yq=(2025, 3))[0] == {}
            and set(b[0]) == TW - {"1215"} and b[1] == "    ℹ️  TWSE t187ap06：略過其他季 2026Q2 1 家\n"
            and set(c[0]) == {"2880"} and grab(m, with_(**{f"TWSE_06_{t}": [] for t in openfin.TBLS}))[0] == {})


def test_seasons():
    assert check_seasons()


USED = {"ci": ("營業收入", "營業毛利（毛損）淨額", "營業利益（損失）"), "fh": ("利息淨收益", "利息以外淨收益"), "basi": (), "bd": ("收益", "營業利益"), "ins": ("營業利益（損失）",), "mim": ("收入",)}


def check_schema(src=SRC):
    """用到的每一欄改名，都要丟 SchemaError，不可寫 NULL；空白列少欄位不算錯。"""
    m, n = load(src), 0
    for k, rows in DATA.items():
        mk, no, t = k.split("_")
        r = rows[0]
        if not (r.get("公司代號") or r.get("SecuritiesCompanyCode")):
            continue
        cols = [c for names in ((openfin.CODE, openfin.YEAR, openfin.SEASON, openfin.EPS, openfin.NET, financials.NET_ALONE) if no == "06" else
                                (openfin.CODE, openfin.YEAR, openfin.SEASON, *[x for _, x in balance.COLS])) for c in names if c in r] + list(USED[t] if no == "06" else ())
        assert len(cols) == (6 + len(USED[t]) if no == "06" else 8), (k, cols)
        for c in cols:
            d = with_()
            for x in d[k]:
                x[c + "x"] = x.pop(c)
            if not isinstance(grab(m, d, no, mk)[0], SchemaError):
                return False
            n += 1
    return (n == 126 and "每股參考淨值" not in DATA["TPEx_07_ins"][0] and not isinstance(grab(m, DATA, "07", "TPEx")[0], Exception)
            and isinstance(grab(m, with_(TWSE_06_mim={}))[0], SchemaError))


def test_schema():
    assert check_schema()


# ─── 完整流程：catchup.run → OpenAPI → MERGE → 執行紀錄 ───
class World(t3.World):
    def __init__(self, data, seed=D(11, 20)):
        super().__init__(seed)
        self.data, self.saved, self.gap = data, [], 0
        self.fin = {(2026, 2): (1984, 38), (2026, 3): (100, 0)}

    def http(self, method, url, timeout=30, params=None, data=None, json=None):
        if "t187ap06" in url or "t187ap07" in url:
            self.requests.append(("fin", key(url)))
            v = self.data[key(url)]
            return t3.Resp(status=500) if v is None else t3.Resp(v)
        assert "mopsov" not in url or "t163" not in url, url
        return super().http(method, url, timeout, params, data, json)


class Cursor(t3.FakeCursor):
    def execute(self, sql, *p):
        if "MERGE quarterly_" in sql:
            rows = json.loads(p[0])
            self.rowcount = len(rows)
            self.w.saved.append(("F" if "quarterly_financials" in sql else "B", {r["stock_code"] for r in rows}, p[1:3], p[-1]))
        elif "OBJECT_ID('quarterly_balance')" in sql:
            self.result = [(1,)]
        elif "NOT EXISTS" in sql and "quarterly_balance" in sql:
            self.result = [(self.w.gap,)]
        elif "SELECT stock_code FROM stocks" in sql:
            self.result = [(c,) for c in TW | OTC]
        else:
            return super().execute(sql, *p)
        return self


def run(w, now=TM(11, 20, 22), src=None, date_=None):
    w.requests.clear()
    w.saved.clear()
    m, out = load(src) if src else openfin, io.StringIO()
    with mock.patch.object(t3.FakeConn, "cursor", lambda self: Cursor(self.w)), mock.patch.object(catchup, "collect_financials", m.collect_financials), \
            mock.patch.object(catchup, "collect_balance", m.collect_balance), t3.env(w), contextlib.redirect_stdout(out):
        rc = catchup.run(days=10, date_=date_, now=now, notify=True)
    d = json.loads(w.runs[-1][2])
    return rc, out.getvalue(), [r[1] for r in w.requests if r[0] == "fin"], [(t, s, *x) for t, s, *x in w.saved], d


ORDER = [f"{mk}_{no}_{t}" for no in ("06", "07") for mk in ("TWSE", "TPEx") for t in openfin.TBLS]
SAVE = lambda t, c: (t, c, (2026, 3), D(11, 20))


def check_flow(src=SRC):
    w = World(DATA)
    rc, out, reqs, saved, d = run(w, src=src)
    ok = (rc == 0 and reqs == ORDER and saved == [SAVE("F", TW), SAVE("F", OTC), SAVE("B", TW), SAVE("B", OTC)] and d["undated"]["financials"] == "2026-11-20"
          and "    📑 TWSE 2026Q3：回應 9 家，新增或更正 9 家\n" in out)
    ok = ok and run(w, TM(11, 20, 23), src)[2] == []                                              # 同一天不重抓
    w = World(DATA)
    w.fin[(2026, 3)], w.gap = (1984, 38), 3                                                       # 季報已齊、缺資產負債表：只補 07
    rc, out, reqs, saved, d = run(w, src=src)
    ok = ok and reqs == ORDER[12:] and [s[0] for s in saved] == ["B", "B"] and d["undated"]["balance"] == "2026-11-20"
    return ok and run(World(DATA), src=src, date_=D(11, 20))[2] == ORDER                          # collect --date 同一個來源


def check_not_yet(src=SRC):
    old = with_()
    for k in old:
        season(old, k, "2")
    rc, out, reqs, saved, d = run(World(old), src=src)
    mix = season(season(with_(), "TWSE_06_ci", "2", 1), "TPEx_07_bd", "2")
    r2 = run(World(mix), src=src)
    return (rc == 0 and len(reqs) == 24 and saved == [] and d["undated"]["financials"] == "2026-11-20" and "financials" not in d["errors"]
            and "    📑 TWSE 2026Q3：回應 0 家，新增或更正 0 家\n" in out
            and r2[0] == 0 and r2[3] == [SAVE("F", TW - {"1215"}), SAVE("F", OTC), SAVE("B", TW), SAVE("B", OTC - {"5864"})])


def check_failures(src=SRC):
    renamed = with_()
    for r in renamed["TWSE_06_bd"]:
        r["收益合計"] = r.pop("收益")
    ok = True
    for data in (with_(TWSE_06_bd=None), renamed, with_(**{k: None for k in DATA if k.startswith("TWSE_06")})):   # 一個業別失敗、欄名改變、整個市場失敗
        w = World(data)
        rc, out, reqs, saved, d = run(w, src=src)
        ok = ok and rc == 1 and saved == [] and "financials" in d["errors"] and "financials" not in d["undated"] and not any(r.startswith("TPEx") for r in reqs)
        w.data = DATA
        ok = ok and len(run(w, TM(11, 20, 23), src)[3]) == 4                                      # 同一天下一次執行再試
    rc, out, reqs, saved, d = run(World(with_(TPEx_06_mim=None)), src=src)                        # 上市已寫入、上櫃整份不寫
    ok = ok and rc == 1 and saved == [SAVE("F", TW)] and "financials" in d["errors"]
    rc, out, reqs, saved, d = run(World(with_(TWSE_07_ins=None)), src=src)                        # 資產負債表一個業別失敗：只 ⚠️，上櫃照寫
    return (ok and rc == 0 and saved == [SAVE("F", TW), SAVE("F", OTC), SAVE("B", OTC)] and "    ⚠️  資產負債表 TWSE 2026Q3 未寫入（損益表照常）：" in out
            and d["undated"]["financials"] == "2026-11-20")


def test_flow():
    assert check_flow() and check_not_yet() and check_failures()


def test_wiring():
    """每晚用 OpenAPI，手動回補（history）仍是 mopsov。"""
    assert catchup.collect_financials is openfin.collect_financials and catchup.collect_balance is openfin.collect_balance
    assert history.collect_financials is financials.collect_financials and history.collect_balance is balance.collect_balance
    seen = []
    with mock.patch.object(financials, "fetch_financials", lambda *a: seen.append(a) or {}), mock.patch.object(balance, "fetch_balance", lambda *a: seen.append(a) or {}), \
            mock.patch.object(financials.db, "connect", lambda: t3.FakeConn(World(DATA))), contextlib.redirect_stdout(io.StringIO()):
        history.collect_financials(2025, 3, None, ("TPEx",))
    assert seen == [("TPEx", 2025, 3)] * 2


def test_docs():
    s = "\n".join(x for x in README.splitlines() if "第 148 輪" in x)
    assert README.count("python3 tests/test_iter148.py ") == 1 and README.count("- 第 148 輪季報來源：") == 1 and "24 個請求" in s
    assert not [w for w in T58.ADVICE if w in s + SRC]


def test_contrast():
    rows = [
        ("整數沿用 clean_number(v, int)", check_parse, "lambda s: int(float(s))", "int"),
        ("保險營收照欄名存", check_parse, '"mim": "收入"}', '"mim": "收入", "ins": "營業收入"}'),
        ("金控照欄名取淨收益", check_parse, '_fh_revenue(r, what) if tbl == "fh"', '_int(r["淨收益"]) if tbl == "fh"'),
        ("金控寫死錯開的欄名", check_fh, '(("淨收益", "利息以外淨收益"), ("利息以外淨收益", "其他收益及費損淨額"))', '(("利息以外淨收益", "其他收益及費損淨額"),)'),
        ("金控不符時寫 NULL", check_fh, "    raise SchemaError(f\"OpenAPI {what}：{_pick(r, CODE, what)} 的", "    return None\n    raise SchemaError(f\"OpenAPI {what}：{_pick(r, CODE, what)} 的"),
        ("個體報表淨利不換", check_parse, '"net_income": alone if net is None else net', '"net_income": net'),
        ("不看季別", check_seasons, "if yq == (year, quarter):", "if True:"),
        ("只看季不看年", check_seasons, "if yq == (year, quarter):", "if yq[1] == quarter:"),
        ("不看季別（流程）", check_not_yet, "if yq == (year, quarter):", "if True:"),
        ("空白列不略過", check_parse, "            if not code:\n                continue\n", ""),
        ("找不到欄位當成沒有值", check_schema, "        raise SchemaError(f\"OpenAPI {what}：找不到欄位「{names[0]}」\")", "        return None"),
        ("不檢查是不是陣列", check_schema, "if not isinstance(data, list):", "if False:"),
        ("只認中文欄名", check_parse, '("公司代號", "SecuritiesCompanyCode")', '("公司代號",)'),
        ("淨利欄只認一種寫法", check_parse, '("淨利（淨損）歸屬於母公司業主", "淨利（損）歸屬於母公司業主")', '("淨利（淨損）歸屬於母公司業主",)'),
        ("業別失敗仍寫其他業別", check_failures, '        data = request("GET", URL[market].format(no, tbl))\n',
         '        try:\n            data = request("GET", URL[market].format(no, tbl))\n        except Exception:\n            continue\n'),
        ("資產負債表仍用 mopsov", check_flow, "markets, fetch_financials, fetch_balance)", "markets, fetch_financials, lambda *a: {})"),
        ("少抓一個業別", check_flow, '"ins", "mim")', '"ins")'),
        ("單獨補抓仍用 mopsov", check_flow, "first_seen, markets, fetch_balance)", "first_seen, markets, lambda *a: {})"),
    ]
    for name, f, a, b in rows:
        assert SRC.count(a) == 1, name
        assert not f(SRC.replace(a, b)), name
    print(f"  反證 {len(rows)} 項都被擋下")



def _monthly(now, last, counts, **st):
    days = T10.health.due_days(now, 10, T10.CLOSED)
    return catchup.make_plan(now, 10, t3._full_snapshot(days), dict(T10.FSTATE, financials_on=last, **st), T10.CLOSED, None, counts)["financials"]


def test_monthly():
    """D1375：收齊後每月再收 1 次最近一季；同一個月不重複、還沒收齊照原規則、從沒收過或沒有家數時不收。"""
    done, part = {(2026, 2): (1950, 38), (2026, 3): (1990, 38)}, {(2026, 2): (1950, 38), (2026, 3): (900, 10)}
    assert _monthly(T10.T(12, 25), D(11, 27), done) == (2026, 3)            # 窗口外
    assert _monthly(T10.T(12, 25), D(12, 1), done) is None
    assert _monthly(T10.T(12, 25), None, done) is None and _monthly(T10.T(12, 25), D(11, 27), None) is None
    assert _monthly(T10.T(12, 1), D(11, 27), done) == (2026, 3)             # 窗口內、已收齊
    assert _monthly(T10.T(11, 27), D(11, 26), done) is None and _monthly(T10.T(11, 27), D(11, 26), part) == (2026, 3)
    src = (ROOT / "twstock/collectors/catchup.py").read_text(encoding="utf-8")
    assert "now.date() if fin_quarter_for(now.date()) else None):" in src   # 窗口外不記首次收錄日


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print("✅", n)
    print("test_iter148 全部通過")
