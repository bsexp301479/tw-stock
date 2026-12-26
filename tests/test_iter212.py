"""第 212 輪測試：交易日不到 20 天時匯出的說明（R1227）、ETF 行情晚一天的持股與今日頁（R1228）、選股寫本益比資料日（R1229）、Safari 清除資料的提醒（R1230）、ETF 列表標籤（R1231）。純函式，不連網、不連資料庫。
執行：python3 tests/test_iter212.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter42 as T42  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402

APP, STK, EXP, CSS = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/app.js", "site/stock.js", "twstock/export.py", "site/app.css"))
FN = ("fmt", "sgn", "cls", "md", "holdSum", "holdEx", "holdY", "holdP", "holdCalc", "holdAll")


def check_hold(app=APP):
    """股票 12/24、上市 ETF 停在 12/23、上櫃 ETF 12/24：0050 不計入今日損益、市值照算；日期相同時和原本一樣。"""
    o = _node("const window = {};\n" + T42.TOOLS + "\n".join(_grab(app, n) for n in FN) + """
const holdSp = () => '', holdCut = () => '', holdKind = (c, x, e) => e ? 'e' : 's';
const run = dates => { const L = { date: '2026-12-24', stocks: { 2330: { c: 2120, ch: 55 } }, etfs: { dates, rows: { '0050': { m: 'TWSE', c: 87.05, ch: -3.4, p: -3.76 }, '00679B': { m: 'TPEx', c: 26, ch: 0.1, p: 0.4 } } } };
  const V = holdCalc(L, ['2330', '0050', '00679B'], { 2330: [1000, 200000], '0050': [1000, 8000], '00679B': [1000, 2600] }, null, '2026-12-25');
  return [Number(V.all.d), V.all.k, V.all.old || '', V.e.rows.map(r => r.dt), Number(V.all.v), holdAll(V).replace(/<[^>]+>/g, '').split('）').slice(1).join('）')]; };
console.log(JSON.stringify([run({ TWSE: '2026-12-23', TPEx: '2026-12-24' }), run({ TWSE: '2026-12-24', TPEx: '2026-12-24' }), run(undefined)]));""")
    if o is None:
        return True
    if o == "ERR":
        return o
    a, b, c = o
    return (a[:4] == [5510000, 1, "2026-12-23", ["12/23", ""]] and "行情尚未更新 1 檔；其中有 ETF 是 12/23 的收盤" in a[5]
            and b[:4] == [5170000, 0, "", ["", ""]] and b == c and a[4] == b[4]) or o


def check_day(stk=STK):
    """ETF 頁首：行情較舊時不寫當天的大盤；股票不受影響。"""
    o = _node(_grab(stk, "dayHTML") + """
const cls = () => '', sgn = String, md = d => d.slice(5), dayOf = md, esc = String;
const App = { latest: { date: '2026-12-24', index: { TAIEX: { date: '2026-12-24', p: 2.06 } }, etfs: { dates: { TWSE: '2026-12-23', TPEx: '2026-12-24' } } } };
console.log(JSON.stringify([dayHTML('TWSE', '', true), dayHTML('TPEx', '', true) !== '', dayHTML('TWSE', '', false) !== '']));""")
    return o is None or o == ["", True, True] or o


def check_lag(app=APP):
    """選股頁：本益比資料日取自 status.datasets，舊檔沒有這一段時不寫。"""
    ln = next(x for x in app.split("\n") if x.startswith("  const lag = [['借券'"))
    o = _node("const f = (L, S) => {\n" + ln + "\n return lag[2]; };\n" + """
console.log(JSON.stringify([f({ status: { datasets: [{ k: 'prices.TWSE', d: 'a' }, { k: 'pe.TWSE', d: '2026-12-24' }, { k: 'pe.TPEx', d: '2026-12-23' }] } }, {}), f({}, {})]));""")
    return o is None or o == [["本益比、殖利率", [["TWSE", "2026-12-24"], ["TPEx", "2026-12-23"]]], ["本益比、殖利率", []]] or o


def check_days(exp=EXP):
    """交易日不到 20 天就停下並說明，20 天可以。"""
    m = re.search(r"    if len\(dates\) < 20:.*?\n(        raise SystemExit\(.*?\))\n    latest_date", exp, re.S)
    if not m:
        return "沒有檢查"
    code = "if len(dates) < 20:\n" + m[1]
    try:
        exec(code, {"dates": [1] * 20})
    except SystemExit:
        return "20 天也停"
    try:
        exec(code, {"dates": [1] * 10})
    except SystemExit as e:
        return "只有 10 個交易日" in str(e) and "history" in str(e)
    return "10 天沒有停"


def check_safari(app=APP):
    bak = app[app.index("const BAK_HTML"):app.index("const bakName")]
    return "使用 Safari 滿 7 天而沒有點過這個網站" in bak and "請不時備份" in bak and app.count("Safari 可能自動清掉久未點過的網站資料") == 1


def check_pill(css=CSS):
    return ".etf-tbl td.nm .pill{display:table;border-collapse:separate;border-spacing:0;" in css


CHECKS = (check_safari, check_pill, check_hold, check_day, check_lag, check_days)


def test_all():
    for f in CHECKS:
        r = f()
        assert r is True, (f.__name__, r)


def test_contrast():
    for f, s, a, b in ((check_hold, APP, "od && od < L.date ? od : undefined", "undefined"),
                       (check_hold, APP, "const dt = old ? md(old) : e ?", "const dt = e ?"),
                       (check_day, STK, "  if (etf && L.etfs?.dates?.[mkt] < L.date) return '';", ""),
                       (check_lag, APP, "/^pe\\./.test(x.k)", "x.k"),
                       (check_safari, APP, "，請不時備份。", "。"),
                       (check_days, EXP, "if len(dates) < 20:", "if len(dates) < 5:")):
        assert s.count(a) == 1, (a, s.count(a))
        assert f(s.replace(a, b)) is not True, a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
