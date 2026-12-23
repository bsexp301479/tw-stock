"""第 124 輪（不連網、不連資料庫）：ETF 走勢分頁的還原價（F124-1，R590～R596）。
自造資料執行 aggregate、barChange、ETF_NOTE 與頁首 52 週高低那幾行；全部 etfp/*.json 用 python 獨立重算後逐日核對。
直接執行：python3 -u tests/test_iter124.py"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter68 as T68  # noqa: E402
import test_iter70 as T70  # noqa: E402

_grab, _node, _mut = T68._grab, T68._node, T68._mut
STK, CMP, APP, HLP, HTML = ((ROOT / "site" / n).read_text(encoding="utf-8") for n in ("stock.js", "compare.js", "app.js", "help.js", "index.html"))
README = (ROOT / "README.md").read_text(encoding="utf-8")
OLD_V = {"stock.js": "00fab21c", "help.js": "ac832756"}
near = lambda a, b: a == b or None not in (a, b) and abs(a - b) <= 1e-9 * max(1, abs(a))


_note = lambda stk: stk[stk.index("const ETF_NOTE = "):stk.index("\n\n", stk.index("const ETF_NOTE = "))]


def _js(stk):
    """頁首那幾行（w0～spSub）包成函式 head(data)，其餘取原本的函式"""
    a = stk.index("  const w0 = new Date(")
    b = stk.index("\n", stk.index("  const spSub = ", a))
    return "\n".join([_grab(APP, n) for n in ("pfmt", "md", "noteHTML")] + [_grab(CMP, "cmpEvents")] + [_grab(stk, n) for n in ("adjFactors", "aggregate", "barChange")] + [_note(stk)]) + \
        "\nfunction head(data) { const E = !data.ev, P = data.prices, last = P.d.length - 1;\n" + stk[a:b] + "\n  return { eHL, eSp, spSub }; }\n"


def P(rows):
    """rows = [(日期, 收盤, 官方漲跌)]；開 = 收、高 = 收 + 1、低 = 收 − 1；收盤 None = 無成交"""
    f = lambda k: [None if c is None else c + k for _, c, _ in rows]
    return {"d": [r[0] for r in rows], "o": f(0), "h": f(1), "l": f(-1), "c": f(0), "v": [10] * len(rows), "ch": [r[2] for r in rows]}


dv = lambda d, p, r: {"d": d, "t": "息", "c": p - r, "p": p, "r": r}
SPLIT = {"market": "TWSE", "prices": P([("2026-11-26", 200, 0), ("2026-11-27", 198, None), ("2026-12-01", 210, 12), ("2026-12-08", 25, -1.25), ("2026-12-09", 26, 1)]),
         "gx": ["2026-11-27", "2026-12-08"], "dv": [dv("2026-11-27", 200, 196)]}                # 除息（同日也在 gx）＋ 1 拆 8（210 → 26.25）
MERGE = {"market": "TWSE", "prices": P([("2026-04-21", 5, 0), ("2026-04-22", 25, None), ("2026-04-23", 26, 1)]), "gx": ["2026-04-22"]}
HOLE = {"market": "TPEx", "prices": P([("2026-11-26", 100, 0), ("2026-11-27", None, None), ("2026-11-30", 90, None)]), "dv": [dv("2026-11-27", 100, 95)]}
NONE = {"market": "TWSE", "prices": P([("2026-11-26", 10, 0), ("2026-11-27", 11, 1)])}
STOCK = {"market": "TWSE", "prices": SPLIT["prices"], "ev": [dv("2026-12-01", 200, 190)]}
OLDSP = {"market": "TWSE", "prices": P([("2025-06-01", 400, 0), ("2025-06-02", 100, 0), ("2026-12-09", 110, 10)]), "gx": ["2025-06-02"]}


def check_calc(stk=STK):
    o = _node(_js(stk) + "const D = " + json.dumps([SPLIT, MERGE, HOLE, NONE, STOCK, OLDSP], ensure_ascii=False) + """;
