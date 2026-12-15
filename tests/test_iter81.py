"""第 81 輪（不連網、不連資料庫）：check 顯示證交所指數漏收（F81-1，F51-延伸e）。
列數由 sqlite 執行 health.py 裡同一句 COUNT … GROUP BY 得到；OBJECT_ID 由包裝回答。改前程式由現行原始碼拿掉本輪 5 處重建，
同一份假資料跑改後、改前兩份來比對。檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。
README 測試清單、說明與輪次紀錄那 3 行是另一份 diff（等第 80 輪套用後才套），所以有才檢查（R393）。

  python3 tests/test_iter81.py
"""
import contextlib
import hashlib
import io
import re
import shlex
import sqlite3
import sys
import types
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import __main__ as cli, db, health  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

_mut, WORDS = T52._mut, T62.WORDS | T75.WORDS
HEA, README, ITER = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/health.py", "README.md", "docs/iterations/README.md"))
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_C, NEW_C = "9ad637c8", "00667f9a"     # health.py 改前、改後（sha1 前 8 碼）

# ─── 逐字（02-pm.md 二之一、二之二）──────────────────────────────────────
Q_OBJ = "SELECT OBJECT_ID('twse_index')"
Q_CNT = "SELECT trade_date, kind, COUNT(*) FROM twse_index WHERE trade_date BETWEEN ? AND ? GROUP BY trade_date, kind"
NO_TABLE = "證交所指數：尚未建立資料表，請執行一次 python3 -m twstock setup-db"
SIG = ("balance=None, profile=None, tidx=None) -> tuple:", "balance=None, profile=None) -> tuple:")
CALL = ("dt=dt, tidx=tidx, balance=balance, profile=profile)", "dt=dt, balance=balance, profile=profile)")
REPORT = '''    tl = tidx_line(tidx, days, snap["index.TAIEX"]) if tidx is not None else None
    if tl:
        out.append(tl)                                                          # 第 81 輪：只顯示，不算異常
'''
LOAD = "        tidx = tidx_state(cur, start, days[-1])                     # 第 81 輪\n"
README_51 = "新表不在 `check` 的資料集表格裡（R87），第 81 輪起漏收時 `check` 另印一行 ⚠️"
README_T = "python3 tests/test_iter81.py                     # 第 81 輪測試（check 顯示證交所指數漏收）"
README_R = ("- 第 81 輪 check 顯示證交所指數漏收：`check` 範圍內已有加權指數、但 `twse_index` 的價格指數或報酬指數少於近 20 個有資料日中位數 80% 的日子，"
            "另印一行 ⚠️，寫出日期、列數與補抓指令；沒有漏收時不印，不算異常，回傳碼、通知與網站狀態不變。這種漏收 `collect --catch-up` 不會自動補，"
            "要照指令執行 `history … --only index --force`（會用官方值覆寫那幾天的加權指數，先 `backup`）再 `export`。補抓時仍印「MI_INDEX 找不到…表或欄位不符」"
            "表示官方改了表格，要改解析程式；官方一次減少兩成以上的指數時會提示約 10 個交易日，之後消失。不新增或修改資料表、不發外部請求、不改匯出格式與網站。")
ITER_H = "- 第 81 輪（2026-12-14 自動模式照傾向選 F51-延伸e check 顯示證交所指數漏收，五角色）。"


def line(*parts, a, b):
    """預期的一行；parts = (表名, 中位數, 日期與列數)，a、b = 指令起訖。"""
    return ("⚠️  證交所指數漏收：" + "；".join(f"{n}（中位數 {m} 列）{t}" for n, m, t in parts) + f"。下次收集不會自動補，請執行 python3 -m twstock history --start {a} --end {b} "
            "--only index --force，再執行 python3 -m twstock export")


def _seg(src):
    return src[src.index("def tidx_state("):src.index("def revenue_counts(")]


