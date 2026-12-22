# 第 103 輪 查證：其他投信的主動式 ETF 持股能不能收（只查、不實作）

- 日期：2026-12-22。使用者：「查其他投信」。基準 HEAD 4fc23a3。
- 外部請求 65 次（含誤抓 CDN 3 次），都經 `twstock.fetch.request`；同一投信最多 5 次。紀錄 scratchpad `sa103/log.jsonl`、回應 `sa103/f/`。
- 0 筆資料庫寫入、0 行程式修改。

## 一、結論
主動式 ETF 43 檔，已收 8 檔（統一、群益）。其餘 35 檔屬 16 家投信：

| 判定 | 投信 | 未收檔數 | 12/21 成交額（億） |
|---|---|---:|---:|
| 可行 | 復華 4、野村 4、台新 3、富邦 1、元大 1、永豐 1 | 14 | 13.87 |
| 要使用者決定 | 中信 3 | 3 | 36.22 |
| 未定 | 安聯 4、摩根 4、聯博 3、凱基 1、施羅德 1 | 13 | 3.65 |
| 不採用 | 國泰 1、第一金 2、玉山 1、兆豐 1 | 5 | 4.35 |

## 二、可行（各實測 1 檔）
| 投信 | 網址 | 格式 | 淨值／單位數 | 指定日期 | robots |
|---|---|---|---|---|---|
| 復華 | `www.fhtrust.com.tw/api/assetsExcel/{ETF23}/{yyyymmdd}` | xlsx（網頁本身只列前 10 檔，要用 Excel） | 有 | 可（12/15 成功） | 404 |
| 野村 | POST `www.nomurafunds.com.tw/API/ETFAPI/api/Fund/GetFundAssets` `{FundID, SearchDate}` | JSON | 有 | 可（12/15 成功） | 無（回網頁） |
| 富邦 | `websys.fsit.com.tw/FubonETF/Trade/Assets.aspx?stkId=` | HTML | 有 | 只有 VIEWSTATE 表單 → 只收當日 | 允許 `/FubonETF` |
| 台新 | `www.tsit.com.tw/ETF/Home/ETFSeriesDetail/{代號}` | HTML（代號帶 ` TT`） | 有 | 未看到 | 未限制 `*` |
| 永豐 | `sitc.sinopac.com/SinopacEtfs/Etfs/SinglePcf/{代號}` | HTML | 有 | 未看到 | 404 |
| 元大 | `www.yuantaetfs.com/tradeInfo/pcf/{代號}` | 頁內 Nuxt 資料（部分值以變數代替，要另外解析），約 1 MB | 淨資產有 | 加 `?date=` 無效 | 允許 |

復華代號對照：00991A＝ETF23、00998A＝ETF24、00409A＝ETF26、00418A＝ETF27。

## 三、其他
- 中信：robots 全開，但 API 要先向 `home/AuthToken` 取匿名 token；沒有試取。
- 安聯：API `GetFundAssets` 回 400，請求格式未確認。
- 摩根、聯博、施羅德：頁面由 JS 載入，沒找到資料網址；凱基沒找到 00407A 頁。摩根與施羅德頁面載明未經同意不得轉載。
- 國泰：資料主機 `cwapi.cathaysite.com.tw` 回 403，不繞過。
- 第一金、玉山：頁面有 Incapsula 防機器人機制，不繞過。
- 兆豐：換基金要帶 `__VIEWSTATE`（R494）。

## 四、未確認
- 六家可行投信的使用條款沒有逐頁讀；只在抓到的頁面內搜尋「轉載／重製／未經同意」，沒有找到。實作前要補查。
- 各家公布時間、跨境 ETF 落後天數、同投信其他檔是否同格式。

## 五、待決
- D807 下一輪範圍：A 復華＋野村（8 檔，可查歷史）；B 六家一次做。**A 傾向**。
- D808 中信 token：A 先讀使用條款再決定；B 直接取 token。**A 傾向**。

## 決定（2026-12-22，使用者）
- D807＝A：先做復華＋野村（8 檔）。D808 未決（中信本輪不做）。
