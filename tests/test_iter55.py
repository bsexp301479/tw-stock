"""第 55 輪（不連網、不連資料庫）：個股當沖比率（F55-1～F55-8）。
解析用 tests/fixtures/twtb4u_mini.json、tpex_dt_mini.json（分析師 2026-12-01 查 2026-11-27 的原始回應，只刪明細列）、
twtb4u_sunday.json（查 11/29 週日的原樣回應）、tpex_dt_error.json（上櫃少 type 參數的原樣回應）；
收集以 test_iter03 的假世界（World＋當沖端點）加上 day_trade_market 的假表執行；check、匯出測函式；畫面用 node 執行或比對字串。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter55.py
"""
import contextlib
import copy
import io
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import db, export, health  # noqa: E402
from twstock.collectors import catchup, daily, history  # noqa: E402
from twstock.fetch import SchemaError  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter53 as T53  # noqa: E402

D, TM, CLOSED = t3.D, t3.T, t3.CLOSED
HTML, APP, STK = T53.HTML, T53.APP, T53.STK
FIX = ROOT / "tests" / "fixtures"
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
DAI, CAT, HEA, EXP, HIS, MAIN, DBS, HELP, README, DBL, ITER = (SRC(p) for p in (
    "twstock/collectors/daily.py", "twstock/collectors/catchup.py", "twstock/health.py", "twstock/export.py", "twstock/collectors/history.py",
    "twstock/__main__.py", "twstock/db.py", "site/help.js", "README.md", "docs/dblayout.md", "docs/iterations/README.md"))
ADVICE = T53.ADVICE | {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "保證", "穩賺", "建議", "便宜", "亮點",
                       "低估", "高估", "跑贏", "跑輸", "贏過", "輸給", "領先", "落後", "超額報酬", "熱", "冷", "過熱", "凌亂"}
_grab, _grab_py, _fn, _fns, _mut = T53._grab, T53._grab_py, T53._fn, T53._fns, T53._mut
fixture = lambda n: json.loads((FIX / n).read_text(encoding="utf-8"))
TW, TP, SUN, ERR = (fixture(n) for n in ("twtb4u_mini.json", "tpex_dt_mini.json", "twtb4u_sunday.json", "tpex_dt_error.json"))
DT_FNS = ("parse_daytrade", "fetch_daytrade", "merge_daytrade", "merge_daytrade_market", "dt_final", "collect_daytrade")


def _node(js):
    try:
        return T53._node(js)
    except subprocess.CalledProcessError:
        return "ERR"


def _equal_total(data):
    """測試內組「明細合計 = 官方合計」：合計表的股數改成明細加總（不寫進 fixture）。"""
    x = copy.deepcopy(data)
    x["tables"][0]["data"][0][0] = f"{sum(int(r[3].replace(',', '')) for r in x['tables'][1]['data']):,}"
    return x


# ─── 解析（驗收 2～9）──────────────────────────────────────────
def test_fixture():
    assert [len(x["tables"][1]["data"]) for x in (TW, TP)] == [12, 10] and SUN["tables"][1] == {} and ERR == {"stat": "參數輸入錯誤"}
    assert TW["tables"][0]["data"] == [["2,733,069,000", "31.5", "318,410,817,520", "45.83", "319,022,566,970", "45.92"]]
    assert TP["tables"][0]["data"][0][:2] == ["339,672,000", "30.47%"] and TW["total"] == 1243 if "total" in TW else True


def check_parse(src=DAI):
    bad = []
    parse = _fn(daily, src, "parse_daytrade")
    det, tot = parse(TW, D(11, 27), "TWSE")
    raw = {r[0]: r for r in TW["tables"][1]["data"]}
    if [r["stock_code"] for r in det] != list(raw) or any(
            [r["dt_volume"], r["buy_value"], r["sell_value"]] != [int(raw[r["stock_code"]][i].replace(",", "")) for i in (3, 4, 5)] for r in det):
        bad.append("上市明細")
    if {r["stock_code"] for r in det if r["no_sell_first"]} != {"0053", "00406A", "1201", "2376"} or [r["dt_volume"] for r in det if r["stock_code"] in ("0057", "1233")] != [0, 0]:
        bad.append("上市註記或 0 股")
    if tot != {"dt_volume": 2733069000, "vol_pct": 31.5, "buy_value": 318410817520, "buy_pct": 45.83, "sell_value": 319022566970, "sell_pct": 45.92, "n_rows": 12}:
        bad.append(("上市合計", tot))
    det, tot = parse(TP, D(11, 27), "TPEx")
    if {r["stock_code"] for r in det if r["no_sell_first"]} != {"00950B", "3540", "4735"} or len(det) != 10 or tot["vol_pct"] != 30.47 or tot["n_rows"] != 10:
        bad.append(("上櫃", tot))
    if parse(SUN, D(11, 29), "TWSE") != ([], None) or parse(TW, D(11, 26), "TWSE") != ([], None) or parse({**TW, "stat": "很抱歉"}, D(11, 27), "TWSE") != ([], None):
        bad.append("尚無資料")
    try:
        parse(ERR, D(11, 27), "TPEx")
        bad.append("參數錯誤沒有丟")
    except SchemaError as e:
        if not str(e).startswith("當沖（TPEx）格式不符"):
            bad.append(str(e))
    for name, f in (("明細少一欄", lambda x: x["tables"][1]["fields"].pop()), ("明細換順序", lambda x: x["tables"][1]["fields"].reverse()),
                    ("合計欄位不同", lambda x: x["tables"][0]["fields"].__setitem__(0, "改名")), ("合計 2 列", lambda x: x["tables"][0]["data"].append(x["tables"][0]["data"][0])),
                    ("只有 1 張表", lambda x: x["tables"].pop(0))):
        x = copy.deepcopy(TW)
        f(x)
        try:
            parse(x, D(11, 27), "TWSE")
            bad.append(name)
        except SchemaError:
            pass
    for name, i in (("合計股數 --", 0), ("合計比重 --", 1)):     # QA55-01（D276）
        x = copy.deepcopy(TW)
        x["tables"][0]["data"][0][i] = "--"
        try:
            parse(x, D(11, 27), "TWSE")
            bad.append(name)
        except SchemaError:
            pass
    x = copy.deepcopy(TW)
    x["tables"][1]["data"][0][3] = "--"
    if len(parse(x, D(11, 27), "TWSE")[0]) != 11:
        bad.append("無法解析的列")
    return bad


