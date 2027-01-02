"""第 60 輪（不連網、不連資料庫）：選股「上市（櫃）未滿 N 年」與「上市櫃日期」欄（F60-1）、自選事件卡重大訊息不斷行（F60-2，D290）。
匯出測 SCREEN_KEYS 與 screen 列的 ld 那一行；畫面取出 app.js 的函式在 node 執行（沿用 test_iter35／56 的 harness，node 14 可跑），
滿幾年和 stock.js 的 coYears 交叉比對（含 2/29）。檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter60.py
"""
import ast
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter34 as T34  # noqa: E402
import test_iter35 as T35  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter55 as T55  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, HTML, README, ITER = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _grab_py, _node, _mut = T35._grab, T52._grab_py, T56._node, T52._mut
H = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
WORDS = {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "亮點", "建議", "低估", "高估", "便宜", "價值陷阱",
         "穩定配息", "划算", "填息機率", "貼息", "存股", "配息穩定", "高息", "攤平", "加碼", "解套", "回本", "套牢", "停損", "停利", "目標價", "獲利了結",
         "熱", "冷", "過熱"} | T55.ADVICE | {"新股行情", "蜜月", "題材", "潛力"}

# ─── 程式逐字（02-pm.md 二之一）────────────────────────────────────
KEY_LINE = '               "ld",                                                                                  # 第 60 輪 F60-1：上市（櫃）日期\n'
ROW_LINE = '                        "ld": str(listed[code]) if code in listed else None,                # 第 60 輪 F60-1\n'
JS_ROW = ("  if (x.ld && S) { x.lda = Math.round((Date.parse(S.d) - Date.parse(x.ld)) / 864e5); x.ly = S.d.slice(0, 4) - x.ld.slice(0, 4) - (S.d.slice(5) < x.ld.slice(5) ? 1 : 0); }"
          "   // 第 60 輪 F60-1（R167）：上市天數、滿幾年（相對選股資料日，算法同 stock.js 的 coYears）\n")
JS_COL = ("  ld: ['上市櫃日期', x => x.lda, (v, x) => x.ld.replace(/-/g, '/') + '<span class=\"sub2\">' + (x.ly >= 1 ? '滿 ' + x.ly + ' 年' : '未滿 1 年') + '</span>', 1],"
          "   // 第 60 輪 F60-1：排序 = 上市天數，少的在前\n")
JS_COND = ("  { id: 'lyr', g: '基本面', label: '上市（櫃）未滿 {v} 年', opts: [1, 2, 3, 5], def: 1, f: (x, v) => isNum(x.ly) && x.ly < v, cols: ['ld'], "
           "title: '官方上市、上櫃日期（目前所在市場）；轉換市場（例如櫃轉市）以轉換後的日期起算；滿幾年以選股資料日計算，算法同個股頁公司資料卡' },"
           "   // 第 60 輪 F60-1（R167～R169）\n")
NOCOLOR = "['s', 'fs', 'ts', 'nh', 'nl', 'rh', 'r3', 'vr', 'dtr', 'dtr20', 'dtl', 'a20', 'sr', 'mu', 'ld', 'pe', 'pb', 'hd', 'nx', 'mn', 'pbp', 'gm', 'eh', 'roe', 'dr', 'lb', 'lp', 'mc', 'to', 'dvs']"
HASH_PY = {"profile_export": "b41dcac53541", "co_note": "02f6ca87414b", "_load_profile": "3db1e1a51306", "div_screen": "94d75e61cd81"}   # 改前（HEAD a0f245c）
HASH_JS = {"SCREEN_PRESETS": "7ba92f927172", "SCREEN_GROUPS": "80799e6d4d8c", "SCREEN_DEFAULT": "0e662981aefc", "scrParse": "914941b57816", "scrQuery": "276258c1b2c3"}
WATCH_OLD = "a09085e09046"   # 改前自選事件卡重大訊息那一行的 sha1
SELECTS = 71                 # export.py 的 "SELECT" 個數；第 179 輪法人日多 2 個子查詢（QA179-1）；第 295 輪除權息預告 1 個


# ─── 匯出（驗收 1、2）─────────────────────────────────────────────
def _keys(src):
    i = src.index("SCREEN_KEYS = (")
    return ast.literal_eval(src[i + len("SCREEN_KEYS = "):src.index(")", i) + 1])


