# 第 60 輪｜System Analyst：選股「上市（櫃）未滿 N 年」與上市櫃日期欄（F60-1）、自選卡重大訊息不斷行（F60-2，D290）設計

- 撰寫日期：2026-12-03（週四）凌晨，台北時間。
- 輸入：`60/01-analyst.md`（F60-1、F60-2、R167～R175、Q60-1～Q60-3；D334～D341 全 A）、`60/02-pm.md`（驗收 42 條、二之一逐字、二之七舊測試 8 行、PM 自行決定 10 點、沒有新 D）、分析師原型 scratchpad `an60/proto60.diff`。
- 產出：本檔與 `60/03-design.diff`（456 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- `docs/dblayout.md` 不改（沒有新表、沒有改表）。

### 守則與做法

- 原型在 scratchpad 副本 `r60sa/repo`（`rsync` 排除 `.env`、`.git`、`_backups`、`_archive`、`logs`；副本內 `git init` 當 baseline，`git diff` 產生本 diff）。第二份乾淨副本 `r60sa/clean` 實際 `git apply` 後與原型 `diff -r` **0 差異**（不含 `site/data`、`__pycache__`），並再跑一次全部測試。
- 以 `an60/proto60.diff` 為底稿套到副本，再逐字改成 PM 二之一（`screenRow` 那行註解、`SCR_COLS.ld` 註解、`lyr` 的 title 與註解），重算 `app.js` sha1 → `4869ad6b`，同步 `index.html` 與 `test_iter57:139`（原型的 `421d1308` 作廢）。
- **0 個外部請求**。資料庫只有唯讀：用正式專案 `twstock.db.connect()` 包一層「只允許 SELECT」的游標（非 SELECT 直接 `AssertionError`），呼叫副本原始碼的 `_load_profile`（`SELECT OBJECT_ID('company_profile')`＋`SELECT … FROM company_profile`，共 2 句）與 `profile_export`，得到和匯出相同的 `listed`。沒有寫 DB、沒有 `collect`／`export`／`setup-db`／`history`、沒有備份或還原、沒有讀 `.env`；查詢前 `pgrep -fl twstock` 只有 8000 的 `serve`。
- 正式專案只寫入本檔與 `03-design.diff`；沒有 git 寫入操作、沒有開伺服器或瀏覽器（本輪畫面檢查留給 QA；SA 以 node 執行副本 `app.js` 的函式驗證）。
- 核對腳本：scratchpad `r60sa/verify.py`（唯讀 SELECT＋`listed`）、`r60sa/verify2.py`（node 跑副本 `app.js` 的 `screenRow`、`SCR_COLS.ld`、條件 `tv`／`xd`／`xn`／`lyr` 對 12/02 實際 `latest.json`×`screen.json`）。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git apply --numstat`（＋／−） |
|---|---|---|---|
| F60-1 | `SCREEN_KEYS` 加 `"ld"`（`dvk` 之後、`dtr` 之前）；`screen[code]` 加 `ld` | `twstock/export.py` | ＋2／−0 |
| F60-1 | `screenRow` 算 `lda`、`ly`；`SCR_COLS.ld`；不上色清單加 `'ld'`；`SCREEN_CONDS` 加 `lyr` | `site/app.js` | （合計）＋5／−2 |
| F60-2（D290） | 自選事件卡重大訊息段 `class="small"` → `class="small nw"` | `site/app.js` | （同上） |
| 版本 | `app.js?v=a18b2718` → `app.js?v=4869ad6b` | `site/index.html` | ＋1／−1 |
| 文件 | README 測試指令一行＋第 60 輪段落一行；`docs/iterations/README.md` 第 60 輪一行（寫到設計為止） | `README.md`、`docs/iterations/README.md` | ＋2、＋1 |
| 測試 | 新 `tests/test_iter60.py`；舊測試 8 行（D341） | `tests/test_iter60.py`、`tests/test_iter56.py`、`tests/test_iter57.py` | ＋275、＋7／−7、＋1／−1 |

程式 **＋5 行、改 3 行**（`export.py` ＋2；`app.js` ＋3、改 2；`index.html` 改 1），與 PM 估計相同。`app.css`、`stock.js`、`help.js`、`tools.js`、`compare.js`、`collectors/`、`catchup.py`、`fetch.py`、`health.py`、`db.py`、`docs/dblayout.md` 0 行。

---

## 二、逐檔改動

### 2-1 `twstock/export.py`（＋2）

| 位置（改後行號） | 內容 |
|---|---|
| `:60` | `SCREEN_KEYS` 第 35 輪股利那行之後：`               "ld",  …  # 第 60 輪 F60-1：上市（櫃）日期`（逐字同 PM A-1）。`SCREEN_KEYS[-2:]` 仍是 `("roe", "dr")` |
| `:2279` | `screen[code]` 的 `**div_screen(...)` 之後、`"dtr": …` 之前：`"ld": str(listed[code]) if code in listed else None,                # 第 60 輪 F60-1`（逐字同 PM A-2） |

