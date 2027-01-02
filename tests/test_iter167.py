"""第 167 輪測試（不連網、不連資料庫）：比較頁的基本資料小表（U163-B5，R980～R986）。
全市場逐檔和選股表、ETF 列表、個股頁卡片的程式輸出比對；最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter167.py"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, CMP, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/compare.js", "site/index.html", "README.md"))
DATA = ROOT / "site" / "data"
_grab, _node = T56._grab, T56._node
LIB = "\n".join([_grab(APP, n) for n in ("fmt", "sgn", "cls", "esc", "md", "isNum", "yi", "streakTxt", "revMonth", "mon", "finQ", "finTag", "REV_BASE", "revLow", "epsLow", "spct", "int0", "topTxt", "revTag", "SCR_COLS", "screenRow", "MARGIN_BASE", "CORE_NOTE")]
                + [_grab(STK, n) for n in ("EV_LABEL", "evName")]) + "\nconst strip = h => h.replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|'), tds = h => h.match(/<td.*?<\\/td>/g);\n"
ETF_TD = re.search(r"\$\{E\.sd \? `(<td class=\"num\">\$\{r\.sz == null.*?</td>)` : ''\}", APP).group(1)      # ETF 列表的規模格


def check_market(cmp=CMP):
    """全市場：個股檔算出的四格 = 選股表同欄（含註記），個股頁卡片用的數字相同；ETF 規模 = ETF 列表。"""
    if not (DATA / "screen.json").exists():
        return True
    o = _node(LIB + _grab(APP, "twParts") + "\n" + _grab(cmp, "cmpInfo") + f"""
const fs = require('fs'), rd = p => JSON.parse(fs.readFileSync({json.dumps(str(DATA))} + '/' + p + '.json')), L = rd('latest'), S = rd('screen'), App = {{ now: () => Date.now(), latest: L, screen: S }}, bad = [], n = {{}};
S.rows = {{}}; S.codes.forEach((c, i) => {{ const r = S.rows[c] = {{}}; for (const k in S) if (Array.isArray(S[k]) && k !== 'codes') r[k] = S[k][i]; }});
const add = k => {{ n[k] = (n[k] || 0) + 1; }}, X = {{}}, own = ['股本變動', '未反映配股', '台灣掛牌股數'];
for (const c of Object.keys(L.stocks)) {{ const x = X[c] = rd('stocks/' + c), q = screenRow(c, L.stocks[c], S), b = cmpInfo([{{ c, x }}], L), t = tds(b.rows[0]), f = x.fund || {{}};
  ['pe', 'pb', 'ry', 'mc'].forEach((k, i) => {{ const v = SCR_COLS[k][1](q), want = `<td class="num ${{k === 'ry' ? cls(v) : ''}}">${{v == null ? '--' : SCR_COLS[k][2](v, {{ ...q, rm: null }})}}</td>`;
    const got = t[i].replace(/<span class="sub2"[^>]*>([^<]*)<\\/span>/g, (m, s) => own.includes(s) ? (add(s), '') : i < 2 && /^(位置 \\d+%|一年最低|一年最高)$/.test(s) ? '' : m); if (got !== want) bad.push([c, k, t[i], want]); if (v == null) add(k + ' --'); }});
  if (t[0].includes('股本變動') !== (q.cap === 1) || t[0].includes('未反映配股') !== !!x.uw || q.ry != null && strip(b.head) !== `|本益比|淨值比|營收年增|（${{mon(q.rm)}}）|市值|`) bad.push([c, '註記', t[0], b.head]);
  if (strip(t[0]).split('|')[1] !== fmt(f.pe, 2) || strip(t[1]).split('|')[1] !== fmt(f.pb, 2) || !b.note.includes(f.date ? '是 ' + md(f.date) + ' 官方值' : '是官方值')) bad.push([c, '個股頁', t]); }}
for (const [c, r] of Object.entries(L.etfs.rows)) {{ const g = cmpInfo([{{ c, x: {{}} }}], L), h = `{ETF_TD}`, w = strip(h).split('|'), t = strip(g.rows[0]).split('|');
  if (t[1] !== (r.sz == null ? '--' : w[1] + '億') || (t[2] || '').endsWith('投信公布') !== h.includes('投信公布') || g.head !== '<th>規模</th>' || !g.note.includes(md(L.etfs.sd))) bad.push([c, t, w]);
  add('ETF ' + (r.sz == null ? t[2] : r.szd ? '投信公布' : t[2])); }}
