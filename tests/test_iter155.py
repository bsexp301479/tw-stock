"""第 155 輪測試（不連網、不連資料庫）：股權分散不能直接比的變化、ETF 規模（估）、單位數 5／20 日、近 20 日折溢價、沒有最新行情的 ETF、高股息／高息一起找（R886～R898）。
實際資料只讀 site/data（舊資料沒有新欄位時略過那一段）。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter155.py"""
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter122 as T122  # noqa: E402
import test_iter131 as T131  # noqa: E402
import test_iter133 as T133  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md", "twstock/export.py"))
_grab, _node, DATA = T56._grab, T56._node, ROOT / "site/data"
D = date.fromisoformat
W = ["2026-11-20", "2026-11-27", "2026-12-04", "2026-12-11", "2026-12-18"]


# ── R886：股票的比例變化，規則同選股的 kh4 ──
def check_skip(src=EXP):
    m = T131.mod(src)
    f = lambda t, d=W: m.share_skip({"d": d}, dict(zip(d, t)))
    row = lambda c, d, t, etf=0: (c, etf, D(d), *[0] * 14, t, t, 5, 0, 0, 0, 1, 50)
    a, b = m.share_export([row("1", d, t) for d, t in zip(W, (100, 100, 100, 100, 200))] + [row("0050", d, t, 1) for d, t in zip(W, (100, 100, 100, 100, 200))] + [row("2", d, 100) for d in W])
    return (f([100] * 5) == {} and f([100, 0, 0, 103, 103]) == {"4": 3.0} and f([1000, 1, 1, 1000, 1029]) == {} and f([100, 1, 1, 200, 50]) == {"1": -75.0, "4": -50.0}
            and f([100, 200], W[3:]) == {"1": 100.0} and f([100, 200, 200], ["2026-11-13", *W[3:]]) == {} and f([5], W[:1]) == {}
            and a["1"]["q"] == {"1": 100.0, "4": 100.0} and "q" not in a["2"] and "q" not in b["0050"])


# ── R888～R890：規模（估） ──
def check_size(src=EXP):
    m = T131.mod(src)
    px = [(D("2026-12-17"), 25), (D("2026-12-18"), None), (D("2026-12-21"), 99)]
    tot = {("A", W[4]): 8e8, ("A", W[0]): 1e8, ("B", W[4]): 1e8, ("00687C", W[4]): 1e8, ("00625K", W[4]): 1e8}
    f = lambda c, sp=(), p=px: m.etf_size(c, p, sp, tot, D(W[4]), W[0])
    s = lambda d, x: [(D(d), x, 1)]
    return (f("A") == {"sz": 200.0, "su": 700.0} and f("A", s("2026-12-08", 8)) == {"sz": 200.0, "su": 0.0} and f("A", s("2026-12-08", 0.5)) == {"sz": 200.0, "su": 1500.0}
            and f("A", s(W[0], 8))["su"] == 700.0 and f("A", s("2026-12-21", 8)) == {"sz": 200.0, "su": 700.0}                       # 起點那天、集保週之後的分割不換算
            and f("A", s("2026-12-15", 8)) == {} == f("A", s(W[4], 8)) and f("A", s("2026-12-11", 8)) == {"sz": 200.0, "su": 0.0}
            and f("B") == {"sz": 25.0} and f("00687C") == f("00625K") == f("Z") == f("A", (), px[1:2]) == {})


