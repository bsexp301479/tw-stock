"""第 224 輪測試：比較頁同時下載（R1254）、選股檔數記住沒變的（R1255）。不連網、不連資料庫。
執行：python3 tests/test_iter224.py"""
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
APP, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "compare.js"))


def check_cnt(app=APP):
    """門檻、排除股本變動有變就重算；沒變時不再呼叫條件函式；資料換一份就全部重算。"""
    a = app.index("    const cnt = c => {"); fn = app[a:app.index("\n    };", a) + 7]
    o = T._node("""let st = {}, X = [{ v: 1 }, { v: 5, cap: 1 }, { v: 9 }], calls = 0;
const A = { id: 'a', g: '基本面', def: 5, f: (x, v, s) => { calls++; return x.v >= v && (!s.xc || x.cap !== 1); } }, B = { id: 'b', g: '排除', def: true, f: x => { calls++; return x.v > 1; } };
""" + fn + """
const r = [], t = () => { const c0 = calls; r.push([cnt(A), cnt(B), calls - c0]); };
t(); t(); st.a = 9; t(); st.xc = true; t(); delete st.a; t(); delete st.xc; t(); X = X.slice(1); t(); console.log(JSON.stringify(r));""")
    return o is None or o == [[2, 1, 6], [2, 1, 0], [1, 1, 3], [1, 1, 6], [1, 1, 3], [2, 1, 0], [2, 0, 4]] or o


def test_cnt():
    assert check_cnt() is True, check_cnt()
    for a, b in (("=${!!st.xc}`", "`"), ("${c.id}=${v}=", "${c.id}=")):
        assert APP.count(a) == 1, a
        assert T._node("console.log(1)") is None or check_cnt(APP.replace(a, b)) is not True, a


def test_compare():
    i, j = CMP.index("list.forEach(c => loadStock(c,"), CMP.index("await getJSON('data/ix.json')")
    assert i < j and "if (!App.cmpIxr && !(Date.now() - App.ixrBad < 60000)) getJSON('data/ixr.json').then(" in CMP[i:j]
    assert "window.libGo?.('libLC')" in CMP and "function libGo(id) {" in APP


if __name__ == "__main__":
    test_cnt()
    test_compare()
    print("OK")
