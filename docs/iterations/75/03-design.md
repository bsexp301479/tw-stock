# 第 75 輪｜System Analyst：ROE、負債比、每股淨值走勢延長到 12 季（F63-延伸a）設計

- 撰寫日期：2026-12-10（四）晚間，台北時間。HEAD = 05e9a44。
- 輸入：`75/01-analyst.md`（F75-1～F75-4、R316～R327、Q75-1～Q75-5；D487～D495 全 A）、`75/02-pm.md`（驗收 68 條、二之一逐字、二之七舊測試 41＋1 行、上線 13 步；D496 = A、D497 = A）、分析師原型 scratchpad `an75/`、PM 副本 `pm75/`。
- 產出：本檔與 `75/03-design.diff`（914 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不改 DDL**、沒有新 SQL（`export.py` 的 `SELECT` 數不變，`test_iter61.SELECTS` 照舊通過）；`docs/dblayout.md` 只改 PM 指定的 4 處（筆數先寫估計 28,900／30,900，PG 回補後以實數更正並記在 `04-dev.md`）。

### 守則與做法

- 原型在 scratchpad 副本 `sa75/proj/`（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`，保留 `site/data`；副本內 `git init` 當 baseline，`git diff` 產生本 diff，新檔用 `git add -N`）。第二份副本 `sa75/projnew/` 用 `an75/sim.py`（唯讀快照 `snap.pkl`）把 `site/data/stocks` 的 `bt` 重寫成第 75 輪格式（替身、不回補），用來跑「新格式」測試與瀏覽器。
- **外部請求 2 次**（D488 = A 使用者授權）：只經 `twstock/fetch.py` 的 `request`（`collectors/balance.fetch_balance`），**沒有**呼叫 `collect_balance`／`merge_balance`，**沒有連資料庫、沒有寫入**，沒有跑 history／collect／export。腳本 `scratchpad/sa75/probe111q4.py`，輸出 `sa75/probe111q4.log`。
- 副本不連資料庫（`DB_SERVER=127.0.0.1,9`）。瀏覽器只在 `sa75/projnew/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`；結束已清 `localStorage`、視窗重設 desktop＋light、關閉分頁、`pkill` 8002，`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8000（PID 4743 使用者的 `serve`）沒有碰。
- 正式專案只寫入本檔與 `03-design.diff`；沒有 git 寫入操作（只有 `git apply --check`），沒有讀 `.env`。

---

## 一、111Q4（2022Q4）資產負債表表頭實測（D488 = A，Q75-1 關閉）

| 市場 | 請求 | 結果 | 回應家數 | 耗時 | 缺值 |
|---|---|---|---|---|---|
| 上市（TWSE，`fetch_balance("TWSE", 2022, 4)`） | 1 | `parse_balance` 解析成功（無 `SchemaError`／`FetchError`） | **1,062** | 1.4 秒 | 資產、負債、權益總計、每股參考淨值 0 家空值；母公司權益 74 家「--」（個體報表，匯出時用權益總計代換，同 115Q3） |
| 上櫃（TPEx，`fetch_balance("TPEx", 2022, 4)`） | 1 | 解析成功 | **875** | 2.7 秒 | 四個必要欄 0 家空值；母公司權益 121 家「--」 |

- 2330（上市）五欄：資產 4,964,778,878、負債 2,004,290,011、母公司權益 2,945,653,195、權益總計 2,960,488,867（千元）、每股參考淨值 113.6 元，全部非空。
- 家數在 PM 預期範圍內（上市約 1,000～1,090、上櫃約 790～890）；`fetch.request_count()` = 2。
- **結論：相容**。照 D487 = A：回補兩行（16＋2 = 18 次）；說明全文、README、`dblayout`、`test_iter63:48、56、347` 都用 PM 二之一的 **2022 Q4 起版本**；**D497 不觸發**（替代文字未使用）。

---

