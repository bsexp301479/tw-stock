"""第 106 輪（不連網、不連資料庫）：主動 ETF 持股異動（R509）、彙總頁短名與日期歸組（R510）、低權重持股收合（R511）、手機小卡兩欄。
取出 app.js 的函式在 node 執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter106.py
"""
import hashlib
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, HTML, README = SRC("site/app.js"), SRC("site/index.html"), SRC("README.md")
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
TXT = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", h)).strip()

SUM = {"d": "2026-12-22", "nav": 10, "nu": 20, "n": 7, "sw": 90, "fl": 0, "fa": 0, "u1": 0.21}
R = lambda c, n, l, pw, d1, d5=0, tw=1, **k: {"c": c, "n": n, "tw": tw, "l": l, "pw": pw, "d1": d1, "w1": 0, "d5": d5, **k}
ROWS = [R("2330", "台積電", 1002, 9, 2), R("0050", "元大台灣50", 150, 5, 50, 50), R("AMD US", "A&B", 90, 4, -10, -10, 0), R("2317", "鴻海", 50, 3, -50, -50),
        R("2454", "聯發科", 5, 1, 5, 5), R("2308", "台達電", 7, 0.02, 7, 7, new=1), R("1101", "台泥", 9, 0.01, 0), R("6669", "緯穎", 1, 0, -99), R("2382", "廣達", 1, 0, 0, -5), R("3008", "大立光", 1, 0, 0),
        R("2882", "國泰金", 0, 0, 0), R("2881", "富邦金", 1, 0, 0, 0, new=1), R("9999", "無權重", 9, None, 0)]
H0 = {"n": "主動測試", "m": "TWSE", "delay": 0, "trust": "復華", "dates": ["2026-12-21", "2026-12-22"], "sum": SUM, "rows": ROWS,
      "out": [{"c": "ABN NA", "n": "荷蘭銀行", "tw": 0, "l": 50000, "pw": 1.02}]}


def _pages(cases, app=APP):
    """每個案例依序畫 [收合的頁, 按一次之後的按鈕文字、aria-expanded、低權重列是否隱藏]。"""
    js = (T28.HELPERS + "\n" + "\n".join(_grab(app, n) for n in ("pmT", "HOLD_SORT", "noteHTML", "renderHoldings")) + """
Array.prototype.at = function (i) { return this[i < 0 ? this.length + i : i]; };
const hz = [{ hidden: true }, { hidden: true }], view = { innerHTML: '', addEventListener() {}, querySelectorAll: s => s === '.hold-z' ? hz : [] };
let on, sort; const $ = s => s === '#view' ? view : s === '#holdMore' && view.innerHTML.includes('id="holdMore"') ? { addEventListener(t, f) { on = f; } } : null;
const document = { title: '' }, location = { replace() {} }, onRowClick = () => {}, onSeg = () => {}, segHTML = () => '', localStore = () => sort;
const App = { latest: { date: '2026-12-22', holdings: { X: 1 }, etfs: { rows: {} } } }; let H; const getJSON = async () => H;
(async () => { const out = []; for (const c of CASES) { App.holdAll = false; on = null; sort = c.sort || 'pw'; H = Object.assign({}, BASE, c); await renderHoldings('X');
  const r = [view.innerHTML]; if (on) { const t = { setAttribute(k, v) { this[k] = String(v); } }; for (let i = 0; i < 2; i++) { on({ target: t }); r.push([t.textContent, t['aria-expanded'], hz.map(e => e.hidden)]); if (!i) { await renderHoldings('X'); r.push(view.innerHTML); } } }
  out.push(r); } console.log(JSON.stringify(out)); })();""".replace("CASES", json.dumps(cases)).replace("BASE", json.dumps(H0)))
    return _node(js)


def _moves(h):
    return h[h.index("<h2>持股異動</h2>"):h.index("<h2>持股</h2>")]


