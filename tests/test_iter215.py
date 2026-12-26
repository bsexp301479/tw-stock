"""第 215 輪測試（R1238）：關鍵計算的行為測試，改壞時要看得出數字不對。不連網、不連資料庫。
匯出整段（假資料庫 3 檔、30 天）、排行、選股條件、融資借券金額、MACD、持股近 20 日。
執行：python3 tests/test_iter215.py"""
import contextlib
import io
import json
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T  # noqa: E402
from twstock import export as X  # noqa: E402

DAYS = [d for i in range(60) if (d := date(2026, 1, 5) + timedelta(i)).weekday() < 5][:30]
STK = (("1111", "甲", "TWSE", "水泥", 100), ("2222", "乙", "TWSE", "水泥", 50), ("3333", "丙", "TPEx", "食品", 20))
FTD = {"1111": (1000, 310, -200), "2222": (-2000, 100, 0), "3333": (4000, -50, 1000)}     # 每天外資、投信、自營（張）


def _prices():
    """甲每天漲 1 元，第 26 天（i = 25）除息 10 元；乙每天跌 0.5 元；丙第一天後不動。股數各 1 億股；成交額 = 收盤 × 100 萬股 ×（i + 1）。"""
    out = []
    for c, _, _, _, b in STK:
        for i, d in enumerate(DAYS):
            px, ch = {"1111": (b + i - 10 * (i >= 25), 1), "2222": (b - i / 2, -.5), "3333": (b, 0)}[c]
            f, t, dl = (x * 1000 for x in FTD[c])
            out.append((c, d, px, px + 2, px - 3, px, 1e6, px * 1e6 * (i + 1), ch if i else 0, f, t, dl, f + t + dl, 10 ** 8))
    return out


class Cur:
    T = (("margin_market", []), ("FROM daily_prices d\n        JOIN stocks", _prices()), ("FROM (SELECT DISTINCT trade_date FROM daily_prices) d", [(d,) for d in DAYS[::-1]]),
         ("MAX(trade_date) FROM daily_prices", [(DAYS[-1],)]), ("SELECT stock_code, stock_name", [x[:4] for x in STK]), ("SELECT stock_code, shares", [(x[0], 10 ** 8) for x in STK]),
         ("SELECT DISTINCT TOP", [(d,) for d in DAYS[::-1]]), ("FROM stock_fundamentals", [("1111", 12.5, 1.5, 4.0, DAYS[-1])]),
         ("FROM price_events", [("1111", DAYS[25], "息", 124.0, 114.0, "twse", None, 10.0, 10.0, None)]),
         ("FROM market_index", [(k, d, b + i * 100, 100) for k, b in (("TAIEX", 1000), ("TPEX", 500)) for i, d in enumerate(DAYS)]))

    def execute(self, sql, *_):
        self.r = next((v for k, v in self.T if k in sql), [])
        return self

    def fetchall(self):
        return self.r

    def __iter__(self):
        return iter(self.r)


LOAD = dict(_load_twse_index=None, _load_valuation=(None, {}, None, {}, {}), _load_margin=({},) * 5, _load_etfs=({}, None), _load_holdings={}, _load_breadth={},
            _load_financials=({}, {}, {}, defaultdict(dict)), _load_balance=None, _load_sbl=({},) * 3, _load_qfii={}, _load_etf_sbl=({},) * 3, load_closed=set(), _load_etf_hist=({},) * 4,
            _load_etf_events={}, _load_share=[], news_state=(False, {}), _load_dt=None, _load_profile=None, newlisting_rows=None, load_oi={}, _load_futures=None, _load_futures_oi=None,
            _load_chains=({},) * 3, share_exists=False, load_concepts={"題材": ["1111", "2222"]}, load_state={"notices": {}, "alerts_at": {}}, build_status={"collected_at": "x"})


def run():
    with tempfile.TemporaryDirectory() as t, contextlib.ExitStack() as es, contextlib.redirect_stdout(io.StringIO()):
        for k, v in LOAD.items():
            es.enter_context(mock.patch.object(X, k, return_value=v))
        es.enter_context(mock.patch.object(X, "SITE_DATA_DIR", Path(t)))
        es.enter_context(mock.patch.object(X.db, "connect", return_value=mock.Mock(cursor=Cur)))
        X.export_all()
        return [json.loads((Path(t) / f).read_text(encoding="utf-8")) for f in ("latest.json", "screen.json", "stocks/1111.json", "stocks/3333.json")]


def eq(name, got, want):
    assert got == want, f"{name}：{got} ≠ {want}"


