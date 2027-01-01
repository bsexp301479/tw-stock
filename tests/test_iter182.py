"""第 182 輪：背景分頁重新載入後回到原位（R1080）、同類股一欄（R1081，見 test_iter181）、比較頁連結（R1082）、提醒不重複（R1083）、自選表現的大盤同期（R1084）、近 14 天已除權息（R1085）、年初的股利減少（R1086）、比較頁缺指數（R1087）。

執行：python3 tests/test_iter182.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter178 import _grab, _node  # noqa: E402
from test_iter181 import PRE  # noqa: E402
from twstock.export import xr_recent  # noqa: E402

APP, STK, CMP = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/app.js", "site/stock.js", "site/compare.js"))


def check_re(app=APP):
    """離開時存位置與欄位組，讀回後清掉位置；自動重新載入的時間不會被離開時那一次蓋回舊值。"""
    o = _node("let store = {}; const sessionStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } }, scrollAt = { k1: 500 }, App = { reAt: 5, watchCols: 'hold' }, location = { reload: () => reloadSave() }, out = [], document = { documentElement: { style: {} } }, addEventListener = () => {};\n"
              + re.search(r"^const reloadSave = .*$", app, re.M)[0] + "\n" + _grab(app, "reloadKeep") + "\n" + _grab(app, "reloadBack") + """
reloadSave(); out.push(store['tw.re']); delete scrollAt.k1; App.watchCols = undefined; reloadBack(); out.push({ ...scrollAt }, App.watchCols, App.reAt, store['tw.re']); reloadKeep(99); out.push(JSON.parse(store['tw.re'])[0]);
store = { 'tw.re': '[7,{}]' }; App.watchCols = 'perf'; reloadBack(); out.push(App.watchCols); store['tw.re'] = '[0,{},"zzz"]'; reloadBack(); out.push(App.watchCols, document.documentElement.style.overflowAnchor); console.log(JSON.stringify(out));""")
    return (o is None or o == ['[5,{"k1":500},"hold"]', {"k1": 500}, "hold", 5, "[5,{}]", 99, "perf", "perf", "none"]) and "addEventListener('pagehide', keep);" in app and "=== 'hidden') keep();" in app


def check_wix(app=APP):
    i = app.index("App.wIx = list => {")
    o = _node("const App = { latest: { date: 'd', index: { TAIEX: { date: 'd', s: [...Array(20).fill(0).map((_, i) => i === 15 ? 200 : 100), 110] }, TPEX: { date: 'c', s: Array(21).fill(1) } } } }, sgn = v => (v > 0 ? '+' : '') + v.toFixed(2);\n"
              + app[i:app.index("\n};\n", i) + 4] + "console.log(JSON.stringify([App.wIx([['1', { m: 'TWSE' }], ['2', { m: 'TPEx' }]]), App.wIx([['2', { m: 'TPEx' }]]), App.wIx([])]));")
    return o is None or o == ["。同期：加權指數 5 日 -45.00%、20 日 +10.00%（指數不含股息）", "", ""]


def check_xr(f=xr_recent):
    dv = [{"d": d, "t": "息", "c": c} for d, c in (("2026-12-09", 1), ("2026-12-10", 2), ("2026-12-23", None), ("2026-12-24", 4))]
    ev = dv + [{"d": "2026-12-22", "t": "權", "k": "c"}, {"d": "2026-12-21", "t": "減"}]
    return f(ev, dv, "2026-12-24") == [["2026-12-10", "息", 2], ["2026-12-22", "增", 0], ["2026-12-23", "息", None]] and f([], [], "2026-12-24") == []


def check_nx(app=APP):
    """只有已除權息時標題不寫「即將」；多檔由新到舊；沒有就整張不顯示。"""
    o = _node(PRE + "const dfmt = String, fmt = String, nxKind = t => '除' + t, tlBig = () => 0n, holdLoad = () => ({});\n" + _grab(app, "watchNx") + """
