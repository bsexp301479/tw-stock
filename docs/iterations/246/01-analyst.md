# 第 246 輪分析：第 217～245 輪的改動，改壞時測試抓不抓得到

2027-01-02。在 scratchpad 副本（`mut246/`，不含 `.env`）做，沒有改專案程式與測試；資料庫只 SELECT 一次；沒有發外部請求。範圍 `git diff 1009ffc HEAD -- twstock site/*.js`（第 219～245 輪；第 217、218 輪在 1009ffc 以前，河流圖縱軸另外挑 1 處）。

## 一、結論

| 項目 | 結果 |
|---|---|
| 改壞 80 處 | **52 處有行為測試抓到；11 處只有雜湊或比對文字擋住；17 處完全沒擋住** |
| 沒擋住的 17 處 | 15 處要補；2 處（P12、P21）改了結果也一樣，不補 |
| 只比文字的 11 處 | 8 處順便補；3 處（J03、J17、K06）只影響捲動位置、加回的順序、寫 99% 或 100%，不補 |
| 要補的測試 | **7 個（T246-1～7），放 `tests/test_iter246.py`，195 行，約 3 秒**。原程式通過，上面 23 處全部抓到 |
| 程式本身的錯誤 | **1 項（A246-1，低）**：臨時休市的「當天有沒有法人、融資融券」確認，在單次收集裡不會起作用 |

| 編號 | 補什麼 | 改壞時使用者會看到 | 抓到 | 順序 |
|---|---|---|---|---|
| T246-1 | 期貨、期貨法人寫入後要 commit；每晚不問原網站；範圍外的日子不寫 | 畫面印「寫入 6 筆」但沒有存；官方只給最新一天，隔天中午後**補不回來** | P06 P07 P10 | 高 |
| T246-7 | 平均成本頁的按鈕到持股：存進去的成本和按鈕寫的一樣 | 按鈕寫 36.22，實際存成 0.36 元（36.22 分）；不是整數，下次讀持股會被當成壞值**刪掉** | T04 | 高 |
| T246-3 | 官方回應不對時不寫入（上櫃法人一成門檻、外資持股、漲跌家數、融資金額單位、上櫃行情給前一天） | 空值或差 1,000 倍的數字寫進資料庫，而且算收集成功 | P30～P35 | 高 |
| T246-4 | 整段匯出：這次收到營收、面額變更倍數、淨值比一年位置、期貨缺口 | 所有股票都標「這次收到營收」；面額變更前的張數差 4 倍或 16 倍 | P50 P53 P54 P56 P60 | 高 |
| T246-2 | 整段收集：期貨期限、還缺別的資料時要再執行、臨時休市、較早的缺口 | 還缺法人金額卻說「不用再為它執行」；有開盤的日子被當成休市 | P15 P18 P20 P61 | 高 |
| T246-6 | 選股「這次收到營收」方向、去年全年股利漏一檔時的寫法、換日重算 | 名單整個相反；「2026 年全年」少算一檔而沒有說 | J04 J15 J19 | 中 |
| T246-5 | 期貨缺一天時，5 日增減跨過缺口的 5 天不拿來訓練 | 上漲機率略有不同，看不出來 | P58 | 低 |

傾向：7 個都補（同一個檔）。時間不夠時 T246-5 可以不做。

## 二、程式問題

### A246-1（低）臨時休市的第二道確認沒有作用

- 第 241 輪 R1316 加了「當天有法人或融資融券就不判休市」（`twstock/collectors/catchup.py` `_run_locked` 的 `traded`）。但 `twstock/collectors/daily.py:1273` 在同市場行情是 0 筆時，**不會去問**法人與融資融券，所以行情兩邊都是 0 的那次執行，`traded` 一定是 False。只有前一次執行已經收到法人時才有用，而那時行情多半也已經收到。
- 期交所行情對更早的日子一定是 0（`is_adhoc_closure` 的說明也這樣寫），所以原本「三個來源都沒有」實際只剩上市、上櫃兩個。
- 重現（`test_iter03` 的假官網）：11/02 有開盤、期貨法人收到 9 筆；上市、上櫃行情回「沒有資料」但沒有報錯。11/03 12:00 執行 `collect --catch-up`：
  - 畫面：`🌀 2026-11-02 上市、上櫃行情和法人、融資融券都沒有資料，判定為臨時休市`，最後一行 `✅ 10/30 收集齊全（近 10 個交易日）`。整次沒有發出 T86 請求。
  - 應該是：11/02 列為沒有收到，請使用者再執行。
