# 第 63 輪｜System Analyst：ROE、負債比、每股淨值近 8 季走勢（F52-延伸c）設計

- 撰寫日期：2026-12-04（週五）深夜～12-05 凌晨，台北時間。
- 輸入：`63/01-analyst.md`（F63-1～F63-4、R199～R209、Q63-1～Q63-5；D372～D379 全 A）、`63/02-pm.md`（驗收 52 條、二之一逐字、二之七舊測試 3 行、PM 自行決定 14 點照 PM、沒有新 D）、分析師 scratchpad `an63/`（`snap.pkl`、`raw/` 2023Q4 上市、上櫃原始回應）。
- 產出：本檔與 `63/03-design.diff`（543 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不改 DDL**：沒有新表、沒有改表、沒有新 SQL（`export.py` 的 `SELECT` 仍 59 個）；`docs/dblayout.md` 只改 PM 指定的 2 行（範圍與筆數，筆數先寫預期 23,483，PG 回補後以實數更正並記在 `04-dev.md`）。

### 守則與做法

- 原型在 scratchpad 副本 `sa63/`（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`，保留 `site/data`；副本內 `git init` 當 baseline，`git diff` 產生本 diff，新檔用 `git add -N`）。第二份乾淨副本 `sa63c/` 先跑改前全部測試（62 檔 0 FAIL），再實際 `git apply`，與原型 `diff -r`（排除 `.git`、`__pycache__`）**0 差異**，並在乾淨副本再跑全部測試。
- **0 個外部請求**。資料庫只有唯讀：查詢前 `pgrep -fl twstock` 只有 PID 4743 的 8000 `serve`；用正式專案 `twstock.db.connect()` 包一層「只允許 SELECT」的游標（非 SELECT 直接 `AssertionError`），以既有 `export._load_financials`、`_load_balance` 讀資料，再用既有 `parse_balance` 解析分析師存的 `an63/raw/sb05_{sii,otc}_112_04.html`，在**記憶體**中把 2023Q4 合併進 `bal`，用副本的 `bs_trend` 算 `bt`（腳本 scratchpad `sa63v/verify.py`）。沒有寫 DB、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 模擬匯出：`verify.py --write-copy` 把算出的 `bt` 插在 `bs` 之後、以 `_write` 相同序列化方式寫進**副本** `sa63/site/data/stocks/`（正式專案 `site/data` 沒有動）；跑完測試與瀏覽器後用原檔還原，副本與正式 `site/data` `diff -rq` 0 差異。
- 瀏覽器：只在副本 `sa63/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8000 沒有碰。頁面照常從 jsDelivr 載入程式庫（`index.html` 既有的 2 個 `https://`），不是資料請求。
- 正式專案只寫入本檔與 `03-design.diff`；沒有 git 寫入操作（只有 `git apply --check`）。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F63-1 | 回補 2023Q4 資產負債表（既有 `history --only balance`，PG 執行，2 次請求） | 無程式 | 0 |
| F63-2 | 新純函式 `bs_trend`；個股 JSON 在 `bs` 之後加 `bt` 一行 | `twstock/export.py` | ＋10／−0 |
| F63-3 | 新函式 `renderBt`（前置註解 1 行）＋呼叫 1 行 | `site/stock.js` | ＋24／−0 |
| F63-3 | `stock.js?v=70ca8700` → **`stock.js?v=96757972`** | `site/index.html` | ＋1／−1 |
| F63-4 | README 測試指令一行＋第 63 輪段落一行；`docs/iterations/README.md` 第 63 輪一行（寫到設計為止）；`docs/dblayout.md` 2 行 | 文件 | ＋2、＋1、＋2／−2 |
| F63-4 | 新 `tests/test_iter63.py`；舊測試 3 行（D379） | `tests/` | ＋363；＋1／−1 ×3 |

程式 **＋35／−1**（`export.py` 10、`stock.js` 24、`index.html` 改 1；PM 估 +35～50）；`export.py` 2,422 → 2,432 行、`stock.js` 1,087 → 1,111 行。`collectors/`、`catchup.py`、`fetch.py`、`health.py`、`db.py`、`__main__.py`、`app.js`、`app.css`、`help.js`、`tools.js`、`compare.js` 0 行。

---

## 二、逐檔改動

### 2-1 `twstock/export.py`（F63-2）

**`bs_trend`**（`:1685～1691`，放在 `bs_screen` 之後、`bs_note` 之前；`bs_stock`、`bs_screen`、`bs_note`、`bs_roe`、`bs_dr`、`bs_equity`、`fin_ni4`、`fin_stock`、`_load_balance` 一字不改，`test_iter63` 以改前 sha1 鎖住）：

```python
def bs_trend(cum: dict, bal: dict, tbl: str, qs: list) -> dict:
    """第 63 輪 F63-2：個股 bt（和 fin.q 逐季對齊的 ROE、負債比、每股淨值；非一般業只有 bv）。"""
    rows = [bal.get(divmod(k, 100)) for k in qs]
    bv = [_f(r and r[4]) for r in rows]
    if tbl != "ci":
        return {"bv": bv}
    return {"roe": [bs_roe(cum, bal, *divmod(k, 100))[0] for k in qs], "dr": [bs_dr(r) for r in rows], "bv": bv}
```

