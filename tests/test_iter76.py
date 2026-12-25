"""第 76 輪（不連網、不連資料庫）：收集紀錄 collect_runs.detail 的 items[].m（只限抓取失敗）與 warnings 也改用 health.err_line（F76-1，Q74-1）。
抓取失敗用 test_iter58 的 BalWorld＋test_iter74._run 的 etf.TPEx 注入；休市表失敗用 test_iter03 的 CalBroken＋mock parse_holidays。
改前程式由現行原始碼把本輪 2 行換回去重建，雜湊須等於改前檔案；同一個世界跑改後、改前兩份，除這兩個值外其餘相同、終端機完整輸出相同。
假密碼一律以 mock.patch.dict(health.DB_CONFIG, {"password": "hunter22"}) 設定。檢查函式都接受原始碼字串，
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter76.py
"""
import contextlib
import hashlib
import io
import json
import sys
from datetime import datetime
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import fetch, health, tradingcal  # noqa: E402
from twstock.collectors import catchup  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter58 as T58  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter74 as T74  # noqa: E402

D, TM, _fns, _mut, WORDS = T58.D, T58.TM, T52._fns, T52._mut, T62.WORDS
SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
CAT, HEA, TC, EXP, README, ITER = (SRC(p) for p in ("twstock/collectors/catchup.py", "twstock/health.py", "twstock/tradingcal.py", "twstock/export.py",
                                                    "README.md", "docs/iterations/README.md"))
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_C, HEA_C, TC_C = "11c9b2c2", "356b2e8c", "3b0cc55b"     # 改前 catchup.py；health.py、tradingcal.py 本輪不變（sha1 前 8 碼）

# ─── 逐字（02-pm.md 二之一 A、B、C）──────────────────────────────────────
NEW_M = ('"m": health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]} for i in items if i.status != health.OK]}'
         '     # 第 76 輪 Q74-1\n')
OLD_M = '"m": i.reason[1]} for i in items if i.status != health.OK]}\n'
NEW_W = '        detail["warnings"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors\n'
OLD_W = '        detail["warnings"] = [calendar_warning]\n'
KEEP = [T74.NEW_L, 'print(f"  ⚠️  {key} 失敗：{e}")', 'print(f"  ❌ {k}：{errors[k]}")', 'detail["export_error"] = health.err_line(e)',
        "    if calendar_warning:\n"]
README_T = "python3 tests/test_iter76.py                     # 第 76 輪測試（收集紀錄的抓取失敗訊息與休市表警告也改用和匯出失敗相同的處理）"
README_R = ("- 第 76 輪收集紀錄訊息整理（續）：收集紀錄 detail 裡抓取失敗那幾天的訊息（items 的 m）與官方休市表更新失敗的警告（warnings）也改用和 "
            "detail.errors 相同的處理（只留第一行、遮掉連線字串的帳號、密碼欄位與密碼原文、最多 120 字）；「無資料」等固定說明不變。check 的「最後一次收集的警告」"
            "之後是單行、最多 120 字；終端機與 Mac 通知照舊印完整訊息，第 76 輪之前的紀錄不改寫。不新增或修改資料表、不發外部請求、不改匯出格式與網站。")
ITER_H = "- 第 76 輪（2026-12-10 使用者選 Q74-1 收集紀錄 items、warnings 訊息遮罩，五角色）。"

# ─── 例外與預期值（02-pm.md 二之一 D）──────────────────────────────────────
PW, E1, ETF_K = T74.PW, T74.E1, T74.ETF_K
WANT1 = T74.CASES[0][2]                                                    # err_line(E1)：120 字、UID=***;PWD=***;
PRE = "官方休市表更新失敗，沿用已存的官方表："
E4 = RuntimeError("UID=sa;PWD=" + PW + ";" + "x" * 150 + "\n第二行")
HEAD4 = PRE + "UID=***;PWD=***;"
WANT4 = HEAD4 + "x" * (120 - len(HEAD4))
W5 = PRE + "www.twse.com.tw 附屬查詢失敗（不重試，收集繼續）：HTTP 500（可能被限流）"
E7 = RuntimeError("y" * 97 + PW + "；結尾")                                # 密碼原文跨過第 120 字（擋「先截再遮」）
WANT7 = PRE + "y" * 97 + "***；"
OLD_ROW = PRE + "UID=sa;PWD=" + PW + ";" + "x" * 150 + "\n第二行"        # 第 76 輪之前的寫法（原文、含換行）


