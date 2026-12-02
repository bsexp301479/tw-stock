# 第 59 輪｜System Analyst：公司基本資料（F50-5）設計

- 撰寫日期：2026-12-03（週四），台北時間。
- 輸入：`59/01-analyst.md`（F59-1～F59-6、R153～R166、Q59-1～Q59-8；D315～D327 全 A）、`59/02-pm.md`（驗收 64 條；D328＝A 同意改 `tests/test_iter50.py:91`；D329＝A 12/04 白天套用；PM 自行決定 15 點照 PM）。
- 產出：本檔與 `59/03-design.diff`（在專案根目錄 `git apply --check` 通過）。
- **`docs/dblayout.md` 已在 diff 中同步更新**（檔頭一句、總覽一列、無外鍵清單、`stocks.listed_date` 說明、新 `company_profile` 小節）。

### 守則與做法

- 原型在 scratchpad 複本（`rsync` 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`、`output`）修改與測試；第二份乾淨複本實際 `git apply` 後與原型逐檔比對**完全相同**（`diff -r` 0 差異，不含 `site/data`、`__pycache__`）。
- **0 個外部請求**；解析原型用分析師 scratchpad `an59/` 的兩個回應檔（上市 1,098 列、上櫃 900 列）。
- 資料庫：**只有一次唯讀 SELECT**（12/03，用正式專案的 `twstock.db.connect()`，腳本放在 scratchpad）：`SELECT s.stock_code, d.trade_date FROM daily_prices d JOIN stocks s …` 與 `SELECT stock_code, market_type FROM stocks`，用來驗算新上市判斷（第四節）。沒有寫入、沒有 setup-db／collect／history／export、沒有備份或還原、沒有讀 `.env`。
- 正式專案只寫入本檔與 `03-design.diff`；沒有任何 git 寫入操作。
- 畫面檢查在複本 `site/` 用 `python3 -m http.server 8001`（假資料：把 `an59/` 回應轉成 `co` 寫進複本的 `site/data/stocks`，該目錄被 `.gitignore`，不在 diff 中），檢查完已關閉 8001；沒有用 8000。

---

## 一、總覽

| 編號 | 內容 | 檔案 | 行數（＋／−） |
|---|---|---|---|
| F59-1 | 新表 `company_profile`、setup-db 訊息一行 | `twstock/db.py` | ＋31 |
| F59-2 | 解析、清理、MERGE、失敗隔離；`update_industry` 呼叫一行 | 新檔 `twstock/collectors/profile.py`、`twstock/collectors/industry.py` | ＋148、＋3 |
| F59-3 | 讀表、`profile_export`、`co_note`、個股 JSON 的 `co`、📌 一行 | `twstock/export.py` | （合計）＋68／−3 |
| F59-4 | `is_new_listing` 純函式、快照 `lm` 那一行 | `twstock/export.py` | （同上） |
| F59-5 | `pf_listed` 純函式（`s` → `r`）、`perfHTML` 的 `r` 列與說明句 | `twstock/export.py`、`site/stock.js` | （同上） |
| F59-6 | 「公司資料」卡（`coLink`、`coYears`、`coHTML`）、基本面分頁插入點、`stock.js?v=` | `site/stock.js`、`site/index.html` | ＋24／−3、＋1／−1 |
| 文件 | README 說明一行＋測試清單一行；`docs/dblayout.md` | `README.md`、`docs/dblayout.md` | ＋2、＋43／−3 |
| 測試 | 新 `tests/test_iter59.py`；舊測試 `tests/test_iter50.py:91` 一行（D328） | | ＋486、＋1／−1 |

`git apply --numstat`（本檔第七節）：程式合計約 **＋275／−7 行**（PM 估 210～255；多出的部分主要是 `profile.py` 的欄位對照表與說明字串），新測試 486 行，都在單輪上限（程式約 770、測試約 580）內。

**與 PM 規格的重要差異：除了 `test_iter50:91`，還需要改 2 行舊測試才能全部通過（D330，見第八節）。** 本 diff **沒有**包含這 2 行；套用本 diff 後 `test_iter56`、`test_iter57` 會失敗，原因只有 `stock.js?v=` 被逐字鎖住。

---

## 二、F59-1 資料表 `company_profile`

### 2-1 DDL（`db.py`，放在 `share_distribution` 之後、`ALTER TABLE stocks ADD shares` 之前）

```sql
IF OBJECT_ID('company_profile') IS NULL
CREATE TABLE company_profile (
    id            INT IDENTITY(1,1) PRIMARY KEY,
    code          NVARCHAR(10)   NOT NULL,
    market        NVARCHAR(4)    NOT NULL CHECK (market IN ('TWSE','TPEx')),   -- 目前市場（櫃轉市時跟著改）
    full_name     NVARCHAR(60)   NOT NULL,
    founded       DATE           NULL,     -- 成立日期
    listed        DATE           NULL,     -- 目前市場的上市／上櫃日期
    capital       BIGINT         NULL,     -- 實收資本額（元）
    par_text      NVARCHAR(30)   NULL,     -- 每股面額原文（連續空白壓成一個）
    par           DECIMAL(10,4)  NULL,     -- 只有「新台幣 x 元」才填
    preferred     BIGINT         NULL,     -- 特別股（股）
    private_sh    BIGINT         NULL,     -- 私募股數（股）
    chairman      NVARCHAR(40)   NULL,
    president     NVARCHAR(40)   NULL,     -- 總經理欄原文（可能是「總裁」「執行長」）
    spokesman     NVARCHAR(30)   NULL,
    spokes_title  NVARCHAR(30)   NULL,
    tax_id        NVARCHAR(10)   NULL,     -- 統一編號
    address       NVARCHAR(150)  NULL,     -- 只存不顯示（上櫃多為英文）
    website       NVARCHAR(100)  NULL,
    foreign_reg   NVARCHAR(80)   NULL,     -- 外國企業註冊地
    out_date      DATE           NOT NULL, -- 最近一次看到的出表日期
    first_seen    DATE           NOT NULL, -- 第一次收到的台灣日期（只在新增時寫）
    updated_at    DATETIME       NOT NULL DEFAULT GETDATE(),   -- 業務欄最後一次變動（容器 UTC）
    CONSTRAINT UQ_company_profile UNIQUE (code)
)
```

- 22 欄（`id`＋19 個業務欄＋`first_seen`、`updated_at`），型別、NULL 與 PM 二之二 A 相同；沒有外鍵、沒有另建索引（UNIQUE 已涵蓋以代號查詢）。
- 位置：`DDL` 串列第 39 個（`share_distribution` 第 38 個之後）。`test_iter51:237`、`test_iter52:167`、`test_iter53:176` 的相鄰關係不受影響（實跑通過）；全部 DDL 不含 `description`。
- 欄寬依 `an59/` 實測最大值（清理後）：全名 30／60、董事長 31／40、總經理 22／40、發言人 10／30、職稱 10／30、地址 118／150、網址 50／100、註冊地 8／80、面額原文 28／30（壓縮空白後 15）。
- setup-db 完成訊息：在 `"day_trades、etf_day_trades、day_trade_market（第 55 輪）、"` 之後另起一行 `"company_profile（第 59 輪）、"`；`test_iter53:178` 的兩段字串仍在。
- `stocks` DDL、`merge_stocks`、`stocks.listed_date` 0 改動（`test_iter59` 以原始碼雜湊鎖 `43b97b7d422a`、`d28bae2c4262`）。

### 2-2 `docs/dblayout.md`（diff 已含）

| 位置 | 內容 |
|---|---|
| 檔頭第 5 行句尾 | 「第 59 輪的 company_profile 依 DDL 補寫，PK 名稱與筆數於 setup-db、第一次寫入後依 sys.indexes 與當天筆數補上」（`test_iter55:499` 那句不動） |
| 總覽（`market_holidays` 之後） | `| 基本資料 | [company_profile] | 公司基本資料（上市、上櫃官方每日快照） | 59 | {PG 寫入後填} |` |
| FK 樹 | 本表沒有外鍵，FK 樹不加；「沒有外鍵、以代號字串關聯的表」清單加 `company_profile.code`（官方代號原樣，含 DR 與已下市，不關聯 `stocks`） |
| `stocks.listed_date` | 「上市櫃日期（不使用，全為 NULL；上市、上櫃日期見 company_profile.listed）」（D317） |
| 新小節 `### company_profile`（「一、基本資料」最後） | 來源、時機、只存最新、下市保留、清理規則、只存不顯示的欄；22 欄欄位表；同代號取 `listed` 較晚、略過規則；索引／條件約束：PK（`{setup-db 後依 sys.indexes 填}`）、UNIQUE `UQ_company_profile`：(code)、CHECK market |

