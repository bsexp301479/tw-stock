"""第 54 輪（不連網、不連資料庫）：重大訊息補漏收（F54-1～F54-6）。
解析用 tests/fixtures/t05st02_mini.json（SA 2026-11-30 實測查 2026-11-26 的原始回應，只刪列）、t05st02_empty.json（同一份回應 data 刪成空清單）；
收集以 test_iter53 的假世界（test_iter03.World＋重大訊息端點）再加上依日期查詢端點執行；history、check 測函式；畫面與文件比對字串。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter54.py
"""
import contextlib
import hashlib
import io
import json
import re
import sys
from argparse import Namespace
from datetime import time, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import __main__ as cli, db, fetch, health  # noqa: E402
from twstock.collectors import catchup, history, news  # noqa: E402
from twstock.fetch import FetchError, SchemaError  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter40 as t40  # noqa: E402
import test_iter53 as T53  # noqa: E402

D, TM, CLOSED = t3.D, t3.T, t3.CLOSED
SITE, HTML, APP, STK = T53.SITE, T53.HTML, T53.APP, T53.STK
FIX = ROOT / "tests" / "fixtures"
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
NEWS, CAT, HEA, HIS, MAIN, FET, README, DBL, ITER = (SRC(p) for p in (
    "twstock/collectors/news.py", "twstock/collectors/catchup.py", "twstock/health.py", "twstock/collectors/history.py", "twstock/__main__.py",
    "twstock/fetch.py", "README.md", "docs/dblayout.md", "docs/iterations/README.md"))
ADVICE, _grab, _grab_py, _fn, _fns, _node = T53.ADVICE, T53._grab, T53._grab_py, T53._fn, T53._fns, T53._node
MINI = json.loads((FIX / "t05st02_mini.json").read_text(encoding="utf-8"))
EMPTY = json.loads((FIX / "t05st02_empty.json").read_text(encoding="utf-8"))
URL = "https://mops.twse.com.tw/mops/api/t05st02"
MARK = "# ─── 第 54 輪 F54-1"
FULL = ("重大訊息是上市櫃公司依規定在公開資訊觀測站發布的公告。本站只列發言日、時間與主旨，不含說明全文，也不分類、不加註解；同一件事的更正或補充，官方會另發一則，兩則都會列出。"
        "資料來自證交所、櫃買中心的開放資料，官方每次只提供一天的公告；本站沒收到的日子，14 天內會改用公開資訊觀測站的依日期查詢補上，超過 14 天仍沒有收到的日子會繼續列為「沒有收到」；"
        "「沒有收到」是指那個交易日本站一則都沒有收到。時間是公司的發言時間。")
TAIL = "。官方每次只提供一天的資料；14 天內沒收到的日子，本站下次收集時會依日期補抓"
GAP_TAIL = "，14 天內的由下次收集依日期補抓，更早的可用 history --only news 補"
USAGE = ("  python -m twstock history --start 2026-10-28 --end 2026-11-26 --only news   只補重大訊息（依日期查公開資訊觀測站，每天 1 個請求、上市上櫃一起；"
         "不查今天；已收過的日子自動略過，--force 重查）\n")


def _ns54(src=NEWS):
    """news.py 第 54 輪那一段（常數＋3 個函式）在模組名稱空間的複本執行。"""
    ns = dict(vars(news))
    exec(src[src.index(MARK):], ns)
    return ns


def _day(q, rows):
    """測試內組的回應：fixture 的列改成查詢日 q 的發言（前一日晚上的列改成 q 的前一天），外層照 fixture。"""
    roc = lambda d: f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"
    return {**MINI, "result": {**MINI["result"], "data": [[roc(q) if r[0] == "115/11/26" else roc(q - timedelta(days=1)), *r[1:]] for r in rows]}}


# ─── 實測 fixture 與解析（驗收 2～10）────────────────────────────
def check_fixture(src=NEWS):
    parse = _ns54(src)["parse_mops_day"]
    data = MINI["result"]["data"]
    rows, k = parse(D(11, 26), MINI)
    kinds = {(r[5]["parameters"]["marketKind"], r[5]["apiName"]) for r in data}
    by = {r["code"]: r for r in rows}
    raw = {r[2]: r for r in data}
    return (len(data) == 13 and EMPTY["result"]["data"] == [] and MINI["code"] == 200 and {k for k in MINI} == {"code", "message", "result", "datetime"}
            and kinds >= {("sii", "t05st02_detail"), ("otc", "t05st02_detail"), ("rotc", "t05st02_detail"), ("pub", "t05st02_detail"), ("sii", "t59sb01_detail")}
            and sum(r[0] == "115/11/25" for r in data) == 2 and k == 0 and len(rows) == 8
            and [(r["market"], r["code"]) for r in rows] == [("TWSE", "9905"), ("TWSE", "1416"), ("TWSE", "1416"), ("TWSE", "2330"),
                                                            ("TPEx", "3489"), ("TPEx", "6643"), ("TPEx", "5392"), ("TPEx", "5392")]
            and all(set(r) == {"market", "code", "name", "speak_date", "speak_time", "subject"} and r["speak_date"] == D(11, 26) for r in rows)
            and by["2330"] == {"market": "TWSE", "code": "2330", "name": raw["2330"][3], "speak_date": D(11, 26), "speak_time": time(15, 51, 56), "subject": raw["2330"][4]}
            and by["3489"]["speak_time"] == time(7, 0, 3) and "\r\n" in by["1416"]["subject"] and by["1416"]["subject"] == raw["1416"][4]
            and parse(D(11, 26), EMPTY) == ([], 0) and parse(D(11, 25), MINI)[0] and {r["code"] for r in parse(D(11, 25), MINI)[0]} == {"6994", "3491"})


