# 第 69 輪｜System Analyst：check 小補充（匯出失敗訊息、公司基本資料寫入結果；F62-延伸a、b、QA62-01）設計

- 撰寫日期：2026-12-08（二）夜間，台北時間。
- 輸入：`69/01-analyst.md`（D433～D445 全 A）、`69/02-pm.md`（驗收 60 條；D446 = A：`finish_run` 不另加保護）、原型 scratchpad `an69/protoA.diff`；格式參考 `62/03-design.md`、`62/03-design.diff`。
- 產出：本檔與 `03-design.diff`（**相對 HEAD 34cf35c**，a/ b/ 前綴、路徑相對專案根目錄；正式專案 `git apply --check` 通過）。
- **不改表**：DDL 0 變更；`docs/dblayout.md` 只改 `collect_runs.detail` 的說明 1 格（D443）；不需 `setup-db`、`export`、回補、備份。

### 守則與做法

- SA 全程 0 個外部請求、0 次寫資料庫；沒有跑 `collect`／`export`／`setup-db`／`history`／`catchup`／`backup`；沒有讀 `.env`；正式專案沒有 git 寫入操作，只新增本檔與 `03-design.diff`。
- 正式專案只做：`pgrep -fl twstock`（只有 8000 的 `serve`）、唯讀 SELECT（scratchpad `sa69v/ro69.py`，專案 `db.connect()`）、唯讀 `python3 -u -m twstock check`（回傳 0）、`git apply --check docs/iterations/69/03-design.diff`（通過）。
- 複本甲（scratchpad `sa69/`，`rsync -a --exclude .git --exclude .env --exclude _backups --exclude _archive --exclude logs`，保留 `site/data`）：`git init` → 套原型 → 加文件 3 處、新測試 → `git diff` 產生本輪 diff。
- 複本乙（scratchpad `sa69b/`，同一個 rsync 重建）：`git apply` 本輪 diff → 與複本甲 `diff -r`（排除 `.git`、`__pycache__`）**0 差異** → `test_iter01`～`test_iter69` 全部執行。
- 複本測試都以 `DB_SERVER=127.0.0.1,9` 執行，不連資料庫（假 cursor、假世界、純函式）。

---

## 一、總覽

| 檔案 | numstat（+／−） | 內容 |
|---|---|---|
| `twstock/health.py` | +34／−4 | `import re`、`DB_CONFIG`；`SECRET`＋`err_line`；`finish_run` 加 `detail=None`；`load_state` 新 3 鍵（初始 1 行、取值 6 行、docstring 1 行）；`check_report` 1 行；`run_fail_lines` 公司基本資料寫入 4 行＋網站匯出改 1 行、加 1 行 |
| `twstock/collectors/catchup.py` | +5／−1 | import 1；`execute_plan` 清空＋帶出 2；匯出 except 1；`finish_run` 呼叫改 1 |
| `twstock/collectors/profile.py` | +4／−0 | import 1；`RESULT` 1；成功、例外各 1 |
| `tests/test_iter69.py` | +449（新檔） | 8 個 test、反證 37 項 |
| `tests/test_iter24.py` | +1／−1 | D444：`:425` 假游標只認結果那句 |
| `README.md` | +2 | 測試清單 1 行（`test_iter68` 之後）、第 69 輪說明 1 行（`- 第 68 輪前端小項：` 之後） |
| `docs/iterations/README.md` | +1 | 第 69 輪一行（寫到 SA，PG／QA 再補） |
| `docs/dblayout.md` | +1／−1 | D443：`collect_runs` 欄位表第 9 列說明 |

- 程式合計 +43／−5，**與原型逐字相同**（PM 二之八第 1 點）；驗收 47 的估計 `health.py` +34／−4、`catchup.py` +5／−1、`profile.py` +4／−0：完全一致。
- `export.py`、`site/`、`industry.py`、`db.py`、`fetch.py`、`__main__.py`、其他 `collectors/`、`tests/test_iter01～68.py`（`test_iter24` 那 1 行除外）0 變更。
- `README.md:51`（`check` 那行）不改（R192）。
- diff 共 680 行（含新測試 449 行）。

---

## 二、逐項設計

### 2-1 `health.err_line`（F69-1、F69-2 共用；D436；驗收 1～5）

