"""第 87 輪（不連網、不連資料庫）：金控保險月營收補收（F87-1：OpenAPI 缺的公司改抓同月 CSV、11～15 日再收、check 提示）、
月營收「今年 vs 去年」加月增（F87-2）、小金額寫「萬」（F87-3）、類股指數表「顯示全部」鍵盤焦點與捲動錨點（F87-4）。
Python 用假請求、假資料庫游標執行；app.js、stock.js 片段取出在 node 執行。不寫死隨資料日變的數字。
test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter87.py
"""
import contextlib
import io
import json
import sqlite3
import sys
import types
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter03 as t3  # noqa: E402
import test_iter28 as T28  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402
import test_iter84 as T84  # noqa: E402
import test_iter86 as T86  # noqa: E402
from twstock import health  # noqa: E402
from twstock.collectors import catchup, revenue  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CSS, REV, CAT, HEA, README, ITER = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/app.css", "twstock/collectors/revenue.py",
                                                               "twstock/collectors/catchup.py", "twstock/health.py", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS                    # 含 RULES.md 禁用詞
D, T, CLOSED = t3.D, t3.T, t3.CLOSED
GAP_LINE = "另有 {n} 家停在較舊月份（上個月有、這個月沒有）：{codes}"
MOM_NOTE = "累計只算兩年都有資料的月份。月增是和上個月比較的官方公布值，1、2 月常受農曆年假期影響。"
README_T = "python3 tests/test_iter87.py                     # 第 87 輪測試（金控保險月營收補收、月營收月增、小金額寫萬、類股表顯示全部的鍵盤焦點）"


def _mod(src, name, pkg):
    m = types.ModuleType(name)
    m.__package__ = pkg
    exec(compile(src, name, "exec"), m.__dict__)
    return m


# ─── F87-1：收集（R429、R430）────────────────────────────────────────────
class _Resp:
    def __init__(self, text):
        self.content = text.encode("utf-8")


CSV = ("出表日期,資料年月,公司代號,公司名稱,營業收入-當月營收,營業收入-上月比較增減(%),營業收入-去年同月增減(%)\n"
       "115/12/16,115/11,B,b,200,-1.5,2.25\n115/12/16,115/11,C,c,300,,\n115/12/16,115/11,D,d,400,1,1\n")
API = [{"資料年月": "11511", "公司代號": "A ", "營業收入-當月營收": "100", "營業收入-上月比較增減(%)": "1.234", "營業收入-去年同月增減(%)": "-2"},
       {"資料年月": "11511", "公司代號": "B", "營業收入-當月營收": "", "營業收入-上月比較增減(%)": "", "營業收入-去年同月增減(%)": ""}]


def _fetch(rev, need, api=API, csv=CSV):
    calls = []

    def req(method, url, expect_json=True, **kw):
        calls.append(url)
        if "openapi" in url:
            return api
        if isinstance(csv, Exception):
            raise csv
        return _Resp(csv)
    with mock.patch.object(rev, "request", req), contextlib.redirect_stdout(io.StringIO()) as out:
        got = rev.fetch_monthly_revenue("TWSE", 2026, 11, need)
    return {c: r["revenue"] for c, r in got.items()}, len(calls), out.getvalue()


def check_fetch(src=REV):
    rev = _mod(src, "twstock.collectors.revenue", "twstock.collectors")
    old = [dict(r, 資料年月="11510") for r in API]
    return (_fetch(rev, {"B", "C"}) == ({"A": 100, "B": 200, "C": 300}, 2, "")             # 營收空白（B）與不在 OpenAPI（C）只補這兩家，D 不寫
            and _fetch(rev, {"A"}) == ({"A": 100, "B": None}, 1, "") and _fetch(rev, set()) == ({"A": 100, "B": None}, 1, "")
            and _fetch(rev, {"Z"}, csv=CSV.split("\n")[0] + "\n")[:2] == ({"A": 100, "B": None}, 2)     # CSV 也沒有：不補、不出錯
            and _fetch(rev, {"B"}, api=old) == ({"B": 200, "C": 300, "D": 400}, 2, "")            # OpenAPI 還是上個月：照舊整份 CSV
            and _fetch(rev, {"C"}, csv=FetchError("x"))[:2] == ({"A": 100, "B": None}, 2) and "先寫 OpenAPI 的部分" in _fetch(rev, {"C"}, csv=FetchError("x"))[2])


