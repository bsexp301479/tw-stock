# 第 89 輪｜SA：Q87-4、Q88-1 補測試＋app.css 月營收註解
- 依據：`89/02-pm.md`（D625～D629 全部 A；舊測試 21 檔 +35／-28 已同意；F87-8 本輪不做）。底稿 HEAD `dbbec7f`。
- SA 沒有連資料庫、沒有外部請求、沒有 collect／history／export；沒有開瀏覽器。副本在 scratchpad（不連資料庫）。專案只新增本檔與 `03-design.diff`。

## 一、設計
| 檔 | 改動 |
|---|---|
| `tests/test_iter87.py` | `import sqlite3`；`check_plan` 10 日情境 `revenue_on` 改 `D(12, 9)`；`check_gap_sql` 加記憶體 sqlite（1101 兩月都有、1589 只有 10 月、2330 只有 11 月），`revenue_gap` 實跑要回 `["1589"]`；`test_contrast` 加「10 日也再收」「缺漏改成都有」兩項（+8／-2） |
| `tests/test_iter88.py` | `CASES` 加 `"912": (912, "1,000", "821")`；`check_screen` 的 `X` 加 `{ c: null }`，`want` 4 列尾端各加 `False`（+7／-6） |
| `site/app.css` | 181 行只改註解：`/* 手機隱藏第 3 欄：近 36 個月＝月增；今年 vs 去年＝去年營收（月增改在年增下方小字） */`（R442） |
| `site/index.html` | `app.css?v=8b51c8a1` → `app.css?v=78787623` |
| 版號鎖 19 檔 20 行 | `test_iter52:509`、`53:531`、`54:408`、`55:485`、`56:261`、`57:139`、`57:212`、`59:383`、`60:190`、`61:279`、`63:239`、`64:173`、`65:247`、`66:21`、`67:21`、`68:22`、`70:27`、`71:25`、`72:29`、`73:28`：只換 8 碼 |
| `docs/iterations/README.md` | 「- 第 88 輪」那行之後加第 89 輪一行 |

- `catchup.py`、`health.py`、`tools.js`、`app.js`、`stock.js` 0 行；`site/data` 不變。

## 二、與規格對照
| PM 條目 | 設計 | 符合 |
|---|---|---|
| 第二節 Q87-4 四處 | 同表，字面與 PM 原型 `pm89/w2` 相同 | ✅ |
| 第三節 Q88-1 六處 | 同表，字面與原型相同 | ✅ |
| 第四節註解 | 採 PM 規格文字（原型 `edit.py` 的「，不需橫向捲動」版本未採用，規格已拿掉該句） | ✅ |
| 第八節舊測試 21 檔 +35／-28 | diff 實數：test 87 +8／-2、88 +7／-6、版號 20 行；合計 +35／-28 | ✅ |
| D629 等價突變不補 | 副本實跑：`<`→`<=` 新舊版都通過（等價），不補 | ✅ |

- 沒有規格以外的改動，無新 D（D630 未使用）。

## 三、sha1
- `site/app.css`：HEAD `8b51c8a1571f…`；改後 `7878762364af74b4e1f548df0a75fcdd0fc16e3a` → `?v=78787623`（與 PM 原型相同）。

## 四、驗證（副本）
- 工作目錄 `git apply --check docs/iterations/89/03-design.diff`：OK。
- HEAD 副本以 diff 套用後與直接改的副本逐檔相同；全部 87 檔 0 FAIL。
- 新反證（直接呼叫檢查函式，傳入突變後的原始碼）：

| 突變 | HEAD 版測試 | 新版測試 |
|---|---|---|
| `catchup` `REVENUE_DUE_DAY < now.day` → `<=` | 通過（擋不下） | `check_plan` 失敗（擋下） |
| `health` `AND NOT EXISTS` → `AND EXISTS` | 通過 | `check_gap_sql` 失敗 |
| `tlTick` `p < 100000 ? 100` → `p < 100500 ? 100` | 通過 | `check_head` 失敗 |
| 收盤 ≤ 拿掉 `isNum(x.c) &&` | 通過 | `check_screen` 失敗 |
| （等價）`p < 100000` → `p <= 100000` | 通過 | 通過（D629） |

- 未突變時新舊版 4 個檢查都是 True。
- 禁用詞（RULES 詞表＋`test_iter61.WORDS`）：diff 新增行與本檔 0 命中。

## 五、上線步驟（不需匯出）
1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑。
2. `git apply docs/iterations/89/03-design.diff`；`shasum site/app.css` 前 8 碼應為 `78787623`。
3. 全部測試 87 檔 0 FAIL。網站重新整理即取得新 `app.css`（畫面不變）。

## 六、回復
- `git apply -R docs/iterations/89/03-design.diff`（只有測試、註解、版號、README，無資料變動）。

## 七、QA 重點
- 第四節表中 4 項突變各自擋下；等價突變照 D629 記錄。
- `app.css` 與 HEAD 只差 181 行註解；`index.html` 只差 `app.css?v=`；版號鎖 20 行只換 8 碼。
- 8001 看 2330 基本面 1024／375／320 欄位顯示與 PM 第九節相同（規則未改，預期不變）。
- README 第 89 輪一行位置在第 88 輪之後、規範行之前。
