"""
第 142 輪測試：F142-1 集保全部在 1 戶的週不列入、週變化照日期；F142-2 市值用的股數和股價同一種單位；F142-3 近 4 季 EPS 占六成以上的那一季；QA141-2 README 用字。
離線：python3 tests/test_iter142.py（node 不存在時畫面部分略過；重新匯出後多核對實際資料）
"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import test_iter45 as T45  # noqa: E402
from test_iter61 import WORDS  # noqa: E402
from twstock import export  # noqa: E402

_grab, _node = T45.T._grab, T45.T._node
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, HLP, HTML, README = SRC("twstock/export.py"), SRC("site/app.js"), SRC("site/stock.js"), SRC("site/help.js"), SRC("site/index.html"), SRC("README.md")
D0 = date(2026, 12, 14)


def _mut(src, a, b):
    assert src.count(a) == 1, (src.count(a), a)
    return src.replace(a, b)


def _fn(src, name):
    """用 src 裡的同名函式（反證時是改過的）。"""
    ns = dict(vars(export))
    exec(re.search(rf"^def {name}\(.*?(?=^\S)", src, re.S | re.M).group(0), ns)
    return ns[name]


def check_share(src=EXP):
    """R719：股票總人數 1 的週不列；2 人、只有一級的正常週照列；ETF 不套用。"""
    row = lambda c, etf, d, n: (c, etf, d, *[0] * 14, 1000, 1000, 0, 0, 0, 0, n, n)
    w = [date(2026, 12, 4), date(2026, 12, 11), date(2026, 12, 18)]
    s, e = _fn(src, "share_export")([row("A", 0, w[0], 9), row("A", 0, w[1], 1), row("A", 0, w[2], 8), row("B", 0, w[2], 2), row("C", 0, w[1], 7), row("C", 0, w[2], 1), row("E", 1, w[2], 1)])
    chip = _fn(src, "screen_chip")
    return (s["A"]["d"] == ["2026-12-04", "2026-12-18"] and s["A"]["n"] == [9, 8] and s["B"]["k"] == [100] and s["C"]["d"] == ["2026-12-11"] and e["E"]["n"] == [1]
            and chip(None, s["C"], None, "2026-12-18")["kh"] is None and chip(None, s["A"], None, "2026-12-18")["kh"] == 100)


def check_week(stk=STK):
    """週變化照日期找 1 週、4 週前：中間缺一週 → 1週「--」、4週照算；提早或延後 1 天的週照算。"""
    o = _node("const fmt = v => String(v), sgn = v => (v > 0 ? '+' : '') + v;\n" + _grab(stk, "shCards") + """
