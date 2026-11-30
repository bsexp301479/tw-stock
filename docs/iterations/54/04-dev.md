# 第 54 輪｜PG：實作與上線紀錄

- 撰寫日期：2026-11-30（週一）深夜，23:47～00:00 台北時間（避開 17:30、19:30、21:45、22:30 前後 20 分鐘）。
- 依據：`54/01-analyst.md`、`54/02-pm.md`（驗收 50 條）、`54/03-design.md`（第八節 PG 上線步驟；使用者決定 D253 = A、D254 = A）、`54/03-design.diff`（977 行）。使用者同意本輪 PG 做備份、套用、catch-up、export、check；**`history` 回補尚未同意**（D244：執行前再徵求一次）。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 沒有跑 `setup-db`（DDL 不變）、`_archive/`；`history` 只在使用者同意後跑第九、十節兩段；沒有改 SSL 設定、沒有安裝排程、沒有改系統設定。
  - 沒有碰 8000（使用者的 `twstock serve`，PID 4743，全程都在）；全程沒有開 8001／8002（畫面只改 3 行文字，沒有做瀏覽器預覽）。
- 前半（第〇～八節）寫於 11/30 23:47～00:00；後半（第九～十四節）是使用者 12/01 回覆「同意回補」之後，00:01～00:05 執行。

---

## 〇、執行前

- 23:47 `pgrep -fl twstock` 只有 PID 4743 `python -m twstock serve`（`127.0.0.1:8000` LISTEN），沒有 collect／history／export 在跑。
- `git status --short` 只有 `?? docs/iterations/54/`。

## 一、套用

- `git apply --check docs/iterations/54/03-design.diff` 通過後 `git apply`，沒有警告，**沒有手動修改**。
- `git diff --numstat`（既有檔）與新檔：

  | 檔案 | 加／減 |
  |---|---|
  | `twstock/collectors/news.py` | 69／0 |
  | `twstock/collectors/catchup.py` | 23／3 |
  | `twstock/health.py` | 20／4 |
  | `twstock/collectors/history.py` | 46／1 |
  | `twstock/__main__.py` | 3／2 |
  | `twstock/fetch.py` | 1／0 |
  | `site/stock.js` | 2／2 |
  | `site/app.js` | 1／1 |
  | `site/index.html` | 2／2 |
  | `README.md` | 3／1 |
  | `docs/iterations/README.md` | 1／0 |
  | `docs/dblayout.md` | 5／5 |
  | `tests/test_iter53.py` | 5／5（D249 同意的 5 行） |
  | `tests/test_iter54.py`（新） | 488 行 |
  | `tests/fixtures/t05st02_mini.json`、`t05st02_empty.json`（新） | 各 1 行（無結尾換行） |

- 和設計第二節的表一致（`health.py` 設計寫 +20／−4，相同）。舊測試只改 `test_iter53` 那 5 行，其他舊測試 0 行。

## 二、測試

- 套用後：`for f in tests/test_iter*.py; do python3 $f >/dev/null 2>&1 || echo FAIL $f; done` → 54 個檔，**0 FAIL**。

## 三、備份

- `python3 -u -m twstock backup` → `✅ 備份完成並通過 RESTORE VERIFYONLY：/Users/wudongliang/ClaudeWorkSpace/_backups/TwStock_20261130_234836.bak（126.3 MB）`。

## 四、基準（驗收 46 用，唯讀 SELECT）

- 腳本與結果在 scratchpad：`/private/tmp/claude-501/-Users-wudongliang-ClaudeWorkSpace/58df24da-3f54-4019-81b4-9a139a63dea9/scratchpad/pg54/baseline.py`、`/private/tmp/claude-501/-Users-wudongliang-ClaudeWorkSpace/58df24da-3f54-4019-81b4-9a139a63dea9/scratchpad/pg54/baseline_before.json`。
- 每市場每發言日筆數：

  | 市場 | 11/27 | 11/29 |
  |---|---|---|
  | TWSE | 107 | 5 |
  | TPEx | 47 | 4 |

