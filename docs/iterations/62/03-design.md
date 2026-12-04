# 第 62 輪｜System Analyst：check 小補充（F58-延伸a＋c、F59-延伸f）設計

- 撰寫日期：2026-12-04（週五）00:15～00:45，台北時間。
- 輸入：`62/01-analyst.md`（D355～D362 全 A）、`62/02-pm.md`（驗收 58 條；D363 = A、D364 = A；PM 自行決定 12 點照 PM）、`61/03-design.diff`（第 61 輪，尚未套用）。
- 產出：本檔與 `03-design.diff`（615 行；**相對「HEAD c2cd3d5＋第 61 輪 diff」**，a/ b/ 前綴、路徑相對專案根目錄）。
- **不涉及資料表變更**：不新增、不修改 DDL，`docs/dblayout.md` 0 行；不需 `setup-db`、`export`、回補、備份。

### 守則與做法

- SA 全程 0 個外部請求、0 次寫資料庫；沒有跑 `collect`／`export`／`setup-db`／`history`／`catchup`／`backup`；沒有讀 `.env`；正式專案沒有 git 寫入操作，只新增本檔與 `03-design.diff`。
- 正式專案只做：`pgrep -fl twstock`（只有 8000 的 `serve`）、唯讀 `python3 -u -m twstock check`（00:38，回傳 0）、唯讀 SELECT（00:39，見第六節）、`git apply --check docs/iterations/61/03-design.diff`（通過）。
- 複本甲（scratchpad `sa62/`，排除 `.git`、`.env`、`_backups`、`_archive`、`logs`、`output`；`site/data` 有複製，`test_iter39`、`test_iter49` 要用）：`git init` → 套第 61 輪 diff（`git apply --check` 通過）→ 基線測試 → 做第 62 輪原型 → `git diff` 產生本輪 diff。
- 複本乙（scratchpad `sa62b/`，依使用者指定的 rsync 重建）：依序 `git apply --check`／`git apply` 第 61 輪、第 62 輪 diff，與複本甲 `diff -r`（排除 `.git`、`__pycache__`、`output`）**0 差異**。
- 複本不連資料庫（測試全部用假 cursor、sqlite 記憶體資料庫、純函式）。

---

## 一、總覽

| 檔案 | numstat（+／−） | 內容 |
|---|---|---|
| `twstock/health.py` | +68／−3（淨 +65，767 → 832 行） | F62-1 `balance_count`、`balance_note`；F62-2、F62-3 `load_state` 3 個新鍵、`run_fail_lines` 兩種新行；F62-4 `profile_state`、`profile_line`；`check_report` 簽名＋2 個關鍵字參數；`run_check` 2 個查詢；docstring 1 行 |
| `twstock/collectors/catchup.py` | +1／−0 | F62-3 `detail["gap"]` |
| `tests/test_iter62.py` | +422（新檔） | 6 個 test、反證 24 項 |
| `README.md` | +2 | 測試清單 1 行、第 62 輪說明 1 行（接在第 61 輪新增的行之後） |
| `docs/iterations/README.md` | +1 | 第 62 輪一行（寫到 SA，PG／QA 再補） |

- 程式合計 +69／−3（PM 估 +45～60；驗收 46 上限「`health.py` 淨增 ≤ 70、`catchup.py` 1～2 行」：符合）。比估計多的原因：4 個新函式之間的空行 8 行、`profile_line` 的「尚無資料」三種情況各一行。
- **舊測試 0 行**；`site/`、`export.py`、`db.py`、`fetch.py`、其他 `collectors/`、`__main__.py`、`docs/dblayout.md`、`tests/test_iter01～61.py` 0 變更。
- `README.md:51`（`check` 那行）不改（R192）。

---

## 二、逐項設計

### 2-1 F62-1 季報行尾接資產負債表（D355、D356；驗收 1～8）

**`balance_count(cur, y, q)`**（新，放在 `balance_gap` 之後）

```python
def balance_count(cur, y: int, q: int):
    """第 62 輪 F62-1：(y, q) 的 (資產負債表家數, balance_gap)；quarterly_balance 不存在時 None。"""
    g = balance_gap(cur, y, q)
    return None if g is None else (cur.execute("SELECT COUNT(*) FROM quarterly_balance WHERE fin_year = ? AND fin_quarter = ?", y, q).fetchone()[0], g)
```

