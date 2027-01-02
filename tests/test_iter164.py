"""第 164 輪測試（不連網、不連資料庫）：除權息試算的標籤（R955）、不能用收盤算漲跌停的日子（R956）、沒有公司資料的新上市（R957）、賣方實收（R958）、折扣單位提醒（R959）。
全市場比對只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter164.py"""
import hashlib
import json
import random
import re
import sys
from datetime import date
from decimal import ROUND_FLOOR, Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter34 as T34  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter88 as T88  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, TOOLS, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/tools.js", "site/index.html", "README.md"))
TODAY = "2026-12-25"
_grab, _row = T56._grab, lambda h, th: (re.search(r"<th>%s</th><td[^>]*>(.*?)</td></tr>" % re.escape(th), h) or [None, None])[1]


def node(js, tools=TOOLS):
    return T56._node("const App = { stockCache: {} }, window = {};\n" + T34.HELPERS + "\n" + _grab(APP, "holdKind") + "\n" + tools
                     + "\n(async () => {" + js + "})().then(o => console.log(JSON.stringify(o)));")


# ── R956、R957：個股頁首與交易成本頁用同一個條件；全部個股逐檔比對，條件與價格另外用 Python 算一遍 ──
PAGE = r"""
globalThis.loadStock = async (c, dir) => FILES[c] || JSON.parse(require('fs').readFileSync(ROOT + '/site/data/' + dir + '/' + c + '.json', 'utf8'));
const head = (data, E) => { const P = data.prices, last = P.d.length - 1, gone = false, lt = P.c.map(c => c != null).lastIndexOf(true), halt = E ? null : haltMn(data.mn, App.latest.nd, P.d[lt]), noTrade = P.c[last] == null, close = P.c[last];
%s
%s
  return [nDay, limTxt.replace(/<[^>]+>/g, '')]; };
const tool = async (c, x) => { await tlLoad(c); return tlDtOut({ ...TL.dt, d: '10', m: '20', ...x }, TL.info, '2026-12-25').replace(/<[^>]+>/g, '|'); };
"""


def page(stk=STK):
    ln = lambda p: next(x for x in stk.splitlines() if x.startswith(p))
    i = stk.index("  const limTxt = ")
    return PAGE % (ln("  const nDay = "), stk[i:stk.index(";\n", i) + 1])


def limits(t):
    m = re.search(r"下一交易日漲停 (\S+)、跌停 ([\d.,]+)（", t)
    return m.groups() if m else (None, None)


def check_market(tools=TOOLS, stk=STK):
    L = json.loads(SRC("site/data/latest.json"))
    o = node("const ROOT = %s, FILES = {}; App.latest = JSON.parse(require('fs').readFileSync(ROOT + '/site/data/latest.json', 'utf8'));" % json.dumps(str(ROOT)) + page(stk) + """
      const out = {}; for (const c of Object.keys(App.latest.stocks)) out[c] = [...head(await loadStock(c, 'stocks'), false), await tool(c, {})];
      const etf = {}; for (const c of Object.keys(App.latest.etfs.rows)) etf[c] = [...head(await loadStock(c, 'etfp'), true), await tool(c, {})]; return [out, etf];""", tools)
    if o is None:
        return True
    if o == "ERR":
        return False
    n = {"價格": 0, "除權息": 0, "沒有成交": 0, "暫停交易": 0, "前 5 個交易日": 0}
    for c, (nd, h, t) in o[0].items():
        d = json.loads(SRC(f"site/data/stocks/{c}.json"))
        P, l, a = d["prices"], (d.get("co") or {}).get("l"), re.search(r"漲停 (\S+)　跌停 (\S+)", h)
        first = date.fromisoformat(P["d"][0])
        new = len(P["d"]) if (l and 0 <= (first - date.fromisoformat(l)).days < 15 or not l and len(P["d"]) < 5) else 0
        y, m, dd = L["nd"].split("-")                                         # 第 272 輪 R1395：公告主旨寫下一交易日起暫停交易
        st = next((r[2] for r in (d.get("mn") or {}).get("r", []) if re.search(rf"自{int(y) - 1911}年0?{int(m)}月0?{int(dd)}日起(暫停|恢復)交易", r[2])), "")
        why = "暫停交易" if "暫停交易" in st else "沒有成交" if P["c"][-1] is None else "前 5 個交易日" if 0 < new < 5 else "除權息" if d.get("nx") and d["nx"][0]["d"] == L["nd"] else "價格"
        got = limits(t)
        if nd != new or list(got) != (list(a.groups()) if a else [None, None]):
            return False
        if why == "價格":
            if [round(float(x.replace(",", "")) * 100) for x in got] != T88._ref(P["c"][-1]):
                return False
        elif why not in t or got[0]:
            return False
        n[why] += 1
    for c, (nd, h, t) in o[1].items():                                      # ETF：個股頁首不寫漲跌停，也沒有「前 5 個交易日」
        P = json.loads(SRC(f"site/data/etfp/{c}.json"))
        if nd or h or "前 5 個交易日" in t or (P["prices"]["c"][-1] is None or P.get("nx") and P["nx"][0]["d"] == L["nd"] or c[-1] in "LRU") == bool(limits(t)[0]):      # 第 197 輪：槓反、期貨 ETF 不計算
            return False
    print("  全市場：" + "、".join(f"{k} {v}" for k, v in n.items()) + f"；ETF {len(o[1])} 檔")
    return n["價格"] > 1000