def test_parse():
    assert check_parse() == []


# ─── 收集與寫入（驗收 10～16）──────────────────────────────────────
class Cur:
    """記錄 SQL；T+2 列是否存在由 t2 決定。"""

    def __init__(self, log, t2=False):
        self.log, self.t2, self.result = log, t2, []

    def execute(self, sql, *p):
        self.log.append((sql, p))
        self.result = [(1 if self.t2 else 0,)] if "FROM day_trade_market WHERE" in sql else []
        return self

    def fetchone(self):
        return self.result[0] if self.result else None

    def fetchall(self):
        return self.result


def _collect(src=DAI, data=TW, market="TWSE", d=D(11, 27), today=D(12, 1), t2=False, fix=False):
    log, calls = [], []
    conn = mock.Mock(cursor=lambda: Cur(log, t2))
    fns = dict(zip(DT_FNS, _fns(daily, src, DT_FNS)))
    buf = io.StringIO()
    with mock.patch.object(daily.db, "connect", lambda *a: conn), contextlib.redirect_stdout(buf):
        fns["fetch_daytrade"].__globals__["request"] = lambda m, u, **kw: calls.append((m, u, kw)) or data
        n = fns["collect_daytrade"](d, market, {"closed": CLOSED}, today, fix)
    return n, log, calls, buf.getvalue()


def check_collect(src=DAI):
    bad = []
    n, log, calls, out = _collect(src)
    if calls != [("GET", "https://www.twse.com.tw/rwd/zh/dayTrading/TWTB4U", {"params": {"date": "20261127", "selectType": "All", "response": "json"}})]:
        bad.append(("上市請求", calls))
    merges = [(re.search(r"MERGE (\w+)", s).group(1), json.loads(p[0])) for s, p in log if "MERGE" in s]
    codes = {t: [r.get("stock_code") for r in rows] for t, rows in merges}
    if n != 6 or codes.get("day_trades") != ["1101", "1201", "1233", "2330", "2376", "2603"] or codes.get("etf_day_trades") != ["00406A", "0050", "0053", "0057"]:
        bad.append(("分流", n, codes))
    mk = dict(merges).get("day_trade_market", [{}])[0]
    if (mk.get("fetched_on"), mk.get("fin"), mk.get("n_rows"), mk.get("vol_pct"), mk.get("trade_date")) != ("2026-12-01", 0, 12, 31.5, "2026-11-27"):
        bad.append(("合計列", mk))
    sql = "\n".join(s for s, _ in log)
    if sum("MERGE" in s and "WHEN MATCHED THEN UPDATE" in s and "updated_at = GETDATE()" in s for s, _ in log) != 3 or sql.count("DELETE x FROM") != 2:
        bad.append("MERGE 覆寫或刪除")
    dels = [p for s, p in log if s.lstrip().startswith("DELETE")]
    if [p[:2] for p in dels] != [(D(11, 27), "TWSE")] * 2 or [json.loads(p[2]) for p in dels][0][0]["stock_code"] != "1101":
        bad.append(("刪除條件", dels))
    if "  ⚠️  dt.TWSE 明細股數合計 162,922,000 和官方合計 2,733,069,000 不同（照存）\n" not in out:
        bad.append(("⚠️", out))
    if "⚠️" in _collect(src, _equal_total(TW))[3]:
        bad.append("相等仍印 ⚠️")
    n, log, calls, out = _collect(src, SUN, d=D(11, 29))
    if n or log or out:
        bad.append(("週日", n, len(log), out))
    n, log, calls, out = _collect(src, TP, "TPEx", fix=True, today=D(12, 2), t2=True)
    if calls[0][:2] != ("POST", "https://www.tpex.org.tw/www/zh-tw/intraday/stat") or calls[0][2] != {"data": {"type": "Daily", "date": "2026/11/27", "response": "json"}}:
        bad.append(("上櫃請求", calls))
    if "  🔁 當沖重抓 2026-11-27 上櫃：股票 6 筆、ETF 4 筆，最終版\n" not in out:
        bad.append(("🔁", out))
    n, log, calls, out = _collect(src, SUN, d=D(11, 27), fix=True)
    if log or out != "  ℹ️  當沖重抓 2026-11-27 上市：官方這次沒有資料，保留原本的數字\n":
        bad.append(("重抓 0 列", out))
    return bad


