"""第 88 輪（不連網、不連資料庫）：選股收盤區間（F87-5a）、外資持股比率與持股超過 1,000 張比率（F87-5b）、
個股頁頭下一交易日漲跌停價與新上市說明（F87-6、F87-7）、河流圖句子與停止買賣小卡（F87-9）。規則 R433～R440。
Python 片段在假資料上執行；app.js、stock.js 片段取出在 node 執行。不寫死隨資料日變的數字；site/data 尚未重新匯出時只檢查規則。
test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter88.py
"""
import ast
import hashlib
import json
import re
import sys
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter37 as T37  # noqa: E402
import test_iter43 as T43  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402
from twstock import export, tradingcal  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, TOOLS, HELP, HTML, README, ITER = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/tools.js", "site/help.js",
                                                                    "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _inner, _node, _fn, _mut = T37._grab, T43._inner, T56._node, T52._fn, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS                    # 含 RULES.md 禁用詞與 test_iter61 單字
NODE14 = (".at(", "replaceAll", "||=", "&&=", "??=")
TAGS = lambda s: re.sub(r"<[^>]+>", "", s)
LIM_TITLE = "漲跌停 = 參考價 ±10%，依升降單位取到可成交價"
README_T = "python3 tests/test_iter88.py                     # 第 88 輪測試（選股收盤區間、外資持股與千張比率、頁頭下一交易日漲跌停價、新上市說明、河流圖句子、停止買賣小卡）"


# ─── 匯出（R434～R436、nd）──────────────────────────────────────────────
def check_chip(exp=EXP):
    f = _fn(export, exp, "screen_chip")
    d0, d1, d2 = date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 17)
    fhr, sh = {d0: 30.0, d1: 35.21}, {"d": ["2026-12-04", "2026-12-11"], "k": [70.0, 79.38]}
    return (f(fhr, sh, d1, "2026-12-11") == {"fh": 35.21, "kh": 79.38}
            and f(fhr, sh, d2, "2026-12-18") == {"fh": None, "kh": None}           # 那天／那週沒有該檔 → None，不用較舊的值
            and f(None, None, d1, "2026-12-11") == {"fh": None, "kh": None}
            and f({}, {"d": [], "k": []}, None, None) == {"fh": None, "kh": None})


def _line(exp, start):
    return next(ln for ln in exp.splitlines() if ln.startswith(start))


def _keys(exp):
    ls = exp[exp.index("SCREEN_KEYS = ("):].splitlines()
    return next(ast.literal_eval("\n".join(ls[:k + 1])[len("SCREEN_KEYS = "):]) for k in range(len(ls)) if ls[k].split("#")[0].rstrip().endswith(")"))


def check_dates(exp=EXP):
    """fh_d（各市場最新外資持股日，只看股票）、sh_d（最新股權分散週）、latest.json 的 nd、screen.json 頭的 fhd／shd。"""
    d = lambda n: date(2026, 12, n)
    ns = {"fh": {"A": {d(15): 1.0, d(16): 2.0}, "B": {d(15): 3.0}, "X": {d(17): 4.0}},
          "stocks": {"A": {"market": "TWSE"}, "B": {"market": "TPEx"}},
          "sh_stock": {"A": {"d": ["2026-12-04", "2026-12-11"]}, "B": {"d": []}}}
    exec(_line(exp, "    fh_d = ").strip() + "\n" + _line(exp, "    sh_d = ").strip(), ns)
    empty = {"fh": {}, "stocks": {}, "sh_stock": {}}
    exec(_line(exp, "    fh_d = ").strip() + "\n" + _line(exp, "    sh_d = ").strip(), empty)
    nd_src = "{" + re.sub(r"\s+#.*$", "", _line(exp, '        "nd": ').strip()) + "}"
    nd = lambda t, closed: eval(nd_src, {"next": next, "str": str, "range": range, "timedelta": export.timedelta,
                                         "is_trading_day": tradingcal.is_trading_day, "latest_date": t, "closed": closed})["nd"]
    m = re.search(r'"fhd": \{m: str\(d\) for m, d in fh_d\.items\(\) if d\}, \*\*\(\{"shd": sh_d\} if sh_d else \{\}\)', exp)
    head = lambda fh_d, sh_d: eval("{" + m.group(0) + "}", {"fh_d": fh_d, "sh_d": sh_d, "str": str})
    keys = _keys(exp)
    return (ns["fh_d"] == {"TWSE": d(16), "TPEx": d(15)} and ns["sh_d"] == "2026-12-11" and empty["fh_d"] == {"TWSE": None, "TPEx": None} and empty["sh_d"] is None
            and nd(d(18), set()) == "2026-12-21" and nd(d(24), {d(25)}) == "2026-12-28" and nd(d(24), set()) == "2026-12-25"
            and nd(date(2026, 12, 31), {date(2027, 1, 1)}) == "2027-01-04"
            and head({"TWSE": d(16), "TPEx": None}, None) == {"fhd": {"TWSE": "2026-12-16"}} and head({"TWSE": d(16), "TPEx": d(15)}, "2026-12-11")
            == {"fhd": {"TWSE": "2026-12-16", "TPEx": "2026-12-15"}, "shd": "2026-12-11"}
            and keys[keys.index("rsi") + 1:keys.index("rsi") + 4] == ("fh", "kh", "dvd") and keys.count("fh") == keys.count("kh") == 1
            and exp.count("**screen_chip(fh.get(code), sh_stock.get(code), fh_d[mkt], sh_d),") == 1)


