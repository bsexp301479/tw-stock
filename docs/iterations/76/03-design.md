# 第 76 輪｜System Analyst：收集紀錄 `items[].m`、`warnings` 也改用 `err_line`（Q74-1）設計

- 撰寫日期：2026-12-11（五），台北時間。
- 輸入：`76/01-analyst.md`（D498～D504 全 A，舊測試 6 行已同意）、`76/02-pm.md`（驗收 40 條、二之一逐字、W1～W8、二之十反證；D505～D507 全 A）、原型 scratchpad `an76/proto76.diff`（程式 2 行＋舊測試 6 行）；格式參考 `74/03-design.md`、`74/03-design.diff`。
- 產出：本檔與 `03-design.diff`（**相對「HEAD 05e9a44＋第 75 輪 `75/03-design.diff`」**，a/ b/ 前綴、路徑相對專案根目錄）。第 75 輪 diff 尚未套用，所以本 diff 在正式專案直接 `git apply --check` 會在 `README.md`、`docs/iterations/README.md` 失敗，這是預期（D504 = A：第 75 輪先套用）。
- **不改表**：DDL 0 變更；`docs/dblayout.md` 0 變更（D503 = A）；不需 `setup-db`、`export`、回補、備份。

### 守則與做法

- SA 全程 0 個外部請求、0 次寫資料庫、沒有唯讀 SELECT（設計不需要；PM 的唯讀核對已足夠）；沒有跑 `collect`／`export`／`setup-db`／`history`／`catchup`／`backup`；沒有讀 `.env`；正式專案沒有 git 寫入操作，只新增本檔與 `03-design.diff`；沒有開瀏覽器、沒有用 8001／8002。
- 正式專案只做：讀檔、`git status`、`git log`、`git apply --check docs/iterations/75/03-design.diff`（**通過**，沒有實際套用）。
- 複本甲（scratchpad `sa76/w/`）：`git archive HEAD` 解開＋`rsync` 正式專案的 `site/data`（`.gitignore` 內，測試要用）→ `git init` 以 HEAD 為基準 → `git apply 75/03-design.diff` 後再 commit 一次當基準 → 套原型 `an76/proto76.diff` → 加文件 3 行、新測試 → `git diff` 產生本輪 diff。
- 複本乙（scratchpad `sa76/v/`）：重新 `git archive HEAD` → 依序 `git apply 75/03-design.diff`、`git apply 76/03-design.diff`（**都成功**）→ 與複本甲 `diff -rq`（排除 `.git`、`__pycache__`、`site/data`）**0 差異** → 補 `site/data` 後跑全部測試。
- 複本丙（scratchpad `sa76/v2/`）：模擬 R338（見五、PG 套用）。
- 複本測試都以 `DB_SERVER=127.0.0.1,9` 執行，不連資料庫（假世界、假 cursor、純函式）。

---

## 一、總覽

| 檔案 | numstat（+／−） | 內容 |
|---|---|---|
| `twstock/collectors/catchup.py` | +2／−2 | `:384` `items[].m`（只限 `reason[0] == "error"`）、`:386` `warnings` 改用 `health.err_line`，逐字同 PM 二之一 A 與原型 |
| `README.md` | +2 | 測試清單 1 行（`test_iter75` 之後，套用後 `:121`）、第 76 輪說明 1 行（`- 第 75 輪 ROE、負債比走勢延長到 12 季：` 之後，套用後 `:215`），逐字同 PM 二之一 B |
| `docs/iterations/README.md` | +1 | 第 76 輪一行（開頭逐字同 PM 二之一 C，寫到 SA；PG、QA 由主流程補） |
| `tests/test_iter62.py` | +1／−1 | `:239`（舊測試，逐字同 PM 二之六） |
| `tests/test_iter74.py` | +5／−5 | `:35`、`:41`、`:157`、`:212`、`:213`（舊測試，逐字同 PM 二之六） |
| `tests/test_iter76.py` | +295（新檔） | 6 個 test、反證 27 項 |

- 程式 +2／−2、舊測試 +6／−6，**與原型 `an76/proto76.diff` 逐字相同**（只差 git 輸出的檔案順序）。
- `health.py`（`9ad637c8`）、`tradingcal.py`（`3b0cc55b`）、`export.py`、`db.py`、`daily.py`、`fetch.py`、`__main__.py`、`site/`、`docs/dblayout.md`、其他舊測試 **0 變更**（複本甲 `git diff --stat` 只有上表 6 檔）。
- 改後 `catchup.py` sha1 前 8 碼 `d7983358`；把本輪 2 行換回後 `0f1ed1ef`（= HEAD）；把第 74 輪那行也換回後 `bc69f3b8`（= `test_iter74:35` 新值）——三個值都和 PM／分析師實算相同。
- diff 共 **400 行**。新測試 295 行，超過 PM 估計的 150～260（驗收 26 允許，上限 580 減舊測試 6 行）：多出的是休市表世界改前／改後比對（W4～W8）、期貨 `_guard` 終端機比對（見三-1）與反證 27 項。

