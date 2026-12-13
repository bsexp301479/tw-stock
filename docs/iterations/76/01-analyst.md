# 第 76 輪｜股票分析師：收集紀錄 items、warnings 訊息也改用 err_line（Q74-1）

- 時間：2026-12-10（四）23:30～，台北時間；HEAD = 05e9a44（第 74 輪已 push）。工作目錄：第 75 輪 `03-design.diff` 已設計完成、**尚未套用**（`docs/iterations/75/` 未追蹤）；本輪只新增本檔。
- 起因：使用者在場，選定 **Q74-1**：`collect_runs.detail` 裡 `items[].m`（抓取失敗那幾天的訊息）與 `warnings`（休市表更新失敗）仍存原文，改成和第 74 輪 `errors` 一樣用 `health.err_line`（只留第一行、遮帳密與密碼原文、最多 120 字）。D 由使用者決定，本文只列待決事項與傾向。
- 限制：第 75 輪 diff 會改 `export.py`、`site/`、18 個舊測試、`README.md`、`docs/iterations/README.md`、`docs/dblayout.md`。本輪**只改收集程式**（`twstock/collectors/catchup.py`；`health.py` 0 變更），不碰 `site/`、`export.py`、`docs/dblayout.md`。
- 依據：
  - 文件：`74/01-analyst.md`（1-2 訊息來源表、2-3 方案 B、六 舊測試）、`74/02-pm.md`（Q74-1、Q74-2、R309、R310）、`74/03-design.md`（`test_source` 的 `KEEP`、改前重建雜湊）、`74/04-dev.md`、`74/05-qa.md`；`75/03-design.md`、`75/03-design.diff`（檔案清單）。
  - 程式（只讀）：`twstock/collectors/catchup.py`（`:383～387` `detail` 組成、`:295` `update_calendar`、`:422` 通知文字）、`twstock/health.py`（`:161～181` `evaluate`、`:205～233` `problem_lines`、`:235～309` `load_state`、`:326～334` `SECRET`／`err_line`、`:550` 警告行）、`twstock/tradingcal.py:99～131`（`update_calendar` 的 `except Exception` 組警告字）。
  - 測試錨點：`test_iter74`（`OLD_C`、`KEEP`、`check_source`、`test_contrast`）、`test_iter62:236～240`（`test_world` 逐字鎖 warnings 那兩行＋`GAP_LINE`）、`test_iter03:1170～1193`（休市表失敗寫進 `warnings`）、`test_iter24:349～388`（`load_state` 的 `warnings`）、`test_iter40/43/53/54`（同一份程式跑兩次比 `d["items"]`）。
- 資料：**唯讀 SELECT**（專案 `db.connect()`，沒有讀、印、複製 `.env`）。腳本 scratchpad `an76/ro76.py`：`load_state` 同一句 SQL（由原始碼取出，確認以 `SELECT` 開頭）＋`SELECT run_id, finished_at, outcome, detail FROM collect_runs`。**沒有寫資料庫；外部請求 0 次；沒有執行 collect／catchup／history／export／setup-db／backup；沒有 git 寫入。**
- 副本（scratchpad `an76/`；`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`；副本內 `git init` 以 HEAD 為基準後 `git apply` 第 75 輪 diff；測試一律 `DB_SERVER=127.0.0.1,9 python3 -u`，副本不連資料庫）：
  - `base/`＝HEAD＋第 75 輪 diff：`test_iter01`～`test_iter75` 共 75 檔 **0 FAIL**（2 分 21 秒）。
  - `proto/`＝`base/`＋本輪傾向做法（`an76/protoA.diff` 程式、`an76/protoA_oldtests.diff` 舊測試；合併成可 `git apply` 的 `an76/proto76.diff`，69 行）：結果見第四節。
  - `protoB/`＝`base/`＋D499 方案 B（`an76/protoB.diff`）。
  - `an76/verify76.py`：同一個假世界在 `base/`、`proto/` 各跑一次，比較 `detail`、終端機輸出、`check` 警告行（`verify_base.txt`、`verify_proto.txt`）。
  - 原型沒有寫進專案。