def test_export():
    assert check_chip() and check_dates()


# ─── 選股（R433～R436）──────────────────────────────────────────────────
def _conds(app):
    return "\n".join(ln for ln in app.splitlines() if ln.startswith(tuple(f"  {{ id: '{k}', " for k in ("cg", "cl", "fh", "kh"))))


def check_screen(app=APP):
    js = T37.HELPERS + "\n" + "\n".join(_grab(app, n) for n in ("isNum", "scrGe", "SCR_HELP")) + "\nconst SCREEN_CONDS = [\n" + _conds(app) + "\n];\n"
    cols = next(ln for ln in app.splitlines() if ln.startswith("  fh: ['外資持股'"))
    js += "const COLS = {\n" + cols + "\n};\n" + _grab(app, "scrDates") + "\nconst D = '2026-12-16', dl = s => scrDates({ d: D, fd: D, md: { TWSE: D, TPEx: D }, ...s }, {}, []);\n" + r"""
const X = [{ c: 50, fh: 30, kh: 70 }, { c: 49.99, fh: 29.99, kh: 69.99 }, { c: 100, fh: null, kh: null }, { c: 100.05 }, {}, { c: null }];
const out = { c: SCREEN_CONDS.map(c => [c.id, c.g, c.label, c.opts, c.def, c.cols || null, c.title, X.map(x => c.f(x, c.id === 'cl' ? 100 : c.def === 10 ? 50 : c.def))]),
  help: ['cg', 'cl', 'fh', 'kh'].map(k => SCR_HELP[k] || null), cols: [COLS.fh[0], COLS.fh[2](35.2), COLS.kh[0], COLS.kh[2](79.384)],
  dl: [dl({ fhd: { TWSE: '2026-12-16', TPEx: '2026-12-16' }, shd: '2026-12-11' }), dl({ fhd: { TWSE: '2026-12-16', TPEx: '2026-12-15' } }), dl({})] };
console.log(JSON.stringify(out));"""
    o = _node(js)
    if o is None:
        return True
    if o == "ERR":
        return False
    T1 = "今日收盤（今日無成交用最後成交日的收盤）；和「收盤 {}」一起勾選就是股價區間"
    want = [["cg", "價量", "收盤 ≥ {v} 元", "num", 10, None, T1.format("≤"), [True, False, True, True, False, False]],
            ["cl", "價量", "收盤 ≤ {v} 元", "num", 100, None, T1.format("≥"), [True, True, True, False, False, False]],
            ["fh", "法人", "外資持股比率 ≥ {v}%", [10, 30, 50], 30, ["fh"], "外資及陸資持有股數占發行股數的比例（官方值，資料日見頁頂）", [True, False, False, False, False, False]],
            ["kh", "法人", "持股超過 1,000 張比率 ≥ {v}%", [50, 70, 90], 70, ["kh"],
             "集保股權分散表持股超過 1,000 張的股數占比（每週一次，資料日見頁頂）；含外資、法人、ETF 與公司大股東", [True, False, False, False, False, False]]]
    tbl, conds = _grab(app, "screenTable"), _grab(app, "SCREEN_CONDS")
    ids = re.findall(r"^  \{ id: '(\w+)', g: '(.+?)'", conds, re.M)
    pv, inst = [k for k, g in ids if g == "價量"], [k for k, g in ids if g == "法人"]
    return (o["c"] == want and o["help"] == [None, None, "fh", "big"] and o["cols"] == ["外資持股", "35.20%", "超過千張", "79.38%"]
            and o["dl"] == ["行情等 4 項 12/16｜股權分散 12/11", "行情等 3 項 12/16｜外資持股 上市 12/16、上櫃 12/15", "各項資料都到 12/16"]
            and pv[:3] == ["cg", "cl", "p"] and inst[-4:] == ["n20", "fh", "kh", "kh4"]
            and "${k === 'dy' || ['fh', 'kh', 'dv5', 'u20', 'dvg'].includes(k) || ['s', 'fs', 'ts'," in tbl                                   # 兩欄不上漲跌色（D617）
            and "${scrDates(S, L, lag)}｜營收 " in app
            and "['fh', '外資持股比率'," in HELP and "['big', '大戶、散戶'," in HELP)


