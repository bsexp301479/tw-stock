// 第 48 輪 F42-10：報酬率比較 #/compare/代號,代號/區間（最多 4 檔，起點都是 0%）。股票用還原價（ev）、ETF 含息（dv＋gx，同 epf），
// 對照加權指數（data/ix.json：交易日＋加權收盤）。純函式在前（測試用 node 執行），畫面在後；圖表放在 stock.js 的 charts，換頁時 disposeStockCharts 一併釋放
'use strict';

const CMP_MAX = 4, CMP_KEYS = [['20', '20 日'], ['60', '60 日'], ['120', '120 日'], ['y', '今年以來'], ['w', '52 週']];

// 還原事件（R62）：股票 = ev（已是生效的資料列）；ETF = dv ＋ gx 中不在 dv 的日子（參考價 = 收盤 − 官方漲跌，漲跌 null 時 = 收盤；前收 = 上次成交收盤）。
// 套用規則同匯出 _price_events：對到事件日當天或之後第一列，第 0 列或最後一列之後略過；同一列只用第一筆（官方先）；係數 0.02～20 以外略過
function cmpEvents(data) {
  const P = data.prices, ev = data.ev || data.dv || [], ex = new Set(ev.map(e => e.d)), at = {};
  const gx = data.ev ? [] : (data.gx || []).filter(g => !ex.has(g)).map(g => { const i = P.d.indexOf(g);
    return { d: g, p: P.c.slice(0, i).filter(c => c != null).pop(), r: P.ch[i] == null ? P.c[i] : Math.round((P.c[i] - P.ch[i]) * 100) / 100 }; });
  ev.map(e => ({ d: e.d, p: e.p, r: e.r })).concat(gx).sort((a, b) => a.d < b.d ? -1 : a.d > b.d ? 1 : 0).forEach(e => {
    const i = P.d.findIndex(d => d >= e.d);
    if (i > 0 && !at[i] && e.r / e.p >= 0.02 && e.r / e.p <= 20) at[i] = { d: P.d[i], p: e.p, r: e.r };
  });
  return Object.keys(at).map(Number).sort((a, b) => a - b).map(i => at[i]);
}
// 還原收盤 = 收盤 × adjFactors（stock.js）；無成交為 null
function cmpAdj(data) {
  const P = data.prices, af = adjFactors(P.d, cmpEvents(data));
  return P.c.map((c, i) => c == null ? null : c * af[i]);
}
// 起點日（R63，同 stock_perf）：N 日 = 往前第 N 個交易日；y = 前一年最後一個交易日；w = 終點往前 365 天（含）以前最後一個交易日
function cmpBase(days, k) {
  const n = days.length, last = days[n - 1];
  if (k !== 'y' && k !== 'w') return n > +k ? days[n - 1 - k] : null;
  const t = k === 'y' ? last.slice(0, 4) + '-01-01' : new Date(Date.parse(last + 'T00:00:00Z') - 365 * 864e5).toISOString().slice(0, 10);
  const b = days.filter(d => k === 'y' ? d < t : d <= t);
  return b.length ? b[b.length - 1] : null;
}
// 某日（含）以前最後一個有成交的 [日期, 還原收盤]；沒有 → null
function cmpAt(d_, adj, b) {
  for (let i = d_.length - 1; i >= 0; i--) if (d_[i] <= b && adj[i] != null) return [d_[i], adj[i]];
  return null;
}
// 統計（R67）：pts = [[日期, 值]]，第一點是起點。區間報酬 %；最大跌幅 [%, 高點日, 低點日]（沒有下跌 → [0, null, null]）；
// 年化波動 = 相鄰兩點報酬的樣本標準差（n − 1）× √250 × 100，日報酬少於 20 個 → null
function cmpStats(pts) {
  const v = pts.map(p => p[1]), r = v.slice(1).map((x, i) => x / v[i] - 1), n = r.length, m = r.reduce((a, b) => a + b, 0) / n;
  let hi = 0, dd = [0, null, null];
  v.forEach((x, i) => { if (x > v[hi]) hi = i; const y = (x / v[hi] - 1) * 100; if (y < dd[0]) dd = [y, pts[hi][0], pts[i][0]]; });
  return { ret: (v[n] / v[0] - 1) * 100, dd, vol: n < 20 ? null : Math.sqrt(r.reduce((a, b) => a + (b - m) * (b - m), 0) / (n - 1)) * Math.sqrt(250) * 100 };
}
// 一條線：起點 b 到終點每個交易日 [日期, %, 無成交]（無成交沿用之前的值，R65）；統計只用起點那一點＋之後有成交的日子
function cmpLine(days, d_, adj, b) {
  const base = cmpAt(d_, adj, b), at = {}, pts = [base];
  d_.forEach((d, i) => { if (adj[i] != null) at[d] = adj[i]; if (adj[i] != null && d > b) pts.push([d, adj[i]]); });
  let v = base[1];
  const line = days.filter(d => d >= b).map(d => { if (d > b && d in at) v = at[d]; return [d, (v / base[1] - 1) * 100, !(d in at)]; });
  return { line, last: pts[pts.length - 1][0], ...cmpStats(pts) };
}
// 比較（R63～R66）：ix = {d, TAIEX}；S = [{c, d_, adj}]（網址順序）。有一檔在起點日（含）以前沒有成交 → 全部從各檔第一個成交日中最晚的那天起算
function cmpCalc(ix, S, k) {
  const D = ix.d, first = S.map(s => s.d_[s.adj.findIndex(a => a != null)]);
  let b = cmpBase(D, k) || D[0];
  const late = first.some(f => f > b) ? first.reduce((a, f) => f > a ? f : a) : null;
  if (late) b = late;
  return { b, end: D[D.length - 1], late: late ? S.filter((s, j) => first[j] === late).map(s => s.c) : [],
    rows: S.map(s => Object.assign({ c: s.c }, cmpLine(D, s.d_, s.adj, b))), ix: cmpLine(D, D, ix.TAIEX, b) };
}
// 第 170 輪 U169-A1（R1000）：同一段期間的櫃買指數（ix.json 的 TPEX）。舊的 ix.json 沒有這一欄，或起點、終點那天沒有值 → null；中間缺的日子略過
const cmpOtc = (ix, X) => ix.TPEX && [X.b, X.end].every(d => ix.TPEX[ix.d.indexOf(d)] != null) ? cmpLine(ix.d, ix.d, ix.TPEX, X.b) : null;
// 第 107 輪 F104-8（R513）：近一年配息 ÷ 收盤，不跟期間切換。ETF 用 latest 的 ETF 列（數字同 ETF 列表）；股票同個股頁「以收盤計算」（dvSumHTML）：
// 有股本變動、官方沒拆開現金與配股時不算；第 146 輪 F145-5（R786）：原因用個股頁殖利率的同一個註記（x.dyk，loadStock）。Y = 365 天（毫秒）。{ r 配息率 % 或 null, s 第二行小字, d 最近除息, f 填息狀態 }
function cmpDiv(c, x, L) {
  const Y = 31536e6, t = Date.parse(L.date), P = x.prices, st = (n, brk) => n != null ? n + ' 天填息' : brk ? '中斷' : '未填息';
  const out = (sum, px, no, d, f) => ({ r: !no && sum > 0 && px > 0 ? sum / px * 100 : null, s: no || (t - Date.parse(P.d[0]) < Y ? '未滿一年' : ''), d, f });
  if (!L.stocks[c]) { const e = L.etfs.rows[c]; return e.dvd ? out(e.dvc, e.c, e.c > 0 ? '' : '無成交', e.dvd, st(e.dvn, e.dvx)) : { r: null, s: '' }; }
  const y = x.dv ? dvYear(x.dv).c : [], l = y[y.length - 1];
  if (!l) return { r: null, s: '' };
  const chg = (x.ev || []).some(e => e.t !== '息' && e.k !== 'c' && !e.sp && t - Date.parse(e.d) < Y);
  return out(y.reduce((a, r) => a + Math.round(r.c * 1e4 + 1e-6) / 1e4, 0), P.c.filter(v => v != null).pop(), y.some(r => r.c == null) ? '未拆現金' : chg && x.dyk || (chg ? '股本變動' : ''), l.d, st(l.n, l.x));
}
// 搜尋（同頂欄 pick）：代號開頭 → 名稱開頭 → 名稱包含（後兩組依成交額），排除已選的
// 第 186 輪 U186-B2（R1104）：各檔有哪些主動 ETF 持有（個股檔的 active，已出清的不列）。ETF 不列；全部是 ETF 時不顯示
function cmpAct(S, L, nm) {
  const T = S.filter(s => L.stocks[s.c]).map(s => { const A = (s.x.active || []).filter(a => !a.out);
    return `<b>${esc(nm(s.c))}</b> ${A.length ? `${A.length} 檔（${A.map(a => `<a href="#/etf/${a.e}/${s.c}" style="color:var(--blue)">${a.e}</a> ${a.w == null ? '--' : a.w < .005 ? '不到 0.01%' : a.w.toFixed(2) + '%'}${a.d === L.date ? '' : `，${md(a.d)} 的持股`}`).join('、')}）` : '沒有'}`; });
  return T.length ? `<div class="small cmp-act" style="margin-top:8px">主動 ETF 持有（只含本站有收持股清單的主動 ETF，% = 占該 ETF 的權重）：${T.join('；')}</div>` : '';
}
function cmpPick(all, q, skip) {
  const nm = s => s.n.toLowerCase(), rk = ([c, s]) => nm(s) === q ? 0 : /^\d+[LR]$/.test(c) ? 2 : 1, byTv = (a, b) => rk(a) - rk(b) || (b[1].tv ?? 0) - (a[1].tv ?? 0), a = all.filter(([c]) => !skip.includes(c));
  const rest = a.filter(([c]) => !c.toLowerCase().startsWith(q));
  return a.filter(([c]) => c.toLowerCase().startsWith(q)).concat(rest.filter(([, s]) => nm(s).startsWith(q)).sort(byTv), rest.filter(([, s]) => !nm(s).startsWith(q) && nm(s).includes(q)).sort(byTv));
}
// 網址正規化（R68）：轉大寫、去重、去空項、只留今天行情有的代號、最多 4 檔；區間不認得 → w
function cmpNorm(arg, sub, L) {
  try { arg = decodeURIComponent(arg || ''); } catch (e) { }          // 網址列手打的空白、逗號會被編成 %20、%2C（QA48-01）；不合法的 % 照原樣
  const R = L.etfs?.rows || {}, all = [...new Set((arg || '').split(',').map(s => s.trim().toUpperCase()).filter(Boolean))];
  const ok = all.filter(c => L.stocks[c] || R[c]), msg = [];
  if (ok.length < all.length) msg.push(`找不到 ${all.filter(c => !ok.includes(c)).join('、')}，已從比較清單移除`);
  if (ok.length > CMP_MAX) msg.push(`最多比較 ${CMP_MAX} 檔，已保留前 ${CMP_MAX} 檔`);
  return { list: ok.slice(0, CMP_MAX), k: CMP_KEYS.some(([v]) => v === sub) ? sub : 'w', msg };
}
// 顯示用：四捨五入到 2 位，二進位值剛好一半時取偶數（同 Python round，和個股頁近期表現 pf 的數字相同，例 -15.625 → -15.62、2.675 → 2.67）
function cmpR(v) {
  const f = Math.floor(v * 100);
  return /\.\d\d50*$/.test(Math.abs(v).toFixed(20)) ? (f + (f & 1)) / 100 : Number(v.toFixed(2));
}
const pc = v => sgn(v == null ? v : cmpR(v));
const cmpUrl = (list, k) => list.length ? `#/compare/${list.join(',')}/${k}` : '#/compare';
// 第 65 輪 F65-2：季線依季別對齊（不用位置）：有 bt 的各檔季別聯集取最近 12 季（第 75 輪：季別用 bt.q，沒有 q 時用 fin.q）；該季沒有、ETF、業別沒有這一項 → null
function cmpQtr(xs, k) {
  const qs = x => x.bt.q || x.fin.q.map(r => r[0]);
  const Q = [...new Set([].concat(...xs.map(x => x.bt ? qs(x) : [])))].sort((a, b) => a - b).slice(-12);
  return { Q, v: xs.map(x => Q.map(q => { const i = x.bt && x.bt[k] ? qs(x).indexOf(q) : -1; return i < 0 ? null : x.bt[k][i]; })) };
}
// 第 65 輪 F65-1：當沖占成交量依日期對應 dt.ra（不用位置）：起點日之後到終點的交易日；沒有 dt／ra、不在名單、沒有成交 → null
function cmpDt(days, b, x) {
  const at = {};
  ((x.dt && x.dt.ra) || []).forEach((v, i) => { if (v != null) at[x.prices.d[i]] = v; });
  return days.filter(d => d > b).map(d => d in at ? at[d] : null);
}
// 第 167 輪 U163-B5（R980～R986）：基本資料小表，S = [{c, x}]（順序同上方的表）。數字取自已載入的個股檔與 latest 的 ETF 列，股票格式用選股的 SCR_COLS、規模同 ETF 列表；
// 註記同個股頁本益比卡（EPS 集中一季、股本變動、配股未反映）。營收月份都相同時寫在欄名，不同時每格各自標出
function cmpInfo(S, L) {
  const R = L.etfs?.rows || {}, sd = L.etfs?.sd, st = S.filter(s => L.stocks[s.c]), ye = d => String(d).slice(0, 4), s2 = (t, tip) => t ? `<span class="sub2"${tip ? ` title="${esc(tip)}"` : ''}>${t}</span>` : '';
  const rv = x => { const a = x.revenue || [], r = a[a.length - 1], p = r && a.find(q => q[0] === r[0] - 1 && q[1] === r[1]); return r ? { ry: r[4], rm: r[0] * 100 + r[1], rb: p && p[2] } : {}; };
  const mo = k => ye(k) === ye(L.date) ? `${k % 100} 月` : `${ye(k)}/${String(k).slice(4)}`, M = [...new Set(st.map(s => rv(s.x)).filter(r => r.ry != null).map(r => r.rm))];
  const fd = st.map(s => (s.x.fund || {}).date).filter(Boolean).sort().pop(), td = (k, v, x, s = '', c = '') => `<td class="num ${c}">${v == null ? '--' : SCR_COLS[k][2](v, x)}${s}</td>`;
  // 第 210 輪 B210-3（R1220）：本益比、淨值比在這檔自己近一年的位置（個股檔的 val，和個股頁同一個數字）
  const vp = (x, k) => { const V = (x.val || {})[k], v = (x.fund || {})[k]; return !V || v == null ? '' : s2(v <= V[1] ? '一年最低' : v >= V[2] ? '一年最高' : `位置 ${Math.min(V[0], 99)}%`, `近一年 ${fmt(V[1], 2)}～${fmt(V[2], 2)}`); };
  const row = ({ c, x }) => {
    if (!L.stocks[c]) { const e = R[c], z = e.sz;
      return (st.length ? '<td class="num">--</td>'.repeat(3) : '') + `<td class="num">${z == null ? '--' : fmt(z, z >= 100 ? 0 : z >= 10 ? 1 : 2) + '億'}${s2(z == null ? /[KC]$/.test(c) ? '外幣計價，不估計' : '等下一次集保資料' : e.szd ? md(e.szd) + ' 投信公布' : '估計')}</td>`; }
    const f = x.fund || {}, r = rv(x), cap = x.capchg, old = f.date && f.date !== fd ? s2('資料 ' + md(f.date)) : '',
      cs = cap ? s2('股本變動', `${md(cap.d)} ${evName((x.ev || []).find(e => e.d === cap.d) || cap)}，官方值可能尚未調整`) : '';   // 第 278 輪 A278-1（R1409）：淨值比也寫
    return td('pe', f.pe, { top: x.top, nc: x.nc }, vp(x, 'pe') + old + cs + (x.uw ? s2('未反映配股', `官方本益比、淨值比還沒反映 ${md(x.uw)} 的配股`) : '')) + td('pb', f.pb, {}, vp(x, 'pb') + old + cs + (x.uw ? s2('未反映配股', `官方本益比、淨值比還沒反映 ${md(x.uw)} 的配股`) : '')) +
      td('ry', r.ry, { ry: r.ry, rb: r.rb }, r.ry != null && M.length > 1 ? s2(`（${mo(r.rm).replace(' ', '')}）`) : '', cls(r.ry)) + td('mc', (x.mt || {}).mc, {}, x.mt && x.name.endsWith('-DR') ? s2('台灣掛牌股數', '收盤 × 在台灣掛牌的股數') : '');
  };
  const et = S.length > st.length;
  // 第 223 輪 A223-2（R1252）：算法收進「說明」，外面留一句
  const E = S.map(s => !L.stocks[s.c] && R[s.c]).filter(Boolean), est = E.some(e => !e.szd && e.sz != null) ? '標「估計」的規模不是投信公布的淨資產' : '';      // QA223-1、QA223-2
  const ns = [st.some(s => s.x.val) ? '「位置」只和這檔自己比；獲利大增時本益比的位置也會偏低' : st.length ? '市值 = 收盤 × 目前發行股數' : est ? '' : E.some(e => e.szd) ? '規模是投信公布的淨資產' : '「--」= 外幣計價或還沒有集保資料，不估計規模', est].filter(Boolean).join('；');
  return { ns, head: st.length ? `<th>本益比</th><th>淨值比</th><th>營收年增${M.length === 1 ? s2(`（${mo(M[0])}）`) : ''}</th><th>市值${et ? '／規模' : ''}</th>` : '<th>規模</th>', rows: S.map(row),
    note: (st.length ? `本益比、淨值比是${fd ? ' ' + md(fd) + ' ' : ''}官方值；營收年增是各股最新月份的官方值${M.length > 1 ? '，各檔月份不同，標在數字下方' : ''}；市值 = 收盤 × 目前發行股數（今天無成交時用最後成交的收盤），手機可向右滑看。${st.some(s => s.x.val) ? '「位置」= 近一年官方值小於或等於現在的天數比例，只和這檔自己比；獲利大增時本益比的位置也會偏低。' : ''}本益比「--」多半是近 4 季 EPS ≤ 0，官方不計算${st.some(s => !(s.x.fund || {}).date) ? '；本益比與淨值比都是「--」的，是官方沒有提供' : ''}。${st.some(s => s.x.top) ? '「占六成以上」「以外三季合計虧損」指近 4 季 EPS（本站季報）。' : ''}${st.some(s => s.x.nc && !s.x.top) ? CORE_NOTE : ''}` : '') +
      (et ? `標「估計」的 ETF 規模 = ${sd ? md(sd) + ' ' : ''}集保單位數 × 收盤，不是投信公布的淨資產。${st.length ? 'ETF 沒有本益比、淨值比與營收。' : ''}` : '') };
}

