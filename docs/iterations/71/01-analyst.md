# 第 71 輪｜股票分析師：名詞連結收尾（Q70-4、Q68-2 剩下的；Q70-1 評估後列延伸）

- 時間：2026-12-09（三）台北時間；HEAD = 9e30b0d（第 70 輪已 push），工作目錄只有本檔新增。
- 起因：主流程選定主題「名詞連結收尾」，使用者已授權自動執行（D 照傾向）。
- 限制：12/10 要看 11 月營收、12/11 要看 `stocks/`、`etfp/` 大小與匯出耗時，所以**本輪只改前端（`site/`）**，不改收集、`check`、匯出、資料表、JSON。
- 依據：
  - 文件：`docs/iterations/README.md`；`70/01-analyst.md`（2-3、2-4 做法比較）、`70/02-pm.md` 第三節（Q70-1～Q70-4、Q68-2 剩下的）、`70/05-qa.md`（下一個 D461）。
  - 程式：`site/app.js`（`RANK_HELP`、`SCR_HELP`、`HELP_H2`、`HELP_L`、第 70 輪補行、`helpLinks`、`HELP_S`／`HELP_I`／`HELP_P`、`helpMore`、`noteHTML`）；`site/compare.js`（`renderCompare` 的圖例與點線說明行）；`site/stock.js`（`:371` 基本面估值說明 `val-note`、`renderBs`、`renderBt`）；`site/help.js`（`pos`、`roe`、`ixr`、`tr`）。
  - 測試錨點：`test_iter68`（`check_src`、`check_map`、`check_dom`、`check_rank`、`check_scr`、`check_files`、`KEEP_V`）、`test_iter70`（`B`、`old_app`、`_maps`、`check_src`、`check_map`、`check_dom`、`check_rank`、`check_scr`、`KEEP_V`、反證）、`app.js?v=` 鎖（`test_iter57:139`、`61:279`、`63:239`、`65:248`）。
- 資料：只讀 `site/data/`（12/08 資料日）。**沒有連資料庫；沒有對任何資料來源網站發請求；未執行 collect／catchup／history／export／setup-db；未讀 `.env`。**
- 副本實測（scratchpad `an71/`，`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`；測試以 `DB_SERVER=127.0.0.1,9` 執行，副本不連資料庫）：
  - `proto/`（傾向做法）：只套程式、不改測試時 **4 檔 FAIL**（`test_iter57`、`61`、`63`、`65`，都是 `app.js?v=` 雜湊）；改這 **4 行**後 `test_iter01`～`test_iter70` 70 檔 **0 FAIL**。diff：`an71/protoA.diff`。原型沒有寫進專案。
- 瀏覽器實測：副本 `an71/proto/site/` 以 `python3 -m http.server 8001 --bind 127.0.0.1` 靜態伺服，未碰 8000。頁面 `#/compare/2330,0050/w`、`#/stock/2330/fund`、`#/stock/0050`；寬度 1024、375、320。主控台 0 錯誤，`scrollWidth` = 視窗寬。結束後 8001 來源 `localStorage.clear()`（結果 `{}`），視窗重設 desktop＋light，分頁關閉，伺服已停止（`lsof` 8001、8002 無輸出）。
- 新編號：目前最大 **R289**、**D460**（`70/05-qa.md`）、**F70-4**、**Q70-4**。本文新增 **F71-1**、**R290～R294**、**Q71-1**、**D461～D465**。
- 用詞：本文與原型新增的字已對守則清單與 `test_iter61.WORDS` 比對，0 命中。

---

## 重點摘要

