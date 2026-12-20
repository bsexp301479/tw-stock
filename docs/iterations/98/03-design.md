# 第 98 輪 SA：殖利率與營收年增的名詞說明設計

- 日期：2026-12-20；HEAD f4e50da；PM 兼 SA。
- 產出：`98/02-pm.md`、本檔、`98/03-design.diff`（31 檔，標準 `a/`、`b/` 路徑；專案根目錄 `git apply --check` 通過）。
- 試改在 scratchpad 副本（`rsync` 排除 `.env`、`_backups`、`_archive`、`logs`，保留 `.git` 供 diff），副本不連資料庫。
- 0 次外部請求、0 筆資料庫寫入；沒有讀 `.env`；專案內 0 行程式修改，只新增本輪 3 個文件；沒有 commit／push／stash／checkout／reset；不部署。

## 一、改動

| 檔案 | +/- | 內容 |
|---|---|---|
| `site/stock.js` | +1／−1 | `dvSumHTML` 括號「用去年的股利」→「用最近一個股利所屬年度的股利」 |
| `site/help.js` | +2／−2 | `dy`、`rev` 定義照 `02-pm.md` 二之一 |
| `site/index.html` | +2／−2 | `stock.js?v=a055c8bf` → **`3887b07a`**；`help.js?v=7a385fa2` → **`50d5e2e6`** |
| `README.md` | +2／−0 | 測試行（接在 `test_iter97` 之後）；「- 第 98 輪名詞說明文字：」段落（接在第 97 輪段落之後，第 97 輪段落不改字） |
| `tests/test_iter98.py` | +149 | 新測試 |
| 舊測試 27 檔 | +33／−32 | 見第四節 |

- 程式 5 行（`stock.js` 1、`help.js` 2、`index.html` 2）；測試 149＋33 行。
- `app.js`、`app.css`、`tools.js`、`compare.js` 不變；`index.html` `?v=` 仍 6 個。
- 不改匯出、不寫資料庫、不 backup。

## 二、新測試 `tests/test_iter98.py`

| 函式 | 內容 |
|---|---|
| `check_sum` | `test_iter97.PAREN` 等於新括號、`test_iter97.check_sum`（node 執行 `dvSumHTML` 7 組）通過；`stock.js` 新字 1 次、「用去年的股利」0 次 |
| `check_help` | node 取出 `HELP`：`dy`、`rev` 五欄逐字；`renderHelp('dy')`、`renderHelp('rev')` 畫出的 `help-t on` 區塊含新定義；`help.js` 新字 1 次、舊字 0 次；`app.js` 有 `月營收: 'rev'`；`test_iter45.check_data` 為空 |
| `test_case` | `test_iter96` 新 case 1 次、位置在空代號表 case 之後；`test_iter96.check_fetch` 通過；第 96 輪 QA 反證 M8（`not data.get("data") and any(`）下 `check_fetch` 失敗 |
| `check_files` | `stock.js?v=`、`help.js?v=` = sha1 前 8 碼且 ≠ 舊版號；`?v=` 6 個；README 測試行與段落位置、關鍵字 |
| `check_words` | 新句、README 第 98 輪行、`test_iter98`、`02-pm.md`、本檔禁用詞 0 |
| `check_data` | 2330 `fund.dy` 是數字、`dvy` 有 2026 年（只讀 `site/data`） |
| `test_contrast` | 反證 14 項：股利卡括號改回舊字、拿掉；`dy` 改回舊字、少指向股利卡的一句；`rev` 少負數分母、少重編、改回舊版、連結改掉；`test_iter96` 少新 case；`stock.js`／`help.js` 版號沒更新；README 少測試行、少一段、少「不改匯出」 |

## 三、副本驗證

- 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → **0 FAIL**（96 檔，含 `test_iter98`；反證 14 項都擋下）。
- 只改 `help.js`、還沒改 `test_iter45:30` 時，`test_iter45`、`47`、`57`、`72`、`73`、`94` 共 6 檔失敗（都經 `test_iter45.check_data` 的 `_want` 逐字比對各輪 `02-pm.md`），因此多 1 行（D771）。
- `git apply --check docs/iterations/98/03-design.diff`（專案根目錄）：通過；沒有真的 apply。
- 8001（副本 `site/`，自己記下的 PID 啟動，結束前 `ps -p` 確認是 `http.server 8001` 再 `kill`；8001、8002 已沒有在聽；8000、8003 沒用；10721 沒動）：
  - 2330：`stock.js?v=3887b07a`、`help.js?v=50d5e2e6`；股利卡「近一年現金股利合計 26 元（4 次），以收盤計算 1.22%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用最近一個股利所屬年度的股利）」；頁首殖利率 1.04% 不變。
  - 9933：「近一年有除權息的官方表沒有拆開現金與配股，不計算現金股利合計」，沒有括號；6016：「…；期間有配股或其他股本變動，每股基準不同，不計算比率」，沒有括號；0056：沒有這一行。
  - `#/help/dy`、`#/help/rev`：區塊展開（`help-t on`），文字與 `02-pm.md` 二之一相同；2330 月營收卡標題「名詞說明 →」連到 `#/help/rev`。
  - 桌機 1024：`scrollWidth` 1024；手機 375＋深色：股利卡、`#/help/dy`、`#/help/rev` 的 `scrollWidth` 都是 375（不橫捲），股利卡那一行約 3 行高（54 px）；主控台 0 錯誤。
  - 瀏覽器第一次載入用了快取的舊 `index.html`（舊版號），加查詢字串重新載入後是新版號；正式上線由 `?v=` 處理 js 快取，`index.html` 本身的快取和以前各輪相同。
  - 結束：localStorage、sessionStorage 0／0；視窗回 desktop＋light；分頁已關。

