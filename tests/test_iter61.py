"""第 61 輪（不連網、不連資料庫）：當沖比率走勢跟籌碼圖表區間連動（F55-延伸a）。
F61-1 匯出 dt.ra（對齊 prices.d 的全期當沖比率）、_load_dt 從行情起日讀；F61-2 籌碼分頁「當沖」組的柱狀圖（取代第 55 輪 dtBars）。
匯出直接執行 export.dt_stock；畫面取出 stock.js 的程式在 node 執行（沿用 test_iter28／43 的假 LightweightCharts 與 $ 替身，node 14 可跑）。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter61.py
"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter28 as T28  # noqa: E402
import test_iter43 as T43  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter55 as T55  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter57 as T57  # noqa: E402
import test_iter60 as T60  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, STK, HTML, README, ITER = (SRC(p) for p in ("twstock/export.py", "site/stock.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _grab_py, _inner, _node, _mut = T28._grab, T52._grab_py, T43._inner, T56._node, T52._mut
H = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
WORDS = ({"買進", "賣出", "反彈", "見底", "買點", "超賣", "超買", "推薦", "強勢股", "飆股", "勝率", "保證", "穩賺", "建議", "便宜", "亮點",
          "低估", "高估", "跑贏", "跑輸", "贏過", "輸給", "領先", "落後", "超額報酬", "熱", "冷", "過熱", "當沖客", "隔日沖"}
         | T55.ADVICE | T57.WORDS | T52.ADVICE | T60.WORDS)
NODE14 = (".at(", "replaceAll", "||=", "&&=", "??=")

# ─── 程式逐字（02-pm.md 二之一）────────────────────────────────────
PY_PREV = '           "t": lots(v[j]) if j is not None and v[j] else None, "r5": r5, "n5": n5, "r20": r20, "n20": n20,\n'
PY_RA = '           "ra": [r(i) for i in range(len(d_))]}             # 第 61 輪 F61-1：對齊 prices.d 的全期當沖比率（籌碼分頁圖跟圖表區間）\n'
PY_DTX = "    dtx = _load_dt(cur, min(rows[0][0] for rows in prices.values()))   # 第 55 輪 F55-4：當沖（表不存在時 None）；第 61 輪 F61-1：讀全期（ra）\n"
HASH_PY = {"_load_dt": "b111764b370b", "dt_note": "04ea8b5c10d5"}      # 改前原始碼
HASH_DT_STOCK = "90669237677c"                                         # 改前 dt_stock（拿掉 ra 那行後要相同）
SELECTS = 71   # 第 179 輪法人日多 2 個子查詢（QA179-1）；第 295 輪除權息預告 1 個
JS_DT = "  const DT = data.dt, dpc = v => v == null ? '--' : fmt(v, 2) + '%', ra = DT?.ra || [];\n"
JS_CH = ("    (ra.some(v => v != null) ? chLeg('當沖占成交量（%，縱軸固定 0～100%）', 'dtC', 90) : '') +   // 第 61 輪 F61-2：跟圖表區間，buildChip 畫\n"
         "    (ra.some((v, i) => v == null && data.prices.d[i] <= DT.d) ? '<div class=\"muted small\">空白 = 不在當沖名單（例如處置期間）、沒有成交或官方未揭露</div>' : '');\n")
JS_BC = """  if (data.dt?.ra && $('#dtC')) {             // 第 61 輪 F61-2：當沖占成交量（ra 對齊 prices.d，用日期對應；柱不用漲跌色；縱軸固定 0～100%）
    const m = Object.fromEntries(data.prices.d.map((d, i) => [d, data.dt.ra[i]])), R = raw.map(r => m[r.d] ?? null), dc = mk('dtC', true);
    const bar = dc.addHistogramSeries({ color: text2, priceFormat: { type: 'custom', minMove: 0.01, formatter: v => fmt(v, 0) + '%' }, priceLineVisible: false, lastValueVisible: false,
      autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) });
    bar.setData(R.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v }));
    anchors.push([dc, bar, R]);
    legs.push(i => { const j = at(R, i); $('#dtCL').innerHTML = `${day(i, j)}<span>當沖 <b class="num">${R[j] == null ? '--' : fmt(R[j], 2) + '%'}</b></span>`; });
  }