def test_screen():
    assert check_screen()


# ─── 頁頭漲跌停、新上市（R437～R439）───────────────────────────────────────
def _ref(c):
    """Python Decimal：參考價 × 1.1 捨去、× 0.9 進位，升降單位依各自所在級距（export._TICKS）；回傳「分」。"""
    out = []
    for k, rnd in ((Decimal("1.1"), ROUND_FLOOR), (Decimal("0.9"), ROUND_CEILING)):
        x = Decimal(str(c)) * k
        t = next(t for lim, t in export._TICKS if x < lim)
        out.append(int((x / t).quantize(Decimal(1), rounding=rnd) * t * 100))
    return out


TL = "\n".join(_grab(TOOLS, n) for n in ("TL_RULES", "tlTick", "tlPx", "tlLimit", "tlNewDay"))
CASES = {"2330": (2020, "2,220", "1,820"), "1236": (25.85, "28.40", "23.30"), "2881": (122.5, "134.5", "110.5"),
         "950": (950, "1,045", "855"), "9.5": (9.5, "10.45", "8.55"), "99.9": (99.9, "109.5", "90.0"),
         "912": (912, "1,000", "821")}


def check_head(stk=STK, tl=TL):
    line = next(ln for ln in stk.splitlines() if '<div class="s-ohlc small num muted">' in ln)
    tail = line[line.index("張</span>") + len("張</span>"):line.rindex("</div>")]
    js = T37.HELPERS + "\n" + tl + r"""
const run = (o) => { const D = o.D || ['2026-12-15', '2026-12-16'], P = { d: D }, last = D.length - 1, close = o.c || 2020, prev = close * 0.95;
  const data = o.data || { co: { l: '2000-01-01' } }, E = !!o.E, gone = !!o.gone, halt = null, noTrade = !!o.nt, App = { latest: { nd: 'nd' in o ? o.nd : '2026-12-17' } };
""" + _inner(stk, "  const nDay = ") + "\n" + _inner(stk, "  const limTxt = ") + "\n  return `" + tail + r"""`; };
const D5 = ['2026-12-10', '2026-12-11', '2026-12-14', '2026-12-15', '2026-12-16'];
const out = { cases: %s.map(c => run({ c })),
  nx: run({ D: D5, data: { nx: [{ d: '2026-12-17', t: '權' }] } }), nx2: run({ D: D5, data: { nx: [{ d: '2026-12-18', t: '息' }] } }),
  d4: run({ D: D5.slice(1), data: { co: { l: '2026-12-11' } } }), d5: run({ D: D5, data: { co: { l: '2026-12-10' } } }),
  d5nx: run({ D: D5, data: { co: { l: '2026-12-10' }, nx: [{ d: '2026-12-17' }] } }), conv: run({ D: D5, data: { co: { l: '2026-12-14' } } }),
  back: run({ D: D5.slice(2), data: { co: { l: '2020-01-01' } } }), sun: run({ D: D5.slice(2), data: { co: { l: '2026-12-13' } } }),
  old: run({ D: D5.concat(['2026-12-17', '2026-12-18']), data: { co: { l: '2026-12-10' } } }), noco: run({ D: D5, data: {} }), noco4: run({ D: D5.slice(1), data: {} }),
  etf: run({ E: 1 }), gone: run({ gone: 1 }), nt: run({ nt: 1 }), nond: run({ nd: undefined }), d4etf: run({ D: D5.slice(1), E: 1, data: { co: { l: '2026-12-11' } } }) };
console.log(JSON.stringify(out));""" % json.dumps([v[0] for v in CASES.values()])
    o = _node(js)
    if o is None:
        return True
    if o == "ERR":
        return False
    lim = lambda u, d: f"　下一交易日 12/17 漲停 {u}　跌停 {d}"
    new = lambda n: f"　上市（櫃）第 {n} 個交易日　前 5 個交易日沒有漲跌幅限制"
    c0 = o["cases"][0]
    return ([TAGS(x) for x in o["cases"]] == [lim(u, d) for _, u, d in CASES.values()]
            and f'<span title="參考價 = 12/16 收盤 2,020；{LIM_TITLE}">' in c0 and '漲停 <b class="up">2,220</b>' in c0 and '跌停 <b class="dn">1,820</b>' in c0
            and c0.count('<span class="nw">') == 2
            and TAGS(o["nx"]) == "　下一交易日 12/17 除權息，參考價另計" and TAGS(o["nx2"]) == lim("2,220", "1,820")
            and TAGS(o["d4"]) == new(4) and TAGS(o["d5"]) == new(5) + lim("2,220", "1,820") and TAGS(o["d5nx"]) == new(5) + "　下一交易日 12/17 除權息，參考價另計"
            and TAGS(o["conv"]) == TAGS(o["back"]) == TAGS(o["old"]) == TAGS(o["noco"]) == lim("2,220", "1,820") and TAGS(o["sun"]) == new(3) and TAGS(o["noco4"]) == new(4)
            and o["etf"] == o["gone"] == o["nond"] == "" and TAGS(o["nt"]) == "　下一交易日 12/17：12/16 沒有成交，不計算漲跌停" and TAGS(o["d4etf"]) == new(4))


