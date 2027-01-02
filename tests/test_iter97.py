"""第 97 輪（不連網、不連資料庫）：Q92-2 股利卡「以收盤計算 X%」後補口徑括號、Q92-1 歷年股利（配息）卡全文補 4 位小數一句、
Q95-3 月營收兩個檢視補年增基期一句。dvSumHTML、dvyHTML、renderRevenueYoY 取 stock.js 的原始碼在 node 執行；實際資料只讀 site/data；
最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter97.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402
import test_iter83 as T83  # noqa: E402
import test_iter84 as T84  # noqa: E402
import test_iter90 as T90  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, STK, HTML, README = (SRC(p) for p in ("site/app.js", "site/stock.js", "site/index.html", "README.md"))
_grab, _node, _mut = T56._grab, T56._node, T52._mut
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
OLD_STK = "95635b7f"
README_T = "python3 tests/test_iter97.py                     # 第 97 輪測試（股利卡殖利率口徑、歷年股利 4 位小數、月營收年增基期的說明）"
PAREN = "（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）"
PSRC = PAREN.replace("近 365 天", "${old.length ? '以上' : '近 365 天'}")      # 第 257 輪 R1364：原始碼裡的寫法
DVY = {False: "現金股利照證交所、櫃買中心公告的每股金額，每次四捨五入到小數 4 位後相加；官方金額常有零頭（例如 6.000035 元），所以合計可能是 14.9993 這類數字。",
       True: "配息照證交所、櫃買中心公告的每單位金額，每次四捨五入到小數 4 位後相加；官方金額常有零頭（例如 6.000035 元），所以合計可能是 14.9993 這類數字。"}
REV = "去年同月營收很小時，年增會非常大；去年同月是負數時，官方以去年的絕對值當分母，今年比去年多就是正值；去年同月是 0 時沒有年增，寫「--」。"


# ─── Q92-2 股利卡括號（R482）：只有算出比率的分支有；ETF 不顯示這一行 ─────────────
S1 = "近一年現金股利合計 <b>1</b> 元（1 次）"
SUMS = [   # 除權息、股本事件、收盤、預期（None = 不顯示）
    ("[D('2026-07-10', 1)]", "[]", "50", S1 + "，以收盤計算 2.00%" + PAREN),
    ("[D('2026-04-29', 1.90885)]", "[]", "50", "近一年現金股利合計 <b>1.9089</b> 元（1 次），以收盤計算 3.82%" + PAREN),
    ("[D('2026-07-10', 1)]", "[{ d: '2026-05-10', t: '減' }]", "50", S1 + "；期間有配股或其他股本變動，每股基準不同，不計算比率"),
    ("[D('2026-07-10', 1)]", "[]", "undefined", S1), ("[D('2026-07-10', 1)]", "[]", "0", S1),
    ("[D('2026-07-10', 1), D('2026-08-10', null, '權息', 's')]", "[]", "50", "近一年有除權息的官方表沒有拆開現金與配股，不計算現金股利合計"),
    ("[D('2025-12-14', 1)]", "[]", "50", None)]
SUM_LINE = "  if (dvh && !E && data.dv) dvh.parentElement.insertAdjacentHTML('afterend', dvSumHTML("


def check_sum(stk=STK):
    o = _node(T52.AT + "\n".join(_grab(APP, n) for n in ("fmt", "isNum")) + "\n" + T83.DV_JS + "\n".join(_grab(stk, n) for n in ("dfmt", "dvYear", "dvSumHTML")) +
              f"\nconsole.log(JSON.stringify([{', '.join(f'dvSumHTML({d}, {e}, {c})' for d, e, c, _ in SUMS)}]));")
    if o in (None, "ERR"):
        return o is None
    note = lambda t: f'<div class="small val-note">{t}</div>' if t else ""
    return o == [note(t) for *_, t in SUMS] and stk.count(PSRC) == 1 and stk.count(SUM_LINE) == 1


def test_sum():
    assert check_sum()


# ─── Q92-1 歷年股利 4 位小數（R483）：放在「今年只算到資料日。」之前，股票／ETF 只換兩個詞 ─────
def check_dvy(stk=STK):
    fn = _grab(stk, "dvyHTML")
    return (all(DVY[e] + "今年只算到資料日。" in T90.FULL[e] for e in (False, True)) and fn.count("小數 4 位") == 1
            and "小數 4 位" not in _grab(stk, "divHTML") and T90.check_card(stk))


def test_dvy():
    assert check_dvy()


# ─── Q95-3 月營收年增基期（R484）：今年 vs 去年全文句尾、近 36 個月小字句尾，既有句子不變 ───────
def check_rev(stk=STK):
    fn = _grab(stk, "renderRevenue")
    if stk.count(REV) != 2 or "累計年增 = 當年 1 月至該月合計 ÷ 去年同期 − 1，去年同期合計是 0 或負數時寫「--」。" + REV + "</div>`;" not in fn:
        return False
    rows = sorted([[2025, 1, -100000, None, None, None, 0], [2026, 1, 50000, None, 150.0, None, 0], [2025, 2, 0, None, None, None, 0], [2026, 2, 60000, 20.0, None, None, 0]])
    o = T84._rev(stk, f"console.log(JSON.stringify(R({json.dumps(rows)})));")
    if o in (None, "ERR"):
        return o is None
    return (o.count(REV) == 1 and "年增是官方公布值，一般等於該月 ÷ 去年同月 − 1；累計只算兩年都有資料的月份。月增是和上個月比較的官方公布值，1、2 月常受農曆年假期影響。"
            + REV + "</div></details>" in o and o.index("<details") < o.index(REV))


def test_rev():
    assert check_rev()


# ─── 檔案、文件、用詞 ───────────────────────────────────────────────
def check_files(html=HTML, readme=README):
    v = re.search(r'stock\.js\?v=(\w+)"', html).group(1)
    rl = readme.splitlines()
    t = [k for k, ln in enumerate(rl) if ln.startswith("python3 tests/test_iter96.py ")]
    r = [k for k, ln in enumerate(rl) if ln.startswith("- 第 97 輪網站說明文字：")]
    return (v == SHA(STK) != OLD_STK and html.count("?v=") == 6 and len(t) == 1 and rl[t[0] + 1] == README_T
            and len(r) == 1 and rl[r[0] - 1].startswith("- 第 95 輪網站小項：") and all(s in rl[r[0]] for s in ("（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用去年的股利）", "小數 4 位", "近 36 個月", "不改匯出")))


def check_words(txt=None):
    new = [PAREN, REV, *DVY.values(), SRC("tests/test_iter97.py")] + [ln for ln in README.splitlines() if "第 97 輪" in ln]
    ds = [ROOT / "docs" / "iterations" / "97" / n for n in ("02-pm.md", "03-design.md")]
    s = txt or "\n".join(new + [x.read_text(encoding="utf-8") for x in ds if x.exists()])
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_files_words():
    assert check_files()
    assert check_words() == [], check_words()


# ─── 實際資料：句子裡的例子 6.000035、14.9993 是 2330 的真實數字（只讀 site/data）──────────
def check_data(S=ROOT / "site" / "data"):
    p = S / "stocks" / "2330.json"
    if not p.exists():
        return True
    d = json.loads(p.read_text(encoding="utf-8"))
    return [2024, 14.9993] in [r[:2] for r in (d.get("dvy") or {}).get("y", [])] and any(r.get("c") == 6.000035 for r in d.get("dv") or [])


def test_data():
    assert check_data()


def test_contrast():
    rows = [
        ("括號沒加", check_sum, STK, "%" + PSRC + "`", "%`"), ("不計算比率也加", check_sum, STK, "每股基準不同，不計算比率'", "每股基準不同，不計算比率" + PAREN + "'"),
        ("沒有收盤也加", check_sum, STK, PSRC + "` : ''}", PSRC + "` : '" + PAREN + "'}"), ("括號改字", check_sum, STK, "上方「殖利率」是官方值", "上方殖利率是官方值"),
        ("ETF 也顯示", check_sum, STK, "if (dvh && !E && data.dv) dvh", "if (dvh && data.dv) dvh"),
        ("歷年股利少一句", check_dvy, STK, "所以合計可能是 14.9993 這類數字。` +", "` +"), ("ETF 也寫每股", check_dvy, STK, "每${etf ? '單位' : '股'}金額", "每股金額"),
        ("ETF 也寫現金股利", check_dvy, STK, "    `${k}照證交所", "    `現金股利照證交所"), ("寫成 2 位", check_dvy, STK, "四捨五入到小數 4 位後相加", "四捨五入到小數 2 位後相加"),
        ("放在今年只算之後", check_dvy, STK, "今年只算到資料日。本站除權息資料", "本站除權息資料"),
        ("股利與填息卡也加", check_dvy, STK, "ETF_DIV_FULL : '填息日", "ETF_DIV_FULL : '小數 4 位填息日"),
        ("今年 vs 去年少一句", check_rev, STK, "農曆年假期影響。" + REV, "農曆年假期影響。"), ("近 36 個月少一句", check_rev, STK, "寫「--」。" + REV, "去年同期 − 1。"),
        ("句子改字", check_rev, STK, "以去年的絕對值當分母", "以去年當分母"),
        ("插在月增之前改了舊句", check_rev, STK, "累計只算兩年都有資料的月份。月增是", "累計只算兩年都有資料的月份。" + REV + "月增是"),
        ("stock.js 版本沒更新", check_files, HTML, SHA(STK), OLD_STK), ("README 少測試行", check_files, README, README_T, ""),
        ("README 少一段", check_files, README, "- 第 97 輪網站說明文字：", "- 第 97 輪 "), ("README 少不改匯出", check_files, README, "只改網站文字，不改匯出。", "只改網站文字。"),
    ]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (ArithmeticError, AttributeError, IndexError, KeyError, NameError, SyntaxError, TypeError, ValueError, StopIteration):
            bad = True
        if not bad:
            miss.append(name)
    assert not miss, miss
    assert all(check_words(w) for w in WORDS)
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
