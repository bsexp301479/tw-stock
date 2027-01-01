"""第 223 輪測試：長段說明收進「說明」，外面留短句（R1251～R1253）。不連網、不連資料庫。
執行：python3 tests/test_iter223.py"""
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
APP, STK, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js", "compare.js"))


def test_stock():
    assert "${noteHTML(dtS, '當沖比率 = " in STK and "${noteHTML(shS, SH_NOTE[E ? 1 : 0])}" in STK
    ln = next(x for x in STK.splitlines() if x.startswith("  const dtS = "))
    o = T._node("const f = E => { " + ln + " return [dtS, shS]; }; console.log(JSON.stringify([f(0), f(1)]));")
    assert o is None or (o[0][1].startswith("大戶包含外資") and o[1][1].startswith("大額持有人包含法人") and all("不代表之後的走勢" in x for r in o for x in r))


def test_compare():
    """基本資料的短句：有「位置」、沒有「位置」、只有 ETF；季線圖缺線的原因留在外面。"""
    ln = "\n".join(x for x in CMP.splitlines() if x.startswith(("  const ns = ", "  const E = S.map")))
    o = T._node("const L = { stocks: { A: 1, B: 1 } }, R = { e: { sz: 5 }, z: { sz: 5, szd: 'd' }, k: {} }; const f = (...S) => { const st = S.filter(s => L.stocks[s.c]); " + ln + " return ns; }, a = { c: 'A', x: { val: 1 } }, b = { c: 'B', x: {} }, [e, z, k] = ['e', 'z', 'k'].map(c => ({ c, x: {} }));\n"
                "console.log(JSON.stringify([f(a, b), f(b), f(e, z), f(z), f(k), f(a, e), f(b, z)]));")
    P, M, G = "「位置」只和這檔自己比；獲利大增時本益比的位置也會偏低", "市值 = 收盤 × 目前發行股數", "標「估計」的規模不是投信公布的淨資產"
    assert o is None or o == [P, M, G, "規模是投信公布的淨資產", "「--」= 外幣計價或還沒有集保資料，不估計規模", P + "；" + G, M], o
    assert "${noteHTML(BI.ns, BI.note)}" in CMP and "${noteHTML(dtS, `期間 ${DD_[0]}" in CMP and "基本面分頁。')}${fq.length" in CMP


def test_hl():
    assert "${noteHTML(hlS, `列出最近 5 個交易日" in APP and "檔。只描述發生了什麼，不代表之後的走勢。`)}</div></section>`;" in APP


if __name__ == "__main__":
    test_stock()
    test_compare()
    test_hl()
    print("OK")
