"""第 271 輪測試：個股頁頁首的暫停交易、停資停券、變更交易方法。不連網、不連資料庫。執行：python3 tests/test_iter271.py"""
import json
import sys
from datetime import date, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
from twstock import export  # noqa: E402

STK, EXP, TLS = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/stock.js", "twstock/export.py", "site/tools.js"))


def check_halt(tls=TLS):
    a, b = "本公司因有重大訊息待公布，經櫃買中心同意自116年01月04日起暫停交易", "本公司經證交所同意，自115年12月2日起恢復交易"
    cases = [([a], "2027-01-04"), ([a], "2027-01-05"), ([b, a], "2026-12-02"), (["董事會決議"], "2027-01-04"), ([], "2027-01-04")]
    js = T28._grab(tls, "haltMn") + "\nconsole.log(JSON.stringify([" + ",".join(
        f"haltMn({json.dumps({'r': [['', '', s] for s in c]}, ensure_ascii=False)}, '{d}')" for c, d in cases) + ", haltMn(undefined, '2027-01-04')]));"
    o = T28._node(js)
    return o is None or o == ["暫停", "", "恢復", "", "", ""]


def check_method(f=export.mn_method):
    R = [("TPEx", "1", "甲", date(2026, 11, 17), time(21), "公告本公司股票繼續變更交易\r\n方法"), ("TPEx", "1", "甲", date(2026, 11, 19), time(9), "(補充)變更交易方法(預收款券)"),
         ("TPEx", "1", "甲", date(2026, 11, 20), time(9), "董事會決議"), ("TWSE", "2", "乙", date(2026, 8, 1), time(9), "變更交易方法")]
    return f(R, date(2026, 9, 3)) == {"1": ["2026-11-19", "(補充)變更交易方法(預收款券)"]}


def check_wire(stk=STK, src=EXP):
    return ("const limTxt = halt === '暫停' ?" in stk and "haltMn(data.mn, ND)" in stk and "${noMg ? `<a class=\"pill\"" in stk and "data.cm && !gone ?" in stk and "esc(data.cm[1])" in stk
            and '**({"cm": mn_cm[code]} if code in mn_cm else {})' in src and "本站沒有完整名單" in stk
            and "TL.info.why = haltMn(d.mn, L.nd) === '暫停' ?" in TLS)   # 第 272 輪 R1395：交易成本頁


if __name__ == "__main__":
    assert check_halt() and check_method() and check_wire()
    bad = TLS.replace("=== nd) return m[4]", "!== nd) return m[4]")
    assert bad != TLS and (T28._node("console.log('1')") is None or not check_halt(bad)) and not check_method(lambda r, w: {})
    print("test_iter271 OK")
