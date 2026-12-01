# 第 56 輪 設計（SA）：自選與選股的近期重大訊息（F56-1～F56-4）＋D278 停止交易不輸出當沖＋D287 「即將除息」欄不上色

> 依 `02-pm.md`（驗收 39 條、D280～D287 = A、PM 自行決定 14 點照 PM、舊測試 0 行）。原型在 scratchpad 副本 `r56sa/`（rsync 排除 `.env`、`.git`、`_backups`、`_archive`、`logs`，`git init` 做 baseline）完成；`03-design.diff` 是相對目前專案（HEAD 3863619）的完整改動，在專案根目錄 `git apply --check` 通過（未套用）。
> 本文件只描述資料與畫面，不涉及任何投資判斷。

## 一、守則與實測

- 本輪 **0 個外部請求**（PM 二之三：不需實測）。
- DB：只透過「只允許 SELECT 的 cursor 包裝」（`execute` 先比對 `^\s*SELECT` 且不含 INSERT／UPDATE／DELETE／MERGE／DROP／ALTER／CREATE／EXEC／TRUNCATE）讀取；0 次寫 DB。專案 `site/data/` 只讀；沒有執行 `export`、`collect`、`setup-db`；沒有開伺服器與瀏覽器。
- 執行前 `pgrep -fl twstock`：只有 port 8000 的 `twstock serve`。時間 12/02 00:08 左右，不在排程時段。
- 核對腳本：scratchpad `r56_verify.py`（專案模組只用來連 DB 與執行未改的 `mn_export`、`_load_news`、`news_state`；`mn_recent` 從副本原始碼 exec）。

## 二、改檔與行數（`03-design.diff` 495 行）

| 檔案 | 加 | 減 | 內容 |
|---|---|---|---|
| `twstock/export.py` | 11 | 1 | `mn_recent` 函式 7 行（含後面 2 個空行）、呼叫 1 行、`snapshot` 1 行；D278 改 1 行 |
| `site/app.js` | 9 | 5 | 新增 4 行（`screenRow` `mna`、`SCR_COLS.mn`、`SCREEN_CONDS` `mnd`、`watchToday` `m`）；改 5 行（不上色清單、`renderWatch` 的 `ev`、標題、每列＋底部說明同一行、`watchToday` `ev`） |
| `site/index.html` | 1 | 1 | `app.js?v=940dfe43` → `a18b2718` |
| `README.md` | 2 | 0 | 測試指令 1 行（`test_iter55` 之後）、第 56 輪段落 1 行（第 55 輪段落之後） |
| `docs/iterations/README.md` | 1 | 0 | 第 56 輪一行（寫到設計為止，PG、QA 再補） |
| `tests/test_iter56.py` | 333 | 0 | 新測試 |
| 舊測試 | 0 | 0 | — |

- `app.css`、`stock.js`、`help.js`、`compare.js`、`tools.js`、`docs/dblayout.md`、DDL：0 行。
- 不新增資料表、不改表、不回補。

## 三、程式設計（逐字照 PM 二之一）

### A. `twstock/export.py`

- **A-1** `mn_recent(rows, mn)`：放在 `news_note` 與 `_load_dt` 之間（前後各兩個空行），內容逐字照二之一 A-1。`w = latest.mn.d − 6 日`（ISO 字串比較）；`r[0][0]` = 該檔最新發言日（`mn_rows` 新到舊）；則數 = 列數（含同一時間多則）；0 則不列；`mn` 為 None → `{}`。
- **A-2** `mn_r = mn_recent(mn_rows, mn_latest)` 放在 `mn_export(…)` 呼叫的下一行（`conn.close()` 之前）。
- **A-3** `snapshot[code]` 在 `**({"hl": hl} if hl else {}),`（原行不動，`test_iter21:100`）的下一行加 `**({"mnr": mn_r[code]} if code in mn_r else {}),`。
- **A-4（D278）** `dt_stock` 的 `if not ix:` → `if not ix or d_[-1] < d:`（加註解），下一行 `return None` 與 docstring 不變；股票、ETF 共用，呼叫端 0 行。
- `mn_export`、`news_note`、`_load_news` 一字未改：改前改後原始碼 sha1 前 12 碼相同（`286ed6b76f12`、`94f73dc9fd66`、`21ceb6a626b9`，`test_iter56` 鎖）。`SCREEN_KEYS` 不變。

