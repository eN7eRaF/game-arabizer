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
        self.running, self.tiles = {}, {}
        self.run_logs = {}
        self.launches = {}
        self.refine_stop = threading.Event()
        self.refine_root = None
        self.refine_queue = []
        self.jq = []              # قائمة انتظار التعريب
        self.jq_paused = set()    # عناصر موقوفة في القائمة (لا تبدأ تلقائياً)
        self.job_from_queue = False
        self.refine_hold = bool(cfg.get("refine_hold"))  # إيقاف التحسين في الخلفية كلياً
        self.refine_paused = set()
        self.refine_info = None
        self.ops_dlg = None
        self.ops_done = []      # العمليات المنتهية في هذه الجلسة
        self._refresh_pending = False
        self.run_timer = QtCore.QTimer(self)
        self.run_timer.timeout.connect(self.poll_running)

        root = QtWidgets.QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        h = QtWidgets.QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # ---- الشريط الجانبي: عمود أيقونات عائم بحواف دائرية ----
        side = QtWidgets.QFrame()
        side.setObjectName("sideWrap")
        side.setFixedWidth(70)
        sw = QtWidgets.QVBoxLayout(side)
        sw.setContentsMargins(8, 12, 8, 12)
        rail = QtWidgets.QFrame()
        rail.setObjectName("rail")
        sw.addWidget(rail)
        sv = QtWidgets.QVBoxLayout(rail)
        sv.setContentsMargins(5, 14, 5, 12)
        sv.setSpacing(6)
        logo = QtWidgets.QToolButton()  # شعار البرنامج، ويتحول لزر رجوع داخل صفحة اللعبة (مثل GameHub)
        logo.setObjectName("logoBtn")
        logo.setText("ع")
        logo.setFixedSize(38, 38)
        logo.setIconSize(QtCore.QSize(22, 22))
        logo.setCursor(Qt.CursorShape.PointingHandCursor)
        logo.setToolTip("معرّب الألعاب — المكتبة")
        logo.clicked.connect(lambda *_: self.logo_clicked())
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
        sv.addSpacing(18)
        self.nav_fx = NavFx(rail)
        self.pages = QtWidgets.QStackedWidget()
        self.navs = []
        grp = QtWidgets.QButtonGroup(self)
        self.nav_page = [0, 1, 2, 5, 3, 6]  # زر الشريط ← رقم الصفحة (صفحة اللعبة 4 بلا زر)
        for i, (ic, t) in enumerate([("library", "المكتبة"), ("translate", "مراجعة الترجمة"), ("book", "المسرد"),
                                     ("ops", "العمليات وقائمة الانتظار"), ("settings", "الإعدادات"),
                                     ("store", "ألعابي في المنصات (Steam / Epic / GOG / itch.io)")]):
            b = RailButton()
            b.setObjectName("nav")
            b.setToolTip(t)
            b.setIcon(make_icon(ic, "#C9CDD6", 26))
            b.setIconSize(QtCore.QSize(22, 22))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            b.setCheckable(True)
            b.setFixedSize(44, 44)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav_fx.add(b, True)
            b.clicked.connect(lambda _=False, i=i: self.pages.currentIndex() != self.nav_page[i]
                              and self.go(self.nav_page[i]))
            # التبديل من غير نقرة (لوحة المفاتيح / أدوات الوصول) يغيّر الصفحة أيضاً
            b.toggled.connect(lambda on, i=i: on and not getattr(self, "_nav_sync", False)
                              and self.pages.currentIndex() != self.nav_page[i] and self.go(self.nav_page[i]))
            grp.addButton(b)
            if i == 4:
                sv.addStretch(1)
            if i == 5:  # بعد زر المكتبة مباشرة
                sv.insertWidget(sv.indexOf(self.navs[0]) + 1, b, 0, Qt.AlignmentFlag.AlignHCenter)
            else:
                sv.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
            self.navs.append(b)
        self.search_btn = RailButton()
        self.search_btn.suffix = QtGui.QKeySequence("Ctrl+K").toString(QtGui.QKeySequence.SequenceFormat.NativeText)
        self.search_btn.setObjectName("nav")
        self.search_btn.setIcon(make_icon("search", "#C9CDD6", 24))
        self.search_btn.setIconSize(QtCore.QSize(22, 22))
        self.search_btn.setFixedSize(44, 44)
        self.nav_fx.add(self.search_btn)
        self.search_btn.setToolTip("بحث سريع (⌘K)")
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_btn.clicked.connect(lambda *_: self.open_spot())
        self.theme_btn = RailButton()
        self.theme_btn.suffix = lambda: "فاتح" if cfg.get("theme") == "light" else "داكن"
        self.theme_btn.setObjectName("nav")
        self.theme_btn.setIcon(make_icon("theme", "#C9CDD6", 24))
        self.theme_btn.setIconSize(QtCore.QSize(22, 22))
        self.theme_btn.setFixedSize(44, 44)
        self.nav_fx.add(self.theme_btn)
        self.theme_btn.setToolTip("التبديل بين الوضع الداكن والفاتح")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(lambda *_: self.toggle_theme())
        self.rail_btn = QtWidgets.QToolButton()  # توسيع الشريط بالأسماء أو طيّه (اختياري، يُحفظ) — في رأس الشريط
        self.rail_btn.setProperty("noLabel", True)
        self.rail_btn.setObjectName("nav")
        self.rail_btn.setIconSize(QtCore.QSize(22, 22))
        self.rail_btn.setFixedSize(44, 44)
        self.nav_fx.add(self.rail_btn)
        self.rail_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rail_btn.clicked.connect(lambda *_: self.rail_fx.set_pinned(not self.rail_fx.pinned))
        hl.addWidget(self.rail_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        sv.insertWidget(sv.indexOf(self.navs[4]), self.search_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        sv.addWidget(self.theme_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        ver = QtWidgets.QPushButton("v" + VERSION)  # ضغطة على رقم الإصدار: فحص التحديث
        ver.setObjectName("verLbl")
        ver.setFlat(True)
        ver.setStyleSheet("QPushButton#verLbl{background:transparent;border:none;padding:2px;font-size:10px;}"
                          "QPushButton#verLbl:hover{text-decoration:underline;}")  # اللون الخافت من الأنماط
        ver.setCursor(Qt.CursorShape.PointingHandCursor)
        ver.setToolTip("فحص التحديث الآن")
        ver.clicked.connect(lambda *_: self.check_update_now())
        self.ver_lbl = ver
        sep = QtWidgets.QFrame()  # فاصل قبل «إغلاق البرنامج» (لا يُضغط بالخطأ مع الأدوات فوقه)
        sep.setObjectName("railSep")
        sep.setFixedHeight(1)
        sv.addSpacing(4)
        sv.addWidget(sep)
        sv.addSpacing(4)
        quit_btn = RailButton()  # إغلاق البرنامج (على الدك: النافذة بملء الشاشة بلا زر إغلاق)
        quit_btn.suffix = "v" + VERSION  # ممدداً: رقم الإصدار خافتاً في آخر السطر، وضغطه يفحص التحديث
        quit_btn.suffix_clickable = True
        quit_btn.suffixClicked.connect(lambda *_: self.check_update_now())
        quit_btn.setObjectName("nav")
        quit_btn.setIcon(make_icon("power", "#FF6B7D", 24))
        quit_btn.setIconSize(QtCore.QSize(22, 22))
        quit_btn.setFixedSize(44, 44)
        self.nav_fx.add(quit_btn)
        quit_btn.setToolTip("إغلاق البرنامج")
        quit_btn.setAccessibleName("إغلاق البرنامج")
        quit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        quit_btn.clicked.connect(lambda *_: self.quit_app())
        sv.addWidget(quit_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        sv.addWidget(ver, 0, Qt.AlignmentFlag.AlignHCenter)  # مطوياً: تحت زر الإغلاق
        # الشريط يطفو فوق الصفحات ويتمدد بالأسماء عند الوقوف عليه؛ مكانه الثابت في التخطيط side_ph
        side_ph = QtWidgets.QWidget()
        side_ph.setFixedWidth(70)
        h.addWidget(side_ph)
        side.setParent(root)
        side.setMinimumWidth(70)
        side.setMaximumWidth(16777215)
        short = ["المكتبة", "مراجعة الترجمة", "المسرد", "العمليات", "الإعدادات", "ألعابي في المنصات"]
        self.glass_popups = GlassPopups(self)  # القوائم المنبثقة والمنسدلة زجاجية
        self._menu_icons = MenuIconizer(self)  # أيقونات مرسومة في كل القوائم بدل الرموز التعبيرية
        QtWidgets.QApplication.instance().installEventFilter(self._menu_icons)
        self.rail_fx = RailExpander(side_ph, side, rail, sv,
                                    [(b_, short[i_]) for i_, b_ in enumerate(self.navs)] +
                                    [(self.rail_btn, "طيّ الشريط"), (self.search_btn, "بحث سريع"),
                                     (self.theme_btn, "المظهر"), (quit_btn, "إغلاق البرنامج")])

        def _pin_changed(on):
            self.rail_fx.buttons = [(b_, ("طيّ الشريط" if on else "تثبيت الشريط مفتوحاً") if b_ is self.rail_btn
                                     else t_) for b_, t_ in self.rail_fx.buttons]
            if self.rail_fx.on:
                self.rail_fx._labels(True)
            self.rail_btn.setIcon(make_icon("panel_close" if on else "panel_open", "#C9CDD6", 24))
            self.rail_btn.setToolTip("طيّ الشريط الجانبي" if on else "توسيع الشريط الجانبي بالأسماء")
            if cfg.get("rail_pinned", False) != on:
                cfg["rail_pinned"] = on
                save_cfg(cfg)
        self.rail_fx.on_pin = _pin_changed

        def _head(on):
            try:
                hl.setDirection(QtWidgets.QBoxLayout.Direction.LeftToRight if on
                                else QtWidgets.QBoxLayout.Direction.TopToBottom)
                al = Qt.AlignmentFlag.AlignVCenter if on else Qt.AlignmentFlag.AlignHCenter
                hl.setAlignment(logo, al)
                hl.setAlignment(self.rail_btn, al)
                hl.setSpacing(8 if on else 10)
                self.rail_btn.setFixedSize(32 if on else 44, 32 if on else 44)  # يترك لاسم البرنامج مكانه كاملاً
                app_name.setVisible(on)
                head.setContentsMargins(6 if on else 0, 0, 6 if on else 0, 0)
                ver.setVisible(not on)
            except RuntimeError:
                pass
        self.rail_fx.on_labels = _head
        self.rail_fx.rail_btn_ref = self.rail_btn

        def _fit(avail_w, tight):
            try:
                if self.rail_fx.on:  # الاسم يظهر فقط إن اتسع بجانب الشعار وزر الطي (لا يُقص)
                    need_ = logo.width() + self.rail_btn.width() + app_name.sizeHint().width() + 16 + 12
                    app_name.setVisible(avail_w >= need_)
                else:
                    ver.setVisible(not tight)  # الطول ضيق: رقم الإصدار أولاً (في سطر الإغلاق حين يتمدد)
            except RuntimeError:
                pass
        self.rail_fx.on_fit = _fit
        _pin_changed(bool(cfg.get("rail_pinned", False)))
        if cfg.get("rail_pinned", False):
            QtCore.QTimer.singleShot(0, lambda: self.rail_fx.set_pinned(True, animate=False))
        self.pages.setObjectName("pages")
        col_ = QtWidgets.QWidget()
        cv_ = QtWidgets.QVBoxLayout(col_)
        cv_.setContentsMargins(0, 0, 0, 0)
        cv_.setSpacing(0)
        self.big_bar = self.build_big_bar()
        self.big_bar.hide()
        cv_.addWidget(self.big_bar)
        cv_.addWidget(self.pages, 1)
        h.addWidget(col_, 1)
        self.side_wrap = side_ph  # إظهاره وإخفاؤه (الإعدادات / الشاشة الكبيرة) يخفي الشريط العائم معه
        self.side_float = side
        self.page_hist = []
        self._cur_page = 0
        self.pages.currentChanged.connect(self.on_page_changed)

        # شريط الحالة يُنشأ أولاً لأن صفحة الإعدادات تحدّثه أثناء بنائها
        sb = self.statusBar()
        self.live_lbl = QtWidgets.QLabel()
        self.prov_lbl = QtWidgets.QLabel()
        sb.addWidget(self.live_lbl, 1)
        self.refine_lbl = QtWidgets.QLabel()
        self.refine_lbl.hide()
        sb.addPermanentWidget(self.refine_lbl)
        self.ops_btn = QtWidgets.QPushButton("📋 العمليات")
        self.ops_btn.setObjectName("link")
        self.ops_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ops_btn.setToolTip("التنزيلات والتعريب والتحسين الجاري وقائمة الانتظار: إيقاف مؤقت، استئناف، ترتيب")
        self.ops_btn.clicked.connect(lambda *_: self.open_ops())
        sb.addPermanentWidget(self.ops_btn)
        # إصدار أحدث وصل إلى الجهاز أثناء عمل البرنامج: زر لإعادة التشغيل به فوراً
        self.update_btn = QtWidgets.QPushButton()
        self.update_btn.setObjectName("accentPill")
        self.update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_btn.clicked.connect(lambda *_: self.restart_new_version())
        self.update_btn.hide()
        sb.addPermanentWidget(self.update_btn)
        sb.addPermanentWidget(self.prov_lbl)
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
        # «نسخة جديدة متوفرة» لألعاب F95zone و itch.io (كل لعبة تُفحص مرة يومياً)
        self.nver_timer = QtCore.QTimer(self)
        self.nver_timer.timeout.connect(lambda: self.new_versions_bg())
        self.nver_timer.start(3 * 3600 * 1000)
        QtCore.QTimer.singleShot(60000, lambda: self.new_versions_bg())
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
                        "الأيقونة في: " + os.path.join(CACHE_DIR, "steam-art", "icon_256.png"), 15000))
            QtCore.QTimer.singleShot(8000, lambda: threading.Thread(target=_self_art, daemon=True).start())
        QtCore.QTimer.singleShot(12000, self.github_update_bg)

        self.pages.addWidget(self.build_home())
        self.pages.addWidget(self.build_editor())
        self.pages.addWidget(self.build_glossary())
        self.pages.addWidget(self.build_settings())
        self.pages.addWidget(self.build_game_page())
        self.pages.addWidget(self.build_ops_page())
        self.pages.addWidget(self.build_stores_page())

        self.update_prov_label()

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
            threading.Thread(target=_pe, daemon=True).start()

        def _clean_unity_all():  # يشمل الألعاب التي تُشغَّل من Steam مباشرة دون البرنامج
            for g_ in lib_load():
                if g_.get("engine") == "unity" and g_.get("path") and os.path.isdir(g_["path"]):
                    try:
                        unity_clean_autotr(g_["path"])
                    except Exception:  # noqa
                        pass
        threading.Thread(target=_clean_unity_all, daemon=True).start()
        if self.live.start():
            self.live_lbl.setText("🟢 الترجمة المباشرة جاهزة (Unity و Ren'Py و RPG Maker و Godot و Unreal أثناء اللعب)")
        else:
            self.live_lbl.setText("⚪ الترجمة المباشرة تعمل في نافذة أخرى من البرنامج")
        self.go(0)
        self.refresh_library()
        gh_t = QtCore.QTimer(self)  # لعبة تُثبَّت في GameHub والبرنامج مفتوح تظهر خلال دقيقة
        gh_t.timeout.connect(lambda: self.pages.currentIndex() == 0 and self.gamehub_auto_sync())
        gh_t.start(60000)

        def _upgrade():
            n = renpy_upgrade_all(lambda m: None)
            if n:
                self.bridge.ui.emit(lambda: self.statusBar().showMessage(
                    "✔ حُدِّث التعريب والخط العربي في %d لعبة Ren'Py" % n, 10000))
        threading.Thread(target=_upgrade, daemon=True).start()
        QtCore.QTimer.singleShot(4000, self.resume_refines)
        QtCore.QTimer.singleShot(2500, self.track_moved_games)

