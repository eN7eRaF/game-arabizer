# @arabizer-part indent=0
# =====================================================================
# ألعاب Electron (HTML/JS بنسخة ويندوز) — تشغيل أصلي على الماك/لينكس بلا Wine
# =====================================================================
# لعبة Electron = مشغّل Chromium (‎.exe‎) + مجلد resources/app (أو app.asar) فيه كود اللعبة بـ JavaScript.
# الكود نفسه يعمل على كل الأنظمة: نشغّله بـ Electron الرسمي للنظام وبنفس الإصدار المكتوب في ملف «version».
# مثال: Son of Asia (SOA-electron-V89، Electron 41.0.3) — تقرير «اللعبة لا تفتح».
ELECTRON_RELEASES = "https://github.com/electron/electron/releases/download/"


def electron_home():
    return os.path.join(CACHE_DIR, "electron")


def electron_dir(root):
    """مجلد مشغّل Electron داخل اللعبة (هي نفسها أو مجلد فرعي واحد)، أو None."""
    cands = [root]
    try:
        cands += [os.path.join(root, n) for n in sorted(os.listdir(root))
                  if os.path.isdir(os.path.join(root, n)) and not n.startswith(".")]
    except OSError:
        return None
    for d in cands:
        res = os.path.join(d, "resources")
        app = os.path.join(res, "app")
        has_app = os.path.isfile(os.path.join(app, "package.json")) or os.path.isfile(os.path.join(res, "app.asar"))
        chromium = os.path.isfile(os.path.join(d, "LICENSES.chromium.html")) or \
            os.path.isfile(os.path.join(d, "chrome_100_percent.pak"))
        if has_app and chromium:
            return d
    return None


_ELECTRON_EXE_VER = {}  # (مسار المشغّل، حجمه، وقت تعديله) ← الإصدار: المشغّل 180 ميغابايت ويُسأل عنه كثيراً


def electron_version(d):
    """إصدار Electron الذي بُنيت به اللعبة، أو None: من ملف «version» بجانب المشغّل، وإن غاب (ألعاب electron-builder
    لا تحمله: My 4 Housemates) فمن المشغّل نفسه، حيث يكتبه Electron في اسم المتصفح («Electron/31.7.7»)."""
    try:
        with open(os.path.join(d, "version"), encoding="utf-8", errors="replace") as f:
            v = f.read().strip().lstrip("v")
        if re.fullmatch(r"\d+\.\d+\.\d+", v):
            return v
    except OSError:
        pass
    try:
        exes = sorted((n for n in os.listdir(d) if n.lower().endswith(".exe")),
                      key=lambda n: -os.path.getsize(os.path.join(d, n)))
    except OSError:
        return None
    for n in exes[:2]:  # المشغّل أكبر ملف exe (بجانبه أحياناً أدوات صغيرة)
        p = os.path.join(d, n)
        try:
            st = os.stat(p)
            key = (p, st.st_size, int(st.st_mtime))
            if key not in _ELECTRON_EXE_VER:
                found, keep = None, b""
                with open(p, "rb") as f:
                    while not found:
                        chunk = f.read(8 << 20)
                        if not chunk:
                            break
                        m = re.search(rb"Electron/(\d+\.\d+\.\d+)[^\d.]", keep + chunk)
                        found = m.group(1).decode() if m else None
                        keep = chunk[-32:]
                _ELECTRON_EXE_VER[key] = found
            if _ELECTRON_EXE_VER[key]:
                return _ELECTRON_EXE_VER[key]
        except OSError:
            continue
    return None


# macOS يحجب بعض إصدارات Electron الرسمية بعينها («Malware Blocked and Moved to Trash»: يرفض فتح Electron.app
# وينقله إلى السلة). 31.7.7 حُجب على جهاز المستخدم (My 4 Housemates، 2026-12-27) وأبلغت عنه مشاريع أخرى.
# لا نلتف على حجب النظام (لا إعادة توقيع): اللعبة تُشغَّل بإصدار أحدث يقبله، جُرّب على الجهاز نفسه.
ELECTRON_MAC_BLOCKED = ("31.7.7",)
ELECTRON_MAC_FALLBACK = "41.0.3"


