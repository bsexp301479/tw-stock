"""第 183 輪：收集最後兩行、缺口指令、check 的網站與備份、部署腳本、接近處置重新起算、有方向的排行（R1088～R1093）。不連外、不寫資料庫。"""
import json, os, subprocess, sys, tempfile
from datetime import date as D, datetime as T
from pathlib import Path
from types import SimpleNamespace as N
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock import export, health
from twstock.collectors import catchup

APP, EXP = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/app.js", "twstock/export.py"))
I = lambda s, d=D(2026, 12, 28), k="prices.TWSE": N(status=s, date=d, key=k, label="上市行情", reason=("none", "沒有資料"))
OK, PEN, ABN = health.OK, health.PENDING, health.ABNORMAL
L = lambda **k: catchup.last_lines(**{**dict(result="ok", items=[I(OK)], days=[D(2026, 12, 28)], n=10, undated=0, aux=[], gap=None, offline=False, export="done", data_date=D(2026, 12, 28)), **k})


def test_last_lines():
    assert L() == ["✅ 12/28 收集齊全（近 10 個交易日）", "🌐 網站檔案已更新到 12/28，可以部署"]
    assert L(items=[I(PEN)], result="pending")[0].startswith("⏳ 12/28 還有 1 項尚未公布")
    assert L(items=[I(ABN)], undated=1, result="abnormal")[0].startswith("❌ 12/28 有 2 項沒有收到")
    assert L(items=[I(ABN)], result="abnormal", offline=True)[0].startswith("❌ 連不上網路")
    assert "缺口" in L(gap=D(2026, 12, 1), result="abnormal")[0]
    a, b = L(export="failed", result="abnormal")
    assert a == "✅ 12/28 收集齊全，但匯出失敗" and "先不要部署" in b
    assert L(aux=["notices"])[0].endswith("另有 1 項附屬資料失敗（見上方 ⚠️），下次執行會再試")
    x = L(items=[I(ABN, D(2026, 12, 21)), I(OK)], result="abnormal")
    assert x[0].startswith("❌ 近 10 個交易日有 1 項沒有收到") and x[1].endswith("可以部署；之後補齊了要再部署一次")
    assert L(days=[], n=0, items=[], export="same")[1] == "🌐 網站檔案沒有變動" and "可以部署" not in L(export="held")[1] + L(export="off")[1]


def test_gap_fix():
    assert health.gap_fix(D(2026, 10, 5), D(2026, 11, 2)).endswith("collect --catch-up --days 23")
    assert health.gap_fix(D(2026, 9, 21), D(2026, 11, 2)).endswith("--days 30")
    s = health.gap_fix(D(2026, 8, 3), D(2026, 11, 2))
    assert "history --start 2026-08-03" in s and "--days 30" in s and "twstock export" in s


def test_check():
    late, early = {"at": T(2026, 12, 25, 3, 46)}, {"at": T(2026, 12, 28, 18)}
    it = [I(PEN), I(PEN, k="prices.TPEx")]
    assert health.problem_lines(it, late) == ["⏳ 2026-12-28 還沒執行收集（最後一次 12/25 03:46），請執行 python3 -m twstock collect --catch-up"]
    assert len(health.problem_lines(it, early)) == 2 == len(health.problem_lines(it))
    assert any(x.startswith("❌") for x in health.problem_lines([I(ABN, D(2026, 12, 24)), *it], late))      # 異常不會被合併掉
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); now = T(2026, 12, 28, 23)
        assert [x[:2] for x in health.site_lines(D(2026, 12, 28), now, t / "x.json", t)] == ["⚠️", "⚠️"]
        (t / "x.json").write_text(json.dumps({"date": "2026-12-24", "status": {"exported_at": "2026-12-26T00:45:00+08:00"}}))
        (t / "TwStock_20261225_142400.bak").write_bytes(b"1"); (t / "TwStock_before_round5.bak").write_bytes(b"1")
        a, b = health.site_lines(D(2026, 12, 24), now, t / "x.json", t)
        assert "12/26 00:45 匯出" in a and "2026/12/25（3 天前），共 1 份" in b and b.startswith("💾")
        assert "請執行 python3 -m twstock export" in health.site_lines(D(2026, 12, 28), now, t / "x.json", t)[0]
        assert "超過 7 天" in health.site_lines(None, T(2027, 1, 2), t / "x.json", t)[1] and "超過" not in health.site_lines(None, T(2027, 1, 1), t / "x.json", t)[1]


