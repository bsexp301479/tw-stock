# 第 148 輪 SA：設計

規格見 02-pm.md。`03-design.diff` 相對於 scratchpad `r148_orig`；對目前專案 `git apply --check` 通過。

## 一、程式

| 檔案 | ＋／− | 內容 |
|---|---|---|
| `twstock/collectors/openfin.py` | 93／0（新增） | 抓 6 個業別、判斷季別、對應欄位；`collect_financials`、`collect_balance` 兩個入口和原本同名同參數 |
| `twstock/collectors/financials.py` | 4／3 | `collect_financials` 多 `fetch`、`bal_fetch`，不傳就是 mopsov |
| `twstock/collectors/balance.py` | 5／5 | `collect_balance`、`collect_balance_safe` 多 `fetch` |
| `twstock/collectors/catchup.py` | 1／2 | 只改匯入來源 |

- 沒有改：計畫、收集期間、收齊條件、`check`、匯出、資料表、`history.py`、`fetch.py`。
- 沒有共用 mopsov 的解析函式：那邊靠表頭猜業別，這邊的業別由檔案決定，欄位對應寫明，少一欄就報錯。

容易出錯的地方：

- 整數要先轉浮點（`"5410830.00"`），`clean_number(v, int)` 會得到 NULL。
- 金控用加總判斷哪一欄是淨收益，不能照欄名（02-pm.md 一之 2）。
- 空白列要在檢查欄位之前略過。
- 欄名：代號、年度、季別有中英兩種；歸屬母公司淨利有「（淨損）」「（損）」兩種；資產、負債、權益有「總計」「總額」；母公司權益有三種。

## 二、舊測試改動（4 檔 8 行，待主流程同意）

| 行 | 改前 → 改後 | 原因 |
|---|---|---|
| `52:21` | 匯入加 `openfin` | 下一行要用 |
| `52:242` | `collect_financials` 雜湊 `9360e93c10ad` → `c8e7d70eec06` | 多兩個參數 |
| `52:267` | 換掉的函式 `financials` → `openfin` | 每晚的來源換了；不改會真的連網 |
| `52:549` | 反證字串加 `bal_fetch` | 呼叫多一個參數 |
| `58:159` | 假環境加一個 `catchup.collect_balance` → mopsov 版 | 這個檔測的是何時補抓與失敗處理，沿用原本的假回應；新來源的同一段流程由 `test_iter148` 測 |
| `74:35` | `catchup.py` 雜湊 `1195bf7e` → `9d4c3dcc` | 匯入改了 |
| `74:72-73` | 兩行併成一行，沒有注入例外時用 mopsov 版 | 同 `58:159` |
| `76:34` | `catchup.py` 雜湊 `623253d4` → `6781ec72` | 匯入改了 |

`test_iter106` 在基準就失敗（D1379），沒有改。

## 三、測試

- `tests/test_iter148.py` 305 行，18 項反證。fixture `openfin_115_03_mini.json` 40 KB，24 份各留 1～2 家，欄位不變。
- 流程測試跑真的 `catchup.run`，只換掉 HTTP、資料庫與匯出。
- 解析結果和 mopsov fixture 的同一家、同一季比（損益 2 家、資產負債 10 家）。
- 24 份實際檔案（1,995 家）跑完整流程：24 個請求、0 個錯誤。和資料庫 2026Q3 比，損益 11,916 格只有 4 格不同（2067 淨利、EPS；8421 營收、毛利），資產負債 9,935 格只有 4 格不同（都是 2067），全部是官方更正。
- 全部測試：143 檔 1 FAIL，就是基準也失敗的 `test_iter106`（D1379），其他 142 檔通過。

## 四、上線步驟

1. `pgrep -fl twstock` 確認沒有收集或匯出在跑。
2. 在專案根目錄 `git apply --check docs/iterations/148/03-design.diff`，再 `git apply`。`README.md` 與 `docs/iterations/README.md` 可能和同時進行的其他輪衝突，兩邊的新增行都留。若別輪也改了 `catchup.py`，要重算 `74:35`、`76:34`。
3. 跑全部測試。
4. 不用 `setup-db`、不用備份、不用重新匯出、不用部署。

## 五、第一次實際收集要看什麼

2026Q3 已收齊，現在執行 `--catch-up` 不會用到新來源。**第一次會是 2027/1/15 起收 2026Q4**（D1375 選 A 則會更早）。

1. 第一晚很可能還是上季：
   ```
   ℹ️  TWSE t187ap06：略過其他季 2026Q3 1,092 家
   📑 TWSE 2026Q4：回應 0 家，新增或更正 0 家
   ```
   這是正常的。記下哪一天開始出現 2026Q4、當時 Q3 還在不在（回答 01-sources.md 沒確認的問題）。
2. 開始有公司後，挑 2～3 家和公開資訊觀測站比對累計營收、淨利、EPS，至少一家金控。
3. 金控若出現「不等於淨收益」的錯誤，表示官方欄名又變了，看 `_fh_revenue`。
4. 5 家保險的 `revenue` 要是 NULL。
5. `check` 的「最近收集失敗」沒有季報；整次收集約多 30～60 秒。
6. 3/31 期限前後家數還是 0 → 資料集沒有換季，改用下一節的方法。

## 六、退回舊來源

`catchup.py` 刪掉 `from .openfin import …` 那行，加回：

```python
from .balance import collect_balance
from .financials import collect_financials
```

其他不用動，已寫入的資料格式相同。測試要一起退回時用 `git apply -R docs/iterations/148/03-design.diff`。只想補一季、不改程式：`python3 -u -m twstock history --start 2026-12-31 --end 2026-12-31 --only financials --force`（4 個請求）。

## 七、D1375 選 A 的寫法（未放進 diff，只試過計畫函式）

`make_plan` 在資產負債表補抓之前加：

```python
if not plan["financials"] and fin_counts and (not fq or fin_done(fin_counts, *fq, now.date(), closed)) and month_key(state.get("financials_on") or date.min) != month_key(now.date()):
    plan["financials"] = health.fin_latest_quarter(now.date())[:2]
```

12/25 會排 2026Q3、同月不再排、收集期間未收齊時照舊。實作時要處理：這些公司的「本站收錄」會是補抓當天，可能被列成最近的季報事件；「只有更正」不會觸發匯出；`test_iter10`、`test_iter58` 的計畫測試要跟著改。

## 八、沒有驗到的

- 新一季開始申報時資料集怎麼換季、每天幾點更新。兩種情況都用改過季別的資料測過，沒有真的遇過。
- 實際連線的耗時與限流（24 個請求只有主流程抓過一次）。
- Q1、Q2、Q4 的檔案欄名是否和 Q3 相同；不同會報錯，不會寫錯。
- 其他業別欄名是否也可能錯開：2026Q3 全部和 mopsov 對過，之後各季沒有自動檢查（只有金控有）。
