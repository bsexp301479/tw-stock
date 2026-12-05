# 第 67 輪｜System Analyst：前端小項（今日頁「停 N」連到選股、ETF 表現加報酬指數對照）設計

- 撰寫日期：2026-12-05（六），台北時間；HEAD = 08b2301，工作目錄只有 `docs/iterations/67/` 未追蹤。
- 輸入：`67/01-analyst.md`（F67-1～F67-3、R240～R247、Q67-1～Q67-4；D415～D420 全 A）、`67/02-pm.md`（驗收 40 條、二之一逐字、二之七舊測試 5 行、PM 自行決定 7 點）、原型 scratchpad `an67/protoA.diff`。格式參考 `66/03-design.md`。
- 產出：本檔與 `67/03-design.diff`（435 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`stock.js`、`app.css`、`tools.js`、`help.js`、`compare.js` 0 行。

### 守則與做法

- 原型在 scratchpad 副本 `sa67/repo/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`；副本內 `git init` 當 baseline，新檔 `git add -N` 後 `git diff` 產生本 diff）。副本跑測試時設 `DB_SERVER=127.0.0.1,9`，不連資料庫。改動前 `test_iter01`～`test_iter66` 66 檔 **0 FAIL**。
- 第二份乾淨副本 `sa67c/`（同樣 rsync）：`git apply --check` → `git apply` → 與原型 `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → 67 檔 **0 FAIL**（第五節）。
- 正式專案：只跑 `git apply --check docs/iterations/67/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa67/repo/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8002 來源 `localStorage.clear()`（結果 `{}`）、視窗重設 desktop＋light、分頁關閉；8000、8001 沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F67-1 | 今日頁「停 N」連到選股（PM 二之一 A） | `site/app.js` | 含在下列 9／2 |
| F67-2 | ETF 列表、自選 ETF「表現」加報酬指數對照（PM 二之一 B、C） | `site/app.js` | `app.js` 共 9／2 |
| F67-3 | 待辦清理 | `02-pm.md` 第三節（本檔不另改） | 0 |
| F67-4 | `app.js?v=acde7843` → **`b36a4124`** | `site/index.html` | 1／1 |
| F67-4 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 67 輪 1 行（寫到設計為止） | 文件 | 2／0；1／0 |
| F67-4 | 新 `tests/test_iter67.py`；舊測試 5 行（D418） | `tests/` | ＋280；＋5／−5 |

程式新增 7 行、改 3 行（`app.js` 改 2、`index.html` 改 1），遠低於上限 770；新測試 280 行（PM 估 100～150，上限 580，第九節第 1 點）。

---

## 二、逐檔改動

### 2-1 `site/app.js`（＋9／−2）

照 PM 二之一逐字，**和原型 `an67/protoA.diff` 逐字相同**（PM 沒有改程式字串）；改後整檔 sha1 前 8 碼 `b36a4124`（= 原型）。

| hunk | 位置 | 內容 |
|---|---|---|
| `-198,0 +199,2` | `renderToday`，`// A3：` 註解之後、`const mk` 之前 | 註解「第 67 輪 F67-1（F50-1 延伸d）」1 行＋`const lmLink = (n, m, v) => n ? `<a href="#/rank/screen?lm=${v}&mk=${m === 'TWSE' ? 1 : 2}" style="color:var(--blue)" title="在選股看這些股票（本站依參考價推算，和官方家數偶爾差 1 檔）">停 ${fmt(n)}</a>` : `停 ${fmt(n)}`;` |
| `-203 +205` | `mk` 有官方家數那行 | `（停 ${fmt(o.ul)}）` → `（${lmLink(o.ul, m, 1)}）`、`（停 ${fmt(o.dl)}）` → `（${lmLink(o.dl, m, -1)}）`；其他字元不動；自算分支 0 變更 |
| `-1557,0 +1560,2` | `etfPerfHTML`，`const line` 之後 | 註解「第 67 輪 F67-2（F51-延伸c）」1 行＋`const X = App.latest.ixr, xr = X && X.d === App.latest.date ? EPF_COLS.map(([, k, l]) => [l, X.pf.find(r => String(r[0]) === k)?.[2]]).filter(([, v]) => v != null).map(([l, v]) => `${l} ${sgn(v)}%`).join('、') : '';` |
| `-1558,0 +1563` | `etfPerfHTML` 的 `return`，原「加權指數同期」那行之後 | `(xr ? `<div class="muted small" style="margin-bottom:6px">加權報酬指數（含息）同期：${xr}</div>` : '') +` |
| `-1870 +1875,3` | `etfWatchPerf`，`const nm` 之後與 `return` 第一行 | 同上註解＋`const X …` 兩行；`return` 第一行在 `（價格指數，不含股息）` : ''}` 之後、`</div>` 之前加 `${xr ? `；加權報酬指數（含息）同期：${xr}` : ''}` |

- `lmLink` 是 `renderToday` 內的區域常數（和 `mk` 同層），不是全域函式。
- 兩處 `const X = …` 刻意重複（PM 二之六：`test_iter46._list` 只抓固定函式名稱到 node，另抽函式會 `ReferenceError`），新測試鎖兩處逐字相同。
- node 14：沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`；`?.[2]` 可用；`node --check` 通過（`test_iter23` 實跑）。
- `pf` 第 1 欄是數字（5、20、60、120）與字串（`'y'`、`'w'`）混合，`EPF_COLS` 第 2 欄是字串，所以用 `String(r[0]) === k`（新測試反證 `r[0] === k` 時 20、60 日會缺）。

