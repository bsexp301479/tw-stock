"""第 210 輪測試：ETF 當天無成交的合計說明、連續移除逐檔復原、其他分頁改手續費、事件卡持股在前、河流圖日期、比較頁一年位置。
用法：python3 tests/test_iter210.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, STK, CMP = (Path(ROOT, "site", p).read_text(encoding="utf-8") for p in ("app.js", "stock.js", "compare.js"))


def _line(src, a):
    i = src.index(a)
    return src[i:src.index("\n", i)]


def check_sum(app=APP):
    i = app.index("const holdSum = ")
    j = app.index("const holdLine = ")
    o = _node("const cls = () => '', md = () => '', holdY = String, holdP = () => 'p', tlY = String;\n" + app[i:app.index("\nconst holdView", i)] + "\n" + _grab(app, "holdAll") + "\n" + _grab(app, "holdLine") + """
const row = (v, fx, h = [1, 1]) => ({ h, fx, v: v == null ? undefined : BigInt(v), u: 1n, T: 1n, d: 1n }), V = a => ({ s: { sum: holdSum([]) }, e: { sum: holdSum(a) }, all: holdSum(a), x: 0 });
const strip = h => h.replace(/<br>/g, '|').replace(/<[^>]+>/g, ''), T = a => [strip(holdAll(V(a))), strip(holdLine(holdSum(a), {})), holdSum(a).no];
console.log(JSON.stringify([T([row(5), row(null), row(null)]), T([row(null)]), T([row(null, true)]), T([row(5), row(null, false, null)]), T([row(null), row(null, true)])]));""")
    if o is None:
        return True
    if o == "ERR":
        return o
    a, b, c, d, e = o
    s = "檔 ETF 當天無成交、沒有收盤價，不在合計內"
    return (a[0].endswith("|另有 2 " + s) and "另有 2 檔 ETF 當天無成交，不在合計內" in a[1] and a[2] == 2 and b[0] == "另有 1 " + s and b[1].startswith("ETF 持股 1 檔當天無成交、沒有收盤價，不列合計")
            and c[2] == 0 and "無成交" not in c[0] + c[1] and d[2] == 0 and "無成交、沒有" not in d[0] and e[0] == "另有外幣 ETF 1 檔，不在合計內|另有 1 " + s and "；" in e[1]) or o


def check_undo(app=APP):
    """連按三檔「✕」後逐檔復原，名單、順序與持股都和原本相同；中途用別的方式加回的那一檔跳過；離開自選頁後重新開始。"""
    a = app.index("function undoWatch() {")
    o = _node("""let store = {}; const localStore = (k, v) => v === undefined ? store[k] : v, App = {}, renderWatch = () => {}, holdOk = () => ({}), cutKey = c => c, holdSwap = () => {}, holdMark = () => {};
