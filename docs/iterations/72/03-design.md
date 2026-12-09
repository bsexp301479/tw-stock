# 第 72 輪｜System Analyst：個股頁頭與基本面小卡的名詞說明連結（F72-1）、`w52` 補 ETF 原始價一句（F72-2）、名詞連結對照表合併（F72-3）設計

- 撰寫日期：2026-12-09（三），台北時間；HEAD = 881c8bf，工作目錄只有 `docs/iterations/72/` 未追蹤。
- 輸入：`72/01-analyst.md`（F72-1～F72-3、R295～R301、Q72-1～Q72-3；使用者決定 **D466～D472 全 A**，舊測試 71 行已逐行同意）、`72/02-pm.md`（驗收 58 條、二之一逐字、二之六舊測試逐行表、二之十反證、沒有新 D）、原型 scratchpad `an72/proto4/`、`an72/protoA.diff`。格式參考 `71/03-design.md`。
- 產出：本檔與 `72/03-design.diff`（874 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **只改前端，不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`stock.js`、`compare.js`、`tools.js`、`app.css`、`site/data/` 0 行。12/10 營收、12/11 匯出大小與耗時的確認不受影響。

### 守則與做法

- 副本在 scratchpad `sa72/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`，副本含 `72/01`、`72/02`）：
  - `sa72/c/`：改動前 `test_iter01`～`test_iter71` 71 檔 **0 FAIL**。
  - `sa72/w/`：副本內 `git init` 當 baseline；以 `an72/protoA.diff` 為底套用（`patch -p1`，只有 `site/` 與 `tests/` 23 檔，原型 diff 本來就不含 `02-pm.md` 替身）→ 確認 `app.js`、`help.js` 與 PM 二之一 A、B 逐字相同 → 套用後 71 檔 0 FAIL → 加 README 2 行（逐字取自 PM 二之一 D）、`docs/iterations/README.md` 1 行、新 `tests/test_iter72.py`；新檔 `git add -N` 後 `git diff`（排除 `docs/iterations/72/`）產生本 diff。
  - `sa72/c/`：套 diff（`git apply`）→ 與 `sa72/w` `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → `test_iter01`～`test_iter72` 72 檔 **0 FAIL**。
- 副本測試都設 `DB_SERVER=127.0.0.1,9`，不連資料庫。
- 正式專案：只跑 `git apply --check docs/iterations/72/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**（`twstock` 層）、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa72/c/site/`（已套 diff）用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；看完 `pkill`、`lsof` 8001、8002 無輸出；8002 來源 `localStorage.clear()`（結果 `[]`）、視窗重設 desktop＋light、分頁關閉；8000 是使用者的 serve，沒有碰；8001 沒有用。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F72-1、F72-3 | `HELP_L` 加 8 組；第 70 輪 3 行補行、第 71 輪 1 行補行併回 `RANK_HELP`、`SCR_HELP`、`HELP_H2`、`HELP_L`、`HELP_P` | `site/app.js` | 7／9 |
| F72-2 | `w52` 定義改一句 | `site/help.js` | 1／1 |
| — | `app.js?v=4b48b91e` → **`c657f579`**、`help.js?v=6e078421` → **`7f0b4499`** | `site/index.html` | 2／2 |
| F72-4 | 新 `tests/test_iter72.py` | `tests/` | ＋265 |
| F72-5 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 72 輪 1 行（寫到設計為止） | 文件 | 2／0；1／0 |
| F72-5 | 舊測試 71 行（D472，逐行同 PM 二之六） | `tests/` 20 檔 | 54／71 |

程式淨 −2 行（上限 770）；測試：新 265 行＋舊改後 54 行（上限 580）。新測試比 PM 估的 180～240 多 25 行（第 72 輪要比 5 個對照表、改前重建、DOM 7 個情境與 38 項反證），見第八節。

---

## 二、逐檔改動

### 2-1 `site/app.js`（＋7／−9）

逐字同 PM 二之一 A 與 `protoA.diff` 的三個 hunk：

1. `:1039` `RANK_HELP` 第二行尾 `lp: 'sbl' };` → `lp: 'sbl', tv: 'tv' };`；刪 `:1040` `Object.assign(RANK_HELP, …)`。
2. `:1406` `SCR_HELP` 第四行尾 → `…, xt: 'alert', tv: 'tv', a20: 'tv', mc: 'mc', p: 'lm', lyr: 'ld' };`；刪 `:1407` `Object.assign(SCR_HELP, …)`。
3. `:2119～2121` → `HELP_H2` 第三行補 `期貨法人未平倉: 'oi', 公司資料: 'ld', 錢流去哪: 'grp'`；`HELP_L` 兩行（14 組，第二行行尾註解 `// 第 72 輪 F72-1：個股頁頭與基本面小卡`）；刪 `Object.assign(HELP_H2, …); HELP_L.push(…)`。
4. `:2139～2140` → `const HELP_P` 兩行（7 組）；刪 `HELP_P.push(…)`。

