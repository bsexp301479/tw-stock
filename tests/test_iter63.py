"""第 63 輪（不連網、不連資料庫）：ROE、負債比、每股淨值近 8 季走勢（F52-延伸c）。
F63-2 匯出個股 bt（export.bs_trend，和 fin.q 逐季對齊）；F63-3 基本面分頁季報卡的走勢柱＋切換鈕（stock.js renderBt）。
匯出以假資料直接執行純函式；畫面取出 app.js、stock.js 的函式在 node 執行（node 14 可跑，$ 與 document 用替身）。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter63.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter28 as T28  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, STK, APP, HTML, README, ITER, DBL = (SRC(p) for p in ("twstock/export.py", "site/stock.js", "site/app.js", "site/index.html", "README.md",
                                                           "docs/iterations/README.md", "docs/dblayout.md"))
_grab, _grab_py, _fn, _node, _mut = T28._grab, T52._grab_py, T52._fn, T56._node, T52._mut
H = lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]
WORDS, NODE14 = T61.WORDS, T61.NODE14
B = T52.B                                   # (資產, 負債, 母公司權益, 權益總計, 每股淨值)

# ─── 逐字（02-pm.md 二之一）──────────────────────────────────────────
PY_BS = '            **({"bs": bs_all[code]} if code in bs_all else {}),             # 第 52 輪 F52-4：資產負債表（和 fin 同一季）\n'
PY_BT = ('            **({"bt": bt_stock(fin[code], bal[code], fb["t"])} if code in bs_all else {}),   '
         '# 第 63 輪 F63-2；第 75 輪 F75-2 改近 12 季、自帶季別 q\n')
PY_DOC = '    """第 63 輪 F63-2：個股 bt（和 fin.q 逐季對齊的 ROE、負債比、每股淨值；第 77 輪起非一般業有 roe、bv）。"""\n'
HASH_PY = {"bs_stock": "c73d5d616e33", "bs_screen": "357d8f5791e6", "bs_note": "ebe94f3379f2", "bs_roe": "3f223c8542e4", "bs_dr": "d26ca0d4b321",
           "bs_equity": "dfdf50a7af85", "fin_ni4": "5c860593e9de", "fin_stock": "4505ebf971ae", "_load_balance": "489e5b2fd838"}   # 改前
JS_BS = "  if (tab === 'fund' && F && data.bs) renderBs(data.bs, F);                           // 第 52 輪 F52-5：季報卡加一排 3 格（資產負債表）\n"
JS_BT = "  if (tab === 'fund' && F && data.bs && data.bt) renderBt(data.bt, F, data.bs);       // 第 63 輪 F63-3：季報卡近 8 季走勢（ROE、負債比、每股淨值）\n"
JS_HDR = "// ─── 第 63 輪 F63-3：第 52 輪 3 格之下加近 8 季走勢柱（T = 匯出的 bt，和 fin.q 逐季對齊；renderFin、renderBs 不改）───\nfunction renderBt("
HASH_JS = {"renderFin": "3945c38e4613", "renderBs": "9c020818593d", "renderRevenue": "a355cf932caa"}
TITLE = {"roe": "近 {n} 季 ROE（%，每一季都是往前 4 季的淨利）", "dr": "近 {n} 季負債比（%，季底）", "bv": "近 {n} 季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）",
         "fh": "近 {n} 季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）"}
SHORT = "灰柱只表示數值大小，不比較增減；「--」= 該季沒有資料或無法計算"
FULL = ("柱是最近 12 個季別中有資產負債表的各季（畫面寬度不足時一次只看得到較近的幾季，左右滑動可看更早的季別；下方單季 EPS 柱固定是近 8 季），每一根是該季的數字（100 以上或 −100 以下時柱上只寫整數），高度從 0 起算，負值往下畫。ROE（近 4 季）的算法和上方 ROE 格相同：近 4 季歸屬母公司業主的淨利 ÷ 一年前同季底與本季底權益的平均；"
        "相鄰兩季共用 3 季的淨利，柱的變化會比單季數字平緩，不是單季年化。負債比 = 季底負債總計 ÷ 資產總計；每股淨值是公開資訊觀測站資產負債表彙總的「每股參考淨值」。"
        "第 2 季季底常有股東會已通過、尚未發放的現金股利列在負債，所以第 2 季的負債比常較高、每股淨值常較低。「--」：該季沒有資產負債表資料，或 ROE 缺一年前同季的權益、近 4 季淨利缺季、平均權益 ≤ 0。"
        "季報從 2023 年第 1 季起收錄、資產負債表從 2022 年第 4 季起收錄（2022 年第 4 季只用於 2023 年第 4 季 ROE 的一年前同季權益）。負債比只計算一般業。")
NOTE = f'<div class="muted small" style="margin-top:6px"><details class="note"><summary>{SHORT}<i>說明</i></summary><div>{FULL}</div></details></div>'
SEG = '<div class="seg" id="btSeg"><button data-v="roe" class="{}">ROE</button><button data-v="dr" class="{}">負債比</button><button data-v="bv" class="{}">每股淨值</button></div>'
README_T = "python3 tests/test_iter63.py                     # 第 63 輪測試（ROE、負債比、每股淨值近 8 季走勢 bt）"
README_R = ("- 第 63 輪 ROE、負債比多季走勢：回補 2023 年第 4 季資產負債表（python3 -u -m twstock history --start 2023-10-01 --end 2023-12-31 --only balance，2 個請求），"
            "讓 2024 年第 4 季起的 ROE 都算得出來。匯出時個股檔多一個 `bt`（`roe`、`dr`、`bv` 三個陣列，和 `fin.q` 逐季對齊，算不出的季別為 null；金融、保險等業別只有 `bv`），"
            "`bs`、`screen.json`、`latest.json` 不變。網站：基本面分頁季報卡在 ROE、負債比、每股淨值 3 格之下加近 8 季柱狀，可切換 ROE（近 4 季）、負債比、每股淨值，"
            "柱一律灰色、只表示數值大小；金融、保險等業別只有每股淨值。不新增資料表、不改收集與 check。")
DBL_R = re.compile(r"約 [\d,]+ 筆（2022 Q4～2026 Q3；2022 Q4～2023 Q4 是第 63、75 輪回補，用於 ROE 的一年前同季權益與近 12 季走勢）。")
DBL_T = re.compile(r"\| 基本面 \| \[`quarterly_balance`\]\(#quarterly_balance\) \| 資產負債表（季底時點） \| 52 \| [\d,]+ \|")
ITER_H = "- 第 63 輪（2026-12-04 使用者選 F52-延伸c ROE、負債比多季走勢，五角色）。"

# ─── 匯出（驗收 1～8）────────────────────────────────────────────────
C = lambda ni: (0, 0, 0, ni, 0)
CUM = {(2023, 4): C(400), (2024, 2): C(150), (2024, 4): C(500), (2025, 2): C(200), (2025, 3): C(330), (2026, 2): C(-90)}
BAL = {(2023, 4): B(1600), (2024, 4): B(1600, a=8, l=9), (2024, 2): B(1000), (2025, 2): B(1000, a=400, l=49), (2025, 3): B(1200, l=1125),
       (2026, 2): B(None, bv=18.456), (2025, 4): B(9)}
QS = [202404, 202502, 202503, 202602, 202603]                     # 跳季（不補格）；2026Q3 沒有資產負債表列
EXP_CI = {"roe": [31.3, 55.0, None, None, None], "dr": [112.5, 12.3, 112.5, 35.2, None], "bv": [18.5, 18.5, 18.5, 18.46, None]}


def _cases(cum=CUM, bal=BAL):
    """另外 4 種 ROE null（a、c、i、e）、負值 ROE 與 8 季一致性用的假資料。"""
    i_ = ({(2026, 2): C(5)}, {(2026, 2): B(10), (2025, 2): B(10)})
    e_ = ({(2026, 2): C(5), (2025, 4): C(5), (2025, 2): C(5)}, {(2026, 2): B(300), (2025, 2): B(-300)})
    neg = ({(2026, 2): C(-40), (2025, 4): C(10), (2025, 2): C(5)}, {(2026, 2): B(900), (2025, 2): B(700)})
    full, fb = {}, {}
    for k in range(12):                                          # 2023Q4～2026Q3 全部有
        y, q = divmod(2023 * 4 + 3 + k, 4)
        full[(y, q + 1)], fb[(y, q + 1)] = C(100 * (q + 1) + k), B(1000 + 37 * k, a=3000 + k, l=1000 + 11 * k, bv=10 + k / 7)
    return i_, e_, neg, (full, fb)


def check_export(src=EXP):
    trend = _fn(export, src, "bs_trend")
    i_, e_, neg, (full, fb) = _cases()
    ci, fh = trend(CUM, BAL, "ci", QS), trend(CUM, BAL, "fh", QS)
    qs8 = [r[0] for r in export.fin_stock(full, "ci", None)["q"]]
    t8, s8 = trend(full, fb, "ci", qs8), export.bs_stock(full, fb, "ci")
    same = lambda: all(ci["roe"][j] == export.bs_roe(CUM, BAL, *divmod(k, 100))[0] and ci["dr"][j] == export.bs_dr(BAL.get(divmod(k, 100)))
               and ci["bv"][j] == export._f((BAL.get(divmod(k, 100)) or (None,) * 5)[4]) for j, k in enumerate(QS))
    return (ci == EXP_CI and list(ci) == ["roe", "dr", "bv"] and same()
            and all(trend(CUM, BAL, t, QS) == {k: EXP_CI[k] for k in ("roe", "bv")} for t in ("fh", "basi", "bd", "ins", "mim")) and list(fh) == ["roe", "bv"]
            and trend(*i_, "ci", [202602]) == {"roe": [None], "dr": [35.2], "bv": [18.5]} and export.bs_roe(*i_, 2026, 2)[1] == "i"
            and trend(*e_, "ci", [202602]) == {"roe": [None], "dr": [35.2], "bv": [18.5]} and export.bs_roe(*e_, 2026, 2)[1] == "e"
            and [export.bs_roe(CUM, BAL, *divmod(k, 100))[1] for k in (202503, 202602)] == ["a", "c"]
            and trend(*neg, "ci", [202602]) == {"roe": [-4.4], "dr": [35.2], "bv": [18.5]}
            and trend(CUM, BAL, "ci", []) == {"roe": [], "dr": [], "bv": []}
            and len(qs8) == 8 and all(len(t8[k]) == 8 and t8[k][-1] == s8[k] and t8[k][-5] == s8[k + "p"] for k in ("roe", "dr", "bv"))
            and None not in t8["roe"] and t8["roe"][0] == export.bs_roe(full, fb, 2024, 4)[0])


def check_wiring(src=EXP):
    lines = src.splitlines(keepends=True)
    if PY_BS not in lines or lines[lines.index(PY_BS) + 1] != PY_BT or src.count('"bt"') != 1 or src.count(PY_DOC) != 1:
        return False
    expr = PY_BT.strip().split("   # ")[0].rstrip(",")[2:]
    q8 = [[202404], [202502], [202503], [202602], [202603]]
    ns = {"bt_stock": _fn(export, src, "bt_stock"), "fin": {"1": CUM}, "bal": {"1": BAL}, "fb": {"t": "ci", "q": q8}, "code": "1", "bs_all": {"1": {}}}
    return (eval(expr, ns) == {"bt": ns["bt_stock"](CUM, BAL, "ci")} and list(eval(expr, ns)["bt"]) == ["q", "roe", "dr", "bv"] and eval(expr, {**ns, "bs_all": {}}) == {}
            and eval(expr, {**ns, "fb": {"t": "fh", "q": q8}}) == {"bt": {"q": [202304, 202402, 202404, 202502, 202503, 202504, 202602], "roe": ns["bt_stock"](CUM, BAL, "ci")["roe"], "bv": [18.5] * 6 + [18.46]}}
            and src.index("def bs_trend(") < src.index("def bt_stock(") < src.index('**({"bt": bt_stock(') and len(re.findall("SELECT", src)) == T61.SELECTS
            and {n: H(_grab_py(src, n)) for n in HASH_PY} == HASH_PY)


def test_export():
    assert check_export()
    assert check_wiring()


# ─── 畫面（驗收 9～22）──────────────────────────────────────────────
AT = T52.AT
RUN = r"""
let html = '', SET = {}, LS = {}, CLICK = null, BTN = {};
const MARK = '\n    <div class="ch-label">';
global.localStorage = { getItem: k => k in LS ? LS[k] : null, setItem: (k, v) => { LS[k] = String(v); } };
const el = s => ({ insertAdjacentHTML: (w, h) => {
  if (s === '#finBox' && w === 'beforeend') html += h;
  else { const i = html.indexOf(MARK, html.indexOf(s === '#finBox > .metrics' ? '<div class="metrics">' : '<div class="metrics bs"')); html = html.slice(0, i) + h + html.slice(i); } },
  addEventListener: (ev, fn) => { CLICK = fn; }, set innerHTML(h) { if (s === '#finBox') html = h; else SET[s] = h; } });