def check_keys(src=EXP):
    k = _keys(src)
    return (KEY_LINE in src and k.count("ld") == 1 and k.index("ld") == k.index("dvk") + 1 and k.index("dtr") == k.index("ld") + 1
            and k[-2:] == ("roe", "dr") and k == export.SCREEN_KEYS)


def check_row_py(src=EXP):
    i = src.index("                        **div_screen(")
    nxt = src[src.index("\n", i) + 1:]
    if not (nxt.startswith(ROW_LINE) and nxt[len(ROW_LINE):].startswith('                        "dtr": (dts or {}).get("r")')):
        return False
    m = re.search(r'^\s*"ld": (.*?),\s+# 第 60 輪', src, re.M)
    f = lambda listed, code: eval(m.group(1), {}, {"listed": listed, "code": code})
    L = {"2330": date(1994, 9, 5), "7889": date(2026, 12, 1)}
    return (f(L, "2330") == "1994-09-05" and f(L, "7889") == "2026-12-01" and f(L, "0000") is None and all(type(f(L, c)) is str for c in L)
            and all(H(_grab_py(src, n)) == h for n, h in HASH_PY.items()) and src.count("SELECT") == SELECTS)


def test_export():
    assert check_keys() and check_row_py()


# ─── 前端 screenRow（驗收 7～10）──────────────────────────────────
LDS = ["2024-12-03", "2025-12-02", "2025-12-03", "2026-12-01", "1994-09-05", "2024-02-29", "2000-02-29", "1962-02-09", "2026-03-01", "2026-12-03"]
TS = ["2026-12-02", "2025-02-28", "2026-02-28", "2028-02-29", "2028-03-01", "2027-02-28"]


def check_row(app=APP, stk=STK, text=True):
    if text and not (JS_ROW in app and app.index("  if (n && (n[1] === '息'") < app.index(JS_ROW) < app.index("  if (x.mnr && App.latest?.mn) x.mna")):
        return False
    o = _node("\n".join(_grab(app, n) for n in T35.NAMES) + "\n" + T35.HEAD + T34._grab(stk, "coYears") + "\n" + """
const LDS = %s, TS = %s, out = { y: [], c: [], d: [] };
for (const t of TS) for (const d of LDS) { const x = screenRow('A', { c: 1, ld: d }, { d: t, rows: {} }); out.y.push(x.ly); out.c.push(coYears(d, t)); out.d.push(x.lda); }
out.none = [screenRow('A', { c: 1 }, { d: '2026-12-02', rows: {} }), screenRow('A', { c: 1, ld: null }, { d: '2026-12-02', rows: {} }),
  screenRow('A', { c: 1 }, { d: '2026-12-02', rows: { A: { ld: null } } }), screenRow('A', { c: 1, ld: '2024-12-03' }, null)].map(x => 'lda' in x || 'ly' in x);
out.rows = screenRow('A', { c: 1 }, { d: '2026-12-02', rows: { A: { ld: '2026-12-01' } } }).lda;
delete App.latest; out.noL = screenRow('A', { c: 1, ld: '2024-12-03' }, { d: '2026-12-02', rows: {} }).ly;
console.log(JSON.stringify(out));""" % (json.dumps(LDS), json.dumps(TS)))
    if o is None:
        return True
    if o == "ERR":
        return False
    n = len(LDS)
    y0, d0 = o["y"][:n], o["d"][:n]                                         # 基準日 2026-12-02
    feb = {t: o["y"][TS.index(t) * n + LDS.index("2024-02-29")] for t in TS}
    return (o["y"] == o["c"]                                                  # 10 個日期 × 6 個基準日與 coYears 完全相同
            and y0[:5] == [1, 1, 0, 0, 32] and d0[:5] == [729, 365, 364, 1, 11776] and y0[-1] == -1 and d0[-1] == -1   # 上市日晚於資料日（二之六）
            and [feb[t] for t in ("2025-02-28", "2026-02-28", "2028-02-29", "2028-03-01")] == [0, 1, 4, 4]   # 2/29 上市：平年以 3/1 起算
            and o["none"] == [False, False, False, False] and o["rows"] == 1 and o["noL"] == 1)


