# 第 90 輪｜SA：F87-8 歷年股利（`dvy`）、ETF 配息只列日線起點之後、回補上線步驟

- 依據：`90/02-pm.md`（D640～D647 全部 A；舊測試 12 檔 13 行已同意）、`90/01-analyst.md`（D631～D639＝A）。PM 原型 `scratchpad/pm90/pm90-code.diff`。
- 底稿：專案目前 HEAD `5cdc22d`（= `ce56cdf` 之後只多 README 的 Cloudflare 部署說明一段；本輪程式與測試的底稿不變）。工作目錄另有 `docs/iterations/README.md` 第 90 輪一行（主流程維護，未 commit），本 diff **不改**這個檔。
- 本步驟 **0 次外部請求、0 筆資料庫寫入、沒有連資料庫**（資料庫目前因 ODBC 載不到 libssl 連不上，SA 沒有修改任何系統、Homebrew、OpenSSL、ODBC 設定）。專案只新增本檔與 `03-design.diff`。副本：`/private/tmp/claude-501/s/952825342630/scratchpad/sa90/`（`base` = 專案 rsync、`proj` = 套用後）。
- 編號：待決 D648 起；規則 R449 起（本輪 SA 沒有新增規則）；小問題 Q90-13 起。

---

## 一、改動總表（`03-design.diff`，18 檔）

| 檔 | 改動 | 行數 |
|---|---|---|
| `twstock/export.py` | `etf_dividends` 略過日線起點之前（D632）；新函式 `div_years`；`export_all` 加 `ev_from`、股票 `dvy` 一行、ETF `E["dvy"]` 兩行 | +26 |
| `site/stock.js` | 新函式 `dvyHTML`（放在 `dvSumHTML` 之後、「第 40 輪 F40-3」註解之前）；個股頁插入 1 行（`dvSumHTML` 那行之後、`data.nx` 那行之前） | +22 |
| `site/index.html` | `stock.js?v=46f99baf` → `stock.js?v=79a1d97a` | ±1 |
| `README.md` | `events` 指令說明句尾加一句；測試清單加 `test_iter90`；「第 88 輪選股與頁頭小項」之後加「第 90 輪歷年股利」一段 | +2／±1 |
| `twstock/__main__.py` | `events` 說明行尾加「第 90 輪起歷年股利也用舊年度…」 | ±1 |
| 舊測試 12 檔 | 見第五節（正好 +13／-13） | ±13 |
| `tests/test_iter90.py` | 新增 | +297 |

- 程式合計 +48 行新增（export 26＋stock.js 22），加 3 行字面修改；在上限 770 內。測試 297 行，在 580 內。
- 不改：`divHTML`、`dvSumHTML`、`etf_export`、`dividends`、`_price_events`、`div_screen`、`etf_div_row`、`app.css`、`app.js`、`help.js`、`tools.js`、`compare.js`、資料表、`latest.json`／`screen.json` 欄位。
- `docs/dblayout.md`：表結構不變，不改（Q90-4 結論：筆數 1,707／1,224 是舊值，表結構規則只管新表、改表；回補後的筆數由 PG 記在 `04-dev.md`，不在本 diff）。

### 與 PM 原型的差異

| 處 | PM 原型 | 本設計 | 原因 |
|---|---|---|---|
| `dvyHTML` 補年迴圈上限 | `y <= ly` | `y <= Math.max(ly, Y.y.at(-1)[0])`（行尾註解「D648：事件日晚於資料日的年份也列出」） | 跨年那幾天若除權息事件先收、行情還沒收（資料日仍在去年），`Y.y` 第一年就晚於 `ly` 時 `rows` 是空陣列，`rows.at(-1)[3]` 會丟例外，整個個股頁後段（試算連結以外的 nx、比較連結）不會出現。待決 D648 |
| README、`__main__.py` | PM 交 SA 定字 | 見第一節 | — |
| `stock.js?v=` | `b4348768` | `79a1d97a` | 上一列多 1 行 |
| 其他 | — | 與原型逐字相同 | — |

