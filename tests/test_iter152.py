"""第 152 輪測試（不連網、不連資料庫）：A148-1 除權息試算照預告原值計算。
實際資料只讀 site/data。最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter152.py"""
import json
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter28 as T28  # noqa: E402
import test_iter34 as T34  # noqa: E402
import test_iter56 as T56  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, TOOLS, README = (SRC(p) for p in ("site/app.js", "site/tools.js", "README.md"))
_grab = T28._grab
CENT = D("0.01")


def node(js):
    return T56._node("(async () => { try { console.log(JSON.stringify(await (async () => {" + js + "})())); } catch (e) { console.log(JSON.stringify('ERR ' + e.message)); } })();")


# ── R846：試算頁照預告原值（最多 8 位小數）計算；自己填的最多 6 位 ──
def tl(js, tools=TOOLS):
    return node(T34.HELPERS + "\nconst window = {}, App = {};\n" + tools + """
const dv = (d, x) => { const [o, h] = tlDvLoad(d, false), st = { p: '10', n: '1000', k: 's', ...o, ...x }, t = tlDvOut(st, { dvh: h }).replace(/<br>/g, ' ').replace(/<[^>]+>/g, '|').replace(/\\|+/g, '|');
  const g = k => (t.match(k + '\\\\|([^|]+)') || [])[1]; return { c: o.c, y1: o.y1, h, t, ref: g('除權息參考價'), cash: g('可領現金股利'), pct: g('本次現金股利 ÷ 前收') }; };
""" + js)


def check_nx(tools=TOOLS):
    o = tl("""const d = (c, m) => ({ market: m || 'TWSE', prices: { d: ['2026-12-24'] }, dv: [{ d: '2026-06-24', t: '息', c: 4.199087 }], nx: [{ d: '2026-12-28', t: '息', c }] });
      return [dv(d(4.79945863, 'TPEx'), { p: '102', n: '1000000' }), dv(d(1.0000004)), dv(d(1.0000004), { c: '1' }), dv(d(4.79945863), { c: '4.7994587' }), dv(d(4.79945863), { c: '4.799459', n: '1000000' }), dv(d(1.123456789))];""", tools)
    if o is None:
        return True
    a, b, c, m, r, z = o
    return (a["c"] == "4.79945863" and a["cash"] == "4,799,458 元" and a["ref"] == "97.20" and a["pct"] == "4.71%" and a["h"][0].startswith("已帶入 12/28 除息的預告股利（櫃買中心")
            and b["ref"] == "8.99" and c["ref"] == "9.00"                     # 上市捨去：先四捨五入到 6 位以下的寫法會多 1 分
            and "小數最多 6 位" in m["t"] and r["cash"] == "4,799,459 元"        # 自己填的照舊
            and z["c"] == "4.199087" and "超過 8 位小數" in "".join(z["h"]))


def test_nx():
    assert check_nx()


def test_real_nx():
    """實際資料：每一檔預告的帶入金額、可領、參考價和自選「估計可領」一致；每一檔近一年股利合計重算相同。"""
    L = json.loads(SRC("site/data/latest.json"), parse_float=str)
    X = {f.stem: json.loads(f.read_text(encoding="utf-8"), parse_float=str) for k in ("stocks", "etfp") for f in sorted((ROOT / "site/data" / k).glob("*.json"))}
    if not X:
        return
    F = {c: {"market": x["market"], "prices": {"d": [x["prices"]["d"][0], x["prices"]["d"][-1]]}, "p": next((v for v in reversed(x["prices"]["c"]) if v is not None), None),
             "dv": x.get("dv") or [], "nx": x.get("nx") or []} for c, x in X.items() if x.get("dv") or x.get("nx")}
    J = re.sub(r'"(-?\d+\.\d+)"', r"\1", json.dumps(F, ensure_ascii=False))     # 金額照檔案裡的寫法給 node
    N = [1, 999, 1000, 123457, 1000000]
    w = re.search(r"tlBig\(String\(x\), 8\)|BigInt\(H\[c\]\[0\]\) \* q / 10n \*\* 8n", APP)
    assert w
    o = tl("const F = " + J + ", N = " + json.dumps(N) + """, out = {};
      for (const c in F) { const d = F[c], n = (d.nx || [])[0]; out[c] = { y1: tlDvLoad(d, false)[0].y1, c: tlDvLoad(d, false)[0].c, r: n && n.c > 0 && !n.sr && d.p ? N.map(q => { const r = dv(d, { p: String(d.p), n: String(q) }); return [r.ref, r.cash, fmt(Number(BigInt(q) * tlBig(String(n.c), 8) / 10n ** 8n)) + ' 元']; }) : null }; }
      return out;""")
    if o is None:
        return
    assert isinstance(o, dict), o
    k = 0
    for c, d in F.items():
        t0 = (date.fromisoformat(d["prices"]["d"][-1]) - timedelta(365)).isoformat()
        y = [D(str(v["c"])) for v in d["dv"] if v["d"] > t0 and v["t"] in ("息", "權息") and v.get("c") is not None]
        assert (D(o[c]["y1"]) if o[c]["y1"] else None) == (sum(y) if y else None), (c, o[c]["y1"], y)
        if not o[c]["r"]:
            continue
        n, P, tw = d["nx"][0], D(str(d["p"])), d["market"] != "TPEx"
        C, s = D(str(n["c"])), D(str(n.get("s") or 0))
        assert D(o[c]["c"]) == C and D(str(L["nx"][c][2])) == C, c
        ref = ((P - C) / (1 + s / 1000)).quantize(CENT, ROUND_DOWN if tw and not s else ROUND_HALF_UP)
        for q, (r, cash, watch) in zip(N, o[c]["r"]):
            assert r == f"{ref:,.2f}" and cash == watch == f"{int(C * q):,} 元", (c, q, r, ref, cash, watch)
        k += 1
    print(f"  預告金額 {k} 檔、近一年股利 {len(F)} 檔相符")


def test_contrast():
    L = [("先四捨五入到 6 位", check_nx, TOOLS, "o.c = o.cx = String(n.c);", "o.c = o.cx = String(Math.round(n.c * 1e6) / 1e6);"), ("自己填的也收 8 位", check_nx, TOOLS, "st.c === st.cx ? 8 : 6", "8"),
         ("可領單位錯", check_nx, TOOLS, "cash = n * C / (U * 100n)", "cash = n * C / 1000000n"), ("9 位也帶入", check_nx, TOOLS, "tlBig(String(n.c), 8) === null", "tlBig(String(n.c), 9) === null")]
    has = node("return 1;") is not None
    for name, f, src, a, b in L:
        assert src.count(a) == 1, (name, src.count(a))
        assert not has or not f(src.replace(a, b)), name
    print(f"  反證 {len(L)} 項都會失敗")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            f()
            print("OK", n)
