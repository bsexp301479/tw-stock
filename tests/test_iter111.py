"""第 111 輪（不連網、不連資料庫）：類股指數收合時最高 5 個＋最低 5 個（R526）、桌機泡泡圖「圖｜清單」（R527）、
指定族群進來捲到成分股（R528）、漲跌加權方式的說明（R529）。
取出 app.js 的函式在 node 用假畫面執行；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter111.py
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
APP, HTML, README = (SRC(p) for p in ("site/app.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]

# 14 個類股：漲跌 -6～+7；5 日有 3 個沒有值（11 個有值）；20 日只有 10 個有值
SX = {"d": "2026-12-22", "b5": None, "b20": None,
      "r": [[f"類{i:02d}", 100 + i, i - 6, i - 6, None if i in (0, 5, 13) else i * 3 % 14, i if i < 10 else None] for i in range(14)]}


def _names(h):
    return re.findall(r'data-sx="([^"]+)"', h)


def check_sx(app=APP):
    """R526：收合時頭尾各 5 個、說明列在第 5 列之後；沒有值的不佔名額；有值的不到 11 個照舊前 10。"""
    js = "\n".join(_grab(app, n) for n in ("fmt", "sgn", "cls", "md", "noteHTML", "sxCard"))
    o = _node(js + f"\nlet App; const SX = {json.dumps(SX, ensure_ascii=False)}, L = {{ date: SX.d, sx: SX }}, S10 = {{ date: SX.d, sx: {{ ...SX, r: SX.r.slice(0, 10) }} }};" + """
const run = (st, l = L) => { App = st; return sxCard(l); };
console.log(JSON.stringify([run({}), run({ sxSort: { k: 'p', d: 1 } }), run({ sxSort: { k: 'r5', d: -1 } }), run({ sxSort: { k: 'r20', d: -1 } }), run({ sxAll: true }), run({}, S10), run({ sxSel: '類09' }),
  run({}, { date: SX.d, sx: { ...SX, r: SX.r.map((r, i) => i > 5 && i < 12 ? [r[0], r[1], 0, -0, null, null] : r) } })]));""")
    if o in (None, "ERR"):
        return o is None
    a, up, r5, r20, full, ten, sel, tie = o
    nm = lambda xs: [f"類{i:02d}" for i in xs]
    v5 = sorted((i for i in range(14) if i not in (0, 5, 13)), key=lambda i: (-(i * 3 % 14), i))
    gap = lambda hi, lo: f"以上{hi} 5 個，以下{lo} 5 個，中間另有 4 個</td></tr>"
    return (_names(a) == nm([13, 12, 11, 10, 9, 4, 3, 2, 1, 0]) and a.count(gap("最高", "最低")) == 1 and len(_names(a[:a.index("sx-gap")])) == 5
            and _names(up) == nm([0, 1, 2, 3, 4, 9, 10, 11, 12, 13]) and up.count(gap("最低", "最高")) == 1
            and _names(r5) == nm(v5[:5] + v5[-5:]) and r5.count(gap("最高", "最低")) == 1 and a.count('sx-gap" style="cursor:auto"><td colspan="5"') == 1
            and _names(r20) == nm(range(9, -1, -1)) and "sx-gap" not in r20
            and _names(full) == nm(range(13, -1, -1)) and "sx-gap" not in full and 'id="sxMore">收合</button>' in full and 'id="sxMore">顯示全部</button>' in a
            and len(_names(ten)) == 10 and "sx-gap" not in ten and "sxMore" not in ten
            and sel.index('data-sx="類09"') < sel.index('id="sxBox"') < sel.index("sx-gap") < sel.index('data-sx="類04"')
            and _names(tie) == nm([13, 12, 6, 7, 8, 4, 3, 2, 1, 0]) and tie.count('flat">0.00%<span') == 3 and "-0.00" not in tie)   # 同值依官方順序；-0 不寫負號（QA111-1、QA111-2）


BUB = r"""
let raf = [], mob, purged = 0; const out = [], hit = [], seg = {}, ls = { focus: 'B' };
const requestAnimationFrame = f => raf.push(f), matchMedia = () => ({ matches: mob }), esc = x => x, setGroup = () => {}, onRowClick = () => {}, gClick = () => {}, gzFoot = () => {}, groupSeg = () => '<G>';
class MutationObserver { observe() {} }   // 第 165 輪
const stickHeads = () => {}, ftNote = () => '';   // 第 191 輪
const window = { Plotly: 1 }, Plotly = { purge() { purged++; } }, localStore = (k, d) => ls[k] ?? d, md = x => x, bubbleList = () => 'LIST', drawBubble = () => out.push('draw'), showGroup = g => out.push('show ' + g.name);
const onSeg = (id, f) => { seg[id] = f; }, view = { innerHTML: '', addEventListener() {} };
const el = (n, on) => on ? { addEventListener() {}, scrollIntoView: () => hit.push(n), focus: () => hit.push('focus ' + n), closest: s => ({ scrollIntoView: () => hit.push(n + ' ' + s) }) } : null;
const $ = s => s === '#view' ? view : s === '#blBox' ? el(s, view.innerHTML.includes('id="blBox"')) : s === '#blBox tr.on' ? el(s, view.innerHTML.includes('LIST'))
  : s === '#bvSeg .on' ? el(view.innerHTML.match(/data-v="(\w+)" class="on"/)[1], 1) : el(s, view.innerHTML.includes(`id="${s.slice(1)}"`));
