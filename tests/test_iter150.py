"""
第 150 輪測試：C148-4 選股「持股超過 1,000 張比率 4 週增加」；C148-5 選股標出和上次比新進的；C148-6 處置最後一天。
離線：python3 tests/test_iter150.py（node 不存在時畫面部分略過；重新匯出後多核對實際資料）
"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
import test_iter28 as T28  # noqa: E402
import test_iter61 as T61  # noqa: E402
from twstock import export  # noqa: E402

_grab, _node = T28._grab, T28._node
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, TLS, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/tools.js", "site/index.html", "README.md"))


def _mut(src, a, b):
    assert src.count(a) == 1, (src.count(a), a)
    return src.replace(a, b)


def _fn(src, name):
    ns = dict(vars(export))
    ns["SH_ADJ"] = float(re.search(r"^SH_ADJ = (\S+)", src, re.M).group(1))
    exec(re.search(rf"^def {name}\(.*?(?=^\S)", src, re.S | re.M).group(0), ns)
    return ns[name]


# ─── C148-4 匯出 ───────────────────────────────────────────
def check_week(src=EXP):
    """R816：照日期找 4 週前（前後 3 天內），中間缺週不影響；那一週沒收到、不滿 5 週 → None。"""
    f, w = _fn(src, "week4"), lambda *n: {"A": {"d": [str(date(2026, 12, 18) - timedelta(days=i)) for i in sorted(n, reverse=True)]}, "B": {"d": ["2026-12-18"]}}
    return ([f(w(*n), "2026-12-18") for n in ((0, 7, 14, 21, 28), (0, 28), (0, 27, 35), (0, 31), (0, 7, 14, 21), (0, 21, 35), (0, 24), (0, 32))]
            == ["2026-11-20", "2026-11-20", "2026-11-21", "2026-11-17", None, None, None, None] and f(w(0, 26), "2027-01-08") is None and f({"A": {"d": ["2026-12-31"]}}, "2027-01-29") == "2026-12-31")


def check_diff(src=EXP):
    """R817：同個股頁的 4 週；缺任一週、集保庫存合計差 3% 以上 → None，不當成 0。"""
    f, a, b = _fn(src, "share_d4"), "2026-11-20", "2026-12-18"
    s = {"d": [a, "2026-12-11", b], "k": [31.33, 33, 35.64]}
    return ([f(s, a, b, 1000, t) for t in (1000, 1029, 1030, 971, 970, 10000)] == [4.31, 4.31, None, 4.31, None, None]
            and f(s, None, b, None, 1000) is None and f(None, a, b, None, None) is None and f({"d": [a, "2026-12-11"], "k": [1, 2]}, a, b, 9, 9) is None
            and f({"d": [b], "k": [2]}, a, b, None, 9) is None and f({"d": [a, b], "k": [50, 50]}, a, b, 9, 9) == 0)


def check_wire(src=EXP):
    return ("kh4" in re.search(r"^SCREEN_KEYS = \((.*?)\)  ", src, re.S | re.M).group(1) and '"kh4": share_d4(sh_stock.get(code), sh_d4, sh_d, sh_tot.get((code, sh_d4)), sh_tot.get((code, sh_d))),' in src
            and '**({"shd4": sh_d4} if sh_d4 else {})' in src and "sh_tot = {(r[0], str(r[2])): r[18] for r in sh_rows}" in src and "s_total, n1, n12, n13, n14, n15, n_total" in src)


# ─── C148-4、5 畫面 ─────────────────────────────────────────
def check_cond(app=APP):
    """R818、R819：0 以下、空白、舊 screen.json 沒有這欄都不符合；名稱寫出級距；連到名詞；網址讀寫。"""
    ln = re.search(r"^  \{ id: 'kh4',.*?\},", app, re.S | re.M).group(0)
    js = T28.HELPERS + "\n".join(_grab(app, n) for n in ("isNum", "scrGe", "scrParse", "scrQuery")) + f"""
