"""第 122 輪（不連網、不連資料庫）：搜尋框的同義詞（R581）、補 3 條名詞（R582）、最近看過（R583～R586）。
取出 setupSearch、route 在 node 執行；名詞的數字和規則與 export.py、app.js、compare.js 的程式片段綁在一起。最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter122.py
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

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, HLP, CMP, CSS, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/help.js", "site/compare.js", "site/app.css", "site/index.html", "README.md", "twstock/export.py"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]

S = lambda n: {"n": n, "i": "其他", "c": 10, "p": 0, "tv": 1}
LAT = {"stocks": {**{str(1101 + k): S(f"甲{k}") for k in range(10)}, "2330": S("台積電"), "2887": S("台新配息金")}, "etfs": {"rows": {"00981A": S("主動統一台股增長")}},
       "gone": {"2867": {"n": "三商壽", "i": "其他", "d": "2026-08-19"}}, "groups": {}}
# open(mode)：開一個分頁；mode = 'none' 完全不能用瀏覽器儲存、'full' 只能讀。同一個 store 給所有分頁共用
MOCK = """
const store = new Map(), H0 = [];
function open(mode) {
  const H = {}, C = {}, D = {}, out = { hash: '', focus: 0 };
  const localStorage = { getItem(k) { if (mode === 'none') throw Error('x'); return store.has(k) ? store.get(k) : null; }, setItem(k, v) { if (mode) throw Error('x'); store.set(k, v); }, removeItem(k) { if (mode === 'none') throw Error('x'); store.delete(k); } };
  const App = { latest: LAT, watch: new Set() }, location = { get hash() { return out.hash; }, set hash(v) { out.hash = v; } }, setGroup = () => {}, route = () => {}, starShow = () => {}, saveWatch = () => {}, starAsk = (c, a, go) => go();
  const input = { value: '', addEventListener(t, f) { H[t] = f; }, blur() { document.activeElement = null; }, focus() { out.focus++; document.activeElement = input; } };
  const list = { innerHTML: '', hidden: true, addEventListener(t, f) { C[t] = f; }, querySelector: () => null }, document = { activeElement: null, addEventListener(t, f) { D[t] = f; } };
  const $ = s => s === '#q' ? input : s === '#qList' ? list : null;
  FNS
  setupSearch();
  const rows = () => list.hidden ? null : [...list.innerHTML.matchAll(/<a href="([^"]*)"[^>]*class="(on)?"/g)].map(m => (m[2] ? '>' : '') + m[1].replace('#/stock/', ''));
  const on = q => ({ preventDefault() {}, stopPropagation() {}, target: { closest: s => s === q || s === '.search' ? { dataset: { w: '1101' } } : null } });
  return { App, out, input, list, rows, key: k => H.keydown({ key: k, preventDefault() {} }), type: v => { document.activeElement = input; input.value = v; H.input(); return rows(); },
    click() { document.activeElement = input; H.click(); return rows(); }, away: () => D.click({ target: { closest: () => null } }), clr: () => C.click(on('[data-clr]')), star: () => C.click(on('[data-w]')) };
}
const V = () => store.get('tw.seen') ?? null, tab = () => { store.clear(); return open(); };
"""
FNS = ("localStore", "esc", "fmt", "pfmt", "sgn", "cls", "setupSearch")


def run(body, app=APP, hlp=HLP):
    js = hlp[hlp.index("const HELP = ["):hlp.index("\n];\n") + 3] + "\nconst LAT = " + json.dumps(LAT, ensure_ascii=False) + ";\n"
    return _node(js + MOCK.replace("FNS", "\n".join(_grab(app, n) for n in FNS)) + "console.log(JSON.stringify((() => { try {" + body + "} catch (e) { return 'ERR ' + e.message; } })()));")


# ── R581：同義詞 ──
WANT = {"連買": ["#/help/hl", "#/rank/fs"], "配息率": ["#/help/dy", "#/etf"], "台指期": ["#/help/basis", "#/help/near"], "臺指期": ["#/help/basis", "#/help/near"], "加權指數": ["#/help/ixr", "#/today/ov"], "每股盈餘": ["#/help/eps"],
        "月營收": ["#/help/rev"], "股票股利": ["#/help/exd"], "減資": ["#/help/cchg"], "手續費": ["#/tools/dt"], "證交稅": ["#/tools/dt"], "質押": ["#/tools/pl"], "複利": ["#/tools/cp"], "平均成本": ["#/tools/ac"],
        "新訊號": ["#/help/hl"], "市場寬度": ["#/help/brd"], "年化波動": ["#/help/mdd"],
        "配息": ["2887", "#/help/exd", "#/help/dy", "#/rank/screen?dvs=5&dv5=70&tv=0.5&xd=1&xn=1&xc=1&o=tv&ps=9", "#/etf", "#/etf"],                                # 股票在前
        "除權": ["#/help/nx", "#/help/exd", "#/help/dvs", "#/today/ov"], "股利": ["#/help/dvs", "#/help/exd", "#/rank/screen?dvs=5&dv5=70&tv=0.5&xd=1&xn=1&xc=1&o=tv&ps=9", "#/watch/dv"],   # 名稱符合的先，不重複，最多 3 筆
        "營收": ["#/help/rev", "#/rank/screen?rh=1&tv=0.5&xd=1&xn=1&xc=1&o=tv", "#/rank/screen?rvn=1"], "股": ["00981A", "#/help/cchg", "#/help/holders", "#/help/sx"], "2330": ["2330"], "營益率": None}


def check_syn(app=APP, hlp=HLP):
    o = run(f"const A = tab(); const r = {json.dumps(list(WANT), ensure_ascii=False)}.map(A.type).map(x => x && x.length ? x : null); A.type('手續費'); r.push(A.list.innerHTML); A.key('ArrowDown'); A.key('Enter'); r.push(A.out.hash); A.type('交易成本'); A.key('Enter'); r.push(A.rows()); return r;", app, hlp)
    if o is None:
        return True
    w = [v if v else [] for v in WANT.values()]
    return o[:3] != "ERR" and [x or [] for x in o[:-3]] == w and '<span class="qn">交易成本</span><span class="px muted small">工具</span>' in o[-3] and o[-2] == "#/tools/dt" and o[-1] == ["#/tools/dt"]


def check_syn_ids(app=APP, hlp=HLP):
    """對照表的名詞代號都存在；工具名稱與網址和工具頁的分頁相同；同義詞用比對後的寫法（小寫、台）。"""
    fn = _grab(app, "setupSearch")
    rows = re.findall(r"\['([^']+)', '([^']+)'(?:, '([^']+)')?\]", fn[fn.index("const SYN = "):fn.index("]];", fn.index("const SYN = ")) + 2])
    ids, tabs = set(re.findall(r"^    \['(\w+)', '", hlp, re.M)), re.findall(r"\['(\w+)', '([^']+)'\]", re.search(r"const TL_TABS = .*", SRC("site/tools.js"))[0])
    return len(rows) == 14 and all((u[8:], n) in tabs if n else u in ids for u, _, n in rows) and all(w == w.lower() and "臺" not in w for _, w, _ in rows)


# ── R583～R586：最近看過 ──
def check_seen(app=APP):
    """記 8 檔、新的在前、不重複；沒有的代號不記；點空白搜尋框才列出（有字時不列）；ETF 與沒有最新行情的也列。"""
    o = run("""const A = tab(), r = [A.click()]; ['1101', '2330', '9999', undefined, 'constructor', '00981A', '2867', '2330'].forEach(A.App.seen); r.push(V()); A.App.seen('9999'); r.push(V() === r[1], A.click(), A.list.innerHTML.includes('最近看過'), A.type('甲1'), A.list.innerHTML.includes('最近看過'));
      A.away(); r.push(A.click()); r.push(A.type(''), A.type('   ')); A.input.value = ''; for (let i = 0; i < 9; i++) A.App.seen(String(1101 + i)); A.away(); r.push(V(), A.click().length); A.star(); r.push(A.rows().length, A.App.watch.has('1101')); return r;""", app)
    return o is None or o == [None, '["2330","2867","00981A","1101"]', True, ["2330", "2867", "00981A", "1101"], True, ["1102"], False, None, ["2330", "2867", "00981A", "1101"], None,
                              json.dumps([str(1109 - i) for i in range(8)], separators=(",", ":")), 8, 8, True]


def check_keys(app=APP):
    """↓ 打開並選第一列、Enter 進入；收起後 Enter 不動作；Esc 清掉文字後不跳出清單；只有焦點（Tab）不打開。"""
    o = run("""const A = tab(), r = []; A.App.seen('1101'); A.App.seen('2330'); A.input.focus(); r.push(A.rows()); A.key('Enter'); r.push(A.out.hash); A.key('ArrowDown'); r.push(A.rows()); A.key('ArrowDown'); r.push(A.rows()); A.key('Enter'); r.push(A.out.hash, A.rows());
      A.out.hash = ''; A.key('Enter'); r.push(A.out.hash); A.key('ArrowUp'); r.push(A.rows()); A.away(); A.key('Enter'); r.push(A.out.hash); A.key('ArrowDown'); r.push(A.rows()); A.key('Escape'); r.push(A.rows()); A.key('Enter'); r.push(A.out.hash);
      A.type('甲'); A.key('Escape'); A.input.value = ''; A.input.blur(); H0[0] = A.rows(); r.push(H0[0]); return r;""", app)
    return o is None or o == [None, "", [">2330", "1101"], ["2330", ">1101"], "#/stock/1101", None, "", ["2330", ">1101"], "", [">2330", "1101"], None, "", None]


def check_escape(app=APP):
    """離開搜尋框之後才收到的 input（瀏覽器按 Esc 清掉文字）不會把清單又打開。"""
    fn = _grab(app, "setupSearch")
    return "if (!input.value && document.activeElement === input) return show();" in fn


def check_clear(app=APP):
    """清除後鍵不留、清單收起、焦點回搜尋框；另一個分頁之後只寫入自己新看的，不會把清掉的寫回；兩個分頁輪流看不會互相蓋掉。"""
    o = run("""const A = tab(), B = open(), r = []; A.App.seen('1101'); B.App.seen('1102'); A.App.seen('1103'); r.push(V()); B.click(); A.click(); const f = A.out.focus; A.clr(); r.push(V(), store.has('tw.seen'), A.rows(), A.out.focus - f); B.App.seen('1104'); r.push(V()); return r;""", app)
    return o is None or o == ['["1103","1102","1101"]', None, False, None, 1, '["1104"]']


def check_bad(app=APP):
    """壞掉的內容當作沒有、下一次看股票就換成好的；不能用或不能寫入時不出錯；資料還沒載入時不出錯。"""
    o = run("""const r = []; for (const b of ['{x', 'null', '5', '{}', '"abc"', '[null,{},[],"constructor","9999","2330","2330"]']) { const A = tab(); store.set('tw.seen', b); r.push(A.click()); A.App.seen('1101'); r.push(V()); }
      store.clear(); const N = open('none'); N.App.seen('1101'); N.clr(); r.push(N.click()); store.set('tw.seen', '["2330"]'); const F = open('full'); F.App.seen('1101'); r.push(F.click(), V()); F.App.latest = null; F.away(); F.App.seen('1101'); r.push(F.click(), F.type('')); return r;""", app)
    one = '["1101"]'
    return o is None or o == [None, one] * 5 + [["2330"], '["1101","2330"]', None, ["2330"], '["2330"]', None, None]


def check_route(app=APP):
    """畫好個股頁才記；讀不到的、其他頁不記。"""
    o = _node(_grab(app, "esc") + "\n" + _grab(app, "scrollAt") + "\nlet scrollKey = null;\n" + _grab(app, "route") + r"""