const f = (d, n) => { const z = d.map(() => 0); return shCards({ d, n, b: z, k: z, r: z, bn: z, z }, false)[3][3].match(/[14]週 [^<]+/g).join(); };
console.log(JSON.stringify([f(['2026-11-20', '2026-11-27', '2026-12-04', '2026-12-18'], [50, 40, 30, 10]), f(['2026-12-04', '2026-12-10', '2026-12-18'], [30, 25, 10]), f(['2026-12-18'], [10])]));""")
    return o is None or o == ["1週 --,4週 -40", "1週 -15,4週 --", "1週 --,4週 --"]


def check_shares(src=EXP):
    """R720、R721：差 1.9 倍以上才改用官方每日股數；換發那天自動接上；配股新股還沒上市不改；停牌用最後一根日線那天的股數。"""
    f = _fn(src, "unit_shares")
    R = lambda *n: [(D0 + timedelta(days=i), "x", 1, 1, 1, k) for i, k in enumerate(n)]
    ev = lambda t, i, p, r: [{"t": t, "d": D0 + timedelta(days=i), "p": p, "r": r}]
    return ([f(112, R(28, 28), []), f(112, R(28, 112), []), f(1045, R(154), []), f(80.7, R(110.9), []), f(141, R(100), []), f(25, R(72), []), f(10, R(100, 100), ev("面", 1, 100, 10))]
            == [28, 112, 154, 80.7, 141, 72, 100]
            and f(112, R(28, None), []) == 28 and f(5, [], []) == 5 and f(5, R(None), []) == 5
            and [f(3, R(1, 1, 1), ev("權", 1, 78, 26)), f(3, R(1, 1.02, 1.02), ev("權息", 1, 78, 26)), f(3, R(1, 1, 3), ev("權", 1, 78, 26)), f(1, R(1, 1, 3), ev("權", 1, 78, 26))] == [3, 3, 3, 3]
            and f(4, R(1, 1), ev("權", 1, 100, 95)) == 1)


def check_swap(src=EXP):
    """7734 換發新股：公司資料先變 4 倍；換發日股價變四分之一、發行股數變 4 倍，市值前後相同，週轉率也接得上。"""
    f, d = _fn(src, "unit_shares"), [D0 + timedelta(days=i) for i in range(3)]
    a = [(d[0], 28_000_000), (d[1], 28_000_000)]
    b = [*a, (d[2], 112_000_000)]
    return (export.cap_turnover(1500, 215776, f(112_000_000, a, [])) == (420.0, 0.77) and export.cap_turnover(375, 863104, f(112_000_000, b, [])) == (420.0, 0.77)
            and export.cap_turnover(375, 863104, f(28_000_000, b, [])) == (420.0, 0.77))


def check_top(src=EXP):
    """R722：近 4 季有一季占六成以上；剛好六成算；其他三季合計虧損 → 負的；虧損、不足四季、缺一季、換算不出來（None）→ 不寫。"""
    f = _fn(src, "fin_top")

    def cum(*q, y=2025):                                            # q = 去年 Q1 起的單季 EPS → 累計
        out, t = {}, 0
        for i, v in enumerate(q):
            t = v if i % 4 == 0 else None if None in (t, v) else round(t + v, 6)
            out[(y + i // 4, i % 4 + 1)] = (0, 0, 0, 0, t)
        return out
    z = [0.5, 0.5, 0.5]
    return ([f(cum(*z, 5.64, 0.66, -0.83, -0.89)), f(cum(*z, 0.66, 0.41, 1.64, 5.32)), f(cum(*z, 19.5, 22, 27.2, 29.4)), f(cum(*z, 1, 6, 2, 1)), f(cum(*z, 1.1, 5.9, 2, 1)), f(cum(*z, 5, 5, -3, -3))]
            == [-202504, 202603, None, 202601, None, -202601]
            and [f(cum(*z, -1, -1, 1, 0.5)), f(cum(1, 2)), f({}), f(cum(None, 0.5, 0.5, 9, 1, 1, 1)), f(cum(*z, 1, 1, -1, -1))] == [None] * 5)


def check_text(app=APP, stk=STK):
    """R723：文字只寫季別與占比；沒有 top 時本益比欄、本益比卡和改前相同。"""
    o = _node("const fmt = (v, n) => v == null ? '--' : v.toFixed(n);\n" + re.search(r"^const topTxt = .*?;$", app, re.M).group(0) + "\nconst c = [" + re.search(r"^  pe: (\[.*?, 1\]),   ?dy|^  pe: (\[.*?, 1\]), dy:", app, re.M).group(2) + "][0];\n"
              "console.log(JSON.stringify([topTxt(202603, '近 4 季 EPS '), topTxt(-202504, '近 4 季 EPS '), topTxt(undefined), topTxt(null), c[2](7.5, { top: 202603 }), c[2](1.01, { top: -202504 }), c[2](21.02, { top: null })]));")
    return ((o is None or o == ["2026Q3 占近 4 季 EPS 六成以上", "2025Q4 以外三季合計虧損", "", "", '7.50<span class="sub2">2026Q3 <br>占六成以上</span>', '1.01<span class="sub2">2025Q4 以外<br>三季合計虧損</span>', "21.02"])
            and "const peTop = topTxt(data.top, '近 4 季 EPS ');" in stk and stk.count("subs(fundSub(fund.pe, true, peNo), peTop") == 2 and app.count("(by === 'pe' ? '「占六成以上」") == 1)


def check_wire(src=EXP, stk=STK):
    """四個數字共用同一個股數；股本變動 90 天內、沒有本益比不寫 top；DR 的說明。"""
    a, b = src.index("shares = {c: unit_shares(n, prices.get(c, ()), events.get(c, ()), held.get(c)) for c, n in shares.items()}"), src.index("= _load_valuation(cur, shares)")
    js = _node("const T = name => { const data = { name };\n" + re.search(r"^  const drT = .*?;(?=   //)", stk, re.M).group(0) + "\nreturn drT('收盤 × 目前發行股數'); };\nconsole.log(JSON.stringify([T('泰金寶-DR'), T('台積電')]));")
    return (src.index("events[code].append(") < a < b and src.count("shares.get(code)") == 3 and src.count("shares[code]") == 2   # 第 270 輪：和官方每日發行股數核對
            and "top = fin_top(fin.get(code, {})) if not cap and code in fund and fund[code][0] else None" in src
            and src.index("fin[code], eadj = eps_rebase(") < src.index("top = fin_top(") and "top" in export.SCREEN_KEYS and '"top": top, "mc": mc, "to": to,' in src
            and stk.count("drT(") == 3 and (js is None or js == ["收盤 × 在台灣掛牌的股數", "收盤 × 目前發行股數"]))


def test_all():
    for f in (check_share, check_week, check_shares, check_swap, check_top, check_text, check_wire):
        assert f(), f.__name__


def test_data():
    """實際資料：沒有 1 戶的週；top 用個股檔的單季 EPS 重算（剛好在六成附近、兩季相同的捨入差略過）；選股欄和個股檔相同。"""
    S = json.loads(SRC("site/data/screen.json"))
    if "top" not in S:
        return print("  還沒有重新匯出，略過實際資料")
    T, n, near = dict(zip(S["codes"], S["top"])), 0, 0
    for p in (ROOT / "site/data/stocks").glob("*.json"):
        j = json.loads(p.read_text(encoding="utf-8"))
        assert 1 not in j.get("sh", {}).get("n", []), p.stem
        assert T.get(p.stem, j.get("top")) == j.get("top"), p.stem
        q = [r[1] for r in j.get("fin", {}).get("q", [])[-4:]]
        if len(q) < 4 or None in q or j.get("capchg") or not (j["fund"] or {}).get("pe"):
            assert not j.get("top"), p.stem
            continue
        t, m = sum(q), max(q)
        if abs(m - 0.6 * t) < 0.03 or abs(t) < 0.03 or abs(m - t) < 0.03 or m - sorted(q)[2] < 0.03:
            near += 1
            continue
        w = j["fin"]["q"][max(i for i in range(4) if q[i] == m) - 4][0] if t > 0 and m >= 0.6 * t else None
        assert j.get("top") == (w and w * (-1 if m > t else 1)), (p.stem, q, j.get("top"))
        n += 1
    print(f"  實際資料：{n} 檔相符，{near} 檔在界線附近略過，有 top 的 {sum(x is not None for x in S['top'])} 檔")


def test_docs():
    assert README.count("python3 tests/test_iter142.py ") == 1 and README.count("- 第 142 輪修正數字：") == 1
    assert "季配不會算成 5 次" not in README and README.count("剛好滿 365 天的那一次不再算進去") == 1                       # QA141-2
    assert HLP.count("存託憑證（DR）只算在台灣掛牌的部分") == 1 and T45.check_data(HLP) == []
    assert all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in HTML for n, s in (("app.js", APP), ("stock.js", STK), ("help.js", HLP)))
    s = "\n".join([*(x for x in (README + EXP + APP + STK).splitlines() if "第 142 輪" in x), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/142").glob("0[2-3]*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


def test_contrast():
    R = [("1 戶照列", check_share, EXP, " and (r[1] or r[-1] > 1))", ")"), ("ETF 也套用", check_share, EXP, "(r[1] or r[-1] > 1)", "r[-1] > 1"), ("2 人也不列", check_share, EXP, "r[-1] > 1)", "r[-1] > 2)"),
         ("週變化照筆數", check_week, STK, "sh.d.findIndex(d => wk(sh.d[i]) - wk(d) === k)", "i - k"), ("日期要剛好", check_week, STK, "Math.floor((Date.parse(d) / 864e5 + 3) / 7)", "(Date.parse(d) / 864e5 + 3) / 7"),
         ("全部改用官方", check_shares, EXP, "1 / SHARE_GAP < n / x[-1][1] < SHARE_GAP", "False"), ("只看偏多", check_shares, EXP, "1 / SHARE_GAP < n / x[-1][1]", "0 < n / x[-1][1]"),
         ("配股空窗也改", check_shares, EXP, "return n if wait else x[-1][1]", "return x[-1][1]"), ("任何除權都等", check_shares, EXP, 'e["p"] >= SHARE_GAP * e["r"]', "True"),
         ("面額變更也等", check_shares, EXP, 'any(e["t"] in ("權", "權息") and', "any("), ("從不改用", check_swap, EXP, "return n if wait else x[-1][1]", "return n"),
         ("門檻用大於", check_top, EXP, "v * 10 < t * FIN_TOP", "v * 10 <= t * FIN_TOP"), ("虧損也寫", check_top, EXP, "None if t <= 0 or", "None if"), ("不分虧損", check_top, EXP, "(-1 if v > t else 1)", "1"),
         ("只看三季", check_top, EXP, "range(4 if k else 0)", "range(3 if k else 0)"),
         ("沒有季別", check_text, APP, "}Q${Math.abs(t) % 100} `", "}`"), ("卡片沒接上", check_text, STK, "subs(fundSub(fund.pe, true, peNo), peTop, uw, valSub", "subs(fundSub(fund.pe), uw, valSub"),
         ("股本變動也寫", check_wire, EXP, "if not cap and code in fund", "if code in fund"), ("加權本益比沒用到", check_wire, EXP, "    shares = {c: unit_shares(", "    shares2 = {c: unit_shares("), ("沒有傳日線", check_wire, EXP, "unit_shares(n, prices.get(c, ())", "unit_shares(n, ()"), ("DR 沒寫", check_wire, STK, "endsWith('-DR')", "endsWith('-XX')")]
    n = 0
    for name, f, src, a, b in R:
        m = _mut(src, a, b)
        try:
            bad = f(stk=m) if src is STK and f in (check_text, check_wire) else f(m)
        except (ValueError, TypeError, AttributeError, KeyError):
            bad = False
        assert not bad, name
        n += 1
    print(f"  反證 {n} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter142 全部通過")