def to_old(src):
    """改前的 health.py：拿掉 5 處。"""
    src = src.replace(_seg(src), "")
    for new, old in (SIG, CALL, (REPORT, ""), (LOAD, "")):
        assert src.count(new) == 1, new
        src = src.replace(new, old)
    return src


def _mod(src):
    m = types.ModuleType("twstock.health")
    m.__file__, m.__package__ = health.__file__, "twstock"
    exec(compile(src, "health.py", "exec"), m.__dict__)
    return m


OLD = _mod(to_old(HEA))


# ─── 假資料 ────────────────────────────────────────────────────────────
NOW = datetime(2026, 12, 14, 23, 0)
DAYS = health.due_days(NOW, 20, t3.CLOSED)
LAST = DAYS[-1]
FULL = {"P": 56, "R": 47}
KW = {"revenue": {(2026, 10): 1980, (2026, 11): 1980}, "profile": (True, [("TWSE", LAST, 1080), ("TPEx", LAST, 890)])}


class Cur:
    """twse_index 用 sqlite 真的執行；其他 SQL 交給 test_iter03 的假資料庫（只有 run_check 用到）。"""

    def __init__(self, put=lambda d, k, n: n, days=DAYS, exists=True, other=None):
        self.c, self.exists, self.other, self.log = sqlite3.connect(":memory:").cursor(), exists, other, []
        if exists:
            self.c.execute("CREATE TABLE twse_index (trade_date TEXT, kind TEXT, index_name TEXT, UNIQUE (trade_date, kind, index_name))")
            self.c.executemany("INSERT INTO twse_index VALUES (?, ?, ?)", [(str(d), k, f"指數{i}") for d in days for k in FULL for i in range(put(d, k, FULL[k]))])

    def execute(self, sql, *a):
        if "twse_index" not in sql:
            self.r = self.other.cursor().execute(sql, *a).fetchall() if "OBJECT_ID" not in sql else [(None,)]
            return self
        self.log.append((sql, a))
        self.r = [(1 if self.exists else None,)] if "OBJECT_ID" in sql else [(date.fromisoformat(d), *x) for d, *x in self.c.execute(sql, [str(v) for v in a]).fetchall()]
        return self

    def fetchone(self):
        return self.r[0] if self.r else None

    def fetchall(self):
        return self.r


def report(m, put=lambda d, k, n: n, *, days=DAYS, exists=True, taiex=None, skip=(), now=NOW):
    """改前、改後各跑一次 check_report：(多出的一行或 None, 回傳碼, 全文)；回傳碼不同、多超過一行、其他行有變都直接失敗。"""
    cur = Cur(put, exists=exists)
    st = m.tidx_state(cur, DAYS[0], DAYS[-1])
    snap = t3._full_snapshot(DAYS, skip)          # 和 run_check 相同：一律載入 20 天，days 只是要顯示的日子
    if taiex is not None:
        snap["index.TAIEX"] = {d: r for d, r in snap["index.TAIEX"].items() if d in taiex}
    state = {"alerts_at": datetime(2026, 12, 14, 19), "events_to": LAST, "revenue_on": LAST}
    a = OLD.check_report(days, snap, now, state, t3.CLOSED, **KW)
    b = m.check_report(days, snap, now, state, t3.CLOSED, **KW, tidx=st)
    assert m.check_report(days, snap, now, state, t3.CLOSED, **KW) == a, "不傳 tidx 時要和改前相同"
    assert a[1] == b[1], "回傳碼"
    A, B = a[0].split("\n"), b[0].split("\n")
    if A == B:
        return None, b[1], b[0]
    i = next(i for i, x in enumerate(B) if i >= len(A) or x != A[i])
    assert B[:i] + B[i + 1:] == A, "剛好多一行，其他行不變"
    assert B[i - 1].startswith("公司基本資料：") and B[i + 1].startswith("月營收 "), "位置"
    return B[i], b[1], b[0]


def drop(days, kinds="PR", n=0):
    return lambda d, k, full: n if d in days and k in kinds else full


md = lambda d: f"{d:%m/%d}"