### B～D. `site/app.js`

- **B 自選頁事件卡**：`ev` 加 `|| s.mnr`；標題 `近期新訊號、處置／注意、重大訊息`；每列在 `hl` 標籤之後插入 `${s.mnr ? `${s.hl ? '　' : ''}<span class="small">重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）</span>` : ''}`；卡片尾 `${ev.some(([, s]) => s.mnr) ? NOTE : ''}`，NOTE 逐字照 B-4（inline `style="margin-top:6px"`）。
- **C 今日頁小卡**：`const m = S.filter(s => s.mnr).length;`；`ev` 陣列最後加 `m && `重大訊息 ${m} 檔``。
- **D 選股**：`screenRow` 在 `nxa` 那行下一行加 `if (x.mnr && App.latest?.mn) x.mna = Math.max(0, Math.round(…))`（先判斷 `x.mnr`）；`SCR_COLS.mn` 放 `nx` 下一行；不上色清單改為 `'pe', 'pb', 'hd', 'nx', 'mn', 'pbp',`（D287 = A）；`SCREEN_CONDS` 的 `mnd` 放 `nxd` 下一行、`pb` 之前，`nxd` 那行一字不動，title 為靜態字串。
- 新程式不含 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`（`?.` 1 處）；`node -e` 載入整個 `app.js` 語法通過（node v14.17.1）。

## 四、`?v=` 新值（`site/index.html`）

| 檔案 | 改前 | 改後 |
|---|---|---|
| `app.js` | `940dfe43` | **`a18b2718`**（副本 `app.js` sha1 前 8 碼） |
| `app.css`、`stock.js`、`tools.js`、`help.js`、`compare.js` | `d1508f41`、`c5d8e024`、`0a050889`、`5c260c9a`、`f7e0bca5` | 不變 |

- `HTML.count("https://") == 2` 不變。

## 五、測試

### 副本實跑

- 套用前（baseline）`test_iter01`～`test_iter55`：55 檔 0 FAIL。
- 套用後 `test_iter01`～`test_iter56`：**56 檔 0 FAIL**（約 80 秒）。二之七列的舊測試（`test_iter20／21／23／27／32／35／42／47／49／52／53／54／55`）全部照原樣通過，沒有遇到二之七以外的失敗。

### `tests/test_iter56.py`（333 行，9 個 test 函式、24 個反證）

| test | 涵蓋驗收 | 方式 |
|---|---|---|
| `test_recent` | 1～3 | `mn_recent` 例子（11/24 算、11/23 不算、12/01 算、同一時間兩則都算、None、空、0 則） |
| `test_snapshot` | 4、5 | `snapshot` 新行緊接 `hl`、呼叫位置、函式位置；三個函式 sha1 與改前相同；`SCREEN_KEYS` 不變 |
| `test_dt` | 10 | `dt_stock`：最後行情 < 當沖日 → None；= 與 > 照舊 |
| `test_watch` | 14～19 | node 執行 `renderWatch`（沿用 `test_iter47` harness）：列順序、有／沒有 `hl` 的全形空白、標題、底部說明一次；ETF 放了 `mnr` 也不出現；沒有 `mnr` 的 fixture 和「把本輪改動還原後」的輸出逐字相同（只換標題） |
| `test_today` | 20、21 | node 執行 `watchToday`（沿用 `test_iter42` harness）：第 6～8 檔也算、ETF 不算、只有重大訊息、0 不顯示 |
| `test_screen` | 22～27 | `screenRow` 的 `mna`（4、0、晚於終點取 0、沒有 `mnr` 無鍵、沒有 `S` 也算、`delete App.latest` 不拋錯）；`SCR_COLS.mn` 輸出與方向；`mnd` 條件逐字、位置在 `nxd` 下一行與 `pb` 之前、`f` 在 1／3／7 的結果、`scrParse('mnd=3')`；不上色清單整段逐字（含 D287 的 `'nx'`） |
| `test_data` | 7、24、25（一致性） | 讀 `site/data/latest.json`；**還沒有 `mnr` 時略過**（PG `export` 之前）；之後檢查今日卡有連結的代號都有 `mnr` 且 `mnr[0] ≥ mn.d`、則數為正整數，並印出檔數／則數 |
| `test_files_words_docs` | 28～31 | `?v=` = sha1、其他 5 個 `?v=` 不變、`https://` 2 個；用詞掃描（含「第 56 輪」或 `mnr` 的行、新標題行、`mn_recent`、`dt_stock` 全文、README 兩行）：禁用詞 ∪ `test_iter55.ADVICE` ∪ {利多、利空、消息面、重要、熱門}，「注意」只允許「處置／注意」與既有 `注意：${esc(r)}`；node 14 語法；README、`docs/iterations/README.md` 行 |
| `test_contrast` | 32 | 24 個反證，全部擋下 |