- 影響：要兩個交易所在隔天都對有開盤的日子回「沒有資料」才會發生。**還沒發生過**（`market_holidays` 沒有任何 `adhoc` 列）。發生時那天不再補抓，也不報異常，要用 `collect --date` 才能復原。
- 最小改法（1 行）：`traded` 的清單加上 `"futures_oi", "index.TPEX"`。這兩項不看行情就會問，而且列上有官方自己的日期。不加主動 ETF 持股：它的日期是用交易日往回推的，颱風天會誤判成有開盤。
- 已在副本試過：上面的情況改成「❌ 11/02 有 21 項沒有收到」；真的都沒有資料時照舊判休市；`test_iter03`、`test_iter246` 通過。
- 會動到的測試：`test_iter241.check_closure`（假資料只有 4 個鍵，要加 2 個）、`test_iter74`、`test_iter76`（原始碼雜湊）。**T246-2 沒有鎖住現在的錯誤行為**，改不改都會通過。
- 傾向：做。

## 三、做法與限制

- 每處改壞一個副本，同步換掉 `index.html` 與測試裡的 `?v=` 雜湊，避免因版本號失敗。先跑第 215 輪以後的測試加上提到該函式的測試（略過 12 秒以上的），沒抓到與只比文字的再合併跑全部 231 個測試；合併後才失敗的再單獨確認是哪一處（P08、P47、P48 因此改列為抓到）。未改動的副本 231 個測試 0 FAIL。
- 沒有逐處單獨跑全部測試；「只比文字」是看失敗的那一行判斷的。
- P12（補不到的判斷漏看筆數）：讀進來的列筆數一定大於 0，結果相同。P21（還有尚未公布也說不用再跑）：過了期限以後不會再有「尚未公布」。
- 沒有挑：純文字說明、CSS、圖表日期格式；返回時的捲動位置只有比對文字（J03），要在瀏覽器裡才測得到。

## 四、逐處結果

