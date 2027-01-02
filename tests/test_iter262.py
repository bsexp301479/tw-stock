"""第 262、263 輪測試：現金增資不當成配股、更早的官方配股也用來換算 EPS、剛好 10% 的配股也換算。不連網、不連資料庫。執行：python3 tests/test_iter262.py"""
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock import export  # noqa: E402

EXP = (ROOT / "twstock/export.py").read_text(encoding="utf-8")
A = 1_000_000


def _mk(rows):
    """rows：季 → (累計淨利, 加權股數, 季底股數, 季底權益)，單位 A。"""
    return ({k: (9 * A, 3 * A, A, round(n * A), Decimal(str(round(n / w, 2)))) for k, (n, w, s, e) in rows.items()},
            {k: (99 * A, A, round(e * A), round(e * A), Decimal(str(e / s))) for k, (n, w, s, e) in rows.items()})


def check_cash(f=None):
    """R1374：季底股數多 12%、加權也剛好接近：權益只多淨利 → 配股，換算；另外多 20.5% → 現金增資，不換算。"""
    f = f or export.eps_rebase
    R = lambda e: _mk({(2026, 2): (5, 1, 1, 20), (2026, 3): (7.5, 1.12, 1.12, 22.5 + e)})   # noqa: E731
    return f(*R(0), [])[1] == [[202603, 1.12]] and f(*R(.12 * 20 * 1.4), [])[1] == [[202603, 1.12]] and f(*R(.12 * 20 * 1.6), [])[1] == [] and f(*R(20 * .205), [])[1] == []


def check_old(f=None):
    """R1375：2025-08 配股 5%（季底股數比不到 10%，只能靠事件）；富邦媒的數字：去年 Q3 單季 1.82 → 2.11。"""
    f = f or export.eps_old
    first = date(2025, 10, 30)
    e = lambda d, t, k, s, p=105.0: {"d": d, "t": t, "p": p, "r": 100.0, "k": k, "src": "x", "dr": None, "a": (None, None, s)}   # noqa: E731
    off = [e(date(2025, 8, 21), "權", "s", None), e(date(2026, 1, 5), "權", "s", None), e(date(2025, 3, 3), "減", None, None), e(date(2024, 5, 5), "權", "s", 0.0), e(date(2024, 6, 5), "息", None, None)]
    ev = [{"i": 3, "d": "2026-01-05", "t": "權", "p": 105.0, "r": 100.0, "k": "s"}]
    got = f(off, first, ev)
    if [(x["d"], x["t"], x["k"]) for x in got] != [("2024-05-05", "權", "c"), ("2025-08-21", "權", "s"), ("2026-01-05", "權", "s")] or got[-1] != {**ev[0], "sd": None} or "sd" in ev[0] or [x["sd"] for x in got] != [0.0, None, None] or f([], first, ev) != [{**ev[0], "sd": None}]:
        return False
    cum, bal = _mk({(2025, 2): (5.99, 1, 1, 20), (2025, 3): (7.81 * 1.05, 1.05, 1.05, 22)})
    new, adj = export.eps_rebase(cum, bal, got)
    return adj == [[202503, 1.05]] and export.eps_rebase(cum, bal, ev)[1] == [] and round(float(export.fin_single(new, 2025, 3)[4]), 2) == 2.11


def check_rights(f=None):
    """第 263 輪 R1377：「權息」附近的現金增資不換算（官方有每千股配股數的照算）；下一季才換股數的留給下一季。R1378：剛好 10%（1.0997 倍）換算。"""
    f = f or export.eps_rebase
    ev = lambda m, sd=None: [{"d": "2024-10-22", "t": "權息", "p": 100 * m, "r": 100.0, "k": "s", "sd": sd}]   # noqa: E731
    cash = lambda sd: f(*_mk({(2024, 2): (5, 1, 1, 20), (2024, 3): (7.5, 1.04, 1.06, 25.3)}), ev(1.063, sd))[1]   # noqa: E731
    late = _mk({(2024, 2): (5, 1, 1, 20), (2024, 3): (7.5, 1.07, 1, 22.5), (2024, 4): (10, 1.4, 1.27, 25)})
    full = _mk({(2023, 2): (5, 1, 1, 20), (2023, 3): (7.5, 1.051, 1.05, 24.4)})     # 第 265 輪 R1380（碩天）：權益也多，但加權股數一次就到季底股數 → 配股
    return (f(*full, [{**ev(1.06)[0], "d": "2023-08-16"}])[1] == [[202303, 1.05]] and cash(None) == [] and cash(40.0) == [[202403, 1.04]] and f(*late, ev(1.274))[1] == [[202404, 1.27]]
            and f(*_mk({(2025, 2): (5, 1, 1, 20), (2025, 3): (7.5, 1.0999, 1.0997, 22.5)}), [])[1] == [[202503, 1.1]])


def check_wire():
    return "eps_old(events.get(code, []), d_[0], ev))" in EXP


def _mutate(name, a, b):
    import re
    src = re.search(rf"^def {name}\(.*?(?=^(?:def|# ───) ?)", EXP, re.M | re.S).group(0)
    assert src.count(a) == 1, a
    ns = dict(vars(export))
    exec(src.replace(a, b), ns)
    if name == "eps_jump":
        exec(re.search(r"^def eps_rebase\(.*?(?=^# ───)", EXP, re.M | re.S).group(0), ns)
        return ns["eps_rebase"]
    return ns[name]


def test_all():
    for f in (check_cash, check_old, check_rights, check_wire):
        assert f(), f.__name__
    assert not check_cash(_mutate("eps_jump", "return m > 1 and n is not None", "return 0 and n is not None"))
    assert not check_cash(_mutate("eps_jump", " - n) > EPS_CASH", ") > EPS_CASH"))
    for a, b in (('not e.get("sd") and sh(a)', "sh(a)"), ('not e.get("sd") and sh(a)', "0 and sh(a)"), (" and abs(r - sh(b) / sh(a)) > 0.1 * (r - 1) + er", ""), (" or sh(b) and 2 * (r - 1) < sh(c)", " or 0 and 2 * (r - 1) < sh(c)"),
                 (" or x == a and 1 + EPS_ADJ_MIN <= m <= top)", ")"), ("0.095 if", "0.1 if")):
        assert not check_rights(_mutate("eps_jump", a, b)), a
    assert not check_old(_mutate("eps_old", 'e["d"] < first and ', ""))
    assert not check_old(_mutate("eps_old", '"c" if e["t"] == "權" and e["a"][2] == 0 else e["k"]', 'e["k"]'))
    assert not check_old(_mutate("eps_old", ' and e["t"] in ("權", "權息")', ' and e["t"] != "息"'))


if __name__ == "__main__":
    test_all()
    print("test_iter262 OK")