def check_cases(tools=TOOLS, stk=STK):
    """固定例子：除權息、沒有成交、新上市（有、沒有公司資料）、第 5 天、改過參考價。"""
    days = ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"]
    f = lambda n, c=50, **k: {"name": "甲", "market": "TWSE", "prices": {"d": days[-n:], "c": [50.0] * (n - 1) + [c]}, **k}
    F = {"1001": f(5, co={"l": "2000-01-01"}, nx=[{"d": "2026-12-28", "t": "息", "c": 1}]), "1002": f(5, None, co={"l": "2000-01-01"}), "1003": f(4, co={"l": "2026-12-21"}),
         "1004": f(3), "1005": f(5), "1009": f(5, co={"l": "2000-01-01"}, nx=[{"d": "2026-12-28", "t": "權", "c": 0, "sr": 0.07, "sp": 300}]), "1006": f(5, co={"l": "2000-01-01"}, nx=[{"d": "2026-12-29", "t": "息", "c": 1}]), "1007": f(2, co={"l": "2000-01-01"}), "1008": f(5, co={"l": "2026-12-18"})}
    o = node("const ROOT = '', FILES = %s; App.latest = { date: '2026-12-24', nd: '2026-12-28', stocks: %s, etfs: { rows: { '0099': { n: '乙' } } } }; FILES['0099'] = FILES['1004'];"
             % (json.dumps(F), json.dumps({c: {"n": "甲"} for c in F})) + page(stk) + """
      const o = []; for (const c of Object.keys(FILES).sort()) o.push([c, ...head(FILES[c], c === '0099'), await tool(c, {})]);
      return [o, await tool('1001', { ref: '49', b: '54' }), await tool('1001', { b: '56', s: '40' }), await tool('1006', { b: '56', s: '40' })];""", tools)
    if o is None:
        return True
    if o == "ERR":
        return False
    R, own, out, far = o
    T = {r[0]: r[3] for r in R}
    px = "下一交易日漲停 55.0、跌停 45.00（參考價 12/24 收盤 50，±10%）"
    return ([r[1] for r in R] == [0, 0, 0, 4, 3, 0, 0, 0, 5, 0] and [bool(re.search("漲停", r[2])) for r in R] == [False] * 5 + [True] * 4 + [False]
            and "|下一交易日 12/28 除權息，不是以收盤價計算漲跌停；參考價見「除權息」分頁|" in T["1001"] and "參考價另計" not in T["1001"]
            and "|下一交易日 12/28 除權息，不是以收盤價計算漲跌停；參考價請看官方公告|" in T["1009"]                     # QA164-1：現金增資，除權息分頁算不出來
            and "|12/24 沒有成交，下一交易日的參考價不一定是 12/23 收盤，不計算漲跌停|" in T["1002"]
            and "|上市（櫃）第 4 個交易日，前 5 個交易日沒有漲跌幅限制|" in T["1003"] and "第 3 個交易日，前 5" in T["1004"]
            and not any(limits(T[c])[0] for c in ("1001", "1002", "1003", "1004")) and all(px in T[c] for c in ("1005", "1006", "1007", "1008")) and px.replace("55.0", "55.00") in T["0099"]
            and "漲停 53.9、跌停 44.10（參考價 49，±10%）" in own and "買價超出漲跌停範圍" in own and "|12/28 除權息，參考價另計|" in own   # 自己填參考價就照算
            and "超出漲跌停範圍" not in out and "買價超出漲跌停範圍" in far and "賣價超出漲跌停範圍" in far and "|12/29 除權息，參考價另計|" in far)


