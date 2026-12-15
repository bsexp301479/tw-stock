"""第 85 輪（不連網、不連資料庫；只改 site/）：自選與持股不悄悄少掉股票（F82-4）、手機先看到持股合計（F82-7）。
「沒有最新行情」= 代號不在 latest.json 的 stocks 與 etfs.rows。app.js、stock.js 的函式或片段取出在 node 執行，
localStorage 用合成資料；實際資料只依規則重算，不寫死代號與檔數。test_contrast 把原始碼改壞（反證），確認檢查會失敗。

  python3 tests/test_iter85.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter32 as T32  # noqa: E402
import test_iter42 as T42  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
STK, APP, HTML, README, ITER = (SRC(p) for p in ("site/stock.js", "site/app.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
README_T = "python3 tests/test_iter85.py                     # 第 85 輪測試（自選與持股列出沒有最新行情的代號、持股合計移到表格上方、說明收合）"
GONE_NOTE = "這些代號不列入行情表與持股合計。按代號看本站留存的最後資料（不一定有）；按「移除」會從自選刪除，已填的持股一起刪除，可按「復原」。"
LAT = {**T42.LATEST, "stocks": {k: {**v, "tv": 1, "f1": 0, "t1": 0, "d1": 0, "fs": 0, "ts": 0, "s": 0} for k, v in T42.LATEST["stocks"].items()}}
HOLD = {"2330": [1350, 151235], "0056": [2500, 3680], "2867": [5000, 800]}


# ─── 自選頁：沒有最新行情卡、移除與復原、持股合計行（合成 localStorage）─────────────────
def _watch(app, body):
    names = T32.NAMES + T42.HOLD[:-2] + ["watchGone", "onRowClick"]
    return _node("\n".join(_grab(app, n) for n in names) + "\nconst HL_KINDS = {}, window = {};\n" + T42.TOOLS + """
const App = { latest: %s, watch: new Set() };
const view = { innerHTML: '', addEventListener() {} }, $ = s => s === '#view' ? view : view.innerHTML.includes(`id="${s.slice(1)}"`) ? { addEventListener() {} } : null;
let STORE = {};
const localStore = (k, f, v) => v === undefined ? (k in STORE ? STORE[k] : f) : (STORE[k] = v, f);
const saveWatch = () => localStore('watch', null, JSON.stringify([...App.watch])), loadScreen = () => new Promise(() => {}), location = { hash: '#/watch' };
const run = (w, o) => { if (w) App.watch = new Set(w); Object.assign(App, o); view.innerHTML = ''; renderWatch(); return view.innerHTML; };
const click = c => onRowClick({ target: { closest: s => s === '[data-unwatch]' ? c && { dataset: { unwatch: c } } : s === '#watchUndo' && !c ? {} : null }, stopImmediatePropagation() {} });
""" % json.dumps(LAT, ensure_ascii=False) + body)


def check_watch(app=APP):
    o = _watch(app, """STORE.hold = '%s'; const w = ['2330', '2867', '0056', '5371', 'a<b'], S = { d: '%s', rmd: {}, fqd: {}, rows: {} }, out = {};