- 每格完全沿用既有函式（R200）：`roe[i] = bs_roe(...)[0]`（`_r1`，ROUND_HALF_UP 1 位）、`dr[i] = bs_dr(row)`（1 位，> 100 照實）、`bv[i] = _f(row[4])`（2 位；`row` 為 None → None）。
- 鍵順序固定：一般業 `roe`、`dr`、`bv`；其他業別只有 `bv`。長度 = `len(qs)`；`qs` 跳季時不補格（R199）。null 不補 0、不補前值（R202）。

**個股 JSON**（`:2168`，緊接在 `:2167` `bs` 那一行之後；`:2165～2167` `fin`、`bs` 兩行一字不改），逐字同 PM A-2：

```python
            **({"bt": bs_trend(fin[code], bal[code], fb["t"], [r[0] for r in fb["q"]])} if code in bs_all else {}),   # 第 63 輪 F63-2：近 8 季走勢（和 fin.q 對齊）
```

- `fb` 採 PM 參考寫法（沒有另算 `bt_all`）：`code in bs_all` 成立時 `bs_stock` 回傳非 None，表示 `fin.get(code)` 非空，同一個 dict 內 `fb := fin_stock(...)` 一定是本檔、非 None，`fb["t"]` = `fin_meta[code][0]`（與 `bs_all` 用的業別相同），`qs` 就是這次輸出的 `fin.q` 第 0 欄。`bal` 為 None 時 `bs_all` 為空，不會走到 `bal[code]`。
- `etfp/`、`screen.json`、`latest.json`、`bs_note` 📌 都不變。

### 2-2 `site/stock.js`（F63-3）

| 位置（改後行號） | 內容 |
|---|---|
| `:428`（新增） | C-1 呼叫行逐字：`  if (tab === 'fund' && F && data.bs && data.bt) renderBt(data.bt, F, data.bs);       // 第 63 輪 F63-3：季報卡近 8 季走勢（ROE、負債比、每股淨值）`；`:426～427` 一字不動（`test_iter52:446` 連續字串仍成立），`:429` 是 `renderBand` 那行（`test_iter37:262` 仍成立） |
| `:1018`（新增） | PM 指定的前置註解一行 |
| `:1019～1039`（新增） | `function renderBt(T, F, B)`，位於 `renderBs`（`:996`）之後、`renderRevenue`（`:1041`）之前 |

`renderBt` 行為（逐條對 PM C-2）：

1. **不畫就直接 return**（`#finBox` 和改前逐字相同）：`B.q !== Q[n - 1][0]`；`$('#finBox > .metrics.bs')` 不存在；`n < 2`；`T.bv` 不是長度 `n` 的陣列；`T.roe`、`T.dr` 存在但長度不是 `n`；`roe`／`dr`／`bv` 合起來沒有任何數字（`isNum`）。
2. **可選項目**：`T.roe && T.dr` → `[['roe','ROE'],['dr','負債比'],['bv','每股淨值']]`；否則只有 `[['bv','每股淨值']]` 且**不出切換鈕**（金控等，以及「一般業但只有 `bv`」的異常資料）。
3. **目前項目**：`localStore('btV', 第一個可選項目)`；存的值不在可選項目內 → 用第一個，**不覆寫**（實測：在 2330 選「負債比」後開 2881，`tw.btV` 仍是 `dr`）。
4. **位置**：`box.insertAdjacentHTML('afterend', …)`，插在 `.metrics.bs` 之後、「近 N 季單季 EPS（元）…」標題之前。
5. **結構**：`<div class="bt-box" style="margin-top:8px"><div class="ch-label">{segHTML('btSeg', opts, cur) 或空字串}<span id="btT">{標題}</span></div><div class="fin-bars" id="btBars">{柱}</div><div class="muted small" style="margin-top:6px">{noteHTML(short, full)}</div></div>`。`noteHTML` 以變數傳入，字面呼叫仍 8 個。
6. **切換**：`onSeg('btSeg', v => …)`：`localStore('btV', null, v)`、`#btSeg` 按鈕 `on` 跟著換、只改 `#btT` 與 `#btBars` 的 `innerHTML`（說明與其他部分不重畫、不重新綁事件）。
7. **柱**：沿用 `.fb`／`.fb-v`／`.fb-a`／`.fb-l`；`H = 80`；`mx = max(0, …非 null)`、`mn = min(0, …)`、`span = mx - mn || 1`；0 線 `<b style="top:${mx / span * H}px">`；柱 `<i style="top:…;height:…">` **沒有 class**（`.fb-a i` 既有 `var(--flat)`）；null 高度 0、數值 `--`；非 null 最少 1px；負值往下畫；季別 `qShort(fin.q[i][0])`。
8. 不用 Plotly／Lightweight Charts；不讀 `chipSeg`（R206）。

**畫面逐字**（全部同 PM C-3，`test_iter63` 逐字比對）：