def test_fixture():
    assert check_fixture()


def check_fields(src=NEWS):
    parse = _ns54(src)["parse_mops_day"]
    base = next(r for r in MINI["result"]["data"] if r[2] == "2330")
    mk = lambda *rows: {**MINI, "result": {**MINI["result"], "data": list(rows)}}
    row = lambda **k: [k.get("d", base[0]), k.get("t", base[1]), k.get("c", base[2]), k.get("n", base[3]), k.get("s", base[4]), k.get("x", base[5])]
    one = lambda **k: parse(D(11, 26), mk(row(**k)))
    # 和 parse_news 對同一筆資料的欄位值相同（驗收 5）
    same = []
    for k in ({"c": " 2330 ", "n": " 台積電 ", "s": " 公告\r\n本公司 "}, {"t": "07:00:04"}, {"n": "名" * 41}, {"n": ""}, {"c": "1" * 11}, {"s": "主" * 401}, {"s": " "}, {"t": "25:00:00"}):
        r = row(**k)
        a, b = one(**k), T53._parse()("TWSE", [{"出表日期": "1151126", "發言日期": "1151126", "發言時間": r[1].replace(":", ""), "公司代號": r[2], "公司名稱": r[3], "主旨 ": r[4]}])[1:]
        same.append((a[1], [{x: v for x, v in y.items() if x != "market"} for y in a[0]]) == (b[1], [{x: v for x, v in y.items() if x not in ("clause", "fact_date")} for y in b[0]]))
    dup = parse(D(11, 26), mk(row(s="ABC公告", t="10:00:00"), row(s="ａｂｃ公告", t="10:00:00"), row(s="ABC公告", t="10:00:01")))[0]
    bad = [mk(), {"code": 500, "message": "x", "result": MINI["result"]}, [], {**MINI, "result": []},
           {**MINI, "result": {"titles": MINI["result"]["titles"], "data": {}}},
           {**MINI, "result": {**MINI["result"], "titles": MINI["result"]["titles"][::-1]}},
           {**MINI, "result": {**MINI["result"], "titles": [{"main": "發言日"}] + MINI["result"]["titles"][1:]}}]
    errs = []
    for i, x in enumerate(bad[1:]):
        try:
            parse(D(11, 26), x)
        except SchemaError as e:
            errs.append(str(e).startswith("依日期查詢重大訊息格式不符："))
    skip = parse(D(11, 26), mk(row()[:5], row(x=[]), row(x={"apiName": "t05st02_detail"}), row(t="abc"), row(d="x"), row(t="10:00:00")))
    return (all(same) and len(same) == 8 and [r["subject"] for r in dup] == ["ａｂｃ公告", "ABC公告"] and [r["speak_time"] for r in dup] == [time(10), time(10, 0, 1)]
            and parse(D(11, 26), bad[0]) == ([], 0) and errs == [True] * 6 and skip[1] == 5 and len(skip[0]) == 1)


def test_fields():
    assert check_fields()


# ─── 寫入（驗收 11～17）─────────────────────────────────────────
def _collect(src=NEWS, data=MINI, result=None, err=None, d=D(11, 26), trading=True):
    log, out, calls = [], io.StringIO(), []
    ns = _ns54(src)
    with mock.patch.dict(ns, {"request": lambda *a, **k: (calls.append((a, k)), data)[1]}), \
            mock.patch.object(db, "connect", lambda: T53.NCur(log, result, err)), contextlib.redirect_stdout(out):
        try:
            r = ns["collect_news_day"](d, D(11, 30), trading)
        except Exception as e:
            r = e
    return r, log, out.getvalue(), calls


