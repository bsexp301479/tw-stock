"""第 80 輪（不連網、不連資料庫）：今日頁類股指數走勢（F80-2）與匯出 site/data/sx.json（F80-1）。
匯出：取出 sx_hist 與 export_all 裡寫檔那一段，用假輸入（缺日、新類股、空值、合併類別、類股指數比行情晚一天）執行。
畫面：取出 app.js 的 sxCard、sxDraw、點擊處理，加上 compare.js 的算法，在 node 用假的畫面與圖表函式庫執行；預期值由本檔另外計算。
整檔雜湊只在檔案等於本輪版本時比對，之後輪次改 js、css、export.py 不會因此失敗。沒有 site/data/sx.json（套用後、匯出前）時略過實際資料。

  python3 tests/test_iter80.py
"""
import hashlib
import json
import re
import sys
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter51 as T51  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, CMP, HTML, README, ITER = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, _fn, WORDS = T56._grab, T56._node, T52._mut, T51._fn, T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode()).hexdigest()[:8]
VER = {"app.js": ("882bd4e9", "6f3d79d9"), "export.py": ("e6a4adbc", "a430983d")}        # 改前、本輪

# ─── 逐字（02-pm.md 二之一）───────────────────────────────────────────────
HIST = '''def sx_hist(days, sxp, idx, sx) -> dict:
    """
    第 80 輪 F80-1：site/data/sx.json = {d: 交易日（到 sx 的資料日為止）, TAIEX: 對齊的加權指數收盤, s: {類股顯示名: 對齊的收盤}}；今日頁類股走勢，點了才載入。
    類股 = sx["r"] 的類股（名稱、順序相同，所以合併類別不列）；那天沒有值為 None（不拿前後日子補），新類股前面為 None。
    """
    D = [d for d in days if str(d) <= sx["d"]]
    at = [{nm: c for nm, c, _ in sxp.get(d, ())} for d in D]
    return {"d": [str(d) for d in D], "TAIEX": [_f(idx.get(d)) for d in D], "s": {r[0]: [_f(a.get(r[0] + "類指數")) for a in at] for r in sx["r"]}}


'''
WRITE = '        _write(SITE_DATA_DIR / "sx.json", sx_hist(p_days, sxp, idx_close["TWSE"], sx))   # 第 80 輪 F80-1：類股指數歷史（今日頁點類股才載入）\n'
CLK = """  $('#view .sx tbody')?.addEventListener('click', e => { const n = e.target.closest('tr[data-sx]')?.dataset.sx;   // 第 80 輪 F80-2：點類股展開／收合走勢
    if (n) { App.sxSel = App.sxSel === n ? null : n; renderToday(); } });
  sxDraw();
"""
HINT = '    <div class="muted small">點一列看走勢，再點一次收起</div>\n'
BOX = '<tr class="bl-x"><td colspan="5" style="cursor:auto"><div id="sxBox" style="position:sticky;left:0;width:100cqw"></div></td></tr>'
R_CARD = [(HINT, ""), ('<div class="tbl-wrap" style="container-type:inline-size"><table class="tbl"><thead><tr><th>類股</th>', '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>類股</th>'),
          ('<tbody style="cursor:pointer">${list.map', "<tbody>${list.map"), ('`<tr data-sx="${r[0]}">', "`<tr>"), ("</tr>${App.sxSel === r[0] ? '" + BOX + "' : ''}${cut && i === 4 ? gap : ''}`).join('')", "</tr>${cut && i === 4 ? gap : ''}`).join('')")]
T_LOAD, T_NONE = "載入中…", "走勢資料還沒有這一天的類股指數，請重新整理或重新匯出資料"
T_GAP, T_FOOT, T_NEW = "{} 沒有這個類股的指數，請換一個期間", "{} 收盤 = 0%{}；實線 = {}，虛線 = 加權指數，都不含股息", "（本站從這天才有這個類股的指數）"
README_T = "python3 tests/test_iter80.py                     # 第 80 輪測試（今日頁類股指數走勢、sx.json）"
README_R = ("- 第 80 輪類股指數走勢：今日頁「法人資金」分頁的類股指數表，點一列就在下面展開走勢（再點一次收起），實線是該類股、虛線是加權指數，兩條線起點都是 0%，"
            "可切 60 日（預設）、120 日、今年以來、52 週，都是不含股息的價格指數；起點、持平與四捨五入用比較頁的同一組函式。匯出時多一個檔 `site/data/sx.json` = `{d: 交易日, TAIEX: 加權指數收盤, s: {類股: 收盤}}`，"
            "三種陣列等長，類股名稱與順序同 `latest.json` 的 `sx`，某天沒有值存 null、不拿前後日子補；網頁點了類股才載入。起點那天沒有值時不畫圖，請使用者換期間；"
            "新類股從第一個有值的日子起算。資料取自既有的 `twse_index`，不新增或修改資料表、不發外部請求、不改收集與 check。")
ITER_H = "- 第 80 輪（2026-12-14 自動模式照傾向選 F51-延伸f 今日頁類股指數走勢，五角色）。"


