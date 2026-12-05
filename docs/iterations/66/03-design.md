# 第 66 輪｜System Analyst：網站小項整理（既有用詞改字、個股頁暫停先賣後買標籤）設計

- 撰寫日期：2026-12-05（六），台北時間；HEAD = 26b4dbd，工作目錄只有 `docs/iterations/66/` 未追蹤。
- 輸入：`66/01-analyst.md`（F66-1～F66-3、R232～R239、Q66-1～Q66-3；D404～D412 全 A）、`66/02-pm.md`（驗收 42 條、二之一逐字、二之七舊測試 9 行、PM 自行決定 8 點、D413 = A：`README.md:223` 一併改）、原型 scratchpad `an66/protoA.diff`、PM 副本 `pm66/`。格式參考 `65/03-design.md`。
- 產出：本檔與 `66/03-design.diff`（496 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`app.css`、`tools.js`、`help.js`、`compare.js` 0 行。

### 守則與做法

- 原型在 scratchpad 副本 `sa66/repo/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`；副本內 `git init` 當 baseline，新檔 `git add -N` 後 `git diff` 產生本 diff）。副本跑測試時設 `DB_SERVER=127.0.0.1,9`，不連資料庫。改動前 `test_iter01`～`test_iter65` 65 檔 **0 FAIL**。
- 第二份乾淨副本 `sa66c/`（同樣 rsync）：`git apply --check` → `git apply` → 與原型 `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → 66 檔 **0 FAIL**（第五節）。
- 正式專案：只跑 `git apply --check docs/iterations/66/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa66/repo/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8002 來源 `localStorage.clear()`（結果 `{}`）、視窗重設 desktop＋light、分頁關閉；8000 沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F66-1 | 既有用詞改字（PM 二之一 A、B、D） | `site/app.js`、`site/stock.js:320`、`README.md:223、224` | `app.js` 6／6 |
| F66-2 | 頁首「暫停先賣後買 M/D」標籤（PM 二之一 C） | `site/stock.js:337` | `stock.js` 2／2（含 F66-1 的 320 行） |
| F66-3 | 待辦清理 | `02-pm.md` 第三節（本檔不另改） | 0 |
| F66-4 | `app.js?v=34eb009e` → **`acde7843`**、`stock.js?v=96757972` → **`049b4b33`** | `site/index.html` | 2／2 |
| F66-4 | README 223、224 改字＋測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 66 輪 1 行（寫到設計為止） | 文件 | README 4／2；1／0 |
| F66-4 | 新 `tests/test_iter66.py`；舊測試 9 行（D409） | `tests/` | ＋241；＋9／−9 |

程式改 10 行（`app.js` 6、`stock.js` 2、`index.html` 2），新增 0 行，遠低於上限 770；新測試 241 行（PM 估 100～150，上限 580，第九節第 1 點）。

---

## 二、逐檔改動

### 2-1 `site/app.js`（6 行，F66-1）

照 PM 二之一 A 逐字；和原型的差異只有 1494 行的 ★「被動**地**用來增加持股」。改後整檔 sha1 前 8 碼 `acde7843`，和 PM 副本 `pm66/app.js` 逐位元相同（`cmp` 無差異）。

| 行 | 改後片段 |
|---|---|
| 1479 | `title="風險檢查，不是買賣訊號"` |
| 1494 | `申購的資金會被動地用來增加持股，` |
| 1644 | `申購的資金會由經理人用來增加持股，所以多檔單位數同時增加的日子，「合計增持」會偏多，` |
| 1657 | `tbl('主動 ETF 合計增持', R.buy)}${tbl('主動 ETF 合計減持', R.sell)` |
| 1667 | `[['合計增持', R.buy], ['合計減持', R.sell]]` |
| 1714 | `申購進來的資金由經理人用來增加持股，所以<b>申購多的日子增持會偏多</b>、贖回多的日子減持會偏多。`、`多半是跟著申購增持；` |

- 每行只換上表片段，同一行其他字元不動（R236；新測試把片段換回後整檔雜湊 = `34eb009e`，且改到的行號正好是這 6 行）。`R.buy`／`R.sell`、排序、欄位不變。
- 不加程式註解（PM 二之九第 6 點）。

