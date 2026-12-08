# 第 69 輪｜股票分析師：check 小補充（匯出失敗訊息、公司基本資料寫入結果；F62-延伸a、b）

- 時間：2026-12-08（二）22:30 前後，台北時間（表中時間都已換成台灣時間；`created_at` 是容器 UTC）；HEAD = 34cf35c（第 68 輪已 push），工作目錄只有本檔新增。
- 起因：使用者在場，選定 check 小補充：
  - **F62-延伸a**（Q62-6）：匯出失敗時把例外訊息第一行存進 `collect_runs`，`check` 的網站匯出那行加「訊息：」段。
  - **F62-延伸b**：公司基本資料寫入結果寫進 `detail.undated`，`check` 顯示最後成功與寫入失敗。
  - 一併評估 **QA62-01**（`test_iter62` 的 5 個測試缺口）與 **QA62-02**（7889 只有資產負債表、沒有損益表）。
- 限制：12/07 的確認已完成。12/10 要看 11 月營收是否收齊，12/11 要看 `stocks/`、`etfp/` 大小與匯出耗時，所以**本輪不改匯出輸出**（`export.py`、`site/` 都不動）。下一次收集由使用者手動執行。
- 依據：
  - 文件：`docs/iterations/README.md`；`58/01-analyst.md`；`59/01-analyst.md`、`59/02-pm.md`；`62/01～05`（重點：`62/01-analyst.md` 1-2、1-5、2-2、第五節，`62/02-pm.md` 第三節，`62/05-qa.md` 第五、六節的 QA62-01、QA62-02、D371）；`68/01-analyst.md`（格式）、`68/02-pm.md` 第三節；`docs/dblayout.md`（`collect_runs`）。
  - 程式：`twstock/health.py`（`load_state`、`write_run`、`finish_run`、`check_report`、`run_fail_lines`、`profile_state`、`profile_line`、`run_check`）；`twstock/collectors/catchup.py`（`_guard`、`execute_plan`、`_run_locked` 的匯出段）；`twstock/collectors/industry.py`、`profile.py`；`twstock/collectors/financials.py`、`balance.py`、`history.py`（QA62-02）；`twstock/db.py`（`collect_runs` DDL）、`twstock/config.py`（連線字串）。
  - 測試錨點：`test_iter03`（假世界 `UPDATE collect_runs`、`finish_run`）、`test_iter24`（`Cursor24`）、`test_iter58`（`load_state` 鍵順序、反證錨）、`test_iter59`（`save_profiles`、`update_industry`）、`test_iter62`（全檔）。
- 資料：**唯讀 SELECT**，用專案的 `db.connect()`（沒有讀、印、複製 `.env`）：`collect_runs` 全部 43 筆（run_id 1～44，沒有 4）、`company_profile` 彙總、`quarterly_financials`／`quarterly_balance`／`stocks`／`daily_prices`／`monthly_revenue` 中 7889、7848、7869 的列。腳本：scratchpad `an69/ro1.py`～`ro4.py`。**沒有寫資料庫；外部請求 0 次；沒有執行 collect／catchup／history／export／setup-db。**
- 副本實測（scratchpad `an69/`，`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`；測試以 `DB_SERVER=127.0.0.1,9` 執行，副本不連資料庫）：
  - `base/`：改動前 `test_iter01`～`test_iter68` 68 檔 **0 FAIL**。
  - `proto/`（傾向做法）：只有 `test_iter24` FAIL（`Cursor24` 假游標，第六節）；改 1 行後 **68 檔 0 FAIL**。diff：`an69/protoA.diff`（程式＋那 1 行測試）。
  - `an69/verify.py`：例外訊息處理、假世界匯出失敗的 UPDATE 順序、`load_state`、失敗行與公司基本資料行的實際輸出。
  - `an69/verify2.py`：QA62-01 的 5 個缺口在新測試裡補得起來（5 個改壞都會被擋下，第七節）。
  - 原型沒有寫進專案。
- 沒有使用任何 port；只有使用者的 `twstock serve`（8000）在跑，沒有碰。
- 新編號：目前最大 **R259**（`68/02-pm.md`）、**D432**（`68/05-qa.md`：下一個 D433）、**F68-3**、**Q68-4**。本文新增 **F69-1～F69-4**、**R260～R271**、**Q69-1～Q69-4**、**D433～D445**。
- 用詞：本文與原型新增的輸出文字已對守則清單與 `test_iter61.WORDS` 比對（scratchpad `words.sh`），0 命中。

---

## 重點摘要

1. **不改表**。兩項都存進既有的 `collect_runs.detail`（JSON）：
   - 匯出失敗 → `detail.export_error`（字串）。
   - 公司基本資料 → `detail.undated.profile`：成功 `{"n": 新增, "m": 內容更新}`，失敗 `{"err": 訊息}`。
   - 不需要 `setup-db`，`docs/dblayout.md` 的規則（新表或改表）不觸發；`detail` 欄的說明要不要補上新鍵見 D443。
2. **訊息處理**（新函式 `health.err_line`）：只留第一行 → 遮掉 `PWD=`、`Password=`、`UID=`、`User ID=` 後面的值與密碼原文 → 截 120 字（和既有失敗行相同）；空訊息改用例外類別名稱。
3. **`check` 顯示**（逐字草稿）：
   - `⚠️  最近收集失敗：網站匯出，12/08 22:14，訊息：磁碟已滿；之後已成功（12/08 23:00）`
   - `公司基本資料：上市 1,098 家（出表 12/07）、上櫃 900 家（出表 12/08）；最後寫入成功 12/07 21:53`
   - `⚠️  最近收集失敗：公司基本資料寫入，12/08 22:14，訊息：資料庫連線中斷；之後還沒有成功紀錄`
   - 都只顯示，不算異常、不改回傳碼；結果行「最近收集有 N 項失敗」一併計入。
   - 舊紀錄沒有新鍵時，輸出和現在**逐字相同**。
