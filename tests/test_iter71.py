"""第 71 輪（不連網、不連資料庫）：比較頁點線說明、基本面估值說明、季報卡 ROE 說明加「名詞說明 →」（F71-1；Q70-4、Q68-2）。
app.js 只在 const HELP_P 之後補 1 行 HELP_P.push；完整對照（const ＋補行）在 node 取值；helpMore 用 test_iter68 的簡易 DOM 替身執行；
三個開頭在 compare.js、stock.js 的原文與外層元素另外鎖住（R290、R291）。改前原始碼由現行原始碼拿掉補行重建，雜湊須等於改前 app.js。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter71.py
"""
import difflib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter68 as T68  # noqa: E402
import test_iter70 as T70  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, HTML, README, ITER, PM = (SRC(p) for p in ("site/app.js", "site/index.html", "README.md", "docs/iterations/README.md", "docs/iterations/71/02-pm.md"))
SITE = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "site").glob("*.js"))} | {"index.html": HTML}
_grab, _node, _mut, SHA, NODE14, LINK, WORDS = T68._grab, T68._node, T68._mut, T68.SHA, T68.NODE14, T68.LINK, T70.WORDS
OLD_A, NEW_A = "dc0333a9", "4b48b91e"                          # 改前、本輪套用後的 app.js sha1 前 8 碼
KEEP_V = {"app.css": "d1508f41", "stock.js": "049b4b33", "tools.js": "0a050889", "help.js": "6e078421", "compare.js": "4e7e7d19"}

# ─── 逐字（02-pm.md 二之一 A）──────────────────────────────────────────
ADD = ("HELP_P.push(['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos'], ['ROE 用近 4 季淨利與平均權益', 'roe']);   "
       "// 第 71 輪：比較頁點線說明、基本面估值說明、季報卡 ROE 說明（上一行的字不變）\n")
P_CONST = "const HELP_P = [['加權指數同期：', 'tr'], ['加權報酬指數（含息）同期：', 'ixr'], ['含息報酬為 ', 'tr'], ['當沖占市場成交量：', 'dtr']];"
NEW = [["點線 = 證交所", "ixr"], ["獲利大增時本益比會落到一年低點", "pos"], ["ROE 用近 4 季淨利與平均權益", "roe"]]
HP = T70.HP + NEW
ANCHOR = [("compare.js", '<div class="muted small">點線 = 證交所'), ("stock.js", "<div class=\"muted small val-note\">${noteHTML('獲利大增時本益比會落到一年低點"),
          ("stock.js", "const short = 'ROE 用近 4 季淨利與平均權益")]
BS_DIV = '<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div>'
README_T, README_R = (next(l for l in PM.splitlines() if l.startswith(f"   `{k}")).strip()[1:-1] for k in ("python3 tests/test_iter71.py", "- 第 71 輪前端小項："))
ITER_H = "- 第 71 輪（2026-12-09 主流程選名詞連結收尾 Q70-4、Q68-2 剩下的，使用者授權自動執行，五角色）。"
KEEP_R = {"- 第 68 輪前端小項：": "8d107a9b", "- 第 70 輪前端小項：": "9e4ffcdc"}          # README 這兩行不改


# ─── 程式（驗收 1～3、9）────────────────────────────────────────────────
def check_src(app=APP, strict=None):
    L = app.splitlines(True)
    if app.count(ADD) != 1 or ADD not in L:
        return False
    i = L.index(ADD)
    o = app.replace(ADD, "")
    strict = SHA(app) == NEW_A if strict is None else strict
    d = [l for l in difflib.unified_diff(o.splitlines(), app.splitlines(), n=0, lineterm="") if not l.startswith(("---", "+++", "@@"))]
    return (L[i - 1].rstrip("\n") == P_CONST and L[i + 1] == "function helpMore() {\n" and _grab(app, "HELP_P") == P_CONST
            and app.count("第 70 輪") == 5 and app.count("第 71 輪") == 1 and not [w for w in NODE14 if w in ADD]
            and app.count("HELP_P.push(") == 1 and len(re.findall(r"^function helpMore\(", app, re.M)) == 1
            and (not strict or (SHA(o) == OLD_A and [l[0] for l in d] == ["+"])))


# ─── 對照（驗收 4、5、8）────────────────────────────────────────────────
def check_map(app=APP, hlp=SITE["help.js"]):
    add = "\n".join(l for l in app.splitlines() if l.startswith("HELP_P.push("))
    hp, t = _node(_grab(app, "HELP_P") + "\n" + add + "\nconsole.log(JSON.stringify(HELP_P));"), T68._terms(hlp)
    if hp is None or t is None:
        return True
    if "ERR" in (hp, t):
        return False
    terms, groups = {x[0] for g in t for x in g[1]}, {g[0] for g in t}
    ps = [p for p, _ in hp]
    return (hp == HP and hp[:4] == T70.HP and all(v in terms and v not in groups for _, v in hp)
            and not any(a != b and b.startswith(a) for a in ps for b in ps))