- 整檔 sha1 前 8 碼 **`c657f579`**（= 原型）。
- `helpA`、`helpLinks`、`helpMore`、`HELP_S`、`HELP_I`、兩個 `MutationObserver`、`init` 0 變更（`test_iter72.check_src` 把 4 段換回改前後雜湊 = `4b48b91e`）。
- 計數：「第 68 輪」4、「第 70 輪」2、「第 71 輪」0、「第 72 輪」1；`Object.assign(RANK_HELP|SCR_HELP|HELP_H2`、`HELP_L.push(`、`HELP_P.push(` 都 0 次。
- 只有陣列與物件字面；`node --check site/app.js` 通過。

### 2-2 `site/help.js`（改 1 行）

`:17` 改為（逐字同 PM 二之一 B）：

```js
    ['w52', '52 週高低', '資料日往前一年內的最高與最低價；股票用還原價，ETF 個股頁的 52 週高低用原始價（和 K 線相同）。距 52 週高 = (52 週高 − 收盤) ÷ 52 週高。'],
```

- sha1 前 8 碼 **`7f0b4499`**（= 原型）；名詞 53、組 8、連結 32 不變；`test_iter47` 禁句「ETF 個股頁用原始價」不出現；`node --check site/help.js` 通過。

### 2-3 `site/index.html`

- `:13` `app.js?v=c657f579`、`:16` `help.js?v=7f0b4499`；其他 4 個（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`compare.js` 4e7e7d19）不變；`?v=` 共 6 個。

### 2-4 文件

- `README.md`：測試指令接在 `test_iter71` 那行之後（`#` 在第 49 欄，同上一行）、說明接在 `- 第 71 輪前端小項：` 那行之後，兩行照 PM 二之一 D 逐字；第 68、70、71 輪那幾行不改。
- `docs/iterations/README.md`：第 71 輪那行之後加一行，開頭逐字同 PM 二之一 E，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好照 PM 二之六，D472 = A 已同意，在 diff 中）

- `git diff -U0 -- tests/`（新檔除外）：**`-` 71 行、`+` 54 行**，20 個檔、49 個 hunk；以 Python 過濾 `l and l[0] in '+-'` 並排除 `+++`／`---` 計數。
- 行號（HEAD）與 PM 二之六逐一相同：

| 檔案 | 改前行號 |
|---|---|
| `test_iter45` | 30 |
| `test_iter48` | 301、359 |
| `test_iter49`、`50`、`51`、`52`、`53`、`54` | 261、376、501、509、531、408 |
| `test_iter56`、`57`、`60`、`61` | 262、139、190、279 |
| `test_iter63` | 239、240 |
| `test_iter64`、`65`、`66`、`67` | 173、248、21、21 |
| `test_iter68`（15 行） | 22、27、28、30、35、36、112、121、123、170、172、206、214、288、289 |
| `test_iter70`（13 行） | 30、31、32、36、118、120、142、211、300、301、303、316、322 |
| `test_iter71`（24 行） | 8、24、25、26、29、30、31、43～54、74、162、169、172、182 |

- 內容與 `protoA.diff` 的 tests hunk 逐位元組相同（最終雜湊 = 原型雜湊，所以不用換）；改後內容逐項核對 PM 二之六 #1～#71 相符。
- 不用改（實跑通過）：`test_iter13`、`14`、`23`、`47`、所有 `stock.js?v=`、`compare.js?v=`、`tools.js?v=`、`app.css?v=` 鎖；`test_iter68:21`、`test_iter70:26`、`test_iter71:25` 的 `NEW`／`NEW_A`（雜湊不同時不做嚴格比對）。**沒有二之六以外的舊測試要改。**

---

## 四、新測試 `tests/test_iter72.py`（265 行，4 個 test、反證 38 項）