- `listed` 是 `:2066` 既有的 `profile_export(prof)` 第二個回傳值（`date`）；`str()` → `YYYY-MM-DD`，沒有 → `None`。
- 沒有新 SQL（`export.py` 的 `SELECT` 字樣仍是 59 個）；`profile_export`、`co_note`、`_load_profile`、`div_screen` 原始碼 sha1 與改前相同（`test_iter60` 鎖住）。
- `screen.json` 欄式輸出（`screen_export` 以 `SCREEN_KEYS` 逐鍵取列），不需另改輸出函式。

### 2-2 `site/app.js`（＋3、改 2；2,114 → 2,117 行）

| 位置（改後行號） | 內容 |
|---|---|
| `:1213`（新增） | `screenRow` 的 `nxa` 那行之後、`mna` 那行之前：`if (x.ld && S) { x.lda = …; x.ly = …; }   // 第 60 輪 F60-1（R167）：上市天數、滿幾年（相對選股資料日，算法同 stock.js 的 coYears）`（逐字同 PM B-1） |
| `:1281`（新增） | `SCR_COLS` 的 `mn:` 之後、`mc:` 之前：`ld: ['上市櫃日期', x => x.lda, …, 1],   // 第 60 輪 F60-1：排序 = 上市天數，少的在前`（逐字同 PM B-2） |
| `:1306`（改） | 不上色清單 `'sr', 'mu', 'pe',` → `'sr', 'mu', 'ld', 'pe',`（同 PM B-3，其他字元不動） |
| `:1385`（新增） | `SCREEN_CONDS` 的 `mnd` 之後、`pb` 之前：`{ id: 'lyr', g: '基本面', label: '上市（櫃）未滿 {v} 年', opts: [1, 2, 3, 5], def: 1, f: (x, v) => isNum(x.ly) && x.ly < v, cols: ['ld'], title: '官方上市、上櫃日期（目前所在市場）；轉換市場（例如櫃轉市）以轉換後的日期起算；滿幾年以選股資料日計算，算法同個股頁公司資料卡' },   // 第 60 輪 F60-1（R167～R169）`（逐字同 PM B-4） |
| `:1739`（改） | 自選事件卡 `<span class="small">重大訊息 ${s.mnr[1]} 則（最近 ${md(s.mnr[0])}）</span>` → `<span class="small nw">…`（只多 ` nw` 3 個字元；同 PM C） |

- 新 JS 不含 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`；`?.` 未新增使用。node v14.17.1 實跑通過。
- `SCREEN_GROUPS`、`SCREEN_PRESETS`、`SCREEN_DEFAULT`、`scrParse`、`scrQuery` 原始碼 sha1 與改前相同。

### 2-3 `site/index.html`（改 1）

- `app.js?v=a18b2718` → **`app.js?v=4869ad6b`**（副本與乾淨副本的 `app.js` sha1 前 8 碼都是 `4869ad6b`）。
- 其他 5 個 `?v=` 不變：`app.css?v=d1508f41`、`stock.js?v=22e72f70`、`tools.js?v=0a050889`、`help.js?v=2828a8d1`、`compare.js?v=f7e0bca5`；`https://` 2 個。

### 2-4 文件

- `README.md`：`python3 tests/test_iter59.py` 之後一行、第 59 輪段落之後一行，逐字同 PM 二之一 E。
- `docs/iterations/README.md`：第 59 輪之後新增第 60 輪一行，寫到設計為止（分析師、PM、設計）；PG、QA 各自接著補。

---