def test_collect():
    assert check_collect() == []
    assert daily.DATASET_KEYS["dt"] == ("dt.TWSE", "dt.TPEx") and "dt" not in daily.ALL_DATASETS and "DT" in daily.__all__
    for keys in (daily.DAY_KEYS, [s.key for s in health.SPECS]):
        i = list(keys).index("qfii.TPEx")
        assert list(keys)[i + 1:i + 4] == ["dt.TWSE", "dt.TPEx", "breadth.TWSE"]
    assert (health.SPEC["dt.TWSE"].min_rows, health.SPEC["dt.TPEx"].min_rows) == (800, 550)
    assert history.SECONDS_PER_KEY["dt.TWSE"] == 4 and history.SECONDS_PER_KEY["dt.TPEx"] == 3.2
    assert 'if dataset in ("pe", "insti", MARGIN, SBL, QFII, DT, "breadth", AMOUNT) and written.get(' in DAI      # 驗收 16


# ─── 最終版判定（驗收 19）────────────────────────────────────────
def check_final(src=DAI):
    fin = _fns(daily, src, ("dt_final",))[0]
    c = lambda t2: Cur([], t2)
    rows = [(D(11, 27), D(12, 2), False, 1), (D(11, 27), D(12, 1), True, 1), (D(11, 27), D(12, 1), False, 0), (D(11, 27), D(11, 30), True, 0),
            (D(12, 23), D(12, 28), True, 1), (D(12, 23), D(12, 25), True, 0)]       # 12/25 休市：12/23 的 T+2 是 12/28
    return [r for r in rows if fin(r[0], "TWSE", r[1], CLOSED, c(r[2])) != r[3]] + ([] if health.t2_day(D(12, 23), CLOSED) == D(12, 28) else ["t2"])


def test_final():
    assert check_final() == []


# ─── dt_fix 計畫（驗收 20～25）───────────────────────────────────
def _state(rows):
    """rows：{日期: (fin, 抓取日)} → 兩市場相同的 dt_state 第 2 項。"""
    return {mk: {d: (f, on, 1000) for d, (f, on) in rows.items()} for mk in ("TWSE", "TPEx")}


def _plan(now, dt, cat=CAT):
    mp = _fn(catchup, cat, "make_plan")
    days = health.due_days(now, 10, CLOSED)
    st = {"alerts_at": now, "events_to": days[-1], "revenue_on": now.date()}
    return mp(now, 10, t3._full_snapshot(days), st, CLOSED, dt=dt)


def check_plan(cat=CAT):
    bad, both = [], lambda *ds: [(d, mk) for d in ds for mk in ("TWSE", "TPEx")]
    base = _plan(TM(12, 2, 21, 50), None, cat)
    if base["dt_fix"] != [] or {k: v for k, v in _plan(TM(12, 2, 21, 50), {}, cat).items()} != base:
        bad.append("dt=None")
    first = _state({D(11, 27): (1, D(12, 1)), D(11, 30): (0, D(12, 1)), D(12, 1): (0, D(12, 1))})
    if _plan(TM(12, 2, 21, 50), first, cat)["dt_fix"] != both(D(11, 30), D(12, 1)):          # 驗收 23：前一晚正常收集後的第一次執行
        bad.append("例題 1")
    second = _state({D(11, 30): (1, D(12, 2)), D(12, 1): (0, D(12, 2)), D(12, 2): (0, D(12, 2))})
    if _plan(TM(12, 2, 22, 40), second, cat)["dt_fix"] != []:                                  # 同一晚第二次
        bad.append("例題 2")
    early = _state({D(11, 30): (0, D(12, 2)), D(12, 1): (0, D(12, 2))})                        # T+2 當天官方未公布：今天抓過、沒有今天的列 → 不排
    if _plan(TM(12, 2, 22, 40), early, cat)["dt_fix"] != [] or \
            _plan(TM(12, 2, 22, 40), {**early, "TWSE": {**early["TWSE"], D(12, 2): (0, D(12, 2), 1)}}, cat)["dt_fix"] != [(D(11, 30), "TWSE")]:
        bad.append("例題 3")
    sat = _state({D(12, 3): (0, D(12, 4)), D(12, 4): (0, D(12, 4))})                            # 休市日（週六）執行：抓取日早於今天 → 排（PM 規則；D272）
    if _plan(TM(12, 5, 10), sat, cat)["dt_fix"] != both(D(12, 3), D(12, 4)):
        bad.append("休市日")
    off = _state({D(11, 27): (1, D(11, 30)), D(11, 30): (0, D(12, 1)), D(12, 1): (0, D(12, 1))})  # 電腦 3 天沒開：12/04 才執行
    if _plan(TM(12, 4, 22), off, cat)["dt_fix"] != both(D(11, 30), D(12, 1)):
        bad.append("3 天沒開")
    old = _state({D(10, 1): (0, D(10, 2))})                                                       # 範圍外不排
    if _plan(TM(12, 2, 22), old, cat)["dt_fix"] != []:
        bad.append("範圍外")
    if _fn(catchup, cat, "plan_is_empty")({**base, "by_date": [], "alerts": False, "events": None, "revenue": [], "dt_fix": [(D(12, 1), "TWSE")]}):
        bad.append("plan_is_empty")
    return bad


def check_pfd(cat=CAT):
    return "dt_fix" not in _fn(catchup, cat, "plan_for_date")(D(12, 1), TM(12, 1, 22), False)


def test_plan():
    assert check_plan() == [] and check_pfd()


# ─── 假世界（驗收 17、26～30）─────────────────────────────────────
class DtWorld(t3.World):
    def __init__(self, seed, dtm):
        super().__init__(seed)
        self.dtm, self.bad = dict(dtm), False    # {(日期, 市場): (fin, 抓取日, 列數)}；bad = 上市回應格式不符

    def http(self, method, url, timeout=30, params=None, data=None, json=None):
        if self.bad and "TWTB4U" in url:
            self.requests.append(("/TWTB4U", params))
            return t3.Resp({"stat": "參數輸入錯誤"})
        return super().http(method, url, timeout, params, data, json)


