"""第 125 輪測試（不連網、不連資料庫）：歷年股利換成目前的單位（R606～R611）、ETF 分割前的配息除以倍數再算配息率（R609）。
export.py 的函式用造的資料執行，dvyHTML 在 node 執行；實際資料只讀 site/data，還沒重新匯出時略過。執行：python3 tests/test_iter125.py"""
import json
import re
import sys
from datetime import date
from math import prod
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter90 as T90  # noqa: E402

EXP, STK, README = T90.EXP, T90.STK, T90.README
D, E, _node = date.fromisoformat, T90.E, T90._node
NEW = ("split_mult", "stock_splits", "etf_splits", "div_unit", "div_years", "etf_div_row")


def fns(src=EXP):
    """改過的原始碼 → 可執行的函式（同一個命名空間，彼此呼叫得到）。"""
    ns = dict(vars(export))
    for k in ("SPLIT_LO, SPLIT_HI = ", "ETF_SPLITS = "):
        exec(next(ln for ln in src.splitlines() if ln.startswith(k)), ns)
    for n in NEW:
        exec(T90._grab_py(src, n), ns)
    return ns


def ev(d, t, p, r):
    return {"i": 0, "d": d, "t": t, "p": p, "r": r}


def off(d, t, p=0, r=0, a=(None, None, None), k=None, src="TWT49U"):
    return {**E(d, t, src, k, a), "p": p, "r": r}


def check_mult(src=EXP):
    f = fns(src)["split_mult"]
    return ([f(*x) for x in ((546, 136.5), (199.5, 99.8), (145.5, 36.4), (245.3, 35.04), (214.75, 26.84), (100, 40), (5.18, 25.9))] == [4, 2, 4, 7, 8, 2.5, 0.2]
            and type(f(199.5, 99.8)) is int)


def check_splits(src=EXP):
    n = fns(src)
    a = n["stock_splits"]([ev("2026-08-10", "調", 720.0, 72.0), ev("2026-06-30", "調", 208.0, 360.0), ev("2026-05-01", "調", 100.0, 75.0), ev("2026-04-01", "權", 100.0, 50.0), ev("2025-08-25", "面", 546.0, 136.5)],
                          [off("2025-08-25", "面", 546.0, 136.5), off("2022-10-31", "減", 268.0, 334.15), off("2024-08-15", "權", 745.0, 300.0)])
    P = lambda d, c, ch: {"d": d, "c": c, "ch": ch}
    G = P(["2025-10-30", "2025-11-26", "2026-04-22", "2026-05-04", "2026-06-01"], [245.3, 35.0, 175.0, 170.0, 34.0], [0, -0.04, None, -1.0, None])
    e = n["etf_splits"]("0052", G, ["2025-11-26", "2026-04-22", "2026-05-04", "2026-06-01"], {"2026-06-01"})
    return (a == [(D("2025-08-25"), 4, 0), (D("2026-08-10"), 10, 1)]                       # 減資、配股、小幅調整都不算；官方面額變更只算一次
            and e == [(D("2025-11-26"), 7, 1), (D("2026-04-22"), 0.2, 1)]                  # 官方除息日不算；合併算
            and n["etf_splits"]("0050", P(["2025-10-30"], [60.0], [0]), [], set()) == [(D("2025-06-18"), 4, 0)]
            and n["etf_splits"]("0050", P(["2025-06-10", "2025-06-18"], [188.0, 47.0], [0, 0.0]), ["2025-06-18"], set()) == [(D("2025-06-18"), 4, 1)]   # 日線補到分割日以前也只算一次
            and n["etf_splits"]("0056", P(["2025-10-30"], [60.0], [0]), [], set()) == [])


