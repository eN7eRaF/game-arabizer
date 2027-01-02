# @arabizer-part indent=0
# ================= ستيم لويندوز داخل المشغّل المدمج (الماك) =================
# كثير من ألعاب ستيم (Steamworks) لا تعمل إلا وبرنامج ستيم يعمل معها: Koumajou Remilia تُغلق نفسها، وAmazing Princess Sarah
# تنهار («Callback dispatcher is not initialized»). كما يفعل GameHub وCrossOver: ستيم لويندوز الرسمي في بيئة Wine مشتركة،
# واللعبة تُشغَّل منه (‎-applaunch‎) فتجده. ملفات اللعبة تبقى في مكانها (~/Games/Steam): مكتبة ستيم صغيرة فيها رابط
# لمجلدها وملف appmanifest الذي كتبه SteamCMD. لا شيء من حماية ستيم يُتجاوز: اللاعب يدخل بحسابه في ستيم نفسه.
# Wine لستيم: نسخ Gcenx ‏11.x (ومنها 11.18 الأساسي) بلا رقع CrossOver الخاصة بستيم، فظهرت نافذته سوداء (5.136.0
# و5.137.0 على جهاز المستخدم). جُرّب على جهازه (Claude Code، 2026-12-24): محرك Sikarugir ‏10.0 (خليفة Wineskin، من
# Gcenx، فيه رقع CrossOver) مع مكتبات قالبه (FreeType للخطوط وGnuTLS للتشفير) ← شاشة دخول ستيم كاملة برمز QR.
# بلا مكتبات القالب: نص مفقود ورمز QR لا يكتمل («bcrypt: no encryption support»). يُستعمل لبيئة ستيم وحدها.
STEAMWIN_ENGINE = ("https://github.com/Sikarugir-App/Engines/releases/download/v1.0/WS12WineSikarugir10.0_8.tar.xz",
                   "2a6bcf2a3bf13cddf825599b6bc1e3659cbf71e1282c6d77141a92f6ac8d4c68")
STEAMWIN_TEMPLATE = ("https://github.com/Sikarugir-App/Wrapper/releases/download/v1.0/Template-1.0.31.tar.xz",
                     "39f8d3ee1bfbb6f106cddef7a6106159b49d4ac5427e7f138f1284e7091a81f5")
STEAMWIN_SETUP_URL = "https://cdn.cloudflare.steamstatic.com/client/installer/SteamSetup.exe"
NEED_STEAMWIN = "NEED_STEAMWIN"
STEAMWIN_CEF = ["-no-cef-sandbox", "-cef-disable-gpu", "-cef-disable-gpu-compositing", "-cef-disable-d3d11"]


def vdf_load(text):
    """KeyValues النصي (ملفات ستيم ‎.vdf/.acf‎) إلى dict متداخل."""
    toks = re.findall(r'"((?:[^"\\]|\\.)*)"|([{}])', text or "")
    stack, cur, key = [], {}, None
    for s, br in toks:
        if br == "{":
            new = {}
            cur[key] = new
            stack.append(cur)
            cur, key = new, None
        elif br == "}":
            cur, key = (stack.pop() if stack else cur), None
        else:
            s = s.replace("\\\\", "\\").replace('\\"', '"')
            if key is None:
                key = s
            else:
                cur[key] = s
                key = None
    return cur


def vdf_dump(d, ind=0):
    out = []
    for k, v in d.items():
        q = lambda x: '"%s"' % str(x).replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
        if isinstance(v, dict):
            out.append("\t" * ind + q(k))
            out.append("\t" * ind + "{")
            out.append(vdf_dump(v, ind + 1).rstrip("\n"))
            out.append("\t" * ind + "}")
        else:
            out.append("\t" * ind + q(k) + "\t\t" + q(v))
    return "\n".join(x for x in out if x != "") + "\n"


def steamwin_prefix():
    # ‏_steam القديمة (Wine 11.18، نافذة سوداء) تبقى كما هي؛ هذه جديدة لـ Wine 10.20
    return os.path.join(CACHE_DIR, "wine-games", "_steam-cx")


def _steamwin_wine_dir():
    return os.path.join(CACHE_DIR, "wine-steam")


def steamwin_wine():
    """wine الخاص ببيئة ستيم (محرك Sikarugir)، أو None إن لم يُنزَّل."""
    w = os.path.join(_steamwin_wine_dir(), "wswine.bundle", "bin", "wine")
    return w if os.path.isfile(w) and os.path.isdir(_steamwin_frameworks()) else None


def _steamwin_frameworks():
    d = _steamwin_wine_dir()
    try:
        app = next((n for n in os.listdir(d) if n.startswith("Template") and n.endswith(".app")), "")
    except OSError:
        app = ""
    return os.path.join(d, app, "Contents", "Frameworks") if app else os.path.join(d, "-")


