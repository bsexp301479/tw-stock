"""第 90 輪（不連網、不連資料庫）：歷年股利 dvy（F87-8）、ETF 配息只列日線起點之後（D632）。
匯出函式用合成資料執行，畫面取出 app.js、stock.js 的函式在 node 執行；檢查函式都接受原始碼字串，
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。實際資料只讀 site/data（D646），還沒有 dvy 時略過那部分。

  python3 tests/test_iter90.py
"""
import hashlib
import json
import re
import sys
import textwrap
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, STK, APP, HTML, README, ITER, MAIN = (SRC(p) for p in ("twstock/export.py", "site/stock.js", "site/app.js", "site/index.html", "README.md",
                                                             "docs/iterations/README.md", "twstock/__main__.py"))
_grab, _node, _mut, _grab_py, _fn = T56._grab, T56._node, T52._mut, T52._grab_py, T52._fn
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_STK = "46f99baf"                                   # 改前 stock.js
D = date.fromisoformat
README_T = "python3 tests/test_iter90.py                     # 第 90 輪測試（歷年股利、歷年配息、ETF 配息只列日線起點之後）"


def E(d, t, src, k=None, a=(None, None, None)):
    return {"d": D(d), "t": t, "src": src, "k": k, "a": a}


# ─── div_years（驗收 7～10）──────────────────────────────────────────────
TW, OTC = "TWT49U", "TPEX_EX"
CASES = [
    ([E("2025-07-01", "權息", OTC, "s", (2.0, 2.0, None)), E("2026-01-15", "息", TW, a=(1.0, 1.0, None))], [[2025, 2.0, 0, 1], [2026, 1.0, 0, 1]]),   # 第 295 輪：上櫃轉上市，上櫃那筆沒有配股數時不當成上市的「有」
    ([E("2026-01-15", "息", TW, a=(1.00004, 1.00004, None))] * 4 + [E("2025-07-01", "息", TW, a=(5.0, 5.0, None)), E("2025-08-01", "息", TW, a=(0.0, 0.0, None))],
     [[2025, 5.0, 0, 2], [2026, 4.0, 0, 4]]),                                                       # 每筆先取 4 位再加；現金 0 也算 1 次
    ([E("2026-07-01", "權息", TW, "sc", (1.503161, None, None))], [[2026, None, None, 1, 1.503161]]),       # 上市權息
    ([E("2026-03-01", "息", TW, a=(2.0, 2.0, None)), E("2026-07-01", "權息", TW, "s", (1.5, None, None))], [[2026, None, None, 2, 1.5]]),   # 同年另有息：整年 null
    ([E("2026-07-01", "權息", OTC, "sc", (None, 1.0, 40.0))], [[2026, 1.0, 40.0, 1]]),                     # 上櫃權息
    ([E("2026-07-01", "權", OTC, "c", (None, None, 0.0)), E("2025-07-01", "權", OTC, "s", (None, None, 50.0))], [[2025, 0, 50.0, 0]]),   # 上櫃現增不列、純配股不算次數
    ([E("2024-07-01", "權", TW, "c"), E("2025-07-01", "權", TW), E("2026-07-01", "權", TW, "s")], [[2026, 0, None, 0]]),        # 上市 c、分類不明不列
    ([E("2026-07-01", "減", TW, a=(None, None, None)), E("2026-08-01", "面", TW)], []),
    ([E("2025-12-15", "息", OTC, a=(None, 1.0, 0.0)), E("2026-01-10", "息", OTC, a=(None, 2.0, 0.0))], [[2025, 1.0, 0, 1], [2026, 2.0, 0, 1]]),   # 跨年
    ([], []),
    ([E("2024-07-01", "權", OTC, "s", (None, None, 50.0)), E("2026-07-01", "權", TW, "s")], [[2024, 0, 50.0, 0], [2026, 0, None, 0]]),   # 轉上市：依每筆來源
    ([E("2026-01-20", "息", "etf", a=(None, 0.5, None)), E("2026-04-20", "息", "etf", a=(None, 0.43, None))], [[2026, 0.93, 0, 2]]),
    ([E("2026-03-01", "權息", TW, "sc", (1.0, None, None)), E("2026-07-01", "權息", TW, "sc", (2.5, None, None))], [[2026, None, None, 2, 3.5]]),   # Q90-16：同年兩筆上市權息累加
    ([E("2026-03-01", "權", TW, "s"), E("2026-07-01", "息", TW, a=(2.0, 2.0, None))], [[2026, 2.0, None, 1]]),   # Q90-16：上市權在息之前
    ([E("2025-07-01", "權", OTC, "s", (None, None, 50.12345678))], [[2025, 0, 50.12, 0]]),   # Q90-16：配股取 2 位
]


