# 第 64 輪｜System Analyst：自選頁小項（上市櫃日期欄、重大訊息欄、選股重大訊息終點日）設計

- 撰寫日期：2026-12-05（六），台北時間；HEAD = 29d3ec3，工作目錄只有 `docs/iterations/64/` 未追蹤。
- 輸入：`64/01-analyst.md`（F64-1～F64-3、R210～R219、Q64-1～Q64-3；D385～D391 全 A）、`64/02-pm.md`（驗收 36 條、二之一逐字、二之七舊測試 3 行、PM 自行決定 7 點、沒有新 D）。格式參考 `63/03-design.md`。
- 產出：本檔與 `64/03-design.diff`（381 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不改匯出、不改資料表、不需 `export`**：`twstock/`（含 `export.py`）、`docs/dblayout.md`、`stock.js`、`app.css`、`help.js`、`tools.js`、`compare.js` 0 行。

### 守則與做法

- 原型在 scratchpad 副本 `sa64/repo/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`；副本內 `git init` 當 baseline，新檔 `git add -N` 後 `git diff` 產生本 diff）。副本跑測試時設 `DB_SERVER=127.0.0.1,9`，不連資料庫。
- 改前：副本 `test_iter01`～`test_iter63` 63 檔 **0 FAIL**。
- 第二份乾淨副本 `sa64c/`（同樣 rsync）`git apply --check` → `git apply`，與原型 `diff -r`（排除 `.git`、`__pycache__`）**0 差異**，`app.js` sha1 前 8 碼 `34eb009e`，再跑全部測試 64 檔 **0 FAIL**。
- 正式專案：只跑 `git apply --check docs/iterations/64/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa64/repo/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8002 來源 `localStorage.clear()`（結果 `{}`）、視窗重設 desktop＋light、分頁關閉；8000（PID 4743）沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F64-1、F64-2 | `WATCH_COLS` 整行換成 PM A 逐字；`watchColTable` 新增 `mn` 一行、基本面說明改成樣板字串並接 `${mn}` | `site/app.js` | 含在下方 4／3 |
| F64-3 | 選股資料日行尾端插入 `${L.mn ? … : ''}` | `site/app.js` | 同上 |
| — | `site/app.js` 合計 | | **＋4／−3**（驗收 24） |
| F64-4 | `app.js?v=4869ad6b` → **`app.js?v=34eb009e`** | `site/index.html` | ＋1／−1 |
| F64-4 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 64 輪 1 行（寫到設計為止） | 文件 | ＋2、＋1 |
| F64-4 | 新 `tests/test_iter64.py`；舊測試 3 行（D390） | `tests/` | ＋264；＋1／−1 ×3 |

`app.js` 2,117 → 2,118 行。程式 ＋5／−4（`app.js` 4／3、`index.html` 1／1），遠低於上限 770；測試 264 行（PM 估 100～150，上限 580，第九節第 1 點）。

---

## 二、逐檔改動

### 2-1 `site/app.js`

全部照 PM 二之一逐字；`SCR_COLS`、`screenTable`、`screenRow`、`SCREEN_CONDS`、`renderWatch`、`etfWatchTable`、`etfWatchPerf` 0 字元變化（`test_iter64.check_src`：這幾個函式與 `holdTable` 鎖改前雜湊；本輪的 `app.js` 另把 3 處換回後整檔 sha1 前 8 碼 = 改前 `4869ad6b`）。

| 位置（改後行號） | 改動 | 對應 |
|---|---|---|
| `:1482` | 在 `${finMixed(S) ? '（財報公布期間，各股季別不同）' : ''}` 之後、`</div>` 之前插入 `${L.mn ? `｜重大訊息 發言日到 ${md(L.mn.d)}` : ''}`；其餘字元不動、不加註解（PM 二之九第 5 點） | F64-3、PM C |
| `:1753` | `WATCH_COLS` 整行換成 PM A 逐字（表現 `…, 'b20', 'mn'`；基本面 `…, 'pbp', 'ld', 'mn'`；行尾註解「第 64 輪 F64-1、F64-2：…（欄定義沿用 SCR_COLS）」）；`:1752` 第 32 輪註解不動 | F64-1、F64-2、PM A |
| `:1757`（新增） | `const mn = App.latest?.mn ? `；重大訊息 = 近 7 天（到 ${md(App.latest.mn.d)} 發言日為止）公開資訊觀測站的公告則數，日期是最近一則的發言日` : '';   // 第 64 輪 F64-2` | F64-2、PM B |
| `:1759` | `:1758` 表現分支不動；基本面由單引號字串改成樣板字串，尾端加 `；上市櫃日期 = 官方上市、上櫃日期（目前所在市場），滿幾年以 ${md(S.d)} 計算`，三元運算之後接 `${mn}` | F64-1、F64-2、PM B |

