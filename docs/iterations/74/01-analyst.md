# 第 74 輪｜股票分析師：收集錯誤訊息遮罩補齊（Q69-1、Q69-2）

- 時間：2026-12-10（四）02:30～03:10，台北時間；HEAD = a1eeaaf（第 73 輪已 push），工作目錄只有本檔新增。
- 起因：主流程依 `73/02-pm.md` 第三節待辦選定，使用者授權自動執行、D 照傾向。處理第 69 輪留下的兩項：
  - **Q69-1**：既有 `collect_runs.detail.errors` 存的是完整 `str(e)`（沒有取第一行、沒有遮罩、沒有截斷），要不要也改用 `health.err_line`。
  - **Q69-2**：`Login failed for user 'sa'` 句中的帳號名稱要不要也遮。
- 限制：12/10 看 11 月營收、12/11 看 `stocks/`、`etfp/` 大小與匯出耗時，所以**本輪不改匯出、不改網站**（`export.py`、`site/` 0 變更）。收集由使用者手動執行，本輪不需要 `export`、`setup-db`。
- 依據：
  - 文件：`69/01-analyst.md`（2-3 訊息處理、第九節 Q69-1～Q69-4）、`69/02-pm.md`（二之一 B `err_line` 案例表、R262、第三節）、`69/05-qa.md`（D448：先遮密碼原文再套欄位規則）、`73/02-pm.md` 第三節待辦；`docs/dblayout.md`（`collect_runs.detail`）。
  - 程式（只讀）：`twstock/health.py`（`SECRET`、`err_line`、`load_state`、`run_fail_lines`、`evaluate`、`notify_once`、`check_report` 的警告行）、`twstock/collectors/catchup.py`（`_guard`、`execute_plan`、`_run_locked` 的 `detail` 組成與匯出段）、`twstock/collectors/daily.py`（`collect_for_date` 的 `errors`、`PARSE_ERRORS`）、`twstock/collectors/profile.py`（`save_profiles`）、`twstock/tradingcal.py`（休市表警告）、`twstock/db.py`、`twstock/config.py`（`DB_CONFIG` 欄位名稱，沒有讀 `.env`）。
  - 測試錨點：`test_iter58`（`check_world`、`MSG`、`check_state`、`check_report`）、`test_iter62`（`test_world` 的原始碼逐字、`run_fail_lines`）、`test_iter69`（`CASES`、`_ns`、`DBL_ROW`）、`test_iter03`／`test_iter24`（`warnings`）。
- 資料：**唯讀 SELECT**，用專案的 `db.connect()`（沒有讀、印、複製 `.env`）：`collect_runs` 全部 44 筆（run_id 1～45，沒有 4）。腳本 scratchpad `an74/ro1.py`（統計 `detail` 內所有例外訊息）、`an74/ro2.py`（用 `load_state` 同一句 SQL 取 200 筆，比較改前改後的 `check` 失敗行）。**沒有寫資料庫；外部請求 0 次；沒有執行 collect／catchup／history／export／setup-db／backup。**
- 副本實測（scratchpad `an74/`，`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`；`site/data` 另外複製；測試一律 `DB_SERVER=127.0.0.1,9 python3 -u`，副本不連資料庫）：
  - `base/`：改動前 `test_iter01`～`test_iter73` 73 檔 **0 FAIL**（2 分 17 秒）。
  - `proto/`（傾向做法，`an74/protoA.diff`）：`catchup.py` 改 1 行；73 檔 **0 FAIL**，**舊測試 0 行**。另加原型 `tests/test_iter74.py`（79 行，`an74/protoA_test74.diff`）：在 `proto/` 通過、在 `base/` 失敗、3 項反證都擋下。
  - `protoB/`（D482 B：連 `items[].m`、`warnings` 一起處理，`an74/protoB.diff`）：73 檔中 `test_iter62` FAIL；改 `test_iter62.py:239` 1 行後通過。
  - `protoQ2/`（D483 B：遮 `Login failed for user '…'` 的帳號，`an74/protoQ2.diff`）：`test_iter69` FAIL；改 `test_iter69.py:47`、`:64` 2 行後 73 檔 0 FAIL。
  - `an74/verify.py`：同一個假世界（`test_iter58.BalWorld`，上市資產負債表失敗）在 `base/`、`proto/` 各跑一次，比較寫進 `detail.errors` 的字串與 `check` 失敗行；另列 7 種例外的改前改後。
  - 原型沒有寫進專案。
