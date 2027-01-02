# @arabizer-part indent=0
# ---------------- تشغيل ألعاب ويندوز على ماك/لينكس (Proton / GameHub / CrossOver / Wine / تطبيق آخر) ----------------
WIN_RUNNERS = [("", "لم يُحدد — اسألني عند التشغيل"), ("proton", "Proton (من Steam)"), ("gamehub", "GameHub"),
               ("crossover", "CrossOver"), ("wine", "Wine"), ("custom", "تطبيق آخر (Whisky / Sikarugir / ...)")]
# Proton لينكس وستيم دك فقط (نسخ Steam المثبتة)
if not sys.platform.startswith("linux"):
    WIN_RUNNERS = [x for x in WIN_RUNNERS if x[0] != "proton"]
# على الماك: Wine العادي لا يعمل جيداً مع الألعاب (ولا نستخدمه)، فنخفيه — GameHub والتشغيل الأصلي يغنيان عنه
WINE_HIDDEN = sys.platform == "darwin"
if WINE_HIDDEN:
    WIN_RUNNERS = [x for x in WIN_RUNNERS if x[0] != "wine"]
    # بدل Wine العادي: Wine مع طبقة رسم DirectX 10/11 (DXVK-macOS)، يُجهَّز تلقائياً أول مرة
    WIN_RUNNERS.insert(3, ("builtin", "المشغّل المدمج (Wine + DXVK)"))
NEED_RUNNER = "NEED_RUNNER"
CX_BOTTLE = "GameArabizer"


def _find_app(keys):
    for base in ("/Applications", os.path.expanduser("~/Applications")):
        try:
            for n in sorted(os.listdir(base)):
                if n.endswith(".app") and any(k.lower() in n.lower() for k in keys):
                    return os.path.join(base, n)
        except OSError:
            pass
    return None


def detect_runners():
    """يكتشف برامج تشغيل ألعاب ويندوز المثبتة على الجهاز."""
    r = {}
    if os.name == "nt":
        return r
    if sys.platform == "darwin":
        gh = _find_app(["GameHub"])
        if gh:
            r["gamehub"] = gh
        b = builtin_ready()
        if b:
            r["builtin"] = b[0]
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            cx = os.path.join(base, "CrossOver.app", "Contents", "SharedSupport", "CrossOver", "bin", "wine")
            if os.path.isfile(cx):
                r["crossover"] = cx
                break
    else:
        ps = find_protons()
        if ps:
            r["proton"] = ps[0]["path"]
        for cx in (os.path.expanduser("~/cxoffice/bin/wine"), "/opt/cxoffice/bin/wine"):
            if os.path.isfile(cx):
                r["crossover"] = cx
                break
    w, _app = (None, None) if WINE_HIDDEN else find_wine()
    if w:
        r["wine"] = w
    return r


def pick_runner(pref="", custom_app=None, proton=None):
    """يعيد التطبيق الذي اختاره المستخدم فقط — لا اختيار تلقائي. proton: اسم نسخة Proton المختارة."""
    if pref == "custom":
        return ("custom", custom_app) if custom_app and os.path.exists(custom_app) else (None, None)
    if pref == "proton":
        pv = proton_find(proton)
        return ("proton", pv["path"]) if pv else (None, None)
    found = detect_runners()
    if pref in found:
        return pref, found[pref]
    return None, None


