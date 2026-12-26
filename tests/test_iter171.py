"""第 171 輪測試（不連網、不連資料庫）：減資後的持股提醒（U169-A4，R1010～R1019）。hold_cut 用實際減資的前收、參考價、發行股數倍數執行；
網站沿用第 132 輪的假瀏覽器。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter171.py"""
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock import export  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter90 as T90  # noqa: E402
import test_iter115 as T115  # noqa: E402
import test_iter132 as T132  # noqa: E402

APP, TOOLS, HTML, README, EXP = T115.APP, T115.TOOLS, T115.HTML, T115.README, T90.EXP
D = date.fromisoformat

# (類型, 恢復交易日, 前收, 參考價, [(發行股數變動日, 倍數)]) → [倍數, 退還現金]；None = 不提醒
CASES = {
    "3714 退還現金": (("減", "2026-11-16", 56.7, 96.15, [("2026-11-10", 0.542049)]), [0.542049, 1]),
    "6141 彌補虧損": (("減", "2026-12-21", 26.75, 33.69, [("2026-12-16", 0.793973)]), [0.793973, 0]),
    "5381 晚一個月才變": (("調", "2026-04-13", 22.5, 26.45, [("2026-05-12", 0.849948), ("2026-06-24", 0.999305)]), [0.849948, 0]),
    "4155 前兩天先註銷庫藏股": (("減", "2026-10-19", 14.2, 14.68, [("2026-09-02", 0.965333), ("2026-09-04", 0.896316)]), [0.896316, 1]),
    "4207 上櫃退還現金": (("調", "2026-11-09", 19.25, 19.75, [("2026-11-03", 0.95)]), [0.95, 1]),
    "2323 參考價對不上": (("減", "2026-10-12", 11.0, 10.88, [("2026-10-08", 0.9)]), [0, 0]),
    "2431 發行股數還沒變": (("減", "2026-12-14", 7.91, 10.87, []), [0, 0]),
    "3085 混入其他變動": (("調", "2026-10-13", 12.1, 15.4, [("2026-10-12", 0.776327)]), [0, 0]),
    "4530 混入增資": (("調", "2025-12-29", 12.3, 31.3, [("2025-12-15", 1.122773), ("2025-12-26", 0.349784)]), [0, 0]),
    "前收接近 10 元": (("減", "2026-10-12", 10.01, 10.01, [("2026-10-08", 0.9)]), [0, 0]),
    "一年前": (("減", "2025-12-24", 8.1, 13.5, [("2025-12-19", 0.6)]), None),
    "變動隔太久": (("調", "2026-10-07", 4.99, 6.1, [("2026-07-06", 0.818464)]), None),
    "上櫃一般的參考價調整": (("調", "2026-10-07", 50.0, 50.4, [("2026-10-06", 0.9)]), None),
    "上櫃面額變更": (("調", "2026-10-07", 6.0, 2.0, [("2026-10-06", 0.5)]), None),
    "只註銷庫藏股 2%": (("調", "2026-10-07", 49.0, 50.0, [("2026-10-06", 0.98)]), None),
    "除權息": (("權息", "2026-10-07", 49.0, 54.4, [("2026-10-06", 0.9)]), None),
}


def check_rule(src=EXP):
    ns = dict(vars(export))
    exec(T90._grab_py(src, "hold_cut"), ns)
    for name, ((t, d, p, r, js), want) in CASES.items():
        o = ns["hold_cut"]([{"d": d, "t": t, "p": p, "r": r}], [(D(x), k) for x, k in js], D("2025-12-24"))
        if o != (want and [[d, *want, int(t == "調")]]):
            return False
    return True


