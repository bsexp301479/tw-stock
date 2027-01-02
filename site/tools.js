// 台股資金流 第 34 輪：試算工具 #/tools/dt 交易成本（含當沖、漲跌停）、#/tools/cp 複利、#/tools/pl 股票質借；第 39 輪 #/tools/dv 除權息；第 41 輪 #/tools/ac 平均成本。
// 只在瀏覽器計算；網址帶 ?c=代號 時只讀同站 data/（loadStock，個股頁看過的不再請求）。
// 共用 app.js 的 $、esc、fmt、pfmt、md、segHTML、onSeg、pageTabsHTML、localStore、loadStock
'use strict';

// 規則常數（查證 2026-11-19，編號見 docs/iterations/34/01-analyst.md）。期限到了只提醒、不自動改稅率（D48 = A）
const TL_RULES = {
  fee: 1425,                                                       // R1 手續費率 0.1425%（百萬分之 1425），元以下捨去
  minFee: 20,                                                      // R2 每筆最低 20 元（各券商不同，可改）
  tax: { s: [30], dt: [15, '2027-12-31'], e: [10], b: [0, '2036-12-31'], d: [10] }, act: '2027-01-01',   // 萬分之：R3 股票 0.3%、R4 現股當沖 0.15%、R3／R5 ETF 0.1%、R6 債券 ETF 停徵（act = 主動式起日，2026-12-22 三讀，第 123 輪）、d 存託憑證 0.1%
  limit: 10,                                                       // R9 漲跌幅 10%
  pl: { cap: 60, call: 130, back: 166, term: 183, max: 548 },      // P3 成數上限、P9 追繳 130%／補繳至 166%、P2 每次 6 個月（續借 2 次）
};
const TL_TABS = [['dt', '交易成本'], ['ac', '平均成本'], ['cp', '複利'], ['pl', '股票質借'], ['dv', '除權息']];

// R7 升降單位（分）：股票六級、ETF 二級（e 為 true）。≥ 1,000 元改 1 元的新制尚未生效（D49 = A）
const tlTick = (p, e) => e ? (p < 5000 ? 1 : 5) : p < 1000 ? 1 : p < 5000 ? 5 : p < 10000 ? 10 : p < 50000 ? 50 : p < 100000 ? 100 : 500;
const tlNext = (p, e) => p + tlTick(p, e), tlPrev = (p, e) => p - tlTick(p - 1, e);   // 上一檔、下一檔（往下跨級距用下方級距）
const tlPx = (p, e) => { const t = tlTick(p, e); return fmt(p / 100, t < 10 ? 2 : t < 100 ? 1 : 0); };   // 依升降單位的小數位
// R9 漲跌停：參考價 × 1.1 依「漲停價所在級距」捨去、× 0.9 依「跌停價所在級距」進位（本站歷史日線實證，例：參考價 108 → 跌停 97.2）
function tlLimit(r, e) {
  const u = Math.floor(r * (100 + TL_RULES.limit) / 100), d = Math.ceil(r * (100 - TL_RULES.limit) / 100), t = tlTick(d, e);
  return [u - u % tlTick(u, e), d % t ? d - d % t + t : d];
}
// 第 271 輪 A271-1（R1391）、第 272 輪 QA271-1（R1396）：最近一則「自○年○月○日起暫停／恢復交易」的公告 → ['暫停'|'恢復', 生效日]；其他 → null（mn.r 由新到舊）
// 生效日 = 下一個交易日 nd，或暫停後還沒有成交（lt = 最後成交日；公告多半隔天才收得到，暫停當晚才寫得出來）
function haltMn(mn, nd, lt) {
  for (const r of mn?.r || []) {
    const m = r[2].replace(/\s/g, '').match(/自(\d+)年(\d+)月(\d+)日起(暫停|恢復)交易/);
    if (!m) continue;
    const d = `${+m[1] + 1911}-${m[2].padStart(2, '0')}-${m[3].padStart(2, '0')}`;
    return d === nd || m[4] === '暫停' && lt && d > lt && d < nd ? [m[4], d] : null;
  }
  return null;
}
const haltTxt = ([, d], nd) => d === nd ? `下一交易日 ${md(d)} 暫停交易，恢復日看公告` : `${md(d)} 起暫停交易，恢復的公告多半隔天才收得到`;
// 第 164 輪 U163-B2（R956、R957）：上市（櫃）第幾個交易日，0 = 不是新上市；個股頁首與交易成本頁共用。D 日線日期、l 上市日、e ETF。沒有上市日的股票，日線不到 5 筆就當作新上市（公司資料比日線晚幾天）
const tlNewDay = (D, l, e) => (l ? D[0] >= l && Date.parse(D[0]) - Date.parse(l) < 15 * 864e5 : !e && D.length < 5) ? D.length : 0;

// 金額一律用「分」的整數；手續費、證交稅為元（BigInt 避免大金額超過浮點精度）。dz 折扣（千分之，6 折 = 600）
const tlFee = (a, dz, min) => Math.max(min, Number(BigInt(a) * BigInt(TL_RULES.fee * dz) / 100000000000n));
function tlTax(k, dt, today) {
  const [r, until] = TL_RULES.tax[k === 's' && dt ? 'dt' : k];
  return { r, until, over: !!until && today > until };
}
// 第 127 輪 F124-6（R616）：外幣計價的 ETF（代號 K、C 結尾；資料沒有幣別欄位）。持股列出但不併入合計，手續費不套最低金額
const tlFx = (c, e) => !!e && /[KC]$/.test(c);
// 一筆交易：b 買價、s 賣價（分），n 股數，k 商品（s 股票、e ETF、b 債券 ETF、d 存託憑證），dt 現股當沖，min 最低手續費；net 淨損益（分）
function tlTrade(o) {
  const ba = o.b * o.n, sa = o.s * o.n, bf = tlFee(ba, o.dz, o.min), sf = tlFee(sa, o.dz, o.min), t = tlTax(o.k, o.dt, o.today);
  const tax = Number(BigInt(sa) * BigInt(t.r) / 1000000n);
  return { ba, sa, bf, sf, tax, t, net: sa - ba - (bf + sf + tax) * 100 };
}
// 損益兩平（Q34-1）：先買後賣從買價逐檔往上、先賣後買（rev）從賣價逐檔往下，第一個淨損益 ≥ 0 的價位；最多 2,000 檔
function tlBreak(o) {
  const e = 'eb'.includes(o.k), f = TL_RULES.fee * o.dz / 1e9, t = tlTax(o.k, o.dt, o.today).r / 1e4, p0 = o.rev ? o.s : o.b;
  const th = o.rev ? p0 * (1 - f - t) / (1 + f) : p0 * (1 + f) / (1 - f - t);   // 理論值（不計最低手續費與捨去）
  for (let i = 0, p = p0; i <= 2000 && p > 0; i++, p = o.rev ? tlPrev(p, e) : tlNext(p, e)) {
    const net = tlTrade(Object.assign({}, o, o.rev ? { b: p } : { s: p })).net;
    if (net >= 0) return { th, p, n: i, net };
  }
  return { th, p: null };
}

// 複利：單筆 P 每年複利、每月 M 按月複利、一整年剛好長 r（第 275 輪 A275-1（R1406）：原本 r ÷ 12，一年會長得比填的多；期初投入多一個月）；y 殖利率：每年底市值 × y 為股利，當年投入的按放的月數計（第 276 輪 A276-1（R1407）：原本也拿一整年，價格 0%＋殖利率 8% 會比不計股利 8% 多 4.2%），re 再投入（併入單筆），否則累計為已領股利
function tlCompound(o) {
  const i = (1 + o.r / 100) ** (1 / 12) - 1, rows = [];
  let a = o.P, m = 0, paid = 0;
  for (let y = 1; y <= o.n; y++) {
    a *= 1 + o.r / 100;
    let w = 0;                                                                           // 當年投入還沒放到的部分（年底金額 × 沒放的月數 ÷ 12）
    for (let k = 0; k < 12; k++) { const h = o.begin ? 12 - k : 11 - k; m = o.begin ? (m + o.M) * (1 + i) : m * (1 + i) + o.M; w += o.M * (1 + i) ** h * (1 - h / 12); }
    const dv = (a + m - w) * o.y / 100;
    if (o.re) a += dv; else paid += dv;
    rows.push([y, o.P + o.M * 12 * y, a + m, paid]);
  }
  return rows;
}

// 股票質借（單檔）：p1 擔保價格（算上限）、p2 試算價格（算維持率，D57 = A），皆為分；n 股數；cap 成數 %；loan 借款（元，null = 以上限計）；
// rate 年利率（千分之一 %）；base 365／360；call 追繳門檻 %。整數運算：維持率等於門檻不算低於，追繳價無條件進位到分
function tlPledge(o) {
  const B = BigInt, n = B(o.n), call = B(o.call), max = B(o.p1) * n * B(o.cap) / 10000n;   // ⌊市值 × 成數⌋（元）
  const L = o.loan == null || B(o.loan) > max ? max : B(o.loan), id = 100000n * B(o.base);
  const r = { max: Number(max), L: Number(L), over: o.loan != null && B(o.loan) > max, I: Number((2n * L * B(o.rate) * B(o.days) + id) / (2n * id)) };   // 利息四捨五入到元
  if (!L || !o.p2) return r;
  const v = B(o.p2) * n, back = B(Math.max(TL_RULES.pl.back, o.call));                 // 試算市值（分）；補繳目標 166%（門檻改高時不低於門檻）
  Object.assign(r, { ratio: Number((200n * v + L) / (2n * L)), below: v < call * L, eq: v === call * L, pc: Number((call * L + n - 1n) / n), back: Number(back) });
  if (r.below) Object.assign(r, { add: Number((back * L - v + 99n) / 100n), repay: Number(L - v / back) });
  return r;
}

