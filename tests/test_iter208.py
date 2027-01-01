"""第 208 輪測試：季報比較基礎不同的提醒、單季 EPS 下滑條件、質借成數、複利的 ETF 配息率。
用法：python3 tests/test_iter208.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, STK, TOOLS = (Path(ROOT, "site", p).read_text(encoding="utf-8") for p in ("app.js", "stock.js", "tools.js"))


def _rev(cur, prev, off=None):
    """2024～2026/11 月營收：2025 年每月 prev、2026 年每月 cur；最後一列帶官方累計（去年）off。"""
    R = [[y, m, {2024: prev, 2025: prev, 2026: cur}[y], 0, 0, 0, 0] for y in (2024, 2025, 2026) for m in range(1, 13) if (y, m) <= (2026, 11)]
    R[-1] += [cur * 11, off if off is not None else prev * 11]
    return R


def check_base(stk=STK):
    q = [[202603, 1, 1, None, None, 1, 1]]
    C = {"ins": ({"q": q, "t": "ins"}, _rev(100, 100, 770)), "same": ({"q": q, "t": "fh"}, _rev(100, 100, 1105)), "ci": ({"q": q, "t": "ci"}, _rev(100, 100, 770)),
         "miss": ({"q": q, "t": "fh"}, [r for r in _rev(100, 100, 770) if r[:2] != [2025, 4]]), "old": ({"q": [[202504, 1, 1, None, None, 1, 1]], "t": "fh"}, _rev(100, 100, 770)),
         "opp": ({"q": q, "t": "ci", "y4": [[900, 1, 1], [1000, 1, 1]]}, _rev(120, 100)), "dir": ({"q": q, "t": "ci", "y4": [[1300, 1, 1], [1000, 1, 1]]}, _rev(120, 100)),
         "near": ({"q": q, "t": "ci", "y4": [[999, 1, 1], [1000, 1, 1]]}, _rev(102, 100)), "one": ({"q": q, "t": "ci", "y4": [[900, 1, 1], None]}, _rev(120, 100))}
    o = _node("""
const out = {}; let cur; const el = n => ({ insertAdjacentHTML: (p, h) => out[cur].push([n, h.replace(/<[^>]*>/g, '')]) });
const document = { querySelectorAll: () => [el('no'), el('eps')] }, $ = () => ({ closest: () => el('y4') });
const fmt = (n, d) => n.toFixed(d), sgn = (n, d) => (n > 0 ? '+' : '') + n.toFixed(d);
""" + _grab(stk, "renderBase") + f"\nfor (const [k, [F, R]] of Object.entries({json.dumps(C)})) {{ cur = k; out[k] = []; renderBase(F, R); }} console.log(JSON.stringify(out));")
    if o is None:
        return True
    if o == "ERR" or any(o[k] for k in ("same", "ci", "miss", "old", "dir", "near", "one")):
        return o
    return (len(o["ins"]) == 1 and o["ins"][0][0] == "eps" and "2025 年 1～11 月累計營收" in o["ins"][0][1] and "當時申報的" in o["ins"][0][1]
            and len(o["opp"]) == 1 and o["opp"][0][0] == "y4" and "-10.0%" in o["opp"][0][1] and "+15.0%" in o["opp"][0][1]) or o


def check_ed(app=APP):
    f = re.search(r"\{ id: 'ed',.*?f: (.*?), cols: \['eq', 'eb', 'ey'\]", app)
    if not f:
        return "找不到條件"
    o = _node(f"const isNum = v => typeof v === 'number', f = {f[1]};\nconsole.log(JSON.stringify([[-.33, -.17], [1, 2], [2, 1], [1, 1], [-1, 1], [null, 1], [1, null], [-.1, -.5]].map(([eq, eb]) => f({{ eq, eb }}))));")
    return o is None or o == [True, True, False, False, True, False, False, False] or o


def check_tools(t=TOOLS):
    i = t.index("  Object.assign(TL.pl, { p1: c, p2: '', cap")
    body = t[i:t.index(";", t.index("TL.info.cap = ", i)) + 1]
    j = t.index("  TL.info.cy = ")
    body += "\n" + t[j:t.index("\n", j)]
    o = _node("""const fmt = (n, d) => n.toFixed(d), dvmTxt = r => r.dvm >= 1.5 ? `前三年平均的 ${r.dvm} 倍` : '';
const run = (d, fx, E) => { const TL = { pl: { cap: '55' }, info: { fx } }, c = '10'; """ + body + """ return [TL.pl.cap, TL.info.cap.slice(0, 6), TL.info.cy]; };
console.log(JSON.stringify([run({ margin: 1 }), run({}), run({ margin: 1 }, true, { c: 5 }), run({ margin: 1 }, false, { c: 44.76, dvc: 4.936, dvm: 1.53 }), run({ margin: 1 }, false, { c: 10, dvc: 1, y1: 1 }), run({ margin: 1 }, false, { c: null, dvc: 1 })]));""")
    return o is None or o == [["60", "", ""], ["40", "這檔不在信用", ""], ["60", "證券商不限用", ""], ["60", "", "近一年配息率 11.03%（過去的配息，不代表未來；前三年平均的 1.53 倍），請自行填入"],
                              ["60", "", "近一年配息率 10.00%（過去的配息，不代表未來；掛牌未滿一年），請自行填入"], ["60", "", "最新一天沒有成交，沒有配息率，請自行填入"]] and "p2: '', cap: '60' });" in t and "(I && I.cy ? " in t or o


def test_all():
    for f in (check_base, check_ed, check_tools):
        r = f()
        assert r is True, (f.__name__, r)
    assert "renderBase(F, data.revenue)" in STK


def test_contrast():
    for name, f, s, a, b in [("一般業也提醒", check_base, STK, "F.t !== 'ci' && R?.[8]", "R?.[8]"), ("缺月也算", check_base, STK, "P.length === R[1] && ", ""), ("同方向也提醒", check_base, STK, "(a[0] - b[0]) * (x - y) < 0 &&", ""), ("差距小也提醒", check_base, STK, " && Math.abs(a[0] / b[0] - x / y) >= .05", ""),
                             ("門檻", check_base, STK, ">= .01", ">= 0"), ("用年增判斷", check_ed, APP, "isNum(x.eq) && isNum(x.eb) && x.eq < x.eb", "x.ey < 0"), ("一律 60%", check_tools, TOOLS, "d.margin ? '60' : '40'", "'60'"),
                             ("外幣沒寫", check_tools, TOOLS, "TL.info.cap = TL.info.fx ?", "TL.info.cap = false ?")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert f(s.replace(a, b)) is not True, name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