---

## 二、函式的輸入輸出

### 2-1 `etf_dividends(d_, c, events, gx=())`（只加 2 行）
- 輸入不變：`d_` 日線日期（舊到新，非空）、`c` 原始收盤、`events` = `[(除息日, 除息前收盤, 參考價, 配息)]`、`gx` 推測調整日。
- 輸出不變的格式；新增規則：`d < d_[0]` 的事件不列（回補的舊年度只進 `dvy`）。`d_[0] <= d` 但當天沒有行情（停牌）→ 照舊只列不算（沒有 `f`、`n`、`x`）。
- `etf_export` 原始碼不變（sha1 鎖不需改），`d_` 一定非空（`zip(*rows)` 在空行情時本來就不會走到這裡）。

### 2-2 `div_years(official) -> list`
- 輸入：一檔全部官方事件 `[{"d": date, "t": 類型, "src": 來源, "k": rights_kind, "a": (權值＋息值, 現金股利, 每仟股配股)}]`（股票 = `events[code]`；ETF 由呼叫端轉成 `t="息"`、`src="etf"`、`a=(None, 配息, None)`）。
- 輸出：`[[年, 現金, 配股, 次數], …]` 或第 5 欄 `權值＋息值`（只在現金為 `None` 時），依年份舊到新；沒有任何列 → `[]`。
- 規則（與 PM 2-2 表相同）：只收「息」「權息」，以及「權」且（`stock_div > 0` 或 來源 `TWT49U` 且 `k` 為 `s`、`sc`）；「減」「面」與只有現增的「權」不列。次數只數「息」「權息」。現金每筆 `round(…, 4)` 後加、合計 `round(…, 4)`；年內有一筆 `div_cash` NULL → 整年 `None`，第 5 欄為那些列 `div_total` 合計（6 位）。配股：上市 `s`/`sc` 的「權」「權息」→ `None`；其他加 `stock_div`（2 位）。上市／上櫃依每一筆的 `src`。

### 2-3 `export_all` 接線
| 位置 | 程式 | 輸出 |
|---|---|---|
| 載入 `events` 迴圈之後、`_load_margin` 之前 | `ev_from = min((e["d"] for x in events.values() for e in x), default=latest_date)` | `price_events` 全部列的最小日期（不多查資料庫） |
| 股票：`"dv": dividends(...)` 那行之後另起一行 | `**({"dvy": {"f": str(ev_from), "y": dvy}} if (dvy := div_years(events.get(code, []))) else {}),` | `stocks/{代號}.json` 的 `dvy`；空的不輸出鍵 |
| ETF：`E["dt"]` 那段之後、`_write(p, E)` 之前 | `if dvy := div_years([{…} for d, _, _, x in eev.get(code, ())]):` ＋ `E["dvy"] = {"f": str(ev_from), "y": dvy}` | `etfp/{代號}.json` 的 `dvy`（放在最後） |

### 2-4 `dvyHTML(Y, etf) -> string`（`site/stock.js`）
- 輸入：`Y` = `dvy`（`{f, y}`），`etf` 布林；另讀 `App.latest.date`。用到 `dfmt`、`fmt`、`md`、`noteHTML`。
- 輸出：一個 `<section class="sec card">`：標題「歷年股利／歷年配息」→（連續年數 2 年以上才有）`div.small.val-note` → 表格（新到舊，`tr.dvy-r`，第 6 列起 `display:none`）→（超過 5 列才有）`button#dvyMore`「顯示全部 N 年」→ `noteHTML(短句, 全文)`。文字與 PM 2-4 逐字表相同。
- 插入：`if (dvh && data.dvy) { dvh.closest('section').insertAdjacentHTML('afterend', dvyHTML(data.dvy, E)); $('#dvyMore')?.addEventListener('click', …顯示全部列、移除按鈕) }`。

