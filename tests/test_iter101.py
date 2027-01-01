"""第 101 輪（不連網、不連資料庫）：Q99-4 自選頁「沒有最新行情」卡補名稱（latest.json 的 gone）、Q99-15 個股頁沒有最新行情
又不在自選時不顯示「加入自選」、Q99-1 匯出清掉 etfp/ 不在名單的舊檔（R497～R499）。
網站取出 app.js／stock.js 的函式或那一行在 node 執行；匯出取出清檔那一段，在暫存資料夾執行（不碰 site/data）；
實際資料只讀 site/data（還沒用新版匯出時只查 etfp/ 涵蓋 etfs.rows）；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter101.py
"""
import hashlib
import json
import re
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, EXP, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "twstock/export.py", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD = {"app.js": "e97724c6", "stock.js": "3887b07a"}
KEEP = {"app.css": "fe61a4df", "tools.js": "e6b38ae4", "help.js": "65e690da", "compare.js": "db859ccd"}
README_T = "python3 tests/test_iter101.py                    # 第 101 輪測試（自選頁沒有最新行情卡的名稱、個股頁自選按鈕、匯出清掉 etfp/ 舊檔）"
HEAD = "- 第 101 輪自選與 ETF 舊檔："


# ─── 匯出：清掉 etfp/ 不在名單的舊檔（A9～A15）──────────────────────────
def _clean(src, files, edv, n_etf, dirs=("etfp",)):
    """在暫存資料夾建 files，執行清檔那一段；回傳 (剩下的檔案, 訊息)。"""
    a = src.index("\n    # 第 101 輪 Q99-1：清掉") + 1
    blk = textwrap.dedent(src[a:src.index("\n\n    if futures:", a)])
    mx = int(re.search(r"^ETFP_OLD_MAX = (\d+) ", src, re.M).group(1))
    with tempfile.TemporaryDirectory() as t:
        T = Path(t)
        for d in dirs:
            (T / d).mkdir()
        for f in files:
            (T / f).parent.mkdir(parents=True, exist_ok=True)
            (T / f).write_text("{}")
        ns = {"SITE_DATA_DIR": T, "edv": dict.fromkeys(edv, {}), "n_etf": n_etf, "re": re, "ETFP_OLD_MAX": mx}
        exec(blk, ns)
        return sorted(str(p.relative_to(T)) for p in T.rglob("*") if p.is_file()), ns["etfp_msg"]


KEEP_F = ["etfp/abc.json", "etfp/2330.txt", "etfp/.00986B.json.123.tmp", "etfp/123.json", "etfp/1234567.json", "etfp/0050b.json",
          "etfp/00631LL.json", "etfp/old/00999.json", "etfs/00986B.json", "stocks/00986B.json", "latest.json"]


def check_export(src=EXP):
    pr = '    print(f"  📌 ETF 個股 {n_etf} 檔，{kb_etf / 1024:.1f} MB（etfp/，原始價）{etfp_msg}")\n'
    if not (re.search(r"^ETFP_OLD_MAX = 20 ", src, re.M) and src.count(pr) == 1 and src.count(".unlink()") == 1
            and src.index("            n_etf, kb_etf = n_etf + 1,") < src.index("\n    # 第 101 輪 Q99-1：清掉") < src.index("\n\n    if futures:\n        fd_ = ")):
        return False
    w = ["etfp/0050.json", "etfp/00631L.json"]
    old = ["etfp/00986B.json", "etfp/020011.json"]
    r1 = _clean(src, w + old + KEEP_F, ["0050", "00631L"], 2)
    r2 = _clean(src, w + old + KEEP_F, [], 0)                                    # 這次一檔都沒寫 → 不刪
    many = [f"etfp/{9000 + k}.json" for k in range(21)]
    r3 = _clean(src, w + many, ["0050", "00631L"], 2)                            # 21 檔 → 超過上限不刪
    r4 = _clean(src, w + many[:20], ["0050", "00631L"], 2)                       # 20 檔 → 刪
    r5 = _clean(src, w + KEEP_F, ["0050", "00631L"], 2)                          # 沒有舊檔
    r6 = _clean(src, [], [], 0, dirs=())                                         # 沒有 etfp/
    return (r1 == (sorted(w + KEEP_F), "；清掉不在名單的舊檔 2 檔：00986B、020011")
            and r2 == (sorted(w + old + KEEP_F), "；⚠️ 不在名單的舊檔 4 檔，沒有刪除（這次寫 0 檔，上限 20 檔）")
            and r3 == (sorted(w + many), "；⚠️ 不在名單的舊檔 21 檔，沒有刪除（這次寫 2 檔，上限 20 檔）")
            and r4[0] == sorted(w) and r4[1].startswith("；清掉不在名單的舊檔 20 檔：9000、9001、") and r5 == (sorted(w + KEEP_F), "") and r6 == ([], ""))


