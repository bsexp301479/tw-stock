# 第 120 輪 SA：主動 ETF 持股的 20 日增減、小圖、捲到那一檔

基準：scratchpad `r120_orig`（含第 114～119 輪）。`03-design.diff` 是副本相對於它的差異；專案還沒套用第 118、119 輪時不能直接 apply，由主流程合併。

## 一、改動

| 檔案 | 新增／刪除行 | 內容 |
|---|---|---|
| `site/app.js` | 24／11 | `routes.etf` 接第三段代號並換回網址；`HOLD_SORT` 加 `d20`；`renderHoldings(code, hit, go)`：算 `d20`、小圖 `line`、標示與捲動、低權重提示、頁尾說明 |
| `site/stock.js` | 1／1 | 「主動 ETF 持有」連結加 `/${code}` |
| `site/app.css` | 2／0 | `.h-sp` 小圖（721 以上在數字右邊，720 以下在下方）；721～1020 寬名稱可換行；`tr[data-code].q-hit` 標示 |
| `site/index.html` | 3／3 | `app.css?v=238238c8`、`app.js?v=6fcb3be9`、`stock.js?v=880d0b4e` |
| `README.md` | 2／0 | 測試清單一行、功能說明一行 |
| `tests/test_iter120.py` | 201（新） | 5 組檢查、實際資料 12 檔 530 列、反證 28 項 |

### 做法
- `d20 = l − (s.at(-21) || 0)`，持股日 21 個以上才算，和 `export.py` 的 `holding_table` 對 `d1`、`d5` 的算法相同。在瀏覽器算，不用匯出。
- 小圖沿用 `.spark` 與折線寫法（viewBox 100×34），外層 `span role="img" title=…`：同一段文字給滑鼠提示、第 119 輪的觸控說明、螢幕報讀用；SVG 本身 `aria-hidden`。寫在 `renderHoldings` 裡面，舊測試不用多取一個函式。
- 捲動：`route()` 會先捲到頂端，所以用 `requestAnimationFrame`，和重大訊息、族群相同。網址在讀檔前就換回，重新整理不會再捲。
- `App.holdAll` 展開後在這次瀏覽保留（R511 既有行為）。

## 二、舊測試改動（22 行、21 檔，全部只改版本號）

`app.css` `524420fd`→`238238c8`、`app.js` `796fad29`→`6fcb3be9`、`stock.js` `260fdea7`→`880d0b4e`。**改內容的 0 行。**

| 檔案:行 | 改的版本號 |
|---|---|
| `test_iter52.py:509` | `app.css` |
| `test_iter53.py:531` | `app.css` |
| `test_iter54.py:408` | `app.css` |
| `test_iter55.py:485` | `app.css` |
| `test_iter56.py:261` | `app.css`、`stock.js` |
| `test_iter57.py:139` | `app.css`、`app.js`、`stock.js` |
| `test_iter57.py:212` | `app.css` |
| `test_iter59.py:383` | `app.css` |
| `test_iter60.py:190` | `app.css`、`stock.js` |
| `test_iter61.py:279` | `app.css`、`app.js` |
| `test_iter63.py:239` | `app.css`、`app.js` |
| `test_iter64.py:173` | `app.css`、`stock.js` |
| `test_iter65.py:247` | `app.css`、`app.js`、`stock.js` |
| `test_iter66.py:21` | `app.css` |
| `test_iter67.py:21` | `app.css`、`stock.js` |
| `test_iter68.py:22` | `app.css`、`stock.js` |
| `test_iter70.py:27` | `app.css`、`stock.js` |
| `test_iter71.py:25` | `app.css`、`stock.js` |
| `test_iter72.py:29` | `app.css`、`stock.js` |
| `test_iter73.py:28` | `app.css`、`stock.js` |
| `test_iter91.py:301` | `app.js` |
| `test_iter101.py:30` | `app.css` |

第 118、119 輪合併後若版本號不同，要以合併後的檔案重算 sha1，再改同樣這些行與 `index.html`。

## 三、偏離規格或分析師文件的地方
1. 分析師寫「不足 20 日的用第一個持股日並註明」，改為「--」（D1050）。
2. 小圖放進「持有」欄，沒有另開一欄：手機不用往右捲就看得到。
3. 排序「張數增減」改寫「1 日增減」：加了 20 日之後原字看不出是幾日。
4. 721～1020 寬讓名稱換行：加一欄後 00997A、00409A 等 5 檔跨境 ETF 在 768 寬會超出（最多 933／702px），改後 12 檔都剛好放下。
5. 收合按鈕下方多一行檔數（D1051）。

## 四、量測（8002，內建瀏覽器，資料日 12/22）

| 項目 | 結果 |
|---|---|
| 00982A 55 列、375 寬，重畫加排版 40 次 | 沒有小圖：中位數 7.4 毫秒、第 90 百分位 8.8；有小圖：11.7、14.1。多約 4 毫秒 |
| HTML 大小 | 17,153 → 64,826 字元（只在記憶體，不增加下載） |
| 12 檔的 20 日增減絕對值合計 | 畫面與另外用 python 計算的相同 |
| 表格寬度 | 1024、768 寬：12 檔都不用捲。320 寬：415～501／254px，00988A 是 501，照改前的欄位排是 498 |
| E11、E12 | 1590 停在畫面中間（列頂 431、底 468，視窗 900）；2382 展開並標示 |
| E13、E14 | 符合；觸控再點一次收起，滑鼠點進個股頁 |

## 五、沒有驗到
- 沒有用實機；手機是桌機模擬寬度，效能沒有降速模擬。
- 觸控用程式送出事件，沒有用手指；螢幕報讀沒有實際聽。
- 瀏覽器面板隱藏時不會執行 `requestAnimationFrame`，捲動要在畫面更新後才發生（既有的捲動功能也一樣）；截圖觸發更新後位置正確。
- SNDK US 是否真的分割沒有向外查證。
