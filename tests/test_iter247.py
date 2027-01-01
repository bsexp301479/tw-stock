"""第 247 輪測試：只賣一部分持股的成本、K 線換算前的當天收盤、損益兩平的搜尋。不連網、不連資料庫。執行：python3 tests/test_iter247.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter41 as T41  # noqa: E402

TL, STK, APP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("tools.js", "stock.js", "app.js"))


def check_part(src=TL):
    """A247-1：持股 3,000 股、成本 200。賣 1,000 股不再加買入手續費；股數比持股多、價格不同照一般買入；存回按鈕只在第 1 筆是全部持股時出現。"""
    st = lambda *rows: {**T41._st(rows=rows, cur="224.5"), "h": "200|3000"}
    o = T41._out([st(("200", "3000")), st(("200", "1000")), st(("200.00", "3000"), ("210", "1000")), st(("200", "1000"), ("210", "1000")), st(("200", "4000")), st(("201", "1000"))], src, {"code": "2317"})
    if o is None:
        return True
    big = lambda h: re.search(r'平均成本（含手續費）.*?<b class="tl-big">([\d.,]+)', h).group(1)
    r = [(big(h), 'id="tlAcS"' in h, "持股的一部分" in h, "不再加計" in h, "不含部分出售" in h) for h in o]
    want = [("200.00", False, False, True, True), ("200.00", False, True, True, False), ("202.57", True, False, True, True),
            ("205.15", False, True, True, False), ("200.29", False, False, False, True), ("201.29", False, False, False, True)]
    left = ["出售後還有 2,000 股，平均成本不變" in h for h in o]
    return (r == want and left == [False, True, False, False, False, False]) or (r, left)


HOLD_JS = r"""
let H = { '2317': [3000, 20000] }; globalThis.holdLoad = () => JSON.parse(JSON.stringify(H)); globalThis.holdSave = h => !!(H = h); App.latest.sp = App.latest.cr = undefined;
const I = { code: '2317' }, A = TL.ac, r = [], left = () => (tlAcOut({ ...A, d: '10', m: '20', mo: '1', cur: '' }, I, '2026-12-31').match(/出售後還有 [\d,]+ 股|近一年有股本變動/) || [''])[0];
TL.info = I; A.k = 's'; A.r = '3'; tlHold(); r.push(A.p0 + '|' + A.n0); A.n0 = '1000'; r.push(left());
H['2317'] = [2000, 20000]; tlHold(); r.push(A.n0, left()); A.n0 = '2000'; r.push(left());
A.n0 = '1000'; App.latest.sp = { '2317': 1 }; r.push(left()); App.latest.sp = undefined;
delete H['2317']; tlHold(); r.push(A.n0, left());
Object.assign(A, { p0: '200.00', n0: '2000', h: '200|2000', p1: '210', n1: '1000' }); H['2317'] = [2000, 20000]; TL.hold = '2000,20000';
tlAcSave({ dataset: { n: '3000', k: '20400' } }); r.push(A.p0 + '|' + A.n0 + '|' + A.h, A.p1); console.log(JSON.stringify(r));"""


def check_hold(src=TL):
    """QA248-1：第 1 筆改過以後持股變了（到自選頁改、刪除、存回），比對用的持股要跟著更新；QA248-2：有股本變動時不寫剩下幾股。"""
    o = T41.T._node(T41._js(HOLD_JS, src))
    return o is None or o == ["200|3000", "出售後還有 2,000 股", "1000", "出售後還有 1,000 股", "", "近一年有股本變動", "1000", "", "204|3000|204|3000", ""] or o


def test_all():
    assert check_part() is True, check_part()
    assert check_hold() is True, check_hold()
    assert check_hold(re.sub(r"  else if \(A\.h\) A\.h = .*\n", "", TL)) is not True and check_hold(TL.replace("A.p0 = A.n0 = TL.hold = ''", "TL.hold = ''")) is not True
    assert check_part(TL.replace(" || !i && left > 0]", "]")) is not True and check_part(TL.replace("(!left && held && ", "(held && ")) is not True
    assert "rc: k === 1 ? null : P.c[i]," in STK and "mode === '日' && raw[i].rc != null && pfmt(raw[i].rc) !== pfmt(C[i]) ? `（當天 " in STK      # A247-2（數字在瀏覽器核對）
    assert "['#/tools/dt', '損益兩平、試算', '交易成本'], ['#/tools/ac', '賣掉、賣一部分', '平均成本']" in APP


if __name__ == "__main__":
    test_all()
    print("OK")
