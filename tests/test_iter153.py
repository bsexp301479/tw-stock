"""第 153 輪測試（不連網、不連資料庫）：產業鏈的子類別（A148-5，R861～R870）——匯出、成分股清單與選單、搜尋、個股頁標籤。
實際資料只讀 site/data（舊的 latest.json 沒有 sub 時略過那一段）。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter153.py"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter121 as T121  # noqa: E402
import test_iter122 as T122  # noqa: E402
import test_iter131 as T131  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md", "twstock/export.py"))
_grab = T56._grab

# 甲：設備在兩個區段同名（合併）、A 重複、Z 沒有行情、D 直接放在有子類別的區段；乙：沒有子類別的區段；「其他」在兩個區段都有
ROWS = [("甲", "上游", "基板", "A"), ("甲", "上游", "基板", "B"), ("甲", "上游", "R&amp;D/<b>\"", "B"), ("甲", "上游", "其他", "C"), ("甲", "上游", "", "D"), ("甲", "上游", "只有沒行情的", "Z"),
        ("甲", "設備", "", "C"), ("甲", "設備", "", "C"), ("甲", "設備", "", "E"), ("甲", "空的", "", "Z"), ("甲", "下游", "其他", "A"), ("乙", "基板", "", "B")]
RD = 'R&D/<b>"'
SUB = {"上游": {"基板": ["A", "B"], RD: ["B"], "其他": ["C"], "": ["D"]}, "設備": {"": ["C", "E"]}, "下游": {"其他": ["A"]}}


def built(src=EXP):
    m = T131.mod(src)
    groups, _, tree = m._load_chains(type("Cur", (), {"execute": lambda self, q: ROWS})())
    return m.chain_subs([{"name": n, "codes": c} for n, c in groups.items()], tree, set("ABCDE"))


def check_export(src=EXP):
    a, b = built(src)
    name = lambda g: {s: {k: [g["codes"][i] for i in ix] for k, ix in m.items()} for s, m in g["sub"].items()}
    return (name(a) == SUB and list(a["sub"]) == ["上游", "設備", "下游"] and name(b) == {"基板": {"": ["B"]}} and a["codes"] == ["A", "B", "C", "D", "Z", "E"]
            and "chain_subs(group_flows(chains, daily, dates, REPLAY), chain_tree, snapshot)" in src)


def check_data():
    """每一檔都在整條產業鏈裡、不重複；合起來就是整條；個股檔的標籤都找得到自己。"""
    f = ROOT / "site/data/latest.json"
    L = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"groups": {"chain": []}}
    G = {g["name"]: g for g in L["groups"]["chain"] if "sub" in g}
    for g in G.values():
        ix = [i for m in g["sub"].values() for v in m.values() for i in v]
        if {g["codes"][i] for i in ix} != {c for c in g["codes"] if c in L["stocks"]} or any(not v or len(v) != len(set(v)) for m in g["sub"].values() for v in m.values()):
            return False
    for c in ("2330", "3189", "2317", "1101") if G else ():
        for ch, seg, subs in json.loads((ROOT / f"site/data/stocks/{c}.json").read_text(encoding="utf-8")).get("chains", []):
            g = G[ch]
            if any(c not in [g["codes"][i] for i in g["sub"][seg][s]] for s in subs or [""]):
                return False
    return True


JS = r"""
  sub() { const T = cols(), L = __G, o = []; T.c.__L = L; let foc = null; const els = T.els, card = { style: {} };
    T.run("Object.assign(App, { group: 'chain', latest: { stocks: Object.fromEntries('ABCDE'.split('').map(c => [c, { n: c, c: 1, p: 1, n1: 1, n5: 1 }])), dates: ['2026-12-24'], flow_date: '2026-12-24', groups: { chain: __L, industry: [{ ...__L[0], sub: undefined }] } } })");
    T.run("{ const m = {}; localStore = (k, d, v) => v === undefined ? m[k] ?? d : void (m[k] = v); }");
    T.c.document.activeElement = { closest: () => null };
    Object.assign(els, { '#gTable': { innerHTML: '', closest: () => card, querySelectorAll: () => [], classList: { toggle() {} } }, '#gTitle': { textContent: '' }, '#gMeta': {}, '#gZ': {}, '#gSub': { focus: x => { foc = x.preventScroll; } } });
    const show = (k, g = 'chain', i = 0) => { T.c.__k2 = k; T.run(`localStore('focus', null, __k2); App.group = '${g}'; showGroup(App.latest.groups.${g}[${i}])`); return see(); };
    const see = () => { const m = els['#gMeta'].innerHTML; return [els['#gTitle'].textContent, [...els['#gTable'].innerHTML.matchAll(/data-code="(\w)"/g)].map(x => x[1]).sort().join(''), (m.match(/ selected>([^<]*)/) || [])[1], (m.match(/data-n="([^"]*)"/) || [])[1], /漲潮|5日|漲 1/.test(m)]; };
    o.push(show('甲'), show('甲\t上游\t基板'), show('甲\t上游'), show('甲\t上游\tR&D/<b>"'), show('甲\t下游\t其他'), show('甲\t設備'), show('甲\t上游\t沒有'), show('甲\t沒有'), show('乙\t基板'), show('甲\t上游\t基板', 'industry'), show('甲\t基板', 'chain', 1));
    show('甲\t上游\t基板'); o.push([...els['#gMeta'].innerHTML.matchAll(/<option.*?>(.*?)<\/option>/g)].map(m => m[1]));
    T.run("App.blAll = true; subPick({ target: { id: 'gSub', value: '甲\\t設備' } })"); o.push([see()[0], T.run('App.blAll'), foc, T.run("localStore('focus', '')")]); T.run("subPick({ target: { id: 'x', value: '乙' } })"); o.push(see()[0]);
    T.run("App.blOpen = '甲'"); const l = T.run('bubbleList(App.latest.groups.chain)'); o.push([[...l.matchAll(/data-code="(\w)"/g)].map(x => x[1]).join(''), (l.match(/<select/g) || []).length]);
    els['#gSub'] = { dataset: { n: '甲 › 設備' } }; els['#gTitle, #blBox tr.on b'] = { textContent: '甲' }; T.view.querySelectorAll = () => []; T.run("App.page = 'bubble'; App.slow = undefined"); o.push(T.run('listNow().n')); return o; },
"""
WANT = [["甲", "ABCDE", "全部（5 檔）", "甲", True], ["甲 › 上游 › 基板", "AB", "　基板（2 檔）", "甲 › 上游 › 基板", False], ["甲 › 上游", "ABCD", "上游，全部（4 檔）", "甲 › 上游", False],
        [f"甲 › 上游 › {RD}", "B", "　R&amp;D/&lt;b&gt;&quot;（1 檔）", "甲 › 上游 › R&amp;D/&lt;b&gt;&quot;", False], ["甲 › 下游 › 其他", "A", "　其他（1 檔）", "甲 › 下游 › 其他", False], ["甲 › 設備", "CE", "設備（2 檔）", "甲 › 設備", False]] + \
       [["甲", "ABCDE", "全部（5 檔）", "甲", True]] * 3 + [["甲", "ABCDE", None, None, True], ["乙", "B", "全部（1 檔）", "乙", True]] + \
       [["全部（5 檔）", "上游，全部（4 檔）", "　基板（2 檔）", "　R&amp;D/&lt;b&gt;&quot;（1 檔）", "　其他（1 檔）", "設備（2 檔）", "下游，全部（1 檔）", "　其他（1 檔）"], ["甲 › 設備", False, True, "甲\t設備"], "甲 › 設備", ["CE", 1], "甲 › 設備"]


def check_sub(app=APP):
    """選單、標題、成分股；選了子類別不列整條產業鏈的合計；找不到或換到類股時照整條；清單模式與上一檔／下一檔的名稱。"""
    G = [{**g, "quadrant": "漲潮", "net_5d": 1, "streak": 1, "frames": [[1, 0, 0, 1, 1, 0]]} for g in built()]
    old, T121.JS = T121.JS, T121.JS.replace("const S = {\n", "const S = {\n" + JS.replace("__G", json.dumps(G, ensure_ascii=False)), 1)
    try:
        o = T121.run(app, only=["sub"])
    finally:
        T121.JS = old
    return o is None or o.get("sub") == WANT


def check_search(app=APP):
    """原有結果不變，新的排在最後、最多 6 筆；一個字不找；同名都列、寫完整路徑；點了記下子類別並打開那一條產業鏈。"""
    G = built() + [{"name": f"丙{i}", "codes": ["A"], "sub": {"設備": {"": [0]}}} for i in range(9)] + [{"name": "舊", "codes": ["A"]}]
    Q = ["基板", "基", "其他", "設備", "r&d", "2330", "配息率", "上游基板", "甲"]
    names, T122.FNS = T122.FNS, T122.FNS + ("subKey",)
    try:
        o = T122.run(f"LAT.groups = {{ chain: {json.dumps(G, ensure_ascii=False)} }}; const A = tab(), q = t => {{ A.type(t); return [...A.list.innerHTML.matchAll(/class=\"qn\"[^>]*>([^<]*)<[^>]*><span class=\"px muted small\">([^<]*)/g)].map(m => m[2][0] + m[1]); }};"
                     f"const r = {json.dumps(Q, ensure_ascii=False)}.map(q); q('基板'); A.key('ArrowDown'); A.key('Enter'); r.push([A.App.blOpen, store.get('tw.focus'), A.out.hash]); q('丙1'); A.key('ArrowDown'); A.key('Enter'); r.push([A.App.blOpen, store.get('tw.focus')]); return r;", app)
    finally:
        T122.FNS = names
    return o is None or o == [["子甲 › 上游 › 基板", "子乙 › 基板"], [], ["子甲 › 上游 › 其他", "子甲 › 下游 › 其他"], ["子甲 › 設備"] + [f"子丙{i} › 設備" for i in range(5)], ["子甲 › 上游 › R&amp;D/&lt;b&gt;&quot;"], [],
                              ["名殖利率", "功ETF 配息率排行"], [], ["產甲"], ["甲", "甲\t上游\t基板", "#/bubble"], ["丙1", "丙1"]]


def check_tag(stk=STK, app=APP):
    """只有一個子類別的標籤開子類別，兩個以上或沒有的開區段；資料裡沒有的照舊開整條。"""
    js = "\n".join(_grab(app, n) for n in ("esc", "subKey")) + "\n" + "\n".join(_grab(stk, n) for n in ("GRP_NM", "grpTag"))
    o = T56._node(js + "\nconst App = { latest: { groups: { chain: " + json.dumps(built(), ensure_ascii=False) + r""" } } }, f = (n, s, b) => { const h = grpTag('chain', n, 'x', 't', s, b); return [(h.match(/data-gf="([^"]*)"/) || [])[1], (h.match(/（(.*)）/) || [])[1]]; };
      console.log(JSON.stringify([f('甲', '上游', '基板'), f('甲', '上游', ''), f('甲', '上游', 'R&D/<b>"'), f('甲', '上游', '只有沒行情的'), f('甲', '空的', ''), f('沒有', '上游', '')]));""")
    return ((o is None or o == [["甲\t上游\t基板", "點了看「基板」的成分股"], ["甲\t上游", "點了看「上游」的成分股"], ["甲\t上游\tR&amp;D/&lt;b&gt;&quot;", "點了看「R&amp;D/&lt;b&gt;&quot;」的成分股"]] + [[None, "點了看泡泡圖「甲」整條產業鏈"]] * 2 + [[None, None]])
            and "seg, subs.length === 1 ? subs[0] : '')" in stk and "localStore('focus', null, a.dataset.gf || a.dataset.gn);" in stk)


def check_wire(app=APP):
    b = _grab(app, "renderBubble")
    return ("['#blBox', '#gMeta'].forEach(s => $(s)?.addEventListener('change', e => subPick(e)));" in b and "g.name === focus.split('\\t')[0]" in b
            and "...s?.gk && { group: s.gk, focus: s.f || s.n }" in app and "G.find(g => g.name === $('#gTitle').textContent.split(' › ')[0])" in _grab(app, "gDraw"))


def check_files(html=HTML, readme=README):
    new = "\n".join(l for l in (APP + STK + EXP + readme).splitlines() if "第 153 輪" in l) + _grab(APP, "subOf") + _grab(APP, "subSel") + _grab(APP, "groupMeta")
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK))) and readme.count("python3 tests/test_iter153.py ") == 1
            and sum(l.startswith("- 第 153 輪") for l in readme.splitlines()) == 1 and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_export, check_data, check_sub, check_search, check_tag, check_wire, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(HTML.replace("stock.js?v=", "stock.js?v=0"))
    L = [("重複列", check_export, EXP, "if code not in (cs := tree[chain].setdefault(seg, {}).setdefault(sub, [])):", "if [cs := tree[chain].setdefault(seg, {}).setdefault(sub, [])]:"),
         ("含沒有行情的", check_export, EXP, 'enumerate(g["codes"]) if c in live}', 'enumerate(g["codes"])}'), ("空的也輸出", check_export, EXP, "for seg, m in sub.items() if m}", "for seg, m in sub.items()}")]
    if T56._node("console.log(1)") is not None:
        A, S = APP, STK
        L += [("別條也套用", check_sub, A, "ix = n === g.name && g.sub[seg]", "ix = g.sub[seg]"),
              ("找不到就空白", check_sub, A, "return ix.length ? {", "return key ? {"), ("成分股重複", check_sub, A, "[...new Set(Object.values(m).flat())]", "Object.values(m).flat()"), ("選單沒跳脫", check_sub, A, "' selected' : ''}>${esc(t)}", "' selected' : ''}>${t}"),
              ("仍列整條的合計", check_sub, A, "${g.key ? '<span", "${0 ? '<span"), ("仍列整條的漲跌", check_sub, A, "= g.key ? groupMeta(g) : `漲", "= `漲"), ("全部的檔數變少", check_sub, A, "(g.all || g.codes)", "g.codes"),
              ("清單沒換成分股", check_sub, A, "g.sub && g.name === open ? subOf(g) : g", "g"), ("選了沒重畫", check_sub, A, "App.blAll = false;\n  gDraw(); ", "App.blAll = false;\n  "), ("焦點不見", check_sub, A, "$('#gSub')?.focus({ preventScroll: true });", ""),
              ("上下檔名稱沒換", check_sub, A, "n: $('#gSub')?.dataset.n || ", "n: "),
              ("一個字也找", check_search, A, "if (q[1]) hits = hits.concat(like(", "if (q) hits = hits.concat(like("), ("不限 6 筆", check_search, A, ".slice(0, 6).map(([u, s])", ".map(([u, s])"), ("比對整條路徑", check_search, A, "{ n: b || seg, gk", "{ n: g.name + seg + b, gk"),
              ("沒寫路徑", check_search, A, "{ ...s, n: subPath(s.f) }", "s"), ("沒記子類別", check_search, A, "null, s.f || s.n);", "null, s.n);"), ("打開錯的", check_search, A, "blOpen: s.gn || s.n", "blOpen: s.n"), ("舊資料出錯", check_search, A, "Object.entries(g.sub || {})", "Object.entries(g.sub)"),
              ("多個時只開第一個", check_tag, S, "subs.length === 1 ? subs[0] : ''", "subs[0]"), ("沒有的也連", check_tag, S, "m && (!sub || m[sub])", "seg"), ("標籤沒記", check_tag, S, "a.dataset.gf || a.dataset.gn", "a.dataset.gn"),
              ("選單沒接", check_wire, A, "addEventListener('change', e => subPick(e))", "addEventListener('x', e => subPick(e))"), ("重新整理回第一個", check_wire, A, "g.name === focus.split('\\t')[0]", "g.name === focus")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 3} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter153 OK")