def check_collect(src=NEWS):
    r, log, out, calls = _collect(src, result=[("INSERT",)] * 3)
    s, p = log[0]
    j = json.loads(p[0])
    sii = {**MINI, "result": {**MINI["result"], "data": [x for x in MINI["result"]["data"] if x[5]["parameters"]["marketKind"] == "sii"]}}
    r2, log2, out2, _ = _collect(src, data=EMPTY, trading=False)
    r3, _, out3, _ = _collect(src, data=EMPTY)
    r4, _, out4, _ = _collect(src, data=sii, result=[])
    r5, _, _, _ = _collect(src, data=sii, result=[], trading=False)
    r6, _, out6, _ = _collect(src, data={**MINI, "result": {**MINI["result"], "data": MINI["result"]["data"] + [[1]]}}, result=[])
    r7, _, _, _ = _collect(src, err=db.pyodbc.Error("42S02", "[42S02] Invalid object name 'material_news'."))
    w = "  ⚠️  依日期補抓重大訊息 2026-11-26 是交易日，但{} 0 筆，先不記錄，下次執行再查\n"
    return (r == {"n": 8, "new": 3, "ok": True} and log[1] == "commit" and calls == [(("POST", URL), {"json": {"year": "115", "month": "11", "day": "26"}, "isolated": True})]
            and "MERGE material_news" in s and "OUTPUT $action" in s and "WHEN MATCHED" not in s and "UPDATE" not in s and "WHEN NOT MATCHED THEN INSERT" in s
            and "ON t.market = s.market AND t.code = s.code AND t.speak_date = s.speak_date AND t.speak_time = s.speak_time AND t.subject = s.subject" in s
            and "VALUES (s.market, s.code, s.name, s.speak_date, s.speak_time, s.subject, NULL, NULL, ?, ?)" in s and p[1:] == (D(11, 26), D(11, 30))
            and all(set(x) == {"market", "code", "name", "speak_date", "speak_time", "subject"} for x in j) and j[4]["speak_time"] == "07:00:03"
            and out == "  📰 依日期補抓重大訊息 2026-11-26：上市 4 筆、上櫃 4 筆，新增 3 筆\n"
            and r2 == {"n": 0, "new": 0, "ok": True} and log2 == [] and out2 == "  📰 依日期補抓重大訊息 2026-11-26：上市 0 筆、上櫃 0 筆，新增 0 筆\n"
            and r3["ok"] is False and out3.endswith(w.format("上市、上櫃")) and r4 == {"n": 4, "new": 0, "ok": False} and out4.endswith(w.format("上櫃"))
            and r5["ok"] is True and out6 == "  📰 依日期補抓重大訊息 2026-11-26：上市 4 筆、上櫃 4 筆，新增 0 筆，略過 1 筆無法解析\n" and r6["ok"]
            and isinstance(r7, RuntimeError) and str(r7).startswith("material_news 寫入失敗（請確認已執行 setup-db）："))


def test_collect():
    assert check_collect()
    calls = []
    with mock.patch.object(news, "request", lambda *a, **k: (calls.append((a, k)), EMPTY)[1]):
        news.fetch_mops_day(D(12, 1, 2025))
    assert calls == [(("POST", URL), {"json": {"year": "114", "month": "12", "day": "01"}, "isolated": True})]
    assert fetch.MIN_INTERVAL["mops.twse.com.tw"] == 3.0 and '    "mops.twse.com.tw":    3.0,   # 第 54 輪' in FET
    for f in ("_time", "parse_news", "fetch_news", "collect_news"):        # 第 53 輪的函式不改
        assert _grab_py(NEWS, f) == _grab_py(T53.NEWS, f)


# ─── 計畫（驗收 18～25）─────────────────────────────────────────
def _plan(now, seen, done=None, recs=None, news_=True, cat=CAT, hea=HEA):
    ns = dict(vars(catchup))
    exec(_grab_py(hea, "news_covered"), ns)
    exec(_grab_py(cat, "make_plan"), ns)
    st = {"alerts_at": None, "events_to": None, "revenue_on": None, "news": recs or {}, **({"news_seen": seen, "news_days": done or {}} if seen is not None else {})}
    return ns["make_plan"](now, 10, t3._full_snapshot(health.due_days(now, 10, CLOSED)), st, CLOSED, {}, news=news_)