| 位置 | 文字 |
|---|---|
| 切換鈕 | `ROE`、`負債比`、`每股淨值` |
| 標題 ROE／負債比／每股淨值 | `近 {n} 季 ROE（%，每一季都是往前 4 季的淨利）`／`近 {n} 季負債比（%，季底）`／`近 {n} 季每股淨值（元，季底）` |
| 標題（沒有切換鈕） | `近 {n} 季每股淨值（元，季底）；金融、保險等業別不計算 ROE 與負債比` |
| 柱上數值 | ROE、負債比 `fmt(v, 1)`；每股淨值 `|v| ≥ 100` → `fmt(v, 0)`、否則 `fmt(v, 1)`；null `--` |
| 柱 `title` | `{qName} ROE（近 4 季）{v}%`、`{qName} 負債比 {v}%`、`{qName} 每股淨值 {fmt(v, 2)} 元`；null 時數值處寫 `--` |
| 說明短句 | `灰柱只表示數值大小，不比較增減；「--」= 該季沒有資料或無法計算` |
| 說明全文 | PM C-3 那一段逐字（程式內分 3 段字串相接，相接後與 PM 全文逐字相同） |

新 JS 不含 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`（node v14.17.1 實跑）；函式名稱不以 `renderBs` 開頭（`test_iter28._grab`）。

### 2-3 `site/index.html`

- `stock.js?v=70ca8700` → **`stock.js?v=96757972`**（原型與乾淨副本 `stock.js` sha1 前 8 碼都是 `96757972`）。其他 5 個 `?v=` 不變：`app.js?v=4869ad6b`、`app.css?v=d1508f41`、`tools.js?v=0a050889`、`help.js?v=2828a8d1`、`compare.js?v=f7e0bca5`；`https://` 2 個。

### 2-4 文件（F63-4）

- `README.md`：`:107` `python3 tests/test_iter62.py` 之後新增 `:108` 測試指令；第 62 輪段落之後新增 `:189` 第 63 輪段落；兩行逐字同 PM 二之一 E。
- `docs/iterations/README.md`：第 62 輪之後新增 `:55` 第 63 輪一行（開頭 `- 第 63 輪（2026-12-04 使用者選 F52-延伸c ROE、負債比多季走勢，五角色）。`），寫到設計為止；PG、QA 在同一行接著補。
- `docs/dblayout.md`（DDL 小節 0 變更）：

| 行 | 改前 | 改後 |
|---|---|---|
| `:47` | `\| 基本面 \| [`quarterly_balance`](#quarterly_balance) \| 資產負債表（季底時點） \| 52 \| 21,509 \|` | `… \| 52 \| 23,483 \|` |
| `:762` | `…跟著季報收集一起抓。約 21,509 筆（2024 Q1～2026 Q3）。` | `…跟著季報收集一起抓。約 23,483 筆（2023 Q4～2026 Q3；2023 Q4 是第 63 輪回補，只用於 2024 Q4 ROE 的一年前同季權益）。` |

- 23,483 = 12/05 唯讀 SELECT 的 21,513 列 + 分析師回應解析的 1,970 家（PM 預期值）。**PG 回補後以 `SELECT COUNT(*) FROM quarterly_balance` 實數更正這 2 處**（`test_iter63` 只鎖格式 `[\d,]+`，改數字不會失敗），並記在 `04-dev.md`。
- `__main__.py` 說明 0 行（`history --only balance` 既有）。

---

## 三、舊測試（正好 3 行，D379 = A 已同意，在 diff 中）

`git diff -U0 -- tests/`（不含新檔）：**`-` 3、`+` 3**，每行只換 8 個字元 `70ca8700` → `96757972`。

| 檔案:行 | 改前（片段） | 改後 |
|---|---|---|
| `tests/test_iter56.py:261` | `… ("stock.js", "70ca8700") …` | `… ("stock.js", "96757972") …` |
| `tests/test_iter57.py:139` | `OTHER_V` 中 `("stock.js", "70ca8700")` | `("stock.js", "96757972")` |
| `tests/test_iter60.py:190` | `("stock.js", "70ca8700")` | `("stock.js", "96757972")` |

- PM 列為「不用改」的鎖定（`test_iter52:346～353、380、445～448、528`、`test_iter37:261～262`、`test_iter12:108`、`test_iter57:200～201`、`test_iter60:47`、`test_iter23`、`test_iter50:378`、`51:503`、`52:511`、`53:533`、`54:410`、`test_iter59:472`、`test_iter61:279、338`、`test_iter61`／`62` 的 README 行位置）全部實跑通過，**沒有其他舊測試需要改**。

---

## 四、新測試 `tests/test_iter63.py`（363 行，5 個 test、反證 40 項）

沿用 `test_iter28._grab`、`test_iter52`（`_grab_py`、`_fn`、`_mut`、`B`、`AT`、`check_card`）、`test_iter56._node`（例外 → `"ERR"`）、`test_iter61.WORDS`（106 詞）與 `NODE14`、`SELECTS`。不連網、不連資料庫。

