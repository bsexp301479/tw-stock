"""第 70 輪（不連網、不連資料庫）：名詞小辭典補 4 條、ixr 補一句（F70-1），更多位置加「名詞說明 →」（F70-2，helpMore）。
help.js 的 HELP 在 node 取值後和 70/02-pm.md 二之一逐字比對；app.js 的對照（第 68 輪 const ＋本輪補行）在 node 取完整值；
helpMore 用 test_iter68 的簡易 DOM 替身在 node 執行；改前原始碼由現行原始碼把本輪改動換回去重建，雜湊須等於改前檔案。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter70.py
"""
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter45 as T45  # noqa: E402
import test_iter57 as T57  # noqa: E402
import test_iter68 as T68  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, HTML, README, ITER, EXP, FC, PM = (SRC(p) for p in (
    "site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md", "docs/iterations/README.md",
    "twstock/export.py", "twstock/analysis/forecast.py", "docs/iterations/70/02-pm.md"))
_grab, _node, _mut, SHA, NODE14, LINK = T68._grab, T68._node, T68._mut, T68.SHA, T68.NODE14, T68.LINK
WORDS = set(T68.WORDS) | set(T57.WORDS) | set(T45.ADVICE)
OLD_A, NEW_A, OLD_H, NEW_H = "b66bd5bc", "dc0333a9", "2828a8d1", "6e078421"   # 改前、本輪套用後的 app.js、help.js sha1 前 8 碼
KEEP_V = {"app.css": "d1508f41", "stock.js": "049b4b33", "tools.js": "0a050889", "compare.js": "4e7e7d19"}

# ─── 逐字（02-pm.md 二之一 B、C）─────────────────────────────────────────
B = ["Object.assign(RANK_HELP, { tv: 'tv' });                                            // 第 70 輪 F70-1：成交額排行（上一行的字不變）\n",
     "Object.assign(SCR_HELP, { tv: 'tv', a20: 'tv', mc: 'mc', p: 'lm', lyr: 'ld' });      // 第 70 輪 F70-1：新名詞與今日漲幅（上一行的字不變）\n",
     "Object.assign(HELP_H2, { 期貨法人未平倉: 'oi', 公司資料: 'ld', 錢流去哪: 'grp' }); HELP_L.push(['外資持股比率', 'fh']);   // 第 70 輪 F70-1（上兩個對照表的字不變）\n"]
OBS = "  new MutationObserver(helpMore).observe($('#view'), { childList: true, subtree: true });    // 第 70 輪 F70-2\n"
MORE = ("// 第 70 輪 F70-2（Q68-1、Q68-2）", "\n}\n\n")
H2 = {**T68.H2, "期貨法人未平倉": "oi", "公司資料": "ld", "錢流去哪": "grp"}
HL = T68.HL + [["外資持股比率", "fh"]]
RK = {**T68.RK, "tv": "tv"}
SC = {**T68.SC, "tv": "tv", "a20": "tv", "mc": "mc", "p": "lm", "lyr": "ld"}
HS = {"處置／注意股": "alert", "重大訊息": "mn"}
HI = [["主動 ETF 一起買了什麼", "aetf"], ["主動 ETF 彙總（", "aetf"]]
HP = [["加權指數同期：", "tr"], ["加權報酬指數（含息）同期：", "ixr"], ["含息報酬為 ", "tr"], ["當沖占市場成交量：", "dtr"]]
P_CNT = {"加權指數同期：": 1, "加權報酬指數（含息）同期：": 2, "含息報酬為 ": 1, "當沖占市場成交量：": 1}    # 二之一前 PM 核對表
NEW_T, IXR_ADD = ("tv", "mc", "ld", "oi"), "ETF 列表與自選的「表現」、"
BIND = [("hlp", "含今天在內近 20 個交易日", "exp", "sum(yi[-20:]) / 20"), ("hlp", "無成交日以 0 計", "exp", "float(x or 0) / YI for x in tv"),
        ("hlp", "收盤 × 目前發行股數", "app", "title: '收盤 × 目前發行股數'"), ("hlp", "收盤 × 目前發行股數", "stk", "'收盤 × 目前發行股數'"),
        ("hlp", "今天沒有成交時用最後一個收盤", "exp", "lc = next((x for x in reversed(c) if x is not None), None)"),
        ("hlp", "以目前所在的市場為準", "app", "目前所在市場"), ("hlp", "從轉上市的日期起算", "app", "以轉換後的日期起算"),
        ("hlp", "滿幾個整年", "stk", "const coYears ="), ("hlp", "滿幾個整年", "app", "x.ly = S.d.slice(0, 4) - x.ld.slice(0, 4)"),
        ("hlp", "大台 + 小台 ÷ 4 + 微台 ÷ 20", "fc", 'EQUIV = {"TXF": 1.0, "MXF": 0.25, "TMF": 0.05}'), ("hlp", "大台 + 小台 ÷ 4 + 微台 ÷ 20", "app", "大台 + 小台/4 + 微台/20")]