- 沒有使用任何 port（8001、8002 都沒開）；只有使用者的 `twstock serve`（8000）在跑，沒有碰。
- 共用規則檔 `scratchpad/RULES.md` 本次已不存在（scratchpad 被清理），依任務說明列出的守則執行：不碰 `.env`／憑證、不 commit／push／stash／checkout／reset、不寫 DB、不跑 collect／export、`python3 -u`、禁用詞檢查。
- 新編號：目前最大 **R306**、**D480**（`73/05-qa.md`）、**F73-2**、**Q73-3**。本文新增 **F74-1、F74-2**、**R307～R313**、**Q74-1、Q74-2**、**D481～D485**。
- 用詞：本文與原型新增的程式註解、測試字串已對 `test_iter61.WORDS`（含第 52、55、57、60 輪詞表）比對，0 命中（第八節）。

---

## 重點摘要

1. **Q69-1 只要改 1 行程式、舊測試 0 行**：`catchup.py:383` 的 `{str(k): str(v) …}` 改成 `{str(k): health.err_line(v) …}`。
   - 第 69 輪估計「會動到 `test_iter58`、`test_iter62` 的訊息比對」，實測**不成立**：那兩檔比對的是終端機輸出（照舊印完整訊息）與手寫的 `detail` 列（直接餵 `load_state`），都不經過 `catchup` 寫入 `errors` 的那一行。73 檔 0 FAIL。
2. **`check` 輸出：現有紀錄逐字不變**。
   - `health.py` 0 變更；`run_fail_lines` 讀取時本來就取第一行、截 120 字。
   - 資料庫現有 6 則 `errors` 訊息（最長 275 字、沒有帳密、沒有換行）用 `err_line` 重寫後，`check` 失敗行在 10/30～12/10 共 42 個 `last_day` 逐一比對 **0 天不同**（`ro2.py`）。
   - 之後的新紀錄只在這 4 種情形和現在不同：含帳密欄位或密碼原文（改成 `***`）、第一行是空白（改取第一個有字的行）、空訊息（改成例外類別名稱）、前後空白（去掉）。
3. **範圍只做 `detail.errors`（D482 = A）**。同一份 `detail` 還有 `items[].m`（抓取失敗那幾天的完整訊息）與 `warnings`（休市表更新失敗的完整訊息）也是原文；現有 44 筆中這兩種 0 則，列 **Q74-1**。若要一起做是 +2 行程式、改舊測試 1 行（`test_iter62.py:239`），而且 `check` 的「最後一次收集的警告」那行會變成只有第一行、最多 120 字。
4. **Q69-2 不遮（D483 = A），關閉 Q69-2**。帳號名稱不是密碼；預設帳號 `sa` 已寫在 `config.py:39`；這種訊息要存進 `collect_runs` 的前提是「收集途中登入失敗、但同一次又能登入寫紀錄」，實務上不會發生。要遮是 `health.py` +2、改 `test_iter69` 2 行。
5. **行數**：程式改 1 行；文件 `README.md` +2、`docs/iterations/README.md` +1；新測試 `test_iter74` 約 100～160 行；舊測試 **0 行**。都遠低於上限（程式約 770、測試約 580）。
6. **對 12/10、12/11 的確認沒有影響**：`export.py`、`site/` 不動；`detail` 不進匯出 JSON；請求數不變。

