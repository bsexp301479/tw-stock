# 第 91 輪｜SA：F87-10 來源確認（第一順位不可行）與 F87-7 改做前的待決

- 依據：`91/02-pm.md`（D652～D667 全部 A；舊測試 22 檔 26 行已同意）、`91/01-analyst.md`。PM 原型 `scratchpad/pm91/pm91-site.diff`、`pm91-tests.diff`。
- 底稿：HEAD `c36990d`（工作目錄另有 `docs/iterations/README.md` 第 91 輪一行與 `docs/iterations/91/`，主流程維護）。
- 本步驟：**外部請求 2 次**（都經 `twstock/fetch.py` 的 `request`，`isolated=True`）；**0 筆資料庫寫入**（1 次唯讀 SELECT 腳本，沒有建表）；專案只新增本檔。**本輪沒有 `03-design.diff`**（理由見第三節）。
- 原始回應存在 scratchpad（沒有放進專案）：`/private/tmp/claude-501/s/952825342630/scratchpad/sa91/raw/all_etf.txt`（64,143 B）、`/private/tmp/claude-501/s/952825342630/scratchpad/sa91/raw/robots.txt`（25 B）；唯讀查詢腳本 `/private/tmp/claude-501/s/952825342630/scratchpad/sa91/sel.py`。
- 編號：待決 D668 起；本步驟沒有新增規則；小問題 Q91-10 起。

---

## 一、請求紀錄

| # | 時間（12/17） | 網址 | 結果 |
|---|---|---|---|
| 1 | 23:15:38 | `https://mis.twse.com.tw/stock/data/all_etf.txt`（證交所基本市況報導網站「ETF 預估淨值」頁的資料檔） | 200，`text/plain; charset=utf-8`，內容是 JSON，64,143 B；`Last-Modified` 12/17 17:10（台灣時間）；單一 GET、沒有 cookie／token |
| 2 | 23:15 | `https://mis.twse.com.tw/robots.txt` | 200，全文兩行：`User-agent: *`、`Disallow: /` |

- 主機 `mis.twse.com.tw` 不在 `fetch.py` `MIN_INTERVAL`，用預設 3.0 秒；兩次之間有節流。
- 第 2 次請求用來確認 3-8 第 10 項（條款、robots），沒有留給第二順位（投信投顧公會）；理由：第一順位其他 9 項都通過，第 10 項是唯一還沒有實證的條件，不看就無法判斷第一順位。第二順位因此本輪沒有查（D669）。

---

## 二、第一順位來源：`all_etf.txt` 逐項確認（02-pm.md 3-8）

### 2-1 結構與欄位對應

- 頂層 `{"a1": [...]}`；`a1` 26 個元素：25 組（依投信分組）各有 `msgArray`、`refURL`（投信網頁）、`userDelay`、回應碼，最後 1 個是空物件 `{}`。回應碼欄名大小寫不一：22 組是 `rtCode`／`rtMessage`，3 組是 `rtcode`／`rtmessage`，值都是 `0000`／`OK`。
- `msgArray` 合計 372 列，每列 11 個鍵：

| 鍵 | 意義（對照證交所頁面欄名與本站資料驗證） | 實際值例 | 對應 `etf_nav` |
|---|---|---|---|
| `a` | 代號 | `00981A`、`00679B`、`0050` | `etf_id`（JOIN `etfs.etf_code`） |
| `b` | 名稱 | （略） | 不存 |
| `c` | 已發行受益權單位數（**和 `h` 同一天**，見 2-2 第 5 項） | `"14407019000"`、`40666000.00`（數字）、`"333,000"`、`"265761000.000000"`、整數 `5400` | `units` |
| `d` | 與前一日單位數差 | `"-11500000"`、`0.00` | 不存 |
| `e` | 成交價（資料日 `i` 的收盤；12/17 和 `etf_daily.close_price` 相同） | `"21.32"` | 不存 |
| `f` | 投信預估淨值（資料日 `i`，**盤中／收盤後預估**） | `22.51`（00693U） | 不收（N5 只看已公布淨值） |
| `g` | 預估折溢價（%，`e` 對 `f`） | `"-0.32"` | 不收 |
| `h` | **前一營業日單位淨值**（已公布值） | `"19.96"`、`"26.7487"` | `nav_unit` |
| `i` | 資料日期 `YYYYMMDD`（每列都有） | `"20261217"`（372 列全部） | 推 `nav_date` = `i` 的前一個交易日 |
| `j` | 資料時間 | `"17:01:15"`（各組不同，16:59～17:05） | 不存 |
| `k` | 未明（1～4，字串與整數混用） | `"3"`、`4` | 不存 |

- 型別不一致：`c`、`h` 有字串、整數、浮點三種（`(str,str)` 278 列、`(int,str)` 54、`(float,str)` 36、`(float,float)` 4）；`c` 有千分位逗號、`.000000` 尾巴。若之後採用，解析要先轉字串、去逗號，再用 `Decimal` 檢查是整數。

