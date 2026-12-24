"""第 140 輪測試（不連網、不連資料庫）：F139-4 ETF 近一年配息是前三年平均的幾倍、F139-5 選股「近 5 年現金股利最少的一年」、F139-6 搜尋。
實際資料只讀 site/data，還沒重新匯出時略過。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter140.py"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter122 as T122  # noqa: E402
import test_iter125 as T125  # noqa: E402
import test_iter133 as T133  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, CMP, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md"))
_grab, _node, _mut, D = T133._grab, T133._node, T133._mut, date.fromisoformat
_py = lambda src, n: T125.T90._grab_py(src, n)


def fn(src, n):
    ns = T125.fns(src)
    exec(_py(src, n), ns)
    return ns[n]


# ── R705～R707：倍數 ──
Q = lambda y, x, ds=("01-17", "04-18", "07-16", "10-17"): [(D(f"{y}-{d}"), x) for d in ds]


def check_mult(src=EXP):
    f = fn(src, "etf_div_mult")
    g = lambda ev, t="2026-12-23", sp=(): f([(D(d), x) if isinstance(d, str) else (d, x) for d, x in ev], sp, D(t))
    y4 = [(f"{y}-12-{d}", x) for y, d, x in ((2023, 22, 1), (2024, 24, 1), (2025, 23, 1), (2026, 22, 3))]       # 年配，日期前後差：近一年照日期算有 2 次
    q = [r for y, x in ((2023, 1), (2024, 1), (2025, 1), (2026, 2)) for r in Q(y, x)]
    m12 = [(D("2023-07-20"), 1.2), (D("2024-07-20"), 1.2), (D("2025-07-20"), 1.2)] + [(D(f"2026-{m:02d}-16"), 0.1) for m in range(1, 13)]   # 年配改月配，全年合計一樣
    return (g(y4) == {"dvm": 3.0} and g(q) == {"dvm": 2.0} and g(q, "2027-01-15") == {"dvm": 2.0}
            and g(q[:-4] + Q(2026, 2)[:-1] + [(D("2026-10-17"), 2), (D("2027-01-20"), 9)]) == {"dvm": 2.0}               # 資料日之後的不算
            and g(m12) == {"dvm": 1.0}
            and g(q, sp=((D("2026-06-01"), 4, 0),)) == {"dvm": round((0.5 * 2 + 4) / 1, 2)}                            # 分割前 ÷ 4
            and g(q[4:]) == {"dvm": None} and g(q[2:]) == {"dvm": round(8 * 3 / 10, 2)}                                 # 第一次配息：未滿三年；三年多（最早一年只有兩次）
            and g([("2021-10-21", 1), ("2026-10-21", 1)]) == {}                                                         # 前三年都沒有
            and g([("2023-02-01", 1), ("2024-02-01", 1), ("2025-02-01", 1), ("2025-12-01", 5), ("2026-10-20", 1)], "2026-12-23") == {"dvm": round(3 / 8, 2)}   # 超過 385 天的不算近一年
            and [g(q[:-4] + Q(2026, 2)[:n], t) for n, t in ((3, "2026-10-17"), (3, "2026-10-20"), (4, "2026-10-25"))] == [{"dvm": 1.91}] * 2 + [{"dvm": 2.0}])   # QA140-1：去年 10/17 那次滿 365 天、今年還沒除息，倍數不會先掉到 1.5


def check_wire(src=EXP):
    a = 'if "dvc" in edv[code]:\n                edv[code].update(etf_div_mult([(e[0], float(e[3])) for e in eev[code]], sp, latest_date))'
    return src.count(a) == 1 and src.index("sp = etf_splits(") < src.index(a) and '"dv5": div_five(sj["dvy"]["y"], latest_date.year) if dvy else None,' in src and '\n               "dv5",' in src


# ── R709：近 5 年最少、最多 ──
def check_five(src=EXP):
    f = fn(src, "div_five")
    y = lambda a, c=None, b=2021: [[b + i, x, 0, (c or [1] * len(a))[i]] for i, x in enumerate(a)]
    return (f(y([9, 1, 2, 3, 4, 5]), 2026) == [1, 5] and f(y([9, 1, 2, 3, 4]), 2026) == [1, 9]                          # 今年還沒發：從去年往前
            and f(y([9, 8, 8, 8, 8, 1], [4, 4, 4, 4, 4, 1]), 2026) == [8, 9] and f(y([9, 8, 8, 8, 8, 1], [4] * 6), 2026) == [1, 8]   # 今年次數還不到去年
            and f(y([5, 1, 1, 1, 1, 6], [1, 1, 1, 1, 1, 2]), 2026) == [1, 6]
            and f(y([1, 1, None, 1, 1, 1]), 2026) is None and f(y([None, 1, 1, 1, 1, 1]), 2026) == [1, 1]                 # 拆不出現金
            and f(y([1, 1, 0, 1, 1, 1], [1, 1, 0, 1, 1, 1]), 2026) is None and f(y([1, 1, 1, 1]), 2026) is None
            and f(y([1, 1, 1, 1, 1]), 2027) is None and f([], 2026) is None)


# ── R706、R708：小字 ──
def check_text(app=APP, stk=STK):
    o = _node("\n".join([_grab(app, n) for n in ("fmt", "md", "dvmTxt", "dvmSub")] + [_grab(stk, "etfCards")]) + """
