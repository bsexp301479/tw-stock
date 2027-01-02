"""
台股資料收集與網站產生工具（Mac / Windows 通用）

  python -m twstock setup-db                         建立資料庫與資料表
  python -m twstock collect [--date 2026-10-28]      收集單日（全部重抓覆寫：行情、本益比、法人、月營收、指數、台指期、處置／注意股（注意股查最近 30 天）、除權息事件、三大法人金額（上市、上櫃）；季報收集期間另收季報）並匯出網站資料
  python -m twstock collect --catch-up [--days 10]   補齊最近 N 個交易日缺的資料（各資料集獨立判斷，可重複執行；季報收集期間每天收一次季報），有新資料才匯出；排程用這個
  python -m twstock check [--days 20]                檢查各資料集的完整性（唯讀、不連外）：開頭列最後一次收集與排程狀態，有異常時印建議指令並回傳 1
  python -m twstock history --start 2026-01-01       補抓歷史（行情、本益比、法人、ETF、融資融券；只補缺的，可中斷重跑）
  python -m twstock history --start 2025-10-30 --only pe      只補本益比／淨值比／殖利率
  python -m twstock history --start 2026-02-23 --only index   只補加權指數歷史
  python -m twstock history --start 2025-10-30 --only index --force   重抓加權指數並補證交所類股指數、報酬指數（會覆寫既有加權指數；中斷時改用 --start 停下那天接續）
  python -m twstock history --start 2025-10-30 --only tpex_index  只補櫃買指數（一個月一個請求）
  python -m twstock history --start 2026-07-31 --only amount  只補三大法人買賣金額（上市、上櫃；已有的市場自動略過）
  python -m twstock history --start 2025-10-30 --only etf margin  只補 ETF 行情與融資融券（同一天 ETF 先於融資融券）
  python -m twstock history --start 2025-10-30 --only sbl         只補借券賣出（上市、上櫃各 1 個請求／天；晚上 8 點半後才有當天資料）
  python -m twstock history --start 2025-10-30 --only qfii        只補外資及陸資持股（上市、上櫃各 1 個請求／天）
  python -m twstock history --start 2025-10-30 --only dt          只補當沖（上市、上櫃各 1 個請求／天；當天晚上才有當天資料；官方 T+2 日為最終數字）
  python -m twstock history --start 2025-10-30 --only holdings    只補主動型 ETF 持股（統一、群益、復華投信 12 檔；上市日之前自動略過）
  python -m twstock history --start 2024-01-01 --only financials  只補季報（季底日在範圍內的季別，每季上市、上櫃各 1 個請求；已有的季別自動略過）
  python -m twstock history --start 2024-01-01 --only balance     只補資產負債表（季底日在範圍內的季別，每季上市、上櫃各 1 個請求；已有的季別自動略過，--force 重抓）
  python -m twstock history --start 2026-10-28 --end 2026-11-26 --only news   只補重大訊息（依日期查公開資訊觀測站，每天 1 個請求、上市上櫃一起；不查今天；已收過的日子自動略過，--force 重查）
  python -m twstock revenue --year 2026 --month 9    收集指定月份營收
  python -m twstock events --start 2025-10-30        補抓除權息／減資／面額變更事件（還原價格用；第 19 輪起另存減除股利參考價，分辨配股與現金增資；第 24 輪起一併寫入股利金額與 ETF 除息；和收集共用鎖；第 90 輪起歷年股利也用舊年度，2021 起每半年一個指令回補，例如 --start 2021-01-01 --end 2021-07-02）
  python -m twstock export                           從資料庫匯出網站 JSON（site/data：latest.json、screen.json、stocks/、etfs/、etfp/；含季報、期現貨價差與下次結算日、營收與 EPS 基期、ETF 個股頁、處置／注意股清單與接近處置推算）
  python -m twstock serve                            本機預覽網站 http://localhost:8000
  python -m twstock futures --start 2025-01-01       台指期日 K 與期貨三大法人未平倉（官方 OpenAPI 只給最新一天；更早的向原網站問一次，2026/12/30 起多半被拒絕）
  python -m twstock chains                           更新產業鏈族群（櫃買產業價值鏈平台）
  python -m twstock newlisting                       只更新最近上市公司的承銷價（證交所 1 個請求；有寫入日線的收集也會一併更新）
  python -m twstock chanlun 2330                     纏論結構圖（output/chanlun_2330.svg）
  python -m twstock backup [--out 資料夾]            備份資料庫（COPY_ONLY＋RESTORE VERIFYONLY），預設存到專案上一層的 _backups/
"""
import argparse
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

from .config import tw_now


def _utf8_console():
    # Windows 主控台或排程把輸出導向檔案時預設 cp950，印出 emoji 會 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


