"""第 198 輪測試：配股除權的持股提醒、除權（現金增資）、公司全名與代號加名稱的搜尋。
用法：python3 tests/test_iter198.py"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter122 as T122  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")  # noqa: E731
APP, CMP, EXP = SRC("site/app.js"), SRC("site/compare.js"), SRC("twstock/export.py")


def check_bonus(f=export.hold_bonus):
    D = [date(2026, 7, 9), date(2026, 7, 13), date(2026, 8, 3), date(2026, 12, 24)]
    e = lambda d, t, k, p, r, s=None: {"d": d, "t": t, "k": k, "p": p, "r": r, "a": (None, None, s)}  # noqa: E731
    g = lambda *x, sp=None: f(D, list(x), sp, date(2025, 12, 24))  # noqa: E731
    return ([g(e(date(2026, 7, 10), "權息", "s", 129.0, 114.55, 100)), g(e(date(2026, 8, 3), "權", "s", 18.9, 18.0)), g(e(date(2026, 8, 3), "權息", "s", 47, 44)), g(e(date(2026, 8, 3), "權息", "sc", 100, 90))]
            == [[["2026-07-13", 1.1, 0, 2]], [["2026-08-03", 1.05, 0, 2]], [["2026-08-03", 0, 0, 2]], [["2026-08-03", 0, 0, 3]]]
            and [g(e(date(2026, 8, 3), "權", "c", 100, 90)), g(e(date(2026, 8, 3), "權息", "s", 100, 90, 20)), g(e(date(2025, 12, 1), "權", "s", 100, 90, 100)), g(e(date(2026, 12, 28), "權", "s", 100, 90, 100)),
                 g(e(date(2026, 8, 3), "權", "s", 100, 50, 1000), sp=[60, ["2026-08-03", 2, 2]]), g(e(date(2026, 8, 3), "權", None, 20, 18)), g(e(date(2026, 8, 3), "權息", "sc", 100, 90, 0))] == [[]] * 7)


def check_kind():
    ev = lambda k: [{"d": "2026-12-24", "t": "權", "k": k}]  # noqa: E731
    n = lambda **x: export.nx_latest({"1": [{"d": "2027-01-05", "t": "權", "c": 0, **x}]}, {})["1"][1]  # noqa: E731
    return [export.ex_today(ev(k), [], "2026-12-24") for k in ("c", "s", "sc")] == [["增", 0], ["權", 0], ["權", 0]] and [n(sr=0.1), n(sr=0.1, s=50), n(s=50)] == ["增", "權", "權"]


def check_hold(app=APP):
    o = _node("const esc = String; let store = {}; const localStore = (k, d, v) => v === undefined ? store[k] ?? d : (store[k] = v);\nconst tlFx = () => false;\n" + "\n".join(_grab(app, n) for n in ("fmt", "pfmt", "cutKey", "holdCut", "holdOk", "holdMark", "holdFix")) + """
const L = { cr: { 1: [['2026-07-28', 1.175, 0, 2]], 2: [['2026-07-28', 0, 0, 2]], 3: [['2026-03-02', 0.8, 0, 0], ['2026-07-28', 1.1, 0, 2]], 4: [['2026-03-02', 0.8, 0, 0]] } };
const a = holdCut(L, '1', [1000, 30000]), b = holdCut(L, '1', [1175, 30000]), c = holdCut(L, '1', [1175, 25532]), d = holdCut(L, '1', [1175, 25532]);
console.log(JSON.stringify([a, b, c, d, holdCut(L, '2', [1000, 4000]), holdCut(L, '3', [1000, 4000]), holdCut(L, '4', [1000, 4000]), holdFix(a), holdFix('分割'), (L.cr[5] = [['2026-07-28', 0, 0, 3]], holdCut(L, '5', [1000, 4000])), (L.cr[6] = [['2026-03-02', 0.8, 0, 0], ['2026-07-28', 1.1, 0, 2]], holdMark('6r', '2026-03-02'), holdCut(L, '6', [800, 5000]), holdCut(L, '6', [800, 5000])), holdCut(L, '6', [880, 5000]), holdOk()['6r'], holdCut(L, '6', [880, 4545]), holdOk()['6r']]));""")
    return o is None or o == ["2026/07/28 除權配股，1,000 股約變成 1,175 股。如果 1,000 股、成本 300.00 是除權前的數字，應改為約 1,175 股、成本約 255.32（配股入帳後再改）。",
                              "2026/07/28 除權配股，1,000 股約變成 1,175 股。如果成本 300.00 是除權前的數字，應改為約 255.32。", "", "",
                              "2026/07/28 除權配股，請自行確認股數與成本（配股入帳後再改）。",
                              "2026/03/02 減資；2026/07/28 除權配股，1,000 股約變成 880 股。如果 1,000 股、成本 40.00 是變動前的數字，應改為約 880 股、成本約 45.45（配股入帳後再改）。",
                              "2026/03/02 減資，1,000 股約變成 800 股。如果 1,000 股、成本 40.00 是減資前的數字，應改為約 800 股、成本約 50.00。", "可在自選頁的「持股」修改，或按「已確認」。", "可在自選頁的「持股」修改。",
                              "2026/07/28 除權（可能含配股），請自行確認股數與成本（配股入帳後再改）。", "2026/07/28 除權配股，1,000 股約變成 1,100 股。如果 800 股、成本 50.00 是除權前的數字，應改為約 880 股、成本約 45.45（配股入帳後再改）。",
                              "2026/07/28 除權配股，1,000 股約變成 1,100 股。如果成本 50.00 是除權前的數字，應改為約 45.45。", "2026-07-28q2026-03-02", "", "2026-07-28"]


def check_find(app=APP):
    o = T122.run("""const L = LAT, k = Object.keys(L.stocks)[0]; L.stocks = { 2330: { n: '台積電', i: '半', tv: 9 }, 2603: { n: '長榮', i: '運', tv: 5 }, 2618: { n: '長榮航', i: '運', tv: 6 }, 2891: { n: '中信金', i: '金', tv: 3 } };
