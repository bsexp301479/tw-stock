"""第 69 輪（不連網、不連資料庫）：check 小補充（F62-延伸a、b；QA62-01）。
F69-1 匯出失敗訊息存進 detail.export_error（health.err_line、finish_run 的 detail 參數），check 網站匯出行加「訊息：」；
F69-2 公司基本資料寫入結果存進 detail.undated.profile（profile.RESULT），check 加「最後寫入成功」與「公司基本資料寫入」失敗行；
F69-3 補第 62 輪 QA 的 5 個測試缺口。收集流程用 test_iter03 的假世界，寫入用 test_iter59 的假連線。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter69.py
"""
import contextlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import db, export, health  # noqa: E402
from twstock.collectors import catchup, profile  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter58 as T58  # noqa: E402
import test_iter59 as T59  # noqa: E402
import test_iter62 as T62  # noqa: E402

D, TM, CLOSED, N, FULL, R = t3.D, t3.T, t3.CLOSED, T58.N, T58.FULL, T62.R
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
HEA, CAT, PRO, IND, EXP, README, ITER, DBL, T24 = (SRC(p) for p in (
    "twstock/health.py", "twstock/collectors/catchup.py", "twstock/collectors/profile.py", "twstock/collectors/industry.py", "twstock/export.py",
    "README.md", "docs/iterations/README.md", "docs/dblayout.md", "tests/test_iter24.py"))
_grab_py, _fns, _mut, WORDS = T52._grab_py, T52._fns, T52._mut, T62.WORDS
SQL_DET, SQL_RES = "UPDATE collect_runs SET detail = ? WHERE run_id = ?", "UPDATE collect_runs SET outcome = ?, export_seconds = ? WHERE run_id = ?"
NEW = ["export_msgs", "profile_ok", "profile_errors"]
DOC_LINE = ("    第 69 輪：export_msgs = {完成時間: detail.export_error}；profile_ok = 最近一次公司基本資料寫入成功的完成時間；"
            "profile_errors = [(完成時間, 訊息)]（新到舊）。\n")
README_TEST = "python3 tests/test_iter69.py                     # 第 69 輪測試（check 匯出失敗訊息、公司基本資料寫入結果）\n"
DBL_ROW = "| 9 | `detail` | NVARCHAR(MAX) |  |  | JSON：written / items / errors / undated（含 profile）/ warnings / gap / export_error |"


def _ns(hea=HEA):
    """health 名稱空間複本：第 62 輪的函式加上 SECRET、err_line、finish_run，都從（可能改壞的）原始碼執行。"""
    ns = T62._ns(hea)
    exec(re.search(r"^SECRET = .*\n", hea, re.M).group(0), ns)
    for n in ("err_line", "finish_run"):
        exec(_grab_py(hea, n), ns)
    return ns


# ─── A. err_line（驗收 1～5）──────────────────────────────────────────
PW = "hunter22"
CONN = "連線失敗 DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost,1433;UID=sa;PWD="
LOGIN = "[28000] Login failed for user 'sa'. (18456)"
CASES = [(PW, OSError("磁碟已滿"), "磁碟已滿"), (PW, OSError(28, "No space left on device"), "[Errno 28] No space left on device"),
         (PW, Exception(), "Exception"), (PW, KeyError(), "KeyError"), (PW, KeyError("code"), "'code'"), (PW, SystemExit(1), "1"),
         (PW, SystemExit("❌ 資料庫沒有同時具備成交與法人資料的交易日"), "❌ 資料庫沒有同時具備成交與法人資料的交易日"),
         (PW, Exception(CONN + PW + ";\n第二行"), CONN.replace("UID=sa", "UID=***") + "***;"), (PW, Exception("Password = hunter22 ;"), "Password=*** ;"),
         (PW, Exception("user id=sa;pwd=x"), "user id=***;pwd=***"), (PW, Exception("PWD='hunter22'"), "PWD=***'***'"),
         (PW, Exception("token hunter22 here"), "token *** here"), ("abc", Exception("token abc1 here"), "token abc1 here"),
         ("", Exception("token abcd here"), "token abcd here"), (PW, Exception("uuid=abc; userid=abc"), "uuid=abc; userid=abc"),
         (PW, Exception(LOGIN), LOGIN), (PW, Exception("  \n第二行"), "第二行"), (PW, Exception("第一行\n第二行"), "第一行"),
         (PW, Exception("字" * 300), "字" * 120), (PW, Exception("x" * 113 + "PWD=hunter22"), "x" * 113 + "PWD=***"),
         ("ab cd ef", Exception("PWD=ab cd ef;"), "PWD=***;"), ("ab'cdef", Exception("PWD=ab'cdef;"), "PWD=***;"),    # D448
         (PW, Exception("x" * 114 + " hunter22"), "x" * 114 + " ***")]


