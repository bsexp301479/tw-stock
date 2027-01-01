"""第 137 輪測試（不連網、不連資料庫）：參考價變動 10%～15% 的配股，倍數可靠才換算後列入，其他照舊列入（R689～R691）；籌碼圖例跨年寫年份（R692）。
執行：python3 tests/test_iter137.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter131 as T131  # noqa: E402
import test_iter134 as T134  # noqa: E402

EXP, STK, README, _node, WORDS = T131.EXP, T131.STK, T131.README, T131._node, T131.T61.WORDS
D, O, ev = T131.D, T131.O, T131.ev
bal = lambda **s: {(int(k[1:5]), int(k[6])): (None, None, 20 * n, None, 20) for k, n in s.items()}      # 季底股數 n（權益 ÷ 每股淨值）
Q = bal(y2026q2=100, y2026q3=110)

# 名稱、變動那一季、倍數、各季季底股數、預期
SEASON = [
    ("季底股數增加", "2026-07-30", 1.1, Q, True), ("同一季有庫藏股（5292）", "2026-07-09", 1.1, bal(y2026q2=100, y2026q3=105.5), True), ("第一季比前一年第四季", "2026-02-10", 1.1, bal(y2025q4=100, y2026q1=110), True),
    ("財報還沒計入新股（2528）", "2026-07-28", 1.1504, bal(y2026q2=435.9, y2026q3=436.6), False), ("前一季就計入（5547）", "2026-07-07", 1.1261, bal(y2026q1=45.3, y2026q2=51, y2026q3=51), False),
    ("沒有這一季", "2026-07-30", 1.1, bal(y2026q2=100), False), ("沒有上一季", "2026-07-30", 1.1, bal(y2026q3=110), False), ("沒有資料", "2026-07-30", 1.1, {}, False),
]


def check_season(src=EXP):
    x = T131.mod(src)
    return all(x.unit_season(ev(d, "權息", 90, 80, "s"), m, b) is w for _, d, m, b, w in SEASON)


def check_val(src=EXP):
    """變動 11%：可靠的換算；不可靠的 val、band 原樣、vu 是空的；15% 以上不看季底股數，不可靠照舊不列入。"""
    x = T131.mod(src)
    r = T131.rows([(O, 90), ("2026-07-30", 81)], [(O, 5), ("2026-11-13", 4.5)], [(O, 25), ("2026-11-13", 22.5)])
    e, j, old = ev("2026-07-30", "權息", 90, 80, "s"), [(D("2026-08-20"), 1.1)], ({"pe": [1, 2, 3], "dy": [5, 1, 2]}, {"pe": 1}, {})
    f = lambda e, j, b, r=r: x.unit_valuation(r, [e], old[0], old[1], j, b)
    v, b, vu = f(e, j, Q)
    a = sorted(round(q[2] * 1.1, 2) if "2026-07-30" <= str(q[0]) < "2026-11-13" else q[2] for q in r)
    ok = vu == {k: [["2026-07-30", "2026-11-12", 106, 1.1]] for k in ("pe", "pb")} and v["pe"] == [round(sum(q <= r[-1][2] for q in a) / 242 * 100), a[0], a[-1]] and v["dy"] == [5, 1, 2] and all(q[1] for q in b["pe"]["s"])
    ok = ok and f(e, j, None) == f(e, [], Q) == f(ev("2026-07-30", "權", 90, 80, "c"), j, Q) == f(ev("2026-07-30", "減", 80, 90), j, Q) == f(ev("2026-07-30", "權息", 90, 81.1, "s"), j, Q) == old
    ok = ok and f(e, j, Q, [q[:2] + (5, 25) for q in r if str(q[0]) < "2026-11-01"]) == old                     # 還沒換算：位置照舊顯示
    big = ev("2026-07-30", "權息", 90, 75, "s")
    return ok and len(f(big, j, None)[2]["pe"][0]) == 4 and len(f(big, [], Q)[2]["pe"][0]) == 3


def check_leg(stk=STK):
    js = T134.cut(stk, "  const md0 = (i, j) =>", "</b></span>`;")
    o = _node(f"const T = ['2025-11-24', '2025-12-31', '2026-12-22', '2026-12-23'], last = 3, data = {{ pub: '2026-12-23' }}; {js} console.log(JSON.stringify([md0(3, 0), md0(3, 2), md0(3, 3), md0(0, 0), day(3, 1), (() => {{ const T = ['2026-12-22', '2026-12-23'], last = 1, data = {{}}; {js} return md0(1, 0); }})()]));")
    return (o is None or o == ["2025/11/24", "2026/12/22", "2026/12/23", "2025/11/24", "<span><b>2025/12/31</b></span>", "12/22"]) and stk.count('`<span class="muted">${md0(i, j)}</span>`') == 2


def check_real():
    """重新匯出後：10%～15% 的只有換算過的才寫在 vu；減資、現金增資、日期不可靠的沒有。"""
    n = 0
    for p in sorted((T131.DATA / "stocks").glob("*.json")):
        t = p.read_text(encoding="utf-8")
        if '"vu":' in t:
            x = json.loads(t)
            small = not any(e["t"] != "息" and abs(e["r"] / e["p"] - 1) >= 0.15 - 1e-9 for e in x["ev"])
            assert not small or all(len(g) == 4 for v in x["vu"].values() for g in v), p.name
            assert p.stem not in ("2528", "5547", "1529", "2063", "2348", "3356", "5519"), p.name
            n += small
    return n


def test_all():
    assert check_season() and check_val() and check_leg()
    n = check_real()
    print(f"  實際資料核對 {n} 檔" if n else "  （還沒有重新匯出的資料）")


def test_contrast():
    tbl = [("只看有沒有季報", check_season, "a > 0 and abs(b / a - m) < abs(b / a - 1)", "a > 0 and b > 0"), ("第一季沒跨年", check_season, "(y, q - 1) if q > 1 else (y - 1, 4)", "(y, q - 1)"),
           ("不看季底股數", check_val, "(m and unit_season(e, m, bal or {}))", "m"), ("不能換算的改成不列入", check_val, "                    continue\n                vu.setdefault", "                    pass\n                vu.setdefault"),
           ("15% 以上也要季底股數", check_val, 'if abs(e["r"] - e["p"]) < UNIT_MIN * e["p"] and not', "if not"), ("門檻留在 15%", check_val, "UNIT_LOW = 0.1 ", "UNIT_LOW = 0.15 "), ("門檻再往下", check_val, "UNIT_LOW = 0.1 ", "UNIT_LOW = 0.05 ")]
    for name, f, a, b in tbl:
        assert EXP.count(a) == 1, (name, EXP.count(a))
        try:
            ok = f(EXP.replace(a, b))
        except Exception:  # noqa: BLE001
            ok = False
        assert not ok, name
    for name, a, b in (("跨年沒寫年份", "? T[j].slice(5) : T[j]).replace(/-/g", "? T[j].slice(5) : T[j].slice(5)).replace(/-/g"), ("同一年也寫年份", "? T[j].slice(5) : T[j]).replace(/-/g", "? T[j] : T[j]).replace(/-/g")):
        assert STK.count(a) == 1, name
        assert _node("console.log(1)") is None or not check_leg(STK.replace(a, b)), name
    print(f"  反證 {len(tbl) + 2} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter137.py ") == 1 and README.count("- 第 137 輪估值換算到 10%：") == 1
    s = "\n".join([*(ln for ln in (README + EXP + STK).splitlines() if "第 137 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/137").glob("0[23]*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter137 全部通過")
