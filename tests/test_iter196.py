"""第 196 輪測試：選股與排行標出獲利不是來自本業、營業虧損、股利高於 EPS；空名單的提示；注意股有市場沒收到時不記成功。
用法：python3 tests/test_iter196.py"""
import json
import sys
from contextlib import redirect_stdout
from datetime import date, datetime
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export  # noqa: E402
from twstock.collectors import alerts, catchup  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402

APP, STK, CMP = ((ROOT / "site" / f).read_text() for f in ("app.js", "stock.js", "compare.js"))
EXP, ALE, CAT = ((ROOT / "twstock" / f).read_text() for f in ("export.py", "collectors/alerts.py", "collectors/catchup.py"))
DATA = ROOT / "site" / "data"


def _py(src, name, base):
    i = src.index(f"def {name}(")
    env = dict(vars(base))
    exec(src[i:].split("\n\n\n")[0], env)
    return env[name]


def check_core(src=EXP):
    f = _py(src, "fin_core", export)
    def g(op, ni, eps, last_op=None):      # 第 4 季累計 = 近 4 季；第 3 季累計決定單季
        return f({(2025, 4): (100, 0, op, ni, eps), (2025, 3): (70, 0, op - (last_op if last_op is not None else 1), 1, 0)})
    return ([g(-5, 9, 1)["nc"], g(0, 9, 1)["nc"], g(4, 8, 1)["nc"], g(4, 7, 1)["nc"], g(-5, -9, -1)["nc"], g(-5, 9, -1)["nc"]] == [1, 1, 2, None, None, None]
            and [g(5, 9, 1, -2)["nq"], g(5, 9, 1, 0)["nq"], g(5, 9, -1, -2)["nq"]] == [1, None, None] and f({}) == f(None) == {"nc": None, "nq": None})


def check_over(src=EXP):
    f = _py(src, "div_over", export)
    fin = lambda e4=2.0, **k: {"q": [[202501 + i, 0.5] for i in range(4)], "e4": e4, **k}
    dv, T = [{"d": "2026-07-01", "t": "息", "c": 2.02}], date(2026, 12, 24)
    return ([f(dv, [], fin(), T), f([{**dv[0], "c": 2.0}], [], fin(), T), f(dv, [], fin(2.5), T), f(dv, [], fin(-1), T), f(dv, [], fin(None), T), f(dv, [], None, T), f([], [], fin(), T)] == [1, None, None, 1, None, None, None]
            and f(dv, [], fin(adj=[[202604, 2]]), T) is None and f([{**dv[0], "o": 4}], [], fin(), T) is None and f([{**dv[0], "c": None}], [], fin(), T) is None
            and [f(dv, [{"d": d, "t": t, "k": k}], fin(), T) for d, t, k in (("2026-05-01", "減", None), ("2026-05-01", "權", "c"), ("2025-12-24", "減", None), ("2025-12-25", "減", None))] == [None, 1, 1, None]
            and f([{**dv[0], "d": "2025-12-24"}], [], fin(), T) is None)


def test_market():
    """全市場：匯出的註記和個股頁的 y4Src、dvOver 逐檔相同。"""
    if not (DATA / "screen.json").exists():
        return
    o = _node("\n".join(_grab(APP, n) for n in ("fmt", "isNum")) + "\n" + "\n".join(_grab(STK, n) for n in ("dvYear", "dvOver", "y4Yi", "y4Src")) + f"""
const rd = p => JSON.parse(require('fs').readFileSync({json.dumps(str(DATA))} + '/' + p + '.json')), S = rd('screen'), App = {{ latest: rd('latest') }}, bad = [], n = [0, 0, 0];
S.codes.forEach((c, i) => {{ const x = rd('stocks/' + c), F = x.fin, t = F?.y4 ? y4Src(F.y4[0], F.e4) : '', nc = t.includes('：獲利來自本業以外') ? 1 : t.includes('：一半以上') ? 2 : null, d = dvOver(x.dv, x.ev, F) ? 1 : null;
  if (nc !== S.nc[i] || nc !== (x.nc ?? null) || d !== S.dyo[i]) bad.push([c, nc, S.nc[i], d, S.dyo[i]]); if (nc) n[0]++; if (d) n[1]++; if (S.nq[i]) n[2]++; }});
console.log(JSON.stringify([bad.slice(0, 5), n.every(v => v > 0)]));""")
    assert o is None or o == [[], True], o


