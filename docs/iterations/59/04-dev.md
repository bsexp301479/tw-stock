# 第 59 輪｜PG：實作與上線紀錄（F50-5 公司基本資料）

- 撰寫日期：2026-12-03（週四）00:41～00:48 台北時間。
- **使用者 12/03 00:40 指示提前執行（原 D329 為 12/04 白天）**：「接續第 59 輪 PG 和 QA，完成後直接 commit 和 push」。執行時段不在排程 17:30、19:30、21:45、22:30 前後 20 分鐘內。
- 依據：`59/02-pm.md`（驗收 64 條）、`59/03-design.md`（第十一節 PG 上線步驟；使用者決定 D330 = A 改 `tests/test_iter56.py:261`、`tests/test_iter57.py:139` 兩行，D331、D332 = A）、`59/03-design.diff`。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 沒有跑 `collect`、`history`、`_archive/`；沒有安裝排程、沒有改系統設定；沒有還原或刪除備份。
  - 沒有碰 8000（使用者的 `twstock serve`，PID 4743，全程都在）；冒煙用 8001，結束已關閉。
  - 外部請求只有步驟 4 的 2 次（經 `twstock/fetch.py` 的 `request`）。

---

## 〇、執行前

- 00:41 `pgrep -fl twstock` 只有 PID 4743 `python -m twstock serve`；之後每個 DB／請求步驟前都再查一次，結果相同。
- `git status --short` 只有 `?? docs/iterations/59/`。

## 一、備份

- 00:41 `python3 -u -m twstock backup` → `✅ 備份完成並通過 RESTORE VERIFYONLY：/Users/wudongliang/ClaudeWorkSpace/_backups/TwStock_20261203_004114.bak（143.4 MB）`（150,384,640 bytes）。

## 二、套用與測試

- `git apply --check docs/iterations/59/03-design.diff` 通過後 `git apply`，沒有警告，**沒有手動修改程式**。
- `git apply --numstat` 和設計 7-1 逐列相同：

  | 檔案 | 加／減 |
  |---|---|
  | `README.md` | 2／0 |
  | `docs/dblayout.md` | 43／3（之後 PG 填 PK 名稱與筆數，改的是 diff 新增的 3 行，numstat 不變） |
  | `site/index.html` | 1／1 |
  | `site/stock.js` | 24／3 |
  | `tests/test_iter50.py` | 1／1（D328） |
  | `tests/test_iter59.py`（新） | 486 行 |
  | `twstock/collectors/industry.py` | 3／0 |
  | `twstock/collectors/profile.py`（新） | 148 行 |
  | `twstock/db.py` | 31／0 |
  | `twstock/export.py` | 68／3 |

- D330 = A：`tests/test_iter56.py:261`、`tests/test_iter57.py:139` 只把 `("stock.js", "c5d8e024")` 換成 `("stock.js", "22e72f70")`（各 1／1，其他字元不變）。
- `docs/iterations/README.md` 第 59 輪一行（1／0）。
- `?v=`：`shasum site/stock.js` 前 8 碼 `22e72f70` = `index.html` 的 `stock.js?v=22e72f70`；`app.js` a18b2718、`app.css` d1508f41、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` f7e0bca5 不變且與檔案相同；`index.html` 的 `https://` 2 個。
- 套用後全部測試（`logs/iter59_pg_tests.log`）：`test_iter01`～`test_iter59` **59 檔 0 FAIL**；`test_iter59` 8 個 test 全過，反證 40 項全擋。
- 驗收 57：`catchup.py`、`health.py`、`daily.py`、`news.py`、`fetch.py`、`__main__.py`、`app.js`、`app.css`、`help.js`、`tools.js`、`compare.js` 的 `git diff --stat` 為空（0 行）。

## 三、setup-db

- 00:43 先跑唯讀 `python3 -u -m twstock check` 當基準（`logs/iter59_pg_check_before.log`，結果：無異常）。
- 00:43 `python3 -u -m twstock setup-db`（`logs/iter59_pg_setupdb.log`）→ 沒有錯誤；資料表清單多 `company_profile（第 59 輪）`，位置在 `day_trade_market（第 55 輪）` 之後。真實 SQL Server 第一次執行新 DDL，**不需要修正**。
- 唯讀查 `sys.indexes`（腳本 scratchpad `r59pg_idx.py`）：

  | 名稱 | 類型 | 說明 |
  |---|---|---|
  | `PK__company___3213E83F0BA7CAA2` | CLUSTERED、PK | (id) |
  | `UQ_company_profile` | NONCLUSTERED、UNIQUE 條件約束 | (code) |