def check_err(hea=HEA):
    f, bad = _ns(hea)["err_line"], []
    for pw, e, want in CASES:
        with mock.patch.dict(health.DB_CONFIG, {"password": pw}):
            got = f(e)
        if got != want or "\n" in got or not 0 < len(got) <= 120:
            bad.append((repr(e)[:40], got))
    return bad


def test_err_line():
    assert check_err() == [] and len(CASES) == 23 and [len(w) for _, _, w in CASES][7:9] == [82, 14]
    assert health.SECRET.pattern == r"(?i)\b(pwd|password|uid|user id)\s*=\s*[^;'\"\s]*"
    src = _grab_py(HEA, "err_line")
    assert "print" not in src and "open(" not in src and "global" not in src and HEA.count('DB_CONFIG.get("password")') == 1
    with mock.patch.dict(health.DB_CONFIG, {"password": PW}):
        assert "hun" not in health.err_line(CASES[19][1]) and len(CASES[19][1].args[0]) == 125 and "hun" not in health.err_line(CASES[-1][1])    # 先截再遮會留下 PWD=hun


# ─── B. finish_run 與匯出失敗流程（驗收 6～14）──────────────────────────
class RecCur:
    def __init__(self):
        self.sql = []

    def execute(self, sql, *p):
        self.sql.append((sql, p))
        return self


def check_finish(hea=HEA):
    f, bad = _ns(hea)["finish_run"], []
    a, b = RecCur(), RecCur()
    f(a, 7, "abnormal", None)
    f(b, 7, "abnormal", None, {"a": 1, "export_error": "磁碟已滿"})
    if a.sql != [(SQL_RES, ("abnormal", None, 7))]:
        bad.append(("detail=None", a.sql))
    if b.sql != [(SQL_DET, ('{"a": 1, "export_error": "磁碟已滿"}', 7)), (SQL_RES, ("abnormal", None, 7))]:
        bad.append(("detail", b.sql))
    return bad + [s for s, _ in a.sql + b.sql if "finished_at" in s]


def _world(w, now, cat=CAT, hea=HEA, boom=None, industry=None):
    """假世界跑 catch-up：_run_locked、execute_plan 用 cat；health 的 err_line、finish_run 用 hea。回傳 (rc, 輸出, write_run 的 detail, 之後的 UPDATE)。"""
    ns, buf, n0 = _ns(hea), io.StringIO(), len(w.run_updates)
    ind = industry or catchup.update_industry
    with t3.env(w), mock.patch.object(catchup, "update_industry", ind), contextlib.ExitStack() as es, contextlib.redirect_stdout(buf):
        run_locked, _ = _fns(catchup, cat, ("_run_locked", "execute_plan"))
        es.enter_context(mock.patch.object(catchup, "_run_locked", run_locked))
        for k in ("err_line", "finish_run"):
            es.enter_context(mock.patch.object(health, k, ns[k]))
        if boom:
            es.enter_context(mock.patch.object(export, "export_all", mock.Mock(side_effect=boom)))
        rc = catchup.run(now=now, notify=False)
    return rc, buf.getvalue(), json.loads(w.runs[-1][2]), w.run_updates[n0:]


def _fresh(publish=True):
    w = t3.World(D(10, 30))
    if publish:
        w.publish(D(11, 2))
    return w


