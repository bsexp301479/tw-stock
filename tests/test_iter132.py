"""第 132 輪（不連網、不連資料庫）：分割、面額變更、大比例配股之前填的持股提醒換算（R650～R655）。hold_split 用造的資料執行；
網站沿用第 115 輪的假瀏覽器載入整份 app.js、tools.js；test_contrast 把原始碼改壞（反證）。實際資料只讀 site/data，還沒重新匯出時略過。

  python3 tests/test_iter132.py
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter90 as T90  # noqa: E402
import test_iter115 as T115  # noqa: E402

APP, TOOLS, HTML, README, EXP = T115.APP, T115.TOOLS, T115.HTML, T115.README, T90.EXP
D = date.fromisoformat

JS = T115.JS[:T115.JS.index("const S = {")] + r"""
const txt = h => h.replace(/<\/(td|div|tr|summary)>|<br>/g, '|').replace(/<[^>]*>/g, '').replace(/\|+/g, '|');
const SP = { 5904: [92.3, ['2026-08-10', 10, 1]], 6669: [2875, ['2026-09-02', 2.982803, 2]], 4747: [30.75, ['2026-08-31', 2, 1]], 6949: [81.9, ['2026-09-07', 20, 0]], 7000: [50, ['2026-02-02', 2, 0], ['2026-08-31', 4, 1]],
  '0053': [33.74, ['2026-12-08', 8, 1]], '00674R': [22.75, ['2026-04-22', 0.2, 1]], '00999K': [10, ['2026-05-04', 2, 1]], '00998': [10, ['2026-05-04', 2, 1]] };
