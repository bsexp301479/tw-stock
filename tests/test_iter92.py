"""第 92 輪（不連網、不連資料庫）：F92-1 選股「連續有現金股利 ≥ N 年」（screen.json 的 dvs）、F92-2 上櫃首日參考價遇休市也輸出。
匯出函式用合成資料執行；年數另外用 stock.js dvyHTML 的同一段程式在 node 算，兩邊比對（R465）；選股條件在 node 執行；
實際資料只讀 site/data（還沒有 dvs 時略過）；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter92.py
"""
import hashlib
import json
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export, tradingcal  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter60 as T60  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node, _mut, _grab_py, _fn = T56._grab, T56._node, T52._mut, T52._grab_py, T52._fn
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
D = date.fromisoformat
OLD_APP = "30599ac1"
README_T = "python3 tests/test_iter92.py                     # 第 92 輪測試（選股連續有現金股利、上櫃首日參考價遇休市）"
TITLE = ("依除權息日歸年，從今年往前數每年都有除息或除權息的年數，今年還沒有就從去年數起；上市除權息那一年（官方表現金和配股拆不開）也算，純配股不算；"
         "本站除權息資料自 2021 年起，年數最多數到 2021 年；和個股頁「歷年股利」卡同一算法")
COND = ("  { id: 'dvs', g: '基本面', label: '連續有現金股利 ≥ {v} 年', opts: [3, 5], def: 3, f: scrGe('dvs'), cols: ['dvs', 'dv'], title: DVS_TITLE },"
        "   // 第 92 輪 F92-1（R465～R467）\n")
COL = "  dvs: ['連續現金股利', x => x.dvs, v => v + ' 年'],   // 第 92 輪 F92-1\n"
ROW = '                        "dvs": div_run(dvy, latest_date.year),                              # 第 92 輪 F92-1（R465）：dvy = 上面個股 JSON 的 div_years 結果\n'

# ─── 連續年數 div_run（R465、D691、D693）──────────────────────────────────
Y = lambda *ys: [[y, 3, 0, 1] for y in ys]
RUN = [   # (dvy, 資料日年份, 年數)
    (None, 2026, None), ([], 2026, None),
    (Y(*range(2021, 2027)), 2026, 6),
    (Y(*range(2021, 2026)), 2026, 5),                                  # 今年還沒除息：從去年數
    (Y(2021, 2022, 2024, 2025, 2026), 2026, 3),                        # 中間斷一年
    (Y(2021, 2022, 2023), 2026, 0),                                    # 去年、今年都沒有
    (Y(2026), 2026, 1), (Y(2025), 2026, 1),
    ([[2025, 1.2, 40, 1], [2026, None, None, 1, 1.503161]], 2026, 2),  # 上市權息年（現金 null）算有（D693）
    (Y(2024, 2025) + [[2026, 0, 50, 0]], 2026, 2),                     # 今年只有純配股：從去年數
    ([[2024, 0, 50, 0]] + Y(2025, 2026), 2026, 2),                     # 純配股年不算
    ([[2026, 0, 50, 0]], 2026, 0),
    (Y(2026, 2027), 2026, 2),                                          # 事件日晚於資料日的年份（同第 90 輪 D648）
    (Y(2025, 2026), 2027, 2),                                          # 資料日進入新年度、今年（2027）還沒有 → 從 2026 數
    (Y(2024, 2025), 2027, 0),
]


def check_run(src=EXP):
    f = _fn(export, src, "div_run")
    return all(f(y, ly) == n for y, ly, n in RUN)


def js_run(cases, stk=STK):
    """stock.js dvyHTML 算出 n 之後直接回傳（同一段程式）；cases = [(dvy 的 y, 資料日)]。沒有 node → None。"""
    js = _grab(stk, "dvyHTML").replace("function dvyHTML(", "function dvyN(").replace("  const run = ", "  return n;\n  const run = ", 1)
    return _node(T52.AT + js + "\nconst App = { latest: {} };\nconsole.log(JSON.stringify(" + json.dumps(cases) +
                 ".map(([y, d]) => { App.latest.date = d; return dvyN({ f: '2021-01-04', y }, false); })));")


