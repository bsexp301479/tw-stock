# 第 215 輪分析 A：關鍵計算改壞時，測試抓不抓得到

2026-12-27，資料日 12/24。在 scratchpad 副本（`a215/`，不含 `.env`，`site/data` 也是複製的）做，沒有改專案程式與測試、沒有連資料庫、沒有發外部請求。

## 一、結論

- 挑 71 處各改壞一次：**48 處有測試驗算數字而擋下；10 處只有雜湊或逐字比對擋住；13 處完全沒擋住。**
- 沒擋住的集中在一個地方：`twstock/export.py` 的 `export_all`。個別函式（還原倍數、EPS、營收、填息、ROE…）都驗得很細，但**沒有任何測試把 `export_all` 整段跑過**，所以「把哪一欄、乘什麼、放進哪個欄位」寫錯時全部測試照樣通過。例：外資和投信對調、法人金額差 1,000 倍、52 週高低改用原始價，都是 0 FAIL。
- 網頁端沒有驗算的是排行、部分選股條件、融資金額、MACD、持股近 20 日。
- **現在的程式沒有算錯**（第四節，用 12/24 的實際資料另算，1,995 檔 0 筆不符）。這輪是補防護，使用者畫面不會有變化。
- 傾向補 6 個測試，約 190 行，都不連資料庫，合計約 1 秒。草稿已在副本跑過：原程式通過，上面 23 處抓到 22 處（剩下的 P29 不值得補）。

## 二、最值得補的測試（依影響排序）

| 順序 | 測試 | 輸入 → 期望 | 擋下的改壞 | 看錯時的影響 |
|---|---|---|---|---|
| 1 | `test_export_all`：假資料庫把 `export_all` 整段跑一次 | 3 檔、30 天。甲收 119、外資 1,000 張、投信 300 張、合計 1,100 張 → 外資 1.19 億、投信 0.36、合計 1.31；5 日 6.43；除息前最高 126 → 還原 52 週高 121、低 89.18；5、20 日報酬 4.39%、18.75%；水泥類股 0.63 億、+0.32%；加權 1,290 漲 10 → 0.78% | P07 P08 P17 P18 P23 P28 P30 P34 P35 P36 P38 P39 P40 P41（14 處） | 最高：今日頁、個股頁首、排行、選股、族群全部用這些數字 |
| 2 | `test_rank`：真的執行 `renderRank` | 5 檔 → 法人買超 1 日 BCA、5 日 CB；賣超 5 日 AE；只看上市 CA；量比 BCEA | J15 J16 J17 J29 | 高：排行順序、1 日與 5 日、市場篩選 |
| 3 | `test_screen`：25 個選股條件的方向與邊界 | 門檻 10，值 9、10、11、沒有資料 → 例如本益比 1,1,0,0、殖利率 0,1,1,0 | J14（J13 已有測試） | 高：名單整個相反 |
| 4 | `test_margin_amount` | 融資增 500 張、收盤 80 → 0.4 億；餘額 5,500 張 → 增加率 10%；借券 5 日減 2,000 張 → −1.6 億 | J18 | 中高：融資增減、借券增加排行 |
| 5 | `test_hold_20d` | 1,000 股 100 → 120、2,000 股 50 → 45 → 合計 200,000 → 210,000；各檔 +20,000、−10,000 | J25 | 中：自選頁有填持股的人 |
| 6 | `test_macd` | 60 筆收盤，Python 另算一遍，差 < 1e-9 | J05 | 中低：副圖與技術面卡的 MACD |

**1 最值得做**，一個測試就涵蓋 14 處；時間不夠時只做 1～3。

第 1 項的取捨：
- 好處：真的執行組裝那段，不看原始碼長相，改寫程式時不用跟著改測試。
- 成本：27 個 `_load_*` 之類的讀取函式用固定回傳值代替。以後 `export_all` 多讀一張表時，可能要在 `LOAD` 或 `Cur.T` 加一行。
- 沒涵蓋：融資、借券、季報、ETF、股權分散的接線（假資料是空的）；這些的計算函式各有測試。ETF 列表的接線沒有逐一改壞，不能說有防護。

## 三、改壞結果