L.fn = { 2330: '台灣積體電路製造', 2603: '長榮海運', 2891: '中國信託金控', 9999: '長榮海運二', 2618: '台灣半', 8404: '百和(開曼)' }; L.stocks[8404] = { n: '百和', i: '紡', tv: 1 }; L.stocks[5425] = { n: '台灣半導', i: '半', tv: 2 }; const A = tab();
return ['2330 台積電', '台積電 2330', '233 台積電', '臺灣積體電路', '台灣積體電路製造股份有限公司', '長榮海運', '長榮', '中國信託金融控股股份有限公司', '有限公司', '電路x', '台灣半', '百和股份有限公司(開曼)'].map(A.type);""", app)
    return o is None or o == [["2330"], ["2330"], [], ["2330"], ["2330"], ["2603"], ["2618", "2603"], ["2891"], [], [], ["5425", "2618"], ["8404"]]


def check_names():
    f = export.full_names({"1": {"n": "台灣積體電路製造股份有限公司"}, "2": {"n": "中國信託金融控股股份有限公司"}, "3": {"n": "大同股份有限公司"}, "4": {}, "5": {"n": "甲"}}, {"1": {"n": "台積電"}, "2": {"n": "中信金"}, "3": {"n": "大同"}, "4": {"n": "丁"}})
    return f == {"1": "台灣積體電路製造", "2": "中國信託金控"}


def check_wire():
    return ("App.fnPick(q).filter(([c]) => !list.includes(c)).slice(0, 8).map(([c, s]) => [c, { ...s, fw: 1 }])" in CMP and "ws.every(w => c.toLowerCase() === w || hi(s.n).includes(hi(w)))" in CMP
            and EXP.count("hold_bonus(d_, events.get(code, []), hsp.get(code), w52_start)") == 1 and 'aria-label="台股資金流，今日"' in SRC("site/index.html") and APP.count("/減資|除權/.test(") == 2)


def test_all():
    for f in (check_bonus, check_kind, check_hold, check_find, check_names, check_wire):
        assert f(), f.__name__


def test_contrast():
    for name, f, a, b in [("代號要完全相同", check_find, "c.toLowerCase() === w ||", "c.startsWith(w) ||"), ("沒有全名", check_find, ": F.slice(0, 12)).map(", ": []).map("), ("沒有行情也列", check_find, "=> L.stocks[c] && norm(n)", "=> norm(n)"),
                          ("配股寫成減資", check_hold, "x[3] === 2 ? '除權配股'", "0 ? '除權配股'"), ("沒說入帳後", check_hold, "In = bo ?", "In = 0 ?")]:
        assert APP.count(a) == 1, (name, APP.count(a))
        try:
            ok = f(APP.replace(a, b))
        except Exception:  # noqa: BLE001
            ok = False
        assert not ok, name
    g = dict(vars(export))
    src = _py("hold_bonus")
    for name, a, b in [("休市日沒順延", 'str(d_[bisect_left(d_, e["d"])])', 'str(e["d"])'), ("小比例也列", "(k or r) >= 1 + CUT_MIN", "1"), ("配股 0 也列", " and s != 0", ""), ("現金增資也列", '"s" in (e["k"] or "")', "1")]:
        assert src.count(a) == 1, name
        exec(src.replace(a, b), g)
        assert not check_bonus(g["hold_bonus"]), name


def _py(n):
    s = EXP[EXP.index(f"def {n}("):]
    return s[:s.index("\n\n\n")]


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
