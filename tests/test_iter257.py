"""第 257 輪測試：匯出中斷的提醒與自動補匯出；今年除息比去年早時，近一年股利只算今年。不連網、不連資料庫。執行：python3 tests/test_iter257.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
from twstock import export, health  # noqa: E402
from twstock.collectors import catchup  # noqa: E402


# (資料日, 除息日…, 算進去的日期)；金額 = 月 + 日 ÷ 100
CASES = [("2027-07-15", ["2026-08-13", "2027-07-14"], ["2027-07-14"]),                                    # 年配，今年較早
         ("2027-07-13", ["2026-08-13"], ["2026-08-13"]),                                                  # 今年還沒除息
         ("2027-08-20", ["2026-08-13", "2027-08-19"], ["2027-08-19"]),                                    # 今年較晚，本來就只有一次
         ("2027-06-20", ["2026-03-20", "2026-06-18", "2026-09-17", "2026-12-17", "2027-03-18", "2027-06-17"], ["2026-09-17", "2026-12-17", "2027-03-18", "2027-06-17"]),   # 季配年中照舊
         ("2027-12-16", ["2026-03-20", "2026-06-18", "2026-09-17", "2026-12-17", "2027-03-18", "2027-06-17", "2027-09-16", "2027-12-16"], ["2027-03-18", "2027-06-17", "2027-09-16", "2027-12-16"]),
         ("2027-02-01", ["2026-07-15", "2027-01-20"], ["2026-07-15", "2027-01-20"]),                          # 第 258 輪：年配改半年配，只隔 189 天
         ("2027-02-01", ["2026-07-05", "2027-01-20"], ["2026-07-05", "2027-01-20"]), ("2027-02-01", ["2026-07-04", "2027-01-20"], ["2027-01-20"]),   # 199、200 天
         ("2027-05-01", ["2026-06-20", "2026-12-10", "2027-02-10", "2027-04-20"], ["2026-12-10", "2027-02-10", "2027-04-20"]),
         ("2027-01-05", ["2026-01-06", "2026-07-07", "2027-01-05"], ["2026-07-07", "2027-01-05"]),              # 第 273 輪 R1400：半年配，同一季只算一次
         ("2027-01-10", ["2026-01-25", "2026-07-07", "2027-01-05"], ["2026-07-07", "2027-01-05"]), ("2027-01-10", ["2026-01-26", "2026-07-07", "2027-01-05"], ["2026-01-26", "2026-07-07", "2027-01-05"]),   # 345、344 天
         ("2026-12-31", ["2026-01-05", "2026-12-30"], ["2026-01-05", "2026-12-30"])]                              # 同一年的兩次照算


def check_year(stk=None, tools=None):
    """R1364：個股頁、試算工具、匯出端用同一條規則。"""
    stk, tools = stk or (ROOT / "site/stock.js").read_text(encoding="utf-8"), tools or (ROOT / "site/tools.js").read_text(encoding="utf-8")
    amt = lambda d: round(int(d[5:7]) + int(d[8:]) / 100, 2)   # noqa: E731
    dv = [[{"d": d, "t": "息", "c": amt(d)} for d in ds] for _, ds, _ in CASES]
    for (day, _, want), rows in zip(CASES, dv):
        e = sum(amt(d) for d in want)
        f = lambda x, y=int(want[-1][:4]) - 1: {"q": [[y * 100 + i, x / 4] for i in range(1, 5)], "e4": x}   # noqa: E731
        if [export.div_over(rows, [], f(e - .02), date.fromisoformat(day)), export.div_over(rows, [], f(e), date.fromisoformat(day))] != [1, None]:
            return f"export {day}"
    if not shutil.which("node"):
        return True
    js = "const App = { latest: {} }, md = d => d.slice(5), pfmt = String;\n" + re.search(r"^const dvYear = .*$", stk, re.M)[0] + "\n" \
         + re.search(r"^const tlBig = [\s\S]*?: null; };", tools, re.M)[0] + "\n" + "\n".join(T28._grab(tools, n) for n in ("tlDec", "tlDvLoad")) + f"""
console.log(JSON.stringify({json.dumps([[c[0], d] for c, d in zip(CASES, dv)], ensure_ascii=False)}.map(([day, dv]) => {{ App.latest.date = day;
  const r = dvYear(dv), t = e => tlDvLoad({{ dv, prices: {{ d: [day] }} }}, e)[0].y1; return [r.c.map(x => x.d), r.old.map(x => x.d), r.y.length, +t(false), +t(true)]; }})));"""
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert not p.returncode, p.stderr[:600]
    for (day, ds, want), (c, old, n, one, etf) in zip(CASES, json.loads(p.stdout)):
        near = [d for d in ds if (date.fromisoformat(day) - date.fromisoformat(d)).days < 365]
        if c != want or c + old != want + [d for d in near if d not in want] or n != len(near) or abs(one - sum(map(amt, want))) > 1e-6 or abs(etf - sum(map(amt, near))) > 1e-6:
            return f"js {day} {c} {old} {n} {one} {etf}"
    return True


def test_year():
    r = check_year()
    assert r is True, r
    stk, tools = ((ROOT / f"site/{f}.js").read_text(encoding="utf-8") for f in ("stock", "tools"))
    assert check_year(stk=stk.replace("k(Y) >= k(Y - 1)", "k(Y) > k(Y - 1)", 1)) is not True
    assert check_year(stk=stk.replace(">= 200 * 864e5", "> 200 * 864e5", 1)) is not True and check_year(tools=tools.replace("- 200 * 864e5", "- 201 * 864e5", 1)) is not True
    assert check_year(tools=tools.replace("cn(Y) >= cn(Y - 1)", "true", 1)) is not True
    assert check_year(stk=stk.replace("345 * 864e5", "346 * 864e5", 1)) is not True and check_year(tools=tools.replace("345 * 864e5", "344 * 864e5", 1)) is not True


def test_all():
    with tempfile.TemporaryDirectory() as d:
        site, now = Path(d), datetime(2027, 1, 4, 22)
        (site / "stocks").mkdir()
        latest, stk = site / "latest.json", site / "stocks" / "2330.json"
        latest.write_text(json.dumps({"date": "2026-12-31", "status": {"exported_at": "2027-01-01T14:16:24+08:00", "datasets": []}}), encoding="utf-8")
        stk.write_text("{}", encoding="utf-8")
        line = lambda day=date(2026, 12, 31): health.site_lines(day, now, latest, site)[0]   # noqa: E731
        with mock.patch.object(catchup, "SITE_DATA_DIR", site):
            for t, partial in ((100, False), (200, False), (300, True)):        # 個股檔比 latest.json 舊、相同、新
                os.utime(latest, (200, 200))
                os.utime(stk, (t, t))
                assert health.export_partial(latest) is partial and catchup.status_changed([]) is partial, t
                assert ("上次匯出沒有完成" in line()) is partial and ("🌐 網站檔案：資料日 2026-12-31" in line()) is not partial
            assert "資料庫已到 2027-01-04" in line(date(2027, 1, 4))             # 資料日較舊時照舊


if __name__ == "__main__":
    test_all()
    test_year()
    print("OK")