README_T = "python3 tests/test_iter70.py                     # 第 70 輪測試（名詞小辭典補 4 條、更多位置的名詞說明連結）"
README_R = next(l for l in PM.splitlines() if l.startswith("   `- 第 70 輪前端小項：")).strip()[1:-1]          # 二之一 E 第 2 點
ITER_H = "- 第 70 輪（2026-12-08 使用者選 Q68-3 名詞小辭典補詞條與更多名詞說明連結，五角色）。"
KEEP_R = {"- 第 57 輪名詞說明補齊：": "e0de9595", "- 第 68 輪前端小項：": "8d107a9b"}               # README 這兩行不改


def _want():
    """02-pm.md 二之一 A 的 5 列 → {代號: [代號, 名詞, 定義(, 連結文字, 網址)]}"""
    sec = PM[PM.index("## 二之一"):PM.index("### B.")]
    return {k: [k, n, d] + ([m.group(1), m.group(2)] if (m := re.fullmatch(r"(.+?) → `(#/[^`]+)`", l.strip())) else [])
            for k, n, d, l in re.findall(r"^\| (tv|mc|ld|oi|ixr) \| (.+?) \| (.+?) \|(.*?)\|$", sec, re.M)}


def old_help(hlp):
    lines = [l for l in hlp.splitlines(True) if not re.match(rf"    \['({'|'.join(NEW_T)})', ", l)]
    assert len(lines) == len(hlp.splitlines(True)) - 4 and "".join(lines).count(IXR_ADD) == 1
    return "".join(lines).replace(IXR_ADD, "")


# ─── 名詞（驗收 1～7）──────────────────────────────────────────────────
def check_help(hlp=HLP, strict=None):
    H, w = T45._data(hlp), _want()
    if H is None:
        return True
    try:
        O = T45._data(old_help(hlp))
    except AssertionError:
        return False
    G, X = {g[0]: [x[0] for x in g[2]] for g in H}, {x[0]: x for g in H for x in g[2]}
    OX = {x[0]: x for g in O for x in g[2]}
    ids, links = [g[0] for g in H] + list(X), [x[4] for x in X.values() if len(x) == 5]
    p, f = G["px"], G["fund"]
    strict = SHA(hlp) == NEW_H if strict is None else strict
    d = [l for l in difflib.unified_diff(old_help(hlp).splitlines(), hlp.splitlines(), n=0, lineterm="") if not l.startswith(("---", "+++", "@@"))]
    return (len(H) == 8 and len(X) == 53 and len(links) == 32 and len(ids) == len(set(ids)) and "#/rank/tv" in links and "#/today/fut" in links
            and sorted(w) == sorted(NEW_T + ("ixr",)) and all(X.get(k) == w[k] for k in w)
            and p[p.index("to"):p.index("to") + 3] == ["to", "tv", "mc"] and p[-1] == "lm" and f[f.index("eps") + 1] == "ld" and f[-3:] == ["rev", "roe", "mn"]
            and G["fut"] == ["basis", "near", "oi"] and G["etf"] == ["units", "pm", "issuer", "tr", "ixr"] and len(X["ixr"]) == 3
            and {k: v for k, v in X.items() if k not in NEW_T + ("ixr",)} == {k: v for k, v in OX.items() if k != "ixr"} and len(IXR_ADD) == 15
            and X["ixr"][2].replace(IXR_ADD, "") == OX["ixr"][2] and X["ixr"][:2] == OX["ixr"][:2]
            and not any(n in X[k][2] for k in NEW_T for n in ("0.15%", "0.3%", "2.11%", "2027", "2 萬"))
            and (not strict or (SHA(old_help(hlp)) == OLD_H and sum(l[0] == "+" for l in d) == 5 and sum(l[0] == "-" for l in d) == 1)))


