# 第 62 輪｜股市分析師：check 小補強（季報行加資產負債表、最近收集失敗加匯出與資料缺口、公司基本資料一行）

- 主題：使用者 2026-12-03 選「check 小補強」，合併三個待辦：**F58-延伸a**（季報那一行加資產負債表家數或缺幾家）、**F58-延伸c**（「最近收集失敗」也列匯出失敗、`gap_hint` 資料缺口過大造成的 abnormal；第 58 輪 D311 = A 時延後）、**F59-延伸f**（`check` 加「公司基本資料 N 家（出表 M/D）」；第 59 輪 D326 = A 時延後）。
- 本輪偏系統面：不新增資料表、不改匯出格式、不改網站；主要只動 `twstock/health.py`（D358 選 A 時 `collectors/catchup.py` 另加 1 行）。
- 依據：讀程式（HEAD = c2cd3d5，工作目錄只有 `docs/iterations/61/` 未追蹤）、唯讀 SELECT（`collect_runs`、`quarterly_financials`、`quarterly_balance`、`company_profile`、`stocks`，2026-12-03 23:50 左右，台灣時間）、唯讀 `python3 -u -m twstock check` 兩次。**未發任何外部請求、未寫資料庫、未執行 collect／history／export／setup-db、未讀 `.env`、沒有任何 git 寫入操作、沒有用任何 port。**
- 第 61 輪 diff 疊加試驗：在 scratchpad 複本 `an62/tree/`（rsync 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`、`output`、`site/data`）執行 `git apply --check` 與 `git apply docs/iterations/61/03-design.diff`，通過；複本上 `test_iter03、04、09、10、24、40、43、53、54、55、58、59、61` 13 檔全部回傳 0。
- 時間：`collect_runs` 的時間是台灣時間；`company_profile.updated_at` 是資料庫 `GETDATE()`（容器 UTC，實測 `GETDATE() = GETUTCDATE()`），下文已換成台灣時間。
- 新編號：已 grep `docs/iterations`，第 61 輪最大 **R186**、`61/03-design.md:292`「下一個可用 D 編號：D355」；F62／Q62 未使用。本文新增功能 **F62-1～F62-5**、規則 **R187～R198**、問題 **Q62-1～Q62-6**、決策 **D355～D362**。

---

## 一、現況

### 1-1 `check` 目前的輸出（2026-12-03 23:53 實跑，唯讀，回傳 0）

資料集表之後的各行（依程式順序；中間的資料集表省略）：

```
處置／注意股最後成功：2026-12-03 22:26
除權息事件最後成功：至 2026-12-03（2026-12-03 22:28），股票 6 筆、ETF 13 筆（含往回 7 天重查）
除權除息預告最後成功：上市 2026-12-03（62 筆）、上櫃 2026-12-03（67 筆）
集保股權分散最新一週：2026-11-27（股票 1,993 檔、ETF 368 檔）
重大訊息最後成功：上市 2026-12-03（出表 12/03，發言日 12/02，84 筆）、上櫃 2026-12-03（出表 12/03，發言日 12/02，50 筆）
當沖最新：上市 2026-12-03（1,252 筆）、上櫃 2026-12-03（860 筆）；參考值（未到 T+2）：12/02、12/03
月營收 2026/11：已收 98 家（前一月 1,972 家的 5%），⏳ 公布期間（每月 10 日前）
第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊

