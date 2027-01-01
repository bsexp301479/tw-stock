"""
補抓歷史資料（指定日期範圍）。

資料庫已有的日期會自動跳過，所以中途被封鎖時，稍後用同樣的指令重跑即可接續；
加 force=True 則已存在的日期也重新抓取並覆寫。
"""
import time
from datetime import date, timedelta

from .. import db
from ..config import tw_now
from ..fetch import FetchError
from ..health import load_snapshot, load_state, medians, missing_keys, news_covered, news_exists
from ..tradingcal import HOLIDAYS, is_trading_day, load_closed, trading_days  # noqa: F401（沿用的對外名稱）
from .daily import (ALL_DATASETS, DATASET_KEYS, DAY_KEYS, HOLDINGS_KEYS, INDEX, PARSE_ERRORS, PRICES, TPEX_INDEX,  # noqa: F401
                    collect_for_date, collect_tpex_index)
from .balance import collect_balance
from .financials import collect_financials
from .news import collect_news_day
from .revenue import collect_monthly_revenue, revenue_month_for

FINANCIALS = "financials"       # history --only financials：季報（第 10 輪），不在預設資料集
SECONDS_PER_QUARTER = 4.5       # mopsov 節流 3 秒＋約 1.6 MB 回應
BALANCE = "balance"             # 第 52 輪 F52-3：history --only balance：資產負債表，不在預設資料集
NEWS = "news"                   # 第 54 輪 F54-3：history --only news：重大訊息依日期補抓，不在預設資料集

# 依網站節流間隔 + 回應時間的實測值（秒，每個細項）
SECONDS_PER_KEY = {"prices.TWSE": 4, "prices.TPEx": 4, "pe.TWSE": 4, "pe.TPEx": 3.2, "insti.TWSE": 4, "insti.TPEx": 3.2,
                   "index.TAIEX": 4, "amount": 4, "amount.TPEx": 3.2, "etf.TWSE": 4, "etf.TPEx": 1, "margin.TWSE": 4, "margin.TPEx": 0.5,
                   "sbl.TWSE": 4, "sbl.TPEx": 3.2, "qfii.TWSE": 4, "qfii.TPEx": 3.2,
                   "dt.TWSE": 4, "dt.TPEx": 3.2,                                       # 第 55 輪
                   **{k: 3.2 for k in HOLDINGS_KEYS}}
SHARED = {"etf.TWSE": "prices.TWSE", "etf.TPEx": "prices.TPEx"}   # 同一天也要抓行情時共用回應，不另計時
SECONDS_PER_MONTH = 3.2


def load_status(start: date, end: date) -> tuple:
    """(休市日, 現況快照, 中位數)。中位數要有近期資料，快照多載入 45 天之前的範圍也不影響判斷。"""
    conn = db.connect()
    try:
        cur = conn.cursor()
        closed = load_closed(cur)
        snap = load_snapshot(cur, start, end)
        return closed, snap, medians(snap)
    finally:
        conn.close()


def day_seconds(keys) -> float:
    return sum(SECONDS_PER_KEY[k] for k in keys if SHARED.get(k) not in keys)


def fin_quarters(start: date, end: date, today: date) -> list:
    """季底日落在 start～end、而且收集窗口已開始（季底 + 15 天 ≤ today）的季別 [(年, 季)]，舊到新。"""
    out = []
    for y in range(start.year, end.year + 1):
        for q in range(1, 5):
            qe = date(y, 12, 31) if q == 4 else date(y, q * 3 + 1, 1) - timedelta(days=1)
            if start <= qe <= end and qe + timedelta(days=15) <= today:
                out.append((y, q))
    return out


def load_fin_have() -> set:
    """資料庫已有的 (年, 季, 市場)。"""
    conn = db.connect()
    try:
        return {tuple(r) for r in conn.cursor().execute(
            "SELECT DISTINCT q.fin_year, q.fin_quarter, s.market_type FROM quarterly_financials q "
            "JOIN stocks s ON s.stock_id = q.stock_id").fetchall()}
    finally:
        conn.close()


def run_financials(start: date, end: date, force=False) -> tuple:
    """季報補抓：每季每市場 1 個請求；已有的 (季, 市場) 略過（force 才重抓）；first_seen 一律 NULL。回傳 (完成, 錯誤說明)。"""
    have = set() if force else load_fin_have()
    todo = [(y, q, m) for y, q in fin_quarters(start, end, tw_now().date()) for m in ("TWSE", "TPEx") if (y, q, m) not in have]
    print(f"\n📑 季報：待抓 {len(todo)} 次（季別 × 市場，每次另抓資產負債表）；⏱️  預估約 {len(todo) * 2 * SECONDS_PER_QUARTER / 60:.1f} 分鐘")   # 第 52 輪 D219
    for y, q, m in todo:
        try:
            collect_financials(y, q, None, (m,))
        except FetchError as e:
            return False, f"在 {y}Q{q} {m} 停止：疑似被限流封鎖或連線失敗（{e}）"
        except PARSE_ERRORS as e:
            return False, f"在 {y}Q{q} {m} 停止：官方欄位不符（{e}），需要修改程式"
    return True, ""