def check_same(src=EXP, stk=STK):
    f = _fn(export, src, "div_run")
    cs = [(y, ly) for y, ly, _ in RUN if y]
    o = js_run([(y, f"{ly}-12-17") for y, ly in cs], stk)
    return o is None or (o != "ERR" and o == [f(y, ly) for y, ly in cs])


def check_wire(src=EXP):
    ls = src.splitlines(keepends=True)
    i = next(k for k, l in enumerate(ls) if l.startswith('                        "dtr": (dts or {}).get("r")'))
    k = T60._keys(src)
    return (k.count("dvs") == 1 and ls[i + 1] == ROW and src.count("div_run(") == 2 and src.count('"dvy"') == 2
            and src.index('if (dvy := div_years(events.get(code, []))) else {})') < src.index(ROW))


def test_export():
    assert check_run()
    assert check_same()
    assert check_wire() and export.SCREEN_KEYS.count("dvs") == 1


# ─── 上櫃首日參考價 ipo_export（R466、D694）─────────────────────────────
def check_ipo(src=EXP):
    f, T = _fn(export, src, "ipo_export"), D("2026-12-17")
    p = lambda l, d0, closed, m="TPEx", nl={}: f(m, D(l), [D(d0), T], [Decimal("67.20"), Decimal("65.9")], [Decimal("7.20"), Decimal("0")], nl, [], T, closed)
    real = tradingcal.closed_from_rows([])                         # 手寫表＋臨時休市：10/23 颱風（AD_HOC）、10/26 補假
    nl = {D("2026-10-23"): (Decimal("50"), None)}
    return (p("2026-10-23", "2026-10-27", real) == {"p": 60.0, "d": "2026-12-17", "c": 65.9}      # 6898：上櫃日臨時休市、隔週一補假
            and p("2026-10-23", "2026-10-27", {D("2026-10-23")}) is None                        # 10/26 是交易日卻沒有日線 → 不輸出
            and p("2026-10-23", "2026-10-27", {D("2026-10-26")}) is None                        # 上櫃日本身是交易日
            and p("2026-10-24", "2026-10-26", set())["p"] == 60.0                               # 上櫃日是週六
            and p("2026-10-22", "2026-10-22", set())["p"] == 60.0                               # 同一天（D683 原本的情況）
            and p("2026-10-22", "2026-10-21", set()) is None                                    # 第一筆日線早於上櫃日（市轉櫃）
            and p("2026-10-22", "2026-10-23", set()) is None                                    # 中間隔一個交易日
            and p("2026-10-23", "2026-10-27", set(), "TWSE", nl)["p"] == 50.0                  # 上市不看休市日
            and p("2026-10-23", "2026-10-23", real, "TWSE", nl)["p"] == 50.0)


def check_ipo_wire(src=EXP):
    line = next(l for l in src.splitlines() if l.startswith("        ip = ipo_export("))
    return line.endswith('[e["d"] for e in events.get(code, [])], latest_date, closed)') and src.index("    closed = load_closed(cur)") < src.index(line)


def test_ipo():
    assert check_ipo() and check_ipo_wire()


# ─── 選股條件（R465～R467、D692、D699）──────────────────────────────────
X = [{"dvs": 6}, {"dvs": 5}, {"dvs": 4}, {"dvs": 3}, {"dvs": 2}, {"dvs": 0}, {"dvs": None}, {}, {"dvs": "5"}]


