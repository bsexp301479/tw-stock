"""第 139 輪測試（不連網、不連資料庫）：族群漲跌幅改用市值加權（R693、R694）、漲跌家數（R695）、象限說明（R696）。
實際資料只讀 site/data，還沒重新匯出時略過。執行：python3 tests/test_iter139.py"""
import json
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter56 as T56  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
FLOW, EXP, APP, README = (SRC(p) for p in ("twstock/analysis/flow.py", "twstock/export.py", "site/app.js", "README.md"))
_grab, _node = T56._grab, T56._node


def check_flow(src=FLOW):
    """大（市值 900，−1%，成交 1）、小（100，+10%，成交 99）、無成交（1000，漲跌 None）、停牌（那天沒有資料）、沒有股數（市值 0）。"""
    ns = {"__name__": "twstock.analysis.x", "__package__": "twstock.analysis"}
    exec(src, ns)
    days = list(range(20))
    row = lambda pct, cap, tv, net=1.0: {"net": net, "turnover": tv, "pct": pct, "cap": cap}
    daily = {"大": {d: row(-1.0, 900, 1) for d in days}, "小": {d: row(10.0, 100, 99) for d in days}, "無": {d: row(None, 1000, 0, 0.0) for d in days},
             "停": {d: row(5.0, 500, 7) for d in days[:-1]}, "缺": {d: row(-9.0, 0, 3) for d in days}}
    run = lambda *codes: ns["group_flows"]({"群": list(codes)}, daily, days, 2)[0]
    a, b, c, e = run("大", "小"), run("大", "小", "無"), run("大", "停"), run("缺")
    return (a["frames"][-1] == [10, 0.0, 0.1, 100, 1, 1] and a["chg_1d"] == 0.1 and a["turnover"] == 100 and a["net_5d"] == 10
            and b["frames"][-1] == [10, 0.0, 0.05, 100, 1, 1]                                       # 無成交：漲跌 0、市值照算，不算家數
            and c["frames"][-1][2:] == [-1.0, 1, 0, 1] and c["frames"][0] is None                      # 停牌那天不算
            and e["frames"][-1][2:] == [0.0, 3, 0, 1]                                              # 沒有股數：不算漲跌幅，不出錯
            and a.get("big") == ["大", 90] and c.get("big") == ["大", 100] and b.get("big") == ["無", 50] and "big" not in e and "big" not in run("大"))   # QA139-1


def check_days(src=FLOW):
    """QA139-2：每一天的漲跌幅、家數各自是那一天的，chg_1d 是最後一天。"""
    ns = {"__name__": "twstock.analysis.x", "__package__": "twstock.analysis"}
    exec(src, ns)
    days = list(range(21))
    daily = {c: {d: {"net": 0.0, "turnover": 1, "pct": s * (1.0 if d % 2 else -2.0), "cap": 100} for d in days} for c, s in (("a", 1), ("b", 1), ("c", 1))}
    g = ns["group_flows"]({"群": ["a", "b", "c"]}, daily, days, 2)[0]
    return [f[2:] for f in g["frames"]] == [[1.0, 3, 3, 0], [-2.0, 3, 0, 3]] and g["chg_1d"] == -2.0 and "big" not in g


def check_cap(src=EXP):
    """漲跌前的市值：一般 = 前收 × 當天股數；除權息當天 = 參考價；無成交 = 最後成交價；股數還沒公布沿用前一天；第一天就沒有成交 = 0。"""
    i = src.index("        px = ni = 0 ")
    j = src.index("            net_value.append(net)", i)
    ns = {"d_": [0, 1, 2, 3, 4], "c": [None, 100.0, 90.0, None, 99.0], "chs": [None, 2.0, -5.0, None, 9.0], "iss": [None, 1e8, 2e8, 2e8, None], "tv": [0, 1, 1, 0, 1],
          "total": [0] * 5, "window": {0, 1, 2, 3, 4}, "daily": {}, "code": "x", "YI": 1e8, "_pct": lambda c, ch: ch, "bw": [], "bonus_mult": lambda bw, d: 1}   # 第 270 輪：沒有等待上市的配股
    exec(textwrap.dedent(src[i:j]), ns)
    return [r["cap"] for r in ns["daily"]["x"].values()] == [0, 98.0, 190.0, 180.0, 180.0]


def check_sql(src=EXP):
    return ("i.total_net, x.issued" in src and "LEFT JOIN foreign_holdings x ON x.stock_id = d.stock_id AND x.trade_date = d.trade_date" in src
            and "fn, tn, dn, total, iss = zip(*rows)" in src)


