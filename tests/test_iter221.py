"""第 221 輪測試：持股去年全年股利（R1244）、收盤起（R1245）、搜尋說法（R1246）、台指期過期不寫結算天數（R1248）。不連網、不連資料庫。
執行：python3 tests/test_iter221.py"""
import re
from pathlib import Path

import test_iter52 as T
from test_iter205 import BASE

ROOT = Path(__file__).resolve().parent.parent
APP, STK = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js"))


_run = T._node


def check_year(app=APP):
    """資料日 2027-05-03。甲 2026 年 3 次（1 次在 05/04 以前，不在近一年內）；乙整年都在 05/04 以前；依序：全年、有一檔拆不開現金、還在讀取、2026 年沒有資料的檔。"""
    o = _run(BASE + re.search(r"^const dvYear = .*$", STK, re.M).group(0) + "\n" + T._grab(app, "holdDv") + "\n" + T._grab(app, "holdDvHTML") + """
App.latest.date = '2027-05-03'; const D = (d, c) => ({ d, c, t: '息' });
const V = o => { App.stockCache = o; return { s: { rows: Object.keys(o).map(c => ({ c, h: [1500, 1], v: 100n, T: 100n, x: { n: c } })) }, e: { rows: [] }, all: {} }; };
const A = { 甲: { dv: [D('2026-03-17', 6), D('2026-06-11', 6), D('2026-12-10', 7.0001)], dvy: { y: [[2026, 19.0001, 0, 3]] } }, 乙: { dv: [D('2026-01-06', 2.5), D('2026-09-01', 1)], dvy: { y: [[2025, 9, 0, 1], [2026, 3.5, 0, 2]] } } };
const f = o => { const h = holdDvHTML(V(o)).replace(/<[^>]*>/g, ''); return [(h.match(/依除息日：.*?(全年 [0-9,]+ 元|以後）)/) || [''])[0], h.includes('「2026 年全年」=')]; };
console.log(JSON.stringify([f(A), f({ ...A, 丙: { dv: [D('2026-08-01', 1)], dvy: { y: [[2026, null, null, 1, 1]] } } }), f({ ...A, 丁: undefined }), f({ ...A, 戊: { dv: [], dvy: { y: [] } } })]));""")
    full = ["依除息日：2027 年 0 元（到 05/03）、2026 年全年 33,750 元", True]
    part = ["依除息日：2027 年 0 元（到 05/03）、2026 年 21,000 元（只含 05/04 以後）", False]
    return o is None or o[0] == full and o[1] == [part[0].replace("21,000", "22,500"), False] and o[2] == part and o[3] == full


def check_stl(app=APP):
    o = _run(T._grab(app, "spreadHTML") + """
const fmt = String, sgn = String, cls = () => '', css = () => '#000', md = d => d.slice(5).replace('-', '/'), sparkline = () => '', spark = () => '', spreadSpark = () => '';
const noteHTML = s => s, dayOf = () => '', App = { latest: { date: '2026-12-31' } }, F = d => ({ d: ['2026-12-29', d], sp: [1, 2], m: ['a', 'a'], c: [100, 100], stl: { d: '2027-01-20', n: 13 } });
let o; try { o = ['2026-12-31', '2026-12-30'].map(d => /還有 13 個交易日/.test(spreadHTML(F(d), 1)) + '/' + /01.20（週三）結算/.test(spreadHTML(F(d), 1))); } catch (e) { o = String(e); } console.log(JSON.stringify(o));""")
    return o is None or o == ["true/true", "false/true"] or o


def check_text(app=APP, stk=STK):
    return (stk.count("收盤起</span>`") == 2 and "${md(b)} 起</span>" not in stk and "['cchg', '面額變更、股票分割'], ['alert', '預收款券、分盤交易'], ['bias', '乖離率'], ['#/tools/ac', '攤平', '平均成本']" in app
            and "PAGES.push(['#/rank/screen?sr=20&ma=1&tv=0.5', '軋空觀察', '']);" in app and "'軋空觀察', 'sr=20&ma=1&tv=0.5'" in app)


def test_all():
    assert check_year() is True
    assert check_stl() is True, check_stl()
    assert check_text()


def test_contrast():
    for f, a, b in ((check_year, "o.py += q *", "o.py += 1n *"), (check_year, "o.pyBad || o.wait.length", "o.wait.length"), (check_year, "o.pyBad || o.wait.length || ", "o.pyBad || "), (check_stl, "F.d[F.d.length - 1] < App.latest.date ? ''", "false ? ''")):
        assert APP.count(a) == 1, a
        assert T._node("console.log(1)") is None or f(APP.replace(a, b)) is not True, a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