| test | 驗收 | 內容 |
|---|---|---|
| `test_export` | 1～8 | `check_export`（執行原始碼中的 `bs_trend`）：手算例 `qs = [202404, 202502, 202503, 202602, 202603]`（跳季）→ `roe [31.3, 55.0, None, None, None]`（31.25 進位為 31.3）、`dr [112.5, 12.3, 112.5, 35.2, None]`（12.25 → 12.3、> 100 照實）、`bv [18.5, 18.5, 18.5, 18.46, None]`（18.456 → 18.46）；每格 = 同季 `bs_roe`／`bs_dr`／`_f`；a、c、i、e 四種 null（`dr`、`bv` 照算）、負值 ROE −4.4、空 `qs`；其他 5 種業別只有 `bv`；12 季假資料經 `fin_stock` 得 8 季，最後一格 = `bs_stock` 的 `roe`／`dr`／`bv`、第 −5 格 = `roep`／`drp`／`bvp`、2024Q4 ROE 用到 2023Q4 權益。`check_wiring`：`bt` 行逐字且緊接 `bs` 行、`"bt"` 只出現 1 次、docstring 逐字；把 `bt` 行的運算式取出在假名稱空間執行（有 `bs` → `{"bt": …}`、`code` 不在 `bs_all` → `{}`、`fh` → 只有 `bv`）；`SELECT` 59；9 個既有函式 sha1 = 改前 |
| `test_page` | 9～22 | `check_card`（node 執行 `localStore`、`segHTML`、`onSeg`、`renderFin`、`renderBs`、`renderBt` 實際程式，`$`／`document`／`localStorage` 用替身）：15 種情境——一般業預設 ROE、存 `dr`、存 `bv`、存不存在的值（不覆寫）、金控存 `dr`（不出切換鈕、不覆寫）、一般業只有 `bv`；不畫 7 種（`bs.q` 不同、只有 1 季、`bv` 長度不同、`roe` 長度不同、全部 null、沒有 `.metrics.bs`、`renderBs` 有畫但傳給 `renderBt` 的 `bs.q` 不同）＝ `#finBox` 逐字等於只跑 `renderFin`＋`renderBs`；3 季且 ROE 全 null（照畫 3 根 `--`、標題 `近 3 季`）；切換到 `dr` 後 `tw.btV = dr`、按鈕 `on` 只在 `dr`、只設定 `#btT` 與 `#btBars`、`#finBox` 其他部分不變。每根柱以 Python 獨立算出 `title`、柱上數值、0 線、`top`、`height`、季別逐項比對（含 0.004 → 最少 1px、1,234.4 → `1,234`、99.96 → `100.0`、負值在 0 線下）；區塊在 `.metrics.bs` 之後、EPS 標題之前，`after` 去掉區塊後 = `before`；輸出不含 `undefined`、`NaN`、`var(--up)`／`var(--dn)`。`check_src`：C-1 行逐字、緊接 `renderBs` 行；前置註解逐字；函式順序；`noteHTML` 字面 8 個；`renderFin`（`bbcdf90c627c`）、`renderBs`、`renderRevenue` sha1 = 改前；`<i` 沒有 class；node 14 語法。再跑 `test_iter52.check_card` |
| `test_files_words_docs` | 23、27、28 | `?v=` = sha1、其他 5 檔逐字、`https://` 2；新文字（含「第 63 輪」的行、`bs_trend`、`renderBt`、標題、短句、全文、README 兩行、`docs/iterations/README.md` 第 63 輪、`docs/dblayout.md` 兩行）對 `WORDS`（「借券賣出」例外）0 命中；README 兩行逐字與位置、`docs/iterations/README.md` 開頭與位置、`docs/dblayout.md` 兩行格式；「第 63 輪」在 `export.py`、`stock.js` 各 2 行 |
| `test_data` | 38～41 | 讀實際 `site/data/stocks/`：還沒有任何 `bt` → 印「略過」。有 → 每檔 `bt` ⇔ `bs`、`bt` 緊接 `bs`、鍵依業別、長度 = `len(fin.q)`、最後一格 = `bs`、第 −5 格 = `*p`、小數位數；`fin.q` 為 202404～202603 時 2330、2881 逐值同 PM。比 `latest.json` 早 1 小時以上的檔視為不再匯出的舊檔，略過並印檔數（D380） |
| `test_contrast` | 29 | 反證 40 項全擋（下表） |

- 行數 363 比 PM 估計（250～330）多，主要是 node 15 種情境與 40 項反證；仍在上限（約 580）內。
- 檔內只有詞表引用（`WORDS = T61.WORDS`）與反證「用詞」兩列以程式取詞表中的詞，**沒有寫出任何詞表詞的字面**。

### 4-1 反證（40 項；PM 二之十二要求的標 ★，共 28 項）

逐項確認是被「預期的檢查」擋下：除「陣列少最後一格」由 `check_export` 的長度比對擋下（先比對整體相等再逐格，不靠例外）外，全部回傳 `False` 或具體命中。

