# 第 101 輪 SA：自選卡補名稱、個股頁自選按鈕、匯出清掉 etfp/ 舊檔

- 日期：2026-12-22；HEAD 2c80964。規格見 `02-pm.md`（本輪 PM 兼 SA）。差異檔 `03-design.diff`（21 檔），在專案根目錄 `git apply --check` 通過（只 check，沒有 apply）。
- 守則：0 次外部請求、0 筆資料庫寫入（沒有連資料庫）、專案內 0 行程式修改；沒有讀 `.env`；沒有 git 寫入；沒有部署。實作、測試、試跑都在副本 `/private/tmp/claude-501/s/952825342630/scratchpad/sa101/repo/`。

---

## 一、改動清單

| 檔案 | 改動 | 行數 |
|---|---|---|
| `twstock/export.py` | `ETFP_OLD_MAX = 20` 常數；ETF 迴圈後清檔 6 行（`etfp_old`、`if`、`for`、`unlink`、`etfp_msg`，含註解 1 行）；「ETF 個股」訊息加 `{etfp_msg}` | +8 −1 |
| `site/app.js` | `watchGone`：`G = App.latest.gone \|\| {}`、`<b>{代號}</b>` 後加 `${G[c] ? ` ${esc(G[c].n)}` : ''}`；`renderWatch`「已從自選移除」加 `\|\| App.latest.gone?.[c]` | 3 行改 |
| `site/stock.js` | `#starBtn` 外包 `${gone && !watching ? '' : `…`}` | 1 行改 |
| `site/index.html` | `app.js?v=98c47bc0`、`stock.js?v=af7f1715` | 2 行改 |
| `README.md` | 測試行（接 `test_iter99`）；「- 第 101 輪自選與 ETF 舊檔：」段（接第 99 輪段落） | +2 |
| `tests/test_iter101.py` | 新檔 | +214 |
| 舊測試 15 檔 | 見第三節 | 16 行改 |

- 沒有用 `.at(`、`replaceAll` 等（`test_iter61.NODE14`）；`?.[c]` 在既有程式已有用法。
- 不改 `_write`、不改 ETF 迴圈本身、不新增 `print` 行；不改資料表、不改 `dblayout.md`。

### 清檔段（逐字，`export.py` ETF 迴圈之後）

```python
    # 第 101 輪 Q99-1：清掉 etfp/ 不在這次名單的舊檔（只限 ETF 代號檔名；這次一檔都沒寫、或舊檔超過 ETFP_OLD_MAX 檔就不刪）
    etfp_old = sorted(p.stem for p in (SITE_DATA_DIR / "etfp").glob("*.json") if p.stem not in edv and re.fullmatch(r"\d{4,6}[A-Z]?", p.stem))
    if etfp_old and n_etf and len(etfp_old) <= ETFP_OLD_MAX:
        for c in etfp_old:
            (SITE_DATA_DIR / "etfp" / f"{c}.json").unlink()
    etfp_msg = "" if not etfp_old else f"；清掉不在名單的舊檔 {len(etfp_old)} 檔：{'、'.join(etfp_old)}" if n_etf and len(etfp_old) <= ETFP_OLD_MAX else f"；⚠️ 不在名單的舊檔 {len(etfp_old)} 檔，沒有刪除（這次寫 {n_etf} 檔，上限 {ETFP_OLD_MAX} 檔）"
```

- `edv` 在迴圈裡每寫一檔就記一筆，所以「不在 `edv`」= 這次沒有寫。`glob` 不遞迴；`re.fullmatch` 擋掉 `.tmp`、小寫、7 碼以上、3 碼以下；刪除路徑由代號重組，只會落在 `etfp/` 這一層。
- 沒有 `etfp/` 資料夾時 `glob` 回空，訊息空字串。

## 二、版號

| 檔 | 改前 | 改後（sha1 前 8 碼） |
|---|---|---|
| `app.js` | `e97724c6` | `98c47bc0` |
| `stock.js` | `3887b07a` | `af7f1715` |
| `app.css`、`tools.js`、`help.js`、`compare.js` | `78787623`、`0a050889`、`50d5e2e6`、`2c6932ed` | 不變 |

