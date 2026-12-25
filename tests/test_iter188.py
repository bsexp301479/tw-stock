"""第 188 輪：備份暫名、資料庫錯誤分辨、上櫃停資停券、ETF 受益人數、當沖價差合計（R1109～R1113）。不連外、不連資料庫。"""
import json, subprocess, sys, tempfile
from datetime import date as D, datetime
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter06 as T06
from test_iter48 import _grab
from twstock import backup, db, export
from twstock.collectors import catchup

EXP, STK, APP = ((ROOT / p).read_text(encoding="utf-8") for p in ("twstock/export.py", "site/stock.js", "site/app.js"))


def test_backup():
    """cp 寫到一半失敗：不留正式檔名，也不留 .part。"""
    class Half(T06._Docker):
        def __call__(self, cmd, **k):
            if cmd[1] == "cp":
                Path(cmd[3]).write_bytes(b"x")
                raise subprocess.CalledProcessError(1, cmd, "", "no space left on device")
            return super().__call__(cmd, **k)
    con = mock.MagicMock()
    con.cursor.return_value.nextset.return_value = False
    with tempfile.TemporaryDirectory() as t, mock.patch.object(db, "connect", lambda *a, **k: con):
        with mock.patch.object(backup.subprocess, "run", Half()):
            try:
                backup.backup(Path(t), now=datetime(2026, 12, 26)); assert False
            except subprocess.CalledProcessError:
                pass
        assert list(Path(t).iterdir()) == []
        with mock.patch.object(backup.subprocess, "run", T06._Docker()):
            f = backup.backup(Path(t), now=datetime(2026, 12, 26))
        assert [x.name for x in Path(t).iterdir()] == [f.name] and f.name.endswith(".bak")


def test_why():
    E = db.pyodbc.Error
    assert "openssl" in db.why(E("01000", "Can't open lib '/x.dylib' : file not found")) and ".env" in db.why(E("28000", "Login failed for user 'sa'."))
    assert "磁碟" in db.why(E("42000", "Could not allocate space for object")) and db.why(E("HYT00", "Login timeout expired")) is None
    n = []
    for msg, tries in (("Can't open lib 'x'", 1), ("Login timeout expired", 2)):
        def con(*a, **k):
            n.append(1); raise E("x", msg)
        n.clear()
        with mock.patch.object(db, "connect", con), mock.patch.object(catchup.time, "sleep", lambda s: None):
            try:
                catchup._connect_or_fail(True)
            except E:
                pass
        assert len(n) == tries, msg


def test_net():
    r = [(D(2026, 12, d), m, 1000 * 10**8, 1002 * 10**8) for d in range(1, 25) for m in ("TWSE", "TPEx")]
    assert export.dt_net(r) == {"d": "2026-12-24", "m": 20, "n": [4.0, 80.0], "p": [.2, .2]}
    assert export.dt_net(r + [(D(2026, 12, 25), "TWSE", 1, 9)])["d"] == "2026-12-24" and export.dt_net([]) is None and export.dt_net([(D(2026, 12, 25), m, 0, 0) for m in ("TWSE", "TPEx")]) is None
    o = subprocess.run(["node", "-"], input="\n".join(_grab(APP, n) for n in ("fmt", "sgn", "md", "dtNet")) + "\nconsole.log(dtNet({ dtn: { d: '2026-12-24', m: 20, n: [9.3, -4], p: [.24, -.01] }, dt: { TWSE: { fin: 0 } } }))", capture_output=True, text=True).stdout
    assert "12/24 +9.3 億（買方金額的 +0.24%）（參考值）、近 20 日 -4.0 億（買方金額的 -0.01%），還沒扣證交稅" in o, o


def test_otc_note():
    assert "data.market === 'TWSE' ? MG.nt : MG.nt.replace(/[^OX]/g, '')" in STK and "註記 O、X）" in APP


def test_etf():
    assert "['hn', '受益人數', -1], ['hn4+', '人數增加', -1], ['hn4-', '人數減少', 1]" in APP and "keyCol({ sz: 14, hn: 15, hn4: 15 }[f]);" in APP
    p = ROOT / "site/data/latest.json"
    if p.exists():
        E = json.loads(p.read_text(encoding="utf-8"))["etfs"]
        assert E["sd4"] < E["sd"] and E["rows"]["0050"]["hn"] > 10**6 and all("hn" in r for r in E["rows"].values() if "hn4" in r)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("OK", k)
    print("全部通過")
