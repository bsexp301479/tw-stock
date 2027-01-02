"""第 270 輪測試：除權後、新股上市前的市值與族群權重。不連網、不連資料庫。執行：python3 tests/test_iter270.py"""
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from twstock import export  # noqa: E402

EXP, STK = ((ROOT / f).read_text(encoding="utf-8") for f in ("twstock/export.py", "site/stock.js"))
D = [date(2026, 7, 1) + timedelta(days=i) for i in range(150)]
EX = "2026-07-11"                                               # 第 11 天除權


def check_wait(f=export.bonus_wait, g=export.bonus_mult):
    iss = [1000] * 30 + [1500] * 120                            # 7/31 新股上市
    a = f(D, iss, [[EX, 1.5, 0, 2]])
    never = f(D, [1000] * 150, [[EX, 1.5, 0, 2]])
    unk = f(D, [1000] * 30 + [1100] * 120, [[EX, 0, 0, 2]])
    one = f(D, [1000] * 30 + [1009] * 120, [[EX, 0, 0, 2]])      # 第 271 輪 QA270-1：配股約 1%，捨去後不到 1%
    return (one == [(EX, 0, "2026-07-31")] and a == [(EX, 1.5, "2026-07-31")] and [g(a, x) for x in ("2026-07-10", EX, "2026-07-30", "2026-07-31")] == [1, 1.5, 1.5, 1]
            and never == [(EX, 1.5, "2026-10-10")] and unk == [(EX, 0, "2026-07-31")] and g(unk, EX) == 1
            and f(D, [None] * 150, [[EX, 1.5, 0, 2]]) == [] and f(D, iss, []) == [] and g([], EX) == 1)


def check_wire(src=EXP, stk=STK):
    return ("* ni * bonus_mult(bw, str(day)) / YI}" in src and "abs(shares[code] / n_ - 1) <= 0.02 else []" in src and '**({"w": mw} if mw else {})' in src
            and "除權、還沒上市的新股`" in stk and "除權的新股還沒上市，市值會少算`" in stk)


if __name__ == "__main__":
    assert check_wait() and check_wire()
    assert not check_wait(g=lambda bw, day: 1) and not check_wire(src=EXP.replace(" * bonus_mult(bw, str(day))", ""))
    print("test_iter270 OK")
