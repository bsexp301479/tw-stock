"""第 57 輪（不連網、不連資料庫）：名詞說明補 6 條（F57-1～F57-6：sx、lm、roe、mn、pm、ixr）。
名詞和 docs/iterations/57/02-pm.md 二之一逐字比對（經 test_iter45._want）；定義裡的關鍵數字與說明句綁到程式（R137），改算法沒改 help.js 會失敗。
頁面沿用 test_iter45 的 node 替身執行 help.js。檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter57.py
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter34 as T  # noqa: E402
import test_iter45 as T45  # noqa: E402
import test_iter47 as T47  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter55 as T55  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
HELP, APP, STK, CMP, EXP, HTML, README, ITER = (SRC(p) for p in ("site/help.js", "site/app.js", "site/stock.js", "site/compare.js", "twstock/export.py",
                                                                    "site/index.html", "README.md", "docs/iterations/README.md"))
PM = SRC("docs/iterations/57/02-pm.md")
_grab, _grab_py, _mut = T._grab, T52._grab_py, T52._mut
NEW = ("sx", "lm", "roe", "mn", "pm", "ixr")
WORDS = {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "亮點", "建議", "低估", "高估", "便宜", "價值陷阱",
         "穩定配息", "划算", "填息機率", "貼息", "存股", "配息穩定", "高息", "攤平", "加碼", "解套", "回本", "套牢", "停損", "停利", "目標價", "獲利了結",
         "熱", "冷", "過熱", "利多", "利空", "重要", "貴", "越高越好"} | T55.ADVICE | T45.ADVICE
LINKS = {"sx": "#/today/flow", "lm": "#/rank/p+", "roe": "#/rank/screen", "mn": "#/today/ov/mn", "pm": "#/etf/active"}
README_TEST = "python3 tests/test_iter57.py                     # 第 57 輪測試（名詞說明補 6 條）"


def _rows(src):
    """help.js 每個名詞的那一行（含換行），代號 → 行。"""
    return {m.group(1): l + "\n" for l in src.splitlines() for m in [re.match(r"    \['(\w+)', '", l)] if m}


def _defs(src):
    return {k: re.match(r"    \['\w+', '[^']*', '([^']*)'", l).group(1) for k, l in _rows(src).items()}


# ─── 名詞資料（驗收 1～4）────────────────────────────────────────
def check_data(src=HELP):
    H = T45._data(src)
    if H is None:
        return []
    bad = list(T45.check_data(src))                      # 和 _want()（45＋47＋55＋57 輪 PM）逐字相同、49 個、30 個連結、允許規則、法規數字
    want = {k: [k, n, d] + ([m.group(1), m.group(2)] if (m := re.fullmatch(r"(.+?) → `(#/[^`]+)`", l.strip())) else [])
            for k, n, d, l in re.findall(r"^\| ([a-z0-9]+) \| (.+?) \| (.+?) \|(.*?)\|$", PM[PM.index("## 二之一"):PM.index("## 二之二")], re.M)}
    G = {g[0]: [x[0] for x in g[2]] for g in H}
    X = {x[0]: x for g in H for x in g[2]}
    if sorted(want) != sorted(NEW) or any(X.get(k) != want[k] for k in NEW if k not in ("ixr", "roe", "pm", "lm", "mn")):
        bad.append("6 列和 57/02-pm.md 二之一不同")
    f, p, d, e = G.get("flow", []), G.get("px", []), G.get("fund", []), G.get("etf", [])
    if not ("grp" in f and f[f.index("grp") + 1:f.index("grp") + 2] == ["sx"] and p[-1:] == ["lm"] and d[-3:] == ["rev", "roe", "mn"]
            and e == ["units", "pm", "issuer", "tr", "ixr"]):
        bad.append(("位置", f, p[-2:], d[-3:], e))
    if len(H) != 8 or sum(len(g[2]) for g in H) != 60 or sum(len(x) == 5 for x in X.values()) != 36:
        bad.append("數量")
    if any(X.get(k, [""] * 5)[4:] != [u] for k, u in LINKS.items()) or len(X.get("ixr", [])) != 3:
        bad.append("連結")
    return bad


def test_data():
    assert check_data() == []


# ─── 和程式一致（驗收 5～10）：(代號, 名詞裡的字, 程式片段, 程式裡的字) ─────────
def _code(exp=EXP, app=APP, stk=STK, cmp=CMP):
    line = lambda s, k: next((l for l in s.splitlines() if k in l), "")
    return {"LIM": _grab_py(exp, "limit_flag"), "CALL": line(exp, "limit_flag(c[-1]"), "LMT": line(app, "{ id: 'lm', "),
            "MNX": _grab_py(exp, "mn_export"), "MNR": _grab_py(exp, "mn_recent"), "MNC": _grab(stk, "mnCard"), "MND": line(app, "{ id: 'mnd', "),
            "BS": _grab(stk, "renderBs"), "SX": _grab(app, "sxCard"), "HD": _grab(app, "renderHoldings"), "HX": _grab_py(exp, "holding_export"),
            "IXS": line(stk, "const X = App.latest.ixr"), "IXC": line(cmp, "點線 = 證交所"), "EXP": exp}


SYNC = [("lm", "參考價 = 收盤 − 漲跌", "LIM", "ref = c - Decimal(str(change))"),
        ("lm", "漲停價 = 參考價 × 1.1 依升降單位捨去", "LIM", '(1, Decimal("1.1"), ROUND_FLOOR)'),
        ("lm", "跌停價 = 參考價 × 0.9 依升降單位進位", "LIM", '(-1, Decimal("0.9"), ROUND_CEILING)'),
        ("lm", "新上市前 5 個交易日", "CALL", "len(d_) <= 5"), ("lm", "今日無成交的股票一樣不標", "CALL", "None if no_trade else limit_flag("),
        ("lm", "和官方家數偶爾差 1 檔", "LMT", "和官方家數偶爾差 1 檔"), ("lm", "新上市前 5 個交易日沒有漲跌幅限制", "LMT", "新上市前 5 個交易日沒有漲跌幅限制"),
        ("mn", "個股頁列近 30 天", "MNX", "w = latest_date - timedelta(days=29)"), ("mn", "近 30 天", "MNC", "'近 30 天'"),
        ("mn", "自選的近 7 天", "MNR", 'mn["d"]) - timedelta(days=6))'),
        ("mn", "同一件事的更正或補充，官方會另發一則，兩則都會列出", "MNC", "同一件事的更正或補充，官方會另發一則，兩則都會列出"),
        ("mn", "算日曆天", "MND", "天數為日曆天"), ("mn", "官方當天的公告隔天才收到", "MND", "官方當天的公告隔天才收到"),
        ("mn", "本站沒收到的日子不會算入", "MND", "本站沒收到的日子不會算入"),
        ("roe", "近 4 季歸屬母公司業主的淨利 ÷ 一年前同季底與本季底權益的平均", "BS", "近 4 季歸屬母公司業主的淨利 ÷ 一年前同季底與本季底權益的平均"),
        ("roe", "近 4 季淨利的算法和近 4 季 EPS 相同", "BS", "近 4 季淨利的算法和近 4 季 EPS 相同"),
        ("roe", "季底的負債總計 ÷ 資產總計", "BS", "季底的負債總計 ÷ 資產總計"), ("roe", "「每股參考淨值」", "BS", "「每股參考淨值」"),
        ("roe", "和淨值比用的是同一份申報資料", "BS", "和頂端股價淨值比用的每股淨值是同一份申報資料"),
        ("roe", "金融、保險等業別的負債以存款、保單準備為主，不計算負債比", "BS", "金融、保險等業別的負債以存款、保單準備為主"),
        ("sx", "依成分股市值加權，只含上市股票，不含股息", "SX", "依成分股市值加權，只含上市股票，不含股息"),
        ("sx", "本站依成分股自算，含上櫃股票，和這裡的數字不會相同", "SX", "本站依成分股自算，含上櫃股票，和這裡的數字不會相同"),
        ("pm", "收盤 ÷ 每單位淨值 − 1", "HD", "收盤 ÷ 每單位淨值 − 1"), ("pm", "約 0.1 個百分點的誤差", "HD", "約 0.1 個百分點的誤差"),
        ("pm", "收盤 ÷ 每單位淨值 − 1（%）", "HX", "round((float(close) / float(nu) - 1) * 100, 2)"),
        ("ixr", "把成分股的現金股利再投入指數計算", "IXC", "把成分股的現金股利再投入指數計算"), ("ixr", "價格指數，不含股息", "IXS", "價格指數，不含股息")]


def check_sync(help_=HELP, **code):
    C, D = _code(**code), _defs(help_)
    bad = [(k, a) for k, a, c, b in SYNC if a not in D.get(k, "") or b not in C[c]]
    if not (D.get("lm", "").endswith("ETF 不標。") and C["EXP"].count("limit_flag(") == 2):   # 定義 1 處＋股票 snapshot 1 處：ETF 沒有 lm
        bad.append(("lm", "ETF 不標"))
    return bad


def test_sync():
    assert check_sync() == []


# ─── 頁面（驗收 11、12）──────────────────────────────────────────
def check_page(src=HELP):
    o = T45._page("""const out = [];