結果：無異常
```

- 開頭兩行：`🕘 最後一次收集：2026-12-03 22:28（collect --catch-up，有新資料）`、`🗓️  排程：未安裝（安裝方式見 README，由使用者自行執行）`（見 Q62-4）。
- 程式位置（`twstock/health.py`，目前行號）：
  - `check_report`（`:463～531`）：當沖一行 `:507`；月營收 `:509～510`；**季報一行** `:511～513`（`fin = financials_status(...)`，`ABNORMAL` 時接 `，❌ 異常`）；**最近收集失敗** `:514～515`（`fails = run_fail_lines(state, days[-1]) if "run_errors" in state else []`，只顯示、不進 `lines`）；**結果行** `:527～528`（`note = …`，有失敗行時加註「（最近收集有 {k} 項失敗，見上方 ⚠️）」或「（另有最近收集 {k} 項失敗，見上方 ⚠️）」）。
  - `financials_status`（`:436～460`）：季報一行文字；`test_iter10.py:259～270` 逐字鎖定（不可改）。
  - `run_fail_lines`（`:534～547`）：只看 `RUN_FAILS`（`:42～43`）7 個鍵：處置／注意股、除權息事件、月營收、季報、資產負債表、產業別、產業鏈。格式 `⚠️  最近收集失敗：{名稱}，{時間清單}，訊息：{第一行，截 120 字}{結尾}`。
  - `load_state`（`:234～290`）：讀 `collect_runs` 最近 200 筆（`finished_at, new_data, detail, command, outcome, export_seconds`）；`:251` 第 58 輪三個鍵 `balance_on`、`run_errors`、`ok_at` 放在最後。`:260～261` 既有的 `export_failed`：最近一筆「有新資料或有匯出耗時」的紀錄是 `abnormal` 且 `export_seconds` 為 NULL → 匯出失敗（只給 catch-up 決定補匯出，`check` 不顯示）。
  - `run_check`（`:695～717`）：讀 `load_state`、`revenue_counts`、`financial_counts`、`share_state`、`news_state`、`dt_state` 後呼叫 `check_report`（`:714`）。
  - `balance_gap(cur, y, q)`（`:386～392`）：第 58 輪 F58-1 的缺口查詢，先查 `OBJECT_ID('quarterly_balance')`，不存在回 None。

### 1-2 `collect_runs` 怎麼記錄匯出失敗與 `gap_hint`

`collectors/catchup.py` `_run_locked`：

| 情形 | 記錄方式 | `check` 能不能分辨 |
|---|---|---|
| 匯出失敗（`:398～406`） | 先 `write_run`（`:387`，`detail` 已寫好），匯出丟例外後 `finish_run(run_id, ABNORMAL, None)`（`:409`）：**`outcome` 改 abnormal、`export_seconds` 留 NULL**；例外訊息只印在終端機（`  ❌ 匯出失敗：{e}`），**沒有寫進 `detail`** | 可用 `outcome = abnormal`、`new_data = 1`、`export_seconds IS NULL` 推斷（和 `load_state:260～261` 的 `export_failed` 同口徑），但沒有訊息 |
| `gap_hint`（`:325～329`、`:374～376`） | `result = ABNORMAL`，印 `  ❌ 資料缺口超過 {days} 個交易日。請補抓：python -m twstock history --start {gap_hint} --end {plan['days'][0]}`；**`detail` 只有 `written`、`undated`、`errors`、`items`（`:380～381`），沒有缺口欄位** | **不能直接分辨**：只能從「abnormal 但沒有其他原因」反推（見 3-3） |

`detail.items` 只列狀態不是 ok 的逐日項目；`errors` 是所有失敗鍵（含日資料鍵、isolated 鍵 `notices.*`、`tdcc`、`news.*`、`news_days`、`dt_fix.*`）。abnormal 的來源只有 4 種：逐日項目 abnormal、`undated_errors`（7 個鍵）、`gap_hint`、匯出失敗。

### 1-3 近期實例（唯讀 SELECT，`collect_runs` 共 40 筆，run_id 1～41，沒有 4）

| run | 完成時間 | outcome | new_data | 匯出耗時 | abnormal 的原因 |
|---|---|---|---|---|---|
| 41 | 12/03 22:28 | ok | 1 | 31.7 | — |
| 40 | 12/02 22:17 | ok | 1 | 31.5 | — |
| 37 | 12/01 21:47 | **abnormal** | 1 | 32.8 | `errors.revenue`（mopsov 連續失敗） |
| 35 | 11/30 23:56 | **abnormal** | 1 | 33.0 | `errors.financials` |
| 34 | 11/30 22:44 | **abnormal** | 1 | 32.1 | `errors.financials` |
| 7 | 11/04 21:04 | **abnormal** | 1 | 14.8 | `items` 2 項 abnormal |
| 6 | 11/04 00:27 | **abnormal** | 1 | 16.8 | `items` 2 項 abnormal |
| 1 | 10/31 13:13 | **abnormal** | 1 | 14.8 | `errors.alerts`、`revenue`、`industry` |

- abnormal 共 6 筆，**都能由 `errors` 或 `items` 解釋**；`outcome = abnormal AND export_seconds IS NULL` **0 筆** → 目前為止**沒有匯出失敗、也沒有 `gap_hint` 的實例**。新功能只能用假資料驗證（R195）。
- 所有紀錄的 `detail` 鍵都是 `errors`、`items`、`undated`、`written`（`warnings` 0 筆）。
- run 41（12/03 22:26～22:28，53 個請求）`undated` 沒有 `balance`（2026Q3 缺口 0，不排）；沒有休市表 ⚠️（第 58 輪 F58-2 生效）。

### 1-4 資產負債表家數（唯讀 SELECT）

各季「有損益表」與「有對應資產負債表」的家數：

| 季別 | 損益表 | 其中有資產負債表 | 有損益表、沒有資產負債表 | 資產負債表總數 | 金融業損益表／資產負債表 |
|---|---|---|---|---|---|
| 2024Q1～2025Q3（7 季） | 1,858～1,984 | 少 1 | **各 1（1589）** | 1,857～1,985 | 38／38 |
| 2025Q4 | 1,984 | 1,984 | 0 | 1,986 | 38／38 |
| 2026Q1 | 1,982 | 1,982 | 0 | 1,984 | 38／38 |
| 2026Q2 | 1,984 | 1,984 | 0 | 1,986 | 38／38 |
| **2026Q3** | **1,987** | **1,987** | **0** | **1,988** | 38／38 |

- 2026Q3 的資產負債表總數 1,988 比損益表多 1：7889 有資產負債表、沒有損益表（Q58-6 的反方向，不影響本題）。
- `balance_gap(cur, 2026, 3)` = **0**；`balance_gap(cur, 2025, 3)` = 1。
- 2026Q3 窗口到 12/06（`FIN_WINDOW[3]`），之後到 2027-01-14 `check` 季報行顯示 2026Q3「ℹ️ 收集期間已結束」；2027-01-15 起顯示 2026Q4（年報）。

### 1-5 公司基本資料（唯讀 SELECT）

| 市場 | 列數 | `out_date`（全部同一天） | `first_seen` | 內容更新（`updated_at`） |
|---|---|---|---|---|
| TWSE | 1,098 | **2026-12-02** | 12/03（第 59 輪 PG 00:43 寫入） | 12/03 00:43 1,983 列（第一次寫入）；**12/03 22:28 15 列**（run 41） |
| TPEx | 900 | **2026-12-03** | 同上 | 同上 |

- 12/03 00:43 第一次寫入時出表日期是上市 12/01、上櫃 12/02；run 41 後變成上市 12/02、上櫃 12/03 → **run 41 有寫入公司基本資料**，上市出表日期又是晚 1 天（Q59-7 第 2 次觀察，Q62-2）。
- `stocks` 有、表沒有 10 檔（同 `59/04-dev.md` 驗收 59：1589、2867 等）；表有、`stocks` 沒有 6 列（DR 等）。
- 公司基本資料寫入的結果**只印 🏢 行，不寫進 `collect_runs.detail`**（`collectors/profile.py:143`、`industry.py:23`），`check` 只能看資料表本身（R196）。

---

## 二、三項的設計選項

### 2-1 F58-延伸a（F62-1）：季報那一行加資產負債表

資料：`run_check` 取 `fin_latest_quarter(今天)` 的 (年, 季)（和季報行同一季），查
`SELECT COUNT(*) FROM quarterly_balance WHERE fin_year = ? AND fin_quarter = ?`（資產負債表家數 nb）與既有 `balance_gap(cur, 年, 季)`（缺 g 家）；`quarterly_balance` 不存在 → None（不加字）。
實測現值：2026Q3 nb = **1,988**、g = **0**。

| 方案 | 輸出（逐字草稿；`{…}` 由 PM 定稿） | 改動 | 舊測試 |
|---|---|---|---|
| **A（傾向）季報行尾接一段** | g = 0：`第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家`<br>g > 0、窗口內：`…；資產負債表 1,984 家，有損益表、沒有資產負債表 3 家（收集期間內每晚自動補抓）`<br>g > 0、窗口外：`…，ℹ️ 收集期間已結束（12/06），不再收集；資產負債表 1,966 家，有損益表、沒有資產負債表 1 家（可用 history --only balance --force 補抓）` | `check_report` 新的關鍵字參數 `balance=None`（None 不加字），在 `out.append(fin…)` 那行把後綴接在 `fin[1]` 之後、`，❌ 異常` 之前；`financials_status` 不動 | 0（`test_iter10` 鎖 `financials_status` 逐字，不動；`check_report` 舊呼叫不傳 `balance`） |
| B 季報行之後另起一行 | `資產負債表 2026Q3：1,988 家，有損益表、沒有資產負債表 0 家` | 同 A，多 1 行輸出 | 0；但 `test_iter58._expect` 把失敗行插在「季報行的下一行」，B 會讓第 62 輪新測試要另寫插入位置 |
| C 只有缺時才加 | g = 0 時不加字 | 同 A | 0 |

- 「有損益表、沒有資產負債表」和第 58 輪收集行 `📑 資產負債表 …：有損益表、沒有資產負債表的公司 N 家` 同一個說法。
- 不加 emoji（季報行本身已有 ✅／⏳／ℹ️／❌ 一個狀態符號）；g > 0 要不要 ⚠️ 見 D356。
- 第 58 輪 F58-1 的補抓條件在「季報已齊或今天已收過」之後才成立；**公布期間** g > 0 是正常的（新公布的公司當晚隨季報一起抓），所以窗口內的說明寫「每晚自動補抓」，不算異常。
- 窗口外的 g > 0 多為官方彙總表本來就沒有的公司（2024Q1～2025Q3 的 1589），F58-1 不會補，只能手動 `history`。

### 2-2 F58-延伸c（F62-2、F62-3）：最近收集失敗加「網站匯出」「資料缺口過大」

範圍沿用第 58 輪 D306：`finished_at >= days[-1] 00:00` 的紀錄。行放在 7 個資料集的失敗行之後（順序：7 個資料集 → 網站匯出 → 資料缺口過大），**一樣不進 `lines`、不影響 ❌ 計數、`suggest` 與回傳碼**（第 58 輪 D305 = A）；結果行的 `{k}` 把新行算進去。

**(1) 網站匯出（F62-2）**

| 方案 | 判斷 | 改動 |
|---|---|---|
| **A（傾向）依匯出耗時推斷** | `outcome = abnormal`、`new_data = 1`、`export_seconds IS NULL`（有新資料就一定會匯出，除非手動 `--no-export`，R194）；「之後已成功」= 之後有一筆 `export_seconds` 不是 NULL 的紀錄 | 只動 `health.py`：`load_state` 多 2 個鍵（R189） |
| B catch-up 另記匯出失敗訊息 | 匯出失敗時把例外第一行寫進 `detail`（要多一個 UPDATE 或改 `finish_run` 參數） | `catchup.py`、`health.finish_run`；`test_iter03` 假世界的 `UPDATE collect_runs` 參數（`:697～698`）可能要配合 |

方案 A 的輸出（逐字草稿）：

- `⚠️  最近收集失敗：網站匯出，12/03 22:28；之後已成功（12/03 23:05）`
- `⚠️  最近收集失敗：網站匯出，12/03 22:28；之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）`
- 沒有「訊息：」段（訊息沒有存，Q62-6）；時間清單、「等 N 次」規則同 `run_fail_lines`。

**(2) 資料缺口過大（F62-3）**

| 方案 | 判斷 | 改動 | 風險 |
|---|---|---|---|
| **A（傾向）catch-up 把缺口寫進 `detail`** | `_run_locked` 在 `:380～383` 附近加 1 行：有 `gap_hint` 時 `detail["gap"] = [str(gap_hint), str(plan["days"][0])]`；`load_state` 收 `abnormal` 而且有 `gap` 的紀錄 | `catchup.py` +1 行（第 61 輪 diff 不動此檔）、`health.py` | 只對上線後的紀錄有效；舊紀錄 0 筆 gap（1-3），沒有損失 |
| B 只動 `health.py`，用「abnormal 但找不到原因」反推 | abnormal、`errors` 沒有 7 個鍵、`items` 沒有 abnormal、不是匯出失敗 → 推定是缺口 | 0 行 `catchup.py` | 以後若多一種 abnormal 來源會被誤標為缺口；`test_iter58` 的假紀錄（`detail` 沒有 `items`、只有日資料錯誤鍵）就會被誤判，只是不影響第 58 輪的鍵 |
| C 本輪不列缺口 | — | 0 | 見下方說明 |

- C 的理由（第 58 輪 PM D311 的說法）：`check` 預設看 20 個交易日、catch-up 預設 10 個，缺口超過 10 天時 `check` 的逐日評估本來就會出現 ❌。**例外**：用 `collect --catch-up --days N` 補完最近 N 天後，更早的缺口在 `check` 的 20 天之外時，collect 印 ❌ 缺口、`check` 卻是「無異常」；A 可以補上這個情形。
- 方案 A 的輸出（逐字草稿，日期為假設例）：`⚠️  最近收集失敗：資料缺口過大，12/03 22:28，缺口從 2026-10-05 起；請補抓：python -m twstock history --start 2026-10-05 --end 2026-11-19`。補抓指令和 collect 那行相同；`history` 不寫 `collect_runs`，所以不加「之後已成功」（SA 可評估「之後的 catch-up 沒有 gap → 之後已無缺口」，D358 附帶）。

### 2-3 F59-延伸f（F62-4）：公司基本資料一行

資料：`SELECT OBJECT_ID('company_profile')`（不存在 → 提示 `setup-db`）；存在時 `SELECT market, out_date, COUNT(*) FROM company_profile GROUP BY market, out_date`，在 Python 取每個市場最新的出表日期與該日家數。
實測現值：TWSE 12/02 1,098 列、TPEx 12/03 900 列（全部列都在最新出表日期）。

逐字草稿（方案 A）：

| 情形 | 輸出 |
|---|---|
| 正常 | `公司基本資料：上市 1,098 家（出表 12/02）、上櫃 900 家（出表 12/03）` |
| 有列不在最新官方表（下市等，保留最後一份） | `…、上櫃 900 家（出表 12/03）；另 2 家不在最新官方表（保留最後一份）` |
| 出表日期之後已過 ≥ 3 個交易日（至 `days[-1]`） | `…上市 1,098 家（出表 11/27，⚠️ 已 4 個交易日沒有更新）…`（寫法同除權除息預告一行） |
| 某市場沒有列 | `上櫃 尚無資料` |
| 表存在但 0 列 | `公司基本資料：尚無資料` |
| 表不存在 | `公司基本資料：尚未建立資料表，請執行一次 python -m twstock setup-db`（同集保、重大訊息的寫法） |

| 選項 | A（傾向） | B |
|---|---|---|
| 家數口徑（D359） | 每市場只數「出表日期 = 該市場最新出表日期」的列，和收集 🏢 行的家數相同；其他列另寫「另 N 家不在最新官方表」 | 數全部列（含已下市保留的最後一份） |
| ⚠️ 門檻（D360） | 出表日期之後到 `days[-1]` ≥ 3 個交易日（上市平常晚 1 天，不會誤報） | ≥ 2 個交易日；或 C 不加 ⚠️ |
| 位置（D361） | 當沖一行之後、月營收之前（第 40、43、53、55 輪依序往下加的位置） | 季報行之後 |

- 只顯示、不算異常、不影響回傳碼（R187）。
- 公司基本資料只在有新行情的晚上隨產業別更新（`industry.py:23`），週末、休市日不更新，所以用交易日數算。
- 不用 `updated_at`：它只在業務欄變動時更新（第 59 輪規格，`59/02-pm.md:212`），不能代表「最後一次寫入」。

### 2-4 試算：三項都照傾向時，12/03 23:53 的 `check` 尾段

```
當沖最新：上市 2026-12-03（1,252 筆）、上櫃 2026-12-03（860 筆）；參考值（未到 T+2）：12/02、12/03
公司基本資料：上市 1,098 家（出表 12/02）、上櫃 900 家（出表 12/03）
月營收 2026/11：已收 98 家（前一月 1,972 家的 5%），⏳ 公布期間（每月 10 日前）
第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家

