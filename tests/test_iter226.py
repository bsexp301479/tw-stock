"""第 226 輪測試：分頁列的「›」換檔停在同一張卡（R1260）、復原固定在畫面上（R1259）、單位數說明維持展開（R1261）。EPS 換算（R1258）在 test_iter83。
執行：python3 tests/test_iter226.py"""
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
APP, STK, CSS = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js", "app.css"))


def check_jump(app=APP):
    """同名的卡片停在分頁列下方 8px；河流圖不分本益比、淨值比；沒有同名的停在頁首下方；沒按「›」不捲。"""
    i = app.index("  const wc = App.wCard;"); body = app[i:app.index("\n  }\n", i) + 4]
    key = next(x for x in app.splitlines() if x.startswith("const cardKey = "))
    o = T._node(key + """
const H = (t, y, id = '') => ({ id, textContent: t, closest: () => ({ getBoundingClientRect: () => ({ top: y }) }) }), L = [H('信用交易', 900), H('淨值比河流圖', 500, 'bandT')];
const document = { querySelectorAll: () => L }, window = { scrollY: 100, scrollTo: (x, y) => { got = y; } }, $ = s => s === '#view .pt-stick' ? { offsetHeight: 40, style: {}, getBoundingClientRect() { return { top: this.style.position === 'static' ? 200 : 56 }; } } : { offsetHeight: 56 }, arg = '2317';
let got; const App = {}, f = (c, n = '2317') => { got = null; App.wCard = c && [c, n];
""" + body + """
return [got, App.wKeep && App.wKeep[0], App.wCard]; };
console.log(JSON.stringify([f('信用交易'), f('河流圖'), f('季報'), f(undefined), f('信用交易', '2330')]));""")
    return o is None or o == [[896, '信用交易', None], [496, '河流圖', None], [244, '季報', None], [None, None, None], [None, None, None]] or o


def test_all():
    assert check_jump() is True, check_jump()
    for a, b in (("cardKey(h) === wc[0]", "h.textContent === wc[0]"), ("wc[1] === arg && ", ""), ("pt.style.position = 'static'; ", "")):
        assert APP.count(a) == 1, a
        assert T._node("console.log(1)") is None or check_jump(APP.replace(a, b)) is not True, a
    assert APP.index("window.scrollTo(0, k && scrollAt[k] || 0);") < APP.index("  const wc = App.wCard;") and "if (wl[wi + 1] && wi > -1) {" in STK and "App.wCard = [K && Math.abs(window.scrollY - K[1]) < 2 ? K[0] : h ? cardKey(h) : '-', c]; App.wStep = 1;" in STK
    assert "<div class=\"flow-note${App.watchEdit ? ' w-undo' : ''}\">已從自選移除" in APP and ".flow-note.w-undo{position:sticky;top:var(--top-h,56px)" in CSS
    assert "${App.unOpen ? ' open' : ''} ontoggle=\"App.unOpen = this.open\"><summary>各檔單位數 1 日" in APP


if __name__ == "__main__":
    test_all()
    print("OK")
