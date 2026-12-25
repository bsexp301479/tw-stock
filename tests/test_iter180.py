"""第 180 輪：斷網時不逐一重試、主動 ETF 持股門檻、手動指令失敗不印 Traceback。不連網、不連資料庫。"""
import contextlib
import io
import re
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import requests

from twstock import __main__ as M
from twstock import export, fetch, health
from twstock.fetch import FetchError

H = [f"https://h{i}.test/x" for i in range(4)]


class Net:
    """依主機給結果：例外就丟出，數字當 HTTP 狀態碼。"""

    def __init__(self, plan):
        self.plan, self.calls, self.slept = plan, [], 0

    def http(self, method, url, **k):
        self.calls.append(url)
        r = self.plan[url]
        r = r.pop(0) if isinstance(r, list) else r
        if isinstance(r, Exception):
            raise r
        resp = requests.Response()
        resp.status_code, resp._content = r, b"{}"
        return resp

    def sleep(self, s):
        self.slept += s

    def run(self, urls, **k):
        fetch._dead_hosts.clear()
        fetch._offline = 0
        out = []
        with mock.patch.object(fetch._SESSION, "request", self.http), mock.patch.object(fetch, "DEFAULT_INTERVAL", 0), \
                mock.patch.object(fetch.time, "sleep", self.sleep), contextlib.redirect_stdout(io.StringIO()):
            for u in urls:
                try:
                    fetch.request("GET", u, **k)
                    out.append("ok")
                except FetchError as e:
                    out.append(str(e))
        fetch._dead_hosts.clear()
        fetch._offline = 0
        return out


DOWN = requests.ConnectionError("Failed to resolve")


def test_offline():
    n = Net({u: DOWN for u in H})
    out = n.run(H)
    assert len(n.calls) == 4 + 2 + 2 and n.slept == 240, (len(n.calls), n.slept)
    assert "可能已被封鎖" not in "".join(out) and "請確認網路後再跑" in out[0]
    assert all("連不上網路" in x and "請確認網路後再跑" in x for x in out[1:]), out


def test_not_offline():
    # 被封鎖（HTTP 403）、SSL 失敗：下一個主機連不上仍照常重試
    for first in (403, requests.exceptions.SSLError("handshake")):
        n = Net({H[0]: first, H[1]: DOWN})
        out = n.run(H[:2])
        assert len(n.calls) == 8 and "可能已被封鎖" in out[0] and "連不上網路" not in out[1], out
    # 只有一個主機停機：中間有別的主機回應過，就不算斷網
    n = Net({H[0]: DOWN, H[1]: 200, H[2]: [DOWN, 200]})
    assert n.run(H[:3])[1:] == ["ok", "ok"] and len(n.calls) == 4 + 1 + 2
    # QA180-1：一個主機停機、下一個只閃斷一次，重試後照常收到，也不停用
    n = Net({H[0]: DOWN, H[1]: [DOWN, 200, 200]})
    assert n.run([H[0], H[1], H[1]])[1:] == ["ok", "ok"] and len(n.calls) == 4 + 3 and n.slept == 240
    # 附屬查詢失敗不代表斷網
    n = Net({H[0]: DOWN, H[1]: DOWN})
    out = n.run(H[:2], isolated=True)
    assert len(n.calls) == 2 and all("附屬查詢失敗" in x for x in out)


def test_hold_ratio():
    spec = next(s for s in health.SPECS if s.key == "holdings.00988A")
    assert health.assess(spec, health.Row(38), 50) is None and health.assess(spec, health.Row(30), 50) is None
    assert health.assess(spec, health.Row(29), 50)[0] == "count" and health.assess(spec, health.Row(0), 50)[0] == "none"
    other = next(s for s in health.SPECS if not s.key.startswith("holdings.") and not s.fills)
    big = other.min_rows * 10
    assert health.assess(other, health.Row(int(big * .79)), big)[0] == "count" and health.assess(other, health.Row(int(big * .8)), big) is None


def test_cli():
    for exc, rc, words in ((FetchError("www.taifex.com.tw 連續失敗"), 1, "❌ www.taifex.com.tw 連續失敗"),
                           (OSError(28, "No space left on device"), 1, "No space left on device"), (KeyboardInterrupt(), 130, "已中斷")):
        buf = io.StringIO()
        with mock.patch.object(export, "export_all", side_effect=exc), contextlib.redirect_stdout(buf):
            assert M.main(["export"]) == rc
        t = buf.getvalue()
        assert words in t and "請先重跑 export，再部署網站" in t and "Traceback" not in t and len(t.strip().splitlines()) <= 2, t
        assert ("（OSError，__main__.py:" in t) == (type(exc) is OSError), t
    buf = io.StringIO()
    with mock.patch.object(M, "cmd_chains", side_effect=FetchError("x")), contextlib.redirect_stdout(buf):
        assert M.main(["chains"]) == 1
    assert "export" not in buf.getvalue()


def test_site():
    app = (ROOT / "site/app.js").read_text(encoding="utf-8")
    pat = re.search(r"const cd = location\.hash\.match\(/(.+?)/i\);", app).group(1).replace("\\/", "/")

    def fix(h):         # 和 route() 的兩行相同：網頁上另由瀏覽器驗過
        m = re.match(pat, h, re.I)
        return f"#/{m[1]}/{m[2].upper()}{m[4]}" if m and (m[3] or m[2] != m[2].upper()) else h
    for a, b in (("#/stock/00981a", "#/stock/00981A"), ("#/stock/2330%EF%BC%8C", "#/stock/2330"), ("#/stock/2330?x=1", "#/stock/2330"), ("#/etf/00981a/2330", "#/etf/00981A/2330"),
                 ("#/etf/active", "#/etf/active"), ("#/stock/2330/chip", "#/stock/2330/chip"), ("#/etf", "#/etf"), ("#/tools/dt?c=2330", "#/tools/dt?c=2330")):
        assert fix(a) == b, (a, fix(a))
    top = re.search(r"\.top\{[^}]*\}", (ROOT / "site/app.css").read_text(encoding="utf-8")).group(0)
    assert "background:var(--bg)" in top and "color-mix" not in top
    assert not re.search(r'<script src="https:', (ROOT / "site/index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
