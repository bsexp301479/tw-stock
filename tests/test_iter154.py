"""第 154 輪測試（不連網、不連資料庫）：K 線與走勢圖（D154-1～D154-8，R871～R885）——法人累計換算、第一根、MACD 根數、圖例數字、期貨未平倉圖、均量與刻度、加權走勢圖、保留區間。
圖表用假的程式庫執行網站函式；實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter154.py"""
import hashlib
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md"))
_grab = T56._grab
NODE = T56._node("console.log(1)") is not None

# 假的圖表程式庫：記下每條線的資料、刻度格式、區間；el = 畫面元素
LIB = r"""
const els = {}, $ = s => s in els ? els[s] : (els[s] = { innerHTML: '', textContent: '', dataset: {}, isConnected: true, focus() {}, remove() {} }), css = v => v, made = [];
let charts = [], syncLeader = null, chipN = 'all', chipI = 'f';
const store = {}, localStore = (k, d, v) => v === undefined ? store[k] ?? d : void (store[k] = v);
const LCX = { CrosshairMode: { Normal: 0 }, createChart(el, opt) {
  const ts = { r: null, setVisibleLogicalRange(r) { this.r = r; }, getVisibleLogicalRange() { return this.r; }, fitContent() { this.r = 'fit'; }, subscribeVisibleLogicalRangeChange() {}, subscribeSizeChange() {} };
  const add = kind => o => { const s = { kind, o, setData(d) { this.data = d; }, createPriceLine() {}, setMarkers() {} }; c.ser.push(s); return s; };
  const c = { el, opt, ser: [], addLineSeries: add('line'), addHistogramSeries: add('bar'), addCandlestickSeries: add('k'), timeScale: () => ts, priceScale: () => ({ applyOptions() {}, width: () => 0 }),
    subscribeCrosshairMove(f) { this.cb = f; }, setCrosshairPosition() {}, clearCrosshairPosition() {}, remove() {} };
  made.push(c); return c; } };
const window = { LightweightCharts: LCX }, matchMedia = () => ({ matches: true }), txt = s => $(s).innerHTML.replace(/<[^>]+>/g, '|').replace(/\|+/g, '|');
const chart = id => made.filter(c => c.el === $(id)).pop(), pts = s => s.data.map(p => p.value ?? null);
"""
FN = ("INVESTORS", "NET_TIP", "CHIP_I", "MACD_MIN", "disposeKCharts", "mgView", "adjFactors", "EV_LABEL", "evName", "evMark", "CASH_INC_TIP", "aggregate", "barChange", "calcMA", "calcMACD", "calcKD", "calcRSI",
      "evLabelPos", "kMode", "LOTS", "buildCharts", "shChart", "buildChip")


def days(n, end=date(2026, 12, 24)):
    d = [end - timedelta(i) for i in range(n * 2)]
    return [str(x) for x in reversed([x for x in d if x.weekday() < 5][:n])]


def run(body, stk=STK, app=APP, extra=()):
    fn = "\n".join(_grab(stk, n) if n != "MACD_MIN" else "const MACD_MIN = 35;" for n in FN)
    js = LIB + "\n" + T28.HELPERS + "\n" + _grab(app, "psgn") + "\n" + _grab(CMP, "cmpEvents") + "\n" + fn + "\n" + "\n".join(_grab(app, n) for n in extra) + "\n" + body
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def data(n, k=None, ev=(), v=100, end=date(2026, 12, 24), nt=0):
    d = days(n, end)
    c = [50 + i % 7 for i in range(n)]
    o = c[:n - nt] + [None] * nt
    return {"market": "TWSE", "prices": {"d": d, "o": o, "h": o, "l": o, "c": o, "v": [v] * n, "ch": [None] + [1] * (n - 1)}, "insti": {x: [10] * n for x in ("f", "t", "dl")},
            "mg": {"mb": [5] * n, "sb": [1] * n, **({"k": k} if k else {})}, "ev": list(ev)}