# ── R892、R894：單位數 5／20 日、近 20 日折溢價 ──
def check_units(src=EXP):
    m = T131.mod(src)
    ds = [D("2026-11-01") + timedelta(days=i) for i in range(25)]
    S = {d: (0, 10, 0, 0, 0, 0, 100 + i) for i, d in enumerate(ds)}
    px = {d: 10 + (i - 22) / 10 for i, d in enumerate(ds)}
    u, r = m.unit_change, m.pm_range
    ok = [u(S, ds), u(S, ds, 5), u(S, ds, 20), u(S, ds[:20], 20), u(S, ds[:21], 20)] == [0.81, 4.2, 19.23, None, 20.0]
    ok = ok and r(S, ds, px) == [-7.5, -17.0, 2.0] and r(S, ds[:19], px) is None and r(S, ds, {**px, ds[-1]: None}) is None and r(S, ds[5:], {**px, ds[7]: None}) is None
    ok = ok and r(S, ds, {**px, ds[7]: None}) == [-7.65, -18.0, 2.0] and r({**S, ds[7]: (0, 0, 0, 0, 0, 0, 1)}, ds, px) == [-7.65, -18.0, 2.0]      # 少一天就往前補一天
    return ok and "close=dict(etf_px.get(code, ())).get(hdates[-1]), px=etf_px.get(code, ())" in src and "for k in (1, 5, 20) if (u := unit_change(summary, dates, k))" in src


# ── 實際資料 ──
def check_data(S=DATA):
    p = S / "latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    R, G = L.get("etfs", {}).get("rows", {}), {c: g for c, g in L.get("gone", {}).items() if "e" in g}
    if "sd" not in L.get("etfs", {}):                                        # 還沒用新版匯出
        return True
    J = lambda d, c: json.loads((S / d / f"{c}.json").read_text(encoding="utf-8"))
    for c, r in R.items():
        if "szd" in r and (r["szd"] != L["holdings"][c]["d"] or abs(J("etfs", c)["sum"]["nav"] - r["sz"]) > 0.011) or c[-1] in "KC" and "sz" in r:
            return False
    for c, g in G.items():                                                   # R893
        x = J("etfp", c)
        if c in R or x["name"] != g["n"] or "epf" in x or x["prices"]["d"][-1] >= L["date"] or [d for d, v in zip(x["prices"]["d"], x["prices"]["c"]) if v is not None][-1] != g["d"]:
            return False
    s = json.loads((S / "screen.json").read_text(encoding="utf-8"))          # 個股頁寫「--」的，選股的 kh4 也沒有值；反過來也是
    for c, k in zip(s["codes"], s["kh4"]):
        sh = J("stocks", c).get("sh")
        if sh and sh["d"][-1] == s["shd"] and s["shd4"] in sh["d"] and (k is None) != ("4" in sh.get("q", {})):
            return False
    return True


# ── 個股頁：變化與說明、規模卡、近 20 日 ──
def check_stock(stk=STK, app=APP):
    js = "\n".join(_grab(app, n) for n in ("fmt", "sgn", "md", "esc", "HELP_H2", "helpA", "pmT")) + "\n" + "\n".join(_grab(stk, n) for n in ("shCards", "shMark", "sizeCard"))
    o = _node(js + "\nconst d = " + json.dumps(W) + r""", z = [1, 2, 3, 4, 6], sh = (q, dd = d) => ({ d: dd, b: z, k: z, r: z, n: z, bn: z, z, m: z, ...(q ? { q } : {}) });
const t = (s, sp, e) => { shMark(s, sp); return [...shCards(s, e).map(c => (c[3].match(/[14]週 [^<]+/g) || []).join()), s.nt.replace(/<[^>]*>/g, '') + (s.m === z ? '' : '（sh.m 被改掉）')]; }, big = v => v + '億', T = c => c[3].replace(/<br>/g, '|').replace(/<[^>]*>/g, '');
console.log(JSON.stringify([t(sh(), [], true), t(sh(), [['2026-12-08', 8, 1]], true), t(sh(), [['2026-12-15', 0.5, 1]], true), t(sh(), [['2026-11-20', 5, 1], ['2026-12-21', 5, 1]], true), t(sh({ 4: 39.7 }), [], false), t(sh({ 1: -30, 4: 10 }), [], false),
  ...[[{ sz: 5 , su: 6 }, '0050'], [{ sz: 5 }, '0050'], [{}, '00687C'], [{}, '009836'], [{ sz: 9, szd: '2026-12-24' }, '00981A', { u20: -6.4 }], [{ sz: 9, szd: '2026-12-24' }, '00981A', null]].map(([r, c, n]) => { const x = sizeCard(r, c, '2026-12-18', big, n); return [x[0], x[1], T(x)]; }),
  pm20([-1.08, -4.21, 1.74]).replace(/<[^>]*>/g, ''), pm20([0, 0, 0.5]).replace(/<[^>]*>/g, '')]));""")
    if o is None:
        return True
    n, x = "1週 +2,4週 +5", "1週 +2.00,4週 +5.00"
    c, h = lambda a, m: [a, a, a, n, m], "　名詞說明 →"
    big = "12/18 集保單位數 × 收盤，不是投信公布的淨資產"
    return o == [c(x, ""), c("1週 +2.00,4週 --", "12/08 分割，每人持有的張數跟著變，之前的比例不能直接比；跨過這一天的變化寫「--」。"), c("1週 --,4週 --", "12/15 合併，每人持有的張數跟著變，之前的比例不能直接比；跨過這一天的變化寫「--」。"), c(x, ""),
                 c("1週 +2.00,4週 --", "集保庫存合計比 4 週前增加 39.7%（例如增資、減資、分割），比例不能直接比，變化寫「--」。"), c("1週 --,4週 --", "集保庫存合計比 1 週前減少 30.0%、比 4 週前增加 10.0%（例如增資、減資、分割），比例不能直接比，變化寫「--」。"),
                 ["規模（估）", "5億", big + "|單位數 4 週 +6.0%" + h], ["規模（估）", "5億", big + h], ["規模（估）", "--", "外幣計價，不估計" + h], ["規模（估）", "--", "等下一次集保資料" + h],
                 ["淨資產", "9億", "12/24 投信公布|單位數 20 日 -6.40%"], ["淨資產", "9億", "12/24 投信公布"], "近 20 日平均折價 1.08%折價 4.21%～溢價 1.74%", "近 20 日平均折溢價 0.00%折溢價 0.00%～溢價 0.50%"]


