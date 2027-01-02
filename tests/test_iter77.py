"""第 77 輪（不連網、不連資料庫）：金融、保險等業別的 ROE（F75-延伸a）。
F77-1、F77-2 匯出 bs、bt、screen.json 全部業別都有 roe，非一般業仍沒有 dr、drp；F77-3 個股頁、F77-4 比較頁、F77-5 選股與名詞說明。
改前程式由現行原始碼把本輪的字串換回去重建（雜湊須等於改前），一般業改前、改後的輸出逐值相同。
site/data 還是第 76 輪以前的匯出（非一般業沒有 roe）時，實際資料檢查印「略過」。最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter77.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import export  # noqa: E402
import test_iter45 as T45  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter63 as T63  # noqa: E402
import test_iter65 as T65  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
EXP, STK, APP, CMP, HLP, HTML, README, ITER, PM = (SRC(p) for p in (
    "twstock/export.py", "site/stock.js", "site/app.js", "site/compare.js", "site/help.js", "site/index.html", "README.md", "docs/iterations/README.md",
    "docs/iterations/77/02-pm.md"))
_grab, _grab_py, _node, _mut, WORDS = T63._grab, T52._grab_py, T63._node, T52._mut, T75.WORDS
H12, SHA = (lambda s: hashlib.sha1(s.encode()).hexdigest()[:12]), (lambda s: hashlib.sha1(s.encode()).hexdigest()[:8])
NON = ("fh", "basi", "bd", "ins", "mim")                                  # 金控、銀行、證券、保險、其他
Q12, C, B = T75.Q12, T63.C, T63.B

# ─── 逐字（02-pm.md 二之一）：(改後, 改前)，每個改後字串在檔案內正好 1 次 ─────────────────
R_EXP = [
    ('的 bs：q、roe、roep、rn、（一般業）dr、drp、bv、bvp（第 77 輪：ROE 全部業別都算）；', '的 bs：q、（一般業）roe、roep、rn、dr、drp、bv、bvp；'),
    ('    roe, rn = bs_roe(cum, bal, y, q)\n    out = {"q": y * 100 + q, "roe": roe, "roep": bs_roe(cum, bal, y - 1, q)[0], **({"rn": rn} if rn else {})}\n'
     '    if tbl == "ci":\n        out.update(dr=bs_dr(row), drp=bs_dr(p))\n',
     '    out = {"q": y * 100 + q}\n    if tbl == "ci":\n        roe, rn = bs_roe(cum, bal, y, q)\n'
     '        out.update(roe=roe, roep=bs_roe(cum, bal, y - 1, q)[0], **({"rn": rn} if rn else {}), dr=bs_dr(row), drp=bs_dr(p))\n'),
    ('（同 bs_stock 的最新一季）；沒有資料、非一般業的 dr → None。', '（同 bs_stock 的最新一季）；非一般業、沒有資料 → None。'),
    ('    b = bs_stock(cum, bal, tbl) or {}\n', '    b = (bs_stock(cum, bal, tbl) if tbl == "ci" else None) or {}\n'),
    ('每股淨值；第 77 輪起非一般業有 roe、bv）。', '每股淨值；非一般業只有 bv）。'),
    ('    return {"roe": [bs_roe(cum, bal, *divmod(k, 100))[0] for k in qs], **({"dr": [bs_dr(r) for r in rows]} if tbl == "ci" else {}),\n'
     '            "bv": [_f(r and r[4]) for r in rows]}\n',
     '    bv = [_f(r and r[4]) for r in rows]\n    if tbl != "ci":\n        return {"bv": bv}\n'
     '    return {"roe": [bs_roe(cum, bal, *divmod(k, 100))[0] for k in qs], "dr": [bs_dr(r) for r in rows], "bv": bv}\n'),
    ('bs 檔數、ROE（全部業別）與負債比（一般業）有值的檔數。', 'bs 檔數、一般業 ROE／負債比有值的檔數。'),
    ('for b in bs.values() if "dr" in b]\n', 'for b in bs.values() if "roe" in b]\n'),
    ('''f"ROE {sum(b['roe'] is not None for b in bs.values()):,}／{len(bs):,} 檔、一般業負債比 {''',
     '''f"一般業 ROE {sum(b['roe'] is not None for b in ci):,}／{len(ci):,} 檔、負債比 {'''),
]
OLD_PY = {"bs_stock": "355f3054ac04", "bs_screen": "dd20868c95a9", "bs_note": "6e79e42f405f", "bs_trend": "c864100580ea"}   # 改前（同 test_iter63 原值）
NA_T = "負債比只計算一般業；金融、保險等業別的負債以存款、保單準備為主，和一般業不能直接比較"
F_NEW = ("金融、保險等業別的負債以存款、保單準備為主，不計算負債比；ROE 的算法各業別相同，但資本結構不同，金融、保險等業別和一般業並列時要留意。"
         "保險業 2026 年起改用 IFRS 17 編製，保險公司與含保險子公司的公司，2026 年各季 ROE 的一年前同季權益是改用前申報的數字。")
F_OLD = "金融、保險等業別的負債以存款、保單準備為主，不計算 ROE 與負債比。"
JS_OPTS = "  const opts = [['roe', 'ROE'], ['dr', '負債比'], ['bv', '每股淨值']].filter(([k]) => T[k]);   // 第 77 輪：金融、保險等業別沒有 dr\n"
R_STK = [
    (f"'{NA_T}'", f"'ROE、{NA_T}'"),
    ("['ROE（近 4 季）', ...(B.roe != null ?", "['ROE（近 4 季）', ...(!ci ? NA : B.roe != null ?"),
    (f"不是累計。{F_NEW}';", f"不是累計。{F_OLD}';"),
    (JS_OPTS, "  const opts = T.roe && T.dr ? [['roe', 'ROE'], ['dr', '負債比'], ['bv', '每股淨值']] : [['bv', '每股淨值']];\n"),
    ("季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）`;", "季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）${opts.length > 1 ? '' : '；金融、保險等業別不計算 ROE 與負債比'}`;"),
    ("的一年前同季權益）。負債比只計算一般業。';", "的一年前同季權益）。ROE、負債比只計算一般業。';"),
]
R_CMP = [
    ("s.x.bt && !s.x.bt.dr)", "s.x.bt && !s.x.bt.roe)"),
    ("不是一般業，不計算負債比。` : ''}", "是金融、保險等業別，不計算 ROE 與負債比。` : ''}"),
    ("的季報資料。` : ''}</div>` : '')}</section>`;", "的季報資料。` : ''}</div>` : fq.length ? `<div class=\"muted small\" style=\"margin-top:14px\">${fq.join('、')} "
     "是金融、保險等業別，不計算 ROE 與負債比，所以沒有季線。</div>` : '')}</section>`;"),
]
C_NOTE = "  // 第 52 輪 F52-5：資產負債表（最新一季；null = 資料不足、金融等業別的負債比 → 不符合）\n"
C_T = "最新一季的近 4 季 ROE（近 4 季淨利 ÷ 一年前同季底與本季底權益的平均）；含金融、保險等業別，這些業別的資本結構和一般業不同"
C_B = ("ROE、負債比用和季報條件同一季的季底資產負債表：ROE = 近 4 季歸屬母公司淨利 ÷ 一年前同季底與本季底權益的平均，負債比 = 負債總計 ÷ 資產總計"
       "（只計一般業，金融、保險等業別不列入）；新上市沒有一年前同季權益的股票不計算 ROE。")
R_APP = [
    (C_NOTE, "  // 第 52 輪 F52-5：資產負債表（最新一季；null = 金融等業別、資料不足 → 不符合）\n"),
    (f"title: '{C_T}' }},", f"title: '{C_T.split('；')[0]}；只計一般業，金融、保險等業別不列入' }},"),
    (C_B, C_B.replace("ROE、負債比用和", "ROE、負債比只計一般業，用和").replace("（只計一般業，金融、保險等業別不列入）", "")),
]
R_HLP = [("不計算負債比；ROE 的算法相同，但資本結構不同，和一般業並列時要留意。', '看條件選股'", "不計算 ROE 與負債比。', '看條件選股'")]
FILES = {"stock.js": (STK, R_STK, "749bde13", "b288acdd"), "compare.js": (CMP, R_CMP, "c98ea0a0", "2c5349d0"),
         "app.js": (APP, R_APP, "acb1e66a", "33e4658c"), "help.js": (HLP, R_HLP, "f47f5f6c", "304ff0a8")}   # (檔, 取代, 改前, 本輪套用後)
README_T = "python3 tests/test_iter77.py                     # 第 77 輪測試（金融、保險等業別的 ROE：個股頁、走勢、比較頁、選股）"
README_R = ("- 第 77 輪金融、保險等業別的 ROE：匯出時所有業別都計算近 4 季 ROE（公式和一般業相同），非一般業 42 檔的 `bs` 多 `roe`、`roep`（算不出時 `rn`）、`bt` 多 `roe`，"
            "`screen.json` 的 `roe` 從這一輪起也含這些公司，所以選股 ROE 條件的檔數會增加；負債比（`dr`、`drp`）仍只計一般業。網站：個股頁 ROE 格與走勢顯示數字，"
            "負債比格照舊寫「不適用」；比較頁可以並列 ROE 季線。保險業 2026 年起改用 IFRS 17 編製，2026 年各季 ROE 的一年前同季權益是改用前申報的數字，本站不調整。"
            "不新增或修改資料表、不發外部請求、不改收集與 check。")
ITER_H = "- 第 77 輪（2026-12-13 使用者選 F75-延伸a 金融業 ROE，五角色）。"
KNOWN = {  # 二之一 B：202304～202603 的 bt.roe（資料日 2026-12-11）
    "2881": [9.7, 10.2, 12.4, 14.2, 17.2, 17.8, 13.8, 12.8, 12.5, 11.7, 16.0, 13.8], "2882": [7.3, 10.6, 11.4, 11.8, 13.2, 12.1, 10.3, 9.0, 11.8, 12.7, 14.6, 13.6],
    "2801": [7.3, 7.2, 7.3, 7.4, 7.7, 7.6, 8.4, 8.7, 8.4, 8.7, 9.2, 9.5], "2820": [5.5, 5.0, 5.1, 5.3, 5.5, 5.2, 6.6, 6.5, 6.8, 7.6, 8.4, 8.8],
    "6005": [10.9, 11.1, 11.7, 11.6, 11.8, 10.4, 10.6, 11.8, 13.1, 17.0, 25.1, 23.4], "2850": [17.9, 19.5, 20.3, 18.4, 18.0, 16.5, 18.3, 18.2, 19.4, 21.4, 24.0, 30.9],
    "2207": [42.3, 42.3, 36.3, 30.3, 28.3, 27.9, 24.1, 24.2, 23.0, 25.5, 28.8, 26.5], "2905": [-21.2, -5.1, 6.1, -6.3, 9.0, 1.7, -7.7, 2.3, 4.7, 3.0, 10.0, -184.9]}


def _old(src, rep):
    for new, old in rep:
        assert src.count(new) == 1, new
        src = src.replace(new, old)
    return src


# ─── 匯出（驗收 1～7）────────────────────────────────────────────────
def _ns(src):
    ns = dict(vars(export))
    for n in ("bs_stock", "bs_screen", "bs_trend", "bt_stock", "bs_note"):
        exec(_grab_py(src, n), ns)
    return ns


def check_export(src=EXP):
    n, o = _ns(src), _ns(_old(EXP, R_EXP))
    cum, bal = T75._world()
    i_, e_, neg, _ = T63._cases()
    worlds = [(cum, bal), T75._world(skip={(2025, 3)}), T75._world(first=(2025, 3)), (T63.CUM, T63.BAL), i_, e_, neg,
              (T52.CUM, {(2026, 3): B(None), (2025, 3): B(5)}), (T52.CUM, T52.BAL1), (None, None), ({}, bal), (cum, None)]
    J = lambda x: json.dumps(x)                                            # 鍵順序也要相同
    ci_same = all(J(n["bs_stock"](c, b, "ci")) == J(o["bs_stock"](c, b, "ci")) and J(n["bs_screen"](c, b, "ci")) == J(o["bs_screen"](c, b, "ci"))
                  and (not c or not b or J(n["bt_stock"](c, b, "ci")) == J(o["bt_stock"](c, b, "ci"))) for c, b in worlds)
    rns = set()
    for c, b in worlds:
        s = n["bs_stock"](c, b, "ci")
        for t in NON:
            f, g = n["bs_stock"](c, b, t), n["bs_screen"](c, b, t)
            if s is None:
                if f is not None or g != {"roe": None, "dr": None}:
                    return False
                continue
            rns.add(f.get("rn"))
            T, Tc = n["bt_stock"](c, b, t), n["bt_stock"](c, b, "ci")
            if not (list(f) == [k for k in s if k not in ("dr", "drp")] and all(f[k] == s[k] for k in f) and g == {"roe": s["roe"], "dr": None}
                    and (f["roe"] is None) == ("rn" in f) and list(T) == ["q", "roe", "bv"] and all(T[k] == Tc[k] and len(T[k]) == len(T["q"]) for k in T)
                    and T["roe"][-1] == f["roe"] and (len(T["q"]) < 5 or T["q"][-5] != T["q"][-1] - 100 or T["roe"][-5] == f["roep"])):
                return False
    eq = n["bs_stock"](cum, {(2026, 3): B(3000), (2025, 3): B(1000, pe=2000)}, "ins")     # 本季沒有母公司權益 → 權益總計；去年用母公司權益
    note = {"1": {"q": 202603, "roe": 20.0, "dr": 35.2}, "2": {"q": 202603, "roe": None, "rn": "a", "dr": 41.0}, "3": {"q": 202603, "roe": 9.5, "bv": 1.0},
            "4": {"q": 202603, "roe": None, "rn": "a", "bv": 2.0}}
    return (ci_same and rns >= {None, "a", "c", "i", "e"} and eq["roe"] == export._r1(export.fin_ni4(cum, 2026, 3) * 2, 5000)
            and n["bs_note"](True, note) == "  📌 資產負債表 2026Q3：個股 4 檔；ROE 2／4 檔、一般業負債比 2／2 檔"
            and n["bs_note"](True, {}) == "  📌 資產負債表 --：個股 0 檔；ROE 0／0 檔、一般業負債比 0／0 檔" and n["bs_note"](False, {}) == o["bs_note"](False, {}))


def check_py(src=EXP):
    """四個函式逐字（換回改前後雜湊 = 改前）、其他函式與 SQL 數不變。"""
    old = _old(src, R_EXP)
    return ({k: H12(_grab_py(old, k)) for k in OLD_PY} == OLD_PY and {k: H12(_grab_py(src, k)) for k in T63.HASH_PY} == T63.HASH_PY
            and T75.PY_FN in src and len(re.findall("SELECT", src)) == T61.SELECTS and sum("第 77 輪" in l for l in src.splitlines()) == 2)


def test_export():
    assert check_export()
    assert check_py()


# ─── 個股頁（驗收 8～16）──────────────────────────────────────────────
def _page(stk):
    k = KNOWN
    bv = [54.91, 61.34, 64.15, 61.64, 62.3, 59.88, 53.47, 61.8, 62.96, 65.3, 81.22, 85.91]
    run = T75.RUN.split("const out = [at(undefined)")[0] + f"const R1 = {json.dumps(k['2881'])}, R5 = {json.dumps(k['2905'])}, BV = {json.dumps(bv)};" + r"""
