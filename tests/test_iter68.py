"""第 68 輪（不連網、不連資料庫）：各頁卡片加「名詞說明 →」（F68-1，F57-延伸a、Q57-1）。
對照表（HELP_H2、HELP_L、RANK_HELP、SCR_HELP）在 node 取值後和原始碼標題、help.js 名詞代號比對；helpLinks 用簡易 DOM 替身在 node 執行；
排行篩選列、選股那一行取出原樣在 node 執行。改前原始碼由現行原始碼把本輪改動換回去重建，雜湊須等於改前 app.js。
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter68.py
"""
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter65 as T65  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HLP, HTML, README, ITER = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/help.js", "site/index.html", "README.md", "docs/iterations/README.md"))
_grab, _node, _mut, SHA, WORDS, NODE14 = T65._grab, T65._node, T65._mut, T65.SHA, T65.WORDS, T65.T61.NODE14
OLD, NEW = "b36a4124", "b66bd5bc"                              # 改前、本輪套用後的 app.js sha1 前 8 碼
KEEP_V = {"app.css": "fe61a4df", "stock.js": "60a4ea5c", "tools.js": "85f0b016", "help.js": "030c7464", "compare.js": "181475e6"}

# ─── 逐字（02-pm.md 二之一）──────────────────────────────────────────
H2 = {"資金象限": "quad", "象限說明": "quad", "類股指數": "sx", "即將除權息": "nx", "近期表現": "adj", "近期表現（含息）": "tr", "股利與填息": "fill", "配息與填息": "fill",
      "本益比河流圖（近一年）": "band", "淨值比河流圖（近一年）": "band", "法人買賣超": "inst", "股權分散": "big", "信用交易": "margin", "借券賣出": "sbl", "當沖": "dtr",
      "主動 ETF 持有": "aetf", "月營收": "rev", "季報": "eps", "重大訊息": "mn", "台指期近月": "basis", "期貨法人未平倉": "oi", "公司資料": "ld", "錢流去哪": "grp"}
HL = [["信用交易 ", "mt"], ["估值位置", "pos"], ["市場寬度", "brd"], ["三大法人　上市", "inst"], ["每單位淨值", "pm"], ["外資持股比率", "fh"], ["52週", "w52"], ["區間高", "w52"], ["區間低", "w52"], ["本益比", "pe"], ["股價淨值比", "pb"], ["殖利率", "dy"], ["市值", "mc"], ["週轉率", "to"]]
RK = {**{k: "inst" for k in ("n+", "n-", "f+", "f-", "t+", "t-", "d+", "d-", "fs", "ts", "s")}, "p+": "lm", "p-": "lm", "vr": "vr", "nh": "nh", "rs20": "rs", "to": "to",
      "dtr": "dtr", "ry": "rev", "dy": "dy", "dv": "exd", "pe": "pe", **{k: "margin" for k in ("m+", "m-", "mr", "s+", "s-")}, "sr": "sr", "mu": "mu", "l+": "sbl", "lp": "sbl", "tv": "tv"}
SC = {"to": "to", "lm": "lm", "r5": "adj", "r20": "adj", "r60": "adj", "ma": "bias", "bx": "bias", "nh": "nh", "nl": "nh", "hd": "w52", "vr": "vr", "dtr": "dtr",
      "rs20": "rs", "rs60": "rs", "kx": "kd", "rl": "rsi", "ru": "rsi", **{k: "inst" for k in ("s", "fs", "ts", "f5", "t5", "n5", "t5r", "n5r", "n20")}, "fh": "fh", "kh": "big", "kh4": "big",
      "m5d": "margin", "m5u": "margin", "sr": "sr", "mu": "mu", "lp": "sbl", "l5": "sbl", "ry": "rev", "rc": "rev", "rh": "rev", "r3": "rev", "rvn": "rev", "ey": "eps", "gmy": "rev",
      "e4": "eps", "eh": "eps", "ed": "eps", "et": "eps", "roe": "roe", "dr": "roe", "pe": "pe", "dy": "dy", "dvk": "exd", "dvf": "fill", "dvu": "fill", "dvr": "exd", "dvs": "dvs",
      "nxd": "nx", "mnd": "mn", "pb": "pb", "pbp": "pos", "xd": "alert", "xt": "alert", "tv": "tv", "a20": "tv", "mc": "mc", "mcl": "mc", "p": "lm", "lyr": "ld", "xc": "cchg", "xm": "mstop"}
