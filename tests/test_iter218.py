"""第 218 輪測試：河流圖縱軸以股價為主（R1241，取代 D68）。不連網、不連資料庫。
執行：python3 tests/test_iter218.py"""
import json
from pathlib import Path

import test_iter52 as T

STK = (Path(__file__).resolve().parent.parent / "site" / "stock.js").read_text(encoding="utf-8")


def check(src=STK):
    """股價 50～100。依序：都不超過 3 倍、剛好 3 倍（不排除）、兩條超過、排除後上緣留白還裝得下（不寫圖外）、有空值、五條都超過、收盤有空值不能當成 0（QA218-01）。"""
    o = T._node(src[src.index("  const bandAxis = "):src.index("\n  };", src.index("  const bandAxis = ")) + 5] + """
const C = [50, null, 100], f = L => { const r = bandAxis(L, C); return [r.out.map(Number).join(''), r.off]; };
console.log(JSON.stringify([f([[60, 60, 60], [120, 120, 250]]), f([[60, 60, 60], [300, 300, 300]]), f([[60, 60, 60], [90, 90, 90], [310, 400, 900], [500, 600, 1200]]),
  f([[290, 290, 290], [310, 310, 310]]), f([[null, 60, null], [null, 800, null]]), f([[400, 400, 400], [500, 500, 500], [600, 600, 600], [700, 700, 700], [800, 800, 800]]), f([[295, 295, 295], [370, 370, 370]])]));""")
    o = json.loads(o) if isinstance(o, str) and o != "ERR" else o
    return o is None or o == [["00", []], ["00", []], ["0011", [2, 3]], ["01", []], ["01", [1]], ["11111", [0, 1, 2, 3, 4]], ["01", [1]]]


def check_wiring(src=STK):
    """只有倍數線會傳排除，收盤線一定決定縱軸；說明用真的在圖外的線。"""
    b = T._grab(src, "renderBand")
    return ("BL.forEach((l, i) => add(l, css('--blue'), ...BAND_STY[i], AX.out[i]));" in b and "add(C, css('--text'), 0, 2);" in b
            and "o ? { autoscaleInfoProvider: () => null } : {}" in b and "AX.off.length ? `圖的高度以股價為主，第 " in b)


def test_all():
    assert check() and check_wiring()


def test_contrast():
    for a, b in (("hi(C) * 3", "hi(C) * 4"), ("hi(l) > hi(C)", "hi(l) >= hi(C)"), ("out[i] && hi(l) > top", "out[i]"), ("const v = a => a.filter(x => x != null)", "const v = a => a")):
        assert STK.count(a) == 1, a
        assert T._node("console.log(1)") is None or not check(STK.replace(a, b)), a
    assert not check_wiring(STK.replace("...BAND_STY[i], AX.out[i]", "...BAND_STY[i]"))


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
