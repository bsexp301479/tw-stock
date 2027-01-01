"""第 151 輪測試（不連網、不連資料庫）：ETF 補充保費上限、自選「近一年股利」卡、持股占比、損益說明、搜尋。
實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter151.py"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter115 as T115  # noqa: E402
import test_iter122 as T122  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, TOOLS, HLP, HTML, README, CSS = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/tools.js", "site/help.js", "site/index.html", "README.md", "site/app.css"))
_mut, _grab = T115._mut, T28._grab

JS = T115.JS[:T115.JS.index("const S = {")].replace("s === '.star-ask' ? null", "s === '.star-ask' || s === '#view .w-dv' ? null") + r"""
const txt = h => h.replace(/<i style="width:(\d+)%"><\/i>/g, '~$1').replace(/<\/(div|span|summary|b)>/g, '|').replace(/<[^>]*>/g, '').replace(/\|+/g, '|');
const big = o => JSON.parse(JSON.stringify(o, (k, v) => typeof v === 'bigint' ? Number(v) : v)), wait = () => new Promise(r => setTimeout(r, 5));
const P = { d: ['2025-01-02', '2026-12-22'], c: [100, 100] }, dv = (d, c, t = '息') => ({ d, t, c }), CH = [{ d: '2026-08-01', t: '權', k: 's', p: 100, r: 95 }];
const F = {
  A: { prices: P, dv: [dv('2025-12-22', 9), dv('2025-12-23', 1.23456), dv('2026-03-17', 5.000011), dv('2026-12-22', 0.33)], dvy: { y: [[2025, 10, 0, 2], [2026, 5.33, 0, 2]] } },   // 滿 365 天的不算
  B: { prices: P, dv: [dv('2026-07-01', null, '權')], dvy: { y: [[2025, 2, 0, 1], [2026, 0, 100, 0]] } },          // 只有配股；今年次數較少，不列「少」
  C: { prices: P, dv: [dv('2026-02-01', 1), dv('2026-07-01', null, '權息')] },                                     // 沒有拆開現金：整檔不算
  D: { prices: P, dv: [dv('2026-07-01', 2)], ev: CH, dvy: { y: [[2025, 3, 0, 1], [2026, 2, 0, 1]] } },             // 有配股
  E: { prices: { d: ['2026-06-01'], c: [100] }, dv: [dv('2026-07-01', 0.5)], dvy: { y: [[2025, 1, 0, 2], [2026, 0.5, 0, 1]] } },   // 未滿一年；今年次數比去年少
  '0056': { prices: P, dv: [dv('2026-07-01', 4)] },
};
function mk(hold, files = F) {
  const T = open(hold), st = {}, el = T.els['#view .w-dv'] = { innerHTML: '', hidden: true };
  Object.keys(hold).filter(c => !/^0/.test(c)).forEach(c => { st[c] = { n: '股' + c, c: c === 'X' ? null : 100, ch: 0 }; });
  T.els['#view .w-dv details'] = T.det = {}; T.el = el; T.files = files; T.log = []; T.now = 0; T.max = 0; T.hang = [];
  T.run(SRC.stk.match(/^const dvYear = .*$/m)[0] + '\n' + SRC.stk.match(/^const dfmt = .*$/m)[0]);
  T.run(`Object.assign(App.latest, { stocks: ${JSON.stringify(st)}, gone: {}, etfs: { rows: { '0056': { n: '高股息', c: 50, ch: 0, dvc: 4, dvm: 1.53 }, '0057': { n: '沒配息', c: 50, ch: 0 }, '0058K': { n: '外幣檔', c: 9, ch: 0, dvc: 1 }, '0059B': { n: '沒收盤', c: null, dvc: 1 } } } });
    App.nav = 1; App.watch = new Set(${JSON.stringify(Object.keys(hold))}); saveWatch(); localStore('hold', null, '${JSON.stringify(hold)}');
    holdLoad = () => (${JSON.stringify(hold)}); holdSp = () => ''; dyLoad = () => {};`);   // 第 181 輪的近 20 日增減由 test_iter181 測
  T.run('(f => { loadStock = f; })')(async (c, dir) => { T.log.push(c + '/' + dir); T.max = Math.max(T.max, ++T.now); await (T.hang.includes(c) ? new Promise(r => { T.go2 = r; }) : wait()); T.now--;
    if (!T.files[c]) throw Error('x'); return T.run('App.stockCache')[c] = T.files[c]; });
  T.html = () => txt(el.innerHTML); T.dv = () => big(T.run('holdDv(holdView())'));
  return T;
}
const Q = c => Object.fromEntries(c.map(x => [x, [x === 'A' ? 1500 : 1000, 5000]]));
const S = {
  // 金額：每次 = 股數 × 每股（小數 4 位）元以下捨去；1,500 × 1.2346 = 1,851.9、× 5 = 7,500、× 0.33 = 495
  async calc() { const T = mk(Q(['A', 'B', 'C', 'D', 'E', 'G', 'X', '0056', '0057', '0058K', '0059B'])); await T.run('dvLoad()'); const o = T.dv(); return [o, T.html(), T.el.hidden, T.log.sort().join()]; },
  // 讀取：同時最多 4 檔、每檔一次；失敗的不再自動重讀；全部讀完前先寫已讀取的；說明展開的維持展開
  async load() { const c = 'ABDEHIJKLM'.split(''), T = mk(Q(c), Object.fromEntries(c.filter(x => x !== 'H').map(x => [x, F.E]))); T.det.open = true; const p = T.run('dvLoad()'), a = T.html(); T.run('dvLoad()'); await p; const n = T.log.length; await T.run('dvLoad()');
    return [T.max, n, new Set(T.log).size, T.log.length, a.includes('讀取中，還有 10 檔'), T.html().includes('讀取中'), T.html().includes('沒有計入（暫時讀不到資料）：股H　重新載入'), T.det.open]; },
  // 換頁後不再讀；換到別的欄位（卡片不在）讀完手上的就停；重新載入（換頁次序加 1）會再讀失敗的
  async stop() { const c = 'ABDEHIJKLM'.split(''), f = Object.fromEntries(c.map(x => [x, F.E])), T = mk(Q(c), f), p = T.run('dvLoad()'); T.run('App.nav++'); await p; const a = T.log.length;
    const U = mk(Q(c), f), q = U.run('dvLoad()'), el = U.els['#view .w-dv']; U.els['#view .w-dv'] = null; await q; const b = U.log.length; U.els['#view .w-dv'] = el; await U.run('dvLoad()');
    const R = mk(Q(['A', 'G'])); await R.run('dvLoad()'); R.files = { ...F, G: F.E }; R.run('App.nav++'); await R.run('dvLoad()'); return [a, b, U.log.length, R.log.join(), /讀不到/.test(R.html())]; },
  // 一檔卡住：其他照算
  async hang() { const T = mk(Q(['A', 'E'])); T.hang = ['A']; const p = T.run('dvLoad()'); await wait(); await wait(); const a = T.html(); T.go2(); await p; return [/讀取中，還有 1 檔\|已讀取的合計 \|?500\|? 元/.test(a), T.html().includes('已讀取的')]; },
  // 沒填持股整張不出現；有持股但沒有股利
  none() { const T = mk({}), U = mk(Q(['0057'])); T.run('dvDraw()'); U.run('dvDraw()'); return [T.el.hidden, T.el.innerHTML, U.el.hidden, U.html().includes('|計入的持股近一年沒有現金股利|'), U.html().includes('1 月')]; },
  // 占比：分母不含外幣、沒有收盤價；只有一檔、只有一種時不寫多餘的
  share() { const w = h => { const V = mk(h).run('holdView()'), f = x => x.w ? txt(x.w) : null; return [V.s.rows.concat(V.e.rows).map(f), f(V.s.sum), f(V.e.sum), f(V.all)]; };
    return [w({ A: [2000, 1], B: [1, 1], '0056': [2000, 1], '0058K': [9e6, 1], '0059B': [9e6, 1] }), w({ A: [1000, 1], '0058K': [1, 1] }), w({ A: [1000, 1], B: [2000, 1] }), (mk({ A: [1000, 1], B: [2000, 1] }).run('holdTable(holdView().s, false, holdView())').match(/占 [\d.]+%/g) || []).join()]; },
  // 補充保費：股票照舊，ETF 寫上限
  nhi() { const T = mk({}), f = (k, n) => { const h = T.run(`tlDvOut({ mk: 'l', k: '${k}', p: '50', c: '1.72', s: '0', n: '${n}' }, null)`); return [/補充保費<\/th><td[^>]*>(.*?)<\/td>/.exec(h)[1], /二代健保補充保費：[^<]*/.exec(h)[0]]; }; return [f('s', 20000), f('e', 20000), f('e', 1000)[0]]; },
  // 實際資料：每一檔用真正的 loadStock 換算後，卡片的合計和個股頁那一行（dvSumHTML）、ETF 頁的 dvc 相同
  real() { const fs = require('fs'), L = JSON.parse(fs.readFileSync(SRC.data + 'latest.json')), T = open({}), o = { n: 0, un: 0, sum: 0, m: Array(12).fill(0), bad: [] };
    T.run((/^async function loadStock[\s\S]*?^}/m.exec(SRC.app)[0]) + '\n' + SRC.stk.match(/^const dvYear = .*$/m)[0] + '\n' + SRC.stk.match(/^const dfmt = .*$/m)[0] + '\n' + /^function dvSumHTML[\s\S]*?^}/m.exec(SRC.stk)[0]);
    T.run('(L => { App.latest = L; holdSp = () => ""; })')(L); T.run('(f => { getJSON = f; })')(async u => JSON.parse(fs.readFileSync(SRC.data + u.slice(5))));
    return (async () => { for (const [c, e] of Object.keys(L.stocks).map(c => [c, 0]).concat(Object.keys(L.etfs.rows).map(c => [c, 1]))) {
      const x = e ? L.etfs.rows[c] : L.stocks[c]; if (x.c == null || e && !x.dvc || e && /[KC]$/.test(c)) continue;
      const d = await T.run('loadStock')(c, e ? 'etfp' : 'stocks'), v = big(T.run(`holdDv(holdCalc(App.latest, ['${c}'], { '${c}': [10000, 100] }, null, '2026-12-23'))`)), h = e ? '' : T.run('(d => dvSumHTML(d.dv, d.ev, 1))')(d);
      const old = !e && T.run('(d => dvYear(d.dv).old.length)')(d);      // 第 260 輪 R1372：個股頁不含去年較早那次（第 257 輪），自選的卡片兩次都算，本來就不同
      const want = e ? x.dvc : h.includes('沒有拆開') ? null : h ? +/<b>([\d,.]+)<\/b>/.exec(h)[1].replace(/,/g, '') : 0; if (old ? 0 : want === null ? v.un.length !== 1 : v.un.length || Math.abs(v.sum - want * 10000) > 1.01) o.bad.push([c, v.sum, want]);
      o.n++; o.un += want === null; o.sum += v.sum; v.m.forEach((a, i) => { o.m[i] += a; }); } return o; })(); },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.stack.slice(0, 400); } } console.log(JSON.stringify(out)); })();
