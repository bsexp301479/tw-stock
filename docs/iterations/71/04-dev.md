# 第 71 輪｜PG：套用 03-design.diff 與驗證

- 日期：2026-12-09（三），台北時間；HEAD = 9e30b0d。
- 輸入：`71/01-analyst.md`、`71/02-pm.md`、`71/03-design.md`、`71/03-design.diff`。
- 守則：沒有 git 寫入操作（只有 `git apply`）；沒有連資料庫、沒有外部請求（`twstock` 層 0）；沒有跑 `export`／`collect`／`history`／`catchup`／`backup`；沒有讀 `.env`；8000 沒碰。

## 一、套用

1. `pgrep -fl twstock`：只有使用者的 `python -m twstock serve`（pid 4743，8000），沒有 collect／history／catchup／export。
2. `git apply --check docs/iterations/71/03-design.diff` 通過 → `git apply` 成功。
3. 沒有設計以外的修改。

### `git diff --numstat`（同設計第一節）

| ＋ | − | 檔案 |
|---|---|---|
| 2 | 0 | `README.md` |
| 1 | 0 | `docs/iterations/README.md` |
| 1 | 0 | `site/app.js` |
| 1 | 1 | `site/index.html` |
| 1 | 1 | `tests/test_iter57.py` |
| 1 | 1 | `tests/test_iter61.py` |
| 1 | 1 | `tests/test_iter63.py` |
| 1 | 1 | `tests/test_iter65.py` |
| 215 | 0 | `tests/test_iter71.py`（新檔，未追蹤） |

`git status --short`：上列 8 個 `M`，`?? docs/iterations/71/`、`?? tests/test_iter71.py`。

## 二、檢查

| 項目 | 結果 |
|---|---|
| `site/app.js` sha1 前 8 碼 | `4b48b91e` |
| `index.html` `app.js?v=` | `4b48b91e`（相符） |
| `node --check site/app.js` | 通過 |
| 全部測試 `for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f …` | **71 檔 0 FAIL** |
| `test_iter71` 單獨 | 4 個 test OK；反證 23 項都被擋下；資料：`latest.date = 2026-12-08；ixr.d = 2026-12-08；2330 估值 有；資產負債 bs 有` |

## 三、瀏覽器實測（8001，`site/`，`python3 -m http.server 8001 --bind 127.0.0.1`，`?r=71`）

「連結集合」= `#view a[href^="#/help/"]` 的代號（DOM 順序）。

| 驗收 | 結果 |
|---|---|
| 28 `#/compare/2330,0050/w` | `{ixr}`；在 `div.muted.small`、是最後一個子元素、不在 `<details>` 內、該行 1 個 |
| 29 `#/stock/2330/fund` | `{ld, pos, band, rev, eps, roe, fill}` 7 個；`pos` 在 `div.muted.small.val-note`、`roe` 在 `div.muted.small`，都是最後一個子元素、不在 `<details>` 內；每行 ≤ 1 個 |
| 30 | 展開全部 `<details>` 再收合：集合不變；點比較頁 `ixr` 連結 → `#/help/ixr`，`#help-ixr` = `help-t on`；`#/help/pos`、`#/help/roe` 也是 `help-t on` |
| 31 `#/stock/2881/fund` | 有 `roe`（集合同 2330，7 個） |
| 32 | `#/stock/0050/k` `{tr, ixr, fill}`、`#/stock/2330/k` `{adj, ixr, mn}`、`#/stock/2330/chip` `{inst, fh, big, margin, sbl, dtr, aetf}`、`#/today/ov` `{dtr, bias, quad, alert, mn}`，同第 70 輪 |
| 33 | 比較頁 → fund → k → 上一頁 → 上一頁：集合依序 `{ixr}`、7 個、`{adj,ixr,mn}`、7 個、`{ixr}`；每行最多 1 個，不累加 |
| 34 | `#/help`、`#/help/ixr`、`#/help/pos`、`#/help/roe`：0 個「名詞說明 →」 |
| 35 | 下表 6 組全部 `scrollWidth` = 視窗寬；新連結都只有 1 個 client rect（不斷行）；「說明 ▾」點擊可開啟；主控台 0 錯誤 |
| 36 | `#/stock/2330/fund` `helpMore()`：0 ms（計時器解析度以下） |

| 寬 × 色 | 比較頁 sw | fund sw | 新連結顏色 | `<details>` 可開 |
|---|---|---|---|---|
| 1024 淺 | 1024 | 1024 | `rgb(95, 95, 95)` | 是 |
| 1024 深 | 1024 | 1024 | `rgb(167, 167, 167)` | 是 |
| 375 深 | 375 | 375 | `rgb(167, 167, 167)` | 是 |
| 375 淺 | 375 | 375 | `rgb(95, 95, 95)` | 是 |
| 320 淺 | 320 | 320 | `rgb(95, 95, 95)` | 是 |
| 320 深 | 320 | 320 | `rgb(167, 167, 167)` | 是 |

結束：8001 來源 `localStorage.clear()` → `[]`；視窗重設 desktop＋light；分頁關閉；`pkill` 後 `lsof` 8001、8002 無輸出；8000 仍是使用者的 serve（沒碰）。

## 四、偏離與待決

- 沒有偏離設計；沒有設計以外的修改。
- 本輪 PG 沒有新增需要使用者決定的事項。下一個可用 D 編號：**D466**。
- 上線後（驗收 39，⏳）：使用者 8000 重新整理看到 3 個新連結；不需要 `export`。
