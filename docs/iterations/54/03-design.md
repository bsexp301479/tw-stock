# 第 54 輪｜System Analyst：設計（重大訊息補漏收）

- 撰寫日期：2026-11-30（週一）深夜；實測於 11/30 23:26（台北時間，避開排程時段；`pgrep -fl twstock` 只有 `serve`）。
- 依據：`54/01-analyst.md`（F54-1～F54-6、R109～R116、Q54-1～Q54-8）、`54/02-pm.md`（二之一逐字規格、二之二資料契約、驗收 50 條；D243～D252 全 A；PM 自行決定 22 點照 PM；D249 同意改 `test_iter53` 5 行）。
- 產出：本檔＋`54/03-design.diff`（977 行；在專案根目錄 `git apply --check docs/iterations/54/03-design.diff` 已通過，沒有真的套用）。
- 結論：**實測沒有觸發停止條件**（結果甲，第一節）；照 PM 規格做完原型。舊測試只改 D249 同意的 5 行。
- **一個和 PM 預期不同的地方（第 1-6 節、D253）**：`collect_runs` 只有 11/30 那一筆有重大訊息紀錄（發言日 11/29），11/27 的列是第 53 輪 D238 = A 專用指令寫的、沒有執行紀錄。所以 catch-up 的起點是 **11/29**，第一次 catch-up 依日期補抓是 **0 次**（不是 PM 寫的 1 次 11/28），11/28（週六）的發言要靠 `history` 補。
- 做法：
  - `rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs` 把專案複製到 scratchpad `sa54/proj/`（**沒有 `.env`**；跑測試時另外設 `DB_SERVER=127.0.0.1,9`，就算有程式誤連也連不到資料庫），另留未改的 `sa54/orig/` 產生 diff。
  - diff 用 `diff -u --label a/… --label b/…` 逐檔產生（新檔對 `/dev/null`）。另把 `orig/` 複製成 `sa54/c/` 後 `git apply`，和 `proj/` 逐檔相同（`diff -rq` 沒有輸出），在 `c/` 跑 `test_iter03`、`43`、`52`、`53`、`54` 都通過。
  - 改前 `tests/test_iter01～53` 全過；改後 `test_iter01～54` **54 個檔全過**（`for f in tests/test_iter*.py; do python3 -u $f …` 沒有 FAIL）。
  - 資料庫：只有唯讀 SELECT（`material_news` 每市場每發言日筆數；`collect_runs` 最近 200 筆與休市日，存成 scratchpad 的 pickle 後用原型的純函式 `load_state`、`make_plan` 推算 catch-up 會排哪些日子）。
  - 外部請求：**實際送出 2 次**（`fetch.request_count()` 前後差 = 2），全部經 `twstock.fetch.request("POST", …, json=…, isolated=True)`；原始回應只在 scratchpad `sa54/r54/`。
  - 沒有開瀏覽器預覽（畫面只改 3 行文字，`test_iter53` 的 node 測試已逐字驗證卡片 HTML）。8000 沒碰。
  - 專案目錄只新增本檔與 `03-design.diff`。

---

## 一、第 54 輪實測（D252）

### 1-1 請求紀錄

| 次 | 時間 | 請求 | 結果 |
|---|---|---|---|
| 1 | 23:26:01 | `POST https://mops.twse.com.tw/mops/api/t05st02`，`json={"year": "114", "month": "12", "day": "01"}`（一年前的週一） | HTTP 200、`application/json;charset=UTF-8`、55,331 bytes、`code=200`、`message=查詢成功`、**223 列** |
| 2 | 23:26:07 | 同上，`{"year": "115", "month": "11", "day": "26"}`（實測仍在 11/30 當天 → 11/26，照 PM 表） | HTTP 200、同型別、58,049 bytes、`code=200`、`message=查詢成功`、**234 列** |

- `request_count` 差 = 2（驗收 1；子：否）。兩次回應的 `datetime` 都是 `115/11/30 23:26:07`。
- 原始回應 sha1：第 1 次 `aacb795d…`、第 2 次 `43b5dc17…`（只在 scratchpad，不進專案）。

### 1-2 結構（和分析師 2-1 節對照）

| 項目 | 第 1 次（2025-12-01） | 第 2 次（2026-11-26） |
|---|---|---|
| 外層鍵 | `code`、`message`、`result`、`datetime` | 同 |
| `result` 鍵 | `data`、`titles` | 同 |
| `titles` | 6 個 `{"main": …, "sub": []}`，`main` 依序為 發言日期、發言時間、公司代號、公司名稱、主旨、詳細資料 | 同（**多一個 `sub` 鍵**，解析只取 `main`，不影響） |
| 每列 | 長度 6 ×223 | 長度 6 ×234 |
| 第 6 欄 | `{"parameters": {"enterDate", "serialNumber", "companyId", "marketKind"}, "apiName"}` | 同 |
| `marketKind` | `sii` 131、`otc` 63、`pub` 16、`rotc` 13 | `sii` 120、`otc` 63、`rotc` 43、`pub` 8 |
| `apiName` | `t05st02_detail` 220、`t59sb01_detail` 3（都是 `sii`） | `t05st02_detail` 232、`t59sb01_detail` 2（`sii`，代號 6 碼） |
| 日期寫法 | `114/12/01` 220、`114/11/30` 3 | `115/11/26` 193、`115/11/25` 41 |
| 時間寫法 | 全部 `HH:MM:SS`；沒有 `00:` 開頭 | 同 |
| 主旨含 `\r\n` | 58 列 | 70 列 |
| 代號、名稱、主旨前後空白 | 0 | 0 |
| 主旨最長／名稱最長 | 85／7 字 | 114／8 字 |
| 代號長度 | 4、6（DR） | 4、6（DR） |
| `(市場, 代號, 日, 時, NFKC＋casefold 主旨)` 重複 | 0 | 0 |
| 同一家同一天多則（不分市場） | 34 組 | 34 組 |

