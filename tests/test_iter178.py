"""第 178 輪測試（QA174-2、QA176-3、QA164-3、QA164-4、QA166-3）：兩個分頁排序自選不互相蓋掉、檔案時間在未來時照常顯示、
手續費折扣的單位提醒用在自選與個股頁首、試算離開代號後不留上一檔的價格、搜尋沒有結果時會念出。不連網、不連資料庫。"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests")]
sys.dont_write_bytecode = True
import test_iter56 as T56  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, TOOLS, HTML, README = (SRC(p) for p in ("site/app.js", "site/tools.js", "site/index.html", "README.md"))
_grab, _node = T56._grab, T56._node


# ─── QA174-2（R1060、R1061）───
def check_order(app=APP):
    """兩個分頁共用同一份自選：分頁 A 的畫面停在舊順序時排序，B 剛排好的、移除的、加入的都留著；只有一個分頁時和畫面順序相同（隨機 400 步）。"""
    fns = "\n".join(_grab(app, n) for n in ("watchArr", "syncWatch", "saveWatchOrder", "saveWatch"))
    o = _node("""
let store = '["1","2","3","E1","4","E2"]';
const tab = () => new Function('localStore', 'undoWatch', `const App = { watch: new Set(JSON.parse(localStore())) }; let watchRaw = localStore();\\n${SRC}\\nreturn { App, saveWatchOrder, saveWatch, syncWatch };`)((k, d, v) => v === undefined ? store : (store = v), () => {});
const SRC = """ + json.dumps(fns, ensure_ascii=False) + """;
const S = () => JSON.parse(store).join(), link = [];
const table = codes => { const R = codes.map(c => ({ dataset: { [c[0] === 'E' ? 'etf' : 'code']: c } })), tb = { rows: R, closest: () => ({ querySelector: s => ({ setAttribute: (a, v) => { link[0] = s + v; } }) }) };
  tb.fix = () => R.forEach((r, i) => { r.previousElementSibling = R[i - 1] || null; r.nextElementSibling = R[i + 1] || null; }); tb.fix(); return tb; };
const move = (t, tb, i, j) => { const [r] = tb.rows.splice(i, 1); tb.rows.splice(j, 0, r); tb.fix(); t.saveWatchOrder(tb, r, j < i); };   // 畫面上把第 i 列移到第 j 列
const ids = tb => tb.rows.map(r => r.dataset.code || r.dataset.etf).join(), out = {};
{ const A = tab(), B = tab(), a = table(['1', '2', '3', '4']), b = table(['1', '2', '3', '4']);
  move(B, b, 3, 1); out.b = S(); A.syncWatch(); move(A, a, 1, 0); out.a = [S(), link[0]];                                   // B 把 4 移到 2 上面，A 的畫面還是舊的，把 2 移到 1 上面
  B.syncWatch(); B.App.watch.delete('1'); B.App.watch.add('9'); B.saveWatch(); move(A, a, 2, 1); out.gone = S();             // B 移除 1、加入 9；A 還沒收到通知就把 3 移到 1 上面 → 改放在下一列 4 的上面
  move(A, a, 2, 3); out.dead = S(); }                                                                                       // A 移動已經被移除的 1：不會加回來
{ store = '["1","2","3","E1","4","E2","E3","5"]'; const A = tab(), s = table(['1', '2', '3', '4', '5']), e = table(['E1', 'E2', 'E3']); let x = 7, bad = 0; const rnd = n => (x = x * 1103515245 + 12345 & 0x7fffffff) % n;
  for (let k = 0; k < 400; k++) { const tb = rnd(2) ? s : e, n = tb.rows.length, i = rnd(n), j = rnd(n); if (i === j) continue; move(A, tb, i, j);
    const W = JSON.parse(store); if (W.length !== 8 || W.filter(c => c[0] !== 'E').join() !== ids(s) || W.filter(c => c[0] === 'E').join() !== ids(e)) bad++; }
  out.bad = bad; }
{ store = '["E1","E2","1","2","3"]'; const A = tab(); A.App.latest = { stocks: { 1: 1, 2: 1, 3: 1 } }; move(A, table(['1', '2', '3']), 2, 0); out.front = S(); }   // QA178-1：先加 ETF 的人排好股票，今日頁前 5 檔才看得到
console.log(JSON.stringify(out));""")
    ges = _grab(app, "watchGestures")
    return ("saveWatchOrder(tb, tr, e.key === 'ArrowUp');" in ges and "if (tr.rowIndex !== i0) saveWatchOrder(tb, tr, tr.rowIndex < i0);" in ges and "i0 = tr.rowIndex;" in ges
            and (o is None or o == {"b": "1,4,2,3,E1,E2", "a": ["2,1,4,3,E1,E2", "#cmpS#/compare/2,1,4,3"], "gone": "2,3,4,E1,E2,9", "dead": "2,3,4,E1,E2,9", "bad": 0, "front": "3,1,2,E1,E2"}))


# ─── QA176-3（R1062）───
def check_time(app=APP):
    """檔案時間比伺服器現在的時間晚：latest.json 沒換就照常顯示；資料日較晚、latest.json 換了，以及時間正常的匯出中，照舊擋下。"""
    o = _node("const App = {}, out = [], H = (lm, date) => ({ get: k => k === 'last-modified' ? lm : k === 'date' ? date : null }), $ = () => ({ value: '' }), renderStatus = () => {}, reloadKeep = () => false;\n"
              + "\n".join(_grab(app, n) for n in ("newKey", "checkNew")) + r"""
