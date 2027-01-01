"""第 205 輪測試：停發股利的持股、跨年後的停發提示、股利分年度、換頁時檢查新資料、不能儲存的說明。
用法：python3 tests/test_iter205.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, STK = (Path(ROOT, p).read_text(encoding="utf-8") for p in ("site/app.js", "site/stock.js"))
BASE = "const App = { latest: {} };\n" + "\n".join(_grab(APP, n) for n in ("fmt", "md", "esc")) + "\n" + "\n".join(_grab(STK, n) for n in ("dfmt",)) + "\nconst noteHTML = (a, b) => a + '|' + b, dvBad = new Set();\n"


def check_hold(app=APP):
    """停發：近一年沒有現金、前兩個年度有 → 另列；只剩更早的、現在仍有發的、沒讀過歷年的不列。各年度金額相加等於合計。"""
    o = _node(BASE + re.search(r"^const dvYear = .*$", STK, re.M).group(0) + "\n" + _grab(app, "holdDv") + "\n" + _grab(app, "holdDvHTML") + """
const D = (d, c, t = '息') => ({ d, c, t }), V = o => { App.stockCache = o; return { s: { rows: Object.keys(o).map(c => ({ c, h: [1000, 1], v: 100n, T: 100n, x: { n: c } })) }, e: { rows: [] }, all: {} }; };
const F = { 甲: { dv: [], dvy: { y: [[2024, 1, 0, 1], [2025, 3, 0, 1]] } }, 乙: { dv: [D('2026-08-01', 0, '權')], dvy: { y: [[2024, 3, 0, 1], [2025, 0.4, 0, 1], [2026, 0, 50, 1]] } }, 丙: { dv: [], dvy: { y: [[2025, null, null, 1, 2]] } }, 丁: { dv: [], dvy: { y: [[2023, 2, 0, 1]] } },
  戊: { dv: [D('2025-12-31', 2), D('2026-06-01', 1.5)], dvy: { y: [[2025, 2, 0, 1], [2026, 1.5, 0, 1]] } }, 己: { dv: [] } };
const run = d => { App.latest.date = d; const v = V(F), r = holdDv(v), h = holdDvHTML(v).replace(/<[^>]*>/g, ''); return [r.no, r.low.concat(r.low2), String(r.sum), String(r.cy), (h.match(/依除息日：.*?(以後）|全年 [0-9,]+ 元)/) || [''])[0], h.includes('也可能是今年比較晚除息（括號是最近一次的年度與每股合計）：甲（2025 年 3 元）')]; };
console.log(JSON.stringify([run('2026-12-24'), run('2027-01-04'), run('2026-12-31')]));""")
    if o is None:
        return True
    no = ["甲（2025 年 3 元）", "乙（2025 年 0.4 元）", "丙（2025 年）"]
    return o == [[no, ["戊 2 → 1.5"], "3500", "1500", "依除息日：2026 年 1,500 元（到 12/24）、2025 年 2,000 元（只含 12/25 以後）", True],
                 [no, ["戊 2 → 1.5"], "1500", "0", "依除息日：2027 年 0 元（到 01/04）、2026 年全年 1,500 元", True], [no, ["戊 2 → 1.5"], "1500", "1500", "", True]] or o


def check_stop(stk=STK):
    o = _node(BASE + _grab(stk, "dvyHTML") + """