| # | 反證 | 擋下的檢查 | # | 反證 | 擋下的檢查 |
|---|---|---|---|---|---|
| 1 ★ | `bt` 拿掉 | `check_wiring` | 21 ★ | 全部 null 仍畫 | `check_card` |
| 2 ★ | `bt` 放進 `bs` 內 | `check_wiring` | 22 ★ | 只有 1 季仍畫 | `check_card` |
| 3 ★ | `bt` 放在 `bs` 之前 | `check_wiring` | 23 ★ | `H` 改 110 | `check_card` |
| 4 | `bt` 不限有 `bs` 的檔 | `check_wiring` | 24 ★ | 0 線不跟負值 | `check_card` |
| 5 ★ | 非一般業也輸出 `roe`／`dr` | `check_export` | 25 ★ | null 畫成高度 1 | `check_card` |
| 6 ★ | `qs` 改成 `sorted(cum)[-8:]` | `check_wiring` | 26 | 每股淨值 ≥ 100 不取整數 | `check_card` |
| 7 ★ | ROE 改用單季年化 | `check_export` | 27 | `title` 每股淨值 1 位 | `check_card` |
| 8 ★ | `roe` 用 `_f`（2 位） | `check_export` | 28 | 切換時重畫整個卡片 | `check_card` |
| 9 ★ | `bv` 用 1 位 | `check_export` | 29 ★ | 標題改字 | `check_card` |
| 10 ★ | null 補 0 | `check_export` | 30 ★ | 說明改字 | `check_card` |
| 11 ★ | 陣列少最後一格 | `check_export` | 31 ★ | `noteHTML` 改字面（字面數 9） | `check_src` |
| 12 ★ | 對齊錯一格 | `check_export` | 32 ★ | 位置放到 EPS 柱之後 | `check_card` |
| 13 | 改了 `bs_stock` | `check_wiring`（sha1） | 33 | 呼叫行換位置 | `check_src` |
| 14 ★ | 柱加 `up` class | `check_card` | 34 | 改了 `renderBs` | `check_src`（sha1） |
| 15 ★ | 拿掉 `localStore` 記憶 | `check_card` | 35 | node 14 不支援 `??=` | `check_src` |
| 16 | 切換不存 | `check_card` | 36 ★ | `?v=` 沒更新 | `check_files` |
| 17 ★ | 存的值不適用時覆寫 | `check_card` | 37 ★ | 用詞（清單中的任一詞） | `check_words` |
| 18 ★ | 金控也出切換鈕 | `check_card` | 38 | 用詞（單字詞） | `check_words` |
| 19 ★ | `B.q` 條件拿掉 | `check_card` | 39 | README 行改位置 | `check_docs` |
| 20 ★ | 長度檢查拿掉 | `check_card` | 40 | `dblayout` 範圍沒改 | `check_docs` |

- 第 19 項：原型第一版的測試沒擋下（`bs.q` 不同時 `renderBs` 也不畫、`.metrics.bs` 不存在，`renderBt` 本來就會因第二個條件 return）；補上「`renderBs` 有畫、但傳給 `renderBt` 的 `bs` 季別不同」情境後擋下。第 24、25、31 項的改壞字串須包含 `renderBt` 獨有的上下文（`renderFin`／`renderBs` 有相同片段），已在測試內處理。

---

## 五、實跑結果

| 情況 | 結果 |
|---|---|
| 乾淨副本改前 `test_iter01`～`test_iter62` | 62 檔 0 FAIL |
| 原型（程式＋3 行舊測試＋`test_iter63`＋文件），`site/data` 為現況（沒有 `bt`） | 63 檔 0 FAIL；`test_iter63.test_data` 印「略過」 |
| 模擬回補＋匯出後（只改副本 `site/data/stocks`；跑完已還原） | 63 檔 0 FAIL；`test_data`：「有 bt：1,987 檔（= 有 bs）；一般業 8 季 ROE 都有值 1,812 檔；舊檔（不在這次匯出）0 檔」 |
| 第二份乾淨副本 `git apply 03-design.diff` | 與原型 `diff -r` 0 差異；63 檔 0 FAIL；`test_iter63` 反證 40／40；`stock.js` sha1 `96757972` |
| `git apply --check docs/iterations/63/03-design.diff`（正式專案根目錄） | 通過 |

指令：`for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`（無輸出 = 0 FAIL）。

---

## 六、唯讀核對與模擬回補（驗收 33～42 的 SA 預算）

- 12/05 SELECT：`quarterly_balance` **21,513** 列、2024Q1～2026Q3（各季 1,857～1,988 列）、2023 年 0 列；分析師回應解析 2023Q4 上市＋上櫃 **1,970** 家，全部是 `fin`／`bal` 既有代號 → 模擬總列數 **23,483**。
- 以 DB 現況重算 `bs_stock` 與目前 `site/data` 的 `bs` 1,987 檔 **0 不一致**（確認 12/04 22:16 匯出後資料沒變）；模擬回補後 `bs` 仍 0 變動（R201：`bs` 只用本季與去年同季）。