4. **舊測試 1 行**：`tests/test_iter24.py:425` 假游標的條件 `startswith("UPDATE collect_runs")` 改成 `startswith("UPDATE collect_runs SET outcome")`。其餘 67 檔不用改（`test_iter59`、`test_iter62` 都 0 行）。
5. **行數**：程式新增 43、改 5（`health.py` +34／−4、`catchup.py` +5／−1、`profile.py` +4）。新測試 `test_iter69` 約 180～230 行（含 QA62-01 補的 5 項約 25 行）。
6. **QA62-01**：5 個缺口都能在**新的** `test_iter69` 補上，`test_iter62` 不動（D441）。
7. **QA62-02 原因已查清**：
   - 7889 騰勢是 12/01 新上櫃，`stocks` 在 12/01 21:42 才有這一列。
   - 2026Q3 損益表最後一次新增是 11/30，之後季報已齊，就不再抓。
   - 7889 的資產負債表是 12/02 22:24 使用者同意的 `history --only balance --force` 補進來的（`58/01-analyst.md` 有記錄）。
   - 7848、7869（11/16、11/26 上櫃）的舊季別也是同樣情形。
   - 本輪只記錄；要補 7889 的損益表需要外部請求，見 D442。
8. **對 12/10、12/11 的確認沒有影響**：`export.py`、`site/` 不動，匯出內容與耗時不變。下一晚收集只多寫一個 `undated.profile` 鍵（約 20 位元組），請求數不變。

---

## 一、現況

### 1-1 `collect_runs`（唯讀 SELECT，12/08 22:20）

| 項目 | 實測 |
|---|---|
| 筆數 | 43 筆，run_id 1～44（沒有 4）；最新 run 44 是 12/08 22:12～22:14（使用者今晚已收集，ok，匯出 30.8 秒） |
| `detail` 的鍵 | 全部都是 `errors`、`items`、`undated`、`written`；沒有 `warnings`、`gap` |
| `detail` 長度 | 最長 1,745 字、平均 790 字（`NVARCHAR(MAX)`） |
| abnormal | 6 筆（37、35、34、7、6、1），都能由 `errors` 或 `items` 說明 |
| 匯出失敗（abnormal、有新資料、沒有匯出耗時） | **0 筆**：新功能只能用假資料驗證（同第 62 輪 R195） |
| `undated` 有公司基本資料 | 0 筆（目前沒有寫） |
| `detail.errors` 訊息 | 6 則，第一行最長 275 字（mopsov SSL 錯誤，含主機名與路徑）；**沒有** `PWD`、`Password`、`UID=`、`SERVER=` |

### 1-2 匯出失敗目前怎麼記（`catchup.py:393～413`）

1. 先 `write_run`（`detail` 已寫好），才匯出。這樣網站的「更新於」才是這次的時間。
2. `export_all()` 丟例外時：
   - 印 `  ❌ 匯出失敗：{e}`；
   - `finish_run(run_id, ABNORMAL, None)`：outcome 改 abnormal、`export_seconds` 留 NULL。
3. **訊息只印在終端機**，沒有寫進資料庫。所以 `check` 的網站匯出行（第 62 輪 F62-2）沒有「訊息：」段（Q62-6）。
4. 可能的例外：
   - `OSError`（磁碟、權限，訊息含路徑）；
   - `pyodbc.Error`（例：`Login failed for user 'sa'`；pyodbc 的訊息通常不含連線字串，但不能確定每一種都不含）；
   - `SystemExit("❌ 資料庫沒有同時具備成交與法人資料的交易日…")`（`export.py:1974`）；
   - 其他程式錯誤（`KeyError` 等，訊息可能是空的或只有鍵名）。

### 1-3 公司基本資料目前怎麼記

- 呼叫鏈：`execute_plan` → `if wrote_prices:` → `_guard("industry", errors, update_industry)` → `industry.py:23` `save_profiles(twse, tpex, today)`（**回傳值被丟掉**）。
- `save_profiles`（`profile.py:121～148`）的三種結果：
  - 成功：印 🏢 行，回傳 `(新增, 內容更新)`。
  - 表不存在：印 ⚠️，回傳 None。
  - 任何例外：印 `⚠️  公司基本資料寫入失敗（產業別、股數照常更新）：{e}`，回傳 None，**不往外丟**（R161）。
- 所以寫入失敗**不會**進 `errors`。`check` 只能從出表日期停住（≥ 3 個交易日 ⚠️）間接看出（第 62 輪 R196）。
- 目前資料表：上市 1,098 家（出表 12/07）、上櫃 900 家（出表 12/08）；`updated_at` 最大 12/08 14:14（UTC，= 台灣 22:14，run 44）。

---

## 二、設計選項

### 2-1 F62-延伸a：匯出失敗訊息存在哪裡