class DtCursor(t3.FakeCursor):
    def execute(self, sql, *p):
        w = self.w
        if "OBJECT_ID('day_trade_market')" in sql:
            self.result = [(1,)]
        elif "FROM day_trade_market WHERE trade_date >=" in sql:
            self.result = [(d, mk, f, on, n) for (d, mk), (f, on, n) in w.dtm.items() if d >= p[0]]
        elif "FROM day_trade_market WHERE trade_date = ?" in sql:
            self.result = [(int((p[0], p[1]) in w.dtm),)]
        elif "MERGE day_trade_market" in sql:
            r = json.loads(p[0])[0]
            w.dtm[(date.fromisoformat(r["trade_date"]), r["market"])] = (r["fin"], date.fromisoformat(r["fetched_on"]), r["n_rows"])
        else:
            return super().execute(sql, *p)
        return self


def run55(w, now, cat=None):
    w.requests.clear()
    buf = io.StringIO()
    with mock.patch.object(t3.FakeConn, "cursor", lambda self: DtCursor(self.w)), t3.env(w), contextlib.ExitStack() as st:
        st.enter_context(mock.patch.object(daily, "tw_now", lambda: now))          # by_date 寫入的抓取日 = 這次執行的日期
        if cat:
            st.enter_context(mock.patch.object(catchup, "_run_locked", _fns(catchup, cat, ("make_plan", "execute_plan", "_run_locked"))[2]))
        st.enter_context(contextlib.redirect_stdout(buf))
        rc = catchup.run(days=10, now=now, notify=True)
    dts = [p for p in w.paths() if "TWTB4U" in p or "intraday/stat" in p]
    return rc, buf.getvalue(), dts, json.loads(w.runs[-1][2])


def _world(seed=D(12, 1)):
    old = {(d, mk): (1, D(12, 1), 1000) for d in health.due_days(TM(12, 1, 23), 12, CLOSED)[:-2] for mk in ("TWSE", "TPEx")}
    w = DtWorld(seed, {**old, **{(d, mk): (0, D(12, 1), 1000) for d in (D(11, 30), D(12, 1)) for mk in ("TWSE", "TPEx")}})
    for d in (D(11, 30), D(12, 1), seed):
        w.publish(d)                                                # 官方 T+1、T+2 版本仍查得到
    return w


def check_world(cat=None):
    bad = []
    w = _world()
    w.publish(D(12, 2))
    rc, out, dts, d = run55(w, TM(12, 2, 22, 40), cat)            # by_date 寫 12/02 → 再重抓 11/30（T+2 = 今天，已有今天的列 → 最終版）、12/01
    if len(dts) != 6 or d["undated"].get("dt_fix") != {"on": "2026-12-02", "n": 4} or rc != 0:
        bad.append(("第一次", len(dts), d["undated"].get("dt_fix"), rc))
    if [w.dtm[(x, "TWSE")][:2] for x in (D(11, 30), D(12, 1), D(12, 2))] != [(1, D(12, 2)), (0, D(12, 2)), (0, D(12, 2))]:
        bad.append(("fin", w.dtm))
    if "  🔁 當沖重抓 2026-11-30 上市：股票 1,100 筆、ETF 250 筆，最終版\n" not in out or "  🔁 當沖重抓 2026-12-01 上櫃：股票 900 筆、ETF 120 筆，參考值\n" not in out:
        bad.append(("🔁", out[-600:]))
    if run55(w, TM(12, 2, 22, 50), cat)[2] != []:
        bad.append("同一晚第二次")
    w = _world(D(12, 2))                                            # 只有 dt_fix：筆數不變但有寫入 → 算有新資料、匯出
    w.dtm.update({(D(12, 2), mk): (0, D(12, 2), 1000) for mk in ("TWSE", "TPEx")})
    w.rows["dt.TWSE"].update({x: t3.Row(1100) for x in (D(11, 30), D(12, 1))})
    w.rows["dt.TPEx"].update({x: t3.Row(900) for x in (D(11, 30), D(12, 1))})
    rc0, out, dts, d = run55(w, TM(12, 2, 23), cat)
    if len(dts) != 4 or w.exports != 1:
        bad.append(("只有 dt_fix", len(dts), w.exports))
    w = _world(D(12, 2))                                            # 上市格式不符：上市只送 1 次、上櫃照常；不通知、結果碼相同
    w.dtm.update({(D(12, 2), mk): (0, D(12, 2), 1000) for mk in ("TWSE", "TPEx")})
    w.bad = True
    rc, out, dts, d = run55(w, TM(12, 2, 23), cat)
    if [p.split("/")[-1] for p in dts] != ["TWTB4U", "stat", "stat"] or rc != rc0 or w.notices or "dt_fix.TWSE" not in d["errors"] \
            or "  ⚠️  dt_fix.TWSE 失敗：當沖（TWSE）格式不符：參數輸入錯誤\n" not in out or d["undated"].get("dt_fix") != {"on": "2026-12-02", "n": 2}:
        bad.append(("失敗", dts, rc, w.notices, d["undated"]))
    return bad


def test_world():
    assert check_world() == []


