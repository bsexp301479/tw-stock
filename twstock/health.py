"""
資料完整性：check、collect --catch-up、history、export 的 status 共用同一張資料集表與同一套判斷。

一個資料集在某交易日「齊全」= 筆數 ≥ max(下限, 近 20 日中位數 × 80%)，且本益比類的三個欄位填充率都 ≥ 50%。
不齊全時：公布日 22:00 前算「尚未公布」，之後算「異常」。公布日通常是當天；跨境 ETF 持股落後 1 個交易日（delay）。
since 之前的日期不算缺（ETF 上市前、開始收集前）。
"""
import json
import re
import statistics
import subprocess
import sys
from collections import namedtuple
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .config import DB_CONFIG, LOG_DIR
from .tradingcal import load_closed, trading_days, weeks_behind

COLLECT_FROM = time(15, 0)      # 當天資料最早的收集時間；之前「今天」不列入
DEADLINE = time(22, 0)          # 之前算尚未公布，之後算異常
ALERTS_SETTLED = time(19, 0)    # 處置／注意股當日公告大致底定的時間
COUNT_RATIO, FILL_MIN, MEDIAN_DAYS = 0.8, 0.5, 20
HOLD_RATIO = 0.6                # 第 180 輪：主動 ETF 會一次減少兩成持股（00988A 2026/01 由 48 檔減到 38 檔），不是漏收
OK, PENDING, ABNORMAL = "ok", "pending", "abnormal"

Row = namedtuple("Row", "n pe pb dy gap", defaults=(0, 0, 0, 0, None))     # gap：投信確定沒有明細（A／B），算齊全
Spec = namedtuple("Spec", "key label min_rows fills since delay", defaults=(None, 0))
Fund = namedtuple("Fund", "fund delay since trust")
Item = namedtuple("Item", "key label date status n reason")
FILLS = (("pe", "本益比"), ("pb", "淨值比"), ("dy", "殖利率"))

# 主動型 ETF 持股（第 5 輪統一、第 7 輪群益、第 103 輪復華）：代號 → Fund(投信的基金代碼, 持股公布落後的交易日數, 上市日, 投信)
# 上市日 = etf_daily 最早一筆（2025-10-30 之前上市的填 None）；跨境 ETF 的持股日是前一個交易日
HOLDINGS = {"00981A": Fund("49YTW", 0, None, "統一"), "00403A": Fund("63YTW", 0, date(2026, 5, 12), "統一"),
            "00411A": Fund("64YTW", 1, date(2026, 8, 26), "統一"), "00988A": Fund("61YTW", 1, date(2025, 11, 5), "統一"),
            "00982A": Fund("399", 0, None, "群益"), "00992A": Fund("500", 0, date(2025, 12, 30), "群益"),
            "00415A": Fund("504", 0, date(2026, 10, 20), "群益"), "00997A": Fund("502", 1, date(2026, 4, 14), "群益"),
            "00991A": Fund("ETF23", 0, date(2025, 12, 18), "復華"), "00998A": Fund("ETF24", 1, date(2026, 4, 15), "復華"),
            "00409A": Fund("ETF26", 1, date(2026, 9, 2), "復華"), "00418A": Fund("ETF27", 0, date(2026, 11, 11), "復華")}
BREADTH_FROM = date(2026, 11, 3)        # 官方漲跌家數不補歷史，從這天開始收集
AMOUNT_TPEX_FROM = date(2026, 7, 31)    # 上櫃官方法人金額（第 9 輪）：和上市 insti_amount 同一個起點
REVENUE_DONE_RATIO = 0.98               # 月營收：該月家數 ≥ 前一月 × 98% 視為公布完成（catchup 共用）
REVENUE_DUE_DAY = 10                    # 月營收法定公布期限：每月 10 日
# 第 58 輪 F58-3：check 列出失敗的收集（鍵：(名稱, 「之後成功」依據的 detail.undated 鍵)；None = 沒有依據，不加結尾）
RUN_FAILS = {"alerts": ("處置／注意股", "alerts"), "events": ("除權息事件", "events_to"), "revenue": ("月營收", "revenue"),
             "financials": ("季報", "financials"), "balance": ("資產負債表", "balance"), "industry": ("產業別", None), "chains": ("產業鏈", None)}
# 季報（第 10 輪 B5）：收集窗口 = 季底後第 15 天起，到「金融業截止日 + 7 天」；Q4（年報）窗口在次年。月、日
FIN_WINDOW = {1: ((4, 15), (6, 6)), 2: ((7, 15), (9, 7)), 3: ((10, 15), (12, 6)), 4: ((1, 15), (4, 7))}
# 申報期限（mopsov 註 1）：(一般業, 金融業)。金融業 = 金控、銀行、證券、保險，取最晚的金控；Q2 的銀行、證券、保險也是 8/31
FIN_DUE = {1: ((5, 15), (5, 30)), 2: ((8, 14), (8, 31)), 3: ((11, 14), (11, 29)), 4: ((3, 31), (3, 31))}
FIN_DONE_RATIO = 0.98                   # 季報：總家數 ≥ 上一季 × 98%，且金融業家數 ≥ 上一季（或已過金融業截止日）視為齊

SPECS = (
    Spec("prices.TWSE", "上市行情", 800, False), Spec("prices.TPEx", "上櫃行情", 650, False),
    Spec("pe.TWSE", "上市本益比", 800, True), Spec("pe.TPEx", "上櫃本益比", 650, True),
    Spec("insti.TWSE", "上市法人", 800, False), Spec("insti.TPEx", "上櫃法人", 550, False),
    Spec("amount", "上市法人金額", 6, False), Spec("amount.TPEx", "上櫃法人金額", 6, False, AMOUNT_TPEX_FROM),
    Spec("index.TAIEX", "加權指數", 1, False), Spec("index.TPEX", "櫃買指數", 1, False),
    Spec("futures", "台指期", 1, False), Spec("futures_oi", "期貨法人", 9, False),
    Spec("etf.TWSE", "上市ETF", 150, False), Spec("etf.TPEx", "上櫃ETF", 80, False),
    Spec("margin.TWSE", "上市融資融券", 800, False), Spec("margin.TPEx", "上櫃融資融券", 550, False),
    Spec("sbl.TWSE", "上市借券", 800, False), Spec("sbl.TPEx", "上櫃借券", 550, False),     # 第 11 輪 B14：股票檔數
    Spec("qfii.TWSE", "上市外資持股", 800, False), Spec("qfii.TPEx", "上櫃外資持股", 650, False),   # 第 29 輪 F29-4：股票檔數
    Spec("dt.TWSE", "上市當沖", 800, False), Spec("dt.TPEx", "上櫃當沖", 550, False),     # 第 55 輪：股票檔數
    Spec("breadth.TWSE", "上市漲跌家數", 1, False, BREADTH_FROM), Spec("breadth.TPEx", "上櫃漲跌家數", 1, False, BREADTH_FROM),
) + tuple(Spec(f"holdings.{c}", f"{c}持股", 1, False, f.since, f.delay) for c, f in HOLDINGS.items())
SPEC = {s.key: s for s in SPECS}

_MARKET_SQL = {
    "prices": "SELECT x.trade_date, s.market_type, COUNT(*), 0, 0, 0 FROM daily_prices x",
    "pe": "SELECT x.trade_date, s.market_type, COUNT(*), COUNT(x.pe_ratio), COUNT(x.pb_ratio), COUNT(x.dividend_yield) "
          "FROM stock_fundamentals x",
    "insti": "SELECT x.trade_date, s.market_type, COUNT(*), 0, 0, 0 FROM institutional_trades x",
    "margin": "SELECT x.trade_date, s.market_type, COUNT(*), 0, 0, 0 FROM margin_trades x",
    "sbl": "SELECT x.trade_date, s.market_type, COUNT(*), 0, 0, 0 FROM sbl_trades x",
    "qfii": "SELECT x.trade_date, s.market_type, COUNT(*), 0, 0, 0 FROM foreign_holdings x",
    "dt": "SELECT x.trade_date, s.market_type, COUNT(*), 0, 0, 0 FROM day_trades x",       # 第 55 輪
}