def steamwin_env():
    """بيئة تشغيل Wine الخاص بستيم: بيئته، ومكتبات القالب (الخطوط والتشفير)."""
    env = os.environ.copy()
    env["WINEPREFIX"] = steamwin_prefix()
    env.pop("WINEDLLOVERRIDES", None)
    fw = _steamwin_frameworks()
    gst = os.path.join(fw, "GStreamer.framework", "Libraries")
    # GStreamer (فيديو الألعاب عبر Media Foundation): winegstreamer يحتاج مكتباته وإضافاته كما يضبطها مشغّل Sikarugir.
    # بلاه: Koumajou شاشة بيضاء و«WindowsVideoMedia error 0xc00d36bb» لفيديو المقدمة.
    env["DYLD_FALLBACK_LIBRARY_PATH"] = fw + ":" + gst + ":/usr/lib"
    env["GST_PLUGIN_PATH"] = env["GST_PLUGIN_SYSTEM_PATH"] = os.path.join(gst, "gstreamer-1.0")
    env.setdefault("GST_REGISTRY", os.path.join(CACHE_DIR, "wine-steam", "gst-registry.bin"))
    # Vulkan (DXVK للألعاب): Wine هذا يحمّل MoltenVK عبر محمّل Vulkan، وهو يحتاج ملف التعريف كما يضبطه مشغّل Sikarugir.
    # بلاه: «Required Vulkan extension VK_KHR_surface not supported» ← Koumajou: «InitializeEngineGraphics failed».
    icd = os.path.join(os.path.dirname(_steamwin_frameworks()), "Resources", "vulkan", "icd.d", "MoltenVK_icd.json")
    env["VK_DRIVER_FILES"] = env["VK_ICD_FILENAMES"] = icd
    env.setdefault("MVK_CONFIG_RESUME_LOST_DEVICE", "1")
    env.setdefault("WINEDEBUG", "-all")
    # Msync هنا لا في أمر تشغيل ستيم وحده: خادم Wine يرفض أي أمر لا يطابق طريقة تزامنه. 5.151.2 شغّل ستيم بـ Msync
    # وأرسل أوامر السجل بلاه، فلم يصل اختيار DXMT للعبة وستيم مفتوح (DRAGON QUEST III بقيت على DXVK وشاشتها سوداء).
    if wine_supports_msync(steamwin_wine()):  # Wine الخاص بستيم (Sikarugir) يدعمه، ومشغّله يفعّله افتراضياً
        env.setdefault("WINEMSYNC", "1")
    return env


