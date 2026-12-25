"""第 62 輪（不連網、不連資料庫）：check 小補充（F58-延伸a＋c、F59-延伸f）。
F62-1 季報行尾接資產負債表家數與缺口；F62-2 最近收集失敗加「網站匯出」；F62-3 加「資料缺口過大」（catchup 寫 detail["gap"]）；
F62-4 公司基本資料一行。家數查詢用 sqlite 記憶體資料庫執行同一段 SQL；收集流程用 test_iter03 的假世界。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter62.py
"""
import contextlib
import hashlib
import io
import json
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import health, tradingcal  # noqa: E402
from twstock.collectors import catchup  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter58 as T58  # noqa: E402
import test_iter61 as T61  # noqa: E402

D, TM, CLOSED, N, FULL = t3.D, t3.T, t3.CLOSED, T58.N, T58.FULL
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
CAT, HEA, README, ITER = (SRC(p) for p in ("twstock/collectors/catchup.py", "twstock/health.py", "README.md", "docs/iterations/README.md"))
_grab_py, _fn, _mut = T52._grab_py, T52._fn, T52._mut
H = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
WORDS = T61.WORDS | {"保證", "穩賺"}
NAMES = ("balance_gap", "balance_count", "balance_note", "load_state", "run_fail_lines", "profile_state", "profile_line", "check_report")
HASH_PY = {"financials_status": "22d11fd5b75f", "balance_gap": "361d4245735f", "fin_done": "00ef1c424bba", "notices_line": "ffc396103073",
           "problem_lines": "4fb62f7033a6", "suggest": "bb71063f9333"}            # 改前原始碼（第 61 輪套用後）
GAP_LINE = '    detail.update({"gap": [str(gap_hint), str(plan["days"][0])]} if gap_hint else {})      # 第 62 輪 F62-3：check 列資料缺口過大\n'
DOC_LINE = ("    第 62 輪：export_errors = 匯出失敗（abnormal、有新資料、沒有匯出耗時）的完成時間，新到舊；export_ok = 最近一次有匯出耗時的完成時間；"
            "gap_errors = [(完成時間, (缺口起, 補抓迄))]（abnormal 而且 detail 有 gap，新到舊）。\n")
README_TEST = "python3 tests/test_iter62.py                     # 第 62 輪測試（check 季報行資產負債表、網站匯出與資料缺口失敗行、公司基本資料一行）\n"


def _ns(hea=HEA):
    """health 的名稱空間複本：第 62 輪相關函式從（可能改壞的）原始碼執行，互相呼叫時用同一份。"""
    ns = dict(vars(health))
    exec(re.search(r"^RUN_FAILS = \{.*?\}\n", hea, re.M | re.S).group(0), ns)
    for n in NAMES:
        exec(_grab_py(hea, n), ns)
    return ns


def _rep(ns, now, st=None, **kw):
    days = health.due_days(now, 10, CLOSED)
    return ns["check_report"](days, t3._full_snapshot(days, kw.pop("skip", ())), now, st or {"last_run": None}, CLOSED, **kw)


# ─── F62-1 季報行資產負債表（驗收 1～8）──────────────────────────────
def check_count(hea=HEA):
    bc, cur = _ns(hea)["balance_count"], T58.SqlCur(False)
    rows = [("表不存在", bc(cur, 2026, 3) is None and cur.sql == ["SELECT OBJECT_ID('quarterly_balance')"]),
            ("2026Q3 2 家、缺 3", bc(T58.SqlCur(True), 2026, 3) == (2, 3)), ("2026Q2 4 家、缺 0", bc(T58.SqlCur(True), 2026, 2) == (4, 0)),
            ("2025Q3 0 家、缺 1", bc(T58.SqlCur(True), 2025, 3) == (0, 1)),
            ("test_iter03:703", "fin_year, fin_quarter, COUNT" not in _grab_py(hea, "balance_count")),
            ("沿用 balance_gap", "balance_gap(cur, y, q)" in _grab_py(hea, "balance_count") and "NOT EXISTS" not in _grab_py(hea, "balance_count"))]
    return [n for n, good in rows if not good]


