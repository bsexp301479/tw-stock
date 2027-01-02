"""第 209 輪測試：收集程式遇到官方異常回應（營收年增過大、處置與除權息欄名改變、法人欄位錯位、行情只收到一部分），
以及手機的選股條件欄位置、表格右緣淡出。
用法：python3 tests/test_iter209.py"""
import contextlib
import io
import json
import re
import sys
from datetime import date
from pathlib import Path
from unittest import mock

import pyodbc

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter176 as t176  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402
from twstock.collectors import alerts, catchup, daily, events, revenue  # noqa: E402
from twstock.fetch import FetchError, SchemaError  # noqa: E402

APP, CSS = (Path(ROOT, "site", p).read_text(encoding="utf-8") for p in ("app.js", "app.css"))
SRC = {m: Path(m.__file__).read_text(encoding="utf-8") for m in (alerts, catchup, daily, events, revenue)}


def load(m, a=None, b=None):
    """模組原始碼換掉一段後重新執行，回傳新的命名空間（反證用）。"""
    s = SRC[m]
    if a is not None:
        assert s.count(a) == 1, (a, s.count(a))
        s = s.replace(a, b)
    ns = {"__name__": m.__name__, "__package__": m.__package__, "__file__": m.__file__}
    exec(compile(s, m.__file__, "exec"), ns)
    return ns