def check_unit(src=EXP):
    f = fns(src)["div_unit"]
    sp = [(D("2025-06-18"), 4, 0), (D("2026-03-01"), 2, 1)]
    e = [off("2024-07-16", "息", a=(1.0, 1.0, None)), off("2025-01-17", "息", a=(2.7, 2.7, None)), off("2025-06-18", "息", a=(0.36, 0.36, None)), off("2026-03-01", "息", a=(0.6, 0.6, None))]
    q = [off("2024-07-09", "權息", a=(3.419608, None, None), k="s"), off("2024-08-01", "權息", a=(9.0, 2.15, 65.0), src="TPEX_EX")]
    old = json.dumps([str(x) for x in e + q])
    ok = (f(e, sp) == {"y": [[2024, 0.125, 0, 1], [2025, 0.5175, 0, 2], [2026, 0.6, 0, 1]], "k": [["2025-06-18", 4, 0], ["2026-03-01", 2, 1]],    # 兩次累乘；變更當天的不換算
                        "o": [["2024-07-16", 1.0], ["2025-01-17", 2.7], ["2025-06-18", 0.36]]}
          and f(q, sp[:1]) == {"y": [[2024, None, None, 2, 0.854902]], "k": [["2025-06-18", 4, 0]], "o": [["2024-07-09", None, 3.419608], ["2024-08-01", 2.15]]}
          and f(q[1:], sp[:1])["y"] == [[2024, 0.5375, 65.0, 1]]                              # 配股每千股不換算
          and f(e[2:], sp[:1]) == {} and f(e, []) == {} and f([off("2024-01-01", "權", k="s")], sp) == {} and f([], sp) == {}
          and f(e[2:], sp)["k"] == [["2026-03-01", 2, 1]]
          and f([off("2022-11-16", "息", a=(1.71, 1.71, None))], [(D("2026-12-08"), 8, 1)])["y"] == [[2022, 0.2138, 0, 1]])   # QA125-1：0.21375 進位
    return ok and json.dumps([str(x) for x in e + q]) == old                               # 不改到傳進來的事件


def check_row(src=EXP):
    """ETF 配息率用的 dvc：分割前的 c ÷ m；c、p 不改。接線那幾行從 export_all 取出執行。"""
    n = fns(src)
    ls = src.splitlines()
    i = next(k for k, ln in enumerate(ls) if ln.startswith("            sp = etf_splits(code"))
    E_ = {"prices": {"d": ["2025-10-30", "2025-11-21", "2026-12-07", "2026-12-08"], "c": [140.0, 133.0, 214.75, 26.8], "ch": [0, 0, 1, -0.04]}, "gx": ["2025-11-21", "2026-12-08"],
          "dv": [{"d": "2025-12-01", "t": "息", "c": 3.0, "p": 136.55, "r": 133.55}, {"d": "2026-12-08", "t": "息", "c": 0.2, "p": 26.0, "r": 25.8}]}
    ns = {**n, "code": "0053", "E": E_, "eev": {"0053": [(D("2025-11-21"),)]}}
    exec("\n".join(x[12:] for x in ls[i:i + 4]), ns)
    dv = E_["dv"]
    return (dv[0] == {"d": "2025-12-01", "t": "息", "c": 3.0, "p": 136.55, "r": 133.55, "m": 8} and "m" not in dv[1]
            and n["etf_div_row"](dv, D("2026-12-08"))["dvc"] == 0.2 and n["etf_div_row"](dv, D("2026-11-30"))["dvc"] == 0.575
            and "**div_unit(oe, sp)}" in src and "**div_unit(events.get(code, []), [*(s for s in STOCK_SPLITS.get(code, ()) if s[0] < d_[0]), *stock_splits(ev, events.get(code, []))])}}" in src)


ETF = {"f": "2021-01-04", "y": [[2024, 1, 0, 2], [2025, 1.035, 0, 2], [2026, 1.6, 0, 2]], "k": [["2025-06-18", 4, 0]], "o": [["2024-01-17", 3], ["2024-07-16", 1], ["2025-01-17", 2.7]]}
S = {"f": "2021-01-04", "y": [[2025, None, None, 1, 1.709804], [2026, 0.525, 0, 1]], "k": [["2026-08-31", 2.5, 1], ["2026-12-01", 0.2, 0]], "o": [["2025-07-09", None, 3.419608], ["2026-07-06", 19.995014]]}


