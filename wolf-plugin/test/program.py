#!/usr/bin/env python3
"""الإضافة مع البرنامج نفسه: ‎`python program.py <مجلد البناء>`‎. يركّبها كود البرنامج في لعبة وهمية، ويرد عليها خادمه بترجمة جاهزة.

على Windows كما هي. وعلى غيره عبر Wine بثلاث طرق، لأن Wine لا يحمّل ملفاً مجاوراً بلا إعداد: بلا إعداد (لا تعمل)، وكما يكتبه البرنامج
في مجلد Proton، وكما يكتبه في سجل Steam لـ Windows على Mac.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

import fontTools.ttLib  # noqa: F401  قبل تغيير HOME

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "tools")]
import run  # noqa: E402
import try_server  # noqa: E402

EN = ["Welcome to the old lighthouse.", "Master", "Open the door"]
AR = dict(zip(EN, ["مرحباً بك في المنارة القديمة.", "السيد", "افتح الباب"]))


class Ready:
    """مترجم جاهز: لا إنترنت."""
    provider, glossary, source_lang = "google", [], "en"

    def translate(self, texts, *_a, **_k):
        return {t: AR[t] for t in texts}, []


def game(app, at):
    root = os.path.join(at, "لعبة wolf")
    os.makedirs(os.path.join(root, "Data", "BasicData"))
    shutil.copy(os.path.join(run.BUILD, "fake224.exe"), os.path.join(root, "Game.exe"))
    dat = bytearray(app.WOLF_MAGIC + b"\0" * 60)
    dat[0x0a:0x0e] = struct.pack("<I", 40)
    dat[0x0e + app.WOLF_LANG] = 1
    with open(os.path.join(root, "Data", "BasicData", "Game.dat"), "wb") as f:
        f.write(dat)
    scene(root, 20000)
    return root


def scene(root, wait):
    with open(os.path.join(root, "scene.txt"), "w", newline="\n") as f:
        for i, t in enumerate(EN):
            f.write("%s\nD %d\nW %d %d\n" % (run.text(i, t.encode()), i, i, wait))


def files(root):
    return {os.path.relpath(os.path.join(d, f), root) for d, _s, fs in os.walk(root) for f in fs if "_arabizer" not in d}


def play(root):
    exe = os.path.join(root, "Game.exe")
    with tempfile.TemporaryFile() as f:  # لا أنبوب: خدمات Wine تبقى بعد اللعبة وتمسكه
        code = subprocess.run([exe] if os.name == "nt" else ["wine", exe], cwd=root, env=run.wine_env(), stdout=f,
                              stderr=subprocess.DEVNULL, timeout=100).returncode
        f.seek(0)
        out = [x.split() for x in f.read().decode("ascii", "replace").splitlines() if x.strip()]
    assert code == 0 and out and out[-1] == ["end"], (code, out[-2:])
    return [run.shown(x)[0] for x in out[:-1]]


def wine(*cmd):
    subprocess.run(cmd, env=run.wine_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=200, check=True)


def proton(app, prefix):
    """ما يكتبه البرنامج في user.reg للعبة على Steam Deck."""
    subprocess.run(["wineserver", "-k"], env=run.wine_env(), timeout=60)
    subprocess.run(["wineserver", "-w"], env=run.wine_env(), timeout=60)
    app.IS_LINUX, app.proton_prefix = True, lambda _r: prefix
    assert app.proton_dll_override("", ["winmm"], lambda *_a: None)


def steam(_app, prefix):
    wine("wine", "reg", "delete", r"HKCU\Software\Wine\DllOverrides", "/f")
    with open(os.path.join(prefix, "drive_c", "steam.reg"), "w", encoding="ascii") as f:
        f.write(_app.steamwin_reg_text())
    wine("wine", "regedit", "/S", r"C:\steam.reg")


def main():
    app, at = try_server.program(), tempfile.mkdtemp(prefix="wolf program ")
    root = game(app, at)
    before = files(root)
    app.LIVE_PORT = 47823
    app._fresh_file = lambda *_a: os.path.join(run.BUILD, "winmm.dll")
    app.lib_load = lambda: [{"engine": "wolf", "path": root}]
    if os.name != "nt":
        app._rgss_font = lambda *_a: (run.FONT, run.FACE)
    log = []
    assert app.install_wolf_live({"engine": "wolf", "root": root}, log.append), log
    assert app.proton_overrides_for(root) == ["winmm"]
    live = app.LiveServer(Ready)
    assert live.start()
    want = [app.s4_encode(app._wl_visual(AR[t])) for t in EN]

    def arabic(got):
        return all(w in g for w, g in zip(want, got[1::2]))
    ways = [("Windows", None)]
    if os.name != "nt":
        prefix = os.path.join(at, "pfx")
        os.environ["WINEPREFIX"] = prefix
        wine("wineboot", "-i")
        scene(root, 1500)
        english = play(root)
        scene(root, 20000)
        assert english[1::2] == [t.encode() for t in EN], english
        print("✔ Wine بلا إعداد: اللعبة بأصلها", flush=True)
        ways = [("Proton", proton), ("Steam على Mac", steam)]
    for name, prepare in ways:
        for f in (app.WOLF_LIVE_DAT, app.WOLF_LIVE_BOXES):
            if os.path.exists(os.path.join(root, f)):
                os.remove(os.path.join(root, f))
        if prepare:
            prepare(app, prefix)
        assert not app.wolf_live_before_run(root, live)
        got = play(root)
        assert got[0] == EN[0].encode() and arabic(got), (name, got)
        print("✔ %s: الأصل ثم العربي" % name, flush=True)
    live.save()
    info, proj = app.load_project(root)  # «مراجعة الترجمة»
    assert proj.sources() == EN, proj.sources()
    proj.memory[EN[0]] = AR[EN[0]] = "أهلاً بك في المنارة"
    app.save_project(info, proj, {})
    want[0] = app.s4_encode(app._wl_visual(AR[EN[0]]))
    live.stop()
    scene(root, 300)  # لا شيء يتغير بعد الإطار الأول
    got = play(root)
    assert arabic(got) and want[0] in got[0], got
    print("✔ والبرنامج مغلق: عربي من أول إطار، وفيه ما عدّله اللاعب")
    app.restore_original(root)
    assert files(root) == before, files(root) ^ before
    print("✔ «استرجاع الأصل» أزال كل ما أُضيف")
    shutil.rmtree(at, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
