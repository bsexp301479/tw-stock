"""第 134 輪測試（不連網、不連資料庫）：官方值單位的門檻由 20% 改 15%、本益比換算日不受獲利變化誤導（R670、R671），累計線缺日畫水平、比較頁當沖線缺日斷開（R672、R673）。
執行：python3 tests/test_iter134.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter131 as T131  # noqa: E402

EXP, STK, README, _node, WORDS = T131.EXP, T131.STK, T131.README, T131._node, T131.T61.WORDS
CMP = (ROOT / "site/compare.js").read_text(encoding="utf-8")
D, O, ev = T131.D, T131.O, T131.ev

# 名稱、事件、收盤、每股盈餘、每股淨值、預期不列入的 pe、pb（起日含, 迄日不含）
CASES = [
    ("配股 15～20%（1294）", ev("2026-07-03", "權息", 58, 46.5, "s"), [(O, 58), ("2026-07-03", 46)], [(O, 4), ("2026-11-13", 3.4)], [(O, 20), ("2026-11-13", 16.8)], ("2026-07-03", "2026-11-13"), ("2026-07-03", "2026-11-13")),
    ("配股不到 15%（1231）", ev("2026-07-30", "權息", 90.3, 80.72, "s"), [(O, 90), ("2026-07-30", 81)], [(O, 4.94), ("2026-11-13", 4.45)], [(O, 25.1), ("2026-11-13", 23.75)], None, None),
    ("減資 15% 等財報（8103）", ev("2026-06-08", "減", 74.7, 86.11), [(O, 85)], [(O, 3.41), ("2026-08-12", 4.41)], [(O, 38.2), ("2026-08-12", 49.6)], ("2026-06-08", "2026-08-12"), ("2026-06-08", "2026-08-12")),
    ("當天已換算，後來獲利增加的幅度剛好接近（5381）", ev("2026-05-13", "調", 22.5, 26.45), [(O, 25)], [(O, .96), ("2026-05-13", .72), ("2026-08-17", .86)], [(O, 9.1), ("2026-05-13", 10.86)], None, None),
    ("面額變更當天換算，本益比只有獲利的跳動（之後虧損）", T131.SPLIT, [(O, 720), ("2026-08-10", 72)], [(O, 30), ("2026-07-20", 35), ("2026-08-10", None)], [(O, 60), ("2026-08-10", 6)], None, None),
]


def check_gaps(src=EXP):
    x = T131.mod(src)
    for _, e, px, eps, bps, *want in CASES:
        r = T131.rows(px, eps, bps)
        if x.unit_gaps(r, [e]) != {k: [(D(a), D(b)) for a, b in ([w] if w else [])] for k, w in zip(("pe", "pb"), want)}:
            return False
    return True


def cut(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


def check_cum(stk=STK):
    """中間沒有資料的日子 = 前一天的累計；第一筆之前、最後一筆之後（官方尚未公布）仍是空值。"""
    js = cut(stk, "  const at = (a, i) =>", "return j; };") + cut(stk, "    let a = null;", "(a += v ?? 0));")
    f = lambda v: f"((V) => {{ const last = V.length - 1; {js} return cum; }})({json.dumps(v)})"
    o = _node(f"console.log(JSON.stringify([{f([None, 5, None, None, -8, 0, None])}, {f([1, 2, 3])}, {f([None, None])}, {f([None, 4])}]));")
    return o is None or o == [[None, 5, 5, 5, -3, -3, None], [1, 3, 6], [None, None], [None, 4]]


def check_dt(cmp=CMP):
    """當沖線：空值前那一點的線段透明、單獨一天有圓點；季線（有圓點）照舊。"""
    js = cut(cmp, "    A.forEach((a, j) => { const s = g.addLineSeries(", "s.setMarkers(one); });")
    o = _node("""const css = x => x, run = same => { const S = [], dfx = () => 0, fx = same ? dfx : () => 1, times = ['a', 'b', 'c', 'd', 'e', 'f', 'g'], A = [[1, null, 0, null, 2, 3, null], [1, 2, 3, 4, 5, 6, 7]];
  const g = { addLineSeries: () => { const s = { m: [], setData(d) { s.d = d; }, setMarkers(m) { s.m = m; } }; S.push(s); return s; } };
""" + js + """
  return S.map(s => [s.d.map(p => 'value' in p ? p.color ? 'x' : 'o' : '-').join(''), s.m.map(m => m.time + m.shape + m.color).join()]); };
console.log(JSON.stringify([run(true), run(false)]));""")
    return o is None or o == [[["x-x-ox-", "acircle--cmp1,ccircle--cmp1"], ["ooooooo", ""]], [["o-o-oo-", ""], ["ooooooo", ""]]]


def check_real():
    """重新匯出後：1294、6023 有不列入的日子，5519（配股 5%）與 5381（當天已換算）沒有。"""
    has = lambda c: '"vu":' in (T131.DATA / f"stocks/{c}.json").read_text(encoding="utf-8")
    return has("1294") and [has(c) for c in ("6023", "5519", "5381")] == [True, False, False]


def test_all():
    assert check_gaps() and check_cum() and check_dt()
    print("  實際資料核對 4 檔" if check_real() else "  （還沒有重新匯出的資料）")
    assert "中間沒有資料的日子線會斷開，前後都沒有資料的單獨一天畫成圓點" in CMP
    assert "crosshairMarkerBackgroundColor: css(`--cmp${j + 1}`)" in cut(CMP, "const s = g.addLineSeries(", "s.setData(")   # QA134-1：缺日前一天滑鼠移過去看得到圓點


def test_contrast():
    tbl = [("門檻照舊 20%", check_gaps, EXP, "UNIT_MIN = 0.15 ", "UNIT_MIN = 0.2 "), ("門檻降到 10%", check_gaps, EXP, "UNIT_MIN = 0.15 ", "UNIT_MIN = 0.1 "),
           ("獲利變化當成換算", check_gaps, EXP, "abs(m) > 1 and ", ""), ("不看接不接近", check_gaps, EXP, "< abs(m) / 2 else y", "< 9 else y"),
           ("累計缺日是空值", check_cum, STK, "(a == null || i > z) ?", "true ?"), ("最新一天也補", check_cum, STK, "a == null || i > z", "a == null"), ("第一筆之前畫 0", check_cum, STK, "a == null || i > z", "i > z"),
           ("當沖線連過去", check_dt, CMP, "fx === dfx && a[i + 1] === null", "false"), ("季線也斷開", check_dt, CMP, "fx === dfx && a[i + 1] === null", "a[i + 1] === null"),
           ("單獨一天看不到", check_dt, CMP, "if (one.length) s.setMarkers(one);", "if (0) s.setMarkers(one);"), ("每一點都畫圓點", check_dt, CMP, "a[i - 1] == null && a[i + 1] == null ?", "true ?")]
    for name, f, src, a, b in tbl:
        assert src.count(a) == 1, (name, src.count(a))
        assert (f is not check_gaps and _node("console.log(1)") is None) or not f(src.replace(a, b)), name
    print(f"  反證 {len(tbl)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter134.py ") == 1 and README.count("- 第 134 輪單位門檻與斷線：") == 1
    s = "\n".join([*(ln for ln in (README + EXP + STK + CMP).splitlines() if "第 134 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/134").glob("0[23]*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter134 全部通過")