PG 在步驟 3（setup-db）後以唯讀 `sys.indexes` 取得 PK 系統名稱、步驟 4 後填筆數（兩個 `{…}` 佔位字）。

---

## 三、F59-2 收集（新檔 `collectors/profile.py`）

### 3-1 呼叫點（`industry.py`，＋3 行）

```python
from ..config import tw_now
from .profile import save_profiles
...
    tpex = request("GET", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O")
    save_profiles(twse, tpex, tw_now().date())     # 第 59 輪 F59-2：公司基本資料（同一份回應、在 stocks UPDATE 之前；失敗只 ⚠️）
```

- 請求數不變（仍是 `:19～20` 兩次）；`catchup.py`、`_guard`、`undated_errors`、`changed`、計畫鍵 0 行。
- `save_profiles` 內部 `try … except Exception`，**任何例外都不往外丟**；它用自己的 `db.connect()`（獨立連線、自己 commit），所以 `stocks` 的 UPDATE 照常執行，而且仍是最後一次 `execute`（`test_iter11:171～193` 一字不改通過）。

### 3-2 解析與清理（純函式）

| 函式 | 規則 |
|---|---|
| `text(v)` | `html.unescape` → `strip()`（含全形空白、`&#160;`）→ `""`、`－`、`-` 轉 None |
| `ymd(v)` | 西元 8 碼 → `date`；不是 8 碼數字或日期不合法（`20231340`）→ None |
| `roc(v)` | 民國 7 碼 → `date`（`1151201` → 2026-12-01）；失敗 → None，`parse_profiles` 改用當天台灣日期 |
| `par_value(t)` | 只在 `par_text` 完全符合 `新台幣 ?數字 ?元` 時回 `Decimal`；其他 None |
| `parse_profiles(rows, market, today)` | 欄名對照表 `FIELDS`（PM 二之二 A）；全部 `.get`；沒有代號的列跳過；`不適用` 只在 `par_text` 保留；`par_text` 連續空白壓成一個半形空白；**沒有全名或任一文字欄超過欄寬 → 略過並計數** |
| `pick(twse, tpex)` | 同代號兩市場都出現 → 取 `listed` 較晚；相同或都沒有 → 上市那筆 |

