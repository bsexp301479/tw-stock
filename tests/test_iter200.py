"""第 200 輪測試：選股「市值 ≤」、匯入時代號少了開頭的 0、RSI／KD 根數不足的說明。
用法：python3 tests/test_iter200.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

APP, STK = ((ROOT / f"site/{n}.js").read_text(encoding="utf-8") for n in ("app", "stock"))


def check_mcl(app=APP):
    l = re.search(r"\n(  \{ id: 'mcl'.+)\n", app)[1]
    o = _node("const isNum = Number.isFinite;\nconst c = [%s][0]; console.log(JSON.stringify([c.opts, c.def, c.cols, [49.9, 50, 50.1, null, undefined].map(m => c.f({ mc: m }, 50))]));" % l)
    return (o is None or o == [[30, 50, 100], 50, ["mc"], [True, True, False, False, False]]) and "mcl: 'mc'" in app


def check_find(app=APP):
    """QA200-1：篩選條件名稱打「小型」找得到。"""
    l = re.search(r"\n(  \{ id: 'mcl'.+)\n", app)[1]
    o = _node("const App = { norm: s => s }, isNum = 1;\nconst scrFind" + app.split("const scrFind", 1)[1].split("\n", 1)[0] + "\nconst c = [%s][0]; console.log(JSON.stringify(['小型', '市值', '小型股 市值', '大型'].map(q => scrFind(c, q))));" % l)
    return o is None or o == [True, True, True, False]


def check_bak(app=APP):
    o = _node("""const N = { 6208: '日揚', '006208': '富邦台50', '0050': '元大台灣50', 2330: '台積電', '00679B': '元大美債20年' }, bakName = c => N[c], holdLoad = () => ({}), App = { watch: new Set() }, tlNum = Number, tlC = s => Math.round(s * 100);
""" + _grab(app, "bakPlan") + """
const P = ['6208\\t富邦台50\\t1000\\t90', '6208\\t日揚\\t1000\\t90', '6208 改名了 5 90', '50 元大台灣50 1 1', '006208\\t富邦台50\\t1\\t9', '6208 5 90', '2330 台積電 1 1', '6208\\t富邦台50 1號\\t5\\t90'].map(s => { const p = bakPlan(s); return p.add.length ? p.add[0][0] : p.bad[0][2]; });
console.log(JSON.stringify(P));""")
    m = "代號可能少了開頭的 0：這個名稱是 "
    return o is None or o == [m + "006208", "6208", "6208", m + "0050", "006208", "6208", "2330", m + "006208"]


def check_osc(stk=STK):
    l = re.search(r"    const few = .+\n    oLeg = i => .+\n.+;", stk)[0]
    o = _node("""const lg = (c, t) => t, fmt = String, mode = '週', d = [1], run = (osc, vals, C) => { const k = vals, rsi = vals; let oLeg; %s return oLeg(0); };
console.log(JSON.stringify([run('RSI', [null, null], [1, 2]), run('KD', [null], [1]), run('RSI', [50], [1]), run('KD', [50], [1])]));""" % l)
    return o is None or o == ["RSI (14)<span>週線只有 2 根，RSI 需 15 根以上</span>", "KD (9, 3, 3)<span>週線只有 1 根，KD 需 9 根以上</span>", 'RSI (14)RSI <b class="num">50</b>', 'KD (9, 3, 3)K <b class="num">50</b>D <b class="num">1</b>']


def check_real(app=APP):
    """真實資料：開頭是 0 的純數字代號，去掉 0 之後都擋下；正常的備份照樣全收。"""
    L = json.loads((ROOT / "site/data/latest.json").read_text(encoding="utf-8"))
    N = {c: s["n"] for c, s in {**L["stocks"], **L["etfs"]["rows"]}.items()}
    o = _node("const N = %s, bakName = c => N[c], holdLoad = () => ({}), App = { watch: new Set() }, tlNum = Number, tlC = s => Math.round(s * 100);\n" % json.dumps(N, ensure_ascii=False) + _grab(app, "bakPlan") + """
const f = g => bakPlan(Object.entries(N).map(([c, n]) => `${g(c)}\\t${n}\\t1000\\t50`).join('\\n')), a = f(c => c), z = Object.keys(N).filter(c => /^0\\d+$/.test(c)), b = bakPlan(z.map(c => `${+c}\\t${N[c]}\\t1000\\t50`).join('\\n'));
console.log(JSON.stringify([a.add.length, a.bad.length, z.length, b.add.length]));""")
    return o is None or o[0] == len(N) and o[1] == 0 and o[2] > 100 and o[3] == 0


def test_all():
    for f in (check_mcl, check_find, check_bak, check_osc, check_real):
        assert f(), f.__name__


def test_contrast():
    for name, f, s, a, b in [("只補一個 0", check_real, APP, "['0', '00', '000']", "['0']"), ("名稱只比開頭", check_bak, APP, "return m && t.startsWith(` ${m} `); });\n    if (z)", "return m; });\n    if (z)"),
                             ("沒有關鍵字", check_find, APP, "c.kw || '', ", ""), ("等於不算", check_mcl, APP, "x.mc <= v", "x.mc < v"), ("沒寫根數", check_osc, STK, "few || osc === 'KD' &&", "osc === 'KD' &&")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert not f(s.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