| 項目 | 模擬回補後 |
|---|---|
| 有 `bt` | **1,987** 檔（= 有 `bs`）：一般業 1,945、金控 13、銀行 10、證券 10、保險 5、其他 4 |
| 一致性 | 每檔 `bt.*[-1] == bs.*`、第 −5 格 == `*p`、長度 == `len(fin.q)`：**0 不一致** |
| 一般業 ROE 非 null 格數 | 8 格 **1,812**、7 格 29、6 格 44、5 格 28、4 格 15、3 格 6、2 格 6、1 格 2、0 格 3（同分析師 1-2；PM 驗收 41：1,790～1,830、全 null ≤ 5） |
| 2024Q4 ROE | `fin.q` 含 2024Q4 的一般業 1,941 檔中可算 **1,927**（PM 驗收 36：約 1,927 ± 10） |
| 2330 | `roe [30.3, 31.9, 34.9, 35.3, 35.4, 36.9, 40.6, 42.5]`、`dr [35.4, 35.5, 34.1, 31.5, 31.2, 31.5, 30.9, 29.9]`、`bv [165.37, 176.0, 176.65, 192.74, 208.99, 227.17, 248.05, 269.85]`（同 PM） |
| 2881（金控） | `{"bv": [62.3, 59.88, 53.47, 61.8, 62.96, 65.3, 81.22, 85.91]}`（同 PM） |
| 1101 | `roe [4.7, 4.0, 3.5, -2.3, -4.8, -4.6, -4.1, 1.2]`（同 PM）、`dr [48.1, 49.1, 51.2, 51.7, 50.3, 49.0, 49.8, 49.5]`、`bv [32.09, 33.02, 28.5, 29.05, 30.14, 31.39, 30.86, 31.24]` |
| 2412 | `dr [25.5, 24.0, 30.3, 23.9, 25.2, 24.9, 31.0, 25.1]`、`bv [49.62, 50.97, 47.28, 48.55, 49.79, 51.09, 47.26, 48.75]`（第 2 季負債比升、每股淨值降，R204） |
| 2317／5347 | `roe` 2317 `[9.7, 11.0, 12.2, 11.8, 11.1, 11.5, 12.6, 12.9]`；5347 `[12.8, 14.3, 16.9, 15.3, 12.4, 11.5, 14.3, 15.8]` |
| `fin.q` 2～7 季例 | 1623（7 季，第 5 格 ROE null）、2237、2249、2938、3485、3717、4169、4178 |
| 大小（`_write` 相同序列化） | `stocks/` 有 `bs` 的 1,987 檔 49,450,013 → 49,749,343 B（**＋299,330**，驗收 42：0.25～0.35 MB）；2330.json 33,815 → **33,979** B（＋164，驗收 42：130～170） |

- 匯出耗時：`bs_trend` 是純函式（每檔 ≤ 8 季 × 3 值，沒有 SQL），預期增加遠小於 1 秒；正式耗時由 PG `export` 記錄（驗收 37）。

---

## 七、瀏覽器原型檢查（副本、8002、`?r=631`、模擬匯出後的 JSON）

| 項目 | 結果 |
|---|---|
| 載入 | `stock.js?v=96757972`；`#/stock/2330/fund` 3 格之下有走勢區塊，預設 ROE、切換鈕 `ROE`（on）／`負債比`／`每股淨值`，標題 `近 8 季 ROE（%，每一季都是往前 4 季的淨利）`，8 根柱 `24Q4`～`26Q3`、數值 30.3～42.5（驗收 43） |
| 切換與記住 | 點「負債比」→ 柱與標題換、`tw.btV = dr`；換到 2881、1101、1623 再回 2330 仍是負債比；重新整理後仍是上次選項（驗收 44） |
| 金控 | 2881 沒有切換鈕，標題 `近 8 季每股淨值（元，季底）；金融、保險等業別不計算 ROE 與負債比`；開過 2881 後 `tw.btV` 仍是 `dr`（不覆寫） |
| 負值 | 1101 ROE：0 線在 39.6px（約一半），4 根負值柱從 0 線往下、柱上 `-2.3`、`-4.8`、`-4.6`、`-4.1`；`title` 例 `2025 Q4 ROE（近 4 季）-4.8%` |
| 不滿 8 季 | 1623：7 根柱、標題 `近 7 季 …`，第 5 格 `--`（2025Q4 缺一年前同季權益） |
| 舊快取 | 副本 2317.json 換回沒有 `bt` 的原檔：沒有走勢區塊，3 格與 EPS 柱照常，0 錯誤（驗收 49） |
| 寬度 × 主題 | 1024／375／320 × 淺色／深色 6 組，2330、2881、1101、1623、2317：`scrollWidth` = 視窗寬（0 橫向捲動），走勢區塊內 0 個元素超出 `#finBox`；柱色淺色 `rgb(109,109,109)`、深色 `rgb(138,138,138)`（= 各主題 `--flat`，不是漲跌色）（驗收 46、47） |
| 320 寬 | 切換鈕自成一列（高 40px），標題換到下一列；柱上數值 8 根都沒有被截斷（每股淨值 ≥ 100 取整數後最寬是 `270`） |
| 高度（Q63-2） | 走勢區塊：1024 寬 173px（每股淨值、沒有切換鈕 159px）；375／320 寬 219px（切換鈕與標題分兩列，沒有切換鈕 195px）。1024 寬 2330 `#finBox` 712px、左側 `#revBox` 706px，兩卡高度相近（改前季報卡比月營收卡矮約 170px） |
| 主控台 | 6 組 0 個 JS 錯誤、`read_console_messages` 0 筆錯誤 |
| 結束 | 8002 已關、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；視窗回 desktop＋light；8002 來源 localStorage 已清空（含 `tw.btV`、`tw.theme`）；副本 `site/data` 已還原；8000 沒有碰 |

---

## 八、驗收對照（52 條）

