"""第 126 輪測試（不連網、不連資料庫）：月營收表固定列最近 12 個月（R600～R602）、營收月份跨年的寫法（R603）。
renderRevenueYoY、mon、hlTag 等取原始碼在 node 執行；金額與百分比印原值，和資料逐格比對。執行：python3 tests/test_iter126.py"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter32 as T32

STK, APP, README = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/stock.js", "site/app.js", "README.md"))
_grab = T32._grab
NODE = shutil.which("node")


def _node(js, data=None):
    p = subprocess.run([NODE, "-e", js], input=json.dumps(data), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else None


def add(rows, n):
    """模擬之後 n 個月的營收：去年同月的 1.1 倍（沒有去年同月用上個月），只留最近 36 筆，和匯出相同。"""
    rows = [list(r) for r in rows]
    for _ in range(n):
        y, m = divmod(rows[-1][0] * 12 + rows[-1][1], 12)
        m += 1
        by = {(r[0], r[1]): r[2] for r in rows}
        p, q = by.get((y - 1, m)), rows[-1][2]
        v = round((q if p is None else p) * 1.1)
        g = lambda b: round((v - b) / abs(b) * 100, 2) + 0.0 if b else None      # + 0.0：不留 -0.0
        rows.append([y, m, v, g(q), g(p), None, 0])
    return rows[-36:]


def render(D, stk=STK):
    """{代號: rows} → {代號: HTML}；沒有 Plotly，函式在畫圖前結束。"""
    return _node("\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "noteHTML")) + "\n" + _grab(stk, "renderRevenueYoY") + r"""
