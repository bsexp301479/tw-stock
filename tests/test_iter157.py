"""第 157 輪測試（不連網、不連資料庫）：泡泡圖回放日期、法人晚一天的類股日期、扣掉最大一檔的漲跌、族群 5／20 日漲跌與成交占比、選股族群條件、新高新低連結（R916～R930）。
實際資料只讀 site/data（舊資料沒有 rest 時略過那一段）。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter157.py"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README, FLOW = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md", "twstock/analysis/flow.py"))
_grab, _node, DATA = T56._grab, T56._node, ROOT / "site/data"
J = lambda x: json.dumps(x, ensure_ascii=False)


def js(app, names, body, latest, more=""):
    """取出函式在 node 執行；沒有 node 回傳 None。"""
    return _node(T28.HELPERS + "\n" + "\n".join(_grab(app, n) for n in names) + f"\nconst App = {{ latest: {J(latest)}, group: 'industry' }};\n{more}\n" + body)


# ── R919、R920：扣掉最大一檔 ──
def check_flow(src=FLOW):
    ns = {"__name__": "twstock.analysis.flow", "__package__": "twstock.analysis"}
    exec(compile(src, "flow.py", "exec"), ns)
    days = list(range(21))
    row = lambda cap, p: {d: {"net": 0, "turnover": 1, "pct": p if d == 20 else 9.0, "cap": cap} for d in days}
    daily = {"a": row(60, 5.0), "b": row(30, -1.0), "c": row(10, None), "z": row(0, 1.0), "e": row(50, 1.0)}
    g = lambda *c: {k: v for k, v in ns["group_flows"]({"群": list(c)}, daily, days, 2)[0].items() if k in ("big", "rest", "chg_1d")}
    return (g("a", "b", "c") == {"chg_1d": 2.7, "big": ["a", 60], "rest": -0.75}                    # 沒有成交的 c 算 0%，仍占市值：(30×-1 + 10×0) ÷ 40
            and g("b", "c", "e") == {"chg_1d": 0.22, "big": ["e", 56], "rest": -0.75} and g("a") == {"chg_1d": 5.0} and g("a", "z") == {"chg_1d": 5.0, "big": ["a", 100]}
            and "rest" not in g("b", "e", "a", "c"))


def check_data():
    L = json.loads((DATA / "latest.json").read_text(encoding="utf-8")) if (DATA / "latest.json").exists() else {}
    G = [g for v in L.get("groups", {}).values() for g in v]
    if not any("rest" in g for g in G):
        print("  （latest.json 沒有 rest，略過）")
        return True
    ind = [c for g in L["groups"]["industry"] for c in g["codes"]]
    return all("rest" not in g or "big" in g for g in G) and len(ind) == len(set(ind))               # 每檔只屬於一個類股，占比的分母才對


# ── R921～R924：漲跌、成交占比 ──
DAYS = [f"2026-12-{d:02d}" for d in range(1, 21)]
FR = lambda ch, tv: [[1, 0.1, c, t, 3, 2] for c, t in zip(ch, tv)]
GI = [{"name": "甲", "codes": ["1"], "quadrant": "漲潮", "frames": FR([1.0] * 20, [30] * 19 + [60]), "big": ["1", 60], "rest": -0.5},
      {"name": "乙", "codes": ["2"], "quadrant": "退潮", "frames": FR([0] * 15 + [2.0] * 5, [70] * 19 + [40])},
      {"name": "丙", "codes": ["3"], "quadrant": "觀望", "frames": [None] * 18 + FR([-1.0] * 2, [0, 0])}]
GC = [{"name": "概", "codes": ["1", "2"], "quadrant": "輪動", "frames": FR([0.5] * 20, [50] * 20)}]
LAT = {"date": "2026-12-20", "flow_date": "2026-12-20", "dates": DAYS, "stocks": {"1": {"n": "一<"}}, "groups": {"industry": GI, "chain": [], "concept": GC}}


def check_perf(app=APP):
    o = js(app, ("groupPerf", "perfNote", "bubbleList"), """const r = v => v == null ? null : Math.round(v * 100) / 100, V = [...groupPerf(App.latest.groups.industry).values(), ...groupPerf(App.latest.groups.concept).values()].map(x => [x.p, r(x.p5), r(x.p20), r(x.s), r(x.s0), x.n]);