const go = (d, ...y) => { App.latest.date = d; return (dvyHTML({ f: '2021-01-01', y: y.map(a => [a, 1, 0, 1]) }).match(/val-note">(.*?)<\\/div>/) || [, ''])[1]; }, Y = [2021, 2022, 2023, 2024, 2025];
console.log(JSON.stringify([go('2026-12-24', ...Y), go('2027-01-04', ...Y), go('2028-01-04', ...Y), go('2027-06-01', ...Y, 2027), go('2027-01-04', 2021, 2025), go('2027-01-04', 2021, 2024, 2025), go('2027-01-04', ...Y, 2026)]));""")
    return o is None or o == ["2021～2025 每年都有現金股利（5 年），2026 年到 12/24 還沒有", "2026 年沒有現金股利，之前 2021～2025 每年都有（5 年），2027 年到 01/04 還沒有", "", "", "", "2026 年沒有現金股利，之前 2024～2025 每年都有（2 年），2027 年到 01/04 還沒有",
                              "2021～2026 每年都有現金股利（6 年），2027 年到 01/04 還沒有"] or o


def check_recheck(app=APP):
    m = re.search(r"addEventListener\('hashchange', (\(\) => \{ if .*?recheckLatest\(\); \})\)", app)
    o = _node("let n = 0, T = 0; const recheckLatest = () => { n++; App.checkedAt = T; }, App = { readAt: 1 }; Date.now = () => T; const f = " + m.group(1) + ";\nconst r = [1e6, 18e5 + 1, 18e5 + 2, 2e6, 36e5 + 2, 36e5 + 3].map(t => { T = t; f(); return n; }); console.log(JSON.stringify(r));")
    return o is None or o == [0, 0, 1, 1, 1, 2] or o


OK9, NO9 = "存在這個瀏覽器裡，。當日行情", "這個瀏覽器無法儲存。當日行情"


def check_store(app=APP):
    o = _node("let ok = true, S = {}; const localStorage = { getItem: k => S[k] ?? null, setItem: (k, v) => { if (!ok) throw 1; S[k] = v; } }, App = { watch: new Set(['2330']) }, syncWatch = () => {}, undoWatch = syncWatch, E = { textContent: '存在這個瀏覽器裡，換裝置不會同步。當日行情' }; globalThis.document = { getElementById: () => E }; let watchRaw = null;\n"
              + _grab(app, "localStore") + "\n" + _grab(app, "saveWatch") + "\n" + re.search(r"^App\.saveTxt = .*$", app, re.M).group(0) + "\nconst r = []; const go = v => { ok = v; App.watch.add(String(r.length)); saveWatch(); r.push(App.noStore, E.textContent.slice(0, 9) + E.textContent.slice(-5)); }; [true, false, false, true].forEach(go); console.log(JSON.stringify(r));")
    return (o is None or o == [False, OK9, True, NO9, True, NO9, False, OK9]) and '<span id="wSave" class="muted small">${App.saveTxt?.()' in app and "catch (e) { App.checkedAt -= 174e4; return; }" in app


def test_all():
    for f in (check_hold, check_stop, check_recheck, check_store):
        r = f()
        assert r is True, (f.__name__, r)


def test_contrast():
    for name, f, s, a, b in [("停發的仍列比去年少", check_hold, APP, "if (z) return o.no.push(", "if (z) o.no.push("), ("更早的也列", check_hold, APP, "r[0] >= y - 2 && ", ""), ("只有配股也算有發", check_hold, APP, ".y.some(r => r.t !== '權') && d.dvy", ".y.length && d.dvy"),
                             ("年度算錯", check_hold, APP, "if (+r.d.slice(0, 4) === y) o.cy += a", "if (+r.d.slice(0, 4) === y - 1) o.cy += a"), ("日期多一天", check_hold, APP, "- 364 * 864e5", "- 365 * 864e5"),
                             ("跨年後消失", check_stop, STK, "n <= 1 ? s > 1", "n <= 1 ? s > 99"), ("有發也寫停發", check_stop, STK, "!n && j >= 0", "j >= 0"), ("每次都查", check_recheck, APP, "(App.checkedAt || App.readAt) > 18e5", "(App.checkedAt || App.readAt) > 0"),
                             ("沒發現存不進去", check_store, APP, "App.noStore = watchRaw !== v", "App.noStore = false"), ("說明沒跟著改", check_store, APP, "if (e) e.textContent = e", "if (0) e.textContent = e")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert f(s.replace(a, b)) is not True, name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
