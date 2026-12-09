"""第 74 輪（不連網、不連資料庫）：收集紀錄 collect_runs.detail.errors 改用 health.err_line（F74-1，Q69-1）。
假世界用 test_iter58 的 BalWorld，例外以 mock 注入（資產負債表、期貨、單一 (鍵, 日期)）；改前程式由現行原始碼把本輪那一行換回去重建，
雜湊須等於改前檔案；同一個世界跑改前、改後兩份，除 errors 的值外其餘相同；check 的失敗行用 health.load_state／run_fail_lines。
假密碼一律以 mock.patch.dict(health.DB_CONFIG, {"password": "hunter22"}) 設定。檢查函式都接受原始碼字串，
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter74.py
"""
import contextlib
import hashlib
import io
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import health  # noqa: E402
from twstock.collectors import catchup, daily  # noqa: E402
from twstock.fetch import FetchError  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter58 as T58  # noqa: E402
import test_iter62 as T62  # noqa: E402

D, TM, _fns, _mut, WORDS = T58.D, T58.TM, T52._fns, T52._mut, T62.WORDS
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
CAT, HEA, EXP, README, ITER = (SRC(p) for p in ("twstock/collectors/catchup.py", "twstock/health.py", "twstock/export.py", "README.md",
                                                 "docs/iterations/README.md"))
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_C = "07e59819"                                       # 改前 catchup.py 的 sha1 前 8 碼

# ─── 逐字（02-pm.md 二之一 A、B、C）──────────────────────────────────────
NEW_L = ('    detail = {"written": written, "undated": undated, "errors": {str(k): health.err_line(v) for k, v in errors.items()},'
         '     # 第 74 輪 Q69-1：同 export_error\n')
OLD_L = '    detail = {"written": written, "undated": undated, "errors": {str(k): str(v) for k, v in errors.items()},\n'
KEEP = ['"m": i.reason[1]} for i in items if i.status != health.OK]}', '        detail["warnings"] = [calendar_warning]\n',
        'print(f"  ⚠️  {key} 失敗：{e}")', 'print(f"  ❌ {k}：{errors[k]}")', 'detail["export_error"] = health.err_line(e)']
README_T = "python3 tests/test_iter74.py                     # 第 74 輪測試（收集紀錄失敗訊息改用和匯出失敗相同的處理）"
README_R = ("- 第 74 輪收集錯誤訊息整理：收集紀錄 detail.errors 改用和匯出失敗訊息相同的處理（只留第一行、遮掉連線字串的帳號、密碼欄位與密碼原文、最多 120 字）；"
            "終端機照舊印完整訊息，check 的顯示方式不變，第 74 輪之前的紀錄不改寫。不新增或修改資料表、不發外部請求、不改匯出格式與網站。")
ITER_H = "- 第 74 輪（2026-12-10 使用者授權自動執行，收集錯誤訊息遮罩補齊 Q69-1、Q69-2，五角色）。"

# ─── 例外（02-pm.md 二之一 D；E7 為 SA 補：密碼原文跨過第 120 字）───────────────
PW = "hunter22"
E1 = FetchError("mopsov 連續失敗：連線 UID=sa;PWD=" + PW + ";" + "x" * 150 + "\n第二行")
HEAD1 = "mopsov 連續失敗：連線 UID=***;PWD=***;"
LOGIN = "[28000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Login failed for user 'sa'. (18456) (SQLDriverConnect)"
CASES = [("E1", E1, HEAD1 + "x" * (120 - len(HEAD1))), ("E3", KeyError("Code"), "'Code'"), ("E4", ValueError(""), "ValueError"),
         ("E5", RuntimeError("\n第二行才有字"), "第二行才有字"), ("E6", RuntimeError(LOGIN), LOGIN),
         ("E7", FetchError("y" * 116 + PW + "；結尾"), "y" * 116 + "***；")]
ETF_K = "('etf.TPEx', datetime.date(2026, 11, 30))"