const App = { watch: new Set(['1', '2', '3']), latest: { date: '2026-12-24', stocks: { 1: { n: '甲' }, 3: { n: '丙' } }, etfs: { rows: { 2: { n: '乙' } } }, xr: { 1: [['2026-12-10', '息', 1.5]], 2: [['2026-12-21', '息', 0.2]], 3: [['2026-12-22', '權息', null]], 9: [['2026-12-22', '息', 1]] } } };
const a = T(watchNx()); App.latest.nx = { 1: ['2027-01-05', '息', null] }; const b = T(watchNx()); App.latest.xr = undefined; const c = T(watchNx()); App.latest.nx = {}; console.log(JSON.stringify([a, b, c, watchNx()]));""")
    if o is None:
        return True
    a, b, c, none = o
    return (a.startswith("除權息近 14 天已除權息 3 檔") and "丙　12/22 除權息　現金股利見公司公告乙　12/21 除息　配息 0.2 元甲　12/10 除息　現金股利 1.5 元" in a and b.startswith("即將除權息預告") and "已除權息 3 檔" in b
            and "已除權息" not in c and none == "")


def check_low(app=APP):
    """1 月初今年還沒有除息：改比去年和前年；今年次數補齊就比今年；有股本變動或前年次數較多的不列。"""

    i = app.index("const [a, b, b2]") if "const [a, b, b2]" in app else app.index("const chg = (d.ev")
    o = _node("const dvYear = () => ({ y: [{ t: '息' }] }), dfmt = String, go = (y, d) => { const t = Date.parse(y + '-01-04'), n = '甲', s = 0n, q = 1n, x = { x: {} }, o = { py: 0n, low: [], low2: [], y1: [] };\n" + app[i:app.index("\n  });\n  o.rows.sort", i)] + "\nreturn [o.low, o.low2]; };\n" + f"""
const R = (...y) => ({{ prices: {{ d: ['2025-01-02'] }}, dvy: {{ y }} }}), A = [2027, null, 0, 0];
console.log(JSON.stringify([go(2027, R([2025, 10, 0, 1], [2026, 8, 0, 1])), go(2027, R([2025, 10, 0, 2], [2026, 8, 0, 2], [2027, 5, 0, 1])), go(2027, R([2025, 10, 0, 1], [2026, 8, 0, 1], [2027, 5, 0, 1])),
  go(2027, R([2025, 10, 0, 2], [2026, 8, 0, 1])), go(2027, R([2025, 8, 0, 1], [2026, 10, 0, 1])), go(2027, {{ ...R([2025, 10, 0, 1], [2026, 8, 0, 1]), ev: [{{ t: '權', k: 's', d: '2025-11-01' }}] }}), go(2027, R([2025, 10, 0, 1], [2026, 8, 50, 1])), go(2027, {{ prices: {{ d: ['2025-01-02'] }} }})]));""")
    return (o is None or o == [[[], ["甲 10 → 8"]], [[], ["甲 10 → 8"]], [["甲 8 → 5"], []], [[], []], [[], []], [[], []], [[], []], [[], []]])


def check_text(app=APP, stk=STK, cmp=CMP):
    return ("改看 ${y - 1} 年每股現金比 ${y - 2} 年少（元）" in app and cmp.count('<a href="#/stock/${') == 2 and "ix.TAIEX[ix.TAIEX.length - 1] == null ?" in cmp
            and "本益比會因獲利增加而下降，位置低" not in stk and stk.count("位置低不代表股價便宜") == 1)


def test_all():
    for f in (check_re, check_wix, check_xr, check_nx, check_low, check_text):
        assert f(), f.__name__


def test_contrast():
    if _node("console.log('1')") is None:
        return
    for name, chk, a, b in (("時間被蓋回", check_re, "  if (at) App.reAt = at;", "  "), ("欄位組沒帶", check_re, "scrollAt, App.watchCols]", "scrollAt]"), ("去年有配股也列", check_low, "flat(b) && flat(b2) && ", ""), ("指數日期不同也寫", check_wix, "x?.date === App.latest.date && ", ""),
                            ("只有已除權息也寫即將", check_nx, "T.length || !W.length ? ''", "T.length ? ''"), ("由舊到新", check_nx, "a[2] < b[2] ? 1 : a[2] > b[2] ? -1 : 0", "a[2] > b[2] ? 1 : a[2] < b[2] ? -1 : 0"),
                            ("股本變動也列", check_low, "flat(b2) && !cc)", "flat(b2))"), ("前年次數較多也列", check_low, "b[3] >= b2[3] && ", "")):
        assert APP.count(a) == 1, (name, APP.count(a))
        assert not chk(APP.replace(a, b)), name


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
