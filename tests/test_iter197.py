"""第 197 輪測試：槓桿、反向、期貨 ETF 不計算漲跌停；成本殖利率的配息提醒；債券 ETF 的匯率說明。
用法：python3 tests/test_iter197.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter164 as T  # noqa: E402

TOOLS, STK = T.TOOLS, T.STK
D = ["2026-12-22", "2026-12-23", "2026-12-24"]


def check_tools(tools=TOOLS):
    o = T.node("""App.latest = { date: '2026-12-24', nd: '2026-12-28', stocks: { '2330': { n: '台' } }, etfs: { rows: { '00631L': { n: '正2' }, '0050': { n: '五', dvm: 1.52 }, '0056': { n: '高', dvm: 1.49 }, '00999': { n: '新', dvm: null, y1: 1 }, '00635U': { n: '金' }, '00632R': { n: '反' } } } };
globalThis.loadStock = async c => ({ name: '甲', market: 'TWSE', prices: { d: %s, c: [23, 23, 23.46] }, dv: [{ d: '2026-07-01', t: '息', c: 1, p: 23, r: 22 }], co: { l: '2000-01-01' } });
const strip = h => h.replace(/<[^>]+>/g, '|'), out = {};
for (const c of ['00631L', '00632R', '00635U', '0050', '0056', '00999', '2330']) { await tlLoad(c);
  const a = strip(tlDtOut({ ...TL.dt, s: '26.5', d: '10', m: '20' }, TL.info, '2026-12-25')), st = { ...TL.dv, n: '1000', cost: '20' }, b = strip(tlDvOut(st, TL.info)), e = strip(tlDvOut({ ...st, y1: '2' }, TL.info));
  out[c] = [a.includes('漲幅') || a.includes('跌幅規定不同，不計算漲跌停'), a.includes('超出漲跌停範圍'), /漲停 \\d/.test(a), /漲停 \\d/.test(b), b.includes('不計算'), b.includes('漲跌停 = 參考價'), (b.match(/5\\.00%%\\|([^|]*)\\|/) || [])[1] || '', /近一年配息是|未滿一年/.test(e)]; }
return out;""" % json.dumps(D), tools)
    if o in (None, "ERR"):
        return o is None
    n, y = [True, False, False, False, True, False, "", False], [False, True, True, True, False, True]
    return (o["00631L"] == o["00632R"] == o["00635U"] == n and [o[c][:6] for c in ("0050", "0056", "00999", "2330")] == [y] * 4
            and [o[c][6] or o[c][7] for c in ("0056", "2330")] == ["" or False] * 2 and o["0050"][7] is False and o["00999"][7] is False)


def check_warn(tools=TOOLS):
    o = T.node("""const st = { mk: 'l', k: 'e', p: '35.84', c: '1', s: '0', n: '1000', cost: '30', y1: '8.6' }, g = (dm, x) => /配息是/.test(tlDvOut({ ...st, ...x }, { dm }));
return [g(['8.6', '近一年配息是前三年平均的 6.7 倍']), g(['8.6', '']), g(['8.6', '近一年配息是'], { y1: '1' }), g(['8.6', '近一年配息是'], { cost: '' }), g(undefined)];""", tools)
    return o is None or o == [True, False, False, False, False]


def check_tip(stk=STK):
    return "tip = etf && { B: bf + fxn, D: bf + fxn, C: bf," in stk and "fxn = '投資海外債券的，新台幣匯率也會影響價格。'" in stk


def test_all():
    for f in (check_tools, check_warn, check_tip):
        assert f(), f.__name__


def test_contrast():
    for name, f, src, a, b in [("槓反仍算漲跌停", check_tools, TOOLS, "!why && !(I && I.lr) ?", "!why ?"), ("除權息分頁仍算", check_tools, TOOLS, "I && I.lr ? `<span", "0 ? `<span"), ("股票也擋", check_tools, TOOLS, "E && /[LRU]$/", "/[LRU0]$/"),
                               ("改過金額仍寫", check_warn, TOOLS, " && I.dm[0] === st.y1", "")]:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
