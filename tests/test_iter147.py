"""第 147 輪測試（不連網、不連資料庫）：依日期補抓的法說會公告，用詳細資料補條款與事實發生日。執行：python3 tests/test_iter147.py"""
import contextlib
import io
import sys
from datetime import date, time
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import db  # noqa: E402
from twstock.collectors import news  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = (ROOT / "twstock/collectors/news.py").read_text(encoding="utf-8")
CAT = (ROOT / "twstock/collectors/catchup.py").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
URL = "https://mops.twse.com.tw/mops/api/t05st02"
T = lambda *names: [{"main": n, "sub": []} for n in names]
S = "召開法人說明會"


def detail(clause="12", fact="116/01/06", said="115/12/18", **k):
    return {"code": 200, "message": "查詢成功", "result": {"titles": T("序號", "發言日期", "發言時間", "發言人", "發言人職稱", "發言人電話", "主旨", "符合條款", "事實發生日", "說明"),
                                                        "data": [[1, said, "18:05:48", "某人", "主管", "02", S, clause, fact, "說明"]]}, **k}


def row(code, kind="sii", api="t05st02_detail", said="115/12/18", subject=S, at="18:05:48"):
    return [said, at, code, "名稱", subject, {"apiName": api, "parameters": {"marketKind": kind, "companyId": code, "serialNumber": 1, "enterDate": "1151218"}}]


DAY = {"code": 200, "message": "", "result": {"titles": T("發言日期", "發言時間", "公司代號", "公司名稱", "主旨", "詳細資料"), "data": [
    row("1111", said="115/12/17")[:5] + [{"apiName": "t05st02_detail", "parameters": {"marketKind": "sii", "companyId": "前一日"}}],
    row("1111", at="09:00:00")[:5] + [{"apiName": "t05st02_detail", "parameters": {"marketKind": "sii", "companyId": "早上那則"}}],
    row("1111"), row("2222", "otc"), row("3333", "rotc"), row("9999"), row("4444", api="t59sb01_detail")]}}


class Conn:
    def __init__(self, rows):
        self.rows, self.log = rows, []

    def cursor(self):
        return self

    def execute(self, sql, *p):
        self.log.append((sql.split()[0], p))
        return self

    def fetchall(self):
        return self.rows

    def commit(self):
        self.log.append("commit")

    def rollback(self):
        self.log.append("rollback")

    def close(self):
        self.log.append("close")


def ns(src):
    n = {"__name__": "twstock.collectors.news", "__package__": "twstock.collectors"}
    exec(compile(src, "news.py", "exec"), n)
    return n


def run(src=SRC, need=("1111", "2222", "4444"), reply=None, subject=S):
    n, calls, out = ns(src), [], io.StringIO()
    mk = {"2222": "TPEx"}
    c = Conn([(i, mk.get(x, "TWSE"), x, date(2026, 12, 18), time(18, 5, 48), subject) for i, x in enumerate(need, 1)])

    def request(method, url, json, isolated):
        assert method == "POST" and isolated
        calls.append((url, json))
        r = DAY if url == URL else (reply or (lambda j: detail()))(json)
        if isinstance(r, Exception):
            raise r
        return r
    n["request"] = request
    with mock.patch.object(db, "connect", lambda: c), contextlib.redirect_stdout(out):
        try:
            r = n["fill_ir_dates"](date(2026, 12, 24))
        except Exception as e:
            r = e
    return r, calls, c.log, out.getvalue()


def check_fill(src=SRC):
    r, calls, log, out = run(src)
    up = [p for k, p in (x for x in log if isinstance(x, tuple)) if k == "UPDATE"]
    r2, calls2, log2, out2 = run(src, need=())
    return (r == 2 and [u for u, _ in calls] == [URL, URL + "_detail", URL + "_detail"] and calls[0][1] == {"year": "115", "month": "12", "day": "18"}
            and [j["companyId"] for _, j in calls[1:]] == ["1111", "2222"]
            and up == [("第12款", date(2027, 1, 6), 1), ("第12款", date(2027, 1, 6), 2)] and log[0] == ("SELECT", (date(2026, 12, 10),))
            and log.count("commit") == 2 and log[-1] == "close" and out == "  📰 補法說會日期 2 則，1 則在官方清單找不到\n"
            and r2 == 0 and calls2 == [] and out2 == "" and log2[-1] == "close")


