"""第 86 輪（不連網、不連資料庫）：提示指令寫 python3（D562）、類股指數表鍵盤操作（D560）、月營收說明依去年實際月份（D573）、
泡泡圖日均差 0.0、未滿一年 ETF 配息率標示（D571，匯出 y1）。app.js、stock.js 片段取出在 node 執行，export.py 的 y1 兩行取出用假資料執行；
實際資料只依規則重算，不寫死代號與檔數（匯出前 latest.json 沒有 y1 時只算名單、不比對）。test_contrast 把原始碼改壞（反證），確認檢查會失敗。

  python3 tests/test_iter86.py
"""
import hashlib
import json
import os
import subprocess
import sys
import textwrap
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter75 as T75  # noqa: E402
from twstock import export  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, EXP, HTML, README, ITER = (SRC(p) for p in ("site/app.js", "site/stock.js", "twstock/export.py", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, WORDS = T56._grab, T56._node, T52._mut, T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
PY = ("twstock/health.py", "twstock/collectors/catchup.py", "twstock/collectors/history.py", "twstock/__main__.py")
NEW_CMD = ("可用 python3 -m twstock history --start {end} --end {end} --only balance --force 重抓", "請補抓：python3 -m twstock collect --catch-up --days {n}",
           "請執行 python3 -m twstock history --start {min(bad)} --end {max(bad)} ", "--only index --force，再執行 python3 -m twstock export",
           "   2. 更新程式後請執行一次 python3 -m twstock setup-db\\n", "請補抓：先執行 python3 -m twstock history --start {start}，",
           "網站資料請再執行 python3 -m twstock export", "（更早的缺口請用 python3 -m twstock history）", "例如：python3 -m twstock serve --port {args.port + 1}",
           'prog="python3 -m twstock"', "請先執行 <code>python3 -m twstock export</code>")
README44 = "指令在 Mac 用 `.venv/bin/python`，在 Windows 用 `.venv\\Scripts\\python`；Mac 沒有建立 `.venv` 時用 `python3`（程式印出的提示指令都寫 `python3 -m twstock`）："
README_T = "python3 tests/test_iter86.py                     # 第 86 輪測試（提示指令寫 python3、類股指數表鍵盤操作、月營收說明、日均差 0.0、未滿一年 ETF 配息率標示）"
Y1L = next(EXP[i:EXP.index("\n", EXP.index("\n", i) + 1) + 1] for i in [EXP.index('            if "dvc" in edv[code] and')])   # 匯出 y1 兩行
EXP_LATE = EXP.replace(Y1L, "").replace("eix.setdefault(k, i)\n", "eix.setdefault(k, i)\n" + Y1L)                                       # 反證：放到含息報酬鍵之後
Y1 = '<span class="sub2" title="掛牌未滿一年，近一年配息只含掛牌以來的配息">未滿一年</span>'
SXCARD = "a2a8d480"                                            # sxCard 整段（第 111 輪改過）


# ─── D562：提示指令（驗收 1～3）─────────────────────────────────────────
def check_cmd(srcs=None, app=APP, readme=README):
    s = srcs or {p: SRC(p) for p in PY}
    allpy = "\n".join(s.values()) + app
    doc_end = s["twstock/__main__.py"].index('"""', 3)                   # __main__ 模組說明不在此限（R421）
    return (all("python -m twstock" not in s[p] for p in PY[:3]) and "python -m twstock" not in s["twstock/__main__.py"][doc_end:]
            and all(c in allpy for c in NEW_CMD) and allpy.count("請執行一次 python3 -m twstock setup-db") == 6
            and "python -m twstock" not in app.split("\n", 1)[1] and "\n" + README44 + "\n" in readme)


def test_cmd():
    assert check_cmd()
    out = subprocess.run([sys.executable, "-m", "twstock", "--help"], cwd=ROOT, capture_output=True, text=True, timeout=60,
                         env={**os.environ, "DB_SERVER": "127.0.0.1,9"}).stdout
    assert out.startswith("usage: python3 -m twstock "), out[:80]


# ─── D560：類股指數表鍵盤（驗收 4～7；假 DOM，在 node 執行 renderToday 那 3 行）──────────────
def _kbd_src(app):
    a = app.index("\n", app.index("  $('#sxMore')?.addEventListener")) + 1
    return app[a:app.index("  $('#view').querySelectorAll('.sx th.sort').forEach(el => el.addEventListener('click'")]


def check_kbd(app=APP):
    o = _node("""const App = {}; let sec, els, focused = null, clicks = 0;
const has = (el, s) => /th\\.sort$/.test(s) ? el.tag === 'th' && 'k' in el.dataset : /\\[data-k\\]$/.test(s) ? 'k' in el.dataset
  : /\\[data-sx\\]$/.test(s) ? 'sx' in el.dataset : / th$/.test(s) ? el.tag === 'th' : false;
const mk = (d, tag) => ({ tag, dataset: d, tabIndex: -1, matches(s) { return s.split(', ').some(p => has(this, p)); }, click() { clicks++; renderToday(); }, focus() { focused = this; } });
const view = { querySelectorAll: s => els.filter(el => s.split(', ').some(p => has(el, p))) };
const $ = s => s === '#view' ? view : s === '#view .sx' ? sec : null;
function renderToday() { els = [mk({}, 'th'), mk({}, 'th'), mk({ k: 'p' }, 'th'), mk({ k: 'r5' }, 'th'), mk({ k: 'r20' }, 'th'), mk({ sx: '食品' }, 'tr'), mk({ sx: '鋼鐵' }, 'tr')];
  sec = { addEventListener(t, f) { if (t === 'keydown') sec.kd = f; } };
%s}
renderToday();
const key = (el, k) => { const e = { key: k, target: el, p: 0, preventDefault() { e.p = 1; } }; focused = null; const c0 = clicks; sec.kd(e);
  return [e.p, clicks - c0, focused ? (focused.dataset.k || focused.dataset.sx) + (els.includes(focused) ? '' : '舊') : null]; };
const out = { tab: els.map(e => +(e.tabIndex === 0)).join('') };
out.thEnter = key(els[3], 'Enter'); out.thSpace = key(els[4], ' '); out.trEnter = key(els[5], 'Enter'); out.trSpace = key(els[6], ' ');
out.other = key(els[2], 'a'); out.name = key(els[0], 'Enter'); out.btn = key(mk({}, 'button'), 'Enter');
focused = null; els[5].click(); out.mouse = [focused, App.sxFoc];
console.log(JSON.stringify(out));""" % _kbd_src(app))
    if o is None:
        return True
    if o == "ERR":
        return False
    return o == {"tab": "0011111", "thEnter": [1, 1, "r5"], "thSpace": [1, 1, "r20"], "trEnter": [1, 1, "食品"], "trSpace": [1, 1, "鋼鐵"],
                 "other": [0, 0, None], "name": [0, 0, None], "btn": [0, 0, None], "mouse": [None, None]}


def check_kbd_src(app=APP):
    k = _kbd_src(app)
    return (len(k.splitlines()) == 4 and SHA(_grab(app, "sxCard")) == SXCARD and "App.sxFoc" not in app.replace(k, "")
            and not any(w in k for w in T61.NODE14))


def test_kbd():
    assert check_kbd()
    assert check_kbd_src()


# ─── D573：月營收說明（驗收 8）──────────────────────────────────────────
CASES = {(11, (12,)): " 12 月只有去年，供參考", (9, (10, 11, 12)): " 10～12 月只有去年，供參考", (10, (11, 12)): " 11～12 月只有去年，供參考",
         (11, ()): " 12 月沒有資料", (4, ()): " 5～12 月沒有資料", (2, (1,)): " 3～12 月沒有資料", (12, (1, 5)): " 全年對照", (12, ()): "沒有資料",
         (9, (12,)): " 12 月只有去年，供參考", (9, (10, 12)): " 10～12 月只有去年，供參考", (8, (9, 10)): " 9～10 月只有去年，供參考"}


def _want(M, have):
    """R423 的獨立寫法：去年 M+1～12 月中有資料的第一個與最後一個月。"""
    rg = lambda a, b: f"{a} 月" if a == b else f"{a}～{b} 月"
    ext = [m for m in range(M + 1, 13) if m in have]
    if M == 12:
        return " 全年對照" if have else "沒有資料"
    return f" {rg(ext[0], ext[-1])}只有去年，供參考" if ext else f" {rg(M + 1, 12)}沒有資料"


def _rev_body(stk):
    a = stk.index("  const ext = Array.from")
    return stk[a:stk.index("\n", stk.index("  const yr =", a))]


def check_rev(stk=STK, cases=None):
    cases = cases or [(M, list(h)) for M, h in CASES]
    o = _node("const C = %s, out = []; for (const [M, h] of C) { const H = new Set(h), prev = m => H.has(m), months = Array.from({ length: M }, (_, i) => i + 1);\n%s;\nout.push(yr); }\nconsole.log(JSON.stringify(out));"
              % (json.dumps(cases), _rev_body(stk)))
    if o is None:
        return True
    return o != "ERR" and o == [_want(M, set(h)) for M, h in cases] and "同月營收；去年${yr}。年增是官方公布值" in stk and "～12 月只有去年" not in stk.replace(_rev_body(stk), "")


def test_rev():
    assert all(_want(M, set(h)) == w for (M, h), w in CASES.items())
    assert check_rev()
    real = []                                                  # 全部個股檔：最新營收月 M 與去年有資料的月份
    for p in sorted((ROOT / "site/data/stocks").glob("*.json")):
        rv = json.loads(p.read_text(encoding="utf-8")).get("revenue") or []
        if rv:
            Y, M = rv[-1][0], rv[-1][1]
            real.append((M, sorted({r[1] for r in rv if r[0] == Y - 1})))
    cases = sorted(set((M, tuple(h)) for M, h in real))
    assert check_rev(cases=[(M, list(h)) for M, h in cases])
    assert not any("12～12" in _want(M, set(h)) for M, h in cases)
    print(f"  月營收說明：{len(real):,} 檔、{len(cases)} 種組合")


# ─── 泡泡圖日均差（驗收 9）──────────────────────────────────────────────
def check_bubble(app=APP):
    line = next(l for l in app.splitlines() if "customdata: gs.map(g =>" in l)
    o = _node(_grab(app, "fmt") + "\n" + _grab(app, "sgn") + "\nconst amount = v => v, gs = [-0.049, -0.04, 0, 0.04, 0.049, 0.05, -0.05, -1.26].map(v => ({ name: 'x', frames: [[1, v, 0, 0]] })), k = 0;\nconst o = {"
              + line.strip() + "};\nconsole.log(JSON.stringify(o.customdata.map(r => r[2])));")
    if o is None:
        return True
    return o == [s + "億/天" for s in ("0.0", "0.0", "0.0", "0.0", "0.0", "+0.1", "-0.1", "-1.3")]


def test_bubble():
    assert check_bubble()


# ─── D571：匯出 y1（驗收 10、12）────────────────────────────────────────
def _y1_block(exp):
    a = exp.index("            edv[code] = etf_div_row(")
    return textwrap.dedent(exp[a:exp.index("            n_etf, kb_etf = ", a)])


def _run_y1(exp, first, last, dvc=True):
    ns = {"etf_div_row": lambda dv, t: {"dvd": "2026-11-20", "dvn": 1, "dvx": None, "dvc": 0.5} if dvc else {}, "E": {"prices": {"d": [first, "2026-06-01", last]}},
          "latest_date": date.fromisoformat(last), "code": "X", "edv": {}, "eev": {"X": []}, "sp": [], "etf_div_mult": lambda *x: {}, "etf_div_less": lambda *x: {}, "eix": {}, "EPF_KEYS": export.EPF_KEYS, "date": date, "timedelta": timedelta,
          "epf": [(k, None, 1.5, 2.5, None) for k in export.EPF_KEYS]}
    exec(_y1_block(exp), ns)
    return ns["edv"]["X"]


def check_y1(exp=EXP):
    try:
        r = {n: _run_y1(exp, *a) for n, a in {"364": ("2025-12-16", "2026-12-15"), "365": ("2025-12-15", "2026-12-15"), "閏年": ("2024-02-29", "2025-02-27"),
                                                "沒配息": ("2026-04-09", "2026-12-15", False), "老": ("2025-10-30", "2026-12-15")}.items()}
    except (ValueError, KeyError, NameError, SyntaxError):
        return False
    r, y1 = {n: list(v) for n, v in r.items()}, r["364"].get("y1")
    base = ["dvd", "dvn", "dvx", "dvc"]
    return (type(y1) is int and y1 == 1 and r["364"] == base + ["y1"] + list(export.EPF_KEYS.values()) and r["365"] == r["老"] == base + list(export.EPF_KEYS.values())
            and r["閏年"] == r["364"] and r["沒配息"] == list(export.EPF_KEYS.values()) and exp.count('edv[code]["y1"] = 1') == 1)


def test_y1_export():
    assert check_y1()


def test_y1_data():
    """實際資料：依 R425 從 etfp 重算名單；latest.json 已有 y1（匯出後）時要完全相同，且 y1 緊接 dvc。"""
    L = json.loads(SRC("site/data/latest.json"))
    t, rows, want = date.fromisoformat(L["date"]), L["etfs"]["rows"], set()
    for c, r in rows.items():
        E = json.loads(SRC(f"site/data/etfp/{c}.json"))
        d = E["prices"]["d"]
        assert ("dvc" in export.etf_div_row(E.get("dv", []), t)) == ("dvc" in r), c
        if "dvc" in r and date.fromisoformat(d[0]) > date.fromisoformat(d[-1]) - timedelta(days=365):
            want.add(c)
    got = {c for c, r in rows.items() if "y1" in r}
    if got:
        assert got == want, (sorted(got - want), sorted(want - got))
        assert all(rows[c]["y1"] == 1 and list(rows[c])[list(rows[c]).index("dvc") + 1] == "y1" for c in got)
        print(f"  y1：{len(got)} 檔，和規則重算相同")
    else:
        print(f"  ⏳ latest.json 尚未重新匯出，沒有 y1（依規則應有 {len(want)} 檔）")


# ─── 網站顯示（驗收 11）與檔案、文件、用詞（驗收 13、14）────────────────────────
def check_site(app=APP):
    lst, w = _grab(app, "renderEtf"), _grab(app, "etfWatchTable")
    return (f"fmt(r.dvr, 2) + '%' + (r.y1 ? '{Y1}' : dvmSub(r))" in lst and f"fmt(r.dvc / r.c * 100, 2) + '%' + (r.y1 ? '{Y1}' : '') : '--'" in w
            and app.count("r.y1 ? '<span") == 2)


def check_files(html=HTML):
    return all(f"{f}?v={SHA(SRC('site/' + f))}" in html for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")) and html.count("?v=") == 6


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: [i for i, l in enumerate(ls) if l.startswith(p)]
    r, n = at(rl, "- 第 86 輪待辦小項："), at(il, "- 第 86 輪（")
    return (README_T in rl and len(r) == len(n) == 1 and r[0] == at(rl, "- 第 85 輪自選與持股：")[0] + 1 and n[0] == at(il, "- 第 85 輪（")[0] + 1
            and all(s in rl[r[0]] for s in ("python3 -m twstock", "Tab", "空白鍵", "12～12", "0.05", "y1", "未滿一年")))


def check_words(txt=None):
    new = [l for s in (APP, STK, EXP) for l in s.splitlines() if "第 86 輪" in l or any(k in l for k in ("未滿一年", "sxFoc", "沒有資料`", "只有去年"))]
    s = txt or "\n".join(new + [README44] + [l for f in (README, ITER) for l in f.splitlines() if l.startswith(("- 第 86 輪", "python3 tests/test_iter86.py"))]
                         + [SRC("tests/test_iter86.py")])
    return sorted(w for w in WORDS if w in s)


def test_files_docs_words():
    assert check_site()
    assert check_files()
    assert check_docs()
    assert check_words() == [], check_words()


# ─── 反證：原始碼改壞，對應的檢查要失敗 ───────────────────────────────────
def test_contrast():
    rows = [
        ("health 留舊字", lambda s: check_cmd({**{p: SRC(p) for p in PY}, "twstock/health.py": s}), SRC("twstock/health.py"), "python3 -m twstock export", "python -m twstock export"),
        ("prog 沒改", lambda s: check_cmd({**{p: SRC(p) for p in PY}, "twstock/__main__.py": s}), SRC("twstock/__main__.py"), 'prog="python3 -m twstock"', 'prog="python -m twstock"'),
        ("網站提示沒改", lambda s: check_cmd(app=s), APP, "<code>python3 -m twstock export</code>", "<code>python -m twstock export</code>"),
        ("README 少一句", lambda s: check_cmd(readme=s), README, "；Mac 沒有建立 `.venv` 時用", "：Mac 沒有建立 `.venv` 時用"),
        ("Tab 停不到", check_kbd, APP, "el.tabIndex = 0", "el.tabIndex = -1"), ("空白鍵捲動頁面", check_kbd, APP, "{ e.preventDefault(); App.sxFoc", "{ App.sxFoc"),
        ("空白鍵沒反應", check_kbd, APP, "e.key === ' '", "e.key === 'Spacebar'"), ("焦點不放回", check_kbd, APP, "  if (App.sxFoc) {", "  if (0) {"),
        ("排序欄焦點錯", check_kbd, APP, "a = t.dataset.k ? 'k' : 'sx'", "a = 'sx'"), ("滑鼠也搶焦點", check_kbd, APP, "App.sxFoc = null;", ""),
        ("類股欄頭也停", check_kbd, APP, "querySelectorAll('.sx th.sort, .sx tr[data-sx]')", "querySelectorAll('.sx th, .sx tr[data-sx]')"),
        ("sxCard 被改", check_kbd_src, APP, "點一列看走勢，再點一次收起", "點一列看走勢"),
        ("不看去年月份", check_rev, STK, ".filter(prev)", ""), ("一律寫到 12 月", check_rev, STK, "rg(ext[0], ext[ext.length - 1])", "rg(ext[0], 12)"),
        ("同月寫 N～N", check_rev, STK, "a === b ? `${a} 月`", "0 ? `${a} 月`"), ("12 月整年沒有仍寫全年", check_rev, STK, "(months.some(prev) ? ' 全年對照' : '沒有資料')", "' 全年對照'"),
        ("沒有資料不寫", check_rev, STK, " : ` ${rg(M + 1, 12)}沒有資料`", " : ''"),
        ("日均差不歸零", check_bubble, APP, "sgn(Math.abs(f[1]) < 0.05 ? 0 : f[1], 1)", "sgn(f[1], 1)"), ("0.05 也歸零", check_bubble, APP, "Math.abs(f[1]) < 0.05 ?", "Math.abs(f[1]) <= 0.05 ?"),
        ("剛好一年也標", check_y1, EXP, '[0]) > date.fromisoformat(E["prices"]["d"][-1]) - timedelta(days=365)', '[0]) >= date.fromisoformat(E["prices"]["d"][-1]) - timedelta(days=365)'),
        ("沒配息也標", check_y1, EXP, 'if "dvc" in edv[code] and ', "if "), ("y1 放最後", check_y1, EXP_LATE, "", ""),
        ("寫 true", check_y1, EXP, 'edv[code]["y1"] = 1 ', 'edv[code]["y1"] = True '),
        ("列表不標", check_site, APP, "fmt(r.dvr, 2) + '%' + (r.y1 ?", "fmt(r.dvr, 2) + '%' + (0 ?"), ("自選 -- 也標", check_site, APP, "(r.y1 ? '" + Y1 + "' : '') : '--'", ": '--') + (r.y1 ? '" + Y1 + "' : '')"),
        ("app.js 版本沒更新", check_files, HTML, SHA(APP), "00f83003"), ("stock.js 版本沒更新", check_files, HTML, SHA(STK), "8af1bbbf"),
        ("README 少測試行", check_docs, README, README_T, ""), ("輪次紀錄少一行", lambda s: check_docs(README, s), ITER, "- 第 86 輪（", "- 第 86 輪 "),
    ]
    if _node("console.log(1)") is None:
        rows = [r for r in rows if r[1] not in (check_kbd, check_rev, check_bubble)]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (IndexError, KeyError, TypeError, ValueError, StopIteration):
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