def check_card(stk=STK):
    plain = {k: ETF[k] for k in "fy"}
    a, b, c = _node(T90.JS_FN(stk) + "\nconst App = { latest: { date: '2026-12-23' } };\nconsole.log(JSON.stringify([" +
                    ", ".join(f"dvyHTML({json.dumps(y)}, {e})" for y, e in ((ETF, "true"), (S, "false"), (plain, "true"))) + "]));")
    su = lambda h: re.findall(r'<details class="note"><summary>(.*?)<i>說明</i></summary><div>(.*?)</div>', h)
    ta, tb = su(a), su(b)
    strip = re.sub(r' title="換算前[^"]*"', "", re.sub(r'<div class="muted small val-note">.*?</details></div>', "", a))
    return (ta[0] == ("2025/06/18 分割，1 單位變 4 單位；之前的金額已換成目前的單位",
                      "原金額：2024/01/17 3 元、2024/07/16 1 元、2025/01/17 2.7 元。換算 = 原金額 ÷ 之後每次變更的倍數。上方「配息與填息」的金額也是目前的單位，前收盤是當時的價格。")
            and '<td class="num" title="換算前的原金額：2024/01/17 3 元、2024/07/16 1 元">1</td>' in a and '<td class="num" title="換算前的原金額：2025/01/17 2.7 元">1.035</td>' in a
            and '<td class="num">1.6</td>' in a
            and tb[0][0] == "2026/08/31 推測面額變更，1 股變 2.5 股；2026/12/01 面額變更，5 股變 1 股；之前的金額已換成目前的每股"
            and tb[0][1] == "原金額：2025/07/09 權值＋息值 3.419608 元、2026/07/06 19.995014 元。換算 = 原金額 ÷ 之後每次變更的倍數；配股每千股是比例，不換算。上方「股利與填息」的金額也是目前的每股，前收盤是當時的價格。「推測」是本站由成交價和官方漲跌算出，沒有官方公告可核對。"
            and "合計 1.709804 元（已換算），無法拆分現金與配股；換算前的原金額：2025/07/09 權值＋息值 3.419608 元\">--" in b   # QA125-2：點「--」也看得到原金額
            and len(su(c)) == 1 and "換算前" not in c and strip == c)                         # 沒有換算的卡片和換算前的版面相同


def check_data():
    """site/data 已重新匯出時：每一筆原金額換算後相加 = 歷年表，次數與沒有 o 的年度不變；回傳核對檔數。"""
    n = 0
    for sub in ("stocks", "etfp"):
        for p in sorted((ROOT / "site/data" / sub).glob("*.json")):
            x = json.loads(p.read_text(encoding="utf-8"))
            Y = x.get("dvy") or {}
            assert ("o" in Y) == ("k" in Y), p.stem
            if "o" not in Y:
                continue
            n += 1
            mult = lambda d: prod(m for s, m, _ in Y["k"] if d < s)
            assert all(mult(o[0]) != 1 for o in Y["o"]), p.stem
            last = max(k[0] for k in Y["k"])
            for y, cash, *_ in Y["y"]:
                o = [r for r in Y["o"] if int(r[0][:4]) == y]
                if o and cash is not None and y < int(last[:4]):                            # 整年都在最後一次變更之前
                    assert abs(sum(r[1] / mult(r[0]) for r in o) - cash) < 1e-4 * len(o) + 1e-9, (p.stem, y)
            for r in x.get("dv", []) if sub == "etfp" else ():
                assert r.get("m", 1) == mult(r["d"]), (p.stem, r)
    return n


def test_export():
    assert check_mult()
    assert check_splits()
    assert check_unit()
    assert check_row()


def test_card():
    assert check_card()


def test_data():
    n = check_data()
    print(f"  核對 {n} 檔有換算的歷年股利" if n else "  （site/data 還沒有換算的歷年股利：改前的匯出，略過）")


