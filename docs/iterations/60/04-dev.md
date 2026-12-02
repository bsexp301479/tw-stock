# 第 60 輪｜PG：實作與上線紀錄（選股「上市（櫃）未滿 N 年」與上市櫃日期欄 F60-1、自選卡重大訊息不斷行 F60-2／D290）

- 撰寫日期：2026-12-03（週四）01:46～01:55 台北時間（不在 17:20～18:00、22:20～23:00 排程時段；在設計第七節要求的 17:00 之前）。
- 依據：`60/02-pm.md`（驗收 42 條）、`60/03-design.md`（第七節 PG 步驟；本輪 SA 無新 D，下一個 D 是 D342）、`60/03-design.diff`（456 行）。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 本輪不改表：沒有跑 `backup`、`setup-db`、`collect`、`catch-up`、`history`；**0 個外部請求、0 次寫 DB**（`export` 只讀 DB、寫 `site/data/`）。
  - 沒有碰 8000（使用者的 `twstock serve`，PID 4743，全程都在）；8001 只在冒煙時開，結束已關閉。

---

## 〇、執行前

- 01:46 `pgrep -fl twstock` 只有 PID 4743（8000 的 `twstock serve`）；`git status --short` 只有 `?? docs/iterations/60/`。
- `git apply --check docs/iterations/60/03-design.diff` 通過。

## 一、套用

- `git apply docs/iterations/60/03-design.diff`，沒有警告，**沒有手動修改程式**。
- `git diff --numstat` 與新檔：

  | 檔案 | 加／減 | 設計第一節／第七節 |
  |---|---|---|
  | `twstock/export.py` | 2／0 | 2／0 |
  | `site/app.js` | 5／2 | 5／2 |
  | `site/index.html` | 1／1 | 1／1 |
  | `README.md` | 2／0 | 2／0 |
  | `docs/iterations/README.md` | 1／0 | 1／0 |
  | `tests/test_iter56.py` | 7／7 | 7／7 |
  | `tests/test_iter57.py` | 1／1 | 1／1 |
  | `tests/test_iter60.py`（新） | 275 行 | 275 |

- 舊測試正好 8 行，hunk 位置：`test_iter56.py` 95、142～144、231、294、311；`test_iter57.py` 139（與設計第四節相同）。
- `?v=`：`shasum site/app.js` 前 8 碼 **4869ad6b** = `index.html` 的 `app.js?v=`；其他 5 個不變且等於檔案 sha1（`app.css` d1508f41、`stock.js` 22e72f70、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` f7e0bca5）。`index.html` 的 `https://` 2 個。

## 二、測試（export 前，`logs/iter60_pg_tests.log` 第一段）

- `for f in tests/test_iter*.py; …`：`test_iter01`～`test_iter60` 60 個檔，**0 FAIL**。
- `test_iter60` 6 個 test 全部 ✅、反證 29 項全部擋下；`test_data` 此時 `screen.json` 還沒有 `ld`，印「（screen.json 還沒有 ld，略過）」，依設計。
- export 前 `screen.json` 516,654 位元組（12/03 00:44 匯出），`d` = 2026-12-02、`codes` 1,990、沒有 `ld`。

## 三、export（`logs/iter60_pg_export.log`）

- 01:48 再確認 `pgrep -fl twstock` 只有 PID 4743。
- `python3 -u -m twstock export` → rc 0，耗時 31.6 秒：`✅ 匯出完成：資料日 2026-12-02，個股 2002 檔，類股 34、產業鏈 39、概念 14，台指期 500 天，latest.json 841 KB`。
- 📌 `screen.json 530 KB`；📌 公司基本資料 `個股 1,992 檔有 co`（與第 59 輪相同）。
- ⚠️ 只有既有的「找不到除權息／減資事件 4 筆」（1435、5236、8105、8908，和第 59 輪 PG log 相同）。

## 四、export 後核對

資料日仍是 2026-12-02，PM 二之五與設計第五節的期望值直接適用。