def check_years(src=EXP):
    f = _fn(export, src, "div_years")
    return all(f(ev) == want for ev, want in CASES)


# ─── etf_dividends（驗收 6）：起點之前不列、起點當天照算、日線範圍內停牌只列不算 ─────────
def check_etf(src=EXP):
    f = _fn(export, src, "etf_dividends")
    days, c = [D("2026-06-01"), D("2026-06-02"), D("2026-06-04"), D("2026-06-05")], [10.0, 9.5, 9.8, 10.2]
    ev = [(D("2026-05-20"), 10.0, 9.0, 1.0), (D("2026-06-01"), 9.9, 9.4, 0.5), (D("2026-06-03"), 9.6, 9.1, 0.5)]
    return f(days, c, ev) == [{"d": "2026-06-01", "t": "息", "c": 0.5, "p": 9.9, "r": 9.4, "f": "2026-06-01", "n": 1},
                              {"d": "2026-06-03", "t": "息", "c": 0.5, "p": 9.6, "r": 9.1}]


# ─── 匯出接線（驗收 11～13）：從原始碼取出那幾行實際執行 ─────────────────────────
def _line(src, key):
    ls = src.splitlines(keepends=True)
    return next(i for i, ln in enumerate(ls) if key in ln), ls


def check_wire(src=EXP):
    f = _fn(export, src, "div_years")
    i, ls = _line(src, '**({"dvy": {"f": str(ev_from)')
    ok = "\"dv\": dividends(d_, c, ev, events.get(code, []))" in ls[i - 1]
    ev = {"A": [E("2025-07-01", "息", TW, a=(5.0, 5.0, None))], "B": []}
    for code, want in (("A", {"dvy": {"f": "2021-01-04", "y": [[2025, 5.0, 0, 1]]}}), ("B", {})):
        ns = {"div_years": f, "events": ev, "code": code, "ev_from": D("2021-01-04"), "ev": [], "d_": [], "STOCK_SPLITS": {}, "stock_splits": lambda *a: [], "div_unit": lambda *a: {}}
        exec("X = {\n" + ls[i] + "}", ns)
        ok = ok and ns["X"] == want
    j, _ = _line(src, "if dvy := div_years(oe := [")
    ok = ok and _line(src, 'E["dt"] = edt')[0] < j and ls[j + 2] == "            _write(p, E)\n"
    eev = {"0056": [(D("2025-12-15"), 30.0, 29.0, 1.0), (D("2026-01-20"), 31.0, 30.2, 0.8)]}
    for code, want in (("0056", {"dvy": {"f": "2021-01-04", "y": [[2025, 1.0, 0, 1], [2026, 0.8, 0, 1]]}}), ("00940", {})):
        ns = {"div_years": f, "eev": eev, "code": code, "E": {}, "ev_from": D("2021-01-04"), "sp": [], "div_unit": lambda *a: {}}
        exec(textwrap.dedent("".join(ls[j:j + 2])), ns)
        ok = ok and ns["E"] == want
    k, _ = _line(src, "ev_from = min(")
    ok = ok and _line(src, '"a": tuple(None if x is None')[0] + 4 == k and ls[k - 3].startswith("    notice_fill(events, ") and ls[k + 1].startswith("    mdates, mofficial")
    for evs, want in (({"A": [{"d": D("2021-01-04")}], "B": [{"d": D("2021-01-05")}, {"d": D("2020-12-31")}]}, D("2020-12-31")), ({}, D("2026-12-17"))):
        ns = {"events": evs, "latest_date": D("2026-12-17")}
        exec(ls[k].strip(), ns)
        ok = ok and ns["ev_from"] == want
    return ok and src.count('"dvy"') == 3                                    # 股票、ETF 個檔兩處；第 140 輪 dv5 讀股票那一處


