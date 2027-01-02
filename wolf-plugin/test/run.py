#!/usr/bin/env python3
"""فحص الإضافة على لعبة وهمية: ‎`python run.py <مجلد البناء>`‎. على ويندوز مباشرة، وعلى غيره عبر Wine. يحتاج fonttools.

الخادم هنا يمثّل البرنامج: يرد بعربي مرموز بـ S4_MAP. لا إنترنت ولا ملفات لعبة.
"""
import concurrent.futures
import http.server
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import gen  # noqa: E402

BUILD = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "out"))
ROWS = gen.table()
AR = {chr(form): struct.pack(">H", code) for _key, code, form in ROWS}
FONT = os.path.join(HERE, "..", "..", "unity-plugin", "fonts", "NotoSansArabic-Regular.ttf")
FACE = "Noto Sans Arabic"
RED, END = b"\x01\x06\x02\xff\x00\x00\x05", b"\x01\x02\x03"     # كودان بشكل أكواد WOLF: الطول ثم القيم
SIZE, RIGHT = b"\x01\x05\x03\x10\x00\x00", b"\x01\x02\x15"


def arabic(n):
    """كلمة من n شكل عربي برموزها المحجوزة."""
    return b"".join(AR[c] for c in sorted(AR)[20:20 + n])


def advance(form, size):
    """عرض الحرف بحجم size كما في ملف الخط."""
    from fontTools.ttLib import TTFont
    f = TTFont(FONT)
    return f["hmtx"][f.getBestCmap()[form]][0] * size / f["head"].unitsPerEm


class Server:
    def __init__(self, answer):
        self.asked, self.heads = [], []
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                outer.asked.append(body)
                outer.heads.append((self.path, self.headers["X-Box"], self.headers["X-Lead"]))
                code, out, *wide = answer(body, outer.asked.count(body))
                self.send_response(code)
                if wide:
                    self.send_header("X-Width", str(wide[0]))
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()


def wine_env(dlls=""):
    """بيئة صغيرة لـ Wine: متغيرات جهاز البناء قد توقفه."""
    if os.name == "nt":
        return None
    keep = {k: os.environ[k] for k in ("HOME", "PATH", "USER", "WINEPREFIX", "WINEARCH", "DISPLAY") if k in os.environ}
    return dict(keep, LC_ALL="C.UTF-8", WINEDEBUG="-all", WINEDLLOVERRIDES=dlls + ";mscoree,mshtml=")


def play(game, scene, answer=None, on=1, ini=True, dat=None, strikes=None, after=None):
    """يشغّل اللعبة الوهمية بمشهد، ويعيد (سطورها، ما طُلب من الخادم، سجل الإضافة). strikes: ما في ملف حارس الأعطال قبلها."""
    srv = Server(answer) if answer else None
    d = tempfile.mkdtemp(prefix="wolf لعبة ")      # اسم مجلد عربي كما عند اللاعب
    try:
        shutil.copy(os.path.join(BUILD, game), os.path.join(d, "Game.exe"))
        shutil.copy(os.path.join(BUILD, "winmm.dll"), d)
        shutil.copy(FONT, os.path.join(d, "arabizer_live.ttf"))
        with open(os.path.join(d, "scene.txt"), "w", newline="\n") as f:
            f.write("".join(s + "\n" for s in scene))
        if ini:
            with open(os.path.join(d, "arabizer_live.ini"), "w") as f:
                f.write("[live]\non=%d\nport=%d\nface=%s\ngame=ab12\n" % (on, srv.port if srv else 9, FACE))
        if dat is not None:
            with open(os.path.join(d, "arabizer_live.dat"), "wb") as f:
                f.write(dat)
        run = os.path.join(d, "arabizer_live.run")
        if strikes:
            with open(run, "w") as f:
                f.write(strikes)
        cmd = [os.path.join(d, "Game.exe")]
        r = subprocess.run(cmd if os.name == "nt" else ["wine"] + cmd, cwd=d, env=wine_env("winmm=n,b"), stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=90)
        lines = r.stdout.decode("ascii", "replace").split("\r\n" if b"\r\n" in r.stdout else "\n")
        lines = [x.strip() for x in lines if x.strip()]
        log = os.path.join(d, "arabizer_live.log")
        log = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else None
        assert r.returncode == 0 and lines and lines[-1] == "end", (game, r.returncode, lines[-3:], log,
                                                                     r.stderr.decode("utf-8", "replace")[-300:])
        want_on = ini and on and game != "fakeold.exe"
        assert not want_on or "on" in log.split("\n") or strikes == "2", (game, log)
        if after is not None:
            after.update(run=open(run).read() if os.path.exists(run) else None, heads=srv.heads if srv else [])
        return [x.split(" ") for x in lines[:-1]], srv.asked if srv else [], log
    finally:
        if srv:
            srv.close()
        shutil.rmtree(d, ignore_errors=True)


