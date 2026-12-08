# 第 70 輪｜System Analyst：名詞小辭典補 4 條、更多位置加「名詞說明 →」（F70-1～F70-4；Q68-3，併 Q68-1、Q68-2 一部分）設計

- 撰寫日期：2026-12-08（二）夜～12-09，台北時間；HEAD = 1b7bc72，工作目錄只有 `docs/iterations/70/` 未追蹤。
- 輸入：`70/01-analyst.md`（F70-1～F70-4、R275～R286、Q70-1～Q70-4；使用者決定 **D454 = B**，D449～D453、D455～D458 全 A）、`70/02-pm.md`（驗收 52 條、二之一逐字、二之六舊測試 27 行、R287～R289、沒有新 D）、原型 scratchpad `an70/protoA.diff`（D454 = A 版本）、PM 副本 scratchpad `pm70/w`。格式參考 `68/03-design.md`。
- 產出：本檔與 `70/03-design.diff`（812 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **只改前端，不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`stock.js`、`app.css`、`tools.js`、`compare.js`、`site/data/` 0 行。12/10 營收、12/11 匯出大小與耗時的確認不受影響（R286）。

### 守則與做法

- 副本在 scratchpad `sa70/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`，副本含 `70/01`、`70/02`）：
  - `sa70/base/`：改動前 `test_iter01`～`test_iter69` 69 檔 **0 FAIL**。
  - `sa70/w/`：副本內 `git init` 當 baseline；套 `protoA.diff` → 依 D454 = B 拿掉 `['市值', 'mc']` → `test_iter45:30` 行尾補註解 → 同步雜湊 → 加 README 2 行、`docs/iterations/README.md` 1 行、新 `tests/test_iter70.py`；新檔 `git add -N` 後 `git diff` 產生本 diff（不含 `docs/iterations/70/`，PM 檔已在專案裡）。
  - `sa70/c/`：第二份乾淨副本 `git apply --check` → `git apply` → 與 `sa70/w` `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → 70 檔 **0 FAIL**。
- 副本測試都設 `DB_SERVER=127.0.0.1,9`，不連資料庫。
- 正式專案：只跑 `git apply --check docs/iterations/70/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**（`twstock` 層）、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa70/w/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節；頁面既有的 2 個 CDN 圖表程式庫照常載入）；看完 `pkill`、`lsof -iTCP:8002 -sTCP:LISTEN` 無輸出；8002 來源 `localStorage.clear()`（結果 `[]`）、視窗重設 desktop＋light、分頁關閉；8000、8001 沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F70-1 | 4 個詞條（`tv`、`mc`、`ld`、`oi`）、`ixr` 補一句 | `site/help.js` | 5／1 |
| F70-1、F70-2 | 對照補 3 行（B-1～B-3，D454 = B 版）、`HELP_S`／`HELP_I`／`HELP_P`＋`helpMore`、`init` 第二個觀察者 | `site/app.js` | 22／0 |
| — | `app.js?v=b66bd5bc` → **`dc0333a9`**、`help.js?v=2828a8d1` → **`6e078421`** | `site/index.html` | 2／2 |
| F70-3 | 新 `tests/test_iter70.py` | `tests/` | ＋351 |
| F70-4 | 待辦清理（`02-pm.md` 第三節，本檔不另改） | — | 0 |
| 其他 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 70 輪 1 行（寫到設計為止） | 文件 | 2／0；1／0 |
| 其他 | 舊測試 27 行（D457，逐行同 PM 二之六） | `tests/` 18 檔 | 27／27 |

程式新增 26 行、改 3 行（`help.js` 1、`index.html` 2），低於上限 770；新測試 351 行（PM 估 200～280，上限 580，第九節第 1 點）＋舊測試 27 行。

---

## 二、逐檔改動

### 2-1 `site/help.js`（＋5／−1）

和 `protoA.diff` 的 `help.js` hunk 逐字相同（PM 二之一 A、A-2）；sha1 前 8 碼 **`6e078421`**（= 原型、= PM 副本）。

| 位置 | 內容 |
|---|---|
| `px` 組 `to` 之後 | `tv`（含連結「看成交額排行」`#/rank/tv`）、`mc` |
| `fund` 組 `eps` 之後 | `ld` |
| `fut` 組 `near` 之後（組尾） | `oi`（含連結「看今日期貨」`#/today/fut`） |
| `etf` 組 `ixr` | 在「近期表現、」之後插「ETF 列表與自選的「表現」、」（15 字），其他字不變 |

