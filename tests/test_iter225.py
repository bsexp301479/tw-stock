"""第 225 輪測試：持股每檔增減表（R1256）、族群每 5 日法人合計（R1257）。不連網、不連資料庫。
執行：python3 tests/test_iter225.py"""
from pathlib import Path

import test_iter52 as T
from test_iter181 import PRE

APP = (Path(__file__).resolve().parent.parent / "site/app.js").read_text(encoding="utf-8")


def check_tbl(app=APP):
    """11/23～12/31 的工作日。A 每天 +1；B 12/01 才開始有成交（這個月的起點沒有）；指數每天 +10。"""
    o = T._node(PRE + "\n".join(T._grab(app, f) for f in ("holdDy", "dyTbl", "holdDyHTML")) + """
const D = []; for (let t = Date.UTC(2026, 10, 23); t <= Date.UTC(2026, 11, 31); t += 864e5) { const w = new Date(t).getUTCDay(); if (w && w < 6) D.push(new Date(t).toISOString().slice(0, 10)); }
const App = { nav: 1, latest: { date: '2026-12-31' }, stockCache: {}, cmpIx: { d: D, TAIEX: D.map((_, i) => 1000 + 10 * i) } }, dvBad = new Set();
const P = c => ({ prices: { d: D, c, ch: c.map(() => 0) }, dv: [] }); const m = D.findIndex(d => d >= '2026-12-01');
App.stockCache.A = P(D.map((_, i) => 100 + i)); App.stockCache.B = P(D.map((d, i) => i < m ? null : 50));
const x = (c, q) => ({ c, x: { n: '股' + c }, h: [q, 1], v: 1n }), V = r => ({ s: { rows: r }, e: { rows: [] }, all: { fx: 0, q: 0 } });
const tx = h => h.split('</tr>').map(r => r.replace(/<[^>]*>/g, '|').split('|').filter(Boolean)).slice(0, -1);
const f = r => tx(holdDyHTML(V(r)).match(/<table.*<\\/table>/)[0]);
const a = f([x('B', 10), x('A', 100)]), one = f([x('A', 100)]); App.cmpIx.d = D.slice(m); App.cmpIx.TAIEX = App.cmpIx.TAIEX.slice(m); App.stockCache.A = P(D.map((_, i) => 100 + i)); const no = f([x('A', 100)]);
console.log(JSON.stringify([a, one.map(r => r[0]), no[0], D.length - m, D.length]));""")
    if o is None:
        return True
    a, one, no, n, N = o
    e = 100 + N - 1                                    # A 的最後收盤；這個月起點 = 100 + N - 1 - n
    pc = lambda p, q: f"+{(p / q - 1) * 100:.2f}%"
    ix = 1000 + 10 * (N - 1)
    return (a[0] == ["增減（元）", "近 5 日", "12 月", f"共 {n} 日", "近 20 日"] and a[1] == ["股A", "+500", f"+{100 * n}", "+2000"] and a[2] == ["股B", "0", "--", "0"]
            and a[3] == ["合計", "+500", f"+{100 * n}", "+2000"] and a[4][0] == "比例" and a[4][2] == pc(e, e - n) and a[5] == ["加權指數", pc(ix, ix - 50), pc(ix, ix - 10 * n), pc(ix, ix - 200)]
            and "合計" not in one and no == ["增減（元）", "近 5 日", "近 20 日"]) or o


def check_flow(app=APP):
    o = T._node("const md = d => d, ycls = () => '', yi = v => String(v), App = { latest: { dates: [...Array(20)].map((_, i) => 'd' + i) } };\n" + T._grab(app, "gFlow5") + """
const t = g => gFlow5(g).replace(/<[^>]*>/g, ''), F = [...Array(20)].map((_, i) => i < 5 ? 1 : 2);
console.log(JSON.stringify([t({ flows: F }), t({ flows: F.map(x => -x) }).slice(-9), t({ flows: F.map((x, i) => i < 5 ? -1 : x) }).includes('4 段'), t({ flows: F, key: 'k' }), t({}), t({ flows: F.slice(1) }), t({ flows: F, net_5d: 10.4 }).includes('d19 10.4（4'), t({ flows: F.map((x, i) => i < 5 ? 1e-6 : x) }).includes('4 段')]));""")
    return o is None or o == ["每 5 個交易日的法人合計：d0～d4 5　d5～d9 10　d10～d14 10　d15～d19 10（4 段都是買超）", "（4 段都是賣超）", False, "", "", "", True, False] or o


def test_all():
    assert check_tbl() is True, check_tbl()
    assert check_flow() is True, check_flow()
    assert "「--」= 那天以前還沒有成交" in APP and "if (k && !window[k]) return bad();" in APP
    assert "${gFlow5(g)}${segHTML('gColSeg'" in APP and "近 20 日影響最大" not in APP
    for f, a, b in ((check_tbl, "m > 0 ? v[20] - m : null", "v[20] - (m || 0)"), (check_tbl, "+ '01').at(-1)", "+ '02').at(-1)"), (check_flow, "if (g.key || f?.", "if (f?.")):
        assert APP.count(a) == 1, a
        assert T._node("console.log(1)") is None or f(APP.replace(a, b)) is not True, a


if __name__ == "__main__":
    test_all()
    print("OK")