def to_old(cat):
    return cat.replace(NEW_M, OLD_M).replace(NEW_W, OLD_W)


def _items(cat, **kw):
    """etf.TPEx 11/30 丟出 etf（或期貨丟出 fut），改後（cat）與改前重建各跑一次：[(回傳碼, 輸出, detail, 世界), …]。"""
    out = []
    for src in (cat, to_old(CAT)):
        w = T58.BalWorld(D(11, 27))
        out.append((*T74._run(src, w, TM(11, 30, 23, 56), **kw), w))
    return out


def _cal_run(cat, tc, w, exc):
    """以 cat 的 _run_locked、tc 的 update_calendar 跑一次 catchup.run；exc：parse_holidays 丟出的例外（None 時照世界回應）。"""
    buf = io.StringIO()
    with contextlib.ExitStack() as st:
        st.enter_context(mock.patch.dict(health.DB_CONFIG, {"password": PW}))
        if exc is not None:
            st.enter_context(mock.patch.object(tradingcal, "parse_holidays", mock.Mock(side_effect=exc)))
        st.enter_context(t3.env(w))
        st.enter_context(mock.patch.object(fetch, "RETRY_BACKOFF", (30, 60, 120)))
        uc = _fns(tradingcal, tc, ("update_calendar",))[0]
        uc.__globals__["health"] = health
        ns = dict(vars(catchup), update_calendar=uc)
        exec(T52._grab_py(cat, "_run_locked"), ns)
        st.enter_context(mock.patch.object(catchup, "_run_locked", ns["_run_locked"]))
        st.enter_context(contextlib.redirect_stdout(buf))
        rc = catchup.run(now=t3.T(11, 2, 18, 0), notify=True)
    return rc, buf.getvalue(), json.loads(w.runs[-1][2]), w


def _cal(cat, tc, exc, normal=False):
    out = []
    for src in (cat, to_old(CAT)):
        if normal:
            w = t3.World(D(10, 30))
        else:
            w = t3.CalBroken(D(10, 30), t3.Resp(status=500) if exc is None else t3.Resp({"fields": ["x"], "data": []}))
        w.publish(t3.FIRST_DAY)
        out.append(_cal_run(src, tc, w, exc))
    return out


def _bad_val(v):
    return PW in v or "\n" in v or len(v) > 120


def check_items(cat=CAT):
    """驗收 6、7、12、13、14、17：items[].m 只有抓取失敗那項改用 err_line；其他、終端機、通知與改前相同。"""
    bad = []
    (rc, out, d, w), (rc0, out0, d0, w0) = _items(cat, etf=E1)
    m = [x for x in d["items"] if x["k"] == "etf.TPEx"]
    if len(m) != 1 or m[0]["m"] != WANT1 or d["errors"].get(ETF_K) != WANT1 or len(m[0]["m"]) != 120 or _bad_val(m[0]["m"]):
        bad.append(("W1", m))
    strip = lambda dd: {**dd, "items": [{**x, "m": None} if x["k"] == "etf.TPEx" else x for x in dd["items"]]}
    if strip(d) != strip(d0) or [x["m"] for x in d["items"] if x["k"] != "etf.TPEx"] == [] or (rc, w.notices, w.exports) != (rc0, w0.notices, w0.exports):
        bad.append(("W2 其他相同", rc, rc0))
    if out != out0 or "  ⚠️  etf.TPEx 失敗：" + str(E1) not in out:              # 終端機完整訊息（R333）
        bad.append("W1 終端機")
    with mock.patch.dict(health.DB_CONFIG, {"password": PW}):
        if health.err_line(m[0]["m"] if m else "") != WANT1:
            bad.append("W1 冪等")
    (rc, out, d, w), (rc0, out0, d0, w0) = _items(cat, etf=ValueError(""))
    m = [x["m"] for x in d["items"] if x["k"] == "etf.TPEx"]
    if m != ["str"] or d["errors"].get(ETF_K) != "ValueError":                     # W3：D500 = A 的現況（Q76-1）
        bad.append(("W3", m, d["errors"].get(ETF_K)))
    (rc, out, d, w), (rc0, out0, d0, w0) = _items(cat, fut=E1)                     # _guard 那行（期貨）也照舊印完整訊息
    if out != out0 or "  ⚠️  futures 失敗：" + str(E1) not in out or (rc, w.notices) != (rc0, w0.notices):
        bad.append("期貨終端機")
    return bad