---

## 二、逐項設計

### 2-1 `catchup.py:384、386`（F76-1；驗收 1～5）

```python
              "items": [{"k": i.key, "d": str(i.date), "s": i.status, "n": i.n, "m": health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]} for i in items if i.status != health.OK]}     # 第 76 輪 Q74-1
    if calendar_warning:
        detail["warnings"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors
```

- 不加 import；`err_line` 用預設 `width=120`；鍵、項目數、沒有警告時不寫 `warnings` 鍵都不變。
- `:383`（第 74 輪 errors 那行）、`:138` `_guard` 的 `⚠️` 行、`:376` `❌` 行、`:411` `export_error`、`:385` `if calendar_warning:` 逐字不變（R333）。
- `tradingcal.update_calendar` 照舊回傳完整警告、終端機照舊印完整警告；只有存進 `detail` 的那份經過 `err_line`。

### 2-2 寫入結果（實跑確認；假密碼 `hunter22`）

| # | 情形 | 存進 `detail`（改後） | 與改前重建比 |
|---|---|---|---|
| W1 | `BalWorld(D(11, 27))`、11/30 23:56，`etf.TPEx` 丟 `test_iter74.E1` | `etf.TPEx` 那項 `m` = `mopsov 連續失敗：連線 UID=***;PWD=***;` 補 `x` 到 120 字，等於同筆 `errors[ETF_K]` | 只有這一個 `m` 不同 |
| W2 | 同一世界其他 `items` | 固定字逐字不變 | 相同；回傳碼、`notices`、`exports` 相同 |
| W3 | `etf.TPEx` 丟 `ValueError("")` | `m == "str"`、`errors[ETF_K] == "ValueError"`（D500 = A、Q76-1） | — |
| W4 | `CalBroken`＋mock `parse_holidays` 丟 `RuntimeError("UID=sa;PWD=hunter22;" + "x"*150 + "\n第二行")` | `官方休市表更新失敗，沿用已存的官方表：UID=***;PWD=***;` 補 `x` 到 120 字 | 只有 `warnings` 不同 |
| W5 | `CalBroken`，休市表 HTTP 500 | `官方休市表更新失敗，沿用已存的官方表：www.twse.com.tw 附屬查詢失敗（不重試，收集繼續）：HTTP 500（可能被限流）` | 整份 `detail` 相同 |
| W6 | `parse_holidays` 丟 `ValueError("")` | `官方休市表更新失敗，沿用已存的官方表：` | 整份 `detail` 相同 |
| W7（PM 補） | `parse_holidays` 丟 `RuntimeError("y"*97 + "hunter22；結尾")` | 前綴 19 字＋`"y"*97`＋`***；`（120 字，第 117～119 字是 `***`） | 「先截再遮」會留下 `hunt` |
| W8 | `test_iter03.World` 正常 | 沒有 `warnings` 鍵 | 整份 `detail` 相同 |

- 終端機（R333）：W1、W4～W7 的完整 stdout 與改前重建逐字相同；W1 含 `  ⚠️  etf.TPEx 失敗：` + `str(E1)`（含密碼與第二行），W4 含 `  ⚠️  官方休市表更新失敗，沿用已存的官方表：UID=sa;PWD=hunter22;`。另跑一次期貨丟 E1，`_guard` 的 `  ⚠️  futures 失敗：` + `str(E1)` 照舊（見三-1）。
- Mac 通知：W1、W4～W7 與期貨那次的 `w.notices` 與改前重建相同。
- 冪等：W1、W4～W7 存的值 `v` 都滿足 `err_line(v) == v`。

### 2-3 `check` 讀取（`health.py` 不變；驗收 15、16）

- W4 的值做成一列餵 `load_state`→`check_report`（`test_iter58._hns` 名稱空間、`test_iter03._full_snapshot`、`CLOSED`、`FULL`，11/02 18:30）：「最後一次收集的警告」正好 1 行，逐字 `⚠️  最後一次收集的警告：` + W4 的值。
- 舊紀錄（R331）：手寫 `warnings = ["官方休市表更新失敗，沿用已存的官方表：UID=sa;PWD=hunter22;" + "x"*150 + "\n第二行"]` → `check_report` 文字中原樣出現（含換行），讀取端不處理；讀取端若改用 `err_line` 會被擋。

### 2-4 新測試 `tests/test_iter76.py`

