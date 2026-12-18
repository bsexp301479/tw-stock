# 第 93 輪｜SA：新上市（櫃）月營收補收（R469）與回補 2026/05～11

- 依 `93/02-pm.md`（同一人兼任 PM、SA；D712～D715 已照 A 傾向決定），底稿 HEAD `274d2ec`。
- 產出：本文件與 `93/03-design.diff`（4 個檔案：程式 1、README 1、舊測試 1、新測試 1）。專案只新增 `02-pm.md`、`03-design.md`、`03-design.diff`，沒有套用。
- SA 外部請求 **2 次**（見 `02-pm.md` 第一節）；資料庫只做 SELECT；沒有 backup／collect／revenue／export／check；沒有 commit／push；沒有部署。

## 一、改動說明

### `twstock/collectors/revenue.py`（129 → 130 行，+3／-2，sha1 `85603cbb`）

1. `fetch_monthly_revenue` 的 docstring 補一句 R469（`need` 也含「該月結束後才加入本站」的代號）。
2. `collect_monthly_revenue` 查詢第 3 欄：

```sql
CASE WHEN EXISTS (… 上個月 …) OR s.created_at >= ? THEN 1 ELSE 0 END
```

   參數在上個月的年、月之後多一個 `date(year + month // 12, month % 12 + 1, 1)`（該月份的次月 1 日；12 月 → 隔年 1/1）。
3. 其餘不變：`need = {c for c, has_row, had in got if had and not has_row}` 照舊（`had` 現在表示「上個月有，或是新代號」），`pending`、`force`、MERGE、印出的文字都不變。

- 為什麼放在同一欄而不是多一欄：多一欄要改 `pending`、`need` 兩行的拆包與 `test_iter87` 的假資料 3 處；放同一欄只改參數，舊測試 1 行（D709 的 A 傾向是「約 2 行」，實際 1 行）。
- 每晚收集的請求數：OpenAPI 當期時只有出現新代號那個市場多 1 次（新代號在 OpenAPI 有營收時 0 次）；舊代號（存託憑證、已停止買賣）建立時間早，不會觸發。

### `README.md`（+2 行）

- 測試清單在 `test_iter92.py` 之後加 `python3 tests/test_iter93.py` 一行。
- 「第 92 輪選股…」段落之後加「第 93 輪新上市（櫃）月營收補收」一段（R469、CSV 依抓取當下名單、轉市場不比對另一市場、掛牌當時的最新月份要手動跑 `revenue`、不新增或修改資料表）。

### `tests/test_iter93.py`（新，163 行）

- `run()`：用 sqlite 執行 `collect_monthly_revenue` 的實際查詢（假連線；`date` 參數轉成 `YYYY-MM-DD HH:MM:SS` 字串），MERGE 只記下寫入的代號，請求用假函式並計數。CSV 片段 `SII9`、`OTC6` 取自 SA 本輪實際抓到的兩個檔（5＋2 列，備註欄改成 `-`）。
- `check_collect`：① 2026/09、OpenAPI 當期 → 寫 2330（OpenAPI）、6467（上個月有）、7710（新代號）、8058（建立時間剛好 10/01 00:00），不寫 5236（9/30 23:59:59 建立）、9103（存託憑證），2 次請求；② OpenAPI 不是當期 → 整份 CSV；③ 沒有新代號 → 1 次請求；④ 2026/12 跨年（12/31 建立不算、1/2 建立算）。
- `check_csv`：5236、8908 在 sii 2026/09、不在 otc 2026/06；上櫃 2026/06 舊月份只補到 7848（D712 的依據）。
- `check_docs`、`check_words`（含本輪 `02-pm.md`、`03-design.md`）。
- 反證 8 項：拿掉新代號條件、`>=` 改 `>`、用該月 1 日、跨年沒進位、新代號整份 CSV、舊代號也算新、README 少測試行、README 少轉市場說明。原始（改前）`revenue.py` 跑 `check_collect` 也會失敗（只寫 2330、6467）。

## 二、舊測試（1 行、1 檔；D709 已同意約 2 行）

