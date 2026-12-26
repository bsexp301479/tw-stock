"""第 64 輪（不連網、不連資料庫）：自選頁小項（F64-1 基本面加上市櫃日期、F64-2 表現與基本面加重大訊息、F64-3 選股資料日行加重大訊息終點日）。
取出 app.js 的函式在 node 執行（沿用 test_iter32 的 harness，node 14 可跑）；改前原始碼由現行原始碼把 3 處換回去重建，雜湊須等於改前 app.js。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter64.py
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter32 as T32  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, HTML, README, ITER = (SRC(p) for p in ("site/app.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut = T32._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]
WORDS = T61.WORDS | {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "保證", "穩賺", "建議", "便宜", "亮點",
                     "低估", "高估", "跑贏", "跑輸", "贏過", "輸給", "領先", "落後", "超額報酬"}

# ─── 逐字（02-pm.md 二之一）；OLD_* = 改前 ──────────────────────────────────
OLD_V, NEW_V = "4869ad6b", "34eb009e"            # 改前、本輪套用後的 app.js sha1 前 8 碼
HASH = {"SCR_COLS": "c3f3ba92a72a", "screenTable": "46d1021d6c85", "screenRow": "c387f051d377", "SCREEN_CONDS": "459bbe0ad602",
        "renderWatch": "7bc67e6a02ce", "etfWatchTable": "c2d52da39d46", "etfWatchPerf": "543253584962", "holdTable": "6b382ab11db6"}   # 改前
WC = ("const WATCH_COLS = { perf: ['r5', 'r20', 'r60', 'hd', 'b20', 'mn'], chip: ['n20', 'm5p', 'mu', 'l5', 'lp', 'kh4', 'fh'], fund: ['ry', 'ey', 'pe', 'dy', 'pbp', 'ld', 'mn'] };   "
      "// 第 64 輪 F64-1、F64-2：加上市櫃日期、重大訊息（欄定義沿用 SCR_COLS）\n")
OLD_WC = "const WATCH_COLS = { perf: ['r5', 'r20', 'r60', 'hd', 'b20'], fund: ['ry', 'ey', 'pe', 'dy', 'pbp'] };\n"
MN = ("  const mn = App.latest?.mn ? `；重大訊息 = 近 7 天（到 ${md(App.latest.mn.d)} 發言日為止）公開資訊觀測站的公告則數，日期是最近一則的發言日` : '';"
      "   // 第 64 輪 F64-2\n")
CAP_F = "營收、EPS 為各股最新一期，和欄名的月份、季別不同時另外標示；淨值比位置 = 近一年中淨值比小於或等於今天的天數比例（越低越接近一年最低）"
FUND = f"    : `{CAP_F}；上市櫃日期 = 官方上市、上櫃日期（目前所在市場），滿幾年以 ${{md(S.d)}} 計算`}}${{wc === 'chip' ? '' : mn}}</div>` +\n"
OLD_FUND = f"    : '{CAP_F}'}}</div>` +\n"
FIN = "${finMixed(S) ? '（財報公布期間，各股季別不同）' : ''}"
INS = "${L.mn ? `｜重大訊息 發言日到 ${md(L.mn.d)}` : ''}"
CAP_P = "報酬、乖離為 12/04 收盤；距 52 週高 = (52 週高 − 收盤) ÷ 52 週高"
CAP_MN = "；重大訊息 = 近 7 天（到 12/03 發言日為止）公開資訊觀測站的公告則數，日期是最近一則的發言日"
CAP_LD = "；上市櫃日期 = 官方上市、上櫃日期（目前所在市場），滿幾年以 12/04 計算"
README_T = "python3 tests/test_iter64.py                     # 第 64 輪測試（自選表現、基本面加重大訊息與上市櫃日期，選股資料日行重大訊息日）"
README_R = ("- 第 64 輪自選頁小項：自選頁「表現」欄組最後加「重大訊息」，「基本面」欄組最後加「上市櫃日期」「重大訊息」（欄位與格式同選股頁，"
            "資料取自既有的 latest.json mnr 與 screen.json ld）；選股頁資料日那一行尾端加「重大訊息 發言日到 M/D」。不改匯出、不需重新 export。")
ITER_H = "- 第 64 輪（2026-12-05 自動多輪選自選頁小項：F60-延伸a、F56-延伸c、F56-延伸b，五角色）。"


def old_src(app=APP):
    """把本輪 3 處換回改前；任何一處找不到（或不只一處）就丟錯。"""
    for new, old in ((WC, OLD_WC), (MN, ""), (FUND, OLD_FUND), (FIN + INS + "</div>\n", FIN + "</div>\n")):
        assert app.count(new) == 1, new
        app = app.replace(new, old)
    return app


# ─── 假資料（12/04 匯出的抽樣，驗收 4～8、31～32）──────────────────────────────
ST = {**T32.ST, "c": 100, "p": 1.0, "h52": 120}
STOCKS = {"2889": {**ST, "n": "國票金", "mnr": ["2026-12-03", 15]}, "2330": {**ST, "n": "台積電"}, "7889": {**ST, "n": "新上市"},
          "6994": {**ST, "n": "六九", "mnr": ["2026-11-27", 2]}, "9999": {**ST, "n": "無日期", "mnr": ["2026-12-02", 5]}}
LD = {"2889": "2002-03-26", "2330": "1994-09-05", "7889": "2026-12-01", "6994": "2025-01-15", "9999": None}
S = {"d": "2026-12-04", "fd": "2026-12-04", "md": {"TWSE": "2026-12-04", "TPEx": None}, "rmd": {"202611": 900, "202610": 800},
     "fqd": {"202603": 1000, "202602": 900}, "rows": {c: {"r5": 1.2, "r20": -2, "r60": None, "b20": 0.5, "ry": 3.1, "rm": 202611, "fq": 202603,
                                                           "ey": 5, "pbp": 40, "cap": 0, "ld": LD[c]} for c in LD}}
W = ["2889", "2330", "7889", "6994", "9999"]


def _js(app, body):
    return "\n".join(_grab(app, n) for n in T32.NAMES) + T32.HARNESS + 'const holdLoad = () => ({});' + body


def _tables(app, mn=True, stocks=STOCKS):
    L = {**T32.LATEST, "date": "2026-12-04", "stocks": stocks, **({"mn": {"d": "2026-12-03"}} if mn else {})}
    return _node(_js(app, f"""App.latest = {json.dumps(L, ensure_ascii=False)}; App.screen = {json.dumps(S, ensure_ascii=False)};
