"""第 66 輪（不連網、不連資料庫）：主動 ETF 相關用詞改字（F66-1）、個股頁頁首「暫停先賣後買」標籤（F66-2）。
改前原始碼由現行原始碼把本輪改動換回去重建，雜湊須等於改前 app.js、stock.js；頁首標籤列（.tags）取出後在 node 執行（node 14 可跑）。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter66.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter65 as T65  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README, ITER = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, SHA, WORDS = T65._grab, T65._node, T65._mut, T65.SHA, T65.WORDS
OLD = {"app.js": "34eb009e", "stock.js": "96757972"}          # 改前
NEW = {"app.js": "acde7843", "stock.js": "049b4b33"}          # 本輪套用後
KEEP_V = {"app.css": "d4f6f660", "tools.js": "ce86a72b", "help.js": "8a292183", "compare.js": "b074f386"}

# ─── 逐字（02-pm.md 二之一）──────────────────────────────────────────
A_PAIRS = [   # (改前, 改後)，site/app.js
    ('title="風險檢查，不是買進訊號"', 'title="風險檢查，不是買賣訊號"'),
    ("申購的資金會被動買進股票，", "申購的資金會被動地用來增加持股，"),
    ("申購的資金會由經理人買進股票，所以多檔單位數同時增加的日子，「合計加碼」會偏多，", "申購的資金會由經理人用來增加持股，所以多檔單位數同時增加的日子，「合計增持」會偏多，"),
    ("tbl('主動 ETF 合計加碼', R.buy)}${tbl('主動 ETF 合計減碼', R.sell)", "tbl('主動 ETF 合計增持', R.buy)}${tbl('主動 ETF 合計減持', R.sell)"),
    ("[['合計加碼', R.buy], ['合計減碼', R.sell]]", "[['合計增持', R.buy], ['合計減持', R.sell]]"),
    ("申購進來的資金由經理人買進股票，所以<b>申購多的日子加碼會偏多</b>、贖回多的日子減碼會偏多。", "申購進來的資金由經理人用來增加持股，所以<b>申購多的日子增持會偏多</b>、贖回多的日子減持會偏多。"),
    ("多半是跟著申購買進；", "多半是跟著申購增持；"),
]
S_PAIR = ("經理人會用申購資金加碼，", "經理人會用申購資金增持，")
IND = "grpTag('industry', data.industry, esc(data.industry))}" + (   # 第 271 輪：暫停／恢復交易、停資停券標籤插在前面
    r'''${halt ? `<a class="pill-nx pill" href="#/stock/${code}/mn">${md(halt[1])} 起${halt[0]}交易</a>` : ''}${noMg ? `<a class="pill" href="#/stock/${code}/chip" title="次一營業日的官方註記">${noMg}</a>` : ''}''')
TAG = ("${data.dt?.ns ? `<a class=\"pill\" href=\"#/stock/${code}/chip\" title=\"${md(data.dt.d)} 當沖名單註記暫停先賣後買（例如停止過戶前 5 個營業日），"
       "當天只能先買後賣的當沖\">暫停先賣後買 ${md(data.dt.d)}</a>` : ''}")
TITLE = "{} 當沖名單註記暫停先賣後買（例如停止過戶前 5 個營業日），當天只能先買後賣的當沖"
R_PAIRS = [   # README.md 223、224
    ("申購的資金由經理人買進股票，**申購多的日子加碼會偏多**（例：2026-11-04 00982A 單位數 +2.23%，31 檔加碼中 24 檔",
     "申購的資金由經理人用來增加持股，**申購多的日子增持會偏多**（例：2026-11-04 00982A 單位數 +2.23%，31 檔增持中 24 檔"),
    ("今日頁另有加碼、減碼前 5 名小卡", "今日頁另有增持、減持前 5 名小卡"), ("列出合計加碼、減碼各 20 名", "列出合計增持、減持各 20 名"),
    ("不列入加減碼排行", "不列入增持、減持排行"), ("合計加碼會偏多", "合計增持會偏多"),
]
KEEP_W = [("site/index.html", "不構成投資建議", 1), ("site/app.js", "篩選結果只是條件的機械比對，不是投資建議", 1), ("site/app.js", "不是投資建議", 1),
          ("site/app.js", "非投資建議", 1), ("site/stock.js", "不是投資建議", 1), ("site/stock.js", "不代表股價便宜", 2), ("site/tools.js", "不提供投資建議", 1)]
README_T = "python3 tests/test_iter66.py                     # 第 66 輪測試（既有用詞改字、個股頁暫停先賣後買標籤）"
README_R = ("- 第 66 輪網站小項整理：主動 ETF 相關說明與表頭的用詞改成「增持／減持」「用來增加持股」（今日頁小卡、主動 ETF 彙總、持股頁、個股頁主動 ETF 持有卡、選股說明），"
            "選股頁風險檢查按鈕的提示改成「不是買賣訊號」；個股頁頁首標籤列在產業（ETF）標籤之後加「暫停先賣後買 M/D」標籤（最新一天官方當沖名單有註記時才出現，"
            "日期 = 當沖資料日，點了到籌碼分頁）。資料取自既有個股 JSON 的 dt.ns，不改匯出、不需重新 export。")
ITER_H = "- 第 66 輪（2026-12-05 自動多輪選網站小項整理：既有用詞、F55-延伸d 暫停先賣後買標籤、待辦清理，五角色）。"
BAD = ("買進", "加碼", "減碼")


def old_src(app, stk):
    """把本輪改動換回改前（每處必須正好 1 次）。"""
    for a, b in A_PAIRS:
        assert app.count(b) == 1, b
        app = app.replace(b, a)
    for a, b in (S_PAIR, ("", TAG)):
        assert stk.count(b) == 1, b
        stk = stk.replace(b, a)
    return app, stk


# ─── 改字（驗收 1～7）────────────────────────────────────────────────
def check_text(app=APP, stk=STK, others=None):
    others = others if others is not None else [SRC(f"site/{n}") for n in ("index.html", "tools.js", "help.js", "compare.js")]
    return (all(app.count(b) == 1 and a not in app for a, b in A_PAIRS) and stk.count(S_PAIR[1]) == 1 and S_PAIR[0] not in stk
            and not [w for s in [app, stk] + others for w in BAD if w in s])


def check_keep(app=APP, stk=STK):
    src = {"site/app.js": app, "site/stock.js": stk}
    return all((src.get(p) or SRC(p)).count(w) == n for p, w, n in KEEP_W)


def check_old(app=APP, stk=STK, strict=None):
    """改前重建：整檔雜湊 = 改前（現行檔 = 本輪套用後時才比，之後輪次改到其他地方自動不比）；改到的行正好是 PM 列的行。"""
    try:
        oa, os_ = old_src(app, stk)
    except AssertionError:
        return False
    if strict is None:
        strict = SHA(app) == NEW["app.js"] and SHA(stk) == NEW["stock.js"]
    if not strict:
        return True
    diff = lambda x, y: [i + 1 for i, (p, q) in enumerate(zip(x.splitlines(), y.splitlines())) if p != q]
    return (SHA(oa) == OLD["app.js"] and SHA(os_) == OLD["stock.js"] and diff(oa, app) == [1479, 1494, 1644, 1657, 1667, 1714]
            and diff(os_, stk) == [320, 337])


# ─── 頁首標籤（驗收 8～14）：取出 .tags 在 node 執行 ─────────────────────────
HEAD_JS = r"""
const App = { latest: { date: '2026-12-04', groups: { industry: [{ name: '電子零組件' }] }, holdings: { '00981A': {} } } };
const head = (data, code, E) => { try { return `%s`; } catch (e) { return 'ERR'; } };
const n = (d, t, c) => ({ d, t, c }), ns = d => ({ d, ns: 1, ra: [1] });
console.log(JSON.stringify([
  head({ market: 'TWSE', industry: '電子零組件', nx: [n('2026-12-08', '息', 5)], dt: ns('2026-12-04') }, '4912', false),
  head({ market: 'TPEx', industry: '半導體', dt: ns('2026-12-01') }, '4749', false),
  head({ market: 'TWSE', industry: '半導體', nx: [n('2026-12-10', '息', 6)] }, '2330', false),
  head({ market: 'TWSE', industry: '半導體', dt: { d: '2026-12-04', ra: [1] } }, '2330', false),
  head({ market: 'TWSE', industry: '半導體', dt: { d: '2026-12-04', ns: 0 } }, '2330', false),
  head({ market: 'TWSE', industry: null, dt: ns('2026-12-04') }, '00946', { n: 'x' }),
  head({ market: 'TWSE', industry: null, dt: ns('2026-12-04') }, '00981A', { n: 'x' }),
  head({ market: 'TPEx', industry: '航運', alerts: [{ t: 'notice', a: '2026-12-03', r: 'x' }], nx: [n('2026-12-07', '權', 0)], dt: ns('2026-12-04') }, '2646', false)]));"""
PILL = re.compile(r'<(a|span) class="([^"]*)"([^>]*)>(.*?)</\1>', re.S)


def _tags(stk):
    a = stk.index('<div class="tags">')
    seg = stk[a:stk.index("            ${tagFold(", a)]
    js = "const IR = [], halt = null, noMg = '';\n" + "\n".join(_grab(APP, f) for f in ("esc", "md", "nxKind")) + "\n" + "\n".join(_grab(stk, f) for f in ("dfmt", "nxText", "nxTag", "GRP_NM", "grpTag"))
    o = _node(js + HEAD_JS.replace("%s", seg))
    if o in (None, "ERR"):
        return o
    return [h if h == "ERR" else [(c, dict(re.findall(r'(\w+)="([^"]*)"', at)), t) for _, c, at, t in PILL.findall(h)] for h in o]


def check_tag(stk=STK):
    o = _tags(stk)
    if o is None:
        return True
    if o == "ERR" or "ERR" in o:
        return False
    txt = [[t for _, _, t in x] for x in o]
    pause = lambda x, code, d: [(c, at) for c, at, t in x if t.startswith("暫停")] == [("pill", {"href": f"#/stock/{code}/chip", "title": TITLE.format(d)})]
    head = stk[stk.index('<div class="tags">'):stk.index("${tagFold(")]
    return (txt[0] == ["即將除息 12/08・每股 5 元", "上市", "電子零組件", "暫停先賣後買 12/04"] and pause(o[0], "4912", "12/04")
            and txt[1] == ["上櫃", "半導體", "暫停先賣後買 12/01"] and pause(o[1], "4749", "12/01")
            and txt[2] == ["即將除息 12/10・每股 6 元", "上市", "半導體"] and txt[3] == txt[4] == ["上市", "半導體"]
            and txt[5] == ["上市", "ETF", "暫停先賣後買 12/04"] and pause(o[5], "00946", "12/04")
            and txt[6] == ["上市", "ETF", "暫停先賣後買 12/04", "持股 →"] and pause(o[6], "00981A", "12/04")
            and txt[7] == ["注意", "即將除權 12/07", "上櫃", "航運", "暫停先賣後買 12/04"]
            and head.count(IND + TAG) == 1 and -1 < head.find(".join('')}${nxTag(data.nx, code, E)}\n            <span class=\"pill\">${data.market")
            and not [w for w in T65.T61.NODE14 if w in TAG])


# ─── 不變的部分、檔案、用詞、文件（驗收 16～20、24、25、29）────────────────────
def check_same(stk=STK, app=APP):
    return (stk.count("const dtChart = (DT && DT.ns ? '<div class=\"muted small\">這天暫停先賣後買（例如停止過戶前 5 個營業日）</div>' : '') +") == 1
            and all(SHA(SRC(f"site/{n}")) == h for n, h in KEEP_V.items()) and "tbl(" in _grab(app, "activeCard") and "R.buy" in _grab(app, "renderActive"))


def check_files(html=HTML, app=APP, stk=STK):
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return v == {"app.css": KEEP_V["app.css"], "app.js": SHA(app), "stock.js": SHA(stk), **{k: KEEP_V[k] for k in ("tools.js", "help.js", "compare.js")}} \
        and html.count("?v=") == 6 and not any(f"{k}?v={h}" in html for k, h in OLD.items())


def check_words(app=APP, stk=STK, readme=README, it=ITER):
    seg = [b for _, b in A_PAIRS + [S_PAIR] + R_PAIRS] + [stk[stk.index("${data.dt?.ns ?"):stk.index("` : ''}", stk.index("${data.dt?.ns ?"))]]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 66 輪", "python3 tests/test_iter66.py"))] + [l for l in it.splitlines() if l.startswith("- 第 66 輪")]
    s = "\n".join(seg).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter65.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 65 輪比較頁小圖："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 65 輪（"))
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1
            and all(readme.count(b) == 1 for _, b in R_PAIRS) and not [w for w in BAD if w in readme]
            and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 66 輪") for l in il) == 1)


def test_text_tag():
    assert check_text()
    assert check_keep()
    assert check_old()
    assert check_tag()


def test_files_words_docs():
    assert check_same()
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印示例，驗收 27）──────────────────────────────
def test_data():
    d = ROOT / "site" / "data"
    if not (d / "latest.json").exists():
        print("  （沒有 site/data/latest.json，略過）")
        return
    L = json.loads((d / "latest.json").read_text(encoding="utf-8"))
    for sub, rows, nm in (("stocks", L.get("stocks", {}), "股票"), ("etfp", L.get("etfs", {}).get("rows", {}), "ETF")):
        hit = []
        for f in sorted((d / sub).glob("*.json")):
            x = json.loads(f.read_text(encoding="utf-8")).get("dt") or {}
            if x.get("ns"):
                hit.append(f"{f.stem}{'' if f.stem in rows else '（網站打不開）'} {x.get('d')}")
        print(f"  暫停先賣後買 {nm} {len(hit)} 檔：{'、'.join(hit[:10])}")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    def move(stk, after):
        s = stk.replace(IND + TAG, IND)
        return _mut(s, after, after + TAG)
    rows = [(f"漏改 app.js 第 {i + 1} 處", check_text, "app", b, a) for i, (a, b) in enumerate(A_PAIRS)] + [
        ("漏改 stock.js:320", check_text, "stk", S_PAIR[1], S_PAIR[0]),
        ("今日頁小卡只改一個", check_text, "app", "主動 ETF 合計減持", "主動 ETF 合計減碼"),
        ("免責句被改", check_keep, "app", "不是投資建議", "不是投資意見"),
        ("不代表股價便宜被改", check_keep, "stk", "不代表股價便宜", "不代表股價偏低"),
        ("同一行多改一字", lambda app: check_old(app, STK, True), "app", "不全是看好。", "不全是看多。"),
        ("條件反過來", check_tag, "stk", "${data.dt?.ns ? `<a", "${!data.dt?.ns ? `<a"),
        ("ns = 0 也出現", check_tag, "stk", "${data.dt?.ns ? `<a", "${data.dt?.ns != null ? `<a"),
        ("沒有 dt 時丟錯", check_tag, "stk", "${data.dt?.ns ? `<a", "${data.dt.ns ? `<a"),
        ("日期用 latest.date", check_tag, "stk", "暫停先賣後買 ${md(data.dt.d)}</a>", "暫停先賣後買 ${md(App.latest.date)}</a>"),
        ("href 到 /k", check_tag, "stk", "/chip\" title=\"${md(data.dt.d)}", "/k\" title=\"${md(data.dt.d)}"),
        ("href 到 /fund", check_tag, "stk", "/chip\" title=\"${md(data.dt.d)}", "/fund\" title=\"${md(data.dt.d)}"),
        ("title 漏例如", check_tag, "stk", "暫停先賣後買（例如停止過戶前 5 個營業日），當天", "暫停先賣後買，當天"),
        ("加 grp class", check_tag, "stk", "<a class=\"pill\" href=\"#/stock/${code}/chip\"", "<a class=\"pill grp\" href=\"#/stock/${code}/chip\""),
        ("node 14 不支援語法", check_tag, "stk", "${md(data.dt.d)}</a>` : ''}", "${md(data.dt.d)}</a>`.replaceAll('', '') : ''}"),
        ("?v= 沒更新", check_files, "html", f"app.js?v={SHA(APP)}", f"app.js?v={OLD['app.js']}"),
        ("標籤 title 有詞表詞", check_words, "stk", "當天只能先買後賣的當沖\">", "建議當天只能先買後賣的當沖\">"),
        ("README 說明有詞表詞", check_words, "readme", README_R, README_R.replace("不改匯出", "不改匯出，買進")),
        ("README 測試指令缺", check_docs, "readme", README_T + "\n", ""),
        ("README 223 還原", check_docs, "readme", R_PAIRS[0][1], R_PAIRS[0][0]),
        ("說明行位置錯", check_docs, "readme", README_R + "\n", ""),
    ]
    bad = []
    for name, fn, k, a, b in rows:
        src = {"app": APP, "stk": STK, "html": HTML, "readme": README}[k]
        r = fn(**{k: _mut(src, a, b)})
        if r is True or r == []:
            bad.append(name)
    for name, s in (("放在 nxTag 之後", move(STK, "${nxTag(data.nx, code, E)}")), ("放在持股之後", move(STK, "持股 →</a>` : ''}"))):
        if check_tag(s) is True:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows) + 2} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
