# 第 81 輪｜PG：核對、套用（check 顯示證交所指數漏收，F51-延伸e）

- 日期：2026-12-14（一）23:05～23:10，台北時間。HEAD `fe57774`（第 80 輪已 push）。
- 輸入：`81/01-analyst.md`、`81/02-pm.md`（二之四、驗收 42 條）、`81/03-design.md`、`81/03-design.diff`、`81/03-readme.diff`；D541～D548 全部 A。使用者同意交給 PG。
- 先決條件：資料庫已恢復，使用者 22:23 手動收集（run 48）；第 80 輪已套用，所以文件 3 行本輪一起加（D548 的情況沒有發生）。
- 守則：連資料庫只有唯讀 SELECT 與 `check`（套用前後各 3 次）。外部請求 0 次、資料庫寫入 0 次；沒有跑 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`；沒有開啟 `.env`；沒有 git commit／push／stash／checkout／reset；沒有啟動或停止任何伺服器，8000（PID 10721）與 Docker 沒有碰。沒有指令被權限拒絕。
- 留存檔：scratchpad `pg81/`（`precheck.py`、`precheck.txt`、`postcheck.txt`、`check_before_1～3.txt`、`check_after_1～3.txt`、`data_before.sha`、`sim.py`、`sim.txt`）。

## 一、唯讀核對

`pgrep -fl twstock` 開始前、套用前、結束時都只有 10721 `serve`。

核對 1～4 的 SQL 用 `02-pm.md` 二之四的原文，語法與條件都沒有改。文件只寫到 12/11 的 272 天，現在多 12/14 一天，**273 天**。

| # | SQL | 結果 | 預期 |
|---|---|---|---|
| 1 | `SELECT trade_date, kind, COUNT(*) n FROM twse_index WHERE trade_date >= '2026-11-16' GROUP BY trade_date, kind ORDER BY trade_date, kind` | 42 列 = 21 個交易日 × 2；每天都是 P 56、R 47；最後一天 2026-12-14 | ✅ 每天 2 列、最後一天 = 資料日 |
| 2 | `SELECT trade_date, kind, COUNT(*) n FROM twse_index GROUP BY trade_date, kind HAVING COUNT(*) <> CASE kind WHEN 'P' THEN 56 ELSE 47 END ORDER BY trade_date, kind` | 0 列 | ✅ 0 |
| 3 | `SELECT trade_date FROM market_index WHERE index_code = 'TAIEX' AND trade_date >= '2025-10-30' EXCEPT SELECT trade_date FROM twse_index WHERE kind = 'P'`；另一句 `'R'` | 兩句都 0 列 | ✅ 0 |
| 4 | `SELECT kind, DATALENGTH(kind) len, COUNT(*) n FROM twse_index GROUP BY kind, DATALENGTH(kind)` | `P` 長度 1、15,288 列；`R` 長度 1、12,831 列；`repr` 是 `'P'`、`'R'`，沒有空白 | ✅ 只有這 2 列 |
| 5 | 程式的兩句：`SELECT OBJECT_ID('twse_index')`；`SELECT trade_date, kind, COUNT(*) FROM twse_index WHERE trade_date BETWEEN ? AND ? GROUP BY trade_date, kind`（2026-11-17～2026-12-14） | 都能在 SQL Server 執行；第二句 40 列 = 20 天 × 2；型別 `datetime.date`、`str`、`int` | ✅ |
| 6 | 第 5 項的耗時 | `OBJECT_ID` 0.001 秒；`GROUP BY` 0.001～0.003 秒 | ✅ ≤ 0.2 秒 |
| 7 | 總列數、天數（`COUNT(*)`、`COUNT(DISTINCT trade_date)`、`MIN`、`MAX`） | 28,119 列 = 273 × 103（P 273 × 56、R 273 × 47），2025-10-30～2026-12-14；加權指數同期也是 273 天 | ✅ |

`81/01` 第九節的假設 1～3（SQL Server 上的結果與耗時、11/30 之後的列數、12/03、12/07、12/08 的 P 表）都已查證，沒有漏收。**Q81-1 可以關閉。**

## 二、套用

| 項目 | 結果 |
|---|---|
| `03-design.diff` | `git apply --check` → `git apply` 通過 |
| `03-readme.diff` | 用 `--exclude=docs/iterations/README.md` 套用，`README.md` 2 行通過 |
| 輪次紀錄 1 行 | 從 diff 逐字取出，插在「- 第 80 輪」那行之後。原因：第 80 輪那行行末補過摘要，diff 的上下文對不上。`03-design.md` 第五節寫不要手動加行，這裡依主流程指示處理，內容沒有改 |
| `health.py` sha1 前 8 碼 | 改前 `9ad637c8` → 改後 **`00667f9a`**，同設計 |
| 舊測試 | 正好 1 行：`tests/test_iter76.py:34`，`9ad637c8` → `00667f9a` |

`git diff --numstat`（同設計）：

| 檔案 | ＋ | − |
|---|---:|---:|
| `twstock/health.py` | 36 | 2 |
| `README.md` | 3 | 1 |
| `docs/iterations/README.md` | 1 | 0 |
| `tests/test_iter76.py` | 1 | 1 |
| `tests/test_iter81.py`（新檔） | 342 | 0 |

## 三、測試

- 全部 **81 檔 0 FAIL**（23:06:02～23:08:57，`DB_SERVER=127.0.0.1,9`）。
- `test_iter81` 的文件 3 行顯示「已檢查」（不是略過），37 項反證全部擋下。

## 四、`check` 套用前後

| 項目 | 套用前 | 套用後 |
|---|---|---|
| 回傳碼（3 次） | 0、0、0 | 0、0、0 |
| 耗時（3 次，秒） | 0.51、0.49、0.47 | 0.53、0.50、0.49 |
| 較短的一次 | 0.47 | 0.49（**＋0.02**，上限 1 秒） |
| 內容 | 最後一次當基準 | 3 次都只差第 1 行時刻，其他逐字相同，沒有「證交所指數」那一行 |
| `MAX(run_id)` | 48 | 48 |

套用後重跑第一節全部核對，結果相同；`twse_index` 仍是 28,119 列。`site/data/` 2,390 檔的 sha1 全部不變。

## 五、模擬漏收（真實資料，只改記憶體裡的查詢結果）

`sim.py` 包住資料庫連線，完整執行 `run_check`，只有 `twse_index` 那一句的結果在記憶體裡改；包裝同時確認所有 SQL 都是 `SELECT`。

| 情境 | 印出的日期與列數 | 指令的起訖 |
|---|---|---|
| 沒有改 | 不印 | — |
| 12/14 兩張表都沒寫 | `價格指數（中位數 56 列）12/14 0 列；報酬指數（中位數 47 列）12/14 0 列` | 2026-12-14～2026-12-14 |
| R 12/10 沒寫、12/11 只有 20 列 | `報酬指數（中位數 47 列）12/10 0 列、12/11 20 列` | 2026-12-10～2026-12-11 |
| P 12/03 沒寫、R 12/09 沒寫 | 兩張表各列自己的日期 | 2026-12-03～2026-12-09 |
| 12/14 兩張表各少 3 列 | 不印 | — |
| `OBJECT_ID` 回空值 | 只多 setup-db 那一行 | — |
| `--days 1`、`--days 60`，沒有改 | 不印 | — |

第二個情境的完整輸出：

```
⚠️  證交所指數漏收：價格指數（中位數 56 列）12/14 0 列；報酬指數（中位數 47 列）12/14 0 列。下次收集不會自動補，請執行 python -m twstock history --start 2026-12-14 --end 2026-12-14 --only index --force，再執行 python -m twstock export
```

有印的情境都是：回傳碼 0 不變、剛好多一行、位置在「公司基本資料」之後與「月營收」之前、其他行不變。指令沒有實際執行；參數能否解析由 `test_iter81` 驗過。

## 六、驗收 29～35

| 驗收 | 結果 |
|---|---|
| 29 使用者指示、`pgrep` | ✅ |
| 30 核對 1～4 | ✅ 第一節 |
| 31 主 diff、文件 3 行 | ✅ 第二節，3 行都已加 |
| 32 全部測試 | ✅ 81 檔 0 FAIL |
| 33 `check` 逐字相同 | ✅ |
| 34 耗時 | ✅ 查詢 ≤ 0.003 秒、整體 ＋0.02 秒 |
| 35 `MAX(run_id)`、總列數、`site/data/` | ✅ 都不變 |

## 七、偏離、待決

- 除了第二節的輪次紀錄 1 行，沒有偏離，也沒有設計以外的修改。
- **沒有新的 D**（下一個可用 D561）。
- 待 QA：驗收 36～40。待使用者：驗收 41、42（下一次手動收集後跑 `check`，不應出現「證交所指數漏收」）。

## 套用後狀態

- 未 commit；追蹤中的檔案 4 個有改動，未追蹤的有 `tests/test_iter81.py` 與 `docs/iterations/81/`～`83/`。
- port：8000 是使用者的 `serve`；8001、8002 沒有程序。
- 退回：先拿掉 `README.md` 2 行（`git apply -R --exclude=docs/iterations/README.md docs/iterations/81/03-readme.diff`）與輪次紀錄那 1 行，再 `git apply -R docs/iterations/81/03-design.diff`。沒有匯出檔或資料要還原。
