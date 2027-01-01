"""第 181 輪：持股近 20 日每天增減（R1076）、ETF 只看價格的報酬（R1077）、同類股中位數（R1078）、上櫃 ETF 的對照指數（R1079）。不連網、不連資料庫。

執行：python3 tests/test_iter181.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter178 import _grab, _node  # noqa: E402
from twstock.export import pf_medians  # noqa: E402

APP, STK, CMP, TOOLS = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/tools.js"))
PRE = "const md = d => String(d).slice(5).replace('-', '/'), cls = v => v > 0 ? 'up' : v < 0 ? 'dn' : 'flat', esc = s => String(s).replace(/</g, '&lt;'), sgn = (v, d = 2) => (v > 0 ? '+' : '') + Number(v).toFixed(d), tlS = (v, d) => sgn(v, d), T = h => h.replace(/<[^>]*>/g, '');\n" + \
      _grab(STK, "adjFactors") + "\n" + "\n".join(_grab(CMP, f) for f in ("cmpR", "cmpEvents", "cmpAdj", "cmpAt")) + "\n"


def check_dy(app=APP):
    """25 個交易日，漲跌與除息都用假資料：A 每天 +1、第 24 日除息 10；B 有兩天沒有成交；C 上市不到 20 日；D 讀不到；E 還沒讀；F 外幣。"""
    o = _node(PRE + _grab(app, "holdDy") + "\n" + _grab(app, "dyTbl") + "\n" + _grab(app, "holdDyHTML") + """
const D = [...Array(25)].map((_, i) => '2026-12-' + String(i + 1).padStart(2, '0')), App = { nav: 1, latest: { date: D[24] }, stockCache: {}, cmpIx: { d: D, TAIEX: D.map((_, i) => 1000 + i) } }, dvBad = new Set(['1D']);
const P = c => ({ prices: { d: D, c, ch: c.map(() => 0) }, dv: [] });
App.stockCache.A = { ...P(D.map((_, i) => 100 + i - (i >= 23 ? 10 : 0))), dv: [{ d: D[23], p: 122, r: 112 }] };
App.stockCache.B = P(D.map((_, i) => i === 10 || i === 11 ? null : i < 12 ? 50 : 40));
App.stockCache.C = P(D.map((_, i) => i < 8 ? null : 10));
const x = (c, q, fx = false) => ({ c, x: { n: '股' + c }, h: [q, 1], v: 1n, fx }), V = r => ({ s: { rows: r }, e: { rows: [] }, all: { fx: 0, q: 0 } });
const a = holdDy(V([x('A', 1000), x('B', 100), x('C', 5), x('D', 5), x('E', 5), x('F', 5, true)])), h = holdDyHTML(V([x('A', 1000), x('B', 100), x('C', 5), x('D', 5)]));
const day = a.S.slice(1).map((v, i) => Math.round(v - a.S[i]));
const one = T(holdDyHTML(V([x('D', 5)]))); App.cmpIx.d = D.slice(0, 24); const old = holdDyHTML(V([x('A', 1000)])); App.cmpIx = null;
console.log(JSON.stringify([a.n, a.nw, a.bad, a.wait.map(r => r.c), day, Math.round(a.S[20] - a.S[0]), a.C.map(r => Math.round(r[1])), T(h), old, holdDyHTML(V([x('A', 1000)])), one]));""")
    if o is None:
        return True
    k = 112 / 122                                   # 除息前的每日 +1 還原後是 +k；除息當天 = 113 − 122 × k
    day = [round(1000 * k)] * 7 + [round(1000 * k) - 1000] + [round(1000 * k)] * 10 + [1000, 1000]
    n, nw, bad, wait, got, tot, C, h, old, none, one = o
    return (n == 2 and nw == ["股C"] and bad == ["股D"] and wait == ["E"] and all(abs(p - q) <= 1 for p, q in zip(got, day)) and len(got) == 20
            and abs(tot - sum(day)) <= 2 and C[1] == -1000 and old == none == "" and one == "近 20 日增減：1 檔暫時讀不到資料　重新載入" and all(t in h for t in ("回看：1 檔讀不到、沒有計入　不含 1 檔　近 5 日", "加權指數 +1.99%）", "沒有計入（20 個交易日前還沒有成交）：股C", "沒有計入（暫時讀不到資料）：股D", "股B0-1000", "不是實際賺賠")))


def check_px(stk=STK):
    """除息 100 → 90、之後 1 拆 2（gx）：只看價格要還原分割、不還原除息；gx 裡和除息同一天的不算；起點之後沒有除息的區間不寫。"""
    o = _node(PRE + re.search(r"^const PF_NAME = .*$", stk, re.M)[0] + "\n" + _grab(stk, "epPrice") + """
