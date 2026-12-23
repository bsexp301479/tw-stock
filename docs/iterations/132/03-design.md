# 第 132 輪 SA：設計

- 基準：scratchpad `r132_orig`（HEAD f280548）。規格與驗收見 02-pm.md。
- 版號（以基準套用後）：`app.js` 2cf949be → 9781d1ee，其他檔不變。

## 一、程式改動

| 檔案 | ＋／− | 內容 |
|---|---|---|
| `twstock/export.py` | 22／0 | `hold_split` 與三處接線（股票、ETF、`latest.json`） |
| `site/app.js` | 23／7 | `holdSp` 與四處接線（持股列、合計檔數、持股表說明、今日與頁首） |
| `site/index.html` | 1／1 | 版號 |
| `README.md` | 2／0 | 測試清單一行、功能說明一行 |
| `tests/test_iter132.py` | 169／0 | 新增，20 項反證 |

程式共 45 行，和分析師估的相同。

1. `hold_split(d_, h, l, sp, official, w0)`：沿用第 125 輪的 `stock_splits`、`etf_splits`，再加大比例配股；沒有變更回傳 None。
2. `latest.json` 的 `sp` = `{代號: [界線, [日期, 倍數, 種類], …]}`，種類 0 官方、1 推測、2 配股。放在最後，沒有就不輸出。
3. `holdSp(L, c, h, e)`：回傳提醒文字或空字串。`holdSp.b` 記這次瀏覽先看到的數字，只改好一格時用它計算。
4. `holdCap` 重畫時提醒跟著更新，所以編輯流程（`holdEdit`、`holdMob`）沒有改。沒有動 `renderEtf`、`setupSearch`、`stock.js`、`tools.js`、`app.css`。

資料表沒有改，`docs/dblayout.md` 不用動。

## 二、舊測試改動（6 檔 7 行，待主流程同意）

**改內容：2 行**

| 行 | 改前 → 改後 | 原因 |
|---|---|---|
| `42:29` | 函式清單加 `"holdSp"` | `holdCalc` 會呼叫它 |
| `42:303` | `{"hold", "fee", "watch"}` → `{"hold", "holdOk", "fee", "watch"}` | 持股段多一個瀏覽器儲存鍵（只有代號與變更日） |

**只改版號：5 行**：`57:139`、`61:279`、`63:239`、`65:247`、`91:301`

## 三、偏離分析師文件的地方

- 界線是原始最高價除以倍數再留 5%，不是還原 52 週高（D1191）。
- 多做大比例配股的倍數與合併（D1188、D1189）；減資不做（D1190）。
- 提醒放在表格上方，不放在該列（D1192）。
- 多存 `tw.holdOk`：沒有它，「改好就消失」對換算後仍高於界線的人不成立。

## 四、測試

| 項目 | 結果 |
|---|---|
| 副本，舊的 `site/data` | 127 檔 0 FAIL |
| 副本，重新匯出的 `site/data` | 127 檔 0 FAIL；`test_iter132` 核對 15 檔 |
| 畫面（headless Chromium，4 種寬度 × 淺色與深色） | 問題 0；除了固定的 cdn 圖表程式庫，沒有其他外部請求 |

匯出（輸出到 scratchpad 暫存資料夾，專案的 `site/data` 沒有動；資料庫只有 SELECT）：2,403 檔名單相同，只有 `latest.json` 不同，多 545 位元組。耗時改前 56.4 秒、改後 56.3 秒（同時跑）；單獨跑 32.7 秒。

## 五、上線步驟（主流程）

1. 確認沒有 collect、history、catchup、export 在跑（`pgrep -fl twstock`；`serve` 不要動）。
2. `rsync -a site/data/ <scratchpad>/pre132/`。
3. 專案還在 f280548 時可直接 `git apply docs/iterations/132/03-design.diff`。若第 133 輪先套用，`README.md`、`site/index.html` 與版號檔會衝突，在專案根目錄執行：

   ```sh
   OLD=$(shasum site/app.js | cut -c1-8)
   git apply --exclude=README.md --exclude=site/index.html $(for n in 57 61 63 65 91; do echo --exclude=tests/test_iter$n.py; done) docs/iterations/132/03-design.diff
   NEW=$(shasum site/app.js | cut -c1-8)
   grep -l "$OLD" site/index.html tests/test_iter*.py | xargs sed -i '' "s/$OLD/$NEW/g"
   ```

   README 的兩行手動加（內容在 diff 裡）。
4. 全部測試 0 FAIL。`test_iter132` 會印「還沒有重新匯出的資料」，是正常的。
5. `python3 -u -m twstock export`，再比對 `pre132`：中間沒有再收集過時，只有 `latest.json` 不同，多 `sp`（15 檔）。
6. 再跑 `tests/test_iter132.py`，應印「核對 15 檔」。

新網站讀舊資料、舊網站讀新資料都正常，只是沒有提醒。

## 六、沒驗到的

- 近一年變更兩次以上：目前沒有，只用造的資料。
- 上櫃與 ETF 的倍數是推測，沒有官方公告可核對。
- 兩個分頁同時編輯同一檔受影響的持股。
- 第 133 輪套用後的合併結果（那輪還在設計）。
- 只用 headless Chromium，沒有實機、Safari、Firefox。