- 先呼叫既有 `balance_gap`：它自己先查 `SELECT OBJECT_ID('quarterly_balance')`，為 NULL 回 None → 這裡直接回 None，**不再發任何查詢**（假 cursor 只看到 1 句 `OBJECT_ID`）。不複製 `balance_gap` 的 SQL。
- 新 SQL 只有 `SELECT COUNT(*) FROM quarterly_balance WHERE fin_year = ? AND fin_quarter = ?`：不含 `fin_year, fin_quarter, COUNT`（R191；`test_iter03` 假 cursor 不會把它當成季報家數），也不含 `NOT EXISTS`（`test_iter58:141～145` 的世界不受影響）。

**`balance_note(balance, today)`**（新，純函式）

```python
    if balance is None:
        return ""
    (nb, g), (y, q, inside) = balance, fin_latest_quarter(today)
    if not g:
        return f"；資產負債表 {nb:,} 家"
    end = date(y, 3 * q, 31 if q in (1, 4) else 30)
    how = "收集期間內，collect --catch-up 每天會自動補抓" if inside else f"可用 python -m twstock history --start {end} --end {end} --only balance --force 重抓"
    return f"；資產負債表 {nb:,} 家，有損益表、沒有資產負債表 {g:,} 家（{how}）"
```

- 季別、窗口內外都用 `fin_latest_quarter(today)`，和 `financials_status` 同一個值（同一個 `now.date()`）。
- 季底：Q1 `-03-31`、Q2 `-06-30`、Q3 `-09-30`、Q4 `-12-31`（Q4 用季別年份 `y`，不是次年；`fin_latest_quarter` 在 1～4 月回傳的已是前一年）。

**`check_report`**：簽名在 `dt=None` 之後加 `balance=None, profile=None`；季報那一行**改 1 行**：

```python
        out.append(fin[1] + balance_note(balance, now.date()) + ("，❌ 異常" if fin[0] == ABNORMAL else ""))     # 第 62 輪 F62-1
```

- 後綴在 `，❌ 異常` 之前；`fin` 為 None（`financials=None`）時整段不執行；`balance=None` → `""`，輸出與改前逐字相同。
- 問題清單 `lines.append(f"❌ {fin[1]}：已過申報截止日仍未收齊，收集可能停了")` 不改（不接後綴）。
- `financials_status`、`fin_done`、`balance_gap`、`problem_lines`、`suggest`、`notices_line` 原始碼一字不改（`test_iter62` 以 sha1 前 12 碼鎖改前值）。

**`run_check`**：在既有 `try:` 內、`dt = dt_state(...)` 之後：

```python
        balance = balance_count(cur, *fin_latest_quarter(now.date())[:2])     # 第 62 輪 F62-1
```

逐字輸出（12/04 現值，見第六節）：`第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家`

### 2-2 F62-2、F62-3 `load_state` 新鍵（D357、D358；驗收 9、10、15、19、36、37）

- 初始化放在第 58 輪三鍵那一行**之前**（新的一行），一律存在：

```python
    state["export_errors"], state["export_ok"], state["gap_errors"] = [], None, []      # 第 62 輪 F62-2、F62-3
    state["balance_on"], state["run_errors"], state["ok_at"] = None, [], {}      # 第 58 輪
```

  → `list(state)[-3:]` 仍是 `["balance_on", "run_errors", "ok_at"]`（`test_iter58:261`），`list(state)[-6:-3]` 是新三鍵。
- 迴圈最後（第 58 輪 `ok_at` 那段之後）加 6 行：

```python
        if len(extra) > 2 and new_data and extra[1] == ABNORMAL and extra[2] is None:      # 第 62 輪 F62-2：網站匯出失敗
            state["export_errors"].append(finished)
        if len(extra) > 2 and extra[2] is not None and state["export_ok"] is None:
            state["export_ok"] = finished
        if len(extra) > 1 and extra[1] == ABNORMAL and d.get("gap"):                      # 第 62 輪 F62-3：資料缺口過大
            state["gap_errors"].append((finished, tuple(d["gap"])))
```

  - `export_errors`：abnormal＋`new_data` 真＋`export_seconds` NULL（R194，和 `export_failed` 同口徑），新到舊。
  - `export_ok`：最新一筆有匯出耗時的完成時間（不限 outcome，PM 二之九第 3 點）。
  - `gap_errors`：abnormal 而且 `detail` 有 `gap` 的 `(完成時間, (起, 迄))`，新到舊；ok 的紀錄即使有 `gap` 也不收。
  - 3 欄、4 欄舊列：`len(extra)` 判斷，不丟例外，新鍵維持 `[]／None／[]`。
  - `run_errors`、`ok_at`、`export_failed` 與其他既有鍵的取值不變（`test_iter62.check_state` 用「同一份原始碼拿掉第 62 輪程式」的改前版本，對同一組 10 筆假紀錄比對整個 dict）。
