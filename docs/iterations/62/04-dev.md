# 第 62 輪｜PG：實作紀錄（check 小補充：F62-1 季報行資產負債表、F62-2 網站匯出失敗行、F62-3 資料缺口過大失敗行、F62-4 公司基本資料一行）

- 撰寫日期：2026-12-04（週五）22:37～22:50 台北時間。
- 依據：`62/02-pm.md`（驗收 58 條、PG 上線步驟）、`62/03-design.md`（第十節 PG 步驟；文末使用者決定 D365 = A，與第 61 輪 PG 補句後的上下文更新註記）、`62/03-design.diff`（615 行）。
- 前提：第 61 輪已套用、QA 通過並 commit＋push（45d0d17）。
- 守則：
  - 沒有讀、印、複製 `.env`；沒有 git commit／push／stash／checkout／reset（`git apply` 只套用到工作目錄）。
  - 本輪不改表、不需匯出：沒有跑 `backup`、`setup-db`、`collect`、`catch-up`、`history`、`export`；**0 個外部請求**；資料庫只有唯讀 `check` 兩次（套用前、後）與唯讀 SELECT 一次。
  - 沒有開任何 port；使用者的 `twstock serve`（PID 4743，8000）全程沒有碰。

---

## 〇、執行前

- `pgrep -fl twstock`：只有 PID 4743（`twstock serve`），沒有收集或匯出在跑。
- `git status --short` 只有 `?? docs/iterations/62/`；HEAD = 45d0d17（第 61 輪）。
- 套用前唯讀 `python3 -u -m twstock check`（22:37，**回傳 0**）：已含 12/04 晚 run 42（22:08 結束）的資料；尾段見第三節。

## 一、套用

- `git apply --check docs/iterations/62/03-design.diff` 通過 → `git apply`，沒有警告，**沒有手動修改程式與測試**。
- `git diff --numstat` 與新檔：

  | 檔案 | 加／減 | 設計第一節 |
  |---|---|---|
  | `twstock/health.py` | 68／3 | 68／3（767 → 832 行） |
  | `twstock/collectors/catchup.py` | 1／0 | 1／0 |
  | `README.md` | 2／0 | 2／0 |
  | `docs/iterations/README.md` | 1／0 | 1／0（PG 在同一行句尾補 PG 一句，仍是 1／0） |
  | `tests/test_iter62.py`（新） | 422 行 | 422 |
  | 舊測試 | **0／0** | 0／0 |

- 程式合計 +69／−3，和設計相同；`health.py` 淨 +65（驗收 46 上限 70）。
- `catchup.py` `git diff -U0` 只有 1 個 `+` 行、沒有 `-` 行：`detail.update({"gap": [str(gap_hint), str(plan["days"][0])]} if gap_hint else {})`（驗收 22）。
- `site/`、`export.py`、`db.py`、`fetch.py`、`__main__.py`、其他 `collectors/`、`docs/dblayout.md`、`tests/test_iter01～61.py` 都沒有改動（`git diff --stat` 對這些路徑為空；驗收 43）。
- 本輪沒有改 js／css，`?v=` 不需更新。

## 二、測試

- `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`：**62 個檔，0 FAIL**。
- `test_iter62`：7 個 test（`test_balance`、`test_state`、`test_lines`、`test_world`、`test_profile`、`test_docs_words`、`test_contrast`）全部 ✅；反證 **24 個全部擋下**。
- PG 在 `docs/iterations/README.md` 第 62 輪那行補句後再跑一次 `test_iter62`，通過（第六節）。

## 三、唯讀 `check` 前後比較（驗收 48～52）

- 套用前 22:37、套用後 22:39，兩次**回傳碼都是 0**。`diff` 只有三處（第一處是開頭時間）：

```
1c1
< 📋 資料完整性檢查：近 20 個交易日 2026-11-09 ～ 2026-12-04（現在 2026-12-04 22:37，台灣時間）
---
> 📋 資料完整性檢查：近 20 個交易日 2026-11-09 ～ 2026-12-04（現在 2026-12-04 22:39，台灣時間）
45a46
> 公司基本資料：上市 1,098 家（出表 12/03）、上櫃 900 家（出表 12/04）
47c48
< 第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊
---
> 第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家
```

- 套用後尾段：

```
當沖最新：上市 2026-12-04（1,250 筆）、上櫃 2026-12-04（860 筆）；參考值（未到 T+2）：12/03、12/04
公司基本資料：上市 1,098 家（出表 12/03）、上櫃 900 家（出表 12/04）
月營收 2026/11：已收 224 家（前一月 1,972 家的 11%），⏳ 公布期間（每月 10 日前）
第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家

結果：無異常
```

- 唯讀 SELECT（22:40）對照：
  - `fin_latest_quarter(2026-12-04)` = `(2026, 3, True)`；`quarterly_balance` 2026Q3 **1,988** 家；`balance_gap(cur, 2026, 3)` = **0** → 後綴 `；資產負債表 1,988 家`，沒有缺口段（驗收 50 ✅）。
  - `company_profile` 分組：`TWSE 2026-12-03 1,098`、`TPEx 2026-12-04 900`，各市場只有一個出表日期（`k` = 0，沒有「另 N 家」段）；上市出表 12/03 到 `days[-1]` 12/04 lag 1，沒有 ⚠️；位置在當沖之後、月營收之前（驗收 51 ✅）。PM 00:10 參考值是 12/02／12/03，12/04 晚 run 42 之後兩市場出表日期各前進 1 天，屬正常（PM 二之九第 12 點）。
  - `collect_runs` 最新 run 42（12/04 22:05:48～22:08:22，ok，new_data 1，匯出 31.0 秒）、run 41（12/03，ok，31.7 秒）；12/04 00:00 以來 abnormal **0 筆**；`abnormal AND new_data = 1 AND export_seconds IS NULL` **0 筆**；`detail` 含 `"gap"` **0 筆** → 沒有任何「⚠️  最近收集失敗」行，結果行與套用前相同（驗收 52 ✅）。