| 方案 | 做法 | 影響 |
|---|---|---|
| **A（傾向）`detail` JSON 加 `export_error`** | 匯出失敗時 `detail["export_error"] = err_line(e)`，由 `finish_run` 寫回 `detail` | 不改表、不用 `setup-db`；`check`、`load_state` 用 `d.get("export_error")`，舊紀錄沒有這個鍵 |
| B 新欄 `export_error NVARCHAR(200) NULL` | `db.py` DDL 加 `ALTER TABLE … ADD`；`finish_run` 寫新欄；`load_state` 多查一欄 | 改表：要 `setup-db`，`docs/dblayout.md` 依規則改總覽、欄位表（SA diff、QA 核對）。**套用後到執行 `setup-db` 前，匯出失敗時連結果都寫不進去**（UPDATE 找不到欄位），反而失去第 62 輪已有的判斷。`load_state` 的 SELECT 多一欄，`test_iter24`、`test_iter58` 的 6 欄假資料要改 |

- 一年大概只會出現幾次匯出失敗，存在 JSON 已經夠用；而且 `detail` 本來就存 `errors` 的訊息。

### 2-2 怎麼把訊息寫回去（`write_run` 已經先寫了）

| 方案 | SQL | 舊測試（副本實測或推算） |
|---|---|---|
| **A（傾向）`finish_run` 加參數 `detail=None`** | 有值時先 `UPDATE collect_runs SET detail = ? WHERE run_id = ?`（Python 重新 `json.dumps`，同 `write_run`），**再**執行原本的 `UPDATE collect_runs SET outcome = ?, export_seconds = ? WHERE run_id = ?` | **1 行**：`test_iter24.py:425`。`Cursor24` 把所有 `UPDATE collect_runs` 都當結果更新，讀 `params[2]` → 2 個參數的 UPDATE 會 `IndexError`。<br>`test_iter03:1051`（`finish_run(…, None)` 只有 1 個 UPDATE）、`:1317`（最後一個 UPDATE 仍是 `("abnormal", None, run_id)`）都不受影響 |
| B 同一個 UPDATE 用 `JSON_MODIFY` | `SET outcome = ?, export_seconds = ?, detail = JSON_MODIFY(detail, '$.export_error', ?) WHERE run_id = ?` | 參數變成 4 個、順序改變：`test_iter03:1317`、`test_iter24:425～426`、`:450` 至少 3 行；假世界無法驗證 `JSON_MODIFY` |
| C 第二個 UPDATE 寫成不以 `UPDATE collect_runs` 開頭（例：`UPDATE TOP (1) collect_runs …`） | 和 A 相同效果 | 0 行，但只是為了避開假游標的字串判斷，之後的人不容易看懂。不採用 |

- A 的順序（先寫 `detail`、最後才寫結果）讓「最後一個 UPDATE 是結果與耗時」這個既有約定不變。
- 兩個 UPDATE 在同一個連線、同一次 `commit`（`catchup.py:410～411`）。`finish_run` 不動 `finished_at`（網站「更新於」的依據，`test_iter03:1053` 有鎖）。

### 2-3 訊息的長度與敏感資訊

`health.err_line(e, width=120)`（原型 7 行，含 1 行常數）：

1. `str(e)` 去頭尾空白後只取**第一行**；是空字串時用 `type(e).__name__`（例：`KeyError()` → `KeyError`、`SystemExit(1)` → `1`）。
2. 遮掉連線字串的帳密欄位：
   - 規則：`(?i)\b(pwd|password|uid|user id)\s*=\s*[^;'"\s]*` → `\1=***`。
   - 連線字串的格式是 `config.connection_string` 的 `UID=…;PWD=…;`。
3. 遮掉密碼原文：`DB_CONFIG["password"]` 有 4 個字以上時，訊息中出現的原文換成 `***`。只在程式內比對，不印、不存密碼本身。太短的密碼不比對，避免把一般字誤換掉。
4. **先遮、再截**到 120 字，避免截斷時剛好留下半段密碼。120 字和既有 `run_fail_lines`（`health.py:570`）、`collect_balance_safe` 相同。

實測（`verify.py`，假密碼 `hunter22`）：

| 例外 | 存進資料庫的字串 |
|---|---|
| `OSError("磁碟已滿")` | `磁碟已滿` |
| `Exception()` | `Exception` |
| `SystemExit(1)` | `1` |
| `SystemExit("❌ 資料庫沒有同時具備…")` | 原文（第一行，未滿 120 字） |
| 含 `…;UID=sa;PWD=hunter22;` 的兩行訊息 | `…;UID=***;PWD=***;")`（第二行不存） |
| 訊息內含密碼原文 | `token *** here` |
| 300 個字 | 截成 120 個字 |
| 第一行是空白、第二行有字 | `第二行`（先去頭尾空白再分行） |

- `Login failed for user 'sa'` 這種句子裡的帳號名稱不會被遮（不是 `UID=` 格式）。帳號名稱不算密碼，而且 `.env` 以外的文件已經寫過預設帳號 `sa`（`config.py:39`）。若要連這個也遮，見 Q69-2。
- 既有的 `detail.errors`（7 個資料集與其他鍵）目前存的是**完整** `str(e)`，沒有截斷也沒有遮罩（實測最長 275 字，沒有敏感字）。本輪不改，避免動到 `test_iter58`、`test_iter62` 的訊息比對；見 Q69-1。

### 2-4 F62-延伸b：公司基本資料的結果怎麼帶出來