- 套用後 8 組、53 個名詞、32 個連結；`HELP` 陣列之前與之後 0 變更（`test_iter57.KEEP` 不用改）。

### 2-2 `site/app.js`（＋22／−0）

以 `protoA.diff` 為底，**只依 D454 = B 改 1 處**：B-3 那行 `HELP_L.push(['市值', 'mc'], ['外資持股比率', 'fh'])` → `HELP_L.push(['外資持股比率', 'fh'])`（行數、註解不變）。其餘和原型逐字相同；整檔 sha1 前 8 碼 **`dc0333a9`**（原型 `d06da33b`；= PM 副本）。

| 位置（套用後行號） | 內容 |
|---|---|
| `:1040`（`const RANK_HELP` 之後） | B-1：`Object.assign(RANK_HELP, { tv: 'tv' });` ＋註解 |
| `:1407`（`const SCR_HELP` 之後） | B-2：`Object.assign(SCR_HELP, { tv: 'tv', a20: 'tv', mc: 'mc', p: 'lm', lyr: 'ld' });` ＋註解 |
| `:2121`（`const HELP_L` 之後） | B-3：`Object.assign(HELP_H2, { 期貨法人未平倉: 'oi', 公司資料: 'ld', 錢流去哪: 'grp' }); HELP_L.push(['外資持股比率', 'fh']);` ＋註解 |
| `:2135～2152`（`helpLinks` 之後、`// ─── 啟動` 之前） | 註解 2 行、`HELP_S`（2 鍵）、`HELP_I`（2 組）、`HELP_P`（4 組）、`function helpMore()`（12 行）、空行 |
| `:2171`（`init`，第 68 輪觀察者之後） | `  new MutationObserver(helpMore).observe($('#view'), { childList: true, subtree: true });    // 第 70 輪 F70-2` |

- 第 68 輪的 `const RANK_HELP`、`SCR_HELP`、`HELP_H2`、`HELP_L`、`helpA`、`function helpLinks`、第 68 輪觀察者那一行 0 變更（`-` 0，R276）。
- `helpMore` 流程（PM 二之一 C）：網址以 `#/help` 開頭 → 直接返回（不標記）；否則取 `#view` 內 `summary.sec-h > h2`、`div.sec-h > h2`、`div.muted.small`（都限 `:not([data-hm])`），每個先標 `data-hm="1"`；`summary` 裡的 `h2` 全文查 `HELP_S`、`div.sec-h` 的 `h2` 以「包含」查 `HELP_I`、說明行以「開頭」查 `HELP_P`。對到時：說明行在行尾加 `　`＋連結；`h2` 在父層有直屬 `.sp` 時插在 `.sp` 前，沒有時插在父層最後。不看第 68 輪的 `data-hl`。
- 插入連結會再觸發一次觀察者，此時元素都有 `data-hm`，不會再插、不會循環；換頁時 `#view` 整個重設，舊連結隨舊內容消失。
- 對照值都是 `help.js` 名詞代號：`RANK_HELP` 32 鍵（= `RANKS` 全部）、`SCR_HELP` 61 鍵（`SCREEN_CONDS` 65 個中沒有的是 `mk`、`xn`、`xc`、`xm`）、`HELP_H2` 23 鍵、`HELP_L` 6 組（沒有 `市值`）。
- node 14：新片段沒有 `.at(`、`replaceAll`、`||=`、`&&=`、`??=`；`?.` 可用；`node --check site/app.js`、`node --check site/help.js` 通過。

### 2-3 `site/index.html`

- `:13` `app.js?v=b66bd5bc` → `dc0333a9`；`:16` `help.js?v=2828a8d1` → `6e078421`；其他 4 個（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`compare.js` 4e7e7d19）不變；`?v=` 共 6 個。

### 2-4 文件

- `README.md`：測試指令接在 `test_iter69` 那行之後（`#` 在第 50 欄，同上一行）、說明接在 `- 第 69 輪 check 小補充：` 那行之後，兩行照 PM 二之一 E 逐字；第 57、68 輪那兩行不改。
- `docs/iterations/README.md`：第 69 輪那行之後加一行，開頭逐字 `- 第 70 輪（2026-12-08 使用者選 Q68-3 名詞小辭典補詞條與更多名詞說明連結，五角色）。`，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 27 行，D457 = A 已同意，在 diff 中）

