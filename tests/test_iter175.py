"""第 175 輪測試（不連網、不連資料庫）：比較頁直接點同類股（U173-C4，R1040～R1043）、同一主旨的重大訊息合成一列（U173-C5，R1044～R1047）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter175.py"""
import collections
import hashlib
import html as H
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter48 as T48  # noqa: E402
import test_iter53 as T53  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, HTML, README, DOC = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md", "docs/iterations/175/01-design.md"))
DATA = ROOT / "site" / "data"
_grab, _node = T48._grab, T48._node
S = lambda n, i, tv: {"n": n, "i": i, "tv": tv}
LAT = {"stocks": {"1001": S("甲", "光電", 5), "1002": S("乙", "光電", 9), "1003": S("丙<b>", "光電", 90), "1004": S("丁", "光電", 7), "1005": S("戊", "光電", 80), "1006": S("己", "光電", 0), "1007": S("庚", "光電", 60), "1008": S("辛", "光電", 50), "1009": S("壬", "光電", 40),
                  "2001": S("子", "水泥", 1), "2002": S("丑", "水泥", None), "2003": S("寅", "水泥", 3), "3001": S("卯", "農業科技", 1), "4001": S("辰", None, 1), "4002": S("巳", None, 2)},
       "etfs": {"rows": {"0050": {"n": "元大台灣50"}, "0056": {"n": "元大高股息"}}}}


def _page(cmp, cases, click=None):
    """cases = [代號, 自選]；回傳各次的 [畫面, 網址]。click = 加入哪一檔（按同類股），結果接在最後。"""
    js = "\n".join([_grab(APP, n) for n in ("fmt", "sgn", "cls", "esc", "md")] + [_grab(STK, "adjFactors")]) + "\n"
    dom = T48.DOM.replace("addEventListener() {}", "addEventListener(t, f) { this['on' + t] = f; }").replace("DATA[c];", "DATA[/^00/.test(c) ? '0050' : '2330'];")
    assert dom.count("this['on' + t]") == 1 and "'0050' : '2330'" in dom
    return _node(js + f"const LL = {json.dumps(LAT)}, CASES = {json.dumps(cases)}, CK = {json.dumps(click)};" + dom + cmp + r"""
(async () => { const out = []; for (const [a, w] of CASES) { location.hash = '#/compare/' + a + '/20'; App.watch = new Set(w); await window.renderCompare(a, '20'); out.push([E['#view'].innerHTML, location.hash]); }
  if (CK) { let n = 0; REP.length = 0; window.redrawKeepScroll = () => { n++; }; E['#view .cmp'].onclick({ preventDefault() { n += 10; }, target: { closest: s => s.includes(CK[0]) ? { dataset: CK[1] } : null } }); out.push([location.hash, REP.length, n]); }
  console.log(JSON.stringify(out)); })().catch(e => console.log('"ERR"'));""")


PEER = re.compile(r'<div class="cmp-w small"><span class="muted">([^<]*)的同類股（([^，<]*)，依 11/28 成交額排列）：</span>(.*?)</div>')


def _peers(h):
    m = PEER.findall(h)
    return [(m[0][0], m[0][1], re.findall(r'data-peer="(\w+)"', m[0][2]))] if len(m) == 1 else m


def check_peer(cmp=CMP):
    """已在比較中的不列、取前 6、不足 6 檔、混合產業以最前面的股票為準、ETF 在最前、只有 ETF、空白、已滿、沒有類股、只有一檔的類股。"""
    o = _page(cmp, [["1001", []], ["1001,1003,1007", ["1002"]], ["2001", []], ["2001,1001", []], ["0050,1001,2001", []], ["0050,0056", []], ["", []], ["1001,1002,1003,2001", []], ["4001", []], ["3001", []]])
    if o is None:
        return True
    if o == "ERR":
        return False
    p = [_peers(x[0]) for x in o]
    return (p == [[("甲", "光電", ["1003", "1005", "1007", "1008", "1009", "1002"])], [("甲", "光電", ["1005", "1008", "1009", "1002", "1004", "1006"])], [("子", "水泥", ["2003", "2002"])], [("子", "水泥", ["2003", "2002"])],
                  [("甲", "光電", ["1003", "1005", "1007", "1008", "1009", "1002"])], [], [], [], [], []]
            and "1003 丙&lt;b&gt;</a>" in o[0][0] and "丙<b>" not in o[0][0] and o[1][0].index("自選：") < o[1][0].index("的同類股（") and all("的同類股（" not in x[0] for x in o[5:]))