## 三、舊測試（逐行，副本實跑後確定）

| 檔案:行 | 改前 → 改後 |
|---|---|
| `test_iter20:17` | `r"^\s*<button class=\"star \$\{watching"` → `r"^\s*\$\{gone && !watching \? '' : `<button class=\"star \$\{watching"`（行尾加註解「第 101 輪 Q99-15」） |
| `test_iter56:261` | `3887b07a` → `af7f1715` |
| `test_iter57:139` | `e97724c6` → `98c47bc0`、`3887b07a` → `af7f1715` |
| `test_iter60:190` | `3887b07a` → `af7f1715` |
| `test_iter61:279` | `e97724c6` → `98c47bc0` |
| `test_iter63:239` | `e97724c6` → `98c47bc0` |
| `test_iter64:29` | `"renderWatch": "35d63c361a2e"` → `"e29e351e3655"` |
| `test_iter64:173` | `3887b07a` → `af7f1715` |
| `test_iter65:247` | `e97724c6` → `98c47bc0`、`3887b07a` → `af7f1715` |
| `test_iter67:21`、`68:22`、`70:27`、`71:25`、`72:29`、`73:28` | `KEEP_V` 的 `3887b07a` → `af7f1715`（各 1 行） |
| `test_iter91:301` | `e97724c6` → `98c47bc0` |

- 合計 **16 行**（15 檔，`git apply --numstat`：每檔 1／1，`test_iter64` 2／2）。改前副本基準 97 檔 0 FAIL；套程式不改舊測試時 15 檔 FAIL，就是上表這些行。
- `?v=` 分行的鎖（例 `test_iter56:262`、`test_iter63:240`、`test_iter23` 動態算 sha1）不含這兩個版號，0 行。

## 四、測試與畫面結果

### 4-1 `tests/test_iter101.py`（214 行）

| 函式 | 內容 |
|---|---|
| `check_export` | 原始碼位置（常數 20、段落在迴圈後與 `if futures:` 前、`.unlink()` 只一處、訊息行逐字）；取出清檔段在暫存資料夾執行 6 種情況：一般（刪 00986B、020011，留 11 個干擾檔含 `etfp/old/00999.json`、`.tmp`、`0050b`、`00631LL`、`1234567`、`123`、`etfs/`、`stocks/`）、這次 0 檔、21 檔、20 檔、沒有舊檔、沒有 `etfp/` |
| `check_watch` | node 執行 `watchGone`（有 `gone`、跳脫、沒有 `gone` 的代號、拿掉 `gone`）＋取出「已從自選移除」運算式執行 |
| `check_star` | node 執行按鈕那行的 4 種組合（沒有行情×自選） |
| `check_data` | 實際 `site/data`：`etfp/` ⊇ `etfs.rows`；`latest.json` 比 `export.py` 新（新版匯出之後）時 `etfp/` = `etfs.rows` |
| `check_files`、`check_words` | 版號 6 個、README 兩處、禁用詞（含本檔、`02-pm.md`） |
| `test_contrast` | 反證 20 項：檔名不限、放寬小寫、`rglob`、刪到這次寫的檔、0 檔也刪、沒有上限、上限改 200、訊息沒印、卡片沒有名稱、名稱不跳脫、沒有 `gone` 會出錯、移除提示沒有名稱、沒有行情也給加入、自選中也隱藏、兩個版號沒更新、README 少測試行／少一段、匯出後還留舊檔、少了名單內的檔 |

- 副本：`test_iter101` 全部通過（反證 20 項都被擋下）；全部 98 檔 `DB_SERVER=127.0.0.1,9` **0 FAIL**。

### 4-2 副本試跑清檔（取代整個匯出，見 `02-pm.md` 3-3）

- 副本沒有 `.env`、不連資料庫，所以只執行 `export.py` 的清檔段：`edv` = 副本 `latest.json etfs.rows` 375 檔、`n_etf` = 375、`SITE_DATA_DIR` = 副本 `site/data`。
- 輸出 `；清掉不在名單的舊檔 1 檔：00986B`。`site/data` 全部檔案 sha1：前 2,398 檔、後 2,397 檔，`diff` 只有 `./etfp/00986B.json` 一行；`etfp/` 剩 375 檔 = `etfs.rows`。
- 之後以「`export.py` 時間設成舊的」跑 `check_data`：副本 True、專案（仍有 00986B）False，嚴格檢查有效。

### 4-3 8001 實看（副本 `site/`，PID 82456 自己 `$!` 記下，看完 `ps -p` 確認後 `kill`）

| 情境 | 結果 |
|---|---|
| 桌機：自選 2330、2867（持股 1,000 股）、5371、9999 | 「沒有最新行情」卡 3 列：「2867 三商壽　持股 1,000 股，不在合計內　移除」「5371 中光電　移除」「9999　移除」；代號粗體、名稱一般字 |
| 按 5371「移除」 | 「已從自選移除 中光電　復原」；按「復原」回 3 列 |
| `#/stock/4804`（沒有行情、不在自選） | 沒有自選按鈕，「試算」照舊；頁首「沒有最新行情」小字照舊（桌機深色、light 都看過） |
| `#/stock/2867`（沒有行情、在自選） | 「★ 已加入自選」；按一下變「☆ 加入自選」、再按回「★」（Q101-1） |
| `#/stock/2330`、`#/stock/0050` | 「★ 已加入自選」／「☆ 加入自選」，和改前相同 |
| 手機 375＋深色：`#/stock/4804`、`#/stock/2867`、`#/watch` | `scrollWidth` 375 = 視窗寬，0 橫捲；卡片名稱不截斷、移除鈕不換到下一行 |
| 主控台、伺服器記錄 | 主控台 0 錯誤；404 只有 `favicon.ico`（既有） |