def install_wine_steam(progress=None, step=print):
    """ينزّل محرك Sikarugir وقالبه (حوالي 270 ميغابايت، مرة واحدة) ويتحقق من بصمتيهما."""
    import hashlib
    import shutil
    dest = _steamwin_wine_dir()
    shutil.rmtree(dest, True)
    os.makedirs(dest, exist_ok=True)
    for (url, sha), what in ((STEAMWIN_ENGINE, "محرك Wine لـ Steam"), (STEAMWIN_TEMPLATE, "مكتبات الخطوط والتشفير")):
        step("⏳ تنزيل %s (مرة واحدة)..." % what)
        arc = download(url, os.path.join(CACHE_DIR, "downloads", os.path.basename(url)), progress)
        h = hashlib.sha256()
        with open(arc, "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""):
                h.update(blk)
        if h.hexdigest() != sha:
            os.remove(arc)
            raise RuntimeError("ملف %s المنزّل لا يطابق النسخة الرسمية؛ لم يُستخدم" % what)
        step("⏳ فك %s..." % what)
        safe_extract(arc, dest)
        try:
            os.remove(arc)
        except OSError:
            pass
    _run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", dest], 300)
    if not steamwin_wine():
        raise RuntimeError("لم يكتمل تثبيت Wine الخاص بـ Steam")


def steamwin_library():
    """مكتبة ستيم صغيرة للبرنامج: روابط لمجلدات ألعاب SteamCMD وملفات appmanifest الخاصة بها."""
    return os.path.join(CACHE_DIR, "steam-library")


def steamwin_dir():
    return os.path.join(steamwin_prefix(), "drive_c", "Program Files (x86)", "Steam")


def steamwin_installed():
    return bool(steamwin_wine()) and os.path.isfile(os.path.join(steamwin_dir(), "steam.exe"))


def steamwin_logged_in():
    """رقم الحساب الذي حفظ ستيم دخوله (تذكّرني)، أو ""."""
    try:
        with open(os.path.join(steamwin_dir(), "config", "loginusers.vdf"), encoding="utf-8", errors="replace") as f:
            users = vdf_load(f.read()).get("users") or {}
    except OSError:
        return ""
    best = [(u.get("MostRecent") == "1", sid) for sid, u in users.items()
            if isinstance(u, dict) and u.get("RememberPassword") == "1"]
    return max(best)[1] if best else ""


STEAMWIN_UI_EXES = ("steam.exe", "steamwebhelper.exe", "steamservice.exe", "steamsysinfo.exe", "steamerrorreporter.exe",
                    "steamerrorreporter64.exe", "gldriverquery.exe", "gldriverquery64.exe", "vulkandriverquery.exe",
                    "vulkandriverquery64.exe")


def steamwin_reg_text():
    """إعدادات Wine لبيئة ستيم: DXVK (dxgi/d3d11/d3d10core) وwinhttp/dwmapi/winmm (إضافات التعريب) للألعاب، ونوافذ ستيم نفسها
    مستثناة من DXVK. 5.136.0 وضعها في بيئة التشغيل فحمّلتها نوافذ ستيم (steamwebhelper) فظهرت مربعاً أسود على الماك."""
    out = ["REGEDIT4", "", "[HKEY_CURRENT_USER\\Software\\Wine\\DllOverrides]"]
    out += ['"%s"="native,builtin"' % n for n in tuple(DXVK_DLLS) + ("winhttp", "dwmapi", "winmm")]
    for exe in STEAMWIN_UI_EXES:
        out += ["", "[HKEY_CURRENT_USER\\Software\\Wine\\AppDefaults\\%s\\DllOverrides]" % exe]
        out += ['"%s"="builtin"' % n for n in DXVK_DLLS]
    return "\n".join(out) + "\n"


def steamwin_command(args):
    """(الأمر، البيئة) لتشغيل ستيم لويندوز. DXVK وإضافات التعريب في سجل البيئة (steamwin_reg_text)، لا هنا."""
    wine = steamwin_wine()
    if not wine:
        raise RuntimeError("Wine الخاص بـ Steam غير مثبّت")
    env = fna_keyboard_env(steamwin_env())
    env.setdefault("DXVK_ASYNC", "1")
    env.setdefault("MVK_CONFIG_LOG_LEVEL", "1")
    wine_no_debugger(env)
    return [wine, os.path.join(steamwin_dir(), "steam.exe")] + STEAMWIN_CEF + list(args), env


STEAMWIN_REG_VER = "4"  # يُرفع حين يتغير steamwin_reg_text فيُكتب السجل من جديد


def _steamwin_prepare():
    """DXVK والخطوط وإعدادات السجل في بيئة ستيم. يعيد True إن كُتب السجل من جديد (ستيم المفتوح يجب أن يُعاد)."""
    import shutil
    r = builtin_ready()
    wine = steamwin_wine()
    if not r or not wine:
        return False
    changed = False
    mark = os.path.join(steamwin_prefix(), "arabizer_reg.txt")
    try:
        cur = open(mark, encoding="utf-8").read().strip()
    except OSError:
        cur = ""
    if cur != STEAMWIN_REG_VER and os.path.isfile(os.path.join(steamwin_prefix(), "system.reg")):
        rf = os.path.join(steamwin_prefix(), "arabizer.reg")
        with open(rf, "w", encoding="utf-8") as f:
            f.write(steamwin_reg_text())
        env = steamwin_env()
        _run([wine, "regedit", "/S", _winpath(rf)], 120, env)
        with open(mark, "w", encoding="utf-8") as f:
            f.write(STEAMWIN_REG_VER)
        changed = True
    win = os.path.join(steamwin_prefix(), "drive_c", "windows")
    for arch, sub in (("x64", "system32"), ("x32", "syswow64")):
        if os.path.isdir(os.path.join(win, sub)):
            for n in DXVK_DLLS:
                try:
                    shutil.copyfile(os.path.join(r[1], arch, n + ".dll"), os.path.join(win, sub, n + ".dll"))
                except OSError:
                    pass
    wine_copy_fonts(steamwin_prefix())
    return changed


def install_steamwin(progress=None, step=print):
    """يثبّت ستيم لويندوز الرسمي في بيئة مشتركة (مرة واحدة)."""
    if not builtin_ready():
        raise RuntimeError("المشغّل المدمج غير مجهّز")
    if not steamwin_wine():
        install_wine_steam(progress, step)
    wine = steamwin_wine()
    env = wine_no_debugger(steamwin_env())
    os.makedirs(steamwin_prefix(), exist_ok=True)
    if not os.path.isfile(os.path.join(steamwin_prefix(), "system.reg")):
        step("⏳ تجهيز بيئة Steam...")
        _run([wine, "wineboot", "-i"], 900, env)
    setup = os.path.join(CACHE_DIR, "downloads", "SteamSetup.exe")
    step("⏳ تنزيل Steam لنظام Windows من Valve...")
    download(STEAMWIN_SETUP_URL, setup, progress)
    with open(setup, "rb") as f:
        if f.read(2) != b"MZ":
            raise RuntimeError("ملف تثبيت Steam المنزّل غير صالح")
    step("⏳ تثبيت Steam لنظام Windows...")
    _run([wine, setup, "/S"], 900, env)
    _run([os.path.join(os.path.dirname(wine), "wineserver"), "-w"], 300, env)
    if not os.path.isfile(os.path.join(steamwin_dir(), "steam.exe")):
        raise RuntimeError("لم يكتمل تثبيت Steam لنظام Windows")
    _steamwin_prepare()


def steamwin_set_user(user):
    """اسم الحساب مكتوب مسبقاً في نافذة دخول ستيم لويندوز (AutoLoginUser)، فيبقى مسح رمز QR أو الموافقة فقط."""
    wine = steamwin_wine()
    if not wine or not user:
        return
    _run([wine, "reg", "add", r"HKCU\Software\Valve\Steam", "/v", "AutoLoginUser", "/d", user, "/f"], 60, steamwin_env())


def steamwin_adopt(game_dir, appid):
    """يضع لعبة SteamCMD في مكتبة ستيم بلا نقلها. يعيد True إن تغيّر libraryfolders.vdf (يجب أن يكون ستيم مغلقاً)."""
    steamwin_unhold(appid)
    lib = steamwin_library()
    apps = os.path.join(lib, "steamapps")
    src = os.path.join(game_dir, "steamapps", "appmanifest_%s.acf" % appid)
    try:
        with open(src, encoding="utf-8", errors="replace") as f:
            man = vdf_load(f.read())
    except OSError:
        man = {}
    st = man.get("AppState") or {"appid": str(appid), "name": os.path.basename(game_dir), "StateFlags": "4"}
    inst = st.get("installdir") or os.path.basename(game_dir.rstrip("/"))
    st["installdir"] = inst
    os.makedirs(os.path.join(apps, "common"), exist_ok=True)
    link = os.path.join(apps, "common", inst)
    if os.path.islink(link) and os.path.realpath(link) != os.path.realpath(game_dir):
        os.remove(link)
    if not os.path.lexists(link):
        try:
            os.symlink(os.path.abspath(game_dir), link)
        except FileExistsError:  # تشغيلتان معاً (جهاز المستخدم 5.137.1): الأخرى أنشأته
            if os.path.realpath(link) != os.path.realpath(game_dir):
                raise
    dst = os.path.join(apps, "appmanifest_%s.acf" % appid)
    if not os.path.isfile(dst):
        with open(dst, "w", encoding="utf-8") as f:
            f.write(vdf_dump({"AppState": st}))
    return _steamwin_register(lib, appid)



def _steamwin_register(lib, appid):
    """يسجّل مكتبتنا واللعبة في libraryfolders.vdf. True إن تغيّر (يقرأه ستيم عند تشغيله)."""
    lfp = os.path.join(steamwin_dir(), "steamapps", "libraryfolders.vdf")
    try:
        with open(lfp, encoding="utf-8", errors="replace") as f:
            lf = vdf_load(f.read())
    except OSError:
        lf = {}
    folders = lf.setdefault("libraryfolders", {})
    if "0" not in folders:
        folders["0"] = {"path": "C:\\Program Files (x86)\\Steam", "label": "", "contentid": "0", "totalsize": "0",
                        "apps": {}}
    wp = _winpath(lib)
    ent = next((v for v in folders.values() if isinstance(v, dict) and v.get("path", "").lower() == wp.lower()), None)
    if ent is None:
        ent = {"path": wp, "label": "", "contentid": "0", "totalsize": "0", "apps": {}}
        folders[str(max([int(k) for k in folders if k.isdigit()] or [-1]) + 1)] = ent
    if not isinstance(ent.get("apps"), dict):
        ent["apps"] = {}
    if str(appid) in ent["apps"]:
        return False
    ent["apps"][str(appid)] = "0"
    os.makedirs(os.path.dirname(lfp), exist_ok=True)
    with open(lfp, "w", encoding="utf-8") as f:
        f.write(vdf_dump(lf))
    return True



# التحميل عبر ستيم لويندوز المخفي (بلا SteamCMD ولا كلمة مرور ولا نافذة ستيم): appmanifest بحالة «يحتاج تحديث» في
# مكتبتنا، ومجلد اللعبة رابط إلى مكانها في ~/Games/Steam، فيحمّلها ستيم إليه عند تشغيله، ونقرأ التقدّم من الملف نفسه
# (BytesDownloaded/BytesToDownload). كما يفعل ستيم حين تنقل لعبة بين مكتباته.
STEAMWIN_FLAG_UPDATE = "1026"  # StateFlags: UpdateRequired (2) + UpdateStarted (1024)


def steamwin_queue_download(game_dir, appid, name, branch="", dlc_off=()):
    steamwin_unhold(appid)
    lib = steamwin_library()
    apps = os.path.join(lib, "steamapps")
    inst = _safe_dirname(name) or str(appid)
    os.makedirs(game_dir, exist_ok=True)
    os.makedirs(os.path.join(apps, "common"), exist_ok=True)
    link = os.path.join(apps, "common", inst)
    if os.path.islink(link) and os.path.realpath(link) != os.path.realpath(game_dir):
        os.remove(link)
    if not os.path.lexists(link):
        os.symlink(os.path.abspath(game_dir), link)
    mp = os.path.join(apps, "appmanifest_%s.acf" % appid)
    st = _steamwin_manifest(appid)
    # مثبتة كاملة: لا يُعاد تحميلها. وسجل يقول «مثبتة» ومجلدها فارغ (حُذفت خارج البرنامج): تُنزَّل من جديد
    if st.get("StateFlags") != "4" or not os.listdir(game_dir):
        for k in ("InstalledDepots", "BytesDownloaded", "BytesToDownload", "BytesToStage", "BytesStaged"):
            if st.get("StateFlags") == "4":
                st.pop(k, None)
        st.update(appid=str(appid), Universe="1", name=name, StateFlags=STEAMWIN_FLAG_UPDATE, installdir=inst,
                  AutoUpdateBehavior="0", AllowOtherDownloadsWhileRunning="1")
        steamwin_choice(st, branch, dlc_off)
        sid = steamwin_logged_in()
        if sid:
            st["LastOwner"] = sid
        with open(mp, "w", encoding="utf-8") as f:
            f.write(vdf_dump({"AppState": st}))
    return _steamwin_register(lib, appid)


def _steamwin_manifest(appid):
    try:
        with open(os.path.join(steamwin_library(), "steamapps", "appmanifest_%s.acf" % appid), encoding="utf-8",
                  errors="replace") as f:
            return vdf_load(f.read()).get("AppState") or {}
    except OSError:
        return {}


def steamwin_staged(appid, lib=None):
    """ما كتبه ستيم حتى الآن في مجلد تنزيل اللعبة (steamapps/downloading/<appid>)، بالبايت المحجوز على القرص:
    ستيم ينشئ الملف الكبير بحجمه الكامل ثم يملؤه، فحجم الملف لا يدل على شيء والمحجوز يدل."""
    total, stack = 0, [os.path.join(lib or steamwin_library(), "steamapps", "downloading", str(appid))]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                    elif e.is_file(follow_symlinks=False):
                        st = e.stat(follow_symlinks=False)
                        blocks = getattr(st, "st_blocks", None)
                        total += blocks * 512 if blocks is not None else st.st_size
        except OSError:
            pass
    return total


def steamwin_progress(st, staged):
    """(المحمّل، الكل) بالبايت. ستيم لا يحدّث BytesDownloaded في appmanifest أثناء التحميل (على جهاز المستخدم بقي
    3.9 ميغا وستيم نزّل غيغات)، فنأخذ نسبة ما كُتب فعلاً (staged من BytesToStage) ونعرضها على حجم التحميل."""
    num = lambda k: int(st.get(k) or 0) if str(st.get(k) or "0").isdigit() else 0  # noqa: E731
    a, b, s = num("BytesDownloaded"), num("BytesToDownload"), num("BytesToStage") or num("StagingSize")
    if b and s and staged:
        a = max(a, min(b, b * min(staged, s) // s))
    return a, b


def steamwin_restart_for_downloads():
    """ستيم يقرأ طلبات التحميل الجديدة عند تشغيله: يُغلق إن كان مفتوحاً ثم يُفتح مخفياً."""
    steamwin_shutdown()
    steamwin_start(["-silent"], os.path.join(CACHE_DIR, "logs", "steamwin.log"))


def steamwin_download(j, stop, progress=None, log=print):
    """يحمّل لعبة ستيم عبر ستيم لويندوز المخفي إلى j["dest"]. StoreError("LOGIN") إن لم يكن ستيم لويندوز داخلاً."""
    if not steamwin_logged_in():
        raise StoreError("LOGIN")
    dest, appid = j["dest"], str(j["id"])
    steamwin_reconnect()
    changed = steamwin_queue_download(dest, appid, j.get("title") or appid, j.get("branch") or "", j.get("dlc_off") or ())
    logp = os.path.join(CACHE_DIR, "logs", "steamwin.log")
    if changed:  # مكتبة جديدة في libraryfolders.vdf: ستيم يقرؤها عند تشغيله فقط
        steamwin_restart_for_downloads()
    else:  # مغلق: يفتح ويقرأ الطلب. مفتوح: يُعاد تشغيله فقط إن لم يبدأ التحميل (قد تكون لعبة تعمل)
        steamwin_start(["-silent"], logp)
    t0, last, kicked = time.time(), (-1, -1), changed
    while True:
        if stop():  # إيقاف مؤقت أو إلغاء: ستيم يكمل وحده في الخلفية إن لم يُمنع
            steamwin_library_change(appid, "hold")
            raise DlStopped()
        st = _steamwin_manifest(appid)
        a, b = steamwin_progress(st, steamwin_staged(appid))
        if st.get("StateFlags") == "4" and (not b or a >= b or int(st.get("BytesDownloaded") or 0) >= b):
            return dest
        if (a, b) != last:
            last, t0 = (a, b), time.time()
            if progress and b:
                progress(a, b)
        elif not kicked and time.time() - t0 > 45 and not b:  # ستيم كان مفتوحاً ولم يقرأ الطلب
            log("Steam لم يبدأ التنزيل: يُعاد تشغيله")
            kicked = True
            steamwin_restart_for_downloads()
            t0 = time.time()
        elif time.time() - t0 > 600:  # لا تقدّم 10 دقائق: ستيم لم يبدأ أو توقف
            raise StoreError("Steam لنظام Windows لم يبدأ تنزيل اللعبة. افتحه من صفحة لعبة محمية ثم حاول من جديد.")
        time.sleep(2)


def steamwin_shutdown():
    """يغلق ستيم لويندوز (وينتظر إغلاق كل ما في بيئته) قبل تعديل مكتبته."""
    cmd, env = steamwin_command(["-shutdown"])
    _run(cmd, 60, env)
    _run([os.path.join(os.path.dirname(cmd[0]), "wineserver"), "-w"], 90, env)


_EULA_RE = re.compile(rb"\x01....(\d+_eula_\d+)\x00\x01....([^\x00]*)\x00\x01....(https?://[^\x00]+)\x00\x02....(....)", re.S)


def steamwin_eulas(appid):
    """اتفاقيات الاستخدام التي يطلبها الناشر قبل اللعب، من ذاكرة ستيم المحلية (appcache/appinfo/*.vdf):
    [{id, name, url, version}]. لعبة لم يجلب ستيم بياناتها بعد: [] (فيعرض ستيم نافذته كما كان)."""
    import struct
    d = os.path.join(steamwin_dir(), "appcache", "appinfo")
    files = [os.path.join(d, n) for n in os.listdir(d)] if os.path.isdir(d) else []
    old = os.path.join(steamwin_dir(), "appcache", "appinfo.vdf")
    if os.path.isfile(old):
        files.append(old)
    key, out, seen = ("%s_eula_" % appid).encode(), [], set()
    for fp in files:
        try:
            with open(fp, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if key not in data:
            continue
        for m in _EULA_RE.finditer(data):
            eid = m.group(1).decode("ascii", "replace")
            if not eid.startswith("%s_eula_" % appid) or eid in seen:
                continue
            seen.add(eid)
            out.append({"id": eid, "name": m.group(2).decode("utf-8", "replace"),
                        "url": m.group(3).decode("utf-8", "replace"),
                        "version": str(struct.unpack("<i", m.group(4))[0])})
    return out


def _steamwin_localconfig():
    sid = steamwin_logged_in()
    if not sid:
        return ""
    try:
        acc = int(sid) - 76561197960265728
    except ValueError:
        return ""
    return os.path.join(steamwin_dir(), "userdata", str(acc), "config", "localconfig.vdf")


def _steamwin_app_block(text, appid):
    """(بداية محتوى كتلة التطبيق، إزاحتها) داخل apps في localconfig، أو None."""
    m = re.search(r'\n(\t+)"apps"\n\1\{\n', text)
    if not m:
        return None
    ind = m.group(1) + "\t"
    a = re.compile(r'\n%s"%s"\n%s\{\n' % (ind, re.escape(str(appid)), ind)).search(text, m.end() - 1)
    end = re.compile(r'\n%s\}\n' % m.group(1)).search(text, m.end())  # نهاية apps
    if a and (not end or a.start() < end.start()):
        return a.end(), ind + "\t"
    return m.end(), None, ind


def steamwin_eula_pending(appid):
    """الاتفاقيات التي لم يوافق عليها اللاعب بإصدارها الحالي."""
    eulas = steamwin_eulas(appid)
    if not eulas:
        return []
    try:
        with open(_steamwin_localconfig(), encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        text = ""
    done = dict(re.findall(r'"(%s_eula_\d+)"\s+"(\d+)"' % re.escape(str(appid)), text))
    return [e for e in eulas if done.get(e["id"]) != e["version"]]


def _steamwin_ages():
    """منذ كم ثانية بدأت كل عملية لستيم لويندوز."""
    import subprocess
    try:
        r = subprocess.run(["ps", "-axo", "etime,command"], capture_output=True, text=True, timeout=10)
    except Exception:  # noqa
        return []
    out = []
    for ln in (r.stdout or "").splitlines():
        m = re.match(r"\s*(?:(\d+)-)?(?:(\d+):)?(\d+):(\d+)\s", ln)
        if m and re.search(r"[\\/]steam\.exe\b", ln, re.I) and "steamwebhelper" not in ln.lower():
            d, h, mi, s = (int(x or 0) for x in m.groups())
            out.append(((d * 24 + h) * 60 + mi) * 60 + s)
    return out


def steamwin_kill():
    """آخر حل لستيم عالق لا يستجيب لأمر الإغلاق، ولا لعبة تعمل عبره: تُنهى بيئة Wine كلها، ثم عملياته مباشرة."""
    import signal
    import subprocess
    cmd, env = steamwin_command([])
    _run([os.path.join(os.path.dirname(cmd[0]), "wineserver"), "-k"], 20, env)
    r = subprocess.run(["ps", "-axo", "pid,command"], capture_output=True, text=True, timeout=10)
    for ln in (r.stdout or "").splitlines():
        if re.search(r"[\\/]steam(webhelper)?\.exe\b", ln, re.I):
            try:
                os.kill(int(ln.split()[0]), signal.SIGKILL)
            except (OSError, ValueError):
                pass


def steamwin_running():
    return bool(_steamwin_ages())


def steamwin_started():
    """وقت بدء ستيم الذي يعمل الآن بصيغة سجلاته، أو "". أقدم عملية: كل أمر يُمرَّر إليه عملية عابرة بالاسم نفسه."""
    ages = _steamwin_ages()
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - max(ages) - 2)) if ages else ""


def steamwin_eula_accept(appid, eulas):
    """وافق اللاعب في برنامجنا: تُكتب موافقته في إعدادات حسابه في ستيم كما يكتبها ستيم نفسه
    ("<appid>_eula_N" "<الإصدار>")، فلا تظهر نافذة ستيم. ستيم يكتب هذا الملف من ذاكرته، فيُغلق أولاً إن كان يعمل."""
    path = _steamwin_localconfig()
    if not path or not os.path.isfile(path):
        raise RuntimeError("لم أجد إعدادات حسابك في Steam")
    if steamwin_running():
        steamwin_shutdown()
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    for e in eulas:
        pat = re.compile(r'("%s"\s+")(\d+)(")' % re.escape(e["id"]))
        if pat.search(text):
            text = pat.sub(lambda m: m.group(1) + e["version"] + m.group(3), text)
            continue
        blk = _steamwin_app_block(text, appid)
        if not blk:
            raise RuntimeError("صيغة إعدادات Steam غير متوقعة")
        if blk[1]:  # كتلة اللعبة موجودة
            at, ind = blk
            text = text[:at] + '%s"%s"\t\t"%s"\n' % (ind, e["id"], e["version"]) + text[at:]
        else:  # أول مرة: كتلة جديدة للعبة في أول apps
            at, ind = blk[0], blk[2]
            text = text[:at] + '%s"%s"\n%s{\n%s\t"%s"\t\t"%s"\n%s}\n' % (
                ind, appid, ind, ind, e["id"], e["version"], ind) + text[at:]
    tmp = path + ".arabizer.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)
    return True


def steamwin_eula_html(url):
    """نص الاتفاقية من صفحة ستيم نفسها (div#eula_content) بلا سكربتات."""
    if "store.steampowered.com" not in url:
        raise RuntimeError("رابط اتفاقية غير معروف")
    raw = _http_raw(url.replace("//eula", "/eula"), timeout=30)
    html = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    i = html.find('id="eula_content"')
    if i < 0:
        raise RuntimeError("لم أجد نص الاتفاقية")
    body = html[html.find(">", i) + 1:]
    depth, pos = 1, 0
    for m in re.finditer(r"<(/?)div\b", body, re.I):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            pos = m.start()
            break
    body = body[:pos] if pos else body
    return re.sub(r"(?is)<(script|style|iframe)\b.*?</\1>", "", body)


STEAMWIN_DXMT_DLLS = ("dxgi", "d3d11", "d3d10core")
STEAMWIN_DXMT = ("dxmt", "dxmt_video")
STEAM_OVERLAY_DLLS = ("gameoverlayrenderer", "gameoverlayrenderer64")

# فيديو ألعاب Unity (تقرير Koumajou، 2026-12-31): Unity يفك MP4 في جهاز D3D11 ويشارك صورته مع جهاز الرسم.
# DXVK على الماك لا يدعم المشاركة، وDXMT منذ 0.72 يحتاج لها Wine 10.18 (وWine ستيم 10.0). DXMT 0.71 يشاركها داخل
# العملية نفسها بأي Wine. جُرّب داخل اللعبة: اكتملت المقدمة. حين يصير Wine ستيم 10.18 أو أحدث يُعاد النظر فيه.
SHARED_VIDEO_ERRORS = ("Failed to create shared resource", "Failed getting shared handle", "DeviceTexture: Invalid device handle")


def _unity_data_dirs(root):
    try:
        return [os.path.join(root, n) for n in os.listdir(root)
                if n.endswith("_Data") and os.path.isdir(os.path.join(root, n))
                and (os.path.isfile(os.path.join(root, "UnityPlayer.dll"))
                     or os.path.isfile(os.path.join(root, n, "globalgamemanagers")))]
    except OSError:
        return []


def _file_has(path, needle):
    """هل في الملف هذا النص؟ قطعة قطعة، فلا يُحمَّل ملف كبير كله في الذاكرة."""
    tail = b""
    try:
        with open(path, "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""):
                if needle in tail + blk:
                    return True
                tail = blk[-(len(needle) - 1):]
    except OSError:
        pass
    return False


def unity_has_video(root):
    """لعبة Unity فيها فيديو MP4: اسمه في كائن VideoClip داخل ملفات ‎.assets، أو ملف ‎.mp4 في StreamingAssets."""
    for d in _unity_data_dirs(root):
        for _r, _d, fs in os.walk(os.path.join(d, "StreamingAssets")):
            if any(n.lower().endswith(".mp4") for n in fs):
                return True
        if any(n.endswith(".assets") and _file_has(os.path.join(d, n), b".mp4") for n in sorted(os.listdir(d))):
            return True
    return False


def shared_video_failed(log_text, appid):
    """هل ظهر خطأ مشاركة صورة الفيديو في آخر تشغيل لهذه اللعبة؟ (سجل ستيم مشترك بين ألعابه)"""
    parts = re.split(r"(?m)^\[arabizer\] (\d+) graphics ", log_text or "")
    last = next((parts[i + 1] for i in range(len(parts) - 2, 0, -2) if parts[i] == str(appid)), "")
    return any(x in last for x in SHARED_VIDEO_ERRORS)


def steamwin_video_check(root, appid):
    """يسجّل في المكتبة أن فيديو اللعبة يحتاج المشاركة إن قاله سجل آخر تشغيل (فيديو داخل حزم لا يظهر اسمه في الملفات)."""
    if (lib_get(root) or {}).get("unity_video") or not _unity_data_dirs(root):
        return
    try:
        with open(os.path.join(CACHE_DIR, "logs", "steamwin.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - (4 << 20)))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return
    if shared_video_failed(text, appid):
        lib_set(root, unity_video=True)


def steamwin_pick(profile, dx, root=None):
    """طريقة رسوميات لعبة في ستيم لويندوز، ولو لم تُنزَّل بعد: لعبة Unity فيها فيديو ← DXMT 0.71، وغيرها كبقية الألعاب.
    اختيار اللاعب يغلب."""
    if root and dx == "11" and "graphics" not in (profile or {}).get("_user", ()) and graphics_installable("dxmt_video") \
            and ((lib_get(root) or {}).get("unity_video") or unity_has_video(root)):
        return "dxmt_video"
    return graphics_pick(profile, dx)


def steamwin_stack(profile, dx, root=None):
    """الطريقة التي تُطبَّق الآن: DXMT إن اختيرت وهي جاهزة، وإلا DXVK الموجود في بيئة ستيم (كما كان)."""
    st = steamwin_pick(profile, dx, root)
    return st if st in STEAMWIN_DXMT and graphics_ready(st) else "dxvk"


def _replace_if_changed(src, dst):
    """ينسخ إلى ملف جديد ثم يضعه مكان القديم: لعبة DXMT تعمل بالنسخة الأخرى تبقى على ملفاتها المفتوحة."""
    import filecmp
    import shutil
    if os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False):
        return
    tmp = "%s.%d.tmp" % (dst, os.getpid())
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def _steamwin_dxmt_builtin(stack):
    """DXMT مكتبات builtin في Wine ستيم (تحل محل d3d11 الخاص بـ Wine؛ النسخة الأصلية تُحفظ مرة بلاحقة ‎.wine-orig‎).
    لا تغيّر الألعاب الأخرى: كل ألعاب ستيم تحمّل DXVK native من البيئة (DllOverrides العامة)، إلا التي تختار builtin."""
    import shutil
    d = graphics_ready(stack)
    libw = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(steamwin_wine()))), "lib", "wine")
    for arch, sub in (("x64", "x86_64-windows"), ("x32", "i386-windows")):
        for n in STEAMWIN_DXMT_DLLS + ("winemetal",):
            src, dst = os.path.join(d, arch, n + ".dll"), os.path.join(libw, sub, n + ".dll")
            if not os.path.isfile(src) or not os.path.isdir(os.path.dirname(dst)):
                continue
            if os.path.isfile(dst) and not os.path.isfile(dst + ".wine-orig"):
                shutil.copy2(dst, dst + ".wine-orig")
            _replace_if_changed(src, dst)
    so = os.path.join(d, "unix", "winemetal.so")
    if os.path.isfile(so) and os.path.isdir(os.path.join(libw, "x86_64-unix")):
        _replace_if_changed(so, os.path.join(libw, "x86_64-unix", "winemetal.so"))


def _wine_reg_values(wine, key, env):
    """{اسم القيمة: نصها} لمفتاح في سجل Wine، أو {} إن لم يوجد."""
    code, out = _run([wine, "reg", "query", key], 60, env)
    if code:
        return {}
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"(?m)^[ \t]+(\S+)[ \t]+REG_SZ\b[ \t]*([^\r\n]*)", out)}