- 沒有使用任何 port（8001、8002 都沒開）；8000 是使用者的 `serve`，沒有碰。
- 新編號：目前最大 **R330**、**D497**（`75/02-pm.md`、`75/03-design.md`，下一個 D498）、**F75-4**、**Q75-7**。本文新增 **F76-1、F76-2**、**R331～R337**、**Q76-1**、**D498～D504**。
- 用詞：本文與原型新增文字已對 `test_iter61.WORDS`（含第 52、55、57、60 輪詞表）比對，0 命中（第九節）。

---

## 重點摘要

1. **程式只改 2 行**（`catchup.py:384`、`:386`，＋2／−2），`health.py`、`export.py`、`site/` 0 變更：
   - `items[].m`：只有抓取失敗（`reason[0] == "error"`）那種改成 `health.err_line(i.reason[1])`；「無資料」「筆數偏低」等固定字不動。
   - `warnings`：`[health.err_line(calendar_warning)]`。
2. **`check` 對現有紀錄逐字不變**：`health.py` 與 HEAD 逐位元組相同、舊紀錄不回寫；另以唯讀重算確認：現有 45 筆（run_id 1～46）中 `items` 只有 4 則「無資料」、抓取失敗訊息 **0 則**，`warnings` **0 則**；把它們照新寫法重寫後，`load_state` 全部鍵相同，逐筆當作「最新一筆」45 種情形 **0 種不同**。
3. **之後的新紀錄**：`check` 的「⚠️  最後一次收集的警告：…」那行變成單行、最多 120 字、帳密與密碼原文改成 `***`（改前在假世界中會把密碼原文與第二行一起印出，見 3-2）；`items` 沒有讀取端，只是存的內容變短。
4. **終端機輸出維持原文**：同一個假世界在改前、改後的完整終端機輸出雜湊相同（3 種休市表情形＋1 種抓取失敗）。Q74-2（終端機與 Mac 通知也遮）另列 D502，傾向不在本輪做。
5. **舊測試 6 行**（逐行見第五節）：`test_iter74.py` 5 行（`:35` 改前雜湊、`:41` `KEEP` 去掉兩項、`:157` `err_line(` 次數 2→4、`:212`、`:213` 兩項反證改成「改回原文」）、`test_iter62.py:239` 1 行。改完後 `proto/` 75 檔 **0 FAIL**。D499 方案 B（寫完再改寫）只要改 `test_iter74` 2 行，但程式要另加 3 行、同一個值寫兩次，傾向 A。
6. **與第 75 輪的相依**：檔案**完全不重疊**（第 75 輪動 `test_iter52～73` 中 18 檔、`export.py`、`site/`；本輪動 `catchup.py`、`test_iter62`、`test_iter74`）。本輪 diff 在 HEAD、HEAD＋75 都 `git apply --check` 通過；75→76、76→75 兩種順序都可依序套用，結果相同。唯一順序相依是之後 SA 加的 `README.md`、`docs/iterations/README.md` 第 76 輪行要接在第 75 輪行之後，所以 **第 75 輪先套用**（D504）。
7. **對 12/11 匯出確認沒有影響**：`export.py`、`site/` 不動，`detail` 不進匯出 JSON，請求數不變。

---

## 一、現況

### 1-1 `collect_runs.detail` 的 `items`、`warnings`（唯讀 SELECT，12/10 23:40，`an76/ro76.py`）

| 項目 | 實測 |
|---|---|
| 筆數 | 45 筆，run_id 1～46（沒有 4）；比第 74 輪多 1 筆（run 46，第 74 輪 push 後使用者手動收集） |
| `items` | 全部 4 則，都是 `abnormal`、`m = "無資料"`（3 字）；**沒有任何一則對得上同一筆的 `errors` 鍵**（＝抓取失敗原文 0 則） |
| `items[].m` | 最長 3 字、0 則含換行；`err_line` 後不同 0 則 |
| `warnings` | **0 則**（休市表更新從沒失敗過） |
| 模擬第 76 輪寫法重寫後 | `load_state` 全部鍵相同；把每一筆依序當作最新一筆（45 種），`load_state` 0 種不同 |

### 1-2 這兩個欄位的寫入與讀取（行號為 HEAD 05e9a44；第 75 輪不動這些檔案）