INSIDE = "（收集期間內，collect --catch-up 每天會自動補抓）"
OUTSIDE = "（可用 python3 -m twstock history --start {e} --end {e} --only balance --force 重抓）"


def check_note(hea=HEA):
    ns, bad = _ns(hea), []
    fin_of = lambda t: next(s for s in t.split("\n") if s.startswith(("第 3 季財報", "年報", "第 1 季財報", "第 2 季財報")))
    cases = [(TM(12, 4, 0, 8), (1988, 0), FULL, "；資產負債表 1,988 家"),
             (TM(12, 4, 0, 8), (1946, 4), FULL, "；資產負債表 1,946 家，有損益表、沒有資產負債表 4 家" + INSIDE),
             (TM(12, 7, 22), (1965, 1), FULL, "；資產負債表 1,965 家，有損益表、沒有資產負債表 1 家" + OUTSIDE.format(e="2026-09-30")),
             (TM(1, 15, 22, y=2027), (12, 1234), FULL, "；資產負債表 12 家，有損益表、沒有資產負債表 1,234 家" + INSIDE),
             (TM(12, 4, 22), (1000, 0), {(2026, 3): (1000, 10), (2026, 2): (1984, 38)}, "；資產負債表 1,000 家")]     # 最後一例：季報 ❌
    for now, bal, fin, sfx in cases:
        t1, rc1 = _rep(ns, now, financials=fin, balance=bal)
        t0, rc0 = _rep(ns, now, financials=fin)
        f0 = fin_of(t0)
        want = f0.replace("，❌ 異常", sfx + "，❌ 異常") if f0.endswith("，❌ 異常") else f0 + sfx
        if fin_of(t1) != want or t1 != t0.replace(f0, want, 1) or rc1 != rc0:
            bad.append((now, fin_of(t1)))
    t1, rc1 = _rep(ns, TM(12, 4, 22), financials={(2026, 3): (1000, 10), (2026, 2): (1984, 38)}, balance=(1000, 3))
    if rc1 != 1 or "\n❌ 第 3 季財報 2026Q3：已收 1,000 家（前一季 1,984 家的 50%），金融業 10／38 家，最後一次收集季報 尚無紀錄：已過申報截止日" not in t1 \
            or "家，最後一次收集季報 尚無紀錄；資產負債表 1,000 家，有損益表、沒有資產負債表 3 家" + INSIDE + "，❌ 異常\n" not in t1:
        bad.append("❌ 時後綴位置")
    note = ns["balance_note"]
    for d, e in ((date(2026, 6, 10), "2026-03-31"), (date(2026, 9, 10), "2026-06-30"), (date(2026, 12, 7), "2026-09-30"), (date(2027, 4, 10), "2026-12-31")):
        if note((5, 2), d) != "；資產負債表 5 家，有損益表、沒有資產負債表 2 家" + OUTSIDE.format(e=e):
            bad.append(("季底", d, note((5, 2), d)))
    if "年報 2026Q4" not in _rep(ns, TM(1, 15, 22, y=2027), financials=FULL)[0] or "第 3 季財報 2026Q3" not in _rep(ns, TM(12, 7, 22), financials=FULL)[0]:
        bad.append("季別")
    if _rep(ns, TM(12, 4, 0, 8), balance=(1988, 3)) != _rep(ns, TM(12, 4, 0, 8)) or note(None, date(2026, 12, 4)) != "":
        bad.append("沒有季報行或 balance=None")
    return bad


def test_balance():
    assert check_count() == [] and check_note() == []
    assert {n: H(_grab_py(HEA, n)) for n in HASH_PY} == HASH_PY                   # financials_status 等一字不改
    assert "SELECT COUNT(*) FROM quarterly_balance WHERE fin_year = ? AND fin_quarter = ?" in _grab_py(HEA, "balance_count")