# ---------------- Proton (لينكس وستيم دك): ألعاب ويندوز من خارج Steam بنسخة Proton مثبتة ----------------
def _steam_roots():
    """مجلدات Steam على الجهاز (العادي و Flatpak)، بلا تكرار."""
    h = os.path.expanduser("~")
    out, seen = [], set()
    for c in (os.path.join(h, ".steam", "root"), os.path.join(h, ".steam", "steam"),
              os.path.join(h, ".local", "share", "Steam"),
              os.path.join(h, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam")):
        r = os.path.realpath(c)
        if os.path.isdir(c) and r not in seen:
            seen.add(r)
            out.append(c)
    return out


def _steam_libraries(root):
    """مكتبات Steam: المجلد الرئيسي + ما في libraryfolders.vdf (مثل بطاقة SD في ستيم دك)."""
    libs = [root]
    try:
        with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            libs += re.findall(r'"path"\s+"([^"]+)"', f.read())
    except OSError:
        pass
    return libs


def _proton_rank(pv):
    """الترتيب: نسخ Steam المرقّمة (الأحدث أولاً = الافتراضية)، ثم Experimental وغيرها، ثم المثبتة يدوياً."""
    nums = tuple(-int(x) for x in re.findall(r"\d+", pv["name"])[:3])
    numbered = bool(re.match(r"(?i)proton \d", pv["name"]))
    return (0 if pv["kind"] == "steam" and numbered else 1 if pv["kind"] == "steam" else 2, nums, pv["name"].lower())


def find_protons():
    """نسخ Proton المثبتة: [{name, path (ملف proton), kind: steam|custom, sd}] — الافتراضية أولاً."""
    if not sys.platform.startswith("linux"):
        return []
    found, seen = [], set()

    def add(d, kind):
        sc = os.path.join(d, "proton")
        rp = os.path.realpath(sc)
        if os.path.isfile(sc) and rp not in seen:
            seen.add(rp)
            found.append({"name": os.path.basename(d.rstrip("/")), "path": sc, "kind": kind,
                          "sd": os.path.realpath(d).startswith(("/run/media/", "/media/"))})

    def scan(base, kind, prefix=""):
        try:
            names = sorted(os.listdir(base))
        except OSError:
            return
        for n in names:
            if n.lower().startswith(prefix):
                add(os.path.join(base, n), kind)
    for root in _steam_roots():
        for lib in _steam_libraries(root):
            scan(os.path.join(lib, "steamapps", "common"), "steam", "proton")
        scan(os.path.join(root, "compatibilitytools.d"), "custom")
    for base in ("/usr/share/steam/compatibilitytools.d", "/usr/local/share/steam/compatibilitytools.d"):
        scan(base, "custom")
    found.sort(key=_proton_rank)
    return found


def proton_find(name=None):
    """النسخة المختارة بالاسم، أو الافتراضية (أحدث نسخة مستقرة) إن لم تُحدد أو حُذفت."""
    ps = find_protons()
    return next((x for x in ps if x["name"] == name), None) or (ps[0] if ps else None)


def runner_name(k, entry=None, c=None):
    """اسم التطبيق للعرض؛ Proton باسم نسخته (مثل «Proton 9.0»)."""
    if k == "proton":
        pv = proton_find((entry or {}).get("proton") or (c or {}).get("win_proton"))
        if pv:
            return pv["name"]
    return dict(WIN_RUNNERS).get(k, k or "").split(" (")[0]


def _vdf_value(path, key):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            m = re.search(r'"%s"\s+"([^"]*)"' % re.escape(key), f.read())
        return m.group(1) if m else None
    except OSError:
        return None


def proton_command(tool, exe):
    """أمر تشغيل Proton كما يفعل Steam: نسخ Proton الحديثة تعمل داخل «Steam Linux Runtime» (sniper) الذي
    يطلبه toolmanifest.vdf. تشغيل proton مباشرة بدونه يفتح Wine بلا اللعبة (تقرير ستيم دك، Proton 11).
    يعيد (الأمر، مجلدات الأدوات لـ STEAM_COMPAT_TOOL_PATHS)."""
    pdir = os.path.dirname(tool)
    need = _vdf_value(os.path.join(pdir, "toolmanifest.vdf"), "require_tool_appid")
    if need:
        for root in _steam_roots():
            for lib in _steam_libraries(root):
                inst = _vdf_value(os.path.join(lib, "steamapps", "appmanifest_%s.acf" % need), "installdir")
                rt = os.path.join(lib, "steamapps", "common", inst) if inst else ""
                entry = os.path.join(rt, "_v2-entry-point")
                if inst and os.path.isfile(entry):
                    return ([entry, "--verb=waitforexitandrun", "--", tool, "waitforexitandrun", exe],
                            [pdir, rt])
    return [tool, "run", exe], [pdir]  # Proton قديم لا يطلب بيئة تشغيل، أو البيئة غير مثبتة


def proton_game_prefix(root):
    """مجلد Proton خاص بكل لعبة (حفظها وإعداداتها) في ~/.game_arabizer/proton/."""
    import hashlib
    key = os.path.abspath(root)
    slug = re.sub(r"[^\w.-]+", "_", os.path.basename(key.rstrip("/")))[:40] or "game"
    d = os.path.join(CACHE_DIR, "proton", "%s-%s" % (slug, hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]))
    os.makedirs(d, exist_ok=True)
    return d


def proton_env(tool, exe, root, env):
    """(أمر تشغيل exe داخل بيئة اللعبة، متغيراته)."""
    for k_ in ("PYTHONHOME", "PYTHONPATH"):  # بايثون البرنامج المرفق لا يخص سكربت proton
        env.pop(k_, None)
    env["STEAM_COMPAT_DATA_PATH"] = proton_game_prefix(root)
    env["STEAM_COMPAT_INSTALL_PATH"] = root
    env.setdefault("STEAM_COMPAT_CLIENT_INSTALL_PATH", (_steam_roots() or [os.path.expanduser("~/.steam/root")])[0])
    cmd, tools = proton_command(tool, exe)
    env["STEAM_COMPAT_TOOL_PATHS"] = ":".join(tools)
    for k_ in ("SteamAppId", "SteamGameId", "STEAM_COMPAT_APP_ID"):  # لعبة من خارج Steam
        env.setdefault(k_, "0")
    return cmd, env


def proton_ready(tool, root):
    """قبل أول تشغيل، أو قبل أن تكتب المزامنة حفظاً: لعبة عادت ولها حفظ محفوظ يرجع الآن."""
    d = proton_game_prefix(root)

    def run(what):
        cmd, env = proton_env(tool, what, root, os.environ.copy())
        _run(cmd, 600, env)
        for sub in ("files", "dist"):  # السجل يُكتب حين يُغلق خادم Wine
            ws = os.path.join(os.path.dirname(tool), sub, "bin", "wineserver")
            if os.path.isfile(ws):
                _run([ws, "-w"], 120, dict(env, WINEPREFIX=os.path.join(d, "pfx")))
                break
    return proton_seed_prefix(d, run)


def _crossover_bottle(cx_wine):
    """يجهّز قنينة CrossOver خاصة بالبرنامج (مرة واحدة)."""
    import subprocess
    dirs = [os.path.expanduser("~/Library/Application Support/CrossOver/Bottles"), os.path.expanduser("~/.cxoffice")]
    if any(os.path.isdir(os.path.join(d, CX_BOTTLE)) for d in dirs):
        return CX_BOTTLE
    cxb = os.path.join(os.path.dirname(cx_wine), "cxbottle")
    if os.path.isfile(cxb):
        for tmpl in ("win10_64", "win10", "win7_64"):
            try:
                r = subprocess.run([cxb, "--create", "--bottle", CX_BOTTLE, "--template", tmpl],
                                   capture_output=True, timeout=300)
                if r.returncode == 0:
                    return CX_BOTTLE
            except Exception:  # noqa
                break
    return None  # نستخدم القنينة الافتراضية


# ---------------- Wine: اكتشاف وتثبيت وإصلاح (ماك ولينكس) ----------------
WINE_TAG = "11.18"
# Gcenx غيّر أسماء الملفات في 2026-11-30 (osx64 ← macos-x64): الاسم القديم يعيد 404 فتعطل تنزيل Wine
WINE_URL = "https://github.com/Gcenx/macOS_Wine_builds/releases/download/%s/wine-staging-%s-macos-x64.tar.xz" % (WINE_TAG, WINE_TAG)
# نسخة Wine ثانية لألعاب 32 بت التي ينهار Wine Staging معها مرة بعد مرة (Imouto! Life على 11.18): wine-devel الأحدث،
# بلا رقع Staging، في مجلد البرنامج (لا في ~/Applications كي لا تصير Wine الأساسي)
WINE_ALT_TAG = "11.23"
WINE_ALT_URL = "https://github.com/Gcenx/macOS_Wine_builds/releases/download/%s/wine-devel-%s-macos-x64.tar.xz" % (
    WINE_ALT_TAG, WINE_ALT_TAG)
NEED_WINE_ALT = "NEED_WINE_ALT"
GST_PKG_URL = "https://gstreamer.freedesktop.org/data/pkg/osx/1.28.5/gstreamer-1.0-1.28.5-universal.pkg"


def find_wine_alt():
    """wine من النسخة الثانية في مجلد البرنامج، أو None."""
    return _find_wine_in(os.path.join(CACHE_DIR, "wine-alt"))


def _find_wine_in(base):
    """wine داخل تطبيق Wine (‎.app‎) في مجلد، أو None."""
    try:
        apps = sorted(n for n in os.listdir(base) if n.endswith(".app"))
    except OSError:
        return None
    for n in apps:
        for b in ("wine", "wine64"):
            w = os.path.join(base, n, "Contents", "Resources", "wine", "bin", b)
            if os.path.isfile(w):
                return w
    return None


def builtin_wine_for(entry, wine):
    """Wine الذي يشغّل اللعبة في المشغّل المدمج: الثانية إن انتقلت إليها اللعبة (None إن احتاجت تنزيلاً)."""
    if not (entry or {}).get("wine_alt"):
        return wine
    return find_wine_alt()


def install_wine_alt(progress=None, step=print):
    """ينزّل نسخة Wine الثانية (حوالي 215 ميغابايت، مرة واحدة) إلى مجلد البرنامج ويزيل حظر macOS عنها."""
    step("⏳ تنزيل نسخة Wine ثانية (wine-devel %s، حوالي 215 ميغابايت)..." % WINE_ALT_TAG)
    _install_wine_build([WINE_ALT_URL], os.path.join(CACHE_DIR, "wine-alt"), "نسخة Wine الثانية", progress, step)


def _install_wine_build(urls, dest, title, progress=None, step=print):
    """ينزّل تطبيق Wine من Gcenx (أول رابط يعمل: أسماء الملفات تغيرت osx64 ← macos-x64) إلى dest ويزيل حظر macOS."""
    arc, last = None, None
    for u in urls:
        try:
            arc = download(u, os.path.join(CACHE_DIR, "downloads", os.path.basename(u)), progress)
            break
        except Exception as ex:  # noqa — الرابط التالي
            last = ex
    if not arc:
        raise RuntimeError("تعذر تنزيل %s: %s" % (title, last))
    os.makedirs(dest, exist_ok=True)
    step("⏳ فك الضغط...")
    safe_extract(arc, dest)
    try:
        os.remove(arc)
    except OSError:
        pass
    for n in os.listdir(dest):
        if n.endswith(".app"):
            _run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", os.path.join(dest, n)], 120)
    if not _find_wine_in(dest):
        raise RuntimeError("لم يكتمل تثبيت %s" % title)


def wine_prefix():
    return os.path.join(CACHE_DIR, "wineprefix")


def find_wine():
    """يعيد (مسار wine، مسار تطبيق .app أو None)."""
    import shutil
    if sys.platform == "darwin":
        for base in ("/Applications", os.path.expanduser("~/Applications")):
            try:
                apps = sorted(n for n in os.listdir(base) if n.lower().startswith("wine") and n.endswith(".app"))
            except OSError:
                apps = []
            # نفضّل Staging ثم Stable ثم Devel
            apps.sort(key=lambda n: (0 if "staging" in n.lower() else 1 if "stable" in n.lower() else 2))
            for n in apps:
                for b in ("wine", "wine64"):
                    w = os.path.join(base, n, "Contents", "Resources", "wine", "bin", b)
                    if os.path.isfile(w):
                        return w, os.path.join(base, n)
    for w in (shutil.which("wine"), shutil.which("wine64"), "/opt/homebrew/bin/wine", "/usr/local/bin/wine"):
        if w and os.path.isfile(w):
            return w, None
    return None, None


def _run(cmd, timeout=60, env=None):
    """ينفّذ أمراً ويعيد (رمزه، مخرجاته). المهلة مضمونة: subprocess.run ينتظر بعد القتل بلا حد، وعملية Wine عالقة لا تموت
    (جهاز المستخدم 2026-12-29: إغلاق ستيم العالق لم يعد أبداً)."""
    import subprocess
    try:
        pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, creationflags=_NOWIN)
    except OSError as e:
        return -1, "%s" % e
    try:
        out, err = pr.communicate(timeout=timeout)
        return pr.returncode, (out + err).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        pr.kill()
        threading.Thread(target=pr.wait, daemon=True).start()
        return -9, "timeout"