class _Cur:
    def __init__(self, rows):
        self.rows, self.args = rows, []

    def execute(self, sql, *args):
        self.args.append(args)
        return self

    def fetchall(self):
        return self.rows


def check_collect(src=REV):
    rev, seen = _mod(src, "twstock.collectors.revenue", "twstock.collectors"), []
    cur = _Cur([("A", 1, 1), ("B", 0, 1), ("C", 0, 0)])
    conn = types.SimpleNamespace(cursor=lambda: cur, commit=lambda: None, close=lambda: None)
    rev.db = types.SimpleNamespace(connect=lambda: conn, to_json=json.dumps)
    rev.fetch_monthly_revenue = lambda mk, y, m, need=(): seen.append((mk, need)) or {}
    with contextlib.redirect_stdout(io.StringIO()):
        rev.collect_monthly_revenue(2027, 1)
    return seen == [("TWSE", {"B"}), ("TPEx", {"B"})] and cur.args[0] == (2027, 1, 2026, 12, date(2027, 2, 1), "TWSE")


def _plan(cat, now, counts, revenue_on):
    days = health.due_days(now, 10, CLOSED)
    st = {"alerts_at": None, "events_to": None, "revenue_on": revenue_on, "collected_at": None}
    return cat.make_plan(now, 10, t3._full_snapshot(days), st, CLOSED, counts)["revenue"]


def check_plan(src=CAT):
    cat = _mod(src, "twstock.collectors.catchup", "twstock.collectors")
    ok, gap, low = {(2026, 10): 1980, (2026, 11): 1975}, ["2881"], {(2026, 10): 1980, (2026, 11): 1500}
    got = [_plan(cat, T(12, d, 18), {**ok, "gap": gap}, D(12, 9)) for d in (10, 11, 15, 16)]
    return (got == [[], [(2026, 11)], [(2026, 11)], []]
            and _plan(cat, T(12, 12, 18), {**ok, "gap": gap}, D(12, 12)) == []              # 當天已收過
            and _plan(cat, T(12, 12, 18), {**ok, "gap": []}, D(12, 10)) == [] and _plan(cat, T(12, 12, 18), ok, D(12, 10)) == []
            and _plan(cat, T(12, 12, 18), {**low, "gap": gap}, D(12, 10)) == [(2026, 11)])   # 未達 98% 本來就排，不重複


def check_gap_sql(src=HEA):
    h = _mod(src, "twstock.health", "twstock")
    out = []
    for d in (date(2026, 12, 16), date(2027, 1, 5), date(2027, 2, 1)):
        cur = _Cur([("1589",)])
        out.append((h.revenue_gap(cur, d), cur.args[0]))
    db = sqlite3.connect(":memory:")                     # 第 89 輪 Q87-4：SQL 實際跑在記憶體資料庫，只列 11 月沒有、10 月有的代號
    db.executescript("CREATE TABLE stocks (stock_id, stock_code); CREATE TABLE monthly_revenue (stock_id, revenue_year, revenue_month);"
                     "INSERT INTO stocks VALUES (1, '1101'), (2, '1589'), (3, '2330'); INSERT INTO monthly_revenue VALUES (1, 2026, 10), (1, 2026, 11), (2, 2026, 10), (3, 2026, 11);")
    return h.revenue_gap(types.SimpleNamespace(execute=lambda sql, *a: db.execute(sql, a)), date(2026, 12, 16)) == ["1589"] and out == [(["1589"], (2026, 10, 2026, 11)), (["1589"], (2026, 11, 2026, 12)), (["1589"], (2026, 12, 2027, 1))]


