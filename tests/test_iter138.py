"""第 138 輪測試（不連網、不連資料庫）：日線起點之前的上櫃面額變更（STOCK_SPLITS），歷年股利換成目前的每股。
實際資料只讀 site/data，還沒重新匯出時略過。執行：python3 tests/test_iter138.py"""
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import test_iter125 as T  # noqa: E402
from test_iter61 import WORDS  # noqa: E402

EXP, STK, README, D = T.EXP, T.STK, T.README, date.fromisoformat
# 官方清單（櫃買中心 pvChgRslt）：代號、恢復買賣日期、換股率
OFFICIAL = {"6613": ("2022-08-29", 2), "6548": ("2022-09-05", 2.5), "5536": ("2022-09-19", 2), "3093": ("2022-12-12", 4), "6763": ("2024-09-09", 10), "5278": ("2024-12-09", 10), "5314": ("2025-03-31", 20)}
# 改後的歷年現金股利（用官方每次股利另外算過）
WANT = {"6613": {2021: 4, 2022: 6, 2023: 8.493}, "6548": {2021: 0.6394, 2022: 1.388, 2023: 1.6077}, "5536": {2021: 6, 2022: 7.5, 2023: 11.6812}, "3093": {2021: 1.05, 2022: 1.575, 2023: 3},
        "6763": {2022: 0.8, 2023: 1.51, 2024: 1.82, 2025: 1.6}, "5278": {2021: 1.2489, 2022: 1.3726, 2023: 1.0207, 2024: 0.6258, 2025: 0.7135}, "5314": {2024: 0.09, 2025: 0.2744}}


def splits(src=EXP):
    ns = {"date": date}
    i = src.index("STOCK_SPLITS = {")
    exec(src[i:src.index("CAP_TYPES = ", i)], ns)
    return ns["STOCK_SPLITS"]


def check_table(src=EXP):
    return splits(src) == {c: ((D(d), m, 0),) for c, (d, m) in OFFICIAL.items()}


def check_wire(src=EXP):
    """匯出那一行：變更前的除以倍數、變更當天以後不變；日線補到變更日以前時由日線處理，不算兩次；其他公司不變。"""
    n = {**T.fns(src), "STOCK_SPLITS": splits(src), "ev_from": D("2021-01-04"), "ev": []}
    ln = next(x for x in src.splitlines(True) if '**({"dvy": {"f": str(ev_from)' in x)
    a = [T.off("2024-09-08", "息", a=(5.0, 5.0, None)), T.off("2024-09-09", "息", a=(0.7, 0.7, None))]

    def run(code, d0):
        ns = {**n, "code": code, "events": {code: a}, "d_": [D(d0)]}
        exec("X = {\n" + ln + "}", ns)
        return ns["X"]["dvy"]
    raw = {"f": "2021-01-04", "y": [[2024, 5.7, 0, 2]]}
    return (run("6763", "2025-10-30") == {"f": "2021-01-04", "y": [[2024, 1.2, 0, 2]], "k": [["2024-09-09", 10, 0]], "o": [["2024-09-08", 5.0]]}
            and run("6763", "2024-01-02") == raw and run("2330", "2025-10-30") == raw)


def test_code():
    assert check_table() and check_wire()
    assert "上櫃較早的面額變更沒有資料" not in STK and "上櫃 ETF 的分割沒有資料" in STK


def test_data():
    fs = {c: json.loads((ROOT / f"site/data/stocks/{c}.json").read_text(encoding="utf-8")) for c in WANT if (ROOT / f"site/data/stocks/{c}.json").exists()}
    if len(fs) < len(WANT) or not all("k" in s["dvy"] for s in fs.values()):
        return print("  site/data 還沒重新匯出，略過實際資料")
    for c, w in WANT.items():
        y = fs[c]["dvy"]
        got = {r[0]: r[1] for r in y["y"]}
        assert all(abs(got[k] - v) < 0.0002 for k, v in w.items()), (c, got)
        assert y["k"] == [[OFFICIAL[c][0], OFFICIAL[c][1], 0]] and all(o[0] < OFFICIAL[c][0] for o in y["o"]), c
    print(f"  實際資料 {len(WANT)} 檔相符")


def test_contrast():
    tbl = [("倍數寫錯", check_table, '"2022-09-05", 2.5', '"2022-09-05", 2'), ("日期寫錯", check_table, '"2025-03-31", 20', '"2025-03-13", 20'), ("沒有接上", check_wire, "*(s for s in STOCK_SPLITS.get(code, ()) if s[0] < d_[0]), ", ""),
           ("日線補齊後算兩次", check_wire, " if s[0] < d_[0]), *stock_splits", "), *stock_splits")]
    for name, f, a, b in tbl:
        assert EXP.count(a) == 1, (name, EXP.count(a))
        assert not f(EXP.replace(a, b)), name
    print(f"  反證 {len(tbl)} 項都被擋下")


def test_docs():
    assert README.count("python3 tests/test_iter138.py ") == 1 and README.count("- 第 138 輪上櫃較早的面額變更：") == 1
    s = "\n".join([*(ln for ln in (README + EXP + STK).splitlines() if "第 138 輪" in ln), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/138").glob("*.md"))])
    assert not [w for w in WORDS if w in s], [w for w in WORDS if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
    print("test_iter138 全部通過")