# ─── F62-2、F62-3 load_state（驗收 9、10、15、19、36、37）────────────────
R = lambda t, nd=1, oc="ok", ex=1.0, d=None: (t, nd, json.dumps(d or {}), "catch-up", oc, ex)
GAP = {"gap": ["2026-10-05", "2026-11-19"]}
ROWS = [R(N(12, 3, 23, 5), ex=31.7), R(N(12, 3, 22, 28), oc="abnormal", ex=None), R(N(12, 3, 21), oc="abnormal", ex=2.0),
        R(N(12, 3, 20), ex=None), R(N(12, 3, 19), nd=0, oc="abnormal", ex=None), R(N(12, 3, 18), d={"gap": ["2026-09-01", "2026-09-30"]}),
        R(N(12, 2, 22), oc="abnormal", ex=None, d={**GAP, "errors": {"revenue": "m"}}), R(N(12, 2, 21, 30), ex=5.0),
        (N(11, 28), 0, json.dumps({}), "catch-up"), (N(11, 27), 1, json.dumps({"gap": ["2026-01-01", "2026-01-02"]}))]     # 4 欄、3 欄舊列


def _old_load_state(hea):
    """同一份原始碼拿掉第 62 輪的程式（改前），比對既有鍵的取值。"""
    s = _grab_py(hea, "load_state")
    s = re.sub(r"\n    state\[\"export_errors\"\].*", "", s)
    s = re.sub(r"(setdefault\(k, finished\)\n).*?(\n    return state)", r"\1\2", s, flags=re.S)
    ns = dict(vars(health))
    exec(s, ns)
    return ns["load_state"]


def check_state(hea=HEA):
    ls = _ns(hea)["load_state"]
    st, old = ls(T58.RunCur(ROWS)), _old_load_state(hea)(T58.RunCur(ROWS))
    want = {"export_errors": [N(12, 3, 22, 28), N(12, 2, 22)], "export_ok": N(12, 3, 23, 5), "gap_errors": [(N(12, 2, 22), ("2026-10-05", "2026-11-19"))]}
    bad = [k for k, v in want.items() if st.get(k) != v]
    bad += [] if list(st)[-6:] == [*want, "balance_on", "run_errors", "ok_at"] else ["位置"]
    bad += [] if {k: v for k, v in st.items() if k not in want} == old and old["export_failed"] is False else ["既有鍵"]
    short = ls(T58.RunCur([r[:4] for r in ROWS[:3]] + [r[:3] for r in ROWS]))
    bad += [] if (short["export_errors"], short["export_ok"], short["gap_errors"]) == ([], None, []) else ["舊列"]
    return bad


def test_state():
    assert check_state() == []
    st = health.load_state(T58.RunCur([]))
    assert list(st)[-3:] == ["balance_on", "run_errors", "ok_at"] and (st["export_errors"], st["export_ok"], st["gap_errors"]) == ([], None, [])


# ─── 失敗行（驗收 11～14、20、21、32～35）────────────────────────────
EX = "⚠️  最近收集失敗：網站匯出，"
GP = "⚠️  最近收集失敗：資料缺口過大，"
NOT_YET = "；之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）"
S0 = {"run_errors": [], "ok_at": {}, "export_errors": [], "export_ok": None, "gap_errors": []}


