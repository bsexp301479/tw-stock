# 第 57 輪 設計（SA）：名詞小辭典補 6 條（F57-1～F57-6：sx、lm、roe、mn、pm、ixr）

> 依 `02-pm.md`（驗收 25 條、6 條名詞逐字、D291～D297 = A、PM 自行決定 7 點照 PM）。原型做在 scratchpad 副本 `r57sa/`：rsync 時排除 `.env`、`.git`、`_backups`、`_archive`、`logs`，再用 `git init` 做 baseline。`03-design.diff` 是相對目前專案（HEAD 1c18d48）的完整改動，已在專案根目錄跑過 `git apply --check`，通過，但沒有套用。
> 本文件只描述資料與畫面，不涉及任何投資判斷。

## 一、守則與實測

- 本輪 **0 個外部請求、0 次連資料庫、0 次 `export`**（PM 二之十：不需實測）。
- 專案目錄只新增本檔與 `03-design.diff`；所有改動都在副本進行，沒有任何 git 操作（副本自己的 baseline 不算）。
- 8002 從副本啟動，用內建瀏覽器檢查（見第五節），結束後依守則復原，並確認 8002 已關閉。沒有碰 8000。

## 二、改檔與行數（`03-design.diff` 487 行）

| 檔案 | 加 | 減 | 內容 |
|---|---|---|---|
| `site/help.js` | 6 | 0 | 6 個名詞資料列，逐字照 PM 二之一，位置照二之二 |
| `site/index.html` | 1 | 1 | `help.js?v=5c260c9a` → **`2828a8d1`** |
| `README.md` | 2 | 0 | 測試指令 1 行（在 `test_iter56` 之後）、第 57 輪段落 1 行（在第 56 輪段落之後） |
| `docs/iterations/README.md` | 1 | 0 | 第 57 輪一行，先寫到設計為止，PG、QA 再補 |
| `tests/test_iter57.py` | 230 | 0 | 新測試 |
| 舊測試 10 個檔 | 15 | 15 | D297 的 14 行，加上 D298 = A 的 `test_iter47:346`（見第六節） |

- `app.js`、`stock.js`、`compare.js`、`tools.js`、`app.css`、`twstock/`、`site/data/`、`docs/dblayout.md` 都是 0 行。

## 三、`site/help.js`

- 插入位置：`grp` 之後插 `sx`；`rsi` 之後插 `lm`；`rev` 之後依序插 `roe`、`mn`；`units` 之後插 `pm`；`tr` 之後插 `ixr`（沒有連結，只有 3 項）。
- 6 列不是手打的：由腳本從 `57/02-pm.md` 二之一的列 regex（同 `test_iter45._want`）取出後產生。字串用單引號，內容沒有單引號、反引號或 `${`。
- 資料列沒有行尾註解（PM 二之二第 7 點）。`HELP` 之前的兩行註解，以及陣列之後的 `helpHTML`、`renderHelp` 一字未改；`test_iter57` 用改前的 sha1 鎖住這兩段（head `74e794347094`、tail `a970592fb13b`）。
- 用 node v14.17.1 載入：8 組、**49 個名詞、30 個連結**。各組順序：
  - flow：inst、quad、grp、**sx**、aetf
  - px：…、rsi、**lm**
  - fund：…、rev、**roe**、**mn**
  - etf：units、**pm**、issuer、tr、**ixr**

## 四、`?v=`（`site/index.html`）

| 檔案 | 改前 | 改後 |
|---|---|---|
| `help.js` | `5c260c9a` | **`2828a8d1`**（副本 `help.js` 的 sha1 前 8 碼） |
| `app.js`、`app.css`、`stock.js`、`tools.js`、`compare.js` | `a18b2718`、`d1508f41`、`c5d8e024`、`0a050889`、`f7e0bca5` | 不變 |

- `HTML.count("https://") == 2` 不變。

## 五、測試

### 副本實跑