def _was(app):
    """改前的 app.js：拿掉 sxDraw（含前面兩行註解）、點擊那 3 行，表格換回原樣。"""
    f = _grab(app, "sxDraw") + "\n\n"
    i = app.index("// 第 80 輪 F80-2：類股走勢")
    j = app.index(f, i)
    assert app[i:j].count("\n") == 2 and app[i:j].count("\n//") == 1
    app = app[:i] + app[j + len(f):]
    for new, old in [(CLK, "")] + R_CARD:
        assert app.count(new) == 1, new
        app = app.replace(new, old)
    return app


def check_src(app=APP, exp=EXP):
    """驗收 1、27：程式逐字、位置，其他地方沒有改（改前整檔雜湊只在檔案等於本輪版本時比對）。"""
    was, old = _was(app), exp.replace(HIST, "").replace(WRITE, "")
    i = app.index(CLK)
    return (exp.count(HIST) == exp.count(WRITE) == 1 and "\n\n\n" + HIST + "def _load_twse_index(cur):" in exp and exp.count("sx_hist(") == 2
            and re.search(r'\n    if sx:\n        latest\["sx"\] = sx [^\n]*\n' + re.escape(WRITE) + r"    if latest_date in ixr_close:\n", exp) is not None
            and app[:i].endswith("App.sxSort = { k, d: o.k === k ? -o.d : -1 }; renderToday(); }));\n") and app[i + len(CLK):].startswith("  $('#alMore')")
            and app.index(CLK) < app.index("function sxCard(") < app.index("async function sxDraw(") and "第 80 輪" not in was and "sxSel" not in was
            and not any(w in _grab(app, "sxDraw") + CLK for w in T61.NODE14)
            and (SHA(APP) != VER["app.js"][1] or SHA(was) == VER["app.js"][0]) and (SHA(EXP) != VER["export.py"][1] or SHA(old) == VER["export.py"][0]))


# ─── 假輸入：300 個平日，到 2026-12-11 ─────────────────────────────────────────
LAST = date(2026, 12, 11)
DAYS = [d for d in (LAST - timedelta(n) for n in range(419, -1, -1)) if d.weekday() < 5]
N = len(DAYS)
TAI = {d: Decimal(28000 + i * 37 % 4001) + Decimal("0.53") for i, d in enumerate(DAYS)}
GAP, MID, LATE = DAYS[N - 61], DAYS[N - 8], DAYS[N - 31]      # 60 日的起點；60 日中間；新類股第一天
IND = {"水泥", "食品", "光電", "航運", "觀光餐旅", "電腦及週邊"}


def _sxp():
    out = {}
    for i, d in enumerate(DAYS):
        v = lambda k: Decimal(100 + (i * k) % 53) + Decimal("0.07")
        names = [("電子工業", 3, True), ("水泥", 7, True), ("食品", 11, d != MID), ("光電", 13, d >= LATE), ("航運", 17, d != GAP), ("機電", 5, True), ("觀光餐旅", 19, d == LAST), ("電腦及週邊設備", 23, True), ("未定名", 29, True)]
        out[d] = [(n + "類指數", v(k), Decimal("0.5")) for n, k, ok in names if ok]
    return out


SXP = _sxp()
SX = export.sx_export(SXP, DAYS, LAST, IND)[0]
NAMES = ["水泥", "食品", "光電", "航運", "觀光餐旅", "電腦及週邊設備"]


def check_hist(src=EXP):
    """驗收 2～5、7；空值、沒有資料也不出錯。"""
    f = _fn(export, src, "sx_hist")
    h = f(DAYS, SXP, TAI, SX)
    raw = {d: {n: float(c) for n, c, _ in v} for d, v in SXP.items()}
    want = {n: [raw[d].get(n + "類指數") for d in DAYS] for n in NAMES}
    assert list(h) == ["d", "TAIEX", "s"] and list(h["s"]) == NAMES == [r[0] for r in SX["r"]] and h["s"] == want
    assert {n: v.count(None) for n, v in h["s"].items()} == {"水泥": 0, "食品": 1, "光電": N - 31, "航運": 1, "觀光餐旅": N - 1, "電腦及週邊設備": 0}
    assert h["d"] == [str(d) for d in DAYS] and [v[-1] for v in h["s"].values()] == [r[1] for r in SX["r"]] and h["TAIEX"] == export.ix_export(DAYS, TAI)["TAIEX"]
    assert all(v is None or (type(v) is float and v == round(v, 2)) for a in (h["TAIEX"], *h["s"].values()) for v in a)
    # 類股指數比行情晚一天：停在前一天；那天整天沒有類股、沒有加權指數
    late = {d: v for d, v in SXP.items() if d not in (LAST, MID)}
    sx, g = export.sx_export(late, DAYS, LAST, IND)[0], None
    g = f(DAYS, late, {d: c for d, c in TAI.items() if d != GAP}, sx)
    assert g["d"] == h["d"][:-1] and g["d"][-1] == sx["d"] == str(DAYS[-2]) and g["TAIEX"] == [None if d == GAP else float(TAI[d]) for d in DAYS[:-1]]
    k = DAYS.index(MID)
    assert "觀光餐旅" not in g["s"] and all(len(v) == N - 1 and v[k] is None and v[k - 1] == want[n][k - 1] and v[k + 1] == want[n][k + 1] for n, v in g["s"].items())
    # 官方名稱全部對不到、完全沒有加權指數、類股日期不在交易日內：都是合法的檔
    assert f(DAYS, SXP, {}, {"d": str(LAST), "r": []}) == {"d": h["d"], "TAIEX": [None] * N, "s": {}}
    assert f(DAYS[:-1], SXP, TAI, SX)["d"][-1] == str(DAYS[-2]) and f([], SXP, TAI, SX) == {"d": [], "TAIEX": [], "s": {n: [] for n in NAMES}}
    return True