def steamwin_apply_graphics(exe_names, stack):
    """قبل تشغيل لعبة من ستيم: DXMT ← مكتباته builtin وإعداد AppDefaults لكل عملية من عملياتها (game_process_names:
    المشغّل وملف المحرك)؛ DXVK ← يُمسح إعدادها. ‏DXMT 0.71 ← يُمنع عنها Steam Overlay أيضاً: يطلب أمراً ناقصاً فيها
    (SwapDeviceContextState) فتُغلق اللعبة بعد ثوانٍ. إعداد DXMT لم يُكتب ← RuntimeError بنص Wine، لا صمت."""
    wine = steamwin_wine()
    if not wine:
        return
    names = [exe_names] if isinstance(exe_names, str) else list(exe_names)
    env = steamwin_env()
    values = []
    if stack in STEAMWIN_DXMT:
        _steamwin_dxmt_builtin(stack)
        values = [(n, "builtin") for n in STEAMWIN_DXMT_DLLS]
    if stack == "dxmt_video":  # بالنجمة: ستيم يحمّلها بمسارها الكامل
        values += [(star + n, "") for n in STEAM_OVERLAY_DLLS for star in ("", "*")]
    for name in names:
        key = "HKCU\\Software\\Wine\\AppDefaults\\%s\\DllOverrides" % name
        if not values:
            _run([wine, "reg", "delete", key, "/f"], 60, env)  # لا إعداد لها أصلاً: يفشل الأمر وهو المطلوب
            continue
        # يُكتب الناقص فقط: مسح الإعداد ثم كتابته ترك لعبة تبدأ في تلك اللحظة بلا إعداد (Koumajou، أول تشغيل 5.197.2)
        now = _wine_reg_values(wine, key, env)
        for n in [star + d for d in STEAM_OVERLAY_DLLS for star in ("", "*")]:
            if n in now and n not in dict(values):
                _run([wine, "reg", "delete", key, "/v", n, "/f"], 60, env)
        for n, v in values:
            if now.get(n) == v:
                continue
            code, out = _run([wine, "reg", "add", key, "/v", n, "/d", v, "/f"], 60, env)
            if code:
                raise RuntimeError("لم يُكتب إعداد DXMT لـ %s (%s): %s" % (name, code, out.strip()[-300:]))