- docstring 在第 58 輪兩行之後加 1 行：
  `第 62 輪：export_errors = 匯出失敗（abnormal、有新資料、沒有匯出耗時）的完成時間，新到舊；export_ok = 最近一次有匯出耗時的完成時間；gap_errors = [(完成時間, (缺口起, 補抓迄))]（abnormal 而且 detail 有 gap，新到舊）。`

### 2-3 F62-3 `catchup.py`（D358；驗收 17、18、22）

在 `if calendar_warning:` 兩行之後**新增 1 行**（PM 參考寫法），`git diff -U0` 沒有 `-` 行：

```python
    detail.update({"gap": [str(gap_hint), str(plan["days"][0])]} if gap_hint else {})      # 第 62 輪 F62-3：check 列資料缺口過大
```

- `detail["gap"]` = `["YYYY-MM-DD", "YYYY-MM-DD"]`，和終端機 `  ❌ 資料缺口超過 … 請補抓：python -m twstock history --start {gap_hint} --end {plan['days'][0]}` 同兩個值（假世界實測：`["2026-10-05", "2026-10-29"]`）。
- 沒有缺口（含 `collect --date`，`gap_hint` 只在 `not date_` 時成立）不寫這個鍵：`detail` 鍵集合和改前相同。
- 寫入時機：在 `write_run` 之前（同一個 `detail`），不影響回傳碼、輸出、請求清單、`notify` 的 `problems["gap"]`。
- 不改：`undated_errors` 兩行（`test_iter40:516`、`test_iter43:520`、`test_iter58:213` 錨）、`  ❌ 資料缺口超過` 印出那行、`detail = {…}`、`if calendar_warning:`。

### 2-4 F62-2、F62-3 失敗行（D363 = A、D364 = A；驗收 11～14、20、21、32～35）

`run_fail_lines` 在第 58 輪 7 個資料集迴圈之後、`return out` 之前加 9 行（同一個 list，`check_report` 的 `fails = run_fail_lines(...)`、`out += fails`、`note`、結果行都不改）：

```python
    since = datetime.combine(last_day, time.min)                                    # 第 62 輪 F62-2、F62-3：網站匯出、資料缺口過大
    at = lambda ts: "、".join(f"{t:%m/%d %H:%M}" for t in ts[:3]) + (f" 等 {len(ts)} 次" if len(ts) > 3 else "")
    ex, eok = [t for t in state.get("export_errors") or [] if t >= since][::-1], state.get("export_ok")
    if ex:
        out.append(f"⚠️  最近收集失敗：網站匯出，{at(ex)}；" + (f"之後已成功（{eok:%m/%d %H:%M}）" if eok and eok > ex[-1] else "之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）"))
    gp = [r for r in state.get("gap_errors") or [] if r[0] >= since][::-1]
    if gp:
        a, b = gp[-1][1]
        out.append(f"⚠️  最近收集失敗：資料缺口過大，{at([t for t, _ in gp])}，缺口從 {a} 起；請補抓：python -m twstock history --start {a} --end {b}")
```

- 範圍同第 58 輪（`last_day` 00:00 起）。刻意寫成 `time.min`、用 `[::-1]` 轉成舊到新、變數名 `at`／`eok`，**不複製**第 58 輪反證錨字串 `datetime.combine(last_day, time(0, 0))`、`key=lambda r: r[0])`、`ok > ts[-1]`（`test_iter58` 的 `_mut` 只換第一個匹配；複製會讓反證靜默改到別處）。
- 順序：7 個資料集 → 網站匯出 → 資料缺口過大（PM 二之九第 4 點）。
- 網站匯出：「之後已成功」= `export_ok` 晚於最新一次失敗；等於或早於、或 None → 「之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）」。沒有「訊息：」段。
- 資料缺口過大：起訖取**最新一次**；沒有「之後」結尾（D363 = A）。
- 只在 `state` 有新鍵時有內容（`state.get(...) or []`）；舊測試手寫的 `state` 沒有新鍵 → 不多行。`run_fail_lines` 只在 `"run_errors" in state` 時被呼叫（第 58 輪原樣）。
- 新行不進 `lines`：❌ 計數、`suggest`、回傳碼不變；結果行 `{k}` = `len(fails)` 自動含新兩種行。

逐字例（`test_iter62` 實跑）：

```
⚠️  最近收集失敗：月營收，12/03 22:28，訊息：m；之後已成功（12/03 23:00）
⚠️  最近收集失敗：網站匯出，12/03 22:28；之後已成功（12/03 23:00）
⚠️  最近收集失敗：資料缺口過大，12/03 22:28，缺口從 2026-10-05 起；請補抓：python -m twstock history --start 2026-10-05 --end 2026-11-19
```

