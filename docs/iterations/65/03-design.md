# 第 65 輪｜System Analyst：比較頁小圖（當沖占成交量日線、ROE／負債比季線）設計

- 撰寫日期：2026-12-05（六），台北時間；HEAD = 6191dcf，工作目錄只有 `docs/iterations/65/` 未追蹤。
- 輸入：`65/01-analyst.md`（F65-1～F65-3、R220～R231、Q65-1～Q65-4；D394～D403 全 A）、`65/02-pm.md`（驗收 48 條、二之一逐字、PM 修正原型 3 個錯誤、二之七舊測試 10 行、PM 自行決定 9 點、沒有新 D）、原型 scratchpad `an65/protoA.diff`。格式參考 `64/03-design.md`。
- 產出：本檔與 `65/03-design.diff`（599 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`app.js`、`stock.js`、`app.css`、`help.js`、`tools.js` 0 行。

### 守則與做法

- 原型在 scratchpad 副本 `sa65/repo/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`；副本內 `git init` 當 baseline，新檔 `git add -N` 後 `git diff` 產生本 diff）。副本跑測試時設 `DB_SERVER=127.0.0.1,9`，不連資料庫。
- 第二份乾淨副本 `sa65c/`（同樣 rsync）：改前 `test_iter01`～`test_iter64` 64 檔 **0 FAIL** → `git apply --check` → `git apply` → 與原型 `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → 65 檔 **0 FAIL**（第五節）。
- 正式專案：只跑 `git apply --check docs/iterations/65/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa65/repo/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8002 來源 `localStorage.clear()`（結果 `{}`）、視窗重設 desktop＋light、分頁關閉；8000 沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F65-1 | 純函式 `cmpDt`（依日期對應 `dt.ra`，起點日之後）；計算 `DT`、`DD_`、`dtOn`；HTML 當沖段 | `site/compare.js` | 含在下方 39／2 |
| F65-2 | 純函式 `cmpQtr`（季別聯集最近 8 季、依季別對齊）；`QO`、`qk`、`fq`、`eq`、`nq`；HTML 季線段或金融業一行；`drawQ`、切換鈕 | `site/compare.js` | 同上 |
| F65-3 | `S` 多帶 `x`（該檔 JSON）；共用小圖 `mini`（`charts.push`） | `site/compare.js` | 同上 |
| — | `site/compare.js` 合計 | | **＋39／−2**（PM 估 ＋41／−2；驗收 31 的 `-` 正好 2 行） |
| F65-4 | `compare.js?v=f7e0bca5` → **`compare.js?v=4e7e7d19`** | `site/index.html` | ＋1／−1 |
| F65-4 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 65 輪 1 行（寫到設計為止） | 文件 | ＋2、＋1 |
| F65-4 | 新 `tests/test_iter65.py`；舊測試 10 行（D402） | `tests/` | ＋342；＋1／−1 ×10 |

`compare.js` 177 → 214 行。程式 ＋40／−3（`compare.js` 39／2、`index.html` 1／1），遠低於上限 770；測試 342 行（PM 估 180～240，上限 580，第九節第 1 點）。

---

## 二、逐檔改動

### 2-1 `site/compare.js`

以 `an65/protoA.diff` 為底，**只做 PM 二之一標 ★ 的修改**，其他逐字同原型。和原型逐行 `diff` 的差異正好是下列 8 處（皆為 PM ★）：

| 位置（改後行號） | 改動 | 對應 |
|---|---|---|
| `:84～94`（`cmpUrl` 之後新增 11 行） | `cmpQtr`（註解 F65-2）、`cmpDt`（註解 F65-1，加「（不用位置）」）；順序先 `cmpQtr` 後 `cmpDt` | PM A ★ 註解編號 |
| `:105` | `S` 整行換成多帶 `x: data[j]`（`-` 第 1 行） | PM B |
| `:121～123`（`note` 之後、`const td =` 之前新增 3 行） | `DT`／`DD_`／`dtOn`；`QO` 按鈕文字 `'ROE'`、要求至少一個非 null；`eq` 用 `!L.stocks[s.c]`、新增 `nq`；三者在 `X` 為 null 時都不讀 `s.x` | PM C ★ 3 處 |
| `:142～146`（說明 `<div>` 那行結尾改 `+`，新增 4 行） | 當沖段（說明寫明起點規則與「--」）、季線段（「最多近 8 季」、「--」句、尾端金融業／ETF／本站沒有季報三句）或全部金融業一行（`-` 第 2 行） | PM D ★ 2 處 |
| `:195～213`（主圖 `subscribeCrosshairMove` 之後新增 19 行） | 註解「第 65 輪 F65-3」；`mini`、`dfx`、當沖圖、`qd`、`drawQ`（不寫 `App.cmpQk`）、切換鈕（點鈕時才寫 `App.cmpQk = v`） | PM E ★ 2 處 |

