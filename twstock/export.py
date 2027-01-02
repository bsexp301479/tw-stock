"""
把資料庫內容匯出成靜態 JSON（site/data/），網站只讀這些檔案、不需要後端：

  latest.json        今日總覽：大盤統計、台指期日 K、類股/產業鏈/概念股資金流（含回放用的每日座標）、
                     每檔股票最新指標、融資融券（margin）、ETF（etfs，與股票完全分開）、
                     已支援持股的主動 ETF（holdings）、市場寬度（breadth）
  screen.json        條件選股與排行擴充：每檔股票的價量、營收、融資融券欄位（欄式，和 latest.json stocks 合併使用）
  stocks/{代號}.json 個股：完整日線、法人買賣超、月營收、本益比、所屬產業鏈、最新融資融券、主動 ETF 持有（active）、
                     融資融券序列（mg）、投信買超中的主動 ETF（act）、季報（fin，第 10 輪）
  etfs/{代號}.json   主動 ETF 持股：近 HOLD_DAYS 個持股日的張數與權重、最新一天的增減
  etfp/{代號}.json   ETF 個股頁（第 15 輪）：完整日線（原始價）、推測的價格調整日（gx）、融資融券、借券
"""
import html
import json
import os
import re
import statistics
import time
import unicodedata
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from math import log, prod                          # 第 125 輪 F124-2：多次分割的倍數累乘；第 131 輪 log
from decimal import ROUND_CEILING, ROUND_FLOOR   # 第 50 輪 F50-1：漲停價捨去、跌停價進位

from . import db
from .analysis.flow import LONG, group_flows, load_concepts, streak
from .analysis.forecast import build_forecast, load_oi
from .config import SITE_DATA_DIR, tw_now
from .health import ALERTS_SETTLED, FIN_DUE, HOLDINGS, build_status, fin_quarter_for, load_state, prev_quarter, share_exists
from .tradingcal import is_trading_day, load_closed, trading_days, week_of
from .health import news_gaps, news_state         # 第 53 輪 F53-4
from .health import newlisting_rows               # 第 91 輪 F87-7

REPLAY = 20                    # 泡泡圖回放天數
FUTURES_DAYS = 500             # 首頁台指期日 K 匯出天數
OI_DAYS = 120                  # 首頁法人未平倉走勢天數
INDEX_DAYS = 60                # 首頁加權／櫃買指數走勢線天數
REVENUE_MONTHS = 36            # 個股 JSON 匯出的月營收筆數（累計年增、新高以全部月份計算後再截取）
WINDOW = REPLAY + LONG - 1     # 計算回放第一天的 20 日均線所需天數
YI = 1e8                       # 億
INSTI_DAYS = 20                # 首頁官方三大法人走勢天數
ADJ_MIN, ADJ_MAX = 0.02, 20     # 還原係數合理範圍；超出視為資料錯誤，不採用
_SRC_RANK = {"TWTAUU": 0, "TWTB8U": 0}   # 同一列有多筆官方事件時優先（恢復買賣參考價已含同日除權）
SPLIT_LO, SPLIT_HI = 0.7, 1.4   # 第 125 輪 F124-2：參考價 ÷ 前收在這之外的推測調整才當成分割、合併（同個股頁 R593）
# 0050 分割早於本站日線起點：1 單位變 4 單位，2025-06-18 恢復買賣（證交所公告；https://technews.tw/?p=1396416、https://www.bnext.com.tw/article/82332/0050-etf-split）
ETF_SPLITS = {"0050": ((date(2025, 6, 18), 4, 0),)}
# 第 138 輪 Q125-2：上櫃面額變更早於本站日線起點、之前有現金股利的 7 檔，1 股變幾股（櫃買中心「變更股票面額恢復買賣參考價」pvChgRslt，2020-01～2026-12 全部 13 筆）；日線起點之後的由 stock_splits 處理
STOCK_SPLITS = {c: ((date.fromisoformat(d), m, 0),) for c, d, m in (("6613", "2022-08-29", 2), ("6548", "2022-09-05", 2.5), ("5536", "2022-09-19", 2), ("3093", "2022-12-12", 4),
                                                                   ("6763", "2024-09-09", 10), ("5278", "2024-12-09", 10), ("5314", "2025-03-31", 20))}
CAP_TYPES = ("權", "權息", "減", "面", "調")
CAP_DAYS = 90
# 升降單位（一般股票）：(價格上限, 單位)
MARGIN_DAYS = 20               # 首頁上市股票融資增減迷你柱天數
COVER_MIN = 99.0               # 維持率分子涵蓋的融資張數 ÷ 官方融資張數（%）低於此值不顯示
HOLD_DAYS = 60                 # ETF 持股 JSON 的持股日數
ETFP_OLD_MAX = 20              # 第 101 輪 Q99-1：etfp/ 不在名單的舊檔一次最多清幾檔（超過不刪，只提示）
ACTIVE_TOP = 20                # 主動 ETF 彙總排行（第 7 輪 F7-2）各區塊的列數
BREADTH_DAYS = 60              # 市場寬度走勢天數
NH_DAYS = (240, 120, 60, 20)    # C3：創 N 日新高／新低的 N（由大到小，取符合的最大 N）
HL_DAYS, HL_REV_DAYS = 5, 20     # 第 21 輪 F21-1：近期新訊號看最近 5 個交易日；營收看最近 20 個交易日
HL_EPS_YOY, HL_EPS_BASE = 50, 0.1   # 第 22 輪 F22-11：EPS 年增事件門檻（%）；去年同季 < 0.1 元為基期低（同前端 EPS_BASE），不產生事件
EPS_ADJ_MIN, EPS_EV_DAYS, EPS_SIGN_TOL = 0.03, 100, Decimal("0.02")   # 第 83 輪 F82-1：股數變動未滿 3% 不換算；減資、面額變更最晚到申報截止後幾天；捨入造成的正負相反（元）不算
EPS_CASH = 1.5          # 第 262 輪 A262-1：季底股數增加時，權益增加超過股數增幅的幾倍就當成現金增資（協易機私募 1.71、神達配股 1.21）
PF_DAYS = (5, 20, 60, 120)       # 第 23 輪 F23-1：個股頁近期表現的 N 日區間（另有今年以來 y、52 週 w、上市以來 s）
EPF_KEYS = {20: "r20", 60: "r60", "y": "ry", "w": "rw"}   # 第 46 輪 F46-3：ETF 列表的含息報酬欄（epf 的區間 → latest.json ETF 列的鍵）
CONV_MIN = 0.03                 # 融資融券換算：|k − 1| ≥ 3% 才視為官方已換算（第 185 輪 U185-2：原本 10%，漏掉 3591、4207；3% 用全部歷史事件驗過沒有誤判）
SCREEN_KEYS = ("a20", "a5", "vr", "r5", "r20", "r60", "rs20", "rs60", "b20", "b60", "u20", "nh", "nl",
               "rm", "ry", "rc", "rh", "r3", "cap", "dyk", "mb", "m1", "m5", "sb", "s1", "s5", "sr", "mu", "mnt", "pbp",
               "top",                                                                                 # 第 142 輪 F142-3：近 4 季 EPS 占六成以上的那一季
               "nc", "nq", "dyo",                                                                     # 第 196 輪：獲利不是來自本業（近 4 季、最新一季）、股利高於 EPS
               "kh4",                                                                                 # 第 150 輪 C148-4：持股超過 1,000 張比率 4 週增減（百分點）
               "dvs",                                                                                 # 第 92 輪 F92-1：連續有現金股利年數
               "dv5",                                                                                 # 第 140 輪 F139-5：近 5 個年度現金股利 [最少, 最多]
               "dy1",                                                                                 # 第 152 輪 B148-4：近一年現金股利 ÷ 收盤（和官方殖利率差很多才有）
               "eq", "ey", "e4", "gm", "gmy", "fq", "eh", "lb", "l1", "l5", "lp", "mc", "to", "rb", "eb", "k", "kx", "rsi",
               "fh", "kh",                                                                            # 第 88 輪 F87-5b：外資持股比率、持股超過 1,000 張比率
               "dvd", "dvp", "dvn", "dvx", "dvk",                                                     # 第 35 輪 F35-1：股利
               "ld",                                                                                  # 第 60 輪 F60-1：上市（櫃）日期
               "dtr", "dtr20", "dtl",                                                                 # 第 55 輪
               "roe", "dr")                                                                           # 第 52 輪 F52-4：ROE、負債比
VAL_DAYS = 242                  # F9-4：估值一年位置的窗口 = 最近 242 個有官方本益比資料的交易日
VAL_MIN = 120                   # 個股窗口內有效天數少於此值不算位置（新上市）
VAL_SPARK = 60                  # 今日頁本益比中位數迷你圖天數
BAND_PCT = (10, 25, 50, 75, 90)  # 第 37 輪 F37-1：河流圖倍數 = 窗口內官方值的這幾個百分位（最近序位法）
BAND_TOL = (0.005, 0.012)       # 反推值和這一段的值相差超過 max(0.5%, 0.012 ÷ 當天官方值) 才開新段（官方值只有 2 位小數）
BAND_SEG_MAX = 24               # 段數超過此值（反推雜訊）→ 不輸出該指標
UNIT_MIN = 0.15                # 第 131 輪 F130-3：參考價變動達這個比例的股本變動才檢查官方值有沒有換算；第 134 輪 F131-1 由 20% 改 15%（再低，少算那些天的誤差比單位不同還大）
UNIT_LOW = 0.1                 # 第 137 輪 F136-1：變動 10%～15% 只處理可以可靠換算的，其他照舊列入
HALT_TOL = 0.03                # 第 145 輪 F145-29：停牌後第一筆成交，參考價變動和發行股數變動的容差（升降單位、恢復當天的買賣價）
UNIT_DUE = 100                 # 官方最晚在變動那一季結束後幾天內換用該季財報（年報 3/31 ＋ 幾天）
UNIT_TOL = 0.05                # 第 136 輪 F134-1：發行股數的倍數和參考價變動、同期其他股數變動的容差（可轉債轉換、限制型股票等小幅變動）
CUT_MIN, CUT_DAYS = 0.03, 60     # 第 171 輪 U169-A4：發行股數單日減少達這個比例才當成減資；離恢復交易日幾天內（實際看到早 45 天、晚 29 天）
FIN_QUARTERS = 8                # 第 10 輪 B5：個股季報卡的季數
BT_QUARTERS = 12                # 第 75 輪 F75-2：個股 bt（ROE、負債比、每股淨值走勢）的季數
FIN_TOP = 6                     # 第 142 輪 F142-3：近 4 季 EPS 有一季占這幾成以上就寫出來（D1306）
REV_OFF = 5                     # 第 158 輪 H158-1：官方年增和自算差幾個百分點以上算公司重編去年營收（同個股頁標「官方」的條件）
SHARE_GAP = 1.9                 # 第 142 輪 F142-2：公司資料的股數和官方每日發行股數差到這個倍數以上，改用後者（D1304）
SH_ADJ = 0.03                   # 第 150 輪 C148-4：兩週的集保庫存合計差到這個比例，千張比率的增減不比較（D1388）
SH_WEEKS = 52                   # 第 43 輪 F43-2：集保股權分散匯出最近幾個資料日（D114-4）
_TICKS = ((Decimal(10), Decimal("0.01")), (Decimal(50), Decimal("0.05")), (Decimal(100), Decimal("0.1")),
          (Decimal(500), Decimal("0.5")), (Decimal(1000), Decimal(1)), (Decimal("Infinity"), Decimal(5)))


def _f(v, nd=2):
    return None if v is None else round(float(v), nd)


def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    # 先寫暫存檔再取代：匯出途中開網頁、或寫到一半失敗，都不會讀到不完整的 JSON
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        # separators 去掉空白，檔案小約 15%
        tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _pct(close, change):
    if close is None or change is None or close == change:
        return None
    return float(change) / (float(close) - float(change)) * 100


def rev_prev(rev, prev, yoy):
    """
    第 158 輪 H158-1（R931～R933）：累計年增用的去年同月營收。官方年增和自算差 REV_OFF 個百分點以上（公司重編去年營收）→ 用官方年增反推。
    官方以去年的絕對值當分母，去年是正是負算法不同：當月 ≤ 0，或年增超過 100% 時（去年可能是很小的正數，也可能是負數），兩種都說得通；
    接近 −100% 時四捨五入的誤差會放大。這些情形不反推，回傳 None。
    """
    if not prev or yoy is None or abs((rev - prev) / abs(prev) * 100 - float(yoy)) < REV_OFF:
        return prev
    return float(rev) / (1 + float(yoy) / 100) if rev > 0 and -99 < yoy <= 100 else None


def _revenue_rows(rows, ytd=None):
    """
    rows: 某股票 [[年, 月, 營收(千元), 月增%, 年增%], ...]（舊到新、資料庫全部月份）
    回傳每列再加兩欄：
      累計年增%：當年 1 月～該月合計 ÷ 前一年同期合計 − 1；兩段任一月份缺資料或去年合計 ≤ 0 → None；
                去年營收經公司重編的月份用 rev_prev 反推，有一個月反推不出來 → None（第 158 輪）；
                ytd = {(年, 月): (官方累計營收, 官方去年累計營收)}，有的月份改用官方值相除，並在列尾加這兩個數字（千元，第 168 輪 R991）
      新高年數 N：該月營收 > 之前所有月份，且之前至少已有 24 個月資料時 = 資料涵蓋的整年數；否則 0
    """
    by_month = {(y, m): rev for y, m, rev, *_ in rows}
    base = {(y, m): rev_prev(rev, by_month.get((y - 1, m)), yoy) for y, m, rev, _, yoy in rows}
    first = rows[0][0] * 12 + rows[0][1] if rows else 0
    out, peak = [], None
    for y, m, rev, mom, yoy in rows:
        cur = [by_month.get((y, k)) for k in range(1, m + 1)]
        prev = [base.get((y, k)) for k in range(1, m + 1)]
        cum = None
        if None not in cur and None not in prev and sum(prev) > 0:
            cum = round((sum(cur) / sum(prev) - 1) * 100, 2)
        off = (ytd or {}).get((y, m), ())
        if off:
            cum = round((off[0] / off[1] - 1) * 100, 2) if off[1] > 0 else None
        months = y * 12 + m - first + 1                  # 資料涵蓋月數（含當月）
        hi = months // 12 if peak is not None and months > 24 and rev > peak else 0
        peak = rev if peak is None else max(peak, rev)
        out.append([y, m, rev, mom, yoy, cum, hi, *off])
    return out


def _alert_status(kind, announce, start, end, today):
    """處置：迄日 ≥ 資料日才有效，起日 > 資料日為「即將」；注意：公告日 = 資料日才有效。"""
    if kind == "disposal":
        if end is None or end < today:
            return None
        return "upcoming" if start and start > today else "active"
    return "notice" if announce == today else None


def disposal_span(items):
    """有效處置（可能多段重疊）→ [最早起日, 最晚迄日]；沒有處置回傳 None。第 16 輪 F16-2。"""
    d = [a for a in items if a["t"] == "disposal"]
    return [min(a["s"] for a in d), max(a["e"] for a in d)] if d else None


def _short(text, n=60):
    """原因只取第一句，超過 n 字裁短；完整原文在 stocks/{代號}.json 的 alerts。"""
    t = str(text or "").split("。")[0].strip().removeprefix("該有價證券之交易，")
    return t if len(t) <= n else t[:n] + "…"


def alert_board(alerts):
    """今日頁處置／注意清單（第 16 輪 F16-3）：d = [代號, 起, 迄, 措施, 原因]（依迄日、代號），
    n = [代號, 原因]（依代號）。同一檔多段處置合併成一列，措施、原因取最後公告的那段。"""
    d, n = [], []
    for code, items in alerts.items():
        span = disposal_span(items)
        if span:
            last = max((a for a in items if a["t"] == "disposal"), key=lambda a: a["a"])
            d.append([code, *span, last["m"], _short(last["r"])])
        notes = [a for a in items if a["t"] == "notice"]
        if notes:
            n.append([code, _short(notes[-1]["r"])])
    return {"d": sorted(d, key=lambda x: (x[2], x[0])), "n": sorted(n)}


# 第 17 輪 F17-2：注意累計預警（依注意款別推算，不是官方判斷）
_CLAUSE = re.compile(r"第([一二三四五六七八九十]{1,3})款")
_CN = {c: i for i, c in enumerate("一二三四五六七八九", 1)}
COUNT_DOWN = True          # 第一款跌幅也算「第一款連 3 日」（Q17-1：11/09 後依 2360、3532 是否被處置確認）
WATCH_RULES = ((3, "第一款連 {} 日"), (5, "第 1～8 款連 {} 日"), (6, "10 日內 {} 次"), (12, "30 日內 {} 次"))


def clauses(reason):
    """注意原因 →（款別集合, 第一款是否為跌幅）；「第十三款」→ 13。解析不到為空集合（不計入）。"""
    out = set()
    for t in _CLAUSE.findall(reason or ""):
        tens, _, ones = t.rpartition("十")
        out.add((_CN.get(tens, 1) * 10 if "十" in t else 0) + _CN.get(ones, 0))
    return out, 1 in out and "跌幅" in (reason or "").split("第一款")[0].rsplit("款", 1)[-1]   # 第一款那一段的文字


def watch_counts(notes, days):
    """notes：{日期: (款別, 第一款跌幅)}；days：交易日（舊到新，最後一天 = 資料日）→ [第一款連, 1～8 款連, 10 日, 30 日]。"""
    def ok1(k):
        return k is not None and 1 in k[0] and (COUNT_DOWN or not k[1])

    def ok8(k):
        return k is not None and bool(k[0] & set(range(1, 9)))

    def run(ok):
        n = 0
        while n < len(days) and ok(notes.get(days[-1 - n])):
            n += 1
        return n
    return [run(ok1), run(ok8), sum(ok8(notes.get(d)) for d in days[-10:]), sum(ok8(notes.get(d)) for d in days[-30:])]


def alert_watch(notes, days, skip):
    """[[代號, 1 = 已達條件／0 = 差一次, 條件文字]]：已達條件在前、同級依代號；skip 的代號不列。"""
    out = []
    for code, n in notes.items():
        if code in skip:
            continue
        c = watch_counts(n, days)
        hit = [t.format(x) for x, (need, t) in zip(c, WATCH_RULES) if x >= need]
        near = [t.format(x) for x, (need, t) in zip(c, WATCH_RULES) if x == need - 1]
        if hit or near:
            out.append([code, 1 if hit else 0, "、".join(hit or near)])
    return sorted(out, key=lambda x: (-x[1], x[0]))


def alert_late(boards, markets, at, days):
    """
    第 194 輪 B194-1（R1141）：資料日沒有任何注意股、而且最後一次收集處置／注意股早於當天 19:00 的市場 = 還沒公告（傍晚收集時），不是 0 檔。
    boards = {市場: 資料日的注意股檔數}；at = load_state 的 alerts_at；days = 交易日（舊到新，最後一天 = 資料日）。
    回傳 {"m": [市場], "d": 收得到的最後一個交易日}（接近處置改算到這天），少 2 天以上再加 "n": 1（第 284 輪 R1416：不是還沒公告，是沒有收到）；都公告了 → None。
    """
    settled = datetime.combine(days[-1], ALERTS_SETTLED)
    if len(days) < 2 or at and at.replace(tzinfo=None) >= settled:
        return None
    late = [m for m in markets if not boards.get(m)]
    done = [d for d in days if at.replace(tzinfo=None) >= datetime.combine(d, ALERTS_SETTLED)] if at else days[:-1]
    return {"m": late, "d": str((done or days[:1])[-1]), **({"n": 1} if len(days) - len(done) > 1 else {})} if late else None


def rights_kind(t, p, r, dr):
    """
    F19-1：「權」「權息」依減除股利參考價 dr（只扣股利、不扣現金增資）分類；容差 0.005 元（兩者都是 2 位小數）。
    dr = 參考價 → "s"（沒有現增）；dr = 前收 → "c"（只有現增）；其他 → "sc"（股利＋現增）。
    其他類型、dr 空白、參考價 = 前收、dr 高於前收（資料異常）→ None（畫面照舊）。
    """
    if t not in ("權", "權息") or not dr or abs(r - p) < 0.005 or dr > p + 0.005:
        return None
    return "s" if abs(dr - r) < 0.005 else "c" if abs(dr - p) < 0.005 else "sc"


def _price_events(d_, c, ch, market, official, iss=(), listed=None):
    """
    個股的價格調整事件（舊到新）：[{i, d, t, p, r}]。i = 生效的資料列索引（事件日當天或之後第一列），
    d = 該列日期字串，t = 類型，p = 事件前收盤，r = 參考價，k = 除權類型（rights_kind，有值才有）。另回傳因係數不合理而略過的 [(日期, 係數)]。
    官方事件在第一筆資料之前或最後一筆之後的略過；上櫃另以「收盤 − 官方漲跌」反推（類型「調」），
    只在前一列有成交、漲跌有數值時計算，與官方事件同一列時以官方為準。
    第 145 輪 F145-29（R753、R754）：上櫃前一列沒有成交時，和最後一次成交比：官方每日發行股數 iss 變動 10% 以上，而且參考價 ÷ 前收和股數倒數相差 3% 以內才算
    （3085 減資恢復交易那天沒有成交）；沒有成交的隔天參考價本來就可能照買賣價調整，只看價格會誤判。
    第 258 輪 B258-1（R1367）：上櫃轉上市的股票，官方上市日 listed 以前那一段照上櫃反推，否則以前的減資、面額變更會從還原價消失。
    """
    at, bad = {}, []

    def add(i, t, p, r, k=None):
        f = r / p
        if ADJ_MIN <= f <= ADJ_MAX:
            at[i] = {"i": i, "d": str(d_[i]), "t": t, "p": p, "r": r, **({"k": k} if k else {})}
        else:
            bad.append((str(d_[i]), round(f, 4)))

    for e in sorted(official, key=lambda e: (e["d"], _SRC_RANK.get(e["src"], 1))):
        i = bisect_left(d_, e["d"])
        if 0 < i < len(d_) and i not in at:
            add(i, e["t"], e["p"], e["r"], e.get("k"))
    m = bisect_left(d_, listed) if listed else 0                  # 官方上市（櫃）日以前有幾列
    lo, n = (m, len(d_)) if market == "TPEx" else (0, m)          # 第 259 輪 QA258-1（R1369）：上市轉上櫃的，上櫃日以前那一段不反推
    if n > lo:
        j = None                                                # 最後一次成交的列
        for i in range(lo, n):
            if c[i] is None:
                continue
            j, b = i, j
            if b is None or i in at or ch[i] is None:
                continue
            p, r = float(c[b]), round(float(c[i]) - float(ch[i]), 2)
            if b < i - 1:
                k = iss[b] / iss[i] if iss and iss[b] and iss[i] else 1
                if abs(k - 1) < UNIT_LOW or abs(r / p / k - 1) > HALT_TOL or any(x in at for x in range(b + 1, i)):
                    continue
            if abs(r - p) >= 0.005:
                add(i, "調", p, r)
    return [at[i] for i in sorted(at)], bad


def _adj_factors(n, ev):
    """每個資料列的還原係數 = 該列之後所有事件（參考價 ÷ 前收）的乘積；事件當天與之後為 1。"""
    af, k, j = [1.0] * n, 1.0, len(ev) - 1
    for i in range(n - 1, -1, -1):
        while j >= 0 and ev[j]["i"] > i:
            k *= ev[j]["r"] / ev[j]["p"]
            j -= 1
        af[i] = k
    return af


def _tick_round(price: float) -> float:
    """參考價依升降單位四捨五入（half-up）：官方漲跌相對取整後的開盤參考價。升降單位由取整前的價格決定。"""
    p = Decimal(str(price))
    tick = next(t for limit, t in _TICKS if p < limit)
    return float((p / tick).quantize(Decimal(1), rounding=ROUND_HALF_UP) * tick)


def limit_flag(close, change, new=False, ex=None):
    """第 50 輪 F50-1（R73）：收盤 = 漲停價 → 1、= 跌停價 → -1；其他、無成交、漲跌為 None、參考價 ≤ 0、
    new（新上市前 5 個交易日，無漲跌幅限制）→ None。參考價 = 收盤 − 漲跌；漲停價 = 參考價 × 1.1 依升降單位捨去、
    跌停價 = 參考價 × 0.9 依升降單位進位，升降單位依漲跌停價本身所在級距（_TICKS）；用 Decimal 計算。
    第 184 輪 U184-A1（R1094）：ex = 當天有除權息、減資等事件時的 (參考價, 漲停用的參考價)，官方用取整前的參考價算；
    有現金增資時，漲停價用減除股利參考價（只扣股利）。收盤 − 漲跌只能倒推出取整後的參考價。"""
    if close is None or change is None or new:
        return None
    c = Decimal(str(close))
    ref = c - Decimal(str(change))
    if ref <= 0:
        return None
    for sign, k, rnd in ((1, Decimal("1.1"), ROUND_FLOOR), (-1, Decimal("0.9"), ROUND_CEILING)):
        if ex:
            ref = Decimal(str(ex[sign == 1]))
        x = ref * k
        tick = next(t for limit, t in _TICKS if x < limit)
        if c == (x / tick).quantize(Decimal(1), rounding=rnd) * tick:
            return sign
    return None


def cut_ref(e, cut):
    """第 185 輪 U185-1（R1100）：上櫃減資、面額變更（沒有官方參考價，由漲跌反推的「調」）當天取整前的參考價，給 limit_flag 用。
    減資用 hold_cut 的倍數 k：彌補虧損 = 前收 ÷ k；退還現金 = （前收 − 10 ×（1 − k））÷ k。沒有倍數 → None（照舊用收盤 − 漲跌）。"""
    if e["r"] < SPLIT_LO * e["p"]:
        x = e["p"] / split_mult(e["p"], e["r"])
    else:
        k, m = next(((k, m) for d, k, m, _ in cut or () if d == e["d"]), (0, 0))
        x = (e["p"] - 10 * (1 - k) * m) / k if k else 0
    return (round(x, 2),) * 2 if x else None


def _changes(d_, c, ch, market, ev):
    """
    每日漲跌（P14）。回傳 (chs, rel, miss)：
      chs[i] 漲跌（元），無成交或無法判定為 None；rel[i] 分支 2 所相對的最後成交日（date），其他 None；
      miss   上市「官方漲跌 0、收盤 ≠ 前一個成交收盤」但找不到事件的日期（維持不比價）。
    判斷順序：1. 前一個成交列（不含）到今天（含）之間有事件 → 收盤 − 參考價
              2. 上市且前一個資料列無成交 → 收盤 − 最後成交日收盤
              3. 官方漲跌（上市官方 0 且收盤 ≠ 前收 → None）
    """
    at = {e["i"]: e for e in ev}
    chs, rel, miss, j = [], [], [], None
    for i in range(len(d_)):
        x = r = None
        if c[i] is not None:
            e = next((at[k] for k in range(i, -1 if j is None else j, -1) if k in at), None)
            if e is not None:
                x = round(float(c[i]) - _tick_round(e["r"]), 2)
            elif market == "TWSE" and j is not None and j != i - 1:
                x, r = round(float(c[i]) - float(c[j]), 2), d_[j]
            else:
                x = _f(ch[i])
                if x == 0 and market == "TWSE" and j is not None and c[i] != c[j]:
                    x = None
                    miss.append(d_[i])
            j = i
        chs.append(x)
        rel.append(r)
    return chs, rel, miss


def _side(x):
    """漲跌家數歸類；None（不比價、官方未提供）沿用既有做法算平盤。"""
    return "up" if (x or 0) > 0 else "down" if (x or 0) < 0 else "flat"


def _cap_event(ev, today):
    """P16：最近一次股本變動事件（參考價變動 ≥ 10%）在 CAP_DAYS 天內 → {"d", "t"}；否則 None。"""
    for e in reversed(ev):
        if e["t"] in CAP_TYPES and abs(e["r"] / e["p"] - 1) >= 0.1:
            return {"d": e["d"], "t": e["t"]} if (today - date.fromisoformat(e["d"])).days <= CAP_DAYS else None
    return None


def cap_done(px, pb, n, equity):
    """第 268 輪 A268-1（R1384）：官方值已依新股數調整 = 同一天的收盤 ÷ 官方淨值比，和最近一季權益（千元）÷ 目前發行股數相差 5% 以內；缺一項或權益不是正數 → False。"""
    if not (px and pb and n and equity) or min(px, pb, n, equity) <= 0:
        return False
    return abs(float(px) / float(pb) / (float(equity) * 1000 / n) - 1) <= UNIT_TOL


def cap_listed(cap, jumps):
    """第 269 輪 QA268-1（R1386）：除權、除權息的新股上市後（事件日起發行股數增加 5% 以上）才可能已調整；上市前官方值與股數都是舊的，cap_done 一定相符。減資、面額變更 → True。"""
    return cap["t"] not in ("權", "權息") or any(str(d) >= cap["d"] and x >= 1 + UNIT_TOL for d, x in jumps)


def dy_mark(ev, today):
    """第 83 輪 F82-2：官方殖利率把配股用面額折成股利、且每股基準是變動前。近 365 天有股本變動（參考價變動 ≥ 10%）→ 2；只有較小的配股 → 1；都沒有 → None。"""
    y = [e for e in ev if e["t"] in CAP_TYPES and (today - date.fromisoformat(e["d"])).days <= 365]
    return 2 if any(abs(e["r"] - e["p"]) >= 0.1 * e["p"] for e in y) else 1 if any(e.get("k") in ("s", "sc") for e in y) else None


def dividends(d_, c, ev, official):
    """
    第 24 輪 F24-6：股利與填息（舊到新）。ev = _price_events 的事件，official = 同一檔的官方事件（"a" = (權值+息值, 現金股利, 每仟股配股)）。
    列入：息、權息（算填息）；權且 k 為 s、sc（純配股：只列，不算填權）。只有現增（k = c）或分類不明的權不列。
    填息：從事件列（含）起第一個收盤 ≥ 除權息前收盤的資料列，n = 第幾個交易日（事件列 = 1，含無成交日）；原始價、不設期限。
    D37-1：還沒填息就遇到之後的股本變動（權、權息但 k 不是 c；減資、面額變更、上櫃反推），停在那一列：x = [日期, 原因]。
    """
    stop = {e["i"]: "配股" if e.get("k") == "s" else {"權": "除權", "權息": "除權息", "減": "減資", "面": "面額變更", "調": "股本變動"}[e["t"]]
            for e in ev if e["t"] in ("減", "面", "調") or (e["t"] in ("權", "權息") and e.get("k") != "c")}
    out = []
    for e in ev:
        if not (e["t"] in ("息", "權息") or (e["t"] == "權" and e.get("k") in ("s", "sc"))):
            continue
        i, p = e["i"], e["p"]
        o = next((x for x in official if bisect_left(d_, x["d"]) == i and (x["t"], x["p"], x["r"]) == (e["t"], p, e["r"])), {})
        total, cash, stock = o.get("a") or (None,) * 3
        # c 現金股利、s 每仟股配股（有才輸出）；a 權值+息值只在沒有現金股利時輸出（上市權、權息的 title 用）
        row = {"d": e["d"], "t": e["t"], **({"k": e["k"]} if "k" in e else {}), **({"c": cash} if cash is not None else {}),
               **({"s": stock} if stock else {}), **({"a": total} if cash is None and total is not None else {}), "p": p}
        out.append(row)
        if e["t"] == "權":
            continue
        for j in range(i, len(d_)):
            if j > i and j in stop:
                row["x"] = [str(d_[j]), stop[j]]
                break
            if c[j] is not None and float(c[j]) >= p:
                row.update(f=str(d_[j]), n=j - i + 1)
                break
    return out


def ex_today(ev, dv, today):
    """第 156 輪 F156-2（R904）：資料日當天除權息 → [類型, 每股現金]，不是 → None。現金同近一年股利卡取到小數 4 位；只有除權是 0，官方表沒有拆開現金是 None。減資、面額變更不算。"""
    e = next((e for e in ev if e["d"] == str(today) and e["t"] in ("息", "權", "權息")), None)
    c = next((r.get("c") for r in dv if r["d"] == str(today)), None)
    return e and ["增" if e["t"] == "權" and e.get("k") == "c" else e["t"], 0 if e["t"] == "權" else c if c is None else round(c + 1e-9, 4)]


def div_screen(dv, today):
    """
    第 35 輪 F35-1：screen.json 的股利欄。dv = dividends() 的結果（舊到新）；today = 資料日。
    只看近 365 天（第 141 輪 R718：去年同一天不算，季配才不會算成 5 次）的「息」「權息」，純配股的「權」不算：
    dvd 最近一次除息日、dvp 除息前收盤、dvn 填息天數（未填、中斷 = None）、dvx 中斷原因、dvk 次數。
    """
    y = [r for r in dv if r["t"] != "權" and (today - date.fromisoformat(r["d"])).days < 365]
    r = y[-1] if y else {}
    return {"dvd": r.get("d"), "dvp": r.get("p"), "dvn": r.get("n"), "dvx": (r.get("x") or [None, None])[1], "dvk": len(y)}