實跑 `an59/` 兩個回應（驗收 13）：上市 1,098、上櫃 900 列全部解析成功（略過 0），合併後 1,998 家、同代號 0 組；`listed` NULL 0、`founded` NULL 0；`par` = 10 共 **1,961**、其他新台幣面額 24（1 元 8、5 元 7、2.5 元 5、0.5 元 3、0.4 元 1）、`par` NULL **13**（無面額 2、`0.1` 2、`美金0.05元`、`美金0.0050元`、`泰銖1元`、`港幣0.1元`、`0.01`、`不適用`、`泰銖7.5元`、`HKD 0.1`、`美元 0.0010元`）；外國企業註冊地有值 131（101＋30）、特別股 > 0 24（21＋3）、私募 > 0 277。HTML 實體例（驗收 7）：1473 董事長 `楊青&#23791;` → `楊青峯`、3718 總經理 `何新斌&#160;` → `何新斌`。

### 3-3 寫入 SQL

```sql
MERGE company_profile AS t
USING (SELECT * FROM OPENJSON(?) WITH (code NVARCHAR(10), market NVARCHAR(4), full_name NVARCHAR(60), founded DATE, listed DATE, capital BIGINT,
       par_text NVARCHAR(30), par DECIMAL(10,4), preferred BIGINT, private_sh BIGINT, chairman NVARCHAR(40), president NVARCHAR(40),
       spokesman NVARCHAR(30), spokes_title NVARCHAR(30), tax_id NVARCHAR(10), address NVARCHAR(150), website NVARCHAR(100),
       foreign_reg NVARCHAR(80), out_date DATE)) AS s
ON t.code = s.code
WHEN MATCHED AND EXISTS (SELECT s.market, …, s.foreign_reg EXCEPT SELECT t.market, …, t.foreign_reg)   -- 業務欄 2～18（17 欄）
    THEN UPDATE SET market = s.market, …, foreign_reg = s.foreign_reg, out_date = s.out_date, updated_at = GETDATE()
WHEN NOT MATCHED THEN
    INSERT (code, market, …, foreign_reg, out_date, first_seen) VALUES (s.code, s.market, …, s.out_date, ?)
OUTPUT $action;

UPDATE t SET out_date = j.out_date
FROM company_profile t JOIN OPENJSON(?) WITH (code NVARCHAR(10), out_date DATE) AS j ON j.code = t.code
WHERE t.out_date <> j.out_date
```

- 欄位清單由 `COLS`／`BIZ` 產生（完整字面見 diff 的 `MERGE_SQL`）。`OUTPUT $action` 的 `INSERT` 數 = `{n}`、`UPDATE` 數 = `{m}`；業務欄全同的列 MERGE 不動，第二句只更新 `out_date`（不動 `updated_at`、不計入 `{m}`）。兩句同一連線、同一次 `commit`。
- 為什麼兩句：SQL Server 的 MERGE 只能有一個 `WHEN MATCHED … UPDATE`，無法同時「內容變動 → 更新全部並記 `updated_at`」和「只更新 `out_date`」。`EXISTS (… EXCEPT …)` 比較是 NULL 安全的，寫法和 `balance.py`、`financials.py` 相同；`MERGE … OUTPUT $action` 和 `news.py` 相同（都已在正式環境執行過）。
- 沒有 `WHEN NOT MATCHED BY SOURCE`：回應沒有的代號（下市）不刪、不改。
- 日期以 ISO 字串放進 JSON（`db.to_json` 不處理 `date`）；`par` 是 `Decimal`，`to_json` 轉成數字。
- 表不存在：先 `SELECT OBJECT_ID('company_profile')`，None → 印 ⚠️ 並跳過。兩個回應都是 `[]`（第 3 輪假世界）時不連資料庫，直接印 0 家的 🏢 行。

### 3-4 終端機文字（PM 二之一 A，逐字）

```
  🏢  公司基本資料：上市 {a:,} 家（出表 {M/D}）、上櫃 {b:,} 家（出表 {M/D}）；新增 {n:,}、內容更新 {m:,} 家
  ⚠️  公司基本資料：尚未建立 company_profile（請執行 setup-db），本次不寫入
  ⚠️  公司基本資料寫入失敗（產業別、股數照常更新）：{例外訊息}
```

- `{a}`、`{b}` = 合併（`pick`）後屬於該市場的家數；`{M/D}` = 該市場解析出的出表日期最大值，沒有列時 `--`。
- **差異（D331）**：有列被略過時，🏢 行最後多「`；略過 {k:,} 家（沒有全名或欄位過長）`」；略過 0 家時和 PM 逐字相同（本輪實測略過 0）。

