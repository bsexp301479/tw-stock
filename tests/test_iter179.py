"""第 179 輪：只有一個市場的法人時，那一天不算（R1066，用 sqlite 執行 export.py 裡真正的查詢，不連資料庫）；今日頁持股影響最大（R1067）、比較頁最近看過（R1068）、大盤與法人近 5 日（R1069）。

執行：python3 tests/test_iter179.py
"""
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from test_iter178 import _grab, _node  # noqa: E402

SRC, APP, CMP = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/app.js", "site/compare.js"))
PRE = "const md = d => String(d).slice(5).replace('-', '/'), cls = v => v > 0 ? 'up' : v < 0 ? 'dn' : 'flat', esc = s => String(s).replace(/</g, '&lt;'), fmt = (v, d = 0) => Number(v).toFixed(d), sgn = (v, d = 2) => (v > 0 ? '+' : '') + Number(v).toFixed(d), holdY = String, spark = () => '', minibars = () => '', yi = String, ycls = cls;\n"


def check_dates(src=SRC):
    """12/22 只有上市（中間缺一邊，保留）、12/23 兩市都有、12/24 只有上市、12/28 只有行情：到 12/23；上櫃補齊後 12/24 才算。反過來只有上櫃時也一樣。"""
    q = re.search(r'dates = \[r\[0\] for r in cur\.execute\(f"""(.*?)"""\)', src, re.S)[1].replace("TOP {WINDOW} ", "")
    c = sqlite3.connect(":memory:")
    c.executescript("""CREATE TABLE stocks (stock_id INT, market_type TEXT); CREATE TABLE daily_prices (stock_id INT, trade_date TEXT);
        CREATE TABLE institutional_trades (stock_id INT, trade_date TEXT); INSERT INTO stocks VALUES (1, 'TWSE'), (2, 'TWSE'), (3, 'TPEx');""")
    c.executemany("INSERT INTO daily_prices VALUES (?, ?)", [(i, d) for i in (1, 2, 3) for d in ("12-22", "12-23", "12-24", "12-28")])
    c.executemany("INSERT INTO institutional_trades VALUES (?, ?)", [(1, "12-22"), (1, "12-23"), (3, "12-23"), (1, "12-24"), (2, "12-24")])
    a = [r[0] for r in c.execute(q)]
    c.execute("INSERT INTO institutional_trades VALUES (3, '12-24')")
    b = [r[0] for r in c.execute(q)]
    c.execute("DELETE FROM institutional_trades WHERE trade_date = '12-24' AND stock_id < 3")
    return a == ["12-23", "12-22"] == [r[0] for r in c.execute(q)] and b == ["12-24", "12-23", "12-22"]


def check_top(app=APP):
    """U179-B1：正、負各最多一檔、照金額不照漲跌幅；同額取前面的；外幣、除息、無成交不列；只有一檔、都沒有漲跌時不寫；名稱跳脫。"""
    o = _node(PRE + _grab(app, "holdTop") + """
const r = (n, d, x) => ({ x: { n }, d: d == null ? null : BigInt(d), v: 1n, ...x }), go = (s, e = [], n = s.length + e.length) => holdTop({ all: { n }, s: { rows: s }, e: { rows: e } }).replace(/<[^>]*>/g, '');
console.log(JSON.stringify([go([r('甲', 100), r('乙', 900), r('丙', -5), r('己', 900)], [r('丁', -70), r('外', 99999, { fx: 'USD' }), r('除', null)]), go([r('甲', 100), r('乙', 0)]), go([r('甲', 0), r('乙', 0)]), go([r('甲', 100)]), go([r('<b', -3), r('無', null, { v: null })], [], 2)]));""")
    return o is None or o == ["（影響最大：乙 900、丁 -70）", "（影響最大：甲 100）", "", "", "（影響最大：&lt;b -3）"]


def check_week(app=APP):
    """U179-B3：指數近 5 日用往前第 5 個交易日的收盤起算，不足 6 個值或不是總覽時不寫；法人合計最後 5 天，不足 5 天或有缺值時不寫。"""
    o = _node(PRE + _grab(app, "indexCard") + "\n" + _grab(app, "instiCard") + """
const App = { latest: { date: 'd' } }, x = s => ({ date: 'd', from: 'd', c: 1, ch: 1, p: 1, s }), g = h => (h.match(/近 5 日[^\\n]*/) || [''])[0].replace(/<[^>]*>/g, ''), n = [1, 2, 3, 4, 5, 6];
const I = (t, f) => g(instiCard({ date: 'd', insti: {}, insti_official: { date: 'd', d: t, t, f, fs: 1 } }));
console.log(JSON.stringify([g(indexCard(x([50, 100, 1, 1, 1, 1, 110]), 'a')), g(indexCard(x([100, 1, 1, 1, 110]), 'a')), g(indexCard(x([50, 100, 1, 1, 1, 1, 110]), 'a', false)), I(n, [-9, 1, 1, 1, 1, 1]), I([1, 2, 3, 4], n), I(n, [1, null, 1, 1, 1, 1])]));""")
    return o is None or o == ["近 5 日 +10.00%", "", "", "近 5 日合計 +20.0億（外資 +5.0億）", "", ""]


def check_seen(app=APP, cmp=CMP):
    """U179-B2：最近看過用搜尋框同一份紀錄；比較中、自選與同類股那兩行已列的不重複；滿 4 檔不列。"""
    m = re.search(r"const SN = (.*?);\n", cmp)[1]
    o = _node(f"const f = (full, list, W, PE, App, L = {{ stocks: {{ 1: 1, 2: 1, 3: 1, 4: 1 }} }}, R = {{ E: 1 }}) => {m}; const A = {{ recent: () => ['1', '2', '3', 'E', '9', '4'] }};"
              "console.log(JSON.stringify([f(false, ['1'], ['2'], ['3'], A), f(true, [], [], [], A), f(false, [], [], [], {})]));")
    return "App.recent = () => seen().map(h => h[0]);" in app and 'id="cmpSeen"><span class="muted">最近看過：' in cmp and "$('#cmpSeen')?.remove();" in app and (o is None or o == [["E", "4"], [], []])


def test_dates():
    assert check_dates()


def test_site():
    assert check_top() and check_week() and check_seen()


def test_contrast():
    for name, a, b in (("一個市場也算", "SELECT MIN(x.d) FROM", "SELECT MAX(x.d) FROM"), ("不分市場", " GROUP BY s.market_type) x)", ") x)")):
        assert SRC.count(a) == 1, name
        assert not check_dates(SRC.replace(a, b)), name
    for name, chk, src, a, b in (("照漲跌幅", check_top, APP, "k * Number(r.d) >", "k * Number(r.d) / 100 >"), ("外幣也列", check_top, APP, "r.v != null && !r.fx && r.d", "r.v != null && r.d"), ("一檔也寫", check_top, APP, "if (H.all.n < 2) return '';", ""),
                                 ("少算一天", check_week, APP, "x.s.at(-1) / x.s.at(-6)", "x.s.at(-1) / x.s.at(-5)"), ("法人算 6 天", check_week, APP, "x[k].slice(-5)", "x[k].slice(-6)"), ("缺值當 0", check_week, APP, ".every(v => v != null)", ".length")):
        assert src.count(a) == 1, (name, src.count(a))
        assert not chk(src.replace(a, b)), name
    a = "[list, W, PE]"
    assert CMP.count(a) == 1 and not check_seen(cmp=CMP.replace(a, "[list, W]"))


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("OK", n)
    print("全部通過")
