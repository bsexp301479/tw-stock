"""第 159 輪測試（不連網、不連資料庫）：均線補無成交日、均線相等不計多空、週月線交叉用詞、配股日的主動 ETF 張數（R946～R949）。
實際資料只讀 site/data（舊匯出就略過）。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter159.py"""
import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
from twstock import export  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README, EXP = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md", "twstock/export.py"))
_grab, _node = T56._grab, T56._node


# ── R946：均線 ──
def check_ma(src=EXP):
    ns = dict(vars(export))
    exec(src[src.index("def price_stats("):src.index("def period_return(")], ns)
    D = [date(2026, 1, 1) + timedelta(i) for i in range(70)]
    b = lambda adj: (lambda o: (o["b20"], o["b60"]))(ns["price_stats"](D[-len(adj):], adj, [1e8] * len(adj), D, {}))
    gap = [10.0] * 50 + [20.0] + [None] * 15 + [30.0] * 4                      # 近 20 根 = 16 根 20（15 根是補的）＋4 根 30
    want = round((30 / ((16 * 20 + 4 * 30) / 20) - 1) * 100, 2)
    tail = [10.0] * 69 + [None]                                                # 今天沒有成交：算到最後成交那天
    tail[-21] = 13.0
    return b(gap)[0] == want and b(tail)[0] == round((10 / (203 / 20) - 1) * 100, 2) and b([None] * 50 + [10.0] * 20) == (0.0, None) and b([None] * 51 + [10.0] * 19) == (None, None) and b([None] * 70) == (None, None)


def check_data():
    s = json.loads(SRC("site/data/screen.json")) if (ROOT / "site/data/screen.json").exists() else None
    if not s:
        return True
    n = bad = 0
    for code, b20, b60 in zip(s["codes"], s["b20"], s["b60"]):
        o = json.loads((ROOT / f"site/data/stocks/{code}.json").read_text(encoding="utf-8"))
        P, ev, k, af, m = o["prices"], list(o.get("ev") or []), 1, [], []
        for d in reversed(P["d"]):                                             # 還原係數，同 stock.js adjFactors
            while ev and ev[-1]["d"] > d:
                e = ev.pop()
                k *= e["r"] / e["p"]
            af.append(k)
        c, af = P["c"], af[::-1]
        for x, a in zip(c, af):
            if x is not None or m:
                m.append((m[-1][0], False) if x is None else (x * a, True))
        while m and not m[-1][1]:
            m.pop()
        v = [x for x, _ in m]
        for k, got in ((20, b20), (60, b60)):
            if len(v) >= k and got is not None:
                n += 1
                bad += abs((v[-1] / (sum(v[-k:]) / k) - 1) * 100 - got) > 0.02
    if bad > 300:                                                              # 改前的匯出有 460 個不同
        print(f"  （site/data 是改前的匯出：{bad} 個值不同，略過）"); return True
    print(f"  核對 {n:,} 個乖離，不同 {bad}")
    return bad == 0


# ── R947、R948：技術面卡 ──
def check_sig(stk=STK):
    js = "\n".join(_grab(stk, n) for n in ("macdBar", "SIG_MIN", "calcMA", "calcMACD", "calcKD", "calcRSI", "oscLine", "renderSignals")) + "\n" + "\n".join(_grab(APP, n) for n in ("fmt", "md")) + """
const box = {}, $ = s => (box[s] = box[s] || {}), run = (C, mode = '日', gone, nt = []) => { renderSignals(C.map((c, i) => ({ d: '2026-11-02', h: c + 1, l: c - 1, c, nt: nt.includes(i) })), mode, gone);
  return box['#sigBox'].innerHTML.replace(/<\\/?[a-z][^>]*>/g, '|').replace(/\\|+/g, '|'); };
const E = [...Array(19).fill(10), 12, 9, 10, 9, 10], X = [...Array(20).fill(10), 9, 8, 7, 6, 5, 9.5];
console.log(JSON.stringify([run([12, 9, 10.1, 9.9, 9]), run(E), run([0.8, 0.4, 0.6, 0.2, 0.5]), run(X), run(X, '週'), run(X, '月'), run(X, '日', '2026-11-02'), run([...X, 9.5], '日', null, [X.length])]));"""
    o = _node(js)
    if o is None:
        return True
    if o == "ERR":
        return False
    return ("中性：0 多 0 空" in o[1] and "收盤 = MA5|收盤 = MA20|MA5 = MA20|" in o[1] and "收盤 = MA5" in o[2] and "收盤 < MA5" in o[0]
            and "今日黃金交叉" in o[3] and "本週黃金交叉" in o[4] and "本月黃金交叉" in o[5] and all("，黃金交叉" in x for x in o[6:]))


