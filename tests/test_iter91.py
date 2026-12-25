"""第 91 輪（不連網、不連資料庫）：F87-7 新上市承銷價（上市 new_listing）與上櫃首日參考價、check 一行。
解析用 2026-12-18 實測回應的 6 列原文做 fixture（另補合成列到列數下限）；匯出、check 的函式用合成資料執行，畫面取出 stock.js 的函式在 node 執行；
檢查函式都接受原始碼字串，最後的 test_contrast 把原始碼改壞（反證），確認對應的檢查會失敗。

  python3 tests/test_iter91.py
"""
import contextlib
import hashlib
import io
import json
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from twstock import db, export, health  # noqa: E402
from twstock.collectors import newlisting as NL  # noqa: E402
from twstock.fetch import SchemaError  # noqa: E402
import test_iter03 as t3  # noqa: E402
import test_iter52 as T52  # noqa: E402
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402
import test_iter62 as T62  # noqa: E402
import test_iter75 as T75  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
NLS, EXP, HEA, CAT, STK, APP, HTML, DDL, DBL, README, MAIN = (SRC(p) for p in (
    "twstock/collectors/newlisting.py", "twstock/export.py", "twstock/health.py", "twstock/collectors/catchup.py", "site/stock.js", "site/app.js",
    "site/index.html", "twstock/db.py", "docs/dblayout.md", "README.md", "twstock/__main__.py"))
_grab, _node, _mut, _grab_py, _fn = T56._grab, T56._node, T52._mut, T52._grab_py, T52._fn
WORDS = T61.WORDS | T62.WORDS | T75.WORDS
SHA = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
H12 = lambda s: hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]
D = date.fromisoformat
OLD_STK = "79a1d97a"
README_T = "python3 tests/test_iter91.py                     # 第 91 輪測試（新上市承銷價、上櫃首日參考價、new_listing、check 一行）"

# ─── 解析（驗收 3、4）：實測回應原文 6 列 ─────────────────────────────────
K = ("Code", "Company", "ApplicationDate", "Chairman", "AmountofCapital ", "CommitteeDate", "ApprovedDate", "AgreementDate", "ListingDate",
     "ApprovedListingDate", "Underwriter", "UnderwritingPrice", "Note")
FIX = [dict(zip(K, r)) for r in (
    ("7867", "特力屋", "1150429", "何湯雄", "960000", "1150609", "1150721", "1150730", "", "1151030", "福邦", "44.06", ""),
    ("6467", "泰合", "1150327", "李世仁", "523711", "1150507", "1150519", "1150528", "", "1151020", "元大", "105.60", "科技事業"),
    ("5236", "凌陽創新", "1150416", "黃洲杰", "600040", "", "1150616", "1150624", "", "1150716", "福邦", "", "櫃轉市"),
    ("9938", "百和", "", "陳宏博", "780000", "", "", "", "", "", "", "18.00", ""),
    ("3717", "聯嘉投控", "", "黃國欣", "2078454", "", "", "", "", "1140815", "", "", "聯嘉光電(6288)於當日下市，轉投控上市"),
    ("5907", "大洋-KY", "1001014", "顏思文", "1820000", "1001206", "1001227", "", "1010116", "1010606", "元大", "120.00", ""))]


def raw(extra=(), dated=300, undated=200):
    """fixture ＋ 合成列（有上市日期 dated 列、沒有 undated 列）湊到列數下限。"""
    fill = [{**FIX[0], "Code": f"8{i:03d}", "ApprovedListingDate": "1100104"} for i in range(dated)]
    return [*FIX, *extra, *fill, *({**FIX[3], "Code": f"9{i:03d}"} for i in range(undated))]