console.log(JSON.stringify([bad.length, bad.slice(0, 5), Object.keys(L.stocks).length, Object.keys(L.etfs.rows).length, n]));""")
    if o is None:
        return True
    if o == "ERR" or o[0]:
        return False
    if cmp == CMP:
        print("  股票", o[2], "檔 × 4 格、ETF", o[3], "檔：0 不符", json.dumps(o[4], ensure_ascii=False))
    return o[2] > 1500 and o[3] > 300


L0 = {"date": "2027-01-08", "stocks": {"A": {"n": "甲"}, "B": {"n": "乙"}, "C": {"n": "丙-DR"}, "D": {"n": "丁"}},
      "etfs": {"sd": "2027-01-02", "rows": {"E1": {"n": "戊", "sz": 7162.16}, "E2": {"n": "己", "sz": 45.26, "szd": "2027-01-07"}, "E3K": {"n": "庚", "sz": None}, "E4": {"n": "辛"}, "E5": {"n": "壬", "sz": 1.234}}}}
REV = lambda y, m, ry, rb=50000: [[y - 1, m, rb, 0, 0, 0, 0], [y, m, 60000, 0, ry, 0, 0]]
F0 = {"pe": 10, "pb": 1.5, "date": "2027-01-08"}
XS = {"A": {"name": "甲", "fund": F0, "revenue": REV(2026, 12, 20), "mt": {"mc": 10366.6}, "top": 202601}, "B": {"name": "乙", "fund": {**F0, "pe": None, "date": "2027-01-07"}, "revenue": REV(2026, 11, -5.5, 9999), "mt": {"mc": 45.4}},
      "C": {"name": "丙-DR", "fund": F0, "revenue": REV(2026, 11, 3), "mt": {"mc": 8}, "capchg": {"d": "2026-12-01", "t": "減"}, "ev": [{"d": "2026-12-01", "t": "減", "p": 1, "r": 2}], "uw": "2026-12-02"}, "D": {"name": "丁", "revenue": []}}


def check_mix(cmp=CMP):
    """公告期間各檔月份不同、混合比較、虧損、資料日不同、外幣計價、什麼都沒有的股票。沒有載入 screen.json（App.screen 未定義）。"""
    o = _node(LIB + _grab(cmp, "cmpInfo") + f"\nconst App = {{}}, L = {json.dumps(L0)}, X = {json.dumps(XS)}, f = a => {{ const r = cmpInfo(a.map(c => ({{ c, x: X[c] || {{}} }})), L); return [strip(r.head), r.rows.map(h => tds(h).map(t => strip(t).slice(1, -1))), r.note, r.rows.join('')]; }};" + """
