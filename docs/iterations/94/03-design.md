# 第 94 輪｜SA：主動 ETF 個股頁淨值卡（R472、R473）、名詞 2 條（R474）、月營收億的小數位（R475）

- 依 `94/02-pm.md`（同一人兼任 PM、SA；D725～D728 已照 A 傾向決定），底稿 HEAD `71df5ef`（`docs/iterations/README.md` 有主流程的未 commit 修改，diff 沒有碰它）。
- 產出：本文件與 `94/03-design.diff`（30 個檔案：網站 3、README 1、舊測試 25、新測試 1）。專案只新增 `02-pm.md`、`03-design.md`、`03-design.diff`，沒有套用。
- 0 次外部請求、0 筆資料庫寫入（也沒有連資料庫）；沒有讀 `.env`；沒有 commit／push／stash／checkout／reset；沒有部署。試改在 `/private/tmp/claude-501/s/952825342630/scratchpad/sa94/proj/`（rsync 副本＋暫時 git，只用來產生 diff）。

## 一、改動說明

### `site/stock.js`（+5／-1，sha1 `cf845cdb`）

1. `renderStock`：第 84 輪 F82-6 那一行之後、`kvCards` 之前加 4 行（1 行註解）：

```js
  const NV = E && App.latest.holdings?.[code] ? (await getJSON(`data/etfs/${code}.json`).catch(() => null))?.sum : null;
  if (NV?.nu > 0) mtCards.push(['每單位淨值', fmt(NV.nu, 2) + ' 元', '', !NV.d ? '' : NV.pm == null ? md(NV.d) + ' 淨值'
    : `${md(NV.d)} 收盤 ${fmt(NV.pc, 2)}，${NV.pm > 0 ? '溢價' : NV.pm < 0 ? '折價' : '折溢價'} ${fmt(Math.abs(NV.pm), 2)}%`]);
```

   - `renderStock` 本來就是 `async`；`getJSON` 失敗用 `.catch(() => null)` 接住，不影響頁面其他部分。
   - 說明行和持股頁 `renderHoldings` 的淨值卡同一寫法（持股日、持股日收盤、折價／溢價／折溢價）。
   - `etfCards` 沒動（`test_iter42` 逐字鎖照舊）；`kvCards` 的 `...mtCards` 自動帶到新卡，寬螢幕頁首、手機走勢分頁都看得到。
2. `renderRevenue` 的 `amt`：`v >= 1e7 ? 0 : v >= 1e5 ? 1 : 2` → `v >= 9995e3 ? 0 : v >= 99500 ? 1 : 2`（行尾註解寫 R475）。

### `site/help.js`（+3／-1，sha1 `7a385fa2`）

- `fund` 組 `ld` 之後加 `ip`、`div` 組 `nhi` 之後加 `dvs`、`pm` 結尾改「顯示在持股頁與個股頁頂端」，文字和 `02-pm.md` 二之一逐字相同。8 組 57 條、33 個連結。

### `site/index.html`（2 行）

- `stock.js?v=2790bb1c` → `cf845cdb`；`help.js?v=304ff0a8` → `7a385fa2`。`app.js`、`app.css`、`tools.js`、`compare.js` 不變。

### `README.md`（+2 行）

- 測試清單 `test_iter93.py` 之後加 `python3 tests/test_iter94.py` 一行；「第 93 輪新上市（櫃）月營收補收」段落之後加「第 94 輪網站小項」一段。

### `tests/test_iter94.py`（新，192 行）

