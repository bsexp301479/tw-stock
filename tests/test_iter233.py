"""第 233 輪測試：總覽自選卡的事件在表格上面並寫名稱（R1287）、一年位置上限（R1286）、長說明收合（R1289）。
分段在 test_iter156、年份在 test_iter208。執行：python3 tests/test_iter233.py"""
import json
import re
from pathlib import Path

import test_iter42 as T42

ROOT = Path(__file__).resolve().parent.parent
APP, STK, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js", "compare.js"))


def check_today(app=APP):
    st = {"c": 10, "ch": 0.1, "p": 1.0, "n1": 0.3, "i": "x", "ntc": 1}
    lat = {"date": T42.DATE, "flow_date": T42.DATE, "alerts": {}, "etfs": T42.LATEST["etfs"], "stocks": {str(1101 + i): {**st, "n": n} for i, n in enumerate("甲乙丙丁")}}
    lat["stocks"]["1105"] = {**st, "n": "戊", "ntc": None, "mnr": ["2026-11-19", 1]}
    o = T42._run(T42.ROWS + """
const out = {}, h = w => { App.watch = new Set(w); return watchToday(App.latest, rows); };
out.four = h(['1101', '1102', '1103', '1104']); out.three = h(['1101', '1102', '1103']); out.old = h(['1105']);
console.log(JSON.stringify(out));""", app, latest=lat)
    if o is None:
        return True
    t = {k: re.findall(r'href="#/watch/ev">([^<]*) →</a>', v) for k, v in o.items()}
    return (t == {"four": ["11/20 新出現：甲、乙、丙 等 4 檔；處置／注意 4 檔"], "three": ["11/20 新出現：甲、乙、丙；處置／注意 3 檔"], "old": ["重大訊息 1 檔"]}
            and all(v.index("w-ev-l") < v.index("<table") for v in o.values())) or t


def test_all():
    assert check_today() is True, check_today()
    assert "Z.filter(c => zh[c]), ...Z.filter(c => !zh[c])" in APP
    assert STK.count("Math.min(V[0], 99)") == 1 and STK.count("Math.min(p, 99) + '%'") == 1 and CMP.count("Math.min(V[0], 99)") == 1
    assert "<summary>資料來源與估計可領怎麼算<i>說明</i></summary>" in APP and "怎麼算<i>說明</i></summary><div>新出現 = " in APP
    assert "去年 1～" not in STK


if __name__ == "__main__":
    test_all()
    print("OK")
