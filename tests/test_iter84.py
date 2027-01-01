"""第 84 輪（不連網、不連資料庫；只改 site/）：月營收官方年增標示（F82-3）、沒有去年同期時不寫累計（F82-5）、
資金象限標「近 5 日」、象限說明只描述流入流出、未滿一年 ETF 的配息小卡、泡泡清單日均差不寫「-0.0」（F82-6）、主動 ETF 權重欄換行（F82-8）。
畫面取出 app.js、stock.js 的函式或片段在 node 執行；檢查函式都接受原始碼字串，test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。
實際資料只檢查規則，不寫死檔數與日期。

  python3 tests/test_iter84.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
STK, APP, HTML, README, ITER = (SRC(p) for p in ("site/stock.js", "site/app.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OFF_NOTE = ('<div class="muted small" style="margin-top:6px">標「官方」的年增是官方公布值，和用該月、去年同月營收算出的結果差 5 個百分點以上，'
            '可能是公司重編了去年的營收。累計的去年同期要用重編後的數字，本站沒有收錄，也有月份無法從官方年增反推，所以寫「--」。</div>')
TAG, NO_YEAR = '<span class="sub2">官方</span>', "年沒有去年同期資料，不計算累計"
README_T = "python3 tests/test_iter84.py                     # 第 84 輪測試（月營收官方年增標示、沒有去年同期、幾處文字、主動 ETF 權重欄換行）"


# ─── F82-3、F82-5：月營收「今年 vs 去年同期」────────────────────────────────
def _rev(stk, body):
    """body 用 R(rows) 取得畫出的 HTML；沒有 Plotly 時函式在畫圖前結束。"""
    return _node(T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "noteHTML")) + "\n" + _grab(stk, "renderRevenueYoY") + r"""
