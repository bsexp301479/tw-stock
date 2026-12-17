# 第 92 輪｜SA：設計（F92-1 選股連續有現金股利、F92-2 上櫃首日參考價遇休市）

- 撰寫日期：2026-12-18；HEAD `e59000a`；依據 `92/02-pm.md`（R465～R467、D698～D702 照 A 傾向）、`92/01-analyst.md`（D690～D697＝A）。
- 產出：本檔、`03-design.diff`（17 檔，`git apply --check` 在專案通過）。
- 副本：`/private/tmp/claude-501/s/952825342630/scratchpad/sa92/repo`（專案 rsync 後套用；副本全部測試 90 檔 0 FAIL）。匯出比對：`sa92/out/pre`（專案現行程式）、`sa92/out/new`（副本程式），匯出腳本 `sa92/newexp.py`。
- 守則：0 次外部請求；資料庫只有匯出的 SELECT（兩次匯出到 scratchpad，各 33.9 秒），0 筆寫入；沒有讀 `.env`（匯出腳本由專案 `twstock.config` 自己載入連線設定）；專案只新增 `92/02-pm.md`、`03-design.md`、`03-design.diff`；沒有 commit／push／stash／checkout／reset；沒有部署。

---

## 一、改動說明

### 1-1 `twstock/export.py`（+23／-4）

1. `SCREEN_KEYS` 在 `pbp` 那一行之後加一行 `"dvs",`（D702：其他相鄰位置被舊測試鎖住）。
2. 新函式 `div_run(dvy, ly)`（放在 `div_years` 之後）：R465 的年數；`dvy` 空或 None → None。邏輯逐行對應 `stock.js` `dvyHTML` 的 `rows`／`i`／`n`：
   ```python
   m = {r[0]: r[3] for r in dvy}
   k = [m.get(y, 0) for y in range(dvy[0][0], max(ly, dvy[-1][0]) + 1)]
   if not k[-1]:
       k.pop()
   n = 0
   while n < len(k) and k[-1 - n]:
       n += 1
   return n
   ```
3. `screen[code]` 在 `"dtr"` 那一行之後加 `"dvs": div_run(dvy, latest_date.year)`；`dvy` 是同一次迴圈中個股 JSON 那一行 `(dvy := div_years(...))` 的結果（沒有另外再寫一次 `"dvy"` 字面，`test_iter90` 的 `src.count('"dvy"') == 2` 不受影響）。
4. `ipo_export` 加參數 `closed`；上櫃條件 `if d_[0] != listed or ...` 改成 `if d_[0] < listed or trading_days(listed, d_[0] - timedelta(days=1), closed) or ...`（R466；`trading_days` 已 import，排除週末與 `closed`）。docstring 改寫上櫃那一句。呼叫處傳入既有的 `closed = load_closed(cur)`。

### 1-2 `site/app.js`（+4／-1）

- 新常數 `DVS_TITLE`（放在 `DV_TITLE` 之前，逐字同 `02-pm.md` 1-1）。
- `SCR_COLS` 在 `dvg` 之後加 `dvs: ['連續現金股利', x => x.dvs, v => v + ' 年']`（預設排序遞減）。
- `screenTable` 不上色清單最後加 `'dvs'`（D700）。
- `SCREEN_CONDS` 在 `dvk` 之後加 `{ id: 'dvs', g: '基本面', label: '連續有現金股利 ≥ {v} 年', opts: [3, 5], def: 3, f: scrGe('dvs'), cols: ['dvs', 'dv'], title: DVS_TITLE }`。
- `SCR_HELP` 不動（D699）。

### 1-3 其他

- `site/index.html`：`app.js?v=30599ac1` → **`app.js?v=e7e7159f`**；其他版號不變（`stock.js?v=2790bb1c`、`help.js?v=304ff0a8` 等）。
- `README.md`：測試清單加 `test_iter92` 一行；第 91 輪那段之後加「第 92 輪選股…」一段。第 91 輪那段的「必須就是官方上櫃日」保留不改（`test_iter91.check_docs` 鎖這句；第 92 輪段落寫明新條件）。
- 不新增或修改資料表，`docs/dblayout.md` 不動。

## 二、新測試 `tests/test_iter92.py`（231 行）