const c = (d, m, a) => aggregate(d, m, a).map(r => r.c), bar = (d, m, a) => { const r = aggregate(d, m, a); return r.map((_, i) => barChange(r, i, m, a)[1]); };
console.log(JSON.stringify({ adj: D.map(d => c(d, '日', true)), raw: D.map(d => c(d, '日', false)), wk: bar(D[0], '週', true), wr: bar(D[0], '週', false), v: aggregate(D[0], '日', true).map(r => r.v),
  head: D.slice(0, 4).concat(D[5]).map(head), on: ETF_NOTE('TWSE', true, head(D[0]).eSp), off: ETF_NOTE('TWSE', false, null), otc: ETF_NOTE('TPEx', true, null), none: ['TWSE', 'TPEx'].map(m => ETF_NOTE(m, true, undefined, false)), offsp: ETF_NOTE('TWSE', false, head(D[0]).eSp) }));""")
    if o is None:
        return True
    if o == "ERR":
        return False
    s, k = 26.25 / 210, 196 / 200
    want = [[200 * k * s, 198 * s, 210 * s, 25, 26], [25, 25, 26], [95, 95, 90], [10, 11], [190, 198 * .95, 210, 25, 26], [100, 100, 110]]
    if not all(len(a) == len(b) and all(map(near, a, b)) for a, b in zip(o["adj"], want)):
        return False
    if o["raw"] != [[200, 198, 210, 25, 26], [5, 25, 26], [100, 100, 90], [10, 11], [200, 198, 210, 25, 26], [400, 100, 110]] or o["v"] != [10] * 5:
        return False
    wk = (26 / (210 * s) - 1) * 100                                                     # 12/07 當週對上一週收盤，跨過分割日
    h = o["head"]
    return (near(o["wk"][-1], wk) and o["wr"][-1] is None
            and near(h[0]["eHL"][0], 27) and near(h[0]["eHL"][1], 24) and h[0]["spSub"] == "<br>12/08 推測分割" and near(h[0]["eSp"][3], 26.25)
            and h[1]["spSub"] == "<br>04/22 推測合併" and near(h[1]["eHL"][0], 30) and not h[2].get("eSp") and not h[3].get("eSp") and h[3]["spSub"] == ""
            and h[4]["spSub"] == "" and h[4]["eSp"][0] == "2025-06-02" and h[4]["eHL"] == [111, 109]
            and "以前的價格已依除息、分割換算成現在的單位，和當時的成交價不同；最新收盤不變。2026/12/08 推測分割，前一次收盤 210 換算後是 26.25<" in o["on"] and "向下跳空" not in o["on"]
            and "張數不換算" in o["on"] and "配息 ETF 在除息日會向下跳空" in o["off"] and "頁首 52 週高低仍用還原價" in o["off"] and "已依除息換算" in o["otc"]
            and "沒有要換算的除息、分割，和原始成交價相同" in o["none"][0] and "沒有要換算的除息，和原始成交價相同" in o["none"][1] and "以前的價格已" not in "".join(o["none"])
            and "2026/12/08 推測分割，前後的價格單位不同" in o["offsp"] and "推測分割" not in o["off"])   # QA124-2、QA124-3


def _want(d):
    """獨立重算：每日 [日期, 高, 低, 收]（無成交沿用前收）與 52 週高低"""
    p, n = d["prices"], len(d["prices"]["d"])
    e, off = {}, {x["d"] for x in d.get("dv") or []}
    for x in d.get("dv") or []:
        i = next((i for i, t in enumerate(p["d"]) if t >= x["d"]), 0)
        if i:
            e.setdefault(i, x["r"] / x["p"])
    for t in set(d.get("gx") or []) - off:
        i = p["d"].index(t)
        e.setdefault(i, (p["c"][i] if p["ch"][i] is None else round(p["c"][i] - p["ch"][i], 2)) / p["c"][i - 1])
    f = [1.0] * n
    for i, q in e.items():
        if .02 <= q <= 20:
            f[:i] = [x * q for x in f[:i]]
    out, c = [], None
    for i in range(n):
        if p["c"][i] is not None and p["o"][i] is not None:
            c = p["c"][i] * f[i]
            out.append([p["d"][i], p["h"][i] * f[i], p["l"][i] * f[i], c])
        elif c is not None:
            out.append([p["d"][i], c, c, c])
    w0 = str(date.fromisoformat(p["d"][-1]) - timedelta(365))
    w = [i for i in range(n) if p["d"][i] >= w0 and p["h"][i] is not None]
    return out, [max(p["h"][i] * f[i] for i in w), min(p["l"][i] * f[i] for i in w)] if w else []


def check_all(stk=STK):
    fs = sorted((ROOT / "site" / "data" / "etfp").glob("*.json"))
    o = fs and _node(_js(stk) + "const fs = require('fs'), D = " + json.dumps([str(f) for f in fs]) + """, o = [];