---

## 三、sha1 與版號
- `site/stock.js`：HEAD `46f99baf643b…` → 改後 `79a1d97afc2f0328e2530a1996114c7884f1eed3` → `?v=79a1d97a`。`app.js`、`app.css`、`tools.js`、`help.js`、`compare.js` 不變。

---

## 四、驗證（副本）

| 項目 | 結果 |
|---|---|
| 專案工作目錄 `git apply --check docs/iterations/90/03-design.diff` | OK |
| 往返：`base` 副本 `git apply` 後與 `proj` 逐檔相同（`site/data` 以外） | 相同 |
| 全部測試（`proj`，88 檔，`DB_SERVER=127.0.0.1,9`） | **0 FAIL** |
| `test_iter90` 反證 | 42 項都擋下 |
| `test_iter90.test_data`（D646） | 目前 `site/data` 沒有 `dvy` → 印「還沒有 dvy…只核對 ETF dv 起點」，ETF 376 檔 `dv` 都在日線起點之後；`latest.json`、`screen.json` 沒有 `dvy` |
| D646 有 `dvy` 時的路徑 | 另一份副本依 `dv` 造 1,672 檔 `dvy` → 通過；再把 2330 今年次數改成 0 → 擋下（`r[3] >= dv 次數`）。副本已刪 |
| R443 腳本自測 | `base/site/data` 對 `proj/site/data`（相同檔案）→ 通過、回傳 0 |

### 畫面（8001，副本 `sa90/site2`，7 檔用 PM 造假 `dvy`）
| 檢視 | 結果 |
|---|---|
| 桌機深色 2330 | 卡片在「股利與填息」卡正下方；「2021 起每年都有現金股利（6 年）」、5 列＋「顯示全部 6 年」；按下後 6 列、按鈕消失；頁寬 1024 不橫向捲動 |
| 手機 375 淺色 9933 | 「連續 3 年有現金股利（2024 起）」；2026「至 12/17」、現金「--」、配股「有」兩個滑過說明逐字；2023 補「0｜--｜0」；表寬 309 = 容器 309、頁寬 375 |
| 桌機深色 00940（ETF） | 在「配息與填息」卡正下方；「連續 3 年有配息（2024 起）」；表頭 3 欄（沒有配股） |
| 2881 | 1 列、沒有連續年數、沒有按鈕 |

結束：清掉 `127.0.0.1:8001` 的 localStorage、視窗重設 desktop＋light、關分頁；8001 用自己記下的 PID（`ps -p` 確認是自己的 `http.server 8001`）停止。8000、8002、8003 都沒有用。

---

## 五、舊測試逐行對照（12 檔，+13／-13，與 PM 第四節相同）

| 檔：行 | 改前 | 改後 |
|---|---|---|
| `test_iter36.py:68` | `    # 除息日不在行情（停牌）：只列，不算` | `    # 第 90 輪 D632：除息日在日線起點之前（回補的舊年度）→ 不列（只進歷年表 dvy）` |
| `test_iter36.py:69` | `…[(D("2026-06-30"), 15.0, 14.0, 1.0)]) == [{"d": "2026-06-30", "t": "息", "c": 1.0, "p": 15.0, "r": 14.0}]` | `…[(D("2026-06-30"), 15.0, 14.0, 1.0)]) == []` |
| `test_iter56.py:261` | `("stock.js", "46f99baf")` | `("stock.js", "79a1d97a")` |
| `test_iter57.py:139` | 同上 | 同上 |
| `test_iter60.py:190` | 同上 | 同上 |
| `test_iter64.py:173` | `"stock.js?v=46f99baf"` | `"stock.js?v=79a1d97a"` |
| `test_iter65.py:247` | 同上 | 同上 |
| `test_iter67.py:21` | `"stock.js": "46f99baf"` | `"stock.js": "79a1d97a"` |
| `test_iter68.py:22` | 同上 | 同上 |
| `test_iter70.py:27` | 同上 | 同上 |
| `test_iter71.py:25` | 同上 | 同上 |
| `test_iter72.py:29` | 同上 | 同上 |
| `test_iter73.py:28` | 同上 | 同上 |

