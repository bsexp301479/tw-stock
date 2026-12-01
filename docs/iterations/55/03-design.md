# 第 55 輪 設計（SA）：個股當沖比率

> 依 `02-pm.md`（驗收 68 條、D269～D271 = A、PM 自行決定 24 點照 PM）。原型在 scratchpad 副本（沒有 `.env`，`DB_SERVER=127.0.0.1,9`）完成；`03-design.diff` 是相對目前專案的完整改動。
> 本文件只描述資料與畫面，不涉及任何投資判斷。

## 一、第 55 輪實測

- 時間：2026-12-01（二）22:51:00（避開 22:30 前後 20 分鐘）。先 `pgrep -fl twstock`：只有 `twstock serve`（port 8000 的網站，不是收集），沒有 collect／history 在跑。
- 方式：`python3 -u -I` 執行 scratchpad 的 `sa55/bin/f55.py`，一律經 `twstock.fetch.request`（`isolated=True`、不重試；程式從原型副本載入，沒有 `.env`，`DB_SERVER=127.0.0.1,9`）。原始回應存 `sa55/r55/`，不寫 DB。
- **`request_count` 前後差 = 3**（≤ 4，驗收 1）。3 次都是 HTTP 200、`application/json`，都能 `json.loads`（沒有 A-1 丁）。

| 次 | 請求 | 結果 |
|---|---|---|
| 1 | 上市 `TWTB4U` `date=20261201` | `stat OK`、`date 20261201`、2 張表，明細 1,253 列（股票 1,004、ETF 247、其他 2）、合計 1 列；欄位和二之二 B 相同 |
| 2 | 上櫃 `intraday/stat` `date=2026/11/29`（週日） | `stat ok`、`date 20261129`、2 張表、兩表都是 6 欄 0 列 |
| 3 | 上櫃 `intraday/stat` `date=2026/12/01` | `stat ok`、`date 20261201`、2 張表，明細 855 列（股票 738、ETF 117）、合計 1 列；欄位和上市相同（合計值帶 `%`） |

- 用原型的 `parse_daytrade` 解析第 1、3 次：明細股數合計 = 官方合計（上市 3,751,397,000 股、29.76%；上櫃 442,305,000 股、27.36%），`n_rows` = 明細列數；註記列上市 14、上櫃 8；0 股列上市 83、上櫃 126。第 2 次 → `([], None)`。

### Q55-1（T 日版和重抓版的差異）

- 和分析師 `an55/twse_1201.json`（12/01 晚上的 T 日版）逐列比較：列數 1,253 = 1,253，代號集合相同，股數、金額、註記不同的列 **0**，合計 6 欄完全相同。→ A-1 **甲**，繼續。
- **限制**：PM 二之三 A 排的第 1 次是 **12/03（四）22:50 以後**（12/01 的 T+2 已過）。這次是 SA 任務指定的「現在重抓」，和 T 日版是**同一晚**的資料，只能說明「同一晚兩次抓取結果穩定」，**不能回答 T+2 最終版和 T 日版差多少**；A-1 丙（差 5% 以上）也還沒辦法排除。D260 = A 的 `dt_fix` 照做（官方明說 T+2 為準）。剩下 1 次請求額度，見 D275。

### Q55-2（公布時間）

- 20:50～21:20 的時段已過，沒有實測。只知道 22:51 時上市、上櫃 12/01 都已有資料（A-1 辛／壬無法判定）。上線後第一週照第四節看 22:30 那次是否都抓到（驗收 68）。

### Q55-3（上櫃週日）

- `ok`＋0 列、`date` 是查詢日、兩表各 6 欄（上市週日是明細 3 欄＋合計 null，兩站不同）。→ A-1 **己**：照 B 節「尚無資料」處理；原型因為「沒有資料列時不檢查欄位」，兩種寫法都回 `([], None)`。

### > 100% 檢查（A-1 癸、Q55-4 旁證）

- 唯讀 SELECT（`daily_prices`、`etf_daily` 的 12/01 成交股數；只有 SELECT，沒有寫入）÷ 第 1、3 次的明細當沖股數：
  - 上市：有本站成交量 1,250 檔（股票 1,003、ETF 247），**> 100% 0 檔**；最高 2468 85.55%、2413 76.40%、6614 73.34%；2330 28.33%。
  - 上櫃：849 檔（股票 734、ETF 115），**> 100% 0 檔**；最高 6212 99.75%、00785B 95.91%、2064 94.86%；5347 46.97%。
- → 沒有 A-1 癸。上櫃最高接近 100%（R119 的小量情況），畫面照輸出。注意：這是 T 日版的數字，最終版要等 12/03 之後。

### A-1 對應

| # | 是否發生 |
|---|---|
| 甲 | 是（同一晚資料，見限制） |
| 乙、丙 | 無法判定（需要 T+2 之後的資料，D275） |
| 丁、戊 | 否 |
| 己 | 是（第 2 次） |
| 庚 | 否 |
| 辛、壬 | 無法判定（時段已過） |
| 癸 | 否（T 日版） |
| 子 | 否（3 次） |

## 二、改檔與行數