def check_plan(cat=CAT, hea=HEA):
    rec = lambda t: {mk: (t, t, t - timedelta(days=1), 5) for mk in ("TWSE", "TPEx")}
    both = lambda *ds: {"TWSE": set(ds), "TPEx": set(ds)}
    p = lambda *a, **k: _plan(*a, cat=cat, hea=hea, **k)["news_days"]
    s1201 = both(D(11, 27), D(11, 29))
    s1207 = both(D(11, 27), D(11, 29), D(11, 30), D(12, 1), D(12, 2), D(12, 3))
    week = [(D(11, 23) + timedelta(days=i), (D(11, 23) + timedelta(days=i)).weekday() < 5) for i in range(14)]
    return (p(TM(12, 1, 18), s1201, recs=rec(D(11, 30))) == [(D(11, 28), False)]                                         # 二之二 D 的 12/01 例
            and p(TM(12, 7, 18), s1207, {D(11, 28): (D(12, 1), 9)}, rec(D(12, 4))) == [(D(12, 4), True), (D(12, 5), False)]    # 12/07 例
            and p(TM(12, 1, 18), s1201, recs=rec(D(12, 1))) == [(D(11, 28), False), (D(11, 30), True)]                       # 這次不抓 OpenAPI：昨天也排
            and p(TM(12, 1, 18), s1201, news_=None) == [] and p(TM(12, 1, 18), s1201, news_=False) == []
            and p(TM(12, 1, 18), None, recs=rec(D(11, 30))) == [] and p(TM(12, 1, 18), {}, recs=rec(D(11, 30))) == []
            and p(TM(12, 1, 18), {"TWSE": {D(11, 27), D(11, 29)}, "TPEx": {D(11, 27)}}, recs=rec(D(11, 30))) == [(D(11, 28), False), (D(11, 29), False)]
            and p(TM(12, 1, 18), s1201, {D(11, 28): (D(11, 30), 0)}, rec(D(11, 30))) == []
            and p(TM(12, 7, 18), both(D(11, 1)), recs=rec(D(12, 7))) == week                                                # 最多 14 天、不含今天（第 124 輪）
            and p(TM(12, 7, 18), both(D(12, 3)), recs=rec(D(12, 7))) == [x for x in week if x[0] > D(12, 3)]
            and dict(p(TM(12, 28, 18), both(D(12, 20)), recs=rec(D(12, 28)))) == {D(12, 21 + i): i not in (4, 5, 6) for i in range(7)})   # 12/25 休市也排


def test_plan():
    assert check_plan()
    old = _plan(TM(12, 1, 18), {})
    assert catchup.plan_is_empty({**old, "by_date": [], "alerts": False, "events": None, "revenue": [], "financials": None, "tdcc": None, "news": []})
    assert not catchup.plan_is_empty({**old, "by_date": [], "alerts": False, "events": None, "revenue": [], "financials": None, "tdcc": None, "news": [],
                                      "news_days": [(D(11, 28), False)]})
    assert "news_days" not in catchup.plan_for_date(D(11, 27), TM(11, 28), False)
    assert health.news_covered(D(1, 1), {}, {D(1, 1): (D(1, 2), 0)}) and not health.news_covered(D(1, 1), {"TWSE": {D(1, 1)}}, {})


# ─── 假世界（驗收 26～31）───────────────────────────────────────
class MopsWorld(T53.NewsWorld):
    def __init__(self, seed, table=True):
        super().__init__(seed, table)
        self.mops, self.empty = [], False

    def http(self, method, url, timeout=30, params=None, data=None, json=None):
        if "/mops/api/t05st02" in url:
            self.requests.append(("/mops/api/t05st02", json))
            self.mops.append(json["day"])
            q = D(int(json["month"]), int(json["day"]), int(json["year"]) + 1911)
            return t3.Resp(status=500) if "t05st02" in self.down else t3.Resp(EMPTY if self.empty else _day(q, MINI["result"]["data"]))
        return super().http(method, url, timeout, params, data, json)


class MopsCursor(T53.NewsCursor):
    def execute(self, sql, *p):
        if "MERGE material_news" in sql and "WITH (market" in sql:
            ks = [(r["market"], r["code"], r["speak_date"], r["speak_time"], r["subject"]) for r in json.loads(p[0])]
            self.result = [("INSERT",) for k in ks if k not in self.w.keys]
            self.w.keys |= set(ks)
            return self
        return super().execute(sql, *p)


def run54(w, now, cat=None):
    w.requests.clear()
    w.mops.clear()
    buf = io.StringIO()
    with mock.patch.object(t3.FakeConn, "cursor", lambda self: MopsCursor(self.w)), t3.env(w), contextlib.ExitStack() as st:
        if cat:
            st.enter_context(mock.patch.object(catchup, "_run_locked", _fns(catchup, cat, ("make_plan", "execute_plan", "_run_locked"))[2]))
        st.enter_context(contextlib.redirect_stdout(buf))
        rc = catchup.run(days=10, now=now, notify=True)
    return rc, buf.getvalue(), list(w.mops), json.loads(w.runs[-1][2])