### 2-2 十項檢查

| # | 項目 | 結果 |
|---|---|---|
| 1 | 代號 | 鍵 `a`；372 列全部對得到 `etfs.etf_code`，沒有空白或市場前綴；尾碼 A 42、B 103、L 21、R 20、D 8、U 6、K 5、T 3、C 1、無尾碼 163；同一代號沒有重複 |
| 2 | 每單位淨值 | 鍵 `h`＝已公布的前一營業日淨值（不是 `f` 的預估值）；小數 2 位 259 列、4 位 112 列、1 位 1 列；372 列沒有空值、0 或 `-` |
| 3 | 淨值日期 | 每列沒有淨值日期，只有資料日期 `i`；淨值日要由 `i` 推前一個交易日（`market_holidays`）。8 檔主動 ETF 的 `h` 都等於投信清單 12/16 的 `nav_unit`（第 9 項），推法成立；跨境 ETF 沒有另外標日期 |
| 4 | 計價幣別 | 沒有幣別欄；K 尾碼 5 檔（00625K、00636K、00643K、00657K、00668K）是外幣計價（`e` 和本站 `etf_daily` 收盤相同，例 00657K 21.37），依 R455 用尾碼 K 排除 |
| 5 | 已發行單位數 | 鍵 `c`，單位是「單位」（不是千單位）；**和 `h` 同一天**：8 檔主動 ETF 的 `c` 全部等於投信清單 12/16 的 `units`，`d` 等於 12/16 減 12/15（例 00403A：14,407,019,000 − 14,418,519,000 = −11,500,000） |
| 6 | 涵蓋 | 12/17 有行情 376 檔中對到 **372 檔（98.9%）**：上市 253／257、上櫃 **119／119**；缺 00690、00911、00913、00996A。主動 A 對到 42／43、債券 B 103 全部、槓桿 21、反向 20、期貨 U 6 全部。含上櫃，不需要 D661 |
| 7 | 取得方式 | 單一 GET、不需 cookie／session／token、不需執行網頁程式；JSON（`text/plain` 標頭）、UTF-8、64 KB；全市場 1 次請求 |
| 8 | 時間 | 檔案 17:10 更新後，晚上（23:15）抓到的是 `i` = 12/17、`h` = **12/16** 的淨值：**所有 ETF（含國內）的淨值日都是前一個交易日**，不是當天。週末未實測，推測 `i` 停在最後一個交易日 |
| 9 | 和投信清單比對 | 8 檔主動 ETF 同日（12/16）`h` 和 `etf_holding_summary.nav_unit` **差 0.00 元**（00403A 7.50、00411A 8.99、00415A 6.55、00981A 19.96、00982A 15.15、00988A 12.58、00992A 11.58、00997A 8.93）；`c` 和 `units` 也全部相同 |
| 10 | 條款、robots | **`robots.txt` 是 `User-agent: *`、`Disallow: /`**：網站明示不允許自動程式存取任何路徑。回應本身沒有擋程式的跡象（200、正常 JSON） |

### 2-3 N1～N7 判斷

| # | 條件 | 判斷 |
|---|---|---|
| N1 | 需要登入、驗證碼、cookie／session、執行網頁程式 | 不成立 |
| N2 | 使用條款或網站明示限制自動程式存取 | **成立**（`robots.txt` `Disallow: /`） |
| N3 | 每晚 > 2 次請求 | 不成立（1 次） |
| N4 | 沒有淨值日期、也無法可靠推得 | 不成立（由 `i` 推前一交易日，8 檔驗證相符） |
| N5 | 只有盤中預估淨值 | 不成立（`h` 是已公布淨值） |
| N6 | 對到 < 339 檔 | 不成立（372 檔） |
| N7 | 8 檔中 ≥ 2 檔同日差 > 0.01 元 | 不成立（8 檔都 0.00） |

- **結論：第一順位不可行（N2）**。資料內容本身完全合用（涵蓋、日期、單位數、和投信清單一致），唯一的問題是網站以 `robots.txt` 明示禁止程式存取；依第 5 輪 D6 與 02-pm.md N2，不採用、不繞過（D668）。
- 第二順位（投信投顧公會）本輪沒有請求額度可查（D669）。依 PM 3-8 與 D652＝A，**本輪改做 F87-7**，F87-10 維持待辦並記下本節結果（D671）。
- PM 原型（`pm91-site.diff`、`pm91-tests.diff`）與 02-pm.md 第二～九節不套用；舊測試 26 行的同意隨之不用。核對：PM 原型 `pm91-tests.diff` 實際是 **22 檔、+26／−26**（02-pm.md 第五節寫「21 檔」是筆誤，表格本身列了 22 檔）。

### 2-4 若之後重啟 F87-10，可直接沿用的事實