const window = {}, box = { '#revBox': {}, '#revC': {} }, $ = k => box[k], D = JSON.parse(require('fs').readFileSync(0, 'utf8')), O = {};
const amt = v => v == null ? '--' : String(v), pc = v => `<td class="num">${v == null ? '--' : v}</td>`;
for (const k in D) { renderRevenueYoY(D[k], amt, pc); O[k] = box['#revBox'].innerHTML; }
process.stdout.write(JSON.stringify(O));""", D)


def charts(D, stk=STK):
    """{代號: rows} → {代號: [[圖例, 12 個月的值], …]}：傳給 Plotly 的資料（R602：圖是最新年度對照去年 1～12 月）。"""
    return _node("\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "noteHTML")) + "\n" + _grab(stk, "renderRevenueYoY") + r"""
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), O = {}, $ = () => ({ addEventListener() {} }), css = () => '', amt = String, pc = v => `<td>${v}</td>`; let k;
const Plotly = { newPlot: (_, d) => { O[k] = d.map(t => [t.name, t.y]); } }, window = { Plotly };
for (k in D) renderRevenueYoY(D[k], amt, pc);
process.stdout.write(JSON.stringify(O));""", D)


def want_chart(rows):
    by, Y = {(r[0], r[1]): r[2] / 1e5 for r in rows}, rows[-1][0]
    return [[str(y), [by.get((y, m)) for m in range(1, 13)]] for y in (Y - 1, Y)]


def table(h):
    return [[re.sub("<.*?>", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"<tr[^>]*>(<td.*?)</tr>", h)]


def want(rows):
    """R600～R602 的獨立寫法（日期用 年 × 12 + 月 − 1）。"""
    by = {r[0] * 12 + r[1] - 1: r for r in rows}
    end, first = max(by), min(by)
    s = lambda v: "--" if v is None else str(int(v) if v == int(v) else v)      # 和 JS 的寫法相同：10.0 → 10
    out = []
    for k in range(end, max(end - 12, first - 1), -1):
        c, p = by.get(k), by.get(k - 12)
        g = c[4] if c else None
        off = g is not None and p and p[2] and abs(g - (c[2] - p[2]) / abs(p[2]) * 100) >= 5
        mom = s(c[3] if c else None)
        sign = "--" if mom == "--" else f"{'+' if c[3] > 0 else ''}{c[3]:,.2f}%"
        out.append([f"{k // 12}/{k % 12 + 1:02}", s(c and c[2]), s(p and p[2]), mom, s(g) + ("官方" if off else "") + "月增 " + sign])
    Y, M = end // 12, end % 12 + 1
    both = [k for k in range(Y * 12, end + 1) if k in by and k - 12 in by]
    sc, sp, re_ = sum(by[k][2] for k in both), 0, False
    for c, p in ((by[k], by[k - 12]) for k in both):                 # 第 158 輪：公司重編的月份用官方年增反推；不能反推就沒有累計年增
        x = p[2]
        if c[4] is not None and x and abs(c[4] - (c[2] - x) / abs(x) * 100) >= 5:
            re_, x = True, c[2] / (1 + c[4] / 100) if c[2] > 0 and -99 < c[4] <= 100 else None
        sp = None if None in (sp, x) else sp + x
    if len(by[end]) > 7:                                                # 第 168 輪：最新月份有官方累計就用官方值
        (sc, sp), re_, both = by[end][7:], False, range(M)
    rng = ("1 月" if M == 1 else f"1～{M} 月") if len(both) == M else f"{len(both)} 個同期月份"
    return out, [f"{Y} 年累計" + (rng if both else ""), str(sc) if both else "--", ("--" if sp is None else s(sp) + ("反推" if re_ else "")) if both else "--", ""], (sc / sp - 1) * 100 if sp and sp > 0 else None


def bad(D, stk=STK):
    """和規則不同的代號；浮點數剛好在 5 個百分點邊界的「官方」不比。"""
    O, no = render(D, stk), []
    if O is None:
        return list(D)
    for k, rows in D.items():
        t = table(O[k])
        body, tot, cy = want(rows)
        fix = lambda L: [[*r[:4], r[4].replace("官方", "")] for r in L] if k in EDGE else L
        ok = fix(t[:-1]) == fix(body) and t[-1][:4] == tot and (t[-1][4] == "--" if cy is None else abs(float(t[-1][4]) - cy) < 1e-6)
        y = rows[-1][0]
        ok = ok and "<th>年月</th><th>營收（億）</th><th>去年同期（億）</th><th class=\"rv-c\">月增</th><th>年增</th>" in O[k] and f"表格列最近 {len(body)} 個月{'（先列 6 個月）' if len(body) > 6 else ''}，各和去年同月比，最後一列是 {y} 年的累計。" in O[k]
        ok = ok and ("標「官方」的年增是" in O[k]) == any("官方" in r[4] for r in t[:-1])
        if not ok:
            no.append(k)
    return no


EDGE = set()
FULL = [[y, m, 100000 * m + (y - 2023) * 7000, 1.5, 3.25, None, 0] for y in (2024, 2025, 2026) for m in range(1, 13)][:35]      # 2024/01～2026/11
CASES = {"平常": FULL, "12 月": add(FULL, 1), "1 月": add(FULL, 2), "2 月": add(FULL, 3), "3 月": add(FULL, 4), "4 月": add(FULL, 5),
         "新上市": add(FULL[-3:], 3), "剛滿一年": add(FULL[-9:], 5), "只有一筆": FULL[-1:], "缺月": add(FULL[:-4] + FULL[-3:], 3), "缺去年": add(FULL[:12] + FULL[14:], 3),
         "負與 0": add([[*r[:2], (-5000 if r[1] == 12 else 0 if r[1] == 2 else r[2]), *r[3:]] for r in FULL], 4),
         "去年累計負": [[y, m, -v if y == 2026 else v, None, 9.0, None, 0] for y, m, v in ((2026, 1, 500), (2026, 12, 800), (2027, 1, 900))],
         "官方在去年": [[*r[:4], 40.0, *r[5:]] if r[:2] == [2026, 6] else r for r in add([[*r[:4], round(7000 / (r[2] - 7000) * 100, 2), *r[5:]] for r in FULL], 4)]}


def test_cases():
    assert bad(CASES) == []
    O = {k: [r[0] for r in table(h)] for k, h in render(CASES).items()}
    assert O["2 月"] == ["2027/02", "2027/01"] + [f"2026/{m:02}" for m in range(12, 2, -1)] + ["2027 年累計1～2 月"], O["2 月"]
    assert O["新上市"] == ["2027/02", "2027/01", "2026/12", "2026/11", "2026/10", "2026/09", "2027 年累計"] and O["只有一筆"] == ["2026/11", "2026 年累計"]
    assert all(len(O[k]) == 13 for k in ("平常", "12 月", "1 月", "2 月", "3 月", "4 月", "缺月", "缺去年"))


def test_chart():
    assert charts(CASES) == {k: want_chart(r) for k, r in CASES.items()}
    assert charts(CASES, STK.replace("by.get(y * 12 + i + 1)", "by.get(y * 12 + i)")) != charts(CASES)


def test_data():
    """全部有月營收的公司：現在的資料，與模擬到 2027/2 的資料。"""
    D = {p.stem: r for p in sorted((ROOT / "site/data/stocks").glob("*.json")) if (r := json.loads(p.read_text(encoding="utf-8")).get("revenue"))}
    if not D:
        print("  （沒有 site/data，略過）")
        return
    last = max(r[-1][:2] for r in D.values())
    for n in (0, (2027 - last[0]) * 12 + 2 - last[1]):
        X = {k: add(r, max(n, 0)) if r[-1][:2] == last else r for k, r in D.items()}
        EDGE.clear()
        EDGE.update(k for k, r in X.items() for by in [{(a[0], a[1]): a[2] for a in r}] for a in r
                    if a[4] is not None and by.get((a[0] - 1, a[1])) and abs(abs(a[4] - (a[2] - by[a[0] - 1, a[1]]) / abs(by[a[0] - 1, a[1]]) * 100) - 5) < 1e-6)
        assert bad(X) == [], bad(X)[:10]
        print(f"  {max(r[-1][:2] for r in X.values())}：{len(X):,} 檔相符")
    EDGE.clear()


# ─── R603：營收月份跨年的寫法 ─────────────────────────────────────────────
def months(app=APP):
    return _node("\n".join(_grab(app, n) for n in T32.NAMES if n != "revNote") + "\n" + _grab(app, "revNote") + T32.HARNESS + r"""