for (const a of ['sx', 'lm', 'roe', 'mn', 'pm', 'ixr', '']) {
  hash = '#/help' + (a ? '/' + a : ''); rafs = []; for (const k in el) delete el[k];
  window.renderHelp(a); rafs.forEach(f => f());
  out.push([a, hash, view.innerHTML, Object.values(el).filter(e => e.n).map(e => e.id), rafs.length]);
}
console.log(JSON.stringify(out));""", src)
    if o is None:
        return []
    bad = []
    for a, h, html, sc, nr in o:
        if [h, sc, nr] != (["#/help/" + a, ["help-" + a], 1] if a else ["#/help", [], 0]):
            bad.append((a, h, sc, nr))
        if not (html.startswith(T45.TOP) and html.endswith(T45.END) and html.count('class="help-t') == 60 and html.count('<section class="sec card" id="help-') == 8
                and html.count('<a class="chip" href="#/help/') == 8 and html.count(' on"') == bool(a) and (not a or f'<div class="help-t on" id="help-{a}">' in html)):
            bad.append(("版面", a))
    return bad + T45.check_page(src) + ([] if T47.check_help(src) else ["#/help/tr"])


def test_page():
    assert check_page() == []


# ─── 檔案、node 14、用詞（驗收 13～16）──────────────────────────────
OTHER_V = (("app.js", "a272989f"), ("app.css", "089b4d6a"), ("stock.js", "002f3f82"), ("tools.js", "fa7b3e1a"), ("compare.js", "cb27dc20"))
KEEP = {"head": "74e794347094", "tail": "ff7c007f7f20"}   # help.js 的 HELP 之前與陣列之後（helpHTML、renderHelp），改前 sha1


def check_files(help_=HELP, html=HTML):
    v = re.search(r'help\.js\?v=(\w+)"', html).group(1)
    h = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
    return (v == hashlib.sha1(help_.encode()).hexdigest()[:8] and html.count("https://") == 2 and all(f"{n}?v={x}" in html for n, x in OTHER_V)
            and h(help_[:help_.index("const HELP = [") + 14]) == KEEP["head"] and h(help_[help_.index("\n];\n"):]) == KEEP["tail"])


def _new_lines(help_=HELP, readme=README):
    r = _rows(help_)
    return "".join(r.get(k, "") for k in NEW) + "\n".join(l for l in readme.splitlines() if l.startswith(("- 第 57 輪名詞說明補齊：", "python3 tests/test_iter57.py")))


def check_words(help_=HELP, readme=README):
    return sorted(w for w in WORDS if w in _new_lines(help_, readme))


def test_files_words():
    assert check_files()
    assert check_words() == []
    seg = "".join(_rows(HELP).get(k, "") for k in NEW)
    assert all(w not in seg for w in (".at(", "replaceAll", "||=", "&&=", "??=", "${", "`"))


# ─── 文件（驗收 17、18）─────────────────────────────────────────
def check_docs(readme=README, iter_=ITER):
    line = next((l for l in readme.splitlines() if l.startswith("- 第 57 輪名詞說明補齊：")), "")
    return (README_TEST in readme and readme.index("python3 tests/test_iter56.py") < readme.index(README_TEST)
            and all(f"`{k}`" in line for k in NEW) and all(s in line for s in ("49 個名詞", "30 個連結", "改算法時要同步修改 `help.js`"))
            and not re.search(r"第 (?!57 )\d+ 輪", line) and readme.index("- 第 56 輪自選與選股的近期重大訊息") < readme.index(line)
            and "\n- 第 57 輪（2026-12-02" in iter_)


def test_docs():
    assert check_docs()


# ─── 反證 ───────────────────────────────────────────────────────
def _m(src, *pairs):
    for old, new in pairs:
        src = _mut(src, old, new)
    return src


def test_contrast():
    R, V = _rows(HELP), hashlib.sha1(HELP.encode()).hexdigest()[:8]
    rows = [
        ("lm 的 1.1 改 1.2", check_sync, _m(HELP, ("參考價 × 1.1", "參考價 × 1.2"))),
        ("limit_flag 的 0.9 改 0.85（名詞不變）", lambda e: check_sync(exp=e), _m(EXP, ('Decimal("0.9")', 'Decimal("0.85")'))),
        ("mn_recent 的 days=6 改 days=7", lambda e: check_sync(exp=e), _m(EXP, ('mn["d"]) - timedelta(days=6))', 'mn["d"]) - timedelta(days=7))'))),
        ("mn_export 的 days=29 改 days=30", lambda e: check_sync(exp=e), _m(EXP, ("    w = latest_date - timedelta(days=29)", "    w = latest_date - timedelta(days=30)"))),
        ("新上市不標的 5 日改 10 日", lambda e: check_sync(exp=e), _m(EXP, ("len(d_) <= 5)", "len(d_) <= 10)"))),
        ("ETF 也呼叫 limit_flag", lambda e: check_sync(exp=e), _m(EXP, ("def limit_flag(", "_etf_lm = lambda c, ch: limit_flag(c, ch)\n\n\ndef limit_flag("))),
        ("刪一個名詞（ixr）", check_data, _m(HELP, (R["ixr"], ""))),
        ("mn 移到 chip 組", check_data, _m(HELP, (R["mn"], ""), (R["dtr"], R["dtr"] + R["mn"]))),
        ("pm 與 units 對調", check_data, _m(HELP, (R["units"] + R["pm"], R["pm"] + R["units"]))),
        ("ixr 加連結 #/compare", check_data, _m(HELP, ("沒有收錄。'],", "沒有收錄。', '看報酬率比較', '#/compare'],"))),
        ("sx 連結改 #/today/xyz", check_data, _m(HELP, ("'看類股指數', '#/today/flow'", "'看類股指數', '#/today/xyz'"))),
        ("roe 改成股東權益（和 renderBs 不一致）", check_sync, _m(HELP, ("本季底權益的平均", "本季底股東權益的平均"))),
        ("renderBs 負債比說明改了（名詞不變）", lambda s: check_sync(stk=s), _m(STK, ("季底的負債總計 ÷ 資產總計", "季底的負債 ÷ 資產"))),
        ("mnCard 改近 31 天", lambda s: check_sync(stk=s), _m(STK, ("'近 30 天'", "'近 31 天'"))),
        ("sxCard 改成不含上櫃", lambda a: check_sync(app=a), _m(APP, ("本站依成分股自算，含上櫃股票", "本站依成分股自算，不含上櫃股票"))),
        ("持股頁折溢價公式改了", lambda a: check_sync(app=a), _m(APP, ("持股日收盤 ÷ 每單位淨值 − 1", "每單位淨值 ÷ 持股日收盤 − 1"))),
        ("比較頁報酬指數說明改了", lambda c: check_sync(cmp=c), _m(CMP, ("把成分股的現金股利再投入指數計算", "把成分股的股利再投入計算"))),
        ("定義加「建議」", lambda h: check_words(h), _m(HELP, ("不含說明全文", "不含說明全文，建議"))),
        ("定義加「2027」", check_data, _m(HELP, ("目前是統一、群益", "2027 年前是統一、群益"))),
        ("#/help/代號 不捲動", check_page, _m(HELP, ("  if (id && back !== true) requestAnimationFrame(", "  if (0) requestAnimationFrame("))),
        ("helpHTML 改了程式", check_files, _m(HELP, ("名詞說明只描述算法與定義", "名詞說明只描述算法"))),
        ("help.js?v= 沒更新", lambda h: check_files(html=h), _m(HTML, ("help.js?v=" + V, "help.js?v=5c260c9a"))),
        ("https:// 多 1 個", lambda h: check_files(html=h), _m(HTML, ("</body>", '<a href="https://x.test/">x</a></body>'))),
        ("其他 ?v= 被改", lambda h: check_files(html=h), _m(HTML, ("app.css?v=089b4d6a", "app.css?v=00000000"))),
        ("README 行缺 49 個名詞", lambda r: check_docs(r), _m(README, ("49 個名詞", "48 個名詞"))),
        ("README 行寫到別的輪次", lambda r: check_docs(r), _m(README, ("- 第 57 輪名詞說明補齊：", "- 第 57 輪名詞說明補齊：同第 45 輪，"))),
        ("README 沒有測試指令", lambda r: check_docs(r), _m(README, (README_TEST, "python3 tests/test_iter57.py"))),
    ]
    for name, check, bad in rows:
        try:
            ok = check(bad) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
