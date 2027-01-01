"""第 194 輪測試：注意股還沒公告不寫 0 檔、上市處置隔天才收到、法說會場次還會增加、融資一年位置、類股資金全列、
選股與 ETF 的借券／當沖資料日、換月與結算不是今天時的寫法。用法：python3 tests/test_iter194.py"""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter133 as T133  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export  # noqa: E402

APP, EXP = (ROOT / "site" / "app.js").read_text(), (ROOT / "twstock" / "export.py").read_text()
D = [date(2026, 12, 22), date(2026, 12, 23), date(2026, 12, 24)]
line = lambda src, head: next(x for x in src.splitlines() if x.startswith(head))


def _fn(src, name, **ns):
    i = src.index(f"def {name}(")
    j = min(k for k in (src.find("\ndef ", i + 1), src.find("\n# ───", i + 1), len(src)) if k > 0)
    env = {**vars(export), **ns}
    exec(src[i:j], env)
    return env[name]


def check_late(src=EXP):
    f, at, m = _fn(src, "alert_late"), datetime(2026, 12, 24, 18, 0), ("TWSE", "TPEx")
    tz = datetime.fromisoformat("2026-12-24T18:00:00+08:00")
    return (f({}, m, at, D) == {"m": ["TWSE", "TPEx"], "d": "2026-12-23"} and f({"TPEx": 3}, m, tz, D) == {"m": ["TWSE"], "d": "2026-12-23"}
            and f({"TWSE": 1, "TPEx": 3}, m, at, D) is None and f({}, m, datetime(2026, 12, 24, 19, 0), D) is None
            and f({}, m, datetime(2026, 12, 25, 1, 0), D) is None and f({}, m, None, D)["m"] == ["TWSE", "TPEx"] and f({}, m, at, D[:1]) is None)


def check_late_wire(src=EXP):
    """接近處置：還沒公告的市場算到前一個交易日，另一個市場照舊。"""
    a = src.index("    if late := alert_late(")
    seg = src[a:src.index("    sx, sx_off, sx_site", a)]
    days = [date(2026, 11, 20) + timedelta(i) for i in range(35)]
    one = ({1}, False)
    notes = {"1": {days[-2]: one, days[-3]: one}, "2": {days[-1]: one, days[-2]: one}, "3": {days[-2]: one, days[-3]: one}}
    latest = {"alerts": {"n": [["2", "x"]], "w": export.alert_watch(notes, days, set())}}
    before = [x[0] for x in latest["alerts"]["w"]]
    import textwrap
    exec(textwrap.dedent(seg), {**vars(export), "alert_late": _fn(src, "alert_late"), "latest": latest, "alerts": {}, "watch_notes": notes, "watch_days": days, "state": {"alerts_at": datetime(2026, 12, 24, 17, 0)},
                                "stocks": {"1": {"market": "TWSE"}, "2": {"market": "TPEx"}, "3": {"market": "TPEx"}}})
    return before == ["2"] and latest["alerts"]["late"] == {"m": ["TWSE"], "d": str(days[-2])} and [x[0] for x in latest["alerts"]["w"]] == ["1", "2"]


def check_year(src=EXP):
    f = _fn(src, "margin_year")
    off = {D[0]: (100, 10000), D[1]: (100, 10000), D[2]: (100, 20000)}
    lots = {(False, "A"): {D[0]: 60, D[1]: 60, D[2]: 60}, (True, "A"): {D[0]: 40, D[1]: 40, D[2]: 40}}
    px = {(False, "A"): [(date(2026, 1, 2), 100), (D[1], None), (D[2], 300)], (True, "A"): [(D[0], 100), (D[2], 200)]}
    o = f(off, lots, px)          # 100%、100%（當天沒收盤用前一次）、130%
    lack = f(off, {(False, "A"): lots[False, "A"]}, px)
    part = f(off, {**lots, (True, "A"): {D[1]: 40, D[2]: 40}}, px)
    return (o == {"n": 3, "f": "2026-12-22", "amt": {"p": 100.0, "lo": 0.1, "hi": 0.2}, "mr": {"p": 100.0, "lo": 100.0, "hi": 130.0}}
            and "mr" not in lack and part["mr"]["p"] == 100.0 and part["mr"]["lo"] == 100.0)