let hash = ''; const got = [], location = { get hash() { return hash; } }, history = { state: null, replaceState(s, t, u) { this.state = s; if (u) hash = u; } }, window = { scrollTo() {} }, view = {};
const document = { title: '', querySelectorAll: () => [] }, $ = () => view, App = { seen: c => got.push(c) }, listNow = () => null, disposeFuturesChart = () => {}, renderToday = async () => {}, failHTML = () => { got.push('失敗'); }; console.error = () => {};
const routes = { stock: async c => { got.push('畫' + c); if (c === '9999') throw Error('x'); }, etf: async () => {} };
(async () => { for (const h of ['#/stock/2330/k', '#/stock/9999', '#/etf/0050', '#/today']) { hash = h; history.state = null; await route(); } delete App.seen; hash = '#/stock/2330'; await route(); console.log(JSON.stringify(got)); })();""")
    return o is None or o == ["畫2330", "2330", "畫9999", "失敗", "畫2330"]


def check_hop(app=APP):
    """QA116-3：網址已換、route() 還沒跑時捲動，不把上一頁的鍵寫進新的紀錄，上一頁的位置照記；網址其實沒變時恢復；換頁途中又換網址，也不寫。"""
    m = re.search(r"  addEventListener\('popstate', .*?\n.*?\n", app)
    if not m:
        return False
    o = _node(_grab(app, "esc") + "\n" + _grab(app, "scrollAt") + "\nlet scrollKey = null;\n" + _grab(app, "route") + "\n" + _grab(app, "saveScroll") + r"""
