"""
collect --catch-up：找出最近 N 個交易日各資料集缺什麼，只補缺的，可一天重複執行。
collect --date：指定日期全部重抓（MERGE 覆寫），與 catch-up 共用同一個執行流程。

流程：取得鎖 → 更新日曆 → 規劃（純函式 make_plan）→ 依序抓取 → 重新讀資料庫判斷狀態 → 需要時匯出 → 寫紀錄 → 通知。
結束代碼：0 = 齊全、尚未公布、休市或另一個程序正在執行；1 = 有異常；2 = 連不上資料庫。
"""
import json
import time
from datetime import date, datetime, timedelta

import pyodbc

from .. import db, fetch, health
from ..config import DB_CONFIG, SITE_DATA_DIR, tw_now
from ..fetch import FetchError
from ..health import (REVENUE_DONE_RATIO, Row, due_days, evaluate, fin_done, fin_quarter_for, financial_counts, load_snapshot, load_state,
                      medians, missing_keys, news_covered, share_state)
from ..tradingcal import (add_adhoc, is_adhoc_closure, is_trading_day, last_full_week, load_closed, remove_adhoc, trading_days,
                          update_calendar, warn_uncovered, week_of)
from .alerts import collect_alerts
from .chains import chains_age_days, update_chains
from .daily import DAY_KEYS, PARSE_ERRORS, collect_daytrade, collect_for_date, collect_tpex_index
from .events import LOOKBACK_DAYS, collect_events
from .futures import collect_futures, collect_futures_institutional
from .industry import update_industry
from .news import collect_news, collect_news_day, fill_ir_dates
from .newlisting import collect_newlisting
from .notices import collect_notices
from .openfin import collect_balance, collect_financials      # 第 148 輪：每晚改用 OpenAPI；history 仍用 mopsov
from .profile import RESULT as PROFILE
from .revenue import collect_monthly_revenue, revenue_month_for
from .tdcc import collect_tdcc

DEFAULT_DAYS, MAX_DAYS = 10, 30
CHAINS_REFRESH_DAYS = 30
DB_RETRY_SECONDS = 60       # 開機登入時 Docker 可能還沒起來，等一下再試一次


def month_key(d: date) -> tuple:
    return d.year, d.month