行號與改前／改後逐行同 PM 二之六（實際 `git diff -U0` 的 hunk 起點：`test_iter45` 30、49、57、122；`test_iter47` 345；`test_iter48` 301、359；`test_iter49` 261；`test_iter50` 376；`test_iter51` 501；`test_iter52` 509；`test_iter53` 531；`test_iter54` 408；`test_iter56` 262；`test_iter57` 53、59、128、139；`test_iter60` 190；`test_iter61` 279；`test_iter63` 239～240；`test_iter64` 173；`test_iter65` 248；`test_iter66` 21；`test_iter67` 21；`test_iter68` 22）。

| 組 | 行數 | 內容 |
|---|---|---|
| 6-1 只換雜湊 | 19 | `{A}` = `dc0333a9`（`test_iter57:139`、`test_iter61:279`、`test_iter63:239`、`test_iter65:248`）；`{H}` = `6e078421`（其餘 15 行與 `test_iter61:279`、`test_iter65:248` 同一行的 `help.js`） |
| 6-2 名詞數與逐字來源 | 8 | `test_iter45:30`（`_want` 錨點加 `to\|eps\|near`、來源加 `(70, "tv\|mc\|ld\|oi\|ixr")`、插入表加 3 組，行尾註解接 `；第 70 輪 D457：4 個名詞與 ixr 補句（70/02-pm.md 二之一）`）；`test_iter45:49、57、122`、`test_iter47:345`、`test_iter57:59、128`（49 → 53、30 → 32）；`test_iter57:53`（`for k in NEW if k != "ixr"`） |