def electron_runtime_version(ver):
    """الإصدار الذي تُشغَّل به اللعبة فعلاً: إصدارها، إلا على الماك إن حجبه النظام فالإصدار الأحدث المقبول.
    حجب إصدار غير المعروفة يُعرف بأثره: مجلده عندنا فيه ملفات Electron (version) بلا Electron.app."""
    if sys.platform != "darwin" or ver == ELECTRON_MAC_FALLBACK:
        return ver
    home = os.path.join(electron_home(), ver)
    removed = os.path.isfile(os.path.join(home, "version")) and not os.path.isdir(os.path.join(home, "Electron.app"))
    return ELECTRON_MAC_FALLBACK if ver in ELECTRON_MAC_BLOCKED or removed else ver


def electron_plan(root):
    """(مجلد كود اللعبة أو app.asar، إصدار Electron الذي تُشغَّل به) للتشغيل الأصلي، أو None."""
    d = electron_dir(root)
    if not d:
        return None
    ver = electron_version(d)
    if not ver:
        return None
    ver = electron_runtime_version(ver)
    app = os.path.join(d, "resources", "app")
    if not os.path.isfile(os.path.join(app, "package.json")):
        app = os.path.join(d, "resources", "app.asar")
    return app, ver


def electron_asset(ver):
    arm = platform_machine() in ("aarch64", "arm64")
    if sys.platform == "darwin":
        return "electron-v%s-darwin-%s.zip" % (ver, "arm64" if arm else "x64")
    return "electron-v%s-linux-%s.zip" % (ver, "arm64" if arm else "x64")


def find_electron(ver):
    d = os.path.join(electron_home(), ver)
    if sys.platform == "darwin":
        p = os.path.join(d, "Electron.app", "Contents", "MacOS", "Electron")
    else:
        p = os.path.join(d, "electron")
    return p if os.path.isfile(p) and os.access(p, os.X_OK) else None


def install_electron(ver, progress=None, step=print):
    """يحمّل Electron الرسمي بالإصدار الذي بُنيت به اللعبة (مرة واحدة لكل إصدار، حوالي 100 ميغابايت)."""
    import shutil
    import subprocess
    name = electron_asset(ver)
    step("⏳ تنزيل Electron %s (مرة واحدة لكل الألعاب بهذا الإصدار)..." % ver)
    arc = download(ELECTRON_RELEASES + "v%s/%s" % (ver, name), os.path.join(CACHE_DIR, "downloads", name), progress)
    step("⏳ فك الضغط...")
    d = os.path.join(electron_home(), ver)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    if sys.platform == "darwin":
        # ditto يحفظ الروابط الرمزية داخل Electron Framework (فك zip العادي يكسرها فلا يفتح التطبيق)
        r = subprocess.run(["ditto", "-x", "-k", arc, d], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError("تعذر فك Electron: %s" % (r.stderr or "")[-300:])
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", d], capture_output=True)
    else:
        _unzip_to(arc, d)
    exe = find_electron(ver)
    if not exe:
        raise RuntimeError("لم أجد Electron بعد فك الضغط")
    try:
        os.remove(arc)
    except OSError:
        pass
    return exe


def run_electron(app, exe):
    """يشغّل كود اللعبة بـ Electron؛ مسارات اللعبة (الحفظ، الإضافات) نسبية لمجلدها فتبقى كما هي."""
    import subprocess
    root = os.path.dirname(os.path.dirname(app))  # مجلد المشغّل الأصلي (فيه save و mods)
    logp = os.path.join(CACHE_DIR, "logs", "electron_%s.log" % re.sub(r"\W+", "_", os.path.basename(root))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    cmd = [exe, app]
    lf.write("$ %s\n" % " ".join(cmd))
    lf.flush()
    env = dict(os.environ, ELECTRON_ENABLE_LOGGING="1")
    env.pop("ELECTRON_RUN_AS_NODE", None)
    p = subprocess.Popen(cmd, cwd=root, stdout=lf, stderr=subprocess.STDOUT, env=env)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p