```python
SECRET = re.compile(r"(?i)\b(pwd|password|uid|user id)\s*=\s*[^;'\"\s]*")


def err_line(e, width=120) -> str:
    """第 69 輪：例外訊息存進 collect_runs 前的處理。只留第一行、遮掉連線字串的帳密欄位與密碼原文，再截 width 字；空訊息用例外類別名稱。"""
    s = (str(e).strip().splitlines() or [""])[0].strip() or type(e).__name__
    s = SECRET.sub(lambda m: m.group(1) + "=***", s)
    pw = DB_CONFIG.get("password") or ""
    return (s.replace(pw, "***") if len(pw) >= 4 else s)[:width]
```

- 放在 `finish_run` 之後（`SECRET` 是模組層常數，`err_line` 前空 2 行）。`health.py` 新 import：`import re`、`from .config import DB_CONFIG, LOG_DIR`（原本只有 `LOG_DIR`）。
- `profile.py` 以 `from ..health import err_line` 使用：`health` 只 import `config`、`tradingcal`，沒有循環 import（複本實測 `twstock.collectors.profile` 先於 `health` 載入也正常，`test_iter59` 69 檔全跑通過）。
- 密碼只在函式內讀 `DB_CONFIG`，不存模組層、不印（驗收 5：測試檢查原始碼不含 `print`、`open(`、`global`，`DB_CONFIG.get("password")` 全檔只有 1 處）。
- PM 二之一 B 案例 #1～#20 全部逐字通過（`test_err_line`；密碼以 `mock.patch.dict(health.DB_CONFIG, …)` 設 `hunter22`／`abc`／空字串，離開即還原）。#8 = 82 字、#9 = 14 字也一併斷言。

### 2-2 `finish_run` 與 `catchup.py` 匯出段（F69-1；D434、D435、D446；驗收 6～14）

```python
def finish_run(cur, run_id, result, export_seconds, detail=None) -> None:
    """…（原 docstring 第一行不變）
    第 69 輪 F69-1：detail 有值（匯出失敗，含 export_error）時先改寫 detail，最後一個 UPDATE 仍是結果與耗時。"""
    if detail is not None:
        cur.execute("UPDATE collect_runs SET detail = ? WHERE run_id = ?", json.dumps(detail, ensure_ascii=False, default=str), run_id)
    cur.execute("UPDATE collect_runs SET outcome = ?, export_seconds = ? WHERE run_id = ?", result, export_seconds, run_id)
```

`catchup.py` `_run_locked` 匯出段（只列改動）：

```python
            print(f"  ❌ 匯出失敗：{e}")
            detail["export_error"] = health.err_line(e)       # 第 69 輪 F69-1：check 的網站匯出行顯示「訊息：」
        ...
            health.finish_run(conn.cursor(), run_id, result, export_seconds, detail if export_failed else None)
```

- `detail` 是 `write_run` 已寫入的同一個 dict，匯出失敗時只多 `export_error` 鍵，`finish_run` 整份重寫（PM A-1）。
- 匯出成功、`--no-export`、不需匯出：`finish_run(…, None)` 或不呼叫，SQL 與參數和改前逐字相同（R263）。
- 兩句 UPDATE 在同一條連線、同一次 `commit`；D446 = A 不另加保護（R272）。
- 終端機 `  ❌ 匯出失敗：{e}` 那行不改（仍是完整 `str(e)`；驗收 13 測試同時斷言終端機有完整訊息、`detail` 只有遮過的字串）。

### 2-3 `profile.RESULT` 與 `catchup.py` 帶出（F69-2；D438、D439；驗收 15～21）

`profile.py`：

```python
from ..health import err_line
...
RESULT = {}            # 第 69 輪 F69-2：最近一次寫入結果（catch-up 存進 detail.undated.profile）：{"n", "m"} 或 {"err"}
...
            n, m = acts.count("INSERT"), acts.count("UPDATE")
            RESULT.update(n=n, m=m)                        # 在 if rows: 區塊內 → 0 列不記
...
        print(f"  ⚠️  公司基本資料寫入失敗（產業別、股數照常更新）：{e}")
        RESULT["err"] = err_line(e)
```

`catchup.py` `execute_plan`：

```python
from .profile import RESULT as PROFILE
...
    if wrote_prices:        # 新股票要有產業別；產業鏈 30 天更新一次
        PROFILE.clear()                                                     # 第 69 輪 F69-2：公司基本資料寫入結果
        _guard("industry", errors, update_industry)
        undated.update({"profile": dict(PROFILE)} if PROFILE else {})
```