`03-design.diff`：1694 行、29 個檔。專案根目錄 `git apply --check docs/iterations/55/03-design.diff` 通過；另把未改副本複製一份後 `git apply`，和原型副本 `diff -rq`（排除 `__pycache__`、`site/data`）0 差異。

| 檔案 | ＋ | − | 說明 |
|---|---:|---:|---|
| `twstock/collectors/daily.py` | 140 | 4 | 解析、抓取、寫入、`dt_final`、`collect_daytrade`；`DT` 鍵 |
| `twstock/health.py` | 40 | 2 | `SPECS` 兩鍵、`t2_day`、`dt_state`、`dt_line` |
| `twstock/collectors/catchup.py` | 18 | 4 | `dt_fix` 計畫鍵與執行 |
| `twstock/collectors/history.py` | 1 | 0 | `SECONDS_PER_KEY` |
| `twstock/__main__.py` | 3 | 2 | 用法行、choices |
| `twstock/db.py` | 54 | 0 | 3 張表＋索引、setup-db 訊息 |
| `twstock/export.py` | 67 | 1 | `_load_dt`、`dt_stock`、`dt_note` 與串接 |
| `site/app.js` | 22 | 4 | 排行、選股、今日頁一行 |
| `site/stock.js` | 14 | 0 | 籌碼分頁「當沖」段、`dtBars` |
| `site/help.js` | 1 | 0 | 辭典 `dtr` |
| `site/index.html` | 3 | 3 | `?v=` |
| 程式小計 | 363 | 20 | 上限約 770 |
| `tests/test_iter55.py` | 555 | 0 | 上限約 580 |
| `tests/fixtures/*.json`（4 個） | 4 | 0 | 每個檔都是單行 JSON |
| 舊測試（10 個檔） | 31 | 18 | 見第六節，全部在 D269、D270 同意範圍內 |
| `README.md` | 2 | 0 | 第 55 輪一行＋測試清單一行 |
| `docs/iterations/README.md` | 1 | 0 | 第 55 輪一行 |
| `docs/dblayout.md` | 77 | 2 | 見第三節 F |

## 三、程式設計與 DDL

### A. 解析與抓取（`daily.py`）

- `DT_FIELDS`（明細 6 欄）、`DT_TOTAL`（合計 6 欄，比對前去掉 `%`）是官方欄名常數，只出現在這裡。`DT_COLS = ("dt_volume", "buy_value", "sell_value")`。
- `parse_daytrade(data, d, market) -> (detail, total)`：
  1. `stat` 含「參數」→ `SchemaError("當沖（{market}）格式不符：…")`（R123，驗收 7）。
  2. `stat.lower() != "ok"`、`date != d`、兩張表都沒有資料列 → `([], None)`（週日 3 欄＋null 不檢查欄位，驗收 5、6）。
  3. 有資料列時：表少於 2 張、明細欄位不同、合計欄位不同、合計不是 1 列 → `SchemaError`，訊息帶表數與欄位（前 200 字）。
  4. 明細：股數、金額任一無法解析的列略過（驗收 9）；註記非空白 → 1（上市 `Y`、上櫃 `＊`）；0 股列保留。
  5. 合計：`vol_pct` 等去掉 `%` 轉數字；`n_rows` = 明細列數（含 ETF、其他證券、0 股列）。
- `fetch_daytrade`：上市 `GET {TWSE}/dayTrading/TWTB4U`、上櫃 `POST {TPEX}/intraday/stat`，參數照驗收 10；一律經 `fetch.request`。

### B. 寫入（`daily.py`）

- `merge_daytrade(cursor, trade_date, rows, kind, market)`：`kind` = `stock`／`etf` 對應 `day_trades`／`etf_day_trades`。先刪「同一天、同市場（`stocks`／`etfs.market_type`）、這次沒有的代號」，再 MERGE（`WHEN MATCHED` 更新 4 欄與 `updated_at`；`WHEN NOT MATCHED` 新增）。只寫 `stocks`／`etfs` 已有的代號（JOIN）。
- `merge_daytrade_market(...)`：一天一市場一列，全部欄位覆寫；`fetched_on` 由 Python 傳台灣日期（不用 `GETDATE()`）。
- `collect_daytrade(d, market, cache, today=None, fix=False)`：
  - 股票（`is_valid_stock_code`）與 ETF（`is_etf_code`）分流；`2887I`、`912000` 等兩者都不是，不寫、不印（驗收 11）。
  - 沒有股票列 → 回 0，不寫、不刪；`fix` 時印 `ℹ️  當沖重抓 … 官方這次沒有資料，保留原本的數字`（驗收 12、29）。
  - 明細股數合計（含 ETF 與略過列）≠ 官方合計 → 印 ⚠️ 那行，照存（驗收 13）。
  - 在同一個 `_save` 交易內：讀 `market_holidays`（每次執行快取一次）→ `dt_final` → 個股表 → ETF 表 → 合計表。
  - `fix` 時印 `🔁 當沖重抓 {d} 上市：股票 N 筆、ETF M 筆，最終版／參考值`。
  - 回傳股票筆數（驗收 12）。
