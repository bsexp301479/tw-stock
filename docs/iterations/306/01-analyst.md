# 第 306 輪：獨立 QA 第 305 輪，重跑 1/4 晚上的收集

資料日 2026-12-31，2027-01-02 檢查。只新增這份文件，沒有改專案的程式、測試或資料；資料庫只做 SELECT 並 rollback；沒有對外連線。腳本與輸出在 `/private/tmp/claude-501/s/952825342630/scratchpad/a306/`。

## 結論

- **第 305 輪可以部署。** 沒有 QA305 項目。
- **1/4 晚上可以照常執行 `collect --catch-up`。** 第 295、296、297、300 輪改過的匯出程式，在四種情境都跑完，沒有中斷，數字與畫面文字正確。
- 找到 1 項很低的文字問題（A306-1），不影響 1/4。
- 第 279 輪的核對清單有 1 處寫錯、5 處要補，更新後的版本在第四節。

| 編號 | 嚴重 | 題目 | 傾向 |
|---|---|---|---|
| A306-1 | 很低 | 除權息預告沒收到時寫「下次執行會再試」，同一天再跑卻不會再試 | 做，改一句話；1/4 之前或之後都可以 |

## 一、QA 第 305 輪

範圍：`git diff 482f8f9 HEAD -- site tests README.md`。

### 搜尋：新舊程式各跑一次，逐筆比對

同一頁、同一份資料，只把 `app.js` 換成第 304 輪的。打的字包含全部股票、ETF、已沒有行情的代號（代號、名稱、兩者連寫、名稱前兩字、去掉符號的寫法）、族群與子類別、名詞、公司全名與約 60 個常用字，共 12,953 個。

| 檢查 | 結果 |
|---|---|
| 結果與順序完全相同 | 12,764 個 |
| 原本找不到，現在找得到 | 183 個 |
| 原本有結果、現在少了 | 3 個：「*」「-」「-創」。只打一個符號不再列股票；「-創」改成找「創」，仍有結果 |
| 多了幾筆、原有順序不變 | 3 個：「世紀*」「AB」「-DR」，多的都排在後面 |
| 去掉符號後同名的股票或 ETF | 0 組，所以按 Enter 不會進錯 |
| 按 Enter 會進的股票 | 原本會進的都沒有變；多了 391 種寫法可以直接進，例如「再生KY」進 1337 |

另外三個共用 `App.norm` 的地方，用同樣的方法比對：

| 篩選 | 比對 | 結果 |
|---|---|---|
| ETF 列表 | 376 檔 × 6,619 個字 | 沒有任何一檔變成找不到 |
| 重大訊息 | 217 則 × 6,619 個字 | 沒有任何一則變成找不到 |
| 選股找條件 | 75 個條件 × 167 個字 | 只有「-」「*」「-5」不同：只打符號時列出全部條件，「-5」當成「5」 |

### 比較頁重畫

線圖程式庫先扣住，操作完再放行，並確認輸入框真的換成新的。1280、375 寬結果相同：

| 情況 | 結果 |
|---|---|
| 打「矽力-KY」時重畫 | 字、焦點、清單都在；選第一筆按 Enter 加入 6415。換成第 304 輪的程式，字會消失 |
| 加入、換區間、移除 | 照舊清空 |
| 已滿 4 檔，輸入框停用 | 正常，沒有錯誤，不搶焦點 |
| 打了字又離開 | 字留著，不搶焦點，不打開清單 |
| 焦點在頂端搜尋 | 焦點與正在打的字都留在頂端搜尋 |
| 有焦點、還沒打字 | 和以前一樣，焦點不見（設計如此） |
| 程式庫載完前就按 Enter 加入 | 正常加入，輸入框清空 |
| 注音選字中重畫 | 沒有錯誤；還沒選好的注音會留在框裡，選字後變成「ㄊㄞˊ台」，要自己刪掉 |

最後一項不列編號：以前是整段消失、焦點也不見，現在沒有更差，而且只有第一次進比較頁、網路慢、剛好在選字時才會遇到。