const list = {json.dumps(W)}.map(c => [c, App.latest.stocks[c]]);
console.log(JSON.stringify({{ perf: watchColTable(list, 'perf'), fund: watchColTable(list, 'fund') }}));"""))


def _rows(h):
    return {r.split('"')[1]: "<tr data-code=" + r[:r.index("</tr>") + 5] for r in h.split("<tr data-code=")[1:]}


def check_cols(app=APP):
    a, b, c, o = _tables(app), _tables(app, mn=False), _tables(app, stocks={k: {x: y for x, y in v.items() if x != "mnr"} for k, v in STOCKS.items()}), _tables(old_src(APP))
    if a is None:
        return True
    if "ERR" in (a, b, c):
        return False
    td = lambda v: f'<td class="num ">{v}</td>'
    sub = lambda x, y: td(f'{x}<span class="sub2">{y}</span>')
    MNC = {"2889": sub("12/03", "近 7 天 15 則"), "2330": td("--"), "7889": td("--"), "6994": sub("11/27", "近 7 天 2 則"), "9999": sub("12/02", "近 7 天 5 則")}
    LDC = {"2889": sub("2002/03/26", "滿 24 年"), "2330": sub("1994/09/05", "滿 32 年"), "7889": sub("2026/12/01", "未滿 1 年"),
           "6994": sub("2025/01/15", "滿 1 年"), "9999": td("--")}
    ok = [WC in app,
          "<th>MA20乖離</th><th>重大訊息</th></tr>" in a["perf"] and "<th>淨值比位置</th><th>上市櫃日期</th><th>重大訊息</th></tr>" in a["fund"],
          a["perf"].startswith(f'<div class="muted small tbl-cap">{CAP_P}{CAP_MN}</div><div class="tbl-wrap">'),
          a["fund"].startswith(f'<div class="muted small tbl-cap">{CAP_F}{CAP_LD}{CAP_MN}</div><div class="tbl-wrap">'),
          b["perf"].startswith(f'<div class="muted small tbl-cap">{CAP_P}</div>') and b["fund"].startswith(f'<div class="muted small tbl-cap">{CAP_F}{CAP_LD}</div>'),
          all("重大訊息 =" not in b[k] and "<th>重大訊息</th>" in b[k] and "<th>重大訊息</th>" in c[k] for k in ("perf", "fund"))]
    for k in ("perf", "fund"):
        r, rb, rc = _rows(a[k]), _rows(b[k]), _rows(c[k])
        nth, nth0 = a[k].count("<th>"), o[k].count("<th>")
        ok += [list(r) == W, a[k].count("tbl-cap") == 1, 'class="sort"' not in a[k] and "data-k=" not in a[k], nth - nth0 == (1 if k == "perf" else 2),
               all(x.count("<td") == nth for x in r.values()), all(r[x].endswith(MNC[x] + "</tr>") for x in W),
               all(rb[x].endswith(td("--") + "</tr>") and rc[x].endswith(td("--") + "</tr>") for x in W)]
        if k == "fund":
            ok.append(all(r[x].endswith(LDC[x] + MNC[x] + "</tr>") for x in W))
    return all(ok)


# ─── 選股資料日行（F64-3，驗收 15～17）──────────────────────────────────────
def _line(app):
    ls = app.splitlines()
    pre = [l for l in ls if l.startswith("const mon = k =>") or l.startswith("  const mdx = d =>")]
    return "\n".join(pre), next(l for l in ls if l.startswith('      <div class="muted small">行情 ${md(S.d)}｜法人')).strip()


def _dataline(app, mn=True):
    pre, line = _line(app)
    L = {"date": "2026-12-04", **({"mn": {"d": "2026-12-03"}} if mn else {})}
    js = "\n".join(_grab(app, n) for n in ("isNum", "fmt", "md", "revMixed", "finMixed")) + f"""
