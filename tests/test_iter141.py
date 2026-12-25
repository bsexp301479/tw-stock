"""第 141 輪測試（不連網、不連資料庫）：F139-7 個股頁「今天」的大盤與同類股、F139-8 總覽今天漲跌最多的類股、F139-9 名詞「成交額」、Q140-1 近一年配息不重複算去年同一天。
實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter141.py"""
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter140 as T140  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, CMP, HLP, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/compare.js", "site/help.js", "site/index.html", "README.md"))
_grab, _node, _mut, D = T140._grab, T140._node, T140._mut, date.fromisoformat

G = lambda n, chg, up, dn, big=None, fr=True: {"name": n, "chg_1d": chg, "frames": [None, [1, 2, chg, 3, up, dn] if fr else None], **({"big": big} if big else {})}
LAT = {"date": "2026-12-23", "index": {"TAIEX": {"date": "2026-12-23", "p": -3.61}, "TPEX": {"date": "2026-12-23", "p": 0.5}}, "stocks": {"2330": {"n": "台積電"}},
       "groups": {"industry": [G("半導體", -4.27, 12, 189, ["2330", 73]), G("生技", 3.36, 76, 63), G("油電", 1.5, 3, 7), G("平", 0, 1, 1), G("數位", 1.19, 24, 12), G("資訊", 1.11, 20, 25), G("停", 9, 0, 0, None, False), G("甲<", -0.26, 8, 32)]}}
FMT = "\n".join(_grab(APP, n) for n in ("esc", "fmt", "sgn", "cls")) + "\nconst dayOf = () => '今天';"   # 第 176 輪：資料日是今天；其他日子在 test_iter176


# ── F139-7（R713～R715）：個股頁「今天」 ──
def day(stk, calls, lat=LAT):
    o = _node(f"{FMT}\n{_grab(stk, 'dayHTML')}\nconst App = {{ latest: {json.dumps(lat, ensure_ascii=False)} }}, T = s => s.replace(/<[^>]*>/g, '').replace(/　/g, ' ');\n"
              f"console.log(JSON.stringify({json.dumps(calls, ensure_ascii=False)}.map(a => [T(dayHTML(...a)), dayHTML(...a)])));")
    return o and [x[0] for x in o] + [o[0][1], o[1][1]]


def check_day(stk=STK):
    o = day(stk, [["TWSE", "半導體", False], ["TPEx", "生技", False], ["TPEx", None, True], ["TWSE", "沒有這類", False], ["TWSE", "停", False]])
    old = day(stk, [["TWSE", "半導體", False], ["TPEx", "生技", False]], {**LAT, "index": {"TAIEX": {"date": "2026-12-22", "p": 1.0}}, "groups": {}})
    return o is None or (o[:5] == ["今天 加權指數 -3.61% 半導體 -4.27% 漲12 跌189 台積電占 73%", "今天 櫃買指數 +0.50% 生技 +3.36% 漲76 跌63", "今天 加權指數 -3.61%", "今天 加權指數 -3.61%", "今天 加權指數 -3.61%"]
                         and 'data-gk="industry" data-gn="半導體"' in o[5] and '<b class="dn">-4.27%</b>' in o[5] and '<b class="up">+3.36%</b>' in o[6]
                         and old[:2] == ["今天 加權指數 尚未更新", "今天 櫃買指數 尚未更新"])                 # 指數不是資料日那天的不寫


def check_place(stk=STK):
    """接在股價那一行後面、標籤前面；沒有最新行情的（gone）不寫；類股連結由頁首的監聽處理（標籤也在頁首裡）。"""
    a = "</div>${gone ? '' : '\\n          ' + dayHTML(data.market, data.industry, !!E)}\n          <div class=\"tags\">"
    return stk.count(a) == 1 and stk.count("dayHTML(") == 2 and stk.count("$('#view .s-head').addEventListener('click', e => { const a = e.target.closest('a[data-gk]');") == 1


