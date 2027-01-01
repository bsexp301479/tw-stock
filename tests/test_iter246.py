"""第 246 輪測試：第 217～245 輪改過、改壞時沒有測試會發現的行為。不連網、不連資料庫。執行：python3 tests/test_iter246.py"""
import contextlib
import copy
import io
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter03 as T3  # noqa: E402
import test_iter04 as T4  # noqa: E402
import test_iter41 as T41  # noqa: E402
import test_iter215 as T215  # noqa: E402
import test_iter237 as T237  # noqa: E402
from test_iter205 import BASE, STK  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export as X  # noqa: E402
from twstock.analysis import forecast as FC  # noqa: E402
from twstock.collectors import daily, futures as F  # noqa: E402
from twstock.fetch import SchemaError  # noqa: E402
from twstock.tradingcal import trading_days  # noqa: E402

APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")


def raises(f, *a):
    try:
        f(*a)
    except SchemaError:
        return True
    return False


def check_futures():
    """T246-1：期貨、期貨法人寫入後一定要 commit（官方只給最新一天，沒存到就補不回來）；每晚收集不問原網站；不在範圍內的日子不寫。"""
    oi9 = [{**T237.OI, "ContractCode": c, "Item": w} for c in F.API_INSTI_NAME for w in F.INVESTOR]
    for fn, merge in ((F.collect_futures, "merge_futures"), (F.collect_futures_institutional, "merge_futures_institutional")):
        log = []
        conn = mock.MagicMock()
        conn.commit = lambda: log.append("commit")

        def req(method, url, **k):
            if "openapi" not in url:
                log.append("原網站")
                return SimpleNamespace(content=b"")
            return oi9 if F.API_INSTI in url else T237.DAY6
        with mock.patch.object(F, "request", req), mock.patch.object(F.db, "connect", lambda: conn), mock.patch.object(F, "load_closed", lambda c: set()), \
                mock.patch.object(F, merge, lambda c, rows: log.append(len(rows))), contextlib.redirect_stdout(io.StringIO()):
            n = fn(date(2026, 12, 28), date(2026, 12, 31))
            if log != [n, "commit"] or n != {"merge_futures": 6}.get(merge, 9):
                return fn.__name__, log
            log.clear()
            if fn(date(2026, 12, 28), date(2026, 12, 30)) != 0 or log:
                return fn.__name__, "範圍外", log
    return True


def check_run():
    """T246-2：整段收集跑一次。期貨的期限是下一個交易日中午；還缺別的資料時要請人再執行；有法人資料的日子不判臨時休市；較早的缺口要印。"""
    def go(now, skip=("futDataDown",), prep=None):
        w = T3.World(T3.D(10, 30))
        w.publish(T3.FIRST_DAY, *skip)
        if prep:
            prep(w)
        return T3.run_world(w, now)[1]
    soon, late = "最晚 11/03 中午前要收到", "這天的期貨多半已補不回來"
    for now, a, b in ((T3.T(11, 2, 22, 30), soon, late), (T3.T(11, 3, 11, 59), soon, late), (T3.T(11, 3, 12), late, soon)):
        o = go(now)
        if a not in o or b in o:
            return now, o[-400:]
    only, more = go(T3.T(11, 3, 12)), go(T3.T(11, 3, 12), ("futDataDown", "BFI82U"))
    if "不用再為它執行" not in only or "不用再為它執行" in more or "2 項沒有收到" not in more:
        return "還缺別的", more[-400:]
    no = ("futDataDown", "futContractsDateDown", "MI_INDEX", "dailyQuotes")
    had = lambda k: lambda w: w.rows[k].update({T3.FIRST_DAY: T3.Row(700)})
    shut = ["判定為臨時休市" in go(T3.T(11, 3, 12), no, p) for p in (None, had("insti.TPEx"), had("margin.TWSE"), had("futures_oi"))]
    if shut != [True, False, False, False]:
        return "臨時休市", shut
    old = trading_days(T3.D(9, 28), T3.D(10, 9), T3.CLOSED)[-1]
    o = go(T3.T(11, 2, 22, 30), (), lambda w: w.rows["sbl.TWSE"].pop(old))
    return ("更早還有缺口" in o and f"{old:%m/%d}" in o) or ("缺口", o[-400:])