- 套用前（baseline）跑 `test_iter01`～`test_iter56`：56 檔 0 FAIL。
- 只套 D297 的 14 行時，`test_iter47` FAIL（`:346` 鎖 etf 組只有 units、issuer、tr），所以停下回報，提出 D298。D298 = A 後多改這 1 行。
- 最終跑 `test_iter01`～`test_iter57`：**57 檔 0 FAIL**。

### `tests/test_iter57.py`（230 行、6 個 test 函式、27 個反證）

| test | 涵蓋驗收 | 方式 |
|---|---|---|
| `test_data` | 1～4 | 先跑 `T45.check_data`：逐字比對 `_want()`、49 個名詞、30 個連結、允許規則、法規數字。再另外檢查 6 列和 `57/02-pm.md` 二之一逐字相同；位置：`sx` 緊接 `grp`、`lm` 是 px 最後、`rev`→`roe`→`mn` 是 fund 最後三個、etf 恰為 units、pm、issuer、tr、ixr；5 個連結逐字相同，`ixr` 沒有連結 |
| `test_sync` | 5～10 | 27 組（名詞字句, 程式片段, 程式字句），程式片段用 `_grab`／`_grab_py` 取 `limit_flag`、呼叫行、選股 `lm`／`mnd` 條件行、`mn_export`、`mn_recent`、`mnCard`、`renderBs`、`sxCard`、`renderHoldings`、`holding_export`、`stock.js` 近期表現報酬指數行、`compare.js` 點線說明行。例如「漲停價 = 參考價 × 1.1 依升降單位捨去」↔ `(1, Decimal("1.1"), ROUND_FLOOR)`、「個股頁列近 30 天」↔ `timedelta(days=29)`、「自選的近 7 天」↔ `timedelta(days=6)`、「和淨值比用的是同一份申報資料」↔ `renderBs`「和頂端股價淨值比用的每股淨值是同一份申報資料」。另外檢查「ETF 不標」：`export.py` 的 `limit_flag(` 只出現 2 次（定義＋股票 `snapshot`） |
| `test_page` | 11、12 | 用 node 執行 `help.js`（`T45._page` 替身），測 `#/help/sx`、`lm`、`roe`、`mn`、`pm`、`ixr` 與 `#/help`：網址、捲動目標、`requestAnimationFrame` 次數、`help-t` 49 個、組卡 8 個、chip 8 個、只有 1 個 `on`、首尾段落相同。另外重跑 `T45.check_page`（vr、credit、xyz）與 `T47.check_help`（tr） |
| `test_files_words` | 13～16 | `help.js?v=` = sha1；其他 5 個 `?v=` 不變；`https://` 2 個；`help.js` 頭尾 sha1 不變；用詞掃描 6 列、README 兩行（詞表 = 禁用詞 ∪ `T55.ADVICE` ∪ `T45.ADVICE` ∪ 利多、利空、重要、貴、越高越好）；node 14 語法、不含 `${` 與反引號 |
| `test_docs` | 17、18 | README 測試指令行逐字且在 `test_iter56` 之後；`- 第 57 輪名詞說明補齊：` 行含 6 個代號、`49 個名詞`、`30 個連結`、`改算法時要同步修改 \`help.js\``，不含其他輪次，位置在第 56 輪段落之後；`docs/iterations/README.md` 有第 57 輪 |
| `test_contrast` | 19 | 27 個反證，全部擋下 |

反證清單（PM 二之十的 14 種全部涵蓋，另加 13 種）：

1. `lm` 的 1.1 改 1.2
2. `limit_flag` 的 `Decimal("0.9")` 改 `Decimal("0.85")`（名詞不變）
3. `mn_recent` 的 `days=6` 改 `days=7`
4. 刪一個名詞（`ixr`）
5. `mn` 移到 `chip` 組
6. `pm` 與 `units` 對調
7. `ixr` 加連結 `#/compare`
8. `sx` 連結改 `#/today/xyz`
9. `roe` 改成「股東權益」
10. 定義加「建議」
11. 定義加「2027」
12. `help.js?v=` 沒更新
13. `https://` 多 1 個
14. README 行缺 `49 個名詞`