---

## 四、F59-4 新上市判斷（`export.py`）

### 4-1 純函式

```python
def is_new_listing(listed, d0, days, fallback):
    if listed is None:
        return fallback
    if d0 < listed or listed < days[0]:
        return False
    return 1 <= len(days) - bisect_left(days, listed) <= 5
```

- 函式內不含 `limit_flag(`（`test_iter50:99` 全檔 2 次）。`listed` 晚於資料日 → `k = 0` → False。

### 4-2 快照那一行（逐字照 PM 骨架；`test_iter50.py:91` 同步改，D328）

```python
            **({"lm": lm} if (lm := None if no_trade else limit_flag(c[-1], chs[-1], is_new_listing(listed.get(code), d_[0], p_days, d_[0] > db_first and len(d_) <= 5))) else {}),   # 第 50 輪 F50-1（R73）：收在漲停 1、跌停 -1
```

- 行尾註解不變；舊條件字串留在同一行當退回值，`test_iter50:92、99、399`、`test_iter57:82、193` 不改、實跑通過。
- `listed` 由 `co_all, listed, co_out = profile_export(_load_profile(cur))` 取得（`conn.close()` 之前讀表）。

### 4-3 實際資料驗算（驗收 24～28、32；唯讀 SELECT，12/03）

把 `an59/` 回應的 `listed` 配上資料庫 `daily_prices`（2025-10-30～2026-12-02，`p_days` 265 天，**10/23、10/26 都不在**），逐檔逐日模擬匯出（`days` = 當天以前的 `p_days`、`d_` = 當天以前的日線）：

| 組合（舊條件, 新條件） | (代號, 日) 數 |
|---|---:|
| (False, False) | 518,661 |
| (True, True) | 412 |
| **(True, False)** | **10** |
| (False, True) | 0 |

- 判定不同的只有 **2832**（2025-11-03～11-07）與 **8291**（2026-02-25、02-26、03-02、03-03、03-04）各 5 天，和 PM 驗收 32 相同。注意 8291 的第 5 天是 **03-04**（PM 二之五 24 寫 02-25～03-03，2/27 休市），測試用自建日曆照 2/27 休市寫。
- 本站第一筆日線晚於 2025-10-30 的 85 檔：83 檔「上市日期之後第一個交易日 = 本站第一筆」（含 6898、6938：10/23 上櫃，10/27 起算 5 天 True、第 6 天 False），2 檔「上市日期早於本站日曆」（2832、8291）。5236、8908、6423 第一筆是 2025-10-30、`d0 < listed`，舊新條件都 False。
- 市場別和 `stocks.market_type` 不一致 0 檔；`stocks` 有、回應沒有的只有已下市 10 檔（1589、2867、3426、3454、4130、4987、5371、6747、6806、8183）。

---

## 五、F59-3 匯出 `co`、F59-5「本站資料」

### 5-1 讀表與轉換

- `_load_profile(cur)`：`OBJECT_ID` 為 None → None；否則一次讀 16 欄（不讀統編、私募、地址、`first_seen`、`updated_at`）。
- `profile_export(rows)` → `({代號: co}, {代號: listed}, {市場: 最新 out_date})`；`rows` 為 None → 三個空 dict（所有股票走退回條件）。`co` 鍵照 PM 二之二 G：`n f l c pv ps ch pr sp st w fr d`，值為 None 的鍵不輸出；`pv` 只在 `par != 10`（含 NULL）且原文有值時、`ps` 只在 > 0 時。
- 個股 JSON：原本 `_write(…, { … })` 改成先組 `sj = { … }`，`co` 是最後一個鍵（`"dt"` 之後），再呼叫 `pf_listed`，最後 `_write(…, sj)`。`"pf": stock_perf(` 字面與 `stock_perf` 本身不變（`test_iter23:67、133`、`test_iter51:327` 實跑通過）；`test_iter53:390` 的 `nx`／`mn` 相鄰字面不變。
- `latest.json`、`screen.json`、`etfs/`、`etfp/` 不加鍵（`co_all` 全檔只出現 4 次：指派、`sj`、📌 兩處）。

### 5-2 `pf_listed`

```python
def pf_listed(pf, listed, d0, days):
    if pf and pf[-1][0] == "s" and listed is not None:
        i = bisect_left(days, listed)
        if d0 < listed or listed < days[0] or i == len(days) or days[i] != d0:
            pf[-1][0] = "r"
    return pf
```

假資料實算（2002 個個股檔）：只有 **8291** 由 `s` 改成 `r`；2832 列數足夠，本來就沒有 `s` 列；6898、6938、7889 維持 `s`。

### 5-3 📌（`dt_note` 那行之後；不在 `test_iter50`、`test_iter51` 被 `exec` 的段落內）

```
  📌 公司基本資料：個股 {n:,} 檔有 co（出表 上市 {M/D}、上櫃 {M/D}）；新上市判斷沿用本站日線 {j:,} 檔
  📌 公司基本資料：尚未建立 company_profile（請執行 setup-db），co 不輸出，新上市判斷沿用本站日線
  📌 公司基本資料：company_profile 還沒有資料，co 不輸出，新上市判斷沿用本站日線
```

