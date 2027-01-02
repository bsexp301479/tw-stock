"""第 56 輪（不連網、不連資料庫）：自選與選股的近期重大訊息（F56-1～F56-4）、停止交易不輸出當沖（D278）、「即將除息」欄不上色（D287）。
匯出測純函式（mn_recent、dt_stock）與原始碼字串；畫面取出 app.js 的函式在 node 執行（沿用 test_iter35／42／47 的 harness，node 14 可跑）。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter56.py
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter34 as T  # noqa: E402
import test_iter35 as T35  # noqa: E402
import test_iter42 as T42  # noqa: E402
import test_iter47 as T47  # noqa: E402
import test_iter53 as T53  # noqa: E402
import test_iter55 as T55  # noqa: E402

D = t3.D
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, HTML, README, ITER = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/index.html", "README.md", "docs/iterations/README.md"))
TOOLS = T47.TOOLS
_grab, _grab_py, _fn, _mut = T35._grab, T53._grab_py, T53._fn, T53._mut
WORDS = {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "亮點", "建議", "低估", "高估", "便宜", "價值陷阱",
         "穩定配息", "划算", "填息機率", "貼息", "存股", "配息穩定", "高息", "攤平", "加碼", "解套", "回本", "套牢", "停損", "停利", "目標價", "獲利了結",
         "熱", "冷", "過熱"} | T55.ADVICE | {"利多", "利空", "消息面", "重要", "熱門"}
LMN = {"d": "2026-11-30"}


def _node(js):
    """node 執行；反證可能讓程式丟例外 → "ERR"（檢查失敗），沒有 node → None（略過）。"""
    try:
        return T._node(js)
    except subprocess.CalledProcessError:
        return "ERR"


# ─── 匯出 mn_recent（驗收 1～3）──────────────────────────────────
def check_recent(src=EXP):
    f = _fn(export, src, "mn_recent")
    r = lambda *ds: [[d, "17:28", "x"] for d in ds]
    rows = {"A": r("2026-11-30", "2026-11-24"), "B": r("2026-11-23"), "C": r("2026-12-01", "2026-11-29"), "E": r("2026-11-27", "2026-11-27", "2026-11-20")}
    return (f(rows, LMN) == {"A": ["2026-11-30", 2], "C": ["2026-12-01", 2], "E": ["2026-11-27", 2]}   # 11/24 算、11/23 不算、較晚的日子算、同一時間兩則都算
            and f(rows, None) == {} and f({}, LMN) == {} and f({"B": r("2026-11-23")}, LMN) == {})


def test_recent():
    assert check_recent()


# ─── 匯出 snapshot、不改的函式（驗收 4、5）─────────────────────────────
HASH = {"mn_export": "286ed6b76f12", "news_note": "94f73dc9fd66", "_load_news": "21ceb6a626b9"}   # 改前（HEAD 3863619）的原始碼 sha1


def check_snapshot(src=EXP):
    i = src.index("    mn_base, mn_rows, mn_latest = mn_export(")
    return ('            **({"hl": hl} if hl else {}),\n'
            '            **({"mnr": mn_r[code]} if code in mn_r else {}),     # 第 56 輪 F56-1：[最近發言日, 近 7 天則數]（0 則不輸出）\n        }\n' in src
            and src[src.index("\n", i) + 1:].startswith("    mn_r = mn_recent(mn_rows, mn_latest)                       # 第 56 輪 F56-1")
            and src.index("\ndef news_note(") < src.index("\ndef mn_recent(") < src.index("\ndef _load_dt(")
            and all(hashlib.sha1(_grab_py(src, n).encode()).hexdigest()[:12] == h for n, h in HASH.items())
            and export.SCREEN_KEYS == T55.export.SCREEN_KEYS)


def test_snapshot():
    assert check_snapshot()


# ─── D278 dt_stock（驗收 10）─────────────────────────────────────
def check_dt(src=EXP):
    f = _fn(export, src, "dt_stock")
    days = [D(11, 24 + i) for i in range(5)]
    vol, rows = [10000] * 5, {d: (2000, 1, 1, 0) for d in days}
    a, b, c = f(days[:3], vol[:3], rows, (days[3], 1)), f(days, vol, rows, (days[-1], 1)), f(days, vol, rows, (days[2], 1))
    return (a is None and b["r"] == 20.0 and b["d"] == str(days[-1]) and c["d"] == str(days[2]) and c["dd"] == [str(d) for d in days[:3]]
            and "    if not ix or d_[-1] < d:                                   # 第 56 輪 D278（R132）" in src)


def test_dt():
    assert check_dt()


# ─── 自選頁事件卡（驗收 14～19）───────────────────────────────────
BEFORE = [   # 把本輪的自選卡改動還原成改前，用來比對「沒有 mnr 的輸出和改前逐字相同（只換標題）」
    ("s.hl || s.dsp || s.ntc || s.mnr);               // 第 25 輪 D25-09：自選股的近期新訊號、處置／注意；第 56 輪 F56-2：近 7 天重大訊息",
     "s.hl || s.dsp || s.ntc);                        // 第 25 輪 D25-09：自選股的近期新訊號、處置／注意"),
    ("<h2>近期新訊號、處置／注意、重大訊息</h2>", "<h2>近期新訊號、處置／注意</h2>"),
    ("${s.mnr ? `${s.hl ? '　' : ''}<span class=\"small nw\">重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）</span>` : ''}", ""),
    ("${ev.some(([, s]) => s.mnr) ? `。重大訊息 = 近 7 天（到 ${md(App.latest.mn.d)} 發言日為止）"
     "公開資訊觀測站的公告則數，含更正與補充，不分類；主旨只列 ${md(App.latest.mn.d)} 的，每檔最多 2 則，其他請點股票看。官方當天的公告隔天才收到，所以不算新出現；本站沒收到的日子不會算入` : ''}", ""),
]
NOTE = ('。重大訊息 = 近 7 天（到 11/30 發言日為止）公開資訊觀測站的公告則數，含更正與補充，不分類；'
        '主旨只列 11/30 的，每檔最多 2 則，其他請點股票看。官方當天的公告隔天才收到，所以不算新出現；本站沒收到的日子不會算入')


def _lat(mnr):
    lat = json.loads(json.dumps(T47.LATEST))
    lat["mn"] = LMN
    lat["stocks"]["1437"]["hl"] = [["s3", T47.DATE]]
    lat["etfs"]["rows"]["0050"]["mnr"] = ["2026-11-30", 9]   # ETF 不會有 mnr；放了也不出現在事件卡（R131）
    lat["stocks"]["2881"]["ntc"], lat["alerts"] = 1, {"n": [["2881", "測試原因"]]}   # QA56-01：注意原因在重大訊息段之後
    if mnr:
        for c, v in {"2330": ["2026-11-26", 3], "1437": ["2026-11-30", 5], "2881": ["2026-12-01", 1]}.items():
            lat["stocks"][c]["mnr"] = v
    return lat


def _ev(h):
    i = h.find('<div class="card w-ev">')
    return "" if i < 0 else h[i:h.index('<div class="muted small w-tip">', i)]


def _rows(card):
    return dict(re.findall(r'<a class="al-row" href="#/stock/(\w+)">(.*?)</a>', card))


def check_watch(app=APP):
    W = ["2330", "2454", "1437", "2881", "0050"]
    old = app
    for a, b in BEFORE:
        old = old.replace(a, b, 1)
    js = """const out = {}, W = %s, A = %s, B = %s;
