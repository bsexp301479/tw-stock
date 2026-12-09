# 第 73 輪｜System Analyst：選股「排除」條件補詞條（Q70-2）設計：名詞小辭典補 `mstop`、`cchg`（F73-1），選股 `SCR_HELP` 補 `xc`、`xm`（F73-2）

- 撰寫日期：2026-12-09（三），台北時間；HEAD = 99c0f0b，工作目錄只有 `docs/iterations/73/` 未追蹤。
- 輸入：`73/01-analyst.md`（F73-1、F73-2、R302～R306、Q73-1、Q73-2；使用者決定 **D473～D478 全 A**，舊測試 36 行已同意）、`73/02-pm.md`（驗收 52 條、二之一逐字、二之六舊測試逐行表、二之十反證；D479 = A）、原型 scratchpad `an73/protoA.diff`、PM 副本 `pm73/`。格式參考 `72/03-design.md`。
- 產出：本檔與 `73/03-design.diff`（729 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **只改前端，不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`stock.js`、`compare.js`、`tools.js`、`app.css`、`site/data/` 0 行。12/10 營收、12/11 匯出大小與耗時的確認不受影響。

### 守則與做法

- 副本在 scratchpad `sa73/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`，副本含正式的 `73/01-analyst.md`、`73/02-pm.md`）：
  - `sa73/c/`：改動前 `test_iter01`～`test_iter72` 72 檔 **0 FAIL**。
  - `sa73/w/`：副本內 `git init` 當 baseline；以 `an73/protoA.diff` 為底套用（`patch -p1`，`site/` 3 檔＋`tests/` 22 檔）→ 確認 `app.js`、`help.js` 與 PM 二之一 A、B 逐字相同（各 1 次）→ 加 README 2 行（逐字取自 PM 二之一 D）、`docs/iterations/README.md` 1 行、新 `tests/test_iter73.py`；新檔 `git add -N` 後 `git diff`（排除 `docs/iterations/73/`）產生本 diff。`test_iter45._want()` 讀的是正式 `73/02-pm.md`（不用分析師替身）。
  - `sa73/c/`：套 diff（`git apply`）→ 與 `sa73/w` `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → `test_iter01`～`test_iter73` 73 檔 **0 FAIL**。
- 副本測試都設 `DB_SERVER=127.0.0.1,9`，不連資料庫。
- 正式專案：只跑 `git apply --check docs/iterations/73/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**（`twstock` 層）、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa73/c/site/`（已套 diff）用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；8000 是使用者的 serve，沒有碰；8001 沒有用。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F73-2 | `SCR_HELP` 第四行尾補 `xc: 'cchg', xm: 'mstop'` | `site/app.js` | 1／1 |
| F73-1 | `mstop`（`sbl` 之後）、`cchg`（`band` 之後）兩條 | `site/help.js` | 2／0 |
| — | `app.js?v=c657f579` → **`acb1e66a`**、`help.js?v=7f0b4499` → **`f47f5f6c`** | `site/index.html` | 2／2 |
| F73-3 | 新 `tests/test_iter73.py` | `tests/` | ＋245 |
| F73-4 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 73 輪 1 行（寫到設計為止） | 文件 | 2／0；1／0 |
| F73-4 | 舊測試 36 行（D478，逐行同 PM 二之六） | `tests/` 22 檔 | 36／36 |

程式淨 ＋2 行（上限 770）；測試：新 245 行＋舊改後 36 行 = 281（上限 580）。

---

## 二、逐檔改動

### 2-1 `site/app.js`（改 1 行）

- `:1405` 改為（逐字同 PM 二之一 A）：`  nxd: 'nx', mnd: 'mn', pb: 'pb', pbp: 'pos', xd: 'alert', xt: 'alert', tv: 'tv', a20: 'tv', mc: 'mc', p: 'lm', lyr: 'ld', xc: 'cchg', xm: 'mstop' };`
- 沒有另起 `Object.assign(SCR_HELP, …)`（R299）；沒有加註解（「第 68 輪」4、「第 70 輪」2、「第 72 輪」1、「第 73 輪」0）。
- `SCR_HELP` 63 個鍵；`SCREEN_CONDS` 中沒有對照的只剩 `mk`、`xn`（R306）。
- 整檔 sha1 前 8 碼 **`acb1e66a`**（= 原型）；把新行換回舊行後雜湊 = `c657f579`。`node --check` 通過。

### 2-2 `site/help.js`（＋2）

- `:31` `sbl` 之後插 `mstop`、`:47` `band` 之後插 `cchg`，逐字同 PM 二之一 B（各 3 個元素，沒有連結）。
- 8 組、55 條、32 個連結、代號不重複；`credit` 組最後一條 `mstop`；`fund` 組 `band` → `cchg` → `eps` → `ld`，組尾仍 `rev`、`roe`、`mn`；`cap`（現金增資）不變。
- sha1 前 8 碼 **`f47f5f6c`**（= 原型）；刪掉兩行後雜湊 = `7f0b4499`。`node --check` 通過。

### 2-3 `site/index.html`

- `:13` `app.js?v=acb1e66a`、`:16` `help.js?v=f47f5f6c`；其他 4 個（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`compare.js` 4e7e7d19）不變；`?v=` 共 6 個。

### 2-4 文件

- `README.md`：測試指令接在 `test_iter72` 那行之後（`#` 欄位同上一行）、說明接在 `- 第 72 輪前端小項：` 那行之後，兩行照 PM 二之一 D 逐字；第 68、70、71、72 輪那幾行不改。
- `docs/iterations/README.md`：第 72 輪那行之後加一行，開頭逐字同 PM 二之一 E，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好照 PM 二之六，D478 = A 已同意，在 diff 中）