"""


def run(app=APP, tools=TOOLS, only=None):
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"app": app, "tools": tools, "stk": STK, "only": only, "data": str(ROOT / "site/data") + "/"}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-600:]}


V100 = 100 * 1000 * 100                                                                        # 1,000 股 × 100 元（分）
NOTE_S = "二代健保補充保費：單次股利 2 萬元以上扣 2.11%，元以下四捨五入，單次以 1,000 萬元為上限；同一基準日的股票股利以面額一起計入，本頁只算現金股利。"


def ok_calc(o):
    d, h, hid, log = o
    return (d["m"] == [0, 0, 7500, 0, 0, 0, 6500, 0, 0, 0, 0, 2346] and d["sum"] == 16346 == sum(d["m"]) == sum(r[1] for r in d["rows"]) and d["up"] == 4000
            and d["rows"] == [["股A", 9846], ["高股息", 4000], ["股D", 2000], ["股E", 500]] and (d["un"], d["nc"], d["fx"], d["chg"], d["y1"], d["hi"], d["bad"]) == (["股C"], ["股X", "沒收盤"], ["外幣檔"], ["股D"], ["股E"], ["高股息"], ["股G"])
            and d["low"] == ["股A 10 → 5.33"] and d["v"] == V100 * 1.5 + V100 * 3 + V100 / 2 * 2 and d["T"] == 5000 * 6500 and d["wait"] == [] and not hid
            and log == "A/stocks,0056/etfp,B/stocks,C/stocks,D/stocks,E/stocks,G/stocks".replace("A/stocks,0056/etfp", "0056/etfp,A/stocks")
            and all(t in h for t in ("過去 365 天的除息紀錄 × 現在的股數，不是預估", "合計 16,346| 元　÷ 市值 2.97%|　÷ 成本 5.03%|", "3 月| 7,500|~100|", "7 月| 6,500|~86|", "1 月| 0|~0|", "2026 年每股現金比 2025 年少（元）：股A 10 → 5.33|",
                                     "1.5 倍以上：高股息（共 4,000 元，占合計 24.5%）", "金額可能有出入：股D|", "只含掛牌以來的股利：股E|", "（官方表沒有拆開現金與配股）：股C|", "（沒有收盤價）：股X、沒收盤|", "（外幣 ETF）：外幣檔|", "未扣稅與費用",
                                     "各檔金額（元）：股A 9,846、高股息 4,000、股D 2,000、股E 500")))


WANT = {
    "load": [4, 10, 10, 10, True, False, True, True],
    "stop": [4, 4, 10, "A/stocks,G/stocks,G/stocks", False],
    "hang": [True, False],
    "none": [True, "", False, True, False],
    "share": [[["占 66.6%|", "占不到 0.1%|", "占 33.3%|", None, None], "占 66.7%|", "占 33.3%|", None], [[None, None], None, None, None], [["占 33.3%|", "占 66.7%|"], None, None, None], "占 33.3%,占 66.7%"],
}


def good(k, v):
    if k == "calc":
        return isinstance(v, list) and ok_calc(v)
    if k == "nhi":
        return isinstance(v, list) and v[0] == ["726 元（2.11%）", NOTE_S] and v[1][0] == '最多 726 元（2.11%）<br><span class="small">整筆配息都計入時</span>' and all(t in v[1][1] for t in ("依配息組成", "收益平準金、資本利得不計入", "以發行人的收益分配通知為準")) and "利息" not in v[1][1] and v[2] == "未達 2 萬元，不扣"
    if k == "real":
        return isinstance(v, dict) and not v["bad"] and v["sum"] == sum(v["m"])
    return v == WANT[k]


def test_scenarios():
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    o = run()
    bad = {k: v for k, v in o.items() if not good(k, v)}
    assert not bad and len(o) == 8, json.dumps(bad, ensure_ascii=False)[:2500]
    print(f"  實際資料 {o['real']['n']} 檔和個股頁相同（{o['real']['un']} 檔官方表沒有拆開）")


def test_real_python():
    """實際資料另外用 Python 從檔案算一次各月分布（不經過網站程式），和 real 的合計比對。"""
    if not shutil.which("node"):
        return
    L = json.loads(SRC("site/data/latest.json"))
    t, m = date.fromisoformat(L["date"]), [0] * 12
    ago = lambda s: (t - date.fromisoformat(s)).days
    for c, x in [*L["stocks"].items(), *L["etfs"]["rows"].items()]:
        e = c not in L["stocks"]
        if x.get("c") is None or e and (not x.get("dvc") or c[-1] in "KC"):
            continue
        d = json.loads(SRC(f"site/data/{'etfp' if e else 'stocks'}/{c}.json"))
        r = [v for v in d.get("dv") or [] if ago(v["d"]) < 365 and v["t"] != "權"]
        if any(v.get("c") is None for v in r):
            continue
        for v in r:
            n = 1
            for k in (d.get("dvy") or {}).get("k") or []:
                n *= k[1] if v["d"] < k[0] else 1
            m[int(v["d"][5:7]) - 1] += int(v["c"] / n * 1e4 + 0.5 + 1e-6)                    # 10,000 股
    got = run(only=["real"])["real"]["m"]
    assert max(abs(a - b) for a, b in zip(m, got)) <= 2, (m, got)


def check_wire(app=APP):
    ed, ho = _grab(app, "holdEdit"), _grab(app, "holdWire")
    rw = _grab(app, "renderWatch")
    return (ed.rstrip().endswith("if (sec.querySelector('.w-dv')) dvLoad();\n}") and "if (sec.querySelector('.w-dv')) dvLoad();\n  holdMob(sec);\n}" in ho
            and rw.index("holdTable(HV.e, true, HV)") < rw.index("${HV ? '<div class=\"card w-dv\" hidden></div>' : ''}") < rw.index("watchGone(gone)")
            and "if (to === 'dv') App.watchCols = 'hold'; renderWatch();" in app and "to === 'dv' ? '#view .w-dv'" in app
            and "未實現損益只比較股價與成本，不含持有期間領到的股利，也不會因除息自動調整。" in _grab(app, "holdCap") and "不含外幣與沒有收盤價的" in _grab(app, "holdCap"))


def check_search(app=APP):
    o = T122.run("const A = tab(); return ['領息', '配股', '補充保費'].map(A.type);", app)
    return o is None or o == [["#/today/ov", "#/watch/dv"], ["#/help/exd"], ["#/help/nhi", "#/tools/dv"]]


def test_wire():
    assert check_wire() and check_search()


def _new(app=APP):
    return app[app.index("// 第 151 輪 B148-2"):app.index("// 第 115 輪 F114-5（R548）")]


def test_private():
    """卡片不寫入瀏覽器、不印、不組網址；讀檔只用代號。"""
    n = _new()
    assert not any(t in n for t in ("localStore(", "localStorage", "console.", "fetch(", "location", "holdSave")) and re.findall(r"loadStock\((.*?)\);", n) == ["x.c, x.e ? 'etfp' : 'stocks'"] * 2


def test_files():
    for f, s in (("app.js", APP), ("tools.js", TOOLS), ("help.js", HLP), ("app.css", CSS)):
        assert f"{f}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}" in HTML, f
    rows = [x for x in README.split("\n") if x.startswith("- 第 151 輪") or "test_iter151" in x]
    text = _new() + "".join(rows) + "".join(x for x in TOOLS.split("\n") if "ETF 依配息組成" in x) + "".join(x for x in HLP.split("\n") if "'nhi'" in x)
    assert len(rows) == 2 and not [w for w in ("買進", "賣出", "推薦", "保證", "建議", "便宜", "領先", "落後", "低估", "高估", "縮水") if w in text]
    assert all(n in APP for n in ("['#/watch/dv', '持股的近一年股利', '領息']",)) and T61.ROOT == ROOT


def test_contrast():
    if not shutil.which("node"):
        return
    rows = [("純配股當沒拆開", "calc", "app", ".y.filter(r => r.t !== '權')", ".y"), ("沒拆開當 0", "calc", "app", "if (r.some(r => r.c == null)) { o.pyBad = 1; return o.un.push(n); }", ""), ("沒有每次捨去", "calc", "app", "+ 1e-6)) / 10000n", "+ 1e-6)) / 9999n"),
            ("外幣併入", "calc", "app", "if (x.fx || x.v == null) return o[x.fx ? 'fx' : 'nc'].push(n);", "if (x.v == null) return o.nc.push(n);"), ("月份差一", "calc", "app", "r.d.slice(5, 7) - 1]", "r.d.slice(5, 7) % 12]"), ("沒配息的 ETF 也讀檔", "calc", "app", "x.e && !x.x.dvc ? {} : ", ""),
            ("股本變動沒寫", "calc", "app", "if (chg) o.chg.push(n);", ""), ("股本變動也比去年", "calc", "app", "if (!cc && a && b", "if (a && b"), ("次數沒比", "calc", "app", "&& a[3] >= b[3]", ""), ("成本當市值", "calc", "app", "÷ 市值 ${pc(o.v)}", "÷ 市值 ${pc(o.T)}"),
            ("未滿一年沒寫", "calc", "app", "o.y1.push(n)", "0"), ("一次全送", "load", "app", "Promise.all([1, 2, 3, 4]", "Promise.all([1, 2, 3, 4, 5]"), ("重複開始", "load", "app", "if (dvLoad.on === nav) return;", ""), ("失敗後一直讀", "load", "app", "dvBad.add(nav + x.c)", "0"),
            ("說明收起來", "load", "app", "if (op && !el.hidden) $('#view .w-dv details').open = true;", "$('#view .w-dv details').open = false;"), ("換頁後照讀", "stop", "app", "const next = () => nav === App.nav && ", "const next = () => "), ("換欄位後照讀", "stop", "app", "$('#view .w-dv') && holdDv(", "holdDv("),
            ("重新載入不讀", "stop", "app", "dvBad.has(App.nav + x.c)", "[...dvBad].some(b => b.endsWith(x.c))"), ("等全部讀完", "hang", "app", "    dvDraw();\n  } }));", "  } }));"), ("沒持股也出現", "none", "app", "if (!V.s.rows.concat(V.e.rows).some(x => x.h)) return '';", ""),
            ("外幣也有占比", "share", "app", "A.filter(r => !r.fx)", "A"), ("一檔也寫", "share", "app", "if (all.n > 1) [", "if (all.n) ["), ("寫 0.0%", "share", "app", "p < 0.05 ? '不到 0.1' : ", ""), ("表格沒寫", "share", "app", "${x.w || ''}", ""),
            ("ETF 寫確定金額", "nhi", "tools", "(e ? '最多 ' : '') + ", ""), ("ETF 說明沒換", "nhi", "tools", "    e ? '二代健保補充保費：", "    0 ? '二代健保補充保費："), ("股票也寫最多", "nhi", "tools", "(e ? '最多 ' : '')", "'最多 '")]
    miss = []
    for n, k, f, a, b in rows:
        src = {"app": APP, "tools": TOOLS}
        src[f] = _mut(src[f], a, b)
        if good(k, run(**src, only=[k]).get(k)):
            miss.append(n)
    for n, g, a, b in (("編輯後沒更新", check_wire, "  if (nx) nx.outerHTML = watchNx();\n  if (sec.querySelector('.w-dv')) dvLoad();\n", "  if (nx) nx.outerHTML = watchNx();\n"), ("沒有損益說明", check_wire, "不含持有期間領到的股利", ""), ("連結沒切到持股", check_wire, "if (to === 'dv') App.watchCols = 'hold'; ", ""),
                       ("找不到領息", check_search, "'即將除息、領息、", "'即將除息、"), ("找不到配股", check_search, "股票股利、配股'", "股票股利'"), ("補充保費沒有工具", check_search, ", ['#/tools/dv', '補充保費', '除權息']", "")):
        if g(_mut(APP, a, b)):
            miss.append(n)
    assert not miss, miss
    print(f"  {len(rows) + 6} 項反證都抓得到")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
