# @arabizer-part indent=0
# ================= جلسة ستيم لويندوز: حالتها وخطوات التشغيل من سجلات ستيم نفسه =================
# ستيم تحت Wine يحتاج 45–60 ثانية من بدئه حتى يستقبل الأوامر («System startup time» في console_log)، ثم يمر تشغيل
# اللعبة بخطوات يكتبها سطراً سطراً («GameAction … LaunchApp changed task to …»). البرنامج كان ينتظر 25 ثانية ثم يعيد
# تشغيل ستيم بلا دليل: على جهاز المستخدم (5.155.0، 2026-12-27) وصل ‎-shutdown‎ مع ‎-applaunch‎ في الثانية نفسها فأغلق
# ستيم نفسه وسط التشغيل، وصار التشغيل 3 دقائق بدل دقيقة. هنا: الحالة تُقرأ من السجلات، واللاعب يراها على زر «العب»،
# وستيم لا يُعاد تشغيله إلا إن صمتت سجلاته كلها (عالق فعلاً، كما في 5.139.0).
STEAM_STATES = {
    "stopped": "Steam متوقف",
    "updating": "Steam يحدّث نفسه",
    "starting": "Steam يبدأ",
    "connecting": "Steam يتصل بحسابك",
    "ready": "Steam جاهز",
    "offline": "Steam بلا اتصال",
    "offline_mode": "Steam جاهز للّعب بلا اتصال",
}
# خطوات تشغيل اللعبة كما يسمّيها ستيم في console_log، بترتيبها على جهاز المستخدم
STEAM_TASKS = {
    "CheckShaderDepotManifest": "Steam يتحقق من ملفات اللعبة",
    "RunningInstallScript": "Steam يجهّز مكونات اللعبة",
    "SynchronizingCloud": "مزامنة الحفظ السحابي",
    "SynchronizingStats": "مزامنة الإنجازات",
    "SynchronizingControllerConfig": "إعداد يد التحكم",
    "CreatingProcess": "Steam يشغّل اللعبة",
    "WaitingGameWindow": "بانتظار نافذة اللعبة",
}
STEAM_CANCEL_AFTER = 15  # ثانية: قبلها زر «العب» يعرض الخطوة وحدها، وبعدها المدة ويصير زر إلغاء
_STEAM_CONN_RE = re.compile(r"^\[([^\]]+)\] \[([A-Za-z ]+), \d+, \d+\]", re.M)
_STEAM_LOGS = ("console_log.txt", "connection_log.txt", "bootstrap_log.txt")


def _steamwin_log_path(name):
    return os.path.join(steamwin_dir(), "logs", name)


def _steamwin_log_size(name="console_log.txt"):
    try:
        return os.path.getsize(_steamwin_log_path(name))
    except OSError:
        return 0


def _steamwin_log_read(name, since=None, tail=65536):
    """نص السجل من الموضع since، أو آخر tail بايت منه."""
    try:
        with open(_steamwin_log_path(name), "rb") as f:
            if since is None:
                f.seek(0, 2)
                since = max(0, f.tell() - tail)
            f.seek(since)
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def _steam_last_session(console, bootstrap, started=""):
    """(سطور آخر جلسة في console_log، وقت بدئها). السطور فارغة إن بدأت تشغيلة أحدث منها ولم تكتب شيئاً بعد: بشهادة
    bootstrap_log، أو وقت بدء العملية نفسها (started) قبل أن تكتب في أي سجل."""
    i = console.rfind("Client version:")  # أول سطر تكتبه كل تشغيلة
    began = console[console.rfind("[", 0, i) + 1:i].split("]")[0] if i >= 0 else ""
    j = bootstrap.rfind("] Startup - Steam Client launched")  # يُكتب قبل أي سطر في console_log
    booted = bootstrap[bootstrap.rfind("[", 0, j) + 1:j] if j >= 0 else ""
    return "" if max(booted, started) > began else console[max(i, 0):], began