const S = {json.dumps(S)}, L = {json.dumps(L)}, App = {{ screen: S }}, lag = [];
{pre}
console.log(JSON.stringify(`{line}`));"""
    return _node(js)


def check_dataline(app=APP):
    a, b, o = _dataline(app), _dataline(app, mn=False), _dataline(old_src(APP))
    if a is None:
        return True
    return "ERR" not in (a, b) and b == o and a == o[:-6] + "｜重大訊息 發言日到 12/03</div>" and o.endswith("（財報公布期間，各股季別不同）</div>")


# ─── 其他不變（驗收 18～21、24）：函式雜湊；本輪的 app.js 另外檢查「3 處換回 = 改前整檔」─────────────
def check_src(app=APP):
    try:
        old = old_src(app)
    except AssertionError:
        return False
    new = [l for l in app.splitlines() if "第 64 輪" in l] + [l for l in app.splitlines() if INS in l]
    g = _grab(app, "watchColTable")
    same = all(hashlib.sha1(_grab(app, n).encode()).hexdigest()[:12] == h for n, h in HASH.items())
    return (same and (SHA(app) != NEW_V or SHA(old) == OLD_V) and len(new) == 3 and not any(t in l for l in new for t in T61.NODE14)
            and not any(s in g for s in ("localStore", "localStorage", "sessionStorage")))


def check_same(app=APP):
    """資金組、ETF 自選表、screen.json 不存在：輸出和改前相同。"""
    def run(src):
        return _node(_js(src, f"""const S = {json.dumps(S)}; const w = ['2889', '2330', '0050'];
