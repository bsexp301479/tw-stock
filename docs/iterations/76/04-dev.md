# 第 76 輪｜PG：套用（收集紀錄 `items[].m`、`warnings` 也改用 `err_line`）

- 日期：2026-12-13（日）18:40～18:43，台北時間。HEAD `0341978`（第 75 輪已 commit）。
- 輸入：`76/02-pm.md`（二之四驗收、二之九 PG 表）、`76/03-design.md`、`76/03-design.diff`；D498～D508 全部 A。
- 守則：連資料庫只有 `check` 2 次（唯讀）與 `MAX(run_id)` 唯讀 SELECT 2 次；外部請求 0 次。沒有跑 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`，沒有讀 `.env`，沒有 git commit／push／stash／checkout／reset，沒有開瀏覽器；8000（PID 4743）沒有動。沒有指令被權限拒絕。
- 留存檔：scratchpad `pg76/`（`before_check.txt`、`after_check.txt`、`run_before.txt`、`run_after.txt`、`ro.py`）。

## 一、套用前

| 項目 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 4743 `twstock serve`；套用後再查一次相同 |
| 第 75 輪已完成（驗收 30） | `tests/test_iter75.py`、README 第 75 輪測試行、`75/04-dev.md`、`75/05-qa.md` 都在；工作目錄只有 `docs/iterations/76/` 未追蹤 |
| 改前 sha1 前 8 碼 | `catchup.py` `0f1ed1ef`、`health.py` `9ad637c8`、`tradingcal.py` `3b0cc55b`，同設計 |
| `collect_runs` | `MAX(run_id)` 47，共 46 列，最後完成 2026-12-13 18:14:50 |
| `check` | 回傳碼 0、51 行 |

## 二、套用（D507 = A）

1. 完整 `git apply --check`：只有 `docs/iterations/README.md` 失敗（第 75 輪那行已補 PG、QA 摘要），是預期的情形。
2. `git apply --check --exclude=docs/iterations/README.md` 通過 → `git apply --exclude=docs/iterations/README.md docs/iterations/76/03-design.diff` 成功。
3. **手動插入 1 行**：由設計 diff 的該 hunk 取出唯一的 `+` 行（去掉開頭 `+`，703 字，沒有改字），插在 `docs/iterations/README.md` 開頭 `- 第 75 輪（` 那行的下一行（插入後是第 68 行）。插入前確認第 75 輪那行正好 1 行、沒有第 76 輪的行。

`git diff --numstat`（套用後）：

| 檔案 | ＋ | − |
|---|---|---|
| `twstock/collectors/catchup.py` | 2 | 2 |
| `README.md` | 2 | 0 |
| `docs/iterations/README.md` | 1 | 0 |
| `tests/test_iter62.py` | 1 | 1 |
| `tests/test_iter74.py` | 5 | 5 |
| `tests/test_iter76.py`（新檔） | 295 | 0 |

- 6 檔的增刪行和設計 diff 以程式逐檔比對，完全相同；舊測試正好 6 行（`test_iter62` 1、`test_iter74` 5）。
- 套用後 `catchup.py` `d7983358`，等於設計；`health.py`、`tradingcal.py` 不變；`export.py`、`site/`、`docs/dblayout.md` 0 變更。

## 三、套用後

| 項目 | 結果 |
|---|---|
| `MAX(run_id)` | 仍 47、46 列，期間沒有新的收集 |
| `check` | 回傳碼 0；和套用前 `diff` 0 差異（兩次在同一分鐘 18:40，第 1 行時刻也相同） |
| 全部測試（`DB_SERVER=127.0.0.1,9`） | **76 檔 0 FAIL**（18:40:29～18:42:56） |
| `tests/test_iter76.py` | 6 個 test 通過，反證全部擋下 |

## 四、偏離與待決

- 除上述 D507 的手動插入外，沒有設計以外的修改；沒有新 D（下一個可用 D510）。
- 不需 `export`、不需 `?v=`。
- ⏳ 驗收 36～40：下一次使用者手動收集後，由 QA 列入待確認。

## 套用後狀態

- 未 commit；追蹤中的檔案 5 個有改動，另有未追蹤的 `tests/test_iter76.py`、`docs/iterations/76/`。
