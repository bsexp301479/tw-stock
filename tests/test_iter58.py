"""第 58 輪（不連網、不連資料庫）：收集穩健性小修（F58-1 資產負債表自動補、F58-2 休市表新鮮度、F58-3 check 列最近失敗的收集）。
計畫與 check 測純函式；缺口查詢用 sqlite 記憶體資料庫執行同一段 SQL；收集流程用 test_iter03 的假世界加上 mopsov 資產負債表端點
（回應用 test_iter52 的 t163sb05 fixture）。檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter58.py
"""
import contextlib
import io
import json
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import db, fetch, health, tradingcal  # noqa: E402
from twstock.collectors import balance, catchup  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter57 as T57  # noqa: E402

D, TM, CLOSED = t3.D, t3.T, t3.CLOSED
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
CAT, HEA, TC, README, ITER = (SRC(p) for p in ("twstock/collectors/catchup.py", "twstock/health.py", "twstock/tradingcal.py", "README.md",
                                                 "docs/iterations/README.md"))
ADVICE = T57.WORDS | T52.ADVICE
_grab_py, _fn, _fns, _mut = T52._grab_py, T52._fn, T52._fns, T52._mut
N = lambda m, d, hh=0, mm=0, y=2026: datetime(y, m, d, hh, mm)          # collect_runs.finished_at（沒有時區）
FULL = {(y, q): (1984, 38) for y in range(2024, 2028) for q in range(1, 5)}
START = "  📑 資產負債表 2026Q3：有損益表、沒有資產負債表的公司 3 家，補抓上市、上櫃\n"


# ─── F58-1 計畫（驗收 1～5）──────────────────────────────────────
def _plan(now, st, bal="-", cat=CAT, fin=FULL):
    mp = _fn(catchup, cat, "make_plan")
    days = health.due_days(now, 10, CLOSED)
    base = {"alerts_at": now, "events_to": days[-1], "revenue_on": now.date()}
    kw = {} if bal == "-" else {"bal": bal}
    return mp(now, 10, t3._full_snapshot(days), {**base, **st}, CLOSED, {}, fin, **kw)


def check_plan(cat=CAT):
    now, ok = TM(12, 1, 22), {"financials_on": D(11, 27), "balance_on": None}
    pie = _fn(catchup, cat, "plan_is_empty")
    empty = {"by_date": [], "tpex_months": [], "futures": None, "futures_oi": None, "alerts": False, "events": None, "revenue": []}
    rows = [
        ("五個條件都成立", _plan(now, ok, 3, cat).get("balance") == (2026, 3, 3)),
        ("昨天補過也排", _plan(now, {**ok, "balance_on": D(11, 30)}, 3, cat).get("balance") == (2026, 3, 3)),
        ("窗口外", _plan(TM(12, 7, 22), ok, 3, cat).get("balance") is None),
        ("這次排了季報", _plan(now, ok, 3, cat, fin={})["financials"] == (2026, 3) and _plan(now, ok, 3, cat, fin={}).get("balance") is None),
        ("季報今天成功", _plan(now, {**ok, "financials_on": D(12, 1)}, 3, cat).get("balance") is None),
        ("今天已補", _plan(now, {**ok, "balance_on": D(12, 1)}, 3, cat).get("balance") is None),
        ("缺 0 家", _plan(now, ok, 0, cat).get("balance") is None),
        ("表不存在", _plan(now, ok, None, cat).get("balance") is None),
        ("不傳 bal", _plan(now, ok, cat=cat) == _plan(now, ok, None, cat) and "balance" not in _plan(now, ok, cat=cat)),
        ("初始 dict", '"alerts": False, "events": None, "revenue": [], "financials": None, "notices": False}' in _grab_py(cat, "make_plan")),
        ("collect --date", "balance" not in _fn(catchup, cat, "plan_for_date")(D(12, 1), now, False, {}, CLOSED)),
        ("plan_is_empty", not pie({**empty, "balance": (2026, 3, 3)}) and pie(empty)),
    ]
    return [n for n, good in rows if not good]