## 二、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F75-1 | 回補 2023 全年季報（附掛資產負債表）16 次＋2022Q4 資產負債表 2 次（PG 執行） | 無程式 | 0 |
| F75-2 | `BT_QUARTERS`、新純函式 `bt_stock`、組裝行改呼叫 `bt_stock` | `twstock/export.py` | ＋12／−1 |
| F75-3 | `renderBt` 2 行新增＋3 行改字 | `site/stock.js` | ＋5／−3 |
| F75-3 | `cmpQtr` ＋1／改 2、註解 1、說明 1 | `site/compare.js` | ＋5／−4 |
| F75-3 | `stock.js?v=049b4b33` → **`749bde13`**；`compare.js?v=4e7e7d19` → **`c98ea0a0`** | `site/index.html` | ＋2／−2 |
| F75-4 | README 2 行；`docs/iterations/README.md` `113Q1`→`112Q1`＋第 75 輪一行；`dblayout` 4 處 | 文件 | ＋8／−5 |
| 舊測試 | 42 行（41＋D496 = A 的 `test_iter63:277`） | 18 檔 | ＋42／−42 |
| 新測試 | `tests/test_iter75.py` | 新檔 | ＋346 |

- 程式（`export.py`、`stock.js`、`compare.js`、`index.html`）合計 ＋24／−10，和 PM 估計（＋15／改 10）一致（「改」的行在 numstat 各算一＋一−）。
- `compare.js` 新雜湊 `c98ea0a0` 和分析師原型相同（`compare.js` 與原型逐字相同）；`stock.js` 因說明全文改成 PM 定稿（原型字句不同），雜湊從原型的 `e5e83fe1` 變成 `749bde13`。

---

## 三、逐檔改動

### 3-1 `twstock/export.py`（F75-2；逐字同 PM 二之一 A＝`an75/proto_export.diff`）

1. `FIN_QUARTERS = 8 …` 下一行新增 `BT_QUARTERS = 12                # 第 75 輪 F75-2：個股 bt（ROE、負債比、每股淨值走勢）的季數`。
2. `bs_trend` 之後、`bs_note` 之前新增 `bt_stock`（前後各 2 空行，共 10 行含空行）。
3. 個股 JSON 組裝行（HEAD `:2168`）`bs_trend(fin[code], bal[code], fb["t"], [r[0] for r in fb["q"]])` → `bt_stock(fin[code], bal[code], fb["t"])`，註解改 `# 第 63 輪 F63-2；第 75 輪 F75-2 改近 12 季、自帶季別 q`。
- 不改：`bs_trend`（含 docstring，`PY_DOC` 鎖）、`bs_stock`、`bs_screen`、`bs_note`、`bs_roe`、`bs_dr`、`bs_equity`、`fin_ni4`、`fin_stock`、`fin_screen`、`_load_*`、`fin`／`bs` 兩行、`screen.json` 的 `fin_screen` 呼叫行（`test_iter63 HASH_PY`、`test_iter52:380～381` 照舊通過）。

### 3-2 `site/stock.js`（F75-3；PM 二之一 C）

- `renderBt` 第 1 行改成 PM 的 3 行（前 2 行新增：量 `#finBox > .metrics.bs` 的 `clientWidth`；`T.q` 超過 8 季且寬度 < 404 時各陣列取 `slice(-8)`；第 3 行 `const Q = T.q ? T.q.map(k => [k]) : F.q`）。
- 說明全文 `full` 第 1、3 段字串改成 PM 定稿（2022 Q4 起版本）；第 2 段、`short`、標題、`:428` 呼叫行、`renderBt` 標頭註解、`renderFin`／`renderBs`／`renderRevenue` 都不變（`HASH_JS`、`JS_BT`、`JS_HDR` 照舊通過），`noteHTML` 字面呼叫仍 8 個。新增行不含 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`。

### 3-3 `site/compare.js`（F75-3；逐字同 PM 二之一 D＝`an75/proto_compare.diff`）

- `:84` 註解、`cmpQtr`（＋`const qs = x => x.bt.q || x.fin.q.map(r => r[0]);`，`Q` 取 `qs(x)` 聯集 `slice(-12)`，取值 `qs(x).indexOf(q)`）、說明「季線最多近 12 季，」。`drawQ`、圖例、十字線不改。

### 3-4 `site/index.html`

- 只換 `stock.js?v=` 與 `compare.js?v=`（各 = 改後檔案 sha1 前 8 碼）；`?v=` 仍 6 個、`https://` 仍 2 個。

