"""第 203 輪測試：休市週的那幾天、收集指令擋下未來日期、安裝腳本檢查 Python 版本。
用法：python3 tests/test_iter203.py"""
import argparse
import contextlib
import io
import os
import subprocess
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
from test_iter52 import _grab, _node  # noqa: E402

from twstock import __main__ as M  # noqa: E402

APP = (ROOT / "site/app.js").read_text(encoding="utf-8")
SH = (ROOT / "scripts/mac/setup.sh").read_text(encoding="utf-8")
PRE = "const App = {};\n" + "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "cls", "md")) + "\nconst spark = () => '', minibars = () => '', ycls = cls, yi = String;\n"


def _cut(app):
    return "App.wkCut = " + app.split("App.wkCut = ", 1)[1].split("\n};", 1)[0] + "\n};\n"


def check_cut(app=APP):
    o = _node(PRE + _cut(app) + """
const W = ['2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'], go = (dates, nd, d) => { App.latest = { dates, nd, date: dates.at(-1) }; return App.wkCut(d || dates.at(-1)); };
console.log(JSON.stringify([go(W, '2026-12-28'), go(W, '2026-12-25'), go([...W, '2026-12-25'], '2026-12-28'), go(W, null), go(W, '2026-12-28', '2026-12-23'), go(W.slice(0, 3), '2026-12-28'), go(W.slice(2), '2026-12-28'),
  go(['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31'].reduce((a, d) => [...a, d], [...W]), '2027-01-04'), (() => { App.latest = { date: '2026-12-24' }; return App.wkCut('2026-12-24'); })()]));""")
    return o is None or o == [[4, "12/21～12/24（4 日）"], None, None, None, None, None, None, [4, "12/28～12/31（4 日）"], None]


def check_cards(app=APP):
    """指數：從那一週前的最後收盤起算；法人：那幾天相加；資料日比較舊的卡不寫。"""
    o = _node(PRE + _grab(app, "indexCard") + "\n" + _grab(app, "instiCard") + """
App.latest = { date: 'd' }; App.wkCut = d => d === 'd' ? [4, 'W'] : null;
const t = h => h.replace(/<[^>]*>/g, '').split('\\n').map(s => s.trim()).filter(s => /^(近 5 日|W)/.test(s)).join('|'), x = date => ({ date, from: 'd', c: 1, ch: 1, p: 1, s: [1, 50, 100, 1, 1, 1, 110] }).valueOf();
const I = date => instiCard({ date: 'd', insti: {}, insti_official: { date, d: ['d', 'd'], t: [9, 1, 2, 3, 4, 5], f: [9, 5, 1, 1, 1, 1], fs: 1 } });
console.log(JSON.stringify([indexCard(x('d'), 'a').replace(/<[^>]*>/g, '').match(/近 5 日.*%/)[0], t(I('d')), indexCard(x('c'), 'a').includes('W '), t(I('c'))]));""")
    return o is None or o == ["近 5 日 +120.00%W +10.00%", "近 5 日合計 +15.0億（外資 +9.0億）|W合計 +14.0億（外資 +4.0億）", False, "近 5 日合計 +15.0億（外資 +9.0億）"]


def check_hold(app=APP):
    return "W = App.wkCut?.(o.D[20])" in app and "${R(5)}、${W ? R(...W) + '、' : ''}${R(20)}" in app


def _cmd(argv, now=datetime(2027, 1, 4, 22)):
    """回傳 (結束碼, 印出的字, 有沒有往下執行)。"""
    ran = []
    out = io.StringIO()
    p = argparse.Namespace
    with contextlib.redirect_stdout(out), mock.patch.object(M, "tw_now", lambda: now), \
            mock.patch("twstock.collectors.catchup.run", lambda **k: ran.append(k) or 0), \
            mock.patch("twstock.collectors.history.run_history", lambda *a, **k: ran.append(a) or True), \
            mock.patch("twstock.db.acquire_lock", lambda: 1), mock.patch("twstock.db.release_lock", lambda x: None):
        a = {"days": None, "date": None, "catch_up": False, "no_revenue": False, "no_export": False, "notify": False, "only": None, "force": False, "delay": 0, "start": None, "end": None}
        rc = (M.cmd_history if "start" in argv else M.cmd_collect)(p(**{**a, **argv}))
    return rc, out.getvalue(), len(ran)


def check_cli():
    bad = _cmd({"date": date(2027, 12, 28)})
    his = _cmd({"start": date(2027, 10, 1)})
    rev = _cmd({"start": date(2026, 12, 1), "end": date(2026, 11, 1)})
    ok = [_cmd({"date": date(2026, 12, 28)}), _cmd({"date": date(2027, 1, 4)}), _cmd({"catch_up": True}), _cmd({"start": date(2027, 1, 4)}), _cmd({"start": date(2027, 1, 1), "end": date(2027, 1, 10), "only": ["news"]})]
    return (bad[0] == 1 and bad[2] == 0 and "2027-12-28 還沒到" in bad[1] and his[0] == rev[0] == 1 and his[2] == rev[2] == 0 and "晚於 --end 2026-11-01" in rev[1]
            and all(x[0] == 0 and x[2] == 1 for x in ok))


def check_setup(sh=SH):
    """只執行版本檢查那一段；用假的 python3。舊版 → 說明並結束；新版 → 往下。"""
    if not os.path.exists("/bin/bash"):
        return True
    part = sh.split("PY=python3\n", 1)[1].split("\nif [ ! -d .venv ]", 1)[0]
    out = []
    with tempfile.TemporaryDirectory() as t:
        for code, venv in ((None, 0), (1, 0), (0, 0), (1, 1), (None, 1)):
            f = Path(t, ".venv/bin/python" if venv else "python3")
            f.parent.mkdir(parents=True, exist_ok=True)
            if code is None:                      # 沒有安裝，或 .venv 的連結失效（QA203-1、2）
                f.unlink(missing_ok=True)
            else:
                f.write_text(f'#!/bin/bash\n[ "$1" = -V ] && echo "Python 3.x" && exit 0\nexit {code}\n')
                f.chmod(0o755)
            r = subprocess.run(["/bin/bash", "-c", "set -e\nPY=python3\n" + part + "\necho 往下"], cwd=t, env={"PATH": t}, capture_output=True, text=True)
            out.append((r.returncode, "需要 Python 3.10" in r.stdout, "往下" in r.stdout, "移走" in r.stdout and not r.stderr))
    return out == [(1, True, False, False), (1, True, False, False), (0, False, True, False), (1, True, False, True), (1, True, False, True)]


def test_all():
    for f in (check_cut, check_cards, check_hold, check_cli, check_setup):
        assert f(), f.__name__


def test_contrast():
    for name, f, s, a, b in [("還沒過完也寫", check_cut, APP, "L.nd && wk(L.nd) > wk(L.date) && ", ""), ("滿 5 天也寫", check_cut, APP, "n < 5 && ", ""), ("少算一天", check_cards, APP, "x.s.at(-1 - k) - 1) * 100", "x.s.at(-k) - 1) * 100"),
                             ("法人多算一天", check_cards, APP, "x[k].slice(-n)", "x[k].slice(-n - 1)")]:
        assert s.count(a) == 1, (name, s.count(a))
        assert not f(s.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