- 合計 163 列；`clause` 非 NULL 163、`fact_date` 非 NULL 163。
- 逐列存 `id, market, code, speak_date, speak_time, out_date, clause, fact_date, name, first_seen` 與主旨的 sha1 前 12 碼（不存主旨原文），之後用來核對「既有列不覆蓋」。

## 五、第一次 catch-up（`logs/catchup_54_1.log`）

- 23:48:58 開始，約 8 分鐘（大部分是 mopsov 重試的等待）。設計第八節步驟 4 的 log 名稱是 `logs/news_days_first_54.log`，本次照任務指示用 `logs/catchup_54_1.log`。
- 計畫內容：行情等日期資料集 0 個請求；**重大訊息 OpenAPI 0 次、依日期補抓 0 次**（沒有任何 📰 行，和設計第 1-6 節「依日期補抓 0 次」相同）；唯一排到的是 `financials`（2026Q3）。
- 請求（依 `fetch.request` 重試邏輯推算，log 中每個 ⏳ 是一次失敗的請求）：
  - `mopsov.twse.com.tw` TWSE 2026Q3：前 3 次 SSL handshake failure，第 4 次成功 → `📑 TWSE 2026Q3：回應 1088 家，新增或更正 3 家`。
  - `mopsov.twse.com.tw` TPEx 2026Q3：4 次都 SSL handshake failure → `⚠️ financials 失敗：mopsov.twse.com.tw 連續失敗…`；因此資產負債表（`collect_balance_safe`）沒有執行。
  - **合計 8 次，全部是 mopsov financials**；沒有改 SSL 設定、沒有另外重試。
- 其他輸出：`📊 收集結果（2026-11-30）` 27 個資料集 ✅（是資料庫現有筆數，不是本次請求）；`❌ financials：mopsov… SSLError…`；既有的「找不到除權息／減資事件 4 筆」⚠️（1435、5236、8105、8908，和前幾輪相同）；因 TWSE 季報有 3 家新增或更正，`changed` 為真，自動匯出 `✅ 匯出完成：資料日 2026-11-30，個股 2001 檔…`（33.0 秒）；結尾 `❌ 有異常，請看上方訊息`（來自 `financials` 列入 `undated_errors`，屬任務列出的已知例外）。
- 匯出訊息中的重大訊息一行：`📌 重大訊息：上市 2026-11-27 起 112 筆、上櫃 2026-11-27 起 51 筆；最新發言日 2026-11-27；近 30 天漏收 上市 0 天、上櫃 0 天`。「最新發言日」顯示 11/27，但資料庫已有 11/29（週日）9 列；這一行由 `export.py:1710` 產生（本輪沒有改 `export.py`），留給 QA 確認是否是第 53 輪原本的寫法（例如只取交易日）。
- 沒有觸發停止條件：請求數與 ⚠️ 只有任務列出的例外（mopsov financials SSL 錯誤、除權息／減資事件 4 筆）。

## 六、第二次 catch-up（`logs/catchup_54_2.log`）

- 23:57:54 開始，1 秒結束：`✅ 最近 10 個交易日資料齊全，不需要請求`、`ℹ️ 沒有新資料，不匯出`、`✅ 全部齊全`。
- **請求 0 次**；依日期補抓 0 次（符合設計步驟 5）。`financials` 沒有再排入計畫。

## 七、catch-up 後的唯讀核對與 `?v=`

- 兩次 catch-up 後重跑同一份基準 SELECT（`/private/tmp/claude-501/-Users-wudongliang-ClaudeWorkSpace/58df24da-3f54-4019-81b4-9a139a63dea9/scratchpad/pg54/baseline_after_catchup.json`），和 `baseline_before.json` **逐位元組相同**（`cmp` 沒有差異）：`material_news` 沒有任何新增或改動。
- `shasum site/app.js site/stock.js` 前 8 碼 = `02e5d541`、`37bbca9b`；`site/index.html` 為 `app.js?v=02e5d541`、`stock.js?v=37bbca9b`，相符。

## 八、徵求使用者同意時列出的步驟（D244、D253 = A）