| 驗收 | SA 結果 |
|---|---|
| 1～8 | ✅ `test_export`（`check_export`、`check_wiring`） |
| 9～22 | ✅ `test_page`；21：`test_iter52` 0 行修改通過、`renderFin` sha1 `bbcdf90c627c` |
| 23 | ✅ `check_files`（`96757972`） |
| 24 | ✅ 第一節 numstat；禁改檔 0 變更 |
| 25 | ✅ 第三節：`-` 3、`+` 3 |
| 26 | ✅（SA 部分）第五節；⏳ PG 回補前、`export` 後各跑一次 |
| 27、28 | ✅ `test_files_words_docs`；本檔與 diff 新增行另以 grep 檢查（第十節） |
| 29、30 | ✅ 第四節；`test_iter63` 不連網、不連 DB |
| 31～37 | ⏳ PG（SA 預算見第六節：23,483 列、2024Q4 可算 1,927） |
| 38～42 | ✅（SA 模擬，第六節）；⏳ PG `export` 後由 `test_data` 與 QA 再核 |
| 43～49 | ✅（SA 8002 原型，第七節）；⏳ QA 8001 正式實測 |
| 50 | ✅（SA 用 8002，已關、已還原）；⏳ QA |
| 51 | ✅（SA 部分）0 請求、0 寫 DB |
| 52 | ⏳ 上線後 |

---

## 九、和 PM 的差異與發現

| 項目 | PM | 本設計 | 說明 |
|---|---|---|---|
| 程式、畫面文字 | 二之一逐字 | 0 差異 | `test_iter63` 鎖住 |
| `stock.js?v=` | 以 SA 最終檔為準 | **`96757972`** | 同步 `index.html` 與 3 行舊測試 |
| 程式行數 | `export.py` +10～15、`stock.js` +25～35 | +10、+24 | |
| 新測試行數 | 250～330 | **363** | 見第四節；在上限內 |
| 走勢區塊高度 | 約 +130px（二之十第 7 點） | 1024 寬 173px、375／320 寬 219px | 含標題列（切換鈕 32～40px）與說明列；1024 寬兩卡反而變得等高（第七節）。只影響觀感，不另列 D |
| 驗收 19 `B.q` 條件 | 列為不畫情況 | `.metrics.bs` 條件已涵蓋一般情況；測試另加「`renderBs` 有畫、`renderBt` 收到不同季別」情境才擋得下反證 | 第四節 4-1 |
| `test_data` 舊檔 | 沒有 `bt` 時印「略過」 | 另把比 `latest.json` 早 1 小時以上的檔視為舊檔並略過 | 現在 0 檔；避免日後有股票不再匯出時 `bs` ⇔ `bt` 檢查誤報（D380） |
| `docs/dblayout.md` 筆數 | `{N}` 先寫 23,483 | 23,483 | 現況總列數是 21,513（`dblayout` 原寫 21,509 是第 52 輪的數字）；PG 回補後以實數更正 |

---

## 十、禁用詞檢查

- `03-design.diff` 所有新增行（含測試）對守則禁用詞 ∪ `test_iter61.WORDS`（106 詞，含單字詞；「借券賣出」例外）以 Python 子字串比對：**0 命中**（反證「用詞」兩列以程式從詞表取詞，沒有字面）。
- 本檔以同一詞表 grep：0 命中。

---

## 十一、風險

| 項目 | 處理 |
|---|---|
| 套用後回補被擋、先 `export` | 2024Q4 ROE 全 null（`--`），其他 7 季正常；PM 二之十第 13 點：回補後才 `export` |
| 套用後沒有 `export` | 新 `stock.js` 讀舊 JSON 沒有 `bt` → 不畫走勢、0 錯誤（已實測） |
| 瀏覽器快取舊 `stock.js` | `?v=96757972` 已更新；舊 `stock.js`＋新 JSON 不讀 `bt`，照舊 |
| `localStorage` 被封鎖 | `localStore` 回傳預設值（既有 try/catch），切換照常、不記住 |
| 匯出大小 | `stocks/` ＋0.30 MB（＋0.6%） |
| 12/07（一）晚的各項確認 | 本輪不改收集、`check`、資料表結構、`latest.json`、`screen.json`；2023Q4 列不進 `check` 季報行（只看最新季） |
| 回補與使用者手動收集同時 | `history` 拿收集鎖（印 `⏭️` 並結束）；PG 動手前 `pgrep` |

---

