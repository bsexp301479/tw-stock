"""第 135 輪（不連網、不連資料庫）：手機泡泡圖高 680px（R680）、圖下方寫出放不下的族群名稱（R681）、試算頁的持股換算提醒（R682）、按著泡泡捲動不開族群（R683）。
泡泡圖沿用第 129 輪、試算與持股沿用第 132 輪的假瀏覽器；test_contrast 把原始碼改壞（反證）。

  python3 tests/test_iter135.py
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import test_iter61 as T61  # noqa: E402
import test_iter129 as T129  # noqa: E402
import test_iter132 as T132  # noqa: E402

APP, TOOLS, HTML, README = T132.APP, T132.TOOLS, T132.HTML, T132.README
CSS = (ROOT / "site/app.css").read_text(encoding="utf-8")
# 每一天的說明與那一天沒寫字的泡泡；手指捲動（pointercancel）後的點擊不算，下一次按下恢復
T129.JS = T129.JS.replace("  console.log(JSON.stringify(out));", """  out.names = dates.map((d, k) => { gd.h.plotly_animatingframe({ name: d }); const D = gd.frames[k].data[2]; return [bNote.textContent, D.ids.filter((n, i) => !D.text[i])]; });
  const click = () => { shown.length = 0; gd.h.plotly_click({ points: [{ customdata: [groups[1].name] }] }); return shown.length; }, down = () => gd.onpointerdown({ clientX: 101, clientY: 51 });
  down(); gd.onpointercancel?.(); let un = 0; Plotly.Fx.unhover = () => { un++; }; out.pan = [click(), un]; down(); out.pan.push(click(), un);
  console.log(JSON.stringify(out));""")

JS = T132.JS[:T132.JS.index("const S = {")] + r"""
const tip = T => [...T.view.innerHTML.matchAll(/<div class="flow-note">(.*?)<\/div>/g)].map(m => m[1]).join(), H = { '0053': [1000, 15000], 5904: [200, 50000], 2330: [1000, 95000] };
const S = {
  // 平均成本、除權息和個股頁首同一句；別的分頁沒有
  async say() { const T = mk(H), o = []; for (const c of ['0053', '5904']) { for (const t of ['ac', 'dv']) { await T.go(t, c); o.push(tip(T)); } o.push(T.run(`holdHead('${c}')`).match(/<div class="flow-note">(.*?)<\/div>/)[1]); } for (const t of ['dt', 'cp', 'pl']) { await T.go(t, '0053'); o.push(tip(T)); } return o; },
  // 改過任一格就不寫，改回來再出現；第 2 筆照寫；刪掉第 1 筆後不寫
  async edit() { const T = mk(H), o = [], r = async (t, js) => { T.run(js); await T.go(t, '0053'); o.push(!!tip(T)); }; await r('ac', ''); await r('ac', "TL.ac.n0 = '8000'"); await r('ac', "TL.ac.n0 = '1000'; TL.ac.p0 = '18.75'"); await r('ac', "TL.ac.p0 = '150'; TL.ac.p1 = '20'; TL.ac.n1 = '5'"); await r('ac', "TL.ac.x = '0'");
    await r('dv', ''); await r('dv', "TL.dv.n = '8000'"); await r('dv', "TL.dv.n = '1000'; TL.dv.cost = ''"); await r('dv', "TL.dv.cost = '150'"); return o; },
  // 換到沒有變更、沒有代號、沒有持股的代號（填一樣的數字也不寫）；已換算的不寫；持股改好後再回來不寫
  async other() { const T = mk(H), o = [], g = async (t, c) => { await T.go(t, c); o.push(tip(T)); }; await T.go('ac', '0053'); for (const c of ['2330', '', '6949', '2317']) { await g('ac', c); T.run("Object.assign(TL.ac, { p0: '150', n0: '1000' }); Object.assign(TL.dv, { n: '1000', cost: '150' })"); await g('ac', c); await g('dv', c); }
    const U = mk({ '0053': [8000, 1875] }); for (const t of ['ac', 'dv']) { await U.go(t, '0053'); o.push(tip(U)); } await T.go('ac', '0053'); T.set('0053', 8000, 1875); await g('ac', '0053'); await g('dv', '0053'); return o.join(''); },
  // QA135-1：填了第 2 筆，照提醒改好持股再回來：第 1 筆跟著更新、第 2 筆留著；改過第 1 筆、沒有股本變動的不動
  async back() { const T = mk(H), o = [], r = async (c, js, q, k) => { await T.go('ac', c); T.run(js); T.set(c, q, k); await T.go('ac', c); o.push(T.run("[TL.ac.p0, TL.ac.n0, TL.ac.p1, TL.ac.n1].join()") + !!tip(T)); };
    await r('0053', "TL.ac.p1 = '20'; TL.ac.n1 = '5'", 8000, 1875); await r('5904', "TL.ac.p1 = '55'; TL.ac.n1 = '5'; TL.ac.n0 = '100'", 2000, 5000); await r('2330', "TL.ac.p1 = '9'; TL.ac.n1 = '5'", 2000, 90000); return o; },
  // 只改好股數：只寫成本那一格；重新整理也一樣
  async half() { const T = mk({ '0053': [1000, 15000] }); T.sp('0053'); T.set('0053', 8000, 15000); T.sp('0053'); T.run('holdSp.b = holdSp.q = null'); await T.go('ac', '0053'); return tip(T); },
  // 編輯途中穿插試算頁（並在試算頁亂改數字），自選頁的提醒、tw.holdOk 和沒有開過試算頁相同；持股不變、不進網址
  async state() { const V = [1000, 8000, 800, 13000], P = [15000, 1875, 1500, 3400], bad = []; let s = 7; const rnd = n => (s = s * 48271 % 2147483647) % n;
    for (let i = 0; i < 60; i++) { const h = { '0053': [V[rnd(4)], P[rnd(4)]] }, A = mk(h), B = mk(h); for (let j = 0; j < 6; j++) { await B.go(rnd(2) ? 'ac' : 'dv', '0053'); B.run(`TL.ac.n0 = '${V[rnd(4)]}'; TL.dv.n = '${V[rnd(4)]}'`); await B.go(rnd(2) ? 'ac' : 'dv', '0053');
      const a = A.sp('0053'), b = B.sp('0053'); if (a !== b || ['tw.holdOk', 'tw.hold'].some(k => (A.store.get(k) ?? null) !== (B.store.get(k) ?? null))) bad.push([i, j, a, b]); const x = [V[rnd(4)], P[rnd(4)]], f = !rnd(4); for (const T of [A, B]) { T.set('0053', ...x); if (f) T.run('holdSp.b = holdSp.q = null'); } } if (B.urls.length || B.logs.length) bad.push(B.urls); }
    return bad.slice(0, 2); },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
E53, E59 = (T132.WANT["say"][i] + "可在自選頁的「持股」修改。" for i in (0, 2))
WANT = {"say": [E53] * 3 + [E59] * 3 + [""] * 3, "edit": [True, False, False, True, False, True, False, False, True], "other": "", "back": ["18.75,8000,20,5false", "500,100,55,5false", "950,1000,9,5false"],
        "half": "2026/12/08 推測分割，1 股變 8 股。" + T132.COST + "。可在自選頁的「持股」修改。", "state": []}


def run(tools=TOOLS, only=None):
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"app": APP, "tools": tools, "only": only}), capture_output=True, text=True, timeout=60)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-400:]}