NO_SC = {"gp", "mk", "xn", "cg", "cl", "dv5"}
LINK = lambda i: f'<a class="muted small nw" href="#/help/{i}">名詞說明 →</a>'
HELPA = "const helpA = id => `<a class=\"muted small nw\" href=\"#/help/${id}\">名詞說明 →</a>`;\n"
OBS = "  new MutationObserver(helpLinks).observe($('#view'), { childList: true, subtree: true });   // 第 68 輪 F68-1\n"
STICK = "  new MutationObserver(stickHeads).observe($('#view'), { childList: true });\n"
TV_NEW = "</select>${RANK_HELP[by] ? helpA(RANK_HELP[by]) : ''}\n"
SCR = ("      ${(u => u.length ? `<div class=\"muted small\" style=\"margin-top:8px\">名詞說明：${u.map(i => `<a href=\"#/help/${i}\" style=\"color:var(--blue)\">"
       "${HELP.flatMap(g => g[2]).find(x => x[0] === i)[1]}</a>`).join('　')}</div>` : '')([...new Set(conds.map(c => SCR_HELP[c.id]).filter(Boolean))])}\n")
BLOCKS = [("// 第 68 輪 F68-1：排行對應的名詞", "};\n"), ("// 第 68 輪 F68-1：選股條件對應的名詞", "};\n"), ("// 第 68 輪 F68-1（F57-延伸a）", "\n}\n\n")]
README_T = "python3 tests/test_iter68.py                     # 第 68 輪測試（各頁卡片名詞說明連結）"
README_R = ("- 第 68 輪前端小項：各頁卡片標題旁加「名詞說明 →」，點了到名詞說明頁對應的名詞（今日頁總覽、法人資金、信用估值、期貨，泡泡圖，自選「即將除權息」，"
            "ETF 持股頁「每單位淨值」，個股頁走勢、籌碼、基本面各卡）；排行在成交額門檻選單右邊放目前排行的名詞連結（成交額排行沒有）；選股在條件下方列出已選條件用到的名詞。"
            "依卡片標題文字對照（app.js 的 HELP_H2、HELP_L、RANK_HELP、SCR_HELP），名詞說明頁本身不加。不改匯出、不需重新 export。")
ITER_H = "- 第 68 輪（2026-12-07 使用者選 F57-延伸a 各頁卡片名詞說明連結，五角色）。"


def old_src(app):
    """把本輪改動換回改前（三段區塊、選股那一行、init 那一行各 1 次，篩選列尾巴 1 次）。"""
    for a, z in BLOCKS:
        assert app.count(a) == 1, a
        i = app.index(a)
        app = app[:i] + app[app.index(z, i) + len(z):]
    for s in (SCR, OBS):
        assert app.count(s) == 1, s
        app = app.replace(s, "")
    assert app.count(TV_NEW) == 1
    return app.replace(TV_NEW, "</select>\n")


def _maps(app):
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "RANK_HELP", "SCR_HELP", "helpA"))
    return _node(js + "\nconsole.log(JSON.stringify([HELP_H2, HELP_L, RANK_HELP, SCR_HELP, helpA('x')]));")


# ─── 程式（驗收 1～6）────────────────────────────────────────────────
def check_src(app=APP):
    m = _maps(app)
    seg = "\n".join(l for l in app.splitlines() if "第 68 輪" in l or "HELP" in l) + _grab(app, "helpLinks")
    return ((m is None or m == [H2, HL, RK, SC, LINK("x")])
            and all(len(re.findall(rf"^const {n}\b", app, re.M)) == 1 for n in ("HELP_H2", "HELP_L", "RANK_HELP", "SCR_HELP", "helpA"))
            and len(re.findall(r"^function helpLinks\(", app, re.M)) == 1 and app.count(HELPA) == 1 and app.count(SCR) == 1
            and app.count(OBS) == 1 and OBS in _grab(app, "init") and app.count(STICK) == 1 and app.count(TV_NEW) == 1 and app.count("第 68 輪") == 4
            and len(re.findall(r"noteHTML\((['`])(.+?)\1,", app + STK)) == 8 and not [w for w in NODE14 if w in seg])


