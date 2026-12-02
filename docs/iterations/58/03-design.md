# 第 58 輪 設計（SA）：收集穩健性小修（F58-1 資產負債表自動補、F58-2 休市表新鮮度、F58-3 check 列最近失敗的收集）

> 依 `02-pm.md`（驗收 46 條、D301～D311 全部 A、PM 自行決定 10 點照 PM）。原型做在 scratchpad 副本 `sa58/`（rsync 時排除 `.env`、`.git`、`_backups`、`_archive`、`logs`、`output`）。`03-design.diff` 是相對目前專案（HEAD 27661d3）的完整改動，已在專案根目錄跑過 `git apply --check`，通過，但沒有套用；另在第二份乾淨副本實際 `git apply`，結果和原型逐檔相同（`cmp`）。
> 本文件只描述資料收集與檢查流程，不涉及任何投資判斷。
> **不涉及資料表變更**：沒有新表、沒有改 DDL（`db.py` 0 行），`docs/dblayout.md` 不改。

## 一、守則與實測

- 本輪 SA **0 個外部請求、0 次連資料庫、0 次 `collect`／`export`／`setup-db`／`history`**；沒有讀 `.env`，沒有任何 git 寫入操作，沒有用任何 port。
- 專案目錄只新增本檔與 `03-design.diff`；所有程式與測試改動都在副本進行。
- 測試全部用假世界（`test_iter03` 的 `World`／`FakeCursor`、`test_iter52` 的 t163sb05 fixture、sqlite 記憶體資料庫），不連網。

## 二、改檔與行數（`03-design.diff` 725 行）

| 檔案 | 加 | 減 | 內容 |
|---|---|---|---|
| `twstock/health.py` | 43 | 1 | `RUN_FAILS` 常數、`balance_gap`、`load_state` 3 個新鍵、`check_report` 失敗行與結果行、新函式 `run_fail_lines` |
| `twstock/collectors/catchup.py` | 16 | 3 | 匯入 `collect_balance`；`make_plan` 參數 `bal`；`plan_is_empty`；`execute_plan` 補抓；`_run_locked` 查缺口、`changed`、`undated_errors` |
| `twstock/tradingcal.py` | 10 | 5 | 檔頭 2 行；`calendar_due`；`update_calendar` 的 ℹ️ |
| `README.md` | 4 | 2 | `:51` 句尾、`:211` 括號、測試清單 1 行、第 58 輪段落 1 行 |
| `docs/iterations/README.md` | 1 | 0 | 第 58 輪一行（寫到設計為止，PG、QA 再補） |
| `tests/test_iter58.py` | 454 | 0 | 新測試（8 個 test、26 個反證） |
| 舊測試 | **0** | **0** | — |

- 程式合計 **+69／−9（淨 +60）**，在 PM 估計 45～60 的上緣（上限約 770 以內）。
- `site/`、`export.py`、`financials.py`、`balance.py`、`fetch.py`、`db.py`、`__main__.py`、`docs/dblayout.md` 都是 0 行（驗收 43）。

## 三、F58-1：catch-up 補抓資產負債表

### 3-1 缺口查詢 `health.balance_gap(cur, y, q)`（驗收 6）

```python
def balance_gap(cur, y: int, q: int):
    row = cur.execute("SELECT OBJECT_ID('quarterly_balance')").fetchone()
    if not (row and row[0] is not None):
        return None
    return cur.execute("SELECT COUNT(*) FROM quarterly_financials f WHERE f.fin_year = ? AND f.fin_quarter = ? AND NOT EXISTS (SELECT 1 FROM "
                       "quarterly_balance b WHERE b.stock_id = f.stock_id AND b.fin_year = f.fin_year AND b.fin_quarter = f.fin_quarter)", y, q).fetchone()[0]
```