def check_cum(stk=STK):
    """R871～R873：累計、週月合計換成現在的張數；沒有倍數的直接相加並寫明；每日柱不變；事件當天不換算。"""
    n, D = 10, days(10)
    e = [{"d": D[6], "t": "面", "p": 500, "r": 50}]
    A, B = data(n, [{"d": D[6], "k": 10, "t": "面"}], e), data(n, None, [{"d": D[6], "t": "減", "p": 50, "r": 60}])
    r = run(f"""const go = d => {{ buildChip(d, null); return [pts(chart('#cuC').ser[0]).pop(), pts(chart('#ciC').ser[0]), $('#cuCT').textContent]; }};
const A = {json.dumps(A)}, B = {json.dumps(B)}, x = go(A), y = go(B); chipN = '3'; const z = go(A);
console.log(JSON.stringify({{ x, y, z, m: aggregate(A, '月', true).map(r => [r.v, r.f, r.net]), raw: aggregate(A, '日', false).map(r => r.mb) }}))""", stk)
    t = lambda d: d[5:].replace("-", "/")
    return (r["x"][0] == 6 * 10 * 10 + 4 * 10 and r["x"][1] == [10] * 10 and f"；{t(D[6])} 面額變更前的張數已換算成現在的張數" in r["x"][2] and "沒有換算倍數" not in r["x"][2]
            and r["y"][0] == 100 and f"；{t(D[6])} 減資前後的股數基準不同，官方沒有換算倍數，這裡直接相加，只能參考" in r["y"][2] and r["z"][0] == 30 and "；" not in r["z"][2]
            and [round(v, 6) for v in r["m"][-1]] == [6 * 1000 + 400, 640, 1920] and r["raw"] == [5] * 10)


def check_first(stk=STK):
    """R874、R875：週、月第一根不寫 0%，寫從哪天起；第一天就是週一時不寫；第二根照舊。"""
    r = run(f"""const D = {json.dumps(data(45))}, W = {json.dumps(data(44))}; const o = {{}};
const go = (d, m, i) => {{ const raw = aggregate(d, m, true); buildCharts(raw, m, d.mg, true, 'MACD', null); const c = chart('#kC'); c.cb({{ logical: i, time: raw[i].d }}); return [raw[i].d, txt('#kLegend')]; }};
console.log(JSON.stringify([go(D, '月', 0), go(D, '月', 1), go(W, '週', 0), go(D, '週', 1), barChange([{{ c: 1, ev: [] }}], 0, '月', true)]))""", stk)
    d0 = days(45)[0][5:].replace("-", "/")
    return (f"漲跌 --|只含 {d0} 起的資料" in r[0][1] and "%" not in r[0][1] and "%" in r[1][1] and "只含" not in r[1][1] and "漲跌 --" in r[2][1]
            and ("只含" in r[2][1]) == (date.fromisoformat(days(44)[0]).weekday() > 0) and "%" in r[3][1] and r[4] == [None, None, 1])


def check_osc(stk=STK):
    """R876～R878：剛好 35 根只畫第 35 根，34 根或最後一根無成交時不畫；圖例跟著換；低價 3 位；KD、RSI 有數字。"""
    r = run(f"""const go = (d, osc, i) => {{ const raw = aggregate(d, '日', true); buildCharts(raw, '日', d.mg, true, osc, null); const c = chart('#mC');
  const a = txt('#oscLeg'); if (i != null) chart('#kC').cb({{ logical: i, time: raw[i].d }}); return [c.ser.map(s => pts(s).filter(v => v != null).length), c.ser[0].data.length, a, txt('#oscLeg')]; }};
const lo = {json.dumps(data(60))}; for (const k of 'ohlc') lo.prices[k] = lo.prices[k].map(v => v / 20);
const D = {json.dumps(data(60))}, M = calcMACD(aggregate(D, '日', true).map(r => r.c));
console.log(JSON.stringify([go({json.dumps(data(35))}, 'MACD', 0), go({json.dumps(data(34))}, 'MACD'), go({json.dumps(data(36, nt=2))}, 'MACD'), go(D, 'MACD', 40), go(lo, 'MACD'), go(D, 'KD', 40), go(D, 'RSI', 5), M.dif[40], M.dea[40]]))""", stk)
    a, b, c, d, lo, kd, rsi, dif, dea = r
    dp = lambda s: len(s.split("DIF |")[1].split("|")[0].split(".")[1])
    return (a[0] == [1, 1, 1] and a[1] == 35 and "DIF |--" in a[3] and b[0] == [0, 0, 0] and b[1] == 34 and "日線只有 34 根，MACD 需 35 根以上" in b[2]
            and "DIF" not in b[2] and c[0] == [0, 0, 0] and "只有 34 根" in c[2] and d[0] == [26, 26, 26] and f"DIF |{dif:.2f}|" in d[3] and f"DEA |{dea:.2f}|" in d[3] and "柱 |" in d[3]
            and dp(d[2]) == 2 and dp(lo[2]) == 3 and kd[2].count(".") == 2 and "K |" in kd[3] and "D |" in kd[3] and "RSI |--" in rsi[3] and rsi[2].count(".") == 1)