"""
JS_CL_END = "借券賣出 <b class=\"num\">${fmt(LB[j])}</b></span>`; });\n  }\n"
HASH_JS = "9a964217f332"                                                       # 改前 dtNote、dtCards、dtFoot、暫停先賣後買那行
LEG = '<div class="ch-label">當沖占成交量（%，縱軸固定 0～100%）<span id="dtCL" style="display:contents"></span></div><div id="dtC" class="chart-box" style="height:90px"></div>'
BLANK = '<div class="muted small">空白 = 不在當沖名單（例如處置期間）、沒有成交或官方未揭露</div>'


# ─── 匯出（驗收 1～6）──────────────────────────────────────────
def check_export_src(src=EXP):
    f = _grab_py(src, "dt_stock")
    ls = src.splitlines(keepends=True)
    bad = [] if PY_PREV + PY_RA in f and f.count('"ra"') == 1 == src.count('"ra"') else ["ra 那行"]
    if H(f.replace(PY_PREV + PY_RA, PY_PREV[:-2] + "}\n")) != HASH_DT_STOCK:
        bad.append("dt_stock 其他行")
    if any(H(_grab_py(src, n)) != h for n, h in HASH_PY.items()) or src.count("SELECT") != SELECTS:
        bad.append("_load_dt／dt_note／SELECT")
    if PY_DTX not in ls or not ls[ls.index(PY_DTX) - 1].startswith("    news = news_state(") or not ls[ls.index(PY_DTX) + 1].startswith("    prof = _load_profile("):
        bad.append("_load_dt 呼叫")
    return bad


def check_since(src=EXP):
    """把 _load_dt 呼叫那行的引數拿出來執行：起點 = 全市場最早日線（不是最新日 − 60 天）。"""
    line = next(l for l in src.splitlines() if l.startswith("    dtx = _load_dt("))
    prices = {"2330": [(date(2025, 10, 30), 1)], "6924": [(date(2026, 1, 5), 1)], "7889": [(date(2026, 12, 1), 1)]}
    ns = {"prices": prices, "latest_date": date(2026, 12, 3), "timedelta": timedelta, "cur": None, "_load_dt": lambda cur, since: since}
    got = eval(line.split("=", 1)[1].split("#")[0], ns)
    seen = []

    class Cur:
        def execute(self, sql, *p):
            seen.append(p)
            return self

        def fetchone(self):
            return (1,)

        def __iter__(self):
            return iter([])
    export._load_dt(Cur(), got)
    return [] if got == date(2025, 10, 30) and seen[-1] == (got, got) else [("起點", got, seen)]


def check_dt(src=EXP):
    f = T52._fn(export, src, "dt_stock")
    days = [date(2026, 10, 1) + timedelta(i) for i in range(30)]
    vol = [1000 * (i + 1) for i in range(30)]
    vol[2], vol[5] = 0, None
    rows = {d: (37 * (i + 1) + i, 10_000_000 * i, 9_000_000 * i, 0) for i, d in enumerate(days[:-1]) if i not in (3, 12)}   # 第 4、13 天不在名單；最後一天在 top 之後
    rows[days[-2]] = (5000, 123_456_789, 98_765_432, 1)
    top = (days[-2], 0)
    x = f(days, vol, rows, top)
    want = [round(rows[d][0] / vol[i] * 100, 2) if d in rows and vol[i] else None for i, d in enumerate(days)]
    bad = []
    if x.get("ra") != want or len(want) != 30 or [want[i] for i in (2, 3, 5, 12, 29)] != [None] * 5 or want[0] != 3.7:
        bad.append(("ra", x.get("ra")))
    k = [i for i, d in enumerate(days) if d <= top[0]][-20:]
    ra = x.get("ra") or []
    if [ra[i] if i < len(ra) else "缺" for i in k] != x["rr"] or x["dd"] != [str(days[i]) for i in k]:
        bad.append("ra 與 rr")
    if list(x) != ["d", "fin", "dd", "rr", "r", "t", "r5", "n5", "r20", "n20", "ra", "v", "b", "s", "ns"]:
        bad.append(("鍵順序", list(x)))
    old = T52._fn(export, src.replace(PY_PREV + PY_RA, PY_PREV[:-2] + "}\n"), "dt_stock")
    for d_, v, r_, t in ((days, vol, rows, top), (days, vol, {}, (days[-2], 1)), (days, vol, rows, (days[-1], 0)), (days[:20], vol[:20], rows, (days[19], 0))):
        y = f(d_, v, r_, t)
        if {a: b for a, b in y.items() if a != "ra"} != old(d_, v, r_, t) or len(y.get("ra", ())) != len(d_):
            bad.append(("其他鍵", t))
    if f(days, vol, rows, (date(2026, 9, 1), 0)) is not None or f(days[:-5], vol[:-5], rows, top) is not None:
        bad.append("回傳 None 的兩種情況")
    return bad


def test_export():
    assert check_export_src() == []
    assert check_since() == []
    assert check_dt() == []
    assert T55.check_export() == []


# ─── 畫面：當沖段 HTML（驗收 7～11）─────────────────────────────────
def check_src(stk=STK):
    bad = [] if "dtBars" not in stk and "近 ${dd.length} 個交易日" not in stk else ["dtBars"]
    if JS_DT not in stk or JS_CH not in stk or JS_CL_END + JS_BC + "  charts = anchors.map(a => a[0]);" not in stk:
        bad.append("逐字")
    ns = next(l for l in stk.splitlines() if "這天暫停先賣後買" in l)
    if H("\n".join(_inner(stk, x) for x in ("  const dtNote", "  const dtCards", "  const dtFoot")) + "\n" + ns) != HASH_JS:
        bad.append("卡片、組標題、頁尾")
    if ns + "\n" + JS_CH not in stk:
        bad.append("暫停先賣後買那行之後")
    return bad + T55.check_stock(stk)


CASES = [  # [名稱, dt]；prices.d = 10/01～10/05
    ["有空白", {"d": "2026-10-04", "ra": [10, None, 20, 30, None]}],
    ["只有 dt.d 之後空白", {"d": "2026-10-04", "ra": [10, 15, 20, 30, None]}],
    ["沒有空白", {"d": "2026-10-05", "ra": [10, 15, 20, 30, 40]}],
    ["全是 null", {"d": "2026-10-05", "ra": [None] * 5}],
    ["沒有 ra（舊 JSON）", {"d": "2026-10-05", "rr": [10, None]}],
    ["沒有 dt", None],
    ["暫停先賣後買", {"d": "2026-10-05", "ns": 1, "ra": [10, 15, 20, 30, 40]}],
]


def check_html(stk=STK):
    js = T28.HELPERS + "\n" + _inner(stk, "  const chLeg") + "\nconst out = %s.map(([n, dt]) => { const data = { prices: { d: ['2026-10-01', '2026-10-02', '2026-10-03', '2026-10-04', '2026-10-05'] }, dt };\n" % json.dumps(CASES) + \
        "\n".join(_inner(stk, x) for x in ("  const DT = ", "  const dtChart")) + "\n  return dtChart; });\nconsole.log(JSON.stringify(out));"
    o = _node(js)
    if o is None:
        return []
    want = [LEG + BLANK, LEG, LEG, None, "", "", '<div class="muted small">這天暫停先賣後買（例如停止過戶前 5 個營業日）</div>' + LEG]
    if o == "ERR":
        return ["ERR"]
    return [(c[0], h) for c, h, w in zip(CASES, o, want) if (w is None and 'id="dtC"' in h) or (w is not None and h != w)]


# ─── 畫面：buildChip（驗收 12～21）────────────────────────────────
N = 130
DAYS = [str(date(2026, 3, 2) + timedelta(i)) for i in range(N)]
RA = [None, None, None] + [None if i in (50, 51, 127) else round((i * 7 % 97) + 0.25, 2) for i in range(3, N - 1)] + [None]   # 前 3 格上市前；最後一格官方還沒公布


def check_chart(stk=STK):
    P = {"d": DAYS, "o": [None] * 3 + [10] * (N - 3), "h": [None] * 3 + [10] * (N - 3), "l": [None] * 3 + [10] * (N - 3), "c": [None] * 3 + [10] * (N - 3),
         "v": [0] * 3 + [1] * (N - 3), "ch": [None] * 3 + [0] * (N - 3)}
    js = T28.HELPERS + "\n" + "\n".join(_grab(stk, n) for n in ("INVESTORS", "CHIP_I", "disposeKCharts", "adjFactors", "aggregate", "buildChip", "shChart")) + r"""
