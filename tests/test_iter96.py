"""第 96 輪（不連網、不連資料庫）：Q90-1 事件欄名不符時印一行 ⚠️（R481；回傳值不變、整段 0 筆不印），
Q92-3 上櫃除權息日官方漲跌是文字 → None（R479；只補 daily.py 註解、export.py etf_gaps docstring）。
events.py 原始碼以假資料執行（fetch_events 的 request 換成假函式）；最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter96.py
"""
import contextlib
import hashlib
import io
import json
import sys
import types
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402
from twstock import export  # noqa: E402
from twstock.collectors import daily  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EV, DLY, EXP, README = (SRC(p) for p in ("twstock/collectors/events.py", "twstock/collectors/daily.py", "twstock/export.py", "README.md"))
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
FIX = ROOT / "tests" / "fixtures"
T49 = json.loads((FIX / "twt49u_div_mini.json").read_text(encoding="utf-8"))
EXQ = json.loads((FIX / "exdailyq_div_mini.json").read_text(encoding="utf-8"))["tables"][0]
SHA = lambda r: hashlib.sha1(json.dumps(r, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
BASE = {"TWT49U": (9, 8, "8cb06c5a356b"), "TPEX_EX": (6, 12, "6084c6b83f8f")}      # 第 95 輪 HEAD f5c2f37 的回傳值
W1 = "  ⚠️ {}欄名不符，缺少：{}（本段事件略過）\n"
W2 = "  ⚠️ TPEX_EX 找不到含「代號」的表（本段事件略過）\n"
D0 = date(2026, 12, 18)
README_T = "python3 tests/test_iter96.py                     # 第 96 輪測試（事件欄名不符提示、上櫃除權息日漲跌是文字）"


def _mod(src):
    m = types.ModuleType("twstock.collectors._ev96")
    m.__package__ = "twstock.collectors"
    exec(compile(src, "events.py", "exec"), m.__dict__)
    return m


def _run(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a)
    return r, buf.getvalue()


def _drop(fields, *names):
    """拿掉指定欄（欄名與每列同位置一起拿掉）。"""
    keep = [i for i, f in enumerate(fields) if f not in names]
    return [fields[i] for i in keep], lambda rows: [[r[i] for i in keep] for r in rows]


# ─── Q90-1：parse_events_all（R481）────────────────────────────────
def check_parse(src=EV):
    ev = _mod(src)
    f1, cut1 = _drop(T49["fields"], "權/息")
    f2, cut2 = _drop(EXQ["fields"], "除權息參考價", "代號")
    cases = [  # (來源, fields, rows, 應印)
        ("TWT49U", f1, cut1(T49["data"]), W1.format("TWT49U ", "權/息")),
        ("TPEX_EX", f2, cut2(EXQ["data"]), W1.format("TPEX_EX ", "代號、除權息參考價")),           # 依必要欄順序列出
        ("TWTAUU", ["恢復買賣日期"], [["115/01/05"]], W1.format("TWTAUU ", "股票代號、停止買賣前收盤價格、恢復買賣參考價")),
        ("TWT49U", f1, [], ""), ("TWT49U", f1, None, ""), ("TWTB8U", None, None, ""), ("TWTAUU", [], [], ""),   # 整段 0 筆不印
    ]
    for source, fields, rows, want in cases:
        r, out = _run(ev.parse_events_all, source, fields, rows)
        if r != ([], []) or out != want:
            return False
    for source, d in (("TWT49U", T49), ("TPEX_EX", EXQ)):                                  # 欄名齊全：回傳值與第 95 輪相同、不印
        r, out = _run(ev.parse_events_all, source, d["fields"], d["data"])
        if out or (len(r[0]), len(r[1]), SHA(r)) != BASE[source]:
            return False
    return True


def test_parse():
    assert check_parse()


# ─── Q90-1：fetch_events 櫃買挑表（R481）──────────────────────────
def check_fetch(src=EV):
    ev = _mod(src)
    other = {"fields": ["日期", "名稱"], "data": [["115/01/05", "X"]]}
    cases = [  # (回應 tables, 應印, 應回傳)
        ([other], W2, ([], [])),
        ([{"fields": ["名稱"], "data": [["X"]]}, {"fields": ["X"], "data": []}], W2, ([], [])),
        ([], "", ([], [])), ([{"fields": ["名稱"], "data": []}], "", ([], [])), ([{"fields": None, "data": None}], "", ([], [])),
        ([other, EXQ], "", "fixture"),
        ([{"fields": EXQ["fields"], "data": []}], "", ([], [])),
        ([{"fields": EXQ["fields"], "data": []}, other], "", ([], [])),
    ]
    for tables, want, ret in cases:
        ev.request = lambda *a, **k: {"tables": tables}
        r, out = _run(ev.fetch_events, "TPEX_EX", D0, D0)
        if ret == "fixture":
            ok = (len(r[0]), len(r[1]), SHA(r)) == BASE["TPEX_EX"]
        else:
            ok = r == ret
        if not ok or out != want:
            return False
    ev.request = lambda *a, **k: T49                                                         # 上市來源不經挑表、不印
    r, out = _run(ev.fetch_events, "TWT49U", D0, D0)
    return out == "" and (len(r[0]), len(r[1]), SHA(r)) == BASE["TWT49U"]


def test_fetch():
    assert check_fetch()


# ─── Q92-3：上櫃除權息日漲跌是文字（R479）─────────────────────────
F = ["代號", "名稱", "收盤", "開盤", "最高", "最低", "漲跌", "成交股數", "成交金額(元)", "成交筆數"]
IDX = {f: i for i, f in enumerate(F)}


def check_quote(dly=DLY, exp=EXP):
    row = lambda ch: ["5278", "尚凡", "23.00", "22.95", "23.10", "22.90", ch, "1,000", "23,000", "3"]
    if [daily._tpex_quote(row(x), IDX)["change"] for x in ("除息", "除權", "除權息", "+0.05", "-1.20", "0.00")] != [None, None, None, 0.05, -1.2, 0.0]:
        return False
    note = "# 上櫃的漲跌本身帶正負號；除權息日官方是文字（除息／除權／除權息）→ None，匯出以事件參考價補"
    doc = "上櫃 ETF 一律 []：櫃買除息日的官方漲跌是文字（存 NULL），一般日的漲跌 = 收盤 − 前一日收盤，無法由漲跌辨識。"
    seg = exp[exp.index("def etf_gaps("):exp.index("def etf_perf(")]
    return dly.count(note) == 1 and doc in seg and "除息日也一樣" not in exp and doc in export.etf_gaps.__doc__


def test_quote():
    assert check_quote()


# ─── 檔案、文件、用詞 ───────────────────────────────────────────────
def check_files(readme=README):
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter95.py ")]
    return len(t) == 1 and rl[t[0] + 1] == README_T


def check_words(txt=None):
    new = [SRC("tests/test_iter96.py"), README_T] + [ln for s in (EV, DLY, EXP) for ln in s.splitlines() if "第 96 輪" in ln or "除權息日官方是文字" in ln
                                                       or "除息日的官方漲跌是文字" in ln]
    ds = [ROOT / "docs" / "iterations" / "96" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


# ─── 反證 ───────────────────────────────────────────────────────────
def test_contrast():
    mut = lambda s, a, b: s.replace(a, b, 1) if s.count(a) == 1 else None
    rows = [
        ("拿掉欄名不符提示", check_parse, EV, '            print(f"  ⚠️ {source} 欄名不符', '            0 and print(f"  ⚠️ {source} 欄名不符'),
        ("整段 0 筆也提示", check_parse, EV, "        if rows:      # 第 96 輪", "        if True:      # 第 96 輪"),
        ("提示後回傳值改變", check_parse, EV, "        return [], []\n", "        return [{}], []\n"),
        ("缺漏欄沒有列出", check_parse, EV, "{'、'.join(missing)}", "{missing[0]}"),
        ("改成中斷", check_parse, EV, "        return [], []\n", "        raise ValueError(source)\n"),
        ("拿掉櫃買挑表提示", check_fetch, EV, '            print("  ⚠️ TPEX_EX', '            0 and print("  ⚠️ TPEX_EX'),
        ("櫃買沒有資料表也提示", check_fetch, EV, "any(t.get(\"data\") for t in tables)", "True"),
        ("櫃買有含代號的表也提示", check_fetch, EV, "if not data and any(", "if any("),
        ("漲跌註解拿掉", check_quote, DLY, "；除權息日官方是文字（除息／除權／除權息）→ None，匯出以事件參考價補", ""),
        ("docstring 改回", lambda s: check_quote(exp=s), EXP, "櫃買除息日的官方漲跌是文字（存 NULL），一般日的漲跌 = 收盤 − 前一日收盤，無法由漲跌辨識",
         "櫃買的漲跌 = 收盤 − 前一日收盤（除息日也一樣），無法辨識"),
        ("README 少測試行", check_files, README, README_T, ""),
        ("用詞（清單中的任一詞）", lambda s: check_words(s) == [], README_T, "第 96 輪測試", f"第 96 輪{sorted(WORDS)[0]}測試"),
    ]
    for name, check, src, old, new in rows:
        bad = mut(src, old, new)
        assert bad is not None, f"反證找不到原字：{name}"
        try:
            ok = check(bad)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"✅ {name}")
    print("第 96 輪測試全部通過")
