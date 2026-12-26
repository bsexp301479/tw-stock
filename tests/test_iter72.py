"""第 72 輪（不連網、不連資料庫）：個股頁頭與基本面小卡加「名詞說明 →」（F72-1，Q70-3）、w52 補 ETF 原始價一句（F72-2）、
名詞連結對照表併回各自的 const（F72-3，F71-延伸a）。5 個對照表在 node 取完整值，和第 68、70、71 輪與本輪的總和逐項比對；
helpLinks 用 test_iter68 的簡易 DOM 替身在 node 執行；改前原始碼由現行原始碼把本輪改動換回去重建，雜湊須等於改前檔案。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter72.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter45 as T45  # noqa: E402
import test_iter47 as T47  # noqa: E402
import test_iter68 as T68  # noqa: E402
import test_iter70 as T70  # noqa: E402
import test_iter71 as T71  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, HTML, README, ITER, PM = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md",
                                                          "docs/iterations/README.md", "docs/iterations/72/02-pm.md"))
SITE = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "site").glob("*.js"))} | {"index.html": HTML}
_grab, _node, _mut, SHA, NODE14, LINK, WORDS = T68._grab, T68._node, T68._mut, T68.SHA, T68.NODE14, T68.LINK, T70.WORDS
OLD_A, NEW_A, OLD_H, NEW_H = "4b48b91e", "c657f579", "6e078421", "7f0b4499"   # 改前、本輪套用後的 app.js、help.js sha1 前 8 碼
KEEP_V = {"app.css": "b0f86683", "stock.js": "f7e5e992", "tools.js": "dc0c183c", "compare.js": "f1175444", "help.js": "5ce4b7b1"}

# ─── 逐字（02-pm.md 二之一 A、B）─────────────────────────────────────────
RK_L = ("  vr: 'vr', nh: 'nh', rs20: 'rs', to: 'to', dtr: 'dtr', ry: 'rev', dy: 'dy', dv: 'exd', pe: 'pe', 'm+': 'margin', 'm-': 'margin', mr: 'margin', "
        "'s+': 'margin', 's-': 'margin', sr: 'sr', mu: 'mu', 'l+': 'sbl', lp: 'sbl'")
SC_L = "  nxd: 'nx', mnd: 'mn', pb: 'pb', pbp: 'pos', xd: 'alert', xt: 'alert'"
H2_L = "  '主動 ETF 持有': 'aetf', 月營收: 'rev', 季報: 'eps', 重大訊息: 'mn', 台指期近月: 'basis'"
HL_L = "const HELP_L = [['信用交易 ', 'mt'], ['估值位置', 'pos'], ['市場寬度', 'brd'], ['三大法人　上市', 'inst'], ['每單位淨值', 'pm']"
HP_L = T71.P_CONST.split("\n")
NEW = [[RK_L + ", tv: 'tv' };"], [SC_L + ", tv: 'tv', a20: 'tv', mc: 'mc', mcl: 'mc', p: 'lm', lyr: 'ld', xc: 'cchg', xm: 'mstop' };"],
       [H2_L + ", 期貨法人未平倉: 'oi', 公司資料: 'ld', 錢流去哪: 'grp' };", HL_L + ", ['外資持股比率', 'fh'],",
        "  ['52週', 'w52'], ['區間高', 'w52'], ['區間低', 'w52'], ['本益比', 'pe'], ['股價淨值比', 'pb'], ['殖利率', 'dy'], ['市值', 'mc'], ['週轉率', 'to']];"
        "   // 第 72 輪 F72-1：個股頁頭與基本面小卡"], HP_L]
OLD = [[RK_L + " };", "Object.assign(RANK_HELP, { tv: 'tv' });" + " " * 44 + "// 第 70 輪 F70-1：成交額排行（上一行的字不變）"],
       [SC_L + " };", "Object.assign(SCR_HELP, { tv: 'tv', a20: 'tv', mc: 'mc', p: 'lm', lyr: 'ld' });      // 第 70 輪 F70-1：新名詞與今日漲幅（上一行的字不變）"],
       [H2_L + " };", HL_L + "];", "Object.assign(HELP_H2, { 期貨法人未平倉: 'oi', 公司資料: 'ld', 錢流去哪: 'grp' }); HELP_L.push(['外資持股比率', 'fh']);   "
        "// 第 70 輪 F70-1（上兩個對照表的字不變）"],
       [HP_L[0][:-1] + "];", "HELP_P.push(['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos'], ['ROE 用近 4 季淨利與平均權益', 'roe']);   "
        "// 第 71 輪：比較頁點線說明、基本面估值說明、季報卡 ROE 說明（上一行的字不變）"]]
ADDS = ("Object.assign(RANK_HELP", "Object.assign(SCR_HELP", "Object.assign(HELP_H2", "HELP_L.push(", "HELP_P.push(")
HL8 = [["52週", "w52"], ["區間高", "w52"], ["區間低", "w52"], ["本益比", "pe"], ["股價淨值比", "pb"], ["殖利率", "dy"], ["市值", "mc"], ["週轉率", "to"]]
HL = T68.HL[:5] + [["外資持股比率", "fh"]] + HL8
W52_D = re.search(r"^\| w52 \| 52 週高低 \| (.+?) \| \|$", (ROOT / "docs" / "iterations" / "124" / "02-pm.md").read_text(encoding="utf-8"), re.M).group(1)   # 第 124 輪改用 124/02-pm.md
W52 = f"    ['w52', '52 週高低', '{W52_D}'],"
W52_OLD = "    ['w52', '52 週高低', '資料日往前一年內的最高與最低價（還原價）。距 52 週高 = (52 週高 − 收盤) ÷ 52 週高。'],"
CNT = {"'52週高'": 1, "'52週低'": 1, "'區間高'": 1, "'區間低'": 1, "'本益比'": 4, "'股價淨值比'": 1, "'殖利率'": 2, "'市值'": 1, "'週轉率'": 1, "'法人5日'": 2}
APP_CNT = {"'本益比'": 2, "'殖利率'": 3, "'市值'": 1, "'週轉率'": 2, "'法人5日'": 1}         # 對照表本身不算（PM 唯讀核對表）
BIND = [("(hlFrom ? hlSub + '，還原' : '還原權值') + spSub", 2), ("一律用還原價，事件與係數同比較頁", 1)]
README_T, README_R = (next(l for l in PM.splitlines() if l.startswith(f"   `{k}")).strip()[1:-1] for k in ("python3 tests/test_iter72.py", "- 第 72 輪前端小項："))
ITER_H = "- 第 72 輪（2026-12-09 使用者選頁頭小卡連結 Q70-3＋合併對照表 F71-延伸a，五角色）。"
KEEP_R = {"- 第 68 輪前端小項：": "8d107a9b", "- 第 70 輪前端小項：": "9e4ffcdc", "- 第 71 輪前端小項：": "3f2958fe"}   # README 這三行不改


def old_src(app):
    for n, o in zip(NEW, OLD):
        a = "\n".join(n) + "\n"
        assert app.count(a) == 1, n[0]
        app = app.replace(a, "\n".join(o) + "\n")
    return app


# ─── 程式（驗收 1～4、7、14）──────────────────────────────────────────
def check_src(app=APP, strict=None):
    L = app.splitlines()
    try:
        o = old_src(app)
    except AssertionError:
        return False
    strict = SHA(app) == NEW_A if strict is None else strict
    return (all(L.count(l) == 1 for n in NEW for l in n) and not [s for s in ADDS if s in app]
            and [app.count(f"第 {i} 輪") for i in (68, 70, 71, 72)] == [4, 2, 0, 1]
            and all(len(re.findall(rf"^const {n}\b", app, re.M)) == 1 for n in ("RANK_HELP", "SCR_HELP", "HELP_H2", "HELP_L", "HELP_P"))
            and app.count(T68.HELPA) == app.count(T68.OBS) == app.count(T70.OBS) == 1 and not [w for w in NODE14 if w in "".join(sum(NEW, []))]
            and (not strict or SHA(o) == OLD_A))


# ─── 對照（驗收 5、6、8、10）──────────────────────────────────────────
def check_map(app=APP, hlp=HLP):
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "RANK_HELP", "SCR_HELP", "HELP_P"))
    m, t = _node(js + "\nconsole.log(JSON.stringify([HELP_H2, HELP_L, RANK_HELP, SCR_HELP, HELP_P]));"), T68._terms(hlp)
    if m is None or t is None:
        return True
    if "ERR" in (m, t):
        return False
    h2, hl, rk, sc, hp = m
    terms, groups = {x[0] for g in t for x in g[1]}, {g[0] for g in t}
    ps = [p for p, _ in hl]
    vals = list(h2.values()) + list(rk.values()) + list(sc.values()) + [v for _, v in hl + hp]
    return ([list(h2.items()), hl, list(rk.items()), list(sc.items()), hp]
            == [list(T70.H2.items()), HL, list(T70.RK.items()), list(T70.SC.items()), T71.HP] and T68.HL == HL
            and all(v in terms and v not in groups for v in vals) and not any(a != b and b.startswith(a) for a in ps for b in ps)
            and not [p for p in ps if p.startswith("法人")])


# ─── 小卡開頭的出現次數（驗收 9；R295、R296）──────────────────────────────
def check_count(site=None):
    site = site or SITE
    app = site["app.js"].replace(_grab(site["app.js"], "HELP_L"), "")
    return (all(site["stock.js"].count(k) == n for k, n in CNT.items()) and all(app.count(k) == APP_CNT.get(k, 0) for k in CNT)
            and not [k for k in CNT for f in ("compare.js", "tools.js") if k in site[f]]
            and not [p for p, _ in HL8 for v in site.values() if f'class="l">{p}' in v])   # 第 68 輪 5 組本來就是 HTML 字面


# ─── w52（驗收 11～13；R298）────────────────────────────────────────────
def check_help(hlp=HLP, stk=STK, strict=None):
    strict = SHA(hlp) == NEW_H if strict is None else strict
    return (hlp.splitlines().count(W52) == 1 and "股票與 ETF 都用還原價" in W52_D and "（還原價）" not in W52_D
            and "ETF 個股頁用原始價" not in hlp and sum(l.startswith("| w52 |") for l in PM.splitlines()) == 1
            and T45.check_data(hlp) == [] and T47.check_help(hlp) and all(stk.count(s) == n for s, n in BIND)
            and (not strict or SHA(hlp.replace(W52, W52_OLD)) == OLD_H))


# ─── helpLinks（驗收 15～21）：test_iter68 的簡易 DOM 替身 ─────────────────────
K = [("52週高", "w52"), ("52週低", "w52"), ("本益比", "pe"), ("殖利率", "dy"), ("法人5日", ""), ("市值", "mc"), ("週轉率", "to")]
ETF = [("52週高", "w52"), ("52週低", "w52"), ("近一年配息", ""), ("配息率", ""), ("最近除息", ""), ("成交額", "")]
NEWL = [("區間高", "w52"), ("區間低", "w52")] + K[2:]
FUND = [("本益比", "pe"), ("股價淨值比", "pb"), ("殖利率", "dy")]
CHIP = [("法人1日", ""), ("法人5日", ""), ("外資5日", ""), ("投信5日", ""), ("外資持股比率 12/09", "fh"), ("總市值（替身，開頭不同）", "")]
PG = lambda cs: [T68.STAT([t]) for t, _ in cs]
CASES = [("#/stock/2330/k", [PG(K)], 1), ("#/stock/0050/k", [PG(ETF)], 1), ("#/stock/1623/k", [PG(NEWL)], 1), ("#/stock/2330/fund", [PG(FUND)], 2),
         ("#/stock/2330/chip", [PG(CHIP)], 1), ("#/help/w52", [PG(K)], 1), ("#/stock/2330/chip", [PG(CHIP), PG(K)], 1)]
CARD = lambda t, i, hl=' data-hl="1"': f'<div class="card stat"><div class="l"{hl}>{t}{"　" + LINK(i) if i else ""}</div><div class="v">1</div></div>'
HTM = lambda cs: "".join(CARD(t, i) for t, i in cs)
EXPECT = [HTM(K), HTM(ETF), HTM(NEWL), HTM(FUND), HTM(CHIP), "".join(CARD(t, "", "") for t, _ in K), HTM(K)]


def check_dom(app=APP):
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "helpA", "helpLinks"))
    o = _node(js + T68.DOM + f"console.log(JSON.stringify({json.dumps(CASES, ensure_ascii=False)}.map(run)));")
    return o is None or (o == EXPECT and T68.check_dom(app) and T71.check_dom(app))


def test_src_map_dom():
    assert check_src()
    assert check_map()
    assert check_count()
    assert check_help()
    assert check_dom()
    if shutil.which("node"):
        for f in ("app.js", "help.js"):
            subprocess.run(["node", "--check", str(ROOT / "site" / f)], check=True)


# ─── 檔案、用詞、文件（驗收 22、28、29、32）──────────────────────────────
def check_files(html=HTML, app=APP, src=None):
    src = src or {n: SRC(f"site/{n}") for n in KEEP_V}
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return (v == {"app.js": SHA(app), **KEEP_V} and html.count("?v=") == 6 and f"?v={OLD_A}" not in html and f"?v={OLD_H}" not in html
            and all(SHA(src[n]) == h for n, h in KEEP_V.items()))


def check_words(app=APP, readme=README, it=ITER, me=None):
    seg = [l for l in app.splitlines() if "第 72 輪" in l] + sum(NEW, []) + [W52_D]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 72 輪", "python3 tests/test_iter72.py"))] + [l for l in it.splitlines() if l.startswith("- 第 72 輪")]
    s = "\n".join(seg + [me if me is not None else Path(__file__).read_text(encoding="utf-8")]).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter71.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 71 輪前端小項："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 71 輪（"))
    keep = all(sum(l.startswith(k) and SHA(l) == h for l in rl) == 1 for k, h in KEEP_R.items())
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1 and keep
            and README_T.index("#") == rl[t].index("#") and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 72 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印不斷言，驗收 31）──────────────────────────────
def test_data():
    d = ROOT / "site" / "data"
    f, s, e = d / "latest.json", d / "stocks" / "2330.json", d / "etfp" / "0050.json"
    if not f.exists() or not s.exists():
        print("  （沒有 site/data/latest.json 或 stocks/2330.json，略過）")
        return
    L, S = json.loads(f.read_text(encoding="utf-8")), json.loads(s.read_text(encoding="utf-8"))
    x, fd = (L.get("stocks") or {}).get("2330") or {}, S.get("fund") or {}
    n = len((json.loads(e.read_text(encoding="utf-8")).get("prices") or {}).get("d") or []) if e.exists() else "略過"
    print(f"  latest.date = {L.get('date')}；2330 h52 {'有' if 'h52' in x else '略過'}、l52 {'有' if 'l52' in x else '略過'}、"
          f"本益比 {fd.get('pe', '略過')}、殖利率 {fd.get('dy', '略過')}、mt {'有' if S.get('mt') else '略過'}；etfp/0050 日線 {n} 筆")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    w0 = sorted(WORDS)[0]
    rows = [
        ("HELP_L 拿掉市值", check_map, "app", [("['市值', 'mc'], ", "")]),
        ("本益比改連 pb", check_map, "app", [("['本益比', 'pe']", "['本益比', 'pb']")]),
        ("值改成組代號", check_map, "app", [("['52週', 'w52']", "['52週', 'px']")]),
        ("HELP_L 加法人（R296）", check_map, "app", [("['週轉率', 'to']];", "['週轉率', 'to'], ['法人', 'inst']];")]),
        ("開頭互為前綴", check_map, "app", [("['週轉率', 'to']];", "['週轉率', 'to'], ['本益', 'pe']];")]),
        ("52週 改 52 週", check_dom, "app", [("['52週', 'w52']", "['52 週', 'w52']")]),
        ("RANK_HELP 漏 tv", check_map, "app", [("lp: 'sbl', tv: 'tv' };", "lp: 'sbl' };")]),
        ("SCR_HELP 的 lyr 改 lm", check_map, "app", [("lyr: 'ld', xc", "lyr: 'lm', xc")]),
        ("HELP_H2 漏錢流去哪", check_map, "app", [(", 錢流去哪: 'grp' };", " };")]),
        ("HELP_P 順序對調", check_map, "app", [("['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos']",
                                              "['獲利大增時本益比會落到一年低點', 'pos'], ['點線 = 證交所', 'ixr']")]),
        ("第 68 輪原值改一個（R300）", check_map, "app", [("季報: 'eps'", "季報: 'rev'")]),
        ("加回 RANK_HELP 補行", check_src, "app", [("lp: 'sbl', tv: 'tv' };\n", "lp: 'sbl' };\nObject.assign(RANK_HELP, { tv: 'tv' });\n")]),
        ("加回 HELP_L.push", check_src, "app", [("const helpA", "HELP_L.push(['市值', 'mc']);\nconst helpA")]),
        ("加回 HELP_P.push", check_src, "app", [("function helpMore()", "HELP_P.push(['點線', 'ixr']);\nfunction helpMore()")]),
        ("新 JS 用 ??=", check_src, "app", [("['週轉率', 'to']];", "['週轉率', 'to']]; HELP_L ??= [];")]),
        ("第 70 輪字樣多一個", check_src, "app", [("// 第 72 輪 F72-1", "// 第 72 輪（第 70 輪）F72-1")]),
        ("同一檔另一行改字", lambda app: check_src(app, True), "app", [("aria-label=\"成交額門檻\"", "aria-label=\"成交額門檻 \"")]),
        ("startsWith 改 includes", check_dom, "app", [("HELP_L.find(([p]) => t.startsWith(p))", "HELP_L.find(([p]) => t.includes(p))")]),
        ("選擇器拿掉 .card.stat", check_dom, "app", [(", .card.stat > .l:not([data-hl])", ", .l:not([data-hl])")]),
        ("stock.js 52週高改字", check_count, "stock.js", [("'52週高'", "'52 週高'")]),
        ("stock.js 多一張本益比小卡", check_count, "stock.js", [("['股價淨值比', ", "['本益比', '--'], ['股價淨值比', ")]),
        ("tools.js 出現小卡開頭", check_count, "tools.js", [("\n", "\nconst x = ['市值'];\n")]),
        ("stock.js 還原字樣拿掉", lambda stk: check_help(stk=stk), "stk", [("'，還原' : '還原權值'", "'' : '還原權值'")]),
        ("w52 改回（還原價）", check_help, "hlp", [(W52_D, W52_OLD[23:-3])]),
        ("w52 寫成 test_iter47 禁句", check_help, "hlp", [("股票與 ETF 都用還原價", "ETF 個股頁用原始價")]),
        ("w52 和 PM 不一致", check_help, "hlp", [("股票與 ETF 都用還原價", "股票、ETF 都用還原價")]),
        ("help.js 另一行改字", lambda hlp: check_help(hlp, strict=True), "hlp", [("'週轉率', '今日", "'週轉率', ' 今日")]),
        ("?v= 沒更新", check_files, "html", [(f"app.js?v={SHA(APP)}", f"app.js?v={OLD_A}")]),
        ("help.js ?v= 沒更新", check_files, "html", [(f"help.js?v={KEEP_V['help.js']}", f"help.js?v={OLD_H}")]),
        *[(f"{n} 被改", check_files, "src", [(n, "\n", "\n\n")]) for n in ("stock.js", "compare.js", "tools.js", "app.css")],
        ("新註解有詞表詞", check_words, "app", [("// 第 72 輪 F72-1：個股頁頭", f"// 第 72 輪 F72-1：{w0}個股頁頭")]),
        ("README 測試指令缺", check_docs, "readme", [(README_T + "\n", "")]),
        ("README 說明行位置錯", check_docs, "readme", [(README_R + "\n", ""), ("- 第 71 輪前端小項：", README_R + "\n- 第 71 輪前端小項：")]),
        ("README 第 71 輪行被改", check_docs, "readme", [("- 第 71 輪前端小項：「", "- 第 71 輪前端小項：（")]),
        ("第 72 輪行缺", check_docs, "it", [(ITER_H, "- 第 7２ 輪")]),
    ]
    bad = []
    for name, fn, k, pairs in rows:
        if k == "src":
            src = {n: SRC(f"site/{n}") for n in KEEP_V}
            f, a, b = pairs[0]
            src[f] = _mut(src[f], a, b)
            r = fn(src=src)
        elif k in SITE:
            site = dict(SITE)
            for a, b in pairs:
                site[k] = _mut(site[k], a, b)
            r = fn(site)
        else:
            s = {"app": APP, "html": HTML, "readme": README, "it": ITER, "hlp": HLP, "stk": STK}[k]
            for a, b in pairs:
                s = _mut(s, a, b)
            r = fn(s) if k in ("stk",) or fn.__name__ == "<lambda>" else fn(**{k: s})
        if r is True or r == []:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
