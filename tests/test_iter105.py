"""第 105 輪（不連網、不連資料庫）：F104-4 連買訊號「已中斷」（R506）、F104-5 個股頁卡片跳轉列（R507）、F104-6 重大訊息提示與發言日說明（R508）。
取出程式片段在 node 執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter105.py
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
OFF = " 已中斷"
CALLS = {"renderHl": "x.hl.map(e => hlTag(e, x)).join('')", "renderWatch": "s.hl.filter(e => HL_KINDS[e[0]]).map(e => hlTag(e, s)).join('')"}


def _tags(rows, app=APP):
    js = "\n".join(_grab(app, n) for n in ("md", "HL_KINDS", "hlTag"))
    return _node(js + f"\nconsole.log(JSON.stringify({json.dumps(rows)}.map(x => x.hl.map(e => hlTag(e, x).replace(/<[^>]*>/g, '')))));")


def check_off(app=APP):
    """B1～B3：法人看 s、投信看 ts；不到 3 日（含 0、連賣）或之後重新達到 3 日才標；其他訊號不標；日期保留。"""
    d1, d2 = "2026-12-16", "2026-12-22"
    rows = [{"s": s, "ts": ts, "hl": hl} for s, ts, hl in (
        (-1, 5, [["s3", d1]]), (2, 5, [["s3", d1]]), (0, 5, [["s3", d1]]), (3, -4, [["s3", d1]]), (30, 0, [["s3", d1]]),
        (5, -1, [["t3", d1]]), (-5, 3, [["t3", d1]]), (3, 3, [["s3", d1], ["t3", d1], ["s3", d2]]),
        (-1, -1, [["nh", d1], ["vu", d1], ["t5", d1], ["rv", d1, 202611], ["et", d1, 202603], ["ae", d1, "00981A"]]))]
    o = _tags(rows, app)
    if o is None:
        return True
    s3, t3 = "法人連買 3 日 12/16", "投信連買 3 日 12/16"
    return o != "ERR" and o[:8] == [[s3 + OFF], [s3 + OFF], [s3 + OFF], [s3], [s3], [t3 + OFF], [t3], [s3 + OFF, t3, "法人連買 3 日 12/22"]] and not any(OFF in t for t in o[8])


def check_callers(app=APP, stk=STK):
    """B4：四個位置都把該股的列傳進去，沒有漏改的呼叫；新訊號頁有定義。"""
    hl = _grab(app, "renderHl")
    return (hl.count(CALLS["renderHl"]) == 2 and _grab(app, "renderWatch").count(CALLS["renderWatch"]) == 1 and stk.count("HL.map(e => hlTag(e, s)).join('')") == 1
            and "map(hlTag)" not in app + stk and (app + stk).count("hlTag(e, ") == 5 and "「已中斷」= 那次連買在法人資料日之前（含當天）已經停止；" in hl)


NAV_JS = """
const mk = (t, id = '') => ({ textContent: t, id, tabIndex: 0, focus(o) { log.push(['focus', t, this.tabIndex, o.preventScroll]); }, closest: () => ({ getBoundingClientRect: () => ({ top: 500 }) }) });
let log; const scrollY = 1000, topH = () => 56, scrollTo = (x, y) => log.push([x, y]);
const run = (tab, H, clicks) => { log = []; let html = '', on = null; const hs = H.map(a => mk(...a));
  const ptab = { offsetHeight: 46, insertAdjacentHTML(p, h) { html += p + h; } }, $ = s => s === '#cardNav' ? { addEventListener(t, f) { on = f; } } : null, document = { querySelectorAll: () => hs };
  BLOCK
  if (on) clicks.forEach(i => on({ target: { closest: () => i == null ? null : { dataset: { i } } } })); return [html, log]; };