def check_partial(src=SRC):
    """第二則失敗：第一則已寫入並 commit，例外往外丟（_guard 印 ⚠️，下次只查剩下的）。"""
    r, _, log, _ = run(src, reply=lambda j: detail() if j["companyId"] == "1111" else news.SchemaError("x"))
    return isinstance(r, Exception) and log.count("commit") == 1 and log[-1] == "close"


def check_errors(src=SRC):
    """QA147-1、3、4：資料庫錯誤包成 RuntimeError；某則格式不符或回錯公司先跳過、後面照補，最後才丟出。"""
    n = ns(src)
    with mock.patch.object(db, "connect", side_effect=news.pyodbc.Error("08001", "連不上")):
        try:
            n["fill_ir_dates"](date(2026, 12, 24))
            e = None
        except Exception as x:
            e = x
    wrong = detail()
    wrong["result"]["companyId"] = "9999"
    out = []
    for first in (detail(clause=""), wrong):
        r, _, log, _ = run(src, reply=lambda j: first if j["companyId"] == "1111" else detail())
        out.append(isinstance(r, news.SchemaError) and [p[2] for k, p in (x for x in log if isinstance(x, tuple)) if k == "UPDATE"] == [2] and log[-1] == "close")
    return type(e) is RuntimeError and out == [True, True]


def check_detail(src=SRC):
    n = ns(src)
    f = n["parse_mops_detail"]
    bad = [detail(clause=""), detail(clause="x"), detail(code=500), {}, [], {"code": 200, "result": {"titles": [], "data": []}}, {**detail(), "result": {**detail()["result"], "data": []}}]
    errs = 0
    for b in bad:
        try:
            f(b)
        except n["SchemaError"]:
            errs += 1
    return f(detail()) == ("第12款", date(2027, 1, 6)) and f(detail(clause="09")) == ("第9款", date(2027, 1, 6)) and f(detail(fact="")) == ("第12款", None) \
        and f(detail(fact="1201/12/3")) == ("第12款", None) and errs == len(bad)


def check_sql(src=SRC, cat=CAT):
    pat = ns(src)["_IR_SUBJECT"]
    r, calls, _, _ = run(src, need=("1111",), subject="本公司召開法&#12040;說明會")
    return (r == 0 and len(calls) == 1 and run(src, need=("1111",), subject="達公布注意交易資訊標準，以利投資人區別瞭解")[1] == []
            and all(pat.search(x) for x in ("受邀參加投資論壇", "召開法人說明會", "參與投資人說明會", "線上外資法人投資說明會", "舉行法人座談會", "業績發表會", "Non-Deal ROADSHOW")) and "clause IS NULL AND speak_date >= ?" in src and "WHERE id = ? AND clause IS NULL AND fact_date IS NULL" in src
            and '    if todo or plan.get("news"):' in cat and '_guard("news_dates", errors, lambda: fill_ir_dates(now.date()))' in cat)


def test_all():
    assert check_fill() and check_partial() and check_errors() and check_detail() and check_sql()


def test_contrast():
    tbl = [(check_fill, '"t05st02_detail" or roc_date(r[0]) != d', '"t05st02_detail"'), (check_fill, 'r[5].get("apiName") != "t05st02_detail" or ', ""),
           (check_partial, "clause, fd, i)\n                conn.commit()", "clause, fd, i)"), (check_fill, "_time(r[1])", "time(18, 5, 48)"), (check_errors, "except pyodbc.Error as e", "except KeyError as e"), (check_errors, "bad = e\n                    continue", "raise"),
           (check_errors, 'x["result"].get("companyId") or q.get("companyId")', 'q.get("companyId")'), (check_detail, 'f"第{int(c)}款"', "c"),
           (check_detail, "(fd - sd).days <= 366 else None", "True else None"), (check_sql, "unescape(s)", "s"), (check_sql, "WHERE id = ? AND clause IS NULL AND fact_date IS NULL", "WHERE id = ?")]
    for f, a, b in tbl:
        i = SRC.index("# ─── 第 147 輪")
        t = SRC[i:]
        assert t.count(a) == 1, a
        assert not f(SRC[:i] + t.replace(a, b)), a
    print(f"  反證 {len(tbl)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter147.py ") == 1 and README.count("- 第 147 輪補法說會日期：") == 1
    s = "\n".join([ln for ln in README.splitlines() if "第 147 輪" in ln])
    assert not [w for w in WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter147 全部通過")