- 寫法比照 `news_exists`、`dt_state` 的 `OBJECT_ID` 判斷；表不存在 → None（R146）。
- SQL 不含 `fin_year, fin_quarter, COUNT`（`test_iter03:703`）；含 `SELECT COUNT(*) FROM`，第 3 輪假世界會回 0，但第 3 輪世界的 `OBJECT_ID` 先回 None，根本不會走到這一句。
- 兩張表都有 `stock_id INT`、`fin_year INT`、`fin_quarter TINYINT`（`db.py:471～476`、`:491～505`），`UQ_quarterly_balance (stock_id, fin_year, fin_quarter)` 讓 `NOT EXISTS` 走索引。

### 3-2 `_run_locked`（驗收 7）

```python
        else:
            fq = fin_quarter_for(now.date())          # 第 58 輪 F58-1：窗口外不查資產負債表缺口
            plan = make_plan(..., dt=dt[1] if dt[0] else None, bal=health.balance_gap(cur, *fq) if fq else None)
```

- 只在 catch-up 分支（`collect --date` 走 `plan_for_date`，0 次查詢）、而且今天在季報窗口內才查；窗口外 0 次查詢。
- 用 `health.balance_gap`（模組屬性）而不是 `from ..health import`：測試可直接 patch，也不必動既有的匯入行。

### 3-3 `make_plan`（驗收 1～4）

```python
    if fq and not plan["financials"] and state.get("financials_on") != now.date() and state.get("balance_on") != now.date() and bal:
        plan["balance"] = (*fq, bal)                # 第 58 輪 F58-1
```

- 放在季報判斷之後、`return plan` 之前，也就是 `if not days: return plan` 之後（休市日提前 return 時沒有這個鍵）。
- 條件 (a)～(e) 對應 `fq`、`not plan["financials"]`、`financials_on != 今天`（D310）、`balance_on != 今天`、`bal`（None 與 0 都不排）。
- **只在要排時才有 `balance` 鍵**：不排時 dict 和改前逐鍵相同（沒有多一個 `"balance": None`），所以舊測試比對整個 plan 的地方（例 `test_iter55:223` `{k: v ...} != base`）不受影響；所有讀取用 `plan.get("balance")`。
- 初始 dict 那行逐字不變（`test_iter40:519` 錨）；`plan_for_date` 不改（驗收 4）。
- 參數名 `bal`、值 `(年, 季, 缺的家數)`。

### 3-4 `plan_is_empty`（驗收 5）

- 改成 `... or plan.get("news_days") or plan.get("balance") or plan.get("dt_fix"))`。**`balance` 放在 `dt_fix` 之前**，是為了保留 `test_iter55:533` 反證替換的錨字串 ` or plan.get("dt_fix"))`（放在最後會讓那個反證找不到錨字串）。

### 3-5 `execute_plan`（驗收 9～12）

```python
    if plan.get("balance"):         # 第 58 輪 F58-1：單獨補抓資產負債表（失敗算異常；附掛在季報的仍只 ⚠️）
        y, q, n = plan["balance"]
        print(f"  📑 資產負債表 {y}Q{q}：有損益表、沒有資產負債表的公司 {n:,} 家，補抓上市、上櫃")
        if _guard("balance", errors, collect_balance, y, q, now.date()):
            undated["balance"] = str(now.date())
```

- 位置：季報那段之後、`if wrote_prices:`（`industry`、`chains`）之前。
- `first_seen` = 今天（PM 二之九第 8 點）。`collect_balance` 逐市場抓、各自 commit、失敗往外丟（`balance.py` 0 行），所以上市失敗時上櫃不發；`_guard` 攔 `FetchError`、`RuntimeError`、`PARSE_ERRORS`，印 `  ⚠️  balance 失敗：{e}`。
- 同次執行 mopsov 已在 `_dead_hosts` → `fetch.request` 直接丟 `FetchError`，0 個請求。
- 輸出例：`  📑 資產負債表 2026Q3：有損益表、沒有資產負債表的公司 3 家，補抓上市、上櫃`，之後是 `balance.py:98` 既有的 `    📑 TWSE 2026Q3 資產負債表：回應 N 家，新增或更正 M 家`。

