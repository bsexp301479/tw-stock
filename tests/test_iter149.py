"""第 149 輪測試（不連網、不連資料庫）：主動 ETF 5 日張數（含 2～5 天前出清的）、個股頁列出清的 ETF、彙總 1 日／5 日切換、零星持股小字。
實際資料只讀 site/data（還沒重新 export 時略過）。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter149.py"""
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter131 as T131  # noqa: E402
import test_iter133 as T133  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, APP, STK, HTML, README = (SRC(p) for p in ("twstock/export.py", "site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node = T133._grab, T133._node
TXT = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", h)).strip()
D = [date(2026, 12, 14) + timedelta(days=i) for i in range(7)]                   # 7 個持股日；1 日比 D[5]、5 日比 D[1]
TW = {"1111", "2222", "3333", "4444", "5555", "6666", "7777", "8888"}
PX = {"1111": 1000.0, "2222": 2000.0, "3333": 500.0, "4444": 100.0, "6666": 100.0, "7777": 100.0, "8888": 100.0}   # 5555 沒有收盤


def etf(table, days=D):
    """table：{代號: 各持股日張數（None = 沒有持有）}。"""
    return days, {}, {d: {("ST", c): (c + "名", s[i] * 1000, 1.5) for c, s in table.items() if s[i] is not None} for i, d in enumerate(days)}


HOLD = {
    "00981A": etf({"1111": [900, 700, 700, None, None, None, None],                # 3 天前出清；基準日 700（再往前的 900 不算）
                   "2222": [5, 5, 5, 5, 5, 5, None], "3333": [None, None, 9, 9, None, None, None],   # 今天出清；中途買了又出清 = 0
                   "4444": [10, 10, 10, 10, 10, 10, 0.25], "6666": [.25, .25, .25, .25, .25, .25, None], "5555": [8, 8, 8, 8, 8, 8, None],
                   "US X": [7, 7, 7, 7, 7, 7, None]}),
    "00982A": etf({"1111": [None, None, None, None, None, 100, 150], "2222": [5, 5, 5, 6, 6, 6, 6], "7777": [1, 1, 1, 1, 1, 1, 1], "8888": [1, 1, 1, 1, 1, 1, 3]}),
    "00415A": etf({"1111": [40, 60]}, D[-2:]),                                      # 剛收錄：不到 6 個持股日，不計入 5 日
    "00988A": etf({"2222": [None, 3, 3, 3, 3, 3], "8888": [1, 1, 1, 1, 1, 2]}, D[:-1]),   # 跨境，晚一天；5 日比 D[0]；8888 那天沒有收盤
    "00403A": etf({"1111": [99, 99, 99, 99, 99, 0]}, D[:-1]),                       # 國內但停在前一天：不列入彙總
}
rank = lambda src=EXP: T131.mod(src).active_rank(HOLD, TW, lambda c, d: None if c == "8888" and d == D[5] else PX.get(c))


def check_rank(src=EXP):
    """R800～R802、R805：5 日含幾天前出清的；沒收盤的不排；不到 6 個持股日、停更的不計；還有零股不標「清」。"""
    R = rank(src)
    e = lambda r: [tuple(x.values()) for x in r["e"]]
    g = lambda k: [(r["c"], r["a"], r["l1"], r["l5"], e(r)) for r in R[k]]
    return (g("buy") == [("1111", .7, 70, -550, [("00415A", 20), ("00982A", 50)])]
            and g("sell") == [("2222", -.1, -5, -1, [("00981A", -5, 1)]), ("4444", -.01, -10, -10, [("00981A", -10)])]
            and g("buy5") == [] and g("sell5") == [("1111", -5.5, 70, -550, [("00981A", -700, 1), ("00982A", 150, 1)]), ("2222", -.02, -5, -1, [("00981A", -5, 1), ("00982A", 1), ("00988A", 3, 1)]),
                                                   ("4444", -.01, -10, -10, [("00981A", -10)])]
            and [set(x) - {"e", "d5"} for x in R["sell5"][0]["e"]] == [{"out"}, {"new"}] and R["sell5"][0]["n"] == "1111名"
            and [(r["c"], r["k"]) for r in R["held"]] == [("1111", 2), ("2222", 2), ("8888", 2), ("7777", 1)] and [x["c"] for x in R["stale"]] == ["00403A"])


def check_top(src=EXP):
    """各 20 名、由大到小；5 日與 1 日分開排。"""
    n = 30
    H = {"00981A": etf({str(1000 + i): [0, 0, 0, 0, 0, i + 1, 40] for i in range(n)})}
    R = T131.mod(src).active_rank(H, {str(1000 + i) for i in range(n)}, lambda c, d: 10.0)
    return [len(R[k]) for k in ("buy", "buy5", "sell5")] == [20, 20, 0] and R["buy"][0]["l1"] == 39 and all(r["l5"] == 40 for r in R["buy5"]) and R["buy5"][0]["c"] == "1000" and R["buy5"][0]["e"][0]["d5"] == 40


def check_stock(src=EXP):
    """R803、R804：前 1 或前 5 個持股日有、最新沒有的也列；中途出清、不到半張、海外的不列；投信那一行對得上表。"""
    m = T131.mod(src)
    A = m.stock_active(HOLD, TW)
    out = {c: [(r["e"], r["l"], r["w"], r["d1"], r["d5"]) for r in v if r.get("out")] for c, v in A.items()}
    T = m.active_trust(HOLD, TW, D[-1])
    return ({c: v for c, v in out.items() if v} == {"1111": [("00981A", 0, 0, 0, -700)], "2222": [("00981A", 0, 0, -5, -5)], "5555": [("00981A", 0, 0, -8, -8)]}
            and "3333" not in A and "6666" not in A and [r["e"] for r in A["1111"]] == ["00403A", "00415A", "00981A", "00982A"] and "out" not in A["4444"][0]
            and all(v == sum(r["d1"] for r in A[c] if r["d"] == str(D[-1])) for c, v in T.items()) and T["2222"] == -5
            and m.stock_active({"00415A": etf({"1111": [4, None]}, D[-2:])}, TW)["1111"][0]["d5"] is None and m.stock_active({"00415A": etf({"1111": [4]}, D[-1:])}, TW)["1111"][0]["d1"] is None)


def page(R, app=APP, clicks="'5', '1'"):
    """[一開始, 按 5 日, 按 1 日] 三次的畫面與記住的值。"""
    return _node(T28.HELPERS + "\n" + "\n".join(_grab(app, n) for n in ("segHTML", "ACT_NOTE", "actDates", "actCnt", "actEtfs", "actRows", "renderActive")) + """
Array.prototype.at = function (i) { return this[i < 0 ? this.length + i : i]; };
const view = { innerHTML: '', addEventListener() {} }, $ = () => view, actTitle = () => '', unitsLine = () => '', onRowClick = () => {}, mem = {}; let seg = null;
const localStore = (k, d, v) => v === undefined ? mem[k] ?? d : void (mem[k] = v), onSeg = (id, f) => { seg = f; };
const App = { latest: { holdings: { '00981A': { n: '主動統一<b>' } }, active_rank: %s } }, o = [];
renderActive(); o.push(view.innerHTML); if (seg) for (const v of [%s]) { seg(v); o.push(view.innerHTML, mem.actSpan); } console.log(JSON.stringify(o));""" % (json.dumps(R, ensure_ascii=False), clicks))


def check_page(app=APP):
    """R806～R808：預設 1 日、切換與記住；表頭寫期間；2 檔以上寫增減檔數；舊資料沒有 buy5 時不顯示切換；不到 0.05% 的小字不改檔數。"""
    R = rank()
    R["held"][0]["e"] = [{"e": "A", "w": 1}, {"e": "B", "w": .04}, {"e": "C", "w": 0}, {"e": "D", "w": .05}, {"e": "E", "w": None}]
    o = page(R, app)
    if o is None:
        return True
    if o == "ERR":
        return False
    d1, d5, m5, back, m1 = o
    sec = lambda h, t: h[h.index(f"<h2>{t}</h2>"):].split("</section>")[0]
    old = page({k: v for k, v in R.items() if k not in ("buy5", "sell5")}, app)
    return (m5 == "5" and m1 == "1" and back == d1 and 'data-v="1" class="on">1 日' in d1 and 'data-v="5" class="on">5 日' in d5 and "和前一個持股日比" in d1 and "和往前第 5 個持股日比" in d5
            and d1.count("1 日估算金額（億）") == d1.count("參與 ETF（1 日張數增減）") == d5.count("5 日估算金額（億）") == d5.count("參與 ETF（5 日張數增減）") == 2 and "估算金額（億）" in d1
            and "增 2 檔：00415A" in TXT(sec(d1, "合計增持")) and "無" in TXT(sec(d5, "合計增持")) and "-5.50+70-550增 1 檔、減 1 檔：00981A 統一&lt;b&gt; -700清、00982A +150新" in TXT(sec(d5, "合計減持"))
            and "檔：00981A" not in TXT(sec(d1, "合計減持")) and sec(d1, "最多檔持有") == sec(d5, "最多檔持有") and d1.count("其中") == 1 and '<td class="num">2<div class="muted small nw">其中 2 檔不到 0.05%</div></td>' in d1
            and "這裡沒有還原" in d1 and len(old) == 1 and "actSeg" not in old[0] and TXT(sec(old[0], "合計增持")) == TXT(sec(d1, "合計增持")))


def card(active, act=None, stk=STK):
    a = stk.index("  const AC = data.active, A = data.act;")
    return _node(T28.HELPERS + "\nconst noteHTML = (a, b) => a + b, code = '2330', App = { latest: { date: '2026-12-20', holdings: {} } }, data = %s;\n" % json.dumps({"active": active, "act": act})
                 + stk[a:stk.index("  const IR = irUp(code);", a)] + "\nconsole.log(JSON.stringify(acHTML));")


def check_card(stk=STK):
    A = T131.mod(EXP).stock_active(HOLD, TW)
    o = card(A["2222"], {"d": "2026-12-20", "t": 1, "e": -5, "p": None}, stk)
    if o is None:
        return True
    rows = [TXT(x) for x in re.findall(r"<tr><td.*?</tr>", o, re.S)] if o != "ERR" else []
    return rows[:2] == ["00981A00981A清 00.00% -5-5 12/20", "00982A00982A 61.50% 0+1 12/20"] and "標「清」= 前一個或往前第 5 個持股日有持有" in o and "清" not in "".join(rows[1:])


def check_real():
    """實際資料：每一檔投信那一行 = 表上同日國內 ETF 的 1 日合計；彙總的 5 日張數 = 個股表 5 日合計（只算有列入的 ETF）。"""
    L = json.loads(SRC("site/data/latest.json")) if (ROOT / "site/data/latest.json").exists() else {}
    R = L.get("active_rank") or {}
    if "buy5" not in R:
        return print("  （site/data 還沒重新 export，略過實際資料）") or True
    day, n = {x["c"]: x["d"] for x in R["etfs"]}, 0
    S = {r["c"]: r for k in ("buy", "sell", "buy5", "sell5") for r in R[k]}
    for f in (ROOT / "site/data/stocks").glob("*.json"):
        s = f.read_text(encoding="utf-8")
        if '"act"' not in s and f.stem not in S:
            continue
        J = json.loads(s)
        A = [a for a in J.get("active", []) if a["e"] in day]
        if J.get("act") and not R["stale"]:
            n += 1
            assert J["act"]["e"] == sum(a["d1"] or 0 for a in A if a["d"] == J["act"]["d"]), f.stem
        if f.stem in S:
            assert (S[f.stem]["l1"], S[f.stem]["l5"]) == (sum(a["d1"] or 0 for a in A), sum(a["d5"] or 0 for a in A)), f.stem
    print(f"  實際資料：投信那一行 {n} 檔、彙總 {len(S)} 檔都和個股表相符")
    return True


def check_files(html=HTML, readme=README):
    L = [x for x in readme.splitlines() if x.startswith(("python3 tests/test_iter149.py ", "- 第 149 輪"))]
    sha = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    return len(L) == 2 and f'app.js?v={sha(APP)}"' in html and f'stock.js?v={sha(STK)}"' in html and "都已出清的不列入" not in readme and not [w for w in WORDS if w in "".join(L)]


def test_all():
    for f in (check_rank, check_top, check_stock, check_page, check_card, check_real, check_files):
        assert f(), f.__name__


def test_contrast():
    if _node("console.log(1)") is None:
        return
    R = [("漏掉幾天前出清的", check_rank, EXP, "for d in days for (kind, c)", "for d in days[:2] for (kind, c)"), ("個股表同一種漏算", check_stock, EXP, "for d in p1 + p5 for", "for d in p1 for"), ("只看 5 日前", check_stock, EXP, "for d in p1 + p5 for", "for d in p5 for"),
         ("基準差一天", check_rank, EXP, '("d5", 6)', '("d5", 7)'), ("個股表基準差一天", check_stock, EXP, "dates[-6:-5]", "dates[-7:-6]"), ("剛收錄的也算", check_rank, EXP, "for k, i in ((\"d1\", 2), (\"d5\", 6)) if len(dates) >= i]", "for k, i in ((\"d1\", 2), (\"d5\", min(6, len(dates))))]"),
         ("零股標清", check_rank, EXP, '{"out": 1} if ("ST", c) not in held[last] else {}', '{"out": 1} if not now else {}'), ("沒收盤的也排", check_rank, EXP, 'if f["px"] and sign', "if sign"), ("沒有前 20 名", check_top, EXP, 'sign * f["a"] > 0)[:ACTIVE_TOP]', 'sign * f["a"] > 0)'),
         ("排序相反", check_top, EXP, 'sorted((-sign * f["a"], c)', 'sorted((sign * f["a"], c)'), ("不到半張也列", check_stock, EXP, 'if r["d1"] or r["d5"]:  ', "if True:  "), ("海外也列", check_stock, EXP, 'and c in tw and (kind, c) not in held[dates[-1]]', 'and (kind, c) not in held[dates[-1]]'),
         ("沒標清", check_stock, EXP, 'if p5 else None, "out": 1}', "if p5 else None}"), ("5 日沒換", check_page, APP, "buy: R.buy5, sell: R.sell5", "buy: R.buy, sell: R.sell"), ("沒記住", check_page, APP, "localStore('actSpan', null, v); ", ""), ("預設 5 日", check_page, APP, "localStore('actSpan', '1')", "localStore('actSpan', '5')"),
         ("舊資料也切換", check_page, APP, "${R.buy5 ? `", "${1 ? `"), ("張數讀錯", check_page, APP, "sgn(x.d1 ?? x.d5, 0)", "sgn(x.d1, 0)"), ("一檔也寫", check_page, APP, "r.e.length < 2 ? ''", "r.e.length < 1 ? ''"), ("增減顛倒", check_page, APP, "(x.d1 ?? x.d5) > 0", "(x.d1 ?? x.d5) < 0"),
         ("0.05 也算", check_page, APP, "x.w < 0.05", "x.w <= 0.05"), ("沒有權重也算", check_page, APP, "x.w != null && x.w < 0.05", "x.w < 0.05"), ("個股頁沒標清", check_card, STK, "a.out ? '<i class=\"al\">清</i>' : ''", "''")]
    for name, f, src, a, b in R:
        assert src.count(a) == 1, (name, src.count(a))
        try:
            ok = f(src.replace(a, b))
        except Exception:
            ok = False
        assert not ok, name
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    print(f"  反證 {len(R) + 2} 項都被擋下")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter149 全部通過")