- `check_card`：位置（F82-6 之後、`kvCards` 之前，`etfCards` 沒有淨值卡、`stock.js` 只有一處 `data/etfs/`），並把 `stock.js` 的實際兩行放進 node 執行 12 組：折價、溢價、0、跨境 12/17、`pm` null、`d` 缺、`nu` null、`nu` 0、沒有 `sum`、讀檔失敗、不在 `holdings`、股票頁；逐字比對卡片，並確認後兩組沒有發請求。
- `check_amt`：取 `renderRevenue` 內的 `amt` 實際一行執行 13 個邊界值（0、499、99,499、99,500、99,989、99,999、100,000、123,456、9,994,999、9,995,000、9,996,000、10,000,000、12,345,678）。
- `check_help`：`test_iter45.check_data`（和 PM 文件逐字）、57 條、33 個連結、位置、`ip` 含 `IP_NOTE` 上櫃那段、`dvs` 含 `DVS_TITLE` 每一段、`pm` 新結尾、`HELP_L` 有「每單位淨值」（D725）。
- `check_files`（版號 = sha1、README）、`check_words`、`check_data`（只讀 `site/data`：8 檔 `holdings` 都是 ETF 頁、`etfs/` 檔在、`nu` > 0；0050 不在 `holdings`）。
- 反證 22 項：不看 `holdings`、股票頁也讀、讀檔失敗沒接住、淨值 0 也顯示、折價溢價相反、用今日收盤、沒寫持股日、負號沒去掉、沒有持股日會出錯、放到 `etfCards`、放在 `kvCards` 之後、`amt` 照原始值判斷、`amt` 門檻差 1、沒有 `ip`、`ip` 放在 `ld` 之前、`dvs` 沒連選股、`dvs` 少一句、`pm` 沒改、兩個版號沒更新、README 少測試行、README 少名詞數。

## 二、舊測試（實際 25 檔、36 行，+36／-36；D722 同意約 35 行，D728 同意多出的 1 行）

### 2-1 版號字面（24 行）：`stock.js` `2790bb1c` → `cf845cdb`、`help.js` `304ff0a8` → `7a385fa2`，其他字不動

| 檔案:行 | 內容 |
|---|---|
| `test_iter48.py:301`、`:359` | `help.js` |
| `test_iter49.py:261`、`test_iter50.py:376`、`test_iter51.py:501`、`test_iter52.py:509`、`test_iter53.py:531`、`test_iter54.py:408` | `help.js` |
| `test_iter56.py:261`、`:262` | `stock.js`、`help.js`（同一個式子跨 2 行） |
| `test_iter57.py:139` | `stock.js`（`OTHER_V`） |
| `test_iter60.py:190` | `stock.js`、`help.js` |
| `test_iter61.py:279` | `help.js` |
| `test_iter63.py:240` | `help.js` |
| `test_iter64.py:173` | `stock.js`、`help.js` |
| `test_iter65.py:247` | `stock.js`、`help.js` |
| `test_iter66.py:21` | `help.js`（`KEEP_V`） |
| `test_iter67.py:21`、`test_iter68.py:22`、`test_iter71.py:25`、`test_iter72.py:29`、`test_iter73.py:28` | `stock.js`、`help.js`（`KEEP_V`） |
| `test_iter70.py:27` | `stock.js`（`KEEP_V`） |
| `test_iter91.py:301` | `help.js` |

- 不用改：`test_iter77:85`（"本輪套用後" 的 sha，檔案改了就不比）；`test_iter78`、`90`、`91` 的 `SHA()` 動態比對；`test_iter23` 其他檔的鎖。

### 2-2 名詞數量、內容（11 行）

| 檔案:行 | 改前 → 改後 |
|---|---|
| `test_iter45.py:30` | `_want` 的正規式加 `nhi`；讀檔清單加 `(94, "ip|dvs|pm")`；`"eps": ["ld"]` → `["ld", "ip"]`；加 `"nhi": ["dvs"]`；行尾註解加第 94 輪 D722 |
| `test_iter45.py:49` | `!= 55` → `!= 57`（名詞數） |
| `test_iter45.py:57` | `!= 32` → `!= 33`（連結數） |
| `test_iter45.py:122` | `count('class="help-t') == 55` → `57` |
| `test_iter47.py:345` | 同上 `55` → `57` |
| `test_iter57.py:53` | 和 57 輪 PM 逐字比對的例外 `("ixr", "roe")` → `("ixr", "roe", "pm")`（`pm` 本輪改句，新句由 `test_iter45`、`test_iter94` 比對） |
| `test_iter57.py:59` | `55`、`32` → `57`、`33` |
| `test_iter57.py:128` | `count('class="help-t') == 55` → `57` |
| `test_iter70.py:82`、`test_iter73.py:70`、`test_iter77.py:248` | `len(X) == 55`、連結 `32` → `57`、`33` |