---

## 一、現況

### 1-1 `collect_runs.detail` 裡的例外訊息（唯讀 SELECT，12/10 02:40）

| 項目 | 實測 |
|---|---|
| 筆數 | 44 筆，run_id 1～45（沒有 4）；最新 run 45 是 12/09 21:53（第 73 輪之前的手動收集） |
| `errors` | 共 6 則，全部是 `RUN_FAILS` 的鍵、全部在 abnormal 紀錄：run 1（10/31 13:13）`alerts` 79 字、`revenue` 34 字、`industry` 34 字；run 34、35（11/30）`financials` 267 字；run 37（12/01 21:47）`revenue` 275 字 |
| `errors` 內容 | 都是 `fetch` 的「連續失敗」訊息；**0 則多行、0 則含帳密欄位、0 則含密碼原文、0 則含登入帳號**；3 則超過 120 字 |
| `items[].m` | 只有「無資料」4 次；抓取失敗（`reason[0] == "error"`）的原文 **0 則** |
| `warnings` | 0 則 |
| `export_error`、`undated.profile.err` | 0 則（第 69 輪上線後還沒有匯出失敗或公司基本資料寫入失敗） |
| 每則 `err_line(訊息) == 第一行[:120]` | 6 則全部成立 |

### 1-2 例外訊息從哪裡進 `detail`（程式讀碼，行號為 HEAD a1eeaaf）

| 位置 | 內容 | 處理 |
|---|---|---|
| `catchup.py:383` `detail["errors"]` | `execute_plan` 的 `errors`：`_guard`（`catchup.py:131～139`，攔 `FetchError`、`RuntimeError`、`PARSE_ERRORS`）與 `collect_for_date`（`daily.py:1226～1229`，攔 `FetchError`、`PARSE_ERRORS`）；鍵是字串或 `(鍵, 日期)` | **完整 `str(v)`**（Q69-1） |
| `catchup.py:384` `detail["items"][].m` | `health.evaluate`（`health.py:171～173`）：抓取失敗時 `reason = ("error", str(err))`，其他是「無資料」「筆數偏低」等固定字 | 完整 `str(err)`（Q74-1） |
| `catchup.py:386` `detail["warnings"]` | `tradingcal.py:126`：`f"官方休市表更新失敗，…：{e}"` | 完整（Q74-1） |
| `catchup.py:411` `detail["export_error"]` | 匯出失敗 | `err_line`（第 69 輪） |
| `profile.py:151` `undated.profile.err` | 公司基本資料寫入失敗 | `err_line`（第 69 輪） |

- `detail` 只存在本機資料庫，**不進匯出 JSON**（`export.py` 沒有讀 `detail`）。
- 讀取端：
  - `errors` → `load_state`（`health.py:289`，只收 `RUN_FAILS` 的鍵、只收 abnormal 紀錄）→ `run_fail_lines`（`health.py:595`，取第一行、截 120 字）→ `check` 的「最近收集失敗：…，訊息：…」。
  - `warnings` → `load_state`（`health.py:262`，最後一次收集）→ `check_report`（`health.py:550`）原文顯示「最後一次收集的警告：…」。
  - `items` 沒有任何讀取端（只存）。
- 終端機輸出（`⚠️  {key} 失敗：{e}`、`❌ {k}：{errors[k]}`）與 Mac 通知（`notify_once`，通知文字用 `reason[1]`；`notify_state.json` 只存鍵）都是完整訊息，只在本機，不在本輪範圍（Q74-2）。

### 1-3 會進 `errors` 的例外種類