反證清單（PM 二之十二要求的全部涵蓋，另加 5 個）：7 天寫成 `days=7`；`>=` 改 `>`；0 則也輸出；`mn` 為 None 仍輸出；同一時間多則只算一則；`snapshot` 沒加 `mnr`；改了 `mn_export`；D278 還原成 `if not ix:`；D278 寫成 `<=`；`ev` 篩選拿掉 `s.mnr`；說明沒有 `mnr` 也顯示；有 `hl` 時沒加全形空白；標題沒改；今日小卡拿掉重大訊息；今日小卡只數前 5 檔；`mna` 沒有取 `Math.max(0, …)`；`screenRow` 先讀 `App.latest.mn`；條件 `<` 改 `<=`；沒加 `mnd` 條件；`'mn'` 不在不上色清單；D287 `'nx'` 不在不上色清單；`?v=` 沒更新；用詞（清單任一詞）；新段落寫「注意」。

## 六、驗收實際數字核對（唯讀，2026-12-02 00:10；`latest.json` 12/01 23:21 匯出）

| 驗收 | PM 期望 | SA 核對 | 結果 |
|---|---|---|---|
| 7 | `latest.stocks` 有 `mnr` 524 檔、則數 857；DB 526 檔／860 則 | `mn_recent` 全部 526 檔／860 則（= SQL `speak_date >= 2026-11-24` 的 526／860）；不在 `latest.stocks` 的 4804、8084；**524 檔、857 則** | ✅ |
| 8 | 2330 `["2026-11-26", 3]`、2317 `["2026-11-30", 5]`、2881 `["2026-11-30", 9]`、6994 `["2026-11-27", 14]`、1101 `["2026-11-24", 1]`；2454、1104 沒有 | 完全相同；2454 最新 11/17、1104 最新 11/23 → 沒有 `mnr` | ✅ |
| 9 | `latest.json` 約 +10～15 KB | 依 `latest.json` 的緊湊格式估 **+12,059 位元組**（847,029 → 約 859,088） | ✅ |
| 11 | 12 檔沒有 `dt`、其他 1,990 檔照舊 | 現有 `dt` 2,002 檔中最後行情 < `dt.d` 的 **12 檔**：1589、2867、3426、3454、4130、4804、4987、5371、6747、6806、8084、8183；保留 1,990；1470、2073、2235 最後行情 12/01 = `dt.d`、`r` null，照舊輸出 | ✅ |
| 12 | `etfp` 370 檔不變 | 370 檔有 `dt`，最後行情早於 `dt.d` 的 **0** 檔 | ✅ |
| 24 | `mnd=1／3／7` = 155／164／524；2330 符合 7、不符合 3、1 | 以 `mn.d` 11/30 算 `mna`：**155／164／524**；2330 `mna` = 4 | ✅ |
| 25 | `mnd=1` = 今日卡有連結代號 155 | 今日卡有連結代號 155，且兩個代號集合**完全相同**（11/30 之後沒有週末公告） | ✅ |
| — | 則數前幾名 | 6994 14、2481 12、2889／2887／4178 10（同 PM） | ✅ |

