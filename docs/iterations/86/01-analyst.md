# 第 86 輪｜分析師：待辦小項整理（D562、D560、D573、日均差 -0.0、D571）

- 使用者選「待辦小項整理」。底稿 HEAD `c7deb51`（第 85 輪已套用），資料日 2026-12-15。
- 方法：讀程式與測試原始碼、`site/data` 現有匯出檔計數、這台 Mac 的指令環境。資料庫沒有連線（本輪需要的數字都能從匯出檔得到）；沒有外部請求，沒有跑 collect／history／export，沒有開瀏覽器。
- 使用者在場：D584 起由使用者決定，下面只寫傾向。

## 一、五項現況總表

| # | 項目 | 仍存在？ | 位置 | 影響 |
|---|---|---|---|---|
| 1 | D562 提示指令用 `python` | 是 | `health.py`、`catchup.py`、`history.py`、`__main__.py`、`app.js` 共 16 行（下節） | 這台 Mac `which python` → not found，只有 `/Library/Frameworks/.../python3`；沒有 `.venv`。複製提示直接失敗 |
| 2 | D560 類股指數表不能用鍵盤 | 是 | `app.js:273-276`（排序表頭、列的點擊）、`sxCard`（`app.js:320`） | 列與排序欄都沒有 `tabindex`、沒有 `keydown`；只用鍵盤無法排序、無法展開走勢 |
| 3 | D573 月營收說明「12～12 月」 | 是 | `stock.js:1107`（`renderRevenueYoY` 的 `noteHTML`） | 最新營收月是 11 月的 **1,975 檔**都寫「去年 12～12 月只有去年」；去年整年沒有資料的 **15 檔**（含 8 檔舊檔，見 QA84-01）也寫 |
| 4 | 電腦泡泡圖滑過「-0.0億/天」 | 是 | `app.js:963`（`drawBubble` 的 `customdata`） | 手機清單第 84 輪已改（`app.js:850`），滑過文字仍用原值 `sgn(f[1], 1)`；−0.05～0 顯示 `-0.0`、0～0.05 顯示 `+0.0`（第 84 輪記錄：農業科技、金融科技） |
| 5 | D571 未滿一年 ETF 不標 | 是 | ETF 列表 `app.js:1658`、自選 ETF 表 `app.js:1920` | 上市未滿 365 天且近一年有配息的 ETF **25 檔**（00400A、00401A…00999A）；`latest.json` 的 `etfs.rows` 沒有上市日或未滿一年的欄位，網站端算不出來 |

## 二、項目 1：D562 指令提示

### 2.1 盤點（印給人看的指令）

| 檔案:行 | 時機 | 現在 |
|---|---|---|
| `health.py:392、394、395` | `check` 最後的 👉 指令提示 | 已是 `python3`（不用改） |
| `health.py:441` | 資產負債表晚交提示 | `python -m twstock history … --only balance --force` |
| `health.py:616` | 最近收集失敗：缺口過大 | `python -m twstock history --start … --end …` |
| `health.py:637、656、720、766、795` | 集保、公司基本資料、重大訊息、當沖、證交所指數尚未建立資料表 | `python -m twstock setup-db` |
| `health.py:804、805` | 證交所指數漏收 | `python -m twstock history … --force`、`python -m twstock export` |
| `catchup.py:263` | 連不上資料庫 | `python -m twstock setup-db` |
| `catchup.py:379` | 缺口超過 N 個交易日 | `python -m twstock history --start …` |
| `history.py:108、130` | 資料表不存在 | 已是 `python3` |
| `history.py:156` | 重大訊息補抓完成 | `python -m twstock export` |
| `__main__.py:63` | `--days` 超過上限 | `python -m twstock history` |
| `__main__.py:165` | 埠已被使用 | `python -m twstock serve --port N` |
| `__main__.py:197` | argparse `prog`（`usage:` 與參數錯誤訊息開頭） | `python -m twstock` |
| `app.js:1482、1495、1624、2105` | 網站提示（選股、ETF、資料停在） | 已是 `python3` |
| `app.js:2212` | 找不到 `latest.json` | `<code>python -m twstock export</code>` |

合計要改 **16 行**（health 9、catchup 2、history 1、`__main__` 3、app.js 1）。已是 `python3` 的 10 行不動。

### 2.2 另列：說明文字與內部用法（不是錯誤提示）

