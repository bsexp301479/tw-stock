"""第 127 輪（不連網、不連資料庫）：外幣 ETF 的持股照列但不併入合計、不套最低手續費（R616、R617）；試算打開沒有價格的代號時不留上一檔的內容（R618）；
打開備份不重畫表格（R619）。沿用第 115 輪的假瀏覽器，載入整份 app.js、tools.js；test_contrast 把原始碼改壞（反證），確認對應的情境會失敗。

  python3 tests/test_iter127.py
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
import test_iter115 as T115  # noqa: E402

APP, TOOLS, HTML, README = T115.APP, T115.TOOLS, T115.HTML, T115.README

JS = T115.JS[:T115.JS.index("const S = {")] + r"""
const txt = h => h.replace(/<[^>]*display:none">[^<]*<\/i>/g, '').replace(/<\/(td|div|tr|summary)>|<br>/g, '|').replace(/<[^>]*>/g, '').replace(/\|+/g, '|');
const W = { 2330: [1000, 95000], '0050': [1000, 8000], '00687C': [1000, 900], '00636K': [1500, 700], '00625K': [100, 500] };
function mk(hold, watch = Object.keys(hold)) {
  const T = open(hold);
  T.run(`Object.assign(App.latest.etfs.rows, { '00687C': { n: '國泰20年美債+櫃U', m: 'TPEx', c: 8.98, ch: -0.03, p: -0.33 }, '00636K': { n: '國泰中國A50+U', m: 'TWSE', c: 7.55, ch: 0.01, p: 0.13 }, '00625K': { n: '富邦上証+R', m: 'TWSE', c: null, ch: 0 } });
    Object.values(App.latest.stocks).forEach(s => { s.i = '半導體'; }); App.latest.gone = {}; App.watch = new Set(${JSON.stringify(watch)}); saveWatch();`);
  T.store.set('tw.hold', JSON.stringify(hold));
  T.V = () => T.run('holdView()');
  T.page = () => T.run('holdCap(holdView(), App.latest) + holdTable(holdView().s, false, holdView()) + holdTable(holdView().e, true, holdView())');
  T.line = () => txt(T.run('holdLine(holdView().all, App.latest)'));
  return T;
}
const pick = (o, ...k) => Object.fromEntries(k.map(x => [x, o[x]]));
const S = {
  // 判斷：只看 ETF 的代號結尾；同樣結尾的股票、名稱有「+」的台幣 ETF 都不算
  fx() { const T = mk(W); return [['00687C', 1], ['00636K', 1], ['00679B', 1], ['00890B', 1], ['00757', 1], ['00631L', 1], ['00682U', 1], ['1234K', 0], ['1234C', 0]].map(([c, e]) => T.run(`tlFx('${c}', ${!!e})`)); },
  // 合計只有台幣的兩檔；外幣的列照算自己的損益，手續費沒有套 20 元、1 元
  sum() { const T = mk(W), A = mk(pick(W, '2330', '0050')), num = V => ['s', 'e'].map(k => V[k].sum).concat(V.all).map(s => [s.n, s.k, s.v, s.d, s.u, s.t].join());
    const r = c => { const x = T.V().e.rows.find(y => y.c === c); return [x.fx, String(x.v ?? '--'), x.f || null, x.tx || null, String(x.u ?? '--')]; };
    return [JSON.stringify(num(T.V())) === JSON.stringify(num(A.V())), T.V().all.fx, r('00687C'), r('00636K'), r('00625K'), T.V().e.rows.find(y => y.c === '0050').f]; },
  // 畫面文字：合計列、全部持股、說明、標籤；頁首、今日頁
  text() { const T = mk(W), h = txt(T.page()); return [h.includes('合計1 檔不含外幣 3 檔|'), h.includes('另有外幣 ETF 3 檔，不在合計內|'), (h.match(/櫃U00687C 上櫃外幣\|/g) || []).length, h.includes('手續費不套最低金額。'), h.includes('元大台灣500050 上櫃|'), txt(T.head('00687C')), txt(T.head('2330')), T.line(), txt(T.head('00625K'))]; },
  // 只有外幣持股：合計列仍有 8 格（手機換欄要用），沒有 NaN
  only() { const T = mk(pick(W, '00687C')), h = T.page(), foot = T.run('holdFoot(holdView().e.sum)'); return [/NaN|Infinity/.test(h), txt(foot), (foot.match(/<td/g) || []).length, T.line()]; },
  // 自選有外幣 ETF 但沒填持股：看得到的文字和把判斷關掉時相同
  none() { const g = src => { const keep = SRC.tools; SRC.tools = src; const T = mk(pick(W, '2330', '0050'), Object.keys(W)), o = [txt(T.page()), T.line(), T.head('0050')]; SRC.tools = keep; return JSON.stringify(o); };
    return g(SRC.tools) === g(SRC.tools.replace("!!e && /[KC]$/.test(c)", 'false')); },
  // 試算：外幣 ETF 的最低手續費是 0 並註明；和持股表的損益相同；換到別檔或沒有代號時換回使用者的設定；改折扣不會把 0 存進設定
  async tool() { const T = mk(W), o = [], m = () => T.run('[TL.dt.m, TL.ac.m, TL.ac.mo].join()'), h = {}; T.store.set('tw.fee', '{"d":6,"m":25}');
    T.els['#tlForm'] = { addEventListener: (t, f) => { h[t] = f; } };
    await T.go('ac', '2330'); o.push(m(), T.view.innerHTML.includes('不是新台幣')); await T.go('ac', '00687C');
    o.push(m(), T.view.innerHTML.includes('>外幣</span><span class="muted small">價格是外幣，本頁的「元」不是新台幣</span>'), T.kv('未實現損益') === T.run("holdY(holdView().e.rows.find(x => x.c === '00687C').u)") + ' 元');
    await T.go('dt', '00687C'); h.input({ target: { dataset: { k: 'd' }, value: '5' } }); o.push(T.store.get('tw.fee')); await T.go('dt', '2330'); o.push(m(), T.view.innerHTML.includes('不是新台幣'));
    T.run("TL.ac.m = '30'; TL.ac.mo = '20'"); await T.go('dt', '00636K'); o.push(m()); await T.go('dt', ''); o.push(m(), T.run('TL.dt.b + TL.dt.k + TL.pl.p1 + TL.dv.p')); return o; },
  // 沒有價格的代號：上一檔的價格、種類、股利都清掉；在同一個代號自己填的內容，切換分頁後還在
  async miss() { const T = mk({ '00679B': [5000, 2700] }), g = () => T.run("[TL.dt.b, TL.dt.s, TL.dt.ref, TL.dt.k, TL.pl.p1, TL.pl.p2, TL.ac.cur, TL.ac.k, TL.dv.p, TL.dv.k, TL.dv.c, TL.dv.s, TL.dv.y1, TL.dv.cost, TL.dv.mk, TL.cp.y].join('|')");
    await T.go('dt', '00679B'); T.run("Object.assign(TL.dv, { c: '1.5', s: '20', y1: '3', mk: 'o' }); TL.cp.y = '4'; TL.pl.p2 = '9'; TL.dt.s = '8'"); const a = g(); await T.go('dt', '2314'); const b = g(), miss = T.view.innerHTML.includes('找不到 2314 的資料，請自行輸入價格');
    T.run("TL.dt.b = '12'"); await T.go('ac', '2314'); await T.go('dt', '2314'); return [a, b, miss, T.run('TL.dt.b')]; },
  // 備份鈕：表格不重畫；打開時加上卡片並接好，再按一次拿掉
  bak() { const T = mk(W), h = {}, log = [], nop = { addEventListener() {}, querySelectorAll: () => [], querySelector: () => null, classList: { contains: () => true } }; T.view.addEventListener = () => {}; T.els['#view .watch'] = nop;
    T.els['#wBak'] = { addEventListener: (t, f) => { h[t] = f; } }; T.run("App.watchCols = 'hold'; App.watchEdit = true; renderWatch()"); const was = T.view.innerHTML; T.view.innerHTML = '填到一半';
    T.els['#view .w-bak'] = { remove: () => log.push('remove') }; T.wired = 0; T.run('bakWire = () => { App.wired = (App.wired || 0) + 1; }');
    const e = { currentTarget: { setAttribute: (k, v) => log.push(k + '=' + v), parentNode: { insertAdjacentHTML: (p, s) => log.push(p + (s === T.run('BAK_HTML'))) } } }; h.click(e); const a = T.run('App.bak'); h.click(e);
    return [was.includes('id="wBak" aria-expanded="false"'), T.view.innerHTML, a, T.run('App.bak'), T.run('App.wired'), log.join()]; },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
WANT = {
    "fx": [True, True, False, False, False, False, False, False, False],
    # 00687C：8.98 × 1,000 = 8,980；手續費 ⌊12.79⌋ = 12、債券 ETF 免稅 → 8,968 − 9,000 = −32。00636K：1,000 股 7,550（費 10、稅 7）＋500 股 3,775（費 5、稅 3）→ 11,300 − 10,500 = 800
    "sum": [True, 3, [True, "898000", [12], [0], "-3200"], [True, "1132500", [10, 5], [7, 3], "80000"], [True, "--", None, None, "--"], [128]],
    "text": [True, True, 1, True, True, "我的持股 1,000 股　平均成本 9.00　未實現損益 -32（-0.36%）　12/22 收盤，已扣出售手續費與稅，不含已領的股利；金額是外幣，不是新台幣",
             "我的持股 1,000 股　平均成本 950.00　未實現損益 +1,185,509 元（+124.79%）　12/22 收盤，已扣出售手續費與稅，不含已領的股利",
             "持股 2 檔　今日損益 -52,700 元　未實現損益 +1,195,741 元（+116.09%）　另有外幣 ETF 3 檔，不在合計內以 12/22 收盤全部出售試算，已扣出售手續費與證交稅，不含已領的股利|", "我的持股 100 股　平均成本 5.00　未實現損益 --　平均成本是外幣，不是新台幣"],
    "only": [False, "合計不含外幣 1 檔|", 8, "外幣 ETF 持股 1 檔，不列合計"],
    "none": True,
    "tool": ["25,25,1", False, "0,0,0", True, True, '{"d":5,"m":25}', "25,25,1", False, "0,0,0", "25,30,20", "s"],
    "miss": ["26.35|8|26.35|b|26.35|9|26.35|b|26.35|e|1.5|20|3|27|o|4", "|||s||||s||s||0|||l|", True, "12"],
    "bak": [True, "填到一半", "", None, 1, "aria-expanded=true,afterendtrue,aria-expanded=false,remove"],
}


def run(app=APP, tools=TOOLS, only=None):
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"app": app, "tools": tools, "stk": T115.STK, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-400:]}


