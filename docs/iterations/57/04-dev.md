# 第 57 輪｜PG：實作與上線紀錄（名詞小辭典補 6 條 F57-1～F57-6：sx、lm、roe、mn、pm、ixr）

- 撰寫日期：2026-12-02（週三）01:00～01:10 台北時間（不在 17:20～18:00、22:20～23:00 排程時段）。
- 依據：`57/02-pm.md`（驗收 25 條）、`57/03-design.md`（第八節 PG 上線步驟；D298 = A，下一個 D 是 D299）、`57/03-design.diff`（487 行）。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 本輪不改表、不需匯出：沒有跑 `backup`、`setup-db`、`collect`、`catch-up`、`history`、`export`；**0 個外部請求、0 次連資料庫**（驗收 20）。
  - 沒有碰 8000（使用者的 `twstock serve`，PID 4743，全程都在）；8001 只在冒煙時開，結束已關閉。

---

## 〇、執行前

- `git status --short` 只有 `?? docs/iterations/57/`；HEAD 1c18d48。
- `git apply --check docs/iterations/57/03-design.diff` 通過。

## 一、套用

- `git apply docs/iterations/57/03-design.diff`，沒有警告，**沒有手動修改程式**。
- `git diff --numstat` 與新檔：

  | 檔案 | 加／減 | 設計第二節 |
  |---|---|---|
  | `site/help.js` | 6／0 | 6／0 |
  | `site/index.html` | 1／1 | 1／1 |
  | `README.md` | 2／0 | 2／0 |
  | `docs/iterations/README.md` | 1／0 | 1／0 |
  | `tests/test_iter57.py`（新） | 230 行 | 230 |
  | 舊測試 10 個檔 | 15／15 | 15／15 |

- 舊測試實際改動行（`git diff -U0 tests/`）：`test_iter45:30、49、57、122`、`test_iter47:345、346`、`test_iter48:301、359`、`test_iter49:261`、`test_iter50:376`、`test_iter51:501`、`test_iter52:509`、`test_iter53:531`、`test_iter54:408`、`test_iter56:262`，共 **15 行**，和設計第六節逐行相同（D297 的 14 行＋D298 的 `test_iter47:346`）。
- `twstock/`、`app.js`、`stock.js`、`compare.js`、`tools.js`、`app.css`、`site/data/`、`docs/dblayout.md` 都沒有改動（驗收 14）。
- `?v=`：`shasum site/help.js` 前 8 碼 **2828a8d1** = `index.html` 的 `help.js?v=`；其他 5 個不變（`app.css` d1508f41、`app.js` a18b2718、`stock.js` c5d8e024、`tools.js` 0a050889、`compare.js` f7e0bca5，都等於各檔 sha1 前 8 碼）。`index.html` 的 `https://` 2 個（驗收 13）。

## 二、測試（`logs/iter57_pg_tests.log`）

- `for f in tests/test_iter*.py; …` 01:02 開始：57 個檔，**0 FAIL**（57 PASS）。
- `test_iter57` 6 個 test 函式全部 ✅、27 個反證全部擋下。

## 三、冒煙（8001，內建瀏覽器，1024×768 淺色）

- `pgrep -fl twstock` 只有 PID 4743（8000）；背景啟動 `python3 -u -m twstock serve --port 8001 --no-browser`，`/` 回 200。
- `mcp__Claude_Browser__tabs_context`：**面板隱藏**（The Browser pane is currently hidden）。
- `#/help`（`?r=5701`）：載入 `help.js?v=2828a8d1`；`.help-t` **49 個**；`scrollWidth` 1024 = `innerWidth`。
- 6 個新代號逐一切 `#/help/代號`：都只有 1 個 `help-t on`、id 為 `help-代號`、底色 `rgb(248, 247, 243)`（和設計第五節相同）。
- 連結（以 `click()` 點擊後看 `location.hash`）：
  - `sx` 「看類股指數 →」→ `#/today/flow`（今日）
  - `lm` 「看漲幅排行 →」→ `#/rank/p+`（排行）
  - `roe` 「看條件選股 →」→ `#/rank/screen`（選股；選股頁自行補上預設參數，網址變成 `#/rank/screen?xd=1&xn=1&xc=1&o=tv`，這是選股頁既有行為，非本輪改動）
  - `mn` 「看今日總覽 →」→ `#/today/ov`（今日）
  - `pm` 「看主動 ETF 彙總 →」→ `#/etf/active`（主動 ETF 彙總）
  - `ixr` 沒有連結（設計如此）
- 主控台沒有錯誤。
- 捲動定位：面板隱藏時 `requestAnimationFrame` 被節流，`scrollY` 前 4 個代號是 0、`pm`／`ixr` 是 3548，結果不可靠，**不作為判定**；捲動排程已由 `test_iter57.test_page`（node）驗證。驗收 22「頂欄下方完整可見」留給 QA 在面板顯示時實測（同設計第五節）。
- 結束：localStorage 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`（8001 origin）；`resize_window` preset desktop＋colorScheme light；`pkill -f "twstock serve --port 8001"`，`lsof -iTCP:8001 -sTCP:LISTEN` 沒有輸出；`pgrep -fl twstock` 只剩 PID 4743。
- 375／320 寬、深色、組 chip 點擊捲動、驗收 22～24 的完整瀏覽器項目留給 QA。

## 四、和設計的差異

- 無。程式、測試、`?v=` 都照 `03-design.diff` 原樣套用；numstat、舊測試 15 行、`?v=` 和設計完全相同。
- `docs/iterations/README.md` 第 57 輪那行：在 SA 寫的內容後面補 PG 一段（只動那一行）。
- 本輪沒有新的 D；下一個 D 仍是 D299。

## 五、待 commit 檔案

- 修改：`site/help.js`、`site/index.html`、`README.md`、`docs/iterations/README.md`、`tests/test_iter45.py`、`test_iter47.py`、`test_iter48.py`、`test_iter49.py`、`test_iter50.py`、`test_iter51.py`、`test_iter52.py`、`test_iter53.py`、`test_iter54.py`、`test_iter56.py`。
- 新增：`tests/test_iter57.py`、`docs/iterations/57/`（01-analyst.md、02-pm.md、03-design.md、03-design.diff、04-dev.md）。
- `logs/` 不在 git 追蹤範圍。

## 六、後續

- 交 QA（`05-qa.md`）：驗收 21～24 的瀏覽器項目（面板顯示時的捲動定位、375／320 寬、深色、組 chip）。
- 沒有 git commit／push。
