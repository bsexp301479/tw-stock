"""第 234 輪測試：假日公告的分段（R1291）、選股到比較（R1293）、族群到選股的排序（R1294）。期貨日期在 test_iter232。
執行：python3 tests/test_iter234.py"""
import json
import re
from pathlib import Path

import test_iter28 as T28

APP = (Path(__file__).resolve().parent.parent / "site" / "app.js").read_text(encoding="utf-8")


def check_mn(app=APP):
    f = re.search(r"mnD = (x => .*?), evM = ", app)[1]
    o = T28._node("const App = { latest: { mn: { d: '2026-12-31' } } }, evNew = s => !!s.ntc, f = " + f + """;
console.log(JSON.stringify([{ mnr: ['2026-12-31', 1] }, { mnr: ['2027-01-02', 1] }, { mnr: ['2026-12-30', 1] }, { ntc: 1, mnr: ['2027-01-02', 1] }, {}].map(s => f(['1', s]))));""")
    return o is None or o == [True, True, False, False, False]


def check_sort(app=APP):
    t = re.search(r"g\.name\)\)\}(&o=.*?)\" style", app)[1]
    o = T28._node("const r = App => `" + t + "`; console.log(JSON.stringify([r({}), r({ gCols: 'chip' }), r({ gCols: 'chip', gSort: ['n20', -1] }), r({ gCols: 'fund', gSort: ['pe', 1] }), r({ gCols: null, gSort: ['n20', -1] })]));")
    return o is None or o == ["&o=n5", "&o=tv", "&o=n20&od=d", "&o=pe&od=a", "&o=n5"]


def test_all():
    assert check_mn() and check_sort()
    assert T28._node("console.log(1)") is None or not check_mn(APP.replace("x[1].mnr[0] >= App", "x[1].mnr[0] === App"))
    assert "evM.some(([, s]) => s.mnr[0] > App.latest.mn.d) ? '起' : ''}有重大訊息" in APP
    assert "${list.length > 1 ? `<a class=\"chip\" href=\"#/compare/${list.slice(0, 4).map(x => x.code).join(',')}\">比較${list.length > 4 ? '前 4 檔' : ''} →</a>` : ''}" in APP


if __name__ == "__main__":
    test_all()
    print("OK")