def check_export(cat=CAT, hea=HEA):
    bad, now = [], TM(11, 2, 18)
    rc, out, d, up = _world(_fresh(), now, cat, hea, OSError("磁碟已滿"))
    if rc != 1 or "  ❌ 匯出失敗：磁碟已滿\n" not in out or len(up) != 2 or up[-1] != ("abnormal", None, 2) \
            or up[0][1] != 2 or json.loads(up[0][0]) != {**d, "export_error": "磁碟已滿"}:
        bad.append(("磁碟已滿", up))
    for e, want in ((SystemExit("❌ 沒有交易日\n第二行"), "❌ 沒有交易日"), (KeyError(), "KeyError")):
        up = _world(_fresh(), now, cat, hea, e)[3]
        if len(up) != 2 or json.loads(up[0][0]).get("export_error") != want:
            bad.append((want, up))
    with mock.patch.dict(health.DB_CONFIG, {"password": PW}):
        rc, out, d, up = _world(_fresh(), now, cat, hea, Exception(CONN + PW + ";"))
    if len(up) != 2 or json.loads(up[0][0])["export_error"] != CASES[7][2] or PW in up[0][0] or f"  ❌ 匯出失敗：{CONN}{PW};\n" not in out:
        bad.append(("遮罩", up))
    rc, out, d, up = _world(_fresh(), now, cat, hea)
    if rc != 0 or up != [("ok", 1.0, 2)] or "export_error" in d:
        bad.append(("匯出成功", up))
    if _world(_fresh(False), now, cat, hea)[3] != []:
        bad.append("沒有匯出")
    return bad


def test_export():
    assert check_finish() == [] and check_export() == []
    calls = [ln for ln in CAT.split("\n") if "health.finish_run(" in ln]
    assert len(calls) == 1 and calls[0].strip() == "health.finish_run(conn.cursor(), run_id, result, export_seconds, detail if export_failed else None)"


# ─── C. 公司基本資料寫入結果（驗收 15～21）──────────────────────────────
def check_result(pro=PRO):
    bad = []
    for w, want in (({}, {"n": 5, "m": 1}), ({"boom": True}, {"err": "資料庫連線中斷"}), ({"exists": None}, {})):
        P = T59._mod(pro)
        w = {"sql": [], "exists": 1, "commit": [], **w}
        conn = type("C", (), {"cursor": lambda s: T59.Cur(w), "commit": lambda s: None, "close": lambda s: None})
        with mock.patch.object(db, "connect", lambda **k: conn()), contextlib.redirect_stdout(io.StringIO()):
            rc = P["save_profiles"](T59.L, T59.O, T59.TODAY)
        if P["RESULT"] != want or rc != ((5, 1) if not w.get("boom") and w["exists"] else None):
            bad.append((w, P["RESULT"]))
    P = T59._mod(pro)
    with contextlib.redirect_stdout(io.StringIO()):
        P["save_profiles"]([], [], T59.TODAY)
    bad += [] if P["RESULT"] == {} else ["0 列"]
    P["parse_profiles"] = mock.Mock(side_effect=ValueError("欄位格式不符\n第二行"))
    with contextlib.redirect_stdout(io.StringIO()):
        P["save_profiles"](T59.L, T59.O, T59.TODAY)
    return bad + ([] if P["RESULT"] == {"err": "欄位格式不符"} else ["解析例外"])


def _ind(res=None, err=None):
    def f():
        if err:
            raise err
        profile.RESULT.update(res or {})
        return 0
    return f


def check_undated(cat=CAT):
    bad, now = [], TM(11, 2, 18)
    for res, want in (({"n": 0, "m": 15}, {"n": 0, "m": 15}), ({"err": "資料庫連線中斷"}, {"err": "資料庫連線中斷"}), ({}, None)):
        profile.RESULT.clear()
        d = _world(_fresh(), now, cat, industry=_ind(res))[2]
        if d["undated"].get("profile") != want or ("profile" in d["undated"]) != bool(want):
            bad.append((res, d["undated"]))
    profile.RESULT.update(n=1, m=2)                                                 # 上一次留下的值
    d = _world(_fresh(), now, cat, industry=_ind(err=FetchError("連不上")))[2]
    if "profile" in d["undated"] or "industry" not in d["errors"]:
        bad.append(("請求失敗", d))
    profile.RESULT.update(n=1, m=2)
    d = _world(_fresh(False), now, cat, industry=_ind({"n": 9, "m": 9}))[2]
    bad += ["沒有新行情"] if "profile" in d.get("undated", {}) else []
    profile.RESULT.clear()
    return bad


def test_profile_result():
    assert check_result() == [] and check_undated() == []
    assert "RESULT" not in IND and "    save_profiles(twse, tpex, tw_now().date())     #" in IND and "export_error" not in EXP
    T59.test_save()