# ─── 原文開頭與外層元素（驗收 6、7；R290、R291）──────────────────────────────
def check_anchor(site=None):
    site = site or SITE
    every = "".join(re.sub(r"^HELP_P\.push\(.*\n", "", v, flags=re.M) for v in site.values())      # 對照補行本身不算
    bs = _grab(site["stock.js"], "renderBs")
    return (all(every.count(p) == 1 for p, _ in NEW) and all(site[f].count(a) == 1 for f, a in ANCHOR)
            and ANCHOR[2][1] in bs and bs.count(BS_DIV) == 1 and bs.index(ANCHOR[2][1]) < bs.index(BS_DIV))


# ─── helpMore（驗收 10～17）：test_iter68 的 DOM 替身＋test_iter70 的 run2 ───────
NOTE = lambda s, f: f'<details class="note"><summary>{s}<i>說明</i></summary><div>{f}</div></details>'
MS = T70.MS
N_POS, N_ROE, N_BT = (NOTE("獲利大增時本益比會落到一年低點，位置低不代表…", "一年位置 = 近 242 個交易日中…"),
                      NOTE("ROE 用近 4 季淨利與平均權益；資產、負債、淨值是季底數字", "ROE（近 4 季）= 近 4 季…"), NOTE("灰柱只表示數值大小，不比較增減；…", "柱的季別…"))
DOT = "點線 = 證交所「發行量加權股價報酬指數」：把成分股的現金股利再投入指數計算…"
P_CMP = [MS("muted small", "表格依加入順序排列。…"), MS("muted small", DOT)]
P_FUND = [MS("muted small val-note", N_POS), MS("small val-note fin-note", "獲利大增時本益比會落到一年低點（替身）"), MS("muted small", N_ROE), MS("muted small", N_BT)]
P_MISS = [MS("muted small", "加權報酬指數（含息）在 11/03 沒有資料，這個區間不畫點線。")]
CASES = [("#/compare/2330,0050/w", P_CMP, "M"), ("#/stock/2330/fund", P_FUND, "MM"), ("#/compare/2330,0050/w", P_MISS, "M"),
         ("#/help/roe", P_FUND, "M"), ("#/etf", T70.P_LINE, "M")]
M = ' data-hm="1"'
D = lambda c, t: f'<div class="{c}"{M}>{t}</div>'
FUND = (D("muted small val-note", N_POS + "　" + LINK("pos")) + '<div class="small val-note fin-note">獲利大增時本益比會落到一年低點（替身）</div>'
        + D("muted small", N_ROE + "　" + LINK("roe")) + D("muted small", N_BT))
EXPECT = [D("muted small", "表格依加入順序排列。…") + D("muted small", DOT + "　" + LINK("ixr")), FUND, D("muted small", P_MISS[0][2][0]),
          re.sub(r"　<a class=\"muted small nw\"[^>]*>名詞說明 →</a>", "", FUND).replace(M, ""), T70.EXPECT[2]]


def check_dom(app=APP):
    add = "\n".join(l for l in app.splitlines() if l.startswith("HELP_P.push("))
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "helpA", "helpLinks", "HELP_S", "HELP_I", "HELP_P")) + "\n" + add + "\n" + _grab(app, "helpMore")
    o = _node(js + T68.DOM + T70.RUN + f"console.log(JSON.stringify({json.dumps(CASES, ensure_ascii=False)}.map(run2)));")
    return o is None or (o == EXPECT and T70.check_dom(app))


def test_src_map_dom():
    assert check_src()
    assert check_map()
    assert check_anchor()
    assert check_dom()
    if shutil.which("node"):
        subprocess.run(["node", "--check", str(ROOT / "site" / "app.js")], check=True)


# ─── 檔案、用詞、文件（驗收 18、24、25）──────────────────────────────────
def check_files(html=HTML, app=APP, src=None):
    src = src or {n: SRC(f"site/{n}") for n in KEEP_V}
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return (v == {"app.js": SHA(app), **KEEP_V} and html.count("?v=") == 6 and f"?v={OLD_A}" not in html
            and all(SHA(src[n]) == h for n, h in KEEP_V.items()))


def check_words(app=APP, readme=README, it=ITER, me=None):
    seg = [l for l in app.splitlines() if "第 71 輪" in l] + [l for l in readme.splitlines() if l.startswith(("- 第 71 輪", "python3 tests/test_iter71.py"))]
    seg += [l for l in it.splitlines() if l.startswith("- 第 71 輪")] + [me if me is not None else Path(__file__).read_text(encoding="utf-8")]
    s = "\n".join(seg)
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter70.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 70 輪前端小項："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 70 輪（"))
    keep = all(sum(l.startswith(k) and SHA(l) == h for l in rl) == 1 for k, h in KEEP_R.items())
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1 and keep
            and README_T.index("#") == rl[t].index("#") and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 71 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印不斷言，驗收 27）──────────────────────────────