// 第 39 輪 F39-1：R25 除權息參考價（分）。P 前收（分）、C 現金股利（10^-6 元）、S 每千股配股（10^-8 股），皆 BigInt；
// 上市除息捨去、上市有配股與上櫃四捨五入到 0.01（D82-1 = A，本站官方參考價驗算）。整數運算：34.8 − 2.3 不會變成 32.4999…
function tlExRef(P, C, S, tw, U = 10000n) {                                              // U：P 換成 C 的單位要乘的倍數（C 是 10^-8 元時為 100 萬）
  const num = (P * U - C) * 10n ** 11n, den = (10n ** 11n + S) * U;
  return tw && !S ? num / den : (2n * num + den) / (2n * den);
}
// 小數字串 → BigInt（× 10^k）；空白 = 0、不合法或小數超過 k 位 = null
const tlBig = (s, k) => { const m = /^(\d{1,12})(?:\.(\d+))?$/.exec(String(s == null ? '' : s).replace(/,/g, '').trim() || '0');
  return m && (m[2] || '').length <= k ? BigInt(m[1] + (m[2] || '').padEnd(k, '0')) : null; };
const tlDec = (v, k) => { const s = v.toString().padStart(k + 1, '0'), i = s.length - k; return (s.slice(0, i) + '.' + s.slice(i)).replace(/\.?0+$/, ''); };   // BigInt（× 10^k）→ 去尾 0 的字串

// ─── 輸入與畫面 ───────────────────────────────────────────
const tlNum = (s, k = 9) => { const t = String(s == null ? '' : s).replace(/,/g, '').trim();
  return new RegExp('^-?\\d+' + (k ? '(\\.\\d{1,' + k + '})?' : '') + '$').test(t) && Math.abs(t) < 1e12 ? +t || 0 : NaN; };   // 太大的數字當作不合法；-0 當作 0（QA34-01）
const tlC = s => { const x = tlNum(s, 2); return x > 0 ? Math.round(x * 100) : NaN; };   // 價格（分）
const tlY = c => fmt(c / 100, c % 100 ? 2 : 0), tlS = (c, d) => { const t = fmt(c, d); return (c > 0 ? '+' : '') + (/^-[0.,]+$/.test(t) ? t.slice(1) : t); };   // 四捨五入後為 0 不顯示負號（QA34-01）
const tlToday = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Taipei' });   // 第 309 輪 A309-3（R1455）：台灣日期；sv-SE 的格式是 2027-12-31
const tlRow = (l, v, c = '') => `<tr><th>${l}</th><td class="num ${c}">${v}</td></tr>`;
const tlMsg = a => `<div class="tl-msg">${a.join('<br>')}</div>`;
const tlNote = a => a.filter(Boolean).map(x => `<div class="muted small tl-note">${x}</div>`).join('');
const tlIn = (k, label, v, ph = '') => `<label class="tl-f"><span>${label}</span><input data-k="${k}" inputmode="decimal" autocomplete="off" value="${esc(v)}"${ph ? ` placeholder="${esc(ph)}"` : ''}></label>`;
const tlSeg = (k, opts, v) => `<div data-g="${k}">${segHTML('tl-' + k, opts, v)}</div>`;
// D46 = B：tw.fee 只存折扣與最低手續費；壞值（非數字、負數、空字串）回到預設 10 折、20 元
function tlFeePref(raw) {
  let o = null;
  try { o = JSON.parse(raw); } catch (e) { /* 壞值當作沒有存 */ }
  const d = tlNum(o && o.d, 2), m = tlNum(o && o.m, 0);
  return { d: d > 0 && d <= 10 ? String(d) : '10', m: m >= 0 ? String(m) : String(TL_RULES.minFee) };
}
const TL = { code: undefined, info: null,
  dt: { mode: 'g', dir: 'b', k: 's', b: '', s: '', n: '1000', ref: '' },
  cp: { P: '0', M: '5000', at: 'end', r: '', n: '10', dv: '0', y: '' },
  pl: { p1: '', p2: '', q: '1', u: 'lot', cap: '60', loan: '', rate: '', days: '180', base: '365', fee: '0', call: '130' },
  dv: { mk: 'l', k: 's', p: '', c: '', s: '0', n: '1000', cost: '', y1: '' },   // 第 115 輪：填過持股時帶入股數與成本（tlHold）
  ac: { k: 's', r: '3', p0: '', n0: '', p1: '', n1: '', p2: '', n2: '', mo: '1', cur: '' } };   // 第 41 輪：列內容不存（D98 = A）；d、m 第一次顯示時取交易成本頁的值（D97 = A）

function tlTaxTxt(k, dt, t) {
  const s = k === 'b' ? '債券 ETF 停徵（至 2036/12/31；主動式自 2027/1/1 起）' : 'ed'.includes(k) ? (k === 'e' ? 'ETF' : '存託憑證') + ' 0.1%（當沖不減半）' : dt ? '股票現股當沖 0.15%（至 2027/12/31）' : '股票 0.3%';
  return '證交稅：' + s + (t.over ? `；<b class="tl-warn">${k === 'b' ? '停徵' : '減半'}期限已過，請確認最新稅率</b>` : '');
}
function tlDtOut(st, I, today) {
  const e = 'eb'.includes(st.k), dt = st.mode === 'dt', rev = dt && st.dir === 's', b = tlC(st.b), s = tlC(st.s), n = tlNum(st.n, 0), d = tlNum(st.d, 2), m = tlNum(st.m, 0);
  const p0 = rev ? s : b, ref = tlC(st.ref), msg = [];
  if (!(p0 > 0)) msg.push(`請輸入${rev ? '賣價' : '買價'}`);
  if (!(n > 0)) msg.push('請輸入股數'); else if (dt && n % 1000) msg.push('現股當沖股數須為 1,000 的倍數（零股不能當沖）');
  if (!(d > 0 && d <= 10)) msg.push('手續費折扣請填大於 0、最多 10 的折數，小數最多 2 位（不打折為 10）');
  if (!(m >= 0)) msg.push('最低手續費請輸入 0 以上的整數');
  const p1 = rev ? 'b' : 's'; if (String(st[p1] || '').trim() && !(tlC(st[p1]) > 0)) msg.push(`${rev ? '買' : '賣'}價請填大於 0 的數字（小數最多 2 位），或留空`);   // QA152-3
  const t = tlTax(st.k, dt, today), rules = tlNote([tlTaxTxt(st.k, dt, t),
    `手續費：成交金額 × 0.1425% × ${d > 0 && d <= 10 ? pfmt(d) : '--'} 折${d > 0 && d < 10 ? '（以退還後計）' : ''}，元以下捨去，每筆最低 ${m >= 0 ? fmt(m) : '--'} 元`,
    !dt && n > 0 && n % 1000 && m === TL_RULES.minFee ? '零股多數券商每筆最低 1 元，可在「最低手續費」改' : '',   // 第 38 輪 D72 = A：只提示、不改值
    dt ? '當沖需符合券商資格；處置、全額交割股可能不能當沖。' + (rev ? '先賣後買須當日收盤前買回。' : '') : '']);
  if (msg.length) return tlMsg(msg) + rules;
  const o = { b, s, n, dz: Math.round(d * 100), min: m, k: st.k, dt, rev, today }, rd = I && I.d && I.c != null && ref === tlC(String(I.c)), why = rd && I.why || '', lim = ref > 0 && !why && !(I && I.lr) ? tlLimit(ref, e) : null, out = [];   // QA34-03：rd = 帶入的收盤是下一交易日的參考價；第 164 輪 U163-B2（R956）：why = 不能用收盤算的原因，改過參考價就照算
  let rows = '';
  if ((rev ? b : s) > 0) {
    const r = tlTrade(o);
    rows = tlRow('買方金額', tlY(r.ba)) + tlRow('買方手續費', fmt(r.bf)) + tlRow('賣方金額', tlY(r.sa)) + tlRow('賣方手續費', fmt(r.sf)) +
      tlRow('證交稅', fmt(r.tax)) + (dt ? '' : tlRow('賣方實收', tlY(r.sa - (r.sf + r.tax) * 100) + ' 元')) +   // 第 164 輪 U163-B3（R958）：當沖買賣相抵，不寫
      tlRow('淨損益', tlS(r.net / 100, r.net % 100 ? 2 : 0) + ' 元', cls(r.net)) + tlRow('報酬率（÷ 買方金額）', tlS(r.net / r.ba * 100, 2) + '%', cls(r.net));
  }
  else if (!dt) { const a = b * n, f = tlFee(a, o.dz, m); rows = tlRow('買方應付', tlY(a + f * 100) + ` 元<br><span class="small">含手續費 ${fmt(f)} 元</span>`); }   // 第 152 輪 A148-2（R848）：還沒填賣價時先寫一共要付多少；當沖買賣相抵，不寫
  const tk = tlTick(p0, e), pn = rev ? '賣價' : '買價';
  if (p0 % tk) out.push(`${pn} ${pfmt(p0 / 100)} 不在升降單位上（每檔 ${pfmt(tk / 100)} 元），無法算兩平`);
  else {
    const be = tlBreak(o);
    rows += tlRow(`損益兩平價（理論）`, fmt(be.th / 100, 2)) + (be.p == null ? tlRow('損益兩平價（可成交）', rev ? '無法打平' : '2,000 檔內仍未打平')
      : tlRow(rev ? '兩平買價上限（可成交）' : '損益兩平價（可成交）', `<b class="tl-big">${tlPx(be.p, e)}</b>`) + tlRow(rev ? '需下跌' : '需上漲', `${be.n} 檔`) +
        tlRow('以此價成交淨損益', tlS(be.net / 100, be.net % 100 ? 2 : 0) + ' 元', cls(be.net)));
    if (be.p != null && dt && lim && (rev ? be.p < lim[1] : be.p > lim[0])) out.push(`兩平價${rev ? '低於跌停' : '高於漲停'}，當日無法以此價成交`);
  }
  if (lim) {
    out.push(`${rd ? '下一交易日' : ''}漲停 ${tlPx(lim[0], e)}、跌停 ${tlPx(lim[1], e)}（參考價 ${rd ? md(I.d) + ' 收盤 ' : ''}${pfmt(ref / 100)}，±${TL_RULES.limit}%）` + (e ? '；國外成分、槓反 ETF 漲跌幅規定不同' : ''));
    [[b, '買價'], [s, '賣價']].forEach(([p, l]) => { if (p > 0 && (p > lim[0] || p < lim[1])) out.push(`${l}超出漲跌停範圍`); });
  }
  if (why) out.push(why);
  if (I && I.lr && !why) out.push(I.lr + '，不計算漲跌停');                                      // 第 197 輪 B197-1（R1159）
  if (I && I.ex && !why.includes('除權息')) out.push(`${md(I.ex)} 除權息，參考價另計`);
  out.push(`升降單位：${pfmt(p0 / 100)} 元價位每檔 ${pfmt(tk / 100)} 元`);
  return `<table class="tl-kv">${rows}</table>` + tlNote(out) + rules;
}

