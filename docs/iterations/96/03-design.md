# 第 96 輪｜SA：收集小項（事件欄名不符提示、上櫃除權息日漲跌是文字）

- 撰寫日期：2026-12-20（日）；HEAD `f5c2f37`；輸入 `96/01-analyst.md`、`96/02-pm.md`（本輪 PM 兼 SA）。
- 產出：本檔、`03-design.diff`（標準 `a/`、`b/` 路徑；在專案根目錄 `git apply --check` 通過）。
- 守則：0 次外部請求、0 筆資料庫寫入、沒有讀 `.env`；試改都在 scratchpad 副本（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`；副本自建 git 只為產生 diff；測試用 `DB_SERVER=127.0.0.1,9`，不連資料庫）；沒有 git 寫入、沒有部署；沒有啟動任何 port、沒有開瀏覽器；8000、8003、10721 沒動。

---

## 一、改動說明

| 檔案 | 行數（+/−） | 內容 |
|---|---|---|
| `twstock/collectors/events.py` | +8／−2 | `parse_events_all`：`missing` 列出缺少的必要欄；有缺漏時 `rows` 非空才印 1-1 提示，之後照舊 `return [], []`。`fetch_events`：`TPEX_EX` 先存 `tables`，挑不到含「代號」的表且有任一表 `data` 非空時印 1-2 提示 |
| `twstock/collectors/daily.py` | +1／−1 | `_tpex_quote`「漲跌」行尾註解補除權息日是文字 |
| `twstock/export.py` | +1／−1 | `etf_gaps` docstring 第 3 行改正（程式不變） |
| `README.md` | +1 | 測試行（D747） |
| `tests/test_iter96.py` | +187 | 新測試（5 個 test，反證 12 項） |

- 程式合計 +10／−4（不含 README、測試），遠低於每輪上限；舊測試 0 行。
- 不新增表、不改表，不需要更新 `docs/dblayout.md`。
- `export.py` 只動 docstring：匯出結果不變，不需要重新 export；`test_iter40`、`test_iter46` 鎖的是 `etf_export` 原始碼雜湊，不受影響（全部測試已確認）。

### 1-1 新測試內容

| test | 檢查 |
|---|---|
| `test_parse` | 以 `exec` 執行 `events.py` 原始碼（`__package__ = "twstock.collectors"`），`redirect_stdout` 比對**整個** stdout：缺 1 欄／多欄有資料列印 1 行（逐字）；`rows=[]`、`None`、`fields=None` 不印；fixture 欄名齊全回傳值與第 95 輪相同（筆數＋JSON sha1） |
| `test_fetch` | 把模組裡的 `request` 換成假函式：沒有含「代號」的表且有資料 → 1-2 一行；空 `tables`、`data` 空或 `None` 不印；含「代號」的表（前面另有無關表）回傳值與第 95 輪相同；`TWT49U` 不印 |
| `test_quote` | `_tpex_quote` 遇「除息」「除權」「除權息」回 `None`、帶號數字照常；`daily.py` 註解、`etf_gaps` docstring 新字各出現、舊字「除息日也一樣」消失 |
| `test_files_words` | README 測試行在第 95 輪行之後；新程式行、新測試、`96/02-pm.md`、`96/03-design.md` 不含禁用詞（`T61.WORDS | T62.WORDS | T75.WORDS`） |
| `test_contrast` | 反證 12 項（見 `02-pm.md` A6），每項先確認原字恰好出現 1 次再改壞 |

---

## 二、PG 步驟

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑。
2. 專案根目錄：`git apply --check docs/iterations/96/03-design.diff`，通過後 `git apply docs/iterations/96/03-design.diff`。
3. 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，要 0 FAIL。
4. **不匯出、不 backup、不改網站、不發請求、不寫資料庫。**
5. `git status` 應只多 `README.md`、`twstock/collectors/daily.py`、`twstock/collectors/events.py`、`twstock/export.py` 修改與 `tests/test_iter96.py` 新檔（另有主流程自己的 `docs/iterations/` 檔案）。

---

## 三、舊測試

- 改動 0 行；沒有交辦以外的舊測試改動。
- `test_iter02:74` 執行時會多印一行「  ⚠️ TWT49U 欄名不符…」（該測試故意給缺欄資料），斷言不變，通過。

---

## 四、副本驗證紀錄

- 副本：`/private/tmp/claude-501/s/952825342630/scratchpad/sa96/repo`（HEAD `f5c2f37` 的檔案＋本輪改動）。
- `tests/test_iter96.py`：5 個 test 通過、反證 12 項全部擋下。
- 全部測試：0 FAIL（約 2 分 49 秒）。
- 假資料實際呼叫（副本中 `import twstock.collectors.events`，`request` 換假函式）：

| 呼叫 | 輸出 | 回傳 |
|---|---|---|
| `parse_events_all("TWT49U", 缺「權/息」, 1 列)` | `  ⚠️ TWT49U 欄名不符，缺少：權/息（本段事件略過）` | `([], [])` |
| `parse_events_all("TWTAUU", ["恢復買賣日期"], [])` | 無 | `([], [])` |
| `parse_events_all("TWTB8U", None, None)` | 無 | `([], [])` |
| `fetch_events("TPEX_EX", …)`，回應只有「日期、名稱」表且有 1 列 | `  ⚠️ TPEX_EX 找不到含「代號」的表（本段事件略過）` | `([], [])` |
| `fetch_events("TPEX_EX", …)`，`tables=[]` | 無 | `([], [])` |

- 警告只在「有資料列卻缺必要欄」與「櫃買有資料表卻沒有含『代號』的表」時出現，符合 R481。
- 專案目錄 `git apply --check docs/iterations/96/03-design.diff` 通過（5 檔，+198／−4）。

---

## 五、待決

- D747、D748 見 `02-pm.md` 第四節，已照 A 傾向決定。本檔沒有新的待決。

## 決定（2026-12-20，使用者授權照預設）
- D747、D748＝A；舊測試 0 行。