let H = {}; const holdLoad = () => ({ ...H }), holdSave = x => { H = { ...x }; };
const saveWatch = () => undoWatch();
""" + app[a:app.index("\nfunction saveWatch", a)] + "\n" + _grab(app, "onRowClick") + """
const ev = (u, r) => ({ target: { closest: s => s === '[data-unwatch]' ? u && { dataset: { unwatch: u } } : s === '#watchUndo' ? r : null }, stopImmediatePropagation() {} });
const rm = c => onRowClick(ev(c)), un = () => onRowClick(ev(null, {})), snap = () => [[...App.watch].join(''), Object.keys(H).sort().join(''), App.watchUndo && App.holdUndo[0], (App.undoMore || []).length];
const init = () => { App.watch = new Set('ABCDE'); H = { A: [1, 1], B: [2, 2], D: [4, 4] }; App.watchUndo = App.undoMore = null; }, out = [];
init(); rm('A'); rm('B'); rm('C'); out.push(snap()); un(); out.push(snap()); un(); out.push(snap()); un(); out.push(snap()); un(); out.push(snap());
init(); rm('A'); rm('B'); rm('C'); App.watch.add('B'); saveWatch(); un(); out.push(snap()); un(); out.push(snap());
init(); rm('A'); App.watchUndo = null; rm('B'); un(); out.push(snap());
init(); rm('A'); rm('C'); App.watch.add('A'); rm('A'); out.push(snap()); un(); un(); out.push(snap());
console.log(JSON.stringify(out));""")
    return o is None or o == [["DE", "D", "C", 2], ["CDE", "D", "B", 1], ["BCDE", "BD", "A", 0], ["ABCDE", "ABD", None, 0], ["ABCDE", "ABD", None, 0],
                              ["CDEB", "D", "A", 0], ["ACDEB", "AD", None, 0], ["BCDE", "BD", None, 0], ["BDE", "BD", "A", 1], ["BCDEA", "BD", None, 0]] or o


def check_text(app=APP):
    return "['tw.watch', 'tw.hold', 'tw.fee'].includes(e.key)) watchChanged();" in app and "evN = evS(ev.filter(x => evNew(x[1]))), mnD = " in app and "evM = evS(ev.filter(mnD)), evO = evS(" in app and app.count("evH[c] ? '<i class=\"pill\"") == 1


def check_order(app=APP):
    m = re.search(r"evS = (a => .*?),   // 第 210 輪", app)
    o = _node(f"const evH = {{ C: [1, 1], A: [1, 1] }}, evS = {m[1]}; console.log(JSON.stringify(evS([['B'], ['C'], ['D'], ['A']]).map(x => x[0])));")
    return o is None or o == ["C", "A", "B", "D"] or o


def check_band(stk=STK):
    j = stk.index("  const li = P.d.reduce(")
    body = stk[j:stk.index(", V = (data", j)]
    t = re.search(r"`(\$\{md\(P\.d\[li\] \|\| f\.date\)[^}]*\} 收盤 [^\n]*?) ≈ ", stk)[1]
    o = _node("const md = d => d, pfmt = String, run = (P, f) => { " + body + "; return `" + t + "`; };\nconst P = { d: ['1', '2', '3'], c: [10, 20, 30] };\n"
              "console.log(JSON.stringify([run(P, { date: '3' }), run(P, { date: '2' }), run({ ...P, c: [10, 20, null] }, { date: '3' })]));")
    return o is None or o == ["3 收盤 30 元", "2 收盤 20 元", "2 收盤 20 元（3 無成交）"] or o


def check_cmp(cmp=CMP):
    m = re.search(r"const vp = (.*);\n", cmp)
    o = _node("const fmt = (n, d) => n.toFixed(d), s2 = (t, tip) => t + '|' + tip, vp = " + m[1] + """;
const x = (v, V) => ({ fund: { pe: v }, val: V && { pe: V } }); console.log(JSON.stringify([vp(x(20, [64, 10, 30]), 'pe'), vp(x(10, [1, 10, 30]), 'pe'), vp(x(30, [100, 10, 30]), 'pe'), vp(x(null, [5, 1, 2]), 'pe'), vp(x(5), 'pe'), vp(x(20, [64, 10, 30]), 'pb')]));""")
    return o is None or o == ["位置 64%|近一年 10.00～30.00", "一年最低|近一年 10.00～30.00", "一年最高|近一年 10.00～30.00", "", "", ""] or o


def test_all():
    for f in (check_sum, check_undo, check_text, check_order, check_band, check_cmp):
        assert f() is True, (f.__name__, f())
    assert "data.band.pe.n} 天有可用的本益比" in STK


def test_contrast():
    for f, s, a, b in [(check_sum, APP, "no: S.no, ", ""), (check_sum, APP, "x.h && x.v == null && !x.fx", "x.v == null"), (check_undo, APP, "App.undoMore = App.watchUndo ? [", "App.undoMore = false ? ["),
                       (check_undo, APP, "    if (r) App.undoPrev?.();\n", ""), (check_undo, APP, "if (!App.watchUndo) App.undoPrev?.();", ""), (check_text, APP, ", 'tw.fee']", ", 'tw.fee', 'tw.holdOk']"), (check_undo, APP, ".filter(p => p[0][0] !== c)", ""), (check_order, APP, "a.filter(x => evH[x[0]]), ...a.filter(x => !evH[x[0]])", "a"),
                       (check_band, STK, "d <= f.date && P.c[i]", "P.c[i]"), (check_band, STK, "`${md(P.d[li] || f.date)} 收盤", "`${md(P.d[li] || f.date) && md(f.date)} 收盤"), (check_cmp, CMP, "v <= V[1] ? '一年最低'", "false ? '一年最低'")]:
        assert s.count(a) == 1, (a, s.count(a))
        assert f(s.replace(a, b)) is not True, a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
