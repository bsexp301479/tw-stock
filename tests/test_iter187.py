"""第 187 輪：數字格式物件重用、停止交易股票引用減資與面額變更公告、單季營收是負數的說明（R1106～R1108）。不連外、不連資料庫。"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter48 import _grab
from twstock import export

EXP, STK, APP = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/stock.js", "site/app.js"))


def _node(js):
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]
    return json.loads(r.stdout)


def test_fmt():
    """新寫法和 toLocaleString 逐字相同（含 0、-0、負數、字串、NaN、不同小數位交錯呼叫）。"""
    a = APP.index("const fmt = "); b = APP.index("const psgn = ")
    r = _node(APP[a:b] + """
const old = (n, d = 0) => n == null || isNaN(n) ? '--' : Number(n).toLocaleString('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d }).replace(/^-(?=[0.]+$)/, '');
const oldP = n => n == null || isNaN(n) ? '--' : Number(n).toLocaleString('zh-TW', { maximumFractionDigits: 2 });
const V = [null, undefined, NaN, 0, -0, '12.5', 'x', '', 1e12, -1e-9, .005, 1.005, -0.04, 1 / 3]; for (let i = 0; i < 3000; i++) V.push((Math.sin(i) * 10 ** (i % 9)));
let bad = 0; for (const v of V) { for (const d of [0, 1, 2, 3, 4, undefined]) bad += fmt(v, d) !== old(v, d); bad += pfmt(v) !== oldP(v); }
console.log(JSON.stringify([bad, V.length]));""")
    assert r == [0, 3014], r


def test_swap():
    f = export.mn_swap
    A, B = ("2026-12-14", "公告本公司減資換發股票作業計畫"), ("2026-11-12", "公告本公司減資換股基準日")
    assert f([A, B], "2026-12-09", []) == [*A, 1]
    assert f([A], "2026-12-09", []) is None                                      # 最後成交日以後才公告
    assert f([A, B], "2026-12-09", [{"t": "減", "d": "2026-12-19"}]) is None and f([A, B], "2026-12-09", [{"t": "調", "d": "2026-12-19"}]) is None
    assert f([A, B], "2026-12-09", [{"t": "減", "d": "2026-03-02"}, {"t": "息", "d": "2026-12-01"}]) == [*A, 1]     # 公告以前的事件不算
    assert f([("2026-11-12", "代子公司公告減資換股"), ("2026-11-12", "註銷限制員工權利新股減資換發")], "2026-12-09", []) is None
    assert "gone.keys() & gone_ev.keys() - mn_gone.keys()" in EXP and "timedelta(days=59)" in EXP


def test_watch():
    G = {"1": {"n": "甲", "d": "2026-12-20", "m": ["2026-11-10", "公告終止上市"]}, "2": {"n": "乙", "d": "2026-12-16", "m": ["2026-12-23", "公告面額變更", 1]}}
    r = _node("\n".join(_grab(APP, n) for n in ("esc", "fmt", "md", "GONE_OLD", "watchGone")) + f"""
const App = {{ latest: {{ date: '2026-12-24', gone: {json.dumps(G)} }} }}, holdLoad = () => ({{}});
console.log(JSON.stringify([['1'], ['2']].map(watchGone)));""")
    assert "（官方主旨原文）" in r[0] and "「公告面額變更」（官方主旨原文，不代表恢復交易的日期）" in r[1]
    assert "App.latest.gone?.[code]?.m?.[2] ? [App.latest.gone[code].m[0], '', App.latest.gone[code].m[1], false]" in STK and "L[0] % 100 === 1 ? '兩個都是官方值' : '單季是本季累計減上一季累計'" in STK


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
