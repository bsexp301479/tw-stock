"""第 207 輪測試：泡泡圖網址帶分組與族群、近月未平倉、泡泡圖載不到時的提示。
用法：python3 tests/test_iter207.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, HLP = (Path(ROOT, "site", p).read_text(encoding="utf-8") for p in ("app.js", "help.js"))


def _part(app, name):
    i = app.index(f"App.{name} = ")
    return app[i:app.index("\n};\n", i) + 3]


def check_url(app=APP):
    o = _node("""
let store = {}, view = 'list', location = { hash: '' }; const log = [], history = { state: { k: 7 }, replaceState(s, _, u) { log.push(s.k); location.hash = u; } };
const localStore = (k, d, v) => v === undefined ? store[k] ?? d : store[k] = v, $ = s => s === '#blBox' && view === 'list' ? {} : null;
const subKey = (...a) => a.filter(Boolean).join('\\t'), setGroup = g => { App.group = g; };
const App = { group: 'industry', latest: { groups: { industry: [{ name: '半導體' }], chain: [{ name: '印刷電路板', sub: { 上游: { 環氧樹脂: [0], '': [1] }, 'A/B': { 'C?D#': [2] } } }], concept: [{ name: '散熱' }] } } };
""" + _part(app, "bubFrom") + _part(app, "bubUrl") + """
const go = (h, jump = true) => { location.hash = h; App.blJump = 0; const r = App.bubFrom(jump); if (r) App.bubUrl(); return [r, App.group, App.blOpen ?? null, store.focus ?? null, App.blJump, r ? decodeURIComponent(location.hash) : '']; };
const share = (g, f) => { App.group = g; App.blOpen = f.split('\\t')[0]; store.focus = f; App.bubUrl(); const u = location.hash; App.group = 'industry'; store = {}; App.blOpen = null; return go(u).slice(0, 5); };
const out = [share('concept', '散熱'), share('chain', '印刷電路板\\t上游\\t環氧樹脂'), share('chain', '印刷電路板\\t上游'), share('chain', '印刷電路板\\tA/B\\tC?D#')];
out.push(go('#/bubble/concept/' + encodeURIComponent('散熱'), false)[4]);
for (const h of ['#/bubble/concept/' + encodeURIComponent(encodeURIComponent('散熱')), '#/bubble/concept/散熱?x=1', '#/bubble/concept?x=1']) out.push(go(h).slice(0, 3));
for (const h of ['#/bubble/x', '#/bubble/chain/沒有', '#/bubble/chain/%', '#/bubble/constructor']) out.push(go(h)[0]);
out.push(go('#/bubble/chain/印刷電路板/沒有/沒有').slice(2)); out.push(go('#/bubble/concept').slice(1));
App.group = 'industry'; App.blOpen = null; App.bubUrl(); out.push(location.hash); view = 'chart'; store.focus = '半導體'; App.bubUrl(); out.push(decodeURIComponent(location.hash));
App.group = 'concept'; App.bubUrl(); out.push(location.hash, log.every(k => k === 7)); console.log(JSON.stringify(out));""")
    f = lambda g, n, *s: [True, g, n, "\t".join((n, *s)), 1]
    return o is None or o == [f("concept", "散熱"), f("chain", "印刷電路板", "上游", "環氧樹脂"), f("chain", "印刷電路板", "上游"), f("chain", "印刷電路板", "A/B", "C?D#"), 0, [True, "concept", "散熱"], [True, "concept", "散熱"], [True, "concept", None], False, False, False, False,
                              ["印刷電路板", "印刷電路板", 1, "#/bubble/chain/印刷電路板"], ["concept", None, "印刷電路板", 0, "#/bubble/concept"], "#/bubble/industry", "#/bubble/industry/半導體", "#/bubble/concept", True] or o


def check_mem(app=APP):
    """QA207-1：瀏覽器不能儲存時，看的族群仍讀得回來；其他設定這次也留在記憶體（第 242 輪 R1321）。"""
    o = _node("const localStorage = { getItem() { throw 1; }, setItem() { throw 1; } };\n" + _grab(app, "localStore") + "\nlocalStore('focus', null, 'a'); localStore('group', null, 'b'); console.log(JSON.stringify([localStore('focus', ''), localStore('group', 'x')]));")
    return o is None or o == ["a", "b"] or o


def check_text(app=APP, hlp=HLP):
    return ("<span>近月未平倉 <b" in app and "下面的法人未平倉是各到期月份合計" in app and "空單口數，各到期月份合計；" in hlp
            and "sel === '#bubble' ? '；也可以按上面的「清單」看數字' : ''" in app and len(re.findall(r"App\.bubUrl\?\.\(\)", app)) == 4
            and app.index("App.bubFrom?.(!k)") < app.index("if ((page === 'watch' || page === 'bubble') && arg)"))


def test_all():
    for f in (check_url, check_mem, check_text):
        r = f()
        assert r is True, (f.__name__, r)


def test_contrast():
    for name, a, b in [("沒有核對族群", "if (!G || n && !g) {", "if (!G) {"), ("沒有核對分組", "Object.hasOwn(App.latest?.groups || {}, gk) &&", ""), ("子類別沒帶", "...(f[0] === n ? f : [n])", "n"),
                       ("返回也捲", "if (jump) App.blJump = 1;", "App.blJump = 1;"), ("沒有編碼", "p.map(encodeURIComponent)", "p"), ("再編碼的沒有處理", ".replace(/%25/g, '%')", ""), ("多了參數沒有處理", "h.split('?')[0]", "h")]:
        assert APP.count(a) == 1, (name, APP.count(a))
        assert check_url(APP.replace(a, b)) is not True, name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