def check_write(src=EXP):
    """驗收 6、7：執行 export_all 寫檔那一段。沒有類股資料時不寫、不出錯，原本的檔不動；寫到一半失敗時不留下半個檔。"""
    i = src.index("    sx, sx_off, sx_site = sx_export(")
    code = "\n".join(l[4:] for l in src[i:src.index("    if latest_date in ixr_close:", i)].splitlines())
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "sx.json"

        def run(sxp, **kw):
            ns = {**vars(export), "sx_hist": _fn(export, src, "sx_hist"), "SITE_DATA_DIR": Path(t), "sxp": sxp, "p_days": DAYS, "latest_date": LAST, "latest": {}, "idx_close": {"TWSE": TAI, "TPEx": {}},
                  "stocks": {str(j): {"industry": n, "market": "TWSE"} for j, n in enumerate(IND)} | {"x": {"industry": "其他", "market": "TPEx"}}, **kw}
            exec(code, ns)
            return ns["latest"]
        assert run({}) == {} and list(Path(t).iterdir()) == []
        lat = run(SXP)
        assert lat == {"sx": SX} and [x.name for x in Path(t).iterdir()] == ["sx.json"]
        txt = p.read_text(encoding="utf-8")
        assert txt.startswith('{"d":["2025-') and not re.search(r'\s|"\d+\.\d', txt) and "水泥" in txt and json.loads(txt) == export.sx_hist(DAYS, SXP, TAI, SX)
        assert run({}) == {} and p.read_text(encoding="utf-8") == txt
        try:
            export._write(p, {"a": [1] * 9, "b": object()})           # 內容轉不成 JSON：既有 _write 的行為
            return False
        except TypeError:
            assert p.read_text(encoding="utf-8") == txt and [x.name for x in Path(t).iterdir()] == ["sx.json"]
    return True


# ─── 畫面（驗收 8～24）───────────────────────────────────────────────────
PAGE_JS = r"""
let charts = [], box = null, html = '', click = null, seg = null, mode = 'ok', made = 0, gone = 0, last = null, urls = [], ls = [], App;
const css = n => n, localStore = (...a) => { ls.push(a); }, localStorage = { setItem: (...a) => ls.push(a) }, window = { renderCompare: 1 };
const getJSON = async u => { urls.push(u); await null; if (mode !== 'ok') throw new Error('404'); return JSON.parse(JSON.stringify(DATA)); };
const onSeg = (id, f) => { if (!box.innerHTML.includes(`id="${id}"`)) throw new Error(id); seg = f; };
const $ = s => s === '#sxBox' ? box : s === '#view .sx tbody' ? (html ? { addEventListener: (t, f) => { click = f; } } : null)
  : s === '#sxL' && box.innerHTML.includes('id="sxL"') ? (box.L = box.L || { innerHTML: '' }) : s === '#sxC' && box.innerHTML.includes('id="sxC"') ? { c: 1 } : null;
const LIB = { createChart: (el, o) => { made++; const c = last = { el, o, s: [], fit: 0, addLineSeries: so => { const x = { o: so }; c.s.push(x); return { setData: d => { x.d = d; } }; }, timeScale: () => ({ fitContent: () => { c.fit++; } }),
  subscribeCrosshairMove: f => { c.move = f; }, remove: () => { gone++; } }; return c; } };
const tick = () => new Promise(r => setImmediate(r));
function renderToday() { if (box) box.isConnected = false; html = sxCard(App.latest); box = html.includes('id="sxBox"') ? { innerHTML: '', isConnected: true } : null;
@CLK@}
const at = (sel, n) => ({ target: { closest: s => s === sel ? { dataset: { sx: n } } : null } });      // 點到某一列；sel 對不到時表示點在表頭、展開區
const hit = async n => { click(at('tr[data-sx]', n)); await tick(); }, open = async (n, k) => { App.sxSel = n; if (k) App.sxK = k; renderToday(); await tick(); };
const reset = (o) => { box = null; html = ''; click = seg = last = null; mode = 'ok'; charts = []; made = gone = 0; urls = []; ls = []; window.LightweightCharts = LIB; App = Object.assign({ latest: { date: SX.d, sx: SX } }, o); };
const snap = () => ({ h: box && box.innerHTML, l: box && box.L ? box.L.innerHTML : null, live: charts.length, made, gone, urls: urls.length, sel: App.sxSel || null, H: !!App.sxH, ls: ls.length });
"""


