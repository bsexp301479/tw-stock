"""第 289 輪測試：泡泡內的文字避開象限字、搜尋的括號寫法與新說法、手機選股「加條件」。不連網、不連資料庫。執行：python3 tests/test_iter289.py"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_iter122 as T122  # noqa: E402

APP, CMP, CSS, STK = ((ROOT / "site" / p).read_text(encoding="utf-8") for p in ("app.js", "compare.js", "app.css", "stock.js"))
WS = r"input.value.replace(/[()（）]/g, ' ').replace(/\d{4,}([A-Z](?![A-Z\d]))?/i, ' $& ').trim().split(/\s+/)"


def check_bubble(app=APP):
    """R1430：大泡泡的圓心剛好在象限字上 → 名稱照寫、在泡泡裡，但不和象限字相疊。"""
    src = app[app.index("function bubbleLabels("):app.index("const groupMeta =")]
    js = src + """
const q = [480, 290, 530, 310], c = { n: '半導體', amt: '+720億', x: 505, y: 300, r: 90 }, [l] = bubbleLabels([c], [0, 0, 1000, 600], [q], s => [...s].length, {});
const hit = (a, b) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
console.log(JSON.stringify([l.t.join(''), !l.s, hit(l.b, q)]));"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    return r.returncode == 0 and json.loads(r.stdout) == ["半導體+720億", True, False]


WANT = {"台積電(2330)": ["2330"], "台積電（2330）": ["2330"], "台積電2330": ["2330"], "2330台積電": ["2330"], "台積電": ["2330"], "主動統一(00981A)": ["00981A"], "(2330)": ["2330"], "（台積電）": ["2330"], "台積電(": ["2330"], "2330abc": None, "00981A主動": ["00981A"], "()": None, "台積電(1101)": None,
        "大盤": "#/today/ov", "加權指數": "#/today/ov", "櫃買指數": "#/today/ov", "MA20": "#/help/bias", "漲最多": "#/rank/p+", "跌最多": "#/rank/p-", "月配ETF": "#/etf"}


def check_search(app=APP):
    """R1427～R1429：新聞的括號寫法、沒有空格都找得到；代號和名稱對不上時不硬湊。"""
    for q, w in WANT.items():
        o = T122.run(f"const A = tab(); return A.type({json.dumps(q, ensure_ascii=False)});", app=app)
        if not (w in (o or []) if isinstance(w, str) else not o if w is None else o == w):
            return False
    return True


def check_rest(app=APP, cmp=CMP, css=CSS):
    return ("hovermode: 'x unified', hoverdistance: 1," in STK and app.count(WS) == 1 and cmp.count(WS) == 1 and '<span class="scr-o">　加條件 ▾</span>' in app
            and ".scr-o{color:var(--blue);font-weight:400}.scr-panel[open] .scr-o{display:none}" in css)


if __name__ == "__main__":
    import shutil
    if shutil.which("node"):
        assert check_bubble() and check_search()
        assert not check_bubble(APP.replace("!out(b) && !keep.some(k => hit(k, b)) && ", "!out(b) && "))
        assert not check_search(APP.replace(".replace(/[()（）]/g, ' ')", "")) and not check_search(APP.replace("'漲最多'", "''"))
    assert check_rest() and not check_rest(css="")
    print("test_iter289 OK")