| 檔案:行 | 改前 | 改後 | 原因 |
|---|---|---|---|
| `tests/test_iter87.py:109` | `… and cur.args[0] == (2027, 1, 2026, 12, "TWSE")` | `… and cur.args[0] == (2027, 1, 2026, 12, date(2027, 2, 1), "TWSE")` | 查詢多一個參數（次月 1 日）；`date` 該檔已 import |

- `test_iter87:273` 反證「上個月判斷用錯欄」的字串 `{c for c, has_row, had in got if had and not has_row}` 沒變，不用改。`test_iter09:197`（`fetch_monthly_revenue` 簽名）不用改。

## 三、驗證（SA 已做）

- 專案工作目錄 `git apply --check docs/iterations/93/03-design.diff` 通過。
- 副本（`rsync`，不含 `.git`、`.env`、`_backups`、`_archive`、`logs`）套用後全部測試 **91 檔 0 FAIL**（`DB_SERVER=127.0.0.1,9`）；`test_iter93` 反證 8 項都被擋下。
- 實際資料庫跑新查詢（只有 SELECT，參數同程式）：

| 月份 | 上市 `need` | 上櫃 `need` |
|---|---|---|
| 2026/09 | 6467、7710、7843、7861、7867、7901、8058 | 2249、4565、6747、6825、6898、6938、7801、7848、7869、7872、7889 |
| 2026/10 | 7843、7861、7901、8058 | 4565、7801、7872 |
| 2026/11 | 1589、7843、7861、7901、8058 | 4565、7801、7872 |

  （2026/09、10 OpenAPI 已不是當期，`need` 不影響；2026/11 是當期，新代號會補抓 CSV。）
- 資料庫時間 `GETDATE()` = 2026-12-18 17:40（UTC），`stocks.created_at` 確認是 UTC。
- 禁用詞（RULES 列表與 `test_iter61/62/75.WORDS`）：diff 新增行、`02-pm.md`、本文件 0 命中（`test_iter93.check_words`）。

## 四、PG 步驟

> 每一步記錄時間、輸出；任一停止條件（`02-pm.md` 2-4 的 S1～S8）成立就停下回報，已寫的列保留，不還原、不重跑。部署（D711）不在本流程，結束後另問使用者。

1. **確認沒有收集在跑**（S1）：`pgrep -fl twstock`。只可看到使用者的 `serve`（PID 10721），有 collect／history／catchup／export 就停。
2. **套用**：
   ```
   cd /Users/wudongliang/ClaudeWorkSpace/tw-stock
   git apply --check docs/iterations/93/03-design.diff && git apply docs/iterations/93/03-design.diff
   ```
3. **測試**：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，要 0 FAIL（91 檔）。
4. **備份**（R470）：`python3 -u -m twstock backup`，記檔名、大小、VERIFYONLY 結果；失敗就停（S1）。
5. **核對腳本**：SA 已存在 `/private/tmp/claude-501/s/952825342630/scratchpad/pg93/pg93_check.py`（不放專案；scratchpad 被清掉時照第五節重建，`diff` 確認內容相同），在該目錄先取快照：
   ```
   python3 -u pg93_check.py snap
   ```
   記下輸出的 `T0`、列數、checksum（SA 試跑時是 91,648 列；PG 時以實際為準）。
6. **逐月回補**（不加 `--force`；每月一個指令，印出請求數）：
   ```
   python3 -u -c "from twstock.collectors.revenue import collect_monthly_revenue as c; from twstock import fetch; c(2026, 5); print('請求', fetch.request_count())"
   python3 -u pg93_check.py check "<T0>" <列數> <checksum> 5
   ```
   依序把 `5` 換成 `6`、`7`、`8`、`9`、`10`、`11`（兩處都換）。每月：
   - 指令應印 `📋 TWSE 2026/MM：待補 N 家，寫入 K 家` 與 TPEx 一行；請求 2026/05～10 每月 4 次，2026/11 為 3～4 次；累計超過 30 次就停（S7）。
   - 核對腳本 rc ≠ 0 就停（S2 清單外、S3 超過上限、S4 確定組不是 7 列、S5 既有列改變、S8 數字不同）。
   - 出現 `FetchError`、封鎖頁訊息就停在該月（S6）。
   - 等同的既有指令是 `python3 -u -m twstock revenue --year 2026 --month M`（不印請求數，所以用上面的寫法）。