def steamwin_registered(appid):
    lfp = os.path.join(steamwin_dir(), "steamapps", "libraryfolders.vdf")
    try:
        with open(lfp, encoding="utf-8", errors="replace") as f:
            lf = vdf_load(f.read()).get("libraryfolders") or {}
    except OSError:
        return False
    wp = _winpath(steamwin_library()).lower()
    return any(isinstance(v, dict) and v.get("path", "").lower() == wp and str(appid) in (v.get("apps") or {})
               for v in lf.values())


def steamwin_quit_after_update():
    """ستيم حدّث نفسه ثم لم يُفتح؟ (آخر تشغيلة في bootstrap_log تنتهي بـ «Update complete, launching Steam...»)"""
    try:
        with open(os.path.join(steamwin_dir(), "logs", "bootstrap_log.txt"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 8192))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    i = tail.rfind("Startup")
    j = tail.rfind("Update complete, launching Steam")
    return j > i >= 0 or (j >= 0 and i < 0)


def steamwin_update_progress():
    """(المحمّل، الكل) بالكيلوبايت إن كان ستيم يحدّث نفسه الآن (آخر سطر في bootstrap_log)، وإلا None."""
    try:
        with open(os.path.join(steamwin_dir(), "logs", "bootstrap_log.txt"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 600))
            last = f.read().decode("utf-8", "replace").strip().splitlines()[-1:]
    except (OSError, IndexError):
        return None
    m = re.search(r"Downloading update \(([\d,]+) of ([\d,]+) KB\)", last[0] if last else "")
    return (int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))) if m else None