```
⚠️  最近收集失敗：網站匯出，12/03 20:00、12/03 21:00、12/03 22:00 等 4 次；之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）
```

只有網站匯出＋資料缺口兩行、沒有 ❌ → `結果：無異常（最近收集有 2 項失敗，見上方 ⚠️）`，回傳 0；有 ❌ → `結果：異常 1 項（另有最近收集 2 項失敗，見上方 ⚠️）`，回傳 1，`👉` 仍在最後。

### 2-5 F62-4 公司基本資料一行（D359～D361；驗收 23～31）

**`profile_state(cur)`**（新，放在 `share_line` 之後）：先查 `SELECT OBJECT_ID('company_profile')`，NULL → `(False, [])`（不再查）；否則 `(True, rows)`，`rows` = `SELECT market, out_date, COUNT(*) FROM company_profile GROUP BY market, out_date`。不看 `updated_at`、`first_seen`。

**`profile_line(profile, last_day, closed)`**（新，純函式）：

```python
    ok, rows = profile
    if not ok:
        return "公司基本資料：尚未建立資料表，請執行一次 python -m twstock setup-db"
    if not rows:
        return "公司基本資料：尚無資料"
    top = {mk: max((d, n) for m, d, n in rows if m == mk) for mk in {r[0] for r in rows}}
    def one(mk, label):
        if mk not in top:
            return f"{label} 尚無資料"
        d, n = top[mk]
        lag = len(trading_days(d + timedelta(days=1), last_day, closed))
        return f"{label} {n:,} 家（出表 {d:%m/%d}" + (f"，⚠️ 已 {lag} 個交易日沒有更新）" if lag >= 3 else "）")
    k = sum(r[2] for r in rows) - sum(n for _, n in top.values())
    return f"公司基本資料：{one('TWSE', '上市')}、{one('TPEx', '上櫃')}" + (f"；另 {k:,} 家不在最新官方表（保留最後一份）" if k else "")
```

- 每個市場取最新出表日期與該日期家數（D359）；`k` = 全部列 − 兩個市場最新出表日期的列（DDL 的 `CHECK (market IN ('TWSE','TPEx'))` 限定只有這兩個市場）。
- `lag` 終點 `days[-1]`（PM 二之九第 7 點，同 `notices_line`）；出表日期晚於 `days[-1]` 或是週末都照算（`trading_days` 起點大於終點回 `[]` → 0）。
- `check_report` 在當沖那段之後、月營收之前加 2 行；`profile=None`（舊呼叫）不印：

```python
    if profile is not None:
        out.append(profile_line(profile, days[-1], closed))                     # 第 62 輪 F62-4：只顯示，不算異常
```

- `run_check` 加 `profile = profile_state(cur)`，呼叫 `check_report(..., dt=dt, balance=balance, profile=profile)`（同一條連線、同一個 `try:`）。

逐字例（`test_iter62` 實跑）：

| 情況 | 行 |
|---|---|
| 現值（12/04 00:39 SELECT） | `公司基本資料：上市 1,098 家（出表 12/02）、上櫃 900 家（出表 12/03）` |
| 上市停在 11/30（週一），`days[-1]` 12/03 | `公司基本資料：上市 1,098 家（出表 11/30，⚠️ 已 3 個交易日沒有更新）、上櫃 900 家（出表 12/03）` |
| 上市停在 11/27（PM 例） | `…（出表 11/27，⚠️ 已 4 個交易日沒有更新）…` |
| 週五 12/04 出表、`days[-1]` 週三 12/09 | `上市 5 家（出表 12/04，⚠️ 已 3 個交易日沒有更新）` |
| 有舊出表日期的列 | `…；另 3 家不在最新官方表（保留最後一份）` |
| 上櫃沒有列 | `公司基本資料：上市 1,098 家（出表 12/02）、上櫃 尚無資料` |
| 0 列／表不存在 | `公司基本資料：尚無資料`／`公司基本資料：尚未建立資料表，請執行一次 python -m twstock setup-db` |

### 2-6 文件（F62-5；驗收 41）

- `README.md`：測試清單在 `test_iter61.py` 那行之後加 `python3 tests/test_iter62.py …`（逐字同 PM 二之一 G-1）；輪次說明在 `- 第 61 輪當沖比率走勢：` 之後加一行，內容逐字同 PM 二之一 G-2，**只有開頭「check 小補強」改成「check 小補充」**（D365，見第九節）。
- `docs/iterations/README.md`：在第 61 輪那行之後加第 62 輪一行，開頭 `- 第 62 輪（2026-12-03 使用者選 check 小補充：F58-延伸a＋c、F59-延伸f，五角色）。`（同 D365），寫到 SA 為止。
- `load_state` docstring 1 行（2-2）。
- `README.md:51`、第 58 輪 DOC 三段、`__main__.py` 不改。