7. **核對 SQL（唯讀，腳本以外再看一次）**：
   ```sql
   -- ① 既有列：腳本的 check 已比對 T0 之前的列數與 CHECKSUM_AGG
   -- ② 補進的列：
   SELECT s.stock_code, s.market_type, mr.revenue_year, mr.revenue_month, mr.revenue, mr.revenue_mom, mr.revenue_yoy
   FROM monthly_revenue mr JOIN stocks s ON s.stock_id = mr.stock_id
   WHERE mr.created_at >= '<T0>' ORDER BY mr.revenue_month, s.market_type, s.stock_code;
   -- ③ 第 92 輪中間缺月 8 檔的 2026 年剩下幾格：
   SELECT s.stock_code, m.mm FROM stocks s CROSS JOIN (VALUES (5),(6),(7),(8),(9)) m(mm)
   WHERE s.stock_code IN ('5236','8908','7710','6467','2249','6898','6938')
     AND NOT EXISTS (SELECT 1 FROM monthly_revenue r WHERE r.stock_id = s.stock_id AND r.revenue_year = 2026 AND r.revenue_month = m.mm)
     AND (s.stock_code IN ('5236','8908') OR m.mm = 9);
   -- ④ 12/17～18 新增的 7 檔有 2026/10、11：
   SELECT s.stock_code, COUNT(*) FROM monthly_revenue r JOIN stocks s ON s.stock_id = r.stock_id
   WHERE s.stock_code IN ('8058','7843','7861','7901','4565','7801','7872') AND r.revenue_year = 2026 AND r.revenue_month IN (10, 11)
   GROUP BY s.stock_code;
   ```
   預期：② 14～88 列且都在 `02-pm.md` 2-3 表內；③ 7710、6467 沒有出現（確定補到），其餘看 CSV；④ 7 檔各 2（CSV 都有時）。
8. **匯出**：`python3 -u -m twstock export` 1 次，記耗時（近幾輪 33～38 秒，差 3 秒以上回報）。
9. **測試**：再跑一次全部測試，0 FAIL。
10. **check**：`python3 -u -m twstock check`，月營收一行 ✅；記下「另有 N 家停在較舊月份」那一行（可能只剩 1589 或不印）。
11. 記錄到 `docs/iterations/93/04-dev.md`：每月請求數與寫入列數、合計、backup 檔名、核對腳本最後一次輸出、③④ 結果、匯出耗時、Q93-11 的實際結果（5236、8908 的 2026/05～08 有沒有補到）。

## 五、核對腳本（`pg93_check.py`，只有 SELECT）

- SA 已用目前資料試跑：`snap` 正常；`check … 4` 通過（0 列）；`check … 9` 因確定組 0 列回傳 1；把 T0 提前到 12/16 時，列出 14 個清單外代號與既有列改變，回傳 1。

