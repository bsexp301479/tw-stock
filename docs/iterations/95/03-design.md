# 第 95 輪｜SA：月營收億的負數、0 與極小值，選股連續有現金股利名詞連結

- 撰寫日期：2026-12-20（日）；HEAD `88dbff4`；輸入 `95/01-analyst.md`、`95/02-pm.md`（本輪 PM 兼 SA）。
- 產出：本檔、`03-design.diff`（標準 `a/`、`b/` 路徑；在專案根目錄 `git apply --check` 通過）。
- 守則：0 次外部請求、0 筆資料庫寫入、沒有讀 `.env`；試改都在 scratchpad 副本（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`，副本不連資料庫）；沒有 git 寫入、沒有部署。8001 以自己記下的 PID 16870 從副本 `site/` 啟動、看完 `kill`，`lsof` 確認 8001、8002 沒有在聽；8000、8003、10721 沒動；瀏覽器結束清 localStorage、sessionStorage（0／0），視窗回 desktop＋light，分頁已關。

---

## 一、改動說明

| 檔案 | 行數（+/−） | 內容 |
|---|---|---|
| `site/stock.js` | +2／−1 | `renderRevenue` 的 `amt` 改兩行：前面依序接 `null → '--'`、負數（−500 < 值 < 0 → `'> -0.01'`，其餘 `'-' + amt(-v)`）、`0 → '0'`、`0 < 值 < 500 → '< 0.01'`；第二行保留第 94 輪 `fmt(v / 1e5, v >= 9995e3 ? 0 : v >= 99500 ? 1 : 2)` 原字（D739） |
| `site/app.js` | +1／−1 | `SCR_HELP` 第 3 行行尾加 ` dvs: 'dvs',`（D734、R478） |
| `site/index.html` | +2／−2 | 版號 |
| `README.md` | +2 | 測試行、「第 95 輪網站小項：」一段 |
| `tests/test_iter95.py` | +158 | 新測試（5 個 test，反證 17 項） |
| 舊測試 16 檔 | +23／−23 | 第三節逐行 |

- 程式合計 +5／−4（不含 README、測試）；新測試 158 行。都在每輪上限內。
- 新的 `amt`：

```js
  const amt = v => v == null ? '--' : v < 0 ? (v > -500 ? '> -0.01' : '-' + amt(-v)) : v === 0 ? '0' : v < 500 ? '< 0.01'   // 第 95 輪 R476、R477：…
    : fmt(v / 1e5, v >= 9995e3 ? 0 : v >= 99500 ? 1 : 2);   // 千元 → 億；第 94 輪 R475：…
```

- `-0`：`-0 < 0` 為 false、`-0 === 0` 為 true，寫「0」。`'-' + amt(-v)` 和 `fmt(v / 1e5, …)` 的負數字串相同（`toLocaleString('zh-TW')` 負號為半形 `-`），全站逐格核對一致。

## 二、版號

| 檔案 | 改前 | 改後（sha1 前 8 碼） |
|---|---|---|
| `app.js` | `e7e7159f` | `26f05be8` |
| `stock.js` | `cf845cdb` | `95635b7f` |

- 其他（`app.css` `78787623`、`tools.js` `0a050889`、`help.js` `7a385fa2`、`compare.js` `2c6932ed`）不變。
- `test_iter63` `renderRevenue` 函式雜湊：`7b87c68bf2b1` → `a0614abee7fc`。

## 三、舊測試逐行對照（實際 23 行，+23／−23；D735 同意範圍內，Q95-9）

| # | 檔案:行 | 改前 → 改後 | 原因 |
|---|---|---|---|
| 1 | `test_iter56:261` | `stock.js` `cf845cdb` → `95635b7f` | 版號鎖 |
| 2 | `test_iter57:139` | `app.js` `e7e7159f` → `26f05be8`、`stock.js` `cf845cdb` → `95635b7f`（同一行） | 版號鎖 |
| 3 | `test_iter60:190` | `stock.js` 版號 | 版號鎖 |
| 4 | `test_iter61:279` | `app.js` 版號 | 版號鎖 |
| 5 | `test_iter63:41` | `HASH_JS` `"renderRevenue": "7b87c68bf2b1"` → `"a0614abee7fc"` | 函式雜湊（`test_iter75` 經 `T63.check_src` 連帶通過） |
| 6 | `test_iter63:239` | `app.js` 版號 | 版號鎖 |
| 7 | `test_iter64:173` | `stock.js` 版號 | 版號鎖 |
| 8 | `test_iter65:247` | `app.js`、`stock.js` 版號（同一行） | 版號鎖 |
| 9 | `test_iter67:21` | `KEEP_V` `stock.js` | 版號鎖 |
| 10 | `test_iter68:22` | `KEEP_V` `stock.js` | 版號鎖 |
| 11 | `test_iter68:34` | `SC` 行尾 `"dvr": "exd",` → `"dvr": "exd", "dvs": "dvs",` | 對照表多 `dvs`（順序同 `SCR_HELP`；`test_iter70`、`72`、`73` 用 `T68.SC` 連帶） |
| 12 | `test_iter68:36` | `NO_SC = {"mk", "xn", "cg", "cl", "dvs"}` → `{"mk", "xn", "cg", "cl"}` | `dvs` 有對照了 |
| 13 | `test_iter70:27` | `KEEP_V` `stock.js` | 版號鎖 |
| 14 | `test_iter70:141` | `len(sc) == 65` → `66` | `SCR_HELP` 多 1 個 |
| 15 | `test_iter71:25` | `KEEP_V` `stock.js` | 版號鎖 |
| 16 | `test_iter72:29` | `KEEP_V` `stock.js` | 版號鎖 |
| 17 | `test_iter73:28` | `KEEP_V` `stock.js` | 版號鎖 |
| 18 | `test_iter73:102` | `len(sc) == 65` → `66` | `SCR_HELP` 多 1 個 |
| 19 | `test_iter91:301` | `app.js` 版號 | 版號鎖 |
| 20 | `test_iter92:126` | `"dvs" not in _grab(app, "SCR_HELP")` → `"dvs: 'dvs'" in _grab(app, "SCR_HELP")` | 反向鎖改正向 |
| 21 | `test_iter92:209` | 反證 `("加名詞連結", …, "dvk: 'exd', ", "dvk: 'exd', dvs: 'exd', ")` → `("名詞連結連錯", …, " dvs: 'dvs',", " dvs: 'exd',")` | 原反證在新程式下不會失敗（`dvs: 'dvs'` 仍在），改成「連錯詞條」 |
| 22 | `test_iter94:34` | `AMT` 常數改為新的兩行 `amt`（行尾註記「第 95 輪 F95-1 改寫 amt」） | `check_amt` 逐字比對 |
| 23 | `test_iter94:77` | `AMT_OUT` 前兩個 `"0.00", "0.00"` → `"0", "< 0.01"`（輸入 0、499） | R477 |

- 沒改：`test_iter94:166`、`:167` 反證（D739 保留原字，被替換字串仍存在且反證仍有效）；`test_iter72:38`、`test_iter73:33～34`（第 4 行沒動）。
- 分析師估 21 行，實際 23 行；差異見 `02-pm.md` Q95-9。

## 四、驗證（scratchpad 副本）

- `git apply --check 03-design.diff`（專案根目錄）：通過。
- 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f …; done` → **0 FAIL**（改前副本也是 0 FAIL）。
- `test_iter95`：全站不同的營收值 66,986 個（負數 102、0 < |值| < 500 千元 274、含 0）都符合規則；反證 17 項都被擋下。