def test_plan():
    assert check_plan() == []
    for d in (date(2026, 1, 1) + timedelta(days=k) for k in range(730)):        # 驗收 8：已結束的季別不會再被查詢或排程
        assert health.fin_quarter_for(d) not in {(2024, q) for q in range(1, 5)} | {(2025, q) for q in (1, 2, 3)}


# ─── F58-1 缺口查詢（驗收 6）：同一段 SQL 在 sqlite 執行 ─────────────
class SqlCur:
    def __init__(self, exists):
        self.exists, self.sql, self.r = exists, [], []
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("CREATE TABLE quarterly_financials (stock_id INT, fin_year INT, fin_quarter INT);"
                              "CREATE TABLE quarterly_balance (stock_id INT, fin_year INT, fin_quarter INT);")
        self.db.executemany("INSERT INTO quarterly_financials VALUES (?, ?, ?)", [(i, 2026, 3) for i in range(1, 6)] +
                            [(i, 2026, 2) for i in range(1, 5)] + [(9, 2025, 3)])
        self.db.executemany("INSERT INTO quarterly_balance VALUES (?, ?, ?)", [(1, 2026, 3), (2, 2026, 3)] + [(i, 2026, 2) for i in range(1, 5)])

    def execute(self, sql, *p):
        self.sql.append(sql)
        if "OBJECT_ID" in sql:
            self.r = [(1 if self.exists else None,)]
        elif not self.exists:
            raise AssertionError("表不存在時不可查詢：" + sql)
        else:
            self.r = self.db.execute(sql, p).fetchall()
        return self

    def fetchone(self):
        return self.r[0] if self.r else None


def check_gap(hea=HEA):
    gap = _fn(health, hea, "balance_gap")
    cur = SqlCur(False)
    rows = [("表不存在", gap(cur, 2026, 3) is None and cur.sql == ["SELECT OBJECT_ID('quarterly_balance')"]),
            ("2026Q3 缺 3 家（另一季有的不算）", gap(SqlCur(True), 2026, 3) == 3), ("2026Q2 缺 0 家", gap(SqlCur(True), 2026, 2) == 0),
            ("2025Q3 缺 1 家", gap(SqlCur(True), 2025, 3) == 1), ("test_iter03:703", "fin_year, fin_quarter, COUNT" not in _grab_py(hea, "balance_gap"))]
    return [n for n, good in rows if not good]


def test_gap():
    assert check_gap() == []


# ─── F58-1 收集流程（驗收 7、9～17）───────────────────────────────
class Html:
    status_code = 200

    def __init__(self, text):
        self.content = text.encode("utf-8")

    def raise_for_status(self):
        pass


CODES = [(c,) for c in [*balance.parse_balance(T52.SII), *balance.parse_balance(T52.OTC)]]


class BalWorld(t3.World):
    def __init__(self, seed, gap=3):
        super().__init__(seed)
        self.gap, self.bal_down, self.bal_sql, self.first_seen = gap, False, [], []

    def http(self, method, url, timeout=30, params=None, data=None, json=None):
        if "t163sb05" in url:
            self.requests.append(("t163sb05", data["TYPEK"]))
            return t3.Resp(status=500) if self.bal_down else Html(T52.SII if data["TYPEK"] == "sii" else T52.OTC)
        return super().http(method, url, timeout, params, data, json)


class BalCursor(t3.FakeCursor):
    def execute(self, sql, *p):
        w, self.result = self.w, []
        if "quarterly_balance" in sql and "MERGE" not in sql:
            w.bal_sql.append(sql)
        if "OBJECT_ID('quarterly_balance')" in sql:
            self.result = [(1,)]
        elif "NOT EXISTS" in sql and "quarterly_balance" in sql:
            self.result = [(w.gap,)]
        elif "SELECT stock_code FROM stocks" in sql:
            self.result = CODES
        elif "MERGE quarterly_balance" in sql:
            w.first_seen.append(p[-1])
            self.rowcount = len(json.loads(p[0]))
        else:
            return super().execute(sql, *p)
        return self