1. **本輪範圍（傾向）**：Q70-4＋Q68-2 剩下的兩項，共 3 個新連結位置，**只在 `app.js` 加 1 行**：
   ```js
   HELP_P.push(['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos'], ['ROE 用近 4 季淨利與平均權益', 'roe']);   // 第 71 輪：…（上一行的字不變）
   ```
   - 報酬率比較頁：點線說明行（「點線 = 證交所『發行量加權股價報酬指數』…」）行尾加「名詞說明 →」連 `ixr`。
   - 個股基本面頁首估值說明（`val-note`，收合說明「獲利大增時本益比會落到一年低點…」）之後加連結到 `pos`。
   - 季報卡 ROE 說明（`renderBs` 的收合說明「ROE 用近 4 季淨利與平均權益…」）之後加連結到 `roe`。
2. **不改 `stock.js`、`compare.js`、`help.js`**：`test_iter13`、`14` 的逐字鎖、`stock.js?v=`／`compare.js?v=`／`help.js?v=` 的 20 多處鎖都不碰。
3. **舊測試 4 行**（只換 `app.js` 雜湊，實測）；`test_iter68`、`test_iter70` **0 行**。
4. **行數**：`app.js` +1 行、`index.html` 改 1 行；新測試 `test_iter71` 約 120～160 行。
5. **Q70-1（合併對照表）不做，列延伸**：實際評估要改 `test_iter68` 約 12～15 行、`test_iter70` 約 15～20 行，合計約 30 行舊測試，比交辦估的「10 行以上」多一倍，而且使用者看不到任何差異（第二節 2-3、D462）。
6. **12/10、12/11 不受影響**：不改匯出、不需 `export`。

---

## 一、盤點（12/08 資料，副本實測）

### 1-1 Q70-4：報酬率比較頁

| 位置 | 現況 | 可接的方式 | 判斷 |
|---|---|---|---|
| 圖例 `div.kleg`「加權指數（不含息）」「加權報酬指數（含息）」 | `span.lg`，`helpLinks`／`helpMore` 的選擇器都不看 | 要在 `compare.js` 字面加 `helpA`，或新增選擇器 | 不採用：圖例一列已有 3 項，320 寬再加連結會擠；改 `compare.js` 要動 `compare.js?v=` 約 12 處鎖 |
| 表格列「加權指數（不含息）」「加權報酬指數（含息）」 | `td > b` | 同上 | 不採用：表格第一欄窄，連結會撐高列 |
| 點線說明行「點線 = 證交所…」 | `div.muted.small`，只在有 `ixr` 點線時出現 | `HELP_P` 已支援「開頭相同、接在行尾」 | **採用**：這行就是在解釋兩條加權線的差別，正是 `ixr` 詞條內容；`grep` 全站只出現 1 次 |
| 「加權報酬指數（含息）在 X 沒有資料…」 | 只在缺資料時出現 | — | 不加（不是常態） |

- `ixr` 詞條已寫「一般說的加權指數是價格指數，不含股息」，所以一個連結同時說明「不含息」與「含息」兩條線。

### 1-2 Q68-2 剩下的

| 位置 | 現況 | 判斷 |
|---|---|---|
| 個股基本面頁首估值說明（`stock.js:371`，`div.muted.small.val-note` 內是 `noteHTML`） | 沒有連結；說明裡寫「一年位置 = 近 242 個交易日中…」，正是 `pos` 詞條 | **採用**，用 `HELP_P` 開頭「獲利大增時本益比會落到一年低點」（`grep`：`app.js`、`stock.js`、`compare.js`、`tools.js` 只有 1 處；`finUp` 那行是 `div.small` 不是 `muted`，不會被選到） |
| 季報卡 ROE | 卡片標題「季報」連 `eps`；ROE 在 `renderBs` 的 3 格小卡與收合說明 | **採用收合說明**：開頭「ROE 用近 4 季淨利與平均權益」只有 1 處；小卡做法見 D463 |