- `{n}` = `prices` 中屬於 `stocks` 且有 `co` 的檔數；`{j}` = `snapshot` 中沒有 `listed` 的股票數；某市場沒有列時 `{M/D}` 寫 `--`。

### 5-4 大小（驗收 38，以 `an59/` 回應加到複本現有 `site/data/stocks` 實算）

- `co` 1,992 檔（2,002 檔中 10 檔已下市、回應沒有）；`site/data/stocks` 46,079,339 → 46,506,639 bytes（**＋417 KB**，上限 600 KB）；2330.json 31,925 → 32,173（**＋248 bytes**，上限 400）；8291.json ＋223 bytes。
- 驗收 39「下市股票照樣有 `co`」只適用於第一次寫入**之後**才下市的股票；目前 10 檔下市股票在第一次寫入時已不在回應中，不會有 `co`（和驗收 59「表沒有的只有已下市 10 檔」一致）。

---

## 六、F59-6 網站（`site/stock.js`）

### 6-1 函式

- `coLink(w)`：原文以 `http://`／`https://`（不分大小寫）開頭就照用，否則前面補 `https://`；`new URL()` 解析成功、`protocol` 是 `http:`／`https:`、`hostname` 含 `.` 且不含空白 → `<a href="{esc(h)}" target="_blank" rel="noopener noreferrer" style="overflow-wrap:anywhere">{esc(原文)}</a>`；否則純文字 `esc(原文)`。`www.tsmc.com` → 連結、`javascript:alert(1)`／`http://x`／`triocean`／`a b.com`／`data:…` → 純文字。
  - 附註：因為沒有 scheme 時一律補 `https://`，`protocol` 檢查實際上不會不成立（保留是照 PM 二之二 F 的防線）；所以反證清單沒有「拿掉 protocol 檢查」這一項（改壞後行為相同，測試不可能擋下）。
- `coYears(d, t)`：完整年數，月日未到減 1（字串拆解，不經 `Date`，沒有時區問題；2000-02-29 → 2026-02-28 為 25、03-01 為 26）。
- `coHTML(co, mkt)`：照 PM 二之一 C 的 11 列與註記；每列 `<div class="al-near al-l"><span class="muted" style="flex:none;min-width:7.5em">{名稱}</span><span>{值}</span></div>`（既有 class `.al-near`、`.al-l`、`.muted`，加兩個 inline style，**`app.css` 0 行**，D327）。所有官方文字經 `esc`；「必列」沒值顯示 `--`；`pv`、`ps > 0`、`fr`、`w` 有才列。
- 插入點：`tab === 'fund' ? \`${data.co ? coHTML(data.co, data.market) : ''}${VAL ? …`（基本面分頁最上方；沒有 `co` 時模板輸出和改前逐字相同；`test_iter37:261` 順序不變）。
- `perfHTML`：列標題 `k === 'r'` → `本站資料<span>{md(b)} 起</span>`；說明句在 `s` 那句之後接 `r` 那句（PM 二之一 D 逐字，`{mk}` 用 `ls.slice(0, 2)` 取「上市／上櫃」）。沒有 `r` 列時輸出逐字不變（`test_iter46` `STOCK_SHA`、`test_iter23:210～216` 實跑通過）；參數與 `:382` 呼叫字面不變。
- 新程式不用 `replaceAll`、`.at(`、`??=` 等（日期格式化用 `.replace(/-/g, '/')`）。

### 6-2 `?v=`

- `index.html`：`stock.js?v=c5d8e024` → **`stock.js?v=22e72f70`**（`site/stock.js` sha1 前 8 碼）；`app.css?v=d1508f41` 等其他 5 個不變。

### 6-3 畫面檢查（8001，複本＋假資料；結束已關閉）

| 寬度 | 代號 | 結果 |
|---|---|---|
| 1024 | 2330、8291、9103（美金面額、百慕達）、1101（特別股）、5703（最長網址 50 字）、7812（無面額、董事長為法人代表 31 字） | 卡片出現在基本面分頁第一張；`scrollWidth` = 視窗寬 |
| 375 | 同上＋1589（已下市，沒有 `co`）、0050（ETF） | 0 水平溢出；1589、0050 沒有卡片 |
| 320 | 2330、8291、9103、1101、5703、7812 | 0 水平溢出、卡片內 0 個元素超出卡片右緣；卡片高 418～481 px |
| 375 | 8291 走勢分頁 | 近期表現最後一列「本站資料 02/25 起」、說明句與 PM 例逐字相同 |

- 主控台錯誤 0。320 寬排得下，不需要改 `app.css`（D327 維持 A）。

---

## 七、測試

### 7-1 結果