- 既有純函式 `cmpEvents`～`cmpR`、`CMP_MAX`、`cmpUrl`、`pc` 0 字元變化（`test_iter51:444` 雜湊 `1dccb16dabca` 通過）；`note`、`short`、主圖 `:157～176` 不動。
- 新 JS 沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`（node v14.17.1 實跑）。
- 不讀寫 `localStorage`／`sessionStorage`、不呼叫 `localStore`（整檔 0 次）。
- `mini` 內文引用 `dfx` 是在呼叫時才取值（`dfx` 在 `mini` 定義之後、第一次呼叫之前宣告），和原型相同，實跑無 TDZ 錯誤。
- `drawQ` 的參數名 `k` 遮蔽外層區間 `k`（同原型），只在 `drawQ` 內使用，不影響外層。

### 2-2 `site/index.html`

- `:17` `compare.js?v=f7e0bca5` → `compare.js?v=4e7e7d19`；其他 5 個 `?v=`（`app.js` 34eb009e、`app.css` d1508f41、`stock.js` 96757972、`tools.js` 0a050889、`help.js` 2828a8d1）不變。

### 2-3 文件

- `README.md`：PM H 兩行逐字（測試指令接在 `test_iter64` 那行之後；說明接在 `- 第 64 輪自選頁小項` 那行之後）。
- `docs/iterations/README.md`：第 64 輪那行之後加一行，開頭逐字 `- 第 65 輪（2026-12-05 自動多輪選比較頁小圖：F55-延伸c、F63-延伸b，五角色）。`，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 10 行，D402 = A 已同意，在 diff 中）

| 檔案:行 | 改前片段 | 改後 |
|---|---|---|
| `tests/test_iter52.py:509` | `"compare.js?v=f7e0bca5"` | `"compare.js?v=4e7e7d19"` |
| `tests/test_iter53.py:531` | 同上 | 同上 |
| `tests/test_iter54.py:408` | 同上 | 同上 |
| `tests/test_iter55.py:485` | 同上 | 同上 |
| `tests/test_iter56.py:262` | `("compare.js", "f7e0bca5")` | `("compare.js", "4e7e7d19")` |
| `tests/test_iter57.py:139` | `OTHER_V` 的 `("compare.js", "f7e0bca5")` | 同上 |
| `tests/test_iter60.py:190` | `("compare.js", "f7e0bca5")` | 同上 |
| `tests/test_iter61.py:279` | `("compare.js", "f7e0bca5")` | 同上 |
| `tests/test_iter63.py:240` | `"compare.js?v=f7e0bca5"` | `"compare.js?v=4e7e7d19"` |
| `tests/test_iter64.py:173` | `"compare.js?v=f7e0bca5"` | `"compare.js?v=4e7e7d19"` |

- 行號與 PM 二之七完全相同；`git diff -U0 -- tests/`（新檔除外）：`-` 10、`+` 10，每行只換 8 個字元。其他舊測試 0 變更。
- 不用改（實跑通過）：`test_iter48.check_dom`、`test_iter48:293`、`test_iter51.check_cmp`、`test_iter51:444`、`test_iter57` `CMP` 說明逐字、`test_iter23`（動態雜湊）、`test_iter42:306`。**沒有二之七以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter65.py`（342 行，5 個 test、反證 27 項）

