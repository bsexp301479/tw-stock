"""第 145 輪測試（不連網、不連資料庫）：停牌後第一筆成交的換算、官方文字的代碼、市值股數、股利進位、法人 5 日、集保不列入的週、配股還沒反映、
十字線同步、負零、去年的圖例、推測分割標記、季報與月營收。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter145.py"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter131 as T131  # noqa: E402
import test_iter134 as T134  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, CSS, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/app.css", "site/index.html", "README.md"))
_node, _grab = T28._node, T28._grab
D0 = date(2026, 9, 1)
DS = lambda n: [D0 + timedelta(days=i) for i in range(n)]


def check_halt(src=EXP):
    """R753、R754：3085 恢復交易當天沒有成交，下一筆成交才換算；股數、參考價缺一個對不上就不算。"""
    f = T131.mod(src)._price_events
    c, ch, iss = [11.4, 12.1, None, 16.2, 15.5], [0, .7, None, .8, -.7], [69019288, 69019288, 53581570, 53581570, 53581570]
    g = lambda c=c, ch=ch, m="TPEx", off=(), iss=iss: [(e["i"], e["t"], e["p"], e["r"]) for e in f(DS(5), c, ch, m, list(off), iss)[0]]
    off = [{"d": DS(3)[2], "t": "息", "p": 12.1, "r": 12.0, "src": "x"}]
    return (g() == [(3, "調", 12.1, 15.4)] and g(m="TWSE") == [] and g(iss=()) == [] and g(iss=[69, 69, None, None, 53]) == []
            and g(iss=[69] * 5) == []                                             # 參考價變、股數沒變（沒有成交的隔天照買賣價調整）
            and g(ch=[0, .7, None, 4.1, -.7]) == []                               # 股數變、參考價沒變（3224）
            and g(ch=[0, .7, None, .1, -.7]) == []                                # 相差 3% 以上（16.1 ÷ 12.1 ÷ 1.288 = 1.033）
            and g(iss=[100, 100, 93, 93, 93], ch=[0, .7, None, 3.2, -.7]) == []    # 股數變動不到 10%
            and g(off=off) == [(2, "息", 12.1, 12.0)]                              # 中間有官方事件
            and g(c=[11.4, 12.1, 16.2, 16.0, 15.5], ch=[0, .7, .8, -.2, -.5], iss=()) == [(2, "調", 12.1, 15.4)])   # 前一列有成交照舊，不看股數


def check_text(src=EXP):
    """R755：代碼換回字、部首字換一般字、只解一次；不是代碼的 & 不動。"""
    m = T131.mod(src)
    a = [("法&#12040;說明會", "法人說明會"), ("資&#12198;、公開發&#12175;、第&#12752;項", "資金、公開發行、第一項"), ("&LT;更正>", "<更正>"), ("S&P 500、R&D、R&AD", "S&P 500、R&D、R&AD"), ("&amp;#12040;", "&#12040;"), ("&#x2F08;（甲）", "人（甲）"), ("丙烯&#33096;", "丙烯腈")]
    return all(m.unescape(x) == y for x, y in a) and m.mn_line("&#160;本公司\r\n公告&#160;") == "本公司公告" and m.mn_line("&#8206;(補充)") == "(補充)"


def check_ir(src=EXP):
    """法說會：先多撈有代碼的主旨，解碼後才比對；第 12 款照列。"""
    ln = next(x for x in src.splitlines() if x.startswith("    ir_rows = [(c, said, d, t)"))
    ns = {"unescape": T131.mod(src).unescape, "re": re, "ir_rows": [("1", 1, 2, "法&#12040;說明會", None), ("2", 1, 2, "處分&#12032;案", None), ("3", 1, 2, "投資論壇", "第12款"), ("4", 1, 2, "線上法說會", None)]}
    exec(ln.strip(), ns)
    return [r[0] for r in ns["ir_rows"]] == ["1", "3", "4"] and ns["ir_rows"][0][3] == "法人說明會" and "OR subject LIKE N'%&#%;%')" in src


def check_chain(src=EXP):
    class Cur:
        execute = lambda self, q: [("塑膠", "原料(丙烯&#33096;等)", "", "1301"), ("塑膠", "原料(丙烯&#33096;等)", None, "1301")]
    return T131.mod(src)._load_chains(Cur())[1] == {"1301": [["塑膠", "原料(丙烯腈等)", []]]}


def check_shares(src=EXP):
    """R756、R757：集保合計和公司資料差 10% 以內不換；換發當天剛好缺官方股數不拿舊股數乘新股價；DR 缺一天照舊用上一次的。"""
    f = T131.mod(src).unit_shares
    R = lambda *n: [(d, 1, 1, 1, c, k) for d, (c, k) in zip(DS(9), n)]
    return ([f(248, R((50, 124)), [], h) for h in (248, 226, 272, 220, 124, None)] == [248, 248, 248, 124, 124, 124]      # 1799 私募
            and f(112, R((1500, 28)), [], 28) == 28 and f(112, R((1500, 28), (375, 112)), [], 28) == 112                       # 7734 換發前、後
            and f(112, R((1500, 28), (375, None)), [], 28) == 112 and f(112, R((1500, 28), (None, None), (380, None)), []) == 112   # 換發當天缺
            and f(1045, R((10, 154), (10.5, None)), [], 154) == 154 and f(1045, R((None, 154), (None, None)), [], 154) == 154 and f(5, R((1, None)), [], 9) == 5)


def check_div(src=EXP):
    """R761：第 5 位剛好是 5 的浮點值略小，要進位；其他不變。"""
    o = lambda x: {"d": date(2025, 7, 1), "t": "息", "src": "x", "a": (x, x, None)}
    f = T131.mod(src).div_years
    return [f([o(x)])[0][1] for x in (1.90885, 2.40495, 1.908849, 6.000035, 5)] == [1.9089, 2.405, 1.9088, 6.0, 5] and f([o(1.90885), o(1.0)])[0][1] == 2.9089


def check_five(src=EXP):
    """R758：停牌 6 天的股票，5 日、20 日從市場交易日算；沒有停牌的不變。"""
    m = T131.mod(src)
    dates = DS(30)
    cut = re.search(r"n5, n20 = \((.*?)\)     #", src).group(1)
    f = lambda d_: list(eval(f"[{cut}]", {"bisect_left": m.bisect_left, "d_": d_, "n": len(d_), "dates": dates}))
    halt = dates[:20] + dates[26:]
    if f(dates) != [25, 10] or f(halt) != [20, 10] or f(dates[27:]) != [0, 0] or any(src.count(f"sum({v}[{k}:])") != n for v, k, n in (("net_value", "n5", 1), ("net_value", "n20", 1), ("f_value", "n5", 1), ("t_value", "n5", 1), ("d_value", "n5", 1))):
        return False
    t = {16: -5, 18: 2}                                                         # 投信：9/17 −5、9/19 +2 億，9/21～9/26 停牌
    run = lambda ds: [e[0] for e in m.highlights(ds, [10.0] * len(ds), [1e8] * len(ds), [0] * len(ds), [0] * len(ds), [t.get((d - D0).days, 0) for d in ds], dates, dates, {})]
    return "t5" not in run(halt) and "t5" not in run(dates)


def check_week(src=EXP):
    """R759：最近一週不列入才寫 x；較早的週、ETF 不寫。"""
    r = lambda c, d, n, e=0: (c, e, d, *([1] * 15), 15, 1, 1, 1, 1, 1, n)
    a, b, z = D0, D0 + timedelta(7), D0 + timedelta(14)
    s, e = T131.mod(src).share_export([r("1", a, 9), r("1", b, 9), r("1", z, 1), r("2", a, 9), r("2", b, 1), r("2", z, 9), r("3", z, 1), r("E", b, 1, 1), r("E", z, 1, 1)])
    return s["1"].get("x") == str(z) and s["1"]["d"] == [str(a), str(b)] and "x" not in s["2"] and "3" not in s and "x" not in e["E"]


def check_wait(src=EXP):
    """R760：2528 季報沒有把新股算進去 → 寫；5547 已算進去、還沒配發、減資、現金增資、沒有季報 → 不寫。"""
    f = T131.mod(src).unit_wait
    ev = lambda t="權", k="s", r=100 / 1.15: [{"d": "2026-07-28", "t": t, "k": k, "p": 100, "r": r}]
    bal = lambda n: {(2026, 2): (0, 0, 1, 1, 20), (2026, 3): (0, 0, 20 * n * 1000, None, 20)}                   # 季底 n 百萬股（權益以千元計）
    j = [(date(2026, 10, 15), 1.15)]
    return (f(ev(), j, bal(436.6), 501.3e6) == "2026-07-28" and f(ev(), j, bal(501), 501.3e6) is None and f(ev(), [], bal(436.6), 435.9e6) is None and f(ev(k="c"), j, bal(436.6), 501.3e6) is None
            and f(ev(r=95), j, bal(436.6), 501.3e6) is None and f(ev(), j, None, 501.3e6) is None and f(ev(), j, {(2026, 3): (0, 0, None, None, None)}, 1) is None and f([], j, bal(1), 1) is None and f(ev(), j, bal(436.6), None) is None)


def check_season(src=EXP):
    """QA137-4：前後兩季每股淨值不同時，季底股數 = 權益 ÷ 每股淨值。"""
    f, e = T131.mod(src).unit_season, {"d": "2026-07-30"}
    b = lambda n2, v2, n3, v3: {(2026, 2): (0, 0, n2 * v2, 0, v2), (2026, 3): (0, 0, n3 * v3, 0, v3)}
    return f(e, 1.1, b(100, 20, 110, 25)) is True and f(e, 1.1, b(100, 25, 110, 20)) is True and f(e, 1.1, b(100, 20, 100, 22)) is False


def check_cross(stk=STK):
    """R762：別張圖還沒畫好而丟出錯誤時，其他圖照樣同步、圖例照樣換，下一次移動也正常。"""
    mock = ("let bad = 1, log = []; const mkc = n => ({ n, subscribeCrosshairMove(f) { this.f = f; }, setCrosshairPosition(v) { if (n === 'b' && bad) throw new Error('Value is null'); log.push(n + v); }, clearCrosshairPosition() { if (n === 'b' && bad) throw new Error('x'); log.push(n + '-'); } });\n"
            "const [a, b, c] = ['a', 'b', 'c'].map(mkc), T = ['d0', 'd1'], raw = T, last = 1; const show = i => log.push('L' + i), showLegend = show;\n")
    end = "\na.f({ time: 1, logical: 0 }); log.push('|'); a.f({ time: undefined }); bad = 0; log.push('|'); a.f({ time: 1, logical: 0 }); console.log(JSON.stringify(log.join(' ')));"
    want = "c5 L0 | c- L1 | b5 c5 L0"
    for name, vals in (("  let busy = false;\n", "[5, 6]"), ("  let crossSyncing = false;\n", "i => [5, 6][i]")):
        i = stk.index(name)
        o = _node(mock + f"const anchors = [[a, 1, {vals}], [b, 1, {vals}], [c, 1, {vals}]];\n" + stk[i:stk.index("\n  }));\n", i) + 6] + end)
        if o is not None and o != want:
            return False
    return True


def check_fmt(app=APP):
    o = _node("\n".join(_grab(app, n) for n in ("fmt", "sgn")) + "\nconsole.log(JSON.stringify([fmt(-0, 1), fmt(-0.04, 1), fmt(-0.3), fmt(-0.05, 1), fmt(-10, 1), fmt(-1000), fmt(0, 2), fmt(null), sgn(-0), sgn(-0.001), sgn(-0.5, 1), sgn(1.2, 1)]));")
    return o is None or o == ["0.0", "0.0", "0", "-0.1", "-10.0", "-1,000", "0.00", "--", "0.00", "0.00", "-0.5", "+1.2"]


def check_leg(stk=STK):
    """R763：圖停在去年（6747）寫年份；圖到今年的照舊。"""
    js = T134.cut(stk, "  const md0 = (i, j) =>", "</b></span>`;")
    f = lambda t, pub: _node(f"const T = {json.dumps(t)}, last = T.length - 1, data = {{ pub: {json.dumps(pub)} }}; {js} console.log(JSON.stringify([md0(last, last), md0(last, 0)]));")
    a, b, c = f(["2025-11-25", "2025-11-26"], "2026-12-23"), f(["2026-12-22", "2026-12-23"], "2026-12-23"), f(["2026-12-22", "2026-12-23"], None)
    return a is None or (a == ["2025/11/26", "2025/11/25"] and b == c == ["12/23", "12/22"])


def check_gx(stk=STK, cmp=None):
    """R764：官方漲跌空白的分割、合併日標「調?」並寫推測合併；一般的空白日照舊是「息?」。"""
    P = {"d": ["2026-04-20", "2026-04-21", "2026-04-22", "2026-04-23"], "ch": [0, 0, None, None], "v": [1] * 4, **{k: [5, 5, 26, 25.5] for k in "ohlc"}}
    js = (T28.HELPERS + "\nconst localStore = (k, d) => d;\n" + "\n".join(_grab(stk, n) for n in ("adjFactors", "mgView", "aggregate") if re.search(rf"(const|function) {n}\b", stk)) + "\n" + _grab(SRC("site/compare.js"), "cmpEvents")
          + f"\nconst r = m => aggregate({{ market: 'TWSE', prices: {json.dumps(P)}, gx: ['2026-04-22', '2026-04-23'] }}, m, true).map(x => [x.gx, x.gn || '']); console.log(JSON.stringify([r('日'), r('週')]));")
    o = _node(js)
    return (o is None or o == [[["", ""], ["", ""], ["調?", "合併"], ["息?", ""]], [["調?", "合併"]]]) and "`推測${raw[i].gn || '價格調整'}（參考價改變）`" in stk


def check_gap(stk=STK):
    """R765：差 1 億以上而且差到季報營收一半以上才寫；缺月、差不多的不寫。"""
    js = "const out = []; const document = { querySelectorAll: () => [{ insertAdjacentHTML: (p, h) => out.push(h.replace(/<[^>]+>/g, '')) }] };\n" + _grab(APP, "fmt") + "\n" + _grab(stk, "qName") + "\n" + _grab(stk, "renderGap") + """