def test_export_all():
    L, S, a, c = run()
    s, t, u = (L["stocks"][k] for k in ("1111", "2222", "3333"))
    # 甲：收盤 119；外資 1,000 張 = 1.19 億、投信 310 張 = 0.3689 億、自營 −200 張、合計 1,110 張 = 1.3209 億；近 5 日收盤 115～119 合計 585
    eq("甲 1 日", [s[k] for k in ("c", "p", "n1", "f1", "t1", "d1")], [119, .85, 1.32, 1.19, .37, -.24])
    eq("甲 5 日", [s[k] for k in ("n5", "f5", "t5", "d5")], [6.49, 5.85, 1.81, -1.17])                    # 585 × 1,110 ÷ 10 萬 = 6.4935；投信 1.8135
    eq("甲 20 日、張數、成交額", [s[k] for k in ("n20", "v", "tv")], [25.97, 1000, 35.7])                 # 近 20 日收盤合計 1755 + 585 = 2340
    eq("連買天數", [[x[k] for k in ("s", "fs", "ts")] for x in (s, t, u)], [[30, 30, 30], [-30, -30, 30], [30, 30, -30]])
    eq("本益比、淨值比、殖利率", [s[k] for k in ("pe", "pb", "dy")], [12.5, 1.5, 4.0])
    f = 114 / 124                                                                                      # 除息前的價格 × 114 ÷ 124
    eq("甲 52 週高低（還原）", [s["h52"], s["l52"]], [121, round(97 * f, 2)])                               # 沒有還原會是 126、97
    eq("大盤", L["market"], {"TWSE": {"up": 1, "down": 1, "flat": 0, "turnover": round((119 + 35.5) * .3, 1)}, "TPEx": {"up": 0, "down": 0, "flat": 1, "turnover": 6.0}})
    eq("法人合計（億）", L["insti"], {"foreign": 1.3, "trust": .4, "dealer": 0.0})
    eq("上櫃估算", L["insti_otc"], {"foreign": .8, "trust": -.0, "dealer": .2})
    eq("加權指數", [L["index"]["TAIEX"][k] for k in ("c", "ch", "p")], [3900, 100, 2.63])                    # 100 ÷ 3,800；除以今收是 2.56
    g = L["groups"]["industry"]
    eq("族群", [(x["name"], x["codes"], x["net_1d"]) for x in g], [("食品", ["3333"], .99), ("水泥", ["1111", "2222"], .65)])      # 1.3209 − 0.6745
    eq("族群 5、20 日", [(x["net_5d"], x["net_20d"]) for x in g], [(4.95, 19.8), (3.03, 10.68)])         # 乙 1,900 張賣超：5 日收盤合計 182.5、20 日 805
    eq("水泥漲跌（市值加權）", next(x for x in g if x["name"] == "水泥")["chg_1d"], round((118 * 1 / 118 + 36 * -.5 / 36) / (118 + 36) * 100, 2))
    i = S["codes"].index("1111")
    r = [round((119 / (b * k) - 1) * 100, 2) for b, k in ((124, f), (109, f))]                         # 5 個交易日前（i = 24）收 124、20 個交易日前（i = 9）收 109
    eq("甲 5、20 日報酬（還原）", [S["r5"][i], S["r20"][i]], r)
    eq("近期表現同選股", [x[2] for x in a["pf"][:2]], r)
    eq("20 日贏大盤", [S["rs20"][i], S["rs20"][S["codes"].index("3333")]], [round((119 / (109 * f) - 3900 / 1900) * 100, 2), round((1 - 3400 / 1400) * 100, 2)])   # 上市比加權、上櫃比櫃買
    eq("甲 5 日成交額", S["a5"][i], 163.9)                                                                # 115×26 + 116×27 + 117×28 + 118×29 + 119×30 = 16,390（百萬）
    eq("個股檔法人（張）", [[x["insti"][k][-1] for k in ("f", "t", "dl", "n")] for x in (a, c)], [[1000, 310, -200, 1110], [4000, -50, 1000, 4950]])
    eq("市值、週轉率", [S["mc"][i], S["to"][i]], [119.0, 1.0])


APP, STK = ((ROOT / "site" / p).read_text(encoding="utf-8") for p in ("app.js", "stock.js"))


def node(js):
    o = T._node(js)
    assert o != "ERR", "JS 執行錯誤"
    return json.loads(o) if isinstance(o, str) else o      # 沒有 node 時是 None，下面各項略過