def check_parse(src=NLS):
    ns = dict(vars(NL))
    exec(re.search(r"^KEYS = .*\n", src, re.M).group(0) + _grab_py(src, "parse_newlisting"), ns)
    f = ns["parse_newlisting"]
    rows, sk = f(raw())
    by = {r["code"]: r for r in rows}
    ok = (sk == 201 and len(rows) == 305 and by["7867"] == {"code": "7867", "listed": D("2026-10-30"), "price": Decimal("44.06"), "note": None}
          and by["6467"]["note"] == "科技事業" and by["5236"]["price"] is None and by["5236"]["note"] == "櫃轉市" and "9938" not in by
          and by["3717"]["price"] is None and by["5907"]["listed"] == D("2012-06-06"))       # 上市日用 ApprovedListingDate，不是 ListingDate
    for p in ("", "-", "--", "0", "0.00", "-5"):
        ok = ok and {r["code"]: r for r in f(raw([{**FIX[1], "Code": "1111", "UnderwritingPrice": p}]))[0]}["1111"]["price"] is None
    dup = f(raw([{**FIX[0], "UnderwritingPrice": "99.00"}, {**FIX[1], "Code": "　 2222 "}]))
    ok = ok and dup[1] == 202 and {r["code"]: r for r in dup[0]}["7867"]["price"] == Decimal("44.06") and "2222" in {r["code"] for r in dup[0]}
    for bad in ({"x": 1}, raw()[:499], raw(dated=290), raw([{**FIX[0], "Code": "3333", "UnderwritingPrice": "44.065"}]),
                raw([{k: v for k, v in FIX[0].items() if k != "Note"}])):
        try:
            f(bad)
            return False
        except SchemaError:
            pass
    return ok and ns["KEYS"] == {"code": "Code", "listed": "ApprovedListingDate", "price": "UnderwritingPrice", "note": "Note"}


def test_parse():
    assert check_parse()


# ─── 寫入、收集接線（驗收 5、8～14）─────────────────────────────────────
class Cur:
    def __init__(self, table=True, merge=(), boom=False):
        self.table, self.merge, self.boom, self.sql = table, merge, boom, []

    def execute(self, sql, *p):
        self.sql.append((sql, p))
        if "MERGE" in sql and self.boom:
            raise db.pyodbc.Error("42000", "x")
        self.out = [(1 if self.table else None,)] if "OBJECT_ID" in sql else list(self.merge)
        return self

    def fetchone(self):
        return self.out[0]

    def fetchall(self):
        return self.out


def _collect(cur, src=NLS):
    ns = dict(vars(NL))
    exec(_grab_py(src, "collect_newlisting"), ns)
    conn, got, buf = mock.Mock(cursor=lambda: cur), [], io.StringIO()
    with mock.patch.object(db, "connect", lambda: conn), contextlib.redirect_stdout(buf):
        ns["request"] = lambda *a, **k: got.append(a) or raw()
        try:
            r = ns["collect_newlisting"](D("2026-12-18"))
        except (RuntimeError, db.pyodbc.Error) as e:
            r = e
    return r, got, buf.getvalue(), conn


def check_collect(src=NLS):
    r0, got0, out0, _ = _collect(Cur(table=False), src)
    r1, got1, out1, c1 = _collect(cur := Cur(merge=[("INSERT", 0), ("UPDATE", 1), ("UPDATE", 0)]), src)
    r2, _, _, c2 = _collect(Cur(boom=True), src)
    m = cur.sql[-1]
    return (r0 is None and got0 == [] and out0 == NL.NO_TABLE + "\n" and r1 == (1, 1) and len(got1) == 1 and c1.commit.called
            and out1 == "  🏷️  最近上市公司：506 列（新增 1、承銷價或備註更新 1），不在股票清單 302 列，略過 201 列\n"
            and m[1][1:] == (D("2026-12-18"), D("2026-12-18")) and isinstance(r2, RuntimeError) and not c2.commit.called and c2.close.called)


def check_merge(src=NLS):
    m = re.search(r'MERGE_SQL = """(.*?)"""', src, re.S).group(1)
    w = " ".join(m.split())
    return ("MERGE new_listing AS t" in w and "JOIN stocks st ON st.stock_code = j.code" in w and "ON t.stock_id = s.stock_id AND t.listed = s.listed" in w
            and "WHEN MATCHED THEN UPDATE SET seen_date = ?, ipo_price = s.price, note = s.note," in w
            and "THEN t.updated_at ELSE GETDATE() END" in w and "(t.ipo_price = s.price OR t.ipo_price IS NULL AND s.price IS NULL)" in w
            and "(t.note = s.note OR t.note IS NULL AND s.note IS NULL)" in w and "VALUES (s.stock_id, s.listed, s.price, s.note, ?)" in w
            and "OUTPUT $action, IIF(inserted.updated_at <> deleted.updated_at, 1, 0);" in w and w.count("?") == 3)