def make_plan(now: datetime, n: int, snap: dict, state: dict, closed: set, revenue_counts=None, fin_counts=None, *, share=None, news=None, dt=None, bal=None) -> dict:
    """
    純函式：輸入現在時間、資料現況、執行紀錄、日曆；輸出待抓清單（不連網、不連資料庫）。
    days：評估範圍；by_date：[(日期, 鍵)]；tpex_months；futures、futures_oi：(起, 迄)；alerts：bool；
    events：(起, 迄)；revenue：[(年, 月)]；financials：(年, 季) 或 None（第 10 輪：今天在季報窗口內、今天還沒收過、還沒收齊）。
    notices：bool（第 40 輪 F40-1：除權除息預告表，和 events 同一個條件，每個新交易日一次；collect --date 不抓）。
    tdcc：{"latest": 表中最新資料日} 或 None（第 43 輪 F43-1：集保股權分散。share = share_state 的結果，None 或表不存在不排；
    表中最新一週早於 last_full_week、今天還沒抓過才排；比週不比日期，休市日也排）。
    news：待抓重大訊息的市場清單（第 53 輪 F53-3：news = 表是否存在；該市場沒有紀錄或最近一次成功的出表日期早於今天才排，休市日也排）。
    news_days：[(發言日, 是否交易日)]（第 54 輪 F54-2：依日期補抓。max(今天 − 14, OpenAPI 最早收過的發言日) ～ 昨天還沒收過的日曆日，舊到新；
    昨天只在這次不抓 OpenAPI 時排；表不存在或還沒有 OpenAPI 紀錄 → []）。
    dt_fix：[(日期, 市場)]（第 55 輪 F55-2：當沖重抓。dt = dt_state 的第 2 項，None 不排；評估範圍內 fin = 0，而且
    fetched_on 早於今天，或今天就是 T+2 而且已有今天的列；舊到新、同一天上市先）。
    balance：(年, 季, 缺的家數)，只在要排時才有這個鍵（第 58 輪 F58-1：bal = health.balance_gap 的結果；季報窗口內、這次沒排季報、
    今天還沒成功收過季報也還沒補過資產負債表、本季有損益表沒有資產負債表的公司 ≥ 1 家）。
    """
    days = due_days(now, n, closed)
    plan = {"days": days, "by_date": [], "tpex_months": [], "futures": None, "futures_oi": None,
            "alerts": False, "events": None, "revenue": [], "financials": None, "notices": False}
    due = share and share[0] and (share[1] is None or week_of(share[1]) < last_full_week(now.date(), closed)) and state.get("tdcc_on") != now.date()
    plan["tdcc"] = {"latest": share[1]} if due else None
    plan["news"] = [mk for mk in ("TWSE", "TPEx") if news and (mk not in (state.get("news") or {}) or state["news"][mk][1] < now.date())]   # 第 53 輪：放在 if not days 之前
    seen, done, today = state.get("news_seen") or {}, state.get("news_days") or {}, now.date()      # 第 54 輪 F54-2：也放在 if not days 之前
    lo = min((x for v in seen.values() for x in v), default=None)
    plan["news_days"] = [(x, is_trading_day(x, closed)) for x in (today - timedelta(days=k) for k in range(14, 0, -1))
                         if news and lo is not None and x >= lo and (x < today - timedelta(days=1) or not plan["news"]) and not news_covered(x, seen, done)]
    plan["dt_fix"] = [(d, mk) for d in days for mk in ("TWSE", "TPEx") if dt and d in dt.get(mk, {}) and not dt[mk][d][0]
                      and (dt[mk][d][1] < today or (health.t2_day(d, closed) == today and today in dt[mk]))]     # 第 55 輪 F55-2：也放在 if not days 之前
    if not days:
        return plan
    med = medians(snap)
    for d in days:
        keys = missing_keys(d, DAY_KEYS, snap, med, days)       # 跨境 ETF 持股要等下一個交易日才抓
        if keys:
            plan["by_date"].append((d, keys))
    plan["tpex_months"] = sorted({month_key(d) for d in days if missing_keys(d, ("index.TPEX",), snap, med)})
    for key in ("futures", "futures_oi"):
        gap = [d for d in days if missing_keys(d, (key,), snap, med)]
        if gap:
            plan[key] = (gap[0], gap[-1])

    # 沒有日期的資料：以「最後一個應有資料的交易日」為基準
    anchor = days[-1]
    settled = datetime.combine(anchor, health.ALERTS_SETTLED)
    first = datetime.combine(anchor, health.COLLECT_FROM)
    need_after = settled if now.replace(tzinfo=None) >= settled else first
    plan["alerts"] = state["alerts_at"] is None or state["alerts_at"].replace(tzinfo=None) < need_after
    if plan["alerts"] and need_after == settled:
        plan["alert_day"] = anchor                  # 第 196 輪 B196-1：19:00 後，這天兩個市場都應該有注意股
    if state["events_to"] is None or state["events_to"] < anchor:
        oldest = plan["by_date"][0][0] if plan["by_date"] else anchor
        since = min(oldest, state["events_to"] or anchor)
        plan["events"] = (since - timedelta(days=LOOKBACK_DAYS), anchor)
        plan["notices"] = True
    if state["revenue_on"] != now.date() and revenue_counts is not None:
        for y, m in sorted({x for x in map(revenue_month_for, days) if x}):
            prev = (y - 1, 12) if m == 1 else (y, m - 1)
            if revenue_counts.get((y, m), 0) < revenue_counts.get(prev, 0) * REVENUE_DONE_RATIO or not revenue_counts.get((y, m)):
                plan["revenue"].append((y, m))
        ym = revenue_month_for(now.date())          # 第 87 輪 F87-1（R430、D606）：已達 98% 後，11～15 日還有「上個月有、這個月沒有」的公司就每天再收 1 次
        if revenue_counts.get("gap") and health.REVENUE_DUE_DAY < now.day <= health.REVENUE_DUE_DAY + 5 and ym not in plan["revenue"]:
            plan["revenue"].append(ym)
    fq = fin_quarter_for(now.date())
    if fq and fin_counts is not None and state.get("financials_on") != now.date() and not fin_done(fin_counts, *fq, now.date(), closed):
        plan["financials"] = fq
    if fq and not plan["financials"] and state.get("financials_on") != now.date() and state.get("balance_on") != now.date() and bal:
        plan["balance"] = (*fq, bal)                # 第 58 輪 F58-1
    last = state.get("financials_on")               # 第 148 輪 D1375：收齊後每月再收 1 次最近一季（後來才上市的公司、更正）；官方只有最新一季，換季後就拿不到
    if last and fin_counts is not None and not plan["financials"] and not plan.get("balance") and month_key(last) != month_key(now.date()) \
            and (not fq or fin_done(fin_counts, *fq, now.date(), closed)):
        plan["financials"] = health.fin_latest_quarter(now.date())[:2]
    return plan


