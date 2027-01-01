"""第 110 輪（不連網、不連資料庫）：今日總覽「即將除權息」卡，全市場除權息預告（R523 清單、R524 文字、R525 位置與操作）。
取出 app.js、stock.js 的函式在 node 執行，和自選頁 watchNx 的文字逐檔比對；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter110.py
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

# 資料日 12/22（週二）：同日多檔、跨年、待公告、除權（現金 0）、權息、已下市代號、名稱要跳脫
LAT = {"date": "2026-12-22", "stocks": {c: {"n": n} for c, n in (("2474", "可成"), ("1707", "葡萄王"), ("5434", "崇<越"), ("2454", "聯發科"), ("6629", "泰金-KY"))},
       "etfs": {"rows": {c: {"n": n} for c, n in (("00907", "永豐優息存股"), ("00939", "統一台灣高息動能"))}},
       "nx": {"00907": ["2026-12-23", "息", 0.268], "00939": ["2027-01-04", "息", None], "1707": ["2026-12-30", "息", 1.9], "2454": ["2027-01-04", "權息", 24.5],
              "2474": ["2026-12-23", "息", 3.321435], "5434": ["2026-12-23", "權", 0], "6629": ["2026-12-29", "息", 4.79945863], "9999": ["2026-12-23", "息", 1]}}


def _run(app, body, lat=LAT, now="2026-12-23T10:00:00+08:00", st="{}"):
    js = "\n".join(_grab(app, n) for n in ("esc", "md", "segHTML", "fmt", "twParts", "nxKind", "nxAll", "nxRow", "nxList", "nxBoard", "watchNx")) + "\n" + _grab(STK, "dfmt")
    return _node(js + f"""
const L = {json.dumps(lat, ensure_ascii=False)}, holdLoad = () => ({{}}), App = Object.assign({{ latest: L, watch: new Set(['2454', '1111']), now: () => new Date('{now}') }}, {st});
const txt = h => h.replace(/<\\/h3>|<\\/div>/g, '\\n').replace(/<[^>]+>/g, '').split('\\n').map(s => s.trim()).filter(Boolean), out = {{}};
{body}
console.log(JSON.stringify(out));""")


FULL = ["12/23　3 檔", "可成 2474　除息　現金股利 3.321435 元　試算 →", "崇&lt;越 5434　除權　試算 →", "永豐優息存股 00907　除息　配息 0.268 元　試算 →",
        "12/29　1 檔", "泰金-KY 6629　除息　現金股利 4.79945863 元　試算 →", "12/30　1 檔", "葡萄王 1707　除息　現金股利 1.9 元　試算 →",
        "01/04　2 檔", "聯發科 2454★　除權息　現金股利 24.5 元　試算 →", "統一台灣高息動能 00939　除息　金額待公告　試算 →"]


def check_list(app=APP):
    """R523：依日期，同日股票在前、ETF 在後；清單外的代號不列；股票｜ETF 切換後檔數與日期跟著變。"""
    o = _run(app, "for (const k of [undefined, 'all', 's', 'e']) { App.nxK = k; out[k] = txt(nxList(L)); }")
    return o is None or o != "ERR" and o["undefined"] == o["all"] == FULL and o["e"] == ["12/23　1 檔", FULL[3], "01/04　1 檔", FULL[10]] \
        and o["s"] == ["12/23　2 檔", FULL[1], FULL[2], *FULL[4:8], "01/04　1 檔", FULL[9]]


def check_same(app=APP):
    """R524：每檔的日期、類型、金額和自選頁「即將除權息」逐字相同，連到個股頁與試算。"""
    o = _run(app, r"""const W = Object.keys(L.nx).filter(c => c !== '9999'); App.watch = new Set(W);