const SCREEN_CONDS = [{ln}], c = SCREEN_CONDS[0], st = scrParse('kh4=0.5&o=kh4&od=a');
console.log(JSON.stringify([[0.5, 0.49, -3, null, undefined].map(k => c.f({{ kh4: k }}, st.kh4)), scrQuery(st), c.label, c.cols, c.def, c.opts]));"""
    o = _node(js)
    return ("kh4: 'big'" in app and "kh4: ['千張4週增減', x => x.kh4, v => sgn(v) + '點']," in app and "${S.shd4 ? `${md(S.shd)} 和 ${md(S.shd4)} 比` : '本站沒有 4 週前那一週的資料，這次沒有股票符合'}" in app
            and (o is None or o == [[True, False, False, False, False], "kh4=0.5&o=kh4&od=a", "持股超過 1,000 張比率 4 週增加 ≥ {v} 百分點", ["kh", "kh4"], 1, [0.5, 1, 2]]))


def check_seen(app=APP):
    """R820～R823：同一資料日重看、資料日前進、跳天、倒退、壞掉、不能用、20 組上限。"""
    js = """
let box = {}, off = false;
const localStore = (k, f, v) => { if (off) return f; if (v === undefined) return box[k] ?? f; box[k] = v; return f; };
""" + _grab(app, "scrSeen") + """
const o = [], f = (...a) => o.push(scrSeen(...a) ?? null), D = n => '2026-12-' + n;
f('a', D(23), ['1', '2']); f('a', D(23), ['1', '3']);                  // 第一天：沒有上次；同一天以最後看到的為準
f('a', D(24), ['3', '4']); f('a', D(24), ['4']); f('a', D(24), ['4']); // 同一資料日重看，仍和 12/23 比
f('a', '2027-01-04', []); f('a', '2027-01-05', ['9']);                 // 跨年、隔幾天；上次是空名單也算有上次
const keep = box.scrSeen; f('a', D(28), ['7']); o.push(box.scrSeen === keep); f('a', '2027-01-05', ['9']);   // 資料日倒退：不寫
f('b', '2027-01-05', ['1']);                                           // 另一組條件
box.scrSeen = '{壞'; f('a', '2027-01-06', ['1']); f('a', '2027-01-07', ['1']); box.scrSeen = 'null'; f('a', '2027-01-08', ['1']);
off = true; f('a', '2027-01-09', ['1']); off = false;
box = {}; f('real', D(23), ['1']); f('real', D(24), ['1']); f('new', D(24), ['1']);
for (let i = 0; i < 40; i++) f('t' + i, D(24), ['1']);                 // 邊改邊看：只看過一天的先丟，每天在用的留著
const K = Object.keys(JSON.parse(box.scrSeen)); o.push(K.length, K[0], K.at(-1), K.includes('new')); f('real', D(28), ['1']);
box = {}; for (let i = 0; i < 25; i++) { f('u' + i, D(23), ['1']); f('u' + i, D(24), ['1']); } o.push(Object.keys(JSON.parse(box.scrSeen)).length); f('z', D(24), ['1']); o.push(JSON.parse(box.scrSeen).z ? 1 : 0);
console.log(JSON.stringify(o.filter((x, i) => i < 15 || typeof x === 'number' || x && x !== true && i > 15)));"""
    o = _node(js)
    if o is None:
        return True
    d23, d24 = ["2026-12-23", "1,3"], ["2026-12-24", "4"]
    head = [None, None, d23, d23, d23, d24, ["2027-01-04", ""], None, True, ["2027-01-04", ""], None, None, ["2027-01-06", "1"], None, None]
    return o[:15] == head and o[15:20] == [["2026-12-23", "1"], 20, "real", "t39", ["2026-12-24", "1"]] and o[-2:] == [20, 1]


def check_draw(app=APP):
    """R820、R824：條件不含排序；只有排除條件時不記；新進由全部符合的檔數算（不是前 100 檔）；換條件就取消只看新進。"""
    return all(app.count(s) == 1 for s in (
        "const key = conds.map(c => c.id + '=' + st[c.id]).join('&'), codes = hits.map(x => x.code);", "conds.some(c => c.g !== '排除') ? scrSeen(key, S.d, codes) : null",
        "const nOn = App.scrNew === key && nw.size > 0, list = nOn ? hits.filter(x => nw.has(x.code)) : hits;", "screenTable(list.slice(0, 100), cols,", "${was ? `<div class=\"small\" id=\"scrDiff\"",
        "${o.nw?.has(x.code) ? '<i class=\"al al-new\"", "<h2>符合 ${fmt(hits.length)} 檔</h2>")) and app.count("scrSeen") == 5


# ─── C148-6 ────────────────────────────────────────────────
def check_last(app=APP, stk=STK, tls=TLS):
    """R826、R827：下一交易日已超過最晚迄日才寫；假日、跨年照 nd；還有下一段、沒有最新行情、即將處置都不寫。"""
    ok = "dspTxt(a.s, a.e, s?.dsp?.[1])" in stk and "dspTxt(a.s, a.e, App.latest.stocks[I.code]?.dsp?.[1])" in tls and "處置中（" not in stk + tls and "${d[1] < App.latest.nd ? '（最後一天）' : ''}" in app
    js = "\n".join(_grab(app, n) for n in ("esc", "md", "alertBadge", "watchGrp", "alertBoard")) + """