- `git diff --numstat` 實數：`test_iter36` 2／2，其餘 11 檔各 1／1 → 12 檔 +13／-13，沒有超出。其他鎖（`divHTML`、`etf_export` sha1、`dv` 行字面、`noteHTML` 字面數、ETF 行不得有「殖利率」、`test_iter63` 的 `n < 2`）不需改，全部測試已驗。

---

## 六、新測試 `tests/test_iter90.py`（297 行）

| 函式 | 內容 | 驗收 |
|---|---|---|
| `check_years` | 11 組 `div_years` 案例：季配每筆 4 位、現金 0 算 1 次、上市權息（null＋第 5 欄）、上市權息＋同年息、上櫃權息、上櫃現增不列／純配股、上市 `c`／分類不明不列、`s` 列 `[年, 0, None, 0]`、減／面、跨年、空、轉上市、ETF | 7～10 |
| `check_etf` | 起點之前不列；起點當天照算（`f`、`n`）；日線範圍內停牌只列不算 | 6 |
| `check_wire` | 從原始碼取出股票那行、ETF 兩行、`ev_from` 那行實際執行；位置（`dv` 後、`E["dt"]` 後 `_write` 前、`events` 迴圈後）；`"dvy"` 在 `export.py` 只出現 2 次 | 11～13 |
| `check_card` | node 跑 `dvyHTML` 8 組：起每年 6 年、中斷年、今年 0 次、1 年、上市 null（兩個滑過說明）、純配股、ETF、D648；整張卡片用正規式逐段比對（標題、連續年數、表頭、每列年份／隱藏／「至 12/17」／各欄、按鈕、短句、全文）；`dvyHTML` 不含 `n < 2`（R448） | 14～20 |
| `check_insert` | node 模擬插入那行：插在 section 之後、ETF 也插、沒有 `dvy` 不插、按下展開全部並移除按鈕、沒有按鈕時不出錯；行序在 `dvSumHTML` 之後、`data.nx` 之前 | 14、16 |
| `check_files`／`check_docs`／`check_words` | `stock.js?v=` = sha1 前 8 碼；README 測試行、第 90 輪段落（6 個關鍵字）、`events` 說明、`__main__.py`、`docs/iterations/README.md` 有「- 第 90 輪（」一行；新增文字（含本檔）無禁用詞 | 3、22、33 |
| `test_data`（D646） | 只讀 `site/data`：`latest`／`screen` 沒有 `dvy`；ETF `dv` 都 ≥ `prices.d[0]`；有 `dvy` 時：年份遞增、≥ `f` 年、欄數規則、ETF 不會 null、次數 ≥ 同年 `dv` 息＋權息、`dv` 的年份都在 `dvy`、有除息就有 `dvy`、`f` 全站同一個；沒有 `dvy` 時印出略過原因。不連資料庫，`DB_SERVER=127.0.0.1,9` 下照常執行 | 29、32 |
| `test_contrast` | 42 項反證（PM 第六節 6 項全含，另加 36 項） | 23 |

- PM 反證「每筆不四捨五入」改為「金額沒有取 4 位」：`round(r[1] + cash, 4)`（累加時才取 4 位）和每筆先取 4 位只在第 5 位剛好是 5 的時候不同，浮點數下幾乎是等價突變，擋不下也不代表錯（Q90-13）。
- 注意：`check_docs` 讀工作目錄的 `docs/iterations/README.md`「- 第 90 輪（」一行（主流程已加、未 commit）；這行若被移除，`test_iter90` 會失敗。

---