out.flow = run(w, { screen: S, watchCols: 'flow' }); out.hold = run(w, { watchCols: 'hold' });
click('2867'); out.rm = view.innerHTML; out.w1 = STORE.watch; out.h1 = STORE.hold; click(null); out.w2 = STORE.watch; out.h2 = STORE.hold;
out.only = run(['2867'], { watchCols: 'flow', watchUndo: null }); click('2867'); click(null); click('2867'); out.empty = run(null, { watchUndo: null });
STORE.hold = '{"2867":[5000,800]}'; out.xonly = run(['2330', '2867'], { watchCols: 'hold' });
console.log(JSON.stringify(out));""" % (json.dumps(HOLD), T42.DATE))
    if o is None:
        return True
    if o == "ERR":
        return False
    f, h, only = o["flow"], o["hold"], o["only"]
    card = f[f.index('<div class="card w-gone"'):]
    rows = re.findall(r'<div class="al-row"><a href="#/stock/([^"]+)"><b>([^<]+)</b></a>(.*?)　<button class="chip" data-unwatch="([^"]+)">移除</button></div>', card)
    ok = (card.startswith('<div class="card w-gone" style="margin-top:12px"><div class="sec-h"><h2>沒有最新行情</h2><span class="muted small">11/20 的行情清單沒有這 3 個代號，可能已停止買賣、下市或改代號</span></div>')
          and [r[0] for r in rows] == [r[1] for r in rows] == [r[3] for r in rows] == ["2867", "5371", "a&lt;b"] and GONE_NOTE in card
          and rows[0][2] == '　<span class="small nw">持股 5,000 股，不在合計內</span>' and rows[1][2] == rows[2][2] == ""
          and f.index('data-etf="0056"') < f.index("w-gone") and not re.search(r'data-(code|etf)="(2867|5371)"', f + h) and "a<b" not in f)
    cap = h[h.index('<div class="muted small tbl-cap h-cap">'):h.index('data-h="s"')]
    ok = ok and cap.startswith('<div class="muted small tbl-cap h-cap"><div class="h-all" style="color:var(--text);font-size:14px;margin:0 0 4px">全部持股（股票＋ETF）　市值 ')
    ok = ok and "<br>另有 1 檔持股沒有最新行情，不在合計內（見下方「沒有最新行情」）</div>" in cap and h.count("全部持股") == 1 and "w-gone" in h
    ok = ok and "已從自選移除 2867　<button" in o["rm"] and "2867" not in json.loads(o["w1"]) and "2867" in json.loads(o["h1"])      # 復原前持股還在
    ok = ok and json.loads(o["w2"]) == ["2330", "2867", "0056", "5371", "a<b"] and json.loads(o["h2"]) == HOLD                     # 復原後代號與持股都回來
    ok = ok and "<h2>自選</h2>" in only and "w-gone" in only and not any(k in only for k in ("還沒有自選股", "wcolSeg", "watchEdit", "watchShare", "當日行情"))
    ok = ok and "還沒有自選股" in o["empty"] and "w-gone" not in o["empty"]
    x = o["xonly"]
    return ok and '<div class="h-all" style="color:var(--text);font-size:14px;margin:0 0 4px">另有 1 檔持股沒有最新行情，不在合計內（見下方「沒有最新行情」）</div>' in x


# ─── 持股合計行、說明收合、今日小卡 ─────────────────────────────────────
def check_hold(app=APP):
    lat = {**T42.LATEST, "flow_date": T42.DATE, "alerts": {}}
    o = T42._run(T42.ROWS + """
STORE = { fee: '{"d":10,"m":20}' };
const V = (w, h) => { App.watch = new Set(w); STORE.hold = JSON.stringify(h); return holdView(); }, out = {};
out.s = holdAll(V(['2330', '0056'], { 2330: [1000, 150000] })); out.e = holdAll(V(['2330', '0056'], { '0056': [1000, 3000] }));
out.k = holdAll(V(['1538', '0056'], { 1538: [1000, 800], '0056': [1000, 3000] })); out.n = holdAll(V(['2330', '9999'], {}));
out.x = holdAll(V(['2330', '9999'], { 9999: [1000, 800] })); out.cap = holdCap(V(['2330', '9999'], { 2330: [1000, 150000], 9999: [1000, 800] }), App.latest);
out.today = watchToday(App.latest, rows); App.watch = new Set(['2330']); out.today0 = watchToday(App.latest, rows);
App.watch = new Set(['9999', '8888']); out.today1 = watchToday(App.latest, rows);
console.log(JSON.stringify(out));""", app=app, latest=lat)
    if o is None:
        return True
    if o == "ERR":
        return False
    head = lambda t: re.sub("<[^>]+>", "", t).split("　")[0]
    cap = o["cap"]
    s0 = "以 11/20 收盤全部出售試算，已扣出售手續費與證交稅；金額單位：元"
    full = ("<div>手續費 10 折、整股最低 20 元、零股最低 1 元；折扣與整股最低值取自「工具 › 交易成本」。今日損益 = 股數 × 今日漲跌，不含手續費與稅。</div>"
            "<div>持股只存在這個瀏覽器，不放進分享連結；換裝置不會同步，清除網站資料會一起清除。平均成本請填含買入手續費的每股成本，"
            "可先用「<a href=\"#/tools/ac\">工具 › 平均成本</a>」計算。</div><div>證交稅：股票 0.3%、存託憑證 0.1%、ETF 0.1%、債券 ETF 停徵（至 ")
    return (head(o["s"]) == head(o["e"]) == "全部持股" and head(o["k"]) == "全部持股（股票＋ETF）" and o["k"].endswith("（今日損益不含無成交、除息 1 檔）")
            and "不含" not in o["s"] and o["n"] == "" and o["x"] == "另有 1 檔持股沒有最新行情，不在合計內（見下方「沒有最新行情」）"
            and cap.startswith('<div class="muted small tbl-cap h-cap"><div class="h-all" style="color:var(--text);font-size:14px;margin:0 0 4px">全部持股　市值 ')
            and "<br>另有 1 檔" in cap and f'<div><details class="note"><summary>{s0}<i>說明</i></summary><div>{full}' in cap
            and cap.count("<details") == 1 and "還沒有填持股" not in cap
            and o["today"] == o["today0"].replace("ETF 不計。</div>", "ETF 不計。另有 1 檔沒有最新行情，不在上表與持股合計內，見自選頁。</div>")
            and "另有" not in o["today0"] and o["today1"] == "")


def check_src(app=APP):
    """表格下方不再有全部持股；編輯持股重畫說明時保留展開；分享連結照舊只帶認得的代號。"""
    e = _grab(app, "holdEdit")
    return ("h-all" not in _grab(app, "holdTable") and "holdAll(" not in e
            and re.search(r"const op = sec\.querySelector\('\.h-cap details'\)\?\.open;.*\n  sec\.querySelector\('\.h-cap'\)\.outerHTML = holdCap\(V, L\);\n"
                          r"  if \(op\) sec\.querySelector\('\.h-cap details'\)\.open = true;\n", e) is not None
            and "[...App.watch].filter(c => S[c] || R[c]).join(',')" in _grab(app, "shareWatch"))


# ─── 搜尋 ──────────────────────────────────────────────────────────
def check_search(app=APP):
    js = "\n".join(_grab(app, n) for n in ("fmt", "pfmt", "sgn", "cls", "esc", "setupSearch")) + """
