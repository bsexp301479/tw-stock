# 第 85 輪｜SA：自選與持股不悄悄少掉股票、手機先看到損益（F82-4、F82-7）

- 依據：`85/02-pm.md`（D574～D580 使用者決定全部 A；第七節舊測試 20 行、15 檔已同意）。底稿 HEAD `9fc7ee1`，資料日 2026-12-15。
- SA 0 個外部請求、不連資料庫、不匯出；只在 scratchpad 副本改檔與測試，專案內只新增本檔與 `03-design.diff`。

## 一、設計重點

- 「沒有最新行情」只看 `latest.json`：代號不在 `stocks`、也不在 `etfs.rows`（R412）。不讀個股檔、不新增 localStorage 鍵、不發請求。
- 自選頁：`renderWatch` 多算 `gone`，表格、欄位組、分享、即將除權息、近期事件都照舊只用認得的代號；`gone` 交給新函式 `watchGone` 另畫一張卡，放在 ETF 表之後、`watchNx` 之前。「移除」沿用 `data-unwatch`（`onRowClick`），所以復原與持股跟著刪除（第 42 輪 R40）都不用新程式。
- 只剩沒有最新行情的代號：`stk` 為假（不出現「還沒有自選股」），標題固定「自選」，沒有欄位組、編輯、分享。
- 持股：`holdCalc` 回傳多一個 `x`（有填持股但沒有最新行情的檔數）；`holdAll` 改成只要有合計就輸出（一種或兩種），尾端加「今日損益不含…」與「另有 x 檔…」；`holdCap` 把 `holdAll` 放在最前面（`.h-all`，inline `color:var(--text);font-size:14px`，app.css 不改），說明改用既有 `noteHTML(s0, …)` 收合（短句用變數，第 13 輪等字面計數不變）；兩句提醒照舊在外面。`holdTable` 刪掉表格下方那行；`holdEdit` 重畫說明前記下 `details.open`，重畫後還原。
- 今日小卡：`g = App.watch.size - W.length`，g > 0 時最後一行接一句；自選只剩沒有最新行情時照舊回傳空字串（D577）。
- 搜尋：`draw` 先取 `t`（去空白）與 `u`（轉大寫），找不到時加說明，`t` 符合 `/^[0-9A-Z]{4,6}$/i` 才加連結；連結走既有清單點擊（`go`）。
- 個股頁：`gone = !s && P.d[last] < App.latest.date`（`s` 已含 ETF 列，所以 ETF 頁永遠不是 gone；下市 ETF 沒有檔，照舊「找不到 … 的資料」）。`gone` 時不算漲跌，頁首與小字照三之 11、12；`renderSignals` 多一個參數 `gone`（= 最後成交日 `YYYY-MM-DD`），說明開頭加三之 13。
- 新程式沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`（R420）。

### 和 PM 原型的差異（皆不改使用者看到的文字）

1. 搜尋 `draw` 先取 `const t = input.value.trim(), u = t.toUpperCase();`，原型重複呼叫 4 次 `input.value.trim()`（＋1 行，可讀性較好）。
2. `watchGone` 的代號經 `esc()`：代號來自 localStorage、本來就不在清單內，格式沒有經過檢查；`data-unwatch` 由瀏覽器還原，移除仍正確。
3. `watchGone` 卡片加 `style="margin-top:12px"`：原型沒有間距，和上一張卡黏在一起（`.w-ev`、`.w-nx` 在 app.css 有 12px，本輪不改 app.css）。
4. `const stk` 行尾註解對齊（原型多了空白）；因此 `test_iter64:29` 的 `renderWatch` 雜湊和原型不同。
5. README 依各輪慣例加 1 行測試指令＋1 段「第 85 輪自選與持股」（在「第 84 輪網站小項」之後），不改第 42 輪持股段原文。

## 二、和規格逐條對照（第三節 13 項、第四節規則）

| 項目 | 對應 | 驗證 |
|---|---|---|
| 三之 1～3 卡片、列、說明 | `watchGone` | test_iter85 `check_watch`；8001 實看 |
| 三之 4 移除、復原 | 既有 `onRowClick` | `check_watch`（node 實跑 onRowClick）；8001 點「移除」「復原」，`tw.hold` 的 2867 一直在 |
| 三之 5、6 合計行 | `holdAll`、`holdCap`、`holdCalc.x` | `check_hold`、`check_watch`；test_iter42:88、344 |
| 三之 7、8 說明收合、提醒不收 | `holdCap` + `noteHTML` | `check_hold` 逐字；test_iter42:509 |
| 三之 9 今日小卡 | `watchToday` | `check_hold`（g=0 沒有這句、只剩 gone 回傳空字串） |
| 三之 10 搜尋 | `setupSearch.draw` | `check_search`（2867、前後空白、小寫轉大寫、名稱、9999、2 碼） |
| 三之 11～13 個股頁 | `renderStock`、`renderSignals` | `check_head`、`check_sig`、`test_data`（stocks/ 全部 2,002 檔依規則重算） |
| R413 分享只帶認得的 | `shareWatch` 不改 | `check_src` |
| R416 表格下方那行刪除、底部合計列保留 | `holdTable` | `check_src`、test_iter42 合計列測試不變 |
| R417 展開保持 | `holdEdit` | `check_src`；8001 展開後改股數仍展開 |
| R419 只加說明與連結 | 不改候選 | `check_search` |

## 三、檔案與行數（`git apply --numstat`）

| 檔案 | ＋／－ |
|---|---|
| `site/app.js` | ＋27／−15 |
| `site/stock.js` | ＋8／−7 |
| `site/index.html` | ＋2／−2（`app.js?v=00f83003`、`stock.js?v=8af1bbbf`） |
| `README.md` | ＋2 |
| `docs/iterations/README.md` | ＋1（「- 第 84 輪」之後） |
| 舊測試（第七節） | 20 行、15 檔：版號 13 行；`test_iter20:61、81`、`test_iter42:29、88、344、509`、`test_iter64:29`（`renderWatch` → `35d63c361a2e`、`holdTable` → `d30c74880cc5`） |
| 新測試 `tests/test_iter85.py` | ＋264（node 執行 7 個檢查、實際資料、反證 35 項） |

程式 ＋35／−22、測試 ＋264＋20 行，都在每輪上限內。sha1 前 8 碼：`app.js` `00f83003`、`stock.js` `8af1bbbf`（其他檔不變）。

## 四、上線步驟（給 PG）

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑。
2. 專案根目錄 `git apply --check docs/iterations/85/03-design.diff`，通過後 `git apply docs/iterations/85/03-design.diff`。
3. 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，84 檔 0 FAIL。
4. 8001 從 `site/` 靜態伺服（記下 `$!`），合成 localStorage：`tw.watch` = `["2330","2867","0050","5371"]`、`tw.hold` 含 2867；看自選（資金、持股）、今日、搜尋 2867、`#/stock/2867`，主控台 0 錯誤。結束清該來源 localStorage、視窗重設 desktop＋light、用記下的 PID 停伺服器。
5. 不需要匯出、不動資料庫。

