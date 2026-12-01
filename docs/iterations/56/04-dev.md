# 第 56 輪｜PG：實作與上線紀錄（自選與選股的近期重大訊息 F56-1～F56-4＋D278＋D287）

- 撰寫日期：2026-12-02（週三）00:12～00:25 台北時間（不在 17:20～18:00、22:20～23:00 排程時段）。
- 依據：`56/02-pm.md`（驗收 39 條）、`56/03-design.md`（第八節 PG 上線步驟；本輪 SA 無新 D，下一個 D 是 D288）、`56/03-design.diff`（495 行）。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 本輪不改表：沒有跑 `backup`、`setup-db`、`collect`、`catch-up`、`history`；**0 個外部請求、0 次寫 DB**（`export` 只寫 `site/data/`）。
  - 沒有碰 8000（使用者的 `twstock serve`，PID 4743，全程都在）；8001 只在冒煙時開，結束已關閉。

---

## 〇、執行前

- 00:12 `git status --short` 只有 `?? docs/iterations/56/`；HEAD 3863619。
- `git apply --check docs/iterations/56/03-design.diff` 通過。

## 一、套用

- `git apply docs/iterations/56/03-design.diff`，沒有警告，**沒有手動修改程式**。
- `git diff --numstat` 與新檔：

  | 檔案 | 加／減 | 設計第二節 |
  |---|---|---|
  | `twstock/export.py` | 11／1 | 11／1 |
  | `site/app.js` | 9／5 | 9／5 |
  | `site/index.html` | 1／1 | 1／1 |
  | `README.md` | 2／0 | 2／0 |
  | `docs/iterations/README.md` | 1／0 | 1／0 |
  | `tests/test_iter56.py`（新） | 333 行 | 333 |
  | 舊測試 | 0 | 0 |

- `?v=`：`shasum site/app.js` 前 8 碼 **a18b2718** = `index.html` 的 `app.js?v=`；其他 5 個不變（`app.css` d1508f41、`stock.js` c5d8e024、`tools.js` 0a050889、`help.js` 5c260c9a、`compare.js` f7e0bca5）。`index.html` 的 `https://` 2 個。

## 二、測試（export 前，`logs/iter56_pg_tests.log`）

- `for f in tests/test_iter*.py; …` 00:12:44～00:14:07：56 個檔，**0 FAIL**。
- `test_iter56` 9 個 test 函式全部 ✅、24 個反證全部擋下；`test_data` 此時 `latest.json` 還沒有 `mnr`，依設計略過。

## 三、export 前的數字（唯讀，`/private/tmp/claude-501/-Users-wudongliang-ClaudeWorkSpace/d8ee2a0d-b67b-4174-9664-c6dee4c8db8f/scratchpad/r56pg_count.py` 讀 `site/data/`）

- `latest.json` 847,029 位元組（12/01 23:21 匯出），`mn.d` 2026-11-30，`mnr` 0 檔。
- `site/data/stocks/` 有 `dt` 2,002 檔，設計列的 12 檔（1589、2867、3426、3454、4130、4804、4987、5371、6747、6806、8084、8183）都有 `dt`；`etfp/` 有 `dt` 370 檔；1470、2073、2235 有 `dt`（`d` = 12/01）。

## 四、export（`logs/iter56_pg_export.log`）

- 00:14 `pgrep -fl twstock` 只有 PID 4743（8000 的 `twstock serve`，以 `lsof` 確認 LISTEN 127.0.0.1:8000）。
- 00:14:25 `python3 -u -m twstock export` → rc 0，00:14:58 結束：`✅ 匯出完成：資料日 2026-12-01，個股 2002 檔，類股 34、產業鏈 39、概念 14，台指期 500 天，latest.json 839 KB`（32.7 秒）。
- 📌 重大訊息 `最新發言日 2026-11-30；近 30 天漏收 上市 0 天、上櫃 0 天`；📌 當沖 `上市 2026-12-01（1,250 檔，參考值）、上櫃 2026-12-01（849 檔，參考值）`（和第 55 輪相同，📌 那行不受 D278 影響）。
- ⚠️ 只有既有的「找不到除權息／減資事件 4 筆」（1435、5236、8105、8908，和前幾輪相同）。

## 五、export 後核對

`latest.mn.d` 仍是 2026-11-30（沒有換日），PM 二之五與設計第六節的期望值直接適用，不需重算。