| 方案 | 做法 | 舊測試 |
|---|---|---|
| **A（傾向）`profile.py` 模組層 `RESULT = {}`** | `save_profiles` 成功時 `RESULT.update(n=…, m=…)`，例外時 `RESULT["err"] = err_line(e)`；`execute_plan` 在 `_guard("industry", …)` 前 `PROFILE.clear()`、後 `undated["profile"] = dict(PROFILE)`（有內容才寫） | **0 行**：`industry.py` 一字不改（`test_iter59` 鎖 `    save_profiles(twse, tpex, tw_now().date())     #` 這一行與 `update_industry` 回傳 3） |
| B `update_industry` 回傳 `(changed, profile)` | `industry.py:23` 改成接回傳值；`catchup` 改 `_guard` 寫法 | `test_iter59` 的 `check_save`（`rc == 3` 4 處）、反證錨「寫在 stocks UPDATE 之後」、`test_iter11:189` 的回傳值，至少 6 行 |
| C 收集後查 `company_profile` 的出表日期有沒有前進 | 0 行收集程式 | 看不到失敗訊息；上市出表日期本來就常晚 1 天（Q59-7），會誤判 |

- A 用模組層變數，等於收集流程內的一個暫存。`catchup` 每次呼叫前先清空：如果 `update_industry` 在發請求時就失敗（`errors["industry"]`，已列在 `RUN_FAILS`「產業別」），`save_profiles` 根本沒跑，也不會留下上一次的結果。同一個程序內跑多個假世界的測試也不會互相影響。
- 記錄內容（D439）：

| 情形 | `undated.profile` | 說明 |
|---|---|---|
| 寫入成功（有列） | `{"n": 0, "m": 15}` | 新增、內容更新家數（和 🏢 行相同） |
| 解析或資料庫例外 | `{"err": "資料庫連線中斷"}` | `err_line` 處理過 |
| 表不存在 | 不寫 | `check` 的公司基本資料行本來就寫「尚未建立資料表」 |
| 兩個回應都是 0 列 | 不寫 | 沒有寫入任何列，不算成功；連續發生時出表日期會停住，原本的 ⚠️ 會出現 |
| 沒有新行情（`wrote_prices` 為假）、`update_industry` 請求失敗 | 不寫 | 後者已有 `errors["industry"]` |

### 2-5 `check` 顯示

| 方案 | 內容 |
|---|---|
| **A（傾向）** | (1) 網站匯出行在時間之後加 `，訊息：{最近一次失敗的訊息}`，和 7 個資料集失敗行的順序相同（名稱 → 時間 → 訊息 → 之後是否成功）。<br>(2) 公司基本資料行尾加 `；最後寫入成功 MM/DD HH:MM`。<br>(3) 寫入失敗列在「最近收集失敗」那一群：7 個資料集之後、網站匯出之前（失敗行的順序：資料集 → 網站匯出 → 資料缺口）。 |
| B | 訊息放行尾：`…；之後已成功（…），訊息：…` |
| C | 公司基本資料的成功、失敗都寫在公司基本資料那一行，不進「最近收集失敗」 |

- A 的寫入失敗行沿用 `run_fail_lines` 的規則：只看 `days[-1]` 00:00 以後；最多列 3 個時間＋「等 N 次」；有「之後已成功」或「之後還沒有成功紀錄」。
- 「最後寫入成功」放在行尾，前面是既有的「另 N 家不在最新官方表」（有的話）。
- 不放進 `lines`、不影響 ❌ 計數、`suggest` 與回傳碼（同第 58 輪 D305、第 62 輪 R187）。

---

## 三、輸出逐字草稿（原型實測，`verify.py`）

假資料：run 12/08 22:14 匯出失敗（`磁碟已滿`）而且公司基本資料寫入失敗；12/08 23:00 補匯出成功；12/07 21:53 公司基本資料寫入成功。

```
公司基本資料：上市 1,098 家（出表 12/07）、上櫃 900 家（出表 12/08）；最後寫入成功 12/07 21:53
…（月營收、季報行不變）
⚠️  最近收集失敗：公司基本資料寫入，12/08 22:14，訊息：資料庫連線中斷；之後還沒有成功紀錄
⚠️  最近收集失敗：網站匯出，12/08 22:14，訊息：磁碟已滿；之後已成功（12/08 23:00）

結果：無異常（最近收集有 2 項失敗，見上方 ⚠️）
```

- 沒有 23:00 那筆時，網站匯出行的結尾是既有文字 `；之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）`。
- 舊紀錄（第 69 輪之前）沒有 `export_error`：網站匯出行和第 62 輪逐字相同，沒有「訊息：」段。
- 套用後第一次「有新行情」的收集之前，沒有任何 `undated.profile`：公司基本資料行和現在逐字相同（不會出現「尚無紀錄」之類的字）。
- 匯出失敗的例外是 `SystemExit("❌ …")` 時會出現 `訊息：❌ 資料庫沒有…`，同一行有兩個符號。照原文保留，不另外處理（R268）。

---

## 四、功能（F69）

