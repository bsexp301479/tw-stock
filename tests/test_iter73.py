"""第 73 輪（不連網、不連資料庫）：名詞小辭典補「停資、停券」（mstop）與「股本變動」（cchg）（F73-1），選股 SCR_HELP 補 xc、xm（F73-2，Q70-2）。
help.js 的 HELP 在 node 取值後和 73/02-pm.md 二之一 B 逐字比對；改前原始碼由現行原始碼把本輪改動換回去重建，雜湊須等於改前檔案；
詞條寫的數字與規則和 export.py、app.js、stock.js 的程式片段綁在一起（R303）；選股「名詞說明：」一行取出原樣在 node 執行。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter73.py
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
import test_iter72 as T72  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, EXP, HTML, README, ITER, PM = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/help.js", "twstock/export.py", "site/index.html",
                                                               "README.md", "docs/iterations/README.md", "docs/iterations/73/02-pm.md"))
_grab, _node, _mut, SHA, NODE14, WORDS, BL, DIV = T68._grab, T68._node, T68._mut, T68.SHA, T68.NODE14, T70.WORDS, T68.BL, T68.DIV
OLD_A, OLD_H, NEW_A = "c657f579", "7f0b4499", "acb1e66a"              # 改前 app.js、help.js，本輪套用後 app.js 的 sha1 前 8 碼
KEEP_V = {"app.css": "089b4d6a", "stock.js": "002f3f82", "tools.js": "fa7b3e1a", "compare.js": "cb27dc20", "help.js": "ae8dd6fa"}

# ─── 逐字（02-pm.md 二之一 A、B、D、E）─────────────────────────────────────
WANT = {k: [k, n, d] for k, n, d in re.findall(r"^\| (mstop|cchg) \| (.+?) \| (.+?) \| \|$", PM + "\n" + SRC("docs/iterations/177/02-pm.md") + "\n" + SRC("docs/iterations/188/02-pm.md") + "\n" + SRC("docs/iterations/221/02-pm.md") + "\n" + SRC("docs/iterations/268/02-pm.md") + "\n" + SRC("docs/iterations/279/02-pm.md") + "\n" + SRC("docs/iterations/302/02-pm.md"), re.M)}   # 第 177 輪 D1575：cchg 改用 177/02-pm.md
ROW = {k: f"    ['{k}', '{v[1]}', '{v[2]}']," for k, v in WANT.items()}
SC_OLD = "  nxd: 'nx', mnd: 'mn', pb: 'pb', pbp: 'pos', xd: 'alert', xt: 'alert', tv: 'tv', a20: 'tv', mc: 'mc', p: 'lm', lyr: 'ld' };"
SC_NEW = SC_OLD[:-3].replace("mc: 'mc', ", "mc: 'mc', mcl: 'mc', ") + ", xc: 'cchg', xm: 'mstop' };"   # 第 200 輪 A200-1 加 mcl
README_T, README_R = (next(l for l in PM.splitlines() if l.startswith(f"   `{k}")).strip()[1:-1] for k in ("python3 tests/test_iter73.py", "- 第 73 輪前端小項："))
ITER_H = "- 第 73 輪（2026-12-09 使用者授權自動執行，選股排除條件補詞條 Q70-2，五角色）。"
KEEP_R = {"- 第 68 輪前端小項：": "8d107a9b", "- 第 70 輪前端小項：": "9e4ffcdc", "- 第 71 輪前端小項：": "3f2958fe", "- 第 72 輪前端小項：": "6aa5dc88"}
# 對照表（二之一 B，R303）：[(檔, 片段, 次數)]；詞條要含的字
BIND = [("exp", 'CAP_TYPES = ("權", "權息", "減", "面", "調")', 1), ("exp", "CAP_DAYS = 90\n", 1), ("exp", 'abs(e["r"] / e["p"] - 1) >= 0.1', 1),
        ("exp", '(today - date.fromisoformat(e["d"])).days <= CAP_DAYS', 1), ("exp", '"mnt": (r.get("nt") or None) if market == "TWSE" else re.sub("[^OX]", "", r.get("nt") or "") or None}', 1),
        ("app", "{ id: 'xc', g: '排除', label: '估值條件排除 90 天內股本變動', sw: true, f: null, n: x => x.cap === 1 }", 1),
        ("app", "{ id: 'xm', g: '排除', label: '排除停資停券（註記 O、X）', title: 'O = 停止融資、X = 停止融券；不在融資融券清單的股票（例如剛上市）沒有註記，不會排除', sw: true, f: x => !(x.mnt && /[OX]/.test(x.mnt)) }", 1),
        ("app", "const SCREEN_DEFAULT = { xd: 1, xn: 1, xc: 1, o: 'tv' };", 1), ("app", "const valGuard = (x, st) => !st.xc || x.cap !== 1;", 1),
        ("app", 'title="90 天內有除權、減資或面額變更', 1),
        ("stk", "const MARGIN_NOTE = { O: '停止融資', X: '停止融券', '@': '融資分配', '%': '融券分配', '!': '停止買賣' };", 1)]
TERM = {"cchg": ("10% 以上", "90 天內（日曆天）", "除權（含除權息）、減資、面額變更（股票分割）", "反推", "只除息的不算", "本益比、殖利率排行不列", "選股的估值條件預設排除，可關閉"),
        "mstop": ("O = 停止融資、X = 停止融券", "@ 融資分配、% 融券分配、! 停止買賣不排除", "上櫃的註記只解讀 O 與 X", "排除停資停券")}


def old_help(hlp):
    for r in ROW.values():
        assert hlp.count(r + "\n") == 1, r[:20]
        hlp = hlp.replace(r + "\n", "")
    return hlp


# ─── 名詞（驗收 1～6、28）──────────────────────────────────────────────
def check_help(hlp=HLP, strict=None):
    H = T45._data(hlp)
    if H is None:
        return True
    try:
        O = T45._data(old_help(hlp))
    except AssertionError:
        return False
    G, X, OX = {g[0]: [x[0] for x in g[2]] for g in H}, {x[0]: x for g in H for x in g[2]}, {x[0]: x for g in O for x in g[2]}
    ids, links, c, f = [g[0] for g in H] + [x[0] for g in H for x in g[2]], [x for x in X.values() if len(x) == 5], G["credit"], G["fund"]
    strict = SHA(hlp) == "f47f5f6c" if strict is None else strict
    return (len(WANT) == 2 and sum(l.startswith(("| mstop |", "| cchg |")) for l in PM.splitlines()) == 2
            and len(H) == 8 and len(X) == 60 and len(links) == 36 and len(ids) == len(set(ids)) and all(X.get(k) == w for k, w in WANT.items())
            and c[-2:] == ["sbl", "mstop"] and f[f.index("band") + 1:f.index("band") + 3] == ["cchg", "eps"] and f[-3:] == ["rev", "roe", "mn"]
            and f[f.index("eps") + 1] == "ld" and X["cap"] == OX["cap"] and {k: v for k, v in X.items() if k not in WANT} == OX
            and not any(n in X[k][2] for k in WANT for n in ("0.15%", "0.3%", "2.11%", "2027", "2 萬"))
            and T45.check_data(hlp) == [] and T47.check_help(hlp) and (not strict or SHA(old_help(hlp)) == OLD_H))


def check_bind(hlp=HLP, app=APP, stk=STK, exp=EXP):
    src, rf = {"app": app, "stk": stk, "exp": exp}, _grab(app, "RANK_FILTER")
    row = {k: next((l for l in hlp.splitlines() if l.startswith(f"    ['{k}', ")), "") for k in TERM}
    pe = re.findall(r"\{ id: '(\w+)', g: '基本面', [^\n]*?val: true", _grab(app, "SCREEN_CONDS"))
    return (all(src[k].count(s) == n for k, s, n in BIND) and rf.count("x.cap !== 1") == 2
            and "x.cap !== 1" in re.search(r" pe: x => [^,]+", rf).group(0) and pe == ["pe", "dy", "pb", "pbp"]
            and all(t in row[k] for k, ts in TERM.items() for t in ts) and "息" not in re.search(r"CAP_TYPES = \((.+)\)", exp).group(1).replace("權息", ""))


# ─── 對照（驗收 7～11、13）──────────────────────────────────────────────
def check_src(app=APP, strict=None):
    strict = SHA(app) == NEW_A if strict is None else strict
    return (app.splitlines().count(SC_NEW) == 1 and app.count(SC_OLD) == 0 and not [s for s in T72.ADDS if s in app]
            and [app.count(f"第 {i} 輪") for i in (68, 70, 72, 73)] == [4, 2, 1, 0] and not [w for w in NODE14 if w in SC_NEW]
            and (not strict or SHA(app.replace(SC_NEW, SC_OLD)) == OLD_A))


def check_map(app=APP, hlp=HLP):
    sc, t = _node(_grab(app, "SCR_HELP") + "\nconsole.log(JSON.stringify(Object.entries(SCR_HELP)));"), T68._terms(hlp)
    if sc is None or t is None:
        return True
    if "ERR" in (sc, t):
        return False
    terms, groups = {x[0] for g in t for x in g[1]}, {g[0] for g in t}
    conds = re.findall(r"\{ id: '(\w+)'", _grab(app, "SCREEN_CONDS"))
    return (sc == [list(x) for x in T68.SC.items()] and len(sc) == 69 and sc[-2:] == [["xc", "cchg"], ["xm", "mstop"]]
            and all(v in terms and v not in groups for _, v in sc) and set(conds) - {k for k, _ in sc} == T68.NO_SC and {k for k, _ in sc} <= set(conds))


SC_CASES = [["xd", "xn", "xc"], ["xm"], ["mk", "xn", "xc", "xm"], ["mk", "xn"], ["pe", "dy", "xd", "xn", "xc", "xm"]]
SC_EXPECT = [DIV(BL("alert", "處置股、注意股"), BL("cchg", "股本變動")), DIV(BL("mstop", "停資、停券")), DIV(BL("cchg", "股本變動"), BL("mstop", "停資、停券")), "",
             DIV(BL("pe", "本益比"), BL("dy", "殖利率"), BL("alert", "處置股、注意股"), BL("cchg", "股本變動"), BL("mstop", "停資、停券"))]


def check_scr(app=APP, hlp=HLP):
    line = next((l.strip() for l in app.splitlines() if "名詞說明：${u.map" in l), None)
    if not line:
        return False
    o = _node(_grab(app, "SCR_HELP") + "\n" + _grab(hlp, "HELP") + f"\nconsole.log(JSON.stringify({json.dumps(SC_CASES)}.map(ids => {{ "
              f"const conds = ids.map(id => ({{ id }})); try {{ return `{line}`; }} catch (e) {{ return 'ERR'; }} }})));")
    return (o is None or o == SC_EXPECT) and T70.check_scr(app, hlp)


def test_help_map_scr():
    assert check_help()
    assert check_bind()
    assert check_src()
    assert check_map()
    assert check_scr()
    if shutil.which("node"):
        for f in ("app.js", "help.js"):
            subprocess.run(["node", "--check", str(ROOT / "site" / f)], check=True)


# ─── 檔案、用詞、文件（驗收 20、26、27、31）──────────────────────────────
def check_files(html=HTML, app=APP, src=None):
    src = src or {n: SRC(f"site/{n}") for n in KEEP_V}
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return (v == {"app.js": SHA(app), **KEEP_V} and html.count("?v=") == 6 and f"?v={OLD_A}" not in html and f"?v={OLD_H}" not in html
            and all(SHA(src[n]) == h for n, h in KEEP_V.items()))


def check_words(hlp=HLP, readme=README, it=ITER, me=None):
    seg = [SC_NEW] + [l for l in hlp.splitlines() if l.startswith(("    ['mstop'", "    ['cchg'"))]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 73 輪", "python3 tests/test_iter73.py"))] + [l for l in it.splitlines() if l.startswith("- 第 73 輪")]
    s = "\n".join(seg + [me if me is not None else Path(__file__).read_text(encoding="utf-8")]).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter72.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 72 輪前端小項："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 72 輪（"))
    keep = all(sum(l.startswith(k) and SHA(l) == h for l in rl) == 1 for k, h in KEEP_R.items())
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1 and keep
            and README_T.index("#") == rl[t].index("#") and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 73 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印不斷言，驗收 30）──────────────────────────────
def test_data():
    f, g = ROOT / "site" / "data" / "screen.json", ROOT / "site" / "data" / "latest.json"
    if not f.exists() or not g.exists():
        print("  （沒有 site/data/screen.json 或 latest.json，略過）")
        return
    S, L = json.loads(f.read_text(encoding="utf-8")), json.loads(g.read_text(encoding="utf-8")).get("stocks") or {}
    rows = list(zip(S.get("codes") or [], S.get("cap") or [], S.get("mnt") or []))
    ox = sum(bool(m and re.search("[OX]", m)) for _, _, m in rows)
    otc = sum(bool(m) and (L.get(c) or {}).get("m") == "TPEx" for c, _, m in rows)
    print(f"  screen.d = {S.get('d')}；cap = 1 的 {sum(x == 1 for _, x, _ in rows)} 檔；mnt 含 O 或 X 的 {ox} 檔；mnt 非空的上櫃 {otc} 檔")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    w0 = sorted(WORDS)[0]
    rm, cc = ROW["mstop"] + "\n", ROW["cchg"] + "\n"
    sbl = re.search(r"    \['sbl', .*\n", HLP).group(0)
    eps, mn, fh = (re.search(rf"    \['{k}', .*\n", HLP).group(0) for k in ("eps", "mn", "fh"))
    rows = [
        ("mstop 改一字", check_help, "hlp", [("可能是暫時的", "可能是短暫的")]),
        ("cchg 改用代號 cap", check_help, "hlp", [("['cchg', '股本變動'", "['cap', '股本變動'")]),
        ("mstop 移到 chip 組", check_help, "hlp", [(rm, ""), (fh, fh + rm)]),
        ("mstop 移到 sbl 之前", check_help, "hlp", [(sbl + rm, rm + sbl)]),
        ("cchg 移到 eps 之後", check_help, "hlp", [(cc + eps, eps + cc)]),
        ("cchg 移到 fund 組尾", check_help, "hlp", [(cc, ""), (mn, mn + cc)]),
        ("mstop 加連結", check_help, "hlp", [("融資融券的資料日。']", "融資融券的資料日。', '看融資排行', '#/rank/m+']")]),
        ("其他名詞改一字", lambda hlp: check_help(hlp, True), "hlp", [("'週轉率', '今日", "'週轉率', ' 今日")]),
        ("刪掉 cchg", check_help, "hlp", [(cc, "")]),
        ("SCR_HELP 漏 xc", check_map, "app", [("xc: 'cchg', ", "")]),
        ("SCR_HELP 漏 xm", check_map, "app", [(", xm: 'mstop'", "")]),
        ("xc 對到 cap", check_map, "app", [("xc: 'cchg'", "xc: 'cap'")]),
        ("xc 對到組代號 fund", check_map, "app", [("xc: 'cchg'", "xc: 'fund'")]),
        ("xm 對到 margin", check_map, "app", [("xm: 'mstop'", "xm: 'margin'")]),
        ("另起補行（R299）", check_src, "app", [(SC_NEW + "\n", SC_OLD + "\nObject.assign(SCR_HELP, { xc: 'cchg', xm: 'mstop' });\n")]),
        ("mk 也加對照（R306）", check_map, "app", [("xm: 'mstop' };", "xm: 'mstop', mk: 'ld' };")]),
        ("CAP_DAYS 改 60", check_bind, "exp", [("CAP_DAYS = 90\n", "CAP_DAYS = 60\n")]),
        (">= 0.1 改 >= 0.2", check_bind, "exp", [('- 1) >= 0.1', '- 1) >= 0.2')]),
        ("CAP_TYPES 加息", check_bind, "exp", [('"面", "調")', '"面", "調", "息")')]),
        ("mnt 拿掉上市判斷", check_bind, "exp", [('(r.get("nt") or None) if market == "TWSE" else re.sub("[^OX]", "", r.get("nt") or "") or None', 'r.get("nt") or None')]),
        ("xm 改 /[OX!]/", check_bind, "app", [("/[OX]/.test(x.mnt)", "/[OX!]/.test(x.mnt)")]),
        ("SCREEN_DEFAULT 拿掉 xc", check_bind, "app", [("xn: 1, xc: 1, o: 'tv'", "xn: 1, o: 'tv'")]),
        ("RANK_FILTER pe 拿掉 cap", check_bind, "app", [("pe: x => x.pe > 0 && x.cap !== 1", "pe: x => x.pe > 0")]),
        ("pb 拿掉 val", check_bind, "app", [("def: 1, val: true", "def: 1")]),
        ("MARGIN_NOTE 的 O 改字", check_bind, "stk", [("O: '停止融資'", "O: '暫停融資'")]),
        ("xc label 90 天改字", check_bind, "app", [("估值條件排除 90 天內", "估值條件排除 60 天內")]),
        ("詞條 10% 改 15%", check_bind, "hlp", [("相差 10% 以上", "相差 15% 以上")]),
        ("預設組合不列股本變動", check_scr, "app", [("xc: 'cchg', ", "")]),
        ("mk、xn 出現名詞說明", check_scr, "app", [("xm: 'mstop' };", "xm: 'mstop', xn: 'alert' };")]),
        ("新 JS 用 ??=", check_src, "app", [(SC_NEW, SC_NEW + " SCR_HELP.xc ??= 'cchg';")]),
        ("app.js 出現第 73 輪註解", check_src, "app", [(SC_NEW, SC_NEW + "   // 第 73 輪")]),
        ("同一檔另一行改字", lambda app: check_src(app, True), "app", [("aria-label=\"成交額門檻\"", "aria-label=\"成交額門檻 \"")]),
        ("app.js ?v= 沒更新", check_files, "html", [(f"app.js?v={SHA(APP)}", f"app.js?v={OLD_A}")]),
        ("help.js ?v= 沒更新", check_files, "html", [(f"help.js?v={KEEP_V['help.js']}", f"help.js?v={OLD_H}")]),
        *[(f"{n} 被改", check_files, "src", [(n, "\n", "\n\n")]) for n in ("stock.js", "compare.js", "tools.js", "app.css")],
        ("新詞條有詞表詞", check_words, "hlp", [("都改看近一年。']", f"都改看近一年{w0}。']")]),
        ("README 測試指令缺", check_docs, "readme", [(README_T + "\n", "")]),
        ("README 說明行位置錯", check_docs, "readme", [(README_R + "\n", ""), ("- 第 72 輪前端小項：", README_R + "\n- 第 72 輪前端小項：")]),
        ("README 第 72 輪行被改", check_docs, "readme", [("- 第 72 輪前端小項：個股", "- 第 72 輪前端小項：各個股")]),
        ("第 73 輪行缺", check_docs, "it", [(ITER_H, "- 第 7３ 輪")]),
    ]
    bad = []
    for name, fn, k, pairs in rows:
        if k == "src":
            src = {n: SRC(f"site/{n}") for n in KEEP_V}
            f, a, b = pairs[0]
            src[f] = _mut(src[f], a, b)
            r = fn(src=src)
        else:
            s = {"app": APP, "hlp": HLP, "stk": STK, "exp": EXP, "html": HTML, "readme": README, "it": ITER}[k]
            for a, b in pairs:
                s = _mut(s, a, b)
            r = fn(s) if fn.__name__ == "<lambda>" else fn(**{k: s})
        if r is True or r == []:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