### 1-3 Q54-1、Q54-3 的答案

- **Q54-1（能查多久以前）**：**至少一年**。2025-12-01（實測日往前 364 天）照常回 223 列，格式和最近的日子相同。比一年更早沒有試（只有 2 次）。D244 的 30 天（10/28～11/26）在範圍內。
- **Q54-3（一次涵蓋哪些發言）**：查 D 的回應 = **D−1 約 17:30 以後的發言＋D 整天的發言**。
  - 查 11/26：11/25 的列從 17:31:24 到 21:09:51（41 列，上市 19、上櫃 6、興櫃 14、公開發行 2）；11/26 的列從 07:00:03 到 22:10:21（193 列）。
  - 查 2025-12-01：2025-11-30（週日）的列 19:40:49～22:11:45（3 列）；12/01 的列 06:28:52～21:42:10。
  - 和分析師 2-2 節相同。規格只寫查詢日當天的列（PM 自行決定第 3 點），前一日晚上的列由前一日自己的查詢或 OpenAPI 負責。
- 只算上市、上櫃、排除 DR：11/26 上市 **99**、上櫃 **57**（合計 156）；2025-12-01 上市 127、上櫃 61。

### 1-4 屬於 A-1 的哪一種結果與處理

| 結果 | 是否發生 | 處理 |
|---|---|---|
| 甲 | **是**（第 1 次 `code == 200`、有資料、`titles` 相同） | 繼續發第 2 次 |
| 乙、丙 | 否 | — |
| 丁 | 否（兩次都是 HTTP 200 JSON，沒有 SSL 錯誤） | — |
| 戊 | 否（`titles` 的 `main` 6 欄名稱與順序相同；多出的 `sub` 不算結構改變） | — |
| 己、庚 | **無法比對**：資料庫只有發言日 11/27（上市 107、上櫃 47）與 11/29（上市 5、上櫃 4），沒有 11/26、11/25 | 照 PM「比不到時只記錄筆數」：11/26 上市 99、上櫃 57。分析師 11/30 已對 11/29、11/27 做過逐字比對（163／163 相同）。**D253 = A 時 PG 先查 11/27 當驗證**（OpenAPI 已收的 154 列，預期新增 0），見第八節 |
| 辛 | 不適用（11/25 沒有由 OpenAPI 收到） | 規格只寫查詢日當天，不受影響 |
| 壬 | 否（`marketKind` 只有 `sii`、`otc`、`rotc`、`pub`；DR 只有 `t59sb01_detail`） | — |
| 癸 | 否（`115/11/26`、`HH:MM:SS`，`roc_date`、`_time` 都能解析） | — |
| 子 | 否（差 = 2） | — |

### 1-5 fixture（只刪列、不改字元）

| 檔案 | 內容 |
|---|---|
| `tests/fixtures/t05st02_mini.json` | 第 2 次回應刪到 **13 列**（2,740 bytes），外層 `code`、`message`、`result.titles`、`datetime` 原樣。保留：前一日晚上的列 2（上市 6994、上櫃 3491）、上市 4（9905、1416 ×2 同一家同一天、2330）、上櫃 4（3489 時間 `07:00:03`、6643、5392 ×2 同一家同一天）、興櫃 1、公開發行 1、DR 1（`t59sb01_detail`，代號 912000）；主旨含 `\r\n` 的有 1416 ×2、3489、5392 ×2、3491 |
| `tests/fixtures/t05st02_empty.json` | 同一份回應把 `data` 刪成 `[]`（241 bytes） |

- 逐字比對方法（`sa54/scripts/mkfx.py`，`python3 -I`）：原始回應 `json.dumps(json.loads(raw), ensure_ascii=False, separators=(",", ":")) == raw` 成立（官方回應本來就是這種緊湊寫法），所以 fixture 用同樣方式輸出；再檢查 fixture 每一列序列化後都是原始回應的子字串、外層其餘鍵與 `titles` 相等。兩個檔都沒有結尾換行（diff 中顯示 `\ No newline at end of file`）。
- 沒有時間 `00:` 開頭的列（兩次都沒有）；興櫃、公開發行、DR 都在第 2 次回應中，不必從第 1 次取，也不必在測試程式內組。測試內只有假世界用 `_day()` 把 fixture 的發言日換成查詢日（不寫進 fixture）。