def check_wire(app=APP, stk=STK, exp=EXP):
    return all(s in stk for s in ("const E = !L.stocks[code] && (s || (L.gone?.[code]?.e && L.gone[code]));", "if (E && L.etfs?.sd && !gone) mtCards.push(sizeCard(", "shMark(data.sh, E ? (App.latest.sp?.[code] || []).slice(1) : []);", "(SH.nt || '') + (shN >= 2",
                                  "if (NV?.p20) mtCards.at(-1)[3] += '<br>' + pm20(NV.p20);")) \
        and all(s in app for s in ("(App.latest.etfs?.rows?.[code] || App.latest.gone?.[code]?.e)", "[['5', S.u5], ['20', S.u20]].filter(x => x[1] != null)", "${S.p20 ? '<br>' + pm20(S.p20) : ''}`]")) \
        and all(s in exp for s in ('for code, name, *_ in items + e_old[m]:', 'if code in gone and E.pop("epf", 1):\n                epf = None', 'str(hd[-1]) >= she_d and hs[hd[-1]][0]'))


# ── ETF 列表：規模欄、排序、高股息／高息 ──
def check_list(app=APP):
    rows, T133.ROWS = T133.ROWS, {"0056": {"n": "元大高股息", "sz": 7162.16}, "00919": {"n": "群益台灣精選高息", "sz": 55.51}, "0050": {"n": "元大台灣50"}, "00981A": {"n": "主動統一台股增長", "sz": 9000.4, "szd": "2026-12-24"}, "0051": {"n": "小", "sz": 0.53}}
    for r in T133.ROWS.values():
        r.update(m="TWSE", c=10, ch=0, p=0, v=1, tv=1)
    js, T133.ETF_JS = T133.ETF_JS, T133.ETF_JS.replace("querySelectorAll: () => {", "querySelectorAll: s => { if (s.endsWith('[hidden]')) return trs.a.filter(t => t.hidden);") + "\nconst helpA = () => '?';"
    try:
        o = T133._etf(r"""renderEtf(); out.push(view.innerHTML.includes('規模（億）'), view.innerHTML.includes('規模是估計')); App.latest.etfs.sd = '2026-12-18'; App.latest.etfs.dates = {}; store.etfSort = 'sz'; renderEtf();
          out.push(rows(), [...view.innerHTML.matchAll(/<td class="num">([^<]*)(<span class="sub2">投信公布<\/span>)?<\/td><\/tr>/g)].map(m => m[1] + (m[2] ? '*' : '')), view.innerHTML.includes('規模是估計：12/18 集保'));
          for (const q of ['高股息', '高息', '高股', '元大高息', '元大']) { el['#etfQ'].value = q; L['#etfQ'](); out.push([trs.a.filter(t => !t.hidden).map(t => t.dataset.etf).join(), el['#etfHi'].hidden]); }""", app)
    finally:
        T133.ROWS, T133.ETF_JS = rows, js
    return o is None or o == [False, False, ["00981A", "0056", "00919", "0051", "0050"], ["9,000*", "7,162", "55.5", "0.53", "--"], True, ["0056,00919", False], ["0056,00919", False], ["0056", True], ["0056", False], ["0056,0050", True]]