## 四、舊測試逐行對照（27 檔 33 行：改 32 行＋插入 1 行；分析師估 32 行，多 1 行見 D771）

| 檔案:行 | 原內容（節錄） | 改為 | 原因 |
|---|---|---|---|
| `test_iter45:30` | `_want` 對照表 | 加 `dy` 到取代清單、加 `(98, "dy|rev")`、基準列改 `n.get(代號, 原列)`、註解補第 98 輪 | 名詞和各輪 `02-pm.md` 逐字比對（**分析師沒列到**，D771） |
| `test_iter48:301` | `help.js?v=7a385fa2` | `50d5e2e6` | 版號字面鎖 |
| `test_iter48:359` | 反證字串含 `help.js?v=7a385fa2` | 同上 | 同上 |
| `test_iter49:261` | `help.js?v=7a385fa2` | 同上 | 同上 |
| `test_iter50:376` | 同上 | 同上 | 同上 |
| `test_iter51:501` | 同上 | 同上 | 同上 |
| `test_iter52:509` | 同上 | 同上 | 同上 |
| `test_iter53:531` | 同上 | 同上 | 同上 |
| `test_iter54:408` | 同上 | 同上 | 同上 |
| `test_iter56:261` | `("stock.js", "a055c8bf")` | `"3887b07a"` | 同上 |
| `test_iter56:262` | `("help.js", "7a385fa2")` | `"50d5e2e6"` | 同上 |
| `test_iter57:139` | `OTHER_V` 的 `stock.js` | 換 | 同上 |
| `test_iter60:190` | `stock.js`、`help.js` | 兩個都換 | 同上 |
| `test_iter61:279` | `help.js` | 換 | 同上 |
| `test_iter63:240` | `help.js?v=` | 換 | 同上 |
| `test_iter64:173` | `stock.js?v=`、`help.js?v=` | 兩個都換 | 同上 |
| `test_iter65:247` | `stock.js?v=`、`help.js?v=`（同行 `app.js?v=` 不變） | 兩個都換 | 同上 |
| `test_iter66:21` | `KEEP_V` `help.js` | 換 | 同上 |
| `test_iter67:21` | `KEEP_V` `stock.js`、`help.js` | 兩個都換 | 同上 |
| `test_iter68:22` | 同上 | 同上 | 同上 |
| `test_iter70:27` | `KEEP_V` `stock.js` | 換 | 同上 |
| `test_iter71:25` | `KEEP_V` `stock.js`、`help.js` | 兩個都換 | 同上 |
| `test_iter72:29` | 同上 | 同上 | 同上 |
| `test_iter73:28` | 同上 | 同上 | 同上 |
| `test_iter91:301` | `help.js?v=7a385fa2` | 換 | 同上 |
| `test_iter83:309`、`:312`、`:313`、`:316`、`:334` | 預期字串「…用去年的股利）」 | 「…用最近一個股利所屬年度的股利）」 | 括號改字 |
| `test_iter96:95`（插入） | — | `([{"fields": EXQ["fields"], "data": []}, other], "", ([], [])),` | Q96-7（D767） |
| `test_iter97:31` | `PAREN` 常數 | 新括號 | 括號改字 |
| `test_iter97:97` | `check_files` 檢查 README 第 97 輪段落含 `PAREN` | 改成舊括號字面 | README 第 97 輪段落不改字 |

- 版號 24 行：`stock.js` 11 行（`56:261`、`57:139`、`60:190`、`64:173`、`65:247`、`67:21`、`68:22`、`70:27`、`71:25`、`72:29`、`73:28`）、`help.js` 21 行，其中 8 行兩個都有（`60:190`、`64:173`、`65:247`、`67:21`、`68:22`、`71:25`、`72:29`、`73:28`）；只有 `stock.js` 3 行（`56:261`、`57:139`、`70:27`），只有 `help.js` 13 行。和分析師 3-3 相同。
- 合計：45 1＋版號 24＋`83` 5＋`96` 1＋`97` 2 = **33 行**（分析師 32 行＋`test_iter45:30`）。
- 不受影響（已確認）：`test_iter97:128` 反證用的「上方「殖利率」是官方值」仍在；`test_iter57:140`（`help.js` 陣列前後）；`test_iter70／73／94` 的 `help.js` 版號是動態或反向檢查；`test_iter23` 版號動態。

## 五、上線步驟（PG：只改網站；不匯出、不 backup、0 請求、0 寫入）

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑；`git status` 只有 `docs/iterations/README.md`（主流程）與 `docs/iterations/98/`。
2. `git apply --check docs/iterations/98/03-design.diff && git apply docs/iterations/98/03-design.diff`。
3. 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 0 FAIL（96 檔）。
4. 版號核對：`stock.js` sha1 前 8 碼 = `3887b07a`、`help.js` = `50d5e2e6`，和 `site/index.html` 相同。
5. 8001 畫面（自己記 PID、結束清場）：2330 股利卡括號新字、`#/help/dy`、`#/help/rev`、375 寬不橫捲。
6. 不部署 Cloudflare（D770）。

## 六、待決

- **D771**（見 `02-pm.md` 第五節）：舊測試多 1 行 `test_iter45:30`，共 33 行；**A 傾向**同意。
- 下一個可用編號：D772。