- 不連網、不連資料庫：取出 `app.js`（`fmt`、`sgn`、`cls`、`esc`、`md`、`segHTML`、`onSeg`、`noteHTML`）、`stock.js`（`adjFactors`、`qName`、`qShort`）的函式＋整個 `compare.js` 在 node 執行；假 DOM（元素可記錄事件、`document.querySelectorAll('#cmpQSeg button')` 回傳 2 個假按鈕）、Lightweight Charts 替身（記錄每張圖的設定、每條 series 的選項與 `setData`、`remove` 次數、十字線回呼），`disposeKCharts` 同 `stock.js`（逐張 `remove()` 後清空）。沿用 `test_iter32._grab`、`test_iter56._node`（丟錯 → `"ERR"`）、`test_iter52._mut`、詞表 `test_iter61.WORDS` ∪ 守則禁用詞。
- 期望值由 Python 依 PM 二之一規則另算（`dt_want`：日期→值字典；`q_want`：季別聯集排序取最近 8 季），不呼叫被測 JS。
- **改前原始碼**：`old_src(cmp)` 把本輪 5 處（`cmpUrl` 後的兩個純函式、`S` 的 `x:`、3 行計算、HTML 新段、主圖之後的小圖段）換回改前，每處必須正好 1 次；`compare.js` = `4e7e7d19` 時要求結果整檔 sha1 前 8 碼 = `f7e0bca5`（驗收 31）。之後輪次改 `compare.js` 其他地方時整檔那條自動不比。
- 假資料（30 個日曆日當交易日、10 季）：`A1` 一般業（10 季，`ra` 每 5 天一個 null）、`B1` 一般業（缺 202401、202402、202501，`roe` 1 格 null，`ra` 全 null）、`F1` 金融業（`bt` 只有 `bv`）、`E1` ETF（有 `ra`、沒有 `bt`）、`N1` 股票沒有 `bt`／`dt`（仿 7889）、`Z1` 股票 `ra` 全 null、`Q1` 只有 1 季且 `roe = [null]`（仿 3718）、`P1` `prices.d` 中間缺 3 天（依日期對應）。

| test | 內容 | 驗收 |
|---|---|---|
| `test_pure_page` | `check_pure`：PM 驗收 1～8 的手算例逐值（含季別亂序輸入、10 季取最近 8 季、金融業季別算進聯集、ETF／沒有 `bt` 不算） | 1～8 |
| | `check_page`：13 個情境跑 `renderCompare`：當沖段 HTML 逐字（日期代入）、每檔一條 series（顏色 `--cmpN`、`pointMarkersVisible` false、`autoscaleInfoProvider()` = 0～100、null 點只有 `time`）、刻度 `M/D`、圖例（沒有滑過＝最後一天；逐日滑過；離開回最後一天）；季線段 HTML 逐字（切換鈕、說明尾端三句）、`#cmpQT` 標題、series（`pointMarkersVisible` true、沒有 `autoscaleInfoProvider`、時間 = 季底日）、刻度 `qShort`、圖例 `qName`＋1 位小數；點「負債比」只移除舊季線（主圖、當沖圖 `remove` 0 次、`charts` 長度 3）、按鈕 `on` 換、`App.cmpQk = 'dr'`；同次瀏覽重畫預設負債比，換頁時 4 張圖（含切換後新季線）各 `remove` 1 次；全部金融業（夾 ETF）只有一行原因、全部 ETF 只有當沖段、全部沒有 `bt` 且當沖全 null 兩段都不出現；只有負債比沒有切換鈕、標題「近 1 季」、預設 `App.cmpQk = 'roe'` 畫完仍是 `'roe'`；5 種期間當沖點數 = 起點之後的天數、季線內容不變；清單空、`ix.json` 讀不到時沒有新段也沒有新圖 | 10～27 |
| | `check_same`：`bt`、`dt` 拿掉的假資料以新、舊原始碼跑同 13 個情境，畫面與所有圖的 series 全同；完整假資料時主圖 series 與舊相同；清單空、`ix.json` 讀不到時畫面與舊相同（Q65-4） | 26、29、30 |
| | `check_src`：純函式雜湊 `1dccb16dabca`；改前重建整檔雜湊 `f7e0bca5`；新行沒有 node 14 不支援語法；整檔沒有 `localStore`／`localStorage`／`sessionStorage`；「第 65 輪」正好 3 處 | 9、28、31、37 |
| `test_files_words_docs` | `check_files`：`compare.js?v=` = 新 sha1、不再有舊值、`?v=` 共 6 個、其他 5 個逐字且 = 檔案 sha1；`check_words`：新增程式行、README 兩行、`docs/iterations/README.md` 第 65 輪行 0 命中；`check_docs`：位置與次數 | 32、36、38 |
| `test_data` | `site/data/ix.json` 與 2330、1623、2881 存在時，以實際資料跑 `cmpDt`（20 日起點）、`cmpQtr`，印最後一天與最新季（不斷言數字，PM 二之九第 8 點）；檔案不存在或沒有 node 印「略過」 | 39 |
| `test_contrast` | 反證 27 項（下表） | 39 |