- `FetchError`（`fetch` 的連線、HTTP、連續失敗）：訊息是網址與 HTTP 錯誤，不含資料庫連線字串。
- `RuntimeError`：`update_chains` 解析不到產業鏈、`news.py:108`／`:175` 的「material_news 寫入失敗…：{pyodbc 訊息第一行[:120]}」。
- `PARSE_ERRORS`（`SchemaError`、`KeyError`、`IndexError`、`TypeError`、`ValueError`、`AttributeError`）。
- `pyodbc.Error` **不在**攔截範圍（連線或 SQL 錯誤會讓整個收集中斷，不會寫 `collect_runs`）；`news.py` 是包成 `RuntimeError` 後才進來，且已先取第一行、截 120 字。
- 結論：目前 `errors` 出現帳密的機會很低；Q69-1 的實際效果主要是**一致**（和 `export_error`、`profile.err` 同一套處理）與**長度**（之後每則最多 120 字），遮罩是預防。

---

## 二、做法

### 2-1 Q69-1：寫入端改用 `err_line`（傾向）

`twstock/collectors/catchup.py:383`（`an74/protoA.diff`，改 1 行）：

```
-    detail = {"written": written, "undated": undated, "errors": {str(k): str(v) for k, v in errors.items()},
+    detail = {"written": written, "undated": undated, "errors": {str(k): health.err_line(v) for k, v in errors.items()},     # 第 74 輪 Q69-1：同 export_error
```

- `health` 已在 `catchup.py` 匯入（`:411` 已用 `health.err_line`），不用加 import。
- 鍵不變（`str(k)`，含 `(鍵, 日期)` 的字串形式），`load_state` 的鍵篩選不受影響。
- `err_line` 對同一字串重複處理結果不變（第一行、`***`、120 字都是冪等），所以讀取端 `run_fail_lines` 再取第一行、截 120 字不會改變內容。
- 終端機那兩行照舊印完整訊息（R309）；`undated_errors`、`notify_once`、結果判斷都用記憶體中的例外物件，不受影響。

### 2-2 讀取端要不要也改（D481）

| 方案 | 做法 | 影響 |
|---|---|---|
| **A（傾向）只改寫入端** | `catchup.py:383` 1 行；`health.py` 0 變更 | 舊紀錄 `check` 逐字不變（第三節）；舊紀錄 6 則已確認沒有敏感字 |
| B 讀取端也改 | 另把 `health.py:595` 的 `(str(…).splitlines() or [""])[0][:120]` 改成 `err_line(…)`（改 1 行） | 副本實測 `test_iter58`、`62`、`69` 都通過；但舊紀錄若有空字串訊息會從空白變成 `str`（`err_line` 對字串取類別名稱），而且新紀錄已處理過，等於重做一次 |
| C 不做 | Q69-1 留著 | `detail.errors` 和 `export_error` 處理方式不一致 |

### 2-3 範圍要不要擴大到 `items[].m`、`warnings`（D482）

| 方案 | 做法 | 影響 |
|---|---|---|
| **A（傾向）只做 `errors`** | 同 2-1 | 舊測試 0 行；`items`、`warnings` 列 Q74-1 |
| B 一起做 | `catchup.py:384` `"m": health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]`、`:386` `[health.err_line(calendar_warning)]`（`an74/protoB.diff`，+2／−2） | 舊測試 1 行：`test_iter62.py:239`（逐字鎖 `detail["warnings"] = [calendar_warning]`）；`check` 的「最後一次收集的警告」那行之後只有第一行、最多 120 字；`items` 沒有讀取端，純粹是存的內容變短 |

- 傾向 A 的理由：現有 44 筆中 `items` 抓取失敗原文、`warnings` 都是 0 則；`items` 沒有讀取端；`warnings` 只來自休市表更新失敗，訊息是 `FetchError` 或解析錯誤，不含連線字串。B 也可行，成本很小，使用者想一次收乾淨時選 B。

### 2-4 Q69-2：`Login failed for user '帳號'`（D483）