- 表不存在分支在 `RESULT.update` 之前 `return None` → 不記；兩個回應 0 列不進 `if rows:` → 不記；例外 → `{"err": …}`。印出文字與回傳值都不變（`test_iter59.check_save` 照常通過）。
- `industry.py` 0 行（R267）；`update_industry` 只有 catch-up 呼叫（R273）。
- 每次先清空：`update_industry` 在請求就丟 `FetchError` 時不會帶出上一次的值（驗收 19）。
- 寫入成功後在印 🏢 行時才出錯（實務上不會）→ `RESULT` 同時有 `n`、`m`、`err`，`load_state` 以 `err` 為準（PM A-2 末點，驗收 25）。

### 2-4 `load_state` 新 3 鍵（D440；驗收 22～28）

```python
    state["export_msgs"], state["profile_ok"], state["profile_errors"] = {}, None, []      # 第 69 輪 F69-1、F69-2
    state["export_errors"], state["export_ok"], state["gap_errors"] = [], None, []      # 第 62 輪 F62-2、F62-3
    state["balance_on"], state["run_errors"], state["ok_at"] = None, [], {}      # 第 58 輪
    for ...:
        ...（第 62 輪 gap_errors 之後，迴圈最後）
        if d.get("export_error"):                                                          # 第 69 輪 F69-1
            state["export_msgs"][finished] = d["export_error"]
        pf = und.get("profile") or {}                                                      # 第 69 輪 F69-2
        if pf.get("err"):
            state["profile_errors"].append((finished, pf["err"]))
        elif pf and state["profile_ok"] is None:
            state["profile_ok"] = finished
```

- 鍵順序：`list(state)[-9:]` = 新 3 鍵 → 第 62 輪 3 鍵 → 第 58 輪 3 鍵（`test_iter58:261` 的最後 3 鍵、`test_iter62.check_state` 的最後 6 鍵都不變）。
- 新取值不讀 `extra`：3 欄、4 欄舊列不丟例外；`export_msgs`、`profile_errors` 都**不看 outcome**（PM 二之八第 3 點）。
- `test_iter62._old_load_state` 會把 `setdefault(k, finished)` 之後到 `return state` 的程式整段拿掉，第 69 輪取值在那一段裡，新鍵維持初始值 → `test_iter62.check_state` 照常通過（實測）。
- docstring 在第 62 輪那行**緊接**之後加 1 行（逐字同 PM 二之一 E）。

### 2-5 `check` 輸出（D437、D440；驗收 29～40）

`check_report`（公司基本資料行尾）：

```python
    if profile is not None:
        out.append(profile_line(profile, days[-1], closed))                     # 第 62 輪 F62-4：只顯示，不算異常
        out[-1] += f"；最後寫入成功 {state['profile_ok']:%m/%d %H:%M}" if state.get("profile_ok") else ""     # 第 69 輪 F69-2
```

`run_fail_lines`（第 62 輪 `since`、`at` 之後）：

```python
    pe, pok = [r for r in state.get("profile_errors") or [] if r[0] >= since][::-1], state.get("profile_ok")     # 第 69 輪 F69-2
    if pe:
        out.append(f"⚠️  最近收集失敗：公司基本資料寫入，{at([t for t, _ in pe])}，訊息：{pe[-1][1]}；" +
                   (f"之後已成功（{pok:%m/%d %H:%M}）" if pok and pok > pe[-1][0] else "之後還沒有成功紀錄"))
    ex, eok = ...（不變）
    em = (state.get("export_msgs") or {}).get(ex[-1]) if ex else None                 # 第 69 輪 F69-1：最近一次失敗的訊息
    if ex:
        out.append(f"⚠️  最近收集失敗：網站匯出，{at(ex)}" + (f"，訊息：{em}" if em else "") + "；" + (…第 62 輪原文…))
```

- 失敗行順序：7 個資料集 → 公司基本資料寫入 → 網站匯出 → 資料缺口過大（同一個 `fails`）；結果行 `{k}` = `len(fails)`；新行不進 `lines`，❌ 計數、`suggest`、回傳碼不變（R271）。
- 沒有新鍵時：沒有「訊息：」段、沒有「最後寫入成功」、沒有新行，輸出和第 62 輪逐字相同（R265；第六節以正式資料實證）。
- 第 58、62 輪反證錨（R266）：`RUN_FAILS` 不加鍵、`    note = ` 仍 1 行；`test_iter62` 的 `EXB`（`    if ex:` 到 `    gp = `）、`GPB`、`PROF`、`INIT＋OLD58` 都還在而且只有 1 處；新程式註解寫「第 69 輪」，`catchup.py` 的「第 62 輪」仍只有 1 處。