def check_vol(stk=STK):
    """R880、R881：刻度寫萬；均量含當天、跨官方換算照換、跨沒有倍數的事件不畫、週月不畫。"""
    n, D = 40, days(40)
    k = data(n, [{"d": D[30], "k": 10, "t": "面"}], [{"d": D[30], "t": "面", "p": 500, "r": 50}])
    k["prices"]["v"] = [100] * 30 + [1000] * 10
    q = data(n, None, [{"d": D[30], "t": "調", "p": 50, "r": 60}])
    r = run(f"""const go = (d, m) => {{ buildCharts(aggregate(d, m, false), m, d.mg, false, 'MACD', null); return chart('#vC').ser.slice(1).map(pts); }};
const K = go({json.dumps(k)}, '日'), l = txt('#vLegend'), Q = go({json.dumps(q)}, '日');
console.log(JSON.stringify([K, l, Q, go({json.dumps(data(60))}, '週').length, txt('#vLegend'), [100000, 25000, -25000, 9999, 0].map(LOTS.formatter), ['#vC', '#iC', '#gC'].map(i => chart(i).ser[0].o.priceFormat === LOTS)]))""", stk)
    (v5, v20), leg, (q5, q20), wk, wl, f, same = r
    return (v5[:4] == [None] * 4 and v5[4:30] == [100] * 26 and v5[30:] == [1000] * 10 and v20[:19] == [None] * 19 and v20[29:31] == [100, 1000] and "5 日均量 |1,000|" in leg and "20 日均量 |1,000|" in leg
            and q5[29:34] == [100] + [None] * 4 and q5[34] == 100 and q20[30:] == [None] * 10 and wk == 0 and wl == "" and f == ["10萬", "2.5萬", "-2.5萬", "9,999", "0"] and same == [True] * 3)


def check_keep(stk=STK):
    """R885：換指標、還原／原始、融資／融券保留區間；日週月回到預設。"""
    i = stk.index("  const draw = keep =>")
    body = stk[i:stk.index("  $('#latestBtn')", i)]
    r = run(f"""const data = {json.dumps(data(200))}, E = null, gone = null, P = data.prices, lt = 0, H = {{}}, onSeg = (id, f) => {{ H[id] = f; }}, document = {{ querySelectorAll: () => [] }}, renderSignals = () => {{}};
{body}
const R = {{ from: 10, to: 60 }}, at = () => charts[0].timeScale().r, o = []; draw(); o.push(at());
for (const [id, v] of [['oscSeg', 'KD'], ['mgSeg', 'sb'], ['adjSeg', '原始'], ['kSeg', '週'], ['kSeg', '日']]) {{ charts[0].timeScale().r = R; H[id](v); o.push(at()); }}
console.log(JSON.stringify(o))""", stk)
    keep, dft = {"from": 10, "to": 60}, {"from": 110, "to": 202}
    return r[0] == dft and r[1:4] == [keep] * 3 and r[4] != keep and r[5] == dft