def _js(app, latest, data):
    a = app.index("  $('#view .sx tbody')")
    seg = app[a:app.index("  $('#alMore')", a)]
    return "\n".join([_grab(app, n) for n in ("fmt", "sgn", "cls", "md", "noteHTML", "segHTML", "sxCard", "sxDraw")] + [_grab(STK, "disposeKCharts")]
                     + [_grab(CMP, n) for n in ("CMP_MAX", "cmpBase", "cmpAt", "cmpStats", "cmpLine", "cmpCalc", "cmpR", "pc")]
                     + [f"const SX = {json.dumps(latest, ensure_ascii=False)}, DATA = {json.dumps(data, ensure_ascii=False)};", PAGE_JS.replace("@CLK@", seg)])


HIS = export.sx_hist(DAYS, SXP, TAI, SX)
TXT = lambda h: re.sub(r"<[^>]*>", "", h)
SL = lambda d: str(d).replace("-", "/")
PC = lambda v: f"{'+' if round(v, 2) > 0 else ''}{round(v, 2):,.2f}"
BTN = "60 日120 日今年以來52 週"


def _base(D, k):
    """期間起點（另外寫，不用 compare.js）：N 日、前一年最後一個交易日、一年前那天（含）以前最後一個交易日。"""
    return D[-1 - int(k)] if k.isdigit() else max((x for x in D if (x[:4] < D[-1][:4] if k == "y" else x <= str(date.fromisoformat(D[-1]) - timedelta(365)))), default=D[0])


def _line(D, vals, b):
    """起點 = 0% 的累計漲跌；沒有值時沿用前一個。"""
    i, out = D.index(b), []
    v0 = v = vals[i]
    for x in vals[i:]:
        v = v if x is None else x
        out.append((v / v0 - 1) * 100)
    return out


def check_card(app=APP):
    """驗收 8～10、12：沒有選時去掉新增的標記後和改前相同；選中的類股下面正好多一列。"""
    js = "\n".join(_grab(app, n) for n in ("fmt", "sgn", "cls", "md", "noteHTML", "sxCard")) + "\nconst WAS = (() => { " + _grab(_was(APP), "sxCard") + f"\nreturn sxCard; }})(), SX = {json.dumps(SX, ensure_ascii=False)};" + r"""
const R12 = Object.assign({}, SX, { r: SX.r.concat(SX.r.map(r => ['新' + r[0]].concat(r.slice(1)))) }); let App = {};
const run = (o, sx) => { App = o; const L = { date: SX.d, sx }; return [sxCard(L), WAS(L)]; };
console.log(JSON.stringify({ s: [[{}, SX], [{}, R12], [{ sxAll: true }, R12], [{ sxSort: { k: 'r20', d: 1 } }, R12], [{}, undefined]].map(a => run(...a)), b: run({ sxSel: '食品', sxAll: true }, R12),
  top: R12.r.map(r => r[0]).filter(n => !run({}, R12)[0].includes(`data-sx="${n}"`)).map(n => run({ sxSel: n }, R12)[0]) }));"""
    o = _node(js)
    if o in (None, "ERR"):
        return o is None
    strip = lambda h: re.sub(r' data-sx="[^"]*"', "", h.replace(HINT, "").replace(' style="container-type:inline-size"', "").replace('<tbody style="cursor:pointer">', "<tbody>"))
    for n, w in o["s"]:
        assert strip(n) == w
        names = re.findall(r'<tr data-sx="([^"]*)"><td class="nm"><b>([^<]*)</b>', n)
        assert all(a == b for a, b in names) and len(names) == n.count("<tr") - n.count("sx-gap") - (1 if n else 0) and n.count("</div>\n" + HINT + '    <div class="tbl-wrap" style=') == (1 if n else 0)
    assert o["s"][4] == ["", ""] and len(re.findall("data-sx", o["s"][1][0])) == 10
    h = o["b"][0]
    assert h.count(BOX) == 1 and strip(h.replace(BOX, "")) == o["b"][1] and re.search(r'<tr data-sx="食品">(?:(?!</tr>).)*</tr>' + re.escape(BOX), h) and len(o["top"]) == 2 and not any('id="sxBox"' in x for x in o["top"])
    return True