def test_rank():
    """真的執行 renderRank，看表格收到的代號順序（5 日、1 日、市場、成交額門檻、賣超、量比）；每個排行用哪個欄位、由大到小或由小到大。"""
    S = {"A": dict(m="TWSE", tv=9, n1=1, n5=-5), "B": dict(m="TPEx", tv=9, n1=3, n5=2), "C": dict(m="TWSE", tv=9, n1=2, n5=8), "D": dict(m="TWSE", tv=.1, n1=99, n5=99), "E": dict(m="TWSE", tv=9, n1=-4, n5=-1)}
    X = [dict(code=c, m=x["m"], tv=x["tv"], vr=v) for (c, x), v in zip(S.items(), (1, 5, 3, 9, 2))]
    cut = lambda a, b: APP[APP.index(a):APP.index(b, APP.index(a))]
    js = cut("const RANKS = [", "const RANK_GROUPS") + "const RANK_FILTER = {}, RANK_COLS = { vr: ['vr'] };\n" + T._grab(APP, "isNum") + "\n" + T._grab(APP, "renderRank") + f"""
const S0 = {json.dumps(S)}, X0 = {json.dumps(X)}; let got, st;
const App = {{ latest: {{ stocks: S0 }} }}, history = {{ replaceState() {{}} }}, location = {{ hash: '' }}, document = {{}};
const localStore = (k, d, v) => v !== undefined ? st[k] = v : st[k] ?? d, loadScreen = async () => ({{ sd: {{}}, md: {{}}, rows: {{}} }}), screenRows = () => X0;
const stockTable = l => {{ got = l.map(x => x[0]); throw 0; }}, screenTable = l => {{ got = l.map(x => x.code); throw 0; }};
(async () => {{ const out = []; for (const [id, o] of {json.dumps([["n+", {}], ["n+", {"rspan": "5"}], ["n-", {}], ["n-", {"rspan": "5"}], ["n+", {"mkt": "TWSE"}], ["n+", {"mkt": "TPEx"}], ["n+", {"rtv": "0"}], ["vr", {}], ["vr", {"mkt": "TWSE"}]])}) {{
  st = {{ ...o }}; got = null; App.rank2 = null; try {{ await renderRank(id); }} catch (e) {{ if (e) got = String(e); }} out.push([].concat(got).join('')); }} console.log(JSON.stringify(out)); }})();"""
    got = node(js)
    want = "n+ n* -1|n- n* 1|f+ f* -1|f- f* 1|t+ t* -1|t- t* 1|d+ d* -1|d- d* 1|fs fs -1|ts ts -1|s s -1|p+ p -1|p- p 1|tv tv -1|vr vr -1|nh nh -1|rs20 rs20 -1|to to -1|dtr dtr -1|ry ry -1|dy dy -1|dv dva 1|pe pe 1|m+ m* -1|m- m* 1|mr mr* -1|s+ s* -1|s- s* 1|sr sr -1|mu mu -1|l+ la* -1|lp lp -1"
    R = node(cut("const RANKS = [", "const RANK_GROUPS") + "\nconsole.log(JSON.stringify(RANKS.map(r => [r[0], r[2], r[3]].join(' '))));")
    assert R is None or "|".join(R) == want, R
    assert got is None or got == ["BCA", "CB", "E", "AE", "CA", "B", "DBCA", "BCEA", "CEA"], got


# 條件 → (欄位, 剛好等於門檻算不算, 門檻以上 1／以下 -1)
COND = {"tv": ("tv", 1, 1), "mc": ("mc", 1, 1), "mcl": ("mc", 1, -1), "to": ("to", 1, 1), "cg": ("c", 1, 1), "cl": ("c", 1, -1), "p": ("p", 1, 1), "r5": ("r5", 1, 1), "r20": ("r20", 1, 1), "r60": ("r60", 1, 1), "bx": ("b20", 1, -1), "vr": ("vr", 1, 1),
        "rs20": ("rs20", 0, 1), "rs60": ("rs60", 0, 1), "rl": ("rsi", 1, -1), "ru": ("rsi", 1, 1), "fs": ("fs", 1, 1), "ry": ("ry", 1, 1), "roe": ("roe", 1, 1), "dr": ("dr", 1, -1),
        "pe": ("pe", 1, -1), "dy": ("dy", 1, 1), "pb": ("pb", 1, -1), "pbp": ("pbp", 1, -1), "nxd": ("nxa", 1, -1), "mnd": ("mna", 0, -1), "lyr": ("ly", 0, -1)}