def check_lines(hea=HEA):
    f, bad = _ns(hea)["run_fail_lines"], []
    one = [N(12, 3, 22, 28)]
    rows = [({"export_errors": one, "export_ok": N(12, 3, 23, 5)}, [EX + "12/03 22:28；之後已成功（12/03 23:05）"]),
            ({"export_errors": one, "export_ok": N(12, 3, 22, 28)}, [EX + "12/03 22:28" + NOT_YET]),
            ({"export_errors": one, "export_ok": N(12, 3, 21)}, [EX + "12/03 22:28" + NOT_YET]),
            ({"export_errors": one}, [EX + "12/03 22:28" + NOT_YET]),
            ({"export_errors": [N(12, 3, 23), N(12, 3, 22), N(12, 3, 21), N(12, 3, 20)], "export_ok": N(12, 3, 22, 30)},
             [EX + "12/03 20:00、12/03 21:00、12/03 22:00 等 4 次" + NOT_YET]),
            ({"export_errors": [N(12, 3), N(12, 2, 23, 59)]}, [EX + "12/03 00:00" + NOT_YET]),                   # 邊界
            ({"export_errors": [N(12, 2, 23, 59)], "gap_errors": [(N(12, 2, 23, 59), ("a", "b"))]}, []),
            ({"gap_errors": [(N(12, 3, 22, 28), ("2026-10-05", "2026-11-19")), (N(12, 3, 9), ("2026-09-01", "2026-11-18"))]},
             [GP + "12/03 09:00、12/03 22:28，缺口從 2026-10-05 起；請補抓：先執行 python3 -m twstock history --start 2026-10-05，再執行 python3 -m twstock collect --catch-up --days 30，最後執行 python3 -m twstock export（30 個交易日以前的其他資料要在匯出前另外補：python3 -m twstock history --start 2026-10-05 --only amount tpex_index sbl qfii dt holdings、python3 -m twstock futures --start 2026-10-05）"]),
            ({"run_errors": [(N(12, 3, 22, 28), {"revenue": "m"})], "ok_at": {"revenue": N(12, 3, 23)}, "export_errors": one,
              "export_ok": N(12, 3, 23), "gap_errors": [(N(12, 3, 22, 28), ("2026-10-05", "2026-11-19"))]},
             ["⚠️  最近收集失敗：月營收，12/03 22:28，訊息：m；之後已成功（12/03 23:00）", EX + "12/03 22:28；之後已成功（12/03 23:00）",
              GP + "12/03 22:28，缺口從 2026-10-05 起；請補抓：先執行 python3 -m twstock history --start 2026-10-05，再執行 python3 -m twstock collect --catch-up --days 30，最後執行 python3 -m twstock export（30 個交易日以前的其他資料要在匯出前另外補：python3 -m twstock history --start 2026-10-05 --only amount tpex_index sbl qfii dt holdings、python3 -m twstock futures --start 2026-10-05）"]),
            ({"run_errors": [(N(12, 3, 22), {"alerts": "a"})]}, ["⚠️  最近收集失敗：處置／注意股，12/03 22:00，訊息：a；之後還沒有成功紀錄"])]
    for st, want in rows:
        got = f({**S0, **st}, D(12, 3))
        if got != want:
            bad.append(got)
    if f({"run_errors": [(N(12, 3, 22), {"alerts": "a"})], "ok_at": {}}, D(12, 3)) != rows[-1][1]:
        bad.append("沒有新鍵")
    return bad


def check_result(hea=HEA):
    ns, bad = _ns(hea), []
    st = {"last_run": None, "notices": None, **S0, "export_errors": [N(12, 3, 22, 28)], "gap_errors": [(N(12, 3, 22, 28), ("2026-10-05", "2026-11-19"))]}
    fails = ns["run_fail_lines"](st, D(12, 3))
    for skip, rc in (((), 0), ({("prices.TWSE", D(12, 1))}, 1)):
        t1, rc1 = _rep(ns, TM(12, 3, 23, 10), st, financials=FULL, skip=skip)
        t0, rc0 = _rep(ns, TM(12, 3, 23, 10), {"last_run": None, "notices": None}, financials=FULL, skip=skip)
        if len(fails) != 2 or t1 != T58._expect(t0, fails, rc0) or rc1 != rc0 or rc1 != rc or (rc and not t1.split("\n")[-1].startswith("👉")):
            bad.append((skip, t1[-300:]))
    if "\n結果：無異常（最近收集有 2 項失敗，見上方 ⚠️）" not in _rep(ns, TM(12, 3, 23, 10), st, financials=FULL)[0]:
        bad.append("k")
    return bad


def test_lines():
    assert check_lines() == [] and check_result() == []
    for now, _ in ((TM(11, 30, 23, 59), 0), (TM(12, 1, 23, 10), 0)):                 # test_iter58 的 RUNS（都有匯出耗時）不多任何一行
        assert T58._rep(now, T58.RUNS, HEA)[0].count("最近收集失敗：") == T58._rep(now, T58.RUNS, HEA)[0].count("，訊息：")


