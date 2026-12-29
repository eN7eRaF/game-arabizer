# @arabizer-part indent=0
# ================= ستيم المخفي خارج دردشة الأصدقاء =================
# كل نافذة يفتحها ستيم المخفي (مكالمة صديق، رسالة) تُظهر أيقونته في الـDock وتبقى. دردشة الأصدقاء في نافذة من البرنامج
# (steam_chat.py)، فيخرج هو منها بأمره الرسمي «غير متصل». الأمر للجلسة وحدها ولا يُحفظ في الحساب، فيُرسل بعد كل دخول.
STEAM_QUIET_URL = "steam://friends/status/offline"


def steam_url_send(url, patience=20):
    """يرسل أمر steam:// إلى ستيم المخفي وهو يعمل: "ok"، أو "refused" لا يعرفه، أو "" لم يستلمه."""
    steam_boot_wait()
    before = len(_steamwin_log_read("console_log.txt", 0))
    # ‎-silent‎: إن أُغلق ستيم للتو بدأ بهذا الأمر، وبلاه يفتح نافذته الكاملة وأيقوناتها في الـDock
    steamwin_start(["-silent", url], os.path.join(CACHE_DIR, "logs", "steamwin.log"))
    end, got = time.time() + patience, ""
    while not got and time.time() < end:
        time.sleep(1)
        got = steam_url_result(_steamwin_log_read("console_log.txt", 0)[before:], url)
    if got == "ok":  # الرفض يُكتب بعد الاستلام مباشرة
        time.sleep(1)
        got = steam_url_result(_steamwin_log_read("console_log.txt", 0)[before:], url)
    return got


def steam_quiet_step(prev):
    """خطوة المراقب: حين يصير ستيم المخفي داخلاً بحسابك يُخرج من الدردشة. يعيد الحالة التي تُقارن بها الخطوة التالية."""
    now = steamwin_session()[0]
    if now != "ready" or prev == "ready":
        return now
    got = steam_url_send(STEAM_QUIET_URL)  # واجهته قد لا تكون جاهزة بعد دخوله مباشرة: يُعاد في الخطوة التالية
    _diag("steam quiet: %s" % (got or "no answer"))
    return "ready" if got == "ok" else ""


def steam_quiet_watch(every=5):
    if sys.platform != "darwin":  # ستيم المخفي على الماك وحده
        return

    def loop():
        prev = ""
        steam_exit_settle()  # أول ما يُلغى: إغلاق ينتظر لعبة من التشغيلة السابقة
        while True:
            time.sleep(every)
            try:
                prev = steam_quiet_step(prev) if steamwin_installed() else ""
            except Exception as ex:  # noqa — لا يوقف البرنامج
                _diag("steam quiet: %r" % ex)
    threading.Thread(target=loop, daemon=True, name="steam-quiet").start()
