"""第 195 輪測試：獲利不是來自本業、EPS 大減的說明、近 4 季與前 4 季對照、比較頁候選名單一行、主動 ETF 代號只列一次、頁首日期不重複。
用法：python3 tests/test_iter195.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export  # noqa: E402

APP, STK, CMP, CSS = ((ROOT / "site" / f).read_text() for f in ("app.js", "stock.js", "compare.js", "app.css"))
EXP = (ROOT / "twstock" / "export.py").read_text()
YI = 100000


def check_sum(src=EXP):
    i = src.index("def fin_sum4(")
    env = {}
    exec(src[i:src.index("\ndef ", i + 1)], env)
    f = env["fin_sum4"]
    cum = {(2024, 2): (10, 0, 1, 2, 0), (2024, 4): (100, None, 20, 30, 0), (2025, 2): (60, 5, -5, 9, 0), (2025, 4): (120, 5, None, 9, 0)}
    return f(cum, 2025, 2) == [150, 14, 37] and f(cum, 2024, 4) == [100, 20, 30] and f(cum, 2025, 4) is None and f(cum, 2024, 2) is None


def check_wire(src=EXP, stk=STK):
    return ('if fb["t"] == "ci" and (y4 := fin_sum4(' in src and "if (tab === 'fund' && F?.y4) renderY4(F.y4);" in stk and stk.index("renderBs(data.bs, F);") < stk.index("renderY4(F.y4);")
            and "F?.y4 && y4Src(F.y4[0], F.e4) ?" in stk)


def test_data():
    """匯出的近 4 季和個股檔近 4 季單季營收合計相同（單季都有時）。"""
    n = 0
    for c in ("2330", "1605", "2379", "1303", "6669"):
        p = ROOT / "site" / "data" / "stocks" / f"{c}.json"
        F = json.loads(p.read_text()).get("fin") if p.exists() else None
        if F and F.get("y4") and None not in (v := [r[5] for r in F["q"][-4:]]) and len(v) == 4:
            assert sum(v) == F["y4"][0][0], c
            n += 1
    p = ROOT / "site" / "data" / "stocks" / "2881.json"
    if p.exists():
        assert "y4" not in (json.loads(p.read_text()).get("fin") or {})          # 金控不列


def check_src(stk=STK):
    o = _node(_grab(APP, "fmt") + "\n" + _grab(APP, "isNum") + "\n" + _grab(stk, "y4Yi") + "\n" + _grab(stk, "y4Src") + f"""
console.log(JSON.stringify([[9, -80000, 21550000], [9, 0, 5], [9, 100000, 200000], [9, 100000, 199999], [9, 140000, -1690000], [9, -1, -5], [9, -1, 0], [9, 5000, 20000]].map(x => y4Src(x, null)).concat([y4Src([-1, 5, -5], -1), y4Src([9, -5, 5], -0.1), y4Src([9, -5, 5], 0.1)])));""")
    return o is None or ([x.split("：")[1].split("（")[0] if x else "" for x in o] == ["獲利來自本業以外", "獲利來自本業以外", "一半以上來自本業以外", "", "本業有獲利，虧損來自本業以外", "", "", "一半以上來自本業以外", "", "", "獲利來自本業以外"]
                         and o[0].startswith("近 4 季營業利益 -0.8 億、淨利 215.5 億：") and "營業利益 500 萬、淨利 0.2 億" in o[7] and "本站沒有細項" in o[0])


def check_dn(stk=STK):
    ln = next(x for x in stk.splitlines() if x.startswith("  const finDn = "))
    tpl = next(x for x in stk.splitlines() if x.startswith("    ${finDn ? "))
    o = _node(_grab(APP, "fmt") + "\n" + _grab(APP, "isNum") + "\nconst f = (e4, e4p, VAL) => { const F = { e4, e4p };\n" + ln + "\n return `" + tpl.strip() + "`.replace(/<[^>]+>/g, ''); };\n"
              "console.log(JSON.stringify([f(8.5, 18.14, { pe: [80] }), f(2, 3, { pe: [49.9] }), f(2.01, 3, {}), f(-1, 3, {}), f(null, 3, {}), f(1, -3, {})]));")
    return o is None or o == ["近 4 季 EPS 一年前 18.14 元 → 現在 8.50 元（減少 53%）；EPS 減少時本益比會升高，位置高不代表股價漲", "近 4 季 EPS 一年前 3.00 元 → 現在 2.00 元（減少 33%）", "", "", "", ""]


def check_tbl(stk=STK):
    o = _node("\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls")) + "\nlet out; const $ = s => s.endsWith('.bs') ? null : { insertAdjacentHTML: (p, h) => { out = h; } };\n" + _grab(stk, "y4Yi") + "\n" + _grab(stk, "renderY4") + f"""