| 編號 | 位置 | 改壞的內容 | 結果 | 由哪個測試 | 補 |
|---|---|---|---|---|---|
| P01 | `futures.py` openapi_daily | 日盤收盤全空也寫入 | 抓到 | 238 |  |
| P02 | `futures.py` openapi_institutional | 期貨法人不足 9 列也寫入 | 抓到 | 238 |  |
| P03 | `futures.py` parse_institutional | 空方未平倉讀成多方 | 抓到 | 237 |  |
| P06 | `futures.py` collect_futures | 台指期寫入後少 commit | 沒抓到 | — | T246-1 |
| P07 | `futures.py` collect_futures_institutional | 期貨法人寫入後少 commit | 沒抓到 | — | T246-1 |
| P08 | `futures.py` collect_futures_institutional | 期貨法人不檢查日期範圍 | 抓到 | 03、69 |  |
| P09 | `futures.py` collect_futures | 台指期不檢查迄日 | 抓到 | 237 |  |
| P10 | `futures.py` collect_futures_institutional | 每晚收集法人也問原網站 | 沒抓到 | — | T246-1 |
| P11 | `futures.py` API_INSTI_NAME | 小台微台對調 | 抓到 | 237 |  |
| P12 | `health.py` gone | 補不到的判斷：之後沒收到也算 | 沒抓到 | — |  |
| P13 | `health.py` gone | 其他資料集的缺口也當補不到 | 抓到 | 222、238 |  |
| P14 | `health.py` missing_keys | 補不到的每晚重問 | 抓到 | 03、238 |  |
| P15 | `catchup.py` _run_locked | 有法人資料仍判臨時休市 | 只比文字 | 241 比整行文字、74 雜湊 | T246-2 |
| P16 | `tradingcal.py` is_adhoc_closure | 當天就判臨時休市 | 抓到 | 03 |  |
| P17 | `catchup.py` _run_locked | 只看上市有沒有交易 | 抓到 | 241、74 |  |
| P18 | `catchup.py` _run_locked | 期限當天就說補不回來 | 只比文字 | 74、76 雜湊 | T246-2 |
| P19 | `catchup.py` old_gaps | 較早缺口看成最近的日子 | 抓到 | 222 |  |
| P20 | `catchup.py` last_lines | 還缺其他資料也說不用再跑 | 沒抓到 | — | T246-2 |
| P21 | `catchup.py` last_lines | 還有尚未公布也說不用再跑 | 沒抓到 | — |  |
| P22 | `catchup.py` last_lines | 還有缺口時少寫再部署 | 抓到 | 242 |  |
| P24 | `daily.py` _signed | 不認得的符號當成上漲 | 抓到 | 243、244、51 |  |
| P25 | `daily.py` _filled | 半數讀不出的檢查失效 | 抓到 | 243 |  |
| P26 | `daily.py` fetch_twse_daily | 漲跌符號 5% 門檻失效 | 抓到 | 244 |  |
| P27 | `daily.py` _of_day | 當天尚未公布也報錯 | 抓到 | 243 |  |
| P29 | `daily.py` _of_day | 官方給別天的資料照寫 | 抓到 | 243 |  |
| P30 | `daily.py` _tpex_tables | 上櫃行情不核對日期 | 只比文字 | 243 check_wired 比文字 | T246-3 |
| P31 | `daily.py` fetch_tpex_insti | 上櫃法人欄位檢查放寬到一半 | 沒抓到 | — | T246-3 |
| P32 | `daily.py` _collect_key | 外資持股欄空值照寫 | 沒抓到 | — | T246-3 |
| P33 | `daily.py` _collect_key | 漲跌家數空值照寫 | 沒抓到 | — | T246-3 |
| P34 | `daily.py` parse_twse_margin | 融資金額單位改了照收 | 只比文字 | 243 check_wired 比文字 | T246-3 |
| P35 | `daily.py` parse_tpex_margin | 上櫃融資金額單位改了照收 | 只比文字 | 243 check_wired 比文字 | T246-3 |
| P37 | `openfin.py` fetch_balance | 資產負債檢查失效 | 抓到 | 243 |  |
| P38 | `profile.py` parse_profiles | 一家缺上市日就整批不更新 | 抓到 | 243、59、69 |  |
| P39 | `alerts.py` parse_twse_notice | 上市注意股少原因欄照收 | 抓到 | 243 |  |
| P40 | `alerts.py` roc_date | 西元年再加 1911 | 抓到 | 243 |  |
| P41 | `alerts.py` fetch_alerts | 重複時留下沒有原因的 | 抓到 | 244 |  |
| P43 | `alerts.py` fetch_tpex_notice | 上櫃注意股只查一天 | 抓到 | 220 |  |
| P44 | `revenue.py` _revise | 上月營收大量不同照寫 | 抓到 | 243 |  |
| P45 | `revenue.py` collect_monthly_revenue | 報錯市場少 rollback | 抓到 | 243 |  |
| P46 | `revenue.py` collect_monthly_revenue | 營收報錯不往外丟 | 抓到 | 243 |  |
| P47 | `revenue.py` _revise | 更正只收變大的 | 抓到 | 163、168 |  |
| P48 | `revenue.py` _revise | 更正後累計加減反 | 抓到 | 168 |  |
| P49 | `export.py` revenue_new | 這次收到營收：當天的漏掉 | 抓到 | 236 |  |
| P50 | `export.py` export_all | 這次收到營收用錯日期（全部股票都標） | 沒抓到 | — | T246-4 |
| P51 | `export.py` etf_div_less | 配息變少：半年配也只和上次比 | 抓到 | 190 |  |
| P52 | `export.py` breadth_calc | 站上均線不留誤差 | 抓到 | 05 |  |
| P53 | `export.py` export_all | 面額變更不放進張數換算 | 沒抓到 | — | T246-4 |
| P54 | `export.py` export_all | 面額變更倍數倒過來 | 沒抓到 | — | T246-4 |
| P55 | `export.py` futures_gaps | 期貨缺口算到最新一天之後 | 抓到 | 242 |  |
| P56 | `export.py` export_all | 淨值比位置拿本益比比較 | 沒抓到 | — | T246-4 |
| P57 | `export.py` eps_jump | EPS 換股數：季底股數不吻合也用 | 抓到 | 83 |  |
| P58 | `forecast.py` build_forecast | 跨缺口的 5 日增減仍拿來訓練 | 沒抓到 | — | T246-5 |
| P59 | `forecast.py` load_oi | 法人空值混入因子 | 抓到 | 238 |  |
| P60 | `export.py` export_all | 匯出時沒有傳期貨缺口 | 沒抓到 | — | T246-4 |
| P61 | `catchup.py` _run_locked | 較早缺口提示不印 | 只比文字 | 74、76 雜湊 | T246-2 |
| J01 | `app.js` localStore | 存不進去時自選持股假裝存好 | 抓到 | 114、118、205、242 |  |
| J02 | `app.js` localStore | 記憶體舊值蓋過已儲存的 | 抓到 | 242 |  |
| J03 | `app.js` route | 重新搜尋當成返回 | 只比文字 | 242 check_route 比文字 |  |
| J04 | `app.js` holdDv | 去年全年股利漏一檔不提 | 只比文字 | 151 比文字 | T246-6 |
| J05 | `app.js` holdDv | 去年全年股利多 10 倍 | 抓到 | 205、221 |  |
| J06 | `app.js` holdDvHTML | 還在讀取就寫去年全年 | 抓到 | 221 |  |
| J07 | `app.js` holdDy | 持股近 5 日變 4 日 | 抓到 | 225 |  |
| J08 | `app.js` holdDy | 這個月起點取最早一天 | 抓到 | 225 |  |
| J09 | `app.js` dyTbl | 這個月比例分母錯 | 抓到 | 225 |  |
| J10 | `app.js` screenRow | 除息天數從資料日算 | 抓到 | 49 |  |
| J11 | `app.js` App.dspSoon | 開始日當天仍寫即將處置 | 抓到 | 230 |  |
| J14 | `app.js` renderScreen | 改門檻後檔數不更新 | 抓到 | 224 |  |
| J15 | `app.js` SCREEN_CONDS | 這次收到營收條件相反 | 只比文字 | 64 雜湊 | T246-6 |
| J17 | `app.js` setupSearch | 自選連續移除加回不在原位 | 只比文字 | 244 check_text 比文字 |  |
| J18 | `app.js` renderWatch | 自選這次收到營收相反 | 抓到 | 127、20、23、27 |  |
| J19 | `app.js` route | 換日後除息天數不重算 | 沒抓到 | — | T246-6 |
| K01 | `stock.js` renderBand | 河流圖縱軸不以股價為主 | 抓到 | 218 |  |
| K03 | `stock.js` renderBase | 前 3 季不提醒前一年重編 | 抓到 | 244 |  |
| K04 | `stock.js` chipI | 淨值為負仍顯示淨值比 | 抓到 | 240 |  |
| K05 | `stock.js` chipI | 淨值為正的反而不顯示 | 抓到 | 240 |  |
| K06 | `stock.js` chipI | 一年位置不是最高卻寫 100% | 只比文字 | 233 數文字次數 |  |
| T01 | `tools.js` tlAcSave | 別的分頁改過仍覆蓋持股 | 抓到 | 235 |  |
| T02 | `tools.js` tlAcSave | 存回成本單位錯（元當分） | 抓到 | 235 |  |
| T03 | `tools.js` tlAcSave | 存不進去仍說已改 | 抓到 | 235 |  |
| T04 | `tools.js` tlAcOut | 按鈕帶的成本單位錯 | 沒抓到 | — | T246-7 |