- `test_iter13`、`14` 鎖的是 `stock.js` 的 `noteHTML` 字面；本輪用 `app.js` 的 `HELP_P` 在畫面更新後補，`stock.js` 一個字都不改，所以不受影響。
- `helpMore` 已用 `MutationObserver`（`subtree: true`），`renderBs` 在主畫面之後才插入的說明行也抓得到（實測 `#/stock/2330/fund` 7 個名詞連結，含 `pos`、`roe`）。

### 1-3 實測結果（副本 8001）

| 頁面 | 新連結 | 1024 | 375 | 320 |
|---|---|---|---|---|
| `#/compare/2330,0050/w` | `ixr`（點線說明行尾） | ✅ | ✅ | ✅ `scrollWidth` 320 |
| `#/stock/2330/fund` | `pos`、`roe` | ✅ | ✅ | ✅ `scrollWidth` 320 |
| `#/stock/0050` | 無新增（ETF 沒有估值說明、季報） | ✅ 3 個連結同前 | — | ✅ |

- 版面：兩個 `noteHTML` 說明行的 `<details>` 是區塊元素，連結（`'　' + helpA`）落在「說明 ▾」的下一行，前面有一個全形空白；展開後連結在全文之下。比較頁那行是純文字，連結接在行尾。見 D464。

---

## 二、做法

### 2-1 程式（傾向，`site/app.js`，`HELP_P` 定義之後新增 1 行）

```js
HELP_P.push(['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos'], ['ROE 用近 4 季淨利與平均權益', 'roe']);   // 第 71 輪：比較頁點線說明、基本面估值說明、季報卡 ROE 說明（上一行的字不變）
```

- 同第 70 輪「只加、不改上一輪的字」：`test_iter70._maps`、`check_dom` 用 `_grab` 只取 `const HELP_P` 那一段，補的行不影響；`app.count("第 70 輪") == 5` 不變（註解寫第 71 輪）。
- `helpMore` 不改，`helpLinks` 不改，對照表 `const` 不改。
- `index.html`：`app.js?v=` 換成新雜湊（原型為 `4b48b91e`，PG 以實際為準）。
- node 14：只用 `.push`，沒有新語法。

### 2-2 做法比較

| | **A：`HELP_P.push` 一行（傾向）** | B：改 `stock.js`／`compare.js` 字面直接加 `helpA` |
|---|---|---|
| 程式 | `app.js` +1 | `stock.js` 改 2 行、`compare.js` 改 1 行 |
| 舊測試 | 4 行（`app.js?v=`） | `stock.js?v=`、`compare.js?v=` 約 25 處鎖，加上 `test_iter13`、`14` 的 `noteHTML` 逐字、`test_iter68.check_src` 的 `noteHTML` 數 |
| 缺點 | 連結依文字開頭對照，原文改字就會失去連結（R290，新測試擋） | 舊測試多 |

### 2-3 Q70-1（合併對照表）評估：不做，列延伸

- 合併的意思：把第 70 輪的 3 行 `Object.assign`／`HELP_L.push` 與本輪的 `HELP_P.push` 併回各自的 `const`。
- 要改的舊測試（逐一讀過，未實跑）：
  - `test_iter68`：`H2`、`HL`、`RK`、`SC` 逐字常數（4～6 行）、`NO_SC`、`check_map` 的 `ranks - set(rk) == {"tv"}`、`check_rank` 的 `tv == zz == old`、`CASES`／`EXPECT` 第 0 例（`公司資料` 改成有連結：`OV_1`、`OV_0`）、反證「RANK_HELP 給 tv」與錨點 `lp: 'sbl' };`，約 **12～15 行**。
  - `test_iter70`：`B` 三行、`old_app`（找不到補行就回 False）、`_maps`／`check_rank`／`check_scr` 取補行的寫法、`check_src` 的 `app.count("第 70 輪") == 5`、反證「RANK_HELP 漏 tv」「SCR_HELP 漏 lyr」「HELP_L 加回市值」「排行 tv 沒有連結」，約 **15～20 行**。
  - 合計約 **30 行**，`app.js` 改約 8 行。
