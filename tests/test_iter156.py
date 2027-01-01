"""第 156 輪測試（不連網、不連資料庫）：除權息當天的漲跌與昨收、自選的除權息標記與估計可領、過期預告、事件卡分「新出現／前幾天」、重大訊息主旨、股本變動的淨值比位置。
實際資料只讀 site/data（舊資料沒有新欄位時略過那一段）。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter156.py"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter42 as T42  # noqa: E402
import test_iter47 as T47  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter131 as T131  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md", "twstock/export.py"))
_grab, _node, _mut, DATA = T56._grab, T56._node, T52._mut, ROOT / "site/data"
txt = lambda h: re.sub(r"<[^>]*>", "", h)


# ── R901～R903：個股頁頁首（取出真的程式片段在 node 執行） ──
def _head(stk, data, s, E="null", c=(100, 95)):
    a, b = stk.index("  const traded = P.c.map("), stk.index("\n", stk.index("比`}</span>`;")) + 1
    chg = stk[stk.index("${gone ? '<span class=\"s-chg"):stk.index("\n            ${!noTrade && !gxLast && s?.lm")]
    data = {"prices": {"d": ["2026-12-22", "2026-12-23"], "c": list(c)}, **data}
    o = _node(T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "pfmt", "sgn", "cls", "md")) + "\n" + "\n".join(_grab(stk, n) for n in ("dfmt", "EV_LABEL", "evName")) + f"""