function tlCpOut(st) {
  const P = tlNum(st.P), M = tlNum(st.M), r = tlNum(st.r), n = tlNum(st.n, 0), dv = st.dv !== '0', y = tlNum(st.y), msg = [];
  if (!(P >= 0 && M >= 0 && P + M > 0)) msg.push('初始金額、每月投入請填 0 以上，至少一項大於 0');
  if (!(r > -100 && r <= 100)) msg.push(`請輸入${dv ? '價格年變動率' : '年報酬率'}（自行假設，-99～100%）`);
  if (!(n >= 1 && n <= 50)) msg.push('年數請輸入 1～50 的整數');
  if (dv && !(y >= 0 && y <= 100)) msg.push('請輸入殖利率（0～100%）');
  const note = tlNote(['未計稅負、二代健保、內扣費用、手續費與通膨；結果依你填的假設計算，不代表本站預期。',
    dv ? '股利以每年年底市值 × 殖利率計算，當年投入的按放的月數計' + (st.dv === 're' ? '，當年底再投入。' : '，領出不再投入。') : '']);
  if (msg.length) return tlMsg(msg) + note;
  const R = tlCompound({ P, M, r, n, begin: st.at === 'begin', y: dv ? y : 0, re: st.dv === 're' }), [, inv, v, paid] = R[R.length - 1], out = st.dv === 'out';
  const A = dv ? tlCompound({ P, M, r, n, begin: st.at === 'begin', y, re: out }) : null;   // 第 38 輪 F38-3a：另一種股利處理方式（對照線）
  const ln = (rows, o) => [P].concat(rows.map(x => o ? x[2] + x[3] : x[2])), fin = (x, o) => fmt(o ? Math.round(x[2]) + Math.round(x[3]) : x[2]);   // 第 0 年 = 初始金額；領出 = 期末金額＋已領股利（與表格兩格相加一致）
  const G = [[out ? '期末金額＋已領股利' : '期末金額', ln(R, out), fin(R[n - 1], out), '', 'stroke="var(--blue)" stroke-width="2"'],
    ['累計投入', [P].concat(R.map(x => x[1])), fmt(inv), 'd', 'stroke="var(--text2)" stroke-width="1.5" stroke-dasharray="5 3"']];
  if (A) G.push([out ? '對照：股利再投入' : '對照：股利領出（期末金額＋已領股利）', ln(A, !out), fin(A[n - 1], !out), 'v', 'stroke="var(--violet)" stroke-width="1.5" stroke-dasharray="1 3" stroke-linecap="round"']);
  return `<table class="tl-kv">${tlRow('期末金額', fmt(v) + ' 元') + (out ? tlRow('已領股利', fmt(paid) + ' 元') : '') + tlRow('投入本金合計', fmt(inv) + ' 元') +
    tlRow(out ? '增加金額（含已領股利）' : '增加金額', tlS(Math.round(v + paid - inv), 0) + ' 元')}</table>` + tlCpGraph(G, n) + note +
    `<div class="tbl-wrap"><table class="tbl tl-yr" id="tlYr"><thead><tr><th>第幾年</th><th>累計投入</th><th>期末金額</th>${out ? '<th>已領股利</th>' : ''}</tr></thead><tbody>` +
    R.map(([k, a, b, c]) => `<tr${k % 5 && k !== n ? ' class="tl-x"' : ''}><td>${k}</td><td class="num">${fmt(a)}</td><td class="num">${fmt(b)}</td>${out ? `<td class="num">${fmt(c)}</td>` : ''}</tr>`).join('') +
    `</tbody></table></div>${n > 5 ? '<button class="chip tl-all" id="tlAll">顯示每一年</button>' : ''}`;
}

// 第 38 輪 F38-3a：複利逐年成長圖。G = [[名稱, 第 0～n 年的值, 第 n 年（與表格同格式）, 圖例樣式, 線的屬性]]；只畫線不塗色（D78-2 = A），
// 數字都在圖下 HTML（SVG 會被拉伸）。縱軸 0 起，格線間距 = 不小於最大值 ÷ 4 的 1、2、5 × 10^k（至少 1 元），1～4 條
function tlCpGraph(G, n) {
  const mx = Math.max(...G.map(g => Math.max(...g[1]))), e = 10 ** Math.floor(Math.log10(mx / 4));
  const step = Math.max(1, [1, 2, 5, 10].map(k => k * e).find(s => s >= mx / 4) || 10 * e), g = Math.ceil(mx / step), top = g * step;
  const X = i => (i / n * 100).toFixed(2), Y = v => (2 + (1 - v / top) * 96).toFixed(2), hl = (y, c) => `<line x1="0" x2="100" y1="${y}" y2="${y}" stroke="var(--${c})" vector-effect="non-scaling-stroke"/>`;
  let s = hl(Y(0), 'border2');
  for (let k = 1; k <= g; k++) s += hl(Y(k * step), 'border');
  [2, 0, 1].forEach(j => { if (G[j]) s += `<polyline points="${G[j][1].map((v, i) => X(i) + ',' + Y(v)).join(' ')}" fill="none" ${G[j][4]} vector-effect="non-scaling-stroke"/>`; });   // 虛線畫在最上面，重疊時仍看得到
  return `<svg class="tl-gr" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${s}</svg><div class="kleg tl-lg">` +
    G.map(g => `<span class="lg"><i class="${g[3]}"></i>${g[0]} <b>${g[2]}</b> 元</span>`).join('') + `</div><div class="muted small">第 0～${n} 年；縱軸 0～${fmt(top)} 元，每格 ${fmt(step)} 元</div>`;
}

