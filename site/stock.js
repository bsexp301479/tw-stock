// 個股頁：K 線 + 均線、成交量、法人買賣超、融資融券、MACD（同步拖曳/縮放），以及基本面與月營收
'use strict';

let charts = [], syncLeader = null;
const CHART_IDS = ['kC', 'vC', 'iC', 'gC', 'mC'];   // gC（融資融券）只在有 mg 時存在
// 法人買賣超堆疊柱：外資在最靠近零軸的一層，往外依序投信、自營
const INVESTORS = [['f', '外資', '#4C6EF5'], ['t', '投信', '#F08C00'], ['dl', '自營', '#AE3EC9']];
const NET_TIP = '合計 = 官方三大法人合計（股數）換算張數，和外資、投信、自營各自四捨五入後相加可能差 1 張；週／月 K 是每日合計相加，可能和股數加總後四捨五入差 1～2 張';   // 第 24 輪 F24-8

const disposeKCharts = () => { charts.forEach(c => c.remove()); charts = []; };
// 離開個股頁時一併釋放月營收圖；切換日／週／月只重建 K 線（buildCharts），不動月營收圖
window.disposeStockCharts = () => {
  disposeKCharts();
  if (window.Plotly && $('#revC')) Plotly.purge('revC');
};

const MARGIN_NOTE = { O: '停止融資', X: '停止融券', '@': '融資分配', '%': '融券分配', '!': '停止買賣' };   // 上市註記；上櫃只解讀 O、X（第 188 輪 B188-3）
// 第 22 輪 F22-1：連續天數的文字；|n| < 2 不寫，30 = 最多看 30 日（匯出 streak 的上限）→「30 日以上」
const runTxt = (n, up, dn) => Math.abs(n || 0) < 2 ? '' : `連${n > 0 ? up : dn} ${Math.abs(n) >= 30 ? '30 日以上' : Math.abs(n) + ' 日'}`;
// 融資、借券餘額的連續增減天數（張；面額變更、減資依官方換算 mg.k，同還原模式的融資融券圖）；算到 to（該卡資料日），最多 30 日，增減 0 或缺值中斷
function balStreak(G, D, key, to) {
  const a = G?.[key], gk = d => (G.k || []).reduce((p, x) => x.d > d ? p * x.k : p, 1);
  const v = (a || []).map((x, i) => x == null ? null : Math.round(x * gk(D[i]))).filter((_, i) => D[i] <= to).slice(-31);
  let n = 0;
  for (let i = v.length - 1; i > 0; i--) {
    const x = v[i] == null || v[i - 1] == null ? 0 : v[i] - v[i - 1];
    if (!x || (n && (x > 0) !== (n > 0))) break;
    n += x > 0 ? 1 : -1;
  }
  return n;
}

