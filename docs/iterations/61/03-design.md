# 第 61 輪｜System Analyst：當沖比率走勢跟籌碼圖表區間連動（F55-延伸a）設計

- 撰寫日期：2026-12-03（週四）深夜，台北時間。
- 輸入：`61/01-analyst.md`（F61-1～F61-4、R176～R186、Q61-1～Q61-5；D344～D351 全 A）、`61/02-pm.md`（驗收 50 條、二之一逐字、二之七舊測試 10 行、PM 自行決定 11 點照 PM、D352 = A）、分析師原型 scratchpad `an61/protoA.diff`（以 PM 定稿為準）。
- 產出：本檔與 `61/03-design.diff`（547 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不涉及資料表變更**：沒有新表、沒有改表、沒有新 SQL；`docs/dblayout.md` 不改。

### 守則與做法

- 原型在 scratchpad 副本 `sa61/`（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`；副本內 `git init` 當 baseline，`git diff` 產生本 diff，新檔用 `git add -N`）。第二份乾淨副本 `sa61c/` 實際 `git apply` 後與原型 `diff -r` **0 差異**（不含 `__pycache__`），並在乾淨副本再跑一次全部測試。
- 以 `an61/protoA.diff` 為底稿，逐字改成 PM 二之一（`ra` 那行註解、`dtChart` 兩行（圖標題「縱軸固定 0～100%」、「空白」說明只看 `<= DT.d`）、`buildChip` 那段註解）。`stock.js` sha1 前 8 碼 → **`70ca8700`**。
- **0 個外部請求**（專案的收集、匯出、`fetch.py` 都沒有執行）。資料庫只有唯讀：查詢前 `pgrep -fl twstock` 只有 8000 的 `serve`；用正式專案 `twstock.db.connect()` 包一層「只允許 SELECT」的游標（非 SELECT 直接 `AssertionError`），把副本 `export.py` 的 `_load_dt`、`dt_stock` 原始碼放進正式 `export` 模組名稱空間執行，在記憶體中算 `ra`；沒有寫 DB、沒有 `collect`／`export`／`setup-db`／`history`／`catchup`、沒有備份或還原、沒有讀 `.env`。核對腳本：scratchpad `sa61v/verify.py`、`sa61v/verify2.py`（後者另把算出的 `ra` 寫進**副本** `sa61/site/data`，模擬 PG `export` 後的檔案；跑完已用原檔還原，副本與正式 `site/data` `diff -rq` 0 差異）。
- 瀏覽器：只在副本 `sa61/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`，看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8000 沒有碰。頁面照常從 jsDelivr 載入 Lightweight Charts 4.2.0 與 Plotly（`index.html` 既有的 2 個 `https://`），這是網站本身的程式庫載入，不是資料請求。
- 正式專案只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F61-1 | `dt_stock` 的 `out` 加 `ra`；`_load_dt` 起點改成行情起日 | `twstock/export.py` | ＋3／−2（＋1、改 2） |
| F61-2 | 刪 `dtBars`；當沖段改用 `ra` 與 `chLeg(…, 'dtC', 90)`；`buildChip` 加當沖柱狀圖 | `site/stock.js` | ＋11／−6（＋8、−3、改 3） |
| F61-2 | `stock.js?v=22e72f70` → `stock.js?v=70ca8700` | `site/index.html` | ＋1／−1 |
| F61-3 | README 測試指令一行＋第 61 輪段落一行；`docs/iterations/README.md` 第 61 輪一行（寫到設計為止） | `README.md`、`docs/iterations/README.md` | ＋2、＋1 |
| F61-4 | 新 `tests/test_iter61.py`；舊測試 10 行（D350） | `tests/test_iter61.py`、`test_iter55/56/57/60.py` | ＋357；＋1／−7、＋1／−1 ×3 |

程式 **＋9／−3、改 6**（與 PM 二之九相同）；`stock.js` 1,082 → 1,087 行、`export.py` 2,421 → 2,422 行。`collectors/`、`catchup.py`、`fetch.py`、`health.py`、`db.py`、`app.js`、`app.css`、`help.js`、`tools.js`、`compare.js`、`docs/dblayout.md` 0 行。

---

## 二、逐檔改動

### 2-1 `twstock/export.py`（F61-1）