| 驗收 | 期望 | 實際 | 結果 |
|---|---|---|---|
| 3 | `ld` 1,990 格、null 0、`YYYY-MM-DD` | 1,990 格、null 0（`test_data` 印：`screen.json 2026-12-02：ld 1990 格、null 0；和個股 co.l 相同`） | ✅ |
| 4 | 7889 `2026-12-01` | 7889 `2026-12-01` | ✅ |
| 5 | 與 `stocks/{代號}.json` 的 `co.l` 相同 | 1,990／1,990 相同（`test_data`） | ✅ |
| 6 | 516,654 → 約 542,531（＋約 25.9 KB） | **542,531**（＋25,877，與設計逐位元組相同） | ✅ |
| 17 | 未滿 1／2／3／5 年 = 76／151／217／305 | 唯讀以 `screen.json` 的 `ld`、`d` 算滿幾年：76／151／217／305；瀏覽器「符合」也相同（見第五節） | ✅ |

- export 後再跑全部測試（`logs/iter60_pg_tests.log` 第二段）：60 個檔，**0 FAIL**；`test_iter60` 的 `test_data` 這次實際比對 `ld` 並通過。

## 五、冒煙（8001，內建瀏覽器，1024×800 淺色，`?r=60`）

- 背景啟動 `python3 -u -m twstock serve --port 8001 --no-browser`。
- `#/rank/screen?lyr=1`：條件「上市（櫃）未滿 1 年」（選項 1／2／3／5）在基本面群組，title 逐字 `官方上市、上櫃日期（目前所在市場）；轉換市場（例如櫃轉市）以轉換後的日期起算；滿幾年以選股資料日計算，算法同個股頁公司資料卡`；**符合 76 檔**；結果欄 `股票、成交額、收盤、漲跌、上市櫃日期`。
- 「上市櫃日期」欄：例如 `<td class="num ">2026/09/22<span class="sub2">未滿 1 年</span></td>`，文字色 `rgb(27, 27, 27)`（不上色）；點欄名排序第一次為 7889 `2026/12/01`、7869 `2026/11/26`、7848 `2026/11/16`（上市天數少的在前，與設計第五節驗收 20 相同），再點一次反向（網址 `o=ld&od=d`）。
- `lyr=2／3／5`：符合 151／217／305 檔；`lyr=5` 可見 `2022/08/25<span class="sub2">滿 4 年</span>`。
- 自選（暫設 `tw.watch` = `["2317"]`）：`#/watch` 卡片重大訊息段 `<span class="small nw">重大訊息 4 則（最近 11/30）</span>`，`white-space: nowrap`。
- 結束：localStorage 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`（`tw.watch`、`tw.screen` 已清掉）；`resize_window` preset desktop＋colorScheme light；`pkill -f "twstock serve --port 8001"`，`lsof -iTCP:8001 -sTCP:LISTEN` 沒有輸出；`pgrep -fl twstock` 只剩 PID 4743。
- 375／320 寬、深色模式等瀏覽器項目（驗收 32～41）留給 QA。

## 六、和設計的差異

- 無。程式、測試、`?v=` 都照 `03-design.diff` 原樣套用；數字和設計第五節完全相同。
- `docs/iterations/README.md` 第 60 輪那行：在 SA 寫的內容後面補 PG 一段（只動那一行）。

## 七、待 commit 檔案

- 修改：`twstock/export.py`、`site/app.js`、`site/index.html`、`README.md`、`docs/iterations/README.md`、`tests/test_iter56.py`、`tests/test_iter57.py`。
- 新增：`tests/test_iter60.py`、`docs/iterations/60/`（01-analyst.md、02-pm.md、03-design.md、03-design.diff、04-dev.md）。
- `site/data/`、`logs/` 不在 git 追蹤範圍。

## 八、後續

- 交 QA（`05-qa.md`）：驗收 32～41 的瀏覽器項目。
- 驗收 42：上線後第一次每晚排程（12/03 晚）匯出後 `screen.json` 帶 `ld`。
- 沒有 git commit／push。