# ─── 檢查（回傳 True；不符時 False 或 AssertionError）──────────────────────────
def check_src(src=HEA):
    """驗收 1、18：位置與逐字；改前整檔雜湊只在檔案等於本輪版本時比對，之後的輪次改 health.py 不受影響。"""
    was = to_old(src)
    assert "tidx" not in was and "twse_index" not in {s.key.split(".")[0] for s in health.SPECS}
    assert src.index(REPORT) == src.index("    rev = revenue_status(now.date(), revenue,") - len(REPORT)
    assert re.search(r"        profile = profile_state\(cur\)[^\n]*\n" + re.escape(LOAD), src) and "\n\n\n" + _seg(src) + "def revenue_counts(" in src
    return SHA(src) != NEW_C or SHA(was) == OLD_C


def check_quiet(src=HEA):
    """驗收 2、3、10、12：正常、官方增減 3 個、整天沒收都不印；正常、待補、異常三種既有狀態的回傳碼 0、0、1，有漏收時也一樣。"""
    m, hole = _mod(src), {("insti.TWSE", LAST)}
    for put in (lambda d, k, n: n, lambda d, k, n: n + 3 * (d >= DAYS[10]), lambda d, k, n: n - 3 * (d >= DAYS[10]), lambda d, k, n: n - 3 * (d == LAST)):
        assert report(m, put)[0] is None
    for skip, now, rc, word in ((), NOW, 0, "無異常"), (hole, NOW.replace(hour=21), 0, "尚未公布"), (hole, NOW, 1, "❌ 異常"):
        for put, shown in ((drop(()), False), (drop([LAST]), True)):
            got = report(m, put, skip=skip, now=now)
            assert (got[0] is not None, got[1]) == (shown, rc) and word in got[2]
    got = report(m, drop([LAST]), taiex=DAYS[:-1], skip={("prices.TWSE", LAST)})          # 整天沒收：加權指數也沒有
    return got[0] is None and got[1] == 1 and "❌" in got[2]


def check_text(src=HEA):
    """驗收 5～9、15：兩表、單表、部分寫入、門檻邊界、起訖、8 天與 9 天、空表。"""
    m = _mod(src)
    say = lambda put: report(m, put)[0]
    P, R = ("價格指數", 56), ("報酬指數", 47)
    t = lambda ds, n=0: "、".join(f"{md(d)} {n} 列" for d in ds)
    d5 = DAYS[5]
    assert say(drop([LAST])) == line((*P, t([LAST])), (*R, t([LAST])), a=LAST, b=LAST)
    assert say(drop([LAST], "R")) == line((*R, t([LAST])), a=LAST, b=LAST) and say(drop([LAST], "P")) == line((*P, t([LAST])), a=LAST, b=LAST)
    assert say(drop([d5], "R", 20)) == line((*R, t([d5], 20)), a=d5, b=d5)
    for k, lab, ok in (("P", P, 45), ("R", R, 38)):
        assert say(drop([d5], k, ok)) is None and say(drop([d5], k, ok - 1)) == line((*lab, t([d5], ok - 1)), a=d5, b=d5)
    two = lambda d, k, n: 0 if (d, k) in ((DAYS[3], "R"), (DAYS[9], "P")) else n
    assert say(two) == line((*P, t([DAYS[9]])), (*R, t([DAYS[3]])), a=DAYS[3], b=DAYS[9])
    assert say(drop(DAYS[4:12], "P")) == line((*P, t(DAYS[4:12])), a=DAYS[4], b=DAYS[11])
    assert say(drop(DAYS[4:13], "P")) == line((*P, t(DAYS[5:13]) + " 等 9 天"), a=DAYS[4], b=DAYS[12])
    return say(drop(DAYS)) == line(("價格指數", 0, t(DAYS[-8:]) + " 等 20 天"), ("報酬指數", 0, t(DAYS[-8:]) + " 等 20 天"), a=DAYS[0], b=LAST)