JS = T132.JS[:T132.JS.index("const S = {")] + r"""
const CR = { 3714: [['2026-11-16', 0.542049, 1, 0]], 8176: [['2026-11-09', 0.834019, 0, 1]], 2431: [['2026-12-14', 0, 0, 0]], 5904: [['2026-12-01', 0.5, 0, 1]], 5301: [['2026-02-02', 0.5, 0, 1], ['2026-10-07', 0.8, 0, 1]] };
const cutT = (hold, cr = CR) => { const T = mk(hold); T.run(`['3714', '8176', '2431', '5301'].forEach(c => { App.latest.stocks[c] = { n: '股' + c, c: 50, ch: 0, i: '半導體' }; }); App.latest.cr = ${JSON.stringify(cr) || 'undefined'};`); T.ok = () => T.store.get('tw.holdOk') ?? null; T.again = () => T.run('holdCut.b = holdSp.b = holdSp.q = null'); return T; };
const S = {
  say() { const h = { 3714: [1000, 4000], 8176: [500, 4000], 2431: [1000, 4000], 5301: [1000, 400], 2330: [1000, 90000] }, T = cutT(h); return Object.keys(h).sort().map(T.sp); },
  // 同一年還有面額變更：第二句不寫倍數
  both() { return cutT({ 5904: [200, 50000] }).sp('5904'); },
  // 沒有 cr 的舊資料：全部文字和改版前相同，也不多存東西；有 cr、沒有這檔也一樣
  old() { const h = { 3714: [1000, 4000], 2330: [1000, 90000], '0053': [8000, 1875] }, a = cutT(h, null); return [a.sp('3714'), a.all().includes('減資'), [...a.store.keys()].join(), cutT({ 2330: [1000, 90000] }).all().includes('減資')]; },
  // 逐格改：只寫還沒改的；兩格都改過才消失；重新整理後不會叫人再換算一次；打錯股數不算
  step() { const o = [], T = cutT({ 8176: [1000, 4000] }); T.sp('8176'); T.set('8176', 100, 4000); o.push(T.sp('8176').includes('如果 100 股')); T.set('8176', 834, 4000); o.push(T.sp('8176'), T.ok()); T.again(); o.push(T.sp('8176')); T.set('8176', 834, 4796); o.push(T.sp('8176'), T.ok()); T.again(); o.push(T.sp('8176'));
    const U = cutT({ 3714: [1000, 4000] }); U.sp('3714'); U.set('3714', 1000, 6000); o.push(U.sp('3714'), U.ok()); U.again(); o.push(U.sp('3714')); U.set('3714', 542, 6000); o.push(U.sp('3714'));
    const X = cutT({ 3714: [1000, 4000] }); X.sp('3714'); X.set('3714', 542, 4000); o.push(X.sp('3714')); return o; },
  // 已確認後不再提醒；又有新的減資會再提醒；記錄壞掉照提醒；移除就忘掉
  done() { const T = cutT({ 2431: [1000, 4000] }), o = []; T.run("holdMark(cutKey('2431'), App.latest.cr['2431'].at(-1)[0])"); T.again(); o.push(T.sp('2431'), T.ok()); T.run("App.latest.cr['2431'].push(['2026-12-20', 0, 0, 0])"); o.push(!!T.sp('2431')); T.store.set('tw.holdOk', '壞'); o.push(!!T.sp('2431'));
    T.run("holdMark(cutKey('2431'), '2026-12-20'); holdSwap('2431')"); o.push(T.ok()); return o; },
  // QA170-2：只有日期、沒有倍數的，股數和成本都改過（可能是加碼）也照樣提醒，按「已確認」才關
  zero() { const T = cutT({ 2431: [1000, 791] }); T.sp('2431'); T.set('2431', 2000, 890); const o = [T.sp('2431')]; T.again(); o.push(T.sp('2431')); return o; },
  // 匯入：確認過而且股數相同就沿用；股數不同重新提醒；匯入換算後的數字不提醒
  imp() { const go = (h, ok, n) => { const T = cutT({ 8176: h }); if (ok) T.run("holdMark(cutKey('8176'), '2026-11-09')"); T.run(`holdSwap('8176', ${JSON.stringify(h)}, ${JSON.stringify(n)})`); T.store.set('tw.hold', JSON.stringify({ 8176: n })); return !!T.sp('8176'); };
    return [go([834, 4796], 1, [834, 4796]), go([834, 4796], 1, [1000, 4000]), go([1000, 4000], 0, [834, 4796]), go([1000, 4000], 0, [1000, 4000])]; },
  // 個股頁首、今日頁、自選頁的按鈕只出現在減資那一檔、試算頁和頁首同一句
  async place() { const T = cutT({ 3714: [1000, 4000], '0053': [1000, 15000] }), cap = T.run('holdCap(holdView(), App.latest)'), tip = `tlSp({ code: '3714', e: false }, '1000', tlDec(4000n, 2))`;
    return [T.head('3714').endsWith(T.sp('3714') + '可在自選頁的「持股」修改，或按「已確認」。'), (cap.match(/data-hcut="[^"]+"/g) || []).join(), T.run('holdLine(holdView().all, App.latest)').includes('2 檔的股數與成本可能還沒依分割、配股或減資換算'), T.run(tip).includes(T.sp('3714')), T.run(tip.replace("'1000'", "'999'"))]; },
  // 不改使用者的數字；不進網址、不送出；記錄裡沒有持股數字
  priv() { const T = cutT({ 3714: [1357, 4012] }), h = T.store.get('tw.hold'); T.all(); T.set('3714', 736, 4012); T.sp('3714'); return [T.store.get('tw.hold') === JSON.stringify({ 3714: [736, 4012] }), h, T.urls.length, T.logs.length, T.ok()]; },
};
""" + T132.JS[T132.JS.index("(async () => {"):]

