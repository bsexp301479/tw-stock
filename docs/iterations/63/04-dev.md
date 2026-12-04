# 第 63 輪｜PG：實作與上線紀錄（ROE、負債比、每股淨值近 8 季走勢 F52-延伸c）

- 撰寫日期：2026-12-05（週六）00:06～00:20 台北時間。
- 依據：`63/02-pm.md`（驗收 52 條、二之二回補規格、二之十一 PG 步驟）、`63/03-design.md`（第十二節 PG 步驟；D380 = A）、`63/03-design.diff`（543 行）。
- 前提：使用者 12/04 同意 D378 = A（PG 備份後自行執行回補 2023Q4 資產負債表，2 次請求；被權限擋下才改由使用者執行）；使用者不在，已授權自動跑完本輪。每晚收集由使用者手動執行，沒有排程。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - PG 只有 1 次 `backup`、1 次 `history --only balance`（**2 個外部請求**，經專案程式）、1 次 `export`；沒有 `setup-db`、`collect`、`catch-up`。寫 DB 只有回補新增的 2023Q4 列。
  - 沒有碰 8000（使用者的 `twstock serve`，PID 4743，全程都在）；8001 只在冒煙時開，結束已關閉。
  - 唯讀核對用正式專案 `twstock.db.connect()` 包一層「只允許 SELECT」的游標（腳本在 scratchpad，不在專案內）。

---

## 〇、執行前

- 00:06 `pgrep -fl twstock` 只有 PID 4743（8000 的 `twstock serve`）；`git status --short` 只有 `?? docs/iterations/63/`；HEAD = e9e6c77（第 62 輪）。

## 一、備份

- 00:06:41 `python3 -u -m twstock backup` → `✅ 備份完成並通過 RESTORE VERIFYONLY：/Users/wudongliang/ClaudeWorkSpace/_backups/TwStock_20261205_000641.bak（145.0 MB）`（152,018,944 B），約 10 秒，rc 0。

## 二、套用

- `git apply --check docs/iterations/63/03-design.diff` 通過 → `git apply`，沒有警告，**沒有手動修改程式**。
- `git diff --numstat` 與新檔：

  | 檔案 | 加／減 | 設計第一節／第十二節 |
  |---|---|---|
  | `README.md` | 2／0 | 2／0 |
  | `docs/dblayout.md` | 2／2 | 2／2 |
  | `docs/iterations/README.md` | 1／0 | 1／0 |
  | `site/index.html` | 1／1 | 1／1 |
  | `site/stock.js` | 24／0 | 24／0 |
  | `tests/test_iter56.py` | 1／1 | 1／1 |
  | `tests/test_iter57.py` | 1／1 | 1／1 |
  | `tests/test_iter60.py` | 1／1 | 1／1 |
  | `twstock/export.py` | 10／0 | 10／0 |
  | `tests/test_iter63.py`（新） | 363 行 | 363 |

- 舊測試 `git diff -U0 -- tests/`（不含新檔）：**`-` 3、`+` 3**，hunk 只有 `test_iter56.py:261`、`test_iter57.py:139`、`test_iter60.py:190`，每行只把 `70ca8700` 換成 `96757972`。與設計第三節、PM 二之七相同。
- `?v=`：`shasum site/stock.js` 前 8 碼 **96757972** = `index.html` 的 `stock.js?v=`；其他 5 個不變。
- 程式只有 `twstock/export.py`、`site/stock.js`、`site/index.html`；`collectors/`、`catchup.py`、`fetch.py`、`health.py`、`db.py`、`__main__.py`、`app.js`、`app.css`、`help.js`、`tools.js`、`compare.js` 0 變更。

## 三、測試（回補前）