@contextlib.contextmanager
def _env(w, cat=None):
    with mock.patch.object(t3.FakeConn, "cursor", lambda self: BalCursor(self.w)), mock.patch.object(catchup, "collect_balance", balance.collect_balance), t3.env(w), contextlib.ExitStack() as st:
        if cat:
            fns = _fns(catchup, cat, ("make_plan", "plan_is_empty", "execute_plan", "_run_locked"))
            st.enter_context(mock.patch.object(catchup, "_run_locked", fns[3]))
            st.enter_context(mock.patch.object(catchup, "execute_plan", fns[2]))
        yield


def run58(w, now, cat=None, date_=None):
    w.requests.clear()
    buf = io.StringIO()
    with _env(w, cat), contextlib.redirect_stdout(buf):
        rc = catchup.run(days=10, date_=date_, now=now, notify=True)
    return rc, buf.getvalue(), [r for r in w.requests if r[0] == "t163sb05"], json.loads(w.runs[-1][2])


def check_world(cat=CAT):
    bad, both = [], [("t163sb05", "sii"), ("t163sb05", "otc")]
    w = BalWorld(D(11, 30))                                         # 11/30 情境：季報已齊、季報那次失敗（financials_on 不是今天），缺 3 家
    rc, out, reqs, d = run58(w, TM(11, 30, 23, 56), cat)
    if reqs != both or d["undated"].get("balance") != "2026-11-30" or rc != 0 or w.exports != 1 or w.first_seen != [D(11, 30)] * 2 \
            or START not in out or out.index(START) > out.index("    📑 TWSE 2026Q3 資產負債表：回應 16 家，新增或更正 16 家\n"):
        bad.append(("成功", reqs, d["undated"], rc, w.exports, w.first_seen))
    rc, out, reqs, d = run58(w, TM(11, 30, 23, 58), cat)            # 同一天再跑：0 個資產負債表請求（缺口仍在也不排）
    if reqs or START in out:
        bad.append(("同一天第二次", reqs))
    w = BalWorld(D(11, 30))
    w.bal_down = True
    rc, out, reqs, d = run58(w, TM(11, 30, 23, 56), cat)            # 上市失敗：上櫃不發、算異常、通知、不匯出
    if reqs != both[:1] or rc != 1 or "balance" not in d["errors"] or "balance" in d["undated"] or w.exports != 0 \
            or "  ⚠️  balance 失敗：mopsov.twse.com.tw 連續失敗" not in out or "  ❌ balance：mopsov.twse.com.tw 連續失敗" not in out \
            or w.notices != [{"balance": "balance 失敗"}]:
        bad.append(("失敗", reqs, rc, d["undated"], w.exports, w.notices))
    w.bal_down = False
    if run58(w, TM(11, 30, 23, 58), cat)[2] != both:                # 沒有 balance_on → 同一天下一次再試
        bad.append("失敗後再試")
    w = BalWorld(D(12, 7))
    if run58(w, TM(12, 7, 23), cat)[2] or w.bal_sql:                # 窗口外：0 次查詢
        bad.append(("窗口外", w.bal_sql))
    w = BalWorld(D(11, 30))
    if run58(w, TM(11, 30, 23, 56), cat, date_=D(11, 30))[2] or w.bal_sql:     # collect --date：0 次查詢
        bad.append(("--date", w.bal_sql))
    w = BalWorld(D(11, 30))                                         # 同次執行 mopsov 已連續失敗：0 個請求、直接失敗
    plan = {"by_date": [], "futures": None, "futures_oi": None, "tpex_months": [], "alerts": False, "events": None, "revenue": [], "balance": (2026, 3, 3)}
    with _env(w, cat), contextlib.redirect_stdout(io.StringIO()):
        fetch._dead_hosts.add("mopsov.twse.com.tw")
        written, errors, undated = catchup.execute_plan(plan, TM(11, 30, 23))
    if w.requests or "balance" not in errors or undated:
        bad.append(("dead host", w.requests, undated))
    return bad


