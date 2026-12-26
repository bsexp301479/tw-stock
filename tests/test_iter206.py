"""第 206 輪測試：搜尋順序、技術面訊號與名詞說明、人事異動公告、現金增資除權的說明。
用法：python3 tests/test_iter206.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter122 as T122  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402

APP, STK, CMP, HLP = (Path(ROOT, "site", p).read_text(encoding="utf-8") for p in ("app.js", "stock.js", "compare.js", "help.js"))
ETF = {"00631L": ["元大台灣50正2", 9], "0050": ["元大台灣50", 5], "00632R": ["元大台灣50反1", 7], "00675L": ["富邦臺灣加權正2", 3]}


def check_order(app=APP, cmp=CMP):
    """名稱相同的最前、槓桿與反向的最後，其餘依成交額；代號開頭不受影響；比較頁相同。"""
    rows = json.dumps({c: {"n": n, "tv": v} for c, (n, v) in ETF.items()}, ensure_ascii=False)
    st = "{ 2603: { n: '長榮', tv: 5 }, 2618: { n: '長榮航', tv: 6 }, 2607: { n: '榮運長榮', tv: 1 } }"
    q = "['元大台灣50', '台灣50', '元大 50', '正2', '0063', '長榮', '榮']"
    o = T122.run(f"LAT.stocks = {st}; LAT.etfs = {{ rows: {rows} }}; LAT.groups = {{}}; const A = tab(); return {q}.map(A.type);", app)
    p = _node(f"{_grab(cmp, 'cmpPick')}\nconst all = Object.entries({{ ...{st}, ...{rows} }}); console.log(JSON.stringify(['元大台灣50', '台灣50', '正2', '長榮'].map(x => cmpPick(all, x, []).map(r => r[0]))));")
    A, B, C, L = ["0050", "00631L", "00632R"], ["0050", "00631L", "00632R"], ["00631L", "00675L"], ["2603", "2618", "2607"]
    return (o is None or o == [A, B, B, C, ["00631L", "00632R"], L, ["2618", "2603", "2607"]] or o == [A, B, B, C, ["00631L", "00632R"], L, ["2607", "2618", "2603"]]) and (p is None or p == [A, B, C, L]) or (o, p)


def check_syn(app=APP):
    o = T122.run("LAT.groups = {}; const A = tab(); return ['自營商', '漲潮', '輪動', '觀望', '退潮'].map(A.type);", app)
    return o is None or o == [["#/help/inst"]] + [["#/help/quad"]] * 4 or o


def check_mn(stk=STK):
    o = _node("const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'), md = d => d.slice(5).replace('-', '/');\n" + _grab(stk, "coMn") + """
const f = (...s) => coMn({ r: s.map((x, i) => ['2026-12-2' + i, '10:00', x]) }).replace(/<[^>]*>/g, '').replace('（官方主旨原文）；上面的姓名是官方基本資料，可能還沒更新', '');
console.log(JSON.stringify([f('公告本公司董事長異動', '公告本公司總經理異動'), f('公告本公司董事長異動', '公告本公司董事會選任董事長'), f('公告財務長、發言人及總經理異動'), f('公告本公司發言人及代理發言人異動'), f('公告<b>董事長辭任'),
  ['公告本公司代理發言人異動', '公告本公司之子公司甲董事長異動', '公告本公司副總經理異動', '公告解除本公司新任總經理競業限制', '董事會授權董事長處分土地', '公告本公司總經理室處長晉升協理調整', '澄清媒體報導有關前董事長之司法案件辭任', '公告本公司新任執行副總經理', '公告本公司董事長訂定除息基準日及調整現金股利配息率', '富邦金控代越南富邦人壽公告董事長異動', '公告本公司事業群策略總經理派任', '對前任董事長提起民事解任之訴'].map(x => f(x)).join(''), coMn(null), coMn({ r: [] }), ['本公司董事會通過總經理派任案', '公告本公司總經理晉升執行長', '公告本公司發言人變動', '董事會推舉甲擔任董事長', '公告本公司財務長、發言人、公司治理主管、訴訟及非訴訟代理人異動'].filter(x => f(x)).length]));""")
    return o is None or o == ["12/20 公告「公告本公司董事長異動」、12/21 公告「公告本公司總經理異動」", "12/21 公告「公告本公司董事會選任董事長」", "12/20 公告「公告財務長、發言人及總經理異動」", "12/20 公告「公告本公司發言人及代理發言人異動」", "12/20 公告「公告&lt;b>董事長辭任」", "", "", "", 5] or o


def check_div(stk=STK):
    o = _node("const md = d => d.slice(5).replace('-', '/');\n" + _grab(stk, "divHTML") + """
const E = (d, t, k) => ({ d, t, k }), f = ev => divHTML([], 'TWSE', { d: ['2025-10-30'] }, false, ev).replace(/<[^>]*>/g, '').replace('股利與填息2025-10-30 起沒有除權息紀錄', '');
console.log(JSON.stringify([f(null), f([]), f([E('2026-11-20', '權', 'c'), E('2026-12-22', '權', 'c')]), f([E('2026-12-22', '減資', 'x')])]));""")
    return o is None or o == ["", "", "；12/22 的除權是現金增資（要出錢認購），不是股利，所以不列", ""] or o


def check_text(app=APP, stk=STK, hlp=HLP, cmp=CMP):
    return (cmp.count("/^\\d+[LR]$/.test(a[0]) - /^\\d+[LR]$/.test(b[0])") == 1 and "coHTML(data.co, data.market, data.mn)" in stk and "divHTML(data.dv, data.market, P, false, data.ev)" in stk and "只描述過去的價格，不代表之後的走勢；偏多、偏空可能幾天就互換" in stk and 'href="#/help/kd"' in stk
            and "輸入股數（1 張 = 1,000 股）與平均成本" in app and "K 由下往上穿過 D 叫黃金交叉" in hlp and "自營商是證券商用自己的資金買賣的部門" in hlp)


def test_all():
    for f in (check_order, check_syn, check_mn, check_div, check_text):
        r = f()
        assert r is True, (f.__name__, r)


def test_contrast():
    for name, f, s, a, b in [("沒有先列相同的", check_order, APP, "nm(s) === q ? 0 : /^", "0 ? 0 : /^"), ("槓桿沒有排後面", check_order, APP, "/^\\d+[LR]$/.test(c) ? 2", "/^\\d+[LR]$/.test(c) ? 1"), ("象限找不到", check_syn, APP, "漲潮、輪動、觀望、退潮']", "漲潮']"),
                             ("子公司也列", check_mn, STK, "/[子孫]公司|", "/"), ("訴訟也列", check_mn, STK, "|之訴|", "|"), ("副總也列", check_mn, STK, "副(董事長|總經理)|", ""), ("代理發言人也列", check_mn, STK, "|代理發言人|", "|"), ("重複列", check_mn, STK, "r && !out.includes(r)", "r"), ("股利也寫現增", check_div, STK, "const inc = (ev || []).filter(e => e.t === '權' && e.k === 'c')", "const inc = (ev || [])")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert f(s.replace(a, b)) is not True, name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