| 方案 | 做法 | 影響 |
|---|---|---|
| **A（傾向）不遮，關閉 Q69-2** | 0 行 | 帳號仍會出現在訊息中 |
| B 遮帳號 | `health.py` 新增 `LOGIN_USER = re.compile(r"(?i)(login failed for user ')[^']*(')")`，`err_line` 在欄位規則之前加 `s = LOGIN_USER.sub(r"\1***\2", s)`（`an74/protoQ2.diff`，+2） | 舊測試 2 行：`test_iter69.py:47`（`_ns` 只 exec `SECRET` 一行，要一起 exec `LOGIN_USER`）、`:64`（案例 16 預期值改成 `'***'`）；副本 73 檔 0 FAIL |

- 傾向 A 的理由：
  1. 帳號名稱不是密碼；預設帳號 `sa` 已寫在程式 `config.py:39`（`DB_USER` 的預設值）與第 69 輪文件中。
  2. 這種訊息要進 `collect_runs`，必須「收集途中某次 `db.connect()` 登入失敗、之後 `write_run` 又能登入」；`pyodbc.Error` 也不在 `_guard` 攔截範圍，實務上不會發生。
  3. 只在本機資料庫，不進匯出。
  4. 真的發生時，知道是哪個帳號登入失敗反而有助於排查。

---

## 三、`check` 輸出會不會改變

### 3-1 現有紀錄（`an74/ro2.py`，唯讀）

- 方法：用 `load_state` 同一句 SQL 取 200 筆（實際 44 筆），做兩份 state：
  - 甲：資料庫原樣。
  - 乙：把每筆 `detail.errors` 的值改成 `err_line(值)` 後再算（模擬「如果當初就用新寫法存」）。
- 結果：
  - 兩份 state 的 `run_errors` 字串不同（乙的 3 則從 267～275 字變成 120 字），其他鍵相同。
  - `run_fail_lines(state, last_day)` 在 10/30～12/10 共 **42 天逐一比對，0 天不同**。
- 另外，傾向 A 的 `health.py` 與 HEAD **逐位元組相同**，對資料庫現有紀錄，改前改後的 `check` 是同一段程式讀同一份資料，輸出必然相同。

### 3-2 之後的新紀錄（`an74/verify.py`）

同一個假世界（`test_iter58.BalWorld`，上市資產負債表 HTTP 500）在 `base/`、`proto/` 各跑一次：`detail.errors` 都是 `{"balance": "mopsov.twse.com.tw 連續失敗，可能已被封鎖，請稍後再跑：HTTP 500（可能被限流）"}`（52 字），`check` 兩行逐字相同。

7 種例外，舊寫法與新寫法存進去的字串、`check` 顯示（假密碼 `hunter22`）：

| 例外 | 存（舊） | 存（新） | `check` 訊息段是否改變 |
|---|---|---|---|
| `FetchError`，264 字、單行 | 264 字 | 120 字 | 不變（讀取端本來就截 120 字） |
| `RuntimeError("material_news 寫入失敗…('42S02', …)")` 99 字 | 99 字 | 99 字 | 不變 |
| `KeyError("Code")` | `'Code'` | `'Code'` | 不變 |
| `ValueError("")` | 空字串 | `ValueError` | **改變**：訊息段從空白變成 `ValueError` |
| `RuntimeError("\n第二行才有字")` | 7 字（第一行空白） | `第二行才有字` | **改變**：從空白變成第二行內容 |
| `RuntimeError("連線 UID=sa;PWD=hunter22;")` | 原文 | `連線 UID=***;PWD=***;` | **改變**：遮掉 |
| `RuntimeError("…Login failed for user 'sa'. (18456)…")` 116 字 | 原文 | 原文 | 不變（D483 = A） |

- 改變的 3 種都是 `err_line` 本來的設計（第 69 輪 `69/02-pm.md` 二之一 B 案例 3、17、8）；`check` 的結構、項數、回傳碼都不變。

---

## 四、本輪功能