### 2-6 文件（F69-4；驗收 50、51）

- `README.md`：PM 二之一 G-1、G-2 兩行逐字；`#` 前空白和上一行對齊（`test_iter68` 那行共 49 欄）。
- `docs/iterations/README.md`：第 68 輪那行之後一行，開頭逐字 `- 第 69 輪（2026-12-08 使用者選 check 小補充：F62-延伸a、b，五角色）。`，後接分析師、PM、設計摘要（PG、QA 完成後由主流程補在同一行句尾）。
- `docs/dblayout.md:995`：PM 二之一 H 改後逐字；同一節其他列、總覽、外鍵、索引不動。

---

## 三、舊測試（1 行，D444）與 PM 列的「不用改」（實跑確認）

| 檔案:行 | 改前 | 改後 | 實測 |
|---|---|---|---|
| `tests/test_iter24.py:425` | `        elif sql.startswith("UPDATE collect_runs"):` | `        elif sql.startswith("UPDATE collect_runs SET outcome"):` | 不改時，新程式下 `test_iter24` 在 `:426` `IndexError: tuple index out of range`（`detail` UPDATE 只有 2 個參數）；改後通過 |

- 複本乙 `test_iter01`～`test_iter69` **69 檔 0 FAIL**（第六節）；除上表外沒有任何舊測試失敗，沒有停下回報的情況。
- PM 二之六列的不用改：`test_iter03:697`（只 append）、`:1051～1053`、`:1283`、`:1317`；`test_iter58:261`；`test_iter62` 全檔；`test_iter59`；`test_iter09:203`、`test_iter10:236`、`test_iter52:270` —— 都在 69 檔全跑中通過。
- `test_iter03` 假世界的 `UPDATE collect_runs` 只 append 參數：匯出失敗時 `run_updates` 多 1 筆（`detail` 那句，參數 `(json, run_id)`），`[-1]` 仍是 `("abnormal", None, run_id)`。`test_iter69` 直接讀 `run_updates` 的這兩筆驗證順序與內容（PM 二之五末列的做法）。

---

## 四、新測試 `tests/test_iter69.py`（449 行、8 個 test、反證 37 項）

| test | 內容 | 驗收 |
|---|---|---|
| `test_err_line` | PM 案例 #1～#20 逐字、不含換行、1～120 字；`SECRET.pattern` 逐字；原始碼不含 `print`／`open(`／`global`，`DB_CONFIG.get("password")` 只有 1 處；#20 原文 125 字、結果不含 `hun` | 1～5 |
| `test_export` | `finish_run` 兩種呼叫的 SQL、參數、順序、不含 `finished_at`；假世界（`test_iter03.World`，11/02 新行情）匯出丟 `OSError("磁碟已滿")`／`SystemExit("❌ …\n第二行")`／`KeyError()`／含 `UID=sa;PWD=hunter22;` 的訊息：`run_updates` 兩筆，第一筆 `detail` = `write_run` 的 detail ＋ `export_error`，最後一筆 `("abnormal", None, 2)`，回傳 1、終端機行不變；匯出成功只有 `("ok", 1.0, 2)` 一筆；沒有新資料 0 筆；`catchup.py` 的 `finish_run` 呼叫只有 1 處而且逐字 | 6～14 |
| `test_profile_result` | `save_profiles`（`test_iter59` 的 `L`、`O` 與假連線 `Cur`）：成功 `{"n": 5, "m": 1}` 回傳 `(5, 1)`、MERGE 例外 `{"err": "資料庫連線中斷"}`、表不存在 `{}`、兩個回應 0 列 `{}`、解析例外（兩行訊息）`{"err": "欄位格式不符"}`；假世界 `update_industry` 替身寫 `RESULT`：成功／失敗帶進 `undated.profile`、空的不寫、上一次留值＋這次 `FetchError` → 沒有 `profile`、`errors` 有 `industry`、沒有新行情 → 沒有 `profile`；`industry.py` 不含 `RESULT` 且第 59 輪鎖的那行仍在、`export.py` 不含 `export_error`；`test_iter59.test_save` 照常 | 15～21 |
| `test_state` | 9 列假紀錄（含 n/m/err 並存、outcome = ok 的寫入失敗、4 欄與 3 欄舊列）：新 3 鍵取值、`list(state)[-9:]` 順序、既有鍵和「拿掉第 69 輪程式的同一份原始碼」逐一相同、沒有新鍵時維持初始值；`test_iter62.check_state` 照常；docstring 那行緊接第 62 輪那行 | 22～28 |
| `test_check` | `run_fail_lines`：N3、N4、N5、N6、N7、N8、N9、N10（23:59 不列、00:00 列）、N11 三行順序、`profile_ok` 等於失敗時間 → 「之後還沒有成功紀錄」、n/m/err 並存算失敗；`check_report`：N1、N2（另 2 家之後接）、失敗後的最後成功時間、沒有 `profile_ok` 不接字、`profile=None` 沒有行也不接字、N11 結果行 `{k}` = 3（回傳 0）與 N12（有 ❌，回傳 1、「另有最近收集 3 項失敗」、`suggest` 仍在最後，用 `test_iter58._expect` 比對整份輸出）、舊紀錄的網站匯出行逐字同第 62 輪；第 3 輪假世界 `run_check`（`test_iter62.check_run_check`）；`test_iter62` 的 `check_lines`、`check_result`、`check_place` 照常 | 29～40 |
| `test_qa62` | QA62-01 的 5 個缺口（第四節之二） | 41～45 |
| `test_docs_words` | README 兩行位置與內容、`README.md` 第 58 輪 `DOC` 三段仍在（`:51` 不變）、`docs/iterations/README.md` 新行緊接第 68 輪、`docs/dblayout.md` 新格只有 1 處而且舊格已不在、`test_iter24` 那行已改、`catchup.py` 的「第 62 輪」1 處與 `PROFILE.clear()` 1 處、`RUN_FAILS` 7 鍵、`    note = ` 1 行、`test_iter62` 的 4 個錨點各 1 處；用詞掃描 20 段 | 46～53 |
| `test_contrast` | 反證 37 項（第四節之一） | 3、45、54 |