# ─── history、CLI、DDL（驗收 31～33）────────────────────────────────
def test_history_cli_ddl():
    w = _world()
    w.rows["dt.TWSE"].pop(D(11, 27))
    w.publish(D(11, 27))
    buf = io.StringIO()
    with mock.patch.object(t3.FakeConn, "cursor", lambda self: DtCursor(self.w)), t3.env(w), \
            mock.patch.object(daily, "tw_now", lambda: TM(12, 2, 22)), contextlib.redirect_stdout(buf):
        assert history.run_history(D(11, 26), D(11, 27), ("dt",))
    assert w.paths() == ["/rwd/zh/dayTrading/TWTB4U"] and w.dtm[(D(11, 27), "TWSE")][0] == 1, w.paths()     # 只補缺的；舊日子寫入時就是最終版
    ch = re.search(r'choices=\[([^\]]+)\]', MAIN).group(1)
    assert '"insti", "dt", "index"' in ch and "dt = 當沖（上市、上櫃各 1 個請求／天）" in MAIN
    assert ("  python -m twstock history --start 2025-10-30 --only dt          只補當沖（上市、上櫃各 1 個請求／天；當天晚上才有當天資料；官方 T+2 日為最終數字）\n") in MAIN
    ddl = [x for x in db.DDL if "CREATE TABLE day_trade" in x or "CREATE TABLE etf_day_trades" in x]
    assert len(ddl) == 3 and all(x.strip().startswith("IF OBJECT_ID(") for x in ddl)
    assert "stock_id       INT           NOT NULL REFERENCES stocks(stock_id)" in ddl[0] and "etf_id         INT           NOT NULL REFERENCES etfs(etf_id)" in ddl[1]
    assert "CONSTRAINT UQ_day_trades UNIQUE (stock_id, trade_date)" in ddl[0] and "CONSTRAINT UQ_etf_day_trades UNIQUE (etf_id, trade_date)" in ddl[1]
    for c in ("no_sell_first  BIT           NOT NULL DEFAULT 0", "updated_at     DATETIME      NOT NULL DEFAULT GETDATE()"):
        assert c in ddl[0] and c in ddl[1]
    for c in ("market      NVARCHAR(10)  NOT NULL CHECK (market IN ('TWSE','TPEx'))", "vol_pct     DECIMAL(5,2)  NOT NULL", "n_rows      INT           NOT NULL",
              "fetched_on  DATE          NOT NULL", "fin         BIT           NOT NULL DEFAULT 0", "CONSTRAINT UQ_day_trade_market UNIQUE (trade_date, market)"):
        assert c in ddl[2], c
    assert "CREATE INDEX IX_day_trades_date ON day_trades(trade_date)" in "\n".join(db.DDL)
    assert '"day_trades、etf_day_trades、day_trade_market（第 55 輪）、"' in DBS


# ─── check（驗收 34～37）─────────────────────────────────────────
def check_line(src=HEA):
    line = _fns(health, src, ("t2_day", "dt_line"))[1]
    days = health.due_days(TM(12, 2, 22), 10, CLOSED)
    full = {"TWSE": {D(11, 26): (0, D(11, 27), 1250), D(12, 1): (0, D(12, 1), 1253)}, "TPEx": {D(11, 30): (0, D(12, 1), 840), D(12, 1): (1, D(12, 3), 847)}}
    rows = [((False, {}), "當沖：尚未建立資料表，請執行一次 python -m twstock setup-db"), ((True, {}), "當沖：尚無資料"),
            ((True, full), "當沖最新：上市 2026-12-01（1,253 筆）、上櫃 2026-12-01（847 筆）；參考值（未到 T+2）：11/26、11/30、12/01；⚠️ 已過 T+2 仍是參考值：11/26"),
            ((True, {"TWSE": {D(12, 1): (1, D(12, 3), 9)}}), "當沖最新：上市 2026-12-01（9 筆）、上櫃 尚無資料；全部已是最終版")]
    return [(r, line(r[0], days, D(12, 2), CLOSED)) for r in rows if line(r[0], days, D(12, 2), CLOSED) != r[1]]


def test_line():
    assert check_line() == []
    days = health.due_days(TM(12, 2, 22), 10, CLOSED)
    snap = t3._full_snapshot(days)
    st = {"last_run": None, "notices": None}
    a = health.check_report(days, snap, TM(12, 2, 22), st, CLOSED)
    b = health.check_report(days, snap, TM(12, 2, 22), st, CLOSED, dt=(True, {"TWSE": {D(11, 26): (0, D(11, 27), 1)}}))
    assert a[1] == b[1] and "⚠️ 已過 T+2" in b[0] and "上市當沖" in a[0] and "上櫃當沖" in a[0] and "當沖最新" not in a[0]