- 7a：`python3 -u -m twstock history --start 2026-11-27 --end 2026-11-28 --only news 2>&1 | tee logs/news_history_54.log`
  - 請求 2 次（`mops.twse.com.tw`，間隔 3 秒，isolated 不重試）。
  - 11/27：上市、上櫃合計**新增應為 0**（既有 154 列）；新增 > 0 就停下，唯讀 SELECT 列出新增列 `(市場, 代號, 時間)` 和同代號既有列比對（不抄主旨），回報使用者。
  - 11/28（週六）：新增約數十筆。
- 7b：`python3 -u -m twstock history --start 2026-10-28 --end 2026-11-26 --only news 2>&1 | tee -a logs/news_history_54.log`
  - 請求 30 次、0 失敗；預期新增約 3,000～7,000 筆；中途停止就記下停的日子，接續前再問使用者。
- 之後：`export`（📌 收錄起日 → 10/28）、`check`、唯讀核對（既有 163 列 6 欄和基準相同、`clause`／`fact_date` 非 NULL 筆數不減、市場只有兩種、新列 `out_date` = `speak_date`、`(市場, 代號, 日, 時, 主旨)` 不重複、`stocks/2330.json` `mn.f` = `2026-10-28`）、全部測試再跑一次。
- 備份檔：`/Users/wudongliang/ClaudeWorkSpace/_backups/TwStock_20261130_234836.bak`；`history` 只做 `WHEN NOT MATCHED THEN INSERT`，不覆蓋既有列。

---

## 九、`history` 第一段：11/27～11/28（7a，`logs/news_history_54.log`）

- 12/01 00:01:03 `pgrep -fl twstock` 只有 PID 4743 `serve`。指令照第八節 7a，約 12 秒：

  ```
  📰 重大訊息（依日期）：2026-11-27 ～ 2026-11-28 共 2 天，略過已收過 0 天，待查 2 天；⏱️  預估約 0.1 分鐘
    📰 依日期補抓重大訊息 2026-11-27：上市 107 筆、上櫃 47 筆，新增 0 筆
    📰 依日期補抓重大訊息 2026-11-28：上市 3 筆、上櫃 5 筆，新增 8 筆
  🎉 補抓完成！查了 2 天，新增 8 筆；網站資料請再執行 python -m twstock export
  ```

- 請求 2 次。**11/27 新增 0**：依日期查詢的筆數（107／47）和 OpenAPI 已收的列數相同，全部對上既有的鍵（市場、代號、日、時、主旨），沒有觸發停止條件，可以跑第二段。
- 11/28（週六）新增 8 筆（上市 3、上櫃 5）；設計估「約數十筆」，實際比較少，但查詢成功、沒有失敗。

## 十、`history` 第二段：10/28～11/26（7b，同一個 log，`tee -a`）

- 00:01:15～00:02:51（約 1.6 分鐘，預估 1.8 分鐘）。30 天全部成功，**0 失敗**，請求 30 次。
- 每天新增筆數就是當天上市＋上櫃的筆數（這段資料庫原本是空的）。平日 137～899 筆，週末 4～8 筆；最多的是 11/10（899 筆），10/31、11/01、11/07、11/08、11/14、11/15、11/21、11/22 是週末。
- 結尾：`🎉 補抓完成！查了 30 天，新增 7,865 筆`。
- **和預期不同**：設計估約 3,000～7,000 筆，實際 7,865 筆，多了約 12%。主要來自 11/04～11/13 的季報公布期（每天 383～899 筆）。沒有失敗也沒有重複鍵（第十三節），所以不算停止條件，只做記錄。
- 兩段合計：請求 **32 次**（符合 D253 = A），新增 **7,873 筆**。

## 十一、`export`（`logs/export_54.log`）

- `📌 重大訊息：上市 2026-10-28 起 4,939 筆、上櫃 2026-10-28 起 3,097 筆；最新發言日 2026-11-27；近 30 天漏收 上市 0 天、上櫃 0 天`。收錄起日已經是 **10/28**（驗收 46 前的 📌 檢查），4,939＋3,097 = 8,036 = 163＋7,873。
- 「最新發言日 2026-11-27」：`export.py:2240` 的註解寫明今日卡取「最新一個交易日發言日」，所以週六 11/28、週日 11/29 不算。這是第 53 輪的寫法，本輪沒有改，第五節留給 QA 的疑問就此解答。
- `✅ 匯出完成：資料日 2026-11-30，個股 2001 檔…`，耗時 32.9 秒。另有既有的「找不到除權息／減資事件 4 筆」⚠️，和前幾輪相同。

