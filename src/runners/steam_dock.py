# @arabizer-part indent=0
# ================= ستيم المخفي بلا أيقونة في الـDock (الماك) =================
# كل نافذة يفتحها ستيم، ولو إشعاراً لثوانٍ («اكتمل التثبيت»، صديق بدأ لعبة)، يحوّل Wine عمليتها إلى تطبيق عادي، وتبقى أيقونتها في
# الـDock حتى يُغلق ستيم (المستخدم 2026-12-29). ليس في Wine خيار يمنعه، وخيار ستيم لإيقاف الإشعارات يتبع الحساب إلى أجهزته
# الأخرى. أداة النظام lsappinfo تعيد العملية وحدها «بلا أيقونة»، ونوافذها تبقى تعمل. الألعاب لا تُمس: أسماء ستيم وحدها.
_LSAPPINFO = "/usr/bin/lsappinfo"


def _steam_ui_pids(ps):
    """أرقام عمليات ستيم المخفي من ‎ps -axo pid=,command=‎."""
    rx = re.compile(r"^\s*(\d+)\s+(?:.*[\\/])?(%s)(?:\s|\"|$)" % "|".join(re.escape(x) for x in STEAMWIN_UI_EXES), re.I)
    return {int(m.group(1)) for m in map(rx.match, (ps or "").splitlines()) if m}


def _dock_pids(listing):
    """أرقام التطبيقات التي لها أيقونة، من ‎lsappinfo list‎."""
    return {int(p) for p, t in re.findall(r"\bpid\s*=\s*(\d+)[^\n]*?\btype\s*=\s*\"(\w+)\"", listing or "") if t == "Foreground"}


def steam_dock_hide():
    """يزيل أيقونة ستيم المخفي من الـDock إن ظهرت. يعيد عدد ما أُزيل. لا شيء قبل الدخول: نافذة الدخول تحتاج أيقونتها."""
    import subprocess
    run = lambda *a: subprocess.run(a, capture_output=True, text=True, errors="replace", timeout=15).stdout  # noqa: E731
    if sys.platform != "darwin" or not steamwin_logged_in():
        return 0
    try:
        mine = _steam_ui_pids(run("/bin/ps", "-axo", "pid=,command="))
        shown = mine & _dock_pids(run(_LSAPPINFO, "list")) if mine else set()
        for pid in shown:
            run(_LSAPPINFO, "setinfo", "-app", "pid=%d" % pid, "ApplicationType=UIElement")
        if shown:
            left = shown & _dock_pids(run(_LSAPPINFO, "list"))
            _diag("steam dock icon: hid %d of %d" % (len(shown) - len(left), len(shown)))
            return len(shown) - len(left)
    except (OSError, subprocess.SubprocessError) as ex:
        _diag("steam dock icon: %r" % ex)
    return 0


def steam_dock_watch(every=4.0):
    """خيط يبقي ستيم المخفي بلا أيقونة ما دام البرنامج مفتوحاً."""
    if sys.platform != "darwin":
        return

    def loop():
        while True:
            time.sleep(every)
            if steamwin_installed():
                steam_dock_hide()
    threading.Thread(target=loop, daemon=True, name="steam-dock").start()