let charts = [], chipN = '20', chipI = 'f';
const css = v => v, created = [], els = {};
const $ = s => s in els ? els[s] : (els[s] = { innerHTML: '' });
const window = { LightweightCharts: { createChart: (el, opt) => {
  const c = { el, opt, ser: [], calls: [], addHistogramSeries(o) { const s = this.addLineSeries(o); s.hist = true; return s; },
    addLineSeries(o) { const s = { o, setData(d) { this.data = d; }, createPriceLine() {} }; this.ser.push(s); return s; },
    timeScale: () => ({ fitContent() {} }), subscribeCrosshairMove(f) { this.cb = f; },
    setCrosshairPosition(p, t, s) { this.calls.push([p, t, s === this.ser[0]]); }, clearCrosshairPosition() { this.calls.push('clear'); }, remove() {} };
  created.push(c); return c; } } };
const P = %s, RA = %s, n = P.d.length;
const base = { market: 'TWSE', prices: P, insti: { f: P.d.map(() => 1), t: P.d.map(() => 1), dl: P.d.map(() => 1) },
  mg: { mb: P.d.map(() => 100), sb: P.d.map(() => 1), lb: P.d.map(() => 50) }, fh: P.d.map(() => 70), ev: [] };
const run = (dt, E, cn) => { created.length = 0; chipN = cn; if (E) els['#cpC'] = null; else delete els['#cpC'];
  buildChip(Object.assign({}, base, dt === undefined ? {} : { dt }, E ? { insti: undefined } : {}), E);
  const dc = created.find(c => c.el === els['#dtC']), cm = created.find(c => c.el === els['#cmC']);
  const r = { n: created.length, inCharts: charts.length, T: cm.ser[0].data.map(p => p.time), leg: els['#dtCL'].innerHTML };
  if (dc) { const s = dc.ser[0];
    Object.assign(r, { nser: dc.ser.length, hist: !!s.hist, tv: dc.opt.timeScale.visible, color: s.o.color, plv: s.o.priceLineVisible, lvv: s.o.lastValueVisible,
      auto: s.o.autoscaleInfoProvider && s.o.autoscaleInfoProvider(), fmt: [24.79, 0, 100].map(s.o.priceFormat.formatter), data: s.data, inAnchors: charts.includes(dc) });
    const k = r.T.indexOf('%s'), z = r.T.indexOf('%s'); cm.cb({ logical: k, time: r.T[k] }); cm.cb({ logical: z, time: r.T[z] }); r.calls = dc.calls;
    r.hover = els['#dtCL'].innerHTML; if (dc.cb) dc.cb({ logical: k, time: r.T[k] }); r.back = cm.calls; }
  return r; };