### 2-2 `site/index.html`

- `:13` `app.js?v=acde7843` → `app.js?v=b36a4124`；其他 5 個 `?v=`（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` 4e7e7d19）不變。

### 2-3 文件

- `README.md`：測試指令接在 `test_iter66` 那行之後、說明接在 `- 第 66 輪網站小項整理：` 那行之後，兩行照 PM 二之一 E 逐字。
- `docs/iterations/README.md`：第 66 輪那行之後加一行，開頭逐字 `- 第 67 輪（2026-12-05 自動多輪選前端小項：F50-1 延伸d 今日頁停 N 連到選股、F51-延伸c ETF 表現加報酬指數對照，五角色）。`，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 5 行，D418 = A 已同意，在 diff 中）

| 檔案:行 | 改前片段 | 改後 |
|---|---|---|
| `tests/test_iter57.py:139` | `OTHER_V` 的 `("app.js", "acde7843")` | `("app.js", "b36a4124")` |
| `tests/test_iter61.py:279` | `("app.js", "acde7843")` | `("app.js", "b36a4124")` |
| `tests/test_iter63.py:239` | `"app.js?v=acde7843"` | `"app.js?v=b36a4124"` |
| `tests/test_iter64.py:29` | `HASH` 的 `"etfWatchPerf": "0ea279dce89a"` | `"etfWatchPerf": "9d5babaa6000"`（以最終 `_grab(app, "etfWatchPerf")` 的 sha1 前 12 碼重算，= 原型） |
| `tests/test_iter65.py:248` | `"app.js?v=acde7843"` | `"app.js?v=b36a4124"` |

- 行號與 PM 二之七完全相同；`git diff -U0 -- tests/`（新檔除外）：`-` 5、`+` 5，每行只換雜湊字元。
- 不用改（實跑通過）：`test_iter66.py:20` `NEW`（雜湊不同時只是不走嚴格分支）、`test_iter64.py:27` `OLD_V, NEW_V`、`test_iter46:289、295、296`、`test_iter47:213～216`、`test_iter64.check_same`（替身沒有 `ixr`）、`test_iter50`、`test_iter23`（動態雜湊）。**沒有二之七以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter67.py`（280 行，4 個 test、反證 26 項）

