"""第 67 輪（不連網、不連資料庫）：今日頁「停 N」連到選股（F67-1）、ETF 列表與自選 ETF「表現」加報酬指數對照（F67-2）。
今日頁 mk 片段、etfPerfHTML、etfWatchPerf、scrParse 取出後在 node 執行（node 14 可跑）；改前原始碼由現行原始碼把本輪改動換回去重建，
雜湊須等於改前 app.js。檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter67.py
"""
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter65 as T65  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, HTML, README, ITER = (SRC(p) for p in ("site/app.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, SHA, WORDS, NODE14 = T65._grab, T65._node, T65._mut, T65.SHA, T65.WORDS, T65.T61.NODE14
OLD, NEW = "acde7843", "b36a4124"                              # 改前、本輪套用後的 app.js sha1 前 8 碼
KEEP_V = {"app.css": "8b9e836a", "stock.js": "dd1c4cc9", "tools.js": "df6dcb3c", "help.js": "302d58a6", "compare.js": "55a7f1c2"}

# ─── 逐字（02-pm.md 二之一）──────────────────────────────────────────
TITLE = "在選股看這些股票（本站依參考價推算，和官方家數偶爾差 1 檔，官方不含存託憑證）"
LM_CMT = "  // 第 67 輪 F67-1（F50-1 延伸d）：「停 N」連到選股（今日收在漲停價／跌停價＋只看該市場）；0 檔不連\n"
LM_DEF = ("  const lmLink = (n, m, v) => n ? `<a href=\"#/rank/screen?lm=${v}&mk=${m === 'TWSE' ? 1 : 2}\" style=\"color:var(--blue)\" "
          f"title=\"{TITLE}\">停 ${{fmt(n)}}</a>` : `停 ${{fmt(n)}}`;\n")
MK_PAIRS = [("（停 ${fmt(o.ul)}）", "（${lmLink(o.ul, m, 1)}）"), ("（停 ${fmt(o.dl)}）", "（${lmLink(o.dl, m, -1)}）")]
X_CMT = "  // 第 67 輪 F67-2（F51-延伸c）：加權報酬指數（含息）同期 = latest.ixr.pf 的 20、60、y、w（基準日同 etfs.ix）；ixr 不是今天或沒有 → 不輸出\n"
X_DEF = ("  const X = App.latest.ixr, xr = X && X.d === App.latest.date ? EPF_COLS.map(([, k, l]) => [l, X.pf.find(r => String(r[0]) === k)?.[2]])"
         ".filter(([, v]) => v != null).map(([l, v]) => `${l} ${sgn(v)}%`).join('、') : '';\n")
E_NEW = "    (xr ? `<div class=\"muted small\" style=\"margin-bottom:6px\">加權報酬指數（含息）同期：${xr}</div>` : '') +\n"
W_NEW = "${xr ? `；加權報酬指數（含息）同期：${xr}` : ''}"
W_AT = "（價格指數，不含股息）` : ''}"                            # 自選說明句：新片段接在這之後、</div> 之前
KEEP_S = [("加權指數同期：${line}（價格指數，不含股息）", 2), ("含息報酬為 ${md(App.latest.date)} 收盤", 1), ("const ETF_PF_NOTE = '含息報酬（%），", 1),
          ("加權指數是價格指數，不含股息；債券、海外、槓桿／反向、期貨 ETF 和加權指數比較的意義有限。';", 1)]
README_T = "python3 tests/test_iter67.py                     # 第 67 輪測試（今日頁停板數連到選股、ETF 表現加報酬指數對照）"
README_R = ("- 第 67 輪前端小項：今日頁上市、上櫃成交額卡的「停 N」（官方漲停、跌停家數）改成連結，點了到選股「今日收在漲停價（跌停價）＋只看上市（上櫃）」，"
            "選股是本站依參考價推算，和官方家數偶爾差 1 檔，0 檔不連結；ETF 列表與自選 ETF 的「表現」欄組，在「加權指數同期」之外加「加權報酬指數（含息）同期」"
            "（latest.json 的 ixr.pf，基準日和表格相同；當天沒有報酬指數時不顯示）。不改匯出、不需重新 export。")
ITER_H = "- 第 67 輪（2026-12-05 自動多輪選前端小項：F50-1 延伸d 今日頁停 N 連到選股、F51-延伸c ETF 表現加報酬指數對照，五角色）。"


def old_src(app):
    """把本輪改動換回改前（每處必須正好出現 PM 列的次數）。"""
    for s, n in ((LM_CMT + LM_DEF, 1), (X_CMT + X_DEF, 2), (E_NEW, 1), (W_AT + W_NEW, 1)):
        assert app.count(s) == n, s
    app = app.replace(LM_CMT + LM_DEF, "").replace(X_CMT + X_DEF, "").replace(E_NEW, "").replace(W_AT + W_NEW, W_AT)
    for a, b in MK_PAIRS:
        assert app.count(b) == 1, b
        app = app.replace(b, a)
    return app


# ─── 程式（驗收 1～6）────────────────────────────────────────────────
def check_src(app=APP):
    seg = LM_CMT + LM_DEF + X_CMT + X_DEF + E_NEW + W_NEW
    return (app.count(LM_DEF) == 1 and all(app.count(b) == 1 and a not in app for a, b in MK_PAIRS) and app.count(X_DEF) == 2
            and X_DEF in _grab(app, "etfPerfHTML") and X_DEF in _grab(app, "etfWatchPerf") and app.count("第 67 輪 F67-2") == 2 and app.count("第 67 輪 F67-1") == 1
            and all(app.count(s) == n for s, n in KEEP_S) and not [w for w in NODE14 if w in seg])


def check_old(app=APP, strict=None):
    """改前重建：現行檔 = 本輪套用後時，雜湊 = 改前，且 diff -U0 為 -2／+9（驗收 2）；之後輪次自動不比。"""
    try:
        o = old_src(app)
    except AssertionError:
        return False
    if strict is None:
        strict = SHA(app) == NEW
    if not strict:
        return True
    d = [l for l in difflib.unified_diff(o.splitlines(), app.splitlines(), n=0, lineterm="") if not l.startswith(("---", "+++", "@@"))]
    return SHA(o) == OLD and sum(l.startswith("-") for l in d) == 2 and sum(l.startswith("+") for l in d) == 9


def check_same():
    return all(SHA(SRC(f"site/{n}")) == h for n, h in KEEP_V.items())


# ─── 「停 N」（驗收 7～12）：今日頁 mk 片段在 node 執行 ───────────────────────
O1 = {"up": 275, "ul": 17, "dn": 715, "dl": 0, "fl": 86, "nt": 7}
O2 = {"up": 274, "ul": 24, "dn": 527, "dl": 3, "fl": 64, "nt": 35}
MKT = {"TWSE": {"turnover": 4567.8, "up": 300, "down": 700, "flat": 90}, "TPEx": {"turnover": 1234.5, "up": 280, "down": 520, "flat": 60}}
CASES = [{"breadth": {"TWSE": {"o": O1}, "TPEx": {"o": O2}}}, {"breadth": {"TWSE": {"o": {**O1, "ul": 1234}}, "TPEx": {"o": {**O2, "dl": None}}}},
         {}, {"breadth": {"TWSE": {}, "TPEx": {}}}]
A = lambda v, m, n: f'<a href="#/rank/screen?lm={v}&mk={m}" style="color:var(--blue)" title="{TITLE}">停 {n}</a>'


def _today(app):
    seg = app[app.index("  // A3："):app.index("  const bar = (g, color)")]
    cases = [{**c, "market": MKT, "stocks": {}} for c in CASES]
    return _node(_grab(app, "fmt") + f"\nconst run = L => {{ try {{\n{seg}  return [mk('TWSE', '上市'), mk('TPEx', '上櫃')]; }} catch (e) {{ return 'ERR'; }} }};\n"
                 f"console.log(JSON.stringify({json.dumps(cases, ensure_ascii=False)}.map(run)));")


def _parse(app, qs):
    """選股條件只取 lm、mk 兩行（原樣），其他條件要的常數、函式不用帶。"""
    sc = _grab(app, "SCREEN_CONDS").splitlines()
    conds = "\n".join(l for l in sc if l.lstrip().startswith(("{ id: 'lm',", "{ id: 'mk',")))
    return _node(_grab(app, "scrParse") + f"\nconst SCREEN_CONDS = [\n{conds}\n];\nconsole.log(JSON.stringify({json.dumps(qs)}.map(scrParse)));")


OLD_TODAY = None


def check_lm(app=APP):
    global OLD_TODAY
    o = _today(app)
    if o is None:
        return True
    if OLD_TODAY is None:
        OLD_TODAY = _today(old_src(APP))
    if o == "ERR" or "ERR" in o:
        return False
    strip = lambda h: re.sub(r"<a [^>]*>|</a>", "", h)
    (t0, p0), (t1, p1), c2, c3 = o
    hrefs = re.findall(r'href="#/rank/screen\?([^"]+)"', t0 + p0)
    parsed = _parse(app, hrefs) if hrefs else None
    return (t0.count("<a") == 1 and A(1, 1, "17") in t0 and "（停 0）" in t0
            and re.sub(r"<[^>]+>", "", t0).count("漲 275（停 17）　跌 715（停 0）　平 86　未成交 7") == 1
            and p0.count("<a") == 2 and A(1, 2, "24") in p0 and A(-1, 2, "3") in p0
            and [strip(t0), strip(p0)] == OLD_TODAY[0]
            and A(1, 1, "1,234") in t1 and p1.count("<a") == 1 and "（停 --）" in p1
            and c2 == OLD_TODAY[2] and c3 == OLD_TODAY[3] and "<a" not in "".join(c2 + c3)
            and (parsed is None or parsed == [{"lm": 1, "mk": 1}, {"lm": 1, "mk": 2}, {"lm": -1, "mk": 2}]))


# ─── 報酬指數（驗收 13～20）：etfPerfHTML、etfWatchPerf 在 node 執行 ─────────────
PF = [[5, "2026-11-27", 4.21], [20, "2026-11-06", 3.19], [60, "2026-09-04", -11.87], [120, "2026-06-10", -3.96], ["y", "2025-12-31", 43.74], ["w", "2025-12-04", 50.0]]
IX = {"20": 3.18, "60": -12.0, "y": 41.43, "w": 47.37}
ROW = {"n": "元大台灣50", "m": "TWSE", "c": 70.5, "ch": 0.5, "r20": 4.22, "r60": -10.66, "ry": 49.93, "rw": 58.13}
LINE = "20 日 +3.18%、60 日 -12.00%、今年以來 +41.43%、52 週 +47.37%"
XR = "20 日 +3.19%、60 日 -11.87%、今年以來 +43.74%、52 週 +50.00%"
E_OLD_H = f'<div class="muted small" style="margin-bottom:6px">加權指數同期：{LINE}（價格指數，不含股息）</div>'
E_NEW_H = f'<div class="muted small" style="margin-bottom:6px">加權報酬指數（含息）同期：{XR}</div>'
W_CAP = f'<div class="muted small tbl-cap">含息報酬為 12/04 收盤；加權指數同期：{LINE}（價格指數，不含股息）；加權報酬指數（含息）同期：{XR}</div>'


def _etf(app):
    nul = lambda *ks: [[r[0], r[1], None if str(r[0]) in ks else r[2]] for r in PF]
    ixr = lambda d, pf=PF: {"d": d, "pf": pf}
    cases = [(ixr("2026-12-04"), IX), (ixr("2026-12-03"), IX), (None, IX), (ixr("2026-12-04", nul("60")), IX),
             (ixr("2026-12-04", nul("20", "60", "y", "w")), IX), (ixr("2026-12-04"), None)]
    js = "\n".join(_grab(app, n) for n in ("esc", "fmt", "pfmt", "sgn", "cls", "md", "EPF_COLS", "holdTag", "wCtl", "etfPerfHTML", "etfWatchPerf"))
    return _node(js + f"""
const App = {{ latest: {{}} }}, list = [['0050', {json.dumps(ROW, ensure_ascii=False)}]];
const run = ([ixr, ix]) => {{ App.latest = {{ date: '2026-12-04', holdings: {{}} }}; if (ixr) App.latest.ixr = ixr;
  try {{ return [etfPerfHTML(list, ix), etfWatchPerf(list, ix)]; }} catch (e) {{ return 'ERR'; }} }};
console.log(JSON.stringify({json.dumps(cases)}.map(run)));""")


OLD_ETF = None


def check_ixr(app=APP):
    global OLD_ETF
    o = _etf(app)
    if o is None:
        return True
    if OLD_ETF is None:
        OLD_ETF = _etf(old_src(APP))
    if "ERR" in o:
        return False
    (e0, w0), c1, c2, (e3, w3), c4, (e5, w5) = o
    cap = lambda h: h[:h.index("</div>") + 6]
    return (e0.startswith(E_OLD_H + E_NEW_H + '<div class="card">') and cap(w0) == W_CAP and w0.startswith(W_CAP + '<div class="tbl-wrap">')
            and c1 == c2 == c4 == OLD_ETF[2] == OLD_ETF[0]
            and "加權報酬指數（含息）同期：20 日 +3.19%、今年以來 +43.74%、52 週 +50.00%</div>" in e3 and "同期：20 日 +3.19%、今年以來 +43.74%、52 週 +50.00%</div>" in w3
            and not [s for s in ("4.21", "-3.96", "--%", "+0.00%") if s in e0 + w0 + e3 + w3]
            and e5.startswith(E_NEW_H + '<div class="card">') and cap(w5) == f'<div class="muted small tbl-cap">含息報酬為 12/04 收盤；加權報酬指數（含息）同期：{XR}</div>'
            and "+58.13%" in e0 and "+58.13%" in w0)


def test_src_lm_ixr():
    assert check_src()
    assert check_old()
    assert check_same()
    assert check_lm()
    assert check_ixr()


# ─── 檔案、用詞、文件（驗收 21、25、27）──────────────────────────────────
def check_files(html=HTML, app=APP):
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return v == {"app.js": SHA(app), **KEEP_V} and html.count("?v=") == 6 and f"app.js?v={OLD}" not in html


def check_words(app=APP, readme=README, it=ITER):
    seg = [LM_CMT, LM_DEF, X_CMT, X_DEF, E_NEW, W_NEW] if app is APP else [l for l in app.splitlines() if "第 67 輪" in l or "lmLink = " in l or "const X = " in l or "(xr ?" in l]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 67 輪", "python3 tests/test_iter67.py"))] + [l for l in it.splitlines() if l.startswith("- 第 67 輪")]
    s = "\n".join(seg).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter66.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 66 輪網站小項整理："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 66 輪（"))
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1
            and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 67 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印不斷言，驗收 28）──────────────────────────────