def load_snapshot(cur, start: date, end: date) -> dict:
    """{鍵: {日期: Row}}，一個資料庫查詢一張表，不發外部請求。"""
    snap = {s.key: {} for s in SPECS}
    for name, sql in _MARKET_SQL.items():
        for d, market, n, pe, pb, dy in cur.execute(
                f"{sql} JOIN stocks s ON s.stock_id = x.stock_id WHERE x.trade_date BETWEEN ? AND ? "
                "GROUP BY x.trade_date, s.market_type", start, end).fetchall():
            snap[f"{name}.{market}"][d] = Row(n, pe, pb, dy)
    for d, code, n in cur.execute("SELECT trade_date, index_code, COUNT(*) FROM market_index "
                                  "WHERE trade_date BETWEEN ? AND ? GROUP BY trade_date, index_code", start, end).fetchall():
        snap[f"index.{code}"][d] = Row(n)
    for d, market, n in cur.execute("SELECT x.trade_date, e.market_type, COUNT(*) FROM etf_daily x JOIN etfs e ON e.etf_id = x.etf_id "
                                    "WHERE x.trade_date BETWEEN ? AND ? GROUP BY x.trade_date, e.market_type", start, end).fetchall():
        snap[f"etf.{market}"][d] = Row(n)
    # 持股筆數 = 股票檔數（期貨不算）
    for d, code, n in cur.execute("SELECT h.hold_date, e.etf_code, COUNT(*) FROM etf_holdings h JOIN etfs e ON e.etf_id = h.etf_id "
                                  "WHERE h.asset_type = 'ST' AND h.hold_date BETWEEN ? AND ? GROUP BY h.hold_date, e.etf_code",
                                  start, end).fetchall():
        if f"holdings.{code}" in snap:
            snap[f"holdings.{code}"][d] = Row(n)
    for d, code, reason in cur.execute("SELECT g.hold_date, e.etf_code, g.reason FROM etf_holding_gaps g JOIN etfs e ON e.etf_id = g.etf_id "
                                       "WHERE g.hold_date BETWEEN ? AND ?", start, end).fetchall():
        if f"holdings.{code}" in snap:
            snap[f"holdings.{code}"].setdefault(d, Row(gap=reason))
    for d, market, n in cur.execute("SELECT trade_date, market, COUNT(*) FROM market_breadth WHERE trade_date BETWEEN ? AND ? "
                                    "GROUP BY trade_date, market", start, end).fetchall():
        snap[f"breadth.{market}"][d] = Row(n)
    for key, sql in (("amount", "SELECT trade_date, COUNT(*) FROM insti_amount WHERE market = 'TWSE' AND trade_date BETWEEN ? AND ? GROUP BY trade_date"),
                     ("amount.TPEx", "SELECT trade_date, COUNT(*) FROM insti_amount WHERE market = 'TPEx' AND trade_date BETWEEN ? AND ? GROUP BY trade_date"),
                     # 只看日盤：夜盤的日期是歸屬日，不代表該日資料已齊
                     ("futures", "SELECT trade_date, COUNT(*) FROM futures_daily_prices WHERE commodity_id = 'TX' AND session = 'DAY' "
                                 "AND trade_date BETWEEN ? AND ? GROUP BY trade_date"),
                     ("futures_oi", "SELECT trade_date, COUNT(*) FROM futures_institutional WHERE trade_date BETWEEN ? AND ? GROUP BY trade_date")):
        for d, n in cur.execute(sql, start, end).fetchall():
            snap[key][d] = Row(n)
    return snap


def medians(snap: dict) -> dict:
    """每個資料集最近 MEDIAN_DAYS 個有資料日期的筆數中位數；完全沒有資料為 0。"""
    out = {}
    for key, rows in snap.items():
        recent = [rows[d].n for d in sorted(rows)[-MEDIAN_DAYS:] if rows[d].n]
        out[key] = statistics.median(recent) if recent else 0
    return out


def assess(spec: Spec, row: Row, median: float):
    """齊全回傳 None；否則回傳 (種類, 說明)。種類：none 無資料 / count 筆數偏低 / fill:欄位 填充率偏低。"""
    if row.gap:
        return None                     # 來源確定沒有：不算缺
    if not row.n:
        return ("none", "無資料")
    need = max(spec.min_rows, median * (HOLD_RATIO if spec.key.startswith("holdings.") else COUNT_RATIO))
    if row.n < need:
        return ("count", f"筆數 {row.n:,}（近 {MEDIAN_DAYS} 日中位數 {median:,.0f}，門檻 {need:,.0f}）")
    if spec.fills:
        for f, label in FILLS:
            rate = getattr(row, f) / row.n
            if rate < FILL_MIN:
                return (f"fill:{label}", f"{label}填充率 {rate:.1%}（下限 {FILL_MIN:.0%}）")
    return None


def is_due(spec: Spec, d: date, days=None) -> bool:
    """這天該不該有資料：since 之前不算；delay > 0 要等 days（交易日，舊到新）裡再過 delay 天才公布。days=None 不看 delay。"""
    if spec.since and d < spec.since:
        return False
    return not spec.delay or days is None or (d in days and days.index(d) + spec.delay < len(days))


LATEST_ONLY = ("futures", "futures_oi")      # 第 238 輪 R1307：官方 OpenAPI 只給最新一天


def gone(key: str, d: date, snap: dict) -> bool:
    """這天沒有收到、之後的日子已經收到 → 官方來源不再提供，補不到；不算缺、也不再查。"""
    rows = snap.get(key, {})
    return key in LATEST_ONLY and not rows.get(d, Row()).n and any(x > d and r.n for x, r in rows.items())


def gone_line(days, snap: dict):
    miss = {SPEC[k].label: "、".join(f"{d:%m/%d}" for d in days if gone(k, d, snap)) for k in LATEST_ONLY}
    by = {}
    for label, ds in miss.items():
        if ds:
            by.setdefault(ds, []).append(label)
    return "ℹ️  補不到的日子（期交所官方來源只給最新一天，不算異常，不用再執行）：" + "；".join(f"{'、'.join(v)} {ds}" for ds, v in by.items()) if by else None


def missing_keys(d: date, keys, snap: dict, med: dict, days=None) -> tuple:
    return tuple(k for k in keys if not gone(k, d, snap) and is_due(SPEC[k], d, days) and assess(SPEC[k], snap[k].get(d, Row()), med[k]))


def due_days(now: datetime, n: int, closed: set) -> list:
    """最近 n 個應該有資料的交易日（舊到新）；今天要過了 COLLECT_FROM 才算。"""
    today = now.date()
    last = today if now.time() >= COLLECT_FROM else today - timedelta(days=1)
    return trading_days(last - timedelta(days=n * 2 + 30), last, closed)[-n:]


def evaluate(days, snap: dict, now: datetime, errors=None) -> list:
    """每個資料集 × 每個交易日的狀態。errors = {(鍵, 日期) 或 鍵: 例外}：抓取失敗一律算異常，不論時間。"""
    errors, med, items = errors or {}, medians(snap), []
    for spec in SPECS:
        for i, d in enumerate(days):
            if not is_due(spec, d, days) or gone(spec.key, d, snap):
                continue
            row = snap[spec.key].get(d, Row())
            bad = assess(spec, row, med[spec.key])
            # (鍵, 日期)：這天抓取失敗；鍵：範圍查詢失敗（期貨、櫃買指數），只影響還缺資料的日期
            err = errors.get((spec.key, d)) or (errors.get(spec.key) if bad else None)
            if err is not None:
                items.append(Item(spec.key, spec.label, d, ABNORMAL, row.n, ("error", str(err))))
            elif bad is None:
                items.append(Item(spec.key, spec.label, d, OK, row.n, None))
            elif days[i + spec.delay] == now.date() and now.time() < DEADLINE:    # 公布日當天
                items.append(Item(spec.key, spec.label, d, PENDING, row.n, bad))
            else:
                items.append(Item(spec.key, spec.label, d, ABNORMAL, row.n, bad))
    return items


def outcome(items) -> str:
    states = {i.status for i in items}
    return ABNORMAL if ABNORMAL in states else PENDING if PENDING in states else OK


def _day_list(days) -> str:
    return "、".join(map(str, days[:8])) + (f" 等 {len(days)} 天" if len(days) > 8 else "")


def all_missing_days(items) -> list:
    """
    當天公布的資料集全部「異常且 0 筆」的交易日（整天沒有收集）；休市日本來就不在 items 裡。
    落後公布的持股（delay）是隔天才收，不列入判斷。
    """
    by_day = {}
    for i in items:
        if not SPEC[i.key].delay:
            by_day.setdefault(i.date, []).append(i)
    return sorted(d for d, its in by_day.items()
                  if sum(i.key not in LATEST_ONLY for i in its) == sum(is_due(s, d) for s in SPECS if not s.delay and s.key not in LATEST_ONLY) and all(i.status == ABNORMAL and not i.n for i in its))


def problem_lines(items, last_run=None) -> list:
    """把異常與尚未公布的項目彙總成一行一項（同資料集同原因合併）；整天所有資料集都缺的日子合併成一行。"""
    whole = all_missing_days(items)
    lines = []
    # 第 183 輪 U183-A5（R1090）：check 時最新一天整天都是「尚未公布」、那天下午 3 點以後還沒執行過收集 → 一行，不逐項列
    end = max((i.date for i in items), default=None)
    if last_run and end and last_run["at"] < datetime.combine(end, COLLECT_FROM) and all(i.status == PENDING for i in items if i.date == end):
        lines.append(f"⏳ {end} 還沒執行收集（最後一次 {last_run['at']:%m/%d %H:%M}），請執行 python3 -m twstock collect --catch-up")
        items = [i for i in items if i.status != PENDING]
    if whole:
        why = ""
        if last_run:
            at = last_run["at"]
            why = (f"：最後一次收集是 {at:%m/%d %H:%M}，之後沒有執行收集"
                   if at < datetime.combine(whole[-1], COLLECT_FROM) else f"：最後一次收集 {at:%m/%d %H:%M} 也沒有取得")
        lines.append(f"❌ {_day_list(whole)} 全部資料集都沒有{why}")
    groups = {}
    for i in items:
        if i.status != OK and i.date not in whole:
            groups.setdefault((i.status, i.key, i.reason[0]), []).append(i)
    for (status, _, kind), its in sorted(groups.items(), key=lambda g: (g[0][0] != ABNORMAL, list(SPEC).index(g[0][1]))):
        mark, label = ("❌", its[0].label) if status == ABNORMAL else ("⏳", its[0].label)
        days = [i.date for i in its]
        if status == PENDING:
            lines.append(f"{mark} {label}：{days[-1]} 尚未公布")
        elif kind == "none":
            lines.append(f"{mark} {label}：缺 " + _day_list(days))
        elif len(days) == 1:
            lines.append(f"{mark} {label}：{days[0]} {its[0].reason[1]}")
        else:
            lines.append(f"{mark} {label}：{days[0]} ～ {days[-1]} 共 {len(days)} 天，最新 {its[-1].reason[1]}")
    return lines