const F = [['公司資料'], ['本益比河流圖（近一年）', 'bandT'], ['季報']];
console.log(JSON.stringify([run('fund', F, ['2', null, '0']), run('chip', [['當沖'], ['信用交易']], []), run('k', F, []), run('chip', [['當沖']], []), run('chip', [], [])]));"""


def check_order(stk=STK):
    """QA105-1：個股頁首已中斷的訊號排後面，其餘順序不變。"""
    i = stk.index("  const HL = typeof hlTag")
    o = _node("\n".join(_grab(APP, n) for n in ("md", "HL_KINDS", "hlTag")) + "\nconst s = { s: 1, ts: 4, hl: [['s3', '2026-12-17', 3], ['t3', '2026-12-18', 3], ['eg', '2026-12-19', 202603]] };\n"
              + "\n".join(stk[i:].split("\n")[:3]) + "\nconsole.log(JSON.stringify(HL.map(e => e[0])));")
    return o is None or o == ["t3", "eg", "s3"]


def check_nav(stk=STK):
    """B5～B8：照畫面順序列出這檔有的卡；走勢分頁、只有一張卡時不出現；點了捲到固定列下方並把焦點移到標題；點空白處不動作。"""
    a = stk.index("  const jh = ")
    o = _node(NAV_JS.replace("BLOCK", stk[a:stk.index("  onSeg('stockTabSeg'", a)]))
    if o is None:
        return True
    if o == "ERR":
        return False
    b = lambda h: re.findall(r'<button class="chip" type="button" data-i="(\d)">([^<]*)</button>', h)
    go = lambda t: [["focus", t, -1, True], [0, 1000 + 500 - 56 - 46 - 8]]
    return (o[0][0].startswith('afterend<nav class="tags" id="cardNav" aria-label="跳到卡片">') and b(o[0][0]) == [("0", "公司資料"), ("1", "河流圖"), ("2", "季報")]
            and o[0][1] == go("季報") + go("公司資料") and [x[1] for x in b(o[1][0])] == ["當沖", "信用交易"] and [x[0] for x in o[2:]] == ["", "", ""])


def check_nav_place(stk=STK):
    """跳轉列在所有會加卡片的程式之後才建立（歷年股利是後來插入的），在走勢分頁提早結束之前。"""
    return stk.index("dvyHTML(data.dvy, E)") < stk.index("  const jh = ") < stk.index("  if (tab !== 'k') return;")


def check_news(stk=STK):
    """B9、B10：近 7 天有公告且有重大訊息卡才出現，連到既有的 /mn；ETF、沒有最新行情、7 天內沒有公告都不出現。"""
    m = re.search(r"\$\{(data\.mn && .*?: '')\}\n", stk)
    if not m:
        return False
    o = _node(_grab(APP, "md") + "\nconst f = (data, s, code = '2330') => " + m.group(1) + """;