# ─── 匯出（驗收 38～48）──────────────────────────────────────────
def check_export(src=EXP):
    bad = []
    f = _fns(export, src, ("dt_stock", "dt_note"))
    days = [D(11, 1 + i) for i in range(25)]
    vol = [10000] * 25
    vol[-1], vol[-3], vol[-4] = 0, None, 40000
    rows = {d: (2000, 300_000_000, 310_000_000, 0) for d in days[:-2]}
    rows[days[-2]] = (5000, 123_456_789, 98_765_432, 1)
    rows[days[-6]] = (0, 0, 0, 0)
    x = f[0](days, vol, rows, (days[-2], 0))                                        # d = 倒數第 2 天（最後一天在 d 之後）
    if x["dd"] != [str(d) for d in days[-21:-1]] or len(x["rr"]) != 20 or x["r"] != 50.0 or x["t"] != 10 or x["rr"][-2] is not None or x["rr"][-5] != 0.0:
        bad.append(("rr", x))
    if (x["r5"], x["n5"], x["r20"], x["n20"]) != (round(9000 / 70000 * 100, 2), 4, round(39000 / 220000 * 100, 2), 19):
        bad.append(("合計相除", x["r5"], x["r20"]))
    if (x.get("v"), x.get("b"), x.get("s"), x.get("ns"), x["fin"], x["d"]) != (5, 1.23, 0.99, 1, 0, str(days[-2])):
        bad.append("v/b/s/ns")
    y = f[0](days, vol, {}, (days[-2], 1))                                          # 不在名單：照樣輸出，r null，沒有 v/b/s/ns
    if y["r"] is not None or set(y) & {"v", "b", "s", "ns"} or any(y["rr"]) or y["r5"] is not None or y["n5"] != 0:
        bad.append(("不在名單", y))
    if "ns" in f[0](days, vol, {**rows, days[-2]: (5000, 1, 1, 0)}, (days[-2], 0)) or f[0](days, vol, rows, (D(10, 1), 0)) is not None:
        bad.append("ns 或 dd 為空")
    if f[0](days, vol, rows, (days[-1], 0))["t"] is not None:
        bad.append("成交 0 → t null")
    seen = [("TWSE", "2330", 18.88), ("TWSE", "0050", 101.2), ("TPEx", "5347", 30.0)]
    if f[1]({"TWSE": (D(12, 1), 0, 29.76), "TPEx": (D(11, 28), 1, 30.47)}, seen) != \
            "  📌 當沖 上市 2026-12-01（2 檔，參考值）、上櫃 2026-11-28（1 檔，最終版）；⚠️ 比例超過 100%：1 檔（0050）":
        bad.append("📌")
    if f[1](None, []) != "  📌 當沖：尚未建立 day_trades（請執行 setup-db），當沖資料不輸出":
        bad.append("📌 表不存在")
    return bad


def test_export():
    assert check_export() == []
    cur = mock.Mock(execute=lambda *a: mock.Mock(fetchone=lambda: (None,)))
    assert export._load_dt(cur, D(11, 1)) is None
    assert export.SCREEN_KEYS[-2:] == ("roe", "dr") and {"dtr", "dtr20", "dtl"} <= set(export.SCREEN_KEYS)
    etf = _grab_py(EXP, "etf_export")
    assert '"dt"' not in etf and 'E["dt"] = edt' in EXP and '"dtd": {m: [str(d), fin] for m, (d, fin, _) in dtm.items()}' in EXP
    assert 'latest["dt"] = {m: {"d": str(d), "vp": vp, "fin": fin} for m, (d, fin, vp) in dtm.items()}' in EXP
    i, j, k = (EXP.index(s) for s in ("    print(news_note(news, mn_base, mn_latest))", "    print(dt_note(dtx and dtm, dt_seen))", '    print(f"✅ 匯出完成'))
    assert i < j < k


# ─── 畫面（驗收 49～56）──────────────────────────────────────────
FOOT = ("當沖比率 = 當沖成交股數 ÷ 當日成交股數（本站行情的成交股數，含零股）；近 5 日、近 20 日 = 期間的當沖股數合計 ÷ 成交股數合計，只算有數字的日子。"
        "當沖是同一天內買賣相抵的成交，比例只描述成交結構，不代表之後的走勢。官方 T 日、T+1 日的數字是參考值，T+2 日更新為最終數字。不在當沖名單（例如處置期間）的日子沒有數字。")
COND = ("  { id: 'dtr', g: '價量', label: '當沖比率 ≥ {v}%', opts: [20, 40, 60], def: 40, f: scrGe('dtr'), cols: ['dtr', 'dtr20'], "
        "title: '最新當沖資料日的當沖成交股數 ÷ 當日成交股數；不在當沖名單 → 不符合；比例只描述成交結構' },\n")


def check_stock(stk=STK):
    bad = []
    for s in ("${md(DT.d)}，晚上更新；${DT.fin ? '已是官方最終數字' : '參考值，官方 T+2 日更新為最終數字'}", "['當沖占成交量', dpc(DT.r), '',",
              "DT.t == null ? '這天沒有成交' : DT.r == null ? '這天不是當沖標的或官方未揭露' : `當沖 ${fmt(DT.v)} 張／成交 ${fmt(DT.t)} 張`",
              "['近 5 日', dpc(DT.r5), '', DT.n5 < 5 ? `${DT.n5} 日有數字` : '5 日合計相除']", "['近 20 日', dpc(DT.r20), '', DT.n20 < 20 ? `${DT.n20} 日有數字` : '20 日合計相除']",
              "['買方／賣方金額', `${fmt(DT.b, 2)}／${fmt(DT.s, 2)} 億`, '', '當天當沖成交的金額']", "這天暫停先賣後買（例如停止過戶前 5 個營業日）",
              "當沖占成交量（%，近 ${dd.length} 個交易日，${md(dd[0])}～${md(dd[dd.length - 1])}）", "空白 = 不在當沖名單（例如處置期間）、沒有成交或官方未揭露",
              f'<div class="muted small val-note">{FOOT}</div>'):
        if s not in stk:
            bad.append(s[:30])
    i, j, k = (stk.find(s) for s in ("${chipSec('借券賣出'", "${DT ? chipSec('當沖', dtNote, dtCards, dtChart, dtFoot) : ''}", "${acHTML}` : tab === 'fund'"))
    if not 0 < i < j < k:
        bad.append("位置")
    o = _node(_grab(stk, "dtBars") + "\nconsole.log(JSON.stringify([dtBars([50, null, 100, 10]), dtBars([10])]));")
    if o is not None:
        hs = [re.findall(r'height="([\d.]+)"', x) for x in o] if o != "ERR" else None
        if hs != [["16.00", "32.00", "3.20"], ["3.20"]] or o[0].count("<rect") != 3 or 'fill="var(--text2)"' not in o[0] or "up" in o[0] or "dn" in o[0]:
            bad.append(("dtBars", o))
    return bad


