"""第 291 輪測試：程式檔沒下載到時 yearNames 不出錯、連結尾端的標點、讀完前先打的搜尋字。不連網、不連資料庫。執行：python3 tests/test_iter291.py"""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter56 as T56  # noqa: E402

APP = (ROOT / "site/app.js").read_text(encoding="utf-8")
_grab = T56._grab


def node(js):
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout else "ERR"


def check_year(app=APP):
    """R1434：兩個檔都沒載到，跨年時也不出錯，ETF 的名稱照改。"""
    return node("const App = { now: () => new Date('2027-01-04T10:00:00+08:00') }, window = {};\n" + "\n".join(_grab(app, n) for n in ("twParts", "ETF_SORT", "EPF_COLS", "yearNames"))
                + "\nyearNames('2026-12-31'); console.log(JSON.stringify(EPF_COLS[2][2]));") == "2026 年"


URLS = {"#/stock/2330/chip。": "#/stock/2330/chip", "#/compare/2330,2317/y，": "#/compare/2330,2317/y", "#/watch?add=2330,2317」。": "#/watch?add=2330,2317", "#/today/fut,": "#/today/fut",
        "#/rank/screen?xd=1&pe=15" + quote("。"): "#/rank/screen?xd=1&pe=15", "#/watch" + quote("，"): "#/watch", "#/watch" + quote("』"): "#/watch", "#/watch" + quote("！？"): "#/watch", "#/rank/f+": "#/rank/f+", "": "",
        "#/bubble/concept/金融提款機(ATM)": "#/bubble/concept/金融提款機(ATM)", "#/bubble/industry/" + quote("半導體"): "#/bubble/industry/" + quote("半導體"), "#/rank/screen?tv=0.5&o=tv": "#/rank/screen?tv=0.5&o=tv"}


def check_url(app=APP):
    """R1435：只去掉最後的標點，中間的逗號、小數點、右括號、中文名稱都不動。"""
    f = _grab(app, "route")
    i = f.index("  const hx = ")
    return node("const out = []; for (const h of " + json.dumps(list(URLS), ensure_ascii=False) + ") { const location = { hash: h }, history = { replaceState(a, b, u) { location.hash = u; } };\n"
                + f[i:f.index("\n  const share = ", i)] + "\nout.push(location.hash); } console.log(JSON.stringify(out));") == list(URLS.values())


def check_names(app=APP):
    """真實資料的族群與子類別名稱，編碼前後都不會被去掉字。"""
    p = ROOT / "site/data/latest.json"
    if not p.exists():
        return True
    names = {g["name"] for gs in json.loads(p.read_text(encoding="utf-8"))["groups"].values() for g in gs}
    us = [f"#/bubble/x/{f(n)}" for n in sorted(names) for f in (str, quote)]
    f = _grab(app, "route")
    i = f.index("  const hx = ")
    return node("const r = " + json.dumps(us, ensure_ascii=False) + ".filter(h => { const location = { hash: h }, history = { replaceState(a, b, u) { location.hash = u; } };\n"
                + f[i:f.index("\n  const share = ", i)] + "\nreturn location.hash !== h; }); console.log(JSON.stringify(r));") == []


def check_typed(app=APP):
    f = _grab(app, "init")
    return f.index("App.latest") < f.index("if ($('#q').value) $('#q').dispatchEvent(new Event('input'));")


if __name__ == "__main__":
    if shutil.which("node"):
        assert check_year() and check_url() and check_names()
        assert not check_year(APP.replace("if (window.renderStock) PF_NAME.y", "PF_NAME.y")) and not check_url(APP.replace("；：！？」』,.;]", "；：！？」』,.;)]"))
    assert check_typed()
    print("test_iter291 OK")