---

## 三、舊測試（0 行）與 PM 四個風險點（實跑確認）

| 風險點 | 結果 |
|---|---|
| 1. 假 cursor 遇 `OBJECT_ID('quarterly_balance')`／`OBJECT_ID('company_profile')` | `test_iter03` `FakeCursor` 對未知 SQL 回 `[]` → `fetchone()` None → 季報行不加字、公司基本資料寫「尚未建立資料表…」；`test_iter03:162～169`、`test_iter43:325～329`、`test_iter53:354～357` 的 `run_check` 全部通過（回傳 0）。其他測試的假 cursor（`test_iter10`、`40`、`43`、`53`～`55`、`58`）不經過 `run_check`，直接呼叫 `check_report` 時不傳新參數。 |
| 2. 原始碼替換反證的錨點 | 寫了掃描腳本：舊測試 2,860 個「出現在 `health.py`／`catchup.py` 的字串常數」逐一比對改前改後出現次數。次數有變的只有 `balance`、`market`、`errors`、`catch-up` 這類短詞（斷言 `in`，不是替換錨），以及 `"if lag >= 3"`（`test_iter40:523`，以 `_grab_py` 限定在 `notices_line` 內，`profile_line` 的同字串不影響）。第 58 輪反證錨（`'"chains": ("產業鏈", None)}'`、`'state["run_errors"] if r[0]'`、`"datetime.combine(last_day, time(0, 0))"`、`"ok > ts[-1]"`、`"key=lambda r: r[0])"`、`'lines = problem_lines(items, state.get("last_run"))'`、`") + note)"`、`'"financials": ("季報", "financials")'`）各仍只有 1 處、`    note = ` 開頭的行仍只有 1 行，`test_iter62.test_docs_words` 斷言鎖住。 |
| 3. 斷言 `run_check` 完整輸出 | 沒有；三個 `run_check` 測試只看回傳碼與片段（實跑通過）。 |
| 4. `detail` 完整鍵集合 | 沒有舊測試比對完整 `detail`；`test_s3_gap_hint` 只看回傳碼與輸出片段（通過）。`test_iter62.check_world`：沒有缺口時 `detail` 與改前（同一份原始碼拿掉新行）完全相同。 |

- 實跑：複本甲基線（HEAD＋第 61 輪）`test_iter01`～`test_iter61` **61 檔 0 FAIL**；套第 62 輪原型後 `test_iter01`～`test_iter62` **62 檔 0 FAIL**；複本乙（重新 rsync、依序套兩個 diff）**62 檔 0 FAIL**。
- 註：第一次建複本時多排除了 `site/data`，`test_iter39`（反證「改用浮點相減（全量）」讀 `latest.json`）、`test_iter49` 因此失敗；補上 `site/data` 後兩檔通過（`test_iter39` 連跑 3 次都通過），屬複本設定問題，不是程式問題。PG、QA 建複本時不要排除 `site/data`。

---

## 四、新測試 `tests/test_iter62.py`（422 行、6 個 test、反證 24 項）

不連網、不連資料庫：`T58.SqlCur`（sqlite 執行 `balance_count` 同一段 SQL）、自建 `ProfCur`（sqlite＋`OBJECT_ID` 替身，表不存在時查詢會丟 AssertionError）、`T58.RunCur`（`collect_runs` 假列）、`test_iter03` 假世界（`catchup.run` 全流程）、純函式。檢查函式都接受原始碼字串；`_ns()` 把 `RUN_FAILS` 與 8 個相關函式從（可能改壞的）原始碼 exec 到同一個名稱空間。

