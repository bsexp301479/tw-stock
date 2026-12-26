# 第 212 輪設計與實作

D1634＝A：分析 A 的 2 項、分析 B 的 B212-1～3 都做；B212-4（加權指數沒收到時相對強勢是空的）機會很小，不做。不重新匯出、不寫資料庫。

| 需求 | 內容 | 位置 |
|---|---|---|
| R1227 | 行情與法人不到 20 個交易日時，匯出停下並說明要先補歷史（原本是 `list index out of range`）；README 第 1 步註明會寫「匯出失敗」 | `export.py` `export_all`、`README.md` |
| R1228 | ETF 行情停在較早的日子時：那一檔不計入今日損益、該格寫日期、合計寫 ETF 是哪天的收盤；今日頁卡片標題寫 ETF 日期、漲跌檔數不列入；ETF 頁首不和當天的大盤並排。市值照算。日期相同時畫面不變 | `app.js` `holdCalc`、`holdSum`、`holdEx`、`holdHead`、`watchToday`；`stock.js` `dayHTML` |
| R1229 | 選股頁列出本益比、殖利率的資料日（`latest.json` 的 `status.datasets`），晚一天時照現有寫法提示 | `app.js` `renderScreen` |
| R1230 | 備份區與持股說明各加一句：Safari 可能自動清掉自選與持股 | `app.js` `BAK_HTML`、`holdCap` |
| R1231 | 520 寬以下 ETF 列表的標籤恢復圓角與內距 | `app.css` |

R1230 的依據（2026-12-27 查）：WebKit 官方 <https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/>（2020-03）與 <https://webkit.org/tracking-prevention/>：使用 Safari 滿 7 天、期間沒有點按或輸入，會刪除網站用程式寫入的儲存（含 localStorage），捲動不算。官方頁面沒有註明目前版本是否相同，所以寫「可能」。

舊測試：`test_iter42`、`85`（多 `holdEx`、說明文字）、`174`（反例原文）、`194`（假環境加 `L`），其餘只有版號與雜湊。

這輪起可以用 macOS 內建 WebKit 驗收（桌面版核心，沒有觸控，不等於 iPhone）。
