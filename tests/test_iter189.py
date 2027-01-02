"""第 189 輪：四段長說明收進「說明」，防誤讀的句子留在外面、原文保留（R1114）。不連外、不連資料庫。"""
import re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_iter61 import WORDS

APP, CMP = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("app.js", "compare.js"))


def _old(f):
    r = subprocess.run(["git", "show", f"fb64e11:site/{f}"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def test_short():
    for src, name, must in ((APP, "blShort", ("資料日", "正 = 偏流入", "點一列看成分股")), (APP, "etfShort", ("不等於看空", "不代表未來")),
                            (APP, "hdShort", ("申購多的日子增持會偏多", "贖回多的日子減持會偏多", "沒有換算")), (CMP, "dvShort", ("和官方殖利率算法不同", "不代表未來", "股價下跌時會變高"))):
        t = src[src.index(f"  const {name} = "):]
        t = t[:t.index(";\n")]
        assert all(w in t for w in must) and src.count(f"noteHTML({name}, ") == 1 and not [w for w in WORDS if w in t.replace("借券賣出", "").replace("不等於看空", "")], name   # 兩個都是原本就有的寫法


def test_kept():
    """原文逐句都還在。"""
    for src, f, a, b in ((APP, "app.js", "成交量為張、成交額為億元", "${ETF_DIV_NOTE}"), (APP, "app.js", "台股為張（四捨五入", "同一個持股日的收盤。'}"), (CMP, "compare.js", "配息率 = 近一年（365 天）", "時不計算（--）。")):
        old = _old(f)
        if old:
            t = old[old.index(a):].replace('增減 = 今日餘額 − 前日餘額', '增減 = 最新一天餘額 − 前一日餘額').replace(   # 第 194 輪 B194-2；第 297 輪 R1442
                '股票分割、配股會讓數量跳增而權重幾乎不變，這裡沒有還原。', '配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算，數量會跳動而權重幾乎不變。')
            assert t[:t.index(b) + len(b)] in src.replace('（今年和去年的除息都落在這 365 天、今年次數已達去年時，不含去年較早、和最近一次相隔 200 天以上的那次）', ''), a   # 第 257 輪 R1364 補的一句


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