def check_limit_ref():
    """tlLimit（網站）與 Python Decimal 逐筆相同：固定例子＋latest.json 全部股票的收盤。"""
    L = json.loads(SRC("site/data/latest.json"))
    cs = sorted({v["c"] for v in L["stocks"].values() if isinstance(v.get("c"), (int, float)) and v["c"] > 0} | {v[0] for v in CASES.values()} | {0.01, 1000, 4.99, 49.95, 499.5})
    o = _node(T37.HELPERS + "\n" + TL + f"\nconsole.log(JSON.stringify({json.dumps(cs)}.map(c => tlLimit(Math.round(c * 100)))));")
    return o is None or (o != "ERR" and o == [_ref(c) for c in cs] and len(cs) > len(CASES))


def test_head():
    assert check_head() and check_limit_ref()


# ─── 停止買賣小卡、河流圖句子（F87-9）─────────────────────────────────────
def check_cards(stk=STK):
    js = T37.HELPERS + r"""
const run = (gone, E) => { const hlFrom = '', hlSub = '', eHL = [], spSub = '', hiD = '10/06，', loD = '', s = undefined, fund = {}, peNo = '', dyMk = '', fundSub = () => '', subs = () => '', peTop = '', uw = '', yi = v => v == null ? '--' : String(v), cls = () => '', fd = '12/16', mtCards = [];
""" + _inner(stk, "  const kvCards = [") + r"""
  return kvCards.map(x => x[3]); };
console.log(JSON.stringify([run(true, false), run(false, false), run(true, { c: 1 })]));"""
    o = _node(js)
    return o is None or o == [["沒有最新行情", "沒有最新行情", "", "", "沒有最新行情"], ["10/06，還原權值", "還原權值", "", "", "至 12/16"], ["沒有最新行情", "沒有最新行情"]]


