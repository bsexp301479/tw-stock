# 第 97 輪 SA：說明文字三句的設計

- 日期：2026-12-20；HEAD 9bda75a；PM 兼 SA。
- 產出：本檔、`97/03-design.diff`（18 檔，標準 `a/`、`b/` 路徑，`git apply --check` 通過）。
- 試改在 scratchpad 副本（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`），副本不連資料庫。
- 0 次外部請求、0 筆資料庫寫入；沒有讀 `.env`；沒有 commit／push／stash／checkout／reset；不部署。

## 一、改動

| 檔案 | +/- | 內容 |
|---|---|---|
| `site/stock.js` | +4／−3 | `dvSumHTML` 有比率分支加括號（1 行）；`dvyHTML` `full` 在「今年只算到資料日。」前加 1 行（`${k}`、`${etf ? '單位' : '股'}`）；`renderRevenue` 近 36 個月小字句尾、`renderRevenueYoY` `noteHTML` 全文句尾各加年增句（各改 1 行） |
| `site/index.html` | +1／−1 | `stock.js?v=95635b7f` → `stock.js?v=a055c8bf` |
| `README.md` | +2／−0 | 測試行（接在 `test_iter96` 之後）；「- 第 97 輪網站說明文字：」段落（接在第 95 輪段落之後；第 96 輪只改收集，沒有段落） |
| `tests/test_iter97.py` | +158 | 新測試 |
| 舊測試 13 檔 | +19／−19 | 見第四節 |

- 程式 5 行（遠低於約 770 行上限）；測試 158＋19 行。
- 年增句兩處各寫一次字面（D758）；放在「今年 vs 去年」全文句尾（D757）；近 36 個月維持固定小字（D760）。
- 版號：`stock.js` sha1 前 8 碼 **a055c8bf**；`app.js`、`help.js`、`app.css`、`tools.js`、`compare.js` 不變；`index.html` `?v=` 仍 6 個。

## 二、新測試 `tests/test_iter97.py`

| 函式 | 內容 |
|---|---|
| `check_sum` | node 執行 `dvSumHTML` 7 組：兩組有比率（有括號）、股本變動、沒有收盤（`undefined`、`0`）、官方表沒拆開、近一年沒有股利；`PAREN` 在 `stock.js` 只出現 1 次；插入行仍有 `!E`（ETF 不顯示） |
| `check_dvy` | 股票／ETF 句子各接在「今年只算到資料日。」之前（`test_iter90.FULL`）；`dvyHTML` 只有 1 處「小數 4 位」、`divHTML` 沒有；`test_iter90.check_card` 以 node 比對全文 |
| `check_rev` | 年增句在 `stock.js` 共 2 次；近 36 個月小字句尾；node 執行 `renderRevenueYoY`（去年負數、去年 0 兩組）全文句尾有一次、在 `<details>` 裡、既有句子逐字相連 |
| `check_files` | `stock.js?v=` = 新 sha1 ≠ 舊版號、`?v=` 6 個；README 測試行、段落位置與關鍵字 |
| `check_words` | 網站新句、README 第 97 輪行、`test_iter97`、`97/02-pm.md`、`03-design.md` 禁用詞 0 |
| `check_data` | 2330 `dvy` 有 `[2024, 14.9993]`、`dv` 有 6.000035（例子是真實數字） |
| `test_contrast` | 反證 19 項：括號沒加、不計算比率也加、沒有收盤也加、括號改字、ETF 也顯示；歷年股利少一句、ETF 也寫每股、ETF 也寫現金股利、寫成 2 位、放在今年只算之後、股利與填息卡也加；今年 vs 去年少一句、近 36 個月少一句、句子改字、插在月增之前；版號沒更新、README 少測試行、少一段、少「不改匯出」 |

## 三、副本驗證

- `git apply --check 97/03-design.diff`（專案）：通過。
- 副本全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → **0 FAIL**（95 檔，含 `test_iter97`；反證 19 項都擋下）。
- 8001（副本 `site/`，自己記下的 PID 啟動，結束 `ps -p` 確認後 `kill`；8001、8002 已沒有在聽；8000、8003 沒用；10721 沒動）：
  - 2330：`stock.js?v=a055c8bf`；股利卡「…以收盤計算 1.22%（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用去年的股利）」；歷年股利全文「現金股利照…每股金額…14.9993 這類數字。今年只算到資料日。…」；今年 vs 去年全文句尾有年增句。
  - 0056：沒有近一年合計那一行；歷年配息全文「配息照…每單位金額…」。
  - 9933：「近一年有除權息的官方表沒有拆開現金與配股…」不變、沒有括號。
  - 6016：「…；期間有配股或其他股本變動，每股基準不同，不計算比率」不變；年增 +2,150.90% 等大數字的月份；切到近 36 個月，小字句尾有年增句。
  - 桌機 1024、手機 375＋深色：`scrollWidth` = 視窗寬（不橫捲，說明全部展開也一樣）；375 寬股利卡那一行約 3 行；主控台 0 錯誤。
  - 結束：localStorage、sessionStorage 0／0；視窗回 desktop＋light；分頁已關。

## 四、舊測試逐行對照（共 13 檔 19 行，+19／−19；D759 待確認，A 傾向同意）

| 檔案:行 | 原內容（節錄） | 改為 | 原因 |
|---|---|---|---|
| `test_iter56:261` | `("stock.js", "95635b7f")` | `"a055c8bf"` | 版號字面鎖 |
| `test_iter57:139` | `OTHER_V` 的 `("stock.js", "95635b7f")` | 同上 | 同上 |
| `test_iter60:190` | `("stock.js", "95635b7f")` | 同上 | 同上 |
| `test_iter64:173` | `"stock.js?v=95635b7f"` | `"stock.js?v=a055c8bf"` | 同上 |
| `test_iter65:247` | `"stock.js?v=95635b7f"`（同行 `app.js?v=` 不變） | 同上 | 同上 |
| `test_iter67:21` | `KEEP_V` `"stock.js": "95635b7f"` | `"a055c8bf"` | 同上 |
| `test_iter68:22` | 同上 | 同上 | 同上 |
| `test_iter70:27` | 同上 | 同上 | 同上 |
| `test_iter71:25` | 同上 | 同上 | 同上 |
| `test_iter72:29` | 同上 | 同上 | 同上 |
| `test_iter73:28` | 同上 | 同上 | 同上 |
| `test_iter63:41` | `HASH_JS` `"renderRevenue": "a0614abee7fc"` | `"993305fe638c"` | 近 36 個月小字在 `renderRevenue` 內，函式雜湊改變（`test_iter75` 也經 `T63.check_src` 用到） |
| `test_iter83:309` | `…以收盤計算 1.29%"` | 後加括號句 | 預期字串 |
| `test_iter83:312` | `…以收盤計算 2.00%"` | 同上 | 同上 |
| `test_iter83:313` | 同上 | 同上 | 同上 |
| `test_iter83:316` | `…以收盤計算 3.82%"` | 同上 | 同上 |
| `test_iter83:334` | `put` 預期 `…以收盤計算 2.00%"` | 同上 | 同上 |
| `test_iter90:116` | `FULL[False]` `"今年只算到資料日。…` | 前加股票版句子 | 預期全文 |
| `test_iter90:119` | `FULL[True]` `…不等於獲利。今年只算到資料日。…` | 中間加 ETF 版句子 | 同上 |