def _run(cat, w, now, bal=None, fut=None, etf=None):
    """以 cat 原始碼的 _guard、make_plan、plan_is_empty、execute_plan、_run_locked 跑一次 catchup.run；
    bal／fut／etf：資產負債表、期貨、etf.TPEx 丟出的例外。回傳 (回傳碼, 終端機輸出, detail)。"""
    orig = daily._collect_key

    def ck(key, d, cache):
        if key == "etf.TPEx":
            raise etf
        return orig(key, d, cache)

    buf = io.StringIO()
    with contextlib.ExitStack() as st:
        st.enter_context(mock.patch.dict(health.DB_CONFIG, {"password": PW}))
        if bal:
            st.enter_context(mock.patch.object(catchup, "collect_balance", mock.Mock(side_effect=bal)))
        if fut:
            st.enter_context(mock.patch.object(catchup, "collect_futures", mock.Mock(side_effect=fut)))
        if etf:
            st.enter_context(mock.patch.object(daily, "_collect_key", ck))
        st.enter_context(mock.patch.object(t3.FakeConn, "cursor", lambda self: T58.BalCursor(self.w)))
        st.enter_context(t3.env(w))
        fns = _fns(catchup, cat, ("_guard", "make_plan", "plan_is_empty", "execute_plan", "_run_locked"))
        st.enter_context(mock.patch.object(catchup, "_run_locked", fns[4]))
        st.enter_context(mock.patch.object(catchup, "execute_plan", fns[3]))
        st.enter_context(contextlib.redirect_stdout(buf))
        rc = catchup.run(days=10, date_=None, now=now, notify=True)
    return rc, buf.getvalue(), json.loads(w.runs[-1][2])


def _both(cat, seed, down=False, **kw):
    """同一個世界各跑改後（cat）與改前（由現行原始碼重建）一次，回傳 [(回傳碼, 輸出, detail, 世界), …]；down：上市資產負債表 HTTP 500。"""
    out = []
    for src in (cat, CAT.replace(NEW_L, OLD_L)):
        w = T58.BalWorld(seed)
        w.bal_down = down
        out.append((*_run(src, w, TM(11, 30, 23, 56), **kw), w))
    return out


def _lines(errors):
    row = (datetime(2026, 11, 30, 23, 56), 1, json.dumps({"errors": errors}, ensure_ascii=False), "catch-up", "abnormal", 1.0)
    return health.run_fail_lines(health.load_state(T58.RunCur([row])), D(11, 30))


def _clean(d):
    return [v for v in d["errors"].values() if PW in v or "\n" in v or len(v) > 120]


def check_detail(cat=CAT):
    """驗收 5～14：寫入的值、鍵、終端機、其他行為與改前相同、check 讀出來的訊息。"""
    bad = []
    for name, e, want in CASES:                                                  # 驗收 5、8：資產負債表丟出 E1、E3～E7
        (rc, out, d, w), (rc0, out0, d0, w0) = _both(cat, D(11, 30), bal=e)
        if d["errors"].get("balance") != want or _clean(d):
            bad.append((name, d["errors"]))
        if (rc, w.notices, w.exports, d["undated"], d["written"], d["items"], set(d["errors"])) != \
                (rc0, w0.notices, w0.exports, d0["undated"], d0["written"], d0["items"], set(d0["errors"])):      # 驗收 11、13
            bad.append((name, "其他行為", rc, rc0))
        if name == "E1":
            if len(d["errors"]["balance"]) != 120:
                bad.append(("E1 長度", len(d["errors"]["balance"])))
            if "  ⚠️  balance 失敗：" + str(E1) not in out or "  ❌ balance：" + str(E1) not in out:           # 驗收 12：終端機完整訊息
                bad.append("終端機")
            if _lines(d["errors"])[0] != "⚠️  最近收集失敗：資產負債表，11/30 23:56，訊息：" + want + "；之後還沒有成功紀錄":      # 驗收 14
                bad.append(("check", _lines(d["errors"])))
    (rc, out, d, w), (rc0, out0, d0, w0) = _both(cat, D(11, 30), down=True)       # 驗收 7：BalWorld 原本的 HTTP 500
    if d != d0 or rc != rc0 or not d["errors"].get("balance", "").startswith("mopsov.twse.com.tw 連續失敗"):
        bad.append(("HTTP 500", d["errors"], d0["errors"]))
    (rc, out, d, w), (rc0, out0, d0, w0) = _both(cat, D(11, 27), fut=E1, etf=E1)             # 驗收 9、10、11：非 RUN_FAILS 的鍵、(鍵, 日期) 的鍵
    want = CASES[0][2]
    if d["errors"].get("futures") != want or d["errors"].get(ETF_K) != want or _clean(d):
        bad.append(("期貨、etf.TPEx", d["errors"]))
    if set(d["errors"]) != set(d0["errors"]) or not {"futures", ETF_K} <= set(d0["errors"]) or (rc, w.exports) != (rc0, w0.exports):
        bad.append(("鍵", sorted(d["errors"]), sorted(d0["errors"])))
    return bad