def check_app(app=APP):
    bad = []
    for s in ("  ['dtr', '當沖比率', 'dtr', -1, 'x'],", "RANK_GROUPS[1][1].push('dtr');", "dtr: x => isNum(x.dtl) && x.dtl >= 1000 };", "dtr: ['dtr', 'dtr20', 'dtl'] };",
              "dtr: ['當沖比率', x => x.dtr, v => fmt(v, 2) + '%'], dtr20: ['20日當沖', x => x.dtr20, v => fmt(v, 2) + '%'], dtl: ['成交張數', x => x.dtl, v => fmt(v)],",
              "'rh', 'r3', 'vr', 'dtr', 'dtr20', 'dtl', 'a20',", "    (by === 'dtr' ? DT_RANK_NOTE(S) : '') +", "'<div class=\"muted small\">家數為官方（股票）；成交額為網站自算，不含 ETF</div>' : ''}${dtLine(L)}</div>", COND):
        if s not in app:
            bad.append(s[:30])
    js = "\n".join(_grab(app, n) for n in ("fmt", "md", "isNum", "dtLine", "DT_RANK_NOTE")) + "\nconst G = " + _grab(app, "RANK_GROUPS").split("=", 1)[1] + \
        "\nconst F = " + _grab(app, "RANK_FILTER").split("=", 1)[1] + """
const L = {dt: {TWSE: {d: '2026-12-01', vp: 29.76, fin: 0}, TPEx: {d: '2026-11-28', vp: 30.47, fin: 1}}};
console.log(JSON.stringify([dtLine(L), dtLine({}), dtLine({dt: {TWSE: {d: '2026-12-01', vp: 29.76, fin: 1}}}), DT_RANK_NOTE({dtd: {TWSE: ['2026-12-01', 0]}}),
  [999, 1000, null].map(v => F.dtr({dtl: v}))]));"""
    js = js.replace("const G = ", "const RANK_GROUPS = ")
    o = _node(js + "\nRANK_GROUPS[1][1].push('dtr');")
    if o is not None and o != [
            '<div class="muted small">當沖占市場成交量：上市 29.76%（參考值）、上櫃 30.47%（12/01、11/28，官方合計：含 ETF；成交量含零股、盤後定價、鉅額）　<a class="muted" href="#/rank/dtr">當沖比率排行 →</a></div>',
            "", '<div class="muted small">當沖占市場成交量：上市 29.76%、上櫃 --（12/01，官方合計：含 ETF；成交量含零股、盤後定價、鉅額）　<a class="muted" href="#/rank/dtr">當沖比率排行 →</a></div>',
            "當沖比率 = 當沖成交股數 ÷ 當日成交股數；只列當天成交量 1,000 張以上的股票，不含 ETF；不在當沖名單（例如處置期間）的股票不列入。當沖資料日：上市 12/01（參考值）、上櫃 --，官方 T+2 日更新為最終數字。比例只描述成交結構，不代表之後的走勢。",
            [False, True, False]]:
        bad.append(("node", o))
    return bad


def test_screen_and_docs():
    assert check_stock() == [] and check_app() == []
    import hashlib
    for f in ("app.js", "stock.js", "help.js"):
        assert f'{f}?v={hashlib.sha1((ROOT / "site" / f).read_bytes()).hexdigest()[:8]}' in HTML, f
    assert all(s in HTML for s in ("app.css?v=d1508f41", "tools.js?v=0a050889", "compare.js?v=f7e0bca5")) and HTML.count("https://") == 2
    assert ("['dtr', '當沖比率', '當沖成交股數 ÷ 當日成交股數（%）。近 5 日、近 20 日 = 期間的當沖股數合計 ÷ 成交股數合計，只算有數字的日子。官方 T 日、T+1 日的數字是參考值，"
            "T+2 日更新為最終數字；不在當沖名單（例如處置期間）的股票沒有數字。比例只描述成交結構，不代表之後的走勢。', '看當沖比率排行', '#/rank/dtr'],") in HELP
    line = next(l for l in README.splitlines() if l.startswith("- 第 55 輪個股當沖比率："))
    for s in ("TWTB4U", "intraday/stat", "day_trades", "etf_day_trades", "day_trade_market", "setup-db", "dt_fix", "T+2", "參考值", "history --only dt", "1,000 張", "dtr"):
        assert s in line, s
    assert not re.search(r"第 (?!55 )\d+ 輪", line) and "python3 tests/test_iter55.py" in README and "\n- 第 55 輪（" in ITER
    for t in ("day_trades", "etf_day_trades", "day_trade_market"):
        assert f"[`{t}`](#{t})" in DBL and f"\n### {t}\n" in DBL, t
    assert "IX_day_trades_date" in DBL and "第 55 輪的 day_trades、etf_day_trades、day_trade_market 依 DDL 補寫" in DBL


# ─── 用詞（驗收 57）──────────────────────────────────────────────
def _segs(*srcs):
    """含「第 55 輪」「當沖」或 dt 的行，加上新函式全文；官方欄位原名常數（DT_FIELDS、DT_TOTAL）不掃。"""
    out = [l for s in srcs for l in s.splitlines() if "第 55 輪" in l or "當沖" in l or re.search(r"\bdt", l)]
    out += [_grab_py(srcs[0], n) for n in DT_FNS] + [_grab_py(HEA, n) for n in ("t2_day", "dt_state", "dt_line")] + \
        [_grab_py(EXP, n) for n in ("_load_dt", "dt_stock", "dt_note")]
    return "\n".join(l for l in "\n".join(out).splitlines() if not l.lstrip().startswith(("DT_FIELDS", "DT_TOTAL", '"當日沖銷')))