out.a = run(W, {}, null, A); out.b = run(W, {}, null, B); out.c = run(['2330', '0050'], {}, null, B);
console.log(JSON.stringify(out));""" % (json.dumps(W), json.dumps(_lat(True), ensure_ascii=False), json.dumps(_lat(False), ensure_ascii=False))
    o = _run_watch(js, app)
    p = _run_watch(js, old)
    if o is None:
        return True
    if "ERR" in (o, p):
        return False
    a, b, c = _ev(o["a"]), _ev(o["b"]), _ev(o["c"])
    r = _rows(a)
    return (a.startswith('<div class="card w-ev"><div class="sec-h"><h2>近期新訊號、處置／注意、重大訊息</h2><span class="muted small">只描述發生了什麼，不代表之後的走勢</span></div>')
            and list(r) == ["2881", "1437", "2330"]                                                         # 第 156 輪：當天新出現（注意股）在前，段內自選順序；2454 沒有事件不出現
            and r["2330"].endswith('</b>　<span class="small nw">重大訊息 3 則（最近 11/26）</span>')             # 沒有 hl：不加第二個全形空白
            and r["1437"].endswith('</b>　　<span class="small nw">重大訊息 5 則（最近 11/30）</span>')          # 有 hl：前面一個全形空白
            and '<span class="small nw">重大訊息 1 則（最近 12/01）</span><div class="muted small al-why">注意：測試原因</div>' in r["2881"] and "處置" in r["2881"]
            and a.count("<div") == a.count("</div>")                                                          # QA56-01：說明在卡片內、標籤成對
            and a.endswith(NOTE + "</div></details></div>\n      ") and a.count(NOTE) == 1 and "重大訊息 9 則" not in o["a"]
            and NOTE not in b and o["b"] == p["b"].replace("<h2>近期新訊號、處置／注意</h2>", "<h2>近期新訊號、處置／注意、重大訊息</h2>")
            and c == "" and o["c"] == p["c"])


def _run_watch(js, app):
    try:
        return T47._watch(js, app)
    except subprocess.CalledProcessError:
        return "ERR"


def test_watch():
    assert check_watch()


# ─── 今日頁我的自選（驗收 20、21）──────────────────────────────────
def check_today(app=APP):
    st = {"c": 10, "ch": 0.1, "p": 1.0, "n1": 0.3, "i": "x"}
    lat = {"date": T42.DATE, "flow_date": T42.DATE, "alerts": {}, "etfs": json.loads(json.dumps(T42.LATEST["etfs"])), "stocks": {
        "1101": {**st, "n": "台泥", "hl": [["s3", T42.DATE]], "mnr": ["2026-11-30", 2]}, "1102": {**st, "n": "亞泥", "dsp": [T42.DATE, "2026-11-30"]},
        "1103": {**st, "n": "嘉泥"}, "1104": {**st, "n": "環泥"}, "1108": {**st, "n": "幸福"}, "1109": {**st, "n": "信大", "mnr": ["2026-11-24", 1]},
        "1110": {**st, "n": "東泥", "mnr": ["2026-11-27", 4]}}}
    lat["etfs"]["rows"]["0056"]["mnr"] = ["2026-11-30", 1]
    try:
        o = T42._run(T42.ROWS + """