def text(o, b):
    return "T %d %s" % (o, b.hex())


def shown(line):
    """(النص المرسوم، عرضه، أبطأ إطار بالملي ثانية)"""
    return bytes.fromhex(line[4]), int(line[2]), int(line[3])


HELLO = b"Mira: Welcome to the " + RED + b"old lighthouse" + END + b"."
HELLO_AR = RIGHT + arabic(5) + b" " + RED + arabic(6) + END + b"."


def t_first_then_arabic(game):
    """الأصل أولاً، ثم العربي بعرضه هو كما يظهر عند التكرار، ثم العربي فوراً وبلا طلب ثانٍ."""
    def answer(b, _n):
        time.sleep(0.3)
        return 200, HELLO_AR
    out, asked, log = play(game, [text(0, SIZE + HELLO), "D 0", "W 0 20000", "D 0",
                                  text(1, RIGHT + b"\n" + HELLO), "D 1", text(0, b"250"), "D 0"], answer)
    first, width, _ = shown(out[0])
    assert first == SIZE + HELLO, first
    for line in out[1:3]:
        b, w, _ = shown(line)
        assert b == SIZE + HELLO_AR, b
        assert w == shown(out[3])[1] - 10 < width, ("width", w, width)     # السطر الفارغ في الثاني 10
    b, w, _ = shown(out[3])
    assert b == RIGHT + b"\n" + HELLO_AR, (b, w)
    assert shown(out[4])[0] == b"250", "رقم وحده يبقى"
    assert asked == [HELLO], asked
    assert "on" in log.split("\n"), log


def t_late_size(game):
    """الترجمة المتأخرة تغيّر مقاس الصورة معها، وإلا حسب المحرك وسط الإطار بعرضين فانزلق الاسم بينهما كل لحظة."""
    two = HELLO_AR + b"\n" + arabic(3)
    def answer(b, _n):
        time.sleep(0.3)
        return 200, HELLO_AR if b == HELLO else two
    out, _, log = play(game, [text(0, HELLO), "D 0", "P 0", "W 0 20000", "P 0", text(1, HELLO), "D 1", "P 1",
                              text(2, b"Mira says hello"), "D 2", "W 2 20000", "P 2"], answer)
    size = [x[2:] for x in out if x[0] == "P"]
    assert size[0][0] == size[0][1] == out[0][2], (size, out)
    assert size[1] == size[2] and size[1][0] != size[0][0], ("late", size[1], "fresh", size[2])
    assert size[3][2:] == ["40", "40"], ("two lines", size[3])


def t_late_and_placed_again(game):
    """اللعبة تعيد وضع الصورة بعد وصول الترجمة وقبل رسمها: تكتب مقاس العربي فوق أحد المقاسين وحده (اهتزاز الأسماء على Mac)."""
    out, _, _ = play(game, [text(0, HELLO), "D 0", "Q 0 1500", "D 0", "P 0", "Q 0 1", "D 0", "P 0"], lambda b, n: (200, HELLO_AR))
    assert shown(out[1])[0] == HELLO_AR, out
    for size in (x[2:] for x in out if x[0] == "P"):
        assert size[0] == size[1] != out[0][2], (size, out)


def t_moved_object(game):
    """المحرك ينقل كائن النص بعد تجهيزه، قبل وصول الترجمة وبعدها: يتبدل في مكانه الجديد."""
    def answer(b, _n):
        time.sleep(0.3)
        return 200, HELLO_AR
    out, asked, _ = play(game, [text(0, HELLO), "D 0", "M 0 3", "W 3 20000", "M 3 5", "D 5"], answer)
    width, short = shown(out[0])[1], shown(out[2])[1]
    assert [shown(x)[:2] for x in out] == [(HELLO, width), (HELLO_AR, short), (HELLO_AR, short)], out
    assert asked == [HELLO], asked


def t_never_waits(game):
    """خادم بطيء لا يوقف إطاراً، وثلاثة نصوص تُطلب معاً."""
    def answer(b, _n):
        time.sleep(1.5)
        return 200, arabic(7)
    t = [b"First sentence here", b"Second sentence here", b"Third sentence here"]
    out, asked, _ = play(game, [text(i, x) for i, x in enumerate(t)] + ["D 0", "D 1", "D 2", "W 0 20000", "W 1 3000", "W 2 3000"],
                         answer)
    assert [shown(x)[0] for x in out[3:]] == [arabic(7)] * 3, out
    assert sorted(asked) == sorted(t), asked
    assert max(shown(x)[2] for x in out) < 250, [shown(x)[2] for x in out]