def check_wire(cat=CAT):
    i, j = cat.index("    if wrote_prices:"), cat.index("    return written, errors, undated")
    a, b = cat.index('        _guard("industry", errors, update_industry)'), cat.index('        _guard("newlisting", errors, collect_newlisting)')
    ue = re.search(r"undated_errors = \[k for k in errors if k in \((.*?)\)\]", cat).group(1)
    return i < a < b < j and cat.count("collect_newlisting") == 2 and "newlisting" not in ue and "from .newlisting import collect_newlisting" in cat


def test_collect():
    assert check_collect() and check_merge() and check_wire()


def check_ddl(src=DDL, dbl=DBL):
    blk = re.search(r"\n    IF OBJECT_ID\('new_listing'\) IS NULL.*?\n    \)\n", src, re.S).group(0)
    cols = [re.sub(r"\s+--.*$", "", l.strip()) for l in blk.splitlines()[3:-1]]
    want = ["id          INT IDENTITY(1,1) PRIMARY KEY,", "stock_id    INT            NOT NULL REFERENCES stocks(stock_id),",
            "listed      DATE           NOT NULL,", "ipo_price   DECIMAL(10,2)  NULL CHECK (ipo_price > 0),", "note        NVARCHAR(60)   NULL,",
            "seen_date   DATE           NOT NULL,", "created_at  DATETIME       NOT NULL DEFAULT GETDATE(),",
            "updated_at  DATETIME       NOT NULL DEFAULT GETDATE(),", "CONSTRAINT UQ_new_listing UNIQUE (stock_id, listed)"]
    sec = dbl[dbl.index("### new_listing"):dbl.index("### company_profile")]
    rows = re.findall(r"^\| \d+ \| `(\w+)` \| ([A-Z0-9(),]+) \| (Y?) \|", sec, re.M)
    return (cols == want and src.index("CREATE TABLE company_profile (") < src.index("CREATE TABLE new_listing (") < src.index("ALTER TABLE stocks ADD shares")
            and "new_listing（第 91 輪）" in src and rows == [("id", "INT", ""), ("stock_id", "INT", ""), ("listed", "DATE", ""), ("ipo_price", "DECIMAL(10,2)", "Y"),
            ("note", "NVARCHAR(60)", "Y"), ("seen_date", "DATE", ""), ("created_at", "DATETIME", ""), ("updated_at", "DATETIME", "")]
            and "- UNIQUE `UQ_new_listing`：(stock_id, listed)" in sec and "| [`new_listing`](#new_listing) |" in dbl and "\n  └─ new_listing\n" in dbl)


def test_ddl():
    assert check_ddl() and sum("CREATE TABLE new_listing (" in x for x in db.DDL) == 1


# ─── 匯出 ipo_export（驗收 16～23）──────────────────────────────────────
L = D("2026-03-26")
DAYS = [D("2026-03-26"), D("2026-03-27"), D("2026-12-16"), D("2026-12-17")]
C, CH = [Decimal("60.5"), Decimal("61"), Decimal("80"), Decimal("79.8")], [Decimal("10.1"), Decimal("0.5"), Decimal("1"), Decimal("-0.2")]
NLX = {L: (Decimal("140.00"), None)}