const $ = s => s === '#finBox > .metrics.bs' && !html.includes('<div class="metrics bs"') ? null : el(s);
const document = { querySelectorAll: s => (html.match(/<div class="seg" id="btSeg">.*?<\/div>/) || [''])[0].split('data-v="').slice(1).map(x => x.split('"')[0])
  .map(v => ({ dataset: { v }, classList: { toggle: (c, on) => { BTN[v] = on; } } })) };
const Q8 = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603];
const F = (t, qs = Q8) => ({ t, q: qs.map(k => [k, 1.5, 3, 30, 15, 1000, 1.2]), c: { e: 3, ey: 10 }, e4: 6, e4p: 5 });
const G = { q: 202603, roe: 42.5, roep: 35.3, dr: 29.9, drp: 31.5, bv: 269.85, bvp: 192.74 };
const T = { roe: [30.3, null, 34.9, -4.8, 0.004, 36.9, 40.6, 42.5], dr: [35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9],
  bv: [165.37, 176, 99.96, null, -3.21, 227.17, 1234.4, 269.85] };
const run = (b, t, f, ls, noBs, bb) => { html = ''; SET = {}; LS = ls ? { 'tw.btV': ls } : {}; CLICK = null; BTN = {};
  renderFin(f); if (!noBs) renderBs(b, f); const before = html; let err = null;
  try { renderBt(t, f, bb || b); } catch (e) { err = String(e); } return { before, after: html, ls: LS['tw.btV'] || null, err }; };
