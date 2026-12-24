# @arabizer-part indent=0
# ================= ألعاب ستيم الخاصة بويندوز على الماك: SteamCMD =================
# برنامج ستيم على الماك يرفض تثبيت لعبة بلا نسخة ماك. SteamCMD (أداة Valve الرسمية) يحمّل نسخة ويندوز
# بخيار SteamCmdForcePlatformType، ثم تعمل بالمشغّل المدمج (Wine). الدخول أول مرة في نافذة Terminal:
# اللاعب يكتب كلمة المرور ورمز Steam Guard في SteamCMD نفسه، والبرنامج لا يراها ولا يحفظها؛
# SteamCMD يحتفظ بالدخول، فالبرنامج بعدها يمرر اسم الدخول فقط.
STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd_osx.tar.gz"
_SCMD_PROGRESS = re.compile(r"Update state \(0x[0-9a-f]+\) (\w[\w ]*?), progress: [\d.]+ \((\d+) / (\d+)\)", re.I)
_SCMD_LOGIN_BAD = re.compile(r"FAILED \((Invalid Password|InvalidPassword|Two-factor|Account Logon Denied|"
                             r"Rate Limit|Invalid Login)|Cached credentials not found|password:|Steam Guard code", re.I)
_SCMD_ERRORS = (("No subscription", "حسابك لا تملك هذه اللعبة في ستيم (أو أنها تجربة لا تُحمَّل بـ SteamCMD)."),
                ("Disk write failure", "تعذّرت الكتابة على القرص: تأكد من المساحة الفارغة ثم استأنف التحميل."),
                ("Not enough disk space", "لا توجد مساحة كافية على القرص لهذه اللعبة."),
                ("Missing configuration", "ستيم لا يوفّر نسخة ويندوز من هذه اللعبة للتحميل."),
                ("Invalid platform", "ستيم لا يوفّر نسخة ويندوز من هذه اللعبة للتحميل."),
                ("No connection", "لا يوجد اتصال بخوادم ستيم: تأكد من الإنترنت ثم استأنف."))


def steamcmd_dir():
    return os.path.join(CACHE_DIR, "steamcmd")


def steamcmd_path():
    p = os.path.join(steamcmd_dir(), "steamcmd.sh")
    return p if os.path.isfile(p) else None