const App = { latest: { stocks: { 2330: { n: '台積電', i: '半導體', c: 1000, p: 1 } }, etfs: { rows: {} } }, watch: new Set() }, H = {};
const input = { value: '', addEventListener(t, f) { H[t] = f; }, blur() {} }, list = { innerHTML: '', addEventListener() {} };
const $ = s => s === '#q' ? input : list, document = { addEventListener() {} };
setupSearch();
console.log(JSON.stringify(['2867', ' 5371 ', '00679b', '三商壽', '9999', '12', '2330'].map(v => { input.value = v; H.input(); return list.innerHTML; })));"""
    o = _node(js)
    if o is None:
        return True
    n = "，可輸入代號或名稱的一部分；沒有最新行情的股票（可能已停止買賣或改代號）不在清單內"
    L = lambda c: f'，<a href="#/stock/{c}">試著開啟 {c} 的個股頁</a>'
    return o != "ERR" and o[:6] == [f'<div class="qnone">找不到「2867」{n}{L("2867")}</div>', f'<div class="qnone">找不到「5371」{n}{L("5371")}</div>',
                                    f'<div class="qnone">找不到「00679b」{n}{L("00679B")}</div>', f'<div class="qnone">找不到「三商壽」{n}</div>',
                                    f'<div class="qnone">找不到「9999」{n}{L("9999")}</div>', f'<div class="qnone">找不到「12」{n}</div>'] and o[6].startswith('<a href="#/stock/2330"')


# ─── 個股頁頁首與技術面說明 ─────────────────────────────────────────
def _head(stk):
    a, b = stk.index("  const traded = P.c.map("), stk.index("  const prev = noTrade ?")
    chg = stk[stk.index("${gone ? '<span class=\"s-chg"):stk.index("\n            ${!noTrade && !gxLast && s?.lm")]
    i = stk.index('<span class="muted small">${gone ?')
    small = stk[i:stk.index("</span>", i) + 7]
    return T52.AT + _grab(APP, "md") + "\nconst cls = n => n > 0 ? 'up' : n < 0 ? 'dn' : 'flat', pfmt = String, sgn = String;\n" + \
        "const head = (App, s, data) => { const P = data.prices, n = P.d.length, last = n - 1;\n" + stk[a:b] + \
        "\n  return [cls(change), `" + chg + "`, `" + small + "`, gone && P.d[lt]]; };\n"


def check_head(stk=STK):
    P = {"d": ["2026-08-18", "2026-08-19"], "c": [9.82, 9.7]}
    js = _head(stk) + """const L = { date: '2026-12-15' }, d = { prices: %s }, x = { ch: 0.1, p: 1 };
console.log(JSON.stringify([head({ latest: L }, undefined, d), head({ latest: L }, x, d), head({ latest: { date: '2026-08-19' } }, undefined, d)]));""" % json.dumps(P)
    o = _node(js)
    if o is None:
        return True
    g = ["flat", '<span class="s-chg flat">沒有最新行情</span>',
         '<span class="muted small">最後成交 2026-08-19；12/15 的行情清單沒有這檔，可能已停止買賣、下市或改代號，以下是本站留存的資料</span>', "2026-08-19"]
    return (o != "ERR" and o[0] == g and o[1][:2] == ["up", '<span class="s-chg num up">▲ 0.1 (1%)</span>'] and o[2][0] == "dn"
            and o[2][1].startswith('<span class="s-chg num dn">▼ ') and o[1][3] is False and o[2][3] is False)


def check_sig(stk=STK):
    js = "\n".join(_grab(stk, n) for n in ("macdBar", "SIG_MIN", "calcMA", "calcMACD", "calcKD", "calcRSI", "oscLine", "renderSignals")) + "\n" + \
        T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "md")) + """