let F; const getJSON = async () => F, L = x => ({ date: '2026-12-24', status: { exported_at: x } }), T = h => `Thu, 24 Dec 2026 ${h}:00:00 GMT`;
const go = async (lm, day = '2026-12-24', x = 'a') => { Object.assign(App, { latest: null, nav: 1 }); await checkNew('data/latest.json', L('a'), H(T('10'), T('12')), 1); App.latest = L('a'); F = L(x);
  return checkNew('data/stocks/1.json', { prices: { d: [day] } }, H(lm, T('14')), 1).then(() => 'ok', e => e.stale); };
(async () => { console.log(JSON.stringify([await go(T('20')), await go(T('13')), await go(T('14')), await go(T('20'), '2026-12-28'), await go(T('20'), '2026-12-24', 'b')])); })();""")
    return o is None or o == ["ok", 1, 1, 1, 2]


# ─── QA164-3（R1063）───
def check_low(app=APP, tools=TOOLS):
    """自選「持股」與個股頁首：有持股、折扣在 1 以下時提醒，寫明到哪裡改；沒有持股或正常折扣不寫；試算頁的文字不變。"""
    o = _node(tools.replace("window.renderTools = ", "globalThis.renderTools = ") + "\n" + "\n".join(_grab(app, n) for n in ("holdHead", "holdCap")) + r"""
const App = { latest: { date: '2026-12-24' }, dr: null }, md = d => d.slice(5).replace('-', '/'), esc = s => s, cls = () => '', holdY = () => '1', holdP = () => '1%', holdAll = () => '', noteHTML = s => s, holdFix = () => ''; let fee = '{"d":0.65,"m":20}', H = { 2330: [1000, 95000] }, u = 1n;
const fmt = (v, d = 0) => Number(v).toFixed(d), pfmt = v => String(v), holdLoad = () => H, localStore = () => fee, V = () => { const r = { c: '2330', h: H[2330], x: { n: 'a' }, u, T: 1n, kd: 's' }; return { f: tlFeePref(fee), today: '2026-12-25', all: {}, s: { rows: [r] }, e: { rows: [] } }; }, holdCalc = V;
const t = h => (h.match(/<div class="flow-note">.*?<\/div>/) || [''])[0], out = [t(holdHead('2330')), t(holdCap(V(), App.latest)), t(tlLow({ d: '0.65' }))];
u = null; out.push(t(holdHead('2330'))); u = 1n; fee = '{"d":6.5,"m":20}'; out.push(t(holdHead('2330')), t(holdCap(V(), App.latest))); fee = '{"d":0.65,"m":20}'; H = {}; out.push(holdHead('2330'), t(holdCap(V(), App.latest)));
console.log(JSON.stringify(out));""")
    w = lambda x: f'<div class="flow-note">0.65 折 = 手續費原價的 6.5%。如果是 65 折，請{x}填 6.5</div>'
    a = w('到<a href="#/tools/dt" style="color:var(--blue)">工具 › 交易成本</a>改')
    return o is None or o == [a, a, w(""), "", "", "", "", ""]


# ─── QA164-4（R1064）───
def check_leave(tools=TOOLS):
    """離開代號，或下一檔讀不到：上一檔帶入的價格、股利、殖利率都不留；折扣、股數等設定留著；沒有代號時自己填的不會被清。"""
    o = _node(tools.replace("window.renderTools = ", "globalThis.renderTools = ") + r"""