def check_oi(app=APP):
    """R879：未平倉圖的圖例數字與日期。"""
    r = run("""const O = { d: ['2026-12-23', '2026-12-24'], foreign: [-5, -1234.6], trust: [7, 8], dealer: [1, 0], inv: [['foreign', '外資'], ['trust', '投信'], ['dealer', '自營商']].map(([k, n]) => ({ k, n })) };
drawOI(O); const a = txt('#oiL'), c = chart('#oiC'); c.cb({ logical: 0, time: O.d[0] }); const b = txt('#oiL'); c.cb({ logical: null });
console.log(JSON.stringify([a, b, txt('#oiL') === a, c.opt.localization.timeFormatter('2026-09-18'), [0, 1, 2].map(t => c.opt.timeScale.tickMarkFormatter('2026-09-18', t))]))""",
            app=app + "\nlet oiChart = null;", extra=("OI_COLORS", "dayTick", "drawOI"))
    return r == ["|2026/12/24|外資 |-1,235|投信 |+8|自營商 |0|", "|2026/12/23|外資 |-5|投信 |+7|自營商 |+1|", True, "2026/09/18", ["2026", "9月", "9/18"]]


def check_ix(app=APP):
    """R882～R884：數字等於 ix.json；均線在區間第一天就有值；全部時前面留空；讀不到時寫清楚。"""
    f = ROOT / "site/data/ix.json"
    X = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"d": days(281), "TAIEX": [100 + i for i in range(281)]}
    r = run(f"""const X = {json.dumps(X)}, App = {{ cmpIx: X }}, H = {{}}, segHTML = () => '', onSeg = (id, f) => {{ H[id] = f; }}, failHTML = () => '讀不到', getJSON = async () => {{ throw 1; }};
(async () => {{ await ixDraw(); const c = chart('#ixC'), a = c.ser.map(pts), l = txt('#ixL'); c.cb({{ logical: 0, time: 'x' }}); const h = txt('#ixL');
  App.ixK = 'all'; await ixDraw(); const b = chart('#ixC').ser.map(s => pts(s).filter(v => v != null).length), n = charts.length; chart('#ixC').cb({{ logical: 0, time: 'x' }}); const z = txt('#ixL'); App.cmpIx = null; await ixDraw();
  console.log(JSON.stringify([a, l, h, b, n, z, $('#ixBox').innerHTML])); }})()""", app=app, extra=("dayTick", "ixDraw"))
    C, n = X["TAIEX"], len(X["d"])
    a, l, h, b, m, z, bad = r
    return (a[0] == C[-60:] and abs(a[1][0] - sum(C[-79:-59]) / 20) < 1e-6 and None not in a[2] and f"|收盤 |{C[-1]:,.2f}|" in l and f"({(C[-1] / C[-2] - 1) * 100:+.2f}%)" in l and X["d"][-1].replace("-", "/") in l
            and X["d"][-60].replace("-", "/") in h and f"({(C[-60] / C[-61] - 1) * 100:+.2f}%)" in h and b == [n, n - 19, n - 59] and m == 1 and "%" not in z and "MA20 |--" in z and bad == "讀不到")


def check_wire(app=APP, stk=STK):
    return ("${tab === 'ov' && App.ixOn ?" in app and "full && name === '加權指數'" in app and app.index("  sxDraw();\n") < app.index("  ixDraw();\n") and "縮放</span>${tip}" in stk and "chipN)}${tip}</div>" in stk and "長按圖看當天數字" in stk
            and "n >= MACD_MIN" in _grab(stk, "renderSignals") and '<span id="oiL" style="display:contents">' in _grab(app, "oiHTML") and 'id="vLegend"' in stk)


