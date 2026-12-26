"""第 143 輪測試（不連網、不連資料庫）：F142-4 近期法說會、F142-5 搜尋與融資增加的說明。
實際資料只讀 site/data，還沒重新匯出時略過。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter143.py"""
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter45 as T45  # noqa: E402
import test_iter125 as T125  # noqa: E402
import test_iter133 as T133  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, HLP, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md"))
_grab, _node, D = T133._grab, T133._node, date.fromisoformat


# ── R731～R735：匯出 ──
def check_export(src=EXP):
    ns = {"re": re, "date": date, "defaultdict": defaultdict}
    exec("\n".join(re.findall(r"^IR_\w+ = .*$", src, re.M)) + "\n" + T125.T90._grab_py(src, "ir_export"), ns)
    M = "本公司受邀參加法人說明會"
    g = lambda *r: ns["ir_export"]([("2330", D("2026-12-" + a), D(b) if b else None, s) for a, b, s in r], D("2026-12-23")).get("2330", [])
    A, B = ("21", "2026-12-28", M), ("22", "2027-02-22", M)
    a, b = ["2026-12-28", "2026-12-21"], ["2027-02-22", "2026-12-22"]
    return (g(B, A) == [a, b]                                                                      # 依日期，跨年
            and g(("21", "2026-12-23", M), ("21", "2026-12-24", M)) == [["2026-12-24", "2026-12-21"]]   # 資料日當天與之前不列
            and g(A, ("22", "2026-12-28", M + "（元大）")) == [["2026-12-28", "2026-12-22"]]              # 同一天多則一場，發言日取最新
            and g(("21", None, M)) == [] and g(("21", "2026-12-28", "代子公司公告召開法人說明會")) == []
            and g(A, B, ("23", "2026-12-28", "公告取消法人說明會")) == [b]                              # 對得到日期：只拿掉那一場
            and g(A, ("23", "2026-12-23", "公告法人說明會停辦")) == [] == g(A, ("23", None, "取消法說會")) == g(A, ("23", "2026-12-30", "取消法說會"))   # 對不到：先前的都拿掉
            and g(A, ("22", "2026-12-28", "取消法說會"), ("23", "2026-12-28", M)) == [["2026-12-28", "2026-12-23"]]   # 取消後又公告
            and g(A, ("23", "2026-12-30", "原訂12/28法人說明會延期至12/30")) == [["2026-12-30", "2026-12-23"]]
            and g(A, B, ("23", "2026-12-28", "法人說明會因颱風延期")) == [b]                             # 仍寫原日期：不列
            and g(A, ("23", "2026-12-29", "(更正)" + M)) == [["2026-12-29", "2026-12-23"]]              # 更正成別天
            and g(A, B, ("23", "2026-12-28", "更正法說會地點")) == [["2026-12-28", "2026-12-23"], b]
            and g(("21", "2026-12-22", M), A, ("23", "2026-12-22", "更正法說會中英文簡報內容")) == [a]      # 更正已開過的，不影響之後的
            and g(A, ("23", "2026-12-23", "更正法說會簡報")) == [a]
            and all(g(A, B, ("23", "2026-12-28", s)) == [["2026-12-28", "2026-12-23"], b] and g(A, B, ("23", None, s)) == [a, b] and g(A, ("23", "2026-12-30", s)) == [["2026-12-30", "2026-12-23"]]
                    for s in ("法人說明會取消現場舉辦，改為線上", "法說會取消交通接駁", "法說會地點改至台北"))                     # QA143-1：照常舉辦；日期不同就改列新日期
            and all(g(A, B, ("23", "2026-12-28", s)) == [b] for s in ("取消線上法人說明會", "撤銷法人說明會公告", "因故不克參加法說會", "法人說明會改至116年1月5日"))
            and [bool(g(("21", "2026-12-28", s))) for s in ("本公司代重要子公司甲公告召開法說會", "公告代子公司甲召開法說會", "本公司與子公司受邀參加聯合法說會")] == [False, False, True])   # QA143-2


