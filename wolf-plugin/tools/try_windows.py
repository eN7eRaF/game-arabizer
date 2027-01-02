"""مؤقت: محرك WOLF الرسمي ولعبته النموذجية على Windows مع الإضافة وكود البرنامج. يُحذف قبل الدمج."""
import ctypes
import glob
import io
import os
import subprocess
import sys
import time
import urllib.request
import zipfile

from PIL import ImageGrab

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import try_server  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ver, soft = sys.argv[1], sys.argv[2]
req = urllib.request.Request("https://www.silversecond.com/WolfRPGEditor/Data/WolfRPGEditor_%s.zip" % ver, headers={"User-Agent": "Mozilla/5.0"})
data = urllib.request.urlopen(req, timeout=120).read()
z = zipfile.ZipFile(io.BytesIO(data))
for i in z.infolist():
    n = i.filename if i.flag_bits & 0x800 else i.filename.encode("cp437").decode("cp932", "replace")
    p = os.path.abspath(os.path.join("game", n))
    assert p.startswith(os.path.abspath("game"))
    if n.endswith("/"):
        os.makedirs(p, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(z.read(i))
exe = glob.glob("game/**/Game.exe", recursive=True)[0]
root = os.path.abspath(os.path.dirname(exe))
print(len(data), root, sorted(os.listdir(root)))
ini = os.path.join(root, "Game.ini")
if os.path.exists(ini):
    t = open(ini, encoding="cp932", errors="replace").read()
    print(t)
if soft == "1":
    import re
    t = re.sub("SoftModeFlag=\\d", "SoftModeFlag=1", t) if "SoftModeFlag" in t else t + "\nSoftModeFlag=1\n"
    open(ini, "w", encoding="cp932").write(t)
app = try_server.program()
app.LIVE_PORT = 47821
app._fresh_file = lambda *_a: os.path.join(HERE, "..", "build", "winmm.dll")
app.lib_load = lambda: [{"engine": "wolf", "path": root}]
print("why_not", repr(app.wolf_live_why_not(root)))
print("install", app.install_wolf_live({"engine": "wolf", "root": root}))
live = app.LiveServer(lambda: app.Translator("google", source_lang="ja"))
post = live.wolf.post


def told(body, *a):
    t0 = time.time()
    try:
        out = post(body, *a)
    except Exception as e:  # noqa
        print("ERR", repr(e)[:200], flush=True)
        raise
    t = app._wl_decode(body)[0]
    print("ASK %.1fs" % (time.time() - t0), repr(t)[:90], "<-", repr(live.memory.get(t))[:90], a[1], flush=True)
    return out


live.wolf.post = told
assert live.start()
os.makedirs("shots", exist_ok=True)
U = ctypes.windll.user32


def key(vk):
    U.keybd_event(vk, U.MapVirtualKeyW(vk, 0), 0, 0)
    time.sleep(0.15)
    U.keybd_event(vk, U.MapVirtualKeyW(vk, 0), 2, 0)


def windows(pid):
    out = []
    P = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def each(h, _):
        p = ctypes.c_ulong()
        U.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and U.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(200)
            U.GetWindowTextW(h, b, 200)
            out.append((h, b.value))
        return True
    U.EnumWindows(P(each), 0)
    return out


def play(tag, n):
    print("before", app.wolf_live_before_run(root, live))
    g = subprocess.Popen([exe], cwd=root)
    for i in range(n):
        time.sleep(4)
        if g.poll() is not None:
            print(tag, "EXIT", hex(g.returncode & 0xffffffff), "after", 4 * (i + 1))
            break
        w = windows(g.pid)
        print(tag, i, w, flush=True)
        ImageGrab.grab().save("shots/%s_%s_%02d.png" % (ver, tag, i))
        if w:
            U.SetForegroundWindow(w[0][0])
            time.sleep(0.2)
            key(0x5A if i % 2 else 0x0D)
    print("run file", os.path.exists(os.path.join(root, app.WOLF_LIVE_RUN)))
    for h, _t in windows(g.pid):
        U.PostMessageW(h, 0x10, 0, 0)
    time.sleep(3)
    print(tag, "closed", g.poll(), "run file", os.path.exists(os.path.join(root, app.WOLF_LIVE_RUN)))
    if g.poll() is None:
        g.kill()
        g.wait()
    print(open(os.path.join(root, "arabizer_live.log"), errors="replace").read()[-1500:] if os.path.exists(os.path.join(root, "arabizer_live.log")) else "no log")


play("a", 14)
live.stop()
play("b", 5)
os._exit(0)