- 不連網、不連資料庫（node、讀檔）。沿用 `test_iter65` 的 `_grab`、`_node`（丟錯 → `"ERR"`）、`_mut`、`SHA`、`WORDS`（`test_iter61.WORDS` ∪ 守則禁用詞）、`T61.NODE14`。
- **改前原始碼**：`old_src(app)` 拿掉 `lmLink` 註解＋定義（1 次）、兩處 `X` 註解＋定義（2 次）、列表新行（1 次）、自選片段（1 次），把兩個 `lmLink(…)` 換回 `停 ${fmt(…)}`；每處次數不符就失敗。現行檔 = `b36a4124` 時要求重建結果 = `acde7843`，且 `difflib` `-U0` 為 `-` 2、`+` 9（驗收 2）；之後輪次改到其他地方時自動不比。
- **「停 N」node 執行**：取 `renderToday` 從 `// A3：` 到 `const bar = (g, color)` 的片段（含 `lmLink`、`mk`），連同 `fmt` 在 node 執行 4 個情境；改前片段（`old_src`）同樣執行作對照。
- **`scrParse`**：取 `scrParse` 與 `SCREEN_CONDS` 中 `lm`、`mk` 兩行原樣（其他條件要的常數不用帶），解析連結的 3 個 `href`。
- **報酬指數 node 執行**：取 `esc`、`fmt`、`pfmt`、`sgn`、`cls`、`md`、`EPF_COLS`、`holdTag`、`wCtl`、`etfPerfHTML`、`etfWatchPerf`，`App.latest = {date: '2026-12-04', holdings: {}}`（＋`ixr`），0050 一列（12/04 實際 `r20 4.22、r60 -10.66、ry 49.93、rw 58.13`），6 個情境；改前函式同樣執行作對照。

| test | 內容 | 驗收 |
|---|---|---|
| `test_src_lm_ixr` | `check_src`：`lmLink` 定義 1 次、兩個呼叫各 1 次且改前片段 0 次、`const X` 2 次（分別在 `etfPerfHTML`、`etfWatchPerf`）、註解 F67-2 2 次／F67-1 1 次；原句 `加權指數同期：${line}（價格指數，不含股息）` 2 次、`含息報酬為 ${md(App.latest.date)} 收盤` 1 次、`ETF_PF_NOTE` 開頭與結尾各 1 次；新片段沒有 node 14 不支援語法 | 1、3、4、5 |
| | `check_old`：見上 | 2 |
| | `check_same`：`stock.js`、`app.css`、`tools.js`、`help.js`、`compare.js` 雜湊不變 | 6 |
| | `check_lm`：①官方 12/04（上市 `ul 17、dl 0`、上櫃 `ul 24、dl 3`）→ 上市 1 個 `<a>` 逐字 `href="#/rank/screen?lm=1&mk=1" style="color:var(--blue)" title="…">停 17</a>`、`（停 0）` 純文字；上櫃 2 個（`lm=1&mk=2` 停 24、`lm=-1&mk=2` 停 3）；去掉 `<a>` 後和改前逐字相同；去掉所有標籤後含 `漲 275（停 17）　跌 715（停 0）　平 86　未成交 7`。②`ul = 1234` → `停 1,234`；`dl = null` → `（停 --）` 不是連結。③沒有 `breadth`、④`breadth` 沒有 `o`：和改前逐字相同、0 個 `<a`。⑤3 個 `href` 經 `scrParse` = `{lm:1,mk:1}`、`{lm:1,mk:2}`、`{lm:-1,mk:2}` | 7～12 |
| | `check_ixr`：①`ixr.d` = 資料日 → 列表 = 原行＋新行逐字＋`<div class="card">`；自選說明逐字同 PM 二之一 C、緊接 `<div class="tbl-wrap">`。②`ixr.d = 12/03`、③沒有 `ixr`、⑤4 個值都 null → 兩函式輸出彼此相同，且 = 改前函式（有、沒有 `ixr` 兩種）。④60 日 null → `20 日 +3.19%、今年以來 +43.74%、52 週 +50.00%`。⑥`ix` 沒有、有 `ixr` → 列表只有新行；自選 `含息報酬為 12/04 收盤；加權報酬指數（含息）同期：…`。不含 `4.21`、`-3.96`、`--%`、`+0.00%`；0050 `+58.13%` 兩處都在 | 13～20 |
| `test_files_words_docs` | `check_files`：6 個 `?v=` = 檔案 sha1（`app.js` 動態算，其他 5 個固定），沒有 `app.js?v=acde7843` | 21 |
| | `check_words`：新程式片段（`title`、三行註解、`X` 那行、兩處新文字）、README 兩行新行、`docs/iterations/README.md` 第 67 輪行，對詞表 0 命中 | 27 |
| | `check_docs`：README 兩行緊接第 66 輪那兩行、各 1 次；第 67 輪行緊接第 66 輪行、只有 1 行 | 25 |
| `test_data` | 讀實際 `site/data/latest.json`，印兩市場官方 `ul`／`dl` 與 `stocks` 的 `lm` 計數差幾檔、`ixr.d` 是否等於 `latest.date`；檔案不存在印「略過」 | 28 |
| `test_contrast` | 反證 26 項（下表） | 26 |