# ─── F62-3 catchup 寫 detail["gap"]（驗收 17、18、22）──────────────────
def _run(w, now, cat, days=10, date_=None):
    buf = io.StringIO()
    with t3.env(w), contextlib.ExitStack() as es, contextlib.redirect_stdout(buf):
        es.enter_context(mock.patch.object(catchup, "_run_locked", _fn(catchup, cat, "_run_locked")))
        rc = catchup.run(days=days, date_=date_, now=now, notify=True)
    return rc, buf.getvalue(), list(w.requests), json.loads(w.runs[-1][2])


def _gap_world():
    w = t3.World(D(10, 2))
    for d in tradingcal.trading_days(D(10, 5), D(11, 2), CLOSED):
        w.publish(d)
    return w


def check_world(cat=CAT):
    bad, pre = [], cat.replace(GAP_LINE, "")
    (rc, out, req, d), (rc0, out0, req0, d0) = (_run(_gap_world(), TM(11, 2, 18), c, days=3) for c in (cat, pre))
    m = re.search(r"❌ 資料缺口超過 3 個交易日。請補抓：python3 -m twstock collect --catch-up --days 23\n", out)      # 第 183 輪：10/05～11/02 共 18 個交易日，多 5 天
    if not m or d["gap"][0] != "2026-10-05" or (rc, out, req) != (rc0, out0, req0) \
            or {k: v for k, v in d.items() if k != "gap"} != d0 or rc != 1:
        bad.append(("缺口", d.get("gap"), m and m.group()))
    ws = (t3.World(D(10, 30)), t3.World(D(10, 30)))
    for w in ws:
        w.publish(D(11, 2))
    one, zero = (_run(w, TM(11, 2, 17, 30), c) for w, c in zip(ws, (cat, pre)))
    if "gap" in one[3] or one != zero:                                              # 沒有缺口：detail 與改前完全相同
        bad.append("沒有缺口")
    if "gap" in _run(_gap_world(), TM(11, 2, 18), cat, date_=D(11, 2))[3]:
        bad.append("collect --date")
    return bad


def test_world():
    assert check_world() == []
    assert CAT.count(GAP_LINE) == 1 and CAT.count("第 62 輪") == 1
    for s in ('    undated_errors = [k for k in errors if k in ("alerts", "events", "revenue", "financials", "industry", "chains")]\n',
              '    undated_errors += [k for k in ("balance",) if k in errors]      # 第 58 輪 D302：單獨補抓失敗算異常\n',
              "    if calendar_warning:\n        detail[\"warnings\"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors\n" + GAP_LINE):
        assert CAT.count(s) == 1, s


# ─── F62-4 公司基本資料（驗收 23～31）─────────────────────────────────
class ProfCur:
    def __init__(self, exists, rows=()):
        self.exists, self.sql, self.r = exists, [], []
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("CREATE TABLE company_profile (code TEXT, market TEXT, out_date TEXT);")
        self.db.executemany("INSERT INTO company_profile VALUES (?, ?, ?)", rows)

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

    def fetchall(self):
        return self.r


TW, TP = ("TWSE", D(12, 2), 1098), ("TPEx", D(12, 3), 900)
HEAD = "公司基本資料："