| 編號 | 內容 | 檔案 | 程式行數（原型實測） |
|---|---|---|---|
| F69-1 | 匯出失敗訊息存進 `detail.export_error`，`check` 網站匯出行加「訊息：」（F62-延伸a、Q62-6；D434～D437） | `health.py`（`err_line`＋`SECRET`、`finish_run` 參數、`load_state` 新鍵 `export_msgs`、`run_fail_lines` 1 行改寫＋1 行）；`catchup.py`（except 內 1 行、`finish_run` 呼叫改 1 行） | health +22／−3、catchup +1／−1 |
| F69-2 | 公司基本資料寫入結果存進 `detail.undated.profile`，`check` 顯示最後成功與寫入失敗（F62-延伸b；D438～D440） | `profile.py`（`RESULT` 與 2 處寫入、import）；`catchup.py`（清空、帶出 3 行，import 1 行）；`health.py`（`load_state` 5 行、`check_report` 1 行、`run_fail_lines` 4 行） | profile +4、catchup +4、health +12 |
| F69-3 | 新測試 `test_iter69`：F69-1、F69-2 與 QA62-01 的 5 個缺口（第七節）、反證、用詞 | `tests/test_iter69.py` | 約 180～230 |
| F69-4 | 文件：`README.md` 測試指令 1 行＋第 69 輪說明 1 行；`docs/iterations/README.md` 1 行；`docs/dblayout.md` `detail` 說明 1 格（D443）；舊測試 1 行（D444） | | ＋3、改 2 |

- `load_state` docstring 加 1 行「第 69 輪：…」，放在第 62 輪那行之後（`test_iter62` 斷言 `DOC_LINE` 存在而且在「ok_at = …」之後，加在後面不影響）。
- `__main__.py` 的 `check` 說明不改；`README.md:51` 的 `check` 行尾**不可接字**（`test_iter58` DOC[0] 鎖，第 62 輪 R192）。

---

## 五、規則與風險（R260 起）

| 編號 | 規則／風險 | 處理 |
|---|---|---|
| R260 | 範圍 | 只改 `health.py`、`catchup.py`、`profile.py`、文件與測試；不改 `export.py`、`site/`、`industry.py`、DDL；不需 `export`、`setup-db`；外部請求 0 |
| R261 | 不改表 | 新資訊都在 `detail` JSON；`docs/dblayout.md` 的規則（新表或改表）不觸發；`detail` 說明文字另由 D443 決定 |
| R262 | 敏感資訊 | 只存 `err_line` 處理過的字串：第一行、遮帳密欄位與密碼原文、先遮再截 120 字；程式不印、不存密碼本身 |
| R263 | `finish_run` 既有約定 | `detail=None` 時 SQL 與參數和現在逐字相同；有 `detail` 時先寫 `detail`、最後一個 UPDATE 仍是結果與耗時；不動 `finished_at` |
| R264 | `load_state` 鍵的順序 | 新鍵 `export_msgs`、`profile_ok`、`profile_errors` 放在第 62 輪那行**之前**（`test_iter58:261` 最後 3 鍵、`test_iter62` 最後 6 鍵）；取值放在迴圈最後（`test_iter62._old_load_state` 會把 `setdefault(k, finished)` 之後的程式拿掉再比對，新鍵維持初始值即可通過） |
| R265 | 舊紀錄 | 沒有新鍵時輸出逐字不變（`test_iter62.check_lines`、`check_place`、`check_result` 以舊格式的 state 驗證，實測通過） |
| R266 | 第 58、62 輪反證錨 | `RUN_FAILS` 不加鍵；`    note = ` 不新增；`test_iter62` 的 `EXB`／`GPB`（網站匯出、缺口兩段）與 `PROF`（公司基本資料兩行）一字不動；新程式註解寫「第 69 輪」，不出現「第 62 輪」（`test_iter62` 鎖 `catchup.py` 只有 1 處「第 62 輪」） |
| R267 | `industry.py` 不動 | `test_iter59` 鎖 `save_profiles(…)` 那一行與 `update_industry` 回傳值；結果經 `profile.RESULT` 帶出 |
| R268 | 訊息原文 | 不翻譯、不去掉 `❌` 等符號；空訊息用例外類別名稱 |
| R269 | 只在有新行情時記公司基本資料 | 和現在的 `update_industry` 時機相同；週末、休市日沒有紀錄，「最後寫入成功」停在前一個交易日是正常的 |
| R270 | 12/10、12/11 確認 | 不改匯出內容與耗時；`check` 的月營收行不變 |
| R271 | 只顯示 | 新行、新段都不進 `lines`，不改回傳碼；結果行的失敗項數一併計入（同第 62 輪） |

---

## 六、舊測試影響（副本實測）

- 改動前 68 檔 0 FAIL；套用原型後 **1 檔 FAIL**（`test_iter24`）；改下面 1 行後 **68 檔 0 FAIL**：

| 檔案:行 | 現在 | 改成 | 原因 |
|---|---|---|---|
| `tests/test_iter24.py:425` | `        elif sql.startswith("UPDATE collect_runs"):` | `        elif sql.startswith("UPDATE collect_runs SET outcome"):` | `Cursor24` 把每個 `UPDATE collect_runs` 都當成 `finish_run`，讀 `params[2]` 當 run_id；新的 `detail` UPDATE 只有 2 個參數 → `IndexError`。改成只認結果那一句，語意和原本相同 |

- 不用改（逐一核對）：
  - `test_iter03:1051～1053`：`finish_run(Cur(), 7, "abnormal", None)` 仍只有 1 個 UPDATE，參數 `("abnormal", None, 7)`，SQL 不含 `finished_at`。
  - `test_iter03:1317`：最後一個 UPDATE 仍是 `("abnormal", None, run_id)`（前面多一個 `detail` UPDATE，`run_updates` 多 1 筆，但斷言看 `[-1]`）。
  - `test_iter58:261`、`test_iter62.check_state`、`test_state`：鍵的順序（R264）。
  - `test_iter62.test_docs_words`：`_segs` 的段落數仍是 23（網站匯出那行內容改了，但仍是 1 段；新行「公司基本資料寫入」不符合它的正規式）；`catchup.py` 的「第 62 輪」仍只有 1 處。
  - `test_iter62.test_contrast`：`EXB`、`GPB`、`PROF`、`INIT＋OLD58` 的錨點都還在而且只有 1 處。
  - `test_iter59`：`industry.py` 不動；`profile.py` 新增的字串不含 `request`、沒有禁用詞；`check_save` 的 `save_profiles` 解析例外仍回 None、印同一行。
  - `test_iter09:203`、`test_iter10:236`、`test_iter52:270`：`execute_plan` 的 plan 沒有行情（`wrote_prices` 為假），`undated` 不多鍵。