def check_official():
    """T246-3：官方回應不對時不寫入：上櫃法人一成以上對不上、外資持股與漲跌家數空值、融資金額單位改了、上櫃行情給前一天。"""
    d, saved = date(2026, 12, 31), []
    row = ["3085"] + ["0"] * 23
    for i, v in {4: 500, 7: 100, 10: 600, 11: 150, 12: 50, 13: 100, 16: 20, 19: 10, 22: 30, 23: 730}.items():
        row[i] = str(v)
    swap = row[:]
    swap[10], swap[13] = row[13], row[10]
    insti = lambda bad: {"tables": [{"data": [[str(3000 + i), *(swap if i < bad else row)[1:]] for i in range(20)]}]}
    with mock.patch.object(daily, "request", lambda *a, **k: insti(3)):
        if not raises(daily.fetch_tpex_insti, d):
            return "上櫃法人"
    with mock.patch.object(daily, "request", lambda *a, **k: insti(2)):
        if len(daily.fetch_tpex_insti(d)) != 20:
            return "上櫃法人 1 成以內"
    with mock.patch.object(daily, "_save", lambda *a: saved.append(a)):
        q = [{"stock_code": str(1100 + i), "issued": 1000, "fh_shares": None} for i in range(5)]
        with mock.patch.object(daily, "fetch_qfii", lambda *a: q):
            if not raises(daily._collect_key, "qfii.TWSE", d, {}):
                return "外資持股"
        b = {"up": None, "up_limit": 1, "down": 1, "down_limit": 1, "flat": 1}
        with mock.patch.object(daily, "fetch_tpex_breadth", lambda *a: b):
            if not raises(daily._collect_key, "breadth.TPEx", d, {}):
                return "漲跌家數"
    tot, tp = copy.deepcopy(T4.TW_MARGIN_TOTAL), copy.deepcopy(T4.TPM_SUMMARY)
    tot["data"][2][0], tp[1][1] = "融資金額(元)", "融資金(元)"
    with mock.patch.object(T4, "TW_MARGIN_TOTAL", tot):
        if not raises(daily.parse_twse_margin, T4._tw_margin()) or not raises(daily.parse_tpex_margin, T4._tp_margin(summary=tp)):
            return "融資金額單位"
    old = {"date": "20261230", "tables": [{"fields": ["代號"], "data": [["3085"]]}]}
    with mock.patch.object(daily, "request", lambda *a, **k: old), mock.patch.object(daily, "tw_now", lambda: datetime(2026, 12, 31, 18)), contextlib.redirect_stdout(io.StringIO()):
        if daily._tpex_tables("afterTrading/dailyQuotes", d):
            return "上櫃給前一天"
    return not saved


def check_export():
    """T246-4：整段匯出：這次收到的營收只標資料日當天收到的；面額變更的張數倍數；淨值比一年位置；期貨缺口有交給籌碼因子。"""
    D, got = T215.DAYS, []
    seen = lambda d: datetime(d.year, d.month, d.day, 20)
    rev = [(c, 2026, 1, 500, 1.0, 30.0, seen(d), None, None) for c, d in (("1111", D[-1]), ("2222", D[-2]))]

    class Cur(T215.Cur):
        T = (("index_code = 'TAIEX' ORDER BY trade_date", [(d,) for d in D]), ("FROM monthly_revenue m JOIN", rev),
             ("FROM price_events", [("2222", D[10], "面", 180.0, 45.0, "twse", None, None, None, None)]), *T215.Cur.T)
    have = [d for d in D if d != D[20]]
    n = len(have)
    fut = {"id": "TX", "name": "台指期近月", "d": [str(d) for d in have], "m": ["202602"] * n, **{k: [1.0] * n for k in ("o", "h", "l", "c", "ch", "v", "oi")}, "night": None}
    load = {**T215.LOAD, "_load_valuation": (None, {"1111": {"pb": [100, 1.0, 1.6]}}, None, {}, {"2222": [(d, 50.0, None, None) for d in D]}), "_load_futures": fut, "load_oi": {d: {"foreign": 1, "trust": 1, "dealer": 1} for d in have}}
    with T3.tempfile.TemporaryDirectory() as t, contextlib.ExitStack() as es, contextlib.redirect_stdout(io.StringIO()):
        for k, v in load.items():
            es.enter_context(mock.patch.object(X, k, return_value=v))
        es.enter_context(mock.patch.object(X, "build_forecast", lambda *a: got.append(a)))
        es.enter_context(mock.patch.object(X, "SITE_DATA_DIR", Path(t)))
        es.enter_context(mock.patch.object(X.db, "connect", return_value=mock.Mock(cursor=Cur)))
        X.export_all()
        L, S, b = (json.loads((Path(t) / f).read_text(encoding="utf-8")) for f in ("latest.json", "screen.json", "stocks/2222.json"))
    r = ([L["stocks"][c].get("rvn") for c in ("1111", "2222")], b.get("ck"), S["pbp"][S["codes"].index("1111")], list(got[0][3]) if len(got[0]) > 3 else None)
    return r == ([[202601, 30.0], None], [[str(D[10]), 4, 0, 1]], 99, [D[20]]) or r