# ─── 執行紀錄 ─────────────────────────────────────────────
def load_state(cur) -> dict:
    """
    由最近 200 筆執行紀錄整理：處置注意股、事件、營收、季報（financials_on）最後成功的時間，最後一次有新資料的時間，
    與最後一次收集（last_run：時間、指令、有無新資料）。
    第 24 輪：events_at、events_n（事件最後成功那次的完成時間與 {"stocks", "etfs"} 筆數，舊紀錄沒有筆數為 None）、
    warnings（最後一次收集的警告）、export_failed（最近一筆「有新資料或有匯出」的紀錄是 abnormal 且沒有匯出耗時 = 匯出失敗）。
    第 40 輪：notices = {市場: (最近一次成功的抓取日, 筆數)}，兩個市場各自取最新一筆；從沒成功的市場沒有鍵。
    第 43 輪：tdcc_on = 最近一次抓到集保股權分散的抓取日（不論官方有沒有更新），同一天不再抓。
    第 53 輪：news = {市場: (抓取日, 出表日期, 最新發言日, 筆數)}，兩個市場各自取最新一筆；從沒成功的市場沒有鍵。
    第 54 輪：news_seen = {市場: {OpenAPI 收過的最新發言日}}；news_days = {依日期查過的發言日: (抓取日, 筆數)}，同一天查過兩次取最新那次。
    第 58 輪：balance_on = 最近一次單獨補抓資產負債表成功的日期；run_errors = [(完成時間, {RUN_FAILS 的鍵: 訊息})]（abnormal 的紀錄，新到舊）；
    ok_at = {RUN_FAILS 的鍵: 最近一次成功的完成時間}。
    第 62 輪：export_errors = 匯出失敗（abnormal、有新資料、沒有匯出耗時）的完成時間，新到舊；export_ok = 最近一次有匯出耗時的完成時間；gap_errors = [(完成時間, (缺口起, 補抓迄))]（abnormal 而且 detail 有 gap，新到舊）。
    第 69 輪：export_msgs = {完成時間: detail.export_error}；profile_ok = 最近一次公司基本資料寫入成功的完成時間；profile_errors = [(完成時間, 訊息)]（新到舊）。
    """
    state = {"alerts_at": None, "events_to": None, "revenue_on": None, "financials_on": None, "collected_at": None, "last_run": None,
             "events_at": None, "events_n": None, "warnings": [], "export_failed": None, "notices": {}, "tdcc_on": None}
    state["news"] = {}                                              # 第 53 輪 F53-3
    state["news_seen"], state["news_days"] = {}, {}                 # 第 54 輪 F54-2
    state["export_msgs"], state["profile_ok"], state["profile_errors"] = {}, None, []      # 第 69 輪 F69-1、F69-2
    state["export_errors"], state["export_ok"], state["gap_errors"] = [], None, []      # 第 62 輪 F62-2、F62-3
    state["balance_on"], state["run_errors"], state["ok_at"] = None, [], {}      # 第 58 輪
    for finished, new_data, detail, *extra in cur.execute(
            "SELECT TOP 200 finished_at, new_data, detail, command, outcome, export_seconds FROM collect_runs ORDER BY run_id DESC").fetchall():
        d = json.loads(detail)
        if state["last_run"] is None:
            state["last_run"] = {"at": finished, "command": extra[0] if extra else None, "new_data": bool(new_data)}
            state["warnings"] = d.get("warnings") or []
        if new_data and state["collected_at"] is None:
            state["collected_at"] = finished
        if state["export_failed"] is None and (new_data or (len(extra) > 2 and extra[2] is not None)):
            state["export_failed"] = len(extra) > 2 and extra[1] == ABNORMAL and extra[2] is None
        und = d.get("undated", {})
        if und.get("alerts") and state["alerts_at"] is None:
            state["alerts_at"] = datetime.fromisoformat(und["alerts"])
        if und.get("events_to") and (state["events_to"] is None or date.fromisoformat(und["events_to"]) > state["events_to"]):     # 第 285 輪 QA284-1：取最晚的日期，collect --date 補舊日期不會往回退
            state["events_to"] = date.fromisoformat(und["events_to"])
            state["events_at"], state["events_n"] = finished, und.get("events")
        if und.get("revenue") and state["revenue_on"] is None:
            state["revenue_on"] = date.fromisoformat(und["revenue"])
        if und.get("financials") and state["financials_on"] is None:
            state["financials_on"] = date.fromisoformat(und["financials"])
        for mk, v in (und.get("notices") or {}).items():
            state["notices"].setdefault(mk, (date.fromisoformat(v["on"]), v["n"]))
        if und.get("tdcc") and state["tdcc_on"] is None:
            state["tdcc_on"] = date.fromisoformat(und["tdcc"]["on"])
        for mk, v in (und.get("news") or {}).items():               # 第 53 輪：新到舊，先看到的就是最新一筆
            state["news"].setdefault(mk, (*(date.fromisoformat(v[k]) for k in ("on", "t", "d")), v["n"]))
            state["news_seen"].setdefault(mk, set()).add(date.fromisoformat(v["d"]))          # 第 54 輪
        nd = und.get("news_days") or {}
        for k, v in (nd.get("days") or {}).items():                                        # 第 54 輪：新到舊，先看到的就是最新一次
            state["news_days"].setdefault(date.fromisoformat(k), (date.fromisoformat(nd["on"]), v["n"]))
        if und.get("balance") and state["balance_on"] is None:                              # 第 58 輪 F58-1
            state["balance_on"] = date.fromisoformat(und["balance"])
        errs = {k: v for k, v in (d.get("errors") or {}).items() if k in RUN_FAILS}         # 第 58 輪 F58-3
        if errs and len(extra) > 1 and extra[1] == ABNORMAL:
            state["run_errors"].append((finished, errs))
        for k, (_, u) in RUN_FAILS.items():
            if u and und.get(u):
                state["ok_at"].setdefault(k, finished)
        if len(extra) > 2 and new_data and not d.get("export_held") and extra[1] == ABNORMAL and extra[2] is None:      # 第 62 輪 F62-2：網站匯出失敗
            state["export_errors"].append(finished)
        if len(extra) > 2 and extra[2] is not None and state["export_ok"] is None:
            state["export_ok"] = finished
        if len(extra) > 1 and extra[1] == ABNORMAL and d.get("gap"):                      # 第 62 輪 F62-3：資料缺口過大
            state["gap_errors"].append((finished, tuple(d["gap"])))
        if d.get("export_error"):                                                          # 第 69 輪 F69-1
            state["export_msgs"][finished] = d["export_error"]
        pf = und.get("profile") or {}                                                      # 第 69 輪 F69-2
        if pf.get("err"):
            state["profile_errors"].append((finished, pf["err"]))
        elif pf and state["profile_ok"] is None:
            state["profile_ok"] = finished
    return state


def write_run(cur, command, started, finished, result, new_data, requests, detail) -> int:
    """收集完成、匯出之前寫入（finished 也是這個時間），匯出才讀得到這次的「更新於」。回傳 run_id。"""
    return cur.execute("INSERT INTO collect_runs (command, started_at, finished_at, outcome, new_data, requests, detail) "
                       "OUTPUT INSERTED.run_id VALUES (?, ?, ?, ?, ?, ?, ?)", command, started.replace(tzinfo=None), finished.replace(tzinfo=None),
                       result, 1 if new_data else 0, requests, json.dumps(detail, ensure_ascii=False, default=str)).fetchone()[0]


def finish_run(cur, run_id, result, export_seconds, detail=None) -> None:
    """匯出後補上結果（匯出失敗時 result 會變成異常）。不動 finished_at：它是網站「更新於」的依據，之後重新匯出也不可改變。
    第 69 輪 F69-1：detail 有值（匯出失敗，含 export_error）時先改寫 detail，最後一個 UPDATE 仍是結果與耗時。"""
    if detail is not None:
        cur.execute("UPDATE collect_runs SET detail = ? WHERE run_id = ?", json.dumps(detail, ensure_ascii=False, default=str), run_id)
    cur.execute("UPDATE collect_runs SET outcome = ?, export_seconds = ? WHERE run_id = ?", result, export_seconds, run_id)


SECRET = re.compile(r"(?i)\b(pwd|password|uid|user id)\s*=\s*[^;'\"\s]*")


def err_line(e, width=120) -> str:
    """第 69 輪：例外訊息存進 collect_runs 前的處理。只留第一行、遮掉連線字串的帳密欄位與密碼原文，再截 width 字；空訊息用例外類別名稱。"""
    s = (str(e).strip().splitlines() or [""])[0].strip() or type(e).__name__
    pw = DB_CONFIG.get("password") or ""
    s = s.replace(pw, "***") if len(pw) >= 4 else s    # D448：先遮密碼原文，密碼含空白或引號時欄位規則才不會留下後半段
    return SECRET.sub(lambda m: m.group(1) + "=***", s)[:width]


# ─── 通知（只有 Mac；同一天同一問題只通知一次）──────────────
NOTIFY_FILE = LOG_DIR / "notify_state.json"