實際資料輸出（12/04 匯出）：`20 日當沖（起點 2026-11-06 之後）最後一天：2330 20.03、1623 45.07、2881 45.06`；`ROE 202404～202603（8 季）最新季：2330 42.5、1623 20.6、2881 None`；`負債比 … 2330 29.9、1623 50.8、2881 None`（同 PM 抽樣）。

### 4-1 反證（27 項，PM 二之十一要求的都在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | `cmpDt` 依位置取末 N 格 | `check_pure` |
| 2 | `cmpDt` 含起點日（`d >= b`） | `check_page` |
| 3 | `cmpQtr` 依位置對齊 | `check_pure` |
| 4 | `cmpQtr` 取最早 8 季 | `check_pure` |
| 5 | `cmpQtr` 把 `bv` 當成 `roe` | `check_page` |
| 6 | ETF 用 `!s.x.bt` 判斷（`N1` 被寫成 ETF） | `check_page` |
| 7 | `QO` 不檢查非 null（`Q1` 出現 ROE 鈕） | `check_page` |
| 8 | `drawQ` 內寫 `App.cmpQk` | `check_page` |
| 9 | **`X` 為 null 時讀 `s.x`（`QO`，Q65-4）** | `check_page`（`ix.json` 讀不到時丟錯 → `"ERR"`） |
| 10 | **`X` 為 null 時讀 `s.x`（`fq`，Q65-4）** | `check_same`（同上） |
| 11 | 季線跟期間（期間短時只留 4 季） | `check_page` |
| 12 | 當沖拿掉 `autoscaleInfoProvider` | `check_page` |
| 13 | 季線拿掉 `pointMarkersVisible` | `check_page` |
| 14 | 新圖沒 `push` 進 `charts` | `check_page` |
| 15 | 切換時重建主圖以外全部小圖 | `check_page` |
| 16 | 說明拿掉金融業句 | `check_page` |
| 17 | 說明拿掉「本站沒有 … 的季報資料」句 | `check_page` |
| 18 | 全部金融業時仍畫空季線 | `check_page` |
| 19 | 當沖全 null 仍畫 | `check_page` |
| 20 | 切換鈕文字改回原型 `ROE（近 4 季）` | `check_page` |
| 21 | 改到既有純函式（`cmpR` 多一個空白） | `check_src` |
| 22 | 新程式用 `??=` | `check_src` |
| 23 | 用 `localStore` 記切換 | `check_src` |
| 24 | `?v=` 沒更新 | `check_files` |
| 25、26 | 用詞（清單中的任一詞放在新註解；單字詞放在 README 說明行） | `check_words` |
| 27 | README 測試指令行拿掉 | `check_docs` |

- 第 9 項的失敗方式：`ix.json` 讀不到時 `S` 每個 `x` 是 `undefined`，讀 `s.x.bt` 丟 `TypeError`；harness 以 `.catch` 印 `"ERR"`，檢查回傳失敗（不依賴 node 版本對未處理 rejection 的行為）。其餘 `check_page` 反證都是正常跑完、比對不符而失敗（逐項確認過不是因為丟錯）。

---

## 五、實跑結果

| 項目 | 結果 |
|---|---|
| 改前 `test_iter01`～`test_iter64`（乾淨副本 `sa65c`） | 64 檔 0 FAIL |
| 原型 `test_iter01`～`test_iter65`（副本 `sa65/repo`） | 65 檔 **0 FAIL** |
| 乾淨副本 `sa65c` `git apply --check` → `git apply` | 通過；與原型 `diff -r` 0 差異；65 檔 **0 FAIL** |
| 正式專案 `git apply --check docs/iterations/65/03-design.diff` | 通過（未套用） |
| `test_iter65` 反證 | 27／27 擋下 |
| `compare.js` sha1 前 8 碼 | `4e7e7d19`（`index.html`、10 行舊測試同步） |
| node | v14.17.1 |

---

## 六、資料（只讀 `site/data/`，12/04 匯出，不需改匯出）

- `latest.date` 2026-12-04、`ix.d` 267 天（同分析師、PM）。
- 匯出、JSON 結構、檔案大小 0 變化；比較頁讀檔數不變（R220）；PG 套用後重新整理即生效，不需 `export`。

---

## 七、瀏覽器原型檢查（副本 `sa65/repo/site/`、8002、`?r=65`）

- 載入 `compare.js?v=4e7e7d19`。以下逐字取自畫面（1024 寬淺色），**全部等於 PM 抽樣**：

