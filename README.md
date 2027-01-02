# 台股資金流 tw-stock

收集上市、上櫃個股的行情、本益比、三大法人、月營收、處置／注意股、除權息／減資／面額變更事件，上市、上櫃三大法人買賣金額，加權與櫃買指數、產業鏈族群、台指期日 K 與期貨三大法人未平倉，寫入 SQL Server，再匯出成靜態 JSON 給網站使用。
網站是純前端（`site/`），不需要後端伺服器，日後可直接部署到 Cloudflare Pages 等靜態主機。

```
資料來源 API ──► twstock collect ──► SQL Server ──► twstock export ──► site/data/*.json ──► 瀏覽器
```

## 專案結構

| 路徑 | 說明 |
|---|---|
| `twstock/fetch.py` | HTTP 請求：每個主機各自節流、被封鎖時退避重試 |
| `twstock/collectors/` | `daily` 行情／本益比／法人／加權與櫃買指數、上市、上櫃三大法人買賣金額、ETF 行情、融資融券、借券賣出、官方漲跌家數、`holdings` 主動型 ETF 持股（統一、群益、復華投信）、`alerts` 處置／注意股、`events` 除權息／減資／面額變更事件（還原價格用）、`revenue` 月營收、`financials` 季報（綜合損益表彙總）、`balance` 資產負債表、`openfin` 每晚的季報新來源、`news` 重大訊息、`notices` 除權除息預告、`tdcc` 集保股權分散、`profile` 公司基本資料、`newlisting` 承銷價、`industry` 產業別與發行股數、`chains` 產業鏈族群、`futures` 期貨日 K 與法人未平倉、`history` 補抓歷史、`catchup` 缺什麼補什麼 |
| `twstock/tradingcal.py` | 交易日曆（官方休市表、手寫表、臨時休市） |
| `twstock/health.py` | 資料完整性判斷、`check`、執行紀錄、通知 |
| `twstock/export.py` | 匯出 `site/data/latest.json`、`screen.json`（條件選股與排行擴充用）、`stocks/{代號}.json`、`etfs/{代號}.json`、`etfp/{代號}.json`（第 15 輪 ETF 個股頁）、`ix.json`／`ixr.json`（大盤指數與報酬指數）、`sx.json`（類股指數） |
| `twstock/backup.py` | 備份資料庫 |
| `twstock/analysis/` | `flow` 資金流象限、`forecast` 依期貨法人未平倉的大盤漲跌預測、`chanlun` 纏論 |
| `site/` | 網站：今日（含加權與櫃買指數、台指期日 K、期貨法人未平倉、籌碼因子觀察、信用交易、市場寬度）、泡泡圖、排行（含條件選股、融資融券排行、借券排行、近期新訊號）、ETF（含主動型 ETF 持股頁、主動 ETF 彙總）、自選、個股頁（含主動 ETF 持有、融資融券與借券賣出圖、借券指標卡、季報卡）。今日頁指數卡下方分「總覽／法人資金／信用估值／期貨」四頁，個股頁頁首下方分「走勢／籌碼／基本面」三頁，瀏覽器會記住上次選的分頁；個股「基本面」的月營收可切換「今年 vs 去年」（逐月對照去年同月與同期累計）和「近 36 個月」。第 13 輪：表格第一欄（名稱）固定，排行、選股、ETF 表的排序欄放在名稱後的第 2 欄，手機不用橫向捲動；較長的口徑說明預設收合，點「說明」展開（防誤讀的句子保持可見）；個股頁頁首列出當天開、高、低、昨收、量，「走勢」分頁只留 52 週高低、市值、週轉率四張卡；首頁「錢流去哪」預設各顯示 5 個產業，可按「顯示全部」。第 14 輪：營收年增排行只列欄名月份與更新的月份（表下列出未列入的檔數），去年同月營收不到 1,000 萬元的標「基期低」；單季 EPS 年增在去年同季 EPS 大於 0、小於 0.1 元時改顯示「基期低（去年同季 X 元）」；期貨卡加期現貨價差、下次結算日、換月標示與價差迷你圖；殖利率一年位置加方向說明；季報進度附申報截止日。第 15 輪：個股季報卡的累計 EPS 年增套用和單季相同的基期規則（去年同期 > 0 且 < 0.1 元顯示「基期低（去年同期 X 元）」，去年同期 ≤ 0 且本期 > 0 顯示「轉盈」）；ETF 可從搜尋、ETF 列表、`#/stock/{ETF 代號}` 進入 ETF 個股頁（原始價 K 線、量、融資融券與借券；見下方 ETF 一段）；期貨卡價差迷你圖的 0 軸加深；季報截止日加星期與週末順延。第 16 輪：今日頁「總覽」最下方加處置／注意股清單（即將處置、處置中、今日注意三組；`latest.json` 的 `alerts`：`d` = [代號, 起日, 迄日, 措施, 原因]、`n` = [代號, 原因]，原因只取第一句、最多 60 字，完整原因在個股頁），注意組預設 10 檔可按「注意顯示全部」；同一檔多段處置重疊時，`dsp` 與清單合併為 [最早起日, 最晚迄日]。第 17 輪：清單加「接近處置（推算）」組（`latest.json` 的 `alerts.w` = [代號, 1 已達條件／0 差一次, 條件文字]），依注意原因的「第 N 款」推算：第一款（6 日累積漲跌幅）連 3 個交易日，或第 1～8 款連 5 日、10 個交易日內 6 次、30 個交易日內 12 次為「已達條件」，再 1 次即達為「差一次」；處置中、即將處置的股票也列（第 267 輪）；原因解析不到款別的那筆不計入。注意紀錄起點（上市 2026-10-12、上櫃 10-28）之前不足的天數不補，只會少算。只是推算，是否處置以官方公告為準；`export.COUNT_DOWN` = False 時第一款的跌幅不計入「第一款連續」。選股不提供此條件。第 34 輪：新增「工具」頁（`#/tools`，頂欄與手機底欄都有，`site/tools.js`），分「交易成本」（`#/tools/dt`，手續費、證交稅、淨損益、逐檔驗算的實際可成交損益兩平價、漲跌停試算）、「複利」（`#/tools/cp`，單筆／定期定額、股利再投入）、「股票質借」（`#/tools/pl`，可借上限、利息、擔保維持率、追繳價）三頁；個股頁首「試算」連結帶入代號與最新收盤（`?c={代號}`，只讀同站 JSON）。全部在瀏覽器計算，不預填報酬率與利率；只記住手續費折扣與最低手續費（`tw.fee`），質借頁不存任何輸入；僅供參考，以券商與主管機關公告為準 |
| `tests/` | 純邏輯測試（不連網、不連資料庫）：`python3 tests/test_iter01.py`、`python3 tests/test_iter02.py`、`python3 tests/test_iter03.py`、`python3 tests/test_iter04.py`、`python3 tests/test_iter05.py`、`python3 tests/test_iter06.py`、`python3 tests/test_iter07.py`、`python3 tests/test_iter08.py`、`python3 tests/test_iter09.py`、`python3 tests/test_iter10.py`、`python3 tests/test_iter34.py`（第 34 輪試算工具） |
| `docs/iterations/` | 持續優化流程：每一輪分析師、PM、SA、PG、QA 的文件 |
| `data/concepts.csv` | 自訂概念股（只需放產業鏈沒有的題材，如 CoWoS、矽光子） |
| `scripts/mac/`、`scripts/windows/` | 安裝、預覽、手動收集、排程 |

## 安裝

需要 Python 3.10 以上、Docker、Microsoft ODBC Driver 18 for SQL Server。

1. 複製 `.env.example` 為 `.env`，填入 `DB_PASSWORD`（至少 8 碼，含大小寫英文、數字、符號）。符號請用 `!`、`@`、`%`、`-`、`_`，不要用 `$`、`;`、`#`、`{`、`}`、引號與空白，否則資料庫會連不上。資料庫第一次啟動後才改 `.env` 的密碼，不會換掉資料庫裡的密碼。
2. 啟動資料庫（已有自建的 SQL Server 容器就略過）：
   ```bash
   docker compose up -d
   ```
   Windows 或 Intel Mac 請先在 `.env` 加上 `MSSQL_IMAGE=mcr.microsoft.com/mssql/server:2022-latest`。
   第一次啟動要等約 1 分鐘。下一步若寫連不上資料庫，等一下再執行一次。
3. 執行安裝腳本，建立 `.venv`、安裝套件並建立資料表：
   - Mac：`bash scripts/mac/setup.sh`
   - Windows：雙擊 `scripts\windows\setup.bat`

更新程式後都執行一次 `setup-db` 最省事，不用逐輪核對。若有新增資料表或欄位（例如第 1 輪的 `market_index`、`stock_alerts`，第 2 輪的 `price_events`、`insti_amount`，第 3 輪的 `collect_runs`、`market_holidays`，第 4 輪的 `etfs`、`etf_daily`、`margin_trades`、`etf_margin`、`margin_market`，第 5 輪的 `etf_holdings`、`etf_holding_summary`、`market_breadth`，第 6 輪的 `etf_holding_gaps`，第 10 輪的 `quarterly_financials`，第 11 輪的 `sbl_trades`、`etf_sbl` 與 `stocks.shares` 欄，第 19 輪的 `price_events.div_ref` 欄，第 24 輪的 `etf_events` 與 `price_events.div_total`、`div_cash`、`stock_div` 欄，第 29 輪的 `foreign_holdings`，第 40 輪的 `dividend_notices`，第 43 輪的 `share_distribution`，以及之後的 `twse_index`、`quarterly_balance`、`material_news`、當沖、公司基本資料、承銷價等表與 `monthly_revenue.ytd_revenue`、`ytd_prev` 欄），請再執行一次 `python -m twstock setup-db`（可重複執行，不影響既有資料），否則 `collect`、`check`、`export` 會失敗（第 43 輪的 `share_distribution` 例外：還沒建立時收集不抓集保股權分散、匯出不輸出 `sh`，`check` 提示執行 `setup-db`）。第 9 輪：`insti_amount` 加 `market` 欄（既有列為 `TWSE`），唯一鍵改成 `(trade_date, market, unit)`；`setup-db` 可重複執行，改表前請先 `backup`，改表後不可再執行舊版程式。

## 日常使用

**每天**（Mac；第 183 輪）：

1. 收集，晚上 10 點後在專案資料夾執行；也可以雙擊 `scripts/mac/collect.command`。有建立 `.venv` 的電腦，把 `python3` 換成 `.venv/bin/python`。每個交易日都要跑；當晚沒空時，最晚下一個交易日中午前要跑，否則那天的期貨補不回來。

   ```bash
   python3 -m twstock collect --catch-up
   ```

2. 看最後兩行：第一行寫這次收到了沒、要不要再跑；第二行寫網站檔案更新到哪一天、可不可以部署。
3. 部署：雙擊 `scripts/mac/deploy.command`，會列出本機與線上的資料日，按 `y` 才上傳；程式有更新時，上傳前寫「網頁程式和本機不同」是正常的（手動指令見下方「部署到 Cloudflare Pages」）。

**每週一次**備份：`python3 -m twstock backup`。備份和資料庫在同一顆硬碟，請每月另外複製一份到外接硬碟或雲端。

**有問題時**執行 `python3 -m twstock check`：列出缺什麼與下一步的指令，最後兩行是網站檔案的資料日與最後備份。

**換電腦時**：舊電腦清掉之前，先把 `_backups/` 最新的一份備份帶走，並在自選頁按「備份／匯入」複製文字另存（自選與持股只存在瀏覽器裡，不在資料庫備份中），到新電腦再貼回匯入。安裝後先照「備份與還原」還原最近的備份，再執行收集；沒有備份時，照「沒有備份時補歷史」依序補抓。

### 沒有備份時補歷史

新安裝或沒有備份時，依序執行（以補一年為例，`2026-01-02` 換成要補的第一天；都可以中斷後重跑，只補缺的）：

| 順序 | 指令（前面都是 `python3 -m twstock`） | 約需 |
|---|---|---|
| 1 | `collect --catch-up`（先建立股票與 ETF 清單，並收最近 10 個交易日；這時還不滿 20 個交易日，最後會寫「匯出失敗」，屬於正常，做完後面幾步再匯出） | 20 分鐘 |
| 2 | `history --start 2026-01-02 --no-revenue` | 2 小時 |
| 3 | `events --start 2026-01-02`（**不可略過**，日期要和上一步相同，否則價格不會還原、報酬會算錯，也不會有提示） | 1 分鐘 |
| 4 | `history --start 2026-01-02 --only index tpex_index amount` | 45 分鐘 |
| 5 | `history --start 2026-01-02 --only sbl qfii dt` | 1.5 小時 |
| 6 | `futures --start 2026-01-02` | 2 分鐘；原網站拒絕程式時只收得到最新一天，可改用備份還原 |
| 7 | `history --start 2026-01-02 --only holdings` | 1～2 小時 |
| 8 | `export` | 1 分鐘 |

- 時間是用程式裡每項的秒數估算的，沒有在全新的資料庫實際跑過。
- 過去的季報、資產負債表與月營收，本站只有從公開資訊觀測站的舊網站 `mopsov` 補抓的做法，而它的 `robots.txt` 不允許程式存取，所以沒有列在上面；不補時由每晚的收集逐期累積（每晚的月營收在開放資料缺公司或月份不同時，仍會用到 `mopsov`）。
- 重大訊息要補時用 `history --only news`，依日期查公開資訊觀測站。
- 個股頁的歷年股利從 2021 年起列，但上面第 3 步只補同一段；要補齊時，再用 `events` 從 2021-01-01 起每半年一段往前補。
- 補不回來的：漏收日子的台指期與期貨法人、30 個交易日以前的官方漲跌家數、處置／注意股的舊紀錄、過去各週的集保股權分散、已過期的除權息預告。

以下是全部指令。貼到終端機時，行尾 `#` 後面的說明不要一起貼（Mac 的終端機會把它當成參數）。

指令在 Mac 用 `.venv/bin/python`，在 Windows 用 `.venv\Scripts\python`；Mac 沒有建立 `.venv` 時用 `python3`（程式印出的提示指令都寫 `python3 -m twstock`）：

