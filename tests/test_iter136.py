"""第 136 輪測試（不連網、不連資料庫）：配股、面額變更後還沒換算的官方值，依官方發行股數換算後列入一年位置與河流圖（R684～R687）；法人累計線畫到官方公布日（R688）。
執行：python3 tests/test_iter136.py"""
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
END = D("2026-11-13")
SPLIT = T131.SPLIT

# 名稱、事件、換算日、發行股數變動、預期倍數
FACTOR = [
    ("配股", ev("2026-07-03", "權息", 80, 64, "s"), END, [("2026-08-04", 1.2)], 1.2),
    ("配股裡股票的部分較小（2442）", ev("2026-09-08", "權息", 19.45, 16.26, "s"), END, [("2026-09-30", 1.07)], 1.07),
    ("同期可轉債小幅轉換，用新股上市那一天", ev("2026-07-03", "權息", 80, 64, "s"), END, [("2026-07-20", 1.01), ("2026-08-04", 1.2), ("2026-10-01", 1.02)], 1.2),
    ("變動日之前、換算日之後的股數變動不算", ev("2026-07-03", "權息", 80, 64, "s"), END, [("2026-07-02", 1.15), ("2026-08-04", 1.2), ("2026-11-14", 1.15)], 1.2),
    ("面額變更當天", SPLIT, D("2026-08-10"), [("2026-08-10", 10)], 10),
    ("接著又現金增資（6023）", ev("2026-07-17", "權息", 106, 88.7, "s"), END, [("2026-08-07", 1.15), ("2026-09-23", 1.2174)], None),
    ("只有現金增資", ev("2026-07-03", "權", 80, 64, "c"), END, [("2026-08-04", 1.2)], None),
    ("股數增加比參考價變動多（6225）", ev("2026-08-18", "權", 44.4, 30.04), END, [("2026-09-17", 2.1583)], None),
    ("減資", ev("2026-07-03", "減", 64, 80), END, [("2026-07-03", .8)], None),
    ("減資後又現金增資（3593）", ev("2026-07-03", "減", 8.1, 13.5), END, [("2026-07-03", .6), ("2026-08-04", 1.0896)], None),
    ("新股還沒上市", ev("2026-07-03", "權息", 80, 64, "s"), END, [("2026-08-04", 1.01)], None),
    ("沒有股數資料", ev("2026-07-03", "權息", 80, 64, "s"), END, [], None),
    ("還沒換算", ev("2026-07-03", "權息", 80, 64, "s"), type(END).max, [("2026-08-04", 1.2)], None),
]


def check_factor(src=EXP):
    x = T131.mod(src)
    return all(x.unit_factor(e, b, [(D(d), r) for d, r in j]) == w for _, e, b, j, w in FACTOR)