| 欄位 | 寫入 | 內容來源 | 讀取端 |
|---|---|---|---|
| `items[].m` | `catchup.py:384`：`"m": i.reason[1]`（只存 `status != OK` 的項目） | `health.evaluate`（`health.py:173`）抓取失敗時 `reason = ("error", str(err))`——`str(err)` 是**完整例外訊息**（可能多行、超過 120 字）；其他情形是「無資料」「上櫃本益比停在 10/29」這類固定字 | **沒有**（`load_state` 不讀 `items`；只存） |
| `warnings` | `catchup.py:386`：`[calendar_warning]` | `tradingcal.update_calendar`（`:126`）：`f"官方休市表更新失敗，{沿用已存的官方表／改用手寫表}：{e}"`，`except Exception` 攔**所有**例外（含 `FetchError`、解析錯誤、`MERGE` 的 `pyodbc` 錯誤） | `load_state`（`health.py:262`，只取最後一次收集）→ `check_report`（`health.py:550`）原樣印「⚠️  最後一次收集的警告：{w}」 |

- 同一個例外在記憶體中的其他用途（都**不受本輪影響**）：
  - 終端機：`problem_lines`（`health.py:228、230`）印 `reason[1]`；`_guard`／`collect_for_date` 的「⚠️  … 失敗：{e}」；`tradingcal.py:127` 印「⚠️  {warning}」。
  - Mac 通知：`catchup.py:422` 的 `problems` 用 `reason[1]`（`notify_state.json` 只存鍵）。
  - 結果判斷（`outcome`）、`errors`（第 74 輪已用 `err_line`）。
- `warnings` 的 `except Exception` 範圍比 `errors` 的 `_guard` 大：休市表的 `DELETE`／`MERGE` 若丟出 `pyodbc.Error`，訊息會進 `warnings`。`pyodbc` 訊息通常不含連線字串，但這是 `detail` 裡唯一可能收到資料庫錯誤原文的地方，也是本輪遮罩的主要預防對象。

---

## 二、做法（傾向）

### 2-1 `twstock/collectors/catchup.py`（F76-1；`an76/protoA.diff`，＋2／−2）

```
-              "items": [{"k": i.key, "d": str(i.date), "s": i.status, "n": i.n, "m": i.reason[1]} for i in items if i.status != health.OK]}
+              "items": [{"k": i.key, "d": str(i.date), "s": i.status, "n": i.n, "m": health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]} for i in items if i.status != health.OK]}     # 第 76 輪 Q74-1
     if calendar_warning:
-        detail["warnings"] = [calendar_warning]
+        detail["warnings"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors
```

- `health` 已匯入，不用加 import；`health.py` 0 變更（`err_line` 原樣沿用，寬度 120）。
- 只處理 `reason[0] == "error"`：固定字的 `reason` 本來就單行、短、沒有帳密，維持原樣，避免意外改到既有比對（`test_iter40/43/53/54` 比的是兩次執行的 `items`，兩次都用同一份程式，不受影響）。
- `err_line` 冪等；鍵、項目數、`s`、`n`、`d` 都不變。
- 把這 2 行換回原文後，`catchup.py` 與 HEAD 逐位元組相同（確認本輪只動這 2 行）。

### 2-2 兩個細節

| 細節 | 傾向做法 | 說明 |
|---|---|---|
| 空訊息的抓取失敗（例如 `ValueError("")`） | `m` 會是 `"str"` | `evaluate` 只存 `str(err)`，`err_line("")` 取的是字串的類別名稱。同一筆 `errors` 的值仍是 `ValueError`（第 74 輪）。要讓 `m` 也顯示 `ValueError`，見 D500 B |
| 警告的寬度 | 120 字（`err_line` 預設） | 前綴「官方休市表更新失敗，沿用已存的官方表：」19 字，訊息本身留約 100 字。休市表的 `FetchError` 訊息（例：`www.twse.com.tw 附屬查詢失敗（不重試，收集繼續）：HTTP 500（可能被限流）`）合計 67 字，不會被截。見 D501 |

### 2-3 不做的事

- 不改 `health.evaluate` 的 `reason`（它也給終端機與通知用，改了會連帶改終端機，與 Q74-2 的決定衝突）。
- 不回寫舊紀錄（現有 0 則需要處理）。
- 不改 `tradingcal.py`（終端機照舊印完整警告；本輪只管存進資料庫的那份）。
- 不改 `docs/dblayout.md`（欄位與鍵不變；第 75 輪 diff 也在改這個檔案，避免互相牽動，D503）。

---

## 三、`check` 輸出會不會改變

### 3-1 現有紀錄：逐字不變

