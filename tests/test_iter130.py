"""第 130 輪測試（不連網、不連資料庫）：股利與殖利率用同一個每股單位（R630～R635）。
loadStock 換算一次，除權息試算、股利卡、比較頁用同一份；在 node 執行網站函式，實際資料只讀 site/data。執行：python3 tests/test_iter130.py"""
import json
import re
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter28 as T28  # noqa: E402
import test_iter61 as T61  # noqa: E402

_grab, _node = T28._grab, T28._node
SRC = {f: (ROOT / "site" / f"{f}.js").read_text(encoding="utf-8") for f in ("app", "stock", "tools", "compare")}
README = (ROOT / "README.md").read_text(encoding="utf-8")
DATA = ROOT / "site/data"
R6 = lambda x: float(x.quantize(Decimal("0.000001"), ROUND_HALF_UP))


def run(src, body):
    s = {**SRC, **src}
    js = "\n".join([T28.HELPERS, *(_grab(s[f], n) for f, ns in (("app", ("noteHTML", "loadStock")), ("stock", ("EV_LABEL", "dfmt", "ETF_DIV_FULL", "divHTML", "dvYear", "dvSumHTML")),
                    ("compare", ("cmpDiv",))) for n in ns), "const window = {};", s["tools"]])
    try:
        return _node("const App = { stockCache: {}, latest: { date: '2026-12-23', stocks: { S: 1 }, etfs: { rows: {} } } }; let FILE; const getJSON = async () => FILE;\n" + js +
                     "\nconst load = async x => { FILE = x; App.stockCache = {}; return loadStock('S'); };\n(async () => {" + body + "})().catch(e => console.log(JSON.stringify('ERR ' + e)));")
    except Exception:  # noqa: BLE001 反證讓程式丟例外
        return "ERR"


def dv(d, c=None, t="息", **k):
    return {"d": d, "t": t, **({} if c is None else {"c": c}), "p": 100, **k}


# 變更：2026-03-10 1 變 2（官方）、2026-08-10 1 變 10（推測）；ETF 的 m 只供核對，不可再除一次
UNIT = {"dv": [dv("2026-03-09", 20, m=20), dv("2026-03-10", 20), dv("2026-03-11", 20), dv("2026-08-09", 1.71), dv("2026-08-10", 1.71), dv("2026-08-11", 1.71), dv("2026-01-05", None, "權息", a=4)],
        "dvy": {"k": [["2026-03-10", 2, 0], ["2026-08-10", 10, 1]]}}


def check_unit(**src):
    """R630：變更日之前才換算，當天與之後不換；多次變更累乘；同一份讀兩次也只換一次；沒有 k 的不動。"""
    o = run(src, f"""const x = await load({json.dumps(UNIT)}), a = x.dv.map(r => [r.c ?? null, r.a ?? null, r.o ?? null]);
  await load(x); const b = x.dv.map(r => [r.c ?? null, r.a ?? null, r.o ?? null]);
  FILE = {json.dumps(UNIT)}; App.stockCache = {{}}; const two = await Promise.all([loadStock('S'), loadStock('S')]);
  const n = {{ dv: [{{ d: '2026-03-09', t: '息', c: 20.123456789 }}], prices: {{}} }}, s = JSON.stringify(n);
  console.log(JSON.stringify([a, b, two[0].dv[0].c, JSON.stringify(await load(n)) === s, JSON.stringify(await load({{ epf: [] }}))]));""")
    want = [[1, None, 20], [2, None, 20], [2, None, 20], [0.171, None, 1.71], [1.71, None, None], [1.71, None, None], [None, 0.2, 4]]
    return o is None or o == [want, want, 1, True, '{"epf":[]}']


def check_mark(**src):
    """R631、R633：sp 只有分割、面額變更；註記條件同選股頁的 dyk（10%、365 天）。"""
    ev = [("2026-05-01", "面", 100, 10), ("2026-05-01", "調", 100, 50), ("2026-05-01", "調", 100, 160), ("2026-05-01", "調", 100, 75), ("2026-05-01", "權", 100, 30)]
    cs = [ev[:1], [("2026-05-01", "權", 100, 95, "s")], [("2026-05-01", "權息", 100, 95, "sc")], [("2026-05-01", "權", 100, 95, "c")], [("2026-05-01", "減", 100, 110)], [("2026-05-01", "減", 100, 109)],
          [("2025-12-23", "減", 100, 150)], [("2025-12-22", "減", 100, 150)], [("2026-05-01", "息", 100, 80)], []]
    E = lambda L: {"ev": [{"d": e[0], "t": e[1], "p": e[2], "r": e[3], **({"k": e[4]} if len(e) > 4 else {})} for e in L]}
    o = run(src, f"const r = []; for (const x of {json.dumps([E(ev), *map(E, cs)], ensure_ascii=False)}) r.push(await load(x)); console.log(JSON.stringify([r[0].ev.map(e => e.sp), r.slice(1).map(x => x.dyk || '')]));")
    return o is None or o == [[True, True, False, False, False], ["股本變動", "含配股", "含配股", "", "股本變動", "", "股本變動", "", "", ""]]


