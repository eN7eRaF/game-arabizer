# @arabizer-part indent=8
# ================= الصفحة الرئيسية: مكتبة الألعاب («السهل الممتنع») =================
LIB_SORTS = ("آخر نشاط", "الاسم (أ - ي)", "وقت اللعب", "تجميع حسب المحرك", "تجميع حسب المصدر", "اكتمال التعريب",
             "آخر مرة لعبتها")  # الرقم محفوظ في الإعدادات: الجديد في الآخر
LIB_SORT_MENU = (0, 6, 1, 2, 5, 3, 4)

def build_home(self):
    main_ = self

    class HomePage(QtWidgets.QWidget):
        def paintEvent(self, ev):
            v = getattr(main_, "_amb_v", 0.0)
            c = getattr(main_, "_amb_c", None)
            if v <= 0.01 or c is None:
                return
            p = QtGui.QPainter(self)
            g = QtGui.QRadialGradient(QtCore.QPointF(self.width() * 0.55, -self.height() * 0.15),
                                      max(self.width(), self.height()) * 0.95)
            c1 = QtGui.QColor(c)
            c1.setAlpha(int(70 * v))
            c2 = QtGui.QColor(c)
            c2.setAlpha(0)
            g.setColorAt(0, c1)
            g.setColorAt(1, c2)
            p.fillRect(self.rect(), g)

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            w = self.width()
            m = 48 if w >= 900 else 28
            outer.setContentsMargins(m - 14, 32, m, 0)  # شريط التمرير (يساراً) في الهامش لا فوق الأغلفة
            main_.lib_search.setFixedWidth(300 if w >= 900 else 220)
            main_.lib_kbd_sync()
            main_.steam_card_sync()
            main_.store_cards_sync()
            QtCore.QTimer.singleShot(0, main_.lib_head.sync)  # بعد أن تأخذ الأقسام عرضها الجديد
    page = HomePage()
    self.home_page = page
    outer = QtWidgets.QVBoxLayout(page)
    outer.setSpacing(24)
    left = outer

    # ---- العنوان وعدد الألعاب، والبحث و«أضف لعبة» في الطرف ----
    hdr_box = QtWidgets.QHBoxLayout()
    hdr_box.setContentsMargins(14, 0, 0, 0)
    hdr_box.setSpacing(12)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(0)
    ttl = label("المكتبة", "pageH1")
    tv.addWidget(ttl)
    self.lib_count = label("", "pageSub")
    tv.addWidget(self.lib_count)
    hdr_box.addLayout(tv, 1)
    self.lib_search = QtWidgets.QLineEdit()
    self.lib_search.setObjectName("searchBox")
    self.lib_search.setPlaceholderText("ابحث عن لعبة أو جملة مترجمة")
    self.lib_search.setClearButtonEnabled(True)
    self.lib_search.addAction(make_icon("search", colors["faint"], 20), QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
    self.lib_search.textChanged.connect(lambda *_: self.refresh_library())
    self.lib_hits = ("", {})  # (البحث، {مجلد اللعبة: الجملة}) من ترجمات الألعاب المحفوظة
    self.lib_text_t = QtCore.QTimer(page)
    self.lib_text_t.setSingleShot(True)
    self.lib_text_t.setInterval(450)
    self.lib_text_t.timeout.connect(self.lib_text_search)
    self.lib_search.textChanged.connect(lambda *_: self.lib_text_t.start())
    kl = QtWidgets.QHBoxLayout(self.lib_search)  # تلميح الاختصار داخل الحقل، يختفي مع أول حرف
    kl.setContentsMargins(10, 0, 10, 0)
    kl.addStretch(1)
    kbd = button(QtGui.QKeySequence("Ctrl+K").toString(QtGui.QKeySequence.SequenceFormat.NativeText), "kbd",
                 self.open_spot, "البحث السريع من أي صفحة")
    kbd.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    kbd.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    kl.addWidget(kbd)
    self.lib_kbd = kbd
    self.lib_search.textChanged.connect(lambda *_: self.lib_kbd_sync())
    hdr_box.addWidget(self.lib_search, 0, Qt.AlignmentFlag.AlignVCenter)
    self.main_btn = button(" أضف لعبة", "white", None, "إضافة لعبة لمكتبتك (Ctrl+O لاختيار مجلد)")
    add_menu = QtWidgets.QMenu(self.main_btn)
    add_menu.addAction("📁  اختيار مجلد لعبة…", self.pick_folder)
    add_menu.addAction("📄  اختيار ملف تشغيلها (exe أو app)…", self.pick_file)
    add_menu.addSeparator()
    add_menu.addAction("🔍  اكتشاف ألعابي المثبتة تلقائياً", self.discover_ui)
    add_menu.addAction("🔗  الدخول بحساب منصة لتظهر ألعابه هنا", lambda: self.show_settings("platforms"))
    self.main_btn.clicked.connect(lambda *_: add_menu.popup(self.main_btn.mapToGlobal(
        QtCore.QPoint(0, self.main_btn.height() + 6))))
    hdr_box.addWidget(self.main_btn, 0, Qt.AlignmentFlag.AlignVCenter)
    self.platform_chip = button("", "pillIcon", self.platform_cards_toggle, "حساباتك")
    hdr_box.addWidget(self.platform_chip, 0, Qt.AlignmentFlag.AlignVCenter)
    left.addLayout(hdr_box)
    # الحالة والمصدر والترتيب: تُختار من صف التبويبات (build_lib_bar)
    f0 = cfg.get("lib_filter", "all")
    self.lib_filter = {"part": "wait", "none": "wait"}.get(f0, f0 if f0 in ("all", "done", "wait") else "all")
    self.lib_source = "all"
    self.lib_sort = max(0, min(int(cfg.get("lib_sort", 0) or 0), len(self.LIB_SORTS) - 1))
    self.lib_rev = bool(cfg.get("lib_rev"))

    # حالة فارغة: منطقة إفلات كبيرة
    self.home_stack = QtWidgets.QStackedWidget()
    self.drop = QtWidgets.QFrame()
    self.drop.setObjectName("drop")
    dv = QtWidgets.QVBoxLayout(self.drop)
    dv.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon = label("🎮", "emptyIcon")
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    dv.addWidget(icon)
    t = label("مكتبتك فارغة — اسحب مجلد لعبة إلى هنا لتعريبها", "h2")
    t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    dv.addWidget(t)
    hint = label("بعد التعريب تظهر اللعبة هنا بصورتها، وتشغّلها مباشرة بضغطة «تشغيل».\n"
                 "Ren'Py • RPG Maker MV/MZ و XP/VX/VX Ace • Unity • Twine • TyranoScript • QSP • Godot • Unreal", "muted")
    hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
    dv.addWidget(hint)
    dv.addSpacing(10)
    big = button("🔍  اكتشاف ألعابي المثبتة تلقائياً", "primary", self.discover_ui)
    dv.addWidget(big, 0, Qt.AlignmentFlag.AlignCenter)
    dv.addWidget(button("أو اختر مجلد لعبة بنفسك", "link", self.pick_folder), 0, Qt.AlignmentFlag.AlignCenter)
    dv.addWidget(button("أو ادخل بحسابك في منصة لتظهر ألعابه هنا", "link", lambda: self.show_settings("platforms")), 0,
                 Qt.AlignmentFlag.AlignCenter)
    self.home_stack.addWidget(self.drop)

    scroll = QtWidgets.QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    self.lib_scroll = scroll
    body = QtWidgets.QWidget()
    body.setObjectName("scrollBody")
    self.sections_box = QtWidgets.QVBoxLayout(body)
    self.sections_box.setContentsMargins(14 if sys.platform == "darwin" else 4, 0, 0, 40)  # +10 عرض شريط التمرير
    self.sections_box.setSpacing(26)
    self.sections_box.addStretch(1)
    self.sections, self.grids = [], []  # الأقسام (LibSection) وشبكاتها
    self.lib_empty = None
    self.sections_box.insertWidget(0, self.build_lib_hero())
    self.sections_box.insertWidget(1, self.build_lib_bar())
    self.sections_box.insertWidget(2, self.build_lib_new())
    self.lib_head = LibHead(self)
    self.lib_head.hide()
    self.sections_box.insertWidget(3, self.lib_head)
    scroll.setWidget(body)
    self.home_stack.addWidget(scroll)
    mid = QtWidgets.QHBoxLayout()
    mid.setSpacing(24)
    mid.addWidget(self.home_stack, 1)
    mid.addWidget(self.build_platform_col([self.build_steam_card()] + self.build_store_cards()))
    left.addLayout(mid, 1)
    holder = QtWidgets.QWidget()  # المكتبة المعتادة، وبدلها صف الأغلفة في الشاشة الكبيرة
    hv = QtWidgets.QVBoxLayout(holder)
    hv.setContentsMargins(0, 0, 0, 0)
    hv.addWidget(page)
    self.shelf = BigShelf(self)
    self.shelf.hide()
    hv.addWidget(self.shelf)
    self.big_col.shelf = self.shelf
    self.big_grid, self.lib_any = False, False  # lib_any: في المكتبة ألعاب
    return holder


@staticmethod
def game_platform(e):
    u = ((e.get("page_url") or "") + " " + (e.get("source") or "")).lower()
    if "f95zone" in u:
        return "f95"
    if "itch.io" in u:
        return "itch"
    src = (e.get("source") or "").lower()
    if e.get("appid") or src.startswith("steam"):
        return "steam"
    if src.startswith("epic"):
        return "epic"
    if src.startswith("gog"):
        return "gog"
    if src.startswith("amazon"):
        return "amazon"
    return None

def accounts_side_update(self):
    """يحدّث بطاقات الحسابات وشريط المتاجر من الحالة المحفوظة (بلا اتصال بالإنترنت)."""
    self.store_cards_sync()
    self.store_counts_soon()
    self.shop_switch_sync()
    self.store_settings_load()

def accounts_check(self, force=False):
    """يتحقق من الحسابات في الخلفية (مرة عند التشغيل، أو عند الضغط على زر التحديث)."""
    if getattr(self, "_acct_checking", False) or (self.acct_info and not force):
        return
    self._acct_checking = True
    c = load_cfg()
    self.acct_info = {}
    self.accounts_side_update()

    def job():
        res = {}
        if c.get("f95_cookie"):
            try:
                n = f95_whoami()
                res["f95"] = ("ok", n) if n else ("bad", None)
            except Exception:  # noqa
                res["f95"] = ("net", None)
        for k in STORE_ORDER:  # يتحقق ويجدد قائمة ألعابك (محفوظة 12 ساعة)
            acc = store_account(k)
            if not acc:
                continue
            try:
                store_owned(k, refresh=force)
                res[k] = ("ok", (store_account(k) or acc).get("name"))
            except Exception as ex:  # noqa
                res[k] = (store_check_state(ex, k), None)

        try:
            all_ = store_all() if any(store_account(k) for k in STORE_ORDER) else []
        except Exception as ex:  # noqa
            _diag("accounts games: %r" % ex)
            all_ = None

        def done():
            self._acct_checking = False
            self.acct_info = res
            try:
                self.accounts_side_update() if all_ is None else self.stores_populate(all_)
            except (RuntimeError, AttributeError):
                pass
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def build_lib_hero(self):
    """بطاقة «آخر ما لعبت» العريضة: الاسم وخط التقدّم وزرّا اللعب والتعريب، والصورة العريضة في الطرف."""
    main_ = self

    class Hero(QtWidgets.QFrame):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            w = self.width()
            aw = 340 if w >= 820 else 260 if w >= 620 else 0
            main_.cont_art.setVisible(aw > 0)
            main_.cont_art.setFixedWidth(max(1, aw))
            self.fit_title()

        def fit_title(self):
            t = main_.hero_title
            t.ensurePolished()
            room = self.width() - 64 - (main_.cont_art.width() if main_.cont_art.isVisibleTo(self) else 0)
            t.setText(QtGui.QFontMetrics(t.font()).elidedText(t.toolTip(), Qt.TextElideMode.ElideRight, max(120, room)))

        def mouseReleaseEvent(self, ev):
            if ev.button() == Qt.MouseButton.LeftButton and main_.hero_path:
                main_.open_game(main_.hero_path)
    hero = Hero()
    hero.setObjectName("contCard")
    hero.setMinimumHeight(220)
    hero.setCursor(Qt.CursorShape.PointingHandCursor)
    hh = QtWidgets.QHBoxLayout(hero)
    hh.setContentsMargins(0, 0, 0, 0)
    hh.setSpacing(0)
    hv = QtWidgets.QVBoxLayout()
    hv.setContentsMargins(32, 26, 32, 26)
    hv.setSpacing(12)
    hv.addStretch(1)
    self.hero_meta = label("", "contMeta")
    hv.addWidget(self.hero_meta)
    self.hero_title = label("", "contTitle")
    self.hero_title.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    hv.addWidget(self.hero_title)
    lr = QtWidgets.QHBoxLayout()
    lr.setSpacing(14)
    self.hero_line = ProgressLine(2)
    self.hero_line.setMaximumWidth(380)
    self.hero_pct = label("", "contPct")
    lr.addWidget(self.hero_line, 1)
    lr.addWidget(self.hero_pct)
    lr.addStretch(0)
    hv.addLayout(lr)
    br = QtWidgets.QHBoxLayout()
    br.setContentsMargins(0, 6, 0, 0)
    br.setSpacing(12)
    self.hero_play = button("", "accentPill", lambda: self.hero_path and self.play(self.hero_path))
    br.addWidget(self.hero_play)
    self.hero_more = button("", "pillBtn", lambda: self.hero_path and self.hero_more_click())
    br.addWidget(self.hero_more)
    br.addStretch(1)
    hv.addLayout(br)
    hv.addStretch(1)
    hh.addLayout(hv, 1)
    self.cont_art = WideArt(18)
    self.cont_art.flat_side = "right"  # زوايا البطاقة من جهة الطرف فقط
    self.cont_art.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    hh.addWidget(self.cont_art)
    self.cont_card = hero
    self.hero_path = None
    hero.hide()
    return hero


def hero_more_click(self):
    """الزر الثاني في «آخر ما لعبت»: يبدأ التعريب أو يكمله، أو يفتح صفحة اللعبة إن اكتمل."""
    e = lib_get(self.hero_path) or {}
    if game_status(e)[1] in ("warn", "plain"):
        self.start_job(self.hero_path)
    else:
        self.open_game(self.hero_path)


def hero_play_sync(self):
    """نص زر التشغيل في «آخر ما لعبت» حسب حالة اللعبة."""
    e = lib_get(self.hero_path) or {}
    running = self.hero_path in self.running
    arab_ = game_status(e)[1] in ("ok", "warn", "info") and not e.get("original")
    self.hero_play.setText(" قيد التشغيل" if running else " العب معرّبة" if arab_ else " العب")
    self.hero_play.setEnabled(not running)


LIB_STATES = [("all", "الكل"), ("done", "معرّبة"), ("wait", "بانتظار التعريب"), ("not", "غير مثبتة")]


def build_lib_bar(self):
    """صف التبويبات فوق الأغلفة: المصدر مع العدد، ثم الكل / معرّبة / بانتظار التعريب، ثم ⋮ (الترتيب والتحديث)."""
    main_ = self

    class Bar(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.fit()

        def fit(self):  # لا يتسع السطر للتبويبات والاختيار معاً: سطران
            need = main_.lib_tabs.sizeHint().width() + tail.sizeHint().width() + 24
            d_ = QtWidgets.QBoxLayout.Direction
            want = d_.TopToBottom if need > self.width() else d_.LeftToRight
            if bl.direction() != want:
                bl.setDirection(want)
    bar = Bar()
    bl = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight, bar)
    bl.setContentsMargins(0, 2, 0, 0)
    bl.setSpacing(14)
    self.lib_tabs = QtWidgets.QFrame()
    self.lib_tabs.setObjectName("libTabs")
    tl = QtWidgets.QHBoxLayout(self.lib_tabs)
    tl.setContentsMargins(0, 0, 0, 0)
    tl.setSpacing(22)
    bl.addWidget(self.lib_tabs, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)  # Left = البداية
    bl.addStretch(1)
    tail = QtWidgets.QWidget()
    tr = QtWidgets.QHBoxLayout(tail)
    tr.setContentsMargins(0, 0, 0, 0)
    tr.setSpacing(8)
    self.lib_seg = segment(self.LIB_STATES, self.lib_filter_set)
    self.lib_seg.btns["not"].setVisible(bool(self.stores_linked()))
    self.lib_seg.btns[self.lib_filter].setChecked(True)
    tr.addWidget(self.lib_seg)
    for b in self.build_owned_tools(tail):
        tr.addWidget(b)
    tr.addWidget(self.build_lib_view_btn())
    self.lib_more = button("", "pillIcon", None, "الترتيب، وألعاب Windows فقط، وتحديث التعريب لكل الألعاب")
    self.lib_more.setAccessibleName("ترتيب المكتبة وخياراتها")
    self.lib_more.setIcon(make_icon("dots", colors["muted"], 20))
    self.lib_more.clicked.connect(lambda *_: self.build_lib_menu().popup(
        self.lib_more.mapToGlobal(QtCore.QPoint(0, self.lib_more.height() + 6))))
    tr.addWidget(self.lib_more)
    bl.addWidget(tail, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    self.lib_bar = bar
    return bar


def build_lib_filter_menu(self):
    """الفلاتر (X في ستيم دك): الحالات كلها كما في صف التبويبات، وألعاب ويندوز فقط."""
    m = QtWidgets.QMenu(self)
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    grp = QtGui.QActionGroup(m)
    for k, t in self.LIB_STATES:
        if k == "not" and not self.stores_linked():
            continue
        a = m.addAction(t, lambda k=k: (self.lib_seg.btns[k].setChecked(True), self.lib_filter_set(k)))
        a.setCheckable(True)
        a.setChecked(self.lib_filter == k)
        grp.addAction(a)
    m.addSeparator()
    a = m.addAction("ألعاب Windows فقط")
    a.setCheckable(True)
    a.setChecked(bool(cfg.get("lib_win")))
    a.toggled.connect(lambda on: (cfg.__setitem__("lib_win", bool(on)), save_cfg(cfg), self.refresh_library()))
    return m


def build_lib_menu(self):
    m = QtWidgets.QMenu(self)
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    grp = QtGui.QActionGroup(m)
    for i in self.LIB_SORT_MENU:
        a = m.addAction(self.LIB_SORTS[i], lambda i=i: self.lib_set_sort(i))
        a.setCheckable(True)
        a.setChecked(i == self.lib_sort)
        grp.addAction(a)
    m.addSeparator()
    a = m.addAction("ألعاب Windows فقط")
    a.setCheckable(True)
    a.setChecked(bool(cfg.get("lib_win")))
    a.toggled.connect(lambda on: (cfg.__setitem__("lib_win", bool(on)), save_cfg(cfg), self.refresh_library()))
    m.addSeparator()
    m.addAction("🔄  تحديث التعريب لعدة ألعاب…", self.batch_ui)
    return m


def lib_col_sort(self, i):
    """عنوان عمود في القائمة: يرتّب به، وإن كان الترتيب به يعكسه."""
    self.lib_set_sort(i, i == self.lib_sort and not self.lib_rev)


def lib_set_sort(self, i, rev=False):
    self.lib_sort = cfg["lib_sort"] = i
    self.lib_rev = cfg["lib_rev"] = bool(rev)
    save_cfg(cfg)
    self.refresh_library()


def lib_filter_set(self, k):
    self.lib_filter = k
    if k != "not":  # المكتبة تفتح دائماً على ما هو على الجهاز
        cfg["lib_filter"] = k
        save_cfg(cfg)
    else:
        self.big_grid = BIGMODE["on"]  # في الشاشة الكبيرة: شبكة، وصف الأغلفة لما على الجهاز
        if not self.stores_games:
            self.stores_shown()
    self.lib_seg.btns[k].setChecked(True)
    self.refresh_library()
    self.lib_fade()


def lib_source_set(self, k):
    self.lib_source = k
    self.refresh_library()
    self.lib_fade()


def lib_fade(self):
    """ألعاب التصفية الجديدة تظهر بتدرّج بدل أن تتبدل فجأة."""
    for w in [self.shelf] if self.shelf.isVisible() else self.sections:
        self.fade_in(w, DS_MOTION["base"], slide=False)


def lib_tabs_sync(self, items):
    """تبويبات المصدر بأعدادها: «الكل» ثم كل مصدر فيه ألعاب، الأكثر أولاً."""
    n = {}
    for x in items:
        k = game_source_name(x)
        n[k] = n.get(k, 0) + 1
    if self.lib_source not in n:
        self.lib_source = "all"
    want = [("all", "الكل", len(items))] + [(k, k, c) for k, c in sorted(n.items(), key=lambda kv: (-kv[1], kv[0]))]
    tl = self.lib_tabs.layout()
    if want != getattr(self, "_lib_tabs_now", None) or BIGMODE["on"] != getattr(self, "_lib_tabs_big", False):
        self._lib_tabs_now, self._lib_tabs_big = want, BIGMODE["on"]
        while tl.count():
            w = tl.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.source_tabs = {}
        for k, t, c in want:
            b = SourceTab(t, c)
            b.clicked.connect(lambda *_, k=k: self.lib_source_set(k))
            tl.addWidget(b)
            self.source_tabs[k] = b
        QtCore.QTimer.singleShot(0, self.lib_bar.fit)
    for k, b in self.source_tabs.items():
        b.setChecked(k == self.lib_source)


def update_home_hero(self, items):
    """سطر عدد الألعاب و«أكمل اللعب». العدد للبطاقات (أجزاء اللعبة الواحدة بطاقة)، كعدد تبويب «الكل»."""
    recent = [x for x in items if x.get("last_played") and os.path.exists(x.get("path", ""))]
    try:
        cards = lib_collapse_groups(items)
        done_n = sum(1 for x in cards if game_status(x)[1] in ("ok", "info"))
        secs = sum(x.get("playtime") or 0 for x in items)
        texts = sum(x.get("done") or 0 for x in items)
        self.lib_count.setToolTip("%s بالعربية، ووقت اللعب %s" % (
            ar_texts(texts), ("%.0f ساعة" % (secs / 3600)) if secs >= 3600 else ("%d دقيقة" % (secs // 60))))
        games = ar_n(len(cards), "لعبة واحدة", "لعبتان", "ألعاب", "لعبة")
        self.lib_count.setText("" if not cards else games + (
            "، تتكلم %d منها العربية" % done_n if 0 < done_n < len(cards) else
            "، كلها تتكلم العربية" if done_n else "، لم تُعرّب بعد"))
        self.accounts_side_update()
    except Exception as ex:  # noqa
        _diag("side panel: %r" % ex)
    if not recent:
        self.cont_card.hide()
        self.hero_path = None
        return
    e = max(recent, key=lambda x: x.get("last_played") or 0)
    self.hero_path = e.get("path")
    self.cont_card.show()
    self.hero_title.setToolTip(e.get("name", ""))
    self.cont_card.fit_title()
    self.hero_meta.setText("آخر ما لعبت، " + fmt_ago(e.get("last_played")))
    total, done = e.get("total") or 0, e.get("done") or 0
    for w in (self.hero_line, self.hero_pct):
        w.setVisible(bool(total))
    self.hero_line.setRange(0, max(1, total))
    self.hero_line.setValue(done)
    self.hero_pct.setText("%d٪" % (done * 100 // max(1, total)))
    self.hero_pct.setProperty("full", "true" if done >= total else "false")
    repolish(self.hero_pct)
    tone = game_status(e)[1]
    self.hero_more.setText({"warn": "أكمل التعريب", "plain": "عرّبها"}.get(tone, "صفحة اللعبة"))
    self.hero_play_sync()
    self.cont_art.set_image(find_hero(e, allow_net=False) or find_wide(e, allow_net=False), e.get("name"))
    self.ensure_hero(e, lambda path, w=self.cont_art, n=e.get("name"), p=self.hero_path:
                     self.hero_path == p and w.set_image(path, n))

def ensure_hero(self, e, apply):
    """يجلب الصورة العريضة من الإنترنت مرة يومياً على الأكثر، ثم يعرضها."""
    if find_hero(e, allow_net=False) or time.time() - (e.get("hero_tried") or 0) < 86400:
        return
    lib_set(e.get("path"), hero_tried=time.time())

    def job():
        hp = find_hero(e, allow_net=True)
        if hp:
            self.bridge.ui.emit(lambda: apply(hp))
    threading.Thread(target=job, daemon=True).start()

# ================= الألعاب المنقولة يدوياً =================
def track_moved_games(self):
    """في الخلفية: يعطي الألعاب بصمة، ويبحث عن المفقودة منها وينقل بياناتها لمكانها الجديد."""
    if getattr(self, "_tracking", False):
        return
    self._tracking = True

    def work():
        moved, repaired = [], [0]
        try:
            lib_ensure_marks()
            lib_fill_times()  # وقتا التثبيت واكتمال التعريب لألعاب أُضيفت قبل حفظهما
            repaired[0] = lib_repair_content_roots()  # ألعاب عُرّبت في مجلد أعمق وبقيت «غير معرّبة»
            for old, new in find_moved_games():
                migrate_game_path(old, new)
                moved.append((old, new))
            lib_ensure_marks()
        except Exception:  # noqa
            pass

        def done():
            self._tracking = False
            if repaired[0] and not moved:
                self.refresh_library()
            if not moved:
                return
            self.refresh_library()
            names = ["%s ← %s" % ((lib_get(n) or {}).get("name") or game_name(n),
                                  os.path.basename(os.path.dirname(n))) for _o, n in moved]
            self.statusBar().showMessage("✔ وجدت ألعاباً نقلتها وحدّثت مكانها: " + "، ".join(names), 15000)
            if getattr(self, "game_path", None) and self.pages.currentIndex() == 4:
                for o, n in moved:
                    if os.path.abspath(o) == os.path.abspath(self.game_path):
                        self.open_game(n)
        self.bridge.ui.emit(done)
    threading.Thread(target=work, daemon=True).start()

def gamehub_bepinex_hint(self, p):
    """ألعاب Unity في GameHub: ملف الترجمة (winhttp.dll) لا يعمل إلا بإعداد واحد في GameHub.
            إن لم يسبق أن عمل في هذه اللعبة نشرح الخطوة مرة واحدة."""
    e = lib_get(p) or {}
    root = e.get("path") or p
    if e.get("engine") != "unity" or not os.path.exists(os.path.join(root, "winhttp.dll")):
        return
    if os.path.exists(os.path.join(root, "BepInEx", "LogOutput.log")) or e.get("gh_hint_shown"):
        return
    lib_set(p, gh_hint_shown=True)
    d = QtWidgets.QMessageBox(self)
    d.setWindowTitle("خطوة واحدة للتعريب أثناء اللعب")
    d.setText("حتى يعرّب البرنامج «%s» أثناء اللعب، فعّل ملف الترجمة في GameHub مرة واحدة:\n\n"
              "1. في GameHub افتح صفحة اللعبة واضغط ⋮ بجانب Play ثم Game Settings\n"
              "2. من General اضغط + بجانب Environment variables\n"
              "3. اكتب في المفتاح: WINEDLLOVERRIDES\n"
              "   وفي القيمة: winhttp=n,b\n"
              "4. أغلق اللعبة وشغّلها من جديد\n\n"
              "أول تشغيل بعدها يأخذ دقيقة أو دقيقتين لتجهيز الترجمة." % (e.get("name") or game_name(root)))
    cp = d.addButton("نسخ القيمة", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    d.addButton("حسناً", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    d.exec()
    if d.clickedButton() is cp:
        QtWidgets.QApplication.clipboard().setText("winhttp=n,b")

def gamehub_auto_sync(self):
    """ألعاب GameHub تظهر في المكتبة وحدها، بلا «اكتشاف» ولا إضافة يدوية."""
    if sys.platform != "darwin" or getattr(self, "_gh_syncing", False):
        return
    self._gh_syncing = True

    def work():
        try:
            added = gamehub_sync()
        except Exception as ex:  # noqa
            _diag("gamehub sync: %r" % ex)
            added = []

        def done():
            self._gh_syncing = False
            if added:
                self.refresh_library()
                self.statusBar().showMessage("✔ أُضيفت من GameHub تلقائياً: " + "، ".join(added), 12000)
        self.bridge.ui.emit(done)
    threading.Thread(target=work, daemon=True).start()

def relocate_game(self, p):
    e = lib_get(p) or {}
    start = os.path.dirname(os.path.dirname(os.path.abspath(p)))
    if not os.path.isdir(start):
        start = os.path.expanduser("~")
    new = QtWidgets.QFileDialog.getExistingDirectory(
        self, "اختر مجلد «%s» في مكانه الجديد" % (e.get("name") or game_name(p)), start)
    if not new:
        return
    new = os.path.abspath(new)
    gid = game_mark(new)
    if e.get("gid") and gid and gid != e["gid"]:
        QtWidgets.QMessageBox.warning(self, "مجلد مختلف", "هذا المجلد لعبة أخرى من مكتبتك، وليس «%s»."
                                      % (e.get("name") or game_name(p)))
        return
    if not gid:
        try:
            info = detect_game(new)
        except Exception:  # noqa
            info = {}
        if e.get("engine") and info.get("engine") and info["engine"] != e["engine"]:
            r = QtWidgets.QMessageBox.question(
                self, "تأكيد", "يبدو أن هذا المجلد ليس نفس اللعبة (المحرك مختلف). أكمل على أي حال؟")
            if r != QtWidgets.QMessageBox.StandardButton.Yes:
                return
    migrate_game_path(p, new)
    lib_ensure_marks()
    self.refresh_library()
    self.statusBar().showMessage("✔ حُدّث مكان اللعبة، وانتقل معها تعريبها وبياناتها", 8000)
    self.open_game(new)

def lib_kbd_sync(self):
    """تلميح Ctrl+K: يختفي مع أول حرف، وحين يضيق الحقل فيقع فوق نصه."""
    self.lib_kbd.setVisible(not self.lib_search.text() and not BIGMODE["on"] and self.lib_search.width() >= 300)

def lib_text_search(self):
    """جملة مترجمة: في أي لعبة ظهرت؟ نقرأ ترجمات الألعاب المحفوظة في الخلفية، بعد توقف الكتابة بلحظة."""
    q = self.lib_search.text().strip().lower()
    if len(q) < 3 or self.lib_hits[0] == q:
        return
    paths = [x["path"] for x in lib_load() if x.get("path")]

    def job():
        hits = {}
        for p in paths:
            if self.lib_search_q != q:
                return
            hit = lib_text_find(p, q)
            if hit:
                hits[p] = hit

        def done():
            if self.lib_search.text().strip().lower() == q:
                self.lib_hits = (q, hits)
                self.refresh_library()
        self.bridge.ui.emit(done)
    self.lib_search_q = q
    threading.Thread(target=job, daemon=True).start()

def refresh_library(self):
    """إعادة بناء المكتبة بعد انتهاء الحدث الحالي (حذف بطاقة وقائمتها مفتوحة يسبب انهيار Qt)."""
    if getattr(self, "_refresh_pending", False):
        return
    self._refresh_pending = True
    QtCore.QTimer.singleShot(0, self._do_refresh_library)

def _do_refresh_library(self):
    self._refresh_pending = False
    if time.time() - getattr(self, "_pruned_t", 0) > 60:  # ألعاب حُذفت من itch أو Steam ولم تُعرَّب: تختفي وحدها
        self._pruned_t = time.time()
        try:
            lib_prune_missing()
            lib_fix_names()
            lib_groups_sync()
        except Exception:  # noqa
            pass
    every = lib_load()
    items = lib_collapse_groups(every)  # الأجزاء المتعددة للعبة واحدة تظهر لعبةً واحدة
    q = str(self.lib_search.text()).strip().lower() if hasattr(self, "lib_search") else ""
    q = "" if q.startswith("<") else q
    if q:
        hits = self.lib_hits[1] if self.lib_hits[0] == q else {}
        items = [x for x in items if q in x.get("name", "").lower() or x.get("path") in hits]
    dls = self.lib_downloads()  # ما يتنزّل الآن: بطاقات في أول المكتبة، ليست في ملفها
    self.lib_dl_keys = [j["key"] for j in dls]
    every = every or dls
    dls = [j for j in dls if q in (j.get("title") or "").lower()]
    owned = self.lib_filter == "not"
    self.owned_sync(owned)
    if not owned:
        self.lib_tabs_sync(items + [{"source": STORE_NAMES.get(j.get("store"), "")} for j in dls])
    dls = [j for j in dls if self.lib_source in ("all", STORE_NAMES.get(j.get("store")))] if self.lib_filter == "all" else []
    if self.lib_source != "all":
        items = [x for x in items if game_source_name(x) == self.lib_source]
    f = self.lib_filter
    if owned:
        items, dls = [], []
    if f == "done":
        items = [x for x in items if game_status(x)[1] in ("ok", "info")]
    elif f == "wait":
        items = [x for x in items if game_status(x)[1] in ("warn", "plain")]
    if cfg.get("lib_win"):
        items = [x for x in items if os.path.exists(x.get("path", "")) and
                 (find_launch(x) or {}).get("kind") in ("win", "nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love")]
    mode = self.lib_sort
    self.update_home_hero(every)  # قبل owned_cards: «غير مثبتة» تكتب عددها مكانه
    cards = self.lib_sorted(self.owned_cards(q) if owned else [GameCard(self, x) for x in items])
    self.lib_any = bool(every)
    self.home_stack.setCurrentIndex(1 if every or self.stores_linked() else 0)
    if BIGMODE["on"]:
        self.shelf.set_items([c.it for c in cards if isinstance(c, GameCard)])
    self.big_shelf_sync()
    if q:
        self.lib_count.setText("%s لهذا البحث" % ar_n(len(items), "لعبة واحدة", "لعبتان", "ألعاب", "لعبة") if items else
                               "لا نتائج لهذا البحث")
        one = next(iter(hits.values()), "") if len(hits) == 1 else ""
        if one:
            self.lib_count.setText("«%s» في %s" % (one[:60], (lib_get(next(iter(hits))) or {}).get("name", "")))
    if q or f != "all" or self.lib_source != "all" or cfg.get("lib_recent", True) is False:
        self.cont_card.hide()
    parts = [("", cards)]
    if mode == 4 or mode == 3 and not owned:  # تجميع حسب المصدر أو المحرك (الأكثر ألعاباً أولاً)
        bucket = {}
        for c in cards:
            k_ = c.side() if mode == 4 else c.engine()
            bucket.setdefault(k_, []).append(c)
        parts = sorted(bucket.items(), key=lambda kv: (-len(kv[1]), kv[0]), reverse=self.lib_rev)
        if dls:
            parts.insert(0, ("تتنزّل الآن", []))
    if dls:
        parts[0] = (parts[0][0], [DlCard(self, j) for j in dls] + parts[0][1])
    self.lib_new_sync()
    self.lib_sections_fill([x for x in parts if x[1]])
    empty = None
    if not every and not owned:
        empty = empty_state("library", "مكتبتك فارغة",
                            "أضف مجلد لعبة، أو ثبّت لعبة من حساباتك: تجدها في «غير مثبتة».",
                            "اكتشف ألعابي المثبتة", self.discover_ui)
    elif not self.sections and not owned:
        empty = empty_state("search", "لا توجد ألعاب بهذا البحث أو الفلتر",
                            "جرّب كلمة أخرى، أو اعرض كل الألعاب.", "اعرض كل الألعاب", self.lib_reset_view)
    if self.lib_empty is not None:
        self.lib_empty.hide()
        self.lib_empty.deleteLater()
    self.lib_empty = empty
    if empty is not None:
        self.sections_box.insertWidget(self.sections_box.indexOf(self.lib_new_box) + 1, empty)
    if self.pages.currentIndex() == 4 and getattr(self, "game_path", None) and lib_get(self.game_path):
        self.open_game(self.game_path)

def lib_sorted(self, cards):
    """بالترتيب المختار. المتساوية بالاسم. التجميع: داخل كل قسم الأحدث نشاطاً، و«غير مثبتة» بلا محرك فبالاسم."""
    mode, rev = self.lib_sort, self.lib_rev
    by = {1: None, 2: lambda c: c.played(), 5: lambda c: c.state()[2] or 0, 6: lambda c: c.last()}.get(mode, lambda c: c.recent())
    if mode == 3 and self.lib_filter == "not":
        by = None
    cards = sorted(cards, key=lambda c: c.name.lower(), reverse=rev and mode == 1)
    if by:
        cards.sort(key=by if rev and mode not in (3, 4) else lambda c: -by(c))
    return cards


def lib_sections_fill(self, parts):
    """يوزع الألعاب [(العنوان، [LibCard])] على أقسام المكتبة: القسم الموجود يبقى مكانه وتتبدل ألعابه، فلا تُبنى الصفحة
    من جديد ولا يتحرك التمرير، والتحديد يبقى على لعبته ولو انتقلت إلى قسم آخر."""
    pad = getattr(self, "pad", None)
    was = next((g for g in self.grids if g.currentRow() >= 0), None)
    sel = was.card(was.currentIndex()).key if was else None
    pos = self.sections_box.indexOf(self.lib_head) + 1
    while len(self.sections) < len(parts):
        s = LibSection(self)
        self.sections_box.insertWidget(pos + len(self.sections), s)
        self.sections.append(s)
    while len(self.sections) > len(parts):
        s = self.sections.pop()
        self.sections_box.removeWidget(s)
        s.hide()
        s.deleteLater()
    self.lib_cards = {c.key: c for _t, cards in parts for c in cards}
    for s, (title, cards) in zip(self.sections, parts):
        s.fill(title, cards)
    self.grids = [s.grid for s in self.sections]
    self.lib_head.sync()
    now = self.lib_cards.get(sel)
    if now is not None and now.grid is not was:
        now.grid.setCurrentRow(now.grid.rows[sel])
        if pad is not None and pad.cur is was:
            pad.cur = now.grid


def lib_touch(self, key):
    """تغيّرت حال لعبة (تشغيل، تعريب، تنزيل، غلاف): بطاقتها وحدها تُرسم من جديد."""
    card = self.lib_cards.get(key)
    if card is not None and card.grid is not None:
        try:
            card.grid.touch(key)
        except RuntimeError:  # أُغلق البرنامج
            pass
