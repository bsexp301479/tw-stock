"""第 227、228 輪測試：族群資金的主要公司（R1262）、資料日合併（R1266）、月營收先列 6 個月（R1267）、異常提示合併（R1270）。
搜尋說法在 test_iter204、河流圖在 test_iter88、當沖在 test_iter55、188。執行：python3 tests/test_iter228.py"""
import json
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
APP, STK = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js"))


def check_main(app=APP):
    o = T._node("const esc = s => s, yi = v => String(v), App = { latest: { stocks: { A: { n: '甲', n5: 110 }, B: { n: '乙', n5: -4 }, C: { n: '丙', n5: -30 }, D: { n: '丁', n5: 9 }, E: { n: '戊' } } } };\n" + T._grab(app, "gMain") + """
const t = (net_5d, ...codes) => gMain({ net_5d, codes }).replace(/<[^>]*>/g, '');
console.log(JSON.stringify([t(106, 'A', 'B', 'E'), t(-21, 'C', 'D'), t(200, 'A', 'D'), t(110, 'A'), t(0.9, 'B', 'D'), gMain({ key: 'x' }), t(110, 'A', '沒有行情')]));""")
    return o is None or o == ["　其中甲 110、其餘 -4", "　其中丙 -30、其餘 9", "", "", "", "", ""] or o


def check_dates(app=APP):
    o = T._node(T._grab(app, "md") + "\n" + T._grab(app, "scrDates") + """
const D = '2026-12-31', E = '2026-12-30', S = { d: D, fd: D, md: { TWSE: D, TPEx: D }, fhd: { TWSE: D, TPEx: D }, shd: D }, L = { mn: { d: D } }, lag = [['借券', [['TWSE', D], ['TPEx', D]]], ['當沖', []]];
console.log(JSON.stringify([scrDates(S, L, lag), scrDates({ ...S, md: { TWSE: D, TPEx: E }, shd: '2026-12-25' }, { mn: { d: E } }, [['借券', [['TWSE', E], ['TPEx', E]]]]), scrDates({ d: D, fd: E, md: { TWSE: E } }, {}, []), scrDates({ ...S, fhd: { TPEx: D } }, L, [['借券', [['TWSE', D]]]])]));""")
    return o is None or o == ["各項資料都到 12/31", "行情等 3 項 12/31｜借券 12/30｜融資融券 上市 12/31、上櫃 12/30｜股權分散 12/25｜重大訊息 發言日到 12/30", "行情 12/31｜法人 12/30｜融資融券 上市 12/30、上櫃 --", "行情等 5 項 12/31｜借券 上市 12/31、上櫃 --｜外資持股 上市 --、上櫃 12/31"] or o


def check_bad(app=APP):
    i = app.index("  const stop = s =>"); line = app[i:app.index("\n", i)]
    o = T._node("const f = bad => { " + line.split(";   //")[0] + "; return same.join('、'); };\nconsole.log(JSON.stringify([f(['台指期停在 12/29', '期貨法人停在 12/29']), f(['甲停在 12/29', '乙停在 12/28', '丙筆數 5']), f(['甲停在 12/29', '乙停在 12/29', '丙停在 12/28', '丁停在 12/28'])]));")
    return o is None or o == ["台指期、期貨法人停在 12/29", "甲停在 12/29、乙停在 12/28、丙筆數 5", "甲、乙停在 12/29、丙停在 12/28"] or o


def test_all():
    for f in (check_main, check_dates, check_bad):
        assert f() is True, (f.__name__, f())
    for f, a, b in ((check_main, "Math.abs(t) * 0.8", "Math.abs(t) * 0.5"), (check_main, "C.length < 2", "C.length < 0"), (check_dates, "return n < 3 ?", "return n < 9 ?"), (check_bad, "stop(s) === stop(a[i + 1])", "stop(a[i + 1])")):
        assert APP.count(a) == 1, a
        assert T._node("console.log(1)") is None or f(APP.replace(a, b)) is not True, a
    assert "i > 5 ? ' class=\"rv-x\" hidden' : ''" in STK and 'id="revMore"' in STK and "前 20 日平均的 <b>${fmt(L.breadth[m].vr, 2)} 倍</b>" in APP and "['量能'" not in APP


if __name__ == "__main__":
    test_all()
    print("OK")
