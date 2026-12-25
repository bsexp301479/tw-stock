"""第 172 輪測試（不連網、不連資料庫）：前一天沒有成交的漲跌與停牌股的天數（U169-B1～B3，R1020～R1027）。
B1 上市 ETF 和上次成交比（除息、分割、恢復交易同時發生）；B2 昨收與官方參考價；B3 外資持股比率、當沖比率用市場交易日。最後的 test_contrast 把原始碼改壞（反證）。
執行：python3 tests/test_iter172.py"""
import hashlib
import json
import sys
from datetime import date as D
from decimal import Decimal as X
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter156 as T156  # noqa: E402
from twstock import export  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, CMP, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md"))
DATA = ROOT / "site" / "data"
_grab, _node, _fn = T56._grab, T56._node, T56._fn
DAYS = [D(2026, 12, n) for n in (18, 21, 22, 23, 24)]
P = lambda *a: [None if x is None else X(str(x)) for x in a]


def _ns(src, *names):
    """把改過的 export 函式放進同一個命名空間執行（函式互相呼叫）。"""
    ns = dict(vars(export))
    for n in names:
        exec(T52._grab_py(src, n), ns)
    return ns


def check_changes(src=EXP):
    """B1：造資料，每一種同時發生的情形。(收盤, 官方漲跌, 除息, 市場) → (漲跌, rel, gx)。"""
    ns = _ns(src, "etf_gaps", "_last_px", "etf_changes")

    def run(c, ch, ev=(), m="TWSE"):
        c, ch = P(*c), P(*ch)
        ev = [(DAYS[i], X("30"), X(str(r)), X("0.5")) for i, r in ev]
        gx = ns["etf_gaps"](DAYS, c, ch, m)
        chs, rel = ns["etf_changes"](DAYS, c, ch, m, ev, gx)
        return chs, [i for i, r in enumerate(rel) if r], [str(r) for r in rel if r], [int(g[-2:]) for g in gx]
    nt = lambda last, off, **k: run((30, 31, 31.59, None, last), (0, 1, 0.59, None, off), **k)
    return (nt(29.8, 0) == ([0, 1, 0.59, None, -1.79], [4], ["2026-12-22"], [])                              # 00852L 的情形
            and nt(31.59, 0) == ([0, 1, 0.59, None, 0], [4], ["2026-12-22"], [])                            # 同價：0，仍註明比較日
            and nt(29.8, 0, m="TPEx") == ([0, 1, 0.59, None, 0], [], [], [])                                # 上櫃照官方值
            and nt(29.8, -1.2) == ([0, 1, 0.59, None, -1.2], [], [], [])                                    # 官方有比價 → 照官方
            and nt(31.2, 0, ev=[(3, 31.09)]) == ([0, 1, 0.59, None, 0.11], [], [], [])                      # 除息那天沒有成交 → 和參考價比
            and nt(31.2, 0, ev=[(4, 31.09)]) == ([0, 1, 0.59, None, 0], [], [], [])                         # 當天除息 → 不比價（照官方 0）
            and nt(31.2, 0, ev=[(2, 30.5)])[0][4] == -0.39                                                  # 上次成交當天的除息不算在中間
            and nt(7.8, 0) == ([0, 1, 0.59, None, None], [], [], [24])                                      # 分割、官方不比價
            and nt(8.1, 0.2) == ([0, 1, 0.59, None, 0.2], [], [], [24])                                     # 分割、官方和參考價比
            and run((30, None, None, 29, 29.5), (0, None, None, 0, 0.5)) == ([0, None, None, -1, 0.5], [3], ["2026-12-18"], [])
            and run((None, None, 30, 30, 28), (None, None, 0, 0, 0)) == ([None, None, 0, 0, None], [], [], [24]))   # 前一天有成交：照舊推測調整


def check_split(src=EXP):
    """分割前一天沒有成交：換算倍數、含息報酬都用上次成交的收盤。"""
    ns = _ns(src, "etf_gaps", "_last_px", "etf_splits", "etf_perf")
    c, ch = P(40, 40, 40, None, 10.2), P(0, 0, 0, None, "0.2")
    gx = ns["etf_gaps"](DAYS, c, ch, "TWSE")
    try:
        sp = ns["etf_splits"]("00XX", {"d": [str(d) for d in DAYS], "c": [40, 40, 40, None, 10.2], "ch": [0, 0, 0, None, 0.2]}, gx, set())
        seen = []
        ns["stock_perf"] = lambda d_, adj, *a: seen.extend(adj)
        ns["etf_perf"]([(d, None, None, None, x, 0, y) for d, x, y in zip(DAYS, c, ch)], "TWSE", (), DAYS, {}, DAYS[0])
    except (TypeError, IndexError):
        return False
    return gx == ["2026-12-24"] and sp == [(DAYS[4], 4, 1)] and [x and round(x, 2) for x in seen] == [10, 10, 10, None, 10.2]