- `health.py`、`export.py` 與 HEAD 逐位元組相同（`proto/` 與 `base/` 比對），舊紀錄不改寫：同一段程式讀同一份資料，`check` 輸出必然相同。
- 唯讀重算（1-1 表最後一列）：就算把現有紀錄照新寫法重寫，`load_state` 也 0 差異（因為抓取失敗原文與警告都是 0 則）。
- 不需要再跑 `python -m twstock check` 前後比對；這留給 PG（套用前後各一次，同第 74 輪 `pg74/check_before.txt`、`check_after.txt` 做法）。

### 3-2 之後的新紀錄（`an76/verify76.py`，假世界，假密碼 `hunter22`）

| 情形 | 存進 `detail`（改前） | 存進 `detail`（改後） | `check` 警告行 | 終端機 |
|---|---|---|---|---|
| `etf.TPEx` 某日抓取失敗：`FetchError("mopsov 連續失敗：連線 UID=sa;PWD=hunter22;" + "x"×150 + "\n第二行")` | `items[].m` 189 字、含密碼原文與換行 | 120 字、`UID=***;PWD=***;`、單行（與同筆 `errors` 的值相同） | 不適用（`items` 沒有讀取端） | 改前改後完整輸出雜湊相同（`46fda57fd1b3`） |
| 休市表解析丟出同類多行長訊息 | `warnings[0]` 含密碼原文與「\n第二行」 | 120 字、遮罩、單行 | 改前：**兩行**且含密碼原文；改後：單行 `⚠️  最後一次收集的警告：官方休市表更新失敗，沿用已存的官方表：UID=***;PWD=***;xxx…` | 相同（`4075cf844078`），仍印完整原文 |
| 休市表 `ValueError("")` | `官方休市表更新失敗，沿用已存的官方表：` | 相同（前綴非空，`err_line` 不變） | 相同 | 相同（`86428b1f7c5c`） |
| 休市表 HTTP 500（`test_iter03` 的情形） | `…：www.twse.com.tw 附屬查詢失敗（不重試，收集繼續）：HTTP 500（可能被限流）` | 相同（67 字、單行） | 相同 | 相同（`2d69f1cb7d3a`） |

- `check` 的結構、項數、回傳碼不變；只有警告訊息本身「多行／超過 120 字／含帳密」時那一行會不同，這正是 Q74-1 要的效果。

---

## 四、副本實測（全部 `DB_SERVER=127.0.0.1,9 python3 -u`）

| 副本 | 內容 | 結果 |
|---|---|---|
| `base/` | HEAD＋第 75 輪 diff | 75 檔 **0 FAIL** |
| `proto/` 只改程式 | `base/`＋2-1 的 2 行 | `test_iter62`、`test_iter74` FAIL（都是逐字鎖原始碼，行為測試通過） |
| `proto/` 程式＋舊測試 6 行 | 同上＋第五節 | 75 檔 **0 FAIL**；`test_iter74` 的反證 26 項全部仍擋下 |
| `protoB/`（D499 B） | `base/`＋寫完 `detail` 後另加 3 行改寫＋`test_iter74:35`、`:157` | 75 檔 **0 FAIL**（第一次草稿漏了「沒有警告時不寫鍵」，`test_iter03:1193` 擋下，修正後通過） |

套用順序（`an76/proto76.diff`＝程式＋舊測試，69 行）：

| 檢查 | 結果 |
|---|---|
| 在專案（HEAD，第 75 輪未套用）`git apply --check` | 通過 |
| 在 HEAD＋第 75 輪 `git apply --check` | 通過 |
| `git archive HEAD` → 套 75 → 套 76 | 通過；`catchup.py`、`test_iter62.py`、`test_iter74.py`、`export.py` 與 `proto/` 逐位元組相同；全部 `.py` 雜湊相同 |
| `git archive HEAD` → 套 76 → 套 75 | 通過 |

---

## 五、舊測試（逐行）

### 5-1 傾向（D498 A、D499 A）：6 行

