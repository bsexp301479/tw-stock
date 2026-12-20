"""第 95 輪（不連網、不連資料庫）：F95-1 月營收「億」負數依絕對值決定小數位、0 寫「0」、0 < |值| < 500 千元寫「< 0.01」／「> -0.01」（R476、R477），
Q92-8 選股 SCR_HELP 加 dvs（R478）。amt 與「名詞說明：」列取原始碼在 node 執行；實際資料只讀 site/data；
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter95.py
"""
import glob
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter68 as T68  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_V = {"app.js": "e7e7159f", "stock.js": "cf845cdb"}
README_T = "python3 tests/test_iter95.py                     # 第 95 輪測試（月營收億的負數、0 與極小值，選股連續有現金股利名詞連結）"

# ─── 月營收億（R476、R477）──────────────────────────────────────────
AMT_IN = [0, -0.0, 1, 499, 500, 99499, 99500, 123456, 9994999, 9995000, 12345678,
          -1, -499, -500, -99499, -99500, -1328000, -9994999, -9995000, -12096000, None]
AMT_OUT = ["0", "0", "< 0.01", "< 0.01", "0.01", "0.99", "1.0", "1.2", "99.9", "100", "123",
           "> -0.01", "> -0.01", "-0.01", "-0.99", "-1.0", "-13.3", "-99.9", "-100", "-121", "--"]


def _amt(stk):
    fn = _grab(stk, "renderRevenue")
    m = re.search(r"\n(  const amt = v => .*?;)   // 千元 → 億", fn, re.S)
    return (m.group(1) if m and fn.count("const amt = v =>") == 1 and "return renderRevenueYoY(rows, amt, pc);" in fn else None)


def check_amt(stk=STK):
    a = _amt(stk)
    if a is None:
        return False
    o = _node(_grab(APP, "fmt") + "\n" + a + f"\nconsole.log(JSON.stringify({json.dumps(AMT_IN)}.map(amt)));")
    return o is None or o == AMT_OUT


def _rule(v, s):
    """實際資料逐格：0 →「0」；0 < |v| < 500 →「< 0.01」／「> -0.01」；其餘小數位依絕對值、正負號與數值相符。"""
    if v == 0:
        return s == "0"
    if abs(v) < 500:
        return s == ("< 0.01" if v > 0 else "> -0.01")
    d = 0 if abs(v) >= 9995000 else 1 if abs(v) >= 99500 else 2
    x = s.replace(",", "")
    dec = len(x.split(".")[1]) if "." in x else 0
    return x.startswith("-") == (v < 0) and dec == d and abs(float(x) - v / 1e5) <= 0.5 * 10 ** -d + 1e-9


def check_data(stk=STK):
    vals = sorted({r[2] for f in glob.glob(str(ROOT / "site/data/stocks/*.json")) for r in (json.loads(Path(f).read_text()).get("revenue") or [])})
    a = _amt(stk)
    if not vals or a is None:
        return vals == [] and a is not None
    o = _node(_grab(APP, "fmt") + "\n" + a + f"\nconsole.log(JSON.stringify({json.dumps(vals)}.map(amt)));")
    if o is None:
        return True
    neg, small = sum(v < 0 for v in vals), sum(0 < abs(v) < 500 for v in vals)
    print(f"  實際資料不同的營收值 {len(vals)} 個（負數 {neg}、0 < |值| < 500 千元 {small}、含 0：{0 in vals}）")
    return o != "ERR" and len(o) == len(vals) and all(_rule(v, s) for v, s in zip(vals, o))


def test_amt():
    assert check_amt()
    assert check_data()


# ─── 選股名詞連結（R478）──────────────────────────────────────────────
DVS = T68.BL("dvs", "除權息年度、連續有現金股利年數")
EXD = T68.BL("exd", "除權、除息、參考價")
SC_CASES = [["dvs"], ["dvk", "dvs"], ["dvs", "dvr"], ["mk", "dvs", "xn"], ["dvk"]]
SC_EXPECT = [T68.DIV(DVS), T68.DIV(EXD, DVS), T68.DIV(DVS, EXD), T68.DIV(DVS), T68.DIV(EXD)]