## 三、測試 `tests/test_iter60.py`（275 行，6 個 test、反證 29 項）

| test | 驗收 | 內容 |
|---|---|---|
| `test_export` | 1、2 | `SCREEN_KEYS` 以 `ast.literal_eval` 從原始碼取出：`ld` 只出現一次、在 `dvk` 之後 `dtr` 之前、`[-2:] == ("roe","dr")`、與模組一致；A-1、A-2 兩行逐字與位置；把 `ld` 那行的運算式抽出來執行（`date` → `"1994-09-05"` 字串、不在 `listed` → `None`）；`profile_export`、`co_note`、`_load_profile`、`div_screen` 雜湊不變；`SELECT` 個數 59 |
| `test_screen` | 7～16 | node 執行副本 `screenRow`＋`stock.js` 的 `coYears`：10 個上市日期 × 6 個基準日（含 2024-02-29 上市、2025-02-28／2026-02-28／2028-02-29／2028-03-01／2027-02-28）`ly` 與 `coYears(ld, S.d)` **60 組完全相同**；12/02 基準：`ly` = 1、1、0、0、32，`lda` = 729、365、364、1、11776；2/29 上市：0、1、4、4；上市日晚於資料日 → `ly = -1`、`lda = -1`（二之六）；沒有 `ld`、`ld` null、`S.rows` 中 `ld` null、`S` 為 null → 沒有 `lda`／`ly` 鍵且不拋錯；`ld` 從 `S.rows` 來也算；`delete App.latest` 後照算。`SCR_COLS.ld`：欄名、方向 1、4 個元素、`2026/12/01<span class="sub2">未滿 1 年</span>`／`2024/12/03…滿 1 年`／`1994/09/05…滿 32 年`／`2025/12/03…未滿 1 年`、沒有 `ld` 時取值 `undefined`（→ `--`、排最後）。不上色清單整串逐字＋`test_iter56.check_color`。條件：逐字、`dvr` < `nxd` < `mnd` < `lyr` < `pb`、`mnd` 行原文不變且緊接 `lyr`；**執行原始碼中的 `lyr` 行**：`ly` = 0／1／4／−1／null／不存在／`'0'` × `v` = 1／2／3／5 的真值表、`scrParse('lyr=2')` = `{lyr: 2}`、`scrQuery({lyr: 1})` = `lyr=1`、`def` 1、`g` 基本面、`opts`、`cols`、`label`；`SCREEN_PRESETS`／`GROUPS`／`DEFAULT`、`scrParse`、`scrQuery` 雜湊不變 |
| `test_watch` | 21、22 | 重大訊息段那一行唯一、含 `test_iter56.MNR`、` nw">` 只一次、把 ` nw` 拿掉後 sha1 = 改前那行（`cf1791b19bdb`）；直接執行 `test_iter56.check_watch`（`renderWatch` 實際輸出、沒有 `mnr` 的列與改前逐字相同） |
| `test_data` | 3、5 | `site/data/screen.json` 有 `ld` 時：長度 = `codes`、每格 `YYYY-MM-DD` 或 null、與 `stocks/{代號}.json` 的 `co.l` 逐檔相同；PG `export` 前沒有 `ld` → 印「略過」 |
| `test_files_words_docs` | 24、26～28 | `app.js?v=` = sha1、其他 5 檔 `?v=` 逐字且等於檔案 sha1、`https://` 2 個；新文字（`export.py`、`app.js` 含「第 60 輪」的行＋README 兩行，共 7 行）對守則禁用詞 ∪「熱」「冷」「過熱」∪ `test_iter55.ADVICE` ∪「新股行情」「蜜月」「題材」「潛力」0 命中、無 node 14 不支援語法；README 兩行逐字與位置、`docs/iterations/README.md` 第 60 輪開頭 |
| `test_contrast` | 29 | 反證 29 項全擋（下表） |

### 3-1 反證（29 項，全部由 `test_iter60` 擋下）

PM 二之十二要求的 15 項都在內（標 ★）；行為類反證用「只執行、不比逐字」的檢查（`text=False`），確認是算法本身被擋下而不是只因字串不同。

