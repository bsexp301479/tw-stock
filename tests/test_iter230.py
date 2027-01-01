"""第 230 輪測試：處置開始日當天起不寫「即將」（R1274）、換日重算選股列（R1273；天數在 test_iter49）。執行：python3 tests/test_iter230.py"""
import json
import re
from pathlib import Path

import test_iter52 as T

APP = (Path(__file__).resolve().parent.parent / "site" / "app.js").read_text(encoding="utf-8")


def check_dsp(app=APP):
    fn = re.search(r"^App\.dspSoon = .*?;", app, re.M)[0] + "\n" + re.search(r"^App\.dspOver = .*?;", app, re.M)[0]
    dt = re.search(r"  dspTxt = (\(s, e, end\) => .*?);\n", app)[1]
    o = T._node(T._grab(app, "md") + "\n" + T._grab(app, "twParts") + "\nlet now; const App = { now: () => now, latest: { date: '2026-12-31', nd: '2027-01-04' } };\n" + fn + "\nconst f = " + dt + """;
const at = (d, s, e) => { now = Date.parse(d + 'T00:30:00Z'); return f(s, e, e); }, S = '2027-01-04', E = '2027-01-08';
console.log(JSON.stringify([at('2027-01-02', S, E), at('2027-01-04', S, E), at('2027-01-05', S, E), at('2027-01-09', S, E), at('2027-01-01', '2026-12-28', E)]));""")
    return o is None or o == ["即將處置（01/04 起）", "處置中（至 01/08）", "處置中（至 01/08）", "處置已結束（至 01/08）", "處置中（至 01/08）"] or o


def test_all():
    assert check_dsp() is True, check_dsp()
    a = " && s > twParts(App.now()).date;"
    assert APP.count(a) == 1 and (T._node("console.log(1)") is None or check_dsp(APP.replace(a, ";")) is not True)
    assert APP.count("App.dspSoon?.(") == 2 and "App.rowD = twParts(App.now()).date; App.rows = null;" in APP


if __name__ == "__main__":
    test_all()
    print("OK")
