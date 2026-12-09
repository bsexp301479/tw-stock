# 第 74 輪｜PG：套用 `03-design.diff`（收集錯誤訊息遮罩補齊 Q69-1）

- 日期：2026-12-10（四）03:10～03:15，台北時間。
- 輸入：`74/01-analyst.md`、`74/02-pm.md`、`74/03-design.md`、`74/03-design.diff`（相對 HEAD `a1eeaaf`；D481～D485 = A、D486 = B）。
- 守則：0 個外部請求、0 次寫資料庫（只有 2 次唯讀 SELECT `MAX(run_id)`）；沒有跑 `collect`／`export`／`history`／`catchup`／`setup-db`／`backup`；沒有讀 `.env`；沒有 git commit／push／stash／checkout／reset，只用 `git apply`；沒有開瀏覽器、沒有用 8001／8002；port 8000 的 `serve`（PID 4743）沒有動。
- 暫存輸出：scratchpad `pg74/`（`check_before.txt`、`check_after.txt`、`rc_*.txt`、`runid_*.txt`）。

## 一、套用前

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 `4743 … -m twstock serve`（127.0.0.1:8000）；沒有 `collect`／`history`／`catchup`／`export` |
| `git status --short` | 只有 `?? docs/iterations/74/`；HEAD `a1eeaaf` |
| 唯讀 SELECT `MAX(run_id) FROM collect_runs` | **45** |
| `python3 -u -m twstock check > check_before.txt` | 回傳碼 **0**、50 行；第 1 行「…（現在 2026-12-10 03:11，台灣時間）」、最後一次收集 2026-12-09 21:53 |

## 二、套用

- 套用前再跑一次 `pgrep -fl twstock`：仍只有 serve。
- `git apply --check docs/iterations/74/03-design.diff` 通過 → `git apply` 成功。
- `git diff --numstat`（追蹤中的檔案）：

| + | − | 檔案 |
|---|---|---|
| 2 | 0 | `README.md` |
| 1 | 0 | `docs/iterations/README.md` |
| 1 | 1 | `twstock/collectors/catchup.py` |

- 新檔：`tests/test_iter74.py` 247 行（未追蹤）。合計與 `03-design.md` 一、總覽的 4 檔一致。
- `catchup.py:383` 改後逐字同設計 2-1（`health.err_line(v)`，行尾 `# 第 74 輪 Q69-1：同 export_error`）。
- `git diff --stat -- twstock/health.py twstock/export.py site/ docs/dblayout.md tests/test_iter01～73`：**空**（逐位元組不變，D486 = B 由 PG 以 git 核對的部分）。
- 沒有 `site/` 改動，不需 `?v=`、不需 export；不影響 12/11 匯出核對。

## 三、套用後 `check` 比對（驗收 30）

| 項目 | 套用前 | 套用後 |
|---|---|---|
| `MAX(run_id)` | 45 | 45（相同，中間沒有新收集，R314 不成立） |
| 回傳碼 | 0 | 0 |
| 行數 | 50 | 50 |

- `diff check_before.txt check_after.txt`：**0 差異**（兩次都在 03:11，連第 1 行時刻也相同）。
- 另以「去掉第 1 行」比對（`tail -n +2`）＝相同；第 1 行把「現在 HH:MM」換成佔位字後也相同。
- 驗收 30 通過；驗收 31（10/30 起每一天唯讀重算）照 PM 規劃由 QA 執行。

## 四、全部測試

- `for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`
- **74 檔、0 FAIL**（03:11:52～03:14:07，約 2 分 15 秒）。
- 舊測試改動 0 行。

## 五、偏離與待決

- 沒有偏離設計；沒有設計以外的修改（`docs/iterations/README.md` 只經 diff 套用）。
- 本輪 PG 沒有新增 D（下一個仍為 D487）。

## 六、套用後狀態

- `git status --short`：` M README.md`、` M docs/iterations/README.md`、` M twstock/collectors/catchup.py`、`?? docs/iterations/74/`、`?? tests/test_iter74.py`。
- port：8000 仍是使用者的 serve；8001／8002 未使用。