### 3-5 文件（F75-4）

- `README.md`：`test_iter74` 那行之後新增 `test_iter75` 行；`- 第 74 輪收集錯誤訊息整理：` 那行之後新增第 75 輪說明行（逐字同 PM 二之一 F-2，2022Q4 版本）；第 63 輪那行不變。
- `docs/iterations/README.md`：`:17` 只把 `113Q1` 改 `112Q1`；第 74 輪那行之後新增第 75 輪一行（開頭逐字同 PM，後文為分析師、PM、SA 摘要；PG、QA 完成後由主流程補）。
- `docs/dblayout.md`：總覽表 `quarterly_financials` 21,498 → 28,900、`quarterly_balance` 23,483 → 30,900；`:737` 季報句補「（2023 Q1～2026 Q3；2023 年是第 75 輪回補）」；`:762` 資產負債表句改 2022 Q4 版本。DDL 小節 0 變更。**PG 回補後以 `SELECT COUNT(*)` 實數更正這 4 個數字**（PM 二之十一第 13 步；`test_iter63 DBL_R`、`test_iter75 DBL_F`／`DBL_TF` 用 `[\d,]+`，改數字不用改測試）。

---

## 四、舊測試（正好 42 行：`-` 42、`+` 42；D495 = A 41 行＋D496 = A 1 行）

- 以 Python 過濾 `l and l[0] in '+-'`（排除 `+++`／`---`）計算 `tests/` 下除 `test_iter75.py` 以外的 diff：＋42／−42。檔名與行號和 PM 二之七逐一相同：

| 檔名:行號 | 改法 |
|---|---|
| `test_iter52:509`、`53:531`、`54:408`、`55:485`、`61:279`、`66:21` | `compare.js` 雜湊 `4e7e7d19` → `c98ea0a0` |
| `test_iter56:261` | `stock.js` `049b4b33` → `749bde13` |
| `test_iter56:262` | `compare.js` → `c98ea0a0` |
| `test_iter57:139`、`60:190`、`64:173`、`67:21`、`68:22`、`70:27`、`71:25`、`72:29`、`73:28` | `stock.js`、`compare.js` 兩個雜湊 |
| `test_iter63:33、34、106、107、108、109、285、286、287、308、310、342、347` | 逐字同分析師 `an75/oldtests.diff` |
| `test_iter63:45、48` | `FULL` 改成 PM 二之一 C-2 定稿（2022 Q4 起版本） |
| `test_iter63:56` | `DBL_R` 改 2022 Q4 版本（= PM 二之一 F-5） |
| `test_iter63:240` | `compare.js?v=c98ea0a0` |
| `test_iter63:277`（D496 = A） | `    if not any("q" in x.get("bt", {}) for x in xs):` |
| `test_iter65:33、73、115、202、300、301` | 逐字同分析師 `an75/oldtests.diff` |
| `test_iter65:248` | `stock.js?v=749bde13` |

- 版本字串行只換雜湊；沒有表列以外的舊測試變更，也沒有表列以外的失敗 → **沒有新 D**。

---

## 五、新測試 `tests/test_iter75.py`（346 行，6 個 test、反證 36 項）