```bash
python -m twstock collect --catch-up             # 補齊最近 10 個交易日缺的資料（可重複執行；齊全時 0 個請求、不匯出；季報窗口內每天抓一次季報）。排程用這個
python -m twstock collect --catch-up --days 20   # 回溯 20 個交易日（上限 30，更早用 history）
python -m twstock collect                        # 今天全部重抓覆寫（含指數、台指期、處置／注意股、除權息事件、三大法人金額（上市、上櫃））並匯出網站 JSON
python -m twstock collect --date 2026-10-28      # 指定日期全部重抓覆寫；也用來復原被誤判的臨時休市
python -m twstock check                          # 檢查近 20 個交易日各資料集的完整性（唯讀、不連外）；開頭列最後一次收集與排程狀態；有異常時印建議指令並回傳 1（--days 至少 1）。第 24 輪起另列除權息事件最後成功的時間與筆數（股票、ETF）、最後一次收集的警告（只顯示，不算異常）。第 40 輪起另列除權除息預告最後成功的日期與筆數（上市、上櫃各自；3 個交易日以上沒有更新加 ⚠️，只顯示，不算異常）。第 43 輪起另列集保股權分散最新一週與該週股票、ETF 檔數（漏收 2 週以上加 ⚠️，只顯示，不算異常；資料表還沒建立時提示執行 setup-db）。第 58 輪起另列最近一個應有資料的交易日 00:00 以來失敗的收集（處置／注意股、除權息事件、月營收、季報、資產負債表、產業別、產業鏈；每項一行 ⚠️，含時間、訊息與之後是否已成功；只顯示，不算異常，回傳碼不變），結果行加註失敗項數
python -m twstock history --start 2026-01-02     # 補抓歷史（行情、本益比、法人、ETF、融資融券），只補缺的，可中斷重跑
python -m twstock history --start 2025-10-30 --only etf margin   # 只補 ETF 行情與融資融券（同一天 ETF 先於融資融券；一年約 976 個請求、40 分鐘）
python -m twstock history --start 2025-10-30 --only holdings   # 只補主動型 ETF 持股（統一、群益、復華投信 12 檔；上市日之前自動略過；12 檔都有整年資料時一年約 2,900 個請求、1～2 小時：群益偶爾逾時重試，第 7 輪實測群益 596 次花 52 分鐘）
python -m twstock history --start 2026-01-02 --only insti   # 只補法人
python -m twstock history --start 2025-10-30 --only pe      # 只補本益比／淨值比／殖利率（--only prices 不再順帶寫入）
python -m twstock history --start 2026-02-23 --only index   # 只補加權指數歷史（一天一個請求）
python -m twstock history --start 2025-10-30 --only tpex_index  # 只補櫃買指數（一個月一個請求）
python -m twstock history --start 2026-07-31 --only amount  # 只補三大法人買賣金額（上市、上櫃；已有的市場自動略過；每市場一天一個請求）
python -m twstock history --start 2024-01-01 --only financials   # 只補季報（季底日在範圍內、窗口已開始的季別；每季上市、上櫃各 1 個請求；已有的季別自動略過，--force 重抓；第 52 輪起同時補資產負債表，約 44 次、3 分半）
python -m twstock history --start 2025-10-30 --only sbl   # 只補借券賣出（上市、上櫃各 1 個請求／天；晚上 8 點半後才有當天資料；一年約 490 次、30 分鐘）；不指定 --only 時不補借券
python -m twstock history --start 2025-10-30 --only qfii  # 只補外資及陸資持股（上市、上櫃各 1 個請求／天；一年約 510 次、30 分鐘）；不指定 --only 時不補
python -m twstock events --start 2025-10-30      # 補抓除權息／減資／面額變更事件（約 1 分鐘，可重跑；每半年一段 × 4 個端點，這個區間 12 次請求。第 19 輪 setup-db 後執行一次，補齊減除股利參考價）。第 24 輪起一併寫入股利金額與 ETF 除息（`etf_events`），和收集共用鎖：收集進行中時不執行。第 90 輪起歷年股利也用舊年度：2021 起每半年下一個指令回補（例如 `--start 2021-01-01 --end 2021-07-02`，4 次請求）
python -m twstock revenue --year 2026 --month 9 --force     # 重抓某月營收（官方舊檔可能還是更正前的數字；之後從下一個月起逐月執行到最新月份，每次都要加 --force，才會寫回更正）
python -m twstock futures --start 2020-01-01     # 補抓台指期日 K 與期貨三大法人未平倉（--commodity MTX 可抓小台；法人未平倉只有近 3 年，更早的日期若停下，請改用 3 年內的 --start 再執行一次；2026/12/30 起官方 OpenAPI 只給最新一天，更早的向原網站問一次，多半被拒絕，抓不到）
python -m twstock chains                         # 立即更新產業鏈族群（collect 每 30 天會自動更新）
python -m twstock newlisting                     # 只更新最近上市公司的承銷價（證交所 1 個請求；有寫入日線的 collect 會自動一併更新）
python -m twstock export                         # 只重新匯出網站 JSON（含選股用的 screen.json）；history、export 連不上資料庫時印一行說明並回傳 2
python -m twstock serve                          # 本機預覽 http://localhost:8000（--port 換埠號、--no-browser 不開瀏覽器；第 23 輪起回應都帶 Cache-Control: no-cache；改了 serve 要重新啟動才生效）
python -m twstock chanlun 2330                   # 產生 output/chanlun_2330.svg（資料庫不足 60 根時改向 Yahoo Finance 取得）
python -m twstock backup                         # 備份資料庫到專案上一層的 _backups/（COPY_ONLY＋RESTORE VERIFYONLY；只新增不覆寫；--out 指定資料夾）
python -m twstock setup-db                       # 建立／補建資料表
python3 tests/test_iter01.py                     # 執行測試
python3 tests/test_iter02.py                     # 第 2 輪測試
python3 tests/test_iter03.py                     # 第 3 輪測試
python3 tests/test_iter04.py                     # 第 4 輪測試
python3 tests/test_iter05.py                     # 第 5 輪測試
python3 tests/test_iter06.py                     # 第 6 輪測試
python3 tests/test_iter07.py                     # 第 7 輪測試
python3 tests/test_iter08.py                     # 第 8 輪測試
python3 tests/test_iter09.py                     # 第 9 輪測試
python3 tests/test_iter10.py                     # 第 10 輪測試
python3 tests/test_iter34.py                     # 第 34 輪測試（試算工具）
python3 tests/test_iter38.py                     # 第 38 輪測試（工具頁文字、零股提示、複利成長圖）
python3 tests/test_iter39.py                     # 第 39 輪測試（除權息試算）
python3 tests/test_iter40.py                     # 第 40 輪測試（除權除息預告）
python3 tests/test_iter41.py                     # 第 41 輪測試（平均成本）
python3 tests/test_iter42.py                     # 第 42 輪測試（持股、今日頁我的自選、族群標籤、ETF 配息卡）
python3 tests/test_iter43.py                     # 第 43 輪測試（集保股權分散）
python3 tests/test_iter44.py                     # 第 44 輪測試（小項整理）
python3 tests/test_iter45.py                     # 第 45 輪測試（名詞說明）
python3 tests/test_iter46.py                     # 第 46 輪測試（ETF 近期表現，含息）
python3 tests/test_iter47.py                     # 第 47 輪測試（即將除權息提醒、自選 ETF 表現、指數卡、法人卡、夜盤、名詞）
python3 tests/test_iter48.py                     # 第 48 輪測試（多檔報酬率比較：ix.json、還原口徑、起點、統計、網址、入口）
python3 tests/test_iter49.py                     # 第 49 輪測試（除權息試算起日年份、泡泡圖 0 億列收合、窄螢幕頁頭、即將除息條件）
python3 tests/test_iter50.py                     # 第 50 輪測試（收在漲停／跌停標記、選股條件、主動 ETF 折溢價）
python3 tests/test_iter51.py                     # 第 51 輪測試（證交所類股指數、加權報酬指數、比較頁含息點線、近期表現含息同期）
python3 tests/test_iter52.py                     # 第 52 輪測試（資產負債表彙總、ROE、負債比、每股淨值、選股條件）
python3 tests/test_iter53.py                     # 第 53 輪測試（重大訊息收集、check、匯出 mn、個股卡與今日清單）
python3 tests/test_iter54.py                     # 第 54 輪測試（重大訊息依日期補抓、catch-up、history --only news、check、畫面文字）
python3 tests/test_iter55.py                     # 第 55 輪測試（當沖收集、T+2 重抓、check、匯出、籌碼分頁、排行與選股）
python3 tests/test_iter56.py                     # 第 56 輪測試（近 7 天重大訊息匯出、自選卡、今日小卡、選股條件、停止交易不輸出當沖）
python3 tests/test_iter57.py                     # 第 57 輪測試（名詞說明補 6 條）
python3 tests/test_iter58.py                     # 第 58 輪測試（資產負債表自動補、休市表新鮮度、check 顯示失敗的收集）
python3 tests/test_iter59.py                     # 第 59 輪測試（公司基本資料、新上市判斷、公司資料卡）
python3 tests/test_iter60.py                     # 第 60 輪測試（選股上市（櫃）未滿 N 年、上市櫃日期欄、自選卡重大訊息不斷行）
python3 tests/test_iter61.py                     # 第 61 輪測試（當沖比率 ra、籌碼分頁當沖圖跟圖表區間）
python3 tests/test_iter62.py                     # 第 62 輪測試（check 季報行資產負債表、網站匯出與資料缺口失敗行、公司基本資料一行）
python3 tests/test_iter63.py                     # 第 63 輪測試（ROE、負債比、每股淨值近 8 季走勢 bt）
python3 tests/test_iter64.py                     # 第 64 輪測試（自選表現、基本面加重大訊息與上市櫃日期，選股資料日行重大訊息日）
python3 tests/test_iter65.py                     # 第 65 輪測試（比較頁當沖占成交量日線、ROE／負債比季線）
python3 tests/test_iter66.py                     # 第 66 輪測試（既有用詞改字、個股頁暫停先賣後買標籤）
python3 tests/test_iter67.py                     # 第 67 輪測試（今日頁停板數連到選股、ETF 表現加報酬指數對照）
python3 tests/test_iter68.py                     # 第 68 輪測試（各頁卡片名詞說明連結）
python3 tests/test_iter69.py                     # 第 69 輪測試（check 匯出失敗訊息、公司基本資料寫入結果）
python3 tests/test_iter70.py                     # 第 70 輪測試（名詞小辭典補 4 條、更多位置的名詞說明連結）
python3 tests/test_iter71.py                     # 第 71 輪測試（比較頁點線說明、估值說明、季報卡 ROE 說明的名詞說明連結）
python3 tests/test_iter72.py                     # 第 72 輪測試（個股頁頭與基本面小卡的名詞說明連結、名詞連結對照表合併）
python3 tests/test_iter73.py                     # 第 73 輪測試（名詞小辭典補停資停券與股本變動、選股排除條件連到名詞說明）
python3 tests/test_iter74.py                     # 第 74 輪測試（收集紀錄失敗訊息改用和匯出失敗相同的處理）
python3 tests/test_iter75.py                     # 第 75 輪測試（ROE、負債比、每股淨值走勢延長到近 12 季，bt 自帶季別 q）
python3 tests/test_iter76.py                     # 第 76 輪測試（收集紀錄的抓取失敗訊息與休市表警告也改用和匯出失敗相同的處理）
python3 tests/test_iter77.py                     # 第 77 輪測試（金融、保險等業別的 ROE：個股頁、走勢、比較頁、選股）
python3 tests/test_iter78.py                     # 第 78 輪測試（ROE、負債比、每股淨值走勢柱：放不下時左右滑動看 12 季、三位數取整數）
python3 tests/test_iter79.py                     # 第 79 輪測試（單季 EPS 柱數字、非一般業用字、重大訊息直達、兩處名詞連結）
python3 tests/test_iter80.py                     # 第 80 輪測試（今日頁類股指數走勢、sx.json）
python3 tests/test_iter81.py                     # 第 81 輪測試（check 顯示證交所指數漏收）
python3 tests/test_iter83.py                     # 第 83 輪測試（單季 EPS 換成最新股數、殖利率含配股、近一年現金股利合計）
python3 tests/test_iter84.py                     # 第 84 輪測試（月營收官方年增標示、沒有去年同期、幾處文字、主動 ETF 權重欄換行）
python3 tests/test_iter85.py                     # 第 85 輪測試（自選與持股列出沒有最新行情的代號、持股合計移到表格上方、說明收合）
python3 tests/test_iter86.py                     # 第 86 輪測試（提示指令寫 python3、類股指數表鍵盤操作、月營收說明、日均差 0.0、未滿一年 ETF 配息率標示）
python3 tests/test_iter87.py                     # 第 87 輪測試（金控保險月營收補收、月營收月增、小金額寫萬、類股表顯示全部的鍵盤焦點）
python3 tests/test_iter88.py                     # 第 88 輪測試（選股收盤區間、外資持股與千張比率、頁頭下一交易日漲跌停價、新上市說明、河流圖句子、停止買賣小卡）
python3 tests/test_iter90.py                     # 第 90 輪測試（歷年股利、歷年配息、ETF 配息只列日線起點之後）
python3 tests/test_iter91.py                     # 第 91 輪測試（新上市承銷價、上櫃首日參考價、new_listing、check 一行）
python3 tests/test_iter92.py                     # 第 92 輪測試（選股連續有現金股利、上櫃首日參考價遇休市）
python3 tests/test_iter93.py                     # 第 93 輪測試（新上市（櫃）月營收補收）
python3 tests/test_iter94.py                     # 第 94 輪測試（主動 ETF 個股頁淨值卡、名詞 2 條、月營收億的小數位）
python3 tests/test_iter95.py                     # 第 95 輪測試（月營收億的負數、0 與極小值，選股連續有現金股利名詞連結）
python3 tests/test_iter96.py                     # 第 96 輪測試（事件欄名不符提示、上櫃除權息日漲跌是文字）
python3 tests/test_iter97.py                     # 第 97 輪測試（股利卡殖利率口徑、歷年股利 4 位小數、月營收年增基期的說明）
python3 tests/test_iter98.py                     # 第 98 輪測試（殖利率與營收年增的名詞說明、股利卡官方殖利率口徑）
python3 tests/test_iter99.py                     # 第 99 輪測試（搜尋找得到沒有最新行情的股票、找不到時不給連結）
python3 tests/test_iter101.py                    # 第 101 輪測試（自選頁沒有最新行情卡的名稱、個股頁自選按鈕、匯出清掉 etfp/ 舊檔）
python3 tests/test_iter103.py                    # 第 103 輪測試（復華投信主動 ETF 持股：解析、海外休市缺口、設定、畫面文字）
python3 tests/test_iter104.py                    # 第 104 輪測試（搜尋寫法統一、名稱按 Enter 進入、搜尋族群與名詞）
python3 tests/test_iter105.py                    # 第 105 輪測試（連買訊號已中斷、個股頁卡片跳轉列、重大訊息提示與發言日說明）
python3 tests/test_iter106.py                    # 第 106 輪測試（主動 ETF 持股異動、彙總的短名與日期歸組、低權重持股收合）
python3 tests/test_iter107.py                    # 第 107 輪測試（比較頁的入口、配息率與最近除息、輸入框寫法統一）
python3 tests/test_iter108.py                    # 第 108 輪測試（手機自選表的法人欄與右緣淡出、選股條件的篩選框）
python3 tests/test_iter109.py                    # 第 109 輪測試（換頁先後、載入中與失敗訊息、圖表程式庫不擋啟動）
python3 tests/test_iter110.py                    # 第 110 輪測試（今日總覽「即將除權息」卡）
python3 tests/test_iter111.py                    # 第 111 輪測試（桌機泡泡圖「圖｜清單」、指定族群捲到成分股、類股指數最高最低各 5 個）
python3 tests/test_iter112.py                    # 第 112 輪測試（季報卡 EPS 柱圖切換毛利率、營益率、稅後淨利率）
python3 tests/test_iter113.py                    # 第 113 輪測試（表格列鍵盤操作與開新分頁、切換鈕選取狀態、比較頁與選股的焦點、泡泡與清單同一族群）
python3 tests/test_iter114.py                    # 第 114 輪測試（兩個分頁互相改自選與持股、復原、編輯中不重畫、有持股時按 ★ 先確認）
python3 tests/test_iter115.py                    # 第 115 輪測試（試算的證交稅種類、個股頁首的持股、試算帶入持股、1 月累計）
python3 tests/test_iter116.py                    # 第 116 輪測試（沒有回應時中斷並重讀、比較頁略過讀不到的檔、快捷鈕同類在前、移除鈕）
python3 tests/test_iter117.py                    # 第 117 輪測試（手機持股表欄序、今日頁自選事件捲到卡片、從自選看上一檔／下一檔）
python3 tests/test_iter118.py                    # 第 118 輪測試（自選與持股的備份文字、貼上後先列出再匯入、看不懂的行、另一個分頁剛改過）
python3 tests/test_iter119.py                    # 第 119 輪測試（個股頁首的處置／注意文字、觸控看說明、平板三處改一欄、確認列按 Esc）
python3 tests/test_iter120.py                    # 第 120 輪測試（主動 ETF 持股的 20 日增減與近 60 日小圖、從個股頁捲到那一檔）
python3 tests/test_iter121.py                    # 第 121 輪測試（族群成分股的表現／基本面欄位、從選股／排行／新訊號／族群看上一檔／下一檔、選取狀態）
python3 tests/test_iter122.py                    # 第 122 輪測試（搜尋的同義詞、補 3 條名詞、最近看過 8 檔）
python3 tests/test_iter123.py                    # 第 123 輪測試（債券 ETF 證交稅停徵到 2036/12/31、主動式自 2027/1/1 起、加掛外幣的債券 ETF）
python3 tests/test_iter124.py                    # 第 124 輪測試（ETF 走勢分頁的還原價、頁首 52 週高低、分割與合併、全部 ETF 獨立重算）
python3 tests/test_iter125.py                    # 第 125 輪測試（歷年股利換成目前的單位、原金額、ETF 分割前配息的倍數）
python3 tests/test_iter126.py                    # 第 126 輪測試（月營收表固定最近 12 個月、營收月份跨年的寫法）
python3 tests/test_iter127.py                    # 第 127 輪測試（外幣 ETF 持股不併入合計、不套最低手續費，試算換檔不留舊價格，打開備份不清掉填到一半的持股）
python3 tests/test_iter129.py                    # 第 129 輪測試（泡泡圖文字的位置與引線、回放、點文字、視窗縮放）
python3 tests/test_iter130.py                    # 第 130 輪測試（分割、面額變更前的股利只換算一次、試算與股利卡與比較頁同一個數字、殖利率的註記）
python3 tests/test_iter131.py                    # 第 131 輪測試（股本變動前後，官方值還沒換算或提早換算的日子不列入一年位置與河流圖）
python3 tests/test_iter132.py                    # 第 132 輪測試（分割、面額變更、大比例配股之前填的持股提醒換算，改好後消失；沒有受影響的持股時畫面不變）
python3 tests/test_iter134.py                    # 第 134 輪測試（官方值單位的門檻改 15%、本益比換算日、法人累計線與比較頁當沖線的缺日）
python3 tests/test_iter133.py                    # 第 133 輪測試（ETF 類型篩選、搜尋列出功能頁、小成交額寫萬、殖利率不帶正號）
python3 tests/test_iter135.py                    # 第 135 輪測試（手機泡泡圖的高度、圖下方寫出放不下的名稱、試算頁的持股換算提醒）
python3 tests/test_iter136.py                    # 第 136 輪測試（配股、面額變更後還沒換算的官方值依發行股數換算後列入、法人累計線尾端）
python3 tests/test_iter137.py                    # 第 137 輪測試（參考價變動 10%～15% 的配股換算後列入、籌碼圖例跨年寫年份）
python3 tests/test_iter138.py                    # 第 138 輪測試（日線起點之前的上櫃面額變更，歷年股利換成目前的每股）
python3 tests/test_iter140.py                    # 第 140 輪測試（ETF 配息是前三年平均的幾倍、選股近 5 年股利金額、搜尋每年配息與排行）
python3 tests/test_iter141.py                    # 第 141 輪測試（個股頁今天的大盤與同類股、總覽今天漲跌最多的類股、近一年配息不重複算去年同一天）
python3 tests/test_iter143.py                    # 第 143 輪測試（近期法說會：同日多則、取消、改期、更正、過了當天不列；搜尋法說會與籌碼；融資增加的說明）
python3 tests/test_iter142.py                    # 第 142 輪測試（集保全部在 1 戶的週不列入、市值用的股數、近 4 季 EPS 占六成以上的那一季）
python3 tests/test_iter144.py                    # 第 144 輪測試（主動 ETF 持股重疊、沒有持股資料的 ETF、泡泡圖顏色圖例）
python3 tests/test_iter152.py                    # 第 152 輪測試（除權息試算照預告原值、買方應付、標籤金額、搜尋別名、52 週最大跌幅與年化波動、殖利率下的「近一年」）
python3 tests/test_iter149.py                    # 第 149 輪測試（主動 ETF 5 日張數、出清的 ETF、1 日／5 日切換、零星持股）
python3 tests/test_iter146.py                    # 第 146 輪測試（泡泡圖跌的粗框、搜尋排行名稱、持股「已改好」紀錄與填到一半的格子、鍵盤焦點、選股改數字後直接點按鈕；補 9 個舊測試缺口）
python3 tests/test_iter145.py                    # 第 145 輪測試（停牌後換算、官方文字代碼、市值股數、法人 5 日、十字線同步、季報與月營收）
python3 tests/test_iter147.py                    # 第 147 輪測試（依日期補抓的法說會公告補舉辦日期）
python3 tests/test_iter151.py                    # 第 151 輪測試（ETF 補充保費上限、自選「近一年股利」卡、持股占比、搜尋；實際資料每一檔和個股頁核對）
python3 tests/test_iter154.py                    # 第 154 輪測試（K 線與走勢圖：法人累計換算、第一根、指標數字、均量、加權指數走勢圖、保留區間）
python3 tests/test_iter153.py                    # 第 153 輪測試（產業鏈的子類別：成分股清單、搜尋、個股頁標籤）
python3 tests/test_iter155.py                    # 第 155 輪測試（ETF 規模估計、單位數 5／20 日、近 20 日折溢價、分割前後的股權分散、沒有最新行情的 ETF、高股息／高息）
python3 tests/test_iter157.py                    # 第 157 輪測試（泡泡圖回放日期、法人晚一天的類股日期、扣掉最大一檔的漲跌、族群 5／20 日漲跌與成交占比、選股族群條件、新高新低連結）
python3 tests/test_iter158.py                    # 第 158 輪測試（重編去年營收的累計年增、減資後的每股數字、股利高於 EPS、Plotly 用到才下載、選股欄位名稱與說明收合）
python3 tests/test_iter159.py                    # 第 159 輪測試（均線補無成交日、均線相等不計多空、週月線交叉用詞、配股日的主動 ETF 張數）
python3 tests/test_iter160.py                    # 第 160 輪測試（營收三欄的月份標示、淨值比位置的說明）
python3 tests/test_iter162.py                    # 第 162 輪測試（今日頁自選的除權息與法說會、一年位置提醒的位置）
python3 tests/test_iter163.py                    # 第 163 輪測試（月營收更正寫回上個月、產業鏈頁面空白不清資料、除權息預告 0 筆不清空）
python3 tests/test_iter164.py                    # 第 164 輪測試（不能用收盤算漲跌停的日子、沒有公司資料的新上市、賣方實收、手續費折扣的單位、除權息試算的標籤）
python3 tests/test_iter165.py                    # 第 165 輪測試（成分股欄名、選股篩選框與排序欄、今日剛站上 MA20、最近用過的條件）
python3 tests/test_iter166.py                    # 第 166 輪測試（深色模式提示框、橫向手機泡泡圖、鍵盤焦點、主動 ETF 連結、報讀名稱與狀態）
python3 tests/test_iter167.py                    # 第 167 輪測試（比較頁的基本資料小表：本益比、淨值比、營收年增、市值、ETF 規模）
python3 tests/test_iter168.py                    # 第 168 輪測試（累計年增改用官方公布的累計營收）
python3 tests/test_iter170.py                    # 第 170 輪測試（上櫃的 52 週跌幅與波動對照櫃買指數、暫停交易的文字與官方主旨、減資後 EPS 與淨值的界線）
python3 tests/test_iter171.py                    # 第 171 輪測試（減資後的持股提醒：倍數的規則、文字、已確認、匯入與移除、試算頁）
python3 tests/test_iter172.py                    # 第 172 輪測試（前一天沒有成交的 ETF 漲跌與上櫃昨收、停牌股的外資持股與當沖天數）
python3 tests/test_iter174.py                    # 第 174 輪測試（持股表藏起沒填的列、今日頁自選漲跌幅最大、有持股時的試算、★ 加回原位）
python3 tests/test_iter175.py                    # 第 175 輪測試（比較頁直接點同類股、同一主旨的重大訊息合成一列）
python3 tests/test_iter176.py                    # 第 176 輪測試（網頁開著時重新匯出、只有一個市場有行情時先不匯出、今天與今年以來的寫法）
python3 tests/test_iter178.py                    # 第 178 輪測試（兩分頁排序自選、檔案時間在未來、折扣單位提醒、試算離開代號、搜尋沒有結果）
python3 tests/test_iter179.py                    # 第 179 輪：法人日、持股影響最大、最近看過、近 5 日
python3 tests/test_iter180.py                    # 第 180 輪測試（斷網、持股門檻、指令錯誤訊息）
python3 tests/test_iter181.py                    # 第 181 輪測試（持股近 20 日、ETF 只看價格、同類股中位數）
python3 tests/test_iter182.py                    # 第 182 輪測試（重新載入回到原位、近 14 天已除權息、年初的股利減少）
python3 tests/test_iter183.py                    # 第 183 輪測試（收集最後兩行、缺口指令、check 的網站與備份、部署腳本、接近處置起算、排行方向）
python3 tests/test_iter184.py                    # 第 184 輪測試（除權息日漲跌停、減資股數倍數、融資換算、股利減少的排除）
python3 tests/test_iter186.py                    # 第 186 輪測試（週月 K 開高低、終止上市公告、比較頁主動 ETF 持有、網址編碼）
python3 tests/test_iter187.py                    # 第 187 輪測試（數字格式、減資與面額變更公告、負的單季營收說明）
python3 tests/test_iter188.py                    # 第 188 輪測試（備份暫名、資料庫錯誤分辨、上櫃停資停券、受益人數、當沖價差）
python3 tests/test_iter189.py                    # 第 189 輪測試（長說明收合、原文保留）
python3 tests/test_iter190.py                    # 第 190 輪測試（外資／投信切換、ETF 配息變少、台積電點數、52 週高低日期）
python3 tests/test_iter191.py                    # 第 191 輪測試（籌碼欄組、當天新出現、外資投信相反、5 日占成交額）
python3 tests/test_iter192.py                    # 第 192 輪測試（歷年股利與估值說明、排行網址帶篩選、排行不等選股檔）
python3 tests/test_iter193.py                    # 第 193 輪測試（ETF 列表網址與配息次數、持股排序單位、配股前後的張數換算）
python3 tests/test_iter194.py                    # 第 194 輪測試（注意股尚未公告、上市處置隔天收到、融資一年位置、借券與當沖的資料日）
python3 tests/test_iter195.py                    # 第 195 輪測試（獲利不是來自本業、EPS 大減、近 4 季對前 4 季、手機版面）
python3 tests/test_iter196.py                    # 第 196 輪測試（選股標出獲利來自業外、營業虧損、股利高於 EPS，空名單提示，注意股沒收到不記成功）
python3 tests/test_iter197.py                    # 第 197 輪測試（槓反、期貨 ETF 不計算漲跌停，成本殖利率的配息提醒，債券 ETF 的匯率說明）
python3 tests/test_iter198.py                    # 第 198 輪測試（配股除權的持股提醒、除權（現金增資）、公司全名搜尋、代號加名稱搜尋）
python3 tests/test_iter199.py                    # 第 199 輪測試（RSI、KD 參考線一定看得到，手機月營收圖的年月，三處說明）
python3 tests/test_iter200.py                    # 第 200 輪測試（市值 ≤ 條件、匯入時代號少了開頭的 0、RSI／KD 根數不足）
python3 tests/test_iter201.py                    # 第 201 輪測試（手機在 K 線圖上直向捲動、ETF 分割後的融資借券 5 日增減與圖的說明）
python3 tests/test_iter202.py                    # 第 202 輪測試（觸控裝置的輸入框字級、程式檔沒載到的說明與重新整理、選股與名詞說明）
python3 tests/test_iter203.py                    # 第 203 輪測試（休市週的那幾天漲跌、收集指令擋下未來日期、安裝前檢查 Python 版本）
python3 tests/test_iter204.py                    # 第 204 輪測試（剛掛牌的市值股數、搜尋的常見說法與檔數、概念股說明與標籤順序）
python3 tests/test_iter205.py                    # 第 205 輪測試（停發股利的持股與跨年提示、股利分年度、換頁時檢查新資料、不能儲存的說明）
python3 tests/test_iter206.py                    # 第 206 輪測試（搜尋名稱相同的排最前、技術面訊號與名詞說明、人事異動公告、現金增資除權的說明）
python3 tests/test_iter207.py                    # 第 207 輪測試（泡泡圖網址帶分組與族群、近月未平倉、泡泡圖載不到時的提示）
python3 tests/test_iter208.py                    # 第 208 輪測試（季報比較基礎不同的提醒、單季 EPS 下滑條件、質借成數、複利的 ETF 配息率）
python3 tests/test_iter209.py                    # 第 209 輪測試（官方異常回應的四種情況、手機選股欄位順序、表格右緣淡出）
python3 tests/test_iter210.py                    # 第 210 輪測試（ETF 無成交的合計說明、逐檔復原、事件卡順序、河流圖日期、比較頁一年位置）
python3 tests/test_iter211.py                    # 第 211 輪測試（市值小數位、補歷史步驟、密碼符號說明）
python3 tests/test_iter212.py                    # 第 212 輪測試（ETF 行情晚一天、本益比資料日、Safari 提醒、交易日不足的匯出說明）
python3 tests/test_iter213.py                    # 第 213 輪測試（三大法人說明、橫放安全區、選股條件列高）
python3 tests/test_iter214.py                    # 第 214 輪測試（搜尋直達今日頁的卡片、名單與換個說法）
python3 tests/test_iter215.py                    # 第 215 輪測試（關鍵計算的行為測試：匯出整段、排行、選股等）
python3 tests/test_iter217.py                    # 第 217 輪測試（處置已結束、已知有新資料時一定核對）
python3 tests/test_iter218.py                    # 第 218 輪測試（河流圖縱軸以股價為主、線在圖外的說明）
python3 tests/test_iter219.py                    # 第 219 輪測試（季報卡：季底之後面額變更的每股單位說明）
python3 tests/test_iter220.py                    # 第 220 輪測試（上櫃注意股查近 30 天、失敗時不影響其他來源）
python3 tests/test_iter221.py                    # 第 221 輪測試（去年全年股利、收盤起、搜尋說法、台指期過期不寫結算天數）
python3 tests/test_iter222.py                    # 第 222 輪測試（較早的缺口提示、面額變更的張數換算）
python3 tests/test_iter223.py                    # 第 223 輪測試（長段說明收進「說明」、外面留的短句）
python3 tests/test_iter224.py                    # 第 224 輪測試（比較頁同時下載、選股檔數記住沒變的）
python3 tests/test_iter225.py                    # 第 225 輪測試（持股每檔增減表、族群每 5 日法人合計）
python3 tests/test_iter226.py                    # 第 226 輪測試（換檔停在同一張卡、復原固定在畫面上）
python3 tests/test_iter228.py                    # 第 227、228 輪測試（族群資金的主要公司、減少重複文字）
python3 tests/test_iter229.py                    # 第 229 輪測試（比較頁的說明、搜尋同名族群）
python3 tests/test_iter230.py                    # 第 230 輪測試（即將除息天數、處置開始日）
python3 tests/test_iter232.py                    # 第 231、232 輪測試（期貨尚未更新、持股配息變少、轉向後圖的範圍）
python3 tests/test_iter233.py                    # 第 233 輪測試（自選事件的名稱與分段、一年位置上限）
python3 tests/test_iter234.py                    # 第 234 輪測試（假日公告的分段、選股到比較、族群到選股的排序）
python3 tests/test_iter235.py                    # 第 235 輪測試（平均成本存回持股）
python3 tests/test_iter236.py                    # 第 236 輪測試（這次收到的營收、一年位置上限、平均成本存回的限制）
python3 tests/test_iter237.py                    # 第 237 輪測試（期交所官方 OpenAPI、投信門檻、圖例日期、名詞）
python3 tests/test_iter238.py                    # 第 238 輪測試（期貨補不到的日子、不完整的官方資料、因子的缺口）
python3 tests/test_iter239.py                    # 第 239 輪測試（期貨的收集期限）
python3 tests/test_iter240.py                    # 第 240 輪測試（淨值為負、季報空值原因、官方未提供）
python3 tests/test_iter241.py                    # 第 241 輪測試（期貨列數、臨時休市、期限已過、缺口說明）
python3 tests/test_iter242.py                    # 第 242 輪測試（只漏台指期的增減、不能儲存、返回與編碼過的連結）
python3 tests/test_iter243.py                    # 第 243 輪測試（官方改寫法時報錯、不寫進錯的數字）
python3 tests/test_iter244.py                    # 第 244 輪測試（重編提醒、漲跌符號、注意股原因、比較頁與自選）
python3 tests/test_iter246.py                    # 第 246 輪測試（補第 217～245 輪沒有行為測試的地方）
python3 tests/test_iter247.py                    # 第 247 輪測試（賣一部分持股的成本、K 線當天收盤、搜尋）
python3 tests/test_iter249.py                    # 第 249 輪測試（股權分散的週次，農曆年）
python3 tests/test_iter251.py                    # 第 251 輪測試（圖表庫核對內容、不收 http）
python3 tests/test_iter253.py                    # 第 253 輪測試（上漲機率的回測說法與門檻）
python3 tests/test_iter254.py                    # 第 254 輪測試（資金象限的分類與說法）
python3 tests/test_iter255.py                    # 第 255 輪測試（淨值比天數、申購與子類別的說法）
python3 tests/test_iter257.py                    # 第 257 輪測試（匯出中斷的提醒、跨年度的近一年股利）
python3 tests/test_iter258.py                    # 第 258 輪測試（轉上市股票的還原價、配息表的收合）
python3 tests/test_iter262.py                    # 第 262 輪測試（現金增資不當成配股、更早的配股也換算 EPS）
python3 tests/test_iter265.py                    # 第 265 輪測試（搜尋轉盈）
python3 tests/test_iter267.py                    # 第 267 輪測試（處置中的股票也列入接近處置）
python3 tests/test_iter268.py                    # 第 268 輪測試（兩段處置標籤、股本變動核對、ETF 的 KD 與 RSI）
python3 tests/test_iter270.py                    # 第 270 輪測試（除權後新股上市前的市值與族群權重）
python3 tests/test_iter271.py                    # 第 271 輪測試（暫停交易、停資停券、變更交易方法寫在頁首）
python3 tests/test_iter274.py                    # 第 274 輪測試（成本殖利率提醒、折扣一起更新、近一年 N% 同一條規則）
python3 tests/test_iter284.py                    # 第 284 輪測試（處置／注意股、除權息事件停在哪一天的提醒）
python3 tests/test_iter286.py                    # 第 286 輪測試（從上次的進度查除權息、手動指令的日期檢查與匯出提醒）
python3 tests/test_iter289.py                    # 第 289 輪測試（泡泡內文字避開象限字、搜尋的括號寫法與新說法、手機選股「加條件」）
python3 tests/test_iter291.py                    # 第 291 輪測試（程式檔沒下載到時不會整站停住、連結尾端的標點、讀完前先打的搜尋字）
python3 tests/test_iter292.py                    # 第 292 輪測試（電腦寬度的表格右緣淡出、選股欄名的排序方向、類股走勢沒載完的說明）
python3 tests/test_iter295.py                    # 第 295 輪測試（上市除權息的現金股利與配股用除權息預告補）
python3 tests/test_iter297.py                    # 第 297 輪測試（主動 ETF 持股增減遇到配股時換算）
python3 tests/test_iter300.py                    # 第 300 輪測試（加權本益比的市值用當天的發行股數）
python3 tests/test_iter302.py                    # 第 302 輪測試（除權息前要持有到哪一天、標籤文字搜尋得到）
python3 tests/test_iter305.py                    # 第 305 輪測試（名稱少打 * 或 - 也找得到、比較頁重畫留著輸入的字）
python3 tests/test_iter307.py                    # 第 307 輪測試（未實現損益不含已領的股利、折價與收益平準金搜尋得到）
python3 tests/test_iter309.py                    # 第 309 輪測試（網頁翻譯後按鈕有反應、高對比模式、證交稅期限用台灣日期）
python3 tests/test_iter156.py                    # 第 156 輪測試（除權息當天的漲跌與昨收、自選的除權息標記、過期預告、事件卡分新出現與前幾天、重大訊息主旨、淨值比位置）
python3 tests/test_iter150.py                    # 第 150 輪測試（選股千張比率 4 週增加、和上次的名單比新進、處置最後一天）
python3 tests/test_iter148.py                    # 第 148 輪測試（每晚收集的季報、資產負債表改用 OpenAPI）
python3 tests/test_iter139.py                    # 第 139 輪測試（族群漲跌幅改用市值加權、漲跌家數、象限說明）
```

執行全部測試（Mac，要幾分鐘；沒有印出 FAIL 就是全部通過）。要先執行過 `export` 產生 `site/data`，新電腦還沒有資料時約有 20 支會失敗；也要安裝 Node.js：

```bash
for f in tests/test_iter*.py; do python3 "$f" >/dev/null 2>&1 || echo "FAIL $f"; done
```

也可以直接雙擊：Mac 的 `scripts/mac/preview.command`、`collect.command`，Windows 的 `scripts\windows\preview.bat`、`collect.bat`。`collect.command`、`collect.bat` 補齊最近缺的資料（等同 `collect --catch-up`）；帶參數時照傳。

### 自動排程（週一至週五 17:30、19:30、21:45、22:30）

**以下步驟由使用者自行執行**，程式不會自動安裝。排程執行 `collect --catch-up`：缺什麼補什麼，一天多次也不會重抓。22:30 負責當天的異常判定（融資融券等晚間資料 22:00 前未公布才算異常）。

- Mac：`bash scripts/mac/install_schedule.sh`（只看內容不安裝：`--print`；移除：`--uninstall`；其他參數只印用法，不會安裝）。**安裝當下會立刻執行一次**，之後每次登入也會補跑一次。排程以 `caffeinate -i` 執行，只在執行期間防止睡眠，不改系統設定。有異常時發本機通知，同一天同一問題只通知一次。
- Windows：執行 `scripts\windows\install_schedule.bat`（移除：加上 `/uninstall`；其他參數只印用法，不會安裝）。會建立四個工作；要補跑錯過的排程，請在工作排程器勾選各工作的「錯過排程時儘快執行」。異常只寫紀錄。

執行紀錄寫入 `logs/collect.log` 與資料表 `collect_runs`。

**電腦設定（由使用者決定、自行執行）：**

- Mac 睡眠：電腦睡著時排程不會執行，喚醒後合併補跑一次，所以資料通常是「下次打開電腦時補齊」，不會遺失（處置股例外，只查得到近幾日；注意股查得到近 30 天）。要當天晚上就有資料，可固定喚醒（需要管理者權限）：`sudo pmset repeat wakeorpoweron MTWRF 17:25:00`。
- 資料庫容器：重開機後容器沒啟動時收集會失敗（回傳 2、提示啟動）。可設定自動重啟：`docker update --restart unless-stopped MySqlServer`，並在 Docker Desktop 設定開機啟動。

## 部署到 Cloudflare Pages

Mac 可以雙擊 `scripts/mac/deploy.command`：匯出沒有完成時會停下，先列出本機與線上的資料日，按 `y` 才上傳，上傳後再核對一次。登入由 wrangler 處理，腳本不讀登入資料。以下是手動做法。

網站部署在 Cloudflare Pages 專案 `tw-marketflow`：<https://tw-marketflow.pages.dev/>。每次 `export` 之後執行下面這一行，把整個 `site/`（含 `site/data/`）重新上傳：

```bash
(cd /tmp && PATH=/opt/homebrew/bin:$PATH npx wrangler pages deploy ~/ClaudeWorkSpace/tw-stock/site --project-name tw-marketflow --branch main --commit-dirty=true)
```

- 需要 Node 18 以上（Homebrew 的 node 在 `/opt/homebrew/bin`，系統預設的 `/usr/local/bin/node` 是 v14，所以指令前面加 `PATH=`）。第一次使用先執行 `PATH=/opt/homebrew/bin:$PATH npx wrangler login`，在瀏覽器按授權。
- 要在 `/tmp` 執行：家目錄有 `package.json`，在家目錄底下執行時 wrangler 會建 `~/.wrangler`，之後就讀不到登入資料（顯示 Not logged in）。出現這個情況時，確認 `~/.wrangler` 是 wrangler 建的再移除。
- `.DS_Store` 不會上傳；只上傳 `site/`，不含程式碼與資料庫設定。

## 備份與還原

資料庫在容器裡，`docker rm` 會一起刪掉。處置／注意股歷史、主動 ETF 持股都無法完整重抓，請定期備份。

```bash
python -m twstock backup                    # 存到專案上一層的 _backups/TwStock_YYYYMMDD_HHMMSS.bak
python -m twstock backup --out ~/Desktop    # 指定資料夾
python -m twstock backup --direct --out D:\backups   # SQL Server 不在 Docker 裡（例如 Windows 本機安裝）：由 SQL Server 直接寫到該資料夾
```

- 使用 `COPY_ONLY`（不影響其他備份），備份後以 `RESTORE VERIFYONLY` 驗證（只驗證、不還原）；檔名含日期時間，只新增、不覆寫，舊備份不會自動刪除，請自行整理（每份約 160 MB，會隨資料增加）。
- 容器：自動找發布 `DB_SERVER` 埠號的容器（`MySqlServer`、`twstock-mssql` 都適用）；找到多個或名稱特殊時在 `.env` 設定 `DB_CONTAINER=容器名稱`。
- 建議時機：更新程式或補抓歷史之前、每週一次。要定期自動備份，可自行把這個指令加進排程。
- 回傳碼：0 = 成功；1 = 檔名已存在、Docker 問題或備份檔驗證失敗；2 = 連不上資料庫或備份失敗。中途失敗時會刪除容器內這次產生的暫存檔，刪不掉時印出要自行執行的指令。

**還原（沒有提供指令，請手動執行；會覆蓋現有資料，請先停用排程並確認備份檔正確）**：

1. 在專案資料夾執行 `docker cp ../_backups/TwStock_….bak MySqlServer:/var/opt/mssql/data/restore.bak`（備份在專案的上一層；容器名稱不同時請換掉 `MySqlServer`）
2. 用能連 SQL Server 的工具（例如 VS Code 的 SQL Server 擴充功能）連到 `master`，執行 `RESTORE DATABASE [TwStock] FROM DISK = N'/var/opt/mssql/data/restore.bak' WITH REPLACE`。若出現無法開啟備份檔（Access is denied），先執行 `docker exec -u 0 MySqlServer chown mssql /var/opt/mssql/data/restore.bak`
3. 執行 `python -m twstock setup-db`（補上備份之後才新增的資料表，不會動到已有的資料），再執行 `python -m twstock check` 確認資料

備份只能還原到相同或較新版本的資料庫：Mac 預設的 Azure SQL Edge 可以搬到 SQL Server 2022，反過來不行。

以上步驟還沒有實際演練過。想先練習又不碰現有資料，可以把第 2 步改成還原到另一個名稱：

```sql
RESTORE DATABASE [TwStock_test] FROM DISK = N'/var/opt/mssql/data/restore.bak'
WITH MOVE 'TwStock' TO '/var/opt/mssql/data/TwStock_test.mdf', MOVE 'TwStock_log' TO '/var/opt/mssql/data/TwStock_test_log.ldf'
```

## 注意事項

