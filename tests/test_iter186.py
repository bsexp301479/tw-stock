"""第 186 輪：週月 K 開高低只用有成交的日子、自選頁引用終止上市公告、比較頁的主動 ETF 持有、網址編碼（R1102～R1105）。不連外、不連資料庫。"""
import json, subprocess, sys
from datetime import date as D, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter154 as T154
from test_iter48 import _grab
from twstock import export

EXP, STK, APP, CMP = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/stock.js", "site/app.js", "site/compare.js"))


def _node(js):
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def check_week(stk=STK):
    """一週五天：週一沒有成交、週三沒有成交 → 開高低只看有成交的三天；整週沒有成交 → 照舊一字線。"""
    A = T154.data(15); P = A["prices"]                    # 12/04（五）～12/24（四）；12/07 起是完整的一週
    i = P["d"].index("2026-12-14")
    for k, v in {"o": [0, 82, 0, 84, 83], "h": [0, 90, 0, 86, 85], "l": [0, 80, 0, 81, 82], "c": [0, 85, 0, 82, 84]}.items():
        P[k] = [60] * 15
        P[k][i:i + 5] = [x or None for x in v]
        P[k][i - 5:i] = [None] * 5
    r = T154.run(f"console.log(JSON.stringify(['週', '月'].map(m => aggregate({json.dumps(A)}, m, true).map(x => [x.d, x.o, x.h, x.l, x.c, x.nt]))))", stk)
    w = {x[0]: x[1:] for x in r[0]}
    return w["2026-12-14"] == [82, 90, 80, 84, False] and w["2026-12-07"] == [60, 60, 60, 60, True] and r[1][-1][1:] == [60, 90, 60, 60, False]


def test_week():
    assert check_week()
    a = "if (g.nt && !r.nt) { g.o = r.o; g.h = r.h; g.l = r.l; } else if (!r.nt) {"
    assert STK.count(a) == 1 and not check_week(STK.replace(a, "{"))


def test_ended():
    t = time(19, 35)
    rows = [("TWSE", "1", "甲", D(2026, 12, 20), t, "公告本公司股票終止上市"), ("TWSE", "1", "甲", D(2026, 10, 1), t, "舊的終止上市"), ("TWSE", "2", "乙", D(2026, 12, 20), t, "子公司停止買賣")]
    assert export.mn_ended([(m, c, n, d, h, s) for m, c, n, d, h, s in rows], D.max) == {"1": ["2026-12-20", "19:35", "公告本公司股票終止上市"]}
    assert 'mn_gone = mn_ended(mn_yr, date.max)' in EXP and 'gone[code]["m"] = [mn_gone[code][0], mn_gone[code][2]]' in EXP


def test_watch():
    G = {"1": {"n": "甲", "d": "2026-12-20", "m": ["2026-11-10", "公告<終止上市>"]}, "2": {"n": "乙", "d": "2026-12-20"}}
    r = _node("\n".join(_grab(APP, n) for n in ("esc", "fmt", "md", "GONE_OLD", "watchGone")) + f"""
const App = {{ latest: {{ date: '2026-12-24', gone: {json.dumps(G)} }} }}, holdLoad = () => ({{}});
console.log(JSON.stringify([['1', '2'], ['1'], ['2']].map(watchGone)));""")
    assert "下方沒有列公告的可能是減資" in r[0] and r[0].count("官方主旨原文") == 1 and "2026/11/10：「公告&lt;終止上市&gt;」" in r[0]
    assert "可能" not in r[1] and "這 1 個代號</span>" in r[1] and "代號，可能是減資" in r[2] and "官方主旨" not in r[2]


def test_act():
    act = [{"e": "00403A", "w": 0, "d": "2026-12-24", "out": 1}, {"e": "00415A", "w": 4.5, "d": "2026-12-24"}, {"e": "00988A", "w": .126, "d": "2026-12-23"}, {"e": "00991A", "w": .001, "d": "2026-12-24"}, {"e": "00992A", "w": None, "d": "2026-12-24"}]
    r = _node("\n".join(_grab(APP, n) for n in ("esc", "md")) + "\n" + _grab(CMP, "cmpAct") + f"""
const L = {{ date: '2026-12-24', stocks: {{ 1: 1, 2: 1 }} }}, S = [{{ c: '1', x: {{ active: {json.dumps(act)} }} }}, {{ c: '2', x: {{}} }}, {{ c: '0050', x: {{}} }}];
console.log(JSON.stringify([cmpAct(S, L, c => '名' + c), cmpAct(S.slice(2), L, c => c)]));""")
    assert '名1</b> 4 檔（<a href="#/etf/00415A/1" style="color:var(--blue)">00415A</a> 4.50%、<a href="#/etf/00988A/1" style="color:var(--blue)">00988A</a> 0.13%，12/23 的持股、' in r[0] and '>00991A</a> 不到 0.01%、' in r[0] and '>00992A</a> --）；<b>名2</b> 沒有' in r[0] and "00403A" not in r[0] and "0050" not in r[0] and r[1] == ""


def test_url():
    assert "location.hash.replace(/%2b/gi, '+')" in APP and "at = decodeURIComponent(arg || '')" in APP and "q = decodeURIComponent(code)" in STK


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