STEAMWIN_RELAUNCHES = 3  # على جهاز المستخدم: تحديثان (win32 ثم win64) قبل أن يفتح


def steamwin_start(args=(), log=None, _n=0):
    """يشغّل ستيم لويندوز (إن كان يعمل، يمرر له الأمر ويخرج). يعيد Popen.
    بعد تحديثه الذاتي يكتب ستيم «launching Steam...» ثم لا يُفتح تحت Wine (5.137.1 على جهاز المستخدم): يُعاد تشغيله
    بالأمر نفسه حتى يفتح."""
    import subprocess
    if _n == 0:
        steamwin_library_settle()
        steamwin_mode_settle()
        steam_settings_settle()
    if _n == 0 and _steamwin_prepare():  # ستيم مفتوح بالإعدادات القديمة (نافذة سوداء في 5.136.0): يُغلق ويُفتح بالجديدة
        steamwin_shutdown()
    cmd, env = steamwin_command(args)
    out = open(log, "a", encoding="utf-8", errors="replace") if log else subprocess.DEVNULL
    proc = subprocess.Popen(cmd, cwd=steamwin_dir(), env=env, stdout=out, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, start_new_session=True)

    def watch():
        proc.wait()
        time.sleep(8)  # المحدِّث يطلق نسخة جديدة إن نجح؛ أمهلها تكتب «Startup»
        if _n < STEAMWIN_RELAUNCHES and steamwin_quit_after_update():
            steamwin_start(args, log, _n + 1)
    threading.Thread(target=watch, daemon=True).start()
    return proc


