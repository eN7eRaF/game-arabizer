# @arabizer-part indent=4
class Main(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("معرّب الألعاب  v" + VERSION)
        self.resize(1240, 820)
        self.setMinimumSize(960, 640)
        self.setAcceptDrops(True)
        self.bridge = Bridge()
        self.bridge.log.connect(self.on_log)
        self.bridge.status.connect(self.on_status)
        self.bridge.progress.connect(self.on_progress)
        self.bridge.stage.connect(self.on_stage)
        self.bridge.finished.connect(self.on_finished)
        self.bridge.failed.connect(self.on_failed)
        self.bridge.live.connect(self.on_live)
        self.bridge.ui.connect(lambda fn: fn())
        self.stop = threading.Event()
        self.busy = False
        self.info, self.proj = None, Project()
        self.dirty = False
        self.t0 = time.time()
        self.live_n = 0
        self.sessions = {}  # جلسات اللعب (src/launch/session.py)
        self.launches = {}
        self.lib_cards, self.lib_dl_keys, self.covers = {}, [], CoverStore(self)  # ألعاب المكتبة المعروضة (lib_cards.py)
        self._dl_stamp, self.shop_g, self.shop_dl, self.shop_from_lib = None, None, None, False
        PLAYING[0] = lambda: bool(self.sessions) or self.__dict__.get("screen") is not None
        self.refine_stop = threading.Event()
        self.refine_root = None
        self.refine_queue = []
        self.jq = []              # قائمة انتظار التعريب
        self.patching = {}        # {لعبة: (اسم باتش برنامج يُركَّب عليها الآن، ما يجري)}
        self.jq_paused = set()    # عناصر موقوفة في القائمة (لا تبدأ تلقائياً)
        self.job_from_queue = False
        self.refine_hold = bool(cfg.get("refine_hold"))  # إيقاف التحسين في الخلفية كلياً
        self.refine_paused = set()
        self.chat_root = None
        self.glossary_root, self.glossary_text, self.glossary_line = None, "", None
        self.glossary_live = set()  # لعبة دورها لأجل ما تُرجم أثناء اللعب فقط (wolf_session_done)
        self.glossary_queue, self.glossary_since = [], {}
        self.glossary_stop = threading.Event()
        self.glossary_timer = QtCore.QTimer(self)
        self.glossary_timer.setSingleShot(True)
        self.glossary_timer.timeout.connect(self._next_glossary)
        self.world_box = self.world_card = None
        self.glossary_edited = set()  # ألعاب عُدّل قاموسها للتو
        self.glossary_edit_timer = QtCore.QTimer(self)
        self.glossary_edit_timer.setSingleShot(True)
        self.glossary_edit_timer.timeout.connect(self._glossary_edits_go)
        self.refine_down = {}  # خدمة تعذرت ← (السبب، متى تُجرَّب من جديد، مفتاحها)
        self.refine_wait = {}  # لعبة توقف تحسينها (رصيد، اتصال) ← متى يُجرَّب من جديد
        self.refine_info = None
        self.job_root, self.job_stage, self.job_prog, self.job_status = None, 0, (0, 0), ""
        self.job_total = 0        # نصوص اللعبة الجارية (تُعرف عند بدء الترجمة)
        self.job_log, self.job_log_root = [], None  # سجل آخر عملية («العمليات» ← سجل التفاصيل)
        self.ops_done = []      # العمليات المنتهية في هذه الجلسة
        self._refresh_pending = False
        self.run_timer = QtCore.QTimer(self)
        self.run_timer.timeout.connect(self.poll_running)

        root = QtWidgets.QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        self.notice = Notice(root)  # الرسائل القصيرة (statusBar) عائمة، بلا شريط دائم أسفل النافذة
        h = QtWidgets.QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # ---- الشريط الجانبي («السهل الممتنع»): الأقسام بأسمائها، ثم «يُعرّب الآن» والإعدادات والإصدار في الأسفل ----
        side = QtWidgets.QFrame()
        side.setObjectName("sideWrap")
        side.setFixedWidth(70)
        sw = QtWidgets.QVBoxLayout(side)
        sw.setContentsMargins(0, 0, 0, 0)
        rail = QtWidgets.QFrame()
        rail.setObjectName("rail")
        sw.addWidget(rail)
        sv = QtWidgets.QVBoxLayout(rail)
        sv.setSpacing(2)
        logo = QtWidgets.QToolButton()
        logo.setObjectName("logoBtn")
        logo.setText("ع")
        logo.setFixedSize(30, 30)
        logo.setCursor(Qt.CursorShape.PointingHandCursor)
        logo.setToolTip("معرّب الألعاب — المكتبة")
        logo.clicked.connect(lambda *_: self.go(0))
        self.logo_btn = logo
        # رأس الشريط: الشعار، واسم البرنامج وزر الطي بجانبه حين يتمدد (وزر التوسيع تحته حين يُطوى)
        head = QtWidgets.QWidget()
        hl = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.TopToBottom, head)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(10)
        hl.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
        app_name = QtWidgets.QLabel("معرّب الألعاب")
        app_name.setObjectName("railName")
        app_name.hide()
        hl.addWidget(app_name, 1)
        self.rail_head = (head, hl, app_name)
        sv.addWidget(head)
        sv.addSpacing(26)
        self.nav_fx = NavFx(rail)
        self.pages = QtWidgets.QStackedWidget()
        self.navs = []
        grp = QtWidgets.QButtonGroup(self)
        self.nav_page = [pg for _ic, _t, pg in NAV_SECTIONS]  # زر الشريط ← رقم الصفحة (ترتيب `navs`)
        for i, (ic, t, pg) in enumerate(NAV_SECTIONS):
            b = RailButton()
            b.setObjectName("nav")
            b.setToolTip(t)
            b.icon_name = ic
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            b.setCheckable(True)
            b.setFixedSize(40, 40)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav_fx.add(b)
            b.clicked.connect(lambda _=False, pg=pg: self.nav_open(pg))
            # التبديل من غير نقرة (لوحة المفاتيح / أدوات الوصول) يغيّر الصفحة أيضاً
            b.toggled.connect(lambda on, pg=pg: on and not getattr(self, "_nav_sync", False) and self.nav_open(pg))
            grp.addButton(b)
            if pg == PAGE_SCREEN:
                self.screen_btn = b  # يصير ذهبياً وترجمة الشاشة تعمل (screen_btn_sync)
            if pg == 3:  # الإعدادات في أسفل الشريط، وفوقها «يُعرّب الآن» وزر التحديث
                sv.addStretch(1)
                # إصدار أحدث وصل إلى الجهاز أثناء عمل البرنامج: زر لإعادة التشغيل به فوراً
                self.update_btn = QtWidgets.QPushButton()
                self.update_btn.setObjectName("railUpdate")
                self.update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                self.update_btn.clicked.connect(lambda *_: self.restart_new_version())
                self.update_btn.hide()
                self.rail_job = RailJob(self)  # «يُعرّب الآن»: اللعبة والتقدّم والوقت الباقي من أي صفحة
                sv.addWidget(self.rail_job)
                sv.addWidget(self.update_btn)
                sv.addSpacing(6)
            sv.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
            self.navs.append(b)
        self.rail_pill = SlidePill(rail, self.navs)
        self.rail_btn = QtWidgets.QToolButton()  # توسيع الشريط بالأسماء أو طيّه (يُحفظ) — في رأس الشريط
        self.rail_btn.setProperty("noLabel", True)
        self.rail_btn.setObjectName("nav")
        self.rail_btn.setFixedSize(40, 40)
        self.nav_fx.add(self.rail_btn)
        self.rail_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rail_btn.clicked.connect(lambda *_: self.rail_fx.set_pinned(not self.rail_fx.pinned))
        hl.addWidget(self.rail_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        # ذيل الشريط: رقم الإصدار (ضغطة تفحص التحديث) وإغلاق البرنامج (على الدك: ملء الشاشة بلا زر إغلاق)
        foot = QtWidgets.QWidget()
        fl = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.TopToBottom, foot)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(2)
        ver = QtWidgets.QPushButton(VERSION)
        ver.setObjectName("verLbl")
        ver.setMinimumWidth(1)  # لا يتجاوز عرض الشريط: عرض أكبر منه كان يدفع الرقم خارج النافذة فيُقص آخره
        ver.setCursor(Qt.CursorShape.PointingHandCursor)
        ver.setToolTip("فحص التحديث")
        ver.clicked.connect(lambda *_: self.check_update_now())
        self.ver_lbl = ver
        quit_btn = QtWidgets.QToolButton()
        quit_btn.setProperty("noLabel", True)
        quit_btn.setObjectName("nav")
        quit_btn.setIcon(make_icon("power", colors["faint"], 24))
        quit_btn.setFixedSize(40, 40)
        self.nav_fx.add(quit_btn)
        quit_btn.setToolTip("إغلاق البرنامج")
        quit_btn.setAccessibleName("إغلاق البرنامج")
        quit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        quit_btn.clicked.connect(lambda *_: self.quit_app())
        self.quit_btn = quit_btn
        fl.addWidget(ver, 0, Qt.AlignmentFlag.AlignHCenter)
        fl.addWidget(quit_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        sv.addSpacing(6)
        sv.addWidget(foot)
        side_ph = QtWidgets.QWidget()  # مكان الشريط الثابت في التخطيط (الشريط نفسه ابن النافذة ليتمدد فوق الصفحة)
        side_ph.setFixedWidth(70)
        h.addWidget(side_ph)
        side.setParent(root)
        side.setMinimumWidth(70)
        side.setMaximumWidth(16777215)
        self.glass_popups = GlassPopups(self)  # القوائم المنبثقة والمنسدلة زجاجية
        self._menu_icons = MenuIconizer(self)  # أيقونات مرسومة في كل القوائم بدل الرموز التعبيرية
        app_events.add(self._menu_icons, QtCore.QEvent.Type.Show)
        self._dlg_polish = DialogPolisher(self)  # كل نافذة ورسالة بأزرار وأيقونات لغة التصميم
        app_events.add(self._dlg_polish, QtCore.QEvent.Type.Show)
        self.rail_fx = RailExpander(side_ph, side, rail, sv,
                                    [(b_, NAV_SECTIONS[i_][1]) for i_, b_ in enumerate(self.navs)] +
                                    [(self.rail_btn, "توسيع الشريط"), (quit_btn, "إغلاق البرنامج")])

        def _pin_changed(on):
            self.rail_btn.setIcon(make_icon("panel_close" if on else "panel_open", colors["faint"], 24))
            self.rail_btn.setToolTip("طيّ الشريط الجانبي" if on else "توسيع الشريط الجانبي بالأسماء")
            if cfg.get("rail_pinned", True) != on:
                cfg["rail_pinned"] = on
                save_cfg(cfg)
        self.rail_fx.on_pin = _pin_changed

        def _head(on):
            try:
                d_ = QtWidgets.QBoxLayout.Direction
                al = Qt.AlignmentFlag.AlignVCenter if on else Qt.AlignmentFlag.AlignHCenter
                for box_ in (hl, fl):
                    box_.setDirection(d_.LeftToRight if on else d_.TopToBottom)
                for w_ in (logo, self.rail_btn):
                    hl.setAlignment(w_, al)
                # ممدداً: من بداية السطر (Left = اليمين). مطوياً: بعرض الشريط كله والرقم في وسطه
                fl.setAlignment(ver, (Qt.AlignmentFlag.AlignLeft | al) if on else Qt.AlignmentFlag(0))
                fl.setAlignment(quit_btn, al)
                fl.setStretch(0, 1 if on else 0)
                for w_ in (self.rail_btn, quit_btn):
                    w_.setFixedSize(30 if on else 40, 30 if on else 40)
                app_name.setVisible(on)
                head.setContentsMargins(4 if on else 0, 0, 0, 0)
                ver.setText("الإصدار " + VERSION if on else VERSION)
                self.rail_job.set_compact(not on)
                self.update_btn.setText("أعد التشغيل للتحديث" if on else "")
            except RuntimeError:
                pass
        self.rail_fx.on_labels = _head
        self.rail_fx.rail_btn_ref = self.rail_btn
        pinned = bool(cfg.get("rail_pinned", True))
        _pin_changed(pinned)
        if pinned:
            self.rail_fx.set_pinned(True)
        self.pages.setObjectName("pages")
        col_ = BigCol()
        self.big_col = col_
        cv_ = QtWidgets.QVBoxLayout(col_)
        cv_.setContentsMargins(0, 0, 0, 0)
        cv_.setSpacing(0)
        self.big_bar = self.build_big_bar()
        self.big_bar.hide()
        cv_.addWidget(self.big_bar)
        self.tr_tabs = self.build_tr_tabs()  # تبويبات قسم «الترجمة» فوق صفحاته الثلاث
        self.tr_tabs.hide()
        cv_.addWidget(self.tr_tabs)
        self.shop_bar_top = self.build_shop_switch()  # التبديل بين المتاجر فوق صفحة «المتاجر»
        self.shop_bar_top.hide()
        cv_.addWidget(self.shop_bar_top)
        cv_.addWidget(self.pages, 1)
        self.page_col = cv_
        h.addWidget(col_, 1)
        self.side_wrap = side_ph  # إظهاره وإخفاؤه (الإعدادات / الشاشة الكبيرة) يخفي الشريط العائم معه
        self.side_float = side
        self.page_hist = []
        self._cur_page = 0
        self.pages.currentChanged.connect(self.on_page_changed)

        self.live_lbl = label("", "muted", True)  # حالة الترجمة أثناء اللعب، تُعرض في الإعدادات
        self.dl_lib_timer = QtCore.QTimer(self)
        self.dl_lib_timer.timeout.connect(self.dl_lib_tick)
        self.dl_lib_timer.start(1000)
        self.upd_timer = QtCore.QTimer(self)
        self.upd_timer.timeout.connect(self.check_new_version)
        self.upd_timer.start(15000)
        # التحديث التلقائي من GitHub: بعد الفتح بقليل ثم كل 10 دقائق (ملف version.txt صغير؛ التنزيل فقط عند وجود جديد)
        self.gh_upd_timer = QtCore.QTimer(self)
        self.gh_upd_timer.timeout.connect(self.github_update_bg)
        self.gh_upd_timer.start(10 * 60 * 1000)
        # ألعاب حدّثها Steam / itch بعد تعريبها: نعيد تعريبها من الذاكرة تلقائياً
        self.gupd_timer = QtCore.QTimer(self)
        self.gupd_timer.timeout.connect(lambda: self.game_updates_bg())
        self.gupd_timer.start(20 * 60 * 1000)
        QtCore.QTimer.singleShot(25000, lambda: self.game_updates_bg())
        QtCore.QTimer.singleShot(20000, lambda: self.store_secrets_bg())
        # «نسخة جديدة متوفرة» لألعاب F95zone و itch.io (كل لعبة تُفحص مرة يومياً)
        self.nver_timer = QtCore.QTimer(self)
        self.nver_timer.timeout.connect(lambda: (self.new_versions_bg(), self.store_updates_bg()))
        self.nver_timer.start(3 * 3600 * 1000)
        QtCore.QTimer.singleShot(60000, lambda: (self.new_versions_bg(), self.store_updates_bg()))
        # فهرس مكتبة التعريبات المشتركة (يتجدد كل 6 ساعات)
        self.shared_timer = QtCore.QTimer(self)
        self.shared_timer.timeout.connect(lambda: self.shared_bg_refresh())
        self.shared_timer.start(3 * 3600 * 1000)
        QtCore.QTimer.singleShot(8000, lambda: self.shared_bg_refresh())
        if os.name != "nt":  # أُضيف البرنامج إلى Steam (الدك)؟ نضع غلافه وصوره تلقائياً
            def _self_art():
                try:
                    n = steam_self_art(lambda m: None)
                except Exception:  # noqa
                    n = 0
                if n:
                    self.bridge.ui.emit(lambda: self.statusBar().showMessage(
                        "🖼 وضعت غلاف «معرّب الألعاب» وصوره في مكتبة Steam — تظهر بعد إعادة تشغيل Steam. "
                        "الأيقونة في: " + os.path.join(CACHE_DIR, SELF_ART_DIR, "icon_256.png"), 15000))
            QtCore.QTimer.singleShot(8000, lambda: threading.Thread(target=_self_art, daemon=True).start())
        self.reports_start()
        QtCore.QTimer.singleShot(12000, self.github_update_bg)
        QtCore.QTimer.singleShot(6000, self.steam_keep_ready)  # خيار «أبقِ ستيم جاهزاً» (مطفأ افتراضياً)
        QtCore.QTimer.singleShot(9000, self.steam_chat_at_start)
        QtCore.QTimer.singleShot(5000, self.adopt_sessions)  # ألعاب ستيم/GameHub ما زالت تعمل من قبل فتح البرنامج
        QtCore.QTimer.singleShot(90000, lambda: self.wine_base_bg())  # بيئة ألعاب ويندوز الأساسية (مرة، في الخلفية)

        self.build_stores_state()
        self.pages.addWidget(self.build_home())
        self.pages.addWidget(self.build_editor())
        self.pages.addWidget(self.build_glossary())
        self.pages.addWidget(self.build_settings())
        self.pages.addWidget(self.build_game_page())
        self.pages.addWidget(self.build_ops_page())
        self.pages.addWidget(self.build_game_settings_page())  # PAGE_GAME_SETTINGS
        self.pages.addWidget(self.build_shop_page())
        self.pages.addWidget(self.build_shop_game())
        self.pages.addWidget(self.build_downloads_page())  # PAGE_DOWNLOADS
        self.pages.addWidget(self.build_screen_page())  # PAGE_SCREEN
        self.pages.addWidget(self.build_free_page())  # PAGE_FREE

        self.icons_sync()

        # ---- اختصارات ----
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+S"), self).activated.connect(lambda *_: self.save_to_game())
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+F"), self).activated.connect(lambda *_: self.focus_search())
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+O"), self).activated.connect(lambda *_: self.pick_folder())
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+K"), self).activated.connect(lambda *_: self.open_spot())
        QtGui.QShortcut(QtGui.QKeySequence("F11"), self).activated.connect(lambda *_: self.set_big(not BIGMODE["on"], True))

        # ---- الترجمة المباشرة ----
        self.live = LiveServer(lambda: make_live_translator(cfg, self._live_root()), lambda: self._live_wrap(),
                               lambda k, t: self.bridge.live.emit(k, t))
        threading.Thread(target=rgss_ui_live_loop, args=(self.live,), daemon=True).start()
        threading.Thread(target=ue_live_loop, args=(self.live,), daemon=True).start()
        try:  # ترجمة الشاشة (OCR) لأي لعبة + اختصارها العام — ميزة إضافية لا تمنع فتح البرنامج
            self.screen_init()
        except Exception as _ex:  # noqa
            print("screen init:", _ex)
        if os.name == "nt":  # ويندوز: قارئ الشاشة الأدق (RapidOCR) يُثبَّت مرة واحدة في الخلفية
            def _rapid_win():
                if rapidocr_auto_install(lambda m: None):
                    self.bridge.ui.emit(lambda: self.toast(
                        "✔ قارئ أدق لترجمة الشاشة", "صارت ترجمة الشاشة تقرأ نصوص الألعاب بدقة أعلى."))
            threading.Thread(target=_rapid_win, daemon=True).start()
        if IS_LINUX:  # ستيم دك: إضافات الترجمة (UE4SS / BepInEx) تُحمَّل في Proton حتى من وضع الألعاب
            def _pe():
                proton_ensure_library()
                for _n in list(PROTON_GUARD_HITS):
                    self.bridge.ui.emit(lambda _n=_n: self.toast(
                        "أُوقفت إضافة الترجمة أثناء اللعب لـ «%s»" % _n,
                        "اللعبة توقفت معها. ستعمل الآن كما كانت، وتترجمها «ترجمة الشاشة» (%s)."
                        % screen_hotkey_text(), "warn"))
                del PROTON_GUARD_HITS[:]
                # أداة قراءة الشاشة (Tesseract) تُثبَّت مع البرنامج: ترجمة الشاشة جاهزة من أول ضغطة
                if tesseract_auto_install(lambda m: None):
                    self.bridge.ui.emit(lambda: self.toast(
                        "✔ ترجمة الشاشة جاهزة", "ثُبّتت أداة قراءة الشاشة تلقائياً. اضغط %s أثناء أي لعبة."
                        % screen_hotkey_text()))
                # قارئ أدق من Tesseract (RapidOCR): يُثبَّت مرة واحدة في الخلفية، ويُستخدم من الجلسة التالية
                if rapidocr_auto_install(lambda m: None):
                    self.bridge.ui.emit(lambda: self.toast(
                        "✔ قارئ أدق لترجمة الشاشة", "صارت ترجمة الشاشة تقرأ نصوص الألعاب بدقة أعلى."))
            threading.Thread(target=_pe, daemon=True).start()

        def _clean_unity_all():  # يشمل الألعاب التي تُشغَّل من Steam مباشرة دون البرنامج
            for g_ in lib_load():
                if g_.get("engine") == "unity" and g_.get("path") and os.path.isdir(g_["path"]):
                    try:
                        unity_clean_autotr(g_["path"])
                    except Exception:  # noqa
                        pass
        if self.live.start():
            self.live_lbl.setText("جاهزة لألعاب Unity وRen'Py وRPG Maker وGodot وUnreal وWOLF.")
        else:
            self.live_lbl.setText("تعمل في نافذة أخرى من البرنامج.")
        self.go(0)
        self.refresh_library()
        gh_t = QtCore.QTimer(self)  # لعبة تُثبَّت في GameHub والبرنامج مفتوح تظهر خلال دقيقة
        gh_t.timeout.connect(lambda: self.pages.currentIndex() == 0 and self.gamehub_auto_sync())
        gh_t.start(60000)
        ld_t = QtCore.QTimer(self)
        ld_t.timeout.connect(self.low_disk_check)
        ld_t.start(600000)
        QtCore.QTimer.singleShot(60000, self.low_disk_check)

        def _upgrade():
            with quiet_work():  # واحد بعد الآخر وعلى مهل: معاً كانت الواجهة تتجمّد ثواني بعد كل إصدار
                n = renpy_upgrade_all(lambda m: None)
                if n:
                    self.bridge.ui.emit(lambda: self.statusBar().showMessage(
                        "✔ حُدِّث التعريب والخط العربي في %d لعبة Ren'Py" % n, 10000))
                _clean_unity_all()
        threading.Thread(target=_upgrade, daemon=True).start()
        QtCore.QTimer.singleShot(4000, self.resume_refines)
        QtCore.QTimer.singleShot(2500, self.track_moved_games)

    def statusBar(self):
        return self.notice