| test | 內容 |
|---|---|
| `test_items` | `check_items(cat)`：W1、W2、W3＋期貨 `_guard` 終端機；改後與改前重建（`to_old(CAT)`：把本輪 2 行換回原文）同一世界比對 |
| `test_warn` | `check_warn(cat, tc)`：W4～W8；`_cal_run` 用 `cat` 的 `_run_locked`、`tc` 的 `update_calendar`（放進同一個名稱空間，`tradingcal` 的 print 反證才會生效） |
| `test_read` | `check_read(hea)`：2-3 兩項 |
| `test_source` | `check_source(cat, hea, tc, exp)`：`health.err_line(` 4 次、`第 76 輪` 2 次、`第 74 輪` 1 次、`"m": i.reason[1]}` 0 次、`[calendar_warning]` 0 次、條件式 1 次、兩行全文各 1 次；`to_old` 後 sha1 = `0f1ed1ef`（D506 = A）；`KEEP` 5 項各 1 次（第 74 輪那行、兩個 print、`export_error`、`if calendar_warning:`）；`health.py`、`tradingcal.py` sha1 寫死（驗收 5，D508）；三檔不含「第 76 輪」 |
| `test_docs_words` | `check_docs`：README 兩行逐字與位置、`docs/iterations/README.md` 新行開頭與位置（只比開頭，R338）；README `check` 行、第 69、74、75 輪那幾行不含「第 76 輪」；新字串與本測試全文對 `test_iter62.WORDS` 0 命中；另斷言第 75 輪那行尾端補字後仍通過 |
| `test_contrast` | 反證 27 項，每項替換前斷言錨字串只有 1 處；改壞後丟例外也算擋下 |

- 反證 27 項（全部實跑擋下，且逐項確認是被預期的檢查擋下，不是例外）：
  - `items`（5）：改回 `i.reason[1]`（＝只處理 `warnings`，W1 擋）、`err_line(…, 200)`（W1 長度）、`str(…)[:120]`（W1 遮罩）、改從 `errors` 取原例外（D500 = B 寫法，W3 擋）、`_guard` 的 print 也遮（期貨終端機擋）。
  - `warnings`（5）：改回 `[calendar_warning]`（＝只處理 `items`，W4 擋）、`err_line(…, 200)`（W4）、`err_line(calendar_warning[:120])`（先截再遮，W4 長度與 W7 擋）、`splitlines()[0][:120]`（W4 遮罩）、沒有警告也寫 `[]`（W8 擋）。
  - 不該動的（5）：`tradingcal.py` 的 print 改印 `err_line`（W4、W7「含密碼原文」擋；改前改後同時變，只比相同會漏）、全部項目都套 `err_line`（原始碼擋）、註解改字、順手改別行（改前重建雜湊擋）、讀取端 `check_report` 套 `err_line`（舊紀錄擋）。
  - 檔案與文件（12）：`health.py`／`tradingcal.py`／`export.py` 註明本輪、README 測試行缺漏、位置錯、說明行改字、說明行位置錯、README `check` 行被改、輪次行缺漏、開頭改字、位置錯、新文字出現詞表詞（動態取 `sorted(WORDS)[0]`）。
- 所有 `err_line` 與假世界都包在 `mock.patch.dict(health.DB_CONFIG, {"password": "hunter22"})` 內（驗收 28）。單獨執行約 6.5 秒。

### 2-5 舊測試（6 行，逐字同 PM 二之六，沒有偏離）

| 檔名:行號 | 改後 |
|---|---|
| `tests/test_iter62.py:239` | `"    if calendar_warning:\n        detail[\"warnings\"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors\n" + GAP_LINE):` |
| `tests/test_iter74.py:35` | `OLD_C = "bc69f3b8"`＋註解（第 76 輪起含 items、warnings 兩行） |
| `tests/test_iter74.py:41` | `KEEP = [` |
| `tests/test_iter74.py:157` | `cat.count("health.err_line(") != 4` |
| `tests/test_iter74.py:212` | `("items 的 m 改回原文", check_source, …條件式…, '"m": i.reason[1]}')` |
| `tests/test_iter74.py:213` | `("warnings 改回原文", check_source, "[health.err_line(calendar_warning)]", "[calendar_warning]")` |

- `test_iter74.py:42`、`:155` docstring 不改（D505 = A，Q76-2）。`test_iter74` 反證仍 26 項全部擋下。
- 除這 6 行外，沒有任何舊測試需要改：複本 76 檔 0 FAIL。

### 2-6 文件