# ─── D. load_state（驗收 22～28）──────────────────────────────────────
PF = lambda **p: {"undated": {"profile": p}}
ROWS = [R(N(12, 8, 23), ex=30.0), R(N(12, 8, 22, 14), oc="abnormal", ex=None, d={"export_error": "磁碟已滿", **PF(err="資料庫連線中斷")}),
        R(N(12, 8, 21), d=PF(n=1, m=1, err="同時有")), R(N(12, 7, 21, 53), d=PF(n=0, m=15)), R(N(12, 7, 20), oc="abnormal", ex=None, d={"export_error": "舊"}),
        R(N(12, 6, 20), d=PF(n=3, m=0)), R(N(12, 5, 20), d=PF(err="x")), (N(11, 28), 0, json.dumps(PF(err="y")), "catch-up"),
        (N(11, 27), 1, json.dumps({"export_error": "z", **PF(n=1, m=0)}))]


def _old69(hea):
    """同一份原始碼拿掉第 69 輪的程式（改前），比對既有鍵的取值。"""
    s = re.sub(r"\n    state\[\"export_msgs\"\].*", "", _grab_py(hea, "load_state"))
    ns = dict(vars(health))
    exec(re.sub(r"\n        if d\.get\(\"export_error\"\):.*?(?=\n    return state)", "", s, flags=re.S), ns)
    return ns["load_state"]


def check_state(hea=HEA):
    st, old = _ns(hea)["load_state"](T58.RunCur(ROWS)), _old69(hea)(T58.RunCur(ROWS))
    want = {"export_msgs": {N(12, 8, 22, 14): "磁碟已滿", N(12, 7, 20): "舊", N(11, 27): "z"}, "profile_ok": N(12, 7, 21, 53),
            "profile_errors": [(N(12, 8, 22, 14), "資料庫連線中斷"), (N(12, 8, 21), "同時有"), (N(12, 5, 20), "x"), (N(11, 28), "y")]}
    bad = [k for k, v in want.items() if st.get(k) != v]
    bad += [] if list(st)[-9:] == [*NEW, "export_errors", "export_ok", "gap_errors", "balance_on", "run_errors", "ok_at"] else ["位置"]
    bad += [] if {k: v for k, v in st.items() if k not in want} == old else ["既有鍵"]
    empty = _ns(hea)["load_state"](T58.RunCur([R(N(12, 8)), (N(12, 7), 1, "{}", "catch-up"), (N(12, 6), 1, "{}")]))
    return bad + ([] if [empty[k] for k in NEW] == [{}, None, []] else ["初始值"])


def test_state():
    assert check_state() == [] and T62.check_state() == []
    assert HEA.count(DOC_LINE) == 1 and HEA.index(DOC_LINE) == HEA.index(T62.DOC_LINE) + len(T62.DOC_LINE)


# ─── E. check 輸出（驗收 29～40）──────────────────────────────────────
EX, PE = "⚠️  最近收集失敗：網站匯出，", "⚠️  最近收集失敗：公司基本資料寫入，"
NOT_YET, OK0 = "；之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）", "；最後寫入成功 "
PROF = (True, [("TWSE", D(12, 7), 1098), ("TPEx", D(12, 8), 900)])
HEADL = "公司基本資料：上市 1,098 家（出表 12/07）、上櫃 900 家（出表 12/08）"
FAIL_X = R(N(12, 8, 22, 14), oc="abnormal", ex=None, d={"export_error": "磁碟已滿"})


def _st(ns, rows):
    return {"last_run": None, "notices": None, **ns["load_state"](T58.RunCur(rows))}