function mk(hold, sp = SP) {
  const T = open(hold), st = { 5904: 60.2, 6669: 1545, 4747: 18, 6949: 36.6, 7000: 20 }, et = { '0053': 23.81, '00674R': 34.15, '00999K': 5, '00998': null };
  T.run(`Object.assign(App.latest.stocks, ${JSON.stringify(Object.fromEntries(Object.entries(st).map(([c, x]) => [c, { n: '股' + c, c: x, ch: 0 }])))}); Object.assign(App.latest.etfs.rows, ${JSON.stringify(Object.fromEntries(Object.entries(et).map(([c, x]) => [c, { n: 'E' + c, m: 'TWSE', c: x, ch: 0 }])))});
    Object.values(App.latest.stocks).forEach(s => { s.i = '半導體'; }); App.latest.gone = {}; App.latest.flow_date = App.latest.date; App.latest.sp = ${JSON.stringify(sp) || 'undefined'}; App.watch = new Set(${JSON.stringify(Object.keys(hold))}); saveWatch();`);
  T.store.set('tw.hold', JSON.stringify(hold));
  T.sp = c => T.run(`(() => { const V = holdView(); return V.s.rows.concat(V.e.rows).find(x => x.c === '${c}').sp; })()`);
  T.set = (c, q, k) => T.hold(c, [q, k]);
  T.all = () => txt(T.run("holdCap(holdView(), App.latest) + holdTable(holdView().s, false, holdView()) + holdTable(holdView().e, true, holdView()) + watchToday(App.latest, () => '')")) + Object.keys(hold).map(T.head).join('|');
  return T;
}
const S = {
  // 每種變更的整句；兩次變更累乘；合併看最低價；配股寫約
  say() { const h = { 5904: [200, 50000], 6669: [1000, 500000], 6949: [37, 100000], 7000: [10, 40000], '0053': [1000, 15000], '00674R': [37, 700] }, T = mk(h); return Object.keys(h).sort().map(T.sp); },
  // 不提醒：分割後才買（最高價加手續費）、已換算、沒有變更的、變更後買貴 5% 以內、合併後才買；沒有收盤的照提醒
  quiet() { const h = { 5904: [2000, 5000], 6669: [3000, 160000], 4747: [1, 3175], 2330: [1000, 900000], '0053': [1, 3474], '00674R': [200, 3500], '00998': [1000, 3000] }, T = mk(h); return Object.keys(h).filter(c => T.sp(c)); },
  // 不提醒的持股：全部文字和沒有這份清單時相同，也不多存東西
  same() { const h = { 5904: [2000, 5000], 2330: [1000, 900000], '0053': [8000, 1875] }, a = mk(h), b = mk(h, null); return [a.all() === b.all(), [...a.store.keys()].join()]; },
  // 逐格改：先改股數或先改成本，只寫還沒改的那一格，兩格都改好才消失；仍是變更前的數字照新的算
  step() { const o = [], T = mk({ '0053': [1000, 15000] }); T.sp('0053'); T.set('0053', 8000, 15000); o.push(T.sp('0053')); T.set('0053', 8000, 1875); o.push(T.sp('0053'));
    const U = mk({ '0053': [1000, 15000] }); U.sp('0053'); U.set('0053', 1000, 1875); o.push(U.sp('0053')); U.set('0053', 8000, 1875); o.push(U.sp('0053'), U.store.has('tw.holdOk'));
    const X = mk({ '0053': [1000, 15000] }); X.sp('0053'); X.set('0053', 500, 15000); o.push(X.sp('0053').includes('如果 500 股、成本 150.00 是')); return o; },
  // QA132-1：打錯再改、含變更後加買、只改股數就重新整理、刪除再填，都不會叫人再乘一次；原本正確、成本打錯再改回來不提醒
  typo() { const o = [], go = (c, h, A) => { const T = mk({ [c]: h }); T.sp(c); A.forEach(x => { if (x) { T.set(c, ...x); T.last = T.sp(c); } else T.run('holdSp.b = holdSp.q = null'); }); o.push(T.last && T.last.split('。')[1]); return T; };
    for (const q of [800, 80000]) { go('0053', [1000, 15000], [[q, 15000], [8000, 15000]]); go('0053', [1000, 15000], [[q, 15000], [8000, 15000], [8000, 1875]]); }
    go('0053', [1000, 15000], [[13000, 15000]]); go('0053', [1000, 15000], [[13000, 15000], [13000, 2115]]); go('5904', [2000, 5000], [[2000, 50000], [2000, 5000]]);
    const T = go('0053', [1000, 15000], [[8000, 15000], 0, [8000, 15000]]); o.push(T.store.get('tw.holdOk')); T.store.set('tw.hold', '{}'); T.sp('0053'); T.set('0053', 1000, 15000); o.push(T.sp('0053').includes('應改為 8,000 股、成本 18.75')); return o; },
  // 很久以前買在更高價：換算後成本仍高於界線，改好後記住這次變更，重新整理也不再提醒；之後又有新的變更會再提醒
  old() { const T = mk({ 4747: [1000, 9000] }), o = [!!T.sp('4747')]; T.set('4747', 2000, 9000); T.sp('4747'); T.set('4747', 2000, 4500); o.push(T.sp('4747'), T.store.get('tw.holdOk')); T.run('holdSp.b = holdSp.q = null'); o.push(T.sp('4747'));
    T.run("App.latest.sp[4747].push(['2026-12-20', 2, 1])"); o.push(!!T.sp('4747')); T.store.set('tw.holdOk', '壞'); T.run('holdSp.b = holdSp.q = null'); o.push(!!T.sp('4747')); return o; },
  // 合計、今日頁、頁首；外幣與沒有收盤的本來就不在合計內，不寫合計不準
  text() { const T = mk({ 2330: [1000, 95000], '0053': [1000, 15000] }), F = mk({ '00999K': [100, 3000], '00998': [100, 3000] }), cap = t => (/<div class="flow-note">(.*?)<\/div><\/div>/.exec(t.run('holdCap(holdView(), App.latest)')) || [])[1], line = t => t.run('holdLine(holdView().all, App.latest)').replace(/<[^>]*>/g, '');
    return [txt(cap(T)), line(T).includes('　1 檔的股數與成本可能還沒依分割或配股換算，合計可能不準以 12/22'), T.head('0053'), T.head('2330').includes('推測'), txt(cap(F)).slice(0, 16), line(F).includes('不準')]; },
  // 不改使用者的數字；不進網址、不送出、不印出
  priv() { const T = mk({ '0053': [1357, 15012] }), h = T.store.get('tw.hold'); T.all(); return [T.store.get('tw.hold') === h, T.urls.length, T.logs.length]; },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
E53 = "2026/12/08 推測分割，1 股變 8 股。如果 1,000 股、成本 150.00 是變更前的數字，應改為 8,000 股、成本 18.75。"
COST = "如果成本 150.00 是變更前的數字，應改為 18.75"
WANT = {
    "say": [E53, "2026/04/22 推測合併，5 股變 1 股。如果 37 股、成本 7.00 是變更前的數字，應改為約 7 股、成本 35.00。",
            "2026/08/10 推測面額變更，1 股變 10 股。如果 200 股、成本 500.00 是變更前的數字，應改為 2,000 股、成本 50.00。",
            "2026/09/02 配股，1 股變 2.98 股。如果 1,000 股、成本 5,000.00 是變更前的數字，應改為約 2,982 股、成本 1,676.28（配股入帳後再改）。",
            "2026/09/07 面額變更，1 股變 20 股。如果 37 股、成本 1,000.00 是變更前的數字，應改為 740 股、成本 50.00。",
            "2026/02/02 面額變更，1 股變 2 股；2026/08/31 推測面額變更，1 股變 4 股。如果 10 股、成本 400.00 是變更前的數字，應改為 80 股、成本 50.00。"],
    "quiet": ["00998"],
    "same": [True, "tw.watch,tw.hold"],
    "step": [E53[:25] + "如果成本 150.00 是變更前的數字，應改為 18.75。", "", E53[:25] + "如果 1,000 股是變更前的數字，應改為 8,000 股。", "", False, True],
    "typo": [COST, "", COST, "", COST, "", "", COST, '{"0053":"2026-12-08q"}', True],
    "old": [True, "", '{"4747":"2026-08-31"}', "", True, True],
    "text": ["合計可能不準：下列持股的股數與成本可能還沒換算。本站不會自動改，請按「編輯」自行修改。E0053 0053　" + E53, True,
             "我的持股 1,000 股　平均成本 150.00　未實現損益 -126,246 元（-84.16%）　12/22 收盤，已扣出售手續費與稅" + E53 + "可在自選頁的「持股」修改。", False, "下列持股的股數與成本可能還沒換算", False],
    "priv": [True, 0, 0],
}


def run(app=APP, only=None):
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"app": app, "tools": TOOLS, "stk": T115.STK, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-400:]}