def dv_cash(dv, today):
    """近一年（365 天，不含去年同一天）的現金股利列，去年同一季不重複算；同 stock.js dvYear 的 c（第 257、258、273 輪；第 274 輪 QA273-1（R1404）：dy_year、div_over 共用）。"""
    m = [r for r in dv if r["t"] != "權"]
    day = lambda r: date.fromisoformat(r["d"])
    k = lambda y: sum(day(r).year == y for r in m)
    only = 0 < k(today.year) >= k(today.year - 1)                  # 今年的次數已達去年，去年較早的不算
    gap = lambda r: (day(m[-1]) - day(r)).days
    return [r for r in m if (today - day(r)).days < 365 and not (only and day(r).year < today.year and gap(r) >= 200
                                                                 or day(r).year < day(m[-1]).year and gap(r) >= 345)]


def dy_year(dv, official, ev, close, dy, listed, today):
    """
    第 152 輪 B148-4（R853、R854）：近 365 天現金股利 ÷ 收盤 %（同 stock.js dvSumHTML），和官方殖利率 dy 差 0.3 個百分點以上、而且差 15% 以上才輸出，其餘 None。
    比不出來的不輸出：近一年有配股、減資、面額變更、現增，官方表沒有拆開現金，上市（櫃）未滿一年。
    差距可能只是次數造成的也不輸出：比前一年多次而較高（剛改成一年多次，會加到兩個年度的股利）、比前一年少次而較低（可能還沒發完）。
    """
    n = lambda d: (today - (d if isinstance(d, date) else date.fromisoformat(d))).days
    y = [r.get("c") for r in dv_cash(dv, today)]
    if not (y and close and dy is not None and listed) or None in y or n(listed) < 365 or any(e["t"] != "息" and n(e["d"]) <= 365 for e in ev):
        return None
    r = round(sum(round(c + 1e-9, 4) for c in y) / close * 100, 2)
    more = len(y) - sum(e["t"] in ("息", "權息") and 365 <= n(e["d"]) < 730 for e in official)
    return r if abs(r - dy) >= max(0.3, 0.15 * dy) and more * (r - dy) <= 0 else None


def amount_by_market(rows):
    """F9-1：rows = [(日期, 市場, 單位, 買賣差額)] → {"TWSE": {日期: {單位: 差額}}, "TPEx": {…}}；insti_official 只用 TWSE。"""
    out = {"TWSE": defaultdict(dict), "TPEx": defaultdict(dict)}
    for d, m, unit, net in rows:
        out[m][d][unit] = net
    return out


def _insti_official(amount):
    """A2：amount = {日期: {單位: 買賣差額(元)}}；有「合計」的最後一天為資料日。外資 = 外資及陸資（外資自營商已含在自營商）。"""
    days = [d for d in sorted(amount) if amount[d].get("total") is not None]
    if not days:
        return None
    yi = lambda v: round((v or 0) / YI, 1)
    a, recent = amount[days[-1]], days[-INSTI_DAYS:]
    foreign = [amount[d].get("foreign") or 0 for d in days]
    return {"date": str(days[-1]), "foreign": yi(a.get("foreign")), "trust": yi(a.get("trust")),
            "dealer": yi((a.get("dealer_self") or 0) + (a.get("dealer_hedge") or 0)), "total": yi(a["total"]),
            "d": [str(d) for d in recent], "f": [yi(v) for v in foreign[-INSTI_DAYS:]],
            "t": [yi(amount[d]["total"]) for d in recent], "fs": streak(foreign)}


# ─── 估值的一年位置（第 9 輪 F9-4，A10＋B7）────────────────────
def position(series, today):
    """位置 % = series 中 ≤ today 的筆數 ÷ 筆數 × 100（series 含 today 當天）；series 空或 today 為 None → None。"""
    if today is None or not series:
        return None
    return sum(v <= today for v in series) / len(series) * 100


def market_valuation(rows, days):
    """
    A10：rows = [(日期, 市場, 本益比, 淨值比, 殖利率)]（float 或 None）；days = 窗口日期（舊到新）。
    每天、分市場取中位數：本益比、淨值比只計入 > 0，殖利率計入非 null（含 0）。
    回傳 {市場: {d, from, days, n, pe, pb, dy, s, sf}}；pe／pb／dy = {v 中位數, p 位置 %（1 位）, lo, hi}；
    s = 最近 VAL_SPARK 天本益比中位數，sf = s 的第一天。
    """
    per = defaultdict(lambda: defaultdict(lambda: ([], [], [])))
    window = set(days)
    for d, m, pe, pb, dy in rows:
        if d not in window:
            continue
        b = per[m][d]
        if pe is not None and pe > 0:
            b[0].append(pe)
        if pb is not None and pb > 0:
            b[1].append(pb)
        if dy is not None:
            b[2].append(dy)
    out = {}
    for m, by_day in per.items():
        ds = [d for d in days if by_day.get(d) and by_day[d][0]]
        if not ds:
            continue
        r = {"d": str(ds[-1]), "from": str(ds[0]), "days": len(ds), "n": len(by_day[ds[-1]][0])}
        for i, k in enumerate(("pe", "pb", "dy")):
            s = [statistics.median(by_day[d][i]) for d in ds if by_day[d][i]]
            v = statistics.median(by_day[ds[-1]][i]) if by_day[ds[-1]][i] else None
            r[k] = None if v is None else {"v": round(v, 2), "p": round(position(s, v), 1), "lo": round(min(s), 2), "hi": round(max(s), 2)}
        r["s"], r["sf"] = [round(statistics.median(by_day[d][0]), 2) for d in ds[-VAL_SPARK:]], str(ds[-VAL_SPARK:][0])
        out[m] = r
    return out


def market_wpe(rows, days):
    """
    第 12 輪 A10-延伸：市值加權本益比 = Σ 市值 ÷ Σ（市值 ÷ 本益比），只計本益比 > 0、有市值（收盤 × 當天股數）的股票。
    rows = [(日期, 市場, 代號, 本益比, 市值)]（float 或 None）；days = 窗口日期（舊到新，同 market_valuation）。
    回傳 {市場: {v, p 位置 %（1 位）, lo, hi, cov 計入市值占比 %（1 位）, t: [最大市值代號, 占計入市值 %（1 位）]}}；某市場沒有資料 → 不輸出。
    """
    per = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0, None]))    # 全部市值、計入市值、Σ 市值÷本益比、(最大市值, 代號)
    window = set(days)
    for d, m, code, pe, cap in rows:
        if d not in window or not cap or cap <= 0:
            continue
        b = per[m][d]
        b[0] += cap
        if pe is not None and pe > 0:
            b[1] += cap
            b[2] += cap / pe
            if b[3] is None or cap > b[3][0]:
                b[3] = (cap, code)
    out = {}
    for m, by_day in per.items():
        ds = [d for d in days if by_day.get(d) and by_day[d][2] > 0]
        if not ds:
            continue
        s = [by_day[d][1] / by_day[d][2] for d in ds]
        b = by_day[ds[-1]]
        out[m] = {"v": round(s[-1], 2), "p": round(position(s, s[-1]), 1), "lo": round(min(s), 2), "hi": round(max(s), 2),
                  "cov": round(b[1] / b[0] * 100, 1), "t": [b[3][1], round(b[3][0] / b[1] * 100, 1)]}
    return out


def stock_valuation(series, today):
    """
    B7：series = {"pe"|"pb"|"dy": [窗口內 > 0 的值]}；today = {"pe", "pb", "dy": 窗口最後一天的值（可為 None）}。
    今天值 None 或 ≤ 0（虧損、無股利）或有效天數 < VAL_MIN → 不輸出該欄。回傳 {欄: [位置 %（整數）, lo, hi]}；全部不輸出 → None。
    """
    out = {}
    for k in ("pe", "pb", "dy"):
        s, v = series.get(k, []), today.get(k)
        if v is None or v <= 0 or len(s) < VAL_MIN:
            continue
        out[k] = [round(position(s, v)), round(min(s), 2), round(max(s), 2)]
    return out or None