function tlPlOut(st, I) {
  const p1 = tlC(st.p1), p2 = String(st.p2).trim() === '' ? p1 : tlC(st.p2), q = tlNum(st.q, 0), n = st.u === 'lot' ? q * 1000 : q;
  const cap = tlNum(st.cap, 0), loan = String(st.loan).trim() === '' ? null : tlNum(st.loan, 0), rate = tlNum(st.rate, 3), days = tlNum(st.days, 0), fee = tlNum(st.fee, 0), call = tlNum(st.call, 0), msg = [];
  if (!(p1 > 0)) msg.push('請輸入擔保價格');
  if (!(n > 0)) msg.push('請輸入數量');
  if (!(cap >= 0 && cap <= 100)) msg.push('可借成數請輸入 0～100 的整數');
  if (loan !== null && !(loan >= 0)) msg.push('借款金額請輸入 0 以上的整數，或留空');
  if (!(rate >= 0 && rate <= 100)) msg.push('請輸入年利率（各券商不同，本站不預填）');
  if (!(days >= 1 && days <= TL_RULES.pl.max)) msg.push(`借款天數請輸入 1～${TL_RULES.pl.max} 的整數`);
  if (!(fee >= 0)) msg.push('手續費請輸入 0 以上的整數');
  if (!(call >= 100 && call <= 999)) msg.push('追繳門檻請輸入 100～999 的整數');
  const D = TL_RULES.pl, note = tlNote([I && I.al && I.al.some(a => a.t === 'disposal' && !App.dspOver?.(a.e)) ? '<b class="tl-warn">處置股可能不適用為擔保品，請洽券商</b>' : '', I && I.cm ? `<b class="tl-warn">公司 ${md(I.cm[0])} 公告變更交易方法，可能不能當擔保品，請洽券商</b>` : '',
    `證券商不限用途借貸：維持率低於 ${D.call}% 須於 2 個營業日內補繳至 ${D.back}%；未補繳且仍低於 ${D.call}%，自第 3 營業日起處分擔保品（俗稱斷頭）。銀行、證券金融公司依各自契約。`,
    `借滿 60% 時追繳價約為現價 −22%，借 40% 時約 −48%。`,
    '維持率 = 擔保品市值 ÷ 借款本金（不含利息），實際每日以收盤價整戶計算；本頁只算單檔，可把試算價格改低看變化；除權息後維持率也會下降。',
    '可借成數上限：得為融資融券的股票為前一營業日收盤價 × 60%，其餘 40%，券商可再調低；全額交割股不得為擔保品，處置股、槓反 ETF 請洽券商。']);
  if (msg.length) return tlMsg(msg) + note;
  const R = tlPledge({ p1, p2: p2 > 0 ? p2 : 0, n, cap, loan, rate: Math.round(rate * 1000), days, base: +st.base, call }), warn = [];
  if (cap > D.cap) warn.push(`成數超過證券商不限用途借貸官方上限 ${D.cap}%（其他管道依各自契約）`);
  if (R.over) warn.push(`超過可借上限，以上限 ${fmt(R.max)} 計算`);
  if (days > D.term) warn.push('每次最長 6 個月，超過需申請續借');
  let rows = tlRow('可借金額上限', fmt(R.max) + ' 元') + tlRow('本次借款', fmt(R.L) + ' 元') +
    tlRow('利息', fmt(R.I) + ` 元<br><span class="muted small">÷${st.base}，四捨五入到元</span>`) + tlRow('手續費', fmt(fee) + ' 元') +
    tlRow('到期應還（本金＋利息）', fmt(R.L + R.I) + ' 元') + tlRow('總成本（利息＋手續費）', fmt(R.I + fee) + ' 元') +
    tlRow('換算年化成本', R.L ? fmt((R.I + fee) / R.L * 365 / days * 100, 2) + '%' : '--');
  if (R.ratio != null) {
    const dp = Math.round((R.pc / p2 - 1) * 1000) / 10 || 0;
    rows += tlRow('目前擔保維持率', `<b class="tl-big">${fmt(R.ratio / 100, 2)}%</b><br><span class="small">${R.below ? '<b class="tl-warn">低於</b>' : R.eq ? '等於' : '高於'}追繳門檻 ${call}%${R.eq ? '（低於才追繳）' : ''}</span>`) +
      tlRow('追繳價', `<b class="tl-big">${fmt(R.pc / 100, 2)}</b><br><span class="small">收盤價低於 ${fmt(R.pc / 100, 2)} 時，維持率低於 ${call}%；與試算價格差 ${tlS(dp, 1)}%${p2 < R.pc ? '（目前已低於）' : ''}</span>`);
    if (R.below) rows += tlRow(`回到 ${R.back}%`, `需補擔保品市值 ${fmt(R.add)} 元<br>或償還本金 ${fmt(R.repay)} 元`);
  } else warn.push(R.L ? '請輸入試算價格（空白 = 擔保價格）' : '借款為 0，不計算維持率與追繳價');
  return (warn.length ? tlMsg(warn) : '') + `<table class="tl-kv">${rows}</table>` + note;
}

