"""第 235 輪測試：平均成本存回持股（R1295）、近一年股利與選股的說明（R1296、R1297）。執行：python3 tests/test_iter235.py"""
import json
from pathlib import Path

import test_iter28 as T28

ROOT = Path(__file__).resolve().parent.parent
APP, TL = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "tools.js"))


def check_save(tl=TL):
    """存新的股數與成本（分）、清空第 2 筆起；其他檔不動；別的分頁改過、存不進去時不存。"""
    o = T28._node("\n".join(T28._grab(s, n) for s, n in ((tl, "tlDec"), (tl, "tlAcSave"))) + """
const fmt = (n, d = 0) => n.toFixed(d), b = { dataset: { n: '2219', k: '3622' } };
let H, ok; const holdLoad = () => JSON.parse(JSON.stringify(H)), holdSave = h => ok && !!(H = h), tlHold = () => {}, TL = { info: { code: '0056' }, hold: 'x' };
const run = (h, save) => { H = { '0056': h, '2330': [1, 2] }; ok = save; TL.ac = { h: '35.2|2000', p0: '35.20', p1: '45.46', n1: '219', cur: '38' }; const m = tlAcSave(b); return [m, H['0056'], H['2330'], TL.ac.p1, TL.ac.cur, TL.hold]; };
const r = [run([2000, 3520], true)]; TL.hold = 'x'; r.push(run([5, 3520], true), run([2000, 3520], false));
console.log(JSON.stringify(r));""")
    if o is None:
        return True
    return (o[0] == ["持股已改成 2219 股、36.22（原本 2000 股、35.20）", [2219, 3622], [1, 2], "", "38", ""]
            and o[1][0].startswith("持股已經改過") and o[1][1:] == [[5, 3520], [1, 2], "45.46", "38", "x"]
            and "無法儲存" in o[2][0] and o[2][1:] == [[2000, 3520], [1, 2], "45.46", "38", "x"]) or o


def test_all():
    assert check_save() is True, check_save()
    assert "held && rows.length > 1 && I && I.code && B.N < 1e12) ? '' : !tlAcOk(I.code) ? tlRow('持股'" in TL and "const tlAcOk = c => !App.latest.sp?.[c] && !App.latest.cr?.[c];" in TL
    assert "不是預估；這一年陸續買入的，實際領到的比較少" in APP and "殖利率看近 365 天" in APP


if __name__ == "__main__":
    test_all()
    print("OK")