| 情況 | 結果 |
|---|---|
| 改前複本 `test_iter01`～`test_iter58` | 58 檔 0 FAIL |
| 套用本 diff（原型、第二份乾淨複本 `git apply` 各跑一次） | 59 檔中 **57 檔通過、2 檔 FAIL：`test_iter56`、`test_iter57`**，原因只有 `stock.js?v=c5d8e024` 被正向逐字鎖住（D330） |
| 套用本 diff ＋ D330 的 2 行（第二份複本） | **59 檔 0 FAIL**（含 `test_iter59`） |
| `git apply --check docs/iterations/59/03-design.diff`（正式專案根目錄） | 通過 |

`git apply --numstat`：

```
2	0	README.md
43	3	docs/dblayout.md
1	1	site/index.html
24	3	site/stock.js
1	1	tests/test_iter50.py
486	0	tests/test_iter59.py
3	0	twstock/collectors/industry.py
148	0	twstock/collectors/profile.py
31	0	twstock/db.py
68	3	twstock/export.py
```

### 7-2 `tests/test_iter59.py`（486 行，8 個 test、反證 40 項）

| test | 驗收 | 內容 |
|---|---|---|
| `test_ddl` | 1～5 | DDL 22 欄逐字、無 REFERENCES、全部 DDL 無 `description`、setup-db 訊息位置、DDL 串列位置；`stocks` DDL 與 `merge_stocks` 雜湊不變 |
| `test_parse` | 6～13 | `text`／`ymd`／`roc`／`par_value` 各例；內嵌官方回應節錄（2330、1473 實體字、9103 美金、6969 無面額、911608 不適用、5236 兩市場、8291 數字含逗號與全形空白、61 字全名略過）；`test_iter11` 3 個鍵的列略過不丟例外；`BIZ` 17 欄 |
| `test_save` | 14～22 | 假連線：SQL 順序 OBJECT_ID → MERGE → `out_date` UPDATE → `stocks` UPDATE（最後）；🏢 行逐字且在 🏷️ 之前；表不存在、MERGE 丟例外、解析丟例外 → ⚠️ 逐字、`stocks` 照常、2 次請求；兩個回應 `[]` 時不連資料庫；MERGE SQL 結構（EXCEPT 欄＝`BIZ`、不含 `out_date`、沒有 DELETE、`first_seen` 只在 INSERT）；直接執行 `test_iter11.test_f111_shares` |
| `test_new_listing` | 23～31 | 自建交易日曆（含 2/27、10/23、10/26 休市）：8291、2832、5236、8908、6423、6898／6938、7889、`listed` 晚於資料日；快照行 = `test_iter50.LM_LINE`、`limit_flag(` 2 次；表不存在 → `profile_export(None)` 全退回 |
| `test_export` | 33～41 | `profile_export` 三列（10 元不輸出 `pv`、外幣輸出、`ps` 0 不輸出、無 `null`）、`co_note` 4 種；`co` 是最後一鍵、`pf_listed` 在 `_write` 之前、📌 在 `dt_note` 之後；`pf_listed` 7 例 |
| `test_web` | 42～50 | node 執行 `perfHTML`（`r` 列、上市／上櫃說明句逐字）、`coHTML`（2330 整張卡逐字、TPEx 有才列四項、`--`、`esc`）、`coYears` 6 例、`coLink` 7 例；插入點字面、`stock.js?v=` = sha1、`app.css?v=d1508f41` |
| `test_docs_words` | 52～56 | README 一行必含字樣、沒有其他輪次、測試清單一行；`dblayout.md` 8 處；新字串（`profile.py` 說明與 `save_profiles`、`co_note`、`coHTML`、`coLink`、`perfHTML` 的 `r` 兩行、README 兩行，共 9 段）不含 `test_iter57.WORDS ∪ test_iter52.ADVICE` |
| `test_contrast` | 53 | 反證 40 項全擋（下表） |

驗收 57（其他檔 0 行）、58～64（PG／QA 上線與實際資料）不在單元測試內，由 PG／QA 依 `git diff --stat` 與唯讀 SELECT 核對。

### 7-3 反證清單（40 項，全部由 `test_iter59` 擋下）

DDL 少 UNIQUE、DDL 加外鍵、setup-db 訊息沒加、拿掉 `html.unescape`、「－」不轉 NULL、面額外幣也解析、面額空白沒壓縮、同代號取較早 listed、不適用每欄都保留、日期不合法丟例外、過長不略過、只改 out_date 也算內容更新、下市代號被刪、更新時覆寫 first_seen、保護只攔 KeyError、寫在 stocks UPDATE 之後、表不存在仍寫入、出表日期取最早、拿掉 `d0 < listed`（5236 誤判）、listed 早於日曆改退回條件（8291 仍為 True）、第 1 天改成 listed 當天（6898 少算）、`<= 5` 改 `< 5`、快照不用新函式、pv 在 10 元也輸出、ps 0 也輸出、NULL 輸出成 null、📌 出表取最早、co 寫在 dt 之前、r 改鍵不看 listed None（7889 變 r）、r 改鍵不比第一個交易日、網址不檢查主機名稱的「.」、少了 rel、滿 N 年用年份相減、拿掉 esc、沒有 r 列文字、co 不存在仍輸出卡片、?v= 沒更新、README 少「地址只存不顯示」、dblayout 少 UNIQUE、用詞（清單中的任一詞）。