def check_old(app=APP, strict=None):
    """改前重建：現行檔 = 本輪套用後時，雜湊 = 改前，且 diff -U0 為 -1／+30（驗收 3）；之後輪次自動不比。"""
    try:
        o = old_src(app)
    except (AssertionError, ValueError):
        return False
    if strict is None:
        strict = SHA(app) == NEW
    if not strict:
        return True
    d = [l for l in difflib.unified_diff(o.splitlines(), app.splitlines(), n=0, lineterm="") if not l.startswith(("---", "+++", "@@"))]
    return SHA(o) == OLD and sum(l.startswith("-") for l in d) == 1 and sum(l.startswith("+") for l in d) == 30


def check_same(src=None):
    src = src or {n: SRC(f"site/{n}") for n in KEEP_V}
    return all(SHA(src[n]) == h for n, h in KEEP_V.items())


# ─── 對照表一致性（驗收 7～11）──────────────────────────────────────────
def _terms(hlp):
    return _node(_grab(hlp, "HELP") + "\nconsole.log(JSON.stringify(HELP.map(g => [g[0], g[2].map(x => [x[0], x[1]])])));")


def check_map(app=APP, stk=STK, hlp=HLP, fut="台指期近月"):
    m, t = _maps(app), _terms(hlp)
    if m is None or t is None:
        return True
    if "ERR" in (m, t):
        return False
    h2, hl, rk, sc, _ = m
    body, nol = app.replace(_grab(app, "HELP_H2"), "") + stk, app.replace(_grab(app, "HELP_L"), "") + stk   # 對照表本身不算
    band = lambda k: (k.endswith("河流圖（近一年）") and f"'{k[:-8]}'" in _grab(stk, "BAND_NM")            # 切淨值比時由 BAND_NM 組字
                      and "$('#bandT').textContent = nm + '河流圖（近一年）';" in stk)
    seen = lambda k: f"<h2>{k}</h2>" in body or f'<h2 id="bandT">{k}</h2>' in body or f"'{k}'" in body or band(k)
    terms, groups = {x[0] for g in t for x in g[1]}, {g[0] for g in t}
    ranks = set(re.findall(r"\['([^']+)', '[^']*', '", _grab(app, "RANKS")))
    conds = re.findall(r"\{ id: '(\w+)'", _grab(app, "SCREEN_CONDS"))
    vals = list(h2.values()) + [v for _, v in hl] + list(rk.values()) + list(sc.values())
    return (all(seen(k) for k in h2 if k != "台指期近月") and (fut is None or (fut == "台指期近月" and fut in h2))
            and all(f'<div class="l">{p}' in nol or f"['{p}', " in nol or f"'{p}" in nol for p, _ in hl)
            and all(v in terms and v not in groups for v in vals)
            and set(rk) <= ranks and ranks == set(rk) and len(ranks) == 32
            and set(sc) <= set(conds) and set(conds) - set(sc) == NO_SC and len(conds) == 75)