- `__main__.py:4-29` 模組說明 26 行：`--help` 會當 epilog 印出；內容和 README「日常使用」相同。
- README：`python -m twstock` 33 處、`python3 -m twstock` 3 處。README:44 寫明「指令在 Mac 用 `.venv/bin/python`，在 Windows 用 `.venv\Scripts\python`」，所以 README 的 `python` 是照 `.venv` 的寫法，前後一致；只是這台 Mac 沒有 `.venv`。
- 內部用法不改：`app.js:1` 註解；`scripts/mac/*` 用 `.venv/bin/python`，找不到時退回 `python3`；`scripts/windows/*` 退回 `python`。
- Windows 一般沒有 `python3` 指令。程式說明自稱「Mac / Windows 通用」，但 `check` 的 👉 提示與網站提示已經寫 `python3`，Windows 本來就要自己換。改成 `python3` 不會讓 Windows 變差，只是維持現狀。

### 2.3 做法

| 選項 | 內容 | 程式行數 | 舊測試 |
|---|---|---|---|
| A | 16 行的 `python -m` 改 `python3 -m`，只改文字 | 16 | 21 行（2.4） |
| B | `config.py` 加常數 `CLI = "python3 -m twstock"`，16 處改用 `{CLI}`；health、catchup、history、`__main__` 各加 import | 約 21 | 同 A，另外 `test_iter81:310` 的變異字串要配合原始碼字面 |
| B' | 同 B，但依作業系統選 `python`／`python3` | 約 22 | 同 B；會讓輸出依平台不同，算行為改動，不列傾向 |

A、B 輸出完全相同。B 只省下以後新增提示時的一致性，但目前沒有規則要求新提示走常數，app.js 也用不到 Python 常數；A 改動最小。

### 2.4 鎖住這些字串的舊測試（A、B 都要改）

| 檔:行 | 鎖的內容 |
|---|---|
| `test_iter03:953` | catchup:379 缺口提示（子字串 `python -m twstock history`） |
| `test_iter43:312、328` | health:637 集保 setup-db |
| `test_iter53:331、357`、`test_iter54:382` | health:720 重大訊息 setup-db |
| `test_iter54:336` | history:156 補抓完成 |
| `test_iter55:373` | health:766 當沖 setup-db |
| `test_iter62:70` | health:441 balance 重抓 |
| `test_iter62:165、169` | health:616 缺口過大 |
| `test_iter62:219` | catchup:379（正規式） |
| `test_iter62:292、324` | health:656 公司基本資料 setup-db |
| `test_iter81:37、56、57` | health:795、804、805 |
| `test_iter81:233` | 正規式 `python -m twstock ([^，]+)` |
| `test_iter81:310` | 變異測試的原始碼字面 |
| `test_iter74:35` | catchup.py 改前重建的整檔 sha1（`OLD_C`），無條件比對 |
| `test_iter76:34` | catchup.py 改前重建（`OLD_C`）與 health.py 整檔 sha1（`HEA_C`），無條件比對 |

共 **21 行、9 檔**。`test_iter81:150`、`test_iter83:65` 的整檔雜湊有「之後輪次改動就不比」的條件，不受影響。只改說明（D585＝B）時另有 `test_iter06:539`、`test_iter51:247`、`test_iter52:329`、`test_iter54:46`、`test_iter55:354`（鎖 `__main__` 說明行）。`__main__:63、165、197` 沒有測試鎖。

## 三、項目 2：D560 類股指數表鍵盤

- 重現（讀碼）：`sxCard` 的 `<tr data-sx>` 與 `<th class="sort">` 都不是可聚焦元素；`renderToday` 只掛 `click`。全站只有搜尋框與自選拖曳把手有 `keydown`。
- 另一個問題：每次點擊都整頁 `renderToday()` 重畫，就算能用 Enter，焦點也會回到頁面開頭（QA80 已記錄）。

| 選項 | 內容 | 行數 | 舊測試 |
|---|---|---|---|
| A | 不動 `sxCard` 模板；在 `renderToday` 的接線處：重畫後給 `.sx th.sort`、`.sx tr[data-sx]` 設 `tabIndex = 0`，`.sx` 上掛一個 `keydown`（Enter／空白鍵 → `click()`，並記下按的是哪一列／哪一欄），重畫後把焦點放回同一列／欄 | app.js 約 5 | 只有 app.js 版號 4 行 |
| B | 直接在 `sxCard` 模板加 `tabindex="0"` 與 `aria-expanded` | app.js 約 4 | 另改 `test_iter51:380、381`、`test_iter80:54、222、225、229` 等約 6 行 |
| C | 不做，等全站可點的列一起處理 | 0 | 0 |