def check_profile(hea=HEA):
    ns, bad = _ns(hea), []
    ps, pl = ns["profile_state"], ns["profile_line"]
    cur = ProfCur(False)
    rows = [("c%d" % i, "TWSE", "2026-12-02") for i in range(3)] + [("o1", "TWSE", "2026-11-20"), ("p1", "TPEx", "2026-12-03")]
    if ps(cur) != (False, []) or len(cur.sql) != 1 or sorted(ps(ProfCur(True, rows))[1]) != \
            [("TPEx", "2026-12-03", 1), ("TWSE", "2026-11-20", 1), ("TWSE", "2026-12-02", 3)] or ps(ProfCur(True)) != (True, []):
        bad.append("profile_state")
    line = lambda rows, last=D(12, 3), ok=True: pl((ok, rows), last, CLOSED)
    cases = [(line([TW, TP]), "上市 1,098 家（出表 12/02）、上櫃 900 家（出表 12/03）"),
             (line([("TWSE", D(12, 1), 1098), TP]), "上市 1,098 家（出表 12/01）、上櫃 900 家（出表 12/03）"),                   # 2 個交易日
             (line([("TWSE", D(11, 30), 1098), TP]), "上市 1,098 家（出表 11/30，⚠️ 已 3 個交易日沒有更新）、上櫃 900 家（出表 12/03）"),
             (line([("TWSE", D(11, 28), 1098), TP]), "上市 1,098 家（出表 11/28，⚠️ 已 4 個交易日沒有更新）、上櫃 900 家（出表 12/03）"),   # 週六出表
             (line([("TWSE", D(11, 27), 1098), TP]), "上市 1,098 家（出表 11/27，⚠️ 已 4 個交易日沒有更新）、上櫃 900 家（出表 12/03）"),
             (line([("TWSE", D(12, 4), 5), ("TPEx", D(12, 4), 6)], D(12, 9)),
              "上市 5 家（出表 12/04，⚠️ 已 3 個交易日沒有更新）、上櫃 6 家（出表 12/04，⚠️ 已 3 個交易日沒有更新）"),        # 週五 → 下週三
             (line([("TWSE", D(12, 4), 5), TP]), "上市 5 家（出表 12/04）、上櫃 900 家（出表 12/03）"),                          # 晚於 days[-1]
             (line([TW, TP, ("TPEx", D(11, 20), 2), ("TWSE", D(10, 1), 1)]), "上市 1,098 家（出表 12/02）、上櫃 900 家（出表 12/03）；另 3 家不在最新官方表（保留最後一份）"),
             (line([("TPEx", D(11, 20), 1500), ("TPEx", D(12, 3), 900)]), "上市 尚無資料、上櫃 900 家（出表 12/03）；另 1,500 家不在最新官方表（保留最後一份）"),
             (line([TW]), "上市 1,098 家（出表 12/02）、上櫃 尚無資料"), (line([]), "尚無資料"),
             (line([], ok=False), "尚未建立資料表，請執行一次 python3 -m twstock setup-db")]
    bad += [(got, want) for got, want in cases if got != HEAD + want]
    return bad


def check_place(hea=HEA):
    ns, bad, now = _ns(hea), [], TM(12, 4, 0, 8)
    dt = (True, {"TWSE": {D(12, 3): (0, D(12, 3), 1252)}, "TPEx": {D(12, 3): (0, D(12, 3), 860)}})
    rev = {(2026, 11): 98, (2026, 10): 1972}
    for kw in ({"dt": dt}, {}):
        prof = (True, [("TWSE", D(11, 27), 1098), TP])                              # 有 ⚠️ 也只顯示
        t1, rc1 = _rep(ns, now, revenue=rev, financials=FULL, profile=prof, **kw)
        t0, rc0 = _rep(ns, now, revenue=rev, financials=FULL, **kw)
        ls, l0 = t1.split("\n"), t0.split("\n")
        i = next(k for k, s in enumerate(ls) if s.startswith(HEAD))
        if ls[i + 1].split(" ")[0] != "月營收" or ls[:i] + ls[i + 1:] != l0 or rc1 != rc0 != 0 or not ls[-1].startswith("結果：無異常") \
                or (kw and not ls[i - 1].startswith("當沖最新：")):
            bad.append((kw.keys(), ls[i - 1:i + 2]))
    if _rep(ns, now, financials=FULL, profile=None) != _rep(ns, now, financials=FULL):
        bad.append("profile=None")
    return bad


def check_run_check(hea=HEA):
    """第 3 輪假世界：OBJECT_ID 都回 None → 季報行不加字、公司基本資料寫「尚未建立資料表」，回傳 0、不寫資料庫。"""
    w = t3.World(D(10, 30))
    runs, buf = list(w.runs), io.StringIO()
    with t3.env(w), mock.patch.object(health, "load_snapshot", w.snapshot), contextlib.redirect_stdout(buf):
        ns = _ns(hea)
        exec(_grab_py(hea, "run_check"), ns)
        rc = ns["run_check"](20, TM(10, 31, 12))
    out = buf.getvalue()
    ok = rc == 0 and HEAD + "尚未建立資料表，請執行一次 python3 -m twstock setup-db\n" in out and "資產負債表" not in out \
        and w.requests == [] and w.merges == [] and w.runs == runs and "❌" not in out
    return [] if ok else [out[-500:]]