def stock(ev=(), nx=None, k=True, m="TPEx"):
    return {"market": m, "prices": {"d": ["2025-10-30", "2026-12-23"], "c": [600, 60.2]}, "dv": [dv("2026-07-16", 25.5, p=677.0, f="2026-07-28", n=9)], "dvy": {"k": [["2026-08-10", 10, 1]]} if k else {},
            "ev": [{"d": "2026-07-16", "t": "息", "p": 677, "r": 651.5}, {"d": "2026-08-10", "t": "調", "p": 720, "r": 72}, *ev], **({"nx": [nx]} if nx else {})}


def check_pages(**src):
    """R631、R632、R634：試算帶入、提示、填息表、近一年合計、比較頁用同一個數字；另有配股、減資時仍不計算；預告照舊帶入。"""
    big = {"d": "2026-09-02", "t": "權息", "k": "s", "p": 100, "r": 40}
    o = run(src, f"""const out = {{}}, C = {{ a: {json.dumps(stock(), ensure_ascii=False)}, b: {json.dumps(stock([big]), ensure_ascii=False)}, n: {json.dumps(stock(nx={"d": "2027-01-05", "t": "息", "c": 3}), ensure_ascii=False)}, o: {json.dumps(stock(k=False), ensure_ascii=False)} }};
  for (const k in C) {{ const x = await load(C[k]), [t, h] = tlDvLoad(x, false), v = cmpDiv('S', x, App.latest); out[k] = [t.c, t.y1, h, dvSumHTML(x.dv, x.ev, 60.2), v.r && +v.r.toFixed(2), v.s, divHTML(x.dv, 'TPEx', x.prices)]; }}
  out.e = [divHTML((await load(C.a)).dv, 'TWSE', C.a.prices, true), tlDvLoad(C.a, true)[1][1]]; console.log(JSON.stringify(out));""")
    if o is None:
        return True
    if isinstance(o, str):
        return False
    a, b, n = o["a"], o["b"], o["n"]
    note = "面額變更前的股利已換成目前的每股：2026/07/16 原金額 25.5 元 → 2.55 元；持有股數與成本也請填變更後的"
    return (a[:2] == ["2.55", "2.55"] and note in a[2] and any("這是變更前的價格，沒有換算" in h and "可對照" not in h for h in a[2])
            and "合計 <b>2.55</b> 元（1 次，已換成目前的每股），以收盤計算 4.24%" in a[3] and a[4:6] == [4.24, ""]
            and ' title="換算前的原金額 25.5 元">2.55</td>' in a[6] and "677<span>變更前</span>" in a[6].replace(".00", "") and "原金額：2026/07/16 25.5 元；標「變更前」" in a[6]
            and "不計算比率" in b[3] and b[4:6] == [None, "股本變動"]
            and n[:2] == ["3", "2.55"] and note in n[2]
            and o["o"][0] == "25.5" and "換算" not in o["o"][6] and "換成" not in "".join(o["o"][2]) + o["o"][3]
            and "分割、合併前的配息已換成目前的單位，原金額：2026/07/16 25.5 元" in o["e"][0] and o["e"][1].startswith("分割、合併前的配息"))


def check_real(**src):
    """全市場：註記和 screen.json 的 dyk 相同；每筆股利等於 Decimal 重算；沒有變更的檔案內容不變。回傳換算的筆數。"""
    S = json.loads((DATA / "screen.json").read_text())
    o = run(src, f"""const fs = require('fs'), D = {json.dumps(str(DATA))}, S = JSON.parse(fs.readFileSync(D + '/screen.json')), out = {{ dyk: [], ch: [], same: 0 }}; App.latest.date = S.d;
  for (const dir of ['stocks', 'etfp']) for (const f of fs.readdirSync(D + '/' + dir)) {{ const s = fs.readFileSync(D + '/' + dir + '/' + f, 'utf8'), raw = JSON.parse(s), x = await load(JSON.parse(s)), i = S.codes.indexOf(f.slice(0, -5));
    if (i >= 0 && dir === 'stocks') out.dyk.push([S.dyk[i], x.dyk || '']);
    x.dv?.forEach((r, j) => {{ if (r.o != null) out.ch.push([raw.dv[j], raw.dvy.k, r.c]); else if (JSON.stringify(r) === JSON.stringify(raw.dv[j])) out.same++; else out.ch.push(null); }}); }}
  console.log(JSON.stringify(out));""")
    if o is None:
        return -1
    if isinstance(o, str) or None in o["ch"] or len(o["dyk"]) != len(S["codes"]) or any({2: "股本變動", 1: "含配股", None: ""}[a] != b for a, b in o["dyk"]):
        return 0
    for r, k, c in o["ch"]:
        m = Decimal(1)
        for d, n, _ in k:
            m *= Decimal(str(n)) if date.fromisoformat(r["d"]) < date.fromisoformat(d) else 1
        if m == 1 or c != R6(Decimal(str(r["c"])) / m) or r.get("m", m) != m:
            return 0
    return len(o["ch"]) or -1