`test_iter104`、`295`、`297`、`300`、`305` 通過。完整測試由主流程跑。

## 二、重跑 1/4、1/5 晚上

兩種模擬：

- **收集**：`a285/flow.py` 的假官網、假資料庫，跑整段 `catchup.run`。
- **匯出**：把 12/31 的資料接到 1/4、1/5，跑真的 `export_all` 與 `check`，再用瀏覽器打開（375 寬，時間設成當天 22:30）。除權息的參考價用預告的金額算，當天以參考價收平盤。

### 收集

| 情境 | 1/4 22:00 | 之後 |
|---|---|---|
| (a) 全部正常 | 41 個請求、匯出 1 次、「收集齊全」 | 再跑 0 個請求 |
| (b) 期貨還停在 12/31 | 匯出 1 次；列出台指期、期貨法人兩項，寫「最晚 01/05 中午前要收到」 | 1/5 早上再跑，2 個請求就補齊並匯出 |
| (c) 外資持股還沒公布 | 匯出 1 次；列出上市、上櫃兩項 | 1/5 早上 2 個請求補齊並匯出 |
| (c) 主動 ETF 持股還沒公布 | 匯出 1 次；列出 7 檔 | 1/5 早上 7 個請求補齊並匯出 |
| (c) 除權息預告失敗 | 匯出 1 次；「收集齊全；另有 2 項附屬資料失敗」 | 1/5 晚上才會再抓，見 A306-1 |

第 285、286 輪的其他情境（處置或除權息失敗、中途中斷、隔很久才收集、臨時休市）也重跑一次：沒有程式錯誤，恢復後「停在」的提醒都會消失，收齊後再跑不會重複匯出。

### 匯出與畫面

| 情境 | 結果 |
|---|---|
| (a) 1/4 | 正常完成。上市加權本益比 18.39、上櫃 15.71，和 12/31 幾乎相同 |
| (b) 期貨停在 12/31 | 期貨分頁寫「2026-12-31（尚未更新）」，加權指數寫 01/04 |
| (c) 外資持股沒收到 | 加權本益比不受影響，仍是 18.39、15.71。`check` 列出缺 1/4 |
| (c) 預告沒收到 | 沿用 1/1 的內容，聯發科仍寫「即將除息 01/05・每股 24.5 元」 |
| (c) 主動 ETF 持股沒收到 | 持股日寫 12/31，增減照 12/31 算 |
| 1/5 全部一起沒收到 | 也正常完成，`check` 逐項列出 |

(d) 個股：

| 股票 | 1/4 | 1/5 |
|---|---|---|
| 天良 4127 | 「01/04 起暫停交易，恢復的公告多半隔天才收得到」，收盤寫 12/31 的 30.8，不列漲跌停 | 仍暫停時同左；恢復後照常列價格與漲跌停。1/4 收到恢復公告時寫「01/05 起恢復交易」 |
| 聯發科 2454 | 「即將除息 01/05・每股 24.5 元」，下一交易日寫「除權息，參考價另計」 | 「漲跌是和參考價 3,715 比，不是和昨收 3,740 比」 |
| 中美晶 5483 | （沒有開 1/4 的頁面） | 參考價 164.5，每股 2.8 元 |
| 禾伸堂 3026、新唐 4919 | 「即將除權（現金增資） 01/05」 | 「除權（現金增資）」，參考價 307、116.5 |

- 每日漲跌都和參考價比，沒有把除權息算成下跌。
- 這幾檔都是除息或現金增資，沒有配股，`notice_fill` 與 `hold_adjust` 都不會動到，結果也確實沒有變。現在唯一用預告補值的 2236，1/4、1/5 匯出後和現在相同。
- 官方遇到暫停交易的做法查過資料庫：6588（12/21）、6957（12/16）當天都有一列、沒有價格，模擬照這樣做。

## 三、A306-1　預告沒收到時寫「下次執行會再試」，同一天卻不會再試（很低）

