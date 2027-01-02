"""第 309 輪測試：網頁翻譯後按鈕仍有反應、高對比模式、證交稅期限用台灣日期。不連網、不連資料庫。執行：python3 tests/test_iter309.py"""
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP, STK, TOOLS, CSS = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js", "tools.js", "app.css"))


def test_closest():
    """翻譯會把按鈕的字包進 <font>，點到的是 font，要往上找按鈕。"""
    assert APP.count("if (e.target.closest('[data-ok]') && ") == 2 and "e.target.matches('[data-ok]')" not in APP
    assert "const d = e.target.closest('button')?.dataset.go" in STK and "jh[e.target.closest('button')?.dataset.i]" in STK
    assert "e.target.dataset.go" not in STK and "e.target.dataset.i]" not in STK
    assert "t?.id === 'tlAcS'" in TOOLS and "t?.id === 'tlAll'" in TOOLS and not re.search(r"e\.target\.id === 'tl", TOOLS)


def test_today():
    """三個時區在同一瞬間都是台灣日期。"""
    if not shutil.which("node"):
        return
    f = re.search(r"const tlToday = \(\) => (.*?);   //", TOOLS).group(1)
    for t, want in (("2027-12-31T23:30:00+08:00", "2027-12-31"), ("2028-01-01T07:30:00+08:00", "2028-01-01")):
        for z in ("Asia/Taipei", "America/Los_Angeles", "Asia/Tokyo"):
            o = subprocess.run(["node", "-e", f"console.log({f.replace('new Date()', f'new Date(`{t}`)')})"], capture_output=True, text=True, check=True, env={**os.environ, "TZ": z}).stdout.strip()
            assert o == want, (t, z, o)


def test_forced_colors():
    b = CSS[CSS.index("@media (forced-colors:active){"):]
    b = b[:b.index("\n}")]
    assert all(x in b for x in (".tabs a.on,.seg button.on,.chip.on{", ".bottom a.on{outline:", ".qlist a.on{outline:", ".cmp-dot,.lg i,.dot,.fc-bar,.bar-track,.fb-a i{forced-color-adjust:none}"))


if __name__ == "__main__":
    for f in (test_closest, test_today, test_forced_colors):
        f()
    print("test_iter309 OK")
