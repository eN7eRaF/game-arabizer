# @arabizer-part indent=0
# ================= إغلاق ستيم المخفي قبل أن ينتهي البرنامج =================
# حين تنتهي عملية البرنامج يقتل الماك كل ما بدأته (SIGTERM)، ولو في جلسة مستقلة. فستيم كان يموت بلا إغلاق سليم، ويترك عملية
# winedevice.exe يتيمة كل مرة (29 منها على جهاز المستخدم في يومين، 2026-12-29)، ولا تستطيع عملية منفصلة إغلاقه بعده: أمرها
# يبدأ ستيم جديداً. لذلك يغلقه البرنامج نفسه بعد إخفاء نافذته وقبل أن ينتهي.
_WINE_SYSTEM = frozenset(("winedevice", "services", "explorer", "plugplay", "svchost", "rpcss", "conhost", "tabtip", "wineboot", "start",
                          "winemenubuilder", "steam", "steamwebhelper", "steamservice", "steamerrorreporter",
                          "steamerrorreporter64", "gameoverlayui", "gameoverlayui64"))


def steam_orphans(ps, opened, root):
    """عمليات Wine الباقية من بيئة ستيم بعد إغلاقه. ps: أسطر «pid command»، opened: ‎{pid: ملفات برنامجه}‎، root: مجلد Wine
    الخاص بستيم. برنامج آخر يعمل بها (لعبة) ← لا شيء: خدماتها له."""
    out = []
    for ln in ps.splitlines():
        m = re.match(r"\s*(\d+)\s+(.*)", ln)
        exe = m and re.search(r"([^\\/]+)\.exe\b", m.group(2), re.I)
        if not exe or not any(f.startswith(root + os.sep) for f in opened.get(int(m.group(1)), ())):
            continue
        if exe.group(1).lower() not in _WINE_SYSTEM:
            return []
        out.append(int(m.group(1)))
    return out


def steamwin_sweep():
    """ينهي ما بقي من بيئة ستيم وهو مغلق. يعيد عدد ما أُنهي."""
    import signal
    import subprocess
    if sys.platform != "darwin" or steamwin_running() or steamwin_game_open():
        return 0

    def out(cmd):
        return subprocess.run(cmd, capture_output=True, timeout=20).stdout.decode("utf-8", "replace")
    try:
        ps = "\n".join(x for x in out(["ps", "-axo", "pid,command"]).splitlines() if ".exe" in x.lower())
        pids = re.findall(r"(?m)^\s*(\d+)", ps)
        opened, pid = {}, 0
        for ln in out(["/usr/sbin/lsof", "-a", "-d", "txt", "-p", ",".join(pids), "-Fpn"]).splitlines() if pids else ():
            if ln[:1] == "p":
                pid = int(ln[1:])
            elif ln[:1] == "n":
                opened.setdefault(pid, []).append(ln[1:])
        found = steam_orphans(ps, opened, os.path.realpath(_steamwin_wine_dir()))
    except (OSError, ValueError, subprocess.SubprocessError) as ex:
        _diag("steam sweep: %r" % ex)
        return 0
    for p in found:
        try:
            os.kill(p, signal.SIGKILL)
        except OSError:
            pass
    if found:
        _diag("steam sweep: %d" % len(found))
    return len(found)


def steam_close():
    """يغلق ستيم المخفي بأمره الرسمي (يحفظ ويزامن)، ويُنهيه إن علق، ولا يترك شيئاً من بيئته."""
    if steamwin_running():
        t0 = time.time()
        steamwin_stop_client(15)
        stuck = steamwin_running()
        if stuck:
            steamwin_kill()
        _diag("steam close: %s in %.1fs" % ("forced" if stuck else "ok", time.time() - t0))
    steamwin_sweep()


def steam_close_at_quit(app, limit=45):
    """آخر ما يفعله البرنامج، ونافذته مغلقة. يعيد True إن فتحه اللاعب من جديد أثناء ذلك: يُفتح بعد أن ينتهي."""
    if sys.platform != "darwin" or not steamwin_installed() or not steamwin_running():
        return False
    mac_accessory_mode(True)  # تختفي أيقونته من الـDock مع نافذته
    again = []
    app.applicationStateChanged.connect(lambda s: getattr(s, "name", "") == "ApplicationActive" and again.append(1))
    t = threading.Thread(target=steam_close, daemon=True)
    t.start()
    end = time.time() + limit
    while t.is_alive() and time.time() < end:
        app.processEvents()
        time.sleep(0.05)
    return bool(again)