### 3-6 `_run_locked` 結果（驗收 12、13、15）

```python
        changed = changed or bool(undated.get("balance"))      # 第 58 輪 D303：資產負債表補抓成功就匯出
        ...
        undated_errors = [k for k in errors if k in ("alerts", "events", "revenue", "financials", "industry", "chains")]
        undated_errors += [k for k in ("balance",) if k in errors]      # 第 58 輪 D302：單獨補抓失敗算異常
```

- `:352` 那個 tuple 逐字不變、全檔只出現 1 次（`test_iter40:516`、`test_iter43:520` 的 `src.count(a) == 1`）。
- 失敗 → `result = ABNORMAL`、印 `  ❌ balance：{e}`、`--notify` 通知 `balance 失敗`（既有迴圈，不另加程式）。
- `_undated_counts` 不變（`test_iter40:518` 錨），所以要另加 `changed` 那一行；補抓失敗時 `undated` 沒有 `balance`，不因此匯出。
- 附掛在 `collect_financials` 的 `collect_balance_safe` 完全沒動（R91，`test_iter52:242` 雜湊、`:548～549` 反證不變）。

### 3-7 `load_state` 的 `balance_on`（驗收 16）

- 新鍵以一行另設在 `news_*` 之後：`state["balance_on"], state["run_errors"], state["ok_at"] = None, [], {}`；初始 dict 那行與既有鍵的 `setdefault`／`is None` 判斷都沒動（key 順序：舊鍵在前、新 3 鍵在最後）。
- 迴圈內比照 `financials_on`：`if und.get("balance") and state["balance_on"] is None:`（新到舊，取最新一筆）。

### 3-8 每天的請求上限（驗收 10、11、17）

- 成功：`balance_on` = 今天 → 同一天之後的排程不排；同一天季報已成功（`financials_on` = 今天）也不排 → 成功時一天的資產負債表請求最多 2 個（附掛或單獨補抓擇一）。
- 失敗：沒有 `undated["balance"]`，同一天下一次排程再試（每次最多 4 次嘗試，和季報相同）。
- 永久缺口（官方一直沒有那家）：窗口內每天成功補抓一次（2 個請求、匯出一次），窗口結束後不再查（R143）。
- 驗收 8：`fin_quarter_for` 只回傳「今天所在窗口」的季別；2024 各季、2025Q1～Q3 的窗口都已結束，`test_plan` 逐日檢查 2026-01-01～2027-12-31 都不會得到這些季別。QA 另以唯讀 SELECT 核對 2026Q3 = 0、2025Q3 = 1。

## 四、F58-2：休市表新鮮度與 12 月 ℹ️

### 4-1 `calendar_due`（驗收 19～23）

```python
    fetched = [f for d, source, f in rows if source == "official"]
    this_year = any(source == "official" and d.year == now.year for d, source, _ in rows)
    return not this_year or (now.replace(tzinfo=None) - max(fetched)).days > CAL_REFRESH_DAYS
```

- 今年沒有官方列 → True；否則看「所有年度官方列」`fetched_at` 的最大值（`this_year` 為 True 時 `fetched` 一定非空）。
- 實際資料（2026 official 10/31 13:08、2027 official 12/02 22:15:20）：12/02 23:00、12/03 17:30、12/31 22:30 → False；2027-01-02 22:14 → 30 天 23:58 → False；22:16 → 31 天 → True。
- `test_iter03:244～249` 的 4 個斷言（同樣列在 `check_due`）結果不變。

### 4-2 `update_calendar`（驗收 24～27）

```python
            print(f"  🗓️  官方休市表：{sorted(years)} 年 {len(holidays)} 筆")
            kept = any(source == "official" and d.year == now.year for d, source, _ in rows)     # 第 58 輪：更新前已存今年官方列
            if now.year not in years and now.year + 1 in years and kept:
                print(f"  ℹ️  官方休市表已換成 {now.year + 1} 年，{now.year} 年沿用已存的官方表")
            elif now.year not in years:
                print(f"  ⚠️  官方尚未提供 {now.year} 年休市表")
```