const window = {}, box = { '#revBox': {}, '#revC': {} }, $ = k => box[k];
const amt = v => fmt(v / 1e5, v >= 1e7 ? 0 : v >= 1e5 ? 1 : 2), pc = v => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v) + '%'}</td>`;
const R = rows => { renderRevenueYoY(rows, amt, pc); return box['#revBox'].innerHTML; };
""" + body)


def _tr(h):
    """表格各列 → {列名: [儲存格 HTML]}"""
    return {re.sub("<.*?>", "", c[0]): c[1:] for c in (re.findall(r"<td[^>]*>(.*?)</td>", r) for r in re.findall(r"<tr[^>]*>(<td.*?)</tr>", h))}


def check_rev(stk=STK):
    """官方年增差 5 個百分點以上才標；去年為負用絕對值；去年 0、沒有年增、沒有去年都不標。"""
    y = lambda p, c, g, m: [[2025, m, p, None, None, None, 0], [2026, m, c, None, g, None, 0]]
    rows = [y(100000, 110000, 10.0, 1), y(100000, 60000, 20.0, 2), y(100000, 110000, 14.99, 3), y(100000, 110000, 15.0, 4), y(-100000, 50000, 150.0, 5), y(-100000, 50000, -150.0, 6),
            y(0, 50000, 30.0, 7), y(100000, 90000, None, 8), [[2026, 9, 80000, None, 33.0, None, 0]], y(100000, 110000, 5.0, 10)]
    a, b = sorted(sum(rows, [])), sorted(rows[0] + rows[2])
    o = _rev(stk, f"console.log(JSON.stringify([{json.dumps(a)}, {json.dumps(b)}].map(R)));")
    if o is None:
        return True
    if o == "ERR":
        return False
    t = _tr(o[0])
    return ([m for m in range(1, 11) if TAG in t[f"2026/{m:02}"][-1]] == [2, 4, 6, 10] and t["2026/02"][-1] == "+20.00%" + TAG + '<span class="rv-m">月增 --</span>' and t["2026/01"][-1] == "+10.00%" + '<span class="rv-m">月增 --</span>' and t["2026/08"][-1] == "--" + '<span class="rv-m">月增 --</span>'
            and "官方" not in t["2026 年累計9 個同期月份"][-1] and o[0].count(OFF_NOTE) == 1 and o[0].index("顯示全部 12 個月</button>" + OFF_NOTE) > 0
            and TAG not in o[1] and "標「官方」的年增" not in o[1] and all("年增是官方公布值，一般等於該月 ÷ 去年同月 − 1；累計只算兩年都有資料的月份。" in h for h in o))


def check_none(stk=STK):
    """沒有同期月份：標題與累計列不寫 0.00；有一個同期月份就照舊。"""
    a = [[2026, m, 100000 * m, None, 5.0, None, 0] for m in (1, 2)]
    b = [[2025, 2, 160000, None, None, None, 0]] + a
    o = _rev(stk, f"console.log(JSON.stringify([{json.dumps(a)}, {json.dumps(b)}].map(R)));")
    if o is None:
        return True
    if o == "ERR":
        return False
    h = [x.split("</div>")[0] for x in o]
    return (h[0].endswith(f">2026 {NO_YEAR}") and "0.00" not in o[0] and [re.sub("<.*?>", "", c) for c in _tr(o[0])["2026 年累計"]] == ["--", "--", "", "--"] and [re.sub("<.*?>", "", c) for c in _tr(o[0])["2026/01"]] == ["1.0", "--", "--", "+5.00%月增 --"]
            and "2026 年 1 個同期月份累計 <b>2.0</b> 億，去年同期 1.9 億，" in h[1] and [re.sub("<.*?>", "", c) for c in _tr(o[1])["2026 年累計1 個同期月份"]] == ["2.0", "1.9反推", "", "+5.00%"])


def test_revenue():
    assert check_rev()
    assert check_none()


def test_data():
    """實際資料：每檔「官方」標示的月份與沒有同期的寫法，和 Python 依規則重算的相同。"""
    D = ROOT / "site" / "data" / "stocks"
    if not D.exists():
        print("  （沒有 site/data，略過實際資料）")
        return
    o = _rev(STK, f"const fs = require('fs'), D = {json.dumps(str(D))}, O = {{}};\n" + r"""for (const f of fs.readdirSync(D)) { const r = JSON.parse(fs.readFileSync(D + '/' + f, 'utf8')).revenue; if (!r || !r.length) continue;
  const h = R(r); O[f] = [(h.match(/<tr[^>]*><td>\d+\/\d+<\/td>.*?<\/tr>/g) || []).filter(x => x.includes('sub2')).map(x => x.match(/<td>(.{7})/)[1]), h.includes('年沒有去年同期資料'), h.includes('標「官方」的年增')]; }
console.log(JSON.stringify(O));""")
    if o is None:
        return
    assert o != "ERR"
    for f, (marks, none, note) in o.items():
        R = json.loads((D / f).read_text(encoding="utf-8"))["revenue"]
        Y, by = R[-1][0], {(r[0], r[1]): r for r in R}
        both = [m for m in range(1, R[-1][1] + 1) if (Y, m) in by and (Y - 1, m) in by]
        gap = lambda y, m: abs(by[y, m][4] - (by[y, m][2] - by[y - 1, m][2]) / abs(by[y - 1, m][2]) * 100)
        ok = [(y, m) for y, m in by if y * 12 + m > Y * 12 + R[-1][1] - 12 and by[y, m][4] is not None and by.get((y - 1, m), [0] * 3)[2]]
        near = {f"{y}/{m:02}" for y, m in ok if abs(gap(y, m) - 5) < 1e-6}                # 浮點數剛好在邊界的不比
        assert set(marks) - near == {f"{y}/{m:02}" for y, m in ok if gap(y, m) >= 5} - near and none == (not both and len(R[-1]) < 8) and note == bool(marks), f   # 第 168 輪：有官方累計就有去年同期
    print(f"  核對 {len(o):,} 檔；有標「官方」{sum(v[2] for v in o.values())} 檔、沒有去年同期 {sum(v[1] for v in o.values())} 檔")


# ─── F82-6：未滿一年的 ETF 配息小卡 ──────────────────────────────────────
def check_card(stk=STK):
    i = stk.index("  if (E && E.dvc && hlFrom)")
    line = stk[i:stk.index("\n", i)]
    js = "\n".join(_grab(APP, n) for n in ("fmt", "md", "dvmTxt")) + "\n" + _grab(stk, "etfCards") + f"""
const F = (E, hlFrom) => {{ const hlSub = hlFrom ? '自 ' + hlFrom.split('-').join('/') : '', mtCards = E ? etfCards(E) : [['市值', '--', '', 'a'], ['週轉率', '--', '', 'b']];
{line}
  return mtCards.map(c => c[3]); }};
const E = {{ dvc: 0.68, c: 6.09, dvd: '2026-12-02', tv: 1 }};
console.log(JSON.stringify([F(E, '2026-06-11'), F(E, null), F({{ ...E, c: null }}, '2026-06-11'), F({{ c: 5, tv: 1 }}, '2026-06-11'), F(null, '2026-06-11')]));"""
    o = _node(js)
    if o is None:
        return True
    U, R = "每單位，近 365 天合計", "近一年配息 ÷ 今日收盤；股價下跌時會變高"
    return (o != "ERR" and [x[:2] for x in o[:3]] == [["每單位，自 2026/06/11，未滿一年", "未滿一年；" + R], [U, R], ["每單位，自 2026/06/11，未滿一年", "今天無成交"]] and o[3:] == [["當日"], ["a", "b"]]
            and stk.index("const hlSub") < stk.index("const mtCards") < i < stk.index("...mtCards]"))


# ─── F82-6：泡泡清單、象限文字；F82-8：權重欄 ───────────────────────────────
def check_bubble(app=APP):
    v = [-0.0, -0.04, 0.04, -0.06, 0.06, -3]
    G = [{"name": f"G{i}", "quadrant": "漲潮", "frames": [[9 - i, x, 1, 10]], "codes": [], "net_5d": 1, "streak": 1} for i, x in enumerate(v)]
    js = T52.AT + T28.HELPERS + "\n" + "\n".join(_grab(app, n) for n in ("pctCell", "gMain", "gFlow5", "groupMeta", "groupRows", "noteHTML", "bubbleList")) + \
        f"\nconst App = {{ group: 'industry', latest: {{ dates: ['2026-11-16'], flow_date: '2026-11-16', stocks: {{}} }} }};\nconsole.log(JSON.stringify(bubbleList({json.dumps(G)})));"
    o = _node(js)
    if o is None:
        return True
    got = re.findall(r'億</td><td class="num (\w+)">([^<]*)</td>', o)
    return got == [("flat", "0.0")] * 3 + [("dn", "-0.1"), ("up", "+0.1"), ("dn", "-3.0")]


def check_text(app=APP):
    return (app.count('<h2>資金象限</h2><span class="muted small">近 5 日法人買賣超，不是股價漲跌</span><span class="sp"></span>${groupSeg()}') == 1
            and "輪動</b>：仍是淨流入，但日均比 20 日平均少 → 流入放緩</div>" in app and "觀望</b>：仍是淨流出，但日均比 20 日平均少 → 流出放緩</div>" in app
            and not any(w in app for w in ("接近尾聲", "轉往他處", "可能止跌", "留意回流")))


def check_active(app=APP):
    i = app.index("R.held.map(")
    js = _grab(app, "fmt") + "\nconst esc = s => s, R = { held: [{ c: '2330', n: '台積電', k: 2, l: 1, v: 1, e: [{ e: '00403A', w: 16.83 }, { e: '00981A', w: 5 }] }] };\n" + \
        "console.log(JSON.stringify(" + app[i:app.index(".join('') +", i)] + ".join('')));"
    o = _node(js)
    return o is None or o != "ERR" and o.endswith('<td class="small act-l" style="white-space:normal;min-width:15em"><span class="nw"><a href="#/etf/00403A">00403A</a> 16.83%</span>、'
                                                  '<span class="nw"><a href="#/etf/00981A">00981A</a> 5.00%</span></td></tr>') and ".nw{white-space:nowrap}" in SRC("site/app.css")


def test_page():
    assert check_card()
    assert check_bubble()
    assert check_text()
    assert check_active()


# ─── 版本、文件、用詞 ────────────────────────────────────────────────
def check_files(html=HTML):
    return all(f"{f}?v={SHA(SRC('site/' + f))}" in html for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")) and html.count("?v=") == 6


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: [i for i, l in enumerate(ls) if l.startswith(p)]
    r, n = at(rl, "- 第 84 輪網站小項："), at(il, "- 第 84 輪（")
    return (README_T in rl and len(r) == len(n) == 1 and r[0] == at(rl, "- 第 83 輪每股數字修正：")[0] + 1 and n[0] == at(il, "- 第 83 輪（")[0] + 1
            and all(s in rl[r[0]] for s in ("5 個百分點以上", "標「官方」", "除以去年的絕對值", "不計算累計", "未滿一年")))


def check_words(txt=None):
    new = [l for s in (APP, STK) for l in s.splitlines() if "第 84 輪" in l or any(k in l for k in ("offNote", "→ 流入放緩", "→ 流出放緩"))]
    s = txt or "\n".join(new + [l for f in (README, ITER) for l in f.splitlines() if l.startswith(("- 第 84 輪", "python3 tests/test_iter84.py"))] + [SRC("tests/test_iter84.py")])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == [], check_words()


# ─── 反證：原始碼改壞，對應的檢查要失敗 ───────────────────────────────────
def test_contrast():
    rows = [
        ("門檻 5 改 4", check_rev, STK, "* 100) >= 5;", "* 100) >= 4;"), ("門檻 5 改 5.1", check_rev, STK, "* 100) >= 5;", "* 100) >= 5.1;"), ("不看絕對差", check_rev, STK, "&& Math.abs(cur(m)[4] -", "&& (cur(m)[4] -"),
        ("去年負數不用絕對值", check_rev, STK, "/ Math.abs(prev(m)[2]) * 100", "/ prev(m)[2] * 100"), ("去年負數不標", check_rev, STK, "prev(m)?.[2] && Math", "prev(m)?.[2] > 0 && Math"), ("去年 0 也標", check_rev, STK, "prev(m)?.[2] && Math", "prev(m) && Math"),
        ("沒有年增也標", check_rev, STK, "cur(m)?.[4] != null && ", ""), ("一律標", check_rev, STK, "off(m) ? '<span", "true ? '<span"), ("說明一律寫", check_rev, STK, "list.some(off) ?", "true ?"), ("說明不寫", check_rev, STK, "個月</button>` : ''}${offNote}", "個月</button>` : ''}"),
        ("說明改字", check_rev, STK, "可能是公司重編", "是公司重編"), ("算式說明改回", check_rev, STK, "年增是官方公布值，一般等於該月", "年增 = 該月"),
        ("沒有同期仍寫 0", check_none, STK, "none = !both.length", "none = false"), ("一律不計算", check_none, STK, "none = !both.length", "none = true"), ("累計列仍寫 0", check_none, STK, "<b>${none ? '--' : amt(sc)}</b>", "<b>${amt(sc)}</b>"), ("累計列去年仍寫 0", check_none, STK, "${none ? '--' : amt(sp)}", "${amt(sp)}"),
        ("滿一年也寫", check_card, STK, "if (E && E.dvc && hlFrom)", "if (E && E.dvc && (hlFrom || 1))"), ("沒有配息也寫", check_card, STK, "if (E && E.dvc && hlFrom)", "if (E && hlFrom)"), ("股票也寫", check_card, STK, "if (E && E.dvc && hlFrom)", "if (E && E.dvc && hlFrom || !E)"),
        ("無成交也加字", check_card, STK, "if (E.c > 0) mtCards[1][3]", "if (1) mtCards[1][3]"), ("配息率不加字", check_card, STK, "'未滿一年；' + mtCards[1][3]", "mtCards[1][3]"),
        ("日均差仍寫 -0.0", check_bubble, APP, "Math.abs(dv) < 0.05 ? 0 : dv", "dv"), ("日均差門檻 0.5", check_bubble, APP, "Math.abs(dv) < 0.05 ? 0 : dv", "Math.abs(dv) < 0.5 ? 0 : dv"), ("顏色仍看原值", check_bubble, APP, "${cls(d1)}", "${cls(dv)}"),
        ("象限沒有近 5 日", check_text, APP, '<span class="muted small">近 5 日法人買賣超，不是股價漲跌</span><span class="sp">', '<span class="sp">'), ("輪動改回", check_text, APP, "少 → 流入放緩", "少 → 可能接近尾聲"), ("觀望改回", check_text, APP, "少 → 流出放緩", "少 → 可能止跌"),
        ("權重欄不換行", check_active, APP, ' style="white-space:normal;min-width:15em"', ""), ("代號與權重會拆開", check_active, APP, '<span class="nw"><a href="#/etf/${x.e}">', '<span><a href="#/etf/${x.e}">'),
        ("app.js 版本沒更新", check_files, HTML, SHA(APP), "1d155a44"), ("stock.js 版本沒更新", check_files, HTML, SHA(STK), "bd584331"),
        ("README 少測試行", check_docs, README, README_T, ""), ("README 少一段", check_docs, README, "除以去年的絕對值", "除以去年"), ("輪次紀錄少一行", lambda s: check_docs(README, s), ITER, "- 第 84 輪（", "- 第 84 輪 "),
    ]
    if _node("console.log(1)") is None:
        rows = [r for r in rows if r[1] not in (check_rev, check_none, check_card, check_bubble, check_active)]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (IndexError, KeyError, TypeError, ValueError):
            bad = True
        if not bad:
            miss.append(name)
    assert not miss, miss
    assert all(check_words(w) for w in WORDS)
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