- 這個來源晚上拿到的淨值一律是前一交易日 → 卡片會全部走 R450「淨值日早於頁頭收盤日」那條路，`pm` 詞條 02-pm.md 2-3 寫的「含國外成分的 ETF 淨值常晚一個交易日」要改成「全部晚一個交易日」（Q91-10）。
- `make_plan` 的「最近一個應有資料的交易日」要定義成「最近交易日的前一個交易日」，否則 D663 會讓每晚都重抓（Q91-10）。
- 單位數 `c` 和淨值 `h` 同一天，規模 = `c × h` 不用再調整。

---

## 三、F87-7 承銷價：為什麼本步驟沒有 diff

- 02-pm.md 第一節寫明：SA 判定來源不可行時「本檔第二～九節作廢，**另寫 PM**」。F87-7 目前沒有 PM 規格（畫面位置、逐字文字、`co` 鍵名、驗收）。
- F87-7 上市部分的來源是證交所 OpenAPI `/v1/company/newlisting`。第 59 輪實測過（797 列），但**那份回應沒有留下**（`60/01-analyst.md` 已記），專案文件只寫了中文欄意（申請日、審議日、上市買賣日期、承銷價、承銷商、`Note`），**沒有記下 JSON 鍵名、日期格式（民國或西元）、承銷價格式**。本機與 scratchpad 也找不到該檔。
- 本步驟兩次請求已用完（第一節），無法再實測 `newlisting`。只憑記憶寫鍵名做解析、測試 fixture，PG 第一次收集時鍵名不符就整份 `SchemaError`，整份 diff 要重做；因此不寫 diff，改列待決 D670。
- 已知、可直接給 PM 的事實（0 請求）：
  - 上櫃首日參考價 = 第一筆 `daily_prices` 的「收盤 − 漲跌」（分析師 1-2 已驗證 6 例）；分割新設（7819）、轉換控股（3718）也算得出值，所以畫面字樣用「首日參考價」就不必排除（是櫃買中心公布的事實，只是不等於承銷價），可解決 Q91-2 大半；第一筆日線日期 ≠ `co.l` 上櫃日時（Q91-1 的 6898、6938）不輸出。
  - 上市首日官方漲跌全部是 0，只能用 `newlisting`。
  - `openapi.twse.com.tw` 已在 `MIN_INTERVAL`（1.0 秒）；專案現有 4 個資料集用同一主機。
- F87-7 若照 D670＝A 進行，SA 下一步：用 1 次請求抓 `newlisting` 存 scratchpad，記下鍵名、日期格式、承銷價空值寫法、`Note` 值分布、最近上市的代號（例：本站近一年上市 30 檔是否都在），再依 PM 規格寫 diff。

---

## 四、資料庫與環境

- 唯讀 SELECT（`sel.py`，一次連線）：`etfs` 379 檔（上市 257、上櫃 122）；12/17 有行情 376 檔；`etf_holding_summary` 12/15 起 8 檔；`etf_daily` 12/16～12/17 收盤 8 檔對照。**0 筆寫入、沒有建表、沒有 backup 需要。**
- 沒有開 port（本步驟不看畫面）；沒有停任何程式；沒有讀 `.env`；沒有改 Homebrew／OpenSSL／ODBC 或任何系統設定。

---

## 五、待決事項（D668 起；使用者授權照傾向，主流程可直接採 A）

| 編號 | 題目 | A | B | 傾向 |
|---|---|---|---|---|
| **D668** | 第一順位 `mis.twse.com.tw` 的 `robots.txt` 是 `Disallow: /` | 依 N2 判不可行，不採用、不繞過 | 視為可行（其他 9 項都通過，資料和投信清單完全一致） | **A 傾向**：N2 是 PM 事先定的標準，第 5 輪 D6 也是遇到限制就不繞過 |
| **D669** | 第二順位（投信投顧公會）本輪沒查 | 本輪不再查，記入 F87-10 待辦，下次分析時先查 | 主流程再給 1～2 次請求查第二順位 | **A 傾向**：D652＝A 已定不可行就改做 F87-7；第二順位條款與格式未知，查完也要重寫規格 |
| **D670** | F87-7 改做的順序 | PM 先寫 F87-7 規格（02-pm.md 第一節已寫「另寫 PM」），SA 再用 1 次請求確認 `newlisting` 鍵名後寫 diff | SA 憑記憶的鍵名直接寫 diff，PG 第一次收集時再驗證 | **A 傾向**：鍵名沒有紀錄，B 猜錯就整份 diff 重做；A 只多 1 次請求 |
| **D671** | F87-10 待辦內容 | 記下本檔第二節（372／376 檔、含上櫃、淨值日一律前一交易日、單位數同日、8 檔差 0.00、robots 限制），PM 原型保留在 scratchpad 不套用 | 刪除原型、只記一行 | **A 傾向**：之後換第二順位來源時，表、匯出、畫面規格（R453）可以沿用 |

---

## 六、小問題（Q91-10 起）

