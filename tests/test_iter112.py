"""第 112 輪（不連網、不連資料庫）：季報卡單季 EPS 柱圖可切換毛利率、營益率、稅後淨利率（R530～R534）。
取出 stock.js 的函式在 node 用假畫面執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter112.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]

KS = [202404, 202501, 202502, 202503, 202504, 202601, 202602, 202603]


def fin(gm, om, nm=None, t="ci"):
    ks = KS[-len(gm):]
    return {"t": t, "q": [[k, 1.0 + i, 5.0, g, o, 1000, 1.0] for i, (k, g, o) in enumerate(zip(ks, gm, om))], "c": {"e": 3, "ey": 1.0, "eb": 2},
            "e4": 4, "e4p": 3, **({"nm": nm} if nm else {})}


N8 = [None] * 8
A = fin([10.0, 20.0, 30.0, 25.0, 40.0, 0.0, None, 35.0], [-10.0, 30.0, 5.0, 6.0, 7.0, 8.0, 9.0, 12.5], [1.0, -2.0, 3.0, 4.5, 120.4, -150.6, 7.0, 8.1])
BIG = fin([50.0] * 8, [-12291550.0, 999.5, 999.4, -999.4, None, -1000.0, 5.0, None], [1.0] * 7 + [2000.0])
CASE = {"A": A, "BIG": BIG, "FH": fin(N8, N8, t="fh"), "BD": fin(N8, [1.0] * 7 + [None], t="bd"), "ONE": fin([None, None, 33.5], [None, None, 19.8], [None, None, 18.3]),
        "NEW": fin([None], [None], [None]), "OLD": fin([1.0] * 8, [2.0] * 8), "POS": fin([50.0, 100.0], [1.0, 2.0])}

DOM = """
const ls = {}, sets = [], localStore = (k, d, v) => { if (v === undefined) return ls[k] ?? d; ls[k] = v; sets.push(v); };
const noteHTML = a => a, epsLow = () => false; let seg, T, B, S, btns;
const box = { set innerHTML(h) { S = h; T = { innerHTML: h.match(/<div class="ch-label">(.*?)<\\/div>/s)[1] }; B = { innerHTML: h.match(/<div class="fin-bars">(.*)<\\/div>\\s*<div class="muted small"/s)[1] }; btns = []; } };
const span = { get innerHTML() { return T.span; }, set innerHTML(h) { T.span = h; }, set textContent(h) { T.span = h; } };
const $ = s => ({ '#finBox': box, '#finBox > .ch-label': T, '#finBox > .fin-bars': B, '#finT': span })[s];
const document = { querySelectorAll: s => s === '#finSeg button' ? btns : [] };
const onSeg = (id, f) => { if (id !== 'finSeg') throw id; seg = f; btns = [...T.innerHTML.matchAll(/data-v="(\\w+)" class="(\\w*)"/g)].map(m => ({ dataset: { v: m[1] }, on: m[2] === 'on', classList: { toggle(c, x) { btns.find(b => b.dataset.v === m[1]).on = x; } } })); };
const show = F => { seg = null; renderFin(F); renderMargin(F); return snap(); };
const snap = () => ({ seg: btns.map(b => b.dataset.v), on: btns.filter(b => b.on).map(b => b.dataset.v), t: T.span ?? T.innerHTML, b: B.innerHTML, s: S });
const go = v => { seg(v); return snap(); };
"""


def run(stk, body):
    js = "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "isNum", "segHTML")) + "\n" + "\n".join(_grab(stk, n) for n in ("qName", "qShort", "renderFin", "renderMargin"))
    return _node(js + DOM + f"const C = {json.dumps(CASE)};\nconsole.log(JSON.stringify((() => {{ {body} }})()));")


val = lambda x: [v.replace("&gt;", ">").replace("&lt;", "<") for v in re.findall(r'class="fb-v num"[^>]*>([^<]*)<', x["b"])]
geo = lambda x: [tuple(float(v) for v in g) for g in re.findall(r'<b style="top:([\d.]+)px"></b><i style="top:([\d.]+)px;height:([\d.]+)px"></i>', x["b"])]
cell = lambda x, n: re.search(rf'<div class="l">{n}</div><div class="v num [^>]*>([^<]*)</div><div class="s">去年同季 ([^<]*)<', x["s"]).groups()


def check_values(stk=STK):
    """R530、R531：數字與上方各格相同（這一季 = 最後一根，去年同季 = 倒數第 5 根）、標題寫單季與算法、切回 EPS 和原本一樣。"""
    o = run(stk, "const e = show(C.A); return [e, go('gm'), go('om'), go('nm'), go('eps'), sets];")
    if o in (None, "ERR"):
        return o is None
    e, g, m, n, back, sets = o
    ttl = lambda nm, num: f"近 8 季單季{nm}（%，單季{num} ÷ 單季營收）；灰柱只表示數值大小，「--」= 沒有資料或無法計算"
    same = all(cell(x, nm) == (val(x)[-1] + "%", val(x)[3] + "%") for x, nm in ((g, "毛利率"), (m, "營益率"), (n, "稅後淨利率")))
    return (e["seg"] == ["eps", "gm", "om", "nm"] and [x["on"] for x in (e, g, m, n, back)] == [["eps"], ["gm"], ["om"], ["nm"], ["eps"]] and sets == ["gm", "om", "nm", "eps"]
            and val(e) == [f"{i}.00" for i in range(1, 9)] and e["t"].startswith("近 8 季單季 EPS（元）") and (back["t"], back["b"]) == (e["t"], e["b"])
            and val(g) == ["10.0", "20.0", "30.0", "25.0", "40.0", "0.0", "--", "35.0"] and val(m) == ["-10.0", "30.0", "5.0", "6.0", "7.0", "8.0", "9.0", "12.5"]
            and val(n) == ["1.0", "-2.0", "3.0", "4.5", "120", "-151", "7.0", "8.1"] and same
            and (g["t"], m["t"], n["t"]) == (ttl("毛利率", "營業毛利"), ttl("營益率", "營業利益"), ttl("稅後淨利率", "歸屬母公司業主的淨利"))
            and 'title="2026 Q2 單季毛利率 --"' in g["b"] and 'title="2025 Q4 單季稅後淨利率 120.4%"' in n["b"] and re.findall(r'fb-l">(\w+)<', g["b"])[::7] == ["24Q4", "26Q3"])


def check_shape(stk=STK):
    """R532：從 0 起算，負值往下；缺資料高度 0、0% 留 1px；都是灰柱。"""
    o = run(stk, "show(C.A); const a = [go('gm'), go('om')]; show(C.POS); return a.concat(go('gm'));")
    if o in (None, "ERR"):
        return o is None
    g, m, pos = map(geo, o)
    near = lambda a, b: all(abs(x - y) < 0.01 for x, y in zip(a, b))
    return (len(g) == len(m) == 8 and near(g[4], (110, 0, 110)) and near(pos[0], (110, 55, 55)) and near(pos[1], (110, 0, 110)) and near(g[0], (110, 82.5, 27.5)) and near(g[5], (110, 110, 1)) and near(g[6], (110, 110, 0))
            and near(m[0], (82.5, 82.5, 27.5)) and near(m[1], (82.5, 0, 82.5)) and 'class="up"' not in o[0]["b"] + o[1]["b"] and 'class="dn"' not in o[1]["b"])


def check_big(stk=STK):
    """R532：±1000% 以上（999.5 起會進位）柱上寫 >999／<-999，滑過看原數字，並加一句說明；沒有這種季別時不加。"""
    o = run(stk, "show(C.BIG); return [go('om'), go('gm'), go('nm')];")
    if o in (None, "ERR"):
        return o is None
    m, g, n = o
    if not (m["b"].count("overflow:visible") == 3 and "overflow" not in g["b"] and m["t"].endswith("柱高照原數字，其他季的柱會很矮，請看柱上的數字") and "業外損益" not in m["t"] and "（多半是該季營收很小，或業外損益很大）" in n["t"]):   # QA112-1～3
        return False
    return val(m) == ["<-999", ">999", "999", "-999", "--", "<-999", "5.0", "--"] and "-12,291,550.0%" in m["b"] and "超過 ±999%（多半是該季營收很小）" in m["t"] and "±999%" not in g["t"]


def check_types(stk=STK):
    """R533、R534：沒有數字的不列；都沒有就不出切換；記住的選項不適用時先看 EPS 且不覆寫；換股票不殘留。"""
    o = run(stk, "ls.finV = 'gm'; return ['A', 'FH', 'BD', 'ONE', 'NEW', 'OLD', 'A'].map(k => show(C[k])).concat([sets, ls.finV]);")
    if o in (None, "ERR"):
        return o is None
    a, fh, bd, one, new, old, a2, sets, kept = o
    return ([x["seg"] for x in (fh, bd, one, new, old)] == [[], ["eps", "om"], ["eps", "gm", "om", "nm"], [], ["eps", "gm", "om"]]
            and a["on"] == ["gm"] and bd["on"] == ["eps"] and bd["t"].startswith("近 8 季單季 EPS") and fh["t"].startswith("近 8 季單季 EPS") and val(fh)[0] == "1.00" and val(new) == ["1.00"]
            and val(one) == ["--", "--", "33.5"] and one["t"].startswith("近 3 季單季毛利率") and set(val(old)) == {"1.0"} and a2 == a and sets == [] and kept == "gm")


def test_checks():
    for f in (check_values, check_shape, check_big, check_types):
        assert f(), f.__name__


def test_files():
    assert "if (tab === 'fund' && F) renderMargin(F);" in STK and STK.index("F.adj) renderAdj(F, data.bs, pn)") < STK.index("&& F) renderMargin(F);")
    assert f'stock.js?v={SHA(STK)}"' in HTML and README.count("python3 tests/test_iter112.py ") == 1 and README.count("- 第 112 輪獲利三率走勢：") == 1


def test_data():
    """匯出資料：三率逐季對齊 q；非一般業沒有毛利率與稅後淨利率。"""
    n = 0
    for p in (ROOT / "site" / "data" / "stocks").glob("*.json"):
        F = json.loads(p.read_text(encoding="utf-8")).get("fin")
        if F:
            n += 1
            assert "nm" not in F or len(F["nm"]) == len(F["q"]), p.name
            assert F["t"] == "ci" or ("nm" not in F and all(r[3] is None for r in F["q"])), p.name
    print(f"  有季報：{n:,} 檔")


def test_contrast():
    if _node("console.log(1)") is None:
        return
    fn = _grab(STK, "renderMargin")
    rows = [
        ("毛利率拿到營益率", check_values, "F.q.map(r => r[3])", "F.q.map(r => r[4])"), ("淨利率少一季", check_values, "F.nm || []", "(F.nm || []).slice(1)"), ("標題沒寫單季", check_values, "季單季${name}（%", "季${name}（%"),
        ("切回 EPS 不還原標題", check_values, "[$('#finT').innerHTML, B.innerHTML] = eps", "B.innerHTML = eps[1]"), ("切回 EPS 不還原柱", check_values, "[$('#finT').innerHTML, B.innerHTML] = eps", "$('#finT').innerHTML = eps[0]"),
        ("切換不記住", check_values, "localStore('finV', null, v);", ""), ("切換鈕狀態沒更新", check_values, "b.classList.toggle('on', b.dataset.v === v)", "0"), ("滑過沒有 %", check_values, "fmt(e, 1) + '%'", "fmt(e, 1)"),
        ("季別錯位", check_values, "const k = F.q[i][0]", "const k = F.q[0][0]"), ("100 以上寫小數", check_values, "Math.abs(e) < 100 ? 1 : 0", "1"),
        ("不從 0 起算", check_shape, "mx = Math.max(0, ...xs), mn = Math.min(0, ...xs)", "mx = Math.max(...xs), mn = Math.min(...xs)"), ("缺資料畫成 1px", check_shape, "e == null ? 0 : Math.max(", "Math.max("),
        ("0 線位置", check_shape, "<b style=\"top:${mx / span * H}px", "<b style=\"top:${H}px"), ("柱上色", check_shape, "<i style=", "<i class=\"up\" style="),
        ("極端值照寫", check_big, "big(e) ? (e > 0", "0 ? (e > 0"), ("極端值正負寫反", check_big, "(e > 0 ?", "(e < 0 ?"), ("極端值沒說明", check_big, "xs.some(big) ?", "false ?"), ("說明每次都加", check_big, "xs.some(big) ?", "true ?"),
        ("999.5 寫成 1,000", check_big, ">= 999.5", ">= 1000"), ("窄畫面截斷極端值", check_big, "${big(e) ? ' style=\"overflow:visible\"' : ''}", ""),
        ("沒寫業外", check_big, "v === 'nm' ?", "0 ?"), ("沒有數字也列", check_types, ".filter(o => o[2].some(isNum))", ""), ("金控也出切換", check_types, "if (!opts.length) return;", ""), ("不適用時照用", check_types, "opts.some(o => o[0] === saved) ? saved : 'eps'", "saved"),
        ("沒有讀記住的選項", check_types, "localStore('finV', 'eps')", "'eps'"), ("不適用時覆寫", check_types, "  draw(cur);", "  draw(cur); localStore('finV', null, cur);"),
    ]
    miss = []
    for name, f, a, b in rows:
        try:
            ok = f(STK.replace(fn, _mut(fn, a, b)))
        except (IndexError, KeyError, AttributeError, TypeError, ValueError):   # 改壞後輸出不成形也算擋下
            ok = False
        if ok:
            miss.append(name)
    assert not miss, miss


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
