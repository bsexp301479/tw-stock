# 第 71 輪｜System Analyst：比較頁點線說明、基本面估值說明、季報卡 ROE 說明加「名詞說明 →」（F71-1；Q70-4、Q68-2 剩下的）設計

- 撰寫日期：2026-12-09（三），台北時間；HEAD = 9e30b0d，工作目錄只有 `docs/iterations/71/` 未追蹤。
- 輸入：`71/01-analyst.md`（F71-1、R290～R294、Q71-1；使用者決定 **D461～D465 全 A**）、`71/02-pm.md`（驗收 39 條、二之一逐字、二之六舊測試 4 行、二之十反證、沒有新 D）、原型 scratchpad `an71/protoA.diff`。格式參考 `70/03-design.md`。
- 產出：本檔與 `71/03-design.diff`（328 行；在專案根目錄 `git apply --check` 通過，**未套用**）。
- **只改前端，不改匯出、不改資料表、不需 `export`**：`twstock/`、`docs/dblayout.md`、`stock.js`、`compare.js`、`help.js`、`tools.js`、`app.css`、`site/data/` 0 行。12/10 營收、12/11 匯出大小與耗時的確認不受影響。

### 守則與做法

- 副本在 scratchpad `sa71/`（`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`，副本含 `71/01`、`71/02`）：
  - `sa71/c/`：改動前 `test_iter01`～`test_iter70` 70 檔 **0 FAIL**。
  - `sa71/w/`：副本內 `git init` 當 baseline；照 PM 二之一 A 加 1 行（和 `protoA.diff` 的 `app.js` hunk 逐字相同）→ 同步 `index.html` 與舊測試 4 行 → 加 README 2 行（逐字取自 PM 二之一 C）、`docs/iterations/README.md` 1 行、新 `tests/test_iter71.py`；新檔 `git add -N` 後 `git diff`（排除 `docs/iterations/71/`）產生本 diff。
  - `sa71/c/`：套 diff（`git apply --check` → `git apply`）→ 與 `sa71/w` `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → 71 檔 **0 FAIL**。
- 副本測試都設 `DB_SERVER=127.0.0.1,9`，不連資料庫。
- 正式專案：只跑 `git apply --check docs/iterations/71/03-design.diff`（通過），沒有實際套用；只寫入本檔與 `03-design.diff`；沒有 git 寫入操作。
- **0 個外部請求**（`twstock` 層）、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`setup-db`／`backup`、沒有讀 `.env`。
- 瀏覽器：只在副本 `sa71/w/site/` 用 `python3 -m http.server 8002 --bind 127.0.0.1`（第七節）；看完 `pkill`、`lsof` 8001、8002 無輸出；8002 來源 `localStorage.clear()`（結果 `[]`）、視窗重設 desktop＋light、分頁關閉；8000、8001 沒有碰。

---

## 一、總覽

| 編號 | 內容 | 檔案 | `git diff --numstat`（＋／−） |
|---|---|---|---|
| F71-1 | `const HELP_P` 之後補 1 行 `HELP_P.push`（3 組） | `site/app.js` | 1／0 |
| — | `app.js?v=dc0333a9` → **`4b48b91e`** | `site/index.html` | 1／1 |
| F71-2 | 新 `tests/test_iter71.py` | `tests/` | ＋215 |
| F71-3 | README 測試指令 1 行＋說明 1 行；`docs/iterations/README.md` 第 71 輪 1 行（寫到設計為止） | 文件 | 2／0；1／0 |
| F71-3 | 舊測試 4 行（D465，逐行同 PM 二之六） | `tests/` 4 檔 | 4／4 |

程式新增 1 行、改 1 行（`index.html`），低於上限 770；新測試 215 行（PM 估 120～200，上限 580，第九節第 1 點）＋舊測試 4 行。

---

## 二、逐檔改動

### 2-1 `site/app.js`（＋1／−0）

`:2139` `const HELP_P = …` 之後、`function helpMore() {` 之前新增（套用後 `:2140`），逐字同 PM 二之一 A 與 `protoA.diff`：

```js
HELP_P.push(['點線 = 證交所', 'ixr'], ['獲利大增時本益比會落到一年低點', 'pos'], ['ROE 用近 4 季淨利與平均權益', 'roe']);   // 第 71 輪：比較頁點線說明、基本面估值說明、季報卡 ROE 說明（上一行的字不變）
```

- 整檔 sha1 前 8 碼 **`4b48b91e`**（= 原型、= PM 副本）。
- `HELP_S`、`HELP_I`、`const HELP_P`、`helpMore`、`helpLinks`、`helpA`、第 68、70 輪對照與補行、`init` 0 變更；`第 70 輪` 仍 5 次、`第 71 輪` 1 次。
- 完整 `HELP_P` 7 組（PM 二之一 A 表）；7 個開頭兩兩互不為前綴；值 `ixr`、`pos`、`roe` 都是 `help.js` 名詞代號。
- 只用 `.push`；`node --check site/app.js` 通過。

### 2-2 `site/index.html`

- `:13` `app.js?v=dc0333a9` → `4b48b91e`；其他 5 個（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`help.js` 6e078421、`compare.js` 4e7e7d19）不變；`?v=` 共 6 個。

### 2-3 文件

- `README.md`：測試指令接在 `test_iter70` 那行之後（`#` 在第 50 欄，同上一行）、說明接在 `- 第 70 輪前端小項：` 那行之後，兩行照 PM 二之一 C 逐字；第 68、70 輪那兩行不改。
- `docs/iterations/README.md`：第 70 輪那行之後加一行，開頭逐字同 PM 二之一 D，後文寫到分析師、PM、設計摘要；PG、QA 完成後由主流程補。

---

## 三、舊測試（正好 4 行，D465 = A 已同意，在 diff 中）

| # | 檔案:行（`git diff -U0` hunk） | 改動 |
|---|---|---|
| 1 | `tests/test_iter57.py:139` | `("app.js", "dc0333a9")` → `("app.js", "4b48b91e")` |
| 2 | `tests/test_iter61.py:279` | 同上 |
| 3 | `tests/test_iter63.py:239` | `"app.js?v=dc0333a9"` → `"app.js?v=4b48b91e"` |
| 4 | `tests/test_iter65.py:248` | 同上 |

- `git diff -U0 -- tests/`（新檔除外）：`-` 4、`+` 4，4 個檔、4 個 hunk；每行只有雜湊不同。
- 不用改（實跑通過）：`test_iter13`、`14`、`23`、`45`、`68`、`70`（`test_iter70:26` 的 `NEW_A = "dc0333a9"` 不改，雜湊不同時不做嚴格比對）、所有 `stock.js?v=`、`compare.js?v=`、`help.js?v=` 鎖。**沒有二之六以外的舊測試要改**。

---

## 四、新測試 `tests/test_iter71.py`（215 行，4 個 test、反證 23 項）

- 不連網、不連資料庫（node、讀檔）。沿用 `test_iter68` 的 `_grab`、`_node`、`_mut`、`SHA`、`NODE14`、`LINK`、`DOM`、`_terms`；`test_iter70` 的 `WORDS`、`HP`、`MS`、`RUN`、`P_LINE`、`EXPECT`、`check_dom`。
- README 兩行的期望值直接從 `71/02-pm.md` 二之一 C 取字（同 `test_iter70` 的做法）。

| test | 檢查 | 驗收 |
|---|---|---|
| `test_src_map_dom` | `check_src`：補行逐字 1 次、是獨立一行、上一行是 `const HELP_P`（逐字）、下一行是 `function helpMore() {`；`_grab(HELP_P)` 逐字不變；`第 70 輪` 5 次、`第 71 輪` 1 次、`HELP_P.push(` 1 次；補行沒有 node 14 不支援語法；嚴格時（雜湊 = `4b48b91e`）拿掉補行後雜湊 = `dc0333a9`、diff 只有 1 個 `+` | 1～3、9 |
| | `check_map`：node 執行 `const HELP_P` ＋補行 = 7 組（前 4 組 = 第 70 輪）；值都是名詞代號、不是組代號；開頭兩兩互不為前綴 | 4、5、8 |
| | `check_anchor`：3 個開頭在 `site/*.js`＋`index.html`（`app.js` 的補行本身不算）各 1 次；`compare.js` `<div class="muted small">點線 = 證交所` 1 次；`stock.js` 估值說明錨點 1 次；`const short = 'ROE 用近 4 季淨利與平均權益` 1 次且在 `renderBs` 內、`renderBs` 有 `<div class="muted small" style="margin-top:6px">${noteHTML(short, full)}</div>` 1 次且在 `short` 之後（PM 驗收 7 的寫法） | 6、7 |
| | `check_dom` 5 個情境（`helpMore` 與補行原樣在 DOM 替身執行）：①比較頁：「表格依加入順序…」不補、點線說明行尾 `　`＋`ixr` ②基本面（執行兩次）：`val-note` 的 `noteHTML` 輸出後 `　`＋`pos`、`<details>` 內 0 連結；`div.small.val-note.fin-note`（無 `muted`）以同開頭的替身文字 → 不補、沒有 `data-hm`；ROE 說明行 → `roe`；「灰柱只表示…」→ 不補 ③缺資料那行 → 不補、有 `data-hm` ④`#/help/roe` → 完全不變 ⑤第 70 輪 `P_LINE` 情境加上補行後結果仍 = `test_iter70.EXPECT[2]`；另外 `test_iter70.check_dom` 原樣通過 | 10～17 |
| | `node --check site/app.js`（有 node 時） | 9 |
| `test_files_words_docs` | `check_files`：6 個 `?v=`：`app.js` = 檔案 sha1，其他 5 個固定且檔案雜湊不變；沒有 `dc0333a9` | 18、20 |
| | `check_words`：`app.js` 含 `第 71 輪` 的行、README 兩行、`docs/iterations/README.md` 第 71 輪行、**新測試檔本身**，對詞表 0 命中 | 25 |
| | `check_docs`：README 兩行緊接第 70 輪那兩行、各 1 次、`#` 欄位對齊；第 68、70 輪說明行雜湊不變（`8d107a9b`、`9e4ffcdc`）；第 71 輪行緊接第 70 輪行、只有 1 行 | 24 |
| `test_data` | 讀 `site/data/latest.json`、`stocks/2330.json` 印 `date`、`ixr.d`、`val`、`bs` 是否存在（不存在印「略過」） | 27 |
| `test_contrast` | 反證 23 項（下表） | 26 |

實際資料輸出（12/08 匯出）：`latest.date = 2026-12-08；ixr.d = 2026-12-08；2330 估值 有（估值說明行）；資產負債 bs 有（季報卡 ROE 說明行）`。

### 4-1 反證（23 項，PM 二之十全部在內）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | 補行開頭打錯一字（`點線 = 證交所` → `點線＝證交所`） | `check_dom` |
| 2 | 值改組代號（`roe` → `fund`） | `check_map` |
| 3 | `pos` 改成不存在的代號 | `check_map` |
| 4 | 補行拿掉一組 | `check_map` |
| 5 | 改到 `const HELP_P` 的字（R293） | `check_src` |
| 6 | 補行移到 `helpMore` 之後 | `check_src` |
| 7 | `helpMore` 的 `startsWith` 改 `includes` | `check_dom` |
| 8 | 選擇器 `div.muted.small` 拿掉 `.muted`（`finUp` 行被補） | `check_dom` |
| 9 | 新 JS 用 `??=` | `check_src` |
| 10 | `compare.js` 點線說明開頭改字 | `check_anchor` |
| 11 | `stock.js` 估值說明開頭改字 | `check_anchor` |
| 12 | `stock.js` ROE 說明開頭改字 | `check_anchor` |
| 13 | `renderBs` 的說明行不再是 `muted small`（只改 `renderBs` 那一處） | `check_anchor` |
| 14 | 開頭在 `site/` 出現第 2 次（`tools.js` 加註解） | `check_anchor` |
| 15 | `app.js?v=` 沒更新 | `check_files` |
| 16～18 | `stock.js`、`compare.js`、`help.js` 被改 | `check_files` |
| 19 | 補行註解有詞表詞（`sorted(WORDS)[0]` 動態取詞） | `check_words` |
| 20 | README 測試指令缺 | `check_docs` |
| 21 | README 說明行位置錯（移到第 70 輪行之前） | `check_docs` |
| 22 | README 第 70 輪行被改 | `check_docs` |
| 23 | 第 71 輪行缺 | `check_docs` |

---

## 五、驗證結果

| 項目 | 結果 |
|---|---|
| 副本改動前 `test_iter01`～`test_iter70` | 70 檔 0 FAIL |
| `sa71/w` 單獨 `test_iter71` | 4 個 test OK、反證 23 項都被擋下 |
| 乾淨副本 `sa71/c`：`git apply --check`、`git apply`、與 `sa71/w` `diff -r` | 通過、通過、0 差異 |
| 乾淨副本 `test_iter01`～`test_iter71` | **71 檔 0 FAIL** |
| 正式目錄 `git apply --check docs/iterations/71/03-design.diff` | 通過（未套用） |
| `node --check site/app.js` | 通過 |
| 雜湊 | `app.js` `4b48b91e`（= 原型）；其他 5 個不變 |
| 用詞 | diff 所有 `+` 行對守則禁用詞（含守則列的子字串例子）∪ `test_iter70.WORDS` 0 命中；本檔同樣掃描 0 命中 |

---

## 六、驗收對照（PM 二之四，39 條）

| 驗收 | 如何滿足 |
|---|---|
| 1～3、9 | `check_src`（2 由嚴格比對：改前重建 = `dc0333a9`）；9 另有 `node --check` |
| 4、5、8 | `check_map` |
| 6、7 | `check_anchor` |
| 10～17 | `check_dom` |
| 18、20 | `check_files` |
| 19、21、22 | 第一節、第三節 numstat |
| 23 | 第五節 |
| 24 | `check_docs` |
| 25 | `check_words`；本檔另掃描 |
| 26 | 第四節 |
| 27 | `test_data` |
| 28～36 | 第七節（SA 抽樣；PG 冒煙、QA 完整 6 組於 8001） |
| 37 | SA 0 請求、0 寫資料庫 |
| 38、39 | PG、上線後 ⏳ |

---

## 七、瀏覽器原型檢查（8002，副本 `sa71/w/site/`，`?r=71`）

「連結集合」= `#view a[href^="#/help/"]` 的代號（依 DOM 順序）。

| 檢查 | 結果（對照 PM 驗收） |
|---|---|
| 載入 | `app.js?v=4b48b91e` |
| `#/compare/2330,0050/w`（1024） | `{ixr}`；連結在 `div.muted.small`（開頭「點線 = 證交所」）、是最後一個子元素、不在 `<details>` 內、該行 1 個；`scrollWidth` 1024（驗收 28；`compare.js` 未改、第 70 輪對照沒有任何一項對得到比較頁，改前集合為空） |
| `#/stock/2330/fund` | `{ld, pos, band, rev, eps, roe, fill}` 7 個；`pos` 在 `div.muted.small.val-note`、`roe` 在 `#finBox` 的 `div.muted.small`，都是最後一個子元素、不在 `<details>` 內、各 1 個（驗收 29） |
| 展開兩個 `<details>` 再收合 | 集合不變（驗收 30） |
| `#/stock/2881/fund` | 有 `roe`（驗收 31） |
| `#/stock/0050/k`、`#/stock/2330/k`、`#/stock/2330/chip`、`#/today/ov` | `{tr, ixr, fill}`、`{adj, ixr, mn}`、`{inst, fh, big, margin, sbl, dtr, aetf}`、`{dtr, bias, quad, alert, mn}`，同第 70 輪（驗收 32） |
| `#/help/pos`、`#/help` | `#help-pos` class `help-t on`；0 個「名詞說明 →」（只有名詞說明頁本身的組導覽連結）（驗收 34） |
| 上一頁返回 | 回到 `#/stock/2330/chip` 集合同上，不累加（驗收 33 抽樣） |
| 320 深色 | `#/compare/2330,0050/w`、`#/stock/2330/fund` `scrollWidth` = 320；3 個新連結各 1 個 client rect（不斷行）；顏色 `rgb(167, 167, 167)`；主控台 0 錯誤（驗收 35 抽樣） |
| 效能 | `#/stock/2330/fund` 執行 `helpMore()`：0 ms（計時器解析度以下）（驗收 36） |
| 結束 | 8002 來源 `localStorage.clear()` → `[]`；視窗 desktop＋light；分頁關閉；`pkill` 後 8002、8001 `lsof` 無輸出；8000 沒碰 |

- 完整 6 組（1024／375／320 × 淺色／深色）由 PG 冒煙、QA 實測於 8001。

---

## 八、套用步驟（PG）

1. `pgrep -fl twstock`：只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束。
2. `git apply --check docs/iterations/71/03-design.diff` → `git apply docs/iterations/71/03-design.diff`；失敗就停下。
3. `git diff --numstat` 應同第一節（9 檔：`README.md` 2／0、`docs/iterations/README.md` 1／0、`site/app.js` 1／0、`site/index.html` 1／1、舊測試 4 檔各 1／1、`tests/test_iter71.py` 215／0）。
4. 全部測試 `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：71 檔 0 FAIL。
5. 8001 從 `site/` 冒煙（驗收 28～35 的 1024 寬＋320 寬）；結束關 8001、清 `localStorage`、視窗重設；不碰 8000。
6. **不需要** `export`／`backup`／`collect`；不 commit。

---

## 九、SA 說明與待決

1. **新測試 215 行**，略超過 PM 估計 120～200 行（上限 580 以內）：主要是 23 項反證與 5 個 DOM 情境的逐字期望值。不另開 D。
2. **PM 二之十「`startsWith` 改 `includes`（缺資料那行也補 `ixr`）」的說明不成立**：缺資料那行「加權報酬指數（含息）在 … 沒有資料，這個區間不畫點線。」不包含任何 7 個開頭，改成 `includes` 也不會補。這項反證實際由第 70 輪 `P_LINE` 情境（「；加權指數同期：…」句中出現開頭）擋下（`check_dom` 情境⑤與 `test_iter70.check_dom`）。只記錄，不影響規格。
3. **驗收 6「各出現 1 次」的算法**：套用後 `app.js` 的補行本身也含這 3 個開頭，`check_anchor` 計數時排除 `HELP_P.push(` 那一行（其餘 `app.js` 內容仍計入）。
4. **`renderBs` 的說明行字面在 `stock.js` 共 5 處**：反證 13 以 `$('#finBox').insertAdjacentHTML('beforeend', \`` 前綴定位，只改 `renderBs` 那一處；`check_anchor` 也只在 `_grab(stock.js, "renderBs")` 內檢查。
5. **`check_words` 掃描新測試檔本身**（PM 驗收 25 的「新測試」）：反證用詞全部動態取詞，檔案字面 0 命中。
6. 沒有規格外變動：舊測試正好 4 行（行號同 PM 二之六）、程式和原型逐字相同、沒有其他檔案要改。
7. **12/10、12/11 確認**：只改前端，不改匯出、收集、`check`、資料表、JSON；不影響 `stocks/`、`etfp/` 大小與匯出耗時。

### 需要使用者決定的事項（D466 起；目前最大 D465）

- 本輪 SA 沒有新增需要使用者決定的事項。下一個可用 D 編號：**D466**。
