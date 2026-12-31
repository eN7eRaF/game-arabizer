# @arabizer-part indent=8
# ================= وضع الشاشة الكبيرة =================
BIG_TABS = [(t, pg) for _ic, t, pg in NAV_SECTIONS if pg != PAGE_SCREEN]

def build_big_bar(self):
    """شريط علوي بالأقسام (مثل Big Picture): المكتبة، المتاجر، العمليات، الإعدادات + الساعة + زر الخروج."""
    bar = QtWidgets.QFrame()
    bar.setObjectName("bigBar")
    bar.setFixedHeight(78)
    hl = QtWidgets.QHBoxLayout(bar)
    hl.setContentsMargins(26, 10, 26, 10)
    hl.setSpacing(12)
    lg = QtWidgets.QLabel("ع")
    lg.setObjectName("bigLogo")
    lg.setFixedSize(36, 36)
    lg.setAlignment(Qt.AlignmentFlag.AlignCenter)
    hl.addWidget(lg)
    hl.addSpacing(18)
    self.big_back = QtWidgets.QPushButton("رجوع")
    self.big_back.setObjectName("bigBack")
    self.big_back.setIcon(make_icon("back", colors["text"], 20))
    self.big_back.setCursor(Qt.CursorShape.PointingHandCursor)
    self.big_back.clicked.connect(lambda *_: self.big_go_back())
    self.big_back.hide()
    hl.addWidget(self.big_back)
    self.big_tabs = []
    grp = QtWidgets.QButtonGroup(bar)
    for t, i in self.BIG_TABS:
        b = QtWidgets.QPushButton(t)
        b.setObjectName("bigTab")
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda _=False, i=i: self.pages.currentIndex() != i and self.go(i))
        grp.addButton(b)
        hl.addWidget(b)
        self.big_tabs.append((b, i))
    hl.addStretch(1)
    self.big_clock = QtWidgets.QLabel()
    self.big_clock.setObjectName("bigClock")
    hl.addWidget(self.big_clock)
    q = QtWidgets.QPushButton("خروج")
    q.setObjectName("bigQuit")
    q.setCursor(Qt.CursorShape.PointingHandCursor)
    q.setToolTip("إغلاق البرنامج")
    q.clicked.connect(lambda *_: self.quit_app())
    hl.addWidget(q)
    self.big_quit = q
    t_ = QtCore.QTimer(bar)
    t_.timeout.connect(lambda: self.big_clock.setText(time.strftime("%H:%M")))
    t_.start(10000)
    self.big_clock.setText(time.strftime("%H:%M"))
    return bar

def big_sync(self, i=None):
    if not hasattr(self, "big_tabs"):
        return
    i = self.pages.currentIndex() if i is None else i
    sec = nav_section_page(i)
    for b, k in self.big_tabs:
        b.setChecked(k == sec)
    self.big_back.setVisible(i in (4, 8, PAGE_SCREEN, PAGE_GAME_SETTINGS) or i == 7 and self.shop_in_grid())

def big_shelf_sync(self):
    """صف الأغلفة أو الشبكة المعتادة: الصف في الشاشة الكبيرة فقط، وما دامت في المكتبة ألعاب."""
    on = bool(BIGMODE["on"] and not self.big_grid and self.home_stack.currentIndex() == 1
              and self.lib_any and not self.lib_search.text().strip())
    new = on and self.shelf.isHidden()
    self.home_page.setVisible(not on)
    self.shelf.setVisible(on)
    self.big_col.update()
    pad = getattr(self, "pad", None)
    if pad is not None:
        pad.hints()
        if new:  # ظهر الصف بعد اختيار اليد لأول عنصر: التحديد على الغلاف لا على زر في الشريط العلوي
            QtCore.QTimer.singleShot(0, lambda: pad.on_shelf() and pad._set(pad._first()))

def big_grid_set(self, on):
    self.big_grid = bool(on)
    if not on:
        self.lib_search.clear()
        if self.lib_filter == "not":  # صف الأغلفة لما على الجهاز
            self.lib_filter_set("all")
    self.big_shelf_sync()
    pad = getattr(self, "pad", None)
    if pad is not None:
        QtCore.QTimer.singleShot(120, lambda: pad._set(pad._first()))

def big_go_back(self):
    if self.pages.currentIndex() == 0:
        self.big_grid_set(False)
        return
    if self.pages.currentIndex() == PAGE_GAME_SETTINGS:
        self.go(4)
    elif self.pages.currentIndex() in (3, 4, 7, 8):
        self.go_back()
    else:
        self.go(0)

def big_section(self, d):
    """L1/R1: القسم السابق/التالي."""
    secs = [k for _, k in self.BIG_TABS]
    i = nav_section_page(self.pages.currentIndex())
    cur = secs.index(i) if i in secs else 0
    self.go(secs[(cur + d) % len(secs)])

def set_big(self, on, remember=False):
    """تشغيل/إيقاف وضع الشاشة الكبيرة (مع ملء الشاشة)."""
    on = bool(on)
    if remember:
        cfg["big_mode"] = "on" if on else "off"
        save_cfg(cfg)
        cb = getattr(self, "big_combo", None)
        if cb is not None:
            cb.blockSignals(True)
            cb.setCurrentIndex({"auto": 0, "on": 1, "off": 2}.get(cfg["big_mode"], 0))
            cb.blockSignals(False)
    if on == BIGMODE["on"]:
        return
    BIGMODE["on"] = on
    self.big_grid = self.lib_filter == "not"  # «غير مثبتة» شبكة دائماً
    f = app.font()
    f.setPixelSize(19 if on else 15)
    app.setFont(f)
    app.setStyleSheet(big_sheet(qss(cfg["theme"], cfg.get("accent"))[1]))
    self.big_bar.setVisible(on)
    self.lib_kbd_sync()
    self.cont_card.setMinimumHeight(290 if on else 220)
    self.lib_view_apply()
    self.refresh_library()  # التبويبات والأغلفة بمقاس الوضع الجديد
    self.stores_populate()
    self.side_wrap.setVisible(not on)
    self.big_sync()
    if on:
        self.showFullScreen()
    elif not game_mode_session():
        self.showNormal()
    for h in self.findChildren(StoreGridHost):
        h.fit()
    if self.pages.currentIndex() == 4 and getattr(self, "game_path", None):
        self.open_game(self.game_path)
    pad = getattr(self, "pad", None)
    if pad is not None:
        pad.restyle()
        QtCore.QTimer.singleShot(250, lambda: pad._set(pad._first()))