def check_val(src=EXP):
    """換算後：位置、範圍、河流圖倍數與線都用同一批換算過的值；提早換算的日子是除；沒有可靠倍數 → 和第 131 輪相同。"""
    x = T131.mod(src)
    e = ev("2026-07-03", "權息", 80, 64, "s")
    r = T131.rows([(O, 60), ("2026-07-03", 64), ("2026-12-01", 66)], [(O, 4), ("2026-11-13", 3.4)], [(O, 20), ("2026-11-13", 16.8)])
    v, b, vu = x.unit_valuation(r[::-1], [e], {"dy": [5, 1, 2]}, {}, [(D("2026-08-04"), 1.26)])
    ok = vu == {k: [["2026-07-03", "2026-11-12", 133, 1.26]] for k in ("pe", "pb")} and v["dy"] == [5, 1, 2]
    for k, j in (("pe", 2), ("pb", 3)):
        a = sorted(round(q[j] * 1.26, 2) if D("2026-07-03") <= q[0] < END else q[j] for q in r)
        ok = ok and v[k] == [round(sum(q <= r[-1][j] for q in a) / 242 * 100), a[0], a[-1]] and b[k]["n"] == 242
        ok = ok and b[k]["k"] == [a[-(-p * 242 // 100) - 1] for p in x.BAND_PCT] and all(q[1] for q in b[k]["s"])
    return ok and 0 < v["pe"][0] < 90 and [q[0] for q in b["pe"]["s"]] == ["2026-04-26", "2026-07-03", "2026-11-13"] and abs(b["pe"]["s"][1][1] - 4 / 1.26) < .01


def check_val2(src=EXP):
    x = T131.mod(src)
    c = T131.CASES[0]
    r = T131.rows(*c[2:5])
    old = x.unit_valuation(r, [c[1]], None, None)
    e = ev("2026-08-10", "調", 720, 72)                                                    # 本益比早 12 天就換算（5904）
    p = T131.rows([(O, 720), ("2026-08-10", 72)], [(O, 36), ("2026-07-29", 3.6)], [(O, 60), ("2026-08-10", 6)])
    v, b, vu = x.unit_valuation(p, [e], {}, None, [(D("2026-08-10"), 10.0)])
    return (list(old[2]["pe"][0]) == ["2026-09-02", "2026-11-08", 68] and x.unit_valuation(r, [c[1]], None, None, [(D("2026-10-05"), 1.02)]) == old
            and vu == {"pe": [["2026-07-29", "2026-08-09", 12, 10.0]]})


def check_seg(src=EXP):
    """QA136-1：每股淨值沒有變，換算只放大官方值 2 位小數的進位差 → 換算的那一段只有一條水平線，倍數仍是換算後的值。"""
    x = T131.mod(src)
    e = ev("2026-08-10", "調", 720, 72)
    r = [(d, 60 + i % 17, 8., round((60 + i % 17) / 67.9, 2)) if e["d"] <= str(d) < "2026-10-23" else (d, 60 + i % 17, 8., round((60 + i % 17) / 6.79, 2)) for i, (d, *_) in enumerate(T131.rows([(O, 720)], [(O, 8)], [(O, 60)]))]
    r = [(d, c * 10, pe, round(c / 6.79, 2)) if str(d) < e["d"] else (d, c, pe, pb) for d, c, pe, pb in r]
    _, b, vu = x.unit_valuation(r, [e], {}, None, [(D("2026-08-10"), 10.0)])
    s = [q for q in b["pb"]["s"] if q[0] >= e["d"]]
    return vu["pb"][0][3] == 10 and len(s) == 1 and abs(s[0][1] / 6.79 - 1) < .01 and b["pb"]["k"][0] > 8


def check_wire(src=EXP):
    return "jumps.get(code, ()), (bal or {}).get(code))" in src and "LAG(issued) OVER (PARTITION BY stock_id ORDER BY trade_date) p FROM foreign_holdings WHERE issued > 0" in src and "jumps[code].append((d, n / p))" in src


def check_page(stk=STK):
    names = ("disposeKCharts", "BAND_PCT", "BAND_NM", "bandView", "BAND_NOTE", "unitTxt", "unitHTML", "bandHTML", "renderBand")
    try:
        o = _node(T131.T37.HELPERS + "\n" + "\n".join(T131._grab(stk, n) for n in names) + T131.T37.MOCK + r""";
const box = (d, k) => { renderBand(d, k); return els['#bandBox'].innerHTML; }, m = ['2026-07-03', '2026-11-12', 89, 1.198], x = ['2026-01-05', '2026-02-02', 20];
console.log(JSON.stringify({ same: unitHTML({ pe: [m], pb: [m] }), two: unitHTML({ pe: [x, m] }), one: box(mk({ vu: { pe: [m] } }), 'pe'), both: box(mk({ vu: { pe: [x, m] } }), 'pe'), off: box(mk({ vu: { pe: [x] } }), 'pe') }));""")
    except Exception:  # noqa: BLE001 反證讓程式丟例外
        return False
    if o is None:
        return True
    t, u = "07/03～11/12（89 天，1.198 倍）的官方", "01/05～02/02（20 天）"
    conv = lambda n: f'<div class="muted small val-note">{t}{n}和股價不是同一個每股單位，由本站依官方發行股數增加的倍數換算後，列入一年位置與河流圖</div>'
    line, cut = f"{t}本益比由本站依發行股數換算過", f"線斷開 = {u}官方值和股價不是同一個每股單位"
    return (o["same"] == conv("本益比、淨值比") and o["two"].endswith(conv("本益比")) and o["two"].startswith(f'<div class="muted small val-note">{u}的官方本益比和股價不是同一個每股單位（') and "不列入" in o["two"]
            and line in o["one"] and "不是同一個" not in o["one"] and line in o["both"] and cut in o["both"] and line not in o["off"] and cut in o["off"])


def check_cum(stk=STK):
    """最後一筆之後：官方已公布的日子累計不變，還沒公布的留空；沒有公布日 → 照舊。"""
    js = T134.cut(stk, "  const at = (a, i) =>", "return j; };") + T134.cut(stk, "    let a = null;", "cum[i] = a;")
    f = lambda v, pub: f"((V, T, data) => {{ const last = V.length - 1; {js} return cum; }})({json.dumps(v)}, ['01', '02', '03', '04'], {json.dumps(pub)})"
    o = _node(f"console.log(JSON.stringify([{f([5, -2, None, None], {'pub': '04'})}, {f([5, -2, None, None], {'pub': '03'})}, {f([5, -2, None, None], {})}, {f([None] * 4, {'pub': '04'})}, {f([1, 2, 3, None], {'pub': '03'})}]));")
    return o is None or o == [[5, 3, 3, 3], [5, 3, 3, None], [5, 3, None, None], [None] * 4, [1, 3, 6, None]]


def check_real():
    """重新匯出後：有倍數的公司，換算的那一段河流圖沒有斷開；減資、混著現金增資的沒有倍數。"""
    n, no = 0, {"6023", "3321", "6225", "1563", "6176", "8103"}
    for p in sorted((T131.DATA / "stocks").glob("*.json")):
        t = p.read_text(encoding="utf-8")
        if '"vu":' not in t:
            continue
        x = json.loads(t)
        m = {k: [g for g in v if len(g) == 4] for k, v in x["vu"].items()}
        assert not (p.stem in no and any(m.values())), p.name
        for k, g in m.items():
            assert all(q[3] > 1.05 for q in g) and (len(g) < len(x["vu"][k]) or all(not (q[1] is None and a <= q[0] <= b) for q in x.get("band", {}).get(k, {}).get("s", []) for a, b, *_ in g)), p.name
        n += any(m.values())
    return n


def test_all():
    assert check_factor() and check_val() and check_val2() and check_seg() and check_wire() and check_page() and check_cum()
    assert "data.pub = App.latest.status?.datasets?.find(x => x.k === 'insti.' + data.market)?.d;" in STK
    n = check_real()
    print(f"  實際資料核對 {n} 檔" if n else "  （還沒有重新匯出的資料）")


def test_contrast():
    tbl = [("現金增資也換算", check_factor, 'e.get("k") != "c" and ', ""), ("還沒換算也給倍數", check_factor, "b != date.max and ", ""), ("不看參考價變動", check_factor, '<= e["p"] / e["r"] * (1 + UNIT_TOL)', "< 99"),
           ("不看同期其他變動", check_factor, "and abs(prod(x) / m - 1) <= UNIT_TOL", ""), ("變動日之前也算", check_factor, 'if e["d"] <= str(d) and d <= b]', "if d <= b]"), ("換算日之後也算", check_factor, 'if e["d"] <= str(d) and d <= b]', 'if e["d"] <= str(d)]'),
           ("小幅變動也算", check_factor, "1 + UNIT_TOL < m", "1 < m"), ("用同期全部變動", check_factor, "return m if ok", "return prod(x) if ok"),
           ("河流圖還是不列入", check_val, "                if m:\n", "                if 0:\n"), ("乘除相反", check_val, 'm if str(d) >= e["d"] else 1 / m', '1 / m if str(d) >= e["d"] else m'), ("換算沒四捨五入", check_val, "round(r[j] * g[r[0]], 2)", "r[j] * g[r[0]]"),
           ("容差看換算後的值", check_seg, "(band_series(raw, mul) or {})", "(band_series(rows) or {})"), ("沒寫倍數", check_val, "([round(m, 3)] if m else [])", "[]"), ("沒接線", check_wire, "jumps.get(code, ()), (bal", "(), (bal")]
    for name, f, a, b in tbl:
        assert EXP.count(a) == 1, (name, EXP.count(a))
        try:
            ok = f(EXP.replace(a, b))
        except Exception:  # noqa: BLE001
            ok = False
        assert not ok, name
    js = [("換算和不列入寫成同一句", check_page, "for (const c of [false, true]) { const l = vu[k].filter(x => !!x[3] === c)", "for (const c of [false]) { const l = vu[k]"), ("沒寫倍數", check_page, "${m ? `，${m} 倍` : ''}", ""),
          ("換算的也說線斷開", check_page, "UN = W.filter(x => !x[3])", "UN = W"), ("卡片沒寫換算", check_page, "M.length ? `", "false ? `"),
          ("還沒公布也補", check_cum, "T[i] <= data.pub; i++", "true; i++"), ("尾端照舊留空", check_cum, "T[i] <= data.pub; i++", "false; i++")]
    for name, f, a, b in js:
        assert STK.count(a) == 1, (name, STK.count(a))
        assert _node("console.log(1)") is None or not f(STK.replace(a, b)), name
    print(f"  反證 {len(tbl) + len(js)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter136.py ") == 1 and README.count("- 第 136 輪估值換算：") == 1
    s = "\n".join([*(ln for ln in (README + EXP + STK).splitlines() if "第 136 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/136").glob("0[23]*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter136 全部通過")