### 1-6 唯讀 SELECT 與 catch-up 起點（和 PM 預期不同）

- `material_news`：`TWSE` 11/27 107、11/29 5；`TPEx` 11/27 47、11/29 4（合計 163，`first_seen` 11/28～11/30）。
- `collect_runs`（最近 33 筆）：**只有 11/30 22:44 那筆**有 `undated.news`（兩市場 `t` = 11/30、`d` = 11/29）；11/28 之前的紀錄都沒有。11/27 的列是第 53 輪 D238 = A 專用指令寫的，沒有執行紀錄。PM 依分析師寫的「11/28 那次 `d` = 11/27」在資料庫中不存在。
- 用原型 `load_state`＋`make_plan` 推算（只讀）：`news_seen` = 兩市場 {11/29}，起點 `lo` = 11/29：

| 時間 | `plan["news"]` | `news_days` |
|---|---|---|
| 11/30 23:50 | `[]`（出表已是今天） | `[]` |
| 12/01 18:00、22:00 | 兩市場 | `[]`（11/29 已收過；11/30 是昨天，交給 OpenAPI） |

- 所以第一次 catch-up 依日期補抓 **0 次**；11/28（週六）不在 catch-up 範圍，`history` 的 10/28～11/26 也沒有涵蓋 → 見 D253。
- 穩定以後的行為和 PM 例題相同：12/07（一）的排程會補 12/04、12/05（2 次）；這兩個例題都在 `test_iter54` 裡。

---

## 二、改了哪些檔（diff 的 +／−；行號是目前專案檔案）

| 檔案 | +／− | 既有行改動 | 新增 |
|---|---|---|---|
| `twstock/collectors/news.py` | +69 | 無 | 檔尾：區段註解、`_MOPS_URL`、`_MOPS_TITLES`、`_MOPS_MARKET`、`parse_mops_day`、`fetch_mops_day`、`collect_news_day` |
| `twstock/collectors/catchup.py` | +23／−3 | `:18` 匯入加 `news_covered`；`:28` 匯入加 `collect_news_day`；`:111` `plan_is_empty` 加 `or plan.get("news_days")`（斷成兩行） | `make_plan` docstring 3 行、`:57` 之後 4 行（`news_days`）；`:160` 之後 12 行（執行迴圈）；`:315` 之後 1 行（`changed`） |
| `twstock/health.py` | +20／−4 | `:474` 呼叫加 `days=…`；`:562` 簽名加 `*, days=None`、docstring 1 行改 2 行；`:578` 漏收尾句 | `load_state` docstring 1 行、`:241` 之後 1 行、迴圈內 4 行；`news_covered`（5 行）；`news_line` 內 4 行 |
| `twstock/collectors/history.py` | +46／−1 | `:13` 匯入加 `load_state`、`news_covered`、`news_exists` | `:18` 之後匯入 `collect_news_day`；`NEWS` 常數；`run_news_days`（35 行）；`run_history` 的 `BALANCE` 分支之後 6 行 |
| `twstock/__main__.py` | +3／−2 | `:214` choices 加 `"news"`（`"amount"` 與 `"tpex_index"` 之間）；`:217` 說明加 `news = 重大訊息（依日期查公開資訊觀測站）` | `:19` 之後用法 1 行 |
| `twstock/fetch.py` | +1 | 無 | `MIN_INTERVAL` 加 `"mops.twse.com.tw": 3.0` |
| `site/stock.js` | +2／−2 | `:871` `full`、`:876` 收錄說明尾句 | — |
| `site/app.js` | +1／−1 | `:476` 收錄說明尾句 | — |
| `site/index.html` | +2／−2 | `app.js?v=8437a8c1` → **`02e5d541`**、`stock.js?v=d889075b` → **`37bbca9b`**（sha1 前 8 碼） | — |
| `README.md` | +3／−1 | 第 53 輪那行兩處（二之二 I） | 第 54 輪一行、測試指令一行 |
| `docs/iterations/README.md` | +1 | 無 | 第 54 輪一行（PG／QA 完成後再補結果） |
| `docs/dblayout.md` | +5／−5 | `material_news` 小節 4 處（二之二 H；第一段筆數寫「約 N 筆（第 54 輪回補後由 QA 填入日期與筆數…）」） | — |
| `tests/test_iter53.py` | +5／−5 | 第七節 5 行 | — |
| `tests/test_iter54.py`（新檔） | +488 | — | 第四節 |
| 2 個 fixture（新檔） | 各 1 行 | — | 第 1-5 節 |

- **程式 167 行**（新增＋改動：`news.py` 69、`catchup.py` 23、`health.py` 20、`history.py` 46、`__main__.py` 3、`fetch.py` 1、js 3、html 2），在 PM 估的 160～190 內、上限約 770 內。**測試 488 行**＋舊測試 5 行，上限約 580 內。
- 不改：`db.py`（DDL 不變、不跑 `setup-db`）、`export.py`、`app.css`、`help.js`、`tools.js`、`compare.js`、`daily.py`、`alerts.py`；第 53 輪的 `parse_news`、`fetch_news`、`collect_news`、`_URLS`、`_FIELDS` 一行不改（`test_iter54` 檢查四個函式原始碼和第 53 輪相同）。
- 舊測試沒有鎖舊的 `?v=` 值（`test_iter53` 只要求「目前檔案的 sha1」在 `index.html`、舊的 `6cde9106`、`7c592b0f` 不在），改後全過。