def _admin_sh(cmd):
    """ينفّذ أمراً بصلاحيات المدير على ماك (يظهر طلب كلمة المرور من النظام)."""
    esc = cmd.replace("\\", "\\\\").replace('"', '\\"')
    return _run(["/usr/bin/osascript", "-e", 'do shell script "%s" with administrator privileges' % esc], timeout=1800)


def _wine_env():
    env = os.environ.copy()
    env["WINEPREFIX"] = wine_prefix()
    env.setdefault("WINEDEBUG", "-all")
    return env


def wine_doctor(step=print, log=print, install_wine=True, install_gst=False, progress=None):
    """يفحص Wine ويصلحه خطوة بخطوة. يعيد قائمة (الخطوة، ناجح؟، التفاصيل)."""
    import platform
    rep = []
    mac = sys.platform == "darwin"

    def add(name, ok, detail=""):
        rep.append((name, ok, detail))
        step("%s %s%s" % ("✔" if ok else "✘", name, (" — " + detail) if detail else ""))
        log("[%s] %s: %s" % ("OK" if ok else "FAIL", name, detail))
    # 1) Rosetta 2
    if mac and platform.machine() == "arm64":
        ok = _run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], 20)[0] == 0
        if not ok:
            step("⏳ تثبيت Rosetta 2 (سيطلب النظام كلمة المرور)...")
            _admin_sh("/usr/sbin/softwareupdate --install-rosetta --agree-to-license")
            ok = _run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], 20)[0] == 0
        add("Rosetta 2", ok, "مثبت" if ok else "تعذر التثبيت — ثبّته من: softwareupdate --install-rosetta")
        if not ok:
            return rep
    # 2) Wine موجود؟
    wine, app = find_wine()
    if not wine and mac and install_wine:
        step("⏳ تنزيل Wine Staging %s (حوالي 200 ميغابايت)..." % WINE_TAG)
        arc = download(WINE_URL, os.path.join(CACHE_DIR, "downloads", os.path.basename(WINE_URL)), progress)
        dest = os.path.expanduser("~/Applications")
        os.makedirs(dest, exist_ok=True)
        step("⏳ فك الضغط إلى %s ..." % dest)
        safe_extract(arc, dest)
        try:
            os.remove(arc)
        except OSError:
            pass
        wine, app = find_wine()
    if not wine:
        add("Wine", False, "غير مثبت" + ("" if mac else " — ثبّته من مدير الحزم في توزيعتك (مثلاً: sudo apt install wine)"))
        return rep
    add("Wine", True, (os.path.basename(app) if app else wine))
    # 3) حجر macOS (quarantine)
    if mac and app:
        q = _run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], 10)[0] == 0
        if q:
            step("⏳ إزالة حظر macOS عن Wine...")
            rc, _ = _run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", app], 120)
            if rc != 0 or _run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], 10)[0] == 0:
                _admin_sh("/usr/bin/xattr -dr com.apple.quarantine '%s'" % app.replace("'", "'\\''"))
            q = _run(["/usr/bin/xattr", "-p", "com.apple.quarantine", app], 10)[0] == 0
        add("حظر macOS (Gatekeeper)", not q, "أزيل" if not q else "تعذرت الإزالة")
    # 4) هل يعمل Wine؟
    rc, out = _run([wine, "--version"], 60)
    ok = rc == 0 and "wine" in out.lower()
    hint = ""
    if not ok:
        low = out.lower()
        hint = ("يحتاج Rosetta 2" if "bad cpu" in low or "errno 86" in low else
                "محظور من macOS — افتح إعدادات النظام ← الخصوصية والأمان ← «فتح على أي حال»" if "killed" in low or rc == -9 else out.strip()[-200:])
    add("تشغيل Wine", ok, out.strip().splitlines()[0] if ok and out.strip() else hint)
    if not ok:
        return rep
    # 5) GStreamer (ماك)
    if mac:
        has = os.path.isdir("/Library/Frameworks/GStreamer.framework")
        if not has and install_gst:
            step("⏳ تنزيل GStreamer (للفيديو والصوت في الألعاب)...")
            pkg = download(GST_PKG_URL, os.path.join(CACHE_DIR, "downloads", os.path.basename(GST_PKG_URL)), progress)
            step("⏳ تثبيت GStreamer (سيطلب النظام كلمة المرور)...")
            _admin_sh("/usr/sbin/installer -pkg '%s' -target /" % pkg)
            has = os.path.isdir("/Library/Frameworks/GStreamer.framework")
        add("GStreamer", has, "مثبت" if has else "غير مثبت (بعض الألعاب لن تعرض الفيديو أو تتعطل)")
    # 6) تجهيز بيئة الألعاب
    step("⏳ تجهيز بيئة Wine للألعاب (أول مرة قد تأخذ دقيقة أو دقيقتين)...")
    env = _wine_env()
    os.makedirs(os.path.dirname(wine_prefix()), exist_ok=True)
    rc, out = _run([wine, "wineboot", "--init"], 600, env)
    ready = os.path.exists(os.path.join(wine_prefix(), "system.reg"))
    add("بيئة الألعاب", ready, wine_prefix() if ready else out.strip()[-200:])
    if not ready:
        return rep
    # 7) اختبار فعلي
    rc, out = _run([wine, "cmd", "/c", "echo", "ARABIZER_OK"], 180, env)
    add("اختبار تشغيل برنامج Windows", "ARABIZER_OK" in out, "" if "ARABIZER_OK" in out else out.strip()[-200:])
    return rep