| 位置（改後行號） | 內容 |
|---|---|
| `:1781`（改） | `dt_stock` 的 `out` 第二行行尾 `"n20": n20}` → `"n20": n20,` |
| `:1782`（新增） | `           "ra": [r(i) for i in range(len(d_))]}             # 第 61 輪 F61-1：對齊 prices.d 的全期當沖比率（籌碼分頁圖跟圖表區間）`（逐字同 PM A-1） |
| `:2065`（改） | `    dtx = _load_dt(cur, min(rows[0][0] for rows in prices.values()))   # 第 55 輪 F55-4：當沖（表不存在時 None）；第 61 輪 F61-1：讀全期（ra）`（逐字同 PM A-2） |

**`ra` 計算**：沿用既有 `r = lambda i: round(rows[d_[i]][0] / v[i] * 100, 2) if d_[i] in rows and v[i] else None`，對 `d_`（股票 = 該檔 `prices` 的日期、ETF = `epx` 的日期，和 `prices.d` 同一來源同一順序）每一格各算一次，**沒有新規則**：

- 有值：`round(當沖股數 ÷ 成交股數 × 100, 2)`；股票分母 `daily_prices.volume`、ETF 分母 `etf_daily.volume`。
- null：①該日沒有當沖列（不在名單、處置期間、官方沒列）；②成交 0 或 None；③晚於該市場最新當沖日（`rows` 不會有比 `top` 晚的日子）；④上市前空列（成交 None）。不補 0、不補前值。
- `ra` 在 `n20` 之後、`v`／`b`／`s`／`ns`（`out.update`）之前；`dt_stock` 回傳 None 的兩種情況不變，回傳 None 時沒有 `ra`。
- `prices.d` 中 ≤ `dt.d` 的最後 20 格 = `ix` → 與 `rr` 逐格相同（同一個 `r(i)`）。

**`_load_dt` 起點**：`min(rows[0][0] for rows in prices.values())`（與 `:2110` `db_first` 同式，不搬動 `db_first`）；12/03 = 2025-10-30。`_load_dt` 本體、SQL、回傳形狀一字不改；`export.py` 的 `SELECT` 字樣仍 59 個。ETF 的 `etf_daily` 也從 2025-10-30 起，所以用股票行情起日讀，ETF 的 `ra` 前段不缺。

### 2-2 `site/stock.js`（F61-2）

| 位置（改後行號） | 內容 |
|---|---|
| 原 `:204～206`（刪） | 第 55 輪 `dtBars` 註解與兩行函式 |
| `:296`（改） | `  const DT = data.dt, dpc = v => v == null ? '--' : fmt(v, 2) + '%', ra = DT?.ra || [];`（C-2） |
| `:301` | 暫停先賣後買那行一字不動 |
| `:302～303`（改） | C-3 兩行：`ra` 有非 null → `chLeg('當沖占成交量（%，縱軸固定 0～100%）', 'dtC', 90)`；`ra.some((v, i) => v == null && data.prices.d[i] <= DT.d)` → 「空白 = …」說明 |
| `:879～886`（新增） | C-4：`buildChip` 借券圖之後、`charts = anchors.map(…)`（`:887`）之前的 8 行 |

`buildChip` 新圖：

- 條件 `data.dt?.ra && $('#dtC')`（R183：`test_iter28／29／43` 的 `$` 替身會自動建立任何 id，沒有 `data.dt?.ra` 就會多一張圖）。
- 日期對應（R176）：`m = Object.fromEntries(prices.d → ra)`，`R = raw.map(r => m[r.d] ?? null)`；`aggregate` 略過上市前空列，不能用索引。
- `mk('dtC', true)`：與其他日圖同一個 `T`、同一個區間（`chipN`）、顯示時間軸。
- `addHistogramSeries`：`color: text2`（`css('--text2')`，淺深色跟主題；不用 `--up`／`--dn`，資料點沒有 `color` 鍵）、`priceFormat.formatter: v => fmt(v, 0) + '%'`（刻度與十字線價格標籤整數）、`priceLineVisible: false`、`lastValueVisible: false`、**`autoscaleInfoProvider: () => ({ priceRange: { minValue: 0, maxValue: 100 } })`**（縱軸固定 0～100%，R184）。
- null → whitespace 點 `{ time }`（柱留空，不補 0）。
- `anchors.push([dc, bar, R])`：十字線與其他籌碼圖同步（在其他圖移動時 `R[i]` 非 null → `setCrosshairPosition(R[i], T[i], bar)`，null → `clearCrosshairPosition()`），切換區間時由 `charts` 一併釋放重畫。
- 圖例 `#dtCL`：`${day(i, j)}<span>當沖 <b class="num">NN.NN%</b></span>`，`j = at(R, i)`（最新一天 null 時往前找最近有數字的那天，並寫那天日期）；null → `--`。