| test | 檢查函式 | 驗收 |
|---|---|---|
| `test_balance` | `check_count`（表不存在只查 1 句、2026Q3 `(2, 3)`、2026Q2 `(4, 0)`、2025Q3 `(0, 1)`、SQL 不含 `fin_year, fin_quarter, COUNT`、沿用 `balance_gap`）；`check_note`（g = 0、窗口內、窗口外 12/07、2027-01-15 年報窗口內、季報 ❌ 五例逐字，整段輸出 = 改前輸出只在季報行插入後綴、回傳碼相同；❌ 時問題清單那行不接後綴；四季季底；季別；`financials=None`／`balance=None` 與改前相同）；6 個函式原始碼 sha1 | 1～8 |
| `test_state` | `check_state`（10 筆假紀錄：新三鍵取值、`list(st)[-6:]` 順序、既有鍵與改前版本整個 dict 相同、`export_failed`、3／4 欄舊列）；空紀錄新鍵一律存在 | 9、10、15、19、36、37 |
| `test_lines` | `check_lines`（之後已成功／等於／早於／None、4 次、邊界前 1 分鐘與當下、兩次缺口取新、三種同時的順序、沒有新鍵與改前相同）；`check_result`（結果行 `{k}` = 2、沒有 ❌ 回傳 0、有 ❌ 回傳 1 且 `👉` 在最後，用 `T58._expect` 比對整段）；`test_iter58` `RUNS` 不多新行 | 11～14、16、20、21、32～35 |
| `test_world` | `check_world`（假世界缺口情境：`detail["gap"]` = 終端機補抓指令的兩個日期 = `["2026-10-05", "2026-10-29"]`，回傳碼、輸出、請求清單與改前相同；沒有缺口 `detail` 與改前完全相同；`collect --date` 不寫）；`catchup.py` 只有 1 行第 62 輪、`undated_errors` 兩行逐字 | 17、18、22 |
| `test_profile` | `check_profile`（`profile_state` 三種、`profile_line` 12 例逐字：2／3／4 個交易日、週六出表、週五→下週三、晚於 `days[-1]`、另 N 家、尚無資料三種、表不存在）；`check_place`（有／沒有 `dt` 時的位置、⚠️ 仍回傳 0 且「結果：無異常」、其餘行與改前相同、`profile=None`）；`check_run_check`（第 3 輪假世界 `run_check`：回傳 0、「尚未建立資料表」、季報行沒有「資產負債表」、0 請求 0 寫入） | 23～31 |
| `test_docs_words` | 用詞掃描 23 段（4 個新函式全文、`health.py`／`catchup.py` 含「第 62 輪」的行、兩種新失敗行、README 兩行、`docs/iterations/README.md` 一行），詞表 = `test_iter61.WORDS`（含 `test_iter55`、`57`、`52`、`60` 詞表）∪ 使用者守則詞；docstring、README 位置；第 58 輪 DOC 三段仍在；第 58 輪反證錨各 1 處 | 38、41、42 |
| `test_contrast` | 見下表 | 44 |

### 4-1 反證（24 項，全部擋下；SA 逐項確認擋下原因是斷言不符，只有 ★ 兩項是測試游標主動丟出「表不存在時不可查詢」）

| # | 改壞 | 擋下的檢查 |
|---|---|---|
| 1 | 後綴放到 `，❌ 異常` 之後 | `check_note` |
| 2 | 缺口改數全部損益表 | `check_count` |
| 3 | 窗口內外說明對調 | `check_note` |
| 4 | Q4 季底寫成次年 | `check_note` |
| 5 ★ | 家數查詢不看表是否存在 | `check_count` |
| 6 | 問題清單那行也接後綴 | `check_note` |
| 7 | `export_errors` 不看 `new_data` | `check_state` |
| 8 | 不看 `export_seconds`（有匯出耗時也收） | `check_state` |
| 9 | `export_ok` 取最舊一筆 | `check_state` |
| 10 | 結尾比最舊一次失敗 | `check_lines` |
| 11 | 新行放進 `lines`（回傳碼變 1） | `check_result` |
| 12 | `{k}` 不含新行 | `check_result` |
| 13 | `catchup` 不寫 `gap` | `check_world` |
| 14 | `gap` 起訖對調 | `check_world` |
| 15 | `load_state` 收 ok 的缺口紀錄 | `check_state` |
| 16 | 起訖取最舊一次 | `check_lines` |
| 17 | 缺口行放在網站匯出之前 | `check_lines` |
| 18 | 家數數全部列 | `check_profile` |
| 19 | ⚠️ 門檻改成 ≥ 2 | `check_profile` |
| 20 | lag 從出表日期當天算起 | `check_profile` |
| 21 ★ | 表不存在時照查 | `check_profile` |
| 22 | 公司基本資料放到季報之後 | `check_place` |
| 23 | 新鍵初始化放到第 58 輪三鍵之後 | `check_state` |
| 24 | 用詞清單任一詞 | `check_words` |

---

## 五、驗收對照（58 條）

