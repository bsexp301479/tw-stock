# 第 72 輪｜PG：套用 `03-design.diff`、測試與 8001 冒煙

- 日期：2026-12-09（三）台北時間；HEAD = 881c8bf。
- 輸入：`72/01-analyst.md`、`72/02-pm.md`（驗收 58 條、D 組 33～45）、`72/03-design.md`、`72/03-design.diff`（874 行）。
- 只寫入本檔；其餘改動全部來自 `git apply`（`docs/iterations/README.md` 也只經 diff）。沒有手動修改任何程式、測試或文件。
- 0 個外部請求（`twstock` 層）、沒有連資料庫、沒有寫資料庫；沒有 `collect`／`history`／`catchup`／`export`／`backup`／`setup-db`；沒有讀 `.env`；沒有 git commit／push／stash／checkout／reset。

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock` | 只有 `4743 … -m twstock serve`（使用者 8000）；沒有 collect／history／catchup／export |
| 套用前 `git status --short` | 只有 `?? docs/iterations/72/` |
| 改前 `site/` 複本 | `rsync -a site/` → scratchpad `pg72/head_site/`（`app.js` sha1 = `4b48b91e`，給 8002 當改前對照） |
| `git apply --check docs/iterations/72/03-design.diff` | 通過 |
| `git apply docs/iterations/72/03-design.diff` | 成功，不需手動修改 |

`git diff --numstat`（同 `03-design.md` 第一節）：

| 檔案 | ＋ | − |
|---|---|---|
| `README.md` | 2 | 0 |
| `docs/iterations/README.md` | 1 | 0 |
| `site/app.js` | 7 | 9 |
| `site/help.js` | 1 | 1 |
| `site/index.html` | 2 | 2 |
| `tests/test_iter45、49～54、56、57、60、61、64～67`（各） | 1 | 1 |
| `tests/test_iter48`、`test_iter63`（各） | 2 | 2 |
| `tests/test_iter68` | 15 | 15 |
| `tests/test_iter70` | 11 | 13 |
| `tests/test_iter71` | 9 | 24 |
| `tests/test_iter72.py`（新） | 265 | 0 |

- 舊測試合計 `+54`／`-71`、20 檔，同 PM 二之六（D472）；二之六以外 0 行。
- `git status`：`M` 25 檔（README 2、site 3、tests 20）＋`??` `docs/iterations/72/`、`tests/test_iter72.py`。

## 二、版本與語法

| 項目 | 結果 |
|---|---|
| `shasum site/app.js` 前 8 碼 | `c657f579` = `index.html` `app.js?v=c657f579` |
| `shasum site/help.js` 前 8 碼 | `7f0b4499` = `index.html` `help.js?v=7f0b4499` |
| 其他 `?v=` | `app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`compare.js` 4e7e7d19（不變；共 6 個） |
| `node --check site/app.js`、`site/help.js` | 通過 |

## 三、測試

- `for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`（背景執行）：**72 檔、0 FAIL**，約 133 秒。
- `test_iter72.py` 單跑：`test_src_map_dom`、`test_files_words_docs`、`test_data`、`test_contrast` 都 OK；反證 38 項都被擋下；資料輸出 `latest.date = 2026-12-09；2330 h52 有、l52 有、本益比 21.58、殖利率 1.04、mt 有；etfp/0050 日線 270 筆`。

## 四、瀏覽器實測（驗收 33～45）

- 伺服：8001 = 正式 `site/`（已套用），8002 = scratchpad `pg72/head_site/`（改前），都 `python3 -u -m http.server … --bind 127.0.0.1`。8000 沒有碰。
- 注意：8002 第一次開 `?r=72` 時，瀏覽器沿用了 SA 先前在同一來源（8002）快取的 `index.html`（載入 `app.js?v=c657f579`），量到的是改後結果；改用 `?r=pg72b` 重新載入後確認載入 `app.js?v=4b48b91e`、`help.js?v=6e078421`，以下改前數字都是重新載入後量的。8001 用 `?r=pg72a`，確認載入 `c657f579`、`7f0b4499`。
- 375、320 寬是模擬手機（Android UA）；跨 768 寬時重新載入。

### 4-1 個股頁連結（集合與個數；改前 8002 → 改後 8001）

| 頁 | 1024 | 375 | 320 |
|---|---|---|---|
| `#/stock/2330/k` | 3 → 9（＋`w52`×2、`pe`、`dy`、`mc`、`to`） | 3 → 9 | 3 → 9 |
| `#/stock/2330/fund` | 7 → 16（頁首 6＋三格 `pe`、`pb`、`dy`；`pe`、`dy` 各 2，R297） | 7 → 10（＋`pe`、`pb`、`dy`） | 7 → 10 |
| `#/stock/2330/chip` | 7 → 13（＋頁首 6） | 7 → 7 | 7 → 7 |
| `#/stock/0050/k` | 3 → 5（＋`w52`×2） | 3 → 5 | 3 → 5 |
| `#/stock/0050/chip` | 4 → 6（＋`w52`×2） | 4 → 4 | 4 → 4 |
| `#/stock/2881/k`、`/fund` | 同 2330（9、16） | 同 2330（9、10） | 同 2330（9、10） |
| `#/stock/1623/k`（未滿一年） | 3 → 9；`w52` 連結的小卡標題是「區間高」「區間低」 | 3 → 9 | 3 → 9 |