# ── F139-8（R716、R717）：總覽 ──
def check_group(app=APP):
    o = _node(f"{FMT}\n{_grab(app, 'groupDay')}\nconst L = {json.dumps(LAT, ensure_ascii=False)}, P = h => [...h.matchAll(/data-gn=\"([^\"]+)\"[^]*?<b class=\"(\\w+)\">([^<]+)<\\/b><span[^>]*>([^<]+)</g)].map(m => m.slice(1));\n"
              "const F = g => groupDay({ groups: { industry: g } }), g = L.groups.industry;\n"
              "console.log(JSON.stringify([P(F(g)), F([]), F(g.filter(x => x.chg_1d < 0)).includes('今天沒有漲的類股'), g[0].name]));")
    return o is None or o == [[["生技", "up", "+3.36%", "漲 76 跌 63"], ["油電", "up", "+1.50%", "漲 3 跌 7"], ["數位", "up", "+1.19%", "漲 24 跌 12"], ["半導體", "dn", "-4.27%", "漲 12 跌 189"], ["甲&lt;", "dn", "-0.26%", "漲 8 跌 32"]], "", True, "半導體"]


def check_go(app=APP):
    """點了切到類股、展開這一類；其他地方點了不動。"""
    i = app.index("  $('#gDay')?.addEventListener")
    o = _node("const App = {}, st = {}; let fn; const $ = () => ({ addEventListener: (t, f) => { fn = f; } }), setGroup = g => { st.g = g; }, localStore = (k, f, v) => { st[k] = v; };\n"
              + app[i:app.index("  $('#view .w-hold')", i)] + "\nconst c = n => fn({ target: { closest: () => n && { dataset: { gn: n } } } }); c(null); const a = JSON.stringify([App, st]); c('航運'); console.log(JSON.stringify([a, App, st]));")
    return app.count("${dtLine(L)}${groupDay(L)}</div>") == 1 and (o is None or o == ["[{},{}]", {"blOpen": "航運", "blAll": False, "blJump": 1}, {"g": "industry", "focus": "航運"}])


# ── Q140-1（R718）：近一年 = 資料日往前 365 天，去年同一天不算 ──
def check_year(src=EXP):
    f = T140.T125.fns(src)
    exec(T140._py(src, "div_screen"), f)
    row, scr = f["etf_div_row"], f["div_screen"]
    dv = lambda *ds: [{"d": str(d), "t": "息", "c": 1.0, "p": 20.0} for d in ds]
    q = dv("2025-12-23", "2026-03-24", "2026-06-23", "2026-09-22", "2026-12-23")                             # 季配，今天剛好除息
    if (row(q, D("2026-12-22"))["dvc"], row(q[:-1], D("2026-12-22"))["dvc"], row(q, D("2026-12-23"))["dvc"], scr(q, D("2026-12-23"))["dvk"]) != (5.0, 4.0, 4.0, 4) or row(q[:1], D("2026-12-23")) != {}:
        return False
    for md in ("02-28", "03-01", "12-31", "01-01", "02-29"):                                                # 每年同一天除息：任何一天都不會算到兩次，含閏年與跨年
        ev = dv(*(f"{y}-{md}" for y in range(2025, 2031) if md != "02-29" or y % 4 == 0))
        for i in range(800):
            t = D("2027-10-01") + timedelta(i)
            if len([r for r in ev if r["d"] <= str(t) and (row([r], t))]) > 1:
                return False
    return True


def check_same(stk=STK, cmp=CMP):
    """個股頁、比較頁：股利合計（原本就不含第 365 天）和股本變動的界線一致。"""
    J = lambda s, a, b: s.count(a) == 1 and b not in s
    return (stk.count("t - Date.parse(r.d) < 365 * 864e5") == 1 and J(stk, "!e.sp && t - Date.parse(e.d) < 365 * 864e5)", "!e.sp && t - Date.parse(e.d) <= 365")
            and J(cmp, "!e.sp && t - Date.parse(e.d) < Y)", "!e.sp && t - Date.parse(e.d) <= Y"))


def test_all():
    for f in (check_day, check_place, check_group, check_go, check_year, check_same):
        assert f(), f.__name__


def test_data():
    """實際資料：每檔只有一個類股、家數不超過成分股；ETF 的近一年配息等於個股檔第 364 天以內的合計（還沒重新匯出時，剛好差第 365 天那一次的略過）。"""
    L = json.loads(SRC("site/data/latest.json"))
    I = {g["name"]: g for g in L["groups"]["industry"]}
    assert all(s["i"] in I and c in I[s["i"]]["codes"] for c, s in L["stocks"].items()) and all(sum(g["frames"][-1][4:6]) <= len(g["codes"]) and g["frames"][-1][2] == g["chg_1d"] for g in I.values() if g["frames"][-1])
    n, skip = 0, []
    for c, r in L["etfs"]["rows"].items():
        a = [((D(L["date"]) - D(e["d"])).days, e["c"] / e.get("m", 1)) for e in json.loads(SRC(f"site/data/etfp/{c}.json")).get("dv", [])]
        s = [sum(x for k, x in a if k < m) for m in (365, 366)]
        if abs(s[0] - (r.get("dvc") or 0)) > 1e-5:
            assert abs(s[1] - r["dvc"]) < 1e-5, c
            skip.append(c)
        n += 1
    print(f"  實際資料：類股 {len(I)}、ETF {n} 檔相符" + (f"，還沒重新匯出 {skip}" if skip else ""))


