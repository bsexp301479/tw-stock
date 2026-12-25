# 第 168 輪：累計年增改用官方累計營收

個股頁與選股的「累計年增」原本由本站各月營收加總，公司重編更早月份時和官方不同。官方檔（收集時本來就在讀的那一份）有累計欄位，改成收進資料庫、匯出時優先使用。**請求數不變。**

## 決定（都採傾向）

| 編號 | 問題 | 決定 |
|---|---|---|
| D1505 | 加哪些欄位 | `ytd_revenue`、`ytd_prev`（當月累計、去年累計，千元，BIGINT NULL）。不存官方百分比：個股頁要同時寫出兩個金額，只存百分比無法和金額對上；相除的結果和官方百分比 1,987 家全部相同（差 0.01 以內），也沒有 DECIMAL(10,2) 上限的問題 |
| D1506 | 上個月被更正時（第 163 輪 `_revise`） | `ytd_revenue` 加上差額（新營收 − 舊營收），`ytd_prev` 不變。不清成 NULL：清掉會退回自己加總，重編過的公司又會和官方差很多。不用下個月的檔反推：1 月的檔沒有去年 12 月的累計。限制：同時更正更早月份時，那一部分不會反映在上個月，最新月份仍是官方值 |
| D1507 | 去年累計 ≤ 0 | 照現有規則寫「--」（6901、3718、6945 三家；6901 官方用絕對值算成 163.66%，不採用） |
| D1508 | 個股 JSON | 有官方值的月份在列尾加兩個數字，沒有的月份維持 7 欄；舊頁面讀新資料、新頁面讀舊資料都能用 |
| D1509 | 「今年 vs 去年」的累計列 | 最新月份有官方累計時，兩個金額與年增都用官方值，不標「反推」；顯示的金額和表上各月相加不同時加一行說明 |
| D1510 | 「近 36 個月」新舊算法並存 | 不改舊月份，表下寫明從哪個月起用官方值、前後不宜直接比較 |
| D1511 | 舊月份要不要回補 | 不做：只有 mopsov 有舊檔，本輪不增加對它的使用 |
| D1512 | 舊網站 CSV | 收集與手動 `revenue` 本來就會讀的 CSV 有同名欄位，走同一個 `_record`，順便存；沒有新的請求 |

## 規則

- R990：收集時存官方累計與去年累計；`--force` 重抓時一起覆寫。
- R991：兩個官方值都有才用，累計年增 = 累計 ÷ 去年累計 − 1（去年累計 > 0），否則照舊自己加總（含第 158 輪的反推）。
- R992：更正上個月營收時，那個月的官方累計加差額；NULL 維持 NULL。
- R993：「近 36 個月」說明寫出官方值的起始月份。
- R994：「今年 vs 去年」累計列見 D1509；最新月份沒有官方值時整段照舊。
- R995：選股條件的說明改寫為官方優先。

## 用到累計年增的地方（全域找過）

| 地方 | 來源 | 處理 |
|---|---|---|
| 個股頁「近 36 個月」表與線 | `stocks/*.json` `revenue` 第 6 欄 | 匯出已換 |
| 個股頁「今年 vs 去年」累計列 | 前端自己加總 | 改用列尾兩欄 |
| 選股欄位、條件、預設組合「營收高成長」 | `screen.json` 的 `rc`（`revenue_stats`） | 同一個 `_revenue_rows`，匯出已換 |
| 排行、族群、比較頁、自選、新訊號 | 只用單月年增與新高 | 不受影響；`highlight_revenue`、`revenue_stats` 拆欄位的寫法配合加長的列 |

## 全市場新舊差異（2026/11，官方檔 1,990 家全部比對，離線計算）

| 項目 | 家數 |
|---|---:|
| 新舊都有值 | 1,956 |
| 其中不同（小數 2 位） | 170 |
| 差 0.1 個百分點以上 | 95 |
| 差 1 個百分點以上 | 29 |
| 差 5 個百分點以上 | 5 |
| 正負相反 | 3（1220：0.02 → −1.50；2701：−1.79 → 1.39；8092：−3.90 → 0.46） |
| 空白變有值 | 31（例：2881 3.52、2883 82.68、2885 78.05、7867 0.94） |
| 有值變空白 | 0 |
| 仍空白 | 3（3718、6901、6945，去年累計 ≤ 0） |

差最多：3226 8.59 → 42.07（33.48）、3664 −36.82 → −12.56、6617 57.91 → 46.40、6441 −26.84 → −36.57、6264 62.53 → 53.48。本站有 11 月、官方檔沒有的 6 家（4565、7801、7843、7861、7872、7901）照舊自己加總。

選股「累計年增 ≥ 20／30／50%」：686 → 704、475 → 491、251 → 261 檔。

## 上線步驟（依序）

新的收集與匯出程式都會讀寫新欄位，**資料庫沒有欄位時會出錯**，所以套用程式後要先跑 `setup-db`；加欄位不影響舊程式。過程中不可有 collect、export 在跑。

1. 備份：`python3 -u -m twstock backup`
2. 套用程式後加欄位：`python3 -u -m twstock setup-db`（只加兩個 NULL 欄位，可重複執行）
3. 試算：`python3 -u backfill.py <資料夾>`，應印出「填 1990 列；略過 []」，結尾「試算，已還原」
4. 寫入：同一指令加 `--write`；再跑一次應是「填 0 列」
5. 匯出：`python3 -u -m twstock export`（個股檔與 `screen.json` 都會變）
6. 核對：3226 累計年增 42.07、`screen.json` 的 `rc` 有 31 檔由空白變有值；再跑 `tests/test_iter126.py`、`test_iter158.py`、`test_iter168.py`（前兩個會讀 `site/data`）