做法：每處改壞後先跑提到該函式的測試，沒抓到的再用全部測試跑過。同一位置只多加一個空格（意思不變）當對照：對照也失敗的先當「比對文字」，再逐一看失敗內容；其中 P03、P09、P26、P27、P31、J03、J20、J24 其實有核對數字，歸在「擋下」。未改動的副本用同一批 67 個測試跑，0 FAIL。J05 等的雜湊鎖只在改動時提醒「這段變了」，更新雜湊後就沒有防護。

**完全沒擋住（13）**：P07 法人金額少乘(單位)；P08 外資欄讀成投信；P17 52週高低用原始價；P18 52週最低取最高價欄；P23 上市成交額多計(市場錯)；P28 三大法人合計漏投信；P29 台灣換日:收盤用UTC(py)；P30 族群合計漏一檔；P34 個股頁外資張數讀成投信；P36 投信連買天數讀外資；P38 指數漲跌幅用昨收當今收；P39 個股本益比淨值比欄對調(總表)；P40 選股報酬用未還原收盤。

**只有雜湊或逐字比對（10）**：P35 總表法人5日少一天；P41 近期表現用未還原收盤；J05 MACD 訊號線參數；J14 本益比條件方向；J15 排行方向反(總表)；J16 排行方向反(選股檔)；J17 排行市場篩選失效；J18 融資增減金額少乘千；J25 持股20日走勢起點；J29 排行5日看成1日。

**有驗算數字（48）**：P01 還原倍數反向(匯出)；P02 還原事件當天也乘；P03 N日報酬基準差一天；P04 近期表現基準差一天；P05 今年以來基準用第一個交易日；P06 漲跌幅分母用今收；P09 法人5日多加一天；P10 近4季EPS少一季；P11 累計年增比到前年；P12 官方累計年增分子分母反；P13 EPS年增比錯季(基期)；P14 處置迄日取最早；P15 千張比率取上一週；P16 千張4週增減反號；P19 大盤融資維持率用張數；P20 市值單位(股數/1000)；P21 借券5日增減反號；P22 漲跌家數漲跌反；P24 配息合計天數；P25 填息天數少一天；P26 泡泡圖市值權重漏漲跌；P27 ROE只除本季權益；J01 還原倍數反向(K線)；J02 週K收盤取第一天；J03 週K成交量不累加；J04 MA 少一天；J06 個股頁近一年股利合計率分母；J07 持股證交稅漏扣；J08 今日損益用現價乘；J09 持股合計今日損益漏加；J10 質借維持率分母；J11 除權息參考價加股利；J12 漲停級距用參考價；J13 選股 >= 變 <=；J19 ETF配息率分母；J20 折溢價正負反；J21 台灣時區改UTC；J22 比較頁最大跌幅高點；J23 比較頁年化波動倍數；J24 持股年度股利月份錯；J26 今日類股漲跌排序反；J27 平均成本漏手續費；J28 距除息天數；P31 ETF折溢價正負反(匯出)；P32 族群漲跌改簡單平均；P33 族群5日資金少一天；P37 EPS年增分母取本季；J30 持股占比分母。

P29（`config.tw_now` 少 8 小時）沒擋住但不列入：函式只有一行、時區是固定位移，網頁自己的換日（J21）已有測試。

## 四、現在的數字有沒有算錯

用 `site/data/stocks/*.json` 的日線、法人張數、事件另寫程式重算 `latest.json`、`screen.json`，1,995 檔：

| 項目 | 筆數 | 不符 |
|---|---:|---:|
| 外資、投信、自營、合計 1 日與 5 日金額 | 各 1,995 | 0 |
| 52 週高、低（還原） | 各 1,995 | 0 |
| 漲跌幅 | 1,958 | 0 |
| 5、20、60 日報酬 | 各 1,995 | 0 |
| 個股頁近期表現各區間 | 11,971 | 0 |
| 漲跌家數（上市 654／326／107、上櫃 478／304／89） | 2 市場 | 0 |
| 族群 1 日、5 日資金 = 成分股加總 | 全部族群 | 0 |

法人合計重算 289.9、−112.2、33.5 億，網站 289.7、−112.3、33.4；差距來自個股檔的張數已四捨五入。金額的容許誤差也依張數四捨五入放寬，所以很小的差（0.5 張以內）看不出來。