def check_app(app=APP):
    conds = re.findall(r"\{ id: '(\w+)'", _grab(app, "SCREEN_CONDS"))
    ok = (COND in app and COL in app and f"const DVS_TITLE = '{TITLE}';\n" in app and conds.count("dvs") == 1 and conds[conds.index("dvk") + 1] == "dvs"
          and "'mc', 'to', 'dvs'].includes(k) || k === 'dv' ? '' : cls(v)" in app and "dvs" not in _grab(app, "SCR_HELP")
          and app.index("  dvg: ['距填息價'") < app.index(COL) < app.index("  nx: ['即將除息'"))
    if not ok:
        return False
    line = next(l for l in _grab(app, "SCREEN_CONDS").splitlines() if l.startswith("  { id: 'dvs'"))
    col = next(l for l in _grab(app, "SCR_COLS").splitlines() if l.startswith("  dvs: "))
    o = _node("\n".join(_grab(app, n) for n in ("isNum", "scrGe", "DVS_TITLE")) + f"\nconst SCR_COLS = {{\n{col}\n}};\nconst SCREEN_CONDS = [\n{line}\n];\nconst c = SCREEN_CONDS[0];\n" +
              f"const X = {json.dumps(X)};\nconsole.log(JSON.stringify([c.label, c.opts, c.def, c.cols, c.title, c.opts.map(v => X.map(x => c.f(x, v))), " +
              "SCR_COLS.dvs[0], [6, 0].map(v => SCR_COLS.dvs[2](v)), SCR_COLS.dvs[3] || null]));")
    if o is None:
        return True
    T, F = True, False
    return o != "ERR" and o == ["連續有現金股利 ≥ {v} 年", [3, 5], 3, ["dvs", "dv"], TITLE, [[T, T, T, T, F, F, F, F, F], [T, T, F, F, F, F, F, F, F]],
                                "連續現金股利", ["6 年", "0 年"], None]


def check_files(html=HTML, readme=README):
    v = re.search(r'app\.js\?v=(\w+)"', html).group(1)
    rl = readme.splitlines()
    t = [k for k, l in enumerate(rl) if l.startswith("python3 tests/test_iter91.py ")]
    r = [l for l in rl if l.startswith("- 第 92 輪選股「連續有現金股利 ≥ N 年」")]
    return (v == SHA(APP) != OLD_APP and len(t) == 1 and rl[t[0] + 1] == README_T and len(r) == 1
            and all(s in r[0] for s in ("`dvs`", "3／5 年", "純配股不算", "臨時休市", "6898、6938")))