def test_export():
    assert check_export()


# ─── 自選頁「沒有最新行情」卡與「已從自選移除」（A1～A4）──────────────────
GONE = {"2867": {"n": "三商壽", "i": "其他", "d": "2026-08-19"}, "6666": {"n": "a<b", "i": "其他", "d": "2025-11-26"}}
ROW = '<div class="al-row"><a href="#/stock/{0}"><b>{0}</b>{1}</a>{2}　<button class="chip" data-unwatch="{0}">移除</button></div>'


def check_watch(app=APP):
    m = re.search(r"已從自選移除 \$\{esc\((App\.watchUndo\..*?)\)\}\$\{App\.holdUndo", app)
    if not m:
        return False
    js = "\n".join(_grab(app, n) for n in ("esc", "fmt", "md", "GONE_OLD", "watchGone")) + """
const App = { latest: { date: '2026-12-21', stocks: { 2330: { n: '台積電' } }, etfs: { rows: {} }, gone: %s }, watch: new Set(), watchUndo: ['2330', '2867', '9999'] };
const holdLoad = () => ({ 2867: [1000, 5000] }), S = App.latest.stocks, R = App.latest.etfs.rows, out = {};
out.a = watchGone(['2867', '6666', '9999']); out.u = %s;
delete App.latest.gone; out.b = watchGone(['2867']); out.v = %s;
console.log(JSON.stringify(out));""" % (json.dumps(GONE, ensure_ascii=False), m.group(1), m.group(1))
    o = _node(js)
    if o is None:
        return "G[c] ? ` ${esc(G[c].n)}` : ''" in app
    if o == "ERR":
        return False
    hold = "　<span class=\"small nw\">持股 1,000 股，不在合計內</span>"
    rows = ROW.format("2867", " 三商壽", hold) + ROW.format("6666", " a&lt;b", "") + ROW.format("9999", "", "")
    return (rows in o["a"] and "沒有這 3 個代號" in o["a"] and ROW.format("2867", "", hold) in o["b"]
            and o["u"] == "台積電、三商壽、9999" and o["v"] == "台積電、2867、9999")


def test_watch():
    assert check_watch()


# ─── 個股頁自選按鈕（A5～A7）──────────────────────────────────────
def check_star(stk=STK):
    m = re.search(r"^        (\$\{gone && !watching \? '' : `<button class=\"star .*)$", stk, re.M)
    if not m or "$('#starBtn')?.addEventListener('click'" not in stk:
        return False
    o = _node("const f = (gone, watching) => `%s`;\nconsole.log(JSON.stringify([f(1, 0), f(1, 1), f(0, 0), f(0, 1)]));" % m.group(1))
    if o is None:
        return True
    on, off = '<button class="star on" id="starBtn">★ 已加入自選</button>', '<button class="star " id="starBtn">☆ 加入自選</button>'
    return o == ["", on, off, on]


def test_star():
    assert check_star()


# ─── 實際資料（只讀 site/data；A16）────────────────────────────────────
def check_data(S=ROOT / "site" / "data", exp=ROOT / "twstock" / "export.py"):
    p = S / "latest.json"
    if not p.exists() or not (S / "etfp").exists():
        return True
    L = json.loads(p.read_text(encoding="utf-8"))
    rows = set(L["etfs"]["rows"]) | {c for c, g in L.get("gone", {}).items() if "e" in g}   # 第 155 輪：沒有最新行情的 ETF 也有檔
    files = {f.stem for f in (S / "etfp").glob("*.json")}
    if not rows <= files:
        return False
    return p.stat().st_mtime < exp.stat().st_mtime or files == rows         # 用新版匯出之後：etfp/ 只剩 etfs.rows 的 ETF


def test_data():
    assert check_data()


