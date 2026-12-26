"""第 152 輪測試（不連網、不連資料庫）：A148-1 除權息試算照預告原值計算；A148-2 買方應付；A148-4 即將除息標籤的金額；A148-6 搜尋別名；
A148-7 個股頁 52 週最大跌幅與年化波動；A148-8 搜尋框提示；B148-4 殖利率下的「近一年」。
實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter152.py"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock import export  # noqa: E402
import test_iter28 as T28  # noqa: E402
import test_iter34 as T34  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter122 as T122  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, TOOLS, STK, CMP, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/tools.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md", "twstock/export.py"))
_grab = T28._grab
CENT = D("0.01")


def node(js):
    return T56._node("(async () => { try { console.log(JSON.stringify(await (async () => {" + js + "})())); } catch (e) { console.log(JSON.stringify('ERR ' + e.message)); } })();")


# ── R846：試算頁照預告原值（最多 8 位小數）計算；自己填的最多 6 位 ──
def tl(js, tools=TOOLS):
    return node(T34.HELPERS + "\nconst window = {}, App = {};\n" + tools + """
const dv = (d, x) => { const [o, h] = tlDvLoad(d, false), st = { p: '10', n: '1000', k: 's', ...o, ...x }, t = tlDvOut(st, { dvh: h }).replace(/<br>/g, ' ').replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|');
  const g = k => (t.match(k + '\\\\|([^|]+)') || [])[1]; return { c: o.c, y1: o.y1, h, t, ref: g('除權息參考價'), cash: g('可領現金股利'), pct: g('本次現金股利 ÷ 前收') }; };