def check_cut(src=HEA):
    """驗收 11、13：官方一次砍到 30 列，第 1、10 天印、第 11 天不印；只看範圍內的日子，中位數仍用 20 天。"""
    m = _mod(src)
    for n, shown in (1, True), (10, True), (11, False):
        assert (report(m, drop(DAYS[-n:], "P", 30))[0] is not None) == shown, n
    d5 = DAYS[-5:]
    assert report(m, drop(DAYS[:15]), days=d5)[0] is None                                  # 範圍外漏收
    return report(m, drop(DAYS[-4:], "P", 30), days=d5)[0] == line(("價格指數", 56, "、".join(f"{md(d)} 30 列" for d in d5[1:])), a=d5[1], b=LAST)


def check_table(src=HEA):
    """驗收 14、16：資料表不存在時只查一次、只印 setup-db；存在時就是那兩句 SQL，參數是起訖。"""
    m, cur, none = _mod(src), Cur(), Cur(exists=False)
    ok, got = m.tidx_state(cur, DAYS[2], DAYS[7])
    assert ok is True and cur.log == [(Q_OBJ, ()), (Q_CNT, (DAYS[2], DAYS[7]))] and {k: {d: r.n for d, r in v.items()} for k, v in got.items()} == {k: dict.fromkeys(DAYS[2:8], n) for k, n in FULL.items()}
    assert m.tidx_state(none, DAYS[0], LAST)[0] is False and none.log == [(Q_OBJ, ())]
    return report(m, exists=False)[:2] == (NO_TABLE, 0)


def _run_check(m, n, put, exists=True):
    w = t3.World(t3.D(10, 30))
    now = t3.T(10, 31, 12)
    cur, buf = Cur(put, health.due_days(now, 30, t3.CLOSED), exists, t3.FakeConn(w)), io.StringIO()
    with t3.env(w), mock.patch.object(db, "connect", lambda: types.SimpleNamespace(cursor=lambda: cur, close=lambda: None)), \
            mock.patch.object(m, "load_snapshot", w.snapshot), contextlib.redirect_stdout(buf):
        rc = m.run_check(n, now)
    assert w.requests == [] and w.merges == []
    return rc, buf.getvalue(), cur.log


def check_run(src=HEA):
    """驗收 2、13、16、17：run_check 整個跑一次；20 天與 --days 5 都查 20 天；其他輸出和改前相同。"""
    m, now = _mod(src), t3.T(10, 31, 12)
    d20 = health.due_days(now, 20, t3.CLOSED)
    put = drop([d20[2], d20[-1]], "R")
    for n, days in (20, [d20[2], d20[-1]]), (5, [d20[-1]]):
        want = line(("報酬指數", 47, "、".join(f"{md(d)} 0 列" for d in days)), a=days[0], b=days[-1])
        rc0, old, log0 = _run_check(OLD, n, put)
        rc, new, log = _run_check(m, n, put)
        assert log0 == [] and log == [(Q_OBJ, ()), (Q_CNT, (d20[0], d20[-1]))] and rc == rc0 == 0 and new.count(want + "\n") == 1 and new.replace(want + "\n", "") == old
        assert _run_check(m, n, drop(()))[:2] == (rc0, old)
    rc, new, log = _run_check(m, 20, put, exists=False)
    return rc == 0 and new.count(NO_TABLE + "\n") == 1 and log == [(Q_OBJ, ())]


def check_cmd(src=HEA):
    """驗收 8、19：提示裡的兩個指令交給 __main__ 解析（換掉執行的函式，不真的執行）。"""
    s = report(_mod(src), lambda d, k, n: 0 if (d, k) in ((DAYS[3], "R"), (LAST, "P")) else n)[0]
    cmds, got = re.findall(r"python3 -m twstock ([^，]+)", s), []
    with mock.patch.object(cli, "cmd_history", got.append), mock.patch.object(cli, "cmd_export", got.append):
        assert [cli.main(shlex.split(c)) for c in cmds] == [0, 0]
    h, e = got
    return (h.cmd, h.start, h.end, h.only, h.force, e.cmd) == ("history", DAYS[3], LAST, ["index"], True, "export")