- **Q91-10**：若之後用「晚上拿到前一交易日淨值」的來源，02-pm.md 2-3 的 `pm` 詞條文字與 3-4 的抓取條件要依 2-4 改寫。
- **Q91-11**：`all_etf.txt` 缺 00690、00911、00913、00996A（12/17 都有行情）；原因未查。
- **Q91-12**：專案現在收集用的其他主機（例如 `www.twse.com.tw`）若也有 `robots.txt` 限制，現行收集是否一致，本輪沒有額度確認，只記錄。

---

## 七、交接

- 產出：本檔（專案只新增這一個檔）；沒有 `03-design.diff`、沒有副本測試（沒有程式改動）。
- 請求 2 次；資料庫 0 寫入；port 沒有使用。
- 下一步（D670＝A）：PM 寫 F87-7 規格 → SA 1 次請求確認 `newlisting` → diff。

## 決定（2026-12-17，照使用者授權依傾向）
- D668～D671＝A：F87-10 第一順位（mis.twse.com.tw）因 robots.txt `Disallow: /` 不採用、不繞過；第二順位留待 F87-10 待辦下次先查；PM 原型留在 scratchpad。
- 依 D652 本輪改做 F87-7：先由 PM 寫規格，SA 再用最多 2 次請求（`/v1/company/newlisting` 1 次，必要時該站 robots.txt 1 次）確認欄位後寫 diff。

---
---

# 第 91 輪｜SA（第二份）：F87-7 新上市承銷價／首日參考價設計

- 依據：`91/02b-pm.md`（D672～D681＝A；舊測試 11 檔 11 行已同意）、`91/01-analyst.md` 一、本檔前段（F87-10 不可行、三之已知事實）。PM 原型 `scratchpad/pm91b/pm91b-site.diff`、`pm91b-tests.diff`（照用，`stock.js?v=2790bb1c`）。
- 底稿：HEAD `c36990d`。本步驟 **外部請求 2 次**（都經 `twstock/fetch.py` 的 `request`，`isolated=True`）；**0 筆資料庫寫入**（唯讀 SELECT 腳本 3 支；沒有建表、沒有 backup 需要）；專案只更新本檔、新增 `03-design.diff`。
- 原始回應與腳本在 scratchpad（不放進專案）：`/private/tmp/claude-501/s/952825342630/scratchpad/sa91b/raw/newlisting.json`（232,239 B）、`raw/nl.headers.txt`、`raw/sel.out`（對照結果）、`raw/sim.out`（匯出模擬）；腳本 `sa91b/bin/get.py`、`sel.py`、`sim.py`、`parse.py`。副本 `sa91b/proj`。
- 編號：待決 D682 起；規則沿用 R458～R464（R461 依 D683 收緊）；小問題 Q91-19 起。

## 一、請求紀錄

| # | 時間（12/18 台灣） | 網址 | 結果 |
|---|---|---|---|
| 1 | 02:23:08 | `https://openapi.twse.com.tw/v1/company/newlisting` | 200，`application/json`（gzip，UTF-8），232,239 B；`Last-Modified` 12/17 05:20（台灣）；`Content-Disposition: attachment;filename=newlisting.json`；沒有 `Set-Cookie`、沒有導向 |
| 2 | 02:23:53 | `https://openapi.twse.com.tw/robots.txt` | **404**（這個主機沒有 robots.txt，沒有限制程式存取的宣告） |

- 第 2 次是 3-7 第 9 項（robots）。404 表示沒有 robots 規則；同主機現有 4 個資料集（`t187ap03_L` 等）也一樣沒有受限的宣告。

## 二、3-7 九項實測

