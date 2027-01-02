"""第 131 輪測試（不連網、不連資料庫）：股本變動前後，和股價不是同一個單位的官方值不列入一年位置與河流圖（R640～R645）。
用造的序列執行 export.py 的函式，畫面文字在 node 執行，實際資料只讀 site/data。執行：python3 tests/test_iter131.py"""
import json
import sys
import types
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter37 as T37  # noqa: E402
import test_iter61 as T61  # noqa: E402

_grab, _node = T28._grab, T28._node
EXP = (ROOT / "twstock/export.py").read_text(encoding="utf-8")
STK = (ROOT / "site/stock.js").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
DATA = ROOT / "site/data"
D = date.fromisoformat


def mod(src):
    m = types.ModuleType("twstock.export")
    m.__package__ = "twstock"
    exec(compile(src, "export.py", "exec"), m.__dict__)
    return m


def rows(px, eps, bps, n=242, end="2026-12-23"):
    """n 個連續日；px、eps、bps = [(起日, 值)]，官方值 = 收盤 ÷ 每股數字（2 位小數，None = 虧損）。"""
    out = []
    for i in range(n):
        d = D(end) - timedelta(days=n - 1 - i)
        c, e, b = ([v for a, v in s if D(a) <= d][-1] for s in (px, eps, bps))
        out.append((d, c, e and round(c / e, 2), round(c / b, 2)))
    return out


O = "2026-01-01"
def ev(d, t, p, r, k=None):
    return {"d": d, "t": t, "p": p, "r": r, "k": k}