---

## 三、程式設計

### 3-1 `collectors/news.py`（F54-1，二之二 A～C）

- `parse_mops_day(d, data) -> (rows, skipped)`：
  - 外層：`data` 是 dict 且 `code == 200` → `result` 是 dict → `titles` 是 list 且每個元素取 `main` 恰為 6 欄 → `result["data"]` 是 list；任一不符 `SchemaError("依日期查詢重大訊息格式不符：…")`（說明：`code`／`message` 或欄名，前 200 字；**不含主旨**）。
  - 每列：不是長度 6 的 list、第 6 欄不是 dict、沒有 `parameters` dict → skipped。
  - `marketKind` 不是 `sii`／`otc`、`apiName == "t59sb01_detail"`、發言日能解析但 ≠ `d` → 直接略過，不算 skipped。
  - 代號、名稱、主旨 `.strip()`；代號空或 > 10、主旨空或 > 400、日期或時間解析不到 → skipped；名稱空或 > 40 存 None（和 `parse_news` 相同，測試逐欄比對 8 種輸入）。
  - 去重鍵 `(市場, 代號, 發言日, 時間, NFKC＋casefold 主旨)`，留最後一列。
  - `result.data == []` → `([], 0)`。
- `fetch_mops_day(d)`：`request("POST", _MOPS_URL, json={"year": 民國 3 碼, "month": 兩碼, "day": 兩碼}, isolated=True)`。
- `collect_news_day(d, seen, trading)`：一個 MERGE，`USING OPENJSON … WITH (market, code, name, speak_date, speak_time, subject)`，`ON` 五欄和 `UQ_material_news` 相同，**只有 `WHEN NOT MATCHED THEN INSERT`**（`clause`、`fact_date` 寫 `NULL`，`out_date` = `d`、`first_seen` = `seen`），`OUTPUT $action` 計新增；`rows` 為空不連資料庫；`pyodbc.Error` 包成 `RuntimeError`（沿用第 53 輪訊息）；印 📰 一行，交易日某市場 0 筆再印 ⚠️；回傳 `{"n", "new", "ok"}`。
- 第 53 輪反證字串（`out_date = ?\n`、`"subject": subject,`、`{k.strip(): v …}`、`request("GET", _URLS[market], isolated=True)`）新程式都沒有原樣重複；去重寫成 `normalize("NFKC", s)`（變數名不同）。

### 3-2 catchup（F54-2，二之二 D、E）

- `make_plan`：在 `plan["news"]` 之後、`if not days` 之前：
  - `seen`、`done` = `state.get("news_seen") or {}`、`state.get("news_days") or {}`；`lo` = `seen` 所有日期的最小值。
  - `news_days` = `today − 7 … today − 1` 每一天 `x`，條件：`news` 為 True、`lo` 不是 None、`x >= lo`、（`x` 不是昨天 或 `plan["news"]` 是空）、`not news_covered(x, seen, done)`；值 `(x, is_trading_day(x, closed))`。
- `news_covered(d, seen, done)` 放在 `health.py`（catch-up 與 `history` 共用；`news_line` 不呼叫它，`test_iter53` 的 `_fns` 不受影響）。
- `execute_plan`：OpenAPI 迴圈之後、`revenue` 之前；逐日 `_guard("news_days", …)`；失敗就 `break`，後面還有日子印 ℹ️；成功一天就把 `undated["news_days"] = {"on", "days", "new"}` 指向同一個 dict（全部失敗沒有這個鍵）；`ok` 為 False 不進 `days`、`new` 照加。`undated_errors` 的 tuple 不改。
- `changed`：第 53 輪那行之後新增 `        changed = changed or bool((undated.get("news_days") or {}).get("new"))`（開頭和第 53 輪那行不同）。
- `plan_for_date` 不加鍵；`make_plan` 簽名不改（`test_iter43:175` 的 3 鍵 `state` 照用）。

### 3-3 health（F54-2、F54-4，二之二 F）

- `load_state`：`state["news_seen"], state["news_days"] = {}, {}`；第 53 輪的 `news` 迴圈內加一行 `news_seen[mk].add(d)`；另讀 `und["news_days"]["days"]`，`setdefault`（新到舊 → 同一天取最新一次）。
- `news_line(…, *, days=None)`：`days` 非空 → 第一段之後接 `；依日期補抓最後成功：{on}（{%m/%d 、分隔}，共 {筆數:,} 筆）`，`on` = 所有紀錄最晚的抓取日；漏收尾句換成 `，7 天內的由下次收集依日期補抓，更早的可用 history --only news 補`。
- `check_report` 只改呼叫 `days=state.get("news_days")`；回傳碼不受影響。