- `rows` 是更新前讀到的列（和 `except` 分支的 `kept` 同一個算法）。
- 刪寫範圍不變：只刪回應有的年度；回應只有 2027 時 2026 的官方列保留，`closed_from_rows` 對 2026 的結果和改前相同。
- ℹ️ 只印、不回傳：`update_calendar` 仍回傳 None，不會進 `detail.warnings`；失敗分支文字與回傳值不變。
- 12/03 起到 2027-01-02 22:15 前 `calendar_due` 為 False → 休市表 0 個請求（改前每次 1 個）。

### 4-3 檔頭（驗收 28）

- `tradingcal.py:4` 一行換成 PM 二之一 B 的 2 行（逐字）。

## 五、F58-3：`check` 列最近失敗的收集

### 5-1 `RUN_FAILS` 常數（`health.py`，放在 `REVENUE_DUE_DAY` 之後）

```python
RUN_FAILS = {"alerts": ("處置／注意股", "alerts"), "events": ("除權息事件", "events_to"), "revenue": ("月營收", "revenue"),
             "financials": ("季報", "financials"), "balance": ("資產負債表", "balance"), "industry": ("產業別", None), "chains": ("產業鏈", None)}
```

- 鍵順序就是輸出順序；第 2 項是「之後成功」依據的 `detail.undated` 鍵，None 表示不加結尾（PM 二之一 C 表）。

### 5-2 `load_state`（驗收 29）

```python
        errs = {k: v for k, v in (d.get("errors") or {}).items() if k in RUN_FAILS}         # 第 58 輪 F58-3
        if errs and len(extra) > 1 and extra[1] == ABNORMAL:
            state["run_errors"].append((finished, errs))
        for k, (_, u) in RUN_FAILS.items():
            if u and und.get(u):
                state["ok_at"].setdefault(k, finished)
```

- `run_errors`：abnormal 紀錄中 7 個鍵的失敗，新到舊；日資料（tuple 鍵字串、`prices.*`、`futures`、`index.TPEX`、`dt_fix.*`）與 isolated 鍵（`notices.*`、`tdcc`、`news.*`、`news_days`）自然不在 `RUN_FAILS` 裡；7 個鍵都沒有的紀錄不收。
- `ok_at`：7 個鍵中有依據的 5 個，取最新一次成功的 `finished_at`。
- 3 欄、4 欄的舊測試列：`len(extra) > 1` 不成立 → 不收、不丟例外（比照 `export_failed`）。

### 5-3 `check_report` 與新函式 `run_fail_lines`（驗收 30～38）

```python
    fails = run_fail_lines(state, days[-1]) if "run_errors" in state else []      # 放在月營收、季報兩行之後
    out += fails
    lines = problem_lines(items, state.get("last_run"))
    ...
    note = (f"（另有最近收集 {len(fails)} 項失敗，見上方 ⚠️）" if abnormal else f"（最近收集有 {len(fails)} 項失敗，見上方 ⚠️）") if fails else ""
    out.append((f"\n結果：異常 {abnormal} 項" if abnormal else "\n結果：無異常") + note)
```

- `run_fail_lines(state, last_day)`：取 `finished_at >= datetime.combine(last_day, time(0, 0))` 的紀錄，依時間排序（舊到新）；每個鍵一行：
  - 時間清單：`%m/%d %H:%M`，以 `、` 連接，超過 3 次只列最舊 3 次＋` 等 {總次數} 次`。
  - 訊息：最新一次失敗的第一行（`splitlines()`）前 120 字，不加省略號。
  - 結尾：有依據的鍵，`ok_at[鍵]` 晚於最新一次失敗 → `；之後已成功（MM/DD HH:MM）`，否則 `；之後還沒有成功紀錄`；`industry`、`chains` 沒有結尾。