out.w = Object.fromEntries(W.map(c => [c, watchNx().split('<div class="al-row">').find(h => h.includes('#/stock/' + c + '"')).split('</div>')[0]]));
out.b = Object.fromEntries(W.map(c => [c, nxRow(L, c)]));""")
    if o in (None, "ERR"):
        return o is None
    tail = lambda h: re.sub(r"<[^>]+>", "", h).split("　", 1)[1]
    return len(o["w"]) == 7 and all(tail(o["w"][c]) == f"{v[0][5:].replace('-', '/')} {tail(o['b'][c])}" and f'<a href="#/stock/{c}">' in o["b"][c] and f'href="#/tools/dv?c={c}"' in o["b"][c]
                                    for c, v in LAT["nx"].items() if c != "9999")


def check_head(app=APP):
    """R523：標題列檔數；今天以前的不列；沒有預告就沒有卡；只有股票時不出現切換。R525：預設收合。"""
    nx = lambda *k: {**LAT, "nx": {c: LAT["nx"][c] for c in k}}
    head = lambda lat=LAT, now="2026-12-23T10:00:00+08:00", st="{}": _run(app, "const h = nxBoard(L); out.h = h && txt(h.split('</summary>')[0])[0]; out.seg = h.includes('nxSeg'); out.open = h.includes('nx-box\" open'); out.on = h.split('class=\"on\">').slice(1).map(x => x.split('<')[0]).join(); out.t = txt(h.replace(/<\\/button>/g, '</div>')).slice(1, 4).join(); out.x = h.includes('不代表不配息。除權的配股與現金增資條件見個股頁。'); out.n = h.split('al-row').length - 1;", lat, now, st)
    o = [head(), head(st="{ nxOpen: true, nxK: 'e' }"), head(now="2026-12-23T16:30:00Z"), head(now="2027-01-05T09:00:00+08:00"), head({**LAT, "nx": {}}), head({k: v for k, v in LAT.items() if k != "nx"}),
         head(nx("2454")), head(nx("6629"), st="{ nxK: 'e' }"), head(nx("00907"), st="{ nxK: 's' }")]
    if o[0] is None:
        return True
    return "ERR" not in o and [x["h"] for x in o] == ["即將除權息12/23 3 檔　12/29 以前 4 檔　共 7 檔"] * 2 + ["即將除權息12/29 1 檔　共 4 檔", "", "", "", "即將除權息01/04 1 檔　共 1 檔", "即將除權息12/29 1 檔　共 1 檔", "即將除權息12/23 1 檔　12/29 以前 1 檔　共 1 檔"] \
        and [x["seg"] for x in o] == [True, True, True] + [False] * 6 and [x["open"] for x in o[:3]] == [False, True, False] \
        and [x["on"] for x in o[:2]] == ["全部", "ETF 2"] and o[0]["t"] == "全部,股票 5,ETF 2" and o[0]["x"] and [x["n"] for x in o[-3:]] == [1, 1, 1]   # QA110-1、QA110-2


def check_wire(app=APP):
    """R525：在處置／注意股前面；兩張卡的展開各自記住；切換只換清單（焦點留在按鈕）；名詞說明；近期除息的說明有連結。"""
    t = _grab(app, "renderToday")
    return ("    ${nxBoard(L)}\n    ${irBoard(L)}\n    ${alertBoard(L)}${newsBoard(L)}`" in t and "$('#view details.nx-box')?.addEventListener('toggle', e => { App.nxOpen = e.target.open; });" in t
            and "$('#view details.al-box:not(.nx-box):not(.ir-box)')?.addEventListener('toggle', e => { App.alOpen" in t and re.search(r"onSeg\('nxSeg', v => \{ App\.nxK = v; [^\n]*b\.classList\.toggle\('on', b\.dataset\.v === v\)\); \$\('#nxL'\)\.innerHTML = nxList\(L\); \}\);\n", t) is not None
            and "即將除權息: 'nx'" in _grab(app, "HELP_S") and "(by === 'dv' ? '還沒除權息的預告見<a href=\"#/today/ov/nx\"" in _grab(app, "renderRank"))


def test_board():
    assert check_list() and check_same() and check_head() and check_wire()


def test_real():
    """現有匯出：latest.json 的每一筆和個股檔的下一次預告相同（日期、類型、金額）。沒有檔案就略過。"""
    p = ROOT / "site/data/latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    for c, v in (L.get("nx") or {}).items():
        f = ROOT / "site/data" / ("stocks" if c in L["stocks"] else "etfp") / f"{c}.json"
        if f.exists():
            x = json.loads(f.read_text(encoding="utf-8"))["nx"][0]
            assert [x["d"], "增" if x["t"] == "權" and x.get("sr") and not x.get("s") else x["t"], x["c"]] == v and v[0] > L["date"], c


def test_files():
    assert f'app.js?v={SHA(APP)}"' in HTML and README.count("python3 tests/test_iter110.py ") == 1 and README.count("- 第 110 輪即將除權息：") == 1


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("同日 ETF 排前面", check_list, "(L.stocks[c] ? 0 : 1)", "(L.stocks[c] ? 1 : 0)"), ("沒依日期排", check_list, "k = c => L.nx[c][0] + ", "k = c => '' + "), ("清單外的代號也列", check_list, "(L.stocks[c] || R[c]) && L.nx[c][0]", "L.nx[c][0]"),
        ("切換沒作用", check_list, "(App.nxK === 's') === !!L.stocks[c]", "true"), ("沒有星號", check_list, "App.watch.has(c) ? '<span class=\"hi\"", "false ? '<span class=\"hi\""), ("沒有跳脫", check_list, "${esc((s || L.etfs.rows[c]).n)}", "${(s || L.etfs.rows[c]).n}"),
        ("除權寫成待公告", check_same, "amt = x == null ?", "amt = !x ?"), ("待公告沒寫", check_same, "amt = x == null ? '金額待公告'", "amt = x == null ? ''"), ("金額捨入", check_same, "dfmt(x, 8)} 元` : '';", "dfmt(x, 2)} 元` : '';"),
        ("ETF 寫現金股利", check_same, "s ? '現金股利' : '配息'} ${dfmt(x, 8)} 元` : ''", "'現金股利'} ${dfmt(x, 8)} 元` : ''"), ("過期的還在", check_head, " && L.nx[c][0] >= now", ""), ("當天的不見", check_head, "L.nx[c][0] >= now", "L.nx[c][0] > now"),
        ("用瀏覽器時區", check_head, "now = twParts(App.now()).date", "now = App.now().toISOString().slice(0, 10)"), ("7 天算成 6 天", check_head, "+ 7 * 864e5", "+ 6 * 864e5"), ("空卡", check_head, "return !W.length ? ''", "return !L.nx ? ''"),
        ("預設展開", check_head, "App.nxOpen ? ' open'", "1 ? ' open'"), ("處置卡的展開記錯", check_wire, "details.al-box:not(.nx-box)", "details.al-box:not(.x)"), ("切換後整頁重畫", check_wire, "$('#nxL').innerHTML = nxList(L);", "renderToday();"),
        ("只剩一類時留著篩選", check_head, "  if (!S || S === W.length) App.nxK = 'all';", ""), ("切換檔數寫反", check_head, "`股票 ${S}`", "`股票 ${W.length - S}`"), ("重畫後按鈕回到全部", check_head, "App.nxK || 'all')", "'all')"),
        ("現金增資說明不見", check_head, "。除權的配股與現金增資條件見個股頁", ""), ("切換後按鈕樣式不變", check_wire, "b.classList.toggle('on', b.dataset.v === v)", "b"),
    ]
    miss = []
    for name, f, a, b in rows:
        try:
            ok = f(_mut(APP, a, b))
        except (IndexError, KeyError, AttributeError, TypeError):   # 改壞後輸出不成形也算擋下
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