# ── R958：賣方實收；一般股、ETF、債券 ETF、存託憑證，整股與零股，最低手續費 20 元，另外用 Decimal 算一遍 ──
def money(x):
    return f"{x:,.2f}" if x % 1 else f"{int(x):,}"


def check_net(tools=TOOLS):
    rnd = random.Random(164)
    C = [("s", "2120", 2000, "10"), ("s", "33.45", 5, "10"), ("s", "0.5", 10, "10"), ("e", "102.35", 1000, "6.5"), ("b", "28.11", 7000, "2.8"), ("b", "28.11", 30, "10"), ("d", "6.14", 1357, "10")]
    C += [(rnd.choice("sebd"), str(D(rnd.randint(100, 300000)) / 100), rnd.choice([1, 3, 999, 1000, 1357, 20000]), rnd.choice(["10", "6", "2.8", "0.65"])) for _ in range(200)]
    rate = {"s": D("0.003"), "e": D("0.001"), "b": D(0), "d": D("0.001")}
    fl = lambda x: x.quantize(D(1), rounding=ROUND_FLOOR)
    o = node("""return %s.map(([k, p, n, d]) => [tlDtOut({ mode: 'g', dir: 'b', k, b: '30', s: p, n: String(n), ref: '', d, m: '20' }, null, '%s'),
      tlAcOut({ k, r: '1', p0: '30', n0: String(n), d, m: '20', mo: '1', cur: p }, null, '%s')]).concat([[tlDtOut({ mode: 'dt', dir: 'b', k: 's', b: '100', s: '101', n: '1000', ref: '', d: '10', m: '20' }, null, '%s')],
      [tlDtOut({ mode: 'g', dir: 'b', k: 's', b: '100', s: '', n: '1000', ref: '', d: '10', m: '20' }, null, '%s')]]);""" % (json.dumps(C), *[TODAY] * 4), tools)
    if o is None:
        return True
    if o == "ERR":
        return False
    for (k, p, n, d), (a, b) in zip(C, o):
        fee = lambda q, mn: max(D(mn), fl(D(p) * q * D("0.001425") * D(d) / 10))
        one = D(p) * n - fee(n, 20) - fl(D(p) * n * rate[k])
        lots = [(q, m) for q, m in ((n - n % 1000, 20), (n % 1000, 1)) if q]
        two = D(p) * n - sum(fee(q, m) + fl(D(p) * q * rate[k]) for q, m in lots)
        if [_row(a, "賣方實收"), _row(b, "賣方實收")] != [money(one) + " 元", money(two) + " 元"]:
            return False
    order = [re.findall(r"<th>(證交稅|賣方實收|淨損益|未實現損益)</th>", x) for x in o[0]]
    return _row(o[0][1], "賣方實收") == "4,221,238 元" and order == [["證交稅", "賣方實收", "淨損益"], ["證交稅", "賣方實收", "未實現損益"]] and "賣方實收" not in o[-2][0] + o[-1][0]


# ── R959：折扣填 1 以下提醒單位，不擋、不改值；兩頁都有 ──
def check_low(tools=TOOLS):
    o = node("""const t = d => tlLow({ d }).replace(/<[^>]+>/g, ''), st = { mode: 'g', dir: 'b', k: 's', b: '100', s: '101', n: '1000', ref: '', d: '0.65', m: '20', r: '1', p0: '30', n0: '1000', mo: '1' };
      return [['0.65', '0.6', '0.28', '0.05', '1', '1.01', '6.5', '10', '0', '-1', '', 'x', '0.655'].map(t), ['dt', 'ac'].map(k => TL_VIEW[k][2](st, null, '2026-12-25')), st.d];""", tools)
    return o is None or o != "ERR" and o[0] == ["0.65 折 = 手續費原價的 6.5%。如果是 65 折，請填 6.5", "0.6 折 = 手續費原價的 6%。如果是 6 折，請填 6", "0.28 折 = 手續費原價的 2.8%。如果是 28 折，請填 2.8",
                                              "0.05 折 = 手續費原價的 0.5%", "1 折 = 手續費原價的 10%。如果是不打折，請填 10"] + [""] * 8 \
        and all(h.startswith('<div class="flow-note">0.65 折') and h.count("flow-note") == 1 and "tl-kv" in h for h in o[1]) and o[2] == "0.65"