- `_collect_key`：`dataset == DT` → `collect_daytrade(d, market, cache)`；同市場行情 0 筆時略過的 tuple 加 `DT`（驗收 16）。
- `DAY_KEYS`：`qfii.TPEx` 之後、`breadth.TWSE` 之前插入 `dt.TWSE`、`dt.TPEx`；`DATASET_KEYS["dt"]`；`"dt"` 不在 `ALL_DATASETS`（驗收 18）。

### C. 最終版判定（`daily.dt_final`、`health.t2_day`）

- `t2_day(d, closed)` = `trading_days(d+1, d+30, closed)[1]`（跳過週末與 `market_holidays`）。
- `dt_final(d, market, today, closed, cur)`：`today > T2` → 1；`today < T2` → 0；`today == T2` → `day_trade_market` 已有同市場 `T2` 那天的列才 1（官方當晚已公布 T2 的資料，代表 D 的最終版也出來了）。

### D. `dt_fix`（`catchup.py`）

- `make_plan(..., dt=None)`：`plan["dt_fix"] = [(d, mk) for d in days for mk in ("TWSE", "TPEx") if dt and d in dt[mk] and fin == 0 and (fetched_on < today or (T2(d) == today and today in dt[mk]))]`。放在 `if not days` 之前、以單獨一行指派（`plan` 字典字面不動，見第七節）。
- `plan_is_empty` 加 `or plan.get("dt_fix")`；`plan_for_date` 不加鍵。
- `execute_plan`：在 `by_date` 迴圈之後、`futures` 之前；每個 `(d, mk)` 用 `_guard(f"dt_fix.{mk}", …)`，某市場第一次失敗就把該市場放進 `failed`，其餘日子不再送請求；錯誤不列入 `undated_errors`、不通知。
- 有寫入（回傳 > 0）的次數 > 0 才設 `undated["dt_fix"] = {"on": 今天, "n": 次數}`；`changed` 多一行 `or bool(undated["dt_fix"]["n"])`。
- `_run_locked`：`dt = health.dt_state(cur, start)`，表不存在時傳 `dt=None`（0 請求，驗收 20）。

### E. `check`（`health.py`）

- `SPECS`：`dt.TWSE`「上市當沖」800、`dt.TPEx`「上櫃當沖」550（股票檔數）；`_MARKET_SQL["dt"]` 數 `day_trades`。
- `dt_state(cur, since)` → `(表是否存在, {市場: {日期: (fin, fetched_on, n_rows)}})`，catch-up 與 check 共用。
- `dt_line`：四種情況逐字照二之一 F；參考值段 = 評估範圍內 `fin = 0` 的日子聯集（舊到新）；`T2(D)` 早於今天仍是 0 的另加 `；⚠️ 已過 T+2 仍是參考值：…`。只顯示，不影響回傳碼。

### F. DDL（`db.py`，`etf_sbl` 之後；和 PM 二之二 C 相同）

```sql
IF OBJECT_ID('day_trades') IS NULL
CREATE TABLE day_trades (
    id             BIGINT IDENTITY(1,1) PRIMARY KEY,
    stock_id       INT           NOT NULL REFERENCES stocks(stock_id),
    trade_date     DATE          NOT NULL,
    dt_volume      BIGINT        NOT NULL,   -- 當沖成交股數（股）
    buy_value      BIGINT        NOT NULL,   -- 當沖買方成交金額（元）
    sell_value     BIGINT        NOT NULL,   -- 當沖賣方成交金額（元）
    no_sell_first  BIT           NOT NULL DEFAULT 0,   -- 暫停先賣後買（官方註記）
    created_at     DATETIME      NOT NULL DEFAULT GETDATE(),
    updated_at     DATETIME      NOT NULL DEFAULT GETDATE(),
    CONSTRAINT UQ_day_trades UNIQUE (stock_id, trade_date)
);
-- etf_day_trades：同上，stock_id 改 etf_id REFERENCES etfs(etf_id)，UQ_etf_day_trades (etf_id, trade_date)
IF OBJECT_ID('day_trade_market') IS NULL
CREATE TABLE day_trade_market (
    id          INT IDENTITY(1,1) PRIMARY KEY,
    trade_date  DATE          NOT NULL,
    market      NVARCHAR(10)  NOT NULL CHECK (market IN ('TWSE','TPEx')),
    dt_volume   BIGINT        NOT NULL,
    vol_pct     DECIMAL(5,2)  NOT NULL,
    buy_value   BIGINT        NOT NULL,
    buy_pct     DECIMAL(5,2)  NOT NULL,
    sell_value  BIGINT        NOT NULL,
    sell_pct    DECIMAL(5,2)  NOT NULL,
    n_rows      INT           NOT NULL,
    fetched_on  DATE          NOT NULL,
    fin         BIT           NOT NULL DEFAULT 0,
    created_at  DATETIME      NOT NULL DEFAULT GETDATE(),
    updated_at  DATETIME      NOT NULL DEFAULT GETDATE(),
    CONSTRAINT UQ_day_trade_market UNIQUE (trade_date, market)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='IX_day_trades_date') CREATE INDEX IX_day_trades_date ON day_trades(trade_date);
```

