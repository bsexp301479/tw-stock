# 第 66 輪｜PG：套用與驗證（網站小項整理：既有用詞改字、個股頁暫停先賣後買標籤）

- 日期：2026-12-05（六），台北時間；HEAD = 26b4dbd。
- 輸入：`66/01-analyst.md`、`66/02-pm.md`（驗收 42 條）、`66/03-design.md`、`66/03-design.diff`（496 行）。
- 守則：只做 `git apply`，沒有其他 git 寫入；沒有連資料庫、外部請求 0、沒有 `export`／`collect`／`history`／`catchup`／`backup`／`setup-db`、沒有讀 `.env`；`twstock/` 0 變更；8000 沒有碰。

---

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 PID 4743 `twstock serve`（8000，使用者的）；沒有 collect／history／catchup／export |
| `git status --short`（套用前） | 只有 `?? docs/iterations/66/` |
| `git apply --check docs/iterations/66/03-design.diff` | 通過 |
| `git apply docs/iterations/66/03-design.diff` | 成功 |
| `git diff --numstat` | `README.md` 4／2、`docs/iterations/README.md` 1／0、`site/app.js` 6／6、`site/index.html` 2／2、`site/stock.js` 2／2、`test_iter13` 2／2、`test_iter56`、`57`、`60`、`61`、`63`、`64`、`65` 各 1／1；新檔 `tests/test_iter66.py` 241 行（同設計第八節第 3 點，14 檔） |
| `git diff -U0 -- site/app.js` | 正好 6 個 hunk：1479、1494、1644、1657、1667、1714（驗收 6） |
| `git diff -U0 -- tests/`（追蹤檔） | `-` 9、`+` 9（驗收 22） |

## 二、驗證