const App = { latest: { date: '2026-12-24', nd: '2026-12-28' } }, T = (...a) => dspTxt(...a);
const o = [T('2026-12-18', '2026-12-24', '2026-12-24'), T('2026-12-18', '2026-12-25', '2026-12-25'), T('2026-12-18', '2026-12-28', '2026-12-28'), T('2026-12-18', '2026-12-24', '2026-12-30'), T('2026-12-18', '2026-12-24', undefined), T('2026-12-28', '2027-01-04', '2027-01-04'),
  alertBadge({ dsp: ['2026-12-18', '2026-12-24'] })];
const S = { 1: { n: '甲', m: 'TWSE' }, 2: { n: '乙', m: 'TPEx' }, 3: { n: '丁', m: 'TPEx' } }, L = { ...App.latest, stocks: S, alerts: { n: [], w: [], d: [['1', '2026-12-18', '2026-12-24', '措施', '原因'], ['2', '2026-12-18', '2026-12-28', '措施', ''], ['9', '2026-12-18', '2026-12-24', '措施', '停牌'], ['3', '2026-12-28', '2027-01-04', '措施', '']] } };
const h = alertBoard(L); o.push(h.match(/處置中 [^　]+/)[0], h.split('最後一天').length - 1, h.includes('>最後一天｜措施｜原因</div>'), alertBoard({ ...L, date: '2026-12-23', nd: '2026-12-24' }).includes('最後'));
App.latest = { date: '2026-12-31', nd: '2027-01-04' }; o.push(T('2026-12-24', '2026-12-31', '2026-12-31'), T('2026-12-24', '2027-01-04', '2027-01-04'));
console.log(JSON.stringify(o));"""
    o, g = _node(js), "處置中（至 "
    return ok and (o is None or o == [g + "12/24，最後一天）", g + "12/25，最後一天）", g + "12/28）", g + "12/24）", g + "12/24）", "即將處置（12/28 起）", f'<i class="al al-d" title="{g}12/24，最後一天）">處</i>',
                                      "處置中 3（1 檔最後一天）", 3, True, False, g + "12/31，最後一天）", g + "01/04）"])


def check_files(html=HTML, readme=README):
    return (all(f'{n}?v={hashlib.sha1(s.encode()).hexdigest()[:8]}"' in html for n, s in (("app.js", APP), ("stock.js", STK), ("tools.js", TLS)))
            and readme.count("python3 tests/test_iter150.py ") == 1 and sum(l.startswith("- 第 150 輪") for l in readme.splitlines()) == 1)


CHECKS = (check_week, check_diff, check_wire, check_cond, check_seen, check_draw, check_last, check_files)


def test_all():
    for f in CHECKS:
        assert f(), f.__name__


def test_words():
    new = "\n".join(l for l in (EXP + APP + README).splitlines() if "第 150 輪" in l or "4 週增加" in l or "最後一天" in l or "kh4" in l or "scrDiff" in l or "上次 =" in l)
    assert not [w for w in T61.WORDS if w in new.replace("借券賣出", "")], [w for w in T61.WORDS if w in new]


def test_real():
    """重新匯出後：kh4 和個股檔的 sh 相符；沒有 4 週前那一週的留白。"""
    f = ROOT / "site/data/screen.json"
    S = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if "kh4" not in S:
        return print("  還沒有重新匯出的資料，略過")
    n = 0
    for c, v in zip(S["codes"], S["kh4"]):
        p = ROOT / f"site/data/stocks/{c}.json"
        x = (json.loads(p.read_text(encoding="utf-8")).get("sh") if p.exists() else None) or {"d": []}
        two = S.get("shd4") in x["d"] and S["shd"] in x["d"]
        assert two or v is None, c
        if v is not None:
            n += 1
            assert v == round(x["k"][x["d"].index(S["shd"])] - x["k"][x["d"].index(S["shd4"])], 2), (c, v)
    print(f"  {n} 檔有 4 週增減，和個股檔相符")


def test_contrast():
    A, E = APP, EXP
    L = [
        ("前後 4 天也算", check_week, E, ".days - 28) < 4", ".days - 28) <= 4"), ("改找 3 週前", check_week, E, ".days - 28) < 4", ".days - 21) < 4"),
        ("沒有排除股本變動", check_diff, E, " or abs(t1 - t0) >= SH_ADJ * t0", ""), ("門檻改 10%", check_diff, E, "SH_ADJ = 0.03 ", "SH_ADJ = 0.1 "), ("只看增加", check_diff, E, "abs(t1 - t0) >= SH_ADJ", "t1 - t0 >= SH_ADJ"),
        ("缺週算 0", check_diff, E, "not {d0, d1} <= set(sh[\"d\"])", "False"), ("庫存欄位錯", check_wire, E, "r[18] for r in sh_rows", "r[17] for r in sh_rows"), ("沒有輸出", check_wire, E, '               "kh4",', "              "),
        ("沒連名詞", check_cond, A, " kh4: 'big',", ""), ("名稱沒寫級距", check_cond, A, "label: '持股超過 1,000 張比率 4 週增加", "label: '大戶比率 4 週增加"), ("空白也符合", check_cond, A, "f: scrGe('kh4')", "f: (x, v) => !(x.kh4 < v)"),
        ("重看洗掉新進", check_seen, A, "r.find(x => x[0] < d)", "r[0]"), ("倒退也寫", check_seen, A, "if (r[0]?.[0] > d) return was;", ""), ("沒有上限", check_seen, A, "if (ks.length > 20)", "if (0)"),
        ("先丟每天在用的", check_seen, A, "ks.find(k => k !== key && !(M[k]?.length > 1)) || ks[0]", "ks[0]"), ("丟掉現在這組", check_seen, A, "k !== key && !(M[k]", "!(M[k]"), ("壞掉就停", check_seen, A, "catch (e) { M = {}; }\n  if (typeof M", "catch (e) { return; }\n  if (typeof M"),
        ("換排序當成另一組", check_draw, A, "const key = conds.map(c => c.id + '=' + st[c.id]).join('&')", "const key = scrQuery(st)"), ("只有排除也記", check_draw, A, "conds.some(c => c.g !== '排除') ? scrSeen", "1 ? scrSeen"),
        ("換條件仍只看新進", check_draw, A, "nOn = App.scrNew === key && nw", "nOn = App.scrNew && nw"),
        ("只比同一天", check_last, A, "e === end && e < App.latest.nd", "e === end && e === App.latest.date"), ("還有下一段也寫", check_last, A, "e === end && e < App", "e < App"), ("停牌也寫", check_last, A, "S[x[0]] && x[2] < L.nd", "x[2] < L.nd"),
        ("自選頁不一致", check_last, A, "d[1] < App.latest.nd ?", "d[1] === App.latest.date ?")]
    for name, fn, src, a, b in L:
        try:
            bad = not fn(_mut(src, a, b))
        except (ValueError, KeyError):                                       # 改壞後直接出錯也算擋下
            bad = True
        assert bad, "反證沒擋下：" + name
    assert not check_last(stk=_mut(STK, "a.e, s?.dsp?.[1])", "a.e, a.e)")) and not check_last(tls=_mut(TLS, "a.e, App.latest.stocks[I.code]?.dsp?.[1])", "a.e, a.e)"))
    assert not check_files(readme="") and all(not check_files(HTML.replace(f"{n}?v=", f"{n}?v=0")) for n in ("app.js", "stock.js", "tools.js"))
    print(f"  反證 {len(L) + 6} 項都被擋下")



def test_qa150_1():
    """QA150-1：tw.scrSeen 是合法 JSON 但格式不對 → 當作沒有紀錄，不丟錯，之後照常記。"""
    out = _node("""let box = {}; const localStore = (k, d, v) => v === undefined ? box[k] ?? d : (box[k] = v);
""" + _grab(APP, "scrSeen") + """
const o = []; for (const bad of ['5', '"abc"', '[]', 'null', '{"k":[null]}', '{"k":[["2026-12-20",null]]}', '{"k":5}']) {
  box = { scrSeen: bad }; o.push([scrSeen('k', '2026-12-24', ['1']) ?? null, scrSeen('k', '2026-12-28', ['2'])]); }
console.log(JSON.stringify(o));""")
    if out is not None:
        assert out == [[None, ["2026-12-24", "1"]]] * 7

if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            print("==", name)
            f()
    print("全部通過")