| # | 項目 | 結果 |
|---|---|---|
| 1 | 回應 | 200、JSON、UTF-8、232 KB；頂層是 list，**797 列**（同第 59 輪）；每列 13 個鍵、全部相同 |
| 2 | 代號鍵 | `Code`；797 列都是 4 碼數字、沒有前後空白或全形、沒有重複代號；沒有 ETF（00 開頭）、TDR（91 開頭）；公司名含 KY 103 列 |
| 3 | 上市日期鍵 | **`ApprovedListingDate`**，民國 7 碼（`1151030`）；420 列有值、377 列空字串（較早年代的案子，沒有任何日期）。**`ListingDate` 不是上市日**：只有 43 列（2011～2012 年）有值，且都早於 `ApprovedListingDate`；和 `company_profile.listed` 相等 0／33 列，`ApprovedListingDate` 相等 **393／395** 列。日期範圍 2011-01-03～2026-10-30，沒有未來日期 |
| 4 | 承銷價鍵 | `UnderwritingPrice`；字串、一律 2 位小數（529 列）、沒有千分位，範圍 7.00～1,495.00；空白寫法是 `""`（268 列），沒有 `-`、`0`。櫃轉市 241 列全部空白；轉投控上市也是空白 |
| 5 | 備註鍵 | `Note`；空白 442、櫃轉市 237、科技事業 45、創新板 33、轉金融控股 13、創新板採無面額發行 2、創新板第一上市 2、櫃轉市＋科技事業 4、文創事業 2、其餘 1 列各一。**含「轉」的值**：櫃轉市（4 種寫法 241）、轉金融控股 13、「某公司於當日下市，轉投控上市」11 種、轉金控上市 1、股份轉換 1、轉換股份 1——都是櫃轉市或股份轉換成立控股，不是新上市承銷，R460 排除恰當。最長 29 字 → `note` 定 `NVARCHAR(60)` |
| 6 | 重複 | 同代號同上市日 0 組；同代號不同上市日 0 組（797 個代號各 1 列） |
| 7 | 近一年對照（資料日 12/17） | `company_profile` 上市、近一年上市 **32 檔**（PM 寫 31；6272 2025-12-22、6921 2025-12-23 也在一年內）：**32 檔都對到同一上市日**，上市日和 `company_profile.listed` 全部相等（0 檔不同）；扣 5236、8908（`Note` 櫃轉市、承銷價空白）後 **30 檔全部有承銷價**；回應裡近一年上市的列也只有這 32 檔，沒有遺漏 |
| 8 | 其他欄 | 沒有出表日期欄（`seen_date` 用台灣日期，同 `company_profile.first_seen` 的做法）。其他欄：`Company`、`ApplicationDate`、`Chairman`、`AmountofCapital `（鍵名尾端有空白）、`CommitteeDate`、`ApprovedDate`、`AgreementDate`、`Underwriter`，都不存 |
| 9 | robots／條款 | robots.txt 404（沒有規則）；回應沒有 403／429／封鎖頁；是證交所開放資料平台的正式端點 |

- 不在 `stocks` 的列：有上市日期 420 列中 21 列（已下市），寫入時略過（`stock_id` 外鍵）；預估第一次寫入 **399 列**。

### 不可行條件

| # | 判斷 |
|---|---|
| M1 | 不成立（robots 404、回應 200、沒有封鎖） |
| M2 | 不成立（有承銷價欄；候選 30 檔中 30 檔有承銷價，100%） |
| M3 | 不成立（民國 7 碼可解析；上市日和 `company_profile.listed` 不同 0 檔） |
| M4 | 不成立（單一 GET、JSON、不需 cookie） |

- **結論：可行**，D680 不適用，照 02b-pm.md 做。

## 三、設計（diff：`docs/iterations/91/03-design.diff`，對 HEAD `git apply --check` 通過）

### 3-1 收集 `twstock/collectors/newlisting.py`（新檔，78 行）

- `KEYS = {"code": "Code", "listed": "ApprovedListingDate", "price": "UnderwritingPrice", "note": "Note"}`；`URL` 常數。
- `parse_newlisting(raw) -> (rows, skipped)`：不是 list、任一列缺 4 鍵 → `SchemaError`；代號、備註用 `profile.text`（去頭尾空白含全形、`-` → None），上市日用 `profile.roc`；空白代號、沒有上市日、同代號同日重複 → 略過計數；承銷價 `clean_number(…, Decimal)`，小數超過 2 位 → `SchemaError`，≤ 0 或空白 → None；備註超過 60 字截斷；**回應 < 500 列或有上市日的列 < 300 → `SchemaError`**（D682）。
- `MERGE_SQL`：`OPENJSON` JOIN `stocks`、`ON stock_id AND listed`；SQL Server 的 MERGE 不能有兩個 UPDATE 的 `WHEN MATCHED`，所以一個 `WHEN MATCHED` 一律更新 `seen_date`、`ipo_price`、`note`，`updated_at` 用 `CASE`（承銷價與備註都相同 → 保留原值，否則 `GETDATE()`）；`OUTPUT $action, IIF(inserted.updated_at <> deleted.updated_at, 1, 0)` 算「承銷價或備註更新」。語法已在資料庫用 `SET PARSEONLY` 方式送出檢查（目標表名換成不存在的名稱，回應是 208 物件不存在＝語法剖析已通過，沒有寫入）；欄位綁定要等 PG 建表後第一次執行確認。
- `collect_newlisting(today=None)`：先 `SELECT OBJECT_ID('new_listing')`，不存在 → 印 `  ℹ️  最近上市公司：尚未建立 new_listing，請執行一次 python3 -m twstock setup-db`、回傳 None、**不發請求**；存在 → 1 次 `request` → 解析 → MERGE → commit → 印 `  🏷️  最近上市公司：797 列（新增 N、承銷價或備註更新 M），不在股票清單 K 列，略過 377 列`。`pyodbc.Error` 轉成 `RuntimeError`（讓 `_guard` 攔下只印 ⚠️）。

### 3-2 資料表 `db.py`