| 區塊 | 內容 |
|---|---|
| `check_run` | `div_run` 15 組合成案例（E1～E9：沒有 dvy、每年都有、今年未除息、中間斷年、上市權息年、純配股年、資料日之後的年份、跨年） |
| `check_same` | 同一批案例用 node 執行 `dvyHTML` 的同一段程式（在 `const run =` 前回傳 `n`），和 Python 結果比對（R465） |
| `check_wire` | `SCREEN_KEYS` 有一次 `dvs`；`screen` 列在 `dtr` 之後；`div_run(` 只有定義＋1 次呼叫；`"dvy"` 仍只有 2 處；`dvy` 先算再用 |
| `check_ipo`／`check_ipo_wire` | E10～E14（6898 實例：`tradingcal.closed_from_rows([])` 含 10/23 臨時休市、10/26 補假）；呼叫處傳 `closed` |
| `check_app` | 條件、欄、說明逐字；`dvk` 之後；不上色；不在 `SCR_HELP`；node 執行 `f`（門檻 3、5 × 9 種值）與欄格式 |
| `check_files`／`check_words` | `app.js?v=` = sha1 前 8 碼；README 兩處；禁用詞（含本輪 02、03 文件） |
| `check_data` | **只讀 `site/data`**：`screen.json` 有 `dvs` 時，全部代號的 `dvs` 和 `stocks/{代號}.json` 的 `dvy` 用 `dvyHTML` 算出的年數一致（沒有 `dvy` → null）；資料日在 2027-10-23 前時 6898、6938 的 `co.ip.p` = 60.0、68.0。還沒有 `dvs`（改前的匯出）印一行略過 |
| `test_contrast` | 反證 23 項（今年 0 次不跳過、不補到資料日年份、看現金不看次數、斷年不停、沒有 dvy 寫 0、JS 改成只算完整年度、鍵或列拿掉、年份減 1、上櫃仍要同一天、不看休市日、含第一筆那天、市轉櫃也輸出、呼叫沒傳 closed、選項 4 個、用大於、欄上色、位置移開、說明少一句、加名詞連結、版號、README 兩項），都被擋下 |

- `check_data` 對 scratchpad 匯出 `sa92/out/new` 實跑：核對 **1,737 檔**一致；另把其中一檔 6 改 5 的假檔（`sa92/out/bad`）被擋下（「dvs 和 dvy 不一致」）；對改前匯出 `sa92/out/pre` 回傳略過。

## 三、舊測試逐行對照（12 檔，實際 +16／-16 行；D695 同意約 23 行，未超出）

| 檔：行 | 改前 → 改後 | 原因 |
|---|---|---|
| `test_iter12:90` | `'lb', 'lp', 'mc', 'to'].includes(k)` → 加 `, 'dvs'` | 不上色清單（D700） |
| `test_iter35:180` | 同上（含 `\|\| k === 'dv' ? '' : cls(v)`） | 同上 |
| `test_iter52:481` | 同上 | 同上 |
| `test_iter56:231` | `check_color` 清單字面最後加 `'dvs'` | 同上 |
| `test_iter60:43` | `NOCOLOR` 最後加 `'dvs'` | 同上 |
| `test_iter57:139` | `OTHER_V` 的 `"app.js", "30599ac1"` → `"e7e7159f"` | 版號 |
| `test_iter61:279` | `("app.js", "30599ac1")` → `"e7e7159f"` | 版號 |
| `test_iter63:239` | `app.js?v=30599ac1` → `e7e7159f` | 版號 |
| `test_iter65:247` | 同上 | 版號 |
| `test_iter91:301` | 同上 | 版號 |
| `test_iter64:28` | `HASH` 的 `SCR_COLS` `e91c95426365`→`af44d2c87394`、`screenTable` `e18fbceb1075`→`7a5a66f3231d`、`SCREEN_CONDS` `6113e5935fe2`→`9a425f22e314`（同一行） | 三個函式本輪有改 |
| `test_iter68:36` | `NO_SC = {"mk", "xn", "cg", "cl"}` → 加 `"dvs"` | 新條件沒有名詞連結（D699） |
| `test_iter68:124` | `len(conds) == 69` → `70` | 條件數 +1 |
| `test_iter91:178` | `f, T = _fn(export, src, "ipo_export"), …` → `f, T = (lambda g: lambda *a: g(*a, set()))(_fn(…)), …` | 新參數 `closed`；既有案例用空集合（只看週末），判斷結果不變 |
| `test_iter91:202` | `… latest_date)' in ls[i]` → `… latest_date, closed)' in ls[i]` | 呼叫字面 |
| `test_iter91:331` | 反證「上櫃首日條件拿掉」的原字面 `if d_[0] != listed or c[0] is None` → 新條件字面 | 反證字面 |

- 分析師估的「`app.js?v=` 21 檔」實際只有 5 檔鎖 `app.js` 版號；另外多了不上色清單 5 行、`test_iter64` 1 行、`test_iter68` 2 行。合計 16 行，沒有改任何判斷的方向。
- `test_iter70`、`test_iter73` 引用 `T68.NO_SC`，不用改。

## 四、行數

- 程式：`export.py` +23／-4、`app.js` +4／-1、`index.html` +1／-1、`README.md` +2（在上限內）。
- 測試：新 231 行＋舊 16 行（在上限內）。

## 五、匯出比對（scratchpad，同一天、同一資料庫）