const App = { group: 'industry', latest: { dates: ['x'], groups: { industry: [{ name: 'A' }, { name: 'B' }] } } };
const go = (m, st) => { mob = m; Object.assign(App, st); hit.length = out.length = 0; raf = []; renderBubble(); const early = hit.length; raf.forEach(f => f()); return snap(early); };
const snap = early => [view.innerHTML.includes('LIST') ? 'list' : 'chart', view.innerHTML.match(/data-v="(\w+)" class="on"/)?.[1], hit.join(), out.join(), early, App.blJump];
const R = { desk: go(false, { blJump: 0 }), mob: go(true, {}), deskJump: go(false, { blJump: 1 }), mobJump: go(true, { blJump: 1 }) };
go(false, {}); hit.length = 0; purged = 0; seg.bvSeg('list'); R.toList = [...snap(0), purged]; R.keep = go(false, { blJump: 1 });
seg.bvSeg('chart'); R.mobChart = go(true, { blJump: 1 });
go(false, { blJump: 1 }); hit.length = 0; raf = []; App.blJump = 1; renderBubble(); view.innerHTML = ''; raf.forEach(f => f()); R.left = hit.join();
R.cap = [(App.bubbleView = 'chart', renderBubble(), view.innerHTML.includes('顏色：漲跌幅（成分股依市值加權）')), Object.keys(ls)];
console.log(JSON.stringify(R));"""


def check_bubble(app=APP):
    """R527、R528：預設（桌機圖、手機清單）、切換與記住、捲到成分股只做一次、換頁後不出錯。"""
    o = _node("const isDark = () => false;\n" + "\n".join(_grab(app, n) for n in ("segHTML", "bubbleLegend", "renderBubble")) + BUB)
    if o in (None, "ERR"):
        return o is None
    card = "#gTitle .card"
    return o == {"desk": ["chart", "chart", "", "draw,show B", 0, 0], "mob": ["list", "list", "", "", 0, 0],
                 "deskJump": ["chart", "chart", card, "draw,show B", 0, 0], "mobJump": ["list", "list", "#blBox tr.on", "", 0, 0],
                 "toList": ["list", "list", "focus list", "draw,show B", 0, 0, 1], "keep": ["list", "list", "#blBox tr.on", "", 0, 0],
                 "mobChart": ["chart", "chart", card, "draw,show B", 0, 0], "left": "", "cap": [True, ["focus"]]}


def check_note(app=APP):
    return "正 = 偏流入；漲跌 = 成分股依市值加權，下面是漲跌家數；成交 = 成交額（億）" in _grab(app, "bubbleList") and "localStore('bubbleView'" not in app


def test_sx():
    assert check_sx()


def test_bubble():
    assert check_bubble() and check_note()


def test_real():
    """現有匯出：預設排序下，畫面的 10 個就是漲跌最高 5 個與最低 5 個。沒有檔案就略過。"""
    p = ROOT / "site/data/latest.json"
    L = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    r = [x for x in (L.get("sx") or {}).get("r", []) if x[3] is not None]
    if len(r) <= 10:
        return
    o = _node("\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "md", "noteHTML", "sxCard")) + f"\nconst App = {{}}; console.log(JSON.stringify(sxCard({json.dumps({'date': L['date'], 'sx': L['sx']})})));")
    s = sorted(r, key=lambda x: -x[3])
    assert o is None or _names(o) == [x[0] for x in s[:5] + s[-5:]]


def test_files():
    assert f'app.js?v={SHA(APP)}"' in HTML and README.count("python3 tests/test_iter111.py ") == 1 and README.count("- 第 111 輪看族群：") == 1


def test_contrast():
    if _node("console.log(1)") is None:
        return
    rows = [
        ("只列前 10", check_sx, "cut = !App.sxAll && val.length > 10", "cut = false"), ("沒有值的佔名額", check_sx, "all.filter(([r]) => r[K] != null)", "all"),
        ("最低只列 4 個", check_sx, "val.slice(-5)", "val.slice(-4)"), ("最高最低寫反", check_sx, "o.d < 0 ? ['最高', '最低']", "o.d > 0 ? ['最高', '最低']"),
        ("說明列位置", check_sx, "cut && i === 4 ? gap", "cut && i === 5 ? gap"), ("沒有說明列", check_sx, "cut && i === 4 ? gap", "false ? gap"), ("個數算錯", check_sx, "${S.r.length - 10} 個", "${S.r.length} 個"),
        ("跨欄不對", check_sx, 'sx-gap" style="cursor:auto"><td colspan="5"', 'sx-gap" style="cursor:auto"><td colspan="4"'), ("N 少算沒有值的", check_sx, "${S.r.length - 10} 個", "${val.length - 10} 個"),
        ("同值順序反", check_sx, "|| a[1] - b[1]; });\n  const val", "|| b[1] - a[1]; });\n  const val"), ("負零", check_sx, ".replace(/^-(?=[0.]+$)/, '')", ""),
        ("全部也切", check_sx, "!App.sxAll && val", "val"), ("10 個有值也切", check_sx, "val.length > 10", "val.length > 9"),
        ("桌機預設清單", check_bubble, "(mob ? 'list' : 'chart')", "'list'"), ("手機預設圖", check_bubble, "(mob ? 'list' : 'chart')", "'chart'"), ("桌機沒有切換", check_bubble, "${segHTML('bvSeg'", "${mob && segHTML('bvSeg'"),
        ("切換不記住", check_bubble, "App.bubbleView = v;", ""), ("不釋放泡泡圖", check_bubble, "if (window.Plotly && $('#bubble')) Plotly.purge('bubble'); renderBubble();", "renderBubble();"), ("切換後焦點不見", check_bubble, "$('#bvSeg .on').focus();", ""),
        ("圖不捲動", check_bubble, "$('#gTitle')?.closest('.card').scrollIntoView()", "0"), ("每次都捲", check_bubble, "if (App.blJump) { App.blJump = 0; requestAnimationFrame(() => $('#gTitle')", "if (1) { App.blJump = 0; requestAnimationFrame(() => $('#gTitle')"),
        ("捲動旗標沒清", check_bubble, "App.blJump = 0; requestAnimationFrame(() => $('#gTitle')", "requestAnimationFrame(() => $('#gTitle')"), ("換頁後出錯", check_bubble, "$('#gTitle')?.closest", "$('#gTitle').closest"),
        ("圖沒寫加權", check_bubble, "漲跌幅（成分股依市值加權）", "漲跌幅"), ("清單沒寫加權", check_note, "漲跌 = 成分股依市值加權，下面是漲跌家數；", ""),
    ]
    miss = []
    for name, f, a, b in rows:
        try:
            ok = f(_mut(APP, a, b))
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