App.latest.stocks = {json.dumps(STOCKS, ensure_ascii=False)}; App.latest.mn = {{ d: '2026-12-03' }};
console.log(JSON.stringify({{ flow: run(w, {{ screen: S, watchCols: undefined }}), perf: run(w, {{ watchCols: 'perf' }}), fund: run(w, {{ watchCols: 'fund' }}),
  none: run(w, {{ screen: null, watchCols: 'fund' }}) }}));"""))
    a, o = run(app), run(old_src(APP))
    if a is None:
        return True
    etf = lambda h: h[h.rindex("<table", 0, h.index('data-etf="0050"')):]
    return a != "ERR" and a["flow"] == o["flow"] and a["none"] == o["none"] and etf(a["perf"]) == etf(o["perf"]) and etf(a["fund"]) == etf(o["fund"])


def test_cols_dataline_same():
    assert check_cols()
    assert check_dataline()
    assert check_src()
    assert check_same()


# ─── 檔案、用詞、文件（驗收 22、27、28）────────────────────────────────────
def check_files(html=HTML, app=APP):
    other = [f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}" for f in ("app.css", "stock.js", "tools.js", "help.js", "compare.js")]
    return (f"app.js?v={SHA(app)}" in html and f"app.js?v={OLD_V}" not in html and html.count("?v=") == 6 and all(s in html for s in other)
            and all(s in html for s in ("app.css?v=8216cc49", "stock.js?v=8531ff0b", "tools.js?v=436c7cea", "help.js?v=64d66fcc", "compare.js?v=fac0295e")))


def check_words(app=APP, readme=README, it=ITER):
    seg = [l for l in app.splitlines() if "第 64 輪" in l] + [INS, CAP_LD, CAP_MN, README_T, README_R]
    seg += [l for l in readme.splitlines() if l.startswith("- 第 64 輪") or l.startswith("python3 tests/test_iter64.py")]
    seg += [l for l in it.splitlines() if l.startswith("- 第 64 輪")]
    s = "\n".join(seg).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter63.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 63 輪 ROE、負債比多季走勢"))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 63 輪（"))
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1
            and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 64 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印示例，驗收 29）───────────────────────────────────
def test_data():
    D = ROOT / "site" / "data"
    if not ((D / "latest.json").exists() and (D / "screen.json").exists()):
        print("  （沒有 site/data/latest.json 或 screen.json，略過實際資料）")
        return
    L, R = json.loads((D / "latest.json").read_text(encoding="utf-8")), json.loads((D / "screen.json").read_text(encoding="utf-8"))
    cs = [c for c in ("2889", "7889") if c in L["stocks"] and c in R["codes"]]
    rows = {c: {k: v[R["codes"].index(c)] for k, v in R.items() if isinstance(v, list) and k != "codes"} for c in cs}
    Sx = {k: v for k, v in R.items() if not isinstance(v, list)}
    o = _node(_js(APP, f"""App.latest = {json.dumps({"date": L["date"], "stocks": {c: L["stocks"][c] for c in cs}, **({"mn": L["mn"]} if L.get("mn") else {})}, ensure_ascii=False)};