def test_scenarios():
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    o = run()
    bad = {k: (o.get(k), v) for k, v in WANT.items() if o.get(k) != v}
    assert not bad and "ERR" not in o, "\n".join(map(str, bad.items())) or o


def test_data():
    """全部 ETF：代號 K、C 結尾的和名稱以 +U、+R、+櫃U、+櫃R 結尾的是同一批（名稱中的「10+」「20+」是年期，不算）。沒有 site/data 時略過。"""
    p = ROOT / "site/data/latest.json"
    if not p.exists():
        print("  （沒有 site/data，略過）")
        return
    L = json.loads(p.read_text(encoding="utf-8"))
    R = L["etfs"]["rows"]
    a, b = ({c for c in R if re.search("[KC]$", c)}, {c for c, x in R.items() if re.search(r"\+櫃?[UR]$", x["n"])})
    assert a == b, (a - b, b - a)


def test_contrast():
    if not shutil.which("node"):
        return
    bad = [("外幣併入合計", "sum", "app", "x.v != null && !x.fx", "x.v != null"), ("套最低手續費", "sum", "app", ", o, fx && { m: 0, mo: 0 })", ", o)"), ("漏了 C", "fx", "tools", "/[KC]$/", "/K$/"), ("股票也算", "fx", "tools", "!!e && /[KC]$/", "/[KC]$/"),
           ("合計沒寫不含", "text", "app", "<span class=\"nw\">不含外幣 ${S.fx} 檔</span>` : ''}", "` : ''}"), ("沒標外幣", "text", "app", ">外幣</i>` : ''}` : `", "></i>` : ''}` : `"), ("頁首寫元", "text", "app", "${x.fx ? '' : ' 元'}", " 元"),
           ("頁首無成交沒註明", "text", "app", "--</span>${x.fx ?", "--</span>${0 ?"), ("只有外幣時沒有合計列", "only", "app", "!S.n ? S.fx ?", "!S.n ? 0 ?"), ("今日頁不見", "only", "app", "!V.n ? V.fx || V.no ?", "!V.n ? 0 ?"), ("沒填持股也標", "none", "app", "${x.h ? '' : ';display:none'}", ""), ("沒填持股也算外幣", "none", "app", "fx = !!h && tlFx", "fx = tlFx"),
           ("試算套 20 元", "tool", "tools", "TL.dt.m = '0'; Object.assign(TL.ac, { m: '0', mo: '0' });", ""), ("0 留到下一檔", "tool", "tools", "if (fx) {", "if (0) {"), ("平均成本頁自己改的不見", "tool", "tools", "m: fx[1] == null ? fx[0] : fx[1], mo: fx[2]", "m: fx[0], mo: '1'"), ("離開代號留著外幣價格", "tool", "tools", "  clear();   // QA178-2", "  //"), ("0 存進設定", "tool", "tools", "I && I.fx ? TL.keep[0] :", "0 ? 0 :"), ("試算沒註明", "tool", "tools", "${I.fx ?", "${0 ?"),
           ("留著上一檔價格", "miss", "tools", "Object.assign(TL.dt, { b: '', s: '', ref: '', k: 's' });", ""), ("留著股利", "miss", "tools", "Object.assign(TL.dv, { mk: 'l', k: 's', p: '', c: '', s: '0', cost: '', y1: '' });", ""), ("留著殖利率", "miss", "tools", " TL.cp.y = '';\n", "\n"),
           ("打開備份重畫", "bak", "app", "    if (App.bak == null) return $('#view .w-bak').remove();", "    return renderWatch();"), ("沒接好按鈕", "bak", "app", "BAK_HTML); bakWire($('#view .w-bak'));", "BAK_HTML);")]
    src, miss = {"app": APP, "tools": TOOLS}, []
    for name, k, f, a, b in bad:
        assert src[f].count(a) == 1, (name, src[f].count(a))
        if run(**{f: src[f].replace(a, b)}, only=[k]).get(k) == WANT[k]:
            miss.append(name)
    assert not miss, miss


def test_files():
    for f in ("app.js", "tools.js"):
        assert f"{f}?v={hashlib.sha1((ROOT / 'site' / f).read_bytes()).hexdigest()[:8]}" in HTML, f
    assert README.count("python3 tests/test_iter127.py ") == 1 and README.count("- 第 127 輪外幣 ETF 與持股小修：") == 1
    assert "第 1 筆是帶入的持股，" in TOOLS and "你的持股，" not in TOOLS
    new = "\n".join(l for s in (APP, TOOLS) for l in s.split("\n") if "外幣" in l) + next(l for l in README.split("\n") if l.startswith("- 第 127 輪"))
    ban = "買進 反彈 見底 買點 超賣 超買 推薦 強勢股 飆股 勝率 保證 穩賺 建議 便宜 亮點 低估 高估 跑贏 跑輸 贏過 輸給 領先 落後 超額報酬".split()
    assert not [w for w in T61.WORDS | set(ban) if w in new], [w for w in T61.WORDS | set(ban) if w in new]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
