"""第 190 輪：錢流去哪看外資／投信、ETF 配息變少、台積電點數、說明維持展開、52 週高低日期、搜尋清單放回原位（R1115～R1120）。不連外、不連資料庫。"""
import json, sys
from datetime import date as D
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter61 import WORDS, _node
from twstock import export

APP, STK = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js"))


def test_less():
    f, T = export.etf_div_less, D(2026, 12, 24)
    q = lambda *a: [(D(2025, 12, 16), a[0]), (D(2026, 9, 16), a[1]), (D(2026, 12, 16), a[2])]
    assert f(q(.5, .63, .16), [], T) == {"dvl": [.63, .16]} and f(q(.1, .63, .16), [], T) == {}      # 比去年同一季多 → 不寫
    assert f(q(.16, .63, .16), [], T) == {} and f(q(.5, .2, .161), [], T) == {}                       # 一樣多；少不到 20%
    assert f(q(9, 3.23, 1.199), [(D(2026, 11, 1), 7, 0)], T) == {}                                    # 分割前先換算
    assert f(q(.5, .63, .16)[1:], [], T) == {"dvl": [.63, .16]} and f(q(1, 1, .1)[2:], [], T) == {} and f(q(1, 1, .1), [], D(2028, 2, 1)) == {}
    m = lambda a, b, d=D(2026, 11, 18): [(D(2025, 12, 17), .02), (d, a), (D(2026, 12, 17), b)]
    assert f(m(.09, .06), [], T) == {"dvl": [.09, .06]} and f(m(.09, .06, D(2026, 11, 1)), [], T) == {} and f(m(.09, .08), [], T) == {}   # 第 231 輪 R1278：月配（45 天內）只和上次比
    assert f([*q(.5, .63, .16), (D(2027, 1, 5), 9)], [], T) == {"dvl": [.63, .16]}                     # 還沒除息的不算


def test_points():
    r = lambda d, c: (d, 0, 0, 0, c, 0)
    a, b, z = D(2026, 12, 22), D(2026, 12, 23), D(2026, 12, 24)
    P = {"2330": [r(b, 100), r(z, 110)], "1101": [r(a, 50), r(b, None), r(z, 60)], "6488": [r(b, 1000), r(z, 1)]}
    ix, S = [(b, 20000, 0), (z, 21000, 1000)], {"2330": 300, "1101": 200, "6488": 999}
    assert export.big_points(ix, P, S, {"2330", "1101"}) == 1500.0                                  # 3000 ÷ (30000 + 10000) × 20000；上櫃不算、沒成交用前一次收盤
    assert export.big_points(ix[1:], P, S, {"2330"}) is None and export.big_points(ix, {**P, "2330": [r(b, 100), r(z, None)]}, S, {"2330"}) is None and export.big_points(ix, P, {}, set()) is None


def test_flow():
    i = APP.index("  const who = App.flowWho || 'n'"); t = APP[i:APP.index("  const nFlow", i)]
    o = _node("""const T = (flowWho, span) => { const App = { flowWho }, key = span === '1' ? 'net_1d' : 'net_5d', groups = [{ name: '甲', net_1d: 1, net_5d: -2, codes: ['a', 'b', 'x'] }, { name: '乙', net_1d: -1, net_5d: 3, codes: ['c'] }],
  L = { stocks: { a: { f1: 1, f5: 5, t1: 2, t5: -9 }, b: { f1: null, f5: 1, t1: 1, t5: 1 }, c: { f1: -4, f5: -8, t1: 0, t5: 2 } } };
""" + t + """ return [inflow, outflow].map(l => l.map(g => g.name + g.v).join()); };
console.log(JSON.stringify([T(undefined, '5'), T('f', '5'), T('t', '5'), T('f', '1')]));""")
    assert o is None or o == [["乙3", "甲-2"], ["甲6", "乙-8"], ["乙2", "甲-8"], ["甲1", "乙-4"]], o


def test_day():
    i = STK.index("  const hlAf = E ?"); t = STK[i:STK.index("  // B2：", i)]
    o = _node("""const md = d => d.slice(5).replace('-', '/'), adjFactors = d => d.map(() => 1), E = null, eAf = 0, data = {}, last = 3, w0 = '2025-12-24';
const P = { d: ['2025-12-01', '2025-12-24', '2026-10-06', '2026-12-24'], h: [99, 5, 9, 9], l: [1, 2, 3, null] }, inW = (x, i) => x != null && P.d[i] >= w0;
""" + t + "\nconsole.log(JSON.stringify([hiD, loD, hlDay([null, null, null, null], Math.max)]));")
    assert o is None or o == ["10/06，", "2025/12/24，", ""], o


def test_wire():
    assert "open ?? App.wOpen?.dv" in APP and "?.open ?? App.wOpen?.dy" in APP and "nx-past\"${App.wOpen?.nx" in APP
    assert "else if (was?.W.includes(c) && was.nav === App.nav) App.watch = new Set(starBack(W, was.W, c));" in APP
    assert "if (op && det && !el.hidden) det.open = true;" in APP                       # QA190-1
    bad = [w for w in WORDS for l in (APP + STK).splitlines() if "第 190 輪" in l and w in l]
    assert not bad, bad


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