def notify_once(problems, today: date) -> bool:
    """problems: {問題鍵: 說明}。回傳是否真的發了通知。"""
    if not problems or sys.platform != "darwin":
        return False
    try:
        state = json.loads(NOTIFY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    seen = set(state.get("keys", [])) if state.get("date") == str(today) else set()
    new = {k: v for k, v in problems.items() if k not in seen}
    if not new:
        return False
    text = "；".join(list(new.values())[:3]).replace('"', "'").replace("\\", "")
    try:
        subprocess.run(["/usr/bin/osascript", "-e", f'display notification "{text}" with title "台股資料收集異常"'],
                       timeout=10, check=False)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"  ⚠️  通知失敗：{e}")
    NOTIFY_FILE.parent.mkdir(parents=True, exist_ok=True)
    NOTIFY_FILE.write_text(json.dumps({"date": str(today), "keys": sorted(seen | set(new))}), encoding="utf-8")
    return True


# ─── check 指令 ───────────────────────────────────────────
PLIST = Path("Library/LaunchAgents/com.twstock.collect.plist")      # 相對於使用者家目錄
RUN_LABEL = {"catch-up": "collect --catch-up", "date": "collect --date"}
CATCHUP_DAYS, CATCHUP_MAX = 10, 30      # 與 collectors.catchup 的 DEFAULT_DAYS、MAX_DAYS 相同（health 不匯入 collectors）


def schedule_status(platform=None, home=None) -> str:
    """只看排程檔是否存在（唯讀，不呼叫 launchctl／schtasks）。"""
    if (platform or sys.platform) != "darwin":
        return "無法判斷，請在工作排程器確認"
    path = Path(home or Path.home()) / PLIST
    return f"已安裝（{path}）" if path.exists() else "未安裝（安裝方式見 README，由使用者自行執行）"


def last_run_line(run) -> str:
    if not run:
        return "尚無執行紀錄"
    what = RUN_LABEL.get(run["command"], "收集")
    return f"{run['at']:%Y-%m-%d %H:%M}（{what}，{'有新資料' if run['new_data'] else '沒有新資料'}）"


def suggest(items, days, stale_alerts) -> str:
    """有異常時的建議指令：缺口在 --catch-up 預設範圍內 → collect --catch-up；30 天內 → 加 --days；更早 → history。"""
    bad = sorted({i.date for i in items if i.status == ABNORMAL})
    if not bad and not stale_alerts:
        return ""
    n = len(days) - days.index(bad[0]) if bad else 1
    if n <= CATCHUP_DAYS:
        return "👉 請執行 python3 -m twstock collect --catch-up"
    if n <= CATCHUP_MAX:
        return f"👉 請執行 python3 -m twstock collect --catch-up --days {n}"
    return f"👉 請執行 python3 -m twstock history --start {bad[0]}，再執行 python3 -m twstock collect --catch-up"


def revenue_status(today: date, counts: dict, revenue_on, closed) -> tuple:
    """
    月營收一行（第 9 輪 B15）：(狀態, 文字)。counts = {(年, 月): 家數}；revenue_on = 最後一次成功收集營收的日期。
    ✅ 該月家數 ≥ 前一月 × 98%；⏳ 未達且今天 ≤ 10 日（公布期間），或已過 10 日但 revenue_on 是今天或前一個交易日；
    ❌ 其餘（已過 10 日、收集停了）。月份 = 今天的上一個月（與 collectors.revenue.revenue_month_for 相同）。
    """
    y, m = (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)
    prev = counts.get((y - 1, 12) if m == 1 else (y, m - 1), 0)
    n = counts.get((y, m), 0)
    head = f"月營收 {y}/{m:02d}：已收 {n:,} 家" + (f"（前一月 {prev:,} 家的 {n / prev:.0%}）" if prev else "")
    if n and n >= prev * REVENUE_DONE_RATIO:
        return OK, f"{head}，✅ 已齊"
    if today.day <= REVENUE_DUE_DAY:
        return PENDING, f"{head}，⏳ 公布期間（每月 {REVENUE_DUE_DAY} 日前）"
    before = trading_days(today - timedelta(days=30), today - timedelta(days=1), closed)
    if revenue_on and (revenue_on >= today or (before and revenue_on >= before[-1])):
        return PENDING, f"{head}，⏳ 晚交公司陸續補進（最後收集 {revenue_on:%m/%d}）"
    return ABNORMAL, f"{head}，最後一次收集營收 {revenue_on or '尚無紀錄'}"


def balance_gap(cur, y: int, q: int):
    """第 58 輪 F58-1：(y, q) 有損益表、沒有資產負債表的公司數；quarterly_balance 不存在時 None（catch-up 不排）。"""
    row = cur.execute("SELECT OBJECT_ID('quarterly_balance')").fetchone()
    if not (row and row[0] is not None):
        return None
    return cur.execute("SELECT COUNT(*) FROM quarterly_financials f WHERE f.fin_year = ? AND f.fin_quarter = ? AND NOT EXISTS (SELECT 1 FROM "
                       "quarterly_balance b WHERE b.stock_id = f.stock_id AND b.fin_year = f.fin_year AND b.fin_quarter = f.fin_quarter)", y, q).fetchone()[0]


def balance_count(cur, y: int, q: int):
    """第 62 輪 F62-1：(y, q) 的 (資產負債表家數, balance_gap)；quarterly_balance 不存在時 None。"""
    g = balance_gap(cur, y, q)
    return None if g is None else (cur.execute("SELECT COUNT(*) FROM quarterly_balance WHERE fin_year = ? AND fin_quarter = ?", y, q).fetchone()[0], g)


def balance_note(balance, today: date) -> str:
    """第 62 輪 F62-1：季報一行的行尾（季別同 fin_latest_quarter）；balance = balance_count 的結果，None 不加字。"""
    if balance is None:
        return ""
    (nb, g), (y, q, inside) = balance, fin_latest_quarter(today)
    if not g:
        return f"；資產負債表 {nb:,} 家"
    end = date(y, 3 * q, 31 if q in (1, 4) else 30)
    how = "收集期間內，collect --catch-up 每天會自動補抓" if inside else f"可用 python3 -m twstock history --start {end} --end {end} --only balance --force 重抓"
    return f"；資產負債表 {nb:,} 家，有損益表、沒有資產負債表 {g:,} 家（{how}）"


def fin_quarter_for(d: date):
    """d 落在哪一季的收集窗口：(西元年, 季)；窗口外 None。Q4 窗口（1/15～4/07）的季別是前一年 Q4。"""
    for q, ((m1, d1), (m2, d2)) in FIN_WINDOW.items():
        if (m1, d1) <= (d.month, d.day) <= (m2, d2):
            return (d.year - 1, 4) if q == 4 else (d.year, q)
    return None


def fin_latest_quarter(d: date) -> tuple:
    """check 顯示的季別：窗口內 → 該季；窗口外 → 最近一個已結束窗口的季別。回傳 (年, 季, 是否在窗口內)。"""
    for back in range(0, 400):
        x = d - timedelta(days=back)
        q = fin_quarter_for(x)
        if q:
            return (*q, back == 0)
    raise ValueError(d)


def prev_quarter(y: int, q: int) -> tuple:
    return (y - 1, 4) if q == 1 else (y, q - 1)


def fin_due(y: int, q: int, closed) -> tuple:
    """(一般業截止日, 金融業截止日, 一般業截止後第一個交易日, 金融業截止後第一個交易日)。Q4 的截止日在次年。"""
    yy = y + 1 if q == 4 else y
    gen, fin = (date(yy, *md) for md in FIN_DUE[q])
    after = lambda d: trading_days(d + timedelta(days=1), d + timedelta(days=30), closed)[0]
    return gen, fin, after(gen), after(fin)


def fin_done(counts: dict, y: int, q: int, today: date, closed) -> bool:
    """
    季報收齊（提前結束收集與 check ✅ 共用）。counts = {(年, 季): (總家數, 金融業家數)}。
    1. 總家數 > 0 且 ≥ 上一季 × 98%（上一季沒有資料時不算齊：繼續收到窗口結束）；而且
    2. 金融業家數 ≥ 上一季，或今天已過金融業截止日後的第一個交易日。
    """
    n, nf = counts.get((y, q), (0, 0))
    pn, pf = counts.get(prev_quarter(y, q), (0, 0))
    return bool(n and pn and n >= pn * FIN_DONE_RATIO and (nf >= pf or today > fin_due(y, q, closed)[3]))


def financials_status(today: date, counts: dict, fin_on, closed) -> tuple:
    """
    季報一行（第 10 輪 B5）：(狀態, 文字)。✅ fin_done；ℹ️ 窗口外未齊（不計異常）；窗口內未齊：
    ⏳ 今天 ≤ 一般業截止後第一個交易日，或只差金融業且今天 ≤ 金融業截止後第一個交易日；
    ⏳ 晚交：fin_on（最後一次成功收集季報的日期）是今天或前一個交易日；❌ 其餘（收集停了）。
    """
    y, q, inside = fin_latest_quarter(today)
    n, nf = counts.get((y, q), (0, 0))
    pn, pf = counts.get(prev_quarter(y, q), (0, 0))
    gen, fin, gen_td, fin_td = fin_due(y, q, closed)
    name = "年報" if q == 4 else f"第 {q} 季財報"
    head = (f"{name} {y}Q{q}：已收 {n:,} 家" + (f"（前一季 {pn:,} 家的 {n / pn:.0%}）" if pn else "")
            + (f"，金融業 {nf}／{pf} 家" if pf else ""))
    if fin_done(counts, y, q, today, closed):
        return OK, f"{head}，✅ 已齊"
    if not inside:
        end = date(y + 1 if q == 4 else y, *FIN_WINDOW[q][1])
        return "info", f"{head}，ℹ️ 收集期間已結束（{end:%m/%d}），不再收集"
    if today <= gen_td or (pn and n >= pn * FIN_DONE_RATIO and today <= fin_td):
        due = f"{gen:%m/%d} 截止" if gen == fin else f"一般業 {gen:%m/%d}、金融業 {fin:%m/%d} 截止"
        return PENDING, f"{head}，⏳ 公布期間（{due}）"
    before = trading_days(today - timedelta(days=30), today - timedelta(days=1), closed)
    if fin_on and (fin_on >= today or (before and fin_on >= before[-1])):
        return PENDING, f"{head}，⏳ 晚交公司陸續補進（最後收集 {fin_on:%m/%d}）"
    return ABNORMAL, f"{head}，最後一次收集季報 {fin_on or '尚無紀錄'}"