- 不連網、不連資料庫；用到的既有測試工具：`test_iter03`（假世界、`env`）、`test_iter52`（`_grab_py`、`_fns`、`_mut`）、`test_iter58`（`N`、`FULL`、`RunCur`、`_expect`、`DOC`）、`test_iter59`（`_mod`、`Cur`、`L`、`O`）、`test_iter62`（`_ns`、`R`、`S0`、`GP`、`DOC_LINE`、錨點與檢查函式）。這些檔案都沒有改。
- 用詞掃描（驗收 53）：`health.py`／`catchup.py`／`profile.py` 中含「第 69 輪」的行、`err_line` 全文、`check` 新段與新行的 f-string、README 兩行、`docs/iterations/README.md` 新行、`docs/dblayout.md` 新格，共 20 段，對 `test_iter62.WORDS`（= `test_iter61.WORDS` 再加兩個守則詞）0 命中；段落數固定 20，改壞掃描範圍也會被擋下。反證用詞以 `sorted(WORDS)[0]` 動態取，不寫字面（QA67-01）。
- 不鎖 `industry.py`、`export.py` 的整檔雜湊（避免以後各輪改這兩檔時要動本測試）；改成檢查本輪不該出現的內容（`RESULT`、`export_error`），「0 變更」由 `git diff --stat`（驗收 46）確認。

### 4-1 反證 37 項（全部擋下；SA 逐項確認擋下原因都是斷言不符，沒有任何一項靠例外）

