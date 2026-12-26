"""第 214 輪測試：搜尋直達今日頁的卡片（R1235）、名單（R1236）、換個說法（R1237）。不連網、不連資料庫。
執行：python3 tests/test_iter214.py"""
import json
import re
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
APP, HELP = ((ROOT / "site" / p).read_text(encoding="utf-8") for p in ("app.js", "help.js"))
KEYS = {"nx": "即將除權息", "ir": "近期法說會", "al": "處置股、注意股名單", "mn": "重大訊息清單"}


def _route(app):
    """執行 routes.today：每種代號各打開哪個狀態、捲到哪張卡。"""
    card, today = re.search(r"const TO_CARD = \{.*?\};", app)[0], re.search(r"^  today: (\(t, to\) => \{.*\}),$", app, re.M)[1]
    return T._node(f"""{card} const App = {{}}, out = []; let has = 1;
const renderToday = t => out.push('畫 ' + t + ' ' + Object.keys(App).filter(k => App[k])), requestAnimationFrame = f => f();
const $ = s => has ? {{ closest: c => ({{ scrollIntoView: () => out.push(s + ' ' + c) }}) }} : null;
const today = {today};
for (const k of ['nx', 'ir', 'al', 'mn', 'xx', 'constructor']) {{ for (const x in App) delete App[x]; try {{ today('ov', k); }} catch (e) {{ out.push('錯'); }} }}
has = 0; today('ov', 'nx'); console.log(JSON.stringify(out));""")


def check_route(app=APP):
    o = _route(app)
    if o is None:
        return True
    if o == "ERR":
        return False
    o = json.loads(o) if isinstance(o, str) else o
    want = []
    for k, sel in (("nx", "nx-box"), ("ir", "ir-box"), ("al", "al-box:not(.ir-box):not(.nx-box):not(.mn-box)"), ("mn", "mn-box")):
        want += [f"畫 ov {k}Open", f"#view .{sel} .card"]
    return o[:8] == want and o[8:10] == ["畫 ov ", "畫 ov "] and o[-1] == "畫 ov nxOpen"


def check_url(app=APP):
    """網址換回 #/today/ov 要在畫之前；四種狀態就是卡片展開用的那四個。"""
    r = T._grab(app, "route")
    return ("if (page === 'today' && sub != null) history.replaceState(history.state, '', '#/today/' + arg);" in r
            and all(f"App.{k}Open ? ' open'" in app for k in KEYS) and "if (s?.to) c += '/' + s.to;" in app)


def check_search(app=APP):
    to = re.search(r"const TO = \{(.*?)\};", app)[1]
    return (all(re.search(rf"'?{re.escape(n)}'?: '{k}'", to) and f"['#/today/ov', '{n}'" in app for k, n in KEYS.items()) and "to: TO[n]" in app
            and all(x in app for x in ("['#/rank/screen?lm=1', '收在漲停價的股票', '漲停股']", "['#/rank/screen?lm=-1', '收在跌停價的股票', '跌停股']", "['#/rank/screen?nl=20', '創 20 日新低的股票', '新低、創新低']",
                                       "['#/today/fut', '今日期貨', '夜盤']", "['kd', '黃金交叉、死亡交叉']", "['margin', '融資餘額、融券餘額']", "領息、除息日、除權日'")))


def check_links(app=APP, hlp=HELP):
    return hlp.count("'#/today/ov/al'],") == 1 and hlp.count("'#/today/ov/mn'],") == 1 and '<a href="#/today/ov/nx"' in app


def test_all():
    for f in (check_route, check_url, check_search, check_links):
        assert f(), f.__name__


def test_contrast():
    for f, a, b in ((check_route, "App[to + 'Open'] = true; ", ""), (check_route, "mn: 'mn-box' }", "mn: 'ir-box' }"), (check_route, "?.closest('.card')", ".closest('.card')"),
                    (check_url, "if (page === 'today' && sub != null)", "if (0)"), (check_search, "'處置股、注意股名單': 'al'", "'處置股、注意股名單': 'mn'"),
                    (check_search, "黃金交叉、死亡交叉", "黃金交叉"), (check_links, '<a href="#/today/ov/nx"', '<a href="#/today/ov"')):
        assert APP.count(a) >= 1, a
        assert T._node("console.log(1)") is None or not f(APP.replace(a, b)), a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