def bubble(app=APP):
    """手機寬、舊的矮圖：每一天的說明列出的名稱＝那一天沒寫字的泡泡（大的在前），都寫得下的那天沒有這一句。"""
    o = T129.run(app, W=274, H=409)
    want = lambda q: f"{len(q)} 顆放不下文字，點泡泡或切到「清單」看名稱：{'、'.join(q)}" if q else ""
    return not o.get("ERR") and len({n for n, _ in o["names"]}) > 1 and all(re.sub("；?線尾是黑點的.*", "", n) == want(q) for n, q in o["names"]) and o["pan"] == [0, 1, 1, 1]


def css_ok(css=CSS):
    a, b = "#bubble{width:100%;height:clamp(480px,72vh,680px)}", "@media (max-width:720px){#bubble{height:680px}}"
    return css.count("#bubble{") == 2 and 0 <= css.find(a) < css.find(b)                 # 手機那一條要在後面才蓋得過


def test_all():
    assert css_ok()
    assert "$('#bNote').textContent = note[k]" in APP and "$('#bNote').innerHTML" not in APP   # 名稱以純文字寫入，不解讀標籤
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    assert bubble()
    o = run()
    for k, v in WANT.items():
        assert o.get(k) == v, (k, o.get(k) or o)


def test_contrast():
    miss = [n for n, a, b in [("沒有加高", "@media (max-width:720px){#bubble{height:680px}}", ""), ("平板也加高", "(max-width:720px){#bubble", "(max-width:1024px){#bubble")] if css_ok(CSS.replace(a, b))]
    if shutil.which("node"):
        for n, a, b in [("沒寫名稱", "看名稱：${no.join('、')}`", "看名稱`"), ("寫成有字的", "gs.filter((g, i) => !lab[i].t)", "gs.filter((g, i) => lab[i].t)"), ("只寫一顆", "${no.join('、')}`", "${no[0]}`"),
                        ("捲動也當成點擊", "if (gd.bPan) return Plotly.Fx.unhover(gd);", ""), ("捲動留下說明框", "return Plotly.Fx.unhover(gd);", "return;"), ("捲過就點不開", "hit = on(e); gd.bPan = 0;", "hit = on(e);")]:
            assert APP.count(a) == 1, (n, APP.count(a))
            miss += [n] if bubble(APP.replace(a, b)) else []
        for n, k, a, b in [("改過股數還寫", "edit", "n === String(h[0]) && ", ""), ("改過成本還寫", "edit", " && p === tlDec(BigInt(h[1]), 2)", ""), ("平均成本頁沒寫", "say", "tlSp(I, st.n0, st.p0) + ", ""), ("除權息頁沒寫", "say", "tlSp(I, st.n, st.cost) + ", ""),
                           ("把輸入框的字當持股", "state", "h && n === String(h[0]) && p === tlDec(BigInt(h[1]), 2) && holdSp(App.latest, I.code, h, I.e)", "h && holdSp(App.latest, I.code, [+n, h[1]], I.e)"), ("ETF 當成股票", "say", "h, I.e)", "h, false)"),
                           ("改好持股後第 1 筆沒跟著更新", "back", " || h && now === A.h && (App.latest.sp?.[c] || App.latest.cr?.[c])", ""), ("沒有股本變動的也更新", "back", "now === A.h && (App.latest.sp?.[c] || App.latest.cr?.[c])", "now === A.h")]:
            assert TOOLS.count(a) == 1, (n, TOOLS.count(a))
            miss += [n] if run(TOOLS.replace(a, b), [k]).get(k) == WANT[k] else []
    assert not miss, miss


def test_files():
    for f in ("app.css", "app.js", "tools.js"):
        assert f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}" in HTML, f
    assert README.count("python3 tests/test_iter135.py ") == 1 and README.count("- 第 135 輪手機泡泡圖與試算提醒：") == 1
    s = "\n".join([*(x for x in (README + APP + TOOLS + CSS).split("\n") if "第 135 輪" in x), *(p.read_text(encoding="utf-8") for p in (ROOT / "docs/iterations/135").glob("0[23]*.md"))])
    ban = "買進 反彈 見底 買點 超賣 超買 推薦 強勢股 飆股 勝率 保證 穩賺 建議 便宜 亮點 低估 高估 跑贏 跑輸 贏過 輸給 領先 落後 超額報酬".split()
    assert not [w for w in ban if w in s] and not re.search("(?<!借券)賣出", s), [w for w in T61.WORDS | set(ban) if w in s]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
