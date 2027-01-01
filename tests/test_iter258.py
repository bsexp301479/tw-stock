"""第 258 輪測試：上櫃轉上市後，以前的減資仍算進還原價；配息表超過 12 次先收合、跨年寫年份。不連網、不連資料庫。執行：python3 tests/test_iter258.py"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
from twstock import export  # noqa: E402

APP, STK = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/app.js", "site/stock.js"))


def check_move():
    """R1367：第 3 列 1 股變 10 股（收盤 500 → 50、官方漲跌 0），第 6 列起在上市；第 8 列的上市事件沒有官方紀錄，照舊不反推。"""
    d = [date(2027, 1, 4) + timedelta(days=i) for i in range(10)]
    c, ch = [500.0] * 3 + [50.0] * 5 + [25.0] * 2, [0.0] * 10
    f = lambda m, l=None: [(e["i"], e["t"], e["r"]) for e in export._price_events(d, c, ch, m, [], (), l)[0]]   # noqa: E731
    return f("TPEx") == [(3, "調", 50.0), (8, "調", 25.0)] and f("TWSE") == [] and f("TWSE", d[6]) == [(3, "調", 50.0)] and f("TWSE", d[0]) == [] and f("TWSE", date(1999, 1, 1)) == [] \
        and f("TPEx", d[6]) == [(8, "調", 25.0)] and f("TPEx", date(1999, 1, 1)) == f("TPEx") and f("TPEx", date(2028, 1, 1)) == []   # 第 259 輪 R1369：反過來，上市轉上櫃


def _table(n, stk=STK):
    dv = [{"d": f"{2026 + i // 12}-{i % 12 + 1:02d}-15", "t": "息", "c": 1, "p": 50, "f": f"{2026 + i // 12}-{i % 12 + 1:02d}-20", "n": 4} for i in range(n)]
    dv[0].update(f="2027-02-03", n=200)
    dv[1].update(f=None, n=None, x=["2027-11-03", "減資"])
    js = T28.HELPERS + "\n" + "\n".join(T28._grab(APP, k) for k in ("noteHTML",)) + "\n" + "\n".join(T28._grab(stk, k) for k in ("EV_LABEL", "dfmt", "ETF_DIV_FULL", "divHTML")) \
        + f"\nconst App = {{ latest: {{ date: '2028-12-31' }} }};\nconsole.log(JSON.stringify(divHTML({json.dumps(dv, ensure_ascii=False)}, 'TWSE', {{ d: ['2026-01-02', '2028-12-31'], c: [50, 50] }}, true)));"
    return T28._node(js)


def check_table(stk=STK):
    a, b = _table(12, stk), _table(13, stk)
    return a is None or ("dvMore" not in a and 'class="dv-r"' not in a and b.count('<tr class="dv-r" style="display:none">') == 1 and "顯示全部 13 次" in b
                         and "<td>2027/02/03<span>第 200 個交易日" in a and "不再比較<span>2027/11/03 減資後" in a and "<td>03/20<span>第 4 個交易日" in a)


def test_all():
    assert check_move()
    assert check_table()
    assert not check_table(STK.replace("i < 12 ? ''", "i < 11 ? ''", 1)) or _table(1) is None
    assert STK.count("$('#dvMore')?.addEventListener(") == 1


if __name__ == "__main__":
    test_all()
    print("OK")