def test_export():
    assert check_years()
    assert check_etf()
    assert check_wire()


# ─── 畫面 dvyHTML（驗收 14～20）──────────────────────────────────────────
F = "2021-01-04"
SHORT = {False: "依除權息日歸年，同一年度的股利可能在不同年除權息；資料自 2021 年起", True: "依除息日歸年，同一年度的配息可能在不同年除息；資料自 2021 年起"}
FULL = {False: "年度依除權息日，不是股利所屬年度：例如去年 12 月和今年 1 月的兩次現金股利分別算在兩年。現金股利是當年每次金額合計；次數是除息與除權息的次數。"
               "配股是上櫃每千股無償配股的股數合計；上市的官方表沒有配股數，和除權息預告對得上的用預告的數字；其他的配股只寫「有」，除權息那一年的現金股利寫「--」（滑過可看權值＋息值合計）。只有現金增資的除權不列入。面額變更之前的金額換成目前的每股，並列出原金額。減資、配股不換算。"
               "現金股利照證交所、櫃買中心公告的每股金額，每次四捨五入到小數 4 位後相加；官方金額常有零頭（例如 6.000035 元），所以合計可能是 14.9993 這類數字。今年只算到資料日。本站除權息資料自 2021-01-04 起，已下市或改代號的不收錄。",
        True: "年度依除息日，不是股利所屬年度：例如去年 12 月和今年 1 月的兩次配息分別算在兩年。配息是當年每次金額合計；次數是除息的次數。"
              "配息來源可能含收益平準金、資本利得，不等於獲利。分割、合併之前的金額換成目前的單位，並列出原金額；上櫃 ETF 的分割沒有資料，無法換算。配息照證交所、櫃買中心公告的每單位金額，每次四捨五入到小數 4 位後相加；官方金額常有零頭（例如 6.000035 元），所以合計可能是 14.9993 這類數字。今年只算到資料日。本站除權息資料自 2021-01-04 起，已下市或改代號的不收錄。"}
T_CASH = '<span title="上市除權息的官方表只有權值＋息值合計 1.503161 元，無法拆分現金與配股">--</span>'
T_STK = '<span title="上市的官方表沒有配股數">有</span>'
yrs = lambda ys, c=1: [[y, 3, 0, c] for y in ys]
CARDS = [   # (y, etf, 連續年數那一行, [(年, 隱藏, 今年標記, 欄…)], 按鈕)
    (yrs(range(2021, 2027)), False, "2021 起每年都有現金股利（6 年）", [(y, y == 2021, y == 2026, "3", "--", "1") for y in range(2026, 2020, -1)], "顯示全部 6 年"),
    (yrs((2021, 2022, 2024, 2025, 2026)), False, "連續 3 年有現金股利（2024 起）",
     [(y, y == 2021, y == 2026, *(("0", "--", "0") if y == 2023 else ("3", "--", "1"))) for y in range(2026, 2020, -1)], "顯示全部 6 年"),
    (yrs(range(2022, 2026)), False, "連續 4 年有現金股利（2022 起），2026 年到 12/17 還沒有", [(2026, False, True, "0", "--", "0")] + [(y, False, False, "3", "--", "1") for y in range(2025, 2021, -1)], None),
    (yrs(range(2021, 2026)), False, "2021～2025 每年都有現金股利（5 年），2026 年到 12/17 還沒有", [(2026, False, True, "0", "--", "0")] + [(y, y == 2021, False, "3", "--", "1") for y in range(2025, 2020, -1)], "顯示全部 6 年"),   # 第 192 輪 A192-1
    ([[2026, 4.25, 0, 1]], False, None, [(2026, False, True, "4.25", "--", "1")], None),
    ([[2025, 1.2, 40, 1], [2026, None, None, 1, 1.503161]], False, "連續 2 年有現金股利（2025 起）", [(2026, False, True, T_CASH, T_STK, "1"), (2025, False, False, "1.2", "40.00", "1")], None),
    ([[2026, 0, 50, 0]], False, None, [(2026, False, True, "0", "50.00", "0")], None),
    (yrs(range(2021, 2026), 4) + [[2026, 0.605, 0, 12]], True, "2021 起每年都有配息（6 年）",
     [(2026, False, True, "0.605", "12")] + [(y, y == 2021, False, "3", "4") for y in range(2025, 2020, -1)], "顯示全部 6 年"),
    ([[2026, 1, 0, 1], [2027, 1, 0, 1]], False, "連續 2 年有現金股利（2026 起）", [(2027, False, False, "1", "--", "1"), (2026, False, True, "1", "--", "1")], None),   # D648
]
JS_FN = lambda stk: T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "md", "noteHTML")) + "\n" + "\n".join(_grab(stk, n) for n in ("dfmt", "dvyHTML"))


