"""第 217 輪測試：處置已結束的說法（R1239）、已知有新資料時一定核對（R1240）。不連網、不連資料庫。
執行：python3 tests/test_iter217.py"""
import json
from pathlib import Path

import test_iter52 as T

APP = (Path(__file__).resolve().parent.parent / "site" / "app.js").read_text(encoding="utf-8")


def _run(js):
    o = T._node(js)
    return json.loads(o) if isinstance(o, str) and o != "ERR" else o


def check_dsp(app=APP):
    """資料日 12/24、下一個交易日 12/28。依序：迄日當天晚上、隔天早上、還有下一段、還沒到迄日、即將處置；都用台灣日期。"""
    o = _run("\n".join(T._grab(app, n) for n in ("md", "alertBadge", "twParts")) + """
const App = { latest: { date: '2026-12-24', nd: '2026-12-28' }, dspOver: e => twParts(App.now()).date > e }, at = t => { App.now = () => new Date(t); }, o = [];
at('2026-12-24T15:59:00Z'); o.push(dspTxt('2026-12-18', '2026-12-24', '2026-12-24'));
at('2026-12-24T16:01:00Z'); o.push(dspTxt('2026-12-18', '2026-12-24', '2026-12-24'), dspTxt('2026-12-18', '2026-12-24', '2026-12-30'), dspTxt('2026-12-18', '2026-12-28', '2026-12-28'), dspTxt('2026-12-28', '2027-01-04', '2027-01-04'));
console.log(JSON.stringify(o));""")
    if "App.dspOver = e => twParts(App.now()).date > e;" not in app or "${App.dspOver?.(d[1]) ? '（已結束）' : " not in app:
        return False
    return o is None or o == ["處置中（至 12/24，最後一天）", "處置已結束（至 12/24）", "處置已結束（至 12/24）", "處置中（至 12/28）", "即將處置（12/28 起）"]


def check_new(app=APP):
    """沒有 Last-Modified、10 秒前才讀過總表：不知道有新資料 → 略過；已經知道 → 重讀並丟出 stale 2。"""
    o = _run(T._grab(app, "newKey") + "\n" + T._grab(app, "checkNew") + """
let n = 0, off = 0; const getJSON = async () => { n++; if (off) throw 0; return { date: 'd', updated_at: 2 }; }, renderStatus = () => {}, $ = () => ({ value: '' }), reloadKeep = () => false;
const App = { latest: { date: 'd', updated_at: 1 }, readAt: Date.now() - 10000, nav: 1 }; App.key = newKey(App.latest);
(async () => { const o = []; for (const v of [null, 'd']) { App.newDate = v; o.push(await checkNew('data/stocks/1.json', { d: ['d'] }, null, 1).then(() => 'ok', e => e.stale)); } off = 1; o.push(await checkNew('data/stocks/1.json', { d: ['d'] }, null, 1).then(() => 'ok', e => e.stale)); console.log(JSON.stringify([...o, n])); })();""")
    return o is None or o == ["ok", 2, 2, 2]


def test_all():
    for f in (check_dsp, check_new):
        assert f(), f.__name__


def test_contrast():
    for f, a, b in ((check_dsp, "App.dspOver = e => twParts(App.now()).date > e", "App.dspOver = e => twParts(App.now()).date >= e"), (check_dsp, ": App.dspOver?.(e) ?", ": e === end && App.dspOver?.(e) ?"), (check_new, "!App.newDate && Date.now()", "Date.now()")):
        assert APP.count(a) == 1, a
        assert T._node("console.log(1)") is None or not f(APP.replace(a, b)), a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