| 網址 | 當沖圖例（沒有滑過） | 當沖說明期間 | 季線標題／圖例 | 季線說明尾端 |
|---|---|---|---|---|
| `#/compare/2330,2881,0050,6994/w` | `2026/12/04 2330 20.03% 2881 45.06% 0050 23.80% 6994 78.00%` | 2025-12-05～2026-12-04 | `近 8 季 ROE（%，每一季都是往前 4 季的淨利）`；`2026 Q3 2330 42.5% 2881 -- 0050 -- 6994 10.6%`；鈕「ROE｜負債比」 | `2881 是金融、保險等業別，不計算 ROE 與負債比。0050 是 ETF，沒有季報。` |
| `#/compare/2330,1623,2237,9912/20` | `2330 20.03% 1623 45.07% 2237 -- 9912 --` | 2026-11-09～2026-12-04 | `2026 Q3 2330 42.5% 1623 20.6% 2237 -- 9912 -9.9%` | （無） |
| `#/compare/2881,2882/w` | `2881 45.06% 2882 34.85%` | 2025-12-05～2026-12-04 | 沒有季線；一行 `2881、2882 是金融、保險等業別，不計算 ROE 與負債比，所以沒有季線。` | — |
| `#/compare/0050,0056/w` | `0050 23.80% 0056 21.82%` | 2025-12-05～2026-12-04 | 沒有季線段、沒有原因行 | — |
| `#/compare/2330,7889/20` | `2330 20.03% 7889 --` | 2026-12-02～2026-12-04 | `2026 Q3 2330 42.5% 7889 --` | `本站沒有 7889 的季報資料。` |
| `#/compare/3718/w` | `3718 32.42%` | 2026-09-04～2026-12-04 | 沒有切換鈕；`近 1 季負債比（%，季底）`；`2026 Q3 3718 46.6%` | （無） |

- 點「負債比」：標題 `近 8 季負債比（%，季底）`、圖例 `2026 Q3 2330 29.9% 2881 -- 0050 -- 6994 64.3%`、按鈕 on 換到負債比；再切「20 日」：當沖期間變 2026-11-09 起，季線仍是負債比、內容不變；8002 來源 `localStorage` 鍵 0 個（不新增儲存鍵）。
- 寬度：1024、375（深色）、320（淺色）× 上表網址與 `#/today`：頁面 `scrollWidth` = 視窗寬（0 溢出）；375 寬兩張小圖寬 309px；375 深色截圖兩張小圖、圖例、說明可讀，季線圓點與跨過缺季的線正常。
- 主控台錯誤 0。十字線逐點滑過、1024 深色、375 淺色、320 深色留給 PG 冒煙與 QA（驗收 41～46），十字線邏輯已由 `check_page` 逐點驗證。

---

## 八、驗收對照（48 條）

| 驗收 | SA 狀態 | 依據 |
|---|---|---|
| 1～8 純函式 | ✅ | `check_pure` |
| 9 既有純函式不變 | ✅ | `check_src`、`test_iter51:444` |
| 10～14 當沖段 | ✅ | `check_page` |
| 15～22 季線段、切換、說明、`nq` | ✅ | `check_page`（22 另有反證 6） |
| 23、24 全部金融業／全部 ETF | ✅ | `check_page` |
| 25 釋放 | ✅ | `check_page`（換頁 4 張各 `remove` 1 次） |
| 26 `ix.json` 讀不到 | ✅ | `check_page`、`check_same`；反證 9、10（Q65-4） |
| 27 期間切換 | ✅ | `check_page`（5 種期間） |
| 28 不新增儲存鍵 | ✅ | `check_src`；第七節實測 0 鍵 |
| 29、30 主圖與舊假資料輸出不變 | ✅ | `check_same`、`test_iter48`、`test_iter51`、`test_iter57` 通過 |
| 31 只改五處、`-` 2 行 | ✅ | `check_src`（改前重建 = `f7e0bca5`）；numstat 39／2 |
| 32 `?v=` | ✅ | `check_files` |
| 33 `git diff --stat` 範圍 | ✅ | 第一節 |
| 34 舊測試 10 行 | ✅ | 第三節 |
| 35 65 檔 0 FAIL | ✅（副本） | 第五節；PG 套用後再跑 |
| 36 用詞 | ✅ | `check_words`；本檔另 grep（第十節） |
| 37 node 14 語法 | ✅ | `check_src` |
| 38 文件位置 | ✅ | `check_docs` |
| 39 新測試涵蓋＋反證＋`test_data` | ✅ | 第四節 |
| 40 不連網、不連資料庫 | ✅ | 只用 node 與讀檔 |
| 41～45 瀏覽器數字 | ✅（SA 原型） | 第七節；PG、QA 在 8001 再測 |
| 46 6 組寬度×色彩 | ✅／⏳ | SA 測 1024 淺、375 深、320 淺；其餘由 PG／QA |
| 47 守則 | ✅ | SA 0 請求、0 寫入、0 次 `export` 等 |
| 48 上線後 | ⏳ | 下次收集匯出後、2027-01-15 起季報窗口 |