SITE_HINT = "🌐 網站還沒更新，請執行 python3 -m twstock export"
EXPORT_HINT = "；若停在匯出，請先重跑 export，再部署網站"


def _date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def cmd_setup_db(args):
    from .db import setup_database
    setup_database()


def cmd_collect(args):
    from .collectors.catchup import DEFAULT_DAYS, MAX_DAYS, run
    if args.days is not None and not args.catch_up:
        print("❌ --days 只能和 --catch-up 一起用")
        return 1
    days = DEFAULT_DAYS if args.days is None else args.days
    if not 1 <= days <= MAX_DAYS:
        print(f"❌ --days 上限 {MAX_DAYS}（更早的缺口請用 python3 -m twstock history）")
        return 1
    # 第 203 輪 A203-1（R1184）：未來日期查不到資料，卻會把除權息的進度記到那天，之後每晚都不再收
    if args.date and args.date > tw_now().date():
        print(f"❌ {args.date} 還沒到，請確認 --date 的年份與日期")
        return 1
    # 不帶參數 = 今天（台灣時間）
    date_ = None if args.catch_up else args.date or tw_now().date()
    return run(days=days, date_=date_, no_revenue=args.no_revenue, no_export=args.no_export, notify=args.notify)


def cmd_check(args):
    if args.days < 1:
        print("❌ --days 至少 1")
        return 1
    from .health import run_check
    import pyodbc
    try:
        return run_check(args.days, tw_now())
    except pyodbc.Error as e:
        from .db import why
        print(f"❌ 連不上資料庫或資料表不存在（{why(e) or '請確認 Docker 與容器已啟動，並執行過 setup-db'}）：{str(e).splitlines()[0][:200]}")
        return 2


def cmd_backup(args):
    from .backup import run
    import pyodbc
    try:
        return run(args.out, args.direct)
    except pyodbc.Error as e:
        from .db import why
        print(f"❌ 連不上資料庫或備份失敗（{why(e) or '請確認 Docker 與容器已啟動'}）：{str(e).splitlines()[0][:200]}")
        return 2


def cmd_history(args):
    from .collectors.daily import ALL_DATASETS
    from .collectors.history import run_history
    from .db import acquire_lock, release_lock
    datasets = tuple(args.only) if args.only else ALL_DATASETS
    end = args.end or tw_now().date()
    if args.start > end:                    # 第 203 輪 A203-1（R1184）：0 個請求也會寫「補抓完成」
        print(f"❌ --start {args.start} 晚於 --end {end}，沒有日期可以補，請確認年份與日期")
        return 1
    lock = acquire_lock()
    if lock is None:
        print("⏭️  另一個收集程序正在執行，請稍後再跑（同時跑會超過網站節流）")
        return 1
    try:
        ok = run_history(args.start, end, datasets=datasets,
                         force=args.force, revenue=not args.no_revenue, delay=args.delay)
    finally:
        release_lock(lock)
    if ok and args.only != ["news"]:        # 重大訊息那一行已經寫了
        print(SITE_HINT)
    return 0 if ok else 1


def cmd_revenue(args):
    from .collectors.revenue import collect_monthly_revenue
    t = tw_now().date()                     # 第 286 輪 A286-3（R1424）：打錯年月時不發請求，也不寫成「0 家」
    if not 1 <= args.month <= 12 or not 1912 <= args.year or (args.year, args.month) >= (t.year, t.month):
        print(f"❌ {args.year} 年 {args.month} 月不能收集：請用西元年與 1～12 月，而且要是上個月以前")
        return 1
    collect_monthly_revenue(args.year, args.month, force=args.force)
    print(SITE_HINT)


def cmd_events(args):
    from .collectors.events import collect_events
    from .db import acquire_lock, release_lock
    from .fetch import FetchError, SchemaError
    end = args.end or date.today()
    if args.start > min(end, date.today()):                    # 第 286 輪 A286-3（R1424）
        print(f"❌ --start {args.start} 還沒到，或晚於 --end {end}，沒有日期可以補，請確認年份與日期")
        return 1
    lock = acquire_lock()           # 第 24 輪 F24-7f：和每晚收集、history 用同一把鎖
    if lock is None:
        print("⏭️  另一個收集程序正在執行，請稍後再跑（同時跑會超過網站節流）")
        return 1
    try:
        collect_events(args.start, end)
    except FetchError as e:
        print(f"\n❌ {e}\n   稍後用同樣的指令重跑即可（MERGE 覆寫，不會重複）")
        return 1
    except SchemaError as e:         # QA209-1：重跑不會好，不寫「重跑即可」
        print(f"\n❌ {e}")
        return 1
    finally:
        release_lock(lock)
    print(SITE_HINT)
    return 0