def steam_boot_done(console, bootstrap, started=""):
    """هل نفّذ ستيم أمر بدئه؟ يكتبه ExecCommandLine بعد اكتمال البدء بثانية. أمر يسبقه يجعل ستيم يعدّ أمر بدئه تشغيلاً
    ثانياً فيُظهر نافذته وأيقونته. وسطر النافذة الرئيسية بعده بثوانٍ احتياط لجلسة لم تكتبه."""
    session = _steam_last_session(console, bootstrap, started)[0]
    i = session.find("System startup time:")
    return i >= 0 and ("ExecCommandLine:" in session[i:] or "STARTUP main window" in session[i:])


def steam_boot_wait(patience=60, cancelled=None, step=None):
    """قبل كل أمر يُرسل إلى ستيم المخفي: ينتظر أن ينهي بدأه إن كان يبدأ الآن. step(نص) تُستدعى إن انتظرنا."""
    end = time.time() + patience
    while time.time() < end and not (cancelled and cancelled()) and steamwin_running() and not steam_boot_done(
            _steamwin_log_read("console_log.txt", 0), _steamwin_log_read("bootstrap_log.txt", tail=8192), steamwin_started()):
        if step:  # السجل كاملاً: بعد ساعات من العمل يبعد سطر البدء عن آخر السجل
            step(STEAM_STATES["starting"])
        time.sleep(0.5)


def steam_session_state(console, connection, bootstrap, running, started=""):
    """حالة جلسة ستيم (مفتاح في STEAM_STATES) من أواخر سجلاته الثلاثة. «ready» = بدأ كاملاً (يستقبل الأوامر) ودخل الحساب."""
    if not running:
        return "stopped"
    last = (bootstrap.strip().splitlines() or [""])[-1]
    if "Downloading update" in last:
        return "updating"
    session, began = _steam_last_session(console, bootstrap, started)
    if "System startup time:" not in session:
        return "starting"  # تشغيلة أحدث من آخر جلسة في console_log، أو جلسة لم يكتمل بدؤها
    state = ""
    for m in _STEAM_CONN_RE.finditer(connection):
        if m.group(1) >= began:  # سطور الجلسة السابقة («Logged Off» عند إغلاقها) ليست حالة هذه
            state = m.group(2)
    return {"Logged On": "ready", "Logged Off": "offline"}.get(state, "connecting")


def steamwin_session():
    """حالة ستيم لويندوز الآن: (المفتاح، النص للاعب)."""
    key = steam_session_state(_steamwin_log_read("console_log.txt"), _steamwin_log_read("connection_log.txt"),
                              _steamwin_log_read("bootstrap_log.txt", tail=8192), steamwin_running(), steamwin_started())
    if key in ("connecting", "offline") and steamwin_offline_now():
        key = "offline_mode"
    return key, STEAM_STATES[key]


def steamwin_kicked():
    """فتح اللاعب تطبيق ستيم على الجهاز نفسه، ففصل خادم ستيم حسابه من النسخة المخفية ‎(Session Replaced)‎. وهي لا تعود
    وحدها أبداً («not auto reconnecting»)."""
    if steamwin_session()[0] != "offline":
        return False
    last = [x for x in _steamwin_log_read("connection_log.txt", tail=8192).splitlines() if "ConnectionDisconnected(" in x]
    return bool(last) and "Session Replaced" in last[-1]


def steamwin_reconnect():
    """قبل تشغيل لعبة أو تنزيلها: النسخة المفصولة، أو التي في وضع بلا اتصال، تُغلق ليبدأ ستيم ويدخل من جديد. لا تُغلق
    ولعبة تعمل عبرها."""
    if steamwin_switch(False):
        return True
    if not steamwin_kicked() or steamwin_game_open():
        return False
    steamwin_shutdown()
    return True


