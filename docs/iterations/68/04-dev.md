# 第 68 輪｜Programmer：套用與驗證紀錄（各頁卡片名詞說明連結）

- 撰寫日期：2026-12-07（一），台北時間。
- 輸入：`68/01-analyst.md`、`68/02-pm.md`（驗收 46 條，F 類 32～45）、`68/03-design.md`（D431 = A、文末 D432 = A）、`68/03-design.diff`。
- 本輪 PG 只做 `git apply`，沒有手改任何程式、測試或文件（本檔除外）；沒有 `export`、`backup`、`collect`、`history`、`catchup`、`setup-db`；沒有連資料庫；`twstock` 層外部請求 0；沒有 git commit／push。

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 PID 4743 `python -m twstock serve`（8000，使用者的）；沒有 collect／history／catchup／export，繼續 |
| 套用前 | HEAD = `42ddb87`；`git status` 只有 `docs/iterations/68/` 未追蹤 |
| `git apply --check docs/iterations/68/03-design.diff` | 通過 |
| `git apply docs/iterations/68/03-design.diff` | 通過 |
| `git diff --numstat` | `README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 30／1、`site/index.html` 1／1、`tests/test_iter57.py`、`test_iter61.py`、`test_iter63.py`、`test_iter65.py` 各 1／1；新檔 `tests/test_iter68.py` 339 行。同設計第八節第 3 點 |
| `stock.js`、`help.js`、`app.css`、`tools.js`、`compare.js`、`twstock/` | 0 變更 |

## 二、驗證

### 1. 測試、雜湊、語法

- 全部測試（`DB_SERVER=127.0.0.1,9`，`for f in tests/test_iter*.py …`）：**68 檔 0 FAIL**。
- `test_iter68` 輸出：`test_src_map_dom`、`test_files_words_docs`、`test_data`、`test_contrast` 都 OK；`test_data` 印出 `latest.date = 2026-12-07`、`futures.name = 台指期近月`（對到 `basis`，D432 = A 的斷言通過）、`nx` 111 筆；反證 32 項都被擋下。
- `site/app.js` sha1 前 8 碼 `b66bd5bc` = `index.html` 的 `app.js?v=b66bd5bc`（同設計）；`?v=` 共 6 個。
- `node --check site/app.js` 通過。
- `git diff -U0 -- site/app.js`：`-` 1 行（`tvSel` 那行）、`+` 30 行（其中 1 行為空行）。
- 舊測試 `git diff -U0 -- tests/`：只有 4 行，皆為 `app.js` 雜湊 `b36a4124` → `b66bd5bc`（`test_iter57.py:139`、`test_iter61.py:279`、`test_iter63.py:239`、`test_iter65.py:248`），同 PM 二之七／D429。

### 2. 禁用詞

- `git diff -U0`（`site/`、`README.md`、`docs/iterations/README.md`）新增行對守則禁用詞 grep：0 命中（唯一含「借券賣出」的是例外詞，`HELP_H2` 的卡片標題）。
- 同一批新增行對 `test_iter61.WORDS`（含單字詞）：0 命中。
- 本檔完成後同樣 grep：0 命中。

### 3. 瀏覽器（8001 從 `site/` 靜態伺服，`?r=68`，內建瀏覽器）

連結集合 = `#view a[href^="#/help/"]` 的代號。