def _card(h, etf):
    th = "<th>除息年度</th><th>配息<br>（元）</th>" if etf else "<th>除權息年度</th><th>現金股利<br>（元）</th><th>配股<br>每千股</th>"
    m = re.fullmatch(r'<section class="sec card"><div class="sec-h"><h2>(歷年股利|歷年配息)</h2></div>(?:<div class="small val-note">(.*?)</div>)?'
                     r'<div class="tbl-wrap"><table class="tbl dv-tbl"><thead><tr>' + th + r'<th>次數</th></tr></thead><tbody>(.*?)</tbody></table></div>'
                     r'(?:<button class="chip" id="dvyMore" style="margin-top:8px">(.*?)</button>)?<div class="muted small" style="margin-top:6px">'
                     r'<details class="note"><summary>(.*?)<i>說明</i></summary><div>(.*?)</div></details></div></section>', h)
    if not m or m[1] != ("歷年配息" if etf else "歷年股利"):
        return None
    rows = [(int(y), bool(hid), bool(mk), *re.findall(r'<td class="num">(.*?)</td>', cells))
            for hid, y, mk, cells in re.findall(r'<tr class="dvy-r"( style="display:none")?><td>(\d{4})(<span>至 12/17</span>)?</td>(.*?)</tr>', m[3])]
    return m[2], rows, m[4], m[5], m[6]


def check_card(stk=STK):
    o = _node(JS_FN(stk) + "\nconst App = { latest: { date: '2026-12-17' } };\nconsole.log(JSON.stringify([" +
              ", ".join(f"dvyHTML({json.dumps({'f': F, 'y': y})}, {json.dumps(etf)})" for y, etf, *_ in CARDS) + "]));")
    if o in (None, "ERR"):
        return o is None
    return (len(o) == len(CARDS) and all(_card(h, etf) == (run, rows, btn, SHORT[etf], FULL[etf]) for h, (_, etf, run, rows, btn) in zip(o, CARDS))
            and "n < 2" not in _grab(stk, "dvyHTML"))                       # R448：test_iter63 的反證改第一個「n < 2」


