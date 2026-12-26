"""第 129 輪（不連網、不連資料庫）：泡泡圖每顆泡泡的文字（R620～R627）。取出 app.js 的 bubbleLabels、drawBubble，用假的 Plotly 收下每一天的圖，
換算回像素後量文字方框：沒寫的、重疊、壓到別顆泡泡、超出圖、引線穿過文字、壓到 0 軸線；另查回放的順序、點文字與滑過文字、視窗縮放、換分組。test_contrast 把原始碼改壞（反證）。

  python3 tests/test_iter129.py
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
import test_iter27 as T27  # noqa: E402
import test_iter61 as T61  # noqa: E402

APP, HTML, README = ((ROOT / p).read_text(encoding="utf-8") for p in ("site/app.js", "site/index.html", "README.md"))
JS = r"""
const { src, groups, dates, W, H, at, only } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const cw = s => [...s].reduce((a, c) => a + (c.charCodeAt(0) > 255 ? 1 : .72), 0), out = {}, shown = [], App = {}, ls = [];
const gd = { clientWidth: W, clientHeight: H, h: {}, on(t, f) { this.h[t] = f; }, emit(t, e) { this.h[t](e); }, getBoundingClientRect: () => ({ left: 100, top: 50 }), addEventListener(t, f) { (this.L ??= new Set()).add(f); }, removeEventListener(t, f) { this.L?.delete(f); } };
if (at != null) gd._fullLayout = { sliders: [{ active: at }] };
const bNote = {}, $ = s => s === '#bubble' ? gd : s === '#bNote' ? bNote : { closest: () => ({ scrollIntoView() { scrolls++; } }) }, css = v => v, isDark = () => false, esc = s => s, sgn = v => String(v), yi = v => (v > 0 ? '+' : '') + Math.round(v * 1e4) + '萬', fmt = v => String(v);
const localStore = (k, d, v) => ls.push(v), showGroup = g => shown.push(g.name), gOld = () => {}, document = { createElement: () => ({ getContext: () => ({ measureText: s => ({ width: cw(s) * 100 }) }) }) };
let plots = 0, first, anim = [], scrolls = 0, tips = [];
const Plotly = { newPlot(id, d, L) { plots++; gd.frames = []; gd.layout = L; gd._fullLayout = { _size: { l: 56, t: 12, w: W - 68, h: H - 143 }, sliders: [{ active: L.sliders[0].active }] }; return Promise.resolve(gd); },
  addTraces(g, t) { first = JSON.stringify(t); g.data = t; t.forEach(x => { for (const o of [x.marker, x.textfont]) if (o) o.size = o.color = 0; }); },   // 真的 Plotly 換日時會直接改寫畫面上這一份的字級與顏色
  Fx: { hover(g, [p]) { tips.push(g.data[p.curveNumber].ids[p.pointNumber]); } }, addFrames(g, f, i) { g.frames.splice(i[0], 0, ...f); }, animate(g, n) { anim.push(n[0]); } }, window = { Plotly };
