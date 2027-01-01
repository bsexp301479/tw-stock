"""第 199 輪測試：RSI、KD 的參考線範圍、月營收圖的年月、三處說明。
用法：python3 tests/test_iter199.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, STK = ((ROOT / f"site/{n}.js").read_text(encoding="utf-8") for n in ("app", "stock"))


def check_zone(stk=STK):
    f = re.search(r"    (const zone = f => .+)\n", stk)[1]
    o = _node("""const g = refs => { %s
  return [[40, 60], [10, 50], [25, 90]].map(([a, b]) => zone(() => ({ priceRange: { minValue: a, maxValue: b }, m: 1 }))).concat([zone(() => null)]); };
console.log(JSON.stringify([g([30, 70]), g([20, 80])]));""" % f)
    w = lambda *p: [{"priceRange": {"minValue": a, "maxValue": b}, "m": 1} for a, b in p] + [None]  # noqa: E731
    return (o is None or o == [w((30, 70), (10, 70), (25, 90)), w((20, 80), (10, 80), (20, 90))]) and "f1, { autoscaleInfoProvider: zone });" in stk and "crosshairMarkerVisible: false, ...opt });" in stk


def check_rev(stk=STK):
    o = _node("const css = String, sgn = String, window = { Plotly: 1 }, R = [], Plotly = { newPlot: (a, b, c) => R.push(c.xaxis) };\n" + _grab(stk, "drawRevenue") + """
const ym = r => `${r[0]}/${String(r[1]).padStart(2, '0')}`, mk = n => Array.from({ length: n }, (_, i) => { const k = 2026 * 12 + 10 - (n - 1 - i); return [Math.floor(k / 12), k % 12 + 1, 1e5, 1, 1, 1]; });
[36, 14, 3].forEach(n => drawRevenue(mk(n), ym)); console.log(JSON.stringify(R));""")
    return ((o is None or [x["tickvals"] for x in o] == [["2024/01", "2025/01", "2026/01"], ["2025/10", "2026/04", "2026/10"], ["2026/09"]] and all(x["tickangle"] == 0 for x in o))
            and "tickangle: 0, tickvals: x.map((_, i) => i + 0.01), ticktext: x.map((s, i) => i ? String(i + 1) : s) }" in stk)


def check_text(app=APP):
    return all(app.count(s) == 1 for s in ("收盤後，回測的下一交易日上漲機率 ${pctTxt(p)}，結果${y ? '漲' : '跌'}", "殖利率連沒有配息的 0% 也算進去", "日盤和前一天的結算價比，不是前一天收盤"))


def test_all():
    for f in (check_zone, check_rev, check_text):
        assert f(), f.__name__


def test_contrast():
    for name, f, a, b in [("上緣沒含參考線", check_zone, "Math.max(p.maxValue, refs[1])", "p.maxValue"), ("固定範圍", check_zone, "Math.min(p.minValue, refs[0])", "refs[0]"), ("沒接上", check_zone, "f1, { autoscaleInfoProvider: zone });", "f1);"),
                          ("短資料沒有標示", check_rev, "jan[1] ? jan : x.filter((_, i) => i % 6 === 0)", "jan")]:
        assert STK.count(a) == 1, (name, STK.count(a))
        assert not f(STK.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