def cmd_export(args):
    from .export import export_all
    export_all()


def cmd_serve(args):
    import errno
    import functools
    import http.server
    import webbrowser
    from .config import SITE_DIR
    class Server(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address):
            # 瀏覽器預先開的連線沒用到就關閉，屬正常情況，不印 Traceback
            if isinstance(sys.exc_info()[1], (ConnectionResetError, BrokenPipeError)):
                return
            super().handle_error(request, client_address)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            # 第 23 輪 F23-3：瀏覽器每次都向伺服器確認（沒改的檔回 304），更新程式後一般重新整理就生效
            self.send_header("Cache-Control", "no-cache")
            super().end_headers()

    handler = functools.partial(Handler, directory=str(SITE_DIR))
    url = f"http://localhost:{args.port}/"
    try:
        httpd = Server(("127.0.0.1", args.port), handler)
    except OSError as e:
        if e.errno not in (errno.EADDRINUSE, 10048):  # 10048：Windows 的 WSAEADDRINUSE
            raise
        print(f"⚠️  埠 {args.port} 已被使用，可能網站已經在執行：{url}")
        print(f"   要另開一個請指定其他埠，例如：python3 -m twstock serve --port {args.port + 1}")
        return 1
    with httpd:
        print(f"🌐 本機預覽：{url}（Ctrl+C 停止）")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def cmd_futures(args):
    from .collectors.futures import collect_futures, collect_futures_institutional
    from .fetch import FetchError
    start = args.date or args.start or date.today()
    end = (args.end or date.today()) if args.start and not args.date else start
    if args.end and not args.start:
        print("❌ --end 要和 --start 一起用；只抓一天請用 --date")
        return 1
    if start > end or start > date.today():
        print(f"❌ {start} 還沒到，或晚於 --end {end}，請確認年份與日期")
        return 1
    err = None
    for fn, a in ((collect_futures, (start, end, args.commodity)), (collect_futures_institutional, (start, end))):
        try:
            fn(*a, older=True)
        except FetchError as e:         # 第 238 輪 QA238-2：一種失敗，另一種照樣抓
            err = err or FetchError(f"{e}。官方 OpenAPI 只給最新一天，更早的要向原網站下載；原網站可能不讓程式存取，重跑不一定有用")
    if err:
        raise err
    print(SITE_HINT)


def cmd_chains(args):
    from .collectors.chains import update_chains
    update_chains()


def cmd_newlisting(args):
    from .collectors.daily import PARSE_ERRORS
    from .collectors.newlisting import collect_newlisting
    from .fetch import FetchError
    try:
        collect_newlisting()
    except (FetchError, RuntimeError, *PARSE_ERRORS) as e:     # 同收集的 _guard：只印 ⚠️
        print(f"  ⚠️  newlisting 失敗：{e}")
        return 1


def cmd_chanlun(args):
    from .analysis.chanlun import draw
    draw(args.code, args.days)


