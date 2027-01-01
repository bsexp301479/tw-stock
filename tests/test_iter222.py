"""第 222 輪測試：面額變更的張數換算（R1249）、較早的缺口提示（R1250）。不連網、不連資料庫。
執行：python3 tests/test_iter222.py"""
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from twstock import health as H
from twstock.tradingcal import trading_days
from twstock.collectors import catchup as C
import test_iter52 as T

STK = (ROOT / "site/stock.js").read_text(encoding="utf-8")


def test_lots():
    """有面額變更的 ck 時用它的倍數、不再用融資的；沒有 ck 時照舊。"""
    line = next(x for x in STK.splitlines() if x.startswith("  const CK = data.ck"))
    o = T._node("const ev = [{ d: '2026-12-28', t: '調' }], SD = [], G = { k: [{ d: '2026-12-28', k: 3.9474, t: '調' }] }; const f = data => { " + line + " return lots(); };\n"
                "console.log(JSON.stringify([f({ ck: [['2026-12-28', 4, 1, 1]] }), f({ ck: [['2026-10-01', 0.5, 0]] }), f({})]));")
    k = {"d": "2026-12-28", "k": 3.9474, "t": "調"}
    assert o is None or o == [[{"d": "2026-12-28", "k": 4, "t": "面", "g": 1}], [{"d": "2026-10-01", "k": 0.5, "t": "減", "g": 0}, k], [k]], o


def test_old_gaps():
    now = datetime(2027, 1, 15, 22)
    D = H.due_days(now, H.MEDIAN_DAYS, set())
    full = {s.key: {d: H.Row(10 ** 6, 10 ** 6, 10 ** 6, 10 ** 6) for d in trading_days(D[0] - timedelta(days=40), D[-1], set())} for s in H.SPECS}
    assert C.old_gaps(full, now, 10, set()) is None
    full["sbl.TWSE"] = {d: r for d, r in full["sbl.TWSE"].items() if d not in (D[3], D[4], D[-2])}
    out = C.old_gaps(full, now, 10, set())
    assert out and f"{D[3]:%m/%d}、{D[4]:%m/%d}" in out and f"{D[-2]:%m/%d}" not in out and "--catch-up --days" in out, out
    assert C.old_gaps(full, now, 20, set()) is None
    assert " 等 " in C.old_gaps({k: {} for k in full}, now, 10, set())
    assert int(re.search(r"--days (\d+)", out).group(1)) >= 20 - 3


if __name__ == "__main__":
    test_lots()
    test_old_gaps()
    print("OK")