---

## 七、QA62-01 與 QA62-02

### 7-1 QA62-01：`test_iter62` 的 5 個測試缺口

- `62/05-qa.md` 5-2 的 Q1、Q2、Q3、Q5、Q11，主流程記為「下次動 `check` 或 `test_iter62` 時再補」（D371 = A）。本輪動 `check`。
- 原型 `verify2.py` 證實可以全部放在**新的** `test_iter69`，`test_iter62` 不用改：

| 缺口 | 新測試做法 | 對應改壞（實測都被擋下） |
|---|---|---|
| Q1、Q2 `run_check` 的 `balance` 接線與季別 | 第 3 輪假世界執行 `run_check`；`balance_count` 換成記錄參數、回 `(7, 1)` 的替身，`check_report` 換成記錄 `balance` 的替身；斷言季別 = `fin_latest_quarter(now)` 的 (年, 季)（12/04 → 2026Q3），`balance` = `(7, 1)` | 傳 `balance=None`；改查 `prev_quarter(...)` |
| Q3 `export_ok` 不限 outcome | 最新一筆是「abnormal（月營收失敗）但有匯出耗時」→ `export_ok` 是那一筆 | 只認 outcome = ok |
| Q5 缺口行 00:00 邊界 | `gap_errors` 一筆剛好 `days[-1]` 00:00 → 列出 | `>=` 改 `>` |
| Q11 公司基本資料 lag 終點 | 12/04 00:08 跑（15:00 前，`days[-1]` = 12/03），上市出表 11/27 → 「已 4 個交易日」（終點用今天會變 5） | 終點改用 `now.date()` |

- 約 25 行，算在 F69-3 裡。D441。

### 7-2 QA62-02：7889 只有資產負債表、沒有損益表（唯讀查）

| 代號 | 上櫃日（`company_profile.listed`） | `stocks` 建立（台灣時間） | 損益表 | 資產負債表 |
|---|---|---|---|---|
| 7889 騰勢 | 2026-12-01 | 12/01 21:42 | **沒有** | 2026Q3（12/02 22:24 寫入） |
| 7848 騏億鑫 | 2026-11-16 | 11/16 22:45 | 2026Q3（11/16） | 2024Q4、2025Q2、2025Q4、2026Q1～Q3（11/28 00:15 寫入） |
| 7869 宏于電機 | 2026-11-26 | 11/26 22:20 | 2026Q3（11/26） | 同上（11/28 00:15 寫入） |

- 原因：
  - 季報、資產負債表都「只寫入 `stocks` 已有的股票」（`financials.py:84`、`balance.py:60` 的 `JOIN stocks`）。新上市公司要等第一個交易日的行情寫入後，`stocks` 才有這一列。
  - 2026Q3 損益表最後一次新增是 11/30（`quarterly_financials` 2026Q3 `created_at` 最晚 11/30）。之後季報已齊（`fin_done`），catch-up 不再抓。所以 12/01 才進 `stocks` 的 7889 一直沒有損益表。
  - 7889 的資產負債表來自 12/02 22:22～22:24 使用者同意的 `history --only balance --force`（`58/01-analyst.md:23`，當天一起補了 2881、2882、2887）。那時 `stocks` 已有 7889，所以多寫了一家。
  - 7848、7869 的舊季別：11/28 00:15 的資產負債表回補時它們已在 `stocks`；損益表的歷史回補在那之前，所以只有資產負債表。
  - 2023Q4 大量「只有資產負債表」是第 63 輪回補的，損益表本來就從 2024Q1 開始，屬正常。
- 影響：
  - 7889 個股頁沒有 2026Q3 季報、ROE（`site/data/stocks/7889.json` 沒有 `q`）。
  - `check` 季報行的「資產負債表 1,988 家」比損益表 1,987 家多 1（QA62-02 的現象）。
  - 第 58 輪 F58-1 只補「有損益表、沒有資產負債表」，反方向不補。
- 處理選項（D442）：
  - A 只記錄（傾向）。
  - B 使用者同意後補抓 7889 的 2026Q3 損益表：`python -m twstock history --start 2026-09-30 --end 2026-09-30 --only financials --force`。上市、上櫃各 1 個請求，另附掛資產負債表各 1 個請求，共約 2～4 個；先 `backup`。
  - C 另開一輪做「新上市公司在季報窗口結束前補抓本季損益表」（改 `make_plan`，要新請求）。
- 本輪不發請求（交辦：外部請求 0），所以 B、C 都不在本輪範圍內。

---

## 八、待確認問題（Q69）