| 驗收 | 設計／驗證 | 狀態 |
|---|---|---|
| 1～8 F62-1 | 2-1；`test_balance`、反證 1～6 | SA ✅ |
| 9～16 F62-2 | 2-2、2-4；`test_state`、`test_lines`、反證 7～12；`test_iter24:371～387` 實跑通過 | SA ✅ |
| 17～22 F62-3 | 2-3、2-4；`test_world`、`test_state`、`test_lines`、反證 13～17 | SA ✅ |
| 23～31 F62-4 | 2-5；`test_profile`、反證 18～22 | SA ✅ |
| 32～35 共用 | 2-4；`check_result`、`check_lines` | SA ✅ |
| 36、37 `load_state` | 2-2；`check_state`、反證 23 | SA ✅ |
| 38 錨點 | 第三節風險 2；`test_docs_words` | SA ✅ |
| 39 舊測試 0 行 | 第三節；61 檔 0 FAIL | SA ✅ |
| 40 與第 61 輪疊加 | 複本乙 `git apply --check` 通過、62 檔 0 FAIL、與原型 0 差異 | SA ✅ |
| 41、42 文件與用詞 | 2-6、第七節；`test_docs_words`（D365 改字） | SA ✅（D365 待使用者確認） |
| 43 `git diff --stat` | 第一節 | SA ✅ |
| 44、45 新測試 | 第四節 | SA ✅ |
| 46 行數 | `health.py` 淨 +65（≤ 70）、`catchup.py` +1 | SA ✅ |
| 47 0 請求 0 寫入 | 守則 | SA ✅ |
| 48～52 PG 套用後 | 第八節步驟；SA 以現值預算（第六節） | PG |
| 53～58 上線後 | 下次每晚收集（使用者手動執行）後 | ⏳ |

---

## 六、唯讀核對與套用後預算（12/04 00:38～00:39）

- `pgrep -fl twstock`：只有 8000 的 `serve`。
- 唯讀 `python3 -u -m twstock check`（套用前，回傳 0）尾段：

```
當沖最新：上市 2026-12-03（1,252 筆）、上櫃 2026-12-03（860 筆）；參考值（未到 T+2）：12/02、12/03
月營收 2026/11：已收 98 家（前一月 1,972 家的 5%），⏳ 公布期間（每月 10 日前）
第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊

結果：無異常
```

- 唯讀 SELECT：`quarterly_balance` 2026Q3 **1,988** 家、`balance_gap(2026, 3)` = **0**；`company_profile` = `TWSE 2026-12-02 1,098`、`TPEx 2026-12-03 900`（各市場只有一個出表日期，`k` = 0）；`collect_runs` 最新 run 41（12/03 22:28:21，ok，匯出 31.7 秒）；`abnormal AND new_data = 1 AND export_seconds IS NULL` **0 筆**、`detail` 含 `"gap"` **0 筆**。
- 以上數字代入原型純函式（不連資料庫）得到的套用後尾段，與 PM 二之一 F 逐字相同：

```
當沖最新：上市 2026-12-03（1,252 筆）、上櫃 2026-12-03（860 筆）；參考值（未到 T+2）：12/02、12/03
公司基本資料：上市 1,098 家（出表 12/02）、上櫃 900 家（出表 12/03）
月營收 2026/11：已收 98 家（前一月 1,972 家的 5%），⏳ 公布期間（每月 10 日前）
第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家

結果：無異常
```

- 正式專案 `git apply --check docs/iterations/61/03-design.diff`：通過。**第 62 輪 diff 在正式專案目前狀態（未套第 61 輪）單獨 `--check` 會失敗**（`README.md:104`、`docs/iterations/README.md:51` 兩個 hunk 的上下文是第 61 輪新增的行），這是預期的；驗證方式是「HEAD＋第 61 輪 diff」的乾淨複本（第一節複本乙）。程式與測試的 hunk（`health.py`、`catchup.py`、`test_iter62.py`）不碰第 61 輪改的檔案。

---

## 七、禁用詞檢查

- `03-design.diff` 新增行（排除測試的詞表定義行 `WORDS = …`）與本檔，grep 使用者守則禁用詞（「借券賣出」例外）：**0 命中**（00:40）。
- 既有測試的單字詞表（`test_iter52.ADVICE` 的「強」「弱」等）：`test_iter62` 掃描範圍 23 段 0 命中。PM 定稿的「check 小補強」含「強」會被掃到，改成「check 小補充」（D365）。

---

## 八、風險

| 風險 | 處理 |
|---|---|
| 第 61 輪 PG 時 diff 有變動或延後 | 程式、測試 hunk 不依賴第 61 輪；只需重出 README 2 行與 `docs/iterations/README.md` 1 行的 hunk（R193） |
| 每次 `check` 多 4 句唯讀查詢（2 個 `OBJECT_ID`、`quarterly_balance` 計數、`company_profile` 分組） | 都是小表，`balance_gap` 第 58 輪已在 catch-up 使用 |
| `profile_line` 與 `notices_line` 有相同字串 `if lag >= 3 else "）")` | `test_iter40:523` 用 `_grab_py` 限定 `notices_line`；`test_iter62` 反證 19 用含下一行的唯一錨 |
| 「網站匯出」誤列 `--no-export` 異常那次（R194） | D364 = A 接受 |
| 「資料缺口過大」補完後仍顯示到下一個交易日 | D363 = A 接受 |
| 複本排除 `site/data` 會讓 `test_iter39`、`test_iter49` 失敗 | PG、QA 建複本時保留 `site/data` |

