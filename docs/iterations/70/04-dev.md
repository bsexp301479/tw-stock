# 第 70 輪｜Programmer：套用與驗證紀錄（F70-1～F70-4）

- 撰寫日期：2026-12-09，台北時間；HEAD = 1b7bc72。
- 輸入：`70/01-analyst.md`、`70/02-pm.md`、`70/03-design.md`、`70/03-design.diff`（812 行）。
- 本輪只套用 SA diff，沒有自行改程式；沒有 `export`／`backup`／`collect`／`history`／`catchup`／`setup-db`；沒有連資料庫；`twstock` 層外部請求 0；沒有 git commit／push 等寫入（只 `git apply`）。

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 PID 4743 `python -m twstock serve`（8000，使用者的），沒有 collect／history／catchup／export，繼續 |
| `git apply --check docs/iterations/70/03-design.diff` | 通過 |
| `git apply docs/iterations/70/03-design.diff` | 成功 |
| `git diff --numstat` | 24 檔，和設計第八節第 3 點相同：`README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 22／0、`site/help.js` 5／1、`site/index.html` 2／2、舊測試 18 檔合計 27／27（`test_iter45` 4／4、`test_iter57` 4／4、`test_iter48`、`test_iter63` 各 2／2、其餘 14 檔各 1／1）、新檔 `tests/test_iter70.py` 351 行 |

## 二、驗證

| 項目 | 結果 |
|---|---|
| 全部測試（`DB_SERVER=127.0.0.1,9`，`test_iter01`～`test_iter70` 共 70 檔） | **0 FAIL** |
| `index.html` 版本號 | `app.js?v=dc0333a9` = `app.js` sha1 前 8 碼；`help.js?v=6e078421` = `help.js` sha1 前 8 碼 |
| `node --check site/app.js`、`site/help.js` | 通過 |
| 禁用詞 | `git diff -U0` 新增行與 `tests/test_iter70.py` 對守則禁用詞 0 命中；`site`、`README.md`、`docs` 新增行對 `test_iter61.WORDS` 0 命中 |

### 2-1 瀏覽器（8001，`python3 -m http.server 8001 --bind 127.0.0.1`，從 `site/` 靜態伺服，`?r=70`）

載入確認：`app.js?v=dc0333a9`、`help.js?v=6e078421`。「連結集合」依 PM 第 F 節定義（DOM 順序）。

| 驗收 | 實測 | 結果 |
|---|---|---|
| 37 | `#/today/ov` = `{dtr, bias, quad, alert, mn}`；`dtr` 前一個元素是「當沖比率排行 →」；`alert`、`mn` 在 `SUMMARY` 裡、下一個元素是 `.sp`（「展開」在其右） | 通過 |
| 38 | `#/today/flow` = `{inst, grp, sx, aetf}`（`grp`、`aetf` 下一個元素為 `.sp`）；`#/today/credit` = `{mt, pos}`；`#/today/fut` = `{basis, oi}` | 通過 |
| 39 | `#/rank/tv` 1 個 `tv`，`$('#tvSel').nextElementSibling` = `<a class="muted small nw" href="#/help/tv">名詞說明 →</a>`；點了到 `#/help/tv`、`#help-tv` class `help-t on`、內有「看成交額排行 →」連回 `#/rank/tv` | 通過 |
| 40 | 選股 `?tv=0.5&a20=1&mc=100&p=3&lyr=5`：該行文字 = `名詞說明：成交額、20 日均成交額　市值　漲停、跌停　上市（櫃）日期、年數`，連結 `tv`、`mc`、`lm`、`ld` | 通過 |
| 41 | `#/etf` 行情 `{}`；切「表現」`{tr, ixr}`，分別在「加權指數同期：…」「加權報酬指數（含息）同期：…」行尾（連結是最後一個節點） | 通過 |
| 42 | `#/etf/active` = `{aetf}`（下一個元素 `.sp`）；`#/etf/00981A` = `{pm}` | 通過 |
| 43 | `tw.watch = ["2330","0050"]` 重新載入：「行情」`{nx}`；「表現」`{tr, nx}`，`tr` 在「含息報酬為 12/08 收盤；加權指數同期：…」行尾，該行沒有 `ixr` | 通過 |
| 44 | `#/stock/2330/k` = `{adj, ixr, mn}`（沒有 `mc`）；`chip` = `{inst, fh, big, margin, sbl, dtr, aetf}`；`fund` = `{ld, band, rev, eps, fill}` | 通過 |
| 45 | `#/stock/0050/k` = `{tr, ixr, fill}`（無 `adj`、`mc`）；`#/stock/8299/k` = `{adj, mn}`（無 `ixr`） | 通過 |
| 46 | 1024 寬，真實滑鼠點「處置／注意股」標題列連結：網址 `#/help/alert`、`#help-alert` class `help-t on`；`localStorage` 鍵和點擊前相同（`tw.rank2`、`tw.stockTab`、`tw.todayTab`）；上一頁回 `#/today/ov`，兩張 `<details>` 都收合。另在 320 寬真實點「重大訊息」標題列連結：`#/help/mn`、`on`，上一頁兩張仍收合 | 通過 |
| 47 | `#/help`、`#/help/oi`：「名詞說明 →」0 個（集合只有 8 個組導覽 `flow`～`etf`）；`.help-t` 共 **53** 個；`#help-oi` class `help-t on`，以「期貨法人未平倉期交所公布外資…」開頭；`tv`、`mc` 在 `help-px`，`ld` 在 `help-fund`，`oi` 在 `help-fut` | 通過 |
| 48 | `#/today/ov` → `flow` → `#/etf/active` → `#/stock/2330/fund` → `history.go(-3)` 回 `#/today/ov`：各頁集合同 37、38、42、44；回來後集合同 37；`.sec-h`、`summary`、`.l`、`div.muted.small` 直屬連結最多 1 個 | 通過 |
| 49 | 6 組（見下表）：6 頁 `scrollWidth` = 視窗寬；「名詞說明 →」都只有 1 個 client rect；320 寬 `summary` 高 97、79 px，最後元素（展開）右緣 287 px，看得到；深色「名詞說明 →」`rgb(167, 167, 167)`、淺色 `rgb(95, 95, 95)`；主控台 0 錯誤 | 通過（另見偏差 1） |
| 50 | `#/stock/2330/k` 主控台 `helpMore()` 5 次：0.3、0.1、0.1、0.1、0.1 ms（上限參考 5 ms）；滑鼠在 K 線圖 5 個位置各停 1 秒，主控台 0 錯誤 | 通過 |

