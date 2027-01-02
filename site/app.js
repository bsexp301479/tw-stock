// 台股資金流：單頁網站，只讀 data/ 底下的靜態 JSON（由 python -m twstock export 產生）
'use strict';

const App = {
  latest: null,
  nav: 0,          // 第 109 輪 F109-1：第幾次換頁
  stockCache: {},
  group: ['industry', 'chain', 'concept'].find(g => g === localStore('group')) || 'industry',   // industry 類股 / chain 產業鏈 / concept 概念股
  watch: new Set(watchArr(localStore('watch', null))),
};

// ─── 小工具 ─────────────────────────────────────────────
function localStore(key, fallback, value) {
  // 私密視窗或封鎖網站資料時 localStorage 會丟錯，失敗就當作沒有存
  const m = localStore.m = localStore.m || {};   // 第 242 輪 R1321：存不進去的設定留在記憶體，分頁與篩選這次仍可用；自選、持股靠讀回比對判斷能不能存，不可留
  if (key === 'focus') { if (value !== undefined) localStore.f = value; else if (localStore.f) return localStore.f; }   // QA207-1：看的族群在記憶體也留一份，存不進去時泡泡圖的連結仍打得開
  try {
    if (value === undefined) return key in m ? m[key] : localStorage.getItem('tw.' + key) ?? fallback;
    localStorage.setItem('tw.' + key, value); delete m[key];
  } catch (e) { if (value !== undefined && !['watch', 'hold', 'seen'].includes(key)) m[key] = String(value); }
  return fallback;
}
const $ = (sel, root = document) => root.querySelector(sel);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// 第 133 輪 F130-7（R667）：tvf = 成交額 tv（億，匯出到 0.01 億）不到 0.1 億改寫萬；有成交量 v 但 tv 是 0（不到 0.005 億）寫「不到50萬」。d = 其他金額的小數位
const fmt = (n, d = 0) => n == null || isNaN(n) ? '--' : (fmt[d] ??= new Intl.NumberFormat('zh-TW', { minimumFractionDigits: d, maximumFractionDigits: d })).format(n).replace(/^-(?=[0.]+$)/, ''),   // 第 145 輪 F145-20：四捨五入後是 0 的負數不寫「-0.0」
  tvf = (tv, v, d) => tv > 0 && tv < 0.1 ? fmt(tv * 1e4) + '萬' : tv === 0 && v > 0 ? '不到50萬' : fmt(tv, d) + '億';
// 第 187 輪 U187-B1（R1106）：fmt、pfmt 的格式物件只建立一次，ETF 列表換排序約快 3 倍
// 股價最多兩位小數，尾數的 0 不顯示（2,415、90.9、12.35）
const pfmt = n => n == null || isNaN(n) ? '--' : (pfmt.f ??= new Intl.NumberFormat('zh-TW', { maximumFractionDigits: 2 })).format(n);
const psgn = n => n == null ? '--' : (n > 0 ? '+' : '') + pfmt(n);                 // 價差：+1.2、-10
// QA111-1：匯出的 -0.0 不寫成「-0.00」（第 145 輪起由 fmt 處理）
const sgn = (n, d = 2) => n == null ? '--' : (n > 0 ? '+' : '') + fmt(n, d);
const cls = n => n > 0 ? 'up' : n < 0 ? 'dn' : 'flat';
// 表格的漲跌欄；今天無成交的股票顯示「無成交」（收盤價為最後成交日）；前一交易日無成交時 tooltip 註明相對日期
// 第 50 輪 F50-1（R73）：有成交且收在漲停價／跌停價（匯出的 lm = 1／-1）時，百分比下面加小字「漲停」「跌停」
const pctCell = s => s.nt ? `<td class="flat small" title="最後成交 ${s.nt}">無成交</td>`
  : `<td class="num ${cls(s.p)}${s.rel ? ' rel' : ''}"${s.rel ? ` title="相對 ${md(s.rel)} 收盤（前一交易日無成交）"` : ''}>${sgn(s.p)}%${s.lm === 1 ? '<span class="sub2">漲停</span>' : s.lm === -1 ? '<span class="sub2">跌停</span>' : ''}</td>`;
// 不到 0.05 億四捨五入後是 0，避免顯示「-0.0億」；第 87 輪 F87-3（R427）：不到 0.05 億改寫「萬」（四捨五入到萬），四捨五入後是 0 才寫「0億」
// 第 30 輪 D30-10：ycls 是 yi 數字的漲跌色，顯示「0億」時為灰色（顏色跟著顯示的數字）
const yi = n => n == null ? '--' : Math.abs(n) < 0.05 ? (Math.round(n * 1e4) ? sgn(Math.round(n * 1e4), 0) + '萬' : '0億') : sgn(n, Math.abs(n) >= 100 ? 0 : 1) + '億', ycls = n => cls(n != null && !Math.round(n * 1e4) ? 0 : n);
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

// 第 109 輪 F109-3（R520）：e.net = 連不上、伺服器錯誤、內容中斷；e.miss = 沒有這個檔（有的主機對不存在的檔回 200 和首頁 HTML）
const files = {}, reads = new Map();   // 同一個檔正在讀時共用同一次請求；data/etfs/ 讀過就留著（主動 ETF 換分頁、換排序不再等網路）
// 第 116 輪 F114-11（R551）：連續 20 秒沒有收到任何資料就中斷，算連線失敗；每收到一段重新計時，慢但有在傳的檔不受影響。reads = 還沒讀完的 → 第幾次換頁；換頁後再讀資料時中斷舊的（getJSON），再點回來會重新讀
async function readJSON(url, bg) {
  let net = true, keep = false, t;
  const nav = App.nav;
  const ac = new AbortController(), stop = () => { delete files[url]; ac.abort(); };
  const wait = () => { clearTimeout(t); t = setTimeout(stop, 20000); };
  if (!bg) reads.set(stop, App.nav);
  try {
    wait();
    const r = await fetch(url, { cache: 'no-cache', signal: ac.signal });
    net = r.status >= 500;
    if (!r.ok || /html/.test(r.headers.get('content-type'))) throw new Error(`${url} ${r.status}`);
    net = true;
    const dec = new TextDecoder(), rd = r.body.getReader();
    let s = '', x;
    while (wait(), !(x = await rd.read()).done) s += dec.decode(x.value, { stream: true });
    const d = JSON.parse(s);
    await checkNew(url, d, r.headers, nav);
    keep = url.startsWith('data/etfs/');
    return d;
  } catch (e) { throw App.err = Object.assign(e, { net, miss: !net }); }
  finally { clearTimeout(t); reads.delete(stop); if (!keep && !ac.signal.aborted) delete files[url]; }
}
// F109-1（R518）：資料回來時已經換頁就不再往下跑（永遠不完成），較慢的舊頁面不會蓋掉新頁面；bg = 和頁面無關的背景讀取
async function getJSON(url, bg) {
  const nav = App.nav;
  reads.forEach((n, stop) => { if (n !== nav) stop(); });
  try { return await (files[url] = files[url] || readJSON(url, bg)); }
  finally { if (!bg && nav !== App.nav) await new Promise(() => {}); }
}
// 第 176 輪 U173-B1（R1050～R1053）：網頁開著時重新匯出，各頁讀到的檔會比 App.latest 新。讀每個檔都在這裡核對，新資料不和舊的 latest.json 一起顯示。
// 較新 = 檔案的資料日比較晚，或伺服器寫的修改時間（Last-Modified）晚於 latest.json（匯出時最後寫）；沒有修改時間的主機最多每分鐘重讀一次 latest.json（沒變時只回 304）。
// latest.json 也換了 → 剛換頁而且沒有輸入過就重新載入（App.typed；10 分鐘內最多自動一次，不會一直重來），其他情況丟出 stale 2；latest.json 還沒換（匯出中，或中途停下）→ stale 1；latest.json 內容相同、修改時間也一樣新（整份重新複製）→ 照常顯示（QA176-1）；檔案時間比伺服器現在的時間還晚 → 時間不準，不拿來判斷（第 178 輪 QA176-3，R1062）。較舊的檔（沒有最新行情的股票）照常顯示
const newKey = L => [L.date, L.flow_date, L.updated_at, L.status?.exported_at].join('|');
async function checkNew(url, d, h, nav) {
  const t = k => Date.parse(h?.get(k)), lm = t('last-modified'), L = App.latest;
  if (url === 'data/latest.json') { App.readAt = Date.now(); App.lmNow = lm; if (!L) Object.assign(App, { key: newKey(d), lm, at: t('date') }); return; }
  if (!App.key) return;
  const own = url.startsWith('data/etfs/'), day = own ? d.sum?.d : typeof d.d === 'string' ? d.d : (d.prices?.d || d.d)?.at(-1);
  const late = day > (own ? L.holdings?.[d.code]?.d : L.date);
  if (!late && (lm ? lm <= App.lm : !App.newDate && Date.now() - App.readAt < 60000)) return;   // QB216-1：已經知道有新資料就不略過
  const f = await getJSON('data/latest.json', true).catch(() => null);
  if (!f && App.newDate) throw Object.assign(new Error('stale'), { stale: 2 });   // QB217-2
  if (f && newKey(f) !== App.key) {
    App.newDate = f.date;
    renderStatus();
    if (nav === App.nav && App.slow && App.redraw !== nav && !App.typed && !$('#q').value && Date.now() - App.reAt > 600000 && reloadKeep(Date.now())) await new Promise(() => {});
    throw Object.assign(new Error('stale'), { stale: 2 });
  }
  if (late || lm > App.at && !(lm <= App.lmNow) && !(lm > t('date'))) throw Object.assign(new Error('stale'), { stale: 1 });
}
// 重新載入時帶著各頁的捲動位置（scrollAt），返回上一頁仍在原處；at = 自動重新載入的時間。存不進去就不自動載入
// 第 182 輪 B1（R1080）：分頁轉到背景或離開時也存（瀏覽器會丟掉背景分頁，回來就是重新載入），並帶自選的欄位組；關掉分頁就沒有了
function reloadKeep(at) {
  if (at) App.reAt = at;                                                 // 離開時還會再存一次，不能存回舊的時間
  try { reloadSave(); } catch (e) { if (at) return false; }
  location.reload();
  return true;
}
const reloadSave = () => sessionStorage.setItem('tw.re', JSON.stringify([App.reAt, scrollAt, App.watchCols]));
function reloadBack() {
  let r = null;
  try { r = JSON.parse(sessionStorage.getItem('tw.re')); if (r) sessionStorage.setItem('tw.re', JSON.stringify([r[0], {}])); } catch (e) { /* 讀不到當作沒有 */ }
  App.reAt = r?.[0] || 0;
  Object.assign(scrollAt, r?.[1]);
  if (['flow', 'perf', 'chip', 'fund', 'hold'].includes(r?.[2])) App.watchCols = r[2];
  if (!r) return;
  const H = document.documentElement.style, on = ['wheel', 'touchstart', 'pointerdown', 'keydown'], off = () => { H.overflowAnchor = ''; on.forEach(t => removeEventListener(t, off, true)); };
  H.overflowAnchor = 'none'; on.forEach(t => addEventListener(t, off, { capture: true, passive: true }));   // QA182-2：上方較慢的內容出現時不要跟著往下移，不然每重新載入一次就偏一點
}
// 第 202 輪 A202-2（R1180）：stock.js 等程式檔沒下載到，只重畫這一頁沒有用，要重新整理。各檔互用函式，錯誤訊息不一定，所以看 4 個檔的主函式在不在（QA202-1）
const failHTML = e => e?.stale ? staleHTML(e) : ['renderStock', 'renderTools', 'renderHelp', 'renderCompare'].some(k => !window[k]) ? `<div class="empty" role="alert">網頁程式沒有載完，請檢查網路${App.typed ? '；重新整理會清掉還沒存的輸入' : ''}　<button type="button" class="chip" data-reload>重新整理</button></div>` : `<div class="empty" role="alert">${e?.net ? '連線失敗，請檢查網路' : e?.miss ? '資料暫時讀不到，可能正在更新' : '載入失敗：' + esc(e?.message)}　<button type="button" class="chip" data-retry>重新載入</button></div>`;
const staleHTML = e => `<div class="empty" role="alert">${e.stale === 2 ? `網站資料已更新（資料日 ${md(App.newDate)}），重新整理後才看得到${App.typed ? '；還沒存的輸入會清掉' : ''}　<button type="button" class="chip" data-reload>重新整理</button>`
  : `網站資料正在更新，先不顯示，避免新舊數字混在一起${atHome() ? '。如果沒有在匯出，請執行 python3 -m twstock export' : ''}　<button type="button" class="chip" data-retry>重新載入</button>`}</div>`;
// F109-10（R522）：圖表程式庫還沒載完時先顯示文字與表格，載完再畫；id = index.html 的 script
function libGo(id) {                                                     // 第 224 輪 B223-1：已經知道會畫圖時先開始下載
  const s = $('#' + id);
  if (s?.dataset.src) { s.dataset.nav = App.nav; s.src = s.dataset.src; delete s.dataset.src; }
}
function libWait(id, sel, draw) {
  const box = $(sel); let s = $('#' + id);
  if (!box) return;
  if ((s.dataset.bad || s.dataset.ran) && +s.dataset.nav !== App.nav) {  // QA158-2：上次沒載成，換頁後再試一次（失敗的 script 不能重用，換新的）
    const x = document.createElement('script'); x.id = id; x.dataset.src = s.getAttribute('src'); x.integrity = s.integrity; x.crossOrigin = 'anonymous';   // 第 251 輪 A251-2（R1348）：重試也要核對內容
    x.onload = () => { x.dataset.ran = 1; }; x.onerror = () => { x.dataset.bad = 1; }; s.replaceWith(x); s = x;
  }
  const bad = () => { box.innerHTML = '<div class="empty">圖表元件載入失敗，請檢查網路' + (sel === '#bubble' ? '；也可以按上面的「清單」看數字' : '') + (App.typed ? '；重新整理會清掉還沒存的輸入' : '') + '　<button type="button" class="chip" data-reload>重新整理</button></div>'; };
  if (s.dataset.bad || s.dataset.ran) return bad();                      // QA109-1：載完了卻沒有這個程式庫（內容不完整，或被換成網頁）也算失敗
  libGo(id);    // 第 158 輪 H158-4（R940）：第一次要畫圖時才下載（第 180 輪起線圖程式庫也是）
  const t = setTimeout(() => { box.innerHTML = '<div class="empty">圖表載入中…</div>'; }, 200);
  s.addEventListener('load', () => { clearTimeout(t); if (!box.isConnected) return; const k = { libLC: 'LightweightCharts', libPlotly: 'Plotly' }[id]; if (k && !window[k]) return bad(); box.innerHTML = ''; draw(); });   // QA225-6：載完了卻沒有程式庫，比較頁會一直重畫
  s.addEventListener('error', () => { clearTimeout(t); bad(); });
}
async function loadStock(code, dir = 'stocks') {     // 第 15 輪 F15-2：ETF 個股頁讀 data/etfp/
  if (App.stockCache[code]) return App.stockCache[code];
  const x = await getJSON(`data/${dir}/${code}.json`), t = Date.parse(App.latest.date);
  // 第 130 輪 F130-1、F130-2（R630、R631）：分割、面額變更前的股利在這裡換成目前的單位，只換一次；o = 原金額（同時讀同一檔會拿到同一份，有 o 就不再換）。e.sp = 已換算的變更
  (x.dv || []).forEach(r => { const n = (x.dvy?.k || []).reduce((a, k) => r.d < k[0] ? a * k[1] : a, 1), u = v => Math.round(v / n * 1e6 + 1e-3) / 1e6;
    if (n !== 1 && r.o == null) { r.o = r.c ?? r.a; if (r.c != null) r.c = u(r.c); if (r.a != null) r.a = u(r.a); } });
  (x.ev || []).forEach(e => { e.sp = e.t === '面' || e.t === '調' && e.r / e.p < 0.7; });
  // R633：殖利率的註記，條件同選股頁的 dyk（export.py dy_mark）
  const y = (x.ev || []).filter(e => e.t !== '息' && t - Date.parse(e.d) <= 365 * 864e5);
  x.dyk = y.some(e => Math.abs(e.r - e.p) >= 0.1 * e.p) ? '股本變動' : y.some(e => e.k === 's' || e.k === 'sc') ? '含配股' : undefined;
  return App.stockCache[code] = x;
}
// 第 114 輪 F114-1（R543）：其他分頁也會改自選。watchRaw = 這個分頁上次讀到或存好的內容；瀏覽器裡的已經不同時以瀏覽器裡的為準，再套上這個分頁還沒存的加入與移除
let watchRaw = localStore('watch', null);
function watchArr(raw) { try { const a = JSON.parse(raw); return Array.isArray(a) ? a : null; } catch (e) { return null; } }   // QA114-2：壞掉的內容當作讀不到
function syncWatch() {
  const raw = localStore('watch', null), now = App.watch, list = watchArr(raw);
  if (!list || raw === watchRaw) return;
  const was = watchArr(watchRaw) || [];
  App.watch = new Set([...list.filter(c => now.has(c) || !was.includes(c)), ...[...now].filter(c => !was.includes(c))]);
  watchRaw = raw;
}
// 「復原」只還原最後按「✕」的那一檔：其他加入、移除、順序都照現在的名單（QA114-1：同一個分頁之後的改動也是）；已經加回就不再顯示
function undoWatch() {
  if (!App.watchUndo) return;
  const c = App.holdUndo[0], U = [...App.watch];
  U.splice(App.watchUndo.indexOf(c), 0, c);
  App.watchUndo = App.watch.has(c) ? null : U;
  if (!App.watchUndo) App.undoPrev?.();
}
// 第 210 輪 A210-2（R1216）：連續按「✕」時，前面幾檔依序留在 App.undoMore（[holdUndo, watchUndo]）；復原一檔後換成前一檔
App.undoPrev = () => {
  const p = App.undoMore?.pop();
  if (p) { [App.holdUndo, App.watchUndo] = p; undoWatch(); }
};
function saveWatch() { syncWatch(); undoWatch(); const v = JSON.stringify([...App.watch]); localStore('watch', null, v); watchRaw = localStore('watch', watchRaw); App.noStore = watchRaw !== v; const e = globalThis.document?.getElementById?.('wSave'); if (e) e.textContent = e.textContent.replace(/^.*?(不會同步|會消失)/, App.saveTxt()); }
App.saveTxt = () => App.noStore ? '這個瀏覽器無法儲存（可能是私密視窗或封鎖網站資料），重新整理後會消失' : '存在這個瀏覽器裡，換裝置不會同步';   // 第 205 輪 B205-2（R1195）；排序不重畫這一頁，存檔時直接更新（QA205-1）
// R544：其他分頁改了自選或持股。編輯、輸入中不重畫，只更新沒動過的持股輸入框；按「完成」或之後點一下再重畫
function watchChanged() {
  syncWatch(); undoWatch(); App.starShow(); starShow();
  App.watchLate = true;
  if (App.watchEdit) { const H = holdLoad(), t = document.createElement('div');
    document.querySelectorAll('#view .h-in').forEach(el => { const k = el.dataset.hq ? 'q' : 'c', c = el.dataset['h' + k];
      t.innerHTML = holdIn({ c, h: H[c], x: {} }, k);
      if (el.value === el.defaultValue && !el.matches('[aria-invalid="true"]')) el.value = el.defaultValue = t.firstChild.value; }); }
  watchDraw();
}
function watchDraw() {
  if (!App.watchLate || App.watchEdit || document.activeElement?.matches('#view input') || document.activeElement?.matches('#view textarea') || $('#view [aria-invalid="true"]') || App.bak) return;   // App.bak：貼上的文字還沒匯入
  App.watchLate = false;
  const page = location.hash.split('/')[1] || 'today';
  const op = $('.h-cap details')?.open;                                 // QA114-5：說明維持展開
  if (page === 'watch') { renderWatch(); if (op && $('.h-cap details')) $('.h-cap details').open = true; } else if (page === 'today' && App.todayTab === 'ov') renderToday('ov');
}
// 個股頁頭的自選鈕
function starShow() {
  const b = $('#starBtn'), on = App.watch.has(location.hash.split('/')[2]);
  if (b) { b.classList.toggle('on', on); b.textContent = on ? '★ 已加入自選' : '☆ 加入自選'; }
  if ($('#sHold')) $('#sHold').innerHTML = holdHead(location.hash.split('/')[2]);
  const c = location.hash.split('/')[2], g = $('#view .tl-go'), L = App.latest;
  if (g) g.href = `#/tools/${holdLoad()[c] && (L.stocks[c] || L.etfs?.rows[c]) ? 'ac' : 'dt'}?c=${c}`;   // 第 174 輪 U173-C3（R1035）：有持股而且有行情，「試算」到帶入持股的平均成本
}
// 第 174 輪 U173-C6（R1037）：移除後在同一頁加回時放回原位。now = 現在的名單（可能被其他分頁改過），was = 移除前的名單；接在原本前面最近、現在還在的那一檔後面，前面都不在就放在後面那一檔之前，其他檔的順序不動
function starBack(now, was, c) {
  const i = was.indexOf(c), on = x => now.includes(x), a = was.slice(0, i).reverse().find(on), b = was.slice(i + 1).find(on);
  const k = a ? now.indexOf(a) + 1 : b ? now.indexOf(b) : now.length;
  return [...now.slice(0, k), c, ...now.slice(k)];
}
// F114-2（R546）：按 ★ 移除有持股的股票先問（寫在 el 後面），按「移除」才執行 go；其他情況直接執行
function starAsk(c, el, go) {
  const had = App.watch.has(c);
  $('.star-ask')?.remove();
  syncWatch();
  if (App.watch.has(c) !== had) return watchChanged();                  // QA114-7：其他分頁已經改成使用者要的樣子，只更新畫面，不再切換回去
  const h = App.watch.has(c) && holdLoad()[c], L = App.latest;
  if (!h) return go();
  el.insertAdjacentHTML('afterend', `<div class="flow-note star-ask" role="alert">要從自選移除${esc((L.stocks[c] || L.etfs?.rows[c] || L.gone?.[c])?.n || c)}嗎？會一起刪除持股 ${fmt(h[0])} 股與平均成本。　<button class="chip" data-ok>移除</button> <button class="chip">取消</button></div>`);
  $('.star-ask').addEventListener('click', e => {
    e.stopPropagation();                                                // 搜尋清單不關
    if (!e.target.closest('button')) return;
    if (!App.touch) el.closest?.('.search')?.querySelector('input').focus({ preventScroll: true });   // 第 146 輪 F145-13：搜尋清單的回到搜尋框（觸控不聚焦，會跳出鍵盤）
    el.querySelector('#starBtn')?.focus({ preventScroll: true });       // QA114-6：焦點回到 ★
    $('.star-ask').remove();
    document.addEventListener('click', x => { if (x.detail > 1) { x.preventDefault(); x.stopPropagation(); } }, { capture: true, once: true });   // QA114-3：連按兩下時，第二下不點到移上來的內容
    // 第 309 輪 A309-1（R1453）：網頁翻譯會把按鈕的字包進 <font>，要往上找按鈕
    if (e.target.closest('[data-ok]') && App.watch.has(c)) { go(); holdLoad(); }
    if (e.target.closest('[data-ok]') && !App.watch.has(c)) holdSwap(c);   // 第 146 輪 F145-4（R776）
  });
}
function setGroup(g) { App.group = g; localStore('group', null, g); }

function segHTML(id, options, active) {
  return `<div class="seg" id="${id}">` + options.map(([v, label]) =>
    `<button data-v="${v}" class="${v === active ? 'on' : ''}">${label}</button>`).join('') + '</div>';
}
function onSeg(id, fn) {
  $('#' + id).addEventListener('click', e => {
    const b = e.target.closest('button');
    if (b) fn(b.dataset.v);
  });
}
function groupSeg() { return segHTML('grpSeg', [['industry', '類股'], ['chain', '產業鏈'], ['concept', '概念股']], App.group); }

// ─── 路由 ───────────────────────────────────────────────
const TO_CARD = { nx: 'nx-box', ir: 'ir-box', al: 'al-box:not(.ir-box):not(.nx-box):not(.mn-box)', mn: 'mn-box' };
const routes = {
  // 第 214 輪 A214-1（R1235）：#/today/ov/nx、ir、al、mn = 總覽並展開、捲到即將除權息、法說會、處置／注意股、重大訊息卡（網址已由 route 換回 #/today/ov）
  today: (t, to) => { if (!Object.keys(TO_CARD).includes(to)) return renderToday(t); App[to + 'Open'] = true; renderToday(t); requestAnimationFrame(() => $('#view .' + TO_CARD[to])?.closest('.card').scrollIntoView()); },
  bubble: renderBubble,
  rank: arg => arg && arg.startsWith('screen') ? renderScreen(arg.slice(6)) : arg === 'hl' ? renderHl() : renderRank(arg),   // 第 8 輪：#/rank/screen 條件選股；第 21 輪：#/rank/hl 新訊號
  // 第 117 輪 F114-7（R555）：#/watch/ev、#/watch/nx = 自選頁並捲到事件卡、即將除權息卡（網址已由 route 換回 #/watch，返回與重新整理不再捲）
  watch: to => { if (to === 'dv') App.watchCols = 'hold'; renderWatch(); if (to) requestAnimationFrame(() => $(to === 'nx' ? ($('#view .w-nx') ? '#view .w-nx' : '#view .w-ir') : to === 'dv' ? '#view .w-dv' : '#view .w-ev')?.scrollIntoView()); },   // 第 151 輪：dv = 近一年股利卡
  // 第 120 輪 F119-5（R573）：#/etf/代號/股票代號 = 持股頁並捲到那一檔（讀到檔案後 renderHoldings 把網址換回 #/etf/代號，返回與重新整理不再捲）
  etf: (code, hit) => code === 'active' ? renderActive() : code && code[0] !== '?' ? renderHoldings(code, hit, hit) : renderEtf(code),   // 第 7 輪：#/etf/active 彙總排行
  stock: (code, sub) => window.renderStock(code, sub),   // 第 25 輪 D25-08：#/stock/代號/分頁
  tools: arg => window.renderTools(arg),                 // 第 34 輪：試算工具 #/tools/dt|cp|pl（tools.js）
  help: (arg, back) => window.renderHelp(arg, back),                   // 第 45 輪：名詞說明 #/help、#/help/代號（help.js）
  compare: (arg, sub) => window.renderCompare(arg, sub),   // 第 48 輪：報酬率比較 #/compare/代號,代號/區間（compare.js）
};

// 第 28 輪 D28-03：瀏覽器「返回／前進」回到看過的頁面時還原捲動位置；點連結進新頁才回到頂端。
// 每一筆瀏覽紀錄在 history.state.k 有自己的鍵（新紀錄的 state 是 null），捲動時記下位置
const scrollAt = {};
let scrollKey = null;
// 第 121 輪 F119-7（R578）：上一檔／下一檔的那一列 = 離開清單頁時畫面上的順序。n = 頁名或族群名，c = 代號；null = 這一頁沒有清單，或還沒畫好
function listNow() {
  const S = App.latest.stocks, W = [...App.watch], n = document.title.split('｜')[0];
  const z = App.page === 'watch' ? [...$('#view').querySelectorAll('tr.h-0')].map(r => r.dataset.code || r.dataset.etf) : [], hd = z[0] && !z.includes(location.hash.split('/')[2]);   // 第 174 輪（R1033）：持股表藏起沒填的列時只走畫面上的；從下方卡片點到沒填的那幾檔照舊走全部自選
  const A = hd ? W.filter(c => !z.includes(c)) : W;
  if (App.page === 'watch') return { n: hd ? '持股' : n, c: A.filter(c => S[c]).concat(A.filter(c => !S[c] && App.latest.etfs?.rows[c])) };   // 股票在前、ETF 在後，沒有最新行情的不算
  if (App.slow || App.page !== 'rank' && App.page !== 'bubble') return null;
  return { n: $('#gSub')?.dataset.n || $('#gTitle, #blBox tr.on b')?.textContent || n, c: [...$('#view').querySelectorAll('tr[data-code]:not(.hl-sub)')].filter(r => r.offsetParent).map(r => r.dataset.code) };
}
const cardKey = h => h.id === 'bandT' ? '河流圖' : h.textContent;
async function route(fresh) {
  // 第 291 輪 A291-2（R1435）：連結最後多了標點（貼在句子裡）就去掉；右括號不去，有子類別名稱以「)」結尾
  const hx = location.hash.replace(/([，。、；：！？」』,.;]|%E3%80%8[12DF]|%EF%BC%(8C|9[ABF]|81))+$/i, '');
  if (hx !== location.hash) history.replaceState(history.state, '', hx);
  const share = location.hash.match(/^#\/watch\?add=([^&#]*)/);   // 第 32 輪 F32-2：分享連結先記下代號、網址換回 #/watch（重新整理不會再問）
  if (share) { App.watchAdd = share[1].split(','); history.replaceState(history.state, '', '#/watch'); }
  const tl = location.hash.match(/^#\/tools(?:\/([^?]*))?(\?.*)?$/);   // 第 34 輪：#/tools、#/tools?c=、不認得的分頁補成 #/tools/dt（保留 ?c=）
  if (tl && !['dt', 'ac', 'cp', 'pl', 'dv'].includes(tl[1])) history.replaceState(history.state, '', '#/tools/dt' + (tl[2] || ''));
  const cd = location.hash.match(/^#\/(stock|etf)\/(\d[\da-z]*)([^/]*)(.*)$/i);   // 第 180 輪 U180-A4：代號小寫，或連結後面多了標點、?x=1，整理成正確的網址
  if (cd && (cd[3] || cd[2] !== cd[2].toUpperCase())) history.replaceState(history.state, '', `#/${cd[1]}/${cd[2].toUpperCase()}${cd[4]}`);
  if (/^#\/rank\/.*%2b/i.test(location.hash)) history.replaceState(history.state, '', location.hash.replace(/%2b/gi, '+'));   // 第 186 輪 U186-B3（R1105）：轉貼時「+」被編碼
  if (/^#\/rank\/(?!screen|hl)[^?]*%3f|^#\/etf\/%3f|^#\/rank\/(?!screen|hl).*%26/i.test(location.hash)) history.replaceState(history.state, '', location.hash.replace(/%3f/gi, '?').replace(/%3d/gi, '=').replace(/%26/g, '&'));   // QA192-4：排行網址的篩選被整段編碼
  if (/^#\/rank\/screen%3f/i.test(location.hash)) try { history.replaceState(history.state, '', decodeURIComponent(location.hash)); } catch (e) { /* 解不開就照舊 */ }   // 第 242 輪 R1323：選股連結整段被編碼
  const [, page = 'today', arg, sub] = location.hash.split('/');
  const k = fresh === true ? null : history.state?.k;
  // 第 117 輪 F114-8（R556）、第 121 輪（R578）：從自選、選股、排行、新訊號、族群進來的個股頁才有上一檔／下一檔（stock.js）。每筆瀏覽紀錄各自記住（scrollAt['w' + 鍵]），返回、前進時不變；同一檔換到別的分頁也保留
  const w = App.wOn = page !== 'stock' ? null : k ? scrollAt['w' + k] : App.wOn && (App.wStep || App.stockCode === arg) ? App.wOn : App.slow && App.wOn || listNow(), nk = k || Date.now() + Math.random();
  scrollAt['w' + nk] = w; if (w && !k) history.replaceState({ k: nk }, '');   // 第 146 輪 F145-17（R781）：還在讀取就去別頁，返回時也要有那一列；App.slow = 前一檔還沒畫好，畫面上仍是那張清單
  App.gHit = App.page === 'stock' ? App.gCode : App.page === page ? App.gHit : null; App.gCode = arg;   // 第 121 輪（R577）：從個股頁到泡泡圖時標示那一檔；QA121-1：用網址的代號（沒讀到檔案的也算），原頁重畫（換色調、重新載入）時留著
  App.page = page;
  scrollKey = null;                                                     // 換頁中（內容長度改變）的捲動不記
  App.nav++;                                                            // F109-1
  if (App.rows && App.rowD !== twParts(App.now()).date) { App.rowD = twParts(App.now()).date; App.rows = null; }   // 第 230 輪：選股列記著「幾天後」，換日就重算
  for (const c in App.latest?.nx) if (App.latest.nx[c][0] < twParts(App.now()).date) delete App.latest.nx[c];   // 第 156 輪 F156-3（R906）：過了除權息日（台灣日期）的預告，各頁都不再寫「即將」
  if (App.screen === null) App.screen = undefined;                      // F109-3（R521）：選股資料上次沒讀到，換頁再讀
  if (page === 'bubble' && arg && App.bubFrom?.(!k)) { /* 第 207 輪 B207-1：網址帶分組與族群 */ } else
  if ((page === 'watch' || page === 'bubble') && arg) history.replaceState(history.state, '', '#/' + page);   // D28-08：這兩頁沒有子頁
  if (page === 'today' && sub != null) history.replaceState(history.state, '', '#/today/' + arg);   // 第 214 輪 R1235
  App.watchLate = false;
  if (page !== 'watch') App.dr = App.bak = App.watchShare = App.watchAdd = App.watchUndo = App.watchEdit = null;   // 離開自選頁：清掉復原、結束編輯
  // 第 27 輪 D27-10：瀏覽器分頁標題帶頁面名稱（個股頁由 renderStock 換成「名稱 代號」）
  let at = arg; try { at = decodeURIComponent(arg || ''); } catch (e) { }
  document.title = ({ today: '今日', bubble: '泡泡圖', rank: { hl: '新訊號', screen: '選股' }[String(arg).split('?')[0]] || '排行',
    etf: arg === 'active' ? '主動 ETF 彙總' : arg && arg[0] !== '?' ? at + ' 持股' : 'ETF', watch: '自選', tools: '工具', help: '名詞說明', compare: '報酬率比較' }[page] || (page === 'stock' ? at : '今日')) + '｜台股資金流';
  document.querySelectorAll('[data-tab]').forEach(a => a.classList.toggle('on', a.dataset.tab === page));
  const view = $('#view');
  if (window.Plotly && $('#bubble')) Plotly.purge('bubble');
  window.disposeStockCharts?.();
  disposeFuturesChart();
  clearTimeout(App.slow);
  App.slow = setTimeout(() => { view.innerHTML = '<div class="loading" role="status">載入中…</div>'; }, 200);   // F109-2（R519）：200 毫秒內畫好就不顯示
  try {
    await (routes[page] || renderToday)(page === 'etf' && k && !arg && App.redraw !== App.nav ? '?' : arg, page === 'help' ? scrollAt[k] != null : sub);   // 第 242 輪 R1322：返回、重新整理到沒有參數的 ETF 列表 = 全部用預設，不沿用後來選的（QA242-1：同一頁重畫不算，篩選字打到一半才不會被清掉）；R1324：名詞說明返回時不再捲到名詞
    if (page === 'stock') App.seen?.(arg);                              // 第 122 輪（R583）：畫好才記
  } catch (e) {
    console.error(e);
    view.innerHTML = failHTML(e);
  }
  App.slow = clearTimeout(App.slow);                                    // undefined = 沒有在換頁
  window.scrollTo(0, k && scrollAt[k] || 0);
  const wc = App.wCard; App.wCard = App.wKeep = null;
  if (wc && wc[1] === arg && $('#view .pt-stick')) {                    // 第 226 輪 B226-2（R1260）：從固定的分頁列按「›」換檔，停在同名的卡片；沒有同名的停在分頁列下方
    const pt = $('#view .pt-stick'), e = [...document.querySelectorAll('#view .sec-h h2')].find(h => cardKey(h) === wc[0])?.closest('.card');
    pt.style.position = 'static'; const y = (e || pt).getBoundingClientRect().top + window.scrollY - $('.top').offsetHeight - (e ? pt.offsetHeight + 8 : 0); pt.style.position = '';
    window.scrollTo(0, y); App.wKeep = [wc[0], window.scrollY];          // QA226-1：這一檔沒有那張卡、或頁面較短捲不到時，沒有再捲動就照舊找原本那張
  }
  scrollKey = nk;
  App.wStep = null;
  if (App.hop !== App.nav && history.state?.k !== scrollKey) history.replaceState({ k: scrollKey }, '');   // 不帶網址：保留各頁補正後的網址
}
// QA28-01：同一頁切換分頁、期間、條件時會用 replaceState(null, …) 改網址，順便清掉這筆紀錄的鍵。
// 捲動時記位置並把鍵補回；點擊（離開這頁之前）也補一次，涵蓋「切換後沒捲動就點進個股」。不帶網址，保留切換後的網址
function saveScroll() {
  if (!scrollKey) return;
  scrollAt[scrollKey] = window.scrollY;
  if (history.state?.k !== scrollKey) history.replaceState({ k: scrollKey }, '');
}

// 第 27 輪 D27-01：25 列以上的表格不再關在固定高度的捲動框裡（整頁捲動，不會被畫面底部或底部選單擋住）。
// .tbl-wrap 要保留橫向捲動，CSS sticky 只能貼在框內，所以捲動時把表頭位移到頂欄下方（--th-y，最多到表格最後兩列）
function stickHeads() {
  const top = Math.max($('.top').getBoundingClientRect().bottom, $('#view .pt-stick')?.getBoundingClientRect().bottom ?? 0);   // 第 30 輪 D30-01
  // 第 165 輪 A163-1（R960）：族群清單展開成分股時，外層欄名停在展開區上緣，展開區內改固定成分股自己的欄名（--th-x，不限 25 列）
  const p = document.querySelector('#view .bl-x .panel-list'), x = p?.closest('tr').getBoundingClientRect(), pr = p?.getBoundingClientRect(), ph = p?.querySelector('thead')?.offsetHeight || 0;
  [...document.querySelectorAll('#view .tbl-wrap:not(.panel-list)')].filter(w => w.querySelector('tbody tr:nth-child(25)'))
    .map(w => [w, w.getBoundingClientRect(), w.querySelector('thead')?.offsetHeight || 0])
    .forEach(([w, r, h]) => w.style.setProperty('--th-y', Math.max(0, Math.min(top - r.top, r.height - 2 * h, x && top < x.bottom - h ? x.top - r.top - h : Infinity)) + 'px'));
  p?.style.setProperty('--th-x', Math.max(0, Math.min(top - pr.top, pr.height - 2 * ph)) + 'px');
}

// 第 108 輪 F104-9（R516）、第 209 輪 B209-2（R1214，全站）：表格右邊還有欄位時加 .more（手機把右緣淡出）；捲到底就拿掉
function moreRight() {
  document.querySelectorAll('#view .tbl-wrap:not(.panel-list)').forEach(w => w.classList.toggle('more', w.scrollWidth - w.clientWidth - w.scrollLeft > 1));
}

// ─── 搜尋 ───────────────────────────────────────────────
function setupSearch() {
  const input = $('#q'), list = $('#qList');
  let hits = [], active = -1;
  // 第 104 輪 F104-1（R503）：比對前統一寫法——全形轉半形、小寫、臺＝台、去空白與結尾 .TW／.TWO；ETF 與重大訊息的篩選框共用
  // 第 305 輪 A305-1（R1448）：名稱的 * 與 - 也不比對，「矽力-KY」「世芯KY」找得到「矽力*-KY」「世芯-KY」
  const norm = App.norm = s => s.normalize('NFKC').toLowerCase().replace(/臺/g, '台').replace(/[\s*-]+|\.two?\s*$/g, ''), nm = s => norm(s.n);
  // 第 198 輪 B198-1（R1164）：公司全名（latest.fn）包含輸入的字，依成交額；去掉「股份有限公司」、控股簡寫的規則同匯出。比較頁共用
  App.fnPick = q => { const L = App.latest, w = q.replace(/(股份)?有限公司|\(股\)公司/, '').replace('金融控股', '金控').replace('投資控股', '投控');
    return w[1] ? Object.entries(L.fn || {}).filter(([c, n]) => L.stocks[c] && norm(n).includes(w)).map(([c]) => [c, L.stocks[c]]).sort((a, b) => (b[1].tv ?? 0) - (a[1].tv ?? 0)) : []; };
  // 第 122 輪 F119-8（R581）：[名詞代號或工具網址, 同義詞, 工具名稱]；接在名稱符合的名詞後面，合計仍是 3 筆
  const SYN = [['hl', '法人連買、投信連買'], ['exd', '配息、股票股利、配股'], ['dy', '配息率'], ['basis', '台指期'], ['near', '台指期'], ['ixr', '加權指數'], ['eps', '每股盈餘'], ['rev', '月營收'], ['cchg', '減資'],
    ['#/tools/dt', '交易成本、手續費、證交稅、零股、升降單位', '交易成本'], ['#/tools/pl', '股票質借、質押', '股票質借'], ['#/tools/cp', '複利', '複利'], ['#/tools/ac', '平均成本', '平均成本'], ['#/tools/dv', '補充保費', '除權息']];
  // 第 133 輪 F130-6（R664、R665）：[網址, 名稱, 其他說法, ETF 類型]；打兩個字以上才找，排在所有結果的最後面，最多 3 筆
  // 第 140 輪 F139-6（R712）：新的都接在最後，原有結果不變；第 5 項 = ETF 列表的排序
  const PAGES = [['#/rank/screen', '選股', '條件選股、篩選'], ['#/watch', '自選', '自選股、持股'], ['#/bubble', '泡泡圖', '資金流'], ['#/compare', '報酬率比較', ''], ['#/etf', 'ETF 列表', ''], ['#/etf', '債券 ETF', '', 'b'],
    ['#/rank/n+', '法人買超排行', ''], ['#/rank/f+', '外資買超排行', ''], ['#/rank/t+', '投信買超排行', ''], ['#/rank/p+', '漲幅排行', '漲最多'], ['#/rank/p-', '跌幅排行', '跌最多'], ['#/rank/tv', '成交額排行', ''], ['#/rank/m+', '融資增加排行', ''],
    ['#/rank/screen?dvs=5&dv5=70&tv=0.5&xd=1&xn=1&xc=1&o=tv&ps=9', '每年配息、金額穩定', '穩定配息、連續配息、穩定股利'],
    ['#/etf', 'ETF 配息率排行', '', 'all', 'dvr'],
    ['#/rank/n-', '法人賣超排行', ''], ['#/rank/f-', '外資賣超排行', ''], ['#/rank/t-', '投信賣超排行', ''], ['#/rank/fs', '外資連買排行', ''], ['#/rank/m-', '融資減少排行', ''],
    ['#/rank/pe', '本益比最低排行', ''], ['#/rank/dv', '近期除息排行', ''], ['#/today/ov', '即將除權息', '即將除息、領息、除息日、除權日'],
    // 第 144 輪 F142-6（R749）：沒有持股的 ETF 不會出現，名稱寫明主動 ETF
    ['#/etf/active', '主動 ETF 彙總', 'etf持股、etf成分股、持股重疊、etf重疊'],
    ['#/today/ov', '近期法說會', '法人說明會、業績說明會、業績發表會、投資論壇'], ['#/help/chip', '籌碼名詞說明', '千張大戶']];   // 第 143 輪 F142-5（R741）
  // 第 146 輪 F145-16（R778）：其餘的排行直接用排行的名稱；都接在最後，原有結果不變
  const RS = { nh: '股價新高', to: '周轉率', dtr: '當沖率', ry: '月營收年增', dy: '高殖利率、高股息', lp: '借券餘額' };
  PAGES.push(...(typeof RANKS === 'undefined' ? [] : RANKS).filter(r => !PAGES.some(p => p[0] === '#/rank/' + r[0])).map(r => ['#/rank/' + r[0], r[1] + '排行', RS[r[0]] || '']), ['#/rank/screen?rh=1&tv=0.5&xd=1&xn=1&xc=1&o=tv', '營收創新高的股票', ''], ['#/watch', '備份、匯入', '備份匯入、匯出'], ['#/watch/dv', '持股的近一年股利', '領息']);
  // 第 152 輪 A148-6（R850）：一般說法 → 站內已有的內容；都接在最後，原有結果不變。第 6 項 = 族群的分組，只比對說法的開頭（打「衛星」「科技」時族群本來就會列）
  SYN.push(['mdd', '風險'], ['margin', '放空、做空'], ['eps', '財報、季報'], ['#/tools/cp', '定期定額', '複利']);
  PAGES.push(['#/etf', '槓桿／反向 ETF', '槓桿、反向', 'lr'], ['#/bubble', '太空衛星科技', '低軌衛星', , , 'chain']);
  // 第 221 輪 B220-3（R1246）：站上自己寫出來的詞與一般說法；都接在最後
  SYN.push(['cchg', '面額變更、股票分割'], ['alert', '預收款券、分盤交易'], ['bias', '乖離率'], ['#/tools/ac', '攤平', '平均成本']);
  SYN.push(['mstop', '停止融資、停止融券'], ['dt', '暫停先賣後買'], ['alert', '變更交易方法、全額交割']);   // 第 302 輪 A302-2（R1447）：個股頁標籤的原文
  SYN.push(['pm', '折價'], ['issuer', '收益平準金']);                         // 第 307 輪 A307-2（R1451）
  PAGES.push(['#/rank/screen?sr=20&ma=1&tv=0.5', '軋空觀察', '']);
  // 第 204 輪 B204-1（R1187）：第 8 項 = 產業鏈的區段；這一批要打完整個說法才列，打到一半時原有結果不變
  [['營建、建商', '建材營造', 'industry'], ['新藥', '製藥', 'chain'], ['水冷、液冷', '散熱', 'concept'], ['mlcc', '被動元件', 'concept'], ['矽智財', '半導體', 'chain', 'IP設計/IC設計代工服務'], ['筆電', '電腦週邊', 'chain', '筆記型電腦'], ['壽險', '金融保險', 'industry'], ['網通', '通信網路', 'industry'], ['電線電纜', '電器電纜', 'industry'], ['自行車', '運動休閒', 'industry'],
    ['航空', '交通運輸及航運', 'chain', '海陸空大眾運輸'], ['半導體設備', '半導體', 'chain', '生產製程及檢測設備'], ['abf、abf載板', '印刷電路板', 'chain', '硬板、軟板、IC載板製造'], ['光學鏡頭', '電腦週邊', 'chain', '光學鏡片、鏡頭']]
    .forEach(([k, n, gk, seg]) => PAGES.push(['#/bubble', n, k, , , gk, , seg ?? '']));
  // 第 155 輪 E154-6（R896、R897）：第 7 項 = ETF 列表的篩選字
  SYN.push(['units', '規模']);
  SYN.push(['inst', '自營商'], ['quad', '漲潮、輪動、觀望、退潮']);   // 第 206 輪 B206-3（R1198）
  PAGES.push(['#/etf', '主動式 ETF', '主動式', 'act'], ['#/etf', '高股息 ETF', '高息etf', 'all', , , '高股息'], ['#/etf', 'ETF 配息次數排行', '每月配息、每季配息、月配息、季配息、月配etf、月配型etf、每月配息etf', 'all', 'dvk']);   // 第 193 輪 A193-5（R1137）
  // 第 214 輪 A214-2、A214-3（R1236、R1237）：名單與換個說法；都接在最後，原有結果不變
  SYN.push(['kd', '黃金交叉、死亡交叉'], ['margin', '融資餘額、融券餘額']);
  SYN.push(['#/tools/dt', '損益兩平、試算', '交易成本'], ['#/tools/ac', '賣掉、賣一部分', '平均成本']);   // 第 247 輪 A247-3（R1342）
  PAGES.push(['#/today/ov', '處置股、注意股名單', ''], ['#/today/ov', '重大訊息清單', '重訊'], ['#/rank/screen?lm=1', '收在漲停價的股票', '漲停股'], ['#/rank/screen?lm=-1', '收在跌停價的股票', '跌停股'], ['#/rank/screen?nl=20', '創 20 日新低的股票', '新低、創新低'], ['#/today/fut', '今日期貨', '夜盤'], ['#/rank/screen?rvn=1', '這次收到營收的股票', '營收公布、公布營收'], ['#/rank/screen?et=1', '單季 EPS 轉盈的股票', '轉虧為盈、由虧轉盈、虧轉盈、開始賺錢']);
  // 第 289 輪 A289-2、A289-4（R1427、R1429）
  SYN.push(['bias', 'ma20、ma60']);
  PAGES.push(['#/today/ov', '加權指數、櫃買指數與走勢圖', '大盤走勢、大盤指數、台股指數']);
  const TO = { 即將除權息: 'nx', 近期法說會: 'ir', '處置股、注意股名單': 'al', 重大訊息清單: 'mn' };
  // 第 122 輪 F119-9（R583～R585）：最近看過 8 檔，只存在這個瀏覽器。每次都重讀，不留在變數裡：多個分頁不會互相蓋掉，清除後也不會寫回；壞掉的內容當作沒有
  const row = c => { const L = App.latest; return /^\d/.test(c) && (L?.stocks[c] || L?.etfs?.rows[c] || L?.gone?.[c]); };
  const seen = () => { try { return [...new Set(JSON.parse(localStore('seen', '[]')))].map(c => [c, row(c)]).filter(h => h[1]).slice(0, 8); } catch (e) { return []; } };
  App.seen = c => { if (row(c)) localStore('seen', null, JSON.stringify([c, ...seen().map(h => h[0]).filter(x => x !== c)].slice(0, 8))); };
  App.recent = () => seen().map(h => h[0]);                              // 第 179 輪 U179-B2（R1068）：比較頁的「最近看過」
  const show = () => { hits = seen(); active = -1; draw(); };           // 搜尋框空白時的清單；沒有看過的就不顯示
  const hide = App.qHide = () => { list.hidden = true; active = -1; };   // 收起後，按 Enter 不進入看不到的那一列
  const go = (c, s) => {   // F104-3（R505）：c 是代號，或族群、名詞的網址；族群的做法同個股頁的族群標籤（F42-3）
    if (s?.to && location.hash === c) history.replaceState(history.state, '', c + '/' + s.to);   // QA214-1：已在總覽時不多一筆上一頁
    if (s?.to) c += '/' + s.to;                                         // 第 214 輪 R1235：今日總覽的某一張卡
    if (s?.ek) { localStore('etfKind', null, s.ek); localStore('etfMkt', null, 'all'); App.etfQ = ''; if (localStore('etfSort', 'tv') === 'dvq') localStore('etfSort', null, 'tv'); }   // 第 133 輪：清掉其他篩選，才看得到這一類的全部
    if (s?.eq) App.etfQ = s.eq;
    if (s?.so) { localStore('etfSort', null, s.so); App.etfCols = 'flow'; }
    list.hidden = true; input.value = ''; input.blur(); hits = []; active = -1;
    if (s?.gk) { setGroup(s.gk); localStore('focus', null, s.f || s.n); Object.assign(App, { blOpen: s.gn || s.n, blAll: false, blJump: 1 }); }
    if (c[0] === '#' && location.hash === c) route(/^#\/(etf|help|today\/ov$)/.test(c));                   // 已在同一頁：網址不變，直接重畫；第 242 輪：ETF、名詞重新搜尋不算返回；第 290 輪：總覽也回到最上面
    else location.hash = c[0] === '#' ? c : '#/stock/' + c;
  };
  const draw = () => {
    const t = input.value.trim();   // 第 85 輪 F82-4
    list.innerHTML = (input.value || !hits.length ? '' : '<div class="qrec"><span>最近看過</span><button type="button" class="chip" data-clr>清除</button></div>') + hits.map(([c, s], i) => c[0] !== '#' ?
      `<a href="#/stock/${c}" class="${i === active ? 'on' : ''}"><span class="code">${c}</span><span class="qn"${s.fw ? ' style="white-space:normal"' : ''}>${esc(s.n)}</span><span class="muted small ind" style="margin-left:auto">${esc(s.i ?? 'ETF')}</span>` +
      (s.d ? `<span class="px muted small">最後成交 ${s.d}</span></a>` :   // 第 99 輪 F82-10：沒有最新行情（不加自選星號）
      `<span class="px num ${cls(s.p)}">${pfmt(s.c)}${s.p == null ? '' : ' ' + sgn(s.p) + '%'}</span>` +
      `<span class="qstar${App.watch.has(c) ? ' on' : ''}" role="button" data-w="${c}" title="${App.watch.has(c) ? '從自選移除' : '加入自選'}">${App.watch.has(c) ? '★' : '☆'}</span></a>`) :   // D27-09
      `<a href="${c}" data-x="${i}" class="${i === active ? 'on' : ''}"><span class="code"></span><span class="qn"${s.f ? ' style="white-space:normal"' : ''}>${esc(s.n)}</span><span class="px muted small">${s.t}</span></a>`).join('') ||   // 第 104 輪 F104-3：族群、名詞
      (t && App.latest ? `<div class="qnone">找不到「${esc(t)}」，可輸入代號、名稱、族群或名詞的一部分；本站沒有留存資料的代號不在清單內</div>` : '');   // 第 25 輪 D25-11；第 99 輪不給清單外代號的連結（R490）
    list.hidden = !list.innerHTML;
  };
  App.starShow = () => { if (!list.hidden) draw(); };                    // 第 114 輪：其他分頁改了自選
  input.addEventListener('click', () => { if (!input.value && list.hidden) show(); });
  input.addEventListener('input', () => {
    const q = norm(input.value);
    if (!input.value && document.activeElement === input) return show();   // 刪到空白；按 Esc 清掉的（已離開搜尋框）不算
    if (!q || !App.latest) { hits = []; return draw(); }
    // 第 15 輪 F15-2：股票照舊在前（代號開頭 → 名稱包含），ETF（latest.json etfs.rows）同規則接在後面
    // 第 25 輪 D25-11：名稱開頭符合的排在名稱包含之前，兩組各依成交額由大到小
    // 第 206 輪 B206-1（R1196）：名稱和輸入完全相同的最前；槓桿、反向 ETF（代號 L、R 結尾）在同組的最後，「台灣50」先列 0050
    const rk = ([c, s]) => nm(s) === q ? 0 : /^\d+[LR]$/.test(c) ? 2 : 1, byTv = (a, b) => rk(a) - rk(b) || (b[1].tv ?? 0) - (a[1].tv ?? 0);
    const pick = all => { const rest = all.filter(([c]) => !c.toLowerCase().startsWith(q));   // 代號轉小寫：00981A
      return all.filter(([c]) => c.toLowerCase().startsWith(q)).concat(rest.filter(([, s]) => nm(s).startsWith(q)).sort(byTv), rest.filter(([, s]) => !nm(s).startsWith(q) && nm(s).includes(q)).sort(byTv)); };
    hits = pick(Object.entries(App.latest.stocks)).concat(pick(Object.entries(App.latest.etfs?.rows || {})), pick(Object.entries(App.latest.gone || {}))).filter(h => !h[1].e).slice(0, 12);   // 第 99 輪 F82-10
    const ws = input.value.replace(/[()（）]/g, ' ').replace(/\d{4,}([A-Z](?![A-Z\d]))?/i, ' $& ').trim().split(/\s+/).map(norm);                // 第 146 輪 F145-16：連在一起找不到時，每個詞都有的也算（元大 50 → 元大台灣50）；第 289 輪 A289-3（R1428）：「台積電(2330)」拆成名稱與代號
    if (!hits.length && (ws[1] || ws[0] && /[()（）]/.test(input.value))) hits = [App.latest.stocks, App.latest.etfs?.rows || {}].flatMap(o => Object.entries(o).filter(([c, s]) => ws.every(w => c.toLowerCase() === w || nm(s).includes(w))).sort(byTv)).slice(0, 12);
    // 第 104 輪 F104-3：後面接族群、名詞各最多 3 筆（只比對名稱；符合的位置越前、名稱越短越先）
    const like = all => all.filter(([, s]) => nm(s).includes(q)).sort(([, a], [, b]) => nm(a).indexOf(q) - nm(b).indexOf(q) || a.n.length - b.n.length), near = all => like(all).slice(0, 3);
    const GN = { industry: '類股', chain: '產業鏈', concept: '概念股' }, find = (gk, n) => App.latest.groups?.[gk]?.find(g => g.name === n);
    const tag = (gk, g) => GN[gk] + (g?.codes ? ` ${g.codes.filter(c => App.latest.stocks[c]).length} 檔` : '');   // 第 204 輪 B204-4（R1190）：同名的族群看得出差別
    const T = (typeof HELP === 'undefined' ? [] : HELP).flatMap(g => g[2].map(x => ['#/help/' + x[0], { n: x[1], t: '名詞說明' }]));
    hits = hits.concat(near(Object.keys(GN).flatMap(gk => (App.latest.groups?.[gk] || []).map(g => ['#/bubble', { n: g.name, gk, t: tag(gk, g) }]))),
      [...new Set([...near(T), ...SYN.filter(r => r[1].includes(q)).map(([u, , n]) => n ? [u, { n, t: '工具' }] : T.find(x => x[0] === '#/help/' + u)).filter(Boolean)])].slice(0, 3));
    hits = hits.concat(PAGES.filter(p => !p[5] || (p[7] == null ? p[2].startsWith(q) : p[2].split('、').includes(q) && find(p[5], p[1]))).filter(p => q[1] && (norm(p[1]).includes(q) || p[2].includes(q))).slice(0, 3).map(([u, n, , ek, so, gk, eq, seg]) => [u, { n, ek, so, eq, to: TO[n], t: '功能', ...gk && { gk, t: tag(gk, find(gk, n)) }, ...seg && { gn: n, f: subKey(n, seg), n: subPath(subKey(n, seg)), t: '子類別' }, ...seg != null && { al: 1 } }]));
    // 第 153 輪 A148-5（R867、R868）：產業鏈的區段與子類別，打兩個字以上才找，接在最後，最多 6 筆（同名最多 6 個）；只比對自己的名稱，列出時寫完整路徑
    if (q[1]) hits = hits.concat(like((App.latest.groups?.chain || []).flatMap(g => Object.entries(g.sub || {}).flatMap(([seg, m]) => [...new Set(['', ...Object.keys(m)])].map(b => ['#/bubble', { n: b || seg, gk: 'chain', gn: g.name, f: subKey(g.name, seg, b), t: '子類別' }])))).slice(0, 6).map(([u, s]) => [u, { ...s, n: subPath(s.f) }]));
    // 第 155 輪 E154-5、E154-6（R893、R896）：名稱寫另一種說法的 ETF、已經沒有行情的 ETF 接在最後，代號合計最多 12 檔；原有結果與順序不變
    const hi = s => s.replace(/高股息/g, '高息'), has = new Set(hits.map(h => h[0]));
    const old = Object.entries(App.latest.gone ?? {}).filter(h => h[1].e);
    const hy = /高股?息/.test(q) ? Object.entries(App.latest.etfs?.rows || {}).filter(([c, s]) => !has.has(c) && ws.every(w => hi(nm(s)).includes(hi(w)))).sort(byTv) : [];
    hits = hits.concat(hy.concat(pick(old)).slice(0, 12 - hits.filter(h => h[0][0] !== '#').length));
    { const F = App.fnPick(q), R = hits.filter(h => !h[1].al), one = F.filter(([c]) => norm(App.latest.fn[c]) === q && !hits.some(h => h[0] === c));
      hits = R.concat((R.length ? one : F.slice(0, 12)).map(([c, s]) => [c, { ...s, n: `${s.n}（${App.latest.fn[c]}）`, fw: 1 }]), hits.filter(h => h[1].al)); }   // QA204-1：第 204 輪的說法不影響全名比對，排在公司後面
      // 第 198 輪 B198-1（R1164）：都找不到才比對公司全名；和全名完全相同的，已有其他結果時接在後面（QA198-2）
    { const G = hits.filter(h => h[0] === '#/bubble' && !h[1].f && nm(h[1]) === q); if (G.length) hits = [...new Set([...G, ...hits])]; }   // 第 229 輪 A229-2（R1272）：名稱完全相同的族群排最前，不會被同名開頭的股票擠到看不見
    active = -1;                                                        // 第 39 輪：預設不選取；Enter 要先用方向鍵選到，或輸入完整代號
    draw();
  });
  input.addEventListener('keydown', e => {
    if (e.isComposing || e.keyCode === 229) return;                     // 第 39 輪：注音、倉頡選字中的 Enter 不送出
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (!input.value && list.hidden) show();
      const n = hits.length;
      if (n) active = e.key === 'ArrowDown' ? (active + 1) % n : (active <= 0 ? n : active) - 1;
      draw(); e.preventDefault();
      list.querySelector?.('a.on')?.scrollIntoView({ block: 'nearest' });   // 第 104 輪：清單變長，選到的列要看得到
    } else if (e.key === 'Enter') {                                   // 第 39 輪：選到候選，或輸入的就是某檔完整代號，才送出
      e.preventDefault();
      const q = norm(input.value), L = App.latest, all = Object.entries({ ...L?.stocks, ...L?.etfs?.rows, ...L?.gone }), same = all.filter(([, s]) => nm(s) === q);
      const h = hits[active] || all.filter(([c]) => c.toLowerCase() === q)[0] || (same.length === 1 && same[0]);   // 第 104 輪 F104-2（R504）：或名稱完全相同且只有一檔
      if (h) go(...h);
    }
    else if (e.key === 'Escape') { hide(); input.blur(); }
  });
  list.addEventListener('click', e => {
    const a = e.target.closest('a'), w = e.target.closest('[data-w]');
    if (w) {   // 第 27 輪 D27-09：☆ 直接加入／移除自選，不進個股頁、清單不關（stopPropagation：重畫後按鈕已不在 .search 裡）
      e.preventDefault(); e.stopPropagation();
      starAsk(w.dataset.w, a, () => {
        const c = w.dataset.w, W = [...App.watch], was = App.starWas;                         // 第 190 輪 A190-3（R1120）：加回時放回原位，同個股頁
        if (App.watch.delete(c)) App.starWas = { nav: App.nav, W: was?.W.includes(c) && was.nav === App.nav ? was.W : W };
        else if (was?.W.includes(c) && was.nav === App.nav) App.watch = new Set(starBack(W, was.W, c));
        else App.watch.add(c);
        saveWatch(); draw();
        if (location.hash.startsWith('#/watch')) renderWatch();
        const sb = $('#starBtn');   // QA27-01：正在看同一檔的個股頁時，頁首自選鈕跟著同步
        if (sb && location.hash.split('/')[2] === w.dataset.w) { const on = App.watch.has(w.dataset.w); sb.classList.toggle('on', on); sb.textContent = on ? '★ 已加入自選' : '☆ 加入自選'; }
        starShow();   // 第 115 輪：頁首持股那一行也同步
      });
    } else if (e.target.closest('[data-clr]')) { try { localStorage.removeItem('tw.seen'); } catch (err) { /* 忽略 */ } $('#cmpSeen')?.remove(); input.focus(); show();   // 第 122 輪（R585）
    } else if (a) {
      const s = hits[a.dataset?.x]?.[1];
      if (e.metaKey || e.ctrlKey || e.shiftKey) {                       // 第 146 輪 F145-15（R779）：開新分頁、新視窗交給瀏覽器；類型、排序、分組照 go 先存好，新分頁才看得到
        Object.entries({ ...s?.ek && { etfKind: s.ek, etfMkt: 'all' }, ...s?.so && { etfSort: s.so }, ...s?.gk && { group: s.gk, focus: s.f || s.n } }).forEach(([q, v]) => localStore(q, null, v));
        return;
      }
      e.preventDefault(); go(...(hits[a.dataset?.x] || [a.getAttribute('href').split('/')[2]])); }
  });
  document.addEventListener('click', e => { if (!e.target.closest('.search')) hide(); });
}

// ─── 今日 ───────────────────────────────────────────────
const QUADS = [
  ['漲潮', '流入變多或剛轉流入'], ['輪動', '流入但放緩'], ['觀望', '流出但放緩'], ['退潮', '流出變多或剛轉流出'],
];

function renderToday(t) {
  const L = App.latest, groups = L.groups[App.group];
  // 第 25 輪 D25-08：#/today/分頁。第 27 輪 D27-05：沒指定分頁（#/today）時開總覽，同一次瀏覽中切回才用上次的分頁；網址補成實際顯示的分頁
  const t0 = TODAY_TABS.some(x => x[0] === t) ? t : App.todayTab || 'ov';
  localStore('todayTab', null, App.todayTab = t0);
  if (t !== t0) history.replaceState(null, '', '#/today/' + t0);
  const span = localStore('span', '5');
  const key = span === '1' ? 'net_1d' : 'net_5d', d1 = dayOf(L.flow_date);   // 第 157 輪 G157-2、第 176 輪
  const counts = Object.fromEntries(QUADS.map(([q]) => [q, groups.filter(g => g.quadrant === q).length]));
  // 第 190 輪 B190-1（R1115）：可只看外資或投信（兩者常常相反，合計看不出來）；預設合計，只記在這次瀏覽
  const who = App.flowWho || 'n', whoN = { n: '三大法人合計', f: '外資', t: '投信' }[who];
  const sorted = groups.map(g => ({ name: g.name, v: who === 'n' ? g[key] : g.codes.reduce((t, c) => t + (L.stocks[c]?.[who + span] ?? 0), 0) })).sort((a, b) => b.v - a.v);
  const inflow = sorted.filter(g => g.v > 0);
  const outflow = sorted.filter(g => g.v < 0).reverse();
  const nFlow = App.flowAll ? sorted.length : 5, flowMore = inflow.length > 5 || outflow.length > 5;   // 第 13 輪 F13-5：預設各 5 個；第 194 輪 A194-5（R1144）：「顯示全部」真的列出全部
  const maxAbs = Math.max(1, ...sorted.map(g => Math.abs(g.v)));
  const stocks = Object.entries(L.stocks).filter(([, s]) => s.n1 != null);
  const topBuy = [...stocks].sort((a, b) => b[1].n1 - a[1].n1).slice(0, 10);
  const topSell = [...stocks].sort((a, b) => a[1].n1 - b[1].n1).slice(0, 10);

  // A3：有官方家數時頭條改用官方（含漲停、跌停）；沒有時沿用網站自算
  // 第 67 輪 F67-1（F50-1 延伸d）：「停 N」連到選股（今日收在漲停價／跌停價＋只看該市場）；0 檔不連
  const lmLink = (n, m, v) => n ? `<a href="#/rank/screen?lm=${v}&mk=${m === 'TWSE' ? 1 : 2}" style="color:var(--blue)" title="在選股看這些股票（本站依參考價推算，和官方家數偶爾差 1 檔，官方不含存託憑證）">停 ${fmt(n)}</a>` : `停 ${fmt(n)}`;
  const mk = (m, label) => { const o = L.breadth?.[m]?.o, x = L.market[m];
    return `<div class="card stat">
      <div class="l">${label}成交額</div>
      <div class="v num">${fmt(x.turnover)}<span class="small muted"> 億</span></div>${L.breadth?.[m]?.vr == null ? '' : `
      <div class="s num">前 20 日平均的 <b>${fmt(L.breadth[m].vr, 2)} 倍</b></div>`}
      ${o ? `<div class="s num"><span class="nw">漲 <span class="up">${fmt(o.up)}</span>（${lmLink(o.ul, m, 1)}）</span>　<span class="nw">跌 <span class="dn">${fmt(o.dn)}</span>（${lmLink(o.dl, m, -1)}）</span>　<span class="nw">平 <span class="flat">${fmt(o.fl)}</span></span>　<span class="nw">未成交 ${fmt(o.nt)}</span></div>`
      : `<div class="s num">漲 <span class="up">${x.up}</span>　跌 <span class="dn">${x.down}</span>　平 <span class="flat">${x.flat}</span> 家</div>
      <div class="s">一般股票，不含 ETF${L.breadth ? '；官方家數尚未取得，顯示自算' : ''}</div>`}
    </div>`; };
  const bar = (g, color) => `<div class="bar-row" data-group="${esc(g.name)}">
      <span class="nm">${esc(g.name)}</span>
      <span class="bar-track"><span class="bar-fill" style="width:${Math.abs(g.v) / maxAbs * 100}%;background:${color}"></span></span>
      <span class="val num ${ycls(g.v)}">${yi(g.v)}</span></div>`;
  // 第 191 輪 B191-2（R1124）：外資和合計方向相反才多寫一行
  const rows = list => list.map(([c, s]) => `<tr data-code="${c}">
      <td class="nm"><b>${esc(s.n)}</b>${alertBadge(s)}<span>${c}</span></td>
      <td class="num ${cls(s.p)}${s.lm ? ' lm' : ''}">${pfmt(s.c)}</td>${pctCell(s)}
      <td class="num ${ycls(s.n1)}">${yi(s.n1)}${s.f1 * s.n1 < 0 && Math.abs(s.f1) >= 0.1 ? `<span class="sub2">外資 ${yi(s.f1)}</span>` : ''}</td></tr>`).join('');

  // 分頁：指數卡永遠顯示，其餘依分頁只輸出該頁的區塊（圖表不會畫在隱藏的容器裡）
  const tab = pageTab('todayTab', TODAY_TABS);
  const fut = `${futuresHTML(L.futures, L.date)}${oiHTML(L.futures_oi, L.forecast, L)}`;
  const body = {
    ov: `${tab === 'ov' ? watchToday(L, rows) : ''}${sumStrip(L)}<section class="sec grid g-stats g-mk">
      <div class="mk-pair"><div class="mk-cards">${mk('TWSE', '上市')}${mk('TPEx', '上櫃')}</div>
      ${L.breadth?.TWSE?.o || L.breadth?.TPEx?.o ? '<div class="muted small">家數為官方（股票）；成交額為網站自算，不含 ETF</div>' : ''}${dtLine(L)}${groupDay(L)}</div>
      ${breadthCard(L)}
    </section>

    <section class="sec">
      <div class="sec-h"><h2>資金象限</h2><span class="muted small">近 5 日法人買賣超，不是股價漲跌</span><span class="sp"></span>${groupSeg()}</div>
      <div class="quads">
        ${QUADS.map(([q, d]) => `<a class="quad q-${q}" href="#/bubble" data-q="${q}"><div class="t">${q}</div><div class="n num">${counts[q]}</div><div class="d">${d}</div></a>`).join('')}
      </div>
    </section>
    ${nxBoard(L)}
    ${irBoard(L)}
    ${alertBoard(L)}${newsBoard(L)}`,   // 第 53 輪 F53-6
    credit: `<section class="sec grid ${marginCard(L) && valCard(L) ? 'g2' : 'g-one'}">${marginCard(L)}${valCard(L)}</section>`,   // 信用交易、估值左右並排
    fut: fut.trim() || '<div class="empty">沒有期貨資料</div>',
  };
  body.flow = `<section class="sec grid ${L.insti_official ? 'g2' : 'g-one'}">${instiCard(L)}</section>
    <section class="sec grid g2">
      <div class="card">
        <div class="sec-h"><h2>錢流去哪</h2><span class="muted small">${span === '1' ? d1 : '近 5 日'}，估算，不含 ETF</span><span class="sp"></span>${segHTML('spanSeg', [['1', d1], ['5', '近 5 日']], span)}</div>
        <div style="margin-bottom:8px">${segHTML('whoSeg', [['n', '三大法人'], ['f', '外資'], ['t', '投信']], who)}</div>
        <div class="bars">${inflow.slice(0, nFlow).map(g => bar(g, 'var(--up)')).join('') || '<div class="empty">沒有淨流入的板塊</div>'}</div>
      </div>
      <div class="card">
        <div class="sec-h"><h2>錢從哪裡流出</h2><span class="muted small">${whoN}</span><span class="sp"></span>${flowMore ? `<button class="chip" id="flowMore">${App.flowAll ? '只顯示前 5' : '顯示全部'}</button>` : ''}</div>
        <div class="bars">${outflow.slice(0, nFlow).map(g => bar(g, 'var(--dn)')).join('') || '<div class="empty">沒有淨流出的板塊</div>'}</div>
      </div>
    </section>

    ${sxCard(L)}
    ${flowNote()}<section class="sec grid g2">
      <div class="card"><div class="sec-h"><h2>法人買超</h2><span class="muted small">${md(L.flow_date)}，億，估算，不含 ETF</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>收盤</th><th>漲跌</th><th>買賣超</th></tr></thead><tbody>${rows(topBuy)}</tbody></table></div></div>
      <div class="card"><div class="sec-h"><h2>法人賣超</h2><span class="muted small">${md(L.flow_date)}，億，估算，不含 ETF</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>收盤</th><th>漲跌</th><th>買賣超</th></tr></thead><tbody>${rows(topSell)}</tbody></table></div></div>
    </section>
    ${activeCard(L.active_rank)}`;

  $('#view').innerHTML = `
    <section class="sec grid g-stats">${indexCard(L.index?.TAIEX, '加權指數', tab === 'ov')}${indexCard(L.index?.TPEX, '櫃買指數', tab === 'ov')}</section>
    ${tab === 'ov' && App.ixOn ? '<section class="sec card" id="ixBox"></section>' : ''}
    ${pageTabsHTML('todayTabSeg', TODAY_TABS, tab)}
    ${body[tab]}`;

  $('#view .quads')?.addEventListener('click', e => { App.blQ = e.target.closest('[data-q]')?.dataset.q; });   // 第 30 輪 D30-06
  $('#gDay')?.addEventListener('click', e => { const n = e.target.closest('a')?.dataset.gn;   // 第 141 輪 F139-8：切到類股、展開這一類，再由連結跳 #/bubble（同個股頁的族群標籤）
    if (n) { setGroup('industry'); localStore('focus', null, n); Object.assign(App, { blOpen: n, blAll: false, blJump: 1 }); } });
  $('#view .w-hold')?.addEventListener('click', () => { App.watchCols = 'hold'; });   // 第 42 輪 F42-2：點持股一行直接看持股表
  onSeg('todayTabSeg', v => { localStore('todayTab', null, App.todayTab = v); history.replaceState(null, '', '#/today/' + v); disposeFuturesChart(); renderToday(); });
  if ($('#grpSeg')) onSeg('grpSeg', v => { setGroup(v); renderToday(); });
  if ($('#spanSeg')) onSeg('spanSeg', v => { localStore('span', null, v); renderToday(); });
  if ($('#whoSeg')) onSeg('whoSeg', v => { App.flowWho = v; renderToday(); });
  $('#flowMore')?.addEventListener('click', () => { App.flowAll = !App.flowAll; renderToday(); });
  $('#sxMore')?.addEventListener('click', () => { App.sxAll = !App.sxAll; renderToday(); });   // 第 51 輪 F51-3：類股指數表（狀態只存在 App，不寫 localStorage）
  $('#view').querySelectorAll('.sx th.sort, .sx tr[data-sx]').forEach(el => { el.tabIndex = 0; });   // 第 86 輪 D560：Tab 停在排序欄與各列；Enter／空白鍵同點一下
  $('#view .sx')?.addEventListener('keydown', e => { const t = e.target, a = t.dataset.k ? 'k' : 'sx';   // App.sxFoc：鍵盤觸發才記下，重畫後焦點放回同一欄／列
    if ((e.key === 'Enter' || e.key === ' ') && t.matches('th.sort, tr[data-sx]')) { e.preventDefault(); App.sxFoc = [a, t.dataset[a]]; t.click(); } else if ((e.key === 'Enter' || e.key === ' ') && t.id === 'sxMore') App.sxFoc = ['more']; });   // 第 87 輪 F87-4：「顯示全部」用原生按鈕的點擊，這裡只記下
  if (App.sxFoc) { const [a, v] = App.sxFoc; App.sxFoc = null; (a === 'more' ? $('#sxMore') : [...$('#view').querySelectorAll(`.sx [data-${a}]`)].find(el => el.dataset[a] === v))?.focus(); }
  $('#view').querySelectorAll('.sx th.sort').forEach(el => el.addEventListener('click', () => { const k = el.dataset.k, o = App.sxSort || { k: 'p', d: -1 };
    App.sxSort = { k, d: o.k === k ? -o.d : -1 }; renderToday(); }));
  $('#view .sx tbody')?.addEventListener('click', e => { const n = e.target.closest('tr[data-sx]')?.dataset.sx;   // 第 80 輪 F80-2：點類股展開／收合走勢
    if (n) { App.sxSel = App.sxSel === n ? null : n; renderToday(); } });
  sxDraw();
  $('#alMore')?.addEventListener('click', () => { App.alertAll = !App.alertAll; renderToday(); });
  $('#view details.nx-box')?.addEventListener('toggle', e => { App.nxOpen = e.target.open; });   // 第 110 輪 F109-4
  if ($('#nxSeg')) onSeg('nxSeg', v => { App.nxK = v; document.querySelectorAll('#nxSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); $('#nxL').innerHTML = nxList(L); });
  $('#view details.ir-box')?.addEventListener('toggle', e => { App.irOpen = e.target.open; });   // 第 143 輪 F142-4
  $('#view details.al-box:not(.nx-box):not(.ir-box)')?.addEventListener('toggle', e => { App.alOpen = e.target.open; });
  mnWire();                                                              // 第 53 輪 F53-6
  // 第 146 輪 F145-23（R773）：展開後很長的卡片，最下面也能收合；收合後標題留在畫面上
  $('#view').querySelectorAll('details.al-box').forEach(d => { d.insertAdjacentHTML('beforeend', '<button type="button" class="chip" data-fold style="margin-top:8px">收合</button>');
    d.lastElementChild.onclick = () => { d.open = false; d.parentNode.scrollIntoView({ block: 'nearest' }); d.firstElementChild.focus({ preventScroll: true }); }; });
  $('#view').addEventListener('click', onRowClick);
  if (tab === 'fut') { drawFutures(L.futures); drawOI(L.futures_oi); }
  $('#ixBtn')?.addEventListener('click', () => { App.ixOn = !App.ixOn; renderToday(); $('#ixBtn').focus(); });   // 第 154 輪 D154-7
  ixDraw();
}

// 第 141 輪 F139-8（R716、R717）：總覽「今天類股漲跌」，漲、跌最多各 3 個；數字同泡泡圖清單的類股（chg_1d、漲跌家數）
function groupDay(L) {
  const a = (L.groups.industry || []).filter(g => g.frames?.at(-1)).sort((x, y) => y.chg_1d - x.chg_1d);
  const late = L.flow_date < L.date, day = dayOf(L.flow_date).replace(/\d$/, '$& ');   // 第 157 輪 G157-2：族群只算到法人資料日
  const one = (t, r) => `<div class="card stat"><div class="l">${day}${t}最多的類股</div>${r.slice(0, 3).map(g => `<a class="s num" href="#/bubble" data-gn="${esc(g.name)}" style="display:flex;flex-wrap:wrap;justify-content:flex-end;column-gap:6px;padding:3px 0">
        <span style="color:var(--blue);margin-right:auto">${esc(g.name)}</span><b class="${cls(g.chg_1d)}">${sgn(g.chg_1d)}%</b><span style="min-width:84px;text-align:right">漲 ${g.frames.at(-1)[4]} 跌 ${g.frames.at(-1)[5]}</span></a>`).join('') || `<div class="s">${day}沒有${t}的類股</div>`}</div>`;
  return !a.length ? '' : `<div class="mk-cards" id="gDay">${one('漲', a.filter(g => g.chg_1d > 0))}${one('跌', a.filter(g => g.chg_1d < 0).reverse())}</div><div class="muted small">本站類股（含上櫃），成分股依市值加權；點了看成分股${late ? `。法人資料更新後才有 ${md(L.date)} 的類股漲跌` : ''}</div>`;
}

// 第 25 輪 D25-03：總覽最上方的大盤摘要。數字和口徑沿用各分頁的卡片（官方法人、期貨法人大台淨額、價差、股票融資），點了切到該分頁
function sumStrip(L) {
  const O = L.insti_official, P = L.insti_official_tpex, F = L.futures, k = (F?.d?.length ?? 0) - 1, sp = F?.sp?.[k];
  const X = L.futures_oi?.inv?.find(r => r.k === 'foreign'), M = L.margin || {}, dd = x => x && x !== L.date ? `（${md(x)}）` : '';
  const it = (tab, l, n, v, sub) => `<a class="sum-i" href="#/today/${tab}"><span class="l">${l}</span><b class="${cls(n)}">${v}</b><span class="s">${sub}</span></a>`;
  const ins = (x, m) => x && it('flow', `三大法人 ${m}${dd(x.date)}`, x.total, sgn(x.total, 1) + '億', `外資 ${sgn(x.foreign, 1)}億・官方，含 ETF`);
  const mg = (x, m) => x && it('credit', `融資 ${m}${dd(x.d)}`, x.m1, sgn(x.m1, 0) + ' 張', `${sgn(x.mp)}%・股票，不含 ETF${x.amt1 * x.m1 < 0 && Math.abs(x.amt1) >= 1 ? `；官方金額 ${sgn(x.amt1, 1)}億（含 ETF）` : ''}`);
  const html = [ins(O, '上市'), ins(P, '上櫃'), X && it('fut', `外資台指期淨額${dd(L.futures_oi.date)}`, X.net, sgn(X.net, 0) + ' 口', `增減 ${sgn(X.chg, 0)}${(L.dates || []).some(d => d > L.futures_oi.prev && d < L.futures_oi.date) ? `（和 ${md(L.futures_oi.prev)} 比）` : ''}・大台`),
    sp != null && it('fut', `期現貨價差${dd(F.d[k])}`, sp, sgn(sp) + ' 點', sp > 0 ? '正價差' : sp < 0 ? '逆價差' : '平價'), mg(M.TWSE, '上市'), mg(M.TPEx, '上櫃')].filter(Boolean).join('');
  return html ? `<section class="sec sum">${html}</section>` : '';
}

// 首頁、個股頁的分頁（記住上次選的分頁；存的值不在清單裡就用第一個）
const TODAY_TABS = [['ov', '總覽'], ['flow', '法人資金'], ['credit', '信用估值'], ['fut', '期貨']];
function pageTab(key, tabs) {
  const v = localStore(key, tabs[0][0]);
  return tabs.some(t => t[0] === v) ? v : tabs[0][0];
}
function pageTabsHTML(id, tabs, active) { return `<div class="sec page-tabs">${segHTML(id, tabs, active)}</div>`; }

// ─── 台指期日 K（首頁） ─────────────────────────────────
let futChart = null, oiChart = null;
function disposeFuturesChart() { futChart?.remove(); oiChart?.remove(); futChart = oiChart = null; }

const md = d => d.slice(5).replace('-', '/');
const dayTick = (t, type) => { const [y, m, d] = t.split('-').map(Number); return type === 0 ? String(y) : type === 1 ? `${m}月` : `${m}/${d}`; };   // 走勢圖時間軸的日期（年、月、月/日）

// 法人資料比行情晚公布時的提示；兩者同日回傳空字串
function flowNote() {
  const L = App.latest;
  return L.flow_date === L.date ? ''
    : `<div class="flow-note">法人資料尚未更新：收盤、漲跌為 ${md(L.date)}，法人欄位為 ${md(L.flow_date)}</div>`;
}

// 第 51 輪 F51-3：證交所上市類股指數表（latest.json sx；沒有 sx 時回傳空字串）。排序 App.sxSort = {k: p／r5／r20, d: -1 由高到低、1 由低到高}，
// null 不論方向排最後，同值依官方列順序；App.sxAll = 全部。
// 第 111 輪 F109-5（R526）：收合時頭尾各 5 列（只取有數字的；有數字的不到 11 個就照舊列前 10）
function sxCard(L) {
  const S = L.sx;
  if (!S) return '';
  const o = App.sxSort || { k: 'p', d: -1 }, K = { p: 3, r5: 4, r20: 5 }[o.k], pv = v => v == null ? '--' : sgn(v) + '%';
  const all = S.r.map((r, i) => [r, i]).sort((a, b) => { const x = a[0][K], y = b[0][K];
    return (x == null || y == null ? (x == null) - (y == null) : (x - y) * o.d) || a[1] - b[1]; });
  const val = all.filter(([r]) => r[K] != null), cut = !App.sxAll && val.length > 10, [hi, lo] = o.d < 0 ? ['最高', '最低'] : ['最低', '最高'];
  const list = cut ? [...val.slice(0, 5), ...val.slice(-5)] : all.slice(0, App.sxAll ? S.r.length : 10);
  const gap = `<tr class="bl-x sx-gap" style="cursor:auto"><td colspan="5" class="muted small" style="padding:6px;text-align:center">以上${hi} 5 個，以下${lo} 5 個，中間另有 ${S.r.length - 10} 個</td></tr>`;
  const th = (k, t) => `<th class="sort" data-k="${k}">${t}${o.k === k ? (o.d < 0 ? ' ▼' : ' ▲') : ''}</th>`;
  const short = '證交所編製的上市類股價格指數，不含股息；和泡泡圖、錢流的本站自算類股不同';      // 短句用變數：test_iter13 數 noteHTML 字面呼叫
  const full = `證交所每天公布的上市類股價格指數：依成分股市值加權，只含上市股票，不含股息；收盤與漲跌點數為官方數字，漲跌 % = 漲跌點數 ÷ 前一日收盤。5 日、20 日 = 從往前第 5、20 個交易日${S.b5 && S.b20 ? `（${md(S.b5)}、${md(S.b20)}）` : ''}的收盤起算，和選股的 5 日、20 日報酬同一個起點；本站沒有那天的指數時寫「--」。「電子工業」「化學生技醫療」兩個合併類別、水泥窯製等綜合類別與大盤、主題指數不列入。泡泡圖、錢流的類股是本站依成分股自算，含上櫃股票，和這裡的數字不會相同。點「漲跌」「5 日」「20 日」可以換排序，再點一次反過來排。`;
  return `<section class="sec card sx"><div class="sec-h"><h2>類股指數</h2><span class="muted small">證交所，上市，${md(S.d)}${S.d < L.date ? '（尚未更新）' : ''}</span><span class="sp"></span>${S.r.length > 10 ? `<button class="chip" id="sxMore">${App.sxAll ? '收合' : '顯示全部'}</button>` : ''}</div>
    <div class="muted small">點一列看走勢，再點一次收起</div>
    <div class="tbl-wrap" style="container-type:inline-size"><table class="tbl"><thead><tr><th>類股</th><th>收盤</th>${th('p', '漲跌')}${th('r5', '5 日')}${th('r20', '20 日')}</tr></thead><tbody style="cursor:pointer">${list.map(([r], i) =>
      `<tr data-sx="${r[0]}"><td class="nm"><b>${r[0]}</b></td><td class="num ${cls(r[2])}">${fmt(r[1], 2)}</td><td class="num ${cls(r[3])}">${pv(r[3])}<span class="sub2">${sgn(r[2])}</span></td><td class="num ${cls(r[4])}">${pv(r[4])}</td><td class="num ${cls(r[5])}">${pv(r[5])}</td></tr>${App.sxSel === r[0] ? '<tr class="bl-x"><td colspan="5" style="cursor:auto"><div id="sxBox" style="position:sticky;left:0;width:100cqw"></div></td></tr>' : ''}${cut && i === 4 ? gap : ''}`).join('')}</tbody></table></div>
    <div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div></section>`;
}

// 第 80 輪 F80-2：類股走勢（展開在點的那一列下面）。資料 data/sx.json 點了才載入；起點、算法與期間同報酬率比較頁（compare.js cmpCalc，兩條線起點都是 0%），
// 圖表放在 stock.js 的 charts（換頁、重畫時釋放）。App.sxSel = 類股、App.sxK = 期間，不寫 localStorage
async function sxDraw() {
  disposeKCharts();
  const box = $('#sxBox'), n = App.sxSel;
  if (!box) return;
  box.innerHTML = '<div class="muted small">載入中…</div>';
  const H = App.sxH || (App.sxH = await getJSON('data/sx.json').catch(() => null)), v = H?.s[n];
  if (!box.isConnected) return;                                          // 載入時換了類股、分頁或頁面
  if (!window.renderCompare) { box.innerHTML = '<div class="empty">網頁程式沒有載完，請重新整理</div>'; return; }     // 第 292 輪 QA291-1（R1439）
  if (!H && App.err?.net) { box.innerHTML = failHTML(App.err); return; }
  if (!v || H.d[H.d.length - 1] !== App.latest.sx.d) { App.sxH = null; box.innerHTML = '<div class="empty">走勢資料還沒有這一天的類股指數，請重新整理或重新匯出資料</div>'; return; }
  const k = App.sxK || '60', X = cmpCalc(H, [{ c: n, d_: H.d, adj: v }], k), L = [X.rows[0].line, X.ix.line], T = L[0].length, sl = d => d.split('-').join('/');
  const gap = !X.late.length && v[H.d.indexOf(X.b)] == null;             // 起點那天沒有這個類股的指數：不拿前後日子補（同表格的「--」）
  box.innerHTML = `${segHTML('sxSeg', CMP_KEYS.slice(1), k)}${gap ? `<div class="empty">${sl(X.b)} 沒有這個類股的指數，請換一個期間</div>` : `<div class="kleg" id="sxL" style="margin-top:6px"></div><div id="sxC" class="chart-box" style="height:200px;cursor:crosshair"></div>
    <div class="muted small">${sl(X.b)} 收盤 = 0%${X.late.length ? '（本站從這天才有這個類股的指數）' : ''}；實線 = ${n}，虛線 = 加權指數，都不含股息</div>`}`;
  onSeg('sxSeg', x => { App.sxK = x; sxDraw(); });
  const LC = window.LightweightCharts;
  if (gap) return;
  const show = i => { $('#sxL').innerHTML = `<span><b>${sl(L[0][i][0])}</b></span><span><i class="cmp-dot" style="background:var(--cmp1)"></i>${n} <b>${L[0][i][2] ? '--' : pc(L[0][i][1]) + '%'}</b></span><span><i class="cmp-dot cmp-ix"></i>加權 <b>${pc(L[1][i][1])}%</b></span>`; };
  if (!LC) window.libWait?.('libLC', '#sxC', sxDraw);
  show(T - 1);
  if (!LC) return;
  const c = LC.createChart($('#sxC'), { autoSize: true, handleScroll: false, handleScale: false,
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 11, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: css('--border') } }, rightPriceScale: { borderVisible: false, entireTextOnly: true },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true, tickMarkFormatter: (t, type) => { const [y, m, d] = t.split('-').map(Number); return type === 0 ? String(y) : type === 1 ? `${m}月` : `${m}/${d}`; } },
    localization: { locale: 'zh-TW', timeFormatter: sl } });
  [[1, '--text2', 2, 1], [0, '--cmp1', 0, 2]].forEach(([j, color, st, w]) => c.addLineSeries({ color: css(color), lineStyle: st, lineWidth: w, priceFormat: { type: 'custom', minMove: 0.01, formatter: x => sgn(x) + '%' },
    priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }).setData(L[j].map(([d, x]) => ({ time: d, value: x }))));
  charts = [c];
  c.timeScale().fitContent();
  c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time !== undefined && i >= 0 && i < T ? i : T - 1); });
}

// 名稱旁的處置／注意小標記（latest.json 只放有效的警示）
const alertBadge = s =>
  (s.dsp ? `<i class="al al-d" title="${dspTxt(...s.dsp, s.dsp[1])}">處</i>` : '') +
  (s.ntc ? '<i class="al al-n" title="注意股（當日公布注意交易資訊）">注</i>' : '') +
  (s.xd ? `<i class="al al-r" title="${md(App.latest.date)} ${nxKind(s.xd[0])}，漲跌是和參考價比">${s.xd[0] === '增' ? '權' : s.xd[0]}</i>` : ''),   // 第 156 輪 F156-2：資料日當天除權息
  // 第 150 輪 C148-6（R826、R827）：s、e = 這一段的起訖；end = 這檔所有處置的最晚迄日（沒有最新行情時沒有）。下一交易日（nd，休市表）已超過迄日就是最後一天；後面還有一段就不寫
  dspTxt = (s, e, end) => App.dspSoon?.(s) ?? s > App.latest.date ? `即將處置（${md(s)} 起）` : App.dspOver?.(e) ? `處置已結束（至 ${md(e)}）` : `處置中（至 ${md(e)}${e === end && e < App.latest.nd ? '，最後一天' : ''}）`;

// ─── 加權／櫃買指數卡（首頁） ───────────────────────────
function spark(vals) {
  // 迷你走勢線：不需互動，以 SVG 折線畫在 100×34 的座標內
  if (!vals || vals.length < 2) return '';
  const lo = Math.min(...vals), hi = Math.max(...vals), n = vals.length;
  const pts = vals.map((v, i) => `${(i / (n - 1) * 100).toFixed(2)},${(hi > lo ? 2 + (hi - v) / (hi - lo) * 30 : 17).toFixed(2)}`).join(' ');
  return `<svg class="spark" viewBox="0 0 100 34" preserveAspectRatio="none" aria-hidden="true">
    <polyline points="${pts}" fill="none" stroke="var(--${vals.at(-1) >= vals[0] ? 'up' : 'dn'})" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
}

// 第 203 輪 B203-1（R1183）：資料日那一週已經結束（下一交易日在之後的週）、而且只有 2～4 個交易日 → [天數, '12/21～12/24（4 日）']；其他 → null。這種週的「近 5 日」會包含前一週
App.wkCut = d => {
  const L = App.latest, wk = s => { const t = new Date(s + 'T00:00:00Z'); return t - (t.getUTCDay() + 6) % 7 * 864e5; }, D = (L.dates || []).filter(x => wk(x) === wk(L.date)), n = D.length;
  return d === L.date && L.nd && wk(L.nd) > wk(L.date) && n > 1 && n < 5 && L.dates.length > n ? [n, `${md(D[0])}～${md(d)}（${n} 日）`] : null;
};
function indexCard(x, name, full = true) {   // full = false：省略迷你圖下方的區間漲跌（第 13 輪 F13-4，非總覽分頁）
  if (!x) return `<div class="card stat idx ix"><div class="l">${name}</div><div class="v num">--</div><div class="s">暫無資料</div></div>`;
  const stale = x.date < App.latest.date, W = App.wkCut?.(x.date), chg = (k, t) => `<div class="s">${t} <span class="${cls(x.s.at(-1) - x.s.at(-1 - k))}">${sgn((x.s.at(-1) / x.s.at(-1 - k) - 1) * 100)}%</span></div>`;
  return `<div class="card stat idx ix">
      <div class="l">${name}<span class="muted">　${md(x.date)}${stale ? '（尚未更新）' : ''}</span></div>
      <div class="v num ${cls(x.ch)}">${fmt(x.c, 2)}</div>
      <div class="s num ${cls(x.ch)}">${x.ch > 0 ? '▲' : x.ch < 0 ? '▼' : ''} ${fmt(Math.abs(x.ch ?? 0), 2)} (${sgn(x.p)}%)</div>
      ${full && x.big != null ? `<div class="s num" title="估算：台積電股數 ×（今天收盤 − 前一天收盤）÷ 前一天上市總市值 × 前一天指數">台積電約 <span class="${cls(Math.round(x.big))}">${sgn(x.big, 0)} 點</span>、其餘約 <span class="${cls(Math.round(x.ch - x.big))}">${sgn(x.ch - x.big, 0)} 點</span></div>` : ''}
      ${spark(x.s)}
      ${full && x.s.length >= 6 ? chg(5, '近 5 日') + (W ? chg(...W) : '') : ''}
      ${full && x.s.length >= 2 ? `<div class="s"><span class="${x.s.at(-1) >= x.s[0] ? 'up' : 'dn'}">自 ${md(x.from)} 起 ${sgn((x.s.at(-1) / x.s[0] - 1) * 100, 1)}%</span>${x.s.length < 60 ? `（${x.s.length} 個交易日）` : ''}</div>` : ''}
      ${full && name === '加權指數' ? `<button class="chip" id="ixBtn" style="margin-top:6px" aria-expanded="${!!App.ixOn}">${App.ixOn ? '收起走勢圖' : '看走勢圖'}</button>` : ''}
    </div>`;
}

// 第 154 輪 D154-7（R882～R884）：加權指數走勢圖（總覽，按「看走勢圖」展開）。收盤讀 data/ix.json（比較頁同一份，只有收盤、沒有開高低），均線用全部日期算好再取區間；圖表放在 stock.js 的 charts（重畫、換頁時釋放）
async function ixDraw() {
  const box = $('#ixBox');
  if (!box) return;
  box.innerHTML = '<div class="muted small">載入中…</div>';
  const X = App.cmpIx || (App.cmpIx = await getJSON('data/ix.json').catch(() => null));
  if (!box.isConnected) return;
  if (!X) { box.innerHTML = failHTML(App.err); return; }
  const k = App.ixK || '60', C = X.TAIEX, n = C.length, a = k === 'all' ? 0 : Math.max(0, n - k), T = X.d.slice(a), sl = d => d.split('-').join('/'), LC = window.LightweightCharts;
  const L = [['收盤', C, '--text', 2], ['MA20', calcMA(C, 20), '#EF9F27', 1], ['MA60', calcMA(C, 60), '#7F77DD', 1]].map(([t, v, c, w]) => [t, v.slice(a), c[0] === '#' ? c : css(c), w]);
  box.innerHTML = `<div class="sec-h"><h2>加權指數走勢</h2><span class="sp"></span>${segHTML('ixSeg', [['60', '60 日'], ['120', '120 日'], ['all', '全部']], k)}</div>
    <div class="kleg" id="ixL"></div><div id="ixC" class="chart-box" style="height:220px;cursor:crosshair"></div>
    <div class="muted small">每天的收盤，不含股息；本站從 ${sl(X.d[0])} 開始有資料${matchMedia('(min-width:721px)').matches ? '' : '。長按圖看當天數字'}</div>`;
  onSeg('ixSeg', v => { App.ixK = v; disposeKCharts(); ixDraw(); });
  const show = i => { const p = C[a + i - 1], d = p ? C[a + i] - p : null;
    $('#ixL').innerHTML = `<span><b>${sl(T[i])}</b></span>` + L.map(([t, v, c]) => `<span class="lg"><i style="background:${c}"></i>${t} <b>${fmt(v[i], 2)}</b></span>${t === '收盤' ? `<span class="${cls(d)}">${sgn(d)}${d == null ? '' : ` (${sgn(d / p * 100)}%)`}</span>` : ''}`).join(''); };
  show(T.length - 1);
  if (!LC) return window.libWait?.('libLC', '#ixC', () => { disposeKCharts(); ixDraw(); });
  const c = LC.createChart($('#ixC'), { autoSize: true, handleScroll: false, handleScale: false,
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 11, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: css('--border') } }, rightPriceScale: { borderVisible: false, entireTextOnly: true },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true, tickMarkFormatter: dayTick }, localization: { locale: 'zh-TW', timeFormatter: sl } });
  L.forEach(([, v, color, w]) => c.addLineSeries({ color, lineWidth: w, priceFormat: { type: 'custom', minMove: 0.01, formatter: x => fmt(x) }, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false })
    .setData(v.map((x, i) => x == null ? { time: T[i] } : { time: T[i], value: x })));
  charts = [c];
  c.timeScale().fitContent();
  c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time !== undefined && i >= 0 && i < T.length ? i : T.length - 1); });
}

// 第 13 輪 F13-3：說明收合。short = 可見的一行（防誤讀的句子放這裡）；full = 原本的完整說明（逐字保留，預設收合）
const noteHTML = (short, full) => `<details class="note"><summary>${short}<i>說明</i></summary><div>${full}</div></details>`;

// 迷你柱狀圖：正值紅（買超）、負值綠（賣超），零軸置中
function minibars(vals) {
  if (!vals?.length) return '';
  const m = Math.max(...vals.map(Math.abs)) || 1, w = 100 / vals.length;
  return `<svg class="spark" viewBox="0 0 100 34" preserveAspectRatio="none" aria-hidden="true">
    <line x1="0" x2="100" y1="17" y2="17" stroke="var(--border2)" stroke-width="1" vector-effect="non-scaling-stroke"/>` +
    vals.map((v, i) => { const h = Math.abs(v) / m * 16;
      return `<rect x="${(i * w + w * 0.15).toFixed(2)}" y="${(v >= 0 ? 17 - h : 17).toFixed(2)}" width="${(w * 0.7).toFixed(2)}" height="${h.toFixed(2)}" fill="var(--${v >= 0 ? 'up' : 'dn'})"/>`; }).join('') +
    '</svg>';
}

// 第 30 輪 D30-03：今日頁信用、寬度、估值卡的上市／上櫃數字改成「指標 × 市場」小表（數字與口徑不變，只改排版）
const mxTbl = (cols, rows) => `<table class="mx num"><thead><tr><th></th>${cols.map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>` +
  rows.filter(Boolean).map(([l, ...v]) => `<tr><th>${l}</th>${v.map(x => `<td>${x}</td>`).join('')}</tr>`).join('') + '</tbody></table>';
const s2 = t => `<div class="s2">${t}</div>`;
// 信用交易卡（B2＋A4）：頭條為股票口徑（不含 ETF）；官方含 ETF 只列融資金額；ETF 另計一行；官方融資、融券張數不顯示
function marginCard(L) {
  const M = L.margin;
  if (!M) return '';
  const T = M.TWSE, O = M.TPEx, d = [T?.d, O?.d].filter(Boolean).sort().at(-1);
  const wan = n => `<b title="${fmt(n)} 張">${fmt(n / 1e4, 1)}</b> 萬張`;
  const lots = n => `<span class="${cls(n)}">${sgn(n, 0)}</span>`;
  const c = f => [T, O].map(x => !x ? '--' : f(x));
  const col = (x, name) => name + (x && x.d < d ? `<span class="muted">（${md(x.d)}）</span>` : '');
  // 第 194 輪 A194-3（R1142）：近一年位置，寫法同估值卡
  const yr = y => !y ? '' : s2(y.p >= 100 ? '一年最高' : `一年位置 ${fmt(y.p, 1)}%`) + s2(`${fmt(y.lo, y.hi < 1000 ? 1 : 0)}～${fmt(y.hi, y.hi < 1000 ? 1 : 0)}`);
  const mr = x => x.mr == null ? '資料不足' : `<b>${fmt(x.mr, 1)}%</b>${s2(`前日 ${x.mr0 == null ? '--' : fmt(x.mr0, 1) + '%'}`)}${yr(x.yr?.mr)}`;
  const amt = x => `${fmt(x.amt, 1)} 億${s2(`<span class="${cls(x.amt1)}">${x.amt1 > 0 ? '▲' : x.amt1 < 0 ? '▼' : ''}${fmt(Math.abs(x.amt1), 1)} 億</span>`)}${yr(x.yr?.amt)}`;
  const E = T?.etf;
  // P22：依上市股票口徑 1 日變動較大的一邊，連到融資融券排行
  const X = T || O, rk = !X ? '' : Math.abs(X.sp ?? 0) >= Math.abs(X.mp ?? 0) ? (X.sp < 0 ? 's-' : 's+') : (X.mp < 0 ? 'm-' : 'm+');
  return `<div class="card stat idx margin">
      <div class="l">信用交易 ${md(d)}（股票，不含 ETF）${d < L.date ? '<span class="muted">（尚未更新）</span>' : ''}${rk ? `　<a class="muted small" href="#/rank/${rk}">看排行 →</a>` : ''}</div>
      ${mxTbl([col(T, '上市'), col(O, '上櫃')], [
        ['融資', ...c(x => `${wan(x.mb)}${s2(`${lots(x.m1)}（${sgn(x.mp)}%）`)}`)],
        ['融券', ...c(x => `${wan(x.sb)}${s2(lots(x.s1) + (x.sp == null ? '' : `（${sgn(x.sp)}%）`))}`)],
        ['券資比', ...c(x => `${fmt(x.sr, 2)}%`)],
        ['融資維持率' + s2('自算'), ...c(mr)],
        ['融資金額' + s2('官方，含 ETF'), ...c(amt)],
        sblLine(L)])}
      ${L.sbl ? '<div class="s">借券賣出含避險、套利，不等於看空；晚上 8 點半以後才更新</div>' : ''}
      ${E ? `<div class="s num">ETF 另計（不計入上方）：上市 ETF 融資 ${wan(E.mb)} ${lots(E.m1)}、融券 ${wan(E.sb)} ${lots(E.s1)}</div>` : ''}
      ${etfSblLine(L.sbl_etf)}
      ${T ? `${minibars(T.m20)}<div class="s">上市股票融資增減（張），近 ${T.m20.length} 日（${md(T.d20[0])}～${md(T.d20.at(-1))}）</div>` : ''}
      ${noteHTML('維持率為本站自算、非官方；140% 是經驗值，不是官方門檻', `<div>維持率 = Σ(融資張數 × 1,000 × 收盤) ÷ 官方融資金額，股票＋ETF，自算、非官方；涵蓋率不足 99% 時顯示「資料不足」</div>${X?.yr ? `
      <div>一年位置 = 近 ${X.yr.n} 個交易日（${X.yr.f.replaceAll('-', '/')} 起）中，小於或等於今天的天數比例；下面是這段期間的最低～最高。只是位置，不是買賣訊號。</div>` : ''}
      <div>參考（經驗值，非官方門檻）：大盤融資維持率跌到 140% 左右時，常伴隨融資斷頭賣壓。投資人整戶擔保維持率低於 130% 會被追繳，這是官方規定。斷頭 = 沒有補足差額，券商賣掉擔保的股票。</div>`)}
    </div>`;
}

// 第 11 輪 B14：借券賣出餘額（股票口徑，張）與融券的倍數；倍數用同一市場信用交易卡的融券合計
function sblLine(L) {   // 第 30 輪 D30-03：回傳信用交易小表的一列
  const B = L.sbl, M = L.margin;
  if (!B) return null;
  const wan = n => `<b title="${fmt(n)} 張">${fmt(n / 1e4, n >= 1e6 ? 0 : 1)}</b> 萬張`;
  const one = (x, m) => !x ? '--' : `${wan(x.lb)}` + s2(`<span class="${cls(x.l1)}">${sgn(x.l1, 0)}</span>` +
    (M?.[m]?.sb ? `<br>融券的 ${fmt(x.lb / M[m].sb, 0)} 倍` : '') + (x.d !== (M?.[m]?.d ?? x.d) ? `<span class="muted">（${md(x.d)}）</span>` : ''));
  return ['借券賣出餘額' + s2('<a class="muted" href="#/rank/l+">看排行 →</a>'), one(B.TWSE, 'TWSE'), one(B.TPEx, 'TPEx')];
}

// 第 12 輪 ETF-借券：ETF 借券賣出合計（上市、上櫃 ETF，張）；多為造市、套利與避險
function etfSblLine(B) {
  if (!B) return '';
  const wan = n => `<b title="${fmt(n)} 張">${fmt(n / 1e4, n >= 1e6 ? 0 : 1)}</b> 萬張`;
  const one = (x, name) => !x ? '' : `${name} ${wan(x.lb)} <span class="${cls(x.l1)}">${sgn(x.l1, 0)}</span>${x.d < App.latest?.date ? `<span class="muted">（${md(x.d)}）</span>` : ''}`;
  return `<div class="s num">ETF 借券賣出　${[one(B.TWSE, '上市'), one(B.TPEx, '上櫃')].filter(Boolean).join('　')}　<a class="muted small" href="#/etf">ETF 頁 →</a></div>
      <div class="note-dup">${noteHTML('ETF 借券賣出多為造市、套利與避險，不等於看空', 'ETF 借券賣出多為造市、套利與避險（例如價格高於淨值時借券賣出，申購後還券），不等於看空')}</div>`;
}

// 第 110 輪 F109-4（R523～R525）：總覽「即將除權息」＝全市場預告（latest.nx，口徑與文字同自選頁 watchNx）。依日期，同日股票在前、ETF 在後，各依代號；
// 今天（台灣日期）以前的不列（資料沒更新時）；都沒有就不輸出。App.nxK = all／s／e、App.nxOpen 只在這次瀏覽記住
function nxAll(L) {
  const R = L.etfs?.rows || {}, now = twParts(App.now()).date, k = c => L.nx[c][0] + (L.stocks[c] ? 0 : 1) + c;
  return Object.keys(L.nx || {}).filter(c => (L.stocks[c] || R[c]) && L.nx[c][0] >= now).sort((a, b) => k(a) < k(b) ? -1 : 1);
}
function nxRow(L, c) {
  const [, t, x] = L.nx[c], s = L.stocks[c], amt = x == null ? '金額待公告' : x > 0 ? `${s ? '現金股利' : '配息'} ${dfmt(x, 8)} 元` : '';
  return `<div class="al-row"><a href="#/stock/${c}"><b>${esc((s || L.etfs.rows[c]).n)}</b> <span class="muted small">${c}</span></a>${App.watch.has(c) ? '<span class="hi" role="img" aria-label="自選" title="自選">★</span>' : ''}` +
    `　<span class="nw">${nxKind(t)}</span>${amt && `　<span class="nw">${amt}</span>`}　<a class="small" href="#/tools/dv?c=${c}">試算 →</a></div>`;
}
function nxList(L) {
  const by = {};
  nxAll(L).filter(c => !App.nxK || App.nxK === 'all' || (App.nxK === 's') === !!L.stocks[c]).forEach(c => (by[L.nx[c][0]] ||= []).push(c));
  return Object.entries(by).map(([d, W]) => `<div class="al-grp"><h3>${md(d)}　<span class="muted small">${W.length} 檔</span></h3>${W.map(c => nxRow(L, c)).join('')}</div>`).join('');
}
function nxBoard(L) {
  const W = nxAll(L), n = f => W.filter(f).length, S = n(c => L.stocks[c]), d0 = W.length && L.nx[W[0]][0], d7 = new Date(Date.parse(L.date) + 7 * 864e5).toISOString().slice(0, 10);
  if (!S || S === W.length) App.nxK = 'all';                            // QA110-1：只剩一類時沒有切換，不留先前的篩選
  return !W.length ? '' : `<section class="sec card"><details class="al-box nx-box"${App.nxOpen ? ' open' : ''}>
      <summary class="sec-h"><h2>即將除權息</h2><span class="muted small">${md(d0)} ${n(c => L.nx[c][0] === d0)} 檔${d0 < d7 ? `　${md(d7)} 以前 ${n(c => L.nx[c][0] <= d7)} 檔` : ''}　共 ${W.length} 檔</span><span class="sp"></span><i></i></summary>
      ${S && S < W.length ? segHTML('nxSeg', [['all', '全部'], ['s', `股票 ${S}`], ['e', `ETF ${W.length - S}`]], App.nxK || 'all') : ''}
      <div class="w-nx" id="nxL">${nxList(L)}</div>
      <div class="muted small">除權息日當天才買入的沒有這次股利，要在前一個交易日收盤時持有。預告，以公司或發行人公告為準。來自證交所、櫃買中心的除權除息預告表，每檔只列資料日之後的下一次；ETF 多在除息前 2～3 週才公告，沒有列出的不代表不配息。除權的配股與現金增資條件見個股頁。</div>
    </details></section>`;
}

// 第 143 輪 F142-4（R736～R739）：近期法說會（latest.ir = {代號: [[日期, 發言日]]}）。過了當天（台灣日期）就不列，不等資料更新
const irUp = c => (App.latest?.ir?.[c] || []).filter(x => x[0] >= twParts(App.now()).date);
// 依日期；同一天自選在前，再依代號
function irRows(L, W) {
  const k = ([d, c]) => d + (App.watch.has(c) ? 0 : 1) + c;
  return W.flatMap(c => irUp(c).map(x => [x[0], c])).sort((a, b) => k(a) < k(b) ? -1 : 1).map(([d, c]) => `<div class="al-row"><a href="#/stock/${c}/mn"><span class="num">${md(d)}</span>　<b>${esc(L.stocks[c].n)}</b> <span class="muted small">${c}</span></a>` +
    `${App.watch.has(c) ? '<span class="hi" role="img" aria-label="自選" title="自選">★</span>' : ''}</div>`);
}
const irGap = L => L.irx?.length ? `${L.irx.map(md).join('、')} 的公告沒有收到舉辦日期，那幾天公告的場次可能沒有列出。` : '';
function irBoard(L) {
  const R = irRows(L, Object.keys(L.ir || {})), D = Object.keys(L.ir || {}).flatMap(c => irUp(c).map(x => x[0])).sort();
  return !R.length ? '' : `<section class="sec card"><details class="al-box ir-box"${App.irOpen ? ' open' : ''}>
      <summary class="sec-h"><h2>近期法說會</h2><span class="muted small">${md(D[0])} 已知 ${D.lastIndexOf(D[0]) + 1} 場　共 ${R.length} 場（到 ${md(L.mn.d)} 的公告）</span><span class="sp"></span><i></i></summary>
      ${R.join('')}
      <div class="muted small">重大訊息中的法人說明會、投資論壇、業績發表會等。日期照公司公告，跨多日的只列第一天。很多公司前一天才公告，下一交易日的場次通常還會增加不少；${md(L.mn.d)} 之後才新增、取消或改期的還看不出來，以原始公告為準。${irGap(L)}點股票看公告主旨。</div>
    </details></section>`;
}
// 自選頁的卡：放在「即將除權息」下面
function watchIr() {
  const L = App.latest, R = irRows(L, [...App.watch].filter(c => L.stocks[c]));
  return !R.length ? '' : `<div class="card w-ir" style="margin-top:12px"><div class="sec-h"><h2>近期法說會</h2><span class="muted small">到 ${md(L.mn.d)} 的公告，之後可能新增、取消或改期</span></div>${R.join('')}<div class="muted small">${irGap(L)}</div></div>`;
}

// 第 16 輪 F16-3：處置／注意清單（即將處置、處置中、今日注意）；注意預設 10 檔
function alertBoard(L) {
  const A = L.alerts;
  if (!A) return '';
  // 每檔兩行：名稱、代號、市場、處置期間；措施與原因一行（超出截斷，完整內容在提示與個股頁）
  const S = L.stocks, row = (c, span, r) => `<a class="al-row" href="#/stock/${c}" title="${esc(r)}">
      <div class="al-l"><b>${esc(S[c]?.n || c)}</b><span class="muted small">${c}・${S[c]?.m === 'TWSE' ? '上市' : '上櫃'}</span><span class="sp"></span>${span ? `<span class="small num">${span}</span>` : ''}</div>
      <div class="muted small al-why">${esc(r)}</div></a>`;   // 不用 .al-r（期貨「今天換月」已用）
  const end = x => S[x[0]] && x[2] < L.nd;                                // 第 150 輪 C148-6（R826）：最後一天，同 dspTxt
  const dsp = x => row(x[0], `${md(x[1])}～${md(x[2])}`, [end(x) && '最後一天', x[3], x[4]].filter(Boolean).join('｜'));
  const up = A.d.filter(x => x[1] > L.date), on = A.d.filter(x => x[1] <= L.date), nEnd = on.filter(end).length;
  const nShow = App.alertAll ? A.n.length : 10;
  // 第 194 輪 B194-1（R1141）：傍晚收集時注意股還沒公告，不寫成 0 檔；A194-1（R1143）：上市的處置公告隔天才收得到，指到「已達條件」
  const lt = A.late, lm = !lt ? '' : lt.m.length > 1 ? '尚未收到' : `${lt.m[0] === 'TWSE' ? '上市' : '上櫃'}尚未收到`, sm = t => `<div class="muted small">${t}</div>`;
  const hitT = !lt?.m.includes('TWSE') && (A.w || []).some(x => x[1] && S[x[0]]?.m === 'TWSE');
  const grp = (t, list, n = list.length) => `<div class="al-grp"><h3>${t}　<span class="muted small">${n} 檔</span></h3>${list.join('') || '<div class="muted small">無</div>'}</div>`;
  return `<section class="sec card"><details class="al-box"${App.alOpen ? ' open' : ''}>
      <summary class="sec-h"><h2>處置／注意股</h2><span class="muted small">${md(L.date)}　即將處置 ${up.length}（上市隔天才收到）　處置中 ${on.length}${nEnd ? `（${nEnd} 檔最後一天）` : ''}　接近處置（推算）${(A.w || []).length}　今日注意 ${lt?.m.length > 1 ? lm : A.n.length + (lt ? `（${lm}）` : '')}</span><span class="sp"></span><i></i></summary>
      ${A.n.length > 10 ? `<button class="chip" id="alMore">${App.alertAll ? '注意只顯示 10 檔' : '注意顯示全部'}</button>` : ''}
      ${grp('即將處置', up.map(dsp))}${sm('上市的處置公告隔天才收得到，這裡通常只有上櫃；上市請看下面「接近處置」的已達條件')}${grp('處置中', on.map(dsp))}${watchGrp(A.w, S)}${hitT ? sm('上市已達條件的，近期多半下一個交易日就開始處置') : ''}${lt ? sm(`${lt.n ? `${md(lt.d)} 之後的處置與注意公告沒有收到，這裡會少列` : `今日注意${lm}（通常晚上才公告）`}，接近處置${lt.m.length > 1 ? '' : `的${lm.slice(0, 2)}部分`}先算到 ${md(lt.d)}`) : ''}${lt?.m.length > 1 ? `<div class="al-grp"><h3>今日注意　<span class="muted small">${lm}</span></h3></div>` : grp('今日注意' + (lt ? `（${lm}）` : ''), A.n.slice(0, nShow).map(x => row(x[0], '', x[1])), A.n.length)}
      <div class="muted small">依證交所、櫃買中心公告；處置期間撮合間隔較長，買賣可能需預收款券。點股票看完整原因</div>
    </details></section>`;
}

// 第 17 輪 F17-2：接近處置（依注意款別推算）；已達條件逐檔一行，差一次只列名稱（提示是條件）
function watchGrp(W, S) {
  if (!W) return '';
  const hit = W.filter(x => x[1]), near = W.filter(x => !x[1]);
  const nm = c => esc(S[c]?.n || c), why = t => esc(t.replace('第一款', '第 1 款'));   // 第 30 輪 D30-07：款別寫法統一
  const mk = c => S[c]?.m === 'TWSE' ? '上市' : '上櫃', dp = c => S[c]?.dsp ? `・處置至 ${md(S[c].dsp[1])}` : '';   // 第 267 輪 R1382
  return `<div class="al-grp"><h3>接近處置（推算）　<span class="muted small">已達條件 ${hit.length} 檔、差一次 ${near.length} 檔</span></h3>
      ${hit.map(x => `<a class="al-row" href="#/stock/${x[0]}"><div class="al-l"><b>${nm(x[0])}</b><span class="muted small">${x[0]}・${mk(x[0])}${dp(x[0])}</span><span class="sp"></span><span class="small">已達條件</span></div>
        <div class="muted small al-why">${why(x[2])}</div></a>`).join('')}
      ${near.length ? `<div class="al-near small muted">差一次：</div>${near.map(x => `<a class="al-row" href="#/stock/${x[0]}"><div class="al-l"><b>${nm(x[0])}</b><span class="muted small">${x[0]}・${mk(x[0])}${dp(x[0])}</span><span class="sp"></span><span class="small">差 1 次</span></div>
        <div class="muted small al-why">目前 ${why(x[2])}</div></a>`).join('')}` : ''}
      ${W.length ? '' : '<div class="muted small">無</div>'}
      <div class="muted small">依注意款別推算（第 1 款連 3 日，或第 1～8 款連 5 日、10 日內 6 次、30 日內 12 次）；是否處置以官方公告為準。處置過的股票，次數從上一次處置公告後重新起算；寫「處置至」的是還在處置，再達條件常會再次處置、延後結束</div></div>`;
}

// 市場寬度卡（A3＋A8）：全部為網站自算（還原收盤、股票、不含 ETF）；官方家數在成交額卡
// 第 53 輪 F53-6：總覽最下方的重大訊息清單（最新一個交易日發言日；預設收合；只看自選、文字篩選只隱藏列，不重畫）
function newsBoard(L) {
  const M = L.mn;
  if (!M) return '';
  const cnt = m => M.n[m] ? fmt(M.n[m]) + ' 則' : '尚未收到', lb = { TWSE: '上市', TPEx: '上櫃' }, mks = ['TWSE', 'TPEx'].filter(m => M.f[m]);
  const row = ([c, mk, t, s, nm0]) => {
    const inner = `<div class="al-l"><b>${esc(L.stocks[c]?.n || nm0 || c)}</b><span class="muted small">${esc(c)}・${mk === 'TWSE' ? '上市' : '上櫃'}</span><span class="sp"></span><span class="small num">${t}</span></div><div class="muted small al-why mn-s" title="${esc(s)}">${esc(s)}</div>`;
    return L.stocks[c] ? `<a class="al-row mn-r" href="#/stock/${esc(c)}/mn" data-c="${esc(c)}">${inner}</a>` : `<div class="al-row mn-r" data-c="${esc(c)}">${inner}</div>`;
  };
  const from = new Set(mks.map(m => M.f[m])).size > 1 ? mks.map(m => `${lb[m]} ${M.f[m].replace(/-/g, '/')}`).join('、') : M.f[mks[0]].replace(/-/g, '/');
  const gaps = mks.map(m => [m, mnGap(M.x[m])]).filter(x => x[1]).map(([m, g]) => `；${lb[m]} ${g}`).join('');
  return `<section class="sec card"><details class="al-box mn-box"${App.mnOpen ? ' open' : ''}>
  <summary class="sec-h"><h2>重大訊息</h2><span class="muted small">發言日 ${md(M.d)}（當天公告官方隔天才提供）　上市 ${cnt('TWSE')}　上櫃 ${cnt('TPEx')}</span><span class="sp"></span><i></i></summary>
  <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:6px">${App.watch.size ? segHTML('mnSeg', [['all', '全部'], ['w', '只看自選']], App.mnW ? 'w' : 'all') : ''}<input id="mnQ" class="sel" type="search" placeholder="篩選代號、名稱或主旨" aria-label="篩選重大訊息" value="${esc(App.mnQ || '')}"></div>
  ${M.r.map(row).join('')}
  <div class="muted small" id="mnNone" style="display:none"></div>
  <div class="muted small" style="margin-top:6px">本站自 ${from} 起收錄${gaps}。官方每次只提供一天的資料；14 天內沒收到的日子，本站下次收集時會依日期補抓</div>
  <div class="muted small">依公開資訊觀測站每日重大訊息，只列主旨；內容以原文為準。點股票看近 30 天。原文請到<a href="https://mops.twse.com.tw/" target="_blank" rel="noopener noreferrer">公開資訊觀測站</a>以代號與發言日 ${md(M.d)} 查詢</div>
</details></section>`;
}
// x = 漏收的交易日（舊到新）；個股卡、今日卡共用
function mnGap(x) {
  if (!x || !x.length) return '';
  return x.length <= 5 ? `${x.map(md).join('、')} 沒有收到` : `近 30 天有 ${x.length} 個交易日沒有收到，最近一次 ${md(x[x.length - 1])}`;
}
function mnApply() {
  const box = $('#view details.mn-box');
  if (!box) return;
  const q = App.norm(App.mnQ || ''), w = App.mnW && App.watch.size;
  let n = 0;
  box.querySelectorAll('.mn-r').forEach(r => {
    const on = (!w || App.watch.has(r.dataset.c)) && (!q || App.norm(r.textContent).includes(q));
    r.style.display = on ? '' : 'none';
    n += on ? 1 : 0;
  });
  const none = $('#mnNone');
  none.textContent = w && ![...box.querySelectorAll('.mn-r')].some(r => App.watch.has(r.dataset.c)) ? `自選股在 ${md(App.latest.mn.d)} 沒有重大訊息` : '沒有符合的重大訊息';
  none.style.display = n ? 'none' : '';
}
function mnWire() {
  const inp = $('#mnQ');
  if (!inp) return;
  inp.addEventListener('input', () => { App.mnQ = inp.value; mnApply(); });
  if ($('#mnSeg')) onSeg('mnSeg', v => { App.mnW = v === 'w'; document.querySelectorAll('#mnSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); mnApply(); });
  $('#view details.mn-box').addEventListener('toggle', e => { App.mnOpen = e.target.open; });
  mnApply();
}

function breadthCard(L) {
  const B = L.breadth;
  if (!B) return '';
  const pct = v => v == null ? '--' : fmt(v, 1) + '%';
  const T = B.TWSE, s = T?.s20.filter(v => v != null) || [];
  const c = f => [T, B.TPEx].map((x, i) => !x ? '--' : f(x, i + 1));
  const go = (n, k, m) => n ? `<a href="#/rank/screen?${k}=20&mk=${m}" style="color:var(--blue)" title="在選股看這些股票">${fmt(n)}</a>` : fmt(n);   // 第 157 輪 G157-7
  return `<div class="card stat idx margin">
      <div class="l">市場寬度 ${md(T?.d || B.TPEx?.d)}（自算，股票，不含 ETF）</div>
      ${mxTbl(['上市', '上櫃'], [['站上 MA20', ...c(x => `<b>${pct(x.ma20)}</b>${s2(`前日 ${pct(x.s20.at(-2))}`)}`)], ['站上 MA60', ...c(x => `<b>${pct(x.ma60)}</b>`)],
        ['20 日新高', ...c((x, m) => go(x.hi, 'nh', m))], ['20 日新低', ...c((x, m) => go(x.lo, 'nl', m))]])}
      ${spark(s)}${s.length ? `<div class="s">上市站上 MA20 比例，近 ${s.length} 個交易日（${md(T.from)} 起）</div>` : ''}
      <div class="s">分母 = 當天有收盤、且有 20（MA60 為 60）個以上收盤的股票（上市 ${fmt(T?.n20)}、上櫃 ${fmt(B.TPEx?.n20)} 檔）；新高／新低 = 收盤高於／低於前 20 個收盤</div>
    </div>`;
}

// 估值位置卡（第 9 輪 F9-4，A10）：上市、上櫃股票的官方本益比、淨值比、殖利率中位數在近一年的位置
function valCard(L) {
  const V = L.valuation;
  if (!V || !(V.TWSE || V.TPEx)) return '';
  const pos = x => !x ? '--' : x.v <= x.lo ? '一年最低' : x.v >= x.hi ? '一年最高' : `一年位置 ${fmt(x.p, 1)}%`;
  const T = V.TWSE || V.TPEx;
  const c = f => [V.TWSE, V.TPEx].map(x => !x ? '--' : f(x));
  return `<div class="card stat idx val">
      <div class="l">估值位置（官方，股票中位數）<span class="muted">　${md(T.d)}</span></div>
      ${mxTbl(['上市', '上櫃'], [['本益比', ...c(x => `<b>${fmt(x.pe?.v, 2)}</b>${s2(pos(x.pe))}`)], ['淨值比', ...c(x => `<b>${fmt(x.pb?.v, 2)}</b>${s2(pos(x.pb))}`)],
        ['殖利率' + s2('一年位置，越高 = 殖利率相對越高'), ...c(x => `<b>${x.dy ? fmt(x.dy.v, 2) + '%' : '--'}</b>${s2(pos(x.dy))}`)],   // 第 14 輪 F14-4：方向和本益比、淨值比相反
        wpeRow(V)])}
      ${wpeLine(V)}
      ${spark(V.TWSE?.s)}${V.TWSE?.s?.length > 1 ? `<div class="s">上市本益比中位數，近 ${V.TWSE.s.length} 個交易日（${md(V.TWSE.sf)} 起）</div>` : ''}
      ${finLine(L.fin_progress)}
      <div class="note-dup">${noteHTML('股票中位數，不是加權指數本益比；只是位置，不是買賣訊號', `一年位置 = 近 ${T.days} 個交易日（${T.from.replaceAll('-', '/')} 起）中，中位數小於或等於今天的天數比例。中位數只計本益比、淨值比大於 0 的股票（上市 ${fmt(V.TWSE?.n)}、上櫃 ${fmt(V.TPEx?.n)} 檔），不是加權指數本益比；本益比用近 4 季 EPS，財報公布期間 EPS 變化也會改變位置；殖利率連沒有配息的 0% 也算進去，所以會比只看有配息股票的中位數低。殖利率用最近一個股利所屬年度的股利。只是位置，不是買賣訊號`)}</div>
    </div>`;
}

// 第 12 輪 A10-延伸：市值加權本益比（本站以當時的發行股數計算，第 300 輪 R1445）；和上面的中位數並列
function wpeLine(V) {
  const T = V.TWSE?.wpe, O = V.TPEx?.wpe;
  if (!T && !O) return '';
  const big = T?.t ? `最大的 ${esc(App.latest.stocks?.[T.t[0]]?.n || T.t[0])} 占上市 ${fmt(T.t[1], 1)}%` : '';
  return `<div class="note-dup">${noteHTML(`大型股影響大${big ? `（${big}）` : ''}；本站計算，不是證交所公布的數字`, `加權本益比 = 市值合計 ÷ Σ（市值 ÷ 本益比），大型股影響大${big ? `（${big}）` : ''}；中位數反映一般股票。本站以當時的發行股數計算、不含虧損公司，不是證交所公布的數字`)}</div>`;
}
function wpeRow(V) {   // 第 30 輪 D30-03：加權本益比改成估值小表的一列
  const T = V.TWSE?.wpe, O = V.TPEx?.wpe;
  if (!T && !O) return null;
  const pos = x => x.v <= x.lo ? '一年最低' : x.v >= x.hi ? '一年最高' : `一年位置 ${fmt(x.p, 1)}%`;
  const one = x => !x ? '--' : `<b>${fmt(x.v, 2)}</b>${s2(pos(x))}`;
  return ['加權本益比' + s2('市值加權'), one(T), one(O)];
}

// 第 10 輪 B5：季報公布進度（資料日在季報收集期間、當季已有資料時才有 fin_progress）
function finLine(P) {
  if (!P) return '';
  const q = P.q % 100, name = q === 4 ? `${Math.floor(P.q / 100)} 年報` : `第 ${q} 季財報`;
  return `<div class="s">${name}已收：上市 ${fmt(P.n.TWSE)}、上櫃 ${fmt(P.n.TPEx)} 家（前一季 ${fmt(P.p.TWSE)}、${fmt(P.p.TPEx)} 家${P.due ? '；' + dueTxt(P.due, App.latest.date) + dueWk(P.due, App.latest.date) : ''}）；本益比中位數會隨 EPS 更新而變動</div>`;
}
// 第 14 輪 F14-4：申報截止日 [一般業, 金融業]；相同（年報）只寫一次；資料日已過的寫「已截止」
// 第 15 輪 F15-4：「已截止」改用 dueRoll（週六、週日順延到下週一；平日的國定假日不處理）判斷；星期與可能順延的日期由 dueWk 接在後面
const dueTxt = ([g, f], d) => { const [G, F] = [g, f].map(dueRoll); return g === f ? `${md(g)} ${d > G ? '已截止' : '截止'}`
  : d > F ? `一般業 ${md(g)}、金融業 ${md(f)} 已截止` : d > G ? `一般業 ${md(g)} 已截止、金融業 ${md(f)} 截止` : `一般業 ${md(g)}、金融業 ${md(f)} 截止`; };
const dueRoll = s => { const t = new Date(s + 'T00:00:00Z'), w = t.getUTCDay(); t.setUTCDate(t.getUTCDate() + (w === 6 ? 2 : w === 0 ? 1 : 0)); return t.toISOString().slice(0, 10); };
const dueWk = ([g, f], d) => { const u = g === f ? [g] : [g, f], r = u.filter(x => dueRoll(x) !== x && d <= dueRoll(x));
  const lab = r.length && r.length < u.length ? (r[0] === g ? '一般業' : '金融業') : '';
  return `，${u.length > 1 ? '分別是' : '當天是'}${u.map(x => '週' + '日一二三四五六'[new Date(x + 'T00:00:00Z').getUTCDay()]).join('、')}` +
    (r.length ? `，${lab}遇假日可能順延到 ${r.map(x => md(dueRoll(x))).join('、')}` : ''); };

// 三大法人卡：上市（A2）、上櫃（第 9 輪 F9-1）都用官方金額；上櫃官方還沒有任何資料時退回估算一行；上市也沒有時維持第 1 輪估算卡
function instiCard(L) {
  const O = L.insti_official, P = L.insti_official_tpex, X = L.insti_otc, I = L.insti;
  const yi1 = v => v == null ? '--' : sgn(v, 1) + '億';
  const parts = x => `外資 <span class="${cls(x.foreign)}">${yi1(x.foreign)}</span>　投信 <span class="${cls(x.trust)}">${yi1(x.trust)}</span>　自營 <span class="${cls(x.dealer)}">${yi1(x.dealer)}</span>`;
  const wk = x => { const W = App.wkCut?.(x.date), row = (n, t) => { const s = k => x[k].slice(-n).reduce((a, v) => a + v, 0); return `\n      <div class="s num">${t}合計 <span class="${cls(s('t'))}">${yi1(s('t'))}</span>（外資 <span class="${cls(s('f'))}">${yi1(s('f'))}</span>）</div>`; };
    return x.t?.length >= 5 && [...x.t.slice(-5), ...x.f.slice(-5)].every(v => v != null) ? row(5, '近 5 日') + (W ? row(...W) : '') : ''; };   // 第 179 輪 U179-B3（R1069）
  const stk = s => s > 0 ? `連買 ${s} 日` : s < 0 ? `連賣 ${-s} 日` : '當日持平';
  if (!O) return `<div class="card stat insti"><div class="l">三大法人（${md(L.flow_date)}）</div>
      <div class="v num ${ycls(I.foreign + I.trust + I.dealer)}">${yi(I.foreign + I.trust + I.dealer)}</div>
      <div class="s num">外資 <span class="${ycls(I.foreign)}">${yi(I.foreign)}</span>　投信 <span class="${ycls(I.trust)}">${yi(I.trust)}</span>　自營 <span class="${ycls(I.dealer)}">${yi(I.dealer)}</span></div>
      <div class="s">估算：買賣超張數 × 收盤價，不含 ETF</div></div>`;
  const stale = O.date < L.date, fs = O.fs;
  // 上市、上櫃各一張卡（左右並排；手機上下排），共同說明放在兩張卡下方
  const otc = P ? `<div class="card stat idx insti">
      <div class="l">三大法人　上櫃，官方，含 ETF<span class="muted">　${md(P.date)}${P.date < L.date ? '（尚未更新）' : ''}</span></div>
      <div class="v num ${cls(P.total)}">${yi1(P.total)}</div>
      <div class="s num">${parts(P)}</div>${wk(P)}
      ${minibars(P.f)}
      <div class="s">外資近 ${P.f.length} 日（${md(P.d[0])}～${md(P.d.at(-1))}）<b class="${cls(P.fs)}">${stk(P.fs)}</b></div>
    </div>`
    : X ? `<div class="card stat idx insti">
      <div class="l">三大法人　上櫃，估算<span class="muted">　${md(L.flow_date)}</span></div>
      <div class="s num">外資 <span class="${ycls(X.foreign)}">${yi(X.foreign)}</span>　投信 <span class="${ycls(X.trust)}">${yi(X.trust)}</span>　自營 <span class="${ycls(X.dealer)}">${yi(X.dealer)}</span></div>
      <div class="s">上櫃官方金額尚無資料，暫以張數 × 收盤估算、不含 ETF，不可與上市官方值相加</div>
    </div>` : '';
  return `<div class="card stat idx insti">
      <div class="l">三大法人　上市，官方，含 ETF<span class="muted">　${md(O.date)}${stale ? '（尚未更新）' : ''}</span></div>
      <div class="v num ${cls(O.total)}">${yi1(O.total)}</div>
      <div class="s num">${parts(O)}</div>${wk(O)}
      ${minibars(O.f)}
      <div class="s">外資近 ${O.f.length} 日（${md(O.d[0])}～${md(O.d.at(-1))}）<b class="${cls(fs)}">${stk(fs)}</b></div>
    </div>${otc}
    <div class="muted small span-all">官方金額含 ETF 與權證避險，外資不含外資自營商（已計入自營）；上市、上櫃同一天時可相加。下方法人買超／賣超表為張數 × 收盤估算、不含 ETF，口徑不同</div>`;
}

function futuresHTML(F, ld) {                                            // ld = 行情資料日；期貨比它舊時寫「尚未更新」（第 231 輪 A231-1，R1275）
  if (!F || !F.d.length) return '';
  const k = F.d.length - 1, c = F.c[k], ch = F.ch[k], pct = ch != null && c !== ch ? ch / (c - ch) * 100 : null;
  const N = F.night, lost = (App.latest?.dates || []).filter(d => d > F.d[0] && d < F.d[k] && !F.d.includes(d));   // 第 238 輪 R1311（QA238-6）：近 20 個交易日內漏收的日子
  // P20：夜盤歸屬日 D = 前一個交易日 15:00 ~ D 05:00；D ≤ 日盤日期 = 日盤收盤之前的夜盤，放最前面並淡化
  const old = N && N.date <= F.d[k];
  let night = '';
  if (N) {
    const from = [...F.d, ...(App.latest?.dates || [])].filter(d => d < N.date).sort().pop();   // 第 237 輪 R1303：台指期漏收一天時，用本站的交易日
    const to = from ? new Date(Date.parse(from + 'T00:00:00Z') + 864e5).toISOString().slice(0, 10) : N.date;   // 第 47 輪 F47-4（R61）：開始日的隔一個日曆日，週五夜盤到週六 05:00
    const np = N.ch != null && N.c !== N.ch ? N.ch / (N.c - N.ch) * 100 : null;
    night = `<span>${old ? '前一夜盤' : '最新夜盤'}（${from ? md(from) + ' 15:00～' : ''}${md(to)} 05:00）　收 <b class="num ${cls(N.ch)}">${fmt(N.c)}</b>
      <span class="num ${cls(N.ch)}">${sgn(N.ch, 0)} (${sgn(np)}%)</span></span>`;
  }
  const roll = k > 0 && F.m[k] !== F.m[k - 1];                 // 第 14 輪 F14-3：近月和前一個交易日不同 = 今天換月
  return `<section class="sec card">
      <div class="sec-h"><h2>${esc(F.name)}</h2><span class="muted small">日盤・契約 ${F.m[k]}${lost.length ? `・沒有收到 ${lost.map(md).join('、')}` : ''}${roll ? `<i class="al al-r">${dayOf(F.d[k]) === '今天' ? '今天換月' : md(F.d[k]) + ' 換月'}</i>` : ''}</span>
        <span class="sp"></span><span class="muted small hint">拖曳平移、滾輪縮放</span></div>
      <div class="fut-head">
        <span class="s-price num ${cls(ch)}" style="font-size:26px">${fmt(c)}</span>
        <span class="s-chg num ${cls(ch)}">${ch > 0 ? '▲' : ch < 0 ? '▼' : ''} ${fmt(Math.abs(ch ?? 0))} (${sgn(pct)}%)</span>
        <span class="muted small">${F.d[k]}${ld && F.d[k] < ld ? '（尚未更新）' : ''}</span>
      </div>
      <div class="fut-sub muted small">${old ? night : ''}<span>成交量 <b class="num">${fmt(F.v[k])}</b> 口</span>
        <span>近月未平倉 <b class="num">${fmt(F.oi[k])}</b> 口</span>${old ? '' : night}</div>
      ${spreadHTML(F, k, roll)}
      <div class="kleg" id="fLegend"></div>
      <div id="fC" class="chart-box" style="height:300px"></div>
    </section>`;
}

// 第 14 輪 F14-3：期現貨價差（近月日盤收盤 − 同一天加權指數收盤）、下次結算日（本站推算）、近 60 日價差迷你圖
function spreadHTML(F, k, roll) {
  const sp = F.sp?.[k], S = F.stl;
  if (!F.sp && !S) return '';
  const tag = [S?.n === 0 ? '結算日' : '', roll ? '換月' : ''].filter(Boolean).join('、');
  const v = sp == null ? '<span class="nw">價差 --（加權指數沒有同一天的收盤）</span>'
    : `<span class="nw">價差 <b class="num ${cls(sp)}">${sgn(sp)}</b> 點</span><span class="nw">（${sp > 0 ? '正價差' : sp < 0 ? '逆價差' : '平價'}，${fmt(Math.abs(sp / (F.c[k] - sp) * 100), 2)}%${tag ? '，' + tag : ''}）</span>`;
  const wd = S ? '日一二三四五六'[new Date(S.d + 'T00:00:00').getDay()] : '';
  const st = !S ? '' : S.n === 0 ? `<span class="nw">${dayOf(S.d) === '今天' ? `今天結算（${md(S.d)}，週${wd}）` : `${md(S.d)}（週${wd}）結算`}</span>`
    : `<span class="nw">${md(S.d)}（週${wd}）結算</span>${F.d[F.d.length - 1] < App.latest.date ? '' : `<span class="nw">，還有 ${S.n} 個交易日${wd !== '三' ? '（遇休市順延）' : ''}</span>`}`;   // 第 221 輪 A220-1（R1248）：台指期比資料日舊時不寫天數
  const n = Math.min(60, F.d.length), s60 = (F.sp || []).slice(-n), short = '期貨 13:45、加權指數 13:30 收盤，時間不同；結算日是本站推算，以期交所公告為準';
  return `<div class="fut-sp small"><div>${v}　${st}</div>
      ${spreadSpark(s60, F.m.slice(-n))}${s60.filter(x => x != null).length > 1 ? `<div class="muted">價差近 ${n} 個交易日（${md(F.d.at(-n))}～${md(F.d[k])}），虛線 = 換月</div>` : ''}
      ${noteHTML(short, '價差 = 台指期近月日盤收盤 − 同一天加權指數收盤（夜盤不比），正值為正價差、負值為逆價差，百分比 = 價差 ÷ 加權指數。台指期的漲跌是期交所公布的數字，日盤和前一天的結算價比，不是前一天收盤，所以和圖上兩天收盤相減會差一些。期貨日盤 13:45 收盤、加權指數 13:30 收盤，尾盤變化大時價差會失真。近月未平倉只算這一個到期月份，下面的法人未平倉是各到期月份合計，兩者不能直接相比（結算日前後近月會特別少）。近月 = 當天有成交的最近到期月份：結算日當天仍是到期月份，下一個交易日換到下個月份，換月當天的價差跳動來自契約不同，不是行情。結算日依「每月第三個週三，遇休市順延到下一個交易日」推算，臨時休市或期交所另行公告時以官方為準。')}</div>`;
}
// 價差迷你圖：含 0 軸；換月的日子畫虛線；沒有價差的日子不畫點
function spreadSpark(v, m) {
  const ok = v.filter(x => x != null);
  if (ok.length < 2) return '';
  const lo = Math.min(0, ...ok), hi = Math.max(0, ...ok), n = v.length;
  const X = i => (i / (n - 1) * 100).toFixed(2), Y = x => (2 + (hi - x) / (hi - lo || 1) * 30).toFixed(2);
  const ln = (x1, x2, y1, y2, st) => `<line x1="${x1}" x2="${x2}" y1="${y1}" y2="${y2}" ${st} vector-effect="non-scaling-stroke"/>`;
  return `<svg class="spark" viewBox="0 0 100 34" preserveAspectRatio="none" aria-hidden="true">${ln(0, 100, Y(0), Y(0), 'stroke="var(--text2)"')}` +   // 第 15 輪 F15-3：0 軸用 --text2（對比 ≥ 3:1）
    m.map((c, i) => i && c !== m[i - 1] ? ln(X(i), X(i), 0, 34, 'stroke="var(--text3)" stroke-dasharray="2 2"') : '').join('') +
    `<polyline points="${v.map((x, i) => x == null ? '' : `${X(i)},${Y(x)}`).filter(Boolean).join(' ')}" fill="none" stroke="var(--blue)" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg>`;
}

function drawFutures(F) {
  disposeFuturesChart();
  if (F?.d.length && !window.LightweightCharts) return libWait('libLC', '#fC', () => drawFutures(F));
  if (!F || !F.d.length || !$('#fC') || !window.LightweightCharts) return;
  const LC = window.LightweightCharts;
  const UP = css('--up'), DN = css('--dn'), grid = css('--border');
  const T = F.d, n = T.length;
  const ma5 = calcMA(F.c, 5), ma20 = calcMA(F.c, 20);
  const pad = x => String(x).padStart(2, '0');
  const ymd = t => typeof t === 'string' ? t.split('-').map(Number) : [t.year, t.month, t.day];
  const intFmt = { type: 'custom', minMove: 1, formatter: v => fmt(v) };

  futChart = LC.createChart($('#fC'), {
    autoSize: true, handleScroll: { vertTouchDrag: false },   // 第 201 輪 A201-1（R1176）：手指上下滑時捲動頁面，左右滑照舊平移
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 10 },
    grid: { vertLines: { color: grid }, horzLines: { color: grid } },
    crosshair: { mode: LC.CrosshairMode.Normal },
    rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.06, bottom: 0.24 } },
    // autoSize 建立當下寬度為 0，用 setVisibleLogicalRange 會算出極小間距；固定 K 棒間距即可
    timeScale: { borderVisible: false, fixLeftEdge: true, rightOffset: 3, barSpacing: 7,
      tickMarkFormatter: (t, type) => { const [y, m, d] = ymd(t); return type === 0 ? String(y) : type === 1 ? `${m}月` : `${m}/${d}`; } },
    localization: { locale: 'zh-TW', timeFormatter: t => ymd(t).map(pad).join('/') },
  });
  const kSer = futChart.addCandlestickSeries({ upColor: UP, downColor: DN, borderUpColor: UP, borderDownColor: DN, wickUpColor: UP, wickDownColor: DN, priceFormat: intFmt });
  kSer.setData(T.map((t, i) => ({ time: t, open: F.o[i], high: F.h[i], low: F.l[i], close: F.c[i] })));
  kSer.setMarkers(T.flatMap((t, i) => i && F.m[i] !== F.m[i - 1] ? [{ time: t, position: 'aboveBar', color: css('--text2'), shape: 'arrowDown', text: `換${Number(F.m[i].slice(4))}月` }] : []));   // 第 14 輪 F14-3
  const line = (vals, color) => futChart.addLineSeries({ color, lineWidth: 1, priceFormat: intFmt, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false })
    .setData(vals.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v }));
  line(ma5, '#888780'); line(ma20, '#EF9F27');
  // 成交量疊在下方 20%
  const vSer = futChart.addHistogramSeries({ priceScaleId: 'vol', priceFormat: { type: 'volume' }, priceLineVisible: false, lastValueVisible: false });
  futChart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
  vSer.setData(T.map((t, i) => ({ time: t, value: F.v[i] ?? 0, color: (F.c[i] >= F.o[i] ? UP : DN) + '66' })));

  const legend = $('#fLegend');
  const show = i => {
    const ch = F.ch[i], c = cls(ch), p = ch != null && F.c[i] !== ch ? ch / (F.c[i] - ch) * 100 : null;
    const ma = (label, v, color) => v == null ? '' : `<span class="lg"><i style="background:${color}"></i>${label} <b>${fmt(v)}</b></span>`;   // D27-06：線色只放在色塊，數字用正文色
    legend.innerHTML = `<span><b>${T[i]}</b></span><span>開 <b>${fmt(F.o[i])}</b></span><span>高 <b class="up">${fmt(F.h[i])}</b></span>` +
      `<span>低 <b class="dn">${fmt(F.l[i])}</b></span><span>收 <b class="${c}">${fmt(F.c[i])}</b></span>` +
      `<span class="${c}">${sgn(ch, 0)} (${sgn(p)}%)</span><span>量 <b>${fmt(F.v[i])}</b></span>` +
      `<span>契約 ${F.m[i]}${F.sp?.[i] != null ? `　價差 <b>${sgn(F.sp[i])}</b>` : ''}</span>` +
      ma('MA5', ma5[i], '#888780') + ma('MA20', ma20[i], '#EF9F27');
  };
  show(n - 1);
  futChart.subscribeCrosshairMove(p => {
    const i = p.time ? T.indexOf(typeof p.time === 'string' ? p.time : ymd(p.time).map(pad).join('-')) : -1;
    show(i >= 0 ? i : n - 1);
  });
}

// ─── 期貨三大法人未平倉 + 大盤漲跌預測（首頁） ────────────────
const OI_COLORS = { foreign: '#4C6EF5', trust: '#F08C00', dealer: '#AE3EC9' };
const pctTxt = v => v == null ? '--' : (v * 100).toFixed(1) + '%';

function oiHTML(O, FC, L) {
  if (!O) return '';
  const lots = v => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v, 0)}</td>`;
  const rows = O.inv.map(r => `<tr><td><i class="dot" style="background:${OI_COLORS[r.k]}"></i>${r.n}</td>
      <td class="num">${fmt(r.long)}</td><td class="num">${fmt(r.short)}</td>${lots(r.net)}${lots(r.chg)}${lots(r.eq)}${lots(r.eq_chg)}</tr>`).join('');
  let fc = '<div class="empty">期貨法人資料不足，無法預測</div>';
  // 模型沒有明顯勝過「永遠猜多數方向」基準時降級為「籌碼因子觀察」，機率與回測收進摺疊區
  const beat = FC ? FC.backtest.acc - FC.backtest.baseline > 1 / Math.sqrt(FC.backtest.n) : true, near = FC && FC.backtest.acc > FC.backtest.baseline ? '明顯' : '';   // 第 253 輪 A253-1（R1352）：差距要大於約兩個標準誤，只高一點可能是碰巧
  if (FC) {
    const B = FC.backtest;
    const maxE = Math.max(0.05, ...FC.factors.map(f => Math.abs(f.effect)));
    const vcls = FC.view === '偏多' ? 'up' : FC.view === '偏空' ? 'dn' : 'flat';
    const nx = L?.dates?.[0] <= FC.date ? L.dates.find(d => d > FC.date) : null, old = L?.dates?.[0] > FC.date;                  // 第 231 輪 A231-3（R1277）：下一交易日已經過了，就寫出是哪一天
    const head = `<div class="fc-head"><span class="fc-view ${vcls}">${FC.view}</span>
        <span>${nx ? `${md(nx)}（${md(FC.date)} 的下一交易日）` : old ? `${md(FC.date)} 的下一交易日` : '下一交易日'}上漲機率 <b class="num ${vcls}">${pctTxt(FC.p_up)}</b></span>
        <span class="muted small">依 ${md(FC.date)} 收盤後未平倉</span></div>`;
    // 第 31 輪 D31-01：模型沒勝過基準時，長條改畫 z 分數本身（±3 截斷、中性藍色），只描述籌碼相對近 60 日的位置
    const bar = f => beat ? [f.effect / maxE, `var(--${f.effect >= 0 ? 'up' : 'dn'})`] : [Math.max(-3, Math.min(3, f.z)) / 3, 'var(--blue)'];
    const factors = `<div class="fc-factors">${FC.factors.map(f => { const [v, c] = bar(f); return `<div class="fc-f" title="z 分數 ${f.z}（相對近 60 日${!beat && Math.abs(f.z) > 3 ? '，長條截在 3' : ''}）">
          <span class="nm">${f.name}</span><span class="num muted">${sgn(f.value, 0)} 口</span>
          <span class="fc-bar"><span style="${v >= 0 ? 'left:50%' : 'right:50%'};width:${Math.abs(v) * 50}%;background:${c}"></span></span></div>`; }).join('')}
        <div class="muted small">${beat ? '長條往右 = 推升上漲機率，往左 = 壓低；起點是平常的上漲比例，不是 50%' : '長條往右 = 比近 60 日平常偏多（水位較高或增加較多），往左 = 偏少，越長越少見；只描述籌碼，不代表隔天漲跌'}${FC.gap ? `。${FC.gap.map(md).join('、')} 沒有收到資料，${FC.gap.some(d => d > O.prev) ? '1 日、5 日' : '5 日'}增減是和再前一天比` : ''}</div></div>`;
    const bt = `<div class="fc-bt ${beat ? '' : 'warn'}">回測 ${B.from.slice(0, 7).replace('-', '/')}～${B.to.slice(0, 7).replace('-', '/')} 共 ${B.n} 天${B.guess_up != null ? `（${B.guess_up} 天猜漲）` : ''}：
        命中率 <b>${pctTxt(B.acc)}</b>，「永遠猜多數方向」基準 <b>${pctTxt(B.baseline)}</b>${B.high_up != null ? `。機率寫 55% 以上的 ${B.high_n} 天，實際上漲 <b>${pctTxt(B.high_up)}</b>（全部日子是 ${pctTxt(B.up)}）` : ''}。
        ${beat ? '' : `<br>模型沒有${near}勝過簡單基準，看不出未平倉能預測隔日漲跌，上漲機率也不準，請只當作籌碼面參考。`}</div>
      <div class="fc-recent"><span class="muted small">最近 10 次（回測）</span>${FC.recent.map(([d, p, y]) =>
        `<span class="fc-dot ${(p >= 0.5) === !!y ? 'hit' : 'miss'}" title="${d} 收盤後，回測的下一交易日上漲機率 ${pctTxt(p)}，結果${y ? '漲' : '跌'}">${(p >= 0.5) === !!y ? '✓' : '✗'}</span>`).join('')}</div>
      <div class="muted small">羅吉斯迴歸，特徵為約當大台淨未平倉水位與增減（相對近 60 日標準化），每 20 天以過去資料重新訓練。命中率只數台指期漲跌的對錯，不是報酬，沒有計入交易成本，也不適用個股。僅供研究，非投資建議。</div>`;
    fc = beat ? head + factors + bt
      : `<div class="muted small" style="margin-bottom:8px">依 ${md(FC.date)} 收盤後期貨法人未平倉（約當大台 = 大台 + 小台 ÷ 4 + 微台 ÷ 20），各因子相對近 60 日的方向與強弱</div>
         ${factors}
         <details class="fc-more"><summary>模型回測（實驗性，未${near}勝過基準）</summary>${head}${bt}</details>`;
  }
  const gap = L && L.dates && O.prev ? L.dates.filter(d => d > O.prev && d < O.date) : [];   // 第 237 輪 R1303：中間漏收的日子，增減就不是一天的變化
  return `<section class="sec grid g2">
      <div class="card">
        <div class="sec-h"><h2>期貨法人未平倉</h2><span class="muted small">${md(O.date)}${L && O.date < L.date ? '（尚未更新）' : ''}，口${gap.length ? `；${gap.map(md).join('、')} 沒有收到資料，增減是和 ${md(O.prev)} 比` : ''}</span></div>
        <div class="tbl-wrap"><table class="tbl oi-tbl"><thead><tr><th></th><th>大台多單</th><th>大台空單</th><th>淨額</th><th>增減</th><th>約當大台</th><th>增減</th></tr></thead>
          <tbody>${rows}</tbody></table></div>
        <div class="ch-label">約當大台淨未平倉（大台 + 小台/4 + 微台/20）
          <span id="oiL" style="display:contents">${O.inv.map(r => `<span class="lg"><i style="background:${OI_COLORS[r.k]}"></i>${r.n}</span>`).join('')}</span></div>
        <div id="oiC" class="chart-box" style="height:160px"></div>
      </div>
      <div class="card"><div class="sec-h"><h2>${beat ? '大盤漲跌預測' : '籌碼因子觀察'}</h2><span class="muted small">台指期近月日盤</span></div>${fc}</div>
    </section>`;
}

function drawOI(O) {
  // 第 154 輪 D154-5（R879）：圖例寫第 i 天的日期與三方口數，沒有移動時是最新一天
  const n = O?.d.length, leg = i => { $('#oiL').innerHTML = `<span><b>${O.d[i].split('-').join('/')}</b></span>` + O.inv.map(r => `<span class="lg"><i style="background:${OI_COLORS[r.k]}"></i>${r.n} <b class="num ${cls(O[r.k][i])}">${sgn(O[r.k][i], 0)}</b></span>`).join(''); };
  if (n) leg(n - 1);
  if (O && !window.LightweightCharts) return libWait('libLC', '#oiC', () => drawOI(O));
  if (!O || !$('#oiC') || !window.LightweightCharts) return;
  const LC = window.LightweightCharts, grid = css('--border');
  oiChart = LC.createChart($('#oiC'), {
    autoSize: true,
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 10, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: grid } },
    rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true, tickMarkFormatter: dayTick },
    handleScroll: false, handleScale: false,
    localization: { locale: 'zh-TW', priceFormatter: v => fmt(v), timeFormatter: t => t.split('-').join('/') },
  });
  for (const k of ['foreign', 'trust', 'dealer'])
    oiChart.addLineSeries({ color: OI_COLORS[k], lineWidth: k === 'foreign' ? 2 : 1, priceLineVisible: false, lastValueVisible: k === 'foreign' })
      .setData(O.d.map((t, i) => ({ time: t, value: O[k][i] })));
  oiChart.timeScale().fitContent();
  oiChart.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); leg(p.time !== undefined && i >= 0 && i < n ? i : n - 1); });
}

function onRowClick(e) {
  const u = e.target.closest('[data-unwatch]'), r = e.target.closest('#watchUndo');   // 第 25 輪 D25-09：自選頁移除、復原
  if (u || r) { e.stopImmediatePropagation();   // QA25-01：#view 上累積的其他點擊監聽不再重複執行
    if (u) { const c = u.dataset.unwatch; if (App.watch.has(c)) { App.undoMore = App.watchUndo ? [...App.undoMore || [], [App.holdUndo, App.watchUndo]].filter(p => p[0][0] !== c) : []; App.holdUndo = [c, holdLoad()[c]]; App.watchUndo = [...App.watch]; App.watch.delete(c); } }
    else if (App.watchUndo) { App.watch = new Set([...App.watchUndo, ...App.watch]); App.watchUndo = null; }
    saveWatch();
    const [c, h] = App.holdUndo || [], H = holdLoad();                   // 第 114 輪（R545）：移除時持股一起刪，復原時一起放回；要在存好自選之後，不然又會被清掉
    if (h && !App.watch.has(c)) { App.holdUndo[3] = holdOk()[cutKey(c)]; App.holdUndo[2] = holdOk()[c]; holdSwap(c); }   // 第 146 輪 F145-4（R776）
    if (h && !App.watch.has(c)) { delete H[c]; holdSave(H); } else if (h && r && !H[c]) { H[c] = h; holdMark(cutKey(c), App.holdUndo[3]); holdSave(H); holdMark(c, App.holdUndo[2]); }
    if (r) App.undoPrev?.();
    return renderWatch(); }
  const m = e.target.closest('.w-ev .nw');
  if (m && !e.metaKey && !e.ctrlKey && !e.shiftKey) { e.preventDefault(); location.hash = m.closest('a').hash + '/mn'; return; }   // 第 79 輪 F79-3：自選事件卡「重大訊息 N 則」→ 個股頁重大訊息卡
  const tr = e.target.closest('tr[data-code]');
  if (tr) { if (!e.target.closest('a')) location.hash = '#/stock/' + tr.dataset.code; return; }   // QA113-3：前一頁留在 #view 的監聽不搶列內連結
  const ov = e.target.closest('#hOv > summary');
  if (ov) return holdOv(ov.parentNode);                                 // 第 144 輪 F142-6
  const g = e.target.closest('[data-group]');
  if (g) { localStore('focus', null, g.dataset.group); App.blOpen = g.dataset.group; App.blJump = 1; location.hash = '#/bubble'; }   // D28-04：手機清單展開這一列
}

// ─── 泡泡圖 ─────────────────────────────────────────────
const SYMLOG_C = 1;   // 對稱對數軸的線性區間（億），讓大小差很多的板塊能放在同一張圖
const symlog = v => Math.sign(v) * Math.log10(1 + Math.abs(v) / SYMLOG_C);

// 第 28 輪 D28-04：手機（≤720）加「圖｜清單」，預設清單（手機泡泡太小、標籤互相遮住，大小也看不出差別）；選擇只在這次瀏覽記住。
// 第 111 輪 F109-7（R527）：桌機也有「圖｜清單」，預設圖
// 清單每列一個族群（最新一天，近 5 日由大到小），點一列在下方展開成分股，不捲走；再點收合
// 第 157 輪 G157-4、5：App.blP = [欄, 方向] 時改列漲跌與成交占比（預設法人資金；只在這次瀏覽記住）
// 第 191 輪 B191-1（R1123）：讀進資料時每個族群加 ft = [外資 5 日, 投信 5 日, 兩邊相反而且都不小]（億）；象限、位置、大小仍是三大法人合計
function groupFT(L) {
  for (const g of Object.values(L.groups || {}).flat()) {
    const [f, t] = ['f5', 't5'].map(k => g.codes.reduce((a, c) => a + (L.stocks[c]?.[k] ?? 0), 0)), lo = Math.min(Math.abs(f), Math.abs(t)), hi = Math.max(Math.abs(f), Math.abs(t));
    g.ft = [f, t, f * t < 0 && lo >= 20 && lo >= hi / 2];
  }
  return L;
}
const ftNote = (L, groups) => { const a = groups.filter(g => g.ft?.[2]).map(g => esc(g.name)); return a.length ? `<div class="muted small" style="margin-top:4px">${md(L.flow_date)} 近 5 日外資與投信相反：${a.join('、')}。泡泡位置是三大法人合計，點泡泡看外資、投信各多少</div>` : ''; };
function groupPerf(groups) {
  const L = App.latest, T = L.dates.map((d, i) => L.groups.industry.reduce((s, g) => s + (g.frames[i]?.[3] || 0), 0));   // 每檔股票只屬於一個類股，相加就是全部股票的成交額
  return new Map(groups.map(g => { const F = g.frames, sh = F.map((f, i) => f && T[i] ? f[3] / T[i] * 100 : null), S = sh.slice(0, -1).filter(v => v != null);
    const r = n => F.length < n || F.slice(-n).some(f => !f) ? null : (F.slice(-n).reduce((a, f) => a * (1 + f[2] / 100), 1) - 1) * 100;
    return [g.name, { p: F.at(-1)?.[2], p5: r(5), p20: r(20), s: sh.at(-1), n: S.length, s0: S.length ? S.reduce((a, b) => a + b, 0) / S.length : null }]; }));
}
function perfNote(L, n) {
  const short = `資料日 ${md(L.dates.at(-1))}。占比 = 占全部上市櫃股票成交額，下面是前 ${n} 日平均。點欄名換排序，點一列看成分股`;
  const full = `漲跌 = 成分股依市值加權，第二行是漲跌家數。5 日、20 日 = 每天的漲跌連乘，從往前第 5、20 個交易日的收盤起算，成分股用現在的名單；除權息、減資當天和參考價比，不算下跌；停牌、沒有成交的股票當天算 0%；剛上市的從第一天開始算，第一天和承銷價等參考價比。${App.group === 'industry' ? '含上櫃股票，而且除息不算下跌，所以和證交所的類股指數不會相同。' : '同一檔股票可以屬於好幾個產業鏈、概念股，所以占比相加不是 100%。'}成交額不含 ETF。名稱下面的「占 N%」= 那一檔占全族群市值，一半以上才寫；「其餘」= 扣掉它以後當天的漲跌。`;
  return `<div class="tbl-cap">${noteHTML(short, full)}</div>`;
}
function bubbleList(groups) {
  const P = App.blP, V = P && groupPerf(groups), pv = (v, d) => v == null ? '--' : sgn(v, d) + '%', bh = (c, t) => `<th class="sort" data-bk="${c}">${t}${P[0] === c ? (P[1] < 0 ? ' ▼' : ' ▲') : ''}</th>`;
  const L = App.latest, k = L.dates.length - 1, open = App.blOpen;
  const QC = { 漲潮: 'var(--up)', 輪動: 'var(--amber)', 觀望: 'var(--blue)', 退潮: 'var(--dn)' };
  const blShort = `資料日 ${md(L.dates[k])}。近5日 = 法人累計（億）；日均差 = 近 5 日日均 − 20 日日均，正 = 偏流入。點一列看成分股`;
  const nHit = App.blHit ? groups.filter(g => g.frames[k] && g.quadrant === App.blHit).length : 0;
  return `${nHit ? `<div class="small bl-hit">已標示「${App.blHit}」${nHit} 個</div>` : ''}${P ? perfNote(L, V.get(groups[0]?.name)?.n) : `<div class="tbl-cap">${noteHTML(blShort, '日均差 = 近 5 日日均 − 20 日日均（億/天），正 = 偏流入；漲跌 = 成分股依市值加權，下面是漲跌家數；成交 = 成交額（億）；名稱下面的「占 N%」= 那一檔占全族群市值，一半以上才寫，「其餘」= 扣掉它以後的漲跌')}</div>`}
    <div class="tbl-wrap"><table class="tbl bl-tbl"><thead><tr><th>${{ industry: '類股', chain: '產業鏈', concept: '概念股' }[App.group]}</th>${P ? bh('p', '漲跌') + bh('p5', '5日') + bh('p20', '20日') + bh('s', '占比') : '<th>近5日</th><th>日均差</th><th>漲跌</th><th>成交</th>'}</tr></thead><tbody>` +
    groups.filter(g => g.frames[k]).sort((a, b) => P ? P[1] * ((V.get(a.name)[P[0]] ?? P[1] * 1e9) - (V.get(b.name)[P[0]] ?? P[1] * 1e9)) : b.frames[k][0] - a.frames[k][0]).map(g => { const [n5, dv, ch, tv, up, dn] = g.frames[k];
      const x = g.sub && g.name === open ? subOf(g) : g, d1 = Math.abs(dv) < 0.05 ? 0 : dv, v = P && V.get(g.name), pc_ = `<td class="num ${cls(ch)}">${sgn(ch)}%<div class="muted" style="font-size:11px;white-space:normal"><span class="nw">漲${up}</span> <span class="nw">跌${dn}</span></div></td>`;   // 第 84 輪 F82-6：四捨五入後是 0 寫「0.0」、灰色
      return `<tr data-bl="${esc(g.name)}"${g.name === open || g.quadrant === App.blHit ? ` class="${[g.name === open && 'on', g.quadrant === App.blHit && 'q-hit'].filter(Boolean).join(' ')}"` : ''}><td class="nm"><b>${esc(g.name)}</b><span><i style="color:${QC[g.quadrant]}">${g.quadrant}</i></span>${g.big ? `<div class="muted" style="font-size:11px;white-space:normal">${esc(L.stocks[g.big[0]]?.n || g.big[0])}占 ${g.big[1]}%${g.rest == null ? '' : `<br>其餘&nbsp;<i class="${cls(g.rest)}">${sgn(g.rest)}%</i>`}</div>` : ''}</td>
        ${P ? pc_ + `<td class="num ${cls(v.p5)}">${pv(v.p5, 1)}</td><td class="num ${cls(v.p20)}">${pv(v.p20, 1)}</td><td class="num">${v.s == null ? '--' : fmt(v.s, 1) + '%'}<span class="sub2">${v.s0 == null ? '' : fmt(v.s0, 1) + '%'}</span></td>` : `<td class="num ${ycls(n5)}">${yi(n5)}${g.ft?.[2] ? `<span class="sub2">外資 ${yi(g.ft[0])}</span><span class="sub2">投信 ${yi(g.ft[1])}</span>` : ''}</td><td class="num ${cls(d1)}">${sgn(d1, 1)}</td>${pc_}<td class="num">${fmt(tv)}</td>`}</tr>` +
        (g.name === open ? `<tr class="bl-x"><td colspan="5"><div class="muted small">${groupMeta(x)}</div><div class="tbl-wrap panel-list"><table class="tbl">${groupRows(x)}</table></div>` +
          (x.codes.filter(c => L.stocks[c]).length > 10 ? `<button class="chip" data-blall="${App.blAll ? 1 : 0}">${App.blAll ? '只顯示前 10 檔' : `顯示全部 ${x.codes.filter(c => L.stocks[c]).length} 檔`}</button>` : '') + gCap() + '</td></tr>' : ''); }).join('') +
    '</tbody></table></div>';
}

// 第 144 輪 F142-7（R750～R752）：泡泡圖的顏色圖例，色階同 drawBubble 的 colorscale（深色底一樣 .82 不透明度）
function bubbleLegend() {
  const a = isDark() ? 'd1' : '';
  return `<div class="small" id="bLeg" style="display:flex;flex-wrap:wrap;gap:4px 12px;align-items:center;padding:2px 4px 6px">
    <div class="num" style="flex:0 1 360px;display:flex;justify-content:space-between;padding:2px 8px;border-radius:4px;color:#fff;font-weight:700;background:linear-gradient(90deg,#17804a${a},#5d636b${a},#c23b3b${a})"><span>綠 跌 4% 以上</span><span>灰 0%</span><span>紅 漲 4% 以上</span></div>
    <span class="nw"><i style="display:inline-block;box-sizing:border-box;width:14px;height:14px;border:2.5px solid;border-radius:50%;vertical-align:-2px"></i> 粗框 = 跌</span>
    <span class="muted">位置看法人買賣超，顏色看股價；漲跌幅的數字在「清單」</span></div>`;
}

// 第 207 輪 B207-1（R1202）：泡泡圖頁的網址帶現在看的分組與族群，#/bubble/分組/族群/區段/子類別，分享、加書籤打開是同一個。
// bubFrom 由 route 呼叫：有這個分組（與族群）才採用；jump = 從連結進來（不是返回），捲到那個族群。圖／清單、排序、欄位、回放日期不帶
App.bubFrom = (jump, h = location.hash) => {
  let a; try { a = h.split('/').slice(2).map(decodeURIComponent); } catch (e) { return false; }
  const [gk, n, seg, b] = a, G = Object.hasOwn(App.latest?.groups || {}, gk) && App.latest.groups[gk], g = G && G.find(g => g.name === n);
  if (!G || n && !g) { const x = h.split('?')[0].replace(/%25/g, '%'); return x !== h && App.bubFrom(jump, x); }   // QA207-2：轉貼時多了 ?參數，或整段再編碼一次
  setGroup(gk);
  if (!g) { App.blOpen = null; return true; }
  const m = seg && g.sub && Object.hasOwn(g.sub, seg) ? g.sub[seg] : null;
  localStore('focus', null, m ? subKey(n, seg, b && Object.hasOwn(m, b) ? b : '') : n);
  if (jump || App.blOpen !== n) App.blAll = false;
  App.blOpen = n; if (jump) App.blJump = 1;
  return true;
};
App.bubUrl = () => {
  const f = localStore('focus', '').split('\t'), G = App.latest.groups[App.group], list = $('#blBox'), n = list ? App.blOpen : f[0];
  const p = G.some(g => g.name === n) ? [App.group, ...(f[0] === n ? f : [n])] : [App.group];
  history.replaceState(history.state, '', ['#/bubble', ...p.map(encodeURIComponent)].join('/'));
};
function renderBubble() {
  const L = App.latest, groups = L.groups[App.group];
  const focus = localStore('focus', '');
  const mob = matchMedia('(max-width:720px)').matches, list = (App.bubbleView || (mob ? 'list' : 'chart')) === 'list';
  App.bDay = null; App.blHit = App.blQ; App.blQ = null;                                  // D30-06：從今日頁象限進來才標示，換頁回來不標示
  $('#view').innerHTML = `${L.flow_date < L.date ? `<div class="flow-note">法人資料尚未更新：族群的資金、漲跌、成交額都是 ${md(L.flow_date)}，成分股的收盤、漲跌是 ${md(L.date)}</div>` : ''}
    <section class="sec">
      <div class="sec-h"><h2>板塊資金${list ? '' : '泡泡圖'}</h2><span class="muted small">${list ? App.blP ? '點欄名換排序' : '近 5 日法人淨流入由大到小' : 'X：近 5 日法人淨流入　Y：近 5 日日均比 20 日日均偏流入或偏流出　大小：成交額　顏色：漲跌幅（成分股依市值加權）'}</span>
        <span class="sp"></span>${segHTML('bvSeg', [['chart', '圖'], ['list', '清單']], list ? 'list' : 'chart')}${groupSeg()}</div>${App.group === 'concept' ? '<div class="muted small" style="margin:0 0 8px">概念股是本站挑選的幾檔，不是完整名單；檔數、資金與漲跌只算這幾檔</div>' : ''}
      ${list ? `<div style="margin-bottom:8px">${segHTML('blSeg', [['flow', '法人資金'], ['perf', '漲跌、成交占比']], App.blP ? 'perf' : 'flow')}</div><div class="card" id="blBox">${bubbleList(groups)}</div>` : `<div class="card" style="padding:6px">${bubbleLegend()}<div id="bubble"></div><div class="muted small" id="bNote"></div>${ftNote(L, groups)}</div>`}
    </section>
    <section class="sec grid g2">
      ${list ? '' : `<div class="card"><div class="flow-note" id="gOld" hidden></div><div class="sec-h"><h2 id="gTitle">點泡泡看成分股</h2><span class="sp"></span><span id="gMeta" class="muted small"></span></div>
        <div class="tbl-wrap panel-list"><table class="tbl" id="gTable"></table></div><div class="muted small g-z" id="gZ"></div></div>`}
      <div class="card"><div class="sec-h"><h2>象限說明</h2></div>
        <div class="small" style="line-height:1.9">
          <div><b class="up">漲潮</b>：近 5 日淨流入，而且日均比 20 日平均多 → 流入變多，或剛由流出轉為流入</div>
          <div><b style="color:var(--amber)">輪動</b>：仍是淨流入，但日均比 20 日平均少 → 流入放緩</div>
          <div><b style="color:var(--blue)">觀望</b>：仍是淨流出，但日均比 20 日平均少 → 流出放緩</div>
          <div><b class="dn">退潮</b>：近 5 日淨流出，而且日均比 20 日平均多 → 流出變多，或剛由流入轉為流出</div>
          <div class="muted" style="margin-top:6px">本站自訂的分類，常常一兩天就換類，不代表之後的漲跌。</div>
          ${list ? '' : `<div class="muted" style="margin-top:6px">按圖下方 ▶ 可回放近 ${L.dates.length} 個交易日的變化；軸為對稱對數刻度。</div>`}
        </div></div>
    </section>`;
  App.bubUrl?.();
  onSeg('grpSeg', v => { setGroup(v); renderBubble(); });
  $('#view').addEventListener('click', onRowClick);
  ['#blBox', '#gMeta', '#gTable'].forEach(s => $(s)?.addEventListener('click', gClick));   // 第 121 輪
  ['#blBox', '#gMeta'].forEach(s => $(s)?.addEventListener('change', e => subPick(e)));   // 第 153 輪
  onSeg('bvSeg', v => { App.bubbleView = v; if (window.Plotly && $('#bubble')) Plotly.purge('bubble'); renderBubble(); $('#bvSeg .on').focus(); });   // 重畫後焦點留在切換鈕
  if (list) {
    new MutationObserver(stickHeads).observe($('#blBox'), { childList: true });   // 第 165 輪：換排序、展開後重畫，欄名馬上回到固定的位置
    onSeg('blSeg', v => { App.blP = v === 'perf' ? ['p', -1] : null; renderBubble(); $('#blSeg .on').focus(); });
    $('#blBox').addEventListener('click', e => {
      const s = e.target.closest('th[data-bk]')?.dataset.bk;
      if (s) { App.blP = [s, s === App.blP[0] ? -App.blP[1] : -1]; $('#blBox').innerHTML = bubbleList(groups); return; }
      if (e.target.closest('[data-blall]')) { App.blAll = !App.blAll; $('#blBox').innerHTML = bubbleList(groups); return; }   // D30-08
      const tr = e.target.closest('tr[data-bl]');
      if (!tr) return;
      const name = tr.dataset.bl, y0 = tr.getBoundingClientRect().top, foc = tr === document.activeElement;
      App.blOpen = App.blOpen === name ? null : name; App.blAll = false;
      if (App.blOpen) localStore('focus', null, name);
      $('#blBox').innerHTML = bubbleList(groups); App.bubUrl?.();
      window.scrollBy(0, $(`#blBox tr[data-bl="${CSS.escape(name)}"]`).getBoundingClientRect().top - y0);   // 點的那一列留在原位（上方收合時不跳走）
      if (foc) { const r = $(`#blBox tr[data-bl="${CSS.escape(name)}"]`); r.tabIndex = 0; r.focus({ preventScroll: true }); }   // 第 113 輪 D923：重畫後焦點留在這一列
    });
    if (App.blJump) { App.blJump = 0; requestAnimationFrame(() => $('#blBox tr.on')?.scrollIntoView()); }
    else if (App.blHit) requestAnimationFrame(() => $('#blBox tr.q-hit')?.scrollIntoView());   // 從今日頁點族群進來：捲到展開的那一列（route() 捲到頂端之後）
    return;
  }
  $('#gZ').addEventListener('click', e => { if (e.target.closest('[data-gz]')) { App.gzAll = !App.gzAll; gzFoot(); } });   // 第 49 輪 F47-10
  drawBubble(groups, L.dates);
  showGroup(groups.find(g => g.name === focus.split('\t')[0]) || groups[0]);
  const hit = $('#gTable tr.q-hit');
  if (hit) $('#gTable').parentNode.scrollTop = hit.offsetTop - 150;      // 第 121 輪（R577）：表格自己捲動，剛看的那一檔要看得到
  if (App.blJump) { App.blJump = 0; requestAnimationFrame(() => $('#gTitle')?.closest('.card').scrollIntoView()); }   // 第 111 輪 F109-7（R528）：從別頁指定族群進來，捲到成分股
}

// 第 129 輪（R620～R624）：每顆泡泡的文字放哪裡。B 由大到小（＝由下到上的繪製順序），x、y、r 是像素；box 是可以放字的範圍，keep 是要避開的方框（象限字），axis 是盡量不壓到的 0 軸線，prev 是相鄰日期用過的位置（盡量不換，回放時少跳動）。
// 寫得進圓內、又不被上層泡泡蓋到的寫在裡面（名稱＋金額 → 名稱 → 名稱折成兩行），其餘移到泡泡外的空位、用引線連到泡泡露出來的地方；找不到不重疊的位置就不寫（沒有 t）
function bubbleLabels(B, box, keep, wid, prev = {}, axis = []) {
  const LH = 1.3, H = (x, y) => Math.sqrt(x * x + y * y), mid = (a, v, b) => Math.max(a, Math.min(v, b)), ring = n => [...Array(n).keys()].map(a => [Math.cos(a * 2 * Math.PI / n), Math.sin(a * 2 * Math.PI / n)]);
  const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3], out = b => b[0] < box[0] || b[1] < box[1] || b[2] > box[2] || b[3] > box[3];
  const R8 = ring(8), R36 = ring(36), GAP = [4, 12, 22, 34, 50, 70, 95, 125, 160, 200, 250];
  const gap = (x, y, b) => H(x - mid(b[0], x, b[2]), y - mid(b[1], y, b[3]));   // 點到方框的距離
  // 線 = [x0, y0, x1, y1]：到圓心的距離、兩線交叉、線碰到方框（一端在方框內或穿過對角線）
  const seg = (s, c) => { const dx = s[2] - s[0], dy = s[3] - s[1], t = mid(0, ((c.x - s[0]) * dx + (c.y - s[1]) * dy) / (dx * dx + dy * dy || 1), 1); return H(s[0] + t * dx - c.x, s[1] + t * dy - c.y); };
  const side = (s, x, y) => (s[2] - s[0]) * (y - s[1]) - (s[3] - s[1]) * (x - s[0]);
  const cross = (s, t) => side(s, t[0], t[1]) * side(s, t[2], t[3]) < 0 && side(t, s[0], s[1]) * side(t, s[2], s[3]) < 0;
  const cut = (s, b) => !(Math.max(s[0], s[2]) <= b[0] || Math.min(s[0], s[2]) >= b[2] || Math.max(s[1], s[3]) <= b[1] || Math.min(s[1], s[3]) >= b[3]) &&
    (gap(s[0], s[1], b) === 0 || gap(s[2], s[3], b) === 0 || cross(s, b) || cross(s, [b[0], b[3], b[2], b[1]]));
  const mix = (s, t) => cross(s, t) || axis.length && (seg(s, { x: t[0], y: t[1] }) < 4 || seg(t, { x: s[0], y: s[1] }) < 4);   // 兩條引線交叉，或一條的線尾落在另一條上（看不出是誰的）
  const bad = (p, o) => hit(p.b, o.b) || o.s && cut(o.s, p.b) || p.s && cut(p.s, o.b);
  const ins = [], L = B.map((c, i) => {
    const cs = [...c.n], big = mid(10, c.r * .4, 14);
    const at = [...cs.keys()].filter(k => k && !/[\w+&]{2}/.test(cs[k - 1] + cs[k])).sort((a, b) => Math.abs(a - cs.length / 2) - Math.abs(b - cs.length / 2))[0];   // 折行的位置：靠中間、不拆英文字
    for (const t of [[c.n, c.amt], [c.n], at && [c.n.slice(0, at), c.n.slice(at)]]) for (const f of t ? [big, 12, 10].filter(x => x <= big) : []) for (const [ux, uy] of [[0, 0], ...[.2, .4, .6].flatMap(k => R8.map(u => [u[0] * k, u[1] * k]))]) {
      const x = c.x + ux * c.r, y = c.y + uy * c.r, w = Math.max(...t.map(wid)) * f / 2, h = t.length * f * LH / 2, b = [x - w, y - h, x + w, y + h];
      if (t.every((s, m) => H(Math.abs(x - c.x) + wid(s) * f / 2, Math.abs(y - c.y + (m - (t.length - 1) / 2) * f * LH) + f * .55) < c.r - 1) && !out(b) && !keep.some(k => hit(k, b)) && !B.some((o, j) => j > i && gap(o.x, o.y, b) < o.r) && !ins.some(o => hit(o.b, b))) { ins.push({ b }); return { t, f, x, y, b }; }
    }
  });
  B.forEach((c, i) => {
    if (L[i]) return;
    const f = box[2] - box[0] < 500 ? 10 : 11, w = wid(c.n) * f / 2 + 1, h = f * LH / 2, C = [];
    const rim = [[3, 3], [2, 2], [1, 1], [3, -99]].map(([e, m]) => ring(48).map(u => [c.x + u[0] * (c.r - e), c.y + u[1] * (c.r - e)]).filter(p =>
      !B.some((o, j) => j > i && H(p[0] - o.x, p[1] - o.y) < o.r + m) && !ins.some(o => !gap(p[0], p[1], o.b)))).find(q => q.length);   // 泡泡露出來的邊；整顆被蓋住時用任一處的邊（標 hid）
    GAP.forEach((g, m) => R36.forEach(([ux, uy], a) => {
      const d = c.r + g, x = c.x + ux * (d + w), y = c.y + uy * (d + h), b = [x - w, y - h, x + w, y + h];
      if (out(b) || keep.some(k => hit(k, b)) || B.some(o => gap(o.x, o.y, b) < o.r + 1)) return;
      let p, len = 1e9;
      for (const q of rim) { const e = gap(q[0], q[1], b); if (e < len) { len = e; p = q; } }
      const s = [...p, mid(b[0], p[0], b[2]), mid(b[1], p[1], b[3])], k = m * 36 + a, d0 = gap(c.x, c.y, b);
      if (ins.some(o => cut(s, o.b))) return;
      let v = len - (prev[c.n] === k ? 15 : 0) + (axis.some(k => hit(k, b)) ? 40 : 0);
      for (const o of B) if (o !== c) v += (seg(s, o) < o.r ? 40 : 0) + (gap(o.x, o.y, b) < d0 ? 15 : 0);   // 引線少穿過別顆、文字少靠近別顆
      C.push({ t: [c.n], f, x, y, b, s, v, k, hid: B.some((o, j) => j > i && H(p[0] - o.x, p[1] - o.y) < o.r) });
    }));
    L[i] = { C: C.sort((a, b) => a.v - b.v).slice(0, 160) };
  });
  // 泡泡外的文字彼此不能重疊、引線不能穿過別的文字：照大小順序放，來回調整 12 次；還擠不下時從小的開始放棄，再由大到小補一次
  for (let n = 0; n < 14; n++) for (const l of n === 12 ? [...L].reverse() : L) {
    let min = 1e8, best;
    for (const p of l.C || []) {
      let v = p.v;
      for (const o of L) { if (v >= min) break; if (o !== l && o.t) v += bad(p, o) ? n < 12 ? 150 * (n + 1) : 1e9 : o.s && mix(p.s, o.s) ? 80 : 0; }
      if (v < min) { min = v; best = p; }
    }
    if (best) Object.assign(l, best); else if (l.C) delete l.t;
  }
  const lost = X => X.filter(l => !l.t).length;
  if (axis.length && lost(L)) { const M = bubbleLabels(B, box, keep, wid, prev); if (lost(M) < lost(L)) return M; }   // 名稱優先：為了避開軸線與別條引線而少寫時，改用不避的排法
  // 泡泡外的文字旁邊還有空位時，同一行補上金額（往引線的另一邊加長）
  L.forEach((l, i) => {
    if (!l.s || !l.t) return;
    const c = B[i], w = wid(' ' + c.amt) * l.f + 2;
    for (const e of [1, -1]) {
      const b = e > 0 ? [l.b[0], l.b[1], l.b[2] + w, l.b[3]] : [l.b[0] - w, l.b[1], l.b[2], l.b[3]];
      if (l.s[2] === (e > 0 ? l.b[2] : l.b[0]) || out(b) || [...keep, ...axis].some(k => hit(k, b)) || B.some(o => gap(o.x, o.y, b) < o.r + 1) || L.some(o => o !== l && o.t && bad({ b, s: l.s }, o))) continue;
      Object.assign(l, { b, x: l.x + e * w / 2, amt: c.amt }); break;
    }
  });
  return L;
}

function drawBubble(groups, dates) {
  const text = css('--text'), text2 = css('--text2'), grid = css('--border');
  const valid = dates.map((d, k) => groups.filter(g => g.frames[k]));
  const all = valid.flatMap((gs, k) => gs.map(g => g.frames[k]));
  if (!all.length) { $('#bubble').innerHTML = '<div class="empty">法人資料不足 20 個交易日，無法分類</div>'; return; }
  if (!window.Plotly) return libWait('libPlotly', '#bubble', () => drawBubble(groups, dates));
  const limX = Math.max(...all.map(f => Math.abs(symlog(f[0])))) * 1.12;
  const limY = Math.max(...all.map(f => Math.abs(symlog(f[1])))) * 1.12;
  // 泡泡直徑：成交額開 0.4 次方後線性映射到 [minD, maxD]。各族群成交額可差上千倍，
  // 若面積直接正比成交額，小族群會縮成一個點；壓縮後仍保留大小順序。
  const P = 0.4, sz = t => Math.max(t, 0) ** P;
  const tMin = sz(Math.min(...all.map(f => f[3]))), tMax = sz(Math.max(...all.map(f => f[3])));
  const width = $('#bubble').clientWidth || 800;
  const narrow = width < 600;
  const maxD = Math.min(104, Math.max(48, width / 10)), minD = narrow ? 34 : 40;
  const diam = t => tMax > tMin ? minD + (maxD - minD) * (sz(t) - tMin) / (tMax - tMin) : maxD;
  const M = { l: 56, r: 12, t: 12, b: narrow ? 112 : 96 };
  const sliderY = narrow ? -0.14 : -0.1;   // 窄螢幕的 X 軸標題離滑桿太近，往下移
  const amount = v => Math.abs(v) < 0.05 ? yi(v) : (v > 0 ? '+' : '') + (Math.abs(v) >= 10 ? Math.round(v) : v.toFixed(1)) + '億';
  const pen = document.createElement('canvas').getContext('2d'), wide = {};
  pen.font = '700 100px "Open Sans", verdana, arial, sans-serif';       // Plotly 的預設字型
  const wid = s => wide[s] ??= pen.measureText(s).width / 100;           // 字級 1 的寬度，同一個字串只量一次
  let S, prev;                                                          // S：畫好座標軸後的實際繪圖區（滑桿會再占掉一些高度）

  const note = [], tap = [], trace = k => {
    // 大泡泡先畫、小泡泡疊在上面，才點得到小的
    const gs = [...valid[k]].sort((a, b) => b.frames[k][3] - a.frames[k][3]);
    const d = gs.map(g => diam(g.frames[k][3]));
    const xs = gs.map(g => symlog(g.frames[k][0])), ys = gs.map(g => symlog(g.frames[k][1]));
    const px = x => S.l + (x + limX) / (2 * limX) * S.w, py = y => S.t + (limY - y) / (2 * limY) * S.h, vx = p => (p - S.l) / S.w * 2 * limX - limX, vy = p => limY - (p - S.t) / S.h * 2 * limY;
    const quads = [-.88, .88].flatMap(x => [-.9, .9].map(y => [px(x * limX) - 22, py(y * limY) - 14, px(x * limX) + 22, py(y * limY) + 14]));
    const lab = bubbleLabels(gs.map((g, i) => ({ n: g.name, amt: amount(g.frames[k][0]), x: px(xs[i]), y: py(ys[i]), r: d[i] / 2 })), [S.l + 2, S.t + 2, S.l + S.w - 2, S.t + S.h - 2], quads, wid, prev, [[px(0), 0, px(0), 1e4], [0, py(0), 1e4, py(0)]]);
    prev = Object.fromEntries(gs.map((g, i) => [g.name, lab[i].k]));
    const nth = groups.map(g => gs.indexOf(g)), own = nth.map(i => lab[i] || {}), line = own.map(l => l.t && l.s), hid = line.map((s, i) => s && own[i].hid);   // 每個族群固定一條（文字在泡泡內的縮在圓心），回放時才跟得上
    const no = gs.filter((g, i) => !lab[i].t).map(g => g.name), n0 = no.length, n1 = hid.filter(Boolean).length;
    tap[k] = lab.map((l, i) => l.t && [gs[i].name, l.b]).filter(Boolean);
    note[k] = [n0 && `${n0} 顆放不下文字，點泡泡或切到「清單」看名稱：${no.join('、')}`, n1 && `線尾是黑點的 ${n1} 顆整顆被別顆蓋住，點文字看成分股`].filter(Boolean).join('；');
    const dot = {
      type: 'scatter', mode: 'markers',
      ids: gs.map(g => g.name),
      x: xs, y: ys,
      // 第 28 輪 D28-07：Plotly basic 的 d3-format 不認得 +.1f（會顯示原始數字、正值沒有 +），先格式化成字串；近 5 日和泡泡上的字同一種小數位
      customdata: gs.map(g => { const f = g.frames[k]; return [g.name, amount(f[0]), sgn(Math.abs(f[1]) < 0.05 ? 0 : f[1], 1) + '億/天', sgn(f[2]) + `%（漲 ${f[4]} 跌 ${f[5]}）`, fmt(f[3]) + '億']; }),
      hovertemplate: '<b>%{customdata[0]}</b><br>近5日 %{customdata[1]}<br>5日日均−20日日均 %{customdata[2]}<br>漲跌 %{customdata[3]}<br>成交 %{customdata[4]}<extra></extra>',
      marker: {
        size: d, sizemode: 'diameter',
        color: gs.map(g => g.frames[k][2]), cmin: -4, cmax: 4,
        // 色彩壓深，白字才看得清楚
        colorscale: [[0, '#17804a'], [0.5, '#5d636b'], [1, '#c23b3b']],
        line: { width: gs.map(g => g.frames[k][2] < 0 ? 2.5 : 1), color: gs.map(g => g.frames[k][2] < 0 ? text : 'rgba(255,255,255,.45)') },   // 第 146 輪 F145-2（R770）：跌的用文字色粗框，不靠紅綠也分得出來
        opacity: isDark() ? .82 : 1,   // D27-04：淺色底不透明，白字對比 ≥ 4.5
      },
    };
    return [dot,
      { type: 'scatter', mode: 'lines+markers', ids: groups.flatMap(g => [g.name + 1, g.name + 2, g.name + 3]), hoverinfo: 'skip', line: { width: 1, color: text, simplify: false },
        x: line.flatMap((s, i) => s ? [vx(s[2]), vx(s[0]), null] : [xs[nth[i]], xs[nth[i]], null]), y: line.flatMap((s, i) => s ? [vy(s[3]), vy(s[1]), null] : [ys[nth[i]], ys[nth[i]], null]),
        marker: { size: line.flatMap(s => [0, s ? 5 : 0, 0]), color: hid.flatMap(h => Array(3).fill(h ? '#1b1b1b' : '#fff')), line: { width: 1, color: hid.flatMap(h => Array(3).fill(h ? '#fff' : '#1b1b1b')) }, opacity: 1 } },
      { type: 'scatter', mode: 'text', ids: dot.ids, customdata: dot.customdata, hovertemplate: dot.hovertemplate, textposition: 'middle center',   // 點文字等同點泡泡
        x: lab.map((l, i) => l.t ? vx(l.x) : xs[i]), y: lab.map((l, i) => l.t ? vy(l.y) : ys[i]),
        text: lab.map(l => !l.t ? '' : l.t.map(s => `<b>${esc(s)}</b>`).join('<br>') + (l.amt ? ' ' + l.amt : '')),
        textfont: { size: lab.map(l => l.f || 10), color: lab.map(l => l.s ? text : '#fff') } }];
  };
  const last = dates.length - 1, at = $('#bubble')._fullLayout?.sliders?.[0].active ?? last;   // 視窗縮放重畫時留在原本的日期
  // 窄螢幕刻度太密會被轉成斜的，壓到下方滑桿，所以減少刻度
  const ticksX = narrow ? [-500, -20, 0, 20, 500] : [-500, -100, -20, -5, 0, 5, 20, 100, 500];
  const ticksY = [-50, -20, -5, -1, 0, 1, 5, 20, 50];
  const axis = (ticks, lim, title, unit) => ({
    range: [-lim, lim], tickvals: ticks.map(symlog), ticktext: ticks.map(t => (t > 0 ? '+' : '') + t + unit),
    title: { text: title, font: { size: 11, color: text2 } }, zeroline: true, zerolinecolor: text2,
    gridcolor: grid, tickfont: { size: 10, color: text2 }, tickangle: 0, fixedrange: true,
  });
  const quad = (x0, x1, y0, y1, color) => ({ type: 'rect', x0, x1, y0, y1, fillcolor: color, line: { width: 0 }, layer: 'below' });
  const qLabel = (x, y, t, c) => ({ x, y, text: t, showarrow: false, font: { size: 20, color: c }, opacity: .35 });
  const layout = {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: { color: text },
    margin: M, showlegend: false, hovermode: 'closest', dragmode: false,
    xaxis: axis(ticksX, limX, '← 流出　近 5 日法人累計（億）　流入 →', ''),
    yaxis: axis(ticksY, limY, '← 偏流出　近 5 日日均 − 20 日日均（億/天）　偏流入 →', ''),   // 第 27 輪 D27-04：左右兩半都成立（原「加速／放緩」在淨流出那半邊意思相反）；Y 軸標題會轉 -90° 直書，←／→ 轉完才是 ↓／↑
    shapes: [quad(0, limX, 0, limY, css('--q-rise')), quad(0, limX, -limY, 0, css('--q-rot')),
             quad(-limX, 0, 0, limY, css('--q-watch')), quad(-limX, 0, -limY, 0, css('--q-ebb'))],
    annotations: [qLabel(limX * .88, limY * .9, '漲潮', css('--up')), qLabel(limX * .88, -limY * .9, '輪動', css('--amber')),
                  qLabel(-limX * .88, limY * .9, '觀望', css('--blue')), qLabel(-limX * .88, -limY * .9, '退潮', css('--dn'))],
    updatemenus: [{
      type: 'buttons', showactive: false, x: 0, y: sliderY - 0.03, xanchor: 'left', yanchor: 'top', direction: 'left',
      bgcolor: css('--card2'), bordercolor: grid, font: { color: text },
      buttons: [
        { label: '▶ 回放', method: 'animate', args: [null, { frame: { duration: 900, redraw: true }, transition: { duration: 400 }, fromcurrent: false, mode: 'immediate' }] },
        { label: '❚❚', method: 'animate', args: [[null], { mode: 'immediate', frame: { duration: 0 }, transition: { duration: 0 } }] },
      ],
    }],
    sliders: [{
      active: at, x: 0.16, len: 0.84, y: sliderY, yanchor: 'top', pad: { t: 0 },
      currentvalue: { prefix: '資料日 ', font: { size: 12, color: text2 } }, font: { size: 9, color: text2 },
      bgcolor: css('--card2'), bordercolor: grid, tickcolor: grid,
      steps: dates.map(d => ({ label: d.slice(5).replace('-', '/'), method: 'animate',
        args: [[d], { mode: 'immediate', frame: { duration: 300, redraw: true }, transition: { duration: 250 } }] })),
    }],
  };
  Plotly.newPlot('bubble', [], layout, { responsive: true, displayModeBar: false }).then(gd => {
    S = { ...gd._fullLayout._size };
    const run = App.bRun = {}, size = () => gd.clientWidth + 'x' + gd.clientHeight, was = size(), say = k => { if (App.bRun === run) { cur = k; $('#bNote').textContent = note[k]; App.bDay = k; gOld(); } };
    let cur = at, hit;
    const add = k => {                                                    // 由新到舊一天一天算（文字位置沿用後一天的），每天之間讓出畫面，手機不卡
      if (App.bRun !== run || !gd._fullLayout) return;                    // 已換頁、換分組或重畫
      const T = trace(k);
      if (k === at) { Plotly.addTraces(gd, JSON.parse(JSON.stringify(T))); say(k); }   // 要另外一份：換日時 Plotly 會改寫畫面上這份的字級、顏色、泡泡大小，共用的話回到這天就錯了
      Plotly.addFrames(gd, [{ name: dates[k], data: T }], [0]);
      if (k !== cur && gd._fullLayout.sliders[0].active === k) Plotly.animate(gd, [dates[k]], { mode: 'immediate', frame: { duration: 0, redraw: true }, transition: { duration: 0 } });   // 還沒算到就先拉到這一天
      if (k) setTimeout(add, 0, k - 1);
    };
    add(last);
    gd.on('plotly_animatingframe', e => say(dates.indexOf(e.name)));
    // 點文字等同點那顆泡泡：Plotly 只認泡泡與文字中心 20px 內，按下時自己找方框（手機點了會捲動，所以不等 click 才找）
    const on = e => { const r = gd.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; return tap[cur]?.find(([, b]) => x > b[0] && x < b[2] && y > b[1] && y < b[3])?.[0]; };
    gd.onpointerdown = e => { hit = on(e); gd.bPan = 0; };
    gd.onpointercancel = () => { gd.bPan = 1; };                              // 手指按著泡泡捲動頁面：放開時 Plotly 也當成點擊，不開族群、不跳走
    // 滑過文字也一樣：文字兩端離中心遠，Plotly 會改顯示旁邊那顆的說明，所以在它之前攔下、指定這一顆
    gd.removeEventListener('mousemove', gd.bMove, true);
    gd.addEventListener('mousemove', gd.bMove = e => { const i = e.buttons ? -1 : gd.data[2]?.ids.indexOf(on(e)); if (i >= 0) { e.stopPropagation(); Plotly.Fx.hover(gd, [{ curveNumber: 2, pointNumber: i }]); } }, true);
    gd.onclick = () => hit && gd.emit('plotly_click', { points: [{ customdata: [hit] }] });
    gd.on('plotly_relayout', e => { if (e.autosize && size() !== was) drawBubble(groups, dates); });   // 視窗縮放：文字位置重算
    gd.on('plotly_click', ev => {
      const name = ev.points[0]?.customdata?.[0];
      const g = groups.find(x => x.name === name);
      if (gd.bPan) return Plotly.Fx.unhover(gd);                          // QA135-2：捲動頁面不留說明框
      if (g) { localStore('focus', null, name); App.blOpen = name; App.blAll = false; showGroup(g); App.bubUrl?.(); if (narrow) setTimeout(() => $('#gTitle')?.closest('.card').scrollIntoView(), 120); }   // D27-04：手機點了捲到明細；等瀏覽器補送的 click 過了才捲，不然會點到捲上來的個股列
    });
  });
}

// 第 227 輪 B227-1（R1262）：族群的法人 5 日其實是一家公司的（同方向、達合計 80% 以上，合計 1 億以上、2 檔以上才寫）
function gMain(g) {
  const S = App.latest.stocks, t = g.net_5d, v = c => S[c]?.n5 ?? 0;
  if (g.key || !(Math.abs(t) >= 1)) return '';
  const C = g.codes.filter(c => S[c]);
  if (C.length < 2) return '';
  const c = C.reduce((a, b) => v(b) * t > v(a) * t ? b : a);
  return v(c) * t > 0 && Math.abs(v(c)) >= Math.abs(t) * 0.8 ? `　<span class="nw">其中${esc(S[c].n)} ${yi(v(c))}、其餘 ${yi(Math.round((t - v(c)) * 1e4) / 1e4)}</span>` : '';
}
// 第 225 輪 A225-2（R1257）：近 20 日每 5 日一段的法人合計；只看「最近 2 天連續賣超」容易以為整段都在賣。子類別（key）沒有這份資料
function gFlow5(g) {
  const D = App.latest.dates, f = g.flows;
  if (g.key || f?.length !== 20 || D?.length !== 20) return '';
  const w = [0, 5, 10, 15].map(i => [`${md(D[i])}～${md(D[i + 4])}`, Math.round((i === 15 && g.net_5d != null ? g.net_5d : f.slice(i, i + 5).reduce((a, b) => a + b, 0)) * 1e4) / 1e4]);   // QA225-2：最後一段和「法人5日」同一個數字；QA225-4：先四捨五入再看方向
  return `<div style="margin-top:4px">每 5 個交易日的法人合計：${w.map(([t, v]) => `<span class="nw">${t} <b class="${ycls(v)}">${yi(v)}</b></span>`).join('　')}${w.every(x => x[1] > 0) ? '（4 段都是買超）' : w.every(x => x[1] < 0) ? '（4 段都是賣超）' : ''}</div>`;
}
const groupMeta = g => `${g.sub ? subSel(g) : ''}${g.key ? '<span class="nw">子類別不合計資金與漲跌</span>　' : `${g.big ? `${esc(App.latest.stocks[g.big[0]]?.n || g.big[0])}占市值 ${g.big[1]}%${g.rest == null ? '' : `（族群當天 ${sgn(g.chg_1d)}%，扣掉它 ${sgn(g.rest)}%）`}　` : ''}<span class="pill">${g.quadrant}</span>　法人5日 <span class="${ycls(g.net_5d)}">${yi(g.net_5d)}</span>${g.ft ? `（外資 ${yi(g.ft[0])}、投信 ${yi(g.ft[1])}）` : ''}${gMain(g)}　${g.streak ? `最近 ${Math.abs(g.streak)} 天${Math.abs(g.streak) > 1 ? '連續' : ''}${g.streak > 0 ? '買' : '賣'}超　` : ''}`}法人 ${md(App.latest.flow_date)}　${g.key ? '' : `<a class="nw" href="#/rank/screen?gp=${esc(encodeURIComponent(App.group + ':' + g.name))}&o=${App.gCols ? (App.gSort || ['tv'])[0] : 'n5'}${App.gCols && App.gSort ? '&od=' + (App.gSort[1] < 0 ? 'd' : 'a') : ''}" style="color:var(--blue)">在選股篩這些股票 →</a>　`}${gFlow5(g)}${segHTML('gColSeg', [['flow', '資金'], ['perf', '表現'], ['chip', '籌碼'], ['fund', '基本面']], App.gCols || 'flow')}`;   // 第 157 輪 G157-6
// 第 153 輪 A148-5（R861～R866）：產業鏈的子類別。g.sub = {區段: {子類別: [g.codes 的序號]}}，沒有子類別的公司放在 ''。選了哪一個和族群存在同一個 focus：「產業鏈⇥區段⇥子類別」，
// 所以改點別的族群就回到整條產業鏈。key = 選到的那一個，codes 換成它的成分股；找不到（舊資料、名稱改了）就照整條產業鏈
const subKey = (...a) => a.filter(Boolean).join('\t'), subPath = k => k.split('\t').join(' › ');
const subIx = (m, b) => b ? m[b] || [] : [...new Set(Object.values(m).flat())];
function subOf(g) {
  const key = localStore('focus', ''), [n, seg, b] = key.split('\t'), ix = n === g.name && g.sub[seg] ? subIx(g.sub[seg], b) : [];
  return ix.length ? { ...g, key, all: g.codes, codes: ix.map(i => g.codes[i]) } : g;
}
function subSel(g) {
  const o = (k, t, n) => `<option value="${esc(k)}"${k === (g.key || g.name) ? ' selected' : ''}>${esc(t)}（${n} 檔）</option>`;
  return `<label style="display:block;width:0;min-width:100%">子類別 <select id="gSub" class="sel" style="max-width:calc(100% - 4em)" data-n="${esc(subPath(g.key || g.name))}">${o(g.name, '全部', (g.all || g.codes).filter(c => App.latest.stocks[c]).length)}${
    Object.entries(g.sub).map(([seg, m]) => { const B = Object.keys(m).filter(Boolean); return o(subKey(g.name, seg), seg + (B.length ? '，全部' : ''), subIx(m).length) + B.map(b => o(subKey(g.name, seg, b), '　' + b, m[b].length)).join(''); }).join('')}</select></label>`;
}
function subPick(e) {
  if (e.target.id !== 'gSub') return;
  localStore('focus', null, e.target.value); App.blAll = false;
  gDraw(); App.bubUrl?.(); $('#gSub')?.focus({ preventScroll: true });
}
function groupRows(g) {   // D28-04：泡泡明細卡與手機清單展開共用
  const S = App.latest.stocks;
  if (App.gCols) return groupCols(g.codes.filter(c => S[c]));
  const rows = g.codes.filter(c => S[c]).sort((a, b) => (S[b].n5 ?? 0) - (S[a].n5 ?? 0));
  return `<thead><tr><th>股票</th><th>收盤</th><th>漲跌</th><th>法人1日</th><th>法人5日</th></tr></thead><tbody>` +
    rows.map(c => { const s = S[c]; return `<tr data-code="${c}"${c === App.gHit ? G_HIT : yi(s.n1) === '0億' && yi(s.n5) === '0億' ? ' class="z"' : ''}><td class="nm"><b>${esc(s.n)}</b><span>${c}</span></td>
      <td class="num ${cls(s.p)}${s.lm ? ' lm' : ''}">${pfmt(s.c)}</td>${pctCell(s)}
      <td class="num ${ycls(s.n1)}">${yi(s.n1)}</td><td class="num ${ycls(s.n5)}">${yi(s.n5)}</td></tr>`; }).join('') + '</tbody>';
}
// 第 121 輪 F119-6（R574～R576）：成分股的「表現」「基本面」，欄位與說明同自選頁，排序同選股（預設成交額，點欄名換欄、再點換方向，排序欄移到名稱後面）；只在這次瀏覽記住
const G_HIT = ' class="q-hit" style="display:table-row"';                // 收起來的列也要顯示
function groupCols(codes) {
  const S = App.screen, [k, d] = App.gSort || ['tv', -1], box = document.createElement('div');
  if (S === undefined) loadScreen().then(() => App.page === 'bubble' && gDraw());
  if (!S) return `<tbody><tr><td>${S === null ? failHTML(App.screenErr) : '<div class="empty">載入中…</div>'}</td></tr></tbody>`;
  const get = SCR_COLS[k]?.[1] || (x => x[k]);
  const X = codes.map(c => screenRow(c, App.latest.stocks[c], S)).sort((a, b) => { const x = get(a), y = get(b); return !isNum(x) - !isNum(y) || (isNum(x) && isNum(y) ? d * (x - y) : 0) || (b.tv ?? 0) - (a.tv ?? 0); });
  box.innerHTML = screenTable(X, WATCH_COLS[App.gCols], { sort: k, dir: d, cap: App.gCols === 'fund' }).replace(`<tr data-code="${App.gHit}"`, '$&' + G_HIT) + (App.gCols === 'fund' ? markNote(X) : '');
  const t = box.querySelector('table');
  keyCol(t.querySelector(`[data-k="${k}"]`).cellIndex, t);
  return t.innerHTML;
}
const gCap = () => App.gCols && App.screen ? watchColTable([], App.gCols).split('</div>')[0] + '</div>' : '';
function gDraw() {
  const G = App.latest.groups[App.group], f = document.activeElement.closest('#gColSeg');
  if ($('#blBox')) $('#blBox').innerHTML = bubbleList(G); else showGroup(G.find(g => g.name === $('#gTitle').textContent.split(' › ')[0]));
  if (f) $('#gColSeg .on').focus({ preventScroll: true });                // 重畫後焦點留在切換鈕
}
function gClick(e) {
  const b = e.target.closest('#gColSeg button'), k = e.target.closest('th.sort')?.dataset.k, [k0, d] = App.gSort || ['tv', -1];
  if (b) { App.gCols = b.dataset.v === 'flow' ? null : b.dataset.v; App.gSort = null; } else if (k) App.gSort = [k, k === k0 ? -d : SCR_COLS[k]?.[3] || -1]; else return;
  gDraw();
}
function showGroup(g) {
  if (!g) return;
  if (g.sub) g = subOf(g);
  $('#gTitle').textContent = g.key ? subPath(g.key) : g.name;
  $('#gMeta').innerHTML = g.key ? groupMeta(g) : `漲 ${g.frames.at(-1)[4]} 跌 ${g.frames.at(-1)[5]}　` + groupMeta(g);
  $('#gTable').innerHTML = groupRows(g);
  $('#gTable').closest('.card').style.gridColumn = App.gCols ? '1/-1' : '';   // 第 121 輪：欄位多，占滿整列
  gOld();
  gzFoot();
}
// 第 157 輪 G157-1：圖上是過去的日期（App.bDay）時，成分股卡最上面寫那一天的族群數字，並寫明下面是最新資料；回到最新一天就收起
function gOld() {
  const el = $('#gOld'), k = App.bDay, L = App.latest;
  if (!el) return;
  const n = k != null && k < L.dates.length - 1 && $('#gTitle').textContent.split(' › ')[0], f = n && L.groups[App.group].find(g => g.name === n)?.frames[k];
  el.hidden = !f;
  if (f) el.innerHTML = `圖上是 <b>${md(L.dates[k])}</b>：${esc(n)} ${sgn(f[2])}%、漲 ${f[4]} 跌 ${f[5]}，近 5 日法人 ${yi(f[0])}。<br>下面的數字都是最新的 <b>${md(L.date)}</b>${L.flow_date < L.date ? `（法人 ${md(L.flow_date)}）` : ''}`;
}
// 第 49 輪 F47-10（R72）：點泡泡看成分股卡，法人 1 日、5 日都顯示 0億 的列（tr.z）預設收起，表尾可展開；只在這次瀏覽記住
function gzFoot() {
  const t = $('#gTable'), z = t.querySelectorAll('tr.z').length, n = t.querySelectorAll('tbody tr').length;
  t.classList.toggle('gz', !App.gzAll);
  $('#gZ').innerHTML = z ? `${App.gzAll ? '含 ' : z < n ? '另有 ' : ''}${z} 檔法人 1 日、5 日都是 0億　<button type="button" class="chip" data-gz>${App.gzAll ? '收合' : '顯示'}</button>` : gCap();
}

// 第 188 輪 A188-2（R1113）：當沖價差合計 = 賣方金額 − 買方金額（上市＋上櫃）。比例和「還沒扣稅費」要和金額寫在同一行
function dtNet(L) {
  const x = L.dtn, one = i => `${sgn(x.n[i], 1)} 億（${sgn(x.p[i])}%）`, m = L.dt?.TWSE?.fin === 0 || L.dt?.TPEx?.fin === 0;
  return `<div class="muted small">當沖價差合計：${md(x.d)}${m ? '（參考值）' : ''} ${one(0)}、近 ${x.m} 日 ${one(1)}；還沒扣證交稅與手續費　<a class="muted" href="#/tools/dt">算自己的成本 →</a></div>`;
}
// 第 228 輪 C227-2（R1266）：選股頁各項資料的日期。和行情同一天的合起來寫，不同天的才單獨列
function scrDates(S, L, lag) {
  const ms = o => Object.entries(o || {}).map(([m, d]) => [m, d]), f = d => d ? md(d) : '--';
  const A = [['行情', [['', S.d]]], ['法人', [['', S.fd]]], ...lag, ['融資融券', [['TWSE', S.md.TWSE], ['TPEx', S.md.TPEx]]], ['外資持股', ms(S.fhd)], ['股權分散', S.shd ? [['', S.shd]] : []], ['重大訊息', L.mn ? [['', L.mn.d]] : []]].filter(x => x[1].length)
    .map(([t, x]) => [t, x.length === 1 && x[0][0] ? ['TWSE', 'TPEx'].map(m => x[0][0] === m ? x[0] : [m, null]) : x]);   // 只有一個市場有日期時，另一個寫「--」
  const one = ([t, x]) => `${t} ${x.every(y => y[1] === x[0][1]) ? (t === '重大訊息' ? '發言日到 ' : '') + f(x[0][1]) : x.map(([m, d]) => `${m === 'TWSE' ? '上市' : '上櫃'} ${f(d)}`).join('、')}`;
  const no = A.filter(x => x[1].some(y => y[1] !== S.d)), n = A.length - no.length;
  return n < 3 ? A.map(one).join('｜') : [no.length ? `行情等 ${n} 項 ${md(S.d)}` : `各項資料都到 ${md(S.d)}`, ...no.map(one)].join('｜');
}
// 第 55 輪 F55-7：今日頁的當沖占市場成交量（官方比重，含 ETF）
function dtLine(L) {
  if (!L.dt) return '';
  const ref = ['TWSE', 'TPEx'].filter(m => L.dt[m]).map(m => L.dt[m].fin === 0), all = ref.every(Boolean);   // 兩個市場都是參考值時只寫一次
  const one = (m, t) => `${t} ${L.dt[m] ? fmt(L.dt[m].vp, 2) + '%' + (L.dt[m].fin === 0 && !all ? '（參考值）' : '') : '--'}`;
  const ds = [...new Set(['TWSE', 'TPEx'].filter(m => L.dt[m]).map(m => md(L.dt[m].d)))].join('、');
  return `<div class="muted small">當沖占市場成交量：${one('TWSE', '上市')}、${one('TPEx', '上櫃')}（${ds}${all ? ' 參考值' : ''}，含 ETF）　<a class="muted" href="#/rank/dtr">當沖比率排行 →</a></div>${L.dtn ? dtNet(L) : ''}`;
}
// 第 55 輪 F55-6：當沖比率排行的頁尾
function DT_RANK_NOTE(S) {
  const one = m => S.dtd?.[m] ? md(S.dtd[m][0]) + (S.dtd[m][1] === 0 ? '（參考值）' : '') : '--';
  return `當沖比率 = 當沖成交股數 ÷ 當日成交股數；只列當天成交量 1,000 張以上的股票，不含 ETF；不在當沖名單（例如處置期間）的股票不列入。當沖資料日：上市 ${one('TWSE')}、上櫃 ${one('TPEx')}，官方 T+2 日更新為最終數字。比例只描述成交結構，不代表之後的走勢。`;
}

// ─── 排行 / 自選 ────────────────────────────────────────
// [代號, 名稱, 欄位, 排序方向, 來源]；欄位 '*' 會換成 1 或 5（依「1日 / 5日」切換）
// 來源（第 8 輪）：省略 = latest.json；'x' = 需要 screen.json；'v' = 估值（需要 screen.json 的 cap）；'m' = 融資融券
const RANKS = [
  ['n+', '法人買超', 'n*', -1], ['n-', '法人賣超', 'n*', 1],
  ['f+', '外資買超', 'f*', -1], ['f-', '外資賣超', 'f*', 1],
  ['t+', '投信買超', 't*', -1], ['t-', '投信賣超', 't*', 1],
  ['d+', '自營買超', 'd*', -1], ['d-', '自營賣超', 'd*', 1],
  ['fs', '外資連買', 'fs', -1], ['ts', '投信連買', 'ts', -1], ['s', '法人連買', 's', -1],
  ['p+', '漲幅', 'p', -1], ['p-', '跌幅', 'p', 1], ['tv', '成交額', 'tv', -1],
  ['vr', '量比', 'vr', -1, 'x'], ['nh', '創新高（N 日）', 'nh', -1, 'x'], ['rs20', '20 日相對強勢', 'rs20', -1, 'x'],
  ['to', '週轉率', 'to', -1, 'x'],                                                  // 第 12 輪 B11
  ['dtr', '當沖比率', 'dtr', -1, 'x'],                                              // 第 55 輪 F55-6
  ['ry', '營收年增', 'ry', -1, 'x'], ['dy', '殖利率', 'dy', -1, 'v'], ['dv', '近期除息', 'dva', 1, 'x'], ['pe', '本益比最低', 'pe', 1, 'v'],   // 第 35 輪 F35-4
  ['m+', '融資增加', 'm*', -1, 'm'], ['m-', '融資減少', 'm*', 1, 'm'], ['mr', '融資增加率', 'mr*', -1, 'm'],
  ['s+', '融券增加', 's*', -1, 'm'], ['s-', '融券減少', 's*', 1, 'm'], ['sr', '券資比', 'sr', -1, 'm'], ['mu', '融資使用率', 'mu', -1, 'm'],
  ['l+', '借券賣出增加', 'la*', -1, 'l'], ['lp', '借券占股本', 'lp', -1, 'l'],     // 第 11 輪 B14：'l' = 借券（需要 screen.json）
];
const RANK_GROUPS = [['法人', ['n+', 'n-', 'f+', 'f-', 't+', 't-', 'd+', 'd-', 'fs', 'ts', 's']], ['價量', ['p+', 'p-', 'tv', 'vr', 'nh', 'rs20', 'to']],
  ['基本面', ['ry', 'dy', 'dv', 'pe']], ['融資融券', ['m+', 'm-', 'mr', 's+', 's-', 'sr', 'mu']], ['借券', ['l+', 'lp']]];
RANK_GROUPS[1][1].push('dtr');                                                       // 第 55 輪 F55-6：價量群組最後（上一行的字不變）
// 第 68 輪 F68-1：排行對應的名詞（#/help/代號）；沒有對應的不顯示
const RANK_HELP = { 'n+': 'inst', 'n-': 'inst', 'f+': 'inst', 'f-': 'inst', 't+': 'inst', 't-': 'inst', 'd+': 'inst', 'd-': 'inst', fs: 'inst', ts: 'inst', s: 'inst', 'p+': 'lm', 'p-': 'lm',
  vr: 'vr', nh: 'nh', rs20: 'rs', to: 'to', dtr: 'dtr', ry: 'rev', dy: 'dy', dv: 'exd', pe: 'pe', 'm+': 'margin', 'm-': 'margin', mr: 'margin', 's+': 'margin', 's-': 'margin', sr: 'sr', mu: 'mu', 'l+': 'sbl', lp: 'sbl', tv: 'tv' };
// screen.json 排行的額外篩選與表格欄位
const RANK_FILTER = { ry: x => !(x.rm < revMonth()), nh: x => x.nh > 0, dy: x => isNum(x.pe) && x.pe > 0 && x.cap !== 1 && x.dyk !== 2, pe: x => x.pe > 0 && x.cap !== 1, dv: x => x.dva <= 90, sr: x => isNum(x.mb) && x.mb >= MARGIN_BASE, dtr: x => isNum(x.dtl) && x.dtl >= 1000 };
const RANK_COLS = { vr: ['vr'], nh: ['nh'], rs20: ['rs20'], ry: ['ry'], dy: ['dy', 'pe', 'pb', 'dv'], dv: ['dv', 'dy'], pe: ['pe', 'pb', 'dy'], to: ['to', 'mc'], dtr: ['dtr', 'dtr20', 'dtl'] };
// 第 23 輪 F23-4d：匯出的連續天數最多看 30 日（streak(…[-30:])），30 寫「買30+」「賣30+」
const streakTxt = v => v ? (v > 0 ? '買' : '賣') + Math.abs(v) + (Math.abs(v) >= 30 ? '+' : '') : '--';
const modeSeg = v => segHTML('modeSeg', [['rank', '排行'], ['screen', '選股'], ['hl', '新訊號']], v);
const onModeSeg = () => onSeg('modeSeg', v => { location.hash = v === 'rank' ? '#/rank' : '#/rank/' + v; });

function stockTable(list, span = '1', rm = false) {   // rm：自選頁（名稱欄加移除、排序鈕，編輯模式才顯示）
  const k = span === '5' ? '5' : '1', lbl = k === '5' ? '5日' : '1日';
  const amt = (v, c = '') => `<td class="num ${ycls(v)}${c}">${yi(v)}</td>`;   // c：第 108 輪 F104-9（R515）自選頁的法人欄，手機移到漲跌後面（.w-m），原位置（.w-c）不顯示
  const fd = md(App.latest.flow_date);
  // 自選頁：1日／5日放在表格說明列的最左邊，切換資金／表現／基本面、1日／5日時按鈕都不移位
  const cap = `<div class="muted small tbl-cap">${k === '5' ? `法人欄位為截至 ${fd} 的近 5 日累計（億）` : `法人欄位為 ${fd} 當日買賣超（億）`}</div>`;
  return `${flowNote()}${rm ? `<div class="cap-row">${spanSeg(span)}${cap}</div>` : cap}
    <div class="tbl-wrap"><table class="tbl"><thead><tr>
      <th>股票</th><th>收盤</th><th>漲跌</th>${rm ? `<th class="w-m">法人${lbl}</th>` : ''}<th>成交額</th><th>外資${lbl}</th><th>投信${lbl}</th><th>自營${lbl}</th><th${rm ? ' class="w-c"' : ''}>法人${lbl}</th>
      <th>外資連</th><th>投信連</th><th>法人連</th></tr></thead><tbody>` +
    list.map(([c, s]) => `<tr data-code="${c}">
      <td class="nm">${rm ? wCtl(c) : ''}<b>${esc(s.n)}</b>${alertBadge(s)}${rm && App.haltTag?.(c) || ''}<span>${c} ${esc(s.i)}</span></td>
      <td class="num ${cls(s.p)}${s.lm ? ' lm' : ''}">${pfmt(s.c)}</td>${pctCell(s)}${rm ? amt(s['n' + k], ' w-m') : ''}
      <td class="num">${tvf(s.tv, s.v, 1)}</td>
      ${amt(s['f' + k])}${amt(s['t' + k])}${amt(s['d' + k])}${amt(s['n' + k], rm ? ' w-c' : '')}
      <td class="num ${cls(s.fs)}">${streakTxt(s.fs)}</td><td class="num ${cls(s.ts)}">${streakTxt(s.ts)}</td>
      <td class="num ${cls(s.s)}">${streakTxt(s.s)}</td></tr>`).join('') +
    '</tbody></table></div>';
}

function spanSeg(span) { return segHTML('rspanSeg', [['1', '1日'], ['5', '5日']], span); }

async function renderRank(arg) {
  // 第 8 輪：#/rank/{排行代號}（例如信用交易卡的 #/rank/s-）→ 記住排行後把網址改回 #/rank
  // 第 25 輪 D25-08：網址保留排行代號（可分享）。第 27 輪 D27-05：#/rank 沒帶代號時開法人買超，同一次瀏覽中才回到上次的排行
  // 第 192 輪 B192-2（R1129）：和預設不同的篩選寫在網址（?m=市場&d=5&tv=門檻&u=lot）。網址有帶，或返回、重新整理到看過的那一筆時照網址；沒帶的連結沿用自己上次的篩選
  const [id, q] = (arg || '').split('?');
  if (q || arg && history.state?.k) {
    const P = new URLSearchParams(q || ''), set = (k, key, ok, def) => localStore(key, null, ok.includes(P.get(k)) ? P.get(k) : def);
    set('m', 'mkt', ['TWSE', 'TPEx'], 'all'); set('d', 'rspan', ['5'], '1'); set('tv', 'rtv', ['0', '1', '5'], '0.5');
    if (id === 'm+' || id === 'm-') set('u', 'munit', ['lot'], 'amt');
  }
  localStore('rank2', null, App.rank2 = RANKS.some(r => r[0] === id) ? id : App.rank2 || 'n+');
  const S = RANKS.find(r => r[0] === App.rank2)[4] ? await loadScreen() : null;   // 第 192 輪 B192-3（R1130）：只用總表的排行不等 screen.json
  const avail = RANKS;                                  // 第 109 輪 F109-3（R521）：screen.json 讀不到時照列，選到需要它的排行才說明
  const by0 = localStore('rank2', 'n+'), mkt = localStore('mkt', 'all'), span = localStore('rspan', '1');
  const minTv = localStore('rtv', '0.5');   // 成交額門檻（億），套用到所有排行
  const [by, , f, dir, src] = avail.find(r => r[0] === by0) || RANKS[0];
  const unit = localStore('munit', 'amt'), byAmt = (by === 'm+' || by === 'm-') && unit === 'amt';
  const qs = [mkt !== 'all' && 'm=' + mkt, span !== '1' && 'd=' + span, minTv !== '0.5' && 'tv=' + minTv, (by === 'm+' || by === 'm-') && unit !== 'amt' && 'u=' + unit].filter(Boolean).join('&'), url = '#/rank/' + by + (qs && '?' + qs);
  if (location.hash !== url) history.replaceState(null, '', url);   // D27-05：網址補成實際顯示的排行
  document.title = RANKS.find(r => r[0] === by)[1] + '排行｜台股資金流';   // 第 192 輪 B192-4（R1131）
  const field = (byAmt ? 'ma*' : f).replace('*', span);
  let table, foot = '', none = false;
  // 第 183 輪 U183-B2（R1093）：有方向的排行只列同方向的（買超 > 0、賣超 < 0），不用 0 或反方向的補滿 50 檔
  const signed = !['tv', 'vr', 'nh', 'to', 'dtr', 'dy', 'dv', 'pe', 'sr', 'mu', 'lp'].includes(by), way = v => !signed || dir * v < 0;
  if (!src) {
    // 連買排行同天數再比較該法人的 5 日金額
    const tie = { fs: 'f5', ts: 't5', s: 'n5' }[field];
    const list = Object.entries(App.latest.stocks)
      .filter(([, s]) => s[field] != null && (mkt === 'all' || s.m === mkt) && (s.tv ?? 0) >= Number(minTv) && way(s[field]))
      .sort((a, b) => dir * (a[1][field] - b[1][field]) || (tie ? (b[1][tie] ?? 0) - (a[1][tie] ?? 0) : 0)).slice(0, 50);
    table = stockTable(list, span);
    none = !list.length;
  } else if (!S) {
    table = failHTML(App.screenErr);
    foot = ' ';
  } else {
    const inMkt = x => mkt === 'all' || x.m === mkt;
    const list = screenRows().filter(x => isNum(x[field]) && (RANK_FILTER[by] || (() => true))(x) && inMkt(x) && (x.tv ?? 0) >= Number(minTv) && way(x[field]))
      .sort((a, b) => dir * (a[field] - b[field]) || (src === 'm' ? (a.code < b.code ? -1 : 1) : b.tv - a.tv)).slice(0, 50);
    none = !list.length;
    if (src === 'l') {
      const sds = [...new Set(Object.entries(S.sd || {}).filter(([m]) => mkt === 'all' || m === mkt).map(([, d]) => md(d)))].join('、');
      table = sblTable(list, span);
      foot = `借券資料日：上市 ${S.sd?.TWSE ? md(S.sd.TWSE) : '--'}、上櫃 ${S.sd?.TPEx ? md(S.sd.TPEx) : '--'}（${sds || '--'}）。估算金額 = 借券賣出增減張數 × 1,000 × 收盤，是估算。借券賣出含避險、套利（ETF、權證、可轉債避險），不等於看空，只能當作空方部位的上限。占股本 = 借券賣出餘額 ÷ 目前發行股數（不是當時股數）。資料晚上 8 點半以後才更新。不含 ETF。`;
    } else if (src === 'm') {
      const all = screenRows().filter(inMkt), cnt = (k, sg) => all.filter(x => isNum(x[k]) && sg * x[k] > 0).length;
      const mds = [...new Set(Object.entries(S.md).filter(([m]) => mkt === 'all' || m === mkt).map(([, d]) => md(d)))].join('、');
      table = `<div class="muted small tbl-cap">融資增加 ${fmt(cnt('m' + span, 1))} 家、減少 ${fmt(cnt('m' + span, -1))} 家；融券增加 ${fmt(cnt('s' + span, 1))} 家、減少 ${fmt(cnt('s' + span, -1))} 家（${span} 日，股票，融資融券 ${mds || '--'}）</div>` +
        marginTable(list, span, by);
      foot = `融資融券資料日：上市 ${S.md.TWSE ? md(S.md.TWSE) : '--'}、上櫃 ${S.md.TPEx ? md(S.md.TPEx) : '--'}。估算金額 = 張數 × 1,000 × 收盤，是估算，不是官方融資金額。5 日增減遇到面額變更、減資時，以官方換算後的 5 日前餘額計算。融資增加率的基期（1 日或 5 日前餘額）至少 1,000 張；券資比只列融資 1,000 張以上；使用率不列限額 0 或無限額的股票。不含 ETF。${by === 's-' ? '股東會、除權息等日子之前會停止融券，原有的融券通常要先買回來還，餘額常降到接近 0；這種減少不代表放空的人改變看法。' : ''}`;   // 第 299 輪 A299-1（R1444）
    } else table = screenTable(list, RANK_COLS[by]) + (by === 'ry' ? revNote(inMkt, Number(minTv)) : '');
  }
  if (!foot) foot = '金額 = 買賣超張數 × 當日收盤，不含 ETF。成交額門檻以資料日成交額篩選，套用到所有排行。「1日／5日」只切換法人、外資、投信、自營買賣超排行與表格法人欄位的天數；漲幅、跌幅、成交額與連買排行不受影響。連買為連續買超天數，天數相同時以近 5 日金額排序。' +
    (by === 'dv' ? '近期除息 = 近 90 天內除息或除權息，依除息日由近到遠。' + DV_NOTE : '') +
    (by === 'p+' || by === 'p-' ? '漲跌欄的「漲停」「跌停」= 收盤等於當天的漲停價、跌停價（本站依參考價 ±10% 與升降單位推算，和官方家數偶爾差 1 檔，官方不含存託憑證）；新上市前 5 個交易日沒有漲跌幅限制，不標。' : '') +
    (by === 'dv' ? '還沒除權息的預告見<a href="#/today/ov/nx" style="color:var(--blue)">今日總覽</a>的「即將除權息」卡（沒有預告時不顯示）。' : '') +   // 第 110 輪 F109-4
    (by === 'dtr' ? DT_RANK_NOTE(S) : '') +
    (by === 'pe' ? '「占六成以上」「以外三季合計虧損」指近 4 季 EPS（本站季報）。' + CORE_NOTE : '') +   // 第 142 輪 F142-3
    (by === 'dy' ? CORE_NOTE : '') + (by === 'dy' || by === 'pe' ? DY1_NOTE : '') +
    (by === 'dy' ? '官方殖利率把配股用面額折成股利一起算，近一年有配股的標「含配股」；近一年股本變動 10% 以上的，每股股利和現在的股價不是同一個股數，不列入。' : '') +
    (S || !src ? '量比、創新高、相對強勢、營收、估值排行的資料日見「選股」頁；殖利率、本益比排行已排除虧損（官方本益比空白）與 90 天內<a href="#/help/cchg" style="color:var(--blue)">股本變動</a>（已確認官方值調整過的除外，還沒換算的到 180 天）的股票。週轉率 = 今日成交股數 ÷ 目前發行股數，市值 = 收盤 × 目前發行股數；增資、減資前後可能失真。' : '');
  $('#view').innerHTML = `<section class="sec">
      <div class="sec-h">${modeSeg('rank')}<span class="sp"></span>
        ${segHTML('mktSeg', [['all', '全部'], ['TWSE', '上市'], ['TPEx', '上櫃']], mkt)}
        ${spanSeg(span)}
        ${by === 'm+' || by === 'm-' ? segHTML('munitSeg', [['amt', '估算金額'], ['lot', '張數']], unit) : ''}
        <select id="tvSel" class="sel" aria-label="成交額門檻">${[['0', '成交額不限'], ['0.5', '成交額 ≥ 0.5 億'], ['1', '成交額 ≥ 1 億'], ['5', '成交額 ≥ 5 億']]
          .map(([v, t]) => `<option value="${v}"${v === minTv ? ' selected' : ''}>${t}</option>`).join('')}</select>${RANK_HELP[by] ? helpA(RANK_HELP[by]) : ''}
</div>
      <div class="rk-q"><select id="rankSel" class="sel">${RANK_GROUPS.map(([g, ids]) => { const rs = ids.map(id => avail.find(r => r[0] === id)).filter(Boolean);
          return rs.length ? `<optgroup label="${g}">${rs.map(r => `<option value="${r[0]}"${r[0] === by ? ' selected' : ''}>${r[1]}</option>`).join('')}</optgroup>` : ''; }).join('')}</select>${['n+', 'f+', 't+', 'p+', 'p-', 'tv', 'm+'].filter(id => avail.some(r => r[0] === id)).map(id => `<button class="chip${id === by ? ' on' : ''}" data-rk="${id}">${RANKS.find(r => r[0] === id)[1]}</button>`).join('')}</div>
      <div class="card">${none ? '<p class="muted" style="padding:12px">目前沒有符合的股票。</p>' : table}</div>
      <div class="muted small" style="margin-top:6px">${foot}${signed && (!src || S) ? `只列${{ fs: '連買', ts: '連買', s: '連買', rs20: '高於大盤', ry: '年增' }[by] || RANKS.find(r => r[0] === by)[1]}的股票，不到 50 檔時照實際檔數。` : ''}</div></section>`;
  keyCol(rankKeyCol(by, field, src, byAmt));
  $('#view').querySelectorAll('[data-rk]').forEach(b => b.addEventListener('click', () => { if (b.dataset.rk !== by) location.hash = '#/rank/' + b.dataset.rk; }));   // D25-13 常用排行
  $('#rankSel').addEventListener('change', e => { location.hash = '#/rank/' + e.target.value; });
  $('#tvSel').addEventListener('change', e => { localStore('rtv', null, e.target.value); renderRank(); });
  onSeg('rspanSeg', v => { localStore('rspan', null, v); renderRank(); });
  onSeg('mktSeg', v => { localStore('mkt', null, v); renderRank(); });
  if ($('#munitSeg')) onSeg('munitSeg', v => { localStore('munit', null, v); renderRank(); });
  onModeSeg();
  $('#view').addEventListener('click', onRowClick);
}

// F8-3：融資融券排行的表格（和 stockTable 分開）
function marginTable(list, span, by) {
  const k = span === '5' ? '5' : '1', lbl = k === '5' ? '5日' : '1日';
  const lots = v => `<td class="num ${cls(v)}">${isNum(v) ? sgn(v, 0) : '--'}</td>`;
  const n0 = v => `<td class="num">${isNum(v) ? fmt(v) : '--'}</td>`;
  const p2 = v => `<td class="num">${isNum(v) ? fmt(v, 2) + '%' : '--'}</td>`;
  const sp = v => `<td class="num ${cls(v)}">${isNum(v) ? sgn(v) + '%' : '--'}</td>`;
  return `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>收盤</th><th>漲跌</th><th>5日漲跌</th><th>融資餘額</th><th>融資${lbl}</th><th>估算（億）</th>${by === 'mr' ? '<th>增加率</th>' : ''}
      <th>融券餘額</th><th>融券${lbl}</th><th>券資比</th><th>使用率</th><th>成交額</th></tr></thead><tbody>` +
    list.map(x => `<tr data-code="${x.code}"><td class="nm"><b>${esc(x.n)}</b>${alertBadge(x)}<span>${x.code} ${esc(x.i)}</span></td>
      <td class="num ${cls(x.p)}${x.lm ? ' lm' : ''}">${pfmt(x.c)}</td>${pctCell(x)}${sp(x.r5)}
      ${n0(x.mb)}${lots(x['m' + k])}<td class="num ${cls(x['ma' + k])}">${isNum(x['ma' + k]) ? yi(x['ma' + k]) : '--'}</td>${by === 'mr' ? sp(x['mr' + k]) : ''}
      ${n0(x.sb)}${lots(x['s' + k])}${p2(x.sr)}${p2(x.mu)}<td class="num">${tvf(x.tv, x.v, 1)}</td></tr>`).join('') +
    '</tbody></table></div>';
}

// 第 11 輪 B14：借券排行的表格
function sblTable(list, span) {
  const k = span === '5' ? '5' : '1', lbl = k === '5' ? '5日' : '1日';
  return `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>收盤</th><th>漲跌</th><th>5日漲跌</th><th>借券餘額</th><th>借券${lbl}</th><th>估算（億）</th><th>占股本</th><th>融券餘額</th><th>成交額</th></tr></thead><tbody>` +
    list.map(x => `<tr data-code="${x.code}"><td class="nm"><b>${esc(x.n)}</b>${alertBadge(x)}<span>${x.code} ${esc(x.i)}</span></td>
      <td class="num ${cls(x.p)}${x.lm ? ' lm' : ''}">${pfmt(x.c)}</td>${pctCell(x)}<td class="num ${cls(x.r5)}">${isNum(x.r5) ? sgn(x.r5) + '%' : '--'}</td>
      <td class="num">${isNum(x.lb) ? fmt(x.lb) : '--'}</td><td class="num ${cls(x['l' + k])}">${isNum(x['l' + k]) ? sgn(x['l' + k], 0) : '--'}</td>
      <td class="num ${cls(x['la' + k])}">${isNum(x['la' + k]) ? yi(x['la' + k]) : '--'}</td><td class="num">${isNum(x.lp) ? fmt(x.lp, 2) + '%' : '--'}</td>
      <td class="num">${isNum(x.sb) ? fmt(x.sb) : '--'}</td><td class="num">${tvf(x.tv, x.v, 1)}</td></tr>`).join('') +
    '</tbody></table></div>';
}

// ─── 第 21 輪 F21-1：近期新訊號（latest.json stocks[代號].hl；20 日均額取 screen.json）──────────
// 第 22 輪 F22-11：營收面向改稱「基本面」，加 EPS 事件 et、eg（附加值為季別，標籤前加「26Q3」）
const HL_KINDS = { nh: ['價量', '60 日新高帶量'], vu: ['價量', '量比 ≥ 2 漲 ≥ 3%'], s3: ['法人', '法人連買 3 日'], t3: ['法人', '投信連買 3 日'],
  t5: ['法人', '投信 5 日買超 ≥ 成交額 5%'], rv: ['基本面', '營收年增 ≥ 30% 創新高'], et: ['基本面', 'EPS 轉盈'], eg: ['基本面', 'EPS 年增 ≥ 50%'], ae: ['主動ETF', '主動 ETF 新增'] };
// 第 105 輪 F104-4（R506）：s = 該股 latest.json 的列；法人、投信連買已不到 3 日，或之後又重新達到 3 日（前一次必定斷過）→ 日期後加「已中斷」
const hlTag = ([k, d, x], s) => `<span class="hl-tag">${k === 'rv' ? `${String(x).slice(0, 4) === d.slice(0, 4) ? `${x % 100} 月` : `${String(x).slice(0, 4)}/${String(x).slice(4)} `}營收創新高` : k === 'ae' ? `${x} 新增`
  : (k === 'et' || k === 'eg' ? `${String(x).slice(2, 4)}Q${x % 100} ` : '') + HL_KINDS[k][1]} <i>${md(d)}</i>${(k === 's3' || k === 't3') && (s[k === 's3' ? 's' : 'ts'] < 3 || s.hl.some(e => e[0] === k && e[1] > d)) || k === 't5' && s.t5 != null && s.t5 <= 0 ? ' 已中斷' : ''}</span>`;
const hlDims = x => new Set(x.hl.map(e => HL_KINDS[e[0]]?.[0]).filter(Boolean)).size;
async function renderHl() {
  const S = await loadScreen(), min = localStore('hlmin', '3');
  const base = S ? screenRows().filter(x => x.hl && !x.dsp && !x.nt && isNum(x.a20) && x.a20 >= 0.5).map(x => [x, hlDims(x)]) : [];
  const cnt = n => base.filter(r => r[1] >= n).length;
  const hlS = '近 5 個交易日（營收、EPS 為近 20 個）新出現的事件；只描述發生了什麼，不代表之後的走勢';      // 第 223 輪 A223-3（R1253）
  const L = App.latest, isN = e => e[1] >= L.date, nw = base.filter(r => r[0].hl.some(isN));   // 第 191 輪 A191-2（R1122）：資料日當天新出現的，不管幾個面向
  const list = (min === 'n' ? nw : base.filter(r => r[1] >= Number(min))).sort((a, b) => b[1] - a[1] || b[0].a20 - a[0].a20);
  if (min === 'n') list.forEach(r => { r[0] = { ...r[0], hl: [...r[0].hl].sort((a, b) => isN(b) - isN(a)) }; });   // 當天的標籤排前面
  $('#view').innerHTML = `<section class="sec">
      <div class="sec-h">${modeSeg('hl')}<span class="sp"></span>${segHTML('hlSeg', [['3', '面向 ≥ 3'], ['2', '面向 ≥ 2'], ['n', `${md(L.date)} 新出現`]], min)}</div>
      ${S ? `<div class="muted small tbl-cap">面向 ≥ 3：${fmt(cnt(3))} 檔；≥ 2：${fmt(cnt(2))} 檔；${md(L.date)} 新出現：${fmt(nw.length)} 檔（20 日均成交額 ≥ 0.5 億，不含處置股、今日無成交）。行情 ${md(L.date)}、法人 ${md(L.flow_date)}</div>` : ''}
      <div class="card">${!S ? failHTML(App.screenErr)
        : !list.length ? '<div class="empty">目前沒有符合的股票。</div>'
        : `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>面向</th><th class="hl-th">近期新訊號</th><th>收盤</th><th>漲跌</th><th>20日均額</th></tr></thead><tbody>` +
          list.map(([x, n]) => `<tr data-code="${x.code}">
            <td class="nm"><b>${esc(x.n)}</b>${alertBadge(x)}<span>${x.code} ${esc(x.i)}</span></td>
            <td class="num">${n}</td><td class="hl-tags">${x.hl.map(e => hlTag(e, x)).join('')}</td>
            <td class="num ${cls(x.p)}${x.lm ? ' lm' : ''}">${pfmt(x.c)}</td>${pctCell(x)}<td class="num">${fmt(x.a20, 1)}億</td></tr>
            <tr class="hl-sub" data-code="${x.code}"><td colspan="6">${x.hl.map(e => hlTag(e, x)).join('')}</td></tr>`).join('') + '</tbody></table></div>'}</div>
      <div class="muted small" style="margin-top:6px">${noteHTML(hlS, `列出最近 5 個交易日（營收、EPS 為最近 20 個交易日）在價量、法人、基本面（營收、EPS）、主動 ETF 四個面向新出現的事件；同一面向有多個事件只算 1 個面向。
        「新出現」= 當天符合、前一個交易日不符合，口徑和選股條件相同；「已中斷」= 那次連買在法人資料日之前（含當天）已經停止；或投信最新 5 日合計已不是買超（或金額接近 0）；60 日新高帶量 = 創 60 日以上新高且量比 ≥ 1.5；營收創新高 = 單月營收創新高（和本站收錄的月份比，不是歷史新高；不到 25 個月的不計算）且年增 ≥ 30%；
        EPS 只看全市場最新一季的單季 EPS：轉盈 = 去年同季 ≤ 0、本季 > 0，年增 ≥ 50% 不含去年同季 < 0.1 元（基期低）。
        營收、EPS 日期為本站首次收錄日（不一定是公司公布日，財報季會集中出現）；主動 ETF 只涵蓋有持股資料的 ${Object.keys(L.holdings || {}).length} 檔。只描述發生了什麼，不代表之後的走勢。`)}</div></section>`;
  onModeSeg();
  if (S) onSeg('hlSeg', v => { localStore('hlmin', null, v); renderHl(); });
  $('#view').addEventListener('click', onRowClick);
}

// ─── 第 8 輪 F8-2：條件選股（screen.json 與 latest.json stocks 合併）──────────
const isNum = v => typeof v === 'number';       // null、undefined 一律不符合（null >= 0 在 JS 是 true）
async function loadScreen() {
  if (App.screen !== undefined) return App.screen;
  try {
    const S = await getJSON('data/screen.json');
    const rows = {};
    S.codes.forEach((c, i) => { const r = rows[c] = {}; for (const k in S) if (Array.isArray(S[k]) && k !== 'codes') r[k] = S[k][i]; });
    S.rows = rows;
    App.screen = S;
  } catch (e) { App.screen = null; App.screenErr = e; }   // null 只留到下次換頁（route）
  return App.screen;
}
const MARGIN_BASE = 1000;
function screenRow(code, st, S) {             // st = latest.json stocks 的一列
  const x = Object.assign({ code }, st, (S && S.rows[code]) || {});
  // 第 35 輪 F35-1：除息至今（日曆天，相對選股資料日）；尚未填息時今天原始收盤距除息前收盤 %
  if (x.dvd && S) {
    x.dva = Math.round((Date.parse(S.d) - Date.parse(x.dvd)) / 864e5);
    x.dvg = !isNum(x.dvn) && !x.dvx && isNum(x.c) && x.dvp > 0 && x.c > 0 ? (x.dvp / x.c - 1) * 100 : null;   // 第 276 輪 A276-2（R1408）：還要漲多少，同個股頁「還差」
  }
  const n = S && App.latest?.nx?.[code];   // 第 49 輪 F47-12（R71）：預告表的下一次除息（日曆天，相對選股資料日）；「權」不算
  if (n && (n[1] === '息' || n[1] === '權息')) { x.nxd = n[0]; x.nxt = n[1]; x.nxa = Math.round((Date.parse(n[0]) - Date.parse(twParts(App.now()).date)) / 864e5); }   // 第 230 輪 A230-1（R1273）：從台灣今天算，不從資料日算
  if (x.ld && S) { x.lda = Math.round((Date.parse(S.d) - Date.parse(x.ld)) / 864e5); x.ly = S.d.slice(0, 4) - x.ld.slice(0, 4) - (S.d.slice(5) < x.ld.slice(5) ? 1 : 0); }   // 第 60 輪 F60-1（R167）：上市天數、滿幾年（相對選股資料日，算法同 stock.js 的 coYears）
  if (x.mnr && App.latest?.mn) x.mna = Math.max(0, Math.round((Date.parse(App.latest.mn.d) - Date.parse(x.mnr[0])) / 864e5));   // 第 56 輪 F56-4（R127）：距本站最新發言日的日曆天（較晚的週末公告算 0）
  if (x.cap === 1) x.pbp = null;   // 第 156 輪 F156-6：股本變動 90 天內不算淨值比位置，同個股頁
  for (const n of [1, 5]) {
    const v = x['m' + n];
    x['ma' + n] = isNum(v) && isNum(x.c) ? v * 1000 * x.c / 1e8 : null;
    x['mr' + n] = isNum(v) && isNum(x.mb) && x.mb - v >= MARGIN_BASE ? v / (x.mb - v) * 100 : null;
    x['la' + n] = isNum(x['l' + n]) && isNum(x.c) ? x['l' + n] * 1000 * x.c / 1e8 : null;   // 第 11 輪：借券增減估算金額（億）
  }
  return x;
}
function screenRows() {
  if (!App.rows) App.rows = Object.entries(App.latest.stocks).map(([c, s]) => screenRow(c, s, App.screen));
  return App.rows;
}
// 營收欄名的月份：檔數最多的營收月份（YYYYMM）
const revMonth = () => Object.entries(App.screen?.rmd || {}).sort((a, b) => b[1] - a[1])[0]?.[0];
// 第 126 輪 R603：營收月份的寫法：和資料日同年寫「11 月」，不同年寫「2026/11」
const mon = k => String(k).slice(0, 4) === App.screen.d.slice(0, 4) ? `${k % 100} 月` : `${String(k).slice(0, 4)}/${String(k).slice(4)}`;
// 第 9 輪 F9-2：營收月份混雜（兩個以上月份，且最多的月份不到 98%）→ 資料日一列加公布期間說明
const revMixed = S => { const n = Object.values(S.rmd || {}), t = n.reduce((a, b) => a + b, 0); return n.length > 1 && Math.max(...n) < t * 0.98; };
// 第 10 輪 B5：季報季別（YYYYQQ，例如 202603）同營收月份的做法：欄名用檔數最多的季別，季別不同的列加小字
const finQ = () => Object.entries(App.screen?.fqd || {}).sort((a, b) => b[1] - a[1])[0]?.[0];
const finMixed = S => revMixed({ rmd: S.fqd });
const finTag = x => x.fq && String(x.fq) !== finQ() ? `<span class="muted small">（Q${x.fq % 100}）</span>` : '';

// 第 14 輪 F14-1、F14-2：基期門檻。營收：去年同月 < 1,000 萬元（10,000 千元）；EPS：去年同季單季 EPS > 0 且 < 0.1 元（≤ 0 時年增為 null，照舊「轉盈」或 --）
const REV_BASE = 10000, EPS_BASE = 0.1;
const revLow = x => isNum(x.ry) && isNum(x.rb) && x.rb < REV_BASE;
const epsLow = (v, b) => isNum(v) && isNum(b) && b < EPS_BASE;
const epsTurn = x => isNum(x.eq) && isNum(x.eb) && x.eb <= 0 && x.eq > 0;   // 第 22 輪 F22-11：單季 EPS 轉盈（同季報卡；ey 為 null）
// 營收年增排行表下一行：比欄名月份舊而未列入的檔數（市場、成交額門檻同排行）與基期低的定義
function revNote(inMkt, minTv) {
  const M = revMonth(), n = M ? screenRows().filter(x => isNum(x.ry) && x.rm < M && inMkt(x) && (x.tv ?? 0) >= minTv).length : 0;
  const R = M ? screenRows().filter(x => isNum(x.ry) && x.rm > M && inMkt(x) && (x.tv ?? 0) >= minTv) : [];   // 第 236 輪 A236-3（R1300）
  return `<div class="muted small" style="margin-top:6px">${R.length ? `其中 ${fmt(R.length)} 檔已公布較新的 ${mon(Math.max(...R.map(x => x.rm)))}，和其他股票的 ${mon(M)} 排在一起，月份標在數字下方。` : ''}${n ? `另有 ${fmt(n)} 檔的最新營收早於 ${mon(M)}，未列入排行（選股的營收條件仍包含）。` : ''}「基期低」= 去年同月營收不到 1,000 萬元，年增率容易很大。</div>`;
}

// 結果表的動態欄：[欄名, 取值, 格式, 預設方向（1 遞增）]
const spct = v => v == null ? '--' : sgn(v) + '%';
const int0 = v => v ? fmt(v) : '--';
// 第 142 輪 F142-3（R723）：近 4 季 EPS 有一季占六成以上（t = 匯出的 top，負的 = 其他三季合計虧損）；個股頁本益比卡與本益比欄共用
const topTxt = (t, s = '') => !t ? '' : `${Math.floor(Math.abs(t) / 100)}Q${Math.abs(t) % 100} ` + (t < 0 ? '以外三季合計虧損' : `占${s}六成以上`);
// 第 160 輪 H160-2（R950）：公告期間各股最新月份不同，累計年增、營收新高、連 3 月年增也標出和多數不同的月份（同營收年增欄）
const revTag = (v, x) => v != null && x.rm && String(x.rm) !== revMonth() ? `<span class="sub2">（${mon(x.rm).replace(' ', '')}）</span>` : '';
const SCR_COLS = {
  a20: ['20日均額', x => x.a20, v => tvf(v, 1, 2)],
  r5: ['5日報酬', x => x.r5, spct], r20: ['20日報酬', x => x.r20, spct], r60: ['60日報酬', x => x.r60, spct],
  b20: ['MA20乖離', x => x.b20, spct], b60: ['MA60乖離', x => x.b60, spct],
  u20: ['站上MA20(日)', x => x.u20, int0],   // 第 165 輪 A163-4：收盤連續幾個交易日高於當天的 MA20，今天剛站上 = 1
  nh: ['新高(日)', x => x.nh, int0], nl: ['新低(日)', x => x.nl, int0],
  hd: ['距52週高', x => isNum(x.h52) && x.h52 > 0 && isNum(x.c) ? (x.h52 - x.c) / x.h52 * 100 : null, v => v == null ? '--' : fmt(v, 2) + '%', 1],
  vr: ['量比', x => x.vr, v => fmt(v, 2)],
  k: ['K值', x => x.k, v => fmt(v, 1)], rsi: ['RSI', x => x.rsi, v => fmt(v, 1)],   // 第 18 輪 F18-2
  rs20: ['20日相對', x => x.rs20, v => sgn(v)], rs60: ['60日相對', x => x.rs60, v => sgn(v)],
  s: ['法人連', x => x.s, (v, x) => streakTxt(v) + (v * x.f5 < 0 && Math.abs(x.f5) >= 0.1 ? `<span class="sub2">外資5日 ${yi(x.f5)}</span>` : '')], fs: ['外資連', x => x.fs, streakTxt], ts: ['投信連', x => x.ts, streakTxt],
  f5: ['外資5日', x => x.f5, yi], t5: ['投信5日', x => x.t5, yi], n5: ['法人5日', x => x.n5, yi], n20: ['法人20日', x => x.n20, yi],
  t5r: ['投信5日/額', x => isNum(x.t5) && x.a5 > 0 ? x.t5 / x.a5 * 100 : null, spct],
  n5r: ['法人5日/額', x => isNum(x.n5) && x.a5 > 0 ? x.n5 / x.a5 * 100 : null, spct],
  m5: ['融資5日', x => x.m5, v => sgn(v, 0)],
  m5p: ['融資5日%', x => isNum(x.m5) && isNum(x.mb) && x.mb - x.m5 > 0 ? x.m5 / (x.mb - x.m5) * 100 : null, spct],
  sr: ['券資比', x => x.sr, v => v == null ? '--' : fmt(v, 2) + '%'], mu: ['使用率', x => x.mu, v => v == null ? '--' : fmt(v, 2) + '%'],
  ry: ['營收年增', x => x.ry, (v, x) => { const old = x.rm && String(x.rm) !== revMonth(), low = revLow(x);     // 第 14 輪：月份小字與基期低放第二行（欄寬）
    return spct(v) + (old || low ? `<span class="sub2">${old ? `（${mon(x.rm).replace(' ', '')}）` : ''}${low ? `<i class="al al-b" title="去年同月營收 ${fmt(x.rb)} 千元">基期低</i>` : ''}</span>` : ''); }],
  rc: ['累計年增', x => x.rc, (v, x) => spct(v) + revTag(v, x)], rh: ['營收新高(年)', x => x.rh, (v, x) => int0(v) + revTag(v, x)], r3: ['連3月年增', x => x.r3, (v, x) => (v === 1 ? '✓' : '--') + revTag(v, x)],
  pe: ['本益比', x => x.pe, (v, x) => fmt(v, 2) + (x.top ? `<span class="sub2">${topTxt(x.top).replace(/ (以外)?/, '$&<br>')}</span>` : x.nc ? `<span class="sub2">${x.nc === 1 ? '獲利' : '過半'}來自業外</span>` : ''), 1], dy: ['殖利率', x => x.dy, (v, x) => fmt(v, 2) + '%' + (x.dyk ? `<span class="sub2">${x.dyk === 2 ? '股本變動' : '含配股'}</span>` : '') + (x.dy1 != null ? `<span class="sub2" title="近 365 天除息的現金股利合計 ÷ 收盤">近一年 ${fmt(x.dy1, 2)}%</span>` : '') + (x.dyo ? '<span class="sub2">股利高於EPS</span>' : '')],   // 第 83 輪 F82-2
  pb: ['淨值比', x => x.pb, v => fmt(v, 2), 1],
  pbp: ['淨值比位置', x => x.pbp, v => fmt(v) + '%', 1],
  eq: ['單季EPS', x => x.eq, (v, x) => fmt(v, 2) + finTag(x) + (x.nq ? '<span class="sub2">營業虧損</span>' : '')], ey: ['EPS年增', x => x.ey, (v, x) => epsLow(v, x.eb) ? `基期低${finTag(x)}<span class="sub2">去年同季 ${fmt(x.eb, 2)} 元</span>` : spct(v) + finTag(x)],
  eb: ['去年同季EPS', x => x.eb, (v, x) => fmt(v, 2) + finTag(x)],   // 第 22 輪 F22-11：「單季 EPS 轉盈」的對照欄（年增無法計算）
  e4: ['近4季EPS', x => x.e4, (v, x) => fmt(v, 2) + finTag(x)], gm: ['毛利率', x => x.gm, (v, x) => fmt(v, 1) + '%' + finTag(x)],
  gmy: ['毛利率年增', x => x.gmy, (v, x) => sgn(v, 1) + '點' + finTag(x)], eh: ['EPS新高(季)', x => x.eh, int0],
  roe: ['ROE', x => x.roe, (v, x) => fmt(v, 1) + '%' + finTag(x)], dr: ['負債比', x => x.dr, (v, x) => fmt(v, 1) + '%' + finTag(x)],   // 第 52 輪 F52-5
  // 第 35 輪 F35-3：最近除息（排序 = 除息至今天數，近的在前）；第二行為填息狀態
  dv: ['最近除息', x => x.dva, (v, x) => md(x.dvd) + `<span class="sub2">${isNum(x.dvn) ? x.dvn + ' 天填息' : x.dvx ? '中斷（' + x.dvx + '）' : '未填息'}</span>`, 1],
  dvg: ['距填息價', x => x.dvg, spct, -1],
  dvs: ['連續現金股利', x => x.dvs, v => v + ' 年'],   // 第 92 輪 F92-1
  dv5: ['近 5 年股利', x => x.dv5 ? x.dv5[0] / x.dv5[1] * 100 : null, (v, x) => x.dv5.map(n => n.toLocaleString('zh-TW', { maximumFractionDigits: 4 })).join('～') + `<span class="sub2">最少是最多的 ${Math.floor(v + 1e-9)}%</span>`],   // 第 140 輪 F139-5（R710）
  nx: ['即將除息', x => x.nxa, (v, x) => md(x.nxd) + '<span class="sub2">' + (v ? v + ' 天後' : '今天') + (x.nxt === '權息' ? '（權息）' : '') + '</span>', 1],   // 第 49 輪 F47-12：排序 = 距除息天數，近的在前
  mn: ['重大訊息', x => x.mna, (v, x) => md(x.mnr[0]) + '<span class="sub2">近 7 天 ' + x.mnr[1] + ' 則</span>', 1],   // 第 56 輪 F56-4：排序 = 距本站最新發言日天數，近的在前
  ld: ['上市櫃日期', x => x.lda, (v, x) => x.ld.replace(/-/g, '/') + '<span class="sub2">' + (x.ly >= 1 ? '滿 ' + x.ly + ' 年' : '未滿 1 年') + '</span>', 1],   // 第 60 輪 F60-1：排序 = 上市天數，少的在前
  mc: ['市值', x => x.mc, v => fmt(v, v >= 100 ? 0 : 1) + '億'], to: ['週轉率', x => x.to, v => fmt(v, 2) + '%'],   // 第 12 輪 B11
  lb: ['借券餘額', x => x.lb, v => fmt(v)], l5: ['借券5日', x => x.l5, v => sgn(v, 0)], lp: ['借券占股本', x => x.lp, v => fmt(v, 2) + '%'],
  fh: ['外資持股', x => x.fh, v => fmt(v, 2) + '%'], kh: ['超過千張', x => x.kh, v => fmt(v, 2) + '%'],   // 第 88 輪 F87-5b
  kh4: ['千張4週增減', x => x.kh4, v => sgn(v) + '點'],   // 第 150 輪 C148-4
  dtr: ['當沖比率', x => x.dtr, v => fmt(v, 2) + '%'], dtr20: ['20日當沖', x => x.dtr20, v => fmt(v, 2) + '%'], dtl: ['成交張數', x => x.dtl, v => fmt(v)],   // 第 55 輪
};
const CAP_TAG = '<i class="al al-c" title="90 天內有除權、減資或面額變更（官方值還沒換算的到 180 天），官方本益比、殖利率可能尚未調整，也不算淨值比位置">股本變動</i>';
// 第 13 輪 F13-1：把第 i 欄（排序欄）移到第 2 欄（名稱之後），手機不用橫向捲動就看得到；整欄移動，th 的 data-k 跟著走
function keyCol(i, t = $('#view table.tbl')) {
  if (t && i > 1) for (const tr of t.rows) if (tr.cells.length > i) tr.insertBefore(tr.cells[i], tr.cells[1]);
}
// 各排行表的排序欄位置（stockTable、marginTable、sblTable 的欄序；screenTable 的排序欄固定在第 5 欄 = 4）
const STOCK_KEYS = ['', 'c', 'p', 'tv', 'f', 't', 'd', 'n', 'fs', 'ts', 's'];
const rankKeyCol = (by, field, src, byAmt) => !src ? STOCK_KEYS.indexOf(/^[ftdn][15]$/.test(field) ? field[0] : field)
  : src === 'm' ? { m: byAmt ? 6 : 5, mr: 7, s: 8, sr: 9, mu: 10 }[by.replace(/[+-]$/, '')]
  : src === 'l' ? { 'l+': 6, lp: 7 }[by] : 4;
// 固定欄（股票｜收盤｜漲跌｜成交額）＋ cols；o = {sort: 目前排序欄, dir: 1 由小到大, cap: 是否標示股本變動, rm: 自選頁（加移除、排序鈕，不列成交額）}；sort 有值時欄名可點排序
function screenTable(list, cols, o = {}) {
  const head = k => { const c = SCR_COLS[k], M = revMonth(), Fq = finQ();
    return k === 'ry' && M ? `營收年增（${mon(M)}）` : (k === 'eq' || k === 'ey') && Fq ? `${c[0]}（Q${Number(Fq.slice(4))}）` : c[0]; };
  const th = (k, t) => o.sort ? `<th class="sort" data-k="${k}"${k === o.sort ? ` aria-sort="${o.dir > 0 ? 'ascending' : 'descending'}"` : ''}>${t}${k === o.sort ? (o.dir > 0 ? ' ▲' : ' ▼') : ''}</th>` : `<th>${t}</th>`;     // 第 292 輪 A292-2（R1438）：排序中的欄名寫出方向，同類股指數
  return `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>收盤</th>${th('p', '漲跌')}${o.rm ? '' : th('tv', '成交額')}${cols.map(k => th(k, head(k))).join('')}</tr></thead><tbody>` +
    list.map(x => `<tr data-code="${x.code}"><td class="nm">${o.rm ? wCtl(x.code) : ''}<b>${esc(x.n)}</b>${alertBadge(x)}${o.rm && App.haltTag?.(x.code) || ''}${o.cap && x.cap === 1 ? CAP_TAG : ''}${o.nw?.has(x.code) ? '<i class="al al-new" title="上次的名單裡沒有">新進</i>' : ''}<span>${x.code} ${esc(x.i)}</span></td>
      <td class="num ${cls(x.p)}${x.lm ? ' lm' : ''}">${pfmt(x.c)}</td>${pctCell(x)}${o.rm ? '' : `<td class="num">${tvf(x.tv, x.v, 1)}</td>`}` +
      cols.map(k => { const [, get, f] = SCR_COLS[k], v = get(x);
        return `<td class="num ${k === 'dy' || ['fh', 'kh', 'dv5', 'u20', 'dvg'].includes(k) || ['s', 'fs', 'ts', 'nh', 'nl', 'rh', 'r3', 'vr', 'dtr', 'dtr20', 'dtl', 'a20', 'sr', 'mu', 'ld', 'pe', 'pb', 'hd', 'nx', 'mn', 'pbp', 'gm', 'eh', 'roe', 'dr', 'lb', 'lp', 'mc', 'to', 'dvs'].includes(k) || k === 'dv' ? '' : cls(v)}">${v == null ? '--' + (k === 'ry' && x.rvn ? revTag(1, x) : '') : f(v, x)}</td>`; }).join('') + '</tr>').join('') +
    '</tbody></table></div>';
}

const scrGe = k => (x, v) => isNum(x[k]) && x[k] >= v;
const scrPos = k => x => isNum(x[k]) && x[k] > 0;
const valGuard = (x, st) => !st.xc || x.cap !== 1;
// 第 152 輪 B148-4（R853、R854）：殖利率第二行「近一年 X%」（screen.json 的 dy1，差很多才有）；只加註，排序與條件仍用官方值
// 第 196 輪 A196-1（R1155）：本益比排行與選股說明共用
const CORE_NOTE = '「獲利來自業外」= 近 4 季營業利益是 0 或負數、淨利是正數；「過半來自業外」= 近 4 季淨利是營業利益的 2 倍以上。只看一般業，已寫「占六成以上」的不重複寫；本站沒有業外細項。';
const DY1_NOTE = '殖利率下方的「近一年」= 近 365 天除息的現金股利合計 ÷ 收盤，和官方值（用最近一個股利所屬年度，可能還沒除息）差 0.3 個百分點以上、而且差 15% 以上才寫；近一年有配股、減資等股本變動，或差距可能只是配息次數改變、還沒發完的不寫。「股利高於EPS」= 近一年現金股利（今年和去年的除息都落在一年內、今年次數已達去年時，不含去年較早、和最近一次相隔 200 天以上的那次）高於近 4 季 EPS、也高於最近一次除息前一年的全年 EPS；一年內有股本變動或季報不齊的不寫。';
// QA196-1：自選與成分股的「基本面」欄，表中有出現的註記才列定義
const markNote = X => { const t = (X.some(x => x.dy1 != null || x.dyo) ? DY1_NOTE : '') + (X.some(x => x.nc && !x.top) ? CORE_NOTE : ''); return t ? `<div class="muted small tbl-cap">${t}</div>` : ''; };
const DV_NOTE = '股利條件只看近 365 天最近一次除息或除權息（純配股不算），季配、半年配只看最近一次：填息 = 除息當天起原始收盤回到除息前收盤，填息天數含除息當天；還沒填息就遇到除權、減資等股本變動，標「中斷」。股價資料起點以前的除息不在範圍內。殖利率是官方值：最近一個股利所屬年度的股利（現金加配股，配股用面額折算）÷ 今天收盤，股價下跌時殖利率會變高。' + DY1_NOTE;
const DVS_TITLE = '依除權息日歸年，從今年往前數每年都有除息或除權息的年數，今年還沒有就從去年數起；上市除權息那一年（官方表現金和配股拆不開）也算，純配股不算；本站除權息資料自 2021 年起，年數最多數到 2021 年；和個股頁「歷年股利」卡同一算法';
const DV_TITLE = '填息 = 除息後原始收盤回到除息前收盤；只看近 365 天最近一次，之後遇到除權、減資等股本變動就停止計算';
const m5Base = x => isNum(x.m5) && isNum(x.mb) ? x.mb - x.m5 : null;
// 第 157 輪 G157-6：族群條件的值 = 「分組:名稱」（「半導體」在類股與產業鏈都有），成分股用 latest.json 的 groups；網址或記住的族群不在名單時 grpOf 是 undefined
const GRP3 = { industry: '類股', chain: '產業鏈', concept: '概念股' };
const grpOf = v => { const [k, ...n] = String(v).split(':'); return Object.hasOwn(GRP3, k) ? App.latest.groups[k]?.find(g => g.name === n.join(':')) : undefined; };
const grpTxt = v => `${GRP3[v.split(':')[0]]}「${esc(v.slice(v.indexOf(':') + 1))}」`;
// opts：數字陣列或 [值, 文字]（下拉）、'num'（數字欄）、'grp'（族群下拉）；sw = 開關；val = 估值條件（受 xc 影響）
const SCREEN_CONDS = [
  { id: 'gp', g: '族群', label: '只看 {v}', opts: 'grp', def: 'industry:半導體', f: (x, v) => !!grpOf(v)?.codes.includes(x.code), title: '成分股和泡泡圖的類股、產業鏈、概念股相同（現在的名單），不含產業鏈的子類別' },
  { id: 'tv', g: '流動性', label: '成交額 ≥ {v} 億', opts: [0.5, 1, 3, 5, 10], def: 0.5, f: scrGe('tv') },
  { id: 'a20', g: '流動性', label: '20 日均成交額 ≥ {v} 億', opts: [0.5, 1, 3, 5], def: 1, f: scrGe('a20'), cols: ['a20'] },
  // 第 12 輪 B11：目前股數計算；null（沒有股數）不符合
  { id: 'mc', g: '流動性', label: '市值 ≥ {v} 億', opts: [50, 100, 500, 1000], def: 100, f: scrGe('mc'), cols: ['mc'], title: '收盤 × 目前發行股數' },
  // 第 200 輪 A200-1（R1173）：找小型股；沒有股數的不符合
  { id: 'mcl', g: '流動性', kw: '小型股', label: '市值 ≤ {v} 億', opts: [30, 50, 100], def: 50, f: (x, v) => isNum(x.mc) && x.mc <= v, cols: ['mc'], title: '收盤 × 目前發行股數；和「市值 ≥」一起勾選就是區間。小型股成交通常較少，可以和成交額一起勾選' },
  { id: 'to', g: '流動性', label: '週轉率 ≥ {v}%', opts: [1, 3, 5, 10], def: 3, f: scrGe('to'), cols: ['to'], title: '今日成交股數 ÷ 目前發行股數；增資、減資前後可能失真' },
  { id: 'cg', g: '價量', label: '收盤 ≥ {v} 元', opts: 'num', def: 10, f: scrGe('c'), title: '今日收盤（今日無成交用最後成交日的收盤）；和「收盤 ≤」一起勾選就是股價區間' },   // 第 88 輪 F87-5a（R433）
  { id: 'cl', g: '價量', label: '收盤 ≤ {v} 元', opts: 'num', def: 100, f: (x, v) => isNum(x.c) && x.c <= v, title: '今日收盤（今日無成交用最後成交日的收盤）；和「收盤 ≥」一起勾選就是股價區間' },
  { id: 'p', g: '價量', label: '今日漲幅 ≥ {v}%', opts: 'num', def: 3, f: scrGe('p') },
  { id: 'lm', g: '價量', label: '今日收在{v}', opts: [[1, '漲停價'], [-1, '跌停價']], def: 1, f: (x, v) => x.lm === v, title: '收盤等於當天的漲停價或跌停價（本站依參考價 ±10% 與升降單位推算，和官方家數偶爾差 1 檔，官方不含存託憑證）；新上市前 5 個交易日沒有漲跌幅限制、今日無成交，都不列入' },   // 第 50 輪 F50-1（R73）
  { id: 'r5', g: '價量', label: '5 日報酬 ≥ {v}%', opts: 'num', def: 10, f: scrGe('r5'), cols: ['r5'] },
  { id: 'r20', g: '價量', label: '20 日報酬 ≥ {v}%', opts: 'num', def: 10, f: scrGe('r20'), cols: ['r20'] },
  { id: 'r60', g: '價量', label: '60 日報酬 ≥ {v}%', opts: 'num', def: 20, f: scrGe('r60'), cols: ['r60'] },
  { id: 'ma', g: '價量', label: '均線 {v}', opts: [[1, '收盤 > MA20'], [2, '收盤 > MA60'], [3, '收盤 > MA20 > MA60'], [4, '今日剛站上 MA20']], def: 1, cols: ['b20', 'b60', 'u20'],
    title: '今日剛站上 MA20 = 今日收盤高於今日的 MA20，前一個交易日的收盤低於或等於那天的 MA20（還原價；今日無成交的不算）。只描述價格位置',   // 第 165 輪 A163-4（R963、R964）
    f: (x, v) => v === 4 ? x.u20 === 1 : v === 1 ? isNum(x.b20) && x.b20 > 0 : v === 2 ? isNum(x.b60) && x.b60 > 0 : isNum(x.b20) && isNum(x.b60) && x.b20 > 0 && x.b60 > x.b20 },
  { id: 'bx', g: '價量', label: 'MA20 乖離 ≤ {v}%', opts: 'num', def: 10, f: (x, v) => isNum(x.b20) && x.b20 <= v, cols: ['b20'] },
  { id: 'nh', g: '價量', label: '創 {v} 日新高', opts: [20, 60, 120, 240], def: 60, f: scrGe('nh'), cols: ['nh'] },
  { id: 'nl', g: '價量', label: '創 {v} 日新低', opts: [20, 60, 120, 240], def: 20, f: scrGe('nl'), cols: ['nl'] },
  { id: 'hd', g: '價量', label: '距 52 週高 ≤ {v}%', opts: 'num', def: 10, f: (x, v) => { const h = SCR_COLS.hd[1](x); return isNum(h) && h <= v; }, cols: ['hd'] },
  { id: 'vr', g: '價量', label: '量比 ≥ {v} 倍', opts: [1.5, 2, 3], def: 1.5, f: scrGe('vr'), cols: ['vr'] },
  { id: 'dtr', g: '價量', label: '當沖比率 ≥ {v}%', opts: [20, 40, 60], def: 40, f: scrGe('dtr'), cols: ['dtr', 'dtr20'], title: '最新當沖資料日的當沖成交股數 ÷ 當日成交股數；不在當沖名單 → 不符合；比例只描述成交結構' },
  { id: 'rs20', g: '價量', label: '20 日相對大盤 > {v} 百分點', opts: 'num', def: 0, f: (x, v) => isNum(x.rs20) && x.rs20 > v, cols: ['rs20'] },
  { id: 'rs60', g: '價量', label: '60 日相對大盤 > {v} 百分點', opts: 'num', def: 0, f: (x, v) => isNum(x.rs60) && x.rs60 > v, cols: ['rs60'] },
  // 第 18 輪 F18-2：KD(9,3,3)、RSI(14)（還原價）；急漲急跌時會大量出現，結果上方列全市場比例
  { id: 'kx', g: '技術', label: 'KD 黃金交叉（K < {v}）', opts: [20, 30, 50], def: 20, f: (x, v) => x.kx === 1 && isNum(x.k) && x.k < v, cols: ['k'], osc: 1,
    title: '今日 K 由下往上穿過 D，且 K 低於門檻；急跌期常一次出現上百檔' },
  { id: 'rl', g: '技術', label: 'RSI(14) ≤ {v}', opts: [20, 30], def: 30, f: (x, v) => isNum(x.rsi) && x.rsi <= v, cols: ['rsi'], osc: 1 },
  { id: 'ru', g: '技術', label: 'RSI(14) ≥ {v}', opts: [70, 80], def: 70, f: (x, v) => isNum(x.rsi) && x.rsi >= v, cols: ['rsi'], osc: 1 },
  { id: 's', g: '法人', label: '法人連買 ≥ {v} 日', opts: [3, 5, 10], def: 3, f: scrGe('s'), cols: ['s'] },
  { id: 'fs', g: '法人', label: '外資連買 ≥ {v} 日', opts: [3, 5, 10], def: 3, f: scrGe('fs'), cols: ['fs'] },
  { id: 'ts', g: '法人', label: '投信連買 ≥ {v} 日', opts: [3, 5, 10], def: 3, f: scrGe('ts'), cols: ['ts'] },
  { id: 'f5', g: '法人', label: '外資 5 日買超', sw: true, f: scrPos('f5'), cols: ['f5'] },
  { id: 't5', g: '法人', label: '投信 5 日買超', sw: true, f: scrPos('t5'), cols: ['t5'] },
  { id: 'n5', g: '法人', label: '法人 5 日買超', sw: true, f: scrPos('n5'), cols: ['n5'] },
  { id: 't5r', g: '法人', label: '投信 5 日買超 ≥ 成交額 {v}%', opts: [3, 5, 10], def: 5, title: '成交額 = 同一段 5 個交易日的合計',
    f: (x, v) => isNum(x.t5) && x.a5 > 0 && x.t5 >= x.a5 * v / 100, cols: ['t5r'] },
  { id: 'n5r', g: '法人', label: '法人 5 日買超 ≥ 成交額 {v}%', opts: [3, 5, 10], def: 3, title: '成交額 = 同一段 5 個交易日的合計',
    f: (x, v) => isNum(x.n5) && x.a5 > 0 && x.n5 >= x.a5 * v / 100, cols: ['n5r'] },
  { id: 'n20', g: '法人', label: '法人 20 日買超', sw: true, f: scrPos('n20'), cols: ['n20'] },
  { id: 'fh', g: '法人', label: '外資持股比率 ≥ {v}%', opts: [10, 30, 50], def: 30, f: scrGe('fh'), cols: ['fh'], title: '外資及陸資持有股數占發行股數的比例（官方值，資料日見頁頂）' },   // 第 88 輪 F87-5b（R434～R436）
  { id: 'kh', g: '法人', label: '持股超過 1,000 張比率 ≥ {v}%', opts: [50, 70, 90], def: 70, f: scrGe('kh'), cols: ['kh'], title: '集保股權分散表持股超過 1,000 張的股數占比（每週一次，資料日見頁頂）；含外資、法人、ETF 與公司大股東' },
  { id: 'kh4', g: '法人', label: '持股超過 1,000 張比率 4 週增加 ≥ {v} 百分點', opts: [0.5, 1, 2], def: 1, f: scrGe('kh4'), cols: ['kh', 'kh4'],
    title: '最新一週的比率 − 4 週前那一週的比率（兩個日期見結果上方），和個股頁籌碼分頁的「4週」相同。缺其中一週，或兩週的集保庫存合計相差 3% 以上（分割、減資、增資等，比率會自己跳動）寫「--」、不列入。只描述持股結構的變化' },   // 第 150 輪 C148-4（R816～R819）
  { id: 'm5d', g: '信用', label: '融資 5 日減少 ≥ {v}%', opts: [2, 5, 10], def: 2, f: (x, v) => { const b = m5Base(x); return b > 0 && -x.m5 / b * 100 >= v; }, cols: ['m5', 'm5p'] },
  { id: 'm5u', g: '信用', label: '融資 5 日增加 ≥ {v}%（5 日前 ≥ 1,000 張）', opts: [5, 10, 20], def: 10,
    f: (x, v) => { const b = m5Base(x); return isNum(b) && b >= MARGIN_BASE && x.m5 / b * 100 >= v; }, cols: ['m5', 'm5p'] },
  { id: 'sr', g: '信用', label: '券資比 ≥ {v}%（融資 ≥ 1,000 張）', opts: [10, 20, 30], def: 20, f: (x, v) => isNum(x.mb) && x.mb >= MARGIN_BASE && isNum(x.sr) && x.sr >= v, cols: ['sr'] },
  { id: 'mu', g: '信用', label: '融資使用率 ≥ {v}%', opts: [20, 30, 50], def: 30, f: scrGe('mu'), cols: ['mu'] },
  // 第 11 輪 B14：借券（null = 沒有借券資料或沒有股數 → 不符合）
  { id: 'lp', g: '信用', label: '借券占股本 ≥ {v}%', opts: [3, 5, 8], def: 5, f: scrGe('lp'), cols: ['lb', 'lp'], title: '借券賣出餘額 ÷ 目前發行股數；借券含避險、套利，不等於看空' },
  { id: 'l5', g: '信用', label: '借券 5 日增加 ≥ {v} 張', opts: [500, 1000, 5000], def: 1000, f: scrGe('l5'), cols: ['lb', 'l5'] },
  { id: 'ry', g: '基本面', label: '營收年增 ≥ {v}%', opts: [20, 30, 50], def: 30, f: scrGe('ry'), cols: ['ry'] },
  { id: 'rc', g: '基本面', label: '累計年增 ≥ {v}%', opts: [20, 30, 50], def: 30, f: scrGe('rc'), cols: ['rc'] },
  { id: 'rvn', g: '基本面', label: '這次收到營收', sw: true, f: x => !!x.rvn, cols: ['ry'], title: '最近一次收集才收到最新月營收的股票；多半在每月 1～10 日，其他日子通常是 0 檔。是本站收到的日子，不一定是公司公布日' },   // 第 236 輪 A236-2（R1299）
  { id: 'rh', g: '基本面', label: '營收創新高', sw: true, f: scrPos('rh'), cols: ['rh'], title: '和本站收錄的月份比，不是歷史新高；不到 25 個月的不計算' },
  { id: 'r3', g: '基本面', label: '連續 3 個月年增', sw: true, f: x => x.r3 === 1, cols: ['r3'] },
  // 第 10 輪 B5：季報（最新一季；null = 沒有季報、去年同季虧損、金融業的毛利率 → 不符合）
  { id: 'ey', g: '基本面', label: '單季 EPS 年增 ≥ {v}%', opts: [0, 20, 50], def: 20, f: scrGe('ey'), cols: ['eq', 'ey'], title: '最新一季單季 EPS 比去年同季；去年同季虧損或為 0 時不計算' },
  { id: 'gmy', g: '基本面', label: '毛利率年增 ≥ {v} 百分點', opts: [0, 1, 3], def: 0, f: scrGe('gmy'), cols: ['gm', 'gmy'], title: '單季毛利率比去年同季；金融業沒有毛利率，不列入' },
  { id: 'e4', g: '基本面', label: '近 4 季 EPS > 0', sw: true, f: scrPos('e4'), cols: ['e4'] },
  { id: 'eh', g: '基本面', label: '單季 EPS 創 {v} 季新高', opts: [4, 8], def: 4, f: scrGe('eh'), cols: ['eq', 'eh'], title: '最新一季單季 EPS 高於之前連續 N 季；包含虧損縮小、EPS 仍是負數的公司' },
  { id: 'ed', g: '基本面', label: '單季 EPS 比去年同季下滑', sw: true, f: x => isNum(x.eq) && isNum(x.eb) && x.eq < x.eb, cols: ['eq', 'eb', 'ey'], title: '最新一季單季 EPS 低於去年同季；包含虧損擴大的公司（年增無法計算，寫「--」）' },   // 第 208 輪 B208-2（R1205）
  { id: 'et', g: '基本面', label: '單季 EPS 轉盈', sw: true, f: epsTurn, cols: ['eq', 'eb'], title: '最新一季單季 EPS > 0，去年同季 ≤ 0（年增無法計算）' },
  // 第 52 輪 F52-5：資產負債表（最新一季；null = 資料不足、金融等業別的負債比 → 不符合）
  { id: 'roe', g: '基本面', label: 'ROE ≥ {v}%', opts: [10, 15, 20], def: 15, f: scrGe('roe'), cols: ['roe'], title: '最新一季的近 4 季 ROE（近 4 季淨利 ÷ 一年前同季底與本季底權益的平均）；含金融、保險等業別，這些業別的資本結構和一般業不同' },
  { id: 'dr', g: '基本面', label: '負債比 ≤ {v}%', opts: [30, 50, 70], def: 50, f: (x, v) => isNum(x.dr) && x.dr <= v, cols: ['dr'], title: '最新一季季底的負債總計 ÷ 資產總計；只計一般業，金融、保險等業別不列入' },
  { id: 'pe', g: '基本面', label: '0 < 本益比 ≤ {v}', opts: [10, 15, 20], def: 15, val: true, f: (x, v, st) => isNum(x.pe) && x.pe > 0 && x.pe <= v && valGuard(x, st), cols: ['pe'] },
  { id: 'dy', g: '基本面', label: '殖利率 ≥ {v}%', title: '官方殖利率；勾選排除股本變動時，殖利率看近 365 天：有除權、減資等使參考價變動 10% 以上的不列入', opts: [3, 4, 5, 6], def: 5, val: true, f: (x, v, st) => isNum(x.dy) && x.dy >= v && valGuard(x, st) && (!st.xc || x.dyk !== 2), cols: ['dy', 'dv', 'dvg'] },
  // 第 35 輪 F35-2：股利（近 365 天最近一次除息或除權息；null = 沒有 → 不符合）
  { id: 'dvk', g: '基本面', label: '近一年有現金配息', sw: true, f: x => x.dvk >= 1, cols: ['dv'], title: '近 365 天有除息或除權息；純配股不算' },
  { id: 'dvs', g: '基本面', label: '連續有現金股利 ≥ {v} 年', opts: [3, 5], def: 3, f: scrGe('dvs'), cols: ['dvs', 'dv'], title: DVS_TITLE },   // 第 92 輪 F92-1（R465～R467）
  { id: 'dv5', g: '基本面', label: '近 5 年現金股利最少的一年 ≥ 最多的 {v}%', opts: [50, 70], def: 70, f: (x, v) => !!x.dv5 && x.dv5[0] * 100 >= x.dv5[1] * v - 1e-9, cols: ['dv5'], title: '「連續有現金股利」只看有沒有發，這一項看金額差多少，符合的一定連續 5 年以上。年度依除權息日；今年的次數還不到去年時，從去年往前算 5 年。面額變更前的金額已換成目前的每股，配股、減資不換算。有一年沒發，或上市除權息的官方表拆不出現金的，寫「--」、不列入。金額逐年增加很多的，也會不符合' },   // 第 140 輪 F139-5（R709～R711）
  { id: 'dvf', g: '基本面', label: '最近一次已填息', sw: true, f: x => isNum(x.dvn), cols: ['dv'], title: DV_TITLE },
  { id: 'dvu', g: '基本面', label: '最近一次尚未填息', sw: true, f: x => !!x.dvd && !isNum(x.dvn) && !x.dvx, cols: ['dv', 'dvg'], title: DV_TITLE },
  { id: 'dvr', g: '基本面', label: '近 {v} 天內除息', opts: [30, 60, 90], def: 60, f: (x, v) => isNum(x.dva) && x.dva <= v, cols: ['dv'] },
  { id: 'nxd', g: '基本面', label: '{v} 天內將除息', opts: [7, 14, 30], def: 14, f: (x, v) => isNum(x.nxa) && x.nxa <= v, cols: ['nx'], title: '證交所、櫃買中心除權除息預告表中，資料日之後的下一次除息或除權息；天數從今天算，為日曆天；只有除權（多為現金增資）的不算；以公司公告為準' },   // 第 49 輪 F47-12（R71）
  { id: 'mnd', g: '基本面', label: '近 {v} 天有重大訊息', opts: [1, 3, 7], def: 3, f: (x, v) => isNum(x.mna) && x.mna < v, cols: ['mn'], title: '公開資訊觀測站的重大訊息（含更正、補充，不分類）；天數為日曆天，以本站最新一個交易日的發言日為終點（同今日頁重大訊息卡），1 天 = 只看那一天；官方當天的公告隔天才收到；本站沒收到的日子不會算入' },   // 第 56 輪 F56-4（R127～R130）
  { id: 'lyr', g: '基本面', label: '上市（櫃）未滿 {v} 年', opts: [1, 2, 3, 5], def: 1, f: (x, v) => isNum(x.ly) && x.ly < v, cols: ['ld'], title: '官方上市、上櫃日期（目前所在市場）；轉換市場（例如櫃轉市）以轉換後的日期起算；滿幾年以選股資料日計算，算法同個股頁公司資料卡' },   // 第 60 輪 F60-1（R167～R169）
  { id: 'pb', g: '基本面', label: '淨值比 ≤ {v}', opts: [1, 1.5, 2], def: 1, val: true, f: (x, v, st) => isNum(x.pb) && x.pb > 0 && x.pb <= v && valGuard(x, st), cols: ['pb'] },
  { id: 'pbp', g: '基本面', label: '淨值比一年位置 ≤ {v}%', opts: [10, 20, 30], def: 20, val: true, title: '近 242 個交易日中，淨值比小於或等於今天的天數比例',
    f: (x, v, st) => isNum(x.pbp) && x.pbp <= v && valGuard(x, st), cols: ['pb', 'pbp'] },
  { id: 'mk', g: '排除', label: '只看 {v}', opts: [[1, '上市'], [2, '上櫃']], def: 1, f: (x, v) => x.m === (v === 1 ? 'TWSE' : 'TPEx') },
  { id: 'xd', g: '排除', label: '排除處置股（含即將處置）', sw: true, f: x => !x.dsp },
  { id: 'xn', g: '排除', label: '排除今日無成交', sw: true, f: x => !x.nt },
  { id: 'xt', g: '排除', label: '排除注意股', sw: true, f: x => !x.ntc },
  { id: 'xc', g: '排除', label: '估值條件排除 90 天內股本變動', sw: true, f: null, n: x => x.cap === 1 },   // 不單獨篩選
  { id: 'xm', g: '排除', label: '排除停資停券（註記 O、X）', title: 'O = 停止融資、X = 停止融券；不在融資融券清單的股票（例如剛上市）沒有註記，不會排除', sw: true, f: x => !(x.mnt && /[OX]/.test(x.mnt)) },
];
// 第 68 輪 F68-1：選股條件對應的名詞（#/help/代號）；結果上方列出已選條件的名詞
const SCR_NOTE = '各條件的算法與限制（還原價、法人金額、營收、季報、ROE、信用、股利）';   // 第 158 輪 H158-6
const SCR_HELP = { to: 'to', lm: 'lm', r5: 'adj', r20: 'adj', r60: 'adj', ma: 'bias', bx: 'bias', nh: 'nh', nl: 'nh', hd: 'w52', vr: 'vr', dtr: 'dtr', rs20: 'rs', rs60: 'rs', kx: 'kd', rl: 'rsi', ru: 'rsi',
  s: 'inst', fs: 'inst', ts: 'inst', f5: 'inst', t5: 'inst', n5: 'inst', t5r: 'inst', n5r: 'inst', n20: 'inst', fh: 'fh', kh: 'big', kh4: 'big', m5d: 'margin', m5u: 'margin', sr: 'sr', mu: 'mu', lp: 'sbl', l5: 'sbl',
  ry: 'rev', rc: 'rev', rh: 'rev', r3: 'rev', rvn: 'rev', ey: 'eps', gmy: 'rev', e4: 'eps', eh: 'eps', ed: 'eps', et: 'eps', roe: 'roe', dr: 'roe', pe: 'pe', dy: 'dy', dvk: 'exd', dvf: 'fill', dvu: 'fill', dvr: 'exd', dvs: 'dvs',
  nxd: 'nx', mnd: 'mn', pb: 'pb', pbp: 'pos', xd: 'alert', xt: 'alert', tv: 'tv', a20: 'tv', mc: 'mc', mcl: 'mc', p: 'lm', lyr: 'ld', xc: 'cchg', xm: 'mstop' };
// 第 158 輪 H158-5（R941）：門檻欄位給報讀軟體的名稱，把 ≥、≤ 念成「以上、以下」
const scrAria = c => c.label.replace(/^0 < /, '大於 0 的').replace(/([≥≤<>]) ([^≥≤<>{（]*?)(\{v\}|[\d,]+) ?(%|百分點|[億元倍日年張])?/g, (_, o, m, v, u = '') =>
  (v = v === '{v}' ? '幾' : v + ' ', o === '≥' ? m + v + u + '以上' : o === '≤' ? m + v + u + '以下' : m + (o === '>' ? '超過' : '低於') + v + u))
  .replace('{v}', c.opts === 'grp' ? '哪個族群' : Array.isArray(c.opts[0]) ? '哪一種' : '幾');
const SCREEN_GROUPS = ['族群', '流動性', '價量', '技術', '法人', '信用', '基本面', '排除'];
// [id, 按鈕, 條件]；套用時取代全部條件並加上 xd、xn、xc；r1、r2 為參考組（風險檢查）
const SCREEN_PRESETS = [
  ['1', '法人連買＋營收創新高', 's=3&rh=1&tv=0.5'], ['2', '投信認養', 'ts=3&t5=1&t5r=5&tv=0.5'], ['3', '帶量突破', 'nh=60&vr=1.5&tv=1'],
  ['4', '多頭排列＋相對強勢', 'ma=3&rs20=0&f5=1&tv=3'], ['5', '價值高息', 'pe=15&dy=5&tv=0.5'], ['6', '營收高成長', 'ry=30&rc=30&rh=1&tv=1'],
  ['7', '籌碼換手', 'n5r=3&m5d=2&ma=1&tv=0.5'], ['8', '財報優於去年', 'ey=20&gmy=0&tv=0.5'],
  ['9', '每年配息、金額穩定', 'dvs=5&dv5=70&tv=0.5'],   // 第 140 輪 F139-5（R711）
  ['r1', '融資追價', 'm5u=10&r5=10&tv=0.5'], ['r2', '軋空觀察', 'sr=20&ma=1&tv=0.5'], ['r3', '本益比低但 EPS 下滑', 'pe=15&ed=1&tv=0.5'],
];
const SCREEN_DEFAULT = { xd: 1, xn: 1, xc: 1, o: 'tv' };
// 條件狀態 = {條件 id: 門檻, o: 排序欄, od: 'a' 遞增／'d' 遞減（省略 = 預設方向）, ps: 套用中的預設}
// 第 18 輪 F18-2：選了 KD、RSI 條件時，列今日全市場符合的檔數與比例（分母 = 有 K 或 RSI 值的股票），看得出是不是急漲急跌期
function oscShare(conds, X, cnt, st) {
  const cs = conds.filter(c => c.osc);
  if (!cs.length) return '';
  const base = X.filter(x => isNum(x.k) || isNum(x.rsi)).length;
  return `<div class="flow-note">今日全市場：${cs.map(c => { const n = cnt(c);
    return `${c.label.replace('{v}', fmt(st[c.id]))} ${fmt(n)} 檔（${base ? fmt(n / base * 100, 1) : '--'}%）`; }).join('、')}。` +
    'KD、RSI 在急漲急跌時會大量同時出現；比例比平常高很多時，多半是整體市場的波動，不是個股訊號</div>';
}
function scrParse(q) {
  const st = {};
  for (const [k, v] of new URLSearchParams(q)) {
    if (k === 'gp') st[k] = v;
    else if (SCREEN_CONDS.some(c => c.id === k)) { if (v !== '' && !isNaN(v)) st[k] = Number(v); }
    else if (k === 'o' || k === 'ps' || (k === 'od' && (v === 'a' || v === 'd'))) st[k] = v;
  }
  return st;
}
const scrQuery = st => [...SCREEN_CONDS.map(c => c.id), 'o', 'od', 'ps'].filter(k => k in st).map(k => `${k}=${encodeURIComponent(st[k])}`).join('&');

// 第 108 輪 F104-10（R517）：篩選框比對條件名稱、分組與文字選項（例如「漲停價」），寫法同頂端搜尋
const scrFind = (c, q) => { const s = App.norm([c.g, c.kw || '', c.label.replace('{v}', ''), ...(Array.isArray(c.opts) ? c.opts.map(o => o[1] || '') : c.opts === 'grp' && App.latest ? Object.entries(GRP3).flatMap(([k, t]) => [t, ...App.latest.groups[k].map(g => g.name)]) : [])].join('|')); return q.trim().split(/\s+/).every(w => s.includes(App.norm(w))); };

// 第 150 輪 C148-5（R820～R823）：同一組條件上次（較早的資料日）看到的名單 [資料日, '代號,代號…']，沒有就是 undefined；這次的一併存起來。
// tw.scrSeen = {條件（不含排序）: [這個資料日最後看到的, 較早那次的]}，只存在這個瀏覽器。資料日比存的舊就不寫。最多 20 組，超過時先丟只看過一個資料日的，再丟最久沒看的
function scrSeen(key, d, codes) {
  let M; try { M = JSON.parse(localStore('scrSeen', null)) || {}; } catch (e) { M = {}; }
  if (typeof M !== 'object' || Array.isArray(M)) M = {};                               // QA150-1：格式不對當作沒有紀錄
  const r = (Array.isArray(M[key]) ? M[key] : []).filter(x => typeof x?.[0] === 'string' && typeof x[1] === 'string'), was = r.find(x => x[0] < d);
  if (r[0]?.[0] > d) return was;
  delete M[key];
  M[key] = [[d, codes.join()], ...(was ? [was] : [])];
  const ks = Object.keys(M);
  if (ks.length > 20) delete M[ks.find(k => k !== key && !(M[k]?.length > 1)) || ks[0]];
  localStore('scrSeen', null, JSON.stringify(M));
  return was;
}

// 第 165 輪 A163-5（R965～R967）：最近用過的條件（tw.scrSeen 由新到舊，最多 5 組），key = 現在這一組。
// 略過預設鈕、已經找不到的族群，以及同一個資料日裡是後來某一組的一部分、或只差數字門檻的（邊勾邊調的中間步驟，QA165-1）
function scrRecent(key) {
  let M; try { M = JSON.parse(localStore('scrSeen', null)) || {}; } catch (e) { M = {}; }
  const K = Object.keys(M).reverse(), day = k => M[k]?.[0]?.[0], set = s => s.split('&').sort().join('&'), P = SCREEN_PRESETS.map(p => set(p[2] + '&xd=1&xn=1&xc=1'));
  const U = K.filter(k => !P.includes(set(k))), nk = k => k.split('&').map(x => { const c = x.split('=')[0]; return SCREEN_CONDS.find(o => o.id === c)?.opts === 'num' ? c : x; }).sort().join('&');
  return U.filter((k, i) => k !== key && !U.slice(0, i).some(j => day(j) === day(k) && (nk(j) === nk(k) || k.split('&').every(x => j.split('&').includes(x)))))
    .map(scrParse).filter(s => SCREEN_CONDS.some(c => c.id in s && c.g !== '排除') && (!('gp' in s) || grpOf(s.gp))).slice(0, 5);
}

async function renderScreen(q) {
  const S = await loadScreen(), L = App.latest;
  if (!S) {
    $('#view').innerHTML = `<section class="sec"><div class="sec-h">${modeSeg('screen')}</div>
      ${failHTML(App.screenErr)}</section>`;
    onModeSeg();
    return;
  }
  let st;
  if (q.startsWith('?')) st = scrParse(q.slice(1));                  // 網址有條件：只用網址的條件（不和預設合併）
  else { try { st = JSON.parse(localStore('screen', 'null')); } catch (e) { st = null; } }
  if (!st || typeof st !== 'object') st = { ...SCREEN_DEFAULT };
  const lost = 'gp' in st && !grpOf(st.gp);                          // 第 157 輪 G157-6：族群改名或網址不完整
  if (lost) delete st.gp;
  let open = App.scrOpen ?? matchMedia('(min-width:721px)').matches;  // 桌面預設展開、手機收合；QA121-2：這次瀏覽記住，返回時版面高度相同，捲動位置才對得上
  const k0 = SCREEN_CONDS.filter(c => c.id in st).map(c => c.id + '=' + st[c.id]).join('&');   // QA165-2：從別頁帶別的條件進來就不沿用篩選字
  let [fq, fOn] = App.scrF?.[2] === k0 ? App.scrF : ['', false];                             // 第 108 輪 F104-10：條件篩選字、只看已勾選（只影響顯示，不改條件）；第 165 輪 A163-2（R961）：這次瀏覽記住，理由同 App.scrOpen
  const X = screenRows(), M = revMonth();
  const lag = [['借券', Object.entries(S.sd || {})], ['當沖', Object.entries(S.dtd || {}).map(([m, x]) => [m, x[0]])], ['本益比、殖利率', (L.status?.datasets || []).filter(x => /^pe\./.test(x.k) && x.d).map(x => [x.k.slice(3), x.d])]];   // [項目, [[市場, 資料日]]]；第 212 輪 B212-3（R1229）加本益比，淨值比同一份
  const notes = [S.d !== L.date || S.fd !== L.flow_date
    ? `<div class="flow-note">選股資料（行情 ${md(S.d)}）與網站資料（${md(L.date)}）不同步${atHome() ? '，請在收集資料的電腦執行 python3 -m twstock export' : ''}</div>` : '',
    flowNote(),
    ...[...new Set(Object.values(S.md).filter(d => d < S.d))].map(d => `<div class="flow-note">融資融券尚未更新：信用條件與欄位為 ${md(d)} 的資料</div>`),
    // 第 194 輪 B194-2（R1145）：借券晚上 8 點半後才更新，當沖也可能晚一天
    ...lag.flatMap(([t, x]) => [...new Set(x.map(([, d]) => d).filter(d => d < S.d))].map(d => { const m = x.filter(y => y[1] === d), n = (m.length < x.length ? (m[0][0] === 'TWSE' ? '上市' : '上櫃') : '') + t; return `<div class="flow-note">${n}尚未更新：${n}條件與欄位為 ${md(d)} 的資料</div>`; }))].join('');
  const save = () => localStore('screen', null, JSON.stringify(st));
  const pass = (c, x) => !c.f || c.f(x, st[c.id], st);

  const draw = () => {
    history.replaceState(null, '', '#/rank/screen?' + scrQuery(st));
    const conds = SCREEN_CONDS.filter(c => c.id in st);
    const hits = X.filter(x => conds.every(c => pass(c, x)));
    const cols = [...new Set(conds.flatMap(c => c.cols || []))];
    const o = st.o && (st.o === 'p' || st.o === 'tv' || SCR_COLS[st.o]) ? st.o : 'tv';
    if (SCR_COLS[o] && !cols.includes(o)) cols.push(o);              // 第 165 輪 A163-3（R962）：取消條件後仍照那一欄排時，欄位留著
    const get = o === 'p' || o === 'tv' ? x => x[o] : SCR_COLS[o][1];
    const dir = st.od === 'a' ? 1 : st.od === 'd' ? -1 : SCR_COLS[o]?.[3] || -1;
    const vals = new Map(hits.map(x => [x, get(x)]));
    hits.sort((a, b) => { const va = vals.get(a), vb = vals.get(b);
      return (!isNum(va)) - (!isNum(vb)) || (isNum(va) && isNum(vb) ? dir * (va - vb) : 0) || (b.tv ?? 0) - (a.tv ?? 0); });
    // 第 150 輪 C148-5（R824）：和上次的名單比；只有排除條件時不比
    const key = conds.map(c => c.id + '=' + st[c.id]).join('&'), codes = hits.map(x => x.code);
    const was = conds.some(c => c.g !== '排除') ? scrSeen(key, S.d, codes) : null, old = new Set(was?.[1].split(',').filter(Boolean));
    const nw = new Set(was ? codes.filter(c => !old.has(c)) : []), left = [...old].filter(c => !codes.includes(c));
    if (App.scrNew !== key) App.scrNew = null;                      // QA151-2：換過條件就取消，改回來也不會自己恢復
    const nOn = App.scrNew === key && nw.size > 0, list = nOn ? hits.filter(x => nw.has(x.code)) : hits;
    const oName = o === 'p' ? '漲跌' : o === 'tv' ? '成交額' : o === 'ry' && M ? `營收年增（${mon(M)}）` : SCR_COLS[o][0];
    const cnt = c => {                                              // 單獨符合（排除類為排除檔數）；目前門檻、對全體計算
      const v = c.id in st ? st[c.id] : c.def, m = X.cnt || (X.cnt = {}), key = `${c.id}=${v}=${!!st.xc}`;
      // 第 224 輪 B223-2（R1255）：同一份資料算過的記住，改一個條件不用 70 多個全部重算；條件函式用到 st 的只有 xc，之後用到別的欄位要加進 key
      return m[key] ?? (m[key] = c.n ? X.filter(c.n).length : c.g === '排除' ? X.filter(x => !c.f(x, v, st)).length : X.filter(x => c.f(x, v, st)).length);
    };
    const ctl = c => {
      const v = c.id in st ? st[c.id] : c.def;
      if (c.sw) return '';
      if (c.opts === 'num') return `<input type="number" step="any" data-v="${c.id}" aria-label="${scrAria(c)}" value="${v}">`;
      if (c.opts === 'grp') return `<select class="sel" data-v="gp" aria-label="${scrAria(c)}" style="max-width:100%">${Object.entries(GRP3).map(([k, t]) => `<optgroup label="${t}">${[...L.groups[k]].sort((a, b) => a.name.localeCompare(b.name, 'zh-TW')).map(g =>
        `<option value="${esc(k + ':' + g.name)}"${k + ':' + g.name === v ? ' selected' : ''}>${esc(g.name)}（${t}）</option>`).join('')}</optgroup>`).join('')}</select>`;
      return `<select class="sel" data-v="${c.id}" aria-label="${scrAria(c)}">${c.opts.map(x => { const [ov, ol] = Array.isArray(x) ? x : [x, x];
        return `<option value="${ov}"${ov === v ? ' selected' : ''}>${ol}</option>`; }).join('')}</select>`;
    };
    const nEnd = X.filter(x => x.dsp && x.dsp[1] < L.nd).length;        // 第 150 輪 C148-6：處置最後一天
    const condHTML = c => { const [pre, post = ''] = c.label.split('{v}');
      return `<label class="scr-c"${c.title ? ` title="${c.title}"` : ''}><input type="checkbox" data-c="${c.id}"${c.id in st ? ' checked' : ''}>${pre}${ctl(c)}${post}` +
        `<span class="scr-n">${c.g === '排除' ? '排除' : '單獨'} ${fmt(cnt(c))}${c.id === 'xd' && nEnd ? `（${nEnd} 檔最後一天）` : ''}</span></label>`; };
    // 第 27 輪 D27-03：條件與排除分開計數；收合時列出已選條件（可按 ✕ 移除）
    const nx = conds.filter(c => c.g === '排除').length, cTxt = (c, s = st) => { const v = s[c.id], o = Array.isArray(c.opts) && c.opts.find(x => Array.isArray(x) && x[0] === v);
      return c.label.replace('{v}', c.id === 'gp' ? grpTxt(v) : o ? o[1] : v.toLocaleString('zh-TW')); };
    // 第 196 輪 A196-3（R1157）：沒有結果時，實際算拿掉哪一個條件會有幾檔（最多列 3 個）
    const less = () => { const r = conds.map(c => { const s = { ...st, [c.id]: undefined }; return [cTxt(c), X.filter(x => conds.every(k => k === c || !k.f || k.f(x, st[k.id], s))).length]; }).filter(a => a[1]).sort((a, b) => b[1] - a[1]).slice(0, 3);
      return conds.length < 2 ? '沒有符合這個條件的股票。' : `沒有同時符合所有條件的股票。${r.length ? `拿掉其中一個條件時：${r.map(a => `「${esc(a[0])}」${fmt(a[1])} 檔`).join('、')}。` : '只拿掉一個條件仍然沒有，要拿掉兩個以上。'}`; };
    const tags = conds.filter(c => c.g !== '排除').map(c => `<button class="chip" data-x="${c.id}" aria-label="移除條件">${cTxt(c)} ✕</button>`).join('');
    const rec = scrRecent(key), recTxt = s => SCREEN_CONDS.filter(c => c.id in s && !(c.id in SCREEN_DEFAULT)).map(c => cTxt(c, s)).join('、') + (['xd', 'xn', 'xc'].every(k => k in s) ? '' : '（預設的排除沒有全開）');
    const chip = ([id, name], ref) => `<button class="chip${ref ? ' ref' : ''}${st.ps === id ? ' on' : ''}" data-ps="${id}"${ref ? ' title="風險檢查，不是買賣訊號"' : ''}>${name}</button>`;
    $('#view').innerHTML = `<section class="sec">
      <div class="sec-h">${modeSeg('screen')}</div>
      <div class="muted small">${scrDates(S, L, lag)}｜營收 ${Object.entries(S.rmd).sort((a, b) => b[0].localeCompare(a[0])).map(([k, n]) => `${mon(k)} ${fmt(n)} 檔`).join('、') || '--'}${revMixed(S) ? '（每月 1～10 日為公布期間，各股月份不同）' : ''}｜季報 ${Object.entries(S.fqd || {}).sort((a, b) => b[0].localeCompare(a[0])).map(([k, n]) => `${k.slice(0, 4) === S.d.slice(0, 4) ? '' : k.slice(0, 4) + ' '}Q${Number(k.slice(4))} ${fmt(n)} 檔`).join('、') || '--'}${finMixed(S) ? '（財報公布期間，各股季別不同）' : ''}</div>
      <div style="margin-top:8px">${lost && !('gp' in st) ? '<div class="flow-note">找不到指定的族群，這次沒有用族群篩選</div>' : ''}${notes}</div>
      <div class="sec-h" style="margin:8px 0 0;gap:6px"><span class="muted small">預設：</span>${SCREEN_PRESETS.filter(p => p[0][0] !== 'r').map(p => chip(p)).join('')}
        <span class="muted small">參考：</span>${SCREEN_PRESETS.filter(p => p[0][0] === 'r').map(p => chip(p, true)).join('')}</div>
      ${rec.length ? `<details class="small" id="scrRec"${App.scrRec ? ' open' : ''} style="margin-top:8px"><summary>最近用過的條件 ${rec.length} 組</summary>${rec.map((s, i) => `<div style="margin-top:6px"><button class="chip" data-rc="${i}" style="border-radius:12px;text-align:left">${recTxt(s)}</button></div>`).join('')}
        <div class="muted" style="margin-top:6px"><button class="chip" id="scrRecX">清除</button> 只存在這個瀏覽器；清除後，「和上次的名單比」也會重新開始</div></details>` : ''}
      <details class="scr-panel card"${open ? ' open' : ''}><summary>條件 ${conds.length - nx} 個${nx ? `＋排除 ${nx} 個` : ''}<span class="scr-o">　加條件 ▾</span>
        <button class="chip scr-go" id="scrGo">符合 ${fmt(hits.length)} 檔 ↓</button> <button class="chip" id="scrClear">重設</button> <button class="chip" id="scrCopy">複製條件連結</button>${tags ? `<div class="scr-tags">${tags}</div>` : ''}</summary>
        <div class="scr-f"><input id="scrQ" class="sel" type="search" placeholder="篩選條件名稱" aria-label="篩選條件名稱" value="${esc(fq)}"><button class="chip" type="button" id="scrOn">只看已勾選</button></div>
        <div class="muted small" id="scrNo" role="status"></div>
        ${SCREEN_GROUPS.map(g => `<div class="scr-grp"><b>${g}</b><div>${SCREEN_CONDS.filter(c => c.g === g).map(condHTML).join('')}</div></div>`).join('')}
      </details>
      ${oscShare(conds, X, cnt, st)}
      ${'rc' in st ? '<div class="flow-note">累計年增：用官方公布的累計營收計算；沒有收錄官方累計的股票由各月營收加總，公司重編過去年營收的月份用官方年增反推，無法反推、或去年累計是 0 或負數的寫「--」，不會符合這個條件</div>' : ''}
      ${'kh4' in st ? `<div class="flow-note">千張比率的 4 週增減：${S.shd4 ? `${md(S.shd)} 和 ${md(S.shd4)} 比` : '本站沒有 4 週前那一週的資料，這次沒有股票符合'}。兩週的集保庫存合計相差 3% 以上（分割、減資、增資等）的不列入</div>` : ''}
      ${(u => u.length ? `<div class="muted small" style="margin-top:8px">名詞說明：${u.map(i => `<a href="#/help/${i}" style="color:var(--blue)">${HELP.flatMap(g => g[2]).find(x => x[0] === i)[1]}</a>`).join('　')}</div>` : '')([...new Set(conds.map(c => SCR_HELP[c.id]).filter(Boolean))])}
      <div class="sec-h" id="scrRes" style="margin:8px 0"><h2>符合 ${fmt(hits.length)} 檔</h2>${list.length > 100 ? `<span class="muted small">依「${oName}」排序顯示前 100 檔</span>` : ''}${list.length > 1 ? `<a class="chip" href="#/compare/${list.slice(0, 4).map(x => x.code).join(',')}">比較${list.length > 4 ? '前 4 檔' : ''} →</a>` : ''}</div>
      ${was ? `<div class="small" id="scrDiff" style="margin-bottom:8px">和上次 ${md(was[0])} 的名單比：新進 ${fmt(nw.size)} 檔${nw.size ? ` <button class="chip${nOn ? ' on' : ''}" id="scrNew" aria-pressed="${nOn}">只看新進</button>` : ''}
        ${left.length ? `<details style="margin-top:4px"><summary>不在這次名單的 ${fmt(left.length)} 檔</summary>${left.map(c => `<a href="#/stock/${c}" style="color:var(--blue)">${esc((L.stocks[c] || L.gone?.[c])?.n || c)}</a>`).join('、')}<div class="muted">上次 = 這個瀏覽器較早的資料日最後一次用相同條件看到的名單。不在名單可能是數字變了，也可能是停牌、無成交或進入處置。</div></details>` : ''}</div>` : ''}
      <div class="card">${hits.length ? screenTable(list.slice(0, 100), cols, { sort: o, dir, cap: conds.some(c => c.val), nw })
        : `<div class="empty">${less()}</div>`}</div>
      <div class="muted small" style="margin-top:6px">篩選結果只是條件的機械比對，不是投資建議。本益比、殖利率、淨值比為官方值，90 天內因除權、減資等使參考價變動 10% 以上的，官方值可能尚未調整，預設排除。殖利率改看近一年。${noteHTML(SCR_NOTE, `股本變動後，核對官方淨值比和每股權益、確認官方值已調整的不排除；滿 90 天還沒換算的，排除到 180 天。報酬、乖離、均線、新高新低、KD、RSI 都用還原價格（除權息、減資、面額變更不會造成跳動）；今日剛站上 MA20 = 今日收盤高於今日的 MA20，前一個交易日的收盤低於或等於那天的 MA20；「站上MA20(日)」從那天算第 1 日；量比 = 今日成交額 ÷ 前 20 個交易日平均（無成交日以 0 計），不受面額變更影響。法人金額為張數 × 收盤估算，不含 ETF；投信買超會受主動 ETF 申購影響（申購的資金會被動地用來增加持股，個股頁「主動 ETF 持有」卡列出已收主動 ETF 占投信買超的張數）。營收條件以各股最新公布的月份判斷：每月 1～10 日是公布期間，已公布的公司當天就換成新月份，各股月份不同（營收欄會標出和欄名不同的月份）。單季 EPS 創新高包含虧損縮小、EPS 仍是負數的公司。單季 EPS 下的「營業虧損」= 那一季營業利益是負數，獲利來自本業以外。${CORE_NOTE}季報條件以各股最新一季判斷：單季 EPS 由累計相減，去年同季虧損時不計算年增，金融業沒有毛利率；財報公布期間各股季別不同（欄位會標出和欄名不同的季別）。ROE、負債比用和季報條件同一季的季底資產負債表：ROE = 近 4 季歸屬母公司淨利 ÷ 一年前同季底與本季底權益的平均，負債比 = 負債總計 ÷ 資產總計（只計一般業，金融、保險等業別不列入）；新上市沒有一年前同季權益的股票不計算 ROE。融資融券為張；融資增加率、券資比只計入融資 1,000 張以上的股票。${DV_NOTE}`)}</div></section>`;
    keyCol($(`#view th.sort[data-k="${o}"]`)?.cellIndex);
    if (cols.length && window.matchMedia?.('(max-width:720px)').matches) {   // 第 209 輪 B209-1（R1213）：手機先看條件欄，收盤、漲跌移到最後（依漲跌排序時漲跌留在名稱旁）
      const rows = [...($('#view th.sort')?.closest?.('table')?.rows || [])], mv = [...(rows[0]?.cells || [])].flatMap((c, j) => c.textContent === '收盤' || c.textContent === '漲跌' && o !== 'p' ? [j] : []);
      rows.forEach(r => r.append(...mv.map(j => r.cells[j]))); }
    const changed = () => { const { id, dataset: { c, v } } = document.activeElement; delete st.ps; save(); if (App.slow) return; draw();   // QA113-2：換頁移除輸入框時也會觸發 change，這時不能重畫
      $(id === 'scrQ' ? '#scrQ' : `#view .scr-c [data-${c ? 'c' : 'v'}="${c || v}"]`)?.focus({ preventScroll: true }); };   // 第 113 輪 D880：重畫後焦點留在原本的條件
    onModeSeg();
    $('#view').querySelectorAll('[data-ps]').forEach(b => b.addEventListener('click', () => {
      st = { ...scrParse(SCREEN_PRESETS.find(p => p[0] === b.dataset.ps)[2]), xd: 1, xn: 1, xc: 1, o: 'tv', ps: b.dataset.ps };
      fq = ''; fOn = false;                                                              // 第 192 輪 B192-5（R1132）
      open = App.scrOpen = false; save(); draw();                                        // 第 25 輪 D25-14：收合條件，結果緊接在預設鈕下方
    }));
    $('#view').querySelectorAll('[data-rc]').forEach(b => b.addEventListener('click', () => { fq = ''; fOn = false; st = { ...rec[b.dataset.rc], o: 'tv' }; App.scrOpen = open = App.scrRec = false; save(); draw(); }));   // 同預設鈕
    $('#scrRec')?.addEventListener('toggle', e => { App.scrRec = e.target.open; });   // 返回時版面高度相同
    $('#scrRecX')?.addEventListener('click', () => { localStore('scrSeen', null, '{}'); draw(); $('.scr-panel>summary').focus({ preventScroll: true }); });
    $('#view').querySelectorAll('[data-c]').forEach(el => el.addEventListener('change', () => {
      const c = SCREEN_CONDS.find(x => x.id === el.dataset.c);
      if (!el.checked) delete st[c.id];
      else { const v = $(`[data-v="${c.id}"]`)?.value; st[c.id] = c.sw ? 1 : c.id === 'gp' ? v : v !== undefined && v !== '' && !isNaN(v) ? Number(v) : c.def; }
      changed();
    }));
    $('#view').querySelectorAll('[data-v]').forEach(el => el.addEventListener('change', () => {
      if (el.dataset.v !== 'gp' && (el.value === '' || isNaN(el.value))) return;
      st[el.dataset.v] = el.dataset.v === 'gp' ? el.value : Number(el.value);                              // 改門檻即啟用該條件
      if (!App.down || App.down === el) return changed();
      // 第 146 輪 F145-14（R785）：改了數字直接去點別的地方時，等這一下點完再重畫，不然按鈕會被換掉、點不到。已換頁或已重畫過（el 不在畫面上）就不用
      delete st.ps; save();
      if (App.slow) return;
      history.replaceState(null, '', '#/rank/screen?' + scrQuery(st));
      addEventListener('mouseup', () => setTimeout(() => { if (el.isConnected && !App.slow && location.hash.startsWith('#/rank/screen')) { open = det.open; changed(); } }), { once: true });
    }));
    $('#view').querySelectorAll('th.sort').forEach(el => el.addEventListener('click', () => {
      const k = el.dataset.k;
      if (k === o) st.od = dir === 1 ? 'd' : 'a';
      else { st.o = k; delete st.od; }
      save(); draw();
    }));
    const det = $('#view details.scr-panel');
    det.addEventListener('toggle', () => { open = App.scrOpen = det.open; });
    const filt = () => {
      App.scrF = [fq, fOn, key];
      const grps = [...det.querySelectorAll('.scr-grp')];
      det.querySelectorAll('[data-c]').forEach(el => { el.closest('.scr-c').hidden = (fOn && !el.checked) || !scrFind(SCREEN_CONDS.find(c => c.id === el.dataset.c), fq); });
      grps.forEach(g => { g.hidden = !g.querySelector('.scr-c:not([hidden])'); });
      $('#scrNo').textContent = grps.every(g => g.hidden) ? fOn && !fq.trim() ? '還沒有勾選條件' : '沒有符合篩選的條件' : '';
      $('#scrOn').classList.toggle('on', fOn); $('#scrOn').setAttribute('aria-pressed', fOn);
    };
    filt();
    $('#scrQ').addEventListener('input', e => { fq = e.target.value; filt(); });
    $('#scrOn').addEventListener('click', () => { fOn = !fOn; filt(); });
    $('#scrNew')?.addEventListener('click', () => { App.scrNew = nOn ? null : key; draw(); $('#scrNew').focus({ preventScroll: true }); });
    $('#scrGo').addEventListener('click', e => { e.preventDefault(); $('#scrRes').scrollIntoView(); });
    $('#view').querySelectorAll('[data-x]').forEach(b => b.addEventListener('click', e => { e.preventDefault(); delete st[b.dataset.x]; changed(); }));
    $('#scrClear').addEventListener('click', e => { e.preventDefault(); st = { ...SCREEN_DEFAULT }; fq = ''; fOn = false; save(); draw(); });   // P23：回到預設（保留共同排除）
    $('#scrCopy').addEventListener('click', e => {
      e.preventDefault();
      const say = t => { if ($('#scrCopy')) $('#scrCopy').textContent = t; };   // 按下後可能剛好重畫
      navigator.clipboard?.writeText(location.href.split('#')[0] + '#/rank/screen?' + scrQuery(st)).then(() => { say('已複製'); setTimeout(say, 1500, '複製條件連結'); })
        .catch(() => prompt('複製這個連結', location.href)) ?? prompt('複製這個連結', location.href);
    });
  };
  draw();
  $('#view').addEventListener('click', onRowClick);
}

// ─── ETF（E1）：與股票完全分開，不計入任何個股統計 ─────────
const ETF_SORT = [['tv', '成交額', -1], ['p+', '漲幅', -1], ['p-', '跌幅', 1], ['m1', '融資增減', -1], ['s1', '融券增減', -1],
  ['l1+', '借券增加', -1], ['l1-', '借券減少', 1], ['lb', '借券餘額', -1],     // 第 12 輪 ETF-借券
  ['sz', '規模', -1], ['hn', '受益人數', -1], ['hn4+', '人數增加', -1], ['hn4-', '人數減少', 1],   // 第 188 輪 A188-1
                                                              // 第 155 輪 E154-2
  ['r20', '含息 20 日', -1], ['r60', '含息 60 日', -1], ['ry', '含息今年以來', -1], ['rw', '含息 52 週', -1],   // 第 46 輪 F46-3
  ['dvr', '配息率', -1], ['dvk', '配息次數', -1], ['dva', '最近除息', 1], ['dvq', '最近配息減少', 1]];                                  // 第 36 輪 F36-3
// 第 36 輪 F36-3：ETF 配息欄。dvr 配息率 = 近一年配息 ÷ 收盤（%）；dva 除息至今天數（相對網站資料日，排序用）
const etfDiv = (r, d) => { r.dvr = r.dvc > 0 && r.c > 0 ? r.dvc / r.c * 100 : null; r.dva = r.dvd ? Math.round((Date.parse(d) - Date.parse(r.dvd)) / 864e5) : null; r.dvq = r.dvl ? r.dvl[1] / r.dvl[0] : null; return r; };   // dvq（第 190 輪）：這次 ÷ 上次
// 第 42 輪 F42-7：今天除息（有收盤、官方漲跌為空或 0、除息日是資料日；上市除息日官方漲跌記 0 不比價，QA42-01）的漲跌欄寫「除息」，tooltip 同個股頁
const EX_TIP = '除息日的開盤參考價扣掉配息，收盤減前一日收盤會含配息';
const etfPct = (r, d) => r.c != null && !r.p && r.dvd === d ? `<td class="num flat" title="${EX_TIP}">除息</td>`
  : `<td class="num ${cls(r.ch)}${r.rel ? ` rel" title="相對 ${md(r.rel)} 收盤（前一交易日無成交）` : ''}">${r.c == null ? '無成交' : sgn(r.p) + '%'}</td>`;   // 第 172 輪 U169-B1：rel 同 pctCell
const ETF_DIV_NOTE = '配息率 = 近一年（365 天）每單位配息合計 ÷ 今日收盤，用過去的配息，不代表未來；股價下跌時配息率會變高。最近除息的第二行：填息 = 除息當天起原始收盤回到除息前收盤，只看最近一次；上市 ETF 填息前遇到推測的其他價格調整（多為分割）標「中斷」。第三行「1.45 → 0.3 元」= 每單位配息，上次 → 這次（分割前的已換算）；這次少 20% 以上，而且去年同一季沒有配息、或也比去年同一季少才寫（月配的只和上次比）。除息資料來自證交所、櫃買中心的除息表。' +
  '「前三年平均的 N 倍」= 近一年配息 ÷ 再往前三年平均每年的配息，1.5 倍以上才寫；一年以 365 天計，從最近一次除息往回算，除息日前後差 20 天內算同一季，分割前的金額先換算；和「近一年配息」欄（資料日往前 365 天）的期間不完全相同，除息日前後幾天次數可能不同，相除會不一樣；第一年配息不滿一年的，倍數會偏大。「配息未滿三年」= 第一次配息到現在不到三年，不比較。';
// 第 140 輪 F139-4（R706、R708）：配息率下面的小字，ETF 列表、比較、個股頁共用；舊 latest.json 沒有 dvm 就不寫
const dvmTxt = r => r.y1 ? '' : r.dvm === null ? '配息未滿三年' : r.dvm >= 1.5 ? `前三年平均的 ${fmt(r.dvm, 1)} 倍` : '';
const dvmSub = r => dvmTxt(r) && `<span class="sub2" style="white-space:normal;max-width:72px;margin-left:auto${r.dvm ? ';color:var(--amber)" title="近一年配息是前三年平均每年配息的幾倍' : ''}">${dvmTxt(r).replace(' 倍', '&nbsp;倍')}</span>`;

// ETF 列（tr[data-etf]）→ ETF 個股頁；列內的「持股」小標（<a>）照舊連到持股頁。第 20 輪：ETF 列表與自選頁共用
const onEtfRow = e => { const tr = e.target.closest('tr[data-etf]'); if (tr && !e.target.closest('a,button')) location.hash = '#/stock/' + tr.dataset.etf; };

// 第 133 輪 F130-5（R660～R662）：ETF 類型，依代號結尾（官方沒有給分類）；主動式和其他類重疊，其餘四類不重疊、相加是全部
const ETF_KIND = [['all', '全部類型', /./], ['s', '股票與其他', /[^BCDLRU]$/], ['b', '債券', /[BCD]$/], ['lr', '槓桿／反向', /[LR]$/], ['u', '期貨', /U$/], ['act', '主動式', /[AD]$/]];
const ETF_KIND_NOTE = '類型依代號結尾判斷：B、C、D 為債券，L、R 為槓桿／反向，U 為期貨，其餘為股票與其他（含平衡型、不動產、黃金）；主動式（A、D）另外也列在股票或債券。';
const ETF_N = 50;   // 第 30 輪 D30-04：ETF 列表預設顯示的檔數（和排行一樣）
// 第 46 輪 F46-3：ETF 列表「表現」欄組（latest.json ETF 列的 r20、r60、ry、rw = 含息報酬 %，etfs.ix = 加權指數同期 %）
const EPF_COLS = [['r20', '20', '20 日'], ['r60', '60', '60 日'], ['ry', 'y', '今年以來'], ['rw', 'w', '52 週']];
const ETF_PF_NOTE = '含息報酬（%），算法同 ETF 個股頁「近期表現（含息）」：配息在除息日以參考價再投入，不含手續費與稅；「--」= 基準日時本站還沒有這檔的成交；今天無成交時用最後成交的收盤。加權指數是價格指數，不含股息；債券、海外、槓桿／反向、期貨 ETF 和加權指數比較的意義有限。';
function etfPerfHTML(list, ix) {
  const pct = v => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v) + '%'}</td>`;
  const line = EPF_COLS.filter(([, k]) => ix && ix[k] != null).map(([, k, l]) => `${l} ${sgn(ix[k])}%`).join('、');
  // 第 67 輪 F67-2（F51-延伸c）：加權報酬指數（含息）同期 = latest.ixr.pf 的 20、60、y、w（基準日同 etfs.ix）；ixr 不是今天或沒有 → 不輸出
  const X = App.latest.ixr, xr = X && X.d === App.latest.date ? EPF_COLS.map(([, k, l]) => [l, X.pf.find(r => String(r[0]) === k)?.[2]]).filter(([, v]) => v != null).map(([l, v]) => `${l} ${sgn(v)}%`).join('、') : '';
  return (line ? `<div class="muted small" style="margin-bottom:6px">加權指數同期：${line}（價格指數，不含股息）</div>` : '') +
    (xr ? `<div class="muted small" style="margin-bottom:6px">加權報酬指數（含息）同期：${xr}</div>` : '') +
    `<div class="card"><div class="tbl-wrap"><table class="tbl etf-tbl"><thead><tr><th>ETF</th><th>收盤</th>${EPF_COLS.map(c => `<th>${c[2]}</th>`).join('')}</tr></thead><tbody>` +
    list.map(([c, r]) => `<tr data-etf="${c}"><td class="nm"><b>${esc(r.n)}</b><span>${c} ${r.m === 'TWSE' ? '上市' : '上櫃'}</span>${holdTag(c)}</td>
      ${r.c == null ? '<td class="num flat">無成交</td>' : `<td class="num ${cls(r.ch)}">${pfmt(r.c)}</td>`}${EPF_COLS.map(([k]) => pct(r[k])).join('')}</tr>`).join('') +
    '</tbody></table></div></div>';
}
function renderEtf(arg) {
  // 第 193 輪 A193-2（R1134）：和預設不同的類型、市場、排序、欄組、篩選字寫在網址（#/etf/?t=b&m=TPEx&o=rw&v=perf&q=）；沒帶的連結沿用自己上次的篩選
  if (arg) {
    const P = new URLSearchParams(arg.slice(1)), set = (k, key, ok, def) => localStore(key, null, ok.includes(P.get(k)) ? P.get(k) : def);
    set('t', 'etfKind', ETF_KIND.map(x => x[0]), 'all'); set('m', 'etfMkt', ['TWSE', 'TPEx'], 'all'); P.set('o', (P.get('o') || '').replace(' ', '+')); set('o', 'etfSort', ETF_SORT.map(x => x[0]), 'tv');
    App.etfQ = P.get('q') || ''; App.etfCols = P.get('v') === 'perf' ? 'perf' : 'flow';
  }
  const etfShort = '成交量為張。借券賣出多為造市、套利與避險，不等於看空。' +
    '配息率用過去的配息，不代表未來；股價下跌時配息率會變高';
  const E = App.latest.etfs;
  if (!E) {
    $('#view').innerHTML = `<div class="empty">尚無 ETF 資料${atHome() ? '：請在收集資料的電腦執行 python3 -m twstock history --start 2025-10-30 --only etf margin' : ''}</div>`;
    return;
  }
  const by = localStore('etfSort', 'tv'), mkt = localStore('etfMkt', 'all'), kind = ETF_KIND.find(x => x[0] === localStore('etfKind', 'all')) || ETF_KIND[0];
  // 第 46 輪 QA46-02：有含息報酬欄（新 latest.json）才顯示「行情／表現」欄組；舊 latest.json 時存下的含息排序改用成交額
  const hasPf = Object.values(E.rows).some(r => EPF_COLS.some(([k]) => r[k] != null)), perf = hasPf && App.etfCols === 'perf';
  const hasHn = Object.values(E.rows).some(r => r.hn != null);
  const [key, , dir] = ETF_SORT.find(x => x[0] === by && (hasPf || !EPF_COLS.some(c => c[0] === x[0]))) || ETF_SORT[0];
  const f = key.replace(/[+-]$/, '');
  const list = Object.entries(E.rows).map(([c, r]) => [c, etfDiv(r, App.latest.date)]).filter(([, r]) => mkt === 'all' || r.m === mkt).filter(([c]) => kind[2].test(c))
    .filter(([, r]) => f !== 'dvq' || r.dvq != null)                       // 第 193 輪 A193-6（R1138）：「最近配息減少」只列有減少的
    .sort((a, b) => (a[1][f] == null) - (b[1][f] == null) || dir * ((a[1][f] ?? 0) - (b[1][f] ?? 0)) || (f === 'dvk' ? (b[1].tv ?? 0) - (a[1].tv ?? 0) : 0));
  let at = location.hash;                                                // QA193-1：按返回時輸入框才送出 change，這時已經是別的頁，不改網址
  const url = () => { const q = [kind[0] !== 'all' && 't=' + kind[0], mkt !== 'all' && 'm=' + mkt, key !== 'tv' && 'o=' + encodeURIComponent(key), perf && 'v=perf', App.etfQ && 'q=' + encodeURIComponent(App.etfQ)].filter(Boolean).join('&'), u = '#/etf' + (q && '/?' + q);
    if (location.hash !== u && location.hash === at) history.replaceState(history.state, '', u);
    at = location.hash; };
  url();
  const lots = v => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v, 0)}</td>`;
  const dates = Object.entries(E.dates).map(([m, d]) => `${m === 'TWSE' ? '上市' : '上櫃'} ${md(d)}`).join('　') +
    [['融資融券', App.latest.margin], ['借券', App.latest.sbl_etf]].flatMap(([t, x]) => Object.entries(E.dates).filter(([m, d]) => x?.[m]?.d < d).map(([m]) => `　${m === 'TWSE' ? '上市' : '上櫃'}${t} ${md(x[m].d)}`)).join('');   // 第 194 輪 B194-2：比行情早才寫
  // 第 46 輪 F46-3：欄組只記在這次瀏覽（App.etfCols），「行情」輸出不變
  const head = `<div class="sec-h"><h2>ETF</h2><span class="muted small">${dates}</span>${App.latest.active_rank ? '<a class="pill hold" href="#/etf/active">主動 ETF 彙總</a>' : ''}<span class="sp"></span><a class="chip" href="#/compare">比較 →</a>
        ${segHTML('etfMktSeg', [['all', '全部'], ['TWSE', '上市'], ['TPEx', '上櫃']], mkt)}
        <select id="etfKind" class="sel" aria-label="ETF 類型">${ETF_KIND.map(x => `<option value="${x[0]}"${x === kind ? ' selected' : ''}>${x[1]}</option>`).join('')}</select>
        <input id="etfQ" class="sel" type="search" placeholder="篩選代號或名稱" aria-label="篩選 ETF" value="${esc(App.etfQ || '')}">
        <select id="etfSel" class="sel" aria-label="排序">${ETF_SORT.filter(x => hasPf || !EPF_COLS.some(c => c[0] === x[0])).map(x => `<option value="${x[0]}"${x[0] === by ? ' selected' : ''}>${x[1]}</option>`).join('')}</select>${hasPf ? segHTML('etfColSeg', [['flow', '行情'], ['perf', '表現']], perf ? 'perf' : 'flow') : ''}</div><div id="etfHi" class="muted small" style="margin-bottom:6px" hidden>「高股息」「高息」一起找。只依名稱，不代表配息高低；要看配息請用排序的「配息率」。</div>${kind[0] === 'all' ? '' : `<div class="muted small" style="margin-bottom:6px">${ETF_KIND_NOTE}</div>`}`;
  const more = (list.length > ETF_N ? `<button class="chip" id="etfMore" style="margin-top:8px">${App.etfAll ? `只顯示前 ${ETF_N} 檔` : `顯示全部 ${list.length} 檔`}</button>` : '') + '<div id="etfNone"></div>';
  if (perf) $('#view').innerHTML = `<section class="sec">
      ${head}
      ${etfPerfHTML(list, E.ix)}
      ${more}
      <div class="muted small" style="margin-top:6px">共 ${list.length} 檔。${ETF_PF_NOTE}</div></section>`;
  else $('#view').innerHTML = `<section class="sec">
      ${head}
      <div class="card"><div class="tbl-wrap"><table class="tbl etf-tbl"><thead><tr>
        <th>ETF</th><th>收盤</th><th>漲跌</th><th>成交量</th><th>成交額</th><th>融資餘額</th><th>融資增減</th><th>融券餘額</th><th>融券增減</th><th>借券餘額</th><th>借券增減</th><th>近一年配息</th><th>配息率</th><th>最近除息</th>${E.sd ? '<th>規模（億）</th>' : ''}${hasHn ? '<th>受益人數</th>' : ''}</tr></thead><tbody>` +
      list.map(([c, r]) => `<tr data-etf="${c}"><td class="nm"><b>${esc(r.n)}</b><span>${c} ${r.m === 'TWSE' ? '上市' : '上櫃'}</span>${holdTag(c)}</td>
        <td class="num ${cls(r.ch)}">${pfmt(r.c)}</td>
        ${etfPct(r, App.latest.date)}
        <td class="num">${fmt(r.v)}</td><td class="num">${tvf(r.tv, /[KC]$/.test(c) ? 0 : r.v, 2)}</td>
        <td class="num">${r.mb == null ? '--' : fmt(r.mb)}</td>${lots(r.m1)}
        <td class="num">${r.sb == null ? '--' : fmt(r.sb)}</td>${lots(r.s1)}
        <td class="num">${r.lb == null ? '--' : fmt(r.lb)}</td>${lots(r.l1)}
        <td class="num">${r.dvc == null ? '--' : r.dvc.toLocaleString('zh-TW', { maximumFractionDigits: 4 }) + (f === 'dvk' && r.dvk ? `<span class="sub2">${r.dvk} 次</span>` : '')}</td><td class="num">${r.dvr == null ? '--' : fmt(r.dvr, 2) + '%' + (r.y1 ? '<span class="sub2" title="掛牌未滿一年，近一年配息只含掛牌以來的配息">未滿一年</span>' : dvmSub(r))}</td>
        <td class="num">${r.dvd ? md(r.dvd) + `<span class="sub2">${r.dvn != null ? r.dvn + ' 天填息' : r.dvx ? '中斷' : '未填息'}</span>${r.dvl ? `<span class="sub2" style="color:var(--amber)" title="每單位配息：上次 → 這次">${r.dvl.join(' → ')} 元</span>` : ''}` : '--'}</td>${E.sd ? `<td class="num">${r.sz == null ? '--' : fmt(r.sz, r.sz >= 100 ? 0 : r.sz >= 10 ? 1 : 2) + (r.szd ? '<span class="sub2">投信公布</span>' : '')}</td>` : ''}${hasHn ? `<td class="num">${fmt(r.hn)}${r.hn4 == null ? '' : `<span class="sub2">4週 ${sgn(r.hn4, 0)}</span>`}</td>` : ''}</tr>`).join('') +
      `</tbody></table></div></div>
      ${more}
      ${E.sd ? `<div class="muted small" style="margin-top:6px">規模是估計：${md(E.sd)} 集保庫存的單位數 × 當天收盤，不是投信公布的淨資產（標「投信公布」的才是）；代號 K、C 結尾的外幣計價不估計，沒有合併同一檔基金的其他幣別。　${helpA('units')}</div>${hasHn ? `<div class="muted small" style="margin-top:6px">受益人數來自集保結算所，每週公布一次${E.sd4 ? `；4 週增減是 ${md(E.sd)} 和 ${md(E.sd4)} 相比，沒有那一週資料的不寫` : ''}。這是持有的人數，不是金額：人數增加不代表資金流入，也可能是小額持有的人變多。</div>` : ''}` : ''}
      <div class="muted small note-dup" style="margin-top:6px">共 ${list.length} 檔。${noteHTML(etfShort, `成交量為張、成交額為億元（不到 0.1 億寫萬）；融資融券為張，增減 = 最新一天餘額 − 前一日餘額，「--」表示不在信用交易清單。借券為借券賣出（張，資料晚上 8 點半以後更新），多為造市、套利與避險，不等於看空。ETF 不計入首頁家數、成交額、類股資金流、排行與股票口徑的融資融券。${ETF_DIV_NOTE}`)}</div></section>`;
  if (perf) keyCol({ r20: 2, r60: 3, ry: 4, rw: 5 }[f]);                    // 第 46 輪 F46-3：「表現」只移含息欄；行情的兩行不作用在表現表
  else {
    keyCol({ tv: 4, p: 2, m1: 6, s1: 8, l1: 10, lb: 9 }[f]);
    keyCol({ dvk: 11, dvr: 12, dva: 13, dvq: 13 }[f]);                                           // 第 36 輪 F36-3
    keyCol({ sz: 14, hn: 15, hn4: 15 }[f]);                                                     // 第 155 輪 E154-2
  }
  $('#etfSel').addEventListener('change', e => { localStore('etfSort', null, e.target.value); App.etfCols = EPF_COLS.some(c => c[0] === e.target.value) ? 'perf' : 'flow'; renderEtf(); });   // 第 193 輪 A193-3（R1135）：看得到排序的那一欄
  $('#etfKind').addEventListener('change', e => { localStore('etfKind', null, e.target.value); renderEtf(); });
  onSeg('etfMktSeg', v => { localStore('etfMkt', null, v); renderEtf(); });
  if (hasPf) onSeg('etfColSeg', v => { App.etfCols = v; renderEtf(); });
  const only = [{ TWSE: '上市', TPEx: '上櫃' }[mkt], kind[0] !== 'all' && kind[1], f === 'dvq' && '最近配息減少'].filter(Boolean).join('、');   // QA133-1：找不到時寫出目前的市場與類型（含文字篩選找不到）
  const etfQ = () => { const q = App.norm(App.etfQ = $('#etfQ').value.trim()), ws = App.etfQ.split(/\s+/).map(App.norm);   // 第 25 輪 D25-15：只隱藏列，不重畫
    // 第 30 輪 D30-04：沒有篩選字時只顯示前 ETF_N 檔（「顯示全部」後全列）；有篩選字時在全部 ETF 中找
    $('#view').querySelectorAll('tr[data-etf]').forEach((tr, i) => { tr.hidden = q ? !ws.every(w => App.norm(tr.dataset.etf + tr.cells[0].textContent).includes(w)) : !App.etfAll && i >= ETF_N; });
    if ($('#etfMore')) $('#etfMore').hidden = !!q;
    const hi = /高股?息/.test(q), t = s => s.replace(/高股息/g, '高息');    // 第 155 輪 E154-6（R895）：「高股息」「高息」一起找
    if (hi) $('#view').querySelectorAll('tr[data-etf][hidden]').forEach(tr => { tr.hidden = !ws.every(w => t(App.norm(tr.dataset.etf + tr.cells[0].textContent)).includes(t(w))); });
    if ($('#etfHi')) $('#etfHi').hidden = !hi;
    if ($('#etfNone')) $('#etfNone').innerHTML = $('#view').querySelector('tr[data-etf]:not([hidden])') ? '' : `<div class="empty">沒有符合的 ETF${only ? `（目前只看${only}）` : ''}</div>`; };
  $('#etfQ').addEventListener('input', etfQ); $('#etfQ').addEventListener('change', url); etfQ();
  $('#etfMore')?.addEventListener('click', () => { App.etfAll = !App.etfAll; $('#etfMore').textContent = App.etfAll ? `只顯示前 ${ETF_N} 檔` : `顯示全部 ${list.length} 檔`; etfQ(); });
  // 第 15 輪 F15-2：整列 → ETF 個股頁；列內的「持股」小標（<a>）照舊連到持股頁
  $('#view').addEventListener('click', onEtfRow);
}

// ─── F7-2：主動 ETF 彙總排行 ─────────────────────────────
const ACT_NOTE = '估算金額 = 各 ETF 張數增減 × 該 ETF 持股日收盤，不是實際成交金額；只含台股。各 ETF 用自己的最新持股日（跨境 ETF 晚一個交易日）。5 日只算有 6 個以上持股日的 ETF。配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算。';
const actDates = (R, a = x => `<a href="#/etf/${x.c}" style="color:var(--blue)">${x.c}</a>`) => [...new Set(R.etfs.map(x => x.d))].sort().reverse().map(d => `${md(d)}　${R.etfs.filter(x => x.d === d).map(a).join('、')}`).join('；') +   // 第 106 輪 F104-12：依日期歸組；第 195 輪 B195-3（R1152）：代號就是連結，不另外列一次
  (R.stale.length ? `；未更新：${R.stale.map(x => `${a(x)}（停在 ${md(x.d)}）`).join('、')}` : '');
const actCnt = r => { const u = r.e.filter(x => (x.d1 ?? x.d5) > 0).length, d = r.e.length - u; return r.e.length < 2 ? '' : `<b class="nw">${[u && `增 ${u} 檔`, d && `減 ${d} 檔`].filter(Boolean).join('、')}</b>：`; };   // 第 149 輪 F148-3（R807）
const actEtfs = r => actCnt(r) + r.e.map(x => `<span style="white-space:nowrap"><a href="#/etf/${x.e}">${x.e} ${esc((App.latest.holdings?.[x.e]?.n || '').replace(/^主動/, ''))}</a> ${sgn(x.d1 ?? x.d5, 0)}${x.new ? '<i class="al al-new">新</i>' : x.out ? '<i class="al">清</i>' : ''}</span>`).join('、');   // 第 106 輪 F104-12：短名
const actRows = (list, full) => list.map(r => `<tr data-code="${r.c}"><td class="nm"><b>${esc(r.n)}</b><span>${r.c}</span></td>
    <td class="num ${cls(r.a)}">${sgn(r.a, 2)}</td><td class="num ${cls(r.l1)}">${sgn(r.l1, 0)}</td>` +
  (full ? `<td class="num ${cls(r.l5)}">${r.l5 == null ? '--' : sgn(r.l5, 0)}</td><td class="small act-l" style="min-width:15em;white-space:normal">${actEtfs(r)}</td>` : '') + '</tr>').join('');

// F8-1：標題的投信與檔數、各檔單位數 1 日變化（申購影響）
const actTitle = R => `${[...new Set([...R.etfs, ...R.stale].map(x => x.t))].join('、')} ${Object.keys(App.latest.holdings || {}).length} 檔`;
function unitsLine(L) {
  const H = Object.entries(L.holdings || {});
  if (!H.length) return '';
  const top = H.map(([, h]) => h.d).sort().at(-1);
  const part = list => list.sort((a, b) => (a[1].u1 == null) - (b[1].u1 == null) || (b[1].u1 ?? 0) - (a[1].u1 ?? 0))
    .map(([c, h]) => `<a href="#/etf/${c}">${c}</a> <span class="${cls(h.u1)}">${h.u1 == null ? '--' : sgn(h.u1) + '%'}</span>`).join('、');
  const cur = H.filter(([, h]) => h.d === top), other = H.filter(([, h]) => h.d !== top);
  const od = [...new Set(other.map(([, h]) => md(h.d)))].join('、');
  return `<details class="note"${App.unOpen ? ' open' : ''} ontoggle="App.unOpen = this.open"><summary>各檔單位數 1 日<i>展開</i></summary><div class="small num act-l" style="margin-top:4px">單位數 1 日：${part(cur)}${other.length ? `；跨境（${od}）：${part(other)}` : ''}</div></details>
    <div class="muted small">單位數增加 = 淨申購。申購的資金會由經理人用來增加持股，所以多檔單位數同時增加的日子，「合計增持」會偏多，不全是看好。</div>`;
}

// 今日頁小卡：買超、賣超各 5 名
function activeCard(R) {
  if (!R || !R.etfs.length) return '';
  const tbl = (t, list) => `<div class="card"><div class="sec-h"><h2>${t}</h2><span class="muted small">億，估算</span></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>估算金額</th><th>張數</th></tr></thead><tbody>${actRows(list.slice(0, 5)) ||
    '<tr><td colspan="3" class="muted">無</td></tr>'}</tbody></table></div></div>`;
  const top = R.etfs.map(x => x.d).sort().pop(), old = R.etfs.filter(x => x.d !== top);   // 第 27 輪 D27-10：各檔持股日可能不同
  return `<section class="sec"><div class="sec-h"><h2>${actTitle(R)}主動 ETF 合計增減了什麼</h2><span class="muted small">${R.etfs.length} 檔合計，持股日 ${md(top)}${old.length ? `（${old.length} 檔 ${[...new Set(old.map(x => md(x.d)))].join('、')}）` : ''}</span>
      <span class="sp"></span><a class="muted small" href="#/etf/active">完整排行 →</a></div>
    <div style="margin:-6px 0 10px">${unitsLine(App.latest)}</div>
    <div class="grid g2">${tbl('主動 ETF 合計增持', R.buy)}${tbl('主動 ETF 合計減持', R.sell)}</div><div class="muted small" style="margin-top:6px">配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算</div></section>`;
}

function renderActive() {
  let R = App.latest.active_rank;
  if (!R || !R.etfs.length) { $('#view').innerHTML = '<div class="empty">尚無主動 ETF 持股資料</div>'; return; }
  const five = R.buy5 && localStore('actSpan', '1') === '5', n = five ? 5 : 1;   // 第 149 輪 F148-3（R806）
  if (five) R = { ...R, buy: R.buy5, sell: R.sell5 };
  const head = `<thead><tr><th>股票</th><th>${n} 日估算金額（億）</th><th>1 日張數</th><th>5 日張數</th><th>參與 ETF（${n} 日張數增減）</th></tr></thead>`;
  $('#view').innerHTML = `<section class="sec card">
      <div class="sec-h"><h2>主動 ETF 彙總（${actTitle(R)}）</h2><span class="muted small">${R.etfs.length} 檔</span><span class="sp"></span><a class="muted small" href="#/etf">← ETF 列表</a></div>
      <div class="small act-l">看各檔持股，以及和其他主動 ETF 的重疊（日期是持股日）：${actDates(R)}</div>${unitsLine(App.latest)}${R.buy5 ? `
      <div class="sec-h" style="margin:10px 0 0">${segHTML('actSeg', [['1', '1 日'], ['5', '5 日']], String(n))}<span class="muted small">增持、減持${five ? '和往前第 5 個' : '和前一個'}持股日比</span></div>` : ''}</section>
    ${[['合計增持', R.buy], ['合計減持', R.sell]].map(([t, list]) => `<section class="sec card"><div class="sec-h"><h2>${t}</h2>${list.length >= 20 ? '<span class="muted small">依金額列前 20 檔</span>' : ''}</div>
      <div class="tbl-wrap"><table class="tbl">${head}<tbody>${actRows(list, true) || '<tr><td colspan="5" class="muted">無</td></tr>'}</tbody></table></div></section>`).join('')}
    <section class="sec card"><div class="sec-h"><h2>最多檔持有</h2><span class="muted small">市值為估算（億）</span></div>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>檔數</th><th>合計張數</th><th>估算市值</th><th>各 ETF 權重</th></tr></thead><tbody>` +
      R.held.map(r => `<tr data-code="${r.c}"><td class="nm"><b>${esc(r.n)}</b><span>${r.c}</span></td><td class="num">${r.k}${(k => k ? `<div class="muted small nw">其中 ${k} 檔不到 0.05%</div>` : '')(r.e.filter(x => x.w != null && x.w < 0.05).length)}</td>
        <td class="num">${fmt(r.l)}</td><td class="num">${fmt(r.v, 1)}</td>
        <td class="small act-l" style="white-space:normal;min-width:15em">${r.e.map(x => `<span class="nw"><a href="#/etf/${x.e}">${x.e}</a> ${fmt(x.w, 2)}%</span>`).join('、')}</td></tr>`).join('') +
      `</tbody></table></div>
      <div class="muted small" style="margin-top:6px">${ACT_NOTE}標「新」= 比較的那一天沒有持有，「清」= 最新持股日已出清。</div></section>`;
  if (R.buy5) onSeg('actSeg', v => { localStore('actSpan', null, v); renderActive(); });
  $('#view').addEventListener('click', e => { if (!e.target.closest('a')) onRowClick(e); });   // 列內的 ETF 連結不要被整列的個股連結蓋掉
}

// E2-4：已支援持股的主動 ETF 可點；其他主動型（代號 A 結尾）標示尚未支援
const holdTag = c => App.latest.holdings?.[c] ? `<a class="pill hold" href="#/etf/${c}">持股</a>`
  : /A$/.test(c) ? '<span class="pill muted">持股尚未支援</span>' : '';

// 第 144 輪 F142-6（R744～R748）：重疊 = 兩檔都有的代號各取較小的權重後相加（占淨資產 %，不放大成 100%；期貨、現金不在 rows）
function ovCalc(A, B) {
  const M = new Map(B.rows.map(r => [r.c, r.pw || 0]));
  const X = A.rows.filter(r => M.has(r.c)).map(r => ({ ...r, w2: M.get(r.c), m: Math.min(r.pw || 0, M.get(r.c)) })).sort((x, y) => y.m - x.m);
  return { B, X, v: X.reduce((s, r) => s + r.m, 0) };
}
// 展開時才讀其他檔的持股；讀不到時收合再展開會重讀
async function holdOv(d) {
  if (d.open || d.dataset.ok) return;                                   // 點下去時還沒切換：open = 正要收合
  const code = d.dataset.e, box = d.querySelector('div'), read = c => getJSON(`data/etfs/${c}.json`);
  box.innerHTML = '<div class="muted small" role="status">載入中…</div>';
  d.dataset.n = code + App.nav;                                         // 第 146 輪 F145-12：讀取中換排序也放回這一張，讀完照樣寫進來；換過頁的不會再寫，不放回
  let A, R;
  try { [A, ...R] = await Promise.all([code, ...Object.keys(App.latest.holdings).filter(c => c !== code)].map(read)); }
  catch (e) { box.innerHTML = e.stale ? failHTML(e) : '<div class="small" role="alert">讀不到其他主動 ETF 的持股，請檢查網路；收合後再展開會重新讀取</div>'; return; }
  const L = R.map(B => ovCalc(A, B)).sort((x, y) => y.v - x.v), no = L.filter(o => !o.X.length).map(o => o.B.code);
  const row = r => `<tr${r.tw ? ` data-code="${esc(r.c)}"` : ''}><td class="nm"><b>${esc(r.n)}</b><span>${esc(r.c)}${r.tw ? '' : '（海外）'}</span></td><td class="num">${fmt(r.pw, 2)}%</td><td class="num">${fmt(r.w2, 2)}%</td></tr>`;
  box.innerHTML = L.filter(o => o.X.length).map(({ B, X, v }) => `<details class="al-box al-row"><summary><b>${B.code}</b> ${esc(B.n)}　<b class="num nw">重疊 ${fmt(v, 1)}%</b>　<span class="muted small nw">共同 ${X.length} 檔</span>${B.sum.d === A.sum.d ? '' : `　<span class="muted small nw">持股日 ${md(B.sum.d)}</span>`}　<i class="nw"></i></summary>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>共同持股${X.length > 10 ? '前 10 檔' : ''}</th><th>${code}</th><th><a href="#/etf/${B.code}" style="color:var(--blue)">${B.code} →</a></th></tr></thead><tbody>${X.slice(0, 10).map(row).join('')}</tbody></table></div>${
      X.length > 10 ? `<div class="muted small">其餘 ${X.length - 10} 檔合計 ${fmt(X.slice(10).reduce((s, r) => s + r.m, 0), 1)}%</div>` : ''}</details>`).join('') +
    `${no.length ? `<div class="small" style="padding:5px 0">沒有共同持股：${no.join('、')}</div>` : ''}<div class="muted small">重疊 = 兩檔都有的股票，各取較小的權重後相加；例如一檔占 10%、另一檔占 6%，算 6%。權重占淨資產，現金與期貨不算，也不放大成 100%，所以最多是兩檔中較低的股票權重合計。持有的 ETF 算一檔、不拆開；海外股票要代號與交易所都相同才算（在台灣和美國都掛牌的公司算不同檔）；權重不到 0.005% 的也算在檔數。各檔用自己最新的持股日，跨境 ETF 晚一個交易日，日期不同的另外註明。</div>`;
  d.dataset.ok = code + A.sum.d; App.hOv = d;
}

const HOLD_SORT = [['pw', '權重'], ['d1', '1 日增減'], ['d20', '20 日增減'], ['w1', '權重變化']];

// 第 155 輪 E154-4（R892）：近 20 個持股日折溢價的平均與範圍，p = [平均, 最低, 最高]；正值溢價、負值折價，和當天的寫法相同
const pmT = v => `${v > 0 ? '溢價' : v < 0 ? '折價' : '折溢價'} ${fmt(Math.abs(v), 2)}%`, pm20 = p => `近 20 日平均${pmT(p[0])}<br><span class="nw">${pmT(p[1])}</span>～<span class="nw">${pmT(p[2])}</span>`;
async function renderHoldings(code, hit, go) {   // hit = 要標示的股票代號；go = 也捲過去（換排序時只標示）
  // 不在支援清單就不請求（避免 404）
  const H = App.latest.holdings?.[code] && await getJSON(`data/etfs/${code}.json`);
  if (go) history.replaceState(history.state, '', '#/etf/' + code);       // QA120-1：讀到了才換，沒讀到時按「重新載入」還會捲過去
  if (!H && (App.latest.etfs?.rows?.[code] || App.latest.gone?.[code]?.e)) { location.replace('#/stock/' + code); return; }     // 第 15 輪 F15-2：沒有持股資料的 ETF 改看 ETF 個股頁
  if (!H) { let q = code; try { q = decodeURIComponent(code); } catch (e) { } document.title = 'ETF｜台股資金流'; $('#view').innerHTML = `<div class="empty">找不到 ${esc(q)} 的資料。可用上方搜尋框查代號或名稱，或<a href="#/etf" style="color:var(--blue)">回 ETF 列表</a></div>`; return; }   // 第 28 輪 D28-08：不是 ETF 代號
  const S = H.sum, by = localStore('holdSort', 'pw'), unit = r => r.tw ? '張' : '股';
  // 第 120 輪 F119-4（R568～R572）：20 日增減和匯出的 d1、d5 同一個算法（往前第 20 個持股日，當時沒有持有以 0 計；不夠 20 日 = null）；小圖由 0 畫起，沒有持有畫在 0
  const N = H.dates.length, d20 = N > 20 ? H.dates.at(-21) : null;
  H.rows.forEach(r => { r.d20 = d20 ? r.l - (r.s.at(-21) || 0) : null; });
  const line = r => {
    if (!(r.s?.length > 1)) return '';
    const v = r.s.map(x => x || 0), hi = Math.max(...v), no = r.s.filter(x => x == null).length;
    return `<span class="h-sp" role="img" title="近 ${N} 個持股日：${md(H.dates[0])} ${fmt(v[0])} ${unit(r)}，${md(S.d)} ${fmt(r.l)} ${unit(r)}；最多 ${fmt(hi)}、最少 ${fmt(Math.min(...v))}${no ? `，其中 ${no} 日沒有持有` : ''}"><svg class="spark" viewBox="0 0 100 34" preserveAspectRatio="none" aria-hidden="true"><polyline points="${
      v.map((x, i) => `${(i / (N - 1) * 100).toFixed(1)},${(32 - x / (hi || 1) * 30).toFixed(1)}`).join(' ')}" fill="none" stroke="var(--blue)" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg></span>`;
  };
  const sv = r => r[by] == null ? -Infinity : r[by] * (by[0] === 'd' && r.tw ? 1000 : 1), rows = [...H.rows].sort((a, b) => sv(b) - sv(a));   // 第 193 輪 A193-1（R1133）：台股是張、海外是股，換成股再比
  const prev = H.dates.at(-2), d5 = H.dates.length > 5 ? H.dates.at(-6) : null;
  const wc = by === 'w1' ? '' : 'w-c ';                                              // 手機不顯示 1 日權重變化，依它排序時除外
  const chg = (v, d = 0) => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v, d)}</td>`;
  const name = r => r.tw ? `<b>${esc(r.n)}</b><span>${esc(r.c)}</span>` : `<b>${esc(r.n)}</b><span>${esc(r.c)}（海外）</span>`;
  // 第 106 輪 F104-11（R509）：和前一個持股日相比的四組；增持、減持附張數變化幅度，由大到小，和單位數變化對照。F104-14（R511）：權重顯示 0.00%、1 日與 5 日都沒有增減的收起來
  const pct = r => r.l > r.d1 ? r.d1 / (r.l - r.d1) * 100 : Infinity;                // 前一日不到 1 張（顯示 0）時沒有幅度
  const mvs = [['新進', H.rows.filter(r => r.new)], ['增持', H.rows.filter(r => !r.new && r.d1 > 0).sort((a, b) => pct(b) - pct(a))],
    ['減持', H.rows.filter(r => r.d1 < 0).sort((a, b) => pct(a) - pct(b))], ['出清', H.out]];
  const mv = (r, k, sep) => `<span style="display:inline-block">${r.tw ? `<a href="#/stock/${esc(r.c)}">${esc(r.n)}</a>` : esc(r.n)} ` + (k % 3 ? `<span class="${cls(r.d1)}">${sgn(r.d1, 0)}</span> ${unit(r)}${pct(r) < Infinity ? `（${sgn(pct(r))}%）` : ''}`
    : `${fmt(r.l)} ${unit(r)}（權重 ${fmt(r.pw, 2)}%）`) + sep + '</span>';
  const any = mvs.some(m => m[1].length), moves = !prev ? '只有一個持股日，還沒有可以比較的資料。' : !any ? '沒有新進、增持、減持或出清。'
    : mvs.map(([t, l], k) => `<div style="margin-top:4px"><b>${t}</b> ${l.length ? `${l.length} 檔：${l.map((r, i) => mv(r, k, i < l.length - 1 ? '、' : '')).join('')}` : '無'}</div>`).join('');
  const tiny = r => r.pw != null && r.pw < 0.005 && !r.new && !r.d1 && !r.d5, nz = rows.filter(tiny).length, nz20 = rows.filter(r => tiny(r) && r.d20).length;
  if (go && rows.some(r => r.c === hit && tiny(r))) App.holdAll = true;
  const row = r => `<tr${r.tw ? ` data-code="${esc(r.c)}"` : ''}${tiny(r) ? ` class="hold-z${r.c === hit ? ' q-hit' : ''}"${App.holdAll ? '' : ' hidden'}` : r.c === hit ? ' class="q-hit"' : ''}><td class="nm">${name(r)}${r.new ? '<i class="al al-new">新</i>' : ''}</td>
        <td class="num">${fmt(r.l)} ${unit(r)}${line(r)}</td><td class="num">${fmt(r.pw, 2)}%</td>${chg(r.d1)}${chg(r.w1, 2).replace('class="', `class="${wc}`)}${chg(r.d5)}${chg(r.d20)}</tr>`;
  const zt = () => `另有 ${nz} 檔權重未滿 0.005%　${App.holdAll ? '收合 ▴' : '展開 ▾'}`;
  const ov = [App.hOv, $('#hOv')].find(o => o?.dataset && (o.dataset.ok === code + S.d || o.dataset.n === code + App.nav));                                                   // 換排序、看完個股返回時，重疊照原本展開的樣子放回
  const hdShort = '台股為張、海外為股。申購多的日子增持會偏多、贖回多的日子減持會偏多。配股除權前的張數已換成配股後的，股票分割、減資沒有換算';
  $('#view').innerHTML = `<section class="sec card">
      <div class="sec-h"><h2>${esc(H.n)}</h2><span class="muted small">${code}　${H.m === 'TWSE' ? '上市' : '上櫃'}　持股日 ${md(S.d)}${H.delay ? '（跨境，晚一個交易日公布）' : ''}</span>
        <span class="sp"></span><a class="muted small" href="#/stock/${code}">行情 →</a>　<a class="muted small" href="#/etf">← ETF 列表</a></div>
      <div class="grid g-stats" style="grid-template-columns:repeat(auto-fit,minmax(min(150px,50% - 5px),1fr))">
        ${[['淨資產', fmt(S.nav, 1) + ' 億'], ['每單位淨值', fmt(S.nu, 2) + ' 元', S.pm == null ? '' : `${md(S.d)} 收盤 ${fmt(S.pc, 2)}，${S.pm > 0 ? '溢價' : S.pm < 0 ? '折價' : '折溢價'} ${fmt(Math.abs(S.pm), 2)}%${S.p20 ? '<br>' + pm20(S.p20) : ''}`], ['股票權重合計', fmt(S.sw, 2) + '%'], ['持股檔數', fmt(S.n) + ' 檔'],
           ['單位數 1 日', S.u1 == null ? '--' : sgn(S.u1) + '%', (prev ? `相對 ${md(prev)}` : '') + [['5', S.u5], ['20', S.u20]].filter(x => x[1] != null).map(([k, v]) => `<br>${k} 日 ${sgn(v)}%`).join('')],
           ['期貨', S.fl ? `${fmt(S.fl)} 口（${fmt(S.fa, 1)} 億）` : '無']].map(([l, v, sub]) => `<div class="card stat"><div class="l">${l}</div><div class="v num" style="font-size:16px">${v}</div>${sub ? `<div class="s">${sub}</div>` : ''}</div>`).join('')}
      </div></section>
    <section class="sec card"><details class="al-box" id="hOv" data-e="${code}"><summary class="sec-h"><h2>和其他主動 ETF 的重疊</h2><span class="sp"></span><i></i></summary><div></div></details></section>
    <section class="sec card">
      <div class="sec-h"><h2>持股異動</h2><span class="muted small">${prev ? `${md(S.d)} 和前一個持股日 ${md(prev)} 相比` : ''}</span></div>
      <div class="small num">${moves}</div>
      ${S.u1 == null ? '' : `<div class="muted small" style="margin-top:6px">單位數 1 日 ${sgn(S.u1)}%（${S.u1 > 0 ? '淨申購' : S.u1 < 0 ? '淨贖回' : '幾乎沒有淨申購或淨贖回'}）。${S.u1 > 0 ? mvs[1][1].length ? '增幅接近這個比例的，多半是跟著申購增持；差很多的才比較像經理人的判斷。' : ''
        : S.u1 < 0 ? mvs[2][1].length ? '減幅接近這個比例的，多半是因應贖回減持；差很多的才比較像經理人的判斷。' : '' : any ? '這些增減不是當天申購、贖回帶動的，但可能受前幾天的申購、贖回影響。' : ''}</div>`}</section>
    <section class="sec card">
      <div class="sec-h"><h2>持股</h2><span class="muted small">${prev ? `1 日：相對 ${md(prev)}` : '只有一個持股日'}${d5 ? `；5 日：相對 ${md(d5)}` : ''}${d20 ? `；20 日：相對 ${md(d20)}` : ''}</span><span class="sp"></span>${segHTML('holdSeg', HOLD_SORT, by)}</div>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>持有${N > 1 ? `，近 ${N} 日` : ''}</th><th>權重</th><th>1 日增減</th><th class="${wc}">1 日權重變化</th><th>5 日增減</th><th>20 日增減</th></tr></thead><tbody>` +
      rows.filter(r => !tiny(r)).map(row).join('') + (nz ? `<tr><td colspan="7"><button class="chip" type="button" id="holdMore" aria-expanded="${!!App.holdAll}">${zt()}</button>${nz20 ? `<div class="muted small">其中 ${nz20} 檔 20 日有增減</div>` : ''}</td></tr>` : '') + rows.filter(tiny).map(row).join('') +
      `</tbody></table></div>
      ${H.out.length ? `<div class="sec-h" style="margin-top:12px"><h2>出清</h2><span class="muted small">${md(prev)} 持有、${md(S.d)} 已無</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>股票</th><th>${md(prev)} 持有</th><th>權重</th></tr></thead><tbody>` +
        H.out.map(r => `<tr${r.tw ? ` data-code="${esc(r.c)}"` : ''}><td class="nm">${name(r)}</td><td class="num">${fmt(r.l)} ${unit(r)}</td><td class="num">${fmt(r.pw, 2)}%</td></tr>`).join('') +
        '</tbody></table></div>' : ''}
      <div class="muted small note-dup" style="margin-top:6px">資料來源：${esc(H.trust || '統一')}投信每日申購買回清單。${noteHTML(hdShort, `台股為張（四捨五入，不到 1 張的變動看不出來）、海外為股；權重為占基金淨資產 %，權重變化為百分點。
        本基金為現金申購買回：申購進來的資金由經理人用來增加持股，所以<b>申購多的日子增持會偏多</b>、贖回多的日子減持會偏多。權重變化另含股價漲跌的影響（張數不變、權重也會變）。標「新」= 前一持股日沒有持有。1 日、5 日、20 日與小圖都數持股日（投信有公布持股清單的日子）；基準日沒有持有以 0 計，中途出清又再持有的看小圖；已出清的只在隔一個持股日列出。小圖由 0 畫起。配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算，數量會跳動而權重幾乎不變。${S.p20 ? '近 20 日 = 最近 20 個持股日，平均是每天折溢價的簡單平均。' + (H.delay ? '這檔持有海外股票，淨值含比台股晚收盤的價格，折溢價的範圍通常比較大。' : '') : ''}${S.u20 == null ? '' : '單位數 5 日、20 日和持股 5 日、20 日增減用同一個基準日，可以對照：單位數減少時，持股減少有一部分是因應贖回。'}${S.pm == null ? '' : '折溢價 = 持股日收盤 ÷ 每單位淨值 − 1，正值為溢價、負值為折價；每單位淨值只有兩位小數，折溢價可能有約 0.1 個百分點的誤差。跨境 ETF 的淨值晚一個交易日公布，比的是同一個持股日的收盤。'}`)}</div></section>`;
  if (ov) $('#hOv').replaceWith(ov);
  $('#holdMore')?.addEventListener('click', e => { App.holdAll = !App.holdAll; e.target.textContent = zt(); e.target.setAttribute('aria-expanded', App.holdAll); $('#view').querySelectorAll('.hold-z').forEach(t => { t.hidden = !App.holdAll; }); });
  onSeg('holdSeg', v => { localStore('holdSort', null, v); renderHoldings(code, hit); });
  $('#view').addEventListener('click', onRowClick);
  if (go) requestAnimationFrame(() => $('#view tr.q-hit')?.scrollIntoView({ block: 'center' }));   // route() 捲到頂端之後
}

// 第 156 輪 F156-4（R908）：資料日當天才有的（重大訊息隔天才收到，不算）。處置都是前一個交易日收盤後公告，即將處置也算
const evNew = s => { const d = App.latest.date; return !!s.ntc || s.dsp?.[0] >= d || !!s.hl?.some(e => HL_KINDS[e[0]] && e[1] >= d); };
function renderWatch() {
  const S = App.latest.stocks, span = localStore('rspan', '1'), R = App.latest.etfs?.rows || {};
  const list = [...App.watch].filter(c => S[c]).map(c => [c, S[c]]);
  const etfs = [...App.watch].filter(c => !S[c] && R[c]).map(c => [c, R[c]]);     // 第 20 輪 F20-1：自選的 ETF 另列一張表
  const gone = [...App.watch].filter(c => !S[c] && !R[c]);                         // 第 85 輪 F82-4：沒有最新行情（停止買賣、下市、改代號）
  const stk = list.length || !etfs.length && !gone.length;                         // 只有 ETF 時不顯示股票表與 1 日／5 日
  const ev = list.filter(([, s]) => s.hl || s.dsp || s.ntc || s.mnr);               // 第 25 輪 D25-09：自選股的近期新訊號、處置／注意；第 56 輪 F56-2：近 7 天重大訊息
  const wc = App.screen === null && list.length ? 'flow' : App.watchCols || 'flow';   // 第 32 輪 F32-1：欄位組只記在這次瀏覽；screen.json 不存在時只有資金（只有 ETF 時照樣可選持股）
  const D = md(App.latest.date), evH = ev.length ? holdLoad() : {}, evS = a => [...a.filter(x => evH[x[0]]), ...a.filter(x => !evH[x[0]])],   // 第 210 輪 A210-4（R1218）：有持股的排前面
    evN = evS(ev.filter(x => evNew(x[1]))), mnD = x => !evNew(x[1]) && !!x[1].mnr && x[1].mnr[0] >= App.latest.mn?.d, evM = evS(ev.filter(mnD)), evO = evS(ev.filter(x => !evNew(x[1]) && !mnD(x)));   // 第 156 輪 F156-4；第 233 輪 B233-2（R1288）：最新發言日有公告的自成一段、不收合；第 234 輪 A234-1（R1291）：之後的假日公告也算
  const evRow = ([c, s]) => {
    const d = s.dsp, r = s.ntc && App.latest.alerts?.n?.find(x => x[0] === c)?.[1];   // 第 27 輪 D27-08：處置期間（最後一天加註）、注意原因
    const M = App.latest.mn, m = s.mnr ? (M?.r || []).filter(x => x[0] === c) : [];   // 第 156 輪 F156-5：最新一個發言日的主旨
    return `<a class="al-row" href="#/stock/${c}"><b>${esc(s.n)}</b>${evH[c] ? '<i class="pill" style="font-style:normal;margin-left:4px">有持股</i>' : ''}${alertBadge(s)}${d ? `　<span class="small num">${App.dspSoon?.(d[0]) ?? d[0] > App.latest.date ? '即將處置' : '處置'} ${md(d[0])}～${md(d[1])}${App.dspOver?.(d[1]) ? '（已結束）' : d[1] < App.latest.nd ? '（最後一天）' : ''}</span>` : ''}` +
      `　${s.hl ? s.hl.filter(e => HL_KINDS[e[0]]).map(e => hlTag(e, s)).join('') : ''}${s.mnr ? `${s.hl ? '　' : ''}<span class="small nw">重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）</span>` : ''}${r ? `<div class="muted small al-why">注意：${esc(r)}</div>` : ''}</a>` +
      m.slice(0, 3).map((x, i) => `<div class="muted small al-why" style="padding-bottom:5px"><a href="#/stock/${c}/mn"${i < 2 ? ` title="${esc(x[3])}">${md(M.d)}　${esc(x[3])}` : `>${md(M.d)}　另有 ${m.length - 2} 則`}</a></div>`).join('');
  };
  const rvs = a => a.map(([c, s]) => `<span class="nw"><a href="#/stock/${c}/fund" style="color:var(--blue)">${esc(s.n)}</a> ${s.rvn[0] % 100} 月年增 ${s.rvn[1] == null ? '--' : `<b class="num ${cls(s.rvn[1])}">${sgn(s.rvn[1])}%</b>`}</span>`).join('　');
  const rv = list.filter(([, s]) => s.rvn);                                         // 第 236 輪 A236-1（R1298）：這次收集才收到的營收（資料日當天或之後）
  const HV = wc === 'hold' && (list.length || etfs.length) ? holdView() : null;    // 第 42 輪 F42-1：持股欄組（不載入 screen.json）
  const pf = Object.values(R).some(r => r.r20 != null || r.r60 != null || r.ry != null || r.rw != null), ep = pf && wc === 'perf';   // 第 47 輪 F47-6：同 ETF 列表 hasPf（EPF_COLS 的鍵）
  // 第 107 輪 F104-7（R512）：「比較 →」帶入前 4 檔；股票、ETF 都有時各一個（自選順序是股票在前，合成一個會帶不到 ETF）
  const cmpGo = (id, l, t) => l.length ? `<a class="chip" id="${id}" href="#/compare/${l.slice(0, 4).map(x => x[0]).join(',')}">比較${((list.length && etfs.length ? t : '') + (l.length > 4 ? '前 4 檔' : '')).replace('F前', 'F 前')} →</a>` : '';
  const eD = (d => d ? `ETF 行情：${d}` : '當日行情')(App.etfOld?.());
  $('#view').innerHTML = `<section class="sec watch${App.watchEdit ? ' editing' : ''}">
      ${App.watchAdd ? watchAddNote(S, R) : ''}${App.watchShare ? `<div class="flow-note">${App.watchShare.ok ? '已複製分享連結。' : '請複製這個連結，'}在另一台裝置開啟，確認後會加入那裡的自選。<input class="w-url" readonly value="${esc(App.watchShare.url)}"></div>` : ''}
      ${App.watchUndo ? `<div class="flow-note${App.watchEdit ? ' w-undo' : ''}">已從自選移除 ${esc(App.watchUndo.filter(c => !App.watch.has(c)).map(c => (S[c] || R[c] || App.latest.gone?.[c])?.n || c).join('、'))}${App.holdUndo?.[1] ? '（持股一起刪除）' : ''}　<button class="chip" id="watchUndo">復原</button>${(n => n ? `<span class="muted small">　之前還有 ${n} 檔，可接著復原</span>` : '')((App.undoMore || []).filter(p => !App.watch.has(p[0][0])).length)}</div>` : ''}
      <div class="sec-h">${stk || !etfs.length ? '<h2>自選</h2>' : '<h2>自選 ETF</h2>'}<span id="wSave" class="muted small">${App.saveTxt?.() ?? '存在這個瀏覽器裡，換裝置不會同步'}${stk || HV || ep || !etfs.length ? '' : `。${eD}；成交量為張`}</span><span class="sp"></span>${list.length ? App.screen === null ? `<span class="muted small">表現、基本面資料${App.screenErr?.net ? '連線失敗' : '尚未產生'} <button type="button" class="chip" data-retry>重新載入</button></span>` : segHTML('wcolSeg', [['flow', '資金'], ['perf', '表現'], ['chip', '籌碼'], ['fund', '基本面'], ['hold', '持股']], wc) : etfs.length ? segHTML('wcolSeg', [['flow', '行情'], ...pf ? [['perf', '表現']] : [], ['hold', '持股']], HV ? 'hold' : ep ? 'perf' : 'flow') : ''}${stk && !list.length ? spanSeg(span) : ''}${cmpGo('cmpS', list, '股票')}${cmpGo('cmpE', etfs, ' ETF')}${list.length || etfs.length ? `<button class="chip" id="watchEdit">${App.watchEdit ? '完成' : '編輯'}</button><button class="chip" id="watchShare">分享清單</button>` : ''}<button class="chip" id="wBak" aria-expanded="${App.bak != null}">備份／匯入</button></div>
      ${App.bak != null ? BAK_HTML : ''}
      ${stk ? `<div class="card">${list.length ? HV ? holdCap(HV, App.latest) + holdTable(HV.s, false, HV) : wc === 'flow' ? stockTable(list, span, true) : watchColTable(list, wc)
        : '<div class="empty">還沒有自選股。打開任一檔個股或 ETF，按名稱旁的「☆ 加入自選」；或在上方搜尋，按清單右側的 ☆ 直接加入。<div style="margin-top:10px"><button class="chip" id="watchFind">搜尋股票</button></div></div>'}</div>` : ''}
      ${etfs.length ? `${stk ? '<div class="sec-h" style="margin-top:12px"><h2>ETF</h2>' + (HV || ep ? '' : `<span class="muted small">${eD}；成交量為張</span>`) + '</div>' : ''}
      <div class="card">${HV ? (list.length ? '' : holdCap(HV, App.latest)) + holdTable(HV.e, true, HV) : ep ? etfWatchPerf(etfs, App.latest.etfs.ix) : etfWatchTable(etfs)}</div>` : ''}${HV ? '<div class="card w-dv" hidden></div>' : ''}${gone.length ? watchGone(gone) : ''}${App.latest.nx ? watchNx() : ''}${App.latest.ir ? watchIr() : ''}
      ${ev.length || rv.length ? `<div class="card w-ev"><div class="sec-h"><h2>近期新訊號、處置／注意、重大訊息</h2><span class="muted small">只描述發生了什麼，不代表之後的走勢</span></div>
      <div class="al-grp"><h3>${D} 新出現　<span class="muted small">${evN.length} 檔${(z => !z ? '' : `（${z.m.length > 1 ? '' : z.m[0] === 'TWSE' ? '上市' : '上櫃'}注意股尚未收到）`)(App.latest.alerts?.late)}</span></h3>${evN.map(evRow).join('') || `<div class="muted small">${D} 沒有新出現的</div>`}</div>
      ${rv.length ? `<div class="al-grp"><h3>這次收到營收　<span class="muted small">${rv.length} 檔；本站收到的日子，不一定是公司公布日</span></h3><div class="small" style="line-height:1.9">${rvs(rv.slice(0, 12))}${rv.length > 12 ? `<details><summary style="color:var(--blue);cursor:pointer">另有 ${rv.length - 12} 檔</summary>${rvs(rv.slice(12))}</details>` : ''}</div></div>` : ''}
      ${evM.length ? `<div class="al-grp"><h3>${md(App.latest.mn.d)} ${evM.some(([, s]) => s.mnr[0] > App.latest.mn.d) ? '起' : ''}有重大訊息　<span class="muted small">${evM.length} 檔${(n => n ? `；另有 ${n} 檔列在上面` : '')(evN.filter(([, s]) => s.mnr && s.mnr[0] >= App.latest.mn.d).length)}</span></h3>${evM.map(evRow).join('')}</div>` : ''}
      ${evO.length ? `<details class="al-box al-grp ev-box"${App.evOpen ?? !(evN.length && window.matchMedia?.('(max-width:720px)').matches) ? ' open' : ''}><summary class="sec-h"><h3>前幾天　<span class="muted small">${evO.length} 檔</span></h3><span class="sp"></span><i></i></summary>${evO.map(evRow).join('')}</details>` : ''}<details class="note small" style="margin-top:6px"><summary>新出現${ev.some(([, s]) => s.mnr) ? '、重大訊息' : ''}怎麼算<i>說明</i></summary><div>新出現 = ${D} 才有的新訊號、當天列為注意股、當天或下一交易日開始處置${ev.some(([, s]) => s.mnr) ? `。重大訊息 = 近 7 天（到 ${md(App.latest.mn.d)} 發言日為止）公開資訊觀測站的公告則數，含更正與補充，不分類；主旨只列 ${md(App.latest.mn.d)} 的，每檔最多 2 則，其他請點股票看。官方當天的公告隔天才收到，所以不算新出現；本站沒收到的日子不會算入` : ''}</div></details></div>` : ''}
      ${list.length || etfs.length ? '<div class="muted small w-tip">按「✕」從自選移除；按住「≡」上下拖曳調整順序（也可按上下鍵）。完成後按「完成」</div>' : ''}</section>`;
  if ($('#rspanSeg')) onSeg('rspanSeg', v => { localStore('rspan', null, v); renderWatch(); });
  if ($('#wcolSeg')) onSeg('wcolSeg', v => { App.watchCols = v; renderWatch(); });
  $('#view details.ev-box')?.addEventListener('toggle', e => { App.evOpen = e.target.open; });
  $('#watchShare')?.addEventListener('click', () => shareWatch());
  $('#watchAddOk')?.addEventListener('click', () => { watchAddList(S, R).add.forEach(c => App.watch.add(c)); saveWatch(); App.watchAdd = null; renderWatch(); });
  $('#watchAddNo')?.addEventListener('click', () => { App.watchAdd = null; renderWatch(); });
  $('#wBak')?.addEventListener('click', e => {                           // 第 127 輪 QA118-7（R619）：只加上、拿掉備份卡片，不重畫表格，填到一半的持股還在
    App.bak = App.bak == null ? '' : null; e.currentTarget.setAttribute('aria-expanded', App.bak != null);
    if (App.bak == null) return $('#view .w-bak').remove();
    e.currentTarget.parentNode.insertAdjacentHTML('afterend', BAK_HTML); bakWire($('#view .w-bak'));
  });
  if (App.bak != null) bakWire($('#view .w-bak'));
  watchGestures($('#view .watch'));
  if (HV) holdWire($('#view .watch'));
  $('#watchFind')?.addEventListener('click', () => $('#q').focus());
  $('#view').addEventListener('click', onRowClick);
  $('#view').addEventListener('click', onEtfRow);
}
// 第 32 輪 F32-1：自選頁的「表現」「基本面」欄位組（沿用選股結果表的欄位定義；screen.json 第一次用到時才載入）
const WATCH_COLS = { perf: ['r5', 'r20', 'r60', 'hd', 'b20', 'mn'], chip: ['n20', 'm5p', 'mu', 'l5', 'lp', 'kh4', 'fh'], fund: ['ry', 'ey', 'pe', 'dy', 'pbp', 'ld', 'mn'] };   // 第 64 輪 F64-1、F64-2：加上市櫃日期、重大訊息（欄定義沿用 SCR_COLS）
function watchColTable(list, wc, S = App.screen) {
  if (!S) { loadScreen().then(() => location.hash === '#/watch' && renderWatch());   // 第 146 輪 F145-17（R780）：下面先放看不見的同一張表，讀完時後面的卡片不會被推開
    return `<div style="height:0"><div class="empty">載入中…</div></div><div style="visibility:hidden" aria-hidden="true">${watchColTable(list, wc, { d: App.latest.date, rows: {} })}</div>`; }
  const mn = App.latest?.mn ? `；重大訊息 = 近 7 天（到 ${md(App.latest.mn.d)} 發言日為止）公開資訊觀測站的公告則數，日期是最近一則的發言日` : '';   // 第 64 輪 F64-2
  const y1 = wc === 'fund' ? markNote(list.map(([c]) => S.rows[c] || {})) : '';   // QA152-1
  return y1 + `<div class="muted small tbl-cap">${wc === 'perf' ? `報酬、乖離為 ${md(S.d)} 收盤；距 52 週高 = (52 週高 − 收盤) ÷ 52 週高${App.wIx?.(list) || ''}`
    : wc === 'chip' ? `法人 20 日到 ${S.fd ? md(S.fd) : '--'}（估算金額）；${[['融資', S.md], ['借券', S.sd]].map(([t, x]) => `${t} = 上市 ${x?.TWSE ? md(x.TWSE) : '--'}、上櫃 ${x?.TPEx ? md(x.TPEx) : '--'}`).join('；')}（單位是張）；使用率 = 融資餘額 ÷ 融資限額；融資原本很少的，百分比會很大；借券含避險、套利，不等於看空；千張 = 持股超過 1,000 張的比率，每週一次${S.shd && S.shd4 ? `（${md(S.shd)} 和 ${md(S.shd4)} 比）` : ''}`   // 第 191 輪 A191-1（R1121）
    : `營收、EPS 為各股最新一期，和欄名的月份、季別不同時另外標示；淨值比位置 = 近一年中淨值比小於或等於今天的天數比例（越低越接近一年最低）；上市櫃日期 = 官方上市、上櫃日期（目前所在市場），滿幾年以 ${md(S.d)} 計算`}${wc === 'chip' ? '' : mn}</div>` +
    screenTable(list.map(([c, s]) => screenRow(c, s, S)), WATCH_COLS[wc], { rm: true, cap: wc === 'fund' });
}
// 第 32 輪 F32-2：分享連結只帶代號；去重、最多 200 個，只加入認得且還不在自選的（接在後面）
function watchAddList(S, R) {
  const A = [...new Set(App.watchAdd.filter(Boolean).map(c => c.toUpperCase()))], B = A.slice(0, 200);
  const ok = B.filter(c => /^[0-9A-Z]{4,6}$/.test(c) && (S[c] || R[c]));
  return { more: A.length > 200, ok, add: ok.filter(c => !App.watch.has(c)), bad: B.filter(c => !ok.includes(c)) };
}
function watchAddNote(S, R) {
  const { more, ok, add, bad } = watchAddList(S, R), nm = c => esc((S[c] || R[c]).n);
  return `<div class="flow-note">${add.length ? `要把以下 ${add.length} 檔加入自選嗎？${add.map(nm).join('、')}　<button class="chip" id="watchAddOk">加入</button> <button class="chip" id="watchAddNo">取消</button>`
    : `分享連結裡沒有可以加入的股票。　<button class="chip" id="watchAddNo">關閉</button>`}` +
    (ok.length > add.length ? `<div class="muted small">${ok.length - add.length} 檔已在自選</div>` : '') +
    (bad.length ? `<div class="muted small">略過 ${bad.length} 個不認得的代號：${esc(bad.slice(0, 10).map(c => c.slice(0, 12)).join('、'))}${bad.length > 10 ? '…' : ''}</div>` : '') +
    (more ? '<div class="muted small">連結超過 200 個代號，只讀前 200 個</div>' : '') + '</div>';
}
// 有系統分享時用系統分享（取消就不顯示）；否則複製到剪貼簿；都不行時顯示連結讓使用者自己複製
async function shareWatch() {
  const S = App.latest.stocks, R = App.latest.etfs?.rows || {};
  const url = location.href.split('#')[0] + '#/watch?add=' + [...App.watch].filter(c => S[c] || R[c]).join(',');
  let ok = false;
  try {
    if (navigator.share) { await navigator.share({ title: '自選清單', url }); return; }
    await navigator.clipboard.writeText(url); ok = true;
  } catch (e) { if (e.name === 'AbortError') return; }
  App.watchShare = { url, ok };
  renderWatch();
}
// 第 118 輪 Q42-4（R557～R562）：備份／匯入。持股只出現在這兩個文字框（不進網址、不送出、不印到主控台；spellcheck 關閉，瀏覽器的線上拼字檢查不會送出）
// App.bak = 貼上的文字，null = 沒有打開；離開自選頁就清掉
const BAK_HTML = `<div class="card w-bak" style="margin-bottom:10px"><div class="small"><b>備份</b>　複製這段文字，到另一台裝置（或另一個網址）的自選頁，按「備份／匯入」貼上。<b>內含你的持股股數與成本，請不要公開或傳給別人。</b><br>用 Safari（含 iPhone）時，使用 Safari 滿 7 天而沒有點過這個網站，瀏覽器可能自動清掉自選與持股，請不時備份。</div>
  <textarea class="w-url" rows="4" wrap="off" readonly spellcheck="false" autocomplete="off" aria-label="備份文字"></textarea><button class="chip" data-copy style="margin:6px 0 12px">複製</button> <span class="small" role="status"></span>
  <div class="small"><b>匯入</b>　貼上備份文字，或試算表的「代號、名稱、股數、平均成本」四欄。會先列出內容，按「匯入」才寫入；這裡原有、文字裡沒有的自選與持股都會保留。</div>
  <textarea class="w-url" rows="4" wrap="off" spellcheck="false" autocomplete="off" aria-label="貼上要匯入的文字" style="font-size:16px"></textarea><div class="small" role="status" style="margin-top:6px;overflow-wrap:anywhere"></div></div>`;
const bakName = c => { const L = App.latest; return (L.stocks[c] || L.etfs?.rows[c] || L.gone?.[c])?.n; };
const bakText = () => { const H = holdLoad(); return ['代號\t名稱\t股數\t平均成本', ...[...App.watch].map(c => [c, bakName(c) || '', ...H[c] ? [H[c][0], (H[c][1] / 100).toFixed(2)] : []].join('\t'))].join('\n'); };
// 一行一檔：代號、名稱（可省略）、股數、平均成本（後兩個一起有或一起沒有），中間是 Tab 或空白；全形轉半形
function bakPlan(text) {
  const H = holdLoad(), P = { add: [], upd: [], same: 0, bad: [] }, seen = new Set(), flat = t => t.replace(/[！-～]/g, x => String.fromCharCode(x.charCodeAt(0) - 0xFEE0)).replace(/\s+/g, ' ').trim();   // 不用 NFKC：「950.5²」會變成 950.52
  let odd = false;                                                      // QA118-1：標題列寫的欄位順序或單位不同，後面的行都不收
  text.split(/\r\n?|\n/).forEach((raw, i) => {
    const s = flat(raw), a = s.split(' ')[0], c = a.toUpperCase();
    const n = flat(bakName(c) || ''), t = s.slice(a.length) + ' ', no = why => P.bad.push([i + 1, raw.trim(), why]);
    odd = odd || /^\D/.test(s) && /(成本|均價).*股數|張數/.test(s);
    if (!s || a === '代號' && !odd) return;
    if (odd) return no('標題列的欄位要依序是代號、名稱、股數、平均成本');
    // 第 200 輪 B200-1（R1174）：試算表會去掉代號開頭的 0（006208 → 6208 是別檔股票）。不自動補，名稱是另一檔時不收並寫出代號
    const z = /^\d{2,5}$/.test(c) && ['0', '00', '000'].map(o => o + c).find(k => { const m = flat(bakName(k) || ''); return m && t.startsWith(` ${m} `); });
    if (z) return no(`代號可能少了開頭的 0：這個名稱是 ${z}`);
    if (!/^[0-9A-Z]{4,6}$/.test(c) || !n && !App.watch.has(c)) return no('找不到這個代號');
    if (seen.has(c)) return no('代號重複，只用第一次出現的');
    const v = (n && t.startsWith(` ${n} `) ? t.slice(n.length + 1) : t.replace(/^ \p{L}\S*/u, '')).trim(), T = raw.trim().split('\t').map(flat);
    const A = T.length > 2 && T[0] === a ? T.slice(T[1] && T[1] !== n && !/^\p{L}/u.test(T[1]) ? 1 : 2) : v ? v.split(' ') : [], h = A.length ? [tlNum(A[0], 0), tlC(A[1])] : null;   // 有 Tab 就照欄位，空的一格不往前補
    if (h && (A.length > 2 || !(h[0] > 0 && h[1] > 0) || A.some(z => z.includes(',') && !/^\d{1,3}(,\d{3})+(\.\d+)?$/.test(z)))) return no('股數或平均成本讀不懂');
    seen.add(c);
    if (!App.watch.has(c)) P.add.push([c, h]); else if (h && String(h) !== String(H[c])) P.upd.push([c, h, H[c]]); else P.same++;
  });
  return P;
}
function bakNote(P) {
  const hv = h => `${fmt(h[0])} 股、成本 ${fmt(h[1] / 100, 2)}`, li = (t, A) => A.length ? `<div style="margin-top:6px"><b>${t}</b>${A.map(x => `<div>${x}</div>`).join('')}</div>` : '', nm = c => `${esc(bakName(c) || '')} ${c}　`;
  return li(`會加入 ${P.add.length} 檔`, P.add.map(([c, h]) => nm(c) + (h ? hv(h) : '只加自選，沒有持股'))) + li(`會更新 ${P.upd.length} 檔`, P.upd.map(([c, h, o]) => `${nm(c)}${o ? hv(o) : '沒有持股'} → ${hv(h)}`)) +
    (P.same ? `<div style="margin-top:6px">${P.same} 檔已在自選，不用更新</div>` : '') +
    li(`看不懂 ${P.bad.length} 行，不會匯入`, P.bad.slice(0, 20).map(([i, s, why]) => `第 ${i} 行「${esc(s.slice(0, 40))}${s.length > 40 ? '…' : ''}」：${why}`).concat(P.bad.length > 20 ? '…' : [])) + (P.bad.length ? '<div class="muted">股數為正整數；平均成本大於 0、最多 2 位小數；兩個都填或都不填。</div>' : '') +
    (P.add.length + P.upd.length ? '<button class="chip" data-ok style="margin-top:8px">匯入</button>' : P.same + P.bad.length ? '<div style="margin-top:6px">沒有要匯入的內容</div>' : '');
}
function bakWire(el) {
  const [out, inp] = el.querySelectorAll('textarea'), [msg, box] = el.querySelectorAll('[role="status"]');
  let P, shown;
  const show = () => { App.bak = inp.value; syncWatch(); P = bakPlan(App.bak); box.innerHTML = shown = bakNote(P); };
  out.value = bakText(); inp.value = App.bak; show();
  inp.addEventListener('input', show);
  out.addEventListener('focus', () => { out.value = bakText(); });       // QA118-3：打開後改過持股或順序，自行選取時也是現在的內容
  el.querySelector('[data-copy]').addEventListener('click', async () => {
    out.value = bakText();
    try { await navigator.clipboard.writeText(out.value); msg.textContent = '已複製'; }
    catch (e) { out.focus(); out.select(); msg.textContent = '無法自動複製，文字已選取，請自行複製'; }
  });
  box.addEventListener('click', e => {
    if (!e.target.closest('[data-ok]')) return;
    const was = shown;
    show();
    if (shown !== was) return box.insertAdjacentHTML('afterbegin', '<div><b>自選或持股剛改過，請再看一次</b></div>');
    const all = [...P.add, ...P.upd];
    all.forEach(([c]) => App.watch.add(c)); saveWatch();                  // 先存自選再存持股（R545）
    const H = holdLoad(); all.forEach(([c, h]) => { if (!h) return; holdSwap(c, H[c], h); H[c] = h; if (App.dr) delete App.dr[c]; });   // 這次匯入的以匯入的為準，不放回填到一半的
    const ok = holdSave(H) && watchRaw === JSON.stringify([...App.watch]);
    App.bak = ''; App.watchLate = false; renderWatch();
    $('#view .w-bak').lastElementChild.textContent = ok ? `已加入 ${P.add.length} 檔、更新 ${P.upd.length} 檔${P.bad.length ? `；看不懂的 ${P.bad.length} 行沒有匯入` : ''}` : '這個瀏覽器無法儲存（可能是私密視窗或封鎖網站資料），重新整理後會消失';
    if (App.kb) $('#wBak').focus({ preventScroll: true });
  });
}
// 自選頁每列：「✕」移除（走 onRowClick 的 data-unwatch，可復原）、「≡」拖曳排序；兩顆鈕只在編輯模式顯示
const wCtl = c => `<button class="wdel" data-unwatch="${c}" title="從自選移除" aria-label="從自選移除">✕</button><button class="wh" data-drag="${c}" title="拖曳調整順序（也可按上下鍵）" aria-label="調整順序">≡</button>`;
// 第 178 輪 QA174-2（R1060、R1061）：只移動被拖的那一檔（tr），放到畫面上越過的鄰列旁邊；其他檔照瀏覽器裡最新的順序，別的分頁剛排好的不會被蓋掉。up = 往上移；鄰列已被別的分頁移除時再看下一列
function saveWatchOrder(tb, tr, up) {
  syncWatch();
  const id = r => r.dataset.code || r.dataset.etf, c = id(tr), W = [...App.watch].filter(x => x !== c);
  let s = tr;
  do s = up ? s.nextElementSibling : s.previousElementSibling; while (s && !App.watch.has(id(s)));
  if (s && App.watch.has(c)) { W.splice(W.indexOf(id(s)) + (up ? 0 : 1), 0, c); App.watch = new Set(W.sort((a, b) => !App.latest?.stocks[a] - !App.latest?.stocks[b])); }   // QA178-1：股票排在 ETF 前面（今日頁只列前 5 檔），同類的順序不變
  const T = [...tb.rows].map(id), codes = [...App.watch].filter(x => T.includes(x));
  tb.closest?.('.watch')?.querySelector(tr.dataset.code ? '#cmpS' : '#cmpE')?.setAttribute('href', '#/compare/' + codes.slice(0, 4).join(','));   // 第 107 輪：「比較 →」跟著新順序
  saveWatch();
}
// 監聽掛在每次重畫的 section 上（不掛 #view，避免累積）
function watchGestures(sec) {
  if (!sec) return;
  sec.addEventListener('toggle', e => { const k = e.target.closest('.w-dv') ? 'dv' : e.target.closest('.w-dy') ? 'dy' : e.target.closest('.nx-past') ? 'nx' : ''; if (k) (App.wOpen ??= {})[k] = e.target.open; }, true);   // 第 190 輪 A190-1（R1118）：看個股再返回時維持展開
  $('#watchEdit')?.addEventListener('click', e => {
    App.watchEdit = sec.classList.toggle('editing'); if (!App.watchEdit) App.dr = null;   // QA146-1：在別的欄位組按完成也不留
    e.currentTarget.textContent = App.watchEdit ? '完成' : '編輯';
  });
  // 編輯模式：點表格列不進個股頁（「✕」照常交給 onRowClick）
  sec.addEventListener('click', e => {
    if (sec.classList.contains('editing') && e.target.closest('tbody tr') && !e.target.closest('.wdel')) { e.stopPropagation(); e.preventDefault(); }
  }, true);
  // 換位的相鄰列從原位置滑到新位置（FLIP）
  const flip = (s, move) => {
    const y = s.offsetTop;
    move();
    const d = y - s.offsetTop;
    if (d) s.querySelectorAll('td').forEach(td => td.animate?.([{ transform: `translateY(${d}px)` }, { transform: 'none' }], { duration: 160, easing: 'ease-out' }));
  };
  sec.querySelectorAll('.wh').forEach(h => {
    const tr = h.closest('tr'), tb = tr.parentElement;
    let y0 = 0, top0 = 0, cy = 0, raf = 0, i0 = 0;   // y0 用頁面座標（含捲動量）：拖到邊緣自動捲動時，列仍跟著手指
    const move = () => {
      const c = top0 + cy + scrollY - y0 + tr.offsetHeight / 2, mid = r => r.offsetTop + r.offsetHeight / 2;
      let s;            // 搬動相鄰列、不搬被拖的列（被拖的列離開 DOM 會失去 pointer capture）；一次移動很遠時連跳多列
      while ((s = tr.previousElementSibling) && c < mid(s)) flip(s, () => tr.after(s));
      while ((s = tr.nextElementSibling) && c > mid(s)) flip(s, () => tr.before(s));
      tr.style.setProperty('--dy', `${top0 + cy + scrollY - y0 - tr.offsetTop}px`);   // 被拖的列跟著手指走
    };
    // 第 27 輪 D27-09：手指在畫面上下 90px 內時自動捲動（底部有選單、頂部有頂欄）
    const edge = () => { const v = cy < 90 ? -10 : cy > innerHeight - 90 ? 10 : 0;
      raf = v && tr.classList.contains('dragging') ? (scrollBy(0, v), move(), requestAnimationFrame(edge)) : 0; };
    h.addEventListener('pointerdown', e => {
      e.preventDefault(); h.setPointerCapture(e.pointerId);
      cy = e.clientY; y0 = cy + scrollY; top0 = tr.offsetTop; i0 = tr.rowIndex;
      tr.classList.add('dragging');
    });
    h.addEventListener('pointermove', e => {
      if (!tr.classList.contains('dragging')) return;
      cy = e.clientY; move();
      if (!raf) edge();
    });
    const end = () => {
      if (!tr.classList.contains('dragging')) return;
      cancelAnimationFrame(raf); raf = 0;
      const d = parseFloat(tr.style.getPropertyValue('--dy')) || 0;
      tr.classList.remove('dragging'); tr.style.removeProperty('--dy');
      if (d) tr.querySelectorAll('td').forEach(td => td.animate?.([{ transform: `translateY(${d}px)` }, { transform: 'none' }], { duration: 160, easing: 'ease-out' }));   // 放開後落回定位
      if (tr.rowIndex !== i0) saveWatchOrder(tb, tr, tr.rowIndex < i0);
    };
    ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(t => h.addEventListener(t, end));
    h.addEventListener('keydown', e => {
      const s = e.key === 'ArrowUp' ? tr.previousElementSibling : e.key === 'ArrowDown' ? tr.nextElementSibling : null;
      if (!s) return;
      e.preventDefault();
      flip(s, () => e.key === 'ArrowUp' ? tr.after(s) : tr.before(s));
      saveWatchOrder(tb, tr, e.key === 'ArrowUp');
    });
  });
}
// 第 20 輪 F20-1：自選頁的 ETF 表（ETF 列表的前 4 欄，資料為 latest.etfs.rows）
function etfWatchTable(list) {
  return '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>ETF</th><th>收盤</th><th>漲跌</th><th>成交量</th><th>成交額</th><th>近一年配息</th><th>配息率</th><th>最近除息</th></tr></thead><tbody>' +
    list.map(([c, r]) => `<tr data-etf="${c}"><td class="nm">${wCtl(c)}<b>${esc(r.n)}</b><span>${c} ${r.m === 'TWSE' ? '上市' : '上櫃'}</span>${holdTag(c)}</td>
      <td class="num ${cls(r.ch)}">${pfmt(r.c)}</td>${r.c != null && !r.p && r.dvd === App.latest.date ? '<td class="num flat" title="除息日的開盤參考價扣掉配息，收盤減前一日收盤會含配息">除息</td>'
        : `<td class="num ${cls(r.ch)}${r.rel ? ` rel" title="相對 ${md(r.rel)} 收盤（前一交易日無成交）` : ''}">${r.c == null ? '無成交' : sgn(r.p) + '%'}</td>`}
      <td class="num">${fmt(r.v)}</td><td class="num">${tvf(r.tv, /[KC]$/.test(c) ? 0 : r.v, 2)}</td>
      <td class="num">${r.dvc == null ? '--' : r.dvc.toLocaleString('zh-TW', { maximumFractionDigits: 4 })}</td><td class="num">${r.dvc > 0 && r.c > 0 ? fmt(r.dvc / r.c * 100, 2) + '%' + (r.y1 ? '<span class="sub2" title="掛牌未滿一年，近一年配息只含掛牌以來的配息">未滿一年</span>' : '') : '--'}</td>
      <td class="num">${r.dvd ? md(r.dvd) + `<span class="sub2">${r.dvn != null ? r.dvn + ' 天填息' : r.dvx ? '中斷' : '未填息'}</span>` : '--'}</td></tr>`).join('') + '</tbody></table></div>' +
    '<div class="muted small h-note">配息率 = 近一年配息 ÷ 今日收盤，股價下跌時會變高；最近除息的第二行是填息狀態，算法同 ETF 列表。</div>';   // 第 42 輪 F42-5
}
// 第 47 輪 F47-6：自選 ETF 表「表現」（含息報酬；欄位、加權同期同 ETF 列表的 EPF_COLS）
// 第 212 輪 QA212-1：ETF 行情還沒更新的市場與日期（例「上市 12/23」）；都是當天時是空字串
App.etfOld = () => Object.entries(App.latest.etfs?.dates || {}).filter(([, d]) => d < App.latest.date).map(([m, d]) => `${m === 'TWSE' ? '上市' : '上櫃'} ${md(d)}`).join('、');
function etfWatchPerf(list, ix) {
  const line = EPF_COLS.filter(([, k]) => ix && ix[k] != null).map(([, k, l]) => `${l} ${sgn(ix[k])}%`).join('、');
  const nm = (c, r) => `${wCtl(c)}<b>${esc(r.n)}</b><span>${c} ${r.m === 'TWSE' ? '上市' : '上櫃'}</span>${holdTag(c)}`;   // 名稱欄同 etfWatchTable
  // 第 67 輪 F67-2（F51-延伸c）：加權報酬指數（含息）同期 = latest.ixr.pf 的 20、60、y、w（基準日同 etfs.ix）；ixr 不是今天或沒有 → 不輸出
  const X = App.latest.ixr, xr = X && X.d === App.latest.date ? EPF_COLS.map(([, k, l]) => [l, X.pf.find(r => String(r[0]) === k)?.[2]]).filter(([, v]) => v != null).map(([l, v]) => `${l} ${sgn(v)}%`).join('、') : '';
  return `<div class="muted small tbl-cap">含息報酬為 ${md(App.latest.date)} 收盤${(d => d ? `（ETF 行情還停在 ${d}）` : '')(App.etfOld?.())}${line ? `；加權指數同期：${line}（價格指數，不含股息）` : ''}${xr ? `；加權報酬指數（含息）同期：${xr}` : ''}</div>` +
    `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>ETF</th><th>收盤</th>${EPF_COLS.map(c => `<th>${c[2]}</th>`).join('')}</tr></thead><tbody>` +
    list.map(([c, r]) => `<tr data-etf="${c}"><td class="nm">${nm(c, r)}</td>` +
      (r.c == null ? `<td class="num flat">無成交</td>` : `<td class="num ${cls(r.ch)}">${pfmt(r.c)}</td>`) +
      EPF_COLS.map(([k]) => `<td class="num ${cls(r[k])}">${r[k] == null ? '--' : sgn(r[k]) + '%'}</td>`).join('') + '</tr>').join('') + '</tbody></table></div>' +
    '<div class="muted small h-note">含息報酬 = 配息在除息日以參考價再投入同一檔，算法同 ETF 列表「表現」，不含手續費與稅' +   // 分兩段：test_iter46 的反證要 ETF_PF_NOTE 那句在 app.js 只出現一次
      '；「--」= 基準日時本站還沒有這檔的成交；今天無成交時用最後成交的收盤。加權指數是價格指數，不含股息。</div>';
}
// 第 47 輪 F47-1c：自選頁「即將除權息」卡（latest.nx = {代號: [日期, 類型, 現金]}；依除權息日、同日依自選順序）。沒有就輸出空字串
// 估計可領（R60）= 股數 × 預告每股現金，BigInt 整數運算、元以下捨去（0.29 × 100 用浮點會變 28）；現金超過 8 位小數不估計
const nxKind = t => t === '息' ? '除息' : t === '權' ? '除權' : t === '增' ? '除權（現金增資）' : '除權息';   // 同 stock.js nxText
// 第 85 輪 F82-4：自選裡沒有最新行情的代號（latest.json 沒有，不另外讀檔）；「移除」走 onRowClick 的 data-unwatch（可復原）
// 第 170 輪 U169-A2（R1002）：換股的暫停交易約 6、7 個交易日，最後成交在資料日前 30 天內的股票才多寫這個可能；更早停止的照舊
const GONE_OLD = '可能已停止買賣、下市或改代號', goneWhy = d => d && Date.parse(App.latest.date) - Date.parse(d) <= 30 * 864e5 ? '可能是減資、面額變更、合併等原因暫停交易，也' + GONE_OLD : GONE_OLD;
function watchGone(gone) {
  const H = holdLoad(), G = App.latest.gone || {};   // 第 101 輪 Q99-4：有 latest.json gone 的補名稱
  return `<div class="card w-gone" style="margin-top:12px"><div class="sec-h"><h2>沒有最新行情</h2><span class="muted small">${md(App.latest.date)} 的行情清單沒有這 ${gone.length} 個代號${gone.every(c => G[c]?.m) ? '' : (gone.some(c => G[c]?.m) ? '，下方沒有列公告的' : '，') + goneWhy(gone.filter(c => !G[c]?.m).map(c => G[c] && !G[c].e ? G[c].d : '').sort().at(-1))}</span></div>` +
    gone.map(c => `<div class="al-row"><a href="#/stock/${esc(c)}"><b>${esc(c)}</b>${G[c] ? ` ${esc(G[c].n)}` : ''}</a>${H[c] ? `　<span class="small nw">持股 ${fmt(H[c][0])} 股，不在合計內</span>` : ''}　<button class="chip" data-unwatch="${esc(c)}">移除</button></div>${G[c]?.m ? `<div class="muted small">本站收錄的重大訊息 ${G[c].m[0].replaceAll('-', '/')}：「${esc(G[c].m[1])}」（官方主旨原文${G[c].m[2] ? '，不代表恢復交易的日期' : ''}）</div>` : ''}`).join('') +
    '<div class="muted small">這些代號不列入行情表與持股合計。按代號看本站留存的最後資料（不一定有）；按「移除」會從自選刪除，已填的持股一起刪除，可按「復原」。</div></div>';
}
// 第 182 輪 B5（R1084）：自選「表現」的大盤同期（latest.index 的近 60 日收盤，5、20 日算得出來）；只列清單裡有的市場
App.wIx = list => {
  const t = [['TWSE', 'TAIEX', '加權指數'], ['TPEx', 'TPEX', '櫃買指數']].map(([m, k, n]) => {
    const x = App.latest.index?.[k], r = i => `${i} 日 ${sgn((x.s.at(-1) / x.s.at(-1 - i) - 1) * 100)}%`;
    return x?.date === App.latest.date && x.s?.length > 20 && x.s.at(-6) && x.s.at(-21) && list.some(([, s]) => s.m === m) ? `${n} ${r(5)}、${r(20)}` : ''; }).filter(Boolean);
  return t.length ? `。同期：${t.join('；')}（指數不含股息）` : '';
};
function watchNx() {
  const L = App.latest, NX = L.nx || {}, R = (L.etfs && L.etfs.rows) || {}, O = [...App.watch].map(c => [c, L.stocks[c] || R[c]]).filter(x => x[1]);
  const T = O.filter(x => x[1].xd).map(x => [...x, L.date, ...x[1].xd]);           // 第 156 輪 F156-2（R905）：資料日當天除權息的列在最前面
  const W = O.filter(x => NX[x[0]]).map(x => [...x, ...NX[x[0]]]).sort((a, b) => a[2] < b[2] ? -1 : a[2] > b[2] ? 1 : 0);
  const P = O.filter(x => L.xr?.[x[0]]).flatMap(x => L.xr[x[0]].map(r => [...x, ...r])).sort((a, b) => a[2] < b[2] ? 1 : a[2] > b[2] ? -1 : 0);   // 第 182 輪 B6（R1085）：近 14 天已除權息
  if (!T.length && !W.length && !P.length) return '';
  const H = holdLoad();
  const f = '預告，以公司或發行人公告為準';
  return `<div class="card w-nx"><div class="sec-h"><h2>${T.length || !W.length ? '' : '即將'}除權息</h2><span class="muted small">${T.length ? `${md(L.date)} 當天 ${T.length} 檔${W.length ? `；之後 ${W.length} 檔是${f}` : ''}` : W.length ? f : ''}</span></div>` + T.concat(W).map(([c, s, d, t, x], i) => {
    const q = x > 0 && H[c] ? tlBig(String(x), 8) : null, day = i < T.length;
    return `<div class="al-row"><a href="#/stock/${c}"><b>${esc(s.n)}</b></a>　<span class="nw">${md(d)} ${nxKind(t)}</span>` +
      (x == null ? `　<span class="nw">${day ? '現金股利見公司公告' : '金額待公告'}</span>` : x > 0 ? `　<span class="nw">${L.stocks[c] ? '現金股利' : '配息'} ${dfmt(x, 8)} 元</span>` : '') +
      (q == null ? '' : `　<span class="nw">估計可領 ${fmt(Number(BigInt(H[c][0]) * q / 10n ** 8n))} 元</span>`) + (day ? '' : `　<a class="small" href="#/tools/dv?c=${c}">試算 →</a>`) + '</div>'; }).join('') +
    (P.length ? `<details class="note small nx-past"${App.wOpen?.nx ? ' open' : ''}><summary>近 14 天已除權息 ${new Set(P.map(x => x[0])).size} 檔<i>說明</i></summary><div>${P.map(([c, s, d, t, x]) => `<div><a href="#/stock/${c}"><b>${esc(s.n)}</b></a>　<span class="nw">${md(d)} ${nxKind(t)}</span>${x == null ? '　現金股利見公司公告' : x > 0 ? `　<span class="nw">${c in L.stocks ? '現金股利' : '配息'} ${dfmt(x, 8)} 元</span>` : ''}</div>`).join('')}<div class="muted">除權息日前一個交易日收盤時持有才有這次股利；發放日看公司或發行人公告。</div></div></details>` : '') +
    (T.length || W.length ? `<details class="note small"><summary>資料來源與估計可領怎麼算<i>說明</i></summary><div>來自證交所、櫃買中心的除權除息${T.length || P.length ? '表與' : ''}預告表，只列${P.length ? '近 14 天、' : ''}資料日當天與之後的下一次，更早的看個股頁的股利卡；ETF 多在除息前 2～3 週才公告，沒有列出的不代表不配息。估計可領 = 持股股數 × 每股現金，元以下捨去；除權息當天才買入的沒有這次股利；未扣二代健保補充保費（ETF 依配息組成計算）與匯費，配股不估算股數，以實際入帳為準。</div></details></div>` : '<div class="muted small">來自證交所、櫃買中心的除權除息表；更早的看個股頁的股利卡。</div></div>');
}
// 第 42 輪 F42-1：持股（tw.hold = {代號: [股數, 平均成本（分）]}）。只存在這個瀏覽器，不放進任何網址、不送出（R40）
// 讀取時丟掉壞的筆；不在自選（也不在這次可復原的移除）裡的代號一併刪掉並寫回
function holdLoad() {
  const raw = localStore('hold', null), H = {}, keep = c => App.watch.has(c) || (App.watchUndo || []).includes(c) || !Array.isArray(W) || W.includes(c);   // 第 114 輪：其他分頁剛加入的不刪；自選讀不懂時都不刪（QA114-2）
  let o = null, W = null;
  try { W = JSON.parse(localStore('watch', '[]')); } catch (e) { /* 讀不懂 */ }
  try { o = JSON.parse(raw); } catch (e) { /* 壞值當作沒有存 */ }
  if (o && typeof o === 'object' && !Array.isArray(o)) Object.keys(o).forEach(c => { const v = o[c];
    if (/^[0-9A-Z]{4,6}$/.test(c) && keep(c) && Array.isArray(v) && v.length === 2 && v.every(Number.isSafeInteger) && v[0] >= 1 && v[0] < 1e12 && v[1] >= 1 && v[1] < 1e14) H[c] = v; });
  if (raw != null && JSON.stringify(H) !== raw) holdSave(H);
  return H;
}
function holdSave(H) { const s = JSON.stringify(H); localStore('hold', null, s); return localStore('hold', null) === s; }   // 寫入後讀回比對（私密視窗會失敗）
// R41 以收盤全部出售試算：呼叫 tools.js 的 tlSell（整股、零股各自套最低手續費、各自捨去證交稅）；金額為分（BigInt），手續費與證交稅為元
// D110 = A：股票 0.3%、名稱 -DR 結尾的存託憑證 0.1%、ETF 0.1%、債券 ETF（代號 B，C = 加掛外幣，D = 主動式、TL_RULES.act 起）停徵（tlTax 的期限，過期只提醒）
const holdKind = (c, x, e, today = tlToday()) => e ? (/[BC]$/.test(c) || /D$/.test(c) && today >= TL_RULES.act ? 'b' : 'e') : /-DR$/.test(x.n) ? 'd' : 's';
// 第 132 輪 F130-4（R651～R654）：近一年有分割、面額變更、大比例配股，而且成本高於換算後的最高價（合併是低於最低價，留 5% 給手續費）→ 提醒的文字；否則 ''。只提醒，不改使用者的數字
// QA132-1：b = 還沒改的 [股數, 成本]；現在的數字離換算後較近就算改好，只寫還沒改的那一格。holdSp.q = 這次瀏覽不用提醒的數字，打錯再改回來不提醒。tw.holdOk 記 {代號: 變更日}（改好後成本仍超過界線，不再提醒）或 變更日 + q（只改好股數，重新整理也記得），不存持股數字
function holdSp(L, c, h, e) {
  const s = L.sp?.[c], B = holdSp.b ||= {}, Q = holdSp.q ||= {};
  if (!s) return '';
  const E = s.slice(1), k = E.reduce((a, x) => a * x[1], 1), d = E[E.length - 1][0];
  const was = holdOk()[c], set = v => holdMark(c, v);
  if (!h) { delete B[c]; set(); return ''; }                              // 第 146 輪 F145-4：刪掉持股就忘掉「已改好」
  const b = B[c] ||= was === d + 'q' ? [h[0] / k, h[1]] : h, near = (x, y, m) => Math.abs(Math.log(x / y / m)) < Math.abs(Math.log(x / y));
  const q1 = near(h[0], b[0], k), p1 = near(h[1], b[1], 1 / k), hit = k > 1 ? h[1] > s[0] * 105 : h[1] < s[0] * 95, id = h + d;
  if (was === d || Q[c] === id || (q1 ? p1 : !p1 && !hit)) { if (was !== d) set(q1 && hit ? d : undefined); delete B[c]; Q[c] = id; return ''; }
  if (!q1 && !p1) B[c] = h;
  set(q1 ? d + 'q' : undefined);
  const n = h[0] * k, x = v => pfmt(v), y = [!q1 && [` ${fmt(h[0])} 股`, `${Math.abs(n - Math.round(n)) < 1e-6 ? '' : '約'} ${fmt(Math.floor(n + 1e-6))} 股`], !p1 && [`成本 ${fmt(h[1] / 100, 2)} `, `${q1 ? '' : '成本'} ${fmt(h[1] / k / 100, 2)}`]].filter(Boolean);
  return E.map(([t, m, g]) => `${t.replaceAll('-', '/')} ${g === 2 ? '配股' : (g ? '推測' : '') + (e ? m < 1 ? '合併' : '分割' : '面額變更')}，${m < 1 ? x(1 / m) : 1} 股變 ${m < 1 ? 1 : x(m)} 股`).join('；') +
    `。如果${y.map(v => v[0]).join('、')}是變更前的數字，應改為${y.map(v => v[1]).join('、')}${E.some(v => v[2] === 2) ? '（配股入帳後再改）' : ''}。`;
}
// 第 171 輪 U169-A4（R1014～R1018，更改 D1190）：近一年減資的提醒文字；否則 ''。減資後股價往上調，成本分不出是減資前還是減資後，所以一律提醒，按「已確認」或股數、成本都改過就不再出現
// L.cr[代號] = [[恢復交易日, 倍數（0 = 不能確定）, 1 = 退還現金, 1 = 推測、2 = 配股除權、3 = 除權可能含配股（第 198 輪 A198-1）], …]。同一年還有分割、大比例配股時不寫倍數，免得兩次換算混在一起
// tw.holdOk 的「代號 + r」記 變更日（已確認）或 變更日 + q（股數改過）、+ p（成本改過），不存持股數字；holdCut.b = 這次瀏覽先看到的 [股數, 成本]，0 = 之前已經改過
const cutKey = c => c + 'r';
function holdCut(L, c, h) {
  const A = L.cr?.[c], B = holdCut.b ||= {};
  if (!A) return '';
  // QA198-3：之後又有新的變動時，已確認過的日期（old，部分改好時接在 q、p 後面）以前的不再乘一次
  const d = A[A.length - 1][0], w = holdOk()[cutKey(c)], was = w?.startsWith(d) ? w.slice(10, 11) : null, old = was != null ? w.slice(11) : w?.length === 10 ? w : '', s = A.filter(x => x[0] > old);
  if (!h) { delete B[c]; holdMark(cutKey(c)); return ''; }
  if (was === '') return '';
  const b = B[c] ||= [was?.includes('q') ? 0 : h[0], was?.includes('p') ? 0 : h[1]];
  const k = L.sp?.[c] ? 0 : s.reduce((a, x) => a * x[1], 1), cash = s.some(x => x[2]), n = q => fmt(Math.round(q * k));
  const q1 = !b[0] || h[0] !== b[0] && k && (Math.abs(h[0] - b[0] * k) <= Math.max(1, b[0] * k * 0.01)), p1 = h[1] !== b[1];
  holdMark(cutKey(c), q1 && p1 ? d : q1 || p1 ? d + (q1 ? 'q' : 'p') + old : old || undefined);
  if (q1 && p1) return '';
  const day = s.map(x => `${x[0].replaceAll('-', '/')} ${x[3] > 1 ? x[3] === 2 ? '除權配股' : '除權（可能含配股）' : `${x[3] ? '推測' : ''}減資${k && x[2] ? '並退還現金' : ''}`}`).join('；'), Q = `${fmt(h[0])} 股`, P = `成本 ${fmt(h[1] / 100, 2)}`, bo = s.some(x => x[3] > 1), W = !bo ? '減資' : s.every(x => x[3] > 1) ? '除權' : '變動', In = bo ? '（配股入帳後再改）' : '';
  if (!k) return `${day}，請自行確認股數與成本${In}。`;
  const cost = cash ? '成本不能只用股數換算，還要考慮退還的現金，請依券商的庫存修改' : '';
  return `${day}，1,000 股約變成 ${n(1000)} 股。` + (q1 ? cash ? `${cost}。` : `如果${P} 是${W}前的數字，應改為約 ${fmt(h[1] / k / 100, 2)}。`
    : `如果 ${Q}${cash || p1 ? '' : `、${P} `}是${W}前的數字，應改為約 ${n(h[0])} 股${p1 ? '' : cash ? `；${cost}` : `、成本約 ${fmt(h[1] / k / 100, 2)}`}${In}。`);
}
// 匯入、移除時同 holdSwap：移除就忘掉；匯入的股數和原本不同時重新判斷，相同就沿用
function cutSwap(L, c, o, h) {
  if (!L.cr?.[c]) return;
  if (o && h) holdCut(L, c, o);
  const w = holdOk()[cutKey(c)];
  if (!o || !h || w && w[10] !== 'p' && h[0] !== o[0]) { delete holdCut.b?.[c]; holdMark(cutKey(c)); }
  if (h) holdCut(L, c, h);
}
const holdFix = t => `可在自選頁的「持股」修改${/減資|除權/.test(t) ? '，或按「已確認」' : ''}。`;
// 第 146 輪 F145-4（R776、R777）：這檔的持股要換成別的（匯入）或移除時，「已改好」的紀錄不能沿用。o = 原本的、h = 新的（沒有就是移除）
// 有原本的就把它換回變更前的數字當比較基準：匯入換算後的數字不提醒，匯入變更前的照樣提醒
function holdSwap(c, o, h) {
  const L = App.latest, s = L.sp?.[c], e = !L.stocks[c];
  cutSwap(L, c, o, h);
  if (!s) return;
  if (o) holdSp(L, c, o, e);
  const was = holdOk()[c], k = s.slice(1).reduce((a, x) => a * x[1], 1);
  if (!o) delete holdSp.b?.[c]; else if (was) holdSp.b[c] = [o[0] / k, was.endsWith('q') ? o[1] : o[1] * k];
  holdMark(c);
  if (h) holdSp(L, c, h, e);
}
const holdOk = () => { try { return JSON.parse(localStore('holdOk', null)) || {}; } catch (e) { return {}; } };   // 壞值當作沒有存
const holdMark = (c, v) => { const ok = holdOk(); if (ok[c] !== v) localStore('holdOk', null, JSON.stringify({ ...ok, [c]: v })); };
function holdCalc(L, codes, H, fee, today) {
  const f = tlFeePref(fee), o = { dz: Math.round(f.d * 100), m: +f.m, mo: 1 }, R = (L.etfs && L.etfs.rows) || {};
  const row = (c, x, e) => { const h = H[c], P = x.c == null ? null : Math.round(x.c * 100), fx = !!h && tlFx(c, e), sp = holdSp(L, c, h, e) + holdCut(L, c, h);
    if (!h || P == null) return { c, x, e, h, fx, sp, dt: h && '無成交' };
    const od = e && L.etfs.dates?.[x.m], old = od && od < L.date ? od : undefined;   // 第 212 輪 B212-2（R1228）：這個市場的 ETF 行情還停在較早的日子
    const kd = holdKind(c, x, e, today), S = tlSell(P, h[0], Object.assign({ r: tlTax(kd, false, today).r }, o, fx && { m: 0, mo: 0 })), T = BigInt(h[0]) * BigInt(h[1]);
    const dt = old ? md(old) : e ? (!x.p && x.dvd === L.date ? '除息' : x.ch == null ? '--' : '') : x.nt ? '無成交' : x.ch == null ? '--' : '';
    return { c, x, e, h, fx, sp, old, kd, v: S.sa, T, u: S.net - T, f: S.f, tx: S.x, dt, d: dt ? null : BigInt(Math.round(x.ch * 100)) * BigInt(h[0]) }; };
  const s = codes.filter(c => L.stocks[c]).map(c => row(c, L.stocks[c], false)), e = codes.filter(c => !L.stocks[c] && R[c]).map(c => row(c, R[c], true));
  const A = s.concat(e), all = holdSum(A), S = holdSum(s), E = holdSum(e);
  if (all.n > 1) [...A.filter(r => !r.fx), ...S.n && E.n ? [S, E] : []].forEach(r => { const p = Number(r.v) / Number(all.v) * 100; if (r.v != null) r.w = `<span class="sub2">占${p < 0.05 ? '不到 0.1' : ' ' + fmt(p, 1)}%</span>`; });   // 第 151 輪 B148-3（R833）：占比；只有一檔不寫
  return { f, today, s: { rows: s, sum: S }, e: { rows: e, sum: E }, all, x: codes.filter(c => H[c] && !L.stocks[c] && !R[c]).length };
}
// 合計只算有持股且有收盤的列；今日損益是無成交、除息、-- 的列不加，k = 這些列的檔數；fx = 不併入合計的外幣檔數
const holdSum = a => a.filter(x => x.v != null && !x.fx).reduce((S, x) => ({ n: S.n + 1, v: S.v + x.v, u: S.u + x.u, t: S.t + x.T,
  fx: S.fx, no: S.no, old: S.old, q: S.q + (x.sp ? 1 : 0), k: S.k + (x.d == null ? 1 : 0), d: S.d + (x.d == null ? 0n : x.d) }), { n: 0, k: 0, q: 0, v: 0n, d: 0n, u: 0n, t: 0n, fx: a.filter(x => x.fx).length, old: a.find(x => x.old && !x.fx && x.v != null)?.old, no: a.filter(x => x.h && x.v == null && !x.fx).length });   // no（第 210 輪 A210-1，R1215）：ETF 當天無成交、沒有收盤價的檔數
const holdEx = V => `（今日損益不含無成交、除息${V.old ? '、行情尚未更新' : ''} ${V.k} 檔${V.old ? `；其中有 ETF 是 ${md(V.old)} 的收盤` : ''}）`;   // 第 212 輪 R1228
const holdView = () => holdCalc(App.latest, [...App.watch], holdLoad(), localStore('fee', null), tlToday());
const holdY = X => { const n = Number(X); return tlS(n / 100, n % 100 ? 2 : 0); };   // 分 → 帶正負號的元，有角分時 2 位小數
const holdP = (U, T) => tlS(Number(U) / Number(T) * 100, 2) + '%';
const holdTd = (X, t) => `<td class="num ${cls(Number(X))}">${t}</td>`;
const holdQ = x => x.h ? fmt(x.h[0]) : `<button class="chip h-fill" data-hfill="${x.c}">填入</button>`;
const holdK = x => x.h ? fmt(x.h[1] / 100, 2) : '--';
const holdIn = (x, k) => `<input class="h-in" data-h${k}="${x.c}" inputmode="${k === 'q' ? 'numeric' : 'decimal'}" autocomplete="off" placeholder="${k === 'q' ? '股數' : '平均成本'}" aria-label="${esc(x.x.n)} ${k === 'q' ? '股數' : '平均成本'}" value="${!x.h ? '' : k === 'q' ? x.h[0] : Math.floor(x.h[1] / 100) + '.' + String(x.h[1] % 100).padStart(2, '0')}">`;
// 第 5～8 欄：市值、今日損益、未實現損益、報酬率
function holdTds(x) {
  if (x.v == null) return `<td class="num">--</td><td class="num${x.dt ? ' flat' : ''}">${x.dt || '--'}</td><td class="num">--</td><td class="num">--</td>`;
  return `<td class="num">${tlY(Number(x.v))}${x.w || ''}</td>` + (x.dt ? `<td class="num flat"${x.dt === '除息' ? ` title="${EX_TIP}"` : ''}>${x.dt}</td>` : holdTd(x.d, holdY(x.d))) +
    holdTd(x.u, holdY(x.u)) + holdTd(x.u, holdP(x.u, x.T));
}
const holdFoot = S => !S.n ? S.fx ? `<tr><td class="nm"><b>合計</b><span class="nw">不含外幣 ${S.fx} 檔</span></td>${'<td></td>'.repeat(7)}</tr>` : '' : `<tr><td class="nm"><b>合計</b><span>${S.n} 檔</span>${S.fx ? `<span class="nw">不含外幣 ${S.fx} 檔</span>` : ''}</td><td></td><td></td><td></td><td class="num">${tlY(Number(S.v))}${S.w || ''}</td>` +
  `<td class="num ${cls(Number(S.d))}">${holdY(S.d)}${S.k ? `<span class="sub2">不含 ${S.k} 檔</span>` : ''}</td>${holdTd(S.u, holdY(S.u))}${holdTd(S.u, holdP(S.u, S.t))}</tr>`;
const holdAll = V => (!V.all.n ? '' : `${V.s.sum.n && V.e.sum.n ? '全部持股（股票＋ETF）' : '全部持股'}　市值 ${tlY(Number(V.all.v))} 元　今日損益 <span class="${cls(Number(V.all.d))}">${holdY(V.all.d)}</span> 元　` +
  `未實現損益 <span class="${cls(Number(V.all.u))}">${holdY(V.all.u)}</span> 元（<span class="${cls(Number(V.all.u))}">${holdP(V.all.u, V.all.t)}</span>）${V.all.k ? holdEx(V.all) : ''}`) +
  (V.x ? `${V.all.n ? '<br>' : ''}另有 ${V.x} 檔持股沒有最新行情，不在合計內（見下方「沒有最新行情」）` : '') +
  (V.all.fx ? `${V.all.n || V.x ? '<br>' : ''}另有外幣 ETF ${V.all.fx} 檔，不在合計內` : '') +
  (V.all.no ? `${V.all.n || V.x || V.all.fx ? '<br>' : ''}另有 ${V.all.no} 檔 ETF 當天無成交、沒有收盤價，不在合計內` : '');   // 第 85 輪 F82-7：移到表格上方，只有一種也顯示
function holdCap(V, L) {
  const x = V.s.rows.concat(V.e.rows).filter(r => r.h), b = tlTax('b', false, V.today);
  const ha = holdAll(V), s0 = `以${V.all.old ? '最新' : ` ${md(L.date)} `}收盤全部出售試算，已扣出售手續費與證交稅，不含已領的股利；金額單位：元`;   // 第 85 輪 F82-7：合計在最上面，說明只露第一句
  const sp = x.filter(r => r.sp);
  return '<div class="muted small tbl-cap h-cap">' + (ha ? `<div class="h-all" style="color:var(--text);font-size:14px;margin:0 0 4px">${ha}</div>` : '') +
    (sp.length ? `<div class="flow-note"><b>${V.all.q ? '合計可能不準：' : ''}下列持股的股數與成本可能還沒換算</b>。本站不會自動改，請按「編輯」自行修改。${sp.map(r => `<div><b>${esc(r.x.n)} ${r.c}</b>　${r.sp}${/減資|除權/.test(r.sp) ? ` <button class="chip" data-hcut="${r.c}" aria-label="${esc(r.x.n)} 的股數與成本已確認，不再提醒">已確認，不再提醒</button>` : ''}</div>`).join('')}</div>` : '') + [!x.length && '還沒有填持股。按「編輯」或各列的「填入」，輸入股數（1 張 = 1,000 股）與平均成本。',
    noteHTML(s0, [`手續費 ${pfmt(V.f.d)} 折、整股最低 ${fmt(V.f.m)} 元、零股最低 1 元；折扣與整股最低值取自「工具 › 交易成本」。今日損益 = 股數 × 今日漲跌，不含手續費與稅。股票除權息當天的漲跌是和扣掉股利後的參考價比，已經排除股利造成的下跌，所以不再加上股利（股利還沒入帳，市值會先減少）。`,
    '持股只存在這個瀏覽器，不放進分享連結；換裝置不會同步，清除網站資料會一起清除；Safari 可能自動清掉久未點過的網站資料，請不時按「備份／匯入」備份。平均成本請填含買入手續費的每股成本，可先用「<a href="#/tools/ac">工具 › 平均成本</a>」計算。',
    `證交稅：股票 0.3%、存託憑證 0.1%、ETF 0.1%、債券 ETF 停徵（至 ${b.until.replace(/-/g, '/')}；主動式自 2027/1/1 起）。`,
    '未實現損益只比較股價與成本，不含持有期間領到的股利，也不會因除息自動調整。市值下方的「占」= 該檔市值 ÷ 合計的市值（不含外幣與沒有收盤價的），各自四捨五入，加總可能差 0.1 個百分點左右；不看 ETF 裡的成分股。'].map(t => `<div>${t}</div>`).join('')),
    x.some(r => r.fx) && '標「外幣」的 ETF（代號 K 或 C 結尾）：平均成本、收盤、市值與損益都是該檔計價的外幣，本站沒有匯率，不換算成新台幣；手續費不套最低金額。',
    x.length && tlLow(V.f, 1),
    b.over && x.some(r => r.e && /[BCD]$/.test(r.c)) && '債券 ETF 證交稅停徵期限已過，請確認最新稅率（本表仍以 0 試算）。',
    x.some(r => r.x.dsp) && '處置、全額交割股的出售方式另有限制，本表只做價格試算。'].filter(Boolean).map(t => `<div>${t}</div>`).join('') + '</div>';
}
function holdTable(T, e, V) {
  return `<div class="tbl-wrap"><table class="tbl h-tbl" data-h="${e ? 'e' : 's'}"><thead><tr><th>${e ? 'ETF' : '股票'}</th><th>股數</th><th>平均成本</th><th>收盤</th><th>市值</th><th>今日損益</th><th>未實現損益</th><th>報酬率</th></tr></thead><tbody>` +
    T.rows.map(x => `<tr data-${e ? 'etf' : 'code'}="${x.c}"><td class="nm h-nm">${wCtl(x.c)}<b>${esc(x.x.n)}</b>${e ? `<span>${x.c} ${x.x.m === 'TWSE' ? '上市' : '上櫃'}</span>${tlFx(x.c, e) ? `<i class="pill h-fx" style="font-style:normal${x.h ? '' : ';display:none'}">外幣</i>` : ''}` : `${alertBadge(x.x)}${App.haltTag?.(x.c) || ''}<span>${x.c} ${esc(x.x.i)}</span>`}</td>
      <td class="num"><span class="h-v">${holdQ(x)}</span>${holdIn(x, 'q')}</td><td class="num"><span class="h-v">${holdK(x)}</span>${holdIn(x, 'c')}</td>
      <td class="num">${pfmt(x.x.c)}${!e && x.x.nt ? `<span class="sub2">最後成交 ${md(x.x.nt)}</span>` : ''}</td>${holdTds(x)}</tr>`).join('') +
    `</tbody><tfoot>${holdFoot(T.sum)}</tfoot></table></div><div class="h-msg" role="status"></div>`;
}
// 第 117 輪 F114-6（R554）：手機把今日損益、未實現損益、報酬率放到名稱後面（同第 108 輪的 .w-m／.w-c，桌機只顯示原位置）。編輯中（off = 重算儲存格時）與還沒填持股的表維持原欄序，股數、成本、「填入」才看得到
function holdMob(sec, off) {
  sec.querySelectorAll('.h-tbl .w-m').forEach(td => td.remove());
  sec.querySelectorAll('.h-tbl .w-c').forEach(td => td.classList.remove('w-c'));
  if (!off) holdHide(sec);
  if (off || sec.classList.contains('editing')) return;
  sec.querySelectorAll('.h-tbl').forEach(t => { if (t.tFoot.rows[0]) for (const tr of t.rows) for (let i = 0; i < 3; i++) {
    const td = tr.cells[7], m = td.cloneNode(true);                      // 每次搬最後一欄，三次後依序是今日損益、未實現損益、報酬率
    m.classList.add('w-m'); td.classList.add('w-c'); tr.cells[0].after(m); } });
}
// 第 174 輪 U173-C1（R1031、R1032）：至少填過一檔時，沒填持股的列用 CSS 藏起（.h-0，編輯中照舊全部列出），表格下寫檔數與「填入」。列仍在表格裡，拖曳順序不變；整張表都沒填就連表頭一起藏。填到一半有錯的列不藏
function holdHide(sec) {
  const T = [...sec.querySelectorAll('.h-tbl')].map(t => [t.closest('.tbl-wrap'), [...t.tBodies[0].rows]]), no = r => r.querySelector('.h-fill'), any = T.some(([, R]) => R.some(r => !no(r)));
  T.forEach(([w, R]) => {
    const E = any ? R.filter(r => no(r) && !r.querySelector('[aria-invalid="true"]')) : [], all = E.length === R.length, m = w.nextElementSibling;   // m = .h-msg
    R.forEach(r => r.classList.toggle('h-0', E.includes(r)));
    w.classList.toggle('h-0', all);
    if (m.nextElementSibling?.matches('.h-more')) m.nextElementSibling.remove();
    if (E[0]) m.insertAdjacentHTML('afterend', `<div class="small h-more">${all ? `這 ${E.length} 檔都沒填持股` : `另有 ${E.length} 檔沒填持股`}　<button class="chip" data-hfill="${E[0].dataset.code || E[0].dataset.etf}" aria-label="填入其他檔的持股">填入</button></div>`);
  });
}
// 「填入」進編輯模式、焦點到該列股數（擋下 onRowClick，不進個股頁）；輸入框 change 時驗證、存檔，只更新數字儲存格（輸入框不重畫，焦點不會不見）
function holdWire(sec) {
  if (!sec) return;
  sec.addEventListener('click', e => {
    const k = e.target.closest('[data-hcut]')?.dataset.hcut;
    if (k) {                                                                       // 第 171 輪 R1017：已確認減資後的股數與成本
      const x = sec.querySelector('.h-cap details')?.open;
      holdMark(cutKey(k), App.latest.cr[k].at(-1)[0]);
      sec.querySelector('.h-cap').outerHTML = holdCap(holdView(), App.latest);
      sec.querySelector('.h-cap details')?.toggleAttribute('open', !!x);
      dvDraw(); dyDraw();                                                          // QA181-5
      return (sec.querySelector('[data-hcut]') || $('#watchEdit')).focus();
    }
    const b = e.target.closest('[data-hfill]');
    if (!b) return;
    e.stopPropagation();
    App.watchEdit = true; sec.classList.add('editing'); $('#watchEdit').textContent = '完成'; holdMob(sec);
    sec.querySelector(`[data-hq="${b.dataset.hfill}"]`).focus();
  });
  sec.addEventListener('change', e => { const c = e.target.dataset.hq || e.target.dataset.hc; if (c) { holdMob(sec, true); holdEdit(sec, c); holdMob(sec); } });
  $('#watchEdit').addEventListener('click', () => holdMob(sec));
  // 第 146 輪 F145-18（R782）：編輯中因為匯入、移除別檔、換欄位而重畫時，填到一半、還沒存的格子放回來（App.dr，holdEdit 記下）
  if (!App.watchEdit) App.dr = null;
  Object.entries(App.dr || {}).forEach(([c, v]) => { const q = v && sec.querySelector(`[data-hq="${c}"]`);
    if (q) { q.value = v[0]; sec.querySelector(`[data-hc="${c}"]`).value = v[1]; q.dispatchEvent(new Event('change', { bubbles: true })); } });
  if (sec.querySelector('.w-dv')) dvLoad();
  holdMob(sec);
}
function holdEdit(sec, c) {
  const L = App.latest, x = L.stocks[c] || L.etfs.rows[c], qi = sec.querySelector(`[data-hq="${c}"]`), ki = sec.querySelector(`[data-hc="${c}"]`);
  const a = qi.value.trim(), b = ki.value.trim(), q = tlNum(a, 0), k = tlC(b), nm = `${x.n} ${c}`, box = qi.closest('.tbl-wrap').nextElementSibling;
  const m = !a !== !b ? `${nm}：請同時填股數與平均成本；兩格都清空即刪除這檔持股` : a && !(q > 0) ? `${nm}：股數請填正整數`
    : b && !(k > 0) ? `${nm}：平均成本請填大於 0 的數字，小數最多 2 位` : '';
  (App.dr ||= {})[c] = m && App.watchEdit && [a, b];                   // QA146-1：按完成或離開頁面後才輪到這裡時不留
  const bad = (el, on) => on ? el.setAttribute('aria-invalid', 'true') : el.removeAttribute('aria-invalid');
  bad(qi, m && (!a || !(q > 0))); bad(ki, m && (!b || !(k > 0)));
  let ok = true;
  if (!m && a && !App.watch.has(c)) { App.watch.add(c); saveWatch(); }              // 第 114 輪（R544）：編輯中被其他分頁移除，填了持股就放回自選
  if (!m) { const H = holdLoad(); if (a) H[c] = [q, k]; else delete H[c]; ok = holdSave(H); qi.defaultValue = qi.value; ki.defaultValue = ki.value; }
  // 第 146 輪 D1371（R788）：同 F145-14，填完直接去點別的地方時先存檔，等這一下點完再重算畫面，不然下方的「試算 →」會被換掉、點不到
  if (App.down && App.down !== qi && App.down !== ki)
    return addEventListener('mouseup', () => setTimeout(() => { if (qi.isConnected) { holdMob(sec, true); holdEdit(sec, c); holdMob(sec); } }), { once: true });
  const line = (id, t) => { const d = box.querySelector(`[data-m="${id}"]`); if (d) d.remove(); if (t) box.insertAdjacentHTML('beforeend', `<div data-m="${id}">${esc(t)}</div>`); };
  line(c, m); line('_', ok ? '' : '這個瀏覽器無法儲存持股（可能是私密視窗或封鎖網站資料），重新整理後會消失');
  const V = holdView();
  [['s', V.s], ['e', V.e]].forEach(([t, T]) => { const tb = sec.querySelector(`.h-tbl[data-h="${t}"]`);
    if (!tb) return;
    T.rows.forEach(r => { const tr = [...tb.tBodies[0].rows].find(y => (y.dataset.code || y.dataset.etf) === r.c), v = tr ? tr.querySelectorAll('.h-v') : [];
      if (!tr) return;
      v[0].innerHTML = holdQ(r); v[1].innerHTML = holdK(r);
      if (tlFx(r.c, t === 'e')) tr.querySelector('.h-fx').style.display = r.h ? '' : 'none';
      while (tr.cells.length > 4) tr.deleteCell(4);
      tr.insertAdjacentHTML('beforeend', holdTds(r)); });
    tb.tFoot.innerHTML = holdFoot(T.sum); });
  const op = sec.querySelector('.h-cap details')?.open;                            // 第 85 輪：重畫說明時保留展開狀態
  sec.querySelector('.h-cap').outerHTML = holdCap(V, L);
  if (op) sec.querySelector('.h-cap details').open = true;
  const nx = sec.querySelector('.w-nx');                                           // 第 47 輪 F47-1c：估計可領跟著持股更新
  if (nx) nx.outerHTML = watchNx();
  if (sec.querySelector('.w-dv')) dvLoad();
}
// 第 151 輪 B148-2（R835～R843）：「近一年股利」卡 = 個股頁「近一年現金股利合計」的同一批紀錄（dvYear，每次取到小數 4 位）× 現在的股數，每次元以下捨去，所以各月、各檔加總都等於合計。只在瀏覽器裡算
// 比率的分母只含算得出股利的持股；讀不到、沒拆開現金、外幣、沒有收盤價的列出名稱，不當成 0。dvBad = 換頁次序＋代號，換頁或按「重新載入」才再讀一次
const dvBad = new Set();
function holdDv(V) {
  const t = Date.parse(App.latest.date), y = +App.latest.date.slice(0, 4), o = { m: Array(12).fill(0n), sum: 0n, v: 0n, T: 0n, up: 0n, rows: [], wait: [], bad: [], un: [], nc: [], fx: [], chg: [], y1: [], hi: [], dl: [], low: [], low2: [], no: [], cy: 0n, py: 0n, pyBad: 0 };
  V.s.rows.concat(V.e.rows).filter(x => x.h).forEach(x => {
    const n = esc(x.x.n), d = x.e && !x.x.dvc ? {} : App.stockCache[x.c];   // 近一年沒有配息的 ETF 不用讀檔
    if (x.fx || x.v == null) return o[x.fx ? 'fx' : 'nc'].push(n);
    if (!d) return dvBad.has(App.nav + x.c) ? o.bad.push(n) : o.wait.push(x);
    const r = dvYear(d.dv).y.filter(r => r.t !== '權'), q = BigInt(x.h[0]);
    if (r.some(r => r.c == null)) { o.pyBad = 1; return o.un.push(n); }   // QA221-2
    let s = 0n;
    r.forEach(r => { const a = q * BigInt(Math.round(r.c * 1e4 + 1e-6)) / 10000n; s += a; o.m[r.d.slice(5, 7) - 1] += a; if (+r.d.slice(0, 4) === y) o.cy += a; });
    o.sum += s; o.v += x.v; o.T += x.T;
    const chg = (d.ev || []).some(e => e.t !== '息' && e.k !== 'c' && !e.sp && t - Date.parse(e.d) < 31536e6), [a, b, b2] = [y, y - 1, y - 2].map(k => d.dvy?.y.find(r => r[0] === k));
    if (s) { o.rows.push([n, s]); if (chg) o.chg.push(n); if (x.x.dvm >= 1.5 && !x.x.y1) { o.hi.push(n); o.up += s; } if (x.x.dvl) o.dl.push(`${n} ${x.x.dvl.join(' → ')}`); }
    if (d.prices && t - Date.parse(d.prices.d[0]) < 31536e6) o.y1.push(n);
    // 第 184 輪 U184-B1（R1098）：比的是兩個年度，股本變動看檔案裡的全部；配股欄 null = 有配股、官方沒有股數，不列（ETF 沒有配股欄）
    if (b && b[1] == null) o.pyBad = 1; else if (b) o.py += q * BigInt(Math.round(b[1] * 1e4 + 1e-6)) / 10000n;   // 第 221 輪 B220-1（R1244）：去年全年，每股現金合計 × 現在的股數
    const flat = r => x.e || r[2] === 0, cc = (d.ev || []).some(e => e.t !== '息' && e.k !== 'c' && !e.sp);
    // 第 205 輪 A205-1（R1191）：近一年沒有現金股利、前兩個年度有的另列，不放進年度比較
    const z = !dvYear(d.dv).y.some(r => r.t !== '權') && d.dvy?.y.findLast(r => r[0] >= y - 2 && r[3] && r[1] !== 0);
    if (z) return o.no.push(`${n}（${z[0]} 年${z[1] == null ? '' : ` ${dfmt(z[1])} 元`}）`);
    if (!cc && a && b && flat(b) && a[1] != null && a[1] < b[1] && a[3] >= b[3]) o.low.push(`${n} ${dfmt(b[1])} → ${dfmt(a[1])}`);
    // 第 182 輪 A1（R1086）：今年次數還不到去年（年初都是），改比去年和前年，和近 5 年股利的規則一致；股本變動看檔案裡的全部（起點 2025-10-30）
    if ((!a || b && a[3] < b[3]) && b && b2 && b[1] != null && b[1] < b2[1] && b[3] >= b2[3] && flat(b) && flat(b2) && !cc) o.low2.push(`${n} ${dfmt(b2[1])} → ${dfmt(b[1])}`);
  });
  o.rows.sort((a, b) => b[1] > a[1] ? 1 : b[1] < a[1] ? -1 : 0);
  return o;
}
function holdDvHTML(V) {
  const o = holdDv(V), L = App.latest, y = +L.date.slice(0, 4), max = o.m.reduce((a, b) => b > a ? b : a, 1n), pc = X => fmt(Number(o.sum) * 1e4 / Number(X), 2) + '%';
  if (o.pyBad || o.wait.length || o.bad.length) o.py = 0n;      // 第 221 輪 B220-1：有一檔算不出去年全年，就照舊寫「只含…以後」
  const s0 = '依除息月份列出，入帳通常晚幾週；未扣稅與費用';     // 短句用變數：test_iter13 數 noteHTML 字面呼叫
  if (!V.s.rows.concat(V.e.rows).some(x => x.h)) return '';
  const li = (a, f) => a.length ? `<div>${f(a.join('、'))}</div>` : '';
  return `<div class="sec-h"><h2>近一年股利</h2><span class="muted small">過去 365 天的除息紀錄 × 現在的股數，不是預估；這一年陸續買入的，實際領到的比較少</span></div>` +
    (o.wait.length ? `<div class="muted small">讀取中，還有 ${o.wait.length} 檔</div>` : '') +
    (o.sum ? `<div class="h-all">${o.wait.length ? '已讀取的' : ''}合計 <b class="num">${fmt(Number(o.sum))}</b> 元　<span class="nw">÷ 市值 ${pc(o.v)}</span>　<span class="nw">÷ 成本 ${pc(o.T)}</span></div>` : o.v && !o.wait.length ? '<div>計入的持股近一年沒有現金股利</div>' : '') +
    (o.sum > o.cy ? `<div class="small">依除息日：<span class="nw">${y} 年 ${fmt(Number(o.cy))} 元（到 ${md(L.date)}）</span>、<span class="nw">${o.py ? `${y - 1} 年全年 ${fmt(Number(o.py))} 元` : `${y - 1} 年 ${fmt(Number(o.sum - o.cy))} 元（只含 ${md(new Date(Date.parse(L.date) - 364 * 864e5).toISOString().slice(0, 10))} 以後）`}</span></div>` : '') +   // 第 205 輪 A205-3（R1193）
    (o.sum || o.wait.length ? `<div class="dv-m">${o.m.map((a, i) => `<div><span>${i + 1} 月</span> <b class="num">${fmt(Number(a))}</b><i style="width:${Number(a * 100n / max)}%"></i></div>`).join('')}</div>` : '') +
    '<div class="small dv-l">' + li(o.no, t => `近一年沒有現金股利，可能是不發、也可能是今年比較晚除息（括號是最近一次的年度與每股合計）：${t}`) + li(o.low, t => `${y} 年每股現金比 ${y - 1} 年少（元）：${t}`) + li(o.low2, t => `${y} 年次數還不到 ${y - 1} 年，改看 ${y - 1} 年每股現金比 ${y - 2} 年少（元）：${t}`) +
    li(o.hi, t => `近一年配息是前三年平均的 1.5 倍以上：${t}（共 ${fmt(Number(o.up))} 元，占合計 ${fmt(Number(o.up) / Number(o.sum) * 100, 1)}%）`) +
    li(o.dl, t => `最近一次配息比上次少 20% 以上（每單位，元；不是月配的，也比去年同一季少才列）：${t}`) +      // 第 231 輪 B231-3（R1280）
    li(o.chg, t => `近一年有配股、減資等股本變動，每股基準不同，金額可能有出入：${t}`) + li(o.y1, t => `資料未滿一年，只含掛牌以來的股利：${t}`) +
    li(o.un, t => `沒有計入（官方表沒有拆開現金與配股）：${t}`) + li(o.nc, t => `沒有計入（沒有收盤價）：${t}`) + li(o.fx, t => `沒有計入（外幣 ETF）：${t}`) +
    (V.x ? `<div>另有 ${V.x} 檔沒有最新行情，沒有計入</div>` : '') + (V.all.q ? '<div>有持股的股數可能還沒依分割、配股或減資換算，見上方提醒</div>' : '') +
    li(o.bad, t => `沒有計入（暫時讀不到資料）：${t}　<button type="button" class="chip" data-retry>重新載入</button>`) + '</div>' +
    `<div class="muted small" style="margin-top:6px">${noteHTML(s0, [
      '算法和個股頁的「近一年現金股利合計」「近一年配息」相同：以資料日往前 365 天的除息紀錄、換成目前單位的每股金額，乘上現在的股數（今年和去年的除息都落在這 365 天時，這裡兩次都算，個股頁可能不含去年較早的那次）；每次元以下捨去。這段期間股數有變動、或除息後才買入的，和實際領到的不同。',
      o.sum > o.cy && o.py && `「${y - 1} 年全年」= 那一年每股現金合計 × 現在的股數，和逐次計算的合計可能差幾元；依除息日歸年，年底除息、隔年才入帳的算在除息那一年；近一年沒有配息的 ETF 不含。`,
      '沒有扣所得稅、二代健保補充保費與匯費；配股不計。「÷ 市值」「÷ 成本」只用有計入的持股當分母，沒有配發的也算在內。',
      `「${y} 年比 ${y - 1} 年少」依除息年度，${y} 年算到 ${md(L.date)}，只列次數不少於 ${y - 1} 年、期間沒有股本變動的；次數還不到的改用 ${y - 1} 年比 ${y - 2} 年（有配股的不列）。2025/10/30 以前的減資等股本變動不在個股檔裡，沒有排除。「近一年沒有現金股利」只列前兩個年度有發的股票，不含 ETF。以後的股利由公司或發行人決定，可能和過去不同。`,
      o.rows.length && `各檔金額（元）：${o.rows.map(r => `${r[0]} ${fmt(Number(r[1]))}`).join('、')}`].filter(Boolean).map(t => `<div>${t}</div>`).join(''))}</div>`;
}
function dvDraw() {
  const el = $('#view .w-dv'), op = $('#view .w-dv details')?.open ?? App.wOpen?.dv, fo = !!document.activeElement?.closest?.('.w-dv summary');
  if (!el) return;
  el.innerHTML = holdDvHTML(holdView()); el.hidden = !el.innerHTML;
  if (op && !el.hidden) $('#view .w-dv details').open = true;
  if (fo) $('#view .w-dv summary')?.focus({ preventScroll: true });                        // QA151-4：讀取中重畫不丟焦點
}
// 同時最多讀 4 檔：一次全部送出時，排隊的檔會先碰到 20 秒沒有回應的限制。換頁後 getJSON 不再往下跑；換到別的欄位時讀完手上的就停
async function dvLoad() {
  dvDraw();
  if (App.cmpIx) dyDraw();                                              // QA181-3：改完持股先重算已讀取的
  const nav = App.nav, busy = new Set();
  if (dvLoad.on === nav) return;                                        // 這一頁已經在讀；新填的持股會接著讀
  dvLoad.on = nav;
  const next = () => nav === App.nav && $('#view .w-dv') && holdDv(holdView()).wait.find(x => !busy.has(x.c));
  await Promise.all([1, 2, 3, 4].map(async () => { for (let x; x = next();) {
    busy.add(x.c);
    try { await loadStock(x.c, x.e ? 'etfp' : 'stocks'); } catch (e) { dvBad.add(nav + x.c); }
    dvDraw();
  } }));
  if (dvLoad.on === nav) { dvLoad.on = null; dyLoad(nav); }
}
// 第 181 輪 U181-1（R1076）：以現在的股數回看近 20 個交易日每天增減。每檔每天的價值 = 現在的股數 × 還原收盤（cmpAdj，同近期表現；沒有成交的日子沿用前一個收盤），所以除息不會變成虧損
// 只算合計裡的持股（外幣、沒有收盤價的不算）；20 日前還沒有成交、讀不到的整檔不算並列出名稱。個股檔沿用股利卡讀過的，只多讀沒有配息的 ETF 與 ix.json
function holdDy(V) {
  const ix = App.cmpIx, D = ix && ix.d.at(-1) === App.latest.date ? ix.d.slice(-21) : [], o = { D, S: D.map(() => 0), n: 0, C: [], P: [], wait: [], bad: [], nw: [] };
  if (D.length < 21) return o;
  const M = o.M = ix.d.filter(t => t < App.latest.date.slice(0, 8) + '01').at(-1);      // 第 225 輪 A225-1（R1256）：上個月最後一個交易日，「這個月」從這天的收盤起算
  V.s.rows.concat(V.e.rows).filter(x => !x.fx && x.h && x.v != null).forEach(x => {
    const d = App.stockCache[x.c], n = esc(x.x.n);
    if (!d) return dvBad.has(App.nav + x.c) ? o.bad.push(n) : o.wait.push(x);
    const adj = cmpAdj(d), v = D.map(t => cmpAt(d.prices.d, adj, t)?.[1] * x.h[0]);
    if (!(v[0] > 0)) return o.nw.push(n);
    v.forEach((a, i) => { o.S[i] += a; });
    o.n++; o.C.push([n, v[20] - v[0]]);
    const m = M && cmpAt(d.prices.d, adj, M)?.[1] * x.h[0];
    o.P.push([n, v[20] - v[15], m > 0 ? v[20] - m : null, v[20] - v[0], m > 0 ? m : 0]);
  });
  return o;
}
// 第 225 輪 A225-1（R1256）：每檔近 5 日、這個月、近 20 日增減，依這個月（沒有就依近 20 日）的金額大小；這個月的起點還沒有成交的寫 --，不放進那一欄的合計
function dyTbl(o, T, y) {
  const L = App.latest, ix = App.cmpIx, mi = o.M ? ix.d.indexOf(o.M) : -1, S = o.S, c = (v, f) => v == null ? '<td class="num">--</td>' : `<td class="num">${f(v)}</td>`, sum = i => o.P.reduce((a, r) => a + (r[i] || 0), 0);
  const k = mi < 0 ? 3 : 2, cols = mi < 0 ? [1, 3] : [1, 2, 3], pc = v => `<span class="${cls(cmpR(v))}">${sgn(cmpR(v))}%</span>`, mb = sum(4), e = ix.TAIEX[ix.d.length - 1];
  const p = { 1: (S[20] / S[15] - 1) * 100, 2: mb ? sum(2) / mb * 100 : null, 3: (S[20] / S[0] - 1) * 100 }, x = { 1: e && T[15] ? (e / T[15] - 1) * 100 : null, 2: e && ix.TAIEX[mi] ? (e / ix.TAIEX[mi] - 1) * 100 : null, 3: e && T[0] ? (e / T[0] - 1) * 100 : null };
  const tr = (n, f, s = '') => `<tr${s}><td>${n}</td>${cols.map(f).join('')}</tr>`;
  return `<div class="tbl-wrap"><table class="tbl dy-t"><thead><tr><th>增減（元）</th><th>近 5 日</th>${mi < 0 ? '' : `<th>${+L.date.slice(5, 7)} 月<span class="sub2">共 ${ix.d.length - 1 - mi} 日</span></th>`}<th>近 20 日</th></tr></thead><tbody>` +
    [...o.P].sort((a, b) => Math.abs(b[k] || 0) - Math.abs(a[k] || 0)).map(r => tr(r[0], i => c(r[i], y))).join('') +
    (o.n > 1 ? tr('合計', i => c(sum(i), y)) : '') + tr('比例', i => c(p[i], pc)) + tr('加權指數', i => c(x[i], pc)) + '</tbody></table></div>' +
    (mi < 0 ? '' : `<div class="muted">${+L.date.slice(5, 7)} 月從 ${md(o.M)} 的收盤起算，共 ${ix.d.length - 1 - mi} 個交易日${o.P.some(r => r[2] == null) ? '；「--」= 那天以前還沒有成交，不放進這一欄的合計' : ''}</div>`);
}
function holdDyHTML(V) {
  const o = holdDy(V), S = o.S, T = App.cmpIx?.TAIEX.slice(-21), y = v => `<b class="num ${cls(Math.round(v))}">${tlS(Math.round(v), 0)}</b>`, li = (a, t) => a.length ? `<div>${t}：${a.join('、')}</div>` : '';
  const re = '<button type="button" class="chip" data-retry>重新載入</button>';
  if (!o.n) return o.bad.length ? `<div class="muted">近 20 日增減：${o.bad.length} 檔暫時讀不到資料　${re}</div>` : '';
  const ex = o.nw.length + V.all.fx + (V.all.no || 0), W = App.wkCut?.(o.D[20]), R = (k, t = `近 ${k} 日`) => { const i = 20 - k, p = (S[20] / S[i] - 1) * 100, x = T[20] && T[i] ? (T[20] / T[i] - 1) * 100 : null;
    return `<span class="nw">${t} ${y(S[20] - S[i])} 元</span><span class="nw">（${sgn(cmpR(p))}%${x == null ? '' : `，加權指數 ${sgn(cmpR(x))}%`}）</span>`; };
  const d = S.slice(1).map((v, i) => [o.D[i + 1], v - S[i]]), max = Math.max(1, ...d.map(r => Math.abs(r[1])));
  return `<details class="note"><summary>以現在的股數回看：${o.wait.length ? `讀取中，還有 ${o.wait.length} 檔　` : ''}${o.bad.length ? `<b>${o.bad.length} 檔讀不到、沒有計入</b>　` : ''}${ex ? `不含 ${ex} 檔　` : ''}${R(5)}、${W ? R(...W) + '、' : ''}${R(20)}<i>每檔、每天</i></summary><div>` + dyTbl(o, T, y) +
    `<div class="dv-m">${d.reverse().map(([t, v]) => `<div><span>${md(t)}</span> ${y(v)}<i style="width:${Math.abs(v) / max * 100}%;background:var(--${Math.round(v) > 0 ? 'up' : Math.round(v) < 0 ? 'dn' : 'flat'})"></i></div>`).join('')}</div>` +
    li(o.nw, '沒有計入（20 個交易日前還沒有成交）') + (V.all.fx ? '<div>沒有計入外幣 ETF</div>' : '') + (V.all.no ? `<div>沒有計入當天無成交的 ETF ${V.all.no} 檔</div>` : '') + (V.all.old ? '<div>有 ETF 行情還沒更新，最後一天的 ETF 損益以 0 計</div>' : '') + (V.all.q ? '<div>有持股的股數可能還沒依分割、配股或減資換算，見上方提醒</div>' : '') +
    (o.bad.length ? `<div>沒有計入（暫時讀不到資料）：${o.bad.join('、')}　${re}</div>` : '') +
    `<div class="muted">不是實際賺賠：每天都用現在的股數計算，這段期間有買賣、或還沒買的日子也照算。用還原收盤，除息、除權不算虧損；金額四捨五入到元，未扣手續費與稅。最後一天可能和上方的今日損益不同：除息當天的 ETF 這裡會計入；前一天沒有成交的上櫃股票，這裡和上次成交的收盤比，今日損益用官方漲跌；現金增資除權的參考價有進位差。</div></div></details>`;
}
function dyDraw() {
  if (!$('#view .w-dy')) $('#view .h-cap')?.insertAdjacentHTML('afterend', '<div class="small w-dy" hidden></div>');
  const el = $('#view .w-dy'), op = el?.querySelector('details')?.open ?? App.wOpen?.dy, fo = el?.contains(document.activeElement);
  if (!el) return;
  el.innerHTML = holdDyHTML(holdView()); el.hidden = !el.innerHTML;
  const det = el.querySelector('details');
  if (op && det && !el.hidden) det.open = true;                                       // QA190-1：一檔都讀不到時沒有 <details>
  if (fo) el.querySelector('summary')?.focus({ preventScroll: true });
}
async function dyLoad(nav) {
  if (!App.cmpIx) App.cmpIx = await getJSON('data/ix.json').catch(() => null);
  for (let x; dyDraw(), nav === App.nav && $('#view .w-dy') && (x = holdDy(holdView()).wait[0]);)
    try { await loadStock(x.c, x.e ? 'etfp' : 'stocks'); } catch (e) { dvBad.add(nav + x.c); }
}
// 第 115 輪 F114-5（R548）：個股、ETF 頁首的一行持股；沒填持股 = 空字串。數字和自選頁持股表同一個 holdCalc
function holdHead(c) {
  const L = App.latest, H = holdLoad(), h = H[c];
  if (!h) return '';
  const V = holdCalc(L, [c], H, localStore('fee', null), tlToday()), x = V.s.rows[0] || V.e.rows[0] || {};
  return `<div style="overflow-x:auto">我的持股 ${fmt(h[0])} 股　<span class="nw">平均成本 ${fmt(h[1] / 100, 2)}</span>　<span class="nw">未實現損益 ` + (x.u == null ? `--</span>${x.fx ? '　<span class="muted">平均成本是外幣，不是新台幣</span>' : ''}` :
    `<b class="${cls(Number(x.u))}">${holdY(x.u)}${x.fx ? '' : ' 元'}（${holdP(x.u, x.T)}）</b></span>　<span class="muted">${md(x.x.nt || x.old || L.date)} 收盤，已扣出售手續費與稅，不含已領的股利${x.fx ? '；金額是外幣，不是新台幣' : ''}${tlTax(x.kd, false, V.today).over ? '；證交稅停徵期限已過，仍以 0 試算' : ''}</span>`) + '</div>' + (x.sp ? `<div class="flow-note">${x.sp}${holdFix(x.sp)}</div>` : '') + (x.u == null ? '' : tlLow(V.f, 1));   // QA115-1：金額太長時只在這一行內捲動，手機頁面不撐寬
}
// 第 179 輪 U179-B1（R1067）：今天的損益主要是誰造成的，正、負各最多一檔（金額相同取自選順序在前的）；只看合計裡的持股，2 檔以上才寫
function holdTop(H) {
  if (H.all.n < 2) return '';
  const A = [...H.s.rows, ...H.e.rows].filter(r => r.v != null && !r.fx && r.d), t = [1, -1].map(k => A.reduce((m, r) => k * Number(r.d) > (m ? k * Number(m.d) : 0) ? r : m, null)).filter(Boolean);
  return t.length ? `（影響最大：${t.map(r => `<span class="nw">${esc(r.x.n)} <b class="${cls(Number(r.d))}">${holdY(r.d)}</b></span>`).join('、')}）` : '';
}
const holdLine = (V, L, top = '') => !V.n ? V.fx || V.no ? `<a class="w-hold" href="#/watch">${[V.fx && `外幣 ETF 持股 ${V.fx} 檔，不列合計`, V.no && `ETF 持股 ${V.no} 檔當天無成交、沒有收盤價，不列合計`].filter(Boolean).join('；')}</a>` : '' : `<a class="w-hold" href="#/watch">持股 ${V.n} 檔　今日損益 <b class="${cls(Number(V.d))}">${holdY(V.d)}</b> 元${top}　` +
  `未實現損益 <b class="${cls(Number(V.u))}">${holdY(V.u)}</b> 元（<b class="${cls(Number(V.u))}">${holdP(V.u, V.t)}</b>）${V.k ? holdEx(V) : ''}${V.fx ? `　另有外幣 ETF ${V.fx} 檔，不在合計內` : ''}${V.no ? `　另有 ${V.no} 檔 ETF 當天無成交，不在合計內` : ''}${V.q ? `　<b>${V.q} 檔的股數與成本可能還沒依分割、配股或減資換算，合計可能不準</b>` : ''}</a>` +
  `<div class="muted small">以${V.old ? '最新' : ` ${md(L.date)} `}收盤全部出售試算，已扣出售手續費與證交稅，不含已領的股利</div>`;
// 第 42 輪 F42-2：今日頁總覽「我的自選」小卡（只用 latest.json；股票列沿用 renderToday 的 rows；持股數字和自選頁同一個 holdCalc）
// 第 272 輪 A272-1（R1397）：自選股下一個交易日暫停（恢復）交易。latest.mn.r 只有最新一天的公告：[代號, 市場, 時間, 主旨, 名稱]；過了那天（台灣日期）不寫
// QA272-1（R1401）：資料日無成交時連同當天起暫停的公告一起找（暫停當晚才收得到），這時不看有沒有過
App.haltUp = c => { const L = App.latest, M = L.mn, nt = L.stocks[c]?.nt, h = M && haltMn({ r: M.r.filter(x => x[0] === c).map(x => ['', '', x[3]]) }, L.nd, nt && L.dates.at(-2)); return h && (nt || h[1] >= twParts(App.now()).date) ? h : null; };
App.haltTag = (c, h = App.haltUp(c)) => h ? `<i class="al al-c" title="公司公告 ${md(h[1])} 起${h[0]}交易">${md(h[1])} ${h[0]}</i>` : '';
function watchToday(L, rows) {
  const R = (L.etfs && L.etfs.rows) || {}, W = [...App.watch].filter(c => L.stocks[c] || R[c]), g = App.watch.size - W.length;   // 第 85 輪 F82-4
  if (!W.length) return '';
  const S = W.filter(c => L.stocks[c]).map(c => L.stocks[c]), HV = holdView(), V = HV.all;
  const a = S.filter(s => s.hl && s.hl.some(e => HL_KINDS[e[0]])).length, b = S.filter(s => s.dsp || s.ntc).length;
  // 第 162 輪 U162-1（R951）：接下來的除權息與法說會依日期寫出是哪一檔，最多 3 件，其餘寫件數；暫停交易、當天的除權息排最前
  const X = W.flatMap(c => { const s = L.stocks[c] || R[c], n = L.nx?.[c]; const h = L.stocks[c] && App.haltUp?.(c); return [h && [h[1], s.n, h[0] + '交易', 2], s.xd && [L.date, s.n, nxKind(s.xd[0]), 1], n && [n[0], s.n, nxKind(n[1])], ...(L.ir && L.stocks[c] ? irUp(c).map(v => [v[0], s.n, '法說會']) : [])].filter(Boolean); })
    .sort((a, b) => (b[3] || 0) - (a[3] || 0) || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));   // QA162-1：同一天有法說會時，當天除權息仍在最前
  const xt = X.slice(0, 3).map(([d, n, t], i, A) => `${!i ? '' : A[i - 1][0] === d ? '、' : '；'}${i && A[i - 1][0] === d ? '' : md(d) + ' '}${esc(n)} ${t}`).join('') + (X.length > 3 ? `，另有 ${X.length - 3} 件` : '');
  const Z = W.filter(c => L.stocks[c] && evNew(L.stocks[c])), zh = Z.length ? holdLoad() : {}, zn = [...Z.filter(c => zh[c]), ...Z.filter(c => !zh[c])].map(c => esc(L.stocks[c].n));   // 第 233 輪 B233-1（R1287）：當天新出現的寫名稱（有持股的在前，最多 3 檔）；   // 第 47 輪 F47-1d：自選全部（不只前 5 檔）；第 156 輪 F156-4：當天新出現
  const m = S.filter(s => s.mnr).length;                                           // 第 56 輪 F56-3：近 7 天有重大訊息的自選股（不只前 5 檔）
  const ev = [a && `近期新訊號 ${a} 檔`, b && `處置／注意 ${b} 檔`, m && `重大訊息 ${m} 檔`, (n => n && `這次收到營收 ${n} 檔`)(S.filter(s => s.rvn).length)].filter(Boolean).join('、'), go = (t, k) => t ? `<a class="w-ev-l" href="#/watch/${k}">${t} →</a>` : '';   // 第 117 輪 F114-7：兩張卡各一個連結
  // 第 174 輪 U173-C2（R1034）：超過 5 檔時寫全部自選的漲跌檔數、漲幅與跌幅最大的那一檔（同幅取自選順序在前的）。無成交、除息、沒有漲跌的不列入，也不當成 0%；沒有上漲（下跌）的就不寫漲幅（跌幅）最大
  const P = W.length > 5 ? W.map(c => [c, L.stocks[c] || R[c]]).filter(([c, s]) => s.c != null && s.p != null && !s.nt && (L.stocks[c] || (s.p || s.dvd !== L.date) && !(L.etfs.dates?.[s.m] < L.date))) : [];
  const nOf = k => P.filter(x => Math.sign(x[1].p) === k).length, far = (t, k) => { const [c, s] = P.reduce((a, x) => k * (x[1].p - a[1].p) > 0 ? x : a);
    return k * s.p > 0 ? `　<span class="nw">${t}最大 <a href="#/stock/${c}">${esc(s.n)}</a> <b class="num ${cls(s.p)}">${sgn(s.p)}%</b>${s.rel ? `<span class="muted small">（相對 ${md(s.rel)} 收盤）</span>` : ''}</span>` : ''; };
  const eo = W.map(c => !L.stocks[c] && L.etfs.dates?.[R[c].m]).find(d => d && d < L.date);   // 第 212 輪 R1228
  const mv = P.length ? `<div class="w-mv">漲 <b class="num up">${nOf(1)}</b>　跌 <b class="num dn">${nOf(-1)}</b>${nOf(0) ? `　平 <b class="num">${nOf(0)}</b>` : ''}${far('漲幅', 1)}${far('跌幅', -1)}${P.length < W.length ? `　<span class="muted small nw">${W.length - P.length} 檔無成交或除息${eo ? '、行情尚未更新' : ''}，不列入</span>` : ''}</div>` : '';
  return `<section class="sec card w-today"><div class="sec-h"><h2>我的自選</h2><span class="muted small">${md(L.date)} 收盤${L.flow_date !== L.date ? `、法人 ${md(L.flow_date)}` : ''}${eo ? `、ETF ${md(eo)}` : ''}</span><span class="sp"></span><a class="chip" href="#/watch">全部 →</a></div>
    ${mv}${holdLine(V, L, holdTop(HV))}<div class="w-evs">${go(ev && (zn.length ? `${md(L.date)} 新出現：${zn.slice(0, 3).join('、')}${zn.length > 3 ? ` 等 ${zn.length} 檔` : ''}；` : '') + ev, 'ev')}${go(xt, 'nx')}</div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>自選</th><th>收盤</th><th>漲跌</th><th>法人1日</th></tr></thead><tbody>${W.slice(0, 5).map(c => L.stocks[c] ? rows([[c, L.stocks[c]]])
      : `<tr data-code="${c}"><td class="nm"><b>${esc(R[c].n)}</b><span>${c}</span></td><td class="num ${cls(R[c].ch)}">${pfmt(R[c].c)}</td>${etfPct(R[c], L.date)}<td class="num">--</td></tr>`).join('')}</tbody></table></div>` +
    `<div class="muted small">${W.length > 5 ? `共 ${W.length} 檔，顯示前 5 檔（依自選順序）。` : ''}法人1日 = 三大法人當日買賣超（億，估算），ETF 不計。${g ? `另有 ${g} 檔沒有最新行情，不在上表與持股合計內，見自選頁。` : ''}</div></section>`;
}

// ─── 資料新鮮度（S4）────────────────────────────────────
// 第 146 輪 F145-24（R774）：執行指令只給在自己電腦上看的人，公開網站不顯示
const atHome = () => /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
const FRESH_HOUR = 18;              // 交易日 18:00 後才要求有當天資料
App.safe = () => { const v = parseFloat(getComputedStyle($('.top')).paddingRight); return v > 16 ? v : 8; };   // 左右至少留多少：瀏海的安全區，沒有就 8
App.dspSoon = s => s > App.latest.date && s > twParts(App.now()).date;   // 第 230 輪 A230-2（R1274）：開始日當天（台灣日期）起就不是「即將」
App.dspOver = e => twParts(App.now()).date > e;                          // 第 217 輪 R1239：過了處置迄日（台灣日期）
App.now = () => new Date();         // 測試可替換：App.now = () => new Date('2026-11-02T18:30:00+08:00')
App.checkedAt = 0;
App.newDate = null;

function twParts(t) {               // 一律換算成台灣時間，不依賴瀏覽器時區
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit',
    day: '2-digit', hour: '2-digit', hourCycle: 'h23' }).formatToParts(t).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, hour: Number(p.hour) };
}
// 依交易日曆，現在應該有哪一天的資料；closed = 平日休市日（YYYY-MM-DD）
function expectedDate(t, closed) {
  const open = d => { const w = new Date(d + 'T00:00:00Z').getUTCDay(); return w > 0 && w < 6 && !closed.has(d); };
  const prev = d => new Date(Date.parse(d + 'T00:00:00Z') - 864e5).toISOString().slice(0, 10);
  const { date, hour } = twParts(t);
  let d = open(date) && hour >= FRESH_HOUR ? date : prev(date);
  while (!open(d)) d = prev(d);
  return d;
}
// 第 176 輪 U173-B3（R1057）：資料日就是台灣的今天才寫「今天」，休市日與隔天寫日期
const dayOf = d => d === twParts(App.now()).date ? '今天' : md(d);
// U173-B4（R1058）：1 月還沒有新年度的資料時，「今年以來」是去年全年，改寫「2026 年」。各頁共用的名稱在讀到 latest.json 後改一次
function yearNames(d) {
  if (d.slice(0, 4) === twParts(App.now()).date.slice(0, 4)) return;
  const y = d.slice(0, 4) + ' 年';
  EPF_COLS.find(c => c[1] === 'y')[2] = y;
  if (window.renderStock) PF_NAME.y = y;                              // 第 291 輪 A291-1（R1434）：stock.js、compare.js 沒下載到時不能在這裡出錯，整站會停在「載入中…」
  if (window.renderCompare) CMP_KEYS.find(c => c[0] === 'y')[1] = y;
  ETF_SORT.find(c => c[0] === 'ry')[1] = '含息 ' + y;
}
function freshLines(L, t) {
  const st = L.status;
  if (!st) return [];               // 舊版 latest.json：維持原本的日期列
  const lines = [], exp = expectedDate(t, new Set(st.closed || []));
  if (L.date < exp) lines.push(`資料停在 ${md(L.date)}，最新交易日為 ${md(exp)}，可能尚未收集。請在收集資料的電腦執行 python3 -m twstock collect --catch-up`);
  const bad = (st.datasets || []).filter(x => x.s === 'abnormal' && x.m).map(x => x.m).concat(st.late || []);   // 第 284 輪 R1416：處置／注意股、除權息事件
  const stop = s => s?.match(/停在 \S+$/)?.[0], same = bad.slice(0, 3).map((s, i, a) => stop(s) && stop(s) === stop(a[i + 1]) ? s.slice(0, -stop(s).length) : s);   // 第 228 輪 C227-6（R1270）：停在同一天的只寫一次日期
  if (bad.length) lines.push(`部分資料異常：${same.join('、')}${bad.length > 3 ? ` 等 ${bad.length} 項` : ''}`);
  return lines;
}
function renderStatus() {
  const L = App.latest, when = (L.updated_at || '').slice(0, 16).replace('T', ' ');
  $('#dateBar').innerHTML = `<span class="nw">資料日 ${esc(L.date)}</span><span class="nw${L.flow_date === L.date ? ' fd-eq' : ''}">　法人資料 ${esc(L.flow_date)}</span>　<span class="nw">更新於 ${esc(when)}` +
    (L.status?.collected_src === 'db' ? '（依資料寫入時間）' : '') + '</span>';   // 第 13 輪 F13-5：每段不在中間斷行；D27-10 手機上法人資料日和資料日相同時不重複（.fd-eq）
  const lines = freshLines(L, App.now()).map(x => `<div>${esc(atHome() ? x : x.replace(/。請在收集資料的電腦執行 .*/, ''))}</div>`);
  if (App.newDate) lines.push(`<div>網站資料已更新（資料日 ${md(App.newDate)}）<button id="reloadBtn">重新整理</button></div>`);
  const bar = $('#freshBar');
  bar.innerHTML = lines.join('');
  bar.hidden = !lines.length;
  $('#reloadBtn')?.addEventListener('click', () => reloadKeep());
}
// 分頁回到前景：重新判斷新鮮度；latest.json 有變就提示重新整理，不自動跳轉
async function recheckLatest() {
  renderStatus();
  if (Date.now() - App.checkedAt < 60000) return;
  App.checkedAt = Date.now();
  let fresh;
  try { fresh = await getJSON('data/latest.json', true); } catch (e) { App.checkedAt -= 174e4; return; }     // 匯出中或離線：1 分鐘後換頁再檢查（QA205-3）
  if (newKey(fresh) !== App.key) App.newDate = fresh.date;
  if (fresh.status) App.latest.status = fresh.status;     // 只影響橫幅：登記臨時休市後不用重新整理就會消失
  renderStatus();
}

// ─── 色調 ───────────────────────────────────────────────
// 第 26 輪：淺色／深色切換。沒選過就跟系統；選過存在 tw.theme（index.html 開頭先套用，避免閃一下）。
// 圖表的顏色是畫圖當下從 CSS 取的，所以切換後重畫目前頁面，並回到原本的捲動位置。
const isDark = () => (document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
function themeBtn() {
  const b = $('#themeBtn'), d = isDark();
  b.innerHTML = d ? '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
    : '<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>';
  b.title = d ? '切換為淺色' : '切換為深色';
  b.setAttribute('aria-label', b.title);
}
async function redrawKeepScroll() {
  const y = App.slow ? null : window.scrollY;                           // 第 109 輪：上一次換頁還沒畫好時，現在的位置不是這一頁的
  App.redraw = App.nav + 1;                                             // 第 176 輪：同一頁重畫，不自動重新載入
  await route();
  if (y != null) window.scrollTo(0, y);
}
function setupTheme() {
  themeBtn();
  $('#themeBtn').addEventListener('click', () => {
    const t = isDark() ? 'light' : 'dark';
    document.documentElement.dataset.theme = t;
    localStore('theme', null, t);
    themeBtn();
    if (App.latest) redrawKeepScroll();
  });
  matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change', () => {   // 沒選過時，系統切換也跟著重畫
    if (document.documentElement.dataset.theme) return;
    themeBtn();
    if (App.latest) redrawKeepScroll();
  });
}

// 第 68 輪 F68-1（F57-延伸a）：卡片標題旁補「名詞說明 →」（#/help/代號）。依標題文字對照，畫面更新後補上，不改各卡片的程式
// H2 = 卡片標題（div.sec-h > h2，全文相同）；L = 小卡標題（.card.stat > .l，開頭相同）
const HELP_H2 = { 資金象限: 'quad', 象限說明: 'quad', 類股指數: 'sx', 即將除權息: 'nx', 近期表現: 'adj', '近期表現（含息）': 'tr', 股利與填息: 'fill', 配息與填息: 'fill',
  '本益比河流圖（近一年）': 'band', '淨值比河流圖（近一年）': 'band', 法人買賣超: 'inst', 股權分散: 'big', 信用交易: 'margin', 借券賣出: 'sbl', 當沖: 'dtr',
  '主動 ETF 持有': 'aetf', 月營收: 'rev', 季報: 'eps', 重大訊息: 'mn', 台指期近月: 'basis', 期貨法人未平倉: 'oi', 公司資料: 'ld', 錢流去哪: 'grp' };
const HELP_L = [['信用交易 ', 'mt'], ['估值位置', 'pos'], ['市場寬度', 'brd'], ['三大法人　上市', 'inst'], ['每單位淨值', 'pm'], ['外資持股比率', 'fh'],
  ['52週', 'w52'], ['區間高', 'w52'], ['區間低', 'w52'], ['本益比', 'pe'], ['股價淨值比', 'pb'], ['殖利率', 'dy'], ['市值', 'mc'], ['週轉率', 'to']];   // 第 72 輪 F72-1：個股頁頭與基本面小卡
const helpA = id => `<a class="muted small nw" href="#/help/${id}">名詞說明 →</a>`;
function helpLinks() {
  if (location.hash.startsWith('#/help')) return;                       // 名詞說明頁本身不加
  $('#view').querySelectorAll('div.sec-h > h2:not([data-hl]), .card.stat > .l:not([data-hl])').forEach(h => {
    h.dataset.hl = 1;
    const t = h.textContent.trim(), id = h.tagName === 'H2' ? HELP_H2[t] : HELP_L.find(([p]) => t.startsWith(p))?.[1];
    if (!id) return;
    if (h.tagName !== 'H2') return h.insertAdjacentHTML('beforeend', '　' + helpA(id));
    const sp = h.parentElement.querySelector(':scope > .sp');
    sp ? sp.insertAdjacentHTML('beforebegin', helpA(id)) : h.parentElement.insertAdjacentHTML('beforeend', helpA(id));
  });
}

// 第 70 輪 F70-2（Q68-1、Q68-2）：helpLinks 之外的三種位置，另一個函式處理（helpLinks 與對照表的字不變）
// S = 可收合卡片標題（summary.sec-h > h2，全文相同）；I = 含動態字的卡片標題（div.sec-h > h2，包含）；P = 說明行（div.muted.small，開頭相同，接在行尾）
const HELP_S = { '處置／注意股': 'alert', 重大訊息: 'mn', 即將除權息: 'nx' };
const HELP_I = [['主動 ETF 合計增減了什麼', 'aetf'], ['主動 ETF 彙總（', 'aetf']];
const HELP_P = [['加權指數同期：', 'tr'], ['加權報酬指數（含息）同期：', 'ixr'], ['含息報酬為 ', 'tr'], ['當沖占市場成交量：', 'dtr'],
  ['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos'], ['ROE 用近 4 季淨利與平均權益', 'roe']];
function helpMore() {
  if (location.hash.startsWith('#/help')) return;
  $('#view').querySelectorAll('summary.sec-h > h2:not([data-hm]), div.sec-h > h2:not([data-hm]), div.muted.small:not([data-hm])').forEach(h => {
    h.dataset.hm = 1;
    const t = h.textContent.trim(), id = h.tagName !== 'H2' ? HELP_P.find(([p]) => t.startsWith(p))?.[1]
      : h.parentElement.tagName === 'SUMMARY' ? HELP_S[t] : HELP_I.find(([p]) => t.includes(p))?.[1];
    if (!id) return;
    if (h.tagName !== 'H2') return h.insertAdjacentHTML('beforeend', '　' + helpA(id));
    const sp = h.parentElement.querySelector(':scope > .sp');
    sp ? sp.insertAdjacentHTML('beforebegin', helpA(id)) : h.parentElement.insertAdjacentHTML('beforeend', helpA(id));
  });
}

// 第 113 輪 F109-8（R535～R538）：可點的列用鍵盤操作、開新分頁，各頁的列不改寫。每組列只佔一個 Tab 停靠點，進去後用上下鍵換列
const ROW = 'tr[data-code]:not(.hl-sub), tr[data-etf], tr[data-bl], .bar-row[data-group]';
const rowsOf = p => [...p.children].filter(r => r.matches(ROW) && r.offsetParent);   // 沒有顯示的列不算
function rowTabs() {                                                    // 畫面更新後補；F109-9（R539）：切換鈕與主選單的選取狀態也在這裡補
  new Set([...$('#view').querySelectorAll(ROW)].map(r => r.parentNode)).forEach(p => { const R = rowsOf(p), s = R.find(r => r.tabIndex === 0) || R[0]; if (s) { [...p.children].forEach(r => { if (r !== s && r.tabIndex === 0) r.tabIndex = -1; }); s.tabIndex = 0; } });   // QA113-1：篩選時藏起來的舊停靠點也要取消
  $('#view').querySelectorAll('.seg button, [data-rk], [data-ps], #starBtn').forEach(b => b.setAttribute('aria-pressed', b.classList.contains('on')));
  $('#view').querySelectorAll('th.sort').forEach(t => { t.tabIndex = 0; });   // 第 146 輪 F145-13（R784）
  document.querySelectorAll('[data-tab]').forEach(a => a.setAttribute('aria-current', a.classList.contains('on') ? 'page' : 'false'));
}
// 第 166 輪 C163-5（R974～R977）：給報讀軟體的名稱與狀態，畫面更新後補，看得到的內容不變。
// 欄名依 ▼▲ 標目前的排序（選股與成分股的欄名沒有箭頭，由 screenTable 標）；自選的兩顆鈕帶股名、條件標籤帶條件文字；選股檔數寫到 #say（index.html，不會被重畫換掉，改變時才會念）
function ariaMore() {
  const all = (s, f) => $('#view').querySelectorAll(s).forEach(f), nm = b => b.parentNode.querySelector('b').textContent;
  all('th.sort', t => { const d = t.textContent.match(/[▼▲]/); if (d) t.setAttribute('aria-sort', d[0] === '▼' ? 'descending' : 'ascending'); });
  all('[data-unwatch]', b => b.setAttribute('aria-label', '從自選移除 ' + nm(b)));
  all('[data-drag]', b => b.setAttribute('aria-label', '調整順序 ' + nm(b)));
  all('.scr-tags [data-x]', b => b.setAttribute('aria-label', '移除條件 ' + b.textContent.replace(' ✕', '')));
  const t = $('#scrRes h2')?.textContent || '';
  if ($('#say') && $('#say').textContent !== t) $('#say').textContent = t;
}
function ariaList() {                                                   // 搜尋清單：焦點留在輸入框，用 aria-activedescendant 指出上下鍵選到的那一筆
  const q = $('#q'), l = $('#qList'), A = l.hidden ? [] : [...l.querySelectorAll('a')], i = A.findIndex(a => a.classList.contains('on'));
  A.forEach((a, j) => { a.id = 'qo' + j; a.setAttribute('role', 'option'); a.setAttribute('aria-selected', String(j === i)); });
  A.length ? l.setAttribute('role', 'listbox') : l.removeAttribute('role');
  q.setAttribute('aria-expanded', String(!!A.length));
  i < 0 ? q.removeAttribute('aria-activedescendant') : q.setAttribute('aria-activedescendant', 'qo' + i);
  const no = l.hidden || !l.querySelector('.qnone') ? '' : '找不到符合的搜尋結果';   // 第 178 輪 QA166-3（R1065）：沒有結果時用 #say 念一次，接著打字還是沒有就不重複念
  if ($('#say') && (no || App.sayNo)) { if (!no !== !App.sayNo) $('#say').textContent = no; App.sayNo = !!no; }
}
// 第 146 輪 F145-13（R783、R784）：用鍵盤按了會重畫的按鈕、選單、欄名，重畫後焦點放回同一個；它不見了就放到同類的下一個。不捲動；滑鼠、觸控、輸入框不管
function focMark(e) {
  const el = e.target.closest?.('#view button, #view select, #view th.sort, #view a[data-add], #view a[data-peer]');
  if (!App.kb || !el) return;
  const n = [...el.attributes].find(a => a.name.startsWith('data-'))?.name, id = el.parentNode.closest('[id]').id, any = `${id === 'view' ? '' : '#' + id + ' '}${el.localName}[${n}]`;
  App.foc = el.id ? { s: '#' + el.id } : n ? { any, s: any.slice(0, -1) + `="${CSS.escape(el.getAttribute(n))}"]`, i: [...document.querySelectorAll(any)].indexOf(el) } : null;
}
function focBack() {
  const foc = App.foc;
  if (!foc || document.activeElement !== document.body) return;
  const ok = s => [...$('#view').querySelectorAll(s)].filter(x => x.offsetParent && !x.disabled), near = foc.any ? ok(foc.any) : [];
  (ok(foc.s)[0] || near[Math.min(foc.i, near.length - 1)] || ok('#watchUndo, #watchEdit, #wBak, #cmpQ')[0] || ok('.cmp-x').pop())?.focus({ preventScroll: true });
}
function rowKey(e) {
  const t = e.target, d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
  if (t.localName === 'th' && !e.defaultPrevented && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); t.click(); }   // 今日頁的類股指數表自己處理過了
  if (!t.matches(ROW)) return;                                          // 焦點在列內的連結、按鈕、輸入框：照原本
  if (e.key === 'Enter' || e.key === ' ' && t.dataset.bl) { e.preventDefault(); t.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, metaKey: e.metaKey, ctrlKey: e.ctrlKey })); }
  if (!d || e.metaKey || e.ctrlKey || e.altKey) return;
  e.preventDefault();
  const R = rowsOf(t.parentNode), n = R[R.indexOf(t) + d];
  if (n) { R.forEach(r => { r.tabIndex = -1; }); n.tabIndex = 0; n.focus(); }
}
function rowNewTab(e) {                                                 // Cmd／Ctrl＋點擊、中鍵；掛在 capture，先於各頁的點擊處理
  const tr = e.target.closest('#view tr[data-code], #view tr[data-etf]');
  if (!tr || !(e.button === 1 || e.metaKey || e.ctrlKey) || e.target.closest('a, button, input') || tr.closest('.editing')) return;
  e.preventDefault(); e.stopPropagation();
  if (e.type !== 'mousedown') window.open('#/stock/' + (tr.dataset.code || tr.dataset.etf));   // mousedown 只擋中鍵的自動捲動
}
// 第 119 輪 F119-2（R564、R565）：觸控點有滑鼠提示的文字時，在旁邊顯示同一段說明；連結、按鈕、條件標籤與滑鼠照原本
function tipDown(e) { if (e.target.closest('#tip')) return; App.touch = e.pointerType !== 'mouse'; App.tipOld = App.tipEl; tipHide(); }
function tipHide() { App.tipEl = null; $('#tip')?.remove(); }
function tipTap(e) {
  const t = App.touch && !e.target.closest('a, button, label, input, select, summary') && e.target.closest('[title]:not([title=""])');
  if (!t) return;
  e.stopPropagation(); $('#qList').hidden = true; App.qHide?.();                       // 在表格列裡：不進個股頁；開著的搜尋清單照樣收起（QA119-2）
  if (t === App.tipOld) return;                                         // 再點一下：tipDown 已收起
  document.body.insertAdjacentHTML('beforeend', `<div id="tip" role="status">${esc(t.title)}</div>`);
  App.tipEl = t;
  $('#tip').onclick = tipHide;                                          // QA119-1：點方塊本身只收起，不點到底下的列
  const p = $('#tip'), r = t.getBoundingClientRect(), y = r.bottom + 6;
  const m = App.safe?.() || 8;                                          // QA213-1：橫放時避開瀏海
  p.style.left = Math.max(m, Math.min(r.left, innerWidth - p.offsetWidth - m)) + 'px';
  p.style.top = (y + p.offsetHeight > innerHeight - 70 ? Math.max(8, r.top - p.offsetHeight - 6) : y) + 'px';   // 70：手機底部選單
}
function askEsc(e) {                                                    // QA114-9（R567）：確認列按 Esc 等於按「取消」，搜尋清單與輸入的字留著
  const a = e.key === 'Escape' && $('.star-ask');
  if (!a?.offsetParent || !a.closest('.search') && e.target.closest('.search')) return;   // QA119-3：看不到的確認列、頁上有確認列但正在用搜尋框時，照搜尋框原本的
  e.preventDefault(); e.stopPropagation();
  $(a.closest('.search') ? '#q' : '#starBtn').focus();
  a.remove();
}

// ─── 啟動 ───────────────────────────────────────────────
async function init(again) {
  if (again !== true) {                                                 // 第 109 輪 F109-3：latest.json 讀不到時按「重新載入」再跑一次
    setupTheme();
    new MutationObserver(() => { $('#pageH').textContent = document.title.split('｜')[0]; }).observe($('title'), { childList: true });   // 第 146 輪 F145-24（R775）：第一層標題（index.html，畫面上看不到），文字同瀏覽器分頁
    setupSearch();
    reloadBack();                                                       // 第 176 輪 U173-B1
    const keep = () => { try { reloadSave(); } catch (e) { /* 存不進去就算了 */ } };
    addEventListener('pagehide', keep); document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') keep(); });
    document.addEventListener('click', e => { if (e.target.closest('[data-reload]')) reloadKeep(); if (e.target.closest('#tlForm button')) App.typed = true; }, true);
    document.addEventListener('input', e => { if (e.target.closest('#view') && e.target.id !== 'cmpQ' && !e.target.matches('select, .scr-c input')) App.typed = true; }, true);   // 持股、試算、篩選字只在這一頁的記憶體裡
    document.addEventListener('click', e => { if (e.target.closest('[data-retry]')) App.latest ? route() : init(true); });
    // QA109-2：換頁還沒畫好時，舊畫面的切換按鈕與選單不作用（不然會把網址改回舊的那一頁）
    ['click', 'change'].forEach(t => document.addEventListener(t, e => { if (App.slow && e.target.closest('#view .seg, #view select')) { e.preventDefault(); e.stopPropagation(); } }, true));
  }
  $('#view').innerHTML = '<div class="loading" role="status">載入中…</div>';
  try {
    App.latest = await getJSON('data/latest.json'); groupFT(App.latest);   // 第 191 輪 B191-1
  } catch (e) {
    $('#view').innerHTML = !atHome() || e.net ? failHTML(e) : '<div class="empty">找不到 data/latest.json，請先執行 <code>python3 -m twstock export</code></div>';
    return;
  }
  yearNames(App.latest.date);
  if ($('#q').value) $('#q').dispatchEvent(new Event('input'));     // 第 291 輪 A291-3（R1436）：資料讀完前先打的字，讀完就列出結果
  renderStatus();
  // 第 27 輪：頂欄高度給固定表頭、選股條件列（--top-h）；畫面重畫、捲動、改變大小時重算表頭位置（D27-01）
  const topH = () => { document.documentElement.style.setProperty('--top-h', $('.top').offsetHeight + 'px'); stickHeads(); };
  topH(); addEventListener('resize', topH); addEventListener('scroll', stickHeads, { passive: true });
  const rs = history.replaceState.bind(history); history.replaceState = (...a) => { try { rs(...a); } catch (e) { } };   // QA250-2、QA252-1（R1346）：Safari 10 秒內超過 100 次會丟例外，畫面照樣要換
  history.scrollRestoration = 'manual';                                 // D28-03：捲動位置由 route() 還原（內容是重畫的，瀏覽器自己還原會被蓋掉）
  addEventListener('pageshow', e => { if (e.persisted && scrollKey) window.scrollTo(0, scrollAt[scrollKey] || 0); });   // 第 250 輪 QA250-1（R1345）：從別的網站返回時不會重跑 route()，Safari 會停在最上方
  // QA116-3：popstate 在換網址時立刻發生，早於 hashchange（route）；這段空檔不再記位置，免得把上一頁的鍵寫進新的紀錄。網址其實沒變時 0.1 秒後恢復
  addEventListener('popstate', () => { const k = scrollKey, n = App.hop = App.nav; if (k) scrollAt[k] = window.scrollY; scrollKey = null;
    setTimeout(() => { if (App.nav === n) { scrollKey = scrollKey || k; App.hop = null; } }, 100); });
  addEventListener('scroll', saveScroll, { passive: true }); document.addEventListener('click', saveScroll, true);
  new MutationObserver(stickHeads).observe($('#view'), { childList: true });
  new MutationObserver(moreRight).observe($('#view'), { childList: true, subtree: true, attributeFilter: ['class'] }); addEventListener('resize', moreRight); document.addEventListener('scroll', moreRight, { passive: true, capture: true });   // 第 108 輪：表格內的捲動不冒泡，用 capture
  new MutationObserver(helpLinks).observe($('#view'), { childList: true, subtree: true });   // 第 68 輪 F68-1
  new MutationObserver(helpMore).observe($('#view'), { childList: true, subtree: true });    // 第 70 輪 F70-2
  new MutationObserver(rowTabs).observe($('#view'), { childList: true, subtree: true, attributeFilter: ['class', 'hidden'] });   // 第 113 輪
  new MutationObserver(focBack).observe($('#view'), { childList: true, subtree: true });     // 要在 rowTabs 之後：欄名要先能停
  new MutationObserver(ariaMore).observe($('#view'), { childList: true, subtree: true }); new MutationObserver(ariaList).observe($('#qList'), { childList: true, attributeFilter: ['hidden'] });   // 第 166 輪 C163-5
  document.addEventListener('keydown', () => { App.kb = true; App.foc = null; }, true); document.addEventListener('pointerdown', () => { App.kb = false; App.foc = null; }, true);
  ['click', 'change'].forEach(t => document.addEventListener(t, focMark, true));
  document.addEventListener('mousedown', e => { App.down = e.target; }, true); document.addEventListener('mouseup', () => { App.down = null; }, true);   // F145-14
  ['contextmenu', 'dragend'].forEach(t => document.addEventListener(t, () => App.down && document.dispatchEvent(new MouseEvent('mouseup', { bubbles: true })), true));   // QA146-2：按右鍵、拖曳連結沒有 mouseup，也算放開，畫面才會重算
  document.addEventListener('keydown', rowKey); ['mousedown', 'click', 'auxclick'].forEach(t => document.addEventListener(t, rowNewTab, true));
  document.addEventListener('pointerdown', tipDown, true); $('#view').addEventListener('click', tipTap, true); document.addEventListener('keydown', askEsc, true);   // 第 119 輪
  document.addEventListener('scroll', tipHide, { passive: true, capture: true }); ['resize', 'hashchange'].forEach(t => addEventListener(t, tipHide));
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') recheckLatest(); });
  window.addEventListener('hashchange', () => { if (Date.now() - (App.checkedAt || App.readAt) > 18e5) recheckLatest(); });   // 第 205 輪 B205-1（R1194）：分頁一直在前景時，換頁也會檢查，30 分鐘最多一次
  window.addEventListener('hashchange', route);
  addEventListener('storage', e => { if (!e.key || ['tw.watch', 'tw.hold', 'tw.fee'].includes(e.key)) watchChanged(); });   // 第 114 輪 F114-1；tw.holdOk 不可加：畫持股時會寫它，兩個分頁會互相觸發、停不下來（QA210-1）
  addEventListener('pageshow', e => { if (e.persisted) watchChanged(); });   // 從瀏覽器的返回快取回來：離開期間收不到通知
  document.addEventListener('click', watchDraw);
  route();
}
document.addEventListener('DOMContentLoaded', init);