新 JS 不含 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`（node v14.17.1 實跑）。

### 2-3 `site/index.html`

- `stock.js?v=22e72f70` → **`stock.js?v=70ca8700`**（原型與乾淨副本 `stock.js` sha1 前 8 碼都是 `70ca8700`）。
- 其他 5 個 `?v=` 不變：`app.js?v=4869ad6b`、`app.css?v=d1508f41`、`tools.js?v=0a050889`、`help.js?v=2828a8d1`、`compare.js?v=f7e0bca5`；`https://` 2 個。

### 2-4 文件（F61-3）

- `README.md`：`:105` `python3 tests/test_iter60.py` 之後新增 `:106` 測試指令；第 60 輪段落之後新增 `:185` 第 61 輪段落，兩行逐字同 PM 二之一 E。
- `docs/iterations/README.md`：第 60 輪之後新增第 61 輪一行（`- 第 61 輪（2026-12-03 使用者選 F55-延伸a 當沖比率走勢，五角色）。` 開頭），寫到設計為止；PG、QA 各自接著補。

---

## 三、舊測試（正好 10 行，D350 = A 已同意，在 diff 中）

`git diff -U0 -- tests/`（不含新檔）：**`-` 10 行、`+` 4 行**，位置與 PM 二之七完全相同。

| 檔案:行 | 改前 | 改後 |
|---|---|---|
| `tests/test_iter55.py:447` | `"當沖占成交量（%，近 ${dd.length} 個交易日，${md(dd[0])}～${md(dd[dd.length - 1])}）", "空白 = 不在當沖名單（例如處置期間）、沒有成交或官方未揭露",` | `"空白 = 不在當沖名單（例如處置期間）、沒有成交或官方未揭露",`（縮排 14 格不變） |
| `tests/test_iter55.py:454` | `    o = _node(_grab(stk, "dtBars") + "\nconsole.log(JSON.stringify([dtBars([50, null, 100, 10]), dtBars([10])]));")` | 刪除 |
| `tests/test_iter55.py:455` | `    if o is not None:` | 刪除 |
| `tests/test_iter55.py:456` | `        hs = [re.findall(r'height="([\d.]+)"', x) for x in o] if o != "ERR" else None` | 刪除 |
| `tests/test_iter55.py:457` | `        if hs != [["16.00", "32.00", "3.20"], ["3.20"]] or o[0].count("<rect") != 3 or 'fill="var(--text2)"' not in o[0] or "up" in o[0] or "dn" in o[0]:` | 刪除 |
| `tests/test_iter55.py:458` | `            bad.append(("dtBars", o))` | 刪除 |
| `tests/test_iter55.py:545` | `        ("長條縱軸隨最大值縮放", check_stock, STK, 'height="${(Math.min(v, 100) * 0.32)', 'height="${(v / Math.max(...rr.filter(x => x != null)) * 32)'),` | 刪除（新圖縱軸由 `test_iter61` 鎖） |
| `tests/test_iter56.py:261` | `… ("stock.js", "22e72f70") …` | `… ("stock.js", "70ca8700") …`（只改 8 個字元） |
| `tests/test_iter57.py:139` | `OTHER_V` 中 `("stock.js", "22e72f70")` | `("stock.js", "70ca8700")` |
| `tests/test_iter60.py:190` | `("stock.js", "22e72f70")` | `("stock.js", "70ca8700")` |

- `test_iter55` 的 `import re`、`_node` 仍保留（只動同意的行）。
- PM 列為「不用改」的 `test_iter55:400、407、425、451、489、507`、`test_iter56:67、82`、`test_iter59:300`、`test_iter60:47`、`test_iter23`、`test_iter28／29／43` 都實跑通過，**沒有其他舊測試需要改**。

---

## 四、新測試 `tests/test_iter61.py`（357 行，5 個 test、反證 28 項）

沿用 `test_iter28`（`_grab`、`HELPERS`）、`test_iter43`（`_inner`、假 `LightweightCharts` 寫法）、`test_iter52`（`_grab_py`、`_fn`、`_mut`）、`test_iter56`（`_node`，例外 → `"ERR"`）。

