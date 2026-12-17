# 第 91 輪｜PG：F87-7 新上市承銷價／首日參考價上線

- 依據：`91/03-design.md` 後段「SA（第二份）」第六節 PG 上線步驟；D672～D688＝A（D685 多改 3 行舊測試已同意）。
- 底稿：HEAD `c36990d`。日期 2026-12-18（台灣）。
- 外部請求：**1 次**（`python3 -m twstock newlisting`，經 `twstock/fetch.py`）。設計步驟 7 的「再跑一次 newlisting」依交辦只給 1 次而省略，驗收 8 改由 QA 看 `updated_at` 等於 `created_at`（PG 已查：不相等 0 列）。
- 資料庫寫入：backup 之後 `setup-db` 建 `new_listing`、`newlisting` 寫入 399 列；其他表不變。
- 暫存（不放進專案）：`/private/tmp/claude-501/s/952825342630/scratchpad/pg91b/`（`pre91/`、`post91/` 兩份匯出、`bin/cmp.py` 比對、`bin/tables.py` 表清單、`tables_before.txt`／`tables_after.txt`）。

## 一、執行紀錄

| # | 步驟 | 結果 |
|---|---|---|
| 1 | `pgrep -fl twstock` | 只有 10721 serve（每次寫入／匯出前都再看一次，同樣只有 10721） |
| 2 | `git apply --check` → `git apply docs/iterations/91/03-design.diff` | 通過；`site/stock.js` sha1 前 8 碼 `2790bb1c`，`index.html` 為 `stock.js?v=2790bb1c`；全部測試 89 檔 **0 FAIL**；`git apply -R --check` OK |
| 3 | 匯出到 `pg91b/pre91`（只改 `export.SITE_DATA_DIR`） | 33.5 秒；📌「承銷價：尚未建立 new_listing（請執行 setup-db），上市不輸出承銷價；上櫃首日參考價 36 檔」。和目前 `site/data` 比對：只差 `stocks/*.json` 36 檔多 `co.ip`（上櫃首日參考價）與 `latest.json` 的 `status.exported_at`，其他 0 差異，符合設計 |
| 4 | `python3 -u -m twstock backup` | `/Users/wudongliang/ClaudeWorkSpace/_backups/TwStock_20261218_025426.bak`（150.5 MB），RESTORE VERIFYONLY 通過 |
| 5 | `python3 -u -m twstock setup-db` | 訊息含「new_listing（第 91 輪）」。前後表清單（`sys.tables` 列數＋欄數）比對：**只新增 `new_listing`（0 列、8 欄）**，其他表列數、欄數都不變。`sys.indexes`：PK `PK__new_list__3213E83F0D8A9106`、`UQ_new_listing`；FK `FK__new_listi__stock__2F9A1060`。已把 PK 名稱補進 `docs/dblayout.md`（`### new_listing` 索引段，取代「名稱由 SQL Server 產生…」那句） |
| 6 | `python3 -u -m twstock newlisting`（02:54:55，1 次請求） | `🏷️  最近上市公司：797 列（新增 399、承銷價或備註更新 0），不在股票清單 21 列，略過 377 列`；rc 0。沒有 SchemaError、沒有欄位綁定錯誤（Q91-21 已確認 OK） |
| 7 | 核對 SQL（唯讀） | 見第二節，全部符合 |
| 8 | 再匯出到 `pg91b/post91` 並和 `pre91` 比對 | 33.6 秒；📌「承銷價：上市 30 檔、上櫃首日參考價 36 檔（最近上市公司 399 列）」。差異只有 `stocks/*.json` **30 檔多 `co.ip`**（上市承銷價）與 `latest.json` 的 `status.exported_at`；`screen.json`、`etfp/`、`etfs/` 等 0 差異 |
| 9 | 正式 `python3 -u -m twstock export` | **33.6 秒**（基準約 37～38 秒）；📌 同上；資料日 2026-12-17、個股 2003 檔；`site/data/stocks/` 54,692 KB、`etfp/` 6,884 KB。和 `post91` 比對只差 `exported_at`。另有一行既有的 ⚠️（1435、5236、8105、8908 找不到事件 4 筆），步驟 3 基準也有，與本輪無關 |
| 10 | 全部測試 | 89 檔 **0 FAIL** |
| 11 | `python3 -u -m twstock check` | 結果：無異常（rc 0）；新的一行：`最近上市公司（承銷價）：399 列，最近一筆上市 10/30（最近看到 12/18）；近 1 年上市 32 檔，有承銷價 30 檔` |
| 12 | 畫面（8001） | 見第三節 |