def check_insert(stk=STK):
    """卡片插在股利（配息）與填息卡那個 section 之後；按鈕展開全部列並移除自己；排在近一年合計之後、即將除權息之前。"""
    a = stk.index("  const dvh = ")
    lines = [ln for ln in stk[a:stk.index("  const pfh = ", a)].splitlines() if ln.startswith("  if (dvh")]
    k = [i for i, ln in enumerate(lines) if "data.dvy" in ln]
    if len(k) != 1 or not ("dvSumHTML(" in lines[k[0] - 1] and "data.nx" in lines[k[0] + 1]):
        return False
    o = _node(r"""
const run = (E, data, btn) => { const sec = [], head = [], rows = [{ style: { display: 'none' } }, { style: { display: 'none' } }]; let L = null, gone = false;
  const dvh = { insertAdjacentHTML: () => {}, parentElement: { insertAdjacentHTML: (w, h) => head.push(h) }, closest: s => s === 'section' ? { insertAdjacentHTML: (w, h) => sec.push([w, h]) } : null };
  const $ = s => s === '#dvyMore' && btn ? { addEventListener: (t, f) => { L = [t, f]; } } : null;
  const document = { querySelectorAll: s => s === '#view .dvy-r' ? rows : [] }, dvyHTML = (Y, e) => `${Y}|${e}`;
  """ + lines[k[0]] + r"""
  if (L && L[0] === 'click') L[1]({ currentTarget: { remove: () => { gone = true; } } });
  return [sec, head, rows.map(r => r.style.display), gone, !!L]; };
console.log(JSON.stringify([run(false, { dvy: 'Y' }, true), run(true, { dvy: 'Y' }, false), run(false, {}, true)]));""")
    if o in (None, "ERR"):
        return o is None
    return o == [[[["afterend", "Y|false"]], [], ["", ""], True, True], [[["afterend", "Y|true"]], [], ["none", "none"], False, False], [[], [], ["none", "none"], False, False]]


def test_page():
    assert check_card()
    assert check_insert()


# ─── 版本、文件、用詞（驗收 3、22、33）──────────────────────────────────────
def check_files(html=HTML):
    return f"stock.js?v={SHA(STK)}" in html and html.count("?v=") == 6 and f"stock.js?v={OLD_STK}" not in html


def check_docs(readme=README, it=ITER, main=MAIN):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: [i for i, ln in enumerate(ls) if ln.startswith(p)]
    r, n, t = at(rl, "- 第 90 輪歷年股利："), at(il, "- 第 90 輪（"), at(rl, "python3 tests/test_iter88.py ")
    return (len(r) == len(n) == len(t) == 1 and r[0] == at(rl, "- 第 88 輪選股與頁頭小項：")[0] + 1 and n[0] > at(il, "- 第 89 輪（")[0] and rl[t[0] + 1] == README_T
            and all(s in rl[r[0]] for s in ("`dvy`", "「至 M/D」", "「顯示全部 N 年」", "不算殖利率", "只列日線起點之後", "2021-01 起回補"))
            and "第 90 輪起歷年股利也用舊年度" in readme and "第 90 輪起歷年股利也用舊年度" in main)


def check_words(txt=None):
    new = [_grab(STK, "dvyHTML"), _grab_py(EXP, "div_years"), SRC("tests/test_iter90.py")] + [ln for ln in README.splitlines() if "第 90 輪" in ln or ln == README_T]
    d = ROOT / "docs" / "iterations" / "90" / "03-design.md"
    s = txt or "\n".join(new + ([d.read_text(encoding="utf-8")] if d.exists() else []))
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == [], check_words()