def check_cross():
    """T246-5：期貨缺一天：缺口前 1 天（下一交易日跨過去）和之後 5 天（5 日增減跨過去）都不拿來訓練，共少 6 天。"""
    days = trading_days(date(2025, 1, 1), date(2026, 3, 31), set())
    lost = days[-20]
    have = [d for d in days if d != lost]
    oi = {d: {"foreign": (i * 37) % 101, "trust": (i * 53) % 97, "dealer": (i * 29) % 89} for i, d in enumerate(have)}
    ch = [1 if (i * 7) % 5 > 2 else -1 for i in range(len(have))]
    a, b = (FC.build_forecast(oi, have, ch, g)["backtest"]["n"] for g in ((), [lost]))
    return a - b == 6 or (a, b)


def check_site(app=APP):
    """T246-6：選股「這次收到營收」的方向；去年有一檔現金股利拆不開時，不能寫「去年全年」；換日後選股列重算。"""
    cond = next(x for x in app.split("\n") if x.startswith("  { id: 'rvn',"))
    row = next(x for x in app.split("\n") if "第 230 輪：選股列記著" in x)
    o = _node(BASE + re.search(r"^const dvYear = .*$", STK, re.M).group(0) + "\n" + _grab(app, "holdDv") + "\n" + _grab(app, "holdDvHTML") + "\nconst [C] = [" + cond + """
]; const D = (d, c) => ({ d, c, t: '息' }); App.latest.date = '2027-05-03';
const V = o => { App.stockCache = o; return { s: { rows: Object.keys(o).map(c => ({ c, h: [1000, 1], v: 100n, T: 100n, x: { n: c } })) }, e: { rows: [] }, all: {} }; };
const A = { 甲: { dv: [D('2026-06-11', 6)], dvy: { y: [[2026, 8, 0, 2]] } } }, f = o => holdDvHTML(V(o)).replace(/<[^>]*>/g, '').includes('2026 年全年 8,000 元');
const twParts = t => ({ date: t }), day = t => { App.now = () => t; App.rows = App.rows || [1]; """ + row + """
  return !!App.rows; };
console.log(JSON.stringify([C.f({ rvn: [202612, 5] }), C.f({}), f(A), f({ ...A, 乙: { dv: [D('2026-08-01', null)], dvy: { y: [] } } }), (App.rowD = 'a', day('a')), day('b'), day('b')]));""")
    return o is None or o == [True, False, True, False, True, False, True] or o


def check_save():
    """T246-7：平均成本頁的按鈕 → 持股：股數與成本（分）要和畫面寫的一樣。2,000 股 35.20 ＋ 219 股 45.46（手續費 14 元）= 2,219 股、36.22。"""
    st = {**T41._st("e", [("35.20", "2000"), ("45.46", "219")]), "h": "35.2|2000"}
    o = _node(T41._js("""
const st = %s; let H = { '0056': [2000, 3520], '2330': [1, 2] };
globalThis.holdLoad = () => JSON.parse(JSON.stringify(H)); globalThis.holdSave = h => !!(H = h);
App.latest.sp = App.latest.cr = undefined; TL.info = { code: '0056' }; TL.ac = st; tlHold = () => {};
const h = tlAcOut(st, { code: '0056' }, '2026-12-31'), m = h.match(/id="tlAcS" data-n="([^"]*)" data-k="([^"]*)">([^<]*)</);
if (m) tlAcSave({ dataset: { n: m[1], k: m[2] } }); console.log(JSON.stringify([m && m[3], H]));""" % json.dumps(st)))
    return o is None or o == ["改成 2,219 股、36.22", {"0056": [2219, 3622], "2330": [1, 2]}] or o


def test_all():
    for f in (check_futures, check_run, check_official, check_export, check_cross, check_site, check_save):
        r = f()
        assert r is True, (f.__name__, r)


if __name__ == "__main__":
    test_all()
    print("OK")