def test_profile():
    assert check_profile() == [] and check_place() == [] and check_run_check() == []


# ─── 文件、用詞（驗收 41、42）─────────────────────────────────────────
def _segs(hea=HEA, cat=CAT, readme=README, it=ITER):
    news = [_grab_py(hea, n) for n in ("balance_count", "balance_note", "profile_state", "profile_line")]
    news += [ln for ln in hea.split("\n") if "第 62 輪" in ln] + re.findall(r'⚠️  最近收集失敗：(?:網站匯出|資料缺口過大).*', hea)
    news += [ln for ln in cat.split("\n") if "第 62 輪" in ln]
    news += re.findall(r"^- 第 62 輪 check 小補充：.*$", readme, re.M) + re.findall(r"^- 第 62 輪（.*$", it, re.M)
    return news + [README_TEST] if README_TEST in readme else news


def check_words(hea=HEA, cat=CAT):
    segs = _segs(hea, cat)
    return [w for s in segs for w in WORDS if w in s] + ([] if len(segs) == 23 else ["段落數"])


def test_docs_words():
    assert check_words() == []
    assert HEA.count(DOC_LINE) == 1 and HEA.index(DOC_LINE) > HEA.index("    ok_at = {RUN_FAILS 的鍵: 最近一次成功的完成時間}。\n")
    assert README.count(README_TEST) == 1 and README.index(README_TEST) == README.index("\n", README.index("python3 tests/test_iter61.py")) + 1
    lines = README.split("\n")
    i = next(k for k, s in enumerate(lines) if s.startswith("- 第 61 輪當沖比率走勢："))
    assert lines[i + 1].startswith("- 第 62 輪 check 小補充：（1）季報那一行行尾接本季資產負債表家數") and README.count("- 第 62 輪 check 小補充：") == 1
    assert all(s in README for s in T58.DOC) and "\n- 第 62 輪（2026-12-03 使用者選 check 小補充：F58-延伸a＋c、F59-延伸f，五角色）。" in ITER
    it = ITER.split("\n")
    assert it[next(k for k, s in enumerate(it) if s.startswith("- 第 61 輪（")) + 1].startswith("- 第 62 輪（")
    for s in ('"chains": ("產業鏈", None)}', 'state["run_errors"] if r[0]', "datetime.combine(last_day, time(0, 0))", "ok > ts[-1]",
              "key=lambda r: r[0])", 'lines = problem_lines(items, state.get("last_run"))', ") + note)", '"financials": ("季報", "financials")'):
        assert HEA.count(s) == 1, s                                                 # 第 58 輪反證錨點只有原本 1 處
    assert len(re.findall(r"^    note = ", HEA, re.M)) == 1


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────
def _swap(src, a, b):
    assert src.count(a) == 1 and src.count(b) == 1, (a, b)
    return src.replace(a, "\0").replace(b, a).replace("\0", b)


EXB = re.search(r"    if ex:\n.*?\n(?=    gp = )", HEA, re.S).group(0)
GPB = re.search(r"    gp = .*?\n(?=    return out)", HEA, re.S).group(0)
INIT = '    state["export_errors"], state["export_ok"], state["gap_errors"] = [], None, []      # 第 62 輪 F62-2、F62-3\n'
OLD58 = '    state["balance_on"], state["run_errors"], state["ok_at"] = None, [], {}      # 第 58 輪\n'
PROF = "    if profile is not None:\n        out.append(profile_line(profile, days[-1], closed))"