def check_wire(src=EXP):
    """etfp 的 ch 與 latest.json 的 ETF 列同一個來源；官方值相同時不覆蓋。"""
    a = src.index("            e_ch, e_rel = etf_changes(")
    seg = "\n".join(l[12:] for l in src[a:src.index("            if she_d: ", a)].splitlines())

    def run(c, off, ev=(), m="TWSE"):
        rows = [(d, None, None, None, x, 1000, y) for d, x, y in zip(DAYS, P(30, 31, 31.59, None, c), P(0, 1, 0.59, None, off))]
        E = export.etf_export("00XX", "x", m, rows, {}, {}, None, None, None, None, ev)
        ns = dict(vars(export), epx={"00XX": rows}, eev={"00XX": ev}, E=E, m=m, code="00XX", edv={"00XX": {"dvd": "d"}})
        exec(seg, ns)
        r = export.etf_block({m: (DAYS[4], [("00XX", "x", rows[4][4], rows[4][6], 1000, 1)])}, {}, None, ns["edv"])["rows"]["00XX"]
        return E["prices"]["ch"][4], r["ch"], r["p"], r.get("rel")
    return (run(29.8, 0) == (-1.79, -1.79, -5.67, "2026-12-22") and run(29.8, 0, m="TPEx") == (0, 0, 0, None) and run(7.8, 0) == (None, 0, 0, None)
            and run(31.2, 0, [(DAYS[3], X("31.59"), X("31.09"), X("0.5"))]) == (0.11, 0.11, 0.35, None) and run(29.8, "-1.2")[1] == -1.2)


def check_list(app=APP):
    """ETF 列表與自選 ETF 表：有 rel 時註明比較日（同股票的 pctCell）。"""
    s = "${r.rel ? ` rel\" title=\"相對 ${md(r.rel)} 收盤（前一交易日無成交）` : ''}\">"
    o = _node("\n".join(_grab(app, n) for n in ("fmt", "sgn", "cls", "md", "EX_TIP", "etfPct")) + """
const r = { c: 29.8, ch: -1.79, p: -5.67, rel: '2026-12-22' };
console.log(JSON.stringify([etfPct(r, '2026-12-24'), etfPct({ ...r, rel: undefined }, '2026-12-24')]));""")
    return app.count(s) == 2 and "BigInt(Math.round(x.ch * 100)) * BigInt(h[0])" in app and (o is None or o == [
        '<td class="num dn rel" title="相對 12/22 收盤（前一交易日無成交）">-5.67%</td>', '<td class="num dn">-5.67%</td>'])


def check_head(stk=STK):
    """B2 頁首：昨收寫上次成交的收盤，另寫參考價；參考價相同、上市（rel）、有除息時不寫。"""
    s2 = stk.replace("P.d[last", "P.d[2").replace("P.c[last - 1]", "P.c[1]").replace("lt !== last", "lt !== 2")
    px = lambda a, b: {"prices": {"d": ["2026-12-21", "2026-12-22", "2026-12-23"], "c": [a, None, b]}, "ev": []}
    h = lambda d, s: T156._head(s2, d, s)
    a = h(px(22, 22.4), {"ch": 0, "p": 0, "c": 22.4})
    if a is None:
        return True
    b, r, e = h(px(22, 22.4), {"ch": 0.4, "p": 1.82, "c": 22.4}), h(px(59, 58), {"ch": -1, "p": -1.7, "c": 58, "rel": "2026-12-21"}), \
        h({"prices": px(20, 19.8)["prices"], "dv": [{"d": "2026-12-22", "t": "息", "c": 0.5, "p": 20, "r": 19.5}], "gx": []}, {"ch": 0.3, "p": 1.5, "c": 19.8})
    return ("ERR" not in (a, b, r, e) and a[1:3] == ["22", "前一交易日沒有成交，漲跌是和官方參考價 22.4 比，不是和 12/21 收盤 22 比"] and b[1:3] == ["22", ""] and r[1:3] == ["59", ""]
            and e[1:3] == ["20", "12/22 除息，漲跌是和參考價 19.5 比，不是和昨收 20 比"])