const view = {}, node = { addEventListener() {} }, $ = s => s === '#view' ? view : node, App = { latest: { date: '2026-12-24', nd: '2026-12-28', stocks: { 1101: { n: 'a' }, 1102: { n: 'b' }, 1103: { n: 'c' } } } };
const esc = String, fmt = (v, d = 0) => Number(v).toFixed(d), pfmt = String, md = String, cls = () => '', sgn = String, segHTML = () => '', pageTabsHTML = () => '', onSeg = () => {}, localStore = () => null, holdLoad = () => ({}), holdKind = () => 's', evName = () => '', dfmt = String;
const loadStock = async c => { if (c === '1102') throw { net: true }; if (c === '1103') return new Promise(() => {}); return { name: 'a', prices: { d: ['2026-12-23', '2026-12-24'], c: [10, 25] }, fund: { dy: 5 }, dv: [{ d: '2026-12-23', t: '息', c: 1.5, p: 26, r: 24.5 }] }; };
const get = () => [TL.dt.b, TL.dt.ref, TL.pl.p1, TL.dv.p, TL.dv.c, TL.dv.y1, TL.cp.y, TL.ac.cur].join('|');
(async () => { const out = []; await renderTools('dt?c=1101'); TL.dt.d = '6'; TL.dt.n = '3000'; out.push(get()); await renderTools('dt'); out.push(get(), TL.dt.d + TL.dt.n);
  TL.dt.b = '99'; await renderTools('dt'); out.push(TL.dt.b); await renderTools('dt?c=1101'); await renderTools('dt?c=1102').catch(e => out.push(!!e.net)); await renderTools('dt'); out.push(get()); await renderTools('dt?c=1101'); renderTools('dt?c=1103'); await renderTools('dt'); out.push(get()); console.log(JSON.stringify(out)); process.exit(0); })();""")
    return o is None or o == ["25|25|25|25|1.5|1.5|5|25", "|||||||", "63000", "99", True, "|||||||", "|||||||"]


# ─── QA166-3（R1065）───
def check_say(app=APP):
    """沒有結果時念一次，接著打字還是沒有就不重複；有結果或收起時清掉；沒有搜尋時不動選股寫的檔數。"""
    o = _node("""const log = [], say = { set textContent(v) { log.push(v); } }, App = {}, q = { setAttribute() {}, removeAttribute() {} }; let none = false;
const l = { hidden: true, querySelectorAll: () => [], querySelector: s => s === '.qnone' && none ? {} : null, setAttribute() {}, removeAttribute() {} }, $ = s => ({ '#q': q, '#qList': l, '#say': say })[s];
""" + _grab(app, "ariaList") + """
const go = (h, n) => { l.hidden = h; none = n; ariaList(); log.push('/'); }; go(true, false); go(false, false); go(false, true); go(false, true); go(false, false); go(false, true); go(true, true); go(true, true);
console.log(JSON.stringify(log.join('')));""")
    n = "找不到符合的搜尋結果"
    return (o is None or o == f"//{n}///{n}///") and '<div class="qnone">找不到「' in app


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + TOOLS + readme).splitlines() if "第 178 輪" in x)
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "tools.js"))
            and readme.count("- 第 178 輪") == 1 and readme.count("python3 tests/test_iter178.py ") == 1 and not [w for w in WORDS if w in new])


def test_all():
    for f in (check_order, check_time, check_low, check_leave, check_say, check_files):
        assert f(), f.__name__


def test_contrast():
    if _node("console.log('1')") is None:
        return
    rows = [
        ("整張照畫面存回", check_order, "app", "App.watch = new Set(W.sort(", "App.watch = new Set([...tb.rows].map(id).concat(W).sort("),
        ("鄰列不在了", check_order, "app", "while (s && !App.watch.has(id(s)))", "while (0)"), ("加回移除的", check_order, "app", "if (s && App.watch.has(c)) {", "if (s) {"),
        ("沒有先讀", check_order, "app", "function saveWatchOrder(tb, tr, up) {\n  syncWatch();", "function saveWatchOrder(tb, tr, up) {"), ("往下移放錯", check_order, "app", "(up ? 0 : 1)", "0"),
        ("沒移動也存", check_order, "app", "if (tr.rowIndex !== i0) saveWatchOrder", "saveWatchOrder"),
        ("未來時間照擋", check_time, "app", " && !(lm > t('date'))", ""), ("一律不擋", check_time, "app", "!(lm > t('date'))", "false"),
        ("自選沒提醒", check_low, "app", "    x.length && tlLow(V.f, 1),\n", ""), ("沒有持股也提醒", check_low, "app", "x.length && tlLow(V.f, 1)", "tlLow(V.f, 1)"), ("頁首沒提醒", check_low, "app", " + (x.u == null ? '' : tlLow(V.f, 1))", ""),
        ("沒寫到哪裡改", check_low, "tools", "${at ? ", "${0 ? "), ("離開代號或讀不到留著", check_leave, "tools", "  clear();   // QA178-2", "  //"), ("ETF 留在前面", check_order, "app", ".sort((a, b) => !App.latest?.stocks[a] - !App.latest?.stocks[b])", ""),
        ("每個字都念", check_say, "app", "if (!no !== !App.sayNo) ", ""), ("一直清掉檔數", check_say, "app", "if ($('#say') && (no || App.sayNo)) {", "if (1) { App.sayNo = !no;"), ("沒有念", check_say, "app", "$('#say').textContent = no;", ";"),
    ]
    src, miss = {"app": APP, "tools": TOOLS}, []
    for name, chk, f, a, b in rows:
        assert src[f].count(a) == 1, (name, src[f].count(a))
        try:
            ok = chk(**{f: src[f].replace(a, b)})
        except Exception:  # noqa: BLE001 改壞到執行失敗也算擋下
            ok = False
        if ok:
            miss.append(name)
    assert not miss, miss
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("OK", n)
    print("全部通過")
