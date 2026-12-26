"""第 202 輪測試：觸控裝置的輸入框字級、程式檔沒載到的說明、選股與名詞說明。
用法：python3 tests/test_iter202.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, HLP, CSS, HTML = ((ROOT / f"site/{n}").read_text(encoding="utf-8") for n in ("app.js", "help.js", "app.css", "index.html"))


def check_css(css=CSS):
    m = re.search(r"@media \(pointer:coarse\)\{([^{]+)\{font-size:16px\}", css)
    after = lambda s: css.index(s) < m.start()  # noqa: E731 同樣的權重，後面的才有效
    return bool(m) and set(m[1].split(",")) == {".search input", "#mnQ", "#etfQ", "#cmpQ", ".scr-f input", ".scr-c input[type=number]"} and after(".search input{") and after(".scr-c input[type=number]{")


def check_fail(app=APP):
    o = _node(_grab(app, "esc") + "\nconst staleHTML = () => '更新', App = {}, all = { renderStock: 1, renderTools: 1, renderHelp: 1, renderCompare: 1 }; let window = {};\n" + _grab(app, "failHTML") + """
const f = e => failHTML(e).replace(/<[^>]+>/g, '|');
const r = [f(Error('dfmt is not defined'))]; window = { ...all, renderTools: 0 }; r.push(f(Error('tlNewDay is not defined'))); App.typed = true; r.push(f(Error('x')), failHTML(Error('x')).includes('data-reload'));
window = all; r.push(f(Error('x')), f({ net: 1 }), f({ stale: 1 })); console.log(JSON.stringify(r));""")
    m = "|網頁程式沒有載完，請檢查網路　|重新整理||"
    return o is None or o == [m, m, "|網頁程式沒有載完，請檢查網路；重新整理會清掉還沒存的輸入　|重新整理||", True, "|載入失敗：x　|重新載入||", "|連線失敗，請檢查網路　|重新載入||", "更新"]


def check_boot(html=HTML):
    """app.js 沒載到：排在 app.js 之前的監聽器寫出說明；其他檔案或圖片的錯誤不動畫面。"""
    s = re.search(r"<script>(addEventListener\('error'.+?)</script>\n<script src=\"app\.js", html)
    o = s and _node("let h; const v = { innerHTML: '載入中' }, document = { getElementById: () => v }, addEventListener = (t, f, c) => { h = [t, f, c]; };\n" + s[1] + """
const go = (tagName, src) => { v.innerHTML = '載入中'; h[1]({ target: { tagName, src } }); return v.innerHTML.replace(/<[^>]+>/g, '|'); };
console.log(JSON.stringify([h[0], h[2], go('SCRIPT', 'http://x/app.js?v=1'), go('SCRIPT', 'http://x/stock.js?v=1'), go('IMG', 'http://x/app.js'), go(undefined, undefined),
  (h[1]({ target: {}, message: 'Uncaught SyntaxError: x', filename: 'http://x/app.js?v=1' }), v.innerHTML.length > 50), (v.innerHTML = '', h[1]({ target: {}, message: 'Uncaught TypeError: x', filename: 'http://x/app.js?v=1' }), v.innerHTML)]));""")
    return bool(s) and (o is None or o == ["error", True, "|網頁程式沒有載完，請檢查網路　|重新整理||", "載入中", "載入中", "載入中", True, ""])


def check_text(app=APP, hlp=HLP):
    return ("90 天內因除權、減資等使參考價變動 10% 以上的，官方值可能尚未調整，預設排除。殖利率改看近一年。" in app and "殖利率另外排除近一年有過的" not in app
            and "報酬率比較頁跟所選期間切換，個股頁「近期表現」下方一律看 52 週；" in hlp)


def test_all():
    for f in (check_css, check_fail, check_boot, check_text):
        assert f(), f.__name__


def test_contrast():
    for name, f, s, a, b in [("少了搜尋框", check_css, CSS, "{.search input,#mnQ", "{#mnQ"), ("沒判斷程式檔", check_fail, APP, ".some(k => !window[k])", ".every(k => !window[k])"),
                             ("只能重畫", check_fail, APP, "data-reload>重新整理</button></div>` : `<div", "data-retry>重新整理</button></div>` : `<div"), ("哪個檔都算", check_boot, HTML, "/\\/app\\.js/.test(", "/\\.js/.test(")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert not f(s.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