def test_contrast():
    rows = [("不取整數", check_mult, EXP, "x = round(x) if abs(x / round(x) - 1) < 0.01 else x", "pass"), ("2.5 倍也取整數", check_mult, EXP, "- 1) < 0.01 else x", "- 1) < 0.5 else x"), ("合併當分割", check_mult, EXP, "return x if p > r else 1 / x", "return x"),
            ("減資也換算", check_splits, EXP, 'if e["t"] == "面"]', 'if e["t"] in ("面", "減")]'), ("上櫃往上調也換算", check_splits, EXP, 'e["r"] / e["p"] < SPLIT_LO', 'abs(e["r"] / e["p"] - 1) > 0.3'),
            ("配股也換算", check_splits, EXP, 'if e["t"] == "調" and', 'if e["t"] in ("調", "權") and'), ("面額變更算兩次", check_splits, EXP, 'if e["t"] == "調" and', 'if e["t"] in ("調", "面") and'),
            ("常數和推測算兩次", check_splits, EXP, 'if str(s[0]) < P["d"][0]]', "]"), ("官方除息當分割", check_splits, EXP, "if g not in ex and not", "if not"), ("0050 倍數錯", check_splits, EXP, "(date(2025, 6, 18), 4, 0)", "(date(2025, 6, 18), 5, 0)"),
            ("0050 日期錯", check_splits, EXP, "(date(2025, 6, 18), 4, 0)", "(date(2025, 7, 22), 4, 0)"), ("小幅調整也算", check_splits, EXP, "SPLIT_LO, SPLIT_HI = 0.7, 1.4", "SPLIT_LO, SPLIT_HI = 0.98, 1.4"),
            ("變更當天也換算", check_unit, EXP, 'for d, m, _ in sp if e["d"] < d)', 'for d, m, _ in sp if e["d"] <= d)'), ("只用最近一次", check_unit, EXP, 'n = lambda e: prod(m for d, m, _ in sp if e["d"] < d)', 'n = lambda e: ([m for d, m, _ in sp if e["d"] < d] or [1])[-1]'),
            ("用乘的", check_unit, EXP, "x and x / n(e)", "x and x * n(e)"), ("進位少 1", check_unit, EXP, " + 1e-9 for x in", " for x in"), ("配股也除", check_unit, EXP, 'for x in e["a"][:2]), e["a"][2])', 'for x in e["a"]),)'), ("原金額寫換算後", check_unit, EXP, '[[str(e["d"]), e["a"][1],', '[[str(e["d"]), e["a"][1] and e["a"][1] / n(e),'),
            ("沒換算也輸出", check_unit, EXP, "    if not old:\n        return {}\n", ""), ("配息率不除", check_row, EXP, 'r["c"] / r.get("m", 1)', 'r["c"]'), ("ETF 沒接上", check_row, EXP, ", **div_unit(oe, sp)}", "}"), ("分割當天也標", check_row, EXP, 'if r["d"] < str(d)', 'if r["d"] <= str(d)'),
            ("不寫推測", check_card, STK, "${g ? '推測' : ''}", ""), ("合併寫反", check_card, STK, "m < 1 ? dfmt(1 / m) : 1", "1"), ("看不到原金額", check_card, STK, '<td class="num"${tip(r)}>', '<td class="num">'), ("原金額不分年", check_card, STK, "!y || +o[0].slice(0, 4) === y", "true"),
            ("合計沒寫已換算", check_card, STK, "'（已換算）'", "''"), ("點 -- 看不到原金額", check_card, STK, "；換算前的原金額：${org(r[0])}", ""), ("沒換算也多一行", check_card, STK, "${Y.o ? `<div", "${true ? `<div")]
    for name, f, src, a, b in rows:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:
            ok = False
        assert not ok, name
    print(f"  反證 {len(rows)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter125.py ") == 1 and README.count("- 第 125 輪歷年股利換算：") == 1
    d = ROOT / "docs/iterations/125"
    s = "\n".join([T90._grab(STK, "dvyHTML"), *(T90._grab_py(EXP, n) for n in NEW), Path(__file__).read_text(encoding="utf-8"), *(ln for ln in README.splitlines() if "第 125 輪" in ln)] +
                  [p.read_text(encoding="utf-8") for p in d.glob("*.md")])
    assert T90.check_words(s) == [], T90.check_words(s)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