- 不連網、不連資料庫（node、讀檔）。沿用 `test_iter68` 的 `_grab`、`_node`、`_mut`、`SHA`、`NODE14`、`LINK`、`DOM`、`STAT`、`HELPA`、`OBS`、`HL`、`check_dom`；`test_iter70` 的 `WORDS`、`H2`、`RK`、`SC`、`OBS`；`test_iter71` 的 `P_CONST`、`HP`、`check_dom`；`test_iter45.check_data`、`test_iter47.check_help`。
- `w52` 新句與 README 兩行的期望值直接從 `72/02-pm.md` 二之一 B、D 取字。

| test | 檢查 | 驗收 |
|---|---|---|
| `test_src_map_dom` | `check_src`：二之一 A 的 7 行各是獨立一行且 1 次；5 個補行字樣 0 次；「第 68／70／71／72 輪」= 4／2／0／1；5 個 `const` 各 1 次；`helpA`、兩個 `MutationObserver` 行各 1 次；新行沒有 node 14 不支援語法；嚴格時（雜湊 = `c657f579`）4 段換回改前後雜湊 = `4b48b91e` | 1～4、7、14 |
| | `check_map`：node 取 5 個 `const`，依序（含物件鍵順序）= `test_iter70` 的 `H2`、`RK`、`SC`，`HELP_L` = 第 68 輪 5 組＋`fh`＋本輪 8 組（且 = `test_iter68.HL`），`HELP_P` = `test_iter71.HP`；值都是名詞代號、不是組代號；`HELP_L` 開頭兩兩互不為前綴；沒有 `法人` 開頭 | 5、6、8、10 |
| | `check_count`（R295、R296）：`stock.js` 中 `'52週高'`、`'52週低'`、`'區間高'`、`'區間低'`、`'股價淨值比'` 各 1、`'本益比'` 4、`'殖利率'` 2、`'市值'` 1、`'週轉率'` 1、`'法人5日'` 2；`app.js`（不含 `HELP_L`）`'本益比'` 2、`'殖利率'` 3、`'市值'` 1、`'週轉率'` 2、`'法人5日'` 1、其餘 0；`compare.js`、`tools.js` 0；`class="l">` 直接以本輪 8 組開頭之一起頭的 HTML 字面 0 | 9 |
| | `check_help`：`w52` 行 = 二之一 B 逐字 1 次，含兩句、不含「（還原價）」；`help.js` 不含 `test_iter47` 禁句；`72/02-pm.md` 只有一列 `| w52 |`；`test_iter45.check_data` 空、`test_iter47.check_help` 通過；`stock.js` 綁定字樣（`E ? '原始價' : '還原權值'`、`(E ? '，原始價' : '，還原')` 各 2、「ETF 的 52 週高低由原始價計算」1）；嚴格時換回舊句後雜湊 = `6e078421` | 11～13 |
| | `check_dom`（`helpLinks` 原樣在 DOM 替身執行，7 個情境）：①股票頁頭 7 張 → `w52`、`w52`、`pe`、`dy`、（法人5日 無但有 `data-hl`）、`mc`、`to` ②ETF 頁頭 6 張 → 2 個 `w52` ③未滿一年 `區間高`、`區間低` → `w52` ④基本面三格執行兩次 → `pe`、`pb`、`dy` 各 1 ⑤籌碼 4 張法人小卡 0、外資持股比率 `fh`、替身「總市值…」0（擋 `includes`）⑥`#/help/w52` 完全不變 ⑦籌碼換頁到頁頭 → 只有新頁連結；另外 `test_iter68.check_dom`、`test_iter71.check_dom`（含 `test_iter70.check_dom`）原樣通過 | 15～21 |
| | `node --check site/app.js`、`site/help.js`（有 node 時） | 14 |
| `test_files_words_docs` | `check_files`：6 個 `?v=`：`app.js` = 檔案 sha1，`help.js` = `7f0b4499`，其他 4 個固定且檔案雜湊不變；沒有 `4b48b91e`、`6e078421` | 22、24、32 |
| | `check_words`：`app.js` 含「第 72 輪」的行、二之一 A 7 行、`w52` 新句、README 兩行、`docs/iterations/README.md` 第 72 輪行、新測試檔本身，對詞表 0 命中 | 29 |
| | `check_docs`：README 兩行緊接第 71 輪那兩行、各 1 次、`#` 欄位對齊；第 68、70、71 輪說明行雜湊不變（`8d107a9b`、`9e4ffcdc`、`3f2958fe`）；第 72 輪行緊接第 71 輪行、只有 1 行 | 28 |
| `test_data` | 只印：`latest.date`、2330 `h52`／`l52`、本益比、殖利率、`mt`、`etfp/0050` 日線筆數 | 31 |
| `test_contrast` | 反證 38 項（下表） | 30 |