- 分析師列的 `test_iter73:72` 實際不用改（`old_help` 從目前檔案還原，新詞條兩邊都有）；`test_iter57:53` 是分析師沒列、實際要改的（同屬 D722 的名詞內容鎖）。

### 2-3 函式雜湊（1 行，D728）

| 檔案:行 | 改前 → 改後 |
|---|---|
| `test_iter63.py:41` | `HASH_JS` 的 `"renderRevenue": "18b6641b992f"` → `"7b87c68bf2b1"`（改 `amt` 一行造成） |

## 三、驗證（SA 已做）

- 專案工作目錄 `git apply --check docs/iterations/94/03-design.diff` 通過；`--numstat` 見第一、二節。
- 副本套用後全部測試 **92 檔 0 FAIL**（`DB_SERVER=127.0.0.1,9`）；`test_iter94` 反證 22 項都被擋下。
- 畫面（副本 `site/`，8001，`python3 -u -m http.server 8001 --bind 127.0.0.1`，PID 用 `$!` 記下，結束已 `kill` 該 PID 並確認沒有在聽）：
  - 00981A 桌機：頁首第 7 張卡「每單位淨值　名詞說明 →｜20.88 元｜12/18 收盤 20.75，折價 0.62%」；`stock.js?v=cf845cdb`、`help.js?v=7a385fa2` 已載入。
  - 00411A（跨境）：「9.43 元｜12/17 收盤 9.22，折價 2.23%」。
  - 0050：沒有淨值卡，伺服器紀錄沒有 `etfs/0050.json` 請求（只有 00981A、00411A 被讀）。
  - 4565 基本面月營收：2026/07「1.0」（改前「1.00」）。
  - 名詞頁：57 條，`#/help/ip` 標示「承銷價、首日參考價」，「除權息年度、連續有現金股利年數」在股利組最後，折溢價結尾是新句。
  - 手機 375＋深色：卡片在走勢分頁頁首卡最後一列，寬 307 px，頁面沒有橫向捲動（`scrollWidth` 375）。
  - 主控台 0 個錯誤；伺服器紀錄只有既有的 `favicon.ico` 404。
  - 結束：清掉 8001 的 localStorage、sessionStorage，視窗回 desktop＋light，分頁已關。
- 禁用詞：`test_iter94.check_words`（新增程式、詞條、README 段落、`02-pm.md`、本文件）0 命中。

## 四、PG 步驟（不需匯出、不需 backup、不連資料庫）

1. `pgrep -fl twstock` 只看（不停任何程式）；有 export 在跑就等它結束再套用（會改 `site/data`，但本輪不依賴新資料）。
2. 套用：
   ```
   cd /Users/wudongliang/ClaudeWorkSpace/tw-stock
   git apply --check docs/iterations/94/03-design.diff && git apply docs/iterations/94/03-design.diff
   ```
3. 測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，要 0 FAIL（92 檔）。
4. 版號核對：`shasum site/stock.js site/help.js | cut -c1-8` 應為 `cf845cdb`、`7a385fa2`，和 `grep -o '\(stock\|help\)\.js?v=[0-9a-f]*' site/index.html` 相同。
5. 畫面：8001（不要用 8000、8003）看 00981A、00411A、0050、4565 月營收、`#/help/ip`；桌機、手機 375、深色；主控台無錯誤；結束關伺服器（只 `kill` 自己 `$!` 的 PID）、清 localStorage、視窗回 desktop＋light、關分頁。
6. 記錄到 `docs/iterations/94/04-dev.md`。部署（D724）由主流程在 commit＋push 後處理。

## 決定（2026-12-19，使用者授權各角色照預設）
- D725～D728＝A；舊測試合計 36 行。