def check_kline(stk=STK, cmp=CMP):
    """K 線：漲跌真的等於和上次成交的差才寫「相對」，否則寫官方參考價；分割前一天沒有成交也換算。"""
    o = _node("const EV_LABEL = {};\n" + "\n".join([_grab(cmp, "cmpEvents"), _grab(stk, "adjFactors"), _grab(stk, "aggregate")]) + """
const D = ['2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'];
const run = (market, c, ch, x = {}, adj = false) => { const P = { d: D, o: c, h: c, l: c, c, v: c.map(v => v ? 5 : 0), ch }, r = aggregate({ market, prices: P, ...x }, '日', adj).pop(); return [r.ch, r.rel, r.rp && Math.round(r.rp * 100) / 100, r.gx, aggregate({ market, prices: P, ...x }, '日', adj)[0].c]; };
const c = [30, 31, 31.59, null, 29.8], h = [0, 1, .59, null, -1.79], g = { gx: ['2026-12-24'] };
console.log(JSON.stringify([run('TWSE', c, h), run('TPEx', c, [0, 1, .59, null, .3], { ev: [] }), run('TPEx', c, h, { ev: [] }), run('TWSE', c, [0, 1, .59, null, .3], { dv: [{ d: D[3], t: '息', p: 31.59, r: 29.5 }] }), run('TWSE', [40, 40, 40, null, 10.2], [0, 0, 0, null, .2], g, true), run('TWSE', c, [0, 1, .59, null, .3])]));""")
    return o is None or o == [[-1.79, "2026-12-22", None, "", 30], [0.3, None, 29.5, "", 30], [-1.79, None, None, "", 30], [0.3, None, None, "", 30], [0.2, None, None, "調?", 10], [0.3, None, 29.5, "", 30]] \
        and "raw[i].rp != null ? `<span class=\"muted\">前一交易日沒有成交，和官方參考價 ${pfmt(raw[i].rp)} 比</span>`" in stk


def check_fh(stk=STK):
    """B3 外資持股比率：停牌過的用市場交易日；沒停牌的同自己的第 N 列；剛上市不足天數、沒有最新行情。"""
    seg = stk[stk.index("  const FH = data.fh"):stk.index("  const inCards", stk.index("  const FH = data.fh"))]
    o = _node(_grab(APP, "fmt") + "\n" + _grab(APP, "sgn") + """
const M = Array.from({ length: 30 }, (_, i) => '2026-12-' + String(i + 1).padStart(2, '0')), L = { dates: M.slice(-20) };
const run = (d, fh, ev) => { const P = { d }, data = { ev, fh: fh || d.map(x => +x.slice(8)) };
""" + seg + """  return [fhd(5), fhd(20)]; };
console.log(JSON.stringify([run(M), run(M.filter(d => d < '2026-12-20' || d > '2026-12-27')), run(M.filter(d => d < '2026-12-07' || d > '2026-12-12')), run(M.slice(-6)), run(M.slice(0, 8)), run(M, M.map((d, i) => i > 28 ? null : i + 1)), run(M, null, [{ d: '2026-12-20', t: '減' }]), run(M, null, [{ d: '2026-12-30', t: '減' }]), run(M, null, [{ d: '2026-12-10', t: '減' }, { d: '2026-12-28', t: '息' }])]));""")
    return o is None or o == [["+5.00", "+20.00"], ["+11.00", "+20.00"], ["+5.00", "+24.00"], ["+5.00", "--"], ["+5.00", "--"], ["+5.00", "+20.00"], ["+5.00", "--"], ["--", "--"], ["+5.00", "+20.00"]]


def check_dt(src=EXP):
    """當沖比率近 5／20 日：市場交易日；沒停牌的不變、不給 days 照舊。"""
    f = _ns(src, "dt_stock")["dt_stock"]
    M = [D(2026, 12, n) for n in range(1, 31)]

    def run(ds, days):
        r = f(ds, [1000] * len(ds), {d: (d.day * 10, 0, 0, None) for d in ds}, (M[-1], 1), days)
        return r["r5"], r["n5"], r["r20"], r["n20"], len(r["dd"])
    halt = [d for d in M if not 20 <= d.day <= 27]
    return run(M, M) == run(M, ()) == (28, 5, 20.5, 20, 20) and run(halt, M) == (29, 3, 18.5, 12, 20) and run(halt, ())[1::2] == (5, 20) and EXP.count("dtm[mk_], p_days)") == 1 == EXP.count("dtm[m], p_days)")


def check_market():
    """現有匯出檔：上市 ETF 每一筆漲跌都等於 P14 的算法；調整日清單不變；外資持股比率只有停牌過的股票不同。"""
    if not (DATA / "etfp").exists():
        return True
    n = 0
    for p in sorted((DATA / "etfp").glob("*.json")):
        x = json.loads(p.read_text(encoding="utf-8"))
        q, gx = x["prices"], x.get("gx", [])
        d_, c = [D.fromisoformat(d) for d in q["d"]], P(*q["c"])
        ch = [X(0) if h is None and d in gx else h if h is None else X(str(h)) for d, h in zip(q["d"], q["ch"])]
        ev = [(D.fromisoformat(r["d"]), X(str(r["p"])), X(str(r["r"])), r["c"]) for r in x.get("dv", [])]
        if export.etf_gaps(d_, c, ch, x["market"]) != gx:
            return False
        chs, rel = export.etf_changes(d_, c, ch, x["market"], ev, gx)
        n += sum(a != b for a, b in zip(chs, q["ch"]))
        for i, r in enumerate(rel):
            if r and abs(chs[i] - (q["c"][i] - q["c"][d_.index(r)])) > 0.005:
                return False
    print("  和現有匯出檔不同的漲跌", n, "檔次")
    return True