結果：無異常
```

12/03 00:00 以來沒有 abnormal 紀錄，所以沒有「最近收集失敗」行；回傳碼 0（和改前相同）。

---

## 三、舊測試錨點與風險核對（預估舊測試 **0 行**）

| 錨點 | 內容 | 本輪對策 |
|---|---|---|
| `test_iter10.py:259～270` | `financials_status` 逐字 | 不動 `financials_status`；後綴在 `check_report` 接 |
| `test_iter10:275～281`、`test_iter09:226～233`、`test_iter03:145～159`、`test_iter04:392～418`、`test_iter06:161～173`、`test_iter24:343～357`、`test_iter40:289～310`、`test_iter43:307～323`、`test_iter53:350`、`test_iter54:391`、`test_iter55:384～385` | 手寫 `state`、不傳新參數的 `check_report` 輸出（多數比對「新行之外其他行不變」） | 新參數 `balance=None`、`profile=None` 關鍵字、預設不印；`state` 沒有新鍵時不印新失敗行（R188） |
| `test_iter58.py:261` `list(st)[-3:] == list(want)` | `load_state` 最後 3 個鍵必須是 `balance_on`、`run_errors`、`ok_at` | 新鍵初始化放在 `:251` 之前（R189） |
| `test_iter58.py:257～261` `run_errors`、`ok_at` 全等 | 假紀錄的匯出耗時都是 1.0 | 匯出成功時間另存新鍵，**不放進 `ok_at`**；匯出、缺口不放進 `run_errors` |
| `test_iter58.py:269～284` `_rep`／`_expect` | 只拿掉第 58 輪 3 個鍵比對；失敗行插在「第 3 季財報」下一行 | `RUNS` 的 abnormal 紀錄都有 7 個鍵的錯誤、匯出耗時 1.0 → 新鍵為空、不多行；`_rep` 不傳 `balance` → 季報行不變 |
| `test_iter58.py:412～438` 反證錨 | `'"chains": ("產業鏈", None)}'`、`'state["run_errors"] if r[0]'`、`"datetime.combine(last_day, time(0, 0))"`、`"ok > ts[-1]"`、`'lines = problem_lines(items, state.get("last_run"))'`、`") + note)"`、`'"financials": ("季報", "financials")'`、`"key=lambda r: r[0])"` | 這些字串一字不改；`RUN_FAILS` 不加鍵（否則 `_mut` 找不到錨會讓反證「靜默通過」） |
| `test_iter58.py:399～403` `check_words` | `re.search(r"    note = .*\n", hea)` 取第一個；段落數 11 | 不新增另一行以 `    note = ` 開頭的程式；新文字另由 `test_iter62` 掃禁用詞 |
| `test_iter58.py:392～393` DOC[0] | README 的 `check` 說明以「結果行加註失敗項數\n」結尾 | **不可在 `README.md:51` 行尾接字**（R192） |
| `test_iter40:521`、`test_iter43:524`、`test_iter53:557`、`test_iter54:462` | `load_state` 的反證錨字串 | 不改這些行 |
| `test_iter40:516`、`test_iter43:520`、`test_iter58:213` | `_run_locked` 的 `undated_errors` tuple 只出現 1 次 | D358 = A 只在 `detail` 那幾行附近加 1 行，不動 tuple |
| `test_iter03:663～711` 假世界 `FakeCursor` | 不認得的 SQL 回 `[]`，`fetchone()` 回 None；含 `fin_year, fin_quarter, COUNT` 的 SQL 會回季報家數 4 欄 | 新查詢先查 `OBJECT_ID`（假世界 → None → 表不存在）；新 SQL 不含 `fin_year, fin_quarter, COUNT`（R191） |
| `test_iter03:162～169`、`test_iter43:325～329`、`test_iter53:354～357` `run_check` 假世界 | 斷言「無異常」、回傳 0、特定行存在 | 假世界多印「公司基本資料：尚未建立資料表…」一行；不含 ❌、不影響回傳碼，斷言仍成立 |
| `test_iter24:371～387` | `load_state` 3、4、6 欄假資料；`export_failed` | 新鍵用 `len(extra)` 判斷（比照 `export_failed`）；`export_failed` 那兩行不動 |
| `test_iter03:948～953`、`test_iter40:230`、`test_iter43:271` 等 | `gap_hint` 的回傳碼與輸出；`detail["items"]` 比對 | D358 = A 只多一個 `detail` 鍵，不影響這些比對 |

- 以上逐一核對後**預估舊測試 0 行**；SA 實作後要在套用第 61 輪 diff 的複本上再跑 `test_iter01`～`test_iter61`（R193）。若仍要改，逐行列出檔名與行號，經使用者同意才改。

---

## 四、與第 61 輪 diff 的衝突分析

| 檔案 | 第 61 輪 diff | 第 62 輪預計 | 結論 |
|---|---|---|---|
| `twstock/health.py` | 不動 | 主要改動 | 無重疊 |
| `twstock/collectors/catchup.py` | 不動 | D358 = A 時 +1 行 | 無重疊 |
| `twstock/__main__.py` | 不動 | 視需要 0～1 行（`check` 說明） | 無重疊 |
| `twstock/export.py`、`site/stock.js`、`site/index.html` | 改 | 不動 | 無重疊 |
| `tests/test_iter55、56、57、60.py`（改）、`test_iter61.py`（新） | 改／新增 | 不動；新增 `tests/test_iter62.py` | 無重疊 |
| `README.md` | 2 段：測試清單在 `test_iter60` 那行之後加 `test_iter61`（`@@ -103`）；輪次說明在「第 60 輪」段落之後加「第 61 輪」段落（`@@ -181`） | 同兩處各加 1 行（`test_iter62`、「第 62 輪」段落），位置正好接在第 61 輪新增的行之後 | **相鄰插入**：若第 62 輪 diff 以目前 HEAD 產生，hunk 的上下文會和第 61 輪重疊而套不上 |
| `docs/iterations/README.md` | 第 60 輪那行之後加第 61 輪一行 | 再加第 62 輪一行 | 同上 |

避免方式（R193）：

1. PG 順序：第 61 輪 PG 套用（含使用者確認）→ 第 62 輪 PG。
2. **第 62 輪 SA 在「已套用第 61 輪 diff 的複本」上做原型並產生 `03-design.diff`**（本輪分析師已驗證第 61 輪 diff 可在目前 HEAD 乾淨套用，複本 13 檔相關測試全通過）；SA 產生後在第二份「HEAD＋第 61 輪 diff」的乾淨複本 `git apply --check` 再確認。
3. 若第 61 輪 PG 時 diff 有變動（PG 手動修改），第 62 輪 PG 先 `git apply --check`；失敗時只有 README 這 3 行要重新對位，程式與測試不受影響。
4. 若第 61 輪延後或取消，第 62 輪 SA 改以目前 HEAD 重出文件 hunk（3 行），程式 hunk 不變。

---

## 五、功能清單

| 編號 | 內容 | 檔案 | 生產程式行數（估） |
|---|---|---|---|
| F62-1 | 季報行接「資產負債表 N 家」與缺口（F58-延伸a；D355、D356） | `health.py`（新函式查家數、`check_report` 後綴、`run_check`） | 8～12 |
| F62-2 | 最近收集失敗加「網站匯出」（F58-延伸c；D357） | `health.py`（`load_state` 2 個新鍵、失敗行） | 10～14 |
| F62-3 | 最近收集失敗加「資料缺口過大」（F58-延伸c；D358） | `catchup.py` +1、`health.py` | 6～10 |
| F62-4 | `check` 加「公司基本資料」一行（F59-延伸f；D359～D361） | `health.py`（`profile_state`、`profile_line`、`check_report`、`run_check`） | 18～24 |
| F62-5 | 文件與測試 | `README.md` 2 行（測試清單、第 62 輪段落）、`docs/iterations/README.md` 1 行；`health.py` `load_state` docstring 1 行；新 `tests/test_iter62.py` | 文件 3～4 |
| F62-延伸a | 匯出失敗時把例外訊息存進 `collect_runs`（Q62-6） | `catchup.py`、`health.finish_run` | 列入待辦 |
| F62-延伸b | 公司基本資料寫入結果寫進 `detail.undated`（`check` 可顯示「最後成功」與寫入失敗） | `profile.py`、`industry.py`、`catchup.py` | 列入待辦 |

---

## 六、規則與風險（R187 起）

| 編號 | 類別 | 內容 |
|---|---|---|
| R187 | 回傳碼 | 三項都只顯示：不進 `lines`、不影響 ❌ 計數、`suggest` 與回傳碼（沿用第 58 輪 D305 = A） |
| R188 | 相容 | `check_report` 新參數用關鍵字、預設 None（不印）；失敗新行只在 `state` 有新鍵時處理；舊測試手寫的 `state` 與舊呼叫方式輸出不變 |
| R189 | 相依 | `load_state` 新鍵初始化放在第 58 輪三鍵（`:251`）之前；`run_errors`、`ok_at` 的內容不變；`RUN_FAILS` 不加鍵、最後的 `"chains": ("產業鏈", None)}` 不改 |
| R190 | 相依 | `test_iter58` 反證錨字串、`test_iter40/43/53/54` 的 `load_state` 反證錨、`_run_locked` tuple、`financials_status` 全部不改；不新增以 `    note = ` 開頭的程式行 |
| R191 | 假世界 | 新查詢先查 `OBJECT_ID`；SQL 不含 `fin_year, fin_quarter, COUNT`；假世界下多一行「尚未建立資料表」，不含 ❌ |
| R192 | 文件 | 不在 `README.md:51`（`check` 說明）行尾接字（`test_iter58` DOC[0] 以「結果行加註失敗項數\n」結尾）；第 62 輪的 `check` 說明寫在新的「第 62 輪」段落；測試清單行接在 `test_iter61` 之後 |
| R193 | 順序 | PG 排在第 61 輪 PG 之後；SA 在「HEAD＋第 61 輪 diff」的複本產生 diff 並在乾淨複本 `git apply --check`；全部測試在套用後的複本跑 `test_iter01`～`test_iter61`＋`test_iter62` |
| R194 | 定義 | 匯出失敗 = `outcome = abnormal`、`new_data = 1`、`export_seconds IS NULL`，完成時間 ≥ `days[-1]` 00:00；手動 `--no-export` 而且異常的那次會被列為匯出失敗、`collect --date` 沒有新資料但匯出失敗時不列（和既有 `export_failed` 同樣的限制） |
| R195 | 驗證 | 目前 0 筆匯出失敗、0 筆缺口紀錄（1-3），新行只能用假資料驗證；上線後第一次真的發生時再對照終端機輸出 |
| R196 | 定義 | 公司基本資料一行只看資料表（家數、出表日期），不看收集紀錄；寫入失敗只能從出表日期停住看出（⚠️ 門檻，D360） |
| R197 | 用詞 | 新增的輸出文字與文件不可用禁用詞（同第 61 輪清單；`test_iter62` 掃描新函式與新文件段落） |
| R198 | 驗證 | 本輪 SA、PG、QA 都 0 個外部請求、不寫資料庫、不新增或修改資料表、不需 `setup-db`、不需 `export`；PG 只跑測試與唯讀 `check` |

---

## 七、待確認問題（Q62-1 起）

| 編號 | 問題 | 影響 |
|---|---|---|
| Q62-1 | 使用者 12/04 貼的 12/03 晚輸出：🏢 行與資料庫是否一致（資料庫顯示 run 41 已寫入：上市出表 12/02、上櫃 12/03，內容更新 15 家）；第 58 輪「最近收集失敗」、資產負債表補抓那晚沒有觸發（run 41 是 ok、2026Q3 缺口 0） | 本輪設計不依賴；D360 門檻與 F62-4 逐字以此為準，若 🏢 行出現 ⚠️ 再調整 |
| Q62-2 | 上市 `出表日期` 是否固定晚 1 天（Q59-7；目前 2 次觀察：12/01 vs 12/02、12/02 vs 12/03） | D360 門檻 3 個交易日有餘裕；若上市有時晚 2 天也不會誤報 |
| Q62-3 | 官方出表日期會不會是週末或休市日 | 「幾個交易日沒有更新」從出表日期隔天算起，週末出表也能算，不影響門檻 |
| Q62-4 | `check` 顯示「排程：未安裝」、`logs/collect.log` 不存在、12/03 只有 1 次收集（run 41，22:26 開始）：12/03 晚是手動執行嗎？ | 第 58 輪上線後確認「12/03 17:30 起沒有 🗓️ 行」要改看手動那次的輸出；不影響本輪 |
| Q62-5 | 使用者是否會手動用 `collect --no-export`？ | R194 誤列的機率 |
| Q62-6 | 匯出失敗的訊息要不要存進資料庫（F62-延伸a） | 本輪方案 A 沒有「訊息：」段 |

---

## 八、需要使用者決定的事項（D355 起；每項預設 A）

| 編號 | 事項 | 選項 | 分析師傾向與理由 |
|---|---|---|---|
| D355 | 資產負債表放哪裡、怎麼寫（F62-1） | A 季報行尾接「；資產負債表 N 家」，缺時加「，有損益表、沒有資產負債表 G 家（…）」；B 季報行之後另起一行；C 只有缺時才加 | **A**：一眼看到損益表、資產負債表兩個家數；不動 `financials_status`、舊測試 0 行 |
| D356 | 資產負債表有缺口時要不要 ⚠️ | A 不加 emoji，只寫說明（窗口內「每晚自動補抓」、窗口外「可用 history --only balance --force 補抓」）；B 窗口外有缺口加 ⚠️ | **A**：窗口外的缺口多是官方表本來就沒有（1589 連續 7 季），加 ⚠️ 會連續幾個月出現 |
| D357 | 匯出失敗怎麼判斷（F62-2） | A 依 `export_seconds`（abnormal＋有新資料＋沒有匯出耗時），只動 `health.py`；B catch-up 另記錯誤訊息 | **A**：和既有 `export_failed` 同口徑、0 行舊測試；訊息列為 F62-延伸a |
| D358 | 資料缺口過大怎麼列（F62-3） | A `catchup.py` 加 1 行把缺口起訖寫進 `detail`，`check` 依此列；B 只動 `health.py`，用「abnormal 但找不到原因」反推；C 本輪不列 | **A**：判斷明確，不會把以後新增的異常來源誤標；`catchup.py` 不在第 61 輪 diff 內 |
| D359 | 公司基本資料的家數口徑（F62-4） | A 只數最新出表日期的列（＝🏢 行家數），其他列另寫「另 N 家不在最新官方表」；B 數全部列 | **A**：可以直接和收集時的 🏢 行對照 |
| D360 | 公司基本資料何時加 ⚠️ | A 出表日期之後 ≥ 3 個交易日；B ≥ 2 個交易日；C 不加 | **A**：上市平常晚 1 天；與除權除息預告一行同門檻 |
| D361 | 公司基本資料一行的位置 | A 當沖一行之後、月營收之前；B 季報行之後 | **A**：延續第 40、43、53、55 輪逐行往下加的位置；月營收、季報兩行與失敗行保持相鄰 |
| D362 | 本輪範圍 | A 三項（F62-1～F62-4）一輪做完；B 只做 F62-1、F62-4（只動 `health.py`），F62-2、F62-3 下輪 | **A**：都在 `check`，合計約 45～60 行，0 個請求、0 次寫資料庫 |

---

## 九、工作量估計

| 項目 | 生產程式 | 測試（`tests/test_iter62.py`） |
|---|---|---|
| F62-1 | 8～12 行 | 家數查詢（sqlite 跑同一段 SQL、表不存在）、g = 0／窗口內 g > 0／窗口外 g > 0 三種後綴、❌ 異常時後綴位置、舊呼叫不變、反證 3～4 列 |
| F62-2 | 10～14 行 | `load_state` 新鍵（3、4、6 欄舊列、新到舊）、範圍邊界、之後已成功／還沒有、結果行 `{k}` 含新行、回傳碼不變、`test_iter58` 的 `RUNS` 不多行、反證 3～4 列 |
| F62-3 | 6～10 行 | 假世界 `test_s3_gap_hint` 情境 `detail["gap"]` 起訖、失敗行逐字、沒有缺口時不寫鍵、反證 2～3 列 |
| F62-4 | 18～24 行 | 正常、另 N 家、⚠️ 門檻（2／3 個交易日、跨週末）、某市場沒有列、0 列、表不存在、位置（當沖之後、月營收之前）、假世界 `run_check` 回傳 0、反證 4～5 列 |
| 文件、用詞 | README 2 行、`docs/iterations/README.md` 1 行、docstring 1 行 | 禁用詞掃描、README 段落與測試清單 |
| 合計 | **約 45～60 行**（上限 770 以內） | **約 300～400 行**（上限 580 以內）；舊測試 **0 行** |

---

## 十、上線

- 本輪 **0 個外部請求、不寫資料庫、不新增或修改資料表、不需 `setup-db`、不需 `export`、不回補**；`site/`、`export.py`、`db.py`、`docs/dblayout.md` 0 行。
- PG 排在第 61 輪 PG 之後：`git apply --check` → `git apply` → `test_iter01`～`test_iter62` → 唯讀 `python3 -u -m twstock check`（預期多一行「公司基本資料：上市 1,098 家（出表 12/02 或更新）…」、季報行尾多「；資產負債表 1,988 家」、回傳碼和改前相同）。
- 上線後觀察（給 PM 第四節）：每天 `check` 的公司基本資料出表日期跟著前進（上市晚 1 天）；2027-01-15 起 2026Q4（年報）公布期間季報行出現「有損益表、沒有資產負債表 N 家（收集期間內每晚自動補抓）」，季報齊後隔天 F58-1 補抓、缺口歸 0；第一次匯出失敗或 `gap_hint` 時，對照終端機的 `❌ 匯出失敗`／`❌ 資料缺口超過` 與 `check` 的 ⚠️ 行。

## 使用者決定（2026-12-04）
- D355～D362 全部 A（D358＝A：`catchup.py` 加 1 行寫 `detail["gap"]`）。
- Q62-4：使用者確認每晚收集是自己手動執行，「排程：未安裝」屬正常。下一個 D 從 D363。