# ── 上方搜尋：原有的不變，新的接在最後 ──
def check_search(app=APP):
    lat = dict(T122.LAT)
    E = {"0056": T122.S("元大高股息"), "00919": {**T122.S("群益精選高息"), "tv": 5}, "00713": T122.S("元大高息低波"), "00679B": T122.S("元大美債")}
    T122.LAT.update(etfs={"rows": E}, gone={"2867": {"n": "三商債", "i": "其他", "d": "2026-08-19"}, "00883B": {"n": "中信投資級債", "e": 1, "d": "2026-05-06"}})
    try:
        o = T122.run("""const A = tab(), r = ['高股息', '高息', '群益 高股息', '債', '00883b', '中信投資級債', '主動式', '規模', '高股息 ETF', '元大'].map(A.type);
          const go = q => { A.type(q); A.key('ArrowDown'); A.key('Enter'); return [A.out.hash, A.App.etfQ, store.get('tw.etfKind')]; };
          const n = go('高股息 ETF'); return [...r, n, go('主動式'), go('債券 ETF'), (A.type('00883B'), A.list.innerHTML.includes('最後成交 2026-05-06') && !A.list.innerHTML.includes('data-w="00883B"'))];""", app)
    finally:
        T122.LAT.clear()
        T122.LAT.update(lat)
    return o is None or o == [["0056", "#/etf", "00919", "00713"], ["00919", "00713", "#/etf", "0056"], ["00919"], ["00679B", "2867", "#/help/roe", "00883B"], ["00883B"], ["00883B"], ["#/etf"], ["#/help/units"], ["#/etf"],
                              ["0056", "00713", "00679B"], ["#/etf", "高股息", "all"], ["#/etf", "", "act"], ["#/etf", "", "b"], True]


def check_files(html=HTML, readme=README):
    new = "\n".join(l for l in (APP + STK + EXP + readme).splitlines() if "第 155 輪" in l) + _grab(STK, "shMark") + _grab(STK, "sizeCard") + _grab(APP, "pmT")
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK), ("help.js", HLP))) and readme.count("python3 tests/test_iter155.py ") == 1
            and sum(l.startswith("- 第 155 輪") for l in readme.splitlines()) == 1 and not [w for w in T61.WORDS - {"高息"} if w in new])      # 「高息」是 ETF 名稱裡的字，這輪要拿來找