const box = {}, $ = s => (box[s] = box[s] || {}), rows = Array.from({ length: 80 }, (_, i) => ({ d: '2026-08-19', h: 10 + i % 3, l: 9, c: 9.5 + i % 4, nt: false }));
const out = [null, '2026-08-19'].map(g => { renderSignals(rows, '日', g); return box['#sigBox'].innerHTML; }); renderSignals(rows, '日'); out.push(box['#sigBox'].innerHTML);
console.log(JSON.stringify(out));"""
    o = _node(js)
    return o is None or o != "ERR" and o[1] == o[0].replace(">依均線與 MACD", ">2026-08-19 之後沒有行情，以下是當時的判讀。依均線與 MACD") != o[0] and o[2] == o[0] \
        and "if (!E) renderSignals(aggregate(data, m, true), m, gone && P.d[lt]);" in stk


def test_page():
    for f in (check_watch, check_hold, check_src, check_search, check_head, check_sig):
        assert f(), f.__name__


def test_data():
    """實際資料：stocks/ 有檔、latest.json 沒有的代號，頁首一律是「沒有最新行情」；清單內的股票一律不是。"""
    D = ROOT / "site" / "data"
    if not (D / "latest.json").exists():
        print("  （沒有 site/data，略過實際資料）")
        return
    L = json.loads((D / "latest.json").read_text(encoding="utf-8"))
    files = sorted(p.stem for p in (D / "stocks").glob("*.json"))
    gone = [c for c in files if c not in L["stocks"] and c not in L["etfs"]["rows"]]
    o = _node(_head(STK) + "const fs = require('fs'), D = %s, L = %s, S = %s, O = {};\n" % (json.dumps(str(D / "stocks")), json.dumps({"date": L["date"]}), json.dumps(L["stocks"], ensure_ascii=False)) +
              "for (const c of %s) O[c] = head({ latest: L }, S[c], JSON.parse(fs.readFileSync(D + '/' + c + '.json', 'utf8')));\nconsole.log(JSON.stringify(O));" % json.dumps(files))
    if o is None:
        return
    assert o != "ERR" and gone
    for c, (k, chg, small, last) in o.items():
        P = json.loads((D / "stocks" / f"{c}.json").read_text(encoding="utf-8"))["prices"]
        lt = max(i for i, v in enumerate(P["c"]) if v is not None)
        if c in gone:
            assert P["d"][-1] < L["date"] and last == P["d"][lt] and "沒有最新行情" in chg and small.startswith(f'<span class="muted small">最後成交 {P["d"][lt]}；'), c
        else:
            assert last is False and "沒有最新行情" not in chg + small, c
    print(f"  核對 {len(o):,} 檔；沒有最新行情 {len(gone)} 檔")


# ─── 版本、文件、用詞 ────────────────────────────────────────────────
def check_files(html=HTML):
    return all(f"{f}?v={SHA(SRC('site/' + f))}" in html for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")) and html.count("?v=") == 6


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: [i for i, l in enumerate(ls) if l.startswith(p)]
    r, n = at(rl, "- 第 85 輪自選與持股："), at(il, "- 第 85 輪（")
    return (README_T in rl and len(r) == len(n) == 1 and r[0] == at(rl, "- 第 84 輪網站小項：")[0] + 1 and n[0] == at(il, "- 第 84 輪（")[0] + 1
            and all(s in rl[r[0]] for s in ("沒有最新行情", "移除", "復原", "不在合計內", "表格上方", "說明")))


def check_words(txt=None):
    new = [l for s in (APP, STK) for l in s.splitlines() if "第 85 輪" in l or any(k in l for k in ("沒有最新行情", "gone", "全部持股"))]
    s = txt or "\n".join(new + [l for f in (README, ITER) for l in f.splitlines() if l.startswith(("- 第 85 輪", "python3 tests/test_iter85.py"))] + [SRC("tests/test_iter85.py")])
    return sorted(w for w in WORDS if w in s)


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == [], check_words()


# ─── 反證：原始碼改壞，對應的檢查要失敗 ───────────────────────────────────
def test_contrast():
    rows = [
        ("不列卡", check_watch, APP, "${gone.length ? watchGone(gone) : ''}", ""), ("卡在 ETF 表前", check_watch, APP, "${gone.length ? watchGone(gone) : ''}${App.latest.nx", "${App.latest.nx"),
        ("ETF 也算沒有行情", check_watch, APP, "filter(c => !S[c] && !R[c]);", "filter(c => !S[c]);"), ("持股不寫", check_watch, APP, "${H[c] ? `　<span", "${0 ? `　<span"),
        ("代號不跳脫", check_watch, APP, "<b>${esc(c)}</b>", "<b>${c}</b>"), ("說明改字", check_watch, APP, "可按「復原」。</div></div>'", "。</div></div>'"),
        ("只剩停止買賣仍顯示空白", check_watch, APP, "!etfs.length && !gone.length;", "!etfs.length;"), ("標題寫自選 ETF", check_watch, APP, "${stk || !etfs.length ? '<h2>自選</h2>'", "${stk ? '<h2>自選</h2>'"),
        ("x 不算", check_watch, APP, "x: codes.filter(c => H[c] && !L.stocks[c] && !R[c]).length", "x: 0"), ("合計不在上方", check_watch, APP, "(ha ? `<div class=\"h-all\"", "(0 ? `<div class=\"h-all\""),
        ("只有一種不顯示", check_hold, APP, "(!V.all.n ? '' :", "(!V.s.sum.n || !V.e.sum.n ? '' :"), ("不寫不含檔數", check_hold, APP, "${V.all.k ? `（今日損益不含", "${0 ? `（今日損益不含"),
        ("沒有合計也換行", check_hold, APP, "${V.all.n ? '<br>' : ''}", "<br>"), ("說明不收合", check_hold, APP, "noteHTML(s0, [", "(t => t)(["), ("短句改字", check_hold, APP, "已扣出售手續費與證交稅；金額單位：元`", "已扣出售手續費與證交稅`"),
        ("今日小卡不提示", check_hold, APP, "${g ? `另有 ${g} 檔", "${0 ? `另有 ${g} 檔"), ("表格下方仍有合計", check_src, APP, "<div class=\"h-msg\" role=\"status\"></div>`;", "<div class=\"h-msg\" role=\"status\"></div><div class=\"h-all\"></div>`;"),
        ("展開狀態不保留", check_src, APP, "  if (op) sec.querySelector('.h-cap details').open = true;\n", ""),
        ("搜尋不說明", check_search, APP, "；沒有最新行情的股票（可能已停止買賣或改代號）不在清單內", ""), ("名稱也給連結", check_search, APP, "/^[0-9A-Z]{4,6}$/i.test(t)", "/./.test(t)"),
        ("連結不轉大寫", check_search, APP, "u = t.toUpperCase()", "u = t"), ("3 碼也給連結", check_search, APP, "{4,6}$/i.test(t)", "{2,6}$/i.test(t)"),
        ("清單內也算", check_head, STK, "const gone = !s && P.d[last]", "const gone = P.d[last]"), ("同日也算", check_head, STK, "P.d[last] < App.latest.date", "P.d[last] <= App.latest.date"),
        ("仍算漲跌", check_head, STK, "noTrade || gxLast || gone ? null : s?.ch", "noTrade || gxLast ? null : s?.ch"), ("頁首寫無成交", check_head, STK, "${gone ? '<span class=\"s-chg flat\">沒有最新行情</span>' : ", "${"),
        ("小字不換", check_head, STK, "${gone ? `最後成交 ${P.d[lt]}；", "${0 ? `最後成交 ${P.d[lt]}；"), ("小字只寫月日", check_head, STK, "`最後成交 ${P.d[lt]}；", "`最後成交 ${md(P.d[lt])}；"),
        ("技術面不加說明", check_sig, STK, "(gone ? `${gone} 之後沒有行情", "(0 ? `${gone} 之後沒有行情"), ("技術面沒傳日期", check_sig, STK, "m, gone && P.d[lt]);", "m);"),
        ("app.js 版本沒更新", check_files, HTML, SHA(APP), "ab7116df"), ("stock.js 版本沒更新", check_files, HTML, SHA(STK), "cacb247a"),
        ("README 少測試行", check_docs, README, README_T, ""), ("README 少一段", check_docs, README, "- 第 85 輪自選與持股：", "- 第 85 輪："), ("輪次紀錄少一行", lambda s: check_docs(README, s), ITER, "- 第 85 輪（", "- 第 85 輪 "),
    ]
    if _node("console.log(1)") is None:
        rows = [r for r in rows if r[1] not in (check_watch, check_hold, check_search, check_head, check_sig)]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (IndexError, KeyError, TypeError, ValueError):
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