def check_warn(cat=CAT, tc=TC):
    """驗收 8～11、13、14、17：warnings 改用 err_line；HTTP 500、空訊息與改前逐字相同；沒有警告時沒有鍵；終端機仍是完整原文。"""
    bad = []
    for name, exc, want in (("W4", E4, WANT4), ("W5", None, W5), ("W6", ValueError(""), PRE), ("W7", E7, WANT7)):
        (rc, out, d, w), (rc0, out0, d0, w0) = _cal(cat, tc, exc)
        v = (d.get("warnings") or [""])[0]
        if d.get("warnings") != [want] or _bad_val(v) or "hunt" in v:
            bad.append((name, d.get("warnings")))
        if name in ("W4", "W7") and len(v) != 120:
            bad.append((name, "長度", len(v)))
        if name in ("W5", "W6") and d != d0:
            bad.append((name, "和改前不同"))
        if {k: x for k, x in d.items() if k != "warnings"} != {k: x for k, x in d0.items() if k != "warnings"} or \
                (rc, w.notices, w.exports) != (rc0, w0.notices, w0.exports):
            bad.append((name, "其他行為"))
        full = "  ⚠️  " + PRE + str(exc if exc is not None else "")
        if out != out0 or (name == "W4" and "  ⚠️  " + PRE + "UID=sa;PWD=" + PW + ";" not in out) or (name != "W5" and full not in out):
            bad.append((name, "終端機"))
        with mock.patch.dict(health.DB_CONFIG, {"password": PW}):
            if health.err_line(v) != v:
                bad.append((name, "冪等"))
    (rc, out, d, w), (rc0, out0, d0, w0) = _cal(cat, tc, None, normal=True)           # W8：沒有警告時不寫鍵
    if "warnings" in d or d != d0:
        bad.append(("W8", d.get("warnings")))
    return bad


def _report(hea, warnings):
    ns = T58._hns(hea)
    row = (datetime(2026, 11, 2, 18), 1, json.dumps({"warnings": warnings}, ensure_ascii=False), "catch-up", "ok", 1.0)
    now = t3.T(11, 2, 18, 30)
    days = health.due_days(now, 10, T58.CLOSED)
    text = ns["check_report"](days, t3._full_snapshot(days), now, ns["load_state"](T58.RunCur([row])), T58.CLOSED, financials=T58.FULL)[0]
    return [s for s in text.split("\n") if "最後一次收集的警告" in s], text


def check_read(hea=HEA):
    """驗收 15、16：新紀錄的警告行正好 1 行、逐字；舊紀錄（原文、含換行）讀出和改前相同（讀取端不處理）。"""
    bad = []
    with mock.patch.dict(health.DB_CONFIG, {"password": PW}):
        lines, _ = _report(hea, [WANT4])
        if lines != ["⚠️  最後一次收集的警告：" + WANT4]:
            bad.append(("新紀錄", lines))
        lines, text = _report(hea, [OLD_ROW])
        if "\n⚠️  最後一次收集的警告：" + OLD_ROW + "\n" not in text or len(lines) != 1:
            bad.append(("舊紀錄", lines))
    return bad


