# 第 58 輪｜PG：實作紀錄（收集穩健性小修：F58-1 資產負債表自動補、F58-2 休市表新鮮度、F58-3 check 列最近失敗的收集）

- 撰寫日期：2026-12-02（週三）23:05～23:20 台北時間。
- 依據：`58/02-pm.md`（驗收 46 條、PG 上線步驟）、`58/03-design.md`（含文末使用者決定：D312 = A 測試照設計 454 行、D313 = A `pyodbc.Error` 不另攔）、`58/03-design.diff`（725 行）。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 本輪不改表、不需匯出：沒有跑 `backup`、`setup-db`、`collect`、`catch-up`、`history`、`export`；**0 個外部請求**；資料庫只有唯讀 `check` 一次（驗收 44）。
  - 沒有開任何 port；使用者的 `twstock serve`（PID 4743）全程沒有碰。

---

## 〇、執行前

- `pgrep -fl twstock`：只有 PID 4743（`twstock serve`），沒有收集在跑。
- `git status --short` 只有 `?? docs/iterations/58/`。
- `git apply --check docs/iterations/58/03-design.diff` 通過。

## 一、套用

- `git apply docs/iterations/58/03-design.diff`，沒有警告，**沒有手動修改程式與測試**。
- `git diff --numstat` 與新檔：

  | 檔案 | 加／減 | 設計第二節 |
  |---|---|---|
  | `twstock/health.py` | 43／1 | 43／1 |
  | `twstock/collectors/catchup.py` | 16／3 | 16／3 |
  | `twstock/tradingcal.py` | 10／5 | 10／5 |
  | `README.md` | 4／2 | 4／2 |
  | `docs/iterations/README.md` | 1／0 | 1／0（PG 在同一行句尾補 PG 一句，仍是 1／0） |
  | `tests/test_iter58.py`（新） | 454 行 | 454 |
  | 舊測試 | **0／0** | 0／0 |

- 程式合計 +69／−9，和設計相同。
- `site/`、`export.py`、`financials.py`、`balance.py`、`fetch.py`、`db.py`、`__main__.py`、`docs/dblayout.md` 都沒有改動（`git diff --numstat` 只列上面 5 個檔；驗收 41、43）。
- 本輪沒有改 js／css，`?v=` 不需更新。

## 二、測試

