"""第 94 輪（不連網、不連資料庫）：F92-4 主動 ETF 個股頁「每單位淨值」卡、名詞 2 條（承銷價、首日參考價；除權息年度、連續有現金股利年數）、
Q93-14 月營收「億」的小數位。淨值卡與 amt 取 stock.js 的原始碼在 node 執行；名詞比對 94/02-pm.md；實際資料只讀 site/data；
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter94.py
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
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_V = {"stock.js": "2790bb1c", "help.js": "304ff0a8"}
README_T = "python3 tests/test_iter94.py                     # 第 94 輪測試（主動 ETF 個股頁淨值卡、名詞 2 條、月營收億的小數位）"
F82 = "  if (E && E.dvc && hlFrom) { mtCards[0][3] = `每單位，${hlSub}，未滿一年`; if (E.c > 0) mtCards[1][3] = '未滿一年；' + mtCards[1][3]; }   // 第 84 輪 F82-6\n"
NV = ("  // 第 94 輪 F92-4（R472、R473）：有持股資料的主動 ETF 在頁首加每單位淨值卡，讀持股頁同一個 etfs/{代號}.json；讀不到、淨值不是正數就不加卡\n"
      "  const NV = E && App.latest.holdings?.[code] ? (await getJSON(`data/etfs/${code}.json`).catch(() => null))?.sum : null;\n"
      "  if (NV?.nu > 0) mtCards.push(['每單位淨值', fmt(NV.nu, 2) + ' 元', '', !NV.d ? '' : NV.pm == null ? md(NV.d) + ' 淨值'\n"
      "    : `${md(NV.d)} 收盤 ${fmt(NV.pc, 2)}，${NV.pm > 0 ? '溢價' : NV.pm < 0 ? '折價' : '折溢價'} ${fmt(Math.abs(NV.pm), 2)}%`]);\n")
AMT = "  const amt = v => v == null ? '--' : v < 0 ? (v > -500 ? '> -0.01' : '-' + amt(-v)) : v === 0 ? '0' : v < 500 ? '< 0.01'   // 第 95 輪 R476、R477：負數用絕對值決定小數位；0 寫「0」；0 < |值| < 500 千元寫「< 0.01」／「> -0.01」\n    : fmt(v / 1e5, v >= 9995e3 ? 0 : v >= 99500 ? 1 : 2);   // 千元 → 億；第 94 輪 R475：小數位依四捨五入後的值（≥ 100 億 0 位、≥ 1.0 億 1 位）\n"   # 第 95 輪 F95-1 改寫 amt

# ─── 淨值卡（R472、R473）─────────────────────────────────────────────
S0 = {"d": "2026-12-18", "nu": 20.88, "pc": 20.75, "pm": -0.62}
CASES = [  # [名稱, 是 ETF 頁, 在 holdings, 讀檔結果（None = 讀檔失敗）]
    ("折價", True, True, {"sum": S0}), ("溢價", True, True, {"sum": {**S0, "pc": 21.0, "pm": 0.57}}),
    ("折溢價 0", True, True, {"sum": {**S0, "pc": 20.88, "pm": 0}}), ("跨境持股日", True, True, {"sum": {"d": "2026-12-17", "nu": 9.43, "pc": 9.22, "pm": -2.23}}),
    ("沒有折溢價", True, True, {"sum": {**S0, "pc": None, "pm": None}}), ("沒有持股日", True, True, {"sum": {**S0, "d": None}}),
    ("淨值 null", True, True, {"sum": {**S0, "nu": None}}), ("淨值 0", True, True, {"sum": {**S0, "nu": 0}}), ("沒有 sum", True, True, {"rows": []}),
    ("讀檔失敗", True, True, None), ("不在 holdings", True, False, {"sum": S0}), ("股票頁", False, True, {"sum": S0}),
]
WANT = [[["每單位淨值", "20.88 元", "", "12/18 收盤 20.75，折價 0.62%"]], [["每單位淨值", "20.88 元", "", "12/18 收盤 21.00，溢價 0.57%"]],
        [["每單位淨值", "20.88 元", "", "12/18 收盤 20.88，折溢價 0.00%"]], [["每單位淨值", "9.43 元", "", "12/17 收盤 9.22，折價 2.23%"]],
        [["每單位淨值", "20.88 元", "", "12/18 淨值"]], [["每單位淨值", "20.88 元", "", ""]], [], [], [], [], [], []]
URLS = ["data/etfs/00981A.json"] * 10 + [None, None]


def js_card(stk=STK):
    """stock.js 的淨值卡兩行（從 const NV 到 ]);）在 node 執行；回傳每組 [加的卡, 讀了哪個網址]。"""
    s = stk.index("  const NV = ")
    body = stk[s:stk.index("]);\n", s) + 4]
    js = "\n".join(_grab(APP, n) for n in ("fmt", "md")) + f"\nconst CASES = {json.dumps(CASES)};\n" + \
        "async function run([_, isE, inH, J]) {\n  let url = null; const code = '00981A', E = isE && { c: 20.7 }, App = { latest: { holdings: inH ? { '00981A': {} } : {} } };\n" + \
        "  const getJSON = u => { url = u; return J ? Promise.resolve(J) : Promise.reject(new Error(u + ' 404')); };\n" + \
        "  const mtCards = [['成交額', '1.00 億', '', '當日']];\n" + body + "  return [mtCards.slice(1), url];\n}\n" + \
        "Promise.all(CASES.map(run)).then(o => console.log(JSON.stringify(o)));"
    return _node(js)


def check_card(stk=STK):
    if NV not in stk or stk.count("data/etfs/") != 1 or stk.index(F82) + len(F82) != stk.index(NV) or stk.index(NV) > stk.index("  const kvCards = ["):
        return False
    if "每單位淨值" in _grab(stk, "etfCards") or "window.renderStock = async function (code, sub) {" not in stk:
        return False
    o = js_card(stk)
    return o is None or (o != "ERR" and [x[0] for x in o] == WANT and [x[1] for x in o] == URLS)


def test_card():
    assert check_card()


# ─── 月營收億的小數位（R475）──────────────────────────────────────────
AMT_IN = [0, 499, 99499, 99500, 99989, 99999, 100000, 123456, 9994999, 9995000, 9996000, 10000000, 12345678]
AMT_OUT = ["0", "< 0.01", "0.99", "1.0", "1.0", "1.0", "1.0", "1.2", "99.9", "100", "100", "100", "123"]


def check_amt(stk=STK):
    fn = _grab(stk, "renderRevenue")
    if fn.count(AMT) != 1 or "return renderRevenueYoY(rows, amt, pc);" not in fn:
        return False
    o = _node(_grab(APP, "fmt") + "\n" + AMT + f"console.log(JSON.stringify({json.dumps(AMT_IN)}.map(amt)));")
    return o is None or o == AMT_OUT


def test_amt():
    assert check_amt()


# ─── 名詞（R474）：57 條、33 個連結、順序、內容取自網站既有說明 ───────────────
def check_help(hlp=HLP, stk=STK, app=APP):
    H = T45._data(hlp)
    if H is None:
        return True
    G, X = {g[0]: [x[0] for x in g[2]] for g in H}, {x[0]: x for g in H for x in g[2]}
    f, d = G["fund"], G["div"]
    ip, dvs, pm = X.get("ip", [""] * 3), X.get("dvs", [""] * 5), X["pm"][2]
    tp = re.search(r"TPEx: '(.+?)' \};", stk).group(1)
    dt = re.search(r"const DVS_TITLE = '(.+?)；和個股頁", app).group(1).split("；")
    return (T45.check_data(hlp) == [] and len(X) == 57 and sum(len(x) == 5 for x in X.values()) == 33
            and f[f.index("ld") + 1] == "ip" and f[-3:] == ["rev", "roe", "mn"] and d[-2:] == ["nhi", "dvs"] and len(ip) == 3 and dvs[3:] == ["看條件選股", "#/rank/screen"]
            and ip[1] == "承銷價、首日參考價" and "證交所「最近上市公司」開放資料" in ip[2] and tp[:tp.index("上櫃未滿")] in ip[2] and "未滿 1 年" in ip[2]
            and dvs[1] == "除權息年度、連續有現金股利年數" and "不是股利所屬年度" in dvs[2]
            and all(s in dvs[2] for s in [dt[0].split("，", 1)[1]] + dt[1:])
            and pm.endswith("有每單位淨值，顯示在持股頁與個股頁頂端。") and "['每單位淨值', 'pm']" in app)


def test_help():
    assert check_help()


# ─── 檔案、文件、用詞 ───────────────────────────────────────────────
def check_files(html=HTML, readme=README):
    v = {n: re.search(rf'{re.escape(n)}\?v=(\w+)"', html).group(1) for n in OLD_V}
    rl = readme.splitlines()
    t = [k for k, l in enumerate(rl) if l.startswith("python3 tests/test_iter93.py ")]
    r = [l for l in rl if l.startswith("- 第 94 輪網站小項：")]
    return (v["stock.js"] == SHA(STK) != OLD_V["stock.js"] and v["help.js"] == SHA(HLP) != OLD_V["help.js"] and len(t) == 1 and rl[t[0] + 1] == README_T
            and len(r) == 1 and all(s in r[0] for s in ("每單位淨值", "`data/etfs/{代號}.json`", "不改匯出", "57 條", "「1.0」")))


def check_words(txt=None):
    new = [NV, AMT, SRC("tests/test_iter94.py")] + [x[2] for g in (T45._data(HLP) or []) for x in g[2] if x[0] in ("ip", "dvs", "pm")] + \
        [ln for ln in README.splitlines() if "第 94 輪" in ln]
    ds = [ROOT / "docs" / "iterations" / "94" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


# ─── 實際資料：只讀 site/data ────────────────────────────────────────
def check_data(S=ROOT / "site" / "data"):
    L = json.loads((S / "latest.json").read_text(encoding="utf-8"))
    hd = L.get("holdings") or {}
    for c in hd:                                                       # 收錄持股的都是 ETF 頁（才會走到淨值卡）、檔案在、sum 有淨值與持股日
        p = S / "etfs" / f"{c}.json"
        if c in L["stocks"] or c not in L["etfs"]["rows"] or not p.exists():
            return False
        s = json.loads(p.read_text(encoding="utf-8")).get("sum") or {}
        if not (isinstance(s.get("nu"), (int, float)) and s["nu"] > 0 and s.get("d")):
            return False
    return "0050" not in hd and "0050" in L["etfs"]["rows"]


def test_data():
    assert check_data()


def test_contrast():
    IPL = next(ln for ln in HLP.splitlines(keepends=True) if ln.startswith("    ['ip', "))
    rows = [
        ("不看 holdings", check_card, STK, "E && App.latest.holdings?.[code] ?", "E ?"), ("股票頁也讀", check_card, STK, "E && App.latest.holdings?.[code] ?", "App.latest.holdings?.[code] ?"),
        ("讀檔失敗沒接住", check_card, STK, ".catch(() => null))?.sum", ")?.sum"), ("淨值 0 也顯示", check_card, STK, "if (NV?.nu > 0)", "if (NV?.nu != null)"),
        ("折價溢價相反", check_card, STK, "NV.pm > 0 ? '溢價' : NV.pm < 0 ? '折價'", "NV.pm < 0 ? '溢價' : NV.pm > 0 ? '折價'"),
        ("用今日收盤", check_card, STK, "收盤 ${fmt(NV.pc, 2)}", "收盤 ${fmt(E.c, 2)}"), ("沒寫持股日", check_card, STK, "`${md(NV.d)} 收盤", "`收盤"),
        ("負號沒去掉", check_card, STK, "fmt(Math.abs(NV.pm), 2)", "fmt(NV.pm, 2)"), ("沒有持股日會出錯", check_card, STK, "!NV.d ? '' : NV.pm", "NV.pm"),
        ("放到 etfCards", check_card, STK, "  ['成交額', E.tv == null", "  ['每單位淨值', '', '', ''], ['成交額', E.tv == null"),
        ("放在 kvCards 之後", check_card, STK.replace(NV, ""), "  const slCards = ", NV + "  const slCards = "),
        ("amt 照原始值判斷", check_amt, STK, "v >= 9995e3 ? 0 : v >= 99500 ? 1 : 2", "v >= 1e7 ? 0 : v >= 1e5 ? 1 : 2"),
        ("amt 門檻差 1", check_amt, STK, "v >= 99500 ? 1", "v >= 99501 ? 1"),
        ("沒有 ip", check_help, HLP, "    ['ip', '承銷價、首日參考價'", "    ['ipx', '承銷價、首日參考價'"), ("ip 放在 ld 之前", check_help, HLP.replace(IPL, ""), "    ['ld', ", IPL + "    ['ld', "),
        ("dvs 沒連選股", check_help, HLP, "', '看條件選股', '#/rank/screen'],\n  ]],\n  ['fut'", "'],\n  ]],\n  ['fut'"),
        ("dvs 少一句", check_help, HLP, "純配股不算；本站", "本站"), ("pm 沒改", check_help, HLP, "顯示在持股頁與個股頁頂端。'", "顯示在持股頁。'"),
        ("stock.js 版本沒更新", check_files, HTML, SHA(STK), OLD_V["stock.js"]), ("help.js 版本沒更新", check_files, HTML, SHA(HLP), OLD_V["help.js"]),
        ("README 少測試行", check_files, README, README_T, ""), ("README 少名詞數", check_files, README, "共 57 條", "共 55 條"),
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