- `git diff -U0 -- tests/`（新檔除外）：`-` 27、`+` 27，26 個 hunk（`-U0`）、18 個檔。
- `test_iter45:30` 和 `protoA.diff` 只差行尾註解（PM 二之六第 20 列）；其他 26 行除雜湊值外和原型逐字相同（D454 = B 只影響 `{A}` 的值）。
- 不用改（實跑通過）：`test_iter57` 的 `KEEP`、位置鎖；`test_iter68` 的 `check_src`、`check_old`（雜湊不是 `b66bd5bc` 時不走嚴格比對）、`check_map`、`check_dom`、`check_rank`、`check_scr`；`test_iter23`；所有 `stock.js?v=` 鎖；`test_iter69`。**沒有二之六以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter70.py`（351 行，4 個 test、反證 36 項）

- 不連網、不連資料庫（node、讀檔）。沿用 `test_iter68` 的 `_grab`、`_node`、`_mut`、`SHA`、`NODE14`、`LINK`、`DOM`（簡易 DOM 替身）、`_terms`、`_tv`、`DIV`、`BL`、期望對照 `H2`／`HL`／`RK`／`SC`；`test_iter45._data`；詞表 `WORDS` = `test_iter68.WORDS`（`test_iter61.WORDS` ∪ 守則禁用詞）∪ `test_iter57.WORDS` ∪ `test_iter45.ADVICE`。
- **名詞逐字來源**：直接讀 `70/02-pm.md` 二之一 A 的 5 列（同 `test_iter57` 的表格解析），README 說明行也從 PM 二之一 E 第 2 點取字。
- **改前原始碼**：`old_help` 拿掉 4 個新列、`ixr` 去掉 15 字；`old_app` 拿掉 B-1～B-3、`helpMore` 區塊（以註解開頭定位到 `\n}\n\n`）、`init` 那一行（各 1 次）。現行檔 = 本輪雜湊時要求重建結果 = `2828a8d1`／`b66bd5bc`，`difflib -U0` 為 `+5／−1`、`+22／−0`；之後輪次改到其他地方時自動不比（同 `test_iter68`）。
- **完整對照**：node 執行「第 68 輪 `const` ＋本輪 `Object.assign`／`push` 那幾行」取值（R281）。
- **`helpMore`**：`HELP_H2`、`HELP_L`、`helpA`、`helpLinks`、`HELP_S`、`HELP_I`、`HELP_P`、`helpMore` 從原始碼取出原樣執行，`run2` 可指定 `helpLinks`（L）與 `helpMore`（M）的執行順序；輸出序列化成 HTML 字串和期望值逐字比對。

| test | 檢查 | 驗收 |
|---|---|---|
| `test_help_map_dom` | `check_help`：8 組、53 名詞、32 連結、代號不重複、新連結 `#/rank/tv`、`#/today/fut`；5 列和 PM 二之一逐字；位置（`to`、`tv`、`mc` 相鄰、`lm` 組尾；`eps`、`ld` 相鄰、組尾 `rev`、`roe`、`mn`；`fut` = `basis`、`near`、`oi`；`etf` 5 個、`ixr` 沒有連結）；其他 48 個和改前相同、`ixr` 只差 15 字；新詞條不含法規數字；嚴格時改前雜湊與 `+5／−1` | 1～5、7 |
| | `check_bind`：A-3 的 7 組綁定（11 對字串）在 `help.js` 與 `export.py`／`forecast.py`／`app.js`／`stock.js` 同時存在 | 6 |
| | `check_src`：B-1～B-3、`init` 那一行各 1 次（`init` 裡）；`第 70 輪` 5 次；`function helpMore`、`const HELP_S/I/P` 各 1 次；新增行沒有 node 14 不支援語法；沒有 `['市值', 'mc']`；嚴格時改前雜湊 `b66bd5bc` 與 `+22／−0`（第 68 輪的字不變） | 8、9、29、33 |
| | `check_map`：7 個對照整體 = 期望；`RANK_HELP` 鍵 = `RANKS`（32）；`SCR_HELP` 61 鍵、缺的恰好 4 個；`HELP_H2` 23 鍵；全部值是名詞代號不是組代號；`HELP_H2` 鍵（`台指期近月` 除外）在原始碼出現；`HELP_S` 鍵以 `<summary class="sec-h"><h2>鍵</h2>` 出現；`HELP_I` 字串在某個 `<h2>` 裡；`['外資持股比率', ` 在 `stock.js`；`HELP_P` 4 個 `>開頭` 次數 = 1、2、1、1 | 10～13 |
| | `check_overlap`（R287）：`HELP_H2` 沒有鍵包含 `HELP_I` 字串；`<h2>處置／注意股</h2>` 只在 `summary` 裡；`<h2>重大訊息</h2>` 共 2 處，`summary`、`div.sec-h` 各 1 | 14 |
| | `check_dom` 9 個情境：①總覽 `summary`：`處置／注意股` 有 `.sp` → 插在 `.sp` 前；`處置／注意股（測試）` 不插；`重大訊息` 沒有 `.sp` → `summary` 最後；當沖行在「當沖比率排行 →」之後 `　`＋`dtr` ②`12/08 主動 ETF 一起買了什麼` → 最後、`主動 ETF 彙總（統一、群益）` → `.sp` 前 ③說明行：`加權指數同期：` → `tr`、`加權報酬指數（含息）同期：` → `ixr`、`含息報酬為 …`（`.tbl-cap`）只插 `tr` 1 個、`；加權指數同期：` 不插 ④先 L 後 M：已有 `data-hl` 的標題仍補 ⑤⑥ L→M、M→L：`資金象限`、`主動 ETF 彙總（…）` 各 1 個連結 ⑦執行兩次 = 一次 ⑧`#/help/alert`：0 連結、0 `data-hm` ⑨不在對照（`ETF`、`依 12/08 收盤後…`）：0 連結、有 `data-hm` | 15～23 |
| | `check_rank`：`by = 'tv'` 時「第 68 輪 `const` 單獨」的輸出以 `</select>` 結尾，加上 B-1 後 = 前者 ＋ `tv` 連結 | 24 |
| | `check_scr`：`tv、a20、mc、p、lyr` 逐字同驗收 25；只有 `tv` → 1 個連結；只有 `mk、xn、xc、xm` → 空字串 | 25、26 |
| `test_files_words_docs` | `check_files`：6 個 `?v=` = 檔案 sha1（`app.js`、`help.js` 動態算，其他 4 個固定且檔案雜湊不變），沒有舊的 `b66bd5bc`、`2828a8d1` | 27 |
| | `check_words`：`app.js` 含 `第 70 輪` 的行與 `HELP_S/I/P` 三行、`help.js` 5 列、README 兩行、`docs/iterations/README.md` 第 70 輪行，對詞表 0 命中 | 34 |
| | `check_docs`：README 兩行緊接第 69 輪那兩行、各 1 次；第 57、68 輪說明行雜湊不變（`e0de9595`、`8d107a9b`）；第 70 輪行緊接第 69 輪行、只有 1 行 | 32 |
| `test_data` | 讀 `site/data/latest.json` 印 `date`、`futures_oi`、`ixr.d` 是否同資料日、`alerts`、`mn` 筆數（不存在印「略過」） | 36 |
| `test_contrast` | 反證 36 項（下表） | 35 |