| 驗收 | 期望 | 實際 | 結果 |
|---|---|---|---|
| 7 | `mnr` 524 檔、則數 857 | 524 檔、857 則（`test_data` 印：`latest.mn.d 2026-11-30：mnr 524 檔、857 則；近 1 天 155 檔（今日卡有連結 155）`） | ✅ |
| 8 | 2330 `["2026-11-26", 3]`、2317 `["2026-11-30", 5]`、2881 `["2026-11-30", 9]`、6994 `["2026-11-27", 14]`、1101 `["2026-11-24", 1]`；2454、1104 沒有 | 完全相同 | ✅ |
| 9 | 約 +10～15 KB；8084、4804 不在 `latest.stocks` | 847,029 → **859,088**（+12,059，和設計估計逐位元組相同）；8084、4804 不在 | ✅ |
| 11 | 12 檔沒有 `dt`，其他 1,990 檔照舊 | `stocks/` 有 `dt` **1,990** 檔，12 檔全部沒有 `dt`；1470、2073、2235 照舊有 `dt`（12/01） | ✅ |
| 12 | `etfp` 有 `dt` 370 檔 | 370 | ✅ |
| 24 | `mnd=1／3／7` = 155／164／524 | 以 `latest.json` 算 `mna`：155／164／524 | ✅ |
| 25 | `mnd=1` = 今日卡有連結代號 155 | 155（`test_data` 一致性檢查通過） | ✅ |

- export 後再跑全部測試（`logs/iter56_pg_tests_after.log`）：56 個檔，**0 FAIL**；`test_iter56` 的 `test_data` 這次有實際檢查（不再略過）並通過。

## 六、冒煙（8001，內建瀏覽器，1024×800 淺色）

- 背景啟動 `python3 -u -m twstock serve --port 8001 --no-browser`；暫時把 `tw.watch` 設為 `["2330","2317","2454","6994","0050"]`。
- `#/watch`：卡片標題 `近期新訊號、處置／注意、重大訊息`；2330 `重大訊息 3 則（最近 11/26）`、2317 `重大訊息 5 則（最近 11/30）`、6994 `重大訊息 14 則（最近 11/27）`，都接在新訊號標籤之後、前面有全形空白；2454（只有新訊號、沒有 `mnr`）沒有重大訊息字樣；ETF 0050 不在卡片裡；底部說明一行 `重大訊息 = 近 7 天（到 11/30 發言日為止）…本站沒收到的日子不會算入`，逐字和設計相同。
- `#/today/ov`「我的自選」小卡：`近期新訊號 4 檔、即將除權息 2 檔、重大訊息 3 檔 →`（3 = 自選頁有重大訊息的列數）。
- `#/rank/screen?mnd=3`：條件「近 1／3／7 天有重大訊息」在基本面群組、滑過有 title（`公開資訊觀測站的重大訊息…`），符合 **164 檔**；結果欄 `股票、成交額、收盤、漲跌、重大訊息`，第一列 `<td class="num ">11/30<span class="sub2">近 7 天 3 則</span></td>`（沒有漲跌色）。
- `#/rank/screen?nxd=14`：「即將除息」欄 td class 只有 `num`，前 5 列文字顏色都是 `rgb(27, 27, 27)`，不再紅字（D287）。
- `#/stock/8183/chip`（D278 受影響）：頁面 0 處「當沖」；對照 `#/stock/2330/chip` 照舊有「當沖」段。
- 結束：localStorage 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`（`tw.watch` 已清掉）；視窗 `resize_window` preset desktop＋colorScheme light；`pkill -f "twstock serve --port 8001"`，`lsof -iTCP:8001 -sTCP:LISTEN` 沒有輸出；`pgrep -fl "twstock serve"` 只剩 PID 4743。
- 375 寬、深色模式、`#/stock/1589/chip`、`#/stock/1470/chip` 留給 QA（驗收 34～39）。

## 七、和設計的差異

- 無。程式、測試、`?v=` 都照 `03-design.diff` 原樣套用；數字和設計第六節完全相同。
- `docs/iterations/README.md` 第 56 輪那行：在 SA 寫的內容後面補 PG 一段（只動那一行）。

## 八、待 commit 檔案

- 修改：`twstock/export.py`、`site/app.js`、`site/index.html`、`README.md`、`docs/iterations/README.md`。
- 新增：`tests/test_iter56.py`、`docs/iterations/56/`（01-analyst.md、02-pm.md、03-design.md、03-design.diff、04-dev.md）。
- `site/data/`、`logs/` 不在 git 追蹤範圍（`git status` 沒有列出）。

## 九、後續

- 交 QA（`05-qa.md`）：驗收 34～39 的瀏覽器項目（375 寬、深色、1589／1470 籌碼分頁）。
- 週末公告（`mnr[0]` 晚於 `latest.mn.d`、`mna` 取 0）第一個實例預計 12/07 晚上可看到（設計第十節）。
- 沒有 git commit／push。