另加：
- `mn_export` 的 `days=29` 改 30
- 新上市不標的 `<= 5` 改 `<= 10`
- 多一處呼叫 `limit_flag`（ETF 不標）
- `renderBs` 負債比說明改了
- `mnCard` 改「近 31 天」
- `sxCard` 改成不含上櫃
- 持股頁折溢價公式改了
- 比較頁報酬指數說明改了
- `#/help/代號` 不捲動
- `helpHTML` 程式改了
- 其他 `?v=` 被改
- README 行寫到別的輪次
- README 沒有測試指令

### 瀏覽器（8002，從副本啟動，可選項目）

- `#/help`：8 組、49 個名詞、8 個 chip。逐一切到 6 個新代號：都是 `class="help-t on"`、淡色底（`rgb(248, 247, 243)`），連結依序是 `#/today/flow`、`#/rank/p+`、`#/rank/screen`、`#/today/ov`、`#/etf/active`，`ixr` 沒有連結。
- 1024 淺色與 320 深色下，`#/help`、`#/help/roe`、`#/help/lm` 的 `scrollWidth = innerWidth`；主控台沒有錯誤。
- 捲動定位沒驗到：內建瀏覽器的面板是隱藏狀態，`requestAnimationFrame` 不執行，既有的 `#/help/vr` 同樣不捲。這不是本輪改動造成的；捲動排程已由 node 驗證。驗收 22「頂欄下方完整可見」留給 QA 在 8001、面板顯示時實測。
- 復原：preset desktop＋colorScheme light；localStorage 設為 `{"tw.todayTab":"ov","tw.stockTab":"k"}`（8002 origin）；`pkill` 後 `lsof -iTCP:8002 -sTCP:LISTEN` 沒有輸出。

## 六、舊測試逐行（D297 的 14 行＋D298 的 1 行 = 15 行）

| # | 檔案:行 | 改法 | 原因 |
|---|---|---|---|
| 1 | `tests/test_iter45.py:30` | `_want` 的 `re.sub` 仍是 1 行。比對改成 `(adj\|issuer\|dt\|grp\|rsi\|rev\|units)`；預設參數 `n` 改成 dict：從 47（adj、tr）、55（dtr）、57（sx、lm、roe、mn、pm、ixr）三份 PM 依代號取列。替換規則：adj 直接換掉；其他代號接在原列之後：issuer→tr、ixr；dt→dtr；grp→sx；rsi→lm；rev→roe、mn；units→pm。行尾註解加「第 57 輪 D297：6 個名詞（57/02-pm.md 二之一）」 | 名詞逐字比對；47、55 輪原有的插入結果不變（同一個 adj、tr、dtr 列、同位置），沒有新增行 |
| 2 | `tests/test_iter45.py:49` | `!= 43` → `!= 49` | 名詞數 |
| 3 | `tests/test_iter45.py:57` | `!= 25` → `!= 30` | 連結數（D294） |
| 4 | `tests/test_iter45.py:122` | `== 43` → `== 49` | 頁面 `help-t` 數 |
| 5 | `tests/test_iter47.py:345` | `== 43` → `== 49` | 同上 |
| 6 | `tests/test_iter47.py:346`（**D298**） | `["units", "issuer", "tr"] and len(etf[2]) == 3` → `["units", "pm", "issuer", "tr", "ixr"] and len(etf[3]) == 3` | etf 組多了 pm、ixr；`etf[3]` 仍是 tr，原本「tr 沒有連結」的意思不變 |
| 7 | `tests/test_iter48.py:301` | `help.js?v=5c260c9a` → `2828a8d1` | 版本字串 |
| 8 | `tests/test_iter48.py:359` | 反證原字串同上 | 同上 |
| 9～14 | `test_iter49:261`、`test_iter50:376`、`test_iter51:501`、`test_iter52:509`、`test_iter53:531`、`test_iter54:408` | 同上 | 同上 |
| 15 | `tests/test_iter56.py:262` | `("help.js", "5c260c9a")` → `("help.js", "2828a8d1")` | 同上 |