def band_series(rows, mul=None):
    """
    第 37 輪 F37-1：河流圖。rows = [(日期, 原始收盤, 本益比, 淨值比)]（float 或 None，不必排序），窗口內一檔股票。
    每個指標：s = 階梯 [[起日, 收盤 ÷ 官方值（4 位有效數字）| None]]，官方值空或 ≤ 0 → None 段（虧損）；
    收盤空（無成交）沿用前一段；和這一段的值相差超過 max(BAND_TOL[0], BAND_TOL[1] ÷ 官方值) 才開新段。
    k = 官方值 > 0 的 BAND_PCT 百分位（最近序位法：由小到大第 ceil(P × n ÷ 100) 個）；n = 有效天數。
    有效天數 < VAL_MIN 或段數 > BAND_SEG_MAX → 不輸出該指標；都沒有 → None。
    mul = {"pe"|"pb": {日期: 倍數}}（第 136 輪）：那些天的官方值要乘的倍數；分段的容差看原本的官方值（換算會放大 2 位小數的進位差，看換算後的值會多出假的跳動）。
    """
    out, rows, mul = {}, sorted(rows, key=lambda r: r[0]), mul or {}
    for j, k in ((2, "pe"), (3, "pb")):
        g = mul.get(k, {})
        a, s = sorted(round(r[j] * g[r[0]], 2) if r[0] in g else r[j] for r in rows if r[j] is not None and r[j] > 0), []
        for r in rows:
            c, v = r[1] and r[1] / g.get(r[0], 1), r[j]
            if v is None or v <= 0:
                if not s or s[-1][1] is not None:
                    s.append([str(r[0]), None])
            elif c is not None and (not s or s[-1][1] is None or abs(c / v / s[-1][1] - 1) > max(BAND_TOL[0], BAND_TOL[1] / v)):
                s.append([str(r[0]), float(f"{c / v:.4g}")])
        if len(a) >= VAL_MIN and len(s) <= BAND_SEG_MAX:
            out[k] = {"s": s, "k": [a[-(-p * len(a) // 100) - 1] for p in BAND_PCT], "n": len(a)}
    return out or None


def unit_gaps(rows, ev, least=UNIT_MIN):
    """
    第 131 輪 F130-3（R640～R642）：股本變動前後，官方每股盈餘、每股淨值和股價不是同一個單位的日期。rows 同 band_series（舊到新），ev = _price_events 的事件。
    官方換算日 x = 收盤 ÷ 官方值跳動的那一天；除權、除權息是變動那一季結束後第一次跳動（換用含新股的財報）；
    減資、面額變更、上櫃反推是跳動幅度最接近股數倍數的那一天（可能早於變動日），本益比跳動常混著獲利變化，倍數不大（2.7 倍以內）或不夠接近時用淨值比的那一天。
    還沒等到換算 → 到最後一天；過了期限還看不出換算日 → 不列（不猜）。回傳 {"pe"|"pb": [(起日含, 迄日不含)]}；換算日 = 變動日的不列。
    """
    def steps(j):
        s = [(r[0], r[1] / r[j], r[j]) for r in rows if r[1] is not None and r[j] is not None and r[j] > 0]
        return [(b[0], log(b[1] / a[1])) for a, b in zip(s, s[1:]) if abs(b[1] / a[1] - 1) > max(BAND_TOL[0], BAND_TOL[1] / b[2])]
    out = {"pe": [], "pb": []}
    for e in ev:
        if e["t"] not in CAP_TYPES or abs(e["r"] - e["p"]) < least * e["p"]:
            continue
        d0, m = date.fromisoformat(e["d"]), log(e["r"] / e["p"])
        nq = date(d0.year + d0.month // 10, (d0.month + 2) // 3 * 3 % 12 + 1, 1)      # 下一季第一天
        lo, hi = nq if e["t"] in ("權", "權息") else d0 - timedelta(days=90), nq + timedelta(days=UNIT_DUE)
        pe, pb = ([s for s in steps(j) if lo <= s[0] <= hi] for j in (2, 3))
        wait = date.max if rows[-1][0] <= hi and (lo == nq or d0 > rows[0][0]) else None     # 還沒等到換算
        if lo == nq:
            x = y = min((s[0] for s in pe + pb), default=wait)
        elif d0 <= rows[0][0] and e["t"] == "調":       # 上櫃當天就換算，窗口裡看不到那一天
            continue
        else:
            near = lambda s: min(s, key=lambda q: abs(q[1] - m), default=(None, 0))
            x, y = near(pe), near(pb)
            y = y[0] if abs(y[1] - m) < abs(y[1]) else wait
            x = x[0] if abs(m) > 1 and abs(x[1] - m) < abs(m) / 2 else y     # 第 134 輪：倍數不大時，獲利變化可能剛好接近股數倍數（5381），一律用淨值比的那一天
        for k, z in (("pe", x), ("pb", y)):
            if z and z != d0:
                out[k].append((min(z, d0), max(z, d0)))
    return out


def unit_factor(e, b, jumps):
    """
    第 136 輪 F134-1（R684、R685）：把還沒換算的官方值換成目前單位的倍數 = 變動日到換算日 b 之間，官方每天公布的發行股數最大的單日增加倍數（新股上市或面額變更那一天）。jumps = [(日期, 當天股數 ÷ 前一天股數)]。
    只有配股、面額變更可靠：純現金增資、減資、還沒換算、倍數超過參考價變動（多半混著現金增資）、同期股數還有其他大變動 → None（照舊不列入）。
    """
    x = [r for d, r in jumps if e["d"] <= str(d) and d <= b]
    m = max(x, default=0)
    ok = b != date.max and e.get("k") != "c" and 1 + UNIT_TOL < m <= e["p"] / e["r"] * (1 + UNIT_TOL) and abs(prod(x) / m - 1) <= UNIT_TOL
    return m if ok else None


def unit_season(e, m, bal):
    """第 137 輪 F136-1（R690）：變動那一季的季底股數（權益 ÷ 每股淨值）比上一季增加，而且增加的倍數比較接近 m（不是沒變）→ 官方在那一季財報換算。財報到下一季才計入新股（2528）、或前一季就計入（5547）、沒有資料 → False。"""
    y, q = int(e["d"][:4]), (int(e["d"][5:7]) + 2) // 3
    a, b = (float(bs_equity(r)) / float(r[4]) if r and r[4] and bs_equity(r) else 0 for r in (bal.get((y, q - 1) if q > 1 else (y - 1, 4)), bal.get((y, q))))
    return a > 0 and abs(b / a - m) < abs(b / a - 1)


def unit_late(rows, ev):
    """第 280 輪 QA279-1（R1412）：本益比或淨值比到最後一天還沒換算（參考價變動 10% 以上，同 _cap_event）。"""
    return bool(rows) and any(b == date.max for g in unit_gaps(sorted(rows, key=lambda r: r[0]), ev, UNIT_LOW).values() for _, b in g)


def unit_wait(ev, jumps, bal, issued):
    """第 145 輪 F145-22（R760）：官方本益比、淨值比還沒反映配股 → 除權日，其他 None。條件：最近一次純配股讓參考價少 10% 以上、發行股數已增加 10% 以上，
    而且目前發行股數 ÷ 最近一季的季底股數（權益 ÷ 每股淨值）仍等於那個倍數（季報沒有把新股算進去；2528）。只供網站加說明，不改數字。"""
    e, r = next((e for e in reversed(ev) if e.get("k") == "s" and e["p"] - e["r"] >= UNIT_LOW * e["p"]), None), bal and bal[max(bal)]
    if not (e and issued and r and r[4] and bs_equity(r)):
        return None
    m = max((x for d, x in jumps if str(d) >= e["d"]), default=1)
    return e["d"] if m >= 1 + UNIT_LOW and abs(issued * float(r[4]) / float(bs_equity(r)) / 1000 / m - 1) <= UNIT_TOL else None


def unit_valuation(rows, ev, val, band, jumps=(), bal=None):
    """第 131 輪 F130-3（R643、R644）：unit_gaps 的日子不列入一年位置、範圍與河流圖（那一段的線斷開）；最後一天還沒換算 → 該指標不輸出。
    第 136 輪 F134-1：有可靠倍數（unit_factor）的那一段改成換算後列入，vu 那一筆多第 4 個值 = 倍數。
    第 137 輪 F136-1：參考價變動 10%～15% 的，倍數可靠而且季底股數（bal，同 _load_balance 的一檔）對得上才換算，其他照舊列入（不列入 vu）。
    回傳 (val, band, vu)，vu = {"pe"|"pb": [[起日, 迄日（都含）, 天數]]}；沒有不列入的日子 → val、band 原樣、vu 是空的。"""
    rows, vu, bad = sorted(rows, key=lambda r: r[0]), {}, {"pe": set(), "pb": set()}
    mul = {"pe": {}, "pb": {}}
    for (k, gaps), j in zip(unit_gaps(rows, ev, UNIT_LOW).items(), (2, 3)):
        for a, b in gaps:
            if x := [r[0] for r in rows if a <= r[0] < b and r[j] is not None and r[j] > 0]:
                e = next(e for e in ev if e["t"] in CAP_TYPES and e["d"] in (str(a), str(b)))
                m = unit_factor(e, b, jumps)
                if abs(e["r"] - e["p"]) < UNIT_MIN * e["p"] and not (m and unit_season(e, m, bal or {})):
                    continue
                vu.setdefault(k, []).append([str(x[0]), str(x[-1]), len(x)] + ([round(m, 3)] if m else []))
                if m:
                    mul[k].update((d, m if str(d) >= e["d"] else 1 / m) for d in x)
                else:
                    bad[k].update(x)
    if not vu:
        return val, band, vu
    raw = [(d, c, None if d in bad["pe"] else pe, None if d in bad["pb"] else pb) for d, c, pe, pb in rows]
    unit = lambda k, d, v: None if d in bad[k] else round(v * mul[k][d], 2) if d in mul[k] else v
    rows = [(d, c, unit("pe", d, pe), unit("pb", d, pb)) for d, c, pe, pb in rows]
    if val:
        s = {k: [r[j] for r in rows if r[j] is not None and r[j] > 0] for k, j in (("pe", 2), ("pb", 3))}
        val = {**(stock_valuation(s, dict(zip(("pe", "pb"), rows[-1][2:]))) or {}), **{k: v for k, v in val.items() if k == "dy"}}
    return val, {k: v for k, v in (band_series(raw, mul) or {}).items() if rows[-1][0] not in bad[k]}, vu


def _load_valuation(cur, shares=None):
    """
    讀窗口內的 stock_fundamentals（約 47 萬列）→ (市場估值, {代號: 個股估值}, 窗口最後一天, {代號: 河流圖}, {代號: 每天的收盤與官方值})。
    第 12 輪：同一個查詢多讀當天收盤，乘 shares（{代號: 目前股數}）得市值，市場估值加 wpe（市值加權本益比）。
    第 37 輪：同一個查詢的收盤、本益比、淨值比 → band_series。
    第 300 輪 A300-1（R1445）：市值改用當天的股數 = 目前股數 × 當天發行股數 ÷ 最近一天發行股數，面額變更、配股前的市值才不會放大；沒有發行股數的照舊。
    """
    days = [r[0] for r in cur.execute(f"SELECT DISTINCT TOP {VAL_DAYS} trade_date FROM stock_fundamentals ORDER BY trade_date DESC")][::-1]
    if not days:
        return None, {}, None, {}, {}
    f = lambda x: None if x is None else float(x)
    mrows, wrows, series, today = [], [], defaultdict(lambda: {"pe": [], "pb": [], "dy": []}), {}
    last = {}                                             # {代號: (最近有發行股數的日期, 發行股數)}
    brows = defaultdict(list)
    shares = shares or {}
    for d, m, code, pe, pb, dy, close, issued in cur.execute("""
        SELECT f.trade_date, s.market_type, s.stock_code, f.pe_ratio, f.pb_ratio, f.dividend_yield, p.close_price, h.issued
        FROM stock_fundamentals f JOIN stocks s ON s.stock_id = f.stock_id
        LEFT JOIN daily_prices p ON p.stock_id = f.stock_id AND p.trade_date = f.trade_date
        LEFT JOIN foreign_holdings h ON h.stock_id = f.stock_id AND h.trade_date = f.trade_date
        WHERE f.trade_date BETWEEN ? AND ?""", days[0], days[-1]):
        pe, pb, dy = f(pe), f(pb), f(dy)
        mrows.append((d, m, pe, pb, dy))
        if close is not None and shares.get(code):
            wrows.append((d, m, code, pe, float(close) * shares[code], issued))
        if issued and (code not in last or d > last[code][0]):
            last[code] = (d, issued)
        for k, v in (("pe", pe), ("pb", pb), ("dy", dy)):
            if v is not None and v > 0:
                series[code][k].append(v)
        if d == days[-1]:
            today[code] = {"pe": pe, "pb": pb, "dy": dy}
        brows[code].append((d, f(close), pe, pb))
    mv = market_valuation(mrows, days)
    wrows = [(*r, cap * n / last[r[2]][1] if n else cap) for *r, cap, n in wrows]
    for m, w in market_wpe(wrows, days).items():          # 第 12 輪
        if m in mv:
            mv[m]["wpe"] = w
    return (mv or None, {c: stock_valuation(series[c], today.get(c, {})) for c in series}, days[-1],
            {c: band_series(r) for c, r in brows.items()}, brows)


# ─── 融資融券（B2＋A4）與 ETF（E1）────────────────────────
def usage(balance, limit):
    """融資（券）使用率 %：餘額 ÷ 限額，截斷到小數 2 位（與櫃買官方欄位一致）；限額 0 或空 → None。"""
    return balance * 10000 // limit / 100 if limit and balance is not None else None


def short_ratio(short, margin):
    """券資比 %：融券餘額 ÷ 融資餘額，四捨五入到小數 2 位；融資 0 → None。"""
    return round(short / margin * 100, 2) if margin else None


def last_close(series, day):
    """series：[(日期, 收盤)] 舊到新；回傳日期 ≤ day 的最後一個非空收盤（當日無成交用最近收盤）；沒有 → None。"""
    return next((float(c) for d, c in reversed(series) if d <= day and c is not None), None)


def maint_ratio(items, official_lots, amount_k):
    """
    大盤融資維持率（自算）= Σ(融資張數 × 1,000 × 收盤) ÷ (官方融資金額仟元 × 1,000) × 100。
    items：[(融資張數, 收盤或 None)]，股票＋ETF。涵蓋率 = 有收盤的張數 ÷ 官方融資張數（%）。
    回傳 (維持率, 涵蓋率)，各取小數 2 位；涵蓋率 < COVER_MIN 或沒有金額 → 維持率 None。
    """
    covered = sum(n for n, c in items if c is not None)
    cov = round(covered / official_lots * 100, 2) if official_lots else 0.0
    if not amount_k or cov < COVER_MIN:
        return None, cov
    return round(sum(n * c for n, c in items if c is not None) / amount_k * 100, 2), cov


def stock_margin(rows: dict, mdate, d5, conv=()):
    """
    個股 JSON 的 margin。rows：{日期: (融資前日, 融資餘額, 融資限額, 融券前日, 融券餘額, 註記)}；
    mdate：該市場最新融資融券日；d5：往前第 5 個融資融券日（不足 6 天為 None）。該股當天沒有列 → None（無信用交易）。
    conv：margin_conv 的換算紀錄；m5 以換算後的 5 日前餘額計算（第 9 輪 P23，與 screen_margin 相同）。
    """
    r = rows.get(mdate)
    if r is None:
        return None
    mp, mb, ml, sp, sb, nt = r
    old = rows.get(d5) if d5 else None
    out = {"d": str(mdate), "mb": mb, "m1": mb - mp, "m5": round(mb - old[1] * conv_k(conv, d5)) if old else None,
           "sb": sb, "s1": sb - sp, "sr": short_ratio(sb, mb), "mu": usage(mb, ml)}
    if nt:
        out["nt"] = nt
    return out


def margin_conv(rows, ev):
    """
    融資融券的官方換算（面額變更、減資等）。rows：{日期: (融資前日, 融資餘額, 限額, 融券前日, 融券餘額, 註記)}（該股全部日期）；
    ev：_price_events 的事件。股本事件（CAP_TYPES；除權、除權息另要參考價變動 ≥ 10%）生效後第一個融資融券日 d：
    k = d 的融資前日餘額 ÷ 前一個融資融券日的融資餘額（融資為 0 改用融券）；|k − 1| ≥ CONV_MIN 才算換算。
    回傳 [{"d", "k"（4 位）, "t"}]（舊到新）；d 之前的餘額乘上 k 即與 d 之後同一單位。
    """
    ds, out = sorted(rows), []
    for e in ev:
        # 第 184 輪 U184-A3（R1096）：減資、面額變更不看參考價幅度（股價接近 10 元又退還現金時，股數變少但參考價幾乎不動）
        if e["t"] not in CAP_TYPES or e["t"] in ("權", "權息") and abs(e["r"] / e["p"] - 1) < 0.1:
            continue
        j = next((i for i, d in enumerate(ds) if str(d) >= e["d"]), None)
        if not j:                                   # 找不到，或事件在第一筆融資融券之前
            continue
        cur, prev = rows[ds[j]], rows[ds[j - 1]]
        k = cur[0] / prev[1] if prev[1] else cur[3] / prev[4] if prev[4] else None
        if k is not None and abs(k - 1) >= CONV_MIN:
            out.append({"d": str(ds[j]), "k": round(k, 4), "t": e["t"]})
    return out


def conv_k(conv, day):
    """day 的餘額換算到最新單位要乘上的係數 = day 之後所有換算的 k 相乘。"""
    k = 1.0
    for c in conv:
        if c["d"] > str(day):
            k *= c["k"]
    return k


def screen_margin(rows, mdate, d5, conv, market):
    """C3／F8-3 的融資融券欄位（張、%）；5 日增減以換算後的 5 日前餘額計算。該市場沒有資料或該股不在清單 → 全部 None。"""
    r = stock_margin(rows, mdate, d5, conv) if mdate else None
    if r is None:
        return dict.fromkeys(("mb", "m1", "m5", "sb", "s1", "s5", "sr", "mu", "mnt"))
    old = rows.get(d5) if d5 else None
    k = conv_k(conv, d5) if old else 1.0
    return {"mb": r["mb"], "m1": r["m1"], "m5": r["m5"],
            "sb": r["sb"], "s1": r["s1"], "s5": round(r["sb"] - old[4] * k) if old else None,
            "sr": r["sr"], "mu": r["mu"], "mnt": (r.get("nt") or None) if market == "TWSE" else re.sub("[^OX]", "", r.get("nt") or "") or None}   # 第 188 輪 B188-3（R1111）：上櫃只取 O、X（全部歷史核對過，次一交易日都沒有融資買入、新的融券），其他字元不解讀


def margin_series(d_, rows, conv, srows=None):
    """
    個股 JSON 的 mg：與 prices.d 對齊的官方原始餘額（張），沒有資料的日期 null；k = 換算紀錄（沒有就不放）。該股沒有任何融資融券列 → None。
    第 11 輪 B14：srows（借券 {日期: (前日, 餘額, 限額, 備註)}，股）有資料時加 lb = 借券賣出餘額（張）；只有借券、沒有融資融券的股票不畫圖。
    """
    if not rows:
        return None
    mg = {"mb": [rows[d][1] if d in rows else None for d in d_], "sb": [rows[d][4] if d in rows else None for d in d_]}
    if srows:
        mg["lb"] = [lots(srows[d][1]) if d in srows else None for d in d_]
    if conv:
        mg["k"] = conv
    return mg


# ─── 市值、週轉率（第 12 輪 B11；目前股數）────────────────────
def unit_shares(n, rows, ev, held=None):
    """
    第 142 輪 F142-2（R720、R721）：和股價同一種單位的股數。n = 公司資料的股數，rows = 一檔的日線（舊到新，最後一欄是官方每日發行股數），ev = 官方事件。
    兩者差 SHARE_GAP 倍以上 → 用最後一根日線那天的發行股數：面額變更還沒換發（7734）、存託憑證（公司資料是母公司的總股數）；換發那天股價與發行股數一起變，自動接上。
    大比例配股除權後、新股上市前，發行股數還是舊的（6669），照舊用 n；沒有發行股數 → n。
    第 145 輪 F145-7（R756、R757）：集保庫存合計 held 和 n 相差 10% 以內 → n 是對的（大量私募、現金增資，官方每日股數還沒更新），不換；
    最後一天沒有發行股數、而且之後股價已經差到 SHARE_GAP 倍（換發當天剛好缺）→ n，不拿前一天的舊股數乘新股價。
    第 204 輪 A204-1（R1186）：最近一天有的發行股數比 n 多 5% 以上、又和集保庫存相差 0.5% 以內 → 用發行股數：剛掛牌的公司，承銷新股還沒計入公司資料（8058）。
    """
    x = [(str(r[0]), r[-1]) for r in rows if r[-1]]
    if x and held and 1.05 < x[-1][1] / n < SHARE_GAP and abs(x[-1][1] / held - 1) <= 0.005:
        return x[-1][1]
    if not x or 1 / SHARE_GAP < n / x[-1][1] < SHARE_GAP or held and abs(held / n - 1) <= 0.1:
        return n
    if not rows[-1][-1]:
        a, b = (next((float(r[4]) for r in reversed(rows) if r[4] is not None and str(r[0]) <= d), 0) for d in (x[-1][0], str(rows[-1][0])))
        if a and not 1 / SHARE_GAP < a / b < SHARE_GAP:
            return n
    wait = any(e["t"] in ("權", "權息") and e["p"] >= SHARE_GAP * e["r"]
               and x[-1][1] < SHARE_GAP * next((k for d, k in reversed(x) if d < str(e["d"])), 0) for e in ev)
    return n if wait else x[-1][1]


def cap_turnover(close, volume, shares):
    """(市值 億元（1 位）, 週轉率 % = 成交股數 ÷ 股數 × 100（2 位）)；沒有股數 → (None, None)；沒有收盤 → 市值 None；成交量 None → 週轉率 None。"""
    if not shares:
        return None, None
    return (None if close is None else round(float(close) * shares / YI, 1),
            None if volume is None else round(volume / shares * 100, 2))


def bonus_wait(d_, iss, bonus):
    """
    第 270 輪 A270-1（R1389）：除權後、新股還沒上市的期間 [(除權日, 倍數（0 = 不能確定）, 迄日（不含）)]。股價在除權日就降下來，官方發行股數要等新股上市才增加。
    bonus = hold_bonus；上市 = 發行股數增加到配股的一半以上（不能確定的看 0.5%，配股 1% 的捨去後會差一點）；超過 CAP_DAYS 天還沒增加就不再算，避免一直留著。
    """
    k, out = [(str(d), x) for d, x in zip(d_, iss) if x], []
    for d, m, *_ in bonus:
        if pre := next((x for y, x in reversed(k) if y < d), None):
            need, last = pre * (1 + (m - 1) / 2 if m else 1.005), str(date.fromisoformat(d) + timedelta(days=CAP_DAYS + 1))
            out.append((d, m, min(next((y for y, x in k if y >= d and x >= need), last), last)))
    return out


def bonus_mult(bw, day):
    """那一天的市值要乘的倍數；沒有等待上市的配股、或倍數不能確定 → 1。"""
    return prod(m for a, m, b in bw if m and a <= day < b)


# ─── 借券賣出（第 11 輪 B14；資料庫存股，匯出一律換成張）────────────
def lots(shares):
    """股 → 張（四捨五入到整數，half-up；None 照傳）。"""
    return None if shares is None else int((shares + 500) // 1000) if shares >= 0 else -int((-shares + 500) // 1000)


def stock_sbl(rows: dict, sdate, d5, shares, short_lots, conv=()):
    """
    個股 JSON 的 sbl。rows：{日期: (前日餘額, 當日餘額, 限額, 備註)}（股）；sdate：該市場最新借券日；d5：往前第 5 個借券日。
    該股當天沒有列 → None。lb 餘額、l1／l5 增減（張；5 日前餘額依融資融券的官方換算 k 調整）；
    lp 占股本 %（2 位；shares 為 None 或 0 不輸出）；lx = 借券 ÷ 融券（1 位；融券 0 或沒有不輸出）。
    """
    r = rows.get(sdate) if sdate else None
    if r is None:
        return None
    prev, bal, _, nt = r
    old = rows.get(d5) if d5 else None
    out = {"d": str(sdate), "lb": lots(bal), "l1": lots(bal - prev),
           "l5": lots(bal - old[1] * conv_k(conv, d5)) if old else None}
    if shares:
        out["lp"] = round(bal / shares * 100, 2)
    if short_lots:
        out["lx"] = round(bal / (short_lots * 1000), 1)
    if nt:
        out["nt"] = nt
    return out


def market_sbl(sdates, rows_by_market):
    """latest.json 的 sbl.{市場}：股票（不含 ETF）借券賣出餘額合計與 1 日增減（張）。rows_by_market：{日期: [(前日, 餘額)]}。"""
    if not sdates:
        return None
    d = sdates[-1]
    R = rows_by_market.get(d, [])
    bal, prev = sum(r[1] for r in R), sum(r[0] for r in R)
    return {"d": str(d), "lb": lots(bal), "l1": lots(bal - prev), "n": len(R)}


def _load_etf_sbl(cur):
    """第 12 輪：ETF 借券，各市場最新借券日 → ({市場: 日期}, {代號: (前日餘額, 餘額)}（股）)。"""
    by_m = defaultdict(dict)
    for code, m, d, prev, bal in cur.execute("""
        SELECT e.etf_code, e.market_type, x.trade_date, x.sbl_prev, x.sbl_balance
        FROM etf_sbl x JOIN etfs e ON e.etf_id = x.etf_id
        WHERE x.trade_date = (SELECT MAX(y.trade_date) FROM etf_sbl y JOIN etfs z ON z.etf_id = y.etf_id
                              WHERE z.market_type = e.market_type)"""):
        by_m[m][code] = (d, prev, bal)
    dates = {m: next(iter(v.values()))[0] for m, v in by_m.items()}
    return dates, {c: (p, b) for v in by_m.values() for c, (_, p, b) in v.items()}, by_m


def _load_sbl(cur):
    """(各市場借券日期（舊到新，最近 6 天）, 各市場最新日的 [(前日, 餘額)], 個股 {代號: {日期: (前日, 餘額, 限額, 備註)}}（完整歷史）)。"""
    per_stock, by_m = defaultdict(dict), defaultdict(lambda: defaultdict(list))
    for code, m, d, prev, bal, lim, nt in cur.execute("""
        SELECT s.stock_code, s.market_type, x.trade_date, x.sbl_prev, x.sbl_balance, x.sbl_limit, x.note
        FROM sbl_trades x JOIN stocks s ON s.stock_id = x.stock_id"""):
        per_stock[code][d] = (prev, bal, lim, nt)
        by_m[m][d].append((prev, bal))
    sdates = {m: sorted(ds)[-6:] for m, ds in by_m.items()}
    return sdates, {m: {sdates[m][-1]: by_m[m][sdates[m][-1]]} for m in sdates}, per_stock


def _load_qfii(cur):
    """第 29 輪 F29-4：外資及陸資持股比率 {代號: {日期: %}}（官方值）。"""
    out = defaultdict(dict)
    for code, d, r in cur.execute("SELECT s.stock_code, x.trade_date, x.fh_ratio FROM foreign_holdings x JOIN stocks s ON s.stock_id = x.stock_id"):
        out[code][d] = float(r)
    return out


def market_margin(dates, official, stocks, etfs, close):
    """
    一個市場的融資融券區塊（latest.json 的 margin.TWSE／margin.TPEx）。
    dates：該市場有官方合計的日期（舊到新）；official：{日期: (資前, 資今, 券前, 券今, 金前, 金今)}；
    stocks、etfs：{日期: [(代號, 融資前日, 融資餘額, 融券前日, 融券餘額)]}；close(代號, 日期, 是否ETF) → 收盤或 None。
    頭條（mb、sb…）只用股票；etf 另計；維持率分子用股票＋ETF、分母用官方融資金額。
    """
    if not dates:
        return None
    d = dates[-1]
    pct = lambda a, b: round(a / b * 100, 2) if b else None
    total = lambda rows, i: sum(r[i] for r in rows)

    def ratio(day):
        items = [(r[2], close(r[0], day, False)) for r in stocks.get(day, [])] + \
                [(r[2], close(r[0], day, True)) for r in etfs.get(day, [])]
        return maint_ratio(items, official[day][1], official[day][5])

    S, E, o = stocks.get(d, []), etfs.get(d, []), official[d]
    mb, mp, sb, sp = total(S, 2), total(S, 1), total(S, 4), total(S, 3)
    mr, cov = ratio(d)
    recent = dates[-MARGIN_DAYS:]
    return {"d": str(d), "mb": mb, "m1": mb - mp, "mp": pct(mb - mp, mp), "sb": sb, "s1": sb - sp, "sp": pct(sb - sp, sp),
            "sr": short_ratio(sb, mb), "amt": round(o[5] / 1e5, 1), "amt1": round((o[5] - o[4]) / 1e5, 1),
            "mr": mr, "mr0": ratio(dates[-2])[0] if len(dates) > 1 else None, "cov": cov,
            "etf": {"mb": total(E, 2), "m1": total(E, 2) - total(E, 1), "sb": total(E, 4), "s1": total(E, 4) - total(E, 3)},
            "d20": [str(x) for x in recent], "m20": [total(stocks.get(x, []), 2) - total(stocks.get(x, []), 1) for x in recent]}


def margin_year(official, lots, px):
    """
    第 194 輪 A194-3（R1142）：一個市場的融資維持率、融資金額近一年位置（寫法同估值的一年位置）。
    official：{日期: (官方融資張數, 官方融資金額仟元)}（近 VAL_DAYS 天）；lots：{(是否ETF, 代號): {日期: 融資張數}}；px：{(是否ETF, 代號): [(日期, 收盤)]}（舊到新）。
    維持率的算法同 maint_ratio（當天沒有收盤用之前最後一次；涵蓋率不足的日子不算），改成逐檔往前補，一次算完全部日期。
    """
    days, items = sorted(official), defaultdict(list)
    for key, held in lots.items():
        ser, i, last = px.get(key, ()), 0, None
        for d in days:
            while i < len(ser) and ser[i][0] <= d:
                last, i = ser[i][1] if ser[i][1] is not None else last, i + 1
            if n := held.get(d):
                items[d].append((n, last and float(last)))
    mr = [v for d in days if (v := maint_ratio(items[d], *official[d])[0]) is not None]
    amt = [round(official[d][1] / 1e5, 1) for d in days]
    pos = lambda s: {"p": round(position(s, s[-1]), 1), "lo": min(s), "hi": max(s)}
    out = {"n": len(days), "f": str(days[0]), "amt": pos(amt)}
    if maint_ratio(items[days[-1]], *official[days[-1]])[0] is not None:
        out["mr"] = pos(mr)
    return out


def _load_margin(cur):
    """回傳 (各市場日期, 官方合計, 股票列, ETF 列, 個股 rows（完整歷史）)；沒有融資融券資料時日期為空。"""
    mdates = [r[0] for r in cur.execute("SELECT DISTINCT TOP 25 trade_date FROM margin_market ORDER BY trade_date DESC")][::-1]
    dates, official = defaultdict(list), defaultdict(dict)
    stocks, etfs = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    per_stock = defaultdict(dict)
    if not mdates:
        return dates, official, stocks, etfs, per_stock
    for d, m, *v in cur.execute("SELECT trade_date, market, margin_prev, margin_balance, short_prev, short_balance, "
                                "amount_prev, amount_balance FROM margin_market WHERE trade_date >= ? ORDER BY trade_date", mdates[0]):
        dates[m].append(d)
        official[m][d] = v
    for code, m, d, mp, mb, ml, sp, sb, nt in cur.execute("""
        SELECT s.stock_code, s.market_type, x.trade_date, x.margin_prev, x.margin_balance, x.margin_limit,
               x.short_prev, x.short_balance, x.note
        FROM margin_trades x JOIN stocks s ON s.stock_id = x.stock_id"""):     # 個股完整歷史（融資融券圖、換算）
        if d >= mdates[0]:                                                  # 市場彙總仍只用最近 25 天
            stocks[m][d].append((code, mp, mb, sp, sb))
        per_stock[code][d] = (mp, mb, ml, sp, sb, nt)
    for code, m, d, mp, mb, sp, sb in cur.execute("""
        SELECT e.etf_code, e.market_type, x.trade_date, x.margin_prev, x.margin_balance, x.short_prev, x.short_balance
        FROM etf_margin x JOIN etfs e ON e.etf_id = x.etf_id WHERE x.trade_date >= ?""", mdates[0]):
        etfs[m][d].append((code, mp, mb, sp, sb))
    return dates, official, stocks, etfs, per_stock


def _load_etfs(cur, since):
    """(ETF 收盤序列 {代號: [(日期, 收盤)]}（since 起）, 最新一天的 ETF 列 {市場: (日期, [列])})。"""
    px = defaultdict(list)
    for code, d, c in cur.execute("""
        SELECT e.etf_code, x.trade_date, x.close_price FROM etf_daily x JOIN etfs e ON e.etf_id = x.etf_id
        WHERE x.trade_date >= ? ORDER BY e.etf_code, x.trade_date""", since):
        px[code].append((d, c))
    latest = {}
    for code, name, m, d, c, ch, v, tv in cur.execute("""
        SELECT e.etf_code, e.etf_name, e.market_type, x.trade_date, x.close_price, x.change, x.volume, x.trade_value
        FROM etf_daily x JOIN etfs e ON e.etf_id = x.etf_id
        WHERE x.trade_date = (SELECT MAX(y.trade_date) FROM etf_daily y JOIN etfs z ON z.etf_id = y.etf_id
                              WHERE z.market_type = e.market_type)
        ORDER BY e.etf_code"""):
        latest.setdefault(m, (d, []))[1].append((code, name, c, ch, v, tv))
    return px, latest


def etf_block(latest, margin_rows, sbl_rows=None, div_rows=None):
    """
    latest.json 的 etfs。margin_rows：{代號: (融資前日, 融資餘額, 融券前日, 融券餘額)}（該市場最新融資融券日）。
    第 12 輪：sbl_rows：{代號: (借券前日餘額, 借券餘額)}（股，該市場最新借券日）→ lb、l1（張）。
    第 36 輪：div_rows：{代號: etf_div_row(...)} → dvd、dvn、dvx、dvc。
    """
    if not latest:
        return None
    rows = {}
    for m, (d, items) in latest.items():
        for code, name, c, ch, v, tv in items:
            r = {"n": name, "m": m, "c": _f(c), "ch": _f(ch), "p": _f(_pct(c, ch)) if c is not None else None,
                 "v": round((v or 0) / 1000), "tv": round((tv or 0) / YI, 2)}
            mg = margin_rows.get(code)
            if mg:
                r.update(mb=mg[1], m1=mg[1] - mg[0], sb=mg[3], s1=mg[3] - mg[2])
            sl = (sbl_rows or {}).get(code)
            if sl:
                r.update(lb=lots(sl[1]), l1=lots(sl[1] - sl[0]))
            r.update((div_rows or {}).get(code, {}))
            rows[code] = r
    return {"dates": {m: str(d) for m, (d, _) in latest.items()}, "rows": rows}


# ─── 第 15 輪 F15-2：ETF 個股頁（etfp/{代號}.json；原始價；第 36 輪起有官方除息 dv）──────
def _load_etf_hist(cur):
    """ETF 完整歷史：({代號: [(日期, 開, 高, 低, 收, 量（股）, 官方漲跌)]}, 融資融券 {代號: {日期: (資前, 資餘, 資限額, 券前, 券餘, 註記)}},
    借券 {代號: {日期: (前日, 餘額, 限額, 備註)}}（股）, {市場: 借券日期（舊到新）})。不改 _load_margin、_load_etf_sbl（市場合計、ETF 列表在用）。"""
    px, mg, sb, sd = defaultdict(list), defaultdict(dict), defaultdict(dict), defaultdict(set)
    for code, *r in cur.execute("""
        SELECT e.etf_code, x.trade_date, x.open_price, x.high_price, x.low_price, x.close_price, x.volume, x.change
        FROM etf_daily x JOIN etfs e ON e.etf_id = x.etf_id ORDER BY e.etf_code, x.trade_date"""):
        px[code].append(tuple(r))
    for code, d, *r in cur.execute("""
        SELECT e.etf_code, x.trade_date, x.margin_prev, x.margin_balance, x.margin_limit, x.short_prev, x.short_balance, x.note
        FROM etf_margin x JOIN etfs e ON e.etf_id = x.etf_id"""):
        mg[code][d] = tuple(r)
    for code, m, d, *r in cur.execute("""
        SELECT e.etf_code, e.market_type, x.trade_date, x.sbl_prev, x.sbl_balance, x.sbl_limit, x.note
        FROM etf_sbl x JOIN etfs e ON e.etf_id = x.etf_id"""):
        sb[code][d] = tuple(r)
        sd[m].add(d)
    return px, mg, sb, {m: sorted(v) for m, v in sd.items()}


def _load_etf_events(cur):
    """第 36 輪 F36-1：ETF 官方除息 {代號: [(除息日, 除息前收盤, 參考價, 每單位配息)]}（舊到新；第 24 輪起每晚收集存入）。"""
    out = defaultdict(list)
    for code, *r in cur.execute("""
        SELECT e.etf_code, x.event_date, x.prev_close, x.ref_price, x.div_cash
        FROM etf_events x JOIN etfs e ON e.etf_id = x.etf_id ORDER BY x.event_date"""):
        out[code].append(tuple(r))
    return out


def etf_dividends(d_, c, events, gx=()):
    """
    第 36 輪 F36-1：ETF 配息與填息（舊到新），格式同個股的 dv（t 一律「息」）：c 每單位配息、p 除息前收盤、r 參考價（K 線十字線用）。
    填息同 dividends()：除息日（第 1 天）起第一個原始收盤 ≥ p，f 填息日、n 第幾個交易日；除息日不在行情（停牌）只列不算。
    上市：填息前遇到不是官方除息日的推測調整日（gx，多為分割），停在那一列：x = [日期, "價格調整"]。上櫃沒有 gx，不判斷（D63-4）。
    """
    ex = {str(e[0]) for e in events}
    stop = {i for i, d in enumerate(d_) if str(d) in set(gx) - ex}
    out = []
    for d, p, r, cash in events:
        if d < d_[0]:
            continue                                            # 第 90 輪 D632：日線起點之前（回補的舊年度）只進歷年表 dvy（R443）
        row = {"d": str(d), "t": "息", "c": float(cash), "p": float(p), "r": float(r)}
        out.append(row)
        i = bisect_left(d_, d)
        if i == len(d_) or d_[i] != d:
            continue
        for j in range(i, len(d_)):
            if j in stop:
                row["x"] = [str(d_[j]), "價格調整"]
                break
            if c[j] is not None and float(c[j]) >= row["p"]:
                row.update(f=str(d_[j]), n=j - i + 1)
                break
    return out


def div_years(official):
    """
    第 90 輪 F87-8：歷年股利 [[年, 現金, 配股每千股, 次數(, 權值＋息值)]]（依除權息日年度，舊到新；沒有就是 []）。
    official = 一檔全部官方事件（含日線起點之前）；ETF 傳 t「息」、src「etf」、a = (None, 配息, None)。
    次數 = 息、權息筆數；現金 = 每筆四捨五入 4 位後合計，年內有現金 NULL 的（上市權息）→ None，第 5 欄 = 那些列的權值＋息值合計。
    配股 = 上櫃每仟股配股合計；上市權、權息且 k 為 s、sc → None（官方表沒有股數，畫面寫「有」）；沒有 = 0。只有現增、分類不明的權不列。
    """
    out = {}
    for e in official:
        t, (total, cash, stock), twse_s = e["t"], e["a"], e["src"] == "TWT49U" and e.get("k") in ("s", "sc") and e["a"][2] is None
        if not (t in ("息", "權息") or t == "權" and ((stock or 0) > 0 or twse_s)):
            continue
        r = out.setdefault(e["d"].year, [e["d"].year, 0, 0, 0, 0])
        if t != "權":
            r[3] += 1
            r[1], r[4] = (None, round(r[4] + (total or 0), 6)) if cash is None else (r[1] if r[1] is None else round(r[1] + round(cash + 1e-9, 4), 4), r[4])   # 第 145 輪 F145-8：1.90885 的浮點值略小，補回四捨五入
        r[2] = None if twse_s or r[2] is None else round(r[2] + (stock or 0), 2)
    return [out[y] if out[y][1] is None else out[y][:4] for y in sorted(out)]


def split_mult(p, r):
    """第 125 輪 F124-2（R607）：1 股（單位）變幾股 = 前收 ÷ 參考價；參考價有升降單位捨入，和整數（合併則是整數分之一）差 1% 以內就用整數。"""
    x = max(p / r, r / p)
    x = round(x) if abs(x / round(x) - 1) < 0.01 else x
    return x if p > r else 1 / x


def stock_splits(ev, official):
    """第 125 輪 F124-2（R606）：[(日期, 倍數, 1 = 推測)]。官方面額變更；上櫃沒有官方表，用 _price_events 反推的「調」中參考價 ÷ 前收 < SPLIT_LO 的（減資是往上調，不算）。"""
    return sorted([(e["d"], split_mult(e["p"], e["r"]), 0) for e in official if e["t"] == "面"] +
                  [(date.fromisoformat(e["d"]), split_mult(e["p"], e["r"]), 1) for e in ev if e["t"] == "調" and e["r"] / e["p"] < SPLIT_LO])


def hold_split(d_, h, l, sp, official, w0):
    """
    第 132 輪 F130-4（R650）：latest.json 的 sp = {代號: [界線, [日期, 倍數, 種類], …]}；w0 之後有分割、面額變更、大比例配股才有，否則 None。
    種類 0 官方面額變更、1 推測、2 配股（參考價 ÷ 前收 < SPLIT_LO；倍數 = 1 + 每千股配股 ÷ 1000，上市只有權值時用前收 ÷ 參考價）。
    界線 = 近一年最高價換成目前單位（只除以倍數，不扣股利；合併取最低價），網站用來判斷持股成本是不是變更前的。
    """
    sp = sorted(sp + [(e["d"], 1 + e["a"][2] / 1000 if e["a"][2] else e["p"] / e["r"], 2) for e in official
                      if e["k"] == "s" and e["r"] < SPLIT_LO * e["p"] and (e["a"][2] or e["t"] == "權")])
    sp = [x for x in sp if w0 < x[0] <= d_[-1]]
    n = lambda d: prod(m for s, m, _ in sp if d < s)
    up = prod(m for _, m, _ in sp) > 1
    px = [float(x) / n(d) for d, x in zip(d_, h if up else l) if x is not None and d >= w0]
    return [_f((max if up else min)(px)), *([str(d), round(m, 6), g] for d, m, g in sp)] if sp and px else None


def hold_cut(ev, jumps, w0):
    """
    第 171 輪 U169-A4（R1010～R1013）：latest.json 的 cr = {代號: [[恢復交易日, 倍數, 1 = 退還現金, 1 = 推測], …]}；w0 之後有減資才有，否則 None。jumps = 官方每日發行股數有變動的 [(日期, 倍數)]。
    倍數只在官方發行股數與參考價互相吻合時才寫：彌補虧損 參考價 = 前收 ÷ 倍數；退還現金 = （前收 − 10 ×（1 − 倍數））÷ 倍數（面額 10 元）。容差：上市 0.01 元、上櫃一個升降單位。
    混入註銷庫藏股、增資、可轉債轉換，發行股數還沒更新，或同時有兩種解釋的對不上，倍數寫 0（只提醒日期）。上櫃沒有官方減資表：沒有對上時，要參考價往上 3% 以上、而且發行股數有減少才算。
    """
    out = []
    for e in ev:
        d, p, r = date.fromisoformat(e["d"]), e["p"], e["r"]
        if d <= w0 or not (e["t"] == "減" or e["t"] == "調" and r >= SPLIT_LO * p):
            continue
        tol = (0.01 if e["t"] == "減" else float(next(t for limit, t in _TICKS if r < limit))) + 1e-9
        ks = [float(k) for x, k in jumps if abs((x - d).days) <= CUT_DAYS and k <= 1 - CUT_MIN]
        # 最後一項：前收接近 10 元時，退還現金的參考價幾乎不隨倍數變動，對上也不能證明倍數，誤差要在 1% 內
        ok = [(k, m) for k in ks for m, ref, g in ((0, p / k, p), (1, (p - 10 * (1 - k)) / k, p - 10)) if abs(ref - r) <= tol and tol * k <= 0.01 * abs(g)]
        if len(ok) == 1 or e["t"] == "減" or r > (1 + CUT_MIN) * p and ks:
            k, m = ok[0] if len(ok) == 1 else (0, 0)
            out.append([e["d"], round(k, 6), m, int(e["t"] == "調")])
    return out or None


def hold_bonus(d_, official, sp, w0):
    """
    第 198 輪 A198-1（R1162）：近一年的配股除權，和減資放在同一個 cr：[[除權日, 倍數（0 = 不能確定）, 0, 2], …]，由舊到新；沒有則 []。
    官方每千股配股是 0 的（現金股利加現金增資）不列；同時有現金增資、又沒有官方配股數的，第 4 格是 3（可能含配股，QA198-1）。
    倍數 = 1 + 官方每千股配股 ÷ 1,000；上市沒有每千股配股，只有除權（沒有現金股利、沒有現金增資）時用前收 ÷ 參考價；其餘寫 0，只提醒日期。
    3%（CUT_MIN）以下不列；不能確定的用前收 ÷ 參考價（含現金股利，只會偏大）判斷。sp（hold_split）已列的大比例配股不重複。只有現金增資的不列。
    除權日休市時用之後第一個交易日，和個股頁相同；最後一個交易日之後的不列。
    """
    seen, out = {x[0] for x in (sp or [])[1:]}, []
    for e in official:
        s, r = e["a"][2], e["p"] / e["r"]
        k = 1 + s / 1000 if s else r if e["t"] == "權" and e["k"] == "s" else 0
        if "s" in (e["k"] or "") and s != 0 and w0 < e["d"] <= d_[-1] and str(e["d"]) not in seen and (k or r) >= 1 + CUT_MIN:
            out.append([str(d_[bisect_left(d_, e["d"])]), round(k, 6), 0, 2 if s or e["k"] == "s" else 3])
    return sorted(out)


def etf_splits(code, P, gx, ex):
    """第 125 輪 F124-2（R606）：同 stock_splits。P = 個檔的 prices、gx = etf_gaps、ex = 官方除息日；日線起點之前的用 ETF_SPLITS，起點之後的只看推測，不會算兩次。"""
    out = [s for s in ETF_SPLITS.get(code, ()) if str(s[0]) < P["d"][0]]
    for g in gx:
        i = P["d"].index(g)
        p, r = _last_px(P["c"], i), round(P["c"][i] - (P["ch"][i] or 0), 2)
        if g not in ex and not SPLIT_LO <= r / p <= SPLIT_HI:
            out.append((date.fromisoformat(g), split_mult(p, r), 1))
    return out


def div_unit(official, sp):
    """
    第 125 輪 F124-2（R608）：分割、面額變更之前的股利換成目前的單位，蓋掉 dvy 的 y，並附 k = [[變更日, 倍數, 1 = 推測]]、
    o = [[除息日, 原金額(, 權值＋息值)]]。每次股利 ÷ 之後各次倍數的乘積；配股每千股是比例，不換算。沒有要換算的 → {}（輸出和原本相同）。
    """
    n = lambda e: prod(m for d, m, _ in sp if e["d"] < d)
    old = [e for e in official if e["t"] in ("息", "權息") and n(e) != 1]
    if not old:
        return {}
    y = div_years([{**e, "a": (*(x and x / n(e) for x in e["a"][:2]), e["a"][2])} for e in official])   # 1.71 ÷ 8 = 0.21375 的浮點值略小，div_years 會補回四捨五入（QA125-1、第 145 輪 F145-8）
    return {"y": y, "k": [[str(d), m, g] for d, m, g in sp if d > old[0]["d"]],
            "o": [[str(e["d"]), e["a"][1], *([e["a"][0]] if e["a"][1] is None else [])] for e in old]}


def div_run(dvy, ly):
    """
    第 92 輪 F92-1（R465）：screen.json 的 dvs = 連續有現金股利年數，同 stock.js dvyHTML 的 n。dvy = div_years 的結果、ly = 資料日年份；沒有 dvy → None。
    沒有事件的年份算 0 次；最後一年（資料日年份或更晚）0 次就從前一年往前數；次數 > 0 才算（上市權息算有，純配股不算）。
    """
    if not dvy:
        return None
    m = {r[0]: r[3] for r in dvy}
    k = [m.get(y, 0) for y in range(dvy[0][0], max(ly, dvy[-1][0]) + 1)]
    if not k[-1]:
        k.pop()
    n = 0
    while n < len(k) and k[-1 - n]:
        n += 1
    return n


def etf_div_row(dv, today):
    """第 36 輪 F36-3：ETF 列表的配息欄。最近一次同 div_screen；dvc = 近 365 天每單位配息合計（m = 之後分割的倍數，第 125 輪）、dvk = 次數（第 193 輪）。近 365 天沒有配息 → {}。"""
    y = [r["c"] / r.get("m", 1) for r in dv if (today - date.fromisoformat(r["d"])).days < 365]
    if not y:
        return {}
    s = div_screen(dv, today)
    return {"dvd": s["dvd"], "dvn": s["dvn"], "dvx": s["dvx"], "dvk": len(y), "dvc": round(sum(y), 6)}


def div_five(y, ly):
    """
    第 140 輪 F139-5（R709）：screen.json 的 dv5 = 近 5 個年度現金股利 [最少, 最多]。y = 個股 JSON 的 dvy.y（面額變更前已換算）、ly = 資料日年份。
    今年的次數不到去年（還沒發完、還沒除息）就從去年往前算；有一年沒有現金股利、或上市權息拆不出現金 → None。
    """
    m = {r[0]: r for r in y if r[3]}
    n = lambda k: m[k][3] if k in m else 0
    e = ly if n(ly) >= max(n(ly - 1), 1) else ly - 1
    w = [m[k][1] for k in range(e - 4, e + 1) if k in m]
    return [min(w), max(w)] if len(w) == 5 and None not in w and min(w) > 0 else None


def etf_div_mult(ev, sp, today):
    """
    第 140 輪 F139-4（R705～R707）：ETF 列表的 dvm = 近一年配息 ÷ 前三年平均每年配息。ev = [(除息日, 配息)]（舊到新）、sp 同 div_unit。
    一年 = 365 天，從最近一次除息往回算；留 20 天，除息日前後差幾天時同一季不會一年算到兩次或零次；離資料日超過 385 天的不算近一年（QA140-1：今年比去年晚幾天除息時，倍數不會先掉下來）。
    第一次配息在前三年之後 → None（未滿三年）；前三年都沒有配息 → {}。
    """
    ev = [(d, x / prod(m for s, m, _ in sp if d < s)) for d, x in ev if d <= today]
    k = lambda d: max(((ev[-1][0] - d).days + 20) // 365, int((today - d).days > 385))
    y = [sum(x for d, x in ev if k(d) == i) for i in range(4)]
    return {"dvm": None} if k(ev[0][0]) < 3 else {"dvm": round(y[0] * 3 / sum(y[1:]), 2)} if any(y[1:]) else {}


def etf_div_less(ev, sp, today):
    """
    第 190 輪 B190-2（R1116）：最近一次配息明顯變少 → {"dvl": [上次, 這次]}（目前單位）。ev、sp 同 etf_div_mult。
    這次 ≤ 上次 × 0.8，而且離上次不到 45 天（月配，第 231 輪 B231-1）、或去年同一季（前後差 20 天內）沒有配息、或這次也比去年同一季少（0050 上下半年本來就不同，不算）；離資料日超過 385 天的不寫。
    """
    ev = [(d, x / prod(m for s, m, _ in sp if d < s)) for d, x in ev if d <= today]
    if len(ev) < 2 or (today - ev[-1][0]).days > 385:
        return {}
    (c, a), (d, b) = ev[-2:]
    y = [x for e, x in ev[:-1] if abs((d - e).days - 365) <= 20]
    return {"dvl": [round(a, 4), round(b, 4)]} if b <= a * 0.8 and ((d - c).days <= 45 or not y or b < min(y)) else {}


def big_points(ix, prices, shares, twse, big="2330"):
    """
    第 190 輪 B190-3（R1117）：台積電占加權指數漲跌幾點（估算）= 股數 ×（今天 − 前一天原始收盤）÷ 前一天上市總市值 × 前一天指數。
    指數不還原現金股利，所以不用官方漲跌欄（除息日會差）。任一天沒有台積電收盤、或指數不滿兩天 → None。
    """
    if len(ix) < 2 or not shares.get(big):
        return None
    d1, d0, last = ix[-1][0], ix[-2][0], ix[-2][1]
    px = {r[0]: r[4] for r in prices.get(big, ())[-10:]}
    if last is None or px.get(d1) is None or px.get(d0) is None:
        return None
    cap = sum(float(x) * n for c, n in shares.items() if c in twse and (x := next((r[4] for r in reversed(prices.get(c, ())) if r[0] <= d0 and r[4] is not None), None)) is not None)
    return round(shares[big] * float(px[d1] - px[d0]) / cap * float(last), 1) if cap else None


def etf_gaps(d_, c, ch, market):
    """
    上市 ETF 的價格調整推測日（K 線「息?」「調?」標記）：前一個資料列有成交、官方漲跌有值，且 |收盤 − 官方漲跌 − 前一日收盤| ≥ 0.005
    （官方漲跌 0 = 不比價，多為除息；漲跌不是 0 而參考價改變，多為分割）。只是推測，沒有配息金額。
    第 172 輪（R1021）：前一列沒有成交時和上次成交比，參考價 ÷ 上次成交收盤在 SPLIT_LO～SPLIT_HI 之外（分割、合併）才標；小幅差距不標，由 etf_changes 算漲跌。
    上櫃 ETF 一律 []：櫃買除息日的官方漲跌是文字（存 NULL），一般日的漲跌 = 收盤 − 前一日收盤，無法由漲跌辨識。
    """
    if market != "TWSE":
        return []
    out = []
    for i in range(1, len(d_)):
        p = _last_px(c, i)
        if c[i] is None or ch[i] is None or p is None:
            continue
        r = float(c[i]) - float(ch[i])
        if abs(r - p) >= 0.005 if c[i - 1] is not None else not SPLIT_LO <= r / p <= SPLIT_HI:
            out.append(str(d_[i]))
    return out


def _last_px(c, i):
    """第 i 列之前最後一次成交的收盤；沒有 → None。"""
    return next((float(x) for x in reversed(c[:i]) if x is not None), None)


def etf_changes(d_, c, ch, market, events, gx):
    """
    第 172 輪 U169-B1（R1020～R1022）：ETF 每日漲跌，回傳 (chs, rel)，做法同股票的 _changes（P14）。預設官方漲跌；
    推測調整日（gx）官方記 0 → None（不比價）。上市、官方記 0、前一列沒有成交時：上次成交之後沒有除息 → 收盤 − 上次成交收盤，rel = 上次成交日；
    除息日在中間（當天沒有成交）→ 收盤 − 參考價；當天就是除息日 → 照官方 0（網站寫「除息」，不比價）。
    """
    chs, rel, j = [_f(x) for x in ch], [None] * len(d_), None
    for i, d in enumerate(d_):
        if c[i] is None:
            continue
        if chs[i] == 0 and str(d) in gx:
            chs[i] = None
        elif chs[i] == 0 and market == "TWSE" and j is not None and j != i - 1:
            e = [(x[0], x[2]) for x in events if d_[j] < x[0] <= d]
            if not e:
                chs[i], rel[i] = round(float(c[i]) - float(c[j]), 2), d_[j]
            elif e[-1][0] < d:
                chs[i] = round(float(c[i]) - float(e[-1][1]), 2)
        j = i
    return chs, rel


def etf_perf(rows, market, events, days, idx, w52_start):
    """
    第 46 輪 F46-1：etfp/{代號}.json 的 epf（近期表現，含息），格式同 stock_perf；對照一律用加權指數 idx（R54）。
    還原事件（R52）= 官方除息表 events（參考價 ÷ 除息前收盤）＋上市 etf_gaps 中不在除息表的日子（參考價 = 收盤 − 官方漲跌，類型「調」）；
    以 TWSE 呼叫 _price_events（不做上櫃反推），還原收盤 = 收盤 × _adj_factors，等於配息在除息日以參考價再投入同一檔。
    回傳 None（不輸出）：從沒成交；上櫃 ETF（D138）有一天「前一列有成交、官方漲跌空白、不在除息表」，或相鄰兩個成交列的還原收盤變動超過 ±30%。
    """
    d_, _, _, _, c, _, ch = zip(*rows)
    ex, gx = {str(e[0]) for e in events}, set(etf_gaps(d_, c, ch, market))
    ev = [{"d": d, "t": "息", "p": float(p), "r": float(r), "src": "etf"} for d, p, r, _ in events] + \
         [{"d": d_[i], "t": "調", "p": _last_px(c, i), "r": round(float(c[i]) - float(ch[i]), 2), "src": "gap"}
          for i in range(1, len(d_)) if str(d_[i]) in gx - ex]
    af = _adj_factors(len(d_), _price_events(d_, c, ch, "TWSE", ev)[0])
    adj = [float(x) * f if x is not None else None for x, f in zip(c, af)]
    px = [a for a in adj if a is not None]
    if not px or market == "TPEx" and (
            any(c[i] is not None and c[i - 1] is not None and ch[i] is None and str(d_[i]) not in ex for i in range(1, len(d_)))
            or any(abs(b / a - 1) > 0.30 for a, b in zip(px, px[1:]))):
        return None
    return stock_perf(d_, adj, days, idx, w52_start)


def _num(v):
    """DECIMAL → JSON 數字，去掉尾端 0（2.60000000 → 2.6、7.00000000 → 7）。"""
    x = float(v)
    return int(x) if x.is_integer() else x


def notice_fill(events, rows):
    """第 295 輪 A295-1（R1440）：上市權、權息的官方表沒有現金與每千股配股，用同一天的除權息預告補；用預告算出的權值＋息值和官方相同（差 0.00005 元以內）才補（第 296 輪 R1441）。
    rows = (code, ex_date, cash_div, stock_ratio, sub_ratio, sub_price)。"""
    nt = {(r[0], r[1]): [float(x or 0) for x in r[2:]] for r in rows if r[2] is not None and not (r[4] and r[5] is None)}
    for code, x in events.items():
        for e in x:
            n = nt.get((code, e["d"]))
            if n and e["src"] == "TWT49U" and "s" in (e["k"] or "") and e["a"][1] is None:
                cash, ratio, sub, price = n
                if abs(e["p"] - (e["p"] - cash + sub * price) / (1 + ratio + sub) - (e["a"][0] or 0)) <= 5e-5:
                    e["a"] = (e["a"][0], round(cash, 6), round(ratio * 1000, 5))       # 去掉浮點尾數：試算頁帶入時有小數位數上限


def notice_export(rows, on, today) -> tuple:
    """
    第 40 輪 F40-2：除權除息預告 → ({股票代號: nx}, {ETF 代號: nx})，nx 依除權息日舊到新。
    rows = (code, market, is_etf, ex_date, event_type, cash_div, stock_ratio, sub_ratio, sub_price, last_seen)；
    on = {市場: 最近一次成功的抓取日}（load_state 的 notices）。只取 last_seen = 該市場 on、且除權息日 > today（資料日）的列：
    某市場這晚失敗就沿用上次快照；預告改日期時舊列的 last_seen 停在舊日，不再匯出；到了除權息日改看 dv／ev。
    c：每股現金（None = 待公告）；s：每千股配股 = 配股率 × 1,000（> 0 才有）；sr、sp：現增配股率與認購價（sr > 0 才有，sp 可為 None）。
    """
    out = ({}, {})
    for code, market, is_etf, d, t, cash, ratio, sub, price, seen in sorted(rows, key=lambda r: (r[0], r[3])):
        if d <= today or market not in on or seen != on[market]:
            continue
        x = {"d": str(d), "t": t, "c": None if cash is None else _num(cash),
             **({"s": _num(ratio * 1000)} if ratio else {}),
             **({"sr": _num(sub), "sp": None if price is None else _num(price)} if sub else {})}
        out[bool(is_etf)].setdefault(code, []).append(x)
    return out


def nx_latest(*parts) -> dict:
    """第 47 輪 F47-1a：latest.json 頂層 nx = {代號: [除權息日, 類型, 每股現金（None = 待公告）]}，依代號排序；
    parts = notice_export 的 ({股票: nx}, {ETF: nx})，nx 已依除權息日舊到新、只有資料日之後，每檔只取第一筆（下一次）。"""
    return {c: [v[0]["d"], "增" if v[0]["t"] == "權" and v[0].get("sr") and not v[0].get("s") else v[0]["t"], v[0]["c"]] for c, v in sorted(x for p in parts for x in p.items()) if v}


def share_pct(x: int, t: int):
    """第 43 輪：x ÷ t × 100 四捨五入到 2 位（整數運算，不經過浮點）；整數去掉小數點（100.0 → 100）。"""
    q = (2 * x * 10000 + t) // (2 * t)
    return q // 100 if q % 100 == 0 else q / 100


def _load_share(cur):
    """第 43 輪 F43-2：集保股權分散最近 SH_WEEKS 個資料日的列；表不存在 → []（setup-db 之前匯出不失敗）。只有 SELECT。"""
    if not share_exists(cur):
        return []
    return cur.execute(f"""
        SELECT code, is_etf, data_date, {", ".join(f"s{i}" for i in range(1, 16))}, s_total, n1, n12, n13, n14, n15, n_total
        FROM share_distribution
        WHERE data_date IN (SELECT DISTINCT TOP {SH_WEEKS} data_date FROM share_distribution ORDER BY data_date DESC)""").fetchall()


def share_export(rows) -> tuple:
    """
    第 43 輪 F43-2：集保股權分散 → ({股票代號: sh}, {ETF 代號: sh})，週由舊到新，只取最近 SH_WEEKS 個資料日；某代號某週沒有列就不列那週（不補 null）。
    股票總人數 1 的週（減資換發等，全部登記在一戶）同沒有列（第 142 輪 F142-1，R719）。
    rows = (code, is_etf, data_date, s1..s15, s_total, n1, n12..n15, n_total)。比例 % = 該組股數 ÷ 17 級股數 × 100（R48，自算，不用官方比例）：
    b = 12～15 級（超過 400 張）、k = 15 級（超過 1,000 張）、m = 9～11 級（超過 50 至 400 張）、r = 1～8 級（50 張以下）；
    n = 總人數、bn = 12～15 級人數、z = 1 級（未滿 1 張）人數。第 145 輪 F145-10（R759）：最近一週因此不列時，個股加 x = 那一週的日期。
    """
    keep, out = set(sorted({r[2] for r in rows})[-SH_WEEKS:]), ({}, {})
    for code, etf, d, *v in sorted((r for r in rows if r[2] in keep and (r[1] or r[-1] > 1)), key=lambda r: (r[0], r[2])):
        s, t, (z, *nb, n) = v[:15], v[15], v[16:]
        x = out[bool(etf)].setdefault(code, {k: [] for k in ("d", "b", "k", "m", "r", "n", "bn", "z")})
        for k, val in (("d", str(d)), ("b", share_pct(sum(s[11:15]), t)), ("k", share_pct(s[14], t)), ("m", share_pct(sum(s[8:11]), t)),
                       ("r", share_pct(sum(s[:8]), t)), ("n", n), ("bn", sum(nb)), ("z", z)):
            x[k].append(val)
    last = max(keep, default=None)
    for code, etf, d, *v in rows:
        if d == last and not etf and v[-1] <= 1 and code in out[0]:
            out[0][code]["x"] = str(d)
    tot = {(r[0], str(r[2])): r[18] for r in rows}
    for code, x in out[0].items():                              # 第 155 輪 E154-1（R886）
        if q := share_skip(x, {d: tot[code, d] for d in x["d"]}):
            x["q"] = q
    return out


def etf_export(code, name, market, rows, mrows, srows, mdate, md5, sdate, sd5, events=()):
    """
    etfp/{代號}.json。prices 同個股格式（原始價；量為張；ch = etf_changes：官方漲跌，推測調整日且官方為 0 → null「不比價」）；
    gx = etf_gaps（沒有就不輸出）；margin、sbl、mg 沿用 stock_margin、stock_sbl、margin_series（ETF 沒有換算紀錄、沒有股數）。
    mdate、md5：該市場最新／往前第 5 個融資融券日；sdate、sd5：該市場 ETF 最新／往前第 5 個借券日。
    第 36 輪：events = _load_etf_events 的一檔 → dv（沒有紀錄就不輸出）。
    """
    d_, o, h, l, c, v, ch = zip(*rows)
    gx = etf_gaps(d_, c, ch, market)
    P = {"d": [str(x) for x in d_], "o": [_f(x) for x in o], "h": [_f(x) for x in h], "l": [_f(x) for x in l], "c": [_f(x) for x in c],
         "v": [round(x / 1000) if x else 0 for x in v], "ch": etf_changes(d_, c, ch, market, events, gx)[0]}
    # 第 201 輪 B201-1（R1177）：分割、合併後的「5 日」增減用官方換算倍數；圖照舊是官方原始（R596），所以不放進 mg.k
    conv = margin_conv(mrows, [{"t": "調", "d": str(x[0])} for x in etf_splits(code, P, gx, ())])
    sbl = stock_sbl(srows, sdate, sd5, None, (mrows.get(sdate) or (None,) * 5)[4], conv)
    mg = margin_series(d_, mrows, (), srows)
    return {"code": code, "name": name, "market": market,
            "prices": P,
            **({"gx": gx} if gx else {}),
            **({"margin": stock_margin(mrows, mdate, md5, conv)} if mdate else {}),     # null = 不在信用交易清單
            **({"sbl": sbl} if sbl else {}),
            **({"mg": mg} if mg else {}),
            **({"dv": dv} if (dv := etf_dividends(d_, c, events, gx)) else {})}


def _load_holdings(cur):
    """{ETF 代號: (持股日 [舊到新], {持股日: 彙總列}, {持股日: {(類別, 代號): (名稱, 股數, 權重)}})}，各取最近 HOLD_DAYS 個持股日。"""
    summary = defaultdict(dict)
    for code, d, *v in cur.execute("""
        SELECT e.etf_code, s.hold_date, s.nav, s.nav_unit, s.n_stocks, s.stock_weight, s.futures_lots, s.futures_amount, s.units
        FROM etf_holding_summary s JOIN etfs e ON e.etf_id = s.etf_id ORDER BY s.hold_date"""):
        summary[code][d] = v
    if not summary:
        return {}
    since = min(sorted(v)[-HOLD_DAYS:][0] for v in summary.values())
    held = defaultdict(lambda: defaultdict(dict))
    for code, d, kind, c, name, shares, w in cur.execute("""
        SELECT e.etf_code, h.hold_date, h.asset_type, h.code, COALESCE(s.stock_name, h.name), h.shares, h.weight
        FROM etf_holdings h JOIN etfs e ON e.etf_id = h.etf_id
        LEFT JOIN stocks s ON s.stock_code = h.code AND h.asset_type = 'ST'      -- D815：台股用本站名稱（復華的簡稱不同）
        WHERE h.hold_date >= ?""", since):
        held[code][d][(kind, c)] = (name, shares, w)
    return {code: (sorted(v)[-HOLD_DAYS:], v, held[code]) for code, v in summary.items() if code in HOLDINGS}


def hold_adjust(holdings, events):
    """第 297 輪 A297-1（R1442）：主動 ETF 持有的股票配股除權時，把除權日以前的股數換成配股後的股數（直接改 holdings），增減才不會把配股算成增持。
    倍數 = 1 + 官方每千股配股 ÷ 1,000；上市純配股的除權用前收 ÷（前收 − 權值）；不能確定的（沒有拆開的除權息）不換算。"""
    for dates, _, held in holdings.values():
        for c in {c for d in dates for kind, c in held[d] if kind == "ST"}:
            for e in events.get(c, ()):
                a, _, s = e["a"]
                k = 1 + s / 1000 if s else e["p"] / (e["p"] - a) if e["t"] == "權" and e["k"] == "s" and a else 1
                for d in dates if k > 1 and e["d"] <= dates[-1] else ():
                    if d < e["d"] and ("ST", c) in held[d]:
                        n, q, w = held[d][("ST", c)]
                        held[d][("ST", c)] = (n, round(float(q) * k), w)


def holding_table(dates, held, tw):
    """
    ETF 持股頁的列（最新持股日）。dates：持股日（舊到新）；held：{持股日: {(類別, 代號): (名稱, 股數, 權重)}}；
    tw：台股代號集合（張 = 股 ÷ 1000、可點進個股頁；其他如海外股票單位為股）。
    回傳 (rows, out)：rows 每列 {c, n, tw, s: [各持股日數量，未持有 null], w: [權重], l, pw, d1, w1, d5, new}；
    out：前一持股日有、最新一天沒有（出清）。1 日、5 日以「前 1、前 5 個有資料的持股日」為基準。
    """
    last, prev = dates[-1], dates[-2] if len(dates) > 1 else None
    d5 = dates[-6] if len(dates) > 5 else None
    names = {}
    for d in dates:
        for (kind, c), (name, _, _) in held[d].items():
            if kind == "ST":
                names[c] = name
    qty = lambda c, d: None if d is None or ("ST", c) not in held[d] else (
        round(held[d][("ST", c)][1] / 1000) if c in tw else held[d][("ST", c)][1])
    wt = lambda c, d: None if d is None or ("ST", c) not in held[d] else _f(held[d][("ST", c)][2])
    rows, out = [], []
    for c, name in names.items():
        now, before = qty(c, last), qty(c, prev)
        if now is None:
            if before is not None:
                out.append({"c": c, "n": name, "tw": int(c in tw), "l": before, "pw": wt(c, prev)})
            continue
        r = {"c": c, "n": name, "tw": int(c in tw), "s": [qty(c, d) for d in dates], "w": [wt(c, d) for d in dates],
             "l": now, "pw": wt(c, last), "d1": now - (before or 0) if prev else None,
             "w1": _f(wt(c, last) - (wt(c, prev) or 0)) if prev else None,
             "d5": now - (qty(c, d5) or 0) if d5 else None}
        if prev and before is None:
            r["new"] = 1
        rows.append(r)
    rows.sort(key=lambda r: -(r["pw"] or 0))
    return rows, out


def holding_export(code, dates, summary, held, tw, name, market, close=None, px=()):
    """etfs/{代號}.json。金額單位：億元；nu 每單位淨值（元）；sw 股票權重合計（%）；fl 期貨口數。"""
    # 第 50 輪 F50-12：close = 持股日收盤；有值且每單位淨值 > 0 時 sum 加 pc（收盤，元）、pm（折溢價 % = 收盤 ÷ 每單位淨值 − 1，正 = 溢價）
    # 第 155 輪 E154-3、4：u5、u20 = 單位數和往前第 5、20 個持股日比；px = [(日期, 收盤)] → p20（近 20 日折溢價）
    nav, nu, n, sw, fl, fa = summary[dates[-1]][:6]
    rows, out = holding_table(dates, held, tw)
    f = HOLDINGS[code]
    return {"code": code, "n": name, "m": market, "fund": f.fund, "delay": f.delay, "trust": f.trust, "dates": [str(d) for d in dates],
            "sum": {"d": str(dates[-1]), "nav": _f(float(nav) / YI), "nu": _f(nu), "n": n, "sw": _f(sw),
                    "fl": fl, "fa": _f(float(fa) / YI), **{f"u{k}": u for k in (1, 5, 20) if (u := unit_change(summary, dates, k)) is not None},
                    **({"p20": p} if (p := pm_range(summary, dates, dict(px))) else {}),
                    **({"pc": _f(close), "pm": round((float(close) / float(nu) - 1) * 100, 2)} if close is not None and nu and nu > 0 else {})},
            "rows": rows, "out": out}


def unit_change(summary, dates, n=1):
    """P21：單位數 n 日變化（%）= 最新持股日 ÷ 往前第 n 個持股日 − 1（第 155 輪加 n）；持股日不夠、任一天沒有單位數或為 0 → None。"""
    if len(dates) <= n:
        return None
    a, b = (summary[d][6] if d in summary and len(summary[d]) > 6 else None for d in (dates[-1], dates[-1 - n]))
    return round((a / b - 1) * 100, 2) if a and b else None


def pm_range(summary, dates, px, n=20):
    """第 155 輪 E154-4（R892）：最近 n 個持股日折溢價（%，算法同 pm）的 [平均, 最低, 最高]；沒有收盤或淨值的日子不算，最新一天沒有、或不足 n 天 → None。"""
    v = [(float(px[d]) / float(summary[d][1]) - 1) * 100 for d in dates if px.get(d) is not None and (summary[d][1] or 0) > 0]
    return [round(x, 2) for x in (sum(v[-n:]) / n, min(v[-n:]), max(v[-n:]))] if len(v) >= n and px.get(dates[-1]) is not None else None


def active_trust(holdings, tw, flow_date):
    """B16：{股票代號: 國內主動 ETF 在法人資料日的張數增減合計}（含新進、出清；合計 0 不列）。
    只取 delay 0、最新持股日 = flow_date、且有前一持股日的 ETF；跨境 ETF（delay 1）不計入。"""
    out = defaultdict(int)
    for code, (dates, _, held) in holdings.items():
        if HOLDINGS[code].delay or dates[-1] != flow_date or len(dates) < 2:
            continue
        last, prev = dates[-1], dates[-2]
        lots = lambda c, d: round(held[d][("ST", c)][1] / 1000) if ("ST", c) in held[d] else 0
        for c in {c for d in (last, prev) for (kind, c) in held[d] if kind == "ST" and c in tw}:
            out[c] += lots(c, last) - lots(c, prev)
    return {c: v for c, v in out.items() if v}


def trust_share(t, e):
    """B16：主動 ETF 占投信買賣超的 %（四捨五入整數）；同向且 |e| ≤ |t| 才有，其他（投信 0、反向、超過）→ None。"""
    return round(e / t * 100) if t and e and (t > 0) == (e > 0) and abs(e) <= abs(t) else None


def stock_active(holdings, tw):
    """{股票代號: [主動 ETF 持有]}：各 ETF 最新持股日有持有的台股；張、權重（%）、1 日／5 日張數增減。
    第 149 輪 F148-2（R803）：最新沒有、但前 1 或前 5 個持股日有的也列，張數、權重 0，帶 out。"""
    out = defaultdict(list)
    for code, (dates, _, held) in sorted(holdings.items()):
        for r in holding_table(dates, held, tw)[0]:
            if r["tw"]:
                out[r["c"]].append({"e": code, "d": str(dates[-1]), "l": r["l"], "w": r["pw"], "d1": r["d1"], "d5": r["d5"],
                                    **({"new": 1} if r.get("new") else {})})
        lots = lambda c, ds: round(held[ds[0]][("ST", c)][1] / 1000) if ds and ("ST", c) in held[ds[0]] else 0
        p1, p5 = dates[-2:-1], dates[-6:-5]
        for c in {c for d in p1 + p5 for (kind, c) in held[d] if kind == "ST" and c in tw and (kind, c) not in held[dates[-1]]}:
            r = {"e": code, "d": str(dates[-1]), "l": 0, "w": 0, "d1": -lots(c, p1), "d5": -lots(c, p5) if p5 else None, "out": 1}
            if r["d1"] or r["d5"]:                              # 原本就不到半張的不列
                out[c].append(r)
    return out


def active_rank(holdings, tw, close):
    """
    latest.json 的 active_rank（第 7 輪 F7-2）：已收持股的主動 ETF 合計，只算台股。
    每檔用自己的最新持股日；同一 delay 的 ETF 中最新持股日落後的（當天還沒收到）不列入，放進 stale。
    張數與 holding_table 相同（股 ÷ 1000 四捨五入）；估算金額 a、市值 v（億）= 張 × 1000 × 該 ETF 持股日收盤
    （無成交用最近收盤，close 回傳 None 的股票不進買賣超排行）。只有一個持股日的 ETF 只計入 held。
    第 149 輪 F148-3：buy5、sell5 = 和往前第 5 個持股日比，欄位相同，金額 a 用 5 日張數、e 裡是 d5；不到 6 個持股日的 ETF 不計入。
    回傳 {etfs, stale: [{c, t, d}], buy, sell, buy5, sell5: [{c, n, a, l1, l5, e: [{e, d1|d5, new|out}]}], held: [{c, n, k, l, v, e: [{e, w}]}]}。
    """
    newest = {}
    for code, (dates, _, _) in holdings.items():
        k = HOLDINGS[code].delay
        newest[k] = max(newest.get(k, dates[-1]), dates[-1])
    etfs, stale, names = [], [], {}
    flow = {k: defaultdict(lambda: {"a": 0.0, "l": None, "e": [], "px": True}) for k in ("d1", "d5")}
    held_by = defaultdict(lambda: {"k": 0, "l": 0, "v": 0.0, "e": []})
    for code, (dates, _, held) in sorted(holdings.items()):
        last = dates[-1]
        info = {"c": code, "t": HOLDINGS[code].trust, "d": str(last)}
        if last != newest[HOLDINGS[code].delay]:
            stale.append(info)
            continue
        etfs.append(info)
        base = [(k, dates[-i]) for k, i in (("d1", 2), ("d5", 6)) if len(dates) >= i]
        days = [last, *(d for _, d in base)]
        lots = lambda c, d: round(held[d][("ST", c)][1] / 1000) if ("ST", c) in held[d] else 0
        # 第 149 輪 F148-1（R800）：基準日有、最新沒有的也要算，2～5 天前出清的才不會漏
        for c in {c for d in days for (kind, c) in held[d] if kind == "ST" and c in tw}:
            names.setdefault(c, next(held[d][("ST", c)][0] for d in days if ("ST", c) in held[d]))
            now, px = lots(c, last), close(c, last)
            if now:
                h = held_by[c]
                h["k"] += 1
                h["l"] += now
                h["v"] += now * 1000 * px / YI if px else 0
                h["e"].append({"e": code, "w": _f(held[last][("ST", c)][2])})
            for k, d in base:                                   # 5 日：當天沒變動的 ETF 也要算（設計規則 5）
                f, n = flow[k][c], now - lots(c, d)
                f["l"] = (f["l"] or 0) + n
                if not n:
                    continue
                if px:
                    f["a"] += n * 1000 * px / YI
                else:
                    f["px"] = False
                f["e"].append({"e": code, k: n, **({"new": 1} if ("ST", c) not in held[d] else {"out": 1} if ("ST", c) not in held[last] else {})})

    def top(k, sign):                                           # 排序、過濾用未四捨五入的金額（小額加減碼不會變成 0 而消失）
        ok = sorted((-sign * f["a"], c) for c, f in flow[k].items() if f["px"] and sign * f["a"] > 0)[:ACTIVE_TOP]
        return [{"c": c, "n": names[c], "a": _f(flow[k][c]["a"]), "l1": flow["d1"][c]["l"], "l5": flow["d5"][c]["l"], "e": flow[k][c]["e"]} for _, c in ok]

    held_rows = [{"c": c, "n": names[c], "k": h["k"], "l": h["l"], "v": _f(h["v"]), "e": h["e"]} for c, h in held_by.items()]
    held_rows.sort(key=lambda r: (-r["k"], -r["v"], r["c"]))
    return {"etfs": etfs, "stale": stale, "buy": top("d1", 1), "sell": top("d1", -1), "buy5": top("d5", 1), "sell5": top("d5", -1), "held": held_rows[:ACTIVE_TOP]}


def breadth_calc(series, days, turnover):
    """
    自算市場寬度。series：{市場: [每檔股票 {日期: 還原收盤}]}（只含股票）；days：交易日（舊到新，最後 BREADTH_DAYS 天輸出）；
    turnover：{市場: {日期: 成交額（億）}}。分母 = 當天有收盤、且之前（含當天）至少有 20／60 個收盤的股票。
    回傳 {市場: {d, ma20, ma60（%）, n20, n60（分母）, hi, lo（20 日新高／新低家數）, vr（成交額 ÷ 前 20 日平均）, s20（MA20 比例走勢）, from}}。
    20 日新高／新低：收盤高於（低於）前 20 個收盤的最高（最低）。
    """
    out_days = days[-BREADTH_DAYS:]
    pos = {d: i for i, d in enumerate(out_days)}
    out = {}
    for m, stocks in series.items():
        cnt = {k: [0] * len(out_days) for k in ("a20", "n20", "a60", "n60", "hi", "lo")}
        for closes in stocks:
            ds = sorted(closes)
            px = [closes[d] for d in ds]
            acc = [0.0]
            for x in px:
                acc.append(acc[-1] + x)
            for j, d in enumerate(ds):
                i = pos.get(d)
                if i is None:
                    continue
                for n, a, k in ((20, "a20", "n20"), (60, "a60", "n60")):
                    if j >= n - 1:
                        cnt[k][i] += 1
                        cnt[a][i] += px[j] > (acc[j + 1] - acc[j + 1 - n]) / n + 1e-6      # 第 231 輪 A231-2：收盤等於均線時，不讓小數誤差算成站上
                if j >= 20:
                    window = px[j - 20:j]
                    cnt["hi"][i] += px[j] > max(window)
                    cnt["lo"][i] += px[j] < min(window)
        pct = lambda a, n: round(a / n * 100, 1) if n else None
        tv = [turnover[m].get(d) for d in days]
        prior = tv[-21:-1]
        out[m] = {"d": str(out_days[-1]), "ma20": pct(cnt["a20"][-1], cnt["n20"][-1]), "ma60": pct(cnt["a60"][-1], cnt["n60"][-1]),
                  "n20": cnt["n20"][-1], "n60": cnt["n60"][-1], "hi": cnt["hi"][-1], "lo": cnt["lo"][-1],
                  "vr": round(tv[-1] / (sum(prior) / len(prior)), 2) if tv[-1] and len(prior) == 20 and all(prior) else None,
                  "s20": [pct(a, n) for a, n in zip(cnt["a20"], cnt["n20"])], "from": str(out_days[0])}
    return out


# ─── 條件選股（第 8 輪 F8-2）────────────────────────────
def price_stats(d_, adj, tv, days, idx):
    """
    C3 價量欄位。d_：該股日線日期（舊到新，最後一列 = 資料日）；adj：還原收盤（無成交 None）；tv：成交額（元，None 當 0）；
    days：全市場交易日（舊到新，最後一天 = 資料日）；idx：{日期: 該市場指數收盤}。
    """
    yi = [float(x or 0) / YI for x in tv]
    px = [x for x in adj if x is not None]
    lc = px[-1] if px else None                          # 最後成交的還原收盤（今天無成交時是之前的收盤）
    traded = adj[-1] is not None
    out = {"a20": _f(sum(yi[-20:]) / 20) if len(yi) >= 20 else None}
    prior = yi[-21:-1]
    out["vr"] = _f(yi[-1] / (sum(prior) / 20)) if len(prior) == 20 and sum(prior) > 0 else None
    raw = {}
    for n in (5, 20, 60):
        raw[n] = period_return(d_, adj, lc, days[-1 - n] if len(days) > n else None)
        out[f"r{n}"] = _f(raw[n])
    for n in (20, 60):
        ir = index_return(idx, days[-1 - n] if len(days) > n else None, days[-1])
        out[f"rs{n}"] = _f(raw[n] - ir) if raw[n] is not None and ir is not None else None
    ma = []                                              # 第 159 輪 H159-1（R946）：均線和個股頁 K 線同一種算法，兩次成交之間沒有成交的日子用前一個收盤補上
    for x in adj[:next((len(adj) - i for i, x in enumerate(reversed(adj)) if x is not None), 0)]:
        if x is not None or ma:
            ma.append(ma[-1] if x is None else x)
    for n in (20, 60):
        out[f"b{n}"] = _f((lc / (sum(ma[-n:]) / n) - 1) * 100) if len(ma) >= n else None
    u = 0                                                # 第 165 輪 A163-4（R963）：收盤連續幾個交易日高於當天的 MA20（今天剛站上 = 1；剛好相等不算，容許誤差同技術面卡）
    while len(ma) >= 20 + u and ma[-1 - u] > sum(ma[len(ma) - 20 - u:len(ma) - u]) / 20 * (1 + 1e-9):
        u += 1
    out["u20"] = u if traded and len(ma) >= 20 + u else None   # 今天無成交、收盤不到 20 個，或一直都在上面（看不到站上那天）→ 沒有
    out["nh"] = next((n for n in NH_DAYS if traded and len(px) > n and px[-1] > max(px[-n - 1:-1])), 0)
    out["nl"] = next((n for n in NH_DAYS if traded and len(px) > n and px[-1] < min(px[-n - 1:-1])), 0)
    return out


def period_return(d_, adj, lc, b):
    """還原報酬 %（未四捨五入）= 最後成交的還原收盤 lc ÷ 基準日 b（含）以前最後一個有成交的還原收盤 − 1；
    b 是 None、早於第一個資料列或之前沒有成交 → None。選股 r5／r20／r60 與個股頁近期表現共用（第 23 輪抽出）。"""
    base = next((a for d, a in zip(reversed(d_), reversed(adj)) if d <= b and a is not None), None) \
        if b is not None and d_[0] <= b else None
    return (lc / base - 1) * 100 if base and lc else None


def index_return(idx, b, last):
    """指數報酬 %（未四捨五入）= last 收盤 ÷ 基準日 b 收盤 − 1；任一天沒有指數 → None。"""
    return (float(idx[last]) / float(idx[b]) - 1) * 100 if b in idx and last in idx else None


def ix_export(days, idx) -> dict:
    """第 48 輪 F48-1：site/data/ix.json = 交易日 days（p_days）＋對齊的加權指數收盤（idx = idx_close["TWSE"]，沒有值為 None）；比較頁的交易日曆與指數線。"""
    return {"d": [str(d) for d in days], "TAIEX": [_f(idx.get(d)) for d in days]}


def ixr_export(days, ixr) -> dict:
    """第 51 輪 F51-4（D196）：site/data/ixr.json = 交易日 days（p_days，和 ix.json 的 d 相同）＋對齊的加權報酬指數（含息）收盤（沒有值為 None）。"""
    return {"d": [str(d) for d in days], "TAIEXR": [_f(ixr.get(d)) for d in days]}


def ixr_perf(days, ixr, w52_start):
    """第 51 輪 F51-5：latest.json 的 ixr.pf = [[區間, 基準日, 加權報酬指數 %]]；區間與基準日和 stock_perf 相同（PF_DAYS、y、w，沒有 s），基準日沒有值 → None。"""
    last = days[-1]
    y, w = bisect_left(days, date(last.year, 1, 1)), bisect_right(days, w52_start)
    bases = [(n, days[-1 - n] if len(days) > n else None) for n in PF_DAYS] + [("y", days[y - 1] if y else None), ("w", days[w - 1] if w else None)]
    return [[k, b and str(b), _f(index_return(ixr, b, last))] for k, b in bases]


SX_SKIP = {"電子工業類指數", "化學生技醫療類指數", "水泥窯製類指數", "塑膠化工類指數", "機電類指數"}   # 第 51 輪 R81：合併、綜合類別不列入類股表
SX_ALIAS = {"電腦及週邊設備": "電腦及週邊"}                 # 官方類股名稱 → 本站產業別（其他相同）


def sx_export(sxp, days, last, industries):
    """
    第 51 輪 F51-3（R81、R84）：latest.json 的 sx = {d, b5, b20, r: [[顯示名, 收盤, 漲跌, 漲跌%, 5 日%, 20 日%]]}（官方列順序），
    回傳 (sx 或 None, 對不到的官方名稱, 對不到的本站產業別)。sxp = {日期: [(名稱, 收盤, 漲跌)]}（只有「類指數」結尾的價格指數，官方列順序）。
    d = sxp 最後一天（≤ last）；b5／b20 = days 中 d 往前第 5、20 個交易日（不足 → None）；基準日沒有該名稱 → None（不拿前後日子補）。
    """
    d = max((x for x in sxp if x <= last), default=None)
    if d is None:
        return None, [], []
    j = days.index(d) if d in days else -1
    b5, b20 = (days[j - n] if j >= n else None for n in (5, 20))
    base = {b: {nm: c for nm, c, _ in sxp.get(b, ())} for b in (b5, b20) if b}
    ret = lambda c, b: (float(c) / float(base[b][nm]) - 1) * 100 if b and nm in base[b] else None
    rows, off = [], []
    prev = {nm: c for nm, c, _ in sxp.get(days[j - 1], ())} if j > 0 else {}
    for nm, c, ch in sxp[d]:
        if nm in SX_SKIP:
            continue
        if ch is None and nm in prev and float(prev[nm]) == float(c):   # QA51-01：官方平盤時漲跌點數不是數字（DB 存 NULL）→ 前一交易日同名收盤相同視為 0
            ch = 0
        show = nm[:-3]
        if SX_ALIAS.get(show, show) not in industries:
            off.append(show)
            continue
        rows.append([show, _f(c), _f(ch), _f(_pct(c, ch)), _f(ret(c, b5)), _f(ret(c, b20))])
    site = sorted(industries - {SX_ALIAS.get(r[0], r[0]) for r in rows})
    return {"d": str(d), "b5": b5 and str(b5), "b20": b20 and str(b20), "r": rows}, off, site


def sx_hist(days, sxp, idx, sx) -> dict:
    """
    第 80 輪 F80-1：site/data/sx.json = {d: 交易日（到 sx 的資料日為止）, TAIEX: 對齊的加權指數收盤, s: {類股顯示名: 對齊的收盤}}；今日頁類股走勢，點了才載入。
    類股 = sx["r"] 的類股（名稱、順序相同，所以合併類別不列）；那天沒有值為 None（不拿前後日子補），新類股前面為 None。
    """
    D = [d for d in days if str(d) <= sx["d"]]
    at = [{nm: c for nm, c, _ in sxp.get(d, ())} for d in D]
    return {"d": [str(d) for d in D], "TAIEX": [_f(idx.get(d)) for d in D], "s": {r[0]: [_f(a.get(r[0] + "類指數")) for a in at] for r in sx["r"]}}


def _load_twse_index(cur):
    """第 51 輪：twse_index → (ixr_close {日期: 加權報酬指數收盤}, sxp {日期: [(名稱, 收盤, 漲跌)]})；資料表不存在（還沒 setup-db）→ None。"""
    if cur.execute("SELECT OBJECT_ID('twse_index')").fetchone()[0] is None:
        return None
    ixr, sxp = {}, defaultdict(list)
    for d, kind, name, c, ch in cur.execute("""
        SELECT trade_date, kind, index_name, close_price, change FROM twse_index
        WHERE (kind = 'R' AND index_name = N'發行量加權股價報酬指數') OR (kind = 'P' AND index_name LIKE N'%類指數')
        ORDER BY trade_date, kind, seq"""):
        if kind == "R":
            ixr[d] = c
        else:
            sxp[d].append((name, c, ch))
    return ixr, dict(sxp)


def stock_perf(d_, adj, days, idx, w52_start):
    """
    第 23 輪 F23-1：stocks/{代號}.json 的 pf = [[區間, 基準日, 本股 %, 指數 %, 差距（百分點）]]，用法同 price_stats（days 要完整的交易日序列）。
    區間：PF_DAYS（基準日 days[-1-N]，同選股）、"y" 今年以來（前一年最後一個交易日）、"w" 52 週（w52_start 以前最後一個交易日，同 52 週高低）；
    本股算不出（新上市）時三個值都是 None，並在最後加 "s"：從第一個成交日的收盤起算（上市以來，不是承銷價）。
    差距用未四捨五入的值相減，和選股 rs20、rs60 相同。
    """
    px = [(d, a) for d, a in zip(d_, adj) if a is not None]
    lc, last = px[-1][1], days[-1]
    y, w = bisect_left(days, date(last.year, 1, 1)), bisect_right(days, w52_start)
    bases = [(n, days[-1 - n] if len(days) > n else None) for n in PF_DAYS] + [("y", days[y - 1] if y else None), ("w", days[w - 1] if w else None)]

    def row(k, b):
        r = period_return(d_, adj, lc, b)
        i = index_return(idx, b, last) if r is not None else None
        return [k, b and str(b), _f(r), _f(i), _f(r - i) if i is not None else None]
    out = [row(k, b) for k, b in bases]
    return out + [row("s", px[0][0])] if any(r[2] is None for r in out) else out


def is_new_listing(listed, d0, days, fallback):
    """
    第 59 輪 F59-4（D320、R153～R156）：資料日 days[-1] 是否在新上市（櫃）前 5 個交易日（無漲跌幅限制）。
    listed = 官方上市（櫃）日期（目前市場）；None（表不存在、官方還沒出表）→ fallback（第 50 輪的條件）。
    本站在 listed 之前已有日線（轉換市場）或 listed 早於本站日曆（停止交易後恢復）→ False；
    第 1 天 = days 中 listed 當天或之後的第一個交易日（listed 可能是非交易日）。
    """
    if listed is None:
        return fallback
    if d0 < listed or listed < days[0]:
        return False
    return 1 <= len(days) - bisect_left(days, listed) <= 5


def xr_recent(ev, dv, latest) -> list:
    """第 182 輪 B6：latest.json 的 xr = {代號: [[除權息日, 類型, 每股現金]]}，資料日之前 14 天內（不含當天，當天是 xd）；類型、金額和 xd 同一套，含只有現金增資的除權。"""
    lo = str(date.fromisoformat(str(latest)) - timedelta(days=14))
    return [[d, *x] for d in sorted({e["d"] for e in ev if lo <= e["d"] < str(latest)}) if (x := ex_today(ev, dv, d))]


def pf_medians(rows) -> dict:
    """
    第 181 輪 U181-3：latest.json 的 pfm = {類股: [檔數, [5、20、60、120 日、今年以來、52 週本股報酬的中位數]]}，rows = [(類股, pf)]（上市＋上櫃，含本股）。
    某區間沒有數字的股票不算；不到 5 檔的類股、「其他」與沒有分類的不輸出；某區間不到 5 檔有數字 → None。
    """
    by = {}
    for ind, pf in rows:
        by.setdefault(ind, []).append([r[2] for r in pf[:6]])
    med = lambda v: round(statistics.median(v), 2) if len(v) >= 5 else None
    return {k: [len(v), [med([x for x in col if x is not None]) for col in zip(*v)]] for k, v in sorted(by.items()) if len(v) >= 5 and k and k != "其他"}


def pf_listed(pf, listed, d0, days):
    """第 59 輪 F59-5：pf 最後一列是 "s"（上市以來），但本站第一筆日線 d0 不是官方 listed 之後的第一個交易日 → 改成 "r"（本站資料）；listed None 不改。"""
    if pf and pf[-1][0] == "s" and listed is not None:
        i = bisect_left(days, listed)
        if d0 < listed or listed < days[0] or i == len(days) or days[i] != d0:
            pf[-1][0] = "r"
    return pf


# 第 18 輪 F18-2：KD(9,3,3)、RSI(14)。和 site/stock.js 的 calcKD、calcRSI 同一套公式（改一邊要改另一邊）
KD_N, RSI_N = 9, 14


def calc_kd(h, l, c, n=KD_N):
    """K、D 序列：RSV = (收 − n 日最低) ÷ (n 日最高 − n 日最低) × 100（最高 = 最低時 50）；K = 2/3 前 K + 1/3 RSV、D 同理，起始 50。前 n − 1 根為 None。"""
    K, D, ks, ds = 50.0, 50.0, [], []
    for i in range(len(c)):
        if i < n - 1:
            ks.append(None); ds.append(None); continue
        hh, ll = max(h[i - n + 1:i + 1]), min(l[i - n + 1:i + 1])
        rsv = 50.0 if hh == ll else (c[i] - ll) / (hh - ll) * 100
        K = K * 2 / 3 + rsv / 3
        D = D * 2 / 3 + K / 3
        ks.append(K); ds.append(D)
    return ks, ds


def calc_rsi(c, n=RSI_N):
    """RSI（Wilder）：第 n 根（索引 n）起，先用前 n 個漲跌的平均，之後 (前值 × (n − 1) + 本次) ÷ n；沒有跌時 100、沒有漲跌時 50。"""
    out = [None] * len(c)
    if len(c) <= n:
        return out
    up = dn = 0.0
    for i in range(1, len(c)):
        u, d = max(c[i] - c[i - 1], 0.0), max(c[i - 1] - c[i], 0.0)
        if i <= n:
            up += u / n; dn += d / n
        else:
            up = (up * (n - 1) + u) / n; dn = (dn * (n - 1) + d) / n
        if i >= n:
            out[i] = 50.0 if up == dn == 0 else 100.0 if dn == 0 else 100 - 100 / (1 + up / dn)
    return out


def osc_stats(o, h, l, c, af):
    """screen.json 的 k（K 值）、kx（今日 KD 黃金交叉 1／否 0）、rsi；還原價，同個股頁 K 線：
    開、收都有值才算成交；上市後的無成交日以前一個還原收盤畫一字線（高 = 低 = 收）；今天無成交 → 全部 None。"""
    H, L, C, prev = [], [], [], None
    for i in range(len(c)):
        if c[i] is not None and o[i] is not None:
            k = af[i]
            H.append(float(h[i]) * k); L.append(float(l[i]) * k); C.append(float(c[i]) * k); prev = C[-1]
        elif prev is not None:
            H.append(prev); L.append(prev); C.append(prev)
    if c[-1] is None or o[-1] is None or not C:
        return {"k": None, "kx": None, "rsi": None}
    ks, ds = calc_kd(H, L, C)
    r = calc_rsi(C)
    k1 = ks[-1] is not None and ks[-2] is not None if len(ks) > 1 else False
    return {"k": _f(ks[-1], 1), "kx": int(ks[-2] <= ds[-2] and ks[-1] > ds[-1]) if k1 else None, "rsi": _f(r[-1], 1)}


def revenue_stats(rows):
    """C3 營收欄位。rows：_revenue_rows 的輸出（舊到新）；取該股最新一個月。r3 = 最近 3 個月連續且年增都 > 0。"""
    if not rows:
        return dict.fromkeys(("rm", "ry", "rc", "rh", "r3"))
    y, m, _, _, yoy, cum, hi = rows[-1][:7]
    l3 = rows[-3:]
    r3 = len(l3) == 3 and l3[0][0] * 12 + l3[0][1] + 2 == y * 12 + m and all(r[4] is not None and r[4] > 0 for r in l3)
    return {"rm": y * 100 + m, "ry": yoy, "rc": cum, "rh": hi, "r3": int(r3)}


# ─── 第 21 輪 F21-1：近期新訊號（latest.json stocks[代號].hl）──────────────
def highlights(d_, adj, tv, pct, net, trust, days, flow_days, idx):
    """
    近 HL_DAYS 個交易日「新出現」的價量、法人事件 [[種類, 日期], ...]（舊到新）。
    逐日用 price_stats、streak 重算，和選股的 nh、vr、a20、s、ts、t5r 同一套口徑；新出現 = 當天符合、該股前一個資料列不符合。
      nh 創 60 日以上新高且量比 ≥ 1.5；vu 量比 ≥ 2 且漲幅 ≥ 3%；
      s3 法人連買達 3 日；t3 投信連買達 3 日；t5 投信 5 日買超 ≥ 同 5 日成交額的 5%（第 191 輪：原本用 20 日均額 × 5 估計）。
    價量看行情日 days 的最後 HL_DAYS 天；法人看法人資料日 flow_days 的最後 HL_DAYS 天（法人比行情晚公布）。
    pct：官方漲跌幅（%）；net、trust：法人、投信買賣超（億，無資料 0）。
    """
    if len(days) < HL_DAYS or len(flow_days) < HL_DAYS:
        return []
    p_from, f_from, f_to = days[-HL_DAYS], flow_days[-HL_DAYS], flow_days[-1]
    out, prev = [], {}
    for i in range(len(d_)):
        if i + 1 < len(d_) and d_[i + 1] < min(p_from, f_from):
            continue                                   # 只從窗口前一個資料列開始算
        st = price_stats(d_[:i + 1], adj[:i + 1], tv[:i + 1], days[:bisect_right(days, d_[i])], idx)
        vr, fl, i5 = st["vr"] or 0, d_[i] <= f_to, bisect_left(d_, flow_days[max(0, bisect_right(flow_days, d_[i]) - 5)])
        t5, a5 = float(sum(trust[i5:i + 1])), sum(float(x or 0) for x in tv[i5:i + 1]) / YI     # 第 145 輪 F145-9：最近 5 個交易日，停牌的日子不往前補；第 237 輪 A237-1：不先四捨五入
        now = {"nh": st["nh"] >= 60 and vr >= 1.5,
               "vu": vr >= 2 and pct[i] is not None and pct[i] >= 3,
               "s3": fl and streak(net[:i + 1][-30:]) >= 3,
               "t3": fl and streak(trust[:i + 1][-30:]) >= 3,
               "t5": fl and a5 > 0 and t5 >= a5 * 5 / 100}
        for k, v in now.items():
            if v and not prev.get(k, True) and d_[i] >= (p_from if k in ("nh", "vu") else f_from):
                out.append([k, str(d_[i])])
        prev = now
    return out


def futures_gaps(cur, fd, oi):
    """第 238 輪 R1310：加權指數有收盤、但沒有收到台指期或期貨法人的日子（由舊到新）；指數收錄起點以前看不出來。"""
    have = {date.fromisoformat(x) for x in fd} & set(oi)
    last = max([*have, *oi], default=None)      # QA242-3：當天只有法人先到時，因子已經走到那一天
    return [r[0] for r in cur.execute("SELECT trade_date FROM market_index WHERE index_code = 'TAIEX' ORDER BY trade_date").fetchall()
            if have and min(have) < r[0] < last and r[0] not in have]


def pos_show(v, now):
    """第 236 輪 R1301（QA236-2）：一年位置 v = [百分位, 最低, 最高]；現值不是最高時最多 99（同個股頁 R1286）。沒有 v → None。"""
    return None if not v else min(v[0], 99) if now is not None and now < v[2] else v[0]


def revenue_new(rows, seen, d):
    """第 236 輪 R1298：最新一個月的營收在資料日 d 當天或之後才收到 → {"rvn": [年月, 年增]}；其他 → {}（不輸出）。"""
    return {"rvn": [rows[-1][0] * 100 + rows[-1][1], rows[-1][4]]} if rows and (seen.get((rows[-1][0], rows[-1][1])) or date.min) >= d else {}


def highlight_revenue(rows, seen, since):
    """營收事件 [["rv", 日期, 年月]]：最新一個月年增 ≥ 30% 且創新高（同選股 ry、rh），日期 ≥ since。
    日期 = 本站首次收錄日；晚於法定期限（次月 10 日）5 天以上視為補抓，改用法定期限。"""
    if not rows:
        return []
    y, m, _, _, yoy, _, hi = rows[-1][:7]
    got = seen.get((y, m))
    if got is None or yoy is None or yoy < 30 or not hi:
        return []
    due = date(y + (m == 12), m % 12 + 1, 10)
    d = got if got <= due + timedelta(days=5) else due
    return [["rv", str(d), y * 100 + m]] if d >= since else []


def highlight_active(holdings, tw, since):
    """{股票代號: [["ae", 持股日, ETF 代號], ...]}：主動 ETF 相鄰兩個持股日，前一日沒有、後一日有（同持股頁「新」）；持股日 ≥ since。
    每檔 ETF 的第一個持股日沒有前一日，不產生事件。"""
    out = defaultdict(list)
    for e, (hdates, _, held) in holdings.items():
        for a, b in zip(hdates, hdates[1:]):
            if b >= since:
                for kind, c in held[b]:
                    if kind == "ST" and c in tw and (kind, c) not in held[a]:
                        out[c].append(["ae", str(b), e])
    return out


def highlight_eps(cum, seen, fq, days):
    """
    第 22 輪 F22-11：EPS 事件 [[種類, 日期, 季別]]；只看全市場最新季別 fq（該股沒有這一季 → 不產生）。
      et 單季 EPS 轉盈：去年同季 ≤ 0、本季 > 0（同季報卡、選股「轉盈」）；
      eg 單季 EPS 年增 ≥ HL_EPS_YOY%：fin_yoy 達標且去年同季 ≥ HL_EPS_BASE（基期低不產生，同選股 epsLow）。
    seen = (first_seen, created_at)：日期 = first_seen，NULL（補抓）時用 created_at（資料庫 GETDATE() 是 UTC，＋8 小時取日期）；
    補抓且晚於該季最晚截止日（金融業）5 天以上 → 改用截止日；再對齊到 ≤ 該日的最後一個交易日 days（午夜後收集的 first_seen 可能是週六），
    在最近 HL_REV_DAYS 個交易日內才列。
    """
    if fq not in cum or not seen or len(days) < HL_REV_DAYS:
        return []
    s, b = fin_single(cum, *fq), fin_single(cum, fq[0] - 1, fq[1])
    v, base = s[4], b and b[4]
    if v is None or base is None:
        return []
    kind = "et" if base <= 0 < v else "eg" if (fin_yoy(v, base) or 0) >= HL_EPS_YOY and _f(base) >= HL_EPS_BASE else None
    fs, ca = seen
    d, due = fs or (ca + timedelta(hours=8)).date(), date.fromisoformat(fin_due_dates(fq[0] * 100 + fq[1])[-1])
    if fs is None and d > due + timedelta(days=5):
        d = due
    i = bisect_right(days, d) - 1
    return [[kind, str(days[i]), fq[0] * 100 + fq[1]]] if kind and i >= 0 and days[i] >= days[-HL_REV_DAYS] else []


# ─── 第 83 輪 F82-1：每股盈餘換成最新股數（配股、面額變更、彌補虧損減資會回頭改算以前各季的 EPS，累計相減前要先換成同一個股數）───
def eps_jump(cum: dict, bal: dict, ev, a, b):
    """
    上一季 a → 本季 b 的股數倍數（會回頭改算的股本變動）；沒有或沒有把握 → None。
    r = 加權平均股數比（累計淨利 ÷ 累計 EPS）；要和下面任一項吻合才算（差 ≤ 0.1 × |m − 1| ＋ EPS 捨入誤差，捨入誤差要小於變動幅度的一半），現金增資、現金減資按天數加權，不會吻合：
      1. 事件（本季第一天～申報截止日，減資、面額變更、上櫃反推再加 EPS_EV_DAYS 天；只有現增的「權」不算）：純配股、減資、面額變更、上櫃反推 m = 前收 ÷ 參考價；
         面額變更、上櫃反推 m ≥ 1.5 時，EPS 接近 0（捨入誤差超過上面的一半）的改看季底股數比，和 m 差 10% 內也算；
         含現金的「權息」不知道配股倍數，r 在 1＋EPS_ADJ_MIN 與 m 之間就用 r；
      2. 季底股數比（權益 ÷ 每股淨值）：本站沒有 2025/10/30 以前的事件，變動 ≥ 9.5%（跨年度 ≥ 50%）才用；先看本季 ÷ 上一季，再看下一季 ÷ 本季（季底後才除權；下一季 r 沒有往同方向再變，同一次變動才不會用兩次）；
      3. 配股的「權息」而 r 比 m 還大（例如特別股股利集中在本季扣除）：下一季 ÷ 本季的季底股數比在 1＋EPS_ADJ_MIN 與 m 之間就用它，條件同上。
    """
    (na, ea), (nb, eb) = cum[a][3:], cum[b][3:]
    if None in (na, ea, nb, eb) or na * ea <= 0 or nb * eb <= 0:
        return None
    na, ea, nb, eb = map(float, (na, ea, nb, eb))
    r = nb / eb / (na / ea)
    er = r * (0.005 / abs(ea) + 0.005 / abs(eb))
    if abs(r - 1) < EPS_ADJ_MIN:
        return None
    c, top = (b[0] + b[1] // 4, b[1] % 4 + 1), 0
    sh = lambda k: float(bs_equity(bal[k])) / float(bal[k][4]) if bal.get(k) and bal[k][4] and bs_equity(bal[k]) else 0
    ok = lambda m: er < abs(m - 1) / 2 and abs(r - m) <= 0.1 * abs(m - 1) + er

    def cash(x, y, m):      # 第 262 輪 A262-1（R1374）、第 263 輪 QA262-1（R1377）：扣掉當季淨利後權益也跟著股數增加 → 拿到現金的增資，不是配股
        n = (fin_single(cum, *y) or [None] * 5)[3]
        return m > 1 and n is not None and float(bs_equity(bal[y]) - bs_equity(bal[x]) - n) > EPS_CASH * (m - 1) * float(bs_equity(bal[x]))

    lo, hi = str(date(b[0], b[1] * 3 - 2, 1)), date.fromisoformat(fin_due_dates(b[0] * 100 + b[1])[-1])
    for e in ev:
        if e["t"] not in CAP_TYPES or e.get("k") == "c" or not lo <= e["d"] <= str(hi + timedelta(days=EPS_EV_DAYS * (e["t"] in ("減", "面", "調")))):
            continue
        m = e["p"] / e["r"]
        if abs(m - 1) < EPS_ADJ_MIN:
            continue
        if e["t"] != "權息" and e.get("k") != "sc":
            # 第 226 輪 B225-1（R1258）：EPS 接近 0 時捨入誤差太大，面額變更改用季底股數驗證
            if ok(m) or m >= 1.5 and e["t"] in ("面", "調") and abs(r - m) <= 0.1 * abs(m - 1) + er and sh(a) and abs(sh(b) / sh(a) / m - 1) <= 0.1:
                return m
        elif er < (r - 1) / 2:
            if r <= m + 0.1 * (m - 1) + er:
                if not e.get("sd") and sh(a) and sh(b) and abs(r - sh(b) / sh(a)) > 0.1 * (r - 1) + er and cash(a, b, r) or sh(b) and 2 * (r - 1) < sh(c) / sh(b) - 1 <= m - 1 + 0.02:
                    continue                                    # 第 263 輪 QA262-1（R1377）：增資（官方有每千股配股數，或加權股數一次就到季底股數的是配股，不用看；後者第 265 輪 R1380）；或下一季才換股數
                return r
            top = m if e.get("k") == "s" else top
    nc, ec = cum.get(c, (None,) * 5)[3:]
    nr = float(nc) / float(ec) / (nb / eb) if nc and ec else 0
    for x, y in ((a, b), (b, c)):
        m = sh(y) / sh(x) if sh(x) else 0
        if x == b and (nr <= 0 or (nr - 1) * (m - 1) >= EPS_ADJ_MIN * abs(m - 1)):
            return None
        if m > 0 and abs(m - 1) >= (0.095 if b[1] > 1 else 0.5) and (ok(m) or x == a and 1 + EPS_ADJ_MIN <= m <= top):   # 第 263 輪 QA262-2（R1378）：每股淨值只有 2 位小數，剛好 10% 會算成 9.97%
            return None if cash(x, y, m) else m
    return m if 1 + EPS_ADJ_MIN <= m <= top else None


def eps_old(official, first, ev) -> list:
    """第 262 輪 A262-2（R1375）：EPS 換算用的事件 = 第一筆日線 first 以前的官方「權」「權息」（回補的）＋ ev；更早的減資、面額變更仍用季底股數比判斷（一起加會換算兩次）。
    上櫃「權」而每千股配股是 0 → 現金增資（k = c）。sd = 官方的每千股配股（上市沒有）。"""
    sd = {(str(e["d"]), e["t"]): e["a"][2] for e in official}
    ev = [{**e, "sd": sd.get((e["d"], e["t"]))} for e in ev]
    return [{"d": str(e["d"]), "t": e["t"], "p": e["p"], "r": e["r"], "k": "c" if e["t"] == "權" and e["a"][2] == 0 else e["k"], "sd": e["a"][2]}
            for e in sorted(official, key=lambda e: e["d"]) if e["d"] < first and e["t"] in ("權", "權息")] + ev


def eps_rebase(cum: dict, bal: dict, ev) -> tuple:
    """(換算後的 cum, [[季別, 股數倍數], ...] 舊到新)：該季起股數改變，之前各季的累計 EPS ÷ 倍數；沒有股本變動 → 值和 cum 完全相同、[]。
    沒有把握換算、但累計相減的單季 EPS 和單季淨利正負相反（差 > EPS_SIGN_TOL 元）→ 之前各季的累計 EPS 都改 None（不顯示、不比較），該季記 [季別, None]。"""
    out, adj, f, cut, ks = {}, [], 1.0, False, sorted(cum)
    for a, b in reversed(list(zip(ks, ks[1:]))):
        if m := None if cut else eps_jump(cum, bal, ev, a, b):
            f *= m
            adj.insert(0, [b[0] * 100 + b[1], float(f"{m:.3g}")])
        s = fin_single(cum, *b) if not (m or cut) and b[1] > 1 else (None,) * 5
        if None not in s[3:] and s[3] * s[4] < 0 and abs(s[4]) > EPS_SIGN_TOL:
            cut = True
            adj.insert(0, [b[0] * 100 + b[1], None])
        if cut:
            out[a] = (*cum[a][:4], None)
        elif f != 1 and cum[a][4] is not None:
            out[a] = (*cum[a][:4], cum[a][4] / Decimal(str(f)))
    return {**cum, **out}, adj


# ─── 第 10 輪 B5：季報（資料庫存累計值，這裡相減成單季；個股與選股共用）──────
def _r1(a, b):
    """a ÷ b × 100，四捨五入（ROUND_HALF_UP）到 1 位小數。"""
    return float((Decimal(a) * 100 / Decimal(b)).quantize(Decimal("0.1"), ROUND_HALF_UP))


def fin_single(cum: dict, y: int, q: int):
    """
    單季 [營收, 毛利, 營益, 淨利, EPS]：Q1 = 累計；Q2～Q4 = 本季累計 − 上一季累計（Q4 = 全年 − Q3 累計）。
    cum = {(年, 季): (營收, 毛利, 營益, 淨利, EPS)}；該季沒有 → None；上一季沒有或該欄 NULL → 該欄 None（不以累計頂替）。
    """
    cur = cum.get((y, q))
    if cur is None:
        return None
    prev = None if q == 1 else cum.get((y, q - 1))
    if q == 1:
        return list(cur)
    return [a - b if prev is not None and a is not None and b is not None else None for a, b in zip(cur, prev or (None,) * 5)]


def fin_yoy(v, base):
    """年增 %：去年同期 ≤ 0 或任一缺 → None（畫面寫「轉盈」等）。"""
    return None if v is None or base is None or base <= 0 else _r1(v - base, base)


def fin_margin(x, rev):
    """毛利率、營益率 %：單季營收 ≤ 0 或缺 → None。"""
    return None if x is None or rev is None or rev <= 0 else _r1(x, rev)


def fin_e4(cum: dict, y: int, q: int):
    """近 4 季 EPS = 本季累計 + 去年全年 − 去年同季累計（四項缺一 → None）；Q4 = 全年。"""
    if q == 4:
        return cum[(y, 4)][4] if (y, 4) in cum else None
    xs = [cum.get(k, (None,) * 5)[4] for k in ((y, q), (y - 1, 4), (y - 1, q))]
    return None if None in xs else xs[0] + xs[1] - xs[2]


def fin_top(cum: dict):
    """第 142 輪 F142-3（R722）：近 4 季 EPS 有一季占 FIN_TOP 成以上 → 那一季 YYYYQQ，其他三季合計虧損時是負的；沒有、不足四季、合計不是正數 → None。"""
    s, k = [], max(cum, default=None)
    for _ in range(4 if k else 0):
        s.append(((fin_single(cum, *k) or [None])[-1], k))
        k = prev_quarter(*k)
    if not s or None in (x[0] for x in s):
        return None
    t, (v, (y, q)) = sum(x[0] for x in s), max(s)
    return None if t <= 0 or v * 10 < t * FIN_TOP else (y * 100 + q) * (-1 if v > t else 1)


def fin_core(cum: dict) -> dict:
    """第 196 輪 A196-1（R1155）：選股欄的註記，只給一般業。nc 近 4 季（規則同 stock.js y4Src）：1 = 營業利益 ≤ 0 而淨利 > 0、2 = 淨利是營業利益 2 倍以上；nq 最新一季營業虧損而 EPS > 0 → 1。"""
    if not cum:
        return {"nc": None, "nq": None}
    y, q = max(cum)
    s, e4, y4 = fin_single(cum, y, q), fin_e4(cum, y, q), fin_sum4(cum, y, q)
    nc = None
    if y4 and y4[0] > 0 and y4[2] > 0 and (e4 is None or e4 > 0):
        nc = 1 if y4[1] <= 0 else 2 if y4[2] >= y4[1] * 2 else None
    return {"nc": nc, "nq": 1 if s[2] is not None and s[4] is not None and s[2] < 0 < s[4] else None}


def div_over(dv, ev, fin, latest_date):
    """第 196 輪 A196-2（R1156）：近一年現金股利高於近 4 季 EPS、也高於最近一次除息前一年的全年 EPS → 1（規則同 stock.js dvOver；兩邊由 test_iter196 逐檔比對）。"""
    near = lambda d: (latest_date - date.fromisoformat(d)).days < 365
    c = dv_cash(dv, latest_date)
    if not c or not fin or any(a[1] is None or a[0] > fin["q"][-1][0] - 100 for a in fin.get("adj") or []) or any(r.get("c") is None or r.get("o") is not None for r in c) \
            or any(near(e["d"]) and e["t"] != "息" and e.get("k") != "c" for e in ev):
        return None
    y = int(c[-1]["d"][:4]) - 1
    q = [r[1] for r in fin["q"] if r[0] // 100 == y and r[1] is not None]
    return 1 if len(q) == 4 and fin.get("e4") is not None and sum(r["c"] for r in c) - max(sum(q), fin["e4"]) >= 0.01 else None


def fin_stock(cum: dict, tbl: str, seen):
    """stocks/{代號}.json 的 fin；沒有任何季報 → None。q：近 8 季（有累計值的季別，舊到新）[季別, 單季 EPS, EPS 年增, 毛利率, 營益率, 單季營收, 去年同季單季 EPS]。"""
    if not cum:
        return None
    y, q = max(cum)
    keys, k = [], (y, q)
    for _ in range(FIN_QUARTERS):
        keys.append(k)
        k = prev_quarter(*k)
    rows, nm = [], []
    for yy, qq in reversed(keys):
        if (yy, qq) not in cum:
            continue
        s, b = fin_single(cum, yy, qq), fin_single(cum, yy - 1, qq)
        rows.append([yy * 100 + qq, _f(s[4]), fin_yoy(s[4], b and b[4]), fin_margin(s[1], s[0]), fin_margin(s[2], s[0]), s[0],
                     _f(b and b[4])])   # 第 10 輪 QA-01：去年同季單季 EPS（前 4 季的去年同季不在 q 內，畫面靠它判斷「轉盈」）
        nm.append(fin_margin(s[3], s[0]))   # 第 23 輪 F23-2：稅後淨利率 = 單季歸屬母公司淨利 ÷ 單季營收
    e, eb = cum[(y, q)][4], cum.get((y - 1, q), (None,) * 5)[4]
    return {"t": tbl, "q": rows, "c": {"e": _f(e), "ey": fin_yoy(e, eb), **({"fs": str(seen)} if seen else {})},
            "e4": _f(fin_e4(cum, y, q)), "e4p": _f(fin_e4(cum, y - 1, q)), **({"nm": nm} if tbl == "ci" else {})}   # nm 和 q 逐季對齊，只有一般業


def fin_screen(cum: dict) -> dict:
    """screen.json 的季報欄（最新一季）：eq 單季 EPS、ey 年增 %、e4 近 4 季、gm 毛利率、gmy 毛利率年增（百分點）、fq 季別、eh 創 N 季新高。"""
    if not cum:
        return dict.fromkeys(("eq", "ey", "e4", "gm", "gmy", "fq", "eh"))
    y, q = max(cum)
    s, b = fin_single(cum, y, q), fin_single(cum, y - 1, q)
    gm, gmb = fin_margin(s[1], s[0]), b and fin_margin(b[1], b[0])
    eh, k = 0, prev_quarter(y, q)          # 單季 EPS 高於之前連續 eh 季
    while s[4] is not None and (p := fin_single(cum, *k)) and p[4] is not None and p[4] < s[4]:
        eh += 1
        k = prev_quarter(*k)
    return {"eq": _f(s[4]), "ey": fin_yoy(s[4], b and b[4]), "e4": _f(fin_e4(cum, y, q)), "gm": gm,
            "gmy": _f(gm - gmb, 1) if gm is not None and gmb is not None else None, "fq": y * 100 + q, "eh": eh}


def fin_progress(counts: dict, d):
    """今日頁一行：資料日在季報窗口內、當季已有資料時 {q, n: {市場: 家數}, p: {市場: 前一季家數}}；否則 None。"""
    fq = fin_quarter_for(d)
    if not fq:
        return None
    n = {m: counts.get((*fq, m), 0) for m in ("TWSE", "TPEx")}
    if not any(n.values()):
        return None
    pq = prev_quarter(*fq)
    return {"q": fq[0] * 100 + fq[1], "n": n, "p": {m: counts.get((*pq, m), 0) for m in ("TWSE", "TPEx")}}


# ─── 第 14 輪 F14-1、F14-2、F14-4：基期與截止日（另立函式：舊測試逐鍵比對 revenue_stats、fin_screen、fin_progress 的回傳值）───
def rev_base(rows):
    """去年同月營收（千元）：rows = _revenue_rows 的輸出，取最新一個月 (y, m) 的 (y−1, m)；沒有該月或沒有營收 → None。"""
    if not rows:
        return None
    y, m = rows[-1][:2]
    return next((r[2] for r in rows if r[0] == y - 1 and r[1] == m), None)


def fin_base(cum: dict):
    """最新一季的去年同季單季 EPS（和個股 fin.q 每列第 7 欄同一口徑）；沒有季報或去年同季算不出 → None。"""
    if not cum:
        return None
    y, q = max(cum)
    b = fin_single(cum, y - 1, q)
    return _f(b and b[4])


def fin_cum_base(cum: dict):
    """第 15 輪 F15-1：最新一季的去年同期累計 EPS（fin.c.eb，和 c.ey 同一個基期）；沒有季報或沒有去年同期 → None。"""
    if not cum:
        return None
    y, q = max(cum)
    return _f(cum.get((y - 1, q), (None,) * 5)[4])


def fin_due_dates(qk: int) -> list:
    """季別 YYYYQQ 的申報截止日 [一般業, 金融業]（health.FIN_DUE；Q4 在次年）。"""
    y, q = divmod(qk, 100)
    return [str(date(y + (q == 4), *md)) for md in FIN_DUE[q]]


def _load_financials(cur) -> tuple:
    """({代號: {(年, 季): (營收, 毛利, 營益, 淨利, EPS)}}, {代號: (最新一季業別, 最新一季 first_seen)}, {(年, 季, 市場): 家數},
    第 22 輪：{代號: {(年, 季): (first_seen, created_at)}})。"""
    fin, meta, counts, seen_at = defaultdict(dict), {}, Counter(), defaultdict(dict)
    for code, mkt, y, q, tbl, *vals, seen, created in cur.execute("""
        SELECT s.stock_code, s.market_type, f.fin_year, f.fin_quarter, f.industry_tbl,
               f.revenue, f.gross_profit, f.op_income, f.net_income, f.eps, f.first_seen, f.created_at
        FROM quarterly_financials f JOIN stocks s ON s.stock_id = f.stock_id
        ORDER BY s.stock_code, f.fin_year, f.fin_quarter"""):
        fin[code][(y, q)] = tuple(vals)
        meta[code] = (tbl, seen)
        counts[(y, q, mkt)] += 1
        seen_at[code][(y, q)] = (seen, created)
    return fin, meta, counts, seen_at


# ─── 第 52 輪 F52-4：資產負債表（ROE、負債比、每股淨值；和季報卡同一季 = max(cum)；fin_e4、fin_stock、fin_screen 不改）───
def fin_ni4(cum: dict, y: int, q: int):
    """近 4 季歸屬母公司淨利（千元）= 本季累計 + 去年全年 − 去年同季累計（缺一 → None）；Q4 = 全年。"""
    if q == 4:
        return cum[(y, 4)][3] if (y, 4) in cum else None
    xs = [cum.get(k, (None,) * 5)[3] for k in ((y, q), (y - 1, 4), (y - 1, q))]
    return None if None in xs else xs[0] + xs[1] - xs[2]


def fin_sum4(cum: dict, y: int, q: int):
    """第 195 輪 A195-1（R1147）：近 4 季 [營收, 營業利益, 淨利]（千元）= 本季累計 + 去年全年 − 去年同季累計；任何一項缺 → None。"""
    ks = [(y, 4)] if q == 4 else [(y, q), (y - 1, 4), (y - 1, q)]
    rows = [cum.get(k) for k in ks]
    if None in rows or any(r[i] is None for r in rows for i in (0, 2, 3)):
        return None
    return [r[0] if q == 4 else r[0] + r[1] - r[2] for r in ([x[i] for x in rows] for i in (0, 2, 3))]


def bs_equity(row):
    """權益：歸屬母公司業主權益；官方「--」（個體報表公司）→ 權益總計。row = (資產, 負債, 母公司權益, 權益總計, 每股淨值) 或 None。"""
    return None if row is None else row[2] if row[2] is not None else row[3]


def bs_roe(cum: dict, bal: dict, y: int, q: int) -> tuple:
    """(ROE %, 原因)：近 4 季淨利 ÷（一年前同季底 + 本季底權益）÷ 2；依序 c 本季沒有權益、a 沒有一年前同季權益、i 近 4 季淨利不足、e 平均 ≤ 0。"""
    e1 = bs_equity(bal.get((y, q)))
    if e1 is None:
        return None, "c"
    e0 = bs_equity(bal.get((y - 1, q)))
    if e0 is None:
        return None, "a"
    ni = fin_ni4(cum, y, q)
    if ni is None:
        return None, "i"
    if e0 + e1 <= 0:
        return None, "e"
    return _r1(ni * 2, e0 + e1), None


def bs_dr(row):
    """負債比 % = 負債 ÷ 資產；資產 None 或 ≤ 0、負債 None → None；> 100 照實。"""
    return None if row is None or row[0] is None or row[0] <= 0 or row[1] is None else _r1(row[1], row[0])


def bs_stock(cum: dict, bal: dict, tbl: str):
    """stocks/{代號}.json 的 bs：q、roe、roep、rn、（一般業）dr、drp、bv、bvp（第 77 輪：ROE 全部業別都算）；沒有季報、沒有資料表、該季沒有資產負債表 → None。"""
    if not cum or not bal or max(cum) not in bal:
        return None
    y, q = max(cum)
    row, p = bal[(y, q)], bal.get((y - 1, q))
    roe, rn = bs_roe(cum, bal, y, q)
    out = {"q": y * 100 + q, "roe": roe, "roep": bs_roe(cum, bal, y - 1, q)[0], **({"rn": rn} if rn else {})}
    if tbl == "ci":
        out.update(dr=bs_dr(row), drp=bs_dr(p))
    out.update(bv=_f(row[4]), bvp=_f(p and p[4]))
    return out


def bs_screen(cum: dict, bal: dict, tbl: str) -> dict:
    """screen.json 的 roe、dr（同 bs_stock 的最新一季）；沒有資料、非一般業的 dr → None。"""
    b = bs_stock(cum, bal, tbl) or {}
    return {"roe": b.get("roe"), "dr": b.get("dr")}


def bs_trend(cum: dict, bal: dict, tbl: str, qs: list) -> dict:
    """第 63 輪 F63-2：個股 bt（和 fin.q 逐季對齊的 ROE、負債比、每股淨值；第 77 輪起非一般業有 roe、bv）。"""
    rows = [bal.get(divmod(k, 100)) for k in qs]
    return {"roe": [bs_roe(cum, bal, *divmod(k, 100))[0] for k in qs], **({"dr": [bs_dr(r) for r in rows]} if tbl == "ci" else {}),
            "bv": [_f(r and r[4]) for r in rows]}


def bt_stock(cum: dict, bal: dict, tbl: str) -> dict:
    """第 75 輪 F75-2：個股 bt = {q, roe, dr, bv}；q = 最新一季（同 bs.q）往前 BT_QUARTERS 個日曆季中有資產負債表的季別（舊到新），各陣列和 q 逐季對齊。"""
    k, qs = max(cum), []
    for _ in range(BT_QUARTERS):
        if k in bal:
            qs.insert(0, k[0] * 100 + k[1])
        k = prev_quarter(*k)
    return {"q": qs, **bs_trend(cum, bal, tbl, qs)}


def bs_note(exists: bool, bs: dict) -> str:
    """匯出 📌 一行：最多檔的季別、bs 檔數、ROE（全部業別）與負債比（一般業）有值的檔數。"""
    if not exists:
        return "  📌 資產負債表：尚未建立 quarterly_balance（請執行 setup-db），bs、roe、dr 不輸出"
    top, ci = Counter(b["q"] for b in bs.values()).most_common(1), [b for b in bs.values() if "dr" in b]
    return (f"  📌 資產負債表 {f'{top[0][0] // 100}Q{top[0][0] % 100}' if top else '--'}：個股 {len(bs):,} 檔；"
            f"ROE {sum(b['roe'] is not None for b in bs.values()):,}／{len(bs):,} 檔、一般業負債比 {sum(b['dr'] is not None for b in ci):,}／{len(ci):,} 檔")


def _load_news(cur, since):
    """第 53 輪 F53-4：since 之後的重大訊息（新到舊；同一秒依代號、寫入順序）。只有 SELECT；呼叫端先確認表存在。"""
    return cur.execute("SELECT market, code, name, speak_date, speak_time, subject FROM material_news WHERE speak_date >= ? "
                       "ORDER BY speak_date DESC, speak_time DESC, code, id", since).fetchall()


def unescape(s: str) -> str:
    """第 145 輪 F145-3（R755）：官方文字裡的 &#12040; 這類代碼換回字；部首字（⼈、⾦）與 ㇐ 換成一般字，網站搜尋與法說會比對才對得到。
    只換有分號、認得的代碼，只解一次；< > 等符號由網站輸出時跳脫。資料庫照存原文。"""
    def one(m):
        c = html.unescape(m[0])
        return {"\xa0": " ", "\u200e": "", "\u31d0": "一"}.get(c, unicodedata.normalize("NFKC", c) if "\u2e80" <= c <= "\u2fdf" else c)
    return re.sub(r"&(?:#\d+|#[xX][0-9a-fA-F]+|[A-Za-z]+);", one, s)


def mn_line(s: str) -> str:
    """第 53 輪 QA53-01：去掉官方主旨的排版換行（\\r\\n）；英數字之間留一個空白，其他直接接上。資料庫照存原文。"""
    return re.sub(r"\s*[\r\n]+\s*", "", re.sub(r"(?<=[A-Za-z0-9])\s*[\r\n]+\s*(?=[A-Za-z0-9])", " ", unescape(s))).strip()


def mn_export(rows, mks: dict, latest_date: date, closed) -> tuple:
    """
    第 53 輪 F53-4：重大訊息 → (各市場 {"f", "w", "x"}, {代號: [[發言日, "HH:MM", 主旨]]}, latest.mn 或 None)。
    mks = news_state 的第二項；w = 資料日 − 29 天；x = w 起漏收的交易日。不輸出條款。latest.mn 只放最新一個「交易日」發言日的列（D236）。
    """
    w = latest_date - timedelta(days=29)
    base = {mk: {"f": str(f), "w": str(w), "x": [str(d) for d in news_gaps(c, f, l, w, closed)]} for mk, (f, l, c, _) in mks.items()}
    by_code = defaultdict(list)
    for mk, code, name, d, t, s in rows:
        if d >= w:
            by_code[code].append([str(d), f"{t:%H:%M}", mn_line(s)])
    days = [r[3] for r in rows if r[3] >= w and is_trading_day(r[3], closed)]
    if not days:
        return base, dict(by_code), None
    d = max(days)
    top = [r for r in rows if r[3] == d]
    return base, dict(by_code), {"d": str(d), "f": {mk: b["f"] for mk, b in base.items()}, "x": {mk: b["x"] for mk, b in base.items()},
                                 "n": {mk: sum(r[0] == mk for r in top) for mk in base},
                                 "r": [[code, mk, f"{t:%H:%M}", mn_line(s), name] for mk, code, name, _, t, s in top]}


def mn_ended(rows, w: date) -> dict:
    """第 173 輪 QA170-3（R1030）：{代號: [發言日, "HH:MM", 主旨]}，w 之前最近一則「終止上市（櫃）或停止買賣」的公告；公司債、權證、特別股、子公司的不算（同 stock.js goneMn）。rows 新到舊。"""
    out = {}
    for _, code, _, d, t, s in rows:
        s = mn_line(s)
        if d < w and code not in out and re.search("終止上[市櫃]|停止買賣", s) and not re.search("子公司|公司債|權證|特別股", s):
            out[code] = [str(d), f"{t:%H:%M}", s]
    return out


def mn_swap(rows, last: str, ev):
    """第 187 輪 U187-B2（R1107）：停止交易的股票，近 60 天「減資換股、面額變更」最近一則公告 [發言日, 主旨, 1]；沒有就 None。rows = 同一檔的 [(發言日, 主旨)]，新到舊。
    規則同 stock.js goneMn：最後成交日（含）以前就公告過，而且公告以後沒有減資、面額變更事件（含本站反推的「調」）。"""
    R = [(str(d), s) for d, s in rows if re.search("減資.*換[股發]|換[股發].*減資|面額.*變更|變更.*面額", s) and not re.search("子公司|公司債|權證|特別股|限制員工|庫藏股|買回", s)]
    if not R or R[-1][0] > last or any(e["t"] in ("減", "面", "調") and e["d"] >= R[-1][0] for e in ev):
        return None
    return [*R[0], 1]


def news_note(news, base: dict, mn) -> str:
    """第 53 輪 F53-4：匯出 📌 一行。news = news_state 的結果。"""
    ok, mks = news
    if not ok:
        return "  📌 重大訊息：尚未建立 material_news（請執行 setup-db），mn 不輸出"
    if not mks:
        return "  📌 重大訊息：material_news 還沒有資料，mn 不輸出"
    one = lambda mk, label: f"{label} {mks[mk][0]} 起 {mks[mk][3]:,} 筆" if mk in mks else f"{label} 尚無資料"
    gap = lambda mk, label: f"{label} {len(base[mk]['x'])} 天" if mk in base else f"{label} --"
    return (f"  📌 重大訊息：{one('TWSE', '上市')}、{one('TPEx', '上櫃')}；最新發言日 {mn['d'] if mn else '--'}；"
            f"近 30 天漏收 {gap('TWSE', '上市')}、{gap('TPEx', '上櫃')}")


def mn_method(rows, w: date) -> dict:
    """第 271 輪 A271-3（R1393）：w（含）以後主旨寫「變更交易方法」的最近一則 {代號: [發言日, 主旨]}；只引用原文，不判斷現在是否仍適用。rows = _load_news。"""
    o = {c: [str(d), t] for _, c, _, d, _, s in sorted(rows, key=lambda r: (r[3], r[4])) if d >= w and re.search("變更交易方法|普通交易方法|普通交割", t := mn_line(s))}
    return {c: x for c, x in o.items() if not re.search("恢復|取消變更", x[1])}      # 第 272 輪 QA271-2（R1399）：最近一則是恢復的不引用


def mn_recent(rows: dict, mn) -> dict:
    """第 56 輪 F56-1（R127～R129）：{代號: [最近發言日, 近 7 天則數]}。rows = mn_export 的第二項（新到舊）；近 7 天 = 發言日 ≥ latest.mn.d − 6 日（晚於 latest.mn.d 的週末公告也算）；0 則不列；mn 為 None → {}。"""
    if not mn:
        return {}
    w = str(date.fromisoformat(mn["d"]) - timedelta(days=6))
    return {c: [r[0][0], n] for c, r in rows.items() if (n := sum(x[0] >= w for x in r))}


IR_DROP = re.compile("取消(?!.{0,6}(?:交通|接駁)|.*改.{0,4}(?:線上|視訊))|停辦|終止|中止|暫停|撤銷|不克")   # 不再舉辦；只取消接駁、改線上舉辦的照常
IR_MOVE = re.compile("延期|延後|順延|提前|改期|(?<!地點)改至")            # 換日子（地點改至…不算）
IR_FIX = re.compile("更正|更新|變更|異動|取消|改至")                     # 可能換日子，也可能只改地點、連結


def ir_export(rows, latest_date: date) -> dict:
    """
    第 143 輪 F142-4（R731～R735）：{代號: [[法說會日期, 發言日]]}，只留資料日之後的，依日期。rows = [(代號, 發言日, 事實發生日, 主旨)]，舊到新。
    同一天多則算一場。取消、改期、更正：日期對得到先前的公告就改那一場；對不到就把先前的都拿掉（不知道是哪一場，寧可少列）。代子公司公告的不算。
    """
    out = defaultdict(dict)
    for code, said, d, s in rows:
        if re.match("(公告)?(本公司)?代", s):
            continue
        own, off = out[code], IR_DROP.search(s) or IR_MOVE.search(s)
        if off and d in own:
            del own[d]                                         # 改期公告仍寫原日期：新日期不明，也不列
            continue
        if off or IR_FIX.search(s) and d and d > said and d not in own:
            own.clear()
        if d and not IR_DROP.search(s):
            own[d] = said
    return {c: r for c, own in sorted(out.items()) if (r := [[str(d), str(t)] for d, t in sorted(own.items()) if d > latest_date])}


def _load_dt(cur, since):
    """第 55 輪 F55-4：表不存在 → None；否則 ({市場: (最新當沖日, fin, 官方比重)}, {代號: {日期: (當沖股數, 買方, 賣方, 註記)}})，股票與 ETF 同一個 dict。"""
    if cur.execute("SELECT OBJECT_ID('day_trade_market')").fetchone()[0] is None:
        return None
    top = {m: (d, int(fin), float(vp)) for m, d, fin, vp in cur.execute("""
        SELECT market, trade_date, fin, vol_pct FROM day_trade_market x
        WHERE trade_date = (SELECT MAX(y.trade_date) FROM day_trade_market y WHERE y.market = x.market)""")}
    rows = defaultdict(dict)
    for code, d, *r in cur.execute("""
        SELECT s.stock_code, x.trade_date, x.dt_volume, x.buy_value, x.sell_value, x.no_sell_first
        FROM day_trades x JOIN stocks s ON s.stock_id = x.stock_id WHERE x.trade_date >= ?
        UNION ALL
        SELECT e.etf_code, x.trade_date, x.dt_volume, x.buy_value, x.sell_value, x.no_sell_first
        FROM etf_day_trades x JOIN etfs e ON e.etf_id = x.etf_id WHERE x.trade_date >= ?""", since, since):
        rows[code][d] = tuple(r)
    return top, rows


def dt_net(rows) -> dict | None:
    """第 188 輪 A188-2（R1113）：當沖價差合計。rows = [(日期, 市場, 買方金額, 賣方金額)]；只算兩市都有的日子 → {d, n: [1 日, 近 20 日] 賣 − 買（億）, p: 占買方金額 %, m: 天數}。"""
    D = defaultdict(dict)
    for d, m, b, s in rows:
        D[d][m] = (int(b), int(s))
    ds = sorted(d for d, x in D.items() if len(x) == 2)[-20:]
    if not ds:
        return None
    f = lambda q: [sum(x[i] for d in q for x in D[d].values()) for i in (0, 1)]
    A = [f(ds[-1:]), f(ds)]
    return {"d": str(ds[-1]), "m": len(ds), "n": [round((s - b) / YI, 1) for b, s in A], "p": [round((s - b) / b * 100, 2) for b, s in A]} if all(b for b, _ in A) else None


def dt_stock(d_, v, rows: dict, top, days=()):
    """
    第 55 輪 F55-4：個股／ETF 的 dt。d_、v：行情日期與成交股數；rows：該檔 {日期: (當沖股數, 買方, 賣方, 註記)}；top：(該市場最新當沖日, fin)。
    比例 = 當沖股數 ÷ 成交股數 × 100（2 位；沒有當沖列、成交 0 或 None → None）；r5、r20 = 有比例的日子合計相除（D271）。dd 為空 → None。
    第 172 輪（R1026）：days = 全市場交易日，r5、r20 只算市場最近 5、20 個交易日；停牌過的股票不往前多加幾天。
    """
    d, fin = top[:2]
    ix = [i for i, x in enumerate(d_) if x <= d][-20:]
    if not ix or d_[-1] < d:                                   # 第 56 輪 D278（R132）：最後一筆行情早於當沖日（停止交易）也不輸出
        return None
    r = lambda i: round(rows[d_[i]][0] / v[i] * 100, 2) if d_[i] in rows and v[i] else None

    def span(js):
        ok = [i for i in js if r(i) is not None]
        return (round(sum(rows[d_[i]][0] for i in ok) / sum(v[i] for i in ok) * 100, 2) if ok else None), len(ok)
    md = [x for x in days if x <= d]
    near = lambda n: [i for i in ix[-n:] if not md or d_[i] >= md[-n:][0]]
    (r5, n5), (r20, n20), j = span(near(5)), span(near(20)), ix[-1] if d_[ix[-1]] == d else None
    out = {"d": str(d), "fin": fin, "dd": [str(d_[i]) for i in ix], "rr": [r(i) for i in ix], "r": None if j is None else r(j),
           "t": lots(v[j]) if j is not None and v[j] else None, "r5": r5, "n5": n5, "r20": r20, "n20": n20,
           "ra": [r(i) for i in range(len(d_))]}             # 第 61 輪 F61-1：對齊 prices.d 的全期當沖比率（籌碼分頁圖跟圖表區間）
    if d in rows:
        x = rows[d]
        out.update({"v": lots(x[0]), "b": round(x[1] / YI, 2), "s": round(x[2] / YI, 2), **({"ns": 1} if x[3] else {})})
    return out


def dt_note(top, seen) -> str:
    """第 55 輪 F55-4：匯出 📌 一行。seen = [(市場, 代號, 比例)]：最新當沖日有比例的股票與 ETF。"""
    if top is None:
        return "  📌 當沖：尚未建立 day_trades（請執行 setup-db），當沖資料不輸出"
    one = lambda m, label: (f"{label} {top[m][0]}（{sum(x[0] == m for x in seen):,} 檔，{'最終版' if top[m][1] else '參考值'}）"
                            if m in top else f"{label} --")
    over = [c for _, c, r in seen if r > 100]
    return f"  📌 當沖 {one('TWSE', '上市')}、{one('TPEx', '上櫃')}" + (f"；⚠️ 比例超過 100%：{len(over)} 檔（{'、'.join(over[:5])}）" if over else "")


def _load_profile(cur):
    """第 59 輪 F59-3：company_profile 全部列；資料表不存在（還沒 setup-db）→ None。"""
    if cur.execute("SELECT OBJECT_ID('company_profile')").fetchone()[0] is None:
        return None
    return cur.execute("""
        SELECT code, market, full_name, founded, listed, capital, par_text, par, preferred,
               chairman, president, spokesman, spokes_title, website, foreign_reg, out_date
        FROM company_profile""").fetchall()


def full_names(co, snap) -> dict:
    """第 198 輪 B198-1（R1164）：{代號: 公司全名}，去掉「股份有限公司」「(股)公司」，控股用簡寫；簡稱已經包含的不輸出。"""
    f = {c: re.sub(r"(股份)?有限公司|\(股\)公司", "", co[c]["n"]).replace("金融控股", "金控").replace("投資控股", "投控").strip() for c in snap if (co.get(c) or {}).get("n")}
    return {c: x for c, x in f.items() if x and x not in snap[c]["n"]}


def profile_export(rows):
    """
    第 59 輪 F59-3：company_profile 列 → ({代號: co}, {代號: listed}, {市場: 最新出表日})。co 的值為 NULL 的鍵不輸出；
    pv（面額原文）只在不是新台幣 10 元時、ps（特別股）只在 > 0 時輸出。統編、私募股數、地址不輸出。
    """
    co, listed, out = {}, {}, {}
    for code, mk, n, f, l, cap, pvt, pv, ps, ch, pr, sp, st, w, fr, d in rows or ():
        x = {"n": n, "f": f and str(f), "l": l and str(l), "c": cap, "pv": pvt if pvt and pv != 10 else None,
             "ps": ps if ps and ps > 0 else None, "ch": ch, "pr": pr, "sp": sp, "st": st, "w": w, "fr": fr, "d": str(d)}
        co[code] = {k: v for k, v in x.items() if v is not None}
        if l is not None:
            listed[code] = l
        out[mk] = max(out.get(mk, d), d)
    return co, listed, out


def co_note(exists: bool, n: int, out: dict, j: int) -> str:
    """第 59 輪 F59-3：匯出 📌 一行。n = 寫出 co 的個股檔數、out = {市場: 最新出表日}、j = 快照中沒有 listed（走退回條件）的股票數。"""
    if not exists:
        return "  📌 公司基本資料：尚未建立 company_profile（請執行 setup-db），co 不輸出，新上市判斷沿用本站日線"
    if not out:
        return "  📌 公司基本資料：company_profile 還沒有資料，co 不輸出，新上市判斷沿用本站日線"
    o = lambda m: out[m].strftime("%m/%d") if m in out else "--"
    return f"  📌 公司基本資料：個股 {n:,} 檔有 co（出表 上市 {o('TWSE')}、上櫃 {o('TPEx')}）；新上市判斷沿用本站日線 {j:,} 檔"


def nl_map(rows):
    """第 91 輪 F87-7：health.newlisting_rows 的列 → {代號: {上市日: (承銷價, 備註)}}；None（表不存在）→ None。"""
    if rows is None:
        return None
    nl = defaultdict(dict)
    for code, d, p, note, _ in rows:
        nl[code][d] = (p, note)
    return nl


def ipo_export(market, listed, d_, c, chg, nl, ev_dates, latest_date, closed):
    """
    第 91 輪 F87-7（R458～R462）：co.ip = {p 價格, d 最後成交日, c 收盤, x 期間有除權息或減資}；不輸出 → None。
    只在上市（櫃）未滿 1 年（年數同 stock.js coYears、以資料日計）。上市 p = new_listing 同一上市日的承銷價（備註含「轉」不輸出）；
    上櫃 p = 本站第一筆日線的收盤 − 漲跌，必須 > 0；第一筆日線不早於官方上櫃日，兩者之間（不含第一筆那天）沒有交易日（第 92 輪 R466；closed = 休市日）。
    """
    if listed is None or listed > latest_date or latest_date.year - listed.year - ((latest_date.month, latest_date.day) < (listed.month, listed.day)) >= 1:
        return None
    if market == "TWSE":
        p, note = nl.get(listed, (None, None))
        if p is None or "轉" in (note or ""):
            return None
    else:
        if d_[0] < listed or trading_days(listed, d_[0] - timedelta(days=1), closed) or c[0] is None or chg[0] is None or c[0] - chg[0] <= 0:
            return None
        p = c[0] - chg[0]
    out = {"p": float(p)}
    j = next((k for k in range(len(c) - 1, -1, -1) if c[k] is not None), None)
    if j is not None:
        out.update(d=str(d_[j]), c=float(c[j]))
        if any(listed < e <= d_[j] for e in ev_dates):
            out["x"] = 1
    return out


def ipo_note(nl, n: dict) -> str:
    """第 91 輪 F87-7：匯出 📌 一行。nl = nl_map 的結果（None = 表不存在），n = {市場: 有 ip 的個股檔數}。"""
    if nl is None:
        return f"  📌 承銷價：尚未建立 new_listing（請執行 setup-db），上市不輸出承銷價；上櫃首日參考價 {n['TPEx']} 檔"
    return f"  📌 承銷價：上市 {n['TWSE']} 檔、上櫃首日參考價 {n['TPEx']} 檔（最近上市公司 {sum(map(len, nl.values())):,} 列）"


def _load_balance(cur):
    """{代號: {(年, 季): (資產, 負債, 母公司權益, 權益總計, 每股淨值)}}；資料表不存在 → None。"""
    if cur.execute("SELECT OBJECT_ID('quarterly_balance')").fetchone()[0] is None:
        return None
    bal = defaultdict(dict)
    for code, y, q, *vals in cur.execute("""
        SELECT s.stock_code, b.fin_year, b.fin_quarter, b.total_assets, b.total_liab, b.parent_equity, b.total_equity, b.bvps
        FROM quarterly_balance b JOIN stocks s ON s.stock_id = b.stock_id"""):
        bal[code][(y, q)] = tuple(vals)
    return bal


def screen_chip(fhr, sh, fhd, shd):
    """第 88 輪 F87-5b（R436）：screen.json 的 fh = 該市場最新外資持股日（fhd）的外資持股比率 %、kh = 最新股權分散週（shd）持股超過 1,000 張的比率 %（sh["k"]）；沒有那天的資料 → None。"""
    return {"fh": (fhr or {}).get(fhd), "kh": sh["k"][-1] if sh and sh["d"] and sh["d"][-1] == shd else None}


def week4(sh_stock, shd):
    """第 150 輪 C148-4（R816）：全市場 4 週前的那一週（同個股頁的「4週」；第 249 輪 R1344：比週次，不比差幾天，農曆年那週只有週一交易也對得到）；那一週沒收到 → None。"""
    return next((d for d in sorted({d for x in sh_stock.values() for d in x["d"]}) if (week_of(date.fromisoformat(shd)) - week_of(date.fromisoformat(d))).days == 28), None)


def share_d4(sh, d0, d1, t0, t1):
    """
    第 150 輪 C148-4（R816、R817）：screen.json 的 kh4 = 持股超過 1,000 張比率 d1 週 − d0 週（百分點，同個股頁的「4週」）。
    任一週沒有資料（新上市、異常週）→ None；t0、t1 = 兩週的集保庫存合計，差 SH_ADJ 以上（面額變更、減資、增資、新股存入）→ None。
    """
    if not sh or not d0 or not {d0, d1} <= set(sh["d"]) or abs(t1 - t0) >= SH_ADJ * t0:
        return None
    return round(sh["k"][sh["d"].index(d1)] - sh["k"][sh["d"].index(d0)], 2)


def share_skip(sh, tot):
    """第 155 輪 E154-1（R886）：個股 sh 的 q = {"1"|"4": 集保庫存合計和 1、4 週前比的變動 %}，只列差 SH_ADJ 以上的（同 kh4 的規則，網站不列比例的變化）。tot = {週: 集保庫存合計}；週的找法同網站（比週次）。"""
    d1, out = sh["d"][-1], {}
    for k in (1, 4):
        d0 = next((d for d in sh["d"] if (week_of(date.fromisoformat(d1)) - week_of(date.fromisoformat(d))).days == 7 * k), None)
        if d0 and abs(tot[d1] - tot[d0]) >= SH_ADJ * tot[d0]:
            out[str(k)] = round((tot[d1] / tot[d0] - 1) * 100, 1)
    return out


def etf_size(code, px, sp, tot, d1, d0):
    """
    第 155 輪 E154-2（R888～R890）：latest.json ETF 列的 sz 規模（估，億）= d1 週集保單位數 × 那天（沒有成交用之前最近）的收盤；su = 單位數 4 週變化 %（d0 週起，分割、合併先換算）。
    外幣計價（代號 K、C 結尾）、沒有那一週的資料、d1 前 7 天內剛分割（集保約晚 2 個交易日，單位數可能還沒換）→ {}。
    """
    c, t1, t0 = last_close(px, d1), tot.get((code, str(d1))), tot.get((code, str(d0)))
    if code[-1] in "KC" or not c or not t1 or any(d1 - timedelta(days=7) < s <= d1 for s, _, _ in sp):
        return {}
    n = prod(m for s, m, _ in sp if d0 and str(d0) < str(s) <= str(d1))
    return {"sz": round(t1 * c / YI, 2), **({"su": round((t1 / (t0 * n) - 1) * 100, 1)} if t0 else {})}


def screen_build(rows, head):
    """screen.json：欄式。rows：{代號: {SCREEN_KEYS…}}（依代號排序）；head：d、fd、md、sd（第 11 輪：各市場借券資料日）。rmd = 各營收月份的檔數。"""
    codes = sorted(rows)
    rmd = Counter(rows[c]["rm"] for c in codes if rows[c]["rm"] is not None)
    fqd = Counter(rows[c]["fq"] for c in codes if rows[c].get("fq") is not None)        # 第 10 輪：各季報季別的檔數
    return {**head, "rmd": {str(k): v for k, v in sorted(rmd.items(), reverse=True)},
            "fqd": {str(k): v for k, v in sorted(fqd.items(), reverse=True)}, "codes": codes,
            **{k: [rows[c][k] for c in codes] for k in SCREEN_KEYS}}


def _load_breadth(cur, d):
    """官方漲跌家數：{市場: {up, ul（漲停）, dn, dl（跌停）, fl（平盤）, nt（未成交）}}，只取資料日當天。"""
    return {m: dict(zip(("up", "ul", "dn", "dl", "fl", "nt"), v)) for m, *v in cur.execute(
        "SELECT market, up, up_limit, down, down_limit, flat, no_trade FROM market_breadth WHERE trade_date = ?", d)}


def _load_chains(cur):
    """回傳 ({產業鏈: [代號...]}, {代號: [[產業鏈, 區段, [細項...]], ...]}, {產業鏈: {區段: {細項: [代號...]}}})；沒有細項的公司放在細項 ''。"""
    groups, tags, tree = defaultdict(list), defaultdict(dict), defaultdict(dict)
    for chain, seg, sub, code in cur.execute("""
        SELECT chain_name, segment_name, sub_name, stock_code FROM industry_chains
        ORDER BY chain_id, segment_id, sub_id"""):
        if code not in groups[chain]:
            groups[chain].append(code)
        seg, sub = unescape(seg or ""), unescape(sub or "")     # 第 145 輪 F145-3
        subs = tags[code].setdefault((chain, seg), [])
        if sub and sub not in subs:
            subs.append(sub)
        if code not in (cs := tree[chain].setdefault(seg, {}).setdefault(sub, [])):
            cs.append(code)
    return dict(groups), {c: [[ch, seg, subs] for (ch, seg), subs in t.items()] for c, t in tags.items()}, tree


def chain_subs(flows, tree, live):
    """第 153 輪 A148-5：產業鏈每一條加 sub = {區段: {細項: [codes 的序號...]}}，順序同官方；只放最新行情有的股票，沒有成分股的不輸出。"""
    for g in flows:
        at = {c: i for i, c in enumerate(g["codes"]) if c in live}
        sub = {seg: {s: [at[c] for c in cs if c in at] for s, cs in m.items() if at.keys() & set(cs)} for seg, m in tree[g["name"]].items()}
        g["sub"] = {seg: m for seg, m in sub.items() if m}
    return flows


def _load_futures(cur, commodity="TX"):
    """近月連續日 K（日盤）＋最近一次夜盤。近月 = 當天有成交價的最近到期月份。"""
    near = {}
    for r in cur.execute("""
        SELECT trade_date, session, contract_month, open_price, high_price, low_price, close_price,
               change, volume, open_interest
        FROM futures_daily_prices
        WHERE commodity_id = ? AND close_price IS NOT NULL
        ORDER BY trade_date, session, contract_month""", commodity):
        near.setdefault((r[0], r[1]), r)     # 同日同時段第一筆 = 最近月份
    day = [v for (d, s), v in sorted(near.items()) if s == "DAY"]
    night = [v for (d, s), v in sorted(near.items()) if s == "NIGHT"]
    if not day:
        return None
    n = night[-1] if night else None
    return {
        "id": commodity, "name": "台指期近月",
        "d": [str(r[0]) for r in day], "m": [r[2] for r in day],
        "o": [_f(r[3]) for r in day], "h": [_f(r[4]) for r in day], "l": [_f(r[5]) for r in day],
        "c": [_f(r[6]) for r in day], "ch": [_f(r[7]) for r in day],
        "v": [r[8] for r in day], "oi": [r[9] for r in day],
        # 夜盤 trade_date 是歸屬日：標示 D 的夜盤 = D 前一個交易日 15:00 ~ D 05:00
        "night": {"date": str(n[0]), "m": n[2], "o": _f(n[3]), "h": _f(n[4]), "l": _f(n[5]),
                  "c": _f(n[6]), "ch": _f(n[7]), "v": n[8]} if n else None,
    }


# ─── 第 14 輪 F14-3：期現貨價差、結算日 ───────────────────────────
def settle_day(y: int, m: int, closed) -> date:
    """台指期 y 年 m 月契約的結算日（本站推算）：第三個週三；遇休市順延到下一個交易日。closed = 休市日集合。"""
    d = date(y, m, 15 + (2 - date(y, m, 1).weekday()) % 7)         # 第三個週三落在 15～21 日
    while not is_trading_day(d, closed):
        d += timedelta(days=1)
    return d


def next_settle(d: date, closed) -> dict:
    """資料日 d 之後（含當天）的下一個結算日 {d, n}；n = d 之後到結算日（含）的交易日數，0 = 今天結算。"""
    s = settle_day(d.year, d.month, closed)
    if d > s:
        s = settle_day(d.year + d.month // 12, d.month % 12 + 1, closed)
    return {"d": str(s), "n": len(trading_days(d + timedelta(days=1), s, closed))}


def settle_closed(closed, d: date) -> set:
    """第 15 輪 F15-3：結算日推算用的休市集合 = closed ∪ {d 下一年的 1/1}（元旦每年休市；下一年官方表還沒有時不會多算 1 天）。"""
    return set(closed) | {date(d.year + 1, 1, 1)}


def futures_spread(days, closes, taiex: dict):
    """和 days 對齊的價差（近月日盤收盤 − 同一天加權指數收盤）；任一邊沒有收盤 → None（不補、不估）。taiex = {日期字串: 收盤}。"""
    return [_f(c - float(taiex[d])) if c is not None and taiex.get(d) is not None else None for d, c in zip(days, closes)]


def _load_futures_oi(cur, oi: dict):
    """最新一天大台的法人多空未平倉、約當大台淨額與增減，及近 OI_DAYS 天的約當大台淨額走勢。"""
    days = sorted(oi)
    if len(days) < 2:
        return None
    d, p = days[-1], days[-2]
    txf = {(r[0], r[1]): r[2:] for r in cur.execute("""
        SELECT trade_date, investor, long_oi, short_oi, net_oi FROM futures_institutional
        WHERE commodity_id = 'TXF' AND trade_date IN (?, ?)""", d, p)}
    inv = []
    for key, name in (("foreign", "外資"), ("trust", "投信"), ("dealer", "自營商")):
        lo, so, net = txf.get((d, key), (None, None, None))
        prev = txf.get((p, key), (None, None, None))[2]
        inv.append({"k": key, "n": name, "long": lo, "short": so, "net": net,
                    "chg": net - prev if net is not None and prev is not None else None,
                    "eq": round(oi[d][key]), "eq_chg": round(oi[d][key] - oi[p][key])})
    recent = days[-OI_DAYS:]
    return {"date": str(d), "prev": str(p), "inv": inv, "d": [str(x) for x in recent],
            **{k: [round(oi[x][k]) for x in recent] for k in ("foreign", "trust", "dealer")}}


def export_all() -> float:
    """回傳完整匯出耗時（秒）。"""
    t0 = time.monotonic()
    now = tw_now()
    conn = db.connect()
    cur = conn.cursor()

    # 有成交也有法人資料的交易日，取最近 WINDOW 天。第 179 輪 R1066：只到上市、上櫃都有法人的最後一天，當晚只收到一個市場時照「法人資料尚未更新」處理，不把另一個市場當成 0 億；QA179-1：中間某天缺一邊時那天仍保留
    dates = [r[0] for r in cur.execute(f"""
        SELECT TOP {WINDOW} d.trade_date FROM (SELECT DISTINCT trade_date FROM daily_prices) d
        WHERE EXISTS (SELECT 1 FROM institutional_trades i WHERE i.trade_date = d.trade_date)
          AND d.trade_date <= (SELECT MIN(x.d) FROM (SELECT MAX(i.trade_date) d FROM institutional_trades i JOIN stocks s ON s.stock_id = i.stock_id GROUP BY s.market_type) x)
        ORDER BY d.trade_date DESC""").fetchall()][::-1]
    if not dates:
        raise SystemExit("❌ 資料庫沒有同時具備成交與法人資料的交易日，請先執行 collect / history")
    if len(dates) < 20:     # 第 212 輪 B212-1（R1227）：20 日合計與泡泡圖至少要 20 天，新安裝只收 10 天時會不夠
        raise SystemExit(f"只有 {len(dates)} 個交易日的行情與法人資料，至少要 20 個才能產生網站。請先執行 history 往前補（README「沒有備份時補歷史」）")
    latest_date = max(r[0] for r in cur.execute("SELECT MAX(trade_date) FROM daily_prices").fetchall())

    stocks = {r[0]: {"name": r[1], "market": r[2], "industry": r[3] or "其他"}
              for r in cur.execute("SELECT stock_code, stock_name, market_type, industry FROM stocks")}
    shares = {c: n for c, n in cur.execute("SELECT stock_code, shares FROM stocks WHERE shares > 0")}     # 第 11 輪

    # ── 每檔股票完整日線 + 法人 ──
    prices = defaultdict(list)
    for r in cur.execute("""
        SELECT s.stock_code, d.trade_date, d.open_price, d.high_price, d.low_price, d.close_price,
               d.volume, d.trade_value, d.change,
               i.foreign_net, i.trust_net, i.dealer_net, i.total_net, x.issued
        FROM daily_prices d
        JOIN stocks s ON s.stock_id = d.stock_id
        LEFT JOIN institutional_trades i ON i.stock_id = d.stock_id AND i.trade_date = d.trade_date
        LEFT JOIN foreign_holdings x ON x.stock_id = d.stock_id AND x.trade_date = d.trade_date
        ORDER BY s.stock_code, d.trade_date"""):
        prices[r[0]].append(r[1:])

    fund = {r[0]: r[1:] for r in cur.execute("""
        SELECT stock_code, pe_ratio, pb_ratio, dividend_yield, trade_date FROM (
            SELECT s.stock_code, f.*, ROW_NUMBER() OVER (PARTITION BY f.stock_id ORDER BY f.trade_date DESC) rn
            FROM stock_fundamentals f JOIN stocks s ON s.stock_id = f.stock_id) x
        WHERE rn = 1""")}

    revenue, rev_seen, rev_ytd = defaultdict(list), defaultdict(dict), defaultdict(dict)
    for r in cur.execute("""
        SELECT s.stock_code, m.revenue_year, m.revenue_month, m.revenue, m.revenue_mom, m.revenue_yoy, m.created_at, m.ytd_revenue, m.ytd_prev
        FROM monthly_revenue m JOIN stocks s ON s.stock_id = m.stock_id
        ORDER BY s.stock_code, m.revenue_year, m.revenue_month"""):
        revenue[r[0]].append([r[1], r[2], r[3], _f(r[4]), _f(r[5])])
        if r[6] is not None:
            rev_seen[r[0]][(r[1], r[2])] = r[6].date()       # 第 21 輪 F21-1：本站首次收錄日
        if r[7] is not None and r[8] is not None:
            rev_ytd[r[0]][(r[1], r[2])] = (r[7], r[8])       # 第 168 輪 R991：官方累計
    chains, chain_of, chain_tree = _load_chains(cur)
    futures = _load_futures(cur)
    oi = load_oi(cur)
    futures_oi = _load_futures_oi(cur, oi)
    forecast = build_forecast(oi, [date.fromisoformat(x) for x in futures["d"]], futures["ch"], futures_gaps(cur, futures["d"], oi)) \
        if futures else None
    if futures:
        futures.update({k: futures[k][-FUTURES_DAYS:] for k in ("d", "m", "o", "h", "l", "c", "ch", "v", "oi")})
    index_rows = defaultdict(list)
    for code, d, c, ch in cur.execute(
            "SELECT index_code, trade_date, close_price, change FROM market_index ORDER BY index_code, trade_date"):
        index_rows[code].append((d, c, ch))
    tx = _load_twse_index(cur)                                  # 第 51 輪 F51-3～F51-5：證交所指數（資料表不存在時 None）
    ixr_close, sxp = tx or ({}, {})
    if futures:                                                 # 第 14 輪 F14-3：價差（和 d 對齊）
        futures["sp"] = futures_spread(futures["d"], futures["c"], {str(d): c for d, c, _ in index_rows.get("TAIEX", [])})
    amount = amount_by_market(cur.execute("SELECT trade_date, market, unit, net_amount FROM insti_amount"))
    alerts = defaultdict(list)
    for code, kind, ann, start, end, reason, measure in cur.execute("""
        SELECT s.stock_code, a.alert_type, a.announce_date, a.start_date, a.end_date, a.reason, a.measure
        FROM stock_alerts a JOIN stocks s ON s.stock_id = a.stock_id
        WHERE ISNULL(a.end_date, a.announce_date) >= ?
        ORDER BY a.announce_date""", latest_date):
        if _alert_status(kind, ann, start, end, latest_date):
            alerts[code].append({"t": kind, "a": str(ann), "s": start and str(start), "e": end and str(end),
                                 "r": reason, "m": measure})
    watch_days = [r[0] for r in cur.execute(
        "SELECT DISTINCT TOP 31 trade_date FROM daily_prices WHERE trade_date <= ? ORDER BY trade_date DESC", latest_date)][::-1]
    watch_notes, disposed = defaultdict(dict), {}
    for code, kind, ann, reason in cur.execute("""
        SELECT s.stock_code, a.alert_type, a.announce_date, a.reason FROM stock_alerts a JOIN stocks s ON s.stock_id = a.stock_id
        WHERE a.announce_date >= ? AND a.announce_date <= ?""", watch_days[0], latest_date):
        if kind == "notice":
            watch_notes[code][ann] = clauses(reason)
        else:
            disposed[code] = max(ann, disposed.get(code, ann))
    for code, d in disposed.items():        # 第 183 輪 U183-B1（R1092）：處置過的股票，次數從上一次處置公告的隔天重新起算
        watch_notes[code] = {a: c for a, c in watch_notes[code].items() if a > d}
    events = defaultdict(list)
    for code, d, t, p, r, src, dr, *amt in cur.execute("""
        SELECT s.stock_code, e.event_date, e.event_type, e.prev_close, e.ref_price, e.source, e.div_ref,
               e.div_total, e.div_cash, e.stock_div
        FROM price_events e JOIN stocks s ON s.stock_id = e.stock_id
        ORDER BY s.stock_code, e.event_date"""):
        events[code].append({"d": d, "t": t, "p": float(p), "r": float(r), "src": src,
                             "k": rights_kind(t, float(p), float(r), dr and float(dr)), "dr": dr and float(dr),
                             "a": tuple(None if x is None else float(x) for x in amt)})     # 第 24 輪 F24-6：股利金額
    notice_fill(events, cur.execute("""
        SELECT code, ex_date, cash_div, stock_ratio, sub_ratio, sub_price
        FROM dividend_notices WHERE market = 'TWSE' AND is_etf = 0 AND ex_date <= ?""", latest_date).fetchall())
    ev_from = min((e["d"] for x in events.values() for e in x), default=latest_date)   # 第 90 輪：歷年表的資料起日（回補起點）
    mdates, mofficial, mstocks, metfs, mper = _load_margin(cur)
    m_year = defaultdict(dict)                                  # 第 194 輪 A194-3（R1142）：近一年的官方融資張數、金額
    for d, m, n, a in cur.execute("SELECT trade_date, market, margin_balance, amount_balance FROM margin_market WHERE trade_date IN "
                                  f"(SELECT DISTINCT TOP {VAL_DAYS} trade_date FROM margin_market ORDER BY trade_date DESC)"):
        m_year[m][d] = (n, a)
    first_m = min((ds[0] for ds in mdates.values()), default=latest_date)
    etf_px, etf_latest = _load_etfs(cur, first_m - timedelta(days=60))
    holdings = _load_holdings(cur)
    hold_adjust(holdings, events)
    etf_names = {code: (name, m) for code, name, m in cur.execute("SELECT etf_code, etf_name, market_type FROM etfs")}
    official_breadth = _load_breadth(cur, latest_date)
    # 寬度輸出 BREADTH_DAYS 天，前面多 60 天給 MA60
    b_days = [r[0] for r in cur.execute(f"SELECT DISTINCT TOP {BREADTH_DAYS + 60} trade_date FROM daily_prices ORDER BY trade_date DESC")][::-1]
    p_days = sorted({r[0] for rows in prices.values() for r in rows})   # 第 23 輪 F23-1：完整交易日序列（b_days 只有 120 天，120 日要第 121 天）
    state = load_state(cur)
    status = build_status(cur, latest_date, now, state)
    nx_stock, nx_etf = notice_export(cur.execute("""
        SELECT code, market, is_etf, ex_date, event_type, cash_div, stock_ratio, sub_ratio, sub_price, last_seen
        FROM dividend_notices WHERE ex_date > ?""", latest_date).fetchall(), {m: d for m, (d, _) in state["notices"].items()}, latest_date)   # 第 40 輪 F40-2
    held = dict(cur.execute("SELECT code, s_total FROM share_distribution WHERE is_etf = 0 AND n_total > 1 AND data_date = (SELECT MAX(data_date) FROM share_distribution)").fetchall()) if share_exists(cur) else {}   # 第 145 輪 F145-7：最近一週的集保庫存合計（股東只有 1 人的異常週不用）
    shares = {c: unit_shares(n, prices.get(c, ()), events.get(c, ()), held.get(c)) for c, n in shares.items()}     # 第 142 輪 F142-2：市值、週轉率、借券占股本、加權本益比共用
    valuation, stock_val, val_date, stock_band, val_rows = _load_valuation(cur, shares)      # F9-4；第 12 輪加 wpe；第 37 輪加河流圖
    fin, fin_meta, fin_counts, fin_seen = _load_financials(cur)   # 第 10 輪 B5；第 22 輪加收錄日
    bal = _load_balance(cur)                                   # 第 52 輪 F52-4：資產負債表（資料表不存在時 None）
    sdates, srecent, sper = _load_sbl(cur)                     # 第 11 輪 B14
    jumps = defaultdict(list)                                  # 第 136 輪 F134-1：發行股數有變動的日子
    for code, d, n, p in cur.execute("""
        SELECT s.stock_code, x.trade_date, x.issued, x.p
        FROM (SELECT stock_id, trade_date, issued, LAG(issued) OVER (PARTITION BY stock_id ORDER BY trade_date) p FROM foreign_holdings WHERE issued > 0) x
        JOIN stocks s ON s.stock_id = x.stock_id WHERE x.issued <> x.p"""):
        jumps[code].append((d, n / p))
    fh = _load_qfii(cur)                                       # 第 29 輪 F29-4
    edates, esbl, esbl_m = _load_etf_sbl(cur)                  # 第 12 輪 ETF 借券
    closed = load_closed(cur)                                  # 第 14 輪 F14-3：結算日推算用的休市日
    epx, emg, esb, esd = _load_etf_hist(cur)                   # 第 15 輪 F15-2：ETF 個股頁
    eev = _load_etf_events(cur)                                # 第 36 輪 F36-1：ETF 官方除息
    sh_rows = _load_share(cur)
    sh_stock, sh_etf = share_export(sh_rows)                   # 第 43 輪 F43-2：集保股權分散（表不存在時兩者皆空）
    news = news_state(cur, latest_date - timedelta(days=45))   # 第 53 輪 F53-4：重大訊息（表不存在時 (False, {})）
    dtx = _load_dt(cur, min(rows[0][0] for rows in prices.values()))   # 第 55 輪 F55-4：當沖（表不存在時 None）；第 61 輪 F61-1：讀全期（ra）
    prof = _load_profile(cur)                                  # 第 59 輪 F59-3：公司基本資料（表不存在時 None）
    dtnr = cur.execute("SELECT trade_date, market, buy_value, sell_value FROM day_trade_market WHERE trade_date > ?", latest_date - timedelta(days=60)).fetchall() if dtx else []   # 第 188 輪 A188-2：當沖價差合計
    co_all, listed, co_out = profile_export(prof)
    nl_all = nl_map(newlisting_rows(cur))                      # 第 91 輪 F87-7：最近上市公司（表不存在時 None）
    dtm, dtr = dtx or ({}, {})
    dt_seen = []
    mn_base, mn_rows, mn_latest = mn_export(_load_news(cur, latest_date - timedelta(days=29)) if news[1] else [], news[1], latest_date, closed)
    mn_r = mn_recent(mn_rows, mn_latest)                       # 第 56 輪 F56-1：latest 股票列的近 7 天重大訊息
    mn_yr = _load_news(cur, latest_date - timedelta(days=365)) if news[1] else []
    mn_gone = mn_ended(mn_yr, date.max)                         # 第 186 輪 U186-B1（R1103）：自選頁用，含近 30 天
    mn_cm = mn_method(mn_yr, latest_date - timedelta(days=149))   # 第三季財報後到隔年 3 月底年報約 134 天
    mn_end = mn_ended(mn_yr, latest_date - timedelta(days=29))   # 第 173 輪 QA170-3：沒有最新行情的股票，30 天以前的終止上市（櫃）公告
    ir_rows = cur.execute("""
        SELECT code, speak_date, fact_date, subject, clause FROM material_news
        WHERE speak_date >= ? AND (clause = N'第12款' OR subject LIKE N'%法人說明會%' OR subject LIKE N'%法說會%' OR subject LIKE N'%&#%;%')
        ORDER BY speak_date, speak_time, id""", latest_date - timedelta(days=366)).fetchall() if mn_latest else []   # 第 143 輪 F142-4：法說會（收集時事實發生日最遠 366 天）
    ir_rows = [(c, said, d, t) for c, said, d, s, k in ir_rows if (t := unescape(s)) and (k == "第12款" or re.search("法人說明會|法說會", t))]   # 第 145 輪 F145-3：「法&#12040;說明會」解碼後才對得到
    conn.close()
    mlast = {m: ds[-1] for m, ds in mdates.items()}
    m5 = {m: ds[-6] if len(ds) >= 6 else None for m, ds in mdates.items()}
    slast = {m: ds[-1] for m, ds in sdates.items()}
    s5 = {m: ds[-6] if len(ds) >= 6 else None for m, ds in sdates.items()}

    concepts = load_concepts()
    concept_of = defaultdict(list)
    for name, codes in concepts.items():
        for c in codes:
            concept_of[c].append(name)

    # ── ETF 持股檔（台股 = stocks 表的代號）──
    tw = set(stocks)
    for code, (hdates, summary, held) in holdings.items():
        _write(SITE_DATA_DIR / "etfs" / f"{code}.json", holding_export(code, hdates, summary, held, tw, *etf_names[code],
                                                                          close=dict(etf_px.get(code, ())).get(hdates[-1]), px=etf_px.get(code, ())))   # 第 50 輪 F50-12：持股日當天的收盤（沒有 → None，不拿別天補）
    active = stock_active(holdings, tw)
    act_lots = active_trust(holdings, tw, dates[-1])            # B16（第 8 輪 F8-1）
    hl_act = highlight_active(holdings, tw, b_days[-HL_DAYS])   # 第 21 輪 F21-1
    fq_all = max(((y, q) for y, q, _ in fin_counts), default=None)   # 第 22 輪 F22-11：全市場最新季別
    idx_close = {m: {d: c for d, c, _ in index_rows.get(code, []) if c is not None}
                 for m, code in (("TWSE", "TAIEX"), ("TPEx", "TPEX"))}
    screen = {}           # 條件選股：{代號: SCREEN_KEYS 欄位}

    # ── 個股檔 + 最新指標 ──
    window = set(dates)
    b_from = b_days[0]
    b_series, b_turnover = defaultdict(list), defaultdict(lambda: defaultdict(float))
    daily = {}            # 板塊計算用：{代號: {日期: {net, turnover, pct, cap}}}
    snapshot = {}
    market = {m: {"up": 0, "down": 0, "flat": 0, "turnover": 0.0} for m in ("TWSE", "TPEx")}
    insti_total = {"foreign": 0.0, "trust": 0.0, "dealer": 0.0}
    insti_otc = {"foreign": 0.0, "trust": 0.0, "dealer": 0.0}     # 上櫃估算（張數 × 收盤）
    bad_all, miss_all, n_ev, n_inferred = [], [], 0, 0
    n_ip = {"TWSE": 0, "TPEx": 0}                              # 第 91 輪 F87-7：有 co.ip 的個股檔數
    w52_start = latest_date - timedelta(days=365)
    _write(SITE_DATA_DIR / "ix.json", {**ix_export(p_days, idx_close["TWSE"]), "TPEX": [_f(idx_close["TPEx"].get(d)) for d in p_days]})   # 第 48 輪 F48-1：比較頁的交易日曆＋加權收盤；第 170 輪 U169-A1（R1000）：TPEX = 對齊的櫃買指數收盤
    _write(SITE_DATA_DIR / "ixr.json", ixr_export(p_days, ixr_close))         # 第 51 輪 F51-4：比較頁的加權報酬指數（含息）；沒有資料也寫（全部 null）
    db_first = min(rows[0][0] for rows in prices.values())   # 全市場最早日線
    fh_d = {m: max((d for c, x in fh.items() if stocks.get(c, {}).get("market") == m for d in x), default=None) for m in ("TWSE", "TPEx")}   # 第 88 輪 F87-5b
    sh_d = max((x["d"][-1] for x in sh_stock.values() if x["d"]), default=None)
    sh_d4 = sh_d and week4(sh_stock, sh_d)                      # 第 150 輪 C148-4
    sh_tot = {(r[0], str(r[2])): r[18] for r in sh_rows}        # 集保庫存合計
    she = sorted({str(r[2]) for r in sh_rows if r[1]})          # 第 155 輪 E154-2：ETF 的集保週
    she_d = she[-1] if she else None
    sh_n = {(r[0], str(r[2])): r[-1] for r in sh_rows if r[1]}  # 第 188 輪 A188-1：ETF 受益人數
    she_d4 = she_d and week4({0: {"d": she}}, she_d)
    bs_all = {c: x for c, x in ((c, bs_stock(fin.get(c), (bal or {}).get(c), fin_meta.get(c, (None,))[0])) for c in prices if c in stocks) if x}   # 第 52 輪 F52-4

    hcr = {}                                                    # 第 171 輪 U169-A4：減資的持股提醒（latest.json 的 cr）
    hsp = {}                                                    # 第 132 輪 F130-4：持股換算提醒（latest.json 的 sp）
    xr = {}                                                     # 第 182 輪 B6：近 14 天已除權息
    pf_all = []                                                 # 第 181 輪 U181-3：[(類股, pf)]
    gone_ev = {}                                                # 第 187 輪 U187-B2：同上，股本變動事件
    gone = {}                                                   # 第 99 輪 F82-10：有個股頁、沒有最新行情
    for code, rows in prices.items():
        info = stocks.get(code)
        if not info:
            continue
        d_, o, h, l, c, v, tv, ch, fn, tn, dn, total, iss = zip(*rows)

        # 還原事件與係數（B1）；漲跌三分支（P14）
        ev, bad = _price_events(d_, c, ch, info["market"], events.get(code, []), iss, listed.get(code))
        af = _adj_factors(len(d_), ev)
        chs, rel, miss = _changes(d_, c, ch, info["market"], ev)
        bad_all += [(code, *x) for x in bad]
        miss_all += [(code, x) for x in miss]
        n_ev += len(ev)
        n_inferred += sum(e["t"] == "調" for e in ev)
        cap = _cap_event(ev, latest_date)
        # 第 268 輪 A268-1：官方值和最近一季權益 ÷ 目前股數相符 = 已調整，估值照常顯示（收盤取官方值當天，沒成交用前一個收盤）
        done = code in fund and bool(b_ := (bal or {}).get(code)) and cap_done(
            next((y for x, y in zip(reversed(d_), reversed(c)) if x <= fund[code][3] and y), None), fund[code][1], next((x for x in reversed(iss) if x), None), bs_equity(b_[max(b_)]))
        done = done and (not cap or cap_listed(cap, jumps.get(code, ())))
        cap = None if done else cap
        stock_val[code], stock_band[code], vu = unit_valuation(val_rows.get(code, []), ev, stock_val.get(code), stock_band.get(code), jumps.get(code, ()), (bal or {}).get(code))   # 第 131 輪 F130-3；第 136 輪 F134-1；第 137 輪 F136-1
        uw = None if cap or done else unit_wait(ev, jumps.get(code) or (), (bal or {}).get(code), next((x for x in reversed(iss) if x), None))   # 第 145 輪 F145-22：官方本益比、淨值比還沒反映的配股日
        # 第 279 輪 A279-1（R1411）：滿 90 天但官方值到今天還沒換算 → 提醒與選股排除再延 90 天；第 280 輪 QA279-1（R1412）：變動 10%～15% 的也算，所以不看 vu；第 281 輪 QA280-1（R1413）：有 uw 的也延長，說明換成同一種
        if not (cap or done) and unit_late(val_rows.get(code, []), ev):
            cap = _cap_event(ev, latest_date - timedelta(days=CAP_DAYS))
            uw = None if cap else uw
        rev_rows = _revenue_rows(revenue.get(code, []), rev_ytd.get(code))
        mrows = mper.get(code, {})
        conv = margin_conv(mrows, ev)
        srows = sper.get(code, {})
        mg = margin_series(d_, mrows, conv, srows)
        mk_ = info["market"]
        sbl = stock_sbl(srows, slast.get(mk_), s5.get(mk_), shares.get(code),
                        (mrows.get(slast.get(mk_)) or (None,) * 5)[4], conv)
        # 第 12 輪 B11：最新收盤（無成交日用最後一個收盤）× 目前股數；週轉率只在最後一根是資料日時計算
        lc = next((x for x in reversed(c) if x is not None), None)
        mc, to = cap_turnover(lc, v[-1] if d_[-1] == latest_date else None, shares.get(code))
        bw, n_ = bonus_wait(d_, iss, hold_bonus(d_, events.get(code, []), None, w52_start)), next((x for x in reversed(iss) if x), None)
        mw = [[a, m] for a, m, b in bw if str(latest_date) < b] if mc and n_ and abs(shares[code] / n_ - 1) <= 0.02 else []     # A270-2（R1390）：公司資料的股數已先更新的不再乘
        if mw:
            mc = round(mc * bonus_mult(bw, str(latest_date)), 1)
        act = None
        if code in act_lots and dates[-1] in d_ and tn[d_.index(dates[-1])] is not None:
            t_lots = round(tn[d_.index(dates[-1])] / 1000)
            act = {"d": str(dates[-1]), "t": t_lots, "e": act_lots[code], "p": trust_share(t_lots, act_lots[code])}
        if code in fin:
            fin[code], eadj = eps_rebase(fin[code], (bal or {}).get(code, {}), eps_old(events.get(code, []), d_[0], ev))   # 第 83 輪 F82-1：以下的季報 EPS 都用換算後的值
        top = fin_top(fin.get(code, {})) if not cap and code in fund and fund[code][0] else None     # 第 142 輪 F142-3：寫在本益比旁邊，沒有本益比或剛有股本變動不寫
        core = fin_core(fin.get(code) if fin_meta.get(code, (None,))[0] == "ci" else None)     # 第 196 輪 A196-1：只有一般業
        ip = ipo_export(info["market"], listed.get(code), d_, c, ch, (nl_all or {}).get(code, {}), [e["d"] for e in events.get(code, [])], latest_date, closed)
        if ip:              # 第 91 輪 F87-7：有 listed 就有 co（profile_export）；只進 stocks/{代號}.json 的 co
            co_all[code]["ip"] = ip
            n_ip[info["market"]] += 1

        sj = {
            "code": code, **info, "concepts": concept_of.get(code, []), "chains": chain_of.get(code, []),
            "prices": {"d": [str(x) for x in d_], "o": [_f(x) for x in o], "h": [_f(x) for x in h],
                       "l": [_f(x) for x in l], "c": [_f(x) for x in c],
                       "v": [round(x / 1000) if x else 0 for x in v], "ch": chs},   # 張
            "ev": [{k: e[k] for k in ("d", "t", "p", "r", "k") if k in e} for e in ev],
            "insti": {"f": [round(x / 1000) if x is not None else None for x in fn],   # 張
                      "t": [round(x / 1000) if x is not None else None for x in tn],
                      "dl": [round(x / 1000) if x is not None else None for x in dn],
                      "n": [round(x / 1000) if x is not None else None for x in total]},     # 第 24 輪 F24-8：官方合計
            "revenue": rev_rows[-REVENUE_MONTHS:],
            # 第 10 輪 B5；第 15 輪 F15-1：c 加 eb（去年同期累計 EPS）
            **({"fin": {**fb, "c": {**fb["c"], "eb": fin_cum_base(fin[code])},
                         **({"y4": [y4, fin_sum4(fin[code], fb["q"][-1][0] // 100 - 1, fb["q"][-1][0] % 100)]}     # 第 195 輪：近 4 季、前 4 季，只有一般業
                            if fb["t"] == "ci" and (y4 := fin_sum4(fin[code], *divmod(fb["q"][-1][0], 100))) else {}), **({"adj": eadj} if eadj else {})}}
               if (fb := fin_stock(fin.get(code), *fin_meta.get(code, (None, None)))) else {}),
            **({"bs": bs_all[code]} if code in bs_all else {}),             # 第 52 輪 F52-4：資產負債表（和 fin 同一季）
            **({"bt": bt_stock(fin[code], bal[code], fb["t"])} if code in bs_all else {}),   # 第 63 輪 F63-2；第 75 輪 F75-2 改近 12 季、自帶季別 q
            "fund": dict(zip(("pe", "pb", "dy"), map(_f, fund[code][:3])), date=str(fund[code][3]))
                    if code in fund else None,
            **({"top": top} if top else {}),                                     # 第 142 輪 F142-3
            **({"nc": core["nc"]} if core["nc"] else {}),                        # 第 196 輪 A196-1：比較頁的本益比欄用
            **({"capchg": cap} if cap else {}),
            # F9-4：估值一年位置；股本變動（cap）時官方值可能尚未調整，不輸出；只有窗口最後一天有官方值的股票才有
            **({"val": {"d": str(val_date), **stock_val[code]}} if stock_val.get(code) and not cap else {}),
            **({"band": {"d": str(val_date), **stock_band[code]}} if stock_band.get(code) and not cap else {}),   # 第 37 輪 F37-1：同 val 不輸出股本變動
            **({"uw": uw} if uw else {}),
            **({"vu": vu} if vu and not cap else {}),             # 第 131 輪 F130-3：官方值還沒換算、不列入 val 與 band 的日期
            **({"alerts": alerts[code]} if code in alerts else {}),
            # 該市場有融資融券資料時才有 margin；null = 不在信用交易清單（無信用交易）
            **({"margin": stock_margin(mrows, mlast[info["market"]], m5[info["market"]], conv)}
               if info["market"] in mlast else {}),
            **({"active": active[code]} if code in active else {}),
            **({"sbl": sbl} if sbl else {}),                                     # 第 11 輪 B14：該股最新借券日沒有列 → 不輸出
            **({"mt": {"d": str(latest_date), "mc": mc, "to": to, **({"w": mw} if mw else {})}} if mc is not None else {}),   # 第 12 輪 B11
            **({"mg": mg} if mg else {}),
            # 第 222 輪 C220-3（R1249）：面額變更也放進來，第 4 格 1；融資的換算倍數會少一點（6870 是 3.9474，不是 4）
            **({"ck": ck} if (ck := sorted([[x[0], x[1], x[3]] for x in hold_cut(ev, jumps.get(code, ()), date.min) or () if x[1]] + [[str(d), round(m, 6), g, 1] for d, m, g in stock_splits(ev, events.get(code, []))])) else {}),   # 第 184 輪 U184-A2（R1095）：減資的股數倍數 [恢復交易日, 倍數, 1 = 推測]，籌碼累計與均量用
            **({"fh": [fhr.get(x) for x in d_]} if (fhr := fh.get(code)) else {}),   # 第 29 輪 F29-4：外資持股比率 %，對齊 prices.d；沒有資料的股票不輸出
            **({"sh": sh_stock[code]} if code in sh_stock else {}),     # 第 43 輪 F43-2：集保股權分散（近 52 週）；沒有資料不輸出
            **({"act": act} if act else {}),
            # 第 23 輪 F23-1：近期表現；最後一列不是資料日（停牌、下市）或從沒成交 → 不輸出（同 latest.stocks）
            **({"pf": stock_perf(d_, [float(c[i]) * af[i] if c[i] is not None else None for i in range(len(d_))], p_days,
                                 idx_close[info["market"]], w52_start)} if d_[-1] == latest_date and any(x is not None for x in c) else {}),
            "dv": dividends(d_, c, ev, events.get(code, [])),      # 第 24 輪 F24-6：股利與填息（沒有紀錄是 []）
            **({"dvy": {"f": str(ev_from), "y": dvy, **div_unit(events.get(code, []), [*(s for s in STOCK_SPLITS.get(code, ()) if s[0] < d_[0]), *stock_splits(ev, events.get(code, []))])}} if (dvy := div_years(events.get(code, []))) else {}),   # 第 90 輪 F87-8：歷年股利（含日線起點之前）
            **({"nx": nx_stock[code]} if code in nx_stock else {}),     # 第 40 輪 F40-2：下一次除權除息預告
            **({"mn": {**mn_base[mk_], "r": mn_rows.get(code, [])}} if mk_ in mn_base else {}),   # 第 53 輪 F53-4：該市場有資料就輸出（0 則是 []）
            **({"cm": mn_cm[code]} if code in mn_cm else {}),       # 第 271 輪 A271-3
            **({"mne": mn_end[code]} if code in mn_end and d_[-1] != latest_date else {}),   # 第 173 輪 QA170-3
            **({"dt": dts} if (dts := dt_stock(d_, v, dtr.get(code, {}), dtm[mk_], p_days) if mk_ in dtm else None) else {}),   # 第 55 輪 F55-4
            **({"co": co_all[code]} if code in co_all else {}),         # 第 59 輪 F59-3：公司基本資料（沒有該代號不輸出）
        }
        pf_listed(sj.get("pf"), listed.get(code), d_[0], p_days)       # 第 59 輪 F59-5：「上市以來」不是官方上市日 → "r"（本站資料）
        _write(SITE_DATA_DIR / "stocks" / f"{code}.json", sj)
        if dts and dts["r"] is not None:
            dt_seen.append((mk_, code, dts["r"]))
        if "pf" in sj:
            pf_all.append((info["industry"], sj["pf"]))              # 第 181 輪 U181-3：同類股中位數
        if r_ := xr_recent(sj["ev"], sj["dv"], latest_date):
            xr[code] = r_
        # 市場寬度：還原收盤（無成交日不列入）、成交額
        b_series[info["market"]].append({d_[i]: float(c[i]) * af[i] for i in range(len(d_)) if d_[i] >= b_from and c[i] is not None})
        for i in range(len(d_)):
            if d_[i] >= b_from:
                b_turnover[info["market"]][d_[i]] += (tv[i] or 0) / YI

        # 板塊計算用的近 WINDOW 天
        net_value, f_value, t_value, d_value = [], [], [], []
        px = ni = 0                                             # 第 139 輪 F139-1：最後成交價、最近一次的發行股數（當天還沒公布就沿用）
        for i, day in enumerate(d_):
            close = float(c[i]) if c[i] is not None else None
            px, ni = close or px, iss[i] or ni
            net = (total[i] or 0) * close / YI if close else 0.0
            if day in window:
                daily.setdefault(code, {})[day] = {
                    "net": net, "turnover": (tv[i] or 0) / YI, "pct": _pct(c[i], chs[i]),
                    "cap": (px - (chs[i] or 0)) * ni * bonus_mult(bw, str(day)) / YI}         # 漲跌前的市值：收盤 − 漲跌 ＝ 前收，除權息當天是參考價
            net_value.append(net)
            for arr, src in ((f_value, fn), (t_value, tn), (d_value, dn)):
                arr.append((src[i] or 0) * close / YI if close else 0.0)

        gone_ev[code] = ev
        if d_[-1] != latest_date:
            gone[code] = {"n": info["name"], "i": info["industry"], "d": str(next((d_[i] for i in range(len(d_) - 1, -1, -1) if c[i] is not None), d_[-1]))}   # 第 99 輪 F82-10：搜尋用
            continue    # 今天沒有資料列（停牌、下市）的股票不列入
        traded = [i for i, x in enumerate(c) if x is not None]
        if not traded:
            continue
        j = traded[-1]                      # 最後一個有成交的日子
        no_trade = j != len(d_) - 1         # 今天有資料列但沒有成交（開高低收為 --）
        pct = None if no_trade else _pct(c[-1], chs[-1])
        m = market[info["market"]]
        if not no_trade:                    # 無成交不計入漲跌家數
            m[_side(chs[-1])] += 1
        m["turnover"] += (tv[-1] or 0) / YI
        # 法人指標以「有法人資料的最後一天」為準（法人資料比行情晚公布）
        k = max(i for i, day in enumerate(d_) if day <= dates[-1]) if d_[0] <= dates[-1] else None
        n = k + 1 if k is not None else 0
        net_value, f_value, t_value, d_value = net_value[:n], f_value[:n], t_value[:n], d_value[:n]
        n5, n20 = (bisect_left(d_[:n], dates[-w]) for w in (5, 20))     # 第 145 輪 F145-9（R758）：市場最近 5、20 個交易日的起點；停牌過的股票不往前多加幾天
        if n:
            insti_total["foreign"] += f_value[-1]
            insti_total["trust"] += t_value[-1]
            insti_total["dealer"] += d_value[-1]
        if n and info["market"] == "TPEx":
            insti_otc["foreign"] += f_value[-1]
            insti_otc["trust"] += t_value[-1]
            insti_otc["dealer"] += d_value[-1]
        # 第 21 輪 F21-1：近期新訊號（價量、法人、營收、主動 ETF）
        hl = sorted(highlights(d_, [float(c[i]) * af[i] if c[i] is not None else None for i in range(len(d_))], tv,
                               [None if c[i] is None else _pct(c[i], chs[i]) for i in range(len(d_))],
                               net_value, t_value, b_days, dates, idx_close[info["market"]])
                    + highlight_revenue(rev_rows, rev_seen.get(code, {}), b_days[-HL_REV_DAYS])
                    + highlight_eps(fin.get(code, {}), fin_seen[code].get(fq_all), fq_all, b_days) + hl_act.get(code, []),
                    key=lambda e: e[1])
        # 52 週高低用還原價（B1）
        w52 = [(float(h[i]) * af[i], float(l[i]) * af[i]) for i in range(len(d_))
               if d_[i] >= w52_start and h[i] is not None and l[i] is not None]
        ex_ref = next(((e["r"], e["dr"] if e.get("k") in ("c", "sc") else e["r"]) for e in events.get(code, []) if len(d_) > 1 and d_[-2] < e["d"] <= latest_date), None)     # 第 184 輪 U184-A1；遇臨時休市時順延到下一個交易日
        if not ex_ref and ev and ev[-1]["t"] == "調" and ev[-1]["d"] == str(latest_date):
            ex_ref = cut_ref(ev[-1], hold_cut(ev, jumps.get(code, ()), w52_start))
        snapshot[code] = {
            "n": info["name"], "m": info["market"], "i": info["industry"],
            # 今天無成交時 c 是最後成交日的收盤，nt 記該日期
            "c": _f(c[j]), "ch": None if no_trade else chs[-1], "p": _f(pct),
            **({"nt": str(d_[j])} if no_trade else {}),
            **({"rel": str(rel[-1])} if not no_trade and rel[-1] else {}),
            **({"lm": lm} if (lm := None if no_trade else limit_flag(c[-1], chs[-1], is_new_listing(listed.get(code), d_[0], p_days, d_[0] > db_first and len(d_) <= 5), ex_ref)) else {}),   # 第 50 輪 F50-1（R73）：收在漲停 1、跌停 -1
            **revenue_new(rev_rows, rev_seen.get(code, {}), latest_date),
            "v": round((v[-1] or 0) / 1000), "tv": _f((tv[-1] or 0) / YI),
            "n1": _f(net_value[-1]) if net_value else None,
            "n5": _f(sum(net_value[n5:])), "n20": _f(sum(net_value[n20:])),
            # 外資 f、投信 t、自營 d 的 1 日 / 5 日買賣超（億）
            **({"f1": _f(f_value[-1]), "t1": _f(t_value[-1]), "d1": _f(d_value[-1]),
                "f5": _f(sum(f_value[n5:])), "t5": _f(sum(t_value[n5:])), "d5": _f(sum(d_value[n5:])),
                "fs": streak(f_value[-30:]), "ts": streak(t_value[-30:])} if n else {}),
            "s": streak(net_value[-30:]),
            "h52": _f(max(x[0] for x in w52)) if w52 else None,
            "l52": _f(min(x[1] for x in w52)) if w52 else None,
            # 個股第一筆日線晚於「全市場起點」與「52 週起點」兩者時，才另外標示高低點起算日
            **({"hf": str(d_[0])} if d_[0] > max(db_first, w52_start) else {}),
            # 有效的處置 [最早起日, 最晚迄日]（多段重疊時合併，第 16 輪 F16-2）與資料日當天的注意股
            **({"dsp": disposal_span(alerts[code])} if disposal_span(alerts.get(code, [])) else {}),
            **({"ntc": 1} if any(a["t"] == "notice" for a in alerts.get(code, [])) else {}),
            **({"pe": _f(fund[code][0]), "pb": _f(fund[code][1]), "dy": _f(fund[code][2])}
               if code in fund else {}),
            **({"xd": xd} if (xd := ex_today(ev, sj["dv"], latest_date)) else {}),   # 第 156 輪 F156-2
            **({"hl": hl} if hl else {}),
            **({"mnr": mn_r[code]} if code in mn_r else {}),     # 第 56 輪 F56-1：[最近發言日, 近 7 天則數]（0 則不輸出）
        }
        if x := hold_split(d_, h, l, stock_splits(ev, events.get(code, [])), events.get(code, []), w52_start):
            hsp[code] = x
        if x := sorted((hold_cut(ev, jumps.get(code, ()), w52_start) or []) + hold_bonus(d_, events.get(code, []), hsp.get(code), w52_start)):
            hcr[code] = x                                      # 第 198 輪：減資與配股
        mkt = info["market"]
        screen[code] = {**price_stats(d_, [float(c[i]) * af[i] if c[i] is not None else None for i in range(len(d_))],
                                      tv, b_days, idx_close[mkt]),
                        "a5": _f(sum(float(x or 0) for x in tv[n5:n]) / YI) if n else None,     # 第 191 輪 B191-3（R1125）：和 t5、n5 同一段期間的成交額
                        **revenue_stats(rev_rows), "cap": int(cap is not None), "dyk": dy_mark(ev, latest_date),   # 第 83 輪 F82-2
                        **screen_margin(mrows, mlast.get(mkt), m5.get(mkt), conv, mkt),
                        "pbp": pos_show((stock_val.get(code) or {}).get("pb"), _f(fund[code][1]) if code in fund else None),     # F9-4：淨值比一年位置（cap 由前端估值規則排除）
                        **fin_screen(fin.get(code)),                                  # 第 10 輪 B5
                        **bs_screen(fin.get(code), (bal or {}).get(code), fin_meta.get(code, (None,))[0]),   # 第 52 輪 F52-4：roe、dr
                        **{k: (sbl or {}).get(k) for k in ("lb", "l1", "l5", "lp")},   # 第 11 輪 B14
                        "top": top, "mc": mc, "to": to,                                   # 第 12 輪 B11
                        **core,                                                           # 第 196 輪 A196-1
                        "dyo": div_over(sj["dv"], sj["ev"], sj.get("fin"), latest_date),   # 第 196 輪 A196-2
                        "rb": rev_base(rev_rows), "eb": fin_base(fin.get(code)),         # 第 14 輪 F14-1、F14-2：基期
                        **div_screen(dividends(d_, c, ev, events.get(code, [])), latest_date),   # 第 35 輪 F35-1：股利（同個股 JSON 的 dv）
                        "ld": str(listed[code]) if code in listed else None,                # 第 60 輪 F60-1
                        "dtr": (dts or {}).get("r"), "dtr20": (dts or {}).get("r20"), "dtl": (dts or {}).get("t"),   # 第 55 輪 F55-4
                        "dvs": div_run(dvy, latest_date.year),                              # 第 92 輪 F92-1（R465）：dvy = 上面個股 JSON 的 div_years 結果
                        "dv5": div_five(sj["dvy"]["y"], latest_date.year) if dvy else None,   # 第 140 輪 F139-5
                        "dy1": dy_year(sj["dv"], events.get(code, []), ev, snapshot[code]["c"], snapshot[code].get("dy"), listed.get(code), latest_date),   # 第 152 輪 B148-4
                        **screen_chip(fh.get(code), sh_stock.get(code), fh_d[mkt], sh_d),                   # 第 88 輪 F87-5b
                        "kh4": share_d4(sh_stock.get(code), sh_d4, sh_d, sh_tot.get((code, sh_d4)), sh_tot.get((code, sh_d))),   # 第 150 輪 C148-4
                        **osc_stats(o, h, l, c, af)}                                      # 第 18 輪 F18-2：KD、RSI

    industries = defaultdict(list)
    for code in snapshot:
        industries[snapshot[code]["i"]].append(code)

    # 維持率用的收盤：股票取 prices（日期 ≤ 當日最後收盤），ETF 取 etf_daily
    stock_px = {code: [(r[0], r[4]) for r in rows] for code, rows in prices.items()}
    close = lambda code, day, is_etf: last_close((etf_px if is_etf else stock_px).get(code, []), day)
    margin = {m: market_margin(mdates[m], mofficial[m], mstocks[m], metfs[m], close) for m in ("TWSE", "TPEx")
              if mdates.get(m)} or None
    m_lots = defaultdict(dict)                                  # 第 194 輪 A194-3：近一年位置
    for src, etf in ((mper, False), (emg, True)):
        for code, x in src.items():
            mk = etf_names[code][1] if etf else stocks[code]["market"]
            m_lots[mk][etf, code] = {d: v[1] for d, v in x.items()}
    m_px = {**{(False, c): s for c, s in stock_px.items()}, **{(True, c): [(r[0], r[4]) for r in rows] for c, rows in epx.items()}}
    for m, x in (margin or {}).items():
        x["yr"] = margin_year(m_year[m], m_lots[m], m_px)
    etf_margin_rows = {code: (mp, mb, sp, sb) for m, d in mlast.items() for code, mp, mb, sp, sb in metfs[m].get(d, [])}
    # 第 15 輪 F15-2：ETF 個股檔 = latest.json etfs.rows 的 ETF（已下市、最新一天沒有列的不匯出）
    n_etf = kb_etf = 0
    edv = {}                                                    # 第 36 輪 F36-3：ETF 列表的配息欄
    eix = {}                                                    # 第 46 輪 F46-3：ETF 列表「表現」的加權指數同期 %（各檔相同）
    e_old = defaultdict(list)                                   # 第 155 輪 E154-5（R893）：最新一天沒有列的 ETF 也寫個檔，名稱與最後成交日放 gone（e = ETF），不進 ETF 列表
    for code, (name, m) in etf_names.items():
        if m in (etf_latest or {}) and epx.get(code) and epx[code][-1][0] != etf_latest[m][0]:
            e_old[m].append((code, name))
            gone[code] = {"n": name, "e": 1, "d": str(next((r[0] for r in reversed(epx[code]) if r[4] is not None), epx[code][-1][0]))}
    for m, (_, items) in (etf_latest or {}).items():
        ds = esd.get(m, [])
        for code, name, *_ in items + e_old[m]:
            p = SITE_DATA_DIR / "etfp" / f"{code}.json"
            E = etf_export(code, name, m, epx[code], emg.get(code, {}), esb.get(code, {}), mlast.get(m), m5.get(m),
                           ds[-1] if ds else None, ds[-6] if len(ds) >= 6 else None, eev.get(code, ()))
            sp = etf_splits(code, E["prices"], E.get("gx", []), {str(e[0]) for e in eev.get(code, ())})
            for r in E.get("dv", []):
                if (n := prod(m for d, m, _ in sp if r["d"] < str(d))) != 1:
                    r["m"] = n                                 # 第 125 輪 F124-3（R609）：c、p 是原金額，近一年配息合計用 c ÷ m
            if x := hold_split([r[0] for r in epx[code]], [r[2] for r in epx[code]], [r[3] for r in epx[code]], sp, (), w52_start):
                hsp[code] = x
            if code in nx_etf:
                E["nx"] = nx_etf[code]                         # 第 40 輪 F40-2：下一次除權除息預告（放在最後；沒有就不輸出）
            if code in sh_etf:
                E["sh"] = sh_etf[code]                         # 第 43 輪 F43-2：集保股權分散（放在最後；沒有就不輸出）
            if (epf := etf_perf(epx[code], m, eev.get(code, ()), p_days, idx_close["TWSE"], w52_start)) is not None:
                E["epf"] = epf                                 # 第 46 輪 F46-1：近期表現（含息；放在最後；沒有就不輸出）
            if code in gone and E.pop("epf", 1):
                epf = None                                     # 第 155 輪 E154-5：沒有最新行情，近期表現不輸出（同股票）
            if m in dtm and (edt := dt_stock([r[0] for r in epx[code]], [r[5] for r in epx[code]], dtr.get(code, {}), dtm[m], p_days)):
                E["dt"] = edt                                  # 第 55 輪 F55-4：當沖（分母 etf_daily.volume；放在最後）
                if edt["r"] is not None:
                    dt_seen.append((m, code, edt["r"]))
            if dvy := div_years(oe := [{"d": d, "t": "息", "src": "etf", "a": (None, float(x), None)} for d, _, _, x in eev.get(code, ())]):
                E["dvy"] = {"f": str(ev_from), "y": dvy, **div_unit(oe, sp)}            # 第 90 輪 D637：歷年配息（放在最後；沒有就不輸出）
            _write(p, E)
            edv[code] = etf_div_row(E.get("dv", []), latest_date)
            if "dvc" in edv[code] and date.fromisoformat(E["prices"]["d"][0]) > date.fromisoformat(E["prices"]["d"][-1]) - timedelta(days=365):
                edv[code]["y1"] = 1                            # 第 86 輪 D571：第一筆行情晚於最後一筆往前 365 天（同個股頁）→ 配息率標「未滿一年」
            if "dvc" in edv[code]:
                edv[code].update(etf_div_mult([(e[0], float(e[3])) for e in eev[code]], sp, latest_date))   # 第 140 輪 F139-4
                edv[code].update(etf_div_less([(e[0], float(e[3])) for e in eev[code]], sp, latest_date))   # 第 190 輪 B190-2
            for k, _, r, i, _ in epf or ():                    # 第 46 輪 F46-3：ETF 列表的含息報酬欄（放在配息欄之後；缺值不輸出）與加權同期
                if k in EPF_KEYS and r is not None:
                    edv[code][EPF_KEYS[k]] = r
                if k in EPF_KEYS and i is not None:
                    eix.setdefault(k, i)
            n_etf, kb_etf = n_etf + 1, kb_etf + p.stat().st_size / 1024
            if xd := ex_today(E.get("dv", []), E.get("dv", []), latest_date):
                edv[code]["xd"] = xd                           # 第 156 輪 F156-2
            if r_ := xr_recent(E.get("dv", []), E.get("dv", []), latest_date):
                xr[code] = r_
            e_ch, e_rel = etf_changes(*([r[k] for r in epx[code]] for k in (0, 4, 6)), m, eev.get(code, ()), E.get("gx", []))
            if e_rel[-1] or e_ch[-1] is not None and e_ch[-1] != _f(epx[code][-1][6]):
                edv[code].update(ch=e_ch[-1], p=_f(_pct(epx[code][-1][4], e_ch[-1])), **({"rel": str(e_rel[-1])} if e_rel[-1] else {}))   # 第 172 輪 U169-B1：蓋過 etf_block 的官方 0；列表、自選、持股今日損益、頁首都讀這一列
            if she_d:                                          # 第 155 輪 E154-2（R891）：有持股資料、持股日不早於集保週的主動 ETF 用投信公布的淨資產（szd = 持股日）
                hd, hs = holdings[code][:2] if code in holdings else ([None], {})
                edv[code] = {**({"sz": round(float(hs[hd[-1]][0]) / YI, 2), "szd": str(hd[-1])} if hd[-1] and str(hd[-1]) >= she_d and hs[hd[-1]][0]
                                else etf_size(code, [(r[0], r[4]) for r in epx[code]], sp, sh_tot, date.fromisoformat(she_d), she_d4)), **edv[code]}
                if (h1 := sh_n.get((code, she_d))) is not None:  # 第 188 輪 A188-1（R1112）：受益人數、4 週增減（人）
                    h0 = sh_n.get((code, she_d4))
                    edv[code] = {"hn": h1, **({"hn4": h1 - h0} if h0 is not None else {}), **edv[code]}
    # 第 101 輪 Q99-1：清掉 etfp/ 不在這次名單的舊檔（只限 ETF 代號檔名；這次一檔都沒寫、或舊檔超過 ETFP_OLD_MAX 檔就不刪）
    etfp_old = sorted(p.stem for p in (SITE_DATA_DIR / "etfp").glob("*.json") if p.stem not in edv and re.fullmatch(r"\d{4,6}[A-Z]?", p.stem))
    if etfp_old and n_etf and len(etfp_old) <= ETFP_OLD_MAX:
        for c in etfp_old:
            (SITE_DATA_DIR / "etfp" / f"{c}.json").unlink()
    etfp_msg = "" if not etfp_old else f"；清掉不在名單的舊檔 {len(etfp_old)} 檔：{'、'.join(etfp_old)}" if n_etf and len(etfp_old) <= ETFP_OLD_MAX else f"；⚠️ 不在名單的舊檔 {len(etfp_old)} 檔，沒有刪除（這次寫 {n_etf} 檔，上限 {ETFP_OLD_MAX} 檔）"

    if futures:
        fd_ = date.fromisoformat(futures["d"][-1])
        futures["stl"] = next_settle(fd_, settle_closed(closed, fd_))   # 第 14 輪 F14-3：下次結算日；第 15 輪 F15-3 加下一年元旦
    replay_dates = [str(d) for d in dates[-REPLAY:]]
    latest = {
        "updated_at": status["collected_at"],     # 最後成功收集時間，不是匯出時間
        "status": status,
        "date": str(latest_date),
        "flow_date": str(dates[-1]),
        "nd": str(next(latest_date + timedelta(n) for n in range(1, 30) if is_trading_day(latest_date + timedelta(n), closed))),   # 第 88 輪 F87-6：下一交易日（休市表）
        "dates": replay_dates,
        "market": {k: {**v, "turnover": round(v["turnover"], 1)} for k, v in market.items()},
        "insti": {k: round(v, 1) for k, v in insti_total.items()},
        "insti_official": _insti_official(amount["TWSE"]),
        "insti_official_tpex": _insti_official(amount["TPEx"]),      # 第 9 輪 F9-1：上櫃官方（結構同 insti_official）
        "valuation": valuation,                                      # 第 9 輪 F9-4：市場估值一年位置
        "fin_progress": {**fp, "due": fin_due_dates(fp["q"])} if (fp := fin_progress(fin_counts, latest_date)) else None,   # 第 10 輪 B5；第 14 輪加截止日
        "insti_otc": {k: round(v, 1) for k, v in insti_otc.items()},
        "index": {code: {"date": str(rows[-1][0]), "c": _f(rows[-1][1]), "ch": _f(rows[-1][2]),
                         "p": _f(_pct(rows[-1][1], rows[-1][2])), "from": str(rows[-INDEX_DAYS:][0][0]),
                         "s": [_f(r[1]) for r in rows[-INDEX_DAYS:]]}
                  for code, rows in index_rows.items()},
        # 全市場日線未滿 52 週時 = 最早日線日期（高低點標示「區間」）；滿 52 週為 null
        "hl_from": str(db_first) if db_first > w52_start else None,
        "futures": futures,
        "futures_oi": futures_oi,
        "forecast": forecast,
        "margin": margin,
        "sbl": {m: market_sbl(sdates[m], srecent[m]) for m in ("TWSE", "TPEx") if sdates.get(m)} or None,   # 第 11 輪 B14
        "sbl_etf": {m: market_sbl([d], {d: [(p, b) for _, p, b in esbl_m[m].values()]}) for m, d in edates.items()} or None,   # 第 12 輪
        "etfs": etf_block(etf_latest, etf_margin_rows, esbl, edv),
        "holdings": {code: {"d": str(hd[-1]), "n": etf_names[code][0],
                            **({"u1": u} if (u := unit_change(hs, hd)) is not None else {})}
                     for code, (hd, hs, _) in holdings.items()},
        "active_rank": active_rank(holdings, tw, lambda c, d: close(c, d, False)) if holdings else None,   # 第 7 輪 F7-2
        # o：官方家數（資料日當天沒有為 null）；其餘為自算
        "breadth": {m: {"o": official_breadth.get(m), **b} for m, b in breadth_calc(b_series, b_days, b_turnover).items()},
        "groups": {
            "industry": group_flows(industries, daily, dates, REPLAY),
            "chain": chain_subs(group_flows(chains, daily, dates, REPLAY), chain_tree, snapshot),
            "concept": group_flows(concepts, daily, dates, REPLAY),
        },
        "alerts": alert_board(alerts),                          # 第 16 輪 F16-3：今日頁處置／注意清單
        "stocks": snapshot,
    }
    if latest["etfs"] and eix:
        latest["etfs"]["ix"] = {str(k): eix[k] for k in EPF_KEYS if k in eix}   # 第 46 輪 F46-3：{"20", "60", "y", "w"}
    if latest["etfs"] and she_d:
        latest["etfs"]["sd4"] = she_d4                          # 第 188 輪 A188-1：受益人數 4 週增減的比較日
        latest["etfs"]["sd"] = she_d                            # 第 155 輪 E154-2：規模（估）的集保資料日
    for code in gone.keys() & mn_gone.keys():                  # 第 186 輪 U186-B1（R1103）：m = [發言日, 主旨]，自選頁引用
        gone[code]["m"] = [mn_gone[code][0], mn_gone[code][2]]
    for code in gone.keys() & gone_ev.keys() - mn_gone.keys():
        if m := mn_swap([(d, mn_line(s)) for _, c_, _, d, _, s in mn_yr if c_ == code and d >= latest_date - timedelta(days=59)], gone[code]["d"], gone_ev[code]):
            gone[code]["m"] = m
    if gone:
        latest["gone"] = gone                                   # 第 99 輪 F82-10：搜尋找得到沒有最新行情、但有個股頁的股票；第 155 輪加 ETF（e = 1）
    if nx := nx_latest(nx_stock, nx_etf):
        latest["nx"] = nx                                       # 第 47 輪 F47-1a：自選頁、今日卡的即將除權息（空的時候不輸出）
    # 第 17 輪 F17-2：注意累計預警（推算）；第 267 輪 A267-1（R1382）：處置中、即將處置的也列（次數已從處置公告後重新起算，期間再達條件常會再次處置）
    latest["alerts"]["w"] = alert_watch(watch_notes, watch_days, ())
    if late := alert_late(Counter(stocks[x[0]]["market"] for x in latest["alerts"]["n"]), ("TWSE", "TPEx"), state["alerts_at"], watch_days):
        latest["alerts"]["late"] = late                         # 第 194 輪 B194-1：這些市場的接近處置改算到前一個交易日
        old = alert_watch(watch_notes, [x for x in watch_days if str(x) <= late["d"]], ())
        latest["alerts"]["w"] = sorted([x for x in latest["alerts"]["w"] if stocks[x[0]]["market"] not in late["m"]] +
                                       [x for x in old if stocks[x[0]]["market"] in late["m"]], key=lambda x: (-x[1], x[0]))
    sx, sx_off, sx_site = sx_export(sxp, p_days, latest_date, {v["industry"] for v in stocks.values() if v["market"] == "TWSE"})
    if sx:
        latest["sx"] = sx                                       # 第 51 輪 F51-3：證交所上市類股指數（沒有資料不輸出）
        _write(SITE_DATA_DIR / "sx.json", sx_hist(p_days, sxp, idx_close["TWSE"], sx))   # 第 80 輪 F80-1：類股指數歷史（今日頁點類股才載入）
    if latest_date in ixr_close:
        latest["ixr"] = {"d": str(latest_date), "pf": ixr_perf(p_days, ixr_close, w52_start)}   # 第 51 輪 F51-5：近期表現的加權報酬指數同期
    if fn := full_names(co_all, snapshot):
        latest["fn"] = fn                                       # 第 198 輪 B198-1（R1164）：搜尋用的公司全名
    latest["xr"] = xr                                           # 第 182 輪 B6
    latest["pfm"] = pf_medians(pf_all)                          # 第 181 輪 U181-3：近期表現的同類股中位數
    if mn_latest:
        latest["mn"] = mn_latest                                 # 第 53 輪 F53-4：今日卡的重大訊息（最新一個交易日發言日）
    if ir := {c: r for c, r in ir_export(ir_rows, latest_date).items() if c in snapshot}:
        latest["ir"] = ir                                       # 第 143 輪 F142-4：近期法說會（沒有就不輸出）；irx = 近 14 天有法說會公告、但沒有日期的發言日（依日期補抓的公告沒有日期）
        latest["irx"] = sorted({str(said) for _, said, d, _ in ir_rows if d is None and said > latest_date - timedelta(days=14)})
    if (bp := big_points(index_rows.get("TAIEX", []), prices, shares, {c for c, x in stocks.items() if x["market"] == "TWSE"})) is not None:
        latest["index"]["TAIEX"]["big"] = bp                    # 第 190 輪 B190-3：台積電占幾點
    if dtm:
        latest["dt"] = {m: {"d": str(d), "vp": vp, "fin": fin} for m, (d, fin, vp) in dtm.items()}   # 第 55 輪 F55-4：官方比重
        if (n_ := dt_net(dtnr)) and all(n_["d"] == str(d) for d, *_ in dtm.values()):
            latest["dtn"] = n_                                  # 第 188 輪 A188-2
    if hsp:
        latest["sp"] = hsp                                      # 第 132 輪 F130-4：近一年的分割、面額變更、大比例配股（沒有就不輸出）
    if hcr:
        latest["cr"] = hcr                                      # 第 171 輪 U169-A4：近一年的減資（沒有就不輸出）
    # screen.json 在 latest.json 之前寫：中途失敗時前端比對 d／fd 會顯示不同步
    S = screen_build(screen, {"d": str(latest_date), "fd": str(dates[-1]), "md": {m: str(d) for m, d in mlast.items()},
                              "sd": {m: str(d) for m, d in slast.items()}, "dtd": {m: [str(d), fin] for m, (d, fin, _) in dtm.items()},
                              "fhd": {m: str(d) for m, d in fh_d.items() if d}, **({"shd": sh_d} if sh_d else {}), **({"shd4": sh_d4} if sh_d4 else {})})   # 第 88 輪 F87-5b
    _write(SITE_DATA_DIR / "screen.json", S)
    _write(SITE_DATA_DIR / "latest.json", latest)
    size = (SITE_DATA_DIR / "latest.json").stat().st_size / 1024
    print(f"  📌 screen.json {(SITE_DATA_DIR / 'screen.json').stat().st_size / 1024:.0f} KB（營收月份 " +
          "、".join(f"{k[:4]}/{k[4:]} {v:,} 檔" for k, v in S["rmd"].items()) + "；季報 " +
          ("、".join(f"{k[:4]}Q{k[5]} {v:,} 檔" for k, v in S["fqd"].items()) or "無") + "）")
    print(f"  📌 還原事件 {n_ev} 筆（上櫃反推 {n_inferred} 筆）")
    lm_n = lambda m, v: sum(x["m"] == m and x.get("lm") == v for x in snapshot.values())   # 第 50 輪 F50-1：本站推算家數
    lm_o = lambda m, k: "--" if (official_breadth.get(m) or {}).get(k) is None else official_breadth[m][k]   # 官方家數（沒有 → --）
    print(f"  📌 收在漲停 上市 {lm_n('TWSE', 1)}／上櫃 {lm_n('TPEx', 1)}、跌停 上市 {lm_n('TWSE', -1)}／上櫃 {lm_n('TPEx', -1)}"
          f"（本站推算；官方 漲停 上市 {lm_o('TWSE', 'ul')}／上櫃 {lm_o('TPEx', 'ul')}、跌停 上市 {lm_o('TWSE', 'dl')}／上櫃 {lm_o('TPEx', 'dl')}）")
    print(f"  📌 ETF 個股 {n_etf} 檔，{kb_etf / 1024:.1f} MB（etfp/，原始價）{etfp_msg}")
    if tx is None:                                              # 第 51 輪：證交所指數
        print("  📌 證交所指數：尚未建立 twse_index（請執行 setup-db），類股指數與含息線不輸出")
    else:
        print(f"  📌 證交所指數 {sx['d'] if sx else '--'}：類股 {len(sx['r']) if sx else 0} 類；加權報酬指數 {sum(d in ixr_close for d in p_days)}／{len(p_days)} 天")
        if sx_off or sx_site:
            print(f"  📌 類股名稱對不到：官方 {'、'.join(sx_off) or '--'}；本站 {'、'.join(sx_site) or '--'}")
    if bad_all:
        print(f"⚠️  還原係數超出 {ADJ_MIN}～{ADJ_MAX}，未採用 {len(bad_all)} 筆：" +
              "、".join(f"{c} {d}（{f}）" for c, d, f in bad_all[:10]))
    if miss_all:
        print(f"⚠️  上市官方漲跌 0、收盤 ≠ 前收，但找不到除權息／減資事件 {len(miss_all)} 筆（維持「不比價」）：" +
              "、".join(f"{c} {d}" for c, d in miss_all[:10]))
    print(bs_note(bal is not None, bs_all))                     # 第 52 輪 F52-4（放在 ⚠️ 之後：test_iter51 執行「ETF 個股」到 if bad_all 這一段）
    print(news_note(news, mn_base, mn_latest))                  # 第 53 輪 F53-4
    print(dt_note(dtx and dtm, dt_seen))                        # 第 55 輪 F55-4
    print(co_note(prof is not None, sum(c in co_all for c in prices if c in stocks), co_out, sum(c not in listed for c in snapshot)))   # 第 59 輪 F59-3
    print(ipo_note(nl_all, n_ip))                              # 第 91 輪 F87-7
    print(f"✅ 匯出完成：資料日 {latest_date}，個股 {len(prices)} 檔，"
          f"類股 {len(latest['groups']['industry'])}、產業鏈 {len(latest['groups']['chain'])}、"
          f"概念 {len(latest['groups']['concept'])}，台指期 {len(futures['d']) if futures else 0} 天，"
          f"latest.json {size:.0f} KB")
    if str(dates[-1]) != str(latest_date):
        print(f"⚠️  法人資料只到 {dates[-1]}，資金流以該日為準")
    seconds = time.monotonic() - t0
    print(f"⏱️  匯出耗時 {seconds:.1f} 秒")
    return seconds