// 第 23 輪 F23-1：近期表現（匯出端 pf = [[區間, 基準日, 本股 %, 指數 %, 差距]]，和選股 5／20／60 日報酬、相對強度同一套）；停牌、ETF 沒有 pf。nt = 本股最後成交日（今天無成交時）
const PF_NAME = { 5: '5 日', 20: '20 日', 60: '60 日', 120: '120 日', y: '今年以來', w: '52 週' };
// 第 46 輪 F46-2：etf = ETF 代號時為 ETF 版（etfp/ 的 epf：含息、上市上櫃一律對照加權指數、代號尾碼 B／L／R／U 多一行提示），股票輸出不變
function perfHTML(pf, mkt, nt, etf = false) {
  const ix = mkt === 'TWSE' || etf ? '加權指數' : '櫃買指數', ls = mkt === 'TWSE' ? '上市以來' : '上櫃以來', at = k => pf.find(r => r[0] === k)?.[1];
  const td = (v, u) => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v) + u}</td>`;
  const short = etf ? '含息報酬（配息在除息日再投入）；加權指數不含股息，長區間的差距會偏向 ETF' : '還原價（含股息）；指數不含股息，長區間的差距會偏向個股';      // 短句用變數：test_iter13 數 noteHTML 字面呼叫
  const full = etf ? `差距 = 本檔 − 加權指數（百分點；各欄分別四捨五入，相減可能差 0.01）。本檔用含息還原收盤：除息日依證交所、櫃買中心除息表的參考價 ÷ 除息前收盤，調整之前的價格，等於把配息在除息日以參考價再投入同一檔；上市 ETF 推測的其他價格調整（多為分割、合併）也一起調整，上櫃 ETF 的分割、合併本站無法辨識。K 線選「還原」時和頁首 52 週高低都用同一種調整。不含手續費、稅與二代健保補充保費。今天無成交時用最後成交的收盤。加權指數是價格指數，不含股息，所以區間越長，差距越偏向 ETF；ETF 追蹤的指數和加權指數不同，債券、海外、槓桿／反向、期貨 ETF 的差距只能當參考。N 日 = 從往前第 N 個交易日的收盤起算（20 日約 1 個月、60 日約 3 個月、120 日約 6 個月）；${PF_NAME.y}從 ${at('y')} 收盤起算；52 週從 ${at('w')} 收盤起算。「--」= 基準日時本站還沒有這檔的成交${at('s') ? `；${ls}從本站第一個成交日 ${at('s')} 的收盤起算，不是發行價（本站日線從 2025-10-30 起）` : ''}。`
    : `差距 = 本股 − ${ix}（百分點；各欄分別四捨五入，相減可能差 0.01）。本股用還原收盤（除權息、減資、現金增資依官方參考價調整，和 K 線、52 週高低、選股相同），今天無成交時用最後成交的收盤；${ix}是價格指數，不含股息，所以區間越長，差距越偏向本股（大約是期間的殖利率）。` +
    `N 日 = 從往前第 N 個交易日的收盤起算，5、20、60 日和選股的 5／20／60 日報酬、20／60 日相對強度相同；${PF_NAME.y}從 ${at('y')} 收盤起算；52 週從 ${at('w')} 收盤起算。` +
    `「--」= 基準日時本站還沒有這檔的成交${at('s') ? `；${ls}從本站第一個成交日 ${at('s')} 的收盤起算，不是承銷價（本站日線從 2025-10-30 起，復牌或轉換為控股公司的股票也從第一個成交日起算）` : ''}` +
    `${at('r') ? `；本站資料從本站第一個成交日 ${at('r')} 的收盤起算，不是${ls}：官方${ls.slice(0, 2)}日期之後的第一個交易日不是這一天（停止交易後恢復、轉換市場，或在本站日線起始日 2025-10-30 之前就已${ls.slice(0, 2)}）` : ''}。`;   // 第 59 輪 F59-5
  const bf = '債券 ETF 和股價指數走勢不同，差距只能當參考。', fxn = '投資海外債券的，新台幣匯率也會影響價格。', tip = etf && { B: bf + fxn, D: bf + fxn, C: bf, L: '槓桿、反向 ETF 每日追蹤指數報酬的倍數，區間報酬不等於指數報酬乘以倍數。',
    U: '期貨 ETF 追蹤期貨價格，和股價指數走勢不同，差距只能當參考。' }[etf.slice(-1).replace('R', 'L')], me = etf ? '本檔' : '本股';
  const X = App.latest.ixr, xr = X && X.d === App.latest.date && (mkt === 'TWSE' || etf) ? `<div class="muted small" style="margin-top:6px" title="證交所發行量加權股價報酬指數：成分股的現金股利再投入指數計算；表格的加權指數欄是價格指數，不含股息">加權報酬指數（含息）同期：${X.pf.filter(r => r[0] === 'y' || r[0] === 'w').map(([k, , v]) => `${PF_NAME[k]} ${v == null ? '--' : sgn(v) + '%'}`).join('、')}</div>` : '';   // 第 51 輪 F51-5：上市股票與所有 ETF；沒有 latest.ixr 時輸出不變
  return `<section class="sec card"><div class="sec-h"><h2>${etf ? '近期表現（含息）' : '近期表現'}</h2><span class="muted small">至 ${md(App.latest.date)}${nt ? `，${me}最後成交 ${md(nt)}` : ''}</span></div>${tip ? `<div class="muted small">${tip}</div>` : ''}
    <div class="tbl-wrap"><table class="tbl pf-tbl"><thead><tr><th>區間</th><th>${me}</th><th>${ix}</th><th>差距</th></tr></thead><tbody>` +
    pf.map(([k, b, s, i, g]) => `<tr><td>${k === 's' ? `${ls}<span>${md(b)} 收盤起</span>` : k === 'r' ? `本站資料<span>${md(b)} 收盤起</span>` : PF_NAME[k]}</td>${td(s, '%')}${td(i, '%')}${td(g, '')}</tr>`).join('') +
    `</tbody></table></div>${xr}<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div></section>`;
}

// 第 152 輪 A148-7（R852）：近期表現表格下一行 52 週最大跌幅、年化波動。直接用比較頁的 cmpCalc，數字和 #/compare/代號/w 相同；52 週前還沒有成交、成交日太少、讀不到 ix.json 就不寫
// 第 170 輪 U169-A1（R1000）：上櫃股票括號內改用櫃買指數，和上面的表格一致；沒有櫃買指數時只寫本股、不寫括號。第 181 輪 U181-X（R1079）：ETF（有 epf）一律加權指數，也和表格一致
async function riskLine(sec, code, data) {
  const ix = App.cmpIx || (App.cmpIx = await getJSON('data/ix.json').catch(() => null));
  const X = ix && cmpCalc(ix, [{ c: code, d_: data.prices.d, adj: cmpAdj(data) }], 'w'), r = X && X.rows[0], otc = data.market === 'TPEx' && !data.epf, I = X && (otc ? cmpOtc(ix, X) : X.ix), t = (n, v, i) => `<span class="nw">${n} <b class="num">${fmt(cmpR(v), 2)}%</b>${I ? `（${otc ? '櫃買指數' : '加權指數'} <span class="num">${fmt(cmpR(i), 2)}%</span>）` : ''}</span>`;
  if (r && !X.late.length && r.vol != null) sec.querySelector('.tbl-wrap').insertAdjacentHTML('afterend',
    `<div class="small pf-risk" style="margin-top:6px">${t('52 週最大跌幅', r.dd[0], I?.dd[0])}　${t('年化波動', r.vol, I?.vol)}　<a class="nw" style="color:var(--blue)" href="#/help/mdd">名詞說明 →</a></div>`);
}

// 第 181 輪 U181-3（R1078）：同類股中位數（匯出的 latest.pfm，上市＋上櫃、含本股）；沒有這個類股就不寫
function pfMed(sec, data) {
  const M = data.pf && App.latest.pfm?.[data.industry];
  if (!M) return '';
  sec.querySelector('.pf-tbl').classList.add('pf-4');                   // 第 182 輪 B2（R1081）：改成表格的一欄，不用自己對回區間
  sec.querySelector('.pf-tbl thead tr').insertAdjacentHTML('beforeend', '<th>同類股</th>');
  sec.querySelectorAll('.pf-tbl tbody tr').forEach((tr, i) => { const v = M[1][i]; tr.insertAdjacentHTML('beforeend', i > 5 ? '<td></td>' : `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v) + '%'}</td>`); });
  return `<div class="muted small pf-med" style="margin-top:6px" title="同一類股（上市＋上櫃，含本股）每檔報酬由小到大排列、正中間的數字，所以和頁首類股今天的漲跌算法不同。不含已沒有最新行情的股票；某區間還沒有成交的不算">同類股 = ${esc(data.industry)} ${M[0]} 檔報酬的中位數，不依市值加權</div>`;
}
// 第 181 輪 U181-2（R1077）：近一年有配息的 ETF，另寫只看價格的報酬（只還原分割、合併，不還原除息），起點和表格的 52 週、今年以來相同；區間內沒有除息就不寫
function epPrice(data) {
  const P = data.prices, dv = new Set((data.dv || []).map(e => e.d));
  const adj = cmpAdj({ prices: P, dv: [], gx: (data.gx || []).filter(d => !dv.has(d)) });
  const t = (data.epf || []).filter(r => (r[0] === 'w' || r[0] === 'y') && r[2] != null && [...dv].some(d => d > r[1])).sort((a, b) => a[0] < b[0] ? -1 : 1).map(([k, b, v]) => {
    const p = (cmpAt(P.d, adj, P.d.at(-1))[1] / cmpAt(P.d, adj, b)[1] - 1) * 100;
    return `<span class="nw">${PF_NAME[k]} <b class="num ${cls(cmpR(p))}">${sgn(cmpR(p))}%</b>（含息 <span class="num">${sgn(v)}%</span>）</span>`; });
  return t.length ? `<div class="small pf-px" style="margin-top:6px" title="只還原分割、合併，沒有把配息加回去；和含息報酬的差距是配息在除息日再投入的效果，不等於配息率">只看價格、不計配息：${t.join('　')}　<span class="muted">差距是配息再投入的效果，不等於配息率</span></div>` : '';
}

// 第 170 輪 U169-A2（R1003）：沒有最新行情的股票，頁首引用本站收錄的最近一則相關主旨 [日期, 時間, 主旨, 是否為終止上市（櫃）或停止買賣]，只引用、不判定原因；沒有就 undefined。
// 不引用：子公司、公司債、權證、特別股、限制員工權利新股與庫藏股註銷（都不會讓股票暫停交易）；減資、面額變更要在最後成交日（含）以前就公告過，而且本站沒有已完成的減資、面額變更事件；暫停交易要在最後成交日（含）以後
function goneMn(mn, lt, ev) {
  const R = (mn?.r || []).filter(r => !/子公司|公司債|權證|特別股|限制員工|庫藏股|買回/.test(r[2])), end = s => /終止上[市櫃]|停止買賣/.test(s);
  const swap = s => /減資.*換[股發]|換[股發].*減資|面額.*變更|變更.*面額/.test(s), ok = R.some(r => swap(r[2]) && r[0] <= lt) && !(ev || []).some(e => e.t === '減' || e.t === '面');
  const r = R.find(r => end(r[2]) || (ok && swap(r[2])) || (/暫停交易/.test(r[2]) && r[0] >= lt));
  return r && [...r, end(r[2])];
}

// 第 59 輪 F59-6：公司資料卡（基本面分頁最上方；匯出端 co，沒有 co 不輸出）。官方文字一律 esc；網址只連 http／https 且主機名稱含「.」
function coLink(w) {
  const h = /^https?:\/\//i.test(w) ? w : 'https://' + w;
  try {
    const u = new URL(h);
    if (/^https?:$/.test(u.protocol) && u.hostname.includes('.') && !/\s/.test(u.hostname)) return `<a href="${esc(h)}" target="_blank" rel="noopener noreferrer" style="overflow-wrap:anywhere">${esc(w)}</a>`;
  } catch (e) { /* 解析失敗 → 純文字 */ }
  return esc(w);
}
const coYears = (d, t) => { const [y, m, n] = d.split('-').map(Number), [ty, tm, tn] = t.split('-').map(Number); return ty - y - (tm < m || (tm === m && tn < n) ? 1 : 0); };
// 第 91 輪 F87-7：co.ip = 新上市（櫃）未滿 1 年的承銷價（上市）或首日參考價（上櫃）{p 價格, d 最後成交日, c 收盤, x 期間有除權息或減資}；沒有 ip 不輸出
const IP_NOTE = { TWSE: '承銷價依證交所「最近上市公司」開放資料，上市未滿 1 年才顯示。',
  TPEx: '首日參考價 = 上櫃第一個交易日的收盤 − 漲跌（櫃買中心計算首日漲跌的基準）。櫃買中心沒有承銷價的開放資料；有公開承銷的初次上櫃，首日參考價通常就是承銷價，分割新設、轉換為控股公司則不是。上櫃未滿 1 年才顯示。' };
// 第 206 輪 A206-1（R1199）：近 30 天自己公司的董事長、總經理、發言人異動公告，每種職稱只引最近一則主旨原文；不判定誰接任
function coMn(mn) {
  const out = [];
  ['董事長', '總經理', '發言人'].forEach(k => { const r = (mn?.r || []).filter(([, , s]) => !/[子孫]公司|授權|競業|司法|之訴|代(?![理表])/.test(s) && /異動|變動|更換|[選委聘解續派]任|推[選舉]|任[命用]|新任|[接擔陞]任|晉升|辭|離職|退休|真除|職務調整|改選|逝世/.test(s) && s.replace(/副(董事長|總經理)|代理發言人|總經理室|事業[群部處].{0,4}總經理/g, '').includes(k))
    .reduce((a, b) => !a || b[0] + b[1] > a[0] + a[1] ? b : a, null); if (r && !out.includes(r)) out.push(r); });
  return out.length ? `<div class="small val-note">${out.map(r => `${md(r[0])} 公告「${esc(r[2])}」`).join('、')}（官方主旨原文）；上面的姓名是官方基本資料，可能還沒更新</div>` : '';
}
function coHTML(co, mkt, mn) {
  const v = x => x == null ? '--' : esc(x), dt = d => d ? `${d.replace(/-/g, '/')}（${coYears(d, App.latest.date) >= 1 ? `滿 ${coYears(d, App.latest.date)} 年` : '未滿 1 年'}）` : '--';
  const I = co.ip, ipn = mkt === 'TWSE' ? '承銷價' : '首日參考價';
  const rows = [['公司全名', v(co.n)], ['董事長', v(co.ch)], ['總經理', v(co.pr)], ['發言人', co.sp ? v(co.sp) + (co.st ? `（${esc(co.st)}）` : '') : '--'],
    ['成立日期', dt(co.f)], [mkt === 'TWSE' ? '上市日期' : '上櫃日期', dt(co.l)],
    I && [ipn, `${fmt(I.p, 2)} 元${I.c == null ? '' : `（${md(I.d)} 收盤 ${fmt(I.c, 2)}，相對${ipn} ${sgn((I.c / I.p - 1) * 100)}%${I.x ? '；期間有除權息或減資，收盤未調整' : ''}）`}`],
    ['實收資本額', co.c == null ? '--' : `${fmt(co.c / 1e8, 2)} 億元`],
    co.pv && ['每股面額', esc(co.pv)], co.ps > 0 && ['特別股', `${fmt(co.ps)} 股`], co.fr && ['外國企業註冊地', esc(co.fr)], co.w && ['公司網址', coLink(co.w)]];
  return `<section class="sec card"><div class="sec-h"><h2>公司資料</h2><span class="muted small">官方基本資料 ${md(co.d)}</span></div>` +
    rows.filter(Boolean).map(([k, x]) => `<div class="al-near al-l"><span class="muted" style="flex:none;min-width:7.5em">${k}</span><span>${x}</span></div>`).join('') + (mn ? coMn(mn) : '') +
    `<div class="muted small">依證交所、櫃買中心每日公開的公司基本資料；姓名、職稱照官方原文。${I ? IP_NOTE[mkt] : ''}</div></section>`;
}

// 第 24 輪 F24-6：股利與填息（匯出端 dv：d 除權息日、t 類型、k 分類、c 現金股利、s 每仟股配股、a 權值＋息值（沒有 c 時）、p 除權息前收盤、
// f 填息日、n 第幾個交易日、x = [日期, 原因] 股本變動後不再比較、o 換算前的原金額（第 130 輪，loadStock））；填息在匯出端算，這裡只顯示。D36-12：金額最多 4 位小數、去掉尾端 0
const dfmt = (n, d = 4) => n == null ? '--' : Number(n).toLocaleString('zh-TW', { maximumFractionDigits: d });
// 第 36 輪 F36-2：etf = true 時為 ETF 版（標題「配息與填息」、沒有配股欄、說明不同），股票輸出不變
function divHTML(dv, mkt, P, etf = false, ev = null) {
  const head = `<section class="sec card"><div class="sec-h"><h2>${etf ? '配息與填息' : '股利與填息'}</h2></div>`, from = P.d[0];
  const inc = (ev || []).filter(e => e.t === '權' && e.k === 'c').at(-1);          // 第 206 輪 A206-2（R1200）
  if (!dv.length) return `${head}<div class="muted small">${from} 起沒有${etf ? '除息' : '除權息'}紀錄${inc ? `；${md(inc.d)} 的除權是現金增資（要出錢認購），不是股利，所以不列` : ''}</div></section>`;
  const tr = P.c.map((c, i) => c != null ? i : -1).filter(i => i >= 0), lt = tr[tr.length - 1], lc = P.c[lt];
  const late = P.d[lt] !== App.latest.date ? `，最後成交 ${md(P.d[lt])}` : '';      // D37-7：停牌股照算，寫最後成交日
  const split = r => mkt === 'TWSE' && r.t === '權息' && r.c == null ? ` title="上市除權息的官方表只有權值＋息值合計 ${dfmt(r.a, 6)} 元${r.o != null ? `（已換算，原金額 ${dfmt(r.o, 6)} 元）` : ''}，無法拆分現金與配股"` : '';
  const cash = r => r.c > 0 ? dfmt(r.c) : `<span${split(r)}>--</span>`;
  const stock = r => r.s ? fmt(r.s, 2) : mkt === 'TWSE' && (r.t === '權' || r.k === 's')
    ? `<span title="上市的官方表沒有配股數${r.t === '權' && r.a != null ? `；權值＋息值 ${dfmt(r.a, 6)} 元` : ''}">有</span>` : `<span${split(r)}>--</span>`;
  const dt = (r, d) => d.slice(0, 4) === r.d.slice(0, 4) ? md(d) : d.replaceAll('-', '/');      // 第 258 輪 B258-2（R1368）：和除息日不同年的寫年份
  const fill = r => r.t === '權' ? '<span title="純配股不計算填權">--</span>' : r.f ? `${r.n === 1 ? '當天' : dt(r, r.f)}<span>第 ${r.n} 個交易日</span>`
    : r.x ? `不再比較<span>${dt(r, r.x[0])} ${r.x[1]}後</span>` : `尚未填息<span>還差 ${fmt(r.p - lc, 2)} 元，+${fmt((r.p - lc) / lc * 100, 2)}%${late}</span>`;
  const short = `填息 = 收盤回到除息前收盤；天數含除息日當天。資料自 ${from} 起`;     // 短句用變數：test_iter13 數 noteHTML 字面呼叫
  const od = dv.filter(r => r.o != null).map(r => `${r.d.replaceAll('-', '/')} ${dfmt(r.o, 6)} 元`).join('、');
  const unit = od && `${etf ? '分割、合併前的配息已換成目前的單位' : '面額變更前的股利已換成目前的每股'}，原金額：${od}；標「變更前」的前收盤是當時的價格，沒有換算。`;   // 第 130 輪 D1154
  const full = unit + (etf ? ETF_DIV_FULL : '填息日 = 除權息日起（含當天）第一個收盤大於或等於除權息前收盤的交易日，用原始價、不設期限；第 N 個交易日從除權息日當天算第 1 天，無成交日也算。' +
    '純配股（除權）不計算填權；只有現金增資的除權不列入。還沒填息就遇到之後的配股、減資或面額變更時，原始價不能再和除權息前收盤比較，寫「不再比較」。' +
    '上市除權息的官方表只有權值＋息值合計，和除權息預告對得上的用預告的現金股利與配股，其他的現金股利寫「--」（滑過可看合計）；上櫃的配股是每千股無償配股的股數。還差 = 除權息前收盤 − 最新收盤，% 以最新收盤計算。');
  return `${head}<div class="tbl-wrap"><table class="tbl dv-tbl"><thead><tr>${etf ? '<th>除息日</th><th>配息<br>（元）</th><th>除息<br>前收盤</th>'
    : '<th>除權息日</th><th>現金股利<br>（元）</th><th>配股<br>每千股</th><th>除權息<br>前收盤</th>'}<th>填息</th></tr></thead><tbody>` +
    dv.slice().reverse().map((r, i) => `<tr${i < 12 ? '' : ' class="dv-r" style="display:none"'}><td>${r.d.replaceAll('-', '/')}${r.t === '息' ? '' : `<span>${EV_LABEL[r.t]}</span>`}</td><td class="num"${r.o != null ? ` title="換算前的原金額 ${dfmt(r.o, 6)} 元"` : ''}>${cash(r)}</td>` +
      `${etf ? '' : `<td class="num">${stock(r)}</td>`}<td class="num">${pfmt(r.p)}${r.o != null ? '<span>變更前</span>' : ''}</td><td>${fill(r)}</td></tr>`).join('') +
    `</tbody></table></div>${dv.length > 12 ? `<button class="chip" id="dvMore" style="margin-top:8px">顯示全部 ${dv.length} 次</button>` : ''}<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div></section>`;
}

// 第 83 輪 F82-2、F82-9：近 365 天（以資料日計，去年同一天不算，季配才不會算成 5 次）的股利列
// 第 257 輪 A257-1（R1364）：今年除息比去年早時，365 天內會有兩個年度的股利。今年的次數已達去年 → c（現金股利）不含去年、而且和最近一次相隔 200 天以上的（old）；第 258 輪 QA257-1（R1366）：不到 200 天多半是改成一年多次，照算；第 273 輪 A273-1（R1400）：次數還沒達到去年也一樣，去年的和最近一次相隔 345 天以上就是同一季，不重複算；y 仍是 365 天全部
const dvYear = dv => { const t = Date.parse(App.latest.date), Y = App.latest.date.slice(0, 4), y = (dv || []).filter(r => t - Date.parse(r.d) < 365 * 864e5), m = (dv || []).filter(r => r.t !== '權'), k = a => m.filter(r => r.d.slice(0, 4) === String(a)).length, c = y.filter(r => r.t !== '權'), only = k(Y) && k(Y) >= k(Y - 1), gap = r => Date.parse(c.at(-1).d) - Date.parse(r.d), old = c.filter(r => only && r.d < Y && gap(r) >= 200 * 864e5 || r.d.slice(0, 4) < c.at(-1).d.slice(0, 4) && gap(r) >= 345 * 864e5); return { y, c: c.filter(r => !old.includes(r)), old }; };
function dvSumHTML(dv, ev, lc) {
  const { c, old } = dvYear(dv), t = Date.parse(App.latest.date);
  if (!c.length) return '';
  if (c.some(r => r.c == null)) return '<div class="small val-note">近一年有除權息的官方表沒有拆開現金與配股，不計算現金股利合計</div>';
  const chg = (ev || []).some(e => e.t !== '息' && e.k !== 'c' && !e.sp && t - Date.parse(e.d) < 365 * 864e5), sum = c.reduce((a, r) => a + Math.round(r.c * 1e4 + 1e-6) / 1e4, 0);
  return `<div class="small val-note">近一年現金股利合計 <b>${dfmt(sum)}</b> 元（${c.length} 次${c.some(r => r.o != null) ? '，已換成目前的每股' : ''}${old.length ? `，不含去年的 ${old.map(r => r.d.replace(/-/g, '/')).join('、')}` : ''}）${chg ? '；期間有配股或其他股本變動，每股基準不同，不計算比率' : lc > 0 ? `，以收盤計算 ${fmt(sum / lc * 100, 2)}%（${old.length ? '以上' : '近 365 天'}現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利，可能還沒除息）` : ''}</div>`;
}

// 第 158 輪 H158-3（R937～R939）：近一年現金股利高於近 4 季 EPS、也高於最近一次除息前一年的全年 EPS 時加一行；四季不齊、股本變動、EPS 有換算過時不寫
function dvOver(dv, ev, F) {
  const { c } = dvYear(dv), t = Date.parse(App.latest.date);
  if (!c.length || !F || (F.adj || []).some(a => a[1] == null || a[0] > F.q.at(-1)[0] - 100) || c.some(r => r.c == null || r.o != null) || (ev || []).some(e => e.t !== '息' && e.k !== 'c' && t - Date.parse(e.d) < 365 * 864e5)) return '';
  const Y = c.at(-1).d.slice(0, 4) - 1, q = F.q.filter(r => Math.floor(r[0] / 100) === Y && r[1] != null), e = q.reduce((a, r) => a + r[1], 0), s = c.reduce((a, r) => a + r.c, 0);
  return q.length === 4 && F.e4 != null && s - Math.max(e, F.e4) >= 0.01 ? `<div class="small val-note">現金股利合計高於近 4 季 EPS ${fmt(F.e4, 2)} 元，也高於 ${Y} 全年 EPS ${fmt(e, 2)} 元；多出的部分可能來自更早的盈餘或公積</div>` : '';
}

// 第 90 輪 F87-8：歷年股利（Y.y = [年, 現金, 配股每千股（null = 上市有配股）, 次數, 權值＋息值（現金 null 時）]，舊到新；Y.f = 本站除權息資料起日）。
// 從第一個有紀錄的年逐年列到資料日年份（沒有紀錄寫 0 次）；新到舊，預設近 5 年；連續年數從資料日年份往回（今年還沒有就從去年）；不算殖利率（D638）
// 第 125 輪 F124-2：Y.k = [變更日, 倍數, 1 = 推測]、Y.o = [除息日, 原金額（null = 沒有拆開）, 權值＋息值]；有 o 時 Y.y 的金額已換成目前的單位
function dvyHTML(Y, etf) {
  const ly = +App.latest.date.slice(0, 4), fy = +Y.f.slice(0, 4), m = new Map(Y.y.map(r => [r[0], r])), rows = [], k = etf ? '配息' : '現金股利';
  for (let y = Y.y[0][0]; y <= Math.max(ly, Y.y.at(-1)[0]); y++) rows.push(m.get(y) || [y, 0, 0, 0]);   // D648：事件日晚於資料日的年份也列出
  let i = rows.length - (rows.at(-1)[3] ? 1 : 2), n = 0;
  for (; i >= 0 && rows[i][3]; i--) n++;
  let s = 0;                                                             // 第 205 輪 A205-2（R1192）：今年還沒有、去年剛好是第一個沒有的年度
  for (let j = rows.length - 3; !n && j >= 0 && rows[j][3]; j--) s++;
  const run = n <= 1 ? s > 1 ? `${ly - 1} 年沒有${k}，之前 ${ly - 1 - s}～${ly - 2} 每年都有（${s} 年）` : '' : i < 0 && rows[0][0] === fy ? `${fy}${rows.at(-1)[3] ? ' 起' : `～${ly - 1} `}每年都有${k}（${n} 年）` : `連續 ${n} 年有${k}（${rows[i + 1][0]} 起）`, gap = run && !rows.at(-1)[3] ? `，${ly} 年到 ${md(App.latest.date)} 還沒有` : '';   // 用 <= 1：test_iter63 的反證改檔案中第一個「n 小於 2」字面
  const u = etf ? '單位' : '股', org = y => (Y.o || []).filter(o => !y || +o[0].slice(0, 4) === y).map(o => `${o[0].replaceAll('-', '/')} ${o[1] == null ? '權值＋息值 ' : ''}${dfmt(o[1] ?? o[2], 6)} 元`).join('、');
  const tip = r => org(r[0]) ? ` title="換算前的原金額：${org(r[0])}"` : '', card = etf ? '配息與填息' : '股利與填息';
  const us = Y.o && Y.k.map(([d, m, g]) => `${d.replaceAll('-', '/')} ${g ? '推測' : ''}${etf ? (m < 1 ? '合併' : '分割') : '面額變更'}，${m < 1 ? dfmt(1 / m) : 1} ${u}變 ${m < 1 ? 1 : dfmt(m)} ${u}`).join('；') + `；之前的金額已換成目前的${etf ? '單位' : '每股'}`;
  const uf = Y.o && `原金額：${org()}。換算 = 原金額 ÷ 之後每次變更的倍數${etf ? '' : '；配股每千股是比例，不換算'}。上方「${card}」的金額也是目前的${etf ? '單位' : '每股'}，前收盤是當時的價格。${Y.k.some(k => k[2]) ? '「推測」是本站由成交價和官方漲跌算出，沒有官方公告可核對。' : ''}`;
  const cash = r => r[1] == null ? `<span title="上市除權息的官方表只有權值＋息值合計 ${dfmt(r[4], 6)} 元${org(r[0]) ? '（已換算）' : ''}，無法拆分現金與配股${org(r[0]) ? `；換算前的原金額：${org(r[0])}` : ''}">--</span>` : dfmt(r[1]);
  const stk = r => r[2] == null ? '<span title="上市的官方表沒有配股數">有</span>' : r[2] ? fmt(r[2], 2) : '--';
  const short = `依${etf ? '除息日歸年，同一年度的配息可能在不同年除息' : '除權息日歸年，同一年度的股利可能在不同年除權息'}；資料自 ${fy} 年起`;
  const full = `年度依${etf ? '除息日' : '除權息日'}，不是股利所屬年度：例如去年 12 月和今年 1 月的兩次${k}分別算在兩年。${k}是當年每次金額合計；次數是${etf ? '除息' : '除息與除權息'}的次數。` +
    (etf ? '配息來源可能含收益平準金、資本利得，不等於獲利。' : '配股是上櫃每千股無償配股的股數合計；上市的官方表沒有配股數，和除權息預告對得上的用預告的數字；其他的配股只寫「有」，除權息那一年的現金股利寫「--」（滑過可看權值＋息值合計）。只有現金增資的除權不列入。') +
    (etf ? '分割、合併之前的金額換成目前的單位，並列出原金額；上櫃 ETF 的分割沒有資料，無法換算。' : '面額變更之前的金額換成目前的每股，並列出原金額。減資、配股不換算。') +
    `${k}照證交所、櫃買中心公告的每${etf ? '單位' : '股'}金額，每次四捨五入到小數 4 位後相加；官方金額常有零頭（例如 6.000035 元），所以合計可能是 14.9993 這類數字。` +   // 第 97 輪 Q92-1（R483）
    `今年只算到資料日。本站除權息資料自 ${Y.f} 起，已下市或改代號的不收錄。`;
  const tr = rows.slice().reverse().map((r, j) => `<tr class="dvy-r"${j >= 5 ? ' style="display:none"' : ''}><td>${r[0]}${r[0] === ly ? `<span>至 ${md(App.latest.date)}</span>` : ''}</td>` +
    `<td class="num"${tip(r)}>${cash(r)}</td>${etf ? '' : `<td class="num">${stk(r)}</td>`}<td class="num">${r[3]}</td></tr>`).join('');
  return `<section class="sec card"><div class="sec-h"><h2>${etf ? '歷年配息' : '歷年股利'}</h2></div>${run ? `<div class="small val-note">${run}${gap}</div>` : ''}${Y.o ? `<div class="muted small val-note">${noteHTML(us, uf)}</div>` : ''}` +
    `<div class="tbl-wrap"><table class="tbl dv-tbl"><thead><tr><th>${etf ? '除息年度' : '除權息年度'}</th><th>${etf ? '配息' : '現金股利'}<br>（元）</th>${etf ? '' : '<th>配股<br>每千股</th>'}<th>次數</th></tr></thead><tbody>${tr}</tbody></table></div>` +
    `${rows.length > 5 ? `<button class="chip" id="dvyMore" style="margin-top:8px">顯示全部 ${rows.length} 年</button>` : ''}<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div></section>`;
}

// 第 40 輪 F40-3：股利卡「即將除權息」一行（nx 一筆；數字照預告值，不另外四捨五入）
function nxText(n, etf) {
  const p = [n.c > 0 ? `${etf ? '配息' : '現金股利'} ${dfmt(n.c, 8)} 元` : '', n.s > 0 ? `每千股配股 ${dfmt(n.s, 8)} 股` : '',
    n.sr ? `含現金增資，認購價${n.sp == null ? '尚未公告' : ` ${dfmt(n.sp, 2)} 元`}` : '', n.c == null ? '金額待公告' : ''].filter(Boolean);
  return `即將${n.t === '息' ? '除息' : n.t === '權' ? '除權' : '除權息'} ${md(n.d)}：${p.join('、')}（預告，以${etf ? '發行人' : '公司'}公告為準）`;
}
// 第 47 輪 F47-1b：頁頭「即將除息 12/03」標籤（nx 第一筆，連到除權息試算、只帶代號）；沒有 nx 輸出空字串
// 第 152 輪 A148-4（R849）：有公布現金的加「・每股 24.5 元」（ETF 每單位；同時配股、現增的寫「現金每股」），最多 4 位小數，同股利表
const nxTag = (nx, code, etf) => nx && nx.length ? `<a class="pill pill-nx" href="#/tools/dv?c=${code}" title="${esc(nxText(nx[0], etf))}">即將${nxKind(nx[0].t === '權' && nx[0].sr && !nx[0].s ? '增' : nx[0].t)} ${md(nx[0].d)}${nx[0].c > 0 ? `・${nx[0].t === '息' ? '' : '現金'}每${etf ? '單位' : '股'} ${dfmt(nx[0].c)} 元` : ''}</a>` : '';
const ETF_DIV_FULL = '填息日 = 除息日起（含當天）第一個收盤大於或等於除息前收盤的交易日，用原始價、不設期限；第 N 個交易日從除息日當天算第 1 天，無成交日也算。' +
  '除息日、配息與除息前收盤來自證交所、櫃買中心的除息表。上市 ETF 還沒填息就遇到推測的其他價格調整（多為分割）時，寫「不再比較」；上櫃 ETF 無法辨識分割，照常比較。' +
  '還差 = 除息前收盤 − 最新收盤，% 以最新收盤計算。ETF 的配息來源可能含收益平準金、資本利得，不等於獲利。';

// 第 37 輪 F37-2～4：本益比／淨值比河流圖（原始收盤＋5 條倍數線，不塗色）。倍數線 = 當天反推的 EPS（每股淨值）× 近一年官方值的百分位
const BAND_PCT = [10, 25, 50, 75, 90], BAND_STY = [[2, 1], [0, 1], [0, 2], [0, 1], [2, 1]];   // [lineStyle, 線寬]：10／90 虛線、中位數粗線
const BAND_NM = { pe: ['本益比', '近 4 季 EPS'], pb: ['淨值比', '每股淨值'] };
function bandView(data) {                                                              // 選的那個畫不出來、另一個可以 → 改顯示另一個（今天虧損 → 淨值比）
  const B = data.band || {}, f = data.fund || {}, ok = k => !!(B[k] && f[k] != null);
  const v = localStore('bandV', 'pe') === 'pb' ? 'pb' : 'pe', o = v === 'pe' ? 'pb' : 'pe';
  return ok(v) || !ok(o) ? v : o;
}
const BAND_NOTE = (k, n) => (k === 'pe' ? '倍數線 = 當天的近 4 季 EPS × 近一年官方本益比的百分位。EPS 由證交所、櫃買中心公布的本益比反推（原始收盤 ÷ 本益比），官方換用新財報，或除權、減資、面額變更使每股單位改變時，倍數線才會跳動。'
  : '倍數線 = 當天的每股淨值 × 近一年官方淨值比的百分位。每股淨值由證交所、櫃買中心公布的淨值比反推（原始收盤 ÷ 淨值比），通常一季更新一次，除權、減資、面額變更時也會改變。') +
  `第 P 百分位 = 近 ${n} 個有官方值的交易日由小到大排列，第 P% 的位置（最近序位）；這一年有 P% 的天數小於或等於這個倍數。收盤是原始價，和 K 線預設的還原價不同。` +
  '倍數是用這一年的資料算的，舊日期的線也用到之後的資料；股價約有一半時間在中間兩條線之間是計算方式造成的，不代表股價會回到某條線。只有一年資料，不是長期區間，也不能用來回測。' +
  `河流圖只描述股價和${k === 'pe' ? '近 4 季獲利' : '每股淨值'}的關係，不是股價的評價，也不是投資建議${k === 'pe' ? '；獲利大增時股價會落到低倍數線附近，例如景氣循環股在獲利高峰' : ''}。`;
// 第 131 輪 F130-3：vu = {pe|pb: [[起日, 迄日, 天數]]}，股本變動前後官方值和股價不是同一個單位、不列入一年位置與河流圖的日子；第 136 輪 F134-1：有第 4 個值（倍數）= 本站依發行股數換算後列入
const unitTxt = (vu, k) => vu[k].map(([a, b, n, m]) => `${a.slice(0, 4) === b.slice(0, 4) ? md(a) + '～' + md(b) : (a + '～' + b).replaceAll('-', '/')}（${n} 天${m ? `，${m} 倍` : ''}）`).join('、');
const unitHTML = vu => { const g = {}; for (const k in vu) for (const c of [false, true]) { const l = vu[k].filter(x => !!x[3] === c), t = unitTxt({ [k]: l }, k); if (t) g[t] = [...(g[t] || []), BAND_NM[k][0]]; }
  return Object.entries(g).map(([t, n]) => `<div class="muted small val-note">${t}的官方${n.join('、')}和股價不是同一個每股單位${t.includes('倍') ? '，由本站依官方發行股數增加的倍數換算後，列入一年位置與河流圖' : '（股本變動後還沒換算，或提早換算），不列入一年位置與河流圖'}</div>`).join(''); };
function bandHTML(data, capSub) {
  const h = '<section class="sec card"><div class="sec-h"><h2 id="bandT">本益比河流圖（近一年）</h2>';
  if (!data.band) return `${h}</div><div class="muted small">${capSub ? capSub + '；股本變動後 90 天內（官方值還沒換算的到 180 天）不畫河流圖' : data.vu ? '扣除官方值還沒換算的日子後天數不足，或今天的官方值還沒換算，不畫河流圖' : data.bs && data.bs.bv <= 0 ? '每股淨值為負，不畫淨值比河流圖；近一年有官方本益比的天數不足 120 天，也不畫本益比河流圖' : '近一年有官方本益比、淨值比的天數都不足 120 天，不畫河流圖'}</div></section>`;
  return `${h}<span class="sp"></span>${segHTML('bandSeg', [['pe', '本益比'], ['pb', '淨值比']], bandView(data))}</div><div id="bandBox"></div></section>`;
}
function renderBand(data, k) {
  // 第 218 輪 B210-2（R1241，取代 D68）：最高點超過股價最高點 3 倍的倍數線照畫，但不決定縱軸，股價才看得清楚。
  // out = 每條線要不要排除；off = 有一部分真的在圖外的線（圖表上緣另留約 2/7 的空間）
  const bandAxis = (L, C) => {
    const v = a => a.filter(x => x != null), hi = a => Math.max(...v(a)), out = L.map(l => hi(l) > hi(C) * 3);
    const A = v([C, ...L.filter((l, i) => !out[i])].flat()), top = hi(A) + (hi(A) - Math.min(...A)) * 2 / 7;
    return { out, off: L.map((l, i) => out[i] && hi(l) > top ? i : -1).filter(i => i >= 0) };
  };
  disposeKCharts();                                                                    // 河流圖放在 charts，disposeStockCharts 一併釋放
  const B = data.band[k], f = data.fund || {}, P = data.prices, [nm, base] = BAND_NM[k], box = $('#bandBox'), LC = window.LightweightCharts, W = (data.vu || {})[k] || [], UN = W.filter(x => !x[3]), U = UN.length ? UN : null, M = W.filter(x => x[3]);
  $('#bandT').textContent = nm + '河流圖（近一年）';
  if (f[k] == null || !B) {
    box.innerHTML = `<div class="muted small">${f[k] != null ? U ? '扣除官方值還沒換算的日子後天數不足，或今天的官方值還沒換算，不畫河流圖' : `近一年有官方${nm}的天數不足 120 天，或反推值變動過於頻繁，不畫河流圖`
      : k === 'pe' ? '近 4 季 EPS ≤ 0，官方不計算本益比' : '官方沒有提供今天的淨值比'}</div>`;
    return;
  }
  const T = [], C = [], E = [];
  let j = 0;
  P.d.forEach((d, i) => { if (d < B.s[0][0] || d > data.band.d) return;
    while (j + 1 < B.s.length && B.s[j + 1][0] <= d) j++;
    T.push(d); C.push(P.c[i]); E.push(B.s[j][1]); });
  const BL = B.k.map(x => E.map(e => e == null ? null : e * x)), AX = T.length ? bandAxis(BL, C) : { out: [], off: [] };
  const li = P.d.reduce((a, d, i) => d <= f.date && P.c[i] != null ? i : a, -1), close = P.c[li], V = (data.val || {})[k];   // 第 210 輪 B210-1（R1219）：官方值那天（含）以前最後一個收盤，日期、收盤、倍數才對得起來
  const pos = !V ? '' : f[k] <= V[1] ? '（近一年最低）' : f[k] >= V[2] ? '（近一年最高）' : `（近一年第 ${Math.min(V[0], 99)} 百分位）`;   // 和頁首一年位置同一個數字
  const ex = [k === 'pe' ? '本卡的 EPS 由官方本益比反推（收盤 ÷ 本益比），和季報卡的近 4 季 EPS（財報累計相減）算法不同；多數股票差異很小，增資、減資，或有庫藏股、子公司持有母公司股票時，可能差很多。' : '',   // 第 42 輪 F42-6（D109 = A）
    U ? `線斷開 = ${unitTxt({ [k]: U }, k)}官方值和股價不是同一個每股單位` : '',
    M.length ? `${unitTxt({ [k]: M }, k)}的官方${nm}由本站依發行股數換算過` : '',
    B.s.some(x => x[1] == null && !(U || []).some(([a, b]) => x[0] >= a && x[0] <= b)) ? `線斷開 = 當時${k === 'pe' ? '近 4 季 EPS ≤ 0，官方不計算本益比' : '官方沒有淨值比'}` : '',
    data.industry === '金融保險' ? '金融業獲利受利率、匯率影響較大，常搭配淨值比觀察' : '', k === 'pe' && f.pe > 100 ? 'EPS 很小時本益比會很大，倍數線間距很寬' : '',
    AX.off.length ? `圖的高度以股價為主，第 ${AX.off.map(i => BAND_PCT[i]).join('、')} 百分位的線${AX.off.length === 5 ? '都' : ''}有一部分在圖外` : ''];
  const lg = B.k.map((x, i) => `<span class="lg"><i class="${BAND_STY[i][0] ? 'dash' : BAND_STY[i][1] > 1 ? 'mid' : ''}"></i>第 ${BAND_PCT[i]} 百分位 ${fmt(x, 2)} 倍</span>`).reverse().join('');
  const short = '倍數是用近一年的資料算的，不代表股價會回到某條線';                      // 短句用變數：test_iter13 數 noteHTML 字面呼叫
  box.innerHTML = `<div class="kleg" id="bandL"></div><div id="bandC" class="chart-box" style="height:220px"></div>
    <div class="kleg band-lg">${lg}<span class="lg"><i class="cl"></i>收盤（原始價）</span></div>
    <div class="small">${E[E.length - 1] != null && P.d[li] === f.date ? `${md(f.date)} 官方${nm} <b>${fmt(f[k], 2)}</b> 倍${pos}` : `${md(P.d[li] || f.date)} 收盤 ${pfmt(close)} 元${P.d[li] && P.d[li] !== f.date ? `（${md(f.date)} 無成交）` : ''} ≈ ${base} ${fmt(E[E.length - 1] != null ? E[E.length - 1] : close / f[k], 2)} 元 × ${fmt(f[k], 2)} 倍${pos}`}</div>
    ${ex.filter(Boolean).map(t => `<div class="muted small">${t}</div>`).join('')}<div class="muted small" style="margin-top:6px">${noteHTML(short, BAND_NOTE(k, B.n))}</div>`;
  if (!LC && T.length) return libWait('libLC', '#bandC', () => renderBand(data, k));
  if (!LC || !T.length) return;
  const dt = t => typeof t === 'string' ? t : [t.year, t.month, t.day].map(x => String(x).padStart(2, '0')).join('-');
  const c = LC.createChart($('#bandC'), { autoSize: true, handleScroll: false, handleScale: false,
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: css('--text2'), fontSize: 11, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: css('--border') } },
    rightPriceScale: { borderVisible: false, minimumWidth: 76, entireTextOnly: true },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true,
      tickMarkFormatter: (t, type) => { const [y, m, d] = dt(t).split('-').map(Number); return type === 0 ? String(y) : type === 1 ? `${m}月` : `${m}/${d}`; } },
    localization: { locale: 'zh-TW', timeFormatter: t => dt(t).split('-').join('/') } });
  const px = { type: 'custom', minMove: 0.01, formatter: pfmt };
  const add = (vals, color, st, w, o) => c.addLineSeries({ ...(o ? { autoscaleInfoProvider: () => null } : {}), color, lineStyle: st, lineWidth: w, priceFormat: px, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false })
    .setData(vals.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v, ...(vals !== C && vals[i + 1] === null ? { color: 'transparent' } : {}) }));   // 圖表程式庫會把空值前後連起來，空值前那一點到下一點的線要設成透明（QA131-1）
  BL.forEach((l, i) => add(l, css('--blue'), ...BAND_STY[i], AX.out[i]));   // 虧損期間 null：線斷開，不補值
  add(C, css('--text'), 0, 2);
  charts = [c];
  c.timeScale().fitContent();
  const show = i => { $('#bandL').innerHTML = `<span><b>${T[0].slice(0, 4) === T[T.length - 1].slice(0, 4) ? md(T[i]) : T[i].replace(/-/g, '/')}</b></span><span>收 <b>${pfmt(C[i])}</b></span><span>${base} <b>${E[i] == null ? '--' : fmt(E[i], 2) + ' 元'}</b></span>` +
    `<span>${nm}約 <b>${C[i] == null || E[i] == null ? '--' : fmt(C[i] / E[i], 2) + ' 倍'}</b></span>`; };
  c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time !== undefined && i >= 0 && i < T.length ? i : T.length - 1); });
  show(T.length - 1);
}

const STOCK_TABS = [['k', '走勢'], ['chip', '籌碼'], ['fund', '基本面']];
const ETF_TABS = STOCK_TABS.slice(0, 2);       // 第 15 輪 F15-2：ETF 個股頁沒有基本面
// 第 15 輪 F15-2：ETF 個股頁的價格說明。第 124 輪 F124-1（R594）：跟著「還原／原始」切換；sp = 最近一次推測的分割、合併 [日期, 名稱, 前收, 換算後]；ev = 有沒有要換算的事件。短句一定可見，完整說明收合（短句用變數：test_iter13 數 noteHTML 字面呼叫）
// 第 36 輪 F36-4：除息日改用官方除息表（「息」），上櫃也標；「息?」「調?」只留給除息表沒有的推測調整
const ETF_NOTE = (m, adj, sp, ev = true) => { const short = adj ? !ev ? `還原價：這段期間沒有要換算的除息${m === 'TWSE' ? '、分割' : ''}，和原始成交價相同`
  : `還原價：以前的價格已依除息${m === 'TWSE' ? '、分割' : ''}換算成現在的單位，和當時的成交價不同；最新收盤不變${sp ? `。${sp[0].replaceAll('-', '/')} 推測${sp[1]}，前一次收盤 ${pfmt(sp[2])} 換算後是 ${pfmt(sp[3])}` : ''}`
  : `價格未還原除息：配息 ETF 在除息日會向下跳空，不是當天下跌；圖上「息」是官方除息日${m === 'TWSE' ? '，「息?」「調?」是推測的其他價格調整' : ''}；頁首 52 週高低仍用還原價${sp ? `。${sp[0].replaceAll('-', '/')} 推測${sp[1]}，前後的價格單位不同` : ''}`;
  return noteHTML(short, (adj ? '每次除息或推測的價格調整，都把之前的開高低收乘上「參考價 ÷ 前收」，均線、MACD、KD、RSI、週 K、月 K 與頁首 52 週高低都用換算後的價格，算法和「近期表現（含息）」、報酬率比較頁相同；要看當時的成交價請切到「原始」。'
    : '目前是證交所、櫃買中心公布的原始成交價，沒有依除息、分割調整。配息 ETF 除息日的開盤參考價會扣掉配息，K 線會向下跳空；均線、MACD、KD、RSI 也用原始價計算，除息日、分割日前後會失真。') +
  '成交量、融資融券、借券的張數不換算，分割前後不能直接比較。本頁不提供 ETF 的技術面訊號。' +
  '除息日來自證交所、櫃買中心的除息表，標成「息」，十字線列出前收與參考價；除息日的漲跌顯示「不比價」，週、月 K 用參考價 ÷ 前收換算。' +
  '上市 ETF：除息表沒有的價格調整日（「收盤 − 官方漲跌」和前一日收盤不同），本站標成「息?」（官方漲跌 0）或「調?」（漲跌不是 0，多為分割），只是推測，也可能是合併或資料更正。' +
  '上櫃 ETF：除息表以外的價格調整（如分割）本站無法辨識，不標示也不換算。'); };

// 第 25 輪 D25-05：產業鏈、概念股標籤只顯示前 2 個，其餘收在「+N」（點了展開，展開後按「收合」收回）
// 第 27 輪 D27-07：融資融券子圖一次只畫一條線（右側刻度就是這條線）；借券只在有資料時可選
const mgView = G => { const v = localStore('mgv', 'mb'); return v === 'sb' || (v === 'lb' && G?.lb) ? v : 'mb'; };
// 第 42 輪 F42-3：產業、產業鏈、概念股標籤點了跳泡泡圖並展開該族群；名稱不在 groups 時維持原本不可點的 <span>
const GRP_NM = { industry: '類股', concept: '概念股' };
function grpTag(gk, gn, txt, t0 = '', seg, sub) {   // 第 153 輪 A148-5：seg、sub = 產業鏈的區段與子類別（標籤列了兩個以上子類別時只給區段）
  const c = gk === 'chain' ? 'pill chain' : 'pill';
  const g = (App.latest.groups && App.latest.groups[gk] || []).find(g => g.name === gn), m = g?.sub?.[seg], gs = m && (!sub || m[sub]);
  if (!g) return `<span class="${c}"${t0 ? ` title="${t0}"` : ''}>${txt}</span>`;
  return `<a class="${c} grp" href="#/bubble" data-gk="${gk}" data-gn="${esc(gn)}"${gs ? ` data-gf="${esc(subKey(gn, seg, sub))}"` : ''} title="${gs ? `${t0}（點了看「${esc(sub || seg)}」的成分股）` : gk === 'chain' ? `${t0}（點了看泡泡圖「${esc(gn)}」整條產業鏈）` : `看泡泡圖「${esc(gn)}」${GRP_NM[gk]}`}">${txt}</a>`;
}
const tagFold = t => t.slice(0, 2).join('') + (t.length > 2 ? `<span class="tag-rest" hidden>${t.slice(2).join('')}</span><button class="pill more" id="tagMore" data-n="+${t.length - 2}">+${t.length - 2}</button>` : '');

// 第 141 輪 F139-7（R713～R715）：頁首股價下面一行「今天」的大盤與同類股（上市、ETF 用加權指數，上櫃用櫃買指數；類股同泡泡圖清單）。只列數字，不寫原因
function dayHTML(mkt, ind, etf) {
  const L = App.latest, tw = etf || mkt === 'TWSE', X = L.index?.[tw ? 'TAIEX' : 'TPEX'], v = p => `<b class="${cls(p)}">${sgn(p)}%</b>`;
  if (etf && L.etfs?.dates?.[mkt] < L.date) return '';   // 第 212 輪 R1228：ETF 行情較舊時不和當天的大盤並排
  const g = !etf && (L.groups?.industry || []).find(g => g.name === ind), f = g && g.frames.at(-1);
  return `<div class="small num" id="sDay">${dayOf(L.date)}　<span class="nw">${tw ? '加權指數' : '櫃買指數'} ${X?.date === L.date ? v(X.p) : '尚未更新'}</span>` + (!f ? '' :
    `　<span class="nw"><a href="#/bubble" data-gk="industry" data-gn="${esc(ind)}" style="color:var(--blue)" title="本站類股（含上櫃），成分股依市值加權；點了看成分股">${esc(ind)}</a> ${v(g.chg_1d)}${L.flow_date < L.date ? `（${md(L.flow_date)}）` : ''}</span> ` +
    `<span class="nw muted">漲${f[4]} 跌${f[5]}</span>${g.big ? ` <span class="nw muted">${esc(L.stocks[g.big[0]]?.n || g.big[0])}占 ${g.big[1]}%</span>` : ''}`) + '</div>';
}

// 第 42 輪 F42-4：ETF 頁頭的配息、成交額卡（數字同 ETF 列表，來源 latest.json 的 etfs.rows；近一年配息為 0 或沒有時不顯示配息三張）
const etfCards = (E, code) => [...E.dvc ? [['近一年配息', E.dvc.toLocaleString('zh-TW', { maximumFractionDigits: 4 }) + ' 元', '', '每單位，近 365 天合計' + (dvmTxt(E) && `；${dvmTxt(E)}`)],
    ['配息率', E.c > 0 ? fmt(E.dvc / E.c * 100, 2) + '%' : '--', '', E.c > 0 ? '近一年配息 ÷ 今日收盤；股價下跌時會變高' : '今天無成交'],
    ['最近除息', E.dvd ? md(E.dvd) : '--', '', E.dvd ? (E.dvn != null ? E.dvn + ' 天填息' : E.dvx ? '中斷' : '未填息') + (E.dvl ? `；每單位 ${E.dvl.join(' → ')} 元（上次 → 這次）` : '') : '']] : [],
  ['成交額', E.tv == null ? '--' : tvf(E.tv, /[KC]$/.test(code) ? 0 : E.v, 2).replace(/[\d.,]+/, ' $& ').trim(), '', '當日']];
// 第 155 輪 E154-2（R888～R891）：規模。有持股資料的主動 ETF 用投信公布的淨資產（szd = 持股日），其餘用集保單位數估計；sd = 集保資料日
const sizeCard = (E, code, sd, big, NV) => E.szd ? ['淨資產', big(E.sz), '', `${md(E.szd)} 投信公布${NV?.u20 == null ? '' : `<br>單位數 20 日 ${sgn(NV.u20)}%`}`]
  : ['規模（估）', E.sz == null ? '--' : big(E.sz), '', (E.sz != null ? `${md(sd)} 集保單位數 × 收盤，不是投信公布的淨資產${E.su == null ? '' : `<br>單位數 4 週 ${sgn(E.su, 1)}%`}`
    : /[KC]$/.test(code) ? '外幣計價，不估計' : '等下一次集保資料') + '　' + helpA('units')];
const cardsHTML = a => a.map(([l, v, c, sub]) => `<div class="card stat"><div class="l">${l}</div><div class="v num ${v === '0億' ? 'flat' : c || ''}" style="font-size:16px">${v}</div>${sub ? `<div class="s">${sub}</div>` : ''}</div>`).join('');
// 第 28 輪 D28-01：籌碼分頁的圖表區間（只在這次瀏覽記住，不存 localStorage）；第 29 輪 F29-3：預設改 20 個交易日
const CHIP_N = [['20', '20 日'], ['60', '60 日'], ['120', '120 日'], ['all', '全部']];
let chipN = '20';
// 第 29 輪 F29-1：法人圖一次看一種法人的每日買賣超（預設外資；只在這次瀏覽記住）
const CHIP_I = [['f', '外資'], ['t', '投信'], ['dl', '自營'], ['net', '合計']];
let chipI = 'f';

window.renderStock = async function (code, sub) {
  const L = App.latest, s = L.stocks[code] || L.etfs?.rows?.[code] || undefined;
  const E = !L.stocks[code] && (s || (L.gone?.[code]?.e && L.gone[code]));   // 第 15 輪 F15-2：ETF 個股頁（頁首用 etfs.rows，資料 data/etfp/）；第 155 輪 E154-5：沒有最新行情的 ETF（gone 的 e）也是
  let data;
  try { data = await loadStock(code, E ? 'etfp' : 'stocks'); }
  catch (e) {
    if (e.net || s || App.latest.gone?.[code]) throw e;                 // 第 109 輪 F109-3（R520）：連線失敗，或清單有這檔卻讀不到 → route() 顯示原因與重新載入
    let q = code; try { q = decodeURIComponent(code); } catch (e) { }   // 第 186 輪 U186-B3（R1105）：網址打中文時不顯示編碼
    $('#view').innerHTML = `<div class="empty">找不到 ${esc(q)} 的資料。可用上方搜尋框查代號或名稱，或<a href="#/today" style="color:var(--blue)">回今日</a></div>`; return; }
  const P = data.prices, n = P.d.length;
  document.title = `${data.name} ${code}｜台股資金流`;   // 第 27 輪 D27-10
  const last = n - 1;
  // 最新一天沒成交（開高低收為 --）時，改顯示最後成交日的收盤，不算漲跌
  const traded = P.c.map((c, i) => c != null ? i : -1).filter(i => i >= 0);
  const dvLast = (data.dv || []).find(r => r.d === P.d[last]);        // 第 36 輪 F36-4：ETF 最新一天是官方除息日（上櫃官方漲跌為空，收盤 − 前收會含配息）
  const lt = traded.at(-1) ?? last, noTrade = lt !== last, gxLast = (data.gx || []).includes(P.d[last]) || !!(!data.ev && dvLast);   // gxLast：最新一天是價格調整日（官方不比價）；第 156 輪 F156-1：股票的漲跌是和參考價比，照寫
  const pd = noTrade ? null : P.d[traded.at(-2)];                               // QA156-2：前一個成交日之後的事件也算（事件當天沒有成交時，最新一天才第一次和參考價比）
  const evL = data.ev || data.dv || [], exLast = evL.find(e => e.d === P.d[last]) || evL.find(e => pd && e.d > pd && e.d < P.d[last]);   // 當天的除權息、減資、面額變更
  const close = P.c[lt];
  const prevClose = P.c[traded.at(-2)] ?? null;
  // 優先用官方漲跌價差（除權息日「收盤 − 昨收」會失真）
  const gone = !s && P.d[last] < App.latest.date;                               // 第 85 輪 F82-4：最新資料日的行情清單沒有這檔
  const GM = gone && !E && goneMn({ r: [...data.mn?.r || [], ...data.mne ? [data.mne] : []] }, P.d[lt], data.ev) || (App.latest.gone?.[code]?.m?.[2] ? [App.latest.gone[code].m[0], '', App.latest.gone[code].m[1], false] : undefined);                   // 第 170 輪 U169-A2
  const change = noTrade || gxLast || gone ? null : s?.ch ?? (prevClose != null ? close - prevClose : null);
  const pct = noTrade || gxLast || gone ? null : s?.p ?? (change != null && prevClose ? change / prevClose * 100 : null);
  // 第 172 輪 U169-B2（R1023）：前一交易日沒有成交、漲跌又不是和上次成交比（多為上櫃，櫃買用調整過的參考價）→ 昨收寫上次成交收盤，參考價寫在 exTxt
  const refLast = change != null && !exLast && !s?.rel && P.c[last - 1] == null && prevClose != null && pfmt(close - change) !== pfmt(prevClose);
  const prev = noTrade ? close : refLast ? prevClose : exLast ? exLast.p : change != null ? close - change : prevClose;   // 昨收；第 156 輪 F156-1：有事件時寫真正的昨收，參考價寫在 exTxt
  const exTxt = refLast ? `<span class="muted small">前一交易日沒有成交，漲跌是和官方參考價 ${pfmt(close - change)} 比，不是和 ${md(pd)} 收盤 ${pfmt(prevClose)} 比</span>` : !exLast ? '' : `<span class="muted small"${E || change == null ? '' : ` title="官方參考價 ${pfmt(exLast.r)}，依升降單位取到 ${pfmt(close - change)}"`}>${md(exLast.d)} ${evName(exLast)}${dvLast?.c > 0 ? `，每${E ? '單位配息' : '股現金股利'} ${dfmt(dvLast.c)} 元` : ''}${dvLast?.s > 0 ? `，每千股配股 ${dfmt(dvLast.s)} 股` : ''}，${
    change == null ? `昨收 ${pfmt(exLast.p)}，參考價 ${pfmt(exLast.r)}` : pfmt(close - change) === pfmt(exLast.p) ? `參考價 ${pfmt(exLast.p)}，和昨收相同` : `漲跌是和參考價 ${pfmt(close - change)} 比，不是和昨收 ${pfmt(exLast.p)} 比`}</span>`;
  const mode = kMode();
  const adjMode = localStore('kadj', '還原');
  const fund = data.fund || {}, pbNo = data.bs && data.bs.bv <= 0 && fund.pb != null ? '每股淨值為負，不適用' : '';   // 第 240 輪 R1313：官方淨值比用絕對值算，淨值為負時不顯示
  if (pbNo) { fund.pb = null; if (data.band) delete data.band.pb; if (data.band && !data.band.pe) data.band = null; }
  // P16：股本變動事件 90 天內，本益比與殖利率加註
  const cap = data.capchg, capSub = cap ? `${md(cap.d)} ${evName((data.ev || []).find(e => e.d === cap.d) || cap)}，官方值可能尚未調整` : '';
  // P9：本益比、殖利率卡的資料日（與 P16 註記並列）；值為空時說明是官方未提供
  // 第 10 輪 P24：淨值比卡也標資料日（cap = false：股本變動註記照舊只在本益比、殖利率卡）
  const fundSub = (v, cap = true, no) => [v == null ? no || '官方未提供' : '', fund.date ? '資料 ' + md(fund.date) : '', cap ? capSub : ''].filter(Boolean).join('；');
  // 第 9 輪 F9-4（B7）：估值一年位置；股本變動、虧損、無股利、新上市時匯出沒有該欄
  const uw = data.uw ? `官方本益比、淨值比還沒反映 ${md(data.uw)} 的配股` : '';   // 第 145 輪 F145-22：只加說明，不改數字
  const VAL = data.val;
  const valSub = (k, v) => { const x = VAL?.[k]; if (!x || v == null) return '';
    const [p, lo, hi] = x, f = n => fmt(n, 2) + (k === 'dy' ? '%' : '');
    return `一年位置 ${v <= lo ? '最低' : v >= hi ? '最高' : Math.min(p, 99) + '%'}（${f(lo)}～${f(hi)}）${k === 'dy' && v > lo && v < hi ? '<br>越高 = 殖利率相對越高' : ''}`; };   // 第 14 輪 F14-4；第 233 輪 A233-2（R1286）：不是最高時最多寫 99%
  const subs = (...a) => a.filter(Boolean).join('<br>');
  // 第 10 輪 B5：季報（沒有任何季報的股票沒有 fin）；近 4 季 EPS 明顯高於一年前（一年前 ≤ 0 且現在 > 0，或 ≥ 1.5 倍）時加獲利說明一行
  const F = data.fin;
  const peTop = topTxt(data.top, '近 4 季 EPS ');   // 第 142 輪 F142-3
  const peNo = F && F.e4 != null && F.e4 <= 0 ? '近 4 季 EPS ≤ 0，官方不計算' : '';   // 第 192 輪 A192-2（R1127）
  // 第 192 輪 A192-3（R1127）：近 365 天沒有除權息、官方仍有殖利率 → 說明官方用的是哪一種股利（第 257 輪 A257-2：旺季多半是已公告、還沒除息的）
  const dyMk = data.dyk || (!E && fund.dy > 0 && !dvYear(data.dv).y.length ? `${data.co?.l && Date.parse(App.latest.date) - Date.parse(data.co.l) < 365 * 864e5 ? '掛牌後' : '近一年'}沒有除權息；官方用最近一個所屬年度的股利，可能還沒除息` : '');
  const finUp = F && isNum(F.e4) && isNum(F.e4p) && F.e4 > 0 && (F.e4p <= 0 || F.e4 >= F.e4p * 1.5);
  // 第 195 輪 A195-2（R1148）：近 4 季 EPS 減到一年前的三分之二以下（和增加 1.5 倍對稱）
  const finDn = F && isNum(F.e4) && isNum(F.e4p) && F.e4 > 0 && F.e4 * 1.5 <= F.e4p;
  const watching = App.watch.has(code);
  // 第 22 輪 F22-12：這檔的近期新訊號（文字共用 app.js 的 hlTag；舊 app.js 沒有 hlTag 或不認得的種類不列；ETF 沒有 hl）
  const HL = typeof hlTag === 'function' ? (s?.hl || []).filter(e => HL_KINDS[e[0]]) : [];
  const hlOff = e => hlTag(e, s).includes('已中斷');   // QA105-1：手機頁首只露出第一個訊號，已中斷的排後面
  HL.sort((a, b) => hlOff(a) - hlOff(b));
  // 第 25 輪 D25-08：網址有分頁就用網址的；換一檔股票時從「走勢」開始
  const mnGo = sub === 'mn';   // 第 79 輪 F79-3：#/stock/代號/mn = 走勢分頁並捲到重大訊息卡（下面會把網址換回 /k，返回與重新整理不再捲）
  if (mnGo || STOCK_TABS.some(t => t[0] === sub)) localStore('stockTab', null, mnGo ? 'k' : sub); else if (App.stockCode !== code) localStore('stockTab', null, 'k');
  App.stockCode = code;
  const tab0 = pageTab('stockTab', STOCK_TABS), tab = E && tab0 === 'fund' ? 'k' : tab0;   // 分頁：走勢／籌碼／基本面（頁首永遠顯示）；第 15 輪：ETF 沒有基本面
  if (sub && sub !== tab) history.replaceState(history.state, '', `#/stock/${code}/${tab}`);   // 第 28 輪 D28-08：不認得的分頁（ETF 的 fund）補成實際顯示的分頁
  const fd = md(App.latest.flow_date);
  // 第 88 輪 F87-6、F87-7（R437～R440）：新上市（櫃）第幾個交易日 = 日線筆數（第一筆早於上市日、或晚於上市日 15 天以上 → 轉換市場、停止交易後恢復，不算；D623）；
  // 下一交易日漲跌停價 = 今日收盤 ±10% 依升降單位（tools.js tlLimit）
  const nDay = tlNewDay(P.d, data.co?.l, E), ND = App.latest.nd;
  const halt = E || gone ? null : haltMn(data.mn, ND, P.d[lt]);
  const noMg = gone ? '' : ['O', 'X'].filter(x => data.margin?.nt?.includes(x)).map(x => MARGIN_NOTE[x]).join('、');   // 第 271 輪 A271-2（R1392）：頁首標籤
  const limTxt = halt?.[0] === '暫停' ? `<span>${haltTxt(halt, ND)}</span>` : E || gone || !ND || (nDay && nDay < 5) ? '' : noTrade ? `<span>下一交易日 ${md(ND)}：${md(P.d[last])} 沒有成交，不計算漲跌停</span>` : data.nx?.[0]?.d === ND ? `<span class="nw">下一交易日 ${md(ND)} 除權息，參考價另計</span>`
    : (L => `<span title="參考價 = ${md(P.d[last])} 收盤 ${pfmt(close)}；漲跌停 = 參考價 ±10%，依升降單位取到可成交價"><span class="nw">下一交易日 ${md(ND)} 漲停 <b class="up">${tlPx(L[0])}</b></span>　<span class="nw">跌停 <b class="dn">${tlPx(L[1])}</b></span></span>`)(tlLimit(Math.round(close * 100)));
  if (data.nx) data = { ...data, nx: data.nx.filter(n => n.d >= twParts(App.now()).date) };   // 第 156 輪 F156-3（R906）：過了除權息日（台灣日期）就不寫「即將」；上面的下一交易日照資料日
  // 第 15 輪：ETF 的 52 週高低在這裡算（和匯出端 h52 同樣取資料日往前 365 天）；第 124 輪 F124-1（R592、R593）：一律用還原價，事件與係數同比較頁
  const w0 = new Date(Date.parse(P.d[last]) - 365 * 864e5).toISOString().slice(0, 10), inW = (x, i) => x != null && P.d[i] >= w0;
  const eEv = E ? cmpEvents(data) : [], eAf = adjFactors(P.d, eEv), adjW = a => a.flatMap((x, i) => inW(x, i) ? [x * eAf[i]] : []);
  const eHL = E && P.h.some(inW) ? [Math.max(...adjW(P.h)), Math.min(...adjW(P.l))] : [];
  const spE = eEv.filter(e => e.r / e.p < 0.7 || e.r / e.p > 1.4).pop(), eSp = spE && [spE.d, spE.r < spE.p ? '分割' : '合併', spE.p, spE.p * eAf[P.d.indexOf(spE.d) - 1]];
  const spSub = eSp && eSp[0] > w0 ? `<br>${md(eSp[0])} 推測${eSp[1]}` : '';
  const hlFrom = E ? (P.d[0] > w0 ? P.d[0] : null) : s?.hf ?? App.latest.hl_from;          // null → 已滿 52 週
  const hlSub = hlFrom ? '自 ' + hlFrom.replaceAll('-', '/') : '';
  // 第 190 輪 A190-2（R1119）：52 週高、低是哪一天（還原價最先出現的那天）；不是資料日同一年的寫年份
  const hlAf = E ? eAf : adjFactors(P.d, data.ev || []);
  const hlDay = (a, f) => { const v = a.map((x, i) => inW(x, i) ? x * hlAf[i] : null), t = v.filter(x => x != null), i = t.length ? v.indexOf(f(...t)) : -1;
    return i < 0 ? '' : (P.d[i].slice(0, 4) === P.d[last].slice(0, 4) ? md(P.d[i]) : P.d[i].replaceAll('-', '/')) + '，'; };
  const hiD = hlDay(P.h, Math.max), loD = hlDay(P.l, Math.min);
  // B2：融資融券指標卡。margin 不存在 = 尚無融資融券資料（不顯示）；null = 不在信用交易清單
  const MG = data.margin;
  const mgNote = MG?.nt ? [...data.market === 'TWSE' ? MG.nt : MG.nt.replace(/[^OX]/g, '')].map(ch => MARGIN_NOTE[ch]).filter(Boolean).join('、') : '';
  const mgCards = MG === undefined ? [] : MG === null ? [gone ? ['信用交易', '--', 'flat', '沒有最新行情'] : ['信用交易', '無信用交易', 'flat', '不在融資融券清單']]
    : [['融資餘額', fmt(MG.mb) + ' 張', '', subs(`1日 ${sgn(MG.m1, 0)}　5日 ${MG.m5 == null ? '--' : sgn(MG.m5, 0)}`, !E && runTxt(balStreak(data.mg, P.d, 'mb', MG.d), '增', '減'))],
       ['融券餘額', fmt(MG.sb) + ' 張', '', `1日 ${sgn(MG.s1, 0)}`],
       ['券資比', MG.sr == null ? '--' : fmt(MG.sr, 2) + '%', '', ''],
       ['融資使用率', MG.mu == null ? '--' : fmt(MG.mu, 2) + '%', '', mgNote ? '次一營業日' + mgNote + (/停止融/.test(mgNote) ? '　' + helpA('mstop') : '') : '']];   // 第 28 輪 D28-01：資料日寫在組標題
  // 第 11 輪 B14：借券賣出（張；占股本用目前股數）。sbl 不存在 = 該市場最新借券日沒有這檔
  const SL = data.sbl;
  // 第 12 輪 B11：市值、週轉率（目前股數）
  const MT = data.mt, mcTxt = v => v >= 1e4 ? fmt(v / 1e4, 2) + ' 兆' : fmt(v, v >= 100 ? 0 : 1) + ' 億';
  const drT = s => data.name.endsWith('-DR') ? s.replace('目前發行股數', '在台灣掛牌的股數') : s;   // 第 142 輪 F142-2（D1305）
  const mtCards = E ? etfCards(E, code) : [['市值', MT?.mc == null ? '--' : mcTxt(MT.mc), '', MT ? [drT('收盤 × 目前發行股數'), ...(MT.w || []).map(([d, m]) => m ? `已加計 ${md(d)} 除權、還沒上市的新股` : `${md(d)} 除權的新股還沒上市，市值會少算`)].join('；') : '沒有發行股數資料'],
    ['週轉率', MT?.to == null ? '--' : fmt(MT.to, 2) + '%', '', MT ? drT(`${MT.d !== P.d[last] ? md(MT.d) + '，' : ''}成交股數 ÷ 目前發行股數`) : '沒有發行股數資料']];
  if (E && E.dvc && hlFrom) { mtCards[0][3] = `每單位，${hlSub}，未滿一年`; if (E.c > 0) mtCards[1][3] = '未滿一年；' + mtCards[1][3]; }   // 第 84 輪 F82-6
  // 第 94 輪 F92-4（R472、R473）：有持股資料的主動 ETF 在頁首加每單位淨值卡，讀持股頁同一個 etfs/{代號}.json；讀不到、淨值不是正數就不加卡
  const NF = E && App.latest.holdings?.[code] ? await getJSON(`data/etfs/${code}.json`).catch(() => null) : null, NV = NF?.sum;
  if (NV?.nu > 0) mtCards.push(['每單位淨值', fmt(NV.nu, 2) + ' 元', '', !NV.d ? '' : NV.pm == null ? md(NV.d) + ' 淨值'
    : `${md(NV.d)} 收盤 ${fmt(NV.pc, 2)}，${NV.pm > 0 ? '溢價' : NV.pm < 0 ? '折價' : '折溢價'} ${fmt(Math.abs(NV.pm), 2)}%`]);
  if (NV?.p20) mtCards.at(-1)[3] += '<br>' + pm20(NV.p20);           // 第 155 輪 E154-4
  if (NF?.delay && NV?.pm != null) mtCards.at(-1)[3] += '<br>淨值含較晚收盤的海外股價，差距會比較大';   // 第 231 輪 B231-4（R1281）
  if (E && L.etfs?.sd && !gone) mtCards.push(sizeCard(E, code, L.etfs.sd, mcTxt, NV));
  // 頁首關鍵數字列：寬螢幕每個分頁都併進頁首卡，切換分頁時頁首不變（手機只在走勢分頁、放 K 線卡下方）
  const kvCards = [
         [hlFrom ? '區間高' : '52週高', pfmt(E ? eHL[0] : s?.h52), '', gone ? '沒有最新行情' : hiD + (hlFrom ? hlSub + '，還原' : '還原權值') + spSub],   // 第 88 輪 F87-9
         [hlFrom ? '區間低' : '52週低', pfmt(E ? eHL[1] : s?.l52), '', gone ? '沒有最新行情' : loD + (hlFrom ? hlSub + '，還原' : '還原權值') + spSub],
         ...E ? [] : [['本益比', fmt(fund.pe, 2), '', subs(fundSub(fund.pe, true, peNo), peTop, uw)], ['殖利率', fund.dy != null ? fmt(fund.dy, 2) + '%' : '--', '', fundSub(fund.dy) + (fund.dy > 0 && dyMk ? '<br>' + dyMk : '')], ['法人5日', yi(s?.n5), cls(s?.n5), gone ? '沒有最新行情' : '至 ' + fd]], ...mtCards];
  const slCards = !SL ? [] : [['借券賣出餘額', fmt(SL.lb) + ' 張', '', subs(`1日 ${sgn(SL.l1, 0)}　5日 ${SL.l5 == null ? '--' : sgn(SL.l5, 0)}`, !E && runTxt(balStreak(data.mg, P.d, 'lb', SL.d), '增', '減'))],
    ...E ? [] : [['借券占股本', SL.lp == null ? '--' : fmt(SL.lp, 2) + '%', '', SL.lx == null ? '' : `融券的 ${fmt(SL.lx, 1)} 倍`]]];
  // 第 28 輪 D28-01：籌碼分頁分三組，日期寫在組標題一次；每組下方是同主題的時間序列圖（張），區間共用
  // 第 29 輪 F29-4：外資及陸資持股比率（最近有資料的那天；5 日、20 日變化是百分點）
  const FH = data.fh, fj = FH ? FH.map((v, i) => v == null ? -1 : i).filter(i => i >= 0).pop() : undefined;
  // 第 172 輪 U169-B3（R1025）：往前第 k 個市場交易日（含）以前最近一筆；L.dates 只有 20 天，再往前用這檔自己的列。最後一筆不在 L.dates（沒有最新行情）→ 照這檔自己的列
  const mD = [...L.dates, ...P.d.filter(d => d > L.dates.at(-1))], m0 = P.d.filter(d => d < mD[0]).length, mj = mD.indexOf(P.d[fj]);
  const fhd = k => { const i = mj < 0 ? fj - k : mj < k ? m0 + mj - k : P.d.findLastIndex(d => d <= mD[mj - k]);
    if ((data.ev || []).some(e => e.t === '減' && i >= 0 && P.d[i] < e.d && e.d <= P.d[fj])) return '--';   // QA170-1：期間內有減資，停牌日的比率沒有收錄，前後不能直接相減
    return i >= 0 && FH[i] != null ? sgn(FH[fj] - FH[i], 2) : '--'; };
  const inCards = E ? [] : [['法人1日', yi(s?.n1), cls(s?.n1), runTxt(s?.s, '買', '賣')], ['法人5日', yi(s?.n5), cls(s?.n5), `自營 ${yi(s?.d5)}`],
    ['外資5日', yi(s?.f5), cls(s?.f5), runTxt(s?.fs, '買', '賣')], ['投信5日', yi(s?.t5), cls(s?.t5), runTxt(s?.ts, '買', '賣')],
    ...fj == null ? [] : [['外資持股比率', fmt(FH[fj], 2) + '%', '', subs(`<span class="nw">5日 ${fhd(5)}</span>　<span class="nw">20日 ${fhd(20)}</span>（百分點）`, md(P.d[fj]) !== fd ? md(P.d[fj]) : '')]]];
  const chipSec = (h, note, cards, chart, foot = '') => !cards.length ? '' : `<section class="sec card chip-g"><div class="sec-h"><h2>${h}</h2><span class="muted small">${note}</span></div>
      <div class="metrics kv">${cardsHTML(cards)}</div>${chart}${foot}</section>`;
  const chLeg = (t, id, h) => `<div class="ch-label">${t}<span id="${id}L" style="display:contents"></span></div><div id="${id}" class="chart-box" style="height:${h}px"></div>`;
  const tip = matchMedia('(min-width:721px)').matches ? '' : '<span class="muted small">長按圖看當天數字</span>';   // 第 154 輪 D154-4（R879）
  const GK = data.mg?.k ? '，面額變更、減資前依官方換算' : '';
  if (data.sh && data.sh.d.length) shMark(data.sh, E ? (App.latest.sp?.[code] || []).slice(1) : []);
  const SH = data.sh && data.sh.d.length ? data.sh : null, shN = SH ? SH.d.length : 0;   // 第 43 輪 F43-3：集保股權分散（每週）
  // 第 55 輪 F55-5：當沖（股票與 ETF 共用；比例不上漲跌色；長條縱軸固定 0～100%）
  const DT = data.dt, dpc = v => v == null ? '--' : fmt(v, 2) + '%', ra = DT?.ra || [];
  const dtNote = DT ? `${md(DT.d)}，晚上更新；${DT.fin ? '已是官方最終數字' : '參考值，官方 T+2 日更新為最終數字'}` : '';
  const dtCards = !DT ? [] : [['當沖占成交量', dpc(DT.r), '', DT.t == null ? '這天沒有成交' : DT.r == null ? '這天不是當沖標的或官方未揭露' : `當沖 ${fmt(DT.v)} 張／成交 ${fmt(DT.t)} 張`],
    ['近 5 日', dpc(DT.r5), '', DT.n5 < 5 ? `${DT.n5} 日有數字` : '5 日合計相除'], ['近 20 日', dpc(DT.r20), '', DT.n20 < 20 ? `${DT.n20} 日有數字` : '20 日合計相除'],
    ...DT.r == null ? [] : [['買方／賣方金額', `${fmt(DT.b, 2)}／${fmt(DT.s, 2)} 億`, '', '當天當沖成交的金額']]];
  const dtChart = (DT && DT.ns ? '<div class="muted small">這天暫停先賣後買（例如停止過戶前 5 個營業日）</div>' : '') +
    (ra.some(v => v != null) ? chLeg('當沖占成交量（%，縱軸固定 0～100%）', 'dtC', 90) : '') +   // 第 61 輪 F61-2：跟圖表區間，buildChip 畫
    (ra.some((v, i) => v == null && data.prices.d[i] <= DT.d) ? '<div class="muted small">空白 = 不在當沖名單（例如處置期間）、沒有成交或官方未揭露</div>' : '');
  // 第 223 輪 A223-1（R1251）：算法收進「說明」，防誤讀的話留在外面；短句用變數：test_iter13 數 noteHTML 字面呼叫
  const dtS = '比例只描述成交結構，不代表之後的走勢', shS = E ? '大額持有人包含法人、壽險與其他基金；比例的變化只描述持有結構，不代表之後的走勢' : '大戶包含外資、法人、ETF 與公司大股東；比例的變化只描述持股結構，不代表之後的走勢';
  const dtFoot = `<div class="muted small val-note">${noteHTML(dtS, '當沖比率 = 當沖成交股數 ÷ 當日成交股數（本站行情的成交股數，含零股）；近 5 日、近 20 日 = 期間的當沖股數合計 ÷ 成交股數合計，只算有數字的日子。當沖是同一天內買賣相抵的成交，比例只描述成交結構，不代表之後的走勢。官方 T 日、T+1 日的數字是參考值，T+2 日更新為最終數字。不在當沖名單（例如處置期間）的日子沒有數字。')}</div>`;

  // E2-4：主動 ETF 持有（統一、群益、復華投信 12 檔；沒有任何一檔持有、也沒有 act 時不顯示）
  const AC = data.active, A = data.act;
  // F8-1（B16）：投信買超中已收的國內主動 ETF 張數；全部 ETF 都出清的股票沒有 active，但仍顯示這一行
  // 第 159 輪 H159-4（R949）：當天配股、減資或面額變更時，不和投信買賣超相比（第 298 輪 R1443：配股已換算，拿掉原因那半句）
  const actEv = A && (data.ev || []).some(e => e.d === A.d && e.t !== '息' && e.k !== 'c');
  const actLine = !A ? '' : actEv ? `<div class="muted small" style="margin-bottom:8px">${md(A.d)} 這檔股票有配股、減資或面額變更，這天不和投信買賣超比較。</div>` : `<div class="num" style="margin-bottom:4px">${A.d === App.latest.date ? '今日' : md(A.d) + ' '}投信 <span class="${cls(A.t)}">${sgn(A.t, 0)}</span> 張，其中已收主動 ETF <span class="${cls(A.e)}">${sgn(A.e, 0)}</span> 張` +
    (A.p != null ? `（${A.p}%）` : !A.t ? '（投信合計為 0）' : (A.t > 0) !== (A.e > 0) ? '（方向與投信合計相反）'
      : `（超過投信合計：其他投信基金為${A.t > 0 ? '賣超' : '買超'}）`) +
    '</div><div class="muted small" style="margin-bottom:8px">只含統一、群益、復華已收的國內主動 ETF（持股日與法人資料日相同）；跨境 ETF 持股日晚一天，不計入。投信合計含所有投信基金與 ETF。</div>';
  const acHTML = !AC && !A ? '' : `<section class="sec card">
      <div class="sec-h"><h2>主動 ETF 持有</h2><span class="muted small">目前只含統一、群益、復華投信 12 檔主動 ETF</span></div>${actLine}` + (!AC ? '</section>' :
      `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>ETF</th><th>張數</th><th>權重</th><th>1 日</th><th>5 日</th><th>持股日</th></tr></thead><tbody>` +
      AC.map(a => `<tr><td class="nm"><a href="#/etf/${a.e}/${code}"><b>${esc(App.latest.holdings?.[a.e]?.n || a.e)}</b><span>${a.e}</span></a>${a.new ? '<i class="al al-new">新</i>' : a.out ? '<i class="al">清</i>' : ''}</td>
        <td class="num">${fmt(a.l)}</td><td class="num">${fmt(a.w, 2)}%</td>
        <td class="num ${cls(a.d1)}">${a.d1 == null ? '--' : sgn(a.d1, 0)}</td><td class="num ${cls(a.d5)}">${a.d5 == null ? '--' : sgn(a.d5, 0)}</td>
        <td class="num">${md(a.d)}</td></tr>`).join('') +
      '</tbody></table></div><div class="muted small note-dup" style="margin-top:6px">' + noteHTML('張數增減包含申購贖回的影響，不一定代表看好', '標「清」= 前一個或往前第 5 個持股日有持有，最新持股日已經沒有。張數增減包含申購贖回的影響：申購多的日子，經理人會用申購資金增持，不一定代表看好（可對照持股頁的「單位數 1 日」）。權重為占該 ETF 淨資產 %，含股價漲跌影響。') + '<div>配股除權前的張數已換成配股後的，增減不含配股；股票分割、減資與不能確定倍數的配股沒有換算</div>' + '</div></section>');

  const IR = irUp(code);                                      // 第 143 輪 F142-4：近期法說會
  $('#view').innerHTML = `
    <section class="sec card">
      <div class="s-head">
        <div style="flex:1 1 0;min-width:0">
          <div class="s-nm"><span class="s-name">${esc(data.name)}</span><span class="s-code">${code}</span></div>
          <div class="s-px"><span class="s-price num ${cls(change)}${!noTrade && !gxLast && s?.lm ? ' lm' : ''}">${pfmt(close)}</span>
            ${gone ? '<span class="s-chg flat">沒有最新行情</span>' : noTrade ? '<span class="s-chg flat">無成交</span>' : gxLast ? (dvLast ? '<span class="s-chg flat" title="除息日的開盤參考價扣掉配息，收盤減前一日收盤會含配息">不比價（除息日）</span>'
              : '<span class="s-chg flat" title="官方漲跌為 0、收盤和前一日收盤不同：推測是除息等價格調整">不比價（推測價格調整）</span>')
              : `<span class="s-chg num ${cls(change)}">${change > 0 ? '▲' : change < 0 ? '▼' : ''} ${pfmt(Math.abs(change ?? 0))} (${sgn(pct)}%)</span>`}
            ${!noTrade && !gxLast && s?.lm ? `<span class="small ${s.lm > 0 ? 'up' : 'dn'}" style="white-space:nowrap" title="收盤等於本站依參考價推算的${s.lm > 0 ? '漲停價' : '跌停價'}">${s.lm > 0 ? '收在漲停價' : '收在跌停價'}</span>` : ''}
            ${!noTrade && s?.rel ? `<span class="muted small">相對 ${md(s.rel)} 收盤（前一交易日無成交）</span>` : ''}</div>${gone ? '' : '\n          ' + dayHTML(data.market, data.industry, !!E)}
          <div class="tags">
            ${(data.alerts || []).map(a => a.t === 'disposal'
              ? `<span class="pill al-d" title="${esc(`處置期間 ${md(a.s)}～${md(a.e)}（${md(a.a)} 公告）\n原因：${a.r || '--'}\n措施：${a.m || '--'}`)}">${dspTxt(a.s, a.e, s?.dsp?.[1])}</span>`
              : `<span class="pill al-n" title="${esc(`${md(a.a)} 公布注意交易資訊\n${a.r || ''}`)}">注意</span>`).join('')}${nxTag(data.nx, code, E)}
            <span class="pill">${data.market === 'TWSE' ? '上市' : '上櫃'}</span>${E ? '<span class="pill">ETF</span>' : grpTag('industry', data.industry, esc(data.industry))}${halt ? `<a class="pill-nx pill" href="#/stock/${code}/mn">${md(halt[1])} 起${halt[0]}交易</a>` : ''}${noMg ? `<a class="pill" href="#/stock/${code}/chip" title="次一營業日的官方註記">${noMg}</a>` : ''}${data.dt?.ns ? `<a class="pill" href="#/stock/${code}/chip" title="${md(data.dt.d)} 當沖名單註記暫停先賣後買（例如停止過戶前 5 個營業日），當天只能先買後賣的當沖">暫停先賣後買 ${md(data.dt.d)}</a>` : ''}
            ${E && App.latest.holdings?.[code] ? `<a class="pill hold" href="#/etf/${code}">持股 →</a>` : ''}${IR.length ? `<a class="pill-nx pill" href="#/stock/${code}/mn">法說會 ${md(IR[0][0])}</a>` : ''}${data.mn && s?.mnr ? `<a class="pill" href="#/stock/${code}/mn">近 7 天重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）→</a>` : ''}
            ${tagFold([...(data.concepts || []).slice(0, 1).map(c => grpTag('concept', c, esc(c))), ...(data.chains || []).map(([chain, seg, subs]) => grpTag('chain', chain, `${esc(chain)} › ${esc(subs.length ? subs.slice(0, 2).join('、') + (subs.length > 2 ? '…' : '') : seg)}`,
              `${esc(chain)} › ${esc(seg)}${subs.length ? '：' + esc(subs.join('、')) : ''}`, seg, subs.length === 1 ? subs[0] : '')),
            ...(data.concepts || []).slice(1).map(c => grpTag('concept', c, esc(c)))])}
            <span class="muted small">${gone ? `最後成交 ${P.d[lt]}；${md(App.latest.date)} 的行情清單沒有這檔，${GM?.[3] || E ? GONE_OLD : goneWhy(P.d[lt])}，以下是本站留存的資料` : noTrade ? `${P.d[last]} 無成交，顯示 ${P.d[lt]} 收盤` : P.d[last] === App.latest.date ? '' : `${P.d[last]} 收盤`}</span>
            ${GM ? `<span class="small">本站收錄的重大訊息 ${GM[0].replaceAll('-', '/')}：「${esc(GM[2])}」<span class="muted">（官方主旨原文${GM[3] ? '' : '，不代表恢復交易的日期'}）</span></span>` : ''}
            ${data.cm && !gone ? `<span class="small">${md(data.cm[0])} 公告：「${esc(data.cm[1])}」<span class="muted">（官方主旨原文；下單多半要先收足款券，現在是否仍適用請看交易所公告。本站沒有完整名單）</span></span>` : ''}
            ${E && App.latest.holdings && !App.latest.holdings[code] ? `<a class="muted small" href="#/etf/active">本站沒有這檔的持股資料，只收錄 ${Object.keys(App.latest.holdings).length} 檔主動 ETF →</a>` : ''}
            ${exTxt}
          </div>
          ${(data.alerts || []).map(a => `<div class="small al-txt"><div>${esc(a.t === 'disposal' ? `處置 ${md(a.s)}～${md(a.e)}（${md(a.a)} 公告）：${a.m || '--'}。原因：${a.r || '--'}` : `注意（${md(a.a)} 公布）：${a.r || '--'}`)}</div><button class="pill more" type="button" aria-expanded="false" hidden>展開</button></div>`).join('')}
          ${data.alerts?.length ? '<a class="muted small" href="#/help/alert">處置、注意是什麼？</a>' : ''}
          ${HL.length ? `<div class="s-hl"><a class="muted small" href="#/rank/hl">近期新訊號 →</a>${HL.map(e => hlTag(e, s)).join('')}<span class="muted small">只描述發生了什麼，不代表之後的走勢</span>${HL.length > 1 ? `<button class="pill more hl-more" id="hlMore">+${HL.length - 1}</button>` : ''}</div>` : ''}
          <div class="s-ohlc small num muted"><span class="nw">開 <b>${pfmt(P.o[last])}</b></span>　<span class="nw">高 <b class="up">${pfmt(P.h[last])}</b></span>　<span class="nw">低 <b class="dn">${pfmt(P.l[last])}</b></span>　<span class="nw">昨收 <b>${pfmt(prev)}</b></span>　<span class="nw">量 <b>${fmt(P.v[last])}</b> 張</span>${nDay && nDay <= 5 ? `　<span class="nw">上市（櫃）第 ${nDay} 個交易日</span>　<span class="nw">前 5 個交易日沒有漲跌幅限制</span>` : ''}${limTxt ? '　' + limTxt : ''}</div>
          <div class="small num" id="sHold" style="width:0;min-width:100%"></div>
        </div>
        ${gone && !watching ? '' : `<button class="star ${watching ? 'on' : ''}" id="starBtn">${watching ? '★ 已加入自選' : '☆ 加入自選'}</button>`}
        <a class="tl-go" href="#/tools/dt?c=${code}">試算</a>
      </div>
      ${tab !== 'k' && matchMedia('(min-width:721px)').matches ? `<section class="sec metrics kv">${cardsHTML(kvCards)}</section>` : ''}
    </section>

    ${pageTabsHTML('stockTabSeg', E ? ETF_TABS : STOCK_TABS, tab)}
    ${tab === 'chip' ? '' : `<section class="sec metrics${tab === 'k' ? ' kv' : ' m3'}">
      ${cardsHTML(tab === 'k' ? kvCards
        : [['本益比', fmt(fund.pe, 2), '', subs(fundSub(fund.pe, true, peNo), peTop, uw, valSub('pe', fund.pe))], ['股價淨值比', fmt(fund.pb, 2), '', subs(fundSub(fund.pb, !pbNo, pbNo), valSub('pb', fund.pb))],
         ['殖利率', fund.dy != null ? fmt(fund.dy, 2) + '%' : '--', '', subs(fundSub(fund.dy), fund.dy > 0 && dyMk ? dyMk : valSub('dy', fund.dy))]])}
    </section>`}
    ${tab === 'chip' ? `<div class="sec chip-rng" style="flex-wrap:wrap"><span class="muted small">圖表區間</span>${segHTML('chipSeg', CHIP_N, chipN)}${tip}</div>
    ${chipSec('法人買賣超', `${fd}，億，估算（張數 × 收盤）`, inCards, chLeg(E ? '收盤（原始價）' : '收盤（還原）', 'cpC', 64) + `<div class="chip-inv">${segHTML('chipInv', CHIP_I, chipI)}</div>` + chLeg('每日買賣超（張，未還原）', 'ciC', 120) +
      chLeg('<span id="cuCT">區間累計（張）</span>', 'cuC', 72), '<div class="muted small val-note">累計線的高度取決於起算日，看斜率不看高度；最近每天的買賣看上方柱狀圖。</div>' +
      (FH ? chLeg('外資及陸資持股比率（%，以當日發行股數為分母，增資、減資時會跳動）', 'fhC', 90) : ''))}
    ${SH ? chipSec('股權分散', `資料日 ${md(SH.d[shN - 1])}（每週一次，集保結算所）${SH.x ? `；${md(SH.x)} 官方資料異常，不列入` : ''}`, shCards(SH, E), (SH.nt || '') + (shN >= 2 ? chLeg('持股比例（%，每週）', 'shC', 110) +
      chLeg(`${E ? '受益' : '股東'}人數（人，每週）`, 'snC', 90) : `<div class="muted small">自 ${md(SH.d[0])} 起收錄，累積 2 週後顯示走勢。</div>`),
      `<div class="muted small val-note">${noteHTML(shS, SH_NOTE[E ? 1 : 0])}</div>`) : ''}
    ${chipSec('信用交易', MG ? md(MG.d) : '', mgCards, data.mg ? chLeg(`<span>融資餘額（張${GK}<span id="cmG"></span>）</span>`, 'cmC', 110) : '')}
    ${chipSec('借券賣出', SL ? `${md(SL.d)}，晚上 8 點半以後更新` : '', slCards, data.mg?.lb ? chLeg(`<span>借券賣出餘額（張${GK}<span id="clG"></span>）</span>`, 'clC', 110) : '',
      `<div class="muted small val-note">借券賣出包含避險、套利（例如 ETF、權證、可轉債避險），不等於看空，只能當作空方部位的上限。${E ? '' : drT('占股本以目前發行股數計算。')}</div>`)}
    ${DT ? chipSec('當沖', dtNote, dtCards, dtChart, dtFoot) : ''}
    ${acHTML}` : tab === 'fund' ? `${VAL ? `<div class="muted small val-note">${noteHTML('獲利大增時本益比會落到一年低點，位置低不代表股價便宜', `一年位置 = 近 ${App.latest.valuation?.TWSE?.days ?? 242} 個交易日中，官方值小於或等於今天的天數比例（資料 ${md(VAL.d)}）。本益比 = 股價 ÷ 近 4 季 EPS，位置也反映獲利變化：獲利下降時本益比會升高；獲利大增時本益比（淨值比也可能）會落到一年低點，例如景氣循環股在獲利高峰，不代表股價便宜。${F ? '請對照下方季報卡的近 4 季 EPS 與一年前比較。' : ''}${VAL.pe && data.band?.pe?.n < (App.latest.valuation?.TWSE?.days ?? 242) * .95 ? `這檔只有 ${data.band.pe.n} 天有可用的本益比${data.prices.c.filter(x => x != null).length < (App.latest.valuation?.TWSE?.days ?? 242) * .95 ? '（本站收錄的行情不到一年）' : '，近 4 季虧損等沒有官方值的日子不算在內'}。` : ''}${!VAL.pe && data.band?.pb?.n < (App.latest.valuation?.TWSE?.days ?? 242) * .95 ? `這檔的淨值比只有 ${data.band.pb.n} 天可用。` : ''}`)}</div>` : ''}${data.vu ? unitHTML(data.vu) : ''}
    ${finUp ? `<div class="small val-note fin-note">近 4 季 EPS 一年前 ${fmt(F.e4p, 2)} 元 → 現在 ${fmt(F.e4, 2)} 元（${F.e4p <= 0 ? '轉盈' : fmt(F.e4 / F.e4p, 1) + ' 倍'}）；${F.q.at(-1)[1] != null && F.q.at(-1)[1] <= 0 ? `但最新一季（${qName(F.q.at(-1)[0])}）EPS ${fmt(F.q.at(-1)[1], 2)} 元，近 4 季的獲利來自之前幾季。` : '請看下方季報卡的單季 EPS 是否已經轉弱。'}</div>` : ''}
    ${finDn ? `<div class="small val-note fin-note">近 4 季 EPS 一年前 ${fmt(F.e4p, 2)} 元 → 現在 ${fmt(F.e4, 2)} 元（減少 ${fmt((1 - F.e4 / F.e4p) * 100, 0)}%）${VAL?.pe?.[0] >= 50 ? '；EPS 減少時本益比會升高，位置高不代表股價漲' : ''}</div>` : ''}
    ${F?.y4 && y4Src(F.y4[0], F.e4) ? `<div class="small val-note">${y4Src(F.y4[0], F.e4)}</div>` : ''}
    ${data.co ? coHTML(data.co, data.market, data.mn) : ''}
    ${bandHTML(data, capSub)}
    <section class="sec grid ${F ? 'g2' : 'g-one'}">
      <div class="card"><div class="sec-h"><h2>月營收</h2><span class="sp"></span><span id="revSegBox"></span></div><div id="revBox"></div></div>
      ${F ? `<div class="card"><div class="sec-h"><h2>季報</h2><span class="muted small">${qName(F.q.at(-1)[0])}${F.c.fs ? `｜本站收錄 ${md(F.c.fs)}` : ''}｜${FIN_TBL[F.t] || ''}</span></div><div id="finBox"></div></div>` : ''}
    </section>
    ${data.dv ? divHTML(data.dv, data.market, P, false, data.ev) : ''}` : `

    <section class="sec card">
      <div class="sec-h">
        ${segHTML('kSeg', [['日', '日'], ['週', '週'], ['月', '月']], mode)}
        ${segHTML('adjSeg', [['還原', '還原'], ['原始', '原始']], adjMode)}
        <button class="seg" id="latestBtn" style="padding:4px 12px;font-size:12px">回到最新</button>
        <span class="sp"></span><span class="muted small hint">拖曳平移、滾輪縮放</span>${tip}
      </div>
      ${E ? `<div class="muted small val-note" id="etfNote"></div>` : ''}
      <div class="kleg" id="kLegend"></div>
      <div id="kC" class="chart-box" style="height:320px"></div>
      <div class="ch-label">成交量（張，未還原）<span id="vLegend" style="display:contents"></span></div>
      <div id="vC" class="chart-box" style="height:80px"></div>
      ${E ? '' : `<div class="ch-label">三大法人買賣超（張，未還原）<span id="iLegend" style="display:contents"></span></div>
      <div id="iC" class="chart-box" style="height:120px"></div>`}
      ${data.mg ? `<div class="ch-label mg-l">${segHTML('mgSeg', [['mb', '融資'], ['sb', '融券'], ...data.mg.lb ? [['lb', '借券賣出']] : []], mgView(data.mg))}<span id="gUnit"></span><span id="gLegend" style="display:contents"></span></div>
      <div id="gC" class="chart-box" style="height:90px"></div>` : ''}
      <div class="ch-label mg-l">${segHTML('oscSeg', OSC_OPTS, localStore('osc', 'MACD'))}<span id="oscLeg" style="display:contents"></span></div>
      <div id="mC" class="chart-box" style="height:120px"></div>
    </section>

    ${data.pf ? perfHTML(data.pf, data.market, noTrade ? P.d[lt] : null) : ''}
    ${E && data.epf ? perfHTML(data.epf, data.market, noTrade ? P.d[lt] : null, data.code) : ''}
    ${E ? divHTML(data.dv || [], data.market, P, true) : '<section class="sec card"><div class="sec-h"><h2 id="sigTitle">技術面訊號</h2><a class="small" href="#/help/kd" style="color:var(--blue)">名詞說明 →</a></div><div id="sigBox"></div></section>'}`}`;   // 第 36 輪 F36-2

  starShow();                                                                          // 第 115 輪 F114-5：填入 #sHold
  // 第 119 輪 F119-1（R563）：處置、注意的官方文字，超過兩行才有「展開」；寬度改變時重算
  document.querySelectorAll('#view .al-txt').forEach(d => {
    const [t, b] = d.children, fit = () => { if (!d.classList.contains('open')) b.hidden = t.scrollHeight <= t.clientHeight + 1; };
    fit(); new ResizeObserver(fit).observe(t);
    b.addEventListener('click', () => { const on = d.classList.toggle('open'); b.textContent = on ? '收合' : '展開'; b.setAttribute('aria-expanded', on); });
  });
  // 第 117 輪 F114-8（R556）、第 121 輪（R578）：從清單頁進來時，最上面一列「上一檔／下一檔」（順序由 app.js 的 listNow 記下）。用 replace 換頁：返回一次就回到原頁
  const S = App.latest.stocks, { n: wn, c: wl } = App.wOn || { c: [] }, wi = wl.indexOf(code);
  if (wi > -1 && wl[1]) {
    const b = (d, t) => { const c = wl[wi + d]; return `<button class="chip" type="button" data-go="${d}"${c ? ` aria-label="${t}：${esc((S[c] || App.latest.etfs.rows[c]).n)}"` : ' disabled'}>${d < 0 ? '‹ ' + t : t + ' ›'}</button>`; };
    $('#view').insertAdjacentHTML('afterbegin', `<nav class="w-nav" aria-label="${esc(wn)}">${b(-1, '上一檔')}<span class="muted small num">${esc(wn)} ${wi + 1}／${wl.length}</span>${b(1, '下一檔')}</nav>`);
    $('#view .w-nav').addEventListener('click', e => { const d = e.target.closest('button')?.dataset.go, c = wl[wi + Number(d)];
      if (c) { App.wStep = d; location.replace(`#/stock/${c}/${tab0}`); } });
    if (App.wStep) ($(`#view .w-nav [data-go="${App.wStep}"]:enabled`) || $('#view .w-nav :enabled')).focus({ preventScroll: true });   // 換頁後焦點留在同一顆鈕
  }
  const ptab = $('#view .page-tabs'), topH = () => $('.top').offsetHeight;   // 第 30 輪 D30-01
  ptab.classList.add('pt-stick');
  ptab.insertAdjacentHTML('beforeend', `<span class="pt-nm">${esc(data.name)} <b class="num ${cls(change)}">${pfmt(close)}</b>${noTrade || pct == null ? '' : ` <span class="num ${cls(change)}">${sgn(pct)}%</span>`}</span>`);
  if (wl[wi + 1] && wi > -1) {                                             // 第 226 輪 B226-2（R1260）：分頁列固定住時也能換下一檔，停在現在這張卡
    const c = wl[wi + 1];
    ptab.classList.add('has-go');
    ptab.insertAdjacentHTML('beforeend', `<button class="chip pt-go" type="button" aria-label="下一檔：${esc((S[c] || App.latest.etfs.rows[c]).n)}" title="下一檔">›</button>`);
    const go = ptab.lastElementChild;
    go.addEventListener('click', () => { const K = App.wKeep, h = [...document.querySelectorAll('#view .sec-h h2')].filter(x => x.getBoundingClientRect().top < topH() + ptab.offsetHeight + 90).pop();
      App.wCard = [K && Math.abs(window.scrollY - K[1]) < 2 ? K[0] : h ? cardKey(h) : '-', c]; App.wStep = 1; location.replace(`#/stock/${c}/${tab0}`); });
    if (App.wCard?.[1] === code) { ptab.classList.add('stuck'); go.focus({ preventScroll: true }); }
  }
  new IntersectionObserver(([e]) => ptab.classList.toggle('stuck', !e.isIntersecting), { rootMargin: `-${topH()}px 0px 0px 0px` }).observe($('#view .s-head'));
  if (App.ptStuck) { App.ptStuck = false; ptab.style.position = 'static'; const y = ptab.getBoundingClientRect().top + scrollY; ptab.style.position = ''; scrollTo(0, y - topH()); }   // 固定狀態換分頁：新分頁從分頁列下方開始
  const dvh = [...document.querySelectorAll('#view .sec-h h2')].filter(h => h.textContent === (E ? '配息與填息' : '股利與填息'))[0];   // 第 39 輪 F39-3：連結加在 divHTML 外，卡片字面不變
  if (dvh) dvh.insertAdjacentHTML('afterend', `<span class="sp"></span><a class="small dv-go" href="#/tools/dv?c=${code}">試算 →</a>`);
  if (dvh && !E && data.dv) dvh.parentElement.insertAdjacentHTML('afterend', dvSumHTML(data.dv, data.ev, P.c.filter(isNum).at(-1)));   // 第 83 輪 F82-9
  $('#dvMore')?.addEventListener('click', ev => { document.querySelectorAll('#view .dv-r').forEach(tr => tr.removeAttribute('style')); ev.currentTarget.remove(); });   // 第 258 輪 B258-2（R1368）
  if (dvh && data.dvy) { dvh.closest('section').insertAdjacentHTML('afterend', dvyHTML(data.dvy, E)); $('#dvyMore')?.addEventListener('click', e => { document.querySelectorAll('#view .dvy-r').forEach(r => { r.style.display = ''; }); e.currentTarget.remove(); }); }   // 第 90 輪 F87-8
  if (dvh && data.nx) dvh.parentElement.insertAdjacentHTML('afterend', data.nx.map(n => `<div class="small dv-nx">${esc(nxText(n, E))}</div>`).join(''));   // 第 40 輪 F40-3：卡片標題列下一行
  const pfh = [...document.querySelectorAll('#view .sec-h h2')].filter(h => h.textContent === (E ? '近期表現（含息）' : '近期表現'))[0];   // 第 48 輪 F48-4：連結加在 perfHTML 外，卡片字面不變
  if (pfh) pfh.parentElement.insertAdjacentHTML('beforeend', `<span class="sp"></span><a class="small cmp-go" href="#/compare/${code}">比較 →</a>`);
  if (pfh) pfh.closest('section').querySelector('.tbl-wrap').insertAdjacentHTML('afterend', E ? epPrice(data) : pfMed(pfh.closest('section'), data));
  if (pfh) riskLine(pfh.closest('section'), code, data);
  if (dvh && !E && data.dv) dvh.closest('section').querySelector('.val-note')?.insertAdjacentHTML('afterend', dvOver(data.dv, data.ev, F));   // 第 158 輪 H158-3：接在現金股利合計那一行後面
  // 第 105 輪 F104-5（R507）：籌碼、基本面分頁列下方的卡片跳轉列（只列這檔有的卡，照畫面順序；捲到固定的分頁列下方，焦點移到卡片標題）
  const jh = tab === 'k' ? [] : [...document.querySelectorAll('#view .sec-h h2')];
  if (jh.length > 1) {
    ptab.insertAdjacentHTML('afterend', `<nav class="tags" id="cardNav" aria-label="跳到卡片">${jh.map((h, i) => `<button class="chip" type="button" data-i="${i}">${h.id === 'bandT' ? '河流圖' : h.textContent}</button>`).join('')}</nav>`);
    $('#cardNav').addEventListener('click', e => { const h = jh[e.target.closest('button')?.dataset.i]; if (!h) return;
      h.tabIndex = -1; h.focus({ preventScroll: true });
      scrollTo(0, h.closest('.card').getBoundingClientRect().top + scrollY - topH() - ptab.offsetHeight - 8); });
  }
  onSeg('stockTabSeg', v => { App.ptStuck = $('#view .s-head').getBoundingClientRect().bottom <= topH(); localStore('stockTab', null, v); history.replaceState(null, '', `#/stock/${code}/${v}`); window.disposeStockCharts(); window.renderStock(code); });
  $('#hlMore')?.addEventListener('click', e => e.currentTarget.parentElement.classList.add('open'));
  $('#tagMore')?.addEventListener('click', e => { const r = $('#view .tag-rest'), b = e.currentTarget; r.hidden = !r.hidden; b.textContent = r.hidden ? b.dataset.n : '收合'; });
  $('#view .s-head').addEventListener('click', e => { const a = e.target.closest('a[data-gk]');   // 第 42 輪 F42-3：切到該分組、展開該族群，再由連結跳 #/bubble
    if (a) { setGroup(a.dataset.gk); localStore('focus', null, a.dataset.gf || a.dataset.gn); Object.assign(App, { blOpen: a.dataset.gn, blAll: false, blJump: 1 }); } });
  $('#starBtn')?.addEventListener('click', () => starAsk(code, $('#view .s-head'), () => {   // 第 114 輪 F114-2
    const W = [...App.watch], was = App.starWas;
    if (App.watch.delete(code)) App.starWas = { nav: App.nav, W };                       // 第 174 輪 U173-C6（R1037）
    else if (was?.W.includes(code) && was.nav === App.nav) App.watch = new Set(starBack(W, was.W, code));
    else App.watch.add(code);
    saveWatch(); starShow();
  }));
  if (tab === 'fund') { renderRevenue(data.revenue); if (F) renderFin(F); }
  if (tab === 'fund' && F && data.bs) renderBs(data.bs, F);                           // 第 52 輪 F52-5：季報卡加一排 3 格（資產負債表）
  if (tab === 'fund' && F && data.bs && data.bt) renderBt(data.bt, F, data.bs);       // 第 63 輪 F63-3：季報卡近 8 季走勢（ROE、負債比、每股淨值）
  if (tab === 'fund' && F?.y4) renderY4(F.y4);                                        // 第 195 輪 A195-3
  const pn = tab === 'fund' && F ? parNote(F, data.bs, data.ev, data.fund, data.prices) : '';   // 第 219 輪 C218-1
  if (pn) ($('#finBox > .bs') || $('#finBox > .metrics')).insertAdjacentHTML('afterend', `<div class="small val-note">${pn}</div>`);
  if (tab === 'fund' && F && F.adj) renderAdj(F, data.bs, pn);                            // 第 83 輪 F82-1
  if (tab === 'fund' && F) renderCut(F, data.bs, data.bt, data.ev);                   // 第 158 輪 H158-2
  if (tab === 'fund' && F) renderGap(F, data.revenue);                                // 第 145 輪 F145-26
  if (tab === 'fund' && F) renderBase(F, data.revenue);                               // 第 208 輪
  if (tab === 'fund' && F) renderMargin(F);                                           // 第 112 輪 F109-6：EPS 柱圖可切換毛利率、營益率、稅後淨利率
  if (tab === 'fund' && data.band) { renderBand(data, bandView(data));                // 第 37 輪 F37-3：本益比／淨值比切換
    onSeg('bandSeg', v => { localStore('bandV', null, v); document.querySelectorAll('#bandSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); renderBand(data, v); }); }
  if (tab === 'chip') data.pub = App.latest.status?.datasets?.find(x => x.k === 'insti.' + data.market)?.d;   // 第 136 輪 F134-2：官方法人資料公布到哪一天
  if (tab === 'chip') onSeg('chipSeg', v => { chipN = v; document.querySelectorAll('#chipSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); buildChip(data, E); });
  if (tab === 'chip' && $('#chipInv')) onSeg('chipInv', v => { chipI = v; document.querySelectorAll('#chipInv button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); buildChip(data, E); });
  if (tab === 'chip') buildChip(data, E);
  if (tab !== 'k') return;
  if (!E && data.mn) { $('#view').insertAdjacentHTML('beforeend', mnCard(data.mn, code)); $('#mnMore')?.addEventListener('click', mnShowAll); }   // 第 53 輪 F53-5：走勢分頁最下方
  if (mnGo) requestAnimationFrame(() => $('#view .card.mn')?.scrollIntoView());   // 第 79 輪 F79-3：route() 捲到頂端之後
  if (IR.length) $('#view .card.mn .sec-h')?.insertAdjacentHTML('afterend', `<div class="small" style="margin-bottom:6px">法說會、業績說明會：${IR.map(x => `<b>${md(x[0])}</b>（${md(x[1])} 公告）`).join('、')}<div class="muted">日期照公司公告，跨多日的只列第一天；本站的公告收到 ${md(App.latest.mn.d)} 為止，之後新增、取消或改期請看原始公告</div></div>`);   // 第 143 輪 F142-4
  // 第 25 輪 D25-05：關鍵數字列在寬螢幕併進頁首卡、手機放到 K 線卡下方，主圖進第一屏
  if (matchMedia('(min-width:721px)').matches) $('#view .s-head').after($('#view .metrics.kv')); else $('#vC').after($('#view .metrics.kv'));   // 第 27 輪 D27-06：手機放在主圖下方；第 28 輪 D28-05：改到成交量之後，K 線和成交量相鄰、十字線不斷開
  $('#adjSeg').title = E ? '還原：依官方除息與推測的分割、合併調整歷史價格，最新收盤不變。頁首 52 週高低一律用還原價' : '還原：依除權息、減資、面額變更調整歷史價格（現金增資除權也依官方參考價調整），最新收盤不變。均線訊號與 52 週高低一律以還原價格計算';
  // 日／週／月與還原／原始切換都重畫；技術面訊號一律用還原價（P13）
  const draw = keep => {   // 第 154 輪 D154-8（R885）：keep = 保留目前看到的區間（換指標、還原／原始、融資／融券時）；換日／週／月照舊回到最新
    const rg = keep && charts[0]?.timeScale().getVisibleLogicalRange();
    const m = kMode(), adj = localStore('kadj', '還原') === '還原';   // 第 124 輪 F124-1（R590）：ETF 也可切換，沒有技術面訊號
    if (E) $('#etfNote').innerHTML = ETF_NOTE(E.m, adj, eSp, eEv.length > 0);
    document.querySelectorAll('#adjSeg button').forEach(b => b.classList.toggle('on', (b.dataset.v === '還原') === adj));   // QA124-1：鈕和畫面一致（別的分頁改過、存的值不認得）
    buildCharts(aggregate(data, m, adj), m, data.mg, adj, localStore('osc', 'MACD'), E);   // 第 18 輪 F18-1：子圖 MACD／KD／RSI
    if (rg) charts.forEach(c => c.timeScale().setVisibleLogicalRange(rg));   // QA154-2：滑鼠停在子圖上時各圖也對齊
    if (!E) renderSignals(aggregate(data, m, true), m, gone && P.d[lt]);
  };
  onSeg('kSeg', m => { localStore('kmode', null, m); document.querySelectorAll('#kSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === m)); draw(); });
  if (data.mg) onSeg('mgSeg', v => { localStore('mgv', null, v); document.querySelectorAll('#mgSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); draw(true); });
  onSeg('oscSeg', v => { localStore('osc', null, v); document.querySelectorAll('#oscSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); draw(true); });
  onSeg('adjSeg', v => { localStore('kadj', null, v); draw(true); });
  $('#latestBtn').addEventListener('click', () => { syncLeader = charts[0]; charts[0]?.timeScale().scrollToRealTime(); });
  CHART_IDS.filter(id => $('#' + id)).forEach((id, idx) => ['mouseenter', 'pointerdown', 'touchstart', 'wheel'].forEach(t =>
    $('#' + id).addEventListener(t, () => { syncLeader = charts[idx]; }, { passive: true })));

  draw();
};

// 每天的還原係數 = 該日之後所有事件（參考價 ÷ 前收）的乘積；事件生效日與之後為 1（向後還原，最新收盤不變）
function adjFactors(dates, ev) {
  const af = new Array(dates.length).fill(1);
  let k = 1, j = ev.length - 1;
  for (let i = dates.length - 1; i >= 0; i--) {
    while (j >= 0 && ev[j].d > dates[i]) { k *= ev[j].r / ev[j].p; j--; }
    af[i] = k;
  }
  return af;
}
const EV_LABEL = { '息': '除息', '權': '除權', '權息': '除權息', '減': '減資', '面': '面額變更', '調': '股本變動' };
// 第 19 輪 F19-1：「權」「權息」依匯出的 k 細分（s 沒有現增、c 只有現增、sc 股利＋現增）；沒有 k 照舊
const evName = e => e.t === '權' && e.k ? `除權（${{ s: '配股', c: '現金增資', sc: '配股＋現金增資' }[e.k]}）`
  : e.t === '權息' && /c/.test(e.k || '') ? '除權息（含現金增資）' : EV_LABEL[e.t];
const evMark = e => e.t === '權' && e.k === 'c' ? '現增' : e.t;
const CASH_INC_TIP = '現金增資除權：股東可依持股比例出錢認購新股（不是無償配股），參考價依認購價計算';

// ─── 日線 → 週線 / 月線（法人買賣超加總）；adj = 是否用還原價 ─────
function aggregate(data, mode, adj) {
  const P = data.prices, I = data.insti, G = data.mg;
  const ev = data.ev || (data.dv || []).map(r => ({ d: r.d, t: r.t, p: r.p, r: r.r }));   // 第 36 輪 F36-4：ETF 沒有 ev，官方除息（dv）當成「息」事件
  const af = adj ? adjFactors(P.d, data.ev ? ev : cmpEvents(data)) : P.d.map(() => 1);   // 第 124 輪 F124-1（R591）：ETF 用比較頁的事件（官方除息＋推測的價格調整）
  // F8-3：融資融券餘額；還原時乘上該日之後所有官方換算的 k（面額變更、減資），原始為官方原值
  const gk = d => adj ? uk(d) : 1;
  const sc = (a, i) => a?.[i] == null ? null : Math.round(a[i] * gk(P.d[i]));
  const mgAt = i => ({ mb: sc(G?.mb, i), sb: sc(G?.sb, i), lb: sc(G?.lb, i) });   // 第 11 輪：借券（lb）同樣依官方換算
  // 第 184 輪 U184-A2（R1095）：成交量、法人張數換算成現在張數的倍數。減資用官方發行股數對出的倍數（data.ck；面額變更用股價的倍數，R1249），其他用融資的官方換算（換股後不足 1 張的不再計入融資，減資時會偏小）
  // 第 193 輪 B193-1（R1139）：配股約 10% 以上也換算，1 股變（前收 − 現金股利）÷ 參考價 股；上市除權息沒有拆開現金、或含現金增資的算不出來，只說明（uq，均量照算）
  const sdCash = e => e.t === '權' ? 0 : (data.dv || []).find(r => r.d === e.d)?.c, big = data.ev ? ev.filter(e => /權/.test(e.t) && /s/.test(e.k || '') && e.r > 0) : [];
  const SD = big.filter(e => e.k === 's' && sdCash(e) != null).map(e => ({ d: e.d, k: (e.p - sdCash(e)) / e.r, t: '權' })).filter(x => x.k >= 1.095), uq = new Set(big.filter(e => (e.k !== 's' || sdCash(e) == null) && e.r / e.p < 0.91).map(e => e.d));
  const CK = data.ck || [], lots = () => [...CK.map(([d, k, g, f]) => ({ d, k, t: f ? '面' : '減', g })), ...(G?.k || []).filter(x => !CK.some(([d]) => d <= x.d && !ev.some(o => o.d > d && o.d <= x.d))), ...SD].sort((a, b) => a.d < b.d ? -1 : 1);
  // 第 154 輪 D154-1（R871、R872）：u = 這一天的張數換算成現在的張數要乘的倍數（官方換算 k，和融資、借券同一份）；ub = 這一天起張數單位改變、官方沒有倍數（減資、面額變更、股本變動，ETF 推測的分割）
  const uk = d => (G?.k || []).reduce((a, x) => x.d > d ? a * x.k : a, 1), LK = lots(), vk = d => LK.reduce((a, x) => x.d > d ? a * x.k : a, 1), noK = d => { const e = evAt[d];
    return e && '減面調'.includes(e.t) ? !LK.some(x => x.d >= d && !ev.some(o => o.d > d && o.d <= x.d)) && EV_LABEL[e.t] : sp[d]; };
  const evAt = Object.fromEntries(ev.map(e => [e.d, e])), gx = new Set(data.gx || []),   // 第 15 輪：ETF 推測的價格調整日
    sp = Object.fromEntries(gx.size ? cmpEvents(data).filter(e => gx.has(e.d) && (e.r / e.p < 0.7 || e.r / e.p > 1.4)).map(e => [e.d, e.r < e.p ? '分割' : '合併']) : []);   // 第 145 輪 F145-21：和頁首同一個判斷
  // 無成交的日子（開高低收為 --）以前一個收盤價畫一字線，時間軸保持連續；上市前的空值略過
  const rows = [];
  let prevC = null, lastD = null, lastP = null;
  P.d.forEach((d, i) => {
    const has = I?.f[i] != null;                     // ETF 沒有法人資料
    const inst = { f: has ? I.f[i] : null, t: has ? I.t[i] ?? 0 : null, dl: has ? I.dl[i] ?? 0 : null };
    inst.net = has ? I.n?.[i] ?? inst.f + inst.t + inst.dl : null;      // 第 24 輪 F24-8：官方合計；舊 JSON 沒有 n 時三者相加
    Object.assign(inst, { u: vk(d), ub: noK(d), uq: uq.has(d) && '配股' });
    const e = evAt[d] ? [evAt[d]] : [];
    if (P.c[i] != null && P.o[i] != null) {
      const k = af[i], ch = (!data.ev && e.length ? P.ch?.[i] || null : P.ch?.[i]) ?? null;   // 第 156 輪（R903）：ETF 除息日官方記 0 是不比價
      // P14：上市前一個資料列無成交、中間沒有事件 → 漲跌相對最後成交日
      // 第 172 輪（R1024）：漲跌不是和最後成交日比（多為上櫃）→ rp = 官方參考價
      const gap = i && P.c[i - 1] == null && lastD && ch != null && !gx.has(d) && !ev.some(x => x.d > lastD && x.d <= d), same = gap && Math.abs(P.c[i] - ch - lastP) < 0.005;
      const rel = gap && same && data.market === 'TWSE' ? lastD : null, rp = gap && !same ? (P.c[i] - ch) * k : null;
      rows.push({ d, o: P.o[i] * k, h: P.h[i] * k, l: P.l[i] * k, c: P.c[i] * k, v: P.v[i], rc: k === 1 ? null : P.c[i],   // 第 247 輪 A247-2（R1341）：換算前的當天收盤
        ch: ch == null ? null : ch * k,                                         // 還原後的漲跌（元）
        pc: ch == null || P.c[i] === ch ? null : ch / (P.c[i] - ch) * 100,       // 漲跌幅以原始價計算（不受係數影響）
        rel, rp, ev: e, gx: gx.has(d) && !e.length ? (ch == null ? '息?' : '調?') : '', ...sp[d] && !e.length && { gx: '調?', gn: sp[d] }, ...inst, ...mgAt(i), nt: false });   // 第 36 輪：官方除息日不標推測
      prevC = P.c[i] * k; lastD = d; lastP = P.c[i];
    } else if (prevC != null) {
      rows.push({ d, o: prevC, h: prevC, l: prevC, c: prevC, v: P.v[i] ?? 0, ch: null, pc: null, rel: null, ev: e, ...inst, ...mgAt(i), nt: true });
    }
  });
  if (mode === '日') { rows.lk = LK; return rows; }
  const out = new Map();
  for (const r of rows) {
    let key = r.d.slice(0, 7) + '-01';
    if (mode === '週') {
      const dt = new Date(r.d + 'T00:00:00Z');
      dt.setUTCDate(dt.getUTCDate() - ((dt.getUTCDay() + 6) % 7));   // 該週星期一
      key = dt.toISOString().slice(0, 10);
    }
    const g = out.get(key);
    if (!g) out.set(key, { ...r, d: key, d0: r.d, ev: [...r.ev] });
    else {
      const q = g.u / r.u; g.u = r.u;   // R873：週、月中間有官方換算時，之前幾天的張數先換成之後的單位再相加（沒有換算時 q = 1）
      // 第 186 輪 A186-1（R1102）：沒有成交的日子（一字線 = 前一個收盤）不算進開高低；整週、整月都沒有成交照舊畫一字線
      if (g.nt && !r.nt) { g.o = r.o; g.h = r.h; g.l = r.l; } else if (!r.nt) { g.h = Math.max(g.h, r.h); g.l = Math.min(g.l, r.l); }
      g.c = r.c; g.v = g.v * q + r.v; g.ev = g.ev.concat(r.ev);
      g.nt = g.nt && r.nt;   // 整週/整月都沒成交才算一字線
      g.gx = g.gx || r.gx; g.gn = g.gn || r.gn;
      for (const k of ['f', 't', 'dl', 'net']) if (g[k] != null || r[k] != null) g[k] = (g[k] ?? 0) * q + (r[k] ?? 0);
      for (const k of ['mb', 'sb', 'lb']) if (r[k] != null) g[k] = r[k];   // 融資融券、借券：期間最後一個有值的餘額
    }
  }
  return [...out.values()];
}

// 第 19 輪 F19-2（Q19-3）：K 棒的 [漲跌, 漲跌幅 %, 係數]。日線用匯出值；原始價的週／月線含推測調整（gx）不比價；
// 原始價的週／月線含官方事件時，前一根收盤先乘上每筆（參考價 ÷ 前收）再相減，漲跌幅與還原價相同
function barChange(raw, i, mode, adj) {
  if (mode === '日') return [raw[i].ch, raw[i].pc, 1];
  if (raw[i].gx && !adj) return [null, null, 1];
  if (!i) return [null, null, 1];   // 第 154 輪 D154-2（R874）：第一根沒有前一根可以比
  const f = adj ? 1 : raw[i].ev.reduce((a, e) => a * e.r / e.p, 1), base = raw[i - 1].c * f;
  return [raw[i].c - base, (raw[i].c - base) / base * 100, f];
}

function calcMA(arr, p) {
  return arr.map((_, i) => i < p - 1 ? null : arr.slice(i - p + 1, i + 1).reduce((a, b) => a + b, 0) / p);
}
function calcMACD(closes) {
  const ema = (a, p) => { const k = 2 / (p + 1); let e = a[0]; return a.map((v, i) => i ? (e = v * k + e * (1 - k)) : e); };
  const ef = ema(closes, 12), es = ema(closes, 26);
  const dif = ef.map((v, i) => v - es[i]), dea = ema(dif, 9);
  return { dif, dea, hist: dif.map((v, i) => v - dea[i]) };
}

// 第 18 輪 F18-1：KD(9,3,3)、RSI(14)。和 twstock/export.py 的 calc_kd、calc_rsi 同一套公式（改一邊要改另一邊）
const OSC_OPTS = [['MACD', 'MACD'], ['KD', 'KD'], ['RSI', 'RSI']];
function calcKD(H, L, C, n = 9) {
  let K = 50, D = 50;
  const k = [], d = [];
  C.forEach((c, i) => {
    if (i < n - 1) { k.push(null); d.push(null); return; }
    const hh = Math.max(...H.slice(i - n + 1, i + 1)), ll = Math.min(...L.slice(i - n + 1, i + 1));
    const rsv = hh === ll ? 50 : (c - ll) / (hh - ll) * 100;
    K = K * 2 / 3 + rsv / 3; D = D * 2 / 3 + K / 3;
    k.push(K); d.push(D);
  });
  return { k, d };
}
function calcRSI(C, n = 14) {
  const out = C.map(() => null);
  let up = 0, dn = 0;
  for (let i = 1; i < C.length; i++) {
    const u = Math.max(C[i] - C[i - 1], 0), d = Math.max(C[i - 1] - C[i], 0);
    if (i <= n) { up += u / n; dn += d / n; } else { up = (up * (n - 1) + u) / n; dn = (dn * (n - 1) + d) / n; }
    if (i >= n) out[i] = up === 0 && dn === 0 ? 50 : dn === 0 ? 100 : 100 - 100 / (1 + up / dn);
  }
  return out;
}

// 第 33 輪 F33-1：週／月 K 事件標籤的位置（純函式）。items：[{x: K 棒中心, top: 標籤底邊的上限, w: 標籤寬}]，W：繪圖區寬（不含右側刻度）
// bars：[{l, r, y}] 每根 K 棒的左右範圍與最高價位置；標籤底邊也要在「標籤寬度範圍內每根 K 棒的最高點」之上（QA D33-QA-1）
// 水平置中、靠邊往內收；和已放好的標籤重疊時往上一層，還重疊就不顯示（只留箭頭，游標停在 K 棒上時資訊列有說明）；K 棒不在可見範圍回傳 null
function evLabelPos(items, W, bars = [], h = 18) {
  const done = [];
  return items.map(({ x, top, w }) => {
    if (x == null || top == null || x < 0 || x > W) return null;
    const left = Math.max(2, Math.min(x - w / 2, W - w - 2));
    const hits = t => done.filter(p => left < p.left + p.w + 4 && p.left < left + w + 4 && t < p.t + h + 2 && p.t < t + h + 2);
    const under = bars.filter(b => b.l < left + w && b.r > left).map(b => b.y - 2);
    let t = Math.max(Math.min(top, ...under) - h, 0);   // 碰到圖的上緣就貼齊上緣
    const near = hits(t);
    if (near.length) t = Math.min(...near.map(p => p.t)) - h - 2;   // 放到相撞標籤的上方一層
    if (t < 0 || hits(t).length) return null;
    done.push({ left, w, t });
    return { left: Math.round(left), top: Math.round(t) };
  });
}

// 第 154 輪 D154-6（R880）：張數的刻度，1 萬以上寫「10萬」「2.5萬」；完整張數看圖例
const LOTS = { type: 'custom', minMove: 1, formatter: v => Math.abs(v) >= 1e4 ? pfmt(v / 1e4) + '萬' : fmt(v) };
function buildCharts(raw, mode, G, adj, osc = 'MACD', E = null) {
  disposeKCharts();
  $('#kC .ev-lbls')?.remove();   // 第 33 輪 F33-1：上一次的週／月 K 事件標籤
  if (raw.length && !window.LightweightCharts) return libWait('libLC', '#kC', () => buildCharts(raw, mode, G, adj, osc, E));
  if (!raw.length || !window.LightweightCharts) return;
  const LC = window.LightweightCharts;
  const UP = css('--up'), DN = css('--dn'), FLAT = css('--flat'), text2 = css('--text2'), grid = css('--border');
  const T = raw.map(r => r.d), O = raw.map(r => r.o), H = raw.map(r => r.h), L = raw.map(r => r.l), C = raw.map(r => r.c), V = raw.map(r => r.v);
  const N = raw.map(r => r.net), NT = raw.map(r => r.nt);
  const ma5 = calcMA(C, 5), ma20 = calcMA(C, 20), ma60 = calcMA(C, 60);
  const { dif, dea, hist } = calcMACD(C);

  const pad = x => String(x).padStart(2, '0');
  const ymd = t => typeof t === 'string' ? t.split('-').map(Number) : [t.year, t.month, t.day];
  const tickFmt = (t, type) => {
    const [y, m, d] = ymd(t);
    if (type === 0) return String(y);
    if (mode === '月') return `${y}/${pad(m)}`;
    return type === 1 ? `${m}月` : `${m}/${d}`;
  };
  const priceFmt = { type: 'custom', minMove: 0.01, formatter: pfmt };
  const mk = (id, timeVisible, logo = false) => LC.createChart($('#' + id), {
    autoSize: true, handleScroll: { vertTouchDrag: false },   // 第 201 輪 A201-1（R1176）：手指上下滑時捲動頁面，左右滑照舊平移
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: text2, fontSize: 11, attributionLogo: logo },
    grid: { vertLines: { color: grid }, horzLines: { color: grid } },
    crosshair: { mode: LC.CrosshairMode.Normal },
    rightPriceScale: { borderVisible: false, minimumWidth: 76, entireTextOnly: true },   // 各圖刻度同寬，K 棒才會上下對齊；第 28 輪 D28-06：刻度文字放不下就不畫（不會只露半截）
    timeScale: { borderVisible: false, visible: timeVisible, fixLeftEdge: true, rightOffset: 3, tickMarkFormatter: tickFmt },
    localization: { locale: 'zh-TW', timeFormatter: t => ymd(t).map(pad).join('/') },
  });
  const line = (chart, vals, color, fmt = priceFmt, opt) => {
    const s = chart.addLineSeries({ color, lineWidth: 1, priceFormat: fmt, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, ...opt });
    // 沒有值的位置放空白點，維持各圖每根 K 棒索引一致
    s.setData(vals.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v }));
    return s;
  };

  const kc = mk('kC', false, true);   // 圖表庫授權要求的 TradingView 標示，主圖保留一個
  const kSer = kc.addCandlestickSeries({ upColor: UP, downColor: DN, borderUpColor: UP, borderDownColor: DN, wickUpColor: UP, wickDownColor: DN, priceFormat: priceFmt,
    lastValueVisible: false, priceLineVisible: false });
  // 第 27 輪 D27-06：最新價標籤依漲跌（日線 = 收盤對昨收，和頁首同色；週／月線 = 對上一根）上色，不依 K 棒（收盤對開盤）
  const [lastCh] = barChange(raw, raw.length - 1, mode, adj);
  kSer.createPriceLine({ price: C[C.length - 1], color: NT[NT.length - 1] || !lastCh ? FLAT : lastCh > 0 ? UP : DN, lineWidth: 1, lineStyle: 2, axisLabelVisible: true, axisLabelTextColor: css('--on-fill'), title: '' });
  // 無成交的一字線用灰色；收盤 = 開盤（十字、T 字、跌停一字）依漲跌上色（日線 = 對昨收，週／月線 = 對上一根），平盤灰色
  const eqC = i => { const [d] = barChange(raw, i, mode, adj); return !d ? FLAT : d > 0 ? UP : DN; };
  kSer.setData(raw.map((r, i) => ({ time: T[i], open: O[i], high: H[i], low: L[i], close: C[i],
    ...(NT[i] ? { color: FLAT, borderColor: FLAT, wickColor: FLAT } : C[i] === O[i] ? (c => ({ color: c, borderColor: c, wickColor: c }))(eqC(i)) : {}) })));
  // 除權息、減資、面額變更標記（還原／原始都顯示）；週／月線同一根有多筆時合併文字，第 19 輪 F19-2：週／月線寫事件日「M/D 類型」
  const mdn = d => `${+d.slice(5, 7)}/${+d.slice(8, 10)}`;
  const mkPos = mode === '日' ? { position: 'belowBar', shape: 'arrowUp' } : { position: 'aboveBar', shape: 'arrowDown' };   // 第 23 輪 F23-4b：週／月 K 標記在 K 棒上方
  const evText = r => [...new Set(r.ev.map(e => (mode === '日' ? '' : mdn(e.d) + ' ') + evMark(e)))].join('・');
  kSer.setMarkers(raw.flatMap((r, i) => r.ev.length ? [{ time: T[i], ...mkPos,
    color: css('--blue'), text: mode === '日' ? evText(r) : '' }]
    : r.gx ? [{ time: T[i], ...mkPos, color: css('--text2'), text: mode === '日' ? r.gx : '' }] : []));   // 第 15 輪：ETF 推測的價格調整日；第 33 輪：週／月 K 的文字改自繪標籤
  line(kc, ma5, '#888780'); line(kc, ma20, '#EF9F27'); line(kc, ma60, '#7F77DD');
  // 第 33 輪 F33-1：週／月 K 的事件文字改成 HTML 標籤（有底色），放在標籤寬度範圍內每根 K 棒的最高價之上，避開上影線；捲動、縮放、改變寬度後重新定位
  const tags = mode === '日' ? [] : raw.flatMap((r, i) => r.ev.length || r.gx ? [[i, r.ev.length ? evText(r) : r.gx, !r.ev.length]] : []);
  if (tags.length) {
    const lay = document.createElement('div'), ts = kc.timeScale(), y = p => kSer.priceToCoordinate(p);
    lay.className = 'ev-lbls';
    lay.innerHTML = tags.map(([, t, g]) => `<span class="ev-lbl${g ? ' gx' : ''}">${esc(t)}</span>`).join('');
    $('#kC').append(lay);
    const els = [...lay.children];
    const place = () => {
      if (!lay.isConnected || !charts.includes(kc)) return;
      const s = ts.options().barSpacing / 2, bars = T.flatMap((d, j) => { const x = ts.timeToCoordinate(d); return x == null ? [] : [{ l: x - s, r: x + s, y: y(H[j]) }]; });
      evLabelPos(tags.map(([i], k) => ({ x: ts.timeToCoordinate(T[i]), w: els[k].offsetWidth, top: y(H[i]) - 18 })),   // 事件那根的箭頭之上
        lay.clientWidth - kc.priceScale('right').width(), bars)   // 主圖沒有時間軸，timeScale().width() 是 0
        .forEach((p, k) => { const st = els[k].style; st.visibility = p ? '' : 'hidden'; if (p) { st.left = p.left + 'px'; st.top = p.top + 'px'; } });   // 用 visibility 隱藏，寬度才量得到
    };
    const later = () => requestAnimationFrame(() => requestAnimationFrame(place));   // 等圖表重畫、價格刻度縮放完才量
    ts.subscribeVisibleLogicalRangeChange(later); ts.subscribeSizeChange(later); kc.subscribeCrosshairMove(later); later();
  }

  const vc = mk('vC', false);
  const vSer = vc.addHistogramSeries({ priceFormat: LOTS, priceLineVisible: false, lastValueVisible: false });
  vSer.setData(raw.map((r, i) => ({ time: T[i], value: V[i], color: (NT[i] ? FLAT : C[i] === O[i] ? eqC(i) : C[i] > O[i] ? UP : DN) + '99' })));
  // R881：5 日、20 日均量（含當天，只有日 K）。跨過官方換算時，之前的張數先換成當天的單位；跨過沒有倍數的單位變動時不畫
  const vMA = p => raw.map((r, i) => { const w = raw.slice(i - p + 1, i + 1); return mode !== '日' || i < p - 1 || w.slice(1).some(x => x.ub) ? null : w.reduce((a, x) => a + x.v * x.u, 0) / p / r.u; });
  const v5 = vMA(5), v20 = vMA(20);
  if (mode === '日') { line(vc, v5, '#888780', LOTS); line(vc, v20, '#EF9F27', LOTS); }

  // 堆疊：買超與賣超各自累加，先畫最外層（合計），再畫內層蓋上去
  const ic = $('#iC') ? mk('iC', false) : null;      // 第 15 輪：ETF 頁沒有法人圖
  // 第 28 輪 D28-06：法人子圖刻度上下對稱（0 在中間），正負兩側都有刻度；上下留邊，最上面的刻度不被切
  const symScale = f => { const r = f(), m = r && Math.max(Math.abs(r.priceRange.minValue), Math.abs(r.priceRange.maxValue)); return m ? { ...r, priceRange: { minValue: -m, maxValue: m } } : r; };
  ic?.priceScale('right').applyOptions({ scaleMargins: { top: 0.1, bottom: 0.1 } });
  let iSer = null;
  for (const sign of ic ? [1, -1] : []) {
    for (let k = INVESTORS.length; k >= 1; k--) {
      const ser = ic.addHistogramSeries({ priceFormat: LOTS, priceLineVisible: false, lastValueVisible: false, autoscaleInfoProvider: symScale });
      ser.setData(raw.map((r, i) => {
        if (r.net == null) return { time: T[i] };
        const v = INVESTORS.slice(0, k).reduce((a, [key]) => a + (sign * r[key] > 0 ? r[key] : 0), 0);
        return { time: T[i], value: v, color: INVESTORS[k - 1][2] };
      }));
      iSer = iSer || ser;
    }
  }

  // F8-3：融資融券餘額；第 11 輪 B14：借券賣出。第 27 輪 D27-07：一次一條線、用自己的右側刻度（原本三條線各自縮放、只有融資有刻度，量級差很多時會看反）
  const MB = raw.map(r => r.mb), SB = raw.map(r => r.sb), LB = raw.map(r => r.lb);
  let gc = null, mbSer = null, GV = null;
  if (G && $('#gC')) {
    gc = mk('gC', false);
    GV = { mb: [MB, '#1C7ED6'], sb: [SB, '#AE3EC9'], lb: [LB, '#E8590C'] }[mgView(G)];
    mbSer = gc.addLineSeries({ color: GV[1], lineWidth: 1, priceFormat: LOTS, priceLineVisible: false, lastValueVisible: false });
    mbSer.setData(GV[0].map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v }));
    // 換算事件標在包含該日期的那一根（T 中 ≤ 事件日的最後一根）
    mbSer.setMarkers((G.k || []).map(x => { let j = -1; T.forEach((t, i) => { if (t <= x.d) j = i; }); return [j, x]; }).filter(([j]) => j >= 0)
      .sort((a, b) => a[0] - b[0]).map(([j, x]) => ({ time: T[j], position: 'aboveBar', shape: 'circle', color: css('--blue'), text: EV_LABEL[x.t] + (adj ? ' 已換算' : '') })));
    $('#gUnit').textContent = adj && !E ? '餘額（張）' : '餘額（張，官方原始）';     // 第 12 輪 P26；D27-07 刻度即所選的線；第 28 輪 D28-06：換算說明移到 title
    $('#gUnit').title = adj && !E ? '面額變更、減資前的餘額依官方換算' : '';
  }

  const mc = mk('mC', true);
  const lg = (c, t) => `<span class="lg"><i style="background:${c}"></i>${t}</span>`;
  let oSer, oVal, oLeg;   // 第 154 輪 D154-4（R878）：oLeg(i) = 指標圖例，跟著十字線換數字
  if (osc === 'KD' || osc === 'RSI') {   // 第 18 輪 F18-1：KD 20／80、RSI 30／70 參考線
    const f1 = { type: 'price', precision: 1, minMove: 0.1 };
    const { k, d } = calcKD(H, L, C), rsi = calcRSI(C);
    const [vals, refs] = osc === 'KD' ? [k, [20, 80]] : [rsi, [30, 70]];
    // 第 199 輪 B199-2（R1172）：縱軸至少包含兩條參考線，小波動才不會看起來像大起伏；線超出時照舊放大
    const zone = f => { const r = f(), p = r && r.priceRange; return p ? { ...r, priceRange: { minValue: Math.min(p.minValue, refs[0]), maxValue: Math.max(p.maxValue, refs[1]) } } : r; };
    oSer = line(mc, vals, osc === 'KD' ? '#378ADD' : '#7F77DD', f1, { autoscaleInfoProvider: zone });
    if (osc === 'KD') line(mc, d, '#EF9F27', f1);
    refs.forEach(p => oSer.createPriceLine({ price: p, color: text2, lineWidth: 1, lineStyle: 2, axisLabelVisible: true }));
    oVal = i => vals[i];
    const few = vals.every(v => v == null) && `${osc} (${osc === 'KD' ? '9, 3, 3' : '14'})<span>${mode}線只有 ${C.length} 根，${osc} 需 ${osc === 'KD' ? 9 : 15} 根以上</span>`;   // 第 200 輪（R1175）：和 MACD 一樣寫明為什麼沒有線
    oLeg = i => few || osc === 'KD' && `KD (9, 3, 3)${lg('#378ADD', `K <b class="num">${fmt(k[i], 1)}</b>`)}${lg('#EF9F27', `D <b class="num">${fmt(d[i], 1)}</b>`)}`
      || `RSI (14)${lg('#7F77DD', `RSI <b class="num">${fmt(rsi[i], 1)}</b>`)}`;   // 參考線的值標在右側刻度
  } else {
    // D154-3（R876、R877）：前 34 根暖身不足不畫；根數的算法和下方技術面卡相同（最後的無成交不算），不到 35 根時整張不畫
    const nd = Math.min(...C) < 5 ? 3 : 2, macdFmt = { type: 'price', precision: nd, minMove: 10 ** -nd }, cnt = NT.lastIndexOf(false) + 1;
    const [mf, me, mh] = [dif, dea, hist].map(a => a.map((v, i) => cnt < MACD_MIN || i < MACD_MIN - 1 ? null : v));
    const hSer = mc.addHistogramSeries({ priceFormat: macdFmt, priceLineVisible: false, lastValueVisible: false });
    hSer.setData(mh.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v, color: (v >= 0 ? UP : DN) + 'a6' }));
    oSer = line(mc, mf, '#378ADD', macdFmt);
    line(mc, me, '#EF9F27', macdFmt);
    oVal = i => mf[i];
    oLeg = i => `MACD (12, 26, 9)${E && !adj ? '，原始價' : ''}` + (cnt < MACD_MIN ? `<span>${mode}線只有 ${cnt} 根，MACD 需 ${MACD_MIN} 根以上</span>`
      : `${lg('#378ADD', `DIF <b class="num">${fmt(mf[i], nd)}</b>`)}${lg('#EF9F27', `DEA <b class="num">${fmt(me[i], nd)}</b>`)}<span class="lg">柱 <b class="num ${cls(mh[i])}">${sgn(mh[i], nd)}</b></span>`);
  }

  charts = [kc, vc, ...(ic ? [ic] : []), ...(gc ? [gc] : []), mc];   // 順序與 CHART_IDS 中存在的圖一致

  // 同步：只讓滑鼠/手指所在的那張圖帶動其他圖；若每張都互相回寫，拖曳中的事件會彼此抵銷
  syncLeader = kc;
  charts.forEach(src => src.timeScale().subscribeVisibleLogicalRangeChange(r => {
    if (src !== syncLeader || !r) return;
    charts.forEach(dst => dst !== src && dst.timeScale().setVisibleLogicalRange(r));
  }));

  // 十字線同步 + 上方資訊列
  const anchors = [[kc, kSer, i => C[i]], [vc, vSer, i => V[i]], ...(ic ? [[ic, iSer, i => N[i]]] : []), ...(gc ? [[gc, mbSer, i => GV[0][i]]] : []), [mc, oSer, oVal]];
  const legend = $('#kLegend');
  const showLegend = i => {
    // 日線用匯出的漲跌（事件日相對參考價、前一日無成交相對最後成交）；找不到事件的不比價日為 null。週／月線用前一根收盤
    // 第 15 輪 QA-01：週／月線含推測價格調整（gx）的那一根不用原始價相減，改寫「不比價」，避免除息、分割被讀成下跌
    const gxBar = mode !== '日' && raw[i].gx, [chg, p, f] = barChange(raw, i, mode, adj);
    const c = cls(chg);
    const ma = (label, v, color) => v == null ? '' : `<span class="lg"><i style="background:${color}"></i>${label} <b>${pfmt(v)}</b></span>`;   // D27-06：線色只放在色塊，數字用正文色（淺色 MA20 原本 2.17）
    legend.innerHTML = `<span><b>${mode === '月' ? T[i].slice(0, 7) + ' 月' : mode === '週' ? T[i] + ' 當週' : T[i]}</b></span><span>開 <b>${pfmt(O[i])}</b></span><span>高 <b class="up">${pfmt(H[i])}</b></span>` +
      `<span>低 <b class="dn">${pfmt(L[i])}</b></span><span>收 <b class="${c}">${pfmt(C[i])}</b>${mode === '日' && raw[i].rc != null && pfmt(raw[i].rc) !== pfmt(C[i]) ? `（當天 ${pfmt(raw[i].rc)}）` : ''}</span>` +
      (NT[i] ? '<span class="flat">無成交</span>'
        : !i && mode !== '日' ? `<span class="flat">漲跌 --</span>${raw[0].d0 > T[0] ? `<span class="muted">只含 ${md(raw[0].d0)} 起的資料</span>` : ''}`
        : chg == null ? `<span class="flat" title="${gxBar ? '期間含推測的價格調整（除息、分割等），原始價相減會失真' : raw[i].ev.some(e => e.t === '息') ? '除息日官方未提供漲跌' : '官方未提供漲跌，且找不到對應的除權息、減資、面額變更事件'}">不比價</span>`
        : `<span class="${c}"${f !== 1 ? ' title="期間含除權息等事件：前一根收盤先乘上參考價 ÷ 前收再相減"' : ''}>${psgn(chg)} (${sgn(p)}%)</span>`) +
      (mode === '日' && raw[i].rel ? `<span class="muted">相對 ${md(raw[i].rel)} 收盤</span>` : '') +
      (mode === '日' && raw[i].rp != null ? `<span class="muted">前一交易日沒有成交，和官方參考價 ${pfmt(raw[i].rp)} 比</span>` : '') +
      raw[i].ev.map(e => `<span class="ev-note"${e.t === '調' ? ' title="依櫃買官方漲跌反推的參考價調整（減資、面額變更等）"' : /c/.test(e.k || '') ? ` title="${CASH_INC_TIP}"` : ''}>` +
        `${mode === '日' ? '' : md(e.d) + ' '}${evName(e)}　前收 ${pfmt(e.p)}　參考價 ${pfmt(e.r)}</span>`).join('') +
      (raw[i].gx ? `<span class="ev-note" title="只是推測，可能是除息、分割或合併">${mode === '日' ? '' : '期間含'}${raw[i].gx === '息?' ? '推測除息（官方不比價）' : `推測${raw[i].gn || '價格調整'}（參考價改變）`}</span>` : '') +
      `<span>量 <b>${fmt(V[i])}</b> 張</span>` +
      (N[i] != null ? `<span>法人 <b class="${cls(N[i])}">${sgn(N[i], 0)}</b> 張</span>` : '') +
      ma('MA5', ma5[i], '#888780') + ma('MA20', ma20[i], '#EF9F27') + ma('MA60', ma60[i], '#7F77DD');
    $('#oscLeg').innerHTML = oLeg(i);
    $('#vLegend').innerHTML = [['5', v5, '#888780'], ['20', v20, '#EF9F27']].map(([n, a, c]) => a[i] == null ? '' : lg(c, `${n} 日均量 <b class="num">${fmt(a[i])}</b>`)).join('');
    // 法人資料比行情晚公布：最新一根還沒有時，改顯示最近有資料的那天
    let j = i;
    if (N[j] == null && i === raw.length - 1) while (j > 0 && N[j] == null) j--;
    const r = raw[j], v = x => x == null ? '--' : sgn(x, 0);
    if (ic) $('#iLegend').innerHTML = (j !== i && N[j] != null ? `<span class="muted">${T[j]}</span>` : '') +
      INVESTORS.map(([key, name, color]) =>
        `<span class="lg"><i style="background:${color}"></i>${name} <b class="num ${cls(r[key])}">${v(r[key])}</b></span>`).join('') +
      `<span class="lg" title="${NET_TIP}">合計${mode === '日' ? '' : '（每日相加）'} <b class="num ${cls(N[j])}">${v(N[j])}</b></span>`;
    if (gc) {   // 融資融券比行情晚公布：最新一根還沒有時，改顯示最近有資料的那天
      let g = i;
      if (MB[g] == null && i === raw.length - 1) while (g > 0 && MB[g] == null) g--;
      const gv = mgView(G);   // 第 28 輪 D28-06：只列目前那條線（＋券資比），標題區手機 ≤ 60px
      $('#gLegend').innerHTML = (g !== i && MB[g] != null ? `<span class="muted">${T[g]}</span>` : '') +
        `<span class="lg"><i style="background:${GV[1]}"></i>${{ mb: '融資', sb: '融券', lb: '借券' }[gv]} <b class="num">${fmt(GV[0][g])}</b></span>` +
        (gv === 'lb' ? '' : `<span class="lg">券資比 <b class="num">${MB[g] ? fmt(SB[g] / MB[g] * 100, 2) + '%' : '--'}</b></span>`);
    }
  };
  let crossSyncing = false;
  anchors.forEach(([src]) => src.subscribeCrosshairMove(p => {
    if (crossSyncing) return;
    crossSyncing = true;
    const i = p.logical == null ? -1 : Math.round(p.logical);
    const inRange = p.time !== undefined && i >= 0 && i < raw.length;
    anchors.forEach(([dst, ser, val]) => {
      if (dst === src) return;
      try {      // 第 145 輪 F145-1：剛建立、還沒畫第一次的圖會丟 Value is null；不接住的話 crossSyncing 不會還原，圖例停在最後一天
        if (inRange && val(i) != null) dst.setCrosshairPosition(val(i), T[i], ser);
        else dst.clearCrosshairPosition();
      } catch (e) { /* 下一次移動再同步 */ }
    });
    showLegend(inRange ? i : raw.length - 1);
    crossSyncing = false;
  }));
  showLegend(raw.length - 1);

  // 初始畫面：最近 N 根，往左拖曳可看更早的資料
  const VIEW = mode === '日' ? 90 : 60;
  charts.forEach(c => c.timeScale().setVisibleLogicalRange({ from: Math.max(0, raw.length - VIEW), to: raw.length - 1 + 3 }));
}

// 第 43 輪 F43-3：集保股權分散 4 張卡（i = 最新一週；1週、4週 = 和 1 週、4 週前那一週的那一筆比，那一週沒有資料寫 --）
function shCards(sh, etf) {
  const wk = d => Math.floor((Date.parse(d) / 864e5 + 3) / 7), i = sh.d.length - 1, w = (a, k, nd) => { const j = sh.d.findIndex(d => wk(sh.d[i]) - wk(d) === k);   // 第 142 輪 F142-1：照日期找 k 週前（第 249 輪 R1344：比週次，不比差幾天），中間缺週不會拿更早的比
    return j < 0 || nd && (sh.q && sh.q[k] || (sh.sp || []).some(d => d > sh.d[j])) ? '--' : sgn((Math.round((a[i] - a[j]) * 100) + 0) / 100, nd); };
  const pp = a => `<span class="nw">1週 ${w(a, 1, 2)}</span>　<span class="nw">4週 ${w(a, 4, 2)}</span>（百分點）`;
  return [['持股超過 400 張', fmt(sh.b[i], 2) + '%', '', pp(sh.b) + '<br>' + fmt(sh.bn[i]) + ' 人'], ['持股超過 1,000 張', fmt(sh.k[i], 2) + '%', '', pp(sh.k)],
    ['50 張以下', fmt(sh.r[i], 2) + '%', '', pp(sh.r)],
    [etf ? '受益人數' : '股東人數', fmt(sh.n[i]) + ' 人', '', `<span class="nw">1週 ${w(sh.n, 1, 0)}</span>　<span class="nw">4週 ${w(sh.n, 4, 0)}</span>（人）<br>未滿 1 張 ${fmt(sh.z[i])} 人`]];
}
// 第 155 輪 E154-1（R886、R887）：比例前後不能直接比時的說明（sh.nt；sh.m 是匯出的 50 至 400 張比例，不可覆蓋）。sp = latest.json 的分割、合併（ETF）；股票看匯出的 q（和 1、4 週前比，集保庫存合計差 3% 以上）。人數照常比
function shMark(sh, sp) {
  const x = sp.filter(s => s[0] > sh.d[0] && s[0] <= sh.d[sh.d.length - 1]), q = Object.entries(sh.q || {});
  sh.sp = x.map(s => s[0]);
  sh.nt = x.length ? `<div class="small">${x.map(s => `${md(s[0])} ${s[1] > 1 ? '分割' : '合併'}`).join('、')}，每人持有的張數跟著變，${x.length > 1 ? '各次' : ''}之前的比例不能直接比；跨過這一天的變化<span class="nw">寫「--」</span>。</div>`
    : q.length ? `<div class="small">集保庫存合計${q.map(([k, v]) => `比 ${k} 週前${v > 0 ? '增加' : '減少'} ${fmt(Math.abs(v), 1)}%`).join('、')}（例如增資、減資、分割），比例不能直接比，變化<span class="nw">寫「--」</span>。</div>` : '';
}
const SH_NOTE = [
  '以集保戶每週最後一個營業日的餘額，依身分歸戶後分級；大戶包含外資、法人、ETF 與公司大股東，融資、借券以專戶計。比例 = 各級股數 ÷ 集保庫存合計，增資、減資、合併時會跳動。官方每週公布一次，本站通常在下週一晚上更新；本站從上線起逐週累積，之前的週無法回補。比例的變化只描述持股結構，不代表之後的走勢。',
  '以集保戶每週最後一個營業日的餘額，依身分歸戶後分級；人數為受益人數，大額持有人包含法人、壽險與其他基金。比例 = 各級受益權單位 ÷ 集保庫存合計，申購、贖回時會跳動。官方每週公布一次，本站通常在下週一晚上更新；本站從上線起逐週累積，之前的週無法回補。比例的變化只描述持有結構，不代表之後的走勢。'];
// 第 43 輪 F43-3：股權分散週圖（每週一點、固定 sh 全部；不跟圖表區間、不和日資料的籌碼圖十字線同步；兩張圖的圖例一起換週）。mk = buildChip 的建圖函式
function shChart(sh, E, mk) {
  const T = sh.d, last = T.length - 1, B = '#4C6EF5', R = '#DB6E00', N = '#1C7ED6';
  const pct = { type: 'custom', minMove: 0.01, formatter: v => fmt(v, 2) + '%' }, ppl = { type: 'custom', minMove: 1, formatter: v => fmt(v) };
  const line = (c, vals, color, f, style) => { const s = c.addLineSeries({ color, lineWidth: 2, lineStyle: style, priceFormat: f, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
    s.setData(vals.map((v, i) => ({ time: T[i], value: v }))); return s; };
  const a = mk('shC', true), b = mk('snC', true);
  line(a, sh.b, B, pct, 0); line(a, sh.r, R, pct, 2); line(b, sh.n, N, ppl, 0);
  const show = i => { const d = `<span><b>${T[0].slice(0, 4) === T[last].slice(0, 4) ? md(T[i]) : T[i].replace(/-/g, '/')}</b></span>`;
    $('#shCL').innerHTML = `${d}<span class="lg"><i style="background:${B}"></i>超過 400 張 <b class="num">${fmt(sh.b[i], 2)}%</b></span>` +
      `<span class="lg"><i style="background:none;height:0;border-top:2px dashed ${R}"></i>50 張以下 <b class="num">${fmt(sh.r[i], 2)}%</b></span><span>超過 50 至 400 張 <b class="num">${fmt(sh.m[i], 2)}%</b></span>`;
    $('#snCL').innerHTML = `${d}<span class="lg"><i style="background:${N}"></i>${E ? '受益人' : '股東'} <b class="num">${fmt(sh.n[i])} 人</b></span>`; };
  [a, b].forEach(c => c.subscribeCrosshairMove(p => { const i = p.logical == null ? -1 : Math.round(p.logical); show(p.time !== undefined && i >= 0 && i <= last ? i : last); }));
  show(last);
  return [a, b];
}

// 第 28 輪 D28-01：籌碼分頁時間序列（張）。法人：收盤小面板＋外資／投信／自營區間累計（不用雙 Y 軸）；信用：融資餘額；借券：借券賣出餘額。
// 第 29 輪 F29-1、2：法人改成「選一種法人」的每日買賣超柱（主）＋同一法人的區間累計小面板（輔，標題寫起算日）
// 區間由 #chipSeg 決定，不能拖曳縮放（避免手機捲頁時誤拖）；十字線四張圖同步，圖例顯示該日數字
function buildChip(data, E) {
  disposeKCharts();
  const LC = window.LightweightCharts, all = aggregate(data, '日', !E), raw = chipN === 'all' ? all : all.slice(-chipN);
  if (!LC && raw.length) return libWait('libLC', '#view .chart-box', () => buildChip(data, E));
  if (!LC || !raw.length) return;
  const T = raw.map(r => r.d), text2 = css('--text2'), grid = css('--border'), last = raw.length - 1;
  const dt = t => typeof t === 'string' ? t : [t.year, t.month, t.day].map(x => String(x).padStart(2, '0')).join('-');
  const lots = { type: 'custom', minMove: 1, formatter: v => fmt(v) }, px = { type: 'custom', minMove: 0.01, formatter: pfmt };
  const mk = (id, tv) => LC.createChart($('#' + id), {
    autoSize: true, handleScroll: false, handleScale: false,
    layout: { background: { type: 'solid', color: 'transparent' }, textColor: text2, fontSize: 11, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: grid } },
    rightPriceScale: { borderVisible: false, minimumWidth: 76, scaleMargins: { top: 0.12, bottom: 0.08 }, entireTextOnly: true },   // 上下留邊；刻度文字放不下就不畫（不會只露半截）
    timeScale: { borderVisible: false, visible: tv, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true,
      tickMarkFormatter: (t, type) => { const [y, m, d] = dt(t).split('-').map(Number); return type === 0 ? String(y) : type === 1 ? `${m}月` : `${m}/${d}`; } },
    localization: { locale: 'zh-TW', timeFormatter: t => dt(t).split('-').join('/') },
  });
  const line = (c, vals, color, w = 2, f = lots) => { const s = c.addLineSeries({ color, lineWidth: w, priceFormat: f, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
    s.setData(vals.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v })); return s; };
  const at = (a, i) => { let j = i; if (i === last) while (j > 0 && a[j] == null) j--; return a[j] == null ? i : j; };    // 最新一天還沒有資料時，圖例改顯示最近有資料的那天
  const md0 = (i, j) => (T[j].slice(0, 4) === T[i].slice(0, 4) && T[0].slice(0, 4) === T[last].slice(0, 4) && (data.pub || T[last]).slice(0, 4) === T[last].slice(0, 4) ? T[j].slice(5) : T[j]).replace(/-/g, '/');    // 第 137 輪 F136-2：最近一筆不是同一年時寫年份；第 145 輪 F145-19：圖停在去年的（6747）也寫；第 232 輪 C231-3：圖跨年時每天都寫（QA232-1：只寫去年的話，手機上圖例會多一行、圖往下跳）
  const day = (i, j) => `<span><b>${md0(i, j)}</b></span>`;
  const anchors = [], legs = [];
  if ($('#cpC')) {
    const C = raw.map(r => r.c), cp = mk('cpC', false), ci = mk('ciC', true), cu = mk('cuC', true);
    anchors.push([cp, line(cp, C, text2, 1, px), C]);
    const W = raw.map(r => r[chipI]), V = raw.map((r, i) => W[i] == null ? null : W[i] * r.u), up = css('--up'), dn = css('--dn'), name = CHIP_I.find(x => x[0] === chipI)[1];
    let a = null;
    const z = at(V, last), cum = V.map((v, i) => v == null && (a == null || i > z) ? null : (a += v ?? 0));   // 第 134 輪 D1198：中間官方沒有這檔的日子累計不變，畫水平線（原本空值，圖表程式庫用斜線連過去）
    for (let i = z + 1; i <= last && T[i] <= data.pub; i++) cum[i] = a;   // 第 136 輪 F134-2：官方已公布、只是沒有這檔的日子也是累計不變；之後（還沒公布）留空
    const bar = ci.addHistogramSeries({ priceFormat: lots, priceLineVisible: false, lastValueVisible: false });
    bar.setData(W.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v, color: v >= 0 ? up : dn }));
    bar.createPriceLine({ price: 0, color: text2, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
    const cl = line(cu, cum, text2, 1);
    cl.createPriceLine({ price: 0, color: text2, lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
    anchors.push([ci, bar, W], [cu, cl, cum]);
    if (data.fh && $('#fhC')) {          // 第 29 輪 F29-4：外資持股比率（水位，不受區間起點影響）
      const fm = Object.fromEntries(data.prices.d.map((d, i) => [d, data.fh[i]])), F = raw.map(r => fm[r.d] ?? null), fh = mk('fhC', true);
      anchors.push([fh, line(fh, F, '#4C6EF5', 2, { type: 'custom', minMove: 0.01, formatter: v => fmt(v, 2) + '%' }), F]);
      legs.push(i => { const j = at(F, i); $('#fhCL').innerHTML = `${j !== i ? `<span class="muted">${md0(i, j)}</span>` : ''}<span>外資持股 <b class="num">${F[j] == null ? '--' : fmt(F[j], 2) + '%'}</b></span>`; });
    }
    const dy = d => T[0].slice(0, 4) === T[last].slice(0, 4) ? md(d) : d.replace(/-/g, '/');   // 跨年寫年份
    $('#cuCT').textContent = `區間累計（張，自 ${dy(T[0])} 起加總${all.lk.filter(x => x.d > T[0]).map(x => `；${dy(x.d)} ${x.t === '權' ? '配股' : EV_LABEL[x.t]}前的張數已換算成現在的張數${x.g ? '（倍數為本站推測）' : ''}`).join('')}${
      raw.slice(1).filter(r => r.ub || r.uq).map(r => `；${dy(r.d)} ${r.ub || r.uq}前後的股數基準不同，${r.ub ? '官方' : '本站'}沒有換算倍數，這裡直接相加，只能參考`).join('')}）`;   // 第 154 輪 D154-1
    legs.push(i => { $('#cpCL').innerHTML = `${day(i, i)}<span>收 <b>${pfmt(C[i])}</b></span>`; },
      i => { const j = at(V, i);
        const lag = j !== i ? `<span class="muted">${md0(i, j)}</span>` : '';
        $('#ciCL').innerHTML = `${lag}<span>${name} <b class="num ${cls(W[j])}">${W[j] == null ? '--' : sgn(W[j], 0)}</b></span>`;
        $('#cuCL').innerHTML = `${lag}<span>累計 <b class="num ${cls(cum[j])}">${cum[j] == null ? '--' : sgn(cum[j], 0)}</b></span>`; });
  }
  // 第 201 輪 B201-1（R1178）：ETF 的張數是官方原始（R596），區間內有分割、合併時寫明；股票有官方換算，不寫
  const gn = E ? raw.slice(1).filter(r => r.gn).map(r => `；${md0(last, raw.indexOf(r))} 推測${r.gn}，之前的張數沒有換算，前後不能直接比`).join('') : '';
  ['#cmG', '#clG'].forEach(k => { const el = $(k); if (el) el.textContent = gn; });
  if ($('#cmC')) {
    const MB = raw.map(r => r.mb), SB = raw.map(r => r.sb), cm = mk('cmC', true);
    anchors.push([cm, line(cm, MB, '#1C7ED6'), MB]);
    legs.push(i => { const j = at(MB, i);
      $('#cmCL').innerHTML = `${day(i, j)}<span class="lg"><i style="background:#1C7ED6"></i>融資 <b class="num">${fmt(MB[j])}</b></span><span>融券 <b class="num">${fmt(SB[j])}</b></span>` +
        `<span>券資比 <b class="num">${MB[j] ? fmt(SB[j] / MB[j] * 100, 2) + '%' : '--'}</b></span>`; });
  }
  if ($('#clC')) {
    const LB = raw.map(r => r.lb), cl = mk('clC', true);
    anchors.push([cl, line(cl, LB, '#E8590C'), LB]);
    legs.push(i => { const j = at(LB, i); $('#clCL').innerHTML = `${day(i, j)}<span class="lg"><i style="background:#E8590C"></i>借券賣出 <b class="num">${fmt(LB[j])}</b></span>`; });
  }
  if (data.dt?.ra && $('#dtC')) {             // 第 61 輪 F61-2：當沖占成交量（ra 對齊 prices.d，用日期對應；柱不用漲跌色；縱軸固定 0～100%）
    const m = Object.fromEntries(data.prices.d.map((d, i) => [d, data.dt.ra[i]])), R = raw.map(r => m[r.d] ?? null), dc = mk('dtC', true);
    const bar = dc.addHistogramSeries({ color: text2, priceFormat: { type: 'custom', minMove: 0.01, formatter: v => fmt(v, 0) + '%' }, priceLineVisible: false, lastValueVisible: false,
      autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } }) });
    bar.setData(R.map((v, i) => v == null ? { time: T[i] } : { time: T[i], value: v }));
    anchors.push([dc, bar, R]);
    legs.push(i => { const j = at(R, i); $('#dtCL').innerHTML = `${day(i, j)}<span>當沖 <b class="num">${R[j] == null ? '--' : fmt(R[j], 2) + '%'}</b></span>`; });
  }
  charts = anchors.map(a => a[0]);            // disposeStockCharts 一併釋放
  if (data.sh && data.sh.d.length >= 2 && $('#shC')) charts.push(...shChart(data.sh, E, mk));   // 第 43 輪 F43-3：週圖也列入 charts（切換區間時一起釋放、重畫）
  charts.forEach(c => c.timeScale().fitContent());
  const show = i => legs.forEach(f => f(i));
  let busy = false;
  anchors.forEach(([src]) => src.subscribeCrosshairMove(p => {
    if (busy) return;
    busy = true;
    const i = p.logical == null ? -1 : Math.round(p.logical), ok = p.time !== undefined && i >= 0 && i <= last;
    anchors.forEach(([dst, ser, v]) => { if (dst === src) return; try { if (ok && v[i] != null) dst.setCrosshairPosition(v[i], T[i], ser); else dst.clearCrosshairPosition(); } catch (e) { /* 第 145 輪 F145-1：同走勢分頁 */ } });
    show(ok ? i : last);
    busy = false;
  }));
  show(last);
}

const SIG_MIN = 3, MACD_MIN = 35;   // 有效訊號至少 3 項才下結論；MACD 需 26 + 9 根
// 第 22 輪 F22-10：MACD 柱依昨（a）、今（b）的正負寫看到的變化；多空照舊只看柱值升降（b > a 偏多，持平偏空）
const macdBar = (a, b) => b === a ? 'MACD 柱持平' : b > a ? (a < 0 && b > 0 ? 'MACD 柱由負翻正' : b > 0 ? 'MACD 正柱加長' : 'MACD 負柱縮短')
  : a > 0 && b < 0 ? 'MACD 柱由正翻負' : b < 0 ? 'MACD 負柱加長' : 'MACD 正柱縮短';

// 第 53 輪 F53-5：走勢分頁最下方的重大訊息卡（主旨照官方原文，只跳脫；超過 10 則先藏起來，按「顯示全部」再顯示）
function mnCard(M, code) {
  const late = M.f > M.w, F = M.f.replace(/-/g, '/'), g = mnGap(M.x), sub = late ? md(M.f) + ' 起' : '近 30 天';
  const short = '只列官方主旨，不含說明全文；內容以原文為準', full = '重大訊息是上市櫃公司依規定在公開資訊觀測站發布的公告。本站只列發言日、時間與主旨，不含說明全文，也不分類、不加註解；同一件事的更正或補充，官方會另發一則，兩則都會列出。資料來自證交所、櫃買中心的開放資料，官方每次只提供一天的公告；本站沒收到的日子，14 天內會改用公開資訊觀測站的依日期查詢補上，超過 14 天仍沒有收到的日子會繼續列為「沒有收到」；「沒有收到」是指那個交易日本站一則都沒有收到。時間是公司的發言時間。';
  // 第 175 輪 U173-C5（R1044～R1047）：主旨逐字相同、而且 5 則以上時合成一列（放在最新一則的位置），展開看每一則的日期時間；只改這張卡的排列，M.r 不變
  const same = s => M.r.filter(x => x[2] === s), R = M.r.filter((r, i) => same(r[2]).length < 5 || M.r.findIndex(x => x[2] === r[2]) === i), cut = R.length < M.r.length;
  const grp = a => { const d0 = md(a[a.length - 1][0]), d1 = md(a[0][0]);
    return a.length < 5 ? '' : `<details class="note"><summary>同一主旨共 ${a.length} 則，${d0 === d1 ? d1 : d0 + '～' + d1}<i>展開</i></summary><div class="num">${a.map(x => `<span class="nw">${md(x[0])} ${x[1]}</span>`).join('、')}</div></details>`; };
  const rows = R.map((r, i) => `<div class="al-row mn-row"${i >= 10 ? ' style="display:none"' : ''}><span class="small muted num">${md(r[0])} ${r[1]}</span>　<span class="mn-s">${esc(r[2])}</span>${grp(same(r[2]))}</div>`).join('');
  return `<section class="sec card mn"><div class="sec-h"><h2>重大訊息</h2><span class="muted small">${sub}，公開資訊觀測站</span></div>
${rows || `<div class="muted small">${sub}沒有重大訊息</div>`}
${R.length > 10 ? `<button class="chip" id="mnMore" style="margin-top:8px">顯示全部 ${M.r.length} 則</button>` : ''}${cut ? `<div class="muted small" style="margin-top:6px">共 ${M.r.length} 則；主旨逐字相同、5 則以上的合成一列，各則的內容可能不同</div>` : ''}
<div class="muted small" style="margin-top:6px">本站自 ${F} 起收錄${g ? '；' + g : ''}。官方每次只提供一天的資料；14 天內沒收到的日子，本站下次收集時會依日期補抓</div>
<div class="muted small">原文請到<a href="https://mops.twse.com.tw/" target="_blank" rel="noopener noreferrer">公開資訊觀測站</a>以代號 ${code} 與發言日查詢</div>
<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div></section>`;
}
function mnShowAll() {
  document.querySelectorAll('#view .mn-row').forEach(e => { e.style.display = ''; });
  $('#mnMore')?.remove();
}

function renderSignals(rows, mode, gone) {
  const period = { '日': '日線', '週': '週線', '月': '月線' }[mode];
  $('#sigTitle').textContent = `技術面訊號（${period}）`;
  let n = rows.length;
  while (n > 0 && rows[n - 1].nt) n--;          // 最後一根無成交的一字線不納入判讀
  const C = rows.slice(0, n).map(r => r.c), i = n - 1, c = C[i];
  const { k, d } = calcKD(rows.slice(0, n).map(r => r.h), rows.slice(0, n).map(r => r.l), C), rsi = calcRSI(C);   // 第 18 輪 F18-1
  const ma5 = calcMA(C, 5), ma20 = calcMA(C, 20), ma60 = calcMA(C, 60);
  const bull = [], bear = [];
  const chk = (ok, yes, no) => (ok ? bull : bear).push(ok ? yes : no);
  const flat = [], tie = (a, b, t) => Math.abs(a - b) <= Math.abs(b) * 1e-9 && flat.push(t) > 0;   // 第 159 輪 H159-2（R947）：剛好相等不計入多空（容許浮點誤差）
  if (ma5[i] != null && !tie(c, ma5[i], '收盤 = MA5')) chk(c > ma5[i], '收盤 > MA5', '收盤 < MA5');
  if (ma20[i] != null && !tie(c, ma20[i], '收盤 = MA20')) chk(c > ma20[i], '收盤 > MA20', '收盤 < MA20');
  if (ma60[i] != null && !tie(c, ma60[i], '收盤 = MA60')) chk(c > ma60[i], '收盤 > MA60', '收盤 < MA60');
  if (ma5[i] != null && ma20[i] != null && !tie(ma5[i], ma20[i], 'MA5 = MA20')) chk(ma5[i] > ma20[i], 'MA5 > MA20', 'MA5 < MA20');
  if (n >= MACD_MIN) {
    const { dif, dea, hist } = calcMACD(C);
    chk(dif[i] > dea[i], 'DIF > DEA', 'DIF < DEA');
    chk(hist[i] > hist[i - 1], macdBar(hist[i - 1], hist[i]), macdBar(hist[i - 1], hist[i]));
  }
  const total = bull.length + bear.length + flat.length, lean = bull.length > bear.length ? 'bull' : bull.length < bear.length ? 'bear' : '';
  const when = gone || n < rows.length ? '' : { '日': '今日', '週': '本週', '月': '本月' }[mode];   // H159-3（R948）：交叉寫實際的那一根；最後一根沒有成交就不寫時間
  let tags = `<div>${bull.map(t => `<span class="tag up">${t}</span>`).join('')}${bear.map(t => `<span class="tag dn">${t}</span>`).join('')}${flat.map(t => `<span class="tag">${t}</span>`).join('')}</div>` + oscLine(k, d, rsi, i);
  tags = tags.replace('今日', when);
  const note = (gone ? `${gone} 之後沒有行情，以下是當時的判讀。` : '') + (n < rows.length && n ? `最後一根（${md(rows.at(-1).d)}）無成交，以 ${md(rows[i].d)} 判讀。` : '') +
    '依均線與 MACD 機械判讀（還原價格），只描述過去的價格，不代表之後的走勢；偏多、偏空可能幾天就互換。KD、RSI 在急漲急跌時會長時間停在高檔或低檔，交叉也會反覆出現，不計入多空。';
  $('#sigBox').innerHTML = total < SIG_MIN
    ? `<div class="signal"><div style="font-weight:600;margin-bottom:6px">資料不足，無法判讀</div>${tags}
        <div class="muted small" style="margin-top:8px">${period}只有 ${n} 根 K 棒，有效訊號 ${total} 項（至少需 ${SIG_MIN} 項；MACD 需 ${MACD_MIN} 根以上）。${note}</div></div>`
    : `<div class="signal ${lean}">
        <div style="font-weight:600;margin-bottom:6px">${{ bull: '偏多', bear: '偏空', '': '中性' }[lean]}：${bull.length} 多 ${bear.length} 空</div>
        ${tags}<div class="muted small" style="margin-top:8px">${note}</div></div>`;
}

// 第 18 輪 F18-1：技術面卡「動能（不計入多空）」一行；只寫數值、區間與交叉
function oscLine(k, d, rsi, i) {
  const kd = k[i] == null ? 'KD 資料不足（需 9 根）'
    : `K ${fmt(k[i], 1)}／D ${fmt(d[i], 1)}${k[i] < 20 ? '（K 低於 20）' : k[i] > 80 ? '（K 高於 80）' : ''}` +
      (k[i - 1] == null ? '' : k[i - 1] <= d[i - 1] && k[i] > d[i] ? '，今日黃金交叉' : k[i - 1] >= d[i - 1] && k[i] < d[i] ? '，今日死亡交叉' : '');
  const r = rsi[i] == null ? 'RSI 資料不足（需 15 根）' : `RSI ${fmt(rsi[i], 1)}${rsi[i] < 30 ? '（低於 30）' : rsi[i] > 70 ? '（高於 70）' : ''}`;
  return `<div class="small osc-line"><b>動能（不計入多空）</b>　${kd}；${r}</div>`;
}

// ─── 第 10 輪 B5：季報卡（匯出端已把累計相減成單季；q = [季別, 單季 EPS, EPS 年增 %, 毛利率 %, 營益率 %, 單季營收（千元）]）───
const FIN_TBL = { ci: '一般業', fh: '金控', basi: '銀行', bd: '證券', ins: '保險', mim: '其他' };
const qName = k => `${Math.floor(k / 100)} Q${k % 100}`;                 // 202603 → 2026 Q3
const qShort = k => `${String(k).slice(2, 4)}Q${k % 100}`;              // 202603 → 26Q3
function renderFin(F) {
  const Q = F.q, L = Q.at(-1), k = L[0], q = k % 100;
  const base = Q.find(r => r[0] === k - 100);                             // 去年同季（近 8 季內才有）
  const ey = (v, cur, b) => v != null ? (epsLow(v, b) ? `基期低（去年同季 ${fmt(b, 2)} 元）` : sgn(v, 1) + '%') : b != null && b <= 0 && cur > 0 ? '轉盈' : '--';   // 第 14 輪 F14-2
  // 第 15 輪 F15-1：累計 EPS 年增同單季規則（c.eb = 去年同期累計 EPS；舊 JSON 沒有 eb 時照舊）
  const cy = F.c.ey != null ? (epsLow(F.c.ey, F.c.eb) ? `基期低（去年同期 ${fmt(F.c.eb, 2)} 元）` : sgn(F.c.ey, 1) + '%')
    : F.c.eb != null && F.c.eb <= 0 && F.c.e > 0 ? '轉盈' : '--';
  const pc1 = v => v == null ? '--' : fmt(v, 1) + '%';
  const no1 = L[1] == null && F.c.e != null ? '沒有上一季的累計，無法相減' : '', noM = no1 || (L[5] === 0 ? '當季營收為 0，無法計算' : L[5] < 0 ? '當季營收為負（累計相減），不計算' : '');   // 第 240 輪 R1314
  const stats = [['單季 EPS', fmt(L[1], 2), cls(L[2]), no1 || `年增 ${ey(L[2], L[1], base?.[1])}`],
    ['累計 EPS', fmt(F.c.e, 2), '', `${q === 4 ? '全年' : `1～${q * 3} 月`}，年增 ${cy}`],
    ...(F.t === 'ci' ? [['毛利率', pc1(L[3]), '', L[3] == null && noM || `去年同季 ${pc1(base?.[3])}`]] : []),
    ...(L[4] != null ? [['營益率', pc1(L[4]), '', `去年同季 ${pc1(base?.[4])}`]] : []),
    ...(F.t === 'ci' && F.nm ? [['稅後淨利率', pc1(F.nm[F.nm.length - 1]), '', F.nm[F.nm.length - 1] == null && noM || `去年同季 ${pc1(F.nm[Q.indexOf(base)])}`]] : []),   // 第 23 輪 F23-2：nm 和 q 逐季對齊；舊 JSON 沒有 nm 不顯示
    ['近 4 季 EPS', fmt(F.e4, 2), '', `一年前 ${fmt(F.e4p, 2)}`]];
  const v = Q.map(r => r[1]).filter(isNum), mx = Math.max(0, ...v), mn = Math.min(0, ...v), span = mx - mn || 1, H = 110;
  const bar = r => { const e = r[1], c = e == null ? '' : r[2] == null ? 'flat' : r[2] >= 0 ? 'up' : 'dn';
    const top = (mx - Math.max(e ?? 0, 0)) / span * H, h = e == null ? 0 : Math.max(Math.abs(e) / span * H, 1);
    return `<div class="fb" title="${qName(r[0])} 單季 EPS ${fmt(e, 2)}，年增 ${ey(r[2], e, r[6])}">
      <div class="fb-v num">${fmt(e, e >= 100 || e <= -10 ? 1 : 2)}</div><div class="fb-a" style="height:${H}px"><b style="top:${mx / span * H}px"></b><i class="${c}" style="top:${top}px;height:${h}px"></i></div>
      <div class="fb-l">${qShort(r[0])}</div></div>`; };
  $('#finBox').innerHTML = `<div class="metrics">${stats.map(([l, x, c, sub]) => `<div class="card stat"><div class="l">${l}</div><div class="v num ${c}" style="font-size:16px">${x}</div><div class="s">${sub}</div></div>`).join('')}</div>
    <div class="ch-label">近 ${Q.length} 季單季 EPS（元）；紅／綠 = 比去年同季增加／減少，灰 = 無法比較（去年同季虧損或沒有資料）</div>
    <div class="fin-bars">${Q.map(bar).join('')}</div>
    <div class="muted small" style="margin-top:6px">${noteHTML('單季、近 4 季 EPS 由累計相減，可能和公司公告略有差異', `單季 = 本季累計 − 上一季累計（第 4 季 = 全年 − 前三季）；期中有增資或減資時，相減的 EPS 會和公司公告的單季 EPS 略有差異。近 4 季 EPS = 本季累計 + 去年全年 − 去年同季累計。官方本益比以最新股數計算，期間有增資的公司，以及減資的公司、財報 EPS 不計入部分股數的公司（例如庫藏股、子公司持有的母公司股票），近 4 季 EPS 會和「股價 ÷ 本益比」有差異。金融業沒有毛利率。稅後淨利率（只有一般業）= 單季歸屬母公司業主的淨利 ÷ 單季營收，不含非控制權益；部分網站用合併總淨利，數字會不同。${F.c.fs ? '' : '「本站收錄」日期只有每日收集時才記錄，補抓的季別不顯示。'}`)}</div>`;
}

// ─── 第 52 輪 F52-5：季報卡原 6 格之下加一排 ROE、負債比、每股淨值（B = 匯出的 bs；和季報卡同一季才顯示；renderFin 不改）───
function renderBs(B, F) {
  if (B.q !== F.q[F.q.length - 1][0]) return;
  const pc = v => v == null ? '--' : fmt(v, 1) + '%';
  const NA = ['不適用', '只計算一般業', '負債比只計算一般業；金融、保險等業別的負債以存款、保單準備為主，和一般業不能直接比較'];
  const RN = { a: ['沒有一年前同季的權益資料', 'ROE 要用一年前同季底與本季底的權益平均；新上市或資料缺季時不計算'],
    c: ['本季沒有權益資料', '資產負債表彙總本季的權益欄是空的，不計算 ROE'],
    i: ['近 4 季淨利資料不足', '近 4 季淨利 = 本季累計 + 去年全年 − 去年同季累計，缺一季就不計算'],
    e: ['平均權益為負或零，不計算', '一年前同季底與本季底權益的平均 ≤ 0 時，ROE 沒有意義，不計算'] };
  const rn = RN[B.rn] || ['資料不足', RN.a[1]], ci = F.t === 'ci';
  const cells = [['ROE（近 4 季）', ...(B.roe != null ? [pc(B.roe), `一年前 ${pc(B.roep)}`, '近 4 季歸屬母公司業主的淨利 ÷ 一年前同季底與本季底權益的平均'] : ['--', ...rn])],
    ['負債比', ...(!ci ? NA : [pc(B.dr), `去年同季 ${pc(B.drp)}`, B.dr != null ? '季底的負債總計 ÷ 資產總計' : '資產負債表彙總本季的資產或負債欄是空的'])],
    ['每股淨值', fmt(B.bv, 2), `去年同季 ${fmt(B.bvp, 2)}`, B.bv != null ? '公開資訊觀測站資產負債表彙總的「每股參考淨值」（元）' : '資產負債表彙總沒有列出這一季的每股參考淨值']];
  const short = 'ROE 用近 4 季淨利與平均權益；資產、負債、淨值是季底數字';
  const full = 'ROE（近 4 季）= 近 4 季歸屬母公司業主的淨利 ÷ 平均權益 × 100%；平均權益 =（一年前同季底 + 本季底）歸屬母公司業主權益 ÷ 2，沒有子公司的公司用權益總計。' +
    '近 4 季淨利的算法和近 4 季 EPS 相同（本季累計 + 去年全年 − 去年同季累計），用總金額計算，不受期中增資、減資影響。負債比 = 負債總計 ÷ 資產總計 × 100%。' +
    '每股淨值是公開資訊觀測站資產負債表彙總的「每股參考淨值」，和頂端股價淨值比用的每股淨值是同一份申報資料；官方換用新一季數字的日子和本站收錄日可能差幾個交易日。' +
    '資產、負債、權益是季底的時點數字，不是累計。金融、保險等業別的負債以存款、保單準備為主，不計算負債比；ROE 的算法各業別相同，但資本結構不同，金融、保險等業別和一般業並列時要留意。保險業 2026 年起改用 IFRS 17 編製，保險公司與含保險子公司的公司，2026 年各季 ROE 的一年前同季權益是改用前申報的數字。';
  $('#finBox > .metrics').insertAdjacentHTML('afterend', `<div class="metrics bs" style="margin-top:8px">${cells.map(([l, x, sub, t]) => `<div class="card stat" title="${t}"><div class="l">${l}</div><div class="v num " style="font-size:16px">${x}</div><div class="s">${sub}</div></div>`).join('')}</div>`);
  $('#finBox').insertAdjacentHTML('beforeend', `<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div>`);
}

// ─── 第 195 輪：近 4 季與前 4 季合計（F.y4 = [[營收, 營業利益, 淨利], 前 4 季同樣三個或 null]，千元；只有一般業）───
const y4Yi = v => Math.abs(v) < 1e4 ? `${fmt(v / 10, 0)} 萬` : `${fmt(v / 1e5, Math.abs(v) < 1e8 ? 1 : 0)} 億`;
// A195-1（R1147）：淨利主要不是來自本業，或本業有賺、整體虧損 → 一句話；其他情形空字串
// QA195-1、2：營收合計 ≤ 0（年報重編，前後口徑不同）不寫；近 4 季 EPS ≤ 0 時不寫獲利來自哪裡
function y4Src([rev, op, ni], e4) {
  if (rev <= 0 || ni > 0 && isNum(e4) && e4 <= 0) return '';
  const eg = '（例如轉投資、處分資產、匯兌；本站沒有細項）', t = `近 4 季營業利益 ${y4Yi(op)}、淨利 ${y4Yi(ni)}：`;
  return op <= 0 && ni > 0 ? `${t}獲利來自本業以外${eg}，不一定每年都有` : op > 0 && ni >= op * 2 ? `${t}一半以上來自本業以外${eg}，不一定每年都有` : op > 0 && ni < 0 ? `${t}本業有獲利，虧損來自本業以外（例如轉投資、匯兌、所得稅、少數股權；本站沒有細項）` : '';
}
// A195-3（R1149）：營收、營業利益、淨利三列對照，放在季報卡的格子下面；用總金額，減資、配股不影響
function renderY4([a, b]) {
  if (a[0] <= 0) return;
  const g = (v, p) => p > 0 ? v < 0 ? '轉虧' : v >= p * 10 ? `${fmt(v / p, 0)} 倍` : sgn((v / p - 1) * 100, 1) + '%' : v > 0 ? '轉盈' : '--';
  ($('#finBox > .bs') || $('#finBox > .metrics')).insertAdjacentHTML('afterend', `<div class="tbl-wrap"><table class="tbl y4"><thead><tr><th>4 季合計</th><th>近 4 季</th>${b ? '<th>前 4 季</th><th>增減</th>' : ''}</tr></thead><tbody>${['營收', '營業利益', '淨利'].map((n, i) =>
    `<tr><td>${n}</td><td class="num">${y4Yi(a[i])}</td>${b ? `<td class="num">${y4Yi(b[i])}</td><td class="num ${cls(a[i] - b[i])}">${!i && b[0] <= 0 ? '--' : g(a[i], b[i])}</td>` : ''}</tr>`).join('')}</tbody></table></div>`);
}

// ─── 第 83 輪 F82-1：季報卡 EPS 柱圖下加一行（F.adj = [[季別, 股數倍數；null = 無法確認], ...]，只寫圖上有的季別；renderFin 不改）───
function renderAdj(F, B, pn) {
  const A = F.adj.filter(a => a[0] >= F.q[0][0]), m = A.filter(a => a[1] != null), x = A.find(a => a[1] == null);
  const t = [m.length ? m.map(a => `${qName(a[0])} 起股數變為 ${fmt(a[1], 2)} 倍`).join('；') + `（配股、面額變更或減資）：之前各季 EPS 已換成${pn ? ` ${qName(F.q[F.q.length - 1][0])} 的` : '最新'}股數，和公司當時公告的數字不同` : '',
    x ? `${qName(x[0])} 的單季 EPS 和淨利正負相反（可能是股數變動），這一季與之前各季的 EPS 不顯示` : '',
    B && B.bvp != null && A.some(a => a[0] > B.q - 100) ? '每股淨值沒有換算，不能直接和去年同季比較' : ''].filter(Boolean).join('；');
  if (t) [...document.querySelectorAll('#finBox .fin-bars')].pop().insertAdjacentHTML('afterend', `<div class="small val-note">${t}</div>`);
}

const kMode = () => ['日', '週', '月'].find(m => m === localStore('kmode')) || '日';   // QA158-4：存的值不認得就當作日

// ─── 第 219 輪 C218-1（R1242）：季底之後股數才變多（面額變更、分割），季報卡的每股數字還是變更前的單位 ───
// 用官方淨值比驗證：收盤 ÷ 淨值比 ≈ 每股淨值 ÷ 倍數才寫；財報已經追溯調整、官方還沒換算、沒有淨值比的都不寫
const parNote = (F, B, ev, fund, P) => {
  const y = Math.floor(F.q[F.q.length - 1][0] / 100), end = y + '-' + ['', '03-31', '06-30', '09-30', '12-31'][F.q[F.q.length - 1][0] % 100];
  const e = (ev || []).find(e => e.t === '調' && e.d > end && e.p > e.r * 1.5), i = e && fund?.pb ? P.d.indexOf(fund.date) : -1;
  if (!(i >= 0) || fund.date < e.d || P.c[i] == null || !(B?.bv > 0) || B.q !== F.q[F.q.length - 1][0]) return '';
  const r = e.p / e.r, k = Math.abs(r / Math.round(r) - 1) < 0.02 ? Math.round(r) : +r.toFixed(2);
  return Math.abs(P.c[i] / fund.pb * k / B.bv - 1) > 0.1 ? '' : `${e.d.replaceAll('-', '/')} 推測面額變更，1 股變 ${k} 股；本卡的 EPS、每股淨值還是變更前的每股，不能直接和現在的股價比。` +
    `換成目前的每股：${F.e4 != null ? `近 4 季 EPS 約 ${fmt(F.e4 / k, 2)} 元、` : ''}每股淨值約 ${fmt(B.bv / k, 2)} 元`;
};

// ─── 第 158 輪 H158-2（R934～R936）：沒有換算 EPS 的減資（多半是現金減資）接在股本變動那一行後面；沒有那一行就自己一行 ───
// 每股淨值從哪一季起變成減資後：事件那一季的上一季已經跳升（至少到股數倍數的一半）就是上一季（季底後才恢復交易），否則是事件那一季。落在去年同季之後、本季以前才寫
function renderCut(F, B, T, ev) {
  if (!B?.bvp || (F.adj || []).some(a => a[1] != null && a[0] > B.q - 100)) return;    // 已有「每股淨值沒有換算」那一句
  const bv = k => T?.bv[T.q.indexOf(k)], pre = k => k % 100 === 1 ? k - 97 : k - 1;
  let at;
  let ep;                                                                        // 第 170 輪 U169-A3（R1004）：事件前一季的每股淨值已反映時，那一季的 EPS 多半還是減資前的股數（12 檔裡 1 檔已換算：8176），另外寫一句
  const e = (ev || []).findLast(e => { if (e.t !== '減' && !(e.t === '調' && e.r > e.p)) return false;
    const k = +e.d.slice(0, 4) * 100 + Math.ceil(e.d.slice(5, 7) / 3); at = bv(pre(k)) / bv(pre(pre(k))) >= Math.sqrt(e.r / e.p) ? pre(k) : k; ep = pre(k);
    return at > B.q - 100 && at <= B.q; });
  if (!e) return;
  const had = (F.adj || []).some(a => a[1] != null && a[0] >= pre(+e.d.slice(0, 4) * 100 + Math.ceil(e.d.slice(5, 7) / 3)));   // QA158-1：同一次減資的 EPS 已換算，只有每股淨值沒有
  const t = `${e.d.replaceAll('-', '/')} ${EV_LABEL[e.t]}，股數減少：${qName(pre(at))} 以前各季的${had ? '' : ' EPS 與'}每股淨值沒有換算${had || at !== ep ? '' : `；${qName(at)} 的每股淨值已用減少後的股數，EPS 可能還是減少前的股數`}，不能直接和現在比較`;
  const b = [...document.querySelectorAll('#finBox .fin-bars')].pop(), n = b.nextElementSibling;
  if (F.adj && n?.classList.contains('val-note')) n.append('；' + t); else b.insertAdjacentHTML('afterend', `<div class="small val-note">${t}</div>`);
}

// ─── 第 145 輪 F145-26：最近一季季報營收和三個月月營收合計差 1 億以上、而且差到季報營收的一半以上時加一行（2425）；兩個都是官方值，原因沒有查證，只寫數字 ───
function renderGap(F, rows) {
  const L = F.q.at(-1), y = Math.floor(L[0] / 100), m0 = L[0] % 100 * 3, M = rows.filter(r => r[0] === y && r[1] > m0 - 3 && r[1] <= m0 && r[2] != null), s = M.reduce((a, r) => a + r[2], 0), g = Math.abs(s - L[5]);
  if (L[5] == null || M.length < 3 || g < 1e5 || g < Math.abs(L[5]) / 2) return;
  [...document.querySelectorAll('#finBox .fin-bars')].pop().insertAdjacentHTML('afterend', `<div class="small val-note">${qName(L[0])} 季報營收 ${fmt(L[5] / 1e5, 2)} 億，和三個月的月營收合計 ${fmt(s / 1e5, 2)} 億差很多；${L[0] % 100 === 1 ? '兩個都是官方值' : '單季是本季累計減上一季累計' + (L[5] < 0 ? '，累計比上一季少時會是負數' : '')}</div>`);
}

// ─── 第 208 輪：季報的比較基礎不同時的提醒，只寫數字，不寫原因（沒有查證）───
// B208-1（R1204）：金融、保險等業別，官方公布的去年累計營收和本站收錄的去年各月原始合計差 1% 以上 → 去年的數字重編過，本站的去年 EPS 是當時申報的
// B208-3（R1206）：近 4 季營收和同一段 12 個月的月營收，增減方向相反、相差 5 個百分點以上（季報前後計算範圍不同，累計相減會混在一起）
function renderBase(F, rows) {
  const k = F.q.at(-1)[0], Y = Math.floor(k / 100), put = (el, t) => el.insertAdjacentHTML('afterend', `<div class="small val-note">${t}</div>`), sum = R => R.reduce((a, r) => a + r[2], 0);
  const re = Y => { const R = rows.filter(r => r[0] === Y).at(-1), P = R ? rows.filter(r => r[0] === Y - 1 && r[1] <= R[1] && r[2] != null) : [], s = sum(P); return F.t !== 'ci' && R?.[8] > 0 && s > 0 && P.length === R[1] && Math.abs(R[8] / s - 1) >= .01 && [Y - 1, R[1], R[8], s]; };
  const b0 = re(Y), h = b0 || k % 100 < 4 && re(Y - 1);   // 第 244 輪 R1333：今年和去年都是新的，但前 3 季時近 4 季的「一年前」還有前年的季
  if (h) put([...document.querySelectorAll('#finBox .fin-bars')].pop(), `${h[0]} 年的數字可能重編過：${h[0]} 年 1～${h[1]} 月累計營收，官方現在公布 ${fmt(h[2] / 1e5, 1)} 億，當時各月合計 ${fmt(h[3] / 1e5, 1)} 億。本站的 ${h[0]} 年 EPS 是當時申報的，${b0 ? '年增和' : '近 4 季的'}「一年前」只能參考`);
  const T = $('#finBox .y4')?.closest('.tbl-wrap'), [a, b] = F.y4 || [], n = Y * 12 + k % 100 * 3, M = i => rows.filter(r => { const m = r[0] * 12 + r[1]; return r[2] != null && m > n - 12 * (i + 1) && m <= n - 12 * i; }), A = M(0), B = M(1), x = sum(A), y = sum(B);
  if (T && b && b[0] > 0 && y > 0 && A.length === 12 && B.length === 12 && (a[0] - b[0]) * (x - y) < 0 && Math.abs(a[0] / b[0] - x / y) >= .05)
    put(T, `近 4 季營收比前 4 季 ${sgn((a[0] / b[0] - 1) * 100, 1)}%，同一段時間的月營收合計卻是 ${sgn((x / y - 1) * 100, 1)}%：季報前後的計算範圍可能不同，這張表的增減只能參考`);
}

// ─── 第 63 輪 F63-3：第 52 輪 3 格之下加近 8 季走勢柱（T = 匯出的 bt，和 fin.q 逐季對齊；renderFin、renderBs 不改）───
function renderBt(T, F, B) {
  const Q = T.q ? T.q.map(k => [k]) : F.q, n = Q.length, ok = a => Array.isArray(a) && a.length === n, box = $('#finBox > .metrics.bs');
  if (B.q !== Q[n - 1][0] || !box || n < 2 || !ok(T.bv) || (T.roe && !ok(T.roe)) || (T.dr && !ok(T.dr)) || ![T.roe, T.dr, T.bv].some(a => a && a.some(isNum))) return;
  const opts = [['roe', 'ROE'], ['dr', '負債比'], ['bv', '每股淨值']].filter(([k]) => T[k]);   // 第 77 輪：金融、保險等業別沒有 dr
  const saved = localStore('btV', opts[0][0]), cur = opts.some(o => o[0] === saved) ? saved : opts[0][0];   // 不適用的值不覆寫
  const title = k => k === 'roe' ? `近 ${n} 季 ROE（%，每一季都是往前 4 季的淨利）` : k === 'dr' ? `近 ${n} 季負債比（%，季底）`
    : `近 ${n} 季每股淨值（元，季底；配股、面額變更、減資以前的季別沒有換算）`;
  const bars = k => { const A = T[k], v = A.filter(isNum), mx = Math.max(0, ...v), mn = Math.min(0, ...v), span = mx - mn || 1, H = 80;
    const lb = { roe: 'ROE（近 4 季）', dr: '負債比 ', bv: '每股淨值 ' }[k], tv = e => e == null ? '--' : k === 'bv' ? fmt(e, 2) + ' 元' : fmt(e, 1) + '%';
    return A.map((e, i) => { const top = (mx - Math.max(e ?? 0, 0)) / span * H, h = e == null ? 0 : Math.max(Math.abs(e) / span * H, 1);
      return `<div class="fb" title="${qName(Q[i][0])} ${lb}${tv(e)}"><div class="fb-v num">${e == null ? '--' : fmt(e, Math.abs(e) >= 100 ? 0 : 1)}</div>` +
        `<div class="fb-a" style="height:${H}px"><b style="top:${mx / span * H}px"></b><i style="top:${top}px;height:${h}px"></i></div><div class="fb-l">${qShort(Q[i][0])}</div></div>`; }).join(''); };
  const S = n > 8;   // 第 78 輪 F78-1：超過 8 季時柱區最窄 420px（12 根每根約 31px），放不下就左右滑動；靠 app.css 的 .bt-s 預設停在最新一季
  const short = '灰柱只表示數值大小，不比較增減；「--」= 該季沒有資料或無法計算';
  const full = '柱是最近 12 個季別中有資產負債表的各季（畫面寬度不足時一次只看得到較近的幾季，左右滑動可看更早的季別；下方單季 EPS 柱固定是近 8 季），每一根是該季的數字（100 以上或 −100 以下時柱上只寫整數），高度從 0 起算，負值往下畫。ROE（近 4 季）的算法和上方 ROE 格相同：近 4 季歸屬母公司業主的淨利 ÷ 一年前同季底與本季底權益的平均；相鄰兩季共用 3 季的淨利，柱的變化會比單季數字平緩，不是單季年化。' +
    '負債比 = 季底負債總計 ÷ 資產總計；每股淨值是公開資訊觀測站資產負債表彙總的「每股參考淨值」。第 2 季季底常有股東會已通過、尚未發放的現金股利列在負債，所以第 2 季的負債比常較高、每股淨值常較低。' +
    '「--」：該季沒有資產負債表資料，或 ROE 缺一年前同季的權益、近 4 季淨利缺季、平均權益 ≤ 0。季報從 2023 年第 1 季起收錄、資產負債表從 2022 年第 4 季起收錄（2022 年第 4 季只用於 2023 年第 4 季 ROE 的一年前同季權益）。負債比只計算一般業。';
  box.insertAdjacentHTML('afterend', `<div class="bt-box" style="margin-top:8px"><div class="ch-label">${opts.length > 1 ? segHTML('btSeg', opts, cur) : ''}<span id="btT">${title(cur)}</span>${S ? '<span class="bt-h">← 左右滑動看更早的季別</span>' : ''}</div>` +
    `${S ? '<div class="bt-s">' : ''}<div class="fin-bars" id="btBars">${bars(cur)}</div>${S ? '</div>' : ''}<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div></div>`);
  if (opts.length > 1) onSeg('btSeg', v => { localStore('btV', null, v); document.querySelectorAll('#btSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v));
    $('#btT').innerHTML = title(v); $('#btBars').innerHTML = bars(v); });
}

// ─── 第 112 輪 F109-6：單季 EPS 柱圖加切換（毛利率、營益率、稅後淨利率都是匯出端算好的單季 %，和上方各格同一份；沒有任何數字的不列；renderFin 不改）───
function renderMargin(F) {
  const opts = [['gm', '毛利率', F.q.map(r => r[3]), '營業毛利'], ['om', '營益率', F.q.map(r => r[4]), '營業利益'], ['nm', '稅後淨利率', F.nm || [], '歸屬母公司業主的淨利']].filter(o => o[2].some(isNum));
  if (!opts.length) return;                                               // 金控、銀行等沒有三率的業別
  const T = $('#finBox > .ch-label'), B = $('#finBox > .fin-bars'), eps = [T.innerHTML, B.innerHTML], H = 110, big = e => Math.abs(e) >= 999.5;   // 999.5 起柱上會進位成 1,000
  const draw = v => {
    const o = opts.find(x => x[0] === v);
    if (!o) { [$('#finT').innerHTML, B.innerHTML] = eps; return; }
    const [, name, A, num] = o, xs = A.filter(isNum), mx = Math.max(0, ...xs), mn = Math.min(0, ...xs), span = mx - mn || 1;
    $('#finT').textContent = `近 ${A.length} 季單季${name}（%，單季${num} ÷ 單季營收）；灰柱只表示數值大小，「--」= 沒有資料或無法計算${xs.some(big) ? `；「>999」「<-999」= 超過 ±999%（多半是該季營收很小${v === 'nm' ? '，或業外損益很大' : ''}）；柱高照原數字，其他季的柱會很矮，請看柱上的數字` : ''}`;
    B.innerHTML = A.map((e, i) => { const k = F.q[i][0], h = e == null ? 0 : Math.max(Math.abs(e) / span * H, 1);
      return `<div class="fb" title="${qName(k)} 單季${name} ${e == null ? '--' : fmt(e, 1) + '%'}"><div class="fb-v num"${big(e) ? ' style="overflow:visible"' : ''}>${e == null ? '--' : big(e) ? (e > 0 ? '&gt;999' : '&lt;-999') : fmt(e, Math.abs(e) < 100 ? 1 : 0)}</div>` +
        `<div class="fb-a" style="height:${H}px"><b style="top:${mx / span * H}px"></b><i style="top:${(mx - Math.max(e ?? 0, 0)) / span * H}px;height:${h}px"></i></div><div class="fb-l">${qShort(k)}</div></div>`; }).join('');
  };
  const saved = localStore('finV', 'eps'), cur = opts.some(o => o[0] === saved) ? saved : 'eps';   // 這檔沒有的選項先看 EPS，不覆寫
  T.innerHTML = `${segHTML('finSeg', [['eps', 'EPS'], ...opts], cur)}<span id="finT"></span>`;
  draw(cur);
  onSeg('finSeg', v => { localStore('finV', null, v); document.querySelectorAll('#finSeg button').forEach(b => b.classList.toggle('on', b.dataset.v === v)); draw(v); });
}

function renderRevenue(rows) {
  const box = $('#revBox');
  if (!rows.length) { box.innerHTML = '<div class="empty">沒有月營收資料</div>'; return; }
  const ym = r => `${r[0]}/${String(r[1]).padStart(2, '0')}`;
  const amt = v => v == null ? '--' : v < 0 ? (v > -500 ? '> -0.01' : '-' + amt(-v)) : v === 0 ? '0' : v < 500 ? '< 0.01'   // 第 95 輪 R476、R477：負數用絕對值決定小數位；0 寫「0」；0 < |值| < 500 千元寫「< 0.01」／「> -0.01」
    : fmt(v / 1e5, v >= 9995e3 ? 0 : v >= 99500 ? 1 : 2);   // 千元 → 億；第 94 輪 R475：小數位依四捨五入後的值（≥ 100 億 0 位、≥ 1.0 億 1 位）
  const pc = v => `<td class="num ${cls(v)}">${v == null ? '--' : sgn(v) + '%'}</td>`;
  // 檢視切換：今年 vs 去年同期（預設）／近 36 個月；切換時只重畫營收這一塊
  const view = localStore('revView', 'yoy') === '36' ? '36' : 'yoy';
  $('#revSegBox').innerHTML = segHTML('revSeg', [['yoy', '今年 vs 去年'], ['36', '近 36 個月']], view);
  onSeg('revSeg', v => { localStore('revView', null, v); if (window.Plotly) Plotly.purge('revC'); renderRevenue(rows); });
  if (view === 'yoy') return renderRevenueYoY(rows, amt, pc);
  const oi = rows.findIndex(r => r[7] != null);   // 第 168 輪 R993：從哪個月起有官方累計
  box.innerHTML = `<div class="muted small">柱：營收（億），紅／綠 = 年增正／負；線：累計年增（%，右軸）</div>
    <div id="revC" style="height:220px"></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>年月</th><th>營收（億）</th><th>月增</th><th>年增</th><th>累計年增</th></tr></thead><tbody>` +
    rows.slice(-12).reverse().map(r => `<tr><td>${ym(r)}</td>
      <td class="num">${amt(r[2])}${r[6] ? `<span class="hi" title="近 ${r[6]} 年新高">★</span>` : ''}</td>${pc(r[3])}${pc(r[4])}${pc(r[5])}</tr>`).join('') +
    `</tbody></table></div>
    <div class="muted small" style="margin-top:6px">★ 近 N 年新高：營收高於之前所有月份（N 依資料涵蓋年數計算）。${oi < 0 ? '' : `累計年增從 ${ym(rows[oi])} 起用官方公布的累計營收計算；沒有收錄官方累計的月份由本站各月營收加總，兩種算法在公司重編過營收時可能差很多，前後月份不宜直接比較。加總時，`}公司重編過去年營收的月份，累計年增用官方年增反推去年營收，無法反推時寫「--」。累計年增 = 當年 1 月至該月合計 ÷ 去年同期 − 1，去年同期合計是 0 或負數時寫「--」。去年同月營收很小時，年增會非常大；去年同月是負數時，官方以去年的絕對值當分母，今年比去年多就是正值；去年同月是 0 時沒有年增，寫「--」。</div>`;
  drawRevenue(rows.slice(-36), ym);
}

// 今年 vs 去年同期：圖是最新資料的年度對照去年（去年畫滿 12 個月當參考），累計只算當年 1～M 月、兩年都有資料的同期月份。第 126 輪 R600：表格全年固定列最近 12 個月，各和去年同月比
function renderRevenueYoY(rows, amt, pc) {
  const last = rows.at(-1), Y = last[0], M = last[1];
  const by = new Map(rows.map(r => [r[0] * 12 + r[1], r]));
  const cur = m => by.get(Y * 12 + m), prev = m => by.get((Y - 1) * 12 + m);   // m ≤ 0 是前一年的月份（0 = 12 月）
  const months = Array.from({ length: M }, (_, i) => i + 1);
  const list = Array.from({ length: 12 }, (_, i) => M - i).filter(m => Y * 12 + m >= rows[0][0] * 12 + rows[0][1]);   // 新到舊；第一筆資料之前的月份不列
  const both = months.filter(m => cur(m) && prev(m));
  // 第 84 輪 F82-3：年增是官方公布值；和用表上兩年營收算的差 5 個百分點以上時標「官方」。F82-5：沒有同期月份時不寫 0.00
  const off = m => cur(m)?.[4] != null && prev(m)?.[2] && Math.abs(cur(m)[4] - (cur(m)[2] - prev(m)[2]) / Math.abs(prev(m)[2]) * 100) >= 5;   // 去年是負數時除以絕對值
  // 第 158 輪 H158-1（R931～R933）：去年營收經公司重編的月份用官方年增反推，算法同 export.py 的 rev_prev；當月 ≤ 0、年增超過 100% 或接近 −100% 時不反推（null），累計寫「--」
  const base = m => !off(m) ? prev(m)[2] : cur(m)[2] > 0 && cur(m)[4] > -99 && cur(m)[4] <= 100 ? cur(m)[2] / (1 + cur(m)[4] / 100) : null;
  const ofc = last[7] != null, sum = f => both.reduce((a, m) => a + f(m)[2], 0);   // 第 168 輪 R994：最新月份有官方累計（列尾兩欄：累計、去年累計）就用官方值
  const re = !ofc && both.some(off), sc = ofc ? last[7] : sum(cur), sp = ofc ? last[8] : both.some(m => base(m) == null) ? null : both.reduce((a, m) => a + base(m), 0);
  const cy = sp > 0 ? (sc / sp - 1) * 100 : null;
  const mom = m => cur(m)?.[3] ?? null, mt = m => `<span class="rv-m">月增 ${mom(m) == null ? '--' : sgn(mom(m)) + '%'}</span></td>`;   // 第 87 輪 F87-2（R428）：月增是官方值，1024 一欄、手機在年增下方小字
  const yoy = m => pc(cur(m)?.[4] ?? null).replace('</td>', (off(m) ? '<span class="sub2">官方</span>' : '') + mt(m));
  const none = !both.length && !ofc, dif = ofc && (amt(sc) !== amt(months.reduce((a, m) => a + (cur(m)?.[2] || 0), 0)) || amt(sp) !== amt(sum(prev)));
  const offNote = (list.some(off) ? `<div class="muted small${re || list.slice(0, 6).some(off) ? '' : ' rv-x" hidden="'}" style="margin-top:6px">標「官方」的年增是官方公布值，和用該月、去年同月營收算出的結果差 5 個百分點以上，可能是公司重編了去年的營收。` +
    (!re ? '' : sp == null ? '累計的去年同期要用重編後的數字，本站沒有收錄，也有月份無法從官方年增反推，所以寫「--」。' : '累計的去年同期，這些月份用官方年增反推，所以和表上各月相加不同。') + '</div>' : '') +
    (dif ? '<div class="muted small" style="margin-top:6px">累計與去年同期是官方公布的累計營收，和表上各月相加不同：可能是公司重編過更早月份的營收，或本站缺少某些月份。</div>' : '');
  const rng = ofc || both.length === M ? (M > 1 ? `1～${M} 月` : '1 月') : `${both.length} 個同期月份`;
  const ext = Array.from({ length: 12 - M }, (_, i) => M + 1 + i).filter(prev), rg = (a, b) => a === b ? `${a} 月` : `${a}～${b} 月`;   // 第 86 輪 D573：依去年實際有資料的月份
  const yr = M === 12 ? (months.some(prev) ? ' 全年對照' : '沒有資料') : ext.length ? ` ${rg(ext[0], ext[ext.length - 1])}只有去年，供參考` : ` ${rg(M + 1, 12)}沒有資料`;
  $('#revBox').innerHTML = `<div class="s num" style="margin-bottom:4px">${none ? `${Y} 年沒有去年同期資料，不計算累計` : `${Y} 年 ${rng}累計 <b>${amt(sc)}</b> 億，${sp == null ? '去年營收經公司重編，不計算累計年增' : `去年同期 ${amt(sp)} 億，<span class="${cls(cy)}">${cy == null ? '--' : sgn(cy) + '%'}</span>`}`}</div>
    <div id="revC" style="height:220px"></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>年月</th><th>營收（億）</th><th>去年同期（億）</th><th class="rv-c">月增</th><th>年增</th></tr></thead><tbody>` +
    list.map((m, i) => `<tr${i > 5 ? ' class="rv-x" hidden' : ''}><td>${m > 0 ? Y : Y - 1}/${String(m > 0 ? m : m + 12).padStart(2, '0')}</td><td class="num">${cur(m) ? amt(cur(m)[2]) : '--'}</td><td class="num">${prev(m) ? amt(prev(m)[2]) : '--'}</td>${pc(mom(m)).replace('<td class="', '<td class="rv-c ')}${yoy(m)}</tr>`).join('') +
    `<tr><td><b>${Y} 年累計</b>${none ? '' : `<span class="sub2">${rng}</span>`}</td><td class="num"><b>${none ? '--' : amt(sc)}</b></td><td class="num">${none ? '--' : amt(sp)}${re && sp != null ? '<span class="sub2">反推</span>' : ''}</td><td class="rv-c"></td>${pc(cy)}</tr></tbody></table></div>${list.length > 6 ? `<button class="chip" type="button" id="revMore" style="margin-top:8px">顯示全部 ${list.length} 個月</button>` : ''}${offNote}
    <div class="muted small note-dup" style="margin-top:6px">${noteHTML(`柱：${Y} 年（藍）、${Y - 1} 年（灰）同月營收`, `表格列最近 ${list.length} 個月${list.length > 6 ? '（先列 6 個月）' : ''}，各和去年同月比，最後一列是 ${Y} 年的累計。柱：${Y} 年（藍）與 ${Y - 1} 年（灰）同月營收；去年${yr}。年增是官方公布值，一般等於該月 ÷ 去年同月 − 1；${ofc ? '累計是官方公布的 1 月至該月累計營收。月增是' : '累計只算兩年都有資料的月份。月增是'}和上個月比較的官方公布值，1、2 月常受農曆年假期影響。去年同月營收很小時，年增會非常大；去年同月是負數時，官方以去年的絕對值當分母，今年比去年多就是正值；去年同月是 0 時沒有年增，寫「--」。`)}</div>`;
  $('#revMore')?.addEventListener('click', e => { document.querySelectorAll('#revBox .rv-x').forEach(r => { r.hidden = false; }); e.currentTarget.remove(); });   // 第 228 輪 C227-3（R1267）
  if (!window.Plotly) return window.libWait?.('libPlotly', '#revC', () => renderRevenueYoY(rows, amt, pc));
  const x = Array.from({ length: 12 }, (_, i) => `${i + 1}月`), text2 = css('--text2'), grid = css('--border');
  const ys = y => x.map((_, i) => { const r = by.get(y * 12 + i + 1); return r ? r[2] / 1e5 : null; });
  Plotly.newPlot('revC', [
    { type: 'bar', x, y: ys(Y - 1), name: `${Y - 1}`, marker: { color: text2, opacity: 0.55 }, hovertemplate: `${Y - 1} %{y:,.2f} 億<extra></extra>` },
    { type: 'bar', x, y: ys(Y), name: `${Y}`, marker: { color: '#378ADD' }, hovertemplate: `${Y} %{y:,.2f} 億<extra></extra>` },
  ], {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: { size: 10, color: text2 },
    margin: { l: 44, r: 8, t: 24, b: 28 }, barmode: 'group', bargap: 0.25, hovermode: 'x unified', dragmode: false,
    showlegend: true, legend: { orientation: 'h', x: 0, y: 1.15 },
    hoverlabel: { bgcolor: css('--card2'), bordercolor: css('--border2'), font: { color: css('--text') } },   // 第 166 輪 C163-1（R970）：沒指定時是白底，深色模式看不清楚
    xaxis: { type: 'category', fixedrange: true, tickangle: 0, tickvals: x.map((_, i) => i + 0.01), ticktext: x.map((s, i) => i ? String(i + 1) : s) },   // 第 199 輪 B199-1（R1171）：手機的月份不轉直。刻度偏 0.01 是因為和月份完全重合時，提示框標題會跟著變成「10」（QA199-1）
    yaxis: { gridcolor: grid, fixedrange: true, rangemode: 'tozero' },
  }, { responsive: true, displayModeBar: false });
}

function drawRevenue(rows, ym) {
  if (!window.Plotly) return window.libWait?.('libPlotly', '#revC', () => drawRevenue(rows, ym));
  const x = rows.map(ym), text2 = css('--text2'), grid = css('--border'), jan = x.filter(s => /\/01$/.test(s));   // 第 199 輪 B199-1（R1171）：只標每年 1 月，手機才放得下；不到兩個 1 月時每 6 個月標一次
  Plotly.newPlot('revC', [
    { type: 'bar', x, y: rows.map(r => r[2] / 1e5), name: '營收',
      marker: { color: rows.map(r => css(r[4] == null ? '--flat' : r[4] >= 0 ? '--up' : '--dn')) },
      hovertemplate: '營收 %{y:,.2f} 億<extra></extra>' },
    { type: 'scatter', mode: 'lines+markers', x, y: rows.map(r => r[5]), yaxis: 'y2', name: '累計年增',
      line: { color: '#378ADD', width: 2 }, marker: { size: 4 }, connectgaps: false,
      // Plotly 的 d3-format 不支援 +.2f，正負號改用 sgn() 先格式化
      customdata: rows.map(r => r[5] == null ? '--' : sgn(r[5]) + '%'),
      hovertemplate: '累計年增 %{customdata}<extra></extra>' },
  ], {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)', font: { size: 10, color: text2 },
    margin: { l: 44, r: 48, t: 8, b: 28 }, showlegend: false, hovermode: 'x unified', hoverdistance: 1, dragmode: false,
    hoverlabel: { bgcolor: css('--card2'), bordercolor: css('--border2'), font: { color: css('--text') } },
    xaxis: { type: 'category', tickangle: 0, tickvals: jan[1] ? jan : x.filter((_, i) => i % 6 === 0), fixedrange: true },
    yaxis: { gridcolor: grid, fixedrange: true, rangemode: 'tozero' },
    yaxis2: { overlaying: 'y', side: 'right', ticksuffix: '%', showgrid: false, zeroline: true, zerolinecolor: grid, fixedrange: true },
  }, { responsive: true, displayModeBar: false });
}
