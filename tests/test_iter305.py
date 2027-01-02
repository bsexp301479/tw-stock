"""第 305 輪測試：名稱少打 * 或 - 也找得到；比較頁重畫時留著正在打的字。不連網、不連資料庫。執行：python3 tests/test_iter305.py"""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "compare.js"))


def test_norm():
    f = re.search(r"const norm = App\.norm = (s => .*?), nm = ", APP).group(1)
    if not shutil.which("node"):
        return
    W = ["矽力*-KY", "矽力-KY", "矽力KY", "世芯-KY", "世芯KY", "台積電", "臺積電", "2330-", "2330.TW", "元大　50", "MSCI A"]
    o = json.loads(subprocess.run(["node", "-"], input=f"const f = {f}; console.log(JSON.stringify({json.dumps(W, ensure_ascii=False)}.map(f)))", capture_output=True, text=True, check=True).stdout)
    assert o[0] == o[1] == o[2] and o[3] == o[4] and o[5] == o[6] and o[7] == o[8] == "2330" and o[9:] == ["元大50", "mscia"]


def test_keep():
    i, j, k = (CMP.index(x) for x in ("const again = !!App.cmpMsg;", "if (App.cmpMsg) { msg = App.cmpMsg; App.cmpMsg = null; }", "const oq = again && $('#cmpQ')"))
    assert i < j < k and CMP[k:].split("\n")[1].startswith("  view.innerHTML = ")                       # 先記下是不是重畫；換掉畫面前一刻才讀輸入的字
    assert CMP.index("input.addEventListener('blur'") < CMP.index("if (ov) { input.value = ov;") < CMP.index("  if (!X) return;\n  onSeg('cmpSeg'")


if __name__ == "__main__":
    for f in (test_norm, test_keep):
        f()
    print("test_iter305 OK")