console.log(JSON.stringify([f({ mn: { r: [] } }, { mnr: ['2026-12-17', 4] }), f({ mn: { r: [] } }, {}), f({ mn: { r: [] } }, undefined), f({}, { mnr: ['2026-12-17', 4] }), f({}, { n: 'ETF' })].map(x => x || '')));""")
    return o is None or o == ['<a class="pill" href="#/stock/2330/mn">近 7 天重大訊息 4 則（最近 12/17）→</a>', "", "", "", ""]


def check_today(app=APP):
    return _grab(app, "newsBoard").count("發言日 ${md(M.d)}（當天公告官方隔天才提供）　上市 ${cnt('TWSE')}") == 1


def check_files(html=HTML, readme=README):
    return all(f"{n}?v={SHA(s)}" in html for n, s in (("app.js", APP), ("stock.js", STK))) and html.count("?v=") == 6 and readme.count("python3 tests/test_iter105.py ") == 1


def test_off():
    assert check_off() and check_callers()


def test_real_data():
    """實際匯出：標「已中斷」的事件 = 用連買天數反推起算日對不上的事件（獨立算法）；則數與個股檔一致。"""
    p = ROOT / "site/data/latest.json"
    if not p.exists():
        return
    L = json.loads(p.read_text(encoding="utf-8"))
    rows = [{**x, "code": c} for c, x in L["stocks"].items() if any(e[0] in ("s3", "t3") for e in x.get("hl") or [])]
    o = _tags([{k: x.get(k) for k in ("s", "ts", "hl")} for x in rows])
    if o is None:
        return
    n = 0
    for x, tags in zip(rows, o):
        days = [d for d in json.loads((ROOT / f"site/data/stocks/{x['code']}.json").read_text(encoding="utf-8"))["prices"]["d"] if d <= L["flow_date"]]
        for e, t in zip(x["hl"], tags):
            if e[0] in ("s3", "t3"):
                live = x["s" if e[0] == "s3" else "ts"] == min(30, 3 + sum(d > e[1] for d in days))   # 事件日剛好第 3 天，沒斷就每天加 1
                assert (OFF in t) == (not live), (x["code"], e, t)
                n += not live
    print(f"  連買訊號 {len(rows)} 檔，已中斷 {n} 個")


def test_order():
    assert check_order()


def test_nav():
    assert check_nav() and check_nav_place()


def test_news():
    assert check_news() and check_today()


def test_files():
    assert check_files()


def test_contrast():
    R = [
        ("不標已中斷", check_off, APP, "' 已中斷' : ''}</span>`;", "'' : ''}</span>`;"), ("門檻錯", check_off, APP, "'s' : 'ts'] < 3", "'s' : 'ts'] < 0"), ("法人投信看反", check_off, APP, "s[k === 's3' ? 's' : 'ts']", "s[k === 's3' ? 'ts' : 's']"),
        ("重新達到 3 日時沒標前一次", check_off, APP, " || s.hl.some(e => e[0] === k && e[1] > d)", ""), ("沒分種類", check_off, APP, "e[0] === k && e[1] > d", "e[1] > d"), ("後一次也標", check_off, APP, "e[1] > d)", "e[1] >= d)"), ("其他訊號也標", check_off, APP, "(k === 's3' || k === 't3') && ", ""),
        ("新訊號頁漏改", check_callers, APP, CALLS["renderHl"], "x.hl.map(hlTag).join('')"), ("自選頁漏改", check_callers, APP, CALLS["renderWatch"], "s.hl.filter(e => HL_KINDS[e[0]]).map(hlTag).join('')"), ("沒有定義", check_callers, APP, "「已中斷」= ", ""),
        ("已中斷沒排後面", check_order, STK, "HL.sort((a, b) => hlOff(a) - hlOff(b));", ""),
        ("個股頁漏改", lambda s: check_callers(stk=s), STK, "HL.map(e => hlTag(e, s))", "HL.map(hlTag)"),
        ("走勢分頁也出現", check_nav, STK, "const jh = tab === 'k' ? [] : ", "const jh = "), ("一張卡也出現", check_nav, STK, "if (jh.length > 1)", "if (jh.length)"), ("河流圖名稱沒處理", check_nav, STK, "h.id === 'bandT' ? '河流圖' : h.textContent", "h.textContent"),
        ("焦點沒移", check_nav, STK, "h.focus({ preventScroll: true });", ""), ("焦點會捲動", check_nav, STK, "h.focus({ preventScroll: true })", "h.focus({})"), ("標題不能取得焦點", check_nav, STK, "h.tabIndex = -1; ", ""), ("被分頁列蓋住", check_nav, STK, " - ptab.offsetHeight - 8", ""),
        ("點空白處出錯", check_nav, STK, "if (!h) return;", ""), ("沒有名稱", check_nav, STK, ' aria-label="跳到卡片"', ""), ("放到分頁列前", check_nav, STK, "ptab.insertAdjacentHTML('afterend'", "ptab.insertAdjacentHTML('beforebegin'"),
        ("沒有公告也出現", check_news, STK, "data.mn && s?.mnr ?", "data.mn && s ?"), ("沒有卡也出現", check_news, STK, "data.mn && s?.mnr ?", "s?.mnr ?"), ("連結錯", check_news, STK, "/mn\">近 7 天", "/k\">近 7 天"), ("沒寫 7 天", check_news, STK, "近 7 天重大訊息", "重大訊息"),
        ("今日頁沒說原因", check_today, APP, "（當天公告官方隔天才提供）", ""),
    ]
    i = STK.index("  const jh = ")
    j = STK.index("  onSeg('stockTabSeg'", i)
    assert not check_nav_place((STK[:i] + STK[j:]).replace("  if (dvh && data.dvy)", STK[i:j] + "  if (dvh && data.dvy)", 1))
    assert not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(HTML.replace("stock.js?v=", "stock.js?v=0")) and not check_files(readme="")
    if _node("console.log(1)") is None:
        return
    miss = [name for name, f, src, a, b in R if f(_mut(src, a, b))]
    assert not miss, miss
    print(f"  反證 {len(R) + 4} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
