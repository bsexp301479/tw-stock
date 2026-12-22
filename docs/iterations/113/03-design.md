# 第 113 輪 SA：鍵盤操作與開新分頁

規格見 `02-pm.md`。`03-design.diff` 以專案目前工作目錄為基準（已含第 112 輪與其 QA 修正）。

## 一、做法

| 檔案 | 改動 |
|---|---|
| `site/app.js` | ＋31／−3。`ROW`、`rowsOf`、`rowTabs`、`rowKey`、`rowNewTab` 五個共用項目放在「啟動」段之前；`init` 加一個 MutationObserver 與 document 監聽。另改泡泡清單點擊（焦點）、`plotly_click`（`App.blOpen`）、選股 `changed`（焦點） |
| `site/compare.js` | ＋2／−2。`go` 回傳重畫的 Promise；Enter 加入後等重畫完成再聚焦 |
| `site/app.css` | ＋2。列的框線畫在格子上（第一欄固定時也看得到）；`scroll-margin` |
| `site/index.html` | 3 個版本號 |
| `tests/test_iter113.py` | 新增，反證 26 項 |
| `README.md` | 測試清單 1 行、功能說明 1 行 |

- `rowTabs` 跟現有的 `helpLinks` 相同，用 MutationObserver 在畫面更新後補，各頁產生列的程式不改。監看 `class`、`hidden`：切換鈕只換 class、ETF 篩選只換 `hidden` 時也會更新。它只寫 `tabindex` 與 `aria-*`，不在監看範圍，不會自己觸發自己。
- 鍵盤 Enter 送出一個帶 Cmd／Ctrl 狀態的點擊，之後和滑鼠走同一條路，所以自選編輯模式的攔截照樣有效。
- `rowNewTab` 掛在 document 的 capture，先於 `#view` 的點擊處理，因此不受主動 ETF 頁重複掛監聽影響，不會開出兩個分頁。`mousedown` 只用來擋 Windows 中鍵的自動捲動。
- 選股的焦點靠 `document.activeElement` 判斷：實測按 Tab 或點別處離開數字框時，`change` 觸發當下焦點已不在輸入框，所以不會搶焦點，手機也不會再跳出鍵盤。

## 二、實際操作結果（改後副本，127.0.0.1:8002）

- 桌機深色：驗收 1～4、6、7、9～11、13 通過（排行、選股、泡泡圖與清單、自選、比較頁）。第 5 項由新測試檢查；第 12 項只看了載入後的狀態，沒有逐一點過「只換 class」的切換鈕，請 QA 補。第 2 項停著的列位置在 185～652（視窗高 768）。
- 375 寬淺色：清單向下 25 列後按 Enter，列停在底部選單上方，頁寬 375；比較頁 Enter 後焦點不在輸入框；今日頁族群長條可用上下鍵與 Enter；ETF 篩選「00878」後停靠點在該列。
- 開新分頁用替換過的 `window.open` 記錄網址（Cmd＋Enter、Cmd 點擊為實際按鍵與滑鼠；Ctrl 與中鍵為程式送出的事件），**沒有真的開出分頁，也沒有在 Safari、Firefox 試**，請 QA 補。新分頁在前景或背景由瀏覽器決定。
- 自選「≡」用滑鼠拖曳沒有實際拖過，程式沒有改到；上下鍵改順序已實測。
- 沒有用報讀器實際聽過。
- 以上在併入第 112 輪 QA 修正之前操作；該修正只動 `stock.js` 的季報卡，和本輪沒有重疊。

## 三、舊測試改動（21 檔 24 行，都只換版本號）

`app.css` 2a06002f→9eca8809、`app.js` d14b1926→a7d3710f、`compare.js` 8d611ea8→0b37f06f：

test_iter101:30、test_iter52:509、test_iter53:531、test_iter54:408、test_iter55:485、test_iter56:261、test_iter56:262、test_iter57:139、test_iter57:212、test_iter59:383、test_iter60:190、test_iter61:279、test_iter63:239、test_iter63:240、test_iter64:173、test_iter65:247、test_iter66:21、test_iter67:21、test_iter68:22、test_iter70:27、test_iter71:25、test_iter72:29、test_iter73:28、test_iter91:301

## 四、和規格不同的地方

- 沒有。D897 寫「列可用 Tab、Enter」，本輪是一組一個停靠點加上下鍵（D940）。

## 五、注意

- 過程中專案套用了第 112 輪 QA 修正，已三方合併到副本並重新產生 diff。之後 `app.js`、`compare.js`、`app.css` 若再改，要重算版本號。