const out = {};
App.watch = new Set(['0056', '1101', '1102', '1103', '1104', '1108', '1109', '1110']); out.all = watchToday(App.latest, rows);
App.watch = new Set(['1110']); out.one = watchToday(App.latest, rows);
App.watch = new Set(['1103', '0056']); out.none = watchToday(App.latest, rows);
console.log(JSON.stringify(out));""", app, TOOLS, latest=lat)
    except subprocess.CalledProcessError:
        return False
    if o is None:
        return True
    return ('<a class="w-ev-l" href="#/watch/ev">11/20 新出現：台泥、亞泥；近期新訊號 1 檔、處置／注意 1 檔、重大訊息 3 檔 →</a>' in o["all"]   # 第 6～8 檔也算；ETF 不算
            and '<a class="w-ev-l" href="#/watch/ev">重大訊息 1 檔 →</a>' in o["one"] and "w-ev-l" not in o["none"])


def test_today():
    assert check_today()


# ─── 選股（驗收 22～27）──────────────────────────────────────────
COND = ("  { id: 'mnd', g: '基本面', label: '近 {v} 天有重大訊息', opts: [1, 3, 7], def: 3, f: (x, v) => isNum(x.mna) && x.mna < v, cols: ['mn'], "
        "title: '公開資訊觀測站的重大訊息（含更正、補充，不分類）；天數為日曆天，以本站最新一個交易日的發言日為終點（同今日頁重大訊息卡），1 天 = 只看那一天；"
        "官方當天的公告隔天才收到；本站沒收到的日子不會算入' },   // 第 56 輪 F56-4（R127～R130）\n")


def check_row(app=APP):
    S = {"d": "2026-12-01", "rows": {}}
    o = _node("\n".join(_grab(app, n) for n in T35.NAMES) + "\nconst App = { screen: { rmd: {}, fqd: {} }, latest: { mn: %s } };\n" % json.dumps(LMN) + """