| 項目 | 結果 |
|---|---|
| sha1 前 8 碼 | `app.js` `acde7843`、`stock.js` `049b4b33`；`index.html` `app.js?v=acde7843`、`stock.js?v=049b4b33` 一致；其他 4 個 `?v=`（`app.css` d1508f41、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` 4e7e7d19）不變（驗收 20） |
| 全部測試（`DB_SERVER=127.0.0.1,9`） | `test_iter01`～`test_iter66` **66 檔 0 FAIL**（驗收 23） |
| `test_iter66` 單獨 | `test_text_tag`、`test_files_words_docs`、`test_data`、`test_contrast` OK；反證 29 項都被擋下；`test_data` 印股票 9 檔（1437、2345、2646、3701、4414、4749、4912、6277、7780，皆 2026-12-04）、ETF 8 檔（含 `0053` 網站打不開 2026-12-01） |
| 禁用詞 grep（`git diff -U0` 新增行，不含新測試） | 唯一命中是 `app.js:1494` 同一行既有的 `不是投資建議`（否定式免責句，D407 = A 保留，本輪沒有改這段）；替換片段本身 0 命中；`test_iter66.check_words` 以片段對 `test_iter61.WORDS` ∪ 守則詞 0 命中 |
| `site/*.js`、`site/*.html` 對 `買進`、`加碼`、`減碼` | 0 命中（驗收 3） |
| `README.md` 對 `買進`、`加碼`、`減碼` | 0 命中（驗收 4） |

## 三、瀏覽器實測（8001，`python3 -m http.server 8001 --bind 127.0.0.1`，從 `site/`，`?r=66`）

| 驗收 | 結果 |
|---|---|
| 30 | 載入 `app.js?v=acde7843`、`stock.js?v=049b4b33`。`#/stock/4912`（1024 淺色）`.tags` 依序 `即將除息 12/08`、`上市`、`電子零組件`、`暫停先賣後買 12/04`；class 只有 `pill`、`href` `#/stock/4912/chip`、`title` 逐字同 PM 二之一 C ✅ |
| 31 | 點標籤 → `#/stock/4912/chip`，頁面有 `這天暫停先賣後買（例如停止過戶前 5 個營業日）`、頁首仍有標籤；`#/stock/4912/fund` 頁首也有 ✅ |
| 32 | 2646：`即將除權 12/07`、`上市`、`航運`、暫停；1437：`上市`、`其他`、暫停；4749：`上櫃`、`半導體`、暫停 ✅ |
| 33 | 00946：`上市`、`ETF`、暫停，`href` `#/stock/00946/chip`；00400A：`即將除息 12/08`、`上市`、`ETF`、暫停 ✅ |
| 34 | 2330（有 `即將除息 12/10`）、00981A（有 `即將除息 12/16`、`持股 →`）：`.tags a[href$="/chip"]` = 0 ✅ |
| 35 | 在頁面內讀 `latest.json` 全部可開代號（股票 1,989、ETF 369）的個股 JSON：`dt.ns` 股票 = 1437、2345、2646、3701、4414、4749、4912、6277、7780，ETF = 00400A、00946、00953B、00959B、00983B、00984B、00985B，讀檔 0 錯；這 16 檔逐檔開頁各 1 個 `暫停先賣後買 12/04`；另抽 2330、2317、2454、0050、00878、00981A、2881、6505 共 8 檔 0 個 ✅（其他可開代號以 JSON `ns` 與 node 測試涵蓋，未逐頁開） |
| 36 | `#/today/flow` 表頭 `主動 ETF 合計增持`、`主動 ETF 合計減持`；說明句逐字同驗收 36 ✅ |
| 37 | `#/etf/active` `h2`：`合計增持`、`合計減持`；說明句同；列數 8、2（≤ 20）。只改標題字，未另在改前版本比對列數 ✅ |
| 38 | `#/etf/00981A` 兩句逐字都有 ✅ |
| 39 | `#/stock/2330/chip` 含 `經理人會用申購資金增持，`；`#/rank/screen` 含 `申購的資金會被動地用來增加持股，`，風險檢查按鈕 3 個 `title` 都是 `風險檢查，不是買賣訊號` ✅ |
| 40 | 4912、00946、`#/today/flow`、`#/etf/active`、`#/etf/00981A`、`#/stock/2330/chip`、`#/rank/screen` 頁面文字對 `加碼`、`減碼`、`買進` 0 命中 ✅ |
| 41 | 1024 淺／深、375 淺／深、320 淺／深共 6 組 × `#/stock/4912`、`#/stock/00946`、`#/today/flow`、`#/etf/active`：`scrollWidth` 都 = 視窗寬（1024／375／320）；深色時 `prefers-color-scheme: dark` 為真、背景 `rgb(14, 15, 17)`，淺色 `rgb(243, 242, 238)`；主控台 0 訊息（0 錯誤）。320 深色截圖：4912 頁首第一行「即將除息 12/08｜上市｜電子零組件」、「暫停先賣後買 12/04」換到第二行，中性外觀 ✅ |

- 結束：8001 來源 `localStorage.clear()`、`sessionStorage.clear()`（兩者長度 0）；視窗重設 desktop＋light；分頁關閉；8001 伺服停止（`lsof -iTCP:8001 -sTCP:LISTEN` 無輸出）；8000（PID 4743）照舊在聽、沒有碰。

## 四、偏差

- diff 沒有問題，沒有改任何程式；套用結果與設計第八節完全一致。
- 驗收 35 的「其他可開代號 0 個」用全部 JSON 的 `dt.ns` 加抽樣 8 頁確認，沒有逐一開 2,358 頁；渲染邏輯由 `test_iter66.check_tag` 的 node 情境涵蓋。
- 驗收 37「列數與改前相同」沒有另開改前版本比對；本輪只改 `h2` 字串，`R.buy`／`R.sell` 與排序由 `test_iter66.check_same` 鎖定。
- 禁用詞 grep 唯一命中為 `app.js:1494` 同行既有免責句 `不是投資建議`（D407 = A 保留），不是本輪替換片段。

## 五、需要使用者決定的事項

- 本輪 PG **沒有新 D**（下一個可用 **D414**）。

## 六、上線後

- 不需要 `export`；使用者重新整理 8000 即可（快取時加 `?r=66`）。
- 下一次每晚收集（使用者手動執行）並匯出後，暫停標籤跟著官方名單換（驗收 42 ⏳）；12/07（一）晚第 54～65 輪確認不受影響。