# ─── 欄位、上色、條件（驗收 11～16）────────────────────────────────
def check_col(app=APP, text=True):
    if text and not (JS_COL in app and app.index("  mn: ['重大訊息'") < app.index(JS_COL) < app.index("  mc: ['市值'")):
        return False
    o = _node("\n".join(_grab(app, n) for n in T35.NAMES) + "\n" + T35.HEAD + """
const [h, g, f, dir] = SCR_COLS.ld, S = { d: '2026-12-02', rows: {} };
console.log(JSON.stringify([h, dir, SCR_COLS.ld.length, ...['2026-12-01', '2024-12-03', '1994-09-05', '2025-12-03'].map(d => { const x = screenRow('A', { c: 1, ld: d }, S); return [g(x), f(g(x), x)]; }),
  g(screenRow('A', { c: 1 }, S)) === undefined]));""")
    if o is None:
        return True
    return (o != "ERR" and o[:3] == ["上市櫃日期", 1, 4] and o[3] == [1, '2026/12/01<span class="sub2">未滿 1 年</span>']
            and o[4] == [729, '2024/12/03<span class="sub2">滿 1 年</span>'] and o[5] == [11776, '1994/09/05<span class="sub2">滿 32 年</span>']
            and o[6] == [364, '2025/12/03<span class="sub2">未滿 1 年</span>'] and o[7] is True)


def check_color(app=APP):
    m = re.search(r"\.includes\(k\) \|\| k === 'dv' \? '' : cls\(v\)", app)
    return app[app.rindex("[", 0, m.start()):m.start()] == NOCOLOR and T56.check_color(app)


def check_cond(app=APP, text=True):
    if text and not check_cond_text(app):
        return False
    line = re.search(r"^  \{ id: 'lyr', .*\},(?=   // )", app, re.M).group(0)                # 執行（可能改壞的）原始碼中的條件
    o = _node("\n".join(_grab(app, n) for n in ("isNum", "scrParse", "scrQuery")).replace("const scrQuery", "const SCREEN_CONDS = [\n" + line + "\n];\nconst scrQuery") + """
const c = SCREEN_CONDS[0], X = [{ ly: 0 }, { ly: 1 }, { ly: 4 }, { ly: -1 }, { ly: null }, {}, { ly: '0' }];
console.log(JSON.stringify([[1, 2, 3, 5].map(v => X.map(x => c.f(x, v))), scrParse('lyr=2'), scrQuery({ lyr: 1 }), c.def, c.g, c.opts, c.cols, c.label]));""")
    if o is None:
        return True
    F, T = False, True
    return (o != "ERR" and o[0] == [[T, F, F, T, F, F, F], [T, T, F, T, F, F, F], [T, T, F, T, F, F, F], [T, T, T, T, F, F, F]]
            and o[1:] == [{"lyr": 2}, "lyr=1", 1, "基本面", [1, 2, 3, 5], ["ld"], "上市（櫃）未滿 {v} 年"])


def check_cond_text(app=APP):
    if not (JS_COND in app and T56.COND in app):
        return False
    ix = [app.index(f"  {{ id: '{c}', g: '基本面'") for c in ("dvr", "nxd", "mnd", "lyr", "pb")]
    if ix != sorted(ix) or app[app.index(T56.COND) + len(T56.COND):].split("\n", 1)[0] + "\n" != JS_COND:
        return False
    return all(H(_grab(app, n)) == h for n, h in HASH_JS.items())


def test_screen():
    assert check_row() and check_col() and check_color() and check_cond()


# ─── 自選事件卡（驗收 21、22；D290）────────────────────────────────
def check_watch(app=APP):
    line = [l for l in app.splitlines() if "重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）</span>" in l]
    return (len(line) == 1 and T56.MNR in line[0] and line[0].count(' nw">') == 1
            and H(line[0].replace('<span class="small nw">重大訊息', '<span class="small">重大訊息')) == WATCH_OLD and T56.check_watch(app))


def test_watch():
    assert check_watch()


# ─── 實際資料（驗收 3～5；PG export 之前沒有 ld → 略過）──────────────────
def test_data():
    p = ROOT / "site" / "data" / "screen.json"
    if not p.exists():
        return
    S = json.loads(p.read_text(encoding="utf-8"))
    if "ld" not in S:
        print("  （screen.json 還沒有 ld，略過）")
        return
    ld = S["ld"]
    assert len(ld) == len(S["codes"]) and all(x is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) for x in ld)
    bad = []
    for c, x in zip(S["codes"], ld):
        f = ROOT / "site" / "data" / "stocks" / f"{c}.json"
        if f.exists() and (json.loads(f.read_text(encoding="utf-8")).get("co") or {}).get("l") != x:
            bad.append(c)
    assert not bad, bad[:10]
    print(f"  screen.json {S['d']}：ld {len(ld)} 格、null {ld.count(None)}；和個股 co.l 相同")