def check_readme(readme=README):
    """驗收 20：第 51 輪那行改寫 1 處。"""
    return [l.startswith("- 第 51 輪") and "（R87）" in l for l in readme.splitlines() if README_51 in l] == [True] and "新表不在 `check` 裡" not in readme


def check_docs(readme=README, it=ITER):
    """驗收 21、23：另一份 diff 的 3 行。都沒有回 None（略過）；有就要 3 行齊、逐字、各一次、緊接第 80 輪那行（輪次行只看開頭，後面可以補字）。"""
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, head: [i for i, l in enumerate(ls) if l.startswith(head)]
    mine = (at(rl, "python3 tests/test_iter81.py"), at(rl, "- 第 81 輪"), at(il, "- 第 81 輪"))
    if not any(mine):
        return None
    prev = (at(rl, "python3 tests/test_iter80.py"), at(rl, "- 第 80 輪"), at(il, "- 第 80 輪"))
    return (all(len(m) == len(p) == 1 and m[0] == p[0] + 1 for m, p in zip(mine, prev))
            and (rl[mine[0][0]], rl[mine[1][0]]) == (README_T, README_R) and il[mine[2][0]].startswith(ITER_H))


def check_words(src=HEA, extra=""):
    """驗收 27：本輪新增的程式、README 與輪次文字。"""
    s = "\n".join([_seg(src), REPORT, LOAD, README_51, README_T, README_R, extra] + [l for l in ITER.splitlines() if l.startswith("- 第 81 輪")])
    return [w for w in WORDS if w in s] == []


def test_source():
    assert check_src() is True
    if SHA(HEA) != NEW_C:
        print("  （health.py 已有之後輪次的改動：不比對整檔雜湊）")
    assert check_src(HEA + "\n# 之後的輪次\n") is True


def test_report():
    for f in (check_quiet, check_text, check_cut, check_table, check_run, check_cmd):
        assert f() is True, f.__name__


def test_docs_words():
    assert check_readme() is True and check_words() is True
    got = check_docs()
    print("  文件 3 行：" + ("還沒有套用，略過" if got is None else "已檢查"))
    assert got in (None, True)


def test_docs_optional():
    """驗收 23：不論文件套用與否，都用假文件驗一次有、沒有、字錯、重複、缺一行、位置不對。"""
    rd = "\n".join(["python3 tests/test_iter80.py  # x", README_T, "```", "- 第 80 輪類股指數走勢：x", README_R, "- 其他"])
    it = "\n".join(["- 第 80 輪（x）。", ITER_H + "分析師…", "- 規範"])
    assert check_docs(rd, it) is True and check_docs("- 第 80 輪：x", "- 第 80 輪（x）。") is None
    for name, r, i in (("測試行改字", rd.replace("漏收）", "漏抓）"), it), ("測試行重複", rd.replace(README_T, README_T + "\n" + README_T), it), ("說明行改字", rd.replace("約 10 個", "約 9 個"), it),
                       ("說明行重複", rd + "\n" + README_R, it), ("說明行缺漏", rd.replace(README_R + "\n", ""), it), ("說明行位置", rd.replace(README_R + "\n- 其他", "- 其他\n" + README_R), it),
                       ("輪次行缺漏", rd, "- 第 80 輪（x）。"), ("輪次行重複", rd, it + "\n" + ITER_H), ("輪次行改字", rd, it.replace("五角色", "四角色")), ("只有輪次行", "- 第 80 輪：x", it)):
        assert check_docs(r, i) is False, name
        print(f"  ✔ 反證擋下：{name}")