# شعار ستيم الرسمي (طلب المستخدم 2026-12-24 بدل كلمة «Steam»): يُستعمل كما هو من خادم Valve نفسه (لا نرسمه ولا
# نعدّله، كما تطلب إرشادات Valve: «Use only approved Valve artwork»)، ويُحفظ مرة. بلا إنترنت تبقى الكلمة.
STEAM_LOGO_URL = "https://store.cloudflare.steamstatic.com/public/shared/images/header/logo_steam.svg"


def steam_logo_file():
    """مسار الشعار المحفوظ إن كان SVG سليماً، وإلا None."""
    p = os.path.join(CACHE_DIR, "steam_logo.svg")
    try:
        with open(p, "rb") as f:
            head = f.read(4096)
    except OSError:
        return None
    return p if b"<svg" in head else None


def fetch_steam_logo():
    """ينزّل الشعار مرة (يُستدعى في خيط)؛ يعيد مساره أو None."""
    if steam_logo_file():
        return steam_logo_file()
    p = os.path.join(CACHE_DIR, "steam_logo.svg")
    try:
        req = urllib.request.Request(STEAM_LOGO_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = r.read(200000)
        if b"<svg" not in data[:4096]:
            return None
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(p + ".part", "wb") as f:
            f.write(data)
        os.replace(p + ".part", p)
    except Exception:
        return None
    return steam_logo_file()
