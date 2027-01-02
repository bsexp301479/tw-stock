"""第 267 輪測試：處置中的股票也列入「接近處置」，並寫處置到哪一天。不連網、不連資料庫。執行：python3 tests/test_iter267.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402

APP, EXP = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/app.js", "twstock/export.py"))


def check_card(app=APP):
    W = [["1", 1, "第一款連 3 日"], ["2", 0, "第一款連 2 日"], ["3", 0, "10 日內 5 次"]]
    S = {"1": {"n": "甲", "m": "TWSE", "dsp": ["2026-12-24", "2026-12-31"]}, "2": {"n": "乙", "m": "TPEx", "dsp": ["2026-12-30", "2027-01-06"]}, "3": {"n": "丙", "m": "TPEx"}}
    js = T28._grab(app, "esc") + "\n" + T28._grab(app, "md") + "\n" + T28._grab(app, "watchGrp") + f"\nconsole.log(JSON.stringify(watchGrp({json.dumps(W, ensure_ascii=False)}, {json.dumps(S, ensure_ascii=False)})));"
    h = T28._node(js)
    return h is None or ("1・上市・處置至 12/31</span>" in h and "2・上櫃・處置至 01/06</span>" in h and "3・上櫃</span>" in h and h.count("・處置至") == 2 and "再達條件常會再次處置" in h)


def check_wire(src=EXP):
    return 'latest["alerts"]["w"] = alert_watch(watch_notes, watch_days, ())' in src and 'old = alert_watch(watch_notes, [x for x in watch_days if str(x) <= late["d"]], ())' in src


if __name__ == "__main__":
    assert check_card() and check_wire()
    assert not check_card(APP.replace("S[c]?.dsp ? `・處置至", "0 ? `・處置至"))
    print("test_iter267 OK")