### 3-4 history（F54-3，二之二 G）

- `run_news_days(start, end, force)`：連一次資料庫讀 `news_exists`、`load_closed`、`load_state`（表不存在印 ❌、0 請求、回 False）；`end ≥ 今天` → ℹ️ 後改成昨天；範圍 = 每個日曆日；`covered` 的略過（`--force` 不略過）；每天 `collect_news_day(d, 今天, is_trading_day(d, closed))`；`FetchError`／`PARSE_ERRORS`／`RuntimeError` 各印對應 ❌ 並回 False；完成印 🎉。不寫 `collect_runs`、不匯出、不通知。
- `run_history`：`BALANCE` 分支之後 `NEWS` 分支；只有 news 時直接回傳（🎉 已由 `run_news_days` 印，不印第二次）。
- `__main__`：choices、說明、用法行（逐字同 PM）；`cmd_history` 不改（已用 `acquire_lock`）。

### 3-5 畫面與文件（F54-5、F54-6）

- `stock.js:871`、`:876`、`app.js:476` 逐字同二之一 A、B；卡片結構不變。
- README、`docs/dblayout.md`、`docs/iterations/README.md` 依二之二 H、I。

---

## 四、新測試 `tests/test_iter54.py` 與反證

| 測試 | 內容（驗收） |
|---|---|
| `test_fixture` | fixture 13 列、種類齊全、空 fixture；解析 8 列、略過 0、市場只有 `TWSE`／`TPEx`、代號順序、`rotc`／`pub`／DR／前一日的列都不在、2330 六欄逐值、`07:00:03`、`\r\n` 原樣；查 11/25 只得前一日那 2 列（2、3、4、6） |
| `test_fields` | 8 種輸入和 `parse_news` 逐欄相同（空白、長度界線、時間）；去重（全形、大小寫）留最後一列；6 種格式不符 → `SchemaError`；5 種壞列計入 skipped（5、7～10） |
| `test_collect` | 請求參數與 `isolated`；MERGE 字串（沒有 `WHEN MATCHED`／`UPDATE`、`NULL, NULL, ?, ?`）、參數、JSON 鍵；📰 逐字；空回應不連資料庫；交易日某市場／兩市場 0 筆的 ⚠️ 與 `ok`；略過；`pyodbc.Error`；2025 年 → `"114"`；`MIN_INTERVAL`；第 53 輪四個函式不變（11～17） |
| `test_plan` | 二之二 D 的 12/01、12/07 例題；這次不抓 OpenAPI 時昨天也排；`news` None／False；沒有 `news_seen`；只有一個市場收過；已查過（0 筆）；最多 7 天不含今天；起點；12/25 休市也排並標非交易日；`plan_is_empty`；`plan_for_date`（18～25） |
| `test_world` | 假世界（`NewsWorld`＋依日期端點＋只新增的 cursor）：第一次 0 次依日期請求；第二次查 11/26 一次、新增 6（另 2 列和第 53 輪 fixture 的 OpenAPI 列同鍵，不重複）、`undated.news_days` 逐值、因新增而匯出；第三次 0 次；交易日 0 筆不記錄、不匯出、下次再查（26、28、29、31） |
| `test_isolation` | 依日期端點回 500：只送 1 次、⚠️ 與 ℹ️ 逐字、`errors` 有 `news_days`、`undated` 沒有、回傳碼／項目／通知和端點正常時相同、主機沒被標記（26、27） |
| `test_state` | `news_days` 新到舊取最新、`news_seen` 收集所有紀錄的 `d`、空紀錄（30） |
| `test_history` | 30 天每日參數與交易日旗標、開始與 🎉 逐字；`--end` ≥ 今天的 ℹ️；略過與 `--force`；表不存在；三種錯誤各停在第 2 天並逐字；不寫紀錄、不匯出；`run_history` 分支；鎖；choices 位置與用法行（32～38） |
| `test_line` | 不帶／空 `days` 逐字不變；帶 `days` 的位置、日期順序、合計；和漏收一起；`check_report` 只多一段、回傳碼 0（39～41） |
| `test_screen_and_docs` | 3 行畫面文字逐字、無「無法補」、node 14 語法；`?v=`；README 兩行、`docs/iterations/README.md`、`dblayout.md` 4 處（42、44） |
| `test_words` | 新程式段、含「第 54 輪」的行、`news_line`、`news_covered`、`run_news_days`、用法行、畫面兩個函式、README 兩行、`dblayout.md` 小節、`docs/iterations/README.md` 一行，對 `test_iter53.ADVICE`（已含任務禁用詞清單 25 個與 PM 加的兩個詞）0 命中（44） |
| `test_contrast` | 28 個反證（下列） |