| # | 改壞 | 擋下的檢查 | PM 二之十 |
|---|---|---|---|
| 1 | 新鍵初始化放到第 58 輪三鍵之後 | `check_state`（位置） | load_state |
| 2 | 公司基本資料寫入失敗行放到網站匯出之後 | `check_lines`（N11 順序） | check |
| 3 | 新字串加入詞表詞 | `check_words` | 文件 |
| 4 | 先截再遮 | `check_err`（#20） | err_line |
| 5 | 拿掉 `(?i)` | `check_err`（#8、#9） | err_line |
| 6 | 拿掉 `user id` | `check_err`（#10） | err_line |
| 7 | 不比對密碼原文 | `check_err`（#11、#12） | err_line |
| 8 | 密碼長度門檻改 ≥ 3 | `check_err`（#13） | err_line |
| 9 | 不取第一行 | `check_err`（#8、#17、#18） | err_line |
| 10 | 空訊息回空字串 | `check_err`（#3、#4） | err_line |
| 11 | `width` 改 200 | `check_err`（#19） | err_line |
| 12 | `finish_run` 兩句順序對調（最後一句變成 `detail`） | `check_finish` | finish_run |
| 13 | `detail=None` 也寫 `detail` | `check_finish` | finish_run |
| 14 | 結果 SQL 加 `finished_at` | `check_finish` | finish_run |
| 15 | `catchup` 永遠傳 `detail` | `check_export`（匯出成功變 2 筆） | finish_run |
| 16 | `export_error` 存 `str(e)`（不經 `err_line`） | `check_export`（第二行、密碼） | — |
| 17 | 不清空 `RESULT` | `check_undated`（請求失敗帶出舊值） | catchup |
| 18 | 沒有結果也寫空 dict | `check_undated` | catchup |
| 19 | 沒有新行情也寫 `undated.profile` | `check_undated` | catchup |
| 20 | 0 列也寫 `RESULT`（`RESULT.update` 移到 `if rows:` 之外） | `check_result`（0 列變 `{"n": 0, "m": 0}`） | profile |
| 21 | 例外時不寫 `err` | `check_result` | profile |
| 22 | `profile_errors` 只收 abnormal | `check_state` | load_state |
| 23 | `profile_ok` 取最舊一筆 | `check_state` | load_state |
| 24 | `err` 與 `n` 並存算成功 | `check_state` | load_state |
| 25 | 「訊息：」放到行尾 | `check_lines` | check（D437） |
| 26 | 訊息取最舊一次 | `check_lines`（N7） | check |
| 27 | 最新一次沒有訊息時往前找 | `check_lines`（N8） | check |
| 28 | 寫入失敗範圍 `>=` 改 `>` | `check_lines`（N10） | check |
| 29 | 「之後已成功」用 `>=` | `check_lines`（相等時間） | check |
| 30 | 新行放進 `lines` | `check_report`（回傳碼） | check |
| 31 | `{k}` 不含新行 | `check_report`（結果行） | check |
| 32 | 沒有 `profile_ok` 也接字 | `check_report` | check |
| 33 | Q1：`run_check` 傳 `balance=None` | `check_q12` | QA62-01 |
| 34 | Q2：查前一季 | `check_q12` | QA62-01 |
| 35 | Q3：`export_ok` 只認 outcome = ok | `check_q3` | QA62-01 |
| 36 | Q5：缺口行 `>=` 改 `>` | `check_q5` | QA62-01 |
| 37 | Q11：lag 終點改用 `now.date()` | `check_q11` | QA62-01 |

- 每個反證替換前先斷言錨字串**只有 1 處**（驗收 45），找不到錨時不會靜默通過；也斷言改壞後的原始碼和原本不同。
- PM 二之十「文件」那一列（README 缺行、`docs/dblayout.md` 不同、`industry.py`／`export.py` 被改）由 `test_docs_words`、`test_profile_result` 的靜態斷言負責，不另做字串反證。

### 4-2 QA62-01 的 5 個缺口（D441 = A；`test_iter62` 不動）

| 缺口 | `test_iter69` 做法 | 改壞（反證 #） |
|---|---|---|
| Q1、Q2 `run_check` 的 `balance` 接線與季別 | 第 3 輪假世界；`balance_count` 換成記錄 `(y, q)`、回 `(7, 1)` 的替身，`check_report` 換成記錄 `balance` 的替身；12/04 00:08 執行 → `(2026, 3)`（並斷言 = `fin_latest_quarter(12/04)[:2]`）、`balance == (7, 1)` | 33、34 |
| Q3 `export_ok` 不限 outcome | 最新一筆 abnormal（月營收失敗）但有匯出耗時 → `export_ok` 是那一筆 | 35 |
| Q5 缺口行 00:00 邊界 | `gap_errors` 一筆剛好 12/03 00:00 → 列出 `資料缺口過大，12/03 00:00，…` | 36 |
| Q11 公司基本資料 lag 終點 | 12/04 00:08（`days[-1]` = 12/03），上市出表 11/27 → `已 4 個交易日沒有更新` | 37 |

- 分析師 `verify2.py` 的 Q1 替身在 `balance=None` 時會讓 `run_check` 解包 `None` 而丟例外；SA 改成替身固定回 `("", 0)`，讓反證 33 由斷言擋下。

---

## 五、驗收對照（60 條）