| 驗收 | 頁面 | 結果 |
|---|---|---|
| 32 | `#/today/ov` | `{quad, bias}` ✅ |
| 32 | `#/today/flow` | `{sx, inst}`；`inst` 只在「三大法人　上市」小卡 ✅ |
| 32 | `#/today/credit` | `{mt, pos}`；`mt` 在「看排行 →」之後，前面全形空白 ✅ |
| 32 | `#/today/fut` | `{basis}` ✅ |
| 33 | `#/bubble` | `{quad}` ✅ |
| 34 | `#/rank/n+` | 1 個 `inst`，`#tvSel.nextElementSibling` 就是它，不在 `.rk-q` 內 ✅ |
| 34 | `#/rank/tv`／`p+`／`sr`／`dtr` | 0 個／`lm`／`sr`／`dtr` ✅ |
| 35 | `#/rank/screen?roe=15&dr=50&pe=15&tv=0.5` | 「符合 55 檔」上方一行 = `名詞說明：ROE、負債比、每股淨值　本益比`（全形空白分隔），2 個連結 `#/help/roe`、`#/help/pe`；顏色淺色 `rgb(40, 109, 191)`、深色 `rgb(72, 139, 217)` ✅ |
| 35 | `#/rank/screen?tv=0.5` | 沒有「名詞說明：」那一行 ✅ |
| 36 | `#/etf/00981A` | `{pm}` ✅ |
| 37 | `#/watch`（`tw.watch = ["2330"]`，重新整理後） | 「即將除權息」卡：`h2`、說明、`名詞說明 →`（`nx`）✅。只改 hash 不重新整理時看不到卡（設計第九節第 5 點，既有行為） |
| 38 | `#/stock/2330/k` | `{adj, mn}`；「近期表現」列順序 `h2`、`至 12/07`、`名詞說明 →`、`.sp`、`比較 →` ✅ |
| 38 | `#/stock/2330/chip` | `{inst, big, margin, sbl, dtr, aetf}` ✅ |
| 38 | `#/stock/2330/fund` | `{band, rev, eps, fill}`；「股利與填息」列 `h2`、`名詞說明 →`、`.sp`、`試算 →` ✅ |
| 39 | 河流圖本益比 → 淨值比 → 本益比 | 標題跟著變，`band` 連結始終 1 個 ✅ |
| 40 | `#/stock/0050/k`、`#/stock/0050/fund` | 都是 `{tr, fill}`：含 `tr`、不含 `adj`、含 `fill` ✅（兩個網址的連結集合相同） |
| 41 | 點 `#/today/ov` 的 `quad` | 網址 `#/help/quad`，`#help-quad` 有 `on`、位置在頂部（`top` 63 px，固定頁首下方）；`#/help`、`#/help/roe` 0 個「名詞說明 →」（頁內只有既有的組導覽連結） ✅ |
| 42 | `#/today/ov` → `#/stock/2330/k` → `chip` → `fund` → 上一頁 ×3 回 `#/today/ov` | 集合 `{quad, bias}`，每個 `.sec-h`／`.l` 內 ≤ 1 個 ✅ |
| 43 | `#/compare/2330`、`#/tools/dt` | 0 個 ✅ |
| 44 | 2330 走勢滑過 K 線、泡泡圖滑過泡泡 | 主控台 0 錯誤；`helpLinks()` 手動執行 0.1 ms（基本面）、0.1 ms（走勢）、0.3 ms（泡泡圖），都 < 5 ms ✅ |

驗收 45：6 組 × 6 頁（`#/today/credit`、`#/rank/n+`、`#/rank/screen?roe=15&dr=50&pe=15&tv=0.5`、`#/etf/00981A`、`#/stock/2330/chip`、`#/stock/2330/fund`）

| 寬 × 主題 | 橫向溢出 | 連結折行 | 連結高度 | 排行連結可見、不在 `.rk-q` | 選股那一行 | 主控台錯誤 |
|---|---|---|---|---|---|---|
| 1024 淺色 | 0 | 0 | 14／18 px（單行） | ✅ | 單行、淺色藍 | 0 |
| 1024 深色 | 0 | 0 | 14／18 px | ✅ | 深色藍 | 0 |
| 375 淺色 | 0 | 0 | 14／18 px | ✅ | 18 px 單行 | 0 |
| 375 深色 | 0 | 0 | 14／18 px | ✅ | 深色藍 | 0 |
| 320 淺色 | 0 | 0 | 14／18 px | ✅ | 18 px 單行 | 0 |
| 320 深色 | 0 | 0 | 14／18 px | ✅ | 深色藍 | 0 |

- 375 淺色第一次量測時尺寸尚未生效（`innerWidth` 991），重新整理後在 375 重測，結果如上表；表中數值都是確認 `innerWidth` 等於目標寬度後的結果。
- 結束：8001 來源 `localStorage.clear()`、`sessionStorage.clear()`（各 0 筆）；視窗重設 desktop＋light；8001 已關（`lsof` 無監聽）；8000（PID 4743 `serve`）沒有被碰、仍在監聽。暫存只有 scratchpad 的 `pg68-http.log`。

## 三、偏差

- 程式、測試、文件：0 偏差，和 `03-design.diff` 完全一致；沒有自行修改。
- 觀察（不是缺陷、不改）：`#/stock/0050/k` 也出現 `fill`（0050 的 `k`、`fund` 兩個網址連結集合相同），驗收 40 只要求含 `tr`、不含 `adj`、`fund` 含 `fill`，符合。

## 四、待使用者決定

- 無（D433 未使用）。