| 檔名:行號 | 改前 | 改後 | 原因 |
|---|---|---|---|
| `tests/test_iter62.py:239` | `"    if calendar_warning:\n        detail[\"warnings\"] = [calendar_warning]\n" + GAP_LINE):` | `"    if calendar_warning:\n        detail[\"warnings\"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors\n" + GAP_LINE):` | 逐字鎖 warnings 兩行＋缺口行相鄰（同第 74 輪分析師 2-3 B 的預估） |
| `tests/test_iter74.py:35` | `OLD_C = "07e59819"                                       # 改前 catchup.py 的 sha1 前 8 碼` | `OLD_C = "bc69f3b8"                                       # 改前 catchup.py 的 sha1 前 8 碼（第 76 輪起含 items、warnings 兩行）` | 「把第 74 輪那行換回去」的重建檔現在含第 76 輪 2 行；`bc69f3b8` 是 `proto/` 實算值 |
| `tests/test_iter74.py:41` | `KEEP = ['"m": i.reason[1]} for i in items if i.status != health.OK]}', '        detail["warnings"] = [calendar_warning]\n',` | `KEEP = [` | 第 74 輪鎖「items、warnings 不變」（R310），本輪正是要改這兩處；`:42` 其餘 3 項（終端機兩行、`export_error`）照留 |
| `tests/test_iter74.py:157` | `… or cat.count("health.err_line(") != 2 or …` | `… or cat.count("health.err_line(") != 4 or …` | `catchup.py` 多 2 處 `health.err_line(` |
| `tests/test_iter74.py:212` | `    rows += [("items 的 m 也遮", check_source, '"m": i.reason[1]}', '"m": health.err_line(i.reason[1])}'),` | `    rows += [("items 的 m 改回原文", check_source, '"m": health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]}', '"m": i.reason[1]}'),` | 原反證的改前字串已不存在（`assert src.count(a) == 1` 會失敗）；改成反方向，反證數維持 26 |
| `tests/test_iter74.py:213` | `             ("warnings 也遮", check_source, "[calendar_warning]\n", "[health.err_line(calendar_warning)]\n"),` | `             ("warnings 改回原文", check_source, "[health.err_line(calendar_warning)]", "[calendar_warning]"),` | 同上 |

- `test_iter74.py:155` 的 docstring「items、warnings、終端機、export_error 不變」會變得不精確，但不影響測試；**傾向不改**（控制舊測試行數），由 PM 決定要不要算進來（＋1 行）。
- 其他讀 `warnings`／`items` 的舊測試不用改：`test_iter03:1187`（只看「官方休市表更新失敗」在不在）、`:1193`（沒有警告時沒有鍵）、`test_iter24:349～388`（手寫列餵 `load_state`）、`test_iter40:232`、`test_iter43:272`、`test_iter53:283`、`test_iter54:277`（同一份程式跑兩次比 `items`）。
- 第 75 輪 diff 動的 18 個舊測試與本輪的 2 個**不重疊**。

### 5-2 D499 = B 時：2 行

| 檔名:行號 | 改前 | 改後 |
|---|---|---|
| `tests/test_iter74.py:35` | `OLD_C = "07e59819"` … | 換成方案 B 實算的重建雜湊 |
| `tests/test_iter74.py:157` | `cat.count("health.err_line(") != 2` | `!= 4` |

---

## 六、本輪功能與行數估計（傾向）

| 編號 | 內容 | 檔案 | 行數 |
|---|---|---|---|
| F76-1 | `detail.items[].m`（只限抓取失敗）、`detail.warnings` 改用 `health.err_line`（Q74-1） | `twstock/collectors/catchup.py:384、386` | ＋2／−2 |
| F76-2 | 新測試 `tests/test_iter76.py`；`README.md` 測試清單 1 行＋第 76 輪說明 1 行；`docs/iterations/README.md` 第 76 輪 1 行（各角色完成後，接在第 75 輪行之後） | 測試、文件 | 新測試約 120～180；文件 ＋3 |
| 舊測試 | 第五節 | `test_iter62`、`test_iter74` | 6 行 |

- 合計：程式 2 行、測試約 130～190 行（含舊測試 6 行），遠低於上限（程式約 770、測試約 580）。
- **不改**：`health.py`、`export.py`、`site/`、`tradingcal.py`、`daily.py`、`db.py`（DDL）、`docs/dblayout.md`。不需要 `export`、`setup-db`；外部請求 0。

### 6-1 新測試 `test_iter76` 要涵蓋的（`verify76.py` 已驗證 1～4 的行為）