def test_screen():
    """27 個條件：門檻 10，值 9、10、11、沒有資料 各符不符合。"""
    a = APP.index("const scrGe = ")
    js = "const App = {}, SCR_COLS = {}, MARGIN_BASE = 1000, m5Base = 0, epsTurn = 0, DVS_TITLE = '', DV_TITLE = '';\n" + T._grab(APP, "isNum") + "\n" + "\n".join(APP[a:].split("\n")[:3]) + "\n"
    b = APP.index("const SCREEN_CONDS = [")
    js += APP[b:APP.index("\n];", b) + 3] + f"""
const K = {json.dumps(COND)}, out = {{}}; for (const k in K) {{ const c = SCREEN_CONDS.find(c => c.id === k); out[k] = [9, 10, 11, null].map(v => +!!c.f({{ [K[k][0]]: v }}, 10, {{}})); }}
console.log(JSON.stringify(out));"""
    got, want = node(js), {k: [int(d < 0), e, int(d > 0), 0] for k, (_, e, d) in COND.items()}
    m = node(js.replace("const App = {}", "const m5Base = x => x.b, App = {}", 1).replace(" m5Base = 0,", "", 1).split("\nconst K = ")[0] + """
const C = id => v => +!!SCREEN_CONDS.find(c => c.id === id).f({ b: 2000, m5: v }, 10, {}); console.log(JSON.stringify([[-201, -200, -199, 201].map(C('m5d')), [201, 200, 199, -201].map(C('m5u')),
  ...['f5', 't5', 'n5'].map(k => [1, 0, -1, null].map(v => +!!SCREEN_CONDS.find(c => c.id === k).f({ [k]: v }, 1, {})))]));""")
    assert m is None or m == [[1, 1, 0, 0], [1, 1, 0, 0]] + [[1, 0, 0, 0]] * 3, m      # 融資 5 日前 2,000 張、門檻 10%
    assert got is None or got == want, {k: got.get(k) for k in want if got.get(k) != want[k]}


def test_margin_amount():
    """融資 1 日增 500 張、收盤 80 元 → 0.4 億；增加率 = 500 ÷（5,500 − 500）= 10%；借券 5 日減 2,000 張 → −1.6 億。"""
    js = T._grab(APP, "isNum") + "\nconst MARGIN_BASE = 1000, App = {};\n" + T._grab(APP, "screenRow") + """
const x = screenRow('A', { c: 80 }, { d: '2026-12-24', rows: { A: { m1: 500, mb: 5500, l5: -2000 } } }); console.log(JSON.stringify([x.ma1, x.mr1, x.la5, x.ma5]));"""
    got = node(js)
    assert got is None or got == [.4, 10, -1.6, None], got


def test_macd():
    """MACD(12,26,9)：Python 另算一遍（第一筆當起點）。"""
    C = [100 + (i * 7 % 11) + i / 3 for i in range(60)]

    def ema(a, p):
        o = [a[0]]
        for x in a[1:]:
            o.append(x * 2 / (p + 1) + o[-1] * (1 - 2 / (p + 1)))
        return o
    dif = [a - b for a, b in zip(ema(C, 12), ema(C, 26))]
    dea = ema(dif, 9)
    m = node(T._grab(STK, "calcMACD") + f"\nconst m = calcMACD({json.dumps(C)}); console.log(JSON.stringify([m.dif.at(-1), m.dea.at(-1), m.hist.at(-1)]));")
    assert m is None or all(abs(a - b) < 1e-9 for a, b in zip(m, (dif[-1], dea[-1], dif[-1] - dea[-1]))), m


def test_hold_20d():
    """持股近 20 日：甲 1,000 股 100 → 120、乙 2,000 股 50 → 45，合計 200,000 → 210,000；各檔 +20,000、−10,000。"""
    D = [f"2026-{m:02}-{d:02}" for m, d in [(1, i) for i in range(1, 32)]][:21]
    js = T._grab(APP, "holdDy") + f"""
const D = {json.dumps(D)}, esc = s => s, dvBad = new Set(), App = {{ latest: {{ date: D[20] }}, cmpIx: {{ d: D }}, nav: 0, stockCache: {{ A: {{ prices: {{ d: D }}, k: 0 }}, B: {{ prices: {{ d: D }}, k: 1 }} }} }};
const cmpAdj = d => D.map((_, i) => d.k ? 50 - i / 4 : 100 + i), cmpAt = (d, a, t) => [t, a[d.indexOf(t)]], r = (c, q) => ({{ c, h: [q, 1], v: 1n, x: {{ n: c }} }});
const o = holdDy({{ s: {{ rows: [r('A', 1000), r('B', 2000)] }}, e: {{ rows: [] }} }}); console.log(JSON.stringify([o.S[0], o.S[20], o.C, o.n]));"""
    got = node(js)
    assert got is None or got == [200000, 210000, [["A", 20000], ["B", -10000]], 2], got


if __name__ == "__main__":
    for f in (test_export_all, test_rank, test_screen, test_margin_amount, test_macd, test_hold_20d):
        f()
    print("OK")