# ── R955：標籤 ──
def check_label(tools=TOOLS):
    o = node("return tlDvOut({ mk: 'l', k: 's', p: '43.5', c: '2.5', s: '0', n: '1000', cost: '', y1: '' }, null);", tools)
    return o is None or _row(o, "除權息當天漲跌停") == "漲停 45.10、跌停 36.90" and "下一交易日" not in o


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (TOOLS + STK + readme).splitlines() if "第 164 輪" in x)
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("tools.js", "stock.js")) and "- 第 164 輪" in readme
            and "python3 tests/test_iter164.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_market, check_cases, check_net, check_low, check_label, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("tools.js?v=", "tools.js?v=0"))
    L = []
    if T34._node("console.log(1)") is not None:
        L = [("照樣用收盤算", check_cases, "ref > 0 && !why && !(I && I.lr) ?", "ref > 0 ?"), ("全市場照樣用收盤算", check_market, "ref > 0 && !why && !(I && I.lr) ?", "ref > 0 ?"),
             ("改過參考價也不算", check_cases, "why = rd && I.why || ''", "why = I && I.why || ''"), ("沒看成交", check_market, "不計算漲跌停' : i < P.d.length - 1 ?", "不計算漲跌停' : 0 ?"),
             ("現金增資也叫人看除權息分頁", check_cases, "tlNx(d.nx[0])[0] ?", "1 ?"), ("沒看新上市", check_cases, "nw && nw < 5 ?", "0 ?"), ("第 5 天還不寫", check_cases, "nw && nw < 5 ?", "nw && nw <= 5 ?"), ("沒看除權息", check_market, "d.nx && d.nx[0].d === L.nd ?", "0 ?"),
             ("不管哪天除權息", check_cases, "d.nx && d.nx[0].d === L.nd ?", "d.nx ?"), ("沒有公司資料當作舊股", check_cases, ": !e && D.length < 5)", ": false)"),
             ("ETF 也當作新上市", check_cases, ": !e && D.length < 5)", ": D.length < 5)"), ("除權息寫兩次", check_cases, " && !why.includes('除權息')", ""),
             ("實收沒扣稅", check_net, "(r.sf + r.tax) * 100", "r.sf * 100"), ("實收扣到買方手續費", check_net, "(r.sf + r.tax) * 100", "(r.bf + r.tax) * 100"), ("當沖也寫實收", check_net, "(dt ? '' : tlRow('賣方實收'", "(0 ? '' : tlRow('賣方實收'"),
             ("平均成本頁寫成出售金額", check_net, "tlY(Number(S.net))", "tlY(Number(S.sa))"), ("1 折不提醒", check_low, "c > 0 && c <= 100", "c > 0 && c < 100"), ("都提醒", check_low, "c > 0 && c <= 100", "c > 0"),
             ("平均成本頁沒提醒", check_low, "tlLow(st) + tlAcOut", "tlAcOut"), ("標籤照舊", check_label, "'除權息當天漲跌停'", "'下一交易日漲跌停'")]
        if not any((json.loads(p.read_text(encoding="utf-8")).get("nx") or [{}])[0].get("d") == json.loads(SRC("site/data/latest.json"))["nd"] for p in (ROOT / "site/data/stocks").glob("*.json")):
            L = [x for x in L if x[0] != "沒看除權息"]                        # 第 260 輪 R1371：下一交易日沒有股票除權息時，全市場看不出差別（固定例子另有反證）
    for name, f, a, b in L:
        assert TOOLS.count(a) == 1, (name, TOOLS.count(a))
        assert not f(TOOLS.replace(a, b)), name
    if L:
        a = "tlNewDay(P.d, data.co?.l, E)"
        assert STK.count(a) == 1 and not check_cases(   # 第 218 輪：市場上不一定有缺公司資料的新股，只用固定例子反證
            stk=STK.replace(a, "tlNewDay(P.d, data.co?.l, true)"))
    print(f"  反證 {len(L) + 4} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter164 OK")