def test_contrast():
    sfx = 'fin[1] + balance_note(balance, now.date()) + ("，❌ 異常" if fin[0] == ABNORMAL else "")'
    rows = [
        ("後綴放到 ❌ 之後", check_note, HEA, sfx, 'fin[1] + ("，❌ 異常" if fin[0] == ABNORMAL else "") + balance_note(balance, now.date())'),
        ("缺口改數全部損益表", check_count, HEA, "g = balance_gap(cur, y, q)",
         'g = balance_gap(cur, y, q) and cur.execute("SELECT COUNT(*) FROM quarterly_financials WHERE fin_year = ? AND fin_quarter = ?", y, q).fetchone()[0]'),
        ("窗口內外對調", check_note, HEA, "補抓\" if inside else", "補抓\" if not inside else"),
        ("Q4 季底寫成次年", check_note, HEA, "end = date(y, 3 * q,", "end = date(y + (q == 4), 3 * q,"),
        ("家數查詢不看表是否存在", check_count, HEA, "return None if g is None else (", "return ("),
        ("問題清單也接後綴", check_note, HEA, 'lines.append(f"❌ {fin[1]}：', 'lines.append(f"❌ {fin[1]}{balance_note(balance, now.date())}：'),
        ("匯出失敗不看 new_data", check_state, HEA, "len(extra) > 2 and new_data and", "len(extra) > 2 and"),
        ("匯出失敗不看匯出耗時", check_state, HEA, "extra[1] == ABNORMAL and extra[2] is None:      # 第 62 輪", "extra[1] == ABNORMAL:      # 第 62 輪"),
        ("export_ok 取最舊", check_state, HEA, 'and state["export_ok"] is None:', ":"),
        ("結尾比最舊一次失敗", check_lines, HEA, "eok > ex[-1]", "eok > ex[0]"),
        ("新行放進 lines", check_result, HEA, 'lines = problem_lines(items, state.get("last_run"))',
         'lines = problem_lines(items, state.get("last_run")) + ["❌ " + x for x in fails if "網站匯出" in x]'),
        ("{k} 不含新行", check_result, HEA, "（最近收集有 {len(fails)} 項", '（最近收集有 {len([x for x in fails if "訊息：" in x])} 項'),
        ("catchup 不寫 gap", check_world, CAT, GAP_LINE, GAP_LINE.replace('{"gap": [str(gap_hint), str(plan["days"][0])]} if gap_hint else {}', "{}")),
        ("gap 起訖對調", check_world, CAT, '[str(gap_hint), str(plan["days"][0])]', '[str(plan["days"][0]), str(gap_hint)]'),
        ("load_state 收 ok 的缺口", check_state, HEA, 'extra[1] == ABNORMAL and d.get("gap")', 'd.get("gap")'),
        ("起訖取最舊一次", check_lines, HEA, "a, b = gp[-1][1]", "a, b = gp[0][1]"),
        ("家數數全部列", check_profile, HEA, "top = {mk: max((d, n) for m, d, n in rows if m == mk)",
         "top = {mk: (max(d for m, d, n in rows if m == mk), sum(n for m, d, n in rows if m == mk))"),
        ("⚠️ 門檻改成 2", check_profile, HEA, '沒有更新）" if lag >= 3 else "）")\n    k = ', '沒有更新）" if lag >= 2 else "）")\n    k = '),
        ("lag 從出表當天算", check_profile, HEA, "trading_days(d + timedelta(days=1), last_day", "trading_days(d, last_day"),
        ("表不存在時照查", check_profile, HEA, "        return False, []\n    return True, cur", "        pass\n    return True, cur"),
    ]
    muts = [("缺口行放在網站匯出之前", check_lines, _swap(HEA, EXB, GPB)),
            ("新鍵放到第 58 輪三鍵之後", check_state, HEA.replace(INIT + OLD58, OLD58 + INIT)),
            ("公司基本資料放到季報之後", check_place, HEA.replace(PROF + "\n", "").replace("    fails = run_fail_lines", PROF + "\n    fails = run_fail_lines")),
            ("用詞（清單中的任一詞）", check_words, HEA.replace("公司基本資料：尚無資料", "公司基本資料：尚無資料" + sorted(WORDS)[0]))]
    muts = [(n, c, _mut(s, o, x)) for n, c, s, o, x in rows] + muts
    for name, check, bad_src in muts:
        assert bad_src != (CAT if check is check_world else HEA), name
        try:
            ok = check(bad_src) == []
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