def steamcmd_user():
    """اسم الدخول (لا كلمة المرور) الذي كتبه اللاعب في نافذة الدخول."""
    try:
        with open(os.path.join(steamcmd_dir(), "user.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def steam_needs_windows_copy(g):
    """لعبة ستيم بلا نسخة ماك على الماك: برنامج ستيم يرفض تثبيتها، فتُحمَّل نسخة ويندوز بـ SteamCMD."""
    w = g.get("works") or []
    return sys.platform == "darwin" and g.get("store") == "steam" and "windows" in w and "mac" not in w


def uses_steamworks(root):
    """هل اللعبة تستخدم Steamworks (steam_api.dll أو steam_api64.dll)؟ كثير منها يُغلق نفسه بلا برنامج ستيم."""
    for dp, ds, fs in os.walk(root):
        if dp[len(root):].count(os.sep) > 4:
            ds[:] = []
            continue
        if any(f.lower() in ("steam_api.dll", "steam_api64.dll") for f in fs):
            return True
    return False


def install_steamcmd(progress=None, step=print):
    """ينزّل SteamCMD للماك (حوالي 4 ميغابايت، مرة واحدة)، ثم يشغّله مرة ليحدّث نفسه."""
    step("⏳ تحميل SteamCMD من Valve...")
    arc = download(STEAMCMD_URL, os.path.join(CACHE_DIR, "downloads", "steamcmd_osx.tar.gz"), progress)
    d = steamcmd_dir()
    safe_extract(arc, d)
    try:
        os.remove(arc)
    except OSError:
        pass
    sh = os.path.join(d, "steamcmd.sh")
    if not os.path.isfile(sh):
        raise RuntimeError("لم يكتمل تثبيت SteamCMD")
    for n in ("steamcmd.sh", "steamcmd"):
        try:
            os.chmod(os.path.join(d, n), 0o755)
        except OSError:
            pass
    _run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", d], 120)
    step("⏳ SteamCMD يحدّث نفسه (أول مرة فقط)...")
    _run([sh, "+quit"], 900)


def steamcmd_login_script():
    """ملف ‎.command‎ يفتحه Terminal: يسأل اسم الدخول ويشغّل SteamCMD ليكتب اللاعب كلمة المرور فيه بنفسه."""
    import shlex
    d = steamcmd_dir()
    f = os.path.join(d, "دخول ستيم.command")
    body = """#!/bin/bash
clear
echo "دخول ستيم لمعرّب الألعاب — مرة واحدة فقط"
echo "كلمة المرور ورمز Steam Guard تكتبها هنا في SteamCMD نفسه، والبرنامج لا يراها ولا يحفظها."
echo
read -r -p "اسم الدخول في ستيم (اسم الحساب لا البريد): " u
[ -z "$u" ] && exit 1
printf '%%s' "$u" > %(user)s
%(sh)s +login "$u" +quit
echo
echo "انتهى. أغلق هذه النافذة وارجع إلى معرّب الألعاب واضغط «متابعة»."
""" % {"user": shlex.quote(os.path.join(d, "user.txt")), "sh": shlex.quote(os.path.join(d, "steamcmd.sh"))}
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(body)
    os.chmod(f, 0o755)
    return f


def _scmd_popen(cmd, **kw):
    import subprocess
    return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace", bufsize=1, **kw)


def steamcmd_logged_in(user, popen=None, timeout=90):
    """هل يحتفظ SteamCMD بدخول هذا الحساب؟ يُجرَّب بلا كلمة مرور (الإدخال مغلق فلا ينتظر شيئاً)."""
    sh = steamcmd_path()
    if not user or not sh:
        return False
    p = (popen or _scmd_popen)([sh, "+login", user, "+quit"])
    ok = False
    t0 = time.time()
    for line in p.stdout:
        if _SCMD_LOGIN_BAD.search(line):
            ok = False
            break
        if re.search(r"Logging in user .*\.\.\.OK|Waiting for user info\.\.\.OK", line):
            ok = True
        if time.time() - t0 > timeout:
            break
    try:
        p.terminate()
    except Exception:  # noqa
        pass
    return ok


def steamcmd_download(j, stop, progress=None, log=print, popen=None):
    """يحمّل نسخة ويندوز من لعبة ستيم إلى j["dest"]. يرفع DlStopped عند الإيقاف (SteamCMD يكمل لاحقاً من حيث
    توقف)، وStoreError برسالة للاعب، ورسالة StoreError("LOGIN") حين يحتاج الدخول من جديد."""
    sh, user = steamcmd_path(), steamcmd_user()
    if not sh or not user:
        raise StoreError("LOGIN")
    dest = j["dest"]
    os.makedirs(dest, exist_ok=True)
    cmd = [sh, "+@sSteamCmdForcePlatformType", "windows", "+force_install_dir", dest,
           "+login", user, "+app_update", str(j["id"]), "+quit"]
    p = (popen or _scmd_popen)(cmd)
    err = None
    ok = False
    last_t = 0.0
    try:
        for line in p.stdout:
            if stop():
                raise DlStopped()
            line = line.strip()
            m = _SCMD_PROGRESS.search(line)
            if m:
                a, b = int(m.group(2)), int(m.group(3))
                if progress and b:
                    progress(a, b)
                if time.time() - last_t > 5:
                    last_t = time.time()
                    log("SteamCMD: %s %d%%" % (m.group(1), a * 100 // max(b, 1)))
                continue
            if _SCMD_LOGIN_BAD.search(line):
                err = "LOGIN"
                break
            if line.startswith("Success!") and "fully installed" in line:
                ok = True
            elif line.startswith("ERROR!"):
                err = next((t for k, t in _SCMD_ERRORS if k.lower() in line.lower()),
                           "SteamCMD لم يكمل التحميل: %s" % line[:160])
    except DlStopped:
        try:
            p.terminate()
            p.wait(timeout=10)
        except Exception:  # noqa
            try:
                p.kill()
            except Exception:  # noqa
                pass
        raise
    rc = p.wait()
    if err == "LOGIN":
        try:
            p.terminate()
        except Exception:  # noqa
            pass
        raise StoreError("LOGIN")
    if err or not ok:
        raise StoreError(err or "SteamCMD توقف قبل اكتمال التحميل (الرمز %s). استأنف التحميل." % rc)
    return dest