function tlDtForm(st) {
  const dt = st.mode === 'dt', rev = dt && st.dir === 's', bs = [tlIn('b', '買價（元）', st.b, rev ? '空白 = 只算兩平' : ''), tlIn('s', '賣價（元）', st.s, rev ? '' : '空白 = 只算兩平')];
  return `<div class="tl-segs">${tlSeg('mode', [['dt', '現股當沖'], ['g', '非當沖']], st.mode)}${dt ? tlSeg('dir', [['b', '先買後賣'], ['s', '先賣後買']], st.dir) : ''}` +
    `${tlSeg('k', [['s', '股票'], ['e', 'ETF'], ['b', '債券 ETF'], ['d', '存託憑證']], st.k)}</div>` + (rev ? bs.reverse() : bs).join('') +
    tlIn('n', '股數', st.n, dt ? '1,000 的倍數' : '零股可填') + tlIn('ref', '參考價（算漲跌停）', st.ref, '可空白') +
    tlIn('d', '手續費折扣（折）', st.d, '不打折 = 10') + tlIn('m', '最低手續費（元）', st.m);
}
function tlCpForm(st, I) {
  const dv = st.dv !== '0';
  return `<div class="tl-segs">${tlSeg('at', [['end', '期末投入'], ['begin', '期初投入']], st.at)}${tlSeg('dv', [['0', '不計股利'], ['re', '股利再投入'], ['out', '股利領出']], st.dv)}</div>` +
    tlIn('P', '初始金額（元）', st.P) + tlIn('M', '每月投入（元）', st.M) + tlIn('r', dv ? '價格年變動率（%）' : '年報酬率（%）', st.r, '自行假設，必填') + tlIn('n', '年數（1～50）', st.n) +
    (dv ? tlIn('y', '殖利率（%）', st.y, '必填') + (I && I.cy ? `<div class="muted small tl-f">${I.cy}</div>` : I && I.dy != null ? `<div class="muted small tl-f">本站最新殖利率 ${fmt(I.dy, 2)}%${I.dy > 0 && I.dyk ? `（${I.dyk}）` : ''}</div>` : '') : '');
}
function tlPlForm(st) {
  return `<div class="tl-segs">${tlSeg('u', [['lot', '張'], ['sh', '股']], st.u)}${tlSeg('base', [['365', '計息 ÷365'], ['360', '計息 ÷360']], st.base)}</div>` +
    tlIn('p1', '擔保價格（算可借上限）', st.p1) + tlIn('p2', '試算價格（算維持率）', st.p2, '空白 = 擔保價格') +
    tlIn('q', st.u === 'lot' ? '數量（張）' : '數量（股）', st.q) +
    `<div class="tl-f">${tlIn('cap', '可借成數（%）', st.cap)}<div data-g="cap" class="tl-chips"><button class="chip" data-v="60">60%：得為融資融券</button><button class="chip" data-v="40">40%：其他</button></div></div>` +   // 快捷鈕放在可借成數下方；質借表單改頂端對齊（.tl-pl），不把同列欄位往下推
    tlIn('loan', '借款金額（元）', st.loan, '空白 = 以上限計算') + tlIn('rate', '年利率（%）', st.rate, '必填，各券商不同') +
    tlIn('days', `借款天數（1～${TL_RULES.pl.max}）`, st.days) + tlIn('fee', '手續費（一次，元）', st.fee) + tlIn('call', '追繳門檻（%）', st.call);
}
// 第 39 輪 F39-1：除權息試算。金額都用 BigInt 整數：價格（分）、股利（10^-6 元）、配股（10^-8 股）
function tlDvOut(st, I) {
  const k8 = st.c === st.cx ? 8 : 6, U = 10n ** BigInt(k8 - 2);                          // 第 152 輪 A148-1（R846）：帶入的預告金額照原值（最多 8 位小數）計算；自己填的照舊最多 6 位
  const P = tlBig(st.p, 2), C = tlBig(st.c, k8), S = tlBig(st.s, 8), n = tlBig(st.n, 0), cost = tlBig(st.cost, 2), y1 = tlBig(st.y1, 6), msg = [];
  const has = k => String(st[k] == null ? '' : st[k]).trim() !== '', tw = st.mk === 'l', e = st.k === 'e';
  if (!P || !has('p')) msg.push('請輸入除權息前收盤（大於 0，小數最多 2 位）');
  if (C === null) msg.push('現金股利請填 0 以上的數字，小數最多 6 位');
  if (S === null) msg.push('每千股配股請填 0 以上的數字，小數最多 8 位');
  if (!n || !has('n')) msg.push('持有股數請輸入正整數');
  if (has('cost') && !cost) msg.push('持有成本請填大於 0 的數字（小數最多 2 位），或留空');
  if (y1 === null) msg.push('近一年現金股利請填 0 以上的數字（小數最多 6 位），或留空');
  if (C === 0n && S === 0n) msg.push('請輸入現金股利或配股');
  else if (P && C !== null && C >= P * U) msg.push('現金股利須小於除權息前收盤');
  const note = tlNote(['參考價 = (前收 − 現金股利) ÷ (1 + 每千股配股 ÷ 1,000)；上市除息捨去、上市有配股與上櫃四捨五入到 0.01（本站用近一年官方參考價驗算）。',
    '官方以實際每股金額計算（常有小數尾數），只填到元或角時可能和官方差 0.01；有現金增資時參考價請看官方公告。配股 1 元 = 每千股 100 股（面額 10 元時）。',
    `可領現金元以下捨去；不足 1 股依${e ? '發行人' : '公司'}公告折付現金，可在期限內湊股；實際以${e ? '發行人' : '公司'}發放為準。`,
    e ? '二代健保補充保費：ETF 依配息組成計算，股利所得單次滿 2 萬元才扣 2.11%，收益平準金、資本利得不計入。本站沒有各檔的配息組成，只寫整筆都計入時的上限；實際以發行人的收益分配通知為準。'   // 第 151 輪 B148-1（R830）
      : '二代健保補充保費：單次股利 2 萬元以上扣 2.11%，元以下四捨五入，單次以 1,000 萬元為上限；同一基準日的股票股利以面額一起計入，本頁只算現金股利。']);
  const hint = I && I.dvh ? tlNote(I.dvh) : '';
  if (msg.length) return tlMsg(msg) + hint + note;
  const E11 = 10n ** 11n, r = Number(tlExRef(P, C, S, tw, U)), lim = tlLimit(r, e), cash = n * C / (U * 100n), sh = n * S, w = sh / E11, fr = sh % E11;
  const after = ((n * E11 + sh) * BigInt(r) * U + n * C * E11 + U * 50n * E11) / (U * 100n * E11);   // (股數＋配股) × 參考價＋現金股利，四捨五入到元
  const nhi = cash >= 20000n ? (e ? '最多 ' : '') + fmt(Number(((cash < 10000000n ? cash : 10000000n) * 211n + 5000n) / 10000n)) + (e ? ' 元（2.11%）<br><span class="small">整筆配息都計入時</span>' : ' 元（2.11%）') : '未達 2 萬元，不扣';
  let rows = tlRow('除權息參考價', `<b class="tl-big">${fmt(r / 100, 2)}</b>`) +
    tlRow('除權息當天漲跌停', I && I.lr ? `<span class="small">${I.lr}，不計算</span>` : `漲停 ${tlPx(lim[0], e)}、跌停 ${tlPx(lim[1], e)}`) +
    tlRow('可領現金股利', fmt(Number(cash)) + ' 元');
  if (S) rows += tlRow('配發股數', fmt(Number(w)) + ' 股' + (fr ? `<br><span class="small">另有不足 1 股 ${tlDec(fr, 11)} 股</span>` : '')) + tlRow('除權後股數', fmt(Number(n + w)) + ' 股');
  rows += tlRow('除權息前市值', tlY(Number(n * P)) + ' 元') + tlRow('除權息後市值＋現金股利', fmt(Number(after)) + ' 元') + tlRow('二代健保補充保費', nhi);
  if (C) rows += tlRow('本次現金股利 ÷ 前收', fmt(Number(C) / Number(P) / Number(U / 100n), 2) + '%');
  if (cost && has('y1')) rows += tlRow('成本殖利率（近一年 ÷ 成本）', fmt(Number(y1) / Number(cost) / 100, 2) + '%' + (I && I.dm && I.dm[1] && I.dm[0] === st.y1 ? `<br><span class="small">${I.dm[1]}</span>` : ''));
  return `<table class="tl-kv">${rows}</table>` + hint + tlNote([I && I.lr ? '' : `漲跌停 = 參考價 ±${TL_RULES.limit}%，依升降單位取到可成交價${e ? '；國外成分、槓反 ETF 漲跌幅規定不同' : ''}。`,
    `除權息前後的總價值相同${fr ? '（不足 1 股以參考價計）' : ''}，差額來自參考價捨入到 0.01。`]) + note;
}
function tlDvForm(st) {
  return `<div class="tl-segs">${tlSeg('mk', [['l', '上市'], ['o', '上櫃']], st.mk)}${tlSeg('k', [['s', '股票'], ['e', 'ETF']], st.k)}</div>` +
    tlIn('p', '除權息前收盤（元）', st.p) + tlIn('c', '現金股利（元／股）', st.c, '空白 = 0') + tlIn('s', '每千股配股（股）', st.s, '空白 = 0') +
    tlIn('n', '持有股數', st.n) + tlIn('cost', '持有成本（元／股）', st.cost, '選填') + tlIn('y1', '近一年現金股利（元／股）', st.y1, '選填');
}
// 第 40 輪 F40-3：下一次除權除息預告（nx 第一筆）→ [帶入？, 提示]；含現增、待公告、超過 8 位小數不帶入（D86-3、D86-4 = A；第 152 輪 R846）
function tlNx(n, tw, e) {
  const w = `${md(n.d)} ${n.t === '息' ? '除息' : n.t === '權' ? '除權' : '除權息'}`;
  const z = `；${md(n.d)} 當天才買入的沒有這次${!n.sr ? '股利' : n.t === '權' && !(n.s > 0) ? '認購權' : '股利與認購權'}，要在前一個交易日收盤時持有`;   // 第 302 輪 A302-1（R1446）
  if (n.sr) return [false, `${w}含現金增資，參考價請看官方公告${z}`];
  if (n.c == null) return [false, `${w}，金額待公告${z}`];
  if (tlBig(String(n.c), 8) === null) return [false, `${w}的預告現金股利 ${n.c} 元超過 8 位小數，請依公告填寫`];
  return [true, `已帶入 ${w}的預告股利（${tw ? '證交所' : '櫃買中心'}預告表，僅供參考，以${e ? '發行人' : '公司'}公告為準）${z}`];
}
// 第 39 輪 F39-2：帶入最近一次股利（D82-3 = A：前收用最新收盤）與近一年現金股利合計；回傳要帶入的欄位與提示。第 40 輪：有預告金額時改帶預告
function tlDvLoad(d, e) {
  const V = d.dv || [], x = V[V.length - 1], tw = d.market !== 'TPEx', D = d.prices.d, n = (d.nx || [])[0], N = n ? tlNx(n, tw, e) : [false, ''];
  const o = { mk: tw ? 'l' : 'o', c: '', cx: '', s: '0', y1: '', cost: '' }, h = [];   // 換股票時清掉上一檔的持有成本
  if (N[0]) { o.c = o.cx = String(n.c); o.s = n.s != null ? String(n.s) : '0'; h.push(N[1]); }
  if (!x || !x.t) return [o, h.concat(`${D[0]} 起沒有除權息紀錄，請依${e ? '發行人' : '公司'}公告填寫`, n && !N[0] ? N[1] : [])];
  let from = new Date(Date.parse(D[D.length - 1]) - 365 * 864e5).toISOString().slice(0, 10);
  // 第 257 輪 A257-1（R1364）：同 stock.js dvYear，今年的次數已達去年、一年內還有去年的 → 只算今年（ETF 同 ETF 列表，不改）
  const Y = D[D.length - 1].slice(0, 4), W = V.filter(v => v.t === '息' || v.t === '權息'), cn = a => W.filter(v => v.d.slice(0, 4) === String(a)).length;
  const f2 = W.length ? [`${Y - 1}-12-31`, new Date(Date.parse(W[W.length - 1].d) - 200 * 864e5).toISOString().slice(0, 10)].sort()[0] : from;   // 第 258 輪 QA257-1（R1366）：和最近一次相隔不到 200 天的照算
  const lw = W.length ? W[W.length - 1].d : Y, f3 = W.length ? [`${lw.slice(0, 4) - 1}-12-31`, new Date(Date.parse(lw) - 345 * 864e5).toISOString().slice(0, 10)].sort()[0] : from;   // 第 273 輪 A273-1（R1400）：同一季不重複算
  const tq = !e && W.some(v => v.d > from && v.d <= f3), ty = !e && cn(Y) > 0 && cn(Y) >= cn(Y - 1) && W.some(v => v.d > from && v.d <= f2);
  if (ty || tq) from = ty ? f2 : f3;
  let y = 0n, k = 0, miss = false;
  V.forEach(v => { if (v.d > from && (v.t === '息' || v.t === '權息')) { const c = v.c == null ? null : tlBig(String(v.c), 6); if (c === null) miss = true; else { y += c; k++; } } });
  if (k) o.y1 = tlDec(y, 6);
  if (N[0]) { /* 已帶入預告 */ }
  else if (x.k === 'sc') h.push(`最近一次（${md(x.d)}）含現金增資，參考價請看官方公告；現金股利、配股沒有帶入`);
  else if (tw && x.c == null && x.a != null) h.push(`上市官方表只有 ${md(x.d)} 的權值＋息值合計 ${x.a} 元，請依公告填現金股利與配股`);
  else { o.c = x.c != null ? String(x.c) : '0'; o.s = x.s != null ? String(x.s) : '0'; h.push(`已帶入 ${md(x.d)} 的股利（最近一次），${n ? `算出的參考價與漲跌停不是 ${md(n.d)} 這次的；` : ''}下次請依${e ? '發行人' : '公司'}公告修改`); }
  const od = V.filter(v => v.o != null && (v === x || v.d > from)).map(v => `${v.d.replace(/-/g, '/')} 原金額 ${v.o} 元 → ${v.c != null ? v.c : v.a} 元`).join('、');   // 第 130 輪 F130-1（R632）
  if (od) h.push(`${e ? '分割、合併前的配息已換成目前的單位' : '面額變更前的股利已換成目前的每股'}：${od}；持有股數與成本也請填變更後的`);
  if (n && !N[0]) h.push(N[1]);
  const ev = (d.ev || []).filter(v => v.d === x.d && v.t === x.t)[0], R = x.r != null ? x.r : ev && ev.r;
  if (R != null && x.p != null) h.push(`上次官方參考價 ${pfmt(R)}（${md(x.d)}，前收 ${pfmt(x.p)}）；${x.o != null ? '這是變更前的價格，沒有換算' : `前收改成 ${pfmt(x.p)} 可對照`}`);
  h.push(k ? `近一年現金股利 = ${from.replace(/-/g, '/')} 以後 ${k} 次合計${ty || tq ? '（去年較早的不算）' : ''}${miss ? '；部分缺值，請自行確認' : ''}` : miss ? `${from.replace(/-/g, '/')} 以後的現金股利官方表沒有分項，請自行確認` : `${from.replace(/-/g, '/')} 以後沒有現金股利`);
  return [o, h];
}
// 第 41 輪 F41-1：平均成本（多筆合計）。金額 BigInt（分）、手續費與證交稅為元（Number），o = { dz 折扣千分之, m 整股最低, mo 零股最低, r 證交稅萬分之 }
// R36、D93 = A：股數拆成整股、零股兩份，各自套最低手續費；股數 0 的那份不計
const tlLot = (q, m, mo) => [[q - q % 1000, m], [q % 1000, mo]].filter(x => x[0] > 0);
// R35 買入合計：rows = [[筆, 價格（分）, 股數]]；avg、cost = 平均成交價、平均成本（分，整數四捨五入，D100 = A）
function tlAvg(rows, o) {
  let A = 0n, F = 0, N = 0;
  const fee = rows.map(([, p, q, held]) => {                             // held：帶入的持股，價格已是含手續費的平均成本
    const f = held ? [0] : tlLot(q, o.m, o.mo).map(([k, mn]) => tlFee(BigInt(p) * BigInt(k), o.dz, mn));
    A += BigInt(p) * BigInt(q); N += q; F += f.reduce((a, b) => a + b, 0);
    return f;
  });
  const T = A + BigInt(F) * 100n, n = BigInt(N), half = X => Number((2n * X + n) / (2n * n));
  return { fee, A, F, T, N, avg: half(A), cost: half(T) };
}
// R38 全部 N 股以 p（分）出售：整股、零股各自計手續費與證交稅（各自捨去）；net = 出售淨額（分）
function tlSell(p, N, o) {
  const L = tlLot(N, o.m, o.mo), a = L.map(([k]) => BigInt(p) * BigInt(k));
  const f = L.map(([, mn], i) => tlFee(a[i], o.dz, mn)), x = a.map(v => Number(v * BigInt(o.r) / 1000000n)), sa = BigInt(p) * BigInt(N);
  return { sa, f, x, net: sa - BigInt(f.reduce((s, v) => s + v, 0) + x.reduce((s, v) => s + v, 0)) * 100n };
}
// 損益兩平賣價：th 理論值（分，不計最低值與捨去）；可成交值從平均成本無條件進位到分、再進位到升降單位的 p0 起逐檔往上，
// 第一個出售後淨損益 ≥ 0 的價位，最多 2,000 檔（含 p0）；k = 上漲檔數
function tlAcBreak(B, o, e) {
  const n = BigInt(B.N), c = Number((B.T + n - 1n) / n), u = tlTick(c, e), p0 = c % u ? c + u - c % u : c;
  const th = Number(B.T) / B.N / (1 - TL_RULES.fee * o.dz / 1e9 - o.r / 1e4);
  let p = p0;
  for (let k = 0; k < 2000; k++) {
    const net = tlSell(p, B.N, o).net - B.T;
    if (net >= 0n) return { th, p0, p, k, net };
    p = tlNext(p, e);
  }
  return { th, p0, p: null };
}
const tlAcN = st => { const r = tlNum(st.r, 0); return r > 10 ? 10 : r >= 1 ? r : 3; };   // 列數 1～10（D96 = A），讀不到 = 3
const tlAcV = (st, k) => String(st[k] == null ? '' : st[k]);
function tlAcOut(st, I, today) {
  const r = tlAcN(st), rows = [], msg = [];
  let any = false, left = 0;   // 第 247 輪 A247-1（R1340）：left = 只賣一部分持股時剩下的股數；每股成本已含買入手續費，不再加計
  for (let i = 0; i < r; i++) {
    const ps = tlAcV(st, 'p' + i).trim(), ns = tlAcV(st, 'n' + i).trim(), p = tlC(ps), q = tlNum(ns, 0);
    if (!ps && !ns) continue;
    any = true;
    if (!ps) msg.push(`第 ${i + 1} 筆請填價格`); else if (!(p > 0)) msg.push(`第 ${i + 1} 筆價格請填大於 0 的數字，小數最多 2 位`);
    if (!ns) msg.push(`第 ${i + 1} 筆請填股數`); else if (!(q > 0)) msg.push(`第 ${i + 1} 筆股數請填正整數`);
    if (!i && st.h && p > 0 && q > 0 && st.h.split('|')[0] === tlDec(BigInt(p), 2)) left = Math.max(0, st.h.split('|')[1] - q);
    if (p > 0 && q > 0) rows.push([i + 1, p, q, !i && !!st.h && st.h === tlDec(BigInt(p), 2) + '|' + q || !i && left > 0]);   // QA236-5：比數值，35.20 和 35.2 相同
  }
  if (!any) msg.push('請至少填一筆價格與股數');
  const d = tlNum(st.d, 2), m = tlNum(st.m, 0), mo = tlNum(st.mo, 0), hc = tlAcV(st, 'cur').trim() !== '', cur = tlC(st.cur), okd = d > 0 && d <= 10;
  if (!okd) msg.push('手續費折扣請填大於 0、最多 10 的折數（不打折為 10），小數最多 2 位');
  if (!(m >= 0)) msg.push('整股最低手續費請輸入 0 以上的整數');
  if (!(mo >= 0)) msg.push('零股最低手續費請輸入 0 以上的整數');
  if (hc && !(cur > 0)) msg.push('目前價格請填大於 0 的數字（小數最多 2 位），或留空');
  const held = rows.some(x => x[3]), t = tlTax(st.k, false, today), note = tlNote([left ? `第 1 筆是持股的一部分，平均成本已含買入手續費，不再加計${I && I.code && !tlAcOk(I.code) ? '；近一年有股本變動，請先到自選頁的「持股」確認股數與成本' : rows.length > 1 ? '' : `；出售後還有 ${fmt(left)} 股，平均成本不變`}。` : held ? '第 1 筆是帶入的持股，平均成本已含買入手續費，不再加計；價格改過或股數改多，就照一般買入計算。' : '',
    `手續費：成交金額 × 0.1425% × ${okd ? pfmt(d) : '--'} 折${okd && d < 10 ? '（以退還後計）' : ''}，元以下捨去；整股每筆最低 ${m >= 0 ? fmt(m) : '--'} 元、零股每筆最低 ${mo >= 0 ? fmt(mo) : '--'} 元（各券商不同，零股多數 1 元、部分 20 元）。股數不是 1,000 的倍數時，拆成整股與零股兩筆計算。`,
    tlTaxTxt(st.k, false, t), '平均成本含買入手續費，不含出售成本；兩平賣價與未實現損益已扣出售手續費與證交稅。',
    (left ? '本頁以填入的股數一次出售計算，不含當沖與融資；' : '本頁以全部持股一次出售計算，不含部分出售、當沖與融資；') + '除權息後的現金股利與配股不調整成本，可到「除權息」分頁試算。',
    '各券商手續費計算方式不同（逐筆或合併計算），請以對帳單為準；交易成本分頁以一筆計算，和本頁拆成整股與零股的結果可能差幾元。',
    I && I.ex ? `${md(I.ex)} 除權息，參考價另計` : '']);
  if (msg.length) return tlMsg(msg) + note;
  const e = 'eb'.includes(st.k), o = { dz: Math.round(d * 100), m, mo, r: t.r }, B = tlAvg(rows, o), be = tlAcBreak(B, o, e);
  const yen = v => tlS(Number(v) / 100, v % 100n ? 2 : 0) + ' 元', sum = a => a.reduce((s, v) => s + v, 0);
  const two = a => a.length > 1 ? `<br><span class="small">整股 ${fmt(a[0])}＋零股 ${fmt(a[1])}</span>` : '';
  const lots = [B.N >= 1000 ? `整股 ${fmt(Math.floor(B.N / 1000))} 張` : '', B.N % 1000 ? `零股 ${fmt(B.N % 1000)} 股` : ''].filter(Boolean).join('＋');
  let out = tlRow('總股數', `${fmt(B.N)} 股<br><span class="small">${lots}</span>`) + tlRow('成交金額合計', tlY(Number(B.A)) + ' 元') +
    tlRow('買入手續費合計', fmt(B.F) + ' 元') + tlRow('總成本（含手續費）', tlY(Number(B.T)) + ' 元') +
    tlRow('平均成交價', fmt(B.avg / 100, 2) + `<br><span class="small">${held ? '持股以平均成本計，其他筆' : ''}不含手續費</span>`) + tlRow('平均成本（含手續費）', `<b class="tl-big">${fmt(B.cost / 100, 2)}</b>`) +
    (!(!left && held && rows.length > 1 && I && I.code && B.N < 1e12) ? '' : !tlAcOk(I.code) ? tlRow('持股', '<span class="small">近一年有股本變動，請到自選頁的「持股」修改</span>') : tlRow('持股', `<button type="button" class="chip" id="tlAcS" data-n="${B.N}" data-k="${B.cost}">改成 ${fmt(B.N)} 股、${fmt(B.cost / 100, 2)}</button>`)) +   // 第 235 輪 B235-1（R1295）：近期有股本變動的不出現，持股要先換算
    tlRow('損益兩平賣價（理論）', fmt(be.th / 100, 2));
  out += be.p == null ? tlRow('損益兩平賣價（可成交）', '2,000 檔內仍未打平') :
    tlRow('損益兩平賣價（可成交）', `<b class="tl-big">${tlPx(be.p, e)}</b><br><span class="small">平均成本進位到 ${tlPx(be.p0, e)}${be.k ? `，再上漲 ${be.k} 檔` : ' 即打平'}</span>`) +
    tlRow('以此價出售淨損益', yen(be.net), cls(Number(be.net)));
  if (hc) {
    const S = tlSell(cur, B.N, o), U = S.net - B.T;
    out += tlRow('目前價格', pfmt(cur / 100) + (I && I.c != null && cur === tlC(String(I.c)) ? `<br><span class="small">${md(I.d)} 收盤，不是即時價</span>` : '')) +
      tlRow('出售金額', tlY(Number(S.sa)) + ' 元') + tlRow('出售手續費', fmt(sum(S.f)) + ' 元' + two(S.f)) + tlRow('證交稅', fmt(sum(S.x)) + ' 元' + two(S.x)) + tlRow('賣方實收', tlY(Number(S.net)) + ' 元') +
      tlRow('未實現損益', yen(U), cls(Number(U))) + tlRow('報酬率（÷ 總成本）', tlS(Number(U) / Number(B.T) * 100, 2) + '%', cls(Number(U)));
  }
  return `<table class="tl-kv">${out}</table>` + tlNote(['每筆明細']) + '<div class="tbl-wrap"><table class="tbl"><thead><tr><th>筆</th><th>價格</th><th>股數</th><th>手續費</th></tr></thead><tbody>' +
    rows.map(([i, p, q, x], j) => `<tr><td>${i}</td><td class="num">${pfmt(p / 100)}</td><td class="num">${fmt(q)}</td><td class="num">${x ? '已含' : B.fee[j].map(v => fmt(v)).join('＋')}</td></tr>`).join('') +
    '</tbody></table></div>' + note;
}
// 增刪列（不改 tlDraw）：tlDraw 的模板先呼叫本函式、再呼叫 tlAcOut，所以在這裡處理刪除（st.x）後，結果區用的是移動後的資料
function tlAcForm(st) {
  if (st.d == null) Object.assign(st, { d: TL.dt.d, m: TL.dt.m });                    // D97 = A：第一次顯示時取交易成本頁的值，本頁修改不存
  let r = tlAcN(st);
  const x = tlNum(st.x, 0);
  if (st.x != null && r >= 2 && x >= 0 && x < r) {
    for (let i = x; i < r - 1; i++) { st['p' + i] = tlAcV(st, 'p' + (i + 1)); st['n' + i] = tlAcV(st, 'n' + (i + 1)); }
    r--;
  }
  delete st.x;
  st.r = String(r);
  for (let i = r; i < 10; i++) st['p' + i] = st['n' + i] = '';                          // 列數以外清空：新增的列一定是空白
  let g = '<span></span><span>價格（元）</span><span>股數</span><span></span>';
  for (let i = 0; i < r; i++) {
    const a = `inputmode="decimal" autocomplete="off" aria-label="第 ${i + 1} 筆`;
    g += `<span>${i + 1}</span><input data-k="p${i}" ${a}價格" value="${esc(st['p' + i])}"><input data-k="n${i}" ${a.replace('decimal', 'numeric')}股數" value="${esc(st['n' + i])}">` +
      (r > 1 ? `<button class="chip" data-v="${i}" aria-label="刪除第 ${i + 1} 筆">刪除</button>` : '<span></span>');
  }
  return `<div class="tl-segs">${tlSeg('k', [['s', '股票'], ['e', 'ETF'], ['b', '債券 ETF'], ['d', '存託憑證']], st.k)}</div><div class="tl-f tl-rows" data-g="x">${g}</div>` +
    (r < 10 ? `<div class="tl-segs" data-g="r"><button class="chip" data-v="${r + 1}">＋ 新增一筆</button></div>` : '') +
    tlIn('d', '手續費折扣（折）', st.d, '不打折 = 10') + tlIn('m', '整股最低手續費（元）', st.m) + tlIn('mo', '零股最低手續費（元）', st.mo) + tlIn('cur', TL.hold ? '目前價格（元，可改成想出售的價格）' : '目前價格（元）', st.cur, '選填');
}
// 第 164 輪 U163-B4（R959）：折扣填 1 以下時提醒單位（65 折要填 6.5），不擋、不改值。第 178 輪 QA164-3（R1063）：at = 自選頁與個股頁首，寫明到哪裡改
const tlLow = (st, at) => { const c = Math.round(tlNum(st.d, 2) * 100);
  return c > 0 && c <= 100 ? `<div class="flow-note">${pfmt(c / 100)} 折 = 手續費原價的 ${pfmt(c / 10)}%${c < 10 ? '' : `。如果是${c === 100 ? '不打折' : ` ${c % 10 ? c : c / 10} 折`}，請${at ? '到<a href="#/tools/dt" style="color:var(--blue)">工具 › 交易成本</a>改' : ''}填 ${pfmt(c / 10)}`}</div>` : ''; };