def check_band(stk=STK):
    band = "\n".join(_grab(stk, n) for n in ("disposeKCharts", "BAND_PCT", "BAND_NM", "bandView", "BAND_NOTE", "bandHTML", "renderBand"))
    o = _node(T37.HELPERS + "\n" + band + T37.MOCK + r"""
const box = d => { renderBand(d, d.k || 'pe'); return els['#bandBox'].innerHTML; };
console.log(JSON.stringify([box(mk()), box(mk({ band: { d: '2026-11-19', pe: { s: [['2026-11-16', 5], ['2026-11-19', null]], k: [10, 12, 15, 18, 20], n: 242 } } })),
  box(Object.assign(mk(), { k: 'pb' })), (d => { d.fund = { ...d.fund, date: '2026-11-21' }; return box(d); })(mk())]));""")
    if o is None:
        return True
    return (o != "ERR" and "11/20 官方本益比 <b>20.00</b> 倍（近一年第 38 百分位）" in o[0]     # 和十字線讀數同一個 EPS
            and "11/20 收盤 100 元 ≈ 近 4 季 EPS 5.00 元 × 20.00 倍" in o[1]                                # 最後一段沒有值 → 收盤 ÷ 本益比
            and "11/20 官方淨值比 <b>2.00</b> 倍（近一年第 50 百分位）" in o[2]
            and "11/20 收盤 100 元（11/21 無成交） ≈ 近 4 季 EPS 5.10 元 × 20.00 倍" in o[3])              # 第 228 輪：官方值那天沒有成交 → 整句


def test_cards_band():
    assert check_cards() and check_band()


# ─── site/data（匯出後才比對）───────────────────────────────────────────────
def test_data():
    S, L = json.loads(SRC("site/data/screen.json")), json.loads(SRC("site/data/latest.json"))
    if "nd" in L:
        t, nd = date.fromisoformat(L["date"]), date.fromisoformat(L["nd"])
        assert t < nd and nd.weekday() < 5 and (nd - t).days <= 10, L["nd"]
        print(f"  nd：{L['nd']}")
    else:
        print("  ⏳ latest.json 尚未重新匯出，沒有 nd")
    if "fh" not in S:
        print("  ⏳ screen.json 尚未重新匯出，沒有 fh／kh")
        return
    fhd, shd = S["fhd"], S.get("shd")
    assert len(S["fh"]) == len(S["kh"]) == len(S["codes"]) and set(fhd) <= {"TWSE", "TPEx"}
    bad, n, skip = [], [0, 0], 0
    for c, fh, kh in zip(S["codes"], S["fh"], S["kh"]):
        d = json.loads(SRC(f"site/data/stocks/{c}.json"))
        sh, ds, day = d.get("sh"), d["prices"]["d"], fhd.get(d["market"])
        if kh != (sh["k"][-1] if sh and sh["d"] and sh["d"][-1] == shd else None):
            bad.append((c, "kh", kh))
        if day in ds:
            if fh != (d.get("fh") or [None] * len(ds))[ds.index(day)]:
                bad.append((c, "fh", fh))
        else:
            skip += 1                                                       # 那天沒有日線（停牌）：個股檔沒有那天的 fh，不比對
        n[0] += fh is not None
        n[1] += kh is not None
    assert not bad, bad[:10]
    print(f"  screen.json：fh {n[0]} 檔、kh {n[1]} 檔，和個股檔相同（{skip} 檔那天沒有日線不比對）；外資持股 {fhd}、股權分散 {shd}")


# ─── 檔案、文件、用詞（R440）────────────────────────────────────────────────
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]