const o = [];
for (const [d, a, b] of [['2026-12-23', 202611, 202610], ['2027-01-06', 202611, 202610], ['2027-01-12', 202612, 202611], ['2027-02-12', 202701, 202612]]) {
  App.screen = { d, rmd: { [a]: 9, [b]: 1 }, rows: { 2330: { ry: 5, rb: 99999, rm: b }, 2317: { ry: 6, rb: 99999, rm: a } } }; App.rows = null;
  const L = Object.entries(App.latest.stocks).filter(([c]) => App.screen.rows[c]).map(([c, s]) => screenRow(c, s, App.screen));
  globalThis.screenRows = () => L;
  const t = screenTable(L, ['ry'], {});
  o.push([t.match(/營收年增（[^）]*）/)[0], t.match(/<span class="sub2">（[^）]*）/)[0].slice(19), mon(String(a)), revNote(() => true, 0).match(/早於 [^，]*/)[0]]); }
o.push([['2026-12-10', 202611], ['2027-01-08', 202612], ['2027-02-10', 202701]].map(([d, x]) => hlTag(['rv', d, x]).replace(/<[^>]*>/g, '')));
console.log(JSON.stringify(o));""")


WANT = [["營收年增（11 月）", "（10月）", "11 月", "早於 11 月"], ["營收年增（2026/11）", "（2026/10）", "2026/11", "早於 2026/11"],
        ["營收年增（2026/12）", "（2026/11）", "2026/12", "早於 2026/12"], ["營收年增（1 月）", "（2026/12）", "1 月", "早於 1 月"],
        ["11 月營收創新高 12/10", "2026/12 營收創新高 01/08", "1 月營收創新高 02/10"]]


def check_months(app=APP):
    return (months(app) == WANT and app.count("營收年增（${mon(M)}）") == 2 and "const mon = k => k.slice" not in app
            and "`${mon(k)} ${fmt(n)} 檔`" in app and "Number(M.slice(4))" not in app)


def test_months():
    assert check_months(), months()


def test_contrast():
    rows = [("只列當年", "Array.from({ length: 12 }, (_, i) => M - i)", "Array.from({ length: M }, (_, i) => M - i)"), ("列 11 個月", "Array.from({ length: 12 }, (_, i) => M - i)", "Array.from({ length: 11 }, (_, i) => M - i)"),
            ("上市前也列", ">= rows[0][0] * 12 + rows[0][1])", ">= 0)"), ("年份沒換", "${m > 0 ? Y : Y - 1}/", "${Y}/"), ("月份沒換", "m > 0 ? m : m + 12", "m"), ("12 月寫錯年", "${m > 0 ? Y : Y - 1}/", "${m >= 0 ? Y : Y - 1}/"),
            ("鍵不連續", "r[0] * 12 + r[1], r]", "r[0] * 100 + r[1], r]"), ("去年對錯月", "by.get((Y - 1) * 12 + m)", "by.get((Y - 1) * 12 + m - 1)"), ("累計算 12 列", "const both = months.filter", "const both = list.filter"),
            ("累計沒有年", "<b>${Y} 年累計</b>", "<b>累計</b>"), ("累計沒有範圍", '`<span class="sub2">${rng}</span>`', "''"), ("說明只看當年", "list.some(off)", "both.some(off)"), ("欄名寫年份", "<th>去年同期（億）</th>", "<th>${Y - 1}（億）</th>")]
    for name, a, b in rows:
        assert STK.count(a) == 1, (name, STK.count(a))
        assert bad(CASES, STK.replace(a, b)), name
    app = [("一律不寫年", "String(k).slice(0, 4) === App.screen.d.slice(0, 4) ?", "true ?"), ("一律寫年", "String(k).slice(0, 4) === App.screen.d.slice(0, 4) ?", "false ?"), ("年月後多一個月字", "/${String(k).slice(4)}`;", "/${String(k).slice(4)} 月`;"),
           ("舊月份不寫年", "`（${mon(x.rm).replace(' ', '')}）`", "`（${x.rm % 100}月）`"), ("排行下方不寫年", "早於 ${mon(M)}，", "早於 ${M % 100} 月，"), ("標籤不寫年", "String(x).slice(0, 4) === d.slice(0, 4) ?", "true ?")]
    for name, a, b in app:
        assert APP.count(a) == 1, (name, APP.count(a))
        assert not check_months(APP.replace(a, b)), name
    print(f"  反證 {len(rows) + len(app)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter126.py ") == 1 and README.count("- 第 126 輪月營收跨年：") == 1


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            if NODE is None and n != "test_docs":
                print("  （沒有 node，略過）", n)
                continue
            print("==", n)
            f()
    print("OK")
