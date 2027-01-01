"""第 65 輪（不連網、不連資料庫）：多檔比較頁加當沖占成交量日線（F65-1）與 ROE／負債比季線（F65-2），共用小圖（F65-3）。
取出 app.js、stock.js 的函式＋整個 compare.js 在 node 執行（假 DOM、Lightweight Charts 替身，node 14 可跑）；期望值由 Python 依 02-pm.md 二之一規則另算。
改前原始碼由現行原始碼把 5 處換回去重建，雜湊須等於改前 compare.js。檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter65.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter32 as T32  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
CMP, APP, STK, HTML, README, ITER = (SRC(p) for p in ("site/compare.js", "site/app.js", "site/stock.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut = T32._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]
WORDS = T61.WORDS | {"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "保證", "穩賺", "建議", "便宜", "亮點",
                     "低估", "高估", "跑贏", "跑輸", "贏過", "輸給", "領先", "落後", "超額報酬"}
OLD_V, NEW_V = "f7e0bca5", "4e7e7d19"            # 改前、本輪套用後的 compare.js sha1 前 8 碼
FNS = ("cmpEvents", "cmpAdj", "cmpBase", "cmpAt", "cmpStats", "cmpLine", "cmpCalc", "cmpPick", "cmpNorm", "cmpR", "CMP_MAX", "cmpUrl", "pc")   # 同 test_iter51:444 的順序

# ─── 逐字（02-pm.md 二之一 D、H）─────────────────────────────────────────
DT_H = ('<div class="ch-label" style="margin-top:14px">當沖占成交量（%，每個交易日；縱軸固定 0～100%）</div><div class="kleg" id="cmpDL"></div>'
        '<div id="cmpD" class="chart-box" style="height:200px;cursor:crosshair"></div>\n    <div class="muted small"><details class="note"><summary>「--」= 當天不在當沖名單、沒有成交或官方尚未公布<i>說明</i></summary><div>期間 {}～{}，跟上方期間切換（從上方起點那天的下一個交易日開始）。'
        '當沖占成交量 = 當日沖銷成交股數 ÷ 成交股數，同個股頁籌碼分頁；「--」= 當天不在當沖名單、沒有成交或官方尚未公布，中間沒有資料的日子線會斷開，前後都沒有資料的單獨一天畫成圓點。</div></details></div>')
Q_H = ('<div class="ch-label" style="margin-top:14px">{}<span id="cmpQT"></span></div><div class="kleg" id="cmpQL"></div>'
       '<div id="cmpQC" class="chart-box" style="height:200px;cursor:crosshair"></div>\n    <div class="muted small"><details class="note"><summary>季線最多近 12 季，不跟上方期間切換<i>說明</i></summary><div>依季別對齊，圓點 = 有資料的季，'
       '「--」= 該季沒有資料或無法計算，中間缺季時線直接連到下一個有資料的季。ROE（近 4 季）與負債比的算法同個股頁基本面分頁。</div></details>{}</div>')
SEG = '<div class="seg" id="cmpQSeg"><button data-v="roe" class="{}">ROE</button><button data-v="dr" class="{}">負債比</button></div>'
TITLE = {"roe": "近 {} 季 ROE（%，每一季都是往前 4 季的淨利）", "dr": "近 {} 季負債比（%，季底）"}
README_T = "python3 tests/test_iter65.py                     # 第 65 輪測試（比較頁當沖占成交量日線、ROE／負債比季線）"
README_R = ("- 第 65 輪比較頁小圖：多檔比較頁說明之下加「當沖占成交量」日線（依日期對應個股 JSON 的 dt.ra，跟上方期間切換，縱軸固定 0～100%）與「ROE／負債比」近 8 季季線"
            "（依季別對齊 bt 與 fin.q，可切換，金融、保險等業別與 ETF 沒有線並註明原因）。資料取自比較頁本來就讀的個股 JSON，不改匯出、不需重新 export。")
ITER_H = "- 第 65 輪（2026-12-05 自動多輪選比較頁小圖：F55-延伸c、F63-延伸b，五角色）。"


def old_src(cmp):
    """把本輪 5 處換回改前（每處必須正好 1 次）。"""
    a, b = cmp.index("// 第 65 輪 F65-2："), cmp.index("\n// ─── 畫面")
    s = cmp[:a] + cmp[b:]
    assert s.count("({ c, x: data[j], d_:") == 1
    s = s.replace("({ c, x: data[j], d_:", "({ c, d_:")
    a, b = s.index("  const DT = X && "), s.index("  const td = s => ")
    s = s[:a] + s[b:]
    a = s.index("${noteHTML(short, note)}</div>` +\n") + len("${noteHTML(short, note)}</div>`")
    s = s[:a] + s[s.index("}</section>`;", a):]
    a, b = s.index("  // 第 65 輪 F65-3："), s.rindex("};\n")
    return s[:a] + s[b:]


# ─── 純函式（驗收 1～8）──────────────────────────────────────────────────
PURE = r"""
const P = (d, ra) => ({ prices: { d }, ...(ra === undefined ? {} : { dt: ra === 0 ? {} : { ra } }) }), F = (q, bt) => ({ fin: { q: q.map(x => [x]) }, ...(bt ? { bt } : {}) });
const Q10 = [202602, 202601, 202504, 202503, 202502, 202501, 202404, 202403, 202402, 202401];
console.log(JSON.stringify([
  cmpDt(['d1', 'd2', 'd3', 'd4'], 'd1', { prices: { d: ['d2', 'd4'] }, dt: { ra: [10.5, null] } }),
  cmpDt(['d1', 'd2', 'd3'], 'd1', P(['d1', 'd2', 'd3'], [1, 2, 3])),
  cmpDt(['d1', 'd2', 'd3', 'd4', 'd5'], 'd2', P(['d1', 'd2', 'd4', 'd5'], [1, 2, 4, 5])),
  cmpDt(['d1', 'd2', 'd3'], 'd1', P(['d1', 'd2', 'd3'])), cmpDt(['d1', 'd2', 'd3'], 'd1', P(['d1', 'd2', 'd3'], 0)),
  cmpQtr([F([202501, 202502], { roe: [1, 2] }), F([202502, 202503], { roe: [3, 4] })], 'roe'),
  cmpQtr([F(Q10, { roe: Q10.map(q => q % 1000) })], 'roe'),
  cmpQtr([F([202401], { bv: [5] }), { prices: {} }, F([202501], undefined), F([202402], { roe: [1] })], 'roe'),
  cmpQtr([{}, F([202501])], 'roe')]));"""
PURE_WANT = [[10.5, None, None], [2, 3], [None, 4, 5], [None, None], [None, None],
             {"Q": [202501, 202502, 202503], "v": [[1, 2, None], [None, 3, 4]]},
             {"Q": [202401, 202402, 202403, 202404, 202501, 202502, 202503, 202504, 202601, 202602], "v": [[401, 402, 403, 404, 501, 502, 503, 504, 601, 602]]},
             {"Q": [202401, 202402], "v": [[None, None], [None, None], [None, None], [None, 1]]}, {"Q": [], "v": [[], []]}]


def check_pure(cmp=CMP):
    o = _node("const window = {};\n" + cmp + PURE)
    return o is None or o == PURE_WANT


# ─── 假資料（30 個日曆日當交易日；季別 10 季）────────────────────────────
DD = [f"2025-{m:02d}-{d:02d}" for m, d in [(10, 30), (10, 31)] + [(11, i) for i in range(1, 29)]]
Q10 = [y * 100 + q for y in (2024, 2025, 2026) for q in (1, 2, 3, 4)][:10]
QD = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}


def _px(days, **f):
    return {"prices": {"d": days, "c": [10 + i * 0.1 for i in range(len(days))], "ch": [0] * len(days)}, **f}


GAP = [d for i, d in enumerate(DD) if i not in (10, 11, 12)]
FIX = {"A1": _px(DD, ev=[], fin={"q": [[q] for q in Q10]}, bt={"roe": [10.5 + i for i in range(10)], "dr": [60.3 - 2 * i for i in range(10)], "bv": [20] * 10},
                 dt={"ra": [None if i % 5 == 0 else 3.5 * (i % 7) + 0.25 for i in range(30)]}),
       "B1": _px(DD, ev=[], fin={"q": [[q] for q in Q10 if q not in (202401, 202402, 202501)]},
                 bt={"roe": [-12.3, 4.0, None, 14.0, 9.5, 7.7, 6.0], "dr": [58.7, 61.2, 63.0, 65.6, 66.8, 67.6, 63.5], "bv": [9] * 7}, dt={"ra": [None] * 30}),
       "F1": _px(DD, ev=[], fin={"q": [[q] for q in Q10[2:]]}, bt={"roe": [11.2 + i for i in range(8)], "bv": [30] * 8}, dt={"ra": [45.06] * 30}),
       "E1": _px(DD, dv=[], epf=[], dt={"ra": [20.25 + (i % 3) for i in range(30)]}),
       "N1": _px(DD, ev=[]), "Z1": _px(DD, ev=[], dt={"ra": [None] * 30}),
       "Q1": _px(DD, ev=[], fin={"q": [[202602]]}, bt={"roe": [None], "dr": [46.6], "bv": [10]}, dt={"ra": [32.42] * 30}),
       "P1": _px(GAP, ev=[], dt={"ra": [float(j + 1) for j in range(len(GAP))]})}
LL = {"date": DD[-1], "stocks": {c: {"n": "股" + c, "tv": 1} for c in FIX if c != "E1"}, "etfs": {"rows": {"E1": {"n": "基金E1", "tv": 1}}}}
STRIP = {c: {k: v for k, v in x.items() if k not in ("bt", "dt")} for c, x in FIX.items()}


def dt_want(b, codes):
    def one(x):
        at = {d: v for d, v in zip(x["prices"]["d"], (x.get("dt") or {}).get("ra") or []) if v is not None}
        return [at.get(d) for d in DD if d > b]
    return [one(FIX[c]) for c in codes]


def q_want(codes, k):
    xs = [FIX[c] for c in codes]
    Q = sorted({r[0] for x in xs if x.get("bt") for r in x["fin"]["q"]})[-12:]
    at = lambda x, q: x["bt"][k][[r[0] for r in x["fin"]["q"]].index(q)] if x.get("bt") and k in x["bt"] and q in [r[0] for r in x["fin"]["q"]] else None
    return Q, [[at(x, q) for q in Q] for x in xs]


HARN = r"""
const E = {}, el = k => E[k] || (E[k] = { innerHTML: '', value: '', textContent: '', H: {}, addEventListener(t, f) { this.H[t] = f; } });
const $ = s => el(s), window = {}, BTN = ['roe', 'dr'].map(v => ({ dataset: { v }, on: null }));
BTN.forEach(b => { b.classList = { toggle: (c, x) => { b.on = c === 'on' && x; } }; });
const document = { querySelectorAll: s => s === '#cmpQSeg button' ? BTN : [] };
const location = { hash: '' }, history = { state: null, replaceState(s, t, u) { location.hash = u; } };
let charts = [], IXOK = true; const disposeKCharts = () => { charts.forEach(c => c.remove()); charts = []; }, css = n => n, CH = [];
window.LightweightCharts = { createChart: (e, o) => { const g = { o, e, S: [], rm: 0, timeScale: () => ({ fitContent() {} }), subscribeCrosshairMove(f) { g.cb = f; }, remove() { g.rm++; },
  addLineSeries(so) { const s = { so, setData(d) { s.d = d; }, setMarkers() {}, createPriceLine() {} }; g.S.push(s); return s; } }; CH.push(g); return g; } };