# ─── 檔案、node 14、用詞、文件（驗收 24、26～28）─────────────────────────
def check_files(app=APP, html=HTML):
    v = re.search(r'app\.js\?v=(\w+)"', html).group(1)
    return (v == hashlib.sha1(app.encode()).hexdigest()[:8] and html.count("https://") == 2
            and all(f"{n}?v={h}" in html and hashlib.sha1((ROOT / "site" / n).read_bytes()).hexdigest()[:8] == h
                    for n, h in (("app.css", "089b4d6a"), ("stock.js", "002f3f82"), ("tools.js", "fa7b3e1a"), ("help.js", "5ecbb70c"), ("compare.js", "cb27dc20"))))


def _new_text(exp=EXP, app=APP, readme=README):
    seg = [l for s in (exp, app) for l in s.splitlines() if "第 60 輪" in l]
    seg += [l for l in readme.splitlines() if l.startswith("- 第 60 輪選股") or l.startswith("python3 tests/test_iter60.py")]
    return "\n".join(seg)


def check_words(exp=EXP, app=APP, readme=README):
    seg = _new_text(exp, app, readme)
    bad = [w for w in WORDS if w in seg]
    if any(x in seg for x in (".at(", "replaceAll", "||=", "&&=", "??=")):
        bad.append("node14")
    if seg.count("第 60 輪") != 7:                  # export 2 行、app.js 3 行、README 2 行
        bad.append("行數")
    return bad


README_CMD = "python3 tests/test_iter60.py                     # 第 60 輪測試（選股上市（櫃）未滿 N 年、上市櫃日期欄、自選卡重大訊息不斷行）"
README_LINE = ("- 第 60 輪選股「上市（櫃）未滿 N 年」：匯出時 `screen.json` 多一欄 `ld`（官方上市、上櫃日期，取自第 59 輪的 `company_profile`；沒有資料時為 null；"
               "不新增資料表、不發外部請求、不改收集）。網站：選股「基本面 › 上市（櫃）未滿 1／2／3／5 年」與「上市櫃日期」欄（日期與「滿 N 年」，以選股資料日計算，"
               "算法同個股頁公司資料卡；按欄名排序時上市天數少的在前；不上漲跌色）。官方日期是目前所在市場的日期，轉換市場（例如櫃轉市）以轉換後的日期起算。"
               "另外，自選頁事件卡的「重大訊息 N 則（最近 M/D）」不在中間斷行。")


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    lines = README.splitlines()
    assert README_CMD in lines and lines[lines.index(README_CMD) - 1].startswith("python3 tests/test_iter59.py")
    assert README_LINE in lines and lines[lines.index(README_LINE) - 1].startswith("- 第 59 輪")
    assert "- 第 60 輪（2026-12-03 使用者照建議選 F59-延伸d 選股上市（櫃）未滿 N 年＋D290，五角色）" in ITER


