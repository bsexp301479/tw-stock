# 第 100 輪 SA（PM 兼）：D784 `test_iter99` 補反證＋F87-10 查證紀錄

- 日期：2026-12-21；HEAD 0b8eab2。
- 依據：`100/02-pm.md`（A1～A14、D786～D791）、`99/05-qa.md` 第四節與 D784=A。
- 副本：`/private/tmp/claude-501/s/952825342630/scratchpad/sa100/repo/`（rsync 排除 `.git`、`.env`、`_backups`、`_archive`、`logs`，不排除 `site/data`；副本不連資料庫）。

---

## 一、F87-10 查證的執行方式（A1）

- 腳本放在 scratchpad（`sa100/req1.py`、`sa100/req2.py`），以 `python3 -u -I` 執行，`sys.path` 指到副本，呼叫副本的 `twstock.fetch.request("GET", url, expect_json=False, isolated=True)`：User-Agent、`Accept`、TLS 設定、節流（`www.sitca.org.tw` 不在 `MIN_INTERVAL`，用 `DEFAULT_INTERVAL` 3 秒）都和收集相同；`isolated=True` 失敗不重試，所以 404 也只算 1 次。
- 第 1 次 `robots.txt` → 404；第 2 次首頁 → 200（11,385 bytes）。結果與判斷見 `02-pm.md` 第二節。回應存 `sa100/fetched/home.html`，只用 `python3 -I` 以正規式讀連結、表單、meta，沒有在瀏覽器開。

---

## 二、D784 修改內容（`03-design.diff`，1 檔 +3／−3 改＋3 加，git numstat `6 3`）

| 位置（改前行號） | 改動 | 目的 |
|---|---|---|
| `tests/test_iter99.py:56` | `LAT["gone"]` 最後一筆後加 1 行 `"9867": {"n": "三商壽", "i": "其他", "d": "2026-03-02"}`（原行尾 `}}}` 改成 `},`，新行收尾） | 同名的 2 檔 `gone`，搜「三商壽」才看得出組內順序 |
| `tests/test_iter99.py:61` | `App = { latest: L, watch: new Set() }` → `watch: new Set(['5371'])` | 讓 `gone` 列 5371 在自選中，加星號的改壞才會顯現 |
| `tests/test_iter99.py:81` | `o["三商壽"] == ROW(2867…)` → `ROW(2867…) + ROW(9867…)` | 鎖「依代號」：2867 在 9867 前 |
| `tests/test_iter99.py:155` 後 | 反證 +2 項：「gone 組內代號倒序」（`pick(Object.entries(App.latest.gone \|\| {}).reverse())`）、「自選的 gone 列加星號」（`最後成交 ${s.d}</span>${App.watch.has(c) ? '★' : ''}</a>`） | 讓 `test_contrast` 自己證明擋得下 |

- 其他情境的預期不受影響（副本實跑）：`9867` 不以 `28`、`9999`、`00986B` 開頭，名稱不含「中光電」「台」「測」「a<」；`中光電` 的 `qstar` 仍只有 3718 一個（5371 是 `gone` 列，沒有星號；這正是被鎖住的行為）；`x1`（刪掉 `gone` 後搜「三商壽」）仍是找不到。
- 新增字串用詞：`check_words` 會讀整個 `test_iter99.py`，套用後 `test_files_words` 通過（A11）。
- **舊測試改動逐行**（`test_iter99` 是第 99 輪測試，屬舊測試；D784=A 已同意約 4 行）：改 3 行（:56、:61、:81）、加 3 行（:57 新 `gone`、:157、:158 兩項反證），共 6 行。沒有其他舊測試改動。

---

## 三、README

- `README.md:143` 已有 `python3 tests/test_iter99.py` 那行；本輪沒有新增測試檔、測試說明不變，**README 不用改**，diff 不含 README。
- `docs/iterations/README.md` 的「- 第 100 輪（」輪次紀錄由主流程在 commit 前補（同前幾輪做法）；`test_iter99.check_files` 只檢查「- 第 99 輪（」，不受影響。

---

## 四、副本驗證（A7～A10）

1. `git apply --check -v docs/iterations/100/03-design.diff`（專案根目錄，只 check 沒有 apply）→ `Checking patch tests/test_iter99.py...`，通過；`git apply --numstat` → `6	3	tests/test_iter99.py`。
2. 副本套用後 `DB_SERVER=127.0.0.1,9 python3 -u tests/test_iter99.py` → `OK test_export`、`OK test_search`、`OK test_data`、`OK test_files_words`、「反證 22 項都被擋下」、`OK test_contrast`、全部通過。
3. 改前／改後比對（R496）：把專案裡改前的 `test_iter99.py` 與副本改後的版本各複製成副本 `tests/zz_t99cmp.py`，以同一份 `app.js` 做 2 個改壞，跑 `check_search`：

| 測試版本 | 原 `app.js` | 組內倒序 | 自選 `gone` 列加星號 |
|---|---|---|---|
| 改前 | True | **True（漏）** | **True（漏）** |
| 改後 | True | False（擋下） | False（擋下） |

   比對完已刪除 `zz_t99cmp.py`。
4. 副本全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done` → 97 檔、**0 FAIL**（約 2 分 51 秒）。

---

## 五、資料庫與環境（A2、A3）

- 本輪沒有連資料庫（0 SELECT、0 寫入、沒有 backup 需要）；沒有跑 collect／history／export。
- 外部請求 2 次（第一節）；沒有開 port（8000～8003 都沒用）；沒有停任何程式；沒有讀 `.env`；沒有改系統設定。
- 專案內只新增 `docs/iterations/100/02-pm.md`、`03-design.md`、`03-design.diff`；沒有 git 寫入、沒有部署。

---

## 六、PG 套用步驟（D791=A 時）

1. `git apply docs/iterations/100/03-design.diff`。
2. `DB_SERVER=127.0.0.1,9 python3 -u tests/test_iter99.py`，要看到「反證 22 項都被擋下」。
3. 全部測試 0 FAIL。
4. 不用匯出、不用更新任何 `?v=`（沒有動 `site/`）。