def test_world():
    assert check_world() == []
    run = _grab_py(CAT, "_run_locked")
    assert run.count('("alerts", "events", "revenue", "financials", "industry", "chains")') == 1               # test_iter40:516、test_iter43:520
    ex = _grab_py(CAT, "execute_plan")
    assert ex.index('plan.get("financials")') < ex.index('plan.get("balance")') < ex.index("if wrote_prices:")
    assert "quarterly_balance" not in _grab_py(CAT, "_undated_counts")


# ─── load_state（驗收 16、29）──────────────────────────────────────
MSG = ("mopsov.twse.com.tw 連續失敗，可能已被封鎖，請稍後再跑：HTTPSConnectionPool(host='mopsov.twse.com.tw', port=443): Max retries exceeded "
       "with url: /mops/web/ajax_t163sb04 (Caused by SSLError(SSLError(1, '[SSL: SSLV3_ALERT_HANDSHAKE_FAILURE]')))\n第二行")
R = lambda t, und=None, err=None, oc="ok": (t, 1, json.dumps({"undated": und or {}, "errors": err or {}}), "catch-up", oc, 1.0)
RUNS = [R(N(12, 2, 22, 17), {"revenue": "2026-12-02"}), R(N(12, 1, 23, 1)), R(N(12, 1, 22, 56), {"revenue": "2026-12-01"}),     # run 40～34，新到舊
        R(N(12, 1, 21, 47), err={"revenue": MSG}, oc="abnormal"), R(N(11, 30, 23, 57)),
        R(N(11, 30, 23, 56), err={"financials": MSG}, oc="abnormal"), R(N(11, 30, 22, 44), err={"financials": MSG}, oc="abnormal")]


class RunCur:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, sql, *p):
        return self

    def fetchall(self):
        return self.rows


def _hns(src=HEA):
    """health 的名稱空間複本（含 RUN_FAILS 常數與第 58 輪相關函式，改壞的原始碼也從這裡執行）。"""
    ns = dict(vars(health))
    exec(re.search(r"^RUN_FAILS = \{.*?\}\n", src, re.M | re.S).group(0), ns)
    for n in ("balance_gap", "load_state", "run_fail_lines", "check_report"):
        exec(_grab_py(src, n), ns)
    return ns


def check_state(hea=HEA):
    rows = [R(N(12, 2, 22, 17), {"balance": "2026-12-02"}), R(N(12, 1, 22, 56), {"revenue": "2026-12-01"}),
            R(N(12, 1, 21, 47), err={"revenue": "m", "('prices.TWSE', datetime.date(2026, 12, 1))": "x", "notices.TWSE": "y", "news_days": "z"}, oc="abnormal"),
            R(N(11, 30, 23, 57), {"balance": "2026-11-30", "alerts": "2026-11-30T23:50:00+08:00", "events_to": "2026-11-30"}),
            R(N(11, 30, 23, 56), err={"financials": "m2", "tdcc": "t"}, oc="abnormal"), R(N(11, 30, 22, 44), err={"financials": "m1", "futures": "f"}, oc="abnormal"),
            R(N(11, 29, 22), err={"dt_fix.TWSE": "q", "index.TPEX": "i"}, oc="abnormal"), R(N(11, 29, 21), err={"chains": "c"}),     # 不是 abnormal 不收
            (N(11, 28), 0, json.dumps({}), "catch-up"), (N(11, 27), 0, json.dumps({"undated": {"balance": "2026-11-27"}}))]     # 4 欄、3 欄舊列
    st = _hns(hea)["load_state"](RunCur(rows))
    want = {"balance_on": D(12, 2), "run_errors": [(N(12, 1, 21, 47), {"revenue": "m"}), (N(11, 30, 23, 56), {"financials": "m2"}),
                                                   (N(11, 30, 22, 44), {"financials": "m1"})],
            "ok_at": {"balance": N(12, 2, 22, 17), "revenue": N(12, 1, 22, 56), "alerts": N(11, 30, 23, 57), "events": N(11, 30, 23, 57)}}
    old = _hns(hea)["load_state"](RunCur([r[:3] for r in rows]))
    return [k for k, v in want.items() if st[k] != v] + ([] if list(st)[-3:] == list(want) and old["run_errors"] == [] else ["欄位"])