def check_draw(app=APP):
    """驗收 11～24：載入、點擊、兩條線、圖例、邊界情況。"""
    o = _node(_js(app, SX, HIS) + r"""
(async () => { const out = {};
  reset(); renderToday(); await tick(); out.idle = snap();
  await hit('水泥'); out.one = snap(); out.o = last.o; out.s = last.s.map(x => [x.o, x.d]); out.fit = [last.fit, last.el]; out.f = last.s[0].o.priceFormat.formatter(-1.5);
  out.tick = [['2026-01-05', 0], ['2026-01-05', 1], ['2026-01-05', 2]].map(a => last.o.timeScale.tickMarkFormatter(...a)); out.tf = last.o.localization.timeFormatter('2026-01-05');
  const mv = p => { last.move(p); return box.L.innerHTML; }; out.mv = [mv({ logical: 3.4, time: 'x' }), mv({ logical: null, time: undefined }), mv({ logical: -2, time: 'x' }), mv({ logical: 999, time: 'x' })];
  click(at('table', 'x')); await tick(); out.in = snap();
  seg('y'); await tick(); out.y = snap(); await hit('食品'); out.other = snap(); await hit('食品'); out.off = snap();
  for (const k of ['60', '120', 'y', 'w', '20']) { await open('電腦及週邊設備', k); out['k' + k] = [box.L.innerHTML, box.innerHTML, last.s.map(x => x.d)]; }
  await open('航運', '60'); out.gap = snap(); await open('航運', '120'); out.gap2 = snap();
  await open('食品', '60'); const j = last.s[1].d.length - 8; last.move({ logical: j, time: 'x' }); out.mid = [box.L.innerHTML, last.s[1].d[j].value, last.s[1].d[j - 1].value, last.s[1].d[j].time];
  await open('光電', '60'); out.late = [snap(), last.s.map(x => x.d)]; await open('光電', '20'); out.late2 = snap(); await open('觀光餐旅', '60'); out.only = [snap(), last.s.map(x => x.d.length)];
  App.sxSel = null; renderToday(); await tick(); out.end = snap();
  reset(); renderToday(); mode = 'x'; click(at('tr[data-sx]', '水泥')); out.load = box.innerHTML; await tick(); out.e404 = snap(); await hit('水泥'); mode = 'ok'; await hit('水泥'); out.back = snap();
  reset({ latest: { date: SX.d, sx: Object.assign({}, SX, { d: '2026-12-10' }) } }); await open('水泥'); out.day = snap(); reset({ sxH: Object.assign({}, DATA, { s: {} }) }); await open('水泥'); out.none = snap();
  reset(); renderToday(); for (const n of ['水泥', '食品', '食品', '光電', '水泥']) click(at('tr[data-sx]', n)); await tick(); await tick(); out.quick = snap();
  reset(); renderToday(); click(at('tr[data-sx]', '水泥')); const B = box; box.isConnected = false; box = null; html = ''; await tick(); out.leave = [B.innerHTML, made, charts.length];
  reset(); window.LightweightCharts = undefined; await open('水泥'); out.nolib = snap();
  reset({ latest: { date: SX.d } }); App.sxSel = '水泥'; renderToday(); await tick(); out.nosx = [html, urls.length, made];
  console.log(JSON.stringify(out)); })().catch(() => console.log('"ERR"'));""")
    if o in (None, "ERR"):
        return o is None
    D = HIS["d"]
    leg = lambda n, k, i=-1, dash=False: (lambda b: f"{SL(D[i])}{n} {'--' if dash else PC(_line(D, HIS['s'][n], b)[i]) + '%'}加權 {PC(_line(D, HIS['TAIEX'], b)[i])}%")(_base(D, k))
    foot = lambda n, b, new="": T_FOOT.format(SL(b), new, n)
    st = lambda s, *keys: [s[k] for k in keys]
    assert o["idle"] == {"h": None, "l": None, "live": 0, "made": 0, "gone": 0, "urls": 0, "sel": None, "H": False, "ls": 0}
    a = o["one"]
    assert TXT(a["h"]) == BTN + "\n    " + foot("水泥", D[-61]) and TXT(a["l"]) == leg("水泥", "60") and st(a, "live", "made", "urls", "sel") == [1, 1, 1, "水泥"]
    assert re.findall(r'data-v="(\w+)" class="(\w*)"', a["h"]) == [("60", "on"), ("120", ""), ("y", ""), ("w", "")] and 'class="cmp-dot" style="background:var(--cmp1)"' in a["l"] and 'class="cmp-dot cmp-ix"' in a["l"]
    want = [(1, 2, "--text2", _line(D, HIS["TAIEX"], D[-61])), (2, 0, "--cmp1", _line(D, HIS["s"]["水泥"], D[-61]))]      # 加權先畫（虛線），類股後畫（實線）
    for (so, data), (w, ls, color, v) in zip(o["s"], want):
        assert (so["lineWidth"], so["lineStyle"], so["color"]) == (w, ls, color) and data[0]["value"] == 0 and [x["time"] for x in data] == D[-61:]
        assert all(abs(x["value"] - y) < 1e-9 for x, y in zip(data, v))
    assert len(o["s"]) == 2 and o["fit"] == [1, {"c": 1}] and o["f"] == "-1.50%" and o["tick"] == ["2026", "1月", "1/5"] and o["tf"] == "2026/01/05"
    assert o["o"]["handleScroll"] is False and o["o"]["handleScale"] is False and o["o"]["autoSize"] is True
    assert [TXT(x) for x in o["mv"]] == [leg("水泥", "60", -58)] + [leg("水泥", "60")] * 3
    assert o["in"] == {**a, "l": o["in"]["l"]} and o["y"]["urls"] == o["other"]["urls"] == 1 and TXT(o["y"]["l"]) == leg("水泥", "y") and TXT(o["other"]["l"]) == leg("食品", "y")      # 換類股沿用期間
    assert st(o["other"], "live", "sel") == [1, "食品"] and st(o["off"], "h", "live", "sel", "urls") == [None, 0, None, 1] and o["off"]["made"] == o["off"]["gone"] == 3
    for k in ("60", "120", "y", "w", "20"):
        l, h, d = o["k" + k]
        assert TXT(l) == leg("電腦及週邊設備", k) and foot("電腦及週邊設備", _base(D, k)) in TXT(h) and [x[0]["time"] for x in d] == [_base(D, k)] * 2, k
    r = next(r for r in SX["r"] if r[0] == "電腦及週邊設備")
    assert f"電腦及週邊設備 {'+' if r[5] > 0 else ''}{r[5]:.2f}%" in TXT(o["k20"][0])                                  # 換成 20 日 = 表格的 20 日
    assert TXT(o["gap"]["h"]) == BTN + T_GAP.format(SL(GAP)) and st(o["gap"], "live", "l") == [0, None] and TXT(o["gap2"]["l"]) == leg("航運", "120") and o["gap2"]["live"] == 1
    assert TXT(o["mid"][0]) == leg("食品", "60", -8, True) and o["mid"][1] == o["mid"][2] and o["mid"][3] == str(MID)
    n, (ix, sec) = o["late"]
    assert TXT(n["h"]).endswith(foot("光電", LATE, T_NEW)) and ix[0] == sec[0] == {"time": str(LATE), "value": 0} and len(ix) == len(sec) == 31
    assert TXT(n["l"]).endswith(f"加權 {PC(_line(D, HIS['TAIEX'], str(LATE))[-1])}%") and T_NEW not in o["late2"]["h"] and TXT(o["late2"]["l"]) == leg("光電", "20")
    assert TXT(o["only"][0]["l"]) == f"{SL(LAST)}觀光餐旅 0.00%加權 0.00%" and T_NEW in o["only"][0]["h"] and o["only"][1] == [1, 1]
    assert st(o["end"], "live", "ls", "urls") == [0, 0, 1] and o["end"]["made"] == o["end"]["gone"] and TXT(o["load"]) == T_LOAD
    for k, u in (("e404", 1), ("day", 1), ("none", 0)):
        assert TXT(o[k]["h"]) == T_NONE and st(o[k], "live", "made", "H", "urls") == [0, 0, False, u], k
    assert st(o["back"], "live", "urls", "H") == [1, 2, True] and o["back"]["h"] == a["h"] and o["back"]["l"] == a["l"]
    assert st(o["quick"], "live", "made", "sel") == [1, 1, "水泥"] and o["quick"]["h"] == a["h"] and TXT(o["leave"][0]) == T_LOAD and o["leave"][1:] == [0, 0]
    assert o["nolib"]["h"] == a["h"] and o["nolib"]["l"] == a["l"] and o["nolib"]["live"] == 0 and o["nosx"] == ["", 0, 0]
    return True