# ─── helpLinks（驗收 12～17）：簡易 DOM 替身在 node 執行 ─────────────────────
DOM = r"""
class El {
  constructor(t, c, p) { this.tagName = t.toUpperCase(); this.cls = c ? c.split(' ') : []; this.parentElement = p; this.dataset = {}; this.kids = []; }
  get textContent() { return this.kids.map(k => k.tagName ? k.textContent : k.raw.replace(/<[^>]+>/g, '')).join(''); }
  get children() { return this.kids.filter(k => k.tagName); }
  all() { return this.children.flatMap(c => [c, ...c.all()]); }
  one(s) { const m = /^(\w*)((?:\.[\w-]+)*)(?::not\(\[data-(\w+)\]\))?$/.exec(s); if (!m) throw Error(s);
    return (!m[1] || this.tagName === m[1].toUpperCase()) && m[2].split('.').filter(Boolean).every(c => this.cls.includes(c)) && !(m[3] && m[3] in this.dataset); }
  matches(sel) { return sel.split(',').some(s => { const ps = s.trim().split(/\s*>\s*/); let e = this;
    for (let i = ps.length - 1; i >= 0; i--) { if (!e || !e.tagName || !e.one(ps[i])) return false; e = e.parentElement; } return true; }); }
  querySelectorAll(sel) { return this.all().filter(e => e.matches(sel)); }
  querySelector(sel) { return sel.startsWith(':scope > ') ? this.children.find(c => c.matches(sel.slice(9))) || null : this.all().find(e => e.matches(sel)) || null; }
  insertAdjacentHTML(pos, html) { const n = { raw: html };
    if (pos === 'beforeend') return void this.kids.push(n);
    const k = this.parentElement.kids, i = k.indexOf(this); k.splice(pos === 'beforebegin' ? i : i + 1, 0, n); }
  get html() { return `<${this.tagName.toLowerCase()}${this.cls.length ? ` class="${this.cls.join(' ')}"` : ''}${Object.entries(this.dataset).map(([k, v]) => ` data-${k}="${v}"`).join('')}>`
    + this.kids.map(k => k.tagName ? k.html : k.raw).join('') + `</${this.tagName.toLowerCase()}>`; }
}
const mk = (s, p) => { if (typeof s === 'string') return { raw: s }; const e = new El(s[0], s[1], p); e.kids = s[2].map(c => mk(c, e)); return e; };
const view = new El('div', '', null), $ = () => view, location = { hash: '' };
const page = spec => { view.kids = spec.map(s => mk(s, view)); };
const run = ([hash, specs, n]) => { try { location.hash = hash; page(specs[0]); for (let i = 0; i < n; i++) helpLinks();
  for (const s of specs.slice(1)) { page(s); helpLinks(); } return view.kids.map(k => k.html).join(''); } catch (e) { return 'ERR'; } };
"""
SEC = lambda *kids: ["div", "sec-h", list(kids)]
STAT = lambda l: ["div", "card stat", [["div", "l", l], ["div", "v", ["1"]]]]
P_OV = [SEC(["h2", "", ["資金象限"]], ["span", "muted small", ["近 5 日"]]), STAT(["市場寬度 12/07（自算，股票，不含 ETF）"]), SEC(["h2", "", ["公司資料"]])]
P_FUND = [SEC(["h2", "", ["股利與填息"]], ["span", "muted small", ["近 5 年"]], ["span", "sp", []], ["a", "muted small", ["試算 →"]])]
CASES = [
    ("#/today/ov", [P_OV], 1),                                                                   # 0 一般頁：h2 沒有 .sp、小卡、不在對照表
    ("#/stock/2330/fund", [P_FUND], 1),                                                          # 1 有直屬 .sp：連結在 .sp 前
    ("#/x", [[SEC(["h2", "", ["資金象限（說明）"]]), SEC(["h2", "", [" 資金象限 "]])]], 1),         # 2 全文相同（trim）才補
    ("#/today/credit", [[STAT(["信用交易 12/07（股票，不含 ETF）", ["a", "muted small", ["看排行 →"]]]), STAT(["信用交易"])]], 1),   # 3 小卡開頭
    ("#/today/ov", [P_OV], 2),                                                                   # 4 執行兩次
    ("#/help/roe", [P_OV], 1), ("#/help", [[SEC(["h2", "", ["信用交易"]])]], 1),                  # 5、6 名詞說明頁
    ("#/x", [[["summary", "sec-h", [["h2", "", ["重大訊息"]]]], ["div", "card", [["div", "l", ["市場寬度"]]]]]], 1),   # 7 不符合選擇器
    ("#/x", [[SEC(["h2", "", ["季報"]], ["div", "", [["span", "sp", []]]])]], 1),                  # 8 .sp 不是直屬
    ("#/today/ov", [P_OV, P_FUND], 1),                                                           # 9 換頁
]
H = lambda t, hl=True: f'<h2{" data-hl=\"1\"" if hl else ""}>{t}</h2>'
OV_1 = (f'<div class="sec-h">{H("資金象限")}<span class="muted small">近 5 日</span>{LINK("quad")}</div>'
        f'<div class="card stat"><div class="l" data-hl="1">市場寬度 12/07（自算，股票，不含 ETF）　{LINK("brd")}</div><div class="v">1</div></div>'
        f'<div class="sec-h">{H("公司資料")}{LINK("ld")}</div>')
