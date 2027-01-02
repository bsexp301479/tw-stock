"""第 271 輪測試：個股頁頁首的暫停交易、停資停券、變更交易方法。不連網、不連資料庫。執行：python3 tests/test_iter271.py"""
import json
import sys
from datetime import date, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
from twstock import export  # noqa: E402

STK, EXP, TLS, APP = ((ROOT / f).read_text(encoding="utf-8") for f in ("site/stock.js", "twstock/export.py", "site/tools.js", "site/app.js"))


def check_halt(tls=TLS):
    """下一交易日、暫停當晚（最後成交日在生效日前）才有；之後已有成交、日期太早、不是這種公告 → null；取最近一則。"""
    a, b = "本公司因有重大訊息待公布，經櫃買中心同意自116年01月04日起暫停交易", "本公司經證交所同意，自116年1月5日起恢復交易"
    cases = [([a], "2027-01-04", "2026-12-31"), ([a], "2027-01-05", "2026-12-31"), ([a], "2027-01-06", "2027-01-05"), ([b, a], "2027-01-05", "2026-12-31"),
             ([b, a], "2027-01-06", "2027-01-05"), (["董事會決議"], "2027-01-04", "2026-12-31"), ([], "2027-01-04", "2026-12-31"), ([a], "2026-12-31", "2026-12-30")]
    js = T28._grab(tls, "haltMn") + "\nconsole.log(JSON.stringify([" + ",".join(
        f"haltMn({json.dumps({'r': [['', '', s] for s in c]}, ensure_ascii=False)}, '{d}', '{l}')" for c, d, l in cases) + ", haltMn(undefined, '2027-01-04')]));"
    o, h = T28._node(js), ["暫停", "2027-01-04"]
    return o is None or o == [h, h, None, ["恢復", "2027-01-05"], None, None, None, None, None]


def check_up(app=APP):
    """第 273 輪 R1401：自選與今日頁的標籤：明天暫停；過了那天不寫；資料日無成交時連當天起暫停的也寫。"""
    js = T28._grab(TLS, "haltMn") + "\nconst App = { now: () => 0 }, twParts = () => ({ date: NOW }); let NOW;\n" + app[app.index("App.haltUp = "):app.index("App.haltTag = ")] + """
const f = (date, nd, now, nt) => { NOW = now; App.latest = { nd, dates: ['2026-12-31', date], stocks: { 4127: { nt } }, mn: { r: [['4127', '', '', '自116年01月04日起暫停交易']] } }; return App.haltUp('4127')?.[1] || ''; };
console.log(JSON.stringify([f('2026-12-31', '2027-01-04', '2027-01-04'), f('2026-12-31', '2027-01-04', '2027-01-05'), f('2027-01-04', '2027-01-05', '2027-01-04', 1), f('2027-01-04', '2027-01-05', '2027-01-04')]));"""
    o = T28._node(js)
    return o is None or o == ["2027-01-04", "", "2027-01-04", ""]


def check_method(f=export.mn_method):
    R = [("TPEx", "1", "甲", date(2026, 11, 17), time(21), "公告本公司股票繼續變更交易\r\n方法"), ("TPEx", "1", "甲", date(2026, 11, 19), time(9), "(補充)變更交易方法(預收款券)"),
         ("TPEx", "1", "甲", date(2026, 11, 20), time(9), "董事會決議"), ("TWSE", "2", "乙", date(2026, 8, 1), time(9), "變更交易方法")]
    R += [("TPEx", "3", "丙", date(2026, 11, 17), time(9), "繼續變更交易方法"), ("TPEx", "3", "丙", date(2026, 12, 17), time(9), "公告本公司股票恢復普通交易方法")]   # 第 272 輪 QA271-2
    return f(R, date(2026, 9, 3)) == {"1": ["2026-11-19", "(補充)變更交易方法(預收款券)"]}


def check_wire(stk=STK, src=EXP):
    return ("const limTxt = halt?.[0] === '暫停' ?" in stk and "haltMn(data.mn, ND, P.d[lt])" in stk and "${noMg ? `<a class=\"pill\"" in stk and "data.cm && !gone ?" in stk and "esc(data.cm[1])" in stk
            and '**({"cm": mn_cm[code]} if code in mn_cm else {})' in src and "本站沒有完整名單" in stk
            and "const ht = haltMn(d.mn, L.nd, P.d[i]);" in TLS and "I && I.cm ?" in TLS and APP.count("App.haltTag?.(") == 3 and "h[0] + '交易', 2]" in APP)   # 第 272 輪 R1395：交易成本頁


if __name__ == "__main__":
    assert check_halt() and check_up() and check_method() and check_wire()
    bad = TLS.replace("return d === nd ||", "return d !== nd ||")
    assert bad != TLS and (T28._node("console.log('1')") is None or not check_halt(bad)) and not check_method(lambda r, w: {})
    print("test_iter271 OK")
