# 第 86 輪｜PG：套用與上線

- 依 `86/03-design.md` 第六節；底稿 HEAD `c7deb51`；D584～D593 全部 A；舊測試 36 行、23 檔已同意。資料日 2026-12-15。
- 0 個外部請求；資料庫只有 `check`（唯讀）與匯出 1 次；沒有跑 collect／history／backup；沒有 commit。

## 一、套用前
- `pgrep -fl twstock`：只有使用者 8000 的 `serve`（PID 10721，沒動），沒有 collect／history／catchup／export。
- 基準：整份 `site/data` 複製到 scratchpad `pg86/base_data`（2,391 檔，`latest.json` 841,653 bytes，`stocks/` 54,092 KB、`etfp/` 6,832 KB）；`check` 輸出存 `pg86/check_before.txt`（結果：無異常）。
- `git apply --check` 通過 → `git apply docs/iterations/86/03-design.diff`。

## 二、核對（全部和設計相同）
- 11 個檔的行數與 sha1 前 8 碼和 03-design 第三節逐一相同；`index.html`：`app.js?v=855a4047`、`stock.js?v=0b2883ee`。
- numstat：程式 health 9/9、catchup 2/2、history 1/1、`__main__` 3/3、export +2、app.js +8/-4、stock.js +3/-1、index.html 2/2、README +3/-1、iterations/README +1；舊測試 36 行、23 檔（和第四節相同）；新檔 `tests/test_iter86.py` 286 行。
- 三個 python 檔已無 `python -m twstock`。

## 三、測試與匯出
- 匯出前全部測試 85 檔 0 FAIL。
- 匯出 1 次：程式自報 37.1 秒（外層計時 37.5 秒），在基準 37～38 秒內。
- 和基準比對：2,391 檔中只有 `latest.json` 不同（841,653 → 841,828，+175 bytes）；內容只多 25 檔 `y1` 與 `status.exported_at`；名單和 02-pm 1-5 的 25 檔完全相同，`y1` 都緊接 `dvc`、值為整數 1；`stocks/`、`etfp/` 等其他檔逐位元組相同。
- 匯出後全部測試 85 檔 0 FAIL；`test_iter86` 印「y1：25 檔，和規則重算相同」。
- `check` 匯出後和基準比：只差第一行「現在」時刻，結果仍是無異常。

## 四、提示指令可直接執行（只跑 `--help`／`check`）
- `python3 -m twstock --help`、`history --help`、`export --help`、`setup-db --help`、`serve --help`：`usage:` 開頭都是 `python3 -m twstock`，在終端機可直接執行。

## 五、8001 冒煙（工作目錄 `site/`，`$!` 記 PID 28407，瀏覽器窗格已顯示）
- 1024 淺色：從「顯示全部」Tab →「漲跌 ▼」，Enter →「漲跌 ▲」、空白鍵 →「漲跌 ▼」，焦點不動、scrollY 378.5 不變；Tab×3 →「食品」列，Enter 展開（列數 11→14）、空白鍵收起，焦點都在該列、焦點框看得到；Shift+Tab 回「20 日」。可聚焦元素只有 3 個排序欄＋10 列。
- 375 深色、320 深色：同樣流程通過，scrollY 不變，頁寬不超出。
- ETF 列表：1024／375 深／320 淺／320 深都是 25 個「未滿一年」（提示文字正確，頁寬 = 視窗寬）；配息率 `--` 的列沒有。
- 自選（00400A、00987B、0050）：375 淺、1024 深都是 00400A、00987B 有，0050 沒有。
- 月營收：2330「去年 12 月只有去年，供參考。」、3718「去年 12 月沒有資料。」
- 泡泡圖 20 個 frame、680 筆滑過文字：`+0.0`／`-0.0` 0 筆，`0.0億/天` 53 筆（今天資料，SA 副本是 714／60）。
- 主控台 0 錯誤。結束已清 localStorage、視窗重設 desktop＋light、關分頁、`kill 28407`（先 `ps` 確認是自己的 http.server），lsof 8001／8002 無人使用。

## 六、觀察（不擋上線）
- 375 深色時類股列的焦點框是瀏覽器預設 outline（1px 淺色），上下兩條線看得到，左緣被 `.tbl-wrap` 捲動容器切掉一點；1024 淺色清楚。本輪設計沒有改 CSS，交 QA 驗收 15 判斷。

## 七、待決
- 無新 D（下一個 D594）。

## 八、狀態
- git：程式 9 檔、README 2 檔、舊測試 23 檔已修改；新增 `tests/test_iter86.py`；`docs/iterations/86/`、`docs/iterations/82/` 未追蹤；`site/data` 已匯出（git 不追蹤）。未 commit。
- port：8001／8002 空；8000 使用者的 serve 照常。