- `docs/dblayout.md`：`PK {setup-db 後依 sys.indexes 填}` 換成 `PK__company___3213E83F0BA7CAA2`。

## 四、第一次寫入（`logs/profile_first_59.log`）

- 00:43:33 `python3 -u -c "from twstock.collectors.industry import update_industry; update_industry(); from twstock.fetch import request_count; print('requests =', request_count())"`（照設計指令，另在同一行末尾印 `request_count()` 以核對請求數，不增加請求）：

  ```
    🏢  公司基本資料：上市 1,098 家（出表 12/01）、上櫃 900 家（出表 12/02）；新增 1,998、內容更新 0 家
    🏷️  產業別、股數：更新 0 檔
  requests = 2
  ```

- **請求數 2**、沒有失敗或重試、沒有「略過」（D331 的行尾未出現 = 略過 0 家）；上市 1,098（範圍 1,090～1,110 內）、上櫃 900（890～910 內）。驗收 58 ✅。

## 五、export（`logs/iter59_pg_export.log`）

- 00:43:37 `python3 -u -m twstock export`，耗時 32.3 秒，`✅ 匯出完成：資料日 2026-12-02，個股 2002 檔`。
- 📌 新行：`  📌 公司基本資料：個股 1,992 檔有 co（出表 上市 12/01、上櫃 12/02）；新上市判斷沿用本站日線 0 檔`（位置在當沖 📌 之後）。
- 另有一行 ⚠️「上市官方漲跌 0、收盤 ≠ 前收，但找不到除權息／減資事件 4 筆」：和 `logs/iter56_pg_export.log`、`export_55.log` 逐字相同，既有，非本輪造成。

## 六、唯讀核對（`logs/iter59_pg_verify.log`，腳本 scratchpad `r59pg_verify.py`）

| 驗收 | 結果 |
|---|---|
| 59 | `company_profile` 1,998 列（TWSE 1,098、TPEx 900）= 步驟 4 寫入家數；`listed` NULL 0；代號重複 0；`market` 和 `stocks.market_type` 不一致 0；`stocks` 有、表沒有的 10 檔正好是 1589、2867、3426、3454、4130、4987、5371、6747、6806、8183 ✅（表有、`stocks` 沒有 6 列，為 DR 等本站沒有行情者） |
| 60 | 8291 `listed` 2011-11-29、2832 1997-09-30（皆早於 2025-10-30）；5236 2026-07-16、8908 2026-10-16（TWSE，轉市日）、6423 2026-01-22（TPEx）、6898／6938 2026-10-23，和分析師 1-3 相同 ✅ |
| 61 | 2330.json 最後一鍵 `co`、`co.n` = 台灣積體電路製造股份有限公司；8291.json `pf` 最後一列 `['r', '2026-02-25', 44.13, -0.74, 44.87]`；6898、6938 `pf` 最後一列仍是 `s` ✅。全部個股中 `r` 列只有 8291 1 檔 |
| 62 | 📌 `{n}` 1,992 = 2,002 檔 − 已下市 10 檔；`{j}` 0 ✅ |
| 64 | `check`（`logs/iter59_pg_check_after.log`）和改前只差第 1 行的現在時間（00:43 → 00:44），結果：無異常 ✅ |

- 其他：`out_date` TWSE 全為 2026-12-01、TPEx 全為 2026-12-02；`first_seen` 全為 2026-12-03；`par` NULL 13 列、10 元 1,961 列；`stocks.listed_date` 仍全為 NULL。
- `site/data/stocks` 總大小 46,506,639 bytes、2330.json 32,173 bytes，和設計 5-4 預估逐位元組相同（＋417 KB／＋248 bytes）。
- 新上市判斷（快照 `lm`）：近 5 個交易日新上市的 7889（12/01 上櫃，2 天日線）、7869（11/26，5 天）都在 `is_new_listing` 範圍內，沒有 `lm`；轉市的 5236、8908、轉櫃的 6423 依「本站在 listed 之前已有日線」判為非新上市（當天沒收在漲跌停，所以也沒有 `lm`）；8291 恢復交易者 `lm` = -1（收在跌停）。快照有 `lm` 的共 35 檔。
- `docs/dblayout.md` 總覽「約略筆數」與小節「約 N 筆」填 1,998（小節加註「2026-12-03 第一次寫入：上市 1,098、上櫃 900」）。