| test | 驗收 | 內容 |
|---|---|---|
| `test_export` | 1～6 | `check_export_src`：A-1 兩行逐字且 `"ra"` 在 `export.py` 只出現 1 次（在 `dt_stock` 內）；把 `ra` 那行拿掉後 `dt_stock` 的 sha1 = 改前 `d1188e0632aa`（其他行逐字不變）；`_load_dt`（`b111764b370b`）、`dt_note`（`04ea8b5c10d5`）雜湊不變；`SELECT` 59；A-2 那行逐字、前一行 `news = news_state(`、後一行 `prof = _load_profile(`。`check_since`：把呼叫那行的引數拿出來執行（3 檔假行情，最早 2025-10-30、最新日 12/03）→ 起點 2025-10-30，並確認 `_load_dt` 把起點傳給兩段 SQL。`check_dt`（直接執行 `dt_stock`，30 天假資料：成交 0、成交 None、2 天不在名單、最後一天在 `top` 之後）：`ra` 長 30、逐格 = 獨立算式、指定 5 格 None、`ra` 中 ≤ `top` 的最後 20 格 = `rr`；鍵順序 `d…n20, ra, v, b, s, ns`；4 種情境下除 `ra` 外與改前 `dt_stock`（由原始碼去掉 `ra` 那行重建）輸出完全相同；回傳 None 的兩種情況不變。再跑 `test_iter55.check_export` |
| `test_page` | 7～21 | `check_src`：沒有 `dtBars`／`近 ${dd.length} 個交易日`；C-2、C-3、C-4 逐字，C-4 緊接借券圖之後、`charts = anchors.map` 之前；C-3 緊接暫停先賣後買那行；`dtNote`／`dtCards`／`dtFoot`／暫停那行雜湊 = 改前（`71e525808f49`）；再跑 `test_iter55.check_stock`（含位置）。`check_html`（node 執行當沖段實際程式）：7 種 `dt`——有空白、只有 `dt.d` 之後空白、沒有空白、全 null、沒有 `ra`（舊 JSON）、沒有 `dt`、`ns` → HTML 逐字（驗收 9 的 `chLeg` 字串、「空白」說明只在 ≤ `dt.d` 有 null 時出現、沒有 `ra` 不出錯）。`check_chart`（node 執行 `aggregate`＋`buildChip`，130 天、前 3 天上市前空列、中間 2 天 null、最後 1 天 null）：`chipN` = 20／60／120／all → 圖數 7（多 1 張）、`charts` 7、當沖圖 1 個 histogram、時間軸顯示、時間序列 = 其他日圖、資料點 = 依日期對應的 `ra`（null → `{time}`、沒有 `color` 鍵）；`color` = `--text2`、`priceLineVisible`／`lastValueVisible` false、`autoscaleInfoProvider()` = `{priceRange:{minValue:0,maxValue:100}}`、`formatter(24.79/0/100)` = `25%`／`0%`／`100%`；圖例：最後一格 null → 前一天日期與數字；最後一格有值（22:30 情境）→ 當天；十字線：在融資圖移到有值的一天 → 當沖圖 `setCrosshairPosition(R[i], T[i], 當沖柱)`，移到 null 的一天 → `clearCrosshairPosition()`，圖例 `--`；在當沖圖移動 → 融資圖跟著同一天。沒有 `dt`、`dt` 沒有 `ra` → 圖數 6（同改前）；ETF 形狀（`#cpC` 為 null、沒有 `insti`）→ 當沖圖照樣產生（3 張 vs 沒有 `dt` 2 張） |
| `test_data` | 31～33 | 讀實際 `site/data/stocks/`、`etfp/`：`dt.d` 等於 `latest.json` 的當沖日的檔（這次匯出寫的檔）都要有 `ra`、`len(ra) == len(prices.d)`、≤ `dt.d` 的最後 20 格 = `rr`、> `dt.d` 全 null、非 null 值 0～100 且最多 2 位小數。`dt.d` 不是最新當沖日的舊檔（例如不再匯出的 ETF `0053`）略過並印出檔數。還沒有任何 `ra`（PG `export` 前）→ 印「略過」 |
| `test_files_words_docs` | 22、23、27、28 | `stock.js?v=` = sha1、其他 5 檔 `?v=` 逐字且等於檔案 sha1、`https://` 2 個；新文字（`export.py`、`stock.js` 含「第 61 輪」的行、C-3、C-4 全段、README 兩行）對詞表 0 命中（守則禁用詞 ∪ PM 二之八的 5 個補充詞 ∪ `test_iter55.ADVICE` ∪ `test_iter57.WORDS` ∪ `test_iter52.ADVICE` ∪ `test_iter60.WORDS`，「借券賣出」例外）、沒有 node 14 不支援語法、「第 61 輪」行數 = 6；README 兩行逐字與位置、`docs/iterations/README.md` 第 61 輪開頭 |
| `test_contrast` | 29 | 反證 28 項全擋（下表） |

- 行數 357 比 PM 估計（200～240）多，主要是 node 假圖表的完整十字線／ETF／舊 JSON 情境與 28 項反證；仍在單輪測試上限（約 580）內。
- 檔內只有詞表定義（`WORDS`）與反證「用詞（PM 二之八補充詞）」那列含詞表詞，同前幾輪測試的寫法。