def check_scr(app=APP):
    sc = _grab(app, "SCR_HELP")
    l3 = [ln for ln in sc.splitlines() if "dvr: 'exd'," in ln]
    line = next((ln.strip() for ln in app.splitlines() if "名詞說明：${u.map" in ln), None)
    if len(l3) != 1 or not l3[0].endswith(" dvr: 'exd', dvs: 'dvs',") or sc.count("dvs") != 2 or not line:
        return False
    o = _node(sc + "\n" + _grab(SRC("site/help.js"), "HELP") + f"\nconsole.log(JSON.stringify({json.dumps(SC_CASES)}.map(ids => {{ const conds = ids.map(id => ({{ id }})); "
              f"try {{ return `{line}`; }} catch (e) {{ return 'ERR'; }} }})));")
    return o is None or o == SC_EXPECT


def test_scr():
    assert check_scr()


# ─── 檔案、文件、用詞 ───────────────────────────────────────────────
def check_files(html=HTML, readme=README):
    v = {n: re.search(rf'{re.escape(n)}\?v=(\w+)"', html).group(1) for n in OLD_V}
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter94.py ")]
    r = [ln for ln in rl if ln.startswith("- 第 95 輪網站小項：")]
    return (v["app.js"] == SHA(APP) != OLD_V["app.js"] and v["stock.js"] == SHA(STK) != OLD_V["stock.js"] and len(t) == 1 and rl[t[0] + 1] == README_T
            and len(r) == 1 and all(s in r[0] for s in ("「-13.3」", "「0」", "「< 0.01」", "「> -0.01」", "連續有現金股利", "不改匯出")))


def check_words(txt=None):
    new = [_amt(STK) or "", SRC("tests/test_iter95.py")] + [ln for ln in README.splitlines() if "第 95 輪" in ln]
    ds = [ROOT / "docs" / "iterations" / "95" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


def test_contrast():
    rows = [
        ("負數照原始值判斷", check_amt, STK, "v < 0 ? (v > -500 ? '> -0.01' : '-' + amt(-v)) : ", ""),
        ("負數極小值寫 -< 0.01", check_amt, STK, "(v > -500 ? '> -0.01' : '-' + amt(-v))", "'-' + amt(-v)"),
        ("負數門檻差 1", check_amt, STK, "v > -500 ?", "v > -501 ?"), ("極小值門檻差 1", check_amt, STK, "v < 500 ?", "v < 499 ?"),
        ("0 寫 0.00", check_amt, STK, "v === 0 ? '0' : ", ""), ("null 沒接住", check_amt, STK, "amt = v => v == null ? '--' : ", "amt = v => "),
        ("極小值寫 0.01", check_amt, STK, ": v < 500 ? '< 0.01'", ": v < 500 ? '0.01'"), ("負數極小值寫 -0.01", check_amt, STK, "'> -0.01'", "'-0.01'"),
        ("正數門檻沒了", check_amt, STK, "v >= 99500 ? 1 : 2", "2"),
        ("實際資料：負數 2 位", check_data, STK, "'-' + amt(-v)", "fmt(v / 1e5, 2)"),
        ("SCR_HELP 沒有 dvs", check_scr, APP, " dvs: 'dvs',", ""), ("dvs 連到 exd", check_scr, APP, " dvs: 'dvs',", " dvs: 'exd',"),
        ("dvs 放到第 4 行", check_scr, APP.replace(" dvs: 'dvs',", "", 1), "xm: 'mstop' };", "xm: 'mstop', dvs: 'dvs' };"),
        ("app.js 版本沒更新", check_files, HTML, SHA(APP), OLD_V["app.js"]), ("stock.js 版本沒更新", check_files, HTML, SHA(STK), OLD_V["stock.js"]),
        ("README 少測試行", check_files, README, README_T, ""), ("README 少 0", check_files, README, "營收 0 寫「0」", "營收 0 寫「0.00」"),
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