def wine_needs_gst():
    return sys.platform == "darwin" and not os.path.isdir("/Library/Frameworks/GStreamer.framework")


# ---------------- المشغّل المدمج (ماك): Wine + DXVK-macOS، بلا GameHub ولا CrossOver ----------------
# DXVK-macOS يحوّل DirectX 10/11 إلى Vulkan، وMoltenVK (مضمّن في Wine من Gcenx) يحوّله إلى Metal.
# DirectX 9 والألعاب ثنائية الأبعاد: رسم Wine الداخلي يكفيها. DirectX 12 غير مدعوم (يحتاج D3DMetal من Apple).
DXVK_TAG = "v1.10.3-20230507"
DXVK_NAME = "dxvk-macOS-async-%s" % DXVK_TAG
DXVK_URL = "https://github.com/Gcenx/DXVK-macOS/releases/download/%s/%s.tar.gz" % (DXVK_TAG, DXVK_NAME)
DXVK_SHA256 = "f67d99d0a8eeedd7d406b283a3df9f939b5965acb00efcb33d0c6235c195a516"
DXVK_DLLS = ("dxgi", "d3d11", "d3d10core")  # d3d9 يبقى من Wine: DXVK فوق MoltenVK ضعيف معه
NEED_BUILTIN = "NEED_BUILTIN"


def dxvk_dir():
    return os.path.join(CACHE_DIR, "dxvk", DXVK_NAME)


def builtin_ready():
    """(wine، مجلد DXVK) إن كان المشغّل المدمج جاهزاً، وإلا None."""
    wine, _app = find_wine()
    d = dxvk_dir()
    if wine and all(os.path.isfile(os.path.join(d, a, n + ".dll")) for a in ("x64", "x32") for n in DXVK_DLLS):
        return wine, d
    return None


def install_dxvk(progress=None, step=print):
    """يحمّل DXVK-macOS (7 ميغابايت، مرة واحدة) ويتحقق من بصمته."""
    import hashlib
    import shutil
    step("⏳ تنزيل DXVK-macOS (طبقة رسم DirectX 10/11، حوالي 7 ميغابايت)...")
    arc = download(DXVK_URL, os.path.join(CACHE_DIR, "downloads", DXVK_NAME + ".tar.gz"), progress)
    h = hashlib.sha256()
    with open(arc, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    if h.hexdigest() != DXVK_SHA256:
        os.remove(arc)
        raise RuntimeError("ملف DXVK المنزّل لا يطابق النسخة الرسمية؛ لم يُستخدم")
    base = os.path.dirname(dxvk_dir())
    shutil.rmtree(dxvk_dir(), ignore_errors=True)
    os.makedirs(base, exist_ok=True)
    safe_extract(arc, base)
    try:
        os.remove(arc)
    except OSError:
        pass
    if not all(os.path.isfile(os.path.join(dxvk_dir(), a, n + ".dll")) for a in ("x64", "x32") for n in DXVK_DLLS):
        raise RuntimeError("لم أجد ملفات DXVK بعد فك الضغط")
    tool_updated("dxvk")


def install_builtin(progress=None, step=print):
    """يجهّز المشغّل المدمج: Wine (من «فحص Wine») ثم DXVK-macOS."""
    rep = wine_doctor(step, lambda m: None, install_wine=True, install_gst=False, progress=progress)
    bad = [r for r in rep if not r[1] and r[0] != "GStreamer"]
    if bad or not rep:
        raise RuntimeError("تعذر تجهيز Wine: %s" % ("، ".join("%s (%s)" % (r[0], r[2]) for r in bad) or "لم يكتمل الفحص"))
    if not builtin_ready():
        install_dxvk(progress, step)
    if not builtin_ready():
        raise RuntimeError("المشغّل المدمج لم يكتمل")


def game_engine_exes(root, exe):
    """ملفات تشغيل المحرك حين يكون exe مشغّلاً صغيراً فقط: Unreal يضع اللعبة في ‎<اسم>/Binaries/Win64‎ وملف الجذر
    يشغّلها (DRAGON QUEST III: الجذر 300 ك.ب بلا DirectX، والمحرك 89 م.ب). غير ذلك: قائمة فارغة."""
    out = []
    for d in (_ue_bin_dirs(root) if root and os.path.isdir(root) else []):
        try:
            out += [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.lower().endswith(".exe")]
        except OSError:
            pass
    return [f for f in out if os.path.abspath(f) != os.path.abspath(exe or "")]


def game_process_names(root, exe):
    """أسماء عمليات اللعبة في Wine (المشغّل ثم ملفات المحرك) بلا تكرار: إعداد لكل لعبة في السجل يُكتب بها كلها."""
    names = []
    for f in [exe] + game_engine_exes(root, exe):
        n = os.path.basename(f or "")
        if n and n.lower() not in [x.lower() for x in names]:
            names.append(n)
    return names


def game_dx_api(root, exe):
    """إصدار DirectX الذي تستخدمه اللعبة («12» أو «11» أو «9» أو «»)، من أسماء المكتبات داخل exe وملفات dll بجانبه،
    وداخل ملف المحرك وما بجانبه حين يكون exe مشغّلاً (game_engine_exes)."""
    engine = game_engine_exes(root, exe)
    files = [exe] + engine
    for d in [os.path.dirname(exe), root or ""] + sorted({os.path.dirname(f) for f in engine}):
        try:
            files += [os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".dll")]
        except OSError:
            pass
    seen = set()
    for f in files[:40]:
        try:
            if os.path.getsize(f) > 200 * 1024 * 1024:
                continue
            with open(f, "rb") as fh:
                data = fh.read().lower()
        except OSError:
            continue
        for v in (b"d3d12.dll", b"d3d11.dll", b"d3d10.dll", b"d3d9.dll"):
            if v in data:
                seen.add(v)
    if b"d3d11.dll" in seen or b"d3d10.dll" in seen:
        return "11"  # Unity وUnreal تحمل اسم d3d12 أيضاً لكنها تعمل بـ DX11 افتراضياً
    if b"d3d12.dll" in seen:
        return "12"
    return "9" if b"d3d9.dll" in seen else ""


