"""第 229 輪測試：比較頁重畫後說明仍在（R1271）、搜尋同名族群排最前（R1272）。執行：python3 tests/test_iter229.py"""
from pathlib import Path

import test_iter104 as T

ROOT = Path(__file__).resolve().parent.parent
APP, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "compare.js"))


def check_first(app=APP):
    o = T._run(app, "for (let i = 0; i < 14; i++) App.latest.stocks[String(4000 + i)] = { n: '半導體' + i, i: '', c: 1, p: 0, tv: 9 }; return [s('半導體'), s('半導')];")
    return o is None or o != "ERR" and o[0].index("#/bubble") < o[0].index("#/stock/") and o[1].index("#/stock/") < o[1].index("#/bubble") and len(T.codes(o[0])) == 12 or o


def check_msg(cmp=CMP):
    """說明由第一次畫的帶給重畫，用一次就清掉；要在第一次使用 msg 之前。"""
    a, b = "if (App.cmpMsg) { msg = App.cmpMsg; App.cmpMsg = null; }", "() => { App.cmpMsg = msg; redrawKeepScroll(); }"
    return cmp.count(a) == cmp.count(b) == 1 and cmp.index("let { list, k, msg }") < cmp.index(a) < cmp.index("new Set(msg)]") < cmp.index(b)


def test_all():
    assert check_first() is True, check_first()
    assert check_msg()
    a = "&& nm(h[1]) === q); if (G.length)"
    assert APP.count(a) == 1 and (T._run(APP, "return 1;") is None or check_first(APP.replace(a, "&& nm(h[1]) === q); if (false)")) is not True)


if __name__ == "__main__":
    test_all()
    print("OK")