def check_line(src=HEA):
    h, now = _mod(src, "twstock.health", "twstock"), T(12, 16, 23)
    days = health.due_days(now, 20, CLOSED)
    full, st = t3._full_snapshot(days), {"alerts_at": None, "revenue_on": D(12, 10)}
    rep = lambda rv: h.check_report(days, full, now, st, CLOSED, revenue=rv)
    ok, codes = {(2026, 10): 1980, (2026, 11): 1975}, [str(2800 + i) for i in range(12)]
    (t0, r0), (t1, r1), (t2, r2) = rep(ok), rep({**ok, "gap": ["1589"]}), rep({**ok, "gap": codes})
    l0, l1 = t0.split("\n"), t1.split("\n")
    i = next(k for k, s in enumerate(l0) if s.startswith("月營收 2026/11"))
    want12 = GAP_LINE.format(n=12, codes="、".join(codes[:10]) + "…")
    low = rep({(2026, 10): 1980, (2026, 11): 1500, "gap": codes})[0]
    return (l1 == l0[:i + 1] + [GAP_LINE.format(n=1, codes="1589")] + l0[i + 1:] and r0 == r1 == r2 == 0 and want12 in t2.split("\n")
            and rep({**ok, "gap": []}) == (t0, r0) and "停在較舊月份" not in low)                # 只在已齊時提示


def check_wiring(cat=CAT, hea=HEA):
    return ('closed, {**_revenue_counts(cur), "gap": health.revenue_gap(cur, now.date())}, financial_counts(cur)' in cat
            and '        revenue = {**revenue_counts(cur), "gap": revenue_gap(cur, now.date())}\n' in hea)


def test_collect():
    assert check_fetch() and check_collect() and check_plan() and check_gap_sql() and check_line() and check_wiring()


# ─── F87-2：月營收月增（R428）────────────────────────────────────────────
def check_rev(stk=STK, css=CSS):
    y = lambda m, p, c, mom, g: [[2025, m, p, None, None, None, 0], [2026, m, c, mom, g, None, 0]]
    rows = sorted(y(1, 100000, 110000, None, 10.0) + y(2, 100000, 60000, -4.26, 20.0) + y(3, 100000, 120000, 5.0, 20.0) + [[2025, 4, 90000, None, None, None, 0]]
                  + [[2026, 5, 90000, 1.5, 3.0, None, 0]])
    o = T84._rev(stk, f"console.log(JSON.stringify(R({json.dumps(rows)})));")
    if o is None:
        return True
    if o == "ERR":
        return False
    td = lambda c, v: f'<td class="rv-c num {c}">{v}</td>'
    m = lambda v: f'<span class="rv-m">月增 {v}</span></td>'
    return ("<th>去年同期（億）</th><th class=\"rv-c\">月增</th><th>年增</th></tr>" in o
            and td("dn", "-4.26%") + '<td class="num up">+20.00%<span class="sub2">官方</span>' + m("-4.26%") in o   # 年增、官方、月增
            and td("up", "+5.00%") + '<td class="num up">+20.00%' + m("+5.00%") in o
            and td("flat", "--") + '<td class="num up">+10.00%' + m("--") in o                                      # 1 月沒有月增
            and '<tr><td>2026/04</td><td class="num">--</td><td class="num">0.90</td>' + td("flat", "--") + '<td class="num flat">--' + m("--") in o
            and '<td class="rv-c"></td><td class="num' in o.split("<b>2026 年累計</b>")[1] and MOM_NOTE in o and o.count('class="rv-m"') == 12
            and ".rv-m{display:none}@media (max-width:520px){#revBox .rv-c{display:none}#revBox .rv-m{display:block;font-size:11px;line-height:1.3;color:var(--text2)}}" in css)


def test_rev():
    assert check_rev()