def plan_for_date(d: date, now: datetime, closed_by_calendar: bool, fin_counts=None, closed=()) -> dict:
    """collect --date：該日全部重抓；行事曆上的休市日只處理沒有日期的資料。季報：d 在收集窗口內、該季還沒收齊才收（與 catch-up 相同的 98% 規則）。"""
    plan = {"days": [] if closed_by_calendar else [d], "by_date": [] if closed_by_calendar else [(d, DAY_KEYS)],
            "tpex_months": [] if closed_by_calendar else [month_key(d)],
            "futures": None if closed_by_calendar else (d, d), "futures_oi": None if closed_by_calendar else (d, d),
            "alerts": not closed_by_calendar, "events": None if closed_by_calendar else (d - timedelta(days=LOOKBACK_DAYS), d),
            "revenue": [], "financials": None}
    month = revenue_month_for(d)
    if month and not closed_by_calendar:
        plan["revenue"] = [month]
    if d == now.date() and not closed_by_calendar and now.time() >= health.ALERTS_SETTLED:
        plan["alert_day"] = d                       # QA196-2：不帶參數的 collect（今天）也檢查；補抓更早的日子不檢查
    fq = fin_quarter_for(d)
    if fq and not closed_by_calendar and fin_counts is not None and not fin_done(fin_counts, *fq, now.date(), closed):
        plan["financials"] = fq                        # 第 10 輪
    return plan


def plan_is_empty(plan: dict) -> bool:
    return not (plan["by_date"] or plan["tpex_months"] or plan["futures"] or plan["futures_oi"]
                or plan["alerts"] or plan["events"] or plan["revenue"] or plan.get("financials") or plan.get("tdcc") or plan.get("news")
                or plan.get("news_days") or plan.get("balance") or plan.get("dt_fix"))


def _guard(key, errors, fn, *args):
    """跑一個資料集；抓取失敗或欄位不符只記錄，不影響其他資料集。回傳 True = 成功。"""
    try:
        fn(*args)
        return True
    except (FetchError, RuntimeError, *PARSE_ERRORS) as e:     # RuntimeError：update_chains 解析不到產業鏈
        errors[key] = e
        print(f"  ⚠️  {key} 失敗：{e}")
        return False