- `git diff -U0 -- tests/`（新檔除外）：**`-` 36 行、`+` 36 行**，22 個檔；以 Python 過濾 `l and l[0] in '+-'` 並排除 `+++`／`---` 計數。
- 行號（HEAD）與 PM 二之六逐一相同：

| 檔案 | 改前行號 |
|---|---|
| `test_iter45` | 30、49、122 |
| `test_iter47` | 345 |
| `test_iter48` | 301、359 |
| `test_iter49`、`50`、`51`、`52`、`53`、`54` | 261、376、501、509、531、408 |
| `test_iter56` | 262 |
| `test_iter57` | 59、128、139 |
| `test_iter60`、`61` | 190、279 |
| `test_iter63` | 239、240 |
| `test_iter64`、`65`、`66`、`67` | 173、248、21、21 |
| `test_iter68` | 22、35、36 |
| `test_iter70` | 82、141、214、299 |
| `test_iter71` | 25 |
| `test_iter72` | 29、38、208、230 |

- 內容與 `protoA.diff` 的 tests hunk 逐位元組相同（最終雜湊 = 原型雜湊，不用換）。
- 不用改（實跑通過）：`test_iter13`、`14`、`23`、所有 `stock.js?v=`、`compare.js?v=`、`tools.js?v=`、`app.css?v=` 鎖；`test_iter68:21`、`test_iter70:26`、`test_iter71:24`、`test_iter72:28` 的 `NEW*`／`OLD*`。**沒有二之六以外的舊測試要改。**

---

## 四、新測試 `tests/test_iter73.py`（245 行，4 個 test、反證 43 項）

- 不連網、不連資料庫（node、讀檔）。沿用 `test_iter68` 的 `_grab`、`_node`、`_mut`、`SHA`、`NODE14`、`BL`、`DIV`、`_terms`、`SC`；`test_iter70` 的 `WORDS`、`check_scr`；`test_iter72.ADDS`；`test_iter45._data`、`check_data`；`test_iter47.check_help`。
- 兩個詞條的期望值直接從 `73/02-pm.md` 二之一 B 表（`| mstop |`、`| cchg |`）取字；README 兩行從二之一 D 取字。