- setup-db 訊息另起一行 `day_trades、etf_day_trades、day_trade_market（第 55 輪）、`，`test_iter52:169`、`test_iter53:178` 照過。
- `docs/dblayout.md`：檔頭補一句第 55 輪依 DDL 補寫；單位一行加「當沖為股、元」；總覽 3 列（筆數寫 PM 估計的「約」數）；外鍵樹在 `stocks`、`etfs` 下各加一支；3 個小節（欄位表、UNIQUE、外鍵、索引）。PK 名稱是系統產生的，寫「setup-db 後依 `sys.indexes` 填」，由 PG 步驟 3 補（驗收 67）。

### G. 匯出（`export.py`）

- `_load_dt(cur, since)`：表不存在 → `None`；否則 `({市場: (最新當沖日, fin, vol_pct)}, {代號: {日期: (股數, 買方, 賣方, 註記)}})`，股票與 ETF 用 UNION 一次讀（since = 最新行情日前 60 天）。
- `dt_stock(d_, v, rows, top)`：`dd` = 行情日期中 ≤ 該市場最新當沖日的最後 20 個；`rr[i] = round(股數 ÷ 成交股數 × 100, 2)`，沒有當沖列、成交 0 或 None → null；`r5`、`r20` = 有比例日子的合計相除（D271 = A），`n5`、`n20` = 天數；當天不在名單 → `r` null、沒有 `v`、`b`、`s`、`ns`；`b`、`s` 億元 2 位；`ns` 只有 1 時輸出；`fin` 取該市場的 `day_trade_market.fin`。
- 個股：`**({"dt": dts} if (dts := …) else {})`；ETF：呼叫端 `E["dt"] = edt`（`etf_export` 不動，雜湊不變，驗收 44）。
- `screen.json`：`SCREEN_KEYS` 另起一行加 `dtr`、`dtr20`、`dtl`（最後兩個仍是 `roe`、`dr`）；head 加 `dtd`。
- `latest.json`：`dt = {市場: {d, vp, fin}}`。
- `dt_note`：📌 一行逐字照二之一 F，放在 `news_note` 之後；有比例 > 100% 的代號時加 ⚠️ 段。

### H. 網站

- `stock.js`：`dtBars(rr)` 自繪 SVG（`viewBox 0 0 100 34`、高度 `min(v,100) × 0.32`，縱軸固定 0～100%，null 不畫，`var(--text2)`）；`chipSec('當沖', dtNote, dtCards, dtChart, dtFoot)` 放在借券賣出之後、主動 ETF 持有（`acHTML`）之前；卡片不上漲跌色。文字逐字照二之一 A。
- `app.js`：`RANKS` 加 `dtr`；`RANK_GROUPS[1][1].push('dtr')`；`RANK_FILTER.dtr = x => isNum(x.dtl) && x.dtl >= 1000`；`RANK_COLS.dtr`；`SCR_COLS` 3 欄；不上色清單在 `'vr', ` 之後加 3 欄；頁尾 `DT_RANK_NOTE(S)`；`SCREEN_CONDS` 在 `vr` 之後加 `dtr`（opts 20／40／60，預設 40）；今日頁 `dtLine(L)`。
- `help.js`：`dt` 條目之後加 `dtr` 條目（逐字照二之一 E）。
- `index.html`：見第八節。

### I. CLI、history

- `__main__.py`：用法行照二之二 I；`history --only` choices 為 `…, "insti", "dt", "index", …`。
- `history.py`：`SECONDS_PER_KEY` 加 `"dt.TWSE": 4`、`"dt.TPEx": 3.2`。`history --only dt` 走既有的 `collect_for_date` 流程；寫入時已過 T+2 的日子 `dt_final` 直接給 1。

## 四、新測試（`tests/test_iter55.py`，555 行）與反證

- 不連網、不連 DB。解析用 4 個 fixture；收集用 `test_iter03` 的假世界（第六節 D269 加的 `_dt` 路由）外加 `DtWorld`／`DtCursor`（`day_trade_market` 假表、記錄 SQL）；畫面用 node 執行函式或比對字串；helper 沿用 `test_iter53`。
- 測試：`test_fixture`（驗收 2）、`test_parse`（3～9）、`test_collect`（10～17）、`test_final`（19）、`test_plan`（20～25，含二之二 F 例題 1～3、休市日執行、T+2 當天官方未公布、電腦 3 天沒開、範圍外、`plan_is_empty`、`plan_for_date`）、`test_world`（26～30，假世界跑 catch-up）、`test_history_cli_ddl`（31～33）、`test_line`（34～37）、`test_export`（38～48）、`test_screen_and_docs`（49～58）、`test_words`（57）、`test_contrast`。
- fixture 產生方法（驗收 2）：`twtb4u_mini.json`、`tpex_dt_mini.json` 由分析師 `twse_1127.json`、`tpex_1127b.json` 在文字層整列刪除；驗證方式是「原始檔去掉被刪的列字串後 == fixture」，並 `json.loads` 確認只差刪掉的列。上市留 12 列（`0050`、`0053`、`0057`、`00406A`、`1101`、`1201`、`1233`、`2330`、`2376`、`2603`、`2887I`、`912000`：股票、ETF、`Y` 註記、0 股列、略過代號），上櫃留 10 列（`006201`、`00679B`、`00734B`、`00950B`、`1240`、`3540`、`4735`、`5347`、`6488`、`8299`：股票、ETF 含英文字尾、`＊` 註記、0 股列）。`twtb4u_sunday.json`、`tpex_dt_error.json` 原樣複製。
- 反證 24 個，全部擋下：MERGE 拿掉 `WHEN MATCHED`、不刪新版沒有的列、官方 0 列時也刪、週日回應當格式不符、`參數輸入錯誤` 當尚無資料、`fin` 只看日期不看 T+2 列、`dt_fix` 排了 `fin = 1` 的日子、同一晚重複排前 1 個交易日、`plan_is_empty` 不看 `dt_fix`、`dt_fix` 進 `undated_errors`、`changed` 那行拿掉、失敗後同市場繼續、比例分母用張、`r5` 改成每日平均、不在名單輸出 0、📌 比例超過 100% 不列、排行不設 1,000 張門檻、排行欄位上色、今日頁 `fin = 1` 也寫參考值、卡片上漲跌色、長條縱軸隨最大值縮放、`plan_for_date` 加了 `dt_fix`、ETF 的 `dt` 寫進 `etf_export`、用詞（清單中的任一詞）。涵蓋二之十二要求的全部項目。
- 全部測試：`test_iter01`～`test_iter55` 在原型副本 0 FAIL（`runall.sh`，逐檔 `python3 -u`）。

