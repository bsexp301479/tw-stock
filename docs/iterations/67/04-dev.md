# 第 67 輪｜PG：套用與驗證紀錄

- 時間：2026-12-05（六）台北時間；HEAD = 08b2301（第 66 輪已 push）。
- 輸入：`67/01-analyst.md`、`67/02-pm.md`、`67/03-design.md`、`67/03-design.diff`。
- 守則：只做 `git apply`，沒有其他 git 寫入（沒有 commit／push／stash／checkout／reset）；**0 個外部請求**、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`backup`／`setup-db`，沒有讀 `.env`；沒有改 `twstock/`。

---

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 `4743 … python -m twstock serve`（8000，使用者的 serve）；沒有 collect／history／catchup／export 在跑 → 繼續 |
| `git apply --check docs/iterations/67/03-design.diff` | 通過 |
| `git apply docs/iterations/67/03-design.diff` | 通過 |
| `git diff --numstat` | `README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 9／2、`site/index.html` 1／1、`tests/test_iter57.py`、`61`、`63`、`64`、`65` 各 1／1；新檔 `tests/test_iter67.py` 280 行 —— 與 `03-design.md` 第八節第 3 點完全相同 |
| `git diff -U0 -- site/app.js` | `-` 2 行、`+` 9 行（驗收 2） |
| 舊測試 `git diff -U0 -- tests/` | 正好 5 行（`-` 5、`+` 5），每行只換雜湊：`test_iter57:139`、`test_iter61:279`、`test_iter63:239`、`test_iter65:248` 的 `app.js` `acde7843` → `b36a4124`；`test_iter64:29` `etfWatchPerf` `0ea279dce89a` → `9d5babaa6000`（= D418 同意的 5 行） |
| `twstock/`、`stock.js`、`app.css`、`tools.js`、`help.js`、`compare.js`、`docs/dblayout.md` | 0 變更（驗收 6、22） |

## 二、驗證

### 2-1 測試與檔案

| 項目 | 結果 |
|---|---|
| 全部測試 `DB_SERVER=127.0.0.1,9`，`for f in tests/test_iter*.py; …` | **67 檔 0 FAIL**（驗收 24） |
| `test_iter67` 單獨 | `test_src_lm_ixr`、`test_files_words_docs`、`test_data`、`test_contrast` 4 個 OK；「反證 26 項都被擋下」 |
| `test_data` 輸出 | 上市 官方 漲停 17、跌停 0；選股 lm=1 17 檔、lm=-1 0 檔（差 0、0）／上櫃 官方 漲停 24、跌停 3；選股 lm=1 24 檔、lm=-1 3 檔（差 0、0）／`ixr.d = 2026-12-04`＝`latest.date`，會顯示 |
| `node --check site/app.js` | 通過 |
| `index.html` `app.js?v=` | `b36a4124` = `shasum site/app.js` 前 8 碼（驗收 21）；其他 5 個 `?v=`（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` 4e7e7d19）都等於各檔 sha1 前 8 碼 |
| 禁用詞 grep | `git diff -U0 -- README.md docs/iterations/README.md site/` 的新增行：守則禁用詞 0 命中、`test_iter61.WORDS` 0 命中；本檔亦已 grep 0 命中 |

### 2-2 瀏覽器（8001，`python3 -m http.server 8001 --bind 127.0.0.1`，從正式 `site/` 靜態伺服，`?r=67`）

| 驗收 | 結果 |
|---|---|
| 30 | 載入 `app.js?v=b36a4124`；`#/today/ov` `a[href^="#/rank/screen?lm="]` 3 個：`停 17` `#/rank/screen?lm=1&mk=1`、`停 24` `#/rank/screen?lm=1&mk=2`、`停 3` `#/rank/screen?lm=-1&mk=2`；`title` 逐字；淺色 `rgb(40, 109, 191)`、深色 `rgb(72, 139, 217)`；上市卡有純文字 `（停 0）` ✅ |
| 31～33 | 依序點三個連結：網址同 `href`，「符合 17 檔」「符合 24 檔」「符合 3 檔」；`tr[data-code]` 代號集合與 PM 驗收列出的完全相同 ✅ |
| 34 | 先存 `localStorage['tw.screen']` = `{"xd":1,"xn":1,"xc":1,"tv":3,"o":"tv"}`（`#/rank/screen` 顯示 251 檔）→ 點三個「停 N」→ 再進 `#/rank/screen`：網址 `?tv=3&xd=1&xn=1&xc=1&o=tv`、「符合 251 檔」，`tw.screen` 未變 ✅ |
| 35 | `#/etf` 切「表現」：表格上方兩行逐字同 PM 二之一 B（新行在原行之後）；切「上櫃」、排序改 `p-` 後兩行不變；切回「行情」兩行都不見 ✅ |
| 36 | 自選 0050、00878、00981A，切「表現」：`div.tbl-cap` 逐字同 PM 二之一 C；0050 一列 `+4.22%`、`-10.66%`、`+49.93%`、`+58.13%` ✅ |
| 37 | 自選 2330＋上述 ETF，切「表現」：ETF 表說明同驗收 36，0050 一列同上 ✅ |
| 38 | 1024／375／320 × 淺色／深色 6 組，`#/today/ov`、`#/etf` 表現、`#/watch` 表現：`scrollWidth` 都 = 視窗寬；3 個「停 N」各 1 個 client rect（不斷行）、都在 `.nw` 內；ETF 列表新行 1 個、自選說明含新句 1 個；主控台 0 訊息 ✅ |
| 39 | 結束：8001 來源 `localStorage.clear()`、`sessionStorage.clear()`（結果 `{}`、0）；視窗重設 desktop＋light；分頁關閉；`pkill` 後 `lsof -iTCP:8001`、`8002` 無輸出；8000（pid 4743）沒碰、仍在 LISTEN ✅ |

## 三、偏差

- 無。diff 與設計一致，沒有修改任何程式或測試（除套用 diff 本身）。
- 自選頁 0050 那列 `textContent` 開頭帶 `✕≡`（編輯模式按鈕的隱藏文字），是既有行為，與本輪無關，僅記錄。

## 四、git status（套用後）

```
 M README.md
 M docs/iterations/README.md
 M site/app.js
 M site/index.html
 M tests/test_iter57.py
 M tests/test_iter61.py
 M tests/test_iter63.py
 M tests/test_iter64.py
 M tests/test_iter65.py
?? docs/iterations/67/
?? tests/test_iter67.py
```

## 需要使用者決定的事項

- 本檔沒有新 D（下一個可用 **D421**）。