const S = %s, out = {}, M = { A: ['2026-11-26', 3], B: ['2026-11-30', 5], C: ['2026-12-01', 1] }, [h, g, f, dir] = SCR_COLS.mn;
for (const c of ['A', 'B', 'C', 'Z']) { const x = screenRow(c, Object.assign({ c: 1 }, M[c] ? { mnr: M[c] } : {}), S); out[c] = ['mna' in x ? x.mna : 'u', g(x) == null ? null : f(g(x), x)]; }
out.noS = screenRow('A', { c: 1, mnr: M.A }, null).mna; out.col = [h, dir];
delete App.latest; out.noL = 'mna' in screenRow('Z', { c: 1 }, S); out.noL2 = 'mna' in screenRow('A', { c: 1, mnr: M.A }, S);
console.log(JSON.stringify(out));""" % json.dumps(S))
    if o is None:
        return True
    return (o not in ("ERR",) and o["A"] == [4, '11/26<span class="sub2">近 7 天 3 則</span>'] and o["B"] == [0, '11/30<span class="sub2">近 7 天 5 則</span>']
            and o["C"][0] == 0 and o["Z"] == ["u", None] and o["noS"] == 4 and o["col"] == ["重大訊息", 1] and o["noL"] is False and o["noL2"] is False)


def check_cond(app=APP):
    nxd = T47_nxd(app)
    if app[app.index(nxd) + len(nxd):].split("\n", 1)[1].split("\n", 1)[0] + "\n" != COND or COND not in app:
        return False
    if not app.index(nxd) < app.index(COND) < app.index("  { id: 'pb', g: '基本面'"):
        return False
    line = app[app.index(COND):app.index("   // 第 56 輪 F56-4（R127～R130）", app.index(COND))]
    o = _node("\n".join(_grab(app, n) for n in ("isNum", "scrParse")) + f"\nconst SCREEN_CONDS = [\n{line}\n];\nconst c = SCREEN_CONDS[0];" +
              "\nconsole.log(JSON.stringify([[1, 3, 7].map(v => [0, 1, 2, 3, 6, 7, null, undefined].filter(a => c.f({ mna: a }, v))), "
              "scrParse('mnd=3'), c.def, c.g]));")
    if o is None:
        return True
    return o not in ("ERR",) and o == [[[0], [0, 1, 2], [0, 1, 2, 3, 6]], {"mnd": 3}, 3, "基本面"]


def T47_nxd(app):
    return re.search(r"^  \{ id: 'nxd', .*\},   // 第 49 輪 F47-12（R71）$", app, re.M).group(0)


def check_color(app=APP):
    m = re.search(r"\.includes\(k\) \|\| k === 'dv' \? '' : cls\(v\)", app)
    seg = app[app.rindex("[", 0, m.start()):m.start()]
    return ("['s', 'fs', 'ts', 'nh', 'nl', 'rh', 'r3', 'vr', 'dtr', 'dtr20', 'dtl', 'a20', 'sr', 'mu', 'ld', 'pe', 'pb', 'hd', 'nx', 'mn', 'pbp', 'gm', 'eh', 'roe', 'dr', 'lb', 'lp', 'mc', 'to', 'dvs']" == seg
            and "  mn: ['重大訊息', x => x.mna, (v, x) => md(x.mnr[0]) + '<span class=\"sub2\">近 7 天 ' + x.mnr[1] + ' 則</span>', 1],   // 第 56 輪 F56-4" in app
            and app.index("  nx: ['即將除息'") < app.index("  mn: ['重大訊息'") < app.index("  mc: ['市值'"))


def test_screen():
    assert check_row() and check_cond() and check_color()


# ─── 實際資料（驗收 7、24、25；PG export 之前沒有 mnr → 略過）──────────────────
def test_data():
    p = ROOT / "site" / "data" / "latest.json"
    if not p.exists():
        return
    L = json.loads(p.read_text(encoding="utf-8"))
    M = {c: s["mnr"] for c, s in L["stocks"].items() if "mnr" in s}
    if not M or not L.get("mn"):
        print("  （latest.json 還沒有 mnr，略過）")
        return
    d = L["mn"]["d"]
    linked = {r[0] for r in L["mn"]["r"] if r[0] in L["stocks"]}
    assert all(c in M and M[c][0] >= d for c in linked)                                          # 今日頁有連結的代號都是「近 1 天」
    assert all(isinstance(v[1], int) and v[1] >= 1 and len(v) == 2 for v in M.values())
    print(f"  latest.mn.d {d}：mnr {len(M)} 檔、{sum(v[1] for v in M.values())} 則；近 1 天 {sum(v[0] >= d for v in M.values())} 檔（今日卡有連結 {len(linked)}）")


# ─── 檔案、用詞、文件（驗收 28～31）────────────────────────────────
def check_files(app=APP, html=HTML):
    v = re.search(r'app\.js\?v=(\w+)"', html).group(1)
    return (v == hashlib.sha1(app.encode()).hexdigest()[:8] and html.count("https://") == 2
            and all(f"{n}?v={h}" in html for n, h in (("app.css", "fe61a4df"), ("stock.js", "ad2469f5"), ("tools.js", "bb119083"),
                                                      ("help.js", "98bd69f4"), ("compare.js", "2c25fbfe"))))


def _new_lines(exp=EXP, app=APP):
    seg = [l for s in (exp, app) for l in s.splitlines() if "第 56 輪" in l or "mnr" in l or "處置／注意、重大訊息" in l]
    seg += [_grab_py(exp, "mn_recent"), _grab_py(exp, "dt_stock")]
    seg += [l for l in README.splitlines() if l.startswith("- 第 56 輪自選與選股") or l.startswith("python3 tests/test_iter56.py")]
    return "\n".join(seg)


def check_words(exp=EXP, app=APP):
    seg = _new_lines(exp, app)
    bad = [w for w in WORDS if w in seg]
    if "注意" in seg.replace("處置／注意", "").replace("注意：${esc(r)}", "").replace("當天列為注意股", ""):
        bad.append("注意")
    if any(x in seg for x in (".at(", "replaceAll", "||=", "&&=", "??=")):
        bad.append("node14")
    return bad


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert "python3 tests/test_iter56.py                     # 第 56 輪測試（近 7 天重大訊息匯出、自選卡、今日小卡、選股條件、停止交易不輸出當沖）" in README
    assert README.index("python3 tests/test_iter55.py") < README.index("python3 tests/test_iter56.py")
    line = next(l for l in README.splitlines() if l.startswith("- 第 56 輪自選與選股的近期重大訊息："))
    assert "`mnr` = [最近發言日, 近 7 天則數]" in line and line.endswith("不再輸出當沖段。")
    assert README.index("- 第 55 輪個股當沖比率") < README.index(line)
    assert "- 第 56 輪（2026-12-02 使用者照建議選 F53-延伸a＋b 自選與選股的近期重大訊息＋D278，五角色）" in ITER


# ─── 反證 ───────────────────────────────────────────────────────
MNR = "${s.mnr ? `${s.hl ? '　' : ''}<span class=\"small nw\">重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）</span>` : ''}"   # QA56-01
WHY = "${r ? `<div class=\"muted small al-why\">注意：${esc(r)}</div>` : ''}"


def test_contrast():
    rows = [
        ("7 天寫成 days=7", check_recent, EXP, "timedelta(days=6))\n    return {c: [r[0][0], n]", "timedelta(days=7))\n    return {c: [r[0][0], n]"),
        (">= 改 >（期間第一天不算）", check_recent, EXP, "sum(x[0] >= w for x in r)", "sum(x[0] > w for x in r)"),
        ("0 則也輸出", check_recent, EXP, "if (n := sum(x[0] >= w for x in r))}", "if (n := sum(x[0] >= w for x in r)) is not None}"),
        ("mn 為 None 仍輸出", check_recent, EXP, '    if not mn:\n        return {}\n    w = str(', '    if not mn:\n        mn = {"d": "2026-11-30"}\n    w = str('),
        ("同一時間多則只算一則", check_recent, EXP, "{c: [r[0][0], n] for c, r", "{c: [r[0][0], min(n, 1)] for c, r"),
        ("snapshot 沒加 mnr", check_snapshot, EXP, '            **({"mnr": mn_r[code]} if code in mn_r else {}),', "           "),
        ("改了 mn_export", check_snapshot, EXP, "    w = latest_date - timedelta(days=29)\n    base", "    w = latest_date - timedelta(days=30)\n    base"),
        ("D278 還原成 if not ix:", check_dt, EXP, "    if not ix or d_[-1] < d:", "    if not ix:"),
        ("D278 寫成 <=（當天有行情也不輸出）", check_dt, EXP, "    if not ix or d_[-1] < d:", "    if not ix or d_[-1] <= d:"),
        ("ev 篩選拿掉 s.mnr", check_watch, APP, "s.hl || s.dsp || s.ntc || s.mnr);", "s.hl || s.dsp || s.ntc);       "),
        ("說明沒有 mnr 也顯示", check_watch, APP, "${ev.some(([, s]) => s.mnr) ? `。", "${ev.length ? `。"),
        ("有 hl 時沒加全形空白", check_watch, APP, "${s.hl ? '　' : ''}<span class=\"small nw\">重大訊息", "<span class=\"small nw\">重大訊息"),
        ("重大訊息段移到注意原因之後", check_watch, APP, MNR + WHY, WHY + MNR),
        ("說明前多關一個 </div>", check_watch, APP, "開始處置${ev.some(", "開始處置</div>${ev.some("),
        ("標題沒改", check_watch, APP, "<h2>近期新訊號、處置／注意、重大訊息</h2>", "<h2>近期新訊號、處置／注意</h2>"),
        ("今日小卡拿掉重大訊息", check_today, APP, ", m && `重大訊息 ${m} 檔`, (n", ", (n"),
        ("今日小卡只數前 5 檔", check_today, APP, "const m = S.filter(s => s.mnr).length;", "const m = S.slice(0, 5).filter(s => s.mnr).length;"),
        ("mna 沒有取 Math.max(0, …)", check_row, APP, "x.mna = Math.max(0, Math.round(", "x.mna = (Math.round("),
        ("screenRow 先讀 App.latest.mn", check_row, APP, "if (x.mnr && App.latest?.mn) x.mna", "if (App.latest.mn && x.mnr) x.mna"),
        ("條件 < 改 <=", check_cond, APP, "isNum(x.mna) && x.mna < v", "isNum(x.mna) && x.mna <= v"),
        ("沒加 mnd 條件", check_cond, APP, COND, ""),
        ("'mn' 不在不上色清單", check_color, APP, "'nx', 'mn', 'pbp'", "'nx', 'pbp'"),
        ("D287：'nx' 不在不上色清單", check_color, APP, "'hd', 'nx', 'mn'", "'hd', 'mn'"),
        ("?v= 沒更新", lambda h: check_files(APP, h), HTML, "app.js?v=", "app.js?v=0"),
        ("用詞（清單中的任一詞）", lambda a: check_words(EXP, a) == [], APP, "含更正與補充，不分類；", f"含更正與補充，不分類，{sorted(WORDS)[0]}；"),
        ("用詞（新段落寫注意）", lambda a: check_words(EXP, a) == [], APP, "其他請點股票看。", "主旨請注意。"),
    ]
    for name, check, src, old, new in rows:
        bad = _mut(src, old, new)
        try:
            ok = check(bad) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
