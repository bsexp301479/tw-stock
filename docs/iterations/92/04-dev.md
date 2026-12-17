# 第 92 輪｜PG：F92-1 選股連續有現金股利、F92-2 上櫃首日參考價遇休市

- 執行：主流程直接照 `03-design.md` PG 步驟做（範圍小、0 寫入），2026-12-18。
- 守則：0 次外部請求、0 筆資料庫寫入（匯出只有 SELECT），沒有 backup（設計判定不需要）；PID 10721 serve 沒動；沒有用 8001／8002。

| 步驟 | 結果 |
|---|---|
| ① `pgrep -fl twstock` | 只有 10721 serve |
| ② `git apply docs/iterations/92/03-design.diff` | 成功；`site/app.js` sha1 前 8 碼 `e7e7159f`＝`index.html` `app.js?v=e7e7159f`；`git apply -R --check` OK |
| ③ 全部測試 | 90 檔 0 FAIL |
| ④ 保留匯出前 `site/data` 複本 | scratchpad `pg92pre/` |
| ⑤ 正式 `python3 -u -m twstock export` | 33.7 秒；📌「承銷價：上市 30 檔、上櫃首日參考價 38 檔」（36→38） |
| ⑥ 與匯出前逐檔比對 | 只有 4 檔不同：`latest.json`（exported_at）、`screen.json`（新鍵 `dvs`）、`stocks/6898.json`、`stocks/6938.json`（新增 `co.ip`）；與設計預期相同 |
| ⑦ 6898／6938 `co.ip` | `{"p":60.0,"d":"2026-12-17","c":65.9}`、`{"p":68.0,"d":"2026-12-17","c":107.5}` |
| ⑧ 匯出後全部測試 | 90 檔 0 FAIL |
| ⑨ `check` | 結果：無異常 |

- 畫面：沿用 SA 在副本的實看（桌機深色、手機 375），本步驟未另開伺服器；由 QA 實看。
- 偏離設計：無。新待決：無。