def check_ipo(src=EXP):
    f, T = (lambda g: lambda *a: g(*a, set()))(_fn(export, src, "ipo_export")), D("2026-12-17")
    ok = (f("TWSE", L, DAYS, C, CH, NLX, [], T) == {"p": 140.0, "d": "2026-12-17", "c": 79.8}
          and f("TWSE", L, DAYS, C, CH, {L: (Decimal("140"), "櫃轉市")}, [], T) is None and f("TWSE", L, DAYS, C, CH, {L: (Decimal("140"), "創新板")}, [], T)["p"] == 140.0
          and f("TWSE", L, DAYS, C, CH, {D("2026-03-25"): (Decimal("140"), None)}, [], T) is None and f("TWSE", L, DAYS, C, CH, {L: (None, None)}, [], T) is None
          and f("TPEx", L, DAYS, C, CH, {}, [], T) == {"p": 50.4, "d": "2026-12-17", "c": 79.8}        # 60.5 − 10.1（Decimal 精確）
          and f("TPEx", D("2026-03-25"), DAYS, C, CH, {}, [], T) is None                              # 第一筆不是上櫃日（D683）
          and f("TPEx", D("2026-03-27"), DAYS, C, CH, {}, [], T) is None                              # 市轉櫃：日線早於上櫃日
          and f("TPEx", L, DAYS, [None, *C[1:]], CH, {}, [], T) is None and f("TPEx", L, DAYS, C, [None, *CH[1:]], {}, [], T) is None
          and f("TPEx", L, DAYS, [Decimal("1"), *C[1:]], [Decimal("1"), *CH[1:]], {}, [], T) is None
          and f("TWSE", L, DAYS, C[:3] + [None], CH, NLX, [], T) == {"p": 140.0, "d": "2026-12-16", "c": 80.0}     # 停牌：最後成交日
          and f("TWSE", L, DAYS, [None] * 4, CH, NLX, [], T) == {"p": 140.0}
          and f("TWSE", L, DAYS, C, CH, NLX, [L], T).get("x") is None and f("TWSE", L, DAYS, C, CH, NLX, [D("2026-12-17")], T)["x"] == 1
          and f("TWSE", L, DAYS, C[:3] + [None], CH, NLX, [D("2026-12-17")], T).get("x") is None
          and f("TWSE", L, DAYS, C, CH, NLX, [], D("2026-03-25")) is None and f("TWSE", None, DAYS, C, CH, NLX, [], T) is None)
    y = lambda l, t: f("TWSE", D(l), [D(l)], [Decimal("9")], [Decimal("0")], {D(l): (Decimal("10"), None)}, [], D(t))
    return ok and y("2025-12-17", "2026-12-17") is None and y("2025-12-18", "2026-12-17") is not None and y("2024-02-29", "2025-02-28") is not None \
        and y("2024-02-29", "2025-03-01") is None


def check_export_wire(src=EXP):
    ls = src.splitlines(keepends=True)
    i = next(k for k, l in enumerate(ls) if l.startswith("        ip = ipo_export(info[\"market\"], listed.get(code), d_, c, ch, (nl_all or {}).get(code, {}), "))
    note = '    print(ipo_note(nl_all, n_ip))                              # 第 91 輪 F87-7\n'
    return (ls[i + 1].startswith("        if ip:") and ls[i + 2] == '            co_all[code]["ip"] = ip\n' and ls[i + 4:i + 6] == ["\n", "        sj = {\n"]
            and '[e["d"] for e in events.get(code, [])], latest_date, closed)' in ls[i] and src.count('"ip"') == 1
            and "    nl_all = nl_map(newlisting_rows(cur))" in src and src.index("    nl_all = nl_map(") < src.index("    conn.close()\n    mlast")
            and src.index("    print(co_note(prof is not None") < src.index(note) < src.index('    print(f"✅ 匯出完成')
            and all(H12(_grab_py(src, n)) == h for n, h in (("profile_export", "b41dcac53541"), ("co_note", "02f6ca87414b"), ("pf_listed", "082d1825a800"))))


def check_note(src=EXP):
    f, n = _fn(export, src, "ipo_note"), {"TWSE": 30, "TPEx": 36}
    m = _fn(export, src, "nl_map")
    nl = m([("2072", L, Decimal("186"), None, L), ("2072", D("2001-01-02"), None, "x", L), ("1101", L, None, None, L)])
    return (f(nl, n) == "  📌 承銷價：上市 30 檔、上櫃首日參考價 36 檔（最近上市公司 3 列）" and m(None) is None and nl["2072"][L] == (Decimal("186"), None)
            and f(None, n) == "  📌 承銷價：尚未建立 new_listing（請執行 setup-db），上市不輸出承銷價；上櫃首日參考價 36 檔")


def test_export():
    assert check_ipo() and check_export_wire() and check_note()


# ─── check 一行（驗收 25）─────────────────────────────────────────────
def _rows(seen="2026-12-17"):
    return [("2072", D("2026-03-26"), Decimal("186"), None, D(seen)), ("5236", D("2026-07-16"), None, "櫃轉市", D(seen)),
            ("1101", D("2001-01-02"), Decimal("20"), None, D(seen)), ("7867", D("2026-10-30"), Decimal("44.06"), None, D(seen))]