def check_moves(app=APP):
    """四組、幅度由大到小、張與股、前一日不到 1 張不寫幅度、台股可點、名稱跳脫。"""
    s = {**SUM}
    o = _pages([{}, {"sum": {**s, "u1": -0.45}}, {"sum": {**s, "u1": 0}}, {"rows": [ROWS[6], ROWS[12]], "out": []}, {"sum": {k: v for k, v in s.items() if k != "u1"}, "dates": ["2026-12-22"], "out": [],
                 "rows": [{**ROWS[0], "d1": None, "d5": None}, {**ROWS[9], "d1": None, "d5": None}]},
                {"rows": [r for r in ROWS if (r.get("d1") or 0) < 0]}, {"sum": {**s, "u1": -0.45}, "rows": [r for r in ROWS if (r.get("d1") or 0) > 0]}], app)
    if o is None:
        return True
    if o == "ERR":
        return False
    m = [_moves(x[0]) for x in o]
    ds = re.findall(r'<div style="margin-top:4px">(.*?)</div>', m[0])
    return ([TXT(d) for d in ds] == ["新進 2 檔：台達電 7 張（權重 0.02%）、富邦金 1 張（權重 0.00%）", "增持 3 檔：聯發科 +5 張、元大台灣50 +50 張（+50.00%）、台積電 +2 張（+0.20%）",
                                     "減持 3 檔：緯穎 -99 張（-99.00%）、鴻海 -50 張（-50.00%）、A&amp;B -10 股（-10.00%）", "出清 1 檔：荷蘭銀行 50,000 股（權重 1.02%）"]
            and '<a href="#/stock/0050">元大台灣50</a> <span class="up">+50</span>' in ds[1] and 'A&amp;B <span class="dn">-10</span>' in ds[2] and "<a" not in ds[3]
            and "12/22 和前一個持股日 12/21 相比" in m[0]
            and "單位數 1 日 +0.21%（淨申購）。增幅接近這個比例的，多半是跟著申購增持；差很多的才比較像經理人的判斷。" in m[0]
            and "單位數 1 日 -0.45%（淨贖回）。減幅接近這個比例的，多半是因應贖回減持；" in m[1]
            and "單位數 1 日 0.00%（幾乎沒有淨申購或淨贖回）。這些增減不是當天申購、贖回帶動的，但可能受前幾天的申購、贖回影響。" in m[2]
            and TXT(m[3]).startswith("持股異動12/22 和前一個持股日 12/21 相比 沒有新進、增持、減持或出清。 單位數 1 日 +0.21%（淨申購）。") and "增幅接近" not in m[3]
            and TXT(m[4]) == "持股異動 只有一個持股日，還沒有可以比較的資料。" and all("undefined" not in x and "NaN" not in x and "Infinity" not in x for x in m)
            and ds[1].count('<span style="display:inline-block">') == 3 and ds[1].count('、</span>') == 2 and '、<' not in ds[1].replace('、</span>', '')   # QA106-1、4
            and all("單位數 1 日" in x and "幅接近" not in x for x in m[5:])                      # QA106-2：淨申購沒有增持、淨贖回沒有減持
            and o[0][0].count("單位數 1 日") == 2)                                          # 小卡＋異動；頁尾不重複


def check_tiny(app=APP):
    """權重 0.00% 且 1 日、5 日都沒有增減、不是新進的才收；任何排序都在最後；可展開、收合，重畫後保留；檔數用官方數字。"""
    o = _pages([{}, {"sort": "d1"}, {"rows": ROWS[:3]}], app)
    if o is None:
        return True
    if o == "ERR" or len(o[0]) != 4 or len(o[2]) != 1:
        return False
    row = lambda h: re.findall(r'<tr( data-code="[^"]*")?( class="hold-z"( hidden)?)?><td class="nm"><b>(.*?)</b>', h[h.index("<h2>持股</h2>"):h.index("<h2>出清</h2>")])
    a, b, more = row(o[0][0]), row(o[1][0]), '<button class="chip" type="button" id="holdMore" aria-expanded="false">另有 2 檔權重未滿 0.005%　展開 ▾</button>'
    h = o[0][0]
    return ([x[3] for x in a if x[1]] == [x[3] for x in b if x[1]] == ["大立光", "國泰金"] and all(x[2] for x in a if x[1]) and [bool(x[1]) for x in a] == [False] * 11 + [True] * 2
            and [x[3] for x in a[:11]] == [r["n"].replace("&", "&amp;") for r in ROWS if r["n"] not in ("大立光", "國泰金")] and b[0][3] == "元大台灣50"
            and h.count(more) == 1 and h.index("無權重") < h.index(more) < h.index("大立光")
            and o[0][1] == ["另有 2 檔權重未滿 0.005%　收合 ▴", "true", [False, False]] and o[0][3] == ["另有 2 檔權重未滿 0.005%　展開 ▾", "false", [True, True]]
            and 'aria-expanded="true">另有 2 檔權重未滿 0.005%　收合 ▴' in o[0][2] and " hidden" not in o[0][2]
            and "holdMore" not in o[2][0] and "hold-z" not in o[2][0] and "7 檔" in h)