- DDL 照 02b-pm.md 3-1（`note` 改 `NVARCHAR(60)`），放在 `company_profile` 之後、`ALTER TABLE stocks ADD shares` 之前；`setup_database` 的訊息在 `share_distribution（第 43 輪）、` 後加 `new_listing（第 91 輪）、`（`test_iter59:87`、`test_iter51:238` 鎖了訊息頭尾，所以加在中間）。
- `docs/dblayout.md`：總覽表一列（基本資料、91、399）、外鍵樹 `stocks.stock_id` 下加 `└─ new_listing`、`### new_listing` 小節放在 `### company_profile` 之前（`test_iter59` 以 company_profile 到「二、行情」之間數欄位列）、產生日期段加一句。PK 名稱由 SQL Server 產生，PG `setup-db` 後依 `sys.indexes` 補上（QA 核對）。

### 3-3 收集接線 `catchup.py`（+2 行）

- `from .newlisting import collect_newlisting`；`if wrote_prices:` 區塊內、`undated.update({"profile": …})` 之後：`_guard("newlisting", errors, collect_newlisting)`。
- 不列入 `undated_errors`（那串只列 alerts、events、revenue、financials、industry、chains、balance）；`evaluate(day_list, after, now, errors)` 只用 `SPECS` 的鍵去查 `errors`，`newlisting` 不是 SPECS 的鍵，結果不變；`detail.errors` 會記下訊息（同其他 ⚠️ 資料集）。
- 單獨執行：新指令 **`python3 -m twstock newlisting`**（`__main__.py` `cmd_newlisting`，失敗印 ⚠️ 回傳 1；docstring、README 各一行；D687）。

### 3-4 `check` 一行 `health.py`（+37 行）

- `newlisting_rows(cur)`：表不存在 → None；否則 `SELECT s.stock_code, n.listed, n.ipo_price, n.note, n.seen_date FROM new_listing n JOIN stocks s …`（check 與匯出共用；匯出 `export.py` 的 `SELECT` 個數被 `test_iter60`、`test_iter61`、`test_iter63`、`test_iter77` 鎖住，所以 SQL 放在 health.py）。
- `newlisting_state(cur, since)`：再加一句 `company_profile` 上市、`listed >= since` 的公司與本站第一筆日線（已用唯讀 SELECT 實跑，32 列）。
- `newlisting_line`：3-6 的文字；未建表的字句是「…尚未建立資料表，請執行 python3 -m twstock setup-db」（少「一次」，D684）。
- 接法：`run_check` 在 `tidx` 那行之後 `state["newlisting"] = newlisting_state(cur, days[-1] - timedelta(days=366))`；`check_report` 在公司基本資料那行（含「最後寫入成功」）之後 `if state.get("newlisting") is not None: out.append(newlisting_line(…))`。**不加 `check_report` 參數**：`test_iter81` 鎖了 `check_report` 的簽名與呼叫字面（D688）。回傳碼不變。
- 實際資料（建表、寫入後）預期：`最近上市公司（承銷價）：399 列，最近一筆上市 10/30（最近看到 12/18）；近 1 年上市 32 檔，有承銷價 30 檔`（沒有對到、沒有落差就不加 ⚠️）。

### 3-5 匯出 `export.py`（+50 行）

- `from .health import newlisting_rows`；`nl_all = nl_map(newlisting_rows(cur))`（在 `profile_export` 那行之後、`conn.close()` 之前）。
- `ipo_export(market, listed, d_, c, chg, nl, ev_dates, latest_date)`：照 02b-pm.md 3-5，只改一處——上櫃條件改成 **本站第一筆日線就是官方上櫃日**（`d_[0] == listed`，D683），所以拿掉 `days` 參數。
- 掛入：主迴圈 `eps_rebase` 那段之後、`sj = {` 之前：`ip = ipo_export(...)`；`if ip: co_all[code]["ip"] = ip`、計數。`"co"` 那行與 `profile_export`、`co_note`、`pf_listed` 一字不改（`test_iter59` 鎖）；`ev_dates` 用已載入的 `events[code]`，不多 SELECT。
- 📌 一行 `ipo_note(nl_all, n_ip)` 接在 `co_note` 之後。
- 實際資料模擬（唯讀 SELECT＋存下的回應，`raw/sim.out`）：**上市 30 檔、上櫃 36 檔有 `ip`**；7889 47.2、7856 2250.0、7828 628.0（x）、2938 18.0（x，停牌 → d 12/16）、7819 50.5（x）、3718 83.5；5236、8908、6423、6898、6938 沒有。PM 驗收 16「29 檔」→ 實為 30 檔（近一年 32 檔），驗收 18「上櫃 37 檔」→ 實為 36 檔（QA 依此核對）。

### 3-6 網站

- 照 PM 原型：`stock.js` +8／−2，`index.html` `stock.js?v=79a1d97a` → **`2790bb1c`**（副本實算 sha1 前 8 碼相同）。

### 3-7 測試 `tests/test_iter91.py`（新檔，373 行）

