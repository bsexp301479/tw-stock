"""第 160 輪測試（不連網、不連資料庫）：營收三欄的月份標示（R950）、淨值比位置的說明（H160-1）。
最後的 test_contrast 把原始碼改壞（反證）。執行：python3 tests/test_iter160.py"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import test_iter56 as T56  # noqa: E402
import test_iter61 as T61  # noqa: E402

SRC = lambda p: (ROOT / p).read_text(encoding="utf-8")
APP, HTML, README = (SRC(p) for p in ("site/app.js", "site/index.html", "README.md"))
_grab, _node = T56._grab, T56._node


def check_tag(app=APP):
    line = next(x for x in app.splitlines() if x.startswith("  rc: ['累計年增'"))
    o = _node("const revMonth = () => '202612', mon = m => +String(m).slice(4) + ' 月', spct = v => v == null ? '--' : v + '%', int0 = v => v == null ? '--' : String(v);\n" + _grab(app, "revTag") + "\nconst C = {" + line + """ };
console.log(JSON.stringify(['rc', 'rh', 'r3'].map(k => [[1, 202701], [1, 202612], [null, 202701], [1, null]].map(([v, rm]) => C[k][2](v, { rm }).replace(/<[^>]+>/g, '')))));""")
    return o is None or o == [["1%（1月）", "1%", "--", "1%"], ["1（1月）", "1", "--", "1"], ["✓（1月）", "✓", "--", "✓"]]


def check_note(app=APP):
    return "淨值比位置 = 近一年中淨值比小於或等於今天的天數比例" in _grab(app, "watchColTable") and "近一年高低之間的位置" not in app


def check_e4(app=APP):                                                        # 第 161 輪 H161-1：近 4 季 EPS 也標季別
    line = next(x for x in app.splitlines() if x.startswith("  e4: ['近4季EPS'"))
    o = _node("const finQ = () => '202603', fmt = v => v == null ? '--' : v.toFixed(2);\n" + _grab(app, "finTag") + "\nconst C = {" + line + """ };
console.log(JSON.stringify([202604, 202603, null].map(fq => C.e4[2](1.5, { fq }).replace(/<[^>]+>/g, ''))));""")
    return o is None or o == ["1.50（Q4）", "1.50", "1.50"]


def check_files(html=HTML, readme=README):
    new = "\n".join(x for x in (APP + readme).splitlines() if "第 160 輪" in x)
    return (f"app.js?v={hashlib.sha1((ROOT / 'site/app.js').read_bytes()).hexdigest()[:8]}\"" in html and "- 第 160 輪" in readme and "python3 tests/test_iter160.py" in readme
            and not [w for w in T61.WORDS if w in new])


def test_all():
    for f in (check_tag, check_note, check_e4, check_files):
        assert f(), f.__name__


def test_contrast():
    assert not check_files(readme="") and not check_files(HTML.replace("app.js?v=", "app.js?v=0"))
    L = [("說明寫回舊的", check_note, "近一年中淨值比小於或等於今天的天數比例", "目前淨值比在近一年高低之間的位置")]
    if _node("console.log(1)") is not None:
        L += [("近 4 季沒有標季別", check_e4, "x => x.e4, (v, x) => fmt(v, 2) + finTag(x)", "x => x.e4, v => fmt(v, 2)"), ("沒有標月份", check_tag, "spct(v) + revTag(v, x)", "spct(v)"), ("相同月份也標", check_tag, "v != null && x.rm && String(x.rm) !== revMonth()", "v != null && x.rm"), ("沒有值也標", check_tag, "v != null && x.rm &&", "x.rm &&")]
    for name, f, a, b in L:
        assert APP.count(a) == 1, (name, APP.count(a))
        assert not f(APP.replace(a, b)), name
    print(f"  反證 {len(L) + 2} 項")


if __name__ == "__main__":
    test_all()
    test_contrast()
    print("test_iter160 OK")