實際資料輸出（12/09 匯出）：`latest.date = 2026-12-09；2330 h52 有、l52 有、本益比 21.58、殖利率 1.04、mt 有；etfp/0050 日線 270 筆`。

### 4-1 反證（38 項，PM 二之十全部在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | `HELP_L` 拿掉 `['市值', 'mc']` | `check_map` |
| 2 | `['本益比', 'pe']` 改 `pb` | `check_map` |
| 3 | 值改成組代號（`w52` → `px`） | `check_map` |
| 4 | 加 `['法人', 'inst']`（R296） | `check_map` |
| 5 | 加 `['本益', 'pe']`（開頭互為前綴） | `check_map` |
| 6 | `52週` 改 `52 週`（對不到小卡） | `check_dom` |
| 7 | `RANK_HELP` 漏 `tv` | `check_map` |
| 8 | `SCR_HELP` 的 `lyr` 改 `lm` | `check_map` |
| 9 | `HELP_H2` 漏 `錢流去哪` | `check_map` |
| 10 | `HELP_P` 7 組中兩組對調 | `check_map` |
| 11 | 第 68 輪原值改一個（`季報: 'eps'` → `rev`，R300） | `check_map` |
| 12～14 | 加回 `Object.assign(RANK_HELP, …)`、`HELP_L.push(…)`、`HELP_P.push(…)`（R299） | `check_src` |
| 15 | 新 JS 用 `??=` | `check_src` |
| 16 | 「第 70 輪」字樣多一個 | `check_src` |
| 17 | 同檔另一行改一字（嚴格改前重建） | `check_src` |
| 18 | `helpLinks` 的 `startsWith` 改 `includes` | `check_dom` |
| 19 | 選擇器拿掉 `.card.stat` | `check_dom` |
| 20 | `stock.js` 的 `'52週高'` 改字 | `check_count` |
| 21 | `stock.js` 多一張 `本益比` 小卡 | `check_count` |
| 22 | `tools.js` 出現小卡開頭 | `check_count` |
| 23 | `stock.js` 的「原始價」字樣拿掉（綁定） | `check_help` |
| 24 | `w52` 改回「（還原價）」舊句 | `check_help` |
| 25 | `w52` 寫成 `test_iter47` 禁句 | `check_help` |
| 26 | `w52` 和 PM 不一致（一字之差） | `check_help` |
| 27 | `help.js` 另一行改字（嚴格） | `check_help` |
| 28、29 | `app.js?v=`、`help.js?v=` 沒更新 | `check_files` |
| 30～33 | `stock.js`、`compare.js`、`tools.js`、`app.css` 被改 | `check_files` |
| 34 | 新註解有詞表詞（`sorted(WORDS)[0]` 動態取詞） | `check_words` |
| 35 | README 測試指令缺 | `check_docs` |
| 36 | README 說明行位置錯（移到第 71 輪行之前） | `check_docs` |
| 37 | README 第 71 輪行被改 | `check_docs` |
| 38 | 第 72 輪行缺 | `check_docs` |

---

## 五、與 PM 規格的差異（不需使用者決定）

1. **驗收 9 的 HTML 字面檢查只對本輪 8 組開頭**：第 68 輪的 `信用交易 `、`估值位置`、`市場寬度`、`三大法人　上市` 在 `app.js` 本來就是 `class="l">…` 字面（那就是它們被選到的方式，PM 唯讀核對也寫「`app.js` 只有 `三大法人…` 開頭，不在本輪對照」），對 14 組檢查會自相矛盾；`test_iter72.check_count` 改為只對 `HL8`。程式與舊測試不受影響。
2. **新測試 265 行**，比 PM 估的 180～240 多 25 行；仍在每輪測試上限內（新 265＋舊改後 54 = 319 ≤ 580）。
3. PM 二之一 E 要求 SA 寫的 `docs/iterations/README.md` 後文：照第 70、71 輪格式寫到設計為止。

---

## 六、驗證結果