## 五、驗收 68 條對照

| # | 狀態 | 由哪裡驗證 |
|---|---|---|
| 1 | ✅（3 次；Q55-1 只有同一晚的比較，T+2 版待 D275） | 第一節 |
| 2 | ✅ | `test_fixture`＋第四節方法 |
| 3～9 | ✅ | `test_parse`（7：上櫃錯誤 fixture；8：少一欄、換順序、合計欄位不同、合計 2 列、只有 1 張表） |
| 10～13 | ✅ | `test_collect`（請求參數、分流與略過代號、回傳值、⚠️ 162,922,000 那行） |
| 14～15 | ✅ | `test_collect`（SQL 記錄：`WHEN MATCHED`、DELETE 條件含日期與市場；另一市場、其他日子不動）＋反證 |
| 16～18 | ✅ | `test_world`、`test_collect`、`test_history_cli_ddl` |
| 19 | ✅ | `test_final`（含 12/25 休市跳過） |
| 20～25 | ✅ | `test_plan`（例題 1～3 與另 3 個例題） |
| 26～30 | ✅ | `test_world`（假世界 catch-up；失敗訊息、`failed`、`undated`、`changed`、ℹ️、🔁 逐字） |
| 31～33 | ✅ | `test_history_cli_ddl`；`test_iter05`、`11`、`52`、`54` 照過 |
| 34～37 | ✅ | `test_line` |
| 38～48 | ✅ | `test_export`；`test_iter40/46/47/48` 雜湊、`test_iter50`、`51` 的 📌 段照過 |
| 49～56 | ✅ | `test_screen_and_docs`（node 執行 `dtBars`、`dtLine`、`scrParse`、排行過濾）；預覽 8002 目視 1 張截圖 |
| 57 | ✅ | `test_words`；本文件與 diff 另以 grep 掃描（第十一節） |
| 58 | ✅ | `test_screen_and_docs` |
| 59 | ✅（原型） | 第六節；PG 套用後再跑 |
| 60～68 | ⏳ PG／QA | 上線後實際資料；66 的旁證見第一節 |

## 六、舊測試逐行改前改後（行號是目前專案檔案）

### D269（收集必要；同意範圍：`test_iter03` 5 處、`test_iter51:230`）

1. `tests/test_iter03.py:107` 之後新增（成為 :108）：
   - 改後：`          "dt.TWSE": Row(1000), "dt.TPEx": Row(730),                                                    # 第 55 輪`
2. `tests/test_iter03.py:368`：
   - 改前：`          "MI_QFIIS", "insti/qfii")                                 # 第 29 輪：外資及陸資持股（上市、上櫃）`
   - 改後：`          "MI_QFIIS", "insti/qfii",                                 # 第 29 輪：外資及陸資持股（上市、上櫃）`＋新增 `          "TWTB4U", "intraday/stat")                                # 第 55 輪：當沖（上市、上櫃）`
3. `tests/test_iter03.py:425`：
   - 改前：`                        ("MI_QFIIS", self._qfii), ("insti/qfii", self._qfii)):`
   - 改後：`                        ("MI_QFIIS", self._qfii), ("insti/qfii", self._qfii), ("TWTB4U", self._dt), ("intraday/stat", self._dt)):`
4. `tests/test_iter03.py:560` 之後（實際插在 :561 的空行之後，讓方法之間維持一個空行）新增 11 行：
   ```python
       def _dt(self, form):
           """第 55 輪：TWTB4U（上市，GET date=YYYYMMDD）、intraday/stat（上櫃，POST date=YYYY/MM/DD）；[合計, 明細]，尚未公布 = 兩表都 0 列。"""
           d = self._date(form)
           twse = "/" not in form["date"]
           ep = "TWTB4U" if twse else "intraday/stat"
           codes = [] if self._no(ep, form) else (TWSE_CODES + TWSE_ETFS + OTHERS if twse else TPEX_CODES + TPEX_ETFS)
           rows = [[c, "名", "", "1,000", "10,000", "10,000"] for c in codes]
           total = [[f"{1000 * len(codes):,}", "30.00%", "1", "50.00%", "1", "50.00%"]] if codes else []
           return Resp({"stat": "OK" if twse else "ok", "date": f"{d:%Y%m%d}",
                        "tables": [{"fields": daily.DT_TOTAL, "data": total}, {"fields": daily.DT_FIELDS, "data": rows}]})

   ```