實際資料輸出（12/08 匯出）：`latest.date = 2026-12-08；futures_oi 有（期貨法人未平倉卡）；ixr.d = 2026-12-08（同資料日，報酬指數行會出現）；alerts 32 筆；mn 142 筆`。

### 4-1 反證（36 項，PM 二之十全部在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | 新詞條改一字（`mc` 的 `×` 改 `x`） | `check_help` |
| 2 | `oi` 定義 `÷ 4` 改 `÷ 5`（程式不變） | `check_bind` |
| 3 | `export.py` 的 `/ 20` 改 `/ 19`（定義不變） | `check_bind` |
| 4 | `ld` 移到 `fund` 組尾 | `check_help` |
| 5 | `tv` 移到 `lm` 之後 | `check_help` |
| 6 | `ixr` 句子改回改前 | `check_help` |
| 7 | 刪 `tv` 的連結 | `check_help` |
| 8 | 其他名詞改一字（`to`） | `check_help`（嚴格） |
| 9 | `RANK_HELP` 漏 `tv` | `check_map` |
| 10 | `SCR_HELP` 漏 `lyr` | `check_map` |
| 11 | `SCR_HELP` 的 `p` 改組代號 `px` | `check_map` |
| 12 | `HELP_L` 加回 `['市值', 'mc']`（D454 = B） | `check_src` |
| 13 | `HELP_H2` 新鍵打錯（`公司資料` → `公司基本資料`） | `check_map` |
| 14 | 改到第 68 輪 `const` 的字（`RANK_HELP` 多一個空白） | `check_src`（嚴格） |
| 15 | `HELP_P` 開頭打錯（全形冒號改半形） | `check_dom` |
| 16 | `HELP_S` 改用包含 | `check_dom` |
| 17 | `HELP_P` 改用包含 | `check_dom` |
| 18 | 改看 `data-hl` | `check_dom` |
| 19 | 拿掉 `#/help` 判斷（只改 `helpMore` 的） | `check_dom` |
| 20 | 拿掉 `data-hm`（執行兩次變 2 個） | `check_dom` |
| 21 | 插到 `.sp` 之後（只改 `helpMore` 的） | `check_dom` |
| 22 | 說明行改插在開頭 | `check_dom` |
| 23 | `HELP_I` 加一組和 `HELP_H2` 重複的字（R287） | `check_overlap` |
| 24 | 第 70 輪觀察者拿掉 `subtree` | `check_src` |
| 25 | 排行 `tv` 沒有連結（拿掉 B-1） | `check_rank` |
| 26 | 選股不去重（`tv`、`a20` 列 2 次） | `check_scr` |
| 27 | 新 JS 用 `??=` | `check_src` |
| 28 | `help.js?v=` 沒更新 | `check_files` |
| 29 | `stock.js` 被改 | `check_files` |
| 30 | `app.css` 被改 | `check_files` |
| 31 | 註解有詞表詞（`sorted(WORDS)[0]` 動態取詞，不寫字面） | `check_words` |
| 32 | 新詞條有詞表詞（`sorted(WORDS)[-1]`） | `check_words` |
| 33 | README 測試指令缺 | `check_docs` |
| 34 | README 說明行位置錯（移到第 69 輪行之前） | `check_docs` |
| 35 | README 第 68 輪行被改 | `check_docs` |
| 36 | 第 70 輪行缺 | `check_docs` |

- `helpLinks` 與 `helpMore` 結尾兩行字面相同；反證 19、21、22 以 `helpMore` 本身的片段（從 `HELP_I.find` 起）定位，確保改到的是 `helpMore`。

---

## 五、驗證結果

