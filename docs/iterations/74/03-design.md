# 第 74 輪｜System Analyst：收集錯誤訊息遮罩補齊（`collect_runs.detail.errors` 改用 `err_line`；Q69-1、Q69-2）設計

- 撰寫日期：2026-12-10（四），台北時間。
- 輸入：`74/01-analyst.md`（D481～D485 全 A，舊測試 0 行）、`74/02-pm.md`（驗收 38 條、二之十反證）、原型 scratchpad `an74/protoA.diff`、`an74/protoA_test74.diff`、PM 實驗 `pm74/exp.py`；格式參考 `69/03-design.md`、`69/03-design.diff`。
- 產出：本檔與 `03-design.diff`（**相對 HEAD a1eeaaf**，a/ b/ 前綴、路徑相對專案根目錄；正式專案 `git apply --check` 通過）。
- **不改表**：DDL 0 變更；`docs/dblayout.md` 0 變更（D484 = A）；不需 `setup-db`、`export`、回補、備份。

### 守則與做法

- SA 全程 0 個外部請求、0 次寫資料庫、沒有唯讀 SELECT（本輪設計不需要）；沒有跑 `collect`／`export`／`setup-db`／`history`／`catchup`／`backup`；沒有讀 `.env`；正式專案沒有 git 寫入操作，只新增本檔與 `03-design.diff`；沒有開瀏覽器、沒有用 8001／8002。
- 正式專案只做：讀檔、`git status`、`git log`、`git apply --check docs/iterations/74/03-design.diff`（通過）。
- 複本甲（scratchpad `sa74/w/`，`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`，移除未追蹤的 `docs/iterations/74/`）：`git init` → 套原型 `protoA.diff` → 加文件 3 行、新測試 → `git diff` 產生本輪 diff。
- 複本乙（scratchpad `sa74/b/`，同一個 rsync 重建）：套本輪 diff → 與複本甲 `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → `test_iter01`～`test_iter74` 全部執行。
- 複本測試都以 `DB_SERVER=127.0.0.1,9` 執行，不連資料庫（假世界、假 cursor、純函式）。

---

## 一、總覽

| 檔案 | numstat（+／−） | 內容 |
|---|---|---|
| `twstock/collectors/catchup.py` | +1／−1 | `:383` `detail` 那行，`errors` 的值 `str(v)` → `health.err_line(v)`，行尾註解（逐字同 PM 二之一 A、原型） |
| `README.md` | +2 | 測試清單 1 行（`test_iter73` 之後）、第 74 輪說明 1 行（`- 第 73 輪前端小項：` 之後），逐字同 PM 二之一 B |
| `docs/iterations/README.md` | +1 | 第 74 輪一行（開頭逐字同 PM 二之一 C；寫到 SA，PG／QA 再補） |
| `tests/test_iter74.py` | +247（新檔） | 5 個 test、反證 26 項 |

- 程式 +1／−1，**與原型逐字相同**；不加 import（`health` 已匯入），`err_line` 用預設 `width=120`，鍵仍是 `str(k)`。
- `health.py`、`export.py`、`db.py`、`daily.py`、`profile.py`、`tradingcal.py`、`fetch.py`、`__main__.py`、`site/`、`docs/dblayout.md`、`tests/test_iter01～73.py` **0 變更**（複本甲 `git diff --stat` 只有上表 4 檔）。
- **舊測試 0 行**。
- diff 共 **296 行**（含新測試 247 行）。新測試超過 PM 估計的 120～200 行（驗收 24 允許，上限 580）：多出的是改前／改後同一世界比對（驗收 7、11、13）、E7 跨界案例與反證 26 項。

---

## 二、逐項設計

### 2-1 `catchup.py:383`（F74-1；驗收 1～3）

```python
    detail = {"written": written, "undated": undated, "errors": {str(k): health.err_line(v) for k, v in errors.items()},     # 第 74 輪 Q69-1：同 export_error
```

- `:384` `items`（`"m": i.reason[1]`）、`:385～386` `warnings`、`:138` `⚠️ … 失敗：{e}`、`:376` `❌ {k}：{errors[k]}`、`:411` `export_error` 逐字不變（D482 = A、R309）。
- 寫入時 `err_line` 在 `mock` 以外會讀本機真實 `DB_CONFIG["password"]`，這是第 69 輪既有行為；`err_line` 不印、不存密碼。
- 匯出失敗那次 `finish_run` 重寫的就是這份 `detail`，`errors` 已處理過（PM 二之二）。

### 2-2 寫入結果（驗收 5～13，實跑確認）

假密碼 `hunter22`；`BalWorld(D(11, 30))`、11/30 23:56，mock `catchup.collect_balance` 丟出：

| # | 例外 | 存進 `detail.errors["balance"]` |
|---|---|---|
| E1 | `FetchError("mopsov 連續失敗：連線 UID=sa;PWD=hunter22;" + "x"*150 + "\n第二行")` | `mopsov 連續失敗：連線 UID=***;PWD=***;` 補 `x` 到 120 字 |
| E3 | `KeyError("Code")` | `'Code'` |
| E4 | `ValueError("")` | `ValueError` |
| E5 | `RuntimeError("\n第二行才有字")` | `第二行才有字` |
| E6 | `RuntimeError("[28000] [Microsoft][ODBC Driver 18 for SQL Server][SQL Server]Login failed for user 'sa'. (18456) (SQLDriverConnect)")`（116 字） | 原文（帳號不遮，D483 = A） |
| E7（SA 補） | `FetchError("y"*116 + "hunter22；結尾")`：密碼原文跨過第 120 字 | `"y"*116 + "***；"`（120 字）；「先截再遮」會留下 `hunt` |

- E2（`BalWorld.bal_down`，上市 HTTP 500）：改前、改後整份 `detail` 相同、回傳碼相同（驗收 7）。
- 非 `RUN_FAILS` 的鍵與 `(鍵, 日期)` 的鍵（PM `pm74/exp.py` 的注入）：`BalWorld(D(11, 27))`、11/30 23:56，mock `catchup.collect_futures` 丟 E1、`daily._collect_key` 只對 `etf.TPEx` 丟 E1 → `errors["futures"]` 與 `errors["('etf.TPEx', datetime.date(2026, 11, 30))"]` 都等於 E1 的結果；鍵集合與改前相同（驗收 9～11）。
- 每個情境都和「改前程式」跑同一個世界比較：回傳碼、`w.notices`、`w.exports`、`undated`、`written`、`items`、鍵集合都相同（驗收 11、13）。
- 終端機仍印完整 E1（含第二行、含密碼）：`  ⚠️  balance 失敗：…`、`  ❌ balance：…`（驗收 12、R309）。

### 2-3 `check` 讀取（`health.py` 不變；驗收 14～17）

- E1 的 `detail` 做成一列餵 `load_state`／`run_fail_lines(…, D(11, 30))`：第一行逐字 `⚠️  最近收集失敗：資產負債表，11/30 23:56，訊息：` + E1 結果 + `；之後還沒有成功紀錄`。
- 冪等：E1、E3～E7 都滿足 `err_line(err_line(e)) == err_line(e) ==` 表中的值；存的值餵 `run_fail_lines`，訊息段等於存的值。
- 舊紀錄：`financials` 267 字單行（仿 run 34）→ 訊息段 = 前 120 字；SA 另補 `revenue` 為 `"\n第二行"`（第一行空白）→ 訊息段為空字串（和改前相同；讀取端若改用 `err_line` 會變成 `第二行`，用來擋「讀取端也改」）。
- `test_iter58.check_report() == []`、`check_state() == []`。

### 2-4 新測試 `tests/test_iter74.py`（驗收 2～17、20～22、25～27；二之十）

| test | 內容 |
|---|---|
| `test_detail` | `check_detail(cat)`：上表 E1、E3～E7 經資產負債表注入、E2 HTTP 500、期貨＋`etf.TPEx`；每個情境改前改後同一世界比對 |
| `test_read` | `check_read(hea)`：冪等、訊息段、舊紀錄兩種；`test_iter58.check_report`、`check_state` |
| `test_source` | `check_source(cat)`：新行 1 次、`str(k): str(v)` 0 次、`health.err_line(` 2 次、`第 74 輪` 1 次；把新行換回舊行後 sha1 前 8 碼 = HEAD 的 `catchup.py`（`07e59819`，改前重建，同第 72、73 輪做法）；`KEEP` 5 個片段各 1 次 |
| `test_docs_words` | `check_docs`：README 兩行逐字與位置、`docs/iterations/README.md` 新行開頭與位置；`health.py`、`export.py`、README 的 `check` 行與第 69 輪那行都不含「第 74 輪」；本輪新字串與本測試全文對 `test_iter62.WORDS`（= `test_iter61.WORDS` 再加第 62 輪補的 2 個詞，已含守則禁用詞）0 命中 |
| `test_contrast` | 反證 26 項，每項替換前斷言錨字串只有 1 處；改壞後丟例外也算擋下（「只取第一行不遮」遇到 E4 空訊息會 `IndexError`） |

- 跑法：`_run(cat, w, now, bal, fut, etf)` 先套 mock（假密碼、注入），再進 `test_iter03.env` 與 `BalCursor`，最後用 `test_iter52._fns` 把 `cat` 原始碼的 `_guard`、`make_plan`、`plan_is_empty`、`execute_plan`、`_run_locked` 放進同一個名稱空間（比 `test_iter58._env` 多 `_guard`，「終端機也遮」的反證才會生效）。
- 所有 `err_line` 與假世界都包在 `mock.patch.dict(health.DB_CONFIG, {"password": "hunter22"})` 內（驗收 26）。
- 反證 26 項（全部實跑擋下）：
  - 寫入值（5）：改回 `str(v)`、`str(v)[:120]`、`str(v).splitlines()[0][:120]`、`err_line(v, 200)`、`err_line(str(v)[:120])`（E7 擋）。
  - 範圍與鍵（3）：只處理 `RUN_FAILS` 的鍵、只處理字串鍵（`etf.TPEx` 擋）、鍵只留資料集名（鍵集合擋）。
  - 不該動的（8）：`_guard` 的 `⚠️` 行也遮、`❌` 行也遮（終端機擋）、`items` 的 `m` 也遮、`warnings` 也遮、註解改字、順手改別行（改前重建雜湊擋）、讀取端改用 `err_line`、讀取端截 100 字（舊紀錄擋）。
  - 文件（10）：README 測試行缺漏、位置錯、說明行改字、說明行位置錯、README `check` 行被改、輪次行缺漏、輪次行開頭改字、`health.py`／`export.py` 註明本輪、新文字出現詞表詞（動態取 `sorted(WORDS)[0]`）。

### 2-5 文件（驗收 20～22）

- `README.md`：`:118` 之後新增測試行、`:209`（第 73 輪說明）之後新增第 74 輪說明（套用後在 `:211`），逐字同 PM 二之一 B；`README.md:51` 與第 69 輪那行不改。
- `docs/iterations/README.md`：第 73 輪那行之後新增第 74 輪一行，寫分析師、PM、SA 摘要；PG、QA 完成後由主流程補。

---

## 三、與 PM 規格的差異

1. **驗收 4 不寫死 `health.py`、`export.py` 的 sha1（D486，傾向 B）**：`export.py` 幾乎每輪都改，寫死整檔雜湊會讓之後每一輪都要改 `test_iter74` 的舊測試行。改成：(a) 讀取端用行為擋（舊紀錄「第一行空白」與 267 字兩案例，`run_fail_lines` 改用 `err_line` 或改寬度都會被擋）；(b) 兩檔不含「第 74 輪」；(c) 逐位元組不變由 SA（複本 `git diff --stat`）、PG（`git diff --stat`）、QA（HEAD 重建比對）以 git 核對。`catchup.py` 仍用「改前重建雜湊」（第 72、73 輪同樣做法）。
2. **驗收 21 的 `README.md:51` 不變**：同上理由（`check` 那行常隨各輪加字），測試只斷言不含「第 74 輪」，逐字不變由 git 核對（併入 D486）。
3. 二之十所列反證全部涵蓋；另補 E7、舊紀錄第一行空白、`❌` 行、註解改字、順手改別行、輪次行開頭改字等。

---

## 四、驗證結果

| 項目 | 結果 |
|---|---|
| 正式專案 `git apply --check docs/iterations/74/03-design.diff` | 通過 |
| 複本乙套用後與複本甲 `diff -r` | 0 差異 |
| 複本乙 `test_iter01`～`test_iter74`（`DB_SERVER=127.0.0.1,9`） | **74 檔 0 FAIL**（見下） |
| `tests/test_iter74.py` 單獨執行 | 5 個 test 通過、反證 26 項全部擋下（約 1 秒） |
| 舊測試改動 | 0 行 |
| 用詞（本檔、diff 新增行，對 `test_iter62.WORDS`） | 0 命中（外部例外訊息原文不在範圍） |

- 複本乙全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 74 檔、無 FAIL 輸出，約 2 分 15 秒。

---

## 五、PG 套用

照 PM 二之九 PG 表；本 diff 沒有 `site/` 改動、不需 `?v=`、不需 export。`git apply` 後 `git diff --stat` 應只有一、總覽的 4 檔（`tests/test_iter74.py` 為新檔）。

## 六、需要使用者決定的事項（D486 起；目前最大 D485）

| 編號 | 問題 | 選項 | 傾向 |
|---|---|---|---|
| **D486** | 驗收 4、21 的「與 HEAD 逐位元組相同」要不要寫死在 `test_iter74` | **A** 照 PM 寫死 `health.py`、`export.py` sha1 前 8 碼（之後動到這兩檔的每一輪都要改 `test_iter74` 1～2 行）；**B** 測試只用行為與「不含第 74 輪」核對，逐位元組由 SA／PG／QA 以 git 核對 | **B 傾向**（本 diff 已照 B 實作）：避免之後每輪改舊測試；本輪的「沒動」由 git 核對即可。選 A 時 `test_iter74` 加 2 行（`health.py` 的 sha1 前 8 碼 `HEA_SHA`、`export.py` 的 `EXP_SHA`，由 SA 以 HEAD 實算後補上） |

## 使用者決定（2026-12-10，使用者授權自動執行，照 SA 傾向）
- D486＝B：`test_iter74` 不寫死 `health.py`、`export.py` 雜湊，改用行為核對加「不含第 74 輪」；逐位元組不變由 SA／PG／QA 以 git 核對。