def check_report(days, snap, now, state, closed, adhoc=(), schedule=None, revenue=None, financials=None, *, share=None, news=None, dt=None, balance=None, profile=None, tidx=None) -> tuple:
    """回傳 (輸出文字, 回傳碼)。純函式：不連資料庫、不發請求；schedule 由呼叫端傳入（schedule_status()）；revenue = 各月營收家數（None 不印營收一行）；
    financials = 各季季報家數 {(年, 季): (總家數, 金融業家數)}（None 不印季報一行）；share = share_state 的結果（None 不印集保股權分散一行）。"""
    items, med = evaluate(days, snap, now), medians(snap)
    out = [f"📋 資料完整性檢查：近 {len(days)} 個交易日 {days[0]} ～ {days[-1]}（現在 {now:%Y-%m-%d %H:%M}，台灣時間）",
           f"🕘 最後一次收集：{last_run_line(state.get('last_run'))}"]
    if schedule:
        out.append(f"🗓️  排程：{schedule}")
    if now.weekday() >= 5 or now.date() in closed:
        out.append(f"ℹ️  今天 {now.date()} 休市")
    if adhoc:
        out.append("ℹ️  臨時休市（自動判定，判定錯誤可用 collect --date 復原）：" + "、".join(map(str, adhoc)))
    out.append(f"\n{'資料集':<8}{'涵蓋':>7}{'最新日':>12}{'筆數':>7}{'中位數':>7}  本益比/淨值比/殖利率  狀態")
    mark = {OK: "✅ 正常", PENDING: "⏳ 尚未公布", ABNORMAL: "❌ 異常"}
    gaps = []
    for spec in SPECS:
        mine = [i for i in items if i.key == spec.key]
        have = [i for i in mine if i.n]
        last = have[-1] if have else None
        fill = ""
        if spec.fills and last:
            r = snap[spec.key][last.date]
            fill = f"{r.pe / r.n:.0%} / {r.pb / r.n:.0%} / {r.dy / r.n:.0%}"
        worst = outcome(mine)
        gaps += [(spec.label, i.date, snap[spec.key][i.date].gap) for i in mine if snap[spec.key].get(i.date, Row()).gap]
        out.append(f"{spec.label:<8}{len(have) + sum(g[0] == spec.label for g in gaps):>4}/{len(mine):<3}{str(last.date) if last else '--':>12}"
                   f"{last.n if last else 0:>7,}{med[spec.key]:>7,.0f}  {fill:<20}  {mark[worst]}")
    if gaps:
        out.append("ℹ️  投信沒有持股明細（不算缺）：" + "、".join(f"{label} {d}（{'無持股清單' if r == 'A' else '只有彙總'}）"
                                                    for label, d, r in gaps))
    if gl := gone_line(days, snap):
        out.append(gl)
    alerts = state.get("alerts_at")
    out.append(f"\n處置／注意股最後成功：{alerts:%Y-%m-%d %H:%M}" if alerts else "\n處置／注意股最後成功：尚無執行紀錄")
    # 第 24 輪 F24-7b：除權息事件最後成功與筆數、最後一次收集的警告（只顯示，不算異常）
    ev_to, ev_at, ev_n = state.get("events_to"), state.get("events_at"), state.get("events_n")
    out.append(f"除權息事件最後成功：至 {ev_to}" + (f"（{ev_at:%Y-%m-%d %H:%M}）" if ev_at else "") +
               (f"，股票 {ev_n.get('stocks', 0):,} 筆、ETF {ev_n.get('etfs', 0):,} 筆（含往回 7 天重查）" if ev_n else "")
               if ev_to else "除權息事件最後成功：尚無執行紀錄")
    if ev_to and len(days) > 1 and ev_to < days[-2]:                         # 第 284 輪 A284-2（R1417）：只提醒，不算異常（F24-7b）
        out[-1] += "；⚠️  已落後，這段期間除權息的股票漲跌與報酬會少算，請再執行 python3 -m twstock collect --catch-up"
    out += [f"⚠️  最後一次收集的警告：{w}" for w in state.get("warnings") or []]
    out.append(notices_line(state.get("notices"), days[-1], closed))         # 第 40 輪 F40-1：放在警告之後，事件與警告兩行相鄰不變
    if share is not None:
        out.append(share_line(share, now.date(), closed))                      # 第 43 輪 F43-1：只顯示，不算異常
    if news is not None:
        out.append(news_line(news, state.get("news"), now.date(), closed, days=state.get("news_days")))     # 第 53 輪 F53-3：只顯示，不算異常
    if dt is not None:
        out.append(dt_line(dt, days, now.date(), closed))                       # 第 55 輪 F55-3：只顯示，不算異常
    if profile is not None:
        out.append(profile_line(profile, days[-1], closed))                     # 第 62 輪 F62-4：只顯示，不算異常
        out[-1] += f"；最後寫入成功 {state['profile_ok']:%m/%d %H:%M}" if state.get("profile_ok") else ""     # 第 69 輪 F69-2
    if state.get("newlisting") is not None:
        out.append(newlisting_line(state["newlisting"], days[-1], closed))     # 第 91 輪 F87-7：只顯示，不算異常（run_check 放進 state）
    tl = tidx_line(tidx, days, snap["index.TAIEX"]) if tidx is not None else None
    if tl:
        out.append(tl)                                                          # 第 81 輪：只顯示，不算異常
    rev = revenue_status(now.date(), revenue, state.get("revenue_on"), closed) if revenue is not None else None
    if rev:
        out.append(rev[1] if rev[0] != ABNORMAL else f"{rev[1]}，❌ 異常")
    gap = revenue.get("gap") if rev and rev[0] == OK else None     # 第 87 輪 F87-1（D605）：98% 看不出少數公司缺月；已齊時才提示，不改狀態與回傳碼
    if gap:
        out.append(f"另有 {len(gap)} 家停在較舊月份（上個月有、這個月沒有）：{'、'.join(gap[:10])}{'…' if len(gap) > 10 else ''}")
    fin = financials_status(now.date(), financials, state.get("financials_on"), closed) if financials is not None else None
    if fin:
        out.append(fin[1] + balance_note(balance, now.date()) + ("，❌ 異常" if fin[0] == ABNORMAL else ""))     # 第 62 輪 F62-1
    fails = run_fail_lines(state, days[-1]) if "run_errors" in state else []      # 第 58 輪 F58-3：只顯示，不算異常
    out += fails
    lines = problem_lines(items, state.get("last_run"))
    # 處置／注意股端點只有近幾日，錯過無法回補：落後 2 個交易日以上算異常；沒有紀錄不算（還沒跑過）
    stale = alerts and len(trading_days(alerts.date() + timedelta(days=1), days[-1], closed)) >= 2
    if stale:
        lines.insert(0, f"❌ 處置／注意股：最後成功 {alerts.date()}，端點只有近幾日，請盡快執行 collect --catch-up")
    if rev and rev[0] == ABNORMAL:
        lines.append(f"❌ {rev[1]}：已過 {REVENUE_DUE_DAY} 日仍未收齊，收集可能停了")
    if fin and fin[0] == ABNORMAL:
        lines.append(f"❌ {fin[1]}：已過申報截止日仍未收齊，收集可能停了")
    abnormal = sum(ln.startswith("❌") for ln in lines)
    out += ["", *lines] if lines else []
    note = (f"（另有最近收集 {len(fails)} 項失敗，見上方 ⚠️）" if abnormal else f"（最近收集有 {len(fails)} 項失敗，見上方 ⚠️）") if fails else ""
    out.append((f"\n結果：異常 {abnormal} 項" if abnormal else "\n結果：無異常") + note)
    if abnormal:
        out.append(suggest(items, days, bool(stale) or bool(rev and rev[0] == ABNORMAL) or bool(fin and fin[0] == ABNORMAL)))
    return "\n".join(out), (1 if abnormal else 0)


def gap_fix(start: date, today: date) -> str:
    """第 183 輪 U183-A1（R1088）：資料缺口怎麼補。history 不含三大法人金額、借券、外資持股、當沖、主動 ETF 持股，30 個交易日內用 collect --catch-up --days N 才補得齊。"""
    n = len(trading_days(start, today))
    if n <= 30:
        n = min(n + 5, 30)          # 多 5 天：隔幾天才執行也補得到
        return f"請補抓：python3 -m twstock collect --catch-up --days {n}"
    return (f"請補抓：先執行 python3 -m twstock history --start {start}，再執行 python3 -m twstock collect --catch-up --days 30，最後執行 python3 -m twstock export"
            f"（30 個交易日以前的其他資料要在匯出前另外補：python3 -m twstock history --start {start} --only amount tpex_index sbl qfii dt holdings；台指期與期貨法人只給最新一天，補不到）")