def test_docs():
    assert _grab(APP, "ETF_DIV_NOTE").count("和「近一年配息」欄（資料日往前 365 天）的期間不完全相同，除息日前後幾天次數可能不同，相除會不一樣；") == 1        # QA141-1
    assert README.count("python3 tests/test_iter141.py ") == 1 and README.count("- 第 141 輪今天漲跌：") == 1
    assert HLP.count("成交額 = 當天成交的金額（億元，不到 0.1 億寫萬），") == 1
    assert all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in HTML for n, s in (("app.js", APP), ("stock.js", STK), ("compare.js", CMP), ("help.js", HLP)))
    s = "\n".join([*(x for x in (README + EXP + APP + STK).splitlines() if "第 141 輪" in x), _grab(APP, "groupDay"), _grab(STK, "dayHTML"), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/141").glob("*.md"))])
    s = "\n".join(x for x in s.splitlines() if not x.startswith("| 0"))                     # ETF 清單的官方名稱不查
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


def test_contrast():
    R = [("上櫃用加權", check_day, STK, "tw = etf || mkt === 'TWSE'", "tw = true"), ("ETF 用櫃買", check_day, STK, "tw = etf || mkt", "tw = mkt"), ("舊指數照寫", check_day, STK, "X?.date === L.date ? v(X.p)", "X ? v(X.p)"),
         ("沒有占比", check_day, STK, "${g.big ? ` <span", "${0 ? ` <span"), ("家數相反", check_day, STK, "漲${f[4]} 跌${f[5]}</span>${g.big", "漲${f[5]} 跌${f[4]}</span>${g.big"), ("沒有行情也寫", check_place, STK, "${gone ? '' : '\\n          ' + dayHTML", "${'' + dayHTML"),
         ("連結沒接上", check_place, STK, "$('#view .s-head').addEventListener('click'", "$('#view .tags').addEventListener('click'"),
         ("平盤算漲", check_group, APP, "g.chg_1d > 0", "g.chg_1d >= -1"), ("跌的順序反了", check_group, APP, "g.chg_1d < 0).reverse()", "g.chg_1d < 0)"), ("沒資料的也列", check_group, APP, ".filter(g => g.frames?.at(-1))", ".map(g => ({ ...g, frames: [g.frames.at(-1) || [0, 0, 0, 0, 0, 0]] }))"),
         ("改到原本的排序", check_group, APP, "(L.groups.industry || []).filter(g => g.frames?.at(-1)).sort(", "(L.groups.industry || []).sort("), ("沒切到類股", check_go, APP, "if (n) { setGroup('industry');", "if (n) {"), ("沒接上總覽", check_go, APP, "${dtLine(L)}${groupDay(L)}", "${dtLine(L)}"),
         ("ETF 算到去年同一天", check_year, EXP, 'r in dv if (today - date.fromisoformat(r["d"])).days < 365]', 'r in dv if (today - date.fromisoformat(r["d"])).days <= 365]'),
         ("選股算到去年同一天", check_year, EXP, '"權" and (today - date.fromisoformat(r["d"])).days < 365]', '"權" and (today - date.fromisoformat(r["d"])).days <= 365]'),
         ("合計算到去年同一天", check_same, STK, "Date.parse(r.d) < 365", "Date.parse(r.d) <= 365"), ("股本變動界線不同", check_same, STK, "!e.sp && t - Date.parse(e.d) < 365", "!e.sp && t - Date.parse(e.d) <= 365")]
    for name, f, src, a, b in R:
        assert not f(_mut(src, a, b)), name
    assert not check_same(STK, _mut(CMP, "Date.parse(e.d) < Y)", "Date.parse(e.d) <= Y)"))
    print(f"  反證 {len(R) + 1} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter141 全部通過")