| test | 內容（驗收） |
|---|---|
| `test_export` | 從（可改壞的）原始碼取 `BT_QUARTERS`、`bs_trend`、`bt_stock` 執行：12 季全有 → `q` = 202304～202603、鍵順序、每格 = `bs_roe`／`bs_dr`／`_f` 且 = `bs_trend(…, q)`；跳 2 季 → 10 格不補 null；只有 5 季；只有損益表的季不在 `q`；非一般業 `{q, bv}`；拿掉 2022Q4 → 只有 2023Q4 的 `roe` 變 null；最後一格 = `bs_stock`、第 −5 格 = `*p`、`q[-8:]` = `fin_stock` 季別（3～7）；組裝行沿用 `test_iter63.check_wiring`，加 `BT_QUARTERS` 位置、`bt_stock` 逐字與位置、「第 75 輪」3 行（1、8） |
| `test_page` | node 執行 `renderFin`＋`renderBs`＋`renderBt`，替身 `clientWidth`：未定義／404 → 12 根、`近 12 季`；403 → 8 根（ROE、負債比、每股淨值都切最後 8 季）；10 季 1024 → 10 根、375 → 8 根；7 季 300 → 7 根；金控 12／8 根；舊格式（沒有 `q`）在 300 與未定義時和「改前 3 行」輸出逐字相同；`bs.q` 不符、長度不符、全部 null → 不畫；說明全文、`short` 逐字；`test_iter63.check_card` 照舊通過（9～16） |
| `test_compare` | node 執行整個 `compare.js` 的 `cmpQtr`：12 季＋10 季（1623 型）、新舊格式混用、聯集 14 季取最後 12、ETF／金控 `roe` 整列 null；註解＋函式逐字、說明「季線最多近 12 季，」、檔內不再有「近 8 季」（17～21） |
| `test_files_docs_words` | 6 個 `?v=` 都等於檔案 sha1、仍 6 個、`https://` 2 個、舊雜湊不在；README 兩行位置與逐字、第 63 輪那行不變；`112Q1`、第 75 輪行在第 74 輪之後；`dblayout` 4 處；禁用詞 ∪ `test_iter61.WORDS` 對新字串與本檔字串 0 命中（22～25、30） |
| `test_data` | `site/data` 沒有 `bt.q` 時印「略過」；有時檢查每檔 `bt` 鍵、`q` 嚴格遞增且在 `bs.q` 往前 12 個日曆季內、`q[-1] == bs.q`、長度、最後一格 = `bs`、第 −5 格 = `*p`、`bt` 檔數 = `bs` 檔數，2330／2881 已知值（`q` = 12 季時），印 12 季檔數與「最後 8 季和 `fin.q` 不同」檔數（41～46） |
| `test_contrast` | 36 項反證（見下） |

- 反證（PM 二之十二全部涵蓋）：匯出 11 項（`q` 拿掉、補滿 12 個日曆季、改用有損益表的季、`BT_QUARTERS` 改 8、新到舊、起點不是最新一季、非一般業也輸出 roe／dr、組裝行退回 `fin.q`、業別寫死 `ci`、`bt` 不限有 `bs`、`BT_QUARTERS` 換位置）；個股頁 11 項（`<= 404`、`< 403`、拿掉 `T.q.length > 8`、`slice(0, 8)`、只切 `q`、`const Q` 退回 `F.q`、舊格式也走 `q`、量錯元素、說明全文改字 2 項、`noteHTML` 改字面）；比較頁 4 項（只用 `fin.q`、仍取 8 季、依位置取值、說明仍寫近 8 季）；版本與文件 8 項（兩個 `?v=`、README 兩行、`113Q1`、第 75 輪行位置、`dblayout` 兩句）；用詞 2 項（詞表首詞、單字詞，動態取詞）。
- 「拿掉 `T.q.length > 8`」在行為上和原寫法等價（7 季以下 `slice(-8)` 不變），只能由逐字檢查擋下，已用 `check_src` 擋。
- 新測試 346 行（PM 估 260～360、上限 580；加舊測試 42 行共 388 行）。

---

## 六、實跑結果

| 項目 | 結果 |
|---|---|
| 正式目錄 `git apply --check docs/iterations/75/03-design.diff` | 通過（未套用） |
| 副本 (a)：目前真實舊格式 `site/data`，`test_iter01`～`test_iter75` 75 檔 | **0 FAIL**（`test_iter63`、`test_iter75` 的 `test_data` 印「略過」） |
| 副本 (b)：`an75/sim.py` 重寫成新格式 `site/data`（`bt` 1,987 檔，287,408 → 583,503 B），75 檔 | **0 FAIL**；`test_iter75`：有 `bt` 1,987 檔＝有 `bs`、`bt.q` 12 季 1,855 檔、最後 8 季和 `fin.q` 不同 0 檔；`test_iter63`：照新路徑檢查通過 |
| `test_iter75` 單獨 | 6 個 test ✅、反證 36 項全部擋下 |
| `?v=` | `stock.js?v=749bde13`、`compare.js?v=c98ea0a0` = 檔案 sha1 前 8 碼；其他 4 個不變 |
| 禁用詞 | diff 新增行（`test_iter75` 的詞表定義本身除外）與本檔 0 命中 |

