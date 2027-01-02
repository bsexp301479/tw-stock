"""第 292 輪測試：表格右緣淡出適用所有寬度、排序中的欄名寫方向、類股走勢沒載完的說明。不連網、不連資料庫。執行：python3 tests/test_iter292.py"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP, CSS = ((ROOT / "site" / p).read_text(encoding="utf-8") for p in ("app.js", "app.css"))


def check_fade(css=CSS):
    """R1437：.tbl-wrap.more 不在任何 @media 裡。"""
    flat = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    i = flat.index(".tbl-wrap.more{")
    return flat.count(".tbl-wrap.more{") == 1 and flat[:i].count("{") == flat[:i].count("}")


def check_app(app=APP):
    return ("${t}${k === o.sort ? (o.dir > 0 ? ' ▲' : ' ▼') : ''}</th>`" in app
            and "if (!window.renderCompare) { box.innerHTML = '<div class=\"empty\">網頁程式沒有載完，請重新整理</div>'; return; }" in app)


if __name__ == "__main__":
    assert check_fade() and check_app()
    assert not check_fade(CSS.replace(".w-c{display:none}}.tbl-wrap.more{", ".w-c{display:none}.tbl-wrap.more{"))
    print("test_iter292 OK")