### 2-2 `site/stock.js`（2 行，F66-1、F66-2）

- `:320`：`經理人會用申購資金加碼，` → `經理人會用申購資金增持，`；`noteHTML` 短句不動。
- `:337`：`grpTag('industry', data.industry, esc(data.industry))}` 之後、同一行行尾接 PM 二之一 C 的片段（逐字同原型）：

```js
${data.dt?.ns ? `<a class="pill" href="#/stock/${code}/chip" title="${md(data.dt.d)} 當沖名單註記暫停先賣後買（例如停止過戶前 5 個營業日），當天只能先買後賣的當沖">暫停先賣後買 ${md(data.dt.d)}</a>` : ''}
```

- 整檔 sha1 前 8 碼 `049b4b33`，和原型、PM 副本相同（驗收 15）。
- `?.` 在 node 14 可用；沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`。沒有 `dt` 時 `data.dt?.ns` 為 `undefined`，不丟錯。
- 籌碼分頁 `:301` `DT && DT.ns` 那行不動（驗收 16）。

### 2-3 `site/index.html`

- `:13` `app.js?v=34eb009e` → `app.js?v=acde7843`；`:14` `stock.js?v=96757972` → `stock.js?v=049b4b33`；其他 4 個 `?v=`（`app.css` d1508f41、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` 4e7e7d19）不變。

### 2-4 文件

- `README.md:223`（D413 = A）1 處、`:224` 4 處，照 PM 二之一 D 逐字；改後 README 對 `加碼`、`減碼`、`買進` 0 命中。
- `README.md` 測試指令接在 `test_iter65` 那行之後、說明接在 `- 第 65 輪比較頁小圖：` 那行之後，兩行照 PM 二之一 D 逐字。
- `docs/iterations/README.md`：第 65 輪那行之後加一行，開頭逐字 `- 第 66 輪（2026-12-05 自動多輪選網站小項整理：既有用詞、F55-延伸d 暫停先賣後買標籤、待辦清理，五角色）。`，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 9 行，D409 = A 已同意，在 diff 中）

| 檔案:行 | 改前片段 | 改後 |
|---|---|---|
| `tests/test_iter13.py:67` | `申購資金加碼` | `申購資金增持` |
| `tests/test_iter13.py:84` | `申購的資金會由經理人買進股票，所以多檔單位數同時增加的日子，「合計加碼」` | `申購的資金會由經理人用來增加持股，所以多檔單位數同時增加的日子，「合計增持」` |
| `tests/test_iter56.py:261` | `("stock.js", "96757972")` | `("stock.js", "049b4b33")` |
| `tests/test_iter57.py:139` | `("app.js", "34eb009e")`、`("stock.js", "96757972")` | `acde7843`、`049b4b33` |
| `tests/test_iter60.py:190` | `("stock.js", "96757972")` | `049b4b33` |
| `tests/test_iter61.py:279` | `("app.js", "34eb009e")` | `acde7843` |
| `tests/test_iter63.py:239` | `"app.js?v=34eb009e"` | `"app.js?v=acde7843"` |
| `tests/test_iter64.py:173` | `"stock.js?v=96757972"` | `"stock.js?v=049b4b33"` |
| `tests/test_iter65.py:248` | `"app.js?v=34eb009e"`、`"stock.js?v=96757972"` | `acde7843`、`049b4b33` |

