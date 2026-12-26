"""第 211 輪測試：列表的市值小數位和個股頁一致（R1222）、沒有備份時補歷史與密碼說明（R1223～R1226）。純函式，不連網、不連資料庫。
執行：python3 tests/test_iter211.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter52 import _grab, _node  # noqa: E402

APP, STK, README, ENV = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/app.js", "site/stock.js", "README.md", ".env.example"))
CASES = [3.64, 4.55, 50.1, 99.94, 99.96, 100, 1234.5]


def check_mc(app=APP):
    """排行、選股、比較頁共用的市值欄，和個股頁 mcTxt 在 100 億上下的寫法相同。"""
    m = re.search(r"mc: \['市值', x => x\.mc, (v => .*?)\],", app)
    o = _node(_grab(app, "fmt") + f"\nconst f = {m[1]}; console.log(JSON.stringify({CASES}.map(f)));")
    return o is None or o == ["3.6億", "4.6億", "50.1億", "99.9億", "100.0億", "100億", "1,235億"] or o


def check_steps(readme=README):
    """補歷史的清單：先 collect，events 在 history 之後、同一起日且不可略過，最後 export；指令參數都存在。"""
    from twstock.collectors.history import ALL_DATASETS  # noqa: F401
    t = readme.split("### 沒有備份時補歷史")[1].split("\n- 時間是")[0]
    c = re.findall(r"^\| \d \| `(.*?)`", t, re.M)
    d = set(re.findall(r"--start (\S+)", " ".join(c)))
    return (len(c) == 8 and c[0] == "collect --catch-up" and c[1].startswith("history") and c[2].startswith("events") and c[-1] == "export"
            and len(d) == 1 and "不可略過" in t and "mopsov" in readme.split("- 時間是")[1][:400])


def check_pw(readme=README, env=ENV):
    return all("不要用" in s and "$" in s.split("不要用")[1][:12] and ";" in s.split("不要用")[1][:20] for s in (readme.split("## 日常使用")[0], env))


def test_all():
    for f in (check_mc, check_steps, check_pw):
        assert f() is True, (f.__name__, f())


def test_contrast():
    for f, s, a, b in ((check_mc, APP, "fmt(v, v >= 100 ? 0 : 1) + '億'", "fmt(v, 0) + '億'"),
                       (check_steps, README, "| 3 | `events --start 2026-01-02`", "| 3 | `events --start 2026-02-02`"),
                       (check_pw, README, "不要用 `$`", "可以用 `$`")):
        assert s.count(a) >= 1, a
        assert f(s.replace(a, b)) is not True, a


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
