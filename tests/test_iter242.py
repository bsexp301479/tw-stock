"""第 242 輪：只漏台指期時的因子增減（R1319）、補不回來的期貨不叫人再跑（R1320）、
不能儲存時分頁與篩選仍可用（R1321）、返回 ETF 列表（R1322）、選股連結被編碼（R1323）、名詞說明返回（R1324）。python3 tests/test_iter242.py"""
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter239 as T239  # noqa: E402
from test_iter207 import APP, HLP, _grab, _node  # noqa: E402
from twstock import export, health as H  # noqa: E402
from twstock.analysis import forecast as FC  # noqa: E402
from twstock.tradingcal import trading_days  # noqa: E402


def check_forecast():
    days = trading_days(date(2025, 1, 1), date(2026, 3, 31), set())
    lost = days[-2]
    oi = {d: {"foreign": (i * 37) % 101, "trust": (i * 53) % 97, "dealer": (i * 29) % 89} for i, d in enumerate(days)}
    tx = [d for d in days if d != lost]
    ch = [1 if (i * 7) % 5 > 2 else -1 for i in range(len(tx))]
    f = lambda o: FC.build_forecast(o, tx, ch, [lost])
    v = lambda r: {x["key"]: x["value"] for x in r["factors"]}
    a, b = f(oi), f({d: x for d, x in oi.items() if d != lost})
    F = lambda i: oi[days[i]]["foreign"]
    return ("gap" not in a and b["gap"] == [str(lost)] and v(a)["foreign_d1"] == F(-1) - F(-2) and v(b)["foreign_d1"] == F(-1) - F(-3)
            and v(a)["foreign_d5"] == F(-1) - F(-6) and a["backtest"]["to"] < str(lost))


def check_last():
    a = T239.line("futures", H.ABNORMAL, late=True)
    b = T239.line("futures", H.ABNORMAL, late=True, undated=1)
    c = T239.line("futures", H.ABNORMAL)
    d = dict(result=H.ABNORMAL, items=[H.Item("futures", "台指期", T239.D, H.ABNORMAL, 0, ("missing", ""))], days=[T239.D], n=10, undated=0, aux=[], offline=False, export="done", data_date=T239.D, nxt=T239.N, late=True)
    e, g = T239.C.last_lines(**d, gap=None), T239.C.last_lines(**d, gap=date(2026, 12, 1))      # QA242-2、QA242-4
    if "再部署" in e[1] or "資料缺口" in e[0] or "資料缺口" not in g[0] or "再部署" not in g[1]:
        return False
    return "不用再為它執行" in a and "請稍後再執行" not in a and all("請稍後再執行" in x and "不用再" not in x for x in (b, c))


def check_gaps():
    """QA242-3：12/30 沒有法人、12/31 只有法人先到，12/30 仍算缺口。"""
    D = [date(2026, 12, d) for d in (28, 29, 30, 31)]
    cur = SimpleNamespace(execute=lambda q: SimpleNamespace(fetchall=lambda: [(d,) for d in D]))
    return export.futures_gaps(cur, [str(d) for d in D[:3]], {D[0]: 1, D[1]: 1, D[3]: 1}) == [D[2]] and export.futures_gaps(cur, [], {}) == []


def check_store(app=APP):
    """存不進去：一般設定留在記憶體，自選、持股、最近看過不留；之後存得進去就以儲存的為準。"""
    o = _node("""let bad = true; const S = {}; const localStorage = { getItem: k => S[k] ?? null, setItem(k, v) { if (bad) throw 1; S[k] = v; } };
""" + _grab(app, "localStore") + """
const w = (k, v) => { localStore(k, null, v); return localStore(k, 'x'); };
const out = ['mkt', 'watch', 'hold', 'seen'].map(k => w(k, 'a')); bad = false; out.push(w('mkt', 'b')); S['tw.mkt'] = 'c'; out.push(localStore('mkt', 'x'));
console.log(JSON.stringify(out));""")
    return o is None or o == ["a", "x", "x", "x", "b", "c"] or o


def check_screen_url(app=APP):
    line = next(l for l in app.split("\n") if "R1323" in l)
    o = _node("""const out = []; let location; const history = { state: 1, replaceState(a, b, u) { location.hash = u; } };
const f = h => { location = { hash: h }; """ + line + """
  return location.hash; };
console.log(JSON.stringify(['#/rank/screen%3Fs%3D3%26pe%3D15', '#/rank/screen?s=3&g=A%26B', '#/rank/screen%3Fx%3D%', '#/rank/screen%3Fg%3DA%2526B'].map(f)));""")
    return o is None or o == ["#/rank/screen?s=3&pe=15", "#/rank/screen?s=3&g=A%26B", "#/rank/screen%3Fx%3D%", "#/rank/screen?g=A%26B"] or o


def check_route(app=APP, hlp=HLP):
    return ("(page === 'etf' && k && !arg && App.redraw !== App.nav ? '?' : arg, page === 'help' ? scrollAt[k] != null : sub)" in app and "const k = fresh === true ? null : history.state?.k;" in app
            and "location.hash === c) route(/^#\\/(etf|help|today\\/ov$)/.test(c));" in app and "if (id && back !== true) requestAnimationFrame(" in hlp)


def test_all():
    for f in (check_forecast, check_last, check_gaps, check_store, check_screen_url, check_route):
        r = f()
        assert r is True, (f.__name__, r)


if __name__ == "__main__":
    test_all()
    print("OK")