def check_read(hea=HEA):
    """驗收 15、16：冪等；第 74 輪之前的紀錄（完整訊息）讀出來和改前相同（讀取端 run_fail_lines 不改，D481 = A）。"""
    bad = []
    with mock.patch.object(health, "run_fail_lines", _fns(health, hea, ("run_fail_lines",))[0]), mock.patch.dict(health.DB_CONFIG, {"password": PW}):
        for name, e, want in CASES:
            if health.err_line(e) != want or health.err_line(health.err_line(e)) != want:
                bad.append(("冪等", name))
            m = re.match(r"⚠️  最近收集失敗：資產負債表，11/30 23:56，訊息：(.*)；之後還沒有成功紀錄$", _lines({"balance": want})[0])
            if not m or m.group(1) != want:
                bad.append(("訊息段", name))
        old = (T58.MSG.splitlines()[0] + " " + "z" * 300)[:267]                 # 仿 run 34：267 字單行
        if _lines({"financials": old}) != ["⚠️  最近收集失敗：季報，11/30 23:56，訊息：" + old[:120] + "；之後還沒有成功紀錄"]:
            bad.append("舊紀錄 267 字")
        if _lines({"revenue": "\n第二行"}) != ["⚠️  最近收集失敗：月營收，11/30 23:56，訊息：；之後還沒有成功紀錄"]:
            bad.append("舊紀錄第一行空白")
    return bad


def check_source(cat=CAT):
    """驗收 1～3：只改這 1 行；items、warnings、終端機、export_error 不變。"""
    bad = []
    if cat.count(NEW_L) != 1 or "str(k): str(v)" in cat or cat.count("health.err_line(") != 2 or cat.count("第 74 輪") != 1:
        bad.append("新行")
    if SHA(cat.replace(NEW_L, OLD_L)) != OLD_C:
        bad.append(("改前重建", SHA(cat.replace(NEW_L, OLD_L))))
    bad += [k for k in KEEP if cat.count(k) != 1]
    return bad


def check_docs(readme=README, it=ITER, hea=HEA, exp=EXP):
    """驗收 4、20～22、25：README 兩行、docs/iterations/README.md 一行的逐字與位置；health.py、export.py、README 的 check 行不含本輪；用詞。"""
    bad = []
    rl, il = readme.splitlines(), it.splitlines()
    for line, prev in ((README_T, "python3 tests/test_iter73.py "), (README_R, "- 第 73 輪前端小項：")):
        i = [n for n, l in enumerate(rl) if l.startswith(prev)]
        if rl.count(line) != 1 or len(i) != 1 or rl[i[0] + 1] != line:
            bad.append(line[:20])
    i = [n for n, l in enumerate(il) if l.startswith("- 第 73 輪（")]
    new = [l for l in il if l.startswith(ITER_H)]
    if len(new) != 1 or len(i) != 1 or il[i[0] + 1] != new[0]:
        bad.append("docs/iterations/README.md")
    if any("第 74 輪" in s for s in (hea, exp, *[l for l in rl if l.startswith(("python -m twstock check ", "- 第 69 輪 check 小補充："))])):
        bad.append("不該改的檔案或行")
    segs = [NEW_L, README_T, README_R, *new, SRC("tests/test_iter74.py")]
    return bad + sorted({w for s in segs for w in WORDS if w in s})


def test_detail():
    assert check_detail() == []


def test_read():
    assert check_read() == []
    assert T58.check_report() == [] and T58.check_state() == []          # 舊紀錄（完整訊息）的 check 輸出不變


def test_source():
    assert check_source() == []


