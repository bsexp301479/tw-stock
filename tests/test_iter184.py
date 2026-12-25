"""第 184、185 輪：除權息日的漲跌停、減資的股數倍數、融資換算、股利減少的排除、說明文字（R1094～R1101）。不連外、不連資料庫。"""
import json, sys
from datetime import date as D
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter154 as T154
from twstock import export

EXP, STK, APP, HLP = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/stock.js", "site/app.js", "site/help.js"))


def test_limit():
    """官方參考價：6442、6449 除息，3691、6225 現金增資（漲停用減除股利參考價，跌停用除權參考價）。"""
    f = export.limit_flag
    assert f(1430, 125) is None and f(1430, 125, False, (1303.74, 1303.74)) == 1
    assert f(382, -42, False, (424.29, 424.29)) == -1
    assert f(119.5, 13.35, False, (106.15, 109.0)) == 1 and f(48.8, 18.76, False, (30.04, 44.4)) == 1
    assert f(110, 10) == 1 and f(110, 10, True, (100, 100)) is None and f(105, 5, False, (100, 100)) is None
    assert '"dr": dr and float(dr)' in EXP and 'e["dr"] if e.get("k") in ("c", "sc") else e["r"]' in EXP and 'd_[-2] < e["d"] <= latest_date), None)' in EXP


def test_conv():
    """2323：前收 11.00、參考價 10.88，融資換算後 0.9 倍要認得；一般除權 10% 以內照舊不看。"""
    rows = {D(2026, 10, 8): (0, 1000, 0, 0, 0, None), D(2026, 10, 12): (890, 895, 0, 0, 0, None)}
    ev = lambda t: [{"d": "2026-10-12", "t": t, "p": 11.0, "r": 10.88}]
    assert export.margin_conv(rows, ev("減")) == [{"d": "2026-10-12", "k": 0.89, "t": "減"}] and export.margin_conv(rows, ev("權")) == []


def test_cum():
    """法人累計：減資優先用股數倍數；融資照舊用融資倍數；沒有股數倍數時照舊。"""
    n, d = 10, T154.days(10)
    ev = [{"d": d[6], "t": "減", "p": 50, "r": 60}]
    A = T154.data(n, [{"d": d[6], "k": 0.6, "t": "減"}], ev); B = {**A, "ck": [[d[6], 0.8, 1]]}; C = {**T154.data(n, None, ev), "ck": [[d[6], 0.8, 0]]}
    r = T154.run(f"""const go = x => {{ buildChip(x, null); return [pts(chart('#cuC').ser[0]).pop(), $('#cuCT').textContent, aggregate(x, '日', true)[0].mb, aggregate(x, '月', true).map(r => r.f).reduce((a, b) => a + b, 0)]; }};
console.log(JSON.stringify([{json.dumps(A)}, {json.dumps(B)}, {json.dumps(C)}].map(go)))""", STK)
    a, b, c = r
    assert round(a[0], 6) == 6 * 10 * .6 + 40 and round(b[0], 6) == round(c[0], 6) == 6 * 10 * .8 + 40, r
    assert "（倍數為本站推測）" in b[1] and "推測" not in c[1] and "已換算成現在的張數" in c[1] and "沒有換算倍數" not in c[1]
    assert a[2] == b[2] == 3 and c[2] == 5       # 融資：5 × 0.6；沒有融資倍數時不換算


def test_cut_ref():
    """第 185 輪：3152 退還現金、8059 與 8277 彌補虧損、8932 面額 1 變 2；倍數 0、沒有倍數照舊。"""
    f, lf = export.cut_ref, export.limit_flag
    e = lambda p, r: {"d": "2026-09-21", "t": "調", "p": p, "r": r}
    c = lambda k, m: [["2026-09-21", k, m, 1]]
    for p, r, k, m, ref, close, low, want in ((208, 360, .565319, 1, 360.24, 324.5, 324.5, -1), (13.4, 22.35, .600201, 0, 22.33, 20.15, 20.1, None), (8.05, 18.7, .431087, 0, 18.67, 16.85, 16.85, -1)):
        x = f(e(p, r), c(k, m))
        assert x == (ref, ref) and lf(close, close - r, False, x) == want and low >= round(ref * .9, 2) - 1e-9, (p, x)
    assert f(e(199.5, 99.8), None) == (99.75, 99.75) and lf(89.8, -10, False, (99.75, 99.75)) == -1
    assert f(e(13.4, 22.35), c(0, 0)) is None and f(e(13.4, 22.35), None) is None


def test_conv_min():
    rows = {D(2026, 9, 18): (0, 1000, 0, 0, 0, None), D(2026, 9, 21): (950, 955, 0, 0, 0, None)}
    ev = [{"d": "2026-09-21", "t": "減", "p": 20.0, "r": 21.0}]
    assert export.margin_conv(rows, ev)[0]["k"] == .95 and not export.margin_conv({**rows, D(2026, 9, 21): (980, 955, 0, 0, 0, None)}, ev)


def test_text():
    assert "flat = r => x.e || r[2] === 0" in APP and "殖利率用去年股利" not in APP
    assert APP.count("官方不含存託憑證") == 3 and HLP.count("官方不含存託憑證") == 1


def test_low():
    """有 site/data 時：2025 年有配股、減資的不會列在「每股現金比去年少」。"""
    p = ROOT / "site/data/stocks"
    if not (p / "8454.json").exists():
        return
    y = lambda c: {r[0]: r for r in json.loads((p / f"{c}.json").read_text(encoding="utf-8"))["dvy"]["y"]}
    assert y("8454")[2025][2] is None and y("2230")[2025][2] > 0


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