1. 假世界（`test_iter58.BalWorld`＋`test_iter74._run` 的 `etf=` 注入）：`etf.TPEx` 抓取失敗時，`items` 中該項的 `m == err_line(e)`、等於同筆 `errors[ETF_K]`；不含密碼原文、換行、≤ 120 字；其他項目的 `m`（「無資料」）與改前相同。
2. 休市表失敗（`test_iter03.CalBroken`＋mock `tradingcal.parse_holidays` 丟出含帳密、多行、超過 120 字的例外）：`warnings[0] == err_line(完整警告)`；HTTP 500 那種（`test_iter03` 情形）與改前逐字相同；沒有警告時沒有 `warnings` 鍵。
3. 終端機完整輸出與改前相同（同一世界跑改後、改前重建兩份，比完整 stdout）——鎖 R333。
4. `load_state`＋`check_report` 的警告行：改後單行、遮罩；舊紀錄（手寫含換行的 `warnings`）讀出與改前相同（`health.py` 不變）。
5. 原始碼：2 行逐字各 1 次、把 2 行換回後 sha1 == HEAD 的 `catchup.py`；`health.py`、`export.py` 不含「第 76 輪」；README、輪次行；用詞。
6. 反證（PM／SA 定）：`items` 全部項目都套 `err_line`（固定字項目若有空字串會變 `str`，需要一個能擋下的注入，或改以原始碼比對擋）；只處理 `warnings` 不處理 `items`（或相反）；寬度改 200；先截再遮；`tradingcal.py` 的 print 也改成 `err_line`（終端機要維持原文）；讀取端 `health.py:550` 也套 `err_line`（D481 同理，不改讀取端）。

---

## 七、規則與風險（R331 起）

| 編號 | 項目 | 處理 |
|---|---|---|
| R331 | 舊紀錄不回寫 | 現有 `items` 抓取失敗原文、`warnings` 都是 0 則；讀取端不改，`check` 對舊紀錄逐字不變（3-1） |
| R332 | 只處理 `reason[0] == "error"` 的 `m` | 固定字不動；避免改到其他測試比對與日後語意（若之後新增別種 reason 字，不會被截） |
| R333 | 終端機、Mac 通知仍是完整原文 | `problem_lines`、`tradingcal.py:127`、`_guard` 的 print、通知文字都不動；新測試比完整 stdout（Q74-2、D502） |
| R334 | `check` 警告行之後最多 120 字、單行 | 這是目的；舊紀錄不受影響。若使用者需要完整警告，終端機仍有原文 |
| R335 | 與第 75 輪的套用順序 | 程式與舊測試檔案不重疊，兩種順序都能套用；文件行（README、輪次行）以 HEAD＋75 為基準，所以第 75 輪先套用（D504） |
| R336 | 12/11 匯出確認 | `export.py`、`site/` 0 變更、`detail` 不進匯出；匯出大小與耗時不受本輪影響 |
| R337 | `test_iter74` 的「改前重建」雜湊 | 之後若再改 `catchup.py`，`test_iter74:35` 每次都要跟著換雜湊（這是第 72～74 輪的通用做法，非本輪新增的負擔）；本輪新測試同樣做法時，PM 可考慮只比「換回後與某個已記錄雜湊相同」並在文件寫明 |

---

## 八、Q74-2（終端機輸出，另列）

- 現況：`_guard` 的「⚠️  {key} 失敗：{e}」、`execute_plan` 之後的「❌ {k}：{errors[k]}」、`problem_lines` 的 `reason[1]`、休市表「⚠️  官方休市表更新失敗…：{e}」、Mac 通知文字，都是完整例外訊息。
- 本輪：**全部維持原文**（3-2 表最後一欄：4 種情形改前改後完整輸出雜湊相同）。`test_iter74` 已有「終端機也遮」「❌ 行也遮」兩項反證鎖住前兩者。
- 若要做（D502 B）：至少 4 處 print＋通知文字；會動 `test_iter74` 的 `KEEP`（`:42`）、反證（`:209～210`）、`test_iter74.check_detail` 的「驗收 12」（`:120`），以及其他比對終端機輸出的舊測試（`test_iter58.check_world` 等），範圍明顯大於本輪；而且使用者排查時需要原文。**傾向留到使用者有分享畫面或導出 log 的需要時再做**，Q74-2 保留。

---

## 九、用詞檢查