實際資料輸出（12/04 匯出）：`上市 官方 漲停 17、跌停 0；選股 lm=1 17 檔、lm=-1 0 檔（差 0、0）`、`上櫃 官方 漲停 24、跌停 3；選股 lm=1 24 檔、lm=-1 3 檔（差 0、0）`、`ixr.d = 2026-12-04，latest.date = 2026-12-04，會顯示`（同 PM 核對）。

### 4-1 反證（26 項，PM 二之十一要求的都在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | `mk` 對應反了（上市給 2） | `check_lm` |
| 2 | `lm` 正負反了（漲停給 -1） | `check_lm` |
| 3 | 0 檔也連結（`n != null`） | `check_lm` |
| 4 | 只連數字（`停` 移到 `<a>` 外） | `check_lm` |
| 5 | `title` 漏「和官方家數偶爾差 1 檔」 | `check_lm` |
| 6 | 沒有官方家數時也出現連結 | `check_lm`（和改前比對） |
| 7 | 改用本站 `lm` 計數當數字 | `check_lm` |
| 8 | `ixr.d` ≠ `latest.date` 仍輸出 | `check_ixr` |
| 9、10 | 取到 5 日、120 日 | `check_ixr` |
| 11 | `r[0] === k`（20、60 日缺） | `check_ixr` |
| 12、13 | null 顯示成 `--`、`0.00%` | `check_ixr` |
| 14 | 新行放在原行之前 | `check_ixr` |
| 15 | 原句「（價格指數，不含股息）」被改 | `check_src` |
| 16 | `ETF_PF_NOTE` 被改 | `check_src` |
| 17 | 自選另起一行（違反 D417） | `check_ixr` |
| 18 | 兩處 `const X = …` 不一致 | `check_src` |
| 19 | 新片段用 `.at(` | `check_src` |
| 20 | 同一行多改一字（`未成交 N 檔`） | `check_old`（強制比對） |
| 21 | `?v=` 沒更新 | `check_files` |
| 22 | `title` 加詞表詞 | `check_words` |
| 23 | README 說明行加詞表詞 | `check_words` |
| 24 | README 測試指令缺 | `check_docs` |
| 25 | README 說明行缺（位置錯） | `check_docs` |
| 26 | 第 67 輪行缺 | `check_docs` |

---

## 五、驗證結果

| 項目 | 結果 |
|---|---|
| 副本改動前 `test_iter01`～`test_iter66` | 66 檔 0 FAIL |
| 原型副本 `sa67/repo/` 套用後 `test_iter01`～`test_iter67` | **67 檔 0 FAIL** |
| 乾淨副本 `sa67c/`：`git apply --check`、`git apply`、與原型 `diff -r` | 通過、通過、0 差異 |
| 乾淨副本 `test_iter01`～`test_iter67` | **67 檔 0 FAIL** |
| 正式目錄 `git apply --check docs/iterations/67/03-design.diff` | 通過（未套用） |
| `test_iter67` 單獨 | 4 個 test OK、反證 26 項都被擋下 |
| 雜湊 | `app.js` `b36a4124`、`etfWatchPerf` 函式 `9d5babaa6000`（= 原型、PM 預估） |

---

## 六、驗收對照（PM 二之五，40 條）

| 驗收 | 如何滿足 |
|---|---|
| 1、3、4、5 | `check_src`；`test_iter46`、`test_iter47` 實跑通過 |
| 2 | `check_old`（`-U0`：`-` 2、`+` 9） |
| 6 | `check_same`；第一節 numstat（`twstock/` 0） |
| 7～12 | `check_lm` |
| 13～20 | `check_ixr` |
| 21 | `check_files` |
| 22、23 | 第一節、第三節 numstat |
| 24 | 第五節 |
| 25、27 | `check_docs`、`check_words` |
| 26 | 第四節 |
| 28 | `test_data` |
| 29 | 新測試只用 node 與讀檔 |
| 30～38 | 第七節（SA 原型抽樣；PG 冒煙、QA 完整 6 組於 8001） |
| 39 | 第七節最後一列（SA 用 8002，同樣清理） |
| 40 | 本輪 SA 0 請求、0 寫資料庫；上線後 ⏳ |