def test_deploy():
    """假的 npx、連不上的網址：預設不部署；匯出沒有完成時停下。不會真的部署。"""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); (t / "scripts/mac").mkdir(parents=True); (t / "site/data/stocks").mkdir(parents=True)
        p = t / "scripts/mac/deploy.command"; p.write_bytes((ROOT / "scripts/mac/deploy.command").read_bytes())
        (t / "site/index.html").write_text("x"); npx = t / "npx"; npx.write_text('#!/bin/bash\necho "FAKE $*"\n'); npx.chmod(0o755)
        st, la = t / "site/data/stocks/1.json", t / "site/data/latest.json"
        st.write_text("{}"); la.write_text(json.dumps({"date": "2026-12-24", "status": {"exported_at": "2026-12-26T00:45"}}))
        run = lambda a: subprocess.run(["bash", str(p)], input=a, capture_output=True, text=True, timeout=60,
                                       env={**os.environ, "URL": "http://127.0.0.1:9", "NPX": str(npx), "WAIT": "0"})
        os.utime(st, (1, 1)); os.utime(la, (2, 2))
        r = run("\n"); assert r.returncode == 0 and "沒有部署" in r.stdout and "FAKE" not in r.stdout and "資料日 2026-12-24" in r.stdout and "線上：讀不到" in r.stdout
        r = run("y\n"); assert r.returncode == 0 and "FAKE wrangler pages deploy" in r.stdout
        os.utime(st, (3, 3)); r = run("y\n"); assert r.returncode == 1 and "匯出沒有完成" in r.stdout and "FAKE" not in r.stdout
        la.write_text("{"); os.utime(la, (4, 4)); r = run("y\n"); assert r.returncode == 1 and "FAKE" not in r.stdout and "網站檔案有問題" in r.stdout
    assert os.access(ROOT / "scripts/mac/deploy.command", os.X_OK)


def test_date_old():
    """QA183-1：最新一天只有上市行情（先不匯出）時補舊日期：仍然不匯出，不寫可以部署。QA183-2：check 不叫人匯出。"""
    import test_iter03 as t3
    w = t3.World(D(2026, 10, 30)); w.publish(t3.FIRST_DAY)
    t3.run_world(w, t3.T(11, 2, 22, 30)); rc, out = t3.run_world(w, t3.T(11, 2, 22, 40), date_=D(2026, 10, 20))
    assert "網站檔案已更新到 11/02，可以部署" in out, out[-300:]
    w = t3.World(D(2026, 10, 30)); w.publish(t3.FIRST_DAY, "dailyQuotes")
    t3.run_world(w, t3.T(11, 2, 22, 30)); n = w.exports
    rc, out = t3.run_world(w, t3.T(11, 2, 22, 40), date_=D(2026, 10, 20))
    assert w.exports == n and "先不匯出" in out.splitlines()[-1] and "可以部署" not in out, out[-300:]
    src = (ROOT / "twstock/health.py").read_text(encoding="utf-8")
    assert 'snap["prices.TWSE"].items() if r.n} & {d for d, r in snap["prices.TPEx"]' in src


def test_watch_reset():
    """執行 export.py 裡那一段原始碼：處置公告日（含）以前的注意不計。"""
    a = EXP.index("    watch_notes, disposed = "); b = EXP.index("    events = defaultdict(list)", a)
    days = [D(2026, 12, d) for d in range(1, 25)]
    rows = [("A", "notice", d, "x") for d in days[:12]] + [("A", "disposal", days[9], "")] + [("B", "notice", d, "x") for d in days[:12]] + [("C", "disposal", days[3], "")]
    from collections import defaultdict
    import textwrap
    ns = {"defaultdict": defaultdict, "cur": N(execute=lambda *a: rows), "watch_days": days, "latest_date": days[-1], "clauses": lambda r: {1}}
    exec(textwrap.dedent(EXP[a:b]), ns)
    w = ns["watch_notes"]
    assert sorted(w["A"]) == days[10:12] and len(w["B"]) == 12 and not w["C"]


def test_rank_sign():
    line = next(x for x in APP.split("\n") if x.startswith("  const signed = "))
    js = "for (const [by, dir] of [['t+', -1], ['t-', 1], ['p-', 1], ['tv', -1], ['pe', 1]]) { " + line + " console.log(by, [5, 0, -5].filter(way).join()); }"
    o = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30).stdout.split("\n")
    assert o[:5] == ["t+ 5", "t- -5", "p- -5", "tv 5,0,-5", "pe 5,0,-5"], o
    assert APP.count("&& way(s[field]))") == 1 == APP.count("&& way(x[field]))") and "目前沒有符合的股票。</p>' : table}" in APP
    assert "處置過的股票，次數從上一次處置公告後重新起算" in APP


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