| test | 檢查 | 驗收 |
|---|---|---|
| `test_help_map_scr` | `check_help`：PM 表兩列各 1 次；8 組、55 條、32 連結、代號不重複；兩條 = PM 逐字、3 個元素；位置（`credit` 尾 `sbl`、`mstop`；`band`、`cchg`、`eps`；`eps` 後 `ld`；`fund` 尾 `rev`、`roe`、`mn`）；刪兩行重建後其他 53 條逐項相同、`cap` 不變；不含法規數字；`test_iter45.check_data`、`test_iter47.check_help` 通過；嚴格時（雜湊 = `f47f5f6c`）刪兩行後 = `7f0b4499` | 1～6、28 |
| | `check_bind`（R303）：二之一 B 對照表的程式片段逐字（`CAP_TYPES`、`CAP_DAYS = 90`、`>= 0.1`、`.days <= CAP_DAYS`、`mnt` 的 `if market == "TWSE"`、`xc`／`xm` 整個條件、`SCREEN_DEFAULT`、`valGuard`、`CAP_TAG` 的「90 天內」、`MARGIN_NOTE` 整行）；`RANK_FILTER` 的 `x.cap !== 1` 2 次且 `pe` 含；`val: true` 正好 `pe`、`dy`、`pb`、`pbp`；`CAP_TYPES` 不含「息」；詞條含對照表的 11 段字 | 12 |
| | `check_src`：新行獨立 1 次、舊行 0 次；5 個補行字樣 0 次；「第 68／70／72／73 輪」= 4／2／1／0；新行沒有 node 14 不支援語法；嚴格時換回舊行雜湊 = `c657f579` | 7、10、11、13 |
| | `check_map`：node 取 `SCR_HELP` 依序 = `test_iter68.SC`（63 個，最後 `xc`、`xm`）；值都是名詞代號、不是組代號；`SCREEN_CONDS` − 鍵 = `{mk, xn}`、鍵 ⊆ 條件 | 8、9 |
| | `check_scr`：選股那一行原樣在 node 執行 5 組（預設、`xm`、`mk xn xc xm`、`mk xn` → 空、`pe dy xd xn xc xm` → 5 個名詞依序）；另 `test_iter70.check_scr` 通過 | 14～19 |
| | `node --check site/app.js`、`site/help.js` | 13 |
| `test_files_words_docs` | `check_files`：6 個 `?v=`，`app.js` = 檔案 sha1，`help.js` = `f47f5f6c`，其他 4 個與檔案雜湊不變（`KEEP_V`）；沒有 `c657f579`、`7f0b4499` | 20、22、31 |
| | `check_words`：新行、兩個詞條、README 兩行、第 73 輪行、新測試檔本身，對詞表 0 命中 | 27 |
| | `check_docs`：README 兩行緊接第 72 輪那兩行、各 1 次、`#` 對齊；第 68、70、71、72 輪說明行雜湊不變（`8d107a9b`、`9e4ffcdc`、`3f2958fe`、`6aa5dc88`）；第 73 輪行緊接第 72 輪行、只有 1 行 | 26 |
| `test_data` | 只印 `screen.json`：資料日、`cap = 1` 檔數、`mnt` 含 O／X 檔數、`mnt` 非空的上櫃檔數 | 30 |
| `test_contrast` | 反證 43 項（下表） | 29 |

實際資料輸出（12/09 匯出）：`screen.d = 2026-12-09；cap = 1 的 24 檔；mnt 含 O 或 X 的 66 檔；mnt 非空的上櫃 0 檔（預期 0）`（和分析師 1-1、1-2 的 24、66 相同）。