def t_program_closed(game):
    """البرنامج مغلق: اللعبة بأصلها، والمحفوظ عربي."""
    dat = b"ARWL2" + struct.pack("<iii", len(HELLO), len(HELLO_AR), 900) + HELLO + HELLO_AR
    out, _, log = play(game, [text(0, HELLO), "D 0", text(1, b"Another sentence"), "W 1 1500"], dat=dat)
    assert shown(out[0])[0] == HELLO_AR and shown(out[1])[0] == b"Another sentence", out
    assert shown(out[0])[1] == 900 and "saved 1" in log, (out, log)


def t_bad_saved_file(game):
    """ملف محفوظ مقطوع أو تالف: يُقرأ السليم منه ولا تتوقف اللعبة."""
    good = b"ARWL2" + struct.pack("<iii", len(HELLO), len(HELLO_AR), 0) + HELLO + HELLO_AR
    for bad, want in ((good + struct.pack("<iii", 50, 90, 0) + b"cut", HELLO_AR), (good + b"\xff" * 64, HELLO_AR),
                      (good[:40], HELLO), (b"", HELLO), (b"\xff" * 999, HELLO)):
        out, _, _ = play(game, [text(0, HELLO), "D 0"], dat=bad)
        assert shown(out[0])[0] == want, (bad[:12], out)


def t_box(game):
    """الطلب يحمل رقم اللعبة ومكان النص ومقاسه ومحاذاته، والرد يحمل العرض الذي يُحاذى العربي فيه."""
    after = {}
    out, _, log = play(game, [text(0, SIZE + b"\x01\x02\x14" + HELLO + b"\nand more"), "X 0 40 300", "D 0", "W 0 20000", "D 0",
                              "P 0", "D 0"], lambda b, n: (200, HELLO_AR, 500), after=after)
    width = shown(out[0])[1]
    assert after["heads"] == [("/wolf?g=ab12", "%d 20 40 300 2 1 20" % (width - 90), (SIZE + b"\x01\x02\x14").hex())], (after, log)
    assert [shown(x)[1] for x in out[2:3] + out[4:]] == [500, 500], out


def t_shown_at_once(game):
    """المكتوب بترتيب العرض لا يُكشف حرفاً حرفاً (يبدأ من آخره): يظهر كاملاً، والأصل يُكشف كما هو."""
    out, _, _ = play(game, [text(0, HELLO), "S 0 3", "D 0", "W 0 20000", text(0, b"Another one"), "D 0"],
                     lambda b, n: (200, HELLO_AR) if b == HELLO else (204, b""))
    assert [shown(x)[0] for x in out] == [HELLO[:3], HELLO_AR, b"Ano"], out
    out, _, _ = play(game, [text(0, HELLO), "K 0 4", "D 0", "W 0 20000", text(0, b"Another one"), "D 0"],
                     lambda b, n: (200, HELLO_AR) if b == HELLO else (204, b""))
    assert [shown(x)[0] for x in out] == [HELLO[:4], HELLO_AR, b"Anot"], out


def t_crash_guard(game):
    """إغلاق سليم لا يُحسب. توقف مفاجئ يُعدّ، وبعد اثنين متتاليين تبقى الإضافة ساكنة واللعبة بأصلها."""
    hello, after = [text(0, HELLO), "W 0 700"], {}
    play(game, hello, strikes="1", after=after)
    assert after["run"] is None, after
    for had, left in ((None, "1"), ("1", "2")):
        play(game, hello + ["E 0"], strikes=had, after=after)
        assert after["run"] == left, (had, after)
    play(game, hello + ["B 0"], strikes="1", after=after)
    assert after["run"] is None, after
    out, asked, log = play(game, hello, lambda b, n: (200, HELLO_AR), strikes="2", after=after)
    assert shown(out[0])[0] == HELLO and not asked and "off: crashed" in log and after["run"] == "2", (out, log, after)