const G = App.latest.groups.industry, ord = P => { App.blP = P; return [...bubbleList(G).matchAll(/data-bl="(.)"/g)].map(m => m[1]).join(''); }, a = ['p5', 'p20', 's'].flatMap(k => [ord([k, -1]), ord([k, 1])]);
App.blP = ['s', -1]; const h = bubbleList(G); App.group = 'concept'; const c = bubbleList(App.latest.groups.concept); App.blP = null; App.group = 'industry'; const d = bubbleList(G);
console.log(JSON.stringify([V, a, h.match(/<thead>.*<\\/thead>/)[0].replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|'), h, c, d]));""", LAT, "const noteHTML = (a, b) => a + b;")
    if o is None:
        return True
    if o == "ERR":
        return False
    v, order, head, h, c, d = o
    return (v == [[1.0, 5.1, 22.02, 60, 30, 19], [2.0, 10.41, 10.41, 40, 70, 19], [-1.0, None, None, 0, 0, 1], [0.5, 2.53, 10.49, 50, 50, 19]]
            and order == ["乙甲丙", "甲乙丙", "甲乙丙", "乙甲丙", "甲乙丙", "丙乙甲"]                 # 沒有數字的不論方向都排最後
            and head == "|類股|漲跌|5日|20日|占比 ▼|" and '60.0%<span class="sub2">30.0%</span>' in h and '一&lt;占 60%<br>其餘&nbsp;<i class="dn">-0.50%</i>' in h and "證交所的類股指數不會相同" in h
            and "占比相加不是 100%" in c and "占比相加不是" not in h and "<th>近5日</th><th>日均差</th><th>漲跌</th><th>成交</th>" in d and "data-bk" not in d and "其餘&nbsp;" in d)


# ── R916、R917：回放過去日期 ──
def check_old(app=APP):
    o = js(app, ("gOld",), """const el = { hidden: 1, innerHTML: '' }, T = { textContent: '乙 › 子' }, $ = s => s === '#gOld' ? el : T, r = [], go = k => { App.bDay = k; el.innerHTML = ''; gOld(); r.push([!!el.hidden, el.innerHTML.replace(/<[^>]+>/g, '')]); };
go(null); go(18); go(19); go(0); App.latest.flow_date = '2026-12-19'; go(18); console.log(JSON.stringify(r));""", LAT)
    p = "圖上是 12/19：乙 +2.00%、漲 3 跌 2，近 5 日法人 +1.0億。下面的數字都是最新的 12/20"
    d = _grab(app, "drawBubble")
    return ("$('#bNote').textContent = note[k]; App.bDay = k; gOld(); }" in d and "App.bDay = null;" in _grab(app, "renderBubble") and "  gOld();\n" in _grab(app, "showGroup")
            and (o is None or o == [[True, ""], [False, p], [True, ""], [False, p.replace("12/19：乙 +2.00%", "12/01：乙 0.00%")], [False, p + "（法人 12/19）"]]))


# ── R918：法人晚一天 ──
def check_late(app=APP, stk=STK):
    L = {"date": "2026-12-20", "groups": {"industry": [{"name": "甲", "chg_1d": 1, "frames": [[0, 0, 0, 0, 3, 2]]}]}, "index": {}, "stocks": {}}
    a = [js(app, ("groupDay", "twParts", "dayOf"), "App.now = () => new Date('2026-12-20T20:00:00+08:00');" + "console.log(JSON.stringify(groupDay(App.latest).replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|')));", {**L, "flow_date": d}) for d in ("2026-12-20", "2026-12-19")]
    b = [_node(T28.HELPERS + "\n" + _grab(stk, "dayHTML") + "\nconst dayOf = () => '今天';" + f"\nconst App = {{ latest: {J({**L, 'flow_date': d})} }}; console.log(JSON.stringify(dayHTML('TWSE', '甲', false).replace(/<[^>]+>/g, '')));") for d in ("2026-12-20", "2026-12-19")]
    src = ("d1 = dayOf(L.flow_date);" in app and "[['1', d1], ['5', '近 5 日']]" in app and "span === '1' ? d1 : '近 5 日'" in app
           and "族群的資金、漲跌、成交額都是 ${md(L.flow_date)}，成分股的收盤、漲跌是 ${md(L.date)}" in _grab(app, "renderBubble"))
    if a[0] is None or "ERR" in a + b:
        return src and a[0] is None
    return (src and "|今天漲最多的類股|" in a[0] and "今天沒有跌的類股" in a[0] and "12/" not in a[0] and "|12/19 漲最多的類股|" in a[1] and "法人資料更新後才有 12/20 的類股漲跌" in a[1] and "今天" not in a[1]
            and "甲 +1.00% 漲3 跌2" in b[0] and "甲 +1.00%（12/19） 漲3 跌2" in b[1])


# ── R925～R928：選股的族群條件 ──
def check_screen(app=APP):
    line = next(x for x in app.splitlines() if x.startswith("  { id: 'gp',"))
    L = {"groups": {"industry": [{"name": "半導體", "codes": ["1", "2"]}], "chain": [{"name": "半導體", "codes": ["2"]}, {"name": "R&D:甲/乙", "codes": ["3"]}], "concept": []}}
    o = js(app, ("isNum", "scrParse", "scrQuery", "GRP3", "grpOf", "grpTxt", "gMain", "gFlow5", "groupMeta"), f"""const c = SCREEN_CONDS[0], f = v => ['1', '2', '3'].filter(x => c.f({{ code: x }}, v)).join('');
const st = scrParse('gp=chain%3AR%26D%3A%E7%94%B2%2F%E4%B9%99&ts=3&o=tv'), Q = scrQuery(st);
App.group = 'chain'; const link = groupMeta({{ name: 'R&D:甲/乙', quadrant: '漲潮', net_5d: 1, streak: 1, codes: [] }}).match(/href="([^"]+)"/)[1], sub = groupMeta({{ name: '半導體', key: 'x', quadrant: '漲潮' }}).includes('在選股篩');
console.log(JSON.stringify([f('industry:半導體'), f('chain:半導體'), st, Q, f(st.gp), grpTxt(st.gp), ['chain:沒有', 'abc', '__proto__:x', 5, ''].map(v => !!grpOf(v)), link, sub, scrParse('ts=abc&gp=')]));""",
           {**L, "flow_date": "2026-12-20", "stocks": {}}, f"const SCREEN_CONDS = [{line} {{ id: 'ts' }}], segHTML = () => '';")
    r = _grab(app, "renderScreen")
    src = ("const lost = 'gp' in st && !grpOf(st.gp);" in r and "  if (lost) delete st.gp;\n" in r and "lost && !('gp' in st) ?" in r and "c.id === 'gp' ? grpTxt(v) : o ?" in r and "c.id === 'gp' ? v : v !== undefined" in r
           and "if (el.dataset.v !== 'gp' && (el.value === '' || isNaN(el.value))) return;" in r and "el.dataset.v === 'gp' ? el.value : Number(el.value);" in r and "conds.some(c => c.g !== '排除')" in r)
    q = "gp=chain%3AR%26D%3A%E7%94%B2%2F%E4%B9%99"
    return src and (o is None or o == ["12", "2", {"gp": "chain:R&D:甲/乙", "ts": 3, "o": "tv"}, q + "&ts=3&o=tv", "3", "產業鏈「R&amp;D:甲/乙」", [False] * 5, "#/rank/screen?" + q + "&o=n5", False, {"gp": ""}])



def check_find(app=APP):                                                      # QA157-1、2：用族群或分組名稱找得到條件；清單那行寫明是法人金額
    o = js(app, ("GRP3", "scrFind"), "App.norm = s => s.toLowerCase(); const c = { g: '族群', label: '只看 {v}', opts: 'grp' };\nconsole.log(JSON.stringify(['半導體', '概念股', '族群', '毛利率'].map(q => scrFind(c, q))));",
           {"groups": {"industry": [{"name": "半導體"}], "chain": [], "concept": []}})
    return "　法人5日 <span" in _grab(app, "groupMeta") and (o is None or o == [True, True, True, False])


# ── R929：新高、新低 ──
def check_breadth(app=APP):
    B = lambda hi, lo: {"d": "2026-12-20", "ma20": 1, "ma60": 1, "hi": hi, "lo": lo, "vr": 1, "s20": [], "from": "2026-12-01", "n20": 1}
    o = js(app, ("mxTbl", "s2", "breadthCard"), "console.log(JSON.stringify([...breadthCard(App.latest).matchAll(/<tr><th>20 日新.<\\/th>.*?<\\/tr>/g)].map(m => m[0].replace(/ (style|title)=\"[^\"]*\"/g, ''))));",
           {"breadth": {"TWSE": B(1101, 0), "TPEx": B(88, 47)}}, "const spark = () => '';")
    a = lambda k, m, n: f'<td><a href="#/rank/screen?{k}=20&mk={m}">{n}</a></td>'
    return o is None or o == [f"<tr><th>20 日新高</th>{a('nh', 1, '1,101')}{a('nh', 2, 88)}</tr>", f"<tr><th>20 日新低</th><td>0</td>{a('nl', 2, 47)}</tr>"]


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + FLOW + readme).splitlines() if "第 157 輪" in x) + "".join(_grab(APP, n) for n in ("groupPerf", "perfNote", "gOld"))
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK))) and readme.count("python3 tests/test_iter157.py ") == 1
            and sum(x.startswith("- 第 157 輪") for x in readme.splitlines()) == 1 and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_flow, check_data, check_perf, check_old, check_late, check_screen, check_find, check_breadth, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    L = [("沒扣掉最大一檔", check_flow, FLOW, "* cap[c] for c in cap if c != top)", "* cap[c] for c in cap)"), ("分母沒扣", check_flow, FLOW, "other = sum(cap[c] for c in cap if c != top)", "other = sum(cap.values())"),
         ("其餘沒有市值就出錯", check_flow, FLOW, ", 2)} if other else {}", ", 2)}"), ("沒寫 rest", check_flow, FLOW, ", **rest}", "}")]
    if _node("console.log(1)") is not None:
        L += [("用相加", check_perf, APP, "reduce((a, f) => a * (1 + f[2] / 100), 1) - 1) * 100", "reduce((a, f) => a + f[2] / 100, 1) - 1) * 100"), ("不足也算", check_perf, APP, "F.length < n || F.slice(-n).some(f => !f) ? null", "0 ? null"),
              ("分母用目前分組", check_perf, APP, "L.groups.industry.reduce((s, g) => s + (g.frames[i]", "groups.reduce((s, g) => s + (g.frames[i]"), ("平均含今天", check_perf, APP, "S = sh.slice(0, -1).filter", "S = sh.filter"),
              ("沒有數字的排前面", check_perf, APP, "(V.get(a.name)[P[0]] ?? P[1] * 1e9)", "(V.get(a.name)[P[0]] ?? 1e9)"), ("沒寫其餘", check_perf, APP, "<br>其餘&nbsp;", "<br>"), ("概念股沒寫可重複", check_perf, APP, "App.group === 'industry' ? '含上櫃", "1 ? '含上櫃"),
              ("最新一天也寫", check_old, APP, "k < L.dates.length - 1 && $('#gTitle')", "k < L.dates.length && $('#gTitle')"), ("換日沒更新", check_old, APP, " App.bDay = k; gOld(); }", " }"), ("換頁沒清掉", check_old, APP, "App.bDay = null; ", ""),
              ("換族群沒更新", check_old, APP, "  gOld();\n  gzFoot();", "  gzFoot();"), ("用最新一天的數字", check_old, APP, "?.frames[k];\n  el.hidden", "?.frames.at(-1);\n  el.hidden"),
              ("仍寫今天", check_late, APP, "day = dayOf(L.flow_date)", "day = dayOf(L.date)"), ("同一天也寫日期", check_late, APP, "d === twParts(App.now()).date ? '今天' : md(d)", "md(d)"), ("錢流仍寫今天", check_late, APP, "[['1', d1],", "[['1', '今天'],"),
              ("個股頁沒寫日期", check_late, STK, "L.flow_date < L.date ? `（", "0 ? `（"),
              ("分組沒分開", check_screen, APP, "App.latest.groups[k]?.find(g =>", "App.latest.groups.industry.find(g =>"), ("名稱有冒號", check_screen, APP, "g.name === n.join(':')", "g.name === n[0]"), ("網址丟掉族群", check_screen, APP, "    if (k === 'gp') st[k] = v;\n    else if (", "    if ("),
              ("名稱沒有跳脫", check_screen, APP, "「${esc(v.slice(", "「${(v.slice("), ("子類別也連", check_screen, APP, "${g.key ? '' : `<a class=\"nw\" href=\"#/rank/screen", "${0 ? '' : `<a class=\"nw\" href=\"#/rank/screen"), ("找不到照樣篩", check_screen, APP, "  if (lost) delete st.gp;\n", ""),
              ("原型鏈的名稱", check_screen, APP, "Object.hasOwn(GRP3, k) ? App", "GRP3[k] ? App"),
              ("族群名稱找不到", check_find, APP, "c.opts === 'grp' && App.latest ?", "0 ?"), ("沒寫法人", check_find, APP, "　法人5日 <span", "　5日 <span"),
              ("新高連到新低", check_breadth, APP, "go(x.hi, 'nh', m)", "go(x.hi, 'nl', m)"), ("市場相反", check_breadth, APP, "f(x, i + 1)", "f(x, 2 - i)"), ("0 檔也連", check_breadth, APP, "const go = (n, k, m) => n ?", "const go = (n, k, m) => 1 ?")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(**{"stk" if src is STK else "src" if src is FLOW else "app": src.replace(a, b)})
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter157 OK")