def run_fail_lines(state, last_day: date) -> list:
    """第 58 輪 F58-3：last_day 00:00 起 abnormal 收集中失敗的資料集，每個一行（RUN_FAILS 的順序）。"""
    recent = sorted((r for r in state["run_errors"] if r[0] >= datetime.combine(last_day, time(0, 0))), key=lambda r: r[0])
    out, ok_at = [], state.get("ok_at") or {}
    for k, (name, u) in RUN_FAILS.items():
        ts = [t for t, e in recent if k in e]
        if not ts:
            continue
        msg = (str(next(e[k] for t, e in reversed(recent) if k in e)).splitlines() or [""])[0][:120]
        when = "、".join(f"{t:%m/%d %H:%M}" for t in ts[:3]) + (f" 等 {len(ts)} 次" if len(ts) > 3 else "")
        ok = ok_at.get(k)
        tail = "" if not u else f"；之後已成功（{ok:%m/%d %H:%M}）" if ok and ok > ts[-1] else "；之後還沒有成功紀錄"
        out.append(f"⚠️  最近收集失敗：{name}，{when}，訊息：{msg}{tail}")
    since = datetime.combine(last_day, time.min)                                    # 第 62 輪 F62-2、F62-3：網站匯出、資料缺口過大
    at = lambda ts: "、".join(f"{t:%m/%d %H:%M}" for t in ts[:3]) + (f" 等 {len(ts)} 次" if len(ts) > 3 else "")
    pe, pok = [r for r in state.get("profile_errors") or [] if r[0] >= since][::-1], state.get("profile_ok")     # 第 69 輪 F69-2
    if pe:
        out.append(f"⚠️  最近收集失敗：公司基本資料寫入，{at([t for t, _ in pe])}，訊息：{pe[-1][1]}；" +
                   (f"之後已成功（{pok:%m/%d %H:%M}）" if pok and pok > pe[-1][0] else "之後還沒有成功紀錄"))
    ex, eok = [t for t in state.get("export_errors") or [] if t >= since][::-1], state.get("export_ok")
    em = (state.get("export_msgs") or {}).get(ex[-1]) if ex else None                 # 第 69 輪 F69-1：最近一次失敗的訊息
    if ex:
        out.append(f"⚠️  最近收集失敗：網站匯出，{at(ex)}" + (f"，訊息：{em}" if em else "") + "；" + (f"之後已成功（{eok:%m/%d %H:%M}）" if eok and eok > ex[-1] else "之後還沒有成功紀錄（下次 collect --catch-up 會自動補匯出）"))
    gp = [r for r in state.get("gap_errors") or [] if r[0] >= since][::-1]
    if gp:
        a, b = gp[-1][1]
        out.append(f"⚠️  最近收集失敗：資料缺口過大，{at([t for t, _ in gp])}，缺口從 {a} 起；{gap_fix(date.fromisoformat(a), last_day)}")
    return out


def notices_line(notices, last_day: date, closed) -> str:
    """第 40 輪 F40-1：check 的預告表一行（只顯示，不算異常）。距 last_day 已 ≥ 3 個交易日沒有成功的市場加 ⚠️。"""
    if not notices:
        return "除權除息預告最後成功：尚無執行紀錄"
    def one(mk, label):
        if mk not in notices:
            return f"{label} 尚無紀錄"
        on, n = notices[mk]
        lag = len(trading_days(on + timedelta(days=1), last_day, closed))
        return f"{label} {on}（{n:,} 筆" + (f"，⚠️ 已 {lag} 個交易日沒有更新）" if lag >= 3 else "）")
    return f"除權除息預告最後成功：{one('TWSE', '上市')}、{one('TPEx', '上櫃')}"


def share_line(share, today: date, closed) -> str:
    """第 43 輪 F43-1：check 的集保股權分散一行（只顯示，不算異常）。漏收 2 週以上（有交易日的週才算）加 ⚠️。"""
    ok, latest, ns, ne = share
    if not ok:
        return "集保股權分散：尚未建立資料表，請執行一次 python3 -m twstock setup-db"
    if latest is None:
        return "集保股權分散最新一週：尚無資料"
    lag = weeks_behind(latest, today, closed)
    return f"集保股權分散最新一週：{latest}（股票 {ns:,} 檔、ETF {ne:,} 檔）" + (f"，⚠️ 已落後 {lag} 週，漏收的週無法回補" if lag >= 2 else "")


def profile_state(cur) -> tuple:
    """第 62 輪 F62-4：(表是否存在, [(市場, 出表日期, 家數)])；check 用。"""
    row = cur.execute("SELECT OBJECT_ID('company_profile')").fetchone()
    if not (row and row[0] is not None):
        return False, []
    return True, cur.execute("SELECT market, out_date, COUNT(*) FROM company_profile GROUP BY market, out_date").fetchall()


def profile_line(profile, last_day: date, closed) -> str:
    """第 62 輪 F62-4：check 的公司基本資料一行（只顯示，不算異常）。各市場只數最新出表日期的列；出表後到 last_day 已 ≥ 3 個交易日加 ⚠️。"""
    ok, rows = profile
    if not ok:
        return "公司基本資料：尚未建立資料表，請執行一次 python3 -m twstock setup-db"
    if not rows:
        return "公司基本資料：尚無資料"
    top = {mk: max((d, n) for m, d, n in rows if m == mk) for mk in {r[0] for r in rows}}
    def one(mk, label):
        if mk not in top:
            return f"{label} 尚無資料"
        d, n = top[mk]
        lag = len(trading_days(d + timedelta(days=1), last_day, closed))
        return f"{label} {n:,} 家（出表 {d:%m/%d}" + (f"，⚠️ 已 {lag} 個交易日沒有更新）" if lag >= 3 else "）")
    k = sum(r[2] for r in rows) - sum(n for _, n in top.values())
    return f"公司基本資料：{one('TWSE', '上市')}、{one('TPEx', '上櫃')}" + (f"；另 {k:,} 家不在最新官方表（保留最後一份）" if k else "")


def newlisting_rows(cur):
    """第 91 輪 F87-7：new_listing 全部列 [(代號, 上市日, 承銷價, 備註, 最近看到)]；資料表不存在 → None。check 與匯出共用。"""
    row = cur.execute("SELECT OBJECT_ID('new_listing')").fetchone()
    if not (row and row[0] is not None):
        return None
    return cur.execute("SELECT s.stock_code, n.listed, n.ipo_price, n.note, n.seen_date FROM new_listing n JOIN stocks s ON s.stock_id = n.stock_id").fetchall()


def newlisting_state(cur, since) -> tuple:
    """第 91 輪 F87-7：(newlisting_rows, [(代號, 上市日, 本站第一筆日線)])；後者是 since 之後上市的上市公司（表不存在時不查）。check 用。"""
    rows = newlisting_rows(cur)
    if rows is None:
        return None, []
    return rows, cur.execute("SELECT p.code, p.listed, (SELECT MIN(d.trade_date) FROM daily_prices d JOIN stocks s ON s.stock_id = d.stock_id "
                             "WHERE s.stock_code = p.code) FROM company_profile p WHERE p.market = 'TWSE' AND p.listed >= ?", since).fetchall()


def newlisting_line(nl, last_day: date, closed) -> str:
    """第 91 輪 F87-7：check 的最近上市公司一行（只顯示，不算異常）。未滿 1 年同 export.ipo_export；
    近 1 年上市（本站第一筆日線不早於上市日）卻沒有同日的 new_listing → ⚠️ 列代號；最近看到後已 ≥ 5 個交易日 → ⚠️。"""
    rows, tw = nl
    if rows is None:
        return "最近上市公司（承銷價）：尚未建立資料表，請執行 python3 -m twstock setup-db"
    if not rows:
        return "最近上市公司（承銷價）：尚無資料"
    young = lambda d: d <= last_day and last_day.year - d.year - ((last_day.month, last_day.day) < (d.month, d.day)) < 1
    near, have, seen = [r for r in rows if young(r[1])], {(r[0], r[1]) for r in rows}, max(r[4] for r in rows)
    miss = sorted(c for c, l, d0 in tw if young(l) and d0 is not None and d0 >= l and (c, l) not in have)
    lag = len(trading_days(seen + timedelta(days=1), last_day, closed))
    return (f"最近上市公司（承銷價）：{len(rows):,} 列，最近一筆上市 {max(r[1] for r in rows):%m/%d}（最近看到 {seen:%m/%d}）；"
            f"近 1 年上市 {len(near)} 檔，有承銷價 {sum(r[2] is not None for r in near)} 檔" + (f"；⚠️ 沒有對到：{'、'.join(miss[:5])}" if miss else "") +
            (f"；⚠️ 已 {lag} 個交易日沒有更新" if lag >= 5 else ""))


def share_exists(cur) -> bool:
    """第 43 輪：share_distribution 是否已建立（setup-db 之前收集、匯出、check 都不查這張表）。"""
    row = cur.execute("SELECT OBJECT_ID('share_distribution')").fetchone()
    return bool(row and row[0] is not None)


def share_state(cur) -> tuple:
    """第 43 輪：(表是否存在, 最新資料日, 該週股票檔數, ETF 檔數)；catchup（只用前兩項）與 check 共用。"""
    if not share_exists(cur):
        return False, None, 0, 0
    latest = cur.execute("SELECT MAX(data_date) FROM share_distribution").fetchone()[0]
    n = dict(cur.execute("SELECT is_etf, COUNT(*) FROM share_distribution WHERE data_date = ? GROUP BY is_etf", latest).fetchall()) if latest else {}
    return True, latest, n.get(False, 0), n.get(True, 0)


