"""第 244 輪測試（不連網、不連資料庫）：重編提醒（R1333）、只改寫一邊的漲跌符號（R1334）、注意股留下有原因的（R1335）、比較頁與自選移除（R1332、R1336）。python3 tests/test_iter244.py"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter208 import STK, _grab, _node  # noqa: E402
from test_iter243 import raises  # noqa: E402
from twstock.collectors import alerts, daily  # noqa: E402
from twstock.fetch import SchemaError  # noqa: E402

APP, CMP = ((ROOT / f"site/{f}.js").read_text(encoding="utf-8") for f in ("app", "compare"))


def check_base(stk=STK):
    """2026 年官方公布的 2025 年累計差 1% 以上；2027 年起兩邊相同。Q1～Q3 仍提醒近 4 季，Q4 不提醒。"""
    rev = lambda y, n, v, p=None: [[y, m, v, None, None, None, None, None, p and p * m] for m in range(1, n + 1)]
    rows = rev(2025, 12, 100) + rev(2026, 12, 100, 70) + rev(2027, 4, 100, 100)
    now = rev(2025, 12, 100) + rev(2026, 11, 100, 70)
    C = {k: [{"q": [[q, 1, 1, None, None, 1, 1]], "t": t}, r] for k, q, t, r in (("q1", 202701, "fh", rows), ("q4", 202704, "fh", rows), ("ci", 202701, "ci", rows), ("now", 202603, "fh", now))}
    o = _node("""const out = {}; let cur; const el = { insertAdjacentHTML: (p, h) => out[cur].push(h.replace(/<[^>]*>/g, '')) };
const document = { querySelectorAll: () => [el] }, $ = () => null, fmt = (n, d) => n.toFixed(d), sgn = fmt;
""" + _grab(stk, "renderBase") + f"\nfor (const [k, [F, R]] of Object.entries({json.dumps(C)})) {{ cur = k; out[k] = []; renderBase(F, R); }} console.log(JSON.stringify(out));")
    return o is None or (o["q4"] == o["ci"] == [] and len(o["q1"]) == len(o["now"]) == 1 and o["q1"][0].startswith("2025 年的數字可能重編過") and o["q1"][0].endswith("是當時申報的，近 4 季的「一年前」只能參考")
                         and o["now"][0].endswith("年增和「一年前」只能參考")) or o


def check_marks():
    F = ["證券代號", "證券名稱", "成交股數", "成交筆數", "成交金額", "開盤價", "最高價", "最低價", "收盤價", "漲跌(+/-)", "漲跌價差"]
    row = lambda i, m, c="1.0": [str(1101 + i), "名", "1,000", "1", "1", "1", "1", "1", "1", m, c]
    go = lambda rows: daily.fetch_twse_daily(date(2026, 12, 31), {"stat": "OK", "tables": [{"fields": F, "data": rows}]})[0]
    base = [row(i, "<p>-</p>") for i in range(95)]
    return (raises(SchemaError, go, base + [row(95 + i, "▲") for i in range(6)]) and len(go(base + [row(95 + i, "▲") for i in range(5)])) == 100
            and len(go(base + [row(95 + i, "X", "0.00") for i in range(40)])) == 135)


def check_reason():
    a = {"stock_code": "6488", "alert_type": "notice", "announce_date": "2026-12-31"}
    old = alerts.fetch_twse_notice, alerts.fetch_tpex_notice, alerts.request, alerts.parse_alert
    alerts.fetch_twse_notice, alerts.fetch_tpex_notice = (lambda d: []), (lambda d: [{**a, "reason": "漲幅過大"}])
    alerts.request, alerts.parse_alert = (lambda *x, **k: [{"x": 1}]), (lambda r, kind, *f: {**a, "alert_type": kind, "reason": None})
    try:
        return [r["reason"] for r in alerts.fetch_alerts() if r["alert_type"] == "notice"] == ["漲幅過大"]
    finally:
        alerts.fetch_twse_notice, alerts.fetch_tpex_notice, alerts.request, alerts.parse_alert = old


def check_text():
    return ("const cx = $('#view .cmp-r')?.scrollLeft;" in CMP and "if (cx) $('#view .cmp-r')?.scrollTo(cx, 0);" in CMP
            and "W: was?.W.includes(c) && was.nav === App.nav ? was.W : W }" in APP
            and "'--' + (k === 'ry' && x.rvn ? revTag(1, x) : '')" in APP)


def test_all():
    for f in (check_base, check_marks, check_reason, check_text):
        r = f()
        assert r is True, (f.__name__, r)


if __name__ == "__main__":
    test_all()
    print("OK")
