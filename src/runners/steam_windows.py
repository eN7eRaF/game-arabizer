# @arabizer-part indent=0
# ================= ستيم لويندوز داخل المشغّل المدمج (الماك) =================
# كثير من ألعاب ستيم (Steamworks) لا تعمل إلا وبرنامج ستيم يعمل معها: Koumajou Remilia تُغلق نفسها، وAmazing Princess Sarah
# تنهار («Callback dispatcher is not initialized»). كما يفعل GameHub وCrossOver: ستيم لويندوز الرسمي في بيئة Wine مشتركة،
# واللعبة تُشغَّل منه (‎-applaunch‎) فتجده. ملفات اللعبة تبقى في مكانها (~/Games/Steam): مكتبة ستيم صغيرة فيها رابط
# لمجلدها وملف appmanifest الذي كتبه SteamCMD. لا شيء من حماية ستيم يُتجاوز: اللاعب يدخل بحسابه في ستيم نفسه.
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
    return os.path.join(CACHE_DIR, "wine-games", "_steam")


def steamwin_library():
    """مكتبة ستيم صغيرة للبرنامج: روابط لمجلدات ألعاب SteamCMD وملفات appmanifest الخاصة بها."""
    return os.path.join(CACHE_DIR, "steam-library")


def steamwin_dir():
    return os.path.join(steamwin_prefix(), "drive_c", "Program Files (x86)", "Steam")


def steamwin_installed():
    return os.path.isfile(os.path.join(steamwin_dir(), "steam.exe"))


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


def steamwin_command(args):
    """(الأمر، البيئة) لتشغيل ستيم لويندوز. الألعاب ترث بيئته: DXVK لـ DirectX 11، وwinhttp/dwmapi لإضافات التعريب."""
    wine, dxvk = builtin_ready()
    env = os.environ.copy()
    env["WINEPREFIX"] = steamwin_prefix()
    env["WINEDLLOVERRIDES"] = "%s=n,b;winhttp=n,b;dwmapi=n,b" % ",".join(DXVK_DLLS)
    env.setdefault("WINEDEBUG", "-all")
    env.setdefault("DXVK_ASYNC", "1")
    env.setdefault("MVK_CONFIG_LOG_LEVEL", "1")
    wine_no_debugger(env)
    return [wine, os.path.join(steamwin_dir(), "steam.exe")] + STEAMWIN_CEF + list(args), env


def _steamwin_prepare():
    """DXVK والخطوط في بيئة ستيم (كما في بيئة كل لعبة)."""
    import shutil
    r = builtin_ready()
    if not r:
        return
    win = os.path.join(steamwin_prefix(), "drive_c", "windows")
    for arch, sub in (("x64", "system32"), ("x32", "syswow64")):
        if os.path.isdir(os.path.join(win, sub)):
            for n in DXVK_DLLS:
                try:
                    shutil.copyfile(os.path.join(r[1], arch, n + ".dll"), os.path.join(win, sub, n + ".dll"))
                except OSError:
                    pass
    wine_copy_fonts(steamwin_prefix())


def install_steamwin(progress=None, step=print):
    """يثبّت ستيم لويندوز الرسمي في بيئة مشتركة (مرة واحدة)."""
    r = builtin_ready()
    if not r:
        raise RuntimeError("المشغّل المدمج غير مجهّز")
    wine = r[0]
    env = os.environ.copy()
    env["WINEPREFIX"] = steamwin_prefix()
    env["WINEDEBUG"] = "-all"
    wine_no_debugger(env)
    os.makedirs(steamwin_prefix(), exist_ok=True)
    if not os.path.isfile(os.path.join(steamwin_prefix(), "system.reg")):
        step("⏳ تجهيز بيئة ستيم...")
        _run([wine, "wineboot", "-i"], 900, env)
    setup = os.path.join(CACHE_DIR, "downloads", "SteamSetup.exe")
    step("⏳ تحميل ستيم لويندوز من Valve...")
    download(STEAMWIN_SETUP_URL, setup, progress)
    with open(setup, "rb") as f:
        if f.read(2) != b"MZ":
            raise RuntimeError("ملف تثبيت ستيم المحمّل غير صالح")
    step("⏳ تثبيت ستيم لويندوز...")
    _run([wine, setup, "/S"], 900, env)
    _run([os.path.join(os.path.dirname(wine), "wineserver"), "-w"], 300, env)
    if not steamwin_installed():
        raise RuntimeError("لم يكتمل تثبيت ستيم لويندوز")
    _steamwin_prepare()


def steamwin_set_user(user):
    """اسم الحساب مكتوب مسبقاً في نافذة دخول ستيم لويندوز (AutoLoginUser)، فيبقى مسح رمز QR أو الموافقة فقط."""
    r = builtin_ready()
    if not r or not user:
        return
    env = os.environ.copy()
    env["WINEPREFIX"] = steamwin_prefix()
    env["WINEDEBUG"] = "-all"
    _run([r[0], "reg", "add", r"HKCU\Software\Valve\Steam", "/v", "AutoLoginUser", "/d", user, "/f"], 60, env)


def steamwin_adopt(game_dir, appid):
    """يضع لعبة SteamCMD في مكتبة ستيم بلا نقلها. يعيد True إن تغيّر libraryfolders.vdf (يجب أن يكون ستيم مغلقاً)."""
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
        os.symlink(os.path.abspath(game_dir), link)
    dst = os.path.join(apps, "appmanifest_%s.acf" % appid)
    if not os.path.isfile(dst):
        with open(dst, "w", encoding="utf-8") as f:
            f.write(vdf_dump({"AppState": st}))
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


def steamwin_shutdown():
    """يغلق ستيم لويندوز (وينتظر إغلاق كل ما في بيئته) قبل تعديل مكتبته."""
    cmd, env = steamwin_command(["-shutdown"])
    _run(cmd, 60, env)
    _run([os.path.join(os.path.dirname(cmd[0]), "wineserver"), "-w"], 90, env)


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


def steamwin_start(args=(), log=None):
    """يشغّل ستيم لويندوز (إن كان يعمل، يمرر له الأمر ويخرج). يعيد Popen."""
    import subprocess
    _steamwin_prepare()
    cmd, env = steamwin_command(args)
    out = open(log, "a", encoding="utf-8", errors="replace") if log else subprocess.DEVNULL
    return subprocess.Popen(cmd, cwd=steamwin_dir(), env=env, stdout=out, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, start_new_session=True)


def steamwin_launch(root, appid, log=None):
    """يشغّل لعبة ستيم من ستيم لويندوز: يضعها في مكتبته (يغلقه أولاً إن احتاج)، ثم ‎-applaunch‎."""
    if not steamwin_registered(appid):
        steamwin_shutdown()
        steamwin_adopt(root, appid)
    return steamwin_start(["-silent", "-applaunch", str(appid)], log)