def builtin_game_prefix(root):
    """بيئة Wine خاصة بكل لعبة (حفظها وإعداداتها) في ~/.game_arabizer/wine-games/."""
    import hashlib
    key = os.path.abspath(root)
    slug = re.sub(r"[^\w.-]+", "_", os.path.basename(key.rstrip("/")))[:40] or "game"
    return os.path.join(CACHE_DIR, "wine-games", "%s-%s" % (slug, hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]))


WINE_FONTS_MAC = "/System/Library/Fonts/Supplemental"
WINE_FONTS = ("Arial.ttf", "Arial Bold.ttf", "Tahoma.ttf")


def wine_font_copies(prefix):
    """[(خط الماك، مكانه في بيئة Wine)]: مجلد Fonts في بيئة Wine فارغ، وألعاب Unity تقرأ خطوط «النظام» منه مباشرة، فلا
    تجد Arial ولا أي خط فيه عربي (Jessika's Curse: «Available fonts:» فارغة ← مربعات). ننسخ خطوط الجهاز نفسه."""
    if sys.platform != "darwin":
        return []
    fonts = os.path.join(prefix, "drive_c", "windows", "Fonts")
    names = {"Arial.ttf": "arial.ttf", "Arial Bold.ttf": "arialbd.ttf", "Tahoma.ttf": "tahoma.ttf"}
    return [(os.path.join(WINE_FONTS_MAC, n), os.path.join(fonts, names[n])) for n in WINE_FONTS
            if os.path.isfile(os.path.join(WINE_FONTS_MAC, n))]


def wine_copy_fonts(prefix):
    """نسخ خطوط الجهاز لبيئة Wine موجودة (خطأ النسخ لا يمنع تشغيل اللعبة)."""
    import shutil
    if not os.path.isdir(os.path.join(prefix, "drive_c", "windows")):
        return
    for src, dst in wine_font_copies(prefix):
        try:
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
        except OSError:
            pass


def wine_version(wine):
    """إصدار Wine من تطبيقه على الماك (Info.plist بجانب Resources/wine/bin/wine)، أو "" إن لم يُعرف."""
    import plistlib
    d = os.path.dirname(os.path.abspath(wine or ""))
    for _ in range(5):
        pl = os.path.join(d, "Info.plist")
        if os.path.basename(d) == "Contents" and os.path.isfile(pl):
            try:
                with open(pl, "rb") as fh:
                    return str(plistlib.load(fh).get("CFBundleShortVersionString") or "")
            except Exception:  # noqa
                return ""
        d = os.path.dirname(d)
    return ""


def wine_wow64_flake(log_text):
    """انهيار WoW64 العشوائي في Wine (برنامج 32 بت على الماك): نفس الملفات تعمل مرة وتنهار مرة في أول لحظة.
    تقارير Wine تربط هذه الرسالة بوضع wow64 الجديد؛ إعادة التشغيل تكفي غالباً."""
    t = log_text or ""
    # وWine 11.18 على الماك ينهار أحياناً داخل كوده هو في أول لحظة («wine: Unhandled page fault» بعناوين مختلفة كل
    # مرة). انهيار حقيقي من بيانات اللعبة يتكرر بعد المحاولتين فتظهر رسالته كالعادة.
    return "Exception frame is not in stack limits" in t or bool(re.search(r"(?m)^wine: Unhandled (page fault|exception)", t))


def wine_no_debugger(env):
    """بعد الانهيار يفتح Wine أداة تتبّع الأخطاء (winedbg) فتبقى العملية حيّة بلا نافذة، فيظن البرنامج أن اللعبة
    تعمل ولا يعيد تشغيلها (Imouto! Life). نعطّلها لتُغلق اللعبة المنهارة فوراً."""
    cur = env.get("WINEDLLOVERRIDES", "")
    if "winedbg" not in cur:
        env["WINEDLLOVERRIDES"] = ";".join(x for x in (cur, "winedbg.exe=d") if x)
    return env


def builtin_command(wine, dxvk, exe, prefix, dx, copy_dlls=None, args="", more=()):
    """أمر sh: يجهّز البيئة أول مرة، ينسخ مكتبات الرسوميات إليها (copy_dlls من launch_env؛ بلاها DXVK لـ
    DirectX 10/11 كما كان)، ثم يشغّل اللعبة بوسائطها. لا يُكتب شيء في مجلد اللعبة."""
    q = lambda s: "'" + s.replace("'", "'\\''") + "'"  # noqa: E731
    lines = ["set -e", "if [ ! -f %s ]; then %s wineboot -i; %s/wineserver -w || true; fi"
             % (q(os.path.join(prefix, "system.reg")), q(wine), q(os.path.dirname(wine)))]
    for src, dst in wine_font_copies(prefix):  # بعد تجهيز البيئة أول مرة
        lines.append("[ -f %s ] || { mkdir -p %s && cp %s %s; } || true" % (q(dst), q(os.path.dirname(dst)), q(src), q(dst)))
    if copy_dlls is None:
        copy_dlls = [(os.path.join(dxvk, arch, n + ".dll"), sub) for arch, sub in (("x64", "system32"), ("x32", "syswow64"))
                     for n in DXVK_DLLS] if dx == "11" else []
    win = os.path.join(prefix, "drive_c", "windows")
    for src, sub in copy_dlls:
        lines.append("[ -d %s ] && cp -f %s %s/" % (q(os.path.join(win, sub)), q(src), q(os.path.join(win, sub))) + " || true")
    import shlex
    lines.append("exec %s %s" % (q(wine), " ".join([q(exe)] + [q(a) for a in shlex.split(args or "") + list(more)])))
    return ["/bin/sh", "-c", "\n".join(lines)]


