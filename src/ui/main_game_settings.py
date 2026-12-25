# @arabizer-part indent=8
# ================= صفحة «إعدادات اللعبة» =================
# صفحة مستقلة (PAGE_GAME_SETTINGS) تُفتح من زر «إعدادات اللعبة» في صفحة اللعبة: أقسام يميناً
# (GAME_SET_SECTIONS) ومحتوى القسم بجانبها. المحتوى تبنيه open_game لكل لعبة ويسلّمه لـ game_settings_fill.
def build_game_settings_page(self):
    main_ = self

    class GsPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            wide = self.width() >= 900
            pv.setContentsMargins(48 if wide else 28, 28, 48 if wide else 28, 0)
            hl.setSpacing(56 if wide else 28)
            main_.gs_nav.setFixedWidth(200 if wide else 160)
    page = GsPage()
    pv = QtWidgets.QVBoxLayout(page)
    pv.setSpacing(DS_SPACE[3])
    self.gs_back = button("", "quiet", lambda: self.go(4))
    self.gs_back.setAccessibleName("رجوع إلى صفحة اللعبة")
    self.gs_back.setIcon(make_icon("back", colors["muted"], 16))
    self.gs_back.setIconSize(QtCore.QSize(16, 16))
    pv.addWidget(self.gs_back, 0, Qt.AlignmentFlag.AlignLeft)  # Left = بداية السطر (اليمين)
    pv.addWidget(label("إعدادات اللعبة", "pageH1"))
    hl = QtWidgets.QHBoxLayout()
    pv.addLayout(hl, 1)
    self.gs_nav = QtWidgets.QFrame()
    self.gs_nav.setObjectName("setNav")
    self.gs_nav_l = QtWidgets.QVBoxLayout(self.gs_nav)
    self.gs_nav_l.setContentsMargins(0, 0, 0, DS_SPACE[3])
    self.gs_nav_l.setSpacing(2)
    self.gs_stack = QtWidgets.QStackedWidget()
    hl.addWidget(self.gs_nav)
    hl.addWidget(self.gs_stack, 1)
    self.gs_btns = {}
    self.gs_key = None  # القسم المفتوح: يبقى عند إعادة بناء الصفحة بعد تغيير إعداد
    return page

def game_settings_fill(self, p, name, sec):
    """يبني أقسام «إعدادات اللعبة» من عناصرها (sec: مفتاح القسم ← قائمة عناصر). القسم الفارغ لا يظهر."""
    self.gs_back.setText(" " + (name or game_name(p)))
    while self.gs_nav_l.count():
        it = self.gs_nav_l.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
    while self.gs_stack.count():
        w_ = self.gs_stack.widget(0)
        self.gs_stack.removeWidget(w_)
        w_.hide()
        w_.deleteLater()
    self.gs_btns = {}
    old_pill = getattr(self, "gs_pill", None)
    if old_pill is not None:
        old_pill.hide()
        old_pill.deleteLater()
    nav_btns = []
    grp = QtWidgets.QButtonGroup(self.gs_nav)
    for key, title in GAME_SET_SECTIONS:
        items = sec.get(key) or []
        if not items:
            continue
        b = QtWidgets.QPushButton(title)
        b.setObjectName("setNavBtn")
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        grp.addButton(b)
        self.gs_nav_l.addWidget(b)
        nav_btns.append(b)
        sc = QtWidgets.QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QtWidgets.QWidget()
        body.setObjectName("scrollBody")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(0, 0, DS_SPACE[2], 40)
        bv.setSpacing(DS_SPACE[5])
        bv.addWidget(label(title, "setH1"))
        for w_ in items:
            bv.addWidget(w_)
        bv.addStretch(1)
        body.setMaximumWidth(720)
        sc.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignAbsolute)
        sc.setWidget(body)
        i = self.gs_stack.addWidget(sc)

        def _show(_=False, i=i, b=b, key=key):
            b.setChecked(True)
            changed = self.gs_stack.currentIndex() != i
            self.gs_stack.setCurrentIndex(i)
            self.gs_key = key
            if changed and self.pages.currentIndex() == PAGE_GAME_SETTINGS:
                self.fade_in(self.gs_stack.currentWidget().widget(), DS_MOTION["base"])
        b.toggled.connect(lambda on, f=_show: on and f())
        self.gs_btns[key] = _show
    self.gs_nav_l.addStretch(1)
    self.gs_pill = SlidePill(self.gs_nav, nav_btns)  # خلفية القسم المختار، كما في الإعدادات
    first = self.gs_btns.get(self.gs_key) or next(iter(self.gs_btns.values()), None)
    if first:
        first()

def open_game_settings(self, p=None, key=None):
    """صفحة إعدادات اللعبة المفتوحة (أو p)، على القسم key إن وُجد."""
    if p and p != getattr(self, "game_path", None):
        self.open_game(p)
    if not getattr(self, "game_path", None):
        return
    if key in self.gs_btns:
        self.gs_btns[key]()
    self.go(PAGE_GAME_SETTINGS)