def test_same_ratio():
    """逐檔往前補的維持率和 maint_ratio 逐日算的相同（用匯出結果核對）。"""
    p = ROOT / "site" / "data" / "latest.json"
    M = json.loads(p.read_text()).get("margin") if p.exists() else None
    for x in (M or {}).values():
        if x.get("yr") and x["mr"] is not None:
            y = x["yr"]
            assert y["mr"]["lo"] <= x["mr"] <= y["mr"]["hi"] and y["amt"]["lo"] <= x["amt"] <= y["amt"]["hi"]
            assert (y["mr"]["p"] == 100) == (x["mr"] == y["mr"]["hi"])



def check_board(app=APP):
    js = "const fmt = String, md = d => d.slice(5).replace('-', '/'), esc = x => x; const App = {}; let L;\n" + _grab(app, "alertBoard") + "\n" + _grab(app, "watchGrp") + """
const base = { date: '2026-12-24', nd: '2026-12-28', stocks: { 1: { n: '甲', m: 'TWSE' }, 2: { n: '乙', m: 'TPEx' } } }, f = A => { const h = alertBoard({ ...base, alerts: { d: [], n: [], w: [], ...A } }), t = h.replace(/<[^>]+>/g, '');
  return [t.match(/即將處置 [\\s\\S]*?今日注意 [^\\s]*/)[0], /上市已達條件的/.test(t), (t.match(/今日注意\\S*（通常晚上才公告）\\S+ \\S+/) || [''])[0], /隔天才收得到，這裡通常只有上櫃/.test(t)]; };
console.log(JSON.stringify([f({}), f({ late: { m: ['TWSE', 'TPEx'], d: '2026-12-23' } }), f({ n: [['2', 'x']], w: [['1', 1, 'y']], late: { m: ['TWSE'], d: '2026-12-23' } }), f({ w: [['2', 1, 'y'], ['1', 0, 'y']] }), f({ w: [['1', 1, 'y']] })]));"""
    o = _node(js)
    if o is None:
        return True
    return ([x[0].split("今日注意 ")[1] for x in o] == ["0", "尚未收到", "1（上市尚未收到）", "0", "0"] and all("即將處置 0（上市隔天才收到）" in x[0] and x[3] for x in o)
            and [x[1] for x in o] == [False, False, False, False, True] and o[0][2] == "" and "接近處置先算到 12/23" in o[1][2] and "接近處置的上市部分先算到 12/23" in o[2][2])


def check_margin(app=APP):
    fn = _grab(app, "marginCard")
    a = line(fn, "  const yr = ") + "\n" + line(fn, "  const mr = ")
    o = _node("const s2 = t => `|${t}`, fmt = (n, d) => n.toFixed(d);\n" + a + "\nconsole.log(JSON.stringify([mr({ mr: 154.46, mr0: 151.7, yr: { mr: { p: 5, lo: 140.42, hi: 210.4 } } }), mr({ mr: 1, mr0: null }), yr({ p: 100, lo: 3389, hi: 6533.3 }), mr({ mr: null, yr: {} })]));")
    return o is None or o == ["<b>154.5%</b>|前日 151.7%|一年位置 5.0%|140.4～210.4", "<b>1.0%</b>|前日 --", "|一年最高|3389～6533", "資料不足"]


def check_text(app=APP):
    return ("（約當大台 = 大台 + 小台 ÷ 4 + 微台 ÷ 20）" in app and "場次通常還會增加不少" in app and "之後可能新增、取消或改期" in app
            and "sorted.filter(g => g.v > 0);" in app and "sorted.filter(g => g.v < 0).reverse();" in app and "App.flowAll ? sorted.length : 5" in app and "`（${sgn(x.sp)}%）`" in app)