反證（改壞後對應檢查失敗，全部擋下）：不排除興櫃、不排除 DR、不過濾前一日的列、主旨不 strip、去重不正規化、不檢查欄名順序、MERGE 加 `WHEN MATCHED`、不是 isolated、交易日 0 筆也記錄、昨天不排除、起點不設、`covered` 只看一個市場、失敗不停、`news_days` 進 `undated_errors`、`changed` 那行拿掉、0 筆的日子也寫進 `days`、`load_state` 取最舊、`news_seen` 只記最新一筆、`history` 查到今天、`history --force` 也略過、`history` 失敗不停、choices 放在最後、`check` 尾句仍寫「無法回補」、依日期補抓取最早的抓取日、個股卡尾句仍寫「無法補」、今日卡尾句仍寫「無法補」、用詞清單任一詞。

- PM 列的「放在 `if not days` 之前」**沒有做成反證**：同第 53 輪第四節，`due_days` 對 `n ≥ 0` 都不是空清單，位置改了測不出差別（實測過 `n = 0` 也一樣）；位置照 PM 放在之前。
- `test_iter54` 單檔約 1 秒，不連網、不連資料庫、不用 node。

---

## 五、PM 驗收 50 條對照

| # | 狀態 |
|---|---|
| 1 | 請求 2 次、`isolated=True`（第一節）；Q54-1、Q54-3 已答 |
| 2 | 第 1-5 節（逐字比對方法）；`test_fixture` |
| 3～10 | `test_fixture`、`test_fields` |
| 11～17 | `test_collect` |
| 18～25 | `test_plan`（24 的位置見第四節說明） |
| 26～31 | `test_world`、`test_isolation`、`test_state`；31 另由 `test_iter53` 不改（除第七節 5 行）全過證明 |
| 32～38 | `test_history` |
| 39～41 | `test_line`；`test_iter53:335、336、338` 改後通過 |
| 42 | `test_screen_and_docs`；`app.css`／`tools.js`／`help.js`／`compare.js` 版本不變、`https://` 2 個 |
| 43 | 舊測試只改第七節 5 行；54 個檔全過 |
| 44 | `test_words` |
| 45 | 交 PG：**依第 1-6 節，第一次 catch-up 預期 0 次、再跑一次 0 次**（PM 表寫 1 次，見第六節第 1 點） |
| 46～49 | 交 PG／QA（第八節）；47 的範圍依 D253 |
| 50 | 12/07 晚上；QA 早於 12/07 完成時標 ⏳ |

---

## 六、和 PM 的差異（逐點理由）

| # | PM | 本設計 | 理由 |
|---|---|---|---|
| 1 | 第一次 catch-up 依日期補抓 1 次（11/28）；起點 `lo` = 11/27 | 程式照 PM（`lo` = 執行紀錄中最早的發言日），但**預期改成 0 次**；11/27、11/28 交給 `history`（D253） | 第 1-6 節：執行紀錄中只有 11/29，11/27 是專用指令寫的、沒有紀錄 |
| 2 | `history --start 2026-10-28 --end 2026-11-26`（30 次） | D253 預設 A：先 `--start 2026-11-27 --end 2026-11-28`（2 次，11/27 當驗證），再 10/28～11/26（30 次），共 32 次 | 11/28（週六）不在 catch-up 範圍也不在 30 天內，會永遠缺；11/27 已有 OpenAPI 的列，正好用來驗證己、庚（實測時資料庫沒有可比的日子） |
| 3 | 「`data == []` → `([], 0)`」 | `result.data == []` → `([], 0)`；整份回應是 `[]` 視為格式不符 | 實測外層一定是 dict；空 fixture 是 `result.data` 為空。外層變成 `[]` 代表格式改了，不應把那天記成「查過、0 筆」 |
| 4 | `news_covered` 未指定位置 | 放 `health.py`，`catchup`、`history` 都從 `health` 匯入 | 兩處共用；`history` 不必匯入 `catchup`；`news_line` 不呼叫它，`test_iter53` 的 `_fns` 不受影響 |
| 5 | `run_history` 只有 news 時「印 🎉 後回 True」 | `run_news_days` 印帶天數與筆數的 🎉（PM 二之一 C 那行），`run_history` 不再印第二行 🎉 | 避免同一次輸出兩行 🎉 |
| 6 | `dblayout.md` 第一段筆數 | 寫「約 N 筆（第 54 輪回補後由 QA 填入日期與筆數；第 53 輪第一次收集約 154 筆，發言日 2026-11-27）」 | PM 允許保留「約 N 筆（日期）」；實際數字要等回補後 |
| 7 | `docs/iterations/README.md` 一行標「PG」 | SA 的 diff 先放一行（結果待 PG／QA 補） | 比照第 53 輪；`test_iter54` 檢查有第 54 輪那行 |
| 8 | 反證「放在 `if not days` 之後」 | 不列 | 第四節 |

---

## 七、舊測試（`tests/test_iter53.py`，D249 同意的 5 行；其他舊測試 0 行）