const IX = { d: DD, TAIEX: DD.map((_, i) => 100 + i) };
async function getJSON(u) { if (u === 'data/ix.json' && IXOK) return IX; throw new Error('404 ' + u); }
const loadStock = async c => DATA[c], App = { latest: LL, watch: new Set(), stockCache: {} };
const ID = g => g.e === E['#cmpC'] ? 'C' : g.e === E['#cmpD'] ? 'D' : g.e === E['#cmpQC'] ? 'Q' : '?';
const snap = () => ({ h: E['#view'].innerHTML, qt: (E['#cmpQT'] || {}).textContent, qk: App.cmpQk, n: charts.length, dl: [], ql: [],
  ch: CH.map(g => { const t = g.S[0] && g.S[0].d[0].time; return { id: ID(g), rm: g.rm, q: !!g.__q, tk: ID(g) === 'C' ? null : [g.o.timeScale.tickMarkFormatter(t), g.o.localization.timeFormatter(t)],
    opt: [g.o.handleScroll, g.o.handleScale, g.o.autoSize], s: g.S.map(s => [s.so.color, s.so.pointMarkersVisible, s.so.autoscaleInfoProvider ? s.so.autoscaleInfoProvider() : null, s.d]) }; }) });
const R = async (a, k) => { CH.length = 0; App.cmpIx = null; ['#cmpDL', '#cmpQL', '#cmpQT'].forEach(x => delete E[x]); location.hash = '#/compare/' + a + '/' + k;
  await window.renderCompare(a, k); const o = snap();
  for (const [id, key] of [['D', 'dl'], ['Q', 'ql']]) { const g = CH.find(x => ID(x) === id); if (!g) continue; const L = E[id === 'D' ? '#cmpDL' : '#cmpQL'];
    o[key].push(L.innerHTML); for (let i = 0; i < g.S[0].d.length; i++) { g.cb({ logical: i, time: 't' }); o[key].push(L.innerHTML); } g.cb({ logical: null }); o[key].push(L.innerHTML); }
  return o; };