def check_day(app=APP):
    ln = line(app, "  const st = !S ?")
    ln2 = next(x for x in app.splitlines() if x.startswith("    : `<span class=\"nw\">${md(S.d)}（週${wd}）結算</span>${F.d["))
    roll = app[app.index("`<i class=\"al al-r\">${dayOf("):]
    roll = roll[:roll.index("</i>`") + 5]
    o = _node("const md = d => d.slice(5).replace('-', '/'); let now; const dayOf = d => d === now ? '今天' : md(d), wd = '三', S = { n: 0, d: '2026-12-16' }, F = { d: ['2026-12-17'] }, k = 0; const f = n => { now = n;\n" + ln + "\n" + ln2 + f"\n return [st, {roll}].map(x => x.replace(/<[^>]+>/g, '')); }};\nconsole.log(JSON.stringify([...f('2026-12-16'), ...f('2026-12-17')]));")
    return o is None or o == ["今天結算（12/16，週三）", "12/17 換月", "12/16（週三）結算", "今天換月"]


def check_scr(app=APP):
    a, lag = app.index("    ...lag.flatMap("), line(app, "  const lag = [['借券'")
    seg = app[a:app.index(".join('');", a)]
    o = _node("const L = {}, md = d => d.slice(5).replace('-', '/'), f = S => {\n" + lag + "\n return [\n" + seg + ".map(x => x.replace(/<[^>]+>/g, '')); };\nconsole.log(JSON.stringify([f({ d: '2026-12-24', sd: { TWSE: '2026-12-23', TPEx: '2026-12-23' }, dtd: { TWSE: ['2026-12-24', 1], TPEx: ['2026-12-23', 1] } }), f({ d: '2026-12-24' })]));")
    return o is None or o == [["借券尚未更新：借券條件與欄位為 12/23 的資料", "上櫃當沖尚未更新：上櫃當沖條件與欄位為 12/23 的資料"], []]


def check_etf(app=APP):
    o = T133._etf("""const h = () => (view.innerHTML.match(/<h2>ETF<\\/h2><span[^>]*>([^<]*)/) || [])[1]; App.latest.etfs.dates = { TWSE: '2026-12-24', TPEx: '2026-12-24' }; renderEtf(); out.push(h());
      App.latest.margin = { TWSE: { d: '2026-12-24' }, TPEx: { d: '2026-12-23' } }; App.latest.sbl_etf = { TWSE: { d: '2026-12-23' } }; renderEtf(); out.push(h());""", app)
    return o is None or [x.count("融資融券") + x.count("借券") for x in o] == [0, 2] and "上櫃融資融券 " in o[1] and "上市借券 " in o[1]


CHECKS = (check_late, check_late_wire, check_year, check_board, check_margin, check_text, check_day, check_scr, check_etf)


def test_all():
    for f in CHECKS:
        assert f(), f.__name__


def test_contrast():
    for name, f, src, a, b in [("不看收集時間", check_late, EXP, "if len(days) < 2 or at and at.replace(tzinfo=None) >= settled:", "if len(days) < 2:"), ("不看有沒有公告", check_late, EXP, "if not boards.get(m)]", "]"),
                               ("沒有退一天", check_late_wire, EXP, "alert_watch(watch_notes, watch_days[:-1],", "alert_watch(watch_notes, watch_days,"), ("沒往前補", check_year, EXP, "last, i = ser[i][1] if ser[i][1] is not None else last, i + 1", "last, i = ser[i][1], i + 1"),
                               ("寫 0", check_board, APP, "今日注意 ${lt?.m.length > 1 ? lm : ", "今日注意 ${"), ("上櫃也寫", check_board, APP, "x[1] && S[x[0]]?.m === 'TWSE'", "x[1]"), ("沒有位置", check_margin, APP, "${yr(x.yr?.mr)}", ""),
                               ("結算照寫今天", check_day, APP, "dayOf(S.d) === '今天' ?", "true ?"), ("換月照寫今天", check_day, APP, "dayOf(F.d[k]) === '今天' ?", "true ?"),
                               ("選股沒提示", check_scr, APP, "filter(d => d < S.d))].map(d => { const m", "filter(d => false))].map(d => { const m"), ("ETF 沒寫", check_etf, APP, "x?.[m]?.d < d", "false")]:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            bad = f(src.replace(a, b))
        except (TypeError, AssertionError, ValueError):
            bad = False
        assert not bad, name


if __name__ == "__main__":
    test_all()
    test_same_ratio()
    test_contrast()
    print("OK")