| 項目 | 改前（`out/pre`） | 改後（`out/new`） |
|---|---|---|
| 耗時 | 33.9 秒 | 33.9 秒 |
| `screen.json` | 572,065 B（📌 559 KB） | 576,802 B（📌 563 KB）；鍵只多 `dvs`，其他鍵值全同 |
| 📌 承銷價 | 上市 30、上櫃首日參考價 36 | 上市 30、上櫃首日參考價 **38** |
| 6898 `co.ip` | 沒有 | `{"p": 60.0, "d": "2026-12-17", "c": 65.9}` |
| 6938 `co.ip` | 沒有 | `{"p": 68.0, "d": "2026-12-17", "c": 107.5}` |
| `latest.json` | — | 只有 `status.exported_at` 不同 |
| 其他檔（`stocks/`、`etfs/`、`etfp/` 等） | — | `diff -rq` 0 差異 |

- `dvs` 分布（screen 2,003 檔）：6 年 1,009、5 年 101、4 年 81、3 年 93、2 年 117、1 年 137、0 年 199、null 251。≥ 3 年 1,284 檔、≥ 5 年 1,110 檔。和分析師用 `stocks/*.json` 算的 1,750 檔相比少 13 檔，是今天沒有資料列（停牌、下市）不在 `screen.json` 的股票。

## 六、畫面（副本 `site/` ＋ `out/new` 資料，8001 自己記下的 PID 23841）

- 桌機 1024、深色：選股「基本面」緊接「近一年有現金配息」後出現「連續有現金股利 ≥ [3▾] 年」（單獨 1,284；選 5 → 1,110），滑過說明逐字正確；結果欄「連續現金股利」寫「6 年」，文字是一般色；依該欄排序正常。
- 手機 375、淺色：`scrollWidth` 375，表格在框內橫捲；6898、6938 公司資料卡「首日參考價 60.00 元（12/17 收盤 65.90，相對首日參考價 +9.83%）」「68.00 元（…107.50，+58.09%）」；2249 不變（66.00 元）。
- 主控台 0 錯誤。清場：localStorage、sessionStorage 已清；視窗重設 desktop＋light；分頁已關；先 `ps -p 23841` 確認是 `http.server 8001` 再 `kill`；8001、8002 沒有在聽。8000、8003 沒用，10721 沒動。

## 七、PG 步驟

不需要 backup（0 筆寫入）。`<S>` = PG 自己的 scratchpad。

1. `pgrep -fl twstock`：確認沒有 collect／history／catchup／export 在跑（使用者的 `serve` 10721 不算，不能動）。
2. `git apply docs/iterations/92/03-design.diff`（先 `--check`）。
3. 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 0 FAIL（此時 `test_iter92` 的實際資料印「略過」）。
4. 匯出到 scratchpad 比對（不動 `site/data`）：
   `python3 -u -c "import pathlib, twstock.export as e; e.SITE_DATA_DIR = pathlib.Path('<S>/new'); print(round(e.export_all(), 1), '秒')"`
   核對：📌「上櫃首日參考價 38 檔」；`python3 -c "import sys, pathlib; sys.path[:0] = ['tests', '.']; import test_iter92 as T; print(T.check_data(pathlib.Path('<S>/new')))"` 印 1,7xx（數字隨資料日）；和 `site/data` 比：`diff -rq site/data <S>/new` 只有 `screen.json`、`latest.json`、`stocks/6898.json`、`stocks/6938.json`（若使用者在這之間跑過收集，以收集後的檔為準，差異會更多，改為只看 `screen.json` 鍵只多 `dvs`）。
5. 正式匯出：`python3 -u -m twstock export`。
6. 再跑全部測試 → 0 FAIL；`test_iter92` 印「核對 N 檔 dvs 和 dvy 一致」。
7. `python3 -u -m twstock check`（只讀）。
8. 畫面：8001 從 `site/` 靜態伺服（自己記下 PID），看 `#/rank/screen?dvs=3`、`?dvs=5`、`#/stock/6898/fund`、`#/stock/6938/fund`（桌機、375、深色）；結束清場、停自己的 PID。

## 八、新 D 項（照 A 傾向已決定，見 `02-pm.md` 六）

- D698＝A：說明寫「年數最多數到 2021 年」，不寫「最多 6 年」。
- D699＝A：不加名詞連結。
- D700＝A：欄不上漲跌色（舊測試 5 行字面）。
- D701＝A：結果欄「連續現金股利」＋「最近除息」。
- D702＝A：`SCREEN_KEYS` 放在 `pbp` 之後。
- 下一個可用編號：D703、R468。

## 九、小問題（只記錄）

- Q92-9：`screen.json` 的 `SCREEN_KEYS` 有多處相鄰位置被舊測試鎖住（`test_iter60`、`test_iter88`），之後加鍵只能放在沒鎖的地方；不影響前端（欄式物件）。
- Q92-10：README 第 91 輪段落仍寫「必須就是官方上櫃日」（被 `test_iter91.check_docs` 鎖），第 92 輪段落已寫新條件；下次動 `test_iter91` 時可一起改字。