- 使用者看得到的差異：**沒有**（連結位置、文字完全相同）。
- 判斷：成本高、沒有可見效益；兩處對照目前由 `test_iter70.check_map` 取完整值保護。列 **F71-延伸a**，等下一次要大改名詞連結（例如 Q70-3 頁頭小卡）時一起做。見 D462。

---

## 三、功能（F71）

| 編號 | 內容 | 檔案 | 行數 |
|---|---|---|---|
| F71-1（Q70-4、Q68-2） | 比較頁點線說明（`ixr`）、基本面估值說明（`pos`）、季報卡 ROE 說明（`roe`）加「名詞說明 →」 | `site/app.js`、`site/index.html` | +1、改 1 |

---

## 四、規則與風險（R290 起）

| 編號 | 內容 | 處理 |
|---|---|---|
| R290 | 依文字開頭對照，`compare.js`、`stock.js` 那三句改字就失去連結，而且不會報錯 | `test_iter71` 檢查三個開頭在原始碼各出現正好 1 次、且是 `muted small` 那一行的開頭 |
| R291 | 開頭撞到別的說明行，連到錯的名詞 | 同上「正好 1 次」；`finUp` 那行（`div.small` 無 `muted`）不會被選到，測試用 DOM 替身確認 |
| R292 | `noteHTML` 行的連結落在「說明 ▾」下一行（`<details>` 是區塊） | D464；實測 320 寬不溢出 |
| R293 | 第 70 輪的 `HELP_P` const 被改到 | `test_iter70` 既有 `check_map` 會擋；`test_iter71` 再比 `const HELP_P` 字面不變 |
| R294 | 對照分在 `const`、第 70 輪補行、本輪補行三處，越來越分散 | F71-延伸a（Q70-1）；`test_iter71` 在 node 取「`const` ＋所有補行」的完整值驗證每個值都是名詞代號 |

---

## 五、舊測試影響（副本實測：4 檔 FAIL → 改 4 行後 70 檔 0 FAIL）

只換 `app.js` 雜湊（`dc0333a9` → 新雜湊）：

| 檔案:行 | 內容 |
|---|---|
| `test_iter57:139` | `OTHER_V` 的 `("app.js", "dc0333a9")` |
| `test_iter61:279` | `("app.js", "dc0333a9")` |
| `test_iter63:239` | `"app.js?v=dc0333a9"` |
| `test_iter65:248` | `"app.js?v=dc0333a9"` |

- `test_iter70:26` 的 `NEW_A = "dc0333a9"` **不改**：只在雜湊等於它時才做嚴格比對，之後自動不比（實測通過）。`test_iter68` 的 `NEW` 同理。
- D461 選 B（小卡）或 D464 選 B（改 `helpMore`）時，舊測試數不同，見各 D。

---

## 六、新測試 `test_iter71`（約 120～160 行）

- 逐字：補的那一行（同第 70 輪 `B` 的寫法）；`init`、`helpMore`、`helpLinks`、各 `const` 不變（改前重建：拿掉那一行後雜湊 = `dc0333a9`）。
- 對照：node 執行 `const HELP_P` ＋第 70、71 輪補行，結果 = 第 70 輪 4 項＋本輪 3 項；值都在 `help.js` 名詞代號內、不是組代號。
- 開頭：三個開頭在 `compare.js`、`stock.js` 各正好 1 次，前面緊接 `<div class="muted small` 開頭的元素（R290、R291）。
- DOM：沿用 `test_iter68.DOM`＋`test_iter70.RUN`，三種行（純文字行、含 `<details>` 的行、`div.small` 不含 `muted` 的 `finUp` 行）＋`#/help` 頁不加＋執行兩次不重複。
- 檔案：`index.html` 的 `?v=`，`stock.js`、`compare.js`、`help.js`、`app.css`、`tools.js` 雜湊不變。
- 用詞、README、`docs/iterations/README.md` 行；反證約 12 項。