### 4-1 反證（28 項，全部由 `test_iter61` 擋下；PM 二之十二要求的項目標 ★，共 20 項）

逐項確認是被「預期的檢查」擋下（不是只因例外）：除 ★9、★20 本來就該拋錯（`ERR`）之外，其他都回傳具體的不一致項目。

| # | 反證 | 擋下的檢查 |
|---|---|---|
| 1 ★ | `ra` 拿掉 | `check_dt`（`ra` None、鍵順序） |
| 2 ★ | `ra` 只取最後 20 格 | `check_dt` |
| 3 ★ | `range(len(d_) - 1)`（少一格） | `check_dt` |
| 4 ★ | `r(i) or 0`（null 補 0） | `check_dt` |
| 5 | `ra` 改 1 位小數 | `check_dt` |
| 6 ★ | `_load_dt` 起點改回 `latest_date - timedelta(days=60)` | `check_since`（執行得 10/04） |
| 7 ★ | `ra` 放到頂層（個股列加 `"ra"`） | `check_export_src` |
| 8 | 改了 `_load_dt` 本體（`>=` → `>`） | `check_export_src`（雜湊） |
| 9 ★ | 條件拿掉 `data.dt?.ra` | `check_chart`（沒有 `ra` 時拋錯） |
| 10 ★ | 用索引 `data.dt.ra[k]` 取代日期對應 | `check_chart` |
| 11 ★ | 柱加上 `--up`／`--dn` 顏色（資料點） | `check_chart` |
| 12 ★ | 柱色改 `--up` | `check_chart` |
| 13 ★ | `autoscaleInfoProvider` 拿掉 | `check_chart` |
| 14 ★ | 縱軸 0～50 | `check_chart` |
| 15 | 前端 null 補 0 | `check_chart` |
| 16 ★ | 圖不放進 `anchors` | `check_chart`（`charts` 6、十字線不同步） |
| 17 ★ | `at()` 拿掉 | `check_chart`（圖例 `--`） |
| 18 | 圖例改 1 位小數 | `check_chart` |
| 19 ★ | 「空白」說明拿掉 `<= DT.d` | `check_html` |
| 20 ★ | `DT?.ra || []` 改成 `DT.ra` | `check_html`（沒有 `ra`／沒有 `dt` 時拋錯） |
| 21 ★ | 圖標題改字（原型的「跟圖表區間」） | `check_html` |
| 22 | 圖高改 48 | `check_html` |
| 23 ★ | `dtBars` 還留著 | `check_src` |
| 24 | 改了頁尾 | `check_src`（雜湊、`test_iter55.check_stock`） |
| 25 ★ | `?v=` 沒更新 | `check_files` |
| 26 ★ | 用詞（清單中的任一詞） | `check_words` |
| 27 | 用詞（PM 二之八補充詞） | `check_words` |
| 28 | node 14 不支援 `??=` | `check_words` |

---

## 五、實跑結果

| 情況 | 結果 |
|---|---|
| 改前副本 `test_iter01`～`test_iter60` | 60 檔 0 FAIL |
| 套原型（PM 定稿字）＋ 10 行舊測試，`test_iter01`～`test_iter60` | 60 檔 0 FAIL |
| 再加 `test_iter61`、README、`docs/iterations/README.md`：`test_iter01`～`test_iter61` | **61 檔 0 FAIL**（`test_iter61` 的 `test_data` 印「略過」） |
| 模擬 PG `export` 後（只改副本 `site/data`：唯讀算出的 `ra` 插在 `dt` 的 `n20` 之後；跑完已還原） | 61 檔 0 FAIL；`test_data`：「有 ra：股票 1989 檔、ETF 369 檔；舊檔（不在這次匯出）1 檔」；故意把 3443 `ra` 一格改 0 → `test_data` 擋下 |
| 第二份乾淨副本 `git apply 03-design.diff` | 與原型 `diff -r` 0 差異；61 檔 0 FAIL；`stock.js` sha1 `70ca8700` |
| `git apply --check docs/iterations/61/03-design.diff`（正式專案根目錄） | 通過 |

指令：`for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`（無輸出 = 0 FAIL）。

---

## 六、唯讀核對（12/03 資料；驗收 31～35 的 SA 預算）

`since` = 2025-10-30；`_load_dt` 讀全期 **1.99 秒**（第 55 輪 60 天約 0.37 秒）；`top` 上市、上櫃都是 2026-12-03、`fin` 0。

