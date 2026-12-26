"""第 193 輪測試：持股頁增減排序單位、ETF 列表網址帶篩選、換排序時切欄組、配息次數、最近配息減少、比較頁分詞、
配股前後的張數換算、泡泡圖小金額。用法：python3 tests/test_iter193.py"""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT)]
import test_iter133 as T133  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export  # noqa: E402

APP, STK, CMP = ((ROOT / "site" / f).read_text() for f in ("app.js", "stock.js", "compare.js"))


def check_sort(app=APP):
    ln = next(x for x in app.splitlines() if x.startswith("  const sv = r => "))
    o = _node("const f = by => { const H = { rows: [{ c: 'A', tw: 1, d20: 110, pw: 5, w1: 1 }, { c: 'B', d20: 66597, pw: 9, w1: 2 }, { c: 'C', tw: 1, pw: 1 }, { c: 'D', tw: 1, d20: -2, w1: -1 }] };\n" + ln +
              "\n return rows.map(r => r.c).join(''); };\nconsole.log(JSON.stringify(['d20', 'pw', 'w1'].map(f)));")
    return o is None or o == ["ABDC", "BACD", "BADC"]


def check_url(app=APP):
    o = T133._etf("""const S = () => [location.hash, rows().slice(0, 2).join(), App.etfCols || '']; App.latest.etfs.rows['0050'].rw = 9;
      renderEtf(); out.push(S()); pick('b'); out.push(S()); L['#etfSel']({ target: { value: 'rw' } }); out.push(S()); L['#etfSel']({ target: { value: 'dvr' } }); out.push(S());
      location.hash = '#/etf/?t=zz&o=qq&m=x'; renderEtf('?t=zz&o=qq&m=x'); out.push(S()); location.hash = '#/etf/?t=b&m=TPEx&o=rw&v=perf&q=%E5%85%83'; el['#etfQ'].value = '元'; renderEtf(location.hash.slice(6)); out.push(S(), App.etfQ, store.etfMkt);
      location.hash = '#/etf'; renderEtf(); out.push(location.hash); location.hash = '#/etf/?o=p+'; renderEtf('?o=p+'); out.push(store.etfSort, location.hash); const f = L.chg; location.hash = '#/today'; el['#etfQ'].value = 'x'; L['#etfQ'](); f(); out.push(location.hash);""", app)
    r = lambda x: x[0]
    return o is None or ([r(x) for x in o[:6]] == ["#/etf", "#/etf/?t=b", "#/etf/?t=b&o=rw&v=perf", "#/etf/?t=b&o=dvr", "#/etf", "#/etf/?t=b&m=TPEx&o=rw&v=perf&q=%E5%85%83"]
                         and [x[2] for x in o[:6]] == ["", "", "perf", "flow", "flow", "perf"] and o[6:] == ["元", "TPEx", "#/etf/?t=b&m=TPEx&o=rw&v=perf&q=%E5%85%83", "p+", "#/etf/?o=p%2B", "#/today"])


def check_route(app=APP):
    ln = next(x for x in app.splitlines() if x.startswith("  if (/^#\\/rank\\/(?!screen|hl)"))
    o = _node("const history = { state: null, replaceState: (a, b, u) => { location.hash = u; } }, location = {}; const f = h => { location.hash = h;\n" + ln + "\n return location.hash; };\n"
              "console.log(JSON.stringify([f('#/etf/%3Ft%3Db%26m=TPEx'), f('#/etf/?q=a%26b')]));")
    return (o is None or o == ["#/etf/?t=b&m=TPEx", "#/etf/?q=a%26b"]) and "code && code[0] !== '?' ? renderHoldings(code, hit, hit) : renderEtf(code)," in app and "arg && arg[0] !== '?' ? at + ' 持股'" in app


def check_div(app=APP):
    """配息次數：匯出近 365 天的次數；只有用它排序時才寫；同次數依成交額。最近配息減少只列有減少的。"""
    y = [{"d": d, "t": "息", "c": 0.1, "p": 9} for d in ("2025-12-24", "2025-12-25", "2026-06-01")]
    if export.etf_div_row(y, date(2026, 12, 24)).get("dvk") != 2:
        return False
    o = T133._etf("""const R = App.latest.etfs.rows; for (const c in R) { delete R[c].dvl; delete R[c].dvk; delete R[c].dvc; } Object.assign(R['0050'], { dvk: 2, dvc: 1, tv: 1 }); Object.assign(R['00679B'], { dvk: 4, dvc: 1, tv: 1 }); Object.assign(R['00982D'], { dvk: 4, dvc: 1, tv: 9, dvd: '2026-12-01', dvl: [2, 1] });
      const n = () => (view.innerHTML.match(/sub2">\\d+ 次</g) || []).length; renderEtf(); out.push(n()); store.etfSort = 'dvk'; renderEtf(); out.push(n(), rows().slice(0, 3)); store.etfSort = 'dvq'; renderEtf(); out.push(rows(), view.innerHTML.includes('共 1 檔'));""", app)
    return o is None or o == [0, 3, ["00982D", "00679B", "0050"], ["00982D"], True]


