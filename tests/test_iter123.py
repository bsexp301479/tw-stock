"""第 123 輪測試：債券 ETF 證交稅停徵延到 2036/12/31、主動式（D）自 2027/1/1 起、加掛外幣（C）同債券 ETF。執行：python3 tests/test_iter123.py"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter115 as T115

JS = T115.JS[:T115.JS.index("const S = {")] + r"""
(async () => { const o = {};
  for (const day of ['2026-12-31', '2027-01-01', '2036-12-31', '2037-01-01']) {
    const codes = ['00679B', '00687C', '00980D', '0050', '00981A', '00636K', '2882B'], T = open(Object.fromEntries(codes.map(c => [c, [1000, 1000]])), day);
    T.run(`Object.assign(App.latest.etfs.rows, { '00687C': { n: '國泰20年美債+櫃U', c: 20, ch: 0 }, '00980D': { n: '主動聯博投等入息', c: 20, ch: 0 }, '00981A': { n: '主動統一台股增長', c: 20, ch: 0 }, '00636K': { n: '國泰中國A50+U', c: 20, ch: 0 } });`);
    T.run(`${JSON.stringify(codes)}.forEach(c => App.watch.add(c)); saveWatch();`); T.store.set('tw.hold', JSON.stringify(Object.fromEntries(codes.map(c => [c, [1000, 1000]]))));
    o[day] = [];
    for (const c of codes) { await T.go('dt', c); const k = T.run('TL.dt.k');
      const [kd, tx] = T.run(`(() => { const V = holdCalc(App.latest, ['${c}'], holdLoad(), null, tlToday()), x = V.s.rows[0] || V.e.rows[0]; return [x.kd, x.tx.reduce((a, b) => a + b, 0)]; })()`);
      o[day].push([c, k, kd, Number(tx), T.head(c).includes('期限已過'), T.view.innerHTML.includes('停徵期限已過')]); }
    o.cap = T.run("holdCap(holdCalc(App.latest, ['0050'], holdLoad(), null, tlToday()), App.latest)").match(/證交稅：[^<]*/)[0]; }
  console.log(JSON.stringify(o)); })();
"""
CODES = ["00679B", "00687C", "00980D", "0050", "00981A", "00636K", "2882B"]


def want(active, over):
    kd = ["b", "b", "b" if active else "e", "e", "e", "e", "s"]
    tax = [0, 0, 0 if active else 20, 90, 20, 20, 180]
    return [[c, k, k, t, over and k == "b"] for c, k, t in zip(CODES, kd, tax)]


def run(app=T115.APP, tools=T115.TOOLS):
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"app": app, "tools": tools, "stk": T115.STK}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-400:]}


def ok(o):
    if "ERR" in o:
        return False
    for day, a, v in (("2026-12-31", False, False), ("2027-01-01", True, False), ("2036-12-31", True, False), ("2037-01-01", True, True)):
        if [r[:5] for r in o[day]] != want(a, v) or any(r[4] != r[5] for r in o[day]):
            return False
    return o["cap"] == "證交稅：股票 0.3%、存託憑證 0.1%、ETF 0.1%、債券 ETF 停徵（至 2036/12/31；主動式自 2027/1/1 起）。"


def test_rates():
    """試算頁與持股表的種類相同；D 在 2027/1/1 換成停徵；過期後才提醒；股票型主動 ETF、特別股不受影響。"""
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    o = run()
    assert ok(o), json.dumps(o, ensure_ascii=False, indent=1)


def test_contrast():
    if not shutil.which("node"):
        return
    bad = [("app", "/[BC]$/", "/B$/"), ("app", " || /D$/.test(c) && today >= TL_RULES.act", ""), ("app", " && today >= TL_RULES.act", ""), ("app", "today >= TL_RULES.act", "today > TL_RULES.act"),
           ("app", "/D$/.test(c)", "/[AD]$/.test(c)"), ("app", "kd = holdKind(c, x, e, today)", "kd = holdKind(c, x, e, '2026-01-01')"), ("tools", "2036-12-31", "2026-12-31"), ("tools", "act: '2027-01-01'", "act: '2027-01-02'")]
    src = {"app": T115.APP, "tools": T115.TOOLS}
    for f, a, b in bad:
        assert src[f].count(a) == 1, (a, src[f].count(a))
        assert not ok(run(**{f: src[f].replace(a, b)})), (f, a, b)


def test_files():
    assert T115.README.count("python3 tests/test_iter123.py ") == 1 and T115.README.count("- 第 123 輪債券 ETF 證交稅：") == 1
    assert "2026/12/31" not in T115.TOOLS and "2026-12-31" not in T115.TOOLS


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