def check_split(src=EXP):
    ns = dict(vars(export))
    exec(T90._grab_py(src, "hold_split"), ns)
    f, w0 = ns["hold_split"], D("2025-12-23")
    d = [D(x) for x in ("2025-12-20", "2025-12-23", "2026-08-07", "2026-08-10", "2026-12-23")]
    h, l = [9990.0, 900.0, 720.0, 80.0, None], [1.0, 800.0, 700.0, 70.0, 60.0]
    E = lambda t, p, r, s=None, k="s", dd="2026-08-10": {"d": D(dd), "t": t, "p": p, "r": r, "k": k, "a": (None, None, s)}
    k10 = [(D("2026-08-10"), 10, 1)]
    return [f(d, h, l, k10, (), w0), f(d, h, l, [(D("2026-08-10"), 0.2, 1)], (), w0),
            f(d, h, l, [(D("2025-12-23"), 10, 1)], (), w0), f(d, h, l, [], (), w0), f(d, h, l, [(D("2026-12-24"), 10, 1)], (), w0),      # 一年前（含）、還沒到的都不算
            f(d, h, l, [], [E("權", 7800.0, 2614.99)], w0), f(d, h, l, [], [E("權息", 378.0, 251.0, 500.0)], w0),
            f(d, h, l, [], [E("權息", 100.0, 50.0), E("權", 100.0, 50.0, k="c"), E("權", 100.0, 80.0, 250.0), {**E("減", 10.0, 30.0, k=None)}], w0),   # 拆不出配股、現金增資、小比例、減資
            f(d, h, l, [(D("2026-08-07"), 2, 0)] + k10, (), w0)[0]]


SPLIT = [[90.0, ["2026-08-10", 10, 1]], [60.0, ["2026-08-10", 0.2, 1]], None, None, None, [301.73, ["2026-08-10", 2.982803, 2]], [600.0, ["2026-08-10", 1.5, 2]], None, 80.0]


def test_export():
    assert check_split() == SPLIT, check_split()
    assert EXP.count("hsp[code] = x") == 2 and '    if hsp:\n        latest["sp"] = hsp ' in EXP
    assert "hold_split(d_, h, l, stock_splits(ev, events.get(code, [])), events.get(code, []), w52_start)" in EXP


def test_scenarios():
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    o = run()
    bad = {k: (o.get(k), v) for k, v in WANT.items() if o.get(k) != v}
    assert not bad and "ERR" not in o, "\n".join(map(str, bad.items())) or o