const t = (q, ...m) => { out.length = 0; renderGap({ q: [[202603, 0, 0, 0, 0, q]] }, m.map((v, i) => [2026, 7 + i, v]).concat([[2026, 6, 9e9], [2026, 10, 9e9]])); return out.join(); };
console.log(JSON.stringify([t(922e3, 2e6, 2e6, 1864e3), t(-23e3, 6e5, 6e5, 497e3), t(6e6, 2e6, 2e6, 2e6), t(1e5, 1e4, 1e4, 1e4), t(922e3, 2e6, 2e6), t(null, 1e6, 1e6, 1e6), t(1e6, 5e5, 5e5, 49e4)]));"""
    o = _node(js)
    return (o is None or o == ["2026 Q3 季報營收 9.22 億，和三個月的月營收合計 58.64 億差很多；單季是本季累計減上一季累計", "2026 Q3 季報營收 -0.23 億，和三個月的月營收合計 16.97 億差很多；單季是本季累計減上一季累計，累計比上一季少時會是負數", "", "", "", "", ""]) and "renderGap(F, data.revenue);" in stk


def check_site(stk=STK):
    """代碼解開後可能有 < >：主旨、子產業輸出都要跳脫；兩張本益比卡都有說明；集保不列入的週。"""
    js = T28.HELPERS + "\nconst noteHTML = (a, b) => '', md = s => s, mnGap = () => '';\n" + ("" if "const esc" in T28.HELPERS else _grab(APP, "esc")) + "\n" + _grab(stk, "mnCard") + "\nconsole.log(JSON.stringify(mnCard({ f: '2026-01-01', w: '2026-02-01', x: [], r: [['2026-12-22', '10:00', '<img src=x onerror=1>更正']] }, '1')));"
    o = _node(re.sub(r"const (md|noteHTML|mnGap) =", r"var \1 =", js))
    return ((o is None or ("&lt;img" in o and "<img" not in o)) and "` › ${esc(subs.length" not in stk and "${esc(chain)} › ${esc(subs.length ?" in stk and stk.count("peTop, uw") == 2
            and "官方本益比、淨值比還沒反映 ${md(data.uw)} 的配股" in stk and "${SH.x ? `；${md(SH.x)} 官方資料異常，不列入` : ''}" in stk)


def test_all():
    for f in (check_halt, check_text, check_ir, check_chain, check_shares, check_div, check_five, check_week, check_wait, check_season, check_cross, check_fmt, check_leg, check_gx, check_gap, check_site):
        assert f(), f.__name__


def test_files():
    assert all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in HTML for n, s in (("app.js", APP), ("stock.js", STK), ("app.css", CSS)))
    assert ".chip-g .stat .s{overflow-wrap:anywhere}" in CSS and README.count("python3 tests/test_iter145.py ") == 1 and README.count("- 第 145 輪待辦修正：") == 1
    assert 'c for c in x if' not in EXP and "events.get(code, []), iss, listed.get(code))" in EXP and "held.get(c)) for c, n in shares.items()}" in EXP and 'uw = None if cap or done else unit_wait(' in EXP
    s = "\n".join([*(x for x in (README + EXP + APP + STK + CSS).splitlines() if "第 145 輪" in x), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/145").glob("0[2-3]*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


def test_contrast():
    if _node("console.log(1)") is None:
        return
    R = [("只比前一列", check_halt, EXP, "            if b is None or i in at", "            if b is None or b < i - 1 or i in at"), ("不看股數變動", check_halt, EXP, "abs(k - 1) < UNIT_LOW or ", ""), ("不比參考價", check_halt, EXP, " or abs(r / p / k - 1) > HALT_TOL", ""), ("容差太大", check_halt, EXP, "HALT_TOL = 0.03 ", "HALT_TOL = 0.05 "),
         ("股數倍數顛倒", check_halt, EXP, "k = iss[b] / iss[i]", "k = iss[i] / iss[b]"), ("官方事件重複算", check_halt, EXP, " or any(x in at for x in range(b + 1, i))", ""),
         ("沒有解碼", check_text, EXP, "c = html.unescape(m[0])", "c = m[0]"), ("部首字沒換", check_text, EXP, '"\\u2e80" <= c <= "\\u2fdf"', "False"), ("主旨沒接上", check_text, EXP, ' " ", unescape(s))).strip()', ' " ", s)).strip()'), ("沒有去頭尾空白", check_text, EXP, "unescape(s))).strip()", "unescape(s)))"),
         ("法說會沒解碼", check_ir, EXP, "(t := unescape(s))", "(t := s)"), ("有代碼的全列", check_ir, EXP, 'and (k == "第12款" or re.search("法人說明會|法說會", t))]', "]"), ("子產業沒解碼", check_chain, EXP, 'unescape(seg or "")', "seg"),
         ("不看集保", check_shares, EXP, " or held and abs(held / n - 1) <= 0.1", ""), ("集保一律算數", check_shares, EXP, "abs(held / n - 1) <= 0.1", "True"), ("換發當天缺", check_shares, EXP, "    if not rows[-1][-1]:\n", "    if False:\n"), ("缺一天就用公司資料", check_shares, EXP, "if a and not 1 / SHARE_GAP < a / b < SHARE_GAP:", "if True:"),
         ("少進一位", check_div, EXP, "cash + 1e-9", "cash"), ("加太多", check_div, EXP, "cash + 1e-9", "cash + 1e-5"), ("照筆數加", check_five, EXP, "bisect_left(d_[:n], dates[-w]) for w", "max(0, n - w) for w"), ("投信訊號照筆數", check_five, EXP, "i5 = st[\"vr\"] or 0, d_[i] <= f_to, bisect_left(d_, flow_days[max(0, bisect_right(flow_days, d_[i]) - 5)])", "i5 = st[\"vr\"] or 0, d_[i] <= f_to, max(0, i - 4)"),
         ("較早的週也寫", check_week, EXP, "if d == last and", "if"), ("ETF 也寫", check_week, EXP, "d == last and not etf and v[-1] <= 1 and code in out[0]", "d == last and v[-1] <= 1 and code in out[bool(etf)]"),
         ("已反映也寫", check_wait, EXP, " and abs(issued * float(r[4]) / float(bs_equity(r)) / 1000 / m - 1) <= UNIT_TOL", ""), ("還沒配發也寫", check_wait, EXP, "m >= 1 + UNIT_LOW and ", ""), ("現增也寫", check_wait, EXP, 'if e.get("k") == "s" and e["p"] - e["r"]', 'if e["p"] - e["r"]'),
         ("季底股數用乘的", check_season, EXP, "float(bs_equity(r)) / float(r[4]) if r and r[4]", "float(bs_equity(r)) * float(r[4]) if r and r[4]"),
         ("籌碼沒接住", check_cross, STK, "catch (e) { /* 第 145 輪 F145-1：同走勢分頁 */ }", "catch (e) { throw e; }"), ("走勢沒接住", check_cross, STK, "catch (e) { /* 下一次移動再同步 */ }", "catch (e) { throw e; }"),
         ("負零", check_fmt, APP, ".replace(/^-(?=[0.]+$)/, '')", ""), ("去掉所有負號", check_fmt, APP, "/^-(?=[0.]+$)/", "/^-/"), ("去年沒寫年份", check_leg, STK, " && (data.pub || T[last]).slice(0, 4) === T[last].slice(0, 4)", ""),
         ("合併仍標息", check_gx, STK, "{ gx: '調?', gn: sp[d] }", "{ gn: sp[d] }"), ("週 K 沒帶名稱", check_gx, STK, " g.gn = g.gn || r.gn;", ""), ("合併寫成分割", check_gx, STK, "e.r < e.p ? '分割' : '合併'])", "e.r > e.p ? '分割' : '合併'])"),
         ("門檻不看季報", check_gap, STK, " || g < Math.abs(L[5]) / 2", ""), ("缺月也算", check_gap, STK, "M.length < 3 || ", ""), ("小公司也寫", check_gap, STK, "g < 1e5 || ", ""), ("主旨沒跳脫", check_site, STK, '<span class="mn-s">${esc(r[2])}</span>', '<span class="mn-s">${r[2]}</span>')]
    for name, f, src, a, b in R:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:
            ok = False
        assert not ok, name
    print(f"  反證 {len(R)} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter145 全部通過")
