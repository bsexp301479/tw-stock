"""第 231、232 輪測試：期貨「尚未更新」與下一交易日（R1275、R1277）、持股配息變少（R1280）、跨境折溢價（R1281）、轉向後圖的範圍（R1282）。
站上均線在 test_iter05、月配減少在 test_iter190、圖例年份在 test_iter137。執行：python3 tests/test_iter232.py"""
import json
import re
from pathlib import Path

import test_iter28 as T28
import test_iter31 as T31

ROOT = Path(__file__).resolve().parent.parent
APP, STK, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "stock.js", "compare.js"))


def check_fut(app=APP):
    fc = {"date": "2026-11-16", "p_up": 0.532, "view": "中性", "factors": T31.FACTORS, "recent": [["2026-11-13", 0.518, 0]],
          "backtest": {"from": "2024-05-23", "to": "2026-11-13", "n": 602, "acc": .5, "baseline": .55, "conf_n": 370, "conf_acc": 0.516}}
    js = T28.HELPERS + "\n" + "\n".join(T28._grab(app, n) for n in ("OI_COLORS", "pctTxt", "oiHTML")) + f"\nconst O = {json.dumps({**T31.O, 'date': '2026-11-16'})}, F = {json.dumps(fc, ensure_ascii=False)};" + """
const t = L => { const h = oiHTML(O, F, L); return [h.includes('（尚未更新），口'), (h.match(/<span>([^<]*)上漲機率/) || [])[1]]; };
console.log(JSON.stringify([t(), t({ date: '2026-11-16', dates: ['2026-11-13', '2026-11-16'] }), t({ date: '2026-11-18', dates: ['2026-11-16', '2026-11-17', '2026-11-18'] }), t({ date: '2026-12-18', dates: ['2026-11-20', '2026-12-18'] })]));"""
    o = T28._node(js)
    return o is None or o == [[False, "下一交易日"], [False, "下一交易日"], [True, "11/17（11/16 的下一交易日）"], [True, "11/16 的下一交易日"]] or o


def test_all():
    assert check_fut() is True, check_fut()
    a = "O.date < L.date ? '（尚未更新）' : ''"
    assert APP.count(a) == 1 and (T28._node("console.log(1)") is None or check_fut(APP.replace(a, "''")) is not True)
    assert "${ld && F.d[k] < ld ? '（尚未更新）' : ''}" in APP and "futuresHTML(L.futures, L.date)" in APP
    assert "if (x.x.dvl) o.dl.push(`${n} ${x.x.dvl.join(' → ')}`);" in APP and "li(o.dl, t => `最近一次配息比上次少 20% 以上（每單位，元；不是月配的，也比去年同一季少才列）：${t}`)" in APP
    assert "if (NF?.delay && NV?.pm != null) mtCards.at(-1)[3] +=" in STK
    lock = "fixRightEdge: true, lockVisibleTimeRangeOnResize: true"
    for s, n in ((APP, 3), (CMP, 2), (STK, 2)):
        assert s.count("fixRightEdge: true") == s.count(lock) == n == len(re.findall(r"handleScroll: false", s)), n


if __name__ == "__main__":
    test_all()
    print("OK")