def execute_plan(plan: dict, now: datetime, no_revenue=False) -> tuple:
    """依序抓取；回傳 (written, errors, undated)。written = {鍵: {日期字串: 筆數}}。"""
    written, errors, undated = {}, {}, {}
    wrote_prices = False
    for d, keys in plan["by_date"]:
        w, e = collect_for_date(d, keys)
        for k, v in w.items():
            written.setdefault(k, {})[str(d)] = v
        errors.update({(k, d): x for k, x in e.items()})
        wrote_prices = wrote_prices or any(k.startswith("prices.") and v for k, v in w.items())
    # 第 55 輪 F55-2：當沖重抓（覆蓋、標記最終版）；某市場第一次失敗後，該市場其餘日子這次不再重抓；不列入 undated_errors
    failed, got, cache = set(), [], {}
    for d, mk in plan.get("dt_fix") or ():
        if mk not in failed and not _guard(f"dt_fix.{mk}", errors, lambda: got.append(collect_daytrade(d, mk, cache, now.date(), True))):
            failed.add(mk)
    if sum(n > 0 for n in got):
        undated["dt_fix"] = {"on": str(now.date()), "n": sum(n > 0 for n in got)}      # n = 有寫入的次數（官方 0 列不算）
    if plan["futures"]:
        _guard("futures", errors, collect_futures, *plan["futures"])
    if plan["futures_oi"]:
        _guard("futures_oi", errors, collect_futures_institutional, *plan["futures_oi"])
    for y, m in plan["tpex_months"]:
        _guard("index.TPEX", errors, collect_tpex_index, y, m)
    day = plan.get("alert_day")                     # 第 196 輪 B196-1（R1158）：這次要抓當天行情卻沒有任何一列（可能是臨時休市）時不檢查
    if day and any(d == day and any(k.startswith("prices.") for k in keys) for d, keys in plan["by_date"]) \
            and not any(v.get(str(day)) for k, v in written.items() if k.startswith("prices.")):
        day = None
    if plan["alerts"] and _guard("alerts", errors, collect_alerts, *([day] if day else [])):
        undated["alerts"] = now.isoformat(timespec="seconds")
    got = {}
    if plan["events"] and _guard("events", errors, lambda: got.update(collect_events(*plan["events"]))):
        undated["events_to"] = str(plan["events"][1])
        undated["events"] = got                 # 第 24 輪 F24-7a：{"stocks": 筆數, "etfs": 筆數}
    # 第 40 輪 F40-1：預告表兩個市場各抓各的（isolated，不重試）；失敗只印 ⚠️，不列入 undated_errors（不算異常、不通知）
    for mk in ("TWSE", "TPEx") if plan.get("notices") else ():
        n = []
        if _guard(f"notices.{mk}", errors, lambda: n.append(collect_notices(mk, now.date()))) and n[0]:       # 第 163 輪 F163-3（R954）：0 筆不記抓取日，網站沿用上次快照（已過的除權息日匯出時會濾掉）
            undated.setdefault("notices", {})[mk] = {"on": str(now.date()), "n": n[0]}
    # 第 43 輪 F43-1：集保股權分散（isolated，不重試）；失敗只印 ⚠️，不列入 undated_errors，沒有 undated.tdcc → 下一次執行再試
    sd = []
    if plan.get("tdcc") and _guard("tdcc", errors, lambda: sd.append(collect_tdcc(plan["tdcc"]["latest"], now.date()))):
        undated["tdcc"] = sd[0]
    # 第 53 輪 F53-3：重大訊息兩個市場各抓各的（isolated，不重試）；失敗只印 ⚠️，不列入 undated_errors；官方沒有資料（None）不記錄，下次執行再抓
    for mk in plan.get("news") or ():
        mn = []
        if _guard(f"news.{mk}", errors, lambda: mn.append(collect_news(mk, now.date()))) and mn[0] is not None:
            undated.setdefault("news", {})[mk] = mn[0]
    # 第 54 輪 F54-2：依日期補抓（isolated，不重試）；第一次失敗就停，不列入 undated_errors；交易日某市場 0 筆不記錄（下次再查）
    todo, nd = plan.get("news_days") or [], {"on": str(now.date()), "days": {}, "new": 0}
    for i, (d, trading) in enumerate(todo):
        got = []
        if not _guard("news_days", errors, lambda: got.append(collect_news_day(d, now.date(), trading))):
            if i + 1 < len(todo):
                print(f"  ℹ️  依日期補抓：其餘 {len(todo) - i - 1} 天下次執行再查")
            break
        nd["new"] += got[0]["new"]
        if got[0]["ok"]:
            nd["days"][str(d)] = {"n": got[0]["n"], "new": got[0]["new"]}
        undated["news_days"] = nd
    if todo or plan.get("news"):        # 第 147 輪：補抓的法說會公告查舉辦日期；失敗只印 ⚠️，下次收重大訊息時只查剩下的
        _guard("news_dates", errors, lambda: fill_ir_dates(now.date()))
    if plan["revenue"] and not no_revenue:
        if all([_guard("revenue", errors, collect_monthly_revenue, y, m) for y, m in plan["revenue"]]):
            undated["revenue"] = str(now.date())
    if plan.get("financials") and _guard("financials", errors, collect_financials, *plan["financials"],
                                               now.date() if fin_quarter_for(now.date()) else None):   # 窗口外補收不記首次收錄日（和手動回補相同，不當成今天的新消息）
        undated["financials"] = str(now.date())     # 0 家（窗口剛開始）也算成功：同一天不再抓
    if plan.get("balance"):         # 第 58 輪 F58-1：單獨補抓資產負債表（失敗算異常；附掛在季報的仍只 ⚠️）
        y, q, n = plan["balance"]
        print(f"  📑 資產負債表 {y}Q{q}：有損益表、沒有資產負債表的公司 {n:,} 家，補抓上市、上櫃")
        if _guard("balance", errors, collect_balance, y, q, now.date()):
            undated["balance"] = str(now.date())
    if wrote_prices:        # 新股票要有產業別；產業鏈 30 天更新一次
        PROFILE.clear()                                                     # 第 69 輪 F69-2：公司基本資料寫入結果
        _guard("industry", errors, update_industry)
        undated.update({"profile": dict(PROFILE)} if PROFILE else {})
        _guard("newlisting", errors, collect_newlisting)                     # 第 91 輪 F87-7：最近上市公司（承銷價）；失敗只 ⚠️，不列入 undated_errors
        age = chains_age_days()
        if age is None or age >= CHAINS_REFRESH_DAYS:
            _guard("chains", errors, update_chains)
    return written, errors, undated


def _undated_counts(cur) -> tuple:
    return tuple(cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                 for t in ("stock_alerts", "price_events", "monthly_revenue", "quarterly_financials"))


def _revenue_counts(cur) -> dict:
    return {(y, m): n for y, m, n in cur.execute(
        "SELECT revenue_year, revenue_month, COUNT(*) FROM monthly_revenue GROUP BY revenue_year, revenue_month").fetchall()}


def status_changed(status_now: list, closed_now=None) -> bool:
    """網站上的 status 與現況不同（尚未公布轉異常、登記臨時休市、官方休市表更新），或上次匯出寫到一半就中斷時，沒有新資料也要匯出。"""
    try:
        old = json.loads((SITE_DATA_DIR / "latest.json").read_text(encoding="utf-8")).get("status", {})
        if health.export_partial(SITE_DATA_DIR / "latest.json"):
            return True
    except (OSError, ValueError):
        return True
    pick = lambda rows: {x["k"]: (x["s"], x["d"]) for x in rows}
    return pick(old.get("datasets", [])) != pick(status_now) or (closed_now is not None and old.get("closed") != closed_now)