## 七、回補與上線步驟（PG 照做；沿用 PM 第七節，SA 補上「先匯出到 scratchpad 再比對」）

前提：每晚收集由使用者手動執行；`collect` 預設會匯出，回補沒全部完成、核對沒通過前**不要跑 collect、export 到 `site/data`、也不要部署 `site/`**（R446）。資料庫要先恢復（ODBC／OpenSSL 由使用者自己處理）。以下 `<S>` = PG 自己的 scratchpad 路徑。

SA 的調整：匯出 `site/data` 前，先用同一份程式把匯出寫到 scratchpad（只改 `export.SITE_DATA_DIR`，匯出本身只有 SELECT、沒有寫資料庫），比對通過後才正式匯出。這樣 ⑥～⑧ 任一步停止時，`site/data` 完全沒動，網站也不會出現只補一半的歷年表；比對的兩次匯出在同一天、同一份程式，只差資料庫多了回補的事件。

```sh
# 匯出到 scratchpad（<DIR> 換成實際路徑；在專案根目錄執行）
python3 -u -c "import pathlib, twstock.export as e; e.SITE_DATA_DIR = pathlib.Path('<DIR>'); print(round(e.export_all(), 1), '秒')"
```

| 步驟 | 內容 | 核對／停止條件 |
|---|---|---|
| ① | `pgrep -fl twstock` 確認沒有 collect／history／catchup／export／events 在跑（`serve` 是使用者的，不動） | 有就等，不停別人的程式 |
| ② | `git apply docs/iterations/90/03-design.diff`；`shasum site/stock.js` 前 8 碼 `79a1d97a`；全部測試 88 檔 0 FAIL | 有 FAIL 停 |
| ③ | 唯讀記下 SQL ①、⑦（回補前基準） | 連不上資料庫就停，回報 |
| ③a | 新程式匯出到 `<S>/pre90/new`（回補前）；`python3 -u <S>/r443.py <S>/pre90/new site/data --subset` | 預期 `stocks`、`etfp` 除 `dvy` 外 0 檔不同（D632 對現有資料 0 差異）；`latest`／`screen` 只有 `status` 不同。若目前 `site/data` 不是同一個資料日的匯出，會多出其他差異 → 記入 `04-dev.md`，**以 ③a 的匯出當基準**繼續 |
| ④ | **問使用者同意寫入**後 `python3 -u -m twstock backup` | backup 失敗停 |
| ⑤ | 先跑最後一段：`python3 -u -m twstock events --start 2025-07-06 --end 2025-10-29`（4 次請求） | SQL ②～⑥（該段區間）；S1～S6、S8 任一成立就停 |
| ⑥ | 其餘 9 段，每段一個指令（各 4 次請求；`CHUNK_DAYS` = 183，每段正好 1 個區間）：`2021-01-01 2021-07-02`、`2021-07-03 2022-01-01`、`2022-01-02 2022-07-03`、`2022-07-04 2023-01-02`、`2023-01-03 2023-07-04`、`2023-07-05 2024-01-03`、`2024-01-04 2024-07-04`、`2024-07-05 2025-01-03`、`2025-01-04 2025-07-05` | 每段後跑 SQL ②～⑥；`FetchError`（0 筆寫入）→ 同一指令重跑；同一段 2 次重跑仍失敗就停（D645） |
| ⑦ | SQL ⑦（與 ③ 相同）、⑧（逐年總表） | S7、S9 |
| ⑧ | 新程式匯出到 `<S>/post90`；`python3 -u <S>/r443.py <S>/pre90/new <S>/post90` | 不通過（回傳 1）就停，`site/data` 不動 |
| ⑨ | 正式 `python3 -u -m twstock export`，記耗時（基準 38.0 秒；> 45 秒記入 `04-dev.md`，不擋）、`stocks/`、`etfp/` 大小；`python3 -u <S>/r443.py <S>/post90 site/data --subset` | 預期 0 檔不同（`dvy` 也應相同；腳本把 `dvy` 去掉後比，另外用 `test_iter90` 的 `test_data` 核對 `dvy`）；全部測試 0 FAIL（`test_data` 這次會印「核對 N 檔 dvy；資料起日 2021-…」） |
| ⑩ | 8001 看 2330、9933、3114、2881、0056、00940（驗收 25～32） | 用完關 8001 |