""" + js)


def check_nx(tools=TOOLS):
    o = tl("""const d = (c, m) => ({ market: m || 'TWSE', prices: { d: ['2026-12-24'] }, dv: [{ d: '2026-06-24', t: '息', c: 4.199087 }], nx: [{ d: '2026-12-28', t: '息', c }] });
      return [dv(d(4.79945863, 'TPEx'), { p: '102', n: '1000000' }), dv(d(1.0000004)), dv(d(1.0000004), { c: '1' }), dv(d(4.79945863), { c: '4.7994587' }), dv(d(4.79945863), { c: '4.799459', n: '1000000' }), dv(d(1.123456789))];""", tools)
    if o is None:
        return True
    a, b, c, m, r, z = o
    return (a["c"] == "4.79945863" and a["cash"] == "4,799,458 元" and a["ref"] == "97.20" and a["pct"] == "4.71%" and a["h"][0].startswith("已帶入 12/28 除息的預告股利（櫃買中心")
            and b["ref"] == "8.99" and c["ref"] == "9.00"                     # 上市捨去：先四捨五入到 6 位以下的寫法會多 1 分
            and "小數最多 6 位" in m["t"] and r["cash"] == "4,799,459 元"        # 自己填的照舊
            and z["c"] == "4.199087" and "超過 8 位小數" in "".join(z["h"]))


def test_nx():
    assert check_nx()


def test_real_nx():
    """實際資料：每一檔預告的帶入金額、可領、參考價和自選「估計可領」一致；每一檔近一年股利合計重算相同。"""
    L = json.loads(SRC("site/data/latest.json"), parse_float=str)
    X = {f.stem: json.loads(f.read_text(encoding="utf-8"), parse_float=str) for k in ("stocks", "etfp") for f in sorted((ROOT / "site/data" / k).glob("*.json"))}
    if not X:
        return
    F = {c: {"market": x["market"], "prices": {"d": [x["prices"]["d"][0], x["prices"]["d"][-1]]}, "p": next((v for v in reversed(x["prices"]["c"]) if v is not None), None),
             "dv": x.get("dv") or [], "nx": x.get("nx") or []} for c, x in X.items() if x.get("dv") or x.get("nx")}
    J = re.sub(r'"(-?\d+\.\d+)"', r"\1", json.dumps(F, ensure_ascii=False))     # 金額照檔案裡的寫法給 node
    N = [1, 999, 1000, 123457, 1000000]
    w = re.search(r"tlBig\(String\(x\), 8\)|BigInt\(H\[c\]\[0\]\) \* q / 10n \*\* 8n", APP)
    assert w
    o = tl("const F = " + J + ", N = " + json.dumps(N) + """, out = {};
      for (const c in F) { const d = F[c], n = (d.nx || [])[0]; out[c] = { y1: tlDvLoad(d, false)[0].y1, c: tlDvLoad(d, false)[0].c, r: n && n.c > 0 && !n.sr && d.p ? N.map(q => { const r = dv(d, { p: String(d.p), n: String(q) }); return [r.ref, r.cash, fmt(Number(BigInt(q) * tlBig(String(n.c), 8) / 10n ** 8n)) + ' 元']; }) : null }; }
      return out;""")
    if o is None:
        return
    assert isinstance(o, dict), o
    k = 0
    for c, d in F.items():
        t0 = (date.fromisoformat(d["prices"]["d"][-1]) - timedelta(365)).isoformat()
        y = [D(str(v["c"])) for v in d["dv"] if v["d"] > t0 and v["t"] in ("息", "權息") and v.get("c") is not None]
        assert (D(o[c]["y1"]) if o[c]["y1"] else None) == (sum(y) if y else None), (c, o[c]["y1"], y)
        if not o[c]["r"]:
            continue
        n, P, tw = d["nx"][0], D(str(d["p"])), d["market"] != "TPEx"
        C, s = D(str(n["c"])), D(str(n.get("s") or 0))
        assert D(o[c]["c"]) == C and D(str(L["nx"][c][2])) == C, c
        ref = ((P - C) / (1 + s / 1000)).quantize(CENT, ROUND_DOWN if tw and not s else ROUND_HALF_UP)
        for q, (r, cash, watch) in zip(N, o[c]["r"]):
            assert r == f"{ref:,.2f}" and cash == watch == f"{int(C * q):,} 元", (c, q, r, ref, cash, watch)
        k += 1
    print(f"  預告金額 {k} 檔、近一年股利 {len(F)} 檔相符")


# ── R848：交易成本頁沒有填賣價時寫買方應付 ──
def check_pay(tools=TOOLS):
    o = node(T34.HELPERS + "\nconst window = {}, App = {};\n" + tools + """
      const f = x => tlDtOut({ mode: 'g', dir: 'b', k: 's', b: '225', s: '', n: '1000', ref: '', d: '10', m: '20', ...x }, null, '2026-12-25').replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|').match(/買方應付\\|[^|]*\\|[^|]*/)?.[0] || '';
      return [f({}), f({ s: '230' }), f({ mode: 'dt' }), f({ mode: 'dt', dir: 's', s: '225', b: '' }), f({ b: '10.05', n: '3' }), f({ d: '6', m: '1' }), f({ b: '' })];""")
    return o is None or o == ["買方應付|225,320 元|含手續費 320 元", "", "", "", "買方應付|50.15 元|含手續費 20 元", "買方應付|225,192 元|含手續費 192 元", ""]


# ── R849：即將除息標籤的金額 ──
def check_tag(stk=STK):
    o = node("\n".join(_grab(APP, n) for n in ("fmt", "esc", "md", "nxKind")) + "\n" + "\n".join(_grab(stk, n) for n in ("dfmt", "nxText", "nxTag")) + """
      const f = (n, e) => nxTag([n], '1', e).replace(/<[^>]+>/g, '');
      return [f({ d: '2027-01-05', t: '息', c: 24.5 }), f({ d: '2026-12-28', t: '息', c: 4.79945863 }), f({ d: '2026-12-28', t: '息', c: 0.4 }, true), f({ d: '2026-12-28', t: '息', c: null }, true), f({ d: '2026-12-29', t: '權', c: 0, sr: 0.1 }), f({ d: '2026-12-10', t: '權息', c: 1, s: 50 }), nxTag(null, '1')];""")
    return o is None or o == ["即將除息 01/05・每股 24.5 元", "即將除息 12/28・每股 4.7995 元", "即將除息 12/28・每單位 0.4 元", "即將除息 12/28", "即將除權（現金增資） 12/29", "即將除權息 12/10・現金每股 1 元", ""]


# ── R850：搜尋別名（都接在原有結果的後面）──
SYN = {"風險": ["#/help/mdd"], "放空": ["#/help/margin"], "做空": ["#/help/margin"], "財報": ["#/help/eps"], "季報": ["#/help/eps"], "定期定額": ["#/tools/cp"], "槓桿": ["#/etf"], "反向": ["#/etf"], "低軌衛星": ["#/bubble"],
       "太空": ["#/bubble"], "科技": ["#/bubble"], "複利": ["#/tools/cp"], "自選": ["#/watch"], "隔日沖": []}


def check_syn(app=APP):
    o = T122.run(f"""LAT.groups = {{ chain: [{{ name: '太空衛星科技' }}] }}; const A = tab(), r = {json.dumps(list(SYN), ensure_ascii=False)}.map(A.type);
      const go = q => {{ A.type(q); A.key('ArrowDown'); A.key('Enter'); return [A.out.hash, store.get('tw.etfKind'), store.get('tw.focus')]; }}; return [...r, go('槓桿'), go('低軌衛星')];""", app)
    f = _grab(app, "setupSearch")
    return (o is None or o == [*SYN.values(), ["#/etf", "lr", None], ["#/bubble", "lr", "太空衛星科技"]]) and f.index("  SYN.push(") > f.index("  PAGES.push(...(typeof") and f.rindex("PAGES.push(") > f.index("  SYN.push(")


# ── R852：個股頁 52 週最大跌幅、年化波動和比較頁相同 ──
def check_risk(stk=STK):
    o = node("const window = {}, App = {}, sgn = v => v;\n" + _grab(APP, "fmt") + "\n" + _grab(stk, "adjFactors") + "\n" + _grab(stk, "riskLine") + "\n" + CMP.split("// ─── 畫面")[0].replace("'use strict';", "") + """
      const D = [...Array(400)].map((_, i) => new Date(Date.UTC(2025, 10, 1) + i * 864e5).toISOString().slice(0, 10)), v = D.map((_, i) => 100 + 10 * Math.sin(i / 9) + i % 3), ix = { d: D, TAIEX: v.map(x => x * 2 + 5) };
      const run = async (x, bad) => { delete App.cmpIx; let h = ''; globalThis.getJSON = async () => { if (bad) throw 1; return ix; };
        await riskLine({ querySelector: () => ({ insertAdjacentHTML: (w, s) => { h += w + s.replace(/<[^>]+>/g, ''); } }) }, 'A', x); return h; };
      const all = { ev: [{ d: D[300], p: 100, r: 50 }], prices: { d: D, c: v.map((x, i) => i < 300 ? x : x / 2) } }, cut = (a, b) => ({ ev: [], prices: { d: D.slice(a, b), c: v.slice(a, b) } });
      const X = cmpCalc(ix, [{ c: 'A', d_: D, adj: cmpAdj(all) }], 'w'), n = (k, f) => k + ' ' + fmt(cmpR(f(X.rows[0])), 2) + '%（加權指數 ' + fmt(cmpR(f(X.ix)), 2) + '%）　';
      const few = { ev: [], prices: { d: D, c: v.map((x, i) => i < 45 || i > 395 ? x : null) } };
      return [await run(all) === 'afterend' + n('52 週最大跌幅', s => s.dd[0]) + n('年化波動', s => s.vol) + '名詞說明 →', X.rows[0].dd[0] > -25, await run(cut(200)), await run(few), await run(all, 1)];""")
    return (o is None or o == [True, True, "", "", ""]) and "if (pfh) riskLine(pfh.closest('section'), code, data);" in stk


# ── R853、R854：近一年現金股利 ÷ 收盤 ──
def check_dy1(src=EXP):
    f, t = T56._fn(export, src, "dy_year"), date(2026, 12, 24)
    dv = lambda *a: [{"d": d, "t": "息", "c": c} for d, c in a]
    of = lambda *a: [{"d": date.fromisoformat(d), "t": "息"} for d in a]
    two, l0 = dv(("2026-06-30", 16.964257), ("2026-12-15", 60.47193)), date(2010, 1, 1)
    was = of("2025-06-30", "2025-12-16", "2026-06-30", "2026-12-15")
    g = lambda d=two, o=was, ev=(), c=1610.0, dy=1.44, li=l0: f(d, o, list(ev), c, dy, li, t)
    return ([g(), g(dy=4.6), g(dy=4.18), g(dy=6.98), g(dy=0.0)] == [4.81, None, 4.81, 4.81, 4.81]                       # 差 0.21 不寫；差 0.63（剛過 15%）、反方向、官方為 0 都寫
            and g(dy=4.19) is None and g(c=6453.0, dy=1.0) is None                                                 # 差 0.62 不到 15%；差 20% 但只有 0.2
            and g(o=was[1:]) is None and g(o=was[1:], dy=6.98) == 4.81                                             # 比前一年多次：較高不寫、較低寫
            and g(o=of("2025-03-01") + was) == 4.81 and g(o=of("2025-03-01") + was, dy=6.98) is None               # 比前一年少次：較高寫、較低不寫
            and [g(ev=[{"d": d, "t": k}]) for d, k in (("2026-05-01", "減"), ("2025-12-24", "面"), ("2025-12-23", "權"), ("2026-06-30", "息"))] == [None, None, 4.81, 4.81]
            and g(li=date(2026, 1, 5)) is None and g(li=None) is None and g(d=[]) is None and g(dy=None) is None and g(d=two + [{"d": "2026-07-01", "t": "權息", "c": None}]) is None
            and "dy1" in export.SCREEN_KEYS)


def check_cell(app=APP):
    m = re.search(r"dy: (\['殖利率', .*?\])," + r"   // 第 83 輪", app)
    o = m and node(_grab(app, "fmt") + "\nconst f = " + m[1] + "[2]; return [f(1.44, { dy1: 4.81 }), f(1.44, { dy1: null }), f(1.44, {}), f(1.44, { dyk: 2 })].map(s => s.replace(/<[^>]+>/g, '|'));")
    return bool(m) and (o is None or o == ["1.44%|近一年 4.81%|", "1.44%", "1.44%", "1.44%|股本變動|"]) and app.count("DY1_NOTE") == 4


def check_files(html=HTML, readme=README):
    V = {f: hashlib.sha1(SRC("site/" + f).encode()).hexdigest()[:8] for f in ("app.js", "stock.js", "tools.js", "help.js")}
    return (all(f"{f}?v={v}" in html for f, v in V.items()) and 'placeholder="股票、族群、名詞"' in html and 'aria-label="搜尋股票、族群、名詞"' in html
            and readme.count("python3 tests/test_iter152.py ") == 1 and readme.count("- 第 152 輪") == 1)


def test_pay_tag():
    assert check_pay() and check_tag()


def test_syn():
    assert check_syn()


def test_risk():
    assert check_risk()


def test_dy1():
    assert check_dy1() and check_cell()


def test_files():
    assert check_files()


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("股票、族群、名詞", "股票"))
    L = [("先四捨五入到 6 位", check_nx, TOOLS, "o.c = o.cx = String(n.c);", "o.c = o.cx = String(Math.round(n.c * 1e6) / 1e6);"), ("自己填的也收 8 位", check_nx, TOOLS, "st.c === st.cx ? 8 : 6", "8"),
         ("可領單位錯", check_nx, TOOLS, "cash = n * C / (U * 100n)", "cash = n * C / 1000000n"), ("9 位也帶入", check_nx, TOOLS, "tlBig(String(n.c), 8) === null", "tlBig(String(n.c), 9) === null"),
         ("當沖也寫應付", check_pay, TOOLS, "  else if (!dt) { const a", "  else { const a"), ("應付沒加手續費", check_pay, TOOLS, "tlY(a + f * 100)", "tlY(a)"), ("待公告也寫金額", check_tag, STK, "${nx[0].c > 0 ? `・", "${nx[0].t ? `・"),
         ("ETF 寫每股", check_tag, STK, "每${etf ? '單位' : '股'} ${dfmt(nx[0].c)}", "每股 ${dfmt(nx[0].c)}"), ("配息同時配股沒註明", check_tag, STK, "nx[0].t === '息' ? '' : '現金'", "''"),
         ("別名連錯", check_syn, APP, "['mdd', '風險']", "['kd', '風險']"), ("族群重複", check_syn, APP, "!p[5] || (p[7] == null ? p[2].startsWith(q)", "!p[5] || (p[7] == null ? 1"), ("沒有切到產業鏈", check_syn, APP, "...gk && { gk, t", "...gk && { t"),
         ("不滿 52 週也寫", check_risk, STK, "!X.late.length && ", ""), ("天數太少也寫", check_risk, STK, " && r.vol != null", ""), ("沒有還原", check_risk, STK, "adj: cmpAdj(data)", "adj: data.prices.c"), ("換成今年以來", check_risk, STK, "}], 'w')", "}], 'y')"),
         ("門檻沒有 0.3", check_dy1, EXP, "max(0.3, 0.15 * dy)", "0.15 * dy"), ("門檻沒有 15%", check_dy1, EXP, "max(0.3, 0.15 * dy)", "0.3"), ("次數不看", check_dy1, EXP, " and more * (r - dy) <= 0", ""), ("股本變動也算", check_dy1, EXP, ' or any(e["t"] != "息" and n(e["d"]) <= 365 for e in ev)', ""),
         ("未滿一年也算", check_dy1, EXP, " or n(listed) < 365", ""), ("沒寫近一年", check_cell, APP, "x.dy1 != null ? `", "0 ? `")]
    has = node("return 1;") is not None
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        assert not has or not f(src.replace(a, b)), name
    print(f"  反證 {len(L)} 項都會失敗")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print("OK", n)