for (const f of D) { const d = JSON.parse(fs.readFileSync(f)); o.push([aggregate(d, '日', true).map(r => [r.d, r.h, r.l, r.c]), head(d).eHL]); }
fs.writeSync(1, JSON.stringify(o));""")
    if not o or o == "ERR":
        return not o
    for f, (rows, hl) in zip(fs, o):
        w, whl = _want(json.loads(f.read_text(encoding="utf-8")))
        if len(rows) != len(w) or any(a[0] != b[0] or not all(map(near, a[1:], b[1:])) for a, b in zip(rows, w)) or len(hl) != len(whl) or not all(map(near, hl, whl)):
            return False
    return True


def check_src(stk=STK, hlp=HLP):
    return ("\n        ${segHTML('adjSeg', [['還原', '還原'], ['原始', '原始']], adjMode)}" in stk and "\n  onSeg('adjSeg', v => { localStore('kadj', null, v);" in stk
            and "adj = localStore('kadj', '還原') === '還原';" in stk and "if (E) $('#etfNote').innerHTML = ETF_NOTE(E.m, adj, eSp, eEv.length > 0);" in stk
            and "b.classList.toggle('on', (b.dataset.v === '還原') === adj));" in stk
            and "if (!E) renderSignals(" in stk and "textContent = adj && !E ? '餘額（張）' : '餘額（張，官方原始）'" in stk and "${E && !adj ? '，原始價' : ''}" in stk
            and "52 週高低仍是原始價" not in stk and "股票與 ETF 都用還原價" in hlp and "ETF 依官方除息與推測的分割、合併調整" in hlp)


def check_files(html=HTML, readme=README):
    v = dict(re.findall(r'(\w+\.js)\?v=(\w+)"', html))
    return (all(v[n] == hashlib.sha1((ROOT / "site" / n).read_bytes()).hexdigest()[:8] != o for n, o in OLD_V.items())
            and readme.count("python3 tests/test_iter124.py ") == 1 and readme.count("- 第 124 輪 ETF 還原價：") == 1)


def check_words(txt=None):
    txt = txt or "\n".join([_note(STK)] + [x for x in README.splitlines() if "第 124 輪" in x] + [x for x in HLP.splitlines() if "['adj'" in x or "['w52'" in x])
    return not [w for w in T70.WORDS if w in txt]


def test_all():
    for f in (check_calc, check_all, check_src, check_files, check_words):
        assert f(), f.__name__


def test_contrast():
    muts = [
        ("還原只看官方除息", check_calc, "data.ev ? ev : cmpEvents(data)", "ev"),
        ("股票也用推測事件", check_calc, "data.ev ? ev : cmpEvents(data)", "cmpEvents({ ...data, ev: undefined })"),
        ("ETF 不還原", check_calc, "const af = adj ?", "const af = adj && data.ev ?"),
        ("還原的週 K 仍寫不比價", check_calc, "raw[i].gx && !adj", "raw[i].gx"),
        ("原始的週 K 也比價", check_calc, "if (raw[i].gx && !adj) return [null, null, 1];", ""),
        ("頁首用原始價", check_calc, "[x * eAf[i]]", "[x]"),
        ("合併寫成分割", check_calc, "spE.r < spE.p ? '分割' : '合併'", "'分割'"),
        ("一般除息也寫分割", check_calc, "e.r / e.p < 0.7", "e.r / e.p < 1"),
        ("52 週外的分割也標在頁首", check_calc, "eSp && eSp[0] > w0", "eSp"),
        ("說明不分切換", check_calc, "const short = adj ?", "const short = false ?"),
        ("全部 ETF：係數差一天", check_all, "eAf[i]", "eAf[Math.max(i - 1, 0)]"),
        ("切換鈕只給股票", check_src, "${segHTML('adjSeg'", "${E ? '' : segHTML('adjSeg'"),
        ("說明不更新", check_src, "if (E) $('#etfNote').innerHTML", "if (!E) $('#etfNote').innerHTML"),
        ("沒有事件也寫已換算", check_calc, "adj ? !ev ?", "adj ? false ?"),
        ("原始不寫分割日", check_calc, "，前後的價格單位不同", ""),
        ("切換鈕不跟著存的值", check_src, "(b.dataset.v === '還原') === adj", "b.dataset.v === '還原'"),
        ("融資標題寫成已換算", check_src, "textContent = adj && !E", "textContent = adj"),
    ]
    for name, check, a, b in muts:
        if _node("console.log(1)") is not None or check is check_src:
            assert not check(_mut(STK, a, b)), name
    assert not check_files(HTML.replace("stock.js?v=", "stock.js?v=0")) and not check_files(readme="") and not check_words(sorted(T70.WORDS)[0])
    assert not check_src(hlp=HLP.replace("股票與 ETF 都用還原價", "")), "名詞說明照舊"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