| # | 反證 | 擋下的檢查 |
|---|---|---|
| 1 ★ | `ld` 不在 `SCREEN_KEYS` | `check_keys` |
| 2 ★ | `"ld"` 放到 `"roe", "dr"` 之後 | `check_keys` |
| 3 ★ | 拿掉 `str()` | `check_row_py`（執行運算式，型別不是 str） |
| 4 | 沒有 `ld` 時輸出空字串 | `check_row_py` |
| 5 | 改了 `profile_export` | `check_row_py`（雜湊） |
| 6 ★ | `ly` 月日比較 `<` 改 `<=`（週年當天算錯） | `check_row`（執行，與 `coYears` 不同） |
| 7 ★ | `ly` 只做年相減 | `check_row`（執行） |
| 8 ★ | `lda` 正負號相反 | `check_row`（執行） |
| 9 ★ | `screenRow` 在 `S` 為 null 時拋錯（`if (x.ld)`） | `check_row`（執行 → ERR） |
| 10 | `lda` 用 `Math.floor(… − 1)` | `check_row`（執行） |
| 11 | `screenRow` 那行註解改字 | `check_row`（逐字） |
| 12 | `screenRow` 那行移到 `mna` 之後 | `check_row`（位置） |
| 13 ★ | 第二行 `>= 1` 改 `> 1` | `check_col`（執行） |
| 14 ★ | 排序方向改 −1 | `check_col`（執行） |
| 15 | 欄名改「上市日期」 | `check_col`（執行） |
| 16 | `ld` 欄放到 `mc` 之後 | `check_col`（位置） |
| 17 ★ | `'ld'` 不在不上色清單 | `check_color` |
| 18 | `lyr` 的 title 改字 | `check_cond_text` |
| 19 ★ | `f` 的 `<` 改 `<=` | `check_cond`（執行） |
| 20 ★ | `f` 拿掉 `isNum`（`ly: null` 被當 0 而符合） | `check_cond`（執行） |
| 21 ★ | `lyr` 放到 `pb` 之後 | `check_cond_text` |
| 22 | 沒有 `lyr` 條件 | `check_cond_text` |
| 23 | 預設改成 2 年 | `check_cond`（執行） |
| 24 | 改了 `SCREEN_DEFAULT`（加 `lyr: 1`） | `check_cond_text`（雜湊） |
| 25 ★ | D290 的 `nw` 拿掉 | `check_watch` |
| 26 | `?v=` 沒更新 | `check_files` |
| 27 ★ | 用詞（清單中的任一詞） | `check_words` |
| 28 ★ | 用詞（R172「題材」） | `check_words` |
| 29 | node 14 不支援 `replaceAll` | `check_words` |

---

## 四、舊測試（正好 8 行，D341 = A 已同意，在 diff 中）

| 檔案:行 | 改前 → 改後 | 屬於 | 只改字串／雜湊 |
|---|---|---|---|
| `tests/test_iter57.py:139` | `("app.js", "a18b2718")` → `("app.js", "4869ad6b")` | F60-1 | 是（雜湊） |
| `tests/test_iter56.py:95` | `BEFORE` 第 3 組：`<span class=\"small\">重大訊息` → `<span class=\"small nw\">重大訊息` | D290 | 是 |
| `tests/test_iter56.py:142` | 2330 列結尾 `class="small">` → `class="small nw">` | D290 | 是 |
| `tests/test_iter56.py:143` | 1437 列結尾 同上 | D290 | 是 |
| `tests/test_iter56.py:144` | 2881 列片段 同上 | D290 | 是 |
| `tests/test_iter56.py:231` | 不上色清單 `'sr', 'mu', 'pe',` → `'sr', 'mu', 'ld', 'pe',` | F60-1 | 是 |
| `tests/test_iter56.py:294` | `MNR` 常數 `class=\"small\">` → `class=\"small nw\">` | D290 | 是 |
| `tests/test_iter56.py:311` | 反證「有 hl 時沒加全形空白」取代前後兩處 `class=\"small\">重大訊息` → `class=\"small nw\">重大訊息` | D290 | 是 |

- 行號與 PM 二之七完全相同；每行只改 class 字串或雜湊，檢查邏輯 0 變更。
- 其他舊測試 0 行。PM 列為「不用改」的 `test_iter08`（`screen.json` 鍵集合）、`test_iter35`、`test_iter49`、`test_iter50～53`、`test_iter55`、`test_iter56:261、321、322`、`test_iter59` 都實跑通過；`test_iter08` 在模擬 `export` 後（副本 `screen.json` 插入 `ld`）也通過。