---

## 七、瀏覽器原型檢查（8002，副本 `site/`）

| 檢查 | 結果（對照 PM 驗收） |
|---|---|
| 載入 | `app.js?v=b36a4124`（驗收 30） |
| `#/today/ov` 1024 | `a[href^="#/rank/screen?lm="]` 3 個：`停 17` `#/rank/screen?lm=1&mk=1`、`停 24` `#/rank/screen?lm=1&mk=2`、`停 3` `#/rank/screen?lm=-1&mk=2`；`title` 逐字；上市卡有純文字 `（停 0）`；顏色深色 `rgb(72, 139, 217)`（驗收 30） |
| 點「停 17」「停 24」「停 3」 | 網址同 `href`；「符合 17 檔」「符合 24 檔」「符合 3 檔」；代號集合和 PM 驗收 31～33 列的完全相同（驗收 31～33） |
| 選股存的條件 | 先存 `tw.screen` = `{xd,xn,xc,tv:3,o:tv}`（`#/rank/screen` 顯示 251 檔）→ 點「停 17」（17 檔）→ 再進 `#/rank/screen`：網址 `?tv=3&xd=1&xn=1&xc=1&o=tv`、251 檔，`localStorage` 未變（驗收 34） |
| `#/etf` 切「表現」 | 表格上方兩行逐字同 PM 二之一 B，新行緊接原行（驗收 35） |
| `#/watch`（2330、0050、00878、00981A）切「表現」 | ETF 表 `div.tbl-cap` 逐字同 PM 二之一 C；0050 一列 `+4.22%`、`-10.66%`、`+49.93%`、`+58.13%`（驗收 36、37） |
| 320 淺色 | `#/today/ov`、`#/etf` 表現、`#/watch` 表現 `scrollWidth` = 320；連結顏色 `rgb(40, 109, 191)`；「停 17」「停 24」30×14、「停 3」23×14，各只有 1 個 client rect（沒有斷行）（驗收 38 抽樣） |
| 375 深色 | 同 3 頁 `scrollWidth` = 375；連結 `rgb(72, 139, 217)`；主控台 0 錯誤（驗收 38 抽樣） |
| 結束 | 8002 來源 `localStorage.clear()` → `{}`；視窗 desktop＋light；分頁關閉；`pkill` 後 8002、8001 `lsof` 無輸出；8000 沒碰（驗收 39） |

- 完整 6 組（1024／375／320 × 淺色／深色）由 PG 冒煙、QA 實測於 8001。

---

## 八、套用步驟（PG）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束。
2. `git apply --check docs/iterations/67/03-design.diff` → `git apply docs/iterations/67/03-design.diff`；失敗就停下。
3. `git diff --numstat` 應同第一節（10 檔：`README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 9／2、`site/index.html` 1／1、舊測試 5 檔各 1／1、`tests/test_iter67.py` 280／0）。
4. 全部測試 `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：67 檔 0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 30～38 的 1024 寬＋320 寬）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不需要** `export`／`backup`／`collect`；不 commit。

---

## 九、SA 說明與待決

1. **新測試 280 行**，超過 PM 估計 100～150 行（上限 580 以內）：主要是 node 情境（「停 N」4 組、報酬指數 6 組）與改前函式對照、26 項反證的逐字常數；沒有超過上限，不另開 D。
2. **`scrParse` 的 node 執行只帶 `SCREEN_CONDS` 的 `lm`、`mk` 兩行**：完整 `SCREEN_CONDS` 引用 `epsTurn`、`DV_TITLE` 等多個常數，全部帶進來會讓測試跟著其他條件的改動失效；兩行原樣取自現行原始碼，改了 `lm`、`mk` 的 `id` 仍會被擋下。
3. **選股存的條件鍵是 `tw.screen`**（`localStore` 加 `tw.` 前綴）；QA 做驗收 34 時要設這個鍵。
4. 沒有規格外變動：舊測試正好 5 行、`test_iter46`／`test_iter47` 錨點不受影響、沒有其他檔案要改；程式字串和原型逐字相同。
5. **12/07、12/11 確認**：只改前端，不改匯出、收集、`check`、資料表、JSON；D420 = A，可在 12/05～12/06 套用。

### 需要使用者決定的事項

- 本輪 SA **沒有新 D**（下一個可用 **D421**）。
