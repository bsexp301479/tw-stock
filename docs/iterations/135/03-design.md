# 第 135 輪 SA：設計

基準：第 134 輪 commit 前的工作目錄。`03-design.diff` 是相對於它的完整改動。

## 一、改動

| 檔案 | ＋／− | 內容 |
|---|---|---|
| `site/app.css` | 1／0 | 720px 以下 `#bubble{height:680px}`，放在原本那條後面才蓋得過（R680） |
| `site/app.js` | 5／4 | `drawBubble`：說明接上名稱（R681）；捲動頁面時不當成點擊（R683） |
| `site/tools.js` | 6／1 | 新函式 `tlSp`；`TL_VIEW` 的平均成本、除權息在結果前面加上它（R682） |
| `site/index.html` | 3／3 | 版號：`app.css` 0a9730e8 → d7d7177e、`app.js` 983307b3 → 2ca22d62、`tools.js` d58eff06 → 7e7e0627 |
| `README.md` | 2／0 | 測試清單一行、功能說明一行 |
| `tests/test_iter135.py` | 111／0 | 新測試，含 13 項反證 |

## 二、說明

- **名稱**：`trace(k)` 算每一天的位置時就把那一天沒寫字的族群名稱放進 `note[k]`，換日、回放、換寬度都用同一個 `say()` 顯示，所以不用另外處理更新。
- **捲動**：瀏覽器開始捲動頁面時會送 `pointercancel`，Plotly 不看這個，手指放開時照樣送出點擊。記在 `gd.bPan`，下一次按下時清掉。
- **`tlSp`**：股數、成本的文字要和 `holdLoad()` 讀到的持股一樣才呼叫 `holdSp`，而且傳的是存著的持股。`holdSp` 看到的數字和打開個股頁首時相同，不會多出新的狀態。
- `tlSp` 放在 `TL_VIEW`，改輸入框時和結果一起重算；`tlAcOut`、`tlDvOut`、`tlDraw` 都沒有動。

## 三、舊測試改動

**改內容 1 行**

- `test_iter132:169`：`assert not re.search(r"holdOk|holdSp", TOOLS)` → `assert "holdOk" not in TOOLS and TOOLS.count("holdSp(") == 1`（D1235）

**只改版號 24 行（23 檔）**

`test_iter50:376`、`51:501`、`52:509`、`53:531`、`54:408`、`55:485`、`56:261`、`57:139`、`57:212`、`59:383`、`60:190`、`61:279`、`63:239`、`64:173`、`65:247`、`66:21`、`67:21`、`68:22`、`70:27`、`71:25`、`72:29`、`73:28`、`91:301`、`101:30`

## 四、和交辦不同的地方

- **名稱沒有用 `esc`**：圖下方是用 `textContent` 寫入，瀏覽器不會解讀標籤；再用 `esc` 會把 `&` 顯示成 `&amp;`。測試鎖住必須用 `textContent`。
- **多修「按著泡泡滑動會打開族群」**（R683、D1231）：交辦要求手指在圖上滑動也要能捲。
- 程式共 12 行新增、5 行刪除（分析師估 16 行）。

## 五、上線步驟（主流程）

第 134 輪已經 commit（837686b），它的 QA 改了 `compare.js` 的版號，所以版號那幾行直接套會對不上。在專案根目錄執行：

```sh
D=docs/iterations/135/03-design.diff
V="101 50 51 52 53 54 55 56 57 59 60 61 63 64 65 66 67 68 70 71 72 73 91"
O=$(for f in app.css app.js tools.js; do shasum site/$f | cut -c1-8; done | tr '\n' ' ')
git apply --exclude=site/index.html $(for n in $V; do echo --exclude=tests/test_iter$n.py; done) $D || exit 1
set -- $O
for f in app.css app.js tools.js; do N=$(shasum site/$f | cut -c1-8); grep -l "$1" site/index.html tests/test_iter*.py | xargs sed -i '' "s/$1/$N/g"; echo "$f $1 -> $N"; shift; done
```

存成檔案用 `bash` 執行（zsh 不會把 `$V` 拆開）。已在專案現況（837686b）的副本試過，版號和上表相同，130 檔 0 FAIL。不用重新匯出。

上線後看：手機 `#/bubble` 切到「圖」→ 產業鏈；自選填 0053 為 1,000 股、150 元後看 `#/tools/ac?c=0053`。

## 六、沒驗到的

- 真手機、Safari、Firefox。觸控與捲動是 Chromium 模擬；R683 在 iOS Safari 請實際滑一次確認。
- 手機瀏覽器網址列收合時的樣子（圖高固定，理論上不受影響）。
- 圖的 20 天量測用淺色；深色只量 375、320 寬的產業鏈，數字和淺色同樣沒有重疊或截斷。
- 近一年變更兩次以上的持股在試算頁的樣子（目前沒有實例，和個股頁首同一句）。
