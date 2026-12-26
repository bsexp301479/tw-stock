"""第 191 輪：籌碼欄組、當天新出現、外資與投信相反、5 日占成交額用實際成交額、融資金額相反（R1121～R1126）。不連外、不連資料庫。"""
import sys
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter61 import WORDS, _node
from twstock import export

APP = (ROOT / "site/app.js").read_text(encoding="utf-8")
EXP = (ROOT / "twstock/export.py").read_text(encoding="utf-8")


def _cut(a, b):
    i = APP.index(a)
    return APP[i:APP.index(b, i)]


def test_ft():
    o = _node(_cut("function groupFT(L) {", "function groupPerf(") + """
const esc = x => x, md = x => x, g = (name, codes) => ({ name, codes });
const L = groupFT({ flow_date: 'D', stocks: { a: { f5: 50, t5: -30 }, b: { f5: 50, t5: -19 }, c: { f5: 19.9, t5: -19.9 }, d: { f5: 30, t5: 30 }, e: { f5: null }, f: { f5: -61, t5: 30 } },
  groups: { industry: [g('甲', ['a', 'e', 'x']), g('乙', ['b']), g('丙', ['c']), g('丁', ['d']), g('戊', ['f']), g('己', [])] } }), G = L.groups.industry;
console.log(JSON.stringify([G.map(x => x.ft), ftNote(L, G).includes('相反：甲。'), ftNote(L, G.slice(1)), groupFT({ stocks: {} }).groups ?? null, ftNote(L, [{ name: 'x' }])]));""")
    assert o is None or o == [[[50, -30, True], [50, -19, False], [19.9, -19.9, False], [30, 30, False], [-61, 30, False], [0, 0, False]], True, "", None, ""], o


def test_ratio():
    """分母 = 同一段 5 個交易日的成交額：先前很少、最近放量的不會超過 100%。"""
    n, end = 40, date(2026, 12, 24)
    d = [end - timedelta(days=n - 1 - i) for i in range(n)]
    f = lambda tv, last: export.highlights(d, [100.0] * n, tv, [0.0] * n, [0.0] * n, [0.0] * (n - 1) + [last], d, d, {})
    quiet, busy = [1e8] * n, [1e7] * (n - 5) + [1e9] * 5                      # busy：近 5 日 50 億，20 日均額 × 5 只有 12.9 億
    t5 = lambda ev: [e for e in ev if e[0] == "t5"]
    assert t5(f(quiet, .25)) and not t5(f(quiet, .24)) and t5(f(busy, 2.5)) and not t5(f(busy, 2.4))
    assert not t5(f([0] * n, 1.0))                                             # 沒有成交額不算
    assert "a5" in export.SCREEN_KEYS and "tv[n5:n]" in EXP and "a20 * 5" not in EXP + APP
    o = _node("const isNum = Number.isFinite;\n" + "const C = [" + _cut("  { id: 't5r'", "  { id: 'n20', g: '法人'") + """];
console.log(JSON.stringify(C.map(c => [{ a5: 100, t5: 5, n5: 3 }, { a5: 100, t5: 4.9, n5: 2.9 }, { a5: 0, t5: 5, n5: 5 }, { t5: 5, n5: 5 }, { a5: null, t5: 5, n5: 5 }].map(x => !!c.f(x, c.def)))));""")
    assert o is None or o == [[True, False, False, False, False]] * 2, o


def test_wire():
    assert "chip: ['n20', 'm5p', 'mu', 'l5', 'lp', 'kh4', 'fh']" in APP and APP.count("['chip', '籌碼']") == 2 and "['flow', 'perf', 'chip', 'fund', 'hold'].includes" in APP
    assert "['n', `${md(L.date)} 新出現`]" in APP and "list = (min === 'n' ? nw : base.filter(r => r[1] >= Number(min)))" in APP
    assert "[['融資', S.md], ['借券', S.sd]]" in APP                                 # QA191-1
    assert "groupFT(App.latest);" in APP and "x.amt1 * x.m1 < 0 && Math.abs(x.amt1) >= 1" in APP
    assert "s.f1 * s.n1 < 0 && Math.abs(s.f1) >= 0.1" in APP and "v * x.f5 < 0 && Math.abs(x.f5) >= 0.1" in APP
    bad = [w for w in WORDS for l in APP.splitlines() if "第 191 輪" in l and w in l.replace("不等於看空", "")]
    assert not bad, bad


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