---

## 七、瀏覽器抽驗（副本 `projnew`、8002、`?r=75`、替身新格式 JSON，淺色）

| 寬度 | `#/stock/2330/fund` | `#/stock/1623/fund` | `#/stock/2881/fund` | 比較頁 `#/compare/2330,1623,2881/w` |
|---|---|---|---|---|
| 1024（柱區 457 px） | 12 根、`近 12 季 ROE…`、`23Q4`～`26Q3`、最右 42.5、有切換鈕 | 10 根、`近 10 季` | 12 根、無切換鈕、`近 12 季每股淨值…；金融、保險等業別…` | — |
| 375（柱區 309 px） | 8 根、`近 8 季`、`24Q4`～`26Q3` | 8 根（`24Q3`～`26Q3`） | 8 根 | — |
| 320（柱區 254 px） | 8 根、`近 8 季` | — | — | 季線標題 `近 12 季 ROE…`、說明「季線最多近 12 季，…」 |

- 全部 0 橫向捲動；載入 `stock.js?v=749bde13`、`compare.js?v=c98ea0a0`；主控台 0 錯誤。替身資料不回補，所以 2330 最左 4 根 ROE 是「--」（回補後由 PG／QA 驗收 53）。
- 結束：`localStorage.clear()`、視窗 desktop＋light、分頁關閉、8002 已關（`lsof` 無輸出）；8000 未碰。

---

## 八、和 PM 的差異與發現

1. **沒有偏離**：程式、文件、舊測試都照 PM 二之一與二之七逐字；舊測試正好 42 行。
2. **驗收 13 的解讀**：說明全文本輪改字，舊格式的 `#finBox` 不可能和 HEAD 逐字相同；`test_iter75` 改為「和只換回 3 行程式（說明用現行版本）的寫法逐字相同」，再加 `test_iter63.check_card`（舊格式整套畫面）照舊通過。
3. **觀察（不需決定）**：手機寬切 8 季發生在長度檢查之前，所以 `bt` 某陣列長度和 `q` 不符、但兩者都 ≥ 8 時，窄螢幕仍會畫最後 8 格（寬螢幕不畫）。匯出由同一個 `bs_trend` 產生，長度一定一致，實際不會發生；照 PM 逐字不改，`test_iter75` 的長度不符案例用寬螢幕測。列 **Q75-7**（只記錄）。
4. `dblayout` 筆數用 PM 指定的估計值（28,900／30,900），PG 回補後更正。

---

## 九、風險

| 風險 | 處理 |
|---|---|
| 套用後、`export` 前 `site/data` 是舊格式 | D496 = A：`test_iter63`、`test_iter75` 資料檢查印「略過」，副本 (a) 已實跑 0 FAIL |
| 新 JSON＋舊快取 `compare.js` 會錯季（R319） | `compare.js?v=` 已更新；PG 冒煙確認載入 `c98ea0a0` |
| 111Q4 表頭 | 已實測相容（第一節）；回補時官方若臨時改版，`run_balance` 停下不寫入（R323） |
| 12/11 核對 | 本 diff 改匯出輸出，套用、回補、`export` 都在使用者 12/11 核對回報之後（D493 = A、R325） |

---

## 十、PG 上線步驟

- 照 PM 二之十一 PG 1～13 步，不另改；第 3 步 `git apply --check docs/iterations/75/03-design.diff` → `git apply`；第 6 步兩行回補都要跑（D497 未觸發）；第 13 步把 `docs/dblayout.md` 4 個估計數字換成實數。

---

## 需要使用者決定的事項

- **無新 D**（下一個可用仍是 D498）。Q75-1 已關閉（相容）；新增 Q75-7 只記錄。

## 回報摘要

- 111Q4：上市 1,062 家、上櫃 875 家，`parse_balance` 相容，2330 五欄非空；請求 2 次、DB 0 寫入。
- diff 914 行；舊測試 42 行（＋42／−42）；新雜湊 `stock.js` = `749bde13`、`compare.js` = `c98ea0a0`；新測試 346 行。
