# 第 73 輪｜Programmer：套用 `03-design.diff`（選股「排除」條件補詞條 Q70-2）

- 日期：2026-12-09（三），台北時間；HEAD = 99c0f0b，套用前工作目錄只有 `docs/iterations/73/` 未追蹤。
- 輸入：`73/01-analyst.md`、`73/02-pm.md`、`73/03-design.md`、`73/03-design.diff`。
- 守則：0 個外部請求、沒有連資料庫、沒有 `collect`／`history`／`catchup`／`export`／`backup`／`setup-db`、沒有讀 `.env`；沒有 git commit／push／stash／checkout／reset（只 `git apply`）；只用 8001，8000 沒有碰。

## 一、套用

| 步驟 | 結果 |
|---|---|
| `pgrep -fl twstock`（套用前、套用時各 1 次） | 只有 4743 `python -m twstock serve`（使用者 8000） |
| `git apply --check docs/iterations/73/03-design.diff` | 通過 |
| `git apply docs/iterations/73/03-design.diff` | 成功，沒有手動修改 |

`git diff --numstat`（＋／−）：

| 檔案 | ＋／− |
|---|---|
| `site/app.js` | 1／1 |
| `site/help.js` | 2／0 |
| `site/index.html` | 2／2 |
| `README.md` | 2／0 |
| `docs/iterations/README.md` | 1／0 |
| 舊測試 22 檔（`test_iter45` 3、`47` 1、`48` 2、`49`～`54` 各 1、`56` 1、`57` 3、`60` 1、`61` 1、`63` 2、`64`～`67` 各 1、`68` 3、`70` 4、`71` 1、`72` 4） | 36／36 |
| 新檔 `tests/test_iter73.py` | 未追蹤（245 行） |

- 與 `03-design.md` 第一節、第三節相同；`twstock/`、`stock.js`、`compare.js`、`tools.js`、`app.css`、`site/data/`、`docs/dblayout.md` 0 變更。

## 二、驗證

| 項目 | 結果 |
|---|---|
| sha1 前 8 碼 | `site/app.js` = `acb1e66a`、`site/help.js` = `f47f5f6c`，與 `index.html` 的 `?v=` 相同；其他 4 個（`app.css` d1508f41、`stock.js` 049b4b33、`tools.js` 0a050889、`compare.js` 4e7e7d19）不變 |
| `node --check site/app.js`、`site/help.js` | 通過 |
| 全部測試（`DB_SERVER=127.0.0.1,9`，`test_iter01`～`test_iter73` 共 73 檔） | **0 FAIL** |
| `test_iter73` | 4 個 test OK；反證 43 項都被擋下；`screen.d = 2026-12-09；cap = 1 的 24 檔；mnt 含 O 或 X 的 66 檔；mnt 非空的上櫃 0 檔` |

## 三、瀏覽器實測（8001，`python3 -u -m http.server 8001 --bind 127.0.0.1`，從 `site/`）

- 改前：套用前先起 8001、`?r=73a`，`document.scripts` 為 `app.js?v=c657f579`、`help.js?v=7f0b4499`，清 `localStorage` 後記錄驗收 38 的連結集合。
- 改後：同一個 8001（`site/` 已套用）、新的 `?r=73b`，`document.scripts` 為 `app.js?v=acb1e66a`、`help.js?v=f47f5f6c`；每組先 `localStorage.clear()` 再進 `#/rank/screen`（網址自動變成 `?xd=1&xn=1&xc=1&o=tv`）。

### 3-1 驗收 32、33、39（6 組）