### 4-1 實跑結果

| 情況 | 結果 |
|---|---|
| 改前副本 `test_iter01`～`test_iter59` | 59 檔 0 FAIL |
| 套原型（改成 PM 定稿字）＋ 8 行舊測試，`test_iter01`～`test_iter59` | 59 檔 0 FAIL |
| 再加 `test_iter60`、README、`docs/iterations/README.md`：`test_iter01`～`test_iter60` | **60 檔 0 FAIL**（`test_iter60` 的 `test_data` 印「略過」） |
| 模擬 PG `export` 後（只改副本 `site/data/screen.json`，在 `dvk` 之後插入唯讀算出的 `ld`；跑完已還原） | 60 檔 0 FAIL；`test_data`：「ld 1990 格、null 0；和個股 co.l 相同」 |
| 第二份乾淨副本 `git apply 03-design.diff` | 與原型 `diff -r` 0 差異；60 檔 0 FAIL |
| `git apply --check docs/iterations/60/03-design.diff`（正式專案根目錄） | 通過 |

---

## 五、驗收核對（42 條）

12/02 資料（`screen.json` `d` = 2026-12-02、`latest.json` `date` = 2026-12-02、1,990 檔），`ld` 以唯讀 SELECT＋副本 `profile_export` 算出，前端數字以 node 執行副本 `app.js` 的 `screenRow` 與條件 `f` 得出（不是另寫的 Python 算法）。

| 驗收 | 結果 |
|---|---|
| 1、2 | ✅ `test_export`；`SELECT` 個數不變 |
| 3 | ✅（SA 預算）`company_profile` 1,998 列、`listed` 1,998 列有值；`ld` 1,990 格、null **0**、格式全為 `YYYY-MM-DD`。PG `export` 後由 `test_data` 與 QA 再核 |
| 4 | ✅ 2330 `1994-09-05`、7889 `2026-12-01`、8908 `2026-10-16`、5236 `2026-07-16`、6423 `2026-01-22`、6924 `2024-12-03`、1101 `1962-02-09` |
| 5 | ✅ 1,990／1,990 與 `stocks/{代號}.json` 的 `co.l` 相同 |
| 6 | ✅ 以 `_write` 的序列化方式（`separators=(",", ":")`、`ensure_ascii=False`）在 `dvk` 後插入 `ld` 重算：516,654 → **542,531 位元組（＋25,877）**，與 PM 相同；`latest.json`、個股 JSON 程式 0 變更 |
| 7、8、9、10 | ✅ `test_screen`（60 組與 `coYears` 相同） |
| 11～16 | ✅ `test_screen` |
| 17 | ✅ 未滿 1／2／3／5 年 = **76／151／217／305**；未滿 1 年上市 32、上櫃 44 |
| 18 | ✅ ＋成交額 ≥ 0.5 億：**14／31／41／68**；＋`xd`、`xn`：73／146／212／297；三者同時：13／30／40／67（與 PM 相同） |
| 19 | ✅ 6924：`ly` 1、`lda` 729、`2024/12/03<span class="sub2">滿 1 年</span>`、未滿 1 年 ✗、未滿 2 年 ✓；8908（`lda` 47）、5236（139）、6423（314）都在未滿 1 年 |
| 20 | ✅ 未滿 1 年依 `ld` 遞增：7889（1 天）、7869（6 天）、7848（16 天）；全體遞減第一檔 1101 `1962/02/09`（滿 64 年） |
| 21～23 | ✅ `test_watch`；`app.css` 0 行 |
| 24～29 | ✅ `test_files_words_docs`、`git apply --numstat`（第一節）、本檔第三節 |
| 30 | ✅ 舊測試 diff 正好 8 行（第四節）、60 檔 0 FAIL |
| 31 | ✅（SA 部分）0 請求、0 寫 DB；PG 部分見第七節 |
| 32～41 | ⏳ QA 瀏覽器（8001、`?r=60`）；預期數字同 17～20 |
| 42 | ⏳ 上線後第一次每晚排程 |

其他：`lda < 0`（上市日期晚於資料日）0 檔、沒有 `ly` 0 檔。

---

## 六、和 PM 的差異