def fna_keyboard_env(env):
    """ألعاب FNA تقرأ الحرف حسب لغة الكيبورد، فلا تستجيب أزرارها والتخطيط عربي (Amazing Princess Sarah على الماك).
    بهذا المتغير تقرأ مكان الزر. لا يقرؤه غير FNA."""
    env.setdefault("FNA_KEYBOARD_USE_SCANCODES", "1")
    return env


def run_windows_exe(exe, kind, tool, root=None, more=(), at=None, store_env=None):
    """يشغّل ملف exe عبر أداة التوافق. يعيد Popen (أو None إن تعذّر تتبّع العملية).
    more: وسائط فيها دخول اللاعب إلى متجره: تصل اللعبة ولا تُكتب في السجل (يذهب مع «تقرير مشكلة»).
    at: مجلد العمل إن لم يكن مجلد الملف. store_env: متغيرات بيئة من المتجر."""
    more = list(more)
    import subprocess
    try:
        if wolf_wine_softmode(root or os.path.dirname(exe)):
            print("WOLF: SoftModeFlag=1 (الرسم بلا بطاقة الرسوميات في Wine)")
    except Exception as ex:  # noqa
        print("WOLF softmode:", ex)
    env = fna_keyboard_env(os.environ.copy())
    env.update(store_env or {})
    overrides = []
    if root and os.path.exists(os.path.join(root, "winhttp.dll")):
        overrides.append("winhttp=n,b")  # ليعمل BepInEx / XUnity (تعريب Unity)
    if root and ue4ss_present(root):
        overrides.append("dwmapi=n,b")  # ليعمل UE4SS (ترجمة Unreal أثناء اللعب)
    if wolf_live_roots(os.path.dirname(exe)):
        overrides.append("winmm=n,b")  # ترجمة WOLF أثناء اللعب
    if overrides:
        env["WINEDLLOVERRIDES"] = ";".join(overrides + ([env["WINEDLLOVERRIDES"]] if env.get("WINEDLLOVERRIDES") else []))
    cwd = os.path.dirname(exe)
    at = at or cwd
    if kind in ("gamehub", "custom"):
        cmd = ["open", "-a", tool, "--env", "FNA_KEYBOARD_USE_SCANCODES=" + env["FNA_KEYBOARD_USE_SCANCODES"]]
        if env.get("WINEDLLOVERRIDES"):
            cmd += ["--env", "WINEDLLOVERRIDES=" + env["WINEDLLOVERRIDES"]]
        for k_, v_ in (store_env or {}).items():
            cmd += ["--env", "%s=%s" % (k_, v_)]
        subprocess.Popen(cmd + [exe])
        return None
    if kind == "proton":  # من خارج Steam: مجلد Proton خاص باللعبة، والإضافات عبر WINEDLLOVERRIDES أعلاه
        logp = os.path.join(CACHE_DIR, "logs", "proton_%s.log" % re.sub(r"\W+", "_", os.path.basename(root or cwd))[:60])
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        proton_ready(tool, root or cwd)
        cmd, env = proton_env(tool, exe, root or cwd, env)
        if root:
            save_owner_set(env["STEAM_COMPAT_DATA_PATH"], lib_game_of(root))
        lf = open(logp, "w", encoding="utf-8", errors="replace")
        lf.write("$ %s\n" % " ".join(cmd))
        lf.flush()
        p = subprocess.Popen(cmd + more, cwd=at, env=env, stdout=lf, stderr=subprocess.STDOUT)
        p.arabizer_log = logp
        return p
    if kind == "builtin":
        ready = builtin_ready()
        if not ready:
            raise RuntimeError("المشغّل المدمج غير مجهّز")
        wine, dxvk = ready
        wine = builtin_wine_for(lib_get(root) if root else None, wine) or wine
        dx = game_dx_api(root or cwd, exe)
        prefix = builtin_game_prefix(root or cwd)
        os.makedirs(os.path.dirname(prefix), exist_ok=True)
        try:  # لعبة جديدة تبدأ من البيئة الأساسية الجاهزة (wine_base.py) بدل بيئة فارغة
            wine_seed_prefix(prefix, wine)
        except SaveError:
            raise
        except Exception as ex:  # noqa
            print("wine base seed:", ex)
        if root:
            os.makedirs(prefix, exist_ok=True)
            save_owner_set(prefix, lib_game_of(root))
        env["WINEPREFIX"] = prefix
        prof = launch_profile(lib_get(root) if root else None)
        stack = graphics_pick(prof, dx)
        sd = graphics_ready(stack)
        if sd is None:  # الطريقة المختارة غير جاهزة (فشل تنزيلها): مكتبات Wine نفسه
            stack, sd = "wined3d", ""
        if stack == "d3dmetal":  # Wine الخاص بـ Game Porting Toolkit يحمّل D3DMetal بنفسه
            wine = os.path.join(sd, "wine", "bin", "wine")
        stack = graphics_prepare_safe(stack, wine)
        sd = graphics_ready(stack) if stack != "d3dmetal" else sd
        env, _added, copies = launch_env(prof, env, dx, sd, stack, wine)
        # +loaddll: سطر لكل مكتبة تحمّلها اللعبة (native أم builtin). تقرير NTR Isekai: سجل BepInEx لم يتغير منذ
        # أول تشغيل رغم winhttp=n,b — هذا السطر يقول هل حُمّل winhttp.dll الخاص بالإضافة أصلاً
        env.setdefault("WINEDEBUG", "err+all,fixme-all" + (",+loaddll" if overrides else ""))
        env.setdefault("MVK_CONFIG_LOG_LEVEL", "1")  # MoltenVK: أخطاء فقط (تحذيراته آلاف الأسطر تغرق سجل اللعبة)
        logp = os.path.join(CACHE_DIR, "logs", "builtin_%s.log" % re.sub(r"\W+", "_", os.path.basename(root or cwd))[:60])
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        cmd = builtin_command(wine, dxvk, exe, prefix, dx, copies, prof.get("args") or "")
        lf = open(logp, "w", encoding="utf-8", errors="replace")
        lf.write("Wine: %s | DirectX: %s | الرسوميات: %s %s | WINEDLLOVERRIDES=%s | WINEDEBUG=%s\n$ %s\n" % (
            wine_version(wine) or "?", dx or "?", stack, GRAPHICS_STACKS[stack]["ver"], env.get("WINEDLLOVERRIDES", ""),
            env.get("WINEDEBUG", ""), cmd[-1]))
        lf.flush()
        if more:
            cmd = builtin_command(wine, dxvk, exe, prefix, dx, copies, prof.get("args") or "", more)
        p = subprocess.Popen(cmd, cwd=at, env=env, stdout=lf, stderr=subprocess.STDOUT)
        p.arabizer_log = logp
        p.arabizer_graphics = stack  # لسلسلة البدائل (src/launch/fallback.py)
        return p
    if kind in ("wine", "crossover"):
        logp =os.path.join(CACHE_DIR, "logs", "wine_%s.log" % re.sub(r"\W+", "_", os.path.basename(root or cwd))[:60])
        os.makedirs(os.path.dirname(logp), exist_ok=True)
        lf = open(logp, "w", encoding="utf-8", errors="replace")
        lf.write("$ %s %s\n" % (tool, exe))
        lf.flush()
        if kind == "wine":
            env.setdefault("WINEPREFIX", wine_prefix())
            wine_kill_stale(tool)
            wine_copy_fonts(env["WINEPREFIX"])
            env.setdefault("WINEDEBUG", "err+all,fixme-all" + (",+loaddll" if overrides else ""))
            p = subprocess.Popen([tool, exe] + more, cwd=at, env=env, stdout=lf, stderr=subprocess.STDOUT)
        else:
            b = _crossover_bottle(tool)
            p = subprocess.Popen([tool] + (["--bottle", b] if b else []) + ["--cx-app", exe] + more, cwd=at, env=env,
                                 stdout=lf, stderr=subprocess.STDOUT)
        p.arabizer_log = logp
        return p
    raise RuntimeError("أداة غير معروفة")