---

## 七、待確認問題（Q71）

| 編號 | 內容 | 時機 |
|---|---|---|
| Q71-1 | `noteHTML` 說明行的連結在「說明 ▾」下一行，使用者若覺得不順，可改成放進 `<summary>`（D464 = B 的做法） | 使用者回饋 |

---

## 八、上線

- 只改 `app.js`、`index.html`；不需 `export`、不影響 12/10、12/11 的確認。
- 上線後看：`#/compare/2330,0050`（點線說明行尾）、`#/stock/2330/fund`（估值說明下、季報卡 ROE 說明下）各 1 個「名詞說明 →」，點了分別到 `#/help/ixr`、`#/help/pos`、`#/help/roe`。上櫃股票的比較頁仍有點線（對照加權報酬指數）；金融股季報卡仍有 ROE 說明行（內容說不計算），連到 `roe` 詞條，詞條也寫了金融保險不計算。

---

## 九、需要使用者決定的事項（D461 起；目前最大 D460）

| 編號 | 事項 | 選項 | 傾向 |
|---|---|---|---|
| **D461** | 本輪範圍 | **A**：Q70-4＋Q68-2 剩下的（比較頁點線說明 `ixr`、基本面估值說明 `pos`、季報卡 ROE 說明 `roe`），`app.js` +1 行、舊測試 4 行；B：A 再加季報卡 3 格小卡「ROE（近 4 季）」（`HELP_L.push`），小卡 3 格一列，320 寬會像第 70 輪市值小卡一樣換行變高（D454 = B 的前例） | **A 傾向** |
| **D462** | Q70-1 合併對照表 | **A**：本輪不做，列 F71-延伸a（約 30 行舊測試、畫面沒有差異）；B：本輪一起做 | **A 傾向** |
| **D463** | 用哪一種方式接 | **A**：`app.js` 加 `HELP_P.push` 一行（不改 `stock.js`、`compare.js`）；B：在 `stock.js`、`compare.js` 字面加 `helpA`（舊測試約 25 處以上） | **A 傾向** |
| **D464** | `noteHTML` 行的連結位置 | **A**：照 `helpMore` 現行做法接在行尾（落在「說明 ▾」下一行），`helpMore` 不改；B：`helpMore` 加判斷，遇到 `details.note` 改插在 `<summary>` 的「說明」之後（`helpMore` 改約 2 行，`test_iter70` 反證錨點 `MT` 可能要改 1 行） | **A 傾向** |
| **D465** | 舊測試 | **A**：同意第五節 4 行（只換 `app.js` 雜湊）；B：不同意 | **A 傾向** |

---

## 十、工作量估計（D461～D465 照傾向）

| 項目 | 行數 |
|---|---|
| `site/app.js` | +1 |
| `site/index.html` | 改 1 |
| `README.md`、`docs/iterations/README.md` | 各 +1～2 |
| 舊測試 | 改 4 |
| 新測試 `test_iter71` | 約 120～160 |

- 遠低於每輪 770／580 行上限。

---

## 十一、延伸與待辦更新

- **F71-延伸a（原 Q70-1）**：名詞連結對照合併回 `const`（`test_iter68` 約 12～15 行、`test_iter70` 約 15～20 行）；和 Q70-3 頁頭小卡一起做。
- **Q70-4**：本輪完成（點線說明行）；圖例、表格列不加（1-1）。
- **Q68-2**：本輪完成（`pos`、`roe`）後關閉。
- 不變：Q70-2、Q70-3、Q68-4。

## 使用者決定（2026-12-09，使用者授權自動執行，照分析師傾向）
- D461＝A、D462＝A、D463＝A、D464＝A、D465＝A（同意舊測試 4 行：test_iter57:139、test_iter61:279、test_iter63:239、test_iter65:248 只換 app.js 雜湊）。