const App = {{ latest: {{ date: '2026-12-23' }} }}, E = {E}, s = {json.dumps(s)}, data = {json.dumps(data, ensure_ascii=False)}, P = data.prices, last = 1;
""" + stk[a:b] + "\nconsole.log(JSON.stringify([`" + chg + "`, pfmt(prev), exTxt]));")
    return o if o in (None, "ERR") else [txt(o[0]), o[1], txt(o[2]), "title" in o[2]]


def check_head(stk=STK):
    ev = lambda t, p, r, **k: {"d": "2026-12-23", "t": t, "p": p, "r": r, **k}
    dv = lambda **k: [{"d": "2026-12-23", **k}]
    a = _head(stk, {"ev": [ev("息", 175.5, 170.55)], "dv": dv(t="息", c=4.9524, s=0, p=175.5), "gx": []}, {"ch": -1, "p": -0.59, "c": 169.5}, c=(175.5, 169.5))
    if a is None:
        return True
    b = _head(stk, {"ev": [ev("權", 418, 417)], "dv": []}, {"ch": -20, "p": -4.8, "c": 397}, c=(418, 397))
    n = _head(stk, {"ev": []}, {"ch": -5, "p": -5, "c": 95})
    e = _head(stk, {"dv": dv(t="息", c=0.5, p=20, r=19.5), "gx": ["2026-12-23"]}, {"ch": None, "p": None, "c": 19.6}, "{}", (20, 19.6))
    q = _head(stk, {"ev": [ev("息", 79, 78.96)], "dv": []}, {"ch": 1, "p": 1.27, "c": 80}, c=(79, 80))              # QA156-1
    g = {"prices": {"d": ["2026-12-21", "2026-12-22", "2026-12-23"], "c": [59, None, 58]}, "ev": [{**ev("息", 59, 57), "d": "2026-12-22"}], "dv": []}   # QA156-2：除息當天沒有成交
    g = _head(stk.replace("P.d[last]", "P.d[2]").replace("lt !== last", "lt !== 2"), g, {"ch": 1, "p": 1.75, "c": 58})
    if q[2] != "12/23 除息，參考價 79，和昨收相同" or g[1:3] != ["59", "12/22 除息，漲跌是和參考價 57 比，不是和昨收 59 比"]:
        return False
    return ("▼ 1 (-0.59%)" in a[0] and a[1] == "175.5" and a[2] == "12/23 除息，每股現金股利 4.9524 元，漲跌是和參考價 170.5 比，不是和昨收 175.5 比" and a[3]
            and "▼ 20 (-4.8" in b[0] and b[1] == "418" and b[2] == "12/23 除權，漲跌是和參考價 417 比，不是和昨收 418 比"
            and "▼ 5 (-5" in n[0] and n[1:] == ["100", "", False]
            and e[0] == "不比價（除息日）" and e[2] == "12/23 除息，每單位配息 0.5 元，昨收 20，參考價 19.5")


def check_legend(stk=STK):
    x = re.search(r"const k = af\[i\], ch = (.*?);", stk).group(1)
    o = _node("const f = (data, e, ch) => { const i = 0, P = { ch: [ch] }; return " + x + "; };\nconsole.log(JSON.stringify([f({}, [1], 0), f({}, [], 0), f({ ev: [] }, [1], 0), f({}, [1], 2), f({}, [], null)]));")
    return o is None or o == [None, 0, 0, 2, None]


# ── R904、R905：匯出 xd、自選小標、除權息卡 ──
def check_export(src=EXP):
    f = T131.mod(src).ex_today
    e = lambda t, d="2026-12-23": [{"d": d, "t": t}]
    d = lambda c: [{"d": "2026-12-23", "c": c}]
    return (f(e("息"), d(4.95238095), "2026-12-23") == ["息", 4.9524] and f(e("權"), d(None), "2026-12-23") == ["權", 0] == f(e("權"), [], "2026-12-23")
            and f(e("權息"), d(None), "2026-12-23") == ["權息", None] and f(e("息"), d(5), "2026-12-24") is None
            and all(f(e(t), [], "2026-12-23") is None for t in ("減", "面", "調")) and src.count("ex_today(") == 4)


def _watch(app, W, st=None, rows=None, extra=""):
    lat = T56._lat(True)
    for c, v in (st or {}).items():
        lat["stocks"][c].update(v)
    for c, v in (rows or {}).items():
        lat["etfs"]["rows"][c].update(v)
    lat["mn"]["r"] = [["1437", "x", "x", f"主旨<b>{i}"] for i in range(4)] + [["2330", "x", "x", "只有一則"]]
    return T56._run_watch(f"const A = {json.dumps(lat, ensure_ascii=False)}; {extra}\nconsole.log(JSON.stringify(run({json.dumps(W)}, {{}}, {{ 2330: [1500, 100], '0050': [2000, 50] }}, A)));", app)


def check_nx(app=APP):
    o = _watch(app, ["1437", "2454", "2330", "0050"], {"2330": {"xd": ["息", 4.9524]}, "2454": {"xd": ["權息", None]}}, {"0050": {"xd": ["息", 0.5]}})
    if o is None:
        return True
    if o == "ERR":
        return False
    i = o.index('<div class="card w-nx">')
    h = o[i:o.index("來自證交所", i)]
    r = [txt(x) for x in re.findall(r'<div class="al-row">(.*?)</div>', h)]
    bad = _node("\n".join(_grab(app, n) for n in ("md", "nxKind", "alertBadge")).replace("alertBadge", "AB") + "\nconst App = { latest: { date: '2026-12-23' } };\nconsole.log(JSON.stringify([AB({ xd: ['權息', null] }), AB({})]));")
    return ("<h2>除權息</h2>" in h and "11/23 當天 3 檔；之後 1 檔是預告" in h
            and r[0] == "聯發科　11/23 除權息　現金股利見公司公告" and r[1] == "台積電　11/23 除息　現金股利 4.9524 元　估計可領 7,428 元"
            and r[2].endswith("　11/23 除息　配息 0.5 元　估計可領 1,000 元") and r[3].startswith("勤益控　12/03 除息") and r[3].endswith("試算 →")
            and bad[0].endswith('title="12/23 除權息，漲跌是和參考價比">權息</i>') and bad[1] == "")


# ── R906：過了除權息日的預告（route 那一行；個股頁那一行） ──
def check_past(app=APP, stk=STK):
    a = next((l for l in app.splitlines() if "（R906）" in l), "")
    b = next((l for l in stk.splitlines() if "（R906）" in l), "")
    o = _node(_grab(app, "twParts") + "\nconst App = { now: () => new Date('2026-12-28T01:00:00+08:00'), latest: { nx: { A: ['2026-12-27'], B: ['2026-12-28'], C: ['2027-01-05'] } } };\n" + a
              + "\nlet data = { nx: [{ d: '2026-12-27' }, { d: '2026-12-28' }] }; const raw = data;\n" + b + "\nconst n = data.nx.length; App.latest = null;\n" + a
              + "\nconsole.log(JSON.stringify([n, raw.nx.length]));" if a and b else "")
    p = _node(_grab(app, "twParts") + "\nconst App = { now: () => new Date('2026-12-28T01:00:00+08:00'), latest: { nx: { A: ['2026-12-27'], B: ['2026-12-28'], C: ['2027-01-05'] } } };\n" + a + "\nconsole.log(JSON.stringify(Object.keys(App.latest.nx)));")
    return bool(a and b) and (o is None or o == [1, 2] and p == ["B", "C"]) and a in _grab(app, "route") and stk.index("  const limTxt = ") < stk.index(b)


# ── R908～R911：事件卡 ──
def check_ev(app=APP):
    d = T47.DATE
    o = _node("const HL_KINDS = { s3: 1 }, App = { latest: { date: '2026-12-24' } };\n" + _grab(app, "evNew") + """