def t_server_errors(game):
    """خطأ ثم نجاح: يُعاد الطلب. لا ترجمة (204): يبقى الأصل ولا يُسأل ثانية."""
    def answer(b, n):
        if b == b"No translation":
            return 204, b""
        if b == b"Not arabic":
            return 200, b"Still English"
        return (500, b"busy") if n == 1 else (200, arabic(9))
    out, asked, _ = play(game, [text(0, b"Please retry"), text(1, b"No translation"), "D 0", "D 1", "W 0 20000", "D 1",
                                text(2, b"Not arabic"), "W 2 1000", "D 2"], answer)
    assert shown(out[2])[0] == arabic(9) and shown(out[3])[0] == b"No translation", out
    assert shown(out[4])[0] == shown(out[5])[0] == b"Not arabic", out
    assert asked.count(b"Please retry") == 2 and asked.count(b"No translation") == 1, asked


def t_left_alone(game):
    """لا يُطلب: ما عرّبته الملفات، والأرقام والرموز، والحرف الواحد، وصورة بلا كلام."""
    done = RIGHT + arabic(6) + b" OK 12"
    alone = [done, b"12/50", b"A", b"<<>> !?", arabic(2), RED + END]
    scene = [s for i, x in enumerate(alone) for s in (text(i, x), "D %d" % i)]
    out, asked, _ = play(game, scene, lambda b, n: (200, b"XX"))
    assert [shown(x)[0] for x in out] == alone, out
    assert not asked, asked
    ja = "古い灯台へようこそ".encode("cp932")
    out, asked, _ = play(game, [text(0, ja), "D 0", "W 0 20000"], lambda b, n: (200, arabic(5)))
    assert asked == [ja] and shown(out[1])[0] == arabic(5), (asked, out)


def t_font(game):
    """الرمز المحجوز يُرسم من خطنا (عرضه المعروف)، وحرف اللعبة من خطها."""
    from fontTools.ttLib import TTFont
    has = TTFont(FONT).getBestCmap()
    # حرف يختلف عرضه بوضوح عن عرض الكانجي (100) الذي يأخذ رمزه
    key, _code, form = next(r for r in ROWS if r[2] in has and advance(r[2], 100) < 70)
    out, _, _ = play(game, ["G %x" % key, "G 41"])
    want = advance(form, 100)
    assert abs(int(out[0][2]) - want) <= 2 and abs(int(out[0][3]) - want) <= 2, out
    assert int(out[1][3]) > 0, out
    off, _, _ = play(game, ["G %x" % key, "G 41"], on=0)
    assert off[1] == out[1], (off, out)


def t_font_ranges(game):
    """المحرك لا يرسم حرفاً ليس في نطاقات خط اللعبة (Niplheim's Hunter بخط لاتيني): حروفنا كلها تُضاف، ولا يُضاف غيرها."""
    keys = ["%x" % r[0] for r in ROWS]
    used = {r[0] for r in ROWS}
    other = "%x" % next(c for c in range(0x4E00, 0x9FFF) if c not in used)
    scene = ["R " + k for k in keys + ["41", other]]
    out, _, _ = play(game, scene)
    assert [x[2:] for x in out] == [["1", "1"]] * (len(keys) + 1) + [["0", "0"]], [x for x in out if x[2:] != ["1", "1"]][:5]
    off, _, _ = play(game, scene[-3:], on=0)
    assert [x[2:] for x in off] == [["0", "0"], ["1", "1"], ["0", "0"]], off


def t_off(game):
    """بلا ملف إعداد، أو on=0: تمرير فقط ولا طلب."""
    for kw in ({"ini": False}, {"on": 0}):
        out, asked, log = play(game, [text(0, HELLO), "W 0 700"], lambda b, n: (200, HELLO_AR), **kw)
        assert shown(out[0])[0] == HELLO and not asked and log is None, (out, asked, log)


def t_unknown_engine(_game):
    """محرك لا نعرف بصمته: تبقى اللعبة كما هي."""
    out, asked, log = play("fakeold.exe", [text(0, HELLO), "W 0 700"], lambda b, n: (200, HELLO_AR))
    assert shown(out[0])[0] == HELLO and not asked and "unknown engine" in log, (out, asked, log)


def main():
    if os.name != "nt":
        subprocess.run(["wineboot", "-i"], env=wine_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    tests = [(game, v) for game in ("fake224.exe", "fake220.exe", "fake2255.exe") for k, v in globals().items() if k.startswith("t_")]

    def one(job):
        game, t = job
        try:
            t(game)
            return True, "✔ %s %s" % (game, t.__name__)
        except Exception as ex:  # noqa: BLE001
            return False, "✘ %s %s %s %s" % (game, t.__name__, type(ex).__name__, str(ex)[:600])
    good = 0
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for ok, line in pool.map(one, tests):
            good += ok
            print(line, flush=True)
    print("%d/%d" % (good, len(tests)))
    return 0 if good == len(tests) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