5. `tests/test_iter03.py:620`：
   - 改前：`        elif table in ("daily_prices", "stock_fundamentals", "institutional_trades", "margin_trades", "sbl_trades", "foreign_holdings"):`
   - 改後：`        elif table in ("daily_prices", "stock_fundamentals", "institutional_trades", "margin_trades", "sbl_trades", "foreign_holdings", "day_trades"):`
   `:622`：
   - 改前：`                    "sbl_trades": "sbl", "foreign_holdings": "qfii"}[table]`
   - 改後：`                    "sbl_trades": "sbl", "foreign_holdings": "qfii", "day_trades": "dt"}[table]`
6. `tests/test_iter51.py:230`：
   - 改前：`    assert hashlib.sha1(keys.encode()).hexdigest()[:12] == "a4d473ff047f"`
   - 改後：`    assert hashlib.sha1(keys.encode()).hexdigest()[:12] == "c54f0e018817"`

`test_iter03` 合計 ＋17／−4（PM 估 ＋25／−4；`_dt` 用既有的 `_date`、`_no` 與代號清單，比預估短）。

### D270（辭典；同意範圍 13 行）

7. `tests/test_iter45.py:30`：
   - 改前：`    sec = re.sub(r"^\| (adj|issuer) \|.*\|$", lambda m, n=re.findall(r"^\| (?:adj|tr) \|.*\|$", (ROOT / "docs" / "iterations" / "47" / "02-pm.md").read_text(encoding="utf-8"), re.M): n[0] if m.group(1) == "adj" else m.group(0) + "\n" + n[1], PM[PM.index("## 二之一"):PM.index("## 二之二")], flags=re.M)   # 第 47 輪 D153：adj 改用 47/02-pm.md、etf 組加 tr`
   - 改後：`    sec = re.sub(r"^\| (adj|issuer|dt) \|.*\|$", lambda m, n=re.findall(r"^\| (?:adj|tr) \|.*\|$", (ROOT / "docs" / "iterations" / "47" / "02-pm.md").read_text(encoding="utf-8"), re.M), t=re.findall(r"^\| dtr \|.*\|$", (ROOT / "docs" / "iterations" / "55" / "02-pm.md").read_text(encoding="utf-8"), re.M): n[0] if m.group(1) == "adj" else m.group(0) + "\n" + (n[1] if m.group(1) == "issuer" else t[0]), PM[PM.index("## 二之一"):PM.index("## 二之二")], flags=re.M)   # 第 47 輪 D153：adj 改用 47/02-pm.md、etf 組加 tr；第 55 輪 D270：chip 組 dt 之後加 dtr`
8. `tests/test_iter45.py:49`：`sum(len(g[2]) for g in H) != 42` → `!= 43`（其餘字不變）。
9. `tests/test_iter45.py:57`：`if len(links) != 24 or not all(ok(u) for u in links):` → `if len(links) != 25 or not all(ok(u) for u in links):`
10. `tests/test_iter45.py:122`：`and html.count('class="help-t') == 42 and html.count(' on"') == (h == "#/help/vr")):` → `== 43`（其餘字不變）。
11. `tests/test_iter47.py:345`：`… and o[1].count('class="help-t') == 42` → `== 43`（其餘字不變）。
12. `tests/test_iter48.py:301`：`    assert "help.js?v=a5a5a7e8" in HTML and HTML.count("https://") == 2` → `help.js?v=5c260c9a`
13. `tests/test_iter48.py:359`：`'<script src="help.js?v=a5a5a7e8" defer></script>\n<script src="compare.js'` → `help.js?v=5c260c9a`
14. `tests/test_iter49.py:261`：`    for s in ("help.js?v=a5a5a7e8",):` → `("help.js?v=5c260c9a",)`
15. `tests/test_iter50.py:376`：`    for s in ("tools.js?v=0a050889", "help.js?v=a5a5a7e8"):` → `help.js?v=5c260c9a`
16. `tests/test_iter51.py:501`：同 15。
17. `tests/test_iter52.py:509`：`    for s in ("app.css?v=d1508f41", "tools.js?v=0a050889", "help.js?v=a5a5a7e8", "compare.js?v=f7e0bca5"):` → `help.js?v=5c260c9a`
18. `tests/test_iter53.py:531`：同 17。
19. `tests/test_iter54.py:408`：同 17。

逐檔：`test_iter03` ＋17／−4、`test_iter45` 4 行、`test_iter47` 1 行、`test_iter48` 2 行、`test_iter49`／`50`／`52`／`53`／`54` 各 1 行、`test_iter51` 2 行（:230 雜湊、:501 版本）。全部在 D269、D270 同意的行內；沒有其他舊測試失敗或被改。