**現象**。1/4 22:00 只有除權息預告失敗：

| 時間 | 預告的請求 | 最後一行 |
|---|---:|---|
| 1/4 22:00 | 2（失敗） | 「✅ 01/04 收集齊全；另有 2 項附屬資料失敗，**下次執行會再試**」 |
| 1/4 22:40、23:30，1/5 09:00 | 0 | 「✅ 01/04 收集齊全」，不再提到預告 |
| 1/5 22:00 | 2（成功） | 收集齊全 |

照著說明再跑一次的人，會以為預告已經補到。

**影響**：只有 1/4 當天新公告的除權息預告晚一個交易日出現；已經公告的沿用上次內容，不會消失。已發生的除權息、漲跌、報酬都不受影響。

**原因**：`twstock/collectors/catchup.py` 的 `make_plan` 把預告和除權息事件綁在同一個條件，事件成功就不再抓預告。這是以前就決定的（第 40 輪、QA287-1），只是第 375 行的說明和它不一致。

**重現**：`python3 -u a306/m.py`。

**最小改法**：只改第 375 行的文字，不改收集行為。

```
，下次執行會再試  →  ，之後的收集會再試（除權息預告要到下一個交易日）
```

**會動到的測試**：`test_iter183.py:25` 鎖住這句話的結尾。

## 四、更新後的 1/4 核對清單

取代 `279/01-analyst.md` 第四節。和舊版不同的地方：

| 項 | 改了什麼 | 為什麼 |
|---|---|---|
| 8 預告 | 舊版寫「日期都在 2027 年」，**寫錯了** | 上櫃的官方清單會留著約一週前的，1/1 收到的最早是 12/23 |
| 8 預告 | 補上「某個市場 0 筆」的意思 | A306-1：當晚再跑不會補 |
| 12 除權息事件 | 新增 | 1/4、1/5 有除權息，第 295、296 輪改過股利的來源 |
| 13 發行股數 | 新增 | 第 300 輪起，加權本益比用到每天的發行股數 |
| 14 配股預告 | 新增 | 第 295、297 輪的換算只在配股時才會動 |
| 15 天良 | 新增 | 確認官方有列出、沒有價格 |
| 網站 | 補上 `late`、加權本益比與除權息的文字 | 第 284、300、302 輪新增或改過 |

先執行 `python3 -m twstock check`，再從專案目錄執行下面這段。只有 SELECT，最後 rollback。