def test_data():
    f, s = ROOT / "site" / "data" / "latest.json", ROOT / "site" / "data" / "stocks" / "2330.json"
    if not f.exists() or not s.exists():
        print("  （沒有 site/data/latest.json 或 stocks/2330.json，略過）")
        return
    L, S = json.loads(f.read_text(encoding="utf-8")), json.loads(s.read_text(encoding="utf-8"))
    print(f"  latest.date = {L.get('date')}；ixr.d = {(L.get('ixr') or {}).get('d') or '略過'}（比較頁點線依區間內是否有資料）；"
          f"2330 估值 {'有' if S.get('val') else '略過'}（估值說明行）；資產負債 bs {'有' if S.get('bs') else '略過'}（季報卡 ROE 說明行）")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    w0 = sorted(WORDS)[0]
    FIN = "$('#finBox').insertAdjacentHTML('beforeend', `"     # renderBs 那一處（同樣的說明行 stock.js 共 5 處）
    MS_SEL = "div.muted.small:not([data-hm])').forEach"
    MORE = _grab(APP, "helpMore") + "\n"
    rows = [
        ("補行開頭打錯一字", check_dom, "app", [("['點線 = 證交所', 'ixr']", "['點線＝證交所', 'ixr']")]),
        ("值改成組代號", check_map, "app", [("['ROE 用近 4 季淨利與平均權益', 'roe']", "['ROE 用近 4 季淨利與平均權益', 'fund']")]),
        ("pos 改成不存在的代號", check_map, "app", [("落到一年低點', 'pos']", "落到一年低點', 'posx']")]),
        ("補行拿掉一組", check_map, "app", [("['點線 = 證交所', 'ixr'], ", "")]),
        ("改到 const HELP_P 的字", check_src, "app", [("['含息報酬為 ', 'tr']", "['含息報酬為', 'tr']")]),
        ("補行移到 helpMore 之後", check_src, "app", [(ADD, ""), (MORE, MORE + ADD)]),
        ("startsWith 改 includes", check_dom, "app", [("HELP_P.find(([p]) => t.startsWith(p))", "HELP_P.find(([p]) => t.includes(p))")]),
        ("選擇器拿掉 .muted", check_dom, "app", [(MS_SEL, MS_SEL.replace("div.muted.small", "div.small"))]),
        ("新 JS 用 ??=", check_src, "app", [("HELP_P.push(", "HELP_P ??= []; HELP_P.push(")]),
        ("compare.js 點線說明改字", check_anchor, "compare.js", [("點線 = 證交所「", "點線為證交所「")]),
        ("stock.js 估值說明改字", check_anchor, "stock.js", [("noteHTML('獲利大增時本益比會落到", "noteHTML('獲利大幅增加時本益比會落到")]),
        ("stock.js ROE 說明改字", check_anchor, "stock.js", [("const short = 'ROE 用近 4 季", "const short = 'ROE 以近 4 季")]),
        ("ROE 說明行不再是 muted small", check_anchor, "stock.js", [(FIN + BS_DIV, FIN + BS_DIV.replace("muted small", "small"))]),
        ("開頭在 site 出現第 2 次", check_anchor, "tools.js", [("\n", "\n// 點線 = 證交所\n")]),
        ("?v= 沒更新", check_files, "html", [(f"app.js?v={SHA(APP)}", f"app.js?v={OLD_A}")]),
        ("stock.js 被改", check_files, "src", [("stock.js", "function", "function ")]),
        ("compare.js 被改", check_files, "src", [("compare.js", "function", "function ")]),
        ("help.js 被改", check_files, "src", [("help.js", "'", "' ", )]),
        ("註解有詞表詞", check_words, "app", [("ROE 說明（上一行的字不變）", f"ROE 說明（上一行的字不變）{w0}")]),
        ("README 測試指令缺", check_docs, "readme", [(README_T + "\n", "")]),
        ("README 說明行位置錯", check_docs, "readme", [(README_R + "\n", ""), ("- 第 70 輪前端小項：", README_R + "\n- 第 70 輪前端小項：")]),
        ("README 第 70 輪行被改", check_docs, "readme", [("- 第 70 輪前端小項：名詞", "- 第 70 輪前端小項：補名詞")]),
        ("第 71 輪行缺", check_docs, "it", [(ITER_H, "- 第 7１ 輪")]),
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
            src = {"app": APP, "html": HTML, "readme": README, "it": ITER}[k]
            for a, b in pairs:
                src = _mut(src, a, b)
            r = fn(**{k: src})
        if r is True or r == []:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