# ---------------- تشغيل ألعاب RPG Maker MV/MZ أصلياً عبر NW.js (بدون Wine) ----------------
NWJS_VER = "0.120.0"
NWJS_FALLBACK = "0.119.2"


def _nw_arch():
    import platform
    m = platform.machine().lower()
    if sys.platform == "darwin":
        try:  # حتى لو كان Python يعمل تحت Rosetta نختار نسخة المعالج الحقيقي
            import subprocess
            if subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True,
                              timeout=5).stdout.strip() == b"1":
                return "osx-arm64"
        except Exception:  # noqa
            pass
        return "osx-arm64" if m in ("arm64", "aarch64") else "osx-x64"
    return "linux-arm64" if m in ("arm64", "aarch64") else "linux-x64"


def nwjs_url(ver=NWJS_VER):
    a = _nw_arch()
    ext = "zip" if a.startswith("osx") else "tar.gz"
    return "https://dl.nwjs.io/v%s/nwjs-v%s-%s.%s" % (ver, ver, a, ext)


def _nwjs_home():
    return os.path.join(CACHE_DIR, "nwjs")


def find_nwjs():
    """مسار ملف تشغيل NW.js المحمّل، أو None."""
    base = _nwjs_home()
    if not os.path.isdir(base):
        return None
    for d in sorted((n for n in os.listdir(base) if not n.endswith(".tmp")),
                    key=lambda n: [int(x) for x in re.findall(r"\d+", n)[:3]], reverse=True):  # 0.120 أحدث من 0.99
        for sub, _dirs, files in os.walk(os.path.join(base, d)):
            if sys.platform == "darwin":
                if sub.endswith(os.path.join("nwjs.app", "Contents", "MacOS")) and "nwjs" in files:
                    return os.path.join(sub, "nwjs")
            elif "nw" in files and os.access(os.path.join(sub, "nw"), os.X_OK):
                return os.path.join(sub, "nw")
            if sub.count(os.sep) - base.count(os.sep) > 5:
                break
    return None


def install_nwjs(progress=None, step=print):
    """يحمّل NW.js الرسمي (مرة واحدة، حوالي 100 ميغابايت)."""
    import subprocess
    err = None
    vers = []
    try:  # أحدث نسخة مستقرة رسمية، ثم النسخ المجرَّبة
        req = urllib.request.Request("https://nwjs.io/versions.json", headers={"User-Agent": "GameArabizer/" + VERSION})
        st = str(json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8")).get("stable", "")).lstrip("v")
        if re.match(r"^\d+\.\d+\.\d+$", st):
            vers.append(st)
    except Exception:  # noqa
        pass
    vers += [v for v in (NWJS_VER, NWJS_FALLBACK) if v not in vers]
    for ver in vers:
        url = nwjs_url(ver)
        try:
            step("⏳ تنزيل مشغّل ألعاب RPG Maker (NW.js %s)..." % ver)
            arc = download(url, os.path.join(CACHE_DIR, "downloads", os.path.basename(url)), progress)
            dest = os.path.join(_nwjs_home(), "%s-%s" % (ver, _nw_arch()))
            tmp = dest + ".tmp"
            if os.path.isdir(tmp):
                import shutil
                shutil.rmtree(tmp, ignore_errors=True)
            os.makedirs(tmp, exist_ok=True)
            step("⏳ فك الضغط...")
            if arc.endswith(".zip"):
                # ditto يحفظ الروابط الرمزية داخل nwjs.app (zipfile في Python يكسرها)
                r = subprocess.run(["/usr/bin/ditto", "-x", "-k", arc, tmp], capture_output=True, timeout=600)
                if r.returncode != 0:
                    raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
                subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", tmp], capture_output=True, timeout=120)
            else:
                safe_extract(arc, tmp)
            if os.path.isdir(dest):
                import shutil
                shutil.rmtree(dest, ignore_errors=True)
            os.replace(tmp, dest)
            b = find_nwjs()
            if b:
                try:
                    os.chmod(b, os.stat(b).st_mode | 0o111)
                except OSError:
                    pass
                tool_updated("nwjs")
                return b
            err = "لم أجد ملف التشغيل بعد فك الضغط"
        except Exception as e:  # noqa
            err = str(e)
    raise RuntimeError("تعذر تنزيل NW.js: %s" % err)


NWJS_FATAL = re.compile(r'CONSOLE:\d+\] "(?:Uncaught )?((?:TypeError|ReferenceError|SyntaxError|RangeError)[^\n"]*)'
                        r'(.*?)", source: [^\n]*?/js/(?:rpg|rmmz)_managers\.js', re.S)


def nwjs_fatal_error(log_text):
    """خطأ أوقف لعبة RPG Maker في التشغيل الأصلي (SceneManager يطبعه ثم يعرض شاشة الخطأ وتتوقف اللعبة):
    (الرسالة، اسم الإضافة المسببة أو "") أو None. مثال: enc_lv2d.js (Live2D مشفّر) مع NW.js الحديث."""
    m = NWJS_FATAL.search(log_text or "")
    if not m:
        return None
    pl = re.search(r"/js/plugins/([\w.\-]+\.js)", m.group(2))
    return m.group(1).strip(), (pl.group(1) if pl else "")


def rpgm_app_dir(root):
    """يعيد مجلد لعبة RPG Maker MV/MZ القابل للتشغيل بـ NW.js (فيه package.json)، أو None."""
    if not root or not os.path.isdir(root):
        return None
    # نسخ ماك من ألعاب RPG Maker: ملفات اللعبة داخل Game.app/Contents/Resources/app.nw
    cands = [root, os.path.join(root, "Contents", "Resources", "app.nw")]
    try:
        cands += [os.path.join(root, n, "Contents", "Resources", "app.nw") for n in sorted(os.listdir(root)) if n.endswith(".app")]
    except OSError:
        pass
    for c in cands:
        if c != root and _rpgm_dir_ok(c):
            return c
    return root if _rpgm_dir_ok(root) else None


def _rpgm_dir_ok(root):
    if not os.path.isfile(os.path.join(root, "package.json")):
        return False
    for web in ("www", ""):
        w = os.path.join(root, web) if web else root
        if os.path.isfile(os.path.join(w, "index.html")) and (
                os.path.isdir(os.path.join(w, "tyrano")) or os.path.isfile(os.path.join(w, "js", "rpg_core.js")) or os.path.isfile(os.path.join(w, "js", "rmmz_core.js"))
                or os.path.isfile(os.path.join(w, "js", "rpg_managers.js")) or os.path.isfile(os.path.join(w, "js", "rmmz_managers.js"))):
            return True
    return False


def _nwjs_fix_manifest(root):
    """NW.js الحديث يرفض package.json بدون اسم (كثير من ألعاب MZ تتركه فارغاً). نصلحه مع نسخة احتياطية."""
    pj = os.path.join(root, "package.json")
    try:
        raw = open(pj, "rb").read()
        data = json.loads(raw.decode("utf-8-sig"))
    except Exception:  # noqa
        return
    if not isinstance(data, dict):
        return
    changed = False
    if not str(data.get("name") or "").strip():
        data["name"] = "arabizer-" + re.sub(r"[^a-z0-9]+", "-", os.path.basename(root.rstrip("/")).lower()).strip("-")[:40] or "game"
        changed = True
    if not data.get("main"):
        data["main"] = "www/index.html" if os.path.isfile(os.path.join(root, "www", "index.html")) else "index.html"
        changed = True
    # إعدادات قديمة في بعض الألعاب لا يدعمها المحرك الحديث وتسبب شاشة سوداء
    ca = data.get("chromium-args")
    if isinstance(ca, str) and ca.strip():
        kept = [f for f in ca.split() if f.split("=")[0] not in NWJS_BAD_FLAGS]
        if len(kept) != len(ca.split()):
            data["chromium-args"] = " ".join(kept)
            changed = True
    if changed:
        bak = pj + ".arabizer_orig"
        try:
            if not os.path.exists(bak):
                open(bak, "wb").write(raw)
            tmp = pj + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, pj)
        except OSError:
            pass