```python
"""第 93 輪回補核對（只有 SELECT）。
  python3 -u pg93_check.py snap                    → 印 T0（資料庫時間，UTC）、既有列數與 checksum
  python3 -u pg93_check.py check T0 列數 checksum 月  → 既有列不變、T0 之後寫入的列都在預期清單內；月 = 已跑完的最後一個月
回傳 0 = 通過，1 = 觸發停止條件。"""
import sys
sys.path.insert(0, "/Users/wudongliang/ClaudeWorkSpace/tw-stock")
from twstock import db

S = lambda t: set(t.split())
OLD_W, OLD_O = S("5236 8908 7843 7861 7867 7901 8058"), S("4565 6825 7801 7848 7869 7872 7889")
ALLOW = {**{(m, "TWSE"): OLD_W for m in (5, 6, 7, 8)}, **{(m, "TPEx"): OLD_O for m in (5, 6, 7, 8)},
         (9, "TWSE"): S("6467 7710 7843 7861 7867 7901 8058"), (9, "TPEx"): OLD_O | S("2249 6898 6938"),
         (10, "TWSE"): S("7843 7861 7901 8058"), (10, "TPEx"): S("4565 7801 7872"),
         (11, "TWSE"): S("1589 7843 7861 7901 8058"), (11, "TPEx"): S("4565 7801 7872")}
FIRM = {(9, "TWSE"): 7, (6, "TPEx"): 7}                                  # SA 實測 CSV 已確認的組
VALUE = {("7710", 9): 296265, ("6467", 9): 1185, ("8058", 9): 250247, ("7848", 6): 319307, ("4565", 6): 189326}
OLD_SQL = ("SELECT COUNT(*), CHECKSUM_AGG(CHECKSUM(rev_id, stock_id, revenue_year, revenue_month, revenue, revenue_mom, revenue_yoy, created_at)) "
           "FROM monthly_revenue WHERE created_at < ?")

conn = db.connect()
cur = conn.cursor()
if sys.argv[1] == "snap":
    cur.execute("SELECT CONVERT(varchar(23), GETDATE(), 121)")
    t0 = cur.fetchone()[0]
    cur.execute(OLD_SQL, t0)
    n, ck = cur.fetchone()
    print(f'T0="{t0}" 列數={n} checksum={ck}')
    sys.exit(0)
t0, n0, ck0, upto = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
bad = []
cur.execute(OLD_SQL, t0)
n, ck = cur.fetchone()
if (n, ck) != (n0, ck0):
    bad.append(f"既有列有變動：{n0}/{ck0} → {n}/{ck}")
cur.execute("""SELECT s.stock_code, s.market_type, mr.revenue_year, mr.revenue_month, mr.revenue
               FROM monthly_revenue mr JOIN stocks s ON s.stock_id = mr.stock_id
               WHERE mr.created_at >= ? ORDER BY mr.revenue_month, s.market_type, s.stock_code""", t0)
got = {}
for code, mk, y, m, rv in cur.fetchall():
    if y != 2026 or (m, mk) not in ALLOW or code not in ALLOW[(m, mk)]:
        bad.append(f"預期清單外：{code} {mk} {y}/{m:02d}")
    if (code, m) in VALUE and VALUE[(code, m)] != rv:
        bad.append(f"數字和 SA 抓到的 CSV 不同：{code} {y}/{m:02d} {rv}")
    got.setdefault((m, mk), []).append(code)
for (m, mk), codes in sorted(got.items()):
    print(f"  2026/{m:02d} {mk}：{len(codes)} 列 {' '.join(codes)}（上限 {len(ALLOW.get((m, mk), ()))}）")
for (m, mk), k in FIRM.items():
    if m <= upto and len(got.get((m, mk), [])) != k:
        bad.append(f"2026/{m:02d} {mk} 應寫 {k} 列，實際 {len(got.get((m, mk), []))}")
print(f"  T0 之後共 {sum(map(len, got.values()))} 列；既有列 {n}")
for b in bad:
    print("  ❌", b)
print("  通過" if not bad else "  停止")
conn.close()
sys.exit(1 if bad else 0)
```

- 注意：回補期間使用者若自己跑 collect，T0 之後會多出別的月份或代號 → 腳本判為清單外而停；所以第 1 步之後到第 7 步之間不要有其他收集。

## 六、行數

- 程式 +3／-2（上限 770）；測試：新 163 行＋舊 1 行（上限 580）；README +2。

## 七、回復方式

- 程式：`git apply -R docs/iterations/93/03-design.diff`（不影響資料）。
- 回補的列：從第 4 步的備份還原（使用者決定）；或只刪 `created_at >= T0` 的列（先用第 7 步 ② 唯讀列出，經使用者同意再刪）。

## 決定（2026-12-19，使用者授權各角色照預設）
- D712～D715＝A；舊測試 1 行（D709 範圍內）。