| 編號 | 內容 | 改動 | 行數 |
|---|---|---|---|
| F74-1 | `collect_runs.detail.errors` 改用 `health.err_line`（Q69-1；D481、D482） | `catchup.py:383` | 改 1 行 |
| F74-2 | 新測試 `tests/test_iter74.py`；`README.md` 測試清單 1 行與第 74 輪說明 1 行；`docs/iterations/README.md` 第 74 輪 1 行（各角色完成後） | 測試、文件 | 測試約 100～160；文件 +3 |

- **不改**：`health.py`、`export.py`、`site/`、`db.py`（DDL）、`profile.py`、`daily.py`、`tradingcal.py`、`docs/dblayout.md`（D484）。不需要 `export`、`setup-db`；外部請求 0。

### 4-1 新測試 `test_iter74` 要涵蓋的（原型 79 行已驗證 1～4）

1. 假世界（`test_iter58.BalWorld` ＋ mock `collect_balance` 丟出含 `UID=sa;PWD=密碼;`、超過 120 字、有第二行的 `FetchError`）：`detail.errors["balance"] == err_line(e)`，不含密碼原文、不含換行、≤ 120 字。
2. 終端機 `  ⚠️  balance 失敗：` 與 `  ❌ balance：` 兩行仍是完整訊息（R309）。
3. 把這筆 `detail` 餵 `load_state`、`run_fail_lines`：失敗行訊息段等於 `err_line(e)`。
4. 原始碼：新行逐字 1 次、`str(k): str(v)` 不存在、`health.err_line(` 共 2 次；`test_iter58.check_report()`、`check_state()` 仍為空（舊紀錄 `check` 不變）。
5. （PM／SA 補）`(鍵, 日期)` 形式的鍵也經過 `err_line`（例如 mock `collect_for_date` 回傳失敗，或直接以 `execute_plan` 的回傳組 `detail`）。
6. （PM／SA 補）`health.py`、`export.py` 與 HEAD 雜湊相同（D481 = A、不動匯出）；`README.md` 新行；用詞。
7. 反證（原型 3 項都擋下）：改回 `str(v)`；只截 120 字 `str(v)[:120]`；只取第一行不遮 `str(v).splitlines()[0][:120]`。PM 可再加：只處理 `RUN_FAILS` 的鍵（需要一個不在 `RUN_FAILS` 的失敗鍵，原型的假世界只有 `balance`，要另外注入，見 R313）。

---

## 五、規則與風險（R307 起）

| 編號 | 項目 | 處理 |
|---|---|---|
| R307 | 舊紀錄不回寫 | 不寫資料庫、不改舊 `detail`；讀取端維持取第一行、截 120 字，新舊紀錄 `check` 都正確（3-1） |
| R308 | 讀取端重複處理 | `err_line` 冪等，讀取端再取第一行、截 120 字結果不變；新測試鎖「`check` 訊息段 == `err_line(e)`」 |
| R309 | 終端機與通知仍是完整訊息 | 本來就是，只在本機；新測試鎖終端機兩行不變，避免之後有人把 `_guard` 的 print 也改掉而失去完整訊息（Q74-2） |
| R310 | 同一份 `detail` 裡 `items[].m`、`warnings` 仍是原文 | D482 = A 時列 Q74-1；現有 0 則 |
| R311 | 對 12/11 匯出確認的影響 | `export.py`、`site/` 0 變更，`detail` 不進匯出 JSON；匯出大小與耗時不變 |
| R312 | 登入帳號不遮 | D483 = A；理由見 2-4；R262 的「已知限制（2）」改成「決定不遮」 |
| R313 | 新測試的假世界只有 `RUN_FAILS` 的失敗鍵 | 「只處理 `RUN_FAILS` 的鍵」這種改壞要另外注入一個非 `RUN_FAILS` 的失敗（例如 `notices.TWSE`、`tdcc` 或 `(prices.TWSE, 日期)`）才擋得下；由 PM 決定要不要列進反證 |

---

## 六、舊測試（逐行）