def check_words(src=DAI):
    seg = _segs(src, CAT, HEA, EXP, HIS, MAIN, DBS, STK, APP) + "\n" + "\n".join(l for l in HELP.splitlines() if "'dtr'" in l) + \
        "\n" + "\n".join(l for l in README.splitlines() if l.startswith("- 第 55 輪個股當沖比率"))
    return [w for w in ADVICE if w in seg.replace("借券賣出", "")]


def test_words():
    assert check_words() == []


# ─── 反證 ───────────────────────────────────────────────────────
def test_contrast():
    rows = [
        ("MERGE 拿掉 WHEN MATCHED", check_collect, DAI, "        WHEN MATCHED THEN UPDATE SET\n            dt_volume = s.dt_volume", "        WHEN NOT MATCHED BY SOURCE AND 1 = 0 THEN DELETE\n            --"),
        ("不刪新版沒有的列", check_collect, DAI, "    cursor.execute(f\"\"\"\n        DELETE x FROM", "    0 and cursor.execute(f\"\"\"\n        DELETE x FROM"),
        ("官方 0 列時也刪", check_collect, DAI, "    if not stocks:\n        if fix:", "    if not stocks:\n        _save(lambda c: c.execute('DELETE x FROM day_trades'))\n        if fix:"),
        ("週日回應當格式不符", check_parse, DAI, 'or not any(t.get("data") for t in tables):', 'or False:'),
        ("合計列無法解析不擋", check_parse, DAI, "    if any(v is None for v in total.values()):", "    if 0:"),
        ("參數輸入錯誤當尚無資料", check_parse, DAI, '    if "參數" in stat:', '    if "參數" in stat and 0:'),
        ("fin 只看日期不看 T+2 列", check_final, DAI, "    if today != t2:\n        return int(today > t2)", "    if True:\n        return int(today >= t2)"),
        ("dt_fix 排了 fin = 1 的日子", check_plan, CAT, "d in dt.get(mk, {}) and not dt[mk][d][0]", "d in dt.get(mk, {})"),
        ("同一晚重複排前 1 個交易日", check_plan, CAT, "(dt[mk][d][1] < today or", "(dt[mk][d][1] <= today or"),
        ("plan_is_empty 不看 dt_fix", check_plan, CAT, ' or plan.get("dt_fix"))', ")"),
        ("dt_fix 進 undated_errors", lambda c: check_world(c) == [], CAT, '"industry", "chains")]', '"industry", "chains", "dt_fix.TWSE")]'),
        ("changed 那行拿掉", lambda c: check_world(c) == [], CAT, '        changed = changed or bool((undated.get("dt_fix")', '        changed = changed and bool((undated.get("dt_fix")'),
        ("失敗後同市場繼續", lambda c: check_world(c) == [], CAT, "            failed.add(mk)", "            pass"),
        ("比例分母用張", check_export, EXP, "rows[d_[i]][0] / v[i] * 100", "rows[d_[i]][0] / (v[i] / 1000) * 100"),
        ("r5 改成每日平均", check_export, EXP, "sum(rows[d_[i]][0] for i in ok) / sum(v[i] for i in ok) * 100", "sum(rows[d_[i]][0] / v[i] for i in ok) / len(ok) * 100"),
        ("不在名單輸出 0", check_export, EXP, "if d_[i] in rows and v[i] else None", "if d_[i] in rows and v[i] else 0.0"),
        ("📌 比例超過 100% 不列", check_export, EXP, "over = [c for _, c, r in seen if r > 100]", "over = []"),
        ("排行不設 1,000 張門檻", check_app, APP, "dtr: x => isNum(x.dtl) && x.dtl >= 1000 };", "dtr: x => true };"),
        ("排行欄位上色", check_app, APP, "'vr', 'dtr', 'dtr20', 'dtl', 'a20'", "'vr', 'a20'"),
        ("今日頁 fin 1 也寫參考值", check_app, APP, "(L.dt[m].fin === 0 ? '（參考值）' : '')", "'（參考值）'"),
        ("卡片上漲跌色", check_stock, STK, "['當沖占成交量', dpc(DT.r), '',", "['當沖占成交量', dpc(DT.r), cls(DT.r),"),
        ("長條縱軸隨最大值縮放", check_stock, STK, 'height="${(Math.min(v, 100) * 0.32)', 'height="${(v / Math.max(...rr.filter(x => x != null)) * 32)'),
        ("plan_for_date 加了 dt_fix", check_pfd, CAT, '"revenue": [], "financials": None}\n    month', '"revenue": [], "financials": None, "dt_fix": []}\n    month'),
        ("ETF 的 dt 寫進 etf_export", lambda e: '"dt"' not in _grab_py(e, "etf_export"), EXP, '            **({"dv": dv} if (dv := etf_dividends(', '            "dt": None, **({"dv": dv} if (dv := etf_dividends('),
        ("用詞（清單中的任一詞）", lambda s: check_words(s) == [], DAI, "官方這次沒有資料，保留原本的數字", f"官方這次沒有資料，{sorted(ADVICE)[0]}保留原本的數字"),
    ]
    for name, check, src, old, new in rows:
        bad = _mut(src, old, new)
        try:
            ok = check(bad) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