- backup 時機：④ 一次；⑤～⑦ 跨到另一天或中間有人跑過收集，續跑前再 backup 一次，③a 也要重做（基準換成當天）。不還原、不刪備份。
- 回復：程式 `git apply -R docs/iterations/90/03-design.diff`。回補的事件留在資料庫（只影響 `dvy`；舊程式匯出時 ETF `dv` 會多出舊年度列，所以**回補後不可只退程式不退資料**：若要退程式，要先由使用者決定是否用 ④ 的備份還原）。

### 7-1 核對 SQL（唯讀；與 PM 7-1 相同）

```sql
-- ① 回補前基準（記下）
SELECT (SELECT COUNT(*) FROM price_events), (SELECT COUNT(*) FROM etf_events),
       (SELECT MIN(event_date) FROM price_events), (SELECT MIN(event_date) FROM etf_events);

-- ② 該段股票事件：來源 × 類型筆數、NULL 數（? = 段起、段迄）
SELECT source, event_type, COUNT(*) AS n,
       SUM(CASE WHEN div_cash IS NULL THEN 1 ELSE 0 END) AS cash_null,
       SUM(CASE WHEN div_total IS NULL THEN 1 ELSE 0 END) AS total_null,
       SUM(CASE WHEN div_ref IS NULL THEN 1 ELSE 0 END) AS ref_null
FROM price_events WHERE event_date BETWEEN ? AND ? GROUP BY source, event_type ORDER BY source, event_type;

-- ③ 該段 ETF
SELECT COUNT(*), COUNT(DISTINCT etf_id), SUM(CASE WHEN div_cash IS NULL THEN 1 ELSE 0 END),
       SUM(CASE WHEN div_cash <= 0 THEN 1 ELSE 0 END)
FROM etf_events WHERE event_date BETWEEN ? AND ?;

-- ④ 該段股票數
SELECT COUNT(*), COUNT(DISTINCT stock_id) FROM price_events WHERE event_date BETWEEN ? AND ?;

-- ⑤ 該段「權」「權息」能否分類（div_ref NULL 比例）
SELECT COUNT(*), SUM(CASE WHEN div_ref IS NULL THEN 1 ELSE 0 END)
FROM price_events WHERE event_date BETWEEN ? AND ? AND event_type IN (N'權', N'權息');

-- ⑥ 同一檔同一天多筆配息（全期）
SELECT COUNT(*) FROM (SELECT stock_id, event_date FROM price_events
  WHERE event_type IN (N'息', N'權息', N'權') GROUP BY stock_id, event_date HAVING COUNT(*) > 1) x;

-- ⑦ 既有列不變（回補前後各跑一次，結果要相同）
SELECT COUNT(*), SUM(CAST(prev_close AS float)), SUM(CAST(ref_price AS float)), SUM(CAST(ISNULL(div_cash, 0) AS float))
FROM price_events WHERE event_date >= '2025-10-30';
SELECT COUNT(*), SUM(CAST(prev_close AS float)), SUM(CAST(div_cash AS float)) FROM etf_events WHERE event_date >= '2025-10-30';

-- ⑧ 逐年總表
SELECT YEAR(event_date), event_type, source, COUNT(*) FROM price_events GROUP BY YEAR(event_date), event_type, source ORDER BY 1, 3, 2;
SELECT YEAR(event_date), COUNT(*), COUNT(DISTINCT etf_id), SUM(CASE WHEN div_cash IS NULL THEN 1 ELSE 0 END) FROM etf_events GROUP BY YEAR(event_date) ORDER BY 1;
```