FUND_1 = f'<div class="sec-h">{H("股利與填息")}<span class="muted small">近 5 年</span>{LINK("fill")}<span class="sp"></span><a class="muted small">試算 →</a></div>'
OV_0 = OV_1.replace(f"　{LINK('brd')}", "").replace(LINK("quad"), "").replace(LINK("ld"), "").replace(' data-hl="1"', "")
EXPECT = [
    OV_1, FUND_1,
    f'<div class="sec-h">{H("資金象限（說明）")}</div><div class="sec-h">{H(" 資金象限 ")}{LINK("quad")}</div>',
    (f'<div class="card stat"><div class="l" data-hl="1">信用交易 12/07（股票，不含 ETF）<a class="muted small">看排行 →</a>　{LINK("mt")}</div><div class="v">1</div></div>'
     '<div class="card stat"><div class="l" data-hl="1">信用交易</div><div class="v">1</div></div>'),
    OV_1, OV_0, f'<div class="sec-h">{H("信用交易", False)}</div>',
    '<summary class="sec-h"><h2>重大訊息</h2></summary><div class="card"><div class="l">市場寬度</div></div>',
    f'<div class="sec-h">{H("季報")}<div><span class="sp"></span></div>{LINK("eps")}</div>',
    FUND_1,
]


def check_dom(app=APP):
    js = "\n".join(_grab(app, n) for n in ("HELP_H2", "HELP_L", "helpA", "helpLinks"))
    o = _node(js + DOM + f"console.log(JSON.stringify({json.dumps(CASES, ensure_ascii=False)}.map(run)));")
    return o is None or o == EXPECT


# ─── 排行、選股（驗收 18～22）──────────────────────────────────────────
def _tv(app):
    i = app.index('<select id="tvSel"')
    return "`" + app[i:app.index("\n", app.index("</select>", i))] + "`"


def check_rank(app=APP):
    bys = ["n+", "tv", "p+", "dv", "rs20", "mr", "lp", "zz"]
    js = "\n".join(_grab(app, n) for n in ("RANK_HELP", "helpA"))
    o = _node(js + f"\nconst minTv = '0.5';\nconsole.log(JSON.stringify([{json.dumps(bys)}.map(by => {_tv(app)}), (by => {_tv(old_src(APP))})('tv')]));")
    if o is None:
        return True
    if o == "ERR":
        return False
    (n, tv, *rest, zz), old = o
    return (n == old + LINK("inst") and tv == old + LINK("tv") and zz == old and rest == [old + LINK(i) for i in ("lm", "exd", "rs", "margin", "sbl")]
            and old.endswith("</select>"))


SC_CASES = [["roe", "dr", "pe", "tv"], ["tv", "mc"], [], ["pe", "roe"], ["roe", "ry", "gmy"]]
BL = lambda i, n: f'<a href="#/help/{i}" style="color:var(--blue)">{n}</a>'
DIV = lambda *a: f'<div class="muted small" style="margin-top:8px">名詞說明：{"　".join(a)}</div>'
ROE, PE, REV = BL("roe", "ROE、負債比、每股淨值"), BL("pe", "本益比"), BL("rev", "營收年增、毛利率、淨利率")
SC_EXPECT = [DIV(ROE, PE, BL("tv", "成交額、20 日均成交額")), DIV(BL("tv", "成交額、20 日均成交額"), BL("mc", "市值")), "", DIV(PE, ROE), DIV(ROE, REV)]