- 法人資料通常比收盤行情晚公布，網站上的「法人資料」日期可能比「資料日」早一天。資金流與象限都以法人資料日為準。各資料集獨立收集：行情公布、法人還沒公布時，會先寫入行情並更新網站（不再全有全無），下次排程補上法人。
- 抓取間隔已依各主機設定（證交所 3.5 秒、櫃買 3 秒），請勿調短，否則容易被暫時封鎖。
- `.env` 含資料庫密碼，已列在 `.gitignore`，請勿提交。
- 出現「資料庫驅動程式載不到」（`Can't open lib`）時：先確認已安裝 ODBC Driver 18 for SQL Server（錯誤裡寫的是驅動程式名稱、不是檔案路徑時，就是沒有安裝）。已安裝的話，macOS 安裝或升級 Homebrew 套件後，`/opt/homebrew/opt/openssl` 可能改指到 `openssl@4`，ODBC 驅動程式要的是 `openssl@3`。執行 `ln -sfn "$(readlink /opt/homebrew/opt/openssl@3)" /opt/homebrew/opt/openssl` 改回來，再執行 `python3 -m twstock check`。
- 族群有三種：**類股**（證交所／櫃買產業別）、**產業鏈**（[櫃買中心產業價值鏈平台](https://ic.tpex.org.tw/)，自動更新）、**概念股**（`data/concepts.csv` 手動維護）。
- 台指期日 K 來自期交所（2026/12/29 以前是「每日行情下載」，之後是官方 OpenAPI 的每日交易行情），以「當天有成交的最近月份」接成近月連續線，只畫日盤。夜盤的日期是成交量歸屬日：標示 10/29 的夜盤是 10/28 15:00 到 10/29 05:00。今日頁的夜盤若在日盤收盤之前（歸屬日 ≤ 日盤日期），標示「前一夜盤」並排在前面；之後的標示「最新夜盤」。
- 期現貨價差（第 14 輪，`latest.json` 的 `futures.sp`、`futures.stl`）：價差 = 台指期近月**日盤**收盤 − **同一天**加權指數收盤（夜盤不比；任一邊沒有收盤的日子為 null，不補、不估；加權指數目前從 2025-10-30 起），`sp` 和 `d` 逐日對齊；正值為正價差、負值為逆價差，百分比 = 價差 ÷ 加權指數。期貨日盤 13:45 收盤、加權指數 13:30 收盤，時間不同，尾盤變化大時價差會失真。結算日由本站推算：每月第三個週三，遇休市（`market_holidays`、手寫表與臨時休市，同 `check`）順延到下一個交易日；`stl` = `{d: 下次結算日, n: 資料日之後到結算日（含）的交易日數}`，n = 0 為「今天結算」，資料日已過當月結算日時為下個月。近月沿用「當天有成交的最近月份」：結算日當天仍是到期月份，下一個交易日換月；近月和前一個交易日不同時，期貨卡標「今天換月」、價差一行註明「換月」，K 線在換月日標「換 N 月」，迷你圖（近 60 個交易日）以虛線標出換月。臨時休市在匯出後才公布、或期交所另行公告時，以官方為準。第 15 輪：推算時休市集合另加「資料日下一年的 1/1」（元旦每年休市；下一年官方休市表要到 1 月才抓得到，之前 12 月中旬到月底的「還有 N 個交易日」會多算 1 天），只在匯出端，不改 `tradingcal`、`check`。價差迷你圖的 0 軸改用 `--text2`（對卡片背景淺色 6.4 : 1、深色 7.4 : 1），換月虛線維持 `--text3`。
- 期貨三大法人未平倉來自期交所「三大法人－區分各期貨契約」（來源的改變同台指期），抓大台（TXF）、小台（MXF）、微台（TMF），換算成約當大台 = 大台 + 小台/4 + 微台/20。
- 籌碼因子觀察（大盤漲跌預測）：以外資淨未平倉水位、外資 1 日／5 日增減、投信與自營商 1 日增減（相對近 60 日標準化）做羅吉斯迴歸，預測下一交易日台指期近月日盤漲跌。網站同時顯示 walk-forward 回測命中率與「永遠猜多數方向」的基準；模型沒有明顯勝過基準（高出 1 ÷ √天數 以上）時，首頁只顯示因子方向，機率與回測收在摺疊區；僅供籌碼面參考，非投資建議。
- 個股法人：排行可切換 1 日／5 日，提供外資、投信、自營、法人合計的買超／賣超與連買排行；金額 = 張數 × 當日收盤（估算值，與官方公布的買賣金額可能不同）。第 22 輪：個股頁「籌碼」分頁的卡片副行加連續天數：法人1日、外資5日、投信5日卡寫「連買／連賣 N 日」（直接用 `latest.json` 的 `s`、`fs`、`ts`，和排行、選股同一口徑：金額、最多看 30 日），融資餘額、借券賣出餘額卡寫「連增／連減 N 日」（張，逐日增減；面額變更、減資依官方換算 `mg.k`，同還原模式的融資融券圖；算到該卡資料日，增減 0 或缺值中斷，最多看 30 日）；1 日以下不寫，30 日寫「30 日以上」。ETF 個股頁不加。第 29 輪：個股頁「籌碼」分頁的法人圖改成一次看一種法人（外資（預設）、投信、自營、合計）的每日買賣超柱（張，未還原；紅 = 買超、綠 = 賣超），下方小圖是同一法人的區間累計（標題寫起算日，跨年時寫年份）；累計線的高度取決於起算日，要看斜率，最近每天的買賣看柱狀圖。圖表區間預設 20 日（可切 60、120 日、全部），法人與區間只在這次瀏覽記住。
- 條件選股（排行頁「選股」，`#/rank/screen`）：資料來自 `site/data/screen.json`（匯出時計算，0 個外部請求），在瀏覽器合併 `latest.json` 篩選，只做 AND。條件分流動性、價量、技術、法人、信用、基本面、排除七組（技術組為第 18 輪新增），另有 8 組預設（法人連買＋營收創新高、投信認養、帶量突破、多頭排列＋相對強勢、價值高息、營收高成長、籌碼換手、財報優於去年）與 3 組參考（融資追價、軋空觀察、本益比低但 EPS 下滑）。報酬、乖離、均線、新高新低用**還原價格**；量比 = 今日成交額 ÷ 前 20 個交易日平均（無成交日以 0 計），用成交額所以不受面額變更影響；相對大盤 = 個股報酬 − 指數報酬（上市對加權、上櫃對櫃買）。本益比、殖利率、淨值比條件**預設排除 90 天內股本變動**的股票（官方值可能尚未調整），可關閉，關閉後結果列標示「股本變動」。營收以各股最新公布的月份計算，頁面列出各月份檔數；每月 1～10 日是公布期間，各股月份不同，月份混雜時資料日一行加註說明，營收欄標出和欄名不同的月份。第 9 輪新增「淨值比一年位置 ≤ N%」（`screen.json` 的 `pbp`，見估值位置），和其他估值條件一樣預設排除股本變動。第 10 輪新增季報條件 5 個（基本面組）：單季 EPS 年增 ≥ N%、毛利率年增 ≥ N 百分點、近 4 季 EPS > 0、單季 EPS 創 N 季新高、單季 EPS 比去年同季下滑；預設「財報優於去年」= 單季 EPS 年增 ≥ 20% 且毛利率年增 ≥ 0、成交額 ≥ 0.5 億，參考「本益比低但 EPS 下滑」= 本益比 ≤ 15 且單季 EPS 下滑。`screen.json` 新欄：`eq` 最新一季單季 EPS、`ey` 單季 EPS 年增 %（去年同季 ≤ 0 為 null）、`e4` 近 4 季 EPS、`gm` 單季毛利率 %（金融業 null）、`gmy` 毛利率年增（百分點）、`fq` 最新季別（YYYYQQ）、`eh` 單季 EPS 創幾季新高、`fqd` 各季別檔數；null 一律不符合條件。各股最新一季可能不同（財報公布期間），欄名依檔數最多的季別，季別不同的列加小字季別，資料日一行列出各季別檔數，沒有任何季別 ≥ 98% 時加「財報公布期間，各股季別不同」。第 11 輪新增借券條件 2 個（信用組）：借券占股本 ≥ N%（3／5／8，預設 5）、借券 5 日增加 ≥ N 張（500／1,000／5,000，預設 1,000）；`screen.json` 新欄 `lb` 借券賣出餘額（張）、`l1`／`l5` 1 日／5 日增減（張）、`lp` 占股本 %（沒有股數為 null），`head.sd` 為各市場借券資料日。選股「毛利率」「毛利率年增」欄也和單季 EPS 一樣，季別不同的列加小字季別。「重設」回到預設（保留排除處置股、今日無成交、股本變動與預設排序），不是全部清空。條件存在瀏覽器，網址也會帶條件，可用「複製條件連結」分享。排行另加量比、創新高、20 日相對強勢、營收年增、殖利率、本益比最低（後兩者排除虧損與股本變動）。`screen.json` 不存在時這些功能不出現，既有排行照常。第 12 輪新增流動性條件 2 個：市值 ≥ N 億（50／100／500／1,000，預設 100）、週轉率 ≥ N%（1／3／5／10，預設 3）；`screen.json` 新欄 `mc` 市值（億元，收盤 × 目前發行股數）、`to` 週轉率（% = 今日成交股數 ÷ 目前發行股數，今天沒有成交為 0），沒有股數為 null，null 一律不符合。排行「價量」組加「週轉率」（欄位：週轉率、市值；成交額門檻同其他排行）。市值、週轉率都用目前股數，增資、減資前後可能失真。第 14 輪：排行「營收年增」只列營收月份 ≥ 欄名月份（檔數最多的月份）的股票，表下一行寫出未列入的檔數（市場、成交額門檻同排行）；選股的「營收年增 ≥」條件不排除舊月份。`screen.json` 新欄 `rb` 去年同月營收（千元，沒有去年同月為 null）、`eb` 最新一季的去年同季單季 EPS（元，和個股 `fin.q` 第 7 欄同一口徑）。營收年增有值且 `rb` < 10,000 千元（1,000 萬元）時，營收年增欄加「基期低」小標；單季 EPS 年增有值（去年同季 > 0）且 `eb` < 0.1 元時，EPS 年增欄改顯示「基期低」與去年同季 EPS（個股季報卡與柱狀圖提示同規則）。只標示，不排除、不改排序；去年同季 ≤ 0 照舊顯示「轉盈」。第 18 輪新增技術條件 3 個：KD 黃金交叉（K < 20／30／50，預設 20）、RSI(14) ≤ 20／30（預設 30）、RSI(14) ≥ 70／80（預設 70）；`screen.json` 新欄 `k`（K 值）、`kx`（今日 K 由下往上穿過 D 為 1，否則 0）、`rsi`，公式同個股頁，用還原價；今天無成交或根數不足為 null（不符合）。選了這些條件時，結果上方列「今日全市場」各條件的檔數與比例（分母 = 有 K 或 RSI 值的股票），因為急漲急跌時會一次出現上百檔（例：2026-11-06 KD 黃金交叉且 K < 20 有 220 檔、RSI ≤ 30 有 1,017 檔）。不提供預設組合。第 22 輪新增「單季 EPS 轉盈」（基本面組，開關）：最新一季單季 EPS > 0 且去年同季（`eb`）≤ 0，和季報卡的「轉盈」相同（年增無法計算，和「單季 EPS 年增 ≥」不會同時符合）；結果欄位為單季 EPS 與去年同季 EPS。
- 近期新訊號（排行頁「新訊號」，`#/rank/hl`，第 21 輪）：匯出時算出每檔股票最近 5 個交易日在四個面向「新出現」的事件，存在 `latest.json` 的 `stocks[代號].hl` = [[種類, 日期, 附加值], ...]（沒有事件的股票沒有這個鍵）。「新出現」= 當天符合、該股前一個交易日不符合，逐日用和選股相同的算法（`price_stats`、連買天數）重算。種類：價量 `nh` 創 60 日以上新高且量比 ≥ 1.5、`vu` 量比 ≥ 2 且漲幅 ≥ 3%；法人 `s3` 法人連買達 3 日、`t3` 投信連買達 3 日、`t5` 投信 5 日買超 ≥ 同 5 日成交額的 5%（第 191 輪起；原本用 20 日均額 × 5 估計，最近放量的會偏高）（法人看法人資料日的最近 5 天）；營收 `rv` 最新一個月年增 ≥ 30% 且創新高，日期為本站首次收錄日（`monthly_revenue.created_at`，晚於次月 10 日 5 天以上視為補抓、改用次月 10 日），看最近 20 個交易日，附加值為年月；主動 ETF `ae` 有持股資料的主動 ETF 相鄰兩個持股日「前一日沒有、後一日有」（同持股頁「新」，每檔 ETF 第一個持股日不算），附加值為 ETF 代號。畫面列 20 日均成交額 ≥ 0.5 億、不含處置股與今日無成交的股票，依面向數（同一面向多個事件算 1 個）、再依 20 日均額排序，可切換面向 ≥ 3／≥ 2／資料日當天新出現（第 191 輪；記在瀏覽器 `tw.hlmin`，預設 ≥ 3）。只描述發生了什麼，不代表之後的走勢；不顯示回測數字（分析見 `docs/iterations/21/01-analyst.md`）。`screen.json` 不存在時無法取 20 日均額，頁面顯示尚未產生。第 22 輪：「營收」面向改稱「基本面」，加 EPS 事件 `et` 單季 EPS 轉盈（去年同季 ≤ 0、本季 > 0）與 `eg` 單季 EPS 年增 ≥ 50%（去年同季 < 0.1 元的基期低不算），附加值為季別 YYYYQQ，標籤如「26Q3 EPS 轉盈」；只看全市場最新一季（`quarterly_financials` 最大的年、季），看最近 20 個交易日，和選股 `eq`、`ey`、`eb` 同一套算法。日期為本站收錄日：`first_seen`，補抓的列（NULL）改用 `created_at`（資料庫時間是 UTC，加 8 小時取日期），補抓且晚於該季金融業截止日 5 天以上改用截止日；再對齊到該日或之前最後一個交易日（午夜後收集的 `first_seen` 可能是週六）。季報集中在 3、5、8、11 月公布，這幾個月 EPS 事件會比較多。個股頁頁首（族群標籤下方）列出這檔的全部事件（文字同新訊號頁，不套用 20 日均額與處置股篩選），沒有事件時不顯示。
- 今日頁三大法人卡：上市為證交所 BFI82U 官方買賣金額（含 ETF；外資 = 外資及陸資，不含外資自營商，外資自營商已計入自營商），附近 20 日外資買賣超與連買／連賣天數；上櫃為櫃買 `insti/summary` 官方買賣金額（第 9 輪，2026-07-31 起；`latest.json` 的 `insti_official_tpex`，結構同 `insti_official`），另列一行（合計、外資、投信、自營）與上櫃外資 20 日迷你圖，日期早於網站資料日時標示「尚未更新」；上櫃官方尚無任何資料時才退回張數 × 收盤估算（不含 ETF）。上市、上櫃同一天時可相加，卡片不另列合計。資料表 `insti_amount` 以 `market`（`TWSE`／`TPEx`）區分市場。
- 今日頁估值位置卡（第 9 輪，`latest.json` 的 `valuation`）：上市、上櫃股票的官方本益比、淨值比、殖利率**中位數**在近一年的位置。窗口 = 最近 242 個有官方本益比資料的交易日；中位數每天分市場計算，本益比、淨值比只計入大於 0 的股票，殖利率計入非空值（含 0）；位置 = 窗口內中位數小於或等於今天的天數 ÷ 天數；今天是窗口最低／最高時顯示「一年最低／最高」；附上市本益比中位數近 60 日迷你圖。**不是加權指數本益比**；本益比用近 4 季 EPS，財報公布期間 EPS 變化也會改變位置；殖利率用最近一個股利所屬年度的股利；只是位置，不是買賣訊號。第 10 輪：季報窗口內、當季已有資料時，卡片下方加一行「第 3 季財報已收：上市 N、上櫃 M 家（前一季 X、Y 家）；本益比中位數會隨 EPS 更新而變動」（`latest.json` 的 `fin_progress`：`{q, n: {市場: 家數}, p: {市場: 前一季家數}}`；窗口外或當季 0 家為 null，不顯示）。第 14 輪：`fin_progress.due` = [一般業, 金融業] 申報截止日（取自 `health.FIN_DUE`，年報兩者都是 3/31，只寫一次），括號內加「一般業 11/14、金融業 11/29 截止」，資料日已過的寫「已截止」；殖利率的一年位置加「越高 = 殖利率相對越高」（方向和本益比、淨值比相反；今日頁與個股頁）。第 15 輪：截止日後面加星期（「分別是週六、週日」），截止日是週六、週日時寫「遇假日可能順延到 下週一」，「已截止」也用順延到下週一的日期判斷（例如 2026 Q3 一般業 11/14 是週六，11/16 當天仍寫「截止」，11/17 起「已截止」）；`fin_progress.due` 仍是名目日期。只處理週末，平日的國定假日不處理（網站沒有休市表）；行政程序法第 48 條規定期間末日為週六時以下週一上午為末日、週日或國定假日以次日為末日，但本站沒有查到證交所、金管會對財報申報期限的個別公告，所以寫「可能」，以官方公告為準。第 12 輪：卡片加「加權本益比（市值加權）」一行（`valuation.TWSE|TPEx.wpe`：`v` 今天值、`p` 一年位置 %、`lo`／`hi` 一年最低／最高、`cov` 計入市值占比 %、`t` [市值最大的計入股票, 占計入市值 %]）。加權本益比 = Σ 市值 ÷ Σ（市值 ÷ 官方本益比），市值 = 收盤 × `stocks.shares`（**目前股數**，歷史日期也用目前股數），只計本益比 > 0 的股票（不含虧損公司、不含 ETF）；窗口與位置定義同中位數。大型股影響大（上市台積電約占 43%），中位數反映一般股票；是本站計算，**不是證交所公布的數字**。
- 個股頁估值位置（第 9 輪，`stocks/{代號}.json` 的 `val`：`{d, pe|pb|dy: [位置 %, 一年最低, 一年最高]}`）：本益比、淨值比、殖利率指標卡加「一年位置 N%（最低～最高）」，窗口同上，只計入大於 0 的官方值（殖利率 0 = 不配息，不算位置）。今天值為空或 ≤ 0（虧損、無股利）、窗口內有效天數少於 120 天（新上市），或 90 天內股本變動（官方值可能尚未調整）時不顯示。估值說明（第 10 輪改寫）：本益比 = 股價 ÷ 近 4 季 EPS；獲利下降時本益比會升高，獲利大增時本益比（淨值比也可能）會落到一年低點（例如景氣循環股在獲利高峰），不代表股價便宜；有季報卡時加「請對照下方季報卡的近 4 季 EPS 與一年前比較」。淨值比卡也標「資料 MM/DD」（股本變動註記照舊只在本益比、殖利率卡）。第 12 輪：個股頁指標卡加「市值」（≥ 1 萬億顯示兆）與「週轉率」（`stocks/{代號}.json` 的 `mt`：`{d, mc 億元, to %}`，目前股數計算；沒有股數的股票沒有 `mt`，兩張卡顯示 `--`）。
- 個股頁河流圖（第 37 輪，「基本面」分頁一年位置說明之下、月營收／季報之前；`stocks/{代號}.json` 的 `band` = `{d, pe|pb: {s: [[起日, 值|null], …], k: [5 個倍數], n}}`）：和 `val` 同一個窗口與查詢。`s` 是「原始收盤 ÷ 官方本益比（淨值比）」反推的近 4 季 EPS（每股淨值）階梯，4 位有效數字；官方值空或 ≤ 0 是 `null` 段（畫面斷線），無成交日沿用前一段，和這一段相差超過 max(0.5%, 0.012 ÷ 官方值) 才開新段，超過 24 段不輸出；`k` = 窗口內官方值的第 10／25／50／75／90 百分位（最近序位法）；有效天數 < 120 不輸出該指標，90 天內股本變動不輸出 `band`。畫面是原始收盤＋5 條倍數線（不塗色），可切換本益比／淨值比，今天沒有本益比時預設淨值比；只描述股價和獲利（淨值）的關係，倍數用近一年資料算，不是股價的評價。
- 工具頁（第 38 輪）：三個工具的標籤縮短到 1024／375 寬一行放得下（折扣標籤「手續費折扣（折）」，「不打折 = 10」放在 placeholder），說明文字縮短、免責與規則出處用語保留；折扣驗證訊息改成和程式一致（大於 0、最多 10、小數最多 2 位）；非當沖、股數不是 1,000 的倍數且最低手續費 20 元時提示「零股多數券商每筆最低 1 元」，不自動改值；交易成本、複利結果表在 520px 以下整列換行。複利結果加逐年成長圖（純 SVG，第 0～n 年：期末金額實線、累計投入虛線，開股利時加另一種股利處理方式的點線對照；只畫線不塗色，顏色用 CSS 變數，數字都在圖下圖例，和摘要表同一格式）。
- 除權息試算（第 39 輪）：工具頁第 4 個分頁 `#/tools/dv`，算除權息參考價（上市除息捨去、上市有配股與上櫃四捨五入到 0.01，整數運算；和本站近一年官方參考價全部相同，`k = sc` 現金增資不適用）、除權息當天漲跌停、可領現金（元以下捨去）、配股與不足 1 股、二代健保補充保費（只算現金，2.11%、單次上限 1,000 萬元）、本次現金股利 ÷ 前收、成本殖利率。`?c=代號` 帶入最新收盤與最近一次股利、上次官方參考價、近一年現金股利合計；上市「權息」只有權值＋息值合計，不帶入現金與配股（第 295 輪起，和除權息預告對得上的用預告的數字）。個股「股利與填息」、ETF「配息與填息」卡標題列有「試算 →」連結（在 `renderStock` 加在卡片外，`divHTML` 輸出不變）。持有成本不帶入、換股票時清空。
- 除權除息預告（第 40 輪，資料表 `dividend_notices`）：上市取自證交所 `TWT48U`（除權除息預告表）、上櫃取自櫃買 OpenAPI `tpex_exright_prepost`，兩個來源都只有當下快照（不能回補）。`collect --catch-up` 抓除權息事件的那一次（每個新交易日一次）各抓 1 次，每晚多 2 個請求；`collect --date`、`events` 不抓。附屬查詢不重試、不標記主機，失敗只印 ⚠️，不算異常、不通知，該市場沿用上次快照。以（代號, 除權息日）為鍵，記第一次與最近一次看到的抓取日（`first_seen`、`last_seen`），不刪除；現金股利「待公告」存 NULL；無償配股率是每股（× 1,000 = 每千股配股）；認購價「尚未公告」「註4」存 NULL。只收 `stocks`、`etfs` 表已有的代號（ETN、受益證券不收）。預告有變不算新資料、不觸發匯出。個股 `stocks/{代號}.json`、ETF `etfp/{代號}.json` 加 `nx` = `[{d, t, c, s?, sr?, sp?}]`：只取各市場最近一次成功快照、除權息日在資料日之後的列（到了除權息日改看 `dv`／`ev`）；`c` = null 是待公告，`s` = 每千股配股、`sr`／`sp` = 現增配股率與認購價，只在大於 0 時出現；沒有預告時不輸出鍵。個股「股利與填息」、ETF「配息與填息」卡標題列下加一行「即將除息 MM/DD：…（預告，以公司／發行人公告為準）」；工具頁 `?c=` 有預告金額時帶入下一次預告股利（含現增、待公告、超過 8 位小數時照舊帶最近一次並提示），交易成本頁的「MM/DD 除權息，參考價另計」改用預告日。官方註明預告僅供參考，以公司公告為準。
- 平均成本（第 41 輪）：工具頁第 2 個分頁 `#/tools/ac`（交易成本之後），輸入多筆買入（預設 3 列、最多 10 列，可新增、刪除），算總股數、成交金額、買入手續費、總成本、平均成交價與平均成本（含手續費，整數運算四捨五入到 0.01），以及全部出售的損益兩平賣價（理論值，和從平均成本進位到升降單位起逐檔驗算的可成交值）；填了目前價格再算出售金額、出售手續費、證交稅、未實現損益與報酬率。股數不是 1,000 的倍數時拆成整股＋零股兩筆，各自套用最低手續費（整股、零股兩欄，零股預設 1 元）並各自捨去證交稅。折扣與整股最低手續費第一次打開時取交易成本頁的值，本頁修改不存；各列內容不存、不放進網址；`?c=代號` 帶入最新收盤當目前價格與商品別，換代號清空各列。不含部分出售、當沖、融資與除權息調整成本。窄螢幕（520px 以下）工具頁分頁列換成兩行。
- 持股（第 42 輪）：自選頁第 4 個欄位組「持股」（只有 ETF 時為「行情｜持股」），在編輯模式或各列「填入」輸入股數與平均成本（含買入手續費，最多 2 位小數），顯示收盤、市值、今日損益（股數 × 今日漲跌；無成交、ETF 除息日不計）、未實現損益與報酬率（以最新收盤全部出售試算，扣出售手續費與證交稅，同平均成本工具；手續費折扣與整股最低值取自交易成本頁，零股最低 1 元；證交稅股票 0.3%、名稱 -DR 結尾的存託憑證 0.1%、ETF 0.1%、代號 B 結尾的債券 ETF 停徵）及合計。持股只存在這個瀏覽器（`tw.hold`），不放進分享連結、網址與匯出檔；移出自選時一併刪除（復原前還在）。今日頁總覽第一個區塊「我的自選」小卡列前 5 檔與持股合計。個股頁的產業、產業鏈、概念股標籤點了跳泡泡圖並展開該族群；ETF 頁頭加近一年配息、配息率、最近除息、成交額卡，自選 ETF 表加配息三欄；ETF 今天除息時漲跌欄寫「除息」；本益比河流圖加一行 EPS 算法說明。
- 小項整理（第 44 輪）：工具頁「交易成本」預設改為「非當沖」（證交稅 0.3%；點「現股當沖」照舊 0.15%）；工具頁「除權息」帶入股利時，ETF 的提示寫「依發行人公告」；今日頁「我的自選」小卡的報酬率依正負上色；窄螢幕不在「預告」、「4週」「20日」與數字之間、「（百分點）」中間斷行，複利圖座標說明不剩單一「元」。收集：除權除息預告表的 NaN、Infinity 當作待公告；集保股權分散若全部代號都合計不符，改印 ⚠️ 並提示官方格式可能改變。
- 名詞說明（第 45 輪，`site/help.js`）：頂欄「?」與頁尾「名詞說明」進入 `#/help`，8 組 41 個名詞（資金流、價量與技術、信用交易、籌碼、基本面、股利、期貨、ETF），定義寫的是本站的算法，部分名詞附「看 X →」連到對應的排行或工具；`#/help/代號`（例如 `#/help/vr`、`#/help/credit`）捲到該名詞或分組並標示，代號不存在時回到 `#/help`。會隨法規改的數字（證交稅、二代健保）不寫進辭典，改連到工具頁。**改算法時要同步修改 `help.js` 的名詞文字**；`tests/test_iter45.py` 會比對名詞文字和 `docs/iterations/45/02-pm.md`，並把 KD、RSI、MACD、量比、券資比、大戶門檻、一年位置的數字和程式常數綁在一起。工具頁「除權息」的固定說明，ETF 寫「不足 1 股依發行人公告折付現金…實際以發行人發放為準」。
- ETF 近期表現（第 46 輪）：ETF 個股頁「走勢」分頁 K 線卡之後、配息卡之前加「近期表現（含息）」卡，區間同股票卡（5／20／60／120 日、今年以來、52 週，未滿時加「上市以來／上櫃以來」，從本站第一個成交日起算，不是發行價）；含息報酬用還原收盤：除息日依官方除息表（`etf_events`）的參考價 ÷ 除息前收盤調整之前的價格（等於配息在除息日以參考價再投入同一檔），上市 ETF 另把 `etf_gaps` 中不在除息表的日子（多為分割、合併）一起調整，上櫃不推測；上櫃 ETF 有「前一列有成交、官方漲跌空白、不在除息表」的一天，或還原後相鄰兩個成交日變動超過 ±30% 時不輸出（無法辨識分割）。上市、上櫃 ETF 一律對照加權指數（價格指數，不含股息，長區間的差距會偏向 ETF）；代號尾碼 B（債券）、L／R（槓桿／反向）、U（期貨）在卡片多一行提示。K 線、頁頭 52 週高低仍是原始價。`etfp/{代號}.json` 的 `epf` 格式同股票 `pf`（`[[區間, 基準日, 本檔 %, 加權 %, 差距]]`）；`latest.json` ETF 列加 `r20`、`r60`、`ry`、`rw`（含息 %，缺值不輸出），`etfs.ix` = 加權指數同期 `{"20", "60", "y", "w"}`。ETF 列表加「行情／表現」欄組（只在這次瀏覽記住；表現表：收盤、20 日、60 日、今年以來、52 週），排序加含息 20 日、60 日、今年以來、52 週。
- 即將除權息提醒（第 47 輪）：`latest.json` 頂層 `nx = {代號: [除權息日, 類型, 每股現金或 null]}`，取自第 40 輪的除權除息預告，每檔只放資料日之後的下一次（空的時候不輸出）。個股／ETF 頁頭在處置／注意標籤之後加「即將除息 12/03」標籤（連到除權息試算，滑過看金額）；自選頁在表格之後加「即將除權息」卡（股票與 ETF 都列，依除權息日排序；現金待公告寫「金額待公告」，現金增資的「權」不寫金額），有填持股時加「估計可領 N 元」= 持股股數 × 預告每股現金，用整數運算、元以下捨去，未扣二代健保補充保費與匯費，配股不估算（R60）；今日頁「我的自選」卡提示行加「即將除權息 N 檔」（算全部自選）。同輪小修：指數卡區間漲跌改寫起算日（「自 08/25 起」）；籌碼分頁「法人5日」卡加「自營 5 日」；期貨夜盤結束時間 = 開始日的隔一個日曆日 05:00（週五夜盤到週六，R61）；自選頁選「表現」時 ETF 表改為含息報酬（20 日、60 日、今年以來、52 週，算法同 ETF 列表「表現」，只有 ETF 時欄組為「行情｜表現｜持股」）；名詞說明加「含息報酬」、改「還原價」（8 組 42 個名詞）。
- 多檔報酬率比較（第 48 輪）：新頁 `#/compare/代號,代號/區間`（區間 `20`、`60`、`120`、`y` 今年以來、`w` 52 週，預設 `w`），最多 4 檔股票或 ETF 放在同一段期間比較，起點都是 0%。匯出新增 `site/data/ix.json = {"d": [交易日], "TAIEX": [加權收盤或 null]}`（`d` = 個股日線的完整交易日，約 5.7 KB），當作交易日曆與加權指數線。口徑（R62）：股票用還原價（`ev`），ETF 用含息還原（`dv`＋`gx` 推測調整，參考價 = 收盤 − 官方漲跌），和個股頁「近期表現」、ETF 頁「近期表現（含息）」同一區間的數字相同（顯示時剛好一半取偶數，同匯出）。起點（R63）同近期表現：N 日 = 往前第 N 個交易日、今年以來 = 前一年最後一個交易日、52 週 = 一年前那天（含）以前最後一個交易日；起點沒有成交用之前最後一個成交日。有一檔在起點還沒有成交時，全部（含加權指數）改從最晚那檔的第一個成交日起算並寫明（R64）；無成交的日子線持平，今天無成交寫「最後成交 M/D」（R65）。一律對照加權指數（價格指數，不含股息，R66）。表格依加入順序列區間報酬、最大跌幅（區間內從之前最高點往下的最大跌幅，滑過看日期）、年化波動（相鄰成交日漲跌幅的樣本標準差 × √250，少於 20 個日報酬不計算，R67），不排序、不列差距。網址正規化（R68）：轉大寫、去重、只留今天行情有的代號、最多 4 檔、區間不認得改 `w`，用 `replaceState` 不留瀏覽紀錄；入口是個股／ETF 頁近期表現卡標題列的「比較 →」，比較頁內可搜尋加入、從自選快速加入、按 × 移除。不含手續費、稅與二代健保補充保費。
- 第 49 輪小項：除權息試算「近一年現金股利 = YYYY/MM/DD 以後 N 次合計」起日寫出年份（口徑不變，仍是資料日往前 365 天、不含當天）。泡泡圖「點泡泡看成分股」卡（電腦版與手機「圖」模式）預設收起法人 1 日、5 日都顯示 `0億` 的股票（R72：以畫面上的字為準，`--` 不算），表尾寫「另有 N 檔…」，按「顯示」展開、「收合」收回，只在這次瀏覽記住；手機「清單」模式不變。個股頁頭代號整塊換行、374 寬以下名稱 17px，名稱不在中文字中間斷開。選股基本面加「{v} 天內將除息」（7／14／30 日曆天，預設 14），用 `latest.json` 的 `nx`（預告表的下一次）、相對選股資料日計算，只算「息」「權息」，只有「權」的不算（R71）；結果多「即將除息」欄（日期與「N 天後」，近的在前）。
- 第 50 輪收在漲停／跌停與主動 ETF 折溢價：匯出時依 R73 推算每檔股票今天是否收在漲停價、跌停價（本站推算：參考價 = 收盤 − 畫面上的漲跌，漲停價 = 參考價 × 1.1 依升降單位捨去、跌停價 = 參考價 × 0.9 依升降單位進位，升降單位看漲跌停價本身所在級距，用 Decimal 計算），`latest.json` 的 `stocks` 多 `lm`（1 = 收在漲停價、-1 = 收在跌停價，其他沒有這個鍵）；新上市前 5 個交易日（無漲跌幅限制）、今日無成交、漲跌空白都不標，只對股票、ETF 不標。所有股票表格的漲跌欄在百分比下面多一行小字「漲停」「跌停」，個股頁頭寫「收在漲停價」「收在跌停價」，選股價量組多「今日收在 {漲停價／跌停價}」（網址 `lm=1`、`lm=-1`），漲幅、跌幅排行說明多一句；匯出訊息多一行本站推算家數和官方家數，方便每晚對照。12 檔主動 ETF 持股頁「每單位淨值」卡多一行「MM/DD 收盤 X.XX，折價／溢價 Y.YY%」，`etfs/{代號}.json` 的 `sum` 多 `pc`（持股日收盤）、`pm`（收盤 ÷ 每單位淨值 − 1，%），持股日當天沒有收盤就不輸出。重大訊息資料集（D184）只做格式實測，記在 `docs/iterations/50/03-design.md`，沒有建表或收集。
- 第 51 輪證交所類股指數與加權報酬指數：每晚已在抓的 MI_INDEX（上市行情）回應裡有「價格指數(臺灣證券交易所)」「報酬指數(臺灣證券交易所)」兩張表，新表 `twse_index`（`setup-db` 建立；日期、`kind` P／R、官方列順序 `seq`、官方名稱、收盤、漲跌）存兩張表全部列，0 個新請求。寫入附掛在加權指數那一段（`prices.TWSE` 或 `index.TAIEX`，同一次收集只寫一次），找不到表、欄位不符、資料表不存在或寫入失敗都只印一行 ⚠️，個股行情與加權指數照常（R74、R80）；新表不在 `check` 的資料集表格裡（R87），第 81 輪起漏收時 `check` 另印一行 ⚠️。匯出：`site/data/ixr.json` = `{"d": 交易日（同 ix.json）, "TAIEXR": 發行量加權股價報酬指數收盤（沒有值為 null）}`，`latest.json` 多 `sx`（類股指數：`d`、5／20 日基準日 `b5`／`b20`、`r` = [名稱, 收盤, 漲跌, 漲跌%, 5 日%, 20 日%]，官方列順序；名稱以「類指數」結尾、排除電子工業等 5 個合併／綜合類別、能對到本站上市產業別的才列入，對不到時匯出訊息列出兩邊名稱）與 `ixr`（`d`、`pf` = 近期表現同一組基準日的加權報酬指數 %）。畫面：今日頁「法人資金」錢流卡之後多「類股指數」表（證交所，上市；點漲跌、5 日、20 日換排序，先顯示 10 列）；比較頁多一條點線「加權報酬指數（含息）」與表格一列，灰色虛線「加權指數（不含息）」不變；上市股票與所有 ETF 的近期表現表下多一行「加權報酬指數（含息）同期」，原表格與說明不變；上櫃股票不加。回補：`python3 -m twstock history --start 2025-10-30 --only index --force`（每天 1 次請求，會用官方值覆寫既有加權指數；被限流停下時改用 `--start 停下那天` 接續，不要從頭重跑，D202 起畫面會提示），回補前先 `backup`。缺值不拿前後日子補（R84）。
- 第 52 輪資產負債表：新表 `quarterly_balance`（`setup-db` 建立；資產總計、負債總計、歸屬母公司業主權益、權益總計（千元，季底時點）、每股參考淨值（元）；官方「--」存 NULL，不存業別），來源是公開資訊觀測站舊版「資產負債表彙總」`ajax_t163sb05`（參數同損益表）。收集附掛在季報（`collect_financials`）：兩個市場的損益表都寫完才抓兩個市場的資產負債表（季報收集期間每晚多 2 個請求），請求、解析或寫入失敗都只印一行 ⚠️，損益表照常；`check` 不變。`history --only financials` 也會一起抓（每季次 2 個請求）。回補：`python3 -m twstock history --start 2024-01-01 --only balance`（每個季別 × 市場 1 個請求，已有的略過；被限流停下時用同一個指令重跑），回補前先 `backup`；晚交或缺漏的公司用 `--start`／`--end` 縮到那一季再加 `--force`（例 `history --start 2026-07-01 --end 2026-09-30 --only balance --force`）。匯出：個股 JSON 多 `bs`（和 `fin` 同一季：`q`、一般業另有 `roe`／`roep`（近 4 季 ROE 與一年前）、算不出時的原因 `rn`（`c` 本季沒有權益、`a` 沒有一年前同季權益、`i` 近 4 季淨利不足、`e` 平均權益 ≤ 0）、`dr`／`drp`（負債比與去年同季），所有業別有 `bv`／`bvp`（每股參考淨值與去年同季））；`screen.json` 多 `roe`、`dr`（只有一般業）。ROE = 近 4 季歸屬母公司淨利 ÷（一年前同季底 + 本季底權益）÷ 2，母公司權益是「--」時用權益總計；負債比 = 負債總計 ÷ 資產總計。畫面：個股「基本面」季報卡原 6 格之下多一排「ROE（近 4 季）」「負債比」「每股淨值」，金融、保險等業別的 ROE、負債比寫「不適用」；選股「基本面」多 `ROE ≥ 15%`、`負債比 ≤ 50%`（門檻可換，只計一般業）。
- 第 53 輪重大訊息：新表 `material_news`（`setup-db` 建立；市場、代號、官方名稱、發言日、發言時間、主旨原文、符合條款、事實發生日、出表日期、首次看到日；**不存說明全文**，全部保留不刪），來源是證交所 OpenAPI `t187ap04_L`、櫃買 OpenAPI `mopsfin_t187ap04_O`（官方每次只提供一天的公告；依日期補抓見下一行）。`collect --catch-up` 的計畫鍵 `news`：表存在才排，兩個市場各自依最近一次成功的出表日期判斷（早於今天才抓，休市日、週末也抓，每次每市場最多 1 個請求），請求、解析或寫入失敗只印一行 ⚠️（不算異常、不通知），有新增的公告才算有新資料。`check` 多一行「重大訊息最後成功」，近 30 天漏收的交易日與太久沒有新發言日只標 ⚠️。匯出：個股 JSON 多 `mn`（收錄起日 `f`、近 30 天起日 `w`、漏收日 `x`、近 30 天的 `[發言日, 時:分, 主旨]`；該市場有資料就輸出，0 則是 `[]`），`latest.mn` 只放最新一個交易日發言日的全部主旨（休市日的發言只在個股卡）。畫面：個股「走勢」分頁最下方「重大訊息」卡（先列 10 則，可顯示全部），今日「總覽」最下方可收合清單（只看自選、文字篩選）；主旨照官方原文只跳脫 HTML（官方排版的換行在匯出時去掉，資料庫照存），不分類、不加註解；超過 14 天的漏收 `collect --catch-up` 無法補，要用 `history --only news`。
- 第 54 輪重大訊息補漏收：每天的 OpenAPI 收集不變；另以公開資訊觀測站 `t05st02`（`POST https://mops.twse.com.tw/mops/api/t05st02`，依日期查詢，上市、上櫃一起，不重試）補抓漏收的日子。`collect --catch-up` 的計畫鍵 `news_days`：近 14 個日曆日（不含今天；起點不早於 OpenAPI 最早收過的發言日）中，兩個市場的 OpenAPI 都沒收過、也還沒依日期查過的日子，每天 1 個請求、每次最多 14 個；昨天只在這次不抓 OpenAPI 時排；查過的日子記在 `collect_runs` 的 `undated.news_days`（交易日某市場 0 筆不記錄，下次再查）。只新增、不覆蓋：MERGE 沒有更新段，OpenAPI 寫入的條款、事實發生日、出表日期不變；補抓的列條款、事實發生日為 NULL，出表日期存查詢的日期；只收上市、上櫃（不收興櫃、公開發行與 DR），只寫查詢日當天的發言。第一次失敗就停，只印一行 ⚠️（不算異常、不通知）。收錄起日之前或超過 14 天的漏收用 `history --only news`（每個日曆日 1 個請求、不查今天、已收過的日子略過，`--force` 重查；不寫執行紀錄，完成後要再 `export`）。`check` 的重大訊息一行多「依日期補抓最後成功」，漏收提示改寫；個股卡、今日卡的收錄說明改成「7 天內沒收到的日子，本站下次收集時會依日期補抓」。
- 第 55 輪個股當沖比率：每晚收集上市 `TWTB4U`（`GET …/rwd/zh/dayTrading/TWTB4U`，`selectType=All`）與上櫃 `intraday/stat`（`POST …/www/zh-tw/intraday/stat`，`type=Daily`）的當沖明細與官方合計，股票寫 `day_trades`、ETF 寫 `etf_day_trades`、官方合計寫 `day_trade_market`（股、元；更新程式後要先執行一次 `setup-db`）。資料集鍵 `dt.TWSE`、`dt.TPEx` 併入每晚 catch-up 的依日期收集；官方 T 日、T+1 日的數字是參考值，T+2 日更新為最終數字，catch-up 的計畫鍵 `dt_fix` 重抓評估範圍內還不是最終版的日子（通常前 1、前 2 個交易日 × 2 市場），覆蓋整天（新版沒有的代號刪除，官方回 0 列時不動），重抓失敗只印一行 ⚠️（不算異常、不通知）。歷史用 `history --only dt` 回補（上市、上櫃各 1 個請求／天，寫入時已過 T+2 的日子直接標最終版）。`check` 多一行當沖最新日與還是參考值的日子。匯出：個股與 ETF 的 `dt`（最新當沖日的當沖占成交量、近 5 日與近 20 日的合計相除、近 20 個交易日的比例），`screen.json` 的 `dtr`、`dtr20`、`dtl`，`latest.json` 的官方比重。網站：籌碼分頁「當沖」段（卡片、20 日長條，縱軸固定 0～100%，不在當沖名單的日子寫「--」），排行「價量 › 當沖比率」（只列成交量 1,000 張以上的股票），選股「當沖比率 ≥ 40%」，今日總覽一行官方當沖占市場成交量，辭典「當沖比率」。比例只描述成交結構，不代表之後的走勢。
- 第 56 輪自選與選股的近期重大訊息：匯出時 `latest.json` 的股票列多一個 `mnr` = [最近發言日, 近 7 天則數]（近 7 天以本站最新一個交易日的發言日為終點，往前 6 個日曆天；含更正、補充；0 則不輸出；不新增資料表、不發外部請求）。網站：自選頁「近期新訊號、處置／注意、重大訊息」卡每檔一行「重大訊息 N 則（最近 M/D）」，今日頁「我的自選」小卡多「重大訊息 N 檔」，選股「基本面 › 近 1／3／7 天有重大訊息」與「重大訊息」欄。只顯示則數與日期，不分類；官方當天的公告隔天才收到，本站沒收到的日子不會算入。另外，最後一筆行情早於當沖資料日的股票、ETF（停止交易）不再輸出當沖段。
- 第 57 輪名詞說明補齊：`#/help` 加 6 個名詞：資金流組「類股指數」（`sx`）、價量與技術組「漲停、跌停」（`lm`）、基本面組「ROE、負債比、每股淨值」（`roe`）與「重大訊息」（`mn`）、ETF 組「折溢價」（`pm`）與「報酬指數」（`ixr`），共 8 組 49 個名詞、30 個連結（報酬指數沒有連結）。定義只寫本站的算法、資料來源與限制；漲跌停價的倍數與升降單位、重大訊息的天數、ROE 與負債比的分子分母、折溢價公式等關鍵字句由 `tests/test_iter57.py` 和匯出程式與各頁說明逐字比對，改算法時要同步修改 `help.js`。
- 第 58 輪收集穩健性：（1）`collect --catch-up` 在季報窗口內、這次沒有排季報、今天還沒成功收過季報也還沒補過資產負債表，而且本季有損益表、沒有資產負債表的公司至少 1 家時，單獨補抓兩個市場的資產負債表（成功時每天 2 個請求，收集輸出多一行「📑 資產負債表 …：有損益表、沒有資產負債表的公司 N 家，補抓上市、上櫃」）；補抓失敗算這次收集異常（❌ balance、通知），補抓成功就匯出；`collect --date` 不補，窗口結束後的缺口照舊用 `history --only balance`；附掛在季報的資產負債表失敗仍只印 ⚠️。（2）官方休市表改成「當年有官方資料、而且任一年度最近一次抓取未超過 30 天」就不重抓，12 月不再每次收集多 1 個請求；12 月官方只回下一年時印「ℹ️ 官方休市表已換成下一年，今年沿用已存的官方表」，不再印 ⚠️；第 15 輪說明的「下一年官方休市表要到 1 月才抓得到」已不成立（匯出端加「下一年 1/1」的規則不變）。（3）`check` 另列最近一個應有資料的交易日以來失敗的收集（見上方 `check` 說明）。不新增資料表、不改匯出格式與網站。
- 第 59 輪公司基本資料：新資料表 `company_profile`（要先執行 `setup-db`），每晚有新行情時沿用產業別、股數已經在抓的上市 `t187ap03_L`、上櫃 `mopsfin_t187ap03_O` 回應寫入（每晚新增 0 個請求），收集輸出多一行「🏢  公司基本資料：上市 N 家（出表 M/D）、上櫃 N 家（出表 M/D）；新增 N、內容更新 N 家」；寫入失敗或表不存在只印 ⚠️，產業別、股數照常更新。只存最新一份（全名、董事長、總經理、發言人、成立與上市（櫃）日期、實收資本額、面額、特別股等），已下市的保留最後一份，地址只存不顯示。匯出：`stocks/{代號}.json` 多一個 `co`；收在漲停／跌停的新上市判斷改用官方上市日期：上市日期當天或之後第一個交易日起算的新上市前 5 個交易日不標，本站在上市日期之前已有日線（轉換市場）或上市日期早於本站日線起點（停止交易後恢復）不算新上市，沒有上市日期時沿用本站日線；近期表現的起算列在本站第一個成交日不是上市日期之後第一個交易日時寫「本站資料」。網站：個股頁基本面分頁最上方一張「公司資料」卡，網址只連 http／https。
- 第 60 輪選股「上市（櫃）未滿 N 年」：匯出時 `screen.json` 多一欄 `ld`（官方上市、上櫃日期，取自第 59 輪的 `company_profile`；沒有資料時為 null；不新增資料表、不發外部請求、不改收集）。網站：選股「基本面 › 上市（櫃）未滿 1／2／3／5 年」與「上市櫃日期」欄（日期與「滿 N 年」，以選股資料日計算，算法同個股頁公司資料卡；按欄名排序時上市天數少的在前；不上漲跌色）。官方日期是目前所在市場的日期，轉換市場（例如櫃轉市）以轉換後的日期起算。另外，自選頁事件卡的「重大訊息 N 則（最近 M/D）」不在中間斷行。
- 第 61 輪當沖比率走勢：匯出時個股與 ETF 檔的 `dt` 多一個 `ra`（與 `prices.d` 對齊的每日當沖比率 %，2 位小數；不在當沖名單、沒有成交或官方還沒公布的日子為 null），匯出改讀全期當沖資料（不新增資料表、不發外部請求、不改收集）。網站：籌碼分頁「當沖」組的近 20 日長條改成跟「圖表區間」（20／60／120 日／全部）連動的柱狀圖，十字線和其他籌碼圖同一天，圖例顯示當天比例；縱軸固定 0～100%，柱用中性色。
- 第 62 輪 check 小補充：（1）季報那一行行尾接本季資產負債表家數，有損益表、沒有資產負債表的公司至少 1 家時寫出家數與處理方式（收集期間內 collect --catch-up 每天自動補抓；期間結束後可用 history --only balance --force 重抓該季）。（2）最近收集失敗另列「網站匯出」（有新資料、收集異常而且沒有匯出耗時的那次；之後有成功匯出時標「之後已成功」）與「資料缺口過大」（collect --catch-up 偵測到缺口時把起訖寫進收集紀錄，check 附上補抓指令）；兩種都只顯示，不算異常，回傳碼不變，結果行的失敗項數一併計入。（3）當沖一行之後加「公司基本資料」一行：上市、上櫃各自最新官方出表日期的家數，出表日期之後已過 3 個交易日以上加 ⚠️，不在最新官方表的公司另計。不新增資料表、不發外部請求、不改匯出格式與網站。
- 第 63 輪 ROE、負債比多季走勢：回補 2023 年第 4 季資產負債表（python3 -u -m twstock history --start 2023-10-01 --end 2023-12-31 --only balance，2 個請求），讓 2024 年第 4 季起的 ROE 都算得出來。匯出時個股檔多一個 `bt`（`roe`、`dr`、`bv` 三個陣列，和 `fin.q` 逐季對齊，算不出的季別為 null；金融、保險等業別只有 `bv`），`bs`、`screen.json`、`latest.json` 不變。網站：基本面分頁季報卡在 ROE、負債比、每股淨值 3 格之下加近 8 季柱狀，可切換 ROE（近 4 季）、負債比、每股淨值，柱一律灰色、只表示數值大小；金融、保險等業別只有每股淨值。不新增資料表、不改收集與 check。
- 第 64 輪自選頁小項：自選頁「表現」欄組最後加「重大訊息」，「基本面」欄組最後加「上市櫃日期」「重大訊息」（欄位與格式同選股頁，資料取自既有的 latest.json mnr 與 screen.json ld）；選股頁資料日那一行尾端加「重大訊息 發言日到 M/D」。不改匯出、不需重新 export。
- 第 65 輪比較頁小圖：多檔比較頁說明之下加「當沖占成交量」日線（依日期對應個股 JSON 的 dt.ra，跟上方期間切換，縱軸固定 0～100%）與「ROE／負債比」近 8 季季線（依季別對齊 bt 與 fin.q，可切換，金融、保險等業別與 ETF 沒有線並註明原因）。資料取自比較頁本來就讀的個股 JSON，不改匯出、不需重新 export。
- 第 66 輪網站小項整理：主動 ETF 相關說明與表頭的用詞改成「增持／減持」「用來增加持股」（今日頁小卡、主動 ETF 彙總、持股頁、個股頁主動 ETF 持有卡、選股說明），選股頁風險檢查按鈕的提示改成「不是買賣訊號」；個股頁頁首標籤列在產業（ETF）標籤之後加「暫停先賣後買 M/D」標籤（最新一天官方當沖名單有註記時才出現，日期 = 當沖資料日，點了到籌碼分頁）。資料取自既有個股 JSON 的 dt.ns，不改匯出、不需重新 export。
- 第 67 輪前端小項：今日頁上市、上櫃成交額卡的「停 N」（官方漲停、跌停家數）改成連結，點了到選股「今日收在漲停價（跌停價）＋只看上市（上櫃）」，選股是本站依參考價推算，和官方家數偶爾差 1 檔，0 檔不連結；ETF 列表與自選 ETF 的「表現」欄組，在「加權指數同期」之外加「加權報酬指數（含息）同期」（latest.json 的 ixr.pf，基準日和表格相同；當天沒有報酬指數時不顯示）。不改匯出、不需重新 export。
- 第 68 輪前端小項：各頁卡片標題旁加「名詞說明 →」，點了到名詞說明頁對應的名詞（今日頁總覽、法人資金、信用估值、期貨，泡泡圖，自選「即將除權息」，ETF 持股頁「每單位淨值」，個股頁走勢、籌碼、基本面各卡）；排行在成交額門檻選單右邊放目前排行的名詞連結（成交額排行沒有）；選股在條件下方列出已選條件用到的名詞。依卡片標題文字對照（app.js 的 HELP_H2、HELP_L、RANK_HELP、SCR_HELP），名詞說明頁本身不加。不改匯出、不需重新 export。
- 第 69 輪 check 小補充：（1）網站匯出失敗時，把例外訊息第一行（遮掉連線字串的帳號、密碼欄位與密碼原文，最多 120 字）存進收集紀錄 detail 的 export_error，check 的「最近收集失敗：網站匯出」那行在時間之後加「訊息：…」。（2）有新行情的收集把公司基本資料寫入結果存進 detail.undated.profile（成功：新增、內容更新家數；失敗：訊息），check 的公司基本資料那行行尾加「最後寫入成功 MM/DD HH:MM」，寫入失敗另列「最近收集失敗：公司基本資料寫入」。兩項都只顯示，不算異常，回傳碼不變，結果行的失敗項數一併計入；第 69 輪之前的紀錄沒有這兩個鍵，輸出不變。不新增或修改資料表、不發外部請求、不改匯出格式與網站。
- 第 70 輪前端小項：名詞說明頁補 4 個名詞（成交額、20 日均成交額；市值；上市（櫃）日期、年數；期貨法人未平倉），共 53 個；「報酬指數」補上 ETF 列表與自選的「表現」也用它當含息對照。「名詞說明 →」再加到：成交額排行；選股的成交額、20 日均成交額、市值、今日漲幅、上市（櫃）未滿 N 年；今日頁「處置／注意股」「重大訊息」（在可收合的標題列，點連結只換頁、不展開）、總覽當沖一行、法人資金「錢流去哪」與「…主動 ETF 一起買了什麼」、期貨「期貨法人未平倉」；主動 ETF 彙總；ETF 列表與自選 ETF「表現」說明行；個股頁公司資料、外資持股比率、報酬指數那一行（個股頁頭市值小卡不加）。第 68 輪的對照表不改，本輪另起一行補（app.js 的 Object.assign、HELP_L.push），可收合標題、含日期等動態字的標題與說明行由 helpMore（HELP_S、HELP_I、HELP_P）處理。不改匯出、不需重新 export。
- 第 71 輪前端小項：「名詞說明 →」再加到三個說明行：報酬率比較頁的點線說明（連到報酬指數）、個股基本面頁首的估值說明（連到一年位置）、季報卡的 ROE 說明（連到 ROE、負債比、每股淨值）；後兩個在「說明 ▾」的下一行。做法是 app.js 另起一行補 HELP_P 三個開頭，第 70 輪的 helpMore 與對照表的字不變，stock.js、compare.js、help.js 不改。不改匯出、不需重新 export。
- 第 72 輪前端小項：個股頁頭的 52 週高低（未滿一年為區間高低）、本益比、殖利率、市值、週轉率，和基本面分頁的本益比、股價淨值比、殖利率小卡，標題後加「名詞說明 →」（法人 5 日不加）；ETF 頁頭的 52 週高低也加。名詞說明「52 週高低」補一句：股票用還原價，ETF 個股頁的 52 週高低用原始價。第 70、71 輪另起一行補的名詞連結對照併回 app.js 各自的對照表，其他頁畫面不變。手機頁首關鍵數字約高 36 px。不改匯出、不需重新 export。
- 第 73 輪前端小項：名詞小辭典補「停資、停券」（信用交易組最後一條）與「股本變動」（基本面組本益比河流圖之後），共 55 條；選股勾「估值條件排除 90 天內股本變動」「排除停資停券」時，結果上方「名詞說明：」一行列出這兩個名詞（預設就會看到「股本變動」）。不改匯出、不需重新 export。
- 第 74 輪收集錯誤訊息整理：收集紀錄 detail.errors 改用和匯出失敗訊息相同的處理（只留第一行、遮掉連線字串的帳號、密碼欄位與密碼原文、最多 120 字）；終端機照舊印完整訊息，check 的顯示方式不變，第 74 輪之前的紀錄不改寫。不新增或修改資料表、不發外部請求、不改匯出格式與網站。
- 第 75 輪 ROE、負債比走勢延長到 12 季：回補 2023 全年季報（python3 -u -m twstock history --start 2023-01-01 --end 2023-12-31 --only financials，16 個請求，含同季資產負債表）與 2022 年第 4 季資產負債表（python3 -u -m twstock history --start 2022-10-01 --end 2023-12-31 --only balance，2 個請求）。匯出時個股檔的 `bt` 多一個季別陣列 `q`（最新一季往前 12 個季別中有資產負債表的各季），`roe`、`dr`、`bv` 改和 `bt.q` 逐季對齊、最多 12 季；`bs` 不變。多了 2023 年資料後，季報卡第一季的 EPS 年增算得出來，`screen.json` 的 EPS 創 N 季新高可往前比到 2023 年（選股 4、8 季門檻的結果不變）。網站：基本面分頁走勢柱電腦寬畫近 12 季、手機寬畫近 8 季；比較頁季線最多近 12 季。不新增資料表、不改收集與 check。
- 第 76 輪收集紀錄訊息整理（續）：收集紀錄 detail 裡抓取失敗那幾天的訊息（items 的 m）與官方休市表更新失敗的警告（warnings）也改用和 detail.errors 相同的處理（只留第一行、遮掉連線字串的帳號、密碼欄位與密碼原文、最多 120 字）；「無資料」等固定說明不變。check 的「最後一次收集的警告」之後是單行、最多 120 字；終端機與 Mac 通知照舊印完整訊息，第 76 輪之前的紀錄不改寫。不新增或修改資料表、不發外部請求、不改匯出格式與網站。
- 第 77 輪金融、保險等業別的 ROE：匯出時所有業別都計算近 4 季 ROE（公式和一般業相同），非一般業 42 檔的 `bs` 多 `roe`、`roep`（算不出時 `rn`）、`bt` 多 `roe`，`screen.json` 的 `roe` 從這一輪起也含這些公司，所以選股 ROE 條件的檔數會增加；負債比（`dr`、`drp`）仍只計一般業。網站：個股頁 ROE 格與走勢顯示數字，負債比格照舊寫「不適用」；比較頁可以並列 ROE 季線。保險業 2026 年起改用 IFRS 17 編製，2026 年各季 ROE 的一年前同季權益是改用前申報的數字，本站不調整。不新增或修改資料表、不發外部請求、不改收集與 check。
- 第 78 輪走勢柱左右滑動：基本面分頁的 ROE、負債比、每股淨值走勢柱不再依寬度少畫季數，最多都畫近 12 季；超過 8 季而且柱區不到 420 px 時，在柱區內左右滑動，打開時停在最新一季，頁面本身不會橫向捲動。柱上數字在 100 以上或 −100 以下時只寫整數（滑過文字與上方格子仍有小數）。只改網站的 js 與 css，不改匯出、資料表、收集與 check。
- 第 79 輪網站小項：單季 EPS 柱上數字在 100 以上或 −10 以下時只寫一位小數（滑過文字與上方格子仍是兩位，所以同一排可能同時有一位與兩位小數），畫面寬 344 px 以下時柱上字級 10 px。負債比不適用的小字改為「只計算一般業」，比較頁改為「不是一般業，不計算負債比」。網址 `#/stock/{代號}/mn` 開走勢分頁並停在重大訊息卡，網址隨即換成 `/k`，所以返回與重新整理不會再捲；自選頁事件卡的「重大訊息 N 則」與今日頁重大訊息清單都連到這裡，ETF 沒有這張卡，停在頁面上方。排行頁的「股本變動」、個股頁融資使用率的「停止融資、停止融券」連到名詞說明。只改網站，不改匯出、資料表、收集與 check。
- 第 80 輪類股指數走勢：今日頁「法人資金」分頁的類股指數表，點一列就在下面展開走勢（再點一次收起），實線是該類股、虛線是加權指數，兩條線起點都是 0%，可切 60 日（預設）、120 日、今年以來、52 週，都是不含股息的價格指數；起點、持平與四捨五入用比較頁的同一組函式。匯出時多一個檔 `site/data/sx.json` = `{d: 交易日, TAIEX: 加權指數收盤, s: {類股: 收盤}}`，三種陣列等長，類股名稱與順序同 `latest.json` 的 `sx`，某天沒有值存 null、不拿前後日子補；網頁點了類股才載入。起點那天沒有值時不畫圖，請使用者換期間；新類股從第一個有值的日子起算。資料取自既有的 `twse_index`，不新增或修改資料表、不發外部請求、不改收集與 check。
- 第 81 輪 check 顯示證交所指數漏收：`check` 範圍內已有加權指數、但 `twse_index` 的價格指數或報酬指數少於近 20 個有資料日中位數 80% 的日子，另印一行 ⚠️，寫出日期、列數與補抓指令；沒有漏收時不印，不算異常，回傳碼、通知與網站狀態不變。這種漏收 `collect --catch-up` 不會自動補，要照指令執行 `history … --only index --force`（會用官方值覆寫那幾天的加權指數，先 `backup`）再 `export`。補抓時仍印「MI_INDEX 找不到…表或欄位不符」表示官方改了表格，要改解析程式；官方一次減少兩成以上的指數時會提示約 10 個交易日，之後消失。不新增或修改資料表、不發外部請求、不改匯出格式與網站。
- 第 83 輪每股數字修正：公司配股、面額變更、彌補虧損減資後，新申報的累計 EPS 用新股數，資料庫裡以前各季還是舊股數；匯出時先把以前各季的累計 EPS 除以股數倍數再相減（資料庫不改）。倍數要「加權股數比（累計淨利 ÷ 累計 EPS 的前後季比）」和除權、減資、面額變更事件或季底股數比（權益 ÷ 每股淨值；同一季或下一季）吻合才用；面額變更 1.5 倍以上而 EPS 接近 0、捨入誤差太大的，改看季底股數比（第 226 輪）；特別股股利讓這個比跳得比配股還大時，等下一季財報，用季底股數比換算；現金增資、現金減資不換算。沒有把握、單季 EPS 又和單季淨利正負相反時，那一季與之前各季的 EPS 不顯示。stocks/{代號}.json 的 fin 多 adj = [[季別, 股數倍數；null = 不顯示], …]（舊到新，有才有這個鍵），季報卡寫一行說明；每股淨值沒有換算。官方本益比的 EPS 是近 4 季淨利 ÷ 目前發行股數，近一年有現金增資的公司，本站的近 4 季 EPS 會和它不同。官方殖利率把配股用面額折成股利：screen.json 多一欄 dyk（近 365 天股本變動 10% 以上 = 2、其他配股 = 1），2 不列入殖利率排行與「殖利率 ≥ N%」（關掉「估值條件排除 90 天內股本變動」時列出並標「股本變動」），1 標「含配股」。個股「股利與填息」加近一年現金股利合計（近 365 天，不含去年同一天），金額不齊或期間有股本變動時不算比率。不改資料表、不發外部請求。
- 第 84 輪網站小項：個股頁月營收「今年 vs 去年同期」表的年增是官方公布值，和（今年 − 去年）除以去年的絕對值算出的結果差 5 個百分點以上時標「官方」，表下寫一行說明（可能是公司重編了去年的營收；本站存的是當時公布的數字，沒有改）；累計用本站的兩年營收計算。今年沒有任何月份找得到去年同月時，標題寫「沒有去年同期資料，不計算累計」。掛牌未滿一年的 ETF，近一年配息與配息率小卡註明起始日與「未滿一年」（ETF 列表的欄位沒有註明）。今日頁「資金象限」標「近 5 日」；泡泡圖象限說明的輪動、觀望只描述流量變化；手機泡泡清單的日均差四捨五入後是 0 時寫「0.0」；主動 ETF 彙總的權重欄可以換行。
- 第 85 輪自選與持股：自選裡的代號若不在最新資料日的行情清單（`latest.json` 的股票與 ETF 都沒有；可能已停止買賣、下市或改代號），不再悄悄不顯示，改列在自選頁「沒有最新行情」卡（表格之後、即將除權息之前，順序同自選），每列有代號連結、已填的持股股數與「移除」（同編輯模式的 ✕，持股一起刪除，可按「復原」）；這些代號不進行情表、持股合計、分享連結與今日頁小卡，今日頁小卡最後一行寫「另有 N 檔沒有最新行情…」。網站不讀個股檔補名稱、不自動刪除、不自動對應新代號。持股欄組的「全部持股」合計行移到表格上方（只有股票或只有 ETF 時也顯示，有無成交、除息時註明不含幾檔；有持股的代號沒有最新行情時另寫「另有 N 檔持股…不在合計內」），表格下方那行刪除，各表的「合計」列保留；持股說明只露第一句，其餘收進「說明」，兩句提醒照舊。搜尋找不到時說明沒有最新行情的股票不在清單內，輸入像代號（4～6 碼英數）時加「試著開啟 … 的個股頁」連結。個股頁：清單沒有這檔且資料最後一天早於資料日時，頁首寫「沒有最新行情」（不算漲跌、不上色）與最後成交日，技術面訊號說明開頭寫「… 之後沒有行情，以下是當時的判讀」。`tw.watch`、`tw.hold` 格式不變，不新增 localStorage 鍵、不發請求、不改匯出。
- 第 86 輪待辦小項：程式印出的提示指令（check、collect、history、serve 的訊息、`--help` 的 usage、網站找不到資料時的提示）都寫 `python3 -m twstock`，Mac 沒有建立 `.venv` 時可以直接照打；本文件的指令仍照 `.venv` 寫 `python`。今日頁類股指數表可以用鍵盤操作：Tab 依序停在「漲跌」「5 日」「20 日」排序欄與各列類股，Enter 或空白鍵等同點一下（換排序、展開或收起走勢），重畫後焦點留在同一欄或同一列。個股頁月營收「今年 vs 去年」的說明只寫去年實際有資料的月份（例如「去年 12 月只有去年，供參考」；去年那幾個月都沒有資料時寫「沒有資料」），不再出現「12～12 月」。泡泡圖滑過的日均差絕對值小於 0.05 時寫 0.0（同手機清單）。`latest.json` 的 ETF 列多 `y1`（固定 1）：近一年有配息、且第一筆行情日晚於最後一筆往前 365 天（同個股頁的未滿一年規則）；ETF 列表與自選 ETF 表的配息率加第二行小字「未滿一年」。
- 第 87 輪金控保險月營收與網站小項：月營收在 OpenAPI 已換到當月、但上個月有營收的公司不在 OpenAPI（或營收空白）時，同一次再抓同月 mopsov CSV，只補這些公司（2026/11 實測 OpenAPI 少 7 家金控、保險，CSV 都有；每市場最多多 1 個請求，CSV 失敗時先寫 OpenAPI 的部分）；已收到前一月 98% 後，每月 11～15 日若還有「上個月有、這個月沒有」的公司，`collect --catch-up` 每天再收 1 次；`check` 在月營收已齊時多印一行「另有 N 家停在較舊月份（上個月有、這個月沒有）」（最多列 10 個代號，只提示，不改狀態與回傳碼）。個股頁月營收「今年 vs 去年」表加「月增」欄（官方值；手機寬度改在年增下方小字），累計列不寫月增。法人買賣金額不到 0.05 億時改寫「萬」（例如 +100萬、-400萬），四捨五入後是 0 才寫「0億」。今日頁類股指數表用鍵盤按「顯示全部／只顯示前 10」後焦點留在按鈕上，重畫時頁面不跟著位移。不新增或修改資料表。
- 第 88 輪選股與頁頭小項：選股「價量」組最前面加「收盤 ≥ N 元」「收盤 ≤ N 元」（今日收盤，今日無成交用最後成交日；兩個一起勾就是股價區間），「法人」組最後加「外資持股比率 ≥ 10／30／50%」「持股超過 1,000 張比率 ≥ 50／70／90%」，結果表多「外資持股」「超過千張」兩欄。匯出：`screen.json` 多 `fh`（該市場最新外資持股日的外資及陸資持股比率 %，官方值）、`kh`（最新股權分散週持股超過 1,000 張的股數占比 %，同個股 `sh.k`），那天／那週沒有該檔為 null（不用較舊的值）；頭多 `fhd`（各市場外資持股日）、`shd`（股權分散週），選股頁資料日一行列出；`latest.json` 多 `nd`（下一交易日，依休市表，表未涵蓋的日期只跳過週末）。個股頁頭開高低收一行最後加「下一交易日 M/D 漲停 X　跌停 Y」（參考價 = 今日收盤，±10% 後漲停捨去、跌停進位到各自級距的升降單位，同工具頁）；下一交易日有除權息預告時改寫「除權息，參考價另計」；ETF、沒有最新行情、今日無成交不顯示；新上市（櫃）第 1～5 個交易日寫「上市（櫃）第 N 個交易日　前 5 個交易日沒有漲跌幅限制」，第 5 個交易日收盤後才顯示漲跌停。河流圖下方句子的 EPS 改用十字線讀數同一個值，等號改「≈」；沒有最新行情的股票頁頭「法人5日」「52週高／低」小字改寫「沒有最新行情」。不新增或修改資料表。
- 第 90 輪歷年股利：個股頁「基本面」分頁「股利與填息」卡下方加「歷年股利」卡，ETF 頁「配息與填息」卡下方加「歷年配息」卡。依除權息日（ETF 除息日）的年份逐年列現金股利（配息）合計、配股每千股、次數（除息與除權息；純配股的除權、只有現金增資的除權不算次數，後者也不列），從第一個有紀錄的年列到資料日年份（沒有紀錄寫 0 次，今年標「至 M/D」），新到舊，預設 5 年，超過時按「顯示全部 N 年」；連續年數從資料日年份往回數（今年還沒有就從去年），2 年以上才寫，一定帶起始年。上市除權息那一年現金寫「--」（官方表只有權值＋息值，滑過可看）、配股寫「有」（第 295 輪起，和除權息預告對得上的用預告的數字）；不算殖利率、發放率，不推論股利所屬年度。匯出：`stocks/{代號}.json`、`etfp/{代號}.json` 加 `dvy` = `{f, y}`：`f` 本站除權息資料起日（`price_events` 最小日期），`y` = [[年, 現金, 配股每千股（null = 上市有配股）, 次數(, 權值＋息值：現金 null 時)], …]（舊到新；沒有紀錄不輸出）；不進 `latest.json`、`screen.json`。ETF 的 `dv`（配息與填息）只列日線起點之後的除息，之前的只進 `dvy`。除權息事件從 2021-01 起回補（`events` 每半年一段，共 10 段 40 次請求）；已下市、改代號的公司不收錄。不新增或修改資料表。
- 第 91 輪新上市承銷價：個股頁「基本面」分頁公司資料卡在上市（櫃）日期下一列加「承銷價」（上市）或「首日參考價」（上櫃），附最後成交日收盤與相對 %，只在上市（櫃）未滿 1 年時顯示；期間有除權息或減資時加註「收盤未調整」。上市的承銷價來自證交所 OpenAPI `/v1/company/newlisting`（新表 `new_listing`，只收有上市日期、代號在 `stocks` 的列），只用上市日期和公司基本資料相同、備註不含「轉」（櫃轉市、轉投控）的那筆；上櫃的首日參考價 = 本站第一筆日線（必須就是官方上櫃日）的收盤 − 漲跌，不存表。每次有寫入日線的收集在產業別之後多 1 個請求，失敗只印 ⚠️、不算異常；也可單獨執行 `python3 -m twstock newlisting`。`check` 加「最近上市公司（承銷價）」一行（只顯示，不算異常）。匯出：`stocks/{代號}.json` 的 `co` 加 `ip` = `{p, d, c, x}`；不進 `latest.json`、`screen.json`。第一次使用前先 `backup`、`setup-db`。
- 第 92 輪選股「連續有現金股利 ≥ N 年」與上櫃首日參考價遇休市：選股「基本面」在「近一年有現金配息」之後加「連續有現金股利 ≥ 3／5 年」（預設 3）與「連續現金股利」欄（「N 年」，不上漲跌色）。年數和個股頁「歷年股利」卡同一算法：依除權息日歸年，從資料日年份往回數每年都有除息或除權息的年數（今年還沒有就從去年數起），上市除權息那一年也算、純配股不算；本站除權息資料自 2021 年起，所以年數最多數到 2021 年。匯出：`screen.json` 多一欄 `dvs`（沒有 `dvy` 的股票為 null，不符合條件）。上櫃首日參考價的條件改成「第一筆日線不早於官方上櫃日，而且兩者之間（不含第一筆那天）沒有交易日」，交易日依匯出用的休市日（官方休市、臨時休市）判斷，所以上櫃日遇到颱風臨時休市的 6898、6938 也會顯示。不新增資料表、不改收集與 check、不發外部請求。
- 第 93 輪新上市（櫃）月營收補收：月營收在 OpenAPI 已是當月時，除了上個月有、這個月沒有的公司，該月結束後才加入本站（`stocks.created_at` 在次月 1 日 00:00 之後，資料庫時間是 UTC）、這個月還沒有的代號也再抓同月 mopsov CSV 補；OpenAPI 只列申報時已上市（櫃）的公司，CSV 依抓取當下的上市（櫃）名單產生（2026-12-19 實測上市 2026/09 的 CSV 有 10 月才上市的 7710、6467 與 12 月才上市的 8058）。只在有新代號時每市場多 1 個請求；上市（櫃）前就有、長期沒有營收的代號（例如存託憑證）不算。舊月份照舊整份 CSV。轉市場的公司（5236、8908）在抓取當下所屬市場的 CSV 裡，回補舊月份時照目前市場就補得到，不另外比對另一市場。新上市（櫃）的公司掛牌當時的最新月份，`collect --catch-up` 在該月已收齊後不會再排，要手動跑 `python -m twstock revenue --year Y --month M`。不新增或修改資料表。
- 第 94 輪網站小項：收錄持股的主動 ETF（`latest.json` `holdings` 的代號）個股頁頁首加「每單位淨值」卡，前端讀持股頁同一個 `data/etfs/{代號}.json` 的 `sum`，寫持股日的收盤與折價／溢價（跨境 ETF 的持股日比資料日早一個交易日），讀不到或淨值不是正數就不顯示，不改匯出；其他 ETF 與股票沒有這張卡。名詞說明頁補「承銷價、首日參考價」（基本面組）與「除權息年度、連續有現金股利年數」（股利組），共 57 條；「折溢價」改為顯示在持股頁與個股頁頂端。月營收表的「億」小數位改依四捨五入後的值（≥ 100 億 0 位、≥ 1.0 億 1 位、其餘 2 位），99,500～99,999 千元顯示「1.0」不再是「1.00」。
- 第 95 輪網站小項：月營收表與累計句的「億」，負數改用絕對值決定小數位、和正數同一套（-13.28 億寫「-13.3」、-120.96 億寫「-121」）；營收 0 寫「0」，0 < |值| < 500 千元寫「< 0.01」（負數「> -0.01」），不再顯示「0.00」；月營收圖的懸停數字不改。條件選股勾「連續有現金股利」時，條件下方的「名詞說明：」列出「除權息年度、連續有現金股利年數」連結。不改匯出。
- 第 97 輪網站說明文字：個股頁股利與填息卡的「以收盤計算 X%」後補括號「（近 365 天現金股利 ÷ 最新收盤；上方「殖利率」是官方值，用去年的股利）」，期間有配股或股本變動、沒有收盤、官方表沒有拆開現金與配股時不加；歷年股利（ETF 歷年配息）卡的說明全文補一句：金額照官方每股（每單位）金額，每次四捨五入到小數 4 位後相加；月營收「今年 vs 去年」與「近 36 個月」的說明補一句去年同月很小、負數、0 時的年增。只改網站文字，不改匯出。
- 第 98 輪名詞說明文字：個股頁股利與填息卡括號裡的官方殖利率改寫「用最近一個股利所屬年度的股利」（原「用去年的股利」）；名詞說明「殖利率」括號同樣改寫，並補一句股利卡「以收盤計算」是近 365 天的現金股利 ÷ 最新收盤、算法不同；「營收年增、毛利率、淨利率」補兩句：去年同月是負數時官方以去年的絕對值當分母、公司重編去年營收時官方年增用重編後的數字。只改網站文字，不改匯出。
- 第 99 輪搜尋與月營收：匯出在 `latest.json` 加 `gone`（本次匯出有個股頁、但最新一天沒有行情的股票，每檔名稱、產業、最後成交日；ETF 不列），上方搜尋框用代號或名稱找得到這些股票，排在股票、ETF 之後（合計仍最多 12 筆），右側寫「最後成交 YYYY-MM-DD」，沒有自選星號；找不到時改寫「本站沒有留存資料的代號不在清單內」，拿掉「試著開啟 XXXX 的個股頁」連結。2025 年月營收缺的 7 格用一次性白名單腳本依官方 CSV 回補（不用 `revenue` 指令，腳本不進專案），官方沒有的格（例如 2236 2025/03）不補，逐格結果見 `docs/iterations/99/04-dev.md`。
- 第 101 輪自選與 ETF 舊檔：自選頁「沒有最新行情」卡在代號後面補名稱（來自 `latest.json` 的 `gone`；不在 `gone` 的代號照舊只寫代號），從這張卡按「移除」後的「已從自選移除」也寫名稱；個股頁沒有最新行情、又不在自選裡的股票不顯示「☆ 加入自選」按鈕（和搜尋的沒有最新行情列一致），已在自選裡的照舊顯示「★ 已加入自選」，可以從這裡取消。匯出寫完 ETF 個股檔後，刪掉 `site/data/etfp/` 裡這次沒有寫、檔名是 ETF 代號（4～6 位數字，後面最多 1 個大寫英文字母）的 `.json` 舊檔（ETF 下市或最新一天沒有資料列時留下的），匯出訊息「ETF 個股」那行後面列出清掉的代號；這次一檔 ETF 都沒寫、或舊檔超過 20 檔時不刪，只在同一行印 ⚠️。只看 `etfp/` 這一層，不動 `stocks/`、`etfs/` 與其他檔案。
- 第 104 輪搜尋：搜尋框、ETF 列表篩選框與重大訊息篩選框比對前先統一寫法（全形轉半形、小寫、臺＝台、去空白與結尾 `.TW`／`.TWO`）；名稱完全相同且只有一檔時按 Enter 直接進入；股票與 ETF（最多 12 筆）之後列出名稱符合的族群與名詞各最多 3 筆。
- 第 105 輪個股頁近況：法人、投信連買訊號在連買停止後保留標籤並加「已中斷」（個股頁、自選頁、新訊號頁一致）；籌碼、基本面分頁列下方有卡片跳轉列；近 7 天有重大訊息時頁首顯示則數並連到該卡；今日頁說明當天公告官方隔天才提供。
- 第 106 輪主動 ETF 在買什麼：持股頁上方加「持股異動」，列出和前一個持股日相比的新進、增持、減持、出清，增持、減持附張數變化幅度，並和單位數 1 日變化對照，看得出是不是跟著申購、贖回增減；權重未滿 0.005% 而且 1 日、5 日都沒有增減的持股收成一行，可展開，持股檔數仍是官方數字；手機六張小卡改兩欄；彙總頁的參與 ETF 加短名，持股日依日期歸組。
- 第 107 輪比較 ETF 更容易：ETF 列表、自選頁、工具頁各加「比較 →」（自選頁帶入前 4 檔，股票與 ETF 各一個；工具頁帶入目前這一檔）；比較表多「配息率」與「最近除息」兩欄，不跟期間切換，ETF 的數字同 ETF 列表，股票是近一年現金股利 ÷ 最新收盤（同個股頁股利卡的「以收盤計算」，不是官方殖利率），有股本變動或官方沒拆開現金與配股時不計算；比較頁的輸入框和頂端搜尋用同一套寫法（臺／台、全形、.TW）。只改網站，不用重新匯出。
- 第 108 輪手機自選與選股：手機的自選資金表把「法人1日／5日」移到漲跌後面，不用往右捲；自選頁的表格右邊還有欄位時，右緣淡出，捲到底就恢復；電腦版欄序不變。選股的條件面板上方加「篩選條件名稱」與「只看已勾選」，可用條件名稱、分組（例如「信用」）或選項文字（例如「漲停價」）找，只影響顯示，不改已選的條件。只改網站，不用重新匯出。
- 第 109 輪網路慢或中斷時：較慢回來的舊頁面不會蓋掉後來打開的頁面；超過 0.2 秒才顯示「載入中…」；讀取失敗分成「連線失敗」「資料暫時讀不到」與「找不到這檔」，前兩種可按「重新載入」；選股資料讀不到時 32 個排行照列，選到需要它的排行會說明，換頁再讀一次；圖表程式庫改成不擋網站啟動，圖表晚到時先看文字與表格。
- 第 110 輪即將除權息：今日頁總覽在處置／注意股前面加「即將除權息」卡（預設收合），列出全市場已公告的除權息預告（`latest.json` 的 `nx`，股票與 ETF），依日期分組，可切換全部、股票、ETF，自選的標 ★；每檔可點進個股頁與除權息試算。日期、類型、金額和自選頁、個股頁相同，還沒公布金額寫「金額待公告」；除權息日已過的不列，沒有預告時不顯示這張卡。排行「近期除息」的說明加上連結。
- 第 111 輪看族群：泡泡圖頁在桌機也有「圖｜清單」切換（桌機預設圖、手機預設清單，只在這次瀏覽記住）；從今日頁、個股頁、搜尋指定族群進來時捲到成分股。類股指數表收合時依目前排序列出最高 5 個與最低 5 個，中間寫另有幾個（沒有數字的不列入這 10 個；有數字的不到 11 個時照舊列前 10）。泡泡圖與清單寫明漲跌的加權方式（第 139 輪起改為市值加權）。
- 第 112 輪獲利三率走勢：個股頁「季報」卡的近 8 季 EPS 柱圖加切換「EPS｜毛利率｜營益率｜稅後淨利率」，三率都是單季數字，和上方各格同一份資料；灰柱從 0 起算，負值往下畫，缺資料寫「--」，超過 ±999% 時柱上寫「>999」「<-999」。沒有任何數字的選項不列（證券、保險只有營益率；金控、銀行、其他業沒有切換）。選擇會記住，換到沒有該選項的股票先顯示 EPS。只改網站，不用重新匯出。
- 第 113 輪鍵盤操作與開新分頁：可點的股票、ETF、族群列可用鍵盤操作，每張表只佔一個 Tab 停靠點，進去後用上下鍵換列、Enter 開啟；按住 Cmd／Ctrl 點擊、Cmd／Ctrl＋Enter 或中鍵在新分頁開啟股票與 ETF（族群列沒有自己的網址，不開新分頁；自選編輯模式不作用）。切換鈕與主選單標示目前選取的項目給報讀器。比較頁按 Enter 加入後焦點回到輸入框（觸控裝置不聚焦），選股改條件後焦點留在原條件。泡泡圖點了泡泡再切清單，展開同一個族群。
- 第 114 輪自選與持股不會默默不見：同時開兩個分頁時，加入、移除、拖曳、復原、填持股都以瀏覽器裡最新的內容為準，不會蓋掉另一個分頁剛改的；另一個分頁改了自選或持股，今日總覽與自選頁會自動更新，編輯或輸入中先不動，按「完成」後再更新。個股頁與搜尋清單按 ★ 移除時，這檔有填持股就先問「會一起刪除持股 N 股與平均成本」，按「移除」才刪；沒有持股的照舊。自選頁「✕」後的「復原」會把持股一起放回。儲存的格式不變，換裝置仍不會同步。只改網站，不用重新匯出。
- 第 115 輪試算稅率與持股：從個股、ETF 頁或除權息清單按「試算」時，證交稅種類和自選頁持股表用同一個判斷（股票 0.3%、ETF 0.1%、代號 B 結尾的債券 ETF 停徵、名稱 -DR 結尾的存託憑證 0.1%，存託憑證的升降單位同股票）。填過持股的股票或 ETF，個股頁頁首多一行股數、平均成本與未實現損益（和持股表同一個數字）；除權息試算帶入股數與成本，平均成本第 1 筆帶入持股（成本已含買入手續費，不再加計）。沒有填持股的畫面不變；持股仍只存在瀏覽器，不進網址。月營收只有 1 月時寫「1 月累計」。只改網站，不用重新匯出。
- 第 116 輪資料沒回應時能恢復：讀資料時連續 20 秒沒有收到任何內容，就中斷並顯示「連線失敗，請檢查網路」與「重新載入」；每收到一段會重新計時，檔案大、網路慢但一直有在傳時不會中斷。離開再點回來會重新讀，不等上次沒完成的那一次。比較頁有一檔讀不到時先略過，照常比較其他檔，並寫出是哪一檔，可以移除或重新載入；全部讀不到才整頁顯示失敗。`ix.json` 讀不到時也有「重新載入」。已選的都是 ETF（或都是股票）時，自選快捷鈕把同類的排在前面；移除鈕加大。只改網站，不用重新匯出。
- 第 117 輪手機看持股：手機（寬 720 以下）的持股表把今日損益、未實現損益、報酬率放到名稱後面；按「編輯」時、還沒填持股的表維持原欄序，桌機不變。今日頁「我的自選」的事件分成兩個連結，點「近期新訊號、處置／注意、重大訊息」捲到事件卡，點「即將除權息」捲到即將除權息卡。從自選頁點進個股頁時，最上面多一列「‹ 上一檔　自選 3／11　下一檔 ›」，順序同自選頁、保留目前分頁，返回一次就回到自選頁；從其他地方進個股頁的畫面不變。只改網站，不用重新匯出。
- 第 118 輪自選與持股的備份／匯入：自選頁按「備份／匯入」，複製一段文字（代號、名稱、股數、平均成本，中間是 Tab），到另一台裝置或另一個網址的自選頁貼上；也可以貼試算表的這四欄。貼上後先列出會加入、會更新（舊值 → 新值）與看不懂的行，按「匯入」才寫入。只加入與更新，不會刪除原有的自選與持股；內容相同的不算更新。這段文字含有持股，不進網址、不送出；「分享清單」的連結仍只有代號。只改網站，不用重新匯出。
- 第 119 輪手機、平板看說明：個股頁首的標籤下方直接寫處置的期間、措施、原因，以及注意的公布日與原因（官方原文），超過兩行先收合，按「展開」看完整內容；沒有處置、注意的股票頁首不變。用手指點有滑鼠提示的文字（例如表格裡的「注」「股本變動」「未滿一年」、比較頁的最大跌幅），旁邊會顯示同一段說明，再點一下、捲動或換頁就收起；點在表格列裡的這些字不會進個股頁，點列的其他地方照舊，滑鼠操作不變。寬 721～1020 時，泡泡圖成分股、期貨法人未平倉、月營收與季報改成一欄，最後一欄不再被切掉。移除有持股的自選時，確認列可以按 Esc 取消。只改網站，不用重新匯出。
- 第 120 輪主動 ETF 持股變化：持股頁的表加「20 日增減」（和 1 日、5 日同一個算法：數持股日，基準日沒有持有以 0 計，不夠 20 個持股日寫「--」）與近 60 個持股日的持有數量小圖（由 0 畫起，沒有持有畫在 0，滑過或用手指點可看起訖、最多、最少），也可以依 20 日增減排序；手機不顯示「1 日權重變化」，依它排序時才出現。數量沒有還原股票分割、配股。從個股頁「主動 ETF 持有」點 ETF，會捲到那一檔並標示。
- 第 121 輪同族群比較與逐檔看：泡泡圖頁的成分股表（圖與清單都有）可切換「資金｜表現｜基本面」，欄位、說明與自選頁相同，另列成交額；表現、基本面預設依成交額排序，點欄名換欄、再點換方向，排序的欄移到名稱後面；欄位與排序只在這次瀏覽記住。從個股頁進來或返回時標示剛看的那一檔。從選股、排行、新訊號、族群成分股點進個股頁時，最上面也有「‹ 上一檔　排行 3／50　下一檔 ›」，順序與檔數就是離開時畫面上列出的（選股最多 100 檔、排行 50 檔，收合的列不算），返回一次回到原頁，位置、排序、篩選都在；重新整理後不顯示。常用排行、選股預設、「加入自選」標示目前是否選取給報讀器。只改網站，不用重新匯出。
- 第 122 輪搜尋框：常見的說法也找得到名詞或工具頁（例如「配息率」列出「殖利率」、「證交稅」列出「交易成本」），排在名稱符合的後面，名詞與工具合計最多 3 筆，股票、ETF、族群的結果與順序不變。名詞說明加「新訊號與面向」「市場寬度」「最大跌幅、年化波動」，共 60 條；今日頁市場寬度卡的「名詞說明 →」改連到新的那一條。搜尋框空白時點一下（或按 ↓）列出最近看過的 8 檔，可按「清除」；只存在這個瀏覽器（`tw.seen`），不會送出、不放進網址，也不在自選的備份文字裡。平板的搜尋清單至少 360px 寬，看得到名稱。畫面還在捲動時就點股票或返回，新的一頁不會再停在上一頁的位置，上一檔／下一檔也會出現。不改匯出。
- 第 123 輪債券 ETF 證交稅：立法院 2026/12/22 三讀，停徵由 2026/12/31 延到 2036/12/31；主動式債券 ETF（代號 D 結尾）在 2026/12/31 以前照 0.1%，2027/1/1 起停徵；代號 C 結尾（債券 ETF 加掛外幣，00687C）同債券 ETF。試算、自選頁持股表、個股頁首同一個判斷（`holdKind`），日期到了自己換
- 第 124 輪 ETF 還原價：ETF 個股頁「走勢」分頁加「還原／原始」（和股票共用同一個選擇，預設還原），K 線、均線、MACD、週 K、月 K 跟著切換，頁首 52 週高低一律用還原價。還原 = 官方除息＋推測的價格調整，和報酬率比較頁同一套算法；分割、合併過的寫出日期與換算前後的收盤。成交量、融資融券、借券的張數不換算；上櫃 ETF 的分割無法辨識。本檔其他段落寫 ETF 的 K 線、52 週高低用原始價的地方，以這一行為準。
- 第 125 輪歷年股利換算：分割、面額變更之前的現金股利（配息）除以之後各次倍數的乘積，換成目前的每股（單位），卡片上方寫出日期與倍數，展開或滑過金額看原金額。倍數來自官方面額變更、上櫃與上市 ETF 日線推測的調整（參考價 ÷ 前收 < 0.7，ETF 另含 > 1.4；標「推測」），0050 在 2025-06-18 的 1 變 4 早於日線起點，寫成常數 `ETF_SPLITS`。匯出：`dvy` 多 `k`（變更日、倍數、是否推測）與 `o`（原金額），只有換算過的檔才有；`etfp` 的 `dv` 在分割前的列多 `m`（倍數），ETF 列表的近一年配息用 `c ÷ m` 合計。「股利與填息」「配息與填息」、還原價、除權息試算照舊用原金額；配股每千股、減資不換算；上櫃在日線起點以前的面額變更沒有資料，無法換算。
- 第 126 輪月營收跨年：個股頁月營收「今年 vs 去年」的表格全年都列最近 12 個月（年月、營收、去年同期、月增、年增；第一筆資料之前的月份不列，中間缺的月份寫「--」），最後一列「N 年累計」只算最新資料那一年，並寫出月份範圍；圖不變。選股、排行、自選的營收月份和資料日不同年時寫「2026/11」，同年仍寫「11 月」；新訊號標籤的營收月份和旁邊的日期不同年時也這樣寫。只改網站，不改匯出。
- 第 127 輪外幣 ETF 與持股小修：外幣計價的 ETF（依代號 K 或 C 結尾判斷，資料沒有幣別欄位；目前 00625K、00636K、00643K、00657K、00668K、00687C 共 6 檔）在自選頁持股表標「外幣」，照列但不併入合計（沒有匯率資料，不換算），手續費不套新台幣的最低金額；個股頁首、今日頁自選、試算頁也註明。試算打開本站沒有價格的代號時，不再留著上一檔的價格、種類與股利；平均成本的說明改為「第 1 筆是帶入的持股」；自選頁打開「備份／匯入」時，填到一半的持股不會清掉。只改網站，不需重新 export
- 第 128 輪重大訊息回看 14 天：`collect --catch-up` 依日期補抓的範圍由近 7 天改為近 14 個日曆日，農曆年這類長假後再收集也補得到假期前後的公告；平常每晚的請求數不變，隔越多天沒收集就多幾個請求（每次最多 14 個）。畫面說明與 `check` 的文字一起改
- 第 129 輪泡泡圖文字：每顆泡泡都盡量寫出完整名稱。寫得進泡泡、又沒被別顆蓋到的寫在裡面，其餘移到旁邊空白處，用細線連到那顆泡泡露出來的邊（線尾是黑點表示整顆被別顆蓋住）；金額有空位才寫，名稱優先。文字互不重疊、不壓到別顆泡泡與象限字；點文字等同點那顆泡泡。擠不下的不寫，圖下方寫有幾顆，可點泡泡或切「清單」看（多半在手機）。回放時文字和引線跟著泡泡移動，每天停留時間由 0.6 秒改為 0.9 秒；視窗縮放後位置重算。泡泡的位置、大小、顏色不變。只改網站，不需重新 export
- 第 130 輪股利單位：讀到個檔時（`loadStock`）把分割、面額變更前的現金股利換成目前的每股（單位），除權息試算、「股利與填息」表與近一年合計、比較頁配息率用同一個數字，原金額寫在說明與提示；除權息前收盤維持當時的價格並標「變更前」。有配股、減資時照舊不計算比率。個股頁殖利率依選股頁的條件標「股本變動」或「含配股」，官方數字不改
- 第 131 輪估值單位：參考價變動 20% 以上的除權、減資、面額變更，官方本益比、淨值比常要等下一季財報才換算（也有提早換算的）。匯出時用「收盤 ÷ 官方值」跳動的日期找出和股價單位不同的日子，不列入個股頁的一年位置、範圍與河流圖（線斷開），選股的淨值比位置用同一個數字；個股檔的 `vu` 記這些日期，頁面會寫出來。官方數字、殖利率與市場中位數不改
- 第 132 輪持股換算提醒：近一年有分割、面額變更或大比例配股（參考價不到前收的 0.7 倍）的股票與 ETF，持股成本高於換算後近一年最高價（合併是低於最低價，留 5% 給手續費）時，自選頁持股表上方、今日頁、個股頁首提醒股數與成本可能還沒換算，並寫出換算後的數字與「合計可能不準」。只提醒，不改使用者的數字；只改好一格時只寫另一格，兩格都改好就消失。匯出 `latest.json` 的 `sp`（代號、界線、日期、倍數）；減資沒有準確倍數，不提醒。持股與已換算的記號只存在瀏覽器
- 第 134 輪單位門檻與斷線：第 131 輪的門檻由參考價變動 20% 改 15%（再低，少算那些天造成的誤差比單位不同還大）；減資的倍數不大，獲利變化可能剛好接近，本益比改用淨值比的換算日。籌碼分頁「區間累計」在官方沒有這檔的日子畫水平線；報酬率比較頁的當沖線在沒有資料的日子斷開，前後都沒有資料的單獨一天畫圓點
- 第 133 輪找得到：ETF 列表加「類型」選單（依代號結尾：B、C、D 債券，L、R 槓桿／反向，U 期貨，A、D 主動式，其餘股票與其他；官方沒有給分類），選擇存在瀏覽器，可和市場、文字、排序、欄組一起用。搜尋打兩個字以上，最後面列出功能頁（選股、自選、泡泡圖、常用排行、債券 ETF 等，最多 3 筆）。成交額不到 0.1 億改寫萬，有成交但不到 50 萬寫「不到50萬」（外幣 ETF 沒有幣別資料，照舊）；選股、排行、自選的殖利率不帶正號、不上漲跌色。只改寫法，排序與篩選不變
- 第 135 輪手機泡泡圖與試算提醒：寬度 720px 以下的泡泡圖固定 680px 高（原本隨畫面高度縮小），放得下的名稱變多；仍放不下的，圖下方寫出是哪幾個族群，換日期、回放、換分組時跟著換。工具頁「平均成本」「除權息」帶入的持股還沒依分割、配股換算時，結果上方寫和個股頁首同一句提醒；改過帶入的數字就不寫，本站不改使用者的數字。只改網站，不需重新 export
- 第 136 輪估值換算：第 131、134 輪不列入的日子，屬於配股或面額變更、而且倍數可靠時，改成換算後列入。倍數 = 變動日到官方換算日之間，官方每天公布的發行股數（`foreign_holdings.issued`）最大的單日增加倍數；要大於 1.05 倍、不超過參考價變動的 1.05 倍，同期其他股數變動在 5% 內。減資、現金增資、混著現金增資、還沒換算的照舊不列入。個股檔 `vu` 那一筆多第 4 個值 = 倍數，個股頁寫出日期與倍數。籌碼分頁「區間累計」最後一筆之後，官方已公布到的日子畫水平線，還沒公布的留空。
- 第 137 輪估值換算到 10%：參考價變動 10%～15% 的配股，倍數可靠（條件同第 136 輪），而且變動那一季的季底股數（權益 ÷ 每股淨值）和上一季相比確實增加了那個倍數，也換算後列入；其他（減資、現金增資、還沒換算、財報提早或延後計入新股）照舊列入，不寫在 `vu`。15% 以上的規則不變。籌碼分頁最近一筆不是同一年時，圖例的日期寫出年份。
- 第 138 輪上櫃較早的面額變更：6613、6548、5536、3093、6763、5278、5314 的面額變更早於日線起點，日期與倍數照櫃買中心公告寫成常數 `STOCK_SPLITS`，歷年股利換成目前的每股。只改匯出與說明文字，不寫資料庫。
- 第 140 輪配息倍數與金額穩定：`latest.json` 的 ETF 列多 `dvm` = 近一年配息 ÷ 前三年平均每年配息（一年 365 天，從最近一次除息往回算、留 20 天，分割前先換算；`null` = 第一次配息到現在不到三年），1.5 倍以上寫在 ETF 列表、ETF 頁與比較頁；`screen.json` 多 `dv5` = 近 5 個年度現金股利 [最少, 最多]，選股可用「最少的一年 ≥ 最多的 50／70%」，預設組合加「每年配息、金額穩定」；搜尋「每年配息」「ETF配息率」「外資賣超」等找得到頁面。改匯出與網站，不寫資料庫。
- 第 141 輪今天漲跌：個股頁股價下面一行寫今天的加權指數（上市、ETF）或櫃買指數（上櫃）與同類股漲跌、漲跌家數（類股同泡泡圖清單，占一半以上的那一檔也寫），指數還沒更新寫「尚未更新」，沒有最新行情的不寫；總覽成交額下面列今天漲、跌最多各 3 個類股，點了到泡泡圖並展開；「近一年」配息與除息次數改成不含去年同一天（匯出 `etf_div_row`、`div_screen`，和個股頁相同），剛好滿 365 天的那一次不再算進去（除息日比去年早時，季配仍可能有 5 次）。改匯出與網站，不寫資料庫。
- 第 142 輪修正數字：集保股權分散中股票總人數是 1 的週（減資換發等，全部登記在一戶）不列入，個股頁「1週」「4週」改照日期比較，中間缺週寫 `--`；市值、週轉率、借券占股本、加權本益比用的股數，公司資料和官方每日發行股數（`foreign_holdings.issued`）差 1.9 倍以上時改用後者（面額變更還沒換發的股票、存託憑證），換發新股那天自動接上，配股除權後新股還沒上市的不改；近 4 季 EPS 有一季占六成以上時，`stocks/{代號}.json` 與 `screen.json` 多 `top` = 那一季（YYYYQQ，負的 = 其他三季合計虧損），寫在個股頁本益比卡與本益比欄。改匯出與網站，不寫資料庫。
- 第 143 輪近期法說會：總覽「近期法說會」卡、自選頁、個股頁首標籤與「重大訊息」卡，列資料日之後的法人說明會、投資論壇、業績發表會（重大訊息第 12 款，或主旨寫法說會、法人說明會；日期取官方「事實發生日」）。匯出 `latest.json` 的 `ir` = {代號: [[日期, 發言日]]}，只有要列的才輸出；同一天多則算一場，取消、改期的不列，更正過日期的照新的；台灣日期過了當天，網站就不列。只收得到最新發言日為止的公告，之後才取消或改期的看不出來。依日期補抓的公告沒有舉辦日期，不會列出；`irx` 是近 14 天有這種公告的發言日，頁面會寫出來。搜尋加「法說會」「千張大戶」「籌碼」。改匯出與網站，不寫資料庫。
- 第 144 輪持股重疊與圖例：主動 ETF 持股頁「和其他主動 ETF 的重疊」展開時才讀其他檔的 `etfs/{代號}.json`，重疊 = 同代號的持股各取較小的權重後相加（占淨資產，現金、期貨不算、不放大成 100%），列共同檔數、前 10 檔與各自權重，持股日不同時註明；沒有持股資料的 ETF 在個股頁首寫明；搜尋「ETF持股」「成分股」「重疊」到主動 ETF 彙總。泡泡圖上方加顏色圖例（跌 4% 以上綠、0% 灰、漲 4% 以上紅，色階不變）。
- 第 152 輪小修：除權息試算照預告的原值計算（最多 8 位小數，自己填的仍最多 6 位），和自選「估計可領」一致；交易成本頁沒填賣價時寫「買方應付（含手續費）」；個股頁「即將除息」標籤加每股（每單位）金額；個股頁「近期表現」加 52 週最大跌幅與年化波動（和比較頁同一個算法，未滿 52 週不寫）；搜尋加「風險、放空、槓桿、定期定額、財報、低軌衛星」等說法；官方殖利率和近 365 天實際除息差很多時，排行、選股、自選的殖利率下加「近一年 X%」（`screen.json` 的 `dy1`，配股、減資、未滿一年、次數改變造成的不寫）。
- 第 149 輪主動 ETF 5 日增減：彙總的 5 日張數補上 2～5 天前就出清的 ETF；`latest.json` 的 `active_rank` 多 `buy5`、`sell5`（和往前第 5 個持股日比，金額 = 5 日張數 × 最新持股日收盤，不到 6 個持股日的 ETF 不計入），彙總頁可切「1 日」「5 日」，選擇存在瀏覽器，有 2 檔以上 ETF 變動的寫增、減各幾檔；個股頁「主動 ETF 持有」把前一個或往前第 5 個持股日有、最新已經沒有的 ETF 也列出，標「清」；「最多檔持有」寫出權重不到 0.05% 的有幾檔，檔數不變。要重新 export 才看得到。
- 第 146 輪小修：泡泡圖跌的泡泡加文字色粗框（圖例「粗框 = 跌」），不靠紅綠也分得出來；今日頁四張可展開的卡最下面加「收合」；指令說明只在本機網址顯示，公開網站改寫「可能尚未收集」；搜尋可用全部排行的名稱、「備份」、「營收創新高」，中間加空白也找得到（元大 50），按 Cmd、Ctrl、Shift 點結果由瀏覽器開新分頁；用鍵盤操作時焦點留在原本的按鈕，選股欄名可用 Tab、Enter 排序；選股改了數字直接點別的按鈕，第一次就有作用；持股「已改好」的紀錄在移除、匯入時重新判斷，編輯中匯入備份不會清掉填到一半的格子；自選頁與個股頁返回時位置、上一檔／下一檔不變；比較頁的報酬指數讀不到時 1 分鐘內不再等，配息率註明「含配股」或「股本變動」。只改網站，不必重新匯出。
- 第 145 輪待辦修正：上櫃停牌後第一筆成交，發行股數變動 10% 以上、而且參考價變動和股數倒數相差 3% 以內時，加一筆「調」（恢復交易當天沒有成交的減資，3085）；重大訊息主旨與產業鏈名稱的 `&#…;` 代碼換回字（資料庫照存原文），法說會用換回後的主旨比對；市值股數改用官方每日股數前，先看集保庫存合計，和公司資料相差 10% 以內就不改；股利四捨五入到 4 位補回浮點誤差；「法人 5 日」「20 日」與投信訊號改算市場最近 5、20 個交易日，停牌的日子不往前補。`stocks/{代號}.json` 多 `uw` = 官方本益比、淨值比還沒反映的配股除權日，`sh.x` = 最近一週集保資料異常、不列入的日期；都只有要寫的才輸出。季報營收和三個月月營收合計差 1 億以上、而且差到季報營收一半以上時，季報卡寫出兩個數字。改匯出與網站，不寫資料庫。
- 第 153 輪產業鏈子類別：個股頁的產業鏈標籤（例如「半導體 › 基板」）點了直接列那個子類別的成分股，標題寫「半導體 › 基板」；標籤列了兩個以上子類別時開整個區段。泡泡圖頁選產業鏈時，成分股上方有「子類別」選單（圖與清單都有），選「全部」回到整條產業鏈；選到的子類別和族群一起記在瀏覽器，網址仍是 `#/bubble`。子類別多半只有幾檔，不另外算資金流、象限與漲跌合計。搜尋打兩個字以上找得到區段與子類別（載板、主機板、光通訊），排在原有結果之後、最多 6 筆，同名的寫出所屬產業鏈。`latest.json` 的 `groups.chain` 每條多 `sub` = `{區段: {子類別: [codes 的序號]}}`（沒有子類別的公司放在空字串；只放最新行情有的股票），約多 27 KB（壓縮後約 11 KB）；舊的 `latest.json` 沒有這一欄時照舊開整條產業鏈。
- 第 158 輪財報數字與載入：公司重編過去年營收的月份（官方年增和本站自算差 5 個百分點以上），累計年增改用官方年增反推去年營收（取代第 84 輪的算法；個股頁、選股同一規則，匯出 `rev_prev`）；當月營收 ≤ 0、年增超過 100% 或接近 −100% 時，去年可能是正數也可能是負數，不反推，累計年增寫「--」，選股不列入。減資沒有換算 EPS 時，季報卡寫明之前各季的 EPS 與每股淨值不能直接比較。近一年現金股利高於近 4 季 EPS、也高於前一年全年 EPS 時，股利卡加一行事實說明。Plotly 只在畫泡泡圖與月營收圖時下載。選股的門檻欄位有報讀名稱，底部說明收合。
- 第 159 輪均線與訊號：選股與自選的 MA20／MA60 乖離（`b20`、`b60`）和個股頁 K 線同一種算法，兩次成交之間沒有成交的日子用前一個收盤補上。技術面卡的收盤或 MA5 剛好等於均線時寫「=」，不計入多空；KD 交叉依日、週、月線寫「今日」「本週」「本月」，最後一根沒有成交或已沒有行情時不寫時間。個股頁「主動 ETF 持有」遇到當天配股、減資或面額變更時，不和投信買賣超比較
- 第 160 輪月份標示與說明：選股的「累計年增」「營收新高(年)」「連3月年增」欄，在各股最新營收月份和多數不同時標出月份（同「營收年增」欄）；自選頁淨值比位置的說明改成實際算法（近一年中小於或等於今天的天數比例）。只改網站。第 161 輪：季報公告期間，「近4季EPS」欄也標出和多數不同的季別
- 第 162 輪今日頁與基本面：今日頁「我的自選」依日期寫出接下來的除權息與法說會是哪一檔（最多 3 件，其餘寫件數；當天除權息排最前），點了到自選頁的即將除權息卡，沒有時到近期法說會卡。個股頁基本面分頁的一年位置提醒、每股單位與 EPS 變化說明移到數字正下方，公司資料卡排在它們後面、河流圖之前。只改網站
- 第 163 輪收集修正：月營收在收某個月時，同一份官方檔的「上月營收」和本站上個月不同（公司更正），就把上個月更新成更正後的數字，月增、年增依營收比例換算，不多發請求（更早月份的更正不處理）。產業鏈更新時，原本有公司的產業鏈這次抓到 0 家，或抓到的條數不到原本八成，整批不寫、沿用舊資料並顯示 ⚠️，下次收集再試。除權除息預告抓到 0 筆時不記抓取日，網站沿用上次快照，不會整個市場清空
- 第 164 輪試算工具：交易成本頁在下一交易日除權息、最新日沒有成交、新上市（櫃）前 5 個交易日時，不用收盤算漲跌停，改寫原因（和個股頁首同樣的條件；自己改過參考價就照算）。官方還沒有公司資料的新股沒有上市日，日線不到 5 筆就當作新上市，個股頁首不寫漲跌停（ETF 不適用）。交易成本（當沖除外）與平均成本頁加「賣方實收」= 金額 − 手續費 − 證交稅。手續費折扣填 1 以下時提醒單位（65 折要填 6.5），不擋、不改值。除權息試算的漲跌停標籤改「除權息當天漲跌停」。只改網站
- 第 165 輪泡泡圖與選股：族群清單展開成分股往下捲時，固定在頂端的改成成分股自己的欄名，離開展開區後恢復族群的欄名。選股的篩選框文字與「只看已勾選」在這次瀏覽記住，看完個股返回時位置不變；取消條件後仍照那一欄排序時，那一欄會留在表格上。「均線」加「今日剛站上 MA20」：今日收盤高於今日的 MA20，前一個交易日的收盤低於或等於那天的 MA20（還原價，沒有成交的日子用前一個收盤補上，今日無成交的不算）；`screen.json` 的 `u20` = 收盤連續幾個交易日高於當天的 MA20，剛站上 = 1，0 = 不在上面，收盤不到 20 個、今日無成交或看不到站上那天的沒有值。預設鈕下方收合的「最近用過的條件」列最近 5 組（取自瀏覽器已存的 `tw.scrSeen`，不含排序，套用時依成交額排），略過預設鈕的組合與邊勾邊存的中間步驟；按「清除」會連「和上次的名單比」的紀錄一起刪掉。**要重新匯出**才有剛站上的資料；不改資料庫、不多發請求
- 第 166 輪顯示與操作：月營收圖的提示框與泡泡圖「回放」鈕在深色模式看得清楚；泡泡圖最小高度 480px，手機橫放時不再壓扁（直向手機仍是 680px）；用鍵盤移動時，停下的位置不會在頂欄或底部選單後面；手機的主動 ETF 代號連結加大可點範圍；報讀軟體聽得出自選的移除與調整順序是哪一檔、選股標籤是哪個條件、符合幾檔、搜尋選到哪一筆、表格依哪一欄排序；期貨分頁的「前一夜盤」不再淡化，輸入框的提示字加深。只改網站
- 第 167 輪比較頁基本資料：報酬率比較頁加一張小表，股票列本益比、淨值比、營收年增、市值（格式與註記同選股），ETF 列規模（同 ETF 列表，標「估計」或「投信公布」）。各檔的營收月份都相同時寫在欄名，不同時標在每格下方。數字取自比較頁本來就讀的個股檔與 `latest.json`，不多下載。只改網站，不用重新匯出。
- 第 168 輪累計年增改用官方值：月營收收集時把同一份官方檔的「當月累計營收」「去年累計營收」存進 `monthly_revenue` 的 `ytd_revenue`、`ytd_prev`（可為 NULL，不增加請求）；匯出時有官方值的月份用這兩個數字相除，沒有的照舊由各月營收加總（含第 158 輪的反推），個股頁與選股相同。上個月營收被更正時，那個月的官方累計加上差額。個股頁「今年 vs 去年」的累計列用官方金額，和表上各月相加不同時加一行說明；「近 36 個月」寫出從哪個月起用官方值。去年累計 ≤ 0 時仍寫「--」。套用後要先跑 `setup-db` 再收集或匯出；2026/11 的官方值用已存的檔案補一次，步驟在 `docs/iterations/168/01-design.md`。
- 第 170 輪個股頁對照與說明：上櫃股票的「52 週最大跌幅／年化波動」括號改用櫃買指數，和同一張卡的表格一致；`site/data/ix.json` 加 `TPEX`（對齊 `d` 的櫃買指數收盤，沒有值為 null），舊檔沒有這一欄、或起點終點缺值時只寫本股。比較頁有上櫃股票時表格多一列櫃買指數，圖上的基準線仍只有加權指數。沒有最新行情、最後成交在 30 天內的股票，頁首與自選頁多寫「可能是減資、面額變更、合併等原因暫停交易」，更早停止的與 ETF 照舊；頁首另外引用本站近 30 天收錄的官方主旨（終止上市／上櫃、停止買賣、暫停交易、減資換股、面額變更；子公司、公司債、庫藏股與限制員工權利新股註銷不算）。季底後才減資、每股淨值已先反映的那一季，說明另寫「EPS 可能還是減少前的股數」。
- 第 171 輪減資後的持股提醒：近一年減資的股票，有填持股時，自選頁持股表上方、個股頁首、試算工具寫出減資日與「1,000 股約變成 N 股」，今日頁只寫幾檔。倍數取官方每日發行股數的單日減少，而且要和恢復交易參考價用彌補虧損或退還現金的公式算得攏才寫；算不攏的只寫減資日，請使用者自行確認。退還現金的不寫換算後的成本。減資後股價是往上調，成本分不出是哪一邊的數字，所以一律提醒，按「已確認，不再提醒」，或把股數與成本都改過，就不再出現（瀏覽器只記代號與減資日）。本站不改使用者的數字。匯出：`latest.json` 多 `cr`（代號、恢復交易日、倍數、是否退還現金、是否推測，約 1.6 KB），要重新匯出；沒有 `cr` 的舊資料照舊、沒有提醒。
- 第 172 輪沒有成交與停牌：上市 ETF 前一個交易日沒有成交時，證交所漲跌欄記 0，改成和上次成交的收盤比並註明日期（做法同股票）；中間有除息就和參考價比，當天除息或推測分割維持不比價。ETF 列表、自選、持股今日損益、頁首與 K 線同一個來源（`latest.json` 的 ETF 列多 `rel`）。上櫃前一個交易日沒有成交時，漲跌照官方值，「昨收」寫上次成交的收盤，另寫官方參考價。外資持股比率 5／20 日與當沖比率近 5／20 日改用市場交易日，停牌過的股票不往前多加幾天。要重新匯出。
- 第 173 輪停止交易的說法：沒有最新行情的股票，近一年內公告過終止上市（櫃）或停止買賣時，頁首引用那則主旨（公告超過 30 天也會引用）。沒有新的測試檔，見 `test_iter170.py`。
- 第 174 輪自選與持股：自選頁「持股」至少填過一檔後，沒填的列藏起，表格下寫「另有 N 檔沒填持股」與「填入」，按「編輯」照舊全部列出；從這張表進個股頁，「上一檔／下一檔」只走看得到的。今日頁「我的自選」超過 5 檔時，寫全部自選的漲跌檔數、漲幅與跌幅最大的那一檔（無成交、除息不列入，沒有下跌的就不寫跌幅最大）。有持股而且有行情時，個股頁「試算」直接到已帶入成本與股數的「平均成本」。手機的 ★ 與「試算」加高、拉開；同一頁移除自選再加回，放回原來的位置，不影響其他分頁的改動。
- 第 175 輪比較頁與重大訊息：比較頁在「自選：」下面多一行同類股，以清單最前面的那檔股票為準，依最新一天成交額列前 6 檔，按了就加入；已在比較中的不列，滿 4 檔或只有 ETF 時不顯示。個股頁重大訊息卡把主旨逐字相同、5 則以上的公告合成一列，寫則數與日期範圍，展開可看每一則的日期時間；總則數與其他頁的則數不變。只改網站，不用重新匯出。
- 第 176 輪新舊資料不混用：網頁開著時重新匯出，接著點任何一頁，讀到的檔比開頁時的 `latest.json` 新（資料日較晚，或伺服器的 `Last-Modified` 較晚；沒有這個標頭的主機最多每分鐘核對一次 `latest.json`，同一天重新匯出也算）時不和舊資料一起顯示：剛換頁就自動重新載入一次（捲動位置保留，10 分鐘內最多自動一次），輸入過持股、試算、篩選字或在頁內操作時只提示「網站資料已更新」，匯出還沒完成時寫「網站資料正在更新」。收集時最新一天只有上市或只有上櫃有行情：先不匯出，網站維持前一個完整的交易日，畫面寫原因與下一步；收到另一個市場後自動匯出，隔天 15:00 後官方仍沒有（查詢沒有失敗）就照常匯出，`export` 指令不受限制。資料日不是台灣今天時，「今天」改寫日期；1 月還沒有新年度資料時，「今年以來」改寫「2026 年」。不用重新匯出，不改資料表。
- 第 177 輪說明對齊算法：殖利率寫明含配股（以面額折算），選股寫明殖利率另外排除近一年有過股本變動的；「營收創新高」寫明只和本站收錄的月份比。算法與名單都沒有改。
- 第 178 輪待辦小項：兩個分頁同時調整自選順序時，只移動被拖的那一檔，不蓋掉另一個分頁剛排好的；檔案修改時間比伺服器現在還晚（時鐘不準）時不拿來判斷新舊，不再一直寫「正在更新」（資料日較晚、或 `latest.json` 已換的照舊擋下）；自選「持股」與個股頁首在手續費折扣填 1 以下時提醒單位（65 折要填 6.5），不改計算；試算從某一檔離開、或下一檔讀不到時，清掉上一檔帶入的價格、股利與殖利率；搜尋沒有結果時報讀軟體會念一次。只改網站。
- 第 179 輪今日頁持股寫出「影響最大」的是哪一檔，指數與三大法人卡加近 5 日；比較頁多一行「最近看過」。匯出時法人日只到上市與上櫃都有法人的最後一天，當晚只收到一邊時顯示「法人資料尚未更新」。
- 第 180 輪出錯時的訊息：斷網時第 2 個主機只重試一次，之後不再等待，寫「連不上網路」（原本約 24 分鐘才結束，改後約 4 分鐘）；手動指令連線失敗、磁碟滿或按 Ctrl-C 只印一兩行，`collect`、`export` 另提醒是否要重跑 `export`；主動 ETF 持股的筆數門檻改 60%；還原步驟的路徑更正。網站：線圖程式庫改成要畫圖時才下載；代號小寫或後面多了標點的個股、ETF 網址會自動整理；頂欄改成不透明，舊版 iPhone 捲動時文字不再疊在一起。
- 第 181 輪自選「持股」合計下面多一行：以現在的股數回看近 5 日、近 20 日的增減與加權指數同期，展開看每天的金額（不是實際賺賠，期間有買賣就不同）。個股「近期表現」加同類股中位數；近一年有配息的 ETF 加「只看價格」的報酬。`latest.json` 新增 `pfm`。
- 第 182 輪分頁在背景被瀏覽器重新載入後，回到原本的位置與自選欄位組（存在 `sessionStorage`，關掉分頁就清掉）。個股「近期表現」的同類股中位數改成表格一欄；自選「除權息」卡加「近 14 天已除權息」；比較頁的名稱可以點進個股頁。`latest.json` 新增 `xr`。
- 第 183 輪收集的最後兩行改成「這次收到了沒、要不要再跑」與「網站檔案更新到哪一天、能不能部署」；超過 10 個交易日沒收集時，提示改成 `collect --catch-up --days N`（`history` 不含三大法人金額、期貨、借券、外資持股、當沖、主動 ETF 持股）。`check` 多列網站檔案的資料日與最後備份日；還沒收集時只寫一行。新增 `scripts/mac/deploy.command`。接近處置的次數改從上一次處置公告後重新起算；買超、賣超等有方向的排行不再用 0 或反方向的股票補滿 50 檔。
- 第 184 輪用官方結果回驗推算規則：除權息、減資當天的漲停、跌停改用官方參考價（有現金增資時，漲停價用減除股利參考價）；個股檔加 `ck`（減資的股數倍數），成交量與法人張數的換算優先用它；減資的融資換算不再看參考價幅度。
- 第 185 輪上櫃減資、面額變更當天的漲跌停改用股數或面額倍數還原的參考價；融資官方換算的門檻由 10% 改成 3%。
- 第 186 輪週 K、月 K 的開高低只用有成交的日子；自選頁「沒有最新行情」引用終止上市公告；比較頁列出各股有哪些主動 ETF 持有；網址的 `%2B` 與中文能正確處理。
- 第 187 輪數字格式物件重用（ETF 列表換排序約快 3 倍）；停止交易的股票引用近 60 天減資、面額變更公告；單季營收是負數時說明是累計相減。
- 第 188 輪 ETF 列表加受益人數與 4 週增減；今日頁加當沖價差合計（`latest.json` 的 `dtn`）；上櫃的停資、停券註記（O、X）列入選股排除與個股頁；備份複製完成才改成正式檔名；資料庫連不上時依原因給不同的處理方式。
- 第 189 輪 四段長說明（泡泡圖清單、比較頁配息率、主動 ETF 持股、ETF 列表）收進「說明」，外面只留防誤讀的句子；原文都還在。
- 第 190 輪 今日頁「錢流去哪」可只看外資或投信；ETF 列表寫出最近一次配息變少（`latest.json` 的 `etfs.rows[代號].dvl`）；加權指數卡寫台積電約占幾點（`index.TAIEX.big`，估算）；52 週高低寫日期；自選頁說明維持展開；搜尋清單的 ★ 按錯可放回原位。
- 第 191 輪 自選頁與泡泡圖成分股加「籌碼」欄組；新訊號可只看資料日當天新出現的；泡泡圖、今日頁、選股在外資與投信（或合計）方向相反時寫出來；「5 日買超占成交額」改用同 5 日實際成交額（`screen.json` 的 `a5`）；總覽融資張數與金額相反時補寫金額。
- 第 192 輪 個股頁：今年還沒配息時寫明、虧損與剛掛牌公司的本益比、殖利率寫出原因、最新一季虧損直接寫出；排行的網址帶市場、1／5 日與成交額門檻（`#/rank/f+?m=TPEx&d=5&tv=5`），分頁標題寫出排行名稱，買賣超、漲跌幅等排行不必等選股資料；換過下拉選單後，資料更新仍會自動載入
- 第 193 輪 ETF 列表的網址帶篩選與排序（`#/etf/?t=b&m=TPEx&o=rw&v=perf`），換排序時自動切到看得到那一欄的「行情／表現」，排序加「配息次數」（`latest.json` 的 `etfs.rows[代號].dvk` = 近 365 天次數），「最近配息減少」只列有減少的；比較頁找「高股息」時名稱寫「高息」的也列；持股頁依增減排序時張與股換成同一單位；個股頁的法人累計、成交量在約 10% 以上配股前後換算成現在的張數，算不出倍數的加說明
- 第 194 輪 今日頁：信用交易卡加融資維持率、融資金額的一年位置與最低～最高（`latest.json` 的 `margin.市場.yr`）；19:00 前收集、注意股還沒公告時寫「尚未收到」，接近處置改算到前一個交易日（`alerts.late` = 市場與日期）；即將處置註明上市的公告隔天才收得到；法說會註明下一交易日的場次還會增加；法人資金「顯示全部」列出全部類股。選股頁寫出借券、當沖的資料日，ETF 列表在融資、借券比行情早時寫出日期；期貨的換月、結算不是今天時改寫日期
- 第 195 輪 個股基本面：近 4 季淨利主要不是來自本業（營業利益 ≤ 0 而淨利 > 0，或淨利 ≥ 營業利益 2 倍）、或本業有賺而整體虧損時加一句；近 4 季 EPS 減到一年前三分之二以下時說明本益比會升高；季報卡加「近 4 季、前 4 季」的營收、營業利益、淨利對照（個股檔 `fin.y4` = [近 4 季, 前 4 季] 各 [營收, 營業利益, 淨利] 千元，只有一般業）。手機：比較頁候選名單每類一行左右滑，窄螢幕泡泡圖清單與信用交易卡不再擠，主動 ETF 彙總的代號只列一次
- 第 196 輪 選股、排行與比較頁的名單註記（只加註，不改條件、門檻與排序）：本益比欄「獲利來自業外」「過半來自業外」（近 4 季，規則同個股頁，已寫「占六成以上」的不重複）、單季 EPS 欄「營業虧損」、殖利率欄「股利高於EPS」（規則同個股頁）；`screen.json` 多 `nc`、`nq`、`dyo`，個股檔多 `nc`。選股沒有結果時列出拿掉哪一個條件會有幾檔。收集：19:00 後，上市或上櫃有一邊沒有最後交易日的注意股時，收到的部分照寫，但列為 ❌、不記成功，下次執行會再抓（那天完全沒有行情時不檢查）
- 第 197 輪 ETF：試算頁帶入槓桿、反向、期貨 ETF（代號 L、R、U 結尾）時不計算漲跌停，也不再警告超出範圍；除權息試算的成本殖利率下面，近一年配息是前三年平均 1.5 倍以上、或掛牌未滿一年時加一行（改過帶入的金額就不寫）；債券 ETF（B、D）的近期表現說明加新台幣匯率的影響，00687C 也寫差距只能當參考
- 第 198 輪 持股與搜尋：近一年配股 3% 以上（沒有官方配股數的用除權息前後的價差判斷，可能包含較小的）的持股會提醒股數與成本可能還沒換算（和減資同一套「已確認」；上市多半沒有官方每千股配股，只寫日期），`latest.json` 的 `cr` 第 4 格 2 = 配股；只有現金增資的除權寫成「除權（現金增資）」（`nx`、`xd`、`xr` 的類型「增」）；搜尋與比較頁可以打「2330 台積電」或公司全名（`fn`）；「處置股」「券資比」的名詞說明補上影響；手機左上角圖示加名稱
- 第 199 輪 圖表與說明：RSI、KD 圖的縱軸至少包含 30～70、20～80 兩條參考線；手機月營收圖的年月不再被切掉（36 個月只標每年 1 月）；台指期漲跌和前一天結算價比、殖利率中位數含不配息的 0%、預測最近 10 次指的是下一交易日，都寫進說明
- 第 200 輪 選股與備份：選股加「市值 ≤ 30／50／100 億」；匯入備份時，代號少了開頭的 0（試算表會去掉）而且名稱是另一檔的，不收並寫出正確代號；RSI、KD 根數不足時寫明需要幾根
- 第 201 輪 手機與 ETF 分割：手指在 K 線圖、台指期圖上往上下滑會捲動頁面；ETF 分割、合併後 5 個交易日內，融資、借券的「5 日」增減用官方換算倍數；籌碼分頁的融資、借券圖註明分割前的張數沒有換算
- 第 202 輪 手機與說明：觸控裝置的搜尋、篩選、數字輸入框改 16px（iPhone 點了不會放大整頁）；網頁程式或圖表元件沒下載成功時寫明並有「重新整理」；選股頁寫明只排除參考價變動 10% 以上的；名詞「最大跌幅、年化波動」補個股頁
- 第 203 輪 休市週與指令：那一週已結束、交易日不滿 5 天時，指數、三大法人、持股回看在「近 5 日」旁邊多寫那幾天（例如 12/21～12/24（4 日））；`collect --date` 不接受未來日期、`history` 起日晚於迄日會說明；安裝腳本先檢查 Python 3.10 以上
- 第 204 輪 找相關股票：搜尋「營建、建商、新藥、水冷、壽險、網通、電線電纜、自行車、航空、半導體設備、ABF、光學鏡頭」會列出對應的族群，族群寫檔數；泡泡圖與名詞說明寫明概念股是挑選過的名單；個股頁的概念股標籤排在前面；剛掛牌的公司市值計入承銷新股（集保與官方每日發行股數相符時）
- 第 205 輪 年底檢視：近一年股利卡列出停發的持股、寫明各除息年度的金額；歷年股利在跨年後仍寫「去年沒有，之前每年都有」；網頁一直開著時，換頁會檢查有沒有新資料（30 分鐘最多一次）；瀏覽器不能儲存時自選頁會說明
- 第 206 輪 新手與公司大事：搜尋時名稱完全相同的排最前、槓桿與反向 ETF 排在同組最後（打「台灣50」先列 0050）；技術面訊號寫明只描述過去價格，並連到黃金交叉、死亡交叉的說明；三大法人說明各是誰；公司資料卡引用近 30 天的董事長、總經理、發言人異動公告；只有現金增資除權的股票，股利卡說明為什麼不列
- 第 207 輪 泡泡圖頁的網址帶分組、族群與子類別（`#/bubble/分組/族群/區段/子類別`），分享或加書籤打開是同一個族群；期貨頁寫明上面是近月未平倉、下面是各到期月份合計；泡泡圖元件載不到時，指出可以看「清單」
- 第 208 輪 選股「單季 EPS 比去年同季下滑」包含虧損擴大的公司；保險、金控去年數字重編過的，季報卡提醒 EPS 年增只能參考；近 4 季營收和月營收方向相反時提醒；股票質借帶入不在信用交易清單的股票時成數先填 40%，外幣 ETF 註明不能當擔保品；複利帶入 ETF 時寫近一年配息率
- 第 209 輪 官方回應異常時不寫錯資料、也不誤報齊全：營收年增過大、處置股與除權息欄位改名、法人欄位錯位、行情只收到一部分；手機選股先顯示條件欄，表格右緣還有欄位時淡出
- 第 210 輪 持股裡當天無成交的 ETF 寫出不在合計內；連續移除自選可逐檔復原（含持股）；事件卡先列有持股的；河流圖那句的日期與收盤同一天；比較頁加本益比、淨值比的一年位置
- 第 211 輪 排行、選股、比較頁的市值不到 100 億時寫 1 位小數，和個股頁相同；README 補「沒有備份時補歷史」、密碼符號、還原版本與測試前提
- 第 212 輪 ETF 行情晚一天時持股的今日損益不混用兩天；選股頁寫本益比、殖利率的資料日；備份區提醒 Safari 可能自動清掉自選與持股；交易日不到 20 天時匯出會說明原因
- 第 213 輪 三大法人的名詞說明分清官方金額與估算；有瀏海的手機橫放時左緣的字不再被蓋住；觸控時選股條件的列加高
- 第 214 輪 搜尋「法說會」「除息」「處置」「重大訊息」直接打開並捲到今日頁那張卡；「漲停」「跌停」「新低」「夜盤」「黃金交叉」「融資餘額」也找得到
- 第 215 輪 補上關鍵計算的測試：整段匯出、排行、選股條件、融資借券金額、MACD、持股近 20 日，改壞時會失敗（網站不變）
- 第 217 輪 處置最後一天過了改寫「處置已結束」；網頁開很久、同一天重新部署時，不再把新的個股檔和舊的總表一起顯示
- 第 218 輪 本益比、淨值比河流圖的高度改以股價為主：最高點超過股價最高點 3 倍的倍數線照畫，但可能有一部分在圖外，圖下會寫是哪幾條
- 第 219 輪 季底之後才面額變更（1 股變多股）的股票，季報卡寫明每股數字還是變更前的單位，並列出換算後的近 4 季 EPS 與每股淨值
- 第 220 輪 上櫃注意股改成每次查近 30 天，漏收的日子會自動補上（2026-12-30 整天漏收，已補 14 檔），「接近處置」的上櫃次數才算得對
- 第 221 輪 持股「近一年股利」過年後直接列出去年全年合計；剛上市（櫃）的「以來」寫明從收盤起算；搜尋找得到面額變更、預收款券、乖離率、攤平、軋空觀察；台指期資料較舊時不寫離結算幾天
- 第 222 輪 收集完如果 10～20 個交易日前還有缺（例如台指期），多印一行要執行的指令；面額變更前的成交量、法人張數改用股價的倍數換算（騰雲 5 日均量 2,368 → 2,375 張）
- 第 223 輪 個股籌碼（當沖、股權分散）、比較頁（基本資料、當沖、季線）、新訊號頁尾的長段說明收進「說明」，外面只留一句，內容不變；手機上這三頁各短約 180～230px
- 第 224 輪 比較頁需要的檔案同時下載（慢 4G 從今日頁進比較，圖約早半秒出現）；選股改條件時只重算有變的檔數
- 第 225 輪 持股回看展開後多一張表：每檔近 5 日、這個月、近 20 日增減，含合計、比例與加權指數；泡泡圖族群說明加近 20 日「每 5 個交易日的法人合計」，「連賣 2 天」改成「最近 2 天連續賣超」
- 第 226 輪 個股頁固定的分頁列多「›」：從清單點進來時，換下一檔會停在同一張卡；自選編輯按「✕」後「復原」固定在頂欄下方；面額變更後 EPS 接近 0 的公司（華義）也會把之前各季換成最新股數
- 第 227 輪 泡泡圖族群說明：法人 5 日金額主要來自一家公司時（達合計八成），寫出那一家與其餘；搜尋「液冷、MLCC、矽智財、筆電」找得到對應族群
- 第 228 輪 減少重複文字：成交額卡直接寫「前 20 日平均的幾倍」；選股頁同一天的資料日合併；月營收表先列 6 個月；河流圖只留一個官方倍數；今日當沖兩段縮短；同一天的資料異常合併
- 第 229 輪 打開比較連結時，「找不到某檔，已從比較清單移除」會留在畫面上；搜尋的字和族群名稱完全相同時，族群排最前面
- 第 230 輪 選股「即將除息」的「幾天後」改從今天（台灣日期）算，除息日當天寫「今天」；處置開始日當天起寫「處置中」，不再寫「即將處置」
- 第 231 輪 期貨比行情舊時寫「尚未更新」，預測寫出是哪一個交易日；收盤剛好等於均線不再算站上；月配 ETF 的「最近配息減少」只和上次比；持股的近一年股利列出最近配息變少的 ETF；即將除權息、跨境主動 ETF 折溢價補說明
- 第 232 輪 手機轉向或視窗變窄後，比較、籌碼、河流圖等不能拖曳的圖仍顯示完整期間；圖跨年時，圖例寫出去年的年份；網站拒絕連線時，提示隔 30 分鐘以上再跑
- 第 233 輪 總覽「我的自選」把漲跌、持股與事件連結移到表格上面，並寫出當天新出現的是哪幾檔；自選頁把最新一天的重大訊息獨立一段、不收合；兩段長說明收進「說明」；金融股季報卡的提醒寫明年份；一年位置不是最高時最多寫 99%
- 第 234 輪 選股結果加「比較前 4 檔 →」；從族群到選股會沿用原本的排序；假日才有的公告和最新一天的重大訊息放同一段
- 第 235 輪 平均成本算完可以直接存回持股；近一年股利寫明陸續買入的人實際領到的比較少；選股的殖利率、停資停券補滑鼠提示
- 第 236 輪 自選與總覽列出這次收集才收到的營收，選股加「這次收到營收」，排行寫明公告期間混著幾檔較新的月份；平均成本存回持股的提示、淨值比位置上限等 QA 修正
- 第 237 輪 台指期與期貨三大法人改用期交所官方 OpenAPI（原網站加了機器人驗證，程式收不到）；投信新訊號不先四捨五入；籌碼圖整段沒有資料時圖例寫最新一天；名詞說明補 EPS、毛利率、ROE、張、填息「中斷」
- 第 238 輪 期貨漏收的日子改列「補不到」，不再每晚報異常；官方給空值時不寫入；總覽與籌碼因子寫明增減和哪一天比；自選一次很多檔收到營收時先列 12 檔
- 第 239 輪 收集最後一行：期貨還沒收到時寫明最晚哪一天中午前要收到
- 第 240 輪 個股頁特殊情況：每股淨值為負時不顯示淨值比與淨值比河流圖；剛上市、當季營收為 0、官方沒有本益比資料時寫明原因；已停止買賣的股票不寫「不在融資融券清單」
- 第 241 輪 期貨收集與說明小修：日盤少於 6 個月份不寫入、臨時休市多看法人與融資融券、過了期限改寫「多半已補不回來」、缺口說明分清 1 日與 5 日
- 第 242 輪 返回與儲存小修：瀏覽器不能儲存時分頁與篩選仍可用、返回 ETF 列表與名詞說明停在原樣、整段被編碼的選股連結可用；只漏台指期時 1 日增減比對前一天
- 第 243 輪 收集防呆：官方改了漲跌符號、單位、欄位或先回前一天的資料時，當成沒收到並報錯，不寫進資料庫
- 第 244 輪 待辦小修：連續移除兩檔自選後加回都在原位、比較頁加股票時自選列不跳回、金融業重編提醒保留到第 4 季季報
- 第 246 輪 補測試：期貨寫入、持股存回、匯出標記等 7 項；期貨法人或櫃買指數有資料的日子不判為臨時休市
- 第 247 輪 平均成本頁把持股股數改少時，不再重複加買入手續費，並寫出剩下幾股；K 線還原價和當天收盤不同時，讀數寫出當天收盤
- 第 248 輪 平均成本頁：持股改過後，「出售後還有幾股」跟著新的持股算；近一年有股本變動的，改寫請先確認持股
- 第 249 輪 股權分散的 1 週、4 週增減改成照週次找，農曆年那週只有一天交易時不會找錯
- 第 250 輪 用 Safari 的引擎驗過整個網站（最低 Safari／iOS 15.4）；從別的網站按返回時回到原本的位置
- 第 251 輪 圖表庫加上內容核對（SRI）；`docker-compose.yml` 的資料庫只讓本機連（自己建的容器也要寫 `127.0.0.1:1433:1433`）；收集時被轉到 http 就不收
- 第 253 輪 籌碼因子的回測寫出猜漲幾天、機率寫 55% 以上的日子實際上漲幾成；要明顯勝過基準才會改成「大盤漲跌預測」
- 第 254 輪 資金象限的說明寫清楚「流入變多或剛轉流入」，並註明常換類、不代表之後的漲跌；分類改用沒有四捨五入的金額
- 第 255 輪 淨值比一年位置不滿一年時寫出實際天數；主動 ETF 單位數沒變時，註明仍可能受前幾天申購、贖回影響
- 第 257、258 輪 今年除息比去年早時，近一年現金股利不含去年那次，不把兩個年度加在一起（相隔不到 200 天的照算）；匯出寫到一半中斷時 `check` 會提醒、下次收集自動補匯出
- 第 262 輪 EPS 換算：2025-10-30 以前的官方「權」「權息」也用來換算以前各季 EPS（`eps_old`）；季底股數增加時，權益扣掉當季淨利後增加超過股數增幅的 1.5 倍（`EPS_CASH`）就當成現金增資，不換算；「股利高於EPS」只在最近四季有換算時不寫
- 第 263 輪 EPS 換算：「權息」附近的現金增資也用權益判斷（上櫃有官方每千股配股數的照算），下一季才換股數的留給下一季；季底股數比的門檻由 10% 改 9.5%（每股淨值只有兩位小數，剛好配股 10% 會算成 9.97%）
- 第 267 輪 接近處置：還在處置（含即將處置）的股票也列入，寫「處置至」哪一天；次數已從上一次處置公告後重新起算（第 183 輪），期間再達條件常會再次處置
- 第 268 輪 股本變動 90 天內的股票，拿官方淨值比和最近一季權益、目前股數核對，相差 5% 以內就當作官方值已調整，照常顯示一年位置、河流圖並列入本益比排行；ETF 個股頁的子圖加 KD、RSI；兩段處置的第一段過了寫「處置已結束」
- 第 269 輪 股本變動核對：除權、除權息要等新股上市（發行股數增加 5% 以上）才算官方值已調整，上市前官方值與股數都是舊的，核對一定相符；排行頁與河流圖說明同步
- 第 270 輪 除權後、新股還沒上市的期間，股價已降、官方發行股數還是舊的：族群漲跌的市值權重與個股市值乘上配股倍數；倍數不能確定的不乘，個股頁「市值」寫明會少算。`mt.w` = [[除權日, 倍數（0 = 不能確定）]]
- 第 271 輪 個股頁頁首：公告寫明下一個交易日起暫停或恢復交易的加標籤，暫停時不列漲跌停價；停止融資、停止融券加標籤；近 120 天公告主旨含「變更交易方法」的引用最近一則（個股檔 `cm` = [發言日, 主旨]），本站沒有完整名單
- 第 272 輪 交易成本頁：下一個交易日暫停交易的股票不列漲跌停價，寫「暫停交易，恢復日看公告」，和個股頁同一個判斷（`haltMn`）；暫停當晚也寫得出原因。今日頁的自選事件、自選頁與持股表標出暫停交易；質借試算對公告變更交易方法的股票加提醒；變更交易方法改引用近 150 天，最近一則是恢復的不引用
- 第 273 輪 近一年現金股利：今年除息比去年早幾天時，去年同一季（和最近一次相隔 345 天以上）不重複算，個股頁、比較頁、除權息試算與「股利高於EPS」同一條規則。暫停交易當晚，自選頁與今日頁也標「MM/DD 暫停」
- 第 274 輪 除權息試算：近一年有配股或減資的股票，成本殖利率下面提醒可能不準。交易成本頁改手續費折扣後，開過的平均成本頁一起更新。排行與選股的「近一年 N%」和個股頁用同一個函式（`dv_cash`）挑選股利
- 第 275 輪 複利頁：每月投入改成一整年剛好長填的年報酬率（月利率 = (1＋年率)^(1/12) − 1），和初始金額同一個意思；原本用年率 ÷ 12，8%、30 年會多算 5.8%
- 第 276 輪 複利頁計入股利時，當年每月投入的錢按放的月數計股利（原本也拿一整年，偏多約殖利率的一半）。選股「距填息價」改成還要漲多少（除息前收盤 ÷ 收盤 − 1），和個股頁「還差」相同
- 第 278 輪 個股頁與比較頁：90 天內有配股、減資的股票，股價淨值比也寫「官方值可能尚未調整」（原本只有本益比、殖利率寫）；資料日沒有成交的股票，頁首寫出不計算漲跌停的原因
- 第 279 輪 股本變動滿 90 天、官方本益比與淨值比還沒換算的股票，提醒與選股排除延長到 180 天（原本滿 90 天就消失；2027/01/05 起的例子是東森 2614）
- 第 280 輪 上一項的延長也包含參考價變動 10%～15% 的股票（例如配股 1 元多的），主要在每年 10～11 月會用到
- 第 281 輪 延長也包含已寫「還沒反映配股」的股票，滿 90 天後不會又回到低本益比排行與選股
- 第 282 輪 排行與選股的頁尾說明補上「官方值還沒換算的到 180 天」
- 第 283 輪 個股頁股利卡、殖利率排行與名詞說明：官方殖利率用的股利「可能還沒除息」（每年 3～7 月，公司公布新股利後官方就會換成新的那一次）
- 第 284 輪 處置／注意股少 2 個交易日以上、除權息事件少 1 天以上沒有收到時，網站上方寫停在哪一天（原本只有 `check` 看得到，網站像是處置股變少）；`check` 也會寫除權息事件落後與 10 個交易日以前的缺口
- 第 285 輪 上一項的提醒：`collect --date` 補舊日期後不會誤寫除權息事件停在舊日期；補到那次沒有匯出成功時，下次收集會補匯出；`check --days` 小於 10 也會寫更早的缺口
- 第 286 輪 隔一週以上沒收集時，先跑 `collect` 再跑 `collect --catch-up`，中間的除權息也會補（原本會漏掉又沒有提醒）；手動執行 `events`、`revenue`、`futures` 時，日期或年月打錯會直接說明，跑完會提醒要執行 `export`
- 第 287 輪 上一項改成 `collect` 從上次查到的日期查起，中途失敗、被中斷，或先用 `history` 補行情，都不會漏掉除權息
- 第 288 輪 每晚請直接執行 `collect --catch-up`：不帶參數的 `collect` 不會更新除權息預告，當天先跑過它，之後的 `--catch-up` 也不會再抓預告
- 第 289 輪 泡泡圖的「漲潮」等象限字不再壓在泡泡名稱上；搜尋「台積電(2330)」這種括號寫法找得到，搜尋「大盤」「加權指數」「櫃買指數」可以直接到指數走勢；手機的選股條件收合時寫明「加條件」
- 第 290 輪 月營收「近 36 個月」的提示框不再寫成別的月份；只貼「(2330)」或「4971IET-KY」也找得到；已在今日總覽時搜尋「大盤」會回到最上面
- 第 291 輪 年初有一個程式檔沒下載到時，不會整站停在「載入中…」；貼在句子裡、尾端多了標點的連結會打開正確的畫面；資料讀完前先打的搜尋字，讀完就列出結果
- 第 292 輪 電腦寬度的表格放不下時，右邊也會淡出，提示可以往右捲（例如 ETF 列表的規模、受益人數）；選股與成分股排序中的欄名會寫 ▼ 或 ▲
- 第 295 輪 上市「除權息」的官方表只有合計金額，現金股利與配股改用除權息預告補；用預告算出的權值＋息值和官方相同才補（第 296 輪起），對不上或沒有預告的照舊寫「--」「有」
- 第 297 輪 主動 ETF 持有的股票配股除權時，除權日以前的張數先換成配股後的，持股頁、個股頁與排行的增減不再把配股算成增持；倍數用官方每千股配股，上市純配股用權值換算，不能確定的（上市除權息沒有預告、減資、分割）不換算
- 第 300 輪 加權本益比的每天市值改用當天的發行股數（目前股數 × 當天發行股數 ÷ 最近一天發行股數），面額變更、配股前的市值不再放大，一年位置才正確；現值不變。配股除權到新股上市的幾週，發行股數還沒更新，那幾天的市值會暫時偏小
- 第 302 輪 即將除權息的試算提示與今日頁說明寫明「當天才買入的沒有這次股利，要在前一個交易日收盤時持有」；搜尋找得到「停止融資」「停止融券」「暫停先賣後買」「變更交易方法」「全額交割」，名詞說明補上停券對原有融券的影響
- 第 305 輪 搜尋與比較頁的加入欄不比對名稱的「*」「-」，打「矽力-KY」「世芯KY」找得到；比較頁等線圖程式庫載完重畫時，留著正在打的字與焦點
- 第 307 輪 個股頁頁首、自選頁、今日頁的未實現損益都直接寫「不含已領的股利」（算法不變）；搜尋找得到「折價」「收益平準金」，名詞說明「發行人」補上 ETF 配息的來源
- 第 308 輪 名詞說明「發行人」補上收益平準金是什麼
- 第 309 輪 用瀏覽器翻譯網頁後，移除自選、上一檔／下一檔、跳到卡片、存回持股仍有反應；高對比模式看得出選中的按鈕與線圖色塊；證交稅期限的提醒一律用台灣日期
- 第 310 輪 高對比模式也看得出搜尋清單選到哪一列，以及籌碼因子、錢流、基本面的長條
- 第 258 輪 上櫃轉上市的股票，以前的減資、面額變更仍會算進還原價；配息表超過 12 次先收合，跨年的填息日寫年份
- 第 157 輪族群到個股：泡泡圖回放到過去日期時，成分股卡最上面寫圖上那一天的族群數字，並寫明下面是最新資料。法人資料日比行情早時，總覽類股漲跌、錢流、個股頁的類股漲跌都寫出日期。一檔占族群市值一半以上時，`latest.json` 的族群多 `rest` = 扣掉那一檔後的市值加權漲跌 %（算法同 `chg_1d`），清單寫「其餘」。清單可切「漲跌、成交占比」：5 日、20 日 = `frames` 的每日漲跌連乘（起點同類股指數的 5 日、20 日；除權息用參考價，不算下跌；停牌當天算 0%）；占比 = 族群成交額 ÷ 34 個類股成交額合計（每檔股票只屬於一個類股，不含 ETF），第二行是前 19 日平均。選股加「族群」條件（網址 `gp=分組:名稱`，分組是 `industry`、`chain`、`concept`；不含子類別；找不到的族群不套用並寫出來），成分股卡可直接帶到選股。總覽 20 日新高、新低家數連到選股，條件是收盤高於（低於）前 20 個收盤，家數相同。
- 第 156 輪除權息當天與自選事件：股票除權息當天，個股頁首照寫漲跌（和參考價比，同自選、排行、K 線圖例），「昨收」寫真正的前一日收盤，另外寫明參考價與每股現金股利；ETF 除息日維持不比價。資料日當天除權息的股票與 ETF 在 `latest.json` 多 `xd`（`[類型, 每股現金]`，只有除權是 0、沒有拆開現金是 null），自選名稱旁標「息／權／權息」，除權息卡列出估計可領金額；今日損益不加股利。過了除權息日（台灣日期）的預告不再寫「即將」。自選事件卡分「資料日新出現」與「前幾天」，並列最新一個發言日的重大訊息主旨（每檔最多 2 則）。90 天內有股本變動的股票，自選與選股不列淨值比位置，同個股頁。
- 第 155 輪 ETF：個股頁與 ETF 列表加規模（估）＝ 每週集保庫存單位數 × 當天收盤（`latest.json` 的 `etfs.rows` 的 `sz` 億元、`su` 單位數 4 週變化 %，已換算分割；`etfs.sd` 集保資料日），外幣計價、剛上市、集保週前 7 天內剛分割的不估計；有持股資料的主動 ETF 改用投信公布的淨資產（`szd` 持股日）。主動 ETF 持股頁加單位數 5 日、20 日（`sum.u5`、`u20`）與近 20 日折溢價平均、最低、最高（`sum.p20`）。股權分散：兩週中間有分割、合併的 ETF，和集保庫存合計差 3% 以上的股票（個股 `sh.q`，規則同選股的持股超過 1,000 張比率變化），比例的變化寫「--」並說明原因。沒有最新行情的 ETF 也留 `etfp/` 檔並列進 `gone`（`e` = 1），搜尋得到、個股頁打得開，不列入 ETF 列表。ETF 篩選與搜尋把「高股息」「高息」當作同一種說法，搜尋可直接開「高股息 ETF」「主動式 ETF」，原有結果的順序不變。
- 第 154 輪 K 線與走勢圖：法人「區間累計」遇到面額變更、減資時，之前的張數先用官方換算倍數（`mg.k`，和融資、借券同一份）換成現在的張數，沒有官方倍數的寫明日期、直接相加；週／月 K 那一根的成交量與法人合計同樣處理。週／月 K 第一根的漲跌寫「--」並寫資料從哪天起。MACD 不到 35 根不畫、前 34 根留空（和技術面卡同一個門檻）；MACD、KD、RSI 與期貨法人未平倉圖的圖例寫當天數字。成交量加 5 日、20 日均量（只有日 K），張數刻度 1 萬以上寫「10萬」。今日頁加權指數卡的「看走勢圖」展開收盤、MA20、MA60（`ix.json`，60 日／120 日／全部）；櫃買指數沒有歷史資料，沒有走勢圖。換指標、融資／融券、還原／原始時保留正在看的區間
- 第 147 輪補法說會日期：漏收後依日期補抓的公告沒有條款與事實發生日；`collect --catch-up` 對近 14 天的法說會公告逐則查公開資訊觀測站的詳細資料（`t05st02_detail`），只補 `clause`、`fact_date` 兩欄，不存說明與發言人。每則 1 次請求、間隔 3 秒，失敗下次執行再查。
- 第 151 輪領息：自選「持股」下方加「近一年股利」卡（`#/watch/dv`）＝ 過去 365 天的除息紀錄（算法同個股頁「近一年現金股利合計」；今年除息比去年早時，這張卡仍計入過去 365 天的每一次，個股頁可能不含去年那次，見第 257、258 輪）× 現在的股數，每次元以下捨去；列出合計、÷ 市值、÷ 成本、各除息月份、今年每股現金比去年少的、配息是前三年平均 1.5 倍以上的。打開「持股」才讀個股檔，同時最多 4 檔；讀不到、官方表沒有拆開現金與配股、外幣、沒有收盤價的列出名稱、不計入。不是預估，未扣稅費，只在瀏覽器裡計算。持股表市值下方加占比（分母不含外幣與沒有收盤價的）。除權息試算的二代健保補充保費，ETF 只寫整筆配息都計入時的上限（實際依配息組成，以發行人的收益分配通知為準），股票不變。
- 第 150 輪選股與處置：選股加「持股超過 1,000 張比率 4 週增加 ≥ 0.5／1／2 百分點」（`screen.json` 的 `kh4`，比的是 `shd` 和 4 週前那一週 `shd4`；缺其中一週，或兩週的集保庫存合計差 3% 以上，寫「--」、不列入）；選股結果和上次（同一個瀏覽器、相同條件、較早的資料日最後看到的）名單比，標「新進」、可只看新進，並列出不在這次名單的股票（localStorage `tw.scrSeen`，最多 20 組條件，不送出）；今日、個股、自選、工具頁與選股的處置，下一個交易日就不在處置期間時寫「最後一天」（依休市表）。
- 第 148 輪季報來源：每晚收集的季報、資產負債表改用證交所 `t187ap06_L_{業別}`、`t187ap07_L_{業別}` 與櫃買 `mopsfin_t187ap06_O_{業別}`、`mopsfin_t187ap07_O_{業別}`（`twstock/collectors/openfin.py`；6 個業別各 1 份，收集期間每晚 24 個請求，原本 4 個）。資料集只有最新一期，每列依自己的年度、季別判斷，不是要收的那一季就略過，還停在上一季時寫入 0 家、不算錯。任一業別失敗或欄名改變，該市場整份不寫入。保險業的「營業收入」不是收入（和營業成本、營業費用相加才等於營業利益），`revenue` 維持 NULL；金控的淨收益用「利息淨收益＋利息以外淨收益」確認後才寫入。手動回補（`history`）仍用 mopsov。 收齊後每月再收 1 次最近一季（24 個請求），補上後來才上市的公司與更正；窗口外補收的不記首次收錄日。
- 第 139 輪族群漲跌幅：類股、產業鏈、概念股的漲跌幅由成交額加權改為市值加權，和證交所類股指數同一種算法：Σ（漲跌前的市值 × 漲跌幅）÷ Σ 漲跌前的市值，漲跌前的市值 =（收盤 − 漲跌）× 當天發行股數，除權息當天是參考價。沒有成交的股票漲跌算 0、市值照算；停牌沒有資料的日子不算；沒有股數的不算。本站類股含上櫃，官方只有上市；除息當天官方指數會因現金股利下降，本站不會。`latest.json` 的 `groups.*.frames` 每天多兩個值：漲、跌家數（只算有成交的），寫在清單、泡泡說明與成分股卡；一檔市值占族群一半以上時，`big` 是那一檔的代號與占比（最新一天），寫在清單名稱下面與成分股卡，例如產業鏈「醫療器材」的台達電；總覽的資金象限寫明「近 5 日法人買賣超，不是股價漲跌」。
- 今日頁法人買超／賣超表與錢流標示「估算，不含 ETF」；三大法人卡的官方值含 ETF 與權證避險，兩者口徑不同。
- 加權指數取自證交所 MI_INDEX（與上市行情同一個請求）；櫃買指數取自櫃買 `indexInfo/inx`（月查詢，可查歷史），缺的月份由 `collect --catch-up` 或 `history --only tpex_index` 補。
- 處置／注意股取自證交所 OpenAPI（`announcement/punish`、`announcement/notice`）與櫃買 OpenAPI（`tpex_disposal_information`、`tpex_trading_warning_information`），端點只有近幾日，錯過無法回補（注意股例外，見下）；`--catch-up` 每個交易日 15:00 後、19:00 後各抓一次；不在股票清單的權證、可轉債不寫入。第 16 輪：證交所 OpenAPI `announcement/notice` 實測一直只回傳空白佔位列（第 1～15 輪上市注意股 0 筆），上市注意股改查證交所網站「公布注意交易資訊」（`www.twse.com.tw/rwd/zh/announcement/notice`，每次查最近 30 天，漏收的日子下次收集會自動補上，每天多 1 個請求）；原因去掉網頁的 HTML 標籤。收集輸出分市場（「處置 上市 a／上櫃 b 筆、注意 上市 c／上櫃 d 筆」），上市注意 30 天內 0 筆、上櫃注意 0 筆時多印一行提醒（只提醒，不算失敗）。第 17 輪：收集輸出的上市注意數字標「（近 30 天）」；證交所網站（上市注意）抓取失敗時只略過上市注意並印警告，上櫃與上市處置照常寫入（下次收集會補最近 30 天）；OpenAPI 4 個來源任一失敗仍整批不寫。第 220 輪：上櫃注意股也加查櫃買中心網站（`www.tpex.org.tw/www/zh-tw/bulletin/attention`，每次查最近 30 天，多 1 個請求），漏收的日子自動補上；失敗時只印警告，仍寫入 OpenAPI 的最新一天。
- 排行預設只列成交額 ≥ 0.5 億的股票，避免冷門股佔據；可在排行頁調整門檻。
- 個股價格預設**還原**（向後還原，最新收盤不變）：除權息、減資、面額變更以官方參考價 ÷ 事件前收盤為係數，事件之前的開高低收乘上之後所有事件係數的乘積。上市事件取自證交所 TWT49U、TWTAUU、TWTB8U，上櫃除權息取自櫃買除權除息計算結果表，上櫃減資、面額變更以「收盤 − 官方漲跌」反推。現金增資除權也依官方參考價調整。K 線可切換「原始」；52 週高低與技術面訊號一律用還原價；成交量、法人張數未還原。第 19 輪：除權事件依官方「減除股利參考價」（只扣股利、不扣現金增資，存在 `price_events.div_ref`；減資、面額變更沒有這一欄）分類，匯出 `ev[].k`：等於參考價 `s`（沒有現增，圖例「除權（配股）」）、等於前收 `c`（只有現增，標記「現增」、圖例「除權（現金增資）」）、其他 `sc`（股利＋現增，「權息」圖例「除權息（含現金增資）」）；容差 0.005 元，只對「權」「權息」，沒有值時照舊寫「除權」。週／月 K 的事件標記寫事件日（例如「2/24 現增」「6/10 息・6/24 權」），圖例第一欄寫「2026-02-23 當週」「2026-02 月」；「原始」價的週／月 K 那一根含事件時，前一根收盤先乘上每筆事件的參考價 ÷ 前收再相減，漲跌幅和「還原」相同（6669 週 K 2026-08-31 由 −64.38% 改為 +6.26%）。第 18 輪：K 線下方的子圖可切換 MACD／KD／RSI（預設 MACD，瀏覽器記住選擇；ETF 頁只有 MACD）。KD(9,3,3)：RSV = (收 − 9 日最低) ÷ (9 日最高 − 9 日最低) × 100（最高 = 最低時 50），K = 2/3 前 K + 1/3 RSV，D = 2/3 前 D + 1/3 K，起始 50；RSI(14) 用 Wilder 平滑（前 14 個漲跌先平均）；無成交日以前一個收盤畫一字線一起計算；KD 子圖虛線 20、80，RSI 虛線 30、70。技術面卡在原本 6 項下方加「動能（不計入多空）」一行（K、D、今日交叉、RSI 與區間），**不影響「偏多／偏空」**；不足 9／15 根寫「資料不足」。KD、RSI 在急漲急跌時會長時間停在低檔或高檔、交叉反覆出現，只寫數值與區間，不寫買賣建議。匯出端 `twstock/export.py` 的 `calc_kd`、`calc_rsi` 和 `site/stock.js` 的 `calcKD`、`calcRSI` 是同一套公式，改一邊要改另一邊（`tests/test_iter18.py` 會比對）。日線未滿一年時顯示「區間高／低」與起始日。第 22 輪：技術面訊號的 MACD 柱依昨、今柱值的正負寫「MACD 正柱加長／正柱縮短／負柱縮短／負柱加長／柱由負翻正／柱由正翻負」（柱值相同寫「柱持平」），偏多／偏空的歸類照舊只看柱值是否比昨天大。
- 個股頁近期表現（第 23 輪，「走勢」分頁 K 線與技術面訊號之間；`stocks/{代號}.json` 的 `pf` = [[區間, 基準日, 本股 %, 指數 %, 差距], ...]）：區間 5、20、60、120 日（基準日 = 全市場往前第 N 個交易日）、`y` 今年以來（前一年最後一個交易日）、`w` 52 週（資料日往前 365 天以前的最後一個交易日，同 52 週高低）。本股用還原收盤（含股息；今天無成交時用最後成交收盤，表頭寫最後成交日），上市比加權指數、上櫃比櫃買指數（價格指數，**不含股息**，長區間的差距會偏向個股）；差距 = 本股 − 指數（百分點）。5、20、60 日和選股的 `r5`、`r20`、`r60`、`rs20`、`rs60` 用同一個函式（`period_return`、`index_return`），數字相同。基準日時還沒有成交的區間寫「--」，並加一列 `s`「上市以來」（上櫃寫「上櫃以來」）：從本站第一個成交日的收盤起算，不是承銷價；本站日線從 2025-10-30 起，復牌或轉換為控股公司的股票也從第一個成交日算。停牌、下市（最後一列不是資料日）的股票沒有 `pf`、不顯示；ETF 頁不顯示。
- 個股頁股利與填息（第 24 輪，「基本面」分頁季報卡之後；`stocks/{代號}.json` 的 `dv`，舊到新，沒有紀錄是 `[]`）：資料表 `price_events` 的 `div_total`（權值+息值）、`div_cash`（每股現金股利）、`stock_div`（每千股無償配股），只有證交所 TWT49U、櫃買 exDailyQ 兩個來源有值；上市的官方表只有權值+息值，所以上市「息」的現金股利 = 權值+息值，上市「權」「權息」的現金股利、配股數是 NULL（畫面寫「--」或「有」，滑過可看合計）。列入除息、除權息，以及純配股的除權（`k` 為 `s`、`sc`；只列、不算填權）；只有現金增資的除權不列。填息日 = 除權息日起（含當天）第一個收盤 ≥ 除權息前收盤的交易日，原始價、不設期限，`n` 從除權息日當天算第 1 天（無成交日也算）；還沒填息就遇到之後的配股、減資、面額變更或上櫃反推的股本變動時寫「不再比較」（`x` = [日期, 原因]）。ETF 的除息另存 `etf_events`（只收兩個來源的「息」），本輪只入表、網站還沒有使用。
- 個股頁法人合計（第 24 輪）：`stocks/{代號}.json` 的 `insti.n` = 官方三大法人合計（股數）÷ 1,000 四捨五入，和外資、投信、自營各自四捨五入後相加可能差 1 張；週、月 K 是每日合計相加（圖例寫「合計（每日相加）」）。舊的 JSON 沒有 `n` 時畫面照舊三者相加。
- 漲跌：除權息、減資、面額變更當天以「收盤 − 參考價」計算，參考價依升降單位四捨五入（與官方一致，例如 2,614.99 → 2,615；還原係數仍用未取整的官方值）；上市股前一交易日無成交時，以最後成交日收盤計算並標示「相對 MM/DD 收盤」；官方未提供漲跌且找不到對應事件（例如停止買賣後恢復交易）時顯示「不比價」，漲跌家數算平盤。板塊泡泡圖的漲跌幅也用這個值。
- 除權、減資、面額變更等股本變動（參考價變動 10% 以上）後 90 天內，個股頁的本益比、殖利率會加註「官方值可能尚未調整」：官方值的 EPS、股利可能仍是舊股本的數字。本益比、殖利率卡會顯示資料日（例如「資料 10/30」）；官方沒有提供時標示「官方未提供」。
- 月營收：第 9 輪起從每月第一個交易日開始，`collect --catch-up` 每天第一次成功收集時抓已公布的公司（只補資料庫還沒有的公司，同一天只抓一次），直到該月家數達前一月的 98% 為止（約 10～12 日），之後到月底 0 個請求；`collect --date`、`history` 也收前一個月。月初官方檔案只有標題列時寫入 0 家，不是錯誤。
- 月營收匯出最近 36 個月，沒有官方累計的月份，累計年增以完整歷史計算；「新高」= 高於之前所有月份，且至少有 2 年資料。
- 季報（第 10 輪，資料表 `quarterly_financials`）：每晚收集從第 148 輪起取自證交所、櫃買 OpenAPI，手動回補取自公開資訊觀測站舊站 mopsov「綜合損益表彙總」（`ajax_t163sb04`，每季每市場 1 個請求，含一般業、金控、銀行、證券、保險、其他業 6 張表；上櫃通常只有證券、一般業）。存**年初至今累計值**（千元；EPS 元），單季在匯出時相減：Q1 = Q1 累計，Q2～Q4 = 本季累計 − 同年上一季累計（Q4 = 全年 − Q3 累計），上一季缺時單季為 null（不以累計頂替）；期中有增資或減資時，相減的 EPS 會和公司公告的單季 EPS 略有差異。金融業沒有毛利（`gross_profit` 為 NULL）；銀行沒有收入合計欄、115 年起保險沒有收入欄，`revenue` 為 NULL，不自行加總。只寫入 `stocks` 已有的股票。第 15 輪：`stocks/{代號}.json` 的 `fin.c.eb` = 最新一季的去年同期累計 EPS（沒有去年同期為 null；`c.ey` 不變），個股季報卡的累計 EPS 年增依它判斷「基期低」「轉盈」，門檻同單季（0.1 元）。
  - 收集窗口（季底後第 15 天～金融業截止 + 7 天）：Q1 4/15～6/06（一般業 5/15、金融業 5/30 截止）、Q2 7/15～9/07（8/14、8/31）、Q3 10/15～12/06（11/14、11/29）、年報 次年 1/15～4/07（3/31）。窗口內 `collect --catch-up` 每天第一次成功收集時抓上市、上櫃各 1 次（第 148 輪起每個市場 6 個業別，損益與資產負債共 24 個請求；`collect_runs.detail` 的 `financials_on` 記錄日期，同一天不重抓；0 家也算成功），收齊後不再抓；窗口外 0 次。`collect`、`collect --date` 在該日所在窗口內、未收齊時也收（不看 `financials_on`）。`--no-revenue` 不影響季報。
  - 收齊條件：總家數 ≥ 上一季 × 98%（上一季沒有資料時不算齊），而且金融業（金控、銀行、證券、保險）家數 ≥ 上一季，或今天已過金融業截止後的第一個交易日。
  - `first_seen`（「本站收錄」日期）只在日常收集第一次寫入時記錄；`history --only financials` 補抓的列為 NULL，畫面不顯示。公司更正累計值時 MERGE 更新、`first_seen` 不變；只有更正、沒有新增公司的那一次收集不會觸發匯出（下次有新資料或手動 `export` 時更新）。窗口外的更正用 `history --start … --only financials --force` 重抓。
  - `stock_fundamentals.eps` 未使用（全部為 NULL；官方本益比已含 EPS 資訊）。
  - 個股頁「季報」卡（`stocks/{代號}.json` 的 `fin`，沒有任何季報的股票沒有這個鍵）：`t` 最新一季業別（`ci` 一般業、`fh` 金控、`basi` 銀行、`bd` 證券、`ins` 保險、`mim` 其他）；`q` 近 8 季（有資料的季別，舊到新）`[季別 YYYYQQ, 單季 EPS, 單季 EPS 年增 %, 毛利率 %, 營益率 %, 單季營收（千元）]`；`c` 最新一季 `{e 累計 EPS, ey 累計 EPS 年增 %, fs 本站收錄日}`；`e4` 近 4 季 EPS（本季累計 + 去年全年 − 去年同季累計，四項缺一為 null）、`e4p` 一年前的近 4 季 EPS。年增在去年同期 ≤ 0 時為 null（畫面寫「轉盈」或 `--`）；百分比四捨五入（ROUND_HALF_UP）到 1 位。卡片顯示單季 EPS、累計 EPS、毛利率（只有一般業）、營益率（有值才顯示）、近 4 季 EPS 與一年前，以及近 8 季單季 EPS 柱狀圖（紅／綠 = 比去年同季增加／減少，灰 = 無法比較）。第 23 輪：一般業加 `nm` = 稅後淨利率 %（和 `q` 逐季對齊；單季歸屬母公司業主的淨利 ÷ 單季營收，不含非控制權益，部分網站用合併總淨利，數字會不同；極端值照實顯示），卡片排在營益率之後、副行寫去年同季；其他業別沒有 `nm`，不顯示。
  - 估值旁的獲利說明一行：近 4 季 EPS > 0，而且一年前 ≤ 0 或現在 ≥ 一年前 × 1.5 時，顯示「近 4 季 EPS 一年前 X 元 → 現在 Y 元（N 倍）：本益比會因獲利增加而下降，位置低不代表股價便宜；請看下方季報卡的單季 EPS 是否已經轉弱」。
- 台指期分 K 尚未支援。期交所只提供近 30 個交易日的逐筆成交檔，需要時可由逐筆資料合成。
- 台指期與期貨三大法人：來自期交所官方 OpenAPI，它只給最新一天，**漏收的日子補不回來**。那幾天 `collect`、`check` 列為「補不到」，不算異常，也不用再執行；圖上少一根，增減會寫明和哪一天比，籌碼因子的訓練與回測略過。只有自己執行 `futures --start` 才會向原網站（www.taifex.com.tw）問一次；它從 2026/12/30 起對程式回 403。
- 往前補抓日線時，請用同一區間執行 `python -m twstock events --start …`，否則補抓區段的價格不會還原。
- 融資融券：上市取自證交所 `MI_MARGN`（`selectType=ALL`）、上櫃取自櫃買 `margin/balance`，每市場每日 1 個請求；同市場當天行情還沒有時不發請求。當天 22:00 前還沒公布記「尚未公布」，之後才算異常。**今日頁「信用交易」卡的頭條是股票口徑（不含 ETF）**：官方「信用交易統計」含 ETF，只列融資金額一行並註明「官方，含 ETF」；ETF 另列一行「ETF 另計（不計入上方）」。官方融資、融券張數不顯示，因為 ETF 會讓方向失真（例：2026-11-03 官方融券 +63,031 張，其中 00406A 一檔就 +65,270 張，股票本身只 +6,876 張）。增減 = 官方每列的今日餘額 − 前日餘額。
- 融資使用率 = 融資餘額 ÷ 限額（上市用「次一營業日限額」、上櫃用「資限額」），截斷到小數 2 位，限額 0 或空時顯示 `--`；券資比 = 融券餘額 ÷ 融資餘額。上市註記 O 停止融資、X 停止融券、@ 融資分配、% 融券分配、! 停止買賣，表示**次一營業日**的狀況，個股頁加註；上櫃備註存原文，只解讀 O、X。個股頁「無信用交易」表示該股不在融資融券清單，與融資 0 張不同。
- 融資融券排行（排行頁）：融資增加／減少（可切換估算金額與張數，預設估算金額 = 張數 × 1,000 × 收盤，**是估算，不是官方融資金額**）、融資增加率、融券增加／減少、券資比、融資使用率，可切換 1 日／5 日。融資增加率的基期（1 或 5 日前餘額）至少 1,000 張；券資比只列融資 1,000 張以上。面額變更、減資時，官方會把融資融券餘額換算成新單位（例：寶雅 5904 2026-08-10 面額 10 元改 1 元，融資 594 張 → 前日餘額 5,940 張）：網站以「事件後第一天的官方前日餘額 ÷ 前一天餘額」為換算係數，5 日增減與個股圖的「還原」都用換算後的值；除權不換算。個股頁 K 線組新增「融資／融券餘額」圖（`stocks/{代號}.json` 的 `mg`：與日線對齊的官方原始餘額，`k` 為換算紀錄），和 K 線同步拖曳，跟著「還原／原始」切換。今日頁信用交易卡加「看排行 →」，並註明維持率的參考值是經驗值、非官方門檻。
- 借券賣出（第 11 輪，資料表 `sbl_trades`、ETF 另存 `etf_sbl`，2025-10-30 起）：上市取自證交所 `TWT93U`、上櫃取自櫃買 `margin/sbl`，每市場每日 1 個請求，排在融資融券之後；同市場當天行情還沒有時不發請求。存「借券賣出」6 欄（前日餘額、當日賣出、當日還券、當日調整、當日餘額、次一營業日可借券賣出限額，**單位股**）與備註原文，融券欄不重複存；匯出、畫面一律換成張（四捨五入，正負對稱）。**借券資料晚上 8 點半以後才有**：回應日期不是當天（前一個交易日）或沒有資料列都當成尚未公布，22:00 前記「尚未公布」，之後才算異常；證交所 22:30 的第二版（加入次日轉上市的股票）不重抓。「前日 ＋ 賣出 − 還券 ＋ 調整 ＝ 餘額」不符時照存並印警告。`check` 多「上市借券」「上櫃借券」兩行。發行股數存在 `stocks.shares`（`update_industry` 一併寫入：上市「已發行普通股數或TDR原股發行股數」、上櫃 `IssueShares`；**只存目前股數，沒有歷史**）。個股頁融資融券圖加第三條線「借券賣出」（`mg.lb`，獨立座標軸，所以融券線不會被壓平），並加「借券賣出餘額」「借券占股本」指標卡（`stocks/{代號}.json` 的 `sbl`：`d` 資料日、`lb` 餘額、`l1`／`l5` 1 日／5 日增減（張；5 日前依面額變更換算）、`lp` 占股本 %（沒有股數不輸出）、`lx` 借券 ÷ 融券倍數（融券 0 不輸出）、`nt` 備註）。排行加「借券賣出增加」（依估算金額 = 張數 × 1,000 × 收盤，1 日／5 日）與「借券占股本」，不含 ETF。今日頁信用交易卡加一行上市、上櫃股票的借券賣出餘額合計、1 日增減與融券的倍數（`latest.json` 的 `sbl`：`{市場: {d, lb, l1, n}}`，股票口徑、先加總股數再換算張數）。**借券賣出包含避險、套利（ETF、權證、可轉債避險），不等於看空，只能當作空方部位的上限**；占股本用目前股數。第 12 輪：ETF 借券上線。`latest.json` 的 `sbl_etf`（`{市場: {d, lb, l1, n}}`，上市、上櫃 ETF 各自的最新借券日，先加總股數再換算張數），今日頁信用交易卡另一行「ETF 借券賣出」（上市、上櫃分開寫，附「多為造市、套利與避險，不等於看空」）；ETF 頁加借券兩欄（見 ETF）。個股頁融資融券圖單位文字加「右側刻度只適用融資；融券、借券各自縮放，數值看圖例」。
- 外資及陸資持股（第 29 輪，資料表 `foreign_holdings`）：上市取自證交所 `MI_QFIIS`（外資及陸資投資持股統計，`selectType=ALLBUT0999`）、上櫃取自櫃買 `insti/qfii`（僑外資及陸資持股比例），每市場每日 1 個請求，排在借券之後；同市場當天行情還沒有時不發請求；回應日期不是當天或沒有資料列都當成尚未公布。存官方的發行股數、外資及陸資持有股數（股）、持股比率、尚可投資比率、法令投資上限比率（%），只存股票（ETF 略過）。櫃買每天 18:00、22:00 各更新一次，22:00 前收到的資料不會重抓。`check` 多「上市外資持股」「上櫃外資持股」兩行。若外資持股請求連續失敗、主機被標記，同一次收集後面的同主機請求（例如上市注意股、除權息事件；櫃買則為櫃買指數、櫃買事件）會略過，下一次排程補齊。個股 JSON 的 `fh` = 持股比率 %（和 `prices.d` 對齊，沒有資料為 null；沒有任何資料的股票不輸出）。個股頁「籌碼」分頁法人組加「外資持股比率」卡（最近有資料那天的比率，5 日、20 日變化的單位是百分點）與持股比率圖。比率以當日發行股數為分母，增資、減資時會跳動；外資含陸資，名稱照官方。
- 集保股權分散（第 43 輪，資料表 `share_distribution`）：取自集保結算所開放資料 `getOD.ashx?id=1-5`（CSV，全市場一週一份，約 2.4 MB；沒有日期參數，只有最近一週，不能回補，從上線起逐週累積）。`collect --catch-up` 在「最近一個過完、有交易日的週」還沒入庫時抓 1 次（通常是週六登入補跑或週一晚上，每週約 +1 個請求；官方還沒更新時當天不再抓、隔天再試）；`collect --date`、`history`、`events` 不抓。附屬查詢不重試、不標記主機，失敗只印 ⚠️，不算異常、不通知。資料日以官方檔為準（週五休市就是週四），比較以「週」為單位。寬表一檔一週一列，存 1～16 級人數與股數（16 = 差異數調整）與 17 級合計，不存官方比例；合計驗算（人數 1～15 級和 = 合計；股數 1～15 級和 − 16 級 = 合計）不符的代號略過。只收 `stocks`、`etfs` 表已有的代號（特別股、受益證券不收）。寫入新的一週算有新資料、觸發匯出。個股 `stocks/{代號}.json`、ETF `etfp/{代號}.json` 加 `sh` = `{d, b, k, m, r, n, bn, z}`（近 52 週，舊到新）：`b` 持股超過 400 張（12～15 級）、`k` 超過 1,000 張（15 級）、`m` 超過 50 至 400 張（9～11 級）、`r` 50 張以下（1～8 級）的股數比例 %（÷ 17 級股數，整數運算四捨五入到 2 位），`n` 總人數、`bn` 超過 400 張人數、`z` 未滿 1 張人數；沒有資料時不輸出鍵。個股頁「籌碼」分頁在法人買賣超之後加「股權分散」一組：4 張卡（超過 400 張、超過 1,000 張、50 張以下、股東人數；ETF 寫受益人數），1 週、4 週變化以上一筆、往前第 4 筆有資料的週計；累積 2 週後才畫兩張週圖（持股比例、人數；固定近 52 週，不跟圖表區間連動）。大戶包含外資、法人、ETF 與公司大股東；比例的變化只描述持股結構，不代表之後的走勢。
- 大盤融資維持率（**自算、非官方**）= Σ(融資張數 × 1,000 × 收盤) ÷ 官方融資金額，分子含股票與 ETF；當日無成交用最近一次收盤；有收盤的融資張數 ÷ 官方融資張數（涵蓋率）不足 99% 時顯示「資料不足」。
- ETF：代號 `00` 開頭、4～6 碼、數字後最多一個英文字尾（例：0050、00878、006201、00406A、00679B）；ETN、受益證券、TDR、權證、特別股不算。ETF 存在獨立的資料表（`etfs`、`etf_daily`、`etf_margin`），`stocks` 表沒有任何 ETF。行情取自與股票同一個 `MI_INDEX`／`dailyQuotes` 回應，**每日不增加請求**；歷史需用 `history --only etf` 補抓。ETF 頁（`#/etf`）列出全部 ETF 的收盤、漲跌、成交量（張）、成交額（億）、融資融券餘額與增減（張），可依成交額、漲幅、跌幅、融資增減、融券增減排序並篩選上市／上櫃。**ETF 不計入**首頁家數與成交額、類股／產業鏈／概念股資金流與泡泡圖、排行、法人估算、股票口徑的融資融券；只計入大盤融資維持率的分子。上市官方三大法人金額本來就含 ETF。第 12 輪：ETF 頁加「借券餘額」「借券增減」兩欄（張；`latest.json` 的 `etfs.rows.*.lb`、`l1`，沒有借券資料顯示 `--`），排序加借券增加、借券減少、借券餘額。第 15 輪 ETF 個股頁：`site/data/etfp/{代號}.json`（`latest.json` 的 `etfs.rows` 每檔一個，已下市的不匯出；247 天約 9～17 KB、363 檔合計約 4.5 MB），內容 `prices`（完整日線，格式同個股；**原始價**，量為張，`ch` 為官方漲跌）、`gx`（上市 ETF 推測的價格調整日）、`margin`、`sbl`、`mg`（同個股的融資融券、借券格式；沒有占股本）。搜尋（股票在前、ETF 在後，結果標「ETF」）、ETF 列表點列、`#/stock/{代號}` 都進入 ETF 個股頁；8 檔主動 ETF 的頁首有「持股 →」，持股頁有「行情 →」；其他 ETF 的 `#/etf/{代號}` 會轉到 ETF 個股頁。頁面只有「走勢」「籌碼」兩頁：K 線（日／週／月）、均線、量、融資融券與借券圖、MACD，以及融資融券、借券賣出卡；沒有還原切換、法人、基本面、估值、技術面訊號（第 20 輪起可加入自選，自選頁另列 ETF 表：收盤、漲跌、成交量、成交額）。價格**未還原除息**（本站沒有 ETF 除息資料），配息 ETF 在除息日會向下跳空，均線、MACD、52 週高低也用原始價。上市 ETF：前一個資料列有成交、官方漲跌有值，且「收盤 − 官方漲跌」和前一日收盤差 ≥ 0.005 元的日子記為推測的價格調整日：官方漲跌 0（不比價，多為除息）在 K 線標「息?」、`ch` 改為 null，漲跌不是 0（參考價改變，多為分割）標「調?」；只是推測，沒有配息金額。上櫃 ETF：櫃買的漲跌就是收盤 − 前一日收盤，除息日的漲跌含除息跌幅，無法辨識，不標示，頁首與 K 線旁註明。
- 主動型 ETF 持股：取自投信每日申購買回清單，間隔 3 秒：統一投信（`www.ezmoney.com.tw` 的 `GetPCF`）00981A、00403A、00411A、00988A；群益投信（`www.capitalfund.com.tw` 的 `CFWeb/api/etf/buyback`，第 7 輪）00982A、00992A、00415A、00997A。群益的明細只有股數與權重，**沒有市值**（資料庫存 NULL，不推算）。復華投信（`www.fhtrust.com.tw` 的 `api/assetsExcel`，第 103 輪）00991A、00998A、00409A、00418A，直接用持股日查詢，金額是台幣，持有的 ETF 和股票列在一起。**00406A（中信）與其他投信尚未支援**，ETF 頁標示「持股尚未支援」。日期以**持股日**為準：國內 ETF（00981A、00403A、00982A、00992A、00415A、00991A、00418A）當天傍晚公布當天的持股；跨境 ETF（00411A、00988A、00997A、00998A、00409A）晚一個交易日（11/03 晚上公布的是 11/02 的持股）。單位：台股為張（股數 ÷ 1,000）、海外股票為股，海外與期貨只在 ETF 持股頁顯示原文。持股頁（`#/etf/代號`）列淨資產、每單位淨值、股票權重合計、持股檔數、期貨，以及每檔的持有張數、權重、1 日增減、1 日權重變化、5 日增減、「新」與出清；個股頁「主動 ETF 持有」卡列出持有該股的已支援 ETF。統一、群益的 8 檔都是現金申購買回（復華 00991A 也是，另外 3 檔未查證）：申購的資金由經理人用來增加持股，**申購多的日子增持會偏多**（例：2026-11-04 00982A 單位數 +2.23%，31 檔增持中 24 檔的增幅在 1.1%～2.9%），所以張數增減不全是經理人看好或看壞。持股頁摘要、主動 ETF 彙總與今日小卡列出各檔「單位數 1 日」變化（相對前一持股日），可對照。權重變化另含股價漲跌的影響。個股頁「主動 ETF 持有」卡另列「投信買超中已收主動 ETF 的張數」：只計入國內 7 檔、持股日與法人資料日相同的 ETF（含新進與出清），同向且不超過投信合計時顯示百分比；投信買賣超（T86）含所有投信基金與 ETF。新增統一、群益或復華投信的主動 ETF：在 `twstock/health.py` 的 `HOLDINGS` 加一列（代號 → 基金代碼、delay、上市日、投信），再執行 `history --start 上市日 --only holdings`。**海外休市日**（跨境 ETF 當天沒有持股清單，例如美國感恩節）與**臺股臨時休市前一個交易日**（投信只公布彙總、沒有明細）會記在 `etf_holding_gaps`（復華的休市日是「查無資料」或淨資產為 0，過了生效日才記），`check` 視為正常並另列一行，不再請求；持股頁與 1 日增減以前一個有明細的持股日為準。臨時休市前一日的明細在生效日之前都當成尚未公布，所以當晚 22:00 後可能先顯示異常，隔天收集後自動消失。
- 主動 ETF 彙總（`#/etf/active`，今日頁另有增持、減持前 5 名小卡；第 7 輪）：把已支援持股的主動 ETF 最新一天的張數增減合計（只算台股），列出合計增持、減持各 20 名與被最多檔持有的 20 檔。**估算金額 = 各 ETF 張數增減 × 該 ETF 持股日收盤**（無成交用最近收盤），不是實際成交金額；沒有收盤的股票不列入增持、減持排行。各 ETF 用自己的最新持股日（跨境 ETF 晚一個交易日）；某檔當天還沒收到持股（持股日比同類 ETF 舊）時不列入，頁首標示「未更新」。標題列出已收的投信與檔數，頂端列出各檔單位數 1 日變化（多檔同時淨申購的日子，合計增持會偏多）。5 日張數 = 和往前第 5 個持股日比，這幾天內出清的也算（第 149 輪）。
- 市場寬度：今日頁成交額卡的漲跌家數改用**官方**（股票）：上市取自與行情同一個 `MI_INDEX` 回應的「漲跌證券數合計」（不增加請求）、上櫃取自櫃買 `afterTrading/highlight`（每日 +1 請求），2026-11-03 起，歷史不補；沒有官方家數時退回網站自算並註明。**官方與網站自算的差別**：上市官方「股票」欄不含 TDR、另列「無比價」，網站自算把 TDR 算成股票、無比價依參考價算漲跌，2026-11-03 網站自算多 3 漲 3 跌（上櫃一致）。市場寬度卡為自算（股票，不含 ETF，還原收盤）：站上 MA20／MA60 = 收盤 > 含當天的 20／60 日均價的比例，分母 = 當天有收盤且有 20／60 個以上收盤的股票；20 日新高／新低 = 收盤高於／低於前 20 個收盤；量能 = 當天成交額 ÷ 前 20 個交易日平均。
- 資料完整性：每個資料集分市場判斷。**齊全** = 筆數 ≥ max(下限, 近 20 日中位數 × 80%；主動 ETF 持股為 60%，因為經理人可能一次減少兩成持股)，且本益比、淨值比、殖利率的非空比例都 ≥ 50%。狀態：**正常**；**尚未公布**（當天 22:00 前還沒有）；**異常**（22:00 後或隔日仍缺、抓取失敗、欄位不符）；**休市**（不列入）。`collect --catch-up` 回傳 0 = 正常、尚未公布、休市或另一個程序正在執行；1 = 有異常；2 = 連不上資料庫（`history`、`export` 等指令連不上資料庫或資料表不存在時也印一行說明並回傳 2，不印 Traceback；連線失敗、磁碟滿回傳 1，按 Ctrl-C 回傳 130，也只印一兩行）。斷網時第 2 個主機只重試一次，之後的主機不再等待，並寫「連不上網路」。第 4 輪新增上市／上櫃 ETF、上市／上櫃融資融券 4 個資料集。第 5 輪新增上市／上櫃漲跌家數（2026-11-03 起）與 4 檔主動 ETF 持股 6 個資料集；持股在 ETF 上市日之前不算缺；跨境 ETF（00411A、00988A）的持股日晚一個交易日，公布日 22:00 後仍沒有才算異常。`check` 開頭列最後一次收集（時間、指令、有無新資料）與排程狀態（只看 `~/Library/LaunchAgents/com.twstock.collect.plist` 是否存在，不呼叫 `launchctl`；非 Mac 顯示「無法判斷」）；同一交易日所有資料集都缺時合併成一行；有異常時最後印建議指令（缺口 10 天內 `collect --catch-up`、30 天內加 `--days N`、更早用 `history --start`）。網站橫幅在「可能尚未收集」後提示「請在收集資料的電腦執行 python3 -m twstock collect --catch-up」。第 6 輪：主動 ETF 持股遇到投信確定沒有明細的日期（見「主動型 ETF 持股」），算齊全，涵蓋數含這些日期，`check` 另列「投信沒有持股明細（不算缺）」。第 9 輪：新增「上櫃法人金額」一列（2026-07-31 以前不判缺；上市「法人金額」一列只計上市）；「處置／注意股最後成功」之後加「月營收」一行：該月家數 ≥ 前一月 × 98% 為 ✅ 已齊；未達且今天是 1～10 日為 ⏳ 公布期間；已過 10 日但最後一次收集營收是今天或前一個交易日為 ⏳ 晚交公司陸續補進；其餘為 ❌（計入異常，建議執行 `collect --catch-up`）。第 10 輪：月營收一行之後加「季報」一行（例如「第 3 季財報 2026Q3：已收 404 家（前一季 1,984 家的 20%），金融業 3／38 家，⏳ 公布期間（一般業 11/14、金融業 11/29 截止）」；窗口內顯示該季，窗口外顯示最近一個窗口的季別）：收齊條件成立為 ✅ 已齊；窗口外未齊為 ℹ️ 收集期間已結束（**不計異常、不影響回傳碼**）；今天 ≤ 一般業截止後第一個交易日，或總家數已達 98% 且今天 ≤ 金融業截止後第一個交易日為 ⏳ 公布期間；最後一次收集季報是今天或前一個交易日為 ⏳ 晚交公司陸續補進；其餘為 ❌（計入異常，建議執行 `collect --catch-up`）。第 11 輪：新增上市／上櫃借券 2 個資料集（下限上市 800、上櫃 550 檔）。
- 交易日曆：優先用證交所官方休市表（`market_holidays`；官方一次只回傳一個年度，1～11 月是當年、12 月起是下一年（2026-12-02 實測）；當年有官方資料、而且最近一次抓取未超過 30 天時不重抓），抓不到時只印警告、不影響當次收集，沿用已存的官方表；沒有該年資料時用程式內的手寫表；都沒有時平日一律視為交易日並印警告，**每年年底請確認新年度的休市表**。
- 臨時休市（颱風假）：日期已過，且上市、上櫃行情、期貨、法人與融資融券都沒有資料、查詢都沒有失敗時，自動登記為臨時休市，不再算缺漏。判定錯誤時執行 `python -m twstock collect --date 該日`，查到資料就會移除判定。
- 網站的「更新於」是**最後一次收集到新資料的時間**，不是匯出時間；還沒有執行紀錄時退回資料寫入時間，並標示「（依資料寫入時間）」。`history` 補抓不算。依交易日曆資料落後時（交易日 18:00 前看前一交易日，之後看當天，台灣時間），顯示橘色提示；部分資料異常時顯示局部提示。分頁回到前景時會重新檢查，有新資料會提示重新整理，不會自動跳轉。
- 補抓舊日期（`collect --date`、`history`）不會覆蓋股票的名稱與市場別；只有最新日期的資料會更新。
- `_archive/` 是舊腳本，**不要再執行**：它連同一個資料庫，會把上櫃殖利率覆寫成 NULL，並蓋掉名稱與市場別。目前已把 `_archive/config.py` 改名為 `config.py.disabled` 使它無法執行，請不要改回來。
- 網站更新與快取（第 23 輪）：`site/index.html` 引用 `app.css`、`app.js`、`stock.js` 時帶 `?v=` 檔案內容 SHA-1 的前 8 碼（`shasum site/app.js | cut -c1-8`），檔案改了網址就跟著變；`python -m twstock serve` 的回應都帶 `Cache-Control: no-cache`（瀏覽器每次確認，沒改的檔回 304）。更新程式後一般重新整理即可；`serve` 要重新啟動才會送這個標頭。改了這 3 個檔要同步更新 `index.html` 的版本參數，`tests/test_iter23.py` 會檢查，不一致時印出正確的那 3 行。第 34 輪新增的 `tools.js` 不在 `test_iter23` 範圍，改了它也要更新 `index.html` 的 `tools.js?v=`，由 `tests/test_iter34.py` 檢查（不一致時印出正確的那一行）。
- 資料僅供研究參考，不構成投資建議。