def check_cards(app=APP):
    """手機至少兩欄；寬螢幕仍是每欄至少 150px。"""
    return 'class="grid g-stats" style="grid-template-columns:repeat(auto-fit,minmax(min(150px,50% - 5px),1fr))">\n        ${[[\'淨資產\'' in _grab(app, "renderHoldings")


def check_active(app=APP):
    """短名去掉開頭的「主動」並跳脫；沒有名稱時只寫代號；持股日依日期歸組，新的在前，停更的照舊另列。"""
    js = T28.HELPERS + "\n" + _grab(app, "actDates") + "\n" + "\n".join(_grab(app, n) for n in ("actCnt", "actEtfs", "actRows")) + """
const App = { latest: { holdings: { A1: { n: '主動復華<全球>50' }, A2: { n: '群益主動測試' } } } };
const r = { c: '2330', n: '台積電', a: 1, l1: 2, l5: 3, e: [{ e: 'A1', d1: 1200, new: 1 }, { e: 'A2', d1: -3, out: 1 }, { e: 'A3', d1: 1 }] };
console.log(JSON.stringify([actEtfs(r), actRows([r], true), actRows([r]), actDates({ etfs: [{ c: 'A1', d: '2026-12-21' }, { c: 'A2', d: '2026-12-22' }, { c: 'A3', d: '2026-12-21' }], stale: [{ c: 'A4', d: '2026-12-01' }] })]));"""
    o = _node(js)
    if o is None:
        return True
    return (o != "ERR" and TXT(o[0]) == "增 2 檔、減 1 檔：A1 復華&lt;全球&gt;50 +1,200新、A2 群益主動測試 -3清、A3 +1" and o[0].count('<span style="white-space:nowrap"><a href="#/etf/A') == 3
            and 'white-space:normal">' + o[0] in o[1] and "復華" not in o[2] and TXT(o[3]) == "12/22 A2；12/21 A1、A3；未更新：A4（停在 12/01）" and o[3].count('<a href="#/etf/A') == 4)


def check_files(html=HTML, readme=README):
    return f'app.js?v={SHA(APP)}"' in html and html.count("?v=") == 6 and readme.count("python3 tests/test_iter106.py ") == 1 and readme.count("- 第 106 輪主動 ETF 在買什麼：") == 1


def test_moves():
    assert check_moves()


def test_tiny():
    assert check_tiny()


def test_cards_active():
    assert check_cards() and check_active()


def test_real_data():
    """實際匯出的每一檔：四組檔數、幅度用每日數量 s 另外算一次，和畫面一致；列數加收合列等於全部持股。"""
    fs = sorted((ROOT / "site/data/etfs").glob("*.json"))
    hs = [json.loads(f.read_text(encoding="utf-8")) for f in fs]
    o = _pages(hs) if hs else None
    if o is None:
        return
    assert o != "ERR"
    for h, x in zip(hs, o):
        t, two = TXT(_moves(x[0])), len(h["dates"]) > 1
        ab = [(r["s"][-2] if two else None, r["s"][-1]) for r in h["rows"]]
        want = [sum(a is None for a, _ in ab), sum(a is not None and b > a for a, b in ab), sum(a is not None and b < a for a, b in ab), len(h["out"])]
        got = [int((re.search(k + r" (\d+) 檔：", t) or [0, 0])[1]) for k in ("新進", "增持", "減持", "出清")]
        assert got == (want if two else [0] * 4), (h["code"], got, want)
        for a, b in ab:
            assert not two or not a or b == a or f"（{Decimal((b - a) * 100 / a).quantize(Decimal('0.01'), ROUND_HALF_UP):+,}%）" in t, (h["code"], a, b)
        assert x[0].count('<td class="nm">') == len(h["rows"]) + len(h["out"]), h["code"]
    print(f"  {len(hs)} 檔持股頁和每日數量一致")


def test_files():
    assert check_files()