def main(argv=None):
    _utf8_console()
    p = argparse.ArgumentParser(prog="python3 -m twstock", description="台股資料收集與網站產生工具",
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True, metavar="指令")

    sub.add_parser("setup-db", help="建立資料庫與資料表").set_defaults(fn=cmd_setup_db)

    s = sub.add_parser("collect", help="收集資料並匯出網站 JSON（單日，或 --catch-up 補齊最近的缺口）")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--date", type=_date, help="YYYY-MM-DD，預設今天；該日全部重抓覆寫")
    g.add_argument("--catch-up", action="store_true", help="找出最近 N 個交易日各資料集的缺口，只補缺的；有新資料才匯出")
    s.add_argument("--days", type=int, help="--catch-up 回溯的交易日數，預設 10，上限 30")
    s.add_argument("--notify", action="store_true", help="有異常時發 Mac 本機通知（排程用；同一天同一問題只通知一次）")
    s.add_argument("--no-revenue", action="store_true", help="略過月營收")
    s.add_argument("--no-export", action="store_true", help="收集後不匯出網站資料")
    s.set_defaults(fn=cmd_collect)

    s = sub.add_parser("history", help="補抓歷史資料")
    s.add_argument("--start", type=_date, required=True)
    s.add_argument("--end", type=_date, help="預設今天")
    s.add_argument("--only", nargs="+", choices=["prices", "pe", "insti", "dt", "index", "amount", "news", "tpex_index", "financials", "balance", "etf", "qfii", "margin", "holdings", "sbl"],
                   help="只抓指定資料集（pe = 本益比／淨值比／殖利率，index = 加權指數，tpex_index = 櫃買指數，"
                        "amount = 上市、上櫃三大法人買賣金額，etf = ETF 行情，margin = 融資融券，sbl = 借券賣出，qfii = 外資及陸資持股，dt = 當沖（上市、上櫃各 1 個請求／天），holdings = 主動型 ETF 持股，"
                        "financials = 季報（季底日在 --start～--end 的季別），balance = 資產負債表，news = 重大訊息（依日期查公開資訊觀測站））；"
                        "預設 prices pe insti etf margin")
    s.add_argument("--force", action="store_true", help="已存在的日期也重抓覆寫")
    s.add_argument("--no-revenue", action="store_true")
    s.add_argument("--delay", type=float, default=0.0, help="每日之間額外暫停秒數")
    s.set_defaults(fn=cmd_history)

    s = sub.add_parser("revenue", help="收集指定月份營收")
    s.add_argument("--year", type=int, required=True)
    s.add_argument("--month", type=int, required=True)
    s.add_argument("--force", action="store_true", help="已有的資料也覆寫")
    s.set_defaults(fn=cmd_revenue)

    s = sub.add_parser("events", help="補抓除權息／減資／面額變更事件（還原價格用）")
    s.add_argument("--start", type=_date, required=True)
    s.add_argument("--end", type=_date, help="預設今天")
    s.set_defaults(fn=cmd_events)

    s = sub.add_parser("check", help="檢查近 N 個交易日各資料集的完整性（唯讀、不連外）；有異常回傳 1")
    s.add_argument("--days", type=int, default=20, help="預設 20，至少 1")
    s.set_defaults(fn=cmd_check)

    sub.add_parser("export", help="匯出網站 JSON 到 site/data（含條件選股用的 screen.json）").set_defaults(fn=cmd_export)

    s = sub.add_parser("serve", help="本機預覽網站")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--no-browser", action="store_true", help="不自動開瀏覽器")
    s.set_defaults(fn=cmd_serve)

    s = sub.add_parser("futures", help="期貨日 K（預設台指期 TX）與三大法人未平倉")
    s.add_argument("--date", type=_date, help="單日，預設今天")
    s.add_argument("--start", type=_date, help="補抓起日")
    s.add_argument("--end", type=_date, help="補抓迄日，預設今天")
    s.add_argument("--commodity", default="TX", help="契約代號，如 TX、MTX、TMF")
    s.set_defaults(fn=cmd_futures)

    sub.add_parser("chains", help="更新產業鏈族群").set_defaults(fn=cmd_chains)
    sub.add_parser("newlisting", help="只更新最近上市公司的承銷價（1 個請求）").set_defaults(fn=cmd_newlisting)

    s = sub.add_parser("chanlun", help="纏論結構圖 SVG")
    s.add_argument("code")
    s.add_argument("--days", type=int, default=130)
    s.set_defaults(fn=cmd_chanlun)

    s = sub.add_parser("backup", help="備份資料庫（COPY_ONLY，備份後 RESTORE VERIFYONLY 驗證；只新增不覆寫）")
    s.add_argument("--out", help="輸出資料夾，預設專案上一層的 _backups/")
    s.add_argument("--direct", action="store_true", help="SQL Server 不在 Docker 裡時：由 SQL Server 直接寫到 --out")
    s.set_defaults(fn=cmd_backup)

    args = p.parse_args(argv)
    import pyodbc
    from .fetch import FetchError, SchemaError
    hint = EXPORT_HINT if args.cmd in ("collect", "export") else ""
    try:
        return args.fn(args) or 0
    except pyodbc.DataError as e:    # QA209-3：官方的值放不進欄位，不是連不上資料庫
        print(f"\n❌ 收到的資料放不進資料庫欄位（官方的值可能異常，這一批沒有寫入）：{str(e).splitlines()[0][:200]}")
        return 1
    except pyodbc.Error as e:        # QA-05：history、export 等連不上資料庫時不印 Traceback（collect、check、backup 各自已處理）
        from .db import why
        print(f"❌ 連不上資料庫或資料表不存在（{why(e) or '請確認 Docker 與容器已啟動，並執行過 setup-db'}）：{str(e).splitlines()[0][:200]}")
        return 2
    except (FetchError, SchemaError, OSError) as e:      # 第 180 輪：連線失敗、磁碟滿不印 Traceback
        at = [f for f in traceback.extract_tb(e.__traceback__) if "twstock" in f.filename]
        where = "" if isinstance(e, (FetchError, SchemaError)) or not at else f"（{type(e).__name__}，{Path(at[-1].filename).name}:{at[-1].lineno}）"
        print(f"\n❌ {e}{where}\n   排除原因後用同樣的指令重跑即可" + hint)
        return 1
    except KeyboardInterrupt:
        print("\n⏹️  已中斷，可直接重跑" + hint)
        return 130


if __name__ == "__main__":
    sys.exit(main())