def steam_launch_progress(console_new, appid):
    """أين وصل تشغيل اللعبة، مما كتبه ستيم في console_log منذ أُرسل الأمر: («waiting»، "") لم يصله الأمر بعد،
    («task»، الخطوة)، («running»، الخطوة) بدأت عملية اللعبة، («failed»، رمز الخطأ) رفض ستيم تشغيلها، («cloud»، السبب)
    توقف عند السحابة وينتظر جواباً (cloudconflict أو syncfailed أو pendingcloudsessions)."""
    m = re.search(r"-applaunch %s\b" % re.escape(str(appid)), console_new)
    if not m:
        return "waiting", ""
    i = m.start()
    tag = "GameAction [AppID %s," % appid
    task, phase = "", "task"
    for ln in console_new[i:].splitlines():
        if tag in ln:
            m = re.search(r"LaunchApp failed with (\w+)", ln)
            if m:
                return "failed", m.group(1)
            m = re.search(r'LaunchApp waiting for user response to SynchronizingCloud "(\w+)"', ln)
            if m:
                phase, task = "cloud", m.group(1)
            m = re.search(r"LaunchApp changed task to (\w+)", ln)
            if m:
                phase, task = "task", m.group(1)
                if task == "Completed":
                    phase = "running"
        elif "Game process added : AppID %s " % appid in ln:
            phase = "running"
    return phase, task


def steamwin_launch(root, appid, log=None, step=None, patience=300, stuck=75, cancelled=None):
    """يشغّل اللعبة عبر ستيم (_steamwin_launch) متصلاً، أو بلا اتصال إن اختاره اللاعب لها أو انقطع الإنترنت."""
    why, tell = steam_offline_reason(lib_get(root)), step or (lambda text: None)
    if why == "no-internet":
        tell("لا إنترنت: تعمل بلا اتصال")
    if not steamwin_switch(why, tell) and not why:
        steamwin_reconnect()
    try:
        wolf_wine_softmode(root)  # كما يضبطه التشغيل عبر Wine مباشرة
    except OSError:
        pass
    with steam_mode(why):
        return _steamwin_launch(root, appid, log, step, patience, stuck, cancelled, why)


