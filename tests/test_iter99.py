"""第 99 輪（不連網、不連資料庫）：F82-10 搜尋找得到沒有最新行情、但本站有個股頁的股票（latest.json 的 gone，R488）、
找不到時不連到本站沒有檔案的頁面（拿掉「試著開啟」，R490）。匯出讀原始碼並執行 gone 那一行；搜尋取出 setupSearch 在 node 執行；
實際資料只讀 site/data（還沒重新匯出、沒有 gone 時略過）；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。
Q93-1 的 2025 年月營收回補要連資料庫，不在這裡測（見 docs/iterations/99/03-design.md）。

  python3 tests/test_iter99.py
"""
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, EXP, HTML, README, ITER = (SRC(p) for p in ("site/app.js", "twstock/export.py", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_V = "26f05be8"
NONE = "，可輸入代號、名稱、族群或名詞的一部分；本站沒有留存資料的代號不在清單內"
ROW = '<a href="#/stock/{0}" class=""><span class="code">{0}</span><span class="qn">{1}</span><span class="muted small ind" style="margin-left:auto">{2}</span><span class="px muted small">最後成交 {3}</span></a>'
README_T = "python3 tests/test_iter99.py                     # 第 99 輪測試（搜尋找得到沒有最新行情的股票、找不到時不給連結）"


# ─── 匯出：gone 在「今天沒有資料列」那一支記下，非空才輸出（A1～A3）──────────────
def check_export(src=EXP):
    a, b = src.index("    gone = {}"), src.index("    for code, rows in prices.items():")
    m = re.search(r'\n        if d_\[-1\] != latest_date:\n            gone\[code\] = (\{.*?\})   # .*\n            continue    #', src)
    k = src.index('    if gone:\n        latest["gone"] = gone')
    if not (src[a:b].count("\n") == 1 and m and src.index('latest["etfs"]["ix"]') < k < src.index("    if nx := nx_latest(")):
        return False
    f = lambda d_, c: eval(m.group(1), {"info": {"name": "甲", "industry": "其他"}, "d_": d_, "c": c})
    D = [date(2026, 8, 19), date(2026, 8, 20), date(2026, 8, 21)]
    return (f(D, (1, 2, 3)) == {"n": "甲", "i": "其他", "d": "2026-08-21"} and f(D, (1, None, None))["d"] == "2026-08-19"
            and f(D, (None, None, None))["d"] == "2026-08-21" and f(D[:1], (5,))["d"] == "2026-08-19")


def test_export():
    assert check_export()


# ─── 搜尋（node，假資料；A7～A13）────────────────────────────────────
LAT = {"stocks": {"2330": {"n": "台積電", "i": "半導體", "c": 1000, "p": 1, "tv": 9}, "3718": {"n": "中光電投控", "i": "光電", "c": 44.95, "p": 1.93, "tv": 5},
                  **{str(1100 + k): {"n": f"測{k}", "i": "水泥", "c": 10, "p": 0, "tv": k} for k in range(12)}},
       "etfs": {"rows": {"0050": {"n": "元大台灣50", "c": 70, "p": 0.5, "tv": 8}}},
       "gone": {"2867": {"n": "三商壽", "i": "其他", "d": "2026-08-19"}, "3426": {"n": "台興", "i": "其他", "d": "2026-06-01"},
                "5371": {"n": "中光電", "i": "其他", "d": "2026-08-21"}, "6666": {"n": "a<b", "i": "其他", "d": "2025-11-26"}, "8888": {"n": "測試", "i": "其他", "d": "2026-01-02"},
                "9867": {"n": "三商壽", "i": "其他", "d": "2026-03-02"}}}   # 第 100 輪 D784：同名 gone 依代號


def _search(app):
    js = "\n".join(_grab(app, n) for n in ("fmt", "pfmt", "sgn", "cls", "esc", "setupSearch")) + """
const L = %s, App = { latest: L, watch: new Set(['5371']) }, H = {}, location = { hash: '' };
const input = { value: '', addEventListener(t, f) { H[t] = f; }, blur() {} }, list = { innerHTML: '', addEventListener() {} };
const $ = s => s === '#q' ? input : list, document = { addEventListener() {} }, K = k => H.keydown({ key: k, preventDefault() {} });
setupSearch();
const s = v => { input.value = v; H.input(); return list.innerHTML; }, out = {};
for (const v of ['三商壽', '中光電', '台', '28', '測', 'a<', '9999', '00986B']) out[v] = s(v);
s('中光電'); K('ArrowDown'); K('ArrowDown'); out.on = list.innerHTML; K('Enter'); out.k1 = location.hash;
location.hash = ''; s('3426'); K('Enter'); out.k2 = location.hash;
delete L.gone; out.x1 = s('三商壽'); out.x2 = s('2330');
console.log(JSON.stringify(out));""" % json.dumps(LAT, ensure_ascii=False)
    return _node(js)


def check_search(app=APP):
    o = _search(app)
    if o is None:
        return "試著開啟" not in app
    if o == "ERR":
        return False
    codes = lambda h: re.findall(r'<a href="#/stock/(\w+)"', h)
    return (o["三商壽"] == ROW.format("2867", "三商壽", "其他", "2026-08-19") + ROW.format("9867", "三商壽", "其他", "2026-03-02") and codes(o["中光電"]) == ["3718", "5371"]
            and o["中光電"].endswith(ROW.format("5371", "中光電", "其他", "2026-08-21")) and o["中光電"].count("qstar") == 1
            and codes(o["台"]) == ["2330", "0050", "3426"] and codes(o["28"]) == ["2867"] and len(codes(o["測"])) == 12 and "8888" not in codes(o["測"])
            and ROW.format("6666", "a&lt;b", "其他", "2025-11-26") == o["a<"]
            and o["9999"] == f'<div class="qnone">找不到「9999」{NONE}</div>' and o["00986B"] == f'<div class="qnone">找不到「00986B」{NONE}</div>'
            and ROW.format("5371", "中光電", "其他", "2026-08-21").replace('class=""', 'class="on"') in o["on"] and o["k1"] == "#/stock/5371" and o["k2"] == "#/stock/3426"
            and o["x1"] == f'<div class="qnone">找不到「三商壽」{NONE}</div>' and codes(o["x2"]) == ["2330"]
            and "試著開啟" not in app and "toUpperCase()" not in _grab(app, "setupSearch"))


def test_search():
    assert check_search()


# ─── 實際資料（只讀 site/data；A4、A5）────────────────────────────────
def check_data(L=None, S=ROOT / "site" / "data"):
    p = S / "latest.json"
    if L is None and not p.exists():
        return True
    L = L or json.loads(p.read_text(encoding="utf-8"))
    if "gone" not in L:                                  # 還沒用新版匯出
        return True
    t = p.stat().st_mtime - 3600
    want = sorted(f.stem for f in (S / "stocks").glob("*.json") if f.stem not in L["stocks"] and f.stat().st_mtime >= t)
    if sorted(c for c, g in L["gone"].items() if "e" not in g) != want or not want:
        return False
    for code, g in ((c, g) for c, g in L["gone"].items() if "e" not in g):   # e = ETF（第 155 輪，由 test_iter155 檢查）
        d = json.loads((S / "stocks" / f"{code}.json").read_text(encoding="utf-8"))
        P = d["prices"]
        last = next((P["d"][i] for i in range(len(P["d"]) - 1, -1, -1) if P["c"][i] is not None), P["d"][-1])
        if {k: v for k, v in g.items() if k != "m"} != {"n": d["name"], "i": d["industry"], "d": last} or code in L["etfs"]["rows"] or (S / "etfp" / f"{code}.json").exists():
            return False
    return not any("d" in r for r in list(L["stocks"].values()) + list(L["etfs"]["rows"].values()))


def test_data():
    assert check_data()


# ─── 版號、README、用詞（A14、A27、A28）──────────────────────────────
def check_files(html=HTML, readme=README, it=ITER):
    v = re.search(r'app\.js\?v=(\w+)"', html).group(1)
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter98.py ")]
    r = [k for k, ln in enumerate(rl) if ln.startswith("- 第 99 輪搜尋與月營收：")]
    return (v == SHA(APP) != OLD_V and html.count("?v=") == 6 and len(t) == 1 and rl[t[0] + 1] == README_T
            and len(r) == 1 and rl[r[0] - 1].startswith("- 第 98 輪名詞說明文字：") and all(s in rl[r[0]] for s in ("gone", "最後成交", "試著開啟", "2025 年", "官方沒有"))
            and "- 第 99 輪（" in it)


def check_words(txt=None):
    new = [NONE, "最後成交", SRC("tests/test_iter99.py")] + [ln for ln in README.splitlines() if "第 99 輪" in ln]
    ds = [ROOT / "docs" / "iterations" / "99" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


# ─── 反證（A29）────────────────────────────────────────────────────
def test_contrast():
    p = ROOT / "site" / "data" / "latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    rows = [
        ("gone 不輸出", check_export, EXP, '        latest["gone"] = gone', "        pass"), ("少 d", check_export, EXP, 'info["industry"], "d": str(', 'info["industry"], "x": str('),
        ("多一個鍵", check_export, EXP, '{"n": info["name"], ', '{"n": info["name"], "m": info["market"], '), ("d 取到空收盤", check_export, EXP, "if c[i] is not None), d_[-1])", "if c[i] is None), d_[-1])"),
        ("gone 排在股票前", check_search, APP, "hits = pick(Object.entries(App.latest.stocks)).concat(pick(Object.entries(App.latest.etfs?.rows || {})), pick(Object.entries(App.latest.gone || {})))",
         "hits = pick(Object.entries(App.latest.gone || {})).concat(pick(Object.entries(App.latest.stocks)), pick(Object.entries(App.latest.etfs?.rows || {})))"),
        ("不讀 gone", check_search, APP, ", pick(Object.entries(App.latest.gone || {}))", ""), ("沒有 gone 會出錯", check_search, APP, "App.latest.gone || {}", "App.latest.gone"),
        ("gone 列加星號", check_search, APP, "(s.d ? `", "(0 ? `"), ("日期改月日", check_search, APP, "最後成交 ${s.d}", "最後成交 ${s.d.slice(5)}"),
        ("找不到改回舊字", check_search, APP, "；本站沒有留存資料的代號不在清單內", "；沒有最新行情的股票（可能已停止買賣或改代號）不在清單內"),
        ("試著開啟回來", check_search, APP, "不在清單內</div>` : '')", "不在清單內，<a href=\"#/stock/${t}\">試著開啟 ${t} 的個股頁</a></div>` : '')"),
        ("gone 組內代號倒序", check_search, APP, "pick(Object.entries(App.latest.gone || {}))", "pick(Object.entries(App.latest.gone || {}).reverse())"),
        ("自選的 gone 列加星號", check_search, APP, "最後成交 ${s.d}</span></a>", "最後成交 ${s.d}</span>${App.watch.has(c) ? '★' : ''}</a>"),   # 第 100 輪 D784
        ("名稱不跳脫", check_search, APP, "''}>${esc(s.n)}</span><span class=\"muted small ind\"", "''}>${s.n}</span><span class=\"muted small ind\""),
        ("app.js 版號沒更新", check_files, HTML, SHA(APP), OLD_V), ("README 少測試行", check_files, README, README_T, ""),
        ("README 少一段", check_files, README, "- 第 99 輪搜尋與月營收：", "- 第 99 輪："), ("輪次紀錄少一行", lambda s: check_files(it=s), ITER, "- 第 99 輪（", "- 第 99 輪 "),
    ]
    if L.get("gone"):                                   # 用新版匯出後才有實際資料的反證
        g, e = next(iter(L["gone"].items())), next(iter(L["etfs"]["rows"]))
        dl = lambda s: check_data(json.loads(s))
        rows += [("列到 ETF", dl, json.dumps(L, ensure_ascii=False), '"gone": {', '"gone": {"%s": {"n": "x", "i": "ETF", "d": "2026-12-17"}, ' % e),
                 ("少一檔", dl, json.dumps(L, ensure_ascii=False), json.dumps({g[0]: g[1]}, ensure_ascii=False)[1:-1] + ", ", ""),
                 ("d 不是最後收盤", dl, json.dumps(L, ensure_ascii=False), '"d": "%s"' % g[1]["d"], '"d": "2000-01-01"'),
                 ("股票列也有 d", dl, json.dumps(L, ensure_ascii=False), '"stocks": {"', '"stocks": {"0000": {"n": "x", "d": 1}, "')]
    if _node("console.log(1)") is None:
        rows = [r for r in rows if r[1] is not check_search]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (IndexError, KeyError, TypeError, ValueError, AttributeError):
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