沒驗到：族群漲跌幅、融資借券、季報、ETF 沒有在這次用實際資料重算（前幾輪做過）；網頁沒有開瀏覽器。

## 五、待使用者決定

- **D-A**：補第二節的測試。傾向 6 個都做，新檔一支（`test_iter215.py`），不動程式、不動舊測試、不重新匯出。
- 舊的雜湊鎖不動。

## 六、測試草稿

兩段放在 `tests/` 下即可執行，已在副本通過。SA 要處理：合併成一支；沒有 node 的環境照舊略過（`T._node` 回傳 None 時草稿會失敗）；第 1 段放進全部測試時約 0.2 秒，第 2 段約 0.6 秒。

### 第 1 項

```python
"""匯出整段：假資料庫跑一次 export_all，核對 latest.json、screen.json、個股檔的數字。不連網、不連資料庫。"""
import contextlib
import io
import json
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twstock import export as X  # noqa: E402

DAYS = [d for i in range(60) if (d := date(2026, 1, 5) + timedelta(i)).weekday() < 5][:30]
STK = (("1111", "甲", "TWSE", "水泥", 100), ("2222", "乙", "TWSE", "水泥", 50), ("3333", "丙", "TPEx", "食品", 20))
FTD = {"1111": (1000, 300, -200), "2222": (-2000, 100, 0), "3333": (4000, -50, 1000)}     # 每天外資、投信、自營（張）


def _prices():
    """甲每天漲 1 元，第 26 天（i = 25）除息 10 元；乙每天跌 0.5 元；丙第一天後不動。股數各 1 億股；成交額 = 收盤 × 100 萬股 ×（i + 1）。"""
    out = []
    for c, _, _, _, b in STK:
        for i, d in enumerate(DAYS):
            px, ch = {"1111": (b + i - 10 * (i >= 25), 1), "2222": (b - i / 2, -.5), "3333": (b, 0)}[c]
            f, t, dl = (x * 1000 for x in FTD[c])
            out.append((c, d, px, px + 2, px - 3, px, 1e6, px * 1e6 * (i + 1), ch if i else 0, f, t, dl, f + t + dl, 10 ** 8))
    return out


class Cur:
    T = (("margin_market", []), ("FROM daily_prices d\n        JOIN stocks", _prices()), ("FROM (SELECT DISTINCT trade_date FROM daily_prices) d", [(d,) for d in DAYS[::-1]]),
         ("MAX(trade_date) FROM daily_prices", [(DAYS[-1],)]), ("SELECT stock_code, stock_name", [x[:4] for x in STK]), ("SELECT stock_code, shares", [(x[0], 10 ** 8) for x in STK]),
         ("SELECT DISTINCT TOP", [(d,) for d in DAYS[::-1]]), ("FROM stock_fundamentals", [("1111", 12.5, 1.5, 4.0, DAYS[-1])]),
         ("FROM price_events", [("1111", DAYS[25], "息", 124.0, 114.0, "twse", None, 10.0, 10.0, None)]),
         ("FROM market_index", [(k, d, b + i * 10, 10) for k, b in (("TAIEX", 1000), ("TPEX", 500)) for i, d in enumerate(DAYS)]))

    def execute(self, sql, *_):
        self.r = next((v for k, v in self.T if k in sql), [])
        return self

    def fetchall(self):
        return self.r

    def __iter__(self):
        return iter(self.r)


LOAD = dict(_load_twse_index=None, _load_valuation=(None, {}, None, {}, {}), _load_margin=({},) * 5, _load_etfs=({}, None), _load_holdings={}, _load_breadth={},
            _load_financials=({}, {}, {}, defaultdict(dict)), _load_balance=None, _load_sbl=({},) * 3, _load_qfii={}, _load_etf_sbl=({},) * 3, load_closed=set(), _load_etf_hist=({},) * 4,
            _load_etf_events={}, _load_share=[], news_state=(False, {}), _load_dt=None, _load_profile=None, newlisting_rows=None, load_oi={}, _load_futures=None, _load_futures_oi=None,
            _load_chains=({},) * 3, share_exists=False, load_concepts={"題材": ["1111", "2222"]}, load_state={"notices": {}, "alerts_at": {}}, build_status={"collected_at": "x"})


def run():
    with tempfile.TemporaryDirectory() as t, contextlib.ExitStack() as es, contextlib.redirect_stdout(io.StringIO()):
        for k, v in LOAD.items():
            es.enter_context(mock.patch.object(X, k, return_value=v))
        es.enter_context(mock.patch.object(X, "SITE_DATA_DIR", Path(t)))
        es.enter_context(mock.patch.object(X.db, "connect", return_value=mock.Mock(cursor=Cur)))
        X.export_all()
        return [json.loads((Path(t) / f).read_text(encoding="utf-8")) for f in ("latest.json", "screen.json", "stocks/1111.json", "stocks/3333.json")]


def eq(name, got, want):
    assert got == want, f"{name}：{got} ≠ {want}"


def test_export_all():
    L, S, a, c = run()
    s, t, u = (L["stocks"][k] for k in ("1111", "2222", "3333"))
    # 甲：收盤 119；外資 1,000 張 = 1.19 億、投信 300 張 = 0.357 億、自營 −200 張、合計 1,100 張 = 1.309 億；近 5 日收盤 115～119 合計 585
    eq("甲 1 日", [s[k] for k in ("c", "p", "n1", "f1", "t1", "d1")], [119, .85, 1.31, 1.19, .36, -.24])
    eq("甲 5 日", [s[k] for k in ("n5", "f5", "t5", "d5")], [6.43, 5.85, 1.75, -1.17])                    # 585 × 1,100 ÷ 10 萬 = 6.435；投信 1.755（二進位小數略小，進位成 6.43、1.75）
    eq("連買天數", [[x[k] for k in ("s", "fs", "ts")] for x in (s, t, u)], [[30, 30, 30], [-30, -30, 30], [30, 30, -30]])
    eq("本益比、淨值比、殖利率", [s[k] for k in ("pe", "pb", "dy")], [12.5, 1.5, 4.0])
    f = 114 / 124                                                                                      # 除息前的價格 × 114 ÷ 124
    eq("甲 52 週高低（還原）", [s["h52"], s["l52"]], [121, round(97 * f, 2)])                               # 沒有還原會是 126、97
    eq("大盤", L["market"], {"TWSE": {"up": 1, "down": 1, "flat": 0, "turnover": round((119 + 35.5) * .3, 1)}, "TPEx": {"up": 0, "down": 0, "flat": 1, "turnover": 6.0}})
    eq("法人合計（億）", L["insti"], {"foreign": 1.3, "trust": .4, "dealer": 0.0})
    eq("上櫃估算", L["insti_otc"], {"foreign": .8, "trust": -.0, "dealer": .2})
    eq("加權指數", [L["index"]["TAIEX"][k] for k in ("c", "ch", "p")], [1290, 10, .78])
    g = L["groups"]["industry"]
    eq("族群", [(x["name"], x["codes"], x["net_1d"]) for x in g], [("食品", ["3333"], .99), ("水泥", ["1111", "2222"], .63)])      # 1.309 − 0.6745
    eq("水泥漲跌（市值加權）", next(x for x in g if x["name"] == "水泥")["chg_1d"], round((118 * 1 / 118 + 36 * -.5 / 36) / (118 + 36) * 100, 2))
    i = S["codes"].index("1111")
    r = [round((119 / (b * k) - 1) * 100, 2) for b, k in ((124, f), (109, f))]                         # 5 個交易日前（i = 24）收 124、20 個交易日前（i = 9）收 109
    eq("甲 5、20 日報酬（還原）", [S["r5"][i], S["r20"][i]], r)
    eq("近期表現同選股", [x[2] for x in a["pf"][:2]], r)
    eq("個股檔法人（張）", [[x["insti"][k][-1] for k in ("f", "t", "dl", "n")] for x in (a, c)], [[1000, 300, -200, 1100], [4000, -50, 1000, 4950]])
    eq("市值、週轉率", [S["mc"][i], S["to"][i]], [119.0, 1.0])


if __name__ == "__main__":
    test_export_all()
    print("OK")
```