- 結束：localStorage、sessionStorage 清空（0／0），視窗回 desktop＋light，分頁已關；`lsof` 確認 8001、8002 都沒有在聽；8000、8003 沒用；10721 沒動。

## 五、上線步驟（PG）

1. `pgrep -fl twstock` 確認沒有 collect／history／catchup／export 在跑。
2. 專案根目錄 `git apply docs/iterations/101/03-design.diff`（先 `--check`）。
3. 全部測試：`for f in tests/test_iter*.py; do DB_SERVER=127.0.0.1,9 python3 -u $f >/dev/null 2>&1 || echo FAIL $f; done`，要 0 FAIL（98 檔；此時還沒匯出，`check_data` 只查涵蓋）。
4. 記下匯出前 `site/data` 全部檔案 sha1（排除比對用）與 `ls site/data/etfp | wc -l`（應 376）。
5. `python3 -u -m twstock export` **1 次**（0 請求、只讀資料庫）。訊息「📌 ETF 個股 375 檔，…（etfp/，原始價）；清掉不在名單的舊檔 1 檔：00986B」（若當時 ETF 名單有變，照實記；出現 ⚠️ 就停，回報不在名單的代號，不手動刪）。
6. 核對：
   - `site/data/etfp/` 檔數 = `latest.json etfs.rows` 檔數，00986B 不在；`etfs/`、`stocks/` 檔數和匯出前相同（`stocks/` 依當天行情可能有正常變動，以檔名集合比對）。
   - 再跑 `tests/test_iter101.py`（此時 `latest.json` 比 `export.py` 新，`check_data` 嚴格檢查）與全部測試 0 FAIL。
   - 匯出耗時記下（基準 38 秒上下）。
7. 不部署；第 102 輪完成後由主流程一起部署 Cloudflare。
8. 主流程在 `docs/iterations/README.md` 補第 101 輪紀錄行（本 diff 不含，等 PG／QA 結果）。

## 六、待決

- 同 `02-pm.md` 第八節 D793～D799，SA 沒有新增 D。