def check_files(html=HTML, readme=README):
    new = "\n".join(l for l in (APP + STK + readme).splitlines() if "第 154 輪" in l) + _grab(APP, "ixDraw") + _grab(APP, "drawOI")
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK))) and readme.count("python3 tests/test_iter154.py ") == 1
            and sum(l.startswith("- 第 154 輪") for l in readme.splitlines()) == 1 and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in ((check_cum, check_first, check_osc, check_vol, check_keep, check_oi, check_ix) if NODE else ()) + (check_wire, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(HTML.replace("stock.js?v=", "stock.js?v=0"))
    S, A = STK, APP
    L = [("沒接加權", check_wire, A, "  ixDraw();\n", ""), ("櫃買也有鈕", check_wire, A, "full && name === '加權指數'", "full")]
    if NODE:
        L += [("累計沒換算", check_cum, S, "W[i] * r.u)", "W[i])"), ("事件當天也換", check_cum, S, "x.d > d ? a * x.k : a, 1), noK", "x.d >= d ? a * x.k : a, 1), noK"), ("沒倍數沒寫", check_cum, S, "'減面調'.includes(e.t)", "'面'.includes(e.t)"),
              ("有倍數也寫沒有", check_cum, S, "!(G?.k || []).some(x => x.d >= d", "!(G?.k || []).some(x => x.d > d"), ("區間外也寫", check_cum, S, "(data.mg?.k || []).filter(x => x.d > T[0])", "(data.mg?.k || [])"),
              ("每日柱被換", check_cum, S, "bar.setData(W.map(", "bar.setData(V.map("), ("月量沒換", check_cum, S, "g.v = g.v * q + r.v", "g.v += r.v"), ("月法人沒換", check_cum, S, "(g[k] ?? 0) * q", "(g[k] ?? 0)"), ("原始融資被換", check_cum, S, "const gk = d => adj ? uk(d) : 1", "const gk = d => uk(d)"),
              ("第一根寫 0", check_first, S, "if (!i) return [null, null, 1];", "if (!i) return [0, 0, 1];"), ("第一根寫不比價", check_first, S, ": !i && mode !== '日' ?", ": 0 ?"), ("沒寫起日", check_first, S, "raw[0].d0 > T[0]", "0"),
              ("暖身也畫", check_osc, S, "cnt < MACD_MIN || i < MACD_MIN - 1", "cnt < MACD_MIN"), ("35 根不畫", check_osc, S, "cnt < MACD_MIN || i", "cnt <= MACD_MIN || i"), ("算進無成交", check_osc, S, "cnt = NT.lastIndexOf(false) + 1", "cnt = NT.length"),
              ("圖例不跟", check_osc, S, "$('#oscLeg').innerHTML = oLeg(i);", "$('#oscLeg').innerHTML = oLeg(raw.length - 1);"), ("低價 2 位", check_osc, S, "< 5 ? 3 : 2", "< 5 ? 2 : 2"),
              ("均量沒換", check_vol, S, "a + x.v * x.u, 0) / p / r.u", "a + x.v, 0) / p"), ("沒倍數照畫", check_vol, S, "|| w.slice(1).some(x => x.ub) ?", "?"), ("週月也畫", check_vol, S, "  if (mode === '日') { line(vc, v5", "  { line(vc, v5"),
              ("刻度不寫萬", check_vol, S, ">= 1e4 ? pfmt(v / 1e4) + '萬'", ">= 1e9 ? ''"), ("沒保留", check_keep, S, "if (rg) charts.forEach", "if (0) charts.forEach"), ("日週月也保留", check_keep, S, "const rg = keep && ", "const rg = "),
              ("未平倉不跟", check_oi, A, "leg(p.time !== undefined && i >= 0 && i < n ? i : n - 1);", ""), ("日期格式", check_oi, A, "priceFormatter: v => fmt(v), timeFormatter: t => t.split('-').join('/')", "priceFormatter: v => fmt(v), timeFormatter: t => t"),
              ("均線先切再算", check_ix, A, "['MA20', calcMA(C, 20)", "['MA20', calcMA(C.map((v, i) => i < a ? null : v), 20)"), ("漲跌差一天", check_ix, A, "const p = C[a + i - 1]", "const p = C[a + i - 2]"), ("讀不到沒寫", check_ix, A, "if (!X) { box.innerHTML = failHTML(App.err); return; }", "if (!X) return;")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(**{"stk" if src is S else "app": src.replace(a, b)})
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 3} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter154 OK")