```bash
python3 - <<'PY'
from twstock import db
c = db.connect(); k = c.cursor()
def q(name, sql):
    print(name, [tuple(str(x) for x in r) for r in k.execute(sql).fetchall()])
for t in ("daily_prices", "stock_fundamentals", "institutional_trades", "margin_trades", "sbl_trades", "foreign_holdings", "day_trades"):
    q("1 " + t, f"SELECT x.trade_date, s.market_type, COUNT(*) FROM {t} x JOIN stocks s ON s.stock_id = x.stock_id WHERE x.trade_date >= '2026-12-31' GROUP BY x.trade_date, s.market_type ORDER BY 1, 2")
q("2 期貨", "SELECT trade_date, session, COUNT(*) FROM futures_daily_prices WHERE trade_date >= '2026-12-31' GROUP BY trade_date, session ORDER BY 1, 2")
q("2 期貨法人", "SELECT trade_date, COUNT(*) FROM futures_institutional WHERE trade_date >= '2026-12-31' GROUP BY trade_date ORDER BY 1")
q("3 和 12/31 收盤、量都相同", "SELECT COUNT(*) FROM daily_prices a JOIN daily_prices b ON a.stock_id = b.stock_id AND b.trade_date = '2026-12-31' WHERE a.trade_date = '2027-01-04' AND a.close_price = b.close_price AND a.volume = b.volume AND a.volume > 0")
q("4 日期不對", "SELECT COUNT(*) FROM daily_prices WHERE trade_date IN ('2026-01-04', '2027-01-01', '2027-01-02', '2027-01-03') OR trade_date > '2027-01-31'")
q("5 營收", "SELECT revenue_year, revenue_month, COUNT(*) FROM monthly_revenue WHERE revenue_year * 100 + revenue_month >= 202611 GROUP BY revenue_year, revenue_month ORDER BY 1, 2")
q("5 累計對不上", "SELECT COUNT(*) FROM monthly_revenue a JOIN monthly_revenue b ON a.stock_id = b.stock_id AND b.revenue_year = 2026 AND b.revenue_month = 11 WHERE a.revenue_year = 2026 AND a.revenue_month = 12 AND ABS(a.ytd_revenue - b.ytd_revenue - a.revenue) > 1")
q("6 ETF 持股", "SELECT hold_date, COUNT(DISTINCT etf_id) FROM etf_holdings WHERE hold_date >= '2026-12-30' GROUP BY hold_date ORDER BY 1")
q("7 注意與處置", "SELECT a.announce_date, a.alert_type, s.market_type, COUNT(*) FROM stock_alerts a JOIN stocks s ON s.stock_id = a.stock_id WHERE a.announce_date >= '2026-12-31' GROUP BY a.announce_date, a.alert_type, s.market_type ORDER BY 1, 2, 3")
q("8 除權息預告", "SELECT market, COUNT(*), MIN(ex_date), MAX(ex_date) FROM dividend_notices WHERE last_seen >= '2027-01-04' GROUP BY market")
q("9 休市表", "SELECT holiday_date, source FROM market_holidays WHERE holiday_date BETWEEN '2026-12-28' AND '2027-01-08'")
q("10 當沖", "SELECT trade_date, market, fin, fetched_on FROM day_trade_market WHERE trade_date >= '2026-12-30' ORDER BY 1, 2")
q("11 重大訊息", "SELECT speak_date, market, COUNT(*) FROM material_news WHERE speak_date >= '2026-12-31' GROUP BY speak_date, market ORDER BY 1, 2")
q("12 除權息事件", "SELECT e.event_date, s.stock_code, e.event_type, e.prev_close, e.ref_price, e.div_cash FROM price_events e JOIN stocks s ON s.stock_id = e.stock_id WHERE e.event_date >= '2027-01-04' ORDER BY 1, 2")
q("12 ETF 除息", "SELECT event_date, COUNT(*) FROM etf_events WHERE event_date >= '2027-01-04' GROUP BY event_date ORDER BY 1")
q("13 發行股數變動", "SELECT s.stock_code, b.issued, a.issued FROM foreign_holdings a JOIN foreign_holdings b ON b.stock_id = a.stock_id AND b.trade_date = '2026-12-31' JOIN stocks s ON s.stock_id = a.stock_id WHERE a.trade_date = '2027-01-04' AND (a.issued IS NULL OR a.issued = 0 OR ABS(a.issued * 1.0 / NULLIF(b.issued, 0) - 1) > 0.05)")
q("14 配股預告", "SELECT code, ex_date, stock_ratio FROM dividend_notices WHERE stock_ratio > 0 AND ex_date >= '2026-12-01' ORDER BY ex_date")
q("15 天良", "SELECT x.trade_date, x.close_price, x.volume FROM daily_prices x JOIN stocks s ON s.stock_id = x.stock_id WHERE s.stock_code = '4127' AND x.trade_date >= '2026-12-31' ORDER BY 1")
c.rollback(); c.close()
PY
```