def check_bind(hlp=HLP, exp=EXP, app=APP, stk=STK, fc=FC):
    src = {"hlp": hlp, "exp": exp, "app": app, "stk": stk, "fc": fc}
    return all(a in src[x] and b in src[y] for x, a, y, b in BIND)


# ─── 對照（驗收 8～14）──────────────────────────────────────────────────
def old_app(app):
    for s in B + [OBS]:
        assert app.count(s) == 1, s
        app = app.replace(s, "")
    a, z = MORE
    assert app.count(a) == 1
    i = app.index(a)
    return app[:i] + app[app.index(z, i) + len(z):]


def check_src(app=APP, strict=None):
    try:
        o = old_app(app)
    except (AssertionError, ValueError):
        return False
    strict = SHA(app) == NEW_A if strict is None else strict
    d = [l for l in difflib.unified_diff(o.splitlines(), app.splitlines(), n=0, lineterm="") if not l.startswith(("---", "+++", "@@"))]
    new = "\n".join(l[1:] for l in d if l[0] == "+")
    return (OBS in _grab(app, "init") and app.count("第 70 輪") == 5 and len(re.findall(r"^function helpMore\(", app, re.M)) == 1
            and all(len(re.findall(rf"^const {n} = ", app, re.M)) == 1 for n in ("HELP_S", "HELP_I", "HELP_P"))
            and not [w for w in NODE14 if w in new] and "['市值', 'mc']" not in app
            and (not strict or (SHA(o) == OLD_A and sum(l[0] == "+" for l in d) == 22 and sum(l[0] == "-" for l in d) == 0)))


def _maps(app):
    add = "\n".join(l for l in app.splitlines() if l.startswith(("Object.assign(RANK_HELP", "Object.assign(SCR_HELP", "Object.assign(HELP_H2")))
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "RANK_HELP", "SCR_HELP", "HELP_S", "HELP_I", "HELP_P")) + "\n" + add
    return _node(js + "\nconsole.log(JSON.stringify([HELP_H2, HELP_L, RANK_HELP, SCR_HELP, HELP_S, HELP_I, HELP_P]));")


def check_map(app=APP, stk=STK, hlp=HLP):
    m, t = _maps(app), T68._terms(hlp)
    if m is None or t is None:
        return True
    if "ERR" in (m, t):
        return False
    h2, hl, rk, sc, hs, hi, hp = m
    terms, groups = {x[0] for g in t for x in g[1]}, {g[0] for g in t}
    body, both = app.replace(_grab(app, "HELP_H2"), "") + stk, app + stk
    ranks = set(re.findall(r"\['([^']+)', '[^']*', '", _grab(app, "RANKS")))
    conds = set(re.findall(r"\{ id: '(\w+)'", _grab(app, "SCREEN_CONDS")))
    vals = list(h2.values()) + [v for _, v in hl] + list(rk.values()) + list(sc.values()) + list(hs.values()) + [v for _, v in hi + hp]
    return ([h2, hl, rk, sc, hs, hi, hp] == [H2, HL, RK, SC, HS, HI, HP] and set(rk) == ranks and len(ranks) == 32
            and conds - set(sc) == {"mk", "xn", "xc", "xm"} and set(sc) <= conds and len(sc) == 61 and len(h2) == 23
            and all(v in terms and v not in groups for v in vals)
            and all(f"<h2>{k}</h2>" in body or f'<h2 id="bandT">{k}</h2>' in body or f"'{k}'" in body or k.endswith("河流圖（近一年）")
                    for k in h2 if k != "台指期近月")
            and all(f'<summary class="sec-h"><h2>{k}</h2>' in app for k in hs)
            and all(re.search(rf"<h2>[^<]*?(\$\{{[^}}]+\}})?{re.escape(s)}", app) for s, _ in hi) and "['外資持股比率', " in stk
            and all(both.count(">" + p) == n for p, n in P_CNT.items()))


