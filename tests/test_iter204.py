"""第 204 輪測試：剛掛牌公司的市值股數、搜尋的常見說法與檔數、概念股說明與標籤順序。
用法：python3 tests/test_iter204.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter122 as T122  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402

from twstock import export  # noqa: E402

APP, STK, HLP, EXP = (Path(ROOT, p).read_text(encoding="utf-8") for p in ("site/app.js", "site/stock.js", "site/help.js", "twstock/export.py"))
G = {"industry": [("建材營造", 2), ("金融保險", 3), ("通信網路", 1), ("電器電纜", 1), ("運動休閒", 1), ("被動元件", 5)], "concept": [("散熱", 1), ("被動元件", 3)],
     "chain": [("製藥", 1), ("交通運輸及航運", 1), ("半導體", 1), ("印刷電路板", 1), ("電腦週邊", 1), ("被動元件", 51)]}
WANT = {"營建": ("建材營造", "industry", "類股 2 檔"), "建商": ("建材營造", "industry", "類股 2 檔"), "新藥": ("製藥", "chain", "產業鏈 1 檔"), "水冷": ("散熱", "concept", "概念股 1 檔"), "液冷": ("散熱", "concept", "概念股 1 檔"), "MLCC": ("被動元件", "concept", "概念股 3 檔"), "矽智財": ("半導體 › IP設計/IC設計代工服務", "chain", "子類別"), "筆電": ("電腦週邊 › 筆記型電腦", "chain", "子類別"), "壽險": ("金融保險", "industry", "類股 3 檔"),
        "網通": ("通信網路", "industry", "類股 1 檔"), "電線電纜": ("電器電纜", "industry", "類股 1 檔"), "自行車": ("運動休閒", "industry", "類股 1 檔"), "航空": ("交通運輸及航運 › 海陸空大眾運輸", "chain", "子類別"),
        "半導體設備": ("半導體 › 生產製程及檢測設備", "chain", "子類別"), "ABF": ("印刷電路板 › 硬板、軟板、IC載板製造", "chain", "子類別"), "光學鏡頭": ("電腦週邊 › 光學鏡片、鏡頭", "chain", "子類別")}


def check_search(app=APP):
    g = {k: [{"name": n, "codes": [f"x{i}" for i in range(c)] + ["沒有行情"]} for n, c in v] for k, v in G.items()}
    o = T122.run(f"""globalThis.subKey = (...a) => a.filter(Boolean).join('\\t'); globalThis.subPath = k => k.split('\\t').join(' › ');
      LAT.groups = {json.dumps(g, ensure_ascii=False)}; for (let i = 0; i < 51; i++) LAT.stocks['x' + i] = {{ n: '' }}; const A = tab(), rows = () => [...A.list.innerHTML.matchAll(/<a href="([^"]*)"[^>]*>.*?<span class="qn"[^>]*>(.*?)<\\/span><span class="px muted small">(.*?)<\\/span>/g)].map(m => m.slice(1, 4));
      const go = q => {{ A.type(q); A.key('ArrowDown'); A.key('Enter'); return [store.get('tw.group'), store.get('tw.focus')]; }}, r = {json.dumps(list(WANT), ensure_ascii=False)}.map(q => {{ A.type(q); const x = rows().filter(v => v[0] === '#/bubble'); return [x, go(q)]; }});
      A.type('半導'); const part = rows().map(v => v[1]); A.type('光學'); const opt = rows().length; A.type('被動元件'); const same = rows().map(v => v[2]); LAT.groups = {{}}; A.type('水冷'); return [r, part, opt, same, rows().length];""", app)
    if o is None:
        return True
    if isinstance(o, str):
        return o
    return (o[1] == ["半導體"] and o[2] == 0 and o[3] == ["類股 5 檔", "產業鏈 51 檔", "概念股 3 檔"] and o[4] == 0
            and all(x == [["#/bubble", n, t]] and f == n.replace(" › ", "\t") for (x, (_, f)), (n, _, t) in zip(o[0], WANT.values())))


def check_full(app=APP):
    """QA204-1：只有公司全名符合時，公司照舊列出，族群接在後面。"""
    f = _grab(app, "setupSearch")
    return "R = hits.filter(h => !h[1].al)" in f and "R.concat((R.length ? one : F.slice(0, 12))" in f and "fw: 1 }]), hits.filter(h => h[1].al))" in f and "...seg != null && { al: 1 }" in f


def check_names():
    """說法連到的族群、區段真的存在；沒有匯出資料時略過。"""
    p = ROOT / "site/data/latest.json"
    if not p.exists():
        return True
    g = json.loads(p.read_text(encoding="utf-8"))["groups"]
    return all(any(x["name"] == n.split(" › ")[0] and (" › " not in n or n.split(" › ")[1] in x["sub"]) for x in g[k]) for n, k, _ in WANT.values())


def check_shares(src=EXP):
    d = {"SHARE_GAP": export.SHARE_GAP}
    exec(re.search(r"^def unit_shares.*?(?=\n\n\n)", src, re.M | re.S).group(0), d)
    f, row = d["unit_shares"], lambda k, day="2026-12-24": (day, 1, 1, 1, 60, 1, k)
    return [f(6890, [row(7600)], (), 7600), f(6890, [row(7600)], (), 7650), f(6890, [row(7600)], (), None), f(6890, [row(7200)], (), 7200), f(100, [row(133)], (), 111),
            f(6890, [row(7600), row(None, "2026-12-25")], (), 7600), f(7600, [row(6890)], (), 6890)] == [7600, 6890, 6890, 6890, 100, 7600, 7600]


def check_tags(stk=STK):
    m = re.search(r"\$\{(tagFold\(\[.*?\]\))\}\n", stk, re.S).group(1)
    o = _node("const esc = s => s, grpTag = (k, n) => k[0] + n, tagFold = a => a, f = data => " + m + ";\nconsole.log(JSON.stringify([f({ chains: [['甲', 's', []], ['乙', 's', []]], concepts: ['丙', '丁'] }), f({ chains: [['甲', 's', []]] }), f({})]));")
    return o is None or o == [["c丙", "c甲", "c乙", "c丁"], ["c甲"], []]


def check_text(app=APP, hlp=HLP):
    return ("${App.group === 'concept' ? '<div class=\"muted small\"" in _grab(app, "renderBubble") and "概念股是本站挑選的幾檔，不是完整名單；" in app
            and "概念股是本站挑選的幾檔，不是完整名單。" in hlp and "產業鏈是櫃買中心" in hlp and "本站整理的分類" not in hlp and "剛掛牌的承銷新股還沒計入公司資料時" in hlp)


def test_all():
    for f in (check_search, check_full, check_names, check_shares, check_tags, check_text):
        r = f()
        assert r is True, (f.__name__, r)


def test_contrast():
    for name, f, s, a, b in [("打一半也列", check_search, APP, "p[2].split('、').includes(q)", "p[2].includes(q)"), ("不看族群在不在", check_search, APP, " && find(p[5], p[1])))", "))"), ("沒寫檔數", check_search, APP, "g?.codes ? `", "0 ? `"), ("含沒有行情的", check_search, APP, "g.codes.filter(c => App.latest.stocks[c])", "g.codes"),
                             ("沒連到區段", check_search, APP, "f: subKey(n, seg), ", ""), ("公司被族群取代", check_full, APP, "(R.length ? one", "(hits.length ? one"), ("不核對集保", check_shares, EXP, " and abs(x[-1][1] / held - 1) <= 0.005", ""), ("差一點也換", check_shares, EXP, "1.05 < x[-1][1] / n", "1 < x[-1][1] / n"),
                             ("概念股排最後", check_tags, STK, "(data.concepts || []).slice(0, 1)", "(data.concepts || []).slice(0, 0)")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert f(s.replace(a, b)) is not True, name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