def raises(kind, fn, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            fn(*a)
        except kind as e:
            return str(e) or True
    return None


# ─── R1209 ───
def check_pct(ns):
    p = ns["_pct"]
    return [p("110000000"), p("-100000000"), p("99999999.99"), p("99999999.994"), p("25266600.123"), p("-12.345"), p(""), p(None)] == [None, None, 99999999.99, None, 25266600.12, p("-12.345"), None, None]


def check_guard(ns):
    """放不進欄位的值只影響那個資料集；斷線仍往外丟（由上層說連不上資料庫）。"""
    return issubclass(pyodbc.DataError, ns["PARSE_ERRORS"]) and not issubclass(pyodbc.OperationalError, ns["PARSE_ERRORS"])


# ─── R1210 ───
def check_alerts(ns):
    good = {"Code": "2330", "Date": "1151228", "DispositionPeriod": "115/12/29～116/01/12", "Detail": "", "ReasonsOfDisposition": "x"}
    tp = {"SecuritiesCompanyCode": "3085", "Date": "1151228", "DispositionPeriod": "1151229~1160112", "DisposalCondition": "", "DispositionReasons": ""}
    ntc = [{"SecuritiesCompanyCode": "3085", "Date": "1151228", "TradingInformation": "x"}]

    def run(tw, tpx, notice=({"Code": "", "Date": ""},)):
        wrote = []
        ns["request"] = lambda m, u, **k: tw if "punish" in u else list(notice) if "announcement/notice" in u else tpx if "disposal" in u else ntc
        ns["fetch_twse_notice"], ns["write_alerts"] = (lambda *a: []), wrote.extend
        return raises(FetchError, ns["collect_alerts"]) or "", len(wrote)
    ren = {("StockNo" if k == "Code" else k): v for k, v in good.items()}
    warrant = {**good, "Code": "030001"}
    o = [run([good], [tp]), run([], []), run([ren], [tp]), run([{**good, "DispositionPeriod": "2026/12/28 至 2027/01/10"}], [tp]), run([warrant], [tp]), run([good], [{**tp, "Date": "2026-12-28"}])]
    return [bool(e) for e, _ in o] == [False, False, True, True, False, True] and [n for _, n in o] == [3, 1, 2, 2, 2, 2] and "上市處置股" in o[2][0] and "上櫃處置股" in o[5][0]


def check_events(ns):
    F = {}
    for k, v in ns["_SOURCES"].items():
        F[k] = [n for n in v[3] if n]

    def run(bad=None, rows=None):
        seen = []

        def req(m, url, **k):
            src = next(s for s, v in ns["_SOURCES"].items() if v[1] == url)
            f, r = list(F[src]), [["115/12/28", "2330", "100", "99", "息"][:len(F[src])]] if src in ("TWT49U", "TPEX_EX") else []
            if src == bad:
                f, r = (["改名"] + f[1:], r) if rows is None else (f, rows)
            seen.append(src)
            return {"fields": f, "data": r, "tables": [{"fields": f, "data": r}]}
        cur = mock.Mock()
        ns["request"], ns["db"] = req, mock.Mock(connect=lambda: mock.Mock(cursor=lambda: cur), to_json=json.dumps)
        return raises(SchemaError, ns["collect_events"], date(2026, 12, 22), date(2026, 12, 28)), cur.execute.called, len(seen) == len(F)
    e = run("TWT49U")
    later = run()                                                                                   # 失敗過後，下一次正常的收集不受影響
    d = run("TWT49U", [["2026-12-28", "2330", "100", "99", "息"][:len(F["TWT49U"])]])
    return bool(e[0]) and "TWT49U" in e[0] and e[1:] == (True, True) and later == (None, True, True) and bool(d[0]) and d[1:] == (True, True) and run("TWT49U", [])[0] is None


# ─── R1211 ───
def check_insti(ns):
    row = [""] * 24
    row[0], row[10], row[13], row[22], row[23] = "3085", "600", "100", "30", "730"
    row[4], row[7], row[11], row[12], row[16], row[19] = "500", "100", "150", "50", "20", "10"      # 第 243 輪 R1330：分項也要對得上
    tab = lambda *r: {"tables": [{"data": list(r)}]}

    def tp(*r):
        ns["request"] = lambda *a, **k: tab(*r)
        return raises(SchemaError, ns["fetch_tpex_insti"], date(2026, 12, 28))
    F = ["證券代號", "外陸資買賣超股數(不含外資自營商)", "外資自營商買賣超股數", "投信買賣超股數", "自營商買賣超股數", "三大法人買賣超股數"]

    def tw(*r):
        ns["request"] = lambda *a, **k: {"stat": "OK", "fields": F, "data": list(r)}
        return raises(SchemaError, ns["fetch_twse_insti"], date(2026, 12, 28))
    zero = ["3086"] + ["0"] * 23
    many = lambda k: [[str(1101 + i), "5", "1", "2", "-3", "4" if i < k else "5"] for i in range(20)]
    if tw(*many(2)) or not tw(*many(3)):                                                          # QA209-2：一成以內照存
        return False
    return [bool(x) for x in (tp(row), tp(row, zero), tp(row[:1] + ["新欄"] + row[1:]), tp(zero), tp(),
                              tw(["2330", "5", "1", "2", "-3", "5"]), tw(["2330", "", "", "", "", ""]), tw(["2330", "5", "1", "2", "-3", "6"]))] == [False, False, True, True, False, False, True, True]


# ─── R1212 ───
def check_part(ns):
    R, D = t176.t3.Row, t176.D
    A, B, now = D(10, 30), D(11, 2), t176.T(11, 2, 21, 30)
    snap = lambda n, m=1000: {"prices.TWSE": {A: R(1000), B: R(m)}, "prices.TPEx": {A: R(900), B: R(n)}}
    f = lambda s, t=now: ns["one_sided"](s, B, {}, t)
    with mock.patch.dict(ns, SITE_DATA_DIR=Path("/nonexistent")):
        return [f(snap(300)), f(snap(890)), f(snap(0)), f(snap(900, 200)), f(snap(300), t176.T(11, 3, 15, 0))] == [(B, "TWSE", "TPEx"), None, (B, "TWSE", "TPEx"), (B, "TPEx", "TWSE"), None]


# ─── R1213、R1214 ───
def check_cols(app=APP):
    m = re.search(r"\n( *if \(cols\.length && window\.matchMedia.*?\n.*?\n.*?)\n *const changed = ", app, re.S)
    if not m:
        return "找不到搬欄"
    o = _node("""const run = (mob, heads, n) => { const mk = a => ({ cells: a.map(t => ({ textContent: t, dataset: { k: t === '漲跌' ? 'p' : '' } })), append(...x) { this.cells = [...this.cells.filter(c => !x.includes(c)), ...x]; } });
const rows = [mk(heads), mk(heads)], o = heads[1] === '漲跌' ? 'p' : 'tv', cols = Array(n).fill('x'), window = { matchMedia: () => ({ matches: mob }) }, $ = () => ({ closest: () => ({ rows }) });
""" + m[1] + """
return rows.map(r => r.cells.map(c => c.textContent).join()); };
console.log(JSON.stringify([run(true, ['股票', '成交額', '收盤', '漲跌', '甲', '乙'], 2), run(false, ['股票', '成交額', '收盤', '漲跌', '甲'], 1), run(true, ['股票', '漲跌', '收盤', '成交額', '甲'], 1), run(true, ['股票', '成交額', '收盤', '漲跌'], 0), run(true, ['股票', '甲', '收盤', '漲跌', '成交額'], 1)]));""")
    return o is None or o == [[x] * 2 for x in ("股票,成交額,甲,乙,收盤,漲跌", "股票,成交額,收盤,漲跌,甲", "股票,漲跌,成交額,甲,收盤", "股票,成交額,收盤,漲跌", "股票,甲,成交額,收盤,漲跌")] or o


def check_fade(app=APP, css=CSS):
    return "querySelectorAll('#view .tbl-wrap:not(.panel-list)')" in _grab(app, "moreRight") and "{.w-m{display:table-cell}.w-c{display:none}}.tbl-wrap.more{-webkit-mask-image" in css


def check_main():
    """QA209-1、3：events 遇到欄位改變、任何指令遇到放不進欄位的值，都不印 Traceback，也不說連不上資料庫。"""
    from twstock import __main__ as M, db
    from twstock.collectors import events as ev
    o = []
    for e in (SchemaError("欄位改過"), pyodbc.DataError("22003", "overflow"), pyodbc.OperationalError("08001", "x")):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), mock.patch.object(db, "acquire_lock", lambda *a, **k: 1), mock.patch.object(db, "release_lock", lambda *a: None), \
                mock.patch.object(ev, "collect_events", mock.Mock(side_effect=e)), mock.patch.object(sys, "argv", ["twstock", "events", "--start", "2026-12-20"]):
            try:
                rc = M.main()
            except SystemExit as x:
                rc = x.code
        o.append((rc, "欄位改過" in buf.getvalue(), "放不進資料庫欄位" in buf.getvalue(), "連不上資料庫" in buf.getvalue(), "重跑" in buf.getvalue()))
    return o == [(1, True, False, False, False), (1, False, True, False, False), (2, False, False, True, False)] or o