| 項 | 正常的樣子 |
|---|---|
| 1 每日資料 | 1/4 兩個市場都有，檔數和 12/31 差不多（行情 1,095／904、本益比 1,091／903、法人約 1,050／750、融資融券 1,063／814、借券 1,065／825、外資持股 1,095／906、當沖約 1,000／745） |
| 2 期貨 | 1/4 日盤 6 筆、夜盤約 6 筆、法人 9 筆。沒有就在 1/5 中午前再執行一次收集，並記下官方幾點更新 |
| 3 和 12/31 相同 | 0 或個位數。上千檔代表收到前一天的資料 |
| 4 日期不對 | 0 |
| 5 營收 | 多了（2026, 12），家數可能只有幾十家；11 月仍約 1,996 家；「累計對不上」為 0 或個位數（更正過 11 月的公司） |
| 6 ETF 持股 | 12/31 從 7 檔補到 12 檔左右，1/4 有 7 檔。跨境的 5 檔要 1/5 才有 |
| 7 注意與處置 | 1/4 兩個市場都有注意股 |
| 8 除權息預告 | 上市、上櫃都有；上櫃最早的日期可能在 12 月底，屬正常。少一個市場代表這晚沒收到，當晚再跑不會補，1/5 晚上收集時才會再抓，網站先沿用上次內容 |
| 9 休市表 | 只有 2027-01-01（official），沒有 adhoc |
| 10 當沖 | 12/30 的 `fin` 從 False 變成 True；12/31 仍是 False，1/5 收集後才變 |
| 11 重大訊息 | 1/1、1/2 若有公告會補到，1/4 若還沒有，1/5 會收 |
| 12 除權息事件 | 股票至少有 3265（權，前收 108、參考價約 105.46）；ETF 預告有 8 檔 1/4 除息。1/5 收集後再看：2454 參考價 = 1/4 收盤 − 24.5，5483 = 1/4 收盤 − 2.8，3026、4919 是「權」 |
| 13 發行股數變動 | 個位數，而且是剛增資或減資的公司（12/31 是 8390 一檔）。一次很多檔或有空值、0，代表外資持股的資料有問題，加權本益比會跟著不準。1/4 外資持股還沒收到時是空的 |
| 14 配股預告 | 現在只有 2236（12/11）。有新的才需要在除權日後看個股頁的每千股配股，以及主動 ETF 持股的增減 |
| 15 天良 | 12/31 是 30.80；1/4 有一列、收盤是 None、量是 0。有價格代表已恢復交易，再看重大訊息 |

網站（本機預覽）：

- 首頁資料日是 2027-01-04；期貨沒收到時，期貨分頁寫「2026-12-31（尚未更新）」。
- 天良 4127：寫「01/04 起暫停交易」，不列漲跌停；收到恢復公告就寫「01/05 起恢復交易」。
- 聯發科 2454、中美晶 5483 寫「即將除息 01/05」；禾伸堂 3026、新唐 4919 寫「即將除權（現金增資） 01/05」。1/5 收集後改成「漲跌是和參考價…比」，當天漲跌不含除權息。
- 3265 在 1/4 就會出現「漲跌是和參考價…比」。
- 台積電：「今年以來」從 12/31 收盤起算。
- 信用估值：加權本益比的變化要和大盤差不多（12/31 是上市 18.39、上櫃 15.72）；一天差超過一成就先看第 13 項。
- 匯出後的日期也可以這樣看，`late` 要是 `None`：`python3 -c "import json; L=json.load(open('site/data/latest.json')); print(L['date'], L['nd'], L['status'].get('late'), {m: v['wpe']['v'] for m, v in L['valuation'].items()}, [x.get('m') for x in L['status']['datasets'] if x['s'] != 'ok'])"`

## 五、沒驗到

- 官方 1/4 的真實內容、期交所幾點更新，都要等當天；這次沒有連外。1/4、1/5 是把 12/31 的數字接過去。
- 主動 ETF 遇到配股的換算，這兩天沒有實例，只確認「不該動時沒有動」。
- 模擬時跨境 5 檔的 12/31 持股沒有補，所以模擬的 `check` 會列出這 5 檔；收集流程的模擬有補到，正式收集不會這樣。
- 注音選字用瀏覽器指令模擬，沒有用真的輸入法與手機。
- A306-1 的改法沒有實際套用，只確認會動到的測試。

## 六、待決

| 題目 | 傾向 |
|---|---|
| A306-1 改第 375 行的文字 | 做；不急，可以等 1/4 收集確認後 |