- 解析：用實測回應 6 列原文當 fixture（7867、6467 科技事業、5236 櫃轉市、9938 沒有日期、3717 轉投控、5907 有 `ListingDate`）＋合成列湊列數；空白／`-`／`--`／0／0.00／負數 → None、3 位小數、缺鍵、不是 list、列數不足、重複、全形空白。
- 收集：假 cursor 跑 `collect_newlisting`（未建表不請求、印出逐字、MERGE 參數、資料庫錯誤 → RuntimeError 不 commit）；MERGE 字面；`execute_plan` 位置與 `undated_errors`。
- DDL 與 `docs/dblayout.md` 欄位一致；`ipo_export` 15 種情況與 1 年邊界、2/29；匯出接線；📌 兩種；`check` 一行 6 種與在 `check_report` 中的位置、回傳碼；node 跑 `coHTML` 7 種逐字、位置、沒有 `ip` 時不變；版本號；README；禁用詞（含本檔）。
- 反證 28 項全部擋下。

## 四、舊測試改動（逐行）

- PM 第五節 11 行（`stock.js?v=` 版本號 `79a1d97a` → `2790bb1c`）照原型，實際 11 檔 11 行：`test_iter56:261`、`test_iter57:139`、`test_iter60:190`、`test_iter64:173`、`test_iter65:247`、`test_iter67:21`、`test_iter68:22`、`test_iter70:27`、`test_iter71:25`、`test_iter72:29`、`test_iter73:28`。
- **另外 3 行（超出已同意的 11 行，D685 待決）**：

| 檔：行 | 改前 | 改後 | 原因 |
|---|---|---|---|
| `test_iter59.py:306` | `src.count("co_all") == 4` | `== 5` | `co.ip` 要放進 `co`，而 `"co"` 那行、`profile_export` 都被鎖，只能在 `sj` 之前寫 `co_all[code]["ip"] = ip`，多 1 次 `co_all` |
| `test_iter74.py:35` | `OLD_C = "e8e29545"` | `"24494a02"` | 鎖 catchup.py 整檔雜湊（第 86、87 輪改 catchup.py 時也同樣更新過這行） |
| `test_iter76.py:34` | `"5832616e", "f0cbcaa5"` | `"7e172e55", "cdf4a94c"` | 同一行鎖 catchup.py、health.py 雜湊（`3b0cc55b` 不變） |

- 合計 14 檔 14 行（+14／−14），全部是版本號、雜湊、個數，沒有改檢查邏輯。

## 五、副本驗證

- 副本 `sa91b/proj`（rsync 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`，不連資料庫）：套用後 **89 檔 0 FAIL**（`DB_SERVER=127.0.0.1,9`）。
- 程式 +205 行（newlisting 78、export 50、health 37、db 16、__main__ 13、stock.js 8、catchup 2、index.html 1）；測試 +373＋舊 14 行；在每輪上限內。
- 畫面（8001，從 `sa91b/site3` 靜態伺服，7 個個股檔手工加入模擬的 `co.ip`）：桌機深色 `#/stock/2072/fund` 一行顯示「承銷價 186.00 元（12/17 收盤 79.80，相對承銷價 -57.10%；期間有除權息或減資，收盤未調整）」、說明句接在原句後；手機 375 淺色 `#/stock/7819/fund` 首日參考價右欄 4 行、說明句 6 行、`scrollWidth` 375；`#/stock/2330/fund` 沒有新列、沒有新說明；主控台 0 錯誤；載入 `stock.js?v=2790bb1c`。用完已清 localStorage、視窗重設 desktop＋light、關分頁、用記下的 PID 停止 8001。8000、8002、8003 沒有使用。

## 六、PG 上線步驟

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑（只看、不停任何程式）。
2. `git apply --check docs/iterations/91/03-design.diff` → `git apply`；全部測試 0 FAIL。
3. 匯出到 scratchpad 當基準（不動 `site/data`，同第 90 輪 04-dev ③a）：`python3 -u -c "import pathlib, twstock.export as e; e.SITE_DATA_DIR = pathlib.Path('<S>/pre91'); print(round(e.export_all(), 1), '秒')"`。此時表還不存在 → 📌 應印「尚未建立 new_listing…上櫃首日參考價 36 檔」左右。
4. `python3 -u -m twstock backup`。
5. `python3 -u -m twstock setup-db`（建 `new_listing`；可重跑）；唯讀查 `sys.indexes` 補 dblayout 的 PK 名稱（QA 核對）。
6. `python3 -u -m twstock newlisting`（**1 次請求**）；預期印 `🏷️  最近上市公司：797 列（新增 399、承銷價或備註更新 0），不在股票清單 21 列，略過 377 列`（官方有更新時數字會變）。
7. 核對 SQL（唯讀）：
   - `SELECT COUNT(*), MIN(listed), MAX(listed), SUM(CASE WHEN ipo_price IS NULL THEN 1 ELSE 0 END), MAX(seen_date) FROM new_listing` → 約 399、2011-01-03、2026-10-30、約 50。
   - 對到 stocks：`SELECT COUNT(*) FROM new_listing n JOIN stocks s ON s.stock_id = n.stock_id`（= 全部列數）。
   - 近一年：`SELECT s.stock_code, n.listed, n.ipo_price, n.note FROM new_listing n JOIN stocks s ON s.stock_id = n.stock_id WHERE n.listed > DATEADD(year, -1, '2026-12-17') ORDER BY n.listed` → 32 列，承銷價 NULL 只有 5236、8908。
   - 和公司基本資料不同日：`SELECT s.stock_code FROM new_listing n JOIN stocks s ON s.stock_id = n.stock_id JOIN company_profile p ON p.code = s.stock_code WHERE p.market = 'TWSE' AND p.listed <> n.listed AND n.listed > DATEADD(year, -1, GETDATE())` → 0 列。
   - 再跑一次 `newlisting`（第 2 次請求，**若交辦只給 1 次就省略**，驗收 8 改由 QA 看 `updated_at` 等於 `created_at`）。