| 編號 | 問題 | 時機 |
|---|---|---|
| Q69-1 | 既有 `detail.errors`（7 個資料集與其他鍵）存的是完整 `str(e)`，沒有截斷、遮罩；要不要也改用 `err_line`。目前 6 則都沒有敏感字，最長 275 字。改了會動到 `test_iter58`、`test_iter62` 的訊息比對 | 之後動收集錯誤處理時 |
| Q69-2 | `Login failed for user 'sa'` 這種句子裡的帳號名稱要不要也遮 | 使用者回饋 |
| Q69-3 | 補匯出的那次若也失敗、而且那晚沒有新資料（`new_data = 0`），第 62 輪的網站匯出行不會列出（D357 的判斷要「有新資料」）。訊息仍會存進 `detail`，但 `check` 看不到 | 遇到時再評估是否放寬 |
| Q69-4 | QA62-02 反方向缺口（只有資產負債表）要不要自動補（D442 C） | 2027Q1 季報窗口（4/15）之前 |

---

## 九、上線

1. PG `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑（分析師查詢時只有使用者的 `twstock serve`）。
2. `git apply` 設計 diff：`twstock/health.py`、`twstock/collectors/catchup.py`、`twstock/collectors/profile.py`、`README.md`、`docs/iterations/README.md`、`docs/dblayout.md`（D443 = A 時）、`tests/test_iter24.py` 1 行、新 `tests/test_iter69.py`。
3. 全部測試 0 FAIL。唯讀 `python -m twstock check` 一次：
   - 這時還沒有新鍵 → 輸出和套用前逐字相同。
   - 可和套用前的輸出 `diff`，因為 run 44 之後還沒有新收集。
4. **不需要 `export`、`setup-db`**。下一次使用者手動收集（有新行情的交易日）後，`check` 的公司基本資料行會出現「最後寫入成功」。

---

## 十、需要使用者決定的事項（D433 起；目前最大 D432）

| D | 問題 | 選項 | 分析師傾向 |
|---|---|---|---|
| **D433** | 本輪範圍 | **A** F62-延伸a＋b，並在新測試補 QA62-01 的 5 個缺口；QA62-02 只記錄原因（D442）；B 只做 F62-延伸a＋b；C 只做 F62-延伸a | **A**：三者都在 `check`／`load_state` 同一區，一次測完；QA62-01 只多約 25 行測試、0 行程式 |
| **D434** | 匯出失敗訊息存在哪裡 | **A** `detail.export_error`（JSON）；B 新欄 `export_error NVARCHAR(200)`（改表、要 `setup-db`） | **A**：不改表；B 在套用後到 `setup-db` 前，匯出失敗時連結果都寫不進去 |
| **D435** | 怎麼寫回 `detail` | **A** `finish_run` 加 `detail=None` 參數：先 UPDATE `detail`、再 UPDATE 結果與耗時；B 同一個 UPDATE 用 `JSON_MODIFY`；C 第二個 UPDATE 改寫法避開假游標 | **A**：`detail=None` 時和現在逐字相同；舊測試 1 行；B 至少 3 行而且假世界驗證不到 `JSON_MODIFY`；C 可讀性差 |
| **D436** | 訊息處理 | **A** 第一行、遮 `PWD`／`Password`／`UID`／`User ID` 的值與 4 字以上的密碼原文、先遮再截 120 字、空訊息用例外類別名稱；B 只取第一行並截 120 字，不遮 | **A**：多 3 行就能確保連線字串的密碼不會進資料庫 |
| **D437** | 網站匯出行的「訊息：」位置 | **A** 時間之後、「之後…」之前（`…，12/08 22:14，訊息：磁碟已滿；之後已成功（…）`），和 7 個資料集失敗行同一個順序；B 放行尾 | **A**：同一群失敗行格式一致；沒有訊息時逐字不變 |
| **D438** | 公司基本資料結果怎麼帶出 | **A** `profile.py` 模組層 `RESULT`，catch-up 每次先清空再讀；B `update_industry` 改回傳值；C 收集後看出表日期有沒有前進 | **A**：`industry.py` 不動、`test_iter59` 0 行；B 至少 6 行舊測試；C 看不到訊息而且會誤判 |
| **D439** | 記錄內容 | **A** 成功 `{"n", "m"}`、例外 `{"err"}`；表不存在、0 列、沒有新行情不記；B 另記兩個市場的出表日期 | **A**：出表日期已在資料表，`check` 本來就查得到 |
| **D440** | `check` 顯示 | **A** 公司基本資料行尾「；最後寫入成功 MM/DD HH:MM」；寫入失敗列在「最近收集失敗」（7 個資料集之後、網站匯出之前），只顯示、計入結果行項數；B 成功與失敗都寫在公司基本資料那一行；C 只顯示失敗，不顯示最後成功 | **A**：失敗訊息和其他失敗集中在同一處，一眼看完；使用者要的「最後成功」放在那一行 |
| **D441** | QA62-01 的 5 個測試缺口 | **A** 在新 `test_iter69` 補（`test_iter62` 不動）；B 改 `test_iter62`（舊測試約 10～15 行）；C 照舊只記錄 | **A**：0 行舊測試，5 個改壞實測都擋得下 |
| **D442** | QA62-02（7889 沒有損益表） | **A** 只記錄原因（第七節）；B 使用者同意後補抓 7889 的 2026Q3 損益表（`history --start 2026-09-30 --end 2026-09-30 --only financials --force`，約 2～4 個請求，先 `backup`）；C 另開一輪做反方向自動補（Q69-4） | **A**：本輪 0 請求；只影響 1 家的 1 季。若想讓 7889 個股頁有季報，可選 B，由 PG 在套用後執行 |
| **D443** | `docs/dblayout.md` 的 `detail` 說明 | **A** 改那一格為「JSON：written / items / errors / undated（含 profile）/ warnings / gap / export_error」（不是改表，0 DDL）；B 不動 | **A**：只改說明 1 格，讓之後查資料的人知道有哪些鍵；沒有測試鎖這一格 |
| **D444** | 舊測試 | **A** 同意改 `tests/test_iter24.py:425` 1 行（第六節）；B 不改（D435 要改成 C） | **A**：只是讓假游標只認結果那一句，斷言不變 |
| **D445** | 套用時機 | **A** PM／SA／QA 完成後就套用，在下一次手動收集之前；B 等 12/11 確認後 | **A**：不改匯出、不需 `export`、`setup-db`，不影響 12/10、12/11 的確認（R270）。`68/02-pm.md` 第三節寫「改收集、`check` 的待辦在 12/11 之後」，原因是避免影響 12/11 的匯出確認，本輪不碰匯出 |

---

## 十一、工作量估計（D433～D445 全 A）

| 檔案 | 改動 | 行數 |
|---|---|---|
| `twstock/health.py` | `import re`、`DB_CONFIG`；`SECRET`＋`err_line`；`finish_run` 參數＋2 行；`load_state` 初始 1 行、取值 6 行、docstring 1 行；`check_report` 1 行；`run_fail_lines` 5 行＋改 1 行 | ＋34／−4 |
| `twstock/collectors/catchup.py` | import 1；`execute_plan` 2；except 1；`finish_run` 呼叫改 1 | ＋5／−1 |
| `twstock/collectors/profile.py` | import 1、`RESULT` 1、寫入 2 | ＋4 |
| `README.md` | 測試指令 1、第 69 輪說明 1（不動第 51 行） | ＋2 |
| `docs/iterations/README.md` | 第 69 輪一行 | ＋1 |
| `docs/dblayout.md` | `detail` 說明（D443） | 改 1 |
| 舊測試 | `test_iter24.py:425` | 改 1 |
| `tests/test_iter69.py`（新） | `err_line`（遮罩、先遮再截、空訊息、密碼太短不比對）；假世界匯出失敗：UPDATE 順序與內容、`finish_run(…, None)` 不變；`load_state` 新鍵與順序（舊格式 state 逐字不變）；`run_fail_lines` 的訊息段、公司基本資料寫入失敗行（之後已成功／還沒有、3 次＋等 N 次、00:00 邊界）；`check_report` 行尾「最後寫入成功」、沒有鍵時不變、回傳碼不變；`save_profiles` 成功／例外／表不存在／0 列對 `RESULT` 的影響；`execute_plan` 先清空再帶出（請求失敗時不留舊值）；QA62-01 5 項；`industry.py`、`export.py` 雜湊不變；反證；用詞 | 約 180～230 |

- 合計：程式新增 43、改 5（上限約 770）；測試約 180～230 行＋舊測試 1 行（上限約 580）。

---

## 十二、上線後要看的事（交 PM 寫進驗收）

| 時機 | 看哪裡 | 正常的樣子 | 不正常時 |
|---|---|---|---|
| PG 套用後 | `python -m twstock check` | 和套用前逐字相同（還沒有新鍵） | 有差異 → 回報 |
| 下一次手動收集（有新行情的交易日）後 | `check` 的公司基本資料行 | 行尾多「；最後寫入成功 MM/DD HH:MM」，時間是這次收集的完成時間 | 沒有 → 對照收集輸出的 🏢 行（有 🏢 行卻沒有 → 回報；印的是 ⚠️ → 應出現「最近收集失敗：公司基本資料寫入」） |
| 同上 | 結果行 | 沒有新的失敗行；回傳碼和以前相同 | — |
| 12/10、12/11 | 月營收行、`stocks/`、`etfp/` 大小與匯出耗時 | 照原計畫確認；本輪不影響 | — |
| 以後若真的匯出失敗 | `check` 的網站匯出行 | 出現「，訊息：…」，內容是終端機那行 `❌ 匯出失敗：` 的第一行（最多 120 字，沒有密碼） | 訊息有連線字串的密碼 → 立刻回報 |

---

## 十三、延伸與待辦更新

| 項目 | 處理 |
|---|---|
| **F62-延伸a**、**Q62-6** | D433 = A 時由 F69-1 完成、移除 |
| **F62-延伸b** | D433 = A 時由 F69-2 完成、移除 |
| **QA62-01**（D371） | D441 = A 時由 F69-3 補齊、移除 |
| **QA62-02** | 原因已查清（第七節）；D442 = A 時改列「只記錄」，併入 Q69-4 |
| Q62-1～Q62-3、Q62-5 | 照舊（同 `62/02-pm.md` 第三節） |
| Q69-1～Q69-4、R260～R271、F69-1～F69-4、D433～D445 | 新增 |
| 第 68 輪上線後確認、Q68-1～Q68-4 | 照舊（同 `68/02-pm.md` 第三節） |
| 12/10 營收、12/11 匯出大小與耗時 | 照舊；本輪不影響 |
| 其餘 | 同 `68/02-pm.md` 第三節（「其餘」那列拿掉 F62-延伸a、b；Q62-x 改成 Q62-1～Q62-3、Q62-5） |

## 使用者決定（2026-12-08）
- D433～D445 全部 A（D434＝A：存 `detail.export_error`，不改表；D442＝A：QA62-02 只記錄；D444＝A：同意改 `test_iter24.py:425` 1 行；D445＝A：各角色完成後、下一次手動收集前套用，不需 export／setup-db）。
