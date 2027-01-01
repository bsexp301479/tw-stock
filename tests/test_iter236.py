"""第 236 輪測試：這次收到的營收（R1298～R1300）、一年位置上限（R1301）、平均成本存回的限制（R1302）。執行：python3 tests/test_iter236.py"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import test_iter28 as T28  # noqa: E402
from twstock import export  # noqa: E402

APP, TL = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "tools.js"))


def check_rvn(f=export.revenue_new):
    R, d = [[2026, 11, 1, 1, 5.0], [2026, 12, 1, 1, 35.9]], date(2027, 1, 8)
    return ([f(R, {(2026, 12): x}, d) for x in (date(2027, 1, 7), d, date(2027, 1, 10))] == [{}, {"rvn": [202612, 35.9]}, {"rvn": [202612, 35.9]}]
            and f(R, {(2026, 11): d}, d) == {} == f([], {}, d) == f(R, {}, d))


def check_pos(f=export.pos_show):
    return [f([100, 2.6, 3.59], 3.58), f([100, 2.6, 3.59], 3.59), f([40, 1, 2], 1.5), f(None, 1), f([100, 1, 2], None)] == [99, 100, 40, None, 100]


def check_note(app=APP):
    o = T28._node("""const fmt = n => String(n), isNum = v => typeof v === 'number', revMonth = () => '202611', mon = k => k + ' 月';
let X; const screenRows = () => X;\n""" + T28._grab(app, "revNote") + """
const r = (rm, tv = 1) => ({ rm, ry: 5, tv });
console.log(JSON.stringify([[r(202612), r(202612), r(202612, 0), r(202611)], [r(202611)], [r(202610), r(202611)]].map(x => { X = x; return revNote(() => true, 0.5).replace(/<[^>]+>/g, '').split('「基期低」')[0]; })));""")
    return o is None or o == ["其中 2 檔已公布較新的 202612 月，和其他股票的 202611 月 排在一起，月份標在數字下方。", "", "另有 1 檔的最新營收早於 202611 月，未列入排行（選股的營收條件仍包含）。"] or o


def test_all():
    assert check_rvn() and check_pos()
    assert check_note() is True, check_note()
    assert "s.rvn).length)]" in APP and "ev.length || rv.length ?" in APP and "['#/rank/screen?rvn=1'," in APP and "{ id: 'rvn', g: '基本面', label: '這次收到營收'" in APP
    assert "I && I.code && B.N < 1e12) ? '' : !tlAcOk(I.code) ?" in TL and "st.h === tlDec(BigInt(p), 2) + '|' + q" in TL


if __name__ == "__main__":
    test_all()
    print("OK")