## 五、回復方式

`git apply -R docs/iterations/85/03-design.diff`（只動上面 21 個檔；`tw.watch`、`tw.hold` 格式沒變，使用者資料不受影響）。

## 六、風險

- 收集當天若 `latest.json` 漏掉某檔，那檔會暫時出現在「沒有最新行情」卡（以前是悄悄不顯示）；不會自動刪除，下次匯出就回到表格。
- 個股頁 `gone` 依「資料最後一天早於資料日」判斷：清單內的無成交股（`s` 存在）不受影響；`test_data` 逐檔核對清單內股票頁首都和改前相同條件。
- 個股頁 K 線圖上方的當日資訊列仍顯示最後一根 K 棒（2026-08-19）的漲跌，這是圖表資訊、帶日期，規格「其他卡片不動」，本輪不改。
- 持股欄組只有 gone 的持股時，上方寫「另有 1 檔…」，下方說明仍有既有的「還沒有填持股…」（表格裡確實沒有持股）。規格寫「只顯示這一行」指合計行，照此解讀，不另列待決。

## 七、SA 驗證結果

- 工作目錄 `git apply --check` 通過；副本套用後全部 84 檔 0 FAIL。
- 舊測試改動逐行比對：20 行、15 檔，和第七節完全相同，沒有第七節以外的改動。
- 禁用詞（RULES 清單＋`test_iter61.WORDS`，含 `test_iter85.check_words`）：新程式行、README 與輪次紀錄新行、新測試 0 命中。
- 8001（副本）1024／375／320 × 淺色／深色：自選、持股、今日、搜尋、`#/stock/2867` 都沒有整頁橫向溢出，主控台 0 錯誤。375×812：合計行 197～315px、表格從 361px 起（第一屏看得到總損益）；320 寬合計行右緣 287px。
- 已清 localStorage、視窗重設 desktop＋light、關分頁、用記下的 PID 停 8001，`lsof` 確認 8001、8002 沒有監聽。

## 八、給 QA 的重點

1. 驗收 8：持股合計行的數字和底部合計列、今日頁持股一行相同（隨機組合）。
2. 驗收 14：stocks/ 有檔、清單沒有的 14 檔逐一開頁；清單內無成交的股票頁首和改前相同。
3. 驗收 11：展開說明後在表格改股數，說明仍展開、合計行更新。
4. 只剩沒有最新行情的代號、全部移除後回到「還沒有自選股」。
5. 搜尋小寫代號（例如 `00679b`）連結轉大寫；名稱只有說明句。
6. 舊測試只有第七節 20 行；`tw.watch`、`tw.hold` 格式不變、沒有新鍵、沒有新請求。

## 九、待決

無（規格內小調整已記在第一節「和 PM 原型的差異」與第六節，都不改使用者看到的文字或行為）。下一個可用編號仍為 D581。

## 決定（2026-12-15）
- 沒有新 D；主流程核對 `git apply --check` 通過、舊測試改動行數，交給 PG。