---

## 九、和 PM 的差異與發現

1. **「check 小補強」改字（D365）**：PM 二之一 G-2、G-4 的開頭含「強」，在 `test_iter52.ADVICE`（`test_iter61.WORDS` 包含它）的單字詞表內；`test_iter62` 掃描 README 第 62 輪行時會命中。diff 先用「check 小補充」，其餘字面逐字照 PM。
2. `health.py` 淨 +65 行，高於 PM 估計 45～58，仍在驗收 46 上限 70 之內（多出的是函式間空行與「尚無資料」三種寫法）。
3. 第 58 輪錨字串不複製：`run_fail_lines` 新段落刻意用 `time.min`、`[::-1]`、`eok`，避免 `_mut` 第一個匹配跑到新程式（PM 二之六風險 2 的具體做法）。
4. `profile_state` 回傳 `(表是否存在, rows)`，比照 `share_state`／`dt_state` 的寫法；`check_report` 只要 `profile is not None` 就印，「表不存在」由 `profile_line` 寫字。
5. 驗收 24 的「3 個交易日」例：PM 沒有指定日期；11/28 是週六（11/28 → 12/03 是 4 個交易日），測試用 11/30（週一）當 3 個交易日的例子，另加 11/28 週六出表一例（Q62-3）。

---

## 十、PG 上線步驟（第 61 輪 PG 完成並通過之後才套）

| 步驟 | 指令 | 外部請求 | 說明 |
|---|---|---|---|
| 0 | 確認第 61 輪已套用、`test_iter01`～`test_iter61` 全過（`61/04-dev.md`） | 0 | 第 61 輪未套用就停下 |
| 1 | `pgrep -fl twstock` | 0 | 沒有 `collect`、`catchup`、`history`、`export` 在跑（8000 的 `serve` 可以）；收集由使用者手動執行、沒有固定時段，有在跑就等它結束 |
| 2 | `python3 -u -m twstock check`（套用前，唯讀） | 0 | 記下輸出與回傳碼（驗收 49） |
| 3 | `git apply --check docs/iterations/62/03-design.diff` → `git apply docs/iterations/62/03-design.diff` | 0 | 失敗就停下回報（只可能是 README 3 行對位） |
| 4 | `python3 -u tests/test_iter01.py` … `python3 -u tests/test_iter62.py` 全部 | 0 | 任何失敗就停下回報 |
| 5 | `python3 -u -m twstock check`（套用後，唯讀）＋唯讀 SELECT（`quarterly_balance` 當季家數、`balance_gap`、`company_profile` 分組、`collect_runs` 最近紀錄） | 0 | 驗收 48～52；數字以 PG 當時重查為準 |
| — | **不做**：`backup`、`setup-db`、`collect`、`export`、`history`、寫資料庫、git commit／push | — | 本輪沒有 DDL、不回補、不改匯出 |

---

## 需要使用者決定的事項（D365 起；目前最大 D364）

| 編號 | 事項 | 選項 | SA 傾向 |
|---|---|---|---|
| D365 | PM 定稿的 README 第 62 輪說明與 `docs/iterations/README.md` 開頭「check 小補強」含「強」，在既有測試單字詞表（`test_iter52.ADVICE`）內 | **A** 兩處改成「check 小補充」（diff 目前的寫法，其他字面不變）；**B** 維持「小補強」，`test_iter62` 用詞掃描對這兩行排除「強」 | **A**：只改 1 個字、不必在測試開例外，和既有「單字詞表全掃」的做法一致 |

## 使用者決定（2026-12-04）
- D365＝A：第 62 輪名稱在 README 與 docs/iterations/README.md 寫「check 小補充」（diff 已是如此）。下一個 D 從 D366。
- 備註：「程式約 770 行」是每輪程式改動行數上限，不是 health.py 檔案總行數；本輪程式 +69／−3 在範圍內。
- 12/04 第 61 輪 PG 在 `docs/iterations/README.md` 第 61 輪那一行句尾補了 PG 摘要，第 62 輪 diff 的該行上下文已同步更新（只改上下文行，新增內容不變）；更新後在正式專案 `git apply --check` 通過。