def check_sql(src=EXP):
    i = src.index("    ir_rows = cur.execute(")
    q = src[i:src.index("    conn.close()", i)]
    return (all(x in q for x in ("SELECT code, speak_date, fact_date, subject, clause FROM material_news", "clause = N'第12款' OR subject LIKE N'%法人說明會%' OR subject LIKE N'%法說會%'", "ORDER BY speak_date, speak_time, id", "days=366", "if mn_latest else []"))
            and 'if ir := {c: r for c, r in ir_export(ir_rows, latest_date).items() if c in snapshot}:\n        latest["ir"] = ir ' in src
            and 'latest["irx"] = sorted({str(said) for _, said, d, _ in ir_rows if d is None and said > latest_date - timedelta(days=14)})' in src)


# ── R736～R740：網站 ──
LAT = {"date": "2026-12-23", "mn": {"d": "2026-12-22"}, "stocks": {c: {"n": n} for c, n in (("1101", "甲"), ("2356", "乙<"), ("2330", "丙"), ("9999", "丁"))},
       "ir": {"1101": [["2026-12-24", "2026-12-21"]], "2330": [["2026-12-24", "2026-12-22"], ["2027-02-22", "2026-12-22"]], "2356": [["2026-12-28", "2026-12-22"]]}}


def site(body, app=APP, now="2026-12-23T22:00:00+08:00", lat=LAT):
    js = "\n".join(_grab(app, n) for n in ("esc", "md", "twParts", "irUp", "irRows", "irGap", "irBoard", "watchIr"))
    return _node(f"const App = {{ latest: {json.dumps(lat, ensure_ascii=False)}, watch: new Set(['2330']), now: () => new Date('{now}') }}, L = App.latest;\n{js}\nconst ls = h => [...h.matchAll(/stock\\/(\\w+)\\/mn\"><span class=\"num\">([^<]+)/g)].map(m => m[2] + ' ' + m[1]);\nconsole.log(JSON.stringify({body}));")


def check_list(app=APP):
    a = site("[ls(irBoard(L)), ls(watchIr()), irBoard(L).split('</summary>')[0].replace(/<[^>]+>/g, '').trim(), irBoard(L).includes('乙&lt;'), (irBoard(L).match(/aria-label=\"自選\"/g) || []).length, irBoard(L).includes('ir-box\" open') || irBoard(L).includes(' open>'), watchIr().includes('到 12/22 的公告'), irBoard(L).includes('以原始公告為準')]", app)
    return a is None or a == [["12/24 2330", "12/24 1101", "12/28 2356", "02/22 2330"], ["12/24 2330", "02/22 2330"], "近期法說會12/24 已知 2 場　共 4 場（到 12/22 的公告）", True, 2, False, True, True]


def check_gap(app=APP):
    """有公告但沒有收到舉辦日期的發言日要寫出來；沒有就不寫。"""
    G = "12/18、12/19 的公告沒有收到舉辦日期"
    a = site(f"[irBoard(L), watchIr()].map(h => h.includes('{G}'))", app, lat={**LAT, "irx": ["2026-12-18", "2026-12-19"]})
    return a is None or a == [True, True] and site("[irBoard(L), watchIr()].map(h => h.includes('沒有收到'))", app) == [False, False] == site("[irBoard(L), watchIr()].map(h => h.includes('沒有收到'))", app, lat={**LAT, "irx": []})


def check_day(app=APP):
    """當天整天都列，台灣時間隔天 0 點起不列；假日資料沒更新也一樣；都過了、沒有 ir、沒有自選就不輸出。"""
    f = lambda t, lat=LAT, b="ls(irBoard(L))": site(b, app, t, lat)
    if f("2026-12-24T23:59:00+08:00") is None:
        return True
    n = {k: v for k, v in LAT.items() if k != "ir"}
    return (len(f("2026-12-24T23:59:00+08:00")) == 4 and f("2026-12-24T16:01:00Z") == ["12/28 2356", "02/22 2330"] == f("2026-12-27T12:00:00+08:00") and f("2026-12-29T00:00:00+08:00") == ["02/22 2330"]
            and f("2027-02-23T09:00:00+08:00", b="[irBoard(L), watchIr()]") == ["", ""] == f("2026-12-24T09:00:00+08:00", n, "[irBoard(L), watchIr()]")
            and f("2026-12-24T09:00:00+08:00", b="[(App.watch = new Set(['9999', '0050']), watchIr())]") == [""])