def check_scr(app=APP, hlp=HLP):
    js = _grab(app, "SCR_HELP") + "\n" + _grab(hlp, "HELP")
    line = next((l.strip() for l in app.splitlines() if "名詞說明：${u.map" in l), None)
    if not line:
        return False
    o = _node(js + f"\nconsole.log(JSON.stringify({json.dumps(SC_CASES)}.map(ids => {{ const conds = ids.map(id => ({{ id }})); "
                   f"try {{ return `{line}`; }} catch (e) {{ return 'ERR'; }} }})));")
    return o is None or o == SC_EXPECT


def test_src_map_dom():
    assert check_src()
    assert check_old()
    assert check_same()
    assert check_map(fut=_latest().get("futures", {}).get("name") if _latest() else None)
    assert check_dom()
    assert check_rank()
    assert check_scr()


# ─── 檔案、用詞、文件（驗收 23、27、29）──────────────────────────────────
def check_files(html=HTML, app=APP):
    v = dict(re.findall(r'(\w+\.(?:js|css))\?v=(\w+)"', html))
    return v == {"app.js": SHA(app), **KEEP_V} and html.count("?v=") == 6 and f"app.js?v={OLD}" not in html


def check_words(app=APP, readme=README, it=ITER):
    seg = [l for l in app.splitlines() if "第 68 輪" in l or "名詞說明" in l]
    seg += [l for l in readme.splitlines() if l.startswith(("- 第 68 輪", "python3 tests/test_iter68.py"))] + [l for l in it.splitlines() if l.startswith("- 第 68 輪")]
    s = "\n".join(seg).replace("借券賣出", "")
    return sorted(w for w in WORDS if w in s)


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    t = next(i for i, l in enumerate(rl) if l.startswith("python3 tests/test_iter67.py"))
    r = next(i for i, l in enumerate(rl) if l.startswith("- 第 67 輪前端小項："))
    i = next(i for i, l in enumerate(il) if l.startswith("- 第 67 輪（"))
    return (rl[t + 1] == README_T and rl[r + 1] == README_R and rl.count(README_T) == rl.count(README_R) == 1
            and il[i + 1].startswith(ITER_H) and sum(l.startswith("- 第 68 輪") for l in il) == 1)


def test_files_words_docs():
    assert check_files()
    assert check_words() == []
    assert check_docs()


# ─── 實際資料（site/data，只印不斷言，驗收 30）──────────────────────────────
def _latest():
    f = ROOT / "site" / "data" / "latest.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def test_data():
    L = _latest()
    if not L:
        print("  （沒有 site/data/latest.json，略過）")
        return
    nm = (L.get("futures") or {}).get("name")
    print(f"  latest.date = {L.get('date')}；期貨卡標題 futures.name = {nm}（{'對到 basis' if nm in H2 else '對不到，期貨卡不出現連結'}）；"
          f"即將除權息 nx {len(L.get('nx') or [])} 筆")