PM 二之九列的「多打 1 次請求」由 `test_save` 的 `request` 呼叫數＝2 與 `industry.py` 中 `request(` 只出現 2 次擋下（改動 `industry.py` 新增請求時 mock 的 `side_effect` 也會用完而丟例外）。

---

## 八、舊測試

| 檔案:行 | 改前 | 改後 | 狀態 |
|---|---|---|---|
| `tests/test_iter50.py:91` | `LM_LINE = ('… limit_flag(c[-1], chs[-1], d_[0] > db_first and len(d_) <= 5)) else {}),'` | `LM_LINE = ('… limit_flag(c[-1], chs[-1], is_new_listing(listed.get(code), d_[0], p_days, d_[0] > db_first and len(d_) <= 5))) else {}),'` | **D328＝A 已同意，在 diff 中** |
| `tests/test_iter56.py:261` | `… for n, h in (("app.css", "d1508f41"), ("stock.js", "c5d8e024"), ("tools.js", "0a050889"),` | `… for n, h in (("app.css", "d1508f41"), ("stock.js", "22e72f70"), ("tools.js", "0a050889"),` | **未同意，不在 diff（D330）** |
| `tests/test_iter57.py:139` | `OTHER_V = (("app.js", "a18b2718"), ("app.css", "d1508f41"), ("stock.js", "c5d8e024"), ("tools.js", "0a050889"), ("compare.js", "f7e0bca5"))` | `OTHER_V = (("app.js", "a18b2718"), ("app.css", "d1508f41"), ("stock.js", "22e72f70"), ("tools.js", "0a050889"), ("compare.js", "f7e0bca5"))` | **未同意，不在 diff（D330）** |

- 理由：分析師與 PM 核對時以為 `stock.js?v=` 只出現在「舊值不在 HTML」的反向斷言；實際上第 56、57 輪的 `check_files` 正向逐字要求 `stock.js?v=c5d8e024`（鎖住「本輪沒有改其他 js」）。F59-5、F59-6 一定要改 `stock.js`，`?v=` 也一定要更新（`test_iter23` 會擋），所以這 2 行無法避免。改法只換雜湊字串，其他字元不變；第二份複本實測換上後 59 檔 0 FAIL。
- 其他舊測試 0 行（`test_iter11:171～193`、`test_iter23`、`test_iter37:261`、`test_iter46`、`test_iter51:327`、`test_iter53:176～178、390`、`test_iter55:499`、`app.css?v=` 4 處都實跑通過）。

---

## 九、驗收對照（64 條）

| 驗收 | 對應 | 驗收 | 對應 |
|---|---|---|---|
| 1～5 | 第二節、`test_ddl` | 33～39 | 第五節、`test_export`；38 實算 ＋417 KB／＋248 bytes；39 見 5-4 附註 |
| 6～13 | 3-2、`test_parse`；13 實算見 3-2 | 40～43 | 5-2、6-1、`test_export`／`test_web`、舊測試實跑 |
| 14～22 | 3-3、3-4、`test_save`；22 由 `git diff --stat` 核對 | 44～51 | 第六節、`test_web`；49 見 6-3；50 `app.css` 0 行 |
| 23～31 | 4-1、4-2、`test_new_listing` | 52 | **需 D330**（第八節） |
| 32 | 4-3（SA 已先驗算一次；QA 套用後重算） | 53～57 | `test_iter59`、`test_docs_words`；`docs/iterations/README.md` 第 59 輪一行照 PM 由 PG 寫，不在 SA diff |
| | | 58～64 | PG 步驟 4～7、QA（第十一節） |

---

## 十、風險

| 項目 | 說明與處理 |
|---|---|
| 舊測試 `stock.js?v=` 鎖定 | 未經 D330 同意前，套用後 `test_iter56`、`test_iter57` 失敗；PG 步驟 2 會停下。先取得 D330 再套用 |
| MERGE 比較用資料庫預設定序 | `EXCEPT` 依欄位定序比較（預設不分大小寫、忽略尾端空白），官方只改大小寫（例如網址 `WWW` → `www`）時不算變動、也不寫入新值；和 `balance.py`、`financials.py` 相同。影響只有大小寫，見 D332 |
| 新上市第 1 晚官方未出表（R163） | 表中沒有代號 → 走退回條件，結果和改前相同；📌 的 `{j}` 會是 1 |
| 本站漏收上市日 | 第 1 天會晚一天（和現行相同限制）；`pf_listed` 會把該檔標成「本站資料」（第一筆不是上市後第一個交易日），說明句寫「停止交易後恢復、轉換市場，或…」，不包含「本站漏收」這種原因（列 Q59-9） |
| 修改的既有行含禁用詞 | 基本面分頁插入點在既有一行（含既有「不代表股價便宜」說明）前面插入 `${data.co ? …}`，diff 的這一行因此出現既有字樣；新增文字本身 0 命中 |
| 收集時間 | `save_profiles` 每晚多一次 MERGE（約 2,000 列）與一次 UPDATE，在同一個 `update_industry` 內；耗時預估 1 秒以內 |
| 卡片高度 | 手機上卡片約 420～480 px，在基本面分頁最上方會把一年位置說明與河流圖往下推一屏 |

---