CASH = "成本不能只用股數換算，還要考慮退還的現金，請依券商的庫存修改"
E37, E81 = "2026/11/16 減資並退還現金，1,000 股約變成 542 股。", "2026/11/09 推測減資，1,000 股約變成 834 股。"
WANT = {
    "say": ["", "2026/12/14 減資，請自行確認股數與成本。", E37 + "如果 1,000 股是減資前的數字，應改為約 542 股；" + CASH + "。",
            "2026/02/02 推測減資；2026/10/07 推測減資，1,000 股約變成 400 股。如果 1,000 股、成本 4.00 是減資前的數字，應改為約 400 股、成本約 10.00。",
            E81 + "如果 500 股、成本 40.00 是減資前的數字，應改為約 417 股、成本約 47.96。"],
    "both": "2026/08/10 推測面額變更，1 股變 10 股。如果 200 股、成本 500.00 是變更前的數字，應改為 2,000 股、成本 50.00。2026/12/01 推測減資，請自行確認股數與成本。",
    "old": ["", False, "tw.watch,tw.hold", False],
    "step": [True, E81 + "如果成本 40.00 是減資前的數字，應改為約 47.96。", '{"8176r":"2026-11-09q"}', E81 + "如果成本 40.00 是減資前的數字，應改為約 47.96。", "", '{"8176r":"2026-11-09"}', "",
             E37 + "如果 1,000 股是減資前的數字，應改為約 542 股。", '{"3714r":"2026-11-16p"}', E37 + "如果 1,000 股是減資前的數字，應改為約 542 股。", "", E37 + CASH + "。"],
    "done": ["", '{"2431r":"2026-12-14"}', True, True, "{}"],
    "zero": ["2026/12/14 減資，請自行確認股數與成本。"] * 2,
    "imp": [False, True, False, True],
    "place": [True, 'data-hcut="3714"', True, True, ""],
    "priv": [True, '{"3714":[1357,4012]}', 0, 0, '{"3714r":"2026-11-16q"}'],
}



def run(app=APP, tools=TOOLS, only=None):
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"app": app, "tools": tools, "stk": T115.STK, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-400:]}


def check_files(html=HTML, readme=README, exp=EXP):
    new = "\n".join([T90._grab_py(EXP, "hold_cut"), APP[APP.index("// 第 171 輪 U169-A4"):APP.index("// 第 146 輪 F145-4（R776、R777）")], (ROOT / "docs/iterations/171/01-design.md").read_text(encoding="utf-8"), *(x for x in readme.splitlines() if "第 171 輪" in x)])
    ban = "買進 賣出 反彈 見底 買點 超賣 超買 推薦 強勢股 飆股 勝率 保證 穩賺 建議 便宜 亮點 低估 高估 跑贏 跑輸 贏過 輸給 領先 落後 超額報酬".split()
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "tools.js")) and "- 第 171 輪" in readme and "python3 tests/test_iter171.py" in readme
            and "hold_cut(ev, jumps.get(code, ()), w52_start)" in exp and '    if hcr:\n        latest["cr"] = hcr ' in exp and not [w for w in T61.WORDS | set(ban) if w in new])