TW = [("2072", D("2026-03-26"), D("2026-03-26")), ("5236", D("2026-07-16"), D("2025-10-30")), ("6467", D("2026-10-20"), D("2026-10-20")),
      ("7710", D("2026-10-27"), D("2026-10-27")), ("9999", D("2026-12-01"), None)]


def check_line(src=HEA):
    f, last = _fn(health, src, "newlisting_line"), D("2026-12-17")
    base = "最近上市公司（承銷價）：4 列，最近一筆上市 10/30（最近看到 12/17）；近 1 年上市 3 檔，有承銷價 2 檔"
    return (f((None, []), last, t3.CLOSED) == "最近上市公司（承銷價）：尚未建立資料表，請執行 python3 -m twstock setup-db"
            and f(([], []), last, t3.CLOSED) == "最近上市公司（承銷價）：尚無資料" and f((_rows(), TW[:2]), last, t3.CLOSED) == base
            and f((_rows(), TW), last, t3.CLOSED) == base + "；⚠️ 沒有對到：6467、7710"
            and f((_rows("2026-12-10"), []), last, t3.CLOSED) == base.replace("12/17）", "12/10）") + "；⚠️ 已 5 個交易日沒有更新"
            and f((_rows("2026-12-11"), []), last, t3.CLOSED) == base.replace("12/17）", "12/11）"))


def check_report(src=HEA):
    ns = dict(vars(health))
    for n in ("newlisting_line", "check_report"):
        exec(_grab_py(src, n), ns)
    now = t3.T(12, 17, 23)
    days = health.due_days(now, 10, t3.CLOSED)
    rep = lambda st: ns["check_report"](days, t3._full_snapshot(days), now, st, t3.CLOSED, profile=(True, [("TWSE", days[-1], 5)]))
    (a, ra), (b, rb) = rep({"last_run": None}), rep({"last_run": None, "newlisting": (None, [])})
    al, bl = a.splitlines(), b.splitlines()
    i = next(k for k, l in enumerate(bl) if l.startswith("公司基本資料："))
    return ra == rb == 0 and bl[i + 1] == "最近上市公司（承銷價）：尚未建立資料表，請執行 python3 -m twstock setup-db" and bl[:i + 1] + bl[i + 2:] == al


def check_load(src=HEA):
    run = _grab_py(src, "run_check")
    return ('        state["newlisting"] = newlisting_state(cur, days[-1] - timedelta(days=366))     # 第 91 輪 F87-7\n' in run
            and "OBJECT_ID('new_listing')" in _grab_py(src, "newlisting_rows") and "p.market = 'TWSE' AND p.listed >= ?" in _grab_py(src, "newlisting_state"))


def test_check():
    assert check_line() and check_report() and check_load()


# ─── 網站（驗收 26～32）──────────────────────────────────────────────
CO = {"n": "甲", "l": "2026-03-26", "d": "2026-12-17", "c": 100000000}
IPS = [("TWSE", {"p": 140, "d": "2026-12-17", "c": 79.8}), ("TWSE", {"p": 140, "d": "2026-12-17", "c": 79.8, "x": 1}), ("TPEx", {"p": 47.2, "d": "2026-12-17", "c": 44.8}),
       ("TPEx", {"p": 50.5, "d": "2026-12-17", "c": 41.25, "x": 1}), ("TWSE", {"p": 168, "d": "2026-12-17", "c": 200}), ("TWSE", {"p": 168}),
       ("TPEx", {"p": 2250, "d": "2026-12-17", "c": 1490})]
WANT = ["140.00 元（12/17 收盤 79.80，相對承銷價 -43.00%）", "140.00 元（12/17 收盤 79.80，相對承銷價 -43.00%；期間有除權息或減資，收盤未調整）",
        "47.20 元（12/17 收盤 44.80，相對首日參考價 -5.08%）", "50.50 元（12/17 收盤 41.25，相對首日參考價 -18.32%；期間有除權息或減資，收盤未調整）",
        "168.00 元（12/17 收盤 200.00，相對承銷價 +19.05%）", "168.00 元", "2,250.00 元（12/17 收盤 1,490.00，相對首日參考價 -33.78%）"]