def news_exists(cur) -> bool:
    """第 53 輪：material_news 是否已建立（setup-db 之前收集、匯出、check 都不查這張表）。"""
    row = cur.execute("SELECT OBJECT_ID('material_news')").fetchone()
    return bool(row and row[0] is not None)


def news_state(cur, since) -> tuple:
    """第 53 輪：(表是否存在, {市場: (第一個發言日, 最新發言日, {發言日: 筆數}, 全部筆數)})；每日筆數只算 since 之後。check 與匯出共用。"""
    if not news_exists(cur):
        return False, {}
    out = {mk: (f, l, {}, n) for mk, f, l, n in cur.execute(
        "SELECT market, MIN(speak_date), MAX(speak_date), COUNT(*) FROM material_news GROUP BY market").fetchall()}
    for mk, d, n in cur.execute("SELECT market, speak_date, COUNT(*) FROM material_news WHERE speak_date >= ? GROUP BY market, speak_date",
                                since).fetchall():
        out[mk][2][d] = n
    return True, out


def news_gaps(counts: dict, f, l, start, closed) -> list:
    """第 53 輪：max(f, start) ～ l 之間一則都沒有的交易日（舊到新）；休市日（含臨時休市）不算。"""
    if f is None or l is None:
        return []
    return [d for d in trading_days(max(f, start), l, closed) if not counts.get(d)]


def news_covered(d, seen, done) -> bool:
    """第 54 輪 F54-2：d 已收過 = 依日期查過（含 0 筆的日子），或兩個市場的 OpenAPI 都收過這個發言日。catch-up 與 history 共用。"""
    return d in done or all(d in seen.get(mk, ()) for mk in ("TWSE", "TPEx"))


def news_line(news, records, today: date, closed, *, days=None) -> str:
    """第 53 輪 F53-3：check 的重大訊息一行（只顯示，不算異常）。records = load_state 的 news。
    第 54 輪 F54-4：days = load_state 的 news_days；有紀錄時接「依日期補抓最後成功」（抓取日最晚的那一次）。"""
    ok, mks = news
    if not ok:
        return "重大訊息：尚未建立資料表，請執行一次 python3 -m twstock setup-db"
    if not records:
        return "重大訊息最後成功：尚無執行紀錄"
    label = {"TWSE": "上市", "TPEx": "上櫃"}
    def one(mk):
        if mk not in records:
            return f"{label[mk]} 尚無紀錄"
        on, t, d, n = records[mk]
        return f"{label[mk]} {on}（出表 {t:%m/%d}，發言日 {d:%m/%d}，{n:,} 筆）"
    line = f"重大訊息最後成功：{one('TWSE')}、{one('TPEx')}"
    if days:                                                                                 # 第 54 輪 F54-4
        on = max(v[0] for v in days.values())
        got = sorted(k for k, v in days.items() if v[0] == on)
        line += f"；依日期補抓最後成功：{on}（{'、'.join(f'{k:%m/%d}' for k in got)}，共 {sum(days[k][1] for k in got):,} 筆）"
    gaps = [(mk, news_gaps(c, f, l, today - timedelta(days=29), closed)) for mk, (f, l, c, _) in sorted(mks.items(), key=lambda x: x[0] != "TWSE")]
    if any(x for _, x in gaps):
        line += "；⚠️ 近 30 天漏收：" + "，".join(f"{label[mk]} " + "、".join(f"{d:%m/%d}" for d in x) for mk, x in gaps if x) + "，14 天內的由下次收集依日期補抓，更早的可用 history --only news 補"
    prev = trading_days(today - timedelta(days=45), today - timedelta(days=1), closed)
    for mk, (f, l, c, _) in sorted(mks.items(), key=lambda x: x[0] != "TWSE"):
        lag = len(trading_days(l + timedelta(days=1), prev[-1], closed)) if prev else 0
        if lag >= 2:
            line += f"；⚠️ {label[mk]}已 {lag} 個交易日沒有收到新的發言日"
    return line


def t2_day(d: date, closed) -> date:
    """第 55 輪：d 之後第 2 個交易日（當沖的官方最終版日）。"""
    return trading_days(d + timedelta(days=1), d + timedelta(days=30), closed)[1]


def dt_state(cur, since) -> tuple:
    """第 55 輪：(表是否存在, {市場: {日期: (fin, fetched_on, n_rows)}})，只取 since 之後；catch-up 的 dt_fix 與 check 共用。"""
    row = cur.execute("SELECT OBJECT_ID('day_trade_market')").fetchone()
    if not (row and row[0] is not None):
        return False, {}
    out = {}
    for d, mk, fin, on, n in cur.execute("SELECT trade_date, market, fin, fetched_on, n_rows FROM day_trade_market WHERE trade_date >= ?",
                                         since).fetchall():
        out.setdefault(mk, {})[d] = (int(fin), on, n)
    return True, out


def dt_line(dt, days, today: date, closed) -> str:
    """第 55 輪 F55-3：check 的當沖一行（只顯示，不算異常）。參考值 = 評估範圍內 fin = 0 的日子；T+2 已早於今天仍是 0 的另加 ⚠️。"""
    ok, mks = dt
    if not ok:
        return "當沖：尚未建立資料表，請執行一次 python3 -m twstock setup-db"
    if not any(mks.values()):
        return "當沖：尚無資料"
    label = {"TWSE": "上市", "TPEx": "上櫃"}
    one = lambda mk: f"{label[mk]} {max(mks[mk])}（{mks[mk][max(mks[mk])][2]:,} 筆）" if mks.get(mk) else f"{label[mk]} 尚無資料"
    ref = sorted({d for v in mks.values() for d, x in v.items() if d in days and not x[0]})
    late = [d for d in ref if t2_day(d, closed) < today]
    md = lambda ds: "、".join(f"{d:%m/%d}" for d in ds)
    return (f"當沖最新：{one('TWSE')}、{one('TPEx')}；" + (f"參考值（未到 T+2）：{md(ref)}" if ref else "全部已是最終版")
            + (f"；⚠️ 已過 T+2 仍是參考值：{md(late)}" if late else ""))


def tidx_state(cur, start, end) -> tuple:
    """第 81 輪：(表是否存在, {"P"／"R": {日期: Row(列數)}})；check 用。"""
    row = cur.execute("SELECT OBJECT_ID('twse_index')").fetchone()
    out = {"P": {}, "R": {}}
    if not (row and row[0] is not None):
        return False, out
    for d, kind, n in cur.execute("SELECT trade_date, kind, COUNT(*) FROM twse_index WHERE trade_date BETWEEN ? AND ? "
                                  "GROUP BY trade_date, kind", start, end).fetchall():
        out[kind][d] = Row(n)
    return True, out


def tidx_line(tidx, days, taiex):
    """第 81 輪：check 的證交所指數一行（只顯示，不算異常）；沒有漏收回 None（不印）。只看加權指數（taiex）已有的日子：
    那天收過 MI_INDEX 卻沒寫進 twse_index，下次收集不會再抓。筆數規則同 assess（近 20 日中位數 × 80%），下限 1 列。"""
    ok, got = tidx
    if not ok:
        return "證交所指數：尚未建立資料表，請執行一次 python3 -m twstock setup-db"
    med, parts, bad = medians(got), [], set()
    for kind, label in (("P", "價格指數"), ("R", "報酬指數")):
        miss = [(d, got[kind].get(d, Row())) for d in days if d in taiex]
        miss = [(d, r.n) for d, r in miss if assess(Spec(kind, label, 1, False), r, med[kind])]
        if miss:
            parts.append(f"{label}（中位數 {med[kind]:,.0f} 列）" + "、".join(f"{d:%m/%d} {n:,} 列" for d, n in miss[-8:])
                         + (f" 等 {len(miss)} 天" if len(miss) > 8 else ""))
            bad |= {d for d, _ in miss}
    return (f"⚠️  證交所指數漏收：{'；'.join(parts)}。下次收集不會自動補，請執行 python3 -m twstock history --start {min(bad)} --end {max(bad)} "
            "--only index --force，再執行 python3 -m twstock export") if bad else None


def revenue_counts(cur) -> dict:
    """{(年, 月): 家數}；SQL 與 collectors.catchup._revenue_counts 相同。"""
    return {(y, m): n for y, m, n in cur.execute(
        "SELECT revenue_year, revenue_month, COUNT(*) FROM monthly_revenue GROUP BY revenue_year, revenue_month").fetchall()}


def revenue_gap(cur, today: date) -> list:
    """第 87 輪 F87-1：今天的上一個月（同 revenue_status）沒有營收、再上一個月有的代號；放在營收家數的 "gap" 鍵，catchup 與 check 共用。"""
    y, m = (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)
    return [r[0] for r in cur.execute(
        "SELECT s.stock_code FROM monthly_revenue a JOIN stocks s ON s.stock_id = a.stock_id WHERE a.revenue_year = ? AND a.revenue_month = ? "
        "AND NOT EXISTS (SELECT 1 FROM monthly_revenue b WHERE b.stock_id = a.stock_id AND b.revenue_year = ? AND b.revenue_month = ?) "
        "ORDER BY s.stock_code", *((y - 1, 12) if m == 1 else (y, m - 1)), y, m).fetchall()]