def test_state():
    assert check_state() == []


# ─── check（驗收 30～38）─────────────────────────────────────────
def _rep(now, runs, hea=HEA, skip=()):
    """(改後輸出, 回傳碼, 同一份 state 拿掉第 58 輪三個鍵的輸出, 回傳碼)；只看 now 之前完成的紀錄。"""
    ns = _hns(hea)
    st = ns["load_state"](RunCur([r for r in runs if r[0] <= now.replace(tzinfo=None)]))
    days = health.due_days(now, 10, CLOSED)
    rep = lambda s: ns["check_report"](days, t3._full_snapshot(days, skip), now, s, CLOSED, financials=FULL)
    return (*rep(st), *rep({k: v for k, v in st.items() if k not in ("balance_on", "run_errors", "ok_at")}))


def _expect(text0, fails, abnormal):
    lines = text0.split("\n")
    i = next(k for k, s in enumerate(lines) if s.startswith("第 3 季財報")) + 1
    lines[i:i] = fails
    j = next(k for k, s in enumerate(lines) if s.startswith("結果："))
    lines[j] += (f"（另有最近收集 {len(fails)} 項失敗，見上方 ⚠️）" if abnormal else f"（最近收集有 {len(fails)} 項失敗，見上方 ⚠️）") if fails else ""
    return "\n".join(lines)


def check_report(hea=HEA):
    bad, fin = [], "⚠️  最近收集失敗：季報，11/30 22:44、11/30 23:56，訊息：" + MSG[:120] + "；之後還沒有成功紀錄"
    rev = "⚠️  最近收集失敗：月營收，12/01 21:47，訊息：" + MSG[:120] + "；之後已成功（12/01 22:56）"
    for now, fails in ((TM(11, 30, 23, 59), [fin]), (TM(12, 1, 9), [fin]), (TM(12, 1, 23, 10), [rev]), (TM(12, 2, 23), [])):
        t1, rc1, t0, rc0 = _rep(now, RUNS, hea)
        if t1 != _expect(t0, fails, rc0) or rc1 != rc0 or rc0 != 0 or (fails and "\n結果：無異常（最近收集有 1 項失敗，見上方 ⚠️）" not in t1):
            bad.append((now, t1[-400:]))
    t1, rc1, t0, rc0 = _rep(TM(12, 1, 23, 10), RUNS, hea, skip={("prices.TWSE", D(11, 27))})       # 有 ❌：回傳碼 1、👉 仍在最後
    if t1 != _expect(t0, [rev], 1) or rc1 != 1 or rc0 != 1 or not t1.split("\n")[-1].startswith("👉") or "（另有最近收集 1 項失敗，見上方 ⚠️）" not in t1:
        bad.append(("❌", t1[-300:]))
    lines = _hns(hea)["run_fail_lines"]
    edge = {"run_errors": [(N(11, 30), {"alerts": "a"}), (N(11, 29, 23, 59), {"alerts": "b"})], "ok_at": {}}
    if lines(edge, D(11, 30)) != ["⚠️  最近收集失敗：處置／注意股，11/30 00:00，訊息：a；之後還沒有成功紀錄"]:
        bad.append("邊界")
    errs = [(N(12, 1, 22, 30), {"alerts": "a2"}), (N(12, 1, 22), {"chains": "c5"}), (N(12, 1, 21, 47), {"alerts": "a1", "chains": "c4"}),
            (N(12, 1, 20), {"events": "e", "chains": "c3"}), (N(12, 1, 19), {"balance": "b\n2", "industry": "i", "chains": "c2"}), (N(12, 1, 18), {"chains": "c1"})]
    ok_at = {"alerts": N(12, 1, 22), "events": N(12, 1, 21), "balance": N(11, 30, 23)}
    if lines({"run_errors": errs, "ok_at": ok_at}, D(12, 1)) != [
            "⚠️  最近收集失敗：處置／注意股，12/01 21:47、12/01 22:30，訊息：a2；之後還沒有成功紀錄",
            "⚠️  最近收集失敗：除權息事件，12/01 20:00，訊息：e；之後已成功（12/01 21:00）",
            "⚠️  最近收集失敗：資產負債表，12/01 19:00，訊息：b；之後還沒有成功紀錄",
            "⚠️  最近收集失敗：產業別，12/01 19:00，訊息：i",
            "⚠️  最近收集失敗：產業鏈，12/01 18:00、12/01 19:00、12/01 20:00 等 5 次，訊息：c5"]:
        bad.append(("順序、次數、結尾", lines({"run_errors": errs, "ok_at": ok_at}, D(12, 1))))
    return bad