### 7-2 停止條件（與 PM 7-2 相同；任一成立就停止後續段落與匯出，回報使用者）

| # | 條件 |
|---|---|
| S1 | 某段 `TWT49U` 或 `TPEX_EX` 的「息」= 0 筆（多半是舊年度欄名不同，`parse_events_all` 靜默回 `[]`，Q90-1） |
| S2 | 某段 `etf_events` = 0 筆 |
| S3 | `etf_events.div_cash` NULL > 0（匯出 `float(cash)` 會中斷，Q90-2） |
| S4 | `TWT49U` 的「息」`div_cash` NULL > 0，或 `TPEX_EX` 任一類型 `div_cash` NULL > 0 |
| S5 | 該段「權」「權息」`div_ref` NULL 比例 > 10% |
| S6 | 某段 `price_events` > 1,700 筆或 `etf_events` > 900 筆 |
| S7 | 全期回補後 `price_events` 增加 > 9,500 或 < 5,000；`etf_events` 增加 > 4,000 |
| S8 | SQL ⑥ > 0 |
| S9 | SQL ⑦ 前後不同 |

### 7-3 R443 比對腳本（全文；SA 已存 `/private/tmp/claude-501/s/952825342630/scratchpad/sa90/r443.py`，PG 複製到自己的 scratchpad 用）

```python
"""第 90 輪 R443 比對（唯讀）：回補前的匯出（PRE）和回補後的匯出（NEW）除了 dvy 之外要逐檔相同。
用法：python3 -u r443.py <A：基準資料夾> <B：比對資料夾> [--subset]
--subset：B 可以多出 A 沒有的檔（例如專案 site/data 留有已下市代號的舊檔），只比 A 有的檔。
回傳 0 = 通過；1 = 有差異（印出前 10 個代號與不同的鍵）。只讀檔案，不連資料庫、不發請求。
"""
import json
import sys
from pathlib import Path

PRE, NEW, SUB = Path(sys.argv[1]), Path(sys.argv[2]), "--subset" in sys.argv[3:]
load = lambda p: json.loads(p.read_text(encoding="utf-8"))
ok = True
for sub in ("stocks", "etfp"):
    a, c = ({p.name for p in (d / sub).glob("*.json")} for d in (PRE, NEW))
    if a != c and not (SUB and a <= c):
        ok = False
        print(f"{sub} 檔名不同：只在回補前 {sorted(a - c)[:10]}，只在回補後 {sorted(c - a)[:10]}")
    bad, dvy = [], 0
    for n in sorted(a & c):
        x, y = load(PRE / sub / n), load(NEW / sub / n)
        x.pop("dvy", None)                                   # 回補前若已有 dvy（PG 先用新程式匯出過）也一併略過
        dvy += "dvy" in y
        y.pop("dvy", None)
        if x != y:
            bad.append((n[:-5], sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))))
    ok = ok and not bad
    print(f"{sub}：{len(a & c):,} 檔，有 dvy {dvy:,} 檔，除 dvy 外不同 {len(bad)} 檔 {bad[:10]}")
for n in ("latest.json", "screen.json"):
    x, y = load(PRE / n), load(NEW / n)
    diff = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
    print(f"{n}：不同的鍵 {diff}（只有 status 算通過）")
    ok = ok and set(diff) <= {"status"} and "dvy" not in json.dumps(y, ensure_ascii=False)
print("R443 通過" if ok else "R443 不通過：停止，不部署，回報使用者")
sys.exit(0 if ok else 1)
```

- 通過條件同 PM 7-3：`stocks`、`etfp` 除 `dvy` 外 0 檔不同（含 `prices`、`ev`、`dv`、`capchg`、`pf`、`epf`）；`latest.json`、`screen.json` 只有 `status` 可以不同。
- ⑧ 的有 `dvy` 檔數預期：股票約 1,700～1,900、ETF 約 300 以上（回補前股票 1,458、ETF 223，PM 第五節）；等資料庫恢復後由 PG 核對實數。

