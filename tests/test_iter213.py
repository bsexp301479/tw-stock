"""第 213 輪測試：三大法人說明分清官方與估算（R1232）、橫放時的瀏海安全區（R1233）、觸控的選股條件列高（R1234）。不連網、不連資料庫。
執行：python3 tests/test_iter213.py"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELP, CSS, HTML = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/help.js", "site/app.css", "site/index.html"))


def check_help(h=HELP):
    t = re.search(r"\['inst', '三大法人買賣超', '(.*?)'", h)[1]
    return "今日頁「三大法人」卡是官方金額，含 ETF" in t and "是估算，不含 ETF" in t and "加總會和官方不同" in t


def check_safe(css=CSS, html=HTML):
    """viewport-fit=cover 時四個區塊左右都要留安全區，最少 16px；規則在 .foot 自己的內距之後才會生效。"""
    i = css.find("@media (orientation:landscape){.top,.datebar,.wrap,.foot{")
    r = css[i:css.find("}}", i)]
    return ("viewport-fit=cover" in html and i > css.index(".foot{color") and i > css.index(".fresh{margin")
            and all(f"padding-{d}:max(16px,env(safe-area-inset-{d}))" in r and f"margin-{d}:max(16px,env(safe-area-inset-{d})," in r for d in ("left", "right")))


def check_row(css=CSS):
    return "@media (pointer:coarse){.scr-c{min-height:28px}}" in css and css.count(".scr-c[hidden]") == 1


def test_all():
    for f in (check_help, check_safe, check_row):
        assert f(), f.__name__


def test_contrast():
    for f, s, a, b in ((check_help, HELP, "是官方金額，含 ETF", "是估算"), (check_safe, CSS, "padding-left:max(16px,env(safe-area-inset-left))", "padding-left:16px"),
                       (check_row, CSS, ".scr-c{min-height:28px}", ".scr-c{min-height:20px}")):
        assert s.count(a) == 1, a
        assert not f(s.replace(a, b)), a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