8. 同步驟 3 的指令再匯出到 `<S>/post91`，和步驟 3 比對：除了 `stocks/*.json` 的 `co.ip`（上市約 30 檔多出 `ip`）與匯出時間外 0 差異；`latest.json`、`screen.json`、`etfp/`、`etfs/` 相同。
9. 正式 `python3 -u -m twstock export`；📌 應印 `承銷價：上市 30 檔、上櫃首日參考價 36 檔（最近上市公司 399 列）`；`check` 有新的一行。
10. 全部測試 0 FAIL；8001 看 2072、6467、7889、7819、2330（桌機 1280／800、手機 375、淺深色、主控台 0 錯誤），用完清場。

## 七、待決事項（D682 起；使用者授權照傾向，D685 除外）

| 編號 | 題目 | A | B | 傾向 |
|---|---|---|---|---|
| **D682** | 解析的列數下限 | 回應 ≥ 500 列、且有上市日期的列 ≥ 300 | PM 原文「有效列 ≥ 500」 | **A 傾向**：有上市日期的只有 420 列，B 會每次都 `SchemaError` |
| **D683** | 上櫃首日參考價的條件 | 本站第一筆日線就是官方上櫃日 | 同 `pf_listed`（上櫃日之後第一個交易日） | **A 傾向**：6898、6938 上櫃日 10/23（週五）全市場沒有日線、也不在休市表，無法確定是休市還是缺資料；B 會顯示 60.00、68.00，若是缺資料就不是首日參考價。A 和 PM 2-4 的預期一致 |
| **D684** | check 未建表字句 | 「請執行 python3 -m twstock setup-db」（少「一次」） | 照 PM 原文，另改 `test_iter86:49` 的個數 6 → 7 | **A 傾向**：少改 1 行舊測試，意思相同 |
| **D685** | 超出已同意 11 行的舊測試 3 行（第四節） | 同意（只改個數、雜湊） | 不同意：改 `profile_export` 簽名或不改 catchup.py（都要改更多舊測試或放棄收集接線） | **A 傾向**；**需主流程／使用者同意後 PG 才能套用** |
| **D686** | 備註超過 60 字 | 截斷到 60 字 | 整份 `SchemaError` | **A 傾向**：目前最長 29 字；備註只用來判斷「轉」 |
| **D687** | 單獨收集承銷價的方式 | 新指令 `python3 -m twstock newlisting` | 不加，只能等有寫入日線的收集 | **A 傾向**：PG 上線只跑這一步（1 次請求）；之後官方補資料也能手動更新 |
| **D688** | check 一行的接法 | `run_check` 放進 `state`，`check_report` 讀 `state["newlisting"]` | `check_report` 加參數 | **A 傾向**：`test_iter81` 鎖簽名與呼叫字面，B 要再改舊測試 |

## 八、小問題（Q91-19 起）

- **Q91-19**：2026-10-23（週五）全市場沒有日線與指數、也不在 `market_holidays`；是臨時休市沒登記還是整天缺資料，本輪沒查（影響 6898、6938 的首日參考價與 `pf_listed`）。
- **Q91-20**：`newlisting` 377 列沒有任何日期（較早年代），其中 163 列有承銷價；本站用不到（只顯示一年內）。
- **Q91-21**：MERGE 欄位綁定只能在 PG 建表後第一次執行確認；失敗時只印 ⚠️，不影響收集。

## 九、交接

- 產出：本檔（後段）、`docs/iterations/91/03-design.diff`（25 檔，+622／−19，對 HEAD `git apply --check` 通過）。
- 請求 2 次（newlisting 200、robots 404）；資料庫 0 寫入（唯讀 SELECT 3 支，另 1 次 `PARSEONLY` 語法檢查，目標表不存在、沒有寫入）；port 8001 已停。
- 下一步：主流程決定 D685 → PG 照第六節 → QA。

## 決定（2026-12-18，F87-7，照使用者授權依傾向）
- D682～D688＝A。D685（多改 3 行舊測試：`test_iter59:306` 個數、`test_iter74:35`、`test_iter76:34` 整檔雜湊）屬同性質的機械鎖，依使用者「照傾向自動做完」授權同意；舊測試合計 14 檔 14 行。