| 項目 | 結果 |
|---|---|
| 副本改動前 `test_iter01`～`test_iter69` | 69 檔 0 FAIL |
| 原型副本 `sa70/w/` 套用後 `test_iter01`～`test_iter70` | **70 檔 0 FAIL** |
| 乾淨副本 `sa70/c/`：`git apply --check`、`git apply`、與 `sa70/w` `diff -r` | 通過、通過、0 差異 |
| 乾淨副本 `test_iter01`～`test_iter70` | **70 檔 0 FAIL**；`app.js` `dc0333a9`、`help.js` `6e078421` |
| 正式目錄 `git apply --check docs/iterations/70/03-design.diff` | 通過（未套用） |
| `test_iter70` 單獨 | 4 個 test OK、反證 36 項都被擋下 |
| `node --check site/app.js`、`site/help.js` | 通過 |
| 雜湊 | `app.js` `dc0333a9`（原型 `d06da33b`，差在 D454 = B 拿掉的市值那組）；`help.js` `6e078421`（= 原型） |

---

## 六、驗收對照（PM 二之四，52 條）

| 驗收 | 如何滿足 |
|---|---|
| 1～5、7 | `check_help`（5 的 `KEEP` 由 `test_iter57` 照舊檢查） |
| 6 | `check_bind` |
| 8、9 | `check_src`（9 由嚴格比對：改前重建 = `b66bd5bc`） |
| 10～13 | `check_map` |
| 14 | `check_overlap` |
| 15～23 | `check_dom` |
| 24 | `check_rank` |
| 25、26 | `check_scr` |
| 27 | `check_files` |
| 28～30 | 第一節、第三節 numstat |
| 31 | 第五節 |
| 32 | `check_docs` |
| 33 | `check_src`、第五節 `node --check` |
| 34 | `check_words`；本檔與 diff 另以守則禁用詞＋三個詞表掃描 0 命中 |
| 35 | 第四節 |
| 36 | `test_data` |
| 37～50 | 第七節（SA 抽樣；PG 冒煙、QA 完整 6 組於 8001） |
| 51 | 本輪 SA 0 請求、0 寫資料庫 |
| 52 | 上線後 ⏳ |

---

## 七、瀏覽器原型檢查（8002，副本 `sa70/w/site/`，`?r=70`）

「連結集合」= `#view a[href^="#/help/"]` 的代號（依 DOM 順序）。

| 檢查 | 結果（對照 PM 驗收） |
|---|---|
| 載入 | `app.js?v=dc0333a9`、`help.js?v=6e078421` |
| `#/today/ov` | `{dtr, bias, quad, alert, mn}`；兩個 `summary` 子元素順序 `H2`、副標、`名詞說明 →`、`.sp`、展開圖示；`dtr` 接在「當沖比率排行 →」之後、前面 `　`（驗收 37） |
| `#/today/flow`、`credit`、`fut` | `{inst, grp, sx, aetf}`（`grp` 在 `.sp` 與「今天／近 5 日」切換鈕左邊；`aetf` 在「統一、群益 8 檔主動 ETF 一起買了什麼」標題列 `.sp` 前）、`{mt, pos}`、`{basis, oi}`（驗收 38） |
| `#/rank/tv` | 1 個 `tv`，`#tvSel` 的下一個元素就是 `<a class="muted small nw" href="#/help/tv">名詞說明 →</a>`（驗收 39） |
| 選股 `?tv=0.5&a20=1&mc=100&p=3&lyr=5` | 一行文字 `名詞說明：成交額、20 日均成交額　市值　漲停、跌停　上市（櫃）日期、年數`，4 個藍色連結 `tv`、`mc`、`lm`、`ld`（驗收 40） |
| `#/etf` | 預設「行情」`{}`；切「表現」`{tr, ixr}`，分別在「加權指數同期：…」「加權報酬指數（含息）同期：…」行尾（驗收 41） |
| `#/etf/active`、`#/etf/00981A` | `{aetf}`、`{pm}`（驗收 42） |
| 自選（`tw.watch = ["2330","0050"]`，重新載入） | 「行情」`{nx}`；切「表現」`{tr, nx}`，`tr` 在「含息報酬為 12/08 收盤；…」行尾，同一行沒有 `ixr`（驗收 43） |
| `#/stock/2330/k`、`chip`、`fund` | `{adj, ixr, mn}`（沒有 `mc`）、`{inst, fh, big, margin, sbl, dtr, aetf}`、`{ld, band, rev, eps, fill}`（驗收 44） |
| `#/stock/0050/k`、`#/stock/8299/k` | `{tr, ixr, fill}`（不含 `adj`、`mc`）、`{adj, mn}`（上櫃，不含 `ixr`）（驗收 45） |
| 點 `#/today/ov`「處置／注意股」標題列的連結（真實滑鼠點擊，1024 寬） | 網址 `#/help/alert`、`#help-alert` class `help-t on`；`localStorage` 鍵和點擊前相同；上一頁回 `#/today/ov`，兩張 `<details>` 都是收合（驗收 46） |
| `#/help`、`#/help/oi` | 0 個「名詞說明 →」（只有名詞說明頁本身的組導覽連結）；`#help-oi` class `help-t on`，內容以「期貨法人未平倉期交所公布外資…」開頭（驗收 47） |
| 重複切換 | `#/today/ov` → `#/today/flow` → `#/etf/active` → `#/stock/2330/fund` → `history.go(-3)` 回 `#/today/ov`：集合同驗收 37；每個 `.sec-h`、`summary`、`.l`、說明行直屬「名詞說明 →」最多 1 個（驗收 48） |
| 320 淺色 | 6 頁（`#/today/ov`、`flow`、`fut`、選股、`#/etf`（表現）、`#/stock/2330/chip`）`scrollWidth` = 320；每個連結只有 1 個 client rect（不斷行）；`<summary>` 標題列高 97、79 px（同分析師實測），展開圖示右緣 287 px，看得到（驗收 49 抽樣） |
| 375 深色 | 同 6 頁 `scrollWidth` = 375；不斷行；「名詞說明 →」`rgb(167, 167, 167)`；主控台 0 錯誤（驗收 49 抽樣） |
| 效能 | `#/stock/2330/k` 主控台執行 `helpMore()`：量測值 0 ms（計時器解析度以下；元素都已有 `data-hm`）；全程主控台 0 錯誤（驗收 50） |
| 結束 | 8002 來源 `localStorage.clear()` → `[]`；視窗 desktop＋light；分頁關閉；`pkill` 後 8002、8001 `lsof` 無輸出；8000 沒碰 |

