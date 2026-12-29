# @arabizer-part indent=0
# ================= إغلاق ستيم المخفي مع البرنامج =================
# ستيم المخفي محرك البرنامج، فلا يبقى بعده (طلب المستخدم 2026-12-29: كان يبقى بأيقونته في شريط القوائم). تغلقه عملية صغيرة
# منفصلة ‎(arabizer.py --steam-exit <رمز>)‎ فلا يتأخر إغلاق البرنامج، وتنتظر اللعبة التي تعمل عبره: إغلاقه يغلقها.
# الملف steam-exit.json يصل بينها وبين تشغيلة البرنامج القادمة: {"id", "state": waiting | closing}.
STEAM_EXIT_AFTER_GAME = 20  # ثوانٍ بعد إغلاق اللعبة: ستيم يرفع حفظها إلى السحابة
STEAM_EXIT_STALE = 90


def _steam_exit_file():
    return os.path.join(CACHE_DIR, "steam-exit.json")


def _steam_exit_read():
    try:
        with open(_steam_exit_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _steam_exit_write(token, state):
    p = _steam_exit_file()
    with open(p + ".new", "w", encoding="utf-8") as f:
        json.dump({"id": token, "state": state, "t": time.time()}, f)
    os.replace(p + ".new", p)


def _steam_exit_clear():
    try:
        os.remove(_steam_exit_file())
    except OSError:
        pass


def steam_exit_begin():
    """آخر ما يفعله البرنامج عند إغلاقه: يترك إغلاق ستيم المخفي للعملية المنفصلة."""
    import signal
    import subprocess
    if sys.platform != "darwin" or not steamwin_installed():  # ستيم المخفي على الماك وحده
        return False
    token = "%d-%d" % (os.getpid(), time.time())
    # الماك يرسل SIGTERM إلى كل ما بدأه التطبيق لحظة إغلاقه، ولو في جلسة مستقلة. التجاهل يورَّث للعملية قبل أن تبدأ
    old = signal.signal(signal.SIGTERM, signal.SIG_IGN)
    try:
        _steam_exit_write(token, "waiting")
        os.makedirs(os.path.join(CACHE_DIR, "logs"), exist_ok=True)
        with open(os.path.join(CACHE_DIR, "logs", "steam_exit.log"), "w", encoding="utf-8") as log:  # آخر إغلاق فقط
            subprocess.Popen([sys.executable, os.path.abspath(sys.modules[steam_exit_begin.__module__].__file__), "--steam-exit",
                              token], env=dict(os.environ, ARABIZER_NO_REDIRECT="1"), stdin=subprocess.DEVNULL, stdout=log,
                             stderr=log, start_new_session=True)
    except OSError as ex:
        _diag("steam exit: %s" % ex)
        return False
    finally:
        signal.signal(signal.SIGTERM, old)
    return True


def steam_exit_main(argv):
    """العملية المنفصلة: تنتظر اللعبة، ثم تغلق ستيم. فُتح البرنامج من جديد ← حذف الملف، فتترك ستيم له."""
    import faulthandler
    token = argv[0] if argv else ""

    def say(text):
        print("%s %s" % (time.strftime("%H:%M:%S"), text), flush=True)
    mine = lambda: _steam_exit_read().get("id") == token  # noqa: E731
    played = False
    while mine() and steamwin_running() and steamwin_game_open():
        played = True
        time.sleep(5)
    end = time.time() + (STEAM_EXIT_AFTER_GAME if played else 0)
    while mine() and time.time() < end:
        time.sleep(1)
    if not mine():
        return 0
    if steamwin_running():
        _steam_exit_write(token, "closing")
        say("closing")
        faulthandler.dump_traceback_later(45, repeat=False, file=sys.stderr)  # علق الإغلاق: يُكتب مكانه في steam_exit.log
        steamwin_stop_client(30)
        if steamwin_running():  # عالق لا يستجيب لأمر الإغلاق، ولا لعبة تعمل: تُغلق بيئته
            say("no answer: force")
            steamwin_kill()
            _diag("steam exit: forced")
        else:
            _diag("steam exit: closed")
    say("done, running: %s" % steamwin_running())
    if mine():
        _steam_exit_clear()
    return 0


def steam_exit_settle(patience=STEAM_EXIT_STALE):
    """قبل استعمال ستيم المخفي: إغلاق ينتظر لعبة يُلغى، وإغلاق بدأ يُنتظر حتى يتم (وإلا بدأت نسختان معاً)."""
    end = time.time() + patience
    while time.time() < end:
        d = _steam_exit_read()
        if d.get("state") != "closing" or time.time() - (d.get("t") or 0) > STEAM_EXIT_STALE:
            break
        time.sleep(0.5)
    _steam_exit_clear()