- `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：**58 個檔，0 FAIL**。
- `test_iter58`：8 個 test（`test_plan`、`test_gap`、`test_world`、`test_state`、`test_report`、`test_calendar`、`test_docs_words`、`test_contrast`）全部 ✅；反證 **26 個全部擋下**。
- PG 在 `docs/iterations/README.md` 補句後再跑一次 `test_iter58`，通過。

## 三、唯讀 `check`（驗收 45）

- 2026-12-02 23:11 執行 `python3 -u -m twstock check`，回傳碼 **0**。要點：
  - 開頭：近 20 個交易日 2026-11-05 ～ 2026-12-02；最後一次收集 2026-12-02 22:17（collect --catch-up，有新資料）；排程未安裝。
  - 32 列資料集全部 ✅ 正常；ℹ️ 投信沒有持股明細 2 筆（00411A、00988A 11/26，既有）。
  - 處置／注意股 12/02 22:15、除權息事件至 12/02、除權除息預告上市 59／上櫃 65、集保 11/27、重大訊息上市 125／上櫃 58、當沖 12/02、月營收 2026/11 已收 49 家（⏳ 公布期間）、第 3 季財報 2026Q3 已收 1,987 家、金融業 38／38、✅ 已齊。
  - **沒有「⚠️  最近收集失敗：…」行**（`days[-1]` = 12/02，12/02 00:00 之後沒有含 7 個鍵失敗的 abnormal 收集）。
  - 結果行：**`結果：無異常`**，沒有加註，和改前格式相同。
- 對照驗收 45：✅。

## 四、驗收對照（46 條）

| 驗收 | 結果 | 依據 |
|---|---|---|
| 1～5 `make_plan`／`plan_is_empty` | ✅ | `test_plan` 12 例＋反證 1～5；初始 dict 錨字串、`plan_for_date` 無 `balance` |
| 6 缺口查詢 | ✅ | `test_gap`（sqlite 實跑 3／0／1／None）＋反證 6、7 |
| 7 只在 catch-up、窗口內查 | ✅ | `test_world`（12/07 與 `collect --date` 0 次查詢） |
| 8 永久缺口不重抓 | ✅／⏳ | `test_plan` 逐日檢查 2026～2027 不回到已結束季別 ✅；實際值 2026Q3 = 0、2025Q3 = 1 的唯讀 SELECT 留給 QA ⏳ |
| 9～15 執行與結果 | ✅ | `test_world`（順序、2 個請求、上市失敗上櫃不發、`_dead_hosts` 0 請求、⚠️＋❌、通知、`changed`、tuple 只 1 次、`_undated_counts` 不變）＋反證 8～11；`financials.py`、`balance.py` 0 行 |
| 16 `balance_on` | ✅ | `test_state`＋反證 12 |
| 17 11/30 情境重演 | ✅ | `test_world` |
| 18 舊假世界不變 | ✅ | `test_iter01`～`test_iter57` 全過 |
| 19～23 `calendar_due` | ✅ | `test_calendar` 10 例（含實際資料 5 個時間點、跨年、`[]`、只有 `adhoc`、`test_iter03` 2 例）＋反證 14、15；`test_iter03` 通過 |
| 24～26 `update_calendar` | ✅ | `test_calendar` 四情境訊息逐字、回傳 None、2026 列保留＋反證 16～18 |
| 27 休市表 0 請求 | ✅（假世界）／⏳ | `test_calendar` 12/03 17:30、12/31 22:30、2027-01-02 22:14 0 個請求；實際排程併入驗收 46 由使用者看 |
| 28 檔頭 2 行 | ✅ | `test_calendar` 逐字 |
| 29～38 `check` | ✅ | `test_state`、`test_report`（範例重演 4 個時間點逐字、邊界 00:00／23:59、` 等 5 次`、結尾、回傳碼、👉 在最後）＋反證 13、19～25；舊測試手寫 state 輸出不變（`test_iter04`、`10`、`24`、`53`、`54` 通過） |
| 39 舊測試 0 行 | ✅ | `git diff --numstat` 沒有 `tests/test_iter01`～`57` |
| 40 新測試與反證 | ✅ | 8 個 test、26 個反證 |
| 41 README 與文件 | ✅ | `test_docs_words` 逐字；`docs/dblayout.md`、`__main__.py` 0 行 |
| 42 用詞 | ✅ | `test_docs_words`＋第六節 grep |
| 43 其他檔 0 行 | ✅ | 第一節 |
| 44 0 請求、0 寫入 | ✅（PG 部分） | 只跑測試（假世界）與唯讀 `check` |
| 45 套用後 `check` | ✅ | 第三節 |
| 46 12/03 17:30 第一次排程 | ⏳ | 使用者看：沒有 🗓️／⚠️ 休市表行、請求數比改前少 1 |

- 統計：**✅ 44、⏳ 2（驗收 8 的實際值 SELECT 給 QA、驗收 46 給使用者 12/03 排程）、❌ 0**（驗收 8、27 的假世界部分已 ✅，實際面另列在 ⏳ 說明）。

## 五、和設計的差異

- 程式、測試：無，照 `03-design.diff` 原樣套用。
- 文件：`docs/iterations/README.md` 第 58 輪那一行（設計寫到設計為止）在句尾補 PG 一句，比照前幾輪由 PG 補寫；行數仍是 +1。

## 六、用詞檢查

- 以使用者指定 25 個詞 grep 本檔、`git diff` 新增行（`^+`）與 `tests/test_iter58.py`：
  - 本檔：0 命中。
  - `git diff` 新增行：只有 `README.md` `check` 說明那一整行裡既有的「有異常時印…指令」那個詞（第 58 輪前就在，設計第九節已說明；本輪新句 0 命中）。
  - `tests/test_iter58.py`：0 命中（詞表由舊測試匯入，不在本檔字面出現）；`test_docs_words` 掃描新字串通過。

## 七、發現的問題

- 無。沒有新待決事項，下一個 D 編號仍是 **D314**。