def check_cols(app=APP):
    o = _node("\n".join(_grab(app, n) for n in ("fmt", "sgn", "isNum", "spct", "topTxt")) + "\nconst finQ = () => '202603', finTag = x => '', epsLow = () => 0, C = {\n"
              + "\n".join(x for x in app.splitlines() if x.startswith(("  pe: ['本益比'", "  eq: ['單季EPS'"))) + """\n}, s = t => t.replace(/<[^>]+>/g, '|');
console.log(JSON.stringify([C.pe[2](5, { nc: 1 }), C.pe[2](5, { nc: 2 }), C.pe[2](5, { nc: 1, top: 202603 }), C.pe[2](5, {}), C.eq[2](1, { nq: 1 }), C.eq[2](1, {}), C.dy[2](5, { dyo: 1 }), C.dy[2](5, {})].map(s)));""")
    return ((o is None or o == ["5.00|獲利來自業外|", "5.00|過半來自業外|", "5.00|2026Q3 |占六成以上|", "5.00", "1.00|營業虧損|", "1.00", "5.00%|股利高於EPS|", "5.00%"])
            and app.count("${CORE_NOTE}") == 1 and app.count("markNote(") == 2 and "s.x.nc && !s.x.top) ? CORE_NOTE" in CMP and "（本站季報）。' + CORE_NOTE : '')" in app and "「股利高於EPS」=" in _grab(app, "DY1_NOTE") and "nc: x.nc }" in CMP)


def check_less(app=APP):
    i = app.index("    const less = () => {")
    src = app[i:app.index("    const tags = conds.filter(", i)]
    o = _node(_grab(app, "fmt") + "\nconst esc = s => s, cTxt = c => c.t, pass = (c, x) => !c.f || c.f(x, 0, st), st = { xc: 1 }, X = [1, 2, 3, 4, 5, 6], c = (t, f) => ({ t, f });\nconst go = conds => {\n" + src + """\n return less(); };
console.log(JSON.stringify([go([c('甲', x => x > 5), c('乙', x => x < 4)]), go([c('甲', x => x > 5), c('乙', x => x < 4), c('丙', x => x === 4)]), go([c('甲', x => x > 9)]),
  go([c('甲', x => x > 9), c('乙', null)]), go([c('A', x => x !== 1), c('B', x => x !== 2), c('C', x => x !== 3), c('D', x => x < 4), c('E', x => 1)]), go([c('價', (x, v, s) => x > 5 && !s.xc), { ...c('估值', null), id: 'xc' }])]));""")
    h = "沒有同時符合所有條件的股票。"
    return o is None or o == [h + "拿掉其中一個條件時：「甲」3 檔、「乙」1 檔。", h + "只拿掉一個條件仍然沒有，要拿掉兩個以上。", "沒有符合這個條件的股票。",
                              h + "拿掉其中一個條件時：「甲」6 檔。", h + "拿掉其中一個條件時：「D」3 檔、「A」1 檔、「B」1 檔。", h + "拿掉其中一個條件時：「價」6 檔、「估值」1 檔。"]