def check_lines(hea=HEA):
    ns, bad = _ns(hea), []
    f = lambda rows: ns["run_fail_lines"](_st(ns, rows), D(12, 8))
    p_err, p_ok = R(N(12, 8, 22, 14), d=PF(err="資料庫連線中斷")), R(N(12, 7, 21, 53), d=PF(n=0, m=15))
    perm = "[Errno 13] Permission denied: 'site/data/latest.json'"
    cases = [([p_err, p_ok], [PE + "12/08 22:14，訊息：資料庫連線中斷；之後還沒有成功紀錄"]),
             ([R(N(12, 8, 23), d=PF(n=0, m=1)), p_err, p_ok], [PE + "12/08 22:14，訊息：資料庫連線中斷；之後已成功（12/08 23:00）"]),
             ([R(N(12, 8, 22, 14), d=PF(n=1, m=0, err="e"))], [PE + "12/08 22:14，訊息：e；之後還沒有成功紀錄"]),
             ([FAIL_X], [EX + "12/08 22:14，訊息：磁碟已滿" + NOT_YET]),
             ([R(N(12, 8, 23), nd=0, ex=31.0), FAIL_X], [EX + "12/08 22:14，訊息：磁碟已滿；之後已成功（12/08 23:00）"]),
             ([R(N(12, 8, 22, 14), oc="abnormal", ex=None, d={"export_error": perm}), R(N(12, 8, 21), oc="abnormal", ex=None, d={"export_error": "磁碟已滿"})],
              [EX + "12/08 21:00、12/08 22:14，訊息：" + perm + NOT_YET]),
             ([R(N(12, 8, 22, 14), oc="abnormal", ex=None), R(N(12, 8, 21), oc="abnormal", ex=None, d={"export_error": "磁碟已滿"})],
              [EX + "12/08 21:00、12/08 22:14" + NOT_YET]),
             ([R(N(12, 8, h, m), d=PF(err=e)) for h, m, e in ((22, 14, "x"), (21, 0, "b"), (9, 0, "a"), (0, 30, "a"))],
              [PE + "12/08 00:30、12/08 09:00、12/08 21:00 等 4 次，訊息：x；之後還沒有成功紀錄"]),
             ([R(N(12, 7, 23, 59), d=PF(err="e"))], []), ([R(N(12, 8), d=PF(err="e"))], [PE + "12/08 00:00，訊息：e；之後還沒有成功紀錄"]),
             ([R(N(12, 8, 22, 14), oc="abnormal", ex=None, d={"export_error": "磁碟已滿", "errors": {"revenue": "m"}, **PF(err="斷")})],
              ["⚠️  最近收集失敗：月營收，12/08 22:14，訊息：m；之後還沒有成功紀錄", PE + "12/08 22:14，訊息：斷；之後還沒有成功紀錄",
               EX + "12/08 22:14，訊息：磁碟已滿" + NOT_YET])]
    bad += [(got, want) for rows, want in cases for got in [f(rows)] if got != want]
    same = ns["run_fail_lines"]({**T62.S0, "profile_errors": [(N(12, 8, 22, 14), "e")], "profile_ok": N(12, 8, 22, 14)}, D(12, 8))
    return bad + ([] if same == [PE + "12/08 22:14，訊息：e；之後還沒有成功紀錄"] else [same])      # profile_ok 等於失敗時間


def _rep(ns, st, **kw):
    now = TM(12, 8, 23, 10)
    days = health.due_days(now, 10, CLOSED)
    return ns["check_report"](days, t3._full_snapshot(days, kw.pop("skip", ())), now, st, CLOSED, financials=FULL, **kw)


def check_report(hea=HEA):
    ns, bad = _ns(hea), []
    old = {"last_run": None, "notices": None}
    t0, rc0 = _rep(ns, old, profile=PROF)
    for rows, prof, line in (([R(N(12, 8, 22, 14), d=PF(n=0, m=15))], PROF, HEADL + OK0 + "12/08 22:14"),
                             ([R(N(12, 8, 22, 14), d=PF(n=0, m=15))], (True, PROF[1][:1] + [("TPEx", D(12, 8), 898), ("TPEx", D(11, 20), 2)]),
                              HEADL.replace("900", "898") + "；另 2 家不在最新官方表（保留最後一份）" + OK0 + "12/08 22:14"),
                             ([R(N(12, 8, 22, 14), d=PF(err="e")), R(N(12, 7, 21, 53), d=PF(n=0, m=15))], PROF, HEADL + OK0 + "12/07 21:53"),
                             ([R(N(12, 8, 22))], PROF, HEADL)):
        t1, rc1 = _rep(ns, _st(ns, rows), profile=prof)
        if line + "\n" not in t1 or rc1 != rc0:
            bad.append(line)
    t1, rc1 = _rep(ns, _st(ns, [R(N(12, 8, 22, 14), d=PF(n=0, m=15))]))
    bad += [] if "公司基本資料" not in t1 and "最後寫入成功" not in t1 else ["profile=None"]
    rows = [R(N(12, 8, 22, 14), oc="abnormal", ex=None, d={"export_error": "磁碟已滿", "errors": {"revenue": "m"}, **PF(err="斷")}), R(N(12, 7, 21, 53), d=PF(n=0, m=15))]
    st = {**_st(ns, rows), "last_run": None}                                        # 只比失敗行，最後一次收集那行另計
    fails = ns["run_fail_lines"](st, D(12, 8))
    for skip in ((), {("prices.TWSE", D(12, 1))}):
        t1, rc1 = _rep(ns, st, skip=skip)
        t0, rc0 = _rep(ns, old, skip=skip)
        if len(fails) != 3 or t1 != T58._expect(t0, fails, rc0) or rc1 != rc0 or rc1 != (1 if skip else 0) or (skip and "（另有最近收集 3 項失敗" not in t1):
            bad.append(("結果行", skip, t1[-200:]))
    t1, rc1 = _rep(ns, _st(ns, [R(N(12, 8, 22, 14), oc="abnormal", ex=None)]))
    if EX + "12/08 22:14" + NOT_YET + "\n\n結果：無異常（最近收集有 1 項失敗，見上方 ⚠️）" not in t1 or "訊息" in t1 or rc1 != 0:
        bad.append("舊紀錄")
    return bad + ([] if T62.check_run_check(hea) == [] else ["run_check"])