def test_report():
    assert check_report() == []
    days = health.due_days(TM(12, 2, 22), 10, CLOSED)
    st = {"last_run": None, "notices": None}                                       # 舊測試手寫的 state：沒有 run_errors
    assert health.check_report(days, t3._full_snapshot(days), TM(12, 2, 22), st, CLOSED) == \
        health.check_report(days, t3._full_snapshot(days), TM(12, 2, 22), {**st, "run_errors": [], "ok_at": {}}, CLOSED)


# ─── F58-2 休市表（驗收 19～28）──────────────────────────────────
REAL = [(D(1, 1), "official", datetime(2026, 10, 31, 13, 8)), (D(2, 16), "official", datetime(2026, 10, 31, 13, 8)),
        (date(2027, 1, 1), "official", datetime(2026, 12, 2, 22, 15, 20))]


def check_due(tc=TC):
    due = _fn(tradingcal, tc, "calendar_due")
    one = lambda y, f, s="official": [(date(y, 1, 1), s, f)]
    rows = [(REAL, TM(12, 2, 23), False), (REAL, TM(12, 3, 17, 30), False), (REAL, TM(12, 31, 22, 30), False),
            (REAL, TM(1, 2, 22, 14, y=2027), False), (REAL, TM(1, 2, 22, 16, y=2027), True),
            (one(2026, datetime(2026, 12, 20)), TM(1, 4, y=2027), True), ([], TM(12, 2, 23), True), (one(2026, datetime(2026, 12, 1), "adhoc"), TM(12, 2, 23), True),
            (one(2026, datetime(2026, 10, 20)), TM(10, 31, 12), False), (one(2026, datetime(2026, 9, 20)), TM(10, 31, 12), True)]    # 後兩列同 test_iter03
    return [(r[1], r[2]) for r in rows if due(r[0], r[1]) is not r[2]]


class CalCursor(t3.FakeCursor):
    def execute(self, sql, *p):
        if "DELETE FROM market_holidays WHERE source = 'official' AND YEAR" in sql:
            self.w.holidays = [h for h in self.w.holidays if not (h[1] == "official" and h[0].year == p[0])]
            self.result = []
            return self
        return super().execute(sql, *p)


def _upd(rows, years, now, tc=TC, err=None):
    """回傳 (回傳值, 輸出, 請求數, 更新後的 market_holidays)。"""
    w, calls, buf = t3.World(D(10, 30)), [], io.StringIO()
    w.holidays = list(rows)
    data = {"stat": "ok", "fields": ["日期", "名稱", "說明"], "data": [[f"{y}-{md}", "休市", ""] for y in years for md in ("01-01", "02-28")]}
    fn = _fn(tradingcal, tc, "update_calendar")
    req = lambda *a, **k: (calls.append(a), (_ for _ in ()).throw(err) if err else data)[1]
    with mock.patch.dict(fn.__globals__, {"request": req}), mock.patch.object(db, "connect", lambda: t3.FakeConn(w)), \
            mock.patch.object(t3.FakeConn, "cursor", lambda self: CalCursor(self.w)), contextlib.redirect_stdout(buf):
        r = fn(now)
    return r, buf.getvalue(), len(calls), w.holidays