# ─── F87-3：小金額寫「萬」（R427）──────────────────────────────────────────
VALS = [None, 0, -0.0, 0.00004, -0.00005, 0.004, 0.01, -0.04, 0.049, 0.05, -0.05, 0.2, 54.21, 506.77]
WANT = [["--", "flat"], ["0億", "flat"], ["0億", "flat"], ["0億", "flat"], ["0億", "flat"], ["+40萬", "up"], ["+100萬", "up"], ["-400萬", "dn"], ["+490萬", "up"],
        ["+0.1億", "up"], ["-0.1億", "dn"], ["+0.2億", "up"], ["+54.2億", "up"], ["+507億", "up"]]


def check_yi(app=APP):
    js = "\n".join(_grab(app, n) for n in ("fmt", "sgn", "cls", "yi"))
    o = _node(js + f"\nconsole.log(JSON.stringify({json.dumps(VALS)}.map(v => [yi(v), ycls(v)])));")
    return o is None or o == WANT


def test_yi():
    assert check_yi()


# ─── F87-4：類股表「顯示全部」鍵盤焦點（R431）───────────────────────────────
def check_more(app=APP, css=CSS):
    o = _node("""const App = {}; let sec, els, btn, focused = null;
const mk = (d, tag, id) => ({ tag, id, dataset: d, tabIndex: -1, matches(s) { return tag === 'th' ? s.includes('th.sort') : tag === 'tr' && s.includes('tr[data-sx]'); },
  click() { renderToday(); }, focus() { focused = this; } });
const view = { querySelectorAll: s => els.filter(el => s.split(', ').some(p => (/th\\.sort$|\\[data-k\\]$/.test(p) && 'k' in el.dataset) || (/\\[data-sx\\]$/.test(p) && 'sx' in el.dataset))) };
let more = true;
const $ = s => s === '#view' ? view : s === '#view .sx' ? sec : s === '#sxMore' ? (more ? btn : null) : null;
function renderToday() { els = [mk({ k: 'p' }, 'th'), mk({ sx: '食品' }, 'tr')]; btn = mk({}, 'button', 'sxMore');
  sec = { addEventListener(t, f) { if (t === 'keydown') sec.kd = f; } };
%s}
renderToday();
const key = (el, k) => { const e = { key: k, target: el, p: 0, preventDefault() { e.p = 1; } }; sec.kd(e); return e.p; };
const out = {};
let b = btn; out.enterP = key(b, 'Enter'); out.foc0 = App.sxFoc; b.click(); out.enter = [focused === btn, b !== btn, App.sxFoc];
focused = null; b = btn; out.spaceP = key(b, ' '); b.click(); out.space = focused === btn;
focused = null; btn.click(); out.mouse = focused;
focused = null; key(btn, 'Tab'); btn.click(); out.tab = focused;
focused = null; key(btn, 'Enter'); more = false; renderToday(); out.none = [focused, App.sxFoc];
console.log(JSON.stringify(out));""" % T86._kbd_src(app))
    return (o is None or o == {"enterP": 0, "foc0": ["more"], "enter": [True, True, None], "spaceP": 0, "space": True, "mouse": None, "tab": None, "none": [None, None]}) \
        and "#view:has(.sx){overflow-anchor:none}" in css and T86.check_kbd(app)


def test_more():
    assert check_more()


# ─── 文件、用詞、語法（R432）─────────────────────────────────────────────
def _new_lines():
    return [ln for s in (APP, STK, CSS, REV, CAT, HEA, README, ITER) for ln in s.splitlines() if "第 87 輪" in ln] + [GAP_LINE, MOM_NOTE, README_T]


