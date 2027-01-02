"""第 104 輪（不連網、不連資料庫）：F104-1 搜尋寫法統一（R503）、F104-2 名稱完全相同按 Enter 進入（R504）、
F104-3 搜尋族群與名詞（R505）。取出 setupSearch 在 node 執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter104.py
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
APP, HELP, HTML, README = (SRC(p) for p in ("site/app.js", "site/help.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut

S = lambda n, tv, i="其他": {"n": n, "i": i, "c": 10, "p": 0, "tv": tv}
LAT = {"stocks": {"2330": S("台積電", 9), "1216": S("統一", 5), "1232": S("大統益", 1), "2855": S("統一證", 8), "2834": S("臺企銀", 3), "2836": S("元大", 2), "1111": S("同名", 1),
                  "9921": S("巨大", 1), **{str(3000 + k): S(f"半導{k}", k) for k in range(14)}},
       "etfs": {"rows": {"0050": S("元大台灣50", 8), "00981A": S("主動統一台股增長", 7), "00739": S("元大MSCI A股", 1)}},
       "gone": {"1112": {"n": "同名", "i": "其他", "d": "2026-01-02"}, "2867": {"n": "三商壽", "i": "其他", "d": "2026-08-19"}},
       "groups": {"industry": [{"name": n} for n in ("半導體", "航運", "金融保險", "<b>族")],
                  "chain": [{"name": n} for n in ("車用半導體", "半導體", "交通運輸及航運", "半導體設備", "金融")],
                  "concept": [{"name": n} for n in ("記憶體", "半導體IP", "貨櫃航運")]}}
MOCK = """
const App = { latest: LAT, watch: new Set() }, H = {}, C = {}, log = [], location = { hash: '' };
const setGroup = k => log.push(k), localStore = (k, f, v) => log.push(k + '=' + v), route = () => log.push('route');
const input = { value: '', addEventListener(t, f) { H[t] = f; }, blur() {} }, list = { innerHTML: '', addEventListener(t, f) { C[t] = f; }, querySelector: s => ({ scrollIntoView: () => log.push(s) }) };
const $ = s => s === '#q' ? input : list, document = { addEventListener() {} }, K = (k, o) => H.keydown({ key: k, preventDefault() {}, ...o });
setupSearch();
const s = v => { input.value = v; H.input(); return list.innerHTML; }, enter = (v, o) => { location.hash = ''; s(v); K('Enter', o); return location.hash; };
const click = i => C.click({ target: { closest: q => q === 'a' ? { dataset: { x: String(i) }, getAttribute: () => '#/bubble' } : null }, preventDefault() {} });
"""
BASE = "\n".join(_grab(APP, n) for n in ("fmt", "pfmt", "sgn", "cls", "esc"))


def _run(app, body, help_=True):
    terms = HELP[HELP.index("const HELP = ["):HELP.index("\n];") + 3] if help_ else ""
    return _node(BASE + "\n" + terms + "\n" + _grab(app, "setupSearch") + MOCK.replace("LAT", json.dumps(LAT, ensure_ascii=False)) + "console.log(JSON.stringify((() => {" + body + "})()));")


codes = lambda h: re.findall(r'href="#/stock/(\w+)"', h)
rows = lambda h: re.findall(r'<a href="(#/(?:bubble|help/\w+))" data-x="(\d+)" class="[^"]*"><span class="code"></span><span class="qn">([^<]*)</span><span class="px muted small">([^<]*)</span></a>', h)


def check_norm(app=APP):
    """A1～A3、A9：兩種寫法結果相同，畫面仍是官方名稱；結尾才去 .TW。"""
    o = _run(app, """return ['臺積電', '台積電', '２３３０', '2330.TW', '2330.two', ' 2330 ', '2330.tw ', '臺灣50', '台灣５０', '元大　50', '元大 台灣 50', '台企銀', '臺企銀', 'msci a', '００９８１ａ', '.tw', '2330.t', '   '].map(s);""")
    if o is None:
        return True
    c = [codes(h) for h in o] if o != "ERR" else []
    return (o != "ERR" and all(x == ["2330"] for x in c[:7]) and c[7] == c[8] == c[9] == c[10] == ["0050"] and c[11] == c[12] == ["2834"] and c[13] == ["00739"] and c[14] == ["00981A"]
            and ">臺企銀<" in o[11] and ">元大MSCI A股<" in o[13] and "找不到「.tw」" in o[15] and "找不到「2330.t」" in o[16] and o[17] == "")


def check_enter(app=APP):
    """A4～A6：名稱完全相同且只有一檔才進入；同名、只是開頭、選字中都不動作；方向鍵選到的優先；資料還沒載入時不出錯。"""
    o = _run(app, """const r = [enter('台積電'), enter('臺積電'), enter('統一'), enter('元大台灣50'), enter('三商壽'), enter('同名'), enter('大統'), enter('半導體'), enter('台積電', { isComposing: true }), enter('2330.TW')];
      location.hash = ''; s('統一'); K('ArrowDown'); K('ArrowDown'); K('Enter'); r.push(location.hash);   // 第 206 輪：第 1 筆是名稱相同的 1216，第 2 筆才是 2855
      App.latest = null; r.push(enter('台積電')); return r;""")
    return o is None or o == ["#/stock/2330", "#/stock/2330", "#/stock/1216", "#/stock/0050", "#/stock/2867", "", "", "", "", "#/stock/2330", "#/stock/2855", ""]


def check_enter2(app=APP):
    """QA104-1～3：進入後空框按 Enter 不動作；載入前打的代號載入後可進入；keyCode 229 不送出；名稱相同但不在前 12 筆；.tw 在中間不去掉。"""
    o = _run(app, """const r = []; s('統一'); K('ArrowDown'); K('Enter'); location.hash = ''; K('Enter'); r.push(location.hash);
      const L = App.latest; App.latest = null; s('2330'); App.latest = L; K('Enter'); r.push(location.hash); r.push(enter('台積電', { keyCode: 229 }));
      for (let i = 0; i < 14; i++) L.stocks[String(4000 + i)] = { n: '同業' + i, i: '', c: 1, p: 0, tv: 99 };
      L.etfs.rows['00999'] = { n: '同業', c: 1, p: 0, tv: 0 }; r.push(enter('同業')); r.push(s('a.twb')); return r;""")
    return o is None or o != "ERR" and o[:4] == ["", "#/stock/2330", "", "#/stock/00999"] and "找不到「a.twb」" in o[4]


def check_groups(app=APP):
    """A7、A8：股票與 ETF 12 筆之後接族群、名詞各最多 3 筆；點了或按 Enter 切到該族群；已在同一頁時重畫。"""
    o = _run(app, """const r = { semi: s('半導'), ship: s('航運'), pe: s('本益比'), dy: s('殖利率'), lm: s('漲停'), body: s('公開資訊觀測站'), xss: s('<b>'), fin: s('金融'), mem: s('記憶體') };
      click(0); r.go = [location.hash, input.value, App.blOpen, App.blAll, App.blJump, ...log]; log.length = 0;
      s('半導體'); click(0); r.same = [location.hash, App.blOpen, ...log]; log.length = 0;
      s('本益比'); K('ArrowDown'); r.key = log.splice(0); K('Enter'); r.help = [location.hash, ...log]; s('本益比'); click(0); r.help2 = [location.hash, ...log];
      s('漲停'); click(0); r.help3 = location.hash; return r;""")
    if o is None:
        return True
    if o == "ERR":
        return False
    R = {k: rows(v) for k, v in o.items() if isinstance(v, str)}
    return (len(codes(o["semi"])) == 12 and codes(o["semi"])[0] == "3013" and o["semi"].rindex("#/stock/") < o["semi"].index("#/bubble")
            and R["semi"] == [("#/bubble", "12", "半導體", "類股"), ("#/bubble", "13", "半導體", "產業鏈"), ("#/bubble", "14", "半導體設備", "產業鏈")]
            and [x[2:] for x in R["ship"]] == [("航運", "類股"), ("貨櫃航運", "概念股"), ("交通運輸及航運", "產業鏈")] and R["fin"][0][2:] == ("金融", "產業鏈")
            and [(x[0], x[2], x[3]) for x in R["pe"]] == [("#/help/pe", "本益比", "名詞說明"), ("#/help/band", "本益比河流圖", "名詞說明")]
            and R["dy"][0][0] == "#/help/dy" and R["lm"][0][0] == "#/help/lm" and "找不到「公開資訊觀測站」" in o["body"]
            and "&lt;b&gt;族" in o["xss"] and "<b>" not in o["xss"] and "qstar" not in o["pe"] + o["mem"]
            and o["go"] == ["#/bubble", "", "記憶體", False, 1, "concept", "focus=記憶體"] and o["key"] == ["a.on"]
            and o["same"] == ["#/bubble", "半導體", "industry", "focus=半導體", "route"]
            and o["help"] == ["#/help/pe"] and o["help2"] == ["#/help/pe", "route"] and o["help3"] == "#/help/lm")


def check_order(app=APP):
    """點第 14 列（索引 13）要對到產業鏈的半導體；沒有 groups、沒有 HELP 時照舊。"""
    o = _run(app, """s('半導'); click(13); const a = [App.blOpen, log[0]]; delete App.latest.groups; return [a, s('河流圖'), s('2330')];""", help_=False)
    return o is None or o != "ERR" and o[0] == ["半導體", "chain"] and o[1] == '<div class="qnone">找不到「河流圖」，可輸入代號、名稱、族群或名詞的一部分；本站沒有留存資料的代號不在清單內</div>' and codes(o[2]) == ["2330"]


def check_filters(app=APP):
    """A11：ETF 篩選框與重大訊息篩選框用同一規則（取出實際程式執行）。"""
    a = app.index("  const etfQ = () => {")
    etf = app[a:app.index("  $('#etfQ').addEventListener", a)]
    o = _run(app, """const tr = (c, t) => ({ dataset: { etf: c }, cells: [{ textContent: t }] }), T = [tr('0050', '元大台灣500050 上市'), tr('00739', '元大MSCI A股00739 上市'), tr('006203', '元大MSCI台灣006203 上市')], ETF_N = 1;
      const E = q => { const $ = s => s === '#etfQ' ? { value: q } : s === '#view' ? { querySelectorAll: () => T } : null; %s etfQ(); return T.map(t => t.hidden ? 0 : 1).join('') + App.etfQ; };
      const M = q => { const R = ['2330台積電14:35', '2834臺企銀 14:36 KY 公告'].map(t => ({ textContent: t, style: {}, dataset: {} })), n = { style: {} }, $ = s => s === '#mnNone' ? n : { querySelectorAll: () => R };
        %s App.mnQ = q; mnApply(); return R.map(r => r.style.display ? 0 : 1).join(''); };
      return [E('臺灣50'), E('msci 台'), E('００７３９.TW'), E(''), M('臺積電'), M('台企銀'), M('ｋｙ公告'), M(undefined), M('zzz')];""" % (etf, _grab(app, "mnApply")))
    return o is None or o == ["100臺灣50", "001msci 台", "010００７３９.TW", "100", "10", "01", "01", "11", "00"]


def check_files(html=HTML, readme=README):
    return f'app.js?v={hashlib.sha1(APP.encode("utf-8")).hexdigest()[:8]}"' in html and readme.count("python3 tests/test_iter104.py ") == 1


def test_norm():
    assert check_norm()


def test_enter():
    assert check_enter()


def test_enter2():
    assert check_enter2()


def test_groups():
    assert check_groups() and check_order()


def test_filters():
    assert check_filters()


def test_files():
    assert check_files()


def test_contrast():
    R = [
        ("進入後沒清掉", check_enter2, " hits = []; active = -1;\n    if (s?.gk)", "\n    if (s?.gk)"), ("代號只看清單", check_enter2, "|| all.filter(([c])", "|| hits.filter(([c])"),
        ("229 也送出", check_enter2, " || e.keyCode === 229", ""), ("名稱只看清單", check_enter2, "same = all.filter(", "same = hits.filter("),
        ("不統一臺台", check_norm, ".replace(/臺/g, '台')", ""), ("不轉半形", check_norm, "s.normalize('NFKC')", "s"), ("不轉小寫", check_norm, ".normalize('NFKC').toLowerCase()", ".normalize('NFKC')"),
        ("不去空白", check_norm, "/[\\s*-]+|\\.two?\\s*$/g", "/\\.two?\\s*$/g"), ("不去 .TW", check_norm, "/[\\s*-]+|\\.two?\\s*$/g", "/[\\s*-]+/g"), ("不認 .TWO", check_norm, "\\.two?\\s*$", "\\.tw\\s*$"),
        ("名稱 Enter 不進入", check_enter, " || (same.length === 1 && same[0])", ""), ("同名也進入", check_enter, "same.length === 1 && same[0]", "same[0]"), ("名稱開頭就進入", check_enter, "nm(s) === q)", "nm(s).startsWith(q))"),
        ("Enter 漏 ETF", check_enter, "...L?.etfs?.rows, ", ""), ("Enter 漏 gone", check_enter, ", ...L?.gone }", " }"), ("名稱排在方向鍵前", check_enter, "const h = hits[active] || ", "const h = (same.length === 1 && same[0]) || hits[active] || "),
        ("選字中也送出", check_enter, "if (e.isComposing || e.keyCode === 229) return;", ""), ("沒有資料會出錯", check_enter, "...L?.stocks", "...L.stocks"),
        ("原有順序被打亂", check_groups, "hits = hits.concat(near(Object.keys(GN)", "hits = hits.reverse().concat(near(Object.keys(GN)"), ("不限 3 筆", check_groups, ".slice(0, 3);", ";"), ("不排序", check_groups, "nm(a).indexOf(q) - nm(b).indexOf(q) || a.n.length - b.n.length", "0"),
        ("名詞比對內文", check_groups, "n: x[1], t: '名詞說明'", "n: x[1] + x[2], t: '名詞說明'"), ("不跳脫", check_groups, """}>${esc(s.n)}</span><span class="px muted small">${s.t}""", """}>${s.n}</span><span class="px muted small">${s.t}"""),
        ("不切分組", check_groups, "setGroup(s.gk); ", ""), ("不捲到該列", check_groups, ", blJump: 1 }); }\n    if (c[0]", " }); }\n    if (c[0]"), ("同一頁不重畫", check_groups, "location.hash === c) route(", "location.hash === c) void ("),
        ("選到的列不捲動", check_groups, "list.querySelector?.('a.on')?.scrollIntoView({ block: 'nearest' });", ""), ("點擊不看第幾列", check_groups, "hits[a.dataset?.x] || ", ""),
        ("沒有 groups 會出錯", check_order, "App.latest.groups?.[gk] || []", "App.latest.groups[gk]"), ("沒有 HELP 會出錯", check_order, "typeof HELP === 'undefined' ? [] : HELP", "HELP"), ("說明文字沒改", check_order, "代號、名稱、族群或名詞的一部分", "代號或名稱的一部分"),
        ("ETF 篩選沒套用", check_filters, "App.norm(tr.dataset.etf + tr.cells[0].textContent)", "(tr.dataset.etf + tr.cells[0].textContent)"), ("ETF 輸入沒套用", check_filters, "App.etfQ.split(/\\s+/).map(App.norm)", "App.etfQ.split(/\\s+/)"),
        ("訊息篩選沒套用", check_filters, "App.norm(r.textContent)", "r.textContent"), ("訊息輸入沒套用", check_filters, "App.norm(App.mnQ || '')", "(App.mnQ || '')"),
    ]
    assert not check_files(HTML.replace("app.js?v=", "app.js?v=0")) and not check_files(readme="")
    if _node("console.log(1)") is None:
        return
    miss = [name for name, f, a, b in R if f(_mut(APP, a, b))]
    assert not miss, miss
    print(f"  反證 {len(R) + 2} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