## 五、測試碼（`tests/test_iter246.py`，可直接使用）

```python
"""第 246 輪測試：第 217～245 輪改過、改壞時沒有測試會發現的行為。不連網、不連資料庫。執行：python3 tests/test_iter246.py"""
import contextlib
import copy
import io
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter03 as T3  # noqa: E402
import test_iter04 as T4  # noqa: E402
import test_iter41 as T41  # noqa: E402
import test_iter215 as T215  # noqa: E402
import test_iter237 as T237  # noqa: E402
from test_iter205 import BASE, STK  # noqa: E402
from test_iter52 import _grab, _node  # noqa: E402
from twstock import export as X  # noqa: E402
from twstock.analysis import forecast as FC  # noqa: E402
from twstock.collectors import daily, futures as F  # noqa: E402
from twstock.fetch import SchemaError  # noqa: E402
from twstock.tradingcal import trading_days  # noqa: E402

APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")


def raises(f, *a):
    try:
        f(*a)
    except SchemaError:
        return True
    return False


def check_futures():
    """T246-1：期貨、期貨法人寫入後一定要 commit（官方只給最新一天，沒存到就補不回來）；每晚收集不問原網站；不在範圍內的日子不寫。"""
    oi9 = [{**T237.OI, "ContractCode": c, "Item": w} for c in F.API_INSTI_NAME for w in F.INVESTOR]
    for fn, merge in ((F.collect_futures, "merge_futures"), (F.collect_futures_institutional, "merge_futures_institutional")):
        log = []
        conn = mock.MagicMock()
        conn.commit = lambda: log.append("commit")

        def req(method, url, **k):
            if "openapi" not in url:
                log.append("原網站")
                return SimpleNamespace(content=b"")
            return oi9 if F.API_INSTI in url else T237.DAY6
        with mock.patch.object(F, "request", req), mock.patch.object(F.db, "connect", lambda: conn), mock.patch.object(F, "load_closed", lambda c: set()), \
                mock.patch.object(F, merge, lambda c, rows: log.append(len(rows))), contextlib.redirect_stdout(io.StringIO()):
            n = fn(date(2026, 12, 28), date(2026, 12, 31))
            if log != [n, "commit"] or n != {"merge_futures": 6}.get(merge, 9):
                return fn.__name__, log
            log.clear()
            if fn(date(2026, 12, 28), date(2026, 12, 30)) != 0 or log:
                return fn.__name__, "範圍外", log
    return True


def check_run():
    """T246-2：整段收集跑一次。期貨的期限是下一個交易日中午；還缺別的資料時要請人再執行；有法人資料的日子不判臨時休市；較早的缺口要印。"""
    def go(now, skip=("futDataDown",), prep=None):
        w = T3.World(T3.D(10, 30))
        w.publish(T3.FIRST_DAY, *skip)
        if prep:
            prep(w)
        return T3.run_world(w, now)[1]
    soon, late = "最晚 11/03 中午前要收到", "這天的期貨多半已補不回來"
    for now, a, b in ((T3.T(11, 2, 22, 30), soon, late), (T3.T(11, 3, 11, 59), soon, late), (T3.T(11, 3, 12), late, soon)):
        o = go(now)
        if a not in o or b in o:
            return now, o[-400:]
    only, more = go(T3.T(11, 3, 12)), go(T3.T(11, 3, 12), ("futDataDown", "BFI82U"))
    if "不用再為它執行" not in only or "不用再為它執行" in more or "2 項沒有收到" not in more:
        return "還缺別的", more[-400:]
    no = ("futDataDown", "futContractsDateDown", "MI_INDEX", "dailyQuotes")
    had = lambda k: lambda w: w.rows[k].update({T3.FIRST_DAY: T3.Row(700)})
    shut = ["判定為臨時休市" in go(T3.T(11, 3, 12), no, p) for p in (None, had("insti.TPEx"), had("margin.TWSE"))]
    if shut != [True, False, False]:
        return "臨時休市", shut
    old = trading_days(T3.D(9, 28), T3.D(10, 9), T3.CLOSED)[-1]
    o = go(T3.T(11, 2, 22, 30), (), lambda w: w.rows["sbl.TWSE"].pop(old))
    return ("更早還有缺口" in o and f"{old:%m/%d}" in o) or ("缺口", o[-400:])


def check_official():
    """T246-3：官方回應不對時不寫入：上櫃法人一成以上對不上、外資持股與漲跌家數空值、融資金額單位改了、上櫃行情給前一天。"""
    d, saved = date(2026, 12, 31), []
    row = ["3085"] + ["0"] * 23
    for i, v in {4: 500, 7: 100, 10: 600, 11: 150, 12: 50, 13: 100, 16: 20, 19: 10, 22: 30, 23: 730}.items():
        row[i] = str(v)
    swap = row[:]
    swap[10], swap[13] = row[13], row[10]
    insti = lambda bad: {"tables": [{"data": [[str(3000 + i), *(swap if i < bad else row)[1:]] for i in range(20)]}]}
    with mock.patch.object(daily, "request", lambda *a, **k: insti(3)):
        if not raises(daily.fetch_tpex_insti, d):
            return "上櫃法人"
    with mock.patch.object(daily, "request", lambda *a, **k: insti(2)):
        if len(daily.fetch_tpex_insti(d)) != 20:
            return "上櫃法人 1 成以內"
    with mock.patch.object(daily, "_save", lambda *a: saved.append(a)):
        q = [{"stock_code": str(1100 + i), "issued": 1000, "fh_shares": None} for i in range(5)]
        with mock.patch.object(daily, "fetch_qfii", lambda *a: q):
            if not raises(daily._collect_key, "qfii.TWSE", d, {}):
                return "外資持股"
        b = {"up": None, "up_limit": 1, "down": 1, "down_limit": 1, "flat": 1}
        with mock.patch.object(daily, "fetch_tpex_breadth", lambda *a: b):
            if not raises(daily._collect_key, "breadth.TPEx", d, {}):
                return "漲跌家數"
    tot, tp = copy.deepcopy(T4.TW_MARGIN_TOTAL), copy.deepcopy(T4.TPM_SUMMARY)
    tot["data"][2][0], tp[1][1] = "融資金額(元)", "融資金(元)"
    with mock.patch.object(T4, "TW_MARGIN_TOTAL", tot):
        if not raises(daily.parse_twse_margin, T4._tw_margin()) or not raises(daily.parse_tpex_margin, T4._tp_margin(summary=tp)):
            return "融資金額單位"
    old = {"date": "20261230", "tables": [{"fields": ["代號"], "data": [["3085"]]}]}
    with mock.patch.object(daily, "request", lambda *a, **k: old), mock.patch.object(daily, "tw_now", lambda: datetime(2026, 12, 31, 18)), contextlib.redirect_stdout(io.StringIO()):
        if daily._tpex_tables("afterTrading/dailyQuotes", d):
            return "上櫃給前一天"
    return not saved


def check_export():
    """T246-4：整段匯出：這次收到的營收只標資料日當天收到的；面額變更的張數倍數；淨值比一年位置；期貨缺口有交給籌碼因子。"""
    D, got = T215.DAYS, []
    seen = lambda d: datetime(d.year, d.month, d.day, 20)
    rev = [(c, 2026, 1, 500, 1.0, 30.0, seen(d), None, None) for c, d in (("1111", D[-1]), ("2222", D[-2]))]

    class Cur(T215.Cur):
        T = (("index_code = 'TAIEX' ORDER BY trade_date", [(d,) for d in D]), ("FROM monthly_revenue m JOIN", rev),
             ("FROM price_events", [("2222", D[10], "面", 180.0, 45.0, "twse", None, None, None, None)]), *T215.Cur.T)
    have = [d for d in D if d != D[20]]
    n = len(have)
    fut = {"id": "TX", "name": "台指期近月", "d": [str(d) for d in have], "m": ["202602"] * n, **{k: [1.0] * n for k in ("o", "h", "l", "c", "ch", "v", "oi")}, "night": None}
    load = {**T215.LOAD, "_load_valuation": (None, {"1111": {"pb": [100, 1.0, 1.6]}}, None, {}, {"2222": [(d, 50.0, None, None) for d in D]}), "_load_futures": fut, "load_oi": {d: {"foreign": 1, "trust": 1, "dealer": 1} for d in have}}
    with T3.tempfile.TemporaryDirectory() as t, contextlib.ExitStack() as es, contextlib.redirect_stdout(io.StringIO()):
        for k, v in load.items():
            es.enter_context(mock.patch.object(X, k, return_value=v))
        es.enter_context(mock.patch.object(X, "build_forecast", lambda *a: got.append(a)))
        es.enter_context(mock.patch.object(X, "SITE_DATA_DIR", Path(t)))
        es.enter_context(mock.patch.object(X.db, "connect", return_value=mock.Mock(cursor=Cur)))
        X.export_all()
        L, S, b = (json.loads((Path(t) / f).read_text(encoding="utf-8")) for f in ("latest.json", "screen.json", "stocks/2222.json"))
    r = ([L["stocks"][c].get("rvn") for c in ("1111", "2222")], b.get("ck"), S["pbp"][S["codes"].index("1111")], list(got[0][3]) if len(got[0]) > 3 else None)
    return r == ([[202601, 30.0], None], [[str(D[10]), 4, 0, 1]], 99, [D[20]]) or r


def check_cross():
    """T246-5：期貨缺一天：缺口前 1 天（下一交易日跨過去）和之後 5 天（5 日增減跨過去）都不拿來訓練，共少 6 天。"""
    days = trading_days(date(2025, 1, 1), date(2026, 3, 31), set())
    lost = days[-20]
    have = [d for d in days if d != lost]
    oi = {d: {"foreign": (i * 37) % 101, "trust": (i * 53) % 97, "dealer": (i * 29) % 89} for i, d in enumerate(have)}
    ch = [1 if (i * 7) % 5 > 2 else -1 for i in range(len(have))]
    a, b = (FC.build_forecast(oi, have, ch, g)["backtest"]["n"] for g in ((), [lost]))
    return a - b == 6 or (a, b)


def check_site(app=APP):
    """T246-6：選股「這次收到營收」的方向；去年有一檔現金股利拆不開時，不能寫「去年全年」；換日後選股列重算。"""
    cond = next(x for x in app.split("\n") if x.startswith("  { id: 'rvn',"))
    row = next(x for x in app.split("\n") if "第 230 輪：選股列記著" in x)
    o = _node(BASE + re.search(r"^const dvYear = .*$", STK, re.M).group(0) + "\n" + _grab(app, "holdDv") + "\n" + _grab(app, "holdDvHTML") + "\nconst [C] = [" + cond + """
]; const D = (d, c) => ({ d, c, t: '息' }); App.latest.date = '2027-05-03';
const V = o => { App.stockCache = o; return { s: { rows: Object.keys(o).map(c => ({ c, h: [1000, 1], v: 100n, T: 100n, x: { n: c } })) }, e: { rows: [] }, all: {} }; };
const A = { 甲: { dv: [D('2026-06-11', 6)], dvy: { y: [[2026, 8, 0, 2]] } } }, f = o => holdDvHTML(V(o)).replace(/<[^>]*>/g, '').includes('2026 年全年 8,000 元');
const twParts = t => ({ date: t }), day = t => { App.now = () => t; App.rows = App.rows || [1]; """ + row + """
  return !!App.rows; };
console.log(JSON.stringify([C.f({ rvn: [202612, 5] }), C.f({}), f(A), f({ ...A, 乙: { dv: [D('2026-08-01', null)], dvy: { y: [] } } }), (App.rowD = 'a', day('a')), day('b'), day('b')]));""")
    return o is None or o == [True, False, True, False, True, False, True] or o


def check_save():
    """T246-7：平均成本頁的按鈕 → 持股：股數與成本（分）要和畫面寫的一樣。2,000 股 35.20 ＋ 219 股 45.46（手續費 14 元）= 2,219 股、36.22。"""
    st = {**T41._st("e", [("35.20", "2000"), ("45.46", "219")]), "h": "35.2|2000"}
    o = _node(T41._js("""
const st = %s; let H = { '0056': [2000, 3520], '2330': [1, 2] };
globalThis.holdLoad = () => JSON.parse(JSON.stringify(H)); globalThis.holdSave = h => !!(H = h);
App.latest.sp = App.latest.cr = undefined; TL.info = { code: '0056' }; TL.ac = st; tlHold = () => {};
const h = tlAcOut(st, { code: '0056' }, '2026-12-31'), m = h.match(/id="tlAcS" data-n="([^"]*)" data-k="([^"]*)">([^<]*)</);
if (m) tlAcSave({ dataset: { n: m[1], k: m[2] } }); console.log(JSON.stringify([m && m[3], H]));""" % json.dumps(st)))
    return o is None or o == ["改成 2,219 股、36.22", {"0056": [2219, 3622], "2330": [1, 2]}] or o


def test_all():
    for f in (check_futures, check_run, check_official, check_export, check_cross, check_site, check_save):
        r = f()
        assert r is True, (f.__name__, r)


if __name__ == "__main__":
    test_all()
    print("OK")
```