const d = ['2025-12-24', '2025-12-31', '2026-06-01', '2026-06-02', '2026-07-01'], data = { prices: { d, c: [100, 100, 90, 45, 48], ch: [0, 0, 0, 0, 3] }, dv: [{ d: '2026-06-01', p: 100, r: 90 }], gx: ['2026-06-01', '2026-06-02'],
  epf: [[5, 'x', 1], ['y', '2025-12-31', 6.67], ['w', '2025-12-24', 6.67]] };
const a = T(epPrice(data)); data.epf[1][1] = '2026-06-01'; const b = T(epPrice(data)); data.dv = []; console.log(JSON.stringify([a, b, epPrice(data), epPrice({ prices: data.prices })]));""")
    N = "　差距是配息再投入的效果，不等於配息率"
    return o is None or o == ["只看價格、不計配息：52 週 -4.00%（含息 +6.67%）　今年以來 -4.00%（含息 +6.67%）" + N, "只看價格、不計配息：52 週 -4.00%（含息 +6.67%）" + N, "", ""]


def check_med(f=pf_medians, stk=STK):
    r = lambda v: [[k, "", x] for k, x in zip((5, 20, 60, 120, "y", "w", "s"), (v, v, v, v, v, None, 99))]
    M = f([("水泥", r(v)) for v in (5, 1, 9, 3, 100)] + [("其他", r(1))] * 6 + [("少", r(1))] * 4 + [("", r(1))] * 6 + [("雙", r(v)) for v in (1, 2, 3, 4, 5, 6)])
    o = _node(PRE + _grab(stk, "pfMed") + """
const App = { latest: { pfm: { 水泥: [5, [5, -1.5, 0, 1, 2, null]] } } }, pf = [5, 20, 60, 120, 'y', 'w', 's'].map(k => [k, '', 1]);
const mk = () => { const L = [], el = f => ({ classList: { add: c => L.push(c) }, insertAdjacentHTML: (w, h) => L.push(T(h)) }), R = pf.map(el); return { L, querySelector: el, querySelectorAll: () => R }; };
const go = d => { const s = mk(); return [T(pfMed(s, d)), s.L]; }, a = [go({ pf, industry: '水泥' }), go({ pf, industry: '其他' }), go({ industry: '水泥' })]; App.latest = {}; console.log(JSON.stringify([...a, go({ pf, industry: '水泥' })]));""")
    return M == {"水泥": [5, [5, 5, 5, 5, 5, None]], "雙": [6, [3.5, 3.5, 3.5, 3.5, 3.5, None]]} and (
        o is None or o == [["同類股 = 水泥 5 檔報酬的中位數，不依市值加權", ["pf-4", "同類股", "+5.00%", "-1.50%", "0.00%", "+1.00%", "+2.00%", "--", ""]], ["", []], ["", []], ["", []]])


def check_wire(app=APP, stk=STK):
    return ("dvLoad.on = null; dyLoad(nav);" in app and "E ? epPrice(data) : pfMed(" in stk and "otc = data.market === 'TPEx' && !data.epf" in stk
            and "$('#view .h-cap')?.insertAdjacentHTML('afterend', '<div class=\"small w-dy\" hidden></div>')" in app)


def test_all():
    assert check_dy() and check_px() and check_med() and check_wire()


def test_contrast():
    if _node("console.log('1')") is None:
        return
    for name, chk, src, a, b in (("沒有還原", check_dy, APP, "const adj = cmpAdj(d), v = D.map", "const adj = d.prices.c, v = D.map"), ("外幣也算", check_dy, APP, "!x.fx && x.h && x.v != null", "x.h && x.v != null"),
                                 ("新上市也算", check_dy, APP, "if (!(v[0] > 0)) return o.nw.push(n);", ""), ("除息日重複算", check_px, STK, ".filter(d => !dv.has(d))", ""), ("還原了除息", check_px, STK, "dv: [], gx:", "dv: data.dv, gx:")):
        assert src.count(a) == 1, (name, src.count(a))
        assert not chk(src.replace(a, b)), name


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
