# 第 68 輪｜System Analyst：各頁卡片加「名詞說明 →」（F68-1，F57-延伸a、Q57-1）設計

- 撰寫日期：2026-12-07（一），台北時間；HEAD = 42ddb87，工作目錄只有 `docs/iterations/68/` 未追蹤。
- 輸入：`68/01-analyst.md`（F68-1～F68-3、R248～R256、Q68-1～Q68-4；D423～D430 全 A）、`68/02-pm.md`（驗收 46 條、二之一逐字、二之七舊測試 4 行、R257～R259；文末 **D431 = A**：選股那一行名詞連結之間用全形空白 `　`）、原型 scratchpad `an68/protoB.diff`。格式參考 `67/03-design.md`。
- 產出：本檔與 `68/03-design.diff`（517 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **只改前端，不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`stock.js`、`help.js`、`app.css`、`tools.js`、`compare.js` 0 行。

### 守則與做法

- 原型在 scratchpad 副本 `sa68/repo/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`；副本內 `git init` 當 baseline，新檔 `git add -N` 後 `git diff` 產生本 diff）。副本跑測試時設 `DB_SERVER=127.0.0.1,9`，不連資料庫。改動前 `test_iter01`～`test_iter67` 67 檔 **0 FAIL**。
- 第二份乾淨副本 `sa68c/`（同樣 rsync）：`git apply --check` → `git apply` → 與原型 `diff -r`（排除 `.git`、`__pycache__`、`docs/iterations/68`）**0 差異** → 68 檔 **0 FAIL**（第五節）。
- 正式專案：只跑 `git apply --check docs/iterations/68/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**（`twstock` 層）、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa68/repo/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節；頁面既有的 CDN 圖表程式庫照常載入）；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8002 來源 `localStorage.clear()`（結果 `[]`）、視窗重設 desktop＋light、分頁關閉；8000、8001 沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F68-1 | 卡片標題、小卡、排行、選股加名詞說明連結（PM 二之一 A～C） | `site/app.js` | 30／1 |
| F68-1 | `app.js?v=b36a4124` → **`b66bd5bc`** | `site/index.html` | 1／1 |
| F68-2 | 新 `tests/test_iter68.py` | `tests/` | ＋339 |
| F68-3 | 待辦清理 | `02-pm.md` 第三節（本檔不另改） | 0 |
| 其他 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 68 輪 1 行（寫到設計為止） | 文件 | 2／0；1／0 |
| 其他 | 舊測試 4 行（D429，只換 `app.js` 雜湊） | `tests/` | 4 檔各 1／1 |

程式新增 29 行（含 1 空行）、改 2 行（`app.js` 1、`index.html` 1），遠低於上限 770；新測試 339 行（PM 估 150～250，上限 580，第九節第 1 點）。

---

## 二、逐檔改動

### 2-1 `site/app.js`（＋30／−1）

以 `an68/protoB.diff` 為底，**只依 D431 改 1 個字**：選股那一行 `.join('、')` → `.join('　')`。其餘和原型逐字相同；改後整檔 sha1 前 8 碼 **`b66bd5bc`**（原型 `df9af3a9`）。

| hunk | 位置 | 內容 |
|---|---|---|
| `-1036,0 +1037,3` | `RANK_GROUPS[1][1].push('dtr');` 之後 | 註解「第 68 輪 F68-1：排行對應的名詞…」＋`const RANK_HELP = {…}`（2 行，31 個鍵；`tv` 沒有） |
| `-1114 +1117` | `renderRank` 篩選列 `tvSel` 那行 | `</select>` 之後接 `${RANK_HELP[by] ? helpA(RANK_HELP[by]) : ''}`；同一行其他字元不動 |
| `-1397,0 +1401,5` | `SCREEN_CONDS` 結尾 `];` 之後 | 註解「第 68 輪 F68-1：選股條件對應的名詞…」＋`const SCR_HELP = {…}`（4 行，56 個鍵） |
| `-1492,0 +1501` | `renderScreen`，`${oscShare(conds, X, cnt, st)}` 之後 | 選股那一行（逐字見下） |
| `-2103,0 +2113,19` | `setupTheme` 之後、`// ─── 啟動` 之前 | 註解 2 行、`HELP_H2`（3 行，20 個鍵）、`HELP_L`（5 組）、`helpA`、`function helpLinks()`（11 行）、空行 |
| `-2120,0 +2149` | `init`，`new MutationObserver(stickHeads)…` 之後 | `  new MutationObserver(helpLinks).observe($('#view'), { childList: true, subtree: true });   // 第 68 輪 F68-1` |