const A = [{ dvm: 14.59 }, { dvm: 1.5 }, { dvm: 1.49 }, { dvm: null }, { dvm: null, y1: 1 }, {}];
console.log(JSON.stringify([A.map(dvmTxt), A.slice(2).map(dvmSub).map(s => s.replace(/<.*?>/g, '')), dvmSub(A[0]), [A[0], A[2]].map(r => etfCards({ ...r, dvc: 6.46, c: 27.9, tv: 1, v: 1 }, '00892')[0][3])]));""")
    return o is None or o == [["前三年平均的 14.6 倍", "前三年平均的 1.5 倍", "", "配息未滿三年", "", ""], ["", "配息未滿三年", "", ""],
                              '<span class="sub2" style="white-space:normal;max-width:72px;margin-left:auto;color:var(--amber)" title="近一年配息是前三年平均每年配息的幾倍">前三年平均的 14.6&nbsp;倍</span>', ["每單位，近 365 天合計；前三年平均的 14.6 倍", "每單位，近 365 天合計"]]


def check_list(app=APP):
    """ETF 列表：配息率那一格；沒有 dvm（還沒重新匯出）時和原本相同。"""
    o = T133._etf("""const cell = () => [...view.innerHTML.matchAll(/<td class="num">([\\d.]+%[^]*?)<\\/td>/g)].map(m => m[1].replace(/<.*?>/g, '|')); renderEtf(); out.push(cell());
      Object.assign(ROWS['00679B'], { dvm: 2 }); Object.assign(ROWS['00982D'], { dvm: null, y1: 1 }); renderEtf(); out.push(cell(), view.innerHTML.includes('1.5 倍以上才寫'));""", app)
    return o is None or o == [["10.00%", "20.00%"], ["10.00%|前三年平均的 2.0&nbsp;倍|", "20.00%|未滿一年|"], True]


def check_cmp(cmp=CMP):
    return ("fmt(v.r, 2) + '%' + (e && !v.s ? dvmSub(e) : '')}${s2(v.s)}</td>" in cmp and "${tdv(S[j].dv, R[r.c])}" in cmp and "R = L.etfs?.rows || {}" in cmp)


# ── R709～R711：選股 ──
def check_scr(app=APP):
    line = next((x for x in _grab(app, "SCREEN_CONDS").splitlines() if x.startswith("  { id: 'dv5'")), "")
    col = next((x for x in _grab(app, "SCR_COLS").splitlines() if x.startswith("  dv5: ")), "")
    o = _node("\n".join(_grab(app, n) for n in ("isNum", "scrParse", "scrQuery", "SCREEN_PRESETS")).replace("const scrQuery", "const SCREEN_CONDS = [{ id: 'dvs' }, { id: 'tv' },\n" + line + "\n];\nconst scrQuery") + "\nconst C = {\n" + col + """
}, c = SCREEN_CONDS[2], X = [[9, 9], [7, 10], [6.9999, 10], [5, 10], [4.9, 10], null, undefined].map(dv5 => ({ dv5 })), p = SCREEN_PRESETS.find(p => p[0] === '9');
console.log(JSON.stringify([[70, 50].map(v => X.map(x => c.f(x, v))), c.def, c.opts, c.cols, X.slice(0, 6).map(C.dv5[1]).map(v => v && Math.round(v)), C.dv5[2](69.999, X[2]), p.slice(1), scrParse(p[2]), SCREEN_PRESETS.map(p => p[0]).join()]));""")
    T, F = True, False
    return bool(line and col) and (o is None or o == [[[T, T, F, F, F, F, F], [T, T, T, T, F, F, F]], 70, [50, 70], ["dv5"], [100, 70, 70, 50, 49, None], '6.9999～10<span class="sub2">最少是最多的 69%</span>',
                                                      ["每年配息、金額穩定", "dvs=5&dv5=70&tv=0.5"], {"dvs": 5, "dv5": 70, "tv": 0.5}, "1,2,3,4,5,6,7,8,9,r1,r2,r3"]
                                    and all(s in line for s in ("符合的一定連續 5 年以上", "從去年往前算 5 年", "配股、減資不換算", "拆不出現金", "逐年增加")))


# ── R712：搜尋 ──
SCR = "#/rank/screen?dvs=5&dv5=70&tv=0.5&xd=1&xn=1&xc=1&o=tv&ps=9"
WANT = {"穩定配息": [SCR], "每年配息": [SCR], "連續配息": [SCR], "ETF配息率": ["#/etf"], "ＥＴＦ 配息率": ["#/etf"], "外資賣超": ["#/rank/f-"], "法人賣超": ["#/rank/n-"], "投信賣超": ["#/rank/t-"], "融資減少": ["#/rank/m-"],
        "外資連買": ["#/rank/fs"], "近期除息": ["#/rank/dv"], "即將除權息": ["#/today/ov"], "即將除息": ["#/today/ov"], "排行": ["#/rank/n+", "#/rank/f+", "#/rank/t+"]}


def check_find(app=APP):
    o = T122.run(f"""const A = tab(), r = {json.dumps(list(WANT), ensure_ascii=False)}.map(A.type); store.set('tw.etfKind', 'u'); store.set('tw.etfMkt', 'TPEx'); A.App.etfQ = 'zz'; A.App.etfCols = 'perf';
      A.type('ETF配息率'); A.key('ArrowDown'); A.key('Enter'); r.push([A.out.hash, store.get('tw.etfKind'), store.get('tw.etfMkt'), store.get('tw.etfSort'), A.App.etfQ, A.App.etfCols]); store.delete('tw.etfSort'); A.type('ETF 列表'); A.key('ArrowDown'); A.key('Enter'); r.push(store.get('tw.etfSort') ?? null); return r;""", app)
    return o is None or o[:-2] == list(WANT.values()) and o[-2:] == [["#/etf", "all", "all", "dvr", "", "flow"], None]


def check_order(app=APP):
    """新的功能頁都接在原本 13 個的後面，原有結果與順序不變。"""
    f = _grab(app, "setupSearch")
    return f.index("'融資增加排行'") < min(f.index(f"'{n}'") for n in ("每年配息、金額穩定", "ETF 配息率排行", "法人賣超排行", "即將除權息"))


# ── 實際資料 ──
def test_data():
    L = json.loads(SRC("site/data/latest.json"))
    S, rows, f5 = json.loads(SRC("site/data/screen.json")), L["etfs"]["rows"], fn(EXP, "div_five")
    if "dv5" not in S or not any("dvm" in r for r in rows.values()):
        return print("  site/data 還沒重新匯出，略過實際資料")
    n = 0
    for c, r in rows.items():
        assert ("dvm" in r) <= ("dvc" in r), c
        if "dvm" not in r:
            continue
        ev = {d: x for d, x in ((e["d"], e["c"] / e.get("m", 1)) for e in json.loads(SRC(f"site/data/etfp/{c}.json")).get("dv", []))}
        near = [x for d, x in ev.items() if (D(L["date"]) - D(d)).days <= 365 and (D(max(ev)) - D(d)).days < 345]
        assert abs(sum(near) - r["dvc"]) < 1e-5 or len(near) < sum((D(L["date"]) - D(d)).days <= 365 for d in ev), c       # 近一年 = dvc，或同一季算到兩次時少一筆
        n += 1
    k = 0
    for c, v, s in zip(S["codes"], S["dv5"], S["dvs"]):
        y = json.loads(SRC(f"site/data/stocks/{c}.json")).get("dvy")
        assert v == (f5(y["y"], int(L["date"][:4])) if y else None) and (v is None or s >= 5), c                          # 有值的一定連續 5 年以上
        k += v is not None
    print(f"  實際資料：ETF {n} 檔、股票 {k} 檔相符")


def test_all():
    for f in (check_mult, check_wire, check_five, check_text, check_list, check_cmp, check_scr, check_find, check_order):
        assert f(), f.__name__


def test_docs():
    assert README.count("python3 tests/test_iter140.py ") == 1 and README.count("- 第 140 輪配息倍數與金額穩定：") == 1
    assert all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in HTML for n, s in (("app.js", APP), ("stock.js", STK), ("compare.js", CMP)))
    s = "\n".join([*(x for x in (README + EXP + APP + STK + CMP).splitlines() if "第 140 輪" in x or "dvm" in x or "dv5" in x), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/140").glob("*.md"))]).replace("'穩定配息、", "").replace("`穩定配息`", "")   # 只當搜尋用的詞，不顯示在畫面
    s = "\n".join(x for x in s.splitlines() if not x.startswith("| 0"))                     # ETF 清單的官方名稱不查
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


def test_contrast():
    R = [("沒留 20 天", check_mult, EXP, "days + 20) // 365", "days) // 365"), ("用資料日切", check_mult, EXP, "((ev[-1][0] - d).days + 20)", "((today - d).days + 20)"), ("超過 385 天也算", check_mult, EXP, ", int((today - d).days > 385))", ", 0)"), ("滿 365 天就不算", check_mult, EXP, "days > 385))", "days > 365))"),
         ("分割沒換", check_mult, EXP, "x / prod(m for s, m, _ in sp if d < s)) for d, x in ev if", "x) for d, x in ev if"), ("算到資料日之後", check_mult, EXP, " for d, x in ev if d <= today]", " for d, x in ev]"),
         ("未滿三年也算", check_mult, EXP, "if k(ev[0][0]) < 3 else", "if k(ev[0][0]) < 1 else"), ("沒接上", check_wire, EXP, "edv[code].update(etf_div_mult(", "dict(etf_div_mult("),
         ("今年沒發完也算", check_five, EXP, "if n(ly) >= max(n(ly - 1), 1) else", "if n(ly) else"), ("少一年也算", check_five, EXP, "len(w) == 5 and None", "len(w) > 3 and None"),
         ("1.5 倍不寫", check_text, APP, "r.dvm >= 1.5", "r.dvm > 1.5"), ("未滿一年寫兩次", check_text, APP, "r => r.y1 ? '' : r.dvm", "r => r.dvm"), ("沒有值也寫", check_text, APP, "r.dvm === null", "r.dvm == null"),
         ("列表沒接上", check_list, APP, "未滿一年</span>' : dvmSub(r))", "未滿一年</span>' : '')"),
         ("門檻反了", check_scr, APP, "x.dv5[0] * 100 >= x.dv5[1] * v - 1e-9", "x.dv5[0] * 100 <= x.dv5[1] * v"), ("百分比進位", check_scr, APP, "Math.floor(v + 1e-9)", "Math.round(v)"),
         ("沒設排序", check_find, APP, "if (s?.so) {", "if (0) {"), ("沒有穩定配息", check_find, APP, "'穩定配息、連續配息", "'連續配息")]
    for name, f, src, a, b in R:
        assert not f(_mut(src, a, b)), name
    assert not check_text(APP, _mut(STK, "'每單位，近 365 天合計' + (dvmTxt(E) && `；${dvmTxt(E)}`)", "'每單位，近 365 天合計'")) and not check_cmp(_mut(CMP, "tdv(S[j].dv, R[r.c])", "tdv(S[j].dv)"))
    print(f"  反證 {len(R) + 2} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter140 全部通過")