def test_data():
    """清單和各檔的資料一致：倍數 = dvy.k（有的話），界線不低於變更後的最高收盤。"""
    p = ROOT / "site/data/latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if "sp" not in L:
        print("  （還沒有重新匯出的資料，略過）")
        return
    for c, (b, *E) in L["sp"].items():
        s = c in L["stocks"]
        assert s or c in L["etfs"]["rows"], c
        j = json.loads((ROOT / f"site/data/{'stocks' if s else 'etfp'}/{c}.json").read_text(encoding="utf-8"))
        k = {x[0]: x[1] for x in j.get("dvy", {}).get("k", [])}
        after = [x for d, x in zip(j["prices"]["d"], j["prices"]["c"]) if d >= E[-1][0] and x]
        assert all(d not in k or k[d] == m for d, m, _ in E) and (max(after) <= b if E[0][1] > 1 else min(after) >= b), c
    print(f"  核對 {len(L['sp'])} 檔")


def test_contrast():
    bad = [("界線不換單位", "float(x) / n(d)", "float(x)"), ("一年前的也算", "if w0 < x[0] <= d_[-1]", "if x[0] <= d_[-1]"), ("還沒到的也算", "<= d_[-1]]", "]"), ("合併也取最高", "h if up else l", "h"),
           ("小比例配股也算", ' and e["r"] < SPLIT_LO * e["p"] and', " and"), ("現金增資也算", 'if e["k"] == "s" and', "if"), ("拆不出配股也算", '(e["a"][2] or e["t"] == "權")', "True"), ("一年前的價格也算", " and d >= w0]", "]")]
    miss = []
    for name, a, b in bad:
        assert EXP.count(a) == 1, (name, EXP.count(a))
        try:
            same = check_split(EXP.replace(a, b)) == SPLIT
        except Exception:
            same = False
        miss += [name] if same else []
    if shutil.which("node"):
        for name, k, a, b in [("不看界線", "quiet", "h[1] > s[0] * 105", "true"), ("沒留手續費", "quiet", "s[0] * 105", "s[0] * 100"), ("合併沒看最低價", "say", "k > 1 ? h[1] > s[0] * 105 :", "1 ? h[1] > s[0] * 105 :"), ("只算最後一次", "say", "E.reduce((a, x) => a * x[1], 1)", "E[E.length - 1][1]"),
                              ("改一格就再乘一次", "step", "const q1 = near(h[0], b[0], k)", "const q1 = false"), ("先改成本就消失", "step", "(q1 ? p1 : !p1 && !hit)", "(q1 ? p1 : !hit)"), ("沒記住已換算", "old", "q1 && hit ? d : undefined", "undefined"),
                              ("差一點就不算改好", "typo", "Math.abs(Math.log(x / y / m)) < Math.abs(Math.log(x / y))", "Math.abs(x / y / m - 1) < 0.1"), ("重新整理就忘記", "typo", "set(q1 ? d + 'q' : undefined)", "0"), ("改回來還提醒", "typo", "Q[c] === id ||", ""), ("刪除後還記得", "typo", "if (was !== d) set(); return", "return"),
                              ("新的變更也不提醒", "old", "was === d ||", "/^[^q]*$/.test(was ?? 'q') ||"), ("沒寫合計不準", "text", "V.all.q ? '合計", "0 ? '合計"), ("外幣也寫合計不準", "text", "V.all.q ? '合計", "1 ? '合計"), ("今日頁沒寫", "text", "${V.q ?", "${0 ?"), ("頁首沒寫", "text", "(x.sp ? `<div", "(0 ? `<div")]:
            assert APP.count(a) == 1, (name, APP.count(a))
            if run(APP.replace(a, b), [k]).get(k) == WANT[k]:
                miss.append(name)
    assert not miss, miss


def test_files():
    assert f"app.js?v={hashlib.sha1((ROOT / 'site/app.js').read_bytes()).hexdigest()[:8]}" in HTML
    assert README.count("python3 tests/test_iter132.py ") == 1 and README.count("- 第 132 輪持股換算提醒：") == 1
    new = APP[APP.index("// 第 132 輪 F130-4"):APP.index("function holdCalc(")] + T90._grab_py(EXP, "hold_split") + next(x for x in README.split("\n") if x.startswith("- 第 132 輪"))
    ban = "買進 賣出 反彈 見底 買點 超賣 超買 推薦 強勢股 飆股 勝率 保證 穩賺 建議 便宜 亮點 低估 高估 跑贏 跑輸 贏過 輸給 領先 落後 超額報酬".split()
    assert not [w for w in T61.WORDS | set(ban) if w in new], [w for w in T61.WORDS | set(ban) if w in new]
    assert "holdOk" not in TOOLS and TOOLS.count("holdSp(") == 1


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
