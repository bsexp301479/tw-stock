"""第 98 輪（不連網、不連資料庫）：Q97-8 股利卡括號與名詞「殖利率」改寫官方殖利率的股利口徑（R485）、
Q97-1＋Q97-9 名詞「營收年增、毛利率、淨利率」補負數分母與重編兩句（R486）、Q96-7 test_iter96 補一個櫃買多表 case。
dvSumHTML 沿用 test_iter97 在 node 執行；名詞以 node 取出 help.js 的 HELP 並畫出 #/help/dy、#/help/rev；實際資料只讀 site/data；
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter98.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter45 as T45  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402
import test_iter96 as T96  # noqa: E402
import test_iter97 as T97  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, HTML, README, T96SRC = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md", "tests/test_iter96.py"))
_mut = T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_V = {"stock.js": "a055c8bf", "help.js": "7a385fa2"}
OLD = "用去年的股利"
YR = "用最近一個股利所屬年度的股利"
PAREN = "（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，" + YR + "，可能還沒除息）"
DY = ("股利 ÷ 股價，本站用證交所、櫃買中心公布的值（" + YR + "，配股用面額折算一起計入；股利公布後到除息前，可能已換成還沒除息的那一次）。"
      "個股頁「股利與填息」卡的「以收盤計算」是近 365 天的現金股利 ÷ 最新收盤（今年除息比去年早時，可能不含去年那次），算法不同，數字可能不一樣。")
REV = ("營收年增 = 今年該月 ÷ 去年同月 − 1；去年同月是負數時，官方以去年的絕對值當分母；"
       "公司重編去年營收時，官方年增用重編後的數字，和表上去年營收算出來的可能不同。選股的「營收創新高」是和本站收錄的月份比，不是歷史新高；收錄不到 25 個月的不計算。毛利率 =（營收 − 營業成本）÷ 營收；稅後淨利率 = 淨利 ÷ 營收。毛利率、稅後淨利率是單季數字；金融業沒有毛利率。")
CASE = '        ([{"fields": EXQ["fields"], "data": []}, other], "", ([], [])),\n'
README_T = "python3 tests/test_iter98.py                     # 第 98 輪測試（殖利率與營收年增的名詞說明、股利卡官方殖利率口徑）"


# ─── Q97-8 股利卡括號（R485）：test_iter97 的 7 組情境照舊，括號換成新字、舊字 0 次 ─────────
def check_sum(stk=STK):
    return T97.PAREN == PAREN and T97.check_sum(stk) and stk.count(YR) == 1 and OLD not in stk


def test_sum():
    assert check_sum()


# ─── 名詞 dy、rev（R485、R486）：HELP 逐字、和股利卡同一句、畫面上看得到 ───────────────
def check_help(hlp=HLP, stk=STK, app=APP):
    H = T45._data(hlp)
    if H is None:
        return OLD not in hlp
    X = {x[0]: x for g in H for x in g[2]}
    if X.get("dy") != ["dy", "殖利率", DY, "看殖利率排行", "#/rank/dy"] or X.get("rev") != ["rev", "營收年增、毛利率、淨利率", REV, "看營收年增排行", "#/rank/ry"]:
        return False
    o = T45._page("const out = []; for (const k of ['dy', 'rev']) { window.renderHelp(k); out.push(view.innerHTML); } console.log(JSON.stringify(out));", hlp)
    sec = lambda k, n, d: f'<div class="help-t on" id="help-{k}"><b>{n}</b><div>{d}'
    return (o is not None and sec("dy", "殖利率", DY) in o[0] and sec("rev", "營收年增、毛利率、淨利率", REV) in o[1]
            and OLD not in hlp and hlp.count(YR) == 1 and YR in stk and "股利與填息" in app and "月營收: 'rev'" in app and T45.check_data(hlp) == [])


def test_help():
    assert check_help()


# ─── Q96-7：test_iter96 多一個 case（含代號的表空、另一張表有資料：不印、回空），QA 反證 M8 因此擋得下 ─────
M8 = ("if not data and any(", 'if not data.get("data") and any(')


def check_case(t96=T96SRC):
    return t96.count(CASE) == 1 and t96.index('"data": []}], "", ([], [])),\n') < t96.index(CASE) < t96.index("    for tables, want, ret in cases:")


def test_case():
    assert check_case() and T96.check_fetch()
    assert not T96.check_fetch(_mut(T96.EV, *M8))


# ─── 檔案、文件、用詞 ───────────────────────────────────────────────
def check_files(html=HTML, readme=README):
    v = {n: re.search(rf'{re.escape(n)}\?v=(\w+)"', html).group(1) for n in OLD_V}
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter97.py ")]
    r = [k for k, ln in enumerate(rl) if ln.startswith("- 第 98 輪名詞說明文字：")]
    return (v["stock.js"] == SHA(STK) != OLD_V["stock.js"] and v["help.js"] == SHA(HLP) != OLD_V["help.js"] and html.count("?v=") == 6
            and len(t) == 1 and rl[t[0] + 1] == README_T and len(r) == 1 and rl[r[0] - 1].startswith("- 第 97 輪網站說明文字：")
            and all(s in rl[r[0]] for s in (YR, "近 365 天", "絕對值", "重編", "不改匯出")))


def check_words(txt=None):
    new = [PAREN, DY, REV, SRC("tests/test_iter98.py")] + [ln for ln in README.splitlines() if "第 98 輪" in ln]
    ds = [ROOT / "docs" / "iterations" / "98" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


# ─── 實際資料：2330 官方殖利率有值、歷年股利有 2026 年（只讀 site/data）──────────
def check_data(S=ROOT / "site" / "data"):
    p = S / "stocks" / "2330.json"
    if not p.exists():
        return True
    d = json.loads(p.read_text(encoding="utf-8"))
    return isinstance((d.get("fund") or {}).get("dy"), (int, float)) and 2026 in [r[0] for r in (d.get("dvy") or {}).get("y", [])]


def test_data():
    assert check_data()


def test_contrast():
    rows = [
        ("股利卡括號改回舊字", check_sum, STK, YR + "，可能還沒除息）`", OLD + "）`"), ("股利卡括號拿掉", check_sum, STK, T97.PSRC, ""),
        ("dy 括號改回舊字", check_help, HLP, "（" + YR + "，配股", "（" + OLD + "，配股"),
        ("dy 少指向股利卡的一句", check_help, HLP, "。個股頁「股利與填息」卡的「以收盤計算」是近 365 天的現金股利 ÷ 最新收盤（今年除息比去年早時，可能不含去年那次），算法不同，數字可能不一樣。'", "。'"),
        ("rev 少負數分母", check_help, HLP, "；去年同月是負數時，官方以去年的絕對值當分母", ""),
        ("rev 少重編", check_help, HLP, "；公司重編去年營收時，官方年增用重編後的數字，和表上去年營收算出來的可能不同", ""),
        ("rev 改回舊版", check_help, HLP, REV, "營收年增 = 今年該月 ÷ 去年同月 − 1。毛利率、稅後淨利率是單季數字；金融業沒有毛利率。"),
        ("rev 連結改掉", check_help, HLP, "'看營收年增排行', '#/rank/ry'", "'看營收年增排行', '#/rank/rev'"),
        ("test_iter96 少新 case", check_case, T96SRC, CASE, ""),
        ("stock.js 版本沒更新", check_files, HTML, SHA(STK), OLD_V["stock.js"]), ("help.js 版本沒更新", check_files, HTML, SHA(HLP), OLD_V["help.js"]),
        ("README 少測試行", check_files, README, README_T, ""), ("README 少一段", check_files, README, "- 第 98 輪名詞說明文字：", "- 第 98 輪 "),
        ("README 少不改匯出", check_files, README, "只改網站文字，不改匯出。\n- 第 99 輪", "只改網站文字。\n- 第 99 輪"),
    ]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (ArithmeticError, AttributeError, IndexError, KeyError, NameError, SyntaxError, TypeError, ValueError, StopIteration):
            bad = True
        if not bad:
            miss.append(name)
    assert not miss, miss
    assert all(check_words(w) for w in WORDS)
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