def one_sided(after: dict, latest_price, errors: dict, now: datetime):
    """
    第 176 輪 U173-B2（R1054～R1056）：最新資料日只有一個市場有行情 → (日期, 有行情的市場, 沒有的市場)，這次先不匯出；否則 None。
    不擋：兩個市場都沒有（休市）、指定的日期不是資料庫最新一天（補較早的日子）、網站已經是這一天（手動 export 過），
    以及隔天 15:00 以後而且這次查詢沒有失敗（官方確實沒有那個市場的行情）。history 不匯出、export 指令不經過這裡。
    """
    # 第 209 輪 A209-4（R1212）：只收到一部分（低於近期中位數的門檻）也算沒有，否則沒收到的股票一樣會消失
    P = {mk: after[f"prices.{mk}"] for mk in ("TWSE", "TPEx")}
    med = medians(P)
    n = {mk: {d for d, r in rows.items() if r.n and r.n >= med[mk] * health.COUNT_RATIO} for mk, rows in P.items()}
    d = max((d for rows in P.values() for d, r in rows.items() if r.n), default=None)
    if d is None or (latest_price and d < latest_price) or d in n["TWSE"] & n["TPEx"]:
        return None
    has, no = ("TWSE", "TPEx") if d in n["TWSE"] else ("TPEx", "TWSE")
    failed = f"prices.{no}" in errors or (f"prices.{no}", d) in errors
    if not failed and now.replace(tzinfo=None) >= datetime.combine(d + timedelta(days=1), health.COLLECT_FROM):
        return None
    try:
        if json.loads((SITE_DATA_DIR / "latest.json").read_text(encoding="utf-8")).get("date") == str(d):
            return None
    except (OSError, ValueError):
        pass
    return d, has, no


def _print_summary(items, days):
    last = days[-1] if days else None
    if last:
        print(f"\n📊 收集結果（{last}）")
        for i in items:
            if i.date == last and i.status == health.OK:
                print(f"  ✅ {i.label} {i.n:,} 筆")
    lines = health.problem_lines(items)
    for ln in lines:
        print(f"  {ln}")


def _connect_or_fail(retry: bool):
    try:
        return db.connect()
    except pyodbc.Error as e:
        if not retry or db.why(e):                              # 第 188 輪 B188-2：驅動程式、密碼、磁碟的問題，等了也沒有用
            raise
        print(f"⏳ 連不上資料庫，{DB_RETRY_SECONDS} 秒後再試一次")
        time.sleep(DB_RETRY_SECONDS)
        return db.connect()


def _db_failed(e, notify, now) -> int:
    print(f"\n❌ 連不上資料庫（{DB_CONFIG['server']}）或資料表不存在：{str(e).splitlines()[0][:200]}\n"
          + (f"   {db.why(e)}\n" if db.why(e) else
             "   1. 確認 Docker Desktop 已啟動、資料庫容器已啟動（例如 docker start MySqlServer）\n"
             "   2. 更新程式後請執行一次 python3 -m twstock setup-db\n") +
          "   資料庫恢復後重跑 collect --catch-up 會自動補齊；網站資料沒有變動。")
    if notify:
        health.notify_once({"db": "連不上資料庫，" + (db.why(e) or "請確認 Docker 與容器已啟動")}, now.date())
    return 2


def run(days=DEFAULT_DAYS, date_=None, no_revenue=False, no_export=False, notify=False, now=None) -> int:
    """collect 的唯一入口：date_ 有值 = collect --date；否則 = catch-up。"""
    from ..export import export_all
    now = now or tw_now()
    try:
        _connect_or_fail(retry=date_ is None).close()
        lock = db.acquire_lock()
    except pyodbc.Error as e:
        return _db_failed(e, notify, now)
    if lock is None:
        print("⏭️  另一個收集程序正在執行，這次略過")
        return 0
    try:
        return _run_locked(days, date_, no_revenue, no_export, notify, now, export_all)
    except pyodbc.Error as e:
        return _db_failed(e, notify, now)
    finally:
        try:
            db.release_lock(lock)
        except pyodbc.Error:
            pass        # 連線已斷：程序結束時鎖會自動釋放


SPEC_KEYS = {s.key for s in health.SPECS}
AGAIN = "python3 -m twstock collect --catch-up"