- 失敗行**不放進 `lines`**：不影響 ❌ 計數、`suggest`、回傳碼；有 ❌ 時 👉 仍是最後一行。
- `state` 沒有 `run_errors` 鍵（舊測試手寫的 state）→ `fails = []`，輸出逐字和改前相同。
- 抽成 `run_fail_lines` 是為了讓 `check_report` 只多 4 行，也方便單獨測邊界。`run_check` 不改。

### 5-4 範例重演（以 run 34～40 的時間做假紀錄，`test_report` 實跑）

| 執行 `check` 的時間 | `days[-1]` | 失敗行 | 結果行 |
|---|---|---|---|
| 11/30 23:59 | 11/30 | `⚠️  最近收集失敗：季報，11/30 22:44、11/30 23:56，訊息：mopsov.twse.com.tw 連續失敗，…（120 字）；之後還沒有成功紀錄` | `結果：無異常（最近收集有 1 項失敗，見上方 ⚠️）` |
| 12/01 09:00 | 11/30 | 同上 | 同上 |
| 12/01 23:10 | 12/01 | `⚠️  最近收集失敗：月營收，12/01 21:47，訊息：…；之後已成功（12/01 22:56）` | 同上 |
| 12/02 23:00 | 12/02 | 沒有 | `結果：無異常`（逐字和改前相同） |

## 六、README 與文件（驗收 41、42）

- `README.md` 4 處逐字照 PM 二之一 D：`:51` 句尾接第 58 輪那句；`:211` 括號；測試清單在 `test_iter57` 之後加 1 行；第 58 輪段落在第 57 輪段落之後。
- `docs/iterations/README.md`：第 57 輪之後加第 58 輪一行（寫到設計為止）。
- `__main__.py` 說明不改（PM 二之九第 7 點）。

## 七、測試

### 7-1 副本實跑

- 套用前（baseline）：`test_iter01`～`test_iter57` **57 檔 0 FAIL**。
- 套用原型後：`for f in tests/test_iter*.py; do python3 $f >/dev/null 2>&1 || echo FAIL $f; done` → **58 檔 0 FAIL**（含 `test_iter58`）。
- 第二份乾淨副本 `git apply 03-design.diff` 後，6 個檔案與原型逐檔相同，`test_iter58` 通過。

### 7-2 舊測試錨點核對（二之六風險點，結果都沒有受影響）

| 風險 | 核對結果 |
|---|---|
| 其他測試世界遇到 `OBJECT_ID('quarterly_balance')` | `test_iter03` 世界未知 SQL 回空結果 → `fetchone` None → `balance_gap` None → 不排；`test_iter10`、`40`、`43`、`53`～`55` 的世界都繼承它，或只攔自己的 `OBJECT_ID` 字串 |
| `test_iter40:516`、`test_iter43:520` 的 `src.count(tuple) == 1` | tuple 逐字不變、只出現 1 次；`balance` 以另一行併入 |
| `test_iter40:518`（`_undated_counts`）、`:519`（初始 dict） | 都沒動 |
| `test_iter55:533` 反證錨 ` or plan.get("dt_fix"))` | 保留（`balance` 放在 `dt_fix` 前） |
| `test_iter55:534` 錨 `"industry", "chains")]`、`:535` 錨 `changed = changed or bool((undated.get("dt_fix")` | 第一次出現的位置不變 |
| `test_iter54:169～170`、`test_iter55` 以 `_grab_py`／`exec` 執行 `make_plan`、`execute_plan`、`_run_locked` | 新程式只用模組內已有的名稱（`collect_balance`、`health`、`fin_quarter_for`），在名稱空間複本中都找得到 |
| `test_iter53:300`、`test_iter54:291` 執行 `load_state` | `RUN_FAILS` 是模組常數，複本名稱空間有；舊列 3 欄、4 欄不丟例外 |
| `test_iter03:699～708`（`SELECT COUNT(*) FROM` 回 0、`fin_year, fin_quarter, COUNT`） | 新 SQL 不含後者 |