# ── R949：配股日的主動 ETF ──
def check_act(stk=STK, app=APP):
    i = stk.index("  const actEv = A &&")
    js = "const code = '1', App = { latest: { date: '2026-09-02' } }, md = d => d, cls = () => '', sgn = v => String(v), run = (A, ev) => { const data = { ev };\n" + stk[i:stk.index("  const acHTML =", i)] + """return actLine; };
const A = { d: '2026-09-02', t: -62, e: 7887, p: null }, e = (t, k, d = '2026-09-02') => [{ d, t, k }];
console.log(JSON.stringify([[], undefined, e('息'), e('權', 'c'), e('權', 's', '2026-09-01'), e('權', 's'), e('減'), e('面')].map(v => run(A, v).includes('其中已收主動 ETF')).concat(run(null, []) === '')));"""
    o = _node(js)
    return (o is None or o == [True] * 5 + [False] * 3 + [True]) and "不能確定倍數的配股沒有換算</div>' + '</div></section>');" in stk and "配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算</div></section>`;" in _grab(app, "activeCard")


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + STK + EXP + readme).splitlines() if "第 159 輪" in x) + _grab(STK, "renderSignals")
    return (all(f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}\"" in html for f in ("app.js", "stock.js")) and "- 第 159 輪" in readme
            and "python3 tests/test_iter159.py" in readme and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_ma, check_data, check_sig, check_act, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    L = [("跳過沒有成交的日子", check_ma, EXP, "ma.append(ma[-1] if x is None else x)", "ma.extend([] if x is None else [x])"), ("今天沒成交也補", check_ma, EXP, "for x in adj[:next((len(adj) - i for i, x in enumerate(reversed(adj)) if x is not None), 0)]:", "for x in adj:"),
         ("上市前也補", check_ma, EXP, "if x is not None or ma:", "if True:")]
    if _node("console.log(1)") is not None:
        L += [("相等仍算偏空", check_sig, STK, "<= Math.abs(b) * 1e-9 && flat", "< -1 && flat"), ("沒有容差", check_sig, STK, "Math.abs(a - b) <= Math.abs(b) * 1e-9", "a === b"), ("沒列相等", check_sig, STK, "${flat.map(t =>", "${[].map(t =>"),
              ("週線仍寫今日", check_sig, STK, "tags = tags.replace('今日', when);", ""), ("沒行情仍寫今日", check_sig, STK, "const when = gone || n", "const when = n"), ("無成交仍寫今日", check_sig, STK, "gone || n < rows.length ? ''", "gone ? ''"),
              ("配股日仍相比", check_act, STK, "e.d === A.d && e.t !== '息'", "0"), ("除息日也不比", check_act, STK, " && e.t !== '息'", ""), ("別天也不比", check_act, STK, "e.d === A.d && e.t", "e.t"), ("今日頁沒說明", check_act, APP, "的配股沒有換算</div></section>`;", "的配股</div></section>`;")]
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(**{"stk" if src is STK else "src" if src is EXP else "app": src.replace(a, b)})
        except Exception:                                                    # 改壞後出錯也算擋下
            ok = False
        assert not ok, name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter159 OK")