---

## 九、和 PM 的差異與發現

1. **新測試 342 行**（PM 估 180～240）：多出的是假 DOM／LWC 替身、8 檔假資料、Python 另算期望值、逐點圖例比對、新舊原始碼逐情境比對與 27 項反證；仍在上限 580 內。
2. **`compare.js` ＋39／−2**（PM 估 ＋41／−2）：PM 的 ★ 修改都改在原型既有行內，行數同原型。
3. **季線時間軸刻度**：LWC 會自行挑選刻度（375 寬實測只標 `25Q1`、`26Q1`），不是每季都標；圖例與滑過時的日期都是完整季別（`2026 Q3`）。PM F 寫「時間軸刻度 `24Q4`～`26Q3`」指的是範圍，SA 不改，只記錄給 QA。
4. **之後輪次改到 `compare.js`**：`test_iter65.check_src` 只在 `compare.js` = `4e7e7d19` 時比對改前整檔雜湊；`check_files` 逐字鎖其他 5 個 `?v=`（同第 64 輪慣例），之後改 `app.js` 等時要列為舊測試改動。
5. **反證的失敗方式**：第 9 項（Q65-4）在 node 14 是未處理的 promise rejection、不會讓程序以非 0 結束；harness 加 `.catch` 印 `"ERR"`，避免依賴 node 版本。

---

## 十、禁用詞檢查

- `test_iter65.check_words`：新增程式行、README 兩行、`docs/iterations/README.md` 第 65 輪行對 `test_iter61.WORDS` ∪ 守則禁用詞 0 命中。
- 本檔以同一詞表 grep：0 命中。`03-design.diff` 的 `+` 行只有 `test_iter65.py` 詞表定義那 2 行（`WORDS = T61.WORDS | {…}`，詞表本身，同 `test_iter64` 慣例）與 `.replace("借券賣出", "")`（守則例外詞）命中，其他 0 命中。

---

## 十一、風險

| 風險 | 處理 |
|---|---|
| 使用者 8000 有舊快取 | `?v=` 更新即換新 `compare.js`；JSON 不變 |
| 12/07（一）晚確認 | 只改 `compare.js`、`index.html`、文件、測試；不改匯出、收集、`check`、資料表、JSON（R231），可在 12/07 前套用（D403 = A） |
| 52 週 4 條當沖線偏密（Q65-1） | 照 D395 A；等使用者回饋 |
| 之後輪次改到本輪 5 處或純函式 | `test_iter65` 會失敗，屆時列為舊測試改動 |

---

## 十二、PG 上線步驟（D403 = A：SA 完成後即可，不需 `export`）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束。
2. `git apply --check docs/iterations/65/03-design.diff` → `git apply docs/iterations/65/03-design.diff`；失敗就停下。
3. 核對：`shasum site/compare.js` 前 8 碼 = `4e7e7d19`；`git diff --numstat` = README 2／0、`docs/iterations/README.md` 1／0、`site/compare.js` 39／2、`site/index.html` 1／1、`test_iter52`／`53`／`54`／`55`／`56`／`57`／`60`／`61`／`63`／`64` 各 1／1、`tests/test_iter65.py` 新檔 342 行。
4. 全部測試：`for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 41～46 的 1024 寬＋375 寬）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不做**：`backup`、`export`、`collect`、`history`、`catchup`、`setup-db`、git commit／push。

---

## 需要使用者決定的事項（D404 起；目前最大 D403）

- **本輪沒有新的 D**。二之七以外的舊測試不需要改；`test_iter48`、`test_iter51` 錨點都成立。
- 第九節第 1 點（測試 342 行）、第 3 點（季線刻度由 LWC 挑選）只記錄，SA 傾向照現狀，不另開 D。
- 下一個可用 D 編號：**D404**。