def last_lines(result, items, days, n, undated, aux, gap, offline, export, data_date, nxt=None, late=False) -> list:
    """
    第 183 輪 U183-A2（R1089）：收集的最後兩行：這次收到了沒、要不要再跑；網站檔案更新了沒、能不能部署。
    n = 回溯的交易日數（collect --date 是 0）；undated = 沒有日期的資料失敗幾項；aux = 不算異常的附屬資料失敗；
    export = done 已匯出、same 沒有新資料、held 先不匯出、off --no-export、failed 失敗。
    """
    day = f"{days[-1]:%m/%d} " if days else ""
    bad, wait = ({(i.key, i.date) for i in items if i.status == s} for s in (health.ABNORMAL, health.PENDING))
    if bad and any(d != days[-1] for _, d in bad):
        day = f"近 {n} 個交易日" if n else ""
    if offline:
        a = f"❌ 連不上網路，請確認網路後再執行 {AGAIN}"
    elif len(bad) + undated:
        a = f"❌ {day}有 {len(bad) + undated} 項沒有收到（見上方 ❌），請稍後再執行 {AGAIN}"
    elif gap:
        a = "❌ 近幾天收到了，更早的還有缺口，請執行上方「資料缺口」那一行的指令"
    elif result == health.ABNORMAL:
        a = f"✅ {day}收集齊全，但匯出失敗" if export == "failed" else "❌ 有異常，請看上方訊息"
    elif wait:
        a = f"⏳ {day}還有 {len(wait)} 項尚未公布，多半晚上 10 點後才齊，請到時再執行 {AGAIN}"
    else:
        a = f"✅ {day}收集齊全{f'（近 {n} 個交易日）' if n else ''}"
    if nxt and any(k in health.LATEST_ONLY and d == days[-1] for k, d in bad | wait):     # 第 239 輪 R1312：nxt = 最新一天的下一個交易日
        a += "；期貨官方只給最新一天，這天的期貨多半已補不回來" if late else f"；期貨官方只給最新一天，最晚 {nxt:%m/%d} 中午前要收到，之後補不回來"
    lost = late and not undated and not offline and not wait and bad and all(k in health.LATEST_ONLY for k, _ in bad)
    if lost:     # 第 242 輪 R1320：只剩補不回來的期貨，不叫人再跑
        a = f"❌ {day}有 {len(bad)} 項沒有收到（見上方 ❌）；期貨官方只給最新一天，這天的期貨多半已補不回來，不用再為它執行，下次照常收集即可" + ("；更早的還有缺口，請執行上方「資料缺口」那一行的指令" if gap else "")
    if aux and not offline:
        a += f"；另有 {len(aux)} 項附屬資料失敗（見上方 ⚠️），下次執行會再試"
    d = f"{data_date:%m/%d}" if data_date else "最新資料日"
    more = "" if a.startswith("✅") or lost and not gap else "；之後補齊了要再部署一次"
    return [a, {"done": f"🌐 網站檔案已更新到 {d}，可以部署{more}", "same": "🌐 網站檔案沒有變動", "held": "🌐 網站檔案維持原本的資料（先不匯出，原因見上方）",
                "off": "🌐 這次沒有匯出，網站檔案沒有變動", "failed": "🌐 匯出沒有完成，先不要部署；排除後請執行 python3 -m twstock export"}[export]]


def old_gaps(snap, now, days, closed):
    """第 222 輪 C220-2（R1250）：回溯範圍以前、近 20 個交易日內還缺的資料一行；只提示，不算異常。沒有回傳 None。"""
    D = due_days(now, health.MEDIAN_DAYS, closed)
    bad = [i for i in evaluate(D, snap, now) if i.status == health.ABNORMAL and i.date in D[:-days]] if len(D) > days else []
    if not bad:
        return None
    names = {}
    for i in bad:
        names.setdefault(i.label, []).append(f"{i.date:%m/%d}")
    return f"  ⚠️ 更早還有缺口：{'；'.join(f'{k} ' + '、'.join(v) for k, v in list(names.items())[:3])}{f' 等 {len(names)} 項' if len(names) > 3 else ''}。{health.gap_fix(min(i.date for i in bad), now.date())}"


