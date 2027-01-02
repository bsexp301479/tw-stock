"""第 165 輪測試（不連網、不連資料庫）：成分股欄名（R960）、篩選框記住（R961）、排序欄留著（R962）、今日剛站上 MA20（R963、R964）、最近用過的條件（R965～R967）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter165.py"""
import hashlib
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
from twstock import export  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, CSS, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/app.css", "site/index.html", "README.md", "twstock/export.py"))
_grab, _node = T56._grab, T56._node


# ── R960：族群清單的欄名 ──
def check_heads(app=APP):
    """頂欄下緣 56；外層表頭 30、展開區在外層頂端下 500～2500；成分股表在展開區內 100～1900（欄名 34）。"""
    o = _node(_grab(app, "stickHeads") + """
let Y = 0, open = true; const box = (a, b) => ({ top: a - Y, bottom: b - Y, height: b - a }), st = () => ({ setProperty(k, v) { this[k] = v; } });
const W = { style: st(), getBoundingClientRect: () => box(0, 5000), querySelector: s => s === 'thead' ? { offsetHeight: 30 } : {} };
const P = { style: st(), getBoundingClientRect: () => box(600, 2400), closest: () => ({ getBoundingClientRect: () => box(500, 2500) }), querySelector: () => ({ offsetHeight: 34 }) };
const document = { querySelectorAll: () => [W], querySelector: s => s === '#view .bl-x .panel-list' && open ? P : null }, $ = s => s === '.top' ? { getBoundingClientRect: () => ({ bottom: 56 }) } : null;
const f = y => { Y = y; stickHeads(); return [W.style['--th-y'], P.style['--th-x']]; };
const o = [0, 400, 430, 1000, 2300, 2420].map(f); open = false; o.push(f(1000)[0]); console.log(JSON.stringify(o));""")
    return o is None or o == [["56px", "0px"], ["456px", "0px"], ["470px", "0px"], ["470px", "456px"], ["470px", "1732px"], ["2476px", "1732px"], "1056px"]


def check_heads_wire(app=APP, css=CSS):
    return (".bl-x .tbl-wrap.panel-list thead th{transform:translateY(var(--th-x,0px))}" in css
            and "new MutationObserver(stickHeads).observe($('#blBox'), { childList: true });" in _grab(app, "renderBubble"))


# ── R961、R962 ──
def check_screen(app=APP):
    r = _grab(app, "renderScreen")
    m = re.search(r"^    (if \(.*?;) +// 第 165 輪 A163-3", r, re.M)
    o = _node("const SCR_COLS = { ts: 1, b20: 1 }, f = (o, cols) => { " + m[1] + " return cols; }; console.log(JSON.stringify([f('ts', ['b20']), f('ts', ['ts', 'b20']), f('tv', ['b20']), f('p', [])]));") if m else "ERR"
    return ("let [fq, fOn] = App.scrF?.[2] === k0 ? App.scrF : ['', false];" in r and "st = { ...SCREEN_DEFAULT }; fq = ''; fOn = false; save(); draw();" in r and "const filt = () => {\n      App.scrF = [fq, fOn, key];" in r and r.find("const o = st.o &&") < r.find("A163-3（R962）") < r.find("const get = o ===")
            and (o is None or o == [["b20", "ts"], ["ts", "b20"], ["b20"], []]))


# ── R963、R964：今日剛站上 MA20 ──
def check_u20(src=EXP):
    ns = dict(vars(export))
    exec(src[src.index("def price_stats("):src.index("def period_return(")], ns)
    D = [date(2026, 1, 1) + timedelta(i) for i in range(60)]
    u = lambda adj: ns["price_stats"](D[-len(adj):], adj, [1e8] * len(adj), D, {})["u20"]
    f = [10.0] * 30
    return [u(x) for x in (f + [9.0, 11.0], f + [11.0], f + [11.0, 11.0, 11.0], f, f + [11.0, 9.0], f + [11.0, None], f + [9.0, None, 11.0], f + [11.0, None, 11.0], f[:19], f[:19] + [11.0], f[:20] + [11.0], [0.3] * 30 + [0.1 + 0.2],
                                [float(i) for i in range(1, 41)], [None] * 30)] == [1, 1, 3, 0, 0, None, 1, 3, None, None, 1, 0, None, None] and "u20" in export.SCREEN_KEYS


