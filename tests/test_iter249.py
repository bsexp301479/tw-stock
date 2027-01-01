"""第 249 輪測試：股權分散的 1 週、4 週照週次找（2027 年農曆年那週只有 02/01 交易）。不連網、不連資料庫。執行：python3 tests/test_iter249.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export as X  # noqa: E402

STK = (ROOT / "site" / "stock.js").read_text(encoding="utf-8")
D = ["2026-12-31", "2027-01-08", "2027-01-15", "2027-01-22", "2027-01-29", "2027-02-01", "2027-02-12", "2027-02-19", "2027-02-26", "2027-03-05"]   # 02/05 那週只有 02/01


def check_py():
    """每一週都找得到 1 週、4 週前的那一週；庫存合計逐週加倍，所以找到哪一週看得出來。"""
    tot = {d: 2 ** i for i, d in enumerate(D)}
    for i in range(4, len(D)):
        if X.week4({"A": {"d": D}}, D[i]) != D[i - 4]:
            return "week4", D[i], X.week4({"A": {"d": D}}, D[i])
        if X.share_skip({"d": D[:i + 1]}, tot) != {"1": 100.0, "4": 1500.0}:
            return "share_skip", D[i], X.share_skip({"d": D[:i + 1]}, tot)
    return X.week4({"A": {"d": [x for x in D if x != "2027-02-01"]}}, "2027-03-05") is None


def check_js(stk=STK):
    """和匯出同一個規則：每週 +1 點 → 1週 +1、4週 +4；缺 02/01 那週 → 該比它的寫 --。"""
    o = _node("const fmt = v => String(v), sgn = v => (v > 0 ? '+' : '') + v;\n" + _grab(stk, "shCards") + """
const f = d => { const z = d.map((_, i) => i); return shCards({ d, n: z, b: z, k: z, r: z, bn: z, z }, false)[1][3].match(/[14]週 [^<]+/g).join(); }, D = """ + json.dumps(D) + """;
console.log(JSON.stringify([...[4, 5, 6, 7, 8, 9].map(i => f(D.slice(0, i + 1))), f(D.slice(0, 7).filter(x => x !== '2027-02-01'))]));""")
    return o is None or o == ["1週 +1,4週 +4"] * 6 + ["1週 --,4週 +3"] or o


def test_all():
    assert check_py() is True, check_py()
    assert check_js() is True, check_js()
    app = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
    assert "if (e.persisted && scrollKey) window.scrollTo(0, scrollAt[scrollKey] || 0);" in app and "try { history.replaceState(null, '', '#/rank/screen?' + scrQuery(st)); } catch (e) { }" in app   # 第 250 輪 QA250-1、2（在 WebKit 實際操作過）


if __name__ == "__main__":
    test_all()
    print("OK")