### 7-3 `tests/test_iter58.py`（454 行、8 個 test、26 個反證）

| test | 涵蓋驗收 | 方式 |
|---|---|---|
| `test_plan` | 1～5、8 | `make_plan`（從原始碼字串執行）12 例：五條件成立排 `(2026, 3, 3)`、昨天補過也排；窗口外、這次排了季報、`financials_on` = 今天、`balance_on` = 今天、`bal = 0`、`bal = None` 各一例不排；不傳 `bal` 和 `bal=None` 結果相同且沒有 `balance` 鍵；初始 dict 錨字串；`plan_for_date` 沒有 `balance`；`plan_is_empty` 只有 `balance` 時 False、沒有這個鍵不丟例外。另逐日檢查 2026～2027 的 `fin_quarter_for` 不會回到已結束的季別 |
| `test_gap` | 6 | sqlite 記憶體資料庫執行同一段 SQL：2026Q3 損益表 5 家、資產負債表 2 家＋另一季有 1 家 → 3；2026Q2 → 0；2025Q3 → 1；表不存在 → None 且只送 `OBJECT_ID` 一句；SQL 不含 `fin_year, fin_quarter, COUNT` |
| `test_world` | 7、9～17 | 第 3 輪假世界＋mopsov t163sb05 端點（`test_iter52` fixture，上市 16 家、上櫃 7 家）。11/30 23:56 情境：2 個請求（sii、otc）、開始行在 `📑 TWSE` 行之前、`first_seen` = 11/30、`undated.balance` = 2026-11-30、回傳 0、匯出 1 次（只靠 `balance` 的 `changed`）；同一天 23:58 再跑 0 個請求；上市 500 → 只送 1 個、上櫃不發、回傳 1、⚠️ 與 ❌ 兩行、通知 `{"balance": "balance 失敗"}`、不匯出；恢復後同一天再試 2 個請求；12/07（窗口外）與 `collect --date` 0 次查詢；`_dead_hosts` 已有 mopsov → 0 個請求、`errors` 有 `balance`。另檢查 tuple 只出現 1 次、執行順序（季報 < 補抓 < `wrote_prices`）、`_undated_counts` 沒有新表 |
| `test_state` | 16、29、31 | 10 筆假紀錄（含 tuple 鍵、`notices.TWSE`、`news_days`、`tdcc`、`futures`、`dt_fix.TWSE`、`index.TPEX`、非 abnormal 的 `chains`、4 欄、3 欄舊列）：`balance_on` 取最新、`run_errors` 只收 3 筆 7 個鍵的失敗、`ok_at` 4 個鍵；新 3 鍵在最後；全部 3 欄時 `run_errors` 為空 |
| `test_report` | 30～38 | 用 run 34～40 的時間做 7 筆假紀錄，在 11/30 23:59、12/01 09:00、12/01 23:10、12/02 23:00 執行：輸出 = 同一份 state 拿掉新鍵的輸出＋失敗行插在季報行之後＋結果行加註，逐字比對；有 ❌（缺一天上市行情）時結果行 `（另有最近收集 1 項失敗，見上方 ⚠️）`、回傳 1、最後一行是 👉。邊界：11/30 00:00 列入、11/29 23:59 不列。順序、` 等 5 次`、多行訊息取第一行、成功時間夾在兩次失敗之間 → `之後還沒有成功紀錄`、`industry`／`chains` 沒有結尾。手寫 state 沒有 `run_errors` 時輸出和 `run_errors=[]` 相同 |
| `test_calendar` | 19～28 | `calendar_due` 10 例（含實際資料 5 個時間點、跨年、`[]`、只有 `adhoc`、`test_iter03` 的 2 例）；`update_calendar` 在假世界跑：回應只有 2027 而且已存 2026 → 🗓️＋ℹ️、回傳 None、2026 列保留、2026 休市日集合不變；回應有今年 → 只有 🗓️；沒有已存今年 → ⚠️；回應既沒有今年也沒有下一年 → ⚠️；失敗分支兩種文字；12/03 17:30、12/31 22:30、2027-01-02 22:14 0 個請求；檔頭 2 行逐字、舊句不在 |
| `test_docs_words` | 41、42 | README 4 處逐字；`docs/iterations/README.md` 有第 58 輪；用詞掃描 11 段（開始行、`RUN_FAILS`、`run_fail_lines`、結果行加註、ℹ️ 行、檔頭 2 行、README 第 58 輪段落與 3 處新字），詞表 = `test_iter57.WORDS`（含 `test_iter55.ADVICE`、`test_iter45.ADVICE`）∪ `test_iter52.ADVICE` |
| `test_contrast` | 40 | 26 個反證，見 7-4 |

