"""第 118 輪（不連網、不連資料庫）：自選與持股的備份／匯入（R557～R562）。
在 node 開兩個各自獨立的執行環境（分頁），載入整份 app.js、tools.js，共用一份假的 localStorage；按鈕與文字框用假元件驅動 bakWire。
最後的 test_contrast 把原始碼改壞（反證），確認對應的情境會失敗。

  python3 tests/test_iter118.py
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
import test_iter52 as T52  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, TOOLS, HTML, README = (SRC(p) for p in ("site/app.js", "site/tools.js", "site/index.html", "README.md"))
_mut = T52._mut

JS = r"""
const vm = require('vm'), SRC = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let store, full, logs;
function tab(clip) {
  const T = { els: {}, order: [] }, ls = { getItem: k => store.has(k) ? store.get(k) : null, setItem: (k, v) => { if (full) throw Error('x'); T.order.push(k); store.set(k, String(v)); } };
  const say = (...a) => logs.push(a.join(' '));
  const c = vm.createContext({ document: { addEventListener() {}, querySelector: s => T.els[s] || null, querySelectorAll: () => [], documentElement: { dataset: {} } }, localStorage: ls, location: { hash: '#/watch', href: 'http://x/#/watch' },
    history: { replaceState: say, pushState: say }, fetch: say, console: { log: say, error: say, warn: say, info: say }, matchMedia: () => ({}), addEventListener() {}, navigator: { clipboard: clip && { writeText: clip } } });
  c.window = c; T.run = s => vm.runInContext(s, c); T.run(SRC.app); T.run(SRC.tools);
  T.run(`App.latest = { date: '2026-12-22', stocks: { 2330: { n: '台積電', c: 1 }, 2317: { n: '鴻海', c: 1 }, 1101: { n: '台泥', c: 1 }, 6666: { n: '測<b>', c: 1 } },
    etfs: { rows: { '0050': { n: '元大台灣50', c: 1 }, '00679B': { n: '元大美債20年', c: 1 }, '00950': { n: '凱基ESG BBB債15+', c: 1 } } }, gone: { 2314: { n: '台揚' } } };`);
  // 假的卡片：兩個文字框、兩個狀態列、一顆複製鈕；renderWatch 重畫 = 重新接一次
  const mk = () => { const h = {}, e = { h, value: '', innerHTML: '', textContent: '', addEventListener: (t, f) => { h[t] = f; }, focus() { e.f = 1; }, select() { e.sel = e.value; }, insertAdjacentHTML: (p, s) => { e.innerHTML = s + e.innerHTML; } }; return e; };
  T.open = () => { const [out, inp, msg, box, copy] = [mk(), mk(), mk(), mk(), mk()]; Object.assign(T, { out, inp, msg, box, copy });
    c.__el = { querySelectorAll: s => s === 'textarea' ? [out, inp] : [msg, box], querySelector: () => copy, get lastElementChild() { return box; } }; T.els['#view .w-bak'] = c.__el; T.run('bakWire(__el)'); };
  c.__open = T.open; T.run("App.bak = ''; renderWatch = () => __open();"); T.open();
  T.paste = s => { T.inp.value = s; T.inp.h.input(); return T.see(); };
  T.see = () => T.box.innerHTML.replace(/<\/?div[^>]*>/g, '\n').replace(/<button.*?>(.*?)<\/button>/g, '[$1]').replace(/<\/?(b|span)( [^>]*)?>/g, '').split('\n').filter(Boolean);
  T.ok = () => { T.order.length = 0; T.box.h.click({ target: { closest: s => s === '[data-ok]' ? {} : null } }); return T.box.textContent || T.see(); };
  T.st = () => [store.get('tw.watch') ?? null, store.get('tw.hold') ?? null];
  return T;
}
function init(w = ['2330', '2317', '0050'], h = { 2330: [1000, 95000], 2317: [2000, 20050] }) { store = new Map(w ? [['tw.watch', JSON.stringify(w)], ['tw.hold', JSON.stringify(h)]] : []); full = false; logs = []; }
const plan = (T, s) => { T.run('__s = ' + JSON.stringify(s)); return JSON.parse(T.run('JSON.stringify(bakPlan(__s))')); };
const S = {
  // 匯出 → 清空 → 匯入：順序與持股完全相同；沒有任何網址、連線、主控台輸出
  async trip() { init(['2330', '00950', '0050', '2314', '00679B'], { 2330: [1000, 95000], '00679B': [5, 2705], '00950': [7, 1500] }); let cb; const A = tab(async t => { cb = t; }), was = A.st(); await A.copy.h.click(); const m = A.msg.textContent;
    init(null); const B = tab(); B.paste(cb); const before = B.st(), msg = B.ok(); return [cb, m, before, msg, JSON.stringify(B.st().map(x => Object.entries(JSON.parse(x)).sort())) === JSON.stringify(was.map(x => Object.entries(JSON.parse(x)).sort())), B.order, B.run('App.bak') + '|' + B.inp.value, logs]; },
  // 同一份文字貼回原本的裝置：全部不變，沒有「匯入」鈕
  async same() { init(); const A = tab(); return A.paste(A.out.value); },
  // 剪貼簿不能用（沒有或被拒絕）：選取文字並說明
  async noclip() { const o = []; for (const f of [undefined, async () => { throw Error('no'); }]) { init(); const A = tab(f); await A.copy.h.click(); o.push(A.msg.textContent, A.out.sel === A.out.value && A.out.f === 1); } return o; },
  // 合併：更新列出舊值 → 新值；沒附持股的不動原有持股；文字裡沒有的都保留
  async merge() { init(); const A = tab(), see = A.paste('2330 台積電 1500 960.5\n2317 鴻海\n0050 元大台灣50 10 90\n1101 台泥'), b = A.st(); return [see, b, A.ok(), A.st()]; },
  // 各種寫法都讀得懂
  async forms() { init([]); const A = tab(), P = s => plan(A, s); return [P('\uFEFF２３３０\t台積電\t１，０００\t９５０．５'), P('  2330   1,000   950  \r\n\r\n00679b\t元大美債20年\t5\t27.50\t'), P('代號 名稱 股數 平均成本\r0050 元大台灣50'), P('2330\t\t1000\t950'), P('00950 凱基ESG BBB債15+ 7 15\n1101 改名了 3 40.10')].map(p => [p.add, p.upd, p.same, p.bad.length]); },
  // 讀不懂的：不丟、不猜，逐行列出
  async bad() { init(); const A = tab(), p = plan(A, ['9999 甲 1 1', '台積電 1 1', '50 元大台灣50 1 1', '2330 台積電 1000', '2330 台積電 -5 900', '2330 台積電 5 -900', '2330 台積電 0 900', '2330 台積電 1.5 900', '2330 台積電 5 900.123', '2330 台積電 5 0', '2330 台積電 1000股 950元', '2330 1000股 950元',
    '2330 台積電 1000000000000 900', '2330 台積電 5 1000000000000', '2330 台積電 5 900 備註', '2330 台積電 1e3 900', '2330,台積電,1000,950', '__proto__ 1 1', '2330\t台積電\t5\t950,5', '2330 台積電 1, 500', '2330\t台積電\t5\t950.5²', '2330\t台積電\t\t950\t1000', '2330\t改名 30\t1000', '2330\t-5\t900\t3', '2330 台積電 7 900', '2330 台積電 8 900'].join('\n')); return [p.add, p.upd, p.same, p.bad.map(b => b[0] + b[2])]; },
  // 標題列的欄位順序或單位不同：都不收
  async odd() { init([]); const A = tab(); return ['代號\t名稱\t平均成本\t股數\n2330\t台積電\t950\t1000', '股票代號 名稱 張數 平均成本\n2330 台積電 1 950', '代號\t名稱\t股數\t平均成本\n2330\t改名 30\t1,000\t950'].map(s => plan(A, s)).map(p => [p.add, p.bad.length]); },
  // escape、過長與過多的行、本站認不得但已在自選的代號
  async show() { init(['8888'], { 8888: [1, 100] }); const A = tab(); A.paste('<img src=x onerror=alert(1)>\n6666 測<b> 1 1\n' + 'x'.repeat(99)); const h = A.box.innerHTML; const n = A.paste('zz\n'.repeat(30)).length; return [h.includes('<img'), h.includes('&lt;img src=x'), h.includes('測&lt;b&gt; 6666'), h.includes('x'.repeat(40) + '…」'), h.includes('x'.repeat(41)), n, plan(A, '8888 2 1').upd, plan(A, A.out.value).same]; },
  // 列出內容後另一個分頁改了：先不寫入、重新列出，再按一次才寫；不蓋掉另一個分頁的改動
  async tabs() { init(); const A = tab(), B = tab(); A.paste('2330 台積電 5 900\n1101 台泥 1 30\n2314 台揚'); B.run("App.watch.add('2314'); saveWatch(); { const H = holdLoad(); H['2330'] = [3, 100]; H['2314'] = [9, 100]; holdSave(H); }"); const s = A.st(), m = A.ok(), kept = String(A.st()) === String(s); A.run('App.watchLate = true'); return [m, kept, A.ok(), A.st(), A.run('App.watchLate')]; },
  // 貼上的文字還沒匯入時，其他分頁的改動不重畫；清空後照舊
  async hold() { init(); const A = tab(); let n = 0; A.run('renderWatch = () => __n()'); A.run('__n = 0'); A.run('renderWatch = () => { __n++; }; App.watchLate = true'); A.paste('2330'); A.run('watchDraw()'); const a = A.run('__n'); A.paste(''); A.run('watchDraw()'); return [a, A.run('__n')]; },
  // 不能儲存：照實說明
  async full() { const o = []; for (const s of ['1101 台泥 1 30', '1101 台泥']) { init(); full = true; const A = tab(); A.paste(s); o.push(A.ok()); } return o; },
  // 打開後改過持股，自行選取備份文字時也是現在的內容
  async fresh() { init(); const A = tab(); A.run("{ const H = holdLoad(); H['2330'] = [5, 600]; holdSave(H); }"); A.out.h.focus(); return A.out.value.split('\n')[1]; },
};
(async () => { const out = {}; for (const k of SRC.only || Object.keys(S)) { try { out[k] = await S[k](); } catch (e) { out[k] = 'ERR ' + e.message; } } console.log(JSON.stringify(out)); })();
"""
NO, NUM, DUP = "找不到這個代號", "股數或平均成本讀不懂", "代號重複，只用第一次出現的"
TEXT = "代號\t名稱\t股數\t平均成本\n2330\t台積電\t1000\t950.00\n00950\t凱基ESG BBB債15+\t7\t15.00\n0050\t元大台灣50\n2314\t台揚\n00679B\t元大美債20年\t5\t27.05"
WANT = {
    "trip": [TEXT, "已複製", [None, None], "已加入 5 檔、更新 0 檔", True, ["tw.watch", "tw.hold"], "|", []],
    "same": ["3 檔已在自選，不用更新", "沒有要匯入的內容"],
    "noclip": ["無法自動複製，文字已選取，請自行複製", True] * 2,
    "merge": [["會加入 1 檔", "台泥 1101　只加自選，沒有持股", "會更新 2 檔", "台積電 2330　1,000 股、成本 950.00 → 1,500 股、成本 960.50", "元大台灣50 0050　沒有持股 → 10 股、成本 90.00", "1 檔已在自選，不用更新", "[匯入]"],
              ['["2330","2317","0050"]', '{"2317":[2000,20050],"2330":[1000,95000]}'], "已加入 1 檔、更新 2 檔",
              ['["2330","2317","0050","1101"]', '{"2317":[2000,20050],"2330":[1500,96050],"0050":[10,9000]}']],
    "forms": [[[["2330", [1000, 95050]]], [], 0, 0], [[["2330", [1000, 95000]], ["00679B", [5, 2750]]], [], 0, 0], [[["0050", None]], [], 0, 0], [[["2330", [1000, 95000]]], [], 0, 0],
              [[["00950", [7, 1500]], ["1101", [3, 4010]]], [], 0, 0]],
    "bad": [[], [["2330", [7, 90000], [1000, 95000]]], 0, [f"1{NO}", f"2{NO}", "3代號可能少了開頭的 0：這個名稱是 0050"] + [f"{i}{NUM}" for i in range(4, 17)] + [f"17{NO}", f"18{NO}"] + [f"{i}{NUM}" for i in range(19, 25)] + [f"26{DUP}"]],
    "odd": [[[], 2], [[], 2], [[["2330", [1000, 95000]]], 0]],
    "show": [False, True, True, True, False, 24, [["8888", [2, 100], [1, 100]]], 1],
    "tabs": [["自選或持股剛改過，請再看一次", "會加入 1 檔", "台泥 1101　1 股、成本 30.00", "會更新 1 檔", "台積電 2330　3 股、成本 1.00 → 5 股、成本 900.00", "1 檔已在自選，不用更新", "[匯入]"], True, "已加入 1 檔、更新 1 檔",
             ['["2330","2317","0050","2314","1101"]', '{"1101":[1,3000],"2314":[9,100],"2317":[2000,20050],"2330":[5,90000]}'], False],
    "hold": [0, 1],
    "full": ["這個瀏覽器無法儲存（可能是私密視窗或封鎖網站資料），重新整理後會消失"] * 2,
    "fresh": "2330\t台積電\t5\t6.00",
}


def run(app=APP, only=None):
    node = shutil.which("node")
    if not node:
        return None
    p = subprocess.run([node, "-e", JS], input=json.dumps({"app": app, "tools": TOOLS, "only": only}), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 else {"ERR": p.stderr[-300:]}


def norm(o):   # 持股的鍵順序不影響內容
    return json.loads(re.sub(r'"(\{\\"\d.*?\})"', lambda m: json.dumps(json.dumps(json.loads(json.loads(m.group(0))), sort_keys=True)), json.dumps(o, ensure_ascii=False)))


def test_flow():
    o = run()
    if o is None:
        print("  （沒有 node，略過執行）")
        return
    bad = {k: (o.get(k), v) for k, v in WANT.items() if norm(o.get(k)) != norm(v)}
    assert not bad and "ERR" not in o, bad or o


BAK = APP[APP.index("// 第 118 輪 Q42-4"):APP.index("// 自選頁每列：「✕」移除")]


def check_privacy(bak=BAK):
    """持股不進網址、不送出、不印；文字框不給線上拼字檢查；分享連結仍只有代號。"""
    return (not any(w in bak for w in ("fetch(", "XMLHttpRequest", "sendBeacon", "console.", "location", "history", "href", "localStorage", "localStore(", "navigator.share"))
            and bak.count("<textarea") == 2 == bak.count('spellcheck="false" autocomplete="off"') and "內含你的持股股數與成本，請不要公開或傳給別人。" in bak)


def test_source():
    assert check_privacy()
    assert "` : ''}<button class=\"chip\" id=\"wBak\" aria-expanded=\"${App.bak != null}\">備份／匯入</button></div>" in APP   # 自選空白時也看得到
    assert "App.bak = App.watchShare = App.watchAdd = App.watchUndo = App.watchEdit = null;" in APP                          # 離開自選頁就清掉貼上的文字
    assert f'app.js?v={hashlib.sha1(APP.encode("utf-8")).hexdigest()[:8]}"' in HTML
    assert README.count("python3 tests/test_iter118.py ") == 1 and README.count("- 第 118 輪自選與持股的備份／匯入：") == 1


def test_contrast():
    miss = [n for n, a, b in (("送出", "msg.textContent = '已複製';", "fetch(out.value);"), ("印出", "msg.textContent = '已複製';", "console.log(P);"), ("拼字檢查", ' readonly spellcheck="false"', " readonly"),
                              ("沒有提醒", "內含你的持股股數與成本", "")) if check_privacy(_mut(BAK, a, b))]
    if run(only=[]) is not None:
        miss += [n for n, k, a, b in [
            ("沒按就寫入", "merge", "box.innerHTML = shown = bakNote(P); };", "box.innerHTML = shown = bakNote(P); P.upd.forEach(([c, h]) => { const H = holdLoad(); H[c] = h; holdSave(H); }); };"),
            ("蓋掉原有持股", "merge", "const H = holdLoad(); all.forEach", "const H = {}; all.forEach"), ("沒附持股算更新", "merge", "else if (h && String(h)", "else if (String(h)"),
            ("相同也算更新", "same", " && String(h) !== String(H[c])", ""), ("先存持股", "trip", "all.forEach(([c]) => App.watch.add(c)); saveWatch();", "all.forEach(([c]) => App.watch.add(c)); holdSave(holdLoad()); saveWatch();"), ("匯入後沒清掉文字", "trip", "    App.bak = ''; App.watchLate", "    App.watchLate"),
            ("複製失敗沒說", "noclip", "out.focus(); out.select(); msg.textContent = '無法自動複製，文字已選取，請自行複製';", ""), ("全形讀不懂", "forms", "t.replace(/[！-～]/g, x => String.fromCharCode(x.charCodeAt(0) - 0xFEE0)).replace", "t.replace"), ("小寫讀不懂", "forms", "c = a.toUpperCase();\n    const n", "c = a;\n    const n"),
            ("名稱有空白讀不懂", "forms", "n && t.startsWith(` ${n} `) ? t.slice(n.length + 1) : ", ""), ("別的名稱讀不懂", "forms", "t.replace(/^ \\p{L}\\S*/u, '')", "t"), ("標題列算錯誤", "forms", " || a === '代號' && !odd) return;", ") return;"), ("只認 \\n", "forms", "/\\r\\n?|\\n/", "/\\n/"),
            ("多的欄位略過", "bad", "h && (A.length > 2 || ", "h && ("), ("負數、0 也收", "bad", "!(h[0] > 0 && h[1] > 0)", "h.some(isNaN)"), ("重複蓋掉", "bad", "if (seen.has(c)) return", "if (0) return"), ("代號不存在也收", "bad", "!n && !App.watch.has(c)", "0"),
            ("沒有 escape", "show", "「${esc(s.slice(0, 40))}", "「${s.slice(0, 40)}"), ("名稱沒有 escape", "show", "${esc(bakName(c) || '')} ${c}", "${bakName(c) || ''} ${c}"), ("自選裡的代號不認", "show", " && !App.watch.has(c)) return no('找", ") return no('找"), ("全部列出", "show", "P.bad.slice(0, 20)", "P.bad"),
            ("沒重看就寫", "tabs", "if (shown !== was) return", "if (0) return"), ("沒讀最新名單", "tabs", "App.bak = inp.value; syncWatch();", "App.bak = inp.value;"), ("訊息被重畫蓋掉", "tabs", "App.watchLate = false; renderWatch();", "renderWatch();"),
            ("還沒匯入就重畫", "hold", " || App.bak) return;", ") return;"), ("存不了沒說", "full", "ok = holdSave(H) && watchRaw === JSON.stringify([...App.watch]);", "ok = holdSave(H);"),
            ("²變成 2", "bad", "t.replace(/[！-～]/g, x => String.fromCharCode(x.charCodeAt(0) - 0xFEE0))", "t.normalize('NFKC')"), ("逗號不檢查", "bad", "z.includes(',') &&", "0 &&"), ("空的一格往前補", "bad", "T.length > 2 && T[0] === a ?", "0 ?"),
            ("不看標題列", "odd", "odd = odd || ", "0 && "), ("備份框過期", "fresh", "out.addEventListener('focus', () => { out.value = bakText(); });", "out.addEventListener('focus', () => {});"),
        ] if norm(run(_mut(APP, a, b), only=[k]).get(k)) == norm(WANT[k])]
    assert not miss, miss


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("OK")