| 項目 | 結果 |
|---|---|
| 有 `dt` 的檔 | 股票 **1,989**、ETF **369**（見第九節 D354：`etfp/0053.json` 是 12/02 00:14 之後沒再匯出的舊檔，`dt.d` 12/01，PG `export` 後仍是舊檔、沒有 `ra`） |
| 與目前 `site/data`（12/03 22:28 匯出）比對 | 每檔 `prices.d` 相同、`dd`／`rr` 與重算相同；≤ `dt.d` 的最後 20 格 `ra` = `rr`、> `dt.d` 全 null：**0 不一致** |
| 範圍 | 全部非 null 值都在 0～100（0 檔超過 100） |
| 2330 | 長 266、null 0、最後 3 格 `[28.33, 26.2, 24.79]`、範圍 0.64～37.76 |
| 3443 | 長 266、null **20**（2026-04-17 起…2026-12-01 止，三段同 PM）、最後 3 格 `[None, 56.76, 57.31]` |
| 5347 | 長 266、null 0、最後 3 格 `[46.97, 47.66, 28.23]` |
| 0050（`etfp/`） | 長 266、null 0、最後 3 格 `[28.51, 25.8, 20.24]`、範圍 0.99～32.6 |
| 大小（以 `_write` 的序列化方式重算） | `stocks/` 有 `dt` 的檔 46,472,805 → 49,363,496 B（**＋2,890,691**）；`etfp/` 5,506,186 → 5,959,174 B（**＋452,988**）；2330.json 32,216 → **33,775** B（＋1,559） |

---

## 七、驗收核對（50 條）

| 驗收 | 結果 |
|---|---|
| 1～6 | ✅ `test_export` |
| 7～11 | ✅ `test_page`（`check_src`、`check_html`） |
| 12～21 | ✅ `test_page`（`check_chart`）；20：`test_iter28／29／43` 0 行修改通過 |
| 22、23 | ✅ `test_files_words_docs` |
| 24 | ✅ 第一節 numstat；`collectors/` 等 0 變更 |
| 25 | ✅ 第三節：`-` 10、`+` 4 |
| 26 | ✅（SA 部分）第五節；PG `export` 前後各跑一次 |
| 27、28 | ✅ `test_files_words_docs`；本檔與 diff 新增行另以 grep 檢查（第十節） |
| 29 | ✅ 第四節 |
| 30 | ⏳ PG |
| 31～35 | ✅（SA 預算，第六節）；PG `export` 後由 `test_data` 與 QA 再核。31 的 ETF 檔數預期 **369**（D354） |
| 36 | ⏳ PG（`_load_dt` 多約 1.6 秒，預期遠低於 +10 秒） |
| 37～46 | ✅（SA 8002 原型，第八節）；⏳ QA 8001 正式實測 |
| 47 | ✅（SA 部分）0 請求、0 寫 DB |
| 48～50 | ⏳ 上線後 |

---

## 八、瀏覽器原型檢查（副本、8002、`?r=611`、模擬匯出後的 JSON）

| 項目 | 結果 |
|---|---|
| 載入 | `stock.js?v=70ca8700`；`#/stock/2330/chip` 當沖組標題 `當沖占成交量（%，縱軸固定 0～100%）`、圖高 90px、沒有舊長條；「空白」說明不出現（2330 沒有 null） |
| 區間 | 20／60／120／全部切換，當沖圖與其他籌碼圖同區間；圖例 `12/03 當沖 24.79%` |
| 十字線（Q61-3） | 滑過當沖圖 6/08：當沖 `06/08 當沖 17.82%`，收盤、融資、借券圖例同為 06/08；十字線價格標籤 `18%`、時間標籤 `2026/06/08` |
| whitespace（Q61-3） | 3443「全部」4 月中、10 月初、11 月底三段留空，沒有 0 柱；有「空白 = …」說明 |
| 縱軸（Q61-3） | `autoscaleInfoProvider` 固定 0～100 生效（2330 柱高約四分之一、3443 約一半）。**90px 高時刻度只畫出 `100%` 一條，沒有 `0%`、`50%` 標籤**（`entireTextOnly`、上下留邊後放不下）；見 D353 |
| ETF | `#/stock/0050/chip`：有當沖圖、圖例 `12/03 當沖 20.24%`，柱中性灰 |
| 舊 JSON | 副本 2317.json 換回沒有 `ra` 的原檔：當沖組 4 張卡、沒有圖、沒有標題，切換區間 0 錯誤 |
| 寬度×主題（Q61-2） | 1024／375／320 × 淺色／深色 6 組：2330、3443、0050 在 20 日與全部 `scrollWidth` = 視窗寬（0 橫向捲動）；柱在淺、深色都是 `--text2` 灰。320 寬「全部」266 根柱放在約 178px 的繪圖區，單根柱不到 1px，看得出高低區間與空白段，個別日子要靠十字線與圖例 |
| 主控台 | 0 個 JS 錯誤；唯一一筆是 SA 手動開 `#/stock/0053/chip` 時 `data/stocks/0053.json` 404（0053 已不在 ETF 清單，既有行為，與本輪無關） |
| 結束 | 8002 已關、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；視窗回 desktop＋light、該來源 localStorage 已清空；8000 沒有碰 |