## 十二、PG 上線步驟（照 PM 二之二、二之十一；D377 = A，不等 12/07 晚）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束（每晚收集由使用者手動執行，不確定時先問）。
2. `python3 -m twstock backup`：記錄備份檔名、大小、`RESTORE VERIFYONLY` 結果；失敗就停下。
3. 專案根目錄：`git apply --check docs/iterations/63/03-design.diff` → `git apply docs/iterations/63/03-design.diff`（不 commit）。核對 `git diff --numstat`：`README.md` 2/0、`docs/dblayout.md` 2/2、`docs/iterations/README.md` 1/0、`site/index.html` 1/1、`site/stock.js` 24/0、`tests/test_iter56.py` 1/1、`tests/test_iter57.py` 1/1、`tests/test_iter60.py` 1/1、`twstock/export.py` 10/0，新檔 `tests/test_iter63.py` 363 行；`shasum site/stock.js` 前 8 碼 = `96757972`。
4. `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 63 檔 0 FAIL（`test_iter63.test_data` 印「略過」）。
5. 唯讀 SELECT 回補前列數：總數與 `fin_year*10+fin_quarter` 分組列數（驗收 33、34 的基準；12/05 為 21,513）。
6. 再 `pgrep -fl twstock` → 回補（2 次請求）：

   ```
   python3 -u -m twstock history --start 2023-10-01 --end 2023-12-31 --only balance 2>&1 | tee logs/backfill_balance_63.log
   ```

   停止條件（**不重試**，停下回報）：「待抓」不是 2 次；`⏭️  另一個收集程序正在執行`；任一行有 `❌`／`⚠️`；任一 📑 行有「略過 K 家」；上市不在 1,070～1,095、上櫃不在 878～898、新增合計不在 1,950～1,990；沒有 `🎉`；被權限擋下。
7. 唯讀核對（驗收 32～36）：2023Q4 上市、上櫃列數 = log；總列數 = 回補前 + N + M（預期 23,483）；其他 11 季列數不變；2330 2023Q4 = 資產 5,532,371,215、負債 2,049,108,368、母公司權益 3,458,913,627、權益總計 3,483,262,847、每股淨值 133.38；2881 每股淨值 54.91；`bs_roe` 重算 2330 2024Q4 = 30.3、一般業 2024Q4 可算約 1,927 檔。不符就停下，不 `export`。
8. 把 `docs/dblayout.md` `:47`、`:762` 的 23,483 改成第 7 步的實數（若不同），記在 `04-dev.md`。
9. 記下 `stocks/` 合計與 `2330.json` 大小 → `pgrep` → `python3 -u -m twstock export 2>&1 | tee logs/iter63_pg_export.log`：rc 0、耗時（第 61 輪 33.8 秒，預期多不到 1 秒）、📌 資產負債表那行格式同改前（驗收 37～42）。
10. 全部測試再跑一次：`test_iter63.test_data` 應印「有 bt：1,987 檔（= 有 bs）；一般業 8 季 ROE 都有值 1,812 檔；舊檔（不在這次匯出）0 檔」（以當時資料為準）；63 檔 0 FAIL。
11. 8001 冒煙（`python3 -u -m twstock serve --port 8001 --no-browser`，`?r=63`）：`#/stock/2330/fund`（切三項）、`#/stock/2881/fund`、`#/stock/1101/fund`、`#/stock/1623/fund`（7 季）；結束 `pkill -f "twstock serve --port 8001"`、`lsof -iTCP:8001 -sTCP:LISTEN` 無輸出；`localStorage` 設回 `{"tw.todayTab":"ov","tw.stockTab":"k"}`（移除 `tw.btV`）；不碰 8000。
12. `docs/iterations/README.md` 第 63 輪那一行接著補 PG 部分；寫 `04-dev.md`。

- **不做**：`setup-db`、`collect`、`catchup`、git commit／push。

### 被權限擋下時（第 6 步）：請使用者在終端機執行

PG 不繞過、不改寫指令，停在第 6 步，請使用者在終端機執行下面這一行，貼回輸出後 PG 從第 7 步繼續（回補前不 `export`）：

```
cd /Users/wudongliang/ClaudeWorkSpace/tw-stock && python3 -u -m twstock history --start 2023-10-01 --end 2023-12-31 --only balance 2>&1 | tee logs/backfill_balance_63.log
```

- 預期輸出：`📑 資產負債表：待抓 2 次（季別 × 市場）；⏱️  預估約 0.1 分鐘`、`    📑 TWSE 2023Q4 資產負債表：回應 N 家，新增或更正 N 家`、`    📑 TPEx 2023Q4 資產負債表：回應 M 家，新增或更正 M 家`、`🎉 補抓完成！`（分析師實測 N = 1,082、M = 888；約 10 秒）。

---

## 需要使用者決定的事項（D380 起；目前最大 D379）

| D | 問題 | 選項 | SA 傾向 |
|---|---|---|---|
| D380 | `test_iter63.test_data` 遇到「有 `bs` 但沒有 `bt`」的檔：日後若有股票不再被匯出，它的舊檔留在 `site/data/stocks/`（有第 52 輪 `bs`、沒有 `bt`），PM 驗收 38「有 `bt` 的檔數 = 有 `bs` 的檔數」會誤報（現在 0 檔，2,002 檔都是 12/04 22:16 那次寫的） | **A** 比 `latest.json` 修改時間早 1 小時以上的檔視為舊檔，略過並印出檔數（同第 61 輪 D354 的精神；已照此寫）；**B** 照 PM 字面不排除（舊檔出現時測試失敗，由人工判斷） | **A**（只放寬「不在這次匯出」的檔；這次匯出寫的檔仍逐檔檢查 `bs` ⇔ `bt`） |

- 下一個可用 D 編號：**D381**。
- 程式、畫面文字、舊測試 3 行都照 PM，沒有規格以外的程式變動。

## 使用者決定（2026-12-05，使用者不在，照 SA 傾向）
- D380＝A：`test_data` 把比 `latest.json` 早 1 小時以上的檔視為舊檔，略過並印出檔數。下一個 D 從 D381。