# ─── 版號、README、用詞（A8、A17～A19）──────────────────────────────
def check_files(html=HTML, readme=README):
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter99.py ")]
    r = [k for k, ln in enumerate(rl) if ln.startswith(HEAD)]
    return (v.get("app.js") == SHA(APP) != OLD["app.js"] and v.get("stock.js") == SHA(STK) != OLD["stock.js"] and all(v.get(n) == h for n, h in KEEP.items())
            and html.count("?v=") == 6 and len(t) == 1 and rl[t[0] + 1] == README_T and len(r) == 1 and rl[r[0] - 1].startswith("- 第 99 輪搜尋與月營收：")
            and all(s in rl[r[0]] for s in ("gone", "加入自選", "etfp/", "20 檔", "⚠️")))


def check_words(txt=None):
    new = [SRC("tests/test_iter101.py")] + [ln for ln in README.splitlines() if "第 101 輪" in ln] + [ln for ln in EXP.splitlines() if "第 101 輪" in ln or "etfp_msg = " in ln]
    ds = [ROOT / "docs" / "iterations" / "101" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


# ─── 反證（A20）────────────────────────────────────────────────────
def test_contrast():
    rows = [
        ("檔名不限 ETF 代號", check_export, EXP, r're.fullmatch(r"\d{4,6}[A-Z]?", p.stem)', "True"), ("檔名規則放寬到小寫", check_export, EXP, r'r"\d{4,6}[A-Z]?"', r'r"\d{4,6}[A-Za-z]?"'),
        ("連子資料夾一起找", check_export, EXP, '(SITE_DATA_DIR / "etfp").glob("*.json")', '(SITE_DATA_DIR / "etfp").rglob("*.json")'),
        ("刪到這次寫的檔", check_export, EXP, "if p.stem not in edv and ", "if "), ("一檔都沒寫也刪", check_export, EXP, "if etfp_old and n_etf and len(", "if etfp_old and len("),
        ("沒有上限", check_export, EXP, "and len(etfp_old) <= ETFP_OLD_MAX:\n", ":\n"), ("上限改大", check_export, EXP, "ETFP_OLD_MAX = 20 ", "ETFP_OLD_MAX = 200 "),
        ("訊息沒印", check_export, EXP, "原始價）{etfp_msg}", "原始價）"),
        ("卡片沒有名稱", check_watch, APP, "${G[c] ? ` ${esc(G[c].n)}` : ''}", ""), ("名稱不跳脫", check_watch, APP, "${esc(G[c].n)}", "${G[c].n}"),
        ("沒有 gone 會出錯", check_watch, APP, "G = App.latest.gone || {};", "G = App.latest.gone;"),
        ("移除提示沒有名稱", check_watch, APP, " || App.latest.gone?.[c])?.n || c)", ")?.n || c)"),
        ("沒有行情也給加入", check_star, STK, "${gone && !watching ? '' : `", "${0 ? '' : `"),
        ("自選中也隱藏", check_star, STK, "${gone && !watching ? '' : `", "${gone ? '' : `"),
        ("app.js 版號沒更新", check_files, HTML, SHA(APP), OLD["app.js"]), ("stock.js 版號沒更新", check_files, HTML, SHA(STK), OLD["stock.js"]),
        ("README 少測試行", check_files, README, README_T, ""), ("README 少一段", check_files, README, HEAD, "- 第 101 輪："),
    ]
    if _node("console.log(1)") is None:
        rows = [r for r in rows if r[1] not in (check_watch, check_star)]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (IndexError, KeyError, TypeError, ValueError, AttributeError, OSError):
            bad = True
        if not bad:
            miss.append(name)
    with tempfile.TemporaryDirectory() as t:                                   # 實際資料的反證：新版匯出之後還留舊檔
        T = Path(t)
        (T / "etfp").mkdir()
        for c in ("0050", "00986B"):
            (T / "etfp" / f"{c}.json").write_text("{}")
        (T / "x.py").write_text("")
        (T / "latest.json").write_text(json.dumps({"etfs": {"rows": {"0050": {}}}}))
        if check_data(T, T / "x.py"):
            miss.append("匯出後還留舊檔")
        (T / "etfp" / "0050.json").unlink()
        if check_data(T, T / "x.py"):
            miss.append("少了名單內的檔")
    assert not miss, miss
    assert all(check_words(w) for w in WORDS)
    print(f"  反證 {len(rows) + 2} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
