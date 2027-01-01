"""第 240 輪測試：每股淨值為負（R1313）、空值的原因（R1314）。執行：python3 tests/test_iter240.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import test_iter28 as T28  # noqa: E402

STK = (ROOT / "site" / "stock.js").read_text(encoding="utf-8")


def _line(prefix, n=1):
    i = STK.index(prefix)
    return "\n".join(STK[i:].split("\n")[:n])


def check_pb():
    js = ("const f = data => {\n" + _line("  const fund = data.fund || {}, pbNo", 2) + "\n const capSub = '', md = x => x;\n" + _line("  const fundSub = ")
          + "\n return [fund.pb ?? null, fundSub(fund.pb, false, pbNo), data.band ? Object.keys(data.band) : null]; };\n"
          "const F = pb => ({ pb, date: '12/31' });\nconsole.log(JSON.stringify([f({ fund: F(0.93), bs: { bv: -2.25 }, band: { pb: 1 } }), f({ fund: F(0.93), bs: { bv: -2.25 }, band: { pe: 1, pb: 1 } }),"
          " f({ fund: F(0.93), bs: { bv: 2.25 }, band: { pb: 1 } }), f({ fund: F(0.93), band: { pb: 1 } }), f({ fund: F(null), bs: { bv: -1 } }), f({})]));")
    o = T28._node(js)
    no = "每股淨值為負，不適用；資料 12/31"
    return o is None or o == [[None, no, None], [None, no, ["pe"]], [0.93, "資料 12/31", ["pb"]], [0.93, "資料 12/31", ["pb"]], [None, "官方未提供；資料 12/31", None], [None, "官方未提供", None]] or o


def check_fin():
    js = "const f = (L, F) => {" + _line("  const no1 = L[1] == null") + "\n return [no1, noM]; };\nconsole.log(JSON.stringify([f([1, null, 0, 0, 0, null], { c: { e: 4 } }), f([1, -0.1, 0, null, null, 0], { c: { e: 4 } }), f([1, 2, 0, 3, 3, 9], { c: { e: 4 } }), f([1, 2, 0, null, null, -9], { c: { e: 4 } }), f([1, null, 0, 0, 0, null], { c: { e: null } })]));"
    o = T28._node(js)
    a = "沒有上一季的累計，無法相減"
    return o is None or o == [[a, a], ["", "當季營收為 0，無法計算"], ["", ""], ["", "當季營收為負（累計相減），不計算"], ["", ""]] or o


def test_all():
    assert check_pb() is True, check_pb()
    assert check_fin() is True, check_fin()
    for w in ("no1 || `年增 ${ey(", "L[3] == null && noM ||", "[gone ? ['信用交易', '--', 'flat', '沒有最新行情']", "每股淨值為負，不畫淨值比河流圖", "months.reduce((a, m) => a + (cur(m)?.[2] || 0), 0)"):
        assert w in STK, w


if __name__ == "__main__":
    test_all()
    print("OK")