def load_balance_have():
    """第 52 輪：資料庫已有資產負債表的 (年, 季, 市場)；資料表不存在 → None。"""
    conn = db.connect()
    try:
        cur = conn.cursor()
        if cur.execute("SELECT OBJECT_ID('quarterly_balance')").fetchone()[0] is None:
            return None
        return {tuple(r) for r in cur.execute(
            "SELECT DISTINCT b.fin_year, b.fin_quarter, s.market_type FROM quarterly_balance b "
            "JOIN stocks s ON s.stock_id = b.stock_id").fetchall()}
    finally:
        conn.close()


def run_balance(start: date, end: date, force=False) -> tuple:
    """第 52 輪 F52-3：資產負債表補抓（同 run_financials）；資料表不存在 → 不發請求。回傳 (完成, 錯誤說明, 被限流時該季第一天)。"""
    have = load_balance_have()
    if have is None:
        print("❌ 尚未建立 quarterly_balance，請先執行 python3 -m twstock setup-db")
        return False, "", None
    have = set() if force else have
    todo = [(y, q, m) for y, q in fin_quarters(start, end, tw_now().date()) for m in ("TWSE", "TPEx") if (y, q, m) not in have]
    print(f"\n📑 資產負債表：待抓 {len(todo)} 次（季別 × 市場）；⏱️  預估約 {len(todo) * SECONDS_PER_QUARTER / 60:.1f} 分鐘")
    for y, q, m in todo:
        try:
            collect_balance(y, q, None, (m,))
        except FetchError as e:
            return False, f"在 {y}Q{q} {m} 停止：疑似被限流封鎖或連線失敗（{e}）", date(y, q * 3 - 2, 1)
        except PARSE_ERRORS as e:
            return False, f"在 {y}Q{q} {m} 停止：官方欄位不符（{e}），需要修改程式", None
    return True, "", None


def run_news_days(start: date, end: date, force=False) -> bool:
    """第 54 輪 F54-3：重大訊息依日期補抓（每個日曆日 1 個請求、上市上櫃一起；不查今天）。已收過的日子略過（force 才重查）；
    第一次失敗就停。不寫 collect_runs、不匯出；資料表不存在 → 不發請求。"""
    conn = db.connect()
    try:
        cur = conn.cursor()
        if not news_exists(cur):
            print("❌ 尚未建立 material_news，請先執行 python3 -m twstock setup-db")
            return False
        closed, state = load_closed(cur), load_state(cur)
    finally:
        conn.close()
    today = tw_now().date()
    if end >= today:
        print(f"  ℹ️  今天（{today}）的公告還沒結束，只查到 {today - timedelta(days=1)}")
        end = today - timedelta(days=1)
    span = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    todo = [d for d in span if force or not news_covered(d, state["news_seen"], state["news_days"])]
    print(f"\n📰 重大訊息（依日期）：{start} ～ {end} 共 {len(span)} 天，略過已收過 {len(span) - len(todo)} 天，待查 {len(todo)} 天；"
          f"⏱️  預估約 {len(todo) * 3.5 / 60:.1f} 分鐘")
    new = 0
    for d in todo:
        try:
            new += collect_news_day(d, today, is_trading_day(d, closed))["new"]
        except FetchError as e:
            print(f"❌ 在 {d} 停止：疑似被限流封鎖或連線失敗（{e}）\n   等 30 分鐘以上，再用 --start {d} 接續（已寫入的公告不會重複）")
            return False
        except PARSE_ERRORS as e:
            print(f"❌ 在 {d} 停止：官方回應格式不符（{e}），需要修改程式")
            return False
        except RuntimeError as e:
            print(f"❌ 在 {d} 停止：{e}")
            return False
    print(f"🎉 補抓完成！查了 {len(todo)} 天，新增 {new:,} 筆；網站資料請再執行 python3 -m twstock export")
    return True