def check_data():
    """已重新匯出時：每一檔都有個股檔的事件，倍數合理，和 sp 的種類不混用。"""
    p = ROOT / "site/data/latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    if "cr" not in L:
        print("  （還沒有重新匯出的資料，略過）")
        return True
    for c, E in L["cr"].items():
        ev = {e["d"]: e for e in json.loads((ROOT / f"site/data/stocks/{c}.json").read_text(encoding="utf-8"))["ev"]}
        for d, k, m, g in E:
            if g in (2, 3):                                                           # 第 198 輪 A198-1：配股除權
                if d not in ev or "s" not in ev[d].get("k", "") or not (k == 0 or 1.03 <= k < 2) or m:
                    return False
                continue
            if d not in ev or ev[d]["t"] != ("調" if g else "減") or not 0 <= k <= 0.97 or m and not k:
                return False
    print(f"  核對 {len(L['cr'])} 檔")
    return True


def test_all():
    for f in (check_rule, check_files, check_data):
        assert f(), f.__name__


def test_scenarios():
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    o = run()
    bad = {k: (o.get(k), v) for k, v in WANT.items() if o.get(k) != v}
    assert not bad and "ERR" not in o, "\n".join(map(str, bad.items())) or o


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(exp=EXP.replace('latest["cr"] = hcr', "pass"))
    n = 3
    for name, a, b in [("不核對參考價", "abs(ref - r) <= tol and", ""), ("不看退還現金", "(1, (p - 10 * (1 - k)) / k, p - 10)", "(1, 0, 1)"), ("上市也用升降單位", '0.01 if e["t"] == "減" else', "0.01 if 0 else"), ("前收接近 10 元也算", "and tol * k <= 0.01 * abs(g)", ""),
                       ("一年前的也算", "d <= w0 or", ""), ("不限日期", "abs((x - d).days) <= CUT_DAYS and", ""), ("小幅註銷也算", "and k <= 1 - CUT_MIN]", "and k < 1]"), ("對不上就不提醒", 'or e["t"] == "減" or', "or"),
                       ("面額變更也算", ' and r >= SPLIT_LO * p', ""), ("上櫃一般調整也算", "r > (1 + CUT_MIN) * p and ks", "ks"), ("上櫃對不上就不提醒", " or r > (1 + CUT_MIN) * p and ks:", ":")]:
        assert EXP.count(a) == 1, (name, EXP.count(a))
        assert not check_rule(EXP.replace(a, b)), name
        n += 1
    if shutil.which("node"):
        for name, k, a, b in [("退還現金也寫換算後的成本", "say", "cash = s.some(x => x[2])", "cash = false"), ("多次減資只算最後一次", "say", "s.reduce((a, x) => a * x[1], 1), cash", "s[s.length - 1][1], cash"), ("和面額變更混在一起換算", "both", "const k = L.sp?.[c] ? 0 :", "const k ="),
                              ("沒有倍數也當成改好", "zero", "&& k && (Math.abs(", "&& (!k || Math.abs("), ("打錯股數也算改好", "step", "Math.abs(h[0] - b[0] * k) <= Math.max(1, b[0] * k * 0.01)", "h[0] < b[0]"), ("重新整理就忘記", "step", "was?.includes('q') ? 0 : h[0]", "h[0]"), ("改過成本又再換算", "step", "was?.includes('p') ? 0 : h[1]", "h[1]"),
                              ("已確認仍提醒", "done", "  if (was === '') return '';\n", ""), ("新的減資也不提醒", "done", "w?.startsWith(d) ? w.slice(10, 11) : null", "w ? w.slice(10, 11) : null"), ("移除還記得", "done", "  if (!o || !h || w && w[10] !== 'p' && h[0] !== o[0])", "  if (h && h[0] !== o[0])"),
                              ("匯入減資前的不提醒", "imp", "  if (!o || !h || w && w[10] !== 'p' && h[0] !== o[0])", "  if (!o || !h)"), ("沒有核對按鈕", "place", "/減資|除權/.test(r.sp) ? ` <button", "0 ? ` <button"), ("頁首沒有", "place", "holdSp(L, c, h, e) + holdCut(L, c, h);", "holdSp(L, c, h, e);")]:
            assert APP.count(a) == 1, (name, APP.count(a))
            assert run(APP.replace(a, b), only=[k]).get(k) != WANT[k], name
            n += 1
        a = " + holdCut(App.latest, I.code, h)"
        assert TOOLS.count(a) == 1 and run(tools=TOOLS.replace(a, ""), only=["place"])["place"] != WANT["place"], "試算頁沒有"
        n += 1
    print(f"  反證 {n} 項")


if __name__ == "__main__":
    test_all()
    test_scenarios()
    test_contrast()
    print("test_iter171 OK")