def check_overlap(app=APP, stk=STK):
    """R287：兩個函式不補同一個標題；summary 與 div.sec-h 的重大訊息各 1 處。"""
    m = _maps(app)
    if m is None:
        return True
    if m == "ERR":
        return False
    h2, hi = m[0], m[5]
    both = app + stk
    return (not any(s in k for k in h2 for s, _ in hi) and both.count("<h2>處置／注意股</h2>") == both.count('<summary class="sec-h"><h2>處置／注意股</h2>') == 1
            and both.count('<summary class="sec-h"><h2>重大訊息</h2>') == 1 and both.count('<div class="sec-h"><h2>重大訊息</h2>') == 1
            and both.count("<h2>重大訊息</h2>") == 2)


# ─── helpMore（驗收 15～23）：test_iter68 的 DOM 替身 ──────────────────────
RUN = r"""
const run2 = ([hash, spec, seq]) => { try { location.hash = hash; page(spec); for (const f of seq) (f === 'L' ? helpLinks : helpMore)();
  return view.kids.map(k => k.html).join(''); } catch (e) { return 'ERR'; } };
"""
SEC, SUM, MS = (lambda *k: ["div", "sec-h", list(k)]), (lambda *k: ["summary", "sec-h", list(k)]), (lambda c, *k: ["div", c, list(k)])
H2E, SP = (lambda t: ["h2", "", [t]]), ["span", "sp", []]
P_OV = [SUM(H2E("處置／注意股"), ["span", "muted small", ["32 檔"]], SP, ["span", "muted small", ["展開"]]), SUM(H2E("處置／注意股（測試）")),
        SUM(H2E("重大訊息")), MS("muted small", "當沖占市場成交量：12.3%　", ["a", "", ["當沖比率排行 →"]])]
P_ACT = [SEC(H2E("12/08 主動 ETF 一起買了什麼")), SEC(H2E("主動 ETF 彙總（統一、群益）"), SP, ["a", "", ["← ETF 列表"]])]
P_LINE = [MS("muted small", "加權指數同期：近 1 月 +0.5%"), MS("muted small", "加權報酬指數（含息）同期：近 1 月 +1.2%"),
          MS("muted small tbl-cap", "含息報酬為 12/08 收盤；加權指數同期：近 1 月 +0.5%；加權報酬指數（含息）同期：近 1 月 +1.2%"), MS("muted small", "；加權指數同期：近 1 月")]
P_MIX = [SEC(H2E("資金象限")), SEC(H2E("主動 ETF 彙總（統一、群益）"), SP)]
CASES = [("#/today/ov", P_OV, "M"), ("#/today/flow", P_ACT, "M"), ("#/etf", P_LINE, "M"), ("#/today/flow", P_ACT[:1], "LM"),
         ("#/today/flow", P_MIX, "LM"), ("#/today/flow", P_MIX, "ML"), ("#/today/ov", P_OV, "MM"), ("#/help/alert", P_OV, "M"),
         ("#/x", [SUM(H2E("ETF")), MS("muted small", "依 12/08 收盤後…")], "M")]
M = ' data-hm="1"'
OV = (f'<summary class="sec-h"><h2{M}>處置／注意股</h2><span class="muted small">32 檔</span>{LINK("alert")}<span class="sp"></span><span class="muted small">展開</span></summary>'
      f'<summary class="sec-h"><h2{M}>處置／注意股（測試）</h2></summary><summary class="sec-h"><h2{M}>重大訊息</h2>{LINK("mn")}</summary>'
      f'<div class="muted small"{M}>當沖占市場成交量：12.3%　<a>當沖比率排行 →</a>　{LINK("dtr")}</div>')
ACT1 = f'<div class="sec-h"><h2{M}>12/08 主動 ETF 一起買了什麼</h2>{LINK("aetf")}</div>'
MIX = (f'<div class="sec-h"><h2 X>資金象限</h2>{LINK("quad")}</div>'
       f'<div class="sec-h"><h2 X>主動 ETF 彙總（統一、群益）</h2>{LINK("aetf")}<span class="sp"></span></div>')