def check_source(cat=CAT, hea=HEA, tc=TC, exp=EXP):
    """驗收 2～5：只改這 2 行；改前重建雜湊；其他行與 health.py、tradingcal.py、export.py 不變。"""
    bad = []
    counts = {"health.err_line(": 4, "第 76 輪": 2, "第 74 輪": 1, '"m": i.reason[1]}': 0, "[calendar_warning]": 0,
              'if i.reason[0] == "error" else i.reason[1]': 1, NEW_M: 1, NEW_W: 1}
    bad += [(k[:30], cat.count(k)) for k, n in counts.items() if cat.count(k) != n]
    if SHA(to_old(cat)) != OLD_C:
        bad.append(("改前重建", SHA(to_old(cat))))
    bad += [k[:30] for k in KEEP if cat.count(k) != 1]
    if (SHA(hea), SHA(tc)) != (HEA_C, TC_C):
        bad.append(("health.py、tradingcal.py", SHA(hea), SHA(tc)))
    if any("第 76 輪" in s for s in (hea, tc, exp)):
        bad.append("不該改的檔案")
    return bad


def check_docs(readme=README, it=ITER):
    """驗收 22～24、27：README 兩行、docs/iterations/README.md 一行的逐字與位置（位置只看開頭，R338）；用詞。"""
    bad = []
    rl, il = readme.splitlines(), it.splitlines()
    for line, prev in ((README_T, "python3 tests/test_iter75.py "), (README_R, "- 第 75 輪 ROE、負債比走勢延長到 12 季：")):
        i = [n for n, l in enumerate(rl) if l.startswith(prev)]
        if rl.count(line) != 1 or len(i) != 1 or rl[i[0] + 1] != line:
            bad.append(line[:20])
    i = [n for n, l in enumerate(il) if l.startswith("- 第 75 輪（")]
    new = [l for l in il if l.startswith(ITER_H)]
    if len(new) != 1 or len(i) != 1 or il[i[0] + 1] != new[0]:
        bad.append("docs/iterations/README.md")
    if any("第 76 輪" in l for l in rl if l.startswith(("python -m twstock check ", "- 第 69 輪 check 小補充：", "- 第 74 輪", "- 第 75 輪"))):
        bad.append("不該改的行")
    segs = [NEW_M, NEW_W, README_T, README_R, *new, SRC("tests/test_iter76.py")]
    return bad + sorted({w for s in segs for w in WORDS if w in s})


def test_items():
    assert check_items() == []


def test_warn():
    assert check_warn() == []


def test_read():
    assert check_read() == []


def test_source():
    assert check_source() == []


def test_docs_words():
    assert check_docs() == []
    l75 = next(l for l in ITER.splitlines() if l.startswith("- 第 75 輪（"))
    assert check_docs(it=ITER.replace(l75, l75 + " PG `75/04-dev.md`：補字。")) == []          # 第 75 輪那行之後被補字仍通過（R338）


