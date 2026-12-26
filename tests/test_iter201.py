"""第 201 輪測試：K 線圖上直向滑動、ETF 分割後的融資借券 5 日增減、圖標題的說明。
用法：python3 tests/test_iter201.py"""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _node  # noqa: E402

from twstock import export as X  # noqa: E402

APP, STK = ((ROOT / f"site/{n}.js").read_text(encoding="utf-8") for n in ("app", "stock"))
D = [date(2026, 3, 2) + timedelta(i) for i in range(8)]


def _etf(split=True):
    """8 天；第 6 天（索引 5）1 股變 5 股：收盤 100 → 20，融資 100 張 → 官方前日 500、餘額 510；借券 10 張 → 50 → 60 張。"""
    k = 5 if split else 1
    rows = [(d, *[100 / (k if i >= 5 else 1)] * 4, 1e6, 0) for i, d in enumerate(D)]
    m = {d: ((500, 510) if i == 5 else (510, 510) if i > 5 else (100, 100)) for i, d in enumerate(D)} if split else {d: (100, 100) for d in D}
    mr = {d: (a, b, 9999, 0, 0, None) for d, (a, b) in m.items()}
    sr = {d: ((50000, 60000) if split and i == 5 else (60000, 60000) if split and i > 5 else (10000, 10000)) + (0, None) for i, d in enumerate(D)}
    return X.etf_export("0099", "x", "TWSE", rows, mr, sr, D[-1], D[-6], D[-1], D[-6])


def check_m5():
    e, n = _etf(), _etf(False)
    return (e["gx"] == [str(D[5])] and e["margin"]["m5"] == 510 - 100 * 5 and e["sbl"]["l5"] == 60 - 10 * 5 and "k" not in e["mg"]
            and e["mg"]["mb"][:6] == [100] * 5 + [510] and n["margin"]["m5"] == 0 and n["sbl"]["l5"] == 0 and "gx" not in n)


def check_scroll(app=APP, stk=STK):
    t = "autoSize: true, handleScroll: { vertTouchDrag: false },"
    return app.count(t) == 1 and stk.count(t) == 1 and t in app.split("futChart = LC.createChart", 1)[1][:200] and t in stk.split("const mk = (id, timeVisible", 1)[1][:200]


def check_note(stk=STK):
    l = re.search(r"  (const gn = E \? .+)\n", stk)[1]
    o = _node("const last = 2, md0 = (i, j) => raw[j].d; let raw;\nconst f = (E, r) => { raw = r; %s return gn; };\nconst A = [{ d: '12/05' }, { d: '12/08', gn: '分割' }, { d: '12/09' }];\nconsole.log(JSON.stringify([f(1, A), f(0, A), f(1, A.slice(1)), f(1, [A[0], A[2]])]));" % l)
    return (o is None or o == ["；12/08 推測分割，之前的張數沒有換算，前後不能直接比", "", "", ""]) and all(stk.count(s) == 1 for s in ('`<span>融資餘額（張${GK}<span id="cmG"></span>）</span>`', '`<span>借券賣出餘額（張${GK}<span id="clG"></span>）</span>`', "['#cmG', '#clG'].forEach("))


def test_all():
    for f in (check_m5, check_scroll, check_note):
        assert f(), f.__name__


def test_contrast():
    old = X.margin_conv
    try:
        X.margin_conv = lambda *a: []
        assert not check_m5(), "沒換算"
    finally:
        X.margin_conv = old
    assert not check_note(STK.replace("raw.slice(1).filter(r => r.gn)", "raw.filter(r => r.gn)")), "第一天就是分割日不用寫"
    assert not check_scroll(APP, STK.replace("vertTouchDrag", "horzTouchDrag")), "擋錯方向"


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