def test_check():
    assert check_lines() == [] and check_report() == []
    assert T62.check_lines() == [] and T62.check_result() == [] and T62.check_place() == []    # 第 62 輪的舊格式 state 逐字不變


# ─── F. QA62-01 的 5 個缺口（驗收 41～45）──────────────────────────────
def check_q12(hea=HEA):
    got, w = {}, t3.World(D(10, 30))
    ns = T62._ns(hea)
    ns["balance_count"] = lambda cur, y, q: got.setdefault("yq", (y, q)) and (7, 1)
    ns["check_report"] = lambda *a, **k: (got.setdefault("bal", k.get("balance")), ("", 0))[1]
    with t3.env(w), mock.patch.object(health, "load_snapshot", w.snapshot), contextlib.redirect_stdout(io.StringIO()):
        exec(_grab_py(hea, "run_check"), ns)
        ns["run_check"](20, TM(12, 4, 0, 8))
    return [] if got == {"yq": (2026, 3), "bal": (7, 1)} and health.fin_latest_quarter(D(12, 4))[:2] == (2026, 3) else [got]


def check_q3(hea=HEA):
    rows = [R(N(12, 3, 23), oc="abnormal", ex=30.0, d={"errors": {"revenue": "m"}}), R(N(12, 3, 22), oc="abnormal", ex=None)]
    return [] if _ns(hea)["load_state"](T58.RunCur(rows))["export_ok"] == N(12, 3, 23) else ["export_ok"]


def check_q5(hea=HEA):
    got = _ns(hea)["run_fail_lines"]({**T62.S0, "gap_errors": [(N(12, 3), ("2026-10-05", "2026-11-19"))]}, D(12, 3))
    return [] if len(got) == 1 and got[0].startswith(T62.GP + "12/03 00:00，") else [got]


def check_q11(hea=HEA):
    t, _ = T62._rep(_ns(hea), TM(12, 4, 0, 8), profile=(True, [("TWSE", D(11, 27), 5), ("TPEx", D(12, 3), 6)]))
    return [] if "（出表 11/27，⚠️ 已 4 個交易日沒有更新）" in t else ["lag"]


def test_qa62():
    assert check_q12() == [] and check_q3() == [] and check_q5() == [] and check_q11() == []


# ─── G. 文件、舊測試、用詞（驗收 21、46～53）────────────────────────────
def _segs(hea=HEA, cat=CAT, pro=PRO):
    s = [ln for src in (hea, cat, pro) for ln in src.split("\n") if "第 69 輪" in ln] + [_grab_py(hea, "err_line")]
    s += re.findall(r".*(?:公司基本資料寫入，|最後寫入成功|，訊息：\{em\}).*", hea)
    s += re.findall(r"^- 第 69 輪 check 小補充：.*$", README, re.M) + re.findall(r"^- 第 69 輪（.*$", ITER, re.M) + [README_TEST, DBL_ROW]
    return s


def check_words(hea=HEA, cat=CAT, pro=PRO):
    segs = _segs(hea, cat, pro)
    return [w for s in segs for w in WORDS if w in s] + ([] if len(segs) == 20 else ["段落數 %d" % len(segs)])