| 項目 | 結果 |
|---|---|
| 正式目錄 `git apply --check docs/iterations/72/03-design.diff` | 通過（未套用） |
| `sa72/c` 套 diff 後與 `sa72/w` `diff -r` | 0 差異 |
| 全部測試（`sa72/c`，`DB_SERVER=127.0.0.1,9`） | `test_iter01`～`test_iter72` 72 檔 **0 FAIL** |
| `test_iter72` | 4 個 test 通過、反證 38 項都被擋下 |
| `?v=` | `app.js` c657f579 = 檔案 sha1、`help.js` 7f0b4499 = 檔案 sha1；其他 4 個不變 |
| `numstat` | `app.js` 7／9、`help.js` 1／1、`index.html` 2／2，同驗收 2、22 |
| 舊測試 | `-` 71、`+` 54、20 檔，行號同二之六 |
| 禁用詞 | diff 的 `+` 行、`test_iter72.py`、本檔對守則清單 ∪ `test_iter61.WORDS` ∪ `test_iter57.WORDS` grep：0 命中（「借券賣出」例外） |

---

## 七、瀏覽器抽驗（8002，`sa72/c/site/` 已套 diff，`?r=72`）

| 頁 | 寬 | 連結數 | 集合 | 頁首／三格高度 |
|---|---|---|---|---|
| `#/stock/2330/k` | 1024 | 9 | `adj, ixr, mn` ∪ `w52, pe, dy, mc, to`（`w52` 2 個） | 90 |
| `#/stock/2330/fund` | 1024 | 16 | 改前 7 個 ∪ `w52, pe, pb, dy, mc, to`（頁首 6＋三格 3） | 90／122 |
| `#/stock/2330/chip` | 1024 | 13 | 改前 7 個 ∪ `w52, pe, dy, mc, to` | 90 |
| `#/stock/0050/k`、`/chip` | 1024 | 5、6 | 各多 2 個 `w52`；配息、成交額小卡 0 | 90 |
| `#/stock/2881/k` | 1024 | 9 | 同 2330 | 90 |
| `#/rank/tv`、`#/today/ov` | 1024 | 1、5 | `{tv}`、`{alert, bias, dtr, mn, quad}`（同改前） | — |
| `#/stock/2330/k` | 320 | 9 | 同 1024 | **295**（預期 295） |
| `#/stock/2330/fund` | 320 | 10 | 改前 ∪ `pe, pb, dy` | **190**（預期 190） |
| `#/stock/2330/chip` | 320 | 7 | 同改前（法人小卡 0） | — |
| `#/stock/0050/k` | 320 | 5 | 同 1024 | **210**（預期 210） |
| `#/stock/2881/k` | 320 | 9 | 同 2330 | **271**（預期 271） |

- 每張小卡的連結數都是 1、`getClientRects().length` = 1（「名詞說明 →」不斷行）；`scrollWidth` = 視窗寬（1024、320）；主控台 0 錯誤。
- 點擊（320）：0050「52週高」的連結 → `#/help/w52`，`#help-w52` 為 `help-t on`、文字含「ETF 個股頁的 52 週高低用原始價」；2330「市值」→ `#/help/mc`、標示 `on`。`#/help/w52` 頁 0 個「名詞說明 →」。
- 320 深色：`#/stock/2330/k` 同上、高度 295；小卡連結顏色與既有卡片標題「名詞說明 →」相同（`rgb(167, 167, 167)`）。
- 375 寬、其他頁逐頁比對（驗收 40）、效能（驗收 44）留給 PG 冒煙與 QA。
- 結束：8002 來源 `localStorage.clear()`（`[]`）、視窗 desktop＋light、分頁關閉、`pkill` 後 `lsof` 8001、8002 無輸出；8000 未碰。

---

## 八、PG 套用步驟

1. `pgrep -fl twstock`：只有使用者的 `serve` 才繼續。
2. `git apply --check docs/iterations/72/03-design.diff` → `git apply docs/iterations/72/03-design.diff`（不需手動修改）。
3. 全部測試 72 檔 0 FAIL；`git diff --numstat` 同第一節。
4. 8001 冒煙驗收 33～43（1024＋320）；結束關 8001、清 `localStorage`、視窗重設。
5. **不做**：`export`、`collect`、`history`、`catchup`、`backup`、`setup-db`、git commit／push。

---

## 九、需要使用者決定的事項（D473 起）

- 本輪 SA 沒有新增需要使用者決定的事項（第五節差異都是測試寫法或文件，不改程式與舊測試範圍）。下一個可用 D 編號：**D473**。