console.log(JSON.stringify([f(['A', 'E1', 'B', 'E3K']), f(['C', 'D', 'E4']), f(['E1', 'E2', 'E5']), f(['A']), f(['B', 'C'])]));""")
    if o is None:
        return True
    if o == "ERR":
        return False
    a, c, e, one, same = o
    no = ["--"] * 3
    return (a[0] == "|本益比|淨值比|營收年增|市值／規模|" and a[1] == [["10.00|2026Q1 |占六成以上", "1.50", "+20.00%|（2026/12）", "10,367億"], no + ["7,162億|估計"], ["--|資料 01/07", "1.50|資料 01/07", "-5.50%|基期低|（2026/11）", "45.4億"], no + ["--|外幣計價，不估計"]]
            and "是 01/08 官方值" in a[2] and "各檔月份不同，標在數字下方" in a[2] and "01/02 集保單位數" in a[2] and "ETF 沒有本益比" in a[2]
            and c[0] == "|本益比|淨值比|營收年增|（2026/11）|市值／規模|" and c[1] == [["10.00|股本變動|未反映配股", "1.50|股本變動|未反映配股", "+3.00%", "8.0億|台灣掛牌股數"], ["--"] * 4, no + ["--|等下一次集保資料"]] and 'title="12/01 減資，官方值可能尚未調整"' in c[3] and "2026/11" not in c[1][0][2]
            and "「占六成以上」" in a[2] and "官方沒有提供" not in a[2] and "官方沒有提供" in c[2] and "「占六成以上」" not in c[2] and "標「估計」的 ETF 規模 = " in e[2] and "規模是估計" not in e[2]   # QA167-1、3、5
            and e[0] == "|規模|" and e[1] == [["7,162億|估計"], ["45.3億|01/07 投信公布"], ["1.23億|估計"]] and "本益比" not in e[2]
            and one[0] == "|本益比|淨值比|營收年增|（2026/12）|市值|" and "月份不同" not in one[2] and "ETF" not in one[2] and "資料 01/07" not in one[3] and same[0] == "|本益比|淨值比|營收年增|（2026/11）|市值|")


def check_page(cmp=CMP):
    """只用已載入的檔（不讀 screen.json）；只列讀得到的檔，列序與顏色同上方的表。"""
    return ("screen.json" not in cmp and "loadScreen" not in cmp and cmp.count("const BI = X && cmpInfo(S, L);") == 1 and "<th>名稱</th>${BI.head}</tr>" in cmp
            and "${S.map((s, j) => `<tr><td style=\"white-space:normal;min-width:6em\"><i class=\"cmp-dot\" style=\"background:${col(j)}\"></i><a href=\"#/stock/${s.c}\"><b>${esc(nm(s.c))}</b></a></td>${BI.rows[j]}</tr>`).join('')}" in cmp)


def check_files(html=HTML, readme=README):
    new = "\n".join([_grab(CMP, "cmpInfo"), *(x for x in (CMP + readme).splitlines() if "第 167 輪" in x), SRC("docs/iterations/167/01-design.md")])
    return (f"compare.js?v={hashlib.sha1((ROOT / 'site/compare.js').read_bytes()).hexdigest()[:8]}\"" in html and "- 第 167 輪" in readme and "python3 tests/test_iter167.py" in readme
            and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_market, check_mix, check_page, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("compare.js?v=", "compare.js?v=0"))
    L = [("只取讀得到的檔", check_page, "${S.map((s, j) => `<tr><td style", "${list.map((s, j) => `<tr><td style"), ("多載 screen.json", check_page, "const BI = X && cmpInfo(S, L);", "await loadScreen(); const BI = X && cmpInfo(S, L);")]
    if _node("console.log(1)") is not None:
        L += [("少了 EPS 註記", check_mix, "{ top: x.top, nc: x.nc }", "{}"), ("少了股本變動", check_mix, "cap ? s2(", "0 ? s2("), ("少了配股註記", check_mix, "old + cs + (x.uw ? s2('未反映配股', `官方本益比、淨值比還沒反映 ${md(x.uw)} 的配股`) : '')) + td('pb'", "old + cs + '') + td('pb'"), ("淨值比沒標配股", check_mix, "td('pb', f.pb, {}, vp(x, 'pb') + old + cs + (x.uw ?", "td('pb', f.pb, {}, vp(x, 'pb') + old + cs + (0 ?"), ("沒說近 4 季", check_mix, "st.some(s => s.x.top) ?", "0 ?"), ("沒說官方沒有提供", check_mix, "st.some(s => !(s.x.fund || {}).date) ?", "0 ?"), ("少了基期低", check_mix, "rb: r.rb", "rb: null"),
              ("月份不同沒標", check_mix, "M.length > 1 ? s2(", "0 ? s2("), ("月份只看第一檔", check_mix, "M.length === 1 ? s2(", "M.length ? s2("), ("沒寫外幣計價", check_mix, "/[KC]$/.test(c) ?", "0 ?"), ("沒寫投信公布", check_mix, "e.szd ?", "0 ?"),
              ("資料日不同沒標", check_mix, "f.date && f.date !== fd ?", "0 ?"), ("DR 沒註明", check_mix, "x.mt && x.name.endsWith('-DR') ?", "0 ?"), ("ETF 少三格", check_mix, ".repeat(3)", ".repeat(2)"), ("月份沒寫年", check_mix, "ye(k) === ye(L.date) ?", "1 ?")]
        if (DATA / "screen.json").exists():
            L += [("規模小數位", check_market, "z >= 100 ? 0", "z >= 1000 ? 0"), ("營收取錯欄", check_market, "ry: r[4]", "ry: r[5]"), ("市值取週轉率", check_market, "(x.mt || {}).mc", "(x.mt || {}).to"), ("淨值比取本益比", check_market, "td('pb', f.pb", "td('pb', f.pe")]
    for name, f, a, b in L:
        assert CMP.count(a) == 1, (name, CMP.count(a))
        assert not f(CMP.replace(a, b)), name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter167 OK")