### 7-4 反證（每列改壞後對應檢查都失敗；SA 逐列確認是因為斷言不符而失敗，只有「不看表是否存在」是測試游標主動丟出的 AssertionError）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1～4 | 拿掉條件 (b)、(c)、(d)；(e) 改成 `bal is not None` | `check_plan`（這次排了季報、季報今天成功、今天已補、缺 0 家） |
| 5 | `plan_is_empty` 不看 `balance` | `check_plan` |
| 6 | SQL `AND NOT EXISTS` 改 `OR NOT EXISTS`（數成全部損益表） | `check_gap` |
| 7 | 不看表是否存在 | `check_gap` |
| 8～11 | 成功不寫 `undated`；`balance` 不併入 `undated_errors`；`changed` 不看 `balance`；`first_seen` 傳 None | `check_world` |
| 12、13 | `balance_on` 取最舊；`RUN_FAILS` 加 `notices.TWSE` | `check_state` |
| 14、15 | `calendar_due` 只看今年；拿掉「今年必須有官方列」 | `check_due` |
| 16～18 | ℹ️ 不看已存今年官方列；ℹ️ 改成回傳（進 `warnings`）；刪除今年官方列 | `check_update` |
| 19～25 | 範圍只看最後一筆；範圍提前一天；結尾比最舊一次失敗；失敗行放進 `lines`（回傳碼變 1）；結果行沒有加註；「季報」改「財報」；時間清單新到舊 | `check_report` |
| 26 | 開始行加入詞表中的任一詞（`sorted(ADVICE)[0]`） | `check_words` |

## 八、驗收對照（46 條）

| 驗收 | 落點 |
|---|---|
| 1～5 | 三之 3-3、3-4；`test_plan` |
| 6、7 | 3-1、3-2；`test_gap`、`test_world` |
| 8 | 3-8；`test_plan`＋QA 唯讀 SELECT |
| 9～17 | 3-5～3-8；`test_world`、`test_state` |
| 18 | 7-1：`test_iter01`～`test_iter57` 全部通過、沒有改任何斷言 |
| 19～28 | 四；`test_calendar` |
| 29～38 | 五；`test_state`、`test_report` |
| 39 | 舊測試 0 行（7-1、7-2） |
| 40 | 7-3、7-4 |
| 41、42 | 六；`test_docs_words`；第九節 |
| 43 | 第二節（`site/` 等 0 行） |
| 44 | 第一節（SA 0 請求、0 次連資料庫）；PG、QA 照 PM 第四節 |
| 45、46 | PG 套用後 `check`、使用者 12/03 看排程（PM 第四節），SA 無法在副本驗證 |

## 九、用詞檢查

- `grep` 使用者指定的 25 個詞（借券那個既有名詞例外）：
  - 本檔：0 命中。
  - `03-design.diff` 的新增行（`^+`）：只有 1 行命中，是 `README.md:51` 那一整行裡**既有的**「有異常時印…指令」的那個詞（第 58 輪之前就在）；因為 PM 規定在同一行句尾接新句，diff 會把整行列為新增。第 58 輪新加的句子本身 0 命中（`test_docs_words` 只掃新句，通過）。