A 的好處是 `sxCard` 輸出不變，第 51、80 輪的逐字比對都不用動。

## 四、項目 3：D573 月營收說明

- 現在：`M + 1 <= 12 ? \`${M + 1}～12 月只有去年，供參考\` : '全年對照'`，只看最新月份 M，不看去年有沒有資料。
- `site/data/stocks` 計數：最新營收 2026/11 的 1,975 檔都寫「12～12 月」；2026/09 14 檔、04 7 檔、10 1 檔、02 1 檔。去年整年沒有資料 15 檔（3718、6825、7835、7848、7867、7869、7889 在行情清單內；其餘 8 檔是 QA84-01 說的舊檔）。
- 這句話只在 12/10 到隔年 1/10（最新是 11 月）會出現「12～12 月」，其他月份是「N～12 月」正常寫法。
- 做法：算出 M+1～12 月中去年有資料的月份；有 → 寫「去年 12 月只有去年」或「去年 N～12 月只有去年」；沒有 → 不寫這一句；M＝12 且去年整年都沒有 → 也不寫「全年對照」。`stock.js` 約 2～3 行（新程式不用 `.at(`，見 `test_iter61.NODE14`）。
- 舊測試：沒有測試鎖這段文字（`test_iter84` 只比對後半句「年增是官方公布值…」，不受影響）；只有 stock.js 版號 11 行（和 app.js 一起改時兩者合計 13 行，同第 85 輪）。

## 五、項目 4：泡泡圖滑過文字的日均差

- 位置：`app.js:963` `sgn(f[1], 1) + '億/天'`。手機清單在 `app.js:850` 用 `Math.abs(dv) < 0.05 ? 0 : dv`。
- 做法 A：同一行改成 `sgn(Math.abs(f[1]) < 0.05 ? 0 : f[1], 1)`，0 寫「0.0億/天」，和手機清單一致。1 行。
- 做法 B：同一行連「漲跌」`sgn(f[2]) + '%'` 也處理 `-0.00%`。行數不變，但手機清單的漲跌（`app.js:852`）與比較頁圖例（QA80）也有同樣寫法，只改滑過文字會不一致。
- 舊測試：`test_iter28:200` 逐字鎖這一行，要改 1 行。泡泡圖顏色用 `marker.color`（漲跌），不受影響。

## 六、項目 5：D571 未滿一年 ETF

- 個股頁的判斷（`stock.js:272`）：`etfp` 第一筆日期晚於「最後一筆往前 365 天」→ 未滿一年。用同一規則數：未滿一年 68 檔，其中近一年有配息 25 檔。
- 列表和自選讀 `latest.json` 的 `etfs.rows`，裡面只有配息欄（`dvd`、`dvn`、`dvx`、`dvc`）與報酬欄，沒有上市日；網站端算不出，**一定要改匯出**。
- 做法 A：`export.py` 在寫 `edv[code]`（約 2418 行）之後加一行：有 `dvc` 而且 `E["prices"]["d"][0]` 晚於最後一筆往前 365 天，就加 `"y1": 1`（鍵名由 SA 定）；不改 `etf_block` 的參數，`test_iter36:133`、`test_iter46:102` 鎖的呼叫行不變。網站：兩個表的「配息率」格有 `y1` 時加 `<span class="sub2">未滿一年</span>`。export 約 2 行、app.js 2 行、README 欄位說明 1 行。
- 舊測試：`test_iter64:29` 鎖 `etfWatchTable` 函式雜湊（無條件），1 行；`test_iter42`、`test_iter47` 用固定資料跑 `etfWatchTable`，資料沒有 `y1`，輸出不變。
- 限制：使用者下次執行 export 之後才會出現；export 之前畫面和現在一樣，不會出錯。不用新資料表、不發新請求。
- 做法 B：不做，等下次改 ETF 列表時一起做。

## 七、順帶看到的同性質小問題（只列，不擴大範圍）