- 驗收 33～38：集合都與 PM 預期相同。`法人5日` 小卡、籌碼分頁 `法人…` 小卡的連結數都是 0；ETF 配息、成交額小卡 0。
- 每張小卡連結數 ≤ 1（`dup` 0）；新連結 `getClientRects().length` 都是 1；`scrollWidth` = 視窗寬（1024、375、320 全部頁面）。

### 4-2 點擊（驗收 39）

| 寬 | 操作 | 結果 |
|---|---|---|
| 320 淺色 | 0050「52週高」的「名詞說明 →」 | `#/help/w52`，`#help-w52` = `help-t on`，含「ETF 個股頁的 52 週高低用原始價」 |
| 375 | 2330「市值」 | `#/help/mc`，`#help-mc` = `help-t on` |
| 1024 | 2330 基本面三格「股價淨值比」 | `#/help/pb`，`#help-pb` = `help-t on` |

`#/help`、`#/help/w52`：「名詞說明 →」0 個（頁內 8 個 `#/help/…` 是組別導覽，改前改後相同）。

### 4-3 其他頁（驗收 40；1024 與 320 各比一次，8001 對 8002 完全相同）

`#/today/ov` `{alert, bias, dtr, mn, quad}`、`/flow` `{aetf, grp, inst, sx}`、`/credit` `{mt, pos}`、`/fut` `{basis, oi}`、`#/bubble` `{quad}`、`#/etf` 0、`#/etf/active` `{aetf}`、`#/etf/00981A` `{pm}`、`#/watch` 空自選 0／有自選（2330、0050、2881）`{nx}`、`#/rank/tv` `{tv}`、`#/rank/pe` `{pe}`、`#/rank/dy` `{dy}`、`#/rank/screen?tv=0.5&mc=100&lyr=1` `{ld, mc, tv}`、`#/compare/2330,0050/w` `{ixr}`、`#/tools/dt` 0、`#/help` 0 個「名詞說明 →」。

### 4-4 重複切換（驗收 41，1024）

`2330/k` → `fund` → `chip` → 上一頁 → 上一頁 → `0050/k` → 上一頁：每頁連結數 9、16、13、16、9、5、9，與 4-1 相同；每張小卡 ≤ 1 個。

### 4-5 手機高度（驗收 42，px）

| 頁 | 寬 | 改前（8002） | 改後（8001） | PM 預期 |
|---|---|---|---|---|
| `#/stock/2330/k` 頁首 | 320 | 259 | 295 | 295 |
| 同上 | 375 | 235 | 271 | 271 |
| 同上 | 1024 | 90 | 90 | 90 |
| `#/stock/2330/fund` 三格 | 320、375 | 172 | 190 | 190 |
| 同上 | 1024 | 122 | 122 | 122 |
| `#/stock/0050/k` 頁首 | 320 | 207 | 210 | 210 |
| 同上（參考） | 375 | 192 | 195 | — |
| `#/stock/2881/k` 頁首 | 320 | 235 | 271 | 271 |
| `#/stock/1623/k` 頁首（參考） | 320、375 | 265 | 301 | — |

全部與預期相同（差 0 px）。

### 4-6 淺深色 × 寬度（驗收 43）

- `#/stock/2330/k`、`#/stock/2330/fund`、`#/stock/0050/k` 在 1024／375／320 × 淺色／深色：`scrollWidth` = 視窗寬、新連結 `getClientRects().length` = 1、主控台錯誤 0。
- 連結顏色（class `muted small nw`）與既有卡片標題「名詞說明 →」相同：深色 `rgb(167, 167, 167)`、淺色 `rgb(95, 95, 95)`。
- 320 深色截圖目視：`週轉率`、`市值` 等小卡的「名詞說明 →」接在標題旁或換到下一行，沒有在字中間斷行。

### 4-7 效能（驗收 44）

`#/stock/2330/fund`（1024）連跑 5 次 `helpLinks()`：0.2、0.1、0.1、0.1、0 ms（上限參考 5 ms）；執行後連結數仍是 16（不累加）。

### 4-8 結束（驗收 45）

- 8001、8002 兩個來源 `localStorage.clear()`（結果 `[]`）；兩個分頁視窗重設 desktop＋light 後關閉。
- 停止 8001、8002 伺服；`lsof -iTCP:8001 -iTCP:8002 -sTCP:LISTEN` 無輸出。8000 仍是使用者的 `serve`（PID 4743），沒有碰。

## 五、偏離與待決

- 沒有偏離設計：diff 原樣套用，沒有手動修改。
- 沒有新的待決事項；下一個可用 D 編號仍是 **D473**。
- 記錄（不需決定）：8002 來源有 SA 留下的瀏覽器快取，QA 用 8002 量改前時要換一個新的 `?r=` 值並確認載入 `app.js?v=4b48b91e`。