# 名稱、事件、收盤、每股盈餘、每股淨值、預期不列入的 pe、pb（起日含, 迄日不含）
SPLIT = ev("2026-08-10", "調", 720, 72)
CASES = [
    ("除權等第三季財報（6669）", ev("2026-09-02", "權", 7800, 2615, "s"), [(O, 7800), ("2026-09-02", 2600)], [(O, 298), ("2026-08-10", 312), ("2026-11-09", 113)], [(O, 755), ("2026-08-10", 735), ("2026-11-09", 322)], ("2026-09-02", "2026-11-09"), ("2026-09-02", "2026-11-09")),
    ("除權那一季的財報不算", ev("2026-07-16", "權息", 137.5, 107.5, "s"), [(O, 137.5), ("2026-07-16", 107.5)], [(O, 6.65), ("2026-08-12", 5.3), ("2026-11-10", 5.7)], [(O, 30.7), ("2026-08-12", 24.5), ("2026-11-10", 25.4)], ("2026-07-16", "2026-11-10"), ("2026-07-16", "2026-11-10")),
    ("除權後淨值不變、只有盈餘跳動", ev("2026-07-16", "權", 100, 75, "s"), [(O, 100), ("2026-07-16", 75)], [(O, 5), ("2026-11-10", 4)], [(O, 20)], ("2026-07-16", "2026-11-10"), ("2026-07-16", "2026-11-10")),
    ("現金增資", ev("2026-08-18", "權", 44.4, 30, "c"), [(O, 44), ("2026-08-18", 30)], [(O, None)], [(O, 3), ("2026-11-13", 10.4)], None, ("2026-08-18", "2026-11-13")),
    ("上櫃當天換算", SPLIT, [(O, 720), ("2026-08-10", 72)], [(O, 30), ("2026-08-10", 3), ("2026-11-10", 3.4)], [(O, 60), ("2026-08-10", 6), ("2026-11-10", 7)], None, None),
    ("盈餘提早、淨值延後（5904）", SPLIT, [(O, 720), ("2026-08-10", 72)], [(O, 31.4), ("2026-07-27", 3.4)], [(O, 60), ("2026-07-27", 68), ("2026-10-27", 7.8)], ("2026-07-27", "2026-08-10"), ("2026-08-10", "2026-10-27")),
    ("減資提早換算（2380）", ev("2026-06-29", "減", 6.6, 23.86), [(O, 6.6), ("2026-06-29", 23.8)], [(O, .2), ("2026-05-15", 1.05)], [(O, 2.6), ("2026-05-15", 9.55), ("2026-08-13", 9.85)], ("2026-05-15", "2026-06-29"), ("2026-05-15", "2026-06-29")),
    ("減資，盈餘自己的跳動不準就用淨值（1563）", ev("2026-09-07", "減", 66, 84.66), [(O, 66), ("2026-09-07", 84)], [(O, .44), ("2026-08-07", 1.06), ("2026-11-04", 2.68)], [(O, 37.9), ("2026-08-07", 38.2), ("2026-11-04", 49.2)], ("2026-09-07", "2026-11-04"), ("2026-09-07", "2026-11-04")),
    ("減資在窗口之前（3593）", ev("2026-04-01", "減", 7.72, 12.87), [(O, 12)], [(O, None)], [(O, 1.86), ("2026-06-30", 4.79)], None, ("2026-04-26", "2026-06-30")),
    ("上櫃在窗口第一天之前，不拿後來的增資當換算", ev("2026-04-26", "調", 12.3, 31.3), [(O, 31)], [(O, None)], [(O, 8.6), ("2026-06-30", 24)], None, None),
    ("股價真的大跌、盈餘真的大增，沒有股本變動", ev("2026-07-16", "息", 100, 75), [(O, 100), ("2026-07-16", 30)], [(O, 5), ("2026-05-12", 50)], [(O, 20), ("2026-08-12", 60)], None, None),
    ("變動不到 15%", ev("2026-07-16", "權", 100, 85.1, "s"), [(O, 100), ("2026-07-16", 85)], [(O, 5), ("2026-11-10", 4)], [(O, 20), ("2026-11-10", 16)], None, None),
    ("剛好 15%", ev("2026-07-16", "權", 100, 85, "s"), [(O, 100), ("2026-07-16", 85)], [(O, 5), ("2026-11-10", 4)], [(O, 20), ("2026-11-10", 16)], ("2026-07-16", "2026-11-10"), ("2026-07-16", "2026-11-10")),
    ("還沒換算到最後一天", ev("2026-12-01", "減", 10, 20), [(O, 10), ("2026-12-01", 20)], [(O, 1)], [(O, 8)], ("2026-12-01", None), ("2026-12-01", None)),
    ("過了期限看不出換算", ev("2026-06-01", "權", 100, 50, "s"), [(O, 100), ("2026-06-01", 50)], [(O, 5)], [(O, 20)], None, None),
    ("第四季的季底跨年", ev("2025-10-31", "權", 100, 70, "s"), [("2025-01-01", 70)], [("2025-01-01", 5), ("2026-03-16", 3.7)], [("2025-01-01", 20), ("2026-03-16", 14.8)], "WIN", "WIN"),
]


def check_gaps(src=EXP):
    x = mod(src)
    for name, e, px, eps, bps, pe, pb in CASES:
        r = rows(px, eps, bps, end="2026-08-20" if pe == "WIN" else "2026-12-23")
        want = {}
        for k, v in (("pe", pe), ("pb", pb)):
            a, b = ("2025-10-31", "2026-03-16") if v == "WIN" else v or (None, None)
            want[k] = {q[0] for q in r if a and D(a) <= q[0] and (b is None or q[0] < D(b))}
        got = {k: {q[0] for q in r for a, b in v if a <= q[0] < b and q[2 if k == "pe" else 3]} for k, v in x.unit_gaps(r, [e]).items()}
        if got != want:
            return False
    return True