選股那一行（D431 = A，逐字同 PM 二之一 C）：

```js
      ${(u => u.length ? `<div class="muted small" style="margin-top:8px">名詞說明：${u.map(i => `<a href="#/help/${i}" style="color:var(--blue)">${HELP.flatMap(g => g[2]).find(x => x[0] === i)[1]}</a>`).join('　')}</div>` : '')([...new Set(conds.map(c => SCR_HELP[c.id]).filter(Boolean))])}
```

- `helpLinks` 流程：網址以 `#/help` 開頭 → 直接返回（不標記）；否則取 `#view` 內 `div.sec-h > h2:not([data-hl])`、`.card.stat > .l:not([data-hl])`，每個先標 `data-hl="1"`，再以 `textContent.trim()` 查表：`h2` 全文相同查 `HELP_H2`；小卡 `.l` 開頭相同查 `HELP_L`。對到時：小卡在 `.l` 行尾加 `　`＋連結；`h2` 在父層有直屬 `.sp` 時插在 `.sp` 前，沒有時插在 `.sec-h` 最後。
- 連結插入本身會再觸發一次 `MutationObserver`，此時所有標題都已有 `data-hl`，不會再插、不會循環。換頁時 `#view` 內容整個重設，舊連結隨舊內容消失。
- 「註解 4 處」和 PM 二之一一致（`第 68 輪` 字樣在 `app.js` 正好 4 次，新測試鎖）。
- node 14：新片段沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`；`?.`、`flatMap` 可用；`node --check` 通過。
- `noteHTML` 定義與字面呼叫數（`app.js`＋`stock.js` 共 8）不變。

### 2-2 `site/index.html`

- `:13` `app.js?v=b36a4124` → `app.js?v=b66bd5bc`；其他 5 個 `?v=`（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` 4e7e7d19）不變；`?v=` 共 6 個。

### 2-3 文件

- `README.md`：測試指令接在 `test_iter67` 那行之後（`#` 前欄寬和上一行相同）、說明接在 `- 第 67 輪前端小項：` 那行之後，兩行照 PM 二之一 E 逐字。
- `docs/iterations/README.md`：第 67 輪那行之後加一行，開頭逐字 `- 第 68 輪（2026-12-07 使用者選 F57-延伸a 各頁卡片名詞說明連結，五角色）。`，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 4 行，D429 = A 已同意，在 diff 中）

| 檔案:行 | 改前片段 | 改後 |
|---|---|---|
| `tests/test_iter57.py:139` | `OTHER_V` 的 `("app.js", "b36a4124")` | `("app.js", "b66bd5bc")` |
| `tests/test_iter61.py:279` | `("app.js", "b36a4124")` | `("app.js", "b66bd5bc")` |
| `tests/test_iter63.py:239` | `"app.js?v=b36a4124"` | `"app.js?v=b66bd5bc"` |
| `tests/test_iter65.py:248` | `"app.js?v=b36a4124"` | `"app.js?v=b66bd5bc"` |