def check_words(txt=None):
    new = [_grab_py(EXP, "div_run"), COND, COL, TITLE, SRC("tests/test_iter92.py")] + [ln for ln in README.splitlines() if "第 92 輪" in ln]
    ds = [ROOT / "docs" / "iterations" / "92" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [d.read_text(encoding="utf-8") for d in ds if d.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_app_files_words():
    assert check_app()
    assert check_files()
    assert check_words() == [], check_words()


# ─── 實際資料：只讀 site/data；還沒有 dvs（改前的匯出）時略過 ──────────────
def check_data(S=ROOT / "site" / "data"):
    """screen.json 的 dvs 和 stocks/{代號}.json 的 dvy 用 dvyHTML 算出的年數全量一致；回傳核對檔數，還沒有 dvs → None。"""
    p = S / "screen.json"
    if not p.exists() or '"dvs"' not in (t := p.read_text(encoding="utf-8")):
        return None
    X = json.loads(t)
    Y = {}
    for c in X["codes"]:
        f = S / "stocks" / f"{c}.json"
        Y[c] = json.loads(f.read_text(encoding="utf-8")).get("dvy") if f.exists() else None
    has = [c for c in X["codes"] if Y[c]]
    o = js_run([(Y[c]["y"], X["d"]) for c in has])
    want = dict(zip(has, o)) if o is not None else {c: _fn(export, EXP, "div_run")(Y[c]["y"], int(X["d"][:4])) for c in has}
    assert len(X["dvs"]) == len(X["codes"])
    assert all(v == want.get(c) and (v is None) == (c not in want) for c, v in zip(X["codes"], X["dvs"])), "dvs 和 dvy 不一致"
    if X["d"] < "2027-10-23":                                         # 上櫃未滿 1 年才有 ip
        for c, v in (("6898", 60.0), ("6938", 68.0)):
            f = S / "stocks" / f"{c}.json"
            assert not f.exists() or json.loads(f.read_text(encoding="utf-8"))["co"]["ip"]["p"] == v, c
    return len(has)


def test_data():
    n = check_data()
    print("  （site/data 還沒有 dvs：改前的匯出，略過）" if n is None else f"  核對 {n:,} 檔 dvs 和 dvy 一致")


# ─── 反證 ─────────────────────────────────────────────────────────────
def test_contrast():
    rows = [
        ("今年 0 次不跳過", check_run, EXP, "    if not k[-1]:\n        k.pop()\n", ""), ("不補到資料日年份", check_run, EXP, "max(ly, dvy[-1][0])", "dvy[-1][0]"),
        ("看現金不看次數", check_run, EXP, "m = {r[0]: r[3] for r in dvy}", "m = {r[0]: r[1] for r in dvy}"),
        ("中間斷年不停", check_run, EXP, "while n < len(k) and k[-1 - n]:", "while n < len(k):"), ("沒有 dvy 寫 0", check_run, EXP, "        return None\n    m = {", "        return 0\n    m = {"),
        ("JS 改算法（只算完整年度）", lambda s: check_same(stk=s), STK, "rows.length - (rows.at(-1)[3] ? 1 : 2)", "rows.length - 2"),
        ("不在 SCREEN_KEYS", check_wire, EXP, '               "dvs",', "              "), ("screen 沒有 dvs", check_wire, EXP, ROW, ""),
        ("用資料日之前的年份", check_wire, EXP, "div_run(dvy, latest_date.year)", "div_run(dvy, latest_date.year - 1)"),
        ("上櫃仍要同一天", check_ipo, EXP, "if d_[0] < listed or trading_days(listed, d_[0] - timedelta(days=1), closed)", "if d_[0] != listed"),
        ("不看休市日", check_ipo, EXP, "trading_days(listed, d_[0] - timedelta(days=1), closed)", "trading_days(listed, d_[0] - timedelta(days=1), set())"),
        ("含第一筆那天", check_ipo, EXP, "trading_days(listed, d_[0] - timedelta(days=1), closed)", "trading_days(listed, d_[0], closed)"),
        ("市轉櫃也輸出", check_ipo, EXP, "if d_[0] < listed or trading_days(", "if trading_days("),
        ("呼叫沒傳 closed", check_ipo_wire, EXP, "events.get(code, [])], latest_date, closed)", "events.get(code, [])], latest_date, set())"),
        ("選項 4 個", check_app, APP, "opts: [3, 5], def: 3, f: scrGe('dvs')", "opts: [3, 4, 5, 6], def: 3, f: scrGe('dvs')"),
        ("用大於", check_app, APP, "f: scrGe('dvs')", "f: (x, v) => x.dvs > v"), ("欄上漲跌色", check_app, APP, "'mc', 'to', 'dvs'].includes(k)", "'mc', 'to'].includes(k)"),
        ("不在近一年有現金配息之後", check_app, APP.replace(COND, ""), "  { id: 'dvr'", COND + "  { id: 'dvr'"),
        ("說明少一句", check_app, APP, "純配股不算；本站", "本站"), ("加名詞連結", check_app, APP, "dvk: 'exd', ", "dvk: 'exd', dvs: 'exd', "),
        ("app.js 版本沒更新", check_files, HTML, SHA(APP), OLD_APP), ("README 少測試行", check_files, README, README_T, ""),
        ("README 少休市", check_files, README, "颱風臨時休市的 6898、6938", "6898"),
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