def test_all():
    for f in (check_skip, check_size, check_units, check_data, check_stock, check_wire, check_list, check_search, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("stock.js?v=", "stock.js?v=0"))
    X, S, A = EXP, STK, APP
    L = [("門檻差一點也算", check_skip, X, ">= SH_ADJ * tot[d0]:", "> SH_ADJ * tot[d0]:"), ("只看 4 週", check_skip, X, "    for k in (1, 4):", "    for k in (4,):"), ("缺週拿別週", check_skip, X, ".days - 7 * k) < 4)", ".days - 7 * k) < 40)"),
         ("ETF 也套用 3%", check_skip, X, "for code, x in out[0].items():  ", "for code, x in [*out[0].items(), *out[1].items()]:  "),
         ("分割沒換算", check_size, X, "(t1 / (t0 * n) - 1)", "(t1 / t0 - 1)"), ("外幣也估", check_size, X, 'code[-1] in "KC" or not c', "not c"), ("剛分割也估", check_size, X, " or any(d1 - timedelta(days=7) < s <= d1 for s, _, _ in sp)", ""),
         ("用最新收盤", check_size, X, "c, t1, t0 = last_close(px, d1)", "c, t1, t0 = last_close(px, date.max)"), ("之後的分割也換", check_size, X, "< str(s) <= str(d1))", "< str(s))"),
         ("差一天", check_units, X, "(dates[-1], dates[-1 - n]))", "(dates[-1], dates[-n]))"), ("不足也算", check_units, X, "if len(dates) <= n:", "if len(dates) < 2:\n        return None\n    if n >= len(dates) and not (n := len(dates) - 1):"),
         ("正負相反", check_units, X, "v = [(float(px[d]) / float(summary[d][1]) - 1)", "v = [(1 - float(px[d]) / float(summary[d][1]))"), ("沒有收盤也列", check_units, X, " and px.get(dates[-1]) is not None else None", " else None"),
         ("平均用全部", check_units, X, "sum(v[-n:]) / n", "sum(v) / len(v)"), ("近期表現沒拿掉", check_wire, X, 'if code in gone and E.pop("epf", 1):', "if 0:")]
    if _node("console.log(1)") is not None:
        L += [("分割照樣比", check_stock, S, "(sh.sp || []).some(d => d > sh.d[j])", "0"), ("q 沒用", check_stock, S, "sh.q && sh.q[k] || ", ""), ("人數也不比", check_stock, S, "j < 0 || nd && (", "j < 0 || ("),
              ("範圍外的分割", check_stock, S, "s[0] > sh.d[0] && s[0] <=", "s[0] <="), ("分割寫反", check_stock, S, "s[1] > 1 ? '分割' : '合併'", "s[1] < 1 ? '分割' : '合併'"), ("投信的寫成估計", check_stock, S, "=> E.szd ? ['淨資產'", "=> 0 ? ['淨資產'"),
              ("折溢價寫反", check_stock, None, "`${v > 0 ? '溢價' : v < 0 ? '折價'", "`${v < 0 ? '溢價' : v > 0 ? '折價'"), ("打不開", check_wire, None, "|| App.latest.gone?.[code]?.e)", ")"),
              ("舊資料也有欄", check_list, A, "${E.sd ? '<th>規模（億）</th>' : ''}", "<th>規模（億）</th>"), ("沒標投信", check_list, A, "(r.szd ? '<span class=\"sub2\">投信公布</span>' : '')", "''"), ("排序相反", check_list, A, "['sz', '規模', -1]", "['sz', '規模', 1]"),
              ("只找自己", check_list, A, "    if (hi) $('#view')", "    if (0) $('#view')"), ("說明不收", check_list, A, "$('#etfHi').hidden = !hi;", "$('#etfHi').hidden = false;"),
              ("排到前面", check_search, A, "hits = hits.concat(hy.concat(", "hits = [...hy, ...hits].concat([].concat("), ("沒有的 ETF 插隊", check_search, A, ".filter(h => !h[1].e).slice(0, 12);", ".slice(0, 12);"), ("沒填篩選", check_search, A, "if (s?.eq) App.etfQ = s.eq;", ""),
              ("沒列沒有行情的", check_search, A, "hy.concat(pick(old))", "hy"), ("別的詞沒比", check_search, A, "ws.every(w => hi(nm(s)).includes(hi(w)))", "hi(nm(s)).includes('高息')")]
    for name, f, src, a, b in L:
        kw = {} if src else {"app": APP.replace(a, b)}
        assert (src or APP).count(a) == 1, (name, (src or APP).count(a))
        try:
            ok = f(**kw) if kw else f(**({"exp": src.replace(a, b)} if f is check_wire else {"stk": src.replace(a, b)} if src is STK else {"src": src.replace(a, b)} if src is EXP else {"app": src.replace(a, b)}))
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter155 OK")