# ─── 實際資料（D646）：只讀 site/data、只檢查規則；還沒有 dvy 時只核對 ETF dv 起點 ─────────
def test_data():
    S = ROOT / "site" / "data"
    if not (S / "latest.json").exists():
        print("  （沒有 site/data，略過實際資料）")
        return
    t0 = (S / "latest.json").stat().st_mtime - 3600                       # 不在這次匯出的舊檔略過
    for f in ("latest.json", "screen.json"):
        assert '"dvy"' not in (S / f).read_text(encoding="utf-8"), f        # R445
    files = [(sub == "etfp", p) for sub in ("stocks", "etfp") for p in sorted((S / sub).glob("*.json")) if p.stat().st_mtime >= t0]
    X = [(etf, p.stem, json.loads(p.read_text(encoding="utf-8"))) for etf, p in files]
    for etf, c, x in X:
        if etf:
            assert all(r["d"] >= x["prices"]["d"][0] for r in x.get("dv", [])), c           # R443：ETF dv 只有日線起點之後
    if not any("dvy" in x for *_, x in X):
        print("  （site/data 還沒有 dvy：改前的匯出或資料庫還沒恢復，只核對 ETF dv 起點）")
        return
    fs, n = set(), 0
    for etf, c, x in X:
        dv = [r for r in x.get("dv", []) if r["t"] in ("息", "權息")]
        if "dvy" not in x:
            assert not dv, c                                                 # 有除息就一定有歷年表
            continue
        Y, n = x["dvy"], n + 1
        ys = [r[0] for r in Y["y"]]
        fs.add(Y["f"])
        assert Y["y"] and ys == sorted(set(ys)) and ys[0] >= int(Y["f"][:4]), c
        for r in Y["y"]:
            assert len(r) == (5 if r[1] is None else 4) and isinstance(r[3], int) and r[3] >= 0 and (r[2] is None or r[2] >= 0), (c, r)
            assert not etf or (r[1] is not None and r[2] == 0), (c, r)
            assert r[3] >= sum(1 for v in dv if int(v["d"][:4]) == r[0]), (c, r)     # 歷年表的次數含日線起點之前，不會比 dv 少
        assert {int(v["d"][:4]) for v in dv} <= set(ys), c
    assert len(fs) == 1, fs                                                   # 股票、ETF 共用資料起日
    print(f"  核對 {n:,} 檔 dvy；資料起日 {fs.pop()}")