補 11 月的程式（在專案目錄執行，讀已存的官方檔，不連外；檔案在本次 scratchpad 的 `rev163/`、程式在 `r168/backfill.py`）。只填兩欄都是 NULL、而且當月營收和檔案相同的列，寫入前比對其他欄位與其他列都沒有變：

```python
"""第 168 輪：用已存的官方 2026/11 檔補 monthly_revenue 的官方累計（不連外）。在專案目錄執行：
python3 -u backfill.py <放 TWSE.json、TPEx.json 的資料夾> [--write]；沒有 --write 只試算、最後還原。只填兩欄都是 NULL、而且當月營收和檔案相同的列，可重複執行。"""
import json, os, sys
sys.path.insert(0, os.getcwd())
from twstock import db
from twstock.collectors.revenue import _record
F = {r["公司代號"].strip(): _record(r) for m in ("TWSE", "TPEx") for r in json.load(open(f"{sys.argv[1]}/{m}.json")) if r["資料年月"] == "11511"}
assert len(F) == 1990, len(F)
Q = """SELECT s.stock_code, m.revenue_year, m.revenue_month, m.revenue, m.revenue_mom, m.revenue_yoy, m.ytd_revenue, m.ytd_prev, m.rev_id
       FROM monthly_revenue m JOIN stocks s ON s.stock_id = m.stock_id"""
conn = db.connect()
cur = conn.cursor()
get = lambda: {r[-1]: tuple(r[:-1]) for r in cur.execute(Q).fetchall()}
try:
    old, n, skip = get(), 0, []
    for rid, (code, y, m, rev, _, _, a, b) in old.items():
        f = F.get(code)
        if (y, m) != (2026, 11) or not f or a is not None or b is not None:
            continue
        if f["revenue"] != rev or f["ytd_revenue"] is None or f["ytd_prev"] is None:
            skip.append(code)
            continue
        cur.execute("UPDATE monthly_revenue SET ytd_revenue = ?, ytd_prev = ? WHERE rev_id = ? AND ytd_revenue IS NULL AND ytd_prev IS NULL", f["ytd_revenue"], f["ytd_prev"], rid)
        assert cur.rowcount == 1, code
        n += 1
    new = get()
    diff = [k for k in old if old[k] != new[k]]
    assert len(old) == len(new) and len(diff) == n and all(old[k][:6] == new[k][:6] and new[k][1:3] == (2026, 11) for k in diff)
    print(f"填 {n} 列；略過 {skip}；其他 {len(new) - n:,} 列不變；3226 = {[v for v in new.values() if v[:3] == ('3226', 2026, 11)]}")
    conn.commit() if "--write" in sys.argv else conn.rollback()
    print("已寫入" if "--write" in sys.argv else "試算，已還原")
except BaseException:
    conn.rollback()
    raise
finally:
    conn.close()
```

已用資料庫唯讀匯出的 91,741 列在 sqlite 演練：第一次填 1,990 列、其他不變，第二次填 0 列。

## 改了哪些

- `twstock/db.py`：兩行 `COL_LENGTH` ADD。
- `twstock/collectors/revenue.py`：`_record`、MERGE、`_revise`。
- `twstock/export.py`：`_revenue_rows` 加參數 `ytd`；查詢加兩欄；`revenue_stats`、`highlight_revenue` 只拆前 7 欄。
- `site/stock.js`：`renderRevenue`、`renderRevenueYoY`；`site/app.js`：選股說明一句；`site/index.html` 版號。
- `docs/dblayout.md`、`README.md`、`docs/iterations/README.md`。
- 舊測試：`test_iter163.py` 2 行（假資料表加 `ytd_revenue` 欄，更正時會寫到）；`test_iter158.py` 的選股說明字串 1 行，`check_data` 加「有官方累計時比官方值」；`test_iter126.py` 的獨立算法加「有官方累計就用官方值」2 行；`test_iter115.py` 1 行（單獨執行 `rng` 那行時多給 `ofc`）；`test_iter63.py` 1 行（`renderRevenue` 的鎖定雜湊，函式本輪有改）；其他是版號與 `relock.py` 重算的雜湊。
- 新測試 `tests/test_iter168.py`。

## 驗證

- 用同一支匯出函式把官方值套到全部 2,005 檔（模擬匯出後）：201 檔最新月份的累計年增改變（170 ＋ 31），其他月份逐欄不變；`test_iter126`、`test_iter158` 的實際資料核對在匯出前、模擬匯出後都通過。
- 瀏覽器用模擬資料看 3226、2881、3718、2330 的兩種檢視（1280 淺色與深色、375 淺色與深色、320 淺色）和選股條件（1280、375、320）：沒有橫向溢出、沒有程式錯誤。

## 沒驗到

- 沒有寫資料庫，也沒有跑 `setup-db`、`collect`、`export`；MERGE 的新欄位在 SQL Server 上沒有實際執行過，只核對字串，寫法同既有欄位。
- 更正上個月的差額只用自造資料測；要等 12 月營收公布（2027/01）才有真的案例。
- 畫面用模擬資料看，不是真的匯出檔。