| 項目 | PM | 本設計 | 說明 |
|---|---|---|---|
| `app.js?v=` | 以 SA 最終檔為準（原型 `421d1308`） | **`4869ad6b`** | 改成 PM 定稿的註解與 title 後重算 |
| 新測試行數 | 約 180～230 | **275** | 反證 29 項（PM 要求 15 項＋14 項逐字／位置／雜湊）、10×6 的 `coYears` 交叉比對、條件真值表；仍在單輪測試上限（約 580）內 |
| 驗收 29 涵蓋 | 1、2、7～16、21、22、24、26、27 | 另加 3、5（`test_data`，`export` 後才執行）、28（README 逐字） | 只多不少 |
| `docs/iterations/README.md` | PG 先寫到 PG 為止 | diff 內已寫到「設計」為止 | 照 SA 任務指示；PG 在同一行接著補 PG 部分、QA 補 QA 部分 |

程式與畫面文字 0 差異（二之一 5 段逐字相同，`test_iter60` 鎖住）。

---

## 七、PG 步驟

時段：**12/03（四）17:00 前做完步驟 1～5**（全程避開 17:20～18:00、22:20～23:00）；17:00 前來不及就**整個延到 12/03 23:00 之後**（D341）。本輪不改資料表，**不需要 `backup`**。

1. `pgrep -fl twstock`：只有 8000 的 `twstock serve` 才繼續；有其他 twstock 程序就等它結束。確認目前時間不在 17:20～18:00、22:20～23:00。
2. 專案根目錄：`git apply --check docs/iterations/60/03-design.diff` → `git apply docs/iterations/60/03-design.diff`（只套用到工作目錄，不 commit）。
3. 核對：`git diff --numstat` 應與第一節相同（`README.md` 2/0、`docs/iterations/README.md` 1/0、`site/app.js` 5/2、`site/index.html` 1/1、`tests/test_iter56.py` 7/7、`tests/test_iter57.py` 1/1、`twstock/export.py` 2/0，新檔 `tests/test_iter60.py` 275 行）；`app.js` sha1 前 8 碼 = `4869ad6b`。
4. `for f in tests/test_iter*.py; do python3 "$f" >/dev/null 2>&1 || echo FAIL $f; done` → 60 檔 0 FAIL（`test_iter60` 的 `test_data` 此時印「略過」）。
5. 再確認一次步驟 1 → `python3 -u -m twstock export`（只讀 DB、寫 `site/data/`），記下耗時與 `screen.json` 大小（預期約 542,531 位元組，±1 KB；12/03 23:00 之後才執行時資料日會是 12/03，大小與檔數會略變）。
6. `python3 tests/test_iter60.py` 應印「screen.json …：ld N 格、null 0；和個股 co.l 相同」；再跑一次全部 60 檔 0 FAIL。
7. 冒煙（8001，結束關閉並確認 `lsof -iTCP:8001 -sTCP:LISTEN` 無輸出）：`#/rank/screen?lyr=1&r=60` 有「上市櫃日期」欄、7889 列 `2026/12/01`／`未滿 1 年`。
8. `docs/iterations/README.md` 第 60 輪那一行接著補 PG 部分；寫 `04-dev.md`。

- 若 `export` 在 12/03 23:00 之後：`S.d` = 2026-12-03，6924 變「滿 2 年」（未滿 2 年 −1）、12/03 新掛牌股票若有 `listed` 會加入未滿 1 年；QA 依 PM 二之五開頭重算。

---

## 八、風險

| 項目 | 處理 |
|---|---|
| 套用後沒有重跑 `export` | 選股「未滿 N 年」0 檔、欄位全 `--`；PG 步驟 5 必做；每晚排程也會帶出 `ld` |
| 瀏覽器快取舊 `app.js` | `?v=4869ad6b` 已更新 |
| 上市新股第 1 晚 `ld` 為 null（Q60-3） | 不符合、`--`、排最後；第 2 晚起正常 |
| 和 12/03 晚排程、D275 的相依 | 本輪只讀資料、0 請求；PG `export` 避開排程時段 |

---

## 需要使用者決定的事項

- **新 D：無**。原型照 PM 定稿後，舊測試正好 8 行且每行只改 class 字串或雜湊，沒有規格以外的變動。
- 下一個可用 D 編號：**D342**。