def check_alerts(src=ALE):
    f, D, buf = _py(src, "collect_alerts", alerts), date(2026, 12, 28), StringIO()
    row = lambda m, d="2026-12-28", k="notice": {"market": m, "alert_type": k, "announce_date": d}
    def g(rows, day=D):
        wrote = []
        f.__globals__.update(fetch_alerts=lambda: rows, write_alerts=wrote.extend)
        with redirect_stdout(buf):
            try:
                return f(day) if day else f(), len(wrote)
            except FetchError as e:
                return str(e).split("，")[0], len(wrote)
    ok = [row("TWSE"), row("TPEx")]
    return [g(ok), g(ok[1:]), g(ok[:1]), g([]), g(ok[1:] + [row("TWSE", "2026-12-24"), row("TWSE", k="disposal")]), g([], None)] == [
        (2, 2), ("上市注意股沒有 12/28 的資料", 1), ("上櫃注意股沒有 12/28 的資料", 1), ("上市、上櫃注意股沒有 12/28 的資料", 0), ("上市注意股沒有 12/28 的資料", 3), (0, 0)]


def check_plan(src=CAT):
    f, got = _py(src, "execute_plan", catchup), []
    D = date(2026, 12, 28)
    def g(day, by, wrote):
        got.clear()
        plan = {"by_date": by, "futures": None, "futures_oi": None, "tpex_months": [], "alerts": True, "events": None, "revenue": [], "financials": None, **({"alert_day": day} if day else {})}
        def al(*a):
            got.append(a)
            if a:
                raise FetchError("沒收到")
        f.__globals__.update(collect_for_date=lambda d, k: ({x: wrote for x in k}, {}), collect_alerts=al, collect_newlisting=lambda *a: None)
        with redirect_stdout(StringIO()), mock.patch.object(catchup, "db"):
            _, err, und = f(plan, datetime(2026, 12, 28, 21), True)
        return got[:], "alerts" in err, "alerts" in und
    P = [(D, ("pe.TWSE",))]                                   # 行情已有，只補別的
    return ([g(D, P, 5), g(D, [(D, ("prices.TWSE", "prices.TPEx"))], 0), g(None, P, 5)] == [([(D,)], True, False), ([()], False, True), ([()], False, True)]
            and 'if plan["alerts"] and need_after == settled:' in src)


def check_date(src=CAT):
    f, D = _py(src, "plan_for_date", catchup), date(2026, 12, 28)
    return [f(d, datetime(2026, 12, 28, h), c).get("alert_day") for d, h, c in ((D, 19, False), (D, 18, False), (D, 21, True), (date(2026, 12, 24), 21, False))] == [D, None, None, None]


def check_note(app=APP):
    o = _node("const DY1_NOTE = 'A', CORE_NOTE = 'B';\n" + _grab(app, "markNote") + """
console.log(JSON.stringify([[{}], [{ dyo: 1 }], [{ dy1: 1 }, { nc: 2 }], [{ nc: 1, top: 202603 }]].map(x => markNote(x).replace(/<[^>]+>/g, ''))));""")
    return o is None or o == ["", "A", "AB", ""]


def test_all():
    for f in (check_core, check_over, check_cols, check_less, check_alerts, check_plan, check_date, check_note):
        assert f(), f.__name__


def test_contrast():
    for name, f, src, a, b in [("EPS 虧損也寫", check_core, EXP, "and (e4 is None or e4 > 0)", ""), ("兩倍門檻", check_core, EXP, "y4[2] >= y4[1] * 2", "y4[2] >= y4[1]"), ("只比全年", check_over, EXP, 'max(sum(q), fin["e4"])', "sum(q)"),
                               ("占六成時重複寫", check_cols, APP, "(x.top ? `", "(x.top && !x.nc ? `"), ("只看單獨檔數", check_less, APP, "conds.every(k => k === c || !k.f || k.f(x, st[k.id], s))", "pass(c, x)"),
                               ("沒收到仍記成功", check_alerts, ALE, "    if miss:\n", "    if False:\n"), ("臨時休市也判沒收到", check_plan, CAT, "        day = None\n", "        pass\n")]:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_market()
    test_contrast()
    print("OK")