## 七、全部測試再跑一次

- `logs/iter59_pg_tests_after.log`：`test_iter01`～`test_iter59` **59 檔 0 FAIL**（含 dblayout、`docs/iterations/README.md` 修改後）。

## 八、冒煙（8001，內建瀏覽器 1024 淺色）

- `python3 -u -m twstock serve --port 8001 --no-browser` 背景啟動，`?r=591` 避開快取。
- 2330 基本面分頁：第一張卡是「公司資料」（之後是本益比河流圖、月營收、季報）；11 列中出現 9 列（沒有面額、特別股、外國註冊地，符合「有才列」）：公司全名、董事長「魏哲家」、總經理「總裁: 魏哲家」、發言人「黃仁昭（資深副總經理暨財務長）」、成立日期「1987/02/21（滿 39 年）」、上市日期「1994/09/05（滿 32 年）」、實收資本額「2,593.24 億元」、公司網址；標題右側「官方基本資料 12/01」；註記逐字相符。網址 `<a href="https://www.tsmc.com" target="_blank" rel="noopener noreferrer" style="overflow-wrap:anywhere">`。
- 8291（上櫃）：「上櫃日期 2011/11/29（滿 15 年）」、成立日期 1997/12/03 以資料日 12/02 算「滿 28 年」（月日未到不算）；走勢分頁近期表現最後一列「本站資料 02/25 起　+44.13%　-0.74%　+44.87」；標頭「收在跌停價」。
- 新上市 7889（12/01 上櫃）：卡片「上櫃日期 2026/12/01（未滿 1 年）」；個股頁沒有漲跌停字樣（新上市前 5 日不標）。
- 轉上市 8908：卡片「上市日期 2026/10/16（未滿 1 年）」；當日漲跌 0.0%，沒有漲跌停字樣（非新上市，照一般規則判斷，本日未收在漲跌停）。
- 4 檔頁面 `scrollWidth` = 1024（0 水平溢出）；主控台錯誤 0。
- 結束：`localStorage` 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`；`resize_window` preset desktop＋colorScheme light；`pkill -f "twstock serve --port 8001"`，`lsof -iTCP:8001 -sTCP:LISTEN` 沒有輸出；8000 仍在。

## 九、和設計的差異

- 程式、測試：0 差異（`git apply` 原樣；D330 兩行照第八節逐字）。
- 步驟 4 指令行末多印 `request_count()`（只讀計數，不多發請求）。
- 時段：設計／D329 為 12/04 白天，依使用者 12/03 00:40 指示提前到 12/03 00:41～00:48。
- `docs/dblayout.md` 由 PG 填 PK 系統名稱與筆數（設計已預留位置）。

## 十、用詞

- 本檔、`docs/iterations/README.md` 新行、`dblayout.md` PG 填寫部分沒有使用禁用詞（「照建議選」為既有各輪說法，非網站文字）；網站新文字由 `test_iter59.test_docs_words` 掃描通過。

## 十一、待 commit 清單

- 修改：`README.md`、`docs/dblayout.md`、`docs/iterations/README.md`、`site/index.html`、`site/stock.js`、`tests/test_iter50.py`、`tests/test_iter56.py`、`tests/test_iter57.py`、`twstock/collectors/industry.py`、`twstock/db.py`、`twstock/export.py`。
- 新增：`docs/iterations/59/`（01～04；QA 寫 05）、`tests/test_iter59.py`、`twstock/collectors/profile.py`。
- 不進 commit：`logs/`（.gitignore）、`site/data/`（.gitignore）。

## 十二、上線後要看的

- 12/03（四）晚第一次排程：收集輸出在 🏷️ 之前有 🏢 行（新增 0 或少數、內容更新少數）、`collect_runs.requests` 和前幾晚同類夜晚相同；匯出 📌 公司基本資料一行（驗收 63）。
- 12/07（一）晚：第 2 個有新行情的晚上看 🏢 行「內容更新」家數（Q59-6）。