| 驗收 | 設計／測試 | 狀態 |
|---|---|---|
| 1～5 A `err_line` | 2-1；`test_err_line`、反證 4～11 | SA ✅ |
| 6～14 B `finish_run` 與匯出失敗 | 2-2；`test_export`、反證 12～16 | SA ✅ |
| 15～21 C 公司基本資料結果 | 2-3；`test_profile_result`、反證 17～21 | SA ✅ |
| 22～28 D `load_state` | 2-4；`test_state`、反證 1、22～24 | SA ✅ |
| 29～40 E `check` 輸出 | 2-5；`test_check`、反證 2、25～32 | SA ✅ |
| 41～45 F QA62-01 | 4-2；`test_qa62`、反證 33～37 | SA ✅ |
| 46 檔案範圍 | 第一節 numstat | SA ✅ |
| 47 行數 | `health.py` +34／−4、`catchup.py` +5／−1、`profile.py` +4／−0 | SA ✅ |
| 48 舊測試 1 行 | 第三節 | SA ✅ |
| 49 69 檔 0 FAIL | 第六節 | SA ✅ |
| 50 `docs/dblayout.md` 1 列 | 2-6；`test_docs_words` | SA ✅ |
| 51 README、docstring | 2-4、2-6；`test_docs_words`、`test_state` | SA ✅ |
| 52 反證錨 | 2-5 末點；`test_docs_words` | SA ✅ |
| 53 用詞 | 第七節；`check_words`、反證 3 | SA ✅ |
| 54 新測試涵蓋 | 第四節 | SA ✅ |
| 55 0 請求、0 寫入 | 守則 | SA ✅ |
| 56、57 PG 套用前後 | 第十節步驟；SA 以正式資料預算（第六節） | PG |
| 58～60 上線後 | 下一次使用者手動收集後；第一次真的匯出失敗時 | ⏳ |

---

## 六、唯讀核對與套用後預算（12/08 夜）

- `pgrep -fl twstock`：只有 8000 的 `twstock serve`。
- 唯讀 SELECT（`sa69v/ro69.py`，`load_state` 同一句 `SELECT TOP 200 …`）：`collect_runs` 43 筆；最新 3 筆 run 44（12/08 22:14:03，ok，有新資料，30.8 秒）、run 43（12/07 21:53:52，ok，30.9 秒）、run 42（12/04 22:08:22，ok，31.0 秒）；`detail` 含 `export_error` 或 `"profile"` **0 筆**；`company_profile` `TWSE 2026-12-07 1,098`、`TPEx 2026-12-08 900`。和 PM 核對相同。
- 唯讀 `python3 -u -m twstock check`（套用前，回傳 0）尾段：

```
當沖最新：上市 2026-12-08（1,247 筆）、上櫃 2026-12-08（859 筆）；參考值（未到 T+2）：12/07、12/08
公司基本資料：上市 1,098 家（出表 12/07）、上櫃 900 家（出表 12/08）
月營收 2026/11：已收 873 家（前一月 1,972 家的 44%），⏳ 公布期間（每月 10 日前）
第 3 季財報 2026Q3：已收 1,987 家（前一季 1,984 家的 100%），金融業 38／38 家，✅ 已齊；資產負債表 1,988 家

結果：無異常
```

- 套用後預算（複本內 `sa69v/cmp.py`，不連資料庫）：把上面 SELECT 得到的 43 列代入改前（HEAD `health.py`）與改後的 `load_state`／`run_fail_lines`／`check_report`：
  - 既有鍵全部相同；新鍵 `export_msgs = {}`、`profile_ok = None`、`profile_errors = []`。
  - `run_fail_lines` = `[]`；`check_report`（同一份假行情快照＋上面的公司基本資料）改前、改後**整份輸出與回傳碼相同**。
  - 所以 PG 套用前後的真實 `check` 應逐字相同（驗收 57；前提是兩次之間沒有新收集）。
- 複本乙（套用本輪 diff 後）`test_iter01`～`test_iter69`：**69 檔 0 FAIL**。
- 正式專案 `git apply --check docs/iterations/69/03-design.diff`：通過。

---

## 七、禁用詞檢查

- `03-design.diff` 新增行（排除 `WORDS = …` 定義行）與本檔，grep 使用者守則禁用詞（「借券賣出」例外）：**0 命中**（scratchpad `words.sh`）。
- 既有測試單字詞表（`test_iter61.WORDS`，含多個單字詞）：`test_iter69` 掃描 20 段 0 命中；本檔、README 兩行、`docs/iterations/README.md` 新行另以同一詞表掃描，0 命中。