- `mn_export` 重算的 `mn.d` = 2026-11-30，與目前 `latest.json` 的 `mn.d` 相同。
- PG 重跑 `export` 時若 `latest.mn.d` 已換日（12/02 晚排程之後），上列數字要用 PM 二之五的 SQL 重算；`test_data` 會印出當時的檔數、則數與近 1 天檔數。

## 七、和 PM 的差異

1. **新測試 333 行**（PM 估 180～220）：沿用舊 harness，但 `renderWatch` 要做「改前輸出逐字比對」（以 `BEFORE` 字串把本輪改動還原後再執行一次）、`watchToday` 要測第 6 檔以後與 ETF，加上 24 個反證，所以比估計多。程式本身行數與 PM 相同。
2. **`test_data` 讀實際 `latest.json`**（PM 沒有要求）：沒有 `mnr` 時略過，所以 PG `export` 前也通過；資料換日不會讓測試失敗（只檢查一致性、不寫死檔數）。
3. **`docs/iterations/README.md` 那行 SA 寫到「設計」為止**（PM 寫「PG 先寫到 PG 為止」）：照第 55 輪由 SA 先放分析師、PM、設計三段，PG、QA 在同一行後面補自己的部分。
4. `test_files_words_docs` 逐字鎖其他 5 個 `?v=`（`app.css` 等）；之後輪次改這些檔案時，`test_iter56` 的這個斷言會跟 `test_iter52～54` 一樣需要處理（和既有做法一致）。

其餘（函式位置、逐字文字、清單位置、`?v=` 只改 `app.js`）與 PM 二之一相同。

## 八、PG 上線步驟

1. `cd /Users/wudongliang/ClaudeWorkSpace/tw-stock && git apply --check docs/iterations/56/03-design.diff && git apply docs/iterations/56/03-design.diff`。
2. 確認 `shasum site/app.js | cut -c1-8` = `a18b2718`（與 `index.html` 一致）。
3. 全部測試：`for f in tests/test_iter*.py; do python3 "$f" >/dev/null 2>&1 || echo FAIL $f; done` → 0 FAIL（56 檔）。
4. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；避開 17:20～18:00、22:20～23:00。
5. `python3 -m twstock export`（只寫 `site/data/`；本輪不改表，**不需 `backup`**、不寫 DB）。
6. 核對：`python3 tests/test_iter56.py` 的 `test_data` 會印 `mnr` 檔數、則數、近 1 天檔數；與 PM 二之五的 SQL（扣掉不在 `latest.stocks` 的代號）一致；`site/data/stocks/` 的 12 檔（若 `latest.mn.d`／當沖日沒換）沒有 `dt`；`etfp` 有 `dt` 的檔數不變。
7. 在 `docs/iterations/README.md` 第 56 輪那行補 PG 部分，寫 `04-dev.md`。

## 九、需要決定的事項

- 無（本輪 SA 沒有新增 D）。
- 下一個可用 D 編號：**D288**。

## 十、疑慮與備註

- 週末公告：`mnr[0]` 可能晚於 `latest.mn.d`（例如週六），`mna` 取 0、自選卡小字寫「最近 12/05」而說明寫「到 12/04 發言日為止」，PM 二之六已接受此差異；12/07 晚上可看到第一個實例。
- 用詞：diff 的 `+` 行與本文件以禁用詞清單 grep，網站文字、程式註解、README 段落 0 處命中；命中的只有 `test_iter56` 的詞表常數、本文件第五節列出的詞表本身，以及流程固定用語「照建議」（`docs/iterations/README.md` 那行與文末，同前幾輪，不是網站文字）。
- 沒有開預覽伺服器、沒有用瀏覽器（畫面以 node 執行實際函式驗證）；375 寬、深色模式由 QA 在 8001 實測（驗收 34～39）。

## 使用者決定（2026-12-02）：照建議（使用者指示多輪照建議執行）

- 本輪 SA 無新 D；SA 與 PM 的差異（第七節）照 SA。