def financial_counts(cur) -> dict:
    """{(年, 季): (總家數, 金融業家數)}；catchup 與 check 共用。"""
    return {(y, q): (n, nf) for y, q, n, nf in cur.execute(
        "SELECT fin_year, fin_quarter, COUNT(*), SUM(CASE WHEN industry_tbl IN ('fh','basi','bd','ins') THEN 1 ELSE 0 END) "
        "FROM quarterly_financials GROUP BY fin_year, fin_quarter").fetchall()}


def old_gaps(snap, now, days, closed):
    """第 222 輪 C220-2（R1250）：回溯範圍以前、近 20 個交易日內還缺的資料一行；只提示，不算異常。沒有回傳 None。"""
    D = due_days(now, MEDIAN_DAYS, closed)
    bad = [i for i in evaluate(D, snap, now) if i.status == ABNORMAL and i.date in D[:-days]] if len(D) > days else []
    if not bad:
        return None
    names = {}
    for i in bad:
        names.setdefault(i.label, []).append(f"{i.date:%m/%d}")
    return f"  ⚠️ 更早還有缺口：{'；'.join(f'{k} ' + '、'.join(v) for k, v in list(names.items())[:3])}{f' 等 {len(names)} 項' if len(names) > 3 else ''}。{gap_fix(min(i.date for i in bad), now.date())}"


def run_check(n: int, now: datetime) -> int:
    from . import db
    conn = db.connect()
    try:
        cur = conn.cursor()
        closed = load_closed(cur)
        days = due_days(now, n, closed)
        # 至少載入 MEDIAN_DAYS 個交易日，--days 小於 20 時中位數才有意義
        start = due_days(now, max(n, MEDIAN_DAYS), closed)[0]
        snap, state = load_snapshot(cur, start, days[-1]), load_state(cur)
        revenue = {**revenue_counts(cur), "gap": revenue_gap(cur, now.date())}
        financials = financial_counts(cur)
        share = share_state(cur)                                    # 第 43 輪 F43-1
        news = news_state(cur, now.date() - timedelta(days=45))     # 第 53 輪 F53-3
        dt = dt_state(cur, start)                                   # 第 55 輪 F55-3
        balance = balance_count(cur, *fin_latest_quarter(now.date())[:2])     # 第 62 輪 F62-1
        profile = profile_state(cur)                                # 第 62 輪 F62-4
        tidx = tidx_state(cur, start, days[-1])                     # 第 81 輪
        state["newlisting"] = newlisting_state(cur, days[-1] - timedelta(days=366))     # 第 91 輪 F87-7
        adhoc = [r[0] for r in cur.execute("SELECT holiday_date FROM market_holidays WHERE source = 'adhoc' AND holiday_date BETWEEN ? AND ? "
                                           "ORDER BY holiday_date", start, days[-1]).fetchall()]
    finally:
        conn.close()
    text, rc = check_report(days, snap, now, state, closed, adhoc, schedule_status(), revenue, financials, share=share, news=news, dt=dt, tidx=tidx, balance=balance, profile=profile)
    print(text)
    if old := old_gaps(snap, now, n, closed):          # 第 284 輪 A284-3（R1418）：收集時的提示，check 也寫
        print(old.strip())
    print("\n".join(site_lines(max({d for d, r in snap["prices.TWSE"].items() if r.n} & {d for d, r in snap["prices.TPEx"].items() if r.n}, default=None), now)))
    return rc


def export_partial(latest: Path) -> bool:
    """第 257 輪 B257-1（R1363）：latest.json 是匯出最後寫的檔，有 JSON 比它新 = 上次匯出寫到一半就中斷（判斷和 deploy.command 相同）。"""
    t = latest.stat().st_mtime_ns
    return any(f.stat().st_mtime_ns > t for f in latest.parent.rglob("*.json"))


def site_lines(db_date, now: datetime, latest=None, folder=None) -> list:
    """第 183 輪 U183-A6（R1091）：check 最後兩行，只提醒、不影響結果：網站檔案的資料日（比資料庫舊時請匯出）、最後備份（超過 7 天提醒）。只看檔名、時間與大小。"""
    from .backup import BACKUP_DIR
    from .config import SITE_DATA_DIR
    try:
        p = Path(latest or SITE_DATA_DIR / "latest.json")
        L = json.loads(p.read_text(encoding="utf-8"))
        a = f"🌐 網站檔案：資料日 {L['date']}（{L['status']['exported_at'][5:16].replace('-', '/').replace('T', ' ')} 匯出）"
        if db_date and L["date"] < str(db_date):
            a = f"⚠️  網站檔案停在 {L['date']}，資料庫已到 {db_date}：請執行 python3 -m twstock export"
        elif export_partial(p):
            a = "⚠️  上次匯出沒有完成，網站檔案新舊混在一起：請執行 python3 -m twstock export"
    except (OSError, ValueError, KeyError, TypeError):
        a = "⚠️  還沒有網站檔案，請執行 python3 -m twstock export"
    f = sorted(p for p in Path(folder or BACKUP_DIR).glob("TwStock_*.bak") if re.match(r"TwStock_\d{8}_", p.name))
    if not f:
        return [a, "⚠️  還沒有備份，請執行 python3 -m twstock backup"]
    t = datetime.strptime(f[-1].name[8:16], "%Y%m%d").date()
    n = (now.date() - t).days
    b = f"最後備份：{t:%Y/%m/%d}（{f'{n} 天前' if n > 0 else '今天'}），共 {len(f)} 份、{sum(x.stat().st_size for x in f) / 1e9:.1f} GB"
    return [a, f"⚠️  {b}；超過 7 天，請執行 python3 -m twstock backup" if n > 7 else f"💾 {b}"]


# ─── 匯出 latest.json 的 status ───────────────────────────
def collected_at(cur, state: dict) -> tuple:
    """(時間字串, 來源)：run = 執行紀錄；db = 尚無紀錄，退回日線最後寫入時間（換算成台灣時間）。"""
    if state["collected_at"]:
        return state["collected_at"].isoformat(timespec="seconds") + "+08:00", "run"
    t = cur.execute("SELECT DATEADD(hour, 8 - DATEDIFF(hour, GETUTCDATE(), GETDATE()), MAX(created_at)) FROM daily_prices").fetchone()[0]
    return (t.isoformat(timespec="seconds") + "+08:00", "db") if t else (None, "db")


def dataset_status(snap: dict, data_date: date, now: datetime, closed=None) -> list:
    """
    以「資料日」為基準判斷各資料集（整站落後由橫幅處理）；m 只在異常時有。
    落後公布的持股（delay）看資料日往前 delay 個交易日（closed = 休市日；未提供時只排除週末與內建休市表）。
    """
    med, out = medians(snap), []
    days = trading_days(data_date - timedelta(days=45), data_date, closed)
    for spec in SPECS:
        target = days[-1 - spec.delay] if spec.delay else data_date
        if not is_due(spec, target):
            continue
        rows = snap[spec.key]
        bad = assess(spec, rows.get(target, Row()), med[spec.key])
        good = [d for d in sorted(rows) if not assess(spec, rows[d], med[spec.key])]
        last = good[-1] if good else None
        item = {"k": spec.key, "n": spec.label, "d": str(last) if last else None, "s": OK}
        if bad:
            item["s"] = PENDING if data_date == now.date() and now.time() < DEADLINE else ABNORMAL
        if item["s"] == ABNORMAL:
            if bad[0].startswith("fill"):
                item["m"] = f"{spec.label} {target:%m/%d} {bad[1].split('（')[0]}"
            else:
                item["m"] = f"{spec.label}停在 {last:%m/%d}" if last else f"{spec.label}近期資料不足"
        out.append(item)
    return out


def site_closed(closed, data_date: date) -> list:
    """網站判斷「最新交易日」用的休市日：只列平日；往回 45 天夠找到上一個交易日。"""
    return sorted(str(d) for d in closed if d.weekday() < 5 and d >= data_date - timedelta(days=45))


def price_days(snap: dict) -> list:
    """有行情的交易日（舊到新）。"""
    return sorted({d for k in ("prices.TWSE", "prices.TPEx") for d, r in snap[k].items() if r.n})


def late_sources(state: dict, days: list) -> list:
    """第 284 輪 A284-1、A284-2（R1416）：不在 datasets 的兩個來源停在哪一天；days = 交易日（舊到新，最後一天 = 資料日）。
    處置／注意股以 19:00 後收過的最後一天算，少 2 天以上才列（只少當天是還沒公告，另有說明）；除權息事件白天就有，少 1 天就列。沒有紀錄 → 不列。"""
    at, ev = state.get("alerts_at"), state.get("events_to")
    done = [d for d in days if at and at.replace(tzinfo=None) >= datetime.combine(d, ALERTS_SETTLED)]
    out = [f"處置／注意股停在 {done[-1]:%m/%d}"] if done and len(days) - len(done) > 1 else []
    return out + ([f"除權息事件停在 {ev:%m/%d}"] if ev and days and ev < days[-1] else [])


def build_status(cur, data_date: date, now: datetime, state=None) -> dict:
    """state：呼叫端已讀的 load_state（第 40 輪匯出共用，不再查一次）；None = 這裡讀。"""
    closed, state = load_closed(cur), state or load_state(cur)
    at, src = collected_at(cur, state)
    snap = load_snapshot(cur, data_date - timedelta(days=45), data_date)
    late = late_sources(state, price_days(snap))
    return {"collected_at": at, "collected_src": src, "exported_at": now.isoformat(timespec="seconds"), **({"late": late} if late else {}),
            "datasets": dataset_status(snap, data_date, now, closed),
            "closed": site_closed(closed, data_date)}