# ─── 反證（驗收 23）─────────────────────────────────────────────────────
def test_contrast():
    i, ls = _line(EXP, '**({"dvy": {"f": str(ev_from)')
    dv_line, dvy_line = ls[i - 1], ls[i]
    j, _ = _line(EXP, "if dvy := div_years(oe := [")
    etf2 = "".join(ls[j:j + 2])
    ins = next(ln for ln in STK.splitlines(keepends=True) if ln.startswith("  if (dvh && data.dvy)"))
    rows = [
        ("起點之前也列", check_etf, EXP, "if d < d_[0]:", "if False:"), ("起點當天不算", check_etf, EXP, "if d < d_[0]:", "if d <= d_[0]:"),
        ("停牌也算填息", check_etf, EXP, "if i == len(d_) or d_[i] != d:\n            continue\n        for j in range(i, len(d_)):\n            if j in stop:",
         "if i == len(d_):\n            continue\n        for j in range(i, len(d_)):\n            if j in stop:"),
        ("金額沒有取 4 位", check_years, EXP, "round(r[1] + round(cash + 1e-9, 4), 4)", "r[1] + cash"),
        ("看目前市場", check_years, EXP, 'e["src"] == "TWT49U" and', 'official[-1]["src"] == "TWT49U" and'),
        ("現增也列", check_years, EXP, "((stock or 0) > 0 or twse_s)", "True"), ("純配股算次數", check_years, EXP, 'if t != "權":', "if True:"),
        ("上市權息不寫 null", check_years, EXP, "(None, round(r[4] + (total or 0), 6)) if cash is None", "(r[1], r[4]) if cash is None"),
        ("第 5 欄一律輸出", check_years, EXP, "out[y] if out[y][1] is None else out[y][:4]", "out[y]"), ("新到舊", check_years, EXP, "for y in sorted(out)]", "for y in sorted(out, reverse=True)]"),
        ("第 5 欄不累加", check_years, EXP, "round(r[4] + (total or 0), 6)", "round(total or 0, 6)"), ("權之後被息覆寫", check_years, EXP, "None if twse_s or r[2] is None else", "None if twse_s else"),
        ("配股不取 2 位", check_years, EXP, "round(r[2] + (stock or 0), 2)", "r[2] + (stock or 0)"),
        ("減也列", check_years, EXP, 'if not (t in ("息", "權息") or', 'if not (t in ("息", "權息", "減") or'),
        ("dvy 在 dv 之前", check_wire, EXP, dv_line + dvy_line, dvy_line + dv_line), ("沒有資料也輸出鍵", check_wire, EXP, "if (dvy := div_years(events.get(code, []))) else {}", "if [dvy := div_years(events.get(code, []))] else {}"),
        ("ETF 在寫檔之後", check_wire, EXP, etf2 + "            _write(p, E)\n", "            _write(p, E)\n" + etf2), ("ETF 取錯欄", check_wire, EXP, "for d, _, _, x in eev.get(code", "for d, x, _, _ in eev.get(code"),
        ("起日用最大", check_wire, EXP, "ev_from = min(", "ev_from = max("), ("進 screen", check_wire, EXP, 'SCREEN_KEYS = ("a20",', 'SCREEN_KEYS = ("dvy", "a20",'),
        ("補年少一年", check_card, STK, "y <= Math.max(ly, Y.y.at(-1)[0])", "y < Math.max(ly, Y.y.at(-1)[0])"), ("只列到資料日年份", check_card, STK, "Math.max(ly, Y.y.at(-1)[0])", "ly"),
        ("今年 0 次不跳過", check_card, STK, "rows.length - (rows.at(-1)[3] ? 1 : 2)", "rows.length - 1"), ("1 年也寫連續", check_card, STK, "n <= 1 ? s", "n < 1 ? s"),
        ("起每年不看起日", check_card, STK, "rows[0][0] === fy", "true"), ("收合門檻 6", check_card, STK, "j >= 5 ?", "j >= 6 ?"), ("按鈕門檻 6", check_card, STK, "rows.length > 5 ?", "rows.length > 6 ?"),
        ("舊到新", check_card, STK, "rows.slice().reverse()", "rows.slice()"), ("現金 null 沒有說明", check_card, STK, "r[1] == null ? `<span", "false ? `<span"),
        ("配股 null 寫 --", check_card, STK, "r[2] == null ? '<span title=\"上市的官方表沒有配股數\">有</span>'", "r[2] == null ? '--'"), ("配股 0 寫數字", check_card, STK, "r[2] ? fmt(r[2], 2) : '--'", "fmt(r[2], 2)"),
        ("ETF 有配股欄", check_card, STK, "${etf ? '' : `<td class=\"num\">${stk(r)}</td>`}", "<td class=\"num\">${stk(r)}</td>"), ("今年不標", check_card, STK, "r[0] === ly ? `<span>", "false ? `<span>"),
        ("短句改字", check_card, STK, "；資料自 ${fy} 年起", ""), ("全文少一句", check_card, STK, "今年只算到資料日。", ""), ("用 n < 2", check_card, STK, "n <= 1 ? s", "n < 2 ? s"),
        ("放進卡片裡", check_insert, STK, "dvh.closest('section').insertAdjacentHTML('afterend', dvyHTML", "dvh.parentElement.insertAdjacentHTML('afterend', dvyHTML"),
        ("按下沒有展開", check_insert, STK, "r.style.display = ''; }); e.currentTarget", "r.style.display = 'none'; }); e.currentTarget"), ("按鈕不移除", check_insert, STK, " e.currentTarget.remove(); });", " });"),
        ("ETF 不顯示", check_insert, STK, "if (dvh && data.dvy)", "if (dvh && !E && data.dvy)"), ("排在即將除權息之後", check_insert, STK.replace(ins, ""), "  const pfh = ", ins + "  const pfh = "),
        ("stock.js 版本沒更新", check_files, HTML, SHA(STK), OLD_STK), ("README 少測試行", check_docs, README, README_T, ""), ("README 少一段", check_docs, README, "- 第 90 輪歷年股利：", "- 第 90 輪 "),
        ("__main__ 沒寫", lambda s: check_docs(README, ITER, s), MAIN, "第 90 輪起歷年股利也用舊年度", "第 90 輪"),
    ]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (ArithmeticError, AttributeError, IndexError, KeyError, NameError, SyntaxError, TypeError, UnboundLocalError, ValueError, StopIteration):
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