### 第 2～6 項

```python
"""排行、選股條件、技術指標、持股走勢：把網頁函式取出，用固定輸入核對數字。"""
import json
import re
import sys
from pathlib import Path

import test_iter52 as T

ROOT = Path(__file__).resolve().parent.parent
APP, STK = ((ROOT / "site" / p).read_text(encoding="utf-8") for p in ("app.js", "stock.js"))


def node(js):
    o = T._node(js)
    assert o != "ERR", "JS 執行錯誤"
    return json.loads(o) if isinstance(o, str) else o


def test_rank():
    """真的執行 renderRank，看表格收到的代號順序（5 日、1 日、市場、成交額門檻、賣超、融資）。"""
    S = {"A": dict(m="TWSE", tv=9, n1=1, n5=-5), "B": dict(m="TPEx", tv=9, n1=3, n5=2), "C": dict(m="TWSE", tv=9, n1=2, n5=8), "D": dict(m="TWSE", tv=.1, n1=99, n5=99), "E": dict(m="TWSE", tv=9, n1=-4, n5=-1)}
    X = [dict(code=c, m=x["m"], tv=x["tv"], vr=v) for (c, x), v in zip(S.items(), (1, 5, 3, 9, 2))]
    cut = lambda a, b: APP[APP.index(a):APP.index(b, APP.index(a))]
    js = cut("const RANKS = [", "const RANK_GROUPS") + "const RANK_FILTER = {}, RANK_COLS = { vr: ['vr'] };\n" + T._grab(APP, "isNum") + "\n" + T._grab(APP, "renderRank") + f"""
const S0 = {json.dumps(S)}, X0 = {json.dumps(X)}; let got, st;
const App = {{ latest: {{ stocks: S0 }} }}, history = {{ replaceState() {{}} }}, location = {{ hash: '' }}, document = {{}};
const localStore = (k, d, v) => v !== undefined ? st[k] = v : st[k] ?? d, loadScreen = async () => ({{ sd: {{}}, md: {{}}, rows: {{}} }}), screenRows = () => X0;
const stockTable = l => {{ got = l.map(x => x[0]); throw 0; }}, screenTable = l => {{ got = l.map(x => x.code); throw 0; }};
(async () => {{ const out = []; for (const [id, o] of {json.dumps([["n+", {}], ["n+", {"rspan": "5"}], ["n-", {}], ["n-", {"rspan": "5"}], ["n+", {"mkt": "TWSE"}], ["n+", {"mkt": "TPEx"}], ["n+", {"rtv": "0"}], ["vr", {}], ["vr", {"mkt": "TWSE"}]])}) {{
  st = {{ ...o }}; got = null; App.rank2 = null; try {{ await renderRank(id); }} catch (e) {{ if (e) got = String(e); }} out.push([].concat(got).join('')); }} console.log(JSON.stringify(out)); }})();"""
    got = node(js)
    assert got == ["BCA", "CB", "E", "AE", "CA", "B", "DBCA", "BCEA", "CEA"], got


# 條件 → (欄位, 剛好等於門檻算不算, 門檻以上 1／以下 -1)
COND = {"tv": ("tv", 1, 1), "mc": ("mc", 1, 1), "mcl": ("mc", 1, -1), "to": ("to", 1, 1), "cg": ("c", 1, 1), "cl": ("c", 1, -1), "p": ("p", 1, 1), "r5": ("r5", 1, 1), "bx": ("b20", 1, -1), "vr": ("vr", 1, 1),
        "rs20": ("rs20", 0, 1), "rs60": ("rs60", 0, 1), "rl": ("rsi", 1, -1), "ru": ("rsi", 1, 1), "fs": ("fs", 1, 1), "ry": ("ry", 1, 1), "roe": ("roe", 1, 1), "dr": ("dr", 1, -1),
        "pe": ("pe", 1, -1), "dy": ("dy", 1, 1), "pb": ("pb", 1, -1), "pbp": ("pbp", 1, -1), "nxd": ("nxa", 1, -1), "mnd": ("mna", 0, -1), "lyr": ("ly", 0, -1)}


def test_screen():
    """25 個條件：門檻 10，值 9、10、11、沒有資料 各符不符合。"""
    a = APP.index("const scrGe = ")
    js = "const App = {}, SCR_COLS = {}, MARGIN_BASE = 1000, m5Base = 0, epsTurn = 0, DVS_TITLE = '', DV_TITLE = '';\n" + T._grab(APP, "isNum") + "\n" + "\n".join(APP[a:].split("\n")[:3]) + "\n"
    b = APP.index("const SCREEN_CONDS = [")
    js += APP[b:APP.index("\n];", b) + 3] + f"""
const K = {json.dumps(COND)}, out = {{}}; for (const k in K) {{ const c = SCREEN_CONDS.find(c => c.id === k); out[k] = [9, 10, 11, null].map(v => +!!c.f({{ [K[k][0]]: v }}, 10, {{}})); }}
console.log(JSON.stringify(out));"""
    got, want = node(js), {k: [int(d < 0), e, int(d > 0), 0] for k, (_, e, d) in COND.items()}
    assert got == want, {k: got.get(k) for k in want if got.get(k) != want[k]}


def test_margin_amount():
    """融資 1 日增 500 張、收盤 80 元 → 0.4 億；增加率 = 500 ÷（5,500 − 500）= 10%；借券 5 日減 2,000 張 → −1.6 億。"""
    js = T._grab(APP, "isNum") + "\nconst MARGIN_BASE = 1000, App = {};\n" + T._grab(APP, "screenRow") + """
const x = screenRow('A', { c: 80 }, { d: '2026-12-24', rows: { A: { m1: 500, mb: 5500, l5: -2000 } } }); console.log(JSON.stringify([x.ma1, x.mr1, x.la5, x.ma5]));"""
    got = node(js)
    assert got == [.4, 10, -1.6, None], got


def test_macd():
    """MACD(12,26,9)：Python 另算一遍（第一筆當起點）。"""
    C = [100 + (i * 7 % 11) + i / 3 for i in range(60)]

    def ema(a, p):
        o = [a[0]]
        for x in a[1:]:
            o.append(x * 2 / (p + 1) + o[-1] * (1 - 2 / (p + 1)))
        return o
    dif = [a - b for a, b in zip(ema(C, 12), ema(C, 26))]
    dea = ema(dif, 9)
    m = node(T._grab(STK, "calcMACD") + f"\nconst m = calcMACD({json.dumps(C)}); console.log(JSON.stringify([m.dif.at(-1), m.dea.at(-1), m.hist.at(-1)]));")
    assert all(abs(a - b) < 1e-9 for a, b in zip(m, (dif[-1], dea[-1], dif[-1] - dea[-1]))), m


def test_hold_20d():
    """持股近 20 日：甲 1,000 股 100 → 120、乙 2,000 股 50 → 45，合計 200,000 → 210,000；各檔 +20,000、−10,000。"""
    D = [f"2026-{m:02}-{d:02}" for m, d in [(1, i) for i in range(1, 32)]][:21]
    js = T._grab(APP, "holdDy") + f"""
const D = {json.dumps(D)}, esc = s => s, dvBad = new Set(), App = {{ latest: {{ date: D[20] }}, cmpIx: {{ d: D }}, nav: 0, stockCache: {{ A: {{ prices: {{ d: D }}, k: 0 }}, B: {{ prices: {{ d: D }}, k: 1 }} }} }};
const cmpAdj = d => D.map((_, i) => d.k ? 50 - i / 4 : 100 + i), cmpAt = (d, a, t) => [t, a[d.indexOf(t)]], r = (c, q) => ({{ c, h: [q, 1], v: 1n, x: {{ n: c }} }});
const o = holdDy({{ s: {{ rows: [r('A', 1000), r('B', 2000)] }}, e: {{ rows: [] }} }}); console.log(JSON.stringify([o.S[0], o.S[20], o.C, o.n]));"""
    got = node(js)
    assert got == [200000, 210000, [["A", 20000], ["B", -10000]], 2], got


if __name__ == "__main__":
    bad = 0
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try:
                f(); print("OK", n)
            except Exception as e:
                bad = 1; print("FAIL", n, type(e).__name__, str(e)[:300])
    sys.exit(bad)
```