1. `export.py:1788、1830、1892、1928、2503`、`profile.py:134` 寫「請執行 setup-db」，沒有 `python3 -m twstock` 前綴，不能直接複製；`export.py:2065`「請先執行 collect / history」、`catchup.py:265`「重跑 collect --catch-up」同樣。
2. README:44 只寫 `.venv/bin/python`，沒有提到沒建 `.venv` 時用 `python3`（這台 Mac 就是這樣）。
3. 泡泡圖滑過「漲跌」、手機清單「漲跌」、比較頁圖例在 −0.005%～0 之間寫 `-0.00%`（QA80 已記錄比較頁）。
4. 全站可點的列都只有滑鼠：`tr[data-code]` 10 種表、泡泡清單 `tr[data-bl]`、ETF 列 `tr[data-etf]`。D560 只處理類股指數表。
5. `site/data/stocks/` 仍有 8 檔不在行情清單的舊檔（QA84-01），會讓上面各種計數多出幾檔；清理要動匯出，不屬於本輪。
6. 第 84 輪的個股頁小卡寫「未滿一年」，但「近一年配息」金額欄在列表也沒標；做法 A 只標配息率格（誤會的是比率），金額欄不標。

## 八、價值排序與本輪範圍傾向

| 排序 | 項目 | 理由 |
|---|---|---|
| 1 | D562 指令提示 | 收集出問題時使用者照提示複製，這台 Mac 一定失敗；16 行文字 |
| 2 | D573 月營收說明 | 目前 1,975 檔個股頁的預設檢視都看得到「12～12 月」 |
| 3 | D571 未滿一年 ETF | 25 檔的配息率只含不到一年的配息，看起來偏低，容易誤讀；要匯出 |
| 4 | D560 鍵盤 | 只用鍵盤的人無法操作；5 行 |
| 5 | 日均差 -0.0 | 只有幾個族群、只在滑過時出現；1 行 |

行數估計（傾向全做時）：

| 類別 | 行數 |
|---|---|
| 程式 | 約 31 行（Python 15＋export 2；app.js 1＋5＋1＋2；stock.js 3；index.html `?v=` 2）＋ README 欄位與輪次紀錄約 3 行 |
| 舊測試 | 36 行：指令 21、版號 13（app.js、stock.js）、`test_iter28:200` 1、`test_iter64:29` 1 |
| 新測試 | 估 150～200 行 |

都在每輪上限（程式約 770、測試約 580）之內。只有項目 5 需要匯出；不需要寫資料庫、不需要回補。

## 九、待使用者決定（D584 起）

| 編號 | 問題 | 選項 | 傾向 |
|---|---|---|---|
| **D584** | 16 行印給人看的指令怎麼改 | **A** 直接改 `python3 -m`；**B** 加共用常數 `CLI` | **A**：輸出相同、行數最少；常數目前只有 Python 端用得到 |
| **D585** | `__main__` 說明 26 行與 README 33 處 | **A** 不改，README:44 補一句「沒有 `.venv` 時用 `python3`」；**B** 全改 `python3`（另改 5 行舊測試） | **A**：README 的 `python` 是照 `.venv` 的寫法，本身一致；補一句就說清楚 |
| **D586** | D560 鍵盤怎麼做 | **A** 重畫後用 JS 補 `tabIndex`、Enter／空白鍵、焦點放回；**B** 改 `sxCard` 模板；**C** 不做 | **A**：`sxCard` 輸出不變，舊測試只有版號 |
| **D587** | D573 說明怎麼寫 | **A** 依去年實際有資料的月份寫，沒有就不寫；**B** 不做 | **A**：2～3 行，沒有鎖文字的舊測試 |
| **D588** | 日均差 -0.0 | **A** 只改日均差；**B** 同一行連漲跌 `-0.00%` | **A**：漲跌的 `-0.00%` 在三處都有，只改一處會不一致 |
| **D589** | D571 列表與自選標「未滿一年」 | **A** 本輪做（匯出加一欄，使用者下次 export 後出現）；**B** 不做 | **A**：不改參數、不加表，行數小；若本輪不想動匯出就選 B |
| **D590** | 舊測試 36 行（第二節 2.4 的 21 行、版號 13 行、`test_iter28:200`、`test_iter64:29`） | **A** 同意；**B** 不同意（需改範圍） | **A**：都是字面或雜湊跟著改，沒有改測試邏輯 |
| **D591** | 本輪範圍 | **A** 五項全做；**B** 只做不需匯出的 1～4 | **A**：合計約 31 行程式，在上限內 |

下一個可用編號：D592。

## 決定（2026-12-15，使用者）
- D584～D591 全部 A（含 D590：同意改舊測試 36 行；D591：五項全做，D571 需要匯出 1 次）。