const f = y => {{ renderY4(y); return out.replace(/<\\/t[hd]>/g, '|').replace(/<\\/tr>/g, '/').replace(/<[^>]+>/g, ''); }};
console.log(JSON.stringify([f([[1379 * {YI}, 145 * {YI}, -5 * {YI}], [1000 * {YI}, -10 * {YI}, 10 * {YI}]]), f([[{YI}, -5000, 0], null]), f([[50 * {YI}, -2 * {YI}, 9 * {YI}], [2 * {YI}, -1 * {YI}, 9 * {YI}]])]));""")
    return o is None or o == ["4 季合計|近 4 季|前 4 季|增減|/營收|1,379 億|1,000 億|+37.9%|/營業利益|145.0 億|-10.0 億|轉盈|/淨利|-5.0 億|10.0 億|轉虧|/",
                              "4 季合計|近 4 季|/營收|1.0 億|/營業利益|-500 萬|/淨利|0 萬|/", "4 季合計|近 4 季|前 4 季|增減|/營收|50.0 億|2.0 億|25 倍|/營業利益|-2.0 億|-1.0 億|--|/淨利|9.0 億|9.0 億|0.0%|/"]


def check_misc(app=APP, stk=STK, cmp=CMP, css=CSS):
    return ("P.d[last] === App.latest.date ? '' : `${P.d[last]} 收盤`}</span>" in stk and cmp.count('<div class="cmp-r">${') == 3 and "持股日：${actDates(R)}" not in app
            and "的重疊（日期是持股日）：${actDates(R)}</div>" in app and ".cmp-r{display:contents}" in css and "a.chip{display:inline-flex;align-items:center}" in css
            and "@media (max-width:380px){#blBox{padding-left:8px;padding-right:8px}}" in css and css.index(".cmp-r{display:contents}") < css.index("@media (max-width:720px){.cmp-r{display:flex"))


def test_all():
    for f in (check_sum, check_wire, check_src, check_dn, check_tbl, check_misc):
        assert f(), f.__name__


def test_contrast():
    for name, f, src, a, b in [("沒扣去年同季", check_sum, EXP, "r[0] + r[1] - r[2] for r in", "r[0] + r[1] for r in"), ("金控也列", check_wire, EXP, 'if fb["t"] == "ci" and (y4', 'if (y4'), ("兩倍門檻", check_src, STK, "ni >= op * 2", "ni >= op"),
                               ("虧損沒寫", check_src, STK, "op > 0 && ni < 0 ?", "false ?"), ("門檻不對稱", check_dn, STK, "F.e4 * 1.5 <= F.e4p", "F.e4 < F.e4p"), ("沒有位置也寫", check_dn, STK, "VAL?.pe?.[0] >= 50 ? '；EPS", "true ? '；EPS"),
                               ("轉虧寫成百分比", check_tbl, STK, "p > 0 ? v < 0 ? '轉虧' : v", "p > 0 ? v")]:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_data()
    test_contrast()
    print("OK")