## 十二、`check`（`logs/check_54.log`）

- 結尾 `結果：無異常`。
- 重大訊息一行：`重大訊息最後成功：上市 2026-11-30（出表 11/30，發言日 11/29，5 筆）、上櫃 2026-11-30（出表 11/30，發言日 11/29，4 筆）`。
- 這一行沒有「依日期補抓最後成功」：`history` 不寫 `collect_runs`（設計 3-4、第十節第 6 點），catch-up 的依日期補抓也還沒有成功過（第五、六節都是 0 次），所以 `news_days` 是空的。符合設計。
- 季報一行變成 `第 3 季財報 2026Q3：已收 1,987 家…，金融業 38／38 家，✅ 已齊`，因為第一次 catch-up 寫入了 TWSE 3 家（第五節）。

## 十三、唯讀核對（驗收 46～49）

- 腳本：`/private/tmp/claude-501/-Users-wudongliang-ClaudeWorkSpace/58df24da-3f54-4019-81b4-9a139a63dea9/scratchpad/pg54/verify.py`
- 結果：`/private/tmp/claude-501/-Users-wudongliang-ClaudeWorkSpace/58df24da-3f54-4019-81b4-9a139a63dea9/scratchpad/pg54/verify_after_history.txt`

| 項目 | 結果 |
|---|---|
| 總列數 | 8,036 |
| 既有 163 列（`id` 與 9 欄＋主旨 sha1）和基準相同 | ✅ 0 列不同、0 列不見 |
| `clause`／`fact_date` 非 NULL | 163／163（基準 163／163，沒有減少） |
| 市場 | 只有 `TWSE` 4,939、`TPEx` 3,097 |
| 新列 | 7,873 列，發言日 10/28～11/28 |
| 新列 `out_date` ≠ `speak_date` | 0 |
| 新列 `clause`／`fact_date` 非 NULL | 0（照設計寫 NULL） |
| 新列 `first_seen` | 全部是 `2026-12-01`（`history` 在 12/01 00:01 之後執行，抓取日就是當天） |
| `(市場, 代號, 日, 時, 主旨)` 重複 | 0 組 |
| 11/27～11/29 每日筆數 | TWSE 107／3／5、TPEx 47／5／4（11/27、11/29 和基準相同；11/28 是新的） |
| 發言日範圍 | 2026-10-28～2026-11-29 |
| `site/data/stocks/2330.json` 的 `mn.f` | `2026-10-28` ✅（`r` 25 則） |

## 十四、測試、`?v=`、禁用詞、結束狀態

- 全部測試再跑一次：54 個檔，**0 FAIL**（驗收 43）。
- `?v=`：`app.js?v=02e5d541`、`stock.js?v=37bbca9b`，和 shasum 前 8 碼相符。
- 禁用詞：本檔和 diff 新增的程式、文件都掃過，0 命中。`test_iter54.py` 只出現「借券賣出」這個例外。
- 結束時 `pgrep -fl twstock` 只有 PID 4743 `serve`；8001／8002 沒有開，沒有要關的程序。`git status` 只有本輪套用的檔案與 `docs/iterations/54/`，沒有 commit。
- 請求總數：第一次 catch-up 8 次（全部是 mopsov financials，TWSE 第 4 次成功、TPEx 4 次 SSL 失敗），第二次 catch-up 0 次，`history` 32 次（`mops.twse.com.tw`）。
- 留給 QA：
  1. 11/28 只有 8 筆，比設計估的「約數十筆」少。
  2. 第二段 7,865 筆，比設計估的上限 7,000 多。
  3. 依日期補抓到 12/07（一）才會第一次真的送出請求（設計第十節第 1 點）；`check` 的「依日期補抓最後成功」要到那時才會出現。
  4. mopsov 的 TPEx 季報這次 SSL 失敗，資產負債表沒有隨季報更新，下一次排程會再試。