| # | 行 | 改前 | 改後 |
|---|---|---|---|
| 1 | 335 | `            and fn(_ns((D(12, 4), D(12, 11), D(12, 6))), REC, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04、12/11，漏收的日子無法回補"` | `            and fn(_ns((D(12, 4), D(12, 11), D(12, 6))), REC, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04、12/11，7 天內的由下次收集依日期補抓，更早的可用 history --only news 補"` |
| 2 | 336 | `            and fn(_ns((D(12, 4),), (D(12, 4),)), REC, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04，上櫃 12/04，漏收的日子無法回補"` | `            and fn(_ns((D(12, 4),), (D(12, 4),)), REC, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04，上櫃 12/04，7 天內的由下次收集依日期補抓，更早的可用 history --only news 補"` |
| 3 | 338 | `            and fn(_ns((D(12, 4),), l=D(12, 15)), REC, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04，漏收的日子無法回補；⚠️ 上市已 3 個交易日沒有收到新的發言日；⚠️ 上櫃已 3 個交易日沒有收到新的發言日"` | `            and fn(_ns((D(12, 4),), l=D(12, 15)), REC, t, CLOSED) == head + "；⚠️ 近 30 天漏收：上市 12/04，7 天內的由下次收集依日期補抓，更早的可用 history --only news 補；⚠️ 上市已 3 個交易日沒有收到新的發言日；⚠️ 上櫃已 3 個交易日沒有收到新的發言日"` |
| 4 | 414 | `        "資料來自證交所、櫃買中心的開放資料，官方每次只提供一天的公告，本站沒收到的日子目前無法補；「沒有收到」是指那個交易日本站一則都沒有收到。時間是公司的發言時間。")` | `        "資料來自證交所、櫃買中心的開放資料，官方每次只提供一天的公告；本站沒收到的日子，7 天內會改用公開資訊觀測站的依日期查詢補上，超過 7 天仍沒有收到的日子會繼續列為「沒有收到」；「沒有收到」是指那個交易日本站一則都沒有收到。時間是公司的發言時間。")` |
| 5 | 415 | `TAIL = "。官方每次只提供一天的資料，沒收到的日子本站目前無法補"` | `TAIL = "。官方每次只提供一天的資料；7 天內沒收到的日子，本站下次收集時會依日期補抓"` |

- 已實跑確認不受影響：`test_iter53:256`（第一次沒有 OpenAPI 紀錄 → 不排）、`:536`（README 第 53 輪那行保留「無法補」）、所有第 53 輪反證字串、`test_iter43:175、180`、`test_iter52:328、329`、`test_iter11:104`、`test_iter05:324`、`test_iter51:247`、`test_iter03` 的舊假世界（`material_news` 不存在 → 0 請求）。

---

## 八、PG 上線步驟（寫 DB 的步驟要先取得使用者同意；`history` 前**再徵求一次同意**，D244）

| 步驟 | 指令 | 說明 |
|---|---|---|
| 0 | `pgrep -fl twstock` | 只能有 `serve`；避開 17:30、19:30、21:45、22:30 前後 20 分鐘 |
| 1 | `git apply docs/iterations/54/03-design.diff`；`for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 \|\| echo FAIL $f; done` | 舊測試有任何失敗就停下回報 |
| 2 | `python3 -u -m twstock backup` | 記錄備份的檔案名稱、大小、驗證結果（**不跑** `setup-db`） |
| 3 | 唯讀 SELECT 存基準到 scratchpad：`SELECT market, speak_date, COUNT(*) FROM material_news GROUP BY market, speak_date`；`SELECT SUM(CASE WHEN clause IS NOT NULL THEN 1 ELSE 0 END), SUM(CASE WHEN fact_date IS NOT NULL THEN 1 ELSE 0 END) FROM material_news`；`SELECT id, out_date, clause, fact_date, name, first_seen FROM material_news ORDER BY id` | 驗收 46 的基準（目前 163 列） |
| 4 | `python3 -u -m twstock collect --catch-up 2>&1 \| tee logs/news_days_first_54.log` | **預期依日期補抓 0 次**（第 1-6 節；不論 11/30 深夜或 12/01、12/02 晚上，只要之間每晚都有跑）；OpenAPI 照常 0～2 次。若出現依日期補抓的 📰，日期只會是 11/29 之後沒收到的日子（例如中間有一晚沒跑） |
| 5 | 立刻再跑一次 `collect --catch-up` | 依日期補抓 **0 次**；OpenAPI 0 次或 2 次 |
| 6 | **停下，向使用者說明並取得同意**（D253 的選項、請求數、只新增不覆蓋、備份檔名） | 使用者同意才做 |
| 7a | （D253 = A）`python3 -u -m twstock history --start 2026-11-27 --end 2026-11-28 --only news 2>&1 \| tee logs/news_history_54.log` | 2 次。11/27：上市、上櫃各一行合計，**新增應為 0**（OpenAPI 已收 154 列）；11/28：週六，新增約數十筆。**11/27 新增 > 0 就停下**，用唯讀 SELECT 列出新增列的 `(市場, 代號, 時間)` 與同代號既有列比對（不抄主旨），回報使用者 |
| 7b | `python3 -u -m twstock history --start 2026-10-28 --end 2026-11-26 --only news 2>&1 \| tee -a logs/news_history_54.log` | 30 次、0 失敗；中途停止時記下停的日子回報，接續前再問使用者 |
| 8 | `python3 -u -m twstock export` | 📌 收錄起日 → 10/28 |
| 9 | `python3 -u -m twstock check`；唯讀 SELECT 核對 | 驗收 46～49：既有 163 列的 6 欄和基準完全相同；`clause`、`fact_date` 非 NULL 筆數不減；市場只有兩種；新列 `out_date` = `speak_date`；`(市場, 代號, 日, 時, 主旨)` 不重複；`stocks/2330.json` `mn.f` = `2026-10-28` |
| 10 | 全部測試再跑一次 | 驗收 43 |