def test_source():
    assert check_src()


def test_export():
    assert check_hist()
    assert check_write()


def test_page():
    assert check_card()
    assert check_draw()


# ─── ?v=、文件、用詞（驗收 25、26、35）──────────────────────────────────────
def check_files(html=HTML):
    v = {f: SHA(SRC(f"site/{f}")) for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")}
    return all(f"{f}?v={h}" in html for f, h in v.items()) and html.count("?v=") == 6 and html.count("https://") == 2 and f"app.js?v={VER['app.js'][0]}" not in html


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: next(i for i, l in enumerate(ls) if l.startswith(p))
    return (rl[at(rl, "python3 tests/test_iter79.py") + 1] == README_T and rl[at(rl, "- 第 79 輪網站小項：") + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1
            and il[at(il, "- 第 79 輪（") + 1].startswith(ITER_H) and sum(l.startswith("- 第 80 輪") for l in il) == 1)


def check_words(txt=None):
    s = txt or "\n".join([HIST, WRITE, CLK, HINT, BOX, _grab(APP, "sxDraw")] + [l for l in APP.splitlines() if "第 80 輪" in l or l.startswith("// 圖表放在 stock.js 的 charts（換頁、重畫時")]
                         + [l for f in (README, ITER) for l in f.splitlines() if l.startswith(("- 第 80 輪", "python3 tests/test_iter80.py"))] + [SRC("tests/test_iter80.py").split("# ─── 反證")[0]])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == []


# ─── 實際資料（驗收 31：只檢查規則，不寫死天數、類股數、大小）──────────────────────────────
def test_data():
    P = ROOT / "site" / "data"
    if not all((P / f).exists() for f in ("sx.json", "latest.json", "ix.json")):
        print("  （沒有 site/data/sx.json，略過實際資料；匯出後再跑一次）")
        return
    txt = (P / "sx.json").read_text(encoding="utf-8")
    H, L, ix = json.loads(txt), json.loads((P / "latest.json").read_text(encoding="utf-8")).get("sx"), json.loads((P / "ix.json").read_text(encoding="utf-8"))
    if not L:
        print("  （latest.json 沒有類股指數，略過實際資料）")
        return
    D, n = H["d"], len(H["d"])
    assert list(H) == ["d", "TAIEX", "s"] and not re.search(r"\s", txt) and D == sorted(set(D)) == [d for d in ix["d"] if d <= L["d"]] and D[-1] == L["d"]
    assert H["TAIEX"] == ix["TAIEX"][:n] and list(H["s"]) == [r[0] for r in L["r"]] and not {x[:-3] for x in export.SX_SKIP} & set(H["s"])
    for r in L["r"]:
        v = H["s"][r[0]]
        assert len(v) == n and v[-1] == r[1] and all(x is None or (not isinstance(x, str) and x > 0 and x == round(x, 2)) for x in v), r[0]
        for k, q in ((5, 4), (20, 5)):                                    # 重算 5 日、20 日 = 表格（收盤只有兩位小數，容許差 0.01）
            b = v[-1 - k] if n > k else None
            assert (b is None) == (r[q] is None) and (b is None or abs((v[-1] / b - 1) * 100 - r[q]) < 0.0151), (r[0], k)
    o = _node(_js(APP, L, H) + "(async () => { const out = []; reset({ sxAll: true }); for (const n of Object.keys(DATA.s)) for (const k of ['60', '120', 'y', 'w']) { await open(n, k); out.push([n, k, box.L ? box.L.innerHTML : null, box.innerHTML, charts.length]); }"
              " console.log(JSON.stringify(out)); })().catch(() => console.log('\"ERR\"'));")
    if o is None:
        return
    assert o != "ERR" and len(o) == 4 * len(H["s"])
    skip = 0
    for name, k, leg, h, live in o:
        v, b = H["s"][name], _base(D, k) if not k.isdigit() or n > int(k) else D[0]
        first = next(d for d, x in zip(D, v) if x is not None)
        if v[D.index(b)] is None and first < b:
            assert T_GAP.format(SL(b)) in h and live == 0, (name, k)
            skip += 1
            continue
        b = max(b, first)
        assert live == 1 and f"{SL(b)} 收盤 = 0%" in h and TXT(leg) == f"{SL(D[-1])}{name} {PC(_line(D, v, b)[-1])}%加權 {PC(_line(D, H['TAIEX'], b)[-1])}%", (name, k)
    print(f"  sx.json：{n} 天 × {len(H['s'])} 類，{D[0]}～{D[-1]}，空值 {sum(x is None for v in H['s'].values() for x in v)} 格；4 個期間的漲跌重算相同，起點沒有值而不畫的 {skip} 組")


# ─── 反證：原始碼改壞，對應的檢查要失敗（都不靠版號）─────────────────────────────────
def test_contrast():
    F80 = '_f(a.get(r[0] + "類指數")) for a in at'
    rows = [
        ("缺值沿用前一天", check_hist, EXP, F80, '_f(next((a[r[0] + "類指數"] for a in at[i::-1] if r[0] + "類指數" in a), None)) for i in range(len(at))'),
        ("缺值寫 0", check_hist, EXP, F80, '_f(a.get(r[0] + "類指數", 0)) for a in at'),
        ("合併類別也輸出", check_hist, EXP, 'for a in at] for r in sx["r"]}}', 'for a in at] for r in [["電子工業"]] + sx["r"]}}'),
        ("日期輸出到資料日", check_hist, EXP, 'D = [d for d in days if str(d) <= sx["d"]]', "D = list(days)"),
        ("名稱帶類指數", check_hist, EXP, '"s": {r[0]: [_f(a.get', '"s": {r[0] + "類指數": [_f(a.get'),
        ("TAIEX 沒有對齊", check_hist, EXP, '"TAIEX": [_f(idx.get(d)) for d in D], "s"', '"TAIEX": [_f(c) for c in idx.values()], "s"'),
        ("沒有加權指數就出錯", check_hist, EXP, '_f(idx.get(d)) for d in D], "s"', '_f(idx[d]) for d in D], "s"'),
        ("收盤是字串", check_hist, EXP, F80, 'str(a.get(r[0] + "類指數")) for a in at'),
        ("那天沒有類股就出錯", check_hist, EXP, "in sxp.get(d, ())} for d in D]", "in sxp[d]} for d in D]"),
        ("寫檔在 if sx: 外面", check_write, EXP, WRITE, WRITE[4:]),
        ("沒有寫檔", check_write, EXP, WRITE, ""),
        ("檔名寫錯", check_write, EXP, '"sx.json"', '"sxh.json"'),
        ("用櫃買指數", check_write, EXP, 'sx_hist(p_days, sxp, idx_close["TWSE"], sx)', 'sx_hist(p_days, sxp, idx_close["TPEx"], sx)'),
        ("函式多改一處", lambda s: check_src(APP, s), EXP, HIST, HIST.replace("不拿前後日子補", "不補")),
        ("少 data-sx", check_card, APP, '<tr data-sx="${r[0]}">', "<tr>"),
        ("提示行放到表格下面", check_card, APP, HINT, ""),
        ("展開列放到上面", check_card, APP, "App.sxSel === r[0] ? '<tr", "App.sxSel !== r[0] ? '<tr"),
        ("100cqw 改成 100%", check_card, APP, "width:100cqw", "width:100%"),
        ("沒有 position:sticky", check_card, APP, "position:sticky;left:0;", ""),
        ("沒有 container-type", check_card, APP, ' style="container-type:inline-size"><table class="tbl"><thead><tr><th>類股</th>', '><table class="tbl"><thead><tr><th>類股</th>'),
        ("表格少一欄", check_card, APP, "${th('r20', '20 日')}</tr>", "</tr>"),
        ("一開頁就抓檔", check_draw, APP, "  if (!box) return;\n  box.innerHTML = '<div class=\"muted small\">載入中", "  if (!box) { getJSON('data/sx.json'); return; }\n  box.innerHTML = '<div class=\"muted small\">載入中"),
        ("404 沒有處理", check_draw, APP, "await getJSON('data/sx.json').catch(() => null)", "await getJSON('data/sx.json')"),
        ("不比對最後一天", check_draw, APP, "!v || H.d[H.d.length - 1] !== App.latest.sx.d", "!v"),
        ("失敗後不清 sxH", check_draw, APP, "{ App.sxH = null; box.innerHTML", "{ box.innerHTML"),
        ("每次都重抓", check_draw, APP, "App.sxH || (App.sxH = await getJSON('data/sx.json').catch(() => null))", "await getJSON('data/sx.json').catch(() => null)"),
        ("沒有 box.isConnected", check_draw, APP, "  if (!box.isConnected) return;", ""),
        ("起點缺值仍然畫", check_draw, APP, "v[H.d.indexOf(X.b)] == null;", "false;"),
        ("起點缺值沒有期間按鈕", check_draw, APP, "box.innerHTML = `${segHTML('sxSeg', CMP_KEYS.slice(1), k)}${gap ?", "box.innerHTML = `${gap ? '' : segHTML('sxSeg', CMP_KEYS.slice(1), k)}${gap ?"),
        ("新類股沒寫括號那句", check_draw, APP, "X.late.length ? '（本站從這天才有這個類股的指數）' : ''", "''"),
        ("中間缺值寫數字", check_draw, APP, "L[0][i][2] ? '--' : pc(L[0][i][1]) + '%'", "pc(L[0][i][1]) + '%'"),
        ("兩條線對調", check_draw, APP, "L = [X.rows[0].line, X.ix.line]", "L = [X.ix.line, X.rows[0].line]"),
        ("實線虛線對調", check_draw, APP, "[[1, '--text2', 2, 1], [0, '--cmp1', 0, 2]]", "[[1, '--text2', 0, 1], [0, '--cmp1', 2, 2]]"),
        ("類股先畫", check_draw, APP, "[[1, '--text2', 2, 1], [0, '--cmp1', 0, 2]]", "[[0, '--cmp1', 0, 2], [1, '--text2', 2, 1]]"),
        ("預設 120 日", check_draw, APP, "App.sxK || '60'", "App.sxK || '120'"),
        ("多出 20 日", check_draw, APP, "CMP_KEYS.slice(1)", "CMP_KEYS"),
        ("寫進 localStorage", check_draw, APP, "App.sxK = x; sxDraw();", "App.sxK = x; localStore('sxK', null, x); sxDraw();"),
        ("不放進 charts", check_draw, APP, "  charts = [c];\n  c.timeScale().fitContent();\n  c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time",
         "  c.timeScale().fitContent();\n  c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time"),
        ("不釋放舊圖", check_draw, APP, "async function sxDraw() {\n  disposeKCharts();\n", "async function sxDraw() {\n"),
        ("點展開區會收起", check_draw, APP, "closest('tr[data-sx]')?.dataset.sx;", "closest('tr[data-sx]')?.dataset.sx || App.sxSel;"),
        ("再點不收起", check_draw, APP, "App.sxSel = App.sxSel === n ? null : n;", "App.sxSel = n;"),
        ("圖例不用 pc", check_draw, APP, "pc(L[1][i][1])", "L[1][i][1]"),
        ("沒有函式庫就不寫圖例", check_draw, APP, "  show(T - 1);\n  if (!LC) return;\n", "  if (!LC) return;\n  show(T - 1);\n"),
        ("離開圖後停在原處", check_draw, APP, "i >= 0 && i < T ? i : T - 1); });", "i >= 0 && i < T ? i : 0); });"),
        *[(f"改字：{new}", check_draw, APP, old, new) for old, new in (("載入中…</div>';\n  const H", "載入中</div>';\n  const H"), ("走勢資料還沒有這一天的類股指數", "走勢資料還沒有這一天"), ("請換一個期間", "請換期間"),
                                                                    ("都不含股息</div>`}`", "不含股息</div>`}`"), ("（本站從這天才有", "（從這天才有"), ("</i>加權 <b>${pc(L[1]", "</i>大盤 <b>${pc(L[1]"))],
        ("app.js ?v= 沒更新", check_files, HTML, f"app.js?v={SHA(APP)}", f"app.js?v={VER['app.js'][0]}"),
        ("README 測試行位置", check_docs, README, README_T + "\n", ""),
        ("README 說明行改字", check_docs, README, "可切 60 日（預設）、120 日、今年以來、52 週，都是", "可切 60 日、120 日、今年以來、52 週，都是"),
        ("README 說明行重複", check_docs, README, README_R + "\n", README_R + "\n" + README_R + "\n"),
        ("第 80 輪行不在第 79 輪之後", lambda s: check_docs(README, s), ITER, "\n" + ITER_H, "\n- x\n" + ITER_H),
        ("用詞（任一詞）", lambda s: check_words(s) == [], README_R, "類股指數走勢", max(WORDS, key=len)),
        ("用詞（單字詞）", lambda s: check_words(s) == [], README_R, "類股指數走勢", min(w for w in WORDS if len(w) == 1)),
    ]
    for name, check, src, old, new in rows:
        bad = _mut(src, old, new)
        try:
            ok = check(bad) is True
        except (AssertionError, StopIteration, ValueError, IndexError, KeyError, TypeError, AttributeError):
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