def check_click(cmp=CMP):
    """按同類股：加在最後、期間不變、用 replaceState（不多一筆返回紀錄）、重畫一次；自選的按鈕照舊。"""
    a, b = (_page(cmp, [["1001", ["1002"]]], [k, {d: "1003"}]) for k, d in (("[data-peer]", "peer"), ("[data-add]", "add")))
    return a is None or a != "ERR" and b != "ERR" and a[-1] == b[-1] == ["#/compare/1001,1003/20", 1, 11]


def _cards(stk, L):
    return _node(T53._js(stk, APP, f"const L = {json.dumps(L)}, a = JSON.stringify(L), h = L.map(M => mnCard(M, '2330')); console.log(JSON.stringify([h, JSON.stringify(L) === a]));"))


ROW = re.compile(r'<div class="al-row mn-row"( style="display:none")?><span class="small muted num">([^<]*)</span>　<span class="mn-s">(.*?)</span>(?:<details class="note"><summary>同一主旨共 (\d+) 則，([\d/～]+)<i>展開</i></summary><div class="num">(.*?)</div></details>)?</div>')
NOTE = lambda n: f'<div class="muted small" style="margin-top:6px">共 {n} 則；主旨逐字相同、5 則以上的合成一列，各則的內容可能不同</div>'


def _model(r):
    """另外寫的對照：依主旨計數，5 則以上只留最新一則。"""
    n, seen, out = collections.Counter(x[2] for x in r), set(), []
    for d, t, s in r:
        if s in seen:
            continue
        w = lambda x: x[5:].replace("-", "/")
        if n[s] >= 5:
            seen.add(s)
            a = [x for x in r if x[2] == s]
            lo, hi = w(min(x[0] for x in a)), w(max(x[0] for x in a))
            out.append((f"{w(d)} {t}", s, str(n[s]), hi if lo == hi else f"{lo}～{hi}", [f"{w(x[0])} {x[1]}" for x in a]))
        else:
            out.append((f"{w(d)} {t}", s, "", "", []))
    return out


def _same(h, r):
    got, m = ROW.findall(h), _model(r)
    return ([(b, H.unescape(c), d, e, re.findall(r'<span class="nw">([^<]*)</span>', f)) for _, b, c, d, e, f in got] == m and [bool(x[0]) for x in got] == [i >= 10 for i in range(len(m))]
            and (f"顯示全部 {len(r)} 則</button>" in h) == (len(m) > 10) and (NOTE(len(r)) in h) == (len(m) < len(r)))


def check_group(stk=STK):
    B = {"f": "2026-10-28", "w": "2026-11-25", "x": []}
    d = lambda k, s: [f"2026-12-{k:02d}", "07:00", s]
    L = [[d(20 - i, "A<b>") if i % 2 else d(20 - i, f"x{i}") for i in range(10)], [d(20 - i, "A") for i in range(4)] + [d(9, "B")], [d(20 - i, "A") for i in range(5)] + [d(9, "A 1")],
         [d(20, "A") for _ in range(6)], [d(20 - i % 15, "A" if i < 5 else f"y{i}") for i in range(16)], [d(20 - i, "constructor") for i in range(5)], [["2027-01-03", "07:00", "A"], ["2027-01-02", "07:00", "A"]] + [d(30 - i, "A") for i in range(3)],
         [d(20 - i, "A") for i in range(8)] + [d(9, f"z{i}") for i in range(5)]]
    o = _cards(stk, [{**B, "r": r} for r in L])
    if o is None:
        return True
    return (o != "ERR" and o[1] and all(_same(h, r) for h, r in zip(o[0], L)) and "同一主旨" not in o[0][1] and "同一主旨共 5 則，12/11～12/19" in o[0][0] and "同一主旨共 6 則，12/20<i>" in o[0][3]
            and "顯示全部 16 則" in o[0][4] and "<b>" not in o[0][0].split("mn-row")[2] and "同一主旨共 5 則，12/28～01/03" in o[0][6])