## 四、驗收對照（58 條）

| 驗收 | 結果 | 依據 |
|---|---|---|
| 1～8 F62-1 季報行資產負債表 | ✅ | `test_balance`（`check_count`、`check_note` 五例逐字、四季季底、季別、`balance=None`／`financials=None`、`financials_status` 等原始碼 sha1）＋反證 1～6；套用後 `check` 實際行（第三節） |
| 9～16 F62-2 網站匯出 | ✅ | `test_state`、`test_lines`（之後已成功／等於／早於／None、4 次、邊界、資料集＋匯出同一筆 `k = 2`、`test_iter58` `RUNS` 不多行）＋反證 7～12；`test_iter24` 通過 |
| 17～22 F62-3 資料缺口過大 | ✅ | `test_world`（假世界 `detail["gap"]` = `["2026-10-05", "2026-10-29"]` 與終端機指令相同、沒有缺口 `detail` 不變、`collect --date` 不寫）、`test_state`、`test_lines`＋反證 13～17；`catchup.py` +1／−0 |
| 23～31 F62-4 公司基本資料 | ✅ | `test_profile`（`profile_line` 12 例逐字、位置、⚠️ 仍回傳 0、`profile=None`、第 3 輪假世界 `run_check`）＋反證 18～22；`test_iter03`、`test_iter43`、`test_iter53` 通過 |
| 32～35 共用 | ✅ | `check_lines`、`check_result` |
| 36、37 `load_state` | ✅ | `check_state`＋反證 23 |
| 38 原始碼錨點 | ✅ | `test_docs_words`（第 58 輪反證錨各 1 處、`    note = ` 1 行）；`test_iter40`、`43`、`53`、`54`、`58` 通過 |
| 39 舊測試 0 行 | ✅ | `git diff --numstat` 沒有 `tests/test_iter01`～`61` |
| 40 與第 61 輪疊加 | ✅ | 正式專案（已含第 61 輪）`git apply --check` 通過、62 檔 0 FAIL |
| 41、42 文件與用詞 | ✅ | `test_docs_words`＋第六節 grep；`README.md:51` 不變 |
| 43 其他檔 0 行 | ✅ | 第一節 |
| 44、45 新測試與反證 | ✅ | 7 個 test、24 個反證；不連網、不連資料庫 |
| 46 行數 | ✅ | `health.py` 淨 +65、`catchup.py` +1 |
| 47 0 請求、0 寫入 | ✅（PG 部分） | 只跑測試（假世界）、唯讀 `check` 兩次、唯讀 SELECT |
| 48 套用前 `pgrep` | ✅ | 第〇節 |
| 49 回傳碼相同 | ✅ | 前後都是 0 |
| 50 季報行尾 | ✅ | 1,988 家、缺口 0 |
| 51 公司基本資料 | ✅ | 上市 12/03 1,098、上櫃 12/04 900，沒有 ⚠️ |
| 52 最近收集失敗 | ✅ | 12/04 00:00 以來沒有 abnormal，沒有失敗行 |
| 53 下次收集後出表日期前進、家數同 🏢 行 | ⏳ | 下次每晚收集（使用者手動執行）後 |
| 54 第一次真的匯出失敗／資料缺口 | ⏳ | 目前 0 筆實例 |
| 55 2027-01-15 起年報窗口缺口說明 | ⏳ | |
| 56 12/07 起仍顯示 2026Q3、不出現「每天會自動補抓」 | ⏳ | |
| 57 上市出表日期停住 ⚠️ | ⏳ | |
| 58 一週內沒有公司基本資料 ⚠️ 誤報 | ⏳ | |

- 統計：**✅ 52、⏳ 6（驗收 53～58，上線後由使用者看，QA 列入待確認）、❌ 0**。

## 五、和設計的差異

- 程式、測試：無，照 `03-design.diff` 原樣套用。
- 文件：`docs/iterations/README.md` 第 62 輪那一行（設計寫到設計為止）在句尾補 PG 一句，比照前幾輪由 PG 補寫；行數仍是 +1。
- 設計第一節、第四節寫 `test_iter62`「6 個 test」，實際檔案是 7 個（表格列出的 `test_contrast` 也算一個）；只是設計文字的計數，內容一致。

## 六、用詞檢查

- 以使用者指定 25 個詞 grep 本檔、`git diff` 新增行（`^+`）、`docs/iterations/README.md` 第 62 輪那行（含 PG 補句）：0 命中（「借券賣出」例外，本輪沒有出現）。
- `test_iter52.ADVICE` 的「強」：本輪名稱寫「check 小補充」（D365 = A），README 兩行與 `docs/iterations/README.md` 第 62 輪那行沒有「強」；補句後再跑 `test_iter62` 通過。

## 七、發現的問題

- 無。沒有新待決事項，下一個 D 編號仍是 **D371**。