def _run_locked(days, date_, no_revenue, no_export, notify, now, export_all) -> int:
    t0, n0 = now, fetch.request_count()
    calendar_warning = update_calendar(now)
    conn = db.connect()
    try:
        cur = conn.cursor()
        closed = load_closed(cur)
        warn_uncovered(closed, now)
        state = load_state(cur)
        share = share_state(cur)            # 第 43 輪 F43-1：表不存在時不排集保股權分散（setup-db 之前收集照常）
        news = health.news_exists(cur)            # 第 53 輪 F53-3：表不存在時不排重大訊息
        # 中位數需要 20 個交易日
        base = due_days(now, max(days, health.MEDIAN_DAYS), closed)[0]
        end = max(date_ or now.date(), now.date())      # 第 183 輪 QA183-1：補舊日期時也要看到最新一天，否則單一市場時會照樣匯出、資料日也會寫成舊日期
        start = min(base, (date_ or base) - timedelta(days=45))
        dt = health.dt_state(cur, start)          # 第 55 輪 F55-2：表不存在時不排當沖重抓
        before = load_snapshot(cur, start, end)
        undated_before = _undated_counts(cur)
        adhoc_dates = {r[0] for r in cur.execute("SELECT holiday_date FROM market_holidays WHERE source = 'adhoc'").fetchall()}
        latest_price = cur.execute("SELECT MAX(trade_date) FROM daily_prices").fetchone()[0]
        if not date_ and not is_trading_day(now.date(), closed):
            print(f"ℹ️  今天 {now.date()} 休市")
        if date_:
            closed_for_run = closed - adhoc_dates       # 復原錯判：--date 可以重新查臨時休市日
            is_closed = not is_trading_day(date_, closed_for_run)
            if is_closed:
                print(f"ℹ️  {date_} 休市，不發行情請求")
            plan = plan_for_date(date_, now, is_closed, financial_counts(cur), closed)
        else:
            fq = fin_quarter_for(now.date())          # 第 58 輪 F58-1：窗口外不查資產負債表缺口
            plan = make_plan(now, days, before, state, closed, {**_revenue_counts(cur), "gap": health.revenue_gap(cur, now.date())}, financial_counts(cur), share=share, news=news,
                             dt=dt[1] if dt[0] else None, bal=health.balance_gap(cur, *fq) if fq else None)
    finally:
        conn.close()

    gap_hint = None
    if not date_ and plan["days"] and latest_price and latest_price < plan["days"][0]:
        between = trading_days(latest_price + timedelta(days=1), plan["days"][0] - timedelta(days=1), closed)
        if between:
            gap_hint = between[0]

    if plan_is_empty(plan):
        print(f"✅ 最近 {len(plan['days'])} 個交易日資料齊全，不需要請求" if plan["days"] else "✅ 休市日沒有要抓的資料，不需要請求")
        written, errors, undated = {}, {}, {}
    else:
        written, errors, undated = execute_plan(plan, now, no_revenue)

    conn = db.connect()
    try:
        cur = conn.cursor()
        after = load_snapshot(cur, start, end)
        # 臨時休市判定（不含 collect --date：明確指定日期時由使用者判斷）
        day_list = list(plan["days"])
        if not date_:
            for d in list(day_list):
                failed = any(k in errors or (k, d) in errors for k in ("prices.TWSE", "prices.TPEx", "futures"))
                n = [after[k].get(d, Row()).n for k in ("prices.TWSE", "prices.TPEx", "futures")]
                # 第 241 輪 R1316：期交所官方只給最新一天，更早的日子一定是 0；同一天有法人或融資融券就是有開盤
                traded = any(after[k].get(d, Row()).n for k in ("insti.TWSE", "insti.TPEx", "margin.TWSE", "margin.TPEx", "futures_oi", "index.TPEX"))      # 第 246 輪 R1339：行情 0 筆時不會去問法人、融資融券，所以也看這兩項
                if not traded and is_adhoc_closure(d, now.date(), *n, failed):
                    add_adhoc(cur, d, now)
                    day_list.remove(d)
                    print(f"  🌀 {d} 上市、上櫃行情和法人、融資融券都沒有資料，判定為臨時休市")
        elif date_ in adhoc_dates and after["prices.TWSE"].get(date_, Row()).n:
            remove_adhoc(cur, date_)
            print(f"  ↩️  {date_} 有資料，移除臨時休市判定")
        conn.commit()
        closed = load_closed(cur)       # 含剛才登記或移除的臨時休市
        changed = any(before[k] != after[k] for k in before) or _undated_counts(cur) != undated_before
        changed = changed or any((undated.get("tdcc") or {}).get(k) for k in ("s", "e"))    # 第 43 輪 D115 = A：寫入新的一週算有新資料
        changed = changed or any(v.get("new") for v in (undated.get("news") or {}).values())    # 第 53 輪：有新增的重大訊息才算有新資料
        changed = changed or bool((undated.get("news_days") or {}).get("new"))      # 第 54 輪：依日期補抓有新增才算有新資料
        changed = changed or bool((undated.get("dt_fix") or {}).get("n"))      # 第 55 輪：重抓當沖（覆蓋、最終版）也算有新資料
        changed = changed or bool(undated.get("balance"))      # 第 58 輪 D303：資產負債表補抓成功就匯出
        items = evaluate(day_list, after, now, errors)
        result = health.outcome(items)
        undated_errors = [k for k in errors if k in ("alerts", "events", "revenue", "financials", "industry", "chains")]
        undated_errors += [k for k in ("balance",) if k in errors]      # 第 58 輪 D302：單獨補抓失敗算異常
        if undated_errors:
            result = health.ABNORMAL
    finally:
        conn.close()

    _print_summary(items, day_list)
    if day_list and (gl := health.gone_line(day_list, after)):      # 第 238 輪 R1307
        print("  " + gl)
    for k in undated_errors:
        print(f"  ❌ {k}：{errors[k]}")
    if gap_hint:
        result = health.ABNORMAL
        print(f"  ❌ 資料缺口超過 {days} 個交易日。{health.gap_fix(gap_hint, now.date())}")
    elif not date_ and (old := old_gaps(after, now, days, closed)):
        print(old)

    # 先寫紀錄再匯出：這次有新資料時，匯出的「更新於」才是這次的時間；沒有新資料（new_data=0）不會推進
    finished = tw_now()
    detail = {"written": written, "undated": undated, "errors": {str(k): health.err_line(v) for k, v in errors.items()},     # 第 74 輪 Q69-1：同 export_error
              "items": [{"k": i.key, "d": str(i.date), "s": i.status, "n": i.n, "m": health.err_line(i.reason[1]) if i.reason[0] == "error" else i.reason[1]} for i in items if i.status != health.OK]}     # 第 76 輪 Q74-1
    if calendar_warning:
        detail["warnings"] = [health.err_line(calendar_warning)]     # 第 76 輪 Q74-1：同 errors
    detail.update({"gap": [str(gap_hint), str(plan["days"][0])]} if gap_hint else {})      # 第 62 輪 F62-3：check 列資料缺口過大
    held = None if no_export else one_sided(after, latest_price, errors, now)      # 第 176 輪 U173-B2
    detail.update({"export_held": [str(held[0]), held[2]]} if held else {})        # check 不當成匯出失敗
    conn = db.connect()
    try:
        cur = conn.cursor()
        run_id = health.write_run(cur, "date" if date_ else "catch-up", t0, finished, result, changed, fetch.request_count() - n0, detail)
        conn.commit()
    finally:
        conn.close()

    export_failed = False
    # 資料日、closed 的起點都要和匯出時相同（export 的資料日是兩市場的最新日），否則只有上櫃公布時每次都會誤判為變動（QA-03）
    data_date = max((d for k in ("prices.TWSE", "prices.TPEx") for d, r in after[k].items() if r.n), default=None)
    # 第 24 輪 F24-7e（QA-09）：上一次有新資料或有匯出的紀錄是匯出失敗 → 這次補匯出（--no-export 除外）
    need_export = not no_export and (date_ is not None or changed or state.get("export_failed") or
                                     (data_date is not None and status_changed(health.dataset_status(after, data_date, now, closed),
                                                                               health.site_closed(closed, data_date))))
    if held:
        d, has, no = f"{held[0]:%m/%d}", *({"TWSE": "上市", "TPEx": "上櫃"}[mk] for mk in held[1:])
        part = after[f"prices.{held[2]}"].get(held[0])
        lack = f"{no}行情只收到 {part.n:,} 檔" if part and part.n else f"只有{has}行情，還沒有{no}行情"      # 第 209 輪 A209-4
        print(f"⏸️  {d} {lack}：先不匯出，網站維持原本的資料（現在匯出，{no}股票會整批從網站消失）\n"
              f"   下一步：晚一點再執行 python3 -m twstock collect --catch-up，收到{no}行情後會自動匯出\n"
              f"   如果 {d} {no}確定沒有交易，或要先看目前的資料，請執行 python3 -m twstock export")
    elif need_export:
        export_seconds = None
        try:
            export_seconds = round(export_all(), 1)
        except (Exception, SystemExit) as e:
            export_failed = True
            result = health.ABNORMAL
            print(f"  ❌ 匯出失敗：{e}")
            detail["export_error"] = health.err_line(e)       # 第 69 輪 F69-1：check 的網站匯出行顯示「訊息：」
        conn = db.connect()
        try:
            health.finish_run(conn.cursor(), run_id, result, export_seconds, detail if export_failed else None)
            conn.commit()
        finally:
            conn.close()
    elif not no_export:
        print("ℹ️  沒有新資料，不匯出")

    if notify and result == health.ABNORMAL:
        problems = {f"{i.key}:{i.date}": f"{i.label} {i.date:%m/%d} {i.reason[1]}" for i in items if i.status == health.ABNORMAL}
        problems.update({k: f"{k} 失敗" for k in undated_errors})
        if export_failed:
            problems["export"] = "網站資料匯出失敗"
        if gap_hint:
            problems["gap"] = "資料缺口過大，需要 history 補抓"
        health.notify_once(problems, now.date())
    aux = [k for k in errors if k not in undated_errors and k not in SPEC_KEYS and not isinstance(k, tuple)]
    export = "failed" if export_failed else "held" if held else "done" if need_export else "off" if no_export else "same"
    nxt = next(iter(trading_days(day_list[-1] + timedelta(days=1), day_list[-1] + timedelta(days=30), closed)), None) if day_list else None
    print("\n" + "\n".join(last_lines(result, items, day_list, len(plan["days"]) if not date_ else 0, len(undated_errors), aux, gap_hint, fetch.offline() and not any(written.values()), export, data_date, nxt,
                                     bool(nxt) and (now.date(), now.hour) >= (nxt, 12))))   # 第 241 輪 R1317：過了期限
    return 1 if result == health.ABNORMAL else 0