def test_docs_words():
    assert check_words() == []
    assert README.count(README_TEST) == 1 and README.index(README_TEST) == README.index("\n", README.index("python3 tests/test_iter68.py")) + 1
    ls = README.split("\n")
    i = next(k for k, s in enumerate(ls) if s.startswith("- 第 68 輪前端小項："))
    assert ls[i + 1].startswith("- 第 69 輪 check 小補充：（1）網站匯出失敗時") and ls[i + 1].endswith("不改匯出格式與網站。") and README.count("- 第 69 輪 check") == 1
    assert all(s in README for s in T58.DOC)                                         # README:51（check 那行）逐字不變
    it = ITER.split("\n")
    assert it[next(k for k, s in enumerate(it) if s.startswith("- 第 68 輪（")) + 1].startswith("- 第 69 輪（2026-12-08 使用者選 check 小補充：F62-延伸a、b，五角色）。")
    assert DBL.count(DBL_ROW) == 1 and "JSON：written / items / errors / undated |" not in DBL
    assert T24.count('        elif sql.startswith("UPDATE collect_runs SET outcome"):\n') == 1 and 'startswith("UPDATE collect_runs"):' not in T24
    assert CAT.count("第 62 輪") == 1 and CAT.count("PROFILE.clear()") == 1 and len(re.findall(r"^    note = ", HEA, re.M)) == 1
    assert re.search(r"^RUN_FAILS = \{.*?\}\n", HEA, re.M | re.S).group(0).count('": (') == 7 and "profile" not in health.RUN_FAILS
    for s in (T62.EXB, T62.GPB, T62.PROF, T62.INIT + T62.OLD58):
        assert HEA.count(s) == 1, s[:40]


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────
INIT = '    state["export_msgs"], state["profile_ok"], state["profile_errors"] = {}, None, []      # 第 69 輪 F69-1、F69-2\n'
PEB = re.search(r"    pe, pok = .*?\n(?=    ex, eok = )", HEA, re.S).group(0)
EXB = re.search(r"    ex, eok = .*?\n(?=    gp = )", HEA, re.S).group(0)
SFX = 'out[-1] += f"；最後寫入成功 {state[\'profile_ok\']:%m/%d %H:%M}" if state.get("profile_ok") else ""'