def test_contrast():
    w0, rows = sorted(WORDS)[0], []
    m1 = 'health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]}'
    w1 = "        detail[\"warnings\"] = [health.err_line(calendar_warning)]"
    for name, a, b in (("items 改回原文（只處理 warnings）", m1, "i.reason[1]}"),
                       ("items 寬度 200", "health.err_line(i.reason[1]) if", "health.err_line(i.reason[1], 200) if"),
                       ("items 只截不遮", "health.err_line(i.reason[1]) if", "str(i.reason[1])[:120] if"),
                       ("items 改從 errors 取原例外", "health.err_line(i.reason[1]) if",
                        "health.err_line(errors.get((i.key, i.date)) or errors.get(i.key)) if"),
                       ("終端機也遮", 'print(f"  ⚠️  {key} 失敗：{e}")', 'print(f"  ⚠️  {key} 失敗：{health.err_line(e)}")')):
        rows.append((name, check_items, CAT, a, b))
    for name, a, b in (("warnings 改回原文（只處理 items）", "[health.err_line(calendar_warning)]", "[calendar_warning]"),
                       ("warnings 寬度 200", "health.err_line(calendar_warning)]", "health.err_line(calendar_warning, 200)]"),
                       ("warnings 先截再遮", "health.err_line(calendar_warning)]", "health.err_line(calendar_warning[:120])]"),
                       ("warnings 只取第一行不遮", "[health.err_line(calendar_warning)]", "[calendar_warning.splitlines()[0][:120]]"),
                       ("沒有警告也寫空陣列", "    if calendar_warning:\n" + w1, "    if True:\n" + w1 + " if calendar_warning else []")):
        rows.append((name, check_warn, CAT, a, b))
    rows += [("tradingcal 的 print 也遮", check_warn, TC, 'print(f"  ⚠️  {warning}")', 'print(f"  ⚠️  {health.err_line(warning)}")'),
             ("全部項目都套", check_source, CAT, m1, "health.err_line(i.reason[1])}"),
             ("註解改字", check_source, CAT, "第 76 輪 Q74-1：同 errors", "第 76 輪 Q74-2：同 errors"),
             ("順手改別行", check_source, CAT, "    # 先寫紀錄再匯出", "    #  先寫紀錄再匯出"),
             ("讀取端改用 err_line", check_read, HEA, 'out += [f"⚠️  最後一次收集的警告：{w}" for w',
              'out += [f"⚠️  最後一次收集的警告：{err_line(w)}" for w')]
    for name, fn, src, a, b in rows:
        assert src.count(a) == 1, name
        bad = _mut(src, a, b)
        kw = {"tc": bad} if src is TC else {}
        try:
            got = fn(**kw) if kw else fn(bad)
        except Exception as e:                                                   # 執行出錯也算擋下
            got = [repr(e)]
        assert got != [], f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")
    t, r = README_T, README_R
    for name, fn, kw in (("health.py 註明本輪", check_source, {"hea": HEA.replace("def err_line(", "# 第 76 輪\ndef err_line(")}),
                         ("tradingcal.py 註明本輪", check_source, {"tc": TC + "# 第 76 輪\n"}),
                         ("export.py 註明本輪", check_source, {"exp": EXP + "# 第 76 輪\n"}),
                         ("README 測試行缺漏", check_docs, {"readme": README.replace(t + "\n", "")}),
                         ("README 測試行位置", check_docs, {"readme": README.replace(t + "\n", "").replace("python3 tests/test_iter74.py", t + "\npython3 tests/test_iter74.py")}),
                         ("README 說明行改字", check_docs, {"readme": README.replace(r, r.replace("最多 120 字", "最多 100 字"))}),
                         ("README 說明行位置", check_docs, {"readme": README.replace(r + "\n", "").replace("- 第 74 輪收集錯誤訊息整理：", r + "\n- 第 74 輪收集錯誤訊息整理：")}),
                         ("README check 行改", check_docs, {"readme": README.replace("python -m twstock check ", "python -m twstock check 第 76 輪 ")}),
                         ("輪次行缺漏", check_docs, {"it": "\n".join(l for l in ITER.splitlines() if not l.startswith(ITER_H))}),
                         ("輪次行開頭改字", check_docs, {"it": ITER.replace(ITER_H, ITER_H.replace("五角色", "四角色"))}),
                         ("輪次行位置", check_docs, {"it": "\n".join(l for l in ITER.splitlines() if not l.startswith(ITER_H)) + "\n" + ITER_H}),
                         ("用詞（清單中的任一詞）", check_docs, {"readme": README.replace(r, r.replace("終端機與 Mac", "終端機" + w0 + "與 Mac"))})):
        assert fn(**kw) != [], f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