def test_all():
    assert check_main() is True, check_main()
    assert check_pct(vars(revenue)) and check_guard(vars(daily))
    for m, f in ((alerts, check_alerts), (events, check_events), (daily, check_insti), (catchup, check_part)):
        assert f(load(m)) is True, f.__name__
    assert "part.n:,} 檔\" if part and part.n else" in SRC[catchup]
    assert check_cols() is True, check_cols()
    assert check_fade()


def test_contrast():
    for m, f, a, b in [(revenue, check_pct, " and -99999999.99 <= v <= 99999999.99", ""), (daily, check_guard, ", pyodbc.DataError)", ")"),
                       (alerts, check_alerts, "any(f not in data[0] for f in fields[:3]) or", ""), (alerts, check_alerts, "not got and any(is_valid", "False and any(is_valid"), (alerts, check_alerts, "not got and any(is_valid_stock_code(str(r.get(fields[0]) or \"\").strip()) for r in data)", "not got"),
                       (events, check_events, "    _BAD.clear()\n", ""), (events, check_events, "    if codes and all(", "    if False and all("), (events, check_events, "    if _BAD:\n", "    if False:\n"),
                       (daily, check_insti, "    elif bad:\n", "    elif False:\n"), (daily, check_insti, "len(bad) * 10 <= len(rows)", "len(bad) < 0"), (daily, check_insti, "    if rows and not any(r[\"total_net\"]", "    if False and not any(r[\"total_net\"]"),
                       (catchup, check_part, " and r.n >= med[mk] * health.COUNT_RATIO", "")]:
        try:
            r = f(load(m, a, b))
        except AssertionError:
            raise
        except Exception:  # noqa: BLE001 壞掉也算反證成立
            r = False
        assert r is not True, a
    for a, b in ((".matches && o", ".matches || o"), ("if (cols.length && window", "if (window")):
        if APP.count(a) == 1:
            assert check_cols(APP.replace(a, b)) is not True, a
    assert not check_fade(css=CSS.replace(".tbl-wrap.more{", ".watch .tbl-wrap.more{"))


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