## 十一、PG 上線步驟（12/04（五）白天，照 PM 二之三 B；D329＝A）

| 步驟 | 指令 | 外部請求 | 說明 |
|---|---|---:|---|
| 0 | `pgrep -fl twstock`；看時間 | 0 | 開始前向使用者確認時段；避開 17:30、19:30、21:45、22:30 前後 20 分鐘；**確認 D330 已同意** |
| 1 | `python3 -u -m twstock backup` | 0 | 記下檔名、大小、驗證結果 |
| 2 | `git apply docs/iterations/59/03-design.diff`；依 D330 改 `test_iter56:261`、`test_iter57:139` 兩行；`docs/iterations/README.md` 第 59 輪一行；`for f in tests/test_iter*.py; do python3 -u $f >/dev/null 2>&1 \|\| echo FAIL $f; done` | 0 | 0 FAIL 才繼續 |
| 3 | `python3 -u -m twstock setup-db` | 0 | 唯讀查 `sys.indexes` 取 PK 系統名稱，填進 `dblayout.md` |
| 4 | `python3 -u -c "from twstock.collectors.industry import update_industry; update_industry()" 2>&1 \| tee logs/profile_first_59.log` | **2** | 🏢 行：上市約 1,098（出表 12/03 或 12/02）、上櫃約 900、新增 ≈ 1,998、內容更新 0、沒有「略過」；**請求數不是 2、任一請求失敗、家數不在上市 1,090～1,110／上櫃 890～910 → 停下回報，不重試** |
| 5 | `python3 -u -m twstock export` | 0 | 📌 公司基本資料一行：`{n}` ≈ 1,992、`{j}` 0 或個位數 |
| 6 | 唯讀 SELECT（驗收 59～62）；`python3 -m twstock check` | 0 | `check` 和改前相同；填 `dblayout.md` 筆數 |
| 7 | 全部測試再跑一次 | 0 | |

- 步驟 2 之後、步驟 3 之前若遇到排程：收集印「尚未建立 company_profile」⚠️、產業別照常、匯出退回現行判斷，不會失敗。

---

## 十二、待使用者決定事項（D330 起）

| 編號 | 事項 | 選項 | SA 傾向 |
|---|---|---|---|
| **D330** | 舊測試還要改 2 行：`tests/test_iter56.py:261`、`tests/test_iter57.py:139` 的 `("stock.js", "c5d8e024")` 換成 `("stock.js", "22e72f70")`（第八節逐字） | **A** 同意改這 2 行（只換雜湊字串）；B 不改，F59-5、F59-6（`stock.js`）延到下一輪，本輪只上收集、匯出與 F59-4（`index.html`、`stock.js` 不動，`co`、`r` 照樣匯出但網站暫不顯示） | **A**：F59-5、F59-6 一定要改 `stock.js`，`?v=` 不更新會被 `test_iter23` 擋；兩行只換雜湊，原本「其他 js 沒改」的用意由 `test_iter59.check_page` 的 sha1 比對接手 |
| D331 | 🏢 行有略過的列時，行尾多「；略過 N 家（沒有全名或欄位過長）」 | **A** 加（略過 0 家時和 PM 字面相同）；B 不加，略過只計數不印 | **A**：PM 二之六「官方欄名改名」時使用者能從收集輸出看到原因；本輪實測略過 0，平常不出現 |
| D332 | 內容比較的定序（第十節） | **A** 維持資料庫預設定序（和 `balance.py`、`financials.py` 相同；大小寫、尾端空白的變動不寫入）；B `EXCEPT` 兩邊文字欄加 `COLLATE Latin1_General_BIN2`，大小寫變動也算內容更新 | **A**：只影響大小寫，對畫面沒有實質差別；改 B 要在無法實測 SQL Server 的情況下新增寫法 |

- 下一個可用 D 編號：**D333**。

---

## 十三、新問題（Q59-9 起）

| 編號 | 問題 |
|---|---|
| Q59-9 | 新上市當天本站漏收（第一筆晚於上市後第一個交易日）時，`pf` 會標「本站資料」，說明句的原因列舉沒有「本站漏收」；目前一年內 0 檔，先記錄 |

## 十四、用詞檢查

- 已 grep 本檔與 `03-design.diff` 的新增行（`^+`）對照 25 個禁用詞：本檔 0 命中；diff 新增行 1 處，是第六節所述插入點所在的既有一行（既有說明「不代表股價便宜」，本輪沒有新增該字樣）。
- `test_iter59.check_words` 以 `test_iter57.WORDS ∪ test_iter52.ADVICE`（含單字「強」「弱」「熱」「冷」「貴」）掃描本輪新字串：0 命中。

## 使用者決定（2026-12-03）

- **D330 = A**：同意改 `tests/test_iter56.py:261`、`tests/test_iter57.py:139` 兩行（只把 `("stock.js", "c5d8e024")` 換成 `("stock.js", "22e72f70")`），PG 套用 diff 後一併修改。
- **D331 = A**、**D332 = A**。
- PG 時段：照 D329，**12/04（五）白天**套用（避開 17:30、19:30、21:45、22:30 前後 20 分鐘）；12/03 只做文件。