def check_world(cat=None):
    bad = []
    w = MopsWorld(D(11, 27))
    rc, out, m, d = run54(w, TM(11, 28, 10), cat)                 # 第一次：還沒有 OpenAPI 紀錄 → 不依日期補抓
    if m or "news_days" in d["undated"] or w.exports != 1:
        bad.append(("首次", m))
    rc, out, m, d = run54(w, TM(11, 28, 12), cat)                 # 上櫃只收過 11/26 的一部分市場 → 查 11/26；11/27 是昨天、這次抓上櫃 OpenAPI
    nd = d["undated"].get("news_days")
    if m != ["26"] or nd != {"on": "2026-11-28", "days": {"2026-11-26": {"n": 8, "new": 6}}, "new": 6} or w.exports != 2 \
            or "  📰 依日期補抓重大訊息 2026-11-26：上市 4 筆、上櫃 4 筆，新增 6 筆\n" not in out:
        bad.append(("補 11/26", m, nd, w.exports, out[-300:]))
    if run54(w, TM(11, 28, 13), cat)[2] != []:
        bad.append("查過的日子不再查")
    w2 = MopsWorld(D(11, 27))
    run54(w2, TM(11, 28, 10), cat)
    w2.empty = True                                                    # 交易日 0 筆：不記錄、下次再查；新增 0 不匯出
    rc, out, m, d = run54(w2, TM(11, 28, 12), cat)
    if d["undated"].get("news_days") != {"on": "2026-11-28", "days": {}, "new": 0} or w2.exports != 1 or run54(w2, TM(11, 28, 13), cat)[2] != ["26"]:
        bad.append(("0 筆", d["undated"].get("news_days"), w2.exports))
    return bad


def test_world():
    assert check_world() == []


def check_isolation(cat=None):
    res = []
    for down in (False, True):
        w = MopsWorld(D(11, 27))
        run54(w, TM(11, 28, 10), cat)
        if down:
            w.down.add("t05st02")
        res.append((w, *run54(w, TM(11, 30, 18), cat)))                 # 11/26、11/27、11/28 三天待查（11/29 是昨天）
    (w0, rc0, out0, m0, d0), (w, rc, out, m, d) = res
    bad = []
    if m0 != ["26", "27", "28"] or m != ["26"] or (rc, d["items"], w.notices) != (rc0, d0["items"], w0.notices) or "news_days" not in d["errors"] \
            or "news_days" in d["undated"] or "news_days" in d0["errors"]:
        bad.append(("隔離", m0, m, rc, rc0, d["errors"]))
    if "  ⚠️  news_days 失敗：mops.twse.com.tw 附屬查詢失敗（不重試，收集繼續）" not in out or "  ℹ️  依日期補抓：其餘 2 天下次執行再查\n" not in out \
            or "❌ news" in out or "Traceback" in out or "mops.twse.com.tw" in fetch._dead_hosts:
        bad.append(("輸出", out[-400:]))
    return bad


def test_isolation():
    assert check_isolation() == []


def check_state(src=HEA):
    fn = _fn(health, src, "load_state")
    j = lambda **k: json.dumps(k)
    v = lambda d: {"on": "2026-12-01", "t": "2026-12-01", "d": d, "n": 3, "new": 0}
    rows = [(TM(12, 7, 22), 0, j(undated={"news_days": {"on": "2026-12-07", "days": {"2026-12-04": {"n": 150, "new": 150}, "2026-11-28": {"n": 9, "new": 1}}, "new": 151}}),
             "catch-up", "ok", None),
            (TM(12, 1, 22), 0, j(undated={"news": {"TWSE": v("2026-11-30"), "TPEx": v("2026-11-30")},
                                          "news_days": {"on": "2026-12-01", "days": {"2026-11-28": {"n": 8, "new": 8}}, "new": 8}}), "catch-up", "ok", None),
            (TM(11, 30, 22), 0, j(undated={"news": {"TWSE": v("2026-11-29")}}), "catch-up", "ok", None)]
    s = fn(t40.Rows(rows))
    e = fn(t40.Rows([]))
    return (s["news_days"] == {D(12, 4): (D(12, 7), 150), D(11, 28): (D(12, 7), 9)} and s["news_seen"] == {"TWSE": {D(11, 30), D(11, 29)}, "TPEx": {D(11, 30)}}
            and s["news"]["TWSE"][2] == D(11, 30) and e["news_seen"] == {} and e["news_days"] == {})


def test_state():
    assert check_state()


# ─── history --only news（驗收 32～38）────────────────────────────
def _hist(src=HIS, start=D(10, 28), end=D(11, 26), table=True, state=None, force=False, fail=None):
    fn = _fn(history, src, "run_news_days")
    calls, out = [], io.StringIO()

    def day(d, seen, trading):
        calls.append((d, seen, trading))
        if fail and len(calls) == 2:
            raise fail
        return {"n": 3, "new": 2, "ok": True}
    st = state or {"news_seen": {}, "news_days": {}}
    with mock.patch.dict(fn.__globals__, {"news_exists": lambda cur: table, "load_closed": lambda cur: set(), "load_state": lambda cur: st,
                                          "collect_news_day": day, "tw_now": lambda: TM(11, 30, 23)}), \
            mock.patch.object(db, "connect", lambda: T53.NCur([])), contextlib.redirect_stdout(out):
        ok = fn(start, end, force)
    return ok, calls, out.getvalue()