### 4-1 反證（43 項，PM 二之十全部在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | `mstop` 改一字 | `check_help` |
| 2 | `cchg` 改用代號 `cap`（重複） | `check_help` |
| 3 | `mstop` 移到 `chip` 組 | `check_help` |
| 4 | `mstop` 移到 `sbl` 之前 | `check_help` |
| 5 | `cchg` 移到 `eps` 之後 | `check_help` |
| 6 | `cchg` 移到 `fund` 組尾 | `check_help` |
| 7 | `mstop` 加連結（33 個） | `check_help` |
| 8 | 其他名詞改一字（嚴格） | `check_help` |
| 9 | 刪掉 `cchg`（54 條） | `check_help` |
| 10、11 | `SCR_HELP` 漏 `xc`、漏 `xm` | `check_map` |
| 12～14 | `xc` 對到 `cap`、`xc` 對到組代號 `fund`、`xm` 對到 `margin` | `check_map` |
| 15 | 另起 `Object.assign(SCR_HELP, { xc: 'cchg', xm: 'mstop' });`（R299） | `check_src` |
| 16 | `mk` 也加對照（R306） | `check_map` |
| 17～19 | `CAP_DAYS = 60`、`>= 0.2`、`CAP_TYPES` 加「息」 | `check_bind` |
| 20 | `mnt` 拿掉 `if market == "TWSE"` | `check_bind` |
| 21 | `xm` 改 `/[OX!]/` | `check_bind` |
| 22 | `SCREEN_DEFAULT` 拿掉 `xc: 1` | `check_bind` |
| 23 | `RANK_FILTER` 的 `pe` 拿掉 `x.cap !== 1` | `check_bind` |
| 24 | `pb` 拿掉 `val: true` | `check_bind` |
| 25 | `MARGIN_NOTE` 的 `O` 改字 | `check_bind` |
| 26 | `xc` label「90 天」改字 | `check_bind` |
| 27 | 詞條「10% 以上」改「15% 以上」 | `check_bind` |
| 28 | 預設組合不列「股本變動」 | `check_scr` |
| 29 | `["mk", "xn"]` 出現名詞說明一行 | `check_scr` |
| 30 | 新 JS 用 `??=` | `check_src` |
| 31 | `app.js` 出現「第 73 輪」註解 | `check_src` |
| 32 | 同檔另一行改字（嚴格改前重建） | `check_src` |
| 33、34 | `app.js?v=`、`help.js?v=` 沒更新 | `check_files` |
| 35～38 | `stock.js`、`compare.js`、`tools.js`、`app.css` 被改 | `check_files` |
| 39 | 新詞條有詞表詞（`sorted(WORDS)[0]` 動態取詞） | `check_words` |
| 40 | README 測試指令缺 | `check_docs` |
| 41 | README 說明行位置錯（移到第 72 輪行之前） | `check_docs` |
| 42 | README 第 72 輪行被改 | `check_docs` |
| 43 | 第 73 輪行缺 | `check_docs` |

---

## 五、與 PM 規格的差異（不需使用者決定）

1. **新測試 245 行**，在 PM 估的 120～200 之外多 45 行（反證 43 項、綁定 11 段程式片段）；仍在每輪測試上限內（新 245＋舊改後 36 = 281 ≤ 580）。
2. **驗收 21、23 的 `git diff --numstat`／`-U0` 檢查**不寫進 `test_iter73`（測試不依賴 git）；改以「換回舊行／刪兩行後雜湊 = 改前」的嚴格重建涵蓋，git 層的行數由本檔第三節與 PG、QA 核對。
3. `check_bind` 多綁 `CAP_TAG` title 的「90 天內」與 `val: true` 正好 4 個條件（PM 對照表「程式依據」欄已列，原文沒有明寫要測）。
4. PM 二之一 E 要求 SA 寫的 `docs/iterations/README.md` 後文：照第 71、72 輪格式寫到設計為止。

---

## 六、驗證結果