EXPECT = [
    OV, ACT1 + f'<div class="sec-h"><h2{M}>主動 ETF 彙總（統一、群益）</h2>{LINK("aetf")}<span class="sp"></span><a>← ETF 列表</a></div>',
    (f'<div class="muted small"{M}>加權指數同期：近 1 月 +0.5%　{LINK("tr")}</div><div class="muted small"{M}>加權報酬指數（含息）同期：近 1 月 +1.2%　{LINK("ixr")}</div>'
     f'<div class="muted small tbl-cap"{M}>含息報酬為 12/08 收盤；加權指數同期：近 1 月 +0.5%；加權報酬指數（含息）同期：近 1 月 +1.2%　{LINK("tr")}</div>'
     f'<div class="muted small"{M}>；加權指數同期：近 1 月</div>'),
    ACT1.replace(M, ' data-hl="1"' + M), MIX.replace(" X", ' data-hl="1"' + M), MIX.replace(" X", M + ' data-hl="1"'), OV,
    re.sub(r'<a class="muted small nw"[^>]*>名詞說明 →</a>|　(?=<a class="muted)', "", OV).replace(M, ""),
    f'<summary class="sec-h"><h2{M}>ETF</h2></summary><div class="muted small"{M}>依 12/08 收盤後…</div>',
]


def check_dom(app=APP):
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "helpA", "helpLinks", "HELP_S", "HELP_I", "HELP_P", "helpMore"))
    o = _node(js + T68.DOM + RUN + f"console.log(JSON.stringify({json.dumps(CASES, ensure_ascii=False)}.map(run2)));")
    return o is None or o == EXPECT


# ─── 排行、選股（驗收 24～26）──────────────────────────────────────────
def check_rank(app=APP):
    tv, add = T68._tv(app), next((l for l in app.splitlines() if l.startswith("Object.assign(RANK_HELP")), "")
    js = _grab(app, "RANK_HELP") + "\n" + _grab(app, "helpA") + "\nconst minTv = '0.5', by = 'tv';\nconst a = " + tv + ";\n" + add + "\nconst b = " + tv + ";"
    o = _node(js + "\nconsole.log(JSON.stringify([a, b]));")
    return o is None or (o != "ERR" and o[0].endswith("</select>") and o[1] == o[0] + LINK("tv"))


BL = T68.BL
SC_CASES = [["tv", "a20", "mc", "p", "lyr"], ["tv"], ["mk", "xn", "xc", "xm"]]
SC_EXPECT = [T68.DIV(BL("tv", "成交額、20 日均成交額"), BL("mc", "市值"), BL("lm", "漲停、跌停"), BL("ld", "上市（櫃）日期、年數")), T68.DIV(BL("tv", "成交額、20 日均成交額")), ""]


def check_scr(app=APP, hlp=HLP):
    add = next((l for l in app.splitlines() if l.startswith("Object.assign(SCR_HELP")), "")
    line = next((l.strip() for l in app.splitlines() if "名詞說明：${u.map" in l), None)
    if not line:
        return False
    o = _node(_grab(app, "SCR_HELP") + "\n" + add + "\n" + _grab(hlp, "HELP") + f"\nconsole.log(JSON.stringify({json.dumps(SC_CASES)}.map(ids => {{ "
              f"const conds = ids.map(id => ({{ id }})); try {{ return `{line}`; }} catch (e) {{ return 'ERR'; }} }})));")
    return o is None or o == SC_EXPECT


def test_help_map_dom():
    assert check_help()
    assert check_bind()
    assert check_src()
    assert check_map()
    assert check_overlap()
    assert check_dom()
    assert check_rank()
    assert check_scr()


# ─── 檔案、用詞、文件（驗收 27、32～34）──────────────────────────────────
def check_files(html=HTML, app=APP, hlp=HLP, src=None):
    src = src or {n: SRC(f"site/{n}") for n in KEEP_V}
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return (v == {"app.js": SHA(app), "help.js": SHA(hlp), **KEEP_V} and html.count("?v=") == 6
            and all(SHA(src[n]) == h for n, h in KEEP_V.items()) and not any(f"?v={h}" in html for h in (OLD_A, OLD_H)))


