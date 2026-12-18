# 第 94 輪｜PG：主動 ETF 淨值卡、名詞 2 條、月營收小數位

- 執行：主流程照 `03-design.md` PG 步驟做（只改網站，0 請求、0 寫入、不匯出、不 backup），2026-12-19。

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 10721 serve |
| `git apply docs/iterations/94/03-design.diff` | 成功；`git apply -R --check` OK |
| 版號 | `stock.js` sha1 前 8 碼 `cf845cdb`、`help.js` `7a385fa2`，與 `index.html` `?v=` 相同 |
| 全部測試 | 92 檔 0 FAIL |

- 畫面：沿用 SA 在副本的實看紀錄（00981A、00411A、0050、4565、名詞頁；桌機、手機 375、深色），由 QA 實看。偏離設計：無。