App.screen = Object.assign({json.dumps(Sx, ensure_ascii=False)}, {{ rows: {json.dumps(rows, ensure_ascii=False)} }});
console.log(JSON.stringify(watchColTable({json.dumps(cs)}.map(c => [c, App.latest.stocks[c]]), 'fund')));"""))
    if o is None or not cs:
        print("  （沒有 node 或沒有示例股票，略過實際資料）")
        return
    assert o != "ERR"
    for c, r in _rows(o).items():
        print(f"  {c} 基本面最後兩欄：" + " ; ".join(x.split(">", 1)[1].replace('<span class="sub2">', "|").replace("</span>", "") for x in r.split("</td>")[-3:-1]))


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    wc = "perf: ['r5', 'r20', 'r60', 'hd', 'b20', 'mn'], chip: ['n20', 'm5p', 'mu', 'l5', 'lp', 'kh4', 'fh'], fund: ['ry', 'ey', 'pe', 'dy', 'pbp', 'ld', 'mn']"
    rows = [
        ("表現拿掉 mn", check_cols, APP, wc, wc.replace("'b20', 'mn'", "'b20'")),
        ("基本面拿掉 mn", check_cols, APP, wc, wc.replace("'ld', 'mn'", "'ld'")),
        ("ld 放進表現組", check_cols, APP, wc, wc.replace("'b20', 'mn'", "'b20', 'ld', 'mn'")),
        ("ld 放在 mn 之後", check_cols, APP, wc, wc.replace("'ld', 'mn'", "'mn', 'ld'")),
        ("mn 放第一欄", check_cols, APP, wc, wc.replace("['r5', 'r20', 'r60', 'hd', 'b20', 'mn']", "['mn', 'r5', 'r20', 'r60', 'hd', 'b20']")),
        ("說明不判斷 latest.mn", check_cols, APP, "const mn = App.latest?.mn ?", "const mn = true ?"),
        ("說明日期用 S.d", check_cols, APP, "（到 ${md(App.latest.mn.d)} 發言日為止）公開資訊觀測站的公告則數，日期", "（到 ${md(S.d)} 發言日為止）公開資訊觀測站的公告則數，日期"),
        ("基本面沒有上市櫃日期句", check_cols, APP, "；上市櫃日期 = 官方上市、上櫃日期（目前所在市場），滿幾年以 ${md(S.d)} 計算`}", "`}"),
        ("表現也有上市櫃日期句", check_cols, APP, "÷ 52 週高${App.wIx?.(list) || ''}`\n    : wc === 'chip'", "÷ 52 週高；上市櫃日期 = 官方上市、上櫃日期（目前所在市場），滿幾年以 ${md(S.d)} 計算`\n    : wc === 'chip'"),
        ("watchColTable 傳 sort", check_cols, APP, "{ rm: true, cap: wc === 'fund' }", "{ rm: true, cap: wc === 'fund', sort: 'mn' }"),
        ("列序不照自選", check_cols, APP, "screenTable(list.map(([c, s])", "screenTable(list.slice().reverse().map(([c, s])"),
        ("SCR_COLS.mn 改字", check_cols, APP, "mn: ['重大訊息', x => x.mna", "mn: ['重大訊息（7 天）', x => x.mna"),
        ("mn 欄上色", check_cols, APP, "'nx', 'mn', 'pbp'", "'nx', 'pbp'"),
        ("F64-3 拿掉 L.mn 判斷", check_dataline, APP, "${L.mn ? `｜重大訊息", "${true ? `｜重大訊息"),
        ("F64-3 日期用 L.date", check_dataline, APP, "發言日到 ${md(L.mn.d)}", "發言日到 ${md(L.date)}"),
        ("F64-3 插在季報段之前", check_dataline, APP, "｜季報 ${Object.entries(S.fqd", INS + "｜季報 ${Object.entries(S.fqd"),
        ("改了 renderWatch", check_src, APP, "if ($('#wcolSeg')) onSeg('wcolSeg', v => { App.watchCols = v; renderWatch(); });",
         "if ($('#wcolSeg')) onSeg('wcolSeg', v => { App.watchCols = v; renderWatch(); }); "),
        ("node 14 不支援 ??=", check_src, APP, "  const mn = App.latest?.mn ?", "  App.x ??= 1; const mn = App.latest?.mn ?"),
        ("watchColTable 用 localStore", check_src, APP, "  if (!S) { loadScreen()", "  localStore('wc');\n  if (!S) { loadScreen()"),
        ("ETF 表改動", check_same, APP, "function etfWatchTable(", "function etfWatchTable(x0, "),
        ("?v= 沒更新", lambda h: check_files(h), HTML, f"app.js?v={SHA(APP)}", f"app.js?v={OLD_V}"),
        ("用詞（清單中的任一詞）", lambda s: check_words(s) == [], APP, "（欄定義沿用 SCR_COLS）", f"（欄定義沿用 SCR_COLS）{sorted(WORDS)[0]}"),
        ("用詞（單字詞）", lambda s: check_words(APP, s) == [], README, "選股頁資料日那一行", f"選股頁資料日那一行{min(w for w in WORDS if len(w) == 1)}"),
        ("README 行改位置", check_docs, README, README_T + "\n", ""),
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