def check_history(src=HIS):
    ok, calls, out = _hist(src)
    head = "\n📰 重大訊息（依日期）：2026-10-28 ～ 2026-11-26 共 30 天，略過已收過 0 天，待查 30 天；⏱️  預估約 1.8 分鐘\n"
    ok2, c2, out2 = _hist(src, end=D(11, 30))
    st = {"news_seen": {"TWSE": {D(11, 27), D(11, 29)}, "TPEx": {D(11, 27)}}, "news_days": {D(11, 28): (D(11, 30), 0)}}
    ok3, c3, out3 = _hist(src, D(11, 26), D(11, 29), state=st)
    ok4, c4, _ = _hist(src, D(11, 26), D(11, 29), state=st, force=True)
    ok5, c5, out5 = _hist(src, table=False)
    stops = [_hist(src, fail=e) for e in (FetchError("x"), SchemaError("y"), RuntimeError("z"))]
    return (ok and out == head + "🎉 補抓完成！查了 30 天，新增 60 筆；網站資料請再執行 python3 -m twstock export\n"
            and [c[0] for c in calls] == [D(10, 28) + timedelta(days=i) for i in range(30)] and all(c[1] == D(11, 30) for c in calls)
            and [c[2] for c in calls[:5]] == [True, True, True, False, False]
            and ok2 and c2[-1][0] == D(11, 29) and out2.startswith("  ℹ️  今天（2026-11-30）的公告還沒結束，只查到 2026-11-29\n\n📰")
            and [c[0] for c in c3] == [D(11, 26), D(11, 29)] and "共 4 天，略過已收過 2 天，待查 2 天" in out3 and len(c4) == 4
            and not ok5 and c5 == [] and out5 == "❌ 尚未建立 material_news，請先執行 python3 -m twstock setup-db\n"
            and all(not s[0] and len(s[1]) == 2 for s in stops)
            and stops[0][2].endswith("❌ 在 2026-10-29 停止：疑似被限流封鎖或連線失敗（x）\n   等 30 分鐘以上，再用 --start 2026-10-29 接續（已寫入的公告不會重複）\n")
            and stops[1][2].endswith("❌ 在 2026-10-29 停止：官方回應格式不符（y），需要修改程式\n") and stops[2][2].endswith("❌ 在 2026-10-29 停止：z\n")
            and all(x not in _grab_py(src, "run_news_days") for x in ("write_run", "INSERT", "export_all", "notify")))


def check_cli(main=MAIN):
    m = re.search(r'choices=\[(.*?)\]', main[main.index('s = sub.add_parser("history"'):])
    ch = [x.strip().strip('"') for x in m.group(1).split(",")]
    return (ch.index("news") == ch.index("amount") + 1 == ch.index("tpex_index") - 1 and USAGE in main
            and main.index(USAGE) == main.index("--only balance") + main[main.index("--only balance"):].index("\n") + 1
            and "news = 重大訊息（依日期查公開資訊觀測站）" in main)


def test_history():
    assert check_history() and check_cli()
    seen = []
    with mock.patch.object(history, "run_news_days", lambda s, e, f: (seen.append((s, e, f)), True)[1]), \
            mock.patch.object(history, "load_status", lambda *a: 1 / 0), contextlib.redirect_stdout(io.StringIO()):
        assert history.run_history(D(10, 28), D(11, 26), datasets=("news",)) is True and seen == [(D(10, 28), D(11, 26), False)]
    with mock.patch.object(history, "run_news_days", lambda *a: False), contextlib.redirect_stdout(io.StringIO()):
        assert history.run_history(D(10, 28), D(11, 26), datasets=("news", "pe")) is False
    assert history.NEWS == "news" and "news" not in history.ALL_DATASETS
    args = Namespace(only=["news"], start=D(10, 28), end=D(11, 26), force=False, no_revenue=False, delay=0.0)
    with mock.patch.object(db, "acquire_lock", lambda: None), mock.patch.object(history, "run_history", lambda *a, **k: 1 / 0), \
            contextlib.redirect_stdout(io.StringIO()) as buf:
        assert cli.cmd_history(args) == 1 and "另一個收集程序正在執行" in buf.getvalue()