NOTE = {"TWSE": "承銷價依證交所「最近上市公司」開放資料，上市未滿 1 年才顯示。",
        "TPEx": "首日參考價 = 上櫃第一個交易日的收盤 − 漲跌（櫃買中心計算首日漲跌的基準）。櫃買中心沒有承銷價的開放資料；有公開承銷的初次上櫃，首日參考價通常就是承銷價，"
                "分割新設、轉換為控股公司則不是。上櫃未滿 1 年才顯示。"}


def _web(stk):
    js = "\n".join(_grab(APP, n) for n in ("fmt", "sgn", "esc", "md")) + "\n" + "\n".join(_grab(stk, n) for n in ("coLink", "coYears", "IP_NOTE", "coHTML")) + \
        "\nconst App = { latest: { date: '2026-12-17' } };\nconsole.log(JSON.stringify([" + \
        ", ".join(f"coHTML({json.dumps({**CO, 'ip': ip})}, '{m}')" for m, ip in IPS) + f", coHTML({json.dumps(CO)}, 'TWSE'), coHTML({json.dumps(CO)}, 'TPEx')]));"
    return _node(js)


def check_card(stk=STK):
    o = _web(stk)
    if o is None:
        return True
    if o == "ERR":
        return False
    row = lambda k, v: f'<div class="al-near al-l"><span class="muted" style="flex:none;min-width:7.5em">{k}</span><span>{v}</span></div>'
    ok = all(row("承銷價" if m == "TWSE" else "首日參考價", w) in h and h.endswith(NOTE[m] + "</div></section>") for (m, _), w, h in zip(IPS, WANT, o))
    for h, m in zip(o[:7], (x[0] for x in IPS)):
        i, j, k = h.index("上市日期" if m == "TWSE" else "上櫃日期"), h.index("承銷價" if m == "TWSE" else "首日參考價"), h.index("實收資本額")
        ok = ok and i < j < k and h.count("al-near") == 8
    plain, otc = o[7], o[8]
    return (ok and "承銷價" not in plain and "首日參考價" not in otc and plain.endswith("職稱照官方原文。</div></section>") and plain.count("al-near") == 7
            and otc.endswith("職稱照官方原文。</div></section>"))


def check_files(html=HTML, stk=STK):
    v = re.search(r'stock\.js\?v=(\w+)"', html).group(1)
    return v == SHA(stk) != OLD_STK and "app.js?v=493ee7af" in html and "help.js?v=4083c8e4" in html


def check_docs(readme=README, main=MAIN):
    rl = readme.splitlines()
    t = [k for k, l in enumerate(rl) if l.startswith("python3 tests/test_iter90.py ")]
    r = [l for l in rl if l.startswith("- 第 91 輪新上市承銷價：")]
    return (len(t) == 1 and rl[t[0] + 1] == README_T and len(r) == 1 and all(s in r[0] for s in ("`new_listing`", "`co`", "`ip`", "不含「轉」", "必須就是官方上櫃日", "不算異常"))
            and "python -m twstock newlisting" in readme and "python -m twstock newlisting" in main and 'sub.add_parser("newlisting"' in main)


def check_words(txt=None):
    new = [_grab(STK, "IP_NOTE"), _grab(STK, "coHTML"), NLS, _grab_py(HEA, "newlisting_line"), _grab_py(EXP, "ipo_note"), SRC("tests/test_iter91.py")] + \
        [ln for ln in README.splitlines() if "第 91 輪" in ln or "newlisting" in ln]
    d = ROOT / "docs" / "iterations" / "91" / "03-design.md"
    s = txt or "\n".join(new + ([d.read_text(encoding="utf-8")] if d.exists() else []))
    return sorted(w for w in WORDS if w in s.replace("借券賣出", ""))


def test_page_files_docs_words():
    assert check_card() and check_files() and check_docs()
    assert check_words() == [], check_words()