## 七、和 PM 的差異（逐點理由）

1. **`RANK_GROUPS` 用另起一行 `RANK_GROUPS[1][1].push('dtr')`**，不改字面：`test_iter12:88` 逐字鎖住 `RANK_GROUPS` 的字面，直接插入會失敗；結果（`dtr` 在價量群組最後）相同。
2. **`screen.json` 三鍵放在 `**osc_stats(…)` 之前**：`test_iter18`、`test_iter35` 要求 screen dict 以 `**osc_stats(…)}` 結尾。`SCREEN_KEYS` 的順序照 PM（另起一行，最後兩個仍是 `roe`、`dr`）。
3. **`plan["dt_fix"]` 單獨一行指派**（不寫進 `plan` 字典字面）：`test_iter40` 鎖住 `make_plan` 的字典字面；行為相同，而且放在 `if not days` 之前（範圍為空時也有這個鍵）。
4. **排行頁尾 `DT_RANK_NOTE` 放在 p+／p− 那行之後**：`test_iter50:231` 鎖住 `DV_LINE` 與 `NOTE` 相鄰。文字逐字照二之一 B。
5. **`DT_RANK_NOTE` 寫成 `function`**（不是 `const` 箭頭函式）：測試 helper `_grab` 以函式宣告擷取全文，`const` 會擷取不完整。
6. **`dtBars` 的 `<svg>` 加 inline style**（`display:block;width:100%;height:48px;margin:4px 0 2px`）：`.spark` 沒有對應的高度規則，沒有 style 時 SVG 依 `viewBox` 比例撐滿寬度、高度過大；不改 `app.css`（PM 要求 `app.css` 的 `?v=` 不變）。
7. **成交 0 或 None 時 `t` 也是 null**（PM 只寫 `r`）：卡片小字依 `t == null` 顯示「這天沒有成交」，和「不是當沖標的」分開。
8. **`undated["dt_fix"]["n"]` 只算有寫入的次數**：官方回 0 列（ℹ️）不算，否則 `changed` 會因沒有新資料而變 True、觸發不必要的 export。
9. **fixture 選列**：PM 寫「明細 10～14 列」，上市留 12、上櫃留 10；列出代號見第四節。
10. **`test_iter03` 行數 ＋17／−4**（PM 估 ＋25／−4），位置 4 實際在 :561 之後（:560 之後是方法間的空行），內容相同。
11. **`dt_line` 參考值段照 PM 字面取聯集**，已過 T+2 的日子會同時出現在「參考值（未到 T+2）」與 ⚠️ 段（見 D273）。

## 八、`?v=` 新值（`site/index.html`）

| 檔 | 改前 | 改後 |
|---|---|---|
| `app.js` | `02e5d541` | `940dfe43` |
| `stock.js` | `37bbca9b` | `c5d8e024` |
| `help.js` | `a5a5a7e8` | `5c260c9a` |
| `app.css`、`tools.js`、`compare.js` | 不變 | 不變 |

`HTML.count("https://") == 2` 不變。`test_iter51:230` 新雜湊 `c54f0e018817`。

## 九、PG 上線步驟

> **使用者確認第一節實測結果與 D272 起的待決事項後才開始。** 步驟 0～3 在同一個空檔做完（避開 17:30、19:30、21:45、22:30 前後各 20 分鐘）：套用後、`setup-db` 前，排程的 catch-up 會因為 `day_trades` 不存在而失敗。

| 步驟 | 指令 | 預期 |
|---|---|---|
| 0 | `pgrep -fl twstock`；看時間 | 沒有輸出 |
| 1 | 專案根目錄 `git apply --check docs/iterations/55/03-design.diff` → `git apply docs/iterations/55/03-design.diff`；`python3 -u tests/test_iter01.py` … `test_iter55.py` 全部 | 0 失敗；有失敗就停下回報 |
| 2 | `python3 -u -m twstock backup` | 記下檔名、大小、驗證結果 |
| 3 | `python3 -u -m twstock setup-db`；唯讀查 `sys.indexes`、`sys.foreign_keys` | 3 張表＋`IX_day_trades_date`；PK 名稱填進 `dblayout.md` |
| 4 | `python3 -u -m twstock collect --catch-up 2>&1 \| tee logs/dt_first_55.log` | 當沖請求：官方已公布（約 21:20 後）→ `by_date` 10 天 × 2 = 20 次、`dt_fix` 0 次；尚未公布 → 20 次（今天 2 次回 0 列，`ℹ️ 官方尚無資料`）；休市日 → 20 次 |
| 5 | 立刻再跑一次 `collect --catch-up` | 已公布 → `dt_fix` 2 次（前 2 個交易日 × 2 市場，兩行 🔁 … 最終版）、`by_date` 0；尚未公布 → `by_date` 今天 2 次、`dt_fix` 0；休市日 → 0 次（D272 = A 時，休市日的 `fetched_on` 早於今天，若評估範圍內有 `fin = 0` 的日子會再抓，見 D272） |
| 6 | **停下，向使用者說明並取得同意**：`history --start 2025-10-30 --only dt`，約 508 次請求、約 31 分鐘、覆蓋寫入、步驟 2 的備份檔名 | 使用者同意才做 |
| 7 | `python3 -u -m twstock history --start 2025-10-30 --only dt 2>&1 \| tee logs/dt_history_55.log` | 中途停止記下停的日子回報，接續前再問 |
| 8 | `python3 -u -m twstock export` | 📌 當沖一行；沒有 ⚠️ 比例 > 100% 段 |
| 9 | `python3 -u -m twstock check`；唯讀 SELECT 核對（驗收 60～68） | `當沖最新：上市 …、上櫃 …`；SPECS 兩列 ✅ |
| 10 | 全部測試再跑一次 | 0 失敗 |