- 掃描範圍：本文、`an76/protoA.diff`、`an76/protoB.diff`、`an76/protoA_oldtests.diff` 的新增文字。
- 詞表：`test_iter61.WORDS`（含 `T55.ADVICE`、`T57.WORDS`、`T52.ADVICE`、`T60.WORDS`）。
- 結果：0 命中。

---

## 十、待辦（新增）

| 編號 | 內容 | 時機 |
|---|---|---|
| **第 76 輪上線後確認** | 套用前後 `check` 輸出逐字相同（不計時刻行）；之後第一次休市表更新失敗或抓取失敗時，`warnings[0]`、`items[].m` ≤ 120 字、單行 | 套用後第一次手動收集 |
| Q74-1 | 本輪處理（F76-1），完成後關閉 | — |
| Q74-2 | 不變（D502 = A 時保留） | 使用者回饋 |
| **Q76-1** | `items[].m` 空訊息時存成 `str`（D500 = A 時）；若之後在意，改從 `errors` 取原例外 | 只記錄 |

---

## 十一、需要使用者決定的事項（D498 起；目前最大 D497）

| 編號 | 事項 | 選項 | 傾向 |
|---|---|---|---|
| **D498** | 範圍 | **A** `items[].m`（只限抓取失敗）與 `warnings` 都做；B 只做 `warnings`（`check` 會讀的那個，程式 1 行、舊測試 `test_iter62:239`＋`test_iter74:35、41、157、213` 共 5 行）；C 只做 `items`（程式 1 行、舊測試 `test_iter74:35、41、157、212` 共 4 行）；D 不做，關閉 Q74-1 | **A**：兩項同一個問題，一次收齊只多 1 行程式、1 行舊測試；之後 `detail` 裡所有例外訊息都是同一套處理 |
| **D499** | 寫法 | **A** 在組 `detail` 時直接處理（`catchup.py:384、386` 改字，舊測試 6 行）；B 組完 `detail` 後另加 3 行改寫（原 2 行不動，舊測試 `test_iter74:35、157` 2 行） | **A**：值只寫一次、讀程式就看得懂；B 雖少 4 行舊測試，但 `test_iter74.KEEP` 會繼續鎖住已不代表實際存值的舊寫法，之後讀程式容易誤會 |
| **D500** | `items[].m` 空訊息的顯示 | **A** `err_line(i.reason[1])`，空訊息存成 `str`（Q76-1 記錄）；B 改從同次 `errors` 取原例外：`health.err_line(errors.get((i.key, i.date)) or errors[i.key])`，和 `errors` 的值完全一致 | **A**：寫法短，不重複 `evaluate` 的查找規則；空訊息的抓取失敗實務上很少，同筆 `errors` 已有類別名稱 |
| **D501** | 警告的寬度 | **A** 120 字（`err_line` 預設，同 `errors`、`export_error`）；B 加寬（例如 200，`err_line(calendar_warning, 200)`），保留前綴後的訊息較多 | **A**：一致；休市表常見訊息 67 字不會被截 |
| **D502** | Q74-2：終端機與 Mac 通知也遮 | **A** 本輪不做，Q74-2 保留；B 一起做（至少 4 處程式＋多個舊測試，見第八節） | **A**：只在本機、排查需要原文；範圍與本輪不同 |
| **D503** | `docs/dblayout.md` 的 `detail` 說明 | **A** 不改（欄位與鍵不變；第 75 輪 diff 也改這個檔案）；B 補一句「items 的抓取失敗訊息、warnings 經 err_line」（`test_iter69:41` 的 `DBL_ROW` 要跟著改 1 行） | **A**：同第 74 輪 D484；說明寫在 README 第 76 輪那一行 |
| **D504** | 套用時機與順序 | **A** 第 75 輪套用（含回補與 export）之後，各角色完成即套用，不需 `export`／`setup-db`；B 先於第 75 輪套用（程式與舊測試可以，但文件行要改以 HEAD 為基準，第 75 輪的文件 hunk 會需要重新產生） | **A**：第 75 輪 diff 已完成，文件行以 HEAD＋75 為基準最省事；本輪不動匯出，對 12/11 確認沒有影響 |

## 使用者決定（2026-12-11，使用者授權各階段照預設決定）
- D498＝A、D499＝A、D500＝A、D501＝A、D502＝A、D503＝A、D504＝A（同意第五節逐行列出的舊測試 6 行；第 75 輪套用後再套本輪）。
