"""第 219 輪測試：季底之後面額變更，季報卡寫明每股單位（R1242）。不連網、不連資料庫。
執行：python3 tests/test_iter219.py"""
import json
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
STK = (ROOT / "site" / "stock.js").read_text(encoding="utf-8")


def run(src, expr):
    o = T._node("const fmt = (v, d) => v.toFixed(d);\n" + src[src.index("const parNote = "):src.index("\n};", src.index("const parNote = ")) + 3] + "\nconsole.log(JSON.stringify(" + expr + "));")
    return json.loads(o) if isinstance(o, str) and o != "ERR" else o


def check(src=STK):
    """依序：1 變 4、官方還沒換算、財報已換算、事件在季底當天、股數變少、除權、只多一點、沒有淨值比、官方日期早於事件、資產負債表不同季、近 4 季不齊、跨年、倍數不是整數。"""
    o = run(src, """(() => {
const P = { d: ['2026-12-24', '2026-12-28'], c: [531, 136] }, F = { q: [[202602], [202603]], e4: 6.65 }, B = { q: 202603, bv: 50.14 }, E = { d: '2026-12-28', t: '調', p: 531, r: 133 }, V = { pb: 10.93, date: '2026-12-28' };
const f = (o = {}) => parNote(o.F || F, o.B || B, [{ ...E, ...o.E }], { ...V, ...o.V }, P);
return [f(), f({ V: { pb: 2.71 } }), f({ B: { q: 202603, bv: 12.5 } }), f({ E: { d: '2026-09-30' } }), f({ E: { p: 10, r: 40 } }), f({ E: { t: '權' } }), f({ E: { p: 140, r: 133 }, V: { pb: 2.71 } }), f({ V: { pb: null } }), f({ V: { date: '2026-12-24', pb: 42.36 } }),
  f({ B: { q: 202602, bv: 50.14 } }), f({ F: { q: [[202603]], e4: null } }), f({ F: { q: [[202604]], e4: 1 }, B: { q: 202604, bv: 50.14 } }), f({ E: { r: 212.4 }, B: { q: 202603, bv: 31.1 } })]; })()""")
    a = "2026/12/28 推測面額變更，1 股變 4 股；本卡的 EPS、每股淨值還是變更前的每股，不能直接和現在的股價比。換成目前的每股："
    return o is None or o == [a + "近 4 季 EPS 約 1.66 元、每股淨值約 12.54 元"] + [""] * 9 + [a + "每股淨值約 12.54 元", "", a.replace("變 4 股", "變 2.5 股") + "近 4 季 EPS 約 2.66 元、每股淨值約 12.44 元"]


def check_wiring(src=STK):
    """有單位說明時，柱圖下那一句不能再說「最新股數」（QA219-01）。"""
    return "已換成${pn ? ` ${qName(F.q[F.q.length - 1][0])} 的` : '最新'}股數" in src and "renderAdj(F, data.bs, pn)" in src and "parNote(F, data.bs, data.ev, data.fund, data.prices)" in src and "if (pn) ($('#finBox > .bs') || $('#finBox > .metrics'))" in src and src.index("if (pn) (") < src.index("F && F.adj) renderAdj(")


def check_adj(src=STK):
    """同一張卡不能說「最新股數」：有單位說明時寫到哪一季的股數。"""
    o = run(src, """(() => { const out = []; globalThis.document = { querySelectorAll: () => [{ insertAdjacentHTML: (w, h) => out.push(h) }] };
const F = { q: [[202602], [202603]], adj: [[202602, 1.21]] }; renderAdj(F, {}, ''); renderAdj(F, {}, 'x'); return out.map(h => h.match(/已換成(.*?)，/)[1]); })()""".replace("(() => {", "(() => { " + T._grab(src, "qName") + "\n" + T._grab(src, "renderAdj") + "\n", 1))
    return o is None or o == ["最新股數", " 2026 Q3 的股數"]


def test_all():
    assert check_adj()
    assert check() and check_wiring()


def test_contrast():
    a = "已換成${pn ? "
    assert STK.count(a) == 1 and (T._node("console.log(1)") is None or not check_adj(STK.replace(a, "已換成${false ? ")))
    for a, b in (("> 0.1 ? '' : `${e.d", "> 9 ? '' : `${e.d"), ("e.d > end && e.p", "e.p"), ("e.t === '調' && e.d > end", "e.d > end"), ("fund.date < e.d || P.c[i]", "P.c[i]"), ("F.e4 / k", "F.e4"), ("|| B.q !== F.q[F.q.length - 1][0]) return ''", ") return ''"), ("e.p > e.r * 1.5", "e.p > 0")):
        assert STK.count(a) == 1, a
        assert T._node("console.log(1)") is None or not check(STK.replace(a, b)), a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