const TL_VIEW = { dt: ['交易成本與損益兩平', tlDtForm, (st, I, t) => tlLow(st) + tlDtOut(st, I, t)], cp: ['複利', tlCpForm, tlCpOut], pl: ['股票質借（單檔擔保品）', tlPlForm, (st, I) => (I && I.cap ? `<div class="small val-note" style="margin-bottom:8px">${I.cap}</div>` : '') + tlPlOut(st, I)], dv: ['除權息試算', tlDvForm, (st, I, t) => tlSp(I, st.n, st.cost) + tlDvOut(st, I, t)], ac: ['平均成本（多筆合計）', tlAcForm, (st, I, t) => tlSp(I, st.n0, st.p0) + tlLow(st) + tlAcOut(st, I, t)] };
const TL_FOOT = '試算僅供參考，不代表實際成交、扣款或核貸金額；費率、稅率、折扣與規則以券商與主管機關公告為準。';

// 網址帶代號時讀最新收盤（股票 data/stocks、ETF data/etfp）；不在 latest.json 的代號不發請求
async function tlLoad(code) {
  const fx = TL.keep, clear = () => {                                                  // 第 127 輪 QA115-3（R618）：不留上一檔的價格、種類與股利
    Object.assign(TL.dt, { b: '', s: '', ref: '', k: 's' }); Object.assign(TL.pl, { p1: '', p2: '', cap: '60' }); TL.ac.k = 's'; TL.cp.y = '';
    Object.assign(TL.dv, { mk: 'l', k: 's', p: '', c: '', s: '0', cost: '', y1: '' });
  };
  if (fx) { TL.dt.m = fx[0]; Object.assign(TL.ac, { m: fx[1] == null ? fx[0] : fx[1], mo: fx[2] }); TL.keep = null; }   // 第 127 輪（R617）：離開外幣 ETF，最低手續費換回原本的（QA127-1：平均成本頁自己改的也是）
  TL.code = TL.info = null;                                                            // 第 109 輪 F109-3：讀到才記代號，沒讀完或失敗時下次再讀
  for (let i = 0; i < 10; i++) TL.ac['p' + i] = TL.ac['n' + i] = '';                   // 第 41 輪 F41-2：換代號清空平均成本各列與目前價格（D98 = A）
  Object.assign(TL.ac, { r: '3', cur: '', h: '' });
  if (TL.hold) Object.assign(TL.dv, { n: '1000', cost: '' });                          // 第 115 輪：上一檔帶入的持股不留到下一檔
  TL.hold = '';
  clear();   // QA178-2：先清掉，下一檔還沒讀完就離開也不留
  if (!code) return;                                                           // QA127-2；第 178 輪 QA164-4（R1064）：離開代號、或下一檔讀不到時，上一檔帶入的都不留
  const L = App.latest, E = !L.stocks[code] && L.etfs && L.etfs.rows && L.etfs.rows[code];
  let d = null;
  if (/^[0-9A-Za-z]{4,6}$/.test(code) && (L.stocks[code] || E)) try { d = await loadStock(code, E ? 'etfp' : 'stocks'); } catch (e) { if (e.net || e.miss) throw e; }
  TL.code = code;
  const P = d && d.prices, i = P ? P.c.map(c => c != null).lastIndexOf(true) : -1;
  if (i < 0) { TL.info = { miss: code }; return; }
  const c = String(P.c[i]), k = holdKind(code, L.stocks[code] || E, !!E), last = P.d[P.d.length - 1];
  TL.info = { code, name: d.name, cm: d.cm, e: !!E, fx: tlFx(code, E), c: P.c[i], d: P.d[i], al: d.alerts || [], dy: d.fund && d.fund.dy, dyk: d.dyk, ex: d.nx ? d.nx[0].d : (d.dv || []).map(x => x.d).filter(x => x > last).sort()[0] };   // 第 40 輪：ex = 下一次預告日
  const nw = tlNewDay(P.d, d.co && d.co.l, E);                                         // 第 164 輪 U163-B2（R956）：和個股頁首同樣的條件、同樣的順序
  const ht = haltMn(d.mn, L.nd, P.d[i]);
  TL.info.why = ht && ht[0] === '暫停' ? haltTxt(ht, L.nd) + '，不計算漲跌停' : i < P.d.length - 1 ? `${md(last)} 沒有成交，下一交易日的參考價不一定是 ${md(P.d[i])} 收盤，不計算漲跌停`
    : nw && nw < 5 ? `上市（櫃）第 ${nw} 個交易日，前 5 個交易日沒有漲跌幅限制`
    : d.nx && d.nx[0].d === L.nd ? `下一交易日 ${md(L.nd)} 除權息，不是以收盤價計算漲跌停；參考價${tlNx(d.nx[0])[0] ? '見「除權息」分頁' : '請看官方公告'}` : '';
  Object.assign(TL.dt, { b: c, s: '', ref: c, k });   // 第 115 輪 F114-3：和持股表同一個判斷
  // 第 208 輪 A208-1（R1207）：不在信用交易清單（個股檔沒有 margin）先填 40%；外幣 ETF 不能當擔保品
  Object.assign(TL.pl, { p1: c, p2: '', cap: d.margin ? '60' : '40' });
  TL.info.cap = TL.info.fx ? '證券商不限用途借貸的擔保品不含外幣買賣的 ETF，以下只是計算，請以券商為準' : d.margin ? '' : '這檔不在信用交易清單，可借成數先填 40%，請以券商為準';
  Object.assign(TL.ac, { cur: c, k });   // 第 41 輪：目前價格 = 最新收盤
  if (TL.info.fx) { TL.keep = [TL.dt.m, TL.ac.m, TL.ac.mo]; TL.dt.m = '0'; Object.assign(TL.ac, { m: '0', mo: '0' }); }        // 第 127 輪：外幣 ETF 不套新台幣的最低手續費（不存進設定）
  TL.cp.y = TL.info.dy != null ? String(TL.info.dy) : '';
  // 第 208 輪 A208-2（R1208）：ETF 沒有官方殖利率，只寫近一年配息率、不預填（有些 ETF 近一年的配息是前三年平均的好幾倍）
  TL.info.cy = E && E.dvc > 0 ? !(E.c > 0) ? '最新一天沒有成交，沒有配息率，請自行填入' : `近一年配息率 ${fmt(E.dvc / E.c * 100, 2)}%（過去的配息，不代表未來${E.y1 ? '；掛牌未滿一年' : dvmTxt(E) && '；' + dvmTxt(E)}），請自行填入` : '';
  const [o, h] = tlDvLoad(d, !!E);                                                     // 第 39 輪 F39-2；第 40 輪傳 ETF 旗標
  TL.info.dvh = h;
  // 第 197 輪：槓桿、反向、期貨 ETF（代號 L、R、U 結尾）的漲跌幅不是 ±10%；近一年配息和平常差很多時，成本殖利率下面加一行（y1 = 帶入值，改過就不寫）
  TL.info.lr = E && /[LRU]$/.test(code) ? '槓桿、反向、期貨 ETF 的漲跌幅規定不同' : '';
  TL.info.dm = [o.y1, !E || !o.y1 ? '' : E.y1 ? '掛牌未滿一年' : E.dvm >= 1.5 ? `近一年配息是${dvmTxt(E)}` : ''];
  // 第 274 輪 A274-1（R1402）：股利發放後又配股、減資，個股頁不計算比率（同 stock.js dvSumHTML 的 chg），這裡提醒
  if (!E && o.y1 && (d.ev || []).some(v => v.t !== '息' && v.k !== 'c' && !v.sp && Date.parse(last) - Date.parse(v.d) < 365 * 864e5)) TL.info.dm[1] = '近一年股本有變動，可能不準';
  Object.assign(TL.dv, o, { p: c, k: E ? 'e' : 's' });
}
// 第 115 輪 F114-5（R549）：帶入這檔的持股（holdLoad，不進網址）。持股沒變就不動，保留使用者改過的數字；平均成本已填其他筆或改過第 1 筆時不動。QA135-1：有股本變動的代號，第 1 筆還是帶入的數字就跟著更新（照提醒改好持股再回來，不留變更前的那一筆）
function tlHold() {
  const A = TL.ac, c = TL.info && TL.info.code, h = c && holdLoad()[c], key = h ? h.join() : '';
  if (key === (TL.hold || '')) return;
  TL.hold = key;
  const n = h ? String(h[0]) : '', p = h ? tlDec(BigInt(h[1]), 2) : '', now = A.p0 + '|' + A.n0;
  Object.assign(TL.dv, { n: n || '1000', cost: p });
  if ((now === '|' || now === A.h) && [1, 2, 3, 4, 5, 6, 7, 8, 9].every(i => !A['p' + i] && !A['n' + i]) || h && now === A.h && (App.latest.sp?.[c] || App.latest.cr?.[c])) Object.assign(A, { p0: p, n0: n, h: p + '|' + n });
  else if (A.h) A.h = h ? p + '|' + n : '';   // QA248-1（R1343）：不動填好的數字，只更新比對用的持股
}
// 第 135 輪 F135-3（R682）：畫面上的股數、成本就是這檔的持股時，寫和個股頁首同一句換算提醒；改過的數字不提醒。交給 holdSp 的一律是存著的持股，不是輸入框的字
function tlSp(I, n, p) {
  const h = I && holdLoad()[I.code], t = h && n === String(h[0]) && p === tlDec(BigInt(h[1]), 2) && holdSp(App.latest, I.code, h, I.e) + holdCut(App.latest, I.code, h);
  return t ? `<div class="flow-note">${t}${holdFix(t)}</div>` : '';
}
// 第 235 輪 B235-1（R1295）：平均成本算完直接存回持股，清空其他筆；存好寫出原本的數字。別的分頁改過持股時不存
const tlAcOk = c => !App.latest.sp?.[c] && !App.latest.cr?.[c];
function tlAcSave(b) {
  const c = TL.info.code, H = holdLoad(), h = H[c], A = TL.ac, t = ([n, k]) => `${fmt(n)} 股、${fmt(k / 100, 2)}`;
  if (!h || A.h !== tlDec(BigInt(h[1]), 2) + '|' + h[0]) return '持股已經改過，和第 1 筆不同，沒有存。請重新整理再算一次';
  H[c] = [Number(b.dataset.n), Number(b.dataset.k)];
  if (!holdSave(H)) return '這個瀏覽器無法儲存持股（可能是私密視窗或封鎖網站資料），沒有存';
  for (let i = 1; i < 10; i++) A['p' + i] = A['n' + i] = '';
  A.p0 = A.n0 = TL.hold = ''; tlHold();
  return `持股已改成 ${t(H[c])}（原本 ${t(h)}）`;
}
function tlInfo(I) {
  if (!I) return '';
  if (I.miss) return `<span class="muted small">找不到 ${esc(I.miss)} 的資料，請自行輸入價格</span>`;
  return `<span class="small"><a href="#/stock/${I.code}">${esc(I.name)} ${I.code}</a> ${md(I.d)} 收盤 <b class="num">${pfmt(I.c)}</b></span>${I.e ? '<span class="pill">ETF</span>' : ''}${I.fx ? '<span class="pill">外幣</span><span class="muted small">價格是外幣，本頁的「元」不是新台幣</span>' : ''}` +
    I.al.map(a => a.t === 'disposal' ? `<span class="pill al-d">${dspTxt(a.s, a.e, App.latest.stocks[I.code]?.dsp?.[1])}</span>` : '<span class="pill al-n">注意</span>').join('');
}
function tlDraw(tab) {
  const [title, form, out] = TL_VIEW[tab], st = TL[tab], I = TL.info, draw = () => out(st, I, tlToday());
  $('#view').innerHTML = pageTabsHTML('toolTabSeg', TL_TABS, tab) +
    `<section class="sec card"><div class="sec-h"><h2>${title}</h2>${tlInfo(I)}<span class="sp"></span><a class="chip" href="#/compare${I && I.code ? '/' + I.code : ''}">報酬率比較 →</a></div><div class="tl-form tl-${tab}" id="tlForm">${form(st, I)}</div></section>` +
    `<section class="sec card tl-out tl-o${tab}" id="tlOut">${draw()}</section><div class="muted small tl-foot">${TL_FOOT}${tab === 'pl' ? '成數、利率、計息與追繳門檻依各機構契約為準。本站不提供投資或借貸建議。' : '本站不提供投資建議。'}</div>`;
  onSeg('toolTabSeg', t => { history.replaceState(null, '', '#/tools/' + t + (TL.code ? '?c=' + TL.code : '')); tlDraw(t); });
  $('#tlForm').addEventListener('input', e => {
    const k = e.target.dataset.k;
    if (!k) return;
    st[k] = e.target.value;
    $('#tlOut').innerHTML = draw();
    const d = tlNum(st.d, 2), m = tlNum(I && I.fx ? TL.keep[0] : st.m, 0);
    if (tab === 'dt' && (k === 'd' || k === 'm') && d > 0 && d <= 10 && m >= 0) {
      localStore('fee', null, JSON.stringify({ d, m }));
      if (TL.ac.d != null) Object.assign(TL.ac, { d: st.d }, I && I.fx ? null : { m: st.m });   // 第 274 輪 A274-2（R1403）：平均成本頁開過的也跟著改，和自選、個股頁首的損益一致；QA274-1：兩格一起
    }
  });
  $('#tlForm').addEventListener('click', e => {
    const b = e.target.closest('button'), g = b && b.closest('[data-g]');
    if (g) { st[g.dataset.g] = b.dataset.v; tlDraw(tab); }
  });
  $('#tlOut').addEventListener('click', e => {
    const t = e.target.closest('button');   // R1453
    if (t?.id === 'tlAcS') { const m = tlAcSave(t); tlDraw(tab); $('#tlOut').insertAdjacentHTML('afterbegin', `<div class="flow-note" id="tlAcM" role="status" tabindex="-1">${m}</div>`); $('#tlAcM').focus(); }
    if (t?.id === 'tlAll') { $('#tlYr').classList.add('all'); t.remove(); }
  });
}
window.renderTools = async function (arg) {
  const [t0, q = ''] = String(arg || '').split('?'), code = (q.match(/(?:^|&)c=([^&]*)/) || [])[1] || null;
  if (TL.dt.d == null) Object.assign(TL.dt, tlFeePref(localStore('fee', null)));
  if (code !== TL.code) await tlLoad(code);
  tlHold();
  tlDraw(TL_VIEW[t0] ? t0 : 'dt');
};