## 二、核對 SQL 結果

| 查詢 | 預期 | 實際 |
|---|---|---|
| `COUNT(*)、MIN(listed)、MAX(listed)、承銷價 NULL 數、MAX(seen_date)` | 約 399、2011-01-03、2026-10-30、約 50 | 399、2011-01-03、2026-10-30、**54**、2026-12-18（MIN 也是 12/18） |
| JOIN `stocks` 的列數 | = 全部 | 399 |
| `updated_at <> created_at` | 0 | 0 |
| 近一年（`listed > 2025-12-17`） | 32 列，NULL 只有 5236、8908 | 32 列（6272 2025-12-22 起到 7867 2026-10-30）；承銷價 NULL 只有 5236、8908（備註「櫃轉市」） |
| 和 `company_profile` 上市日不同（近一年、TWSE） | 0 | 0 |

- 交辦寫「筆數約 797」：797 是回應列數；照設計只寫有上市日期且在 `stocks` 的列，寫入 399 列（420 − 不在股票清單 21），和設計預估相同。

## 三、畫面（8001 從 `site/` 靜態伺服）

- 載入 `stock.js?v=2790bb1c`。
- 桌機（深色）：
  - 7867（上市未滿 1 年）：「承銷價 44.06 元（12/17 收盤 45.10，相對承銷價 +2.36%）」，說明句「承銷價依證交所『最近上市公司』開放資料，上市未滿 1 年才顯示。」
  - 2072（上市）：「承銷價 186.00 元（12/17 收盤 79.80，相對承銷價 -57.10%；期間有除權息或減資，收盤未調整）」
  - 7889（上櫃）：「首日參考價 47.20 元（12/17 收盤 44.80，相對首日參考價 -5.08%）」
  - 2938（上櫃、停牌）：「首日參考價 18.00 元（12/16 收盤 15.05，相對首日參考價 -16.39%；期間有除權息或減資，收盤未調整）」
  - 7819（上櫃）：「首日參考價 50.50 元（12/17 收盤 41.25，相對首日參考價 -18.32%；期間有除權息或減資，收盤未調整）」
  - 2330：沒有承銷價／首日參考價列（不變）；5236（櫃轉市）：不顯示。
- 手機 375：7819 公司資料卡首日參考價右欄換行正常、說明句接在原句後；`scrollWidth` 375，沒有橫向捲動。
- 主控台 0 錯誤。
- 清場：清 localStorage／sessionStorage、視窗重設 desktop＋light、關分頁；用記下的 PID 6307（先 `ps -p` 確認是自己的 `http.server 8001`）停止。8001、8002 都沒有在聽；8000、8003 沒有使用；10721 serve 未動。

## 四、產出與狀態

- 套用 diff 後的變更：`README.md`、`docs/dblayout.md`、`site/index.html`、`site/stock.js`、`twstock/__main__.py`、`twstock/collectors/catchup.py`、`twstock/db.py`、`twstock/export.py`、`twstock/health.py`、新檔 `twstock/collectors/newlisting.py`、`tests/test_iter91.py`；舊測試 14 檔 14 行（同 03-design.md 第四節）。
- PG 另改：`docs/dblayout.md` 補 PK 名稱 1 行；本檔。
- `site/data` 已正式匯出（上市 30、上櫃 36 檔有 `co.ip`）。
- 沒有 commit／push；沒有部署。

## 五、小問題

- 沒有新的異常。承銷價 NULL 54 列（設計寫約 50），都是較早年代或櫃轉市的案子，不影響顯示（只顯示一年內）。

## 六、交接

- 下一步：QA 依 02b-pm.md 驗收（上市 30 檔、上櫃 36 檔；驗收 8 看 `updated_at` = `created_at`；dblayout PK 名稱）。