def check_cond(app=APP):
    ln = re.search(r"^  \{ id: 'ma',.*?\},$", app, re.S | re.M).group(0)
    o = _node(_grab(app, "isNum") + f"\nconst c = [{ln}][0], X = [{{ u20: 1, b20: .1, b60: -1 }}, {{ u20: 2, b20: 1, b60: 2 }}, {{ u20: 0, b20: -1, b60: 1 }}, {{ u20: null, b20: 3, b60: 1 }}, {{ b20: 1 }}, {{}}];\n"
              "console.log(JSON.stringify([[1, 2, 3, 4].map(v => X.map(x => +c.f(x, v)).join('')), c.opts[3], c.cols]));")
    return ("u20: ['站上MA20(日)', x => x.u20, int0]," in app and "['fh', 'kh', 'dv5', 'u20', 'dvg'].includes(k)" in app and app.count("今日剛站上 MA20 = 今日收盤高於今日的 MA20，前一個交易日的收盤低於或等於那天的 MA20") == 2
            and (o is None or o == [["110110", "011100", "010000", "100000"], [4, "今日剛站上 MA20"], ["b20", "b60", "u20"]]))


# ── R965～R967：最近用過的條件 ──
def check_recent(app=APP):
    o = _node("\n".join(_grab(app, n) for n in ("scrParse", "scrRecent", "SCREEN_PRESETS", "SCREEN_DEFAULT")) + """
const SCREEN_CONDS = ['gp', 'tv', 'ma', 'nh', 'vr', 'ts', 's', 'pe', 'mk', 'xd', 'xn', 'xc'].map(id => ({ id, opts: ['ts', 's', 'pe', 'vr'].includes(id) ? 'num' : 0, g: ['mk', 'xd', 'xn', 'xc'].includes(id) ? '排除' : '法人' }));
let box = null; const localStore = (k, f) => box ?? f, grpOf = v => v === 'industry:半導體' || undefined, X = '&xd=1&xn=1&xc=1', d = '2026-12-24', M = (...a) => { box = JSON.stringify(Object.fromEntries(a.map(([k, t]) => [k, [[t || d, '1']]]))); };
const f = (k = '') => scrRecent(k).map(s => Object.entries(s).filter(e => !(e[0] in SCREEN_DEFAULT)).map(e => e.join('=')).join('&')), o = [f()];
M(['ts=3' + X], ['ma=1&ts=3' + X], ['ma=1&ts=3&mk=1' + X], ['tv=1&nh=60&vr=1.5' + X]); o.push(f(), f('ma=1&ts=3&mk=1' + X));      // 中間步驟、預設鈕、現在這一組都不列
M(['ts=3' + X, '2026-12-23'], ['ma=1&ts=3' + X]); o.push(f());                                                                        // 不同資料日各自列
M(['gp=industry:半導體' + X], ['gp=concept:沒有了' + X], ['xd=1&foo=2'], ['foo=1']); o.push(f());                                      // 找不到的族群、沒有條件的
M(...[1, 2, 3, 4, 5, 6, 7].map(n => ['s=' + n + X, '2026-12-0' + n])); o.push(f());                                                                   // 由新到舊、最多 5 組
M(['ts=3' + X], ['s=10&ts=3' + X, '2026-12-23'], ['s=10' + X], ['s=11' + X], ['s=12' + X]); o.push(f(), f('s=12' + X)); M(['ma=1' + X], ['ma=2' + X]); o.push(f());   // QA165-1：只差數字門檻的只留最新一組；選單的不同選項、不同資料日照列
for (box of ['{壞', 'null', '5', '[]', '{"ts=3":null}', '{"ts=3":5}']) o.push(f()); console.log(JSON.stringify(o));""")
    return o is None or o == [[], ["ma=1&ts=3&mk=1"], [], ["ma=1&ts=3", "ts=3"], ["gp=industry:半導體"], ["s=7", "s=6", "s=5", "s=4", "s=3"], ["s=12", "s=10&ts=3", "ts=3"], ["s=10&ts=3", "ts=3"], ["ma=2", "ma=1"], [], [], [], [], ["ts=3"], ["ts=3"]]