def run_history(start: date, end: date, datasets=ALL_DATASETS, force=False,
                revenue=True, delay=0.0) -> bool:
    """回傳 True = 全部完成；False = 中途疑似被封鎖或欄位不符而停止。"""
    if FINANCIALS in datasets:      # 季報不依交易日；只有 --only financials 時才抓
        ok, why = run_financials(start, end, force)
        if not ok:
            print(f"❌ {why}\n   建議等 30 分鐘以上，再用同樣的指令重跑；已寫入的季別會自動跳過。")
            return False
        datasets = tuple(ds for ds in datasets if ds != FINANCIALS)
        if not datasets:
            print("🎉 補抓完成！")
            return True
    if BALANCE in datasets:         # 第 52 輪 F52-3：資產負債表（同季報；和 financials 一起下時排在季報之後）
        ok, why, at = run_balance(start, end, force)
        if why:
            print(f"❌ {why}" + ("\n   建議等 30 分鐘以上，再用同樣的指令重跑；已寫入的季別會自動跳過。" if at else ""))
        if at and force:
            print(f"   這次有 --force：重跑會從頭重抓，請改用 --start {at} 接續。")
        if not ok:
            return False
        datasets = tuple(ds for ds in datasets if ds != BALANCE)
        if not datasets:
            print("🎉 補抓完成！")
            return True
    if NEWS in datasets:            # 第 54 輪 F54-3：重大訊息依日期補抓（完成訊息由 run_news_days 印）
        if not run_news_days(start, end, force):
            return False
        datasets = tuple(ds for ds in datasets if ds != NEWS)
        if not datasets:
            return True
    closed, snap, med = load_status(start, end)
    days = trading_days(start, end, closed)
    wanted = {k for ds in datasets if ds != TPEX_INDEX for k in DATASET_KEYS[ds]}
    keys = tuple(k for k in DAY_KEYS if k in wanted)
    # 每一天只抓還缺的細項（分市場、看筆數與填充率）；順序一律照 DAY_KEYS（行情先於本益比，ETF 先於融資融券），與 --only 的順序無關
    # 落後公布的持股（delay）以「到今天為止」的交易日判斷，還沒公布的日期不算待抓（第 6 輪 QA-04）
    published = trading_days(start, max(end, tw_now().date()), closed)
    todo = [(d, keys if force else missing_keys(d, keys, snap, med, published)) for d in days]
    todo = [(d, ks) for d, ks in todo if ks]
    months = []
    if TPEX_INDEX in datasets:
        months = sorted({(d.year, d.month) for d in days if force or missing_keys(d, ("index.TPEX",), snap, med)})

    est = (sum(day_seconds(ks) + delay for _, ks in todo) + SECONDS_PER_MONTH * len(months)) / 60
    print(f"📅 補抓範圍：{start} ~ {end}，資料集：{'、'.join(datasets)}")
    # 第 24 輪 F24-7c：只選了以月為單位的櫃買指數時寫月數（以日為單位的照舊）
    print(f"📊 交易日 {len(days)} 天，待抓 {f'{len(todo)} 天' if keys else f'{len(months)} 個月'}；⏱️  預估約 {est:.1f} 分鐘")
    for k in keys:
        n = sum(k in ks for _, ks in todo)
        if n:
            print(f"   {k}：{n} 天")
    if months:
        print(f"   櫃買指數：{len(months)} 個月")

    success, no_data, blocked_at, schema_err, month_ok = 0, [], None, None, 0
    for i, (d, ks) in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}]", end="")
        written, errors = collect_for_date(d, ks)
        if any(isinstance(e, FetchError) for e in errors.values()):
            # 已退避重試仍失敗 → 幾乎確定被封鎖，繼續打只會延長封鎖時間
            blocked_at = d
            break
        if errors:
            # 欄位不符每天都會失敗：停下來，不要把 242 天的請求都浪費掉
            schema_err = (d, next(iter(errors.values())))
            break
        if any(written.values()):
            success += 1
        else:
            no_data.append(d)
        if delay:
            time.sleep(delay)

    if blocked_at is None and schema_err is None:
        for y, m in months:
            try:
                collect_tpex_index(y, m)
                month_ok += 1
            except FetchError as e:
                print(f"  ❌ {e}")
                blocked_at = date(y, m, 1)
                break
            except PARSE_ERRORS as e:          # QA-04：欄位不符不可出現 Traceback
                schema_err = (date(y, m, 1), e)
                break

    # 月營收：每個月份只抓一次（每市場 1 個請求）
    revenue_months = sorted({m for m in map(revenue_month_for, days) if m})
    if revenue and PRICES in datasets and revenue_months and blocked_at is None and schema_err is None:
        print(f"\n💰 月營收：{len(revenue_months)} 個月份")
        for y, m in revenue_months:
            try:
                collect_monthly_revenue(y, m, force=force)
            except FetchError as e:
                print(f"  ❌ {e}")
                blocked_at = end
                break
            except PARSE_ERRORS as e:          # QA243-3
                schema_err = (date(y, m, 1), e)
                break

    print(f"\n{'=' * 50}\n✅ 成功：{f'{success} 天' if keys else f'{month_ok} 個月'}")
    if no_data:
        print(f"ℹ️  無資料（未列入休市表的休市日或尚未公布）：{', '.join(map(str, no_data))}")
    if schema_err:
        print(f"❌ 在 {schema_err[0]} 停止：官方欄位不符（{schema_err[1]}），需要修改程式")
        return False
    if blocked_at:
        print(f"❌ 在 {blocked_at} 停止：疑似被限流封鎖或連線失敗\n"
              "   建議等 30 分鐘以上，再用同樣的指令重跑；已寫入的日期會自動跳過。")
        if force:                                       # 第 51 輪 D202：--force 時上一句不成立（重跑會從 --start 重抓）
            print(f"   這次有 --force：重跑會從頭重抓，請改用 --start {blocked_at} 接續。")
        return False
    print("🎉 補抓完成！")
    return True
