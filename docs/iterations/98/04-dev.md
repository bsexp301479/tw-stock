# 第 98 輪 PG 紀錄

（主流程照 03-design.md 上線步驟執行；本輪只改網站文字與測試，不匯出、不寫資料庫、0 次外部請求。）

## 套用
- `git apply --check` → `git apply docs/iterations/98/03-design.diff`（31 檔）→ `git apply -R --check` 通過（可完整退回）。
- 版號核對：`stock.js` sha1 前 8 碼 3887b07a、`help.js` 50d5e2e6，和 `index.html` 的 `?v=` 一致；`app.js` 26f05be8 不變。
- 改動行數：`site/` 5 行（`stock.js` 1、`help.js` 2、`index.html` 2）；舊測試 +33 −32（和 D771 同意的 33 行一致）；新檔 `tests/test_iter98.py`。

## 測試
- 96 個 `tests/test_iter*.py` 全部通過（`DB_SERVER=127.0.0.1,9`），0 FAIL。

## 偏離設計
- 無。