"""
CASES = [("mix", "A1,F1,E1,N1", "w"), ("fin", "F1,E1", "w"), ("etf", "E1", "w"), ("none", "Z1,N1", "w"), ("gap", "P1,A1", "20"), ("empty", "", "w")] + \
        [("r" + k, "A1,B1", k) for k in ("20", "60", "120", "y", "w")]
RUN = r"""
(async () => { const out = {};
  for (const [n, a, k] of CASES) out[n] = await R(a, k);
  App.cmpQk = 'roe'; out.q1 = await R('Q1', 'w'); App.cmpQk = undefined;
  out.mix2 = await R('A1,F1,E1,N1', 'w'); const sg = E['#cmpQSeg'];
  if (sg && sg.H.click) sg.H.click({ target: { closest: () => ({ dataset: { v: 'dr' } }) } }); const prev = CH.slice(); out.click = snap(); out.click.btn = BTN.map(b => b.on);
  out.again = await R('A1,F1,E1,N1', 'w'); out.again.prev = prev.map(g => [ID(g), g.rm]); App.cmpQk = undefined;
  IXOK = false; out.noix = await R('A1,F1', 'w'); IXOK = true;
  console.log(JSON.stringify(out)); })().catch(() => console.log('"ERR"'));"""


def _page(cmp, data=FIX):
    js = "\n".join([_grab(APP, n) for n in ("fmt", "sgn", "cls", "esc", "md", "segHTML", "onSeg", "noteHTML", "failHTML")] + [_grab(STK, n) for n in ("adjFactors", "qName", "qShort")])
    return _node(js + f"\nconst DD = {json.dumps(DD)}, LL = {json.dumps(LL)}, DATA = {json.dumps(data)}, CASES = {json.dumps(CASES)};" + HARN + cmp + RUN)


f1 = lambda v: "--" if v is None else f"{v:,.1f}%"
f2 = lambda v: "--" if v is None else f"{v:,.2f}%"
leg = lambda lab, codes, vals, f: f"<span><b>{lab}</b></span>" + "".join(
    f'<span><i class="cmp-dot" style="background:var(--cmp{j + 1})"></i>{c} <b>{f(v)}</b></span>' for j, (c, v) in enumerate(zip(codes, vals)))
qn = lambda q: f"{q // 100} Q{q % 100}"


def _chk_d(o, codes, b):
    """當沖段：說明逐字、每檔一條 series（顏色、0～100、沒有圓點、null 只有 time）、圖例（最後一天、逐日、離開後回到最後一天）。"""
    days, W = [d for d in DD if d > b], dt_want(b, codes)
    g = [c for c in o["ch"] if c["id"] == "D"]
    ser = [[f"--cmp{j + 1}", False, {"priceRange": {"minValue": 0, "maxValue": 100}}, [{"time": t, **({} if v is None else {"value": v}), **({"color": "transparent"} if v is not None and [*w, 0][i + 1] is None else {})} for i, (t, v) in enumerate(zip(days, w))]]
           for j, w in enumerate(W)]
    L = [leg(d.replace("-", "/"), codes, [w[i] for w in W], f2) for i, d in enumerate(days)]
    m, d = map(int, days[0][5:].split("-"))
    return (DT_H.format(days[0], DD[-1]) in o["h"] and len(g) == 1 and g[0]["s"] == ser and g[0]["opt"] == [False, False, True]
            and g[0]["tk"] == [f"{m}/{d}", days[0].replace("-", "/")] and o["dl"] == [L[-1]] + L + [L[-1]])


def _chk_q(o, codes, k, tail, on="roe", n=2):
    Q, V = q_want(codes, k)
    times = [f"{q // 100}-{QD[q % 100]}" for q in Q]
    g = [c for c in o["ch"] if c["id"] == "Q"]
    ser = [[f"--cmp{j + 1}", True, None, [{"time": t, **({} if v is None else {"value": v})} for t, v in zip(times, w)]] for j, w in enumerate(V)]
    L = [leg(qn(q), codes, [w[i] for w in V], f1) for i, q in enumerate(Q)]
    seg = SEG.format(*("on" if x == on else "" for x in ("roe", "dr"))) if n == 2 else ""
    return (Q_H.format(seg, tail) in o["h"] and o["qt"] == TITLE[k].format(len(Q)) and len(g) == 1 and g[0]["q"] and g[0]["s"] == ser
            and g[0]["tk"] == [f"{str(Q[0])[2:4]}Q{Q[0] % 100}", qn(Q[0])] and o["ql"] == [L[-1]] + L + [L[-1]] and o["h"].endswith("</section>"))


def check_page(cmp=CMP):
    o = _page(cmp)
    if o is None or o == "ERR":
        return o is None
    D0, D9 = DD[0], DD[9]
    mix_tail = "F1 不是一般業，不計算負債比。E1 是 ETF，沒有季報。本站沒有 N1 的季報資料。"
    m, c, a = o["mix"], o["click"], o["again"]
    Qd = [g for g in c["ch"] if g["id"] == "Q"]
    _, Vd = q_want(["A1", "F1", "E1", "N1"], "dr")
    return (_chk_d(m, ["A1", "F1", "E1", "N1"], D0) and _chk_q(m, ["A1", "F1", "E1", "N1"], "roe", mix_tail) and [g["id"] for g in m["ch"]] == ["C", "D", "Q"]
            and m["n"] == 3 and m["h"].index('<details class="note">') < m["h"].index("當沖占成交量（%") < m["h"].index('id="cmpQC"') and m.get("qk") is None
            # 點「負債比」：只重建季線（驗收 18）；同次瀏覽重畫預設負債比、換頁釋放三張圖（驗收 19、25）
            and c["qt"] == TITLE["dr"].format(10) and c["qk"] == "dr" and c["btn"] == [False, True] and c["n"] == 3
            and [(g["id"], g["rm"]) for g in c["ch"]] == [("C", 0), ("D", 0), ("Q", 1), ("Q", 0)] and [s[3] for s in Qd[1]["s"]] == [
                [{"time": s["time"], **({} if v is None else {"value": v})} for s, v in zip(Qd[0]["s"][0][3], w)] for w in Vd]
            and _chk_q(a, ["A1", "F1", "E1", "N1"], "dr", mix_tail, on="dr") and a["prev"] == [["C", 1], ["D", 1], ["Q", 1], ["Q", 1]]
            # 全部金融業（夾 ETF）、全部 ETF、全部沒有 bt／當沖全 null（驗收 11、23、24）
            and _chk_d(o["fin"], ["F1", "E1"], D0) and _chk_q(o["fin"], ["F1", "E1"], "roe", "F1 不是一般業，不計算負債比。E1 是 ETF，沒有季報。", n=1)
            and _chk_d(o["etf"], ["E1"], D0) and o["etf"]["h"].endswith(DT_H.format(DD[1], DD[-1]) + "</section>")
            and all(s not in o["none"]["h"] for s in ('id="cmpD"', "cmpQT", "是金融、保險")) and [g["id"] for g in o["none"]["ch"]] == ["C"]
            # 依日期對應（prices.d 中間缺日）、只有負債比（驗收 20）
            and _chk_d(o["gap"], ["P1", "A1"], D9) and _chk_q(o["gap"], ["P1", "A1"], "roe", "本站沒有 P1 的季報資料。")
            and _chk_q(o["q1"], ["Q1"], "dr", "", n=1) and "cmpQSeg" not in o["q1"]["h"] and o["q1"]["qk"] == "roe"
            # 期間切換：當沖跟期間、季線不變（驗收 27）
            and all(_chk_d(o["r" + k], ["A1", "B1"], D9 if k == "20" else D0) and _chk_q(o["r" + k], ["A1", "B1"], "roe", "") for k in ("20", "60", "120", "y", "w"))
            and all(s not in o[n]["h"] for n in ("empty", "noix") for s in ('id="cmpD"', "cmpQT", "是金融、保險")) and o["noix"]["ch"] == [])


def check_same(cmp=CMP):
    """沒有 bt、dt 的假資料、ix.json 讀不到、清單空：畫面、series 和改前相同（驗收 26、29、30）。"""
    r = [_page(cmp, STRIP), _page(old_src(CMP), STRIP), _page(cmp), _page(old_src(CMP))]
    if None in r or "ERR" in r:
        return None in r and "ERR" not in r
    new, old2, full, old = r
    keys = [n for n, *_ in CASES] + ["q1", "mix2"]
    for n in keys:                                                       # 第 167 輪：多了基本資料小表（一律顯示），拿掉再比
        new[n]["h"] = re.sub(r'<div class="ch-label" style="margin-top:14px">基本資料.*?</table></div>\s*<div class="muted small"><details.*?</details></div>', "", new[n]["h"], flags=re.S)
        new[n]["h"] = re.sub(r'<div class="small cmp-act".*?</div>', "", new[n]["h"], flags=re.S)     # 第 186 輪：多了主動 ETF 持有一行
    return (all(new[n]["h"] == old2[n]["h"] and new[n]["ch"] == old2[n]["ch"] and full[n]["ch"][:1] == old2[n]["ch"][:1] for n in keys)
            and all(full[n]["h"] == old[n]["h"] for n in ("noix", "empty")))


def check_src(cmp=CMP):
    """純函式 0 改動、改前重建整檔雜湊、新行語法與儲存鍵（驗收 9、28、31、37）。"""
    new = [l for l in cmp.splitlines() if l not in old_src(CMP).splitlines()]
    return (hashlib.sha1("\n".join(_grab(cmp, n) for n in FNS).encode()).hexdigest()[:12] == "37455aac1092"
            and (SHA(cmp) != NEW_V or SHA(old_src(cmp)) == OLD_V) and not any(s in l for l in new for s in T61.NODE14)
            and not any(s in cmp for s in ("localStore", "localStorage", "sessionStorage")) and cmp.count("第 65 輪") == 3)


def test_pure_page():
    assert check_pure()
    assert check_page()
    assert check_same()
    assert check_src()


# ─── 檔案、用詞、文件（驗收 32、36、38）──────────────────────────────────
def check_files(html=HTML, cmp=CMP):
    other = [f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}" for f in ("app.js", "app.css", "stock.js", "tools.js", "help.js")]
    return (f"compare.js?v={SHA(cmp)}" in html and f"compare.js?v={OLD_V}" not in html and html.count("?v=") == 6 and all(s in html for s in other)
            and all(s in html for s in ("app.js?v=363bf2f4", "app.css?v=fe61a4df", "stock.js?v=60a4ea5c", "tools.js?v=85f0b016", "help.js?v=9324b89d")))


def check_words(cmp=CMP, readme=README, it=ITER):
    o = old_src(CMP).splitlines()
    seg = [l for l in cmp.splitlines() if l not in o] + [l for l in readme.splitlines() if l.startswith(("- 第 65 輪", "python3 tests/test_iter65.py"))]
    seg += [l for l in it.splitlines() if l.startswith("- 第 65 輪")]
    s = "\n".join(seg).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter64.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 64 輪自選頁小項"))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 64 輪（"))
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1
            and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 65 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印示例，驗收 39）──────────────────────────────
def test_data():
    D = ROOT / "site" / "data"
    cs = [c for c in ("2330", "1623", "2881") if (D / "stocks" / f"{c}.json").exists()]
    if not ((D / "ix.json").exists() and cs):
        print("  （沒有 site/data/ix.json 或示例股票，略過實際資料）")
        return
    xs = {c: json.loads((D / "stocks" / f"{c}.json").read_text(encoding="utf-8")) for c in cs}
    o = _node("const window = {};\n" + CMP + f"\nconst ix = {(D / 'ix.json').read_text(encoding='utf-8')}, X = {json.dumps(xs)}, C = {json.dumps(cs)}, b = ix.d[ix.d.length - 21];"
              "\nconsole.log(JSON.stringify([b, C.map(c => cmpDt(ix.d, b, X[c]).slice(-1)[0]), ['roe', 'dr'].map(k => cmpQtr(C.map(c => X[c]), k))]));")
    if o is None:
        print("  （沒有 node，略過實際資料）")
        return
    assert o != "ERR"
    b, d, q = o
    print(f"  20 日當沖（起點 {b} 之後）最後一天：" + "、".join(f"{c} {v}" for c, v in zip(cs, d)))
    for k, r in zip(("ROE", "負債比"), q):
        print(f"  {k} {r['Q'][0]}～{r['Q'][-1]}（{len(r['Q'])} 季）最新季：" + "、".join(f"{c} {v[-1] if v else None}" for c, v in zip(cs, r["v"])))


# ─── 反證：原始碼改壞，對應的檢查要失敗（02-pm.md 二之十一）───────────────────
def test_contrast():
    rows = [
        ("cmpDt 依位置取末 N 格", check_pure, "return days.filter(d => d > b).map(d => d in at ? at[d] : null);",
         "const n = days.filter(d => d > b).length; return (x.dt && x.dt.ra || []).slice(-n).map(v => v == null ? null : v);"),
        ("cmpDt 含起點日", check_page, "return days.filter(d => d > b).map(", "return days.filter(d => d >= b).map("),
        ("cmpQtr 依位置對齊", check_pure, "qs(x).indexOf(q)", "Q.indexOf(q) - Q.length + qs(x).length"),
        ("cmpQtr 仍取 8 季", check_pure, ".sort((a, b) => a - b).slice(-12);", ".sort((a, b) => a - b).slice(-8);"),
        ("cmpQtr 把 bv 當成 roe", check_page, "const i = x.bt && x.bt[k] ?", "const i = x.bt && (x.bt[k] = x.bt[k] || x.bt.bv) ?"),
        ("ETF 用 !s.x.bt 判斷", check_page, "eq = X ? S.filter(s => !L.stocks[s.c])", "eq = X ? S.filter(s => !s.x.bt)"),
        ("QO 不檢查非 null", check_page, " && s.x.bt[q].some(v => v != null)", ""),
        ("drawQ 內寫 App.cmpQk", check_page, "const drawQ = k => { ", "const drawQ = k => { App.cmpQk = k; "),
        ("X 為 null 時讀 s.x（QO）", check_page, "const QO = X ? ", "const QO = true ? "),
        ("X 為 null 時讀 s.x（fq）", check_same, "const fq = X ? ", "const fq = true ? "),
        ("季線跟期間", check_page, "cmpQtr(S.map(s => s.x), k), times",
         "cmpQtr(S.map(s => s.x), k); if (DD_.length < 25) { R_.Q = R_.Q.slice(-4); R_.v = R_.v.map(a => a.slice(-4)); } const times"),
        ("當沖拿掉 autoscaleInfoProvider", check_page, "autoscaleInfoProvider: fx === dfx ?", "autoscaleInfoProvider: false ?"),
        ("季線拿掉 pointMarkersVisible", check_page, "pointMarkersVisible: fx !== dfx,", "pointMarkersVisible: false,"),
        ("新圖沒 push 進 charts", check_page, "    charts.push(g); return g; };", "    return g; };"),
        ("切換時重建全部小圖", check_page, "charts.filter(g => g.__q)", "charts.filter(g => g !== charts[0])"),
        ("說明拿掉金融業句", check_page, "${fq.length ? `${fq.join('、')} 不是一般業，不計算負債比。` : ''}", ""),
        ("說明拿掉本站沒有季報句", check_page, "${nq.length ? `本站沒有 ${nq.join('、')} 的季報資料。` : ''}", ""),
        ("沒有可畫的數字仍畫空季線", check_page, "    (qk ? `<div class=\"ch-label\"", "    (qk || eq.length ? `<div class=\"ch-label\""),
        ("當沖全 null 仍畫", check_page, "dtOn = DT && DT.some(a => a.some(v => v != null))", "dtOn = DT"),
        ("切換鈕文字改回原型", check_page, "[['roe', 'ROE'], ['dr', '負債比']]", "[['roe', 'ROE（近 4 季）'], ['dr', '負債比']]"),
        ("改到既有純函式", check_src, "  const f = Math.floor(v * 100);", "  const f = Math.floor(v * 100) ;"),
        ("新程式用 ??=", check_src, "  const dfx = v => fmt(v, 2) + '%';", "  const dfx = v => fmt(v, 2) + '%'; App.z ??= 1;"),
        ("用 localStore 記切換", check_src, "{ App.cmpQk = v; ", "{ App.cmpQk = v; localStore('cmpQk', null, v); "),
        ("?v= 沒更新", lambda h: check_files(h), HTML, f"compare.js?v={SHA(CMP)}", f"compare.js?v={OLD_V}"),
        ("用詞（清單中的任一詞）", lambda s: check_words(s) == [], CMP, "（不能拖曳縮放；", f"（不能拖曳縮放{sorted(WORDS)[0]}；"),
        ("用詞（單字詞）", lambda s: check_words(CMP, s) == [], README, "沒有線並註明原因）", f"沒有線並註明原因{min(w for w in WORDS if len(w) == 1)}）"),
        ("README 行改位置", check_docs, README, README_T + "\n", ""),
    ]
    for row in rows:
        name, check, src, old, new = row if len(row) == 5 else (row[0], row[1], CMP, row[2], row[3])
        bad = _mut(src, old, new)
        try:
            ok = check(bad) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
