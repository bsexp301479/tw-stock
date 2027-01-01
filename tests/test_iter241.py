"""第 241 輪測試：QA241-1～5（R1315～R1318）。列數不足見 test_iter238，負營收見 test_iter240。執行：python3 tests/test_iter241.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter239 as T239  # noqa: E402
from twstock import health as H  # noqa: E402

APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")


def check_gap_text():
    i = APP.index("FC.gap.some(d => d > O.prev)")
    js = "const f = (FC, O) => " + APP[i:APP.index("}", i)] + ";\nconsole.log(JSON.stringify([f({ gap: ['2026-12-30'] }, { prev: '2026-12-29' }), f({ gap: ['2026-12-30'] }, { prev: '2026-12-31' })]));"
    o = T28._node(js)
    return o is None or o == ["1 日、5 日", "5 日"]


def check_late():
    a, b = T239.line("futures", H.ABNORMAL), T239.line("futures", H.ABNORMAL, late=True)
    return "中午前" in a and "這天的期貨多半已補不回來" in b and "中午前" not in b


def check_closure():
    src = (ROOT / "twstock" / "collectors" / "catchup.py").read_text(encoding="utf-8")
    i = src.index("traded = any(after[k]")
    ls = src[i:].split("\n")
    from twstock.collectors.catchup import Row
    f = lambda after: eval(ls[0].split("= ", 1)[1], {"after": after, "d": 1, "Row": Row})
    empty = {k: {} for k in ("insti.TWSE", "insti.TPEx", "margin.TWSE", "margin.TPEx", "futures_oi", "index.TPEX")}
    return ls[1].strip().startswith("if not traded and is_adhoc_closure(") and f(empty) is False and f({**empty, "margin.TPEx": {1: Row(5)}}) is True


def test_all():
    for f in (check_gap_text, check_late, check_closure):
        assert f(), f.__name__


if __name__ == "__main__":
    test_all()
    print("OK")
