# 第 99 輪 SA：搜尋找得到沒有最新行情的股票（F82-10）＋2025 年月營收 7 格（Q93-1）

- 日期：2026-12-20；HEAD a74764f；資料日 2026-12-18（`MAX(run_id)` 52）。
- 輸入：`99/02-pm.md`（D772～D779=A，舊測試 12 行已同意）、`98/01-analyst.md`。使用者授權各角色照預設（A 傾向）。
- 產出：本檔、`99/03-design.diff`（12 檔，標準 `a/`、`b/` 路徑；專案根目錄 `git apply --check` 通過，沒有 apply）。
- 守則：外部請求 **2 次**（都經 `twstock.collectors.revenue._csv` → `fetch.request`）；資料庫 **0 筆寫入**（只 SELECT）；專案內 0 行程式修改，只新增本檔與 `03-design.diff`；沒有讀 `.env`、副本沒有複製 `.env`；沒有 commit／push／stash／checkout／reset；不部署。
- 試改在 scratchpad 副本 `/private/tmp/claude-501/s/952825342630/scratchpad/sa99/repo/`（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`），由 `pm99/proto.diff` 起步；另以 `sa99/repo2/`（專案原樣＋本 diff）驗證套用後、匯出前的狀態。
- 8001 以自己記下的 PID 22673 啟動（`python3 -u -m http.server 8001 --bind 127.0.0.1`，服務副本 `site/`），結束前 `ps -p` 確認是 `http.server 8001` 再 `kill`；8001、8002 都沒有在聽；8000、8003 沒用；10721 沒動。瀏覽器 localStorage、sessionStorage 0／0，視窗回 desktop＋light，分頁已關。
- 編號：D780～D783；R491、R492；Q99-9～Q99-13。

---

## 一、官方 CSV 查證（2 次請求）

腳本 `sa99/req.py`：只呼叫 `revenue._csv("TWSE", 114, 月)`（3 月、6 月各 1 次），把 `fetch.request` 包一層記下網址、狀態與大小，每份只存 2236、6467、7710 三列與總列數（`sa99/rev_114_3.json`、`sa99/rev_114_6.json`），不存整份 CSV。

| 請求 | 網址 | 結果 |
|---|---|---|
| 1 | `mopsov.twse.com.tw/nas/t21/sii/t21sc03_114_3.csv` | 200，197,389 bytes，0.1 秒；開頭「出表日期」；1,082 列 |
| 2 | `mopsov.twse.com.tw/nas/t21/sii/t21sc03_114_6.csv` | 200，200,153 bytes，3.0 秒；1,082 → 1,088 列 |

- 沒有 `FetchError`、沒有封鎖頁、欄名和 `_record` 用的「營業收入-當月營收」「營業收入-上月比較增減(%)」「營業收入-去年同月增減(%)」相同。
- 對照：CSV 裡 6467 2025/03（1,222）、2236 2025/06（528,213）都和資料庫既有列相同，來源一致。

### 1-1 7 格判定

| 格 | CSV 值（千元、月增、年增，經 `_record`） | 判定 | 交叉核對（資料庫鄰月） |
|---|---|---|---|
| 2236 2025/03 | 3 月 CSV **沒有 2236** | **官方沒有**，不回補 | 2025/04 月增 59.60%，推回 3 月約 568,629；公司有營收但這份 CSV 沒有這列（Q99-10） |
| 6467 2025/06 | 0、−100.00、空白（備註「主要品項仍在研發階段」） | **官方有**（值是 0，D780） | 2025/05 1,712 → 月增 −100 相符；2025/07 是 0、月增空白，相符 |
| 7710 2025/03 | 150,905、−1.04、37.51 | **官方有** | 2025/02 152,484 × (1 − 1.04%) ≈ 150,898 |
| 7710 2025/06 | 137,835、−23.30、−12.93 | **官方有** | 2025/07 176,214 的月增 27.84% → 137,835 × 1.2784 ≈ 176,208 |
| 7710 2025/04、05、11 | 未查 | 7710 在 03、06 都有值 → 依 2-3／D779，由 PG 各抓 1 次 sii CSV（共 ≤ 3 次）再判斷 | — |

- 結論：**確定可補 3 格**（6467 2025/06、7710 2025/03、7710 2025/06），**官方沒有 1 格**（2236 2025/03），**待 PG 確認 3 格**（7710 2025/04、05、11）。SA＋PG 請求合計 ≤ 5。

---

## 二、回補腳本（D772：白名單、一次性、不進專案）

- 路徑：`/private/tmp/claude-501/s/952825342630/scratchpad/sa99/backfill99.py`（87 行）；資料檔同資料夾 `rev_114_3.json`、`rev_114_6.json`。腳本與資料檔都不進專案（D772）。scratchpad 可能被清掉，全文附在附錄，PG 若找不到就照附錄重建，兩個 JSON 依附錄 B 的值重建。
- 行為：
  - 白名單固定 7 格；`MERGE` 用正規表示式**直接從 `twstock/collectors/revenue.py` 原始碼取出**同一段（R492），`assert` 有 5 個參數、含 `WHEN NOT MATCHED`。
  - 預設不寫入（dry-run）：只 SELECT，列出將寫入的每一列。
  - `--fetch`：7710 的 04、05、11 還沒有存檔時各抓 1 次（`revenue._csv`），先 `assert` 7710 在 03 或 06 有值（D779）；`FetchError` 就整批停、不寫入、不重試（D782）；抓到的只存三檔與總列數。
  - `--write`：只用已存的 JSON（0 次請求），`--write` 和 `--fetch` 不能同時用；還有月份沒有來源就 `assert` 失敗。
  - 寫入前每格 SELECT：沒有列 → 寫；已有同值 → 略過（可重跑）；已有不同值 → 停（R491）。
  - `revenue` 為 None 的格視為官方沒有、不寫；`revenue = 0` 照寫（D780）。
  - 依（年, 月）分組執行 `MERGE`，同一個交易內 `COUNT(*)` 增加 = 寫入格數才 `commit`，其他情況 `rollback`。
  - 最後核對（SELECT）：總列數前後、今天（容器 `GETDATE()`，UTC）寫入的 2025 年列都在白名單、分析師定義的 2025 起缺月（各檔 2025 年起最早到最晚月份之間）。
- 模擬（`sa99/simrun.py`，不連資料庫、不發請求：假的 `db.connect` 與 `_csv`）：`--fetch` 存 3 個 JSON → `--write` 依年月分 4 次 `MERGE`、1 次 `commit`、+5 → 再跑 `--write` 5 格都「已有同值略過」、0 寫入；CSV 沒有的月份記「官方沒有」。

### 2-1 dry-run 實跑（連資料庫，只 SELECT，0 請求）

```
  官方沒有：2236 2025/03（sii 114/3 CSV 1082 列）
  將寫入：6467 2025/06 營收 0 千元 月增 -100.0 年增 None
  將寫入：7710 2025/03 營收 150,905 千元 月增 -1.04 年增 37.51
  將寫入：7710 2025/06 營收 137,835 千元 月增 -23.3 年增 -12.93
  合計 3 格；已有同值略過 0 []；還沒有來源 3 ['7710 2025/04', '7710 2025/05', '7710 2025/11']
  monthly_revenue 列數 91,735 → 91,735（+0）
  今天寫入的 2025 年列：0
  2025 起缺月（分析師定義）：7 格 ['2236 2025/03', '6467 2025/06', '7710 2025/03', '7710 2025/04', '7710 2025/05', '7710 2025/06', '7710 2025/11']
