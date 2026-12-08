# 第 69 輪｜Programmer：套用與驗證紀錄（check 小補充：匯出失敗訊息、公司基本資料寫入結果）

- 撰寫日期：2026-12-08（二）夜間，台北時間。
- 輸入：`69/01-analyst.md`、`69/02-pm.md`（驗收 60 條，H 組 56、57）、`69/03-design.md`（第十節 PG 上線步驟）、`69/03-design.diff`。
- 本輪 PG 只做 `git apply`，沒有手改任何程式、測試或文件（本檔除外）；沒有 `export`、`backup`、`collect`、`history`、`catchup`、`setup-db`；沒有寫資料庫（只有 `check` 與 1 次唯讀 SELECT）；`twstock` 層外部請求 0；沒有讀 `.env`；沒有 git commit／push。
- 暫存檔都在 scratchpad `pg69/`（`before.txt`／`before.rc`、`after.txt`／`after.rc`、`ro.py`）。

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock`（套用前） | 只有 PID 4743 `python -m twstock serve`（8000，使用者的）；沒有 collect／history／catchup／export，繼續（驗收 56） |
| 套用前狀態 | HEAD = `34cf35c`；`git status` 只有 `docs/iterations/69/` 未追蹤 |
| 套用前 `python3 -u -m twstock check` | 回傳 0，50 行，結果行「結果：無異常」 |
| `git apply --check docs/iterations/69/03-design.diff` | 通過 |
| `git apply docs/iterations/69/03-design.diff` | 通過（回傳 0） |
| `git diff --numstat` | `twstock/health.py` 34／4、`twstock/collectors/catchup.py` 5／1、`twstock/collectors/profile.py` 4／0、`tests/test_iter24.py` 1／1、`README.md` 2／0、`docs/iterations/README.md` 1／0、`docs/dblayout.md` 1／1；新檔 `tests/test_iter69.py` 449 行。和設計第一節 numstat 完全相同 |
| `export.py`、`site/`、`industry.py`、`db.py`、`fetch.py`、`__main__.py`、其他舊測試 | 0 變更 |

## 二、驗證

### 1. 測試

- 全部測試（`DB_SERVER=127.0.0.1,9`，`for f in tests/test_iter*.py …`）：**69 檔 0 FAIL**。
- `test_iter69`：8 個 test（`test_err_line`、`test_export`、`test_profile_result`、`test_state`、`test_check`、`test_qa62`、`test_docs_words`、`test_contrast`）都 ✅；反證擋下 37 項。
- 舊測試 `git diff -U0 -- tests/test_iter24.py`：只有 `:425` 1 行，`UPDATE collect_runs` → `UPDATE collect_runs SET outcome`（D444 = A）。

### 2. `check` 套用前後比對（驗收 57、H 組）

| 項目 | 套用前 | 套用後 |
|---|---|---|
| 回傳碼 | 0 | 0（相同） |
| 行數 | 50 | 50 |
| `diff` | — | **只有第 1 行不同**：`（現在 2026-12-08 22:55，台灣時間）` → `（現在 2026-12-08 22:57，台灣時間）` |
| 第 2～50 行 | — | 逐字相同（`diff <(tail -n +2 …)` 0 行） |

- 兩次之間 `pgrep` 仍只有 `serve`，沒有新收集。
- 唯讀 SELECT（scratchpad `pg69/ro.py`，專案 `db.connect()`）：`collect_runs` 43 筆、最新 run 44（12/08 22:14:03，ok，30.8 秒，同 PM／SA 核對）；`detail` 含 `export_error` 或 `"profile"`：**0 筆**。

### 3. 匯入

- `python3 -c "import twstock.health, twstock.collectors.catchup, twstock.collectors.profile"`：通過，沒有循環 import。

### 4. `docs/dblayout.md`

- `git diff docs/dblayout.md`：只有 `collect_runs` 欄位表第 9 列（`detail`）說明 1 格，`JSON：written / items / errors / undated` → `JSON：written / items / errors / undated（含 profile）/ warnings / gap / export_error`；同一節其他列、總覽、外鍵、索引不動。

### 5. 禁用詞

- `git diff` 新增行＋`tests/test_iter69.py` 全文（排除 `WORDS =` 定義行與守則例外詞），grep 守則禁用詞：**0 命中**。
- 單字詞表（`test_iter61.WORDS` 再加守則詞）：由 `test_iter69.check_words` 掃描 20 段，0 命中（測試通過）。
- 本檔另以同一 grep 檢查：0 命中。

## 三、偏差

1. **`check` 第 1 行「現在 HH:MM」不同**：這一行印的是執行時刻，套用前後分兩次執行，必然不同（22:55 → 22:57）。除此之外輸出逐字相同、回傳碼相同。驗收 57 寫「`diff` 0 行」，嚴格看這 1 行不符；PG 判斷屬於執行時刻、與本輪程式無關，列為 D447 由 QA／主流程確認。
2. 其他：沒有。diff 套用乾淨，沒有規格外的舊測試失敗，沒有改程式。

## 四、需要使用者決定的事項（D447 起）

- **D447**：驗收 57「套用前後 `check` 逐字相同」是否以「第 1 行執行時刻除外」為準。A：是（第 1 行只差執行時刻，其餘 49 行與回傳碼相同即算通過）；B：要求兩次在同一分鐘內重跑到 `diff` 0 行。**PG 傾向 A**。
- 下一個可用編號：D448。

## 使用者決定（2026-12-08）
- D447＝A：驗收 57 的 `check` 前後比對不計第 1 行執行時刻；其餘 49 行與回傳碼相同即通過。