def test_contrast():
    rows = [
        ("拿掉 --force", check_cmd, "--only index --force，", "--only index，"),
        ("拿掉 --only index", check_cmd, "--only index --force，", "--force，"),
        ("門檻改成中位數", check_quiet, "if assess(Spec(kind, label, 1, False), r, med[kind])]", "if r.n < max(1, med[kind])]"),
        ("門檻改成 50%", check_text, "if assess(Spec(kind, label, 1, False), r, med[kind])]", "if r.n < max(1, med[kind] * 0.5)]"),
        ("拿掉下限 1", check_text, "if assess(Spec(kind, label, 1, False), r, med[kind])]", "if r.n < med[kind] * COUNT_RATIO]"),
        ("不看加權指數", check_quiet, " for d in days if d in taiex]", " for d in days]"),
        ("範圍改成加權指數全部日子", check_cut, " for d in days if d in taiex]", " for d in sorted(got[kind].keys() | taiex.keys())]"),
        ("價格、報酬對調", check_text, '(("P", "價格指數"), ("R", "報酬指數"))', '(("R", "價格指數"), ("P", "報酬指數"))'),
        ("只看價格指數", check_text, '(("P", "價格指數"), ("R", "報酬指數"))', '(("P", "價格指數"),)'),
        ("列最早 8 天", check_text, "in miss[-8:])", "in miss[:8])"),
        ("8 天就寫等", check_text, "if len(miss) > 8", "if len(miss) >= 8"),
        ("起訖只取列出的 8 天", check_text, "bad |= {d for d, _ in miss}", "bad |= {d for d, _ in miss[-8:]}"),
        ("起訖只取最後一張表", check_text, "bad |= {d for d, _ in miss}", "bad = {d for d, _ in miss}"),
        ("算成異常", check_quiet, '"\\n".join(out), (1 if abnormal else 0)', '"\\n".join(out), (1 if abnormal or tl else 0)'),
        ("不管有沒有都印", check_quiet, 'python3 -m twstock export") if bad else None', 'python3 -m twstock export") if bad else "證交所指數：齊全"'),
        ("位置移到月營收之後", check_quiet, "    if tl:\n        out.append(tl)", "    if tl:\n        LATE = tl"),
        ("表不存在時照樣查", check_table, "    if not (row and row[0] is not None):\n        return False, out\n    for d, kind, n", "    for d, kind, n"),
        ("表不存在時不提示", check_table, f'        return "{NO_TABLE}"', "        return None"),
        ("提示改字", check_text, "下次收集不會自動補", "下次收集會自動補"),
        ("SQL 用一天的日期", check_table, '"GROUP BY trade_date, kind", start, end)', '"GROUP BY trade_date, kind", end, end)'),
        ("只載入顯示的日子", check_run, "tidx_state(cur, start, days[-1])", "tidx_state(cur, days[0], days[-1])"),
        ("run_check 沒有傳 tidx", check_run, "dt=dt, tidx=tidx, balance", "dt=dt, balance"),
        ("tidx 沒有預設值", check_quiet, "profile=None, tidx=None)", "profile=None, tidx)"),
        ("別處多呼叫一次", check_src, "    return snap\n\n\ndef medians(", "    tidx_state(cur, start, end)\n    return snap\n\n\ndef medians("),
        ("用詞", check_words, "證交所指數漏收：{", "證交所指數" + max(WORDS, key=len) + "漏收：{"),
    ]
    for name, check, old, new in rows:
        assert HEA.count(old) == 1, name                                         # 錨字串只有 1 處
        bad = _mut(HEA, old, new)
        if "LATE" in new:
            bad = _mut(bad, "    fin = financials_status(now.date(), financials,", "    out += [tl] if tl else []\n    fin = financials_status(now.date(), financials,")
        try:
            ok, why = check(bad) is True, "不符"
        except Exception as e:                                                   # 執行出錯也算擋下
            ok, why = False, type(e).__name__ + (f" {e}" if str(e) else "")
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}（{why[:60]}）")
    for name, bad in (("README 第 51 輪那行沒改", README.replace(README_51, "新表不在 `check` 裡（R87）")), ("README 第 51 輪少 R87", README.replace(README_51, README_51.replace("（R87）", "")))):
        assert check_readme(bad) is False, name
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