```

- 缺月查詢一開始用「2025 起、各檔全期最早到最晚」會多出 4195 2025/01～05（4195 從 2023/12 跳到 2025/06），改成分析師的定義（只看 2025 年起的列）後是 7 格，和分析師、PM 相同（Q99-11）。

---

## 三、程式改動（`03-design.diff`）

| 檔案 | +/− | 內容 |
|---|---|---|
| `twstock/export.py` | +4／−0 | 同 PM 1-2 原型：迴圈前 `gone = {}`；`if d_[-1] != latest_date:` 內、`continue` 前記 `gone[code] = {"n", "i", "d"}`；`etfs.ix` 之後、`nx` 之前 `if gone: latest["gone"] = gone` |
| `site/app.js` | +5／−5 | 同 PM 1-3 原型；另把註解「第 99 輪拿掉「試著開啟」」改成「第 99 輪不給清單外代號的連結（R490）」（A11 要求 `app.js` 沒有「試著開啟」字樣，連註解也不留） |
| `site/index.html` | +1／−1 | `app.js?v=26f05be8` → **`e97724c6`**（原型 `ab87ee77` 因註解改字作廢）；其他 5 個 `?v=` 不變，`?v=` 仍 6 個 |
| `README.md` | +2／−0 | 測試行接在 `test_iter98` 之後；「- 第 99 輪搜尋與月營收：」段落接在第 98 輪段落之後（D781） |
| `tests/test_iter99.py` | +187 | 新測試（第四節） |
| 舊測試 7 檔 | +11／−13 | 第五節，13 行 |

- 程式 10 行（`export.py` 4、`app.js` 5、`index.html` 1）；測試 187＋13 行；都在每輪上限內。
- 沒有新 CSS、沒有 `.at(`／`replaceAll` 等（`NODE14`）。`stock.js`、`app.css`、`help.js`、`tools.js`、`compare.js` 不動。
- 不改資料表，`docs/dblayout.md` 不用更新。

### 3-1 匯出到 scratchpad（0 請求、只讀資料庫）

- 方法（`sa99/exp.py`）：載入專案的 `twstock` 套件（連線設定由專案 `config` 載入，不讀內容），把 `config.SITE_DATA_DIR` 指到副本 `site/data`，再用副本的 `export.py` 執行 `export_all()`；`assert` 匯出路徑是副本。專案 `site/data/latest.json` 仍是 12/19 01:51、856,802 bytes（沒被動到）。
- 結果：32.4 秒；個股 2,009 檔；`latest.json` 856,802 → **857,593 bytes（+791）**；除了 `status`（匯出時間）與新的 `gone`，其他頂層鍵和匯出前完全相同。
- `gone` 14 檔（依代號）：1589 永冠-KY 電機機械 2026-04-02、2867 三商壽 其他 2026-08-19、3426 台興 其他 2026-06-01、3454 晶睿 其他 2026-03-18、4130 健亞 其他 2026-07-21、4804 大略-KY 觀光餐旅 2026-04-13、4987 科誠 其他 2026-05-20、5371 中光電 其他 2026-08-21、6141 柏承 電子零組件 2026-12-09、6747 亨泰光 其他 2025-11-26、6806 森崴能源 其他 2026-06-22、6870 騰雲 數位雲端 2026-12-16、8084 巨虹 電子通路 2026-11-17、8183 精星 其他 2026-09-22。和 PM 1-1 的 14 檔相同；沒有 ETF。

---

## 四、新測試 `tests/test_iter99.py`（187 行）

| 函式 | 內容 | 驗收 |
|---|---|---|
| `check_export` | 原始碼位置（`gone = {}` 緊接在迴圈前；記錄在 `if d_[-1] != latest_date:` 內、`continue` 前；輸出在 `etfs.ix` 與 `nx` 之間），並把 `gone[code] = {...}` 那段實際 `eval`：最後一天有收盤、最後兩天沒有收盤、整段沒有收盤、只有 1 天，`d` 都對、只有 `n`、`i`、`d` | A1～A3 |
| `check_search` | node 取出 `setupSearch`，假資料（股票 14 檔、ETF 1 檔、`gone` 5 檔）：「三商壽」逐字等於 PM 1-3 列樣子；「中光電」3718 在前、5371 在後、只有 1 個星號；「台」股票 → ETF → `gone`；「28」找到 2867；「測」12 筆上限截掉 `gone`；名稱 `a<b` 跳脫；「9999」「00986B」新字、沒有連結；↓↓ 選到 5371（`class="on"`）、Enter 開 `#/stock/5371`；輸入完整代號 3426 Enter；拿掉 `gone` 後不報錯；`app.js` 沒有「試著開啟」、`setupSearch` 沒有 `toUpperCase()` | A7～A13 |
| `check_data` | 只讀 `site/data`：有 `gone` 時，代號 = 本次匯出寫的 `stocks/*.json`（mtime 不早於 `latest.json` − 1 小時）不在 `stocks` 的；每檔 `n`、`i` 和個股檔相同，`d` 是最後一個非 null 收盤日；不在 `etfs.rows`、沒有 `etfp/` 檔；`stocks`、`etfs.rows` 的列沒有 `d` 鍵。**沒有 `gone`（還沒用新版匯出）時略過**（D783） | A4、A5 |
| `check_files` | `app.js?v=` = sha1 前 8 碼且 ≠ `26f05be8`；`?v=` 6 個；README 測試行、段落位置與關鍵字（`gone`、最後成交、試著開啟、2025 年、官方沒有）；`docs/iterations/README.md` 有「- 第 99 輪（」 | A14、A27 |
| `check_words` | 新字、README 第 99 輪行、本測試、`02-pm.md`、本檔禁用詞 0 | A28 |
| `test_contrast` | 反證 16 項（有 `gone` 的實際資料時再加 4 項，共 20）：`gone` 不輸出、少 `d`、多一個鍵、`d` 取到空收盤、`gone` 排在股票前、不讀 `gone`、沒有 `gone` 會出錯、`gone` 列加星號、日期改月日、找不到改回舊字、「試著開啟」回來、名稱不跳脫、版號沒更新、README 少測試行、少一段、輪次紀錄少一行；資料：列到 ETF、少一檔、`d` 不是最後收盤、股票列也有 `d` | A29 |

- 月營收回補要連資料庫，不寫進測試（QA 用 SELECT 與 JSON 核對，A22～A24）。

---

## 五、舊測試逐行對照（7 檔 13 行：改 11 行、刪 2 行；PM 12 行＋`test_iter98:129` 1 行，D781）

| 檔案:行 | 原內容（節錄） | 改為 | 原因 |
|---|---|---|---|
| `test_iter57:139` | `OTHER_V = (("app.js", "26f05be8"), …` | `"e97724c6"` | `app.js` 版號字面鎖 |
| `test_iter61:279` | `(("app.js", "26f05be8"), …` | 同上 | 同上 |
| `test_iter63:239` | `"app.js?v=26f05be8"` | 同上 | 同上 |
| `test_iter65:247` | `"app.js?v=26f05be8"` | 同上 | 同上 |
| `test_iter91:301` | `"app.js?v=26f05be8" in html` | 同上 | 同上 |
| `test_iter85:127` | `n = "…；沒有最新行情的股票（可能已停止買賣或改代號）不在清單內"` | `n = "…；本站沒有留存資料的代號不在清單內"` | 找不到的說明改字（D776） |
| `test_iter85:128` | `L = lambda c: …試著開啟…` | 刪除 | 拿掉連結（D774） |
| `test_iter85:129～131` | 6 組 `qnone` 預期，其中 4 組帶 `{L(...)}` | 拿掉 `{L(...)}` | 同上 |
| `test_iter85:235` | 反證「搜尋不說明」舊字＋「名稱也給連結」 | 「搜尋不說明」換新字；刪「名稱也給連結」 | 字面不存在 |
| `test_iter85:236` | 反證「連結不轉大寫」「3 碼也給連結」 | 刪除 | 字面不存在 |
| `test_iter98:129` | 反證「README 少不改匯出」的錨點 `"只改網站文字，不改匯出。\n- 今日頁"` | 錨點改成 `"\n- 第 99 輪"`（兩處） | 第 99 輪段落接在第 98 輪段落之後，第 98 輪段落下一行不再是「- 今日頁」；反證本身不變（**PM 沒列到**，D781） |

- 只改 PM 的 12 行時，副本全部測試只有 `test_iter98` 失敗（`_mut` 找不到錨點的 `AssertionError`）。

---

## 六、驗證結果

| 項目 | 結果 |
|---|---|
| 副本 `repo/`（已用新版匯出，有 `gone`）全部測試 | `for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 \|\| echo FAIL $f; done` → **0 FAIL**（97 檔）；`test_iter99` 反證 20 項都擋下 |
| 副本 `repo2/`（專案原樣＋`git apply` 本 diff，還沒匯出，沒有 `gone`）全部測試 | **0 FAIL**（97 檔）；`test_iter99` 反證 16 項都擋下（PG 套用後、匯出前就是這個狀態） |
| `git apply --check docs/iterations/99/03-design.diff`（專案根目錄） | 通過；`--numstat` 12 檔；沒有 apply |
| 8001 桌機 light | 搜「中光電」：3718 中光電投控 光電 44.95 +1.93% ☆／5371 中光電 其他 最後成交 2026-08-21（沒有星號）；↓↓ Enter 到 `#/stock/5371`，頁首「沒有最新行情」、小字「最後成交 2026-08-21；12/18 的行情清單沒有這檔…」，和搜尋列日期相同 |
| 8001 搜尋 | 「三商壽」→ 2867 三商壽 其他 最後成交 2026-08-19；「5371」→ 1 列；「6747」→ 最後成交 2025-11-26；「2330」→ 台積電 2,125 +1.67% ☆（不變）；「9999」「00986B」→「找不到「X」，可輸入代號或名稱的一部分；本站沒有留存資料的代號不在清單內」，沒有連結；`app.js?v=e97724c6` |
| 8001 手機 375＋深色 | 搜「三商壽」「中光電」「柏」「大略」「永冠」「森崴」「5371」：`scrollWidth` 都是 375（0 橫捲）；名稱 `.qn` 都沒有截斷；「柏」5 檔有行情在前、6141 柏承第 6；日期是次要灰字，看得清楚 |
| 主控台 | 0 錯誤；伺服器記錄只有 `favicon.ico` 404（既有） |

---

## 七、上線步驟（PG 照做）

1. `pgrep -fl twstock`：只能有使用者的 `twstock serve`（10721），沒有 collect／history／catchup／export／revenue 在跑；有就停下回報。
2. 專案根目錄 `git apply --check docs/iterations/99/03-design.diff` → `git apply docs/iterations/99/03-design.diff`；`git diff --numstat` 應為 11 檔＋新檔 `tests/test_iter99.py`。
3. 全部測試要 **0 FAIL**（`test_iter99` 此時沒有 `gone`，反證 16 項）。
4. 確認 `sa99/backfill99.py`、`sa99/rev_114_3.json`、`sa99/rev_114_6.json` 存在（不在就照附錄重建）。在專案根目錄跑 `python3 -u <scratchpad>/sa99/backfill99.py --fetch`：抓 7710 的 sii 114/4、114/5、114/11（**共 3 次**，存 `rev_114_4.json`、`rev_114_5.json`、`rev_114_11.json`），印出將寫入的格（不寫入）。記下 7 格逐格「官方有／官方沒有」。
5. `python3 -u -m twstock backup`，記下備份檔名；失敗就停。
6. `python3 -u <scratchpad>/sa99/backfill99.py --write`（0 次請求）：寫入前 `assert`，一次 `commit`。
7. 核對（腳本最後一段會印）：`monthly_revenue` 列數 91,735 → 91,735＋N（N = 第 4 步列出的格數，至少 3）；今天寫入的 2025 年列 = N 列、都在白名單；值和 JSON 相同；2025 起缺月只剩「官方沒有」的格（至少 2236 2025/03）。
8. 再跑一次 `--write`：0 格寫入、N 格「已有同值略過」（可重跑）。
9. `python3 -u -m twstock export`（**全輪只匯出 1 次**，0 請求），記下耗時與 `latest.json` 大小。
10. 讀檔核對：`latest.json` 有 `gone`（應為 14 檔，或當時實際符合 R488 的檔數），大小比匯出前多不到 2 KB；`stocks/6467.json`、`stocks/7710.json` 的 `revenue` 含回補的年月；`stocks/2236.json` 仍沒有 2025/03；`etfp/00986B.json` 仍是舊檔（不刪，Q99-1）。
11. 全部測試再跑一次 **0 FAIL**（`test_iter99` 反證 20 項）。
12. 不跑 `revenue` 指令、不用 `--force`、不動其他代號；不部署。

### 7-1 停止條件

| 情況 | 處理 |
|---|---|
| 第 1 步有其他 twstock 程式在跑 | 停，回報 |
| `git apply --check` 不過、第 3 步有 FAIL | 停，不寫資料庫、不匯出 |
| 第 4 步 `FetchError`、封鎖頁或 CSV 格式不符 | 腳本整批停（D782），不重試；7 格全部不寫，記錄，只做 F82-10（跳到第 9 步匯出） |
| backup 失敗 | 停，不寫 |
| `--write` 的 `assert` 失敗（白名單外、已有不同值、列數增加不符、還有月份沒有來源）、`MERGE` 例外 | 腳本 `rollback`，0 格寫入；停，回報 |
| 第 7 步任何一格的值和 JSON 不同、或缺月有白名單外的格 | 停，不匯出，回報（已寫入的格數照實記） |
| 匯出失敗、`gone` 有 ETF 或檔數不符 R488 | 停，回報 |

---

## 八、規則（R491 起）

- **R491**：一次性回補腳本寫入前先 SELECT 每一格：沒有列才寫，已有同值略過（可重跑），已有不同值就停。
- **R492**：一次性腳本要沿用既有收集程式的 SQL 時，從原始碼取出同一段（並 `assert` 取到的形狀），不另抄一份。

## 九、小問題（Q99-9 起，不擴大範圍）

- **Q99-9**：7710 在 2024/01～03、2024/12 也沒有列（最早 2023/12），分析師的缺月定義從 2025 年起，不在本輪範圍。
- **Q99-10**：2236 不在 sii 114/3 CSV（1,082 列），但 114/6 CSV 有，資料庫 2025/04 月增 59.60% 表示 3 月有營收；可能是該月申報較晚而不在這份彙總 CSV。本輪照 PM 2-3 記「官方沒有」，不查其他來源。
- **Q99-11**：4195 基米-創 2024/01～2025/05 共 17 個月沒有列（2023/12 後直接跳到 2025/06），不在分析師定義（2025 年起）內；是否曾在其他市場別，另議。
- **Q99-12**：`test_iter99` 187 行，PM 估約 80 行；多在 node 假資料情境與 20 項反證，仍在每輪約 580 行內。
- **Q99-13**：副本匯出 32.4 秒，比基準 38.0 秒少；只跑 1 次，不當成新基準。

## 十、待決事項（D780 起；使用者已授權照傾向）

| 編號 | 題目 | A | B | 傾向與理由 |
|---|---|---|---|---|
| **D780** | 6467 2025/06 官方值是 0（月增 −100、年增空白） | 算「官方有」，寫入 0 | 當作沒有，不寫 | **A 傾向**：CSV 有這列且數字是 0（備註「主要品項仍在研發階段」）；資料庫已有 375 列 0，6467 自己 2025/07、09、10 也是 0 |
| **D781** | README 第 99 輪段落位置 | 接在第 98 輪段落之後，`test_iter98:129` 反證錨點改 1 行（舊測試合計 13 行） | 放在「- 今日頁…」那行之後，舊測試維持 12 行 | **A 傾向**：段落照輪次排列；改的是反證錨點，反證內容不變 |
| **D782** | PG 抓 04、05、11 時遇到 `FetchError` | 整批停，7 格都不寫，留到下次 | 先寫已確認的 3 格，04、05、11 留到下次 | **A 傾向**：和 PM 2-3 停止條件一致，一次寫完、核對單純 |
| **D783** | `test_iter99.check_data` 在 `latest.json` 沒有 `gone` 時 | 略過（通過） | 要求一定有 `gone` | **A 傾向**：PG 套用後、匯出前要先跑全部測試 0 FAIL；匯出後的實際資料由反證 4 項與 QA 讀檔核對 |

- 下一個可用編號：D784、R493、Q99-14。

---

## 附錄 A：`backfill99.py` 全文

```python
"""第 99 輪 Q93-1：2025 年月營收 7 格白名單回補（一次性，不進專案）。
用法（專案根目錄）：
  python3 -u <本檔>             不寫入（dry-run）：只 SELECT，列出將寫入的每一列
  python3 -u <本檔> --fetch     同上；7710 的 04、05、11 還沒有存檔時，各經 revenue._csv 抓 1 次（共 ≤ 3 次）
  python3 -u <本檔> --write     寫入（只用已存的 JSON，0 次請求）；寫入前 assert，全部成功才 commit 一次
可重跑：已有同值的格略過；已有但值不同就停。"""
import datetime, json, re, sys
from pathlib import Path
ROOT = Path("/Users/wudongliang/ClaudeWorkSpace/tw-stock"); sys.path.insert(0, str(ROOT))
from twstock import db
from twstock.collectors import revenue
from twstock.fetch import FetchError

D = Path(__file__).resolve().parent                           # rev_114_{月}.json 放在本檔旁
WL = {("2236", 2025, 3), ("6467", 2025, 6), ("7710", 2025, 3), ("7710", 2025, 4), ("7710", 2025, 5), ("7710", 2025, 6), ("7710", 2025, 11)}
MERGE = re.search(r'"""(\s*MERGE monthly_revenue AS t.*?)"""', Path(revenue.__file__).read_text(), re.S).group(1)   # revenue.py 同一段
assert MERGE.count("?") == 5 and "WHEN NOT MATCHED THEN" in MERGE
WRITE, FETCH = "--write" in sys.argv, "--fetch" in sys.argv
assert not (WRITE and FETCH), "--write 不發請求；先 --fetch（dry-run）再 --write"


def load(m):
    f = D / f"rev_114_{m}.json"
    if f.exists():
        return json.loads(f.read_text())
    if not FETCH:
        return None
    sii = [load(3), load(6)]                                  # D779：7710 在 03 或 06 有值才抓 04、05、11
    assert all(sii) and any((x["record"].get("7710") or {}).get("revenue") is not None for x in sii), "7710 在 03、06 都沒有值，不抓"
    try:
        got = revenue._csv("TWSE", 114, m)                    # 1 次請求（fetch.request）
    except FetchError as e:
        sys.exit(f"停：sii 114/{m} 抓取失敗，不寫入、不重試：{e}")
    x = {"url_month": f"sii 114/{m}", "total": len(got), "record": {c: got.get(c) for c in ("2236", "6467", "7710")}}
    f.write_text(json.dumps(x, ensure_ascii=False, indent=1))
    print(f"  已抓 sii 114/{m}：CSV {len(got)} 列，存 {f.name}")
    return x


src = {m: load(m) for m in sorted({m for _, _, m in WL})}
conn = db.connect(); cur = conn.cursor()
cur.execute("SELECT COUNT(*) FROM monthly_revenue"); n0 = cur.fetchone()[0]
rows, skip, todo = [], [], []
for code, y, m in sorted(WL, key=lambda k: (k[0], k[2])):
    if src[m] is None:
        todo.append(f"{code} {y}/{m:02d}"); continue
    rec = src[m]["record"].get(code)
    if not rec or rec["revenue"] is None:
        print(f"  官方沒有：{code} {y}/{m:02d}（sii 114/{m} CSV {src[m]['total']} 列）"); continue
    cur.execute("""SELECT mr.revenue, mr.revenue_mom, mr.revenue_yoy FROM monthly_revenue mr JOIN stocks s ON s.stock_id = mr.stock_id
                   WHERE s.stock_code = ? AND mr.revenue_year = ? AND mr.revenue_month = ?""", code, y, m)
    old = cur.fetchone()
    want = (rec["revenue"], rec["revenue_mom"], rec["revenue_yoy"])
    if old is not None:
        assert tuple(None if v is None else float(v) for v in old) == tuple(None if v is None else float(v) for v in want), f"停：{code} {y}/{m:02d} 已有不同的值 {tuple(old)}"
        skip.append(f"{code} {y}/{m:02d}"); continue
    rows.append((y, m, {"stock_code": code, **rec}))
for y, m, r in rows:
    print(f"  {'寫入' if WRITE else '將寫入'}：{r['stock_code']} {y}/{m:02d} 營收 {r['revenue']:,} 千元 月增 {r['revenue_mom']} 年增 {r['revenue_yoy']}")
print(f"  合計 {len(rows)} 格；已有同值略過 {len(skip)} {skip}；還沒有來源 {len(todo)} {todo}")
if WRITE and rows:
    assert all((r["stock_code"], y, m) in WL for y, m, r in rows) and not todo
    try:
        for y, m in sorted({(y, m) for y, m, _ in rows}):
            cur.execute(MERGE, db.to_json([r for yy, mm, r in rows if (yy, mm) == (y, m)]), y, m, y, m)
        cur.execute("SELECT COUNT(*) FROM monthly_revenue"); n1 = cur.fetchone()[0]
        assert n1 - n0 == len(rows), f"停：列數增加 {n1 - n0} ≠ {len(rows)}"
        conn.commit()
    except Exception:
        conn.rollback(); raise
# 核對（SELECT）
cur.execute("SELECT COUNT(*) FROM monthly_revenue"); n1 = cur.fetchone()[0]
print(f"  monthly_revenue 列數 {n0:,} → {n1:,}（+{n1 - n0}）")
cur.execute("""SELECT s.stock_code, mr.revenue_year, mr.revenue_month, mr.revenue, mr.revenue_mom, mr.revenue_yoy, mr.created_at
               FROM monthly_revenue mr JOIN stocks s ON s.stock_id = mr.stock_id
               WHERE CAST(mr.created_at AS date) = CAST(GETDATE() AS date) AND mr.revenue_year = 2025 ORDER BY 1, 3""")
today = cur.fetchall()
print(f"  今天寫入的 2025 年列：{len(today)}"); [print("   ", tuple(r)) for r in today]
assert all((r[0], r[1], r[2]) in WL for r in today), "停：今天有白名單以外的 2025 列"
cur.execute("""WITH b AS (SELECT stock_id, MIN(revenue_year * 12 + revenue_month - 1) lo, MAX(revenue_year * 12 + revenue_month - 1) hi FROM monthly_revenue WHERE revenue_year >= 2025 GROUP BY stock_id),   -- 分析師定義：2025 起各檔最早到最晚月份之間
               n AS (SELECT TOP 1000 ROW_NUMBER() OVER (ORDER BY (SELECT 1)) - 1 k FROM sys.all_objects)
               SELECT s.stock_code, (b.lo + n.k) / 12, (b.lo + n.k) % 12 + 1 FROM b JOIN n ON b.lo + n.k <= b.hi JOIN stocks s ON s.stock_id = b.stock_id
               WHERE NOT EXISTS (SELECT 1 FROM monthly_revenue mr WHERE mr.stock_id = b.stock_id
                     AND mr.revenue_year * 12 + mr.revenue_month - 1 = b.lo + n.k) ORDER BY 1, 2, 3""")
gaps = [f"{c} {y}/{m:02d}" for c, y, m in cur.fetchall()]
print(f"  2025 起缺月（分析師定義）：{len(gaps)} 格 {gaps}")
conn.close()
```

## 附錄 B：`rev_114_3.json`、`rev_114_6.json` 的必要內容（腳本只讀 `total`、`record`）

```json
{"url_month": "sii 114/3", "total": 1082, "record": {"2236": null, "6467": {"revenue": 1222, "revenue_mom": -20.23, "revenue_yoy": null}, "7710": {"revenue": 150905, "revenue_mom": -1.04, "revenue_yoy": 37.51}}}
{"url_month": "sii 114/6", "total": 1088, "record": {"2236": {"revenue": 528213, "revenue_mom": -36.98, "revenue_yoy": 284.59}, "6467": {"revenue": 0, "revenue_mom": -100.0, "revenue_yoy": null}, "7710": {"revenue": 137835, "revenue_mom": -23.3, "revenue_yoy": -12.93}}}
```

## 決定（2026-12-20，使用者授權照預設）
- D780～D783 全部 A（舊測試共 13 行，含 `test_iter98:129`，照傾向同意）。交給 PG（含 backup、回補、匯出 1 次）。