console.log(JSON.stringify([{ ntc: 1 }, { dsp: ['2026-12-24', 'x'] }, { dsp: ['2026-12-28', 'x'] }, { hl: [['s3', '2026-12-24']] }, { dsp: ['2026-12-23', 'x'] },
  { hl: [['s3', '2026-12-23']] }, { hl: [['zz', '2026-12-24']] }, { mnr: ['2026-12-24', 1] }].map(evNew)));""")
    if o is None:
        return True
    h, mob = _watch(app, ["2330", "1437", "2881"]), _watch(app, ["2330", "1437", "2881"], extra="window.matchMedia = () => ({ matches: true });")
    old = _watch(app, ["2330"], extra="window.matchMedia = () => ({ matches: true });")
    if "ERR" in (h, mob, old):
        return False
    e = T56._ev(h)
    code = lambda s: re.findall(r'<a class="al-row" href="#/stock/(\w+)">', s)
    new, _, prev = e.partition('<div class="al-grp"><h3>11/30 有重大訊息')   # 第 233 輪 R1288：最新發言日有公告的自成一段
    sub = re.findall(r'<a href="#/stock/1437/mn"(?: title="([^"]*)")?>([^<]*)</a>', prev)
    return (o == [True] * 4 + [False] * 4 and code(new) == ["2881"] and code(prev) == ["1437", "2330"] and "11/23 新出現　" in new and d == "2026-11-23"
            and 'ev-box" open>' in e and 'ev-box">' in mob and 'ev-box" open>' in old and "11/23 沒有新出現的" in old and "w-ev" not in _watch(app, ["2454"]).replace("w-ev-l", "")
            and sub == [("主旨&lt;b&gt;0", "11/30　主旨&lt;b&gt;0"), ("主旨&lt;b&gt;1", "11/30　主旨&lt;b&gt;1"), ("", "11/30　另有 2 則")] and prev.count("只有一則</a>") == 1)


def check_today(app=APP):
    st = {"c": 10, "ch": 0.1, "p": 1.0, "n1": 0.3, "i": "x"}
    lat = {"date": T42.DATE, "flow_date": T42.DATE, "alerts": {}, "etfs": T42.LATEST["etfs"], "nx": {"1102": ["2026-12-01", "息", 1]},
           "stocks": {"1101": {**st, "n": "台泥", "ntc": 1, "xd": ["息", 1]}, "1102": {**st, "n": "亞泥", "mnr": ["2026-11-19", 1]}}}
    o = T42._run(T42.ROWS + "\n" + _grab(app, "nxKind") + "\nApp.watch = new Set(['1101', '1102']); console.log(JSON.stringify(watchToday(App.latest, rows)));", app, T42.TOOLS, latest=lat)
    return o is None or ("11/20 新出現：台泥；處置／注意 1 檔、重大訊息 1 檔 →" in o and "11/20 台泥 除息；12/01 亞泥 除息 →" in o)


# ── R912：淨值比位置 ──
def check_pbp(app=APP):
    l = next((l for l in app.splitlines() if "第 156 輪 F156-6" in l), "")
    o = _node("const f = x => { " + l.split("//")[0] + " return x.pbp; };\nconsole.log(JSON.stringify([f({ cap: 1, pbp: 6 }), f({ cap: 0, pbp: 6 }), f({ cap: null, pbp: 7 })]));")
    return bool(l) and l in _grab(app, "screenRow") and (o is None or o == [None, 6, 7])


CHECKS = [("app", check_nx), ("app", check_past), ("app", check_ev), ("app", check_today), ("app", check_pbp), ("exp", check_export), ("stk", check_head), ("stk", check_legend)]


def test_rules():
    for _, f in CHECKS:
        assert f(), f.__name__


def test_real():
    L = json.loads((DATA / "latest.json").read_text(encoding="utf-8")) if (DATA / "latest.json").exists() else None
    xs = {c: s["xd"] for c, s in {**(L or {}).get("stocks", {}), **((L or {}).get("etfs") or {}).get("rows", {})}.items() if "xd" in s}
    if not xs:
        print("  （資料日沒有除權息或還沒重新匯出，略過）")
    for c, x in xs.items():
        d = json.loads((DATA / ("stocks" if c in L["stocks"] else "etfp") / f"{c}.json").read_text(encoding="utf-8"))
        assert x[0] in ("息", "權", "權息", "增") and any(e["d"] == L["date"] for e in d.get("ev", d.get("dv"))), c


def test_files_words():
    for f, s in (("app.js", APP), ("stock.js", STK)):
        assert f'{f}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in HTML, f
    new = "\n".join(l for s in (APP, STK, EXP, README) for l in s.splitlines() if "第 156 輪" in l or "新出現" in l or "扣掉股利後的參考價" in l)
    assert not [w for w in T56.WORDS if w in new] and len(new) > 500
    assert README.count("python3 tests/test_iter156.py ") == 1 and README.count("- 第 156 輪") == 1


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("參考價和昨收相同還寫不是", check_head, STK, "pfmt(close - change) === pfmt(exLast.p) ?", "false ?"), ("除息當天沒成交就不寫", check_head, STK, "pd && e.d > pd", "0 && e.d > pd"),
        ("股票除息日又寫不比價", check_head, STK, "|| !!(!data.ev && dvLast)", "|| !!dvLast"), ("昨收寫成參考價", check_head, STK, "exLast ? exLast.p : change", "change"),
        ("ETF 除息日收平又寫 0", check_legend, STK, "P.ch?.[i] || null : P", "P.ch?.[i] : P"), ("減資也標", check_export, EXP, ' and e["t"] in ("息", "權", "權息")', ""),
        ("現金沒取 4 位", check_export, EXP, "round(c + 1e-9, 4)", "c"), ("沒拆開現金寫 0", check_export, EXP, "c if c is None else", "0 if c is None else"),
        ("當天的沒排前面", check_nx, APP, "T.concat(W).map(", "W.concat(T).map("), ("當天也有試算", check_nx, APP, "(day ? '' : `", "(0 ? '' : `"), ("沒有小標", check_nx, APP, "(s.xd ? `<i", "(0 ? `<i"),
        ("當天的預告先刪", check_past, APP, "[0] < twParts(App.now()).date) delete", "[0] <= twParts(App.now()).date) delete"),
        ("重大訊息算新出現", check_ev, APP, "return !!s.ntc ||", "return !!s.mnr || !!s.ntc ||"), ("即將處置不算", check_ev, APP, "s.dsp?.[0] >= d", "s.dsp?.[0] === d"),
        ("手機沒收合", check_ev, APP, "!(evN.length && window", "!(0 && window"), ("主旨沒處理符號", check_ev, APP, "　${esc(x[3])}` : `>", "　${x[3]}` : `>"), ("主旨全列", check_ev, APP, "m.slice(0, 3)", "m"),
        ("今日卡沒寫新出現", check_today, APP, "W.filter(c => L.stocks[c] && evNew(L.stocks[c]))", "[]"), ("沒清淨值比位置", check_pbp, APP, "if (x.cap === 1) x.pbp = null;", ""),
    ]
    miss = [n for n, f, s, a, b in rows if f(_mut(s, a, b))]
    assert not miss, miss
    assert not check_past(stk=_mut(STK, "n.d >= twParts(App.now()).date) }", "true) }"))
    print(f"  反證 {len(rows) + 1} 項都擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("✅", name)