def check_wire(app=APP, stk=STK):
    t = _grab(app, "renderToday")
    return ("    ${nxBoard(L)}\n    ${irBoard(L)}\n    ${alertBoard(L)}" in t and "$('#view details.ir-box')?.addEventListener('toggle', e => { App.irOpen = e.target.open; });" in t and "details.al-box:not(.nx-box):not(.ir-box)')" in t
            and "${App.latest.ir ? watchIr() : ''}" in _grab(app, "renderWatch") and stk.count("const IR = irUp(code);") == 1
            and "${IR.length ? `<a class=\"pill-nx pill\" href=\"#/stock/${code}/mn\">法說會 ${md(IR[0][0])}</a>` : ''}${data.mn && s?.mnr" in stk
            and stk.index("mnCard(data.mn, code)") < stk.index("  if (IR.length) $('#view .card.mn .sec-h')?.insertAdjacentHTML('afterend', ") and "（${md(x[1])} 公告）" in stk and "本站的公告收到 ${md(App.latest.mn.d)} 為止，之後新增、取消或改期請看原始公告" in stk
            and '<div class="s-head">\n        <div style="flex:1 1 0;min-width:0">' in stk)   # QA143-3、QA143-4


# ── R741、R742：搜尋、名詞 ──
NEW = ",\n    ['#/today/ov', '近期法說會', '法人說明會、業績說明會、業績發表會、投資論壇'], ['#/help/chip', '籌碼名詞說明', '千張大戶']]"
ASK = {"法說會": ["#/today/ov"], "法人說明會": ["#/today/ov"], "業績發表會": ["#/today/ov"], "投資論壇": ["#/today/ov"], "千張大戶": ["#/help/chip"], "千張": ["#/help/chip"], "籌碼": ["#/help/chip"]}


def check_search(app=APP):
    qs = list(ASK) + [q for q in {**T133.WANT, **T133.T122.WANT} if q not in ASK] + ["法人", "大戶", "說明", "投資", "業績", "會", "張", "即將", "除權息", "融資"]
    go = lambda a: T133.run(f"const A = tab(); return {json.dumps(qs, ensure_ascii=False)}.map(A.type);", a)
    if app.count(NEW) != 1:
        return False
    n, o = go(app), go(app.replace(NEW, "]"))
    return n is None or (n[:len(ASK)] == list(ASK.values()) and not any(o[:len(ASK)]) and all((a or [])[:len(b or [])] == (b or []) for a, b in zip(n, o)))   # 原有結果與順序不變


def check_help(hlp=HLP):
    H = T45._data(hlp)
    return H is None or T45.check_data(hlp) == [] and next(x for g in H for x in g[2] if x[0] == "margin")[2].endswith("融資增加表示借錢買、還沒還的張數變多，不表示股價會漲或跌；要和股價、融資使用率一起看。")


def check_files(html=HTML, readme=README):
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK), ("help.js", HLP)))
            and readme.count("python3 tests/test_iter143.py ") == 1 and sum(l.startswith("- 第 143 輪") for l in readme.splitlines()) == 1)


def test_export():
    assert check_export() and check_sql()


def test_site():
    assert check_list() and check_gap() and check_day() and check_wire()


def test_search_help():
    assert check_search() and check_help()


def test_files():
    assert check_files()
    seg = "".join(_grab(APP, n) for n in ("irUp", "irRows", "irGap", "irBoard", "watchIr")) + NEW + "".join(l for l in (STK + README + EXP).splitlines() if "第 143 輪" in l or "法說會" in l)
    assert not [w for w in WORDS if w in seg]


