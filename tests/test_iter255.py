"""第 255 輪測試：淨值比天數、申購與子類別的說法。不連網、不連資料庫。執行：python3 tests/test_iter255.py"""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP, STK = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/app.js", "site/stock.js"))


def check_days(stk=STK):
    """R1361：只有沒有本益比、而且淨值比天數不到 95% 時才寫。"""
    f = re.search(r"\$\{(!VAL\.pe && .+? 天可用。` : '')\}", stk)[1]
    if not shutil.which("node"):
        return True
    js = f"const App = {{ latest: {{ valuation: {{ TWSE: {{ days: 242 }} }} }} }}; const g = (VAL, data) => {f};\n" \
         "console.log(JSON.stringify([g({}, { band: { pb: { n: 147 } } }), g({ pe: 1 }, { band: { pb: { n: 147 } } }), g({}, { band: { pb: { n: 240 } } }), g({}, {}), g({}, { band: { pb: null } })]))"
    o = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    return o == ["這檔的淨值比只有 147 天可用。", "", "", "", ""]


def test_all():
    assert check_days()
    assert not check_days(STK.replace("${!VAL.pe && data.band?.pb?.n", "${!VAL.pe && 999 > data.band?.pb?.n || data.band?.pb?.n", 1))
    assert "檔數少，不合計" not in APP and "計算加速度" not in APP and APP.count("但可能受前幾天的申購、贖回影響。") == 1


if __name__ == "__main__":
    test_all()
    print("OK")