| 項目 | 結果 |
|---|---|
| 正式目錄 `git apply --check docs/iterations/73/03-design.diff` | 通過（未套用） |
| `sa73/c` 套 diff 後與 `sa73/w` `diff -r` | 0 差異 |
| 全部測試（`sa73/c`，`DB_SERVER=127.0.0.1,9`） | 改前 72 檔 0 FAIL；改後 `test_iter01`～`test_iter73` 73 檔 **0 FAIL** |
| `test_iter73` | 4 個 test 通過、反證 43 項都被擋下 |
| `?v=` | `app.js` acb1e66a、`help.js` f47f5f6c = 檔案 sha1；其他 4 個不變 |
| `numstat` | `app.js` 1／1、`help.js` 2／0、`index.html` 2／2、`README.md` 2／0、`docs/iterations/README.md` 1／0，同驗收 1、7、20 |
| 舊測試 | `-` 36、`+` 36、22 檔，行號同二之六 |
| 禁用詞 | diff 的 `+` 行（含新測試）、本檔對守則清單 ∪ `test_iter70.WORDS`（含 `test_iter61` 單字詞、`test_iter45.ADVICE`）：0 命中（「借券賣出」例外） |

---

## 七、瀏覽器抽驗（8002，`sa73/c/site/` 已套 diff，`?r=73`；`document.scripts` 確認 `app.js?v=acb1e66a`、`help.js?v=f47f5f6c`）

| 情境 | 寬 | 「名詞說明：」一行 | 高度 |
|---|---|---|---|
| 清 `localStorage` 後 `#/rank/screen`（預設 `xd`、`xn`、`xc`） | 1024 | 處置股、注意股　股本變動（`#/help/alert`、`#/help/cchg`） | 18 |
| 同上 | 320 淺色 | 同上 | 18 |
| `pe=15`、`dy=5`、`xd`、`xn`、`xc`、`xm` | 1024 | 本益比　殖利率　處置股、注意股　股本變動　停資、停券 | 18 |
| 同上 | 320 淺色 | 同上 | **36**（D476 = A） |
| `xd`、`xn`、`xm`（不含 `xc`） | 1024 深色 | 處置股、注意股　停資、停券 | 18 |
| `mk`、`xn` | 1024 | 沒有那一行 | — |

- 點擊：320 淺色點「股本變動」→ `#/help/cchg`、`#help-cchg` 為 `help-t on`；1024 深色點「停資、停券」→ `#/help/mstop`、`#help-mstop` 為 `help-t on`；深色下新連結顏色 `rgb(72, 139, 217)` 與同一行既有連結相同。
- `#/help`：`.help-t` 55 個；`sbl` 下一條 `mstop`、`band` 下一條 `cchg`、`cchg` 下一條 `eps`；頁內 0 個「名詞說明 →」。
- 320 寬詞條高度：`cchg` 227 px、`mstop` 248 px（同分析師）；1024 寬 `cchg` 101 px。
- `scrollWidth` = 視窗寬（1024、320）；主控台 0 錯誤。375 寬、驗收 34 的標籤、驗收 38 其他頁集合留給 PG 冒煙與 QA。
- 結束：8002 來源 `localStorage.clear()`（`[]`）、視窗 desktop＋light、分頁關閉、`pkill` 後 `lsof` 8001、8002 無輸出；8000 未碰。

---

## 八、PG 套用步驟

1. `pgrep -fl twstock`：只有使用者的 `serve` 才繼續。
2. `git apply --check docs/iterations/73/03-design.diff` → `git apply docs/iterations/73/03-design.diff`（不需手動修改）。
3. 全部測試 73 檔 0 FAIL；`git diff --numstat` 同第一節。
4. 8001 冒煙驗收 32～36（1024＋320）；結束關 8001、清 `localStorage`、視窗重設。
5. **不做**：`export`、`collect`、`history`、`catchup`、`backup`、`setup-db`、git commit／push。

---

## 九、需要使用者決定的事項（D480 起）

- 本輪 SA 沒有新增需要使用者決定的事項（第五節差異都是測試寫法或文件，不改程式與舊測試範圍）。下一個可用 D 編號：**D480**。
