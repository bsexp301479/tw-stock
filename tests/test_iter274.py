"""第 274 輪測試：成本殖利率的股本變動提醒；改折扣後平均成本頁一起更新；近一年 N% 和個股頁同一條規則。不連網、不連資料庫。執行：python3 tests/test_iter274.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter41 as T41  # noqa: E402
from twstock import export  # noqa: E402

TLS = (ROOT / "site/tools.js").read_text(encoding="utf-8")


def check_fee():
    """R1403：開過平均成本頁之後，在交易成本頁改折扣、最低手續費會跟著改；平均成本頁自己改的不影響交易成本頁。"""
    o = T41._flow("""
  TL.dt.d = '10'; TL.dt.m = '20'; await window.renderTools('ac'); await window.renderTools('dt'); inp('d', '2.8'); r.d = [TL.ac.d, TL.ac.m];
  inp('m', '1'); r.m = [TL.ac.d, TL.ac.m]; inp('d', ''); r.bad = TL.ac.d;
  inp('d', '6'); inp('m', ''); inp('d', '7'); inp('m', '20'); r.two = [TL.ac.d, TL.ac.m];
  await window.renderTools('ac'); inp('d', '5'); r.own = [TL.dt.d, TL.ac.d];
""")
    return o is None or [o["d"], o["m"], o["bad"]] == [["2.8", "20"], ["2.8", "1"], "2.8"] and o["two"] == ["7", "20"] and o["own"][1] == "5" and o["own"][0] != "5"


def check_cp():
    """第 275 輪 R1406：每月投入一整年剛好長填的年率；每月月底投入的結果少於每年年初一次投入同樣的總額，多於年底才投入。"""
    o = T41.T._node(T41.T._js("const f = (r, n) => tlCompound({ P: 0, M: 10000, r, n, y: 0 }).pop()[2]; console.log(JSON.stringify([f(8, 30), f(0, 3), f(-50, 1), f(-99, 2), f(100, 1)]));"))
    b = lambda r, n: sum(120000 * (1 + r / 100) ** k for k in range(1, n + 1))   # noqa: E731
    return o is None or abs(o[0] - 14085506) < 1 and b(8, 30) / 1.08 < o[0] < b(8, 30) and o[1] == 360000 and b(-50, 1) < o[2] < 120000 and o[3] > 0 and 120000 < o[4] < 240000


def check_re():
    """第 276 輪 R1407：同樣一年 8%，價格 0%＋殖利率 8% 再投入和不計股利差不到 0.1%；只有初始金額時完全相同；期初投入多於期末投入；第一年月底投入、價格 0% 的股利 = 本金 × 平均放 5.5 個月。"""
    o = T41.T._node(T41.T._js("""const f = o => tlCompound({ P: 0, M: 10000, r: 0, n: 30, y: 8, re: true, ...o }).pop();
console.log(JSON.stringify([f({})[2], f({ r: 8, y: 0 })[2], f({ begin: true })[2], f({ P: 1e6, M: 0 })[2], f({ P: 1e6, M: 0, r: 8, y: 0 })[2], f({ n: 1, re: false })[3], f({ n: 1, re: false, begin: true })[3]]));"""))
    return o is None or abs(o[0] / o[1] - 1) < .001 and o[2] > o[0] and abs(o[3] - o[4]) < 1 and abs(o[5] - 4400) < .01 and abs(o[6] - 5200) < .01


def check_chg(tls=TLS):
    return ("v.t !== '息' && v.k !== 'c' && !v.sp && Date.parse(last) - Date.parse(v.d) < 365 * 864e5)) TL.info.dm[1] = '近一年股本有變動，可能不準" in tls
            and "!E && o.y1 && (d.ev || [])" in tls)


def check_dy1():
    """R1404：去年同一季不重複算：2 元 ÷ 100 = 2%，不是 3 次的 3%。"""
    dv = [{"d": d, "t": "息", "c": 1.0} for d in ("2026-01-06", "2026-07-07", "2027-01-05")]
    of = [{"d": date.fromisoformat(d), "t": "息"} for d in ("2025-01-10", "2025-07-07", "2026-01-06", "2026-07-07", "2027-01-05")]
    f = lambda dy: export.dy_year(dv, of, [], 100.0, dy, date(2010, 1, 1), date(2027, 1, 5))   # noqa: E731
    return [r["d"] for r in export.dv_cash(dv, date(2027, 1, 5))] == ["2026-07-07", "2027-01-05"] and f(2.0) is None and f(4.0) in (None, 2.0) and export.dv_cash([], date(2027, 1, 5)) == []


if __name__ == "__main__":
    for t in (check_fee, check_cp, check_re, check_chg, check_dy1):
        assert t(), t.__name__
    assert not check_chg(TLS.replace("!E && o.y1 &&", "o.y1 &&"))
    print("test_iter274 OK")