const out = [run(G, T, F('ci')), run(G, T, F('ci'), 'dr'), run(G, T, F('ci'), 'bv'), run(G, T, F('ci'), 'zzz'),
  run({ q: 202603, bv: 269.85, bvp: 192.74 }, { bv: T.bv }, F('fh'), 'dr'), run(G, { bv: T.bv }, F('ci')),
  run({ ...G, q: 202602 }, T, F('ci')), run({ ...G, q: 202404 }, { roe: [1], dr: [2], bv: [3] }, F('ci', [202404])), run(G, { ...T, bv: T.bv.slice(1) }, F('ci')),
  run(G, { ...T, roe: T.roe.slice(1) }, F('ci')), run(G, { roe: Array(8).fill(null), dr: Array(8).fill(null), bv: Array(8).fill(null) }, F('ci')),
  run(G, T, F('ci'), null, true), run(G, T, F('ci'), null, false, { ...G, q: 202602 }), run({ ...G, q: 202503 }, { roe: [null, null, null], dr: [5, 6, 7], bv: [1, 2, 3] }, F('ci', [202404, 202502, 202503]))];
run(G, T, F('ci'), 'roe'); const h0 = html; CLICK({ target: { closest: () => ({ dataset: { v: 'dr' } }) } });
out.push({ ls: LS['tw.btV'], set: SET, btn: BTN, same: html === h0 });
console.log(JSON.stringify(out));"""
BAR = re.compile(r'<div class="fb" title="([^"]*)"><div class="fb-v num">([^<]*)</div><div class="fb-a" style="height:(\d+)px"><b style="top:([\d.e-]+)px"></b>'
                 r'<i style="top:([\d.e-]+)px;height:([\d.e-]+)px"></i></div><div class="fb-l">([^<]*)</div></div>')
Q8 = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603]
TV = {"roe": [30.3, None, 34.9, -4.8, 0.004, 36.9, 40.6, 42.5], "dr": [35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9],
      "bv": [165.37, 176, 99.96, None, -3.21, 227.17, 1234.4, 269.85]}
LB = {"roe": "ROE（近 4 季）", "dr": "負債比 ", "bv": "每股淨值 "}


def _num(v, nd):
    return "--" if v is None else f"{v:,.{nd}f}"


def _expect_bars(k, vals, qs=Q8):
    """獨立算出每根柱：(title, 柱上數值, 高, 0 線, top, height, 季別)。"""
    v = [x for x in vals if x is not None]
    mx, mn = max([0] + v), min([0] + v)
    span, h = (mx - mn) or 1, 80
    out = []
    for x, q in zip(vals, qs):
        tv = "--" if x is None else (_num(x, 2) + " 元" if k == "bv" else _num(x, 1) + "%")
        lv = "--" if x is None else _num(x, 0 if abs(x) >= 100 else 1)
        out.append((f"{q // 100} Q{q % 100} {LB[k]}{tv}", lv, h, mx / span * h, (mx - max(x or 0, 0)) / span * h,
                    0 if x is None else max(abs(x) / span * h, 1), f"{str(q)[2:4]}Q{q % 100}"))
    return out


def _bars_ok(h, k, vals, qs=Q8):
    got = BAR.findall(h)
    exp = _expect_bars(k, vals, qs)
    return len(got) == len(exp) and all(g[:2] == e[:2] and int(g[2]) == e[2] and g[6] == e[6] and all(abs(float(a) - b) < 1e-6 for a, b in zip(g[3:6], e[3:6]))
                                        for g, e in zip(got, exp))


def _box(r):
    """after = before 在 EPS 標題前插入走勢區塊；回傳插入的區塊（不是這種形狀 → None）。"""
    a, b = r["after"], r["before"]
    i = a.find('<div class="bt-box"')
    if i < 0 or not a.startswith(b[:i]):
        return None
    j = a.find('\n    <div class="ch-label">', i)
    return a[i:j] if j > 0 and a[:i] + a[j:] == b else None


def check_card(stk=STK):
    js = AT + "\n".join(_grab(APP, n) for n in ("localStore", "fmt", "sgn", "cls", "isNum", "REV_BASE", "epsLow", "noteHTML", "segHTML", "onSeg")) + "\n" + \
        "\n".join(_grab(stk, n) for n in ("qName", "qShort", "renderFin", "renderBs", "renderBt")) + RUN
    o = _node(js)
    if o is None or o == "ERR":
        return o is None
    ci, dr, bv, zz, fh, onlybv, other, one, lenbv, lenroe, nulls, nobs, bq, short3, sw = o
    head = lambda k, seg: f'<div class="bt-box" style="margin-top:8px"><div class="ch-label">{seg}<span id="btT">{TITLE[k].format(n=8)}</span></div><div class="fin-bars" id="btBars">'
    box = {n: _box(r) for n, r in (("ci", ci), ("dr", dr), ("bv", bv), ("zz", zz), ("fh", fh), ("onlybv", onlybv), ("short3", short3))}
    if None in box.values() or any(r["err"] for r in o[:-1]):
        return False
    a = ci["after"]
    order = [a.index(s) for s in ('<div class="metrics">', '<div class="metrics bs"', '<div class="bt-box"', '<div class="ch-label">近 8 季單季 EPS（元）', '<div class="fin-bars">',
                                  '<summary>單季、近 4 季 EPS', '<summary>ROE 用近 4 季淨利')]
    return (order == sorted(order)
            and box["ci"].startswith(head("roe", SEG.format("on", "", ""))) and box["ci"].endswith("</div>" + NOTE + "</div>") and _bars_ok(box["ci"], "roe", TV["roe"])
            and box["dr"].startswith(head("dr", SEG.format("", "on", ""))) and _bars_ok(box["dr"], "dr", TV["dr"])
            and box["bv"].startswith(head("bv", SEG.format("", "", "on"))) and _bars_ok(box["bv"], "bv", TV["bv"])
            and box["zz"] == box["ci"] and zz["ls"] == "zzz" and dr["ls"] == "dr"
            and box["fh"].startswith(head("fh", "")) and "btSeg" not in box["fh"] and _bars_ok(box["fh"], "bv", TV["bv"]) and fh["ls"] == "dr" and box["onlybv"] == box["fh"]
            and all(r["after"] == r["before"] for r in (other, one, lenbv, lenroe, nulls, nobs, bq))
            and _bars_ok(box["short3"], "roe", [None] * 3, [202404, 202502, 202503]) and TITLE["roe"].format(n=3) in box["short3"]
            and sw["ls"] == "dr" and sw["btn"] == {"roe": False, "dr": True, "bv": False} and sw["same"] and sw["set"]["#btT"] == TITLE["dr"].format(n=8)
            and _bars_ok(sw["set"]["#btBars"], "dr", TV["dr"]) and len(sw["set"]) == 2
            and all(w not in json.dumps(o, ensure_ascii=False) for w in ("undefined", "NaN", "null%", "var(--up)", "var(--dn)")))


def check_src(stk=STK, app=APP):
    lines = stk.splitlines(keepends=True)
    if JS_BS not in lines or lines[lines.index(JS_BS) + 1] != JS_BT:
        return False
    fn = _grab(stk, "renderBt")
    return (stk.count(JS_BT) == 1 and JS_HDR in stk and stk.index("function renderFin(") < stk.index("function renderBs(") < stk.index("function renderBt(") < stk.index("function renderRevenue(")
            and "  if (tab === 'fund') { renderRevenue(data.revenue); if (F) renderFin(F); }\n" + JS_BS in stk
            and len(re.findall(r"noteHTML\((['`])(.+?)\1,", app + stk)) == 8 and "noteHTML(short, full)" in fn
            and {n: H(_grab(stk, n)) for n in HASH_JS} == HASH_JS and "Plotly" not in fn and "chipSeg" not in fn and "class=" not in fn.split("<i ")[1].split(">")[0]
            and not any(s in fn + JS_BT for s in NODE14) and not re.search(r"^function renderBs\w", stk, re.M))


def test_page():
    assert check_card()
    assert check_src()
    assert T52.check_card()                                           # 第 52 輪 3 格（只跑 renderFin＋renderBs）不變


# ─── 檔案、用詞、文件（驗收 23、27、28）──────────────────────────────────
def check_files(stk=STK, html=HTML):
    v = hashlib.sha1(stk.encode()).hexdigest()[:8]
    other = all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}" in html for f in ("app.js", "app.css", "tools.js", "help.js", "compare.js"))
    return f"stock.js?v={v}" in html and other and html.count("https://") == 2 and all(s in html for s in ("app.js?v=93d06069", "app.css?v=fe61a4df", "tools.js?v=bb119083",
                                                                                                         "help.js?v=dbdccf1a", "compare.js?v=2c25fbfe"))


def _segs(exp=EXP, stk=STK, readme=README, it=ITER, dbl=DBL):
    s = [l for f in (exp, stk) for l in f.splitlines() if "第 63 輪" in l] + [_grab_py(exp, "bs_trend"), _grab(stk, "renderBt"), SHORT, FULL, *TITLE.values()]
    s += [l for l in readme.splitlines() if l.startswith("- 第 63 輪 ROE、負債比多季走勢") or l.startswith("python3 tests/test_iter63.py")]
    s += [l for l in it.splitlines() if l.startswith("- 第 63 輪")] + [l for l in dbl.splitlines() if "第 63 輪" in l or DBL_T.search(l)]
    return "\n".join(s)


def check_words(exp=EXP, stk=STK, readme=README, it=ITER, dbl=DBL):
    seg = _segs(exp, stk, readme, it, dbl)
    return sorted(w for w in WORDS if w in seg.replace("借券賣出", ""))


def check_docs(readme=README, it=ITER, dbl=DBL):
    rl, il = readme.splitlines(), it.splitlines()
    t62 = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter62.py"))
    r62 = next(i for i, l in enumerate(rl) if l.startswith("- 第 62 輪 check 小補充："))
    i62 = next(i for i, l in enumerate(il) if l.startswith("- 第 62 輪（"))
    return (rl[t62 + 1] == README_T and rl[r62 + 1] == README_R and il[i62 + 1].startswith(ITER_H)
            and len(DBL_R.findall(dbl)) == 1 and len(DBL_T.findall(dbl)) == 1 and "約 21,509 筆（2024 Q1～2026 Q3）" not in dbl)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()
    assert sum("第 63 輪" in l for l in EXP.splitlines()) == 2 and sum("第 63 輪" in l for l in STK.splitlines()) == 2


# ─── 實際資料（PG 回補、匯出後；驗收 38～41）──────────────────────────────
def test_data():
    D, L = ROOT / "site" / "data" / "stocks", ROOT / "site" / "data" / "latest.json"
    fs = sorted(D.glob("*.json")) if D.exists() and L.exists() else []
    t0 = L.stat().st_mtime - 3600 if fs else 0                     # 比這次匯出（latest.json）早 1 小時以上的檔 = 不再匯出的舊檔，略過
    xs = [json.loads(f.read_text(encoding="utf-8")) for f in fs if f.stat().st_mtime >= t0]
    if not any("q" in x.get("bt", {}) for x in xs):
        print("  （尚未用第 63 輪匯出，略過實際資料）")
        return
    nt = full = 0
    for x in xs:
        if "bt" not in x:
            assert "bs" not in x, x["code"]
            continue
        nt, bt, bs, qs = nt + 1, x["bt"], x["bs"], x["bt"]["q"]
        assert list(x).index("bt") == list(x).index("bs") + 1 and list(bt) == ["q", *(["roe"] if "roe" in bt else []), *(["dr"] if x["fin"]["t"] == "ci" else []), "bv"], x["code"]
        for k, a in list(bt.items())[1:]:
            nd = 2 if k == "bv" else 1
            assert len(a) == len(qs) and a[-1] == bs[k] and all(v is None or round(v, nd) == v for v in a), (x["code"], k)
            if len(qs) >= 5 and qs[-5] == qs[-1] - 100:
                assert a[-5] == bs[k + "p"], (x["code"], k)
        full += x["fin"]["t"] == "ci" and len(qs) == 8 and None not in bt["roe"]
        if x["code"] in ("2330", "2881") and qs[0] == 202404 and qs[-1] == 202603:
            assert bt == ({"roe": [30.3, 31.9, 34.9, 35.3, 35.4, 36.9, 40.6, 42.5], "dr": [35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9],
                           "bv": [165.37, 176.0, 176.65, 192.74, 208.99, 227.17, 248.05, 269.85]} if x["code"] == "2330"
                          else {**({"roe": [17.2, 17.8, 13.8, 12.8, 12.5, 11.7, 16.0, 13.8]} if "roe" in bt else {}), "bv": [62.3, 59.88, 53.47, 61.8, 62.96, 65.3, 81.22, 85.91]}), x["code"]
    assert nt == sum("bs" in x for x in xs)
    print(f"  有 bt：{nt:,} 檔（= 有 bs）；一般業 8 季 ROE 都有值 {full:,} 檔；舊檔（不在這次匯出）{len(fs) - len(xs)} 檔")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    roe = "[bs_roe(cum, bal, *divmod(k, 100))[0] for k in qs]"
    rows = [
        ("bt 拿掉", check_wiring, EXP, PY_BT, ""),
        ("bt 放進 bs 內", check_wiring, EXP, '**({"bs": bs_all[code]} if', '**({"bs": {**bs_all[code], "bt": None}} if'),
        ("bt 放在 bs 之前", check_wiring, EXP, PY_BS + PY_BT, PY_BT + PY_BS),
        ("bt 不限有 bs 的檔", check_wiring, EXP, 'fb["t"])} if code in bs_all else {})', 'fb["t"])} if fb else {})'),
        ("非一般業也輸出 dr", check_export, EXP, 'for r in rows]} if tbl == "ci" else {}),', 'for r in rows]}),'),
        ("業別寫死 ci", check_wiring, EXP, 'bal[code], fb["t"])} if', 'bal[code], "ci")} if'),
        ("ROE 改用單季年化", check_export, EXP, roe, "[(lambda s, e: None if s is None or s[3] is None or not e else _r1(s[3] * 4, e))(fin_single(cum, *divmod(k, 100)), "
                                                     "bs_equity(bal.get(divmod(k, 100)))) for k in qs]"),
        ("roe 用 _f（2 位）", check_export, EXP, roe, "[(lambda y, q, e0, e1, ni: None if None in (e0, e1, ni) or e0 + e1 <= 0 else _f(ni * 200 / (e0 + e1)))"
                                                   "(*divmod(k, 100), bs_equity(bal.get((k // 100 - 1, k % 100))), bs_equity(bal.get(divmod(k, 100))), fin_ni4(cum, *divmod(k, 100))) for k in qs]"),
        ("bv 用 1 位", check_export, EXP, "_f(r and r[4])", "_f(r and r[4], 1)"),
        ("null 補 0", check_export, EXP, "[bs_dr(r) for r in rows]", "[bs_dr(r) or 0 for r in rows]"),
        ("陣列少最後一格", check_export, EXP, roe, roe.replace("for k in qs]", "for k in qs[:-1]]")),
        ("對齊錯一格", check_export, EXP, "rows = [bal.get(divmod(k, 100)) for k in qs]", "rows = [bal.get(divmod(qs[i - 1], 100)) for i in range(len(qs))]"),
        ("改了 bs_stock", check_wiring, EXP, 'out = {"q": y * 100 + q, ', 'out = {"q": y * 100 + q, "x": 1, '),
        ("柱加 up class", check_card, STK, "<i style=\"top:${top}px", "<i class=\"up\" style=\"top:${top}px"),
        ("拿掉 localStore 記憶", check_card, STK, "const saved = localStore('btV', opts[0][0])", "const saved = opts[0][0]"),
        ("切換不存", check_card, STK, "v => { localStore('btV', null, v); ", "v => { "),
        ("存的值不適用時覆寫", check_card, STK, "? saved : opts[0][0];", "? saved : (localStore('btV', null, opts[0][0]), opts[0][0]);"),
        ("金控也出切換鈕", check_card, STK, "${opts.length > 1 ? segHTML('btSeg', opts, cur) : ''}", "${segHTML('btSeg', opts, cur)}"),
        ("B.q 條件拿掉", check_card, STK, "if (B.q !== Q[n - 1][0] || !box", "if (!box"),
        ("長度檢查拿掉", check_card, STK, "Array.isArray(a) && a.length === n", "Array.isArray(a)"),
        ("全部 null 仍畫", check_card, STK, " || ![T.roe, T.dr, T.bv].some(a => a && a.some(isNum))) return;", ") return;"),
        ("只有 1 季仍畫", check_card, STK, "n < 2", "n < 1"),
        ("H 改 110", check_card, STK, "span = mx - mn || 1, H = 80;", "span = mx - mn || 1, H = 110;"),
        ("0 線不跟負值", check_card, STK, "<b style=\"top:${mx / span * H}px\"></b><i style=\"top:${top}px", "<b style=\"top:${H}px\"></b><i style=\"top:${top}px"),
        ("null 畫成高度 1", check_card, STK, "return A.map((e, i) => { const top = (mx - Math.max(e ?? 0, 0)) / span * H, h = e == null ? 0 :",
         "return A.map((e, i) => { const top = (mx - Math.max(e ?? 0, 0)) / span * H, h = e == null ? 1 :"),
        ("每股淨值 ≥ 100 不取整數", check_card, STK, "Math.abs(e) >= 100 ? 0 : 1", "Math.abs(e) >= 1000 ? 0 : 1"),
        ("title 每股淨值 1 位", check_card, STK, "fmt(e, 2) + ' 元'", "fmt(e, 1) + ' 元'"),
        ("切換重畫整個卡片", check_card, STK, "$('#btT').innerHTML = title(v);", "$('#finBox').innerHTML = ''; $('#btT').innerHTML = title(v);"),
        ("標題改字", check_card, STK, "每一季都是往前 4 季的淨利", "每一季都是近 4 季的淨利"),
        ("說明改字", check_card, STK, "灰柱只表示數值大小", "灰柱表示數值大小"),
        ("noteHTML 改字面", check_src, STK, "${noteHTML(short, full)}</div></div>`", "${noteHTML('x', full)}</div></div>`"),
        ("位置放到 EPS 柱之後", check_card, STK, "box.insertAdjacentHTML('afterend', `<div class=\"bt-box\"", "$('#finBox').insertAdjacentHTML('beforeend', `<div class=\"bt-box\""),
        ("呼叫行換位置", check_src, STK, JS_BS + JS_BT, JS_BT + JS_BS),
        ("改了 renderBs", check_src, STK, "if (B.q !== F.q[F.q.length - 1][0]) return;", "if (B.q !== F.q[F.q.length - 1][0]) { return; }"),
        ("node 14 不支援 ??=", check_src, STK, "const Q = T.q ?", "T.x ??= 1; const Q = T.q ?"),
        ("?v= 沒更新", lambda h: check_files(STK, h), HTML, "stock.js?v=", "stock.js?v=0"),
        ("用詞（清單中的任一詞）", lambda s: check_words(EXP, s) == [], STK, "灰柱只表示數值大小", f"灰柱只表示數值大小{sorted(WORDS)[0]}"),
        ("用詞（單字詞）", lambda s: check_words(EXP, s) == [], STK, "季報卡近 8 季走勢（ROE", f"季報卡近 8 季走勢（{min(w for w in WORDS if len(w) == 1)} ROE"),
        ("README 行改位置", check_docs, README, README_T + "\n", ""),
        ("dblayout 範圍沒改", lambda d: check_docs(README, ITER, d), DBL, "2022 Q4～2026 Q3；", "2023 Q4～2026 Q3；"),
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