- 新 JS 沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`（node 14.17.1 實跑）；只用既有的 `?.`。
- 欄定義、格式、排序值、不上色清單都沿用 `SCR_COLS.mn`／`SCR_COLS.ld`／`screenTable`（R211）；自選表仍不傳 `sort`（R212）。
- `latest.mn` 不存在：`screenRow` 本來就不算 `mna` → 欄全 `--`；`mn` 為空字串 → 兩組說明沒有重大訊息句；`L.mn` 為假 → 資料日行沒有新段（R215）。

### 2-2 `site/index.html`

- `:13` `app.js?v=4869ad6b` → `app.js?v=34eb009e`；其他 5 個 `?v=`（`app.css` d1508f41、`stock.js` 96757972、`tools.js` 0a050889、`help.js` 2828a8d1、`compare.js` f7e0bca5）不變。

### 2-3 文件

- `README.md`：PM E 兩行逐字（測試指令接在 `test_iter63` 那行之後；說明接在 `- 第 63 輪 ROE、負債比多季走勢` 那行之後；說明行照 PM 不用反引號）。
- `docs/iterations/README.md`：第 63 輪那行之後加一行，開頭逐字 `- 第 64 輪（2026-12-05 自動多輪選自選頁小項：F60-延伸a、F56-延伸c、F56-延伸b，五角色）。`，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 3 行，D390 = A 已同意，在 diff 中）

| 檔案:行 | 改前 | 改後 |
|---|---|---|
| `tests/test_iter57.py:139` | `OTHER_V = (("app.js", "4869ad6b"), …` | `("app.js", "34eb009e")`，其餘不動 |
| `tests/test_iter61.py:279` | `for n, h in (("app.js", "4869ad6b"), …` | `("app.js", "34eb009e")`，其餘不動 |
| `tests/test_iter63.py:239` | `… all(s in html for s in ("app.js?v=4869ad6b", …` | `"app.js?v=34eb009e"`，其餘不動 |

- `git diff -U0 -- tests/test_iter57.py tests/test_iter61.py tests/test_iter63.py`：`-` 3、`+` 3，每行只換 8 個字元。其他舊測試 0 變更。
- 改前副本實跑：只改 `app.js` 與 `index.html` 時，正好這 3 檔失敗（與分析師第六節相同）；`test_iter32`（欄名、儲存格、表現說明子字串）、`test_iter42:306`、`test_iter56`、`test_iter60`、`test_iter23`、`test_iter35` 都通過，**沒有二之七以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter64.py`（264 行，5 個 test、反證 24 項）

- 不連網、不連資料庫：取出 `app.js` 的函式在 node 執行（沿用 `test_iter32` 的 `NAMES`、`HARNESS`、`_grab`；`test_iter56._node` 讓丟錯回傳 `"ERR"`；`test_iter52._mut`；詞表 `test_iter61.WORDS` ∪ 守則禁用詞）。
- **改前原始碼**：`old_src(app)` 把本輪 3 處（`WATCH_COLS` 行、`mn` 行＋基本面說明、資料日插入段）換回改前，每處必須正好 1 次，提供「改前輸出」給其他檢查比對。`check_src`：`SCR_COLS`、`screenTable`、`screenRow`、`SCREEN_CONDS`、`renderWatch`、`etfWatchTable`、`etfWatchPerf`、`holdTable` 鎖改前 sha1 前 12 碼；`app.js` 為本輪版本（`34eb009e`）時再要求 `old_src` 結果整檔 sha1 前 8 碼 = `4869ad6b`，證明「只改了這 3 處」（驗收 17、18、24）。之後輪次改到 `app.js` 其他地方時，整檔那條自動不比，不會因此失敗（實測在 `app.js` 尾端加一行註解，`check_src`、`check_cols` 仍通過）。
- 檢查函式都接受原始碼字串，`test_contrast` 把原始碼改壞，確認對應檢查失敗。

| test | 內容 | 驗收 |
|---|---|---|
| `test_cols_dataline_same` | `check_cols`：假資料 5 檔（2889 `mnr` 15 則、2330 無、7889 2026-12-01 上市、6994 `mnr` 2 則／2025-01-15、9999 `ld` null）× 三種情境（有 `latest.mn`；沒有 `latest.mn` 但有 `mnr`；全部沒有 `mnr`），直接呼叫 `watchColTable(list, 'perf'/'fund')`：`WATCH_COLS` 逐字、表頭尾端、每格逐字（`12/03<span class="sub2">近 7 天 15 則</span>`、`2002/03/26…滿 24 年`、`1994/09/05…滿 32 年`、`2026/12/01…未滿 1 年`、`2025/01/15…滿 1 年`、`--`、`class="num "` 不上色）、說明逐字（有／沒有 `latest.mn`）、只有 1 個 `.tbl-cap`、列序 = 傳入順序、沒有 `class="sort"`／`data-k=`、每列 `<td>` 數 = `<th>` 數、`<th>` 比改前多 1／2 | 1～14 |
| | `check_dataline`：取出 `:1482` 那行與 `renderScreen` 的 `mon`、`mdx` 兩行，在 node 以樣板字串求值（假資料營收、季報都混雜）：有 `L.mn` → 改前輸出去掉 `</div>` 後接 `｜重大訊息 發言日到 12/03</div>`，且改前以「（財報公布期間，各股季別不同）</div>」結尾；沒有 `L.mn` → 和改前逐字相同 | 15～17 |
| | `check_src`：8 個函式改前雜湊；本輪版本時改前重建整檔雜湊 = `4869ad6b`；含「第 64 輪」或插入段的行正好 3 行且沒有 node 14 不支援語法；`watchColTable` 不含 `localStore`／`localStorage`／`sessionStorage` | 17、18、21、24 |
| | `check_same`：用 `test_iter32` 的 `run()`（`renderWatch` 全頁）比較新舊原始碼：資金組全文、`screen.json` 不存在（`none`）全文、表現／基本面頁中的 ETF 表，都和改前相同 | 19、20 |
| `test_files_words_docs` | `check_files`：`app.js?v=` = 新 sha1、不再有舊值、`?v=` 共 6 個、其他 5 個逐字且 = 檔案 sha1；`check_words`：自寫文字（含「第 64 輪」的行、插入段、兩句說明、README 兩行、`docs/iterations/README.md` 第 64 輪行）0 命中；`check_docs`：README 兩行各 1 次且緊接第 63 輪兩行、`docs/iterations/README.md` 第 64 輪行緊接第 63 輪行且只有 1 行 | 22、27、28 |
| `test_data` | `site/data/latest.json`、`screen.json` 存在時，以實際資料執行 `watchColTable(…, 'fund')`，印 2889、7889 最後兩欄（不斷言數字，PM 二之九第 6 點）；檔案不存在或沒有 node 印「略過」 | 29 |
| `test_contrast` | 反證 24 項（下表） | 29 |

實際資料輸出（12/04 匯出）：`2889 基本面最後兩欄：2002/03/26|滿 24 年 ; 12/03|近 7 天 15 則`、`7889 基本面最後兩欄：2026/12/01|未滿 1 年 ; --`。

### 4-1 反證（24 項，PM 二之十一要求的都在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1、2 | 表現／基本面拿掉 `mn` | `check_cols` |
| 3 | `ld` 放進表現組 | `check_cols` |
| 4 | `ld` 放在 `mn` 之後 | `check_cols` |
| 5 | `mn` 放第一欄 | `check_cols` |
| 6 | 說明不判斷 `latest.mn`（`true ?`，沒有 `latest.mn` 時丟錯） | `check_cols` |
| 7 | 說明日期用 `S.d` 代替 `mn.d` | `check_cols` |
| 8 | 基本面沒有上市櫃日期句 | `check_cols` |
| 9 | 表現組也出現上市櫃日期句 | `check_cols` |
| 10 | `watchColTable` 傳 `sort` | `check_cols` |
| 11 | 列序不照自選（反轉） | `check_cols` |
| 12 | `SCR_COLS.mn` 改字 | `check_cols` |
| 13 | `mn` 從不上色清單拿掉 | `check_cols` |
| 14 | F64-3 拿掉 `L.mn` 判斷 | `check_dataline` |
| 15 | F64-3 日期改用 `L.date` | `check_dataline` |
| 16 | F64-3 插在季報段之前 | `check_dataline` |
| 17 | 改了 `renderWatch`（行尾多一個空白） | `check_src` |
| 18 | 新程式用 `??=` | `check_src` |
| 19 | `watchColTable` 用 `localStore` | `check_src` |
| 20 | `etfWatchTable` 改參數 | `check_same` |
| 21 | `?v=` 沒更新 | `check_files` |
| 22、23 | 用詞（清單中的任一詞；單字詞，放在 README 說明行） | `check_words` |
| 24 | README 測試指令行拿掉 | `check_docs` |

- 1～5 另外驗證過：把 `check_cols` 第一項「`WATCH_COLS` 逐字」關掉，只靠輸出比對仍全部擋下（不是只靠字面比對）。

---

## 五、實跑結果

| 項目 | 結果 |
|---|---|
| 改前 `test_iter01`～`test_iter63`（副本） | 63 檔 0 FAIL |
| 原型 `test_iter01`～`test_iter64`（副本 `sa64/repo`） | 64 檔 **0 FAIL** |
| 乾淨副本 `sa64c` `git apply --check` → `git apply` | 通過；與原型 `diff -r` 0 差異；64 檔 **0 FAIL** |
| 正式專案 `git apply --check docs/iterations/64/03-design.diff` | 通過（未套用） |
| `test_iter64` 反證 | 24／24 擋下 |
| `app.js` sha1 前 8 碼 | `34eb009e`（`index.html`、3 行舊測試同步） |
| node | v14.17.1 |

---

## 六、資料（只讀 `site/data/`，12/04 匯出，不需改匯出）

- `latest.date` 2026-12-04、`latest.mn.d` 2026-12-03；`screen.json` `d` 2026-12-04（同分析師、PM）。
- 匯出、JSON 結構、檔案大小 0 變化；PG 套用後重新整理即生效，不需 `export`（R210）。

---

## 七、瀏覽器原型檢查（副本 `sa64/repo/site/`、8002、`?r=64`）

- 載入 `app.js?v=34eb009e`；自選放 2330、2889、7889、2317、6994、2881（寫入 8002 來源 `tw.watch` 後重新整理）。
- 表現（375 寬）：表頭尾端「距52週高｜MA20乖離｜重大訊息」；重大訊息欄 2330 `--`、2889 `12/03|近 7 天 15 則`、7889 `--`、2317 `12/02|近 7 天 5 則`、6994 `11/27|近 7 天 2 則`、2881 `12/02|近 7 天 6 則`；說明逐字 = PM 二之一 B 第一例。
- 基本面（375 寬）：表頭尾端「淨值比位置｜上市櫃日期｜重大訊息」；上市櫃日期 2330 `1994/09/05|滿 32 年`、2889 `2002/03/26|滿 24 年`、7889 `2026/12/01|未滿 1 年`、2317 `1991/06/18|滿 35 年`、6994 `2025/01/15|滿 1 年`、2881 `2001/12/19|滿 24 年`；重大訊息同上；說明逐字 = PM 二之一 B 第二例。
- 事件卡：國票金 15 則（最近 12/03）、鴻海 5 則（12/02）、富威電力 2 則（11/27）、富邦金 6 則（12/02），和表格逐檔相同（驗收 33）。
- 寬度：

| 寬 | 組 | 表寬 | `.tbl-wrap` 可見寬 | 第一列高 | 說明高 | 頁面 `scrollWidth` |
|---|---|---|---|---|---|---|
| 375 | 表現 | 598 | — | 53 | — | 375 |
| 375 | 基本面 | 751 | — | 53 | — | 375 |
| 320 | 表現 | 598 | 254 | 53 | 72px | 320 |
| 320 | 基本面 | 751 | 254 | 53 | 126px | 320 |

  表寬與列高同分析師實測（表現 +79、基本面 +164，列高不變），頁面 0 溢出。
- 選股頁（320 寬，`#/rank/screen`）資料日行：`行情 12/04｜法人 12/04｜融資融券 上市 12/04、上櫃 12/04｜營收 11 月 223 檔、10 月 1,745 檔、9 月 15 檔（每月 1～10 日為公布期間，各股月份不同）｜季報 Q3 1,984 檔｜重大訊息 發言日到 12/03`；頁面 `scrollWidth` 320。
- 主控台錯誤 0。深色、1024 寬、拖曳排序留給 PG 冒煙與 QA（驗收 35）。

---

## 八、驗收對照（36 條）

| 驗收 | SA 狀態 | 依據 |
|---|---|---|
| 1～10 欄組 | ✅ | `check_cols`（第四節） |
| 11～14 說明 | ✅ | `check_cols` 逐字（有／沒有 `latest.mn`） |
| 15～17 選股資料日行 | ✅ | `check_dataline`、`check_src`；第七節實測 |
| 18 不變的函式 | ✅ | `check_src`（函式雜湊＋改前重建整檔雜湊） |
| 19 資金／持股／ETF 不變 | ✅ | `check_same`（資金、ETF 以輸出比對）；持股組由 `renderWatch`、`holdTable` 0 變化確認（`check_src` 雜湊），沒有另跑持股輸出（第九節第 3 點） |
| 20 `none` 情境 | ✅ | `check_same` |
| 21 不新增儲存鍵 | ✅ | `check_src`、`test_iter32.test_no_new_storage_keys`、`test_iter42` |
| 22 `?v=` | ✅ | `check_files` |
| 23 `git diff --stat` 範圍 | ✅ | 第一節 numstat；`twstock/` 等 0 變更 |
| 24 `app.js` −3／＋4 | ✅ | numstat 4／3 |
| 25 舊測試 3 行 | ✅ | 第三節 |
| 26 64 檔 0 FAIL | ✅（副本） | 第五節；PG 套用後再跑 |
| 27 用詞 | ✅ | `check_words`；本檔另 grep（第十節） |
| 28 文件位置 | ✅ | `check_docs` |
| 29 新測試涵蓋＋反證＋`test_data` | ✅ | 第四節 |
| 30 不連網、不連資料庫 | ✅ | 只用 node 與讀檔 |
| 31～34 瀏覽器數字 | ✅（SA 原型，375／320 淺色） | 第七節；PG、QA 在 8001 再測 |
| 35 6 組寬度×色彩、拖曳 | ⏳ | SA 只測 375／320 淺色；其餘由 PG／QA |
| 36 守則與上線後 | ✅／⏳ | SA 0 請求、0 寫入；上線後日期前進待下次收集匯出 |

---

## 九、和 PM 的差異與發現

1. **新測試 264 行**（PM 估 100～150）：多出的是「改前原始碼重建」與三種假資料情境的逐格比對，以及 24 項反證；仍在上限 580 內。
2. **驗收 17、18、24**：除了 PM 列的函式逐個鎖雜湊，本輪版本另驗「3 處換回 = 改前整檔」，任何插入段以外的字元變動都會失敗；整檔那條只在 `app.js` = `34eb009e` 時比，之後輪次改 `app.js` 其他地方不受影響。若之後輪次改到本輪這 3 行或 8 個鎖雜湊的函式，`test_iter64` 會失敗，屆時列為舊測試改動（和 `test_iter63` 的 `HASH_JS` 相同慣例）。
3. **驗收 19 持股組**：`test_iter32` harness 沒有持股情境，`check_same` 只以輸出比對資金組與 ETF 表；持股組由「`renderWatch`、`holdTable` 等 0 字元變化」確認。若主流程要輸出比對，再補（傾向不補，見下方「待決」）。
4. **基本面說明在手機較長**：320 寬時基本面說明 126px（約 7 行）、表現 72px；PM 已定稿逐字，SA 不改，只記錄給 QA／Q64-1 一起看。
5. **抽樣多 2317**：`1991/06/18`、滿 35 年，和選股頁相同。
6. **`docs/iterations/README.md` 第 64 輪行**：照第 63 輪慣例寫到設計為止，PG、QA 摘要由主流程補。

---

## 十、禁用詞檢查

- `test_iter64.check_words`：自寫程式行、說明句、插入段、README 兩行、`docs/iterations/README.md` 第 64 輪行對 `test_iter61.WORDS` ∪ 守則禁用詞 0 命中。
- 本檔以同一詞表 grep：0 命中。`03-design.diff` 的 `+` 行只有 `test_iter64.py` 詞表定義那 2 行（`WORDS = T61.WORDS | {…}`，詞表本身，和 `test_iter61` 同慣例）命中，其他 0 命中；`app.js:1479` 既有的 title 文字不是本輪新增，不在 `+` 行中。

---

## 十一、風險

| 風險 | 處理 |
|---|---|
| 使用者 8000 有舊快取 | `?v=` 更新即換新 `app.js`；JSON 不變 |
| 12/07（一）晚確認 | 只改 `app.js`、`index.html`、文件、測試；不改匯出、收集、`check`、資料表、JSON（R219），可在 12/07 前套用（D391 = A） |
| 之後輪次改到本輪 3 行或鎖雜湊的 8 個函式 | `test_iter64` 會失敗，屆時列為舊測試改動 |
| `latest.mn` 不存在 | 欄全 `--`、說明與資料日段不出現、不丟錯（`check_cols` 情境 b、`check_dataline`） |

---

## 十二、PG 上線步驟（D391 = A：SA 完成後即可，不需 `export`）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束。
2. `git apply --check docs/iterations/64/03-design.diff` → `git apply docs/iterations/64/03-design.diff`；失敗就停下。
3. 核對：`shasum site/app.js` 前 8 碼 = `34eb009e`；`git diff --numstat` = README 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 4／3、`site/index.html` 1／1、`test_iter57`／`61`／`63` 各 1／1、`tests/test_iter64.py` 新檔 264 行。
4. 全部測試：`for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 31～35 的 1024 寬＋375 寬）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不做**：`backup`、`export`、`collect`、`history`、`catchup`、`setup-db`、git commit／push。

---

## 需要使用者決定的事項（D392 起；目前最大 D391）

- **本輪沒有新的 D**。二之七以外的舊測試不需要改；`test_iter32` 子字串全部成立。
- 第九節第 3 點（持股組不另做輸出比對）、第 4 點（基本面說明在 320 寬約 7 行）只記錄，SA 傾向照現狀，不另開 D。
- 下一個可用 D 編號：**D392**。