def check_words(app=APP, hlp=HLP, readme=README, it=ITER):
    seg = [l for l in app.splitlines() if "第 70 輪" in l or l.startswith(("const HELP_S", "const HELP_I", "const HELP_P"))]
    seg += [l for l in hlp.splitlines() if re.match(r"    \['(tv|mc|ld|oi|ixr)', ", l)]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 70 輪", "python3 tests/test_iter70.py"))] + [l for l in it.splitlines() if l.startswith("- 第 70 輪")]
    s = "\n".join(seg).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter69.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 69 輪 check 小補充："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 69 輪（"))
    keep = all(sum(l.startswith(k) and SHA(l) == h for l in rl) == 1 for k, h in KEEP_R.items())
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1 and keep
            and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 70 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印不斷言，驗收 36）──────────────────────────────
def test_data():
    f = ROOT / "site" / "data" / "latest.json"
    if not f.exists():
        print("  （沒有 site/data/latest.json，略過）")
        return
    L = json.loads(f.read_text(encoding="utf-8"))
    print(f"  latest.date = {L.get('date')}；futures_oi {'有' if L.get('futures_oi') else '沒有'}（期貨法人未平倉卡）；"
          f"ixr.d = {(L.get('ixr') or {}).get('d')}（{'同資料日，報酬指數行會出現' if (L.get('ixr') or {}).get('d') == L.get('date') else '不同，報酬指數行不出現'}）；"
          f"alerts {len((L.get('alerts') or {}).get('n') or []) if L.get('alerts') else '略過'} 筆；mn {sum(((L.get('mn') or {}).get('n') or {}).values()) if L.get('mn') else '略過'} 筆")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    w0, w1 = sorted(WORDS)[0], sorted(WORDS)[-1]
    OI = "約當大台 = 大台 + 小台 ÷ 4 + 微台 ÷ 20"
    MT = (lambda f: f[f.index("HELP_I.find"):])(_grab(APP, "helpMore"))   # helpMore 結尾（helpLinks 有同樣的兩行，只改 helpMore 的）
    rows = [
        ("新詞條改一字", check_help, "hlp", [("'市值', '收盤 × 目前", "'市值', '收盤 x 目前")]),
        ("oi 定義 ÷ 4 改 ÷ 5", check_bind, "hlp", [(OI, OI.replace("÷ 4", "÷ 5"))]),
        ("export.py / 20 改 / 19", check_bind, "exp", [("sum(yi[-20:]) / 20", "sum(yi[-20:]) / 19")]),
        ("ld 移到 fund 組尾", check_help, "hlp", [(re.search(r"    \['ld', .*\n", HLP).group(0), ""),
                                              (re.search(r"    \['mn', .*\n", HLP).group(0), re.search(r"    \['mn', .*\n", HLP).group(0) + re.search(r"    \['ld', .*\n", HLP).group(0))]),
        ("tv 移到 lm 之後", check_help, "hlp", [(re.search(r"    \['tv', .*\n", HLP).group(0), ""),
                                             (re.search(r"    \['lm', .*\n", HLP).group(0), re.search(r"    \['lm', .*\n", HLP).group(0) + re.search(r"    \['tv', .*\n", HLP).group(0))]),
        ("ixr 句子改回改前", check_help, "hlp", [(IXR_ADD, "")]),
        ("刪 tv 的連結", check_help, "hlp", [("成交額排行不含 ETF。', '看成交額排行', '#/rank/tv']", "成交額排行不含 ETF。']")]),
        ("其他名詞改一字", lambda hlp: check_help(hlp, True), "hlp", [("'週轉率', '今日成交股數", "'週轉率', '當日成交股數")]),
        ("RANK_HELP 漏 tv", check_map, "app", [(B[0], "")]),
        ("SCR_HELP 漏 lyr", check_map, "app", [(", lyr: 'ld' });", " });")]),
        ("SCR_HELP 的 p 用組代號", check_map, "app", [("p: 'lm', lyr", "p: 'px', lyr")]),
        ("HELP_L 加回市值（D454 = B）", check_src, "app", [("HELP_L.push(['外資持股比率', 'fh'])", "HELP_L.push(['市值', 'mc'], ['外資持股比率', 'fh'])")]),
        ("HELP_H2 新鍵打錯", check_map, "app", [("公司資料: 'ld'", "公司基本資料: 'ld'")]),
        ("改到第 68 輪 const 的字", lambda app: check_src(app, True), "app", [("vr: 'vr', nh: 'nh', rs20", "vr: 'vr', nh: 'nh',  rs20")]),
        ("HELP_P 開頭打錯", check_dom, "app", [("['加權指數同期：', 'tr']", "['加權指數同期:', 'tr']")]),
        ("HELP_S 改用包含", check_dom, "app", [("HELP_S[t]", "Object.entries(HELP_S).find(([k]) => t.includes(k))?.[1]")]),
        ("HELP_P 改用包含", check_dom, "app", [("HELP_P.find(([p]) => t.startsWith(p))", "HELP_P.find(([p]) => t.includes(p))")]),
        ("改看 data-hl", check_dom, "app", [("div.sec-h > h2:not([data-hm])", "div.sec-h > h2:not([data-hl])")]),
        ("拿掉 #/help 判斷", check_dom, "app", [("  if (location.hash.startsWith('#/help')) return;\n  $('#view').querySelectorAll('summary", "  if (0) return;\n  $('#view').querySelectorAll('summary")]),
        ("拿掉 data-hm", check_dom, "app", [("    h.dataset.hm = 1;\n", "")]),
        ("插到 .sp 之後", check_dom, "app", [(MT, MT.replace("'beforebegin'", "'afterend'"))]),
        ("說明行插在開頭", check_dom, "app", [(MT, MT.replace("('beforeend', '　' + helpA(id))", "('afterbegin', helpA(id) + '　')"))]),
        ("HELP_I 加和 HELP_H2 重複的字", check_overlap, "app", [("['主動 ETF 彙總（', 'aetf']]", "['主動 ETF 彙總（', 'aetf'], ['資金象限', 'quad']]")]),
        ("觀察者拿掉 subtree", check_src, "app", [("observe($('#view'), { childList: true, subtree: true });    // 第 70 輪", "observe($('#view'), { childList: true });    // 第 70 輪")]),
        ("排行 tv 沒有連結", check_rank, "app", [(B[0], "")]),
        ("選股不去重", check_scr, "app", [("[...new Set(conds.map(c => SCR_HELP[c.id]).filter(Boolean))]", "conds.map(c => SCR_HELP[c.id]).filter(Boolean)")]),
        ("新 JS 用 ??=", check_src, "app", [("    h.dataset.hm = 1;\n", "    h.dataset.hm ??= 1;\n")]),
        ("?v= 沒更新", check_files, "html", [(f"help.js?v={SHA(HLP)}", f"help.js?v={OLD_H}")]),
        ("stock.js 被改", check_files, "src", [("stock.js", "function", "function ")]),
        ("app.css 被改", check_files, "src", [("app.css", "}", "} ")]),
        ("註解有詞表詞", check_words, "app", [("成交額排行（上一行的字不變）", "成交額排行（上一行的字不變）" + w0)]),
        ("新詞條有詞表詞", check_words, "hlp", [("沒有股數資料的股票不計算。", "沒有股數資料的股票不計算" + w1 + "。")]),
        ("README 測試指令缺", check_docs, "readme", [(README_T + "\n", "")]),
        ("README 說明行位置錯", check_docs, "readme", [(README_R + "\n", ""), ("- 第 69 輪 check 小補充：", README_R + "\n- 第 69 輪 check 小補充：")]),
        ("README 第 68 輪行被改", check_docs, "readme", [("- 第 68 輪前端小項：各頁", "- 第 68 輪前端小項：各個頁")]),
        ("第 70 輪行缺", check_docs, "it", [(ITER_H, "- 第 7０ 輪")]),
    ]
    bad = []
    for name, fn, k, pairs in rows:
        if k == "src":
            src = {n: SRC(f"site/{n}") for n in KEEP_V}
            f, a, b = pairs[0]
            src[f] = _mut(src[f], a, b)
            r = fn(src=src)
        else:
            src = {"app": APP, "hlp": HLP, "exp": EXP, "html": HTML, "readme": README, "it": ITER}[k]
            for a, b in pairs:
                src = _mut(src, a, b)
            r = fn(src) if fn.__name__ == "<lambda>" else fn(**{k: src})
        if r is True or r == []:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