def check_update(tc=TC):
    bad, old = [], [r for r in REAL if r[0].year == 2026]
    cal = "  🗓️  官方休市表：[2027] 年 2 筆\n"
    r, out, n, after = _upd(old, (2027,), TM(12, 2, 23), tc)
    kept = [h for h in after if h[0].year == 2026]
    if (r, n) != (None, 1) or out != cal + "  ℹ️  官方休市表已換成 2027 年，2026 年沿用已存的官方表\n" or kept != old \
            or {d for d in tradingcal.closed_from_rows([h[:2] for h in after]) if d.year == 2026} != \
            {d for d in tradingcal.closed_from_rows([h[:2] for h in old]) if d.year == 2026}:
        bad.append(("ℹ️", r, out, after))
    if _upd([], (2026,), TM(10, 31, 12), tc)[1] != "  🗓️  官方休市表：[2026] 年 2 筆\n":
        bad.append("回應有今年")
    if _upd([], (2027,), TM(12, 2, 23), tc)[1] != cal + "  ⚠️  官方尚未提供 2026 年休市表\n":
        bad.append("沒有已存今年官方列")
    if _upd(old, (2025,), TM(12, 2, 23), tc)[1] != "  🗓️  官方休市表：[2025] 年 2 筆\n  ⚠️  官方尚未提供 2026 年休市表\n":
        bad.append("既沒有今年也沒有下一年")
    if _upd(old, (), TM(12, 2, 23), tc, FetchError("x"))[0] != "官方休市表更新失敗，沿用已存的官方表：x" or \
            _upd([], (), TM(12, 2, 23), tc, FetchError("x"))[0] != "官方休市表更新失敗，改用手寫表：x":
        bad.append("失敗分支")
    if any(_upd(REAL, (2027,), now, tc)[2] for now in (TM(12, 3, 17, 30), TM(12, 31, 22, 30), TM(1, 2, 22, 14, y=2027))):
        bad.append("12/03 起 0 個請求")
    return bad


def test_calendar():
    assert check_due() == [] and check_update() == []
    assert "".join(HEAD) in TC and "官方表只有「今年」" not in TC


HEAD = ["官方表一次只回傳一個年度（queryYear 參數無效）：2026-10-31 實測回傳今年，2026-12-02 實測回傳下一年；\n",
        "今年有官方資料、而且任一年度的官方資料最近一次抓取未超過 30 天時不重抓；\n"]


# ─── 文件、用詞（驗收 41、42）──────────────────────────────────────
DOC = ["。第 58 輪起另列最近一個應有資料的交易日 00:00 以來失敗的收集（處置／注意股、除權息事件、月營收、季報、資產負債表、產業別、產業鏈；"
       "每項一行 ⚠️，含時間、訊息與之後是否已成功；只顯示，不算異常，回傳碼不變），結果行加註失敗項數\n",
       "（`market_holidays`；官方一次只回傳一個年度，1～11 月是當年、12 月起是下一年（2026-12-02 實測）；當年有官方資料、而且最近一次抓取未超過 30 天時不重抓）",
       "python3 tests/test_iter57.py                     # 第 57 輪測試（名詞說明補 6 條）\n"
       "python3 tests/test_iter58.py                     # 第 58 輪測試（資產負債表自動補、休市表新鮮度、check 顯示失敗的收集）\n"]


def check_words(cat=CAT, hea=HEA, tc=TC, readme=README):
    segs = [re.search(r'print\(f"  📑 資產負債表.*?"\)', cat).group(0), re.search(r"^RUN_FAILS = \{.*?\}\n", hea, re.M | re.S).group(0),
            _grab_py(hea, "run_fail_lines"), re.search(r"    note = .*\n", hea).group(0), re.search(r'print\(f"  ℹ️  官方休市表.*?"\)', tc).group(0),
            *[s for s in HEAD if s in tc], *re.findall(r"^- 第 58 輪收集穩健性：.*$", readme, re.M), *[s for s in DOC if s in readme]]
    return [w for s in segs for w in ADVICE if w in s] + ([] if len(segs) == 11 else ["段落數"])