---

## 九、和 PM 的差異與發現

| 項目 | PM | 本設計 | 說明 |
|---|---|---|---|
| 程式、畫面文字 | 二之一逐字 | 0 差異 | `test_iter61` 鎖住 |
| `stock.js?v=` | 以 SA 最終檔為準 | **`70ca8700`** | 同步 `index.html` 與 3 行舊測試 |
| 新測試行數 | 約 200～240 | **357** | 見第四節；仍在上限內 |
| 驗收 13 刻度例子 | `0%`、`50%`、`100%` | 實機 90px 只顯示 `100%` | formatter 輸出本身正確（測試鎖 `25%`／`0%`／`100%`）；畫面上標籤數由 Lightweight Charts 依高度決定（D353） |
| 驗收 31 ETF 檔數 | 370 | **369** | `etfp/0053.json` 是舊檔（D354） |
| 驗收 31 「每一檔都有 `ra`」 | 每一個有 `dt` 的檔 | 只算這次匯出寫的檔（`dt.d` = 最新當沖日） | 舊檔不會被 `export` 重寫（D354） |
| `docs/iterations/README.md` | PG 寫到 PG 為止 | diff 內已寫到「設計」為止 | 同第 60 輪做法；PG、QA 在同一行接著補 |

---

## 十、禁用詞檢查

- `03-design.diff` 非測試檔的新增行（`export.py`、`stock.js`、`index.html`、README 兩行、`docs/iterations/README.md` 一行、舊測試 4 行）對守則禁用詞 ∪ `test_iter61.WORDS`（106 詞）**0 命中**。
- `tests/test_iter61.py` 只有詞表定義與反證「用詞（PM 二之八補充詞）」那列含詞表詞（測試本身需要）。
- 本檔以同一詞表 grep，除了引用「借券賣出」（例外）以外 0 命中。

---

## 十一、風險

| 項目 | 處理 |
|---|---|
| 套用後沒有重跑 `export` | 新 `stock.js` 讀到舊 JSON 沒有 `ra` → 只剩卡片、沒有圖（R185，已實測 0 錯誤）；PG 步驟 6 必做，每晚排程也會帶出 `ra` |
| 瀏覽器快取舊 `stock.js` | `?v=70ca8700` 已更新；舊 `stock.js`＋新 JSON 仍有 `dd`／`rr`，照舊畫 20 日長條（D349） |
| 匯出時間、記憶體 | `_load_dt` 0.37 → 約 2 秒；當沖列由 60 天變全期（約 266 天 × 約 2,400 檔），dict 增加約數十萬筆，與 `prices` 同級 |
| 檔案大小 | `stocks/` ＋2.89 MB（＋6.2%）、`etfp/` ＋0.45 MB；每多一交易日每檔約 ＋6 B |
| 17:30～22:30 的最後一天 | `ra` 最後一格 null → 柱留空、圖例回前一天；「空白」說明不因此出現（C-3 `<= DT.d`，測試鎖住） |
| 舊檔（`0053`） | 不會有 `ra`，個股頁只剩卡片；`test_data` 略過並列出 |
| 和 12/03 晚各項確認的相依 | 本輪 `export` 晚於使用者回報（D351）；SA 階段 0 請求、0 寫 DB |

---

## 十二、PG 上線步驟（照 PM 二之三、D351）

