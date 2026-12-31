# @arabizer-part indent=0
# ---------------- إلغاء تثبيت ألعاب تطبيق ستيم (الماك وويندوز) من داخل البرنامج ----------------
# ستيم يحفظ في ذاكرته ما هو مثبت ويكتبه عند إغلاقه، فيُغلق أولاً (إن كان مفتوحاً)، ثم يُنقل مجلد اللعبة إلى سلة المهملات
# ويُزال سجلها (appmanifest)، ثم يُفتح ستيم من جديد كما كان: يراها غير مثبتة، ولا تظهر نافذة منه.

def steam_app_manifest(path, appid):
    """سجل اللعبة في مكتبة تطبيق ستيم إن كان مجلدها هو مجلده فعلاً (steamapps/common/<installdir>)، أو None."""
    p = os.path.abspath(path)
    sa = os.path.dirname(os.path.dirname(p))
    mp = os.path.join(sa, "appmanifest_%s.acf" % appid)
    if os.path.basename(sa).lower() != "steamapps" or os.path.basename(os.path.dirname(p)).lower() != "common":
        return None
    try:
        with open(mp, encoding="utf-8", errors="replace") as f:
            st = vdf_load(f.read()).get("AppState") or {}
    except OSError:
        return None
    return mp if (st.get("installdir") or "").lower() == os.path.basename(p).lower() else None


def steam_app_running():
    """تطبيق ستيم نفسه (لا ستيم لويندوز المخفي) مفتوح؟"""
    import subprocess
    try:
        if os.name == "nt":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq steam.exe", "/NH"], capture_output=True, text=True,
                               timeout=15, creationflags=0x08000000)
            return "steam.exe" in (r.stdout or "").lower()
        r = subprocess.run(["ps", "-axo", "comm"], capture_output=True, text=True, timeout=10)
        return any(os.path.basename(x.strip()) == "steam_osx" for x in (r.stdout or "").splitlines())
    except Exception:  # noqa
        return False


def _steam_app_exe():
    """steam.exe على ويندوز، أو None."""
    return next((os.path.join(r, "steam.exe") for r in steam_roots() if os.path.isfile(os.path.join(r, "steam.exe"))), None)


def steam_app_quit(wait=30, sleep=time.sleep):
    """يطلب من ستيم الإغلاق كما تغلقه أنت (لا إنهاء بالقوة). True إن أُغلق."""
    import subprocess
    try:
        if os.name == "nt":
            exe = _steam_app_exe()
            if not exe:
                return False
            subprocess.Popen([exe, "-shutdown"])
        else:
            subprocess.run(["/usr/bin/osascript", "-e", 'tell application id "com.valvesoftware.steam" to quit'],
                           capture_output=True, timeout=30)
    except Exception as ex:  # noqa
        _diag("steam quit: %r" % ex)
    for _ in range(wait):
        if not steam_app_running():
            return True
        sleep(1)
    return False


def steam_app_reopen():
    """يفتح ستيم في الخلفية بلا نافذة."""
    import subprocess
    try:
        if os.name == "nt":
            subprocess.Popen([_steam_app_exe(), "-silent"])
        else:
            subprocess.run(["/usr/bin/open", "-g", "-b", "com.valvesoftware.steam", "--args", "-silent"],
                           capture_output=True, timeout=30)
    except Exception as ex:  # noqa
        _diag("steam reopen: %r" % ex)


def steam_app_uninstall(path, appid, trash=None):
    """يعيد None إن أُلغي تثبيتها، أو رسالة الخطأ. "STEAM": لا يمكن من هنا (لينكس وستيم دك: إغلاق ستيم يغلق الجهاز كله)."""
    mp = steam_app_manifest(path, appid)
    if IS_LINUX or not mp:
        return "STEAM"
    was = steam_app_running()
    if was and not steam_app_quit():
        return "Steam مفتوح ولم يُغلق (قد تكون لعبة تعمل عبره). أغلقه ثم أعد المحاولة."
    try:
        err = (trash or move_to_trash)(os.path.abspath(path))
        if err:
            return "تعذر نقل ملفات اللعبة إلى سلة المهملات:\n%s" % err
        try:
            os.remove(mp)
        except OSError as ex:
            return "نُقلت الملفات، وبقي سجل اللعبة في Steam: %s" % ex
        return None
    finally:
        if was:
            steam_app_reopen()