- 完整 6 組（1024／375／320 × 淺色／深色）由 PG 冒煙、QA 實測於 8001。

---

## 八、套用步驟（PG）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束。
2. `git apply --check docs/iterations/70/03-design.diff` → `git apply docs/iterations/70/03-design.diff`；失敗就停下。
3. `git diff --numstat` 應同第一節（24 檔：`README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 22／0、`site/help.js` 5／1、`site/index.html` 2／2、舊測試 18 檔合計 27／27、`tests/test_iter70.py` 351／0）。
4. 全部測試 `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：70 檔 0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 37～49 的 1024 寬＋320 寬）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不需要** `export`／`backup`／`collect`；不 commit。

---

## 九、SA 說明與待決

1. **新測試 351 行**，超過 PM 估計 200～280 行（上限 580 以內）：主要是 9 個 DOM 情境的逐字期望值、A-3 的 11 對綁定字串、36 項反證（PM 二之十全部列入）。沒有超過上限，不另開 D。
2. **`helpLinks` 與 `helpMore` 結尾兩行字面相同**：反證若用 `_mut`（只換第一次出現）會改到 `helpLinks`；新測試的反證 19、21、22 改以 `helpMore` 特有的片段定位（第四節）。之後有人想把兩個函式的共同部分抽出時，`test_iter68`、`test_iter70` 都會擋下（各自取函式原樣執行），屬 Q70-1 的範圍。
3. **`check_map` 的 `HELP_H2` 出現檢查**：河流圖兩個鍵（`…河流圖（近一年）`）由 `test_iter68.check_map` 已嚴格檢查 `BAND_NM` 組字，本測試只放行，不重複。
4. **README 說明行從 PM 二之一 E 取字**：PM 檔 R283 已寫明二之一不再改；若之後誤改，`test_iter45`、`test_iter70` 會一起失敗，方向一致。
5. 沒有規格外變動：舊測試正好 27 行（行號同 PM 二之六）、程式除 D454 = B 的 1 處外和原型逐字相同、沒有其他檔案要改。
6. **12/10、12/11 確認**：只改前端，不改匯出、收集、`check`、資料表、JSON；不影響 `stocks/`、`etfp/` 大小與匯出耗時。

### 需要使用者決定的事項（D459 起；目前最大 D458）

- 本輪 SA 沒有新增需要使用者決定的事項。下一個可用 D 編號：**D459**。
