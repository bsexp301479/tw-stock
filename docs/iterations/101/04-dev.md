# 第 101 輪 PG 紀錄

（主流程照 03-design.md 上線步驟執行；0 次外部請求、0 筆資料庫寫入；匯出 1 次。）

## 套用
- 開始前 `pgrep -fl twstock` 只有使用者的 serve（10721），沒有收集在跑。
- `git apply --check` → `git apply docs/iterations/101/03-design.diff`（21 檔）→ `git apply -R --check` 通過。
- 版號：`app.js` sha1 前 8 碼 98c47bc0、`stock.js` af7f1715，和 `index.html` 的 `?v=` 一致。
- 舊測試 +16 −16，和 D798 一致。
- 套用後、匯出前：98 個 `tests/test_iter*.py` 0 FAIL。

## 匯出
- `python3 -u -m twstock export`：32.2 秒；資料日 2026-12-21（使用者前次匯出已是同一資料日）。
- 訊息：「📌 ETF 個股 375 檔，6.0 MB（etfp/，原始價）；清掉不在名單的舊檔 1 檔：00986B」，沒有 ⚠️ 清檔警告。
- `site/data` 匯出前後逐檔 sha1：只少 `etfp/00986B.json`（376 → 375 檔），其餘內容變動 1 檔（`latest.json`，匯出時間）。`gone` 14 檔不變。

## 匯出後
- 98 個測試檔 0 FAIL（`test_iter101.check_data` 嚴格模式）。
- `python3 -u -m twstock check`：無異常。

## 偏離設計
- 無。