- 請求數合計：SA 2；PG 第一次 catch-up 0（＋OpenAPI 照常）；`history` 32（D253 = A）或 30（B）。
- `history` 10/28～11/28：23 個交易日、9 個週末日（`market_holidays` 這段沒有休市日）；預期新增約 3,000～7,000 筆（同 PM）。
- 之後每晚排程平日 0 次、週一約 2 次（12/07 起，驗收 50）。

---

## 九、需要使用者決定的事項（D253 起；目前最大 D252）

### D253 11/27、11/28 怎麼補

- 現況：catch-up 的起點是執行紀錄中最早的發言日 **11/29**（第 1-6 節）。11/27 資料庫已有（OpenAPI 154 列），11/28（週六）沒有；`history` 10/28～11/26 不含這兩天。
- **A**：`history` 分兩段：先 11/27～11/28（2 次；11/27 預期新增 0，當作「主旨逐字相同、鍵相同」的實際驗證，不符就停下回報），再 10/28～11/26（30 次）；共 32 次。
- **B**：照 D244 只跑 10/28～11/26（30 次）；11/28 的週六發言不補（不是交易日，`check` 不會顯示漏收，但個股卡少那天的幾十則）。
- **C**：改程式，起點改用資料庫 `material_news` 最早的發言日（約多 5 行程式與測試）；11/28 由 catch-up 自動補（1 次），11/27 不另驗證。
- **預設 A**：不改程式；多 2 個請求就補齊 11/28，又能用真實資料確認「不重複寫入」這個前提（實測時沒有可比的日子）。

### D254 某天官方 0 則時的回應格式未知

- 實測兩次都有資料；分析師查過的週日 11/29 也有 10 列。整天 0 則的日子（例如長假）官方是回 `code == 200` 加空清單，還是回其他 `code`／訊息，目前不知道。若是後者，程式會當成格式不符：catch-up 只印 ⚠️（含 `code`、`message`）並停在那天，後面的日子下次再查，7 天後落出範圍。
- **A**：維持（不為沒看過的格式寫程式）；遇到時看 ⚠️ 的 `code`、`message` 再決定。
- **B**：現在就把 `code ≠ 200` 且訊息含「查無」視為 0 則（約 2 行程式，但寫法是猜的）。
- **預設 A**：最近的長假在 2027 年春節；⚠️ 的訊息足夠判斷，屆時改 2 行即可，不影響 OpenAPI 收集。

---

## 十、疑慮與備註

1. **catch-up 的依日期補抓要到 12/07（一）才第一次真的發請求**（第 1-6 節）。之前若有一晚沒跑，才會提早出現。QA 驗收 45 照「0 次」核對；驗收 50 不變。
2. 己、庚（主旨逐字相同、筆數與鍵相同）本次實測沒有可比的日子；分析師 11/30 對 11/29、11/27 做過 163／163 逐字相同。D253 = A 的第一段就是在正式資料上再驗一次，有差異會在寫入其他 30 天之前停下。
3. 回應的 `titles` 每欄多一個 `sub: []`（分析師的摘錄沒有寫），解析只取 `main`，已在 fixture 中。
4. 查 D 的回應含 D−1 晚上的列；只寫查詢日當天，所以 10/28 的前一晚（10/27 晚上）不會寫進來，收錄起日 `f` 會是 10/28（R116）。
5. `news_seen` 依 `load_state` 最近 200 筆紀錄；每天 3～4 筆紀錄約可涵蓋 50 天，比 7 天的回看長很多。
6. `history` 不寫執行紀錄：之後 catch-up 不知道 `history` 查過哪些日子；本輪 `history` 的範圍都在起點 11/29 之前，不會被 catch-up 重查。
7. 本檔與新程式、README、`dblayout.md` 的自寫文字已對照任務禁用詞清單與 `test_iter53.ADVICE`（`test_words` 自動檢查程式與文件；本檔另以同一份清單掃過），0 命中；官方主旨原文只在 fixture，本檔沒有引用。
8. 原型時沒有連資料庫寫入；唯讀 SELECT 用的是專案的 `.env`（沒有讀出或印出內容），推算 catch-up 計畫的腳本在 scratchpad，以 pickle 交換資料，不在專案內。

## 使用者決定（2026-11-30）

- D253 = A：history 分兩段，先 11/27～11/28（2 次，11/27 預期新增 0 並驗證己、庚），再 10/28～11/26（30 次），共 32 次；PG 執行前仍要先徵求使用者同意。
- D254 = A：0 則回應格式維持現狀，遇到 ⚠️ 再依實際 code／message 修改。
- SA 與 PM 的差異（第六節）照 SA 接受。