# ─── 反證（02-pm.md 二之十二）─────────────────────────────────────
def test_contrast():
    row = "x.ly = S.d.slice(0, 4) - x.ld.slice(0, 4) - (S.d.slice(5) < x.ld.slice(5) ? 1 : 0); }"
    rows = [
        ("ld 不在 SCREEN_KEYS", check_keys, EXP, KEY_LINE, ""),
        ("ld 放到 roe、dr 之後", check_keys, EXP, KEY_LINE + '               "dtr", "dtr20", "dtl",                                                                 # 第 55 輪\n               "roe", "dr")',
         '               "dtr", "dtr20", "dtl",                                                                 # 第 55 輪\n               "roe", "dr", "ld")'),
        ("拿掉 str()", check_row_py, EXP, '"ld": str(listed[code]) if', '"ld": listed[code] if'),
        ("沒有 ld 時輸出空字串", check_row_py, EXP, "if code in listed else None,", "if code in listed else '',"),
        ("改了 profile_export", check_row_py, EXP, '        if l is not None:\n            listed[code] = l', '        if l:\n            listed[code] = l'),
        ("ly 月日比較 < 改 <=（週年當天算錯）", lambda a: check_row(a, text=False), APP, "(S.d.slice(5) < x.ld.slice(5) ? 1 : 0)", "(S.d.slice(5) <= x.ld.slice(5) ? 1 : 0)"),
        ("ly 只做年相減", lambda a: check_row(a, text=False), APP, row, "x.ly = S.d.slice(0, 4) - x.ld.slice(0, 4); }"),
        ("lda 正負號相反", lambda a: check_row(a, text=False), APP, "Math.round((Date.parse(S.d) - Date.parse(x.ld)) / 864e5)", "Math.round((Date.parse(x.ld) - Date.parse(S.d)) / 864e5)"),
        ("S 為 null 時拋錯", lambda a: check_row(a, text=False), APP, "if (x.ld && S) { x.lda", "if (x.ld) { x.lda"),
        ("lda 沒四捨五入（日光節約、時區）", lambda a: check_row(a, text=False), APP, "x.lda = Math.round((Date.parse(S.d) - Date.parse(x.ld)) / 864e5);", "x.lda = Math.floor((Date.parse(S.d) - Date.parse(x.ld) - 1) / 864e5);"),
        ("screenRow 那行註解改字（逐字）", check_row, APP, "算法同 stock.js 的 coYears）", "算法同 coYears）"),
        ("screenRow 那行移到 mna 之後", check_row, APP, JS_ROW + "  if (x.mnr && App.latest?.mn) x.mna", "  if (x.mnr && App.latest?.mn) x.mna"),
        ("第二行 >= 1 改 > 1", lambda a: check_col(a, text=False), APP, "(x.ly >= 1 ? '滿 '", "(x.ly > 1 ? '滿 '"),
        ("排序方向改 -1", lambda a: check_col(a, text=False), APP, "'未滿 1 年') + '</span>', 1],", "'未滿 1 年') + '</span>', -1],"),
        ("欄名改字", lambda a: check_col(a, text=False), APP, "ld: ['上市櫃日期'", "ld: ['上市日期'"),
        ("ld 欄放到 mc 之後", check_col, APP, JS_COL + "  mc: ['市值', x => x.mc, v => fmt(v, v >= 100 ? 0 : 1) + '億'],", "  mc: ['市值', x => x.mc, v => fmt(v, v >= 100 ? 0 : 1) + '億'],\n" + JS_COL.rstrip("\n")),
        ("'ld' 不在不上色清單", check_color, APP, "'sr', 'mu', 'ld', 'pe',", "'sr', 'mu', 'pe',"),
        ("lyr 的 title 改字（逐字）", check_cond_text, APP, "算法同個股頁公司資料卡' },", "' },"),
        ("f 的 < 改 <=", lambda a: check_cond(a, text=False), APP, "isNum(x.ly) && x.ly < v", "isNum(x.ly) && x.ly <= v"),
        ("f 拿掉 isNum（null 被當 0）", lambda a: check_cond(a, text=False), APP, "f: (x, v) => isNum(x.ly) && x.ly < v", "f: (x, v) => x.ly < v"),
        ("lyr 放到 pb 之後", check_cond_text, APP, JS_COND + "  { id: 'pb', g: '基本面', label: '淨值比 ≤ {v}', opts: [1, 1.5, 2], def: 1, val: true,",
         "  { id: 'pb', g: '基本面', label: '淨值比 ≤ {v}', opts: [1, 1.5, 2], def: 1, val: true,"),
        ("沒有 lyr 條件", check_cond_text, APP, JS_COND, ""),
        ("預設改成 2 年", lambda a: check_cond(a, text=False), APP, "opts: [1, 2, 3, 5], def: 1,", "opts: [1, 2, 3, 5], def: 2,"),
        ("改了 SCREEN_DEFAULT", check_cond_text, APP, "const SCREEN_DEFAULT = { xd: 1, xn: 1, xc: 1, o: 'tv' };", "const SCREEN_DEFAULT = { xd: 1, xn: 1, xc: 1, o: 'tv', lyr: 1 };"),
        ("D290 的 nw 拿掉", check_watch, APP, '<span class="small nw">重大訊息', '<span class="small">重大訊息'),
        ("?v= 沒更新", lambda h: check_files(APP, h), HTML, "app.js?v=", "app.js?v=0"),
        ("用詞（清單中的任一詞）", lambda a: check_words(EXP, a) == [], APP, "以轉換後的日期起算；", f"以轉換後的日期起算，{sorted(WORDS)[0]}；"),
        ("用詞（R172 題材）", lambda a: check_words(EXP, a) == [], APP, "'未滿 1 年') + '</span>', 1],   // 第 60 輪 F60-1：", "'未滿 1 年') + '</span>', 1],   // 第 60 輪 F60-1：題材；"),
        ("node 14 不支援 replaceAll", lambda a: check_words(EXP, a) == [], APP, "x.ld.replace(/-/g, '/')", "x.ld.replaceAll('-', '/')"),
    ]
    for name, check, src, old, new in rows:
        bad = _mut(src, old, new)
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
