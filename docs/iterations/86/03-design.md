# 第 86 輪｜SA：待辦小項整理（D562、D560、D573、日均差 -0.0、D571）

- 依 `86/02-pm.md`（D584～D593 全部 A；舊測試 36 行、23 檔已同意），底稿 HEAD `c7deb51`，資料日 2026-12-15。
- 產出：本文件與 `86/03-design.diff`（34 個檔案：程式 9、README 2、舊測試 23、新測試 1）。專案只新增這兩個檔，沒有套用。
- SA 0 個外部請求；資料庫只在副本唯讀連線、`export_all` 1 次（寫副本自己的 `site/data`，連線沿用專案 `config._load_env`，沒有印出設定）。沒有跑 collect／history；沒有 commit。
- 使用者在場；本輪沒有新的待決（無 D594）。

## 一、設計重點

1. **D562**：16 行只把 `python -m twstock` 換成 `python3 -m twstock`，其他字不動；`__main__.py` 模組說明（4～29 行）、README 33 處、`app.js:1` 註解、`scripts/` 不動。README:44 照 1-1 改後逐字。
2. **D560**：`renderToday` 在 `#sxMore` 那行之後、`th.sort` 點擊那行之前加 4 行（`test_iter80:84` 鎖的 3 行前後位置不變）：設 `tabIndex = 0`；`.sx` 上一個 `keydown`；鍵盤觸發才記 `App.sxFoc = [屬性, 值]` 再 `click()`；重畫時依 `data-k`／`data-sx` 找回同一元素 `focus()` 並清掉。和原型相同做法，只把「欄或列」的判斷寫成 `a = t.dataset.k ? 'k' : 'sx'`、`App.sxFoc = [a, t.dataset[a]]`，比原型的三元式短。`sxCard` 不動（測試鎖改前雜湊）。
3. **D573**：`renderRevenueYoY` 加 2 行算 `yr`（`ext` = 去年 M+1～12 月中有資料的月份；`rg` 寫「N 月」或「N～K 月」），`noteHTML` 長句改成 `去年${yr}。`。`test_iter13:66` 鎖的「同月營收；去年」仍在。
4. **日均差**：`app.js` 泡泡圖 `customdata` 改成 `sgn(Math.abs(f[1]) < 0.05 ? 0 : f[1], 1)`，同手機清單。
5. **D571**：`export.py` 在 `edv[code] = etf_div_row(…)` 之後、`epf` 迴圈之前加 2 行，`y1` 鍵緊接 `dvc`；`etf_block`、`etf_div_row` 不動。網站兩處配息率格有數字且 `r.y1` 時加第二行小字 `<span class="sub2" title="掛牌未滿一年，近一年配息只含掛牌以來的配息">未滿一年</span>`。
6. 程式和 PM 原型相同，只有上面第 2 點的寫法差異；R426 的語法 0 處。

## 二、和規格逐條對照

| 規格 | 設計 | 驗證 |
|---|---|---|
| 1-1 16 行＋README:44 | 同（health 9、catchup 2、history 1、`__main__` 3、app.js 1） | `check_cmd`；`python3 -m twstock --help` 開頭 `usage: python3 -m twstock` |
| 1-2／R422 鍵盤 | 4 行，位置同原型 | node 假 DOM 跑原始碼：Tab 只停 3 欄＋各列、Enter／空白鍵 `preventDefault`＋點擊＋焦點回同一元素（新元素）、其他鍵與按鈕不動、滑鼠點不搶焦點；8001 實測 |
| 1-3／R423 月營收 | 2 行＋長句 | node 跑 11 組情況＋全部個股檔 1,998 檔（15 種組合）對獨立寫法；沒有「12～12」 |
| 1-4／R424 日均差 | 改 1 行 | node 跑 `fmt`／`sgn` 原始碼：±0.049→0.0、±0.05→±0.1 |
| 1-5／R425 `y1` | 2 行，`dvc` 之後 | 取出匯出原始碼假資料執行：364 天標、365 天不標、閏年、沒配息不標、鍵順序、值是整數 1；實際資料依 R425 重算（匯出前 ⏳ 不比對） |
| R426 | 新程式無 `.at(` 等 | `check_kbd_src` |
| 第四節 36 行 | 逐行同（見第四節） | 副本 diff 行號逐一核對 |
| `?v=` | `app.js?v=855a4047`、`stock.js?v=0b2883ee` | `check_files`、`test_iter23` |

## 三、檔案（改後行數、sha1 前 8 碼）

| 檔案 | 行數 | sha1 |
|---|---|---|
| `twstock/health.py` | 896 → 896 | `531542ab` |
| `twstock/collectors/catchup.py` | 430 → 430 | `1e9c8e37` |
| `twstock/collectors/history.py` | 271 → 271 | `dbd54c81` |
| `twstock/__main__.py` | 277 → 277 | `6416f96b` |
| `twstock/export.py` | 2,526 → 2,528 | `1a755355` |
| `site/app.js` | 2,228 → 2,232 | `855a4047` |
| `site/stock.js` | 1,141 → 1,143 | `0b2883ee` |
| `site/index.html` | 56 → 56 | `f97037b0` |
| `README.md`（:44、測試行、第 86 輪段落） | 271 → 273 | `308e316f` |
| `docs/iterations/README.md`（第 86 輪一行，插在第 85 輪之後） | 77 → 78 | `e9253641` |
| `tests/test_iter86.py`（新） | 286 | `72a1b148` |

程式改動約 30 行（上限 770）；測試 286 行＋舊測試 36 行（上限 580）。

## 四、舊測試（36 行、23 檔，和 02-pm 第四節逐行相同）