// ─── 畫面 ───────────────────────────────────────────────
window.renderCompare = async (arg, sub) => {
  disposeKCharts();
  const L = App.latest, R = L.etfs?.rows || {}, view = $('#view'), nm = c => (L.stocks[c] || R[c]).n;
  let { list, k, msg } = cmpNorm(arg, sub, L);
  const again = !!App.cmpMsg;                                            // 第 305 輪 A305-2（R1449）：線圖程式庫載完的重畫，正在打的搜尋字與焦點要留著
  if (App.cmpMsg) { msg = App.cmpMsg; App.cmpMsg = null; }                // 第 229 輪 A229-1（R1271）：線圖程式庫載完的重畫，網址已經整理過，沿用第一次的說明
  // 第 224 輪 B223-1（R1254）：下面會一個接一個等的檔案先同時下載；這裡失敗不處理，照原本的流程再讀一次
  if (list.length) {
    window.libGo?.('libLC');
    list.forEach(c => loadStock(c, L.stocks[c] ? 'stocks' : 'etfp').catch(() => {}));
    if (!App.cmpIxr && !(Date.now() - App.ixrBad < 60000)) getJSON('data/ixr.json').then(x => { App.cmpIxr = x; }).catch(() => {});
  }
  const ix = App.cmpIx || (App.cmpIx = await getJSON('data/ix.json').catch(e => { if (e.net) throw e; return null; }));
  // 第 116 輪 F114-9（R552）：讀不到的那檔先略過（bad），仍留在網址與已選清單，可移除或重新載入；全部讀不到才整頁失敗
  const bad = {}, data = (ix ? await Promise.all(list.map(c => loadStock(c, L.stocks[c] ? 'stocks' : 'etfp').catch(e => { bad[c] = e; }))) : []).filter(Boolean);
  const got = list.filter(c => !bad[c]), lost = list.filter(c => bad[c]);
  if (lost.length && !got.length) throw bad[lost[0]];
  const no = got.filter((c, j) => ix && !L.stocks[c] && !data[j].epf);       // ETF 沒有 epf（第 46 輪 D138 防呆）不列入
  if (no.length) msg.push(`本站無法確認 ${no.join('、')} 的價格調整，暫不比較`);
  const S = got.map((c, j) => ({ c, x: data[j], d_: ix ? data[j].prices.d : [], adj: ix ? cmpAdj(data[j]) : [], dv: ix && cmpDiv(c, data[j], L) })).filter(s => !no.includes(s.c));
  list = list.filter(c => !no.includes(c));
  if (location.hash !== cmpUrl(list, k)) history.replaceState(history.state, '', cmpUrl(list, k));
  const go = (l, v) => { history.replaceState(null, '', l.length ? cmpUrl(l, v) : '#/compare//' + v); return window.redrawKeepScroll?.(); };   // 第 109 輪：和換頁同一個流程（載入中、失敗、以最後一次為準）
  const X = ix && S.length ? cmpCalc(ix, S, k) : null, col = j => `var(--cmp${j + 1})`, full = list.length >= CMP_MAX;
  // 第 51 輪 F51-4（D195、R84）：加權報酬指數（含息）點線。ixr.json 讀不到 → 不輸出任何新東西；長度或最後一天和 ix.json 不同、起點或終點沒有值 → 不畫，寫一行原因
  const ixr = X && (App.cmpIxr || (Date.now() - App.ixrBad < 60000 ? null : App.cmpIxr = await getJSON('data/ixr.json').catch(() => { App.ixrBad = Date.now(); return null; })));   // 第 146 輪 F145-25（R787）：讀不到後 1 分鐘內不再讀，換期間不用每次等 20 秒
  const miss = ixr && (ixr.d.length !== ix.d.length || ixr.d[ixr.d.length - 1] !== X.end ? X.b : [X.b, X.end].find(d => ixr.TAIEXR[ix.d.indexOf(d)] == null));
  const XR = ixr && !miss ? cmpLine(ix.d, ix.d, ixr.TAIEXR, X.b) : null, ring = 'background:none;box-shadow:inset 0 0 0 1.5px var(--text2)';
  const OX = X && got.some((c, j) => L.stocks[c] && data[j].market === 'TPEx') ? cmpOtc(ix, X) : null;   // 第 170 輪 U169-A1（R1001）：有上櫃股票時表格多一列櫃買指數，圖上的基準線仍只有加權指數
  const st = c => !!L.stocks[c], same = c => list.every(x => st(x) === st(c));   // F114-10（R553）：已選的都是 ETF（或都是股票）時，同類的排前面
  const W = [...App.watch].filter(c => (L.stocks[c] || R[c]) && !list.includes(c)).sort((a, b) => same(b) - same(a)).slice(0, 8);
  // 第 175 輪 U173-C4（R1040～R1043）：清單裡最前面那檔股票的同類股，依最新一天成交額取前 6 檔；已在比較中的不列、不足 6 檔有幾檔列幾檔；滿 4 檔或只有 ETF 時不顯示
  const p1 = list.find(st), PI = p1 && L.stocks[p1].i, PE = PI && !full ? Object.keys(L.stocks).filter(c => L.stocks[c].i === PI && !list.includes(c)).sort((a, b) => (L.stocks[b].tv ?? 0) - (L.stocks[a].tv ?? 0)).slice(0, 6) : [];
  // 第 179 輪 U179-B2（R1068）：最近看過（搜尋框同一份紀錄），扣掉比較中與上面兩行已列的；剛從選股點進去看的，不用加自選也能直接加進來比
  const SN = full ? [] : (App.recent?.() || []).filter(c => (L.stocks[c] || R[c]) && ![list, W, PE].some(x => x.includes(c)));
  const short = '股票用還原價（含股息）、ETF 含配息；加權指數不含股息';      // 短句用變數：test_iter13 數 noteHTML 字面呼叫
  const dtS = '「--」= 當天不在當沖名單、沒有成交或官方尚未公布', qS = '季線最多近 12 季，不跟上方期間切換';      // 第 223 輪 A223-2
  const dvShort = '配息率 = 近一年配息 ÷ 收盤，不跟上方期間切換，和官方殖利率算法不同；用過去的配息，不代表未來，股價下跌時會變高';
  const note = X && `每條線 = 還原收盤 ÷ 起點的還原收盤 − 1。股票的還原價和個股頁 K 線、近期表現相同（除權息、減資、現金增資依官方參考價調整）；ETF 的含息報酬和 ETF 頁「近期表現（含息）」相同（配息在除息日以參考價再投入同一檔，上市 ETF 推測的分割、合併也一起調整）。不含手續費、稅與二代健保補充保費。` +
    'N 日 = 從往前第 N 個交易日的收盤起算（20 日約 1 個月、60 日約 3 個月、120 日約 6 個月）；' + CMP_KEYS[3][1] + '從前一年最後一個交易日起算；52 週從一年前那天（含）以前最後一個交易日起算。' +
    `起點那天沒有成交時，用之前最後一個成交日的收盤；有一檔在起點還沒有成交時，全部改從最晚那檔的第一個成交日起算（不是發行價，本站日線從 ${ix.d[0]} 起）。無成交的日子線持平，今天無成交時用最後成交的收盤。` +
    '最大跌幅 = 區間內從之前的最高點往下的最大跌幅（含起點）；年化波動 = 相鄰兩個成交日漲跌幅的標準差 × √250，數字越大代表每天起伏越大，少於 20 個交易日不計算。' +
    `加權指數是價格指數，不含股息，區間越長影響越大；上櫃股票的個股頁對照櫃買指數，${OX ? '這裡圖上的虛線一律是加權指數，表格另列櫃買指數（同樣不含股息）' : '這裡一律對照加權指數'}。債券、海外、槓桿／反向、期貨 ETF 和股價指數走勢不同。以上都是過去區間的數字，不代表之後的走勢。`;
  const DT = X && S.map(s => cmpDt(ix.d, X.b, s.x)), DD_ = X && ix.d.filter(d => d > X.b), dtOn = DT && DT.some(a => a.some(v => v != null));
  const QO = X ? [['roe', 'ROE'], ['dr', '負債比']].filter(([q]) => S.some(s => s.x.bt && s.x.bt[q] && s.x.bt[q].some(v => v != null))) : [], qk = (QO.find(o => o[0] === App.cmpQk) || QO[0] || [])[0];
  const fq = X ? S.filter(s => s.x.bt && !s.x.bt.dr).map(s => s.c) : [], eq = X ? S.filter(s => !L.stocks[s.c]).map(s => s.c) : [], nq = X ? S.filter(s => L.stocks[s.c] && !s.x.bt).map(s => s.c) : [];
  const BI = X && cmpInfo(S, L);
  const td = s => `<td class="num ${cls(s.ret)}">${pc(s.ret)}%</td>` + (s.dd[1] ? `<td class="num" title="${s.dd[1]} 高點 → ${s.dd[2]}">${pc(s.dd[0])}%</td>` : '<td class="num">0.00%</td>') +
    `<td class="num">${s.vol == null ? '--' : fmt(cmpR(s.vol), 2) + '%'}</td>`;
  const s2 = s => s ? `<span class="sub2">${s}</span>` : '';
  const tdv = (v, e) => `<td class="num">${v.r == null ? '--' : fmt(v.r, 2) + '%' + (e && !v.s ? dvmSub(e) : '')}${s2(v.s)}</td><td class="num">${v.d ? md(v.d) + s2(v.f) : '--'}</td>`, no2 = '<td class="num">--</td>'.repeat(2);
  const cx = $('#view .cmp-r')?.scrollLeft;   // 第 244 輪 R1332：加、移除一檔後，第一行（自選）停在原本滑到的位置
  const oq = again && $('#cmpQ'), ov = oq?.value, of = oq && oq === document.activeElement;
  view.innerHTML = `<section class="sec card cmp"><div class="sec-h"><h2>報酬率比較</h2><span class="muted small">至 ${md(ix ? ix.d[ix.d.length - 1] : L.date)}</span></div>
    <div class="muted small">把最多 4 檔股票或 ETF 放在同一段期間比較，起點都是 0%。</div>
    <div class="cmp-pick">${list.map(c => `<span class="chip cmp-c">${bad[c] ? '' : `<i class="cmp-dot" style="background:${col(S.findIndex(s => s.c === c))}"></i>`}${c} ${esc(nm(c))}<button type="button" class="cmp-x" data-x="${c}" aria-label="移除 ${c}">×</button></span>`).join('')}
      <div class="cmp-q">${full ? '<input id="cmpQ" type="search" placeholder="已滿 4 檔" autocomplete="off" disabled>' : '<input id="cmpQ" type="search" placeholder="加入代號或名稱" autocomplete="off">'}<div id="cmpList" class="qlist" hidden></div></div></div>
    ${W.length && !full ? `<div class="cmp-w small"><span class="muted">自選：</span><div class="cmp-r">${W.map(c => `<a href="#" class="chip" data-add="${c}">${c} ${esc(nm(c))}</a>`).join('')}</div></div>` : ''}
    ${PE.length ? `<div class="cmp-w small"><span class="muted">${esc(nm(p1))}的同類股（${esc(PI)}，依 ${md(L.date)} 成交額排列）：</span><div class="cmp-r">${PE.map(c => `<a href="#" class="chip" data-peer="${c}">${c} ${esc(nm(c))}</a>`).join('')}</div></div>` : ''}
    ${SN.length ? `<div class="cmp-w small" id="cmpSeen"><span class="muted">最近看過：</span><div class="cmp-r">${SN.map(c => `<a href="#" class="chip" data-peer="${c}">${c} ${esc(nm(c))}</a>`).join('')}</div></div>` : ''}
    ${[...new Set(msg)].map(t => `<div class="muted small cmp-msg">${esc(t)}</div>`).join('')}
    ${lost.length ? `<div class="small cmp-msg" role="alert">暫時讀不到 ${lost.map(c => c + ' ' + esc(nm(c))).join('、')} 的資料，先比較其他檔　<button type="button" class="chip" data-retry>重新載入</button></div>` : ''}
    ${!ix ? failHTML({ miss: true }) : !X ? '<div class="empty">輸入代號或名稱，加入要比較的股票或 ETF（最多 4 檔）。也可以從自選頁，或個股頁、ETF 頁的「近期表現」卡點「比較 →」進來。</div>' : `
    ${segHTML('cmpSeg', CMP_KEYS, k)}
    <div class="muted small cmp-s">自 ${X.b} 收盤起算，至 ${X.end} 收盤${ix.TAIEX[ix.TAIEX.length - 1] == null ? '；加權指數還沒有這一天的資料，只算到前一個有資料的交易日' : ''}${!OX && ix.TPEX && got.some((c, j) => L.stocks[c] && data[j].market === 'TPEx') ? '；櫃買指數起點或這一天沒有資料，沒有列出' : ''}</div>
    ${X.late.length ? `<div class="muted small cmp-late">${X.late.join('、')} 在本站 ${X.b} 才有成交，比較起點改為 ${X.b}（各檔與加權指數都從這天起算）</div>` : ''}
    <div class="kleg" id="cmpL"></div><div id="cmpC" class="chart-box cmp-ch"></div>
    <div class="kleg"><span class="lg"><i class="dash"></i>加權指數（不含息）</span><span class="lg">實線 = 各檔（股票還原價、ETF 含息）</span>${XR ? '<span class="lg"><i style="background:none;height:0;border-top:2px dotted var(--text2);border-radius:0"></i>加權報酬指數（含息）</span>' : ''}</div>
    <div class="tbl-wrap"><table class="tbl cmp-tbl"><thead><tr><th>名稱</th><th>區間報酬</th><th>最大跌幅</th><th>年化波動</th><th>配息率</th><th>最近除息</th></tr></thead><tbody>` +
    X.rows.map((r, j) => `<tr><td><i class="cmp-dot" style="background:${col(j)}"></i><a href="#/stock/${r.c}"><b>${esc(nm(r.c))}</b></a> <span class="muted small">${r.c}</span>${r.last < X.end ? `<div class="muted small">最後成交 ${md(r.last)}</div>` : ''}</td>${td(r)}${tdv(S[j].dv, R[r.c])}</tr>`).join('') +
    `<tr><td><i class="cmp-dot cmp-ix"></i><b>加權指數（不含息）</b></td>${td(X.ix)}${no2}</tr>${OX ? `<tr><td><i class="cmp-dot"></i><b>櫃買指數（不含息）</b><div class="muted small">上櫃股票的對照，圖上不畫</div></td>${td(OX)}${no2}</tr>` : ''}${XR ? `<tr><td><i class="cmp-dot" style="${ring}"></i><b>加權報酬指數（含息）</b></td>${td(XR)}${no2}</tr>` : ''}</tbody></table></div>
    <div class="muted small">表格依加入順序排列，手機可向右滑看配息率與最近除息。最大跌幅滑過或點一下可看高點與低點日期；年化波動在區間內少於 20 個交易日時不計算（--）。</div>
    <div class="muted small note-dup">${noteHTML(dvShort, `配息率 = 近一年（365 天）每單位配息或每股現金股利合計 ÷ 收盤，不跟上方期間切換；用過去的配息，不代表未來，股價下跌時會變高。ETF 和 ETF 列表相同（配息倍數的算法也相同）；股票同個股頁股利卡的「以收盤計算」（今年和去年的除息都落在這 365 天、今年次數已達去年時，不含去年較早、和最近一次相隔 200 天以上的那次），和官方殖利率（用最近一個股利所屬年度）算法不同。「未滿一年」= 只含掛牌以來的配息；只寫「--」= 近一年沒有現金配息。面額變更前的股利已換成目前的每股；股票近一年有配股、減資等股本變動，或官方表沒有拆開現金與配股時不計算（--）。`)}</div>${XR ? '<div class="muted small">點線 = 證交所「發行量加權股價報酬指數」：把成分股的現金股利再投入指數計算，口徑接近股票還原價與 ETF 含息報酬；兩條加權線起點都是 0%，分開的幅度大致是期間內成分股發放的現金股利。</div>' : miss ? `<div class="muted small">加權報酬指數（含息）在 ${miss} 沒有資料，這個區間不畫點線。</div>` : ''}
    <div class="muted small" style="margin-top:6px">${noteHTML(short, note)}</div>` +
    `<div class="ch-label" style="margin-top:14px">基本資料（各檔最新，不跟上方期間切換）</div>
    <div class="tbl-wrap"><table class="tbl oi-tbl cmp-bi"><thead><tr><th>名稱</th>${BI.head}</tr></thead><tbody>${S.map((s, j) => `<tr><td style="white-space:normal;min-width:6em"><i class="cmp-dot" style="background:${col(j)}"></i><a href="#/stock/${s.c}"><b>${esc(nm(s.c))}</b></a></td>${BI.rows[j]}</tr>`).join('')}</tbody></table></div>
    <div class="muted small">${noteHTML(BI.ns, BI.note)}</div>${cmpAct(S, L, nm)}` +
    (dtOn ? `<div class="ch-label" style="margin-top:14px">當沖占成交量（%，每個交易日；縱軸固定 0～100%）</div><div class="kleg" id="cmpDL"></div><div id="cmpD" class="chart-box" style="height:200px;cursor:crosshair"></div>
    <div class="muted small">${noteHTML(dtS, `期間 ${DD_[0]}～${X.end}，跟上方期間切換（從上方起點那天的下一個交易日開始）。當沖占成交量 = 當日沖銷成交股數 ÷ 成交股數，同個股頁籌碼分頁；「--」= 當天不在當沖名單、沒有成交或官方尚未公布，中間沒有資料的日子線會斷開，前後都沒有資料的單獨一天畫成圓點。`)}</div>` : '') +
    (qk ? `<div class="ch-label" style="margin-top:14px">${QO.length > 1 ? segHTML('cmpQSeg', QO, qk) : ''}<span id="cmpQT"></span></div><div class="kleg" id="cmpQL"></div><div id="cmpQC" class="chart-box" style="height:200px;cursor:crosshair"></div>
    <div class="muted small">${noteHTML(qS, '依季別對齊，圓點 = 有資料的季，「--」= 該季沒有資料或無法計算，中間缺季時線直接連到下一個有資料的季。ROE（近 4 季）與負債比的算法同個股頁基本面分頁。')}${fq.length ? `${fq.join('、')} 不是一般業，不計算負債比。` : ''}${eq.length ? `${eq.join('、')} 是 ETF，沒有季報。` : ''}${nq.length ? `本站沒有 ${nq.join('、')} 的季報資料。` : ''}</div>` : '')}</section>`;
  const sec = $('#view .cmp'), input = $('#cmpQ'), box = $('#cmpList'); if (cx) $('#view .cmp-r')?.scrollTo(cx, 0);
  sec.addEventListener('click', e => { const a = e.target.closest('[data-add],[data-peer]'), x = e.target.closest('[data-x]');
    if (a) { e.preventDefault(); go(list.concat(a.dataset.add || a.dataset.peer), k); } else if (x) go(list.filter(c => c !== x.dataset.x), k); });
  let hits = [], on = -1;
  const cand = M => Object.entries(M).map(([c, s]) => [c, { ...s, n: App.norm(s.n) }]);   // 第 107 輪（R514）：寫法統一同頂端搜尋；清單仍顯示官方名稱
  const draw = () => { const q = input.value.trim();
    box.innerHTML = hits.map(([c, s], i) => `<a href="#" data-add="${c}"${i === on ? ' class="on"' : ''}><span class="code">${c}</span><span class="qn"${s.fw ? ' style="white-space:normal"' : ''}>${esc(nm(c) + (s.fw ? `（${App.latest.fn[c]}）` : ''))}</span><span class="muted small">${esc(s.i ?? 'ETF')}</span></a>`).join('') ||
      (q ? `<div class="qnone">找不到「${esc(q)}」，可輸入代號或名稱的一部分</div>` : '');
    box.hidden = !box.innerHTML; };
  input.addEventListener('input', () => { const q = App.norm(input.value);
    hits = q ? cmpPick(cand(L.stocks), q, list).concat(cmpPick(cand(R), q, list)).slice(0, 8) : [];
    // 第 193 輪 A193-4（R1136）：找不到時分詞再找；「高股息」的兩種寫法一起找（同頂端搜尋、ETF 列表）
    const ws = input.value.replace(/[()（）]/g, ' ').replace(/\d{4,}([A-Z](?![A-Z\d]))?/i, ' $& ').trim().split(/\s+/).map(App.norm), hi = s => s.replace(/高股(?=息)/g, '高');
    if ((ws[1] || ws[0] && /[()（）]/.test(input.value)) && !hits.length || /高股?息/.test(q)) hits = cand({ ...L.stocks, ...R }).filter(([c, s]) => !list.includes(c) && ws.every(w => c.toLowerCase() === w || hi(s.n).includes(hi(w)))).sort((a, b) => /^\d+[LR]$/.test(a[0]) - /^\d+[LR]$/.test(b[0]) || (b[1].tv ?? 0) - (a[1].tv ?? 0)).slice(0, 8);
    if (!hits.length && L.fn) hits = App.fnPick(q).filter(([c]) => !list.includes(c)).slice(0, 8).map(([c, s]) => [c, { ...s, fw: 1 }]);   // 第 198 輪 B198-1：公司全名，同頂端搜尋
    on = -1; draw(); });
  input.addEventListener('keydown', e => {
    if (e.isComposing || e.keyCode === 229) return;                     // 注音、倉頡選字中的 Enter 不送出
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { const n = hits.length;
      if (n) on = e.key === 'ArrowDown' ? (on + 1) % n : (on <= 0 ? n : on) - 1;
      draw(); e.preventDefault();
    } else if (e.key === 'Enter') { e.preventDefault();
      const q = App.norm(input.value), h = hits[on] || hits.filter(([c]) => c.toLowerCase() === q)[0];
      if (h) go(list.concat(h[0]), k)?.then(() => { if (matchMedia('(hover:hover) and (pointer:fine)').matches) $('#cmpQ')?.focus({ preventScroll: true }); if ($('#cmpQ')?.disabled && App.kb) [...document.querySelectorAll('.cmp-x')].pop()?.focus({ preventScroll: true }); });   // 第 113 輪 D867：觸控裝置不聚焦（會跳出鍵盤）
    } else if (e.key === 'Escape') { box.hidden = true; input.blur(); }
  });
  box.addEventListener('mousedown', e => e.preventDefault());           // 點清單時輸入框不失焦，點其他地方才關閉
  input.addEventListener('blur', () => { box.hidden = true; });
  if (ov) { input.value = ov; if (of) { input.focus({ preventScroll: true }); input.dispatchEvent(new Event('input')); } }
  if (!X) return;
  onSeg('cmpSeg', v => go(list, v));
  const show = i => { $('#cmpL').innerHTML = `<span><b>${X.ix.line[i][0].split('-').join('/')}</b></span>` +
    X.rows.map((r, j) => `<span><i class="cmp-dot" style="background:${col(j)}"></i>${r.c} <b>${pc(r.line[i][1])}%</b>${r.line[i][2] ? '（無成交）' : ''}</span>`).join('') +
    `<span><i class="cmp-dot cmp-ix"></i>加權 <b>${pc(X.ix.line[i][1])}%</b></span>` +
    (XR ? `<span><i class="cmp-dot" style="${ring}"></i>含息 <b>${XR.line[i][2] ? '--' : pc(XR.line[i][1]) + '%'}</b></span>` : ''); };
  const LC = window.LightweightCharts, T = X.ix.line.length;
  show(T - 1);
  if (!LC) return window.libWait?.('libLC', '#cmpC', () => { App.cmpMsg = msg; redrawKeepScroll(); });
  const dt = t => typeof t === 'string' ? t : [t.year, t.month, t.day].map(x => String(x).padStart(2, '0')).join('-');
  const c = LC.createChart($('#cmpC'), { autoSize: true, handleScroll: false, handleScale: false,
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 11, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: css('--border') } },
    rightPriceScale: { borderVisible: false, minimumWidth: 76, entireTextOnly: true },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true,
      tickMarkFormatter: (t, type) => { const [y, m, d] = dt(t).split('-').map(Number); return type === 0 ? String(y) : type === 1 ? `${m}月` : `${m}/${d}`; } },
    localization: { locale: 'zh-TW', timeFormatter: t => dt(t).split('-').join('/') } });
  const px = { type: 'custom', minMove: 0.01, formatter: v => sgn(v) + '%' };
  const add = (s, color, st, w) => { const x = c.addLineSeries({ color, lineStyle: st, lineWidth: w, priceFormat: px, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
    x.setData(s.line.map(([d, v]) => ({ time: d, value: v }))); return x; };
  add(X.ix, css('--text2'), 2, 1).createPriceLine({ price: 0, color: css('--border2'), lineWidth: 1, lineStyle: 0, axisLabelVisible: false, title: '' });
  if (XR) add(XR, css('--text2'), 1, 2);                                // 第 51 輪：點線（lineStyle 1）= 加權報酬指數（含息），畫在各檔實線之下
  X.rows.forEach((r, j) => add(r, css(`--cmp${j + 1}`), 0, 2));
  charts = [c];                                                          // stock.js：route() 換頁時 disposeStockCharts 釋放
  c.timeScale().fitContent();
  c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time !== undefined && i >= 0 && i < T ? i : T - 1); });
  // 第 65 輪 F65-3：當沖與季線兩張小圖（不能拖曳縮放；十字線各自顯示當天／當季數字）
  const mini = (el, fx, tick, A, times, leg, lab) => { const g = LC.createChart(el, { autoSize: true, handleScroll: false, handleScale: false,
      layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 11, attributionLogo: false },
      grid: { vertLines: { visible: false }, horzLines: { color: css('--border') } }, rightPriceScale: { borderVisible: false, minimumWidth: 76, entireTextOnly: true },
      timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true, tickMarkFormatter: tick }, localization: { locale: 'zh-TW', timeFormatter: lab } });
    A.forEach((a, j) => { const s = g.addLineSeries({ color: css(`--cmp${j + 1}`), lineWidth: 2, priceFormat: { type: 'custom', minMove: 0.01, formatter: fx }, priceLineVisible: false, lastValueVisible: false, pointMarkersVisible: fx !== dfx, crosshairMarkerBackgroundColor: css(`--cmp${j + 1}`),   // 第 134 輪 QA134-1：缺日前一天的線是透明的，滑鼠圓點要另外給顏色
      autoscaleInfoProvider: fx === dfx ? () => ({ priceRange: { minValue: 0, maxValue: 100 } }) : undefined });
      s.setData(a.map((v, i) => v == null ? { time: times[i] } : { time: times[i], value: v, ...(fx === dfx && a[i + 1] === null ? { color: 'transparent' } : {}) }));   // 第 134 輪 D1198：當沖缺日斷開、單獨一天畫圓點（同 stock.js 籌碼圖）；季線有圓點，缺季照舊連接
      const one = fx !== dfx ? [] : a.flatMap((v, i) => v != null && a[i - 1] == null && a[i + 1] == null ? [{ time: times[i], position: 'inBar', shape: 'circle', size: 0.5, color: css(`--cmp${j + 1}`) }] : []);
      if (one.length) s.setMarkers(one); });
    const L2 = i => { leg.innerHTML = `<span><b>${lab(times[i])}</b></span>` + A.map((a, j) => `<span><i class="cmp-dot" style="background:${col(j)}"></i>${S[j].c} <b>${a[i] == null ? '--' : fx(a[i])}</b></span>`).join(''); };
    L2(times.length - 1); g.timeScale().fitContent();
    g.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); L2(p.time !== undefined && i >= 0 && i < times.length ? i : times.length - 1); });
    charts.push(g); return g; };
  const dfx = v => fmt(v, 2) + '%';
  if (dtOn) mini($('#cmpD'), dfx, t => { const [, m, d] = dt(t).split('-').map(Number); return `${m}/${d}`; }, DT, DD_, $('#cmpDL'), t => dt(t).split('-').join('/'));
  const qd = q => `${Math.floor(q / 100)}-${['03-31', '06-30', '09-30', '12-31'][q % 100 - 1]}`;
  const drawQ = k => { charts.filter(g => g.__q).forEach(g => { g.remove(); charts.splice(charts.indexOf(g), 1); });
    const R_ = cmpQtr(S.map(s => s.x), k), times = R_.Q.map(qd), back = {}; times.forEach((t, i) => { back[t] = R_.Q[i]; });
    $('#cmpQT').textContent = k === 'roe' ? `近 ${R_.Q.length} 季 ROE（%，每一季都是往前 4 季的淨利）` : `近 ${R_.Q.length} 季負債比（%，季底）`; $('#cmpQC').innerHTML = '';
    mini($('#cmpQC'), v => fmt(v, 1) + '%', t => qShort(back[dt(t)]), R_.v, times, $('#cmpQL'), t => qName(back[dt(t)])).__q = 1; };
  if (qk) { drawQ(qk); if (QO.length > 1) onSeg('cmpQSeg', v => { App.cmpQk = v; document.querySelectorAll('#cmpQSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); drawQ(v); }); }
};