驗收 49 六組（頁面：`#/today/ov`、`#/today/flow`、`#/today/fut`、選股（同 40）、`#/etf`（表現）、`#/stock/2330/chip`）：

| 寬 × 色 | `scrollWidth` | 連結數（ov／flow／fut／選股／etf／chip） | 多於 1 個 client rect 的連結 |
|---|---|---|---|
| 1024 淺 | 6 頁皆 1024 | 5／4／2／4／2／7 | 無 |
| 1024 深 | 6 頁皆 1024 | 同上 | 無 |
| 375 深 | 6 頁皆 375 | 同上 | 選股 `ld`（名詞名稱，見偏差 1） |
| 375 淺 | 6 頁皆 375 | 同上 | 選股 `ld` |
| 320 淺 | 6 頁皆 320 | 同上 | 選股 `lm` |
| 320 深 | 6 頁皆 320 | 同上 | 選股 `lm` |

- 外部請求：頁面資源只有 `127.0.0.1:8001` 與既有 CDN `cdn.jsdelivr.net`（圖表程式庫）。
- 結束：8001 來源 `localStorage.clear()`、`sessionStorage.clear()`（長度 0、0）；視窗重設 desktop＋light；分頁關閉；`pkill` 後 `lsof -iTCP:8001 -sTCP:LISTEN` 無輸出；8000（PID 4743）沒有碰、仍在聽。暫存只有 scratchpad `pg70_http.log`。

## 三、偏差與觀察

1. **選股「名詞說明：」那一行的名詞連結在窄寬度換行**：375 寬 `上市（櫃）日期、年數`（`ld`）、320 寬 `漲停、跌停`（`lm`）被拆成 2 行（2 個 client rect）。這一行是第 68 輪 `scrHelp` 的句中名詞連結，不是「名詞說明 →」，驗收 49 只要求「名詞說明 →」不斷行，所以判通過；設計第七節寫「320 每個連結只有 1 個 client rect」與本次實測不同（換行位置依可用寬度與前面字數而定，本輪多了 `tv`、`mc`、`ld` 讓這一行變長）。沒有橫向溢出，內容可讀。列為 D459。
2. 其他與設計一致：numstat、雜湊、測試、37～48、50 都和 SA 第七節相符；沒有修改 diff 以外的檔案。

## 四、待使用者決定（D459 起）

- **D459**：選股「名詞說明：」行的名詞連結在 375／320 寬會在名稱中間換行（偏差 1）。A＝接受，不改（句中連結自然換行，沒有溢出）；B＝之後一輪替這一行的連結加 `nw`（不斷行）。**A 傾向**（不影響閱讀，本輪範圍外，B 可列入待辦）。
- 下一個 D 編號：D460。

## 使用者決定（2026-12-09，使用者授權自動執行，照 PG 傾向）
- D459＝A：選股「名詞說明：」行的名詞連結在 375／320 寬從名稱中間換行，接受不改。