### 全站逐格比較（node，改前 `amt` 對改後 `amt`）

1. 全部月份（2,005 檔、70,901 格）：變動 **942 格** ＝ 正數極小 634＋營收 0 249＋負數極小 4＋負數位數改變 55；正數 ≥ 500 千元 **0 格**變動。負數共 102 格，其中 −1 億 < 值 ≤ −500 千元的 47 格仍 2 位，字串不變。
2. 畫面實際會出現的格子（近 36 個月表 12 列＋今年 vs 去年表兩欄＋累計句與累計列各 2 格）：共 75,545 格，變動 **940 格**、71 檔：

| 類型 | 格數 | 例 |
|---|---|---|
| 正數極小（表） | 618 | 1418 2026/03「0.00 → < 0.01」 |
| 營收 0（表） | 236 | 1438 2025/01「0.00 → 0」 |
| 負數位數（表） | 68 | 2867 2026/03「-19.97 → -20.0」、2881 2025/04「-120.96 → -121」 |
| 負數極小（表） | 6 | 2505 2026/01「-0.00 → > -0.01」 |
| 正數極小（累計） | 6 | 6198 2026 累計「0.00 → < 0.01」 |
| 營收 0（累計） | 4 | 6945 2026 累計「0.00 → 0」 |
| 負數位數（累計） | 2 | 6901 2025 累計「-11.81 → -11.8」 |
| 其他 | **0** | — |

### 8001 畫面（副本 `site/`）

- 6016：今年欄「-13.3、-10.9、6.7、27.3、-20.2」；2881：2025 欄 4 月「-121」，近月正數「147、124…」不變；6467：「11 月 0｜< 0.01｜-100.00%」、「10 月 < 0.01｜0」；6945：整欄「0」、上方句「累計 0 億，去年同期 0 億，--」；1418、6198：「< 0.01」，6198 上方句「累計 < 0.01 億」；2330、4565 不變；近 36 個月表同。
- 選股 `#/rank/screen?dvs=3`：「名詞說明：除權息年度、連續有現金股利年數」，點擊到 `#/help/dvs`；`?dvk=1&dvs=5` 兩個連結依序；`?to=1` 不受影響。
- 桌機 1024（light）、手機 375（dark）：`scrollWidth` 等於視窗寬、不橫捲；`< 0.01` 不換行；頁面沒有 `NaN`／`undefined`；主控台錯誤 0 則；伺服器紀錄沒有 4xx／5xx（`favicon.ico` 以外）。

## 五、PG 步驟（只改網站：不匯出、不 backup）

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑。
2. 專案根目錄 `git apply --check docs/iterations/95/03-design.diff` → `git apply docs/iterations/95/03-design.diff`。
3. 全部測試 `for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 0 FAIL；另跑 `python3 -u tests/test_iter95.py` 看輸出。
4. 版號核對：`shasum site/app.js site/stock.js | cut -c1-8` 等於 `26f05be8`、`95635b7f`，且和 `site/index.html` 相同。
5. 畫面：8001／8002 從 `site/` 靜態伺服（自己記 PID），看 `#/stock/6016/fund`、`#/stock/6467/fund`、`#/stock/6945/fund`、`#/stock/2330/fund`、`#/rank/screen?dvs=3`（桌機、手機 375、深色），主控台無錯誤；結束 `kill` 自己的 PID、清 localStorage／sessionStorage、視窗回 desktop＋light、關分頁。
6. 不跑 export、不 backup、不部署。

## 六、待決

- D738、D739 已照 A 傾向決定（見 `02-pm.md` 第四節）；本輪沒有其他待決。

## 決定（2026-12-20，使用者授權照預設）
- D738、D739＝A；舊測試 23 行。