def _steamwin_launch(root, appid, log, step, patience, stuck, cancelled, offline):
    """يشغّل لعبة ستيم من ستيم لويندوز: يضعها في مكتبته (يغلقه أولاً إن احتاج)، يرسل ‎-applaunch‎، ثم يتابع في سجلات ستيم
    حتى تبدأ عملية اللعبة. step(نص) تُستدعى عند كل خطوة جديدة (لزر «العب»).
    الأمر يُرسل مرة واحدة وستيم ينفّذه حين يكتمل بدؤه. يُعاد تشغيل ستيم مرة واحدة فقط إن لم يصله الأمر وصمتت سجلاته
    كلها stuck ثانية. cancelled() صحيحة ← يُغلق ستيم (وإلا نفّذ الأمر المرسل لاحقاً) ويعيد None.
    RuntimeError إن رفض ستيم تشغيل اللعبة، أو لم يصله الأمر خلال patience ثانية."""
    appid = str(appid)
    if not steamwin_registered(appid):
        steamwin_shutdown()
        steamwin_adopt(root, appid)
    args = ["-silent", "-applaunch", appid]
    since = _steamwin_log_size()
    told = []

    def tell(text):
        if step and text and text not in told:
            told.append(text)
            step(text)
    steam_boot_wait(cancelled=cancelled, step=tell)
    if cancelled and cancelled():  # أُلغي قبل إرسال الأمر
        steamwin_stop_client()
        return None
    if log:  # السجل مشترك بين ألعاب ستيم: علامة تقول أي لعبة بدأت هنا (ue_crash_reporter_runs)
        try:
            with open(log, "a", encoding="utf-8") as f:
                f.write("[arabizer] steam before launch: %s%s\n" % (
                    steamwin_session()[0], ", offline: " + offline if offline else ""))
                f.write("[arabizer] applaunch %s %s @%d\n" % (appid, os.path.basename(os.path.abspath(root)), time.time()))
        except OSError:
            pass
    proc = steamwin_start(args, log)
    sizes = lambda: tuple(_steamwin_log_size(n) for n in _STEAM_LOGS)  # noqa: E731
    t0 = quiet_since = time.time()
    seen, restarted = sizes(), False
    while time.time() - t0 < patience:
        if cancelled and cancelled():
            steamwin_stop_client()
            return None
        phase, task = steam_launch_progress(_steamwin_log_read("console_log.txt", since), appid)
        if phase == "failed" and offline:
            raise RuntimeError("Steam رفض تشغيلها بلا اتصال (%s). شغّلها مرة والإنترنت متصل، ثم تعمل بعدها بلا اتصال." % task)
        if phase == "failed":
            raise RuntimeError("Steam رفض تشغيل اللعبة (%s). افتح Steam وتأكد أن اللعبة في حسابك ومحدّثة." % task)
        if phase == "cloud":  # نافذته مخفية: السؤال يُعرض في برنامجنا، والتشغيل يُعاد بعد الجواب
            steamwin_stop_client()
            if task == "cloudconflict":
                raise SteamCloudConflict(appid)
            raise RuntimeError(STEAM_CLOUD_WAITS.get(task) or "توقف Steam عند مزامنة حفظك (%s)." % task)
        if phase == "running":
            break
        now = sizes()
        if now != seen:
            seen, quiet_since = now, time.time()
        if phase == "task":
            tell(STEAM_TASKS.get(task) or "Steam يجهّز اللعبة")
        else:
            tell(steamwin_session()[1])
            if not restarted and time.time() - quiet_since >= stuck:
                restarted = True
                if log:
                    try:
                        with open(log, "a", encoding="utf-8") as f:
                            f.write("[arabizer] steam silent for %ds without taking the command: restart\n" % stuck)
                    except OSError:
                        pass
                steamwin_shutdown()
                proc = steamwin_start(args, log)
                quiet_since = time.time()
        time.sleep(1)
    else:
        if phase == "waiting":
            raise RuntimeError("Steam لم يستجب خلال %d دقائق (حالته: %s). تحقق من اتصالك بالإنترنت، ثم أوقف Steam من "
                               "%s، واضغط «العب» من جديد." % (patience // 60, steamwin_session()[1], settings_path("steam")))
    return proc


def steamwin_stop_client(wait=20):
    """يطلب من ستيم الإغلاق وينتظر عمليته هو فقط. steamwin_shutdown تنتظر كل ما في بيئة Wine (حتى 90 ثانية: عمليات
    خدمية تبقى بعد ستيم)، وهذا لازم قبل تعديل مكتبته لا عند إلغاء تشغيل (جهاز المستخدم: أُغلق ستيم في ثانيتين وبقي
    الزر «جاري الإلغاء» أكثر من دقيقة)."""
    cmd, env = steamwin_command(["-shutdown"])
    _run(cmd, 30, env)
    t0 = time.time()
    while steamwin_running() and time.time() - t0 < wait:
        time.sleep(1)


def steamwin_cloud_state(appid):
    """وقت آخر مزامنة ناجحة لحفظ اللعبة مع سحابة ستيم (من cloud_log)، أو None إن لم تُزامَن."""
    tag = r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] \[AppID %s\] (?:Successfully synced to|Currently already synced)" % re.escape(str(appid))
    for name in ("cloud_log.txt", "cloud_log.previous.txt"):
        hits = re.findall(tag, _steamwin_log_read(name, 0), re.M)
        if hits:
            return time.mktime(time.strptime(hits[-1], "%Y-%m-%d %H:%M:%S"))
    return None


def steamwin_prewarm(entry, log=None):
    """يبدأ ستيم لويندوز في الخلفية (بلا نافذة) لأن اللاعب فتح صفحة لعبة تحتاجه: حين يضغط «العب» يكون ستيم قد بدأ.
    لا شيء إن لم يكن مثبتاً وداخلاً بحسابه (لا نافذة دخول مفاجئة)، أو كان يعمل. اللعبة تُسجَّل في مكتبته قبل بدئه،
    وإلا لزم إغلاقه عند «العب» لتسجيلها. يعيد ما حدث: started أو running أو no-login أو not-steam."""
    root, appid = entry.get("path"), entry.get("appid")
    if not (root and appid and entry.get("steamcmd")):
        return "not-steam"
    if not (steamwin_installed() and steamwin_logged_in()):
        return "no-login"
    if steamwin_running():
        return "running"
    if not uses_steamworks(root):
        return "not-steam"
    if not steamwin_registered(str(appid)):
        steamwin_adopt(root, str(appid))
    with steam_mode(entry.get("steam_offline")):
        steamwin_start(["-silent"], log)
    return "started"