---

## 八、風險

| 風險 | 處理 |
|---|---|
| `detail` 那句單獨失敗時結果那句也不寫（R272） | D446 = A 接受；實務上只有資料庫斷線會發生，那時結果那句本來也寫不進去 |
| 遮罩的已知限制（少於 4 字的密碼不比對、`Login failed for user 'sa'` 不遮、既有 `detail.errors` 不處理） | R262、Q69-1、Q69-2；`detail` 只在本機資料庫，不進匯出 JSON |
| 模組層 `RESULT` 被其他指令沿用（R273） | 只有 catch-up 讀；之後若有新呼叫端要自行清空 |
| 測試行數 449，高於 PM 估計 200～280 | 仍在每輪約 580 的上限內；多出的是 PM 案例表 20 例、`check` 逐字 12 例的資料行與反證 37 項（第 62、67 輪實際也都高於估計） |
| `test_iter69` 依賴 `test_iter03`、`52`、`58`、`59`、`62` 的工具與常數 | 同第 62 輪做法；那些檔案之後若改名或改常數，本測試要一起看 |
| 12/10 營收、12/11 匯出大小與耗時的確認 | `export.py`、`site/` 0 變更，收集請求數不變（R270） |

---

## 九、和 PM 的差異與發現

1. **程式與原型、PM 規格逐字相同**，沒有調整寫法；`health.py`／`catchup.py`／`profile.py` 的 numstat 和 PM 估計完全一致。
2. **QA62-01 的 Q1 替身**：分析師原型在「傳 `balance=None`」時是靠例外擋下；測試改成替身固定回 `("", 0)`，讓 5 個缺口的反證都由斷言擋下（驗收 45 的精神）。
3. **反證「新行放進 lines」**：直接呼叫 `run_fail_lines(state, …)` 的寫法在舊格式 state（沒有 `run_errors`）會丟 `KeyError`，改用只讀 `profile_errors` 的寫法，確保由回傳碼斷言擋下。
4. **「之後已成功用 `>=`」**：`load_state` 產生的 state 不會出現「`profile_ok` 等於失敗時間」，測試另以手寫 state 驗（驗收 31 後半），否則這個反證擋不下。
5. **不鎖 `industry.py`、`export.py` 整檔雜湊**（分析師工作量表曾列「雜湊不變」）：改成檢查不該出現的內容，避免以後各輪修改這兩檔時要改 `test_iter69`；「0 變更」由 `git diff --stat` 確認。
6. 新測試 449 行（PM 估 200～280），見第八節。

---

## 十、PG 上線步驟（D445 = A：QA 完成後、下一次使用者手動收集前）

| 步驟 | 指令 | 外部請求 | 說明 |
|---|---|---|---|
| 1 | `pgrep -fl twstock` | 0 | 只有 8000 的 `serve` 才繼續；有 `collect`／`history`／`catchup`／`export` 就等它結束（收集由使用者手動執行，沒有固定時段） |
| 2 | `python3 -u -m twstock check > 套用前.txt; echo $?` | 0 | 唯讀，記下輸出與回傳碼（驗收 57） |
| 3 | `git apply --check docs/iterations/69/03-design.diff` → `git apply docs/iterations/69/03-design.diff` | 0 | 失敗就停下回報 |
| 4 | `for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 \|\| echo FAIL $f; done` | 0 | 69 檔 0 FAIL；任何失敗就停下回報 |
| 5 | `python3 -u -m twstock check > 套用後.txt; echo $?`，`diff 套用前.txt 套用後.txt`；唯讀 SELECT `collect_runs` 最新紀錄、`detail` 含 `export_error`／`"profile"` 筆數 | 0 | 0 行差異、回傳碼相同、沒有新紀錄、新鍵 0 筆；若兩次之間有新收集，改以「差異只有公司基本資料行尾的『最後寫入成功』」判斷（PM 二之八第 8 點） |
| — | **不做**：`backup`、`setup-db`、`collect`、`export`、`history`、`catchup`、寫資料庫、git commit／push | — | 本輪不改表、不回補、不改匯出 |

---

## 需要使用者決定的事項（D447 起；目前最大 D446）

- **本輪 SA 沒有新的待決事項**（程式與文件逐字照 PM 規格；舊測試只有 D444 同意的那 1 行；沒有規格外的舊測試失敗）。下一個可用編號仍是 **D447**。