const FB = { q: 202603, roe: 13.8, roep: 12.8, bv: 85.91, bvp: 61.8 }, FT = { q: Q12, roe: R1, bv: BV }, OB = { q: 202603, bv: 85.91, bvp: 61.8 }, OT = { q: Q12, bv: BV };
const out = { w: at(1024)(FB, FT, F('fh')), n: at(403)(FB, FT, F('bd')), dr: at(1024)(FB, FT, F('ins'), 'dr'), bv: at(1024)(FB, FT, F('basi'), 'bv'),
  neg: at(1024)({ ...FB, roe: -184.9, roep: 2.3 }, { q: Q12, roe: R5, bv: BV }, F('mim')), old: at(1024)(OB, OT, F('fh'), 'roe'),
  ci: at(1024)(G, T12, F('ci')), cin: at(375)(G, T12, F('ci'), 'dr'), cibv: at(1024)(G, T12, F('ci'), 'bv'), cinull: at(1024)({ ...G, roe: null, rn: 'a' }, T12, F('ci')) };
for (const rn of ['a', 'c', 'i', 'e']) out[rn] = at(1024)({ ...FB, roe: null, roep: null, rn }, { q: Q12, roe: R1.slice(0, 11).concat(null), bv: BV }, F('fh'));
at(1024)(FB, FT, F('fh')); if (CLICK) CLICK({ target: { closest: () => ({ dataset: { v: 'bv' } }) } }); out.sw = { ls: LS['tw.btV'], set: SET };
console.log(JSON.stringify(out));"""
    return _node(T75._js(stk)[:-len(T75.RUN)] + run), bv


SEG2 = '<div class="seg" id="btSeg"><button data-v="roe" class="{}">ROE</button><button data-v="bv" class="{}">每股淨值</button></div>'


def check_card(stk=STK):
    (o, bv), (p, _) = _page(stk), _page(_old(STK, R_STK))
    if o in (None, "ERR") or p in (None, "ERR"):
        return o is None
    if any(r.get("err") for r in o.values()):
        return False
    cells = lambda r: re.findall(T52.CELL, r["after"][r["after"].index('<div class="metrics bs"'):])
    box, R1 = (lambda r: T63._box(r) or ""), KNOWN["2881"]
    na, reason = (NA_T, "負債比", "不適用", "只計算一般業"), {"a": "沒有一年前同季的權益資料", "c": "本季沒有權益資料", "i": "近 4 季淨利資料不足", "e": "平均權益為負或零，不計算"}
    t = lambda k, n=12: T63.TITLE[k].format(n=n)
    chg = lambda r: r["after"].replace(F_NEW, F_OLD).replace("同季權益）。負債比只計算一般業。", "同季權益）。ROE、負債比只計算一般業。")
    return (cells(o["w"])[:2] == [(T52.T_ROE, "ROE（近 4 季）", "13.8%", "一年前 12.8%"), na] and cells(o["neg"])[0][2:] == ("-184.9%", "一年前 2.3%")
            and [cells(o[k])[0][2:] for k in reason] == [("--", v) for v in reason.values()] and all(cells(o[k])[1] == na for k in (*reason, "old", "n", "neg"))
            and cells(o["old"])[0][2:] == ("--", "資料不足") and "btSeg" not in box(o["old"]) and t("bv") in box(o["old"]) and T63._bars_ok(box(o["old"]), "bv", bv, Q12)
            and SEG2.format("on", "") in box(o["w"]) and t("roe") in box(o["w"]) and T63._bars_ok(box(o["w"]), "roe", R1, Q12)
            and t("roe") in box(o["n"]) and T63._bars_ok(box(o["n"]), "roe", R1, Q12) and box(o["dr"]) == box(o["w"]) and o["dr"]["ls"] == "dr"
            and SEG2.format("", "on") in box(o["bv"]) and f'<span id="btT">{t("bv")}</span>' in box(o["bv"]) and T63._bars_ok(box(o["bv"]), "bv", bv, Q12)
            and T63._bars_ok(box(o["neg"]), "roe", KNOWN["2905"], Q12) and T63._bars_ok(box(o["a"]), "roe", R1[:11] + [None], Q12)
            and o["sw"]["ls"] == "bv" and o["sw"]["set"]["#btT"] == t("bv") and T63._bars_ok(o["sw"]["set"]["#btBars"], "bv", bv, Q12)
            and o["w"]["after"].count(F_NEW) == 1 and T63.FULL.endswith("的一年前同季權益）。負債比只計算一般業。") and box(o["w"]).endswith("</div>" + T63.NOTE + "</div>")
            and all(chg(o[k]) == p[k]["after"] for k in ("ci", "cin", "cibv", "cinull")) and T63.SEG.format("on", "", "") in box(o["ci"])   # 一般業只差說明兩段
            and all(w not in json.dumps(o, ensure_ascii=False) for w in ("undefined", "NaN", "null%")))


# ─── 比較頁（驗收 17～19；A1 = 2330、F1 = 2881、F2 = 2882、N1 = 6005、E1 = ETF、O1 O2 = 第 76 輪以前的匯出）────────
R2330 = [26.2, 25.5, 26.4, 28.3, 30.3, 31.9, 34.9, 35.3, 35.4, 36.9, 40.6, 42.5]
_fx = lambda bt: T65._px(T65.DD, ev=[], fin={"q": [[q] for q in Q12]}, bt={"q": Q12, **bt, "bv": [50] * 12})
FIX = {**T65.FIX, "A1": _fx({"roe": R2330, "dr": [37.0, 36.7, 36.1, 34.8, 35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9]}),
       "F1": _fx({"roe": KNOWN["2881"]}), "F2": _fx({"roe": KNOWN["2882"]}), "N1": _fx({"roe": KNOWN["6005"]}), "O1": _fx({}), "O2": _fx({})}
LL = {**T65.LL, "stocks": {c: {"n": "股" + c, "tv": 1} for c in FIX if c != "E1"}}
CASES = [("two", "F1,F2", "w"), ("four", "A1,F1,E1,N1", "w"), ("etf", "E1", "w"), ("old", "O1,O2", "w"), ("z", "Z1", "w")]


def check_cmp(cmp=CMP):
    with mock.patch.multiple(T65, FIX=FIX, LL=LL, CASES=CASES):
        o = T65._page(cmp, FIX)
        if o in (None, "ERR"):
            return o is None
        tail = "F1、N1 不是一般業，不計算負債比。E1 是 ETF，沒有季報。"
        four = ["A1", "F1", "E1", "N1"]
        last = lambda r: re.findall(r"<b>([^<]*)</b>", r["ql"][0])[1:]
        return (T65._chk_q(o["two"], ["F1", "F2"], "roe", "F1、F2 不是一般業，不計算負債比。", n=1) and "cmpQSeg" not in o["two"]["h"]
                and T65._chk_q(o["four"], four, "roe", tail) and last(o["four"]) == ["42.5%", "13.8%", "--", "23.4%"]
                and T65._chk_q(o["again"], four, "dr", tail, on="dr") and last(o["again"]) == ["29.9%", "--", "--", "--"]
                and all("cmpQT" not in o[k]["h"] and "是金融、保險" not in o[k]["h"] and [g["id"] for g in o[k]["ch"] if g["id"] == "Q"] == [] for k in ("etf", "old", "z"))
                and "所以沒有季線" not in cmp)


def test_page():
    assert check_card()
    assert check_cmp()


# ─── 選股、名詞說明（驗收 20～22）────────────────────────────────────────
COND_DR = T52.COND["dr"]


def check_screen(app=APP):
    if not (app.count(C_NOTE + T52.COND["roe"] + COND_DR) == 1 and C_T in T52.COND["roe"] and app.count("（欄位會標出和欄名不同的季別）。" + C_B + "融資融券為張；") == 1):
        return False
    o = _node("\n".join(_grab(app, n) for n in ("isNum", "scrGe")) + f"\nconst [R, D] = [\n{T52.COND['roe']}{COND_DR}];\n"
              "const X = [{ roe: 30.9, dr: null }, { roe: 42.5, dr: 29.9 }, { roe: null, dr: null }, { roe: 14.9, dr: 60 }];\n"
              "console.log(JSON.stringify([X.map(x => R.f(x, 15)), X.map(x => D.f(x, 70)), X.map(x => R.f(x, 15) && D.f(x, 70))]));")
    return o is None or o == [[True, True, False, False], [False, True, False, True], [False, True, False, False]]


def check_help(hlp=HLP):
    H = T45._data(hlp)
    if H is None:
        return True
    k, n, d, t, u = re.search(r"^\| (roe) \| (.+?) \| (.+?) \| (.+?) → `(#/[^`]+)` \|$", PM[PM.index("## 二之一"):PM.index("## 二之二")], re.M).groups()
    X = {x[0]: x for g in H for x in g[2]}
    return X["roe"] == [k, n, "ROE 是股東權益報酬率。" + d, t, u] and len(H) == 8 and len(X) == 60 and sum(len(x) == 5 for x in X.values()) == 36


def check_src(**src):
    """本輪的檔只有上面列出的改動：換回改前後整檔雜湊 = 改前（之後輪次再改檔案時略過整檔比對）；新行 node 14 可跑。"""
    for f, (cur, rep, old_v, new_v) in FILES.items():
        s = src.get(f.split(".")[0], cur)
        old = _old(s, rep)
        if SHA(cur) == new_v and SHA(old) != old_v or any(w in "".join(n for n, _ in rep) for w in T61.NODE14):
            return False
    return True


def test_screen_help():
    assert check_screen()
    assert check_help()
    assert check_src()


# ─── ?v=、文件、用詞（驗收 23～25、33）─────────────────────────────────────
def check_files(html=HTML):
    v = {f: SHA(SRC(f"site/{f}")) for f in ("app.js", "stock.js", "app.css", "tools.js", "help.js", "compare.js")}
    return (all(f"{f}?v={h}" in html for f, h in v.items()) and html.count("?v=") == 6 and html.count("https://") == 2
            and not any(f"{f}?v={old}" in html for f, (_, _, old, _) in FILES.items()))


def check_docs(readme=README, it=ITER):
    rl, il = readme.splitlines(), it.splitlines()
    at = lambda ls, p: next(i for i, l in enumerate(ls) if l.startswith(p))
    return (rl[at(rl, "python3 tests/test_iter76.py") + 1] == README_T and rl[at(rl, "- 第 76 輪收集紀錄訊息整理（續）：") + 1] == README_R
            and rl.count(README_T) == rl.count(README_R) == 1 and il[at(il, "- 第 76 輪（") + 1].startswith(ITER_H) and sum(l.startswith("- 第 77 輪") for l in il) == 1)


def check_words(exp=EXP, readme=README, it=ITER):
    """只掃本輪新增的字串；app.js 選股頁底那一行只掃本輪改的那一句（R350）。"""
    s = [n for r in (R_EXP, R_STK, R_CMP, R_APP, R_HLP) for n, _ in r] + [_grab_py(exp, n) for n in OLD_PY]
    s += [l for l in readme.splitlines() + it.splitlines() if l.startswith(("- 第 77 輪", "python3 tests/test_iter77.py"))]
    return sorted(w for w in WORDS if w in "\n".join(s).replace("借券賣出", ""))


def test_files_docs_words():
    assert check_files()
    assert check_docs()
    assert check_words() == []
    assert sorted(w for w in WORDS if w in SRC("tests/test_iter77.py").split("# ─── 反證")[0].replace("借券賣出", "")) == []


# ─── 實際資料（驗收 32、38、42、43；不寫死檔數，R349）──────────────────────────
def check_data(xs, scr):
    for x in xs:
        bs, bt, ci = x["bs"], x["bt"], x["fin"]["t"] == "ci"
        want = ["q", "roe", "roep", *(["rn"] if bs.get("roe") is None else []), *(["dr", "drp"] if ci else []), "bv", "bvp"]
        if not (list(bs) == want and list(bt) == ["q", "roe", *(["dr"] if ci else []), "bv"] and all(len(a) == len(bt["q"]) for a in bt.values())
                and bt["q"][-1] == bs["q"] and bt["roe"][-1] == bs["roe"] and (len(bt["q"]) < 5 or bt["q"][-5] != bs["q"] - 100 or bt["roe"][-5] == bs["roep"])):
            return x["code"]
        if x["code"] in KNOWN and bt["q"] == Q12 and bt["roe"] != KNOWN[x["code"]]:
            return x["code"]
        if x["code"] in scr and scr[x["code"]] != (bs["roe"], bs.get("dr")):
            return x["code"]
    return None


def test_data():
    D = ROOT / "site" / "data"
    if not all((D / f).exists() for f in ("latest.json", "screen.json", "stocks")):
        print("  （沒有 site/data，略過實際資料）")
        return
    t0 = (D / "latest.json").stat().st_mtime - 3600                        # 同 test_iter63：不在這次匯出的舊檔略過
    xs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((D / "stocks").glob("*.json")) if f.stat().st_mtime >= t0]
    xs = [x for x in xs if "bs" in x]
    non = [x for x in xs if x["fin"]["t"] != "ci"]
    if not any("roe" in x["bs"] for x in non):
        print("  （site/data 的非一般業還沒有 roe，尚未用第 77 輪匯出，略過實際資料）")
        return
    S = json.loads((D / "screen.json").read_text(encoding="utf-8"))
    scr = {c: (r, d) for c, r, d in zip(S["codes"], S["roe"], S["dr"])}
    assert check_data(xs, scr) is None, check_data(xs, scr)
    bad = json.loads(json.dumps(non[0]))                                   # 反證：非一般業多 dr
    bad["bt"]["dr"] = bad["bt"]["roe"]
    assert check_data([bad], {}) == bad["code"]
    print(f"  有 bs：{len(xs):,} 檔；非一般業 {len(non)} 檔，ROE 有值 {sum(x['bs']['roe'] is not None for x in non)} 檔、"
          f"走勢每季都有值 {sum(None not in x['bt']['roe'] for x in non)} 檔")


# ─── 反證：原始碼改壞，對應的檢查要失敗（二之八）───────────────────────────────
def test_contrast():
    upd, sc = '        out.update(dr=bs_dr(row), drp=bs_dr(p))\n', '    return {"roe": b.get("roe"), "dr": b.get("dr")}'
    w1 = min(w for w in WORDS if len(w) == 1)
    rows = [
        ("非一般業 bs 多 dr", check_export, EXP, '    if tbl == "ci":\n' + upd, '    if True:\n' + upd),
        ("非一般業 bt 多 dr", check_export, EXP, 'for r in rows]} if tbl == "ci" else {}),', 'for r in rows]}),'),
        ("bs 只做金控", check_export, EXP, '"roe": roe, "roep"', '**({"roe": roe} if tbl in ("ci", "fh") else {}), "roep"'),
        ("bt 只做金控", check_export, EXP, '    return {"roe": [bs_roe(', '    if tbl not in ("ci", "fh"):\n        return {"bv": [_f(r and r[4]) for r in rows]}\n    return {"roe": [bs_roe('),
        ("bs_screen 仍擋非一般業", check_export, EXP, *R_EXP[3]),
        ("bs_screen 給非一般業 dr", check_export, EXP, sc, '    return {"roe": b.get("roe"), "dr": bs_dr(bal[max(cum)]) if b else None}'),
        ("📌 ROE 分母用一般業", check_export, EXP, "／{len(bs):,} 檔、一般業", "／{len(ci):,} 檔、一般業"),
        ("📌 一般業改用 roe 判斷", check_export, EXP, *R_EXP[7]),
        ("rn 沒輸出", check_export, EXP, ', **({"rn": rn} if rn else {})}', "}"),
        ("鍵順序改變", check_export, EXP, 'out = {"q": y * 100 + q, "roe": roe, "roep": bs_roe(cum, bal, y - 1, q)[0],', 'out = {"q": y * 100 + q, "roep": bs_roe(cum, bal, y - 1, q)[0], "roe": roe,'),
        ("一般業 dr 不見", check_export, EXP, '    if tbl == "ci":\n' + upd, ""),
        ("改了 bs_roe", check_py, EXP, "    return _r1(ni * 2, e0 + e1), None\n", "    return _r1(ni, e1), None\n"),
        ("docstring 沒改", check_py, EXP, *R_EXP[4]),
        ("ROE 格仍判斷業別", check_card, STK, *R_STK[1]),
        ("負債比格改成數字", check_card, STK, "['負債比', ...(!ci ? NA : [", "['負債比', ...(false ? NA : ["),
        ("負債比格 title 舊字", check_card, STK, *R_STK[0]),
        ("切換鈕也列負債比", check_card, STK, ".filter(([k]) => T[k]);", ";"),
        ("切換鈕寫法退回", check_card, STK, *R_STK[3]),
        ("btV 覆寫", check_card, STK, "? saved : opts[0][0];", "? saved : (localStore('btV', null, opts[0][0]), opts[0][0]);"),
        ("標題留舊後半句", check_card, STK, "季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）`;", "季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）；金融、保險等業別不計算 ROE 與負債比`;"),
        ("說明少 IFRS 17 那句", check_card, STK, F_NEW[F_NEW.index("保險業 2026"):], ""),
        ("說明寫成只含保險子公司", check_card, STK, "保險公司與含保險子公司的公司", "含保險子公司的公司"),
        ("走勢說明舊句", check_card, STK, *R_STK[5]),
        ("fq 仍用 roe 判斷", check_cmp, CMP, *R_CMP[0]),
        ("比較頁說明舊句", check_cmp, CMP, *R_CMP[1]),
        ("保留「所以沒有季線」", check_cmp, CMP, *R_CMP[2]),
        ("非一般業負債比畫線", check_cmp, CMP, "x.bt && x.bt[k] ? qs(x).indexOf(q) : -1; return i < 0 ? null : x.bt[k][i];",
         "x.bt && (x.bt[k] || x.bt.roe) ? qs(x).indexOf(q) : -1; return i < 0 ? null : (x.bt[k] || x.bt.roe)[i];"),
        ("選股 title 舊句", check_screen, APP, *R_APP[1]),
        ("選股註解舊句", check_screen, APP, *R_APP[0]),
        ("頁底說明漏負債比限制", check_screen, APP, "（只計一般業，金融、保險等業別不列入）；新上市", "；新上市"),
        ("負債比條件那一行被改", check_screen, APP, COND_DR, COND_DR.replace("；只計一般業，金融、保險等業別不列入", "")),
        ("名詞說明舊句", check_help, HLP, *R_HLP[0]),
        *((f"{f} 有清單以外的改動", lambda s, k=f.split(".")[0]: check_src(**{k: s}), cur, "function ", "function  ") for f, (cur, _, _, v) in FILES.items() if SHA(cur) == v),   # 之後輪次改了檔案就不比
        *((f"{f} ?v= 沒更新", check_files, HTML, f"{f}?v=", f"{f}?v=0") for f in FILES),
        ("README 測試行不見", check_docs, README, README_T + "\n", ""),
        ("README 說明行位置", check_docs, README, README_R + "\n", "\n" + README_R + "\n"),
        ("README 說明行改字", check_docs, README, "本站不調整", "不調整"),
        ("第 77 輪行不在第 76 輪之後", lambda s: check_docs(README, s), ITER, "\n" + ITER_H, "\n- x\n" + ITER_H),
        ("用詞（清單中的任一詞）", lambda s: check_words(EXP, s) == [], README, "所以選股 ROE 條件的檔數會增加", f"所以選股 ROE 條件的檔數會增加{sorted(WORDS)[0]}"),
        ("用詞（單字詞）", lambda s: check_words(s) == [], EXP, "（第 77 輪：ROE 全部業別", f"（第 77 輪：{w1}ROE 全部業別"),
    ]
    for name, check, src, new, old in rows:
        bad = _mut(src, new, old)
        try:
            ok = check(bad) in ([], True)
        except Exception:
            ok = False
        assert not ok, f"反證沒有被擋下：{name}"
        print(f"  ✔ 反證擋下：{name}")
    print(f"  反證 {len(rows)} 項")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print(f"✅ {n}")