- 第 1 行改完後，`T45._want()` 的結果和副本 `help.js` 的 `HELP` 完全相同。adj、tr、dtr 三列內容與位置和改前相同。
- 沒改的鎖點照 PM 二之六（`test_iter45:159`、`test_iter46:328`、`test_iter47:356／377／383`、`test_iter55:488／512`），實跑都通過。
- `<新值>` 由 PG 重算 sha1 確認。若 PG 套用後的 `help.js` 和副本逐位元組相同，就是 `2828a8d1`。

## 七、和 PM 的差異

1. **舊測試 15 行**（PM 列 14 行）：多 `test_iter47:346`，分析師和 PM 漏列了這個鎖點（鎖的是 etf 組的代號順序，不是名詞數）。依 PM 二之六停下回報，提出 D298，照建議 A 後補上。
2. **新測試 230 行**（PM 估 150～190）：`SYNC` 綁了 27 組字句（比驗收 5～10 列的多，例如「近 4 季淨利的算法和近 4 季 EPS 相同」「和淨值比用的是同一份申報資料」），反證 27 個（PM 要求 14 個）。
3. `test_files_words` 另外用 sha1 鎖 `help.js` 的頭尾（`helpHTML`、`renderHelp` 不改），對應 PM 二之二第 7 點。
4. `docs/iterations/README.md` 那行 SA 先寫到設計為止，PG、QA 在同一行後面補（同第 56 輪）。

其餘（6 條定義逐字、位置、連結、`?v=` 只改 `help.js`）和 PM 相同。

## 八、PG 上線步驟

1. `cd /Users/wudongliang/ClaudeWorkSpace/tw-stock && git apply --check docs/iterations/57/03-design.diff && git apply docs/iterations/57/03-design.diff`。
2. 確認 `shasum site/help.js | cut -c1-8` = `2828a8d1`，並和 `index.html` 一致。
3. 全部測試：`for f in tests/test_iter*.py; do python3 "$f" >/dev/null 2>&1 || echo FAIL $f; done` → 0 FAIL（57 檔）。
4. 不需要 `export`、`backup`，也不碰資料庫。冒煙測試用 8001（先 `pgrep -fl twstock`），看 `#/help` 有 49 個名詞、`#/help/lm` 有捲到並加底色；結束時關掉 8001，瀏覽器依守則復原。
5. `git diff --stat` 只有第二節的檔案；在 `docs/iterations/README.md` 第 57 輪那行補 PG 部分，寫 `04-dev.md`。

## 九、需要決定的事項

| 編號 | 問題 | 選項 | 建議 |
|---|---|---|---|
| D298 | `test_iter47:346` 鎖 etf 組只有 units、issuer、tr，D297 的 14 行不夠 | **A**：多改這 1 行，鎖成新的 5 個代號（舊測試共 15 行）；B：只篩 units、issuer、tr 三個比對（放寬第 47 輪的鎖）；C：把 pm、ixr 移出 etf 組（違反 D293 與 PM 二之一） | **A** |

- 下一個可用 D 編號：**D299**。

## 十、疑慮與備註

- 用詞：diff 的 `+` 行用 `test_iter57.WORDS` 掃描，網站文字與 README 段落 0 處命中。命中的只有 `test_iter57` 的詞表常數、反證字串，以及 `docs/iterations/README.md` 那行的流程用語「照建議」（同前幾輪，不是網站文字）。
- PM 待辦 Q57-3（被動 ETF 淨值）、Q57-4（當晚查當天）發生時，`pm`、`mn` 的定義要改，`test_iter57` 的 `SYNC` 會一起擋下，需要同步更新。

## 使用者決定（2026-12-02）：D298 照建議 A（使用者指示多輪照建議執行）