| 寬 × 色 | 預設「名詞說明：」 | 高 | 驗收 33 組合（`pe=15&dy=5&xd=1&xn=1&xc=1&xm=1`） | 高 | `#/help/cchg` | `scrollWidth` | 連結顏色 |
|---|---|---|---|---|---|---|---|
| 1024 淺 | 處置股、注意股　股本變動 | 18 | 本益比　殖利率　處置股、注意股　股本變動　停資、停券 | 18 | `help-t on`，55 條 | 1024 | `rgb(40, 109, 191)` |
| 1024 深 | 同上 | 18 | 同上 | 18 | 同上 | 1024 | `rgb(72, 139, 217)` |
| 375 淺 | 同上 | 18 | 同上 | 36 | 同上 | 375 | `rgb(40, 109, 191)` |
| 375 深 | 同上 | 18 | 同上 | 36 | 同上 | 375 | `rgb(72, 139, 217)` |
| 320 淺 | 同上 | 18 | 同上 | 36 | 同上 | 320 | `rgb(40, 109, 191)` |
| 320 深 | 同上 | 18 | 同上 | 36 | 同上 | 320 | `rgb(72, 139, 217)` |

- 同一行內新舊連結顏色只有一種（新連結 = 既有「處置股、注意股」連結顏色）；375／320 的 36 = D476 接受的 +18。
- 主控台錯誤 0 筆。

### 3-2 驗收 34～38

| 驗收 | 結果 |
|---|---|
| 34 | 1024 深色 `#/rank/screen?xd=1&xn=1&xm=1&o=tv`：「名詞說明：處置股、注意股　停資、停券」，連結 `#/help/alert`、`#/help/mstop`；不勾本益比時 0 個「股本變動」標籤。再加 `pe=15`：一行變「本益比　處置股、注意股　停資、停券」，100 列中 1808 名稱旁有「股本變動」標籤（`CAP_TAG`、`screenTable` 本輪 0 行變更，行為同改前） |
| 35 | 320 淺色點「股本變動」→ `#/help/cchg`，`#help-cchg` = `help-t on`；1024 深色點「停資、停券」→ `#/help/mstop`，`#help-mstop` = `help-t on` |
| 36 | `#/help`：`.help-t` 55 個；h2 為頁標題＋8 組（資金流、價量與技術、信用交易、籌碼、基本面、股利、期貨、ETF）；`sbl` 下一條 `mstop`，且 `mstop` 是信用交易組最後一條（之後沒有同組元素）；`band` → `cchg` → `eps`；頁內 0 個「名詞說明 →」；`scrollWidth` 1024 |
| 37 | 320 寬：`mstop` 248 px、`cchg` 227 px；全頁最高為 `mstop`、`roe`、`mn` 同為 248 px（沒有超過現有最高） |
| 38 | 11 頁連結集合（`a[href*="#/help"]` 數量與去重集合）改前改後**完全相同**：`#/today/ov` 5、`#/rank/pe` 1、`#/rank/dy` 1、`#/rank/tv` 1、`#/stock/2330/k` 9、`#/stock/2330/fund` 16、`#/stock/2330/chip` 13、`#/stock/0050/k` 5、`#/compare/2330,0050/w` 1、`#/watch` 0（清空自選）、`#/tools/dt` 0。只有 `#/rank/screen` 預設從 `alert` 變 `alert`、`cchg`（本輪預期） |

### 3-3 結束（驗收 40）

- 8001 來源 `localStorage.clear()`（長度 0）；視窗重設 desktop＋light；分頁關閉；`pkill` 後 `lsof -iTCP:8001 -iTCP:8002 -sTCP:LISTEN` 無輸出；8000 仍是使用者的 serve（PID 4743），沒有碰。

## 四、偏離與待決事項

- 沒有偏離設計：diff 原樣套用，沒有任何手動修改；沒有二之六以外的舊測試改動。
- 本輪 PG 沒有新增需要使用者決定的事項；下一個可用 D 編號仍為 **D480**。

## 五、git status（套用後）

- 修改：`README.md`、`docs/iterations/README.md`、`site/app.js`、`site/help.js`、`site/index.html`、`tests/test_iter45/47/48/49/50/51/52/53/54/56/57/60/61/63/64/65/66/67/68/70/71/72.py`（22 檔）。
- 未追蹤：`docs/iterations/73/`、`tests/test_iter73.py`。