## 十、待決事項（D272 起；預設都是 A）

### D272 休市日執行時 `dt_fix` 是否也重抓
- **A**：照 PM 字面：`fetched_on < today` 就排。週末、連假每晚第一次執行會把評估範圍內還不是最終版的日子再抓一次（通常 2～4 次請求），結果不變（`fin` 仍是 0）。
- **B**：改成「`fetched_on` 之後有新的交易日」才排（`trading_days(fetched_on+1, today)` 非空），休市日 0 次。程式約 ＋1 行、測試改「休市日」例題。
- **預設 A**：照 PM 已定的規格，請求量小；B 省下週末的請求，但多一個條件要測。

### D273 `check` 參考值段是否排除已過 T+2 的日子
- **A**：照 PM 字面（聯集）：已過 T+2 仍是 0 的日子同時出現在「參考值（未到 T+2）」與「⚠️ 已過 T+2 仍是參考值」。
- **B**：參考值段只列 `T2(D) ≥ 今天` 的日子，已過的只在 ⚠️ 段。改 1 行與 `test_line` 1 個期望值。
- **預設 A**：照 PM 字面；B 的文字較精確（「未到 T+2」不會列出已過的日子）。

### D274 T+2 當天第一次執行時官方還沒公布
- 現象：T+2 當晚 21:45 那次若官方尚未公布 T+2 的資料，`dt_final` 給 0，D 要到隔天晚上才變最終版；隔天白天執行 `check` 會看到 ⚠️。22:30 那次會因「今天就是 T+2 而且已有今天的列」再排一次，通常同一晚就補上。
- **A**：維持（22:30 那次補上；只有兩次都沒公布時才晚一晚）。
- **B**：`check` 的 ⚠️ 段改成 `T2(D)` 早於「昨天」才列。
- **預設 A**：只影響顯示，且有 22:30 那次。

### D275 Q55-1 需要 T+2 之後再比一次
- 這次只拿到同一晚的重抓（第一節），T+2 最終版和 T 日版的差異還不知道；剩 1 次請求額度。
- **A**：12/03（四）22:50 以後，由 PG 或 QA 經 `fetch.request` 送 1 次上市 `date=20261201`，和 `an55/twse_1201.json` 照同樣方法比較；遇 A-1 丙就停下回報 PM，PG 不往下做步驟 6 之後。
- **B**：不另發請求；上線後由 `dt_fix` 重抓的 🔁 那行與 DB 唯讀比對（`day_trades` 12/01 被覆寫後和 T 日版檔案比較）。
- **預設 A**：在寫 DB 之前就知道丙會不會發生；B 不多發請求，但要上線後才知道。

## 十一、疑慮與備註

- 原型只用 fixture 與假世界，SQL 沒有對真實 SQL Server 執行過；PG 步驟 3～5 是第一次實際執行。`merge_daytrade` 的 DELETE 依 `stocks`／`etfs.market_type` 限定市場（兩表都有這欄，`CHECK IN ('TWSE','TPEx')`）。
- 上市 `n_rows` 含 `2887I`、`912000` 等略過列，`check` 的 `（N 筆）` 是 `day_trade_market.n_rows`（官方明細列數），和 `day_trades` 的股票列數不同；SPECS 門檻用 `day_trades` 的股票檔數。
- 預覽（8002）：個股籌碼分頁、處置股顯示「--」、排行（50 列、欄位、頁尾）、選股 `dtr=40`、今日頁一行都正常，截圖 1 張；結束後伺服器已停、localStorage 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`、視窗 preset desktop。
- 用詞：新增與改寫的文字（diff 的 `+` 行、本文件）以禁用詞清單 grep，本文件 0 處命中；diff 的 + 行只命中官方原始回應 fixture、測試的禁用詞清單本身與 DT_FIELDS／DT_TOTAL 常數（「借券賣出」例外）。官方欄位原名只出現在 `daily.py` 的 `DT_FIELDS`／`DT_TOTAL` 常數與本文件、測試的程式碼格式中。
- `check` 的 SPECS 門檻 800／550：12/01 實測股票 1,004／738 檔，在門檻之上。

## 使用者決定（2026-12-01）

- D272 = A（休市日也重抓，照 PM）。
- D273 = A（check 參考值段照 PM 取聯集）。
- D274 = A（T+2 當晚 21:45 未公布時維持，由 22:30 補上）。
- D275 = A（12/03 22:50 之後由 PG 或 QA 送 1 次上市 12/01 比較 Q55-1，遇丙就停下回報）。
- SA 與 PM 的差異（第七節）照 SA 接受；舊測試改動已核對都在 D269、D270 同意範圍內。