eval(src + ';globalThis.draw = drawBubble; globalThis.symlog = symlog');
const hit = (a, b, e = .01) => a[0] + e < b[2] && b[0] + e < a[2] && a[1] + e < b[3] && b[1] + e < a[3], far = (c, b) => Math.hypot(c.x - Math.max(b[0], Math.min(c.x, b[2])), c.y - Math.max(b[1], Math.min(c.y, b[3])));
function measure([dot, line, text]) {
  const S = gd._fullLayout._size, X = gd.layout.xaxis.range[1], Y = gd.layout.yaxis.range[1], px = x => S.l + (x + X) / 2 / X * S.w, py = y => S.t + (Y - y) / 2 / Y * S.h, m = { n: 0, no: 0, txt: 0, over: 0, out: 0, cut: 0, quad: 0, name: 0, color: 0, far: 0, wrong: 0, axis: 0, dots: 0 };
  const B = dot.ids.map((n, i) => ({ n, x: px(dot.x[i]), y: py(dot.y[i]), r: dot.marker.size[i] / 2 })), T = [];
  text.text.forEach((t, i) => { m.n++; if (!t) return m.no++; const ls = t.split('<br>').map(s => s.replace(/<.*?>/g, '')), f = text.textfont.size[i], w = Math.max(...ls.map(cw)) * f / 2, h = ls.length * f * .65, x = px(text.x[i]), y = py(text.y[i]); T.push({ i, n: text.ids[i], ls, x, y, b: [x - w, y - h, x + w, y + h] }); });
  const Q = gd.layout.annotations.map(a => [px(a.x) - 20, py(a.y) - 12, px(a.x) + 20, py(a.y) + 12]);
  T.forEach((t, a) => { const c = B[t.i], inside = Math.hypot(t.x - c.x, t.y - c.y) < c.r; if (!t.ls.join('').startsWith(t.n)) m.name++;
    T.slice(a + 1).forEach(u => { if (hit(t.b, u.b, .5)) m.txt++; }); if (B.some((o, j) => (inside ? j > t.i : 1) && far(o, t.b) < o.r - .01)) m.over++;
    if (t.b[0] < S.l || t.b[1] < S.t || t.b[2] > S.l + S.w || t.b[3] > S.t + S.h) m.out++; if (!inside && Q.some(q => hit(q, t.b))) m.quad++; if (!inside && (hit([px(0), 0, px(0), 1e4], t.b) || hit([0, py(0), 1e4, py(0)], t.b))) m.axis++; if ((text.textfont.color[t.i] === '#fff') !== inside) m.color++; });
  groups.forEach((g, i) => { const [x1, x0] = line.x.slice(i * 3, i * 3 + 2).map(px), [y1, y0] = line.y.slice(i * 3, i * 3 + 2).map(py), c = B.find(b => b.n === g.name), t = T.find(t => t.n === g.name); if (!c || line.marker.size[i * 3 + 1] === 0) { if (c && Math.hypot(x0 - c.x, y0 - c.y) > .01) m.far++; return; }
    if (Math.hypot(x0 - c.x, y0 - c.y) > c.r || far({ x: x1, y: y1 }, t.b) > 2.5) m.far++;                                    // 線尾在自己的泡泡裡、線頭在自己的文字上
    const top = B.filter(o => Math.hypot(x0 - o.x, y0 - o.y) < o.r).pop(); if ((top.n !== g.name) !== (line.marker.color[i * 3 + 1] === '#1b1b1b')) m.wrong++;   // 指到別顆身上的都標黑點
    for (let k = 1; k < 60; k++) { const p = { x: x0 + (x1 - x0) * k / 60, y: y0 + (y1 - y0) * k / 60 }; if (T.some(u => u !== t && far(p, u.b) === 0 && hit([p.x, p.y, p.x, p.y], u.b, .5))) { m.cut++; break; } } });
  const E = groups.map((g, i) => line.marker.size[i * 3 + 1] && line.x.slice(i * 3, i * 3 + 2).flatMap((x, j) => [px(x), py(line.y[i * 3 + j])])).filter(Boolean);
  E.forEach(a => E.forEach(b => { if (a !== b && [...Array(41).keys()].some(k => Math.hypot(a[0] + (a[2] - a[0]) * k / 40 - b[2], a[1] + (a[3] - a[1]) * k / 40 - b[3]) < 4)) m.dots++; }));   // 別條的線尾落在這條線上
  return m;
}
const sum = L => L.reduce((a, m) => Object.fromEntries(Object.keys(m).map(k => [k, (a[k] || 0) + m[k]])), {}), tick = () => new Promise(r => setTimeout(r, 0));
(async () => {
  draw(groups, dates); await tick(); const early = gd.frames.map(f => f.name); while (gd.frames.length < dates.length) await tick();
  const M = gd.frames.map(f => measure(f.data)); out.all = sum(M); out.last = M.at(-1); out.order = gd.frames.map(f => f.name).join() === dates.join(); out.first = first === JSON.stringify(gd.frames[at ?? dates.length - 1].data); out.lines = gd.frames.every(f => f.data[1].x.length === groups.length * 3); out.same = gd.frames.every(f => f.data[2].customdata === f.data[0].customdata);
  out.early = early.length < dates.length; out.note = bNote.textContent;
  // 點泡泡外的文字（最左邊 3px）、點空白、換到別天以後再點
  const tap = (k, n) => { const f = gd.frames[k].data, i = f[2].ids.indexOf(n), S = gd._fullLayout._size, X = gd.layout.xaxis.range[1], Y = gd.layout.yaxis.range[1], w = cw(f[2].text[i].replace(/<.*?>/g, '')) * f[2].textfont.size[i] / 2; gd.onpointerdown({ clientX: 100 + S.l + (f[2].x[i] + X) / 2 / X * S.w - w + 3, clientY: 50 + S.t + (Y - f[2].y[i]) / 2 / Y * S.h }); gd.onclick(); };
  const ext = k => { const f = gd.frames[k].data; return f[2].ids.filter((n, i) => f[2].textfont.color[i] !== '#fff' && f[2].text[i]); }, k = at ?? dates.length - 1, a = ext(k); a.forEach(n => tap(k, n)); out.tap = shown.join() === a.join() && a.length > 3; shown.length = 0; out.scroll0 = scrolls; await new Promise(r => setTimeout(r, 200)); out.scroll1 = scrolls === (gd.clientWidth < 600 ? a.length : 0);
  let stop = 0; const L = gd._fullLayout._size, f0 = gd.frames[k].data[2], mv = [...gd.L]; a.forEach(n => { const i = f0.ids.indexOf(n), w = cw(f0.text[i].replace(/<.*?>/g, '')) * f0.textfont.size[i] / 2; for (const e of [3 - w, w - 3]) mv.forEach(h => h({ clientX: 100 + L.l + (f0.x[i] + gd.layout.xaxis.range[1]) / 2 / gd.layout.xaxis.range[1] * L.w + e, clientY: 50 + L.t + (gd.layout.yaxis.range[1] - f0.y[i]) / 2 / gd.layout.yaxis.range[1] * L.h, stopPropagation() { stop++; } })); });   // 滑過文字兩端
  mv.forEach(h => h({ clientX: 101, clientY: 51, stopPropagation() { stop++; } })); out.tips = tips.join() === a.flatMap(n => [n, n]).join() && stop === tips.length;
  gd.onpointerdown({ clientX: 101, clientY: 51 }); gd.onclick(); out.blank = shown.length; gd.h.plotly_animatingframe({ name: dates[0] }); const z = ext(0); z.forEach(n => tap(0, n)); out.tap0 = shown.join() === z.join(); shown.length = 0; gd.h.plotly_click({ points: [{ customdata: [groups[1].name] }] }); out.dot = shown.join() === groups[1].name;
  // 視窗縮放：大小沒變不重畫、變了重畫並留在原日期；換分組後舊圖不再改說明
  const p0 = plots; gd.h.plotly_relayout({ autosize: true }); out.p1 = plots - p0; const old = gd.h.plotly_animatingframe; gd.clientWidth = W - 50; gd._fullLayout.sliders[0].active = 1; gd.h.plotly_relayout({ autosize: true }); await tick(); out.p2 = [plots - p0, gd.layout.sliders[0].active]; bNote.textContent = 'x'; old({ name: dates[0] }); out.stale = bNote.textContent;
  // 還沒算到的日期先被拉到：算好時補換；中途重畫時舊的不再加
  gd._fullLayout.sliders[0].active = 1; draw(groups, dates); await tick(); draw(groups, dates); await tick(); gd._fullLayout.sliders[0].active = 0; anim.length = 0; for (let i = 0; i < dates.length * 6; i++) await tick(); out.anim = anim.join() === dates[0]; out.dup = gd.frames.length === dates.length; out.lis = gd.L.size;
  console.log(JSON.stringify(out));
})();
"""


def _case(n=28):
    """固定的假資料：沿對角線擠在一起的 n 個族群、4 天；名稱含英文與長名稱。"""
    names = ["半導體", "電腦及週邊", "IC設計", "PCB與CCL", "交通運輸及航運", "AI伺服器", "石化及塑橡膠", "鋼鐵", "ASIC", "矽光子CPO"]
    G = [{"name": names[i % 10] + ("" if i < 10 else "甲乙丙"[i // 10 - 1]), "frames": [[round((i * 7 % n - n / 2.5 + k) * abs(i * 7 % n - n / 2.5 + k) * .9, 2), round((i * 7 % n - n / 2.5) * .8 + (i * 13 % 7 - 3) * .5 + k * .3, 2),
          (i * 5 % 9 - 4), 4000 / (i + 1) ** 1.3 + k] for k in range(4)]} for i in range(n)]
    return G, ["2026-12-18", "2026-12-21", "2026-12-22", "2026-12-23"]


def run(app=APP, G=None, dates=None, W=1074, H=648, at=None):
    if not G:
        G, dates = _case()
    src = "const SYMLOG_C" + app[app.index("const SYMLOG_C") + 14:app.index("// 第 28 輪 D28-04：手機（≤720）加")] + app[app.index("function bubbleLabels("):app.index("const groupMeta =")]
    p = subprocess.run(["node", "-e", JS], input=json.dumps({"src": src.replace("const symlog =", "var symlog ="), "groups": G, "dates": dates, "W": W, "H": H, "at": at}), capture_output=True, text=True, timeout=60)
    return json.loads(p.stdout) if p.returncode == 0 and p.stdout else {"ERR": p.stderr[-500:]}


ZERO = ("txt", "over", "out", "cut", "quad", "name", "color", "far", "wrong")
FLAG = {"order": True, "first": True, "lines": True, "same": True, "early": True, "tap": True, "blank": 0, "tap0": True, "dot": True, "p1": 0, "p2": [1, 1], "stale": "x", "anim": True, "dup": True, "scroll0": 0, "scroll1": True, "tips": True, "lis": 1}


def bad(o, miss=0):
    return o.get("ERR") or {k: o["all"][k] for k in ZERO if o["all"][k]} | {k: o[k] for k, v in FLAG.items() if o[k] != v} | ({"no": o["all"]["no"]} if o["all"]["no"] > miss else {}) | ({k: o["all"][k] for k, n in (("axis", 0), ("dots", 9)) if o["all"][k] > n} if not o["all"]["no"] else {})   # 每顆都放得下時：不壓 0 軸線、線尾少落在別條線上


def test_scenarios():
    """假資料：桌機每顆都有完整名稱；手機擠不下的不寫，圖下方寫出顆數；停在別的日期重畫。"""
    if not shutil.which("node"):
        print("  （沒有 node，略過執行）")
        return
    assert not bad(run()), bad(run())
    o = run(W=274, H=409)
    assert not bad(o, 60) and o["last"]["no"] and o["note"].startswith(f"{o['last']['no']} 顆放不下文字，點泡泡或切到「清單」看名稱"), o
    n = lambda app: run(app, W=274, H=409)["all"]["no"]
    assert n(APP) < n(APP.replace("if (axis.length && lost(L))", "if (0)"))   # 避開軸線會少寫時，改用不避的排法
    assert not bad(run(at=2)) and not bad(run(APP, *_case(34), W=274, H=409), 60)


def test_data():
    """真實資料三組 × 全部日期：1280、1024 寬沒寫的 ≤ 1%，最新一天全部都有；375 寬 ≤ 10%。沒有 site/data 時略過。"""
    p = ROOT / "site/data/latest.json"
    if not p.exists() or not shutil.which("node"):
        print("  （沒有 site/data 或 node，略過）")
        return
    L = json.loads(p.read_text(encoding="utf-8"))
    for w, h, lim in ((1074, 648, .01), (978, 553, .01), (329, 585, .1)):
        for k, G in L["groups"].items():
            o = run(G=G, dates=L["dates"], W=w, H=h)
            assert not o.get("ERR") and not {x: o["all"][x] for x in ZERO if o["all"][x]} and o["all"]["no"] <= lim * o["all"]["n"] + (w < 500) * 5 and (w < 500 or not o["last"]["no"]), (w, k, o)


def test_contrast():
    if not shutil.which("node"):
        return
    rows = [("文字互相重疊", "bad(p, o) ? n < 12", "0 ? n < 12"), ("擠不下也硬寫", ": 1e9 :", ": 900 :"), ("壓到別顆泡泡", "|| B.some(o => gap(o.x, o.y, b) < o.r + 1)) return;", ") return;"), ("泡泡內被上層蓋到", "&& !B.some((o, j) => j > i && gap(o.x, o.y, b) < o.r)", ""),
            ("超出圖", "if (out(b) || keep", "if (keep"), ("壓到象限字", "keep.some(k => hit(k, b)) || B.some(o => gap(o.x, o.y, b) < o.r + 1)) return;", "B.some(o => gap(o.x, o.y, b) < o.r + 1)) return;"), ("引線穿過別的文字", "|| o.s && cut(o.s, p.b) || p.s && cut(p.s, o.b);", ";"), ("名稱截斷", "[c.n, c.amt], [c.n], at", "[c.n.slice(0, 2), c.amt], [c.n], at"),
            ("蓋住的沒標黑點", "hid: B.some((o, j) =>", "hid: 0 && B.some((o, j) =>"), ("日期倒過來", "data: T }], [0])", "data: T }], [gd.frames.length])"), ("沒寫的不說", "n0 && `", "0 && `"), ("點文字沒反應", "gd.onclick = () => hit &&", "gd.onclick = () => 0 &&"), ("換日後點到舊位置", "{ cur = k; ", "{ "),
            ("沒有跟著縮放", "size() !== was) drawBubble", "0) drawBubble"), ("大小沒變也重畫", "e.autosize && size() !== was", "e.autosize"), ("縮放後跳回最新一天", "._fullLayout?.sliders?.[0].active ?? last", "._x ?? last"), ("舊圖改說明", "if (App.bRun === run) {", "if (1) {"), ("重畫後兩份一起加", "if (App.bRun !== run || !gd._fullLayout) return;", ""),
            ("先拉到的日期不補", "if (k !== cur && gd._fullLayout.sliders[0].active === k) Plotly", "if (0) Plotly"), ("引線數每天不同", "line = own.map(l => l.t && l.s)", "line = own.map(l => l.t && l.s).filter(Boolean)"), ("一次算完", "if (k) setTimeout(add, 0, k - 1);", "if (k) add(k - 1);"),
            ("最新一天和畫面共用", "JSON.parse(JSON.stringify(T))", "T"), ("文字壓到 0 軸線", "(axis.some(k => hit(k, b)) ? 40 : 0)", "0"), ("線尾落在別條線上", "o.s && mix(p.s, o.s) ? 80", "cross(p.s, o.s || p.s) ? 80"), ("滑過文字顯示別顆", "Plotly.Fx.hover(gd, [{ curveNumber: 2, pointNumber: i }])", ""),
            ("手機點了馬上捲", "setTimeout(() => $('#gTitle')?.closest('.card').scrollIntoView(), 120)", "$('#gTitle').closest('.card').scrollIntoView()"), ("縮放後疊加監聽", "gd.removeEventListener('mousemove', gd.bMove, true);", "")]
    miss = []
    for name, a, b in rows:
        assert APP.count(a) == 1, (name, APP.count(a))
        m = APP.replace(a, b)
        o = run(m, W=274, H=409) if name == "沒寫的不說" else run(m)
        if name == "沒寫的不說":
            if o.get("ERR") or not o["note"].startswith(f"{o['last']['no']} 顆"):
                continue
        elif bad(o) or bad(run(m, *_case(34), W=274, H=409), 999):          # 桌機放得下、沒壞到的，用手機寬再試
            continue
        miss.append(name)
    assert not miss, miss


def test_color():
    """泡泡內白字、泡泡外一般文字色：對比 ≥ 4.5（色階兩端與中間的顏色；象限底色很淡，以卡片底計）。"""
    scale = re.search(r"colorscale: \[\[0, '(#\w+)'\], \[0\.5, '(#\w+)'\], \[1, '(#\w+)'\]\]", APP).groups()
    assert all(T27._cr("#ffffff", c) >= 4.5 for c in scale) and T27._cr("#1b1b1b", "#ffffff") >= 4.5 and T27._cr("#ececec", "#17181b") >= 4.5
    assert "color: lab.map(l => l.s ? text : '#fff')" in APP and "const text = css('--text')" in APP


def test_files():
    assert f"app.js?v={hashlib.sha1((ROOT / 'site/app.js').read_bytes()).hexdigest()[:8]}" in HTML
    assert HTML.count("https://") == 2 and '<div class="muted small" id="bNote"></div>' in APP and "frame: { duration: 900, redraw: true }, transition: { duration: 400 }" in APP
    assert README.count("python3 tests/test_iter129.py ") == 1 and README.count("- 第 129 輪泡泡圖文字：") == 1
    new = APP[APP.index("// 第 129 輪（R620"):APP.index("const groupMeta =")] + next(l for l in README.split("\n") if l.startswith("- 第 129 輪"))
    ban = "買進 反彈 見底 買點 超賣 超買 推薦 強勢股 飆股 勝率 保證 穩賺 建議 便宜 亮點 低估 高估 跑贏 跑輸 贏過 輸給 領先 落後 超額報酬".split()
    assert not [w for w in T61.WORDS | set(ban) if w in new], [w for w in T61.WORDS | set(ban) if w in new]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_") and callable(f):
            print("==", n)
            f()
    print("全部通過")