def check_list(app=APP):
    js = T28.HELPERS + "\n" + _grab(app, "noteHTML") + "\n" + _grab(app, "bubbleList") + """
const App = { group: 'industry', latest: { dates: ['2026-12-23'], stocks: { 2308: { n: '台達電' } } } };
console.log(JSON.stringify(bubbleList([{ name: '甲', quadrant: '漲潮', frames: [[5, 1, -0.45, 100, 23, 56]], codes: [], big: ['2308', 74] }])));"""
    o = _node(js)
    return o is None or (o != "ERR" and '-0.45%<div class="muted" style="font-size:11px;white-space:normal"><span class="nw">漲23</span> <span class="nw">跌56</span></div>' in o
                         and "漲跌 = 成分股依市值加權，下面是漲跌家數；" in o and "台達電占 74%</div></td>" in o)


def check_page(app=APP):
    return ("sgn(f[2]) + `%（漲 ${f[4]} 跌 ${f[5]}）`" in _grab(app, "drawBubble") and "占市值 ${g.big[1]}%" in _grab(app, "groupMeta") and "`漲 ${g.frames.at(-1)[4]} 跌 ${g.frames.at(-1)[5]}　` + groupMeta(g)" in _grab(app, "showGroup")
            and "顏色：漲跌幅（成分股依市值加權）" in app and '<h2>資金象限</h2><span class="muted small">近 5 日法人買賣超，不是股價漲跌</span>' in app)


def test_code():
    assert check_flow() and check_days() and check_cap() and check_sql() and check_list() and check_page()
    assert not [p for p in ("site", "twstock") for f in (ROOT / p).rglob("*") if f.suffix in (".js", ".py", ".html") and "data" not in f.parts
                for w in ("成交額加權", "成交金額加權") if w in f.read_text(encoding="utf-8")]


def test_data():
    p = ROOT / "site/data/latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    G = [g for v in L.get("groups", {}).values() for g in v]
    if not G or len(G[0]["frames"][-1]) != 6:
        return print("  site/data 還沒重新匯出，略過實際資料")
    for g in G:
        assert g["chg_1d"] == g["frames"][-1][2]
        if L["flow_date"] == L["date"]:
            ch = [L["stocks"][c]["ch"] or 0 for c in g["codes"] if c in L["stocks"]]   # 今天停牌的不在 stocks
            assert g["frames"][-1][4:] == [sum(x > 0 for x in ch), sum(x < 0 for x in ch)], g["name"]
    print(f"  實際資料 {len(G)} 個族群的家數與成分股相符")


def test_contrast():
    tbl = [("chg_1d 用前一天", check_days, FLOW, "round(pct[-1], 2)", "round(pct[-2], 2)"), ("每天都寫最後一天的家數", check_days, FLOW, "*side[i]]", "*side[-1]]"),
           ("占比不寫", check_flow, FLOW, "if share >= BIG", "if share > 101"), ("清單沒寫占比", check_list, APP, "占 ${g.big[1]}%", ""), ("成分股卡沒寫占比", check_page, APP, "占市值 ${g.big[1]}%", ""),
           ("改回成交額", check_flow, FLOW, 'w += p * r["cap"]\n                    m += r["cap"]', 'w += p * r["turnover"]\n                    m += r["turnover"]'),
           ("分母用成交額", check_flow, FLOW, "w / m if m", "w / t if t"), ("沒有股數就出錯", check_flow, FLOW, "w / m if m else 0.0", "w / m"),
           ("家數反了", check_flow, FLOW, "side.append([up, dn])", "side.append([dn, up])"), ("平盤算漲", check_flow, FLOW, "up += p > 0", "up += p >= 0"),
           ("用今天的收盤", check_cap, EXP, "(px - (chs[i] or 0)) * ni", "px * ni"), ("無成交不算市值", check_cap, EXP, "px, ni = close or px,", "px, ni = close or 0,"),
           ("股數不沿用", check_cap, EXP, "iss[i] or ni", "iss[i] or 0"), ("沒有讀股數", check_sql, EXP, "i.total_net, x.issued", "i.total_net"),
           ("清單沒有家數", check_list, APP, '<span class="nw">漲${up}</span>', ""), ("說明沒改", check_list, APP, "依市值加權，下面是漲跌家數", "依成交額加權"),
           ("提示沒有家數", check_page, APP, "（漲 ${f[4]} 跌 ${f[5]}）", ""), ("成分股卡沒有家數", check_page, APP, "`漲 ${g.frames.at(-1)[4]} 跌 ${g.frames.at(-1)[5]}　` + ", ""),
           ("象限沒說明", check_page, APP, "近 5 日法人買賣超，不是股價漲跌", "近 5 日")]
    for name, f, src, a, b in tbl:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except (ZeroDivisionError, TypeError):
            ok = False
        assert not ok or _node("console.log(1)") is None and f is check_list, name
    print(f"  反證 {len(tbl)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter139.py ") == 1 and README.count("- 第 139 輪族群漲跌幅：") == 1
    s = "\n".join([*(ln for ln in (README + EXP + FLOW + APP).splitlines() if "第 139 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/139").glob("0[23]*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter139 全部通過")