# ─── 反證：原始碼改壞，對應的檢查要失敗 ─────────────────────────────────
def test_contrast():
    w0, w1 = sorted(WORDS)[0], sorted(WORDS)[-1]
    rows = [
        ("標題改一個字", check_map, "app", [("股權分散: 'big'", "股權分佈: 'big'")]),
        ("代號打錯", check_map, "app", [("'m+': 'margin'", "'m+': 'margn'")]),
        ("用組代號", check_map, "app", [("類股指數: 'sx'", "類股指數: 'flow'")]),
        ("RANK_HELP 多不存在的排行", check_map, "app", [("tv: 'tv' };", "tv: 'tv', zz: 'inst' };")]),
        ("RANK_HELP 的 tv 給錯名詞", check_src, "app", [("lp: 'sbl', tv: 'tv' };", "lp: 'sbl', tv: 'inst' };")]),
        ("SCR_HELP 漏 roe", check_map, "app", [("roe: 'roe', ", "")]),
        ("小卡開頭不在原始碼", check_map, "app", [("['每單位淨值', 'pm']", "['每單位淨値', 'pm']")]),
        ("拿掉 #/help 判斷", check_dom, "app", [("if (location.hash.startsWith('#/help')) return;", "if (0) return;")]),
        ("拿掉 data-hl", check_dom, "app", [("    h.dataset.hl = 1;\n", "")]),
        ("h2 改用 startsWith", check_dom, "app", [("HELP_H2[t]", "Object.entries(HELP_H2).find(([k]) => t.startsWith(k))?.[1]")]),
        ("小卡改用全文相同", check_dom, "app", [("t.startsWith(p))", "t === p)")]),
        ("沒有 trim", check_dom, "app", [("h.textContent.trim()", "h.textContent")]),
        ("插到 .sp 之後", check_dom, "app", [("'beforebegin', helpA(id)", "'afterend', helpA(id)")]),
        ("小卡沒有全形空白", check_dom, "app", [("'beforeend', '　' + helpA(id)", "'beforeend', helpA(id)")]),
        ("subtree 拿掉", check_src, "app", [("{ childList: true, subtree: true }", "{ childList: true }")]),
        ("helpA 拿掉 nw", check_dom, "app", [('"muted small nw" href', '"muted small" href')]),
        ("helpA 改文字", check_rank, "app", [("名詞說明 →</a>`;", "名詞 →</a>`;")]),
        ("排行連結不分 tv", check_rank, "app", [("${RANK_HELP[by] ? helpA(RANK_HELP[by]) : ''}", "${helpA(RANK_HELP[by] || 'inst')}")]),
        ("選股不去重", check_scr, "app", [("[...new Set(conds.map(c => SCR_HELP[c.id]).filter(Boolean))]", "conds.map(c => SCR_HELP[c.id]).filter(Boolean)")]),
        ("沒名詞仍輸出空行", check_scr, "app", [("${(u => u.length ?", "${(u => true ?")]),
        ("分隔用「、」", check_scr, "app", [(".join('　')}</div>` : '')", ".join('、')}</div>` : '')")]),
        ("顏色不是 --blue", check_scr, "app", [('href="#/help/${i}" style="color:var(--blue)"', 'href="#/help/${i}" style="color:var(--green)"')]),
        ("選股依代號排序", check_scr, "app", [(".filter(Boolean))])}", ".filter(Boolean))].sort())}")]),
        ("同一行多改一字", lambda app: check_old(app, True), "app", [("aria-label=\"成交額門檻\"", "aria-label=\"成交額門檻 \"")]),
        ("node 14 不支援語法", check_src, "app", [("HELP_L.find(([p]) => t.startsWith(p))?.[1]", "HELP_L.find(([p]) => t.startsWith(p))?.at(1)")]),
        ("?v= 沒更新", check_files, "html", [(f"app.js?v={SHA(APP)}", f"app.js?v={OLD}")]),
        ("stock.js 被改", check_same, "src", [("function", "function ")]),
        ("註解有詞表詞", check_words, "app", [("// 第 68 輪 F68-1：排行對應的名詞", "// 第 68 輪 F68-1：排行對應的名詞" + w0)]),
        ("README 說明有詞表詞", check_words, "readme", [(README_R, README_R.replace("不改匯出", "不改匯出，" + w1))]),
        ("README 測試指令缺", check_docs, "readme", [(README_T + "\n", "")]),
        ("README 說明行缺", check_docs, "readme", [(README_R + "\n", "")]),
        ("第 68 輪行缺", check_docs, "it", [(ITER_H, "- 第 6８ 輪")]),
    ]
    bad = []
    for name, fn, k, pairs in rows:
        if k == "src":
            src = {n: SRC(f"site/{n}") for n in KEEP_V}
            src["stock.js"] = _mut(src["stock.js"], *pairs[0])
            r = fn(src)
        else:
            src = {"app": APP, "html": HTML, "readme": README, "it": ITER}[k]
            for a, b in pairs:
                src = _mut(src, a, b)
            r = fn(src) if fn.__name__ == "<lambda>" else fn(**{k: src})
        if r is True or r == []:
            bad.append(name)
    assert not bad, bad
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("OK", name)
