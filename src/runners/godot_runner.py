# @arabizer-part indent=0
# ================= تشغيل ألعاب Godot (نسخة ويندوز) على الماك ولينكس بلا Wine =================
# لعبة Godot = محرك عام + أرشيف ‎.pck‎ للعبة. نسخة المحرك الرسمية للماك/لينكس من نفس الإصدار تشغّل الأرشيف
# نفسه (--main-pack)، وتقرأ override.cfg بجانبه فتعمل الترجمة أثناء اللعب أيضاً.
# لا نشغّل الأرشيفات المشفّرة ولا ألعاب C# (تحتاج نسخة ‎.NET‎ من المحرك).
GODOT_RELEASES = "https://github.com/godotengine/godot/releases/download/"


def godot_pck_header(path):
    """(الإصدار الكبير، الصغير، الفرعي، مشفّر؟) من رأس الأرشيف — ملف ‎.pck‎ أو مدمج في آخر ‎.exe‎. أو None."""
    import struct
    try:
        with open(path, "rb") as f:
            off = 0
            if f.read(4) != b"GDPC":
                f.seek(-12, 2)
                tail = f.read(12)
                if tail[8:] != b"GDPC":
                    return None
                size = struct.unpack("<q", tail[:8])[0]
                end = f.seek(0, 2)
                off = end - 12 - size
                if off < 0:
                    return None
                f.seek(off)
                if f.read(4) != b"GDPC":
                    return None
            fmt, ma, mi, pa = struct.unpack("<4I", f.read(16))
            flags = struct.unpack("<I", f.read(4))[0] if fmt >= 2 else 0
    except (OSError, struct.error):
        return None
    if ma not in (3, 4) or mi > 20 or pa > 20:
        return None
    return ma, mi, pa, bool(flags & 1)


def godot_ver_name(h):
    """«4.3» أو «4.2.2» كما في أسماء إصدارات Godot."""
    return "%d.%d" % h[:2] + (".%d" % h[2] if h[2] else "")


def godot_native_plan(root, exes=None):
    """(الأرشيف، الإصدار) إن أمكن تشغيل لعبة Godot هذه بمحرك الماك/لينكس الرسمي، وإلا None."""
    if os.name == "nt" or not os.path.isdir(root):
        return None
    if sys.platform.startswith("linux") and platform_machine() not in ("x86_64", "amd64", "aarch64", "arm64"):
        return None
    try:
        names = os.listdir(root)
    except OSError:
        return None
    if any(n.startswith("data_") and os.path.isdir(os.path.join(root, n)) for n in names):
        return None  # Godot ‎.NET (C#): المحرك العادي لا يشغّلها
    if any(n.lower().endswith(".dll") for n in names):
        return None  # إضافات مبنية لويندوز (GDExtension / GodotSteam): لا تعمل مع محرك الماك/لينكس
    exes = exes if exes is not None else [os.path.join(root, n) for n in names if n.lower().endswith(".exe")]
    cands = []
    for e in exes:
        stem = os.path.splitext(e)[0]
        if os.path.isfile(stem + ".pck"):
            cands.append(stem + ".pck")
    cands += [os.path.join(root, n) for n in names if n.lower().endswith(".pck")
              and os.path.join(root, n) not in cands]
    cands += exes  # الأرشيف مدمج في ملف التشغيل
    for c in cands:
        h = godot_pck_header(c)
        if h and not h[3]:
            return c, godot_ver_name(h)
    return None


def platform_machine():
    import platform
    return platform.machine().lower()


def godot_home():
    return os.path.join(CACHE_DIR, "godot")


def godot_asset(ver):
    """اسم ملف المحرك الرسمي لهذا النظام في صفحة إصدارات Godot."""
    major = int(ver.split(".")[0])
    if sys.platform == "darwin":
        return "Godot_v%s-stable_%s.universal.zip" % (ver, "macos" if major >= 4 else "osx")
    arm = platform_machine() in ("aarch64", "arm64")
    if major >= 4:
        return "Godot_v%s-stable_linux.%s.zip" % (ver, "arm64" if arm else "x86_64")
    return "Godot_v%s-stable_x11.64.zip" % ver


def find_godot(ver):
    d = os.path.join(godot_home(), ver)
    if not os.path.isdir(d):
        return None
    for dp, ds, fs in os.walk(d):
        if sys.platform == "darwin":
            if dp.endswith(os.path.join("Contents", "MacOS")):
                for f in fs:
                    p = os.path.join(dp, f)
                    if os.access(p, os.X_OK):
                        return p
        else:
            for f in fs:
                if f.startswith("Godot_v") and not f.endswith(".zip"):
                    return os.path.join(dp, f)
    return None


def install_godot(ver, progress=None, step=print):
    """يحمّل محرك Godot الرسمي بالإصدار الذي بُنيت به اللعبة (مرة واحدة لكل إصدار، حوالي 70 ميغابايت)."""
    import shutil
    name = godot_asset(ver)
    step("⏳ تحميل محرك Godot %s (مرة واحدة لكل الألعاب بهذا الإصدار)..." % ver)
    arc = download(GODOT_RELEASES + "%s-stable/%s" % (ver, name), os.path.join(CACHE_DIR, "downloads", name), progress)
    step("⏳ فك الضغط...")
    d = os.path.join(godot_home(), ver)
    shutil.rmtree(d, ignore_errors=True)
    _unzip_to(arc, d)
    exe = find_godot(ver)
    if not exe:
        raise RuntimeError("لم أجد محرك Godot بعد فك الضغط")
    os.chmod(exe, os.stat(exe).st_mode | 0o111)
    try:
        os.remove(arc)
    except OSError:
        pass
    return exe


def run_godot(pck, exe):
    import subprocess
    root = os.path.dirname(pck)
    logp = os.path.join(CACHE_DIR, "logs", "godot_%s.log" % re.sub(r"\W+", "_", os.path.basename(root))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    cmd = [exe, "--main-pack", pck]
    lf.write("$ %s\n" % " ".join(cmd))
    lf.flush()
    p = subprocess.Popen(cmd, cwd=root, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p