- 00:06～00:08 `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：`test_iter01`～`test_iter63` 63 個檔，**0 FAIL**。
- `test_iter63` 5 個 test 全部 ✅、反證 40／40 擋下；`test_data` 印「（尚未用第 63 輪匯出，略過實際資料）」，依設計。

## 四、回補（`logs/backfill_balance_63.log`）

- 回補前唯讀 SELECT：`quarterly_balance` **21,513** 列，2024Q1～2026Q3 共 11 季（各季上市 1,025～1,088、上櫃 832～900），2023 年 0 列。
- 00:09:00 再 `pgrep -fl twstock` 只有 PID 4743 → 執行（逐字，沒有被權限擋下）：

  ```
  python3 -u -m twstock history --start 2023-10-01 --end 2023-12-31 --only balance 2>&1 | tee logs/backfill_balance_63.log
  ```

- 輸出全文（00:09:01～00:09:07，約 7 秒）：

  ```
  📑 資產負債表：待抓 2 次（季別 × 市場）；⏱️  預估約 0.1 分鐘
      📑 TWSE 2023Q4 資產負債表：回應 1082 家，新增或更正 1082 家
      📑 TPEx 2023Q4 資產負債表：回應 888 家，新增或更正 888 家
  🎉 補抓完成！
  ```

- 停止條件逐項：待抓 2 次 ✅；沒有 `⏭️`／`❌`／`⚠️`／「略過」（grep 0 行）✅；上市 1,082（1,070～1,095）✅；上櫃 888（878～898）✅；合計 1,970（1,950～1,990）✅；有 `🎉` ✅。**請求 2 次**。

## 五、回補後唯讀核對（驗收 32～36）

| 項目 | 期望 | 實際 | 結果 |
|---|---|---|---|
| 2023Q4 列數 | = log | 上市 1,082、上櫃 888（依目前 `stocks.market_type` 分組），`updated_at` 2026-12-04 16:09（UTC） | ✅ |
| 總列數 | 21,513 + 1,970 = 23,483 | **23,483** | ✅ |
| 其他 11 季 | 回補前後相同 | 2024Q1～2026Q3 × 上市／上櫃 22 組的列數與 `MAX(updated_at)` 全部相同 | ✅ |
| 2330 2023Q4 | 資產 5,532,371,215、負債 2,049,108,368、母公司權益 3,458,913,627、權益總計 3,483,262,847、每股淨值 133.38 | 完全相同 | ✅ |
| 2881 2023Q4 每股淨值 | 54.91 | 54.91 | ✅ |
| `bs_roe` 2330 2024Q4 | 30.3 | `(30.3, None)` | ✅ |
| 一般業 2024Q4 可算 | 約 1,927（±10） | **1,927**（最新業別為 `ci` 且有 2024Q4 季報的 1,942 檔中；設計的 1,941 是以輸出的 `fin.q` 計） | ✅ |

- `docs/dblayout.md` `:47`、`:762` 設計預寫的 23,483 = 實數，**不需更正**。

## 六、export（`logs/iter63_pg_export.log`）

- export 前（12/04 22:16:47 那次匯出）：`stocks/` 2,002 檔 49,655,830 B；`etfp/` 370 檔 5,997,532 B；`stocks/2330.json` 33,815 B；`latest.json` 849,155 B；`screen.json` 541,648 B。
- 00:09:27 再確認 `pgrep` 只有 PID 4743 → `python3 -u -m twstock export > logs/iter63_pg_export.log 2>&1` → rc 0，**耗時 31.7 秒**（程式印出；外部計時 32.1 秒；第 61 輪 33.8 秒）。
- `✅ 匯出完成：資料日 2026-12-04，個股 2002 檔，類股 34、產業鏈 39、概念 14，台指期 500 天，latest.json 829 KB`。
- 📌 `資產負債表 2026Q3：個股 1,987 檔；一般業 ROE 1,923／1,945 檔、負債比 1,945／1,945 檔`，和第 61 輪 log 那行逐字相同（`bs` 不受回補影響，R201）。
- ⚠️ 只有既有的「找不到除權息／減資事件 4 筆」（1435、5236、8105、8908，與前幾輪相同）。

## 七、export 後測試與核對（驗收 38～42）

- export 後再跑全部測試：63 個檔，**0 FAIL**；`test_iter63.test_data` 這次實際檢查，印 `有 bt：1,987 檔（= 有 bs）；一般業 8 季 ROE 都有值 1,812 檔；舊檔（不在這次匯出）0 檔`。

| 驗收 | 期望 | 實際 | 結果 |
|---|---|---|---|
| 38 | 有 `bt` = 有 `bs`（1,987）；`bt` 緊接 `bs`；長度 = `len(fin.q)`；一般業三鍵、其他只有 `bv` | 有 `bs` 1,987、有 `bt` 1,987，0 不一致；鍵 `roe`／`dr`／`bv` 1,945 檔、只有 `bv` 42 檔 | ✅ |
| 39 | `bt.*[-1]` = `bs.*`；去年同季在 `fin.q` 時第 −5 格 = `*p` | 0 不一致 | ✅ |
| 40 | 2330、2881、1101 抽查 | 2330 `roe [30.3, 31.9, 34.9, 35.3, 35.4, 36.9, 40.6, 42.5]`、`dr [35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9]`、`bv [165.37, 176.0, 176.65, 192.74, 208.99, 227.17, 248.05, 269.85]`；2881 `{"bv": [62.3, 59.88, 53.47, 61.8, 62.96, 65.3, 81.22, 85.91]}`；1101 `roe [4.7, 4.0, 3.5, -2.3, -4.8, -4.6, -4.1, 1.2]`，`dr`、`bv` 也與設計第六節相同 | ✅ |
| 41 | 一般業 8 格 ROE 全有約 1,812（1,790～1,830）；全 null ≤ 5 | **1,812**；全 null 3 | ✅ |
| 42 | `stocks/` ＋0.25～0.35 MB；2330 ＋130～170 B；`latest.json`、`screen.json`、`etfp/` 鍵集合不變、±1% | `stocks/` 49,655,830 → 49,955,160（**＋299,330**，同 SA 預算）；2330.json 33,815 → **33,979**（＋164）；`latest.json` 849,155 → 849,155、`screen.json` 541,648 → 541,648、頂層鍵順序相同；`etfp/` 370 檔 5,997,532 → 5,997,532 | ✅ |

- 資料日與設計同為 2026-12-04，數字逐一與設計第六節相同。

## 八、冒煙（8001，內建瀏覽器，1024 寬，`?r=63`）

- `site/` 下背景啟動 `python3 -m http.server 8001 --bind 127.0.0.1`（依交辦用靜態伺服，未用 `twstock serve`）。
- `#/stock/2330/fund`：載入 `stock.js?v=96757972`；走勢區塊在 `.metrics.bs` 之後、`近 8 季單季 EPS（元）…` 標題之前；切換鈕 `ROE`（on）／`負債比`／`每股淨值`；標題 `近 8 季 ROE（%，每一季都是往前 4 季的淨利）`；8 根柱 `24Q4`～`26Q3`，30.3～42.5。
- 點「負債比」：`tw.btV = dr`、`on` 換到負債比、標題 `近 8 季負債比（%，季底）`、柱 35.4～29.9。點「每股淨值」：`tw.btV = bv`、柱上 `165`～`270`（≥ 100 取整數）、最後一根 `title` `2026 Q3 每股淨值 269.85 元`。柱色 `rgb(138, 138, 138)`（當時深色主題的 `--flat`），不是漲跌色。
- `#/stock/2881/fund`：沒有切換鈕，標題 `近 8 季每股淨值（元，季底）；金融、保險等業別不計算 ROE 與負債比`，柱 62.3～85.9；開過後 `tw.btV` 仍是 `bv`（不覆寫）。
- `#/stock/1101/fund`（ROE）：0 線 `top` 39.58px（約一半），25Q3～26Q2 4 根負值柱從 0 線往下，柱上 `-2.3`、`-4.8`、`-4.6`、`-4.1`。
- `#/stock/1623/fund`：`fin.q` 7 季（202404、202502～202603），7 根柱、標題 `近 7 季 …`，第 5 格（26Q1）`--`。
- 記住選擇：在 2330 點「負債比」後重新載入頁面 → 仍是負債比（`on`、標題相同）。
- 寬度：1024 寬 `scrollWidth` = 1024，無橫向捲動。主控台：全程 0 則訊息。
- 結束：視窗 preset desktop＋colorScheme light；8001 來源 `localStorage` 清空（依交辦，含 `tw.btV`）；關閉內建瀏覽器分頁；`pkill -f "http.server 8001"`，`lsof -iTCP:8001 -sTCP:LISTEN` 沒有輸出；`pgrep -fl twstock` 只剩 PID 4743。
- 375／320 寬、淺色主題 6 組、舊快取情境（驗收 46～49）留給 QA。

