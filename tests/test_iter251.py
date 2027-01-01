"""第 251 輪測試：圖表庫核對內容（SRI）、收集時不收 http。不連網、不連資料庫。執行：python3 tests/test_iter251.py"""
import contextlib
import io
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT)]
from twstock import fetch as F  # noqa: E402


def check_fetch():
    """R1349：回應的網址是 http 就不收；https 照常。"""
    ok = lambda url, *via: SimpleNamespace(url=url, history=[SimpleNamespace(url=u) for u in via], status_code=200, raise_for_status=lambda: None, json=lambda: {"a": 1})
    with mock.patch.object(F, "_last_request", {}), mock.patch.object(F, "_dead_hosts", set()), mock.patch.object(F.time, "sleep", lambda s: None), contextlib.redirect_stdout(io.StringIO()):
        for url, want in ((("https://x.test/a",), True), (("https://x.test/b", "https://x.test/a"), True), (("http://x.test/a",), False), (("https://x.test/b", "https://x.test/a", "http://x.test/b"), False)):
            with mock.patch.object(F._SESSION, "request", lambda *a, **k: ok(*url)):
                try:
                    got = F.request("GET", "https://x.test/a", isolated=True) == {"a": 1}
                except F.FetchError as e:
                    got = "http 網址" not in str(e)
            if got is not want:
                return url, got
        with mock.patch.object(F._SESSION, "request", lambda *a, **k: ok("http://x.test/a")):
            try:
                F.request("GET", "https://x.test/a")
            except F.FetchError as e:
                if "封鎖" in str(e) or "沒有加密" not in str(e):
                    return str(e)
    return True


def test_all():
    assert check_fetch() is True, check_fetch()
    html, app = ((ROOT / "site" / f).read_text(encoding="utf-8") for f in ("index.html", "app.js"))
    tags = re.findall(r'<script data-src="https://cdn[^>]*>', html)
    assert len(tags) == 2 and all(re.search(r' integrity="sha384-[\w+/]{64}" crossorigin="anonymous">$', t) for t in tags)
    assert "x.integrity = s.integrity; x.crossOrigin = 'anonymous';" in app
    assert '"127.0.0.1:1433:1433"' in (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert {".env", "1230/", "*.bak"} <= set((ROOT / ".gitignore").read_text(encoding="utf-8").split("\n"))


if __name__ == "__main__":
    test_all()
    print("OK")