# ─── check（驗收 39～41）────────────────────────────────────────
def check_line(src=HEA):
    fn = _fns(health, src, ("news_gaps", "news_line"))[1]
    head = "重大訊息最後成功：上市 2026-12-21（出表 12/21，發言日 12/18，94 筆）、上櫃 2026-12-21（出表 12/21，發言日 12/18，57 筆）"
    t, ns, rec = D(12, 21), T53._ns(), T53.REC
    days = {D(12, 19): (D(12, 21), 58), D(12, 18): (D(12, 21), 100), D(12, 4): (D(12, 7), 3)}
    nd = "；依日期補抓最後成功：2026-12-21（12/18、12/19，共 158 筆）"
    return (fn(ns, rec, t, CLOSED) == head and fn(ns, rec, t, CLOSED, days={}) == head and fn(ns, rec, t, CLOSED, days=None) == head
            and fn(ns, rec, t, CLOSED, days=days) == head + nd
            and fn(T53._ns((D(12, 4),)), rec, t, CLOSED, days=days) == head + nd + "；⚠️ 近 30 天漏收：上市 12/04" + GAP_TAIL
            and fn(T53._ns((D(12, 4),)), rec, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04" + GAP_TAIL
            and fn((False, {}), {}, t, CLOSED, days=days) == "重大訊息：尚未建立資料表，請執行一次 python3 -m twstock setup-db")


def test_line():
    assert check_line()
    now = TM(12, 21, 10)
    days = health.due_days(now, 20, CLOSED)
    snap = t3._full_snapshot(days)
    st = {"alerts_at": TM(12, 18, 19), "events_to": days[-1], "news": T53.REC}
    (t0, rc0), (t1, rc1) = (health.check_report(days, snap, now, {**st, "news_days": x}, CLOSED, news=T53._ns((D(12, 4),))) for x in ({}, {D(12, 18): (D(12, 21), 9)}))
    assert rc0 == rc1 == 0 and t1 == t0.replace("；⚠️ 近 30 天漏收", "；依日期補抓最後成功：2026-12-21（12/18，共 9 筆）；⚠️ 近 30 天漏收", 1) and t1 != t0


# ─── 畫面、文件、用詞（驗收 42～44）────────────────────────────────
def check_screen(stk=STK, app=APP):
    full = re.search(r"full = '(.*?)';", _grab(stk, "mnCard")).group(1)
    return (full == FULL and f"起收錄${{g ? '；' + g : ''}}{TAIL}</div>" in _grab(stk, "mnCard") and f"起收錄${{gaps}}{TAIL}</div>" in _grab(app, "newsBoard")
            and "無法補" not in _grab(stk, "mnCard") + _grab(app, "newsBoard")
            and all(w not in _grab(stk, "mnCard") + _grab(app, "newsBoard") for w in (".at(", "replaceAll", "||=", "&&=", "??=")))


def test_screen_and_docs():
    assert check_screen()
    for f in ("app.js", "stock.js"):
        v = hashlib.sha1((SITE / f).read_bytes()).hexdigest()[:8]
        assert f"{f}?v={v}" in HTML, f"index.html 要改成 {f}?v={v}"
    for s in ("app.css?v=0a9730e8", "tools.js?v=d58eff06", "help.js?v=c6678b8f", "compare.js?v=baeaa7e1"):
        assert s in HTML, s
    assert "app.js?v=8437a8c1" not in HTML and "stock.js?v=d889075b" not in HTML and HTML.count("https://") == 2
    r53 = next(l for l in README.splitlines() if l.startswith("- 第 53 輪重大訊息"))
    r54 = next(l for l in README.splitlines() if l.startswith("- 第 54 輪重大訊息補漏收："))
    assert "（官方每次只提供一天的公告；依日期補抓見下一行）" in r53 and r53.endswith("；超過 14 天的漏收 `collect --catch-up` 無法補，要用 `history --only news`。")
    for s in ("t05st02", "news_days", "14", "只新增、不覆蓋", "history --only news", "興櫃", "DR", "collect_runs", "⚠️", "check"):
        assert s in r54, s
    assert not re.search(r"第 (?!54 輪)\d+ 輪", r54) and "python3 tests/test_iter54.py" in README and "- 第 54 輪（" in ITER
    sec = DBL[DBL.index("### material_news"):DBL.index("UQ_material_news")]
    for s in ("第 54 輪起另以公開資訊觀測站 `t05st02` 依日期補抓", "符合條款；依日期補抓新增的列為 NULL", "事實發生日；依日期補抓新增的列為 NULL",
              "依日期補抓新增的列：查詢的日期（= 發言日）", "依日期補抓只新增、不更新既有列"):
        assert s in sec, s
    assert "無法回補歷史" not in sec


def _segs(src=NEWS, cat=CAT, hea=HEA, his=HIS, main=MAIN, stk=STK, app=APP):
    segs = [src[src.index(MARK):], _grab_py(hea, "news_line"), _grab_py(hea, "news_covered"), _grab_py(his, "run_news_days"), USAGE]
    segs += [l for f in (cat, hea, his, main, FET, stk, app) for l in f.splitlines() if "第 54 輪" in l]
    segs += [_grab(stk, "mnCard"), _grab(app, "newsBoard")]
    segs += [l for l in README.splitlines() if l.startswith(("- 第 54 輪重大訊息補漏收", "- 第 53 輪重大訊息"))]
    segs += [DBL[DBL.index("### material_news"):DBL.index("UQ_material_news")], next(l for l in ITER.splitlines() if l.startswith("- 第 54 輪（"))]
    return "\n".join(segs).replace("借券賣出", "")


def check_words(src=NEWS):
    seg = _segs(src)
    return all(w not in seg for w in ADVICE)


def test_words():
    assert check_words()


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────
def test_contrast():
    rows = [
        ("不排除興櫃", check_fixture, NEWS, '_MOPS_MARKET = {"sii": "TWSE", "otc": "TPEx"}', '_MOPS_MARKET = {"sii": "TWSE", "otc": "TPEx", "rotc": "TPEx"}'),
        ("不排除 DR", check_fixture, NEWS, 'row[5].get("apiName") == "t59sb01_detail"', 'row[5].get("apiName") == "x"'),
        ("不過濾前一日的列", check_fixture, NEWS, " or (sd is not None and sd != d)", ""),
        ("主旨不 strip", check_fields, NEWS, '(str(x or "").strip() for x in row[2:5])', '(str(x or "") for x in row[2:5])'),
        ("去重不正規化", check_fields, NEWS, 'unicodedata.normalize("NFKC", s).casefold()', "s"),
        ("不檢查欄名順序", check_fields, NEWS, " != _MOPS_TITLES", " is None"),
        ("MERGE 加 WHEN MATCHED", check_collect, NEWS, "                    WHEN NOT MATCHED THEN INSERT",
         "                    WHEN MATCHED THEN UPDATE SET out_date = s.speak_date\n                    WHEN NOT MATCHED THEN INSERT"),
        ("不是 isolated", check_collect, NEWS, "json=body, isolated=True)", "json=body)"),
        ("交易日 0 筆也記錄", check_collect, NEWS, '"ok": not (trading and zero)}', '"ok": True}'),
        ("昨天不排除", check_plan, CAT, "(x < today - timedelta(days=1) or not plan[\"news\"])", "(x < today or not plan[\"news\"])"),
        ("只回看 7 天", check_plan, CAT, "range(14, 0, -1)", "range(7, 0, -1)"),
        ("起點不設", check_plan, CAT, "lo is not None and x >= lo and ", ""),
        ("covered 只看一個市場", lambda h: check_plan(hea=h), HEA, 'all(d in seen.get(mk, ())', 'any(d in seen.get(mk, ())'),
        ("失敗不停", lambda c: check_isolation(c) == [], CAT, "            break\n        nd[\"new\"]", "            continue\n        nd[\"new\"]"),
        ("news_days 進 undated_errors", lambda c: check_isolation(c) == [], CAT, '"industry", "chains")]', '"industry", "chains", "news_days")]'),
        ("changed 那行拿掉", lambda c: check_world(c) == [], CAT, '        changed = changed or bool((undated.get("news_days")', '        changed = changed and bool((undated.get("news_days")'),
        ("0 筆的日子也寫進 days", lambda c: check_world(c) == [], CAT, '        if got[0]["ok"]:\n', '        if True:\n'),
        ("load_state 取最舊", check_state, HEA, 'state["news_days"].setdefault(date', 'state["news_days"].__setitem__(date'),
        ("news_seen 只記最新一筆", check_state, HEA, 'state["news_seen"].setdefault(mk, set()).add(', 'state["news_seen"].__setitem__(mk, set()) or state["news_seen"][mk].add('),
        ("history 查到今天", check_history, HIS, "    if end >= today:", "    if end > today:"),
        ("history --force 也略過", check_history, HIS, "if force or not news_covered", "if not news_covered"),
        ("history 失敗不停", check_history, HIS, "            print(f\"❌ 在 {d} 停止：{e}\")\n            return False", "            print(f\"❌ 在 {d} 停止：{e}\")"),
        ("choices 放在最後", check_cli, MAIN, '"amount", "news", "tpex_index",', '"amount", "tpex_index",'),
        ("check 尾句仍寫無法回補", check_line, HEA, GAP_TAIL, "，漏收的日子無法回補"),
        ("依日期補抓取最早的抓取日", check_line, HEA, "on = max(v[0] for v in days.values())", "on = min(v[0] for v in days.values())"),
        ("畫面尾句仍寫無法補", check_screen, STK, TAIL[1:], "官方每次只提供一天的資料，沒收到的日子本站目前無法補"),
        ("今日卡尾句仍寫無法補", lambda a: check_screen(app=a), APP, TAIL[1:], "官方每次只提供一天的資料，沒收到的日子本站目前無法補"),
        ("用詞（清單中的任一詞）", check_words, NEWS, "  📰 依日期補抓重大訊息 {d}：", f"  📰 {sorted(ADVICE)[0]}依日期補抓重大訊息 {{d}}："),
    ]
    for name, check, src, old, new in rows:
        bad = T53._mut(src, old, new)
        try:
            ok = check(bad)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