def test_data():
    L = json.loads(SRC("site/data/latest.json"))
    if "ir" not in L:
        return print("  還沒有重新匯出的資料（或沒有未來的場次），略過")
    for c, r in L["ir"].items():
        ds = [x[0] for x in r]
        assert c in L["stocks"] and ds == sorted(set(ds)) and all(L["date"] < d and s <= d and (D(d) - D(s)).days <= 366 for d, s in r), (c, r)
    print(f"  {len(L['ir'])} 檔、{sum(map(len, L['ir'].values()))} 場")


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("help.js?v=", "help.js?v=0"))
    R = [
        ("含資料日當天", check_export, EXP, "if d > latest_date]", "if d >= latest_date]"), ("子公司的也列", check_export, EXP, '(本公司)?代", s)', '(本公司)?X", s)'), ("取消字詞", check_export, EXP, "取消(?!", "甲(?!"), ("改線上也刪", check_export, EXP, "|.*改.{0,4}(?:線上|視訊))", ")"), ("接駁也刪", check_export, EXP, "(?:交通|接駁)", "(?:甲)"), ("地點改至也刪", check_export, EXP, "(?<!地點)改至", "改至"),
        ("延期字詞", check_export, EXP, '"延期|延後', '"延後'), ("對得到也不刪", check_export, EXP, "            del own[d]  ", "            pass  "), ("對不到不清", check_export, EXP, "            own.clear()", "            pass"),
        ("改地點也清", check_export, EXP, " and d not in own:", ":"), ("更正已開過的也清", check_export, EXP, "d and d > said and d not in own", "d and d not in own"), ("取消公告自己算一場", check_export, EXP, "if d and not IR_DROP.search(s)", "if d"),
        ("沒有第 12 款", check_sql, EXP, "clause = N'第12款' OR ", ""), ("清單外的代號", check_sql, EXP, " if c in snapshot}", "}"),
        ("過了還列", check_day, APP, ".filter(x => x[0] >= twParts(App.now()).date)", ""), ("用資料日", check_day, APP, ">= twParts(App.now()).date);\n// 依日期", "> App.latest.date);\n// 依日期"), ("當天就不列", check_day, APP, "x[0] >= twParts(App.now()).date);\n// 依", "x[0] > twParts(App.now()).date);\n// 依"),
        ("自選沒在前", check_list, APP, "d + (App.watch.has(c) ? 0 : 1) + c", "d + c"), ("沒跳脫", check_list, APP, "　<b>${esc(L.stocks[c].n)}</b>", "　<b>${L.stocks[c].n}</b>"), ("沒寫資料日", check_list, APP, "場（到 ${md(L.mn.d)} 的公告）", "場"),
        ("總覽沒寫沒有日期的", check_gap, APP, "為準。${irGap(L)}點", "為準。點"), ("自選沒寫沒有日期的", check_gap, APP, "small\">${irGap(L)}<", "small\"><"), ("沒有缺日期也寫", check_gap, APP, "L.irx?.length ?", "L.irx ?"), ("沒輸出沒有日期的", check_sql, EXP, "if d is None and said >", "if d is None and said <"),
        ("總覽沒接", check_wire, APP, "    ${irBoard(L)}\n", ""), ("自選沒接", check_wire, APP, "${App.latest.ir ? watchIr() : ''}", ""), ("處置卡的展開記錯", check_wire, APP, ":not(.nx-box):not(.ir-box)", ":not(.nx-box)"),
        ("少千張大戶", check_search, APP, "'千張大戶']]", "'']]"), ("寫成判斷", check_help, HLP, "不表示股價會漲或跌", "表示股價會漲"),
    ]
    for name, f, src, a, b in R:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name
    assert not check_wire(stk=STK.replace("const IR = irUp(code);", "const IR = [];"))
    print(f"  反證 {len(R) + 3} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