def check_market(stk=STK, cmp=CMP):
    """全市場：每一檔的卡片和另外寫的對照相同；同類股和 latest 的類股、成交額相同。"""
    if not (DATA / "latest.json").exists():
        return True
    M = [x["mn"] for x in (json.loads(p.read_text(encoding="utf-8")) for p in sorted((DATA / "stocks").glob("*.json"))) if (x.get("mn") or {}).get("r")]
    o = _cards(stk, M)
    if o is None:
        return True
    if o == "ERR" or not all(_same(h, x["r"]) for h, x in zip(o[0], M)):
        return False
    L = json.loads((DATA / "latest.json").read_text(encoding="utf-8"))["stocks"]
    line = next(x for x in cmp.splitlines() if x.startswith("  const p1 = list.find(st)"))
    q = _node(f"const L = {{ stocks: {json.dumps(L)} }}, full = false, st = c => !!L.stocks[c]; console.log(JSON.stringify(Object.keys(L.stocks).map(c => {{ const list = [c];\n{line}\n return PE; }})));")
    by = collections.defaultdict(list)
    for c, s in L.items():
        by[s["i"]].append(c)
    bad = [c for c, p in zip(L, q) if p != sorted((x for x in by[L[c]["i"]] if x != c), key=lambda x: -(L[x]["tv"] or 0))[:6]]
    if stk == STK and cmp == CMP:
        print(f"  重大訊息 {len(M)} 檔、有合併的 {sum('同一主旨共' in h for h in o[0])} 檔；同類股 {len(L)} 檔、不足 6 檔的 {sum(len(p) < 6 for p in q)} 檔：0 不符")
    return not bad


def check_files(html=HTML, readme=README, doc=DOC):
    new = "\n".join([x for x in (CMP + STK + readme).splitlines() if "第 175 輪" in x] + [doc])
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("compare.js", "stock.js")) and "- 第 175 輪" in readme
            and "python3 tests/test_iter175.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_peer, check_click, check_group, check_market, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("compare.js?v=", "compare.js?v=0")) and not check_files(doc=DOC + "推薦")
    if _node("console.log(1)") is None:
        return
    L = [("已在比較中的也列", check_peer, CMP, " && !list.includes(c)).sort((a, b) => (L.stocks[b]", ").sort((a, b) => (L.stocks[b]"), ("已滿仍顯示", check_peer, CMP, "PI && !full ?", "PI ?"), ("只看第一項", check_peer, CMP, "p1 = list.find(st)", "p1 = [list[0]].find(st)"),
         ("以最後一檔為準", check_peer, CMP, "p1 = list.find(st)", "p1 = list.slice().reverse().find(st)"), ("沒有排序", check_peer, CMP, ".sort((a, b) => (L.stocks[b].tv ?? 0) - (L.stocks[a].tv ?? 0))", ""), ("沒有類股也列", check_peer, CMP, "PE = PI && !full", "PE = p1 && !full"),
         ("取 8 檔", check_peer, CMP, "(L.stocks[a].tv ?? 0)).slice(0, 6)", "(L.stocks[a].tv ?? 0)).slice(0, 8)"), ("名稱沒有跳脫", check_peer, CMP, '${PE.map(c => `<a href="#" class="chip" data-peer="${c}">${c} ${esc(nm(c))}', '${PE.map(c => `<a href="#" class="chip" data-peer="${c}">${c} ${nm(c)}'), ("按了沒反應", check_click, CMP, "[data-add],[data-peer]", "[data-add]"),
         ("加到 undefined", check_click, CMP, "a.dataset.add || a.dataset.peer", "a.dataset.add"), ("多一筆返回紀錄", check_click, CMP, "history.replaceState(null, '', l.length", "history.pushState(null, '', l.length"),
         ("4 則就合併", check_group, STK, "same(r[2]).length < 5", "same(r[2]).length < 4"), ("留最舊一則", check_group, STK, "M.r.findIndex(x => x[2] === r[2]) === i", "M.r.map(x => x[2]).lastIndexOf(r[2]) === i"), ("開頭相同就合併", check_group, STK, "x[2] === s)", "x[2].startsWith(s))"),
         ("依合併前的則數收起", check_group, STK, "R.length > 10 ?", "M.r.length > 10 ?"), ("按鈕則數變少", check_group, STK, "顯示全部 ${M.r.length} 則", "顯示全部 ${R.length} 則"), ("沒寫總則數", check_group, STK, "${cut ? `", "${0 ? `"),
         ("改到原資料", check_group, STK, "cut = R.length < M.r.length;", "cut = R.length < M.r.length; if (cut) M.r = R.concat(R);"), ("展開少了日期", check_group, STK, "a.map(x => `<span class=\"nw\">", "a.slice(1).map(x => `<span class=\"nw\">"), ("同一天寫成範圍", check_group, STK, "d0 === d1 ? d1 : ", ""),
         ("全市場排序", check_market, CMP, "(L.stocks[b].tv ?? 0) - (L.stocks[a].tv ?? 0)", "(L.stocks[a].tv ?? 0) - (L.stocks[b].tv ?? 0)")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        bad = src.replace(a, b)
        assert not (f(cmp=bad) if src is CMP else f(stk=bad)), name
    print(f"  反證 {len(L) + 3} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter175 OK")