def test_contrast():
    rows = [
        ("上櫃也叫承銷價", check_card, STK, "ipn = mkt === 'TWSE' ? '承銷價' : '首日參考價'", "ipn = '承銷價'"),
        ("新列放錯位置", check_card, STK, "    I && [ipn,", "    false && [ipn,"), ("沒有 ip 也加說明", check_card, STK, "${I ? IP_NOTE[mkt] : ''}", "${IP_NOTE[mkt]}"),
        ("備註排除拿掉", check_ipo, EXP, 'if p is None or "轉" in (note or ""):', "if p is None:"),
        ("1 年改 2 年", check_ipo, EXP, "(listed.month, listed.day)) >= 1:", "(listed.month, listed.day)) >= 2:"),
        ("上櫃首日條件拿掉", check_ipo, EXP, "if d_[0] < listed or trading_days(listed, d_[0] - timedelta(days=1), closed) or c[0] is None", "if c[0] is None"),
        ("x 看全部事件", check_ipo, EXP, "if any(listed < e <= d_[j] for e in ev_dates):", "if ev_dates:"),
        ("p 用首日收盤", check_ipo, EXP, "        p = c[0] - chg[0]\n", "        p = c[0]\n"),
        ("上市日不比對", check_ipo, EXP, "p, note = nl.get(listed, (None, None))", "p, note = next(iter(nl.values()), (None, None))"),
        ("失敗列入 undated_errors", check_wire, CAT, '("alerts", "events", "revenue", "financials", "industry", "chains")', '("alerts", "events", "revenue", "financials", "industry", "chains", "newlisting")'),
        ("放在產業別之前", check_wire, CAT, '        _guard("industry", errors, update_industry)\n', '        _guard("newlisting", errors, collect_newlisting)\n        _guard("industry", errors, update_industry)\n'),
        ("表不存在也請求", check_collect, NLS, "            print(NO_TABLE)\n            return None\n", "            print(NO_TABLE)\n"),
        ("資料庫錯誤往外丟", check_collect, NLS, "    except pyodbc.Error as e:", "    except KeyError as e:"),
        ("內容沒變也更新時間", check_merge, NLS, "THEN t.updated_at ELSE GETDATE() END", "THEN GETDATE() ELSE GETDATE() END"),
        ("不看上市日", check_merge, NLS, "ON t.stock_id = s.stock_id AND t.listed = s.listed", "ON t.stock_id = s.stock_id"),
        ("鍵用 ListingDate", check_parse, NLS, '"listed": "ApprovedListingDate"', '"listed": "ListingDate"'),
        ("0 元照收", check_parse, NLS, '"price": price if price and price > 0 else None', '"price": price'),
        ("小數 3 位照收", check_parse, NLS, "if price is not None and price.as_tuple().exponent < -2:", "if False:"),
        ("重複不略過", check_parse, NLS, "or (code, listed) in seen:", ":"),
        ("列數下限拿掉", check_parse, NLS, "if len(raw) < MIN_RAW or len(rows) < MIN_DATED:", "if False:"),
        ("check 沒有對到不列", check_line, HEA, "if miss else", "if False else"), ("check 5 日改 3 日", check_line, HEA, "if lag >= 5 else", "if lag >= 3 else"),
        ("check 行不在公司資料之後", check_report, HEA, "    if state.get(\"newlisting\") is not None:\n        out.append(newlisting_line(state[\"newlisting\"], days[-1], closed))",
         "    if state.get(\"newlisting\") is not None:\n        out.insert(2, newlisting_line(state[\"newlisting\"], days[-1], closed))"),
        ("ip 進 sj 頂層", check_export_wire, EXP, 'co_all[code]["ip"] = ip', 'pass'),
        ("stock.js 版本沒更新", check_files, HTML, SHA(STK), OLD_STK),
        ("DDL 少 UNIQUE", check_ddl, DDL, "        CONSTRAINT UQ_new_listing UNIQUE (stock_id, listed)\n", ""),
        ("dblayout 少外鍵樹", lambda d: check_ddl(DDL, d), DBL, "\n  └─ new_listing\n", "\n"),
        ("README 少測試行", check_docs, README, README_T, ""),
    ]
    miss = []
    for name, f, src, a, b in rows:
        try:
            bad = not f(_mut(src, a, b))
        except (ArithmeticError, AttributeError, IndexError, KeyError, NameError, SyntaxError, TypeError, UnboundLocalError, ValueError, StopIteration, SchemaError):
            bad = True
        if not bad:
            miss.append(name)
    assert not miss, miss
    assert all(check_words(w) for w in WORDS)
    print(f"  反證 {len(rows)} 項都被擋下")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("OK", name)
    print("全部通過")