def check_files(html=HTML, readme=README):
    new = "\n".join([x for s in (EXP, APP, STK, readme) for x in s.splitlines() if "第 172 輪" in x] + [SRC("docs/iterations/172/01-design.md")])
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "stock.js", "compare.js"))
            and "- 第 172 輪" in readme and "python3 tests/test_iter172.py" in readme and "第 172 輪" in SRC("docs/iterations/README.md") and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_changes, check_split, check_wire, check_list, check_head, check_kline, check_fh, check_dt, check_market, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("stock.js?v=", "stock.js?v=0"))
    L = [("照官方 0", check_changes, EXP, "chs[i], rel[i] = round(float(c[i]) - float(c[j]), 2), d_[j]", "pass"), ("上櫃也改", check_changes, EXP, 'elif chs[i] == 0 and market == "TWSE" and j is not None and j != i - 1:', "elif chs[i] == 0 and j is not None and j != i - 1:"),
         ("除息沒算", check_changes, EXP, "for x in events if d_[j] < x[0] <= d]", "for x in ()]"), ("上次成交當天的除息也算", check_changes, EXP, "if d_[j] < x[0] <= d]", "if d_[j] <= x[0] <= d]"),
         ("當天除息也比", check_changes, EXP, "elif e[-1][0] < d:", "else:"), ("分割當成下跌", check_changes, EXP, "else not SPLIT_LO <= r / p <= SPLIT_HI:", "else False:"),
         ("官方有比價也改", check_changes, EXP, 'elif chs[i] == 0 and market == "TWSE"', 'elif market == "TWSE"'),
         ("倍數用前一列", check_split, EXP, 'p, r = _last_px(P["c"], i), round(', 'p, r = P["c"][i - 1], round('), ("報酬用前一列", check_split, EXP, '"p": _last_px(c, i), "r"', '"p": float(c[i - 1]), "r"'),
         ("列表沒換", check_wire, EXP, "edv[code].update(ch=e_ch[-1],", "dict().update(ch=e_ch[-1],"), ("只換有 rel 的", check_wire, EXP, "if e_rel[-1] or e_ch[-1] is not None and e_ch[-1] != _f(epx[code][-1][6]):", "if e_rel[-1]:"),
         ("當沖照自己的列", check_dt, EXP, "if not md or d_[i] >= md[-n:][0]]", "if 1]")]
    if _node("console.log(1)") is not None:
        L += [("列表沒註明", check_list, APP, "const etfPct = (r, d) =>", "const etfPct = ({ rel, ...r }, d) =>"), ("昨收寫參考價", check_head, STK, "refLast ? prevClose : exLast", "exLast"), ("同價也寫", check_head, STK, " && pfmt(close - change) !== pfmt(prevClose);", ";"),
              ("有除息也寫", check_head, STK, "change != null && !exLast && !s?.rel", "change != null && !s?.rel"), ("ETF 中間的除息沒寫", check_head, STK, "const evL = data.ev || data.dv || []", "const evL = data.ev || []"),
              ("K 線一律寫相對", check_kline, STK, "gap && same && data.market === 'TWSE'", "gap && data.market === 'TWSE'"), ("K 線沒寫參考價", check_kline, STK, "rp = gap && !same ?", "rp = 0 ?"), ("K 線除息也寫", check_kline, STK, " && !ev.some(x => x.d > lastD && x.d <= d), same", ", same"),
              ("持股照自己的列", check_fh, STK, "const i = mj < 0 ? fj - k :", "const i = 1 ? fj - k :"), ("期間內有減資仍相減", check_fh, STK, "e.t === '減' && i >= 0", "0 && i >= 0")]
        L += [("20 日只到 20 天", check_fh, STK, "mj < k ? m0 + mj - k :", "mj < k ? 0 :"), ("分割沒換算", lambda t: check_kline(cmp=t), CMP, "P.c.slice(0, i).filter(c => c != null).pop()", "P.c[i - 1]")]
    for name, f, s, a, b in L:
        assert s.count(a) == 1, (name, s.count(a))
        assert not f(s.replace(a, b)), name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter172 OK")