def check_val(src=EXP):
    """位置、範圍、百分位、線都只用同一批日子；殖利率不變；最後一天還沒換算 → 不輸出；沒有不列入的日子 → 同一個物件。"""
    x = mod(src)
    _, e, px, eps, bps, *_ = CASES[0]
    r = rows(px, eps, bps)
    s = lambda q, j: [a[j] for a in q if a[j] and a[j] > 0]
    val = {**x.stock_valuation({"pe": s(r, 2), "pb": s(r, 3)}, {"pe": r[-1][2], "pb": r[-1][3]}), "dy": [93, 1.58, 12.39]}
    band = x.band_series(r)
    v, b, vu = x.unit_valuation(r[::-1], [e], val, band)
    keep = [q for q in r if not D("2026-09-02") <= q[0] < D("2026-11-09")]
    ok = list(v) == ["pe", "pb", "dy"] and v["dy"] == val["dy"] and vu == {k: [["2026-09-02", "2026-11-08", 68]] for k in ("pe", "pb")}
    for k, j in (("pe", 2), ("pb", 3)):
        a = sorted(s(keep, j))
        ok = ok and v[k] == [round(sum(q <= keep[-1][j] for q in a) / len(a) * 100), a[0], a[-1]] and b[k]["n"] == len(a) == 174
        ok = ok and b[k]["k"] == [a[-(-p * len(a) // 100) - 1] for p in x.BAND_PCT] and [q for q in b[k]["s"] if q[1] is None] == [["2026-09-02", None]] and b[k]["s"][-1][0] == "2026-11-09"
    ok = ok and val["pe"] != v["pe"] and v["pe"][1] > 20 and x.unit_valuation(r, [], val, band)[0] is val and x.unit_valuation(r, [], val, band)[1:] == (band, {})
    c = CASES[3]                                                             # 虧損：只有淨值比的日期（QA131-3）
    r = rows(*c[2:5])
    ok = ok and list(x.unit_valuation(r, [c[1]], None, None)[2]) == ["pb"]
    c = CASES[13]
    r = rows(*c[2:5])
    v, b, vu = x.unit_valuation(r, [c[1]], {"pe": [1, 2, 3], "pb": [1, 2, 3], "dy": [5, 1, 2]}, x.band_series(r))
    ok = ok and v == {"dy": [5, 1, 2]} and b == {} and vu["pe"] == [["2026-12-01", "2026-12-23", 23]]
    r = rows(*CASES[0][2:5], n=180)                                          # 扣掉 68 天只剩 112 天 → 不輸出
    v, b, _ = x.unit_valuation(r, [CASES[0][1]], {"pe": [1, 2, 3], "pb": [1, 2, 3]}, x.band_series(r))
    return ok and v == {} and b == {} and x.unit_valuation(r, [CASES[0][1]], None, None)[0] is None and x.unit_valuation([], [], None, None) == (None, None, {})


def check_wire(src=EXP):
    loop = src[src.index("for code, rows in prices.items():"):]
    i = loop.find("stock_val[code], stock_band[code], vu = unit_valuation(val_rows.get(code, []), ev, stock_val.get(code), stock_band.get(code), jumps.get(code, ()), (bal or {}).get(code))")
    # 在 val、band、選股的淨值比位置之前換掉；官方當天的值（fund）與市場中位數（_load_valuation 裡）不經過這裡
    return (0 < i < loop.index('**({"val": ') < loop.index('"pbp": pos_show((stock_val.get(code)') and '**({"vu": vu} if vu and not cap else {}),' in loop
            and "unit_" not in src[src.index("def _load_valuation"):src.index("return (mv or None")] and src.count("unit_valuation(") == 2)


VU = {"pe": [["2026-07-27", "2026-07-29", 3]], "pb": [["2026-08-10", "2026-10-22", 51]]}


def check_page(stk=STK):
    names = ("disposeKCharts", "BAND_PCT", "BAND_NM", "bandView", "BAND_NOTE", "unitTxt", "unitHTML", "bandHTML", "renderBand")
    try:
        o = _node(T37.HELPERS + "\n" + "\n".join(_grab(stk, n) for n in names) + T37.MOCK + "const VU = " + json.dumps(VU) + r""";
const box = (d, k) => { renderBand(d, k); return els['#bandBox'].innerHTML; }, B = mk().band, gap = { pe: [['2026-11-18', '2026-11-18', 1]] };
renderBand(mk({ vu: gap }), 'pe'); const hid = created[created.length - 1].ser.map(s => s.data.map(p => p.color ? 1 : 0).join(''));
console.log(JSON.stringify({ hid, year: unitTxt({ pb: [['2025-12-23', '2026-03-13', 49]] }, 'pb'), two: unitHTML(VU), one: unitHTML({ pe: VU.pb, pb: VU.pb }),
  gap: box(mk({ vu: gap }), 'pe'), loss: box(mk(), 'pe'), both: box(mk({ vu: gap, band: { ...B, pe: { ...B.pe, s: [['2026-11-16', null], ...B.pe.s.slice(1)] } } }), 'pe'),
  none: box(mk({ vu: gap, band: { d: B.d, pb: B.pb } }), 'pe'), nob: bandHTML(mk({ vu: gap, band: undefined }), ''), cap: bandHTML(mk({ band: undefined }), 'X') }));""")
    except Exception:  # noqa: BLE001 反證讓程式丟例外
        return False
    if o is None:
        return True
    line = lambda t: f'<div class="muted small val-note">{t}和股價不是同一個每股單位（股本變動後還沒換算，或提早換算），不列入一年位置與河流圖</div>'
    u, z = "線斷開 = 11/18～11/18（1 天）官方值和股價不是同一個每股單位", "線斷開 = 當時近 4 季 EPS ≤ 0"
    return (o["hid"] == ["0100"] * 5 + ["0000"] and o["year"] == "2025/12/23～2026/03/13（49 天）" and o["two"] == line("07/27～07/29（3 天）的官方本益比") + line("08/10～10/22（51 天）的官方淨值比") and o["one"] == line("08/10～10/22（51 天）的官方本益比、淨值比")
            and u in o["gap"] and z not in o["gap"] and u not in o["loss"] and z in o["loss"] and u in o["both"] and z in o["both"]
            and "或今天的官方值還沒換算" in o["none"] and "或今天的官方值還沒換算" in o["nob"] and "或今天的官方值" not in o["cap"]
            and stk.count("${data.vu ? unitHTML(data.vu) : ''}\n    ${finUp ?") == 1)


def check_real(src=EXP):
    """實際資料：有 vu 的個股檔，用收盤、val、band 核對；沒有 vu 的不檢查。還沒重新匯出 → 0。"""
    n = 0
    for p in sorted((DATA / "stocks").glob("*.json")):
        t = p.read_text(encoding="utf-8")
        if '"vu":' not in t:
            continue
        x, n = json.loads(t), n + 1
        assert "capchg" not in x and any(e["t"] != "息" and abs(e["r"] / e["p"] - 1) >= 0.1 - 1e-9 for e in x["ev"]), p.name
        for k, g in ((k, [q for q in v if len(q) == 3]) for k, v in x["vu"].items()):     # 第 136 輪：有第 4 個值的已換算，線不斷開
            assert all(a <= b and c > 0 for a, b, c in g), p.name
            if k in x.get("band", {}):
                s = x["band"][k]["s"]
                assert all(any(q[1] is None and q[0] <= a for q in s) and not any(q[1] and a <= q[0] <= b for q in s) for a, b, _ in g), p.name
    return n


def test_all():
    assert check_gaps() and check_val() and check_wire() and check_page()
    n = check_real()
    print(f"  實際資料核對 {n} 檔" if n else "  （還沒有重新匯出的資料）")


def test_contrast():
    tbl = [("不檢查變動幅度", check_gaps, 'or abs(e["r"] - e["p"]) < least * e["p"]', ""), ("15% 改大於", check_gaps, ') < least *', ') <= least *'), ("除息也算", check_gaps, 'if e["t"] not in CAP_TYPES or abs(e["r"] - e["p"]) <', 'if abs(e["r"] - e["p"]) <'),
           ("除權用事件後第一次跳動", check_gaps, 'lo, hi = nq if e["t"] in', 'lo, hi = nq - timedelta(days=60) if e["t"] in'), ("只看淨值跳動", check_gaps, "for s in pe + pb)", "for s in pb)"), ("季底算錯", check_gaps, "d0.month // 10", "0"),
           ("不看提早換算", check_gaps, "d0 - timedelta(days=90)", "d0"), ("盈餘都用淨值的日期", check_gaps, "< abs(m) / 2 else y", "< 0 else y"),
           ("淨值不看方向", check_gaps, "y = y[0] if abs(y[1] - m) < abs(y[1]) else wait", "y = y[0]"), ("窗口前的上櫃也猜", check_gaps, 'elif d0 <= rows[0][0] and e["t"] == "調":', "elif False:"), ("沒等到就不列", check_gaps, "wait = date.max if", "wait = None if"),
           ("過期仍當成沒換算", check_gaps, "if rows[-1][0] <= hi and", "if True and"), ("迄日多一天", check_val, "if a <= r[0] < b and r[j]", "if a <= r[0] <= b and r[j]"), ("位置沒扣", check_val, 'val = {**(stock_valuation(s,', 'val = {**(val or stock_valuation(s,'),
           ("河流圖沒扣", check_val, "(band_series(raw, mul) or {}).items()", "(band or {}).items()"), ("最後一天照舊輸出", check_val, "if rows[-1][0] not in bad[k]}", "}"), ("殖利率不見", check_val, 'if k == "dy"}}', "if False}}"), ("沒排序", check_val, "rows, vu, bad = sorted(rows, key=lambda r: r[0])", "rows, vu, bad = list(rows)"),
           ("沒接線", check_wire, "vu = unit_valuation(", "vu = (lambda *a: a[2:] + ({},))("), ("股本變動 90 天內也輸出", check_wire, "if vu and not cap else", "if vu else")]
    tbl.append(("兩個指標的欄位對調", check_val, "unit_gaps(rows, ev, UNIT_LOW).items(), (2, 3))", "unit_gaps(rows, ev, UNIT_LOW).items(), (3, 2))"))
    for name, f, a, b in tbl:
        assert EXP.count(a) == 1, (name, EXP.count(a))
        try:
            ok = f(EXP.replace(a, b))
        except Exception:  # noqa: BLE001
            ok = False
        assert not ok, name
    js = [("兩個指標分開寫", "g[t] = [...(g[t] || []), BAND_NM[k][0]]", "g[t] = [BAND_NM[k][0]]"), ("斷線原因照舊寫虧損", "!(U || []).some(", "!([]).some("), ("沒寫斷線原因", "U ? `線斷開", "false ? `線斷開"), ("頁面沒接上", "${data.vu ? unitHTML(data.vu) : ''}", "")]
    js += [("空值前後連起來", "vals !== C && vals[i + 1] === null", "false"), ("收盤線也斷開", "vals !== C && vals[i + 1]", "vals[i + 1]"), ("跨年沒寫年份", "a.slice(0, 4) === b.slice(0, 4)", "true")]
    for name, a, b in js:
        assert STK.count(a) == 1, name
        assert _node("console.log(1)") is None or not check_page(STK.replace(a, b)), name
    print(f"  反證 {len(tbl) + len(js)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter131.py ") == 1 and README.count("- 第 131 輪估值單位：") == 1
    s = "\n".join([*(ln for ln in (README + EXP + STK).splitlines() if "第 131 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/131").glob("0[23]*.md"))])
    assert not [w for w in T61.WORDS if w in s], [w for w in T61.WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter131 全部通過")