| 方案 | 檔名:行號 | 改前 | 改後 |
|---|---|---|---|
| **傾向（D481 A、D482 A、D483 A、D484 A）** | — | — | **0 行**（副本 73 檔 0 FAIL） |
| D482 = B 時加 | `tests/test_iter62.py:239` | `"    if calendar_warning:\n        detail[\"warnings\"] = [calendar_warning]\n" + GAP_LINE):` | `"    if calendar_warning:\n        detail[\"warnings\"] = [health.err_line(calendar_warning)]\n" + GAP_LINE):` |
| D483 = B 時加 | `tests/test_iter69.py:47` | `    exec(re.search(r"^SECRET = .*\n", hea, re.M).group(0), ns)` | `    exec("".join(re.findall(r"^(?:SECRET\|LOGIN_USER) = .*\n", hea, re.M)), ns)` |
| D483 = B 時加 | `tests/test_iter69.py:64` | `         (PW, Exception(LOGIN), LOGIN), (PW, Exception("  \n第二行"), "第二行"), …` | `         (PW, Exception(LOGIN), LOGIN.replace("'sa'", "'***'")), (PW, Exception("  \n第二行"), "第二行"), …` |
| D484 = B 時加 | `tests/test_iter69.py:41` | `DBL_ROW = "\| 9 \| \`detail\` \| … export_error \|"` | 跟著 `docs/dblayout.md` 新文字改 |

- 第 69 輪說「改 Q69-1 會動到 `test_iter58`、`test_iter62` 的訊息比對」，實測不需要：
  - `test_iter58.check_world`（`:188～190`）比對的是終端機輸出與 `"balance" in d["errors"]`（只看鍵）。
  - `test_iter58.MSG`／`RUNS`／`check_state`（`:220～233`）與 `test_iter62`（`:114`、`:150～175`）都是手寫的 `detail` 列或 state，直接餵 `load_state`／`run_fail_lines`，不經過 `catchup.py:383`。
  - 其他讀 `d["errors"]` 的舊測試（`test_iter24:333`、`test_iter40:236`、`test_iter43:276`、`test_iter53:283`、`test_iter54:277～278`、`test_iter55:332`、`test_iter69:200`）都只看鍵是否存在。

---

## 七、行數估計（傾向）

| 檔案 | 改動 |
|---|---|
| `twstock/collectors/catchup.py` | 改 1 行（＋1／−1） |
| `README.md` | ＋2（測試清單 1 行、第 74 輪說明 1 行） |
| `docs/iterations/README.md` | ＋1（第 74 輪，各角色完成後） |
| 新測試 `tests/test_iter74.py` | 約 100～160（原型 79 行，PM／SA 補 4-1 第 5、6 項與反證） |
| 舊測試 | **0 行** |
| 合計 | 程式 1 行、測試約 100～160 行，遠低於上限（程式約 770、測試約 580） |

- D482 = B：程式再 ＋2／−2、舊測試 ＋1 行。D483 = B：程式再 ＋2、舊測試 ＋2 行。都選 B 也只有程式 5 行、舊測試 3 行。
- README 說明行草稿：`- 第 74 輪收集錯誤訊息整理：收集紀錄 detail.errors 改用和匯出失敗訊息相同的處理（只留第一行、遮掉連線字串的帳號、密碼欄位與密碼原文、最多 120 字）；終端機照舊印完整訊息，check 的顯示方式不變，第 74 輪之前的紀錄不改寫。不新增或修改資料表、不發外部請求、不改匯出格式與網站。`

---

## 八、用詞檢查

- 掃描範圍：本文、`an74/protoA.diff`、`an74/protoB.diff`、`an74/protoQ2.diff`、`an74/protoA_test74.diff` 的新增文字。
- 詞表：`test_iter61.WORDS`（含 `T55.ADVICE`、`T57.WORDS`、`T52.ADVICE`、`T60.WORDS`）。
- 結果：0 命中。外部例外訊息原文（`HTTPSConnectionPool…`、`Login failed…`）不在掃描範圍。