def check_text(lines=None):
    lines = lines if lines is not None else _new_lines()
    js = [ln for ln in APP.splitlines() + STK.splitlines() if "第 87 輪" in ln or "sxFoc" in ln or "const yi =" in ln]
    return (len(lines) >= 10 and not [w for w in WORDS for ln in lines if w in ln]
            and not [x for x in (".at(", "replaceAll", "||=", "&&=", "??=") for ln in js if x in ln])


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    i = [n for n, ln in enumerate(il) if ln.startswith("- 第 86 輪（")]
    j = [n for n, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter86.py ")]
    return (len(i) == 1 and il[i[0] + 1].startswith("- 第 87 輪（") and len(j) == 1 and rl[j[0] + 1] == README_T
            and sum(ln.startswith("- 第 87 輪") for ln in rl) == 1)


def test_text():
    assert check_text() and check_docs()


RE_IN = CAT[CAT.index("        ym = revenue_month_for"):CAT.index("            plan[\"revenue\"].append(ym)") + 38]


# ─── 反證 ──────────────────────────────────────────────────────────────
def test_contrast():
    muts = [
        ("萬的單位", check_yi, (_mut(APP, "Math.round(n * 1e4) ? sgn", "Math.round(n * 1e2) ? sgn"),)),
        ("ycls 照舊 0.05", check_yi, (_mut(APP, "ycls = n => cls(n != null && !Math.round(n * 1e4) ? 0 : n)", "ycls = n => cls(n != null && Math.abs(n) < 0.05 ? 0 : n)"),)),
        ("官方與月增對調", check_rev, (_mut(STK, "(off(m) ? '<span class=\"sub2\">官方</span>' : '') + mt(m)", "mt(m).replace('</td>', '') + (off(m) ? '<span class=\"sub2\">官方</span>' : '') + '</td>'"),)),
        ("累計列沒有空格", check_rev, (_mut(STK, "<td class=\"rv-c\"></td>${pc(cy)}", "${pc(cy)}"),)),
        ("手機小字不藏月增欄", check_rev, (STK, _mut(CSS, "#revBox .rv-c{display:none}", ""))),
        ("沒有關捲動錨點", check_more, (APP, _mut(CSS, "#view:has(.sx){overflow-anchor:none}", ""))),
        ("按鈕不記下", check_more, (_mut(APP, " App.sxFoc = ['more'];", " 0;"),)),
        ("按鈕擋掉原生點擊", check_more, (_mut(APP, "t.id === 'sxMore') App.sxFoc", "t.id === 'sxMore') e.preventDefault(), App.sxFoc"),)),
        ("營收空白不補", check_fetch, (_mut(REV, '(got.get(c) or {}).get("revenue") is None', "c not in got"),)),
        ("CSV 整份寫入", check_fetch, (_mut(REV, "{c: extra[c] for c in miss if c in extra}", "extra"),)),
        ("上個月判斷用錯欄", check_collect, (_mut(REV, "{c for c, has_row, had in got if had and not has_row}", "{c for c, has_row, had in got if not has_row}"),)),
        ("再收集多一天", check_plan, (_mut(CAT, "health.REVENUE_DUE_DAY + 5", "health.REVENUE_DUE_DAY + 6"),)),
        ("再收集不看當天", check_plan, (_mut(CAT, RE_IN, "\n".join(ln[4:] for ln in RE_IN.split("\n"))),)),
        ("提示不看已齊", check_line, (_mut(HEA, 'gap = revenue.get("gap") if rev and rev[0] == OK else None', 'gap = revenue.get("gap")'),)),
        ("提示列 11 個", check_line, (_mut(HEA, "'、'.join(gap[:10])", "'、'.join(gap[:11])"),)),
        ("10 日也再收", check_plan, (_mut(CAT, "health.REVENUE_DUE_DAY < now.day", "health.REVENUE_DUE_DAY <= now.day"),)),
        ("缺漏改成都有", check_gap_sql, (_mut(HEA, "AND NOT EXISTS (SELECT 1 FROM monthly_revenue b", "AND EXISTS (SELECT 1 FROM monthly_revenue b"),)),
        ("月份對調", check_gap_sql, (_mut(HEA, '*((y - 1, 12) if m == 1 else (y, m - 1)), y, m)', 'y, m, *((y - 1, 12) if m == 1 else (y, m - 1)))'),)),
        ("用詞", check_text, (_new_lines() + ["營收" + sorted(WORDS)[0]],)),
    ]
    for name, check, args in muts:
        try:
            bad = check(*args)
        except Exception:
            bad = False
        assert not bad, name
    assert check_docs() and not check_docs(README.replace(README_T, ""))


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print(f"✅ {name}")
    print("全部通過")