- `README.md`：測試行、第 76 輪說明行逐字同 PM 二之一 B；`check` 那行、第 69、74、75 輪那幾行不改。
- `docs/iterations/README.md`：第 75 輪那行之後新增第 76 輪一行，寫分析師、PM、SA 摘要與 D508；PG、QA 完成後由主流程補。

---

## 三、與 PM 規格的差異

1. **期貨 `_guard` 終端機比對（補）**：二之十「`_guard` 的 print 改成 `err_line`」要由驗收 13 擋，但 W1 的 `etf.TPEx` 失敗是 `collectors/daily.py:1229` 印的，不經過 `catchup._guard`，只比 W1 擋不下。新測試多跑一次「期貨丟 E1」（同 `test_iter74` 的 `fut=` 注入），比對完整 stdout 與 `  ⚠️  futures 失敗：` + `str(E1)`，擋下。只加測試、規格不變。
2. **驗收 5 照 PM 寫死 `health.py`、`tradingcal.py` sha1**：和第 74 輪 D486 = B（不寫死，避免之後每輪改舊測試）做法不同，列 D508。
3. 其他驗收與二之十所列反證全部涵蓋。

---

## 四、驗證結果

| 項目 | 結果 |
|---|---|
| 正式專案 `git apply --check docs/iterations/75/03-design.diff` | 通過（沒有實際套用） |
| 正式專案 `git apply --check docs/iterations/76/03-design.diff` | 在 `README.md`、`docs/iterations/README.md` 失敗——預期（第 75 輪未套用） |
| 全新 HEAD 副本依序 `git apply` 75、76 | 都成功 |
| 複本乙與複本甲 `diff -rq` | 0 差異 |
| 複本乙 `test_iter01`～`test_iter76`（`DB_SERVER=127.0.0.1,9`） | **76 檔 0 FAIL**（約 2 分 30 秒） |
| `tests/test_iter76.py` 單獨執行 | 6 個 test 通過、反證 27 項全部擋下 |
| 舊測試改動 | 6 行（＋6／−6），逐字同 PM 二之六 |
| 用詞（本檔、diff 新增行，對 `test_iter62.WORDS` ∪ 守則禁用詞） | 0 命中（外部例外訊息原文不在範圍） |

---

## 五、PG 套用

照 PM 二之九 PG 表（第 75 輪 PG 全部完成後；R339）。本 diff 沒有 `site/` 改動、不需 `?v=`、不需 `export`。`git apply` 後 `git diff --stat`（相對第 75 輪套用後）應只有一、總覽的 6 檔。

**D507 = A 的手動插入**（只在 `git apply --check` 只因 `docs/iterations/README.md` 失敗時）：

1. `git apply --exclude=docs/iterations/README.md docs/iterations/76/03-design.diff`
2. 取出本 diff 中 `docs/iterations/README.md` 那個 hunk 唯一的 `+` 行（去掉開頭 `+`，開頭為 `- 第 76 輪（2026-12-10 使用者選 Q74-1`），插在 `docs/iterations/README.md` 中開頭為 `- 第 75 輪（` 那行的**下一行**；先確認開頭為 `- 第 75 輪（` 的行正好 1 行、且還沒有開頭 `- 第 76 輪（` 的行。
3. 記在 `04-dev.md`。

- 複本丙實測：HEAD＋75 後把第 75 輪那行尾端補「PG …；QA …」模擬主流程補字 → 完整 diff `--check` 只在 `docs/iterations/README.md` 失敗 → 照上面 1～2 步（以 Python 依開頭找行後插入）→ `test_iter74`、`test_iter75`、`test_iter76` 通過。

## 六、需要使用者決定的事項（D508 起；目前最大 D507）

| 編號 | 問題 | 選項 | 傾向 |
|---|---|---|---|
| **D508** | `test_iter76` 要不要寫死 `health.py`、`tradingcal.py` 的 sha1（PM 驗收 5） | **A** 照 PM 寫死（本 diff 已照 A 實作）；之後動到 `health.py` 或 `tradingcal.py` 的那一輪要改 `test_iter76` 1 行（`HEA_C`、`TC_C`）；**B** 同第 74 輪 D486 = B，不寫死，只靠行為（舊紀錄讀出、終端機含原文）與「不含第 76 輪」，逐位元組由 SA／PG／QA 以 git 核對；`test_iter76` 少 2 行 | **A 傾向**：PM 規格明訂、本輪只有這兩檔要鎖；`health.py` 讀取端與 `tradingcal.py` 的 print 都已有行為反證，寫死雜湊的代價是之後動這兩檔時多改 1 行舊測試，要避免這個負擔就選 B |

## 使用者決定（2026-12-11，使用者授權各階段照預設決定）
- D508＝A：照 PM 驗收 5，`test_iter76` 寫死 `health.py`、`tradingcal.py` 的 sha1。