---

## 九、待辦（新增）

| 編號 | 內容 | 時機 |
|---|---|---|
| **第 74 輪上線後確認** | 下一次 `check` 輸出與套用前逐字相同（不計時刻行）；之後第一次有收集失敗時，`detail.errors` 的值 ≤ 120 字、單行 | 套用後第一次手動收集 |
| **Q74-1** | `detail.items[].m`（抓取失敗那幾天的原文）與 `detail.warnings`（休市表更新失敗）仍是完整訊息；現有 0 則。要做時見 2-3 方案 B（+2／−2、舊測試 `test_iter62:239` 1 行） | D482 = A 時；之後動收集紀錄時 |
| **Q74-2** | 終端機 `⚠️ … 失敗：`、`❌ …：` 與 Mac 通知文字仍是完整訊息（只在本機）；若使用者把收集輸出導到檔案或分享畫面，帳密欄位不會被遮 | 使用者回饋 |
| Q69-1 | 本輪處理（F74-1），完成後關閉 | — |
| Q69-2 | D483 = A 時關閉（決定不遮） | — |
| Q69-3、Q69-4 | 不變（同 `69/02-pm.md` 第三節） | — |

---

## 十、需要使用者決定的事項（D481 起；目前最大 D480）

| 編號 | 事項 | 選項 | 傾向 |
|---|---|---|---|
| **D481** | Q69-1：`detail.errors` 改用 `err_line` 的位置 | **A** 只改寫入端 `catchup.py:383`（1 行），`health.py` 不動；B 另把讀取端 `health.py:595` 也改成 `err_line`（再改 1 行，舊紀錄空訊息會顯示成 `str`）；C 不做，Q69-1 留著 | **A**：舊測試 0 行；現有紀錄 `check` 逐字不變（42 天比對 0 差異）；舊的 6 則已確認沒有敏感字，讀取端不必再處理 |
| **D482** | 範圍要不要擴大到 `items[].m`、`warnings` | **A** 只做 `errors`，另兩項列 Q74-1；B 一起做（`catchup.py` 再 +2／−2，舊測試 `test_iter62:239` 1 行，`check` 警告行變成只有第一行、最多 120 字） | **A**：Q69-1 的範圍就是 `errors`；另兩項現有 0 則、`items` 沒有讀取端、休市表警告不含連線字串 |
| **D483** | Q69-2：`Login failed for user '帳號'` 的帳號要不要遮 | **A** 不遮，關閉 Q69-2；B 遮（`health.py` +2，舊測試 `test_iter69:47`、`:64` 2 行） | **A**：帳號不是密碼、預設 `sa` 已在程式與文件中、這種訊息實務上進不了 `collect_runs`、排查時需要知道帳號 |
| **D484** | `docs/dblayout.md` 的 `detail` 說明要不要註明「errors 經 err_line」 | **A** 不改（不是改表，第 69 輪規則只管新表或改表）；B 補說明（`test_iter69:41` 的 `DBL_ROW` 要跟著改 1 行） | **A**：欄位與鍵都沒變，只是值的處理；說明寫在 README 第 74 輪那一行 |
| **D485** | 套用時機 | **A** 各角色完成後、下一次手動收集前套用，不需要 `export`／`setup-db`；B 等 12/11 匯出確認之後再套用 | **A**：不動匯出，對 12/10、12/11 的確認沒有影響；越早套用，下一次收集失敗時存進去的就是新格式 |

## 使用者決定（2026-12-10，使用者授權自動執行，照分析師傾向）
- D481＝A、D482＝A、D483＝A（Q69-2 關閉）、D484＝A、D485＝A；舊測試 0 行。
- 註：本輪分析師執行時 scratchpad/RULES.md 已被清理，分析師改照交辦說明守則執行；主流程已從對話紀錄還原 RULES.md 供後續角色使用。