- 行號與 PM 二之七完全相同；`git diff -U0 -- tests/`（新檔除外）：`-` 4、`+` 4，每行只換 8 個雜湊字元。
- 不用改（實跑通過）：`test_iter67.py:20`（`OLD, NEW` 不同時不走嚴格分支）、`test_iter66.py:20`、`test_iter64.py:29`（`etfWatchPerf` 沒動）、所有 `stock.js?v=`、`help.js?v=` 鎖、`test_iter13`／`test_iter24` 的 `noteHTML` 鎖、`test_iter23`（動態雜湊）、node 抽 `renderRank`／`renderScreen` 的舊測試。**沒有二之七以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter68.py`（339 行，4 個 test、反證 32 項）

- 不連網、不連資料庫（node、讀檔）。沿用 `test_iter65` 的 `_grab`、`_node`（丟錯 → `"ERR"`）、`_mut`、`SHA`、`WORDS`（`test_iter61.WORDS` ∪ 守則禁用詞）、`T61.NODE14`。
- **期望對照表寫在測試裡**（`H2`、`HL`、`RK`、`SC`，逐字同 PM 二之一 A～C），和 node 取出的 `HELP_H2`、`HELP_L`、`RANK_HELP`、`SCR_HELP`、`helpA('x')` 整體比對。
- **改前原始碼**：`old_src(app)` 拿掉三段區塊（各以註解開頭定位，各 1 次）、選股那一行、`init` 那一行，並把篩選列尾巴換回 `</select>`；次數不符就失敗。現行檔 = `b66bd5bc` 時要求重建結果 = `b36a4124`，且 `difflib` `-U0` 為 `-` 1、`+` 30（驗收 3）；之後輪次改到其他地方時自動不比。
- **`helpLinks` 簡易 DOM 替身**（約 25 行 JS）：`El` 類別支援 `textContent`、`children`、`dataset`、`querySelectorAll`（逗號分隔、`>` 子層、`tag.class:not([data-x])`）、`querySelector(':scope > .sp')`、`insertAdjacentHTML('beforeend'|'beforebegin')`，輸出序列化成 HTML 字串和期望值逐字比對。`location.hash`、`$` 也是替身。真正的 `helpLinks`、`HELP_H2`、`HELP_L`、`helpA` 從原始碼取出原樣執行。
- **排行**：取 `renderRank` 篩選列從 `<select id="tvSel"` 到該行結尾，原樣當樣板字串在 node 執行（帶 `RANK_HELP`、`helpA`、`minTv`），改前片段（`old_src`）同樣執行作對照。
- **選股**：取選股那一行原樣當樣板字串執行，`HELP` 取自實際 `help.js`（`_grab(help, "HELP")`）。

| test | 內容 | 驗收 |
|---|---|---|
| `test_src_map_dom` | `check_src`：4 個對照表＋`helpA` 值逐字；各 `const` 定義 1 次、`function helpLinks` 1 次；選股那一行、`init` 那一行（且在 `init` 裡）、篩選列尾巴各 1 次；原 `stickHeads` 那行不變；`第 68 輪` 4 次；`noteHTML` 字面呼叫 8；新片段沒有 node 14 不支援語法 | 1、2、4、5、6 |
| | `check_old`：見上 | 3 |
| | `check_same`：`stock.js`、`app.css`、`tools.js`、`help.js`、`compare.js` 雜湊不變 | 6 |
| | `check_map`：R250 `HELP_H2` 每個鍵（`台指期近月` 除外）在 `app.js`（扣掉對照表本身）＋`stock.js` 以 `<h2>鍵</h2>`、`<h2 id="bandT">鍵</h2>`、`'鍵'` 出現；`淨值比河流圖（近一年）` 由 `BAND_NM` 的 `'淨值比'`＋`$('#bandT').textContent = nm + '河流圖（近一年）';` 組字（第九節第 2 點）；`台指期近月` = `latest.json` `futures.name`（檔案不存在時略過）。`HELP_L` 每個開頭以 `<div class="l">開頭` 或 `['開頭', `（ETF 持股頁小卡陣列）出現（第九節第 3 點）。R251 全部值都是 `help.js` 名詞代號、不是組代號。`RANKS` 32 個、只有 `tv` 不在 `RANK_HELP`；`SCREEN_CONDS` 65 個、不在 `SCR_HELP` 的恰好是 9 個 | 7～11 |
| | `check_dom` 10 個情境：①總覽（`h2` 沒有 `.sp` → 連結在 `.sec-h` 最後；小卡 `市場寬度…` 行尾 `　`＋`bias`；`公司資料` 標記不插）②`股利與填息` 有直屬 `.sp` → 連結在 `.sp` 前、`試算 →` 不動 ③`資金象限（說明）` 不插、` 資金象限 ` 插（`trim`）④`信用交易 12/07（股票，不含 ETF）`＋「看排行 →」→ 行尾 `　`＋`mt`；`信用交易` 不插 ⑤執行兩次 = 執行一次 ⑥`#/help/roe`、⑦`#/help`（組標題「信用交易」）→ 0 連結、0 `data-hl` ⑧`summary.sec-h > h2`、非 `.stat` 的 `.l` 不處理 ⑨`.sp` 不是直屬 → 放最後 ⑩換頁（總覽 → 基本面）= 只執行基本面，沒有殘留 | 12～17 |
| | `check_rank`：`n+` = 改前＋`inst` 連結逐字；`tv`、未知排行 = 改前逐字；`p+`、`dv`、`rs20`、`mr`、`lp` → `lm`、`exd`、`rs`、`margin`、`sbl` | 18、19 |
| | `check_scr`：`roe、dr、pe、tv` 輸出逐字同驗收 20（全形空白分隔）；`tv、mc`、沒有條件 → 空字串；`pe、roe` → 順序 `pe`、`roe`；`roe、ry、gmy` → `roe`、`rev`（去重） | 20～22 |
| `test_files_words_docs` | `check_files`：6 個 `?v=` = 檔案 sha1（`app.js` 動態算，其他 5 個固定），沒有 `app.js?v=b36a4124` | 23 |
| | `check_words`：`app.js` 含 `第 68 輪` 或 `名詞說明` 的行、README 兩行新行、`docs/iterations/README.md` 第 68 輪行，對詞表 0 命中 | 29 |
| | `check_docs`：README 兩行緊接第 67 輪那兩行、各 1 次；第 68 輪行緊接第 67 輪行、只有 1 行 | 27 |
| `test_data` | 讀實際 `site/data/latest.json`，印 `latest.date`、`futures.name`（是否對到 `basis`）、`nx` 筆數；檔案不存在印「略過」 | 30 |
| `test_contrast` | 反證 32 項（下表） | 28 |

實際資料輸出（12/07 匯出）：`latest.date = 2026-12-07；期貨卡標題 futures.name = 台指期近月（對到 basis）；即將除權息 nx 111 筆`（同 PM 核對）。

### 4-1 反證（32 項，PM 二之十一要求的都在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | 標題改一個字（`股權分散` → `股權分佈`） | `check_map` |
| 2 | 代號打錯（`margin` → `margn`） | `check_map` |
| 3 | 用組代號（`類股指數: 'flow'`） | `check_map` |
| 4 | `RANK_HELP` 多一個不存在的排行 | `check_map` |
| 5 | `RANK_HELP` 給 `tv` | `check_map` |
| 6 | `SCR_HELP` 漏 `roe` | `check_map` |
| 7 | 小卡開頭不在原始碼（`每單位淨値`） | `check_map` |
| 8 | 拿掉 `#/help` 判斷 | `check_dom` |
| 9 | 拿掉 `data-hl`（執行兩次變 2 個） | `check_dom` |
| 10 | `h2` 改用 `startsWith`（`資金象限（說明）` 也插） | `check_dom` |
| 11 | 小卡改用全文相同 | `check_dom` |
| 12 | 拿掉 `trim` | `check_dom` |
| 13 | 插到 `.sp` 之後 | `check_dom` |
| 14 | 小卡連結前沒有全形空白 | `check_dom` |
| 15 | `subtree: true` 拿掉 | `check_src` |
| 16 | `helpA` 拿掉 `nw` | `check_dom` |
| 17 | `helpA` 改文字 | `check_rank` |
| 18 | 排行連結不分 `tv` | `check_rank` |
| 19 | 選股不去重 | `check_scr` |
| 20 | 沒名詞仍輸出空的「名詞說明：」 | `check_scr` |
| 21 | 分隔用「、」（不是 D431 定案的字） | `check_scr` |
| 22 | 顏色不是 `var(--blue)` | `check_scr` |
| 23 | 選股依代號排序（不是 `conds` 順序） | `check_scr` |
| 24 | 同一行多改一字（篩選列 `aria-label`） | `check_old`（`strict=True` 比對） |
| 25 | 新片段用 `.at(` | `check_src` |
| 26 | `?v=` 沒更新 | `check_files` |
| 27 | `stock.js` 被改 | `check_same` |
| 28 | 註解有詞表詞（`sorted(WORDS)[0]` 動態取詞，不寫字面） | `check_words` |
| 29 | README 說明行有詞表詞（`sorted(WORDS)[-1]`） | `check_words` |
| 30 | README 測試指令缺 | `check_docs` |
| 31 | README 說明行缺 | `check_docs` |
| 32 | 第 68 輪行缺 | `check_docs` |

---

## 五、驗證結果

| 項目 | 結果 |
|---|---|
| 副本改動前 `test_iter01`～`test_iter67` | 67 檔 0 FAIL |
| 原型副本 `sa68/repo/` 套用後 `test_iter01`～`test_iter68` | **68 檔 0 FAIL** |
| 乾淨副本 `sa68c/`：`git apply --check`、`git apply`、與原型 `diff -r` | 通過、通過、0 差異 |
| 乾淨副本 `test_iter01`～`test_iter68` | **68 檔 0 FAIL**；`node --check site/app.js` 通過 |
| 正式目錄 `git apply --check docs/iterations/68/03-design.diff` | 通過（未套用） |
| `test_iter68` 單獨 | 4 個 test OK、反證 32 項都被擋下 |
| 雜湊 | `app.js` `b66bd5bc`（原型 `df9af3a9`，差在 D431 的 1 個字） |

---

## 六、驗收對照（PM 二之五，46 條）

| 驗收 | 如何滿足 |
|---|---|
| 1、2、4、5 | `check_src` |
| 3 | `check_old`（`-U0`：`-` 1、`+` 30） |
| 6 | `check_same`、`check_src`（`noteHTML` 8）；第一節 numstat（`twstock/` 0） |
| 7～11 | `check_map` |
| 12～17 | `check_dom` |
| 18、19 | `check_rank` |
| 20～22 | `check_scr` |
| 23 | `check_files` |
| 24、25 | 第一節、第三節 numstat |
| 26 | 第五節 |
| 27、29 | `check_docs`、`check_words` |
| 28 | 第四節（驗收 1～23、27、29 與反證） |
| 30 | `test_data` |
| 31 | 新測試只用 node 與讀檔 |
| 32～45 | 第七節（SA 原型抽樣；PG 冒煙、QA 完整 6 組於 8001） |
| 46 | 本輪 SA 0 請求、0 寫資料庫；上線後 ⏳ |

---

## 七、瀏覽器原型檢查（8002，副本 `site/`，`?r=68`）

「連結集合」= `#view a[href^="#/help/"]` 的代號（依 DOM 順序）。

| 檢查 | 結果（對照 PM 驗收） |
|---|---|
| 載入 | `app.js?v=b66bd5bc`；每個連結文字都是 `名詞說明 →` |
| `#/today/ov`、`flow`、`credit`、`fut` | `{bias, quad}`、`{inst, sx}`、`{mt, pos}`、`{basis}`（驗收 32） |
| `#/bubble` | `{quad}`（驗收 33） |
| 排行 | `#/rank/n+` 1 個 `inst`，`#tvSel` 的下一個元素就是 `<a class="muted small nw" href="#/help/inst">名詞說明 →</a>`、不在 `.rk-q` 裡；`#/rank/tv` 0 個；`p+` → `lm`、`sr` → `sr`、`dtr` → `dtr`（驗收 34） |
| 選股 `?roe=15&dr=50&pe=15&tv=0.5` | 一行文字 `名詞說明：ROE、負債比、每股淨值　本益比`，2 個連結 `#/help/roe`、`#/help/pe`，下一個元素是 `#scrRes`（「符合 N 檔」）；顏色深色 `rgb(72, 139, 217)`、淺色 `rgb(40, 109, 191)`；`?tv=0.5` 沒有這一行（驗收 35） |
| `#/etf/00981A` | `{pm}`（驗收 36） |
| 自選（`tw.watch = ["2330"]`，重新載入後） | 「即將除權息」標題列：`h2`、副標題、`名詞說明 →`，連結集合 `{nx}`（驗收 37） |
| `#/stock/2330/k` | `{adj, mn}`；「近期表現」列順序 `H2`、`SPAN.muted small`、`A.muted small nw`、`SPAN.sp`、`A.cmp-go（比較 →）`（驗收 38） |
| `#/stock/2330/chip` | `{inst, big, margin, sbl, dtr, aetf}`（驗收 38） |
| `#/stock/2330/fund` | `{band, rev, eps, fill}`；「股利與填息」列 `H2`、`名詞說明 →`、`.sp`、`試算 →`（驗收 38） |
| 河流圖切淨值比再切回 | 標題 `本益比…` → `淨值比…` → `本益比…`，`band` 連結始終 1 個（驗收 39） |
| `#/stock/0050/k`、`#/stock/0050/fund` | 都是 `{tr, fill}`（ETF 個股頁同一畫面含「近期表現（含息）」與「配息與填息」）；不含 `adj`（驗收 40） |
| 點 `#/today/ov` 的 `quad` | 網址 `#/help/quad`，`#help-quad` class `help-t on`、距頂 63 px；`#/help`、`#/help/roe` 0 個「名詞說明 →」、0 個 `data-hl`（只有名詞說明頁本身的組導覽連結）（驗收 41） |
| 重複切換 | `#/today/ov` → `#/stock/2330/k` → `chip` → `fund` → `history.go(-3)` 回 `#/today/ov`：集合 `{bias, quad}`，每個 `.sec-h`／`.l` 直屬連結最多 1 個（驗收 42） |
| `#/compare/2330`、`#/tools/dt` | 0 個（驗收 43） |
| 效能 | `#/stock/2330/k` 主控台執行 `helpLinks()` **0.200 ms**；全程主控台 0 錯誤（驗收 44） |
| 320 淺色 | 6 頁（`#/today/credit`、`#/rank/n+`、選股、`#/etf/00981A`、`#/stock/2330/chip`、`fund`）`scrollWidth` = 320；每個連結只有 1 個 client rect（不斷行）；排行連結在 `x` 146～208、寬 62，看得到（驗收 45 抽樣） |
| 375 深色 | 同 6 頁 `scrollWidth` = 375；不斷行；「名詞說明 →」`rgb(167, 167, 167)`、選股連結 `rgb(72, 139, 217)`；主控台 0 錯誤（驗收 45 抽樣） |
| 結束 | 8002 來源 `localStorage.clear()` → `[]`；視窗 desktop＋light；分頁關閉；`pkill` 後 8002、8001 `lsof` 無輸出；8000 沒碰 |

- 完整 6 組（1024／375／320 × 淺色／深色）由 PG 冒煙、QA 實測於 8001。
- 自選頁要**重新載入**才會讀到新設的 `tw.watch`（`App.watch` 啟動時讀一次）；QA 做驗收 37 時先設值再重新整理。

---

## 八、套用步驟（PG）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束。
2. `git apply --check docs/iterations/68/03-design.diff` → `git apply docs/iterations/68/03-design.diff`；失敗就停下。
3. `git diff --numstat` 應同第一節（9 檔：`README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 30／1、`site/index.html` 1／1、舊測試 4 檔各 1／1、`tests/test_iter68.py` 339／0）。
4. 全部測試 `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：68 檔 0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 32～45 的 1024 寬＋320 寬）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不需要** `export`／`backup`／`collect`；不 commit。

---

## 九、SA 說明與待決

1. **新測試 339 行**，超過 PM 估計 150～250 行（上限 580 以內）：主要是 4 個期望對照表（逐字，約 15 行）、DOM 替身（約 25 行）與 10 個情境的逐字期望值、32 項反證。沒有超過上限，不另開 D。
2. **驗收 7 的 `淨值比河流圖（近一年）` 不以字面出現在原始碼**：它是 `stock.js` `renderBand` 用 `BAND_NM.pb[0]`（`'淨值比'`）＋`'河流圖（近一年）'` 組出來的。`check_map` 對「河流圖（近一年）」結尾的鍵另外檢查 `BAND_NM` 有前綴、且組字那行存在；瀏覽器實測切換後連結仍在（第七節）。
3. **驗收 8 的 `每單位淨值` 不是 `<div class="l">每單位淨值` 寫法**：ETF 持股頁小卡由陣列 `[['淨資產', …], ['每單位淨值', …], …].map(… <div class="l">${l}</div> …)` 產生，`check_map` 接受 `['開頭', ` 寫法（扣掉 `HELP_L` 本身，反證 7 擋下）；瀏覽器實測 `.card.stat > .l` 對到（第七節）。
4. **驗收 7 的 `台指期近月` 依 PM 寫法斷言**：`latest.json` 存在且 `futures.name` 不是 `台指期近月` 時 `test_iter68` 會 FAIL（R257 畫面不報錯，但測試會提醒要改對照表）；`site/data` 不存在時略過。見 D432。
5. **自選頁要重新載入才讀新的 `tw.watch`**（第七節最後一點），不是本輪行為。
6. 沒有規格外變動：舊測試正好 4 行、程式字串除 D431 的 1 個字外和原型逐字相同、沒有其他檔案要改。
7. **12/11 確認**：只改前端，不改匯出、收集、`check`、資料表、JSON；不影響 `stocks/`、`etfp/` 大小與匯出耗時。

### 需要使用者決定的事項（D432 起；目前最大 D431）

| D | 問題 | 選項 | SA 傾向 |
|---|---|---|---|
| **D432** | 期貨官方名稱改了（`futures.name` 不再是 `台指期近月`）時，`test_iter68` 要不要 FAIL | **A** 照 PM 驗收 7 斷言（改名時測試 FAIL，提醒同步改 `HELP_H2`；畫面本身不報錯）；B 只在 `test_data` 印出、不斷言（測試不受資料影響） | **A**：名稱多年未變，改名時測試會直接指出要改哪一個對照，和 R250「標題改字被測試擋下」一致；目前實際資料 = `台指期近月`，0 FAIL |

## 使用者決定（2026-12-07）
- D432＝A：期貨官方名稱不再是「台指期近月」時，`test_iter68` 斷言失敗，提醒同步改對照表。