def test_data():
    f = ROOT / "site" / "data" / "latest.json"
    if not f.exists():
        print("  （沒有 site/data/latest.json，略過）")
        return
    L = json.loads(f.read_text(encoding="utf-8"))
    for m, nm in (("TWSE", "上市"), ("TPEx", "上櫃")):
        o = ((L.get("breadth") or {}).get(m) or {}).get("o")
        cnt = lambda v: sum(1 for s in L.get("stocks", {}).values() if s.get("m") == m and s.get("lm") == v)
        if o:
            print(f"  {nm} 官方 漲停 {o.get('ul')}、跌停 {o.get('dl')}；選股 lm=1 {cnt(1)} 檔、lm=-1 {cnt(-1)} 檔"
                  f"（差 {(cnt(1) - (o.get('ul') or 0))}、{(cnt(-1) - (o.get('dl') or 0))}）")
        else:
            print(f"  {nm} 沒有官方家數（不出現連結）")
    x = L.get("ixr") or {}
    print(f"  ixr.d = {x.get('d')}，latest.date = {L.get('date')}，{'會' if x.get('d') == L.get('date') else '不會'}顯示加權報酬指數（含息）同期")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    def ALL(s, a, b):
        assert a in s, a
        return s.replace(a, b)
    rows = [
        ("mk 反了", check_lm, "app", [("m === 'TWSE' ? 1 : 2", "m === 'TWSE' ? 2 : 1")]),
        ("lm 正負反了", check_lm, "app", [("lmLink(o.ul, m, 1)", "lmLink(o.ul, m, -1)")]),
        ("0 檔也連", check_lm, "app", [("n ? `<a href", "n != null ? `<a href")]),
        ("只連數字", check_lm, "app", [("`<a href=\"#/rank", "`停 <a href=\"#/rank"), ("\">停 ${fmt(n)}</a>`", "\">${fmt(n)}</a>`")]),
        ("title 漏差 1 檔", check_lm, "app", [("，和官方家數偶爾差 1 檔，官方不含存託憑證）\">停", "）\">停")]),
        ("沒有官方家數也連", check_lm, "app", [("平 <span class=\"flat\">${x.flat}</span> 家", "平 <span class=\"flat\">${x.flat}</span> 家${lmLink(1, m, 1)}")]),
        ("用本站 lm 計數", check_lm, "app", [("lmLink(o.ul, m, 1)", "lmLink(Object.values(L.stocks).filter(s => s.m === m && s.lm === 1).length, m, 1)")]),
        ("ixr.d 不同日仍輸出", check_ixr, "app*", [("X && X.d === App.latest.date ?", "X ?")]),
        ("取到 5 日", check_ixr, "app*", [("String(r[0]) === k)", "String(r[0]) === (k === '20' ? '5' : k))")]),
        ("取到 120 日", check_ixr, "app*", [("String(r[0]) === k)", "String(r[0]) === (k === '60' ? '120' : k))")]),
        ("r[0] === k", check_ixr, "app*", [("String(r[0]) === k", "r[0] === k")]),
        ("null 顯示 --", check_ixr, "app*", [(".filter(([, v]) => v != null)", "")]),
        ("null 顯示 +0.00%", check_ixr, "app*", [("?.[2]]", "?.[2] || 0]"), (".filter(([, v]) => v != null)", "")]),
        ("新行在原行之前", check_ixr, "app", [(E_NEW, ""), ("  return (line ? `<div class=\"muted small\" style=\"margin-bottom:6px\">",
                                                  "  return " + E_NEW.strip()[:-2] + " + (line ? `<div class=\"muted small\" style=\"margin-bottom:6px\">")]),
        ("原句被改", check_src, "app", [("加權指數同期：${line}（價格指數，不含股息）</div>` : '') +", "加權指數同期：${line}（價格指數）</div>` : '') +")]),
        ("ETF_PF_NOTE 被改", check_src, "app", [("和加權指數比較的意義有限。';", "和加權指數比較的意義不大。';")]),
        ("自選另起一行", check_ixr, "app", [(W_NEW + "</div>", "</div>${xr ? `<div class=\"muted small\">加權報酬指數（含息）同期：${xr}</div>` : ''}")]),
        ("兩處 const X 不一致", check_src, "app", [("X.pf.find(r => String(r[0]) === k)?.[2]]", "X.pf.find(r => String(r[0]) == k)?.[2]]")]),
        ("node 14 不支援語法", check_src, "app", [("?.[2]]).filter", "?.at(2)]).filter")]),
        ("同一行多改一字", lambda app: check_old(app, True), "app", [("<span class=\"nw\">未成交 ${fmt(o.nt)}</span></div>`", "<span class=\"nw\">未成交 ${fmt(o.nt)} 檔</span></div>`")]),
        ("?v= 沒更新", check_files, "html", [(f"app.js?v={SHA(APP)}", f"app.js?v={OLD}")]),
        ("title 有詞表詞", check_words, "app", [(TITLE, TITLE.replace("在選股看", sorted(WORDS)[0] + "在選股看"))]),
        ("README 說明有詞表詞", check_words, "readme", [(README_R, README_R.replace("不改匯出", "不改匯出，" + sorted(WORDS)[-1]))]),
        ("README 測試指令缺", check_docs, "readme", [(README_T + "\n", "")]),
        ("README 說明行缺", check_docs, "readme", [(README_R + "\n", "")]),
        ("第 67 輪行缺", check_docs, "it", [(ITER_H, "- 第 6７ 輪")]),
    ]
    bad = []
    for name, fn, k, pairs in rows:
        src = {"app": APP, "app*": APP, "html": HTML, "readme": README, "it": ITER}[k]
        for a, b in pairs:
            src = ALL(src, a, b) if k == "app*" else _mut(src, a, b)
        r = fn(**{k.rstrip("*"): src})
        if r is True or r == []:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