let hash = '', pop, timer, during; const r = [], location = { get hash() { return hash; } }, history = { state: null, replaceState(s, t, u) { this.state = s; if (u) hash = u; } }, window = { scrollY: 0, scrollTo(x, y) { this.scrollY = y; } }, view = {};
const document = { title: '', querySelectorAll: () => [] }, $ = () => view, App = { nav: 0 }, listNow = () => null, disposeFuturesChart = () => {}, renderToday = async () => { during?.(); during = null; }, failHTML = () => {}, routes = {};
const setTimeout = (f, ms) => { if (ms === 100) timer = f; }, clearTimeout = () => {}, addEventListener = (t, f) => { if (t === 'popstate') pop = f; };
""" + m[0] + r"""
const nav = h => { hash = h; history.state = null; pop({}); };
(async () => { await route(); const a = history.state.k;
  window.scrollY = 300; saveScroll(); window.scrollY = 500; nav('#/etf'); window.scrollY = 510; saveScroll(); r.push(history.state, scrollAt[a]);          // 新的紀錄沒有鍵；離開時的位置有記
  await route(); const b = history.state.k; timer(); r.push(b !== a, window.scrollY, scrollKey === b);
  nav('#/etf'); saveScroll(); r.push(history.state); timer(); window.scrollY = 80; saveScroll(); r.push(history.state.k === b, scrollAt[b]);              // 點同一個網址：恢復後照記
  nav('#/etf'); nav('#/etf'); timer(); r.push(scrollKey);  timer = null; scrollKey = b;
  during = () => nav('#/help'); await route(); r.push(history.state); await route(); r.push(history.state.k !== a && history.state.k !== b); console.log(JSON.stringify(r)); })();""")
    return o is None or o == [None, 500, True, 0, True, None, True, 80, None, None, True]


def check_private(app=APP, others=None):
    """只存在 tw.seen：除了記錄、讀取、清除三處，沒有其他程式讀寫（備份文字、分享連結、網址都不含）。"""
    others = others or "".join(SRC(f"site/{n}.js") for n in ("stock", "tools", "help", "compare"))
    return app.count("localStore('seen'") == 2 and app.count("tw.seen") == 1 and "tw.seen" not in others and "App.seen" not in others and app.count("App.seen") == 2


# ── R582：名詞 ──
BIND = [("hl", "最近 5 個交易日（營收、EPS 為最近 20 個交易日）", EXP, "HL_DAYS, HL_REV_DAYS = 5, 20 "), ("hl", "價量、法人、基本面（營收、EPS）、主動 ETF 四個面向", APP, "ae: ['主動ETF', '主動 ETF 新增']"),
        ("hl", "同一面向有多個事件只算 1 個面向", APP, "new Set(x.hl.map(e => HL_KINDS[e[0]]?.[0]).filter(Boolean)).size"), ("hl", "當天符合、前一個交易日不符合", EXP, "if v and not prev.get(k, True)"),
        ("hl", "連續幾個交易日買超，達 3 日的那天", EXP, "streak(net[:i + 1][-30:]) >= 3"), ("hl", "20 日均成交額 0.5 億以上的股票，不含處置股與今日無成交", APP, "x.hl && !x.dsp && !x.nt && isNum(x.a20) && x.a20 >= 0.5"),
        ("hl", "面向 3 個以上（可改成 2 個以上，或只看資料日當天新出現的）", APP, "[['3', '面向 ≥ 3'], ['2', '面向 ≥ 2'], "),
        ("brd", "收盤高於 MA20 的檔數 ÷ 當天有收盤、且已有 20 個以上收盤的檔數；MA60 同理", EXP, '((20, "a20", "n20"), (60, "a60", "n60"))'), ("brd", "高於、低於前 20 個收盤", EXP, "window = px[j - 20:j]"),
        ("brd", "÷ 前 20 個交易日平均", EXP, "prior = tv[-21:-1]"), ("brd", "用還原價自算，只含股票、不含 ETF", EXP, "b_series[info[\"market\"]].append({d_[i]: float(c[i]) * af[i]"), ("brd", "不含 ETF", APP, "（自算，股票，不含 ETF）</div>"),
        ("mdd", "少於 20 天時不計算", CMP, "vol: n < 20 ? null"), ("mdd", "標準差 × √250", CMP, "/ (n - 1)) * Math.sqrt(250) * 100"), ("mdd", "之前的最高點往下", CMP, "if (x > v[hi]) hi = i;"), ("mdd", "（含起點）", CMP, "let hi = 0, dd = [0, null, null];")]


def check_help(hlp=HLP, app=APP):
    H = T45._data(hlp)
    if H is None:
        return True
    X, px = {x[0]: x for g in H for x in g[2]}, [x[0] for x in next(g for g in H if g[0] == "px")[2]]
    return (T45.check_data(hlp) == [] and all(k in X and a in X[k][2] and b in src for k, a, src, b in BIND) and all(b == px[px.index(a) + 1] for a, b in (("bias", "brd"), ("rs", "mdd"), ("nh", "hl")))
            and [X[k][4] for k in ("hl", "brd", "mdd")] == ["#/rank/hl", "#/today/ov", "#/compare"] and "['市場寬度', 'brd']" in app)


def check_files(html=HTML, readme=README, css=CSS):
    return (all(f'{n}?v={SHA(s)}"' in html for n, s in (("app.js", APP), ("help.js", HLP), ("app.css", CSS))) and readme.count("python3 tests/test_iter122.py ") == 1 and sum(l.startswith("- 第 122 輪搜尋框：") for l in readme.splitlines()) == 1
            and "@media (min-width:721px){.search .qlist{min-width:360px}}" in css)


def test_syn():
    assert check_syn() and check_syn_ids()


def test_seen():
    assert check_seen() and check_keys() and check_escape() and check_clear() and check_bad() and check_route() and check_private()


def test_hop():
    assert check_hop()


def test_help():
    assert check_help()


def test_files():
    assert check_files()
    new = [l for l in (APP + CSS + README).splitlines() if "第 122 輪" in l] + [l for l in HLP.splitlines() if re.match(r"    \['(hl|brd|mdd)', ", l)]
    bad = [w for w in T61.WORDS if any(w in l for l in new)]
    assert len(new) >= 8 and not bad, bad


def test_contrast():
    assert not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(readme="") and not check_files(css="") and not check_help(HLP.replace("最近 5 個交易日（營收", "最近 6 個交易日（營收")) and not check_help(app="") and not check_private(others="tw.seen")
    if _node("console.log(1)") is None:
        return
    R = [
        ("同義詞沒接上", check_syn, "...SYN.filter(r => r[1].includes(q))", "...[].filter(r => r[1].includes(q))"), ("同義詞排前面", check_syn, "[...new Set([...near(T), ...SYN.filter(r => r[1].includes(q)).map(([u, , n]) => n ? [u, { n, t: '工具' }] : T.find(x => x[0] === '#/help/' + u)).filter(Boolean)])]",
         "[...new Set([...SYN.filter(r => r[1].includes(q)).map(([u, , n]) => n ? [u, { n, t: '工具' }] : T.find(x => x[0] === '#/help/' + u)).filter(Boolean), ...near(T)])]"),
        ("同一名詞列兩次", check_syn, "[...new Set([...near(T), ", "[...([...near(T), "), ("不限 3 筆", check_syn, ".filter(Boolean)])].slice(0, 3));", ".filter(Boolean)])]);"), ("工具沒標示", check_syn, "{ n, t: '工具' }", "{ n, t: '名詞說明' }"),
        ("名詞代號不存在", check_syn_ids, "['hl', '法人連買", "['hlx', '法人連買"), ("工具名稱不同", check_syn_ids, "'複利', '複利']", "'複利', '複利試算']"),
        ("不去重複", check_seen, ".filter(x => x !== c)]", "]"), ("記 9 檔", check_seen, ".filter(x => x !== c)].slice(0, 8)", ".filter(x => x !== c)].slice(0, 9)"), ("舊的在前", check_seen, "[c, ...seen().map(h => h[0]).filter(x => x !== c)]", "[...seen().map(h => h[0]).filter(x => x !== c), c]"),
        ("沒有的代號也記", check_seen, "App.seen = c => { if (row(c)) ", "App.seen = c => { "), ("認得內建屬性", check_seen, "/^\\d/.test(c) && ", ""), ("漏掉沒有行情的", check_seen, " || L?.gone?.[c]); };", "); };"), ("漏掉 ETF", check_seen, "(L?.stocks[c] || L?.etfs?.rows[c] ", "(L?.stocks[c] "),
        ("有字時也列", check_seen, "if (!input.value && list.hidden) show(); });", "if (list.hidden) show(); });"), ("沒有標題", check_seen, "<span>最近看過</span>", "<span></span>"), ("刪到空白不列", check_seen, "document.activeElement === input) return show();", "0) return show();"),
        ("↓ 不打開", check_keys, "      if (!input.value && list.hidden) show();\n", ""), ("收起後仍進入", check_keys, "list.hidden = true; active = -1; };", "list.hidden = true; };"), ("沒選取就進入", check_keys, "hits = seen(); active = -1; draw(); };", "hits = seen(); active = 0; draw(); };"),
        ("Esc 後又打開", check_escape, " && document.activeElement === input) return show();", ") return show();"),
        ("清除沒刪", check_clear, "localStorage.removeItem('tw.seen');", ""), ("清除只刪清單", check_clear, "localStorage.removeItem('tw.seen')", "localStorage.setItem('tw.seen', '[]')"), ("焦點不見", check_clear, " input.focus(); show();", " show();"), ("清除後清單還在", check_clear, " input.focus(); show();", " input.focus();"),
        ("留在變數裡", check_clear, "JSON.parse(localStore('seen', '[]'))", "(App.sn = App.sn || JSON.parse(localStore('seen', '[]')))"),
        ("壞資料出錯", check_bad, ".slice(0, 8); } catch (e) { return []; } };", ".slice(0, 8); } finally {} };"), ("清除時不能用會出錯", check_bad, "try { localStorage.removeItem('tw.seen'); } catch (err) { /* 忽略 */ }", "localStorage.removeItem('tw.seen');"), ("沒載入時出錯", check_bad, "(L?.stocks[c]", "(L.stocks[c]"), ("舊內容不去重複", check_bad, "[...new Set(JSON.parse(localStore('seen', '[]')))]", "JSON.parse(localStore('seen', '[]'))"),
        ("畫好前就記", check_route, "    if (page === 'stock') App.seen?.(arg);", "    ;"), ("其他頁也記", check_route, "if (page === 'stock') App.seen?.(arg);", "App.seen?.(arg);"), ("沒有 seen 會出錯", check_route, "App.seen?.(arg)", "App.seen(arg)"),
        ("換網址時不停記", check_hop, "scrollKey = null;\n    setTimeout(", "\n    setTimeout("), ("離開時的位置沒記", check_hop, "if (k) scrollAt[k] = window.scrollY; scrollKey", "scrollKey"), ("沒換頁時不恢復", check_hop, "scrollKey = scrollKey || k;", ""),
        ("換頁途中又寫", check_hop, "if (App.hop !== App.nav && history", "if (history"), ("換頁後又改回舊的鍵", check_hop, "if (App.nav === n) { scrollKey = scrollKey || k;", "{ scrollKey = k;"),
        ("別處也讀", check_private, "function setGroup(", "const zz = localStore('seen', '');\nfunction setGroup("),
    ]
    miss = [n for n, f, a, b in R if f(_mut(APP, a, b))]
    assert not miss, miss
    print(f"  反證 {len(R) + 6} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print("OK", n)
    print("全部通過")