- 指令字面 19 行：`test_iter03:953`、`43:312、328`、`53:331、357`、`54:336、382`、`55:373`、`62:70、165、169、219、292、324`、`81:37、56、57、233、310`。
- 整檔雜湊 2 行：`test_iter74:35` → `ccaaea3d`；`test_iter76:34` → `36d49be1`、`531542ab`。
- 版號 13 行（`00f83003` → `855a4047`、`8af1bbbf` → `0b2883ee`）：`test_iter56:261`、`57:139`、`60:190`、`61:279`、`63:239`、`64:173`、`65:247`、`67:21`、`68:22`、`70:27`、`71:25`、`72:29`、`73:28`。
- 其他 2 行：`test_iter28:200`（泡泡圖新寫法）、`test_iter64:29` `etfWatchTable` → `9eb26d65b0f2`。
- 沒有其他舊測試要改。

## 五、驗證（SA 已做）

- 工作目錄 `git apply --check` 通過。
- 副本（rsync，排除 `.git`、`.env`、`_backups`、`_archive`、`logs`）套用後全部測試 85 檔 0 FAIL（`tests/` 沒有 `test_iter82`，含新檔共 85 檔）。
- 副本匯出 1 次 37.5 秒（基準 37～38 秒）：`latest.json` 841,653 → 841,828 bytes（+175），和匯出前比只多 25 檔 `y1` 與 `status.exported_at`；名單和 02-pm 1-5 的 25 檔相同，`y1` 都緊接 `dvc`；`stocks/`、`etfp/` 等其他檔逐位元組相同。匯出後全部測試仍 0 FAIL（`test_iter86` 印「y1：25 檔，和規則重算相同」）。
- 8001（副本 `site/`）：1024 從「顯示全部」Tab →「漲跌 ▼」，Enter →「漲跌 ▲」、空白鍵 →「漲跌 ▼」，焦點不動、scrollY 378.5 不變；Tab×3 →「食品」列，Enter 展開、空白鍵收起，焦點都在該列、焦點框看得到；Shift+Tab 回「20 日」。375 同樣流程通過。ETF 列表 25 個「未滿一年」（320 寬第二行小字，不撐寬頁面）；自選 00400A、00987B 有、0050 沒有；2330「去年 12 月只有去年，供參考」、3718「去年 12 月沒有資料」；泡泡圖 714 筆滑過文字 0 筆 `±0.0`、60 筆 `0.0億/天`。主控台 0 錯誤。結束清 localStorage、視窗重設 desktop＋light、關分頁、用記下的 PID 停伺服器，lsof 8001／8002 無人使用。
- 禁用詞（RULES 列表與 `test_iter61.WORDS`／`test_iter75.WORDS`）：diff 新增行、本文件 0 命中。

## 六、上線步驟（給 PG）

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑（8000 的 serve 不要動）。
2. `git apply --check docs/iterations/86/03-design.diff` 後 `git apply`。
3. 全部測試 0 FAIL：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`（`test_iter86` 此時印 ⏳ 未匯出）。
4. 匯出 1 次 `python3 -m twstock export`，記錄耗時並和基準 37～38 秒比，差 3 秒以上要回報；`latest.json` 約 +175 bytes，`stocks/`、`etfp/` 大小與檔數不變（只差當天資料）。
5. 匯出後再跑全部測試 0 FAIL（`test_iter79`、`test_iter83` 讀 `site/data` 修改時間，要整批匯出後才通過）；`test_iter86` 應印「y1：N 檔，和規則重算相同」，N 和 02-pm 的 25 檔不同時逐檔用 R425 說明原因（新配息、新上市）。
6. 8001 冒煙（`python3 -m http.server 8001` 從 `site/`，用 `$!` 記 PID）：今日頁類股表 Tab／Enter／空白鍵、ETF 列表與自選「未滿一年」、2330 月營收說明、主控台 0 錯誤；結束清 localStorage、視窗重設、用 PID 停伺服器。

## 七、回復方式

- 匯出前：`git apply -R docs/iterations/86/03-design.diff`。
- 匯出後：先 `git apply -R`，再匯出 1 次（`latest.json` 回到沒有 `y1`）；舊網站遇到有 `y1` 的檔案也不會出錯（只多一個鍵）。

## 八、風險

- 焦點放回只在鍵盤觸發的重畫；「顯示全部」按鈕按 Enter 後焦點回頁首（D593＝A，本輪不做）。
- `tr` 設 `tabIndex` 後螢幕報讀器會讀整列文字，沒有 `role="button"`；規格沒要求，維持原型。
- `y1` 以本站第一筆行情日當掛牌起點；資料起點（2025-10-30）之前掛牌的 ETF 不會誤標，但若日後清掉舊行情，規則需要重看。
- 匯出耗時：多 25 次日期比較，副本實測 37.5 秒，在基準範圍內。

## 九、給 QA 的重點

1. 16 行逐字、`--help` 的 `usage:`，README:44 與其他 `python -m` 沒動（驗收 1～3）。
2. 鍵盤：「類股」「收盤」欄頭不停；排序與展開後焦點在同一欄／列；空白鍵不捲頁；滑鼠點不出現焦點框（驗收 4～7）；`sxCard` 和改前逐字相同。
3. 月營收：用個股檔自算各種 M 與去年月份組合，對 1-3 表（驗收 8）。
4. 泡泡圖滑過 ±0.05 邊界（驗收 9）。
5. 匯出後 `y1` 名單用 R425 自算、鍵順序、配息率 `--` 時不加小字（驗收 10～12）。
6. 舊測試只改第四節 36 行；320／375／1024 × 淺／深看焦點框與小字（驗收 13～15）。