def check_cmp(cmp=CMP):
    a = cmp.index("  input.addEventListener('input', () => { const q = App.norm(input.value);")
    seg = cmp[a:cmp.index("  input.addEventListener('keydown'", a)]
    o = _node("const App = { norm: s => s.toLowerCase().replace(/\\s+/g, '') }, cmpPick = (all, q, list) => all.filter(([c, s]) => !list.includes(c) && (c.startsWith(q) || s.n.includes(q))), cand = M => Object.entries(M).map(([c, s]) => [c, { ...s, n: App.norm(s.n) }]);\n"
              "const L = { stocks: { 2330: { n: '台積電', tv: 9 } } }, R = { '0056': { n: '元大高股息', tv: 2 }, '00919': { n: '群益台灣精選高息', tv: 5 }, '0050': { n: '元大台灣50', tv: 8 } }, list = ['0050']; let hits, on, fn; const input = { addEventListener: (t, f) => { fn = f; } }, draw = () => {};\n"
              + seg + "\nconsole.log(JSON.stringify(['高股息', '高息', '群益 高股息', '元大 50', '台積', '2330', ''].map(v => { input.value = v; fn(); return hits.map(h => h[0]).join(); })));")
    return o is None or o == ["00919,0056", "00919,0056", "00919", "", "2330", "2330", ""]


def check_lots(stk=STK):
    """B193-1：配股 1.095 倍以上換算；沒有拆開現金、含現金增資的只加說明（均量照算）；小配股、純現金增資不動。"""
    a = stk.index("  const sdCash = e => ")
    seg = stk[a:stk.index("  const CK = data.ck || []", a)]
    o = _node("const f = (e, dv) => { const data = { ev: [e], dv }, ev = data.ev;\n" + seg + "\n return [SD.map(x => +x.k.toFixed(3)), [...uq].length]; }, D = '2026-09-02';\n"
              "console.log(JSON.stringify([f({ d: D, t: '權', k: 's', p: 7800, r: 2614.99 }), f({ d: D, t: '權息', k: 's', p: 378, r: 251 }, [{ d: D, c: 1.5 }]), f({ d: D, t: '權息', k: 's', p: 1530, r: 1377.93 }, [{ d: D }]), f({ d: D, t: '權息', k: 'sc', p: 19.1, r: 16.13 }, [{ d: D }]),"
              " f({ d: D, t: '權息', k: 'sc', p: 19, r: 10 }, [{ d: D, c: 1 }]), f({ d: D, t: '權', k: 'c', p: 10, r: 5 }), f({ d: D, t: '權', k: 's', p: 10, r: 9.5 }), f({ d: D, t: '權息', k: 's', p: 100, r: 95 }, [{ d: D }]), f({ d: D, t: '息', p: 100, r: 50 }, [{ d: D, c: 50 }])]));")
    ok = o is None or o == [[[2.983], 0], [[1.5], 0], [[], 1], [[], 1], [[], 1], [[], 0], [[], 0], [[], 0], [[], 0]]
    return ok and ", ...SD].sort(" in stk and "filter(r => r.ub || r.uq)" in stk and "x.t === '權' ? '配股' : EV_LABEL[x.t]" in stk and "w.slice(1).some(x => x.ub)" in stk


def check_amt(app=APP):
    fn = _grab(app, "drawBubble")
    ln = next(x for x in fn.splitlines() if x.startswith("  const amount = "))
    o = _node("\n".join(_grab(app, n) for n in ("fmt", "sgn", "yi")) + "\n" + ln + "\nconsole.log(JSON.stringify([-0.03, 0.02, 0, 0.05, -12.3].map(amount)));")
    return o is None or o == ["-300萬", "+200萬", "0億", "+0.1億", "-12億"]


def test_all():
    for f in (check_sort, check_url, check_route, check_div, check_cmp, check_lots, check_amt):
        assert f(), f.__name__


def test_contrast():
    for name, f, src, a, b in [("單位沒換", check_sort, APP, "r.tw ? 1000 : 1", "r.tw ? 1 : 1"), ("網址沒補", check_url, APP, "  url();\n", "\n"), ("排序沒切欄組", check_url, APP, "? 'perf' : 'flow'; renderEtf(); });", "? App.etfCols : App.etfCols; renderEtf(); });"),
                               ("換頁後改網址", check_url, APP, "u && location.hash === at)", "u)"), ("標題當成代號", check_route, APP, "arg && arg[0] !== '?' ?", "arg ?"), ("次數一直顯示", check_div, APP, "f === 'dvk' && r.dvk ?", "r.dvk ?"), ("減少沒篩", check_div, APP, "f !== 'dvq' || r.dvq != null", "true"),
                               ("高息沒一起找", check_cmp, CMP, "|| /高股?息/.test(q)", ""), ("沒有扣現金", check_lots, STK, "(e.p - sdCash(e)) / e.r", "e.p / e.r"), ("現增也換算", check_lots, STK, "e.k === 's' && sdCash(e) != null", "sdCash(e) != null"),
                               ("寫 -0.0億", check_amt, APP, "Math.abs(v) < 0.05 ? yi(v) : (v", "(v")]:
        assert src.count(a) == 1, (name, src.count(a))
        assert not f(src.replace(a, b)), name


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("OK")