---

## 八、驗收對照（PM 第九節 34 項）

| # | 設計對應 | 副本狀態 |
|---|---|---|
| 1 | `export.py` 只有 2-1、2-2、2-3 的 5 處 | ✅（export.py 5 個 hunk，`etf_export` 等不變） |
| 2 | `stock.js` 只多 `dvyHTML` 與 1 行插入 | ✅ |
| 3 | `index.html` 只有 `stock.js?v=79a1d97a` | ✅（`check_files`） |
| 4 | 舊測試 12 檔 +13／-13 | ✅（第五節） |
| 5 | 全部 88 檔 0 FAIL | ✅ |
| 6～10 | `check_etf`、`check_years` | ✅ |
| 11～13 | `check_wire` | ✅ |
| 14～20 | `check_card`、`check_insert`、畫面 | ✅ |
| 21 | 375 不橫向捲動、深淺色 | ✅（第四節畫面） |
| 22 | `check_words`（含本檔） | ✅ |
| 23 | 反證 42 項 | ✅ |
| 24 | 程式 +48、測試 297＋13 | ✅ |
| 25～32 | 回補與匯出 | ⏳ 等資料庫恢復後由 PG（第七節） |
| 33 | README、`__main__.py` | ✅（`docs/iterations/README.md` 由主流程維護） |
| 34 | 只用 8001，用記下的 PID 停止；沒有 pkill／killall | ✅（SA 這一步） |

---

## 九、待決事項（D648 起）

| 編號 | 題目 | A | B | 傾向 |
|---|---|---|---|---|
| **D648** | 除權息事件的年份晚於資料日年份（跨年時事件先收、行情還沒收） | 列到 `max(資料日年份, 最後一筆年份)`（本 diff 已採用，+0 行，只改迴圈上限） | 照 PM 原型列到資料日年份（這種情況卡片會丟例外，個股頁後段的 nx、比較連結不出現） | **A 傾向**：只改一個運算式；有反證「只列到資料日年份」 |
| **D649** | 匯出順序 | 先匯出到 scratchpad、比對通過才正式匯出到 `site/data`（第七節 ③a、⑧、⑨） | 照 PM：直接匯出到 `site/data` 再和回補前的檔比 | **A 傾向**：停止時 `site/data` 不動；比對的兩次匯出同一天、同一份程式，差異只來自回補；多 2 次匯出（各約 38 秒、0 請求、0 寫入） |

## 十、小問題（Q90-13 起，不擴大範圍）

- **Q90-13**：PM 反證「每筆不四捨五入」在累加時仍取 4 位的寫法下近乎等價（只在第 5 位剛好是 5 時不同），改用「金額沒有取 4 位」；每筆先取 4 位的必要性只在這種邊界才看得出來。
- **Q90-14**：`docs/dblayout.md` 的 `price_events` 1,707、`etf_events` 1,224 筆數是舊值（Q90-4）；本輪不改，回補後實數記在 `04-dev.md`。
- **Q90-15**：`test_iter90.check_docs` 依賴工作目錄 `docs/iterations/README.md` 的第 90 輪一行（目前未 commit）；主流程 commit 時一併納入即可。

## 十一、交接
- diff：`docs/iterations/90/03-design.diff`（專案工作目錄 `git apply --check` OK）。
- 副本：`/private/tmp/claude-501/s/952825342630/scratchpad/sa90/proj`（已套用）；`base`（未套用）；R443 腳本 `sa90/r443.py`；畫面資料 `sa90/site2`。
- 本步驟：0 次外部請求、0 筆資料庫寫入、沒有連資料庫；沒有 commit／push／stash／checkout／reset；8001 已停，8000、8002、8003 沒有用。

## 決定（2026-12-17，使用者）
- D648＝A、D649＝A。