def check_recent_wire(app=APP):
    r = _grab(app, "renderScreen")
    return (all(r.count(x) == 1 for x in ("${rec.length ? `<details class=\"small\" id=\"scrRec\"${App.scrRec ? ' open' : ''}", "st = { ...rec[b.dataset.rc], o: 'tv' }; App.scrOpen = open = App.scrRec = false; save(); draw();",
                                          "localStore('scrSeen', null, '{}'); draw(); $('.scr-panel>summary').focus({ preventScroll: true });", "清除後，「和上次的名單比」也會重新開始", "'（預設的排除沒有全開）'"))
            and r.find("scrSeen(key, S.d, codes)") < r.find("scrRecent(key)"))


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + CSS + EXP + readme).splitlines() if "第 165 輪" in x) + _grab(APP, "scrRecent")
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "app.css")) and "- 第 165 輪" in readme
            and "python3 tests/test_iter165.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_heads, check_heads_wire, check_screen, check_u20, check_cond, check_recent, check_recent_wire, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    L = [("外層用同一個位移", check_heads_wire, CSS, "var(--th-x,0px)", "var(--th-y,0px)"), ("重畫後不更新", check_heads_wire, APP, "new MutationObserver(stickHeads).observe($('#blBox'), { childList: true });", ""),
         ("篩選字不記住", check_screen, APP, "App.scrF?.[2] === k0 ? App.scrF : ['', false]", "['', false]"), ("換了條件還沿用", check_screen, APP, "App.scrF?.[2] === k0 ? App.scrF : ", "App.scrF || "), ("重設不清篩選字", check_screen, APP, "fq = ''; fOn = false; save();", "save();"), ("沒有存", check_screen, APP, "      App.scrF = [fq, fOn, key];\n", ""),
         ("今天無成交寫 0", check_u20, EXP, "u if traded and len(ma) >= 20 + u", "u if len(ma) >= 20 + u"), ("用今天的均線比昨天", check_u20, EXP, "sum(ma[len(ma) - 20 - u:len(ma) - u])", "sum(ma[-20:])"),
         ("沒有容差", check_u20, EXP, " / 20 * (1 + 1e-9)", " / 20"), ("看不到站上那天仍寫天數", check_u20, EXP, "u if traded and len(ma) >= 20 + u else", "u if traded and len(ma) >= 20 else"),
         ("沒寫說明", check_cond, APP, "；今日剛站上 MA20 = ", "；"), ("清除沒說影響", check_recent_wire, APP, "也會重新開始", "")]
    if _node("console.log(1)") is not None:
        L += [("外層蓋住成分股欄名", check_heads, APP, ", x && top < x.bottom - h ? x.top - r.top - h : Infinity", ""), ("離開後外層沒恢復", check_heads, APP, "x && top < x.bottom - h", "x"), ("內層超出表尾", check_heads, APP, "Math.min(top - pr.top, pr.height - 2 * ph)", "top - pr.top"),
              ("欄位沒留著", check_screen, APP, "cols.push(o);", ";"), ("重複的欄", check_screen, APP, "SCR_COLS[o] && !cols.includes(o)", "SCR_COLS[o]"), ("成交額也加一欄", check_screen, APP, "if (SCR_COLS[o] && ", "if ("),
              ("天數不限第 1 日", check_cond, APP, "x.u20 === 1", "x.u20 >= 1"), ("列出中間步驟", check_recent, APP, "k !== key && !U.slice(0, i)", "k !== key && ![]"), ("列出現在這一組", check_recent, APP, "k !== key && !U", "!U"),
              ("調門檻每一步都列", check_recent, APP, "nk(j) === nk(k) || ", ""), ("不分資料日", check_recent, APP, "day(j) === day(k) && ", ""), ("列出預設鈕", check_recent, APP, "!P.includes(set(k))", "true"), ("由舊到新", check_recent, APP, "Object.keys(M).reverse()", "Object.keys(M)"),
              ("找不到的族群也列", check_recent, APP, " && (!('gp' in s) || grpOf(s.gp))", ""), ("超過 5 組", check_recent, APP, "grpOf(s.gp))).slice(0, 5)", "grpOf(s.gp)))"), ("只有排除也列", check_recent, APP, "c.id in s && c.g !== '排除') &&", "true) &&")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(**{"css" if src is CSS else "src" if src is EXP else "app": src.replace(a, b)})
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter165 OK")