def test_contrast():
    rows = [
        ("新進混進增持", check_moves, "!r.new && r.d1 > 0", "r.d1 > 0"), ("增持排序相反", check_moves, "pct(b) - pct(a)", "pct(a) - pct(b)"), ("減持沒排序", check_moves, ".sort((a, b) => pct(a) - pct(b))", ""),
        ("幅度分母用今天", check_moves, "r.d1 / (r.l - r.d1) * 100", "r.d1 / r.l * 100"), ("幅度寫 Infinity", check_moves, "pct(r) < Infinity ? ", "true ? "), ("沒有出清", check_moves, "['出清', H.out]", "['出清', []]"),
        ("海外股寫成張", check_moves, "</span> ${unit(r)}${pct", "</span> 張${pct"), ("海外股也連到個股頁", check_moves, "r.tw ? `<a href=\"#/stock/", "true ? `<a href=\"#/stock/"), ("單一持股日沒處理", check_moves, "moves = !prev ?", "moves = false ?"),
        ("沒有異動沒寫", check_moves, "!any ? '沒有新進", "false ? '沒有新進"), ("贖回寫成申購", check_moves, "S.u1 < 0 ? mvs[2][1].length ? '減幅", "false ? '減幅"), ("淨申購判斷反", check_moves, "S.u1 > 0 ? '淨申購'", "S.u1 < 0 ? '淨申購'"),
        ("沒有單位數也寫", check_moves, "${S.u1 == null ? '' : `<div class=\"muted small\" style=\"margin-top:6px\">單位數", "${false ? '' : `<div class=\"muted small\" style=\"margin-top:6px\">單位數"), ("沒有增持仍寫對照", check_moves, "mvs[1][1].length ?", "true ?"), ("沒有減持仍寫對照", check_moves, "mvs[2][1].length ?", "true ?"), ("沒有不換行", check_moves, 'const mv = (r, k, sep) => `<span style="display:inline-block">', "const mv = (r, k, sep) => `<span>"),
        ("有 1 日增減也收", check_tiny, " && !r.d1 && !r.d5", " && !r.d5"), ("有 5 日增減也收", check_tiny, " && !r.d1 && !r.d5", " && !r.d1"), ("新進也收", check_tiny, "< 0.005 && !r.new", "< 0.005"), ("門檻錯", check_tiny, "r.pw < 0.005", "r.pw < 0.05"),
        ("沒有權重也收", check_tiny, "r.pw != null && r.pw < 0.005", "!(r.pw >= 0.005)"), ("沒有隱藏", check_tiny, "App.holdAll ? '' : ' hidden'", "''"), ("沒有低權重也出現按鈕", check_tiny, "(nz ? `<tr><td colspan", "(true ? `<tr><td colspan"),
        ("列重複", check_tiny, "rows.filter(r => !tiny(r)).map(row)", "rows.map(row)"), ("展開後列沒出現", check_tiny, "t.hidden = !App.holdAll", "t.hidden = true"), ("沒有更新 aria-expanded", check_tiny, "e.target.setAttribute('aria-expanded', App.holdAll);", ""), ("按鈕文字沒更新", check_tiny, "e.target.textContent = zt();", ""),
        ("檔數改用列數", check_tiny, "fmt(S.n) + ' 檔'", "fmt(H.rows.length) + ' 檔'"), ("小卡仍一欄", check_cards, "min(150px,50% - 5px)", "150px"),
        ("沒去掉主動", check_active, ".replace(/^主動/, '')", ""), ("中間的主動也去掉", check_active, "/^主動/", "/主動/"), ("短名沒跳脫", check_active, "${esc((App.latest.holdings?.[x.e]?.n || '').replace(/^主動/, ''))}", "${(App.latest.holdings?.[x.e]?.n || '').replace(/^主動/, '')}"),
        ("沒有名稱時出錯", check_active, "[x.e]?.n || '')", "[x.e].n)"), ("欄位不能換行", check_active, "min-width:15em;white-space:normal", "min-width:15em"), ("日期舊的在前", check_active, ".sort().reverse()", ".sort()"),
    ]
    assert not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(readme="")
    if _node("console.log(1)") is None:
        return
    miss = [name for name, f, a, b in rows if f(_mut(APP, a, b))]
    assert not miss, miss
    print(f"  反證 {len(rows) + 2} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