def test_contrast():
    pw = 'pw = DB_CONFIG.get("password") or ""\n'
    rows = [
        ("先截再遮", check_err, HEA, '    pw = DB_CONFIG.get("password") or ""\n', '    s = s[:width]\n    pw = DB_CONFIG.get("password") or ""\n'),
        ("先遮欄位再遮密碼", check_err, HEA, '    s = s.replace(pw, "***") if len(pw)', '    s = SECRET.sub(lambda m: m.group(1) + "=***", s)\n    s = s.replace(pw, "***") if len(pw)'),
        ("拿掉 (?i)", check_err, HEA, 'r"(?i)\\b(pwd', 'r"\\b(pwd'), ("拿掉 user id", check_err, HEA, "|uid|user id)", "|uid)"),
        ("不比對密碼原文", check_err, HEA, 's = s.replace(pw, "***") if len(pw)', 's = s if len(pw)'),
        ("密碼門檻改 3", check_err, HEA, "len(pw) >= 4", "len(pw) >= 3"), ("不取第一行", check_err, HEA, "str(e).strip().splitlines() or", "[str(e).strip()] or"),
        ("空訊息回空字串", check_err, HEA, ".strip() or type(e).__name__", ".strip()"), ("width 改 200", check_err, HEA, "def err_line(e, width=120)", "def err_line(e, width=200)"),
        ("detail=None 也寫", check_finish, HEA, "    if detail is not None:", "    if True:"),
        ("SQL 加 finished_at", check_finish, HEA, "SET outcome = ?, export_seconds = ? WHERE", "SET outcome = ?, export_seconds = ?, finished_at = finished_at WHERE"),
        ("永遠傳 detail", check_export, CAT, "export_seconds, detail if export_failed else None)", "export_seconds, detail)"),
        ("不寫 export_error", check_export, CAT, 'detail["export_error"] = health.err_line(e)', 'detail["export_error"] = str(e)'),
        ("不清空 RESULT", check_undated, CAT, "        PROFILE.clear()", "        pass"),
        ("沒有結果也寫空 dict", check_undated, CAT, 'undated.update({"profile": dict(PROFILE)} if PROFILE else {})', 'undated["profile"] = dict(PROFILE)'),
        ("沒有新行情也寫", check_undated, CAT, "    if wrote_prices:        #", '    undated["profile"] = dict(PROFILE)\n    if wrote_prices:        #'),
        ("0 列也寫 RESULT", check_result, PRO, "            RESULT.update(n=n, m=m)\n        mk = ", "        RESULT.update(n=n, m=m)\n        mk = "),
        ("例外不寫 err", check_result, PRO, '        RESULT["err"] = err_line(e)\n', ""),
        ("profile_errors 只收 abnormal", check_state, HEA, "        if pf.get(\"err\"):", "        if pf.get(\"err\") and extra[1:2] == [ABNORMAL]:"),
        ("profile_ok 取最舊", check_state, HEA, 'elif pf and state["profile_ok"] is None:', "elif pf:"),
        ("err 與 n 並存算成功", check_state, HEA, '        if pf.get("err"):', '        if pf.get("err") and "n" not in pf:'),
        ("訊息放行尾", check_lines, HEA, '+ (f"，訊息：{em}" if em else "") + "；" + (f"之後已成功（{eok:%m/%d %H:%M}）" if eok and eok > ex[-1] else "之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）"))',
         '+ "；" + (f"之後已成功（{eok:%m/%d %H:%M}）" if eok and eok > ex[-1] else "之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）") + (f"，訊息：{em}" if em else ""))'),
        ("訊息取最舊", check_lines, HEA, ".get(ex[-1]) if ex", ".get(ex[0]) if ex"),
        ("往前找訊息", check_lines, HEA, ".get(ex[-1]) if ex else None", ".get(ex[-1]) or next(iter(state.get('export_msgs').values()), None) if ex else None"),
        ("範圍改 >", check_lines, HEA, 'state.get("profile_errors") or [] if r[0] >= since]', 'state.get("profile_errors") or [] if r[0] > since]'),
        ("之後已成功用 >=", check_lines, HEA, "pok and pok > pe[-1][0]", "pok and pok >= pe[-1][0]"),
        ("新行放進 lines", check_report, HEA, 'lines = problem_lines(items, state.get("last_run"))',
         'lines = problem_lines(items, state.get("last_run")) + ["❌ 寫入" for x in state.get("profile_errors") or [] if x[0].date() >= days[-1]]'),
        ("{k} 不含新行", check_report, HEA, "（最近收集有 {len(fails)} 項", '（最近收集有 {len([x for x in fails if "公司基本資料寫入" not in x])} 項'),
        ("沒有 profile_ok 也接字", check_report, HEA, SFX, 'out[-1] += f"；最後寫入成功 {state.get(\'profile_ok\')}"'),
        ("Q1 傳 balance=None", check_q12, HEA, "balance=balance, profile=profile)", "balance=None, profile=profile)"),
        ("Q2 查前一季", check_q12, HEA, "fin_latest_quarter(now.date())[:2])", "prev_quarter(*fin_latest_quarter(now.date())[:2]))"),
        ("Q3 只認 ok", check_q3, HEA, 'and state["export_ok"] is None:', 'and extra[1] == OK and state["export_ok"] is None:'),
        ("Q5 缺口 >", check_q5, HEA, 'gp = [r for r in state.get("gap_errors") or [] if r[0] >= since]', 'gp = [r for r in state.get("gap_errors") or [] if r[0] > since]'),
        ("Q11 終點用今天", check_q11, HEA, "out.append(profile_line(profile, days[-1], closed))", "out.append(profile_line(profile, now.date(), closed))"),
    ]
    det, res = (re.search(r"^    if detail is not None:\n.*\n", HEA, re.M).group(0), re.search(r"^    cur\.execute\(\"UPDATE collect_runs SET outcome.*\n", HEA, re.M).group(0))
    muts = [("finish_run 順序對調", check_finish, HEA.replace(det + res, res + det)),
            ("新鍵放到第 58 輪三鍵之後", check_state, HEA.replace(INIT + T62.INIT + T62.OLD58, T62.INIT + T62.OLD58 + INIT)),
            ("寫入失敗行放到網站匯出之後", check_lines, HEA.replace(PEB + EXB, EXB + PEB)),
            ("用詞（清單中的任一詞）", check_words, HEA.replace("；最後寫入成功 ", "；最後寫入成功" + sorted(WORDS)[0] + " "))]
    for name, check, src, old, new in rows:
        assert src.count(old) == 1, name                                           # 錨字串只有 1 處，找不到就不會靜默通過
        muts.append((name, check, _mut(src, old, new)))
    for name, check, bad_src in muts:
        assert bad_src not in (HEA, CAT, PRO), name
        try:
            ok = check(bad_src) == []
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")
    profile.RESULT.clear()


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