els['#dtCL'] = { innerHTML: '' };
const out = {};
for (const cn of ['20', '60', '120', 'all']) out[cn] = run({ d: P.d[n - 2], ra: RA }, false, cn);
out.full = run({ d: P.d[n - 1], ra: RA.slice(0, -1).concat([12.5]) }, false, '20');
out.none = run(undefined, false, '20'); out.nora = run({ d: P.d[n - 1], rr: [1] }, false, '20');
out.etf = run({ d: P.d[n - 2], ra: RA }, {}, '60'); out.etfnone = run(undefined, {}, '60');
console.log(JSON.stringify(out));""" % (json.dumps(P), json.dumps(RA), DAYS[100], DAYS[50])
    o = _node(js)
    if o is None:
        return []
    if o == "ERR":
        return ["ERR"]
    bad, m = [], dict(zip(DAYS, RA))
    for cn, k in (("20", 20), ("60", 60), ("120", 120), ("all", N - 3)):
        r, T = o[cn], DAYS[-k:]
        want = [{"time": t} if m[t] is None else {"time": t, "value": m[t]} for t in T]
        if (r["n"], r["inCharts"], r["nser"], r["hist"], r["tv"], r["T"]) != (7, 7, 1, True, True, T) or r["data"] != want or not r["inAnchors"]:
            bad.append(("點數、日期對應、whitespace", cn, r["n"], r["inCharts"], r["data"][:3]))
        if (r["color"], r["plv"], r["lvv"], r.get("auto"), r["fmt"]) != ("--text2", False, False, {"priceRange": {"minValue": 0, "maxValue": 100}}, ["25%", "0%", "100%"]):
            bad.append(("樣式、縱軸、刻度", cn, r["color"], r.get("auto"), r["fmt"]))
        if r["leg"] != f'<span><b>{DAYS[-2][5:].replace("-", "/")}</b></span><span>當沖 <b class="num">{m[DAYS[-2]]:.2f}%</b></span>':
            bad.append(("圖例：最後一格 null 時往前", cn, r["leg"]))
    a = o["all"]
    if a["calls"] != [[m[DAYS[100]], DAYS[100], True], "clear"] or a["hover"] != f'<span><b>{DAYS[50][5:].replace("-", "/")}</b></span><span>當沖 <b class="num">--</b></span>' \
            or not a["back"] or a["back"][-1] != [100, DAYS[100], True]:
        bad.append(("十字線同步", a["calls"], a["hover"], a["back"][-1:]))
    if o["full"]["leg"] != f'<span><b>{DAYS[-1][5:].replace("-", "/")}</b></span><span>當沖 <b class="num">12.50%</b></span>':
        bad.append(("圖例最新一天", o["full"]["leg"]))
    if (o["none"]["n"], o["nora"]["n"], "nser" in o["none"], "nser" in o["nora"]) != (6, 6, False, False):
        bad.append(("沒有 dt／沒有 ra 不畫", o["none"]["n"], o["nora"]["n"]))
    e = o["etf"]
    if (e["n"], o["etfnone"]["n"], e["color"], len(e["data"])) != (3, 2, "--text2", 60) or e["data"] != [{"time": t} if m[t] is None else {"time": t, "value": m[t]} for t in DAYS[-60:]]:
        bad.append(("ETF", e["n"], o["etfnone"]["n"]))
    return bad


def test_page():
    assert check_src() == []
    assert check_html() == []
    assert check_chart() == []


# ─── 實際匯出檔（驗收 31～33；PG export 前沒有 ra → 略過）────────────────
def test_data():
    L = ROOT / "site" / "data" / "latest.json"
    if not L.exists():
        print("  （沒有 site/data，略過）")
        return
    top = {x["d"] for x in (json.loads(L.read_text(encoding="utf-8")).get("dt") or {}).values()}
    n, old, bad = {"stocks": 0, "etfp": 0}, 0, []
    for kind in n:
        for f in sorted((ROOT / "site" / "data" / kind).glob("*.json")):
            J = json.loads(f.read_text(encoding="utf-8"))
            dt = J.get("dt")
            if not dt or dt["d"] not in top:            # 沒有 dt，或這次匯出沒有重寫的舊檔（例如已停止交易的 ETF）
                old += bool(dt)
                continue
            if "ra" not in dt:
                bad.append((f.name, "沒有 ra"))
                continue
            n[kind] += 1
            ra, d = dt["ra"], J["prices"]["d"]
            k = [i for i, x in enumerate(d) if x <= dt["d"]][-20:]
            if len(ra) != len(d) or [ra[i] for i in k] != dt["rr"] or any(ra[i] is not None for i, x in enumerate(d) if x > dt["d"]) \
                    or any(v is not None and not (0 <= v <= 100 and round(v, 2) == v) for v in ra):
                bad.append(f.name)
    if not n["stocks"] and not n["etfp"] and len(bad) == sum(1 for b in bad if b[1:] == ("沒有 ra",)):
        print("  （site/data 還沒有 ra（第 61 輪 export 前），略過）")
        return
    assert not bad, bad[:10]
    print(f"  有 ra：股票 {n['stocks']} 檔、ETF {n['etfp']} 檔；舊檔（不在這次匯出）{old} 檔")


# ─── 檔案、node 14、用詞、文件（驗收 22、23、27、28）─────────────────────
def check_files(stk=STK, html=HTML):
    v = re.search(r'stock\.js\?v=(\w+)"', html).group(1)
    return (v == hashlib.sha1(stk.encode()).hexdigest()[:8] and html.count("https://") == 2
            and all(f"{n}?v={h}" in html and hashlib.sha1((ROOT / "site" / n).read_bytes()).hexdigest()[:8] == h
                    for n, h in (("app.js", "a272989f"), ("app.css", "089b4d6a"), ("tools.js", "fa7b3e1a"), ("help.js", "ae8dd6fa"), ("compare.js", "cb27dc20"))))


README_CMD = "python3 tests/test_iter61.py                     # 第 61 輪測試（當沖比率 ra、籌碼分頁當沖圖跟圖表區間）"
README_LINE = ("- 第 61 輪當沖比率走勢：匯出時個股與 ETF 檔的 `dt` 多一個 `ra`（與 `prices.d` 對齊的每日當沖比率 %，2 位小數；不在當沖名單、沒有成交或官方還沒公布的日子為 null），"
               "匯出改讀全期當沖資料（不新增資料表、不發外部請求、不改收集）。網站：籌碼分頁「當沖」組的近 20 日長條改成跟「圖表區間」（20／60／120 日／全部）連動的柱狀圖，"
               "十字線和其他籌碼圖同一天，圖例顯示當天比例；縱軸固定 0～100%，柱用中性色。")


def check_words(exp=EXP, stk=STK, readme=README):
    seg = [l for s in (exp, stk) for l in s.splitlines() if "第 61 輪" in l]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 61 輪當沖比率走勢", "python3 tests/test_iter61.py"))]
    seg = "\n".join(seg) + "\n" + JS_CH + JS_BC
    bad = [w for w in WORDS if w in seg.replace("借券賣出", "")]
    if any(x in JS_DT + JS_CH + JS_BC for x in NODE14) or any(x in "\n".join(l for l in stk.splitlines() if "第 61 輪" in l) for x in NODE14):
        bad.append("node14")
    if seg.count("第 61 輪") != 6 + 2:          # export 2 行、stock.js 2 行、README 2 行（JS_CH、JS_BC 各 1 次另外加進來）
        bad.append("行數")
    return bad


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    lines = README.splitlines()
    assert README_CMD in lines and lines[lines.index(README_CMD) - 1].startswith("python3 tests/test_iter60.py")
    assert README_LINE in lines and lines[lines.index(README_LINE) - 1].startswith("- 第 60 輪")
    assert "\n- 第 61 輪（2026-12-03 使用者選 F55-延伸a 當沖比率走勢，五角色）。" in ITER


# ─── 反證（02-pm.md 二之十二）─────────────────────────────────────
def test_contrast():
    ra = "R = raw.map(r => m[r.d] ?? null)"
    rows = [
        ("ra 拿掉", check_dt, EXP, PY_PREV + PY_RA, PY_PREV[:-2] + "}\n"),
        ("ra 只取最後 20 格", check_dt, EXP, '"ra": [r(i) for i in range(len(d_))]}', '"ra": [r(i) for i in range(len(d_))][-20:]}'),
        ("ra 少一格", check_dt, EXP, "range(len(d_))]}", "range(len(d_) - 1)]}"),
        ("null 補 0", check_dt, EXP, '"ra": [r(i) for i', '"ra": [r(i) or 0 for i'),
        ("ra 改 1 位小數", check_dt, EXP, '"ra": [r(i) for i in range(len(d_))]}', '"ra": [None if r(i) is None else round(r(i), 1) for i in range(len(d_))]}'),
        ("_load_dt 起點改回最新日 − 60 天", check_since, EXP, "_load_dt(cur, min(rows[0][0] for rows in prices.values()))", "_load_dt(cur, latest_date - timedelta(days=60))"),
        ("ra 放到頂層", check_export_src, EXP, '**({"dt": dts} if (dts := dt_stock(', '"ra": None, **({"dt": dts} if (dts := dt_stock('),
        ("改了 _load_dt 本體", check_export_src, EXP, "WHERE x.trade_date >= ?\n        UNION ALL", "WHERE x.trade_date > ?\n        UNION ALL"),
        ("條件拿掉 data.dt?.ra", check_chart, STK, "if (data.dt?.ra && $('#dtC'))", "if ($('#dtC') && data.dt)"),
        ("用索引取代日期對應", check_chart, STK, ra, "R = raw.map((r, k) => data.dt.ra[k] ?? null)"),
        ("柱上漲跌色", check_chart, STK, "{ time: T[i], value: v }));\n    anchors.push([dc", "{ time: T[i], value: v, color: css(v >= 50 ? '--up' : '--dn') }));\n    anchors.push([dc"),
        ("柱色改 --up", check_chart, STK, "addHistogramSeries({ color: text2,", "addHistogramSeries({ color: css('--up'),"),
        ("autoscaleInfoProvider 拿掉", check_chart, STK, "lastValueVisible: false,\n      autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) });",
         "lastValueVisible: false });"),
        ("縱軸 0～50", check_chart, STK, "maxValue: 100 }", "maxValue: 50 }"),
        ("null 補 0（前端）", check_chart, STK, "v == null ? { time: T[i] } : { time: T[i], value: v }));\n    anchors.push([dc", "({ time: T[i], value: v ?? 0 })));\n    anchors.push([dc"),
        ("圖不放進 anchors", check_chart, STK, "    anchors.push([dc, bar, R]);\n", ""),
        ("at() 拿掉", check_chart, STK, "const j = at(R, i); $('#dtCL')", "const j = i; $('#dtCL')"),
        ("圖例改 1 位小數", check_chart, STK, "fmt(R[j], 2) + '%'}</b></span>`; });\n  }", "fmt(R[j], 1) + '%'}</b></span>`; });\n  }"),
        ("「空白」說明拿掉 <= DT.d", check_html, STK, "v == null && data.prices.d[i] <= DT.d", "v == null"),
        ("DT?.ra || [] 改成 DT.ra", check_html, STK, "ra = DT?.ra || [];", "ra = DT.ra;"),
        ("圖標題改字", check_html, STK, "當沖占成交量（%，縱軸固定 0～100%）", "當沖占成交量（%，跟圖表區間）"),
        ("圖高改 48", check_html, STK, "'dtC', 90)", "'dtC', 48)"),
        ("dtBars 還留著", check_src, STK, "const cardsHTML", "const dtBars = rr => '';\nconst cardsHTML"),
        ("改了頁尾", check_src, STK, "不代表之後的走勢。官方 T 日", "不代表之後的走勢；官方 T 日"),
        ("?v= 沒更新", lambda h: check_files(STK, h), HTML, "stock.js?v=", "stock.js?v=0"),
        ("用詞（清單中的任一詞）", lambda s: check_words(EXP, s) == [], STK, "// 第 61 輪 F61-2：跟圖表區間，", f"// 第 61 輪 F61-2：{sorted(WORDS)[0]}跟圖表區間，"),
        ("用詞（PM 二之八補充詞）", lambda s: check_words(EXP, s) == [], STK, "// 第 61 輪 F61-2：跟圖表區間，", "// 第 61 輪 F61-2：隔日沖跟圖表區間，"),
        ("node 14 不支援 ??=", lambda s: check_words(EXP, s) == [], STK, "// 第 61 輪 F61-2：當沖占成交量（ra 對齊", "m.x ??= 1;  // 第 61 輪 F61-2：當沖占成交量（ra 對齊"),
    ]
    for name, check, src, old, new in rows:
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