- `test_iter58` 的詞表另含 `test_iter55`／`test_iter45`／`test_iter52`／`test_iter57` 的擴充詞（含單字「熱」「冷」「強」「弱」等），新字串 0 命中。

## 十、風險

| 風險 | 說明與緩解 |
|---|---|
| 永久缺口每天 2 個請求、匯出一次 | 只在窗口內（Q3 到 12/06、Q4 到 4/07）；R143 已接受。2026Q3 目前缺 0 家 |
| 同晚 mopsov 先在月營收失敗 | `_dead_hosts` → 補抓 0 個請求、直接失敗、算異常、通知；下一次排程再試（PM 邊界情況已列） |
| `collect_balance` 寫入時的 `pyodbc.Error` | `_guard` 不攔資料庫錯誤（和季報、月營收相同），會由 `run()` 的 `_db_failed` 處理、整次收集結束碼 2；見 D313 |
| 今年官方表在 12 月期間被官方更新 | 30 天內不重抓（R147 已接受） |
| `check` 的 `run_errors` 只看最近 200 筆紀錄 | 範圍只到 `days[-1]` 00:00，200 筆遠大於一天的排程次數（每天 5 次） |
| `finished_at` 沒有時區 | 和 `datetime.combine(days[-1], 00:00)`（也沒有時區）比較，與既有 `last_run` 同一基準 |
| 新測試 454 行，高於 PM 估計 260～340 | 在上限 580 以內；見 D312 |

## 十一、與 PM 規格的差異或補充

1. `plan["balance"]` 只在要排時才設（不排時沒有這個鍵，而不是設 None）：PM 允許「None 或沒有這個鍵」，選後者讓 plan 在不排時和改前逐鍵相同。
2. `plan_is_empty` 把 `balance` 放在 `dt_fix` 之前（保留 `test_iter55:533` 的反證錨），PM 寫的是「加 `or plan.get("balance")`」，位置不影響行為。
3. 失敗行另抽成 `health.run_fail_lines`（PM 的估計是寫在 `check_report` 內），行為相同。
4. `update_calendar` 在 `try` 內另算一次 `kept`（和 `except` 分支同一個算式），沒有把 `except` 的那行改掉，保持既有失敗分支逐字不變。
5. 程式淨 +60 行（+69／−9），在 PM 估計上緣；新測試 454 行高於估計。
6. 沒有發現 PM 規格與程式現況不一致之處；PM 唯讀核對的行號與 HEAD 27661d3 相同。

## 十二、待使用者決定（D312 起）

| 編號 | 事項 | 選項 | SA 傾向 |
|---|---|---|---|
| D312 | `test_iter58.py` 454 行，高於 PM 估計 260～340（上限 580 以內） | **A** 照設計（8 個 test、26 個反證，含假世界流程與 sqlite 實跑 SQL）；B 刪減到約 340 行（拿掉 sqlite 實跑與部分反證，改成只比對 SQL 字串） | **A**：多出的行數主要是 sqlite 驗證 SQL 語意與 11/30 流程重演，PM 驗收 6、17 都需要；仍在上限內 |
| D313 | 單獨補抓寫入資料庫失敗（`pyodbc.Error`，例如還沒跑過第 52 輪 `setup-db` 但表檢查通過的異常情況） | **A** 不另攔（和季報、月營收一致，整次收集以「連不上資料庫或資料表不存在」結束、結束碼 2）；B `_guard` 之外另攔 `pyodbc.Error`，記成 `balance` 失敗、其他資料集繼續 | **A**：`balance_gap` 已先確認表存在，正常情況不會發生；改 B 要多 3～4 行，而且和其他資料集的處理方式不同 |

- 下一個可用 D 編號：**D314**。

## 使用者決定（2026-12-02）
- D312＝A：test_iter58 照設計 454 行。
- D313＝A：單獨補抓資產負債表遇 `pyodbc.Error` 不另外攔，與季報、月營收一致，以結束碼 2 收尾。