## 九、和設計的差異

- 程式、測試、`?v=` 都照 `03-design.diff` 原樣套用；回補、匯出數字與設計第六節逐一相同。
- 設計第十二節步驟 11 的冒煙指令是 `twstock serve --port 8001`；本次依交辦改用 `site/` 靜態 `python3 -m http.server 8001`（同 PM 二之十一第 10 步），畫面讀的是同一份 `site/` 與 `site/data/`。
- 冒煙結束時 `localStorage` 依交辦清空，不是設計第十二節寫的設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`（驗收 50 的字面；開站時會自動重新寫入預設分頁）。
- 驗收 36「一般業 2024Q4 可算」PG 以最新業別為 `ci`、有 2024Q4 季報計分母 1,942（設計以輸出的 `fin.q` 計 1,941）；可算檔數同為 1,927。
- `docs/dblayout.md` 筆數不需更正（實數 23,483 = 預寫值）。
- `docs/iterations/README.md` 第 63 輪那行：在 SA 寫的內容後面補 PG 一段（只動那一行）。

## 十、發現的問題

- 沒有。

## 十一、驗收對照（52 條）

| 驗收 | 結果 |
|---|---|
| 1～8 | ✅ `test_iter63.test_export`（回補前、export 後皆通過） |
| 9～22 | ✅ `test_iter63.test_page`；21：`test_iter52` 0 行修改通過 |
| 23 | ✅ 第二節 `?v=` |
| 24 | ✅ 第二節 |
| 25 | ✅ 第二節：`-` 3、`+` 3 |
| 26 | ✅ 回補前、export 後各 63 檔 0 FAIL |
| 27、28 | ✅ `test_files_words_docs`；本檔另以 grep 掃描 |
| 29、30 | ✅ 反證 40 項全擋；`test_data` export 後實際檢查 |
| 31 | ✅ 第〇、一節 |
| 32～36 | ✅ 第四、五節 |
| 37 | ✅ 31.7 秒、rc 0、📌 格式相同 |
| 38～42 | ✅ 第七節 |
| 43、44 | ✅ 第八節（1024 寬）；⏳ QA 再測 |
| 45 | ✅ 第八節（2881、1101、1623）；⏳ QA 再測 |
| 46 | ✅ 部分（1024 寬深色、0 錯誤）；⏳ QA 6 組 |
| 47 | ✅ 部分（深色 `--flat`）；⏳ QA 淺色 |
| 48、49 | ⏳ QA |
| 50 | ✅ 8001 已關、8000 未碰、視窗 desktop＋light；`localStorage` 依交辦清空（第九節） |
| 51 | ✅ 外部請求 2、寫 DB 只有 2023Q4 1,970 列、`backup`／`history`／`export` 各 1 次 |
| 52 | ⏳ 上線後 |

統計：✅ 49（其中 43～47 另有部分留 QA 再測）、⏳ 3（48、49、52）。

## 十二、需要使用者決定的事項（D381 起；目前最大 D380）

| D | 問題 | 選項 | PG 傾向 |
|---|---|---|---|
| D381 | 驗收 50 字面要求冒煙後 `localStorage` 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`；本次依交辦把 8001 來源 `localStorage` 清空 | **A** 視為符合驗收 50 的目的（不留下 `tw.btV` 等測試狀態；開站時預設分頁會自動寫回），QA 照常；**B** QA 結束時照 PM 字面設回兩個鍵 | **A** |

## 十三、待 commit 檔案

- 修改：`twstock/export.py`、`site/stock.js`、`site/index.html`、`README.md`、`docs/dblayout.md`、`docs/iterations/README.md`、`tests/test_iter56.py`、`tests/test_iter57.py`、`tests/test_iter60.py`。
- 新增：`tests/test_iter63.py`、`docs/iterations/63/`（01-analyst.md、02-pm.md、03-design.md、03-design.diff、04-dev.md）。
- `site/data/`、`logs/` 不在 git 追蹤範圍；備份 `_backups/TwStock_20261205_000641.bak` 在專案外。
- 沒有 git commit／push。

## 使用者決定（2026-12-05，使用者不在，照 PG 傾向）
- D381＝A：驗收 50 的 localStorage 改為清空 8001 來源，視為符合。下一個 D 從 D382。
