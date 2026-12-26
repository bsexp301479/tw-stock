"""第 162 輪測試（不連網、不連資料庫）：今日頁自選的除權息與法說會（R951）、一年位置提醒的位置（U162-2）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter162.py"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter42 as T42  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node = T56._grab, T56._node


def check_next(app=APP):
    st = {"c": 10, "ch": 0.1, "p": 1.0, "n1": 0.3, "i": "x"}
    lat = {"date": T42.DATE, "flow_date": T42.DATE, "alerts": {}, "etfs": T42.LATEST["etfs"], "nx": {"1101": ["2026-11-24", "權息", 1], "0056": ["2026-11-23", "息", 1]},
           "ir": {"1102": [["2026-11-23", "2026-11-18"], ["2026-11-25", "2026-11-18"]], "1103": [["2026-11-20", "2026-11-18"]]},
           "stocks": {"1101": {**st, "n": "台泥"}, "1102": {**st, "n": "亞<泥"}, "1103": {**st, "n": "嘉泥", "xd": ["息", 1]}, "1104": {**st, "n": "環泥"}}}
    o = T42._run(T42.ROWS + "\n" + _grab(app, "nxKind") + "\n" + _grab(app, "twParts") + "\nApp.now = () => new Date('2026-11-21T09:00:00+08:00');\n" + _grab(app, "irUp") + """
const f = W => { App.watch = new Set(W); return (watchToday(App.latest, rows).match(/href="#\\/watch\\/nx">(.*?)<\\/a>/) || [])[1] ?? null; };
console.log(JSON.stringify([f(['1101', '1102', '0056', '1103']), f(['1102']), f(['1104']), f(['1101', '1103']), (App.now = () => new Date('2026-11-20T18:30:00+08:00'), App.latest.ir['1104'] = [['2026-11-20', '2026-11-18']], f(['1104', '1102', '1103']))]));""", app, T42.TOOLS, latest=lat)
    return (o is None or o == ["11/20 嘉泥 除息；11/23 亞&lt;泥 法說會、元大高股息 除息，另有 2 件 →", "11/23 亞&lt;泥 法說會；11/25 亞&lt;泥 法說會 →", None, "11/20 嘉泥 除息；11/24 台泥 除權息 →", "11/20 嘉泥 除息、環泥 法說會、嘉泥 法說會，另有 2 件 →"]) \
        and "$('#view .w-nx') ? '#view .w-nx' : '#view .w-ir'" in app


def check_order(stk=STK):
    f = stk[stk.index("tab === 'fund' ? `"):]
    p = [f.index(x) for x in ("獲利大增時本益比會落到一年低點", "unitHTML(data.vu)", "fin-note\">近 4 季 EPS", "coHTML(data.co", "${bandHTML(data, capSub)}")]
    return p == sorted(p) and f.count("coHTML(") == 1


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + STK + readme).splitlines() if "第 162 輪" in x)
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "stock.js")) and "- 第 162 輪" in readme
            and "python3 tests/test_iter162.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_next, check_order, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    co = "    ${data.co ? coHTML(data.co, data.market, data.mn) : ''}\n"
    assert STK.count(co) == 1 and not check_order(STK.replace(co, "").replace("tab === 'fund' ? `", "tab === 'fund' ? `" + co.strip()))
    L = [("只捲到除權息卡", "($('#view .w-nx') ? '#view .w-nx' : '#view .w-ir')", "'#view .w-nx'")]
    if _node("console.log(1)") is not None:
        L += [("沒有法說會", "...(L.ir && L.stocks[c] ?", "...(0 ?"), ("沒有排序", ".sort((a, b) => (b[3] || 0) - (a[3] || 0) || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));", ";"), ("當天除權息沒有排最前", "(b[3] || 0) - (a[3] || 0) || ", ""), ("沒寫其餘件數", "`，另有 ${X.length - 3} 件`", "''"),
              ("名稱沒有跳脫", "${esc(n)} ${t}`).join('')", "${n} ${t}`).join('')"), ("少了當天", "s.xd && [L.date, s.n, nxKind(s.xd[0]), 1]", "null")]
    for name, a, b in L:
        assert APP.count(a) == 1, (name, APP.count(a))
        assert not check_next(APP.replace(a, b)), name
    print(f"  反證 {len(L) + 3} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter162 OK")