def test_docs_words():
    assert check_docs() == []


def test_contrast():
    w0, rows = sorted(WORDS)[0], []
    for name, a, b in (("改回 str(v)", "health.err_line(v) for k", "str(v) for k"), ("只截 120 字", "health.err_line(v) for k", "str(v)[:120] for k"),
                       ("只取第一行不遮", "health.err_line(v) for k", "str(v).splitlines()[0][:120] for k"),
                       ("寬度 200", "health.err_line(v) for k", "health.err_line(v, 200) for k"),
                       ("先截再遮", "health.err_line(v) for k", "health.err_line(str(v)[:120]) for k"),
                       ("只處理 RUN_FAILS 的鍵", "health.err_line(v) for k", "(health.err_line(v) if k in health.RUN_FAILS else str(v)) for k"),
                       ("只處理字串鍵", "health.err_line(v) for k", "(health.err_line(v) if isinstance(k, str) else str(v)) for k"),
                       ("鍵只留資料集", "{str(k): health.err_line(v)", "{(k if isinstance(k, str) else k[0]): health.err_line(v)"),
                       ("終端機也遮", 'print(f"  ⚠️  {key} 失敗：{e}")', 'print(f"  ⚠️  {key} 失敗：{health.err_line(e)}")'),
                       ("❌ 行也遮", 'print(f"  ❌ {k}：{errors[k]}")', 'print(f"  ❌ {k}：{health.err_line(errors[k])}")')):
        rows.append((name, check_detail, a, b))
    rows += [("items 的 m 也遮", check_source, '"m": i.reason[1]}', '"m": health.err_line(i.reason[1])}'),
             ("warnings 也遮", check_source, "[calendar_warning]\n", "[health.err_line(calendar_warning)]\n"),
             ("註解改字", check_source, "第 74 輪 Q69-1", "第 74 輪 Q69-2"),
             ("順手改別行", check_source, "    # 先寫紀錄再匯出", "    #  先寫紀錄再匯出"),
             ("讀取端改用 err_line", check_read, "msg = (str(next(e[k] for t, e in reversed(recent) if k in e)).splitlines() or [\"\"])[0][:120]",
              "msg = err_line(next(e[k] for t, e in reversed(recent) if k in e))"),
             ("讀取端截 100 字", check_read, '.splitlines() or [""])[0][:120]', '.splitlines() or [""])[0][:100]')]
    for name, fn, a, b in rows:
        src = {check_detail: CAT, check_source: CAT, check_read: HEA}[fn]
        assert src.count(a) == 1, name
        try:
            got = fn(_mut(src, a, b))
        except Exception as e:                                                   # 例如空訊息時 splitlines()[0] 出錯，也算擋下
            got = [repr(e)]
        assert got != [], f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")
    t, r = README_T, README_R
    for name, kw in (("README 測試行缺漏", {"readme": README.replace(t + "\n", "")}),
                     ("README 測試行位置", {"readme": README.replace(t + "\n", "").replace("python3 tests/test_iter72.py", t + "\npython3 tests/test_iter72.py")}),
                     ("README 說明行改字", {"readme": README.replace(r, r.replace("最多 120 字", "最多 100 字"))}),
                     ("README 說明行位置", {"readme": README.replace(r + "\n", "").replace("- 第 72 輪前端小項：", r + "\n- 第 72 輪前端小項：")}),
                     ("README check 行改", {"readme": README.replace("python -m twstock check ", "python -m twstock check 第 74 輪 ")}),
                     ("輪次行缺漏", {"it": "\n".join(l for l in ITER.splitlines() if not l.startswith(ITER_H))}),
                     ("輪次行開頭改字", {"it": ITER.replace(ITER_H, ITER_H.replace("五角色", "四角色"))}),
                     ("health.py 註明本輪", {"hea": HEA.replace("def err_line(", "# 第 74 輪\ndef err_line(")}),
                     ("export.py 註明本輪", {"exp": EXP + "# 第 74 輪\n"}),
                     ("用詞（清單中的任一詞）", {"readme": README.replace(r, r.replace("終端機照舊", "終端機" + w0 + "照舊"))})):
        assert check_docs(**kw) != [], f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