def check_wire(**src):
    s = {**SRC, **src}
    return (s["stock"].count("fundSub(fund.dy) + (fund.dy > 0 && data.dyk ? '<br>' + data.dyk : '')], ['法人5日'") == 1 and s["stock"].count("subs(fundSub(fund.dy), fund.dy > 0 && data.dyk ? data.dyk : valSub('dy', fund.dy))") == 1
            and "dyk: d.dyk, ex" in s["tools"] and "${I.dy > 0 && I.dyk ? `（${I.dyk}）` : ''}</div>" in s["tools"])


def test_unit():
    assert check_unit() and check_mark()


def test_pages():
    assert check_pages() and check_wire()


def test_real():
    n = check_real()
    assert n
    print(f"  實際資料換算 {n} 筆" if n > 0 else "  （沒有可換算的實際資料）")


def test_contrast():
    rows = [("變更當天也換算", check_unit, "app", "r.d < k[0] ?", "r.d <= k[0] ?"), ("前一天不換算", check_unit, "app", "r.d < k[0] ?", "r.d < '2026-03-09' ?"), ("只用一次變更", check_unit, "app", "a * k[1] : a", "k[1] : a"), ("用乘的", check_unit, "app", "v / n * 1e6", "v * n * 1e6"),
            ("重讀又換一次", check_unit, "app", "n !== 1 && r.o == null", "n !== 1"), ("ETF 除兩次", check_unit, "app", "a * k[1] : a, 1)", "a * k[1] : a, r.m || 1)"), ("權值＋息值沒換", check_unit, "app", "if (r.a != null) r.a = u(r.a);", ""),
            ("配股算分割", check_mark, "app", "e.t === '面' || e.t === '調'", "e.t === '面' || e.t === '權' || e.t === '調'"), ("減資算分割", check_mark, "app", "e.r / e.p < 0.7", "Math.abs(e.r / e.p - 1) > 0.3"), ("小幅調整算分割", check_mark, "app", "e.r / e.p < 0.7", "e.r / e.p < 0.8"),
            ("10% 改大於", check_mark, "app", ">= 0.1 * e.p", "> 0.1 * e.p"), ("第 365 天不算", check_mark, "app", "<= 365 * 864e5);\n  x.dyk", "< 365 * 864e5);\n  x.dyk"), ("sc 不算配股", check_mark, "app", "e.k === 's' || e.k === 'sc'", "e.k === 's'"), ("除息也算", check_mark, "app", "e.t !== '息' && t - Date", "t - Date"),
            ("比較頁仍不計算", check_pages, "compare", " && !e.sp", ""), ("股利卡仍不計算", check_pages, "stock", " && !e.sp", ""), ("配股也計算", check_pages, "stock", "const chg = (ev", "const chg = false && (ev"), ("合計沒寫已換算", check_pages, "stock", "'，已換成目前的每股'", "''"),
            ("前收沒註明", check_pages, "stock", "'<span>變更前</span>'", "''"), ("看不到原金額", check_pages, "stock", "${r.o != null ? ` title=\"換算前的原金額 ${dfmt(r.o, 6)} 元\"` : ''}", ""), ("說明沒接上", check_pages, "stock", "const full = unit + (", "const full = ("),
            ("試算仍寫可對照", check_pages, "tools", "x.o != null ? '這是變更前", "false ? '這是變更前"), ("試算沒有原金額", check_pages, "tools", "  if (od) h.push(", "  if (false) h.push("), ("真資料的註記不同", check_real, "app", ">= 0.1 * e.p", ">= 0.2 * e.p"),
            ("頁首沒有註記", check_wire, "stock", "fundSub(fund.dy) + (fund.dy > 0 && data.dyk ? '<br>' + data.dyk : '')", "fundSub(fund.dy)"), ("複利沒有註記", check_wire, "tools", "dyk: d.dyk, ex", "ex")]
    for name, f, k, a, b in rows:
        assert SRC[k].count(a) == 1, (name, SRC[k].count(a))
        assert _node("console.log(1)") is None or not f(**{k: SRC[k].replace(a, b)}), name
    print(f"  反證 {len(rows)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter130.py ") == 1 and README.count("- 第 130 輪股利單位：") == 1
    s = "\n".join([*(ln for ln in README.splitlines() if "第 130 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/130").glob("0[23]*.md"))])
    assert not [w for w in T61.WORDS if w in s], [w for w in T61.WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter130 全部通過")
