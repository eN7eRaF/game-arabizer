# @arabizer-part indent=8
# ================= ستيم لويندوز في الواجهة: حالته، تشغيله وإيقافه، وإبقاؤه جاهزاً =================
def steam_rows(self):
    """صفوف مجموعة «ستيم لويندوز» في إعدادات ستيم: حالته الآن مع زر تشغيل/إيقاف، وخيار إبقائه جاهزاً."""
    self.steam_state_lbl = label("…", "setDesc", True)
    self.steam_state_btn = button("تشغيل Steam", "pillBtn", self.steam_toggle)
    self.steam_state_btn.setEnabled(False)
    keep = Switch()
    keep.setObjectName("steamKeepReady")
    keep.setChecked(bool(load_cfg().get("steam_keep_ready")))

    def set_keep(on):
        c = load_cfg()
        c["steam_keep_ready"] = bool(on)
        save_cfg(c)
        if on:
            self.steam_keep_ready()
    keep.toggled.connect(set_keep)
    self.steam_timer = QtCore.QTimer(self)
    self.steam_timer.setInterval(3000)
    self.steam_timer.timeout.connect(self.steam_refresh)
    self.steam_timer.start()
    QtCore.QTimer.singleShot(0, self.steam_refresh)
    return [self.set_srow("حالة Steam", self.steam_state_lbl, self.steam_state_btn),
            self.set_srow("أبقِ Steam جاهزاً", "يبدأ Steam في الخلفية مع فتح البرنامج، فتشتغل ألعابه فور الضغط على «العب». "
                          "بدونه يبدأ Steam عند فتح صفحة لعبة تحتاجه. يستهلك من الذاكرة ما دام البرنامج مفتوحاً.", keep)]

def steam_refresh(self):
    """يقرأ حالة ستيم في الخلفية (قائمة العمليات وأواخر سجلاته) ويكتبها في صف الإعدادات إن كان ظاهراً."""
    lbl = getattr(self, "steam_state_lbl", None)
    try:
        if lbl is None or not lbl.isVisible() or getattr(self, "_steam_reading", False):
            return
    except RuntimeError:
        self.steam_state_lbl = None
        return
    self._steam_reading = True

    def job():
        try:
            key, text = steamwin_session()
            user = steamwin_logged_in()
        except Exception:  # noqa
            key, text, user = "stopped", STEAM_STATES["stopped"], ""
        self.bridge.ui.emit(lambda: self.steam_show(key, text, user))
    threading.Thread(target=job, daemon=True).start()

def steam_show(self, key, text, user):
    self._steam_reading = False
    self.steam_state = key
    playing = any((lib_get(p) or {}).get("steamcmd") for p in self.sessions)
    try:
        if not user:
            text = "لم تدخل بحسابك في Steam لنظام Windows بعد. يُطلب الدخول عند أول لعبة تحتاجه."
        elif playing and key != "stopped":
            text += " — لعبة تعمل منه الآن"
        self.steam_state_lbl.setText(text)
        set_tone(self.steam_state_lbl, {"ready": "ok", "offline": "warn"}.get(key))
        busy = getattr(self, "_steam_busy", False)
        self.steam_state_btn.setText("إيقاف Steam" if key != "stopped" else "تشغيل Steam")
        # لا يُوقف ولعبة تعمل منه (تُغلق معه)، ولا يُشغَّل قبل الدخول فيه (يفتح نافذة دخول)
        self.steam_state_btn.setEnabled(not busy and bool(user) and not (playing and key != "stopped"))
    except RuntimeError:
        self.steam_state_lbl = None

def steam_toggle(self):
    """زر صف «حالة ستيم»: يشغّله في الخلفية أو يوقفه."""
    stop = getattr(self, "steam_state", "stopped") != "stopped"
    self._steam_busy = True
    self.steam_state_btn.setEnabled(False)
    self.steam_state_lbl.setText("جارٍ إيقاف Steam…" if stop else STEAM_STATES["starting"] + "…")

    def job():
        err = None
        try:
            if stop:
                steamwin_shutdown()
            else:
                steamwin_start(["-silent"], os.path.join(CACHE_DIR, "logs", "steamwin.log"))
        except Exception as ex:  # noqa
            err = friendly_error(ex)

        def done():
            self._steam_busy = False
            if err:
                self.toast("Steam لنظام Windows", "تعذر %s Steam: %s" % ("إيقاف" if stop else "تشغيل", err))
            self.steam_refresh()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def steam_keep_ready(self):
    """خيار «أبقِ ستيم جاهزاً»: يبدأ ستيم في الخلفية إن كان مثبتاً وداخلاً بحسابه ولا يعمل."""
    if not load_cfg().get("steam_keep_ready"):
        return

    def job():
        slog = os.path.join(CACHE_DIR, "logs", "steamwin.log")
        try:
            steamwin_sweep()  # ما بقي من إغلاق مفاجئ سابق
            if not (steamwin_installed() and steamwin_logged_in()) or steamwin_running():
                return
            steamwin_start(["-silent"], slog)
            note = "keep-ready start"
        except Exception as ex:  # noqa
            note = "keep-ready failed: %s" % ex
        try:
            with open(slog, "a", encoding="utf-8") as f:
                f.write("[arabizer] %s @%d\n" % (note, time.time()))
        except OSError:
            pass
    threading.Thread(target=job, daemon=True).start()

def launch_ticker(self):
    """كل ثانية ما دام ستيم يشغّل لعبة: مدة الانتظار على الزر، وإلغاء بعد STEAM_CANCEL_AFTER."""
    if getattr(self, "launch_tm", None) is None:
        self.launch_tm = QtCore.QTimer(self)
        self.launch_tm.setInterval(1000)
        self.launch_tm.timeout.connect(self.launch_tick)
    self.launch_tm.start()

def launch_tick(self):
    waits = getattr(self, "launch_wait", {})
    if not waits:
        self.launch_tm.stop()
        return
    w = waits.get(self.game_path)
    secs = time.time() - w["t0"] if w else 0
    if not w or secs < STEAM_CANCEL_AFTER or not w["text"]:
        return
    off = w["stop"].is_set()
    text = "جارٍ الإلغاء…" if off else "إلغاء  ·  %s (%d ث)" % (w["text"], secs)
    for name in ("game_play", "big_play"):
        b = getattr(self, name, None)
        try:
            if b is not None:
                b.setText(text)
                b.setEnabled(not off)
        except RuntimeError:
            pass
    if not off and secs >= 40 and w["text"] in (STEAM_STATES["starting"], STEAM_STATES["connecting"]):
        self.statusBar().showMessage("Steam يحتاج حتى دقيقة في أول تشغيل بعد فتح الجهاز. «أبقِ Steam جاهزاً» في "
                                     + settings_path("steam") + " يختصرها.", 5000)

def launch_cancel(self, p):
    """ضغط الزر أثناء الانتظار: True إن كان إلغاءً."""
    w = getattr(self, "launch_wait", {}).get(p)
    if not w:
        return False
    w["stop"].set()
    self.launch_tick()
    return True