RPGM_COMPAT_JS = r"""// أضافه معرّب الألعاب: توافق التشغيل المباشر بدون Wine.
// إضافات Steam (Greenworks) تحتاج ملفات خاصة بمحرك اللعبة القديم؛ عند تعذر تحميلها
// نعطي اللعبة بديلاً صامتاً فتكمل كأن Steam غير مشغّل، بدل أن تتوقف بخطأ.
(function () {
    if (typeof window === "undefined" || typeof window.require !== "function" || window.__arabizerCompat) return;
    window.__arabizerCompat = true;
    var realRequire = window.require;
    var stub = new Proxy(function () {}, {
        get: function (t, k) {
            if (k === "then" || typeof k === "symbol") return undefined;
            if (/^(init|initAPI|isSteamRunning|isCloudEnabled|isCloudEnabledForUser|activateAchievement)$/.test(k)) {
                return function () { return false; };
            }
            if (k === "getSteamId") return function () { return { screenName: "", accountId: 0, staticAccountId: "0" }; };
            return stub;
        },
        set: function () { return true; },
        apply: function () { return undefined; }
    });
    var wrapped = function (name) {
        try {
            return realRequire.apply(this, arguments);
        } catch (e) {
            if (/greenworks|steamworks|steam_api/i.test(String(name))) {
                console.log("[Arabizer] Steam API unavailable, using a silent stand-in: " + name);
                return stub;
            }
            throw e;
        }
    };
    for (var k in realRequire) { try { wrapped[k] = realRequire[k]; } catch (e2) {} }
    window.require = wrapped;
})();
"""


def install_rpgm_compat(js_dir):
    """يضيف إضافة التوافق أول قائمة إضافات RPG Maker (MV وMZ) مع نسخة من الأصل بجانبها."""
    pj = os.path.join(js_dir, "plugins.js")
    if not os.path.isfile(pj):
        return False
    try:
        plug = os.path.join(js_dir, "plugins", "Arabizer_Compat.js")
        os.makedirs(os.path.dirname(plug), exist_ok=True)
        if not os.path.isfile(plug) or open(plug, encoding="utf-8").read() != RPGM_COMPAT_JS:
            with open(plug, "w", encoding="utf-8") as f:
                f.write(RPGM_COMPAT_JS)
        t = open(pj, encoding="utf-8", errors="replace").read()
        if "Arabizer_Compat" in t:
            return True
        m = re.search(r"\$plugins\s*=\s*\[", t)
        if not m:
            return False
        bak = pj + ".arabizer_orig"
        if not os.path.exists(bak):
            with open(bak, "w", encoding="utf-8") as f:
                f.write(t)
        t = t[:m.end()] + '\n{"name":"Arabizer_Compat","status":true,"description":"Arabizer","parameters":{}},' + t[m.end():]
        with open(pj, "w", encoding="utf-8") as f:
            f.write(t)
        return True
    except OSError:
        return False


NWJS_BAD_FLAGS = ("--single-process", "--in-process-gpu", "--disable-gpu-compositing", "--use-gl")


def run_nwjs(root, nw):
    import subprocess
    import hashlib
    _nwjs_fix_manifest(root)
    notes = []
    for jd in (os.path.join(root, "www", "js"), os.path.join(root, "js")):
        if install_rpgm_compat(jd):
            rpgm_fix_helper_collisions(jd, notes.append)
            break
    prof = os.path.join(CACHE_DIR, "nwjs_profiles", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12])
    profile_open(prof, root)
    nm = os.path.basename(root.rstrip("/"))
    if nm == "app.nw":  # داخل تطبيق ماك: نسمّي السجل باسم اللعبة
        nm = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(root.rstrip("/")))))) or nm
    logp = os.path.join(CACHE_DIR, "logs", "nwjs_%s.log" % re.sub(r"\W+", "_", nm)[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    qnav_harvest_livetr(logp)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    cmd = [nw, "--user-data-dir=" + prof, "--autoplay-policy=no-user-gesture-required",
           "--enable-logging=stderr", root]  # أخطاء JavaScript في اللعبة تظهر في السجل والتقرير
    lf.write("$ %s\n" % " ".join(cmd))
    for note in notes:
        lf.write("[arabizer] %s\n" % note)
    lf.flush()
    p = subprocess.Popen(cmd, cwd=root, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


