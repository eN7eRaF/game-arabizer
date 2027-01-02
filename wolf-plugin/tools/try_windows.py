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


def pe_info(path):
    import re
    import struct
    d = open(path, "rb").read()
    e = struct.unpack_from("<I", d, 60)[0]
    n, opt = struct.unpack_from("<H", d, e + 6)[0], struct.unpack_from("<H", d, e + 20)[0]
    print("PE linker", d[e + 26], d[e + 27], "size", len(d))
    for i in range(n):
        o = e + 24 + opt + 40 * i
        name, vs, va, rs, raw = struct.unpack_from("<8sIIII", d, o)
        c = d[raw:raw + min(rs, 200000)]
        print("  ", name, hex(vs), hex(va), hex(rs), "kinds", len(set(c)), "zeros %.2f" % (c.count(0) / max(1, len(c))))
        if i == 0:
            t, base = d[raw:raw + rs], va
    for tag, rx in (("2.24", rb"\x55\x8b\xec\x83\xec.\x89\x4d.\x8b\x45.\x83\xc0\x1c\x50\x8b\x4d.\x83\xc1\x38\xe8"),
                    ("copy28", rb"\x83[\xc0-\xc7]\x1c.{1,6}\x83[\xc0-\xc7]\x38.{0,3}\xe8"), ("lea28", rb"\x8d.\x1c.{0,6}\x8d.\x38.{0,6}\xe8"),
                    ("lea28b", rb"\x8d.\x38.{0,6}\x8d.\x1c.{0,6}\xe8"), ("lea24", rb"\x8d.\x18.{0,6}\x8d.\x30.{0,6}\xe8"),
                    ("lea24b", rb"\x8d.\x30.{0,6}\x8d.\x18.{0,6}\xe8"), ("copy24", rb"\x83[\xc0-\xc7]\x18.{1,6}\x83[\xc0-\xc7]\x30.{0,3}\xe8")):
        m = [x.start() for x in re.finditer(rx, t, re.S)]
        print("  SIG", tag, len(m))
        for x in m[:6]:
            print("    ", hex(base + x), t[max(0, x - 24):x + 72].hex())


pe_info(exe)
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


def code(path):
    """الدوال الثلاث التي تعتمد عليها الإضافة: لقراءتها خارج الجهاز"""
    import base64
    import re
    d = open(path, "rb").read()
    m = re.search(rb"\x83\xc0\x1c\x50\x8b\x4d.\x83\xc1\x38\xe8", d, re.S).start()
    p = d.rindex(b"\x55\x8b\xec", 0, m)
    print("prepare", hex(p))
    for m in re.finditer(b"\xe8", d):
        if m.start() + 5 + int.from_bytes(d[m.start() + 1:m.start() + 5], "little", signed=True) == p:
            q = d.rindex(b"\x55\x8b\xec\x6a\xff\x68", 0, m.start())
            print("caller", hex(m.start()), "from", hex(q))
            print("CODE", hex(q), base64.b64encode(d[q:q + 0x2400]).decode(), flush=True)
            for k in re.finditer(b"\xe8", d):
                if k.start() + 5 + int.from_bytes(d[k.start() + 1:k.start() + 5], "little", signed=True) == q:
                    print("CODE", hex(k.start()), base64.b64encode(d[k.start() - 100:k.start() + 0x180]).decode(), flush=True)


code(exe)


def shot(name):
    import base64
    im = ImageGrab.grab().convert("RGB")
    im.thumbnail((720, 540))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=55)
    print("SHOT", name, base64.b64encode(b.getvalue()).decode(), flush=True)


def play(tag, n, plugin=True):
    print("before", app.wolf_live_before_run(root, live) if plugin else "no plugin")
    g = subprocess.Popen([exe], cwd=root)
    for i in range(n):
        time.sleep(4)
        if g.poll() is not None:
            print(tag, "EXIT", hex(g.returncode & 0xffffffff), "after", 4 * (i + 1))
            break
        w = windows(g.pid)
        print(tag, i, w, flush=True)
        if i in (0, 2, 4, 7, 12):
            shot("%s_%s_%02d" % (ver, tag, i))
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


import shutil  # noqa: E402
dll = os.path.join(root, "winmm.dll")
shutil.move(dll, dll + ".off")
play("bare", 2, False)
shutil.move(dll + ".off", dll)
play("a", 14)
live.stop()
play("b", 5)
print(subprocess.run(["powershell", "-NoProfile", "-Command", "Get-WinEvent -FilterHashtable @{LogName='Application';Id=1000} -MaxEvents 6 | ForEach-Object { $_.TimeCreated; $_.Message }"],
                     capture_output=True, text=True, errors="replace").stdout)
sys.stdout.flush()
os._exit(0)