**前提：使用者已回報 12/03 晚各項確認結果**（第 55 輪 D275、第 50 輪漲跌停第 5 晚、第 58～60 輪第一次排程）。時段 **12/04（五）白天**，避開 17:10～17:50、19:10～19:50、21:25～22:05、22:10～22:50；以 17:10 前完成套用與 `export` 為目標，來不及就延到 22:50 之後。本輪不改資料表，**不需要備份、`setup-db`、回補、外部請求**。

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續（有 `collect`／`catchup`／`history`／`export` 在跑就等它結束）；確認目前時間不在上列時段。
2. 專案根目錄：`git apply --check docs/iterations/61/03-design.diff` → `git apply docs/iterations/61/03-design.diff`（不 commit）。
3. 核對 `git diff --numstat`：`README.md` 2/0、`docs/iterations/README.md` 1/0、`site/index.html` 1/1、`site/stock.js` 11/6、`tests/test_iter55.py` 1/7、`tests/test_iter56.py` 1/1、`tests/test_iter57.py` 1/1、`tests/test_iter60.py` 1/1、`twstock/export.py` 3/2，新檔 `tests/test_iter61.py` 357 行；`shasum site/stock.js` 前 8 碼 = `70ca8700`。
4. `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 61 檔 0 FAIL（`test_iter61` 的 `test_data` 此時印「略過」）。
5. 記下改前 `stocks/`、`etfp/` 合計位元組與 `stocks/2330.json` 大小。
6. 再確認一次步驟 1 → `python3 -u -m twstock export`（只讀 DB、寫 `site/data/`），記下耗時（第 60 輪 31.6 秒，預期多約 2 秒）、rc 0、📌 當沖那行格式與檔數同改前。
7. `python3 -u tests/test_iter61.py` 應印「有 ra：股票 N 檔、ETF M 檔；舊檔（不在這次匯出）K 檔」（12/03 資料預期 1,989／369／1；12/04 資料日時以當時為準）；再跑全部 61 檔 0 FAIL。
8. 唯讀核對（PM 二之五 D 組）：大小增加 `stocks/` 2.6～3.2 MB、`etfp/` 0.40～0.52 MB、2330.json 約 33.8 KB；抽查 2330、3443、5347、0050。
9. 8001 冒煙（`python3 -u -m twstock serve --port 8001 --no-browser`，`?r=61`）：`#/stock/2330/chip` 切 20／60／120／全部、`#/stock/3443/chip`、`#/stock/0050/chip`；結束 `pkill -f "twstock serve --port 8001"`、`lsof -iTCP:8001 -sTCP:LISTEN` 無輸出；不碰 8000。
10. `docs/iterations/README.md` 第 61 輪那一行接著補 PG 部分；寫 `04-dev.md`。

- 若 `export` 時資料日已是 12/04：`prices.d` 長 267；17:30 那次之後、22:30 之前匯出時 `ra` 最後一格 null（正常）；QA 依 PM 二之五開頭重算。

---

## 需要使用者決定的事項（D353 起；目前最大 D352）

| D | 問題 | 選項 | SA 傾向 |
|---|---|---|---|
| D353 | 當沖圖高 90px 時，縱軸刻度實機只顯示 `100%` 一條（沒有 `0%`、`50%` 標籤；PM 驗收 13 的例子寫 `0%`、`50%`、`100%`） | **A** 照 PM 維持 90px（標題已寫「縱軸固定 0～100%」、柱從底部起算、圖例與十字線標籤給實際數字；同 `fhC` 外資持股圖高度）；**B** 圖高改 120px（同法人每日買賣超圖，`chLeg` 第三個參數 1 處＋`test_iter61` 2 處，畫面加高 30px；是否因此出現 `50%` 標籤需再實測） | **A**（資訊已足夠、手機畫面不再加高；QA 驗收 13 以 formatter 輸出為準，畫面只要求有 `100%` 標籤與固定縱軸） |
| D354 | `site/data/etfp/0053.json` 是 12/02 00:14 之後沒有再匯出的舊檔（`dt.d` 12/01；0053 已不在 ETF 清單），PG `export` 後仍沒有 `ra`；PM 驗收 31 寫「有 `dt` 的檔每一檔都有 `ra`」、ETF 370 檔 | **A** 驗收 31 只算這次匯出寫的檔（`dt.d` = `latest.json` 的當沖日），舊檔略過並列出檔數（`test_iter61.test_data` 已照此寫）；ETF 預期 369 檔；舊檔要不要清掉另列待辦 **B** 本輪 PG 另外刪掉 `0053.json`（超出本輪範圍、要動 `site/data` 的既有檔） | **A**（不改匯出行為；舊檔只是不會有圖，卡片照舊；是否清理不再匯出的舊檔屬另一項） |

- 下一個可用 D 編號：**D355**。
- 程式、畫面文字、舊測試 10 行都照 PM，沒有規格以外的程式變動；以上兩項只影響驗收的期望值與畫面觀感。

## 使用者決定（2026-12-03）
- D353＝A：當沖柱狀圖維持 90px（縱軸只畫出 100% 刻度，數值看十字線與圖例）。
- D354＝A：驗收 31 只算這次匯出寫的檔（ETF 369 檔），`etfp/0053.json` 舊檔略過並列出。下一個 D 從 D355。