- 分析師估 9 行（第四節），實際 19 行：多出 `stock.js` 版號 9 行（分析師 grep `stock.js?v=95635b7f` 整串，漏了分成 `("stock.js", "95635b7f")` 的寫法）與 `test_iter63:41` 雜湊 1 行。
- 不受影響（已確認）：`test_iter84:64`、`:193`、`test_iter86:129`、`test_iter87:41`（句子放句尾）；`test_iter90:277` 反證（「今年只算到資料日。」仍在）；`test_iter59`、`61`、`63:343`、`75`、`78`、`88`、`90:188`、`95` 的版號是動態或反向檢查。
- 若使用者不同意 19 行：只要改 `stock.js` 就至少 11 行版號鎖；可再拿掉近 36 個月那一句省 `test_iter63:41` 1 行（18 行），仍超過 15 行。

## 五、PG 步驟（只改網站；不匯出、不 backup、0 請求、0 寫入）

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑；`git status` 只有 `docs/iterations/README.md`（主流程）與 `docs/iterations/97/`。
2. `git apply --check docs/iterations/97/03-design.diff && git apply docs/iterations/97/03-design.diff`。
3. 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 0 FAIL（95 檔）。
4. 版號核對：`python3 -c "import hashlib;print(hashlib.sha1(open('site/stock.js','rb').read()).hexdigest()[:8])"` = `a055c8bf` = `site/index.html` 的 `stock.js?v=`。
5. 8001 畫面（自己記 PID、結束清場）：2330 股利卡括號與歷年股利全文、0056 歷年配息全文、6016 今年 vs 去年與近 36 個月說明；375 寬不橫捲。
6. 不匯出、不部署（D756）。

## 決定（2026-12-20，使用者授權各子代理照預設）
- D757、D758、D760＝A。
- D759＝A：舊測試 19 行（13 檔，全為版號、雜湊與預期字串）照預設同意；超過 SA 自訂的 15 行門檻，於本輪結束回報使用者。
