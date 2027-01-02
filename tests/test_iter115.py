"""第 115 輪（不連網、不連資料庫）：試算的證交稅種類和持股表同一個判斷（R547）、個股頁首的持股（R548）、試算帶入持股（R549）、只有 1 月時寫「1 月累計」（R550）。
在 node 載入整份 app.js、tools.js（假的 localStorage、固定日期），依序開試算頁；最後的 test_contrast 把原始碼改壞（反證），確認對應的情境會失敗。

  python3 tests/test_iter115.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, TOOLS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/tools.js", "site/index.html", "README.md"))
_mut = T52._mut

JS = r"""
const vm = require('vm'), SRC = JSON.parse(require('fs').readFileSync(0, 'utf8')), cut = (s, a, b) => { const i = s.indexOf(a); return s.slice(i, s.indexOf(b, i)); };
const HOLD = { 2330: [1000, 95000], '0050': [1357, 8012], '00679B': [5000, 2700], 9105: [2500, 900], '00788B': [1000, 3000], 9999: [10, 100] };
function open(hold = HOLD, today = '2026-12-23') {
  const T = { urls: [], logs: [], els: {}, view: { innerHTML: '' } }, store = new Map([['tw.watch', JSON.stringify(['2330', '0050', '00679B', '9105', '00788B', '2317', '9999'])], ['tw.hold', JSON.stringify(hold)]]);
  const log = (...a) => T.logs.push(a.join());
  const el = s => T.els[s] || (s === '#view' ? T.view : s === '#sHold' || s === '.star-ask' ? null : { addEventListener() {}, set innerHTML(v) {}, dataset: {}, classList: { toggle() {} } });
  const c = vm.createContext({ document: { addEventListener() {}, querySelector: el, querySelectorAll: () => [], documentElement: { dataset: {} } }, localStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)) },
    location: { hash: '' }, history: { replaceState: (a, b, u) => T.urls.push(u) }, console: { log, warn: log, error: log }, fetch: u => { T.urls.push(u); }, matchMedia: () => ({ matches: false }), addEventListener() {} });
  c.window = c; T.run = s => vm.runInContext(s, c); T.store = store;
  T.run(SRC.app); T.run(SRC.tools.replace('const tlToday =', 'let tlToday ='));
  T.run(`App.latest = { date: '2026-12-22', stocks: { 2330: { n: '台積電', c: 2145, ch: -50 }, 2317: { n: '鴻海', c: 225.5, ch: 1 }, 9105: { n: '泰金寶-DR', c: 6.09, ch: 0.1 }, 9136: { n: '巨騰-DR', c: 12.3, ch: 0 }, '2882B': { n: '國泰特乙', c: 60, ch: 0 } },
      etfs: { rows: { '0050': { n: '元大台灣50', c: 90.45, ch: -2.7 }, '00679B': { n: '元大美債20年', c: 26.35, ch: 0 }, '00788B': { n: '元大10年IG電能債', c: null }, '00631L': { n: '元大台灣50正2', c: 100, ch: 0 } } } };
    tlToday = () => '${today}'; BAD = {};
    loadStock = async (c, dir) => { if (BAD[c]) throw Object.assign(Error('x'), { net: true }); const x = App.latest.stocks[c] || App.latest.etfs.rows[c]; return { name: x.n, market: 'TWSE', prices: { d: ['2026-12-21', '2026-12-22'], c: [30, x.c] } }; };`);
  T.go = (tab, code) => T.run(`renderTools('${tab}${code ? '?c=' + code : ''}')`);
  T.ac = () => T.run("[TL.ac.p0, TL.ac.n0].join()"); T.dv = () => T.run("[TL.dv.n, TL.dv.cost].join()");
  T.kv = l => { const m = new RegExp(`<th>${l}</th><td[^>]*>(.*?)</td>`).exec(T.view.innerHTML); return m && m[1].replace(/<br>/g, ' ').replace(/<.*?>/g, ''); };
  T.tax = () => /證交稅：[^<]*/.exec(T.view.innerHTML)[0];
  T.hold = (c, v) => { const H = JSON.parse(store.get('tw.hold')); if (v) H[c] = v; else delete H[c]; store.set('tw.hold', JSON.stringify(H)); };
  T.head = c => T.run(`holdHead('${c}')`).replace(/<.*?>/g, '');
  return T;
}
const S = {
  // 種類、稅率說明、兩平價與檔數；存託憑證用股票的升降單位；特別股代號 B 結尾仍是股票
  async kind() { const T = open(), o = []; for (const c of ['2330', '0050', '00679B', '9105', '9136', '2882B', '00631L']) { await T.go('dt', c); o.push([c, T.run('TL.dt.k + TL.ac.k + TL.dv.k'), T.tax(), T.kv('損益兩平價（可成交）'), T.kv('需上漲')]); } return o; },
  // 同一檔：試算與持股表的稅率相同
  async same() { const T = open(), o = []; for (const c of ['2330', '0050', '00679B', '9105']) { await T.go('ac', c); o.push(T.run(`(() => { const V = holdCalc(App.latest, ['${c}'], holdLoad(), null, tlToday()), x = V.s.rows[0] || V.e.rows[0]; return x.kd === TL.ac.k && holdY(x.u) + ' 元'; })()`) === T.kv('未實現損益') && T.kv('未實現損益')); } return o; },
  // 存託憑證當沖不減半
  async dr() { const T = open(); await T.go('dt', '9105'); T.run("TL.dt.mode = 'dt'"); await T.go('dt', '9105'); return [T.tax(), T.run("tlTax('d', true, '2026-12-23').r")]; },
  // 頁首：有持股、沒有收盤、沒有行情、沒填持股、停徵過期
  head() { const T = open(), L = open(HOLD, '2037-01-01'); return [...['2330', '00679B', '00788B', '9999', '2317'].map(T.head), L.head('00679B'), L.head('0050')]; },
  // 自選鈕移除後那一行跟著消失
  star() { const T = open(); T.els['#sHold'] = { innerHTML: '' }; T.run("location.hash = '#/stock/2330'; starShow()"); const a = T.els['#sHold'].innerHTML.length > 0; T.run("App.watch.delete('2330'); saveWatch(); starShow()"); return [a, T.els['#sHold'].innerHTML]; },
  // 帶入；換到沒有持股的、沒有代號的，不留上一檔的持股；沒有持股時照舊（自己填的股數留著）
  async fill() { const T = open(), o = []; for (const c of ['2330', '0050', '2317', '2330', '']) { await T.go('dv', c); o.push(T.dv(), T.ac()); } const N = open({}); await N.go('dv', '2330'); o.push(N.dv(), N.ac()); N.run("TL.dv.n = '3000'"); await N.go('dv', '2317'); o.push(N.dv()); return o; },
  // 同一檔：改了持股再回來會更新；持股沒變時保留使用者改過的數字；平均成本已填其他筆或改過第 1 筆就不動；刪掉持股就清空
  async back() { const T = open(), o = [], go = async () => { await T.go('ac', '2330'); o.push(T.dv(), T.ac()); }; await go(); T.run("TL.dv.n = '7'"); await go(); T.hold('2330', [2000, 97500]); await go();
    T.run("TL.ac.p1 = '1000'"); T.hold('2330', [3000, 98000]); await go(); T.run("TL.ac.p1 = ''; TL.ac.p0 = '1'"); T.hold('2330', [1, 100]); await go(); T.run("TL.ac.p0 = TL.ac.n0 = ''"); T.hold('2330', [4, 400]); await go(); T.hold('2330', null); await go(); return o; },
  // 讀取失敗後重試仍會帶入
  async retry() { const T = open(); await T.go('ac', '2330'); T.run('BAD[2317] = 1'); await T.go('ac', '2317').catch(() => {}); const a = [T.dv(), T.ac()]; await T.go('ac', '2330'); return [...a, T.dv(), T.ac()]; },
  // 平均成本：持股不再加手續費，第 2 筆照算；改過第 1 筆就照一般買入；換一檔後自己填同樣的數字不算持股
  async cost() { const T = open(), o = [], r = async c => { await T.go('ac', c); o.push(T.kv('買入手續費合計'), T.kv('平均成本（含手續費）'), T.view.innerHTML.includes('第 1 筆是帶入的持股')); }; await r('2330'); T.run("TL.ac.p1 = '1000'; TL.ac.n1 = '1000'"); await r('2330'); T.run("TL.ac.n0 = '2000'"); await r('2330');
    await T.go('ac', '2317'); T.run("TL.ac.p0 = '950'; TL.ac.n0 = '1000'"); await r('2317'); return o; },
  // 不進網址、不送出、不印出；localStorage 的內容不變
  async priv() { const T = open(), h = T.store.get('tw.hold'); for (const t of ['dt', 'ac', 'dv']) await T.go(t, '0050'); T.head('0050'); const s = JSON.stringify([T.urls, T.logs, T.run('location.hash')]); return [/1357|80\.?12/.test(s), T.logs.length, T.store.get('tw.hold') === h, [...T.store.keys()].join()]; },
  // 月營收：1 月、2 月
  jan() { const src = cut(SRC.stk, '  const rng = ', '\n') + '; return rng;'; return [[1, 1], [2, 2], [3, 2]].map(([M, n]) => Function('M', 'both', 'ofc', src)(M, Array(n), false)); },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
WANT = {
    "kind": [["2330", "sss", "證交稅：股票 0.3%", "2,160", "3 檔"], ["0050", "eee", "證交稅：ETF 0.1%（當沖不減半）", "90.80", "7 檔"], ["00679B", "bbe", "證交稅：債券 ETF 停徵（至 2036/12/31；主動式自 2027/1/1 起）", "26.43", "8 檔"],
             ["9105", "dds", "證交稅：存託憑證 0.1%（當沖不減半）", "6.14", "5 檔"], ["9136", "dds", "證交稅：存託憑證 0.1%（當沖不減半）", "12.40", "2 檔"], ["2882B", "sss", "證交稅：股票 0.3%", "60.4", "4 檔"], ["00631L", "eee", "證交稅：ETF 0.1%（當沖不減半）", "100.40", "8 檔"]],
    "same": ["+1,185,509 元", "+13,721.81 元", "-3,437 元", "-7,314 元"],
    "dr": ["證交稅：存託憑證 0.1%（當沖不減半）", 10],
    "head": ["我的持股 1,000 股　平均成本 950.00　未實現損益 +1,185,509 元（+124.79%）　12/22 收盤，已扣出售手續費與稅，不含已領的股利", "我的持股 5,000 股　平均成本 27.00　未實現損益 -3,437 元（-2.55%）　12/22 收盤，已扣出售手續費與稅，不含已領的股利",
             "我的持股 1,000 股　平均成本 30.00　未實現損益 --", "我的持股 10 股　平均成本 1.00　未實現損益 --", "", "我的持股 5,000 股　平均成本 27.00　未實現損益 -3,437 元（-2.55%）　12/22 收盤，已扣出售手續費與稅，不含已領的股利；證交稅停徵期限已過，仍以 0 試算",
             "我的持股 1,357 股　平均成本 80.12　未實現損益 +13,721.81 元（+12.62%）　12/22 收盤，已扣出售手續費與稅，不含已領的股利"],
    "star": [True, ""],
    "fill": ["1000,950", "950,1000", "1357,80.12", "80.12,1357", "1000,", ",", "1000,950", "950,1000", "1000,", ",", "1000,", ",", "3000,"],
    "back": ["1000,950", "950,1000", "7,950", "950,1000", "2000,975", "975,2000", "3000,980", "975,2000", "1,1", "1,2000", "4,4", "4,4", "1000,", ","],
    "retry": ["1000,", ",", "1000,950", "950,1000"],
    "cost": ["0 元", "950.00", True, "1,425 元", "975.71", True, "4,132 元", "968.04", False, "1,353 元", "951.35", False],
    "priv": [False, 0, True, "tw.watch,tw.hold"],
    "jan": ["1 月", "1～2 月", "2 個同期月份"],
}


def run(app=APP, tools=TOOLS, stk=STK, only=None):
    node = shutil.which("node")
    if not node:
        return None
    p = subprocess.run([node, "-e", JS], input=json.dumps({"app": app, "tools": tools, "stk": stk, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-300:]}


def test_scenarios():
    o = run()
    if o is None:
        print("  （沒有 node，略過執行）")
        return
    bad = {k: (o.get(k), v) for k, v in WANT.items() if o.get(k) != v}
    assert not bad and "ERR" not in o, "\n".join(map(str, bad.items())) or o


def test_one_rule():
    """種類只有 holdKind 一份；停徵期限的常數沒有改；頁首那一行由 starShow 填。"""
    assert (APP + TOOLS + STK).count("/-DR$/") == 1 and APP.count("holdKind(") == 1 == TOOLS.count("holdKind(")
    assert "b: [0, '2036-12-31']" in TOOLS and "dt: [15, '2027-12-31']" in TOOLS
    assert APP.count('<div style="overflow-x:auto">我的持股 ') == 1                      # QA115-1：金額太長時手機頁面不撐寬
    assert STK.count('id="sHold"') == 1 and STK.count("  starShow();  ") == 1 and "hold" not in "".join(l for l in STK.splitlines() if "href=\"#/tools" in l and "#/etf/" not in l).replace("pill hold", "")


def test_files():
    sha = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    for f, s in (("app.js", APP), ("stock.js", STK), ("tools.js", TOOLS)):
        assert f'{f}?v={sha(s)}"' in HTML, f
    assert README.count("python3 tests/test_iter115.py ") == 1 and README.count("- 第 115 輪試算稅率與持股：") == 1


def test_contrast():
    if run(only=[]) is None:
        return
    rows = [
        ("債券 ETF 當一般 ETF", "kind", "tools", "k = holdKind(code, L.stocks[code] || E, !!E)", "k = E ? 'e' : 's'"), ("平均成本沒跟著改", "same", "tools", "{ cur: c, k });", "{ cur: c, k: E ? 'e' : 's' });"),
        ("存託憑證當股票", "same", "app", "/-DR$/.test(x.n) ? 'd' : 's'", "'s'"), ("特別股當債券 ETF", "kind", "app", "e ? (/[BC]$/.test(c) ||", "/B$/.test(c) ? 'b' : e ? (/[BC]$/.test(c) ||"),
        ("存託憑證用 ETF 升降單位", "kind", "tools", "const e = 'eb'.includes(o.k), f =", "const e = o.k !== 's', f ="), ("存託憑證當沖減半", "dr", "tools", "k === 's' && dt ? 'dt' : k", "'sd'.includes(k) && dt ? 'dt' : k"),
        ("沒填也顯示", "head", "app", "  if (!h) return '';\n  const V", "  if (!h) return '我的持股';\n  const V"), ("過期沒提醒", "head", "app", "tlTax(x.kd, false, V.today).over ?", "0 ?"), ("移除後還在", "star", "app", "  if ($('#sHold')) $('#sHold').innerHTML = holdHead(location.hash.split('/')[2]);\n", ""),
        ("上一檔的股數留著", "fill", "tools", "  if (TL.hold) Object.assign(TL.dv, { n: '1000', cost: '' });", ""), ("沒帶入", "fill", "tools", "  tlHold();\n", ""), ("沒有持股也改股數", "fill", "tools", "if (TL.hold) Object.assign(TL.dv, { n", "if (1) Object.assign(TL.dv, { n"),
        ("每次都蓋掉", "back", "tools", "  if (key === (TL.hold || '')) return;\n", ""), ("第 2 筆已填仍蓋掉", "back", "tools", " && [1, 2, 3, 4, 5, 6, 7, 8, 9].every(i => !A['p' + i] && !A['n' + i])", ""), ("改過第 1 筆仍蓋掉", "back", "tools", "(now === '|' || now === A.h) && ", ""),
        ("失敗後不再帶入", "retry", "tools", "  TL.hold = '';\n", ""), ("手續費重複計", "cost", "tools", "held ? [0] : ", ""), ("改過仍當持股", "cost", "tools", "!i && !!st.h && st.h === tlDec(BigInt(p), 2) + '|' + q", "!i && !!st.h"), ("換一檔後誤認", "cost", "tools", "cur: '', h: '' }", "cur: '' }"),
        ("印到主控台", "priv", "tools", "  TL.hold = key;\n", "  TL.hold = key; console.log(key);\n"), ("放進網址", "priv", "tools", "  TL.hold = key;\n", "  TL.hold = key; history.replaceState(null, '', key);\n"),
        ("1～1 月", "jan", "stk", "(M > 1 ? `1～${M} 月` : '1 月')", "`1～${M} 月`"),
    ]
    src = {"app": APP, "tools": TOOLS, "stk": STK}
    miss = [n for n, k, f, a, b in rows if run(**{f: _mut(src[f], a, b)}, only=[k]).get(k) == WANT[k]]
    assert not miss, miss


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