- 行號與 PM 二之七完全相同；`git diff -U0 -- tests/`（新檔除外）：`-` 9、`+` 9；雜湊 7 行只換 8 字元雜湊，逐字 2 行只換表中片段。
- 不用改（實跑通過）：`test_iter64.py:27` `OLD_V, NEW_V`、`test_iter47:109～111、411`、`test_iter42:431`、`test_iter22:186`、`test_iter63:197`、`test_iter23`（動態雜湊）、`test_iter31:71`、`test_iter37:251、298`。**沒有二之七以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter66.py`（241 行，5 個 test、反證 29 項）

- 不連網、不連資料庫。沿用 `test_iter65` 的 `_grab`、`_node`（丟錯 → `"ERR"`）、`_mut`、`SHA`、`WORDS`（`test_iter61.WORDS` ∪ 守則禁用詞）。
- **改前原始碼**：`old_src(app, stk)` 把 `app.js` 7 個片段、`stock.js:320` 片段換回改前、拿掉標籤片段（每處必須正好 1 次）；兩檔都 = 本輪新雜湊時，要求重建結果雜湊 = `34eb009e`／`96757972`，且改到的行正好是 `app.js` 1479、1494、1644、1657、1667、1714 與 `stock.js` 320、337（驗收 6、7、15）。之後輪次改到其他地方時整檔那條自動不比。
- **標籤 node 執行**：取出 `stock.js` `<div class="tags">` 到 `${tagFold(` 之前的模板片段，連同 `esc`、`md`、`nxKind`（app.js）與 `dfmt`、`nxText`、`nxTag`、`GRP_NM`、`grpTag`（stock.js）在 node 執行（`App.latest.date = '2026-12-04'`），解析每個 `pill` 的 class、屬性與文字。

| test | 內容 | 驗收 |
|---|---|---|
| `test_text_tag` | `check_text`：7＋1 個改後片段各 1 次、改前片段 0 次；`site/index.html`、`app.js`、`stock.js`、`tools.js`、`help.js`、`compare.js` 對 `買進`、`加碼`、`減碼` 0 命中 | 1～3 |
| | `check_keep`：否定式免責句次數同改前（`index.html` `不構成投資建議` 1、`app.js` `篩選結果只是條件的機械比對，不是投資建議` 1、`非投資建議` 1、`stock.js` `不是投資建議` 1、`不代表股價便宜` 3、`tools.js` `不提供投資建議` 1） | 5 |
| | `check_old`：見上 | 6、7、15 |
| | `check_tag`：8 個情境——4912 仿（`即將除息 12/08`、`上市`、`電子零組件`、`暫停先賣後買 12/04`；暫停標籤 class 只有 `pill`、`href`、`title` 逐字）；`dt.d = 12/01`（`latest.date` 12/04）→ `暫停先賣後買 12/01`；2330 仿有 `nx` 沒有 `dt`、`dt` 沒有 `ns`、`ns = 0` 三種都沒有標籤；ETF 00946 `上市`、`ETF`、暫停；主動 ETF 有 `holdings` → `ETF`、暫停、`持股 →`；有注意＋`nx`＋`ns` → `注意`、`即將除權 12/07`、`上櫃`、`航運`、暫停（各 1 個）；原始碼 `grpTag('industry', …)}` 緊接標籤片段 1 次，`test_iter47` 錨點（`nxTag` 後緊接換行與上市標籤）仍在；標籤片段沒有 node 14 不支援語法 | 8～14、25 |
| `test_files_words_docs` | `check_same`：籌碼分頁 `DT && DT.ns` 那行逐字 1 次；`app.css`、`tools.js`、`help.js`、`compare.js` 雜湊不變；`activeCard`、`renderActive` 仍用 `R.buy` | 16、17、19 |
| | `check_files`：6 個 `?v=` 逐一 = 檔案 sha1（`app.js`、`stock.js` 動態算，其他 4 個固定），沒有舊雜湊 | 20 |
| | `check_words`：二之一替換後片段（含 README 5 段）、標籤片段（文字與 `title`）、README 兩行新行、`docs/iterations/README.md` 第 66 輪行，對詞表 0 命中；**只掃片段**（PM 驗收 29） | 29 |
| | `check_docs`：README 兩行位置與次數、5 個改後片段各 1 次、對 `買進`、`加碼`、`減碼` 0 命中；第 66 輪行緊接第 65 輪行、只有 1 行 | 4、24 |
| `test_data` | 讀實際 `site/data/`，印 `dt.ns` 股票與 ETF 檔數、代號與 `dt.d`（不在 `latest` 的標「網站打不開」）；檔案不存在印「略過」 | 27 |
| `test_contrast` | 反證 29 項（下表） | 26 |

實際資料輸出（12/04 匯出）：`暫停先賣後買 股票 9 檔：1437、2345、2646、3701、4414、4749、4912、6277、7780（都是 2026-12-04）`；`ETF 8 檔：00400A、0053（網站打不開）2026-12-01、00946、00953B、00959B、00983B、00984B、00985B`（同 PM 二之一核對）。

### 4-1 反證（29 項，PM 二之十一要求的都在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1～7 | `app.js` 7 個片段各自還原 | `check_text` |
| 8 | `stock.js:320` 還原 | `check_text` |
| 9 | 1657 只改一個（`合計減持` → `合計減碼`） | `check_text` |
| 10 | 免責句 `不是投資建議` 被改 | `check_keep` |
| 11 | `不代表股價便宜` 被改 | `check_keep` |
| 12 | 同一行多改一字（1644 `不全是看好。` → `不全是看多。`） | `check_old`（強制比對） |
| 13 | 條件反過來（`!data.dt?.ns`） | `check_tag` |
| 14 | `ns = 0` 也出現（`!= null`） | `check_tag` |
| 15 | 沒有 `dt` 時讀 `data.dt.ns` 丟錯 | `check_tag`（`"ERR"`） |
| 16 | 日期用 `App.latest.date` | `check_tag`（12/01 情境） |
| 17、18 | `href` 到 `/k`、`/fund` | `check_tag` |
| 19 | `title` 漏「例如停止過戶前 5 個營業日」 | `check_tag` |
| 20 | 加 `grp` class | `check_tag` |
| 21 | 標籤片段用 `replaceAll` | `check_tag` |
| 22 | `?v=` 沒更新 | `check_files` |
| 23 | 標籤 `title` 加詞表詞 | `check_words` |
| 24 | README 說明行加詞表詞 | `check_words` |
| 25 | README 測試指令缺 | `check_docs` |
| 26 | README 223 還原 | `check_docs` |
| 27 | README 說明行缺（位置錯） | `check_docs` |
| 28 | 標籤放在 `nxTag` 之後（`test_iter47` 錨點被破壞） | `check_tag` |
| 29 | 標籤放在 `持股 →` 之後 | `check_tag` |

---

## 五、驗證結果

| 項目 | 結果 |
|---|---|
| 副本改動前 `test_iter01`～`test_iter65` | 65 檔 0 FAIL |
| 原型副本 `sa66/repo/` 套用後 `test_iter01`～`test_iter66` | **66 檔 0 FAIL** |
| 乾淨副本 `sa66c/`：`git apply --check`、`git apply`、與原型 `diff -r` | 通過、通過、0 差異 |
| 乾淨副本 `test_iter01`～`test_iter66` | **66 檔 0 FAIL** |
| 正式目錄 `git apply --check docs/iterations/66/03-design.diff` | 通過（未套用） |
| `test_iter66` 單獨 | 5 個 test OK、反證 29 項都被擋下 |
| 雜湊 | `app.js` `acde7843`、`stock.js` `049b4b33`（= PM 副本） |
| `site/*.js`、`site/index.html`、`README.md` 對 `買進`、`加碼`、`減碼` | 0 命中 |

---

## 六、驗收對照（PM 二之五，42 條）

| 驗收 | 如何滿足 |
|---|---|
| 1～4 | `check_text`、`check_docs`；第五節 grep |
| 5 | `check_keep`（`不代表股價便宜` 在 `stock.js` 是 2 行 3 次，PM 寫「兩處」指 2 行；測試以次數 3 鎖定） |
| 6、7、15 | `check_old`（行號、整檔雜湊） |
| 8～14 | `check_tag` 8 情境；8002 實測（第七節） |
| 16、17、19 | `check_same` |
| 18 | 舊測試實跑通過 |
| 20 | `check_files` |
| 21、22 | 第一節 numstat；第三節 |
| 23 | 第五節 |
| 24、29 | `check_docs`、`check_words` |
| 25 | `check_tag` 最後一條 |
| 26 | 第四節 |
| 27 | `test_data` |
| 28 | 新測試只用 node 與讀檔 |
| 30～41 | 第七節（SA 原型抽樣；PG 冒煙、QA 完整實測於 8001） |
| 42 | 本輪 SA 0 請求、0 寫資料庫；上線後 ⏳ |

---

## 七、瀏覽器原型檢查（8002，副本 `site/`）

| 網址 | 結果（對照 PM 驗收） |
|---|---|
| 載入 | `app.js?v=acde7843`、`stock.js?v=049b4b33`（驗收 30） |
| `#/stock/4912`（1024） | `.tags` 依序 `即將除息 12/08`、`上市`、`電子零組件`、`暫停先賣後買 12/04`；class `pill`、`href` `#/stock/4912/chip`、`title` 逐字（驗收 30） |
| 點標籤 | 網址 `#/stock/4912/chip`，頁面有 `這天暫停先賣後買（例如停止過戶前 5 個營業日）`，頁首仍有標籤；在籌碼分頁再點網址不變；`#/stock/4912/fund` 頁首也有（驗收 31） |
| `#/stock/2646`、`1437`、`4749` | `即將除權 12/07`、`上市`、`航運`、暫停；`上市`、`其他`、暫停；`上櫃`、`半導體`、暫停（驗收 32） |
| `#/stock/00946`、`00400A` | `上市`、`ETF`、暫停（`href` `#/stock/00946/chip`）；`即將除息 12/08`、`上市`、`ETF`、暫停（驗收 33） |
| `#/stock/2330`、`00981A` | 沒有暫停標籤（`.tags a[href$="/chip"]` 0 個）；2330 有 `即將除息 12/10`，00981A 有 `持股 →`（另有 `即將除息 12/16`）（驗收 34） |
| `#/today/flow` | 表頭 `主動 ETF 合計增持`、`主動 ETF 合計減持`；說明句逐字同驗收 36 |
| `#/etf/active` | `h2`：`合計增持`、`合計減持`（驗收 37） |
| `#/etf/00981A` | 兩句逐字含 `今天單位數 1 日 -0.51%，…多半是跟著申購增持；`（驗收 38） |
| `#/stock/2330/chip`、`#/rank/screen` | `經理人會用申購資金增持，`；`申購的資金會被動地用來增加持股，`，參考按鈕 `title` 都是 `風險檢查，不是買賣訊號`（驗收 39） |
| 上述頁 `innerText` | `加碼`、`減碼`、`買進` 0 命中（驗收 40） |
| 1024 淺、375 淺、320 深 × `#/stock/4912`、`#/stock/00946`、`#/today/flow`、`#/etf/active` | `scrollWidth` = 視窗寬；主控台 0 錯誤；320 寬 4912 頁首「即將除息 12/08｜上市｜電子零組件」第一行、「暫停先賣後買 12/04」換到第二行，中性外觀（驗收 41 抽樣，完整 6 組由 PG／QA 在 8001 做） |

- 驗收 35（全部名單）由 `test_data` 印出與 PM 一致；逐檔瀏覽器核對交 QA。

---

## 八、套用步驟（PG）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續。
2. `git apply --check docs/iterations/66/03-design.diff` → `git apply docs/iterations/66/03-design.diff`；失敗就停下。
3. `git diff --numstat` 應同第一節（14 檔：`README.md` 4／2、`docs/iterations/README.md` 1／0、`site/app.js` 6／6、`site/index.html` 2／2、`site/stock.js` 2／2、舊測試 8 檔共 9／9、`tests/test_iter66.py` 241／0）。
4. 全部測試 `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：66 檔 0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 30～41）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不需要** `export`／`backup`／`collect`；不 commit。

---

## 九、SA 說明與待決

1. **新測試 241 行**，超過 PM 估計 100～150 行（上限 580 以內）：主要是 node 標籤 8 情境與 29 項反證的逐字常數；沒有超過上限，不另開 D。
2. **`不代表股價便宜` 次數**：`stock.js` 2 行共 3 次（PM 寫「兩處」），測試以改前次數 3 鎖定，不影響驗收。
3. 沒有規格外變動：舊測試正好 9 行、`test_iter47` 錨點不受影響、沒有其他檔案要改。
4. **12/07、12/11 確認**：只改前端文字與一個標籤，不改匯出、收集、`check`、資料表、JSON；D412 = A，可在 12/05～12/06 套用。

### 需要使用者決定的事項

- 本輪 SA **沒有新 D**（下一個可用 **D414**）。