def check_files(html=HTML):
    return all(f"{f}?v={SHA(SRC('site/' + f))}" in html for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")) and html.count("?v=") == 6


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: [i for i, ln in enumerate(ls) if ln.startswith(p)]
    r, n, t = at(rl, "- 第 88 輪選股與頁頭小項："), at(il, "- 第 88 輪（"), at(rl, "python3 tests/test_iter87.py ")
    return (len(r) == len(n) == len(t) == 1 and r[0] == at(rl, "- 第 87 輪金控保險月營收與網站小項：")[0] + 1 and n[0] == at(il, "- 第 87 輪（")[0] + 1
            and rl[t[0] + 1] == README_T and all(s in rl[r[0]] for s in ("`fh`", "`kh`", "`fhd`", "`shd`", "`nd`", "≈", "沒有最新行情", "除權息，參考價另計")))


def _new_lines():
    return ([ln for s in (APP, STK, EXP, README, ITER) for ln in s.splitlines() if "第 88 輪" in ln or "nDay" in ln or "limTxt" in ln]
            + _conds(APP).splitlines() + [README_T, LIM_TITLE, SRC("tests/test_iter88.py")])


def check_text(lines=None):
    lines = lines if lines is not None else _new_lines()
    js = [ln for ln in APP.splitlines() + STK.splitlines() if "第 88 輪" in ln or "nDay" in ln or "limTxt" in ln] + _conds(APP).splitlines()
    return (len(lines) >= 12 and not [w for w in WORDS for ln in lines if w in ln]
            and not [x for x in NODE14 for ln in js if x in ln])


def test_files_docs_words():
    assert check_files() and check_docs() and check_text()


# ─── 反證 ──────────────────────────────────────────────────────────────
def test_contrast():
    muts = [
        ("外資持股用該檔最新日", check_chip, (_mut(EXP, "(fhr or {}).get(fhd)", "(fhr or {}).get(max(fhr) if fhr else fhd)"),)),
        ("千張比率用較舊的週", check_chip, (_mut(EXP, 'sh["d"][-1] == shd', 'sh["d"][-1] <= shd'),)),
        ("外資持股日不分市場", check_dates, (_mut(EXP, ' if stocks.get(c, {}).get("market") == m', ""),)),
        ("下一交易日不看休市表", check_dates, (_mut(EXP, "is_trading_day(latest_date + timedelta(n), closed)", "is_trading_day(latest_date + timedelta(n), set())"),)),
        ("新欄放最後", check_dates, (_mut(EXP, '               "fh", "kh",', '               "kh", "fh",'),)),
        ("收盤 ≤ 寫成 <", check_screen, (_mut(APP, "x.c <= v", "x.c < v"),)),
        ("兩欄上色", check_screen, (_mut(APP, "${k === 'dy' || ['fh', 'kh', 'dv5', 'u20', 'dvg'].includes(k) || ", "${"),)),
        ("名詞沒對應", check_screen, (_mut(APP, " fh: 'fh', kh: 'big',", ""),)),
        ("兩市場同日寫兩次", check_screen, (_mut(APP, "x.every(y => y[1] === x[0][1]) ? (t ===", "false ? (t ==="),)),
        ("第 4 天就顯示", check_head, (_mut(STK, "(nDay && nDay < 5)", "(nDay && nDay < 4)"),)),
        ("今日無成交也顯示", check_head, (_mut(STK, "'' : noTrade ? `<span>下一交易日", "'' : 0 ? `<span>下一交易日"),)),
        ("不看除權息預告", check_head, (_mut(STK, "data.nx?.[0]?.d === ND ?", "false ?"),)),
        ("參考價用昨收", check_head, (_mut(STK, "tlLimit(Math.round(close * 100))", "tlLimit(Math.round(prev * 100))"),)),
        ("轉換市場算新上市", check_head, (STK, _mut(TL, "D[0] >= l &&", ""))),
        ("恢復交易算新上市", check_head, (STK, _mut(TL, " && Date.parse(D[0]) - Date.parse(l) < 15 * 864e5", ""))),
        ("小卡照舊寫還原權值", check_cards, (_mut(STK, "'', gone ? '沒有最新行情' : hiD + (hlFrom", "'', hiD + (hlFrom"),)),
        ("法人5日照舊", check_cards, (_mut(STK, "gone ? '沒有最新行情' : '至 ' + fd", "'至 ' + fd"),)),
        ("河流圖照舊收盤除倍數", check_band, (_mut(STK, "E[E.length - 1] != null ? E[E.length - 1] : close / f[k]", "close / f[k]"),)),
        ("河流圖用等號", check_band, (_mut(STK, " ≈ ${base}", " = ${base}"),)),
        ("版號", check_files, (HTML.replace("stock.js?v=", "stock.js?v=0", 1),)),
        ("沒寫 README", check_docs, (README.replace(README_T, ""),)),
        ("用詞", check_text, (_new_lines() + ["收盤" + sorted(WORDS)[0]],)),
    ]
    for name, check, args in muts:
        try:
            bad = check(*args)
        except Exception:
            bad = False
        assert not bad, name


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print(f"✅ {name}")
    print("全部通過")