def test_docs_words():
    assert check_words() == []
    assert all(s in README for s in DOC) and README.count("- 第 58 輪收集穩健性：") == 1 and "\n- 第 58 輪（" in ITER


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────
def test_contrast():
    rows = [
        ("拿掉條件 (b) 沒排季報", check_plan, CAT, 'not plan["financials"] and ', ""),
        ("拿掉條件 (c) financials_on", check_plan, CAT, 'state.get("financials_on") != now.date() and state.get("balance_on")', 'state.get("balance_on")'),
        ("拿掉條件 (d) balance_on", check_plan, CAT, 'state.get("balance_on") != now.date() and ', ""),
        ("拿掉條件 (e) 缺口 ≥ 1", check_plan, CAT, "now.date() and bal:", "now.date() and bal is not None:"),
        ("plan_is_empty 不看 balance", check_plan, CAT, ' or plan.get("balance")', ""),
        ("缺口 SQL 數全部損益表", check_gap, HEA, "f.fin_quarter = ? AND NOT EXISTS", "f.fin_quarter = ? OR NOT EXISTS"),
        ("不看表是否存在", check_gap, HEA, "    if not (row and row[0] is not None):\n        return None\n    return cur", "    return cur"),
        ("成功不寫 undated", check_world, CAT, '            undated["balance"] = str(now.date())', "            pass"),
        ("balance 不併入 undated_errors", check_world, CAT, 'for k in ("balance",) if k in errors]', "for k in () if k in errors]"),
        ("changed 不看 balance", check_world, CAT, 'changed = changed or bool(undated.get("balance"))', "changed = changed"),
        ("first_seen 傳 None", check_world, CAT, "collect_balance, y, q, now.date())", "collect_balance, y, q, None)"),
        ("load_state balance_on 取最舊", check_state, HEA, 'if und.get("balance") and state["balance_on"] is None:', 'if und.get("balance"):'),
        ("列入 notices.TWSE", check_state, HEA, '"chains": ("產業鏈", None)}', '"chains": ("產業鏈", None), "notices.TWSE": ("預告", None)}'),
        ("calendar_due 只看今年", check_due, TC, 'if source == "official"]', 'if source == "official" and d.year == now.year]'),
        ("拿掉今年必須有官方列", check_due, TC, "return not this_year or", "return not fetched or"),
        ("ℹ️ 不看已存今年官方列", check_update, TC, "now.year + 1 in years and kept:", "now.year + 1 in years:"),
        ("ℹ️ 寫進 warnings", check_update, TC, '                print(f"  ℹ️  官方休市表', '                return "官方休市表已換成" if 1 else print(f"  ℹ️  官方休市表'),
        ("刪除今年官方列", check_update, TC, "for y in years:", "for y in years | {now.year}:"),
        ("範圍只看最後一筆", check_report, HEA, 'state["run_errors"] if r[0]', 'state["run_errors"][:1] if r[0]'),
        ("範圍提前一天", check_report, HEA, "datetime.combine(last_day, time(0, 0))", "datetime.combine(last_day - timedelta(days=1), time(0, 0))"),
        ("結尾比最舊一次失敗", check_report, HEA, "ok > ts[-1]", "ok > ts[0]"),
        ("失敗行放進 lines", check_report, HEA, 'lines = problem_lines(items, state.get("last_run"))', 'lines = problem_lines(items, state.get("last_run")) + ["❌ " + x for x in fails]'),
        ("結果行沒有加註", check_report, HEA, ") + note)", "))"),
        ("名稱季報改財報", check_report, HEA, '"financials": ("季報", "financials")', '"financials": ("財報", "financials")'),
        ("時間清單新到舊", check_report, HEA, "key=lambda r: r[0])", "key=lambda r: r[0], reverse=True)"),
        ("用詞（清單中的任一詞）", lambda s: check_words(cat=s), CAT, "有損益表、沒有資產負債表的公司 {n:,} 家", f"有損益表、沒有資產負債表的公司 {{n:,}} 家，{sorted(ADVICE)[0]}"),
    ]
    for name, check, src, old, new in rows:
        try:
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
