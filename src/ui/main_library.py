# @arabizer-part indent=8
# ================= الصفحة الرئيسية: مكتبة الألعاب =================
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

        def showEvent(self, ev):
            super().showEvent(ev)
            QtCore.QTimer.singleShot(0, main_.align_side)

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            main_.align_side()
            side = getattr(main_, "home_side", None)
            if side is not None:
                side.setVisible(self.width() >= 1020 and not BIGMODE["on"])  # الشاشة الكبيرة: الألعاب فقط
            for g in getattr(main_, "grids", []):
                try:
                    g.relayout()
                except RuntimeError:
                    pass
    page = HomePage()
    self.home_page = page
    outer = QtWidgets.QHBoxLayout(page)
    outer.setContentsMargins(26, 22, 30, 0)
    outer.setSpacing(30)
    left = QtWidgets.QVBoxLayout()
    left.setSpacing(18)

    ttl = QtWidgets.QLabel("ألعابي")
    ttl.setStyleSheet("font-size: 40px; font-weight: 300; background: transparent;")
    ttl.setContentsMargins(0, 0, 0, 6)  # نقاط الياء تنزل تحت السطر في الخط الخفيف
    left.addWidget(ttl)
    # ---- شريط الأدوات: التصفية والترتيب والإضافة والبحث ----
    hdr = QtWidgets.QHBoxLayout()
    hdr.setSpacing(12)
    self.lib_filter = cfg.get("lib_filter", "all")
    self.lib_filter_cb = QtWidgets.QComboBox()
    self.lib_filter_cb.setObjectName("pillCombo")
    self.lib_filter_cb.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
    for k, t in (("all", "الكل"), ("done", "معرّبة"), ("part", "قيد التعريب"), ("none", "غير معرّبة"),
                 ("win", "ألعاب ويندوز")):
        if k == "win":
            self.lib_filter_cb.addItem(brand_icon("windows", "#E8EAF0", 16), t, k)
        else:
            self.lib_filter_cb.addItem(t, k)
    self.lib_filter_cb.setCurrentIndex(max(0, self.lib_filter_cb.findData(self.lib_filter)))

    def _filter_changed(_i):
        self.lib_filter = self.lib_filter_cb.currentData() or "all"
        cfg["lib_filter"] = self.lib_filter
        save_cfg(cfg)
        self.refresh_library()
    self.lib_filter_cb.currentIndexChanged.connect(_filter_changed)
    self.lib_filter_cb.hide()  # تُختار من لوحة «فلترة» الزجاجية
    self.lib_filter_btn = button("فلترة", "pillBtn", lambda: self.open_glass_filters(
        self.lib_filter_btn, [("الحالة", self.lib_filter_cb)], self.lib_filter_label))
    self.lib_filter_btn.setIcon(make_icon("filter", "#E8EAF0", 16))
    hdr.addWidget(self.lib_filter_btn)
    self.lib_filter_label()
    hdr.addWidget(self.lib_filter_cb)
    self.lib_sort = QtWidgets.QComboBox()
    self.lib_sort.setObjectName("pillCombo")
    self.lib_sort.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
    self.lib_sort.addItems(["آخر نشاط", "الاسم (أ - ي)", "وقت اللعب", "تجميع حسب المحرك", "تجميع حسب المصدر"])
    self.lib_sort.setCurrentIndex(int(cfg.get("lib_sort", 0)))
    self.lib_sort.currentIndexChanged.connect(lambda i: (cfg.__setitem__("lib_sort", i), save_cfg(cfg),
                                                          self.refresh_library()))
    hdr.addWidget(self.lib_sort)
    sep = QtWidgets.QFrame()
    sep.setObjectName("vsep")
    sep.setFixedSize(1, 30)
    hdr.addWidget(sep)
    self.main_btn = button("إضافة لعبة", "white", None, "إضافة لعبة لمكتبتك (Ctrl+O لاختيار مجلد)")
    self.main_btn.setIcon(make_icon("plus", "#191B20", 20))
    add_menu = QtWidgets.QMenu(self.main_btn)
    add_menu.addAction("📁  اختيار مجلد لعبة…", self.pick_folder)
    add_menu.addAction("📄  اختيار ملف تشغيلها (exe أو app)…", self.pick_file)
    add_menu.addSeparator()
    add_menu.addAction("🔍  اكتشاف ألعابي المثبتة تلقائياً", self.discover_ui)
    self.main_btn.setMenu(add_menu)
    hdr.addWidget(self.main_btn)
    self.batch_btn = button("", "pillIcon", self.batch_ui,
                            "تحديث الكل: تطبيق آخر إصلاحات التعريب على كل ألعابك، أو تعريب عدة ألعاب ورا بعض")
    self.batch_btn.setIcon(make_icon("refresh", "#C9CDD6", 20))
    hdr.addWidget(self.batch_btn)
    hdr.addStretch(1)
    self.lib_search = QtWidgets.QLineEdit()
    self.lib_search.setObjectName("searchBox")
    self.lib_search.setPlaceholderText("ابحث في ألعابك...")
    self.lib_search.setClearButtonEnabled(True)
    self.lib_search.setMinimumWidth(160)
    self.lib_search.setMaximumWidth(260)
    self.lib_search.addAction(make_icon("search", "#9197A3", 20), QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
    self.lib_search.textChanged.connect(lambda *_: self.refresh_library())
    hdr.addWidget(self.lib_search)
    left.addLayout(hdr)

    # بطاقة التقدم (تصميم مضغوط: مؤشر دائري، العنوان والحالة، النسبة، ثم المراحل والشريط)
    self.prog_card = card()
    self.prog_card.setObjectName("progCard")
    pv = QtWidgets.QVBoxLayout(self.prog_card)
    pv.setContentsMargins(16, 12, 16, 12)
    pv.setSpacing(8)
    self.pbar = ProgressLine(3)
    top = QtWidgets.QHBoxLayout()
    top.setSpacing(12)
    self.job_spin = SpinRing(self.pbar, lambda: getattr(main_, "busy", False), 40)
    top.addWidget(self.job_spin, 0, Qt.AlignmentFlag.AlignVCenter)
    tcol = QtWidgets.QVBoxLayout()
    tcol.setSpacing(1)
    self.job_title = label("", "progTitle")
    tcol.addWidget(self.job_title)
    self.status_lbl = label("", "progSub")
    self.status_lbl.setMinimumWidth(10)
    self.status_lbl.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
    tcol.addWidget(self.status_lbl)
    top.addLayout(tcol, 1)
    self.pct_lbl = label("", "progPct")
    top.addWidget(self.pct_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

    def _ibtn(ic, tip, cb, danger=False):
        b = QtWidgets.QToolButton()
        b.setObjectName("progBtnDanger" if danger else "progBtn")
        b.setIcon(make_icon(ic, "#FF8A8A" if danger else "#C9CDD6", 18))
        b.setIconSize(QtCore.QSize(16, 16))
        b.setFixedSize(32, 32)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda *_: cb())
        return b
    top.addWidget(_ibtn("list", "العمليات", lambda: self.open_ops()))
    self.cancel_btn = _ibtn("square", "إيقاف", self.cancel, True)
    top.addWidget(self.cancel_btn)
    self.close_prog = _ibtn("close", "إخفاء", lambda: self.prog_card.hide())
    top.addWidget(self.close_prog)
    pv.addLayout(top)
    pv.addWidget(self.pbar)
    st = QtWidgets.QHBoxLayout()
    st.setSpacing(6)
    self.stage_lbls = []
    for i, s_ in enumerate(STAGES):
        lb = label("%d  %s" % (i + 1, s_), "stage")
        st.addWidget(lb)
        self.stage_lbls.append(lb)
        if i < len(STAGES) - 1:
            ln = QtWidgets.QFrame()
            ln.setObjectName("stageLine")
            ln.setFixedSize(14, 2)
            st.addWidget(ln, 0, Qt.AlignmentFlag.AlignVCenter)
    st.addStretch(1)
    self.eta_lbl = label("", "progSub")
    st.addWidget(self.eta_lbl)
    pv.addLayout(st)

    def _pct():
        r = self.pbar.ratio()
        self.pct_lbl.setText("" if r is None else "%d%%" % int(round(r * 100)))
    self.pbar.changed.connect(_pct)
    self.log_toggle = button("عرض التفاصيل ▾", "link", self.toggle_log)
    self.log_toggle.setObjectName("progLink")
    pv.addWidget(self.log_toggle, 0, Qt.AlignmentFlag.AlignRight)
    self.logw = QtWidgets.QPlainTextEdit()
    self.logw.setReadOnly(True)
    self.logw.setMaximumHeight(150)
    self.logw.hide()
    pv.addWidget(self.logw)
    self.prog_card.hide()
    left.addWidget(self.prog_card)

    class _ShowWatch(QtCore.QObject):  # ظهور/اختفاء بطاقة التقدم: نعيد محاذاة اللوحة الجانبية تلقائياً
        def eventFilter(self_, obj, ev):
            if ev.type() in (QtCore.QEvent.Type.Show, QtCore.QEvent.Type.Hide, QtCore.QEvent.Type.Resize):
                QtCore.QTimer.singleShot(0, main_.align_side)
                QtCore.QTimer.singleShot(60, main_.align_side)
            return False
    self._prog_watch = _ShowWatch(page)
    self.prog_card.installEventFilter(self._prog_watch)

    # حالة فارغة: منطقة إفلات كبيرة
    self.home_stack = QtWidgets.QStackedWidget()
    self.drop = QtWidgets.QFrame()
    self.drop.setObjectName("drop")
    dv = QtWidgets.QVBoxLayout(self.drop)
    dv.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon = label("🎮")
    icon.setStyleSheet("font-size: 60px;")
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
    self.home_stack.addWidget(self.drop)

    class LibScroll(QtWidgets.QScrollArea):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            for g in getattr(main_, "grids", []):
                try:
                    g.relayout()
                except RuntimeError:
                    pass
    scroll = LibScroll()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    self.lib_scroll = scroll
    body = QtWidgets.QWidget()
    body.setObjectName("scrollBody")
    self.sections_box = QtWidgets.QVBoxLayout(body)
    self.sections_box.setContentsMargins(0, 10, 4, 30)
    self.sections_box.setSpacing(34)
    self.sections_box.addStretch(1)
    self.sections = []
    self.grids = []
    self.sections_box.insertWidget(0, self.build_lib_hero())
    scroll.setWidget(body)
    self.home_stack.addWidget(scroll)
    left.addWidget(self.home_stack, 1)
    outer.addLayout(left, 1)

    # ---- اللوحة الجانبية: تابع اللعب + مكتبتك + خدمة الترجمة + الاكتشاف ----
    self.home_side = QtWidgets.QScrollArea()
    self.home_side.setWidgetResizable(True)
    self.home_side.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    self.home_side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    self.home_side.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # يُمرَّر بعجلة الماوس
    self.home_side.setFixedWidth(290)
    side_body = QtWidgets.QWidget()
    side_body.setObjectName("scrollBody")
    sd = QtWidgets.QVBoxLayout(side_body)
    sd.setContentsMargins(0, 118, 6, 20)
    self.side_lay = sd
    sd.setSpacing(16)

    def side_card(title, icon_name):
        f = QtWidgets.QFrame()
        f.setObjectName("sideCard")
        fv = QtWidgets.QVBoxLayout(f)
        fv.setContentsMargins(0, 0, 0, 0)
        fv.setSpacing(0)
        hr = QtWidgets.QHBoxLayout()
        hr.setContentsMargins(18, 12, 14, 12)
        hr.setSpacing(10)
        ic = QtWidgets.QLabel()
        ic.setPixmap((icon_name if isinstance(icon_name, QtGui.QIcon) else
                      make_icon(icon_name, "#C9CDD6", 22)).pixmap(22, 22))
        hr.addWidget(ic)
        hr.addWidget(label(title, "sideTitle"), 1)
        fv.addLayout(hr)
        ln = QtWidgets.QFrame()  # خط تحت العنوان يمتد لعرض البطاقة كاملاً
        ln.setObjectName("sideHdrLine")
        ln.setFixedHeight(1)
        fv.addWidget(ln)
        lv = QtWidgets.QVBoxLayout()
        lv.setContentsMargins(16, 14, 16, 16)
        lv.setSpacing(12)
        fv.addLayout(lv)
        sd.addWidget(f)
        f._hdr = hr
        return f, lv


    def avatar(letter, hue, size=44):
        av = QtWidgets.QLabel(letter)
        av.setFixedSize(size, size)
        av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av.setStyleSheet("background: %s; color: white; border-radius: %dpx; font-size: %dpx; font-weight: 800;"
                         % (QtGui.QColor.fromHsv(hue, 150, 170).name(), size // 2, size // 2 - 4))
        return av

    def stats_box(keys):
        inner = QtWidgets.QFrame()
        inner.setObjectName("innerCard")
        il = QtWidgets.QHBoxLayout(inner)
        il.setContentsMargins(8, 12, 8, 12)
        il.setSpacing(2)
        vals = {}
        for k, cap in keys:
            col = QtWidgets.QVBoxLayout()
            col.setSpacing(5)
            c1 = label(cap, "statCap")
            c1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c2 = label("0", "statBig")
            c2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(c1)
            col.addWidget(c2)
            il.addLayout(col, 1)
            vals[k] = c2
        return inner, vals
    STATS = (("games", "الألعاب"), ("done", "المعرّبة"), ("time", "وقت اللعب"))

    # بطاقة المكتبة (مثل بطاقة الملف الشخصي في GameHub)
    lc, ll = side_card("مكتبتك", "chart")
    who = QtWidgets.QHBoxLayout()
    who.setSpacing(12)
    who.addWidget(avatar("ع", 150))
    wv = QtWidgets.QVBoxLayout()
    wv.setSpacing(2)
    wv.addWidget(label("معرّب الألعاب", "contName"))
    self.lib_count = label("", "muted")
    wv.addWidget(self.lib_count)
    who.addLayout(wv, 1)
    ll.addLayout(who)
    box, self.stat_vals = stats_box(STATS)
    ll.addWidget(box)

    # بطاقات الحسابات: كل منصة مرتبطة لها بطاقة، وغير المرتبطة في بطاقة «اربط منصاتك»
    self.acct_ui = {}
    for kind in ACCT_KINDS:
        f, lv = side_card(STORE_NAMES[kind], brand_icon(kind, "#E8EAF0", 22))  # شعار المنصة الرسمي
        st = pill("", None)
        f._hdr.addWidget(st)
        rb = button("", "pillIcon", lambda: self.accounts_check(force=True), "التحقق من الحساب الآن")
        rb.setIcon(make_icon("refresh", "#C9CDD6", 18))
        f._hdr.addWidget(rb)
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(12)
        av = avatar("?", QtGui.QColor(STORE_COLORS.get(kind, "#555")).hue() % 360 if kind != "f95" else 20)
        row.addWidget(av)
        nv = QtWidgets.QVBoxLayout()
        nv.setSpacing(2)
        nm = label("", "contName")
        sub = label("", "muted")
        for w_ in (nm, sub):
            w_.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        nv.addWidget(nm)
        nv.addWidget(sub)
        row.addLayout(nv, 1)
        lv.addLayout(row)
        sbox, svals = stats_box(STATS)
        lv.addWidget(sbox)
        if kind in STORE_ORDER:
            ab_ = button("كل ألعابي في %s" % STORE_NAMES[kind], "pillBtn", lambda k=kind: self.stores_open(k))
            brand_button(ab_, kind)
            lv.addWidget(ab_)
        elif kind == "f95":  # متجر F95zone أسفل بطاقة الحساب (البطاقة نفسها تظهر بعد تسجيل الدخول فقط)
            ab_ = button("🛒 متجر F95zone", "pillBtn", lambda: self.open_f95_store(),
                         "تصفّح F95zone بكل فلاتره داخل البرنامج؛ ما تنزّله يُثبَّت ويُضاف لمكتبتك تلقائياً")
            ab_.setObjectName("f95StoreBtn")
            lv.addWidget(ab_)
        self.acct_ui[kind] = dict(card=f, state=st, av=av, name=nm, sub=sub, vals=svals)
    f, lv = side_card("اربط منصاتك", "plus")
    lv.addWidget(label("اربط حساباتك لتظهر كل ألعابك هنا وتثبّتها بضغطة، ويجلب البرنامج صورها ومعلوماتها.",
                       "muted", True))
    grid = QtWidgets.QGridLayout()
    grid.setSpacing(8)
    self.acct_link_btns = {}
    for i, kind in enumerate(ACCT_KINDS):
        b_ = button(STORE_NAMES[kind], "pillBtn", lambda k=kind: self.store_link_dialog(k))
        brand_button(b_, kind)
        grid.addWidget(b_, i // 2, i % 2)
        self.acct_link_btns[kind] = b_
    lv.addLayout(grid)
    self.acct_link_card = f
    self.acct_info = {}
    QtCore.QTimer.singleShot(1500, lambda: self.accounts_check())
    sd.addStretch(1)
    self.home_side.setWidget(side_body)
    outer.addWidget(self.home_side)
    return page

def align_side(self):
    try:
        # اللوحة الجانبية تبدأ مع أول محتوى تحت شريط الأدوات: بطاقة التقدم إن ظهرت، وإلا الأقسام
        pc = getattr(self, "prog_card", None)
        ref = pc if (pc is not None and pc.isVisible()) else self.home_stack
        top = ref.geometry().top() - 22 + 10  # نفس الموضع دائماً: تحت شريط الأدوات مباشرة، فلا تتحرك
        m = self.side_lay.contentsMargins()
        if top > 0 and m.top() != top:
            self.side_lay.setContentsMargins(m.left(), top, m.right(), m.bottom())
    except (AttributeError, RuntimeError):
        pass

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
    return None

def accounts_side_update(self, items=None):
    """يحدّث بطاقات الحسابات في اللوحة الجانبية من الحالة المحفوظة (بلا اتصال بالإنترنت)."""
    if not getattr(self, "acct_ui", None):
        return
    if items is None:
        items = lib_load()
    any_off = False
    for kind, ui in self.acct_ui.items():
        acc = store_account(kind)
        info = self.acct_info.get(kind)  # None = لم نتحقق بعد، أو ("ok"|"bad"|"net", الاسم)
        on = bool(acc)
        ui["card"].setVisible(on)
        self.acct_link_btns[kind].setVisible(not on)
        any_off = any_off or not on
        if not on:
            continue
        if info is None:
            tone, txt = None, "جاري التحقق"
        elif info[0] == "ok":
            tone, txt = "ok", "متصل"
        elif info[0] == "net":
            tone, txt = "warn", "لا يمكن الوصول"
        else:
            tone, txt = "bad", "انتهت الجلسة"
        ui["state"].setText(txt)
        ui["state"].setProperty("tone", tone or "")
        repolish(ui["state"])
        nm = (info[1] if info and info[1] else (acc.get("name") or "")) or "حسابك"
        ui["name"].setText(nm)
        ui["av"].setText((nm[:1] or "?").upper())
        mine = [x for x in items if self.game_platform(x) == kind]
        owned = len(store_owned_cached(kind)) if kind in STORE_ORDER else 0
        ui["sub"].setText(("%d لعبة في حسابك، %d في مكتبتك" % (owned, len(mine))) if owned else
                          "%d لعبة من %s في مكتبتك" % (len(mine), STORE_NAMES[kind]))
        secs = sum(x.get("playtime") or 0 for x in mine)
        ui["vals"]["games"].setText(str(owned or len(mine)))
        ui["vals"]["done"].setText(str(sum(1 for x in mine if game_status(x)[1] in ("ok", "info"))))
        ui["vals"]["time"].setText(("%.0f س" % (secs / 3600)) if secs >= 3600 else ("%d د" % (secs // 60)))
    self.acct_link_card.setVisible(any_off)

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
        if c.get("itch_key"):
            try:
                n = itch_whoami()
                res["itch"] = ("ok", n) if n else ("bad", None)
                if n:
                    cc = load_cfg()
                    if cc.get("itch_user") != n:
                        cc["itch_user"] = n
                        save_cfg(cc)
            except Exception as ex:  # noqa
                res["itch"] = ("bad" if re.search(r"401|403|invalid", str(ex), re.I) else "net", None)
        for k in ("steam", "epic", "gog"):  # يتحقق ويجدد قائمة ألعابك (محفوظة 12 ساعة)
            acc = store_account(k)
            if not acc:
                continue
            try:
                store_owned(k, refresh=force)
                res[k] = ("ok", (store_account(k) or acc).get("name"))
            except StoreError as ex:
                res[k] = ("bad" if re.search(r"انتهت|401|403|invalid", str(ex), re.I) else "net", None)
            except Exception:  # noqa
                res[k] = ("net", None)

        def done():
            self._acct_checking = False
            self.acct_info = res
            try:
                self.accounts_side_update()
                if self.pages.currentIndex() == 6:
                    self.stores_populate()
            except (RuntimeError, AttributeError):
                pass
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def build_lib_hero(self):
    """لافتة كبيرة أعلى المكتبة لآخر لعبة لعبتها (مثل الصفحة الرئيسية في GameHub)."""
    main_ = self

    class Hero(WideArt):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            h = max(200, min(330, int(self.width() * 0.3)))
            if self.height() != h:
                self.setFixedHeight(h)

        def mouseReleaseEvent(self, ev):
            if ev.button() == Qt.MouseButton.LeftButton and main_.hero_path:
                main_.open_game(main_.hero_path)

        def enterEvent(self, e):
            self.hover = True
            self.update()

        def leaveEvent(self, e):
            self.hover = False
            self.update()
    hero = Hero(22)
    hero.shade = True
    hero.setFixedHeight(260)
    hero.setCursor(Qt.CursorShape.PointingHandCursor)
    hv = QtWidgets.QVBoxLayout(hero)
    hv.setContentsMargins(34, 26, 34, 28)
    hv.setSpacing(8)
    tag = QtWidgets.QLabel("تابع اللعب")
    tag.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 13px; font-weight: 600;"
                      "background: rgba(255,255,255,0.14); border-radius: 10px; padding: 4px 12px;")
    hv.addWidget(tag, 0, Qt.AlignmentFlag.AlignLeft)
    hv.addStretch(1)
    self.hero_title = QtWidgets.QLabel()
    self.hero_title.setStyleSheet("color: white; font-size: 30px; font-weight: 300; background: transparent;")
    self.hero_title.setMaximumWidth(620)
    hv.addWidget(self.hero_title, 0, Qt.AlignmentFlag.AlignLeft)
    self.hero_meta = QtWidgets.QLabel()
    self.hero_meta.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 14px; background: transparent;")
    hv.addWidget(self.hero_meta, 0, Qt.AlignmentFlag.AlignLeft)
    hv.addSpacing(8)
    br = QtWidgets.QHBoxLayout()
    br.setSpacing(10)
    self.hero_play = button("▶  تشغيل", "playSmall", lambda: self.hero_path and self.play(self.hero_path))
    self.hero_play.setMinimumWidth(150)
    br.addWidget(self.hero_play)
    self.hero_more = button("صفحة اللعبة", "pillBtn", lambda: self.hero_path and self.open_game(self.hero_path))
    br.addWidget(self.hero_more)
    br.addStretch(1)
    hv.addLayout(br)
    self.cont_art = hero
    self.cont_card = hero
    self.hero_path = None
    hero.hide()
    return hero

def update_home_hero(self, items):
    recent = [x for x in items if x.get("last_played") and os.path.exists(x.get("path", ""))]
    # إحصائيات المكتبة
    try:
        done_n = sum(1 for x in items if game_status(x)[1] in ("ok", "info"))
        secs = sum(x.get("playtime") or 0 for x in items)
        self.stat_vals["games"].setText(str(len(items)))
        self.stat_vals["done"].setText(str(done_n))
        self.stat_vals["time"].setText(("%.0f س" % (secs / 3600)) if secs >= 3600 else ("%d د" % (secs // 60)))
        texts = sum(x.get("done") or 0 for x in items)
        self.lib_count.setText(("{:,} نص مترجم في كل ألعابك".format(texts)) if texts else "")
        self.lib_count.setText("%d لعبة%s" % (len(items), (" • " + "{:,} نص مترجم".format(texts)) if texts else ""))
        self.accounts_side_update(items)
    except Exception as ex:  # noqa
        _diag("side panel: %r" % ex)
    if not recent:
        self.cont_card.hide()
        self.hero_path = None
        return
    e = max(recent, key=lambda x: x.get("last_played") or 0)
    self.hero_path = e.get("path")
    self.cont_card.show()
    self.hero_title.ensurePolished()
    fm = QtGui.QFontMetrics(self.hero_title.font())
    self.hero_title.setText(fm.elidedText(e.get("name", ""), Qt.TextElideMode.ElideRight, 600))
    self.hero_title.setToolTip(e.get("name", ""))
    pt = fmt_playtime(e.get("playtime"))
    self.hero_meta.setText(" · ".join(x for x in ("آخر لعب " + fmt_ago(e.get("last_played")), pt) if x))
    running = self.hero_path in self.running
    arab_ = game_status(e)[1] in ("ok", "info") and not e.get("original")
    self.hero_play.setText("●  قيد التشغيل" if running else ("▶  العب معرّبة" if arab_ else "▶  تشغيل"))
    self.hero_play.setEnabled(not running)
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
        items = [x for x in items if q in x.get("name", "").lower()]
    f = getattr(self, "lib_filter", "all")
    if f == "done":
        items = [x for x in items if game_status(x)[1] in ("ok", "info")]
    elif f == "part":
        items = [x for x in items if game_status(x)[1] == "warn"]
    elif f == "none":
        items = [x for x in items if game_status(x)[1] == "plain"]
    elif f == "win":
        items = [x for x in items if os.path.exists(x.get("path", "")) and
                 (find_launch(x) or {}).get("kind") in ("win", "nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love")]
    mode = int(self.lib_sort.currentIndex()) if hasattr(self, "lib_sort") else 0
    if mode == 1:
        items.sort(key=lambda x: x.get("name", "").lower())
    elif mode == 2:
        items.sort(key=lambda x: -(x.get("playtime") or 0))
    else:
        items.sort(key=lambda x: -max(x.get("last_played") or 0, x.get("updated") or 0, x.get("added") or 0))
    self.home_stack.setCurrentIndex(1 if every else 0)
    self.update_home_hero(every)
    if q or f != "all" or not cfg.get("lib_hero", False):
        self.cont_card.hide()
    # أقسام مثل «مثبتة / غير مثبتة»: معرّبة، قيد التعريب، غير معرّبة، غير موجودة
    for w in self.sections:
        self.sections_box.removeWidget(w)
        w.hide()
        w.deleteLater()
    self.sections, self.grids, self.tiles = [], [], {}
    groups = [("معرّبة", ("ok", "info")), ("قيد التعريب", ("warn",)), ("غير معرّبة", ("plain",)),
              ("غير موجودة في مكانها", ("bad",))]
    parts = [(t_, [x for x in items if game_status(x)[1] in tn_]) for t_, tn_ in groups]
    if mode in (3, 4):  # تجميع حسب المحرك أو المصدر (الأكثر ألعاباً أولاً)
        items.sort(key=lambda x: -max(x.get("last_played") or 0, x.get("updated") or 0, x.get("added") or 0))
        bucket = {}
        for x in items:
            if mode == 3:
                k_ = (ENGINE_PRESETS.get(x.get("engine") or "", (None,))[0] or x.get("label") or "أخرى")
                k_ = k_.split(" (")[0]
            else:
                k_ = x.get("source") or ("Steam" if x.get("appid") else "أخرى")
            bucket.setdefault(k_, []).append(x)
        parts = sorted(bucket.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    pos = self.sections_box.indexOf(self.cont_card) + 1
    recent = sorted([x for x in every if x.get("last_played") and os.path.exists(x.get("path", ""))],
                    key=lambda x: -(x.get("last_played") or 0))[:3]
    if not q and f == "all" and recent and len(every) > 3 and cfg.get("lib_recent", True):
        sec = QtWidgets.QWidget()
        sv = QtWidgets.QVBoxLayout(sec)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(22)
        hr = QtWidgets.QHBoxLayout()
        hr.setSpacing(12)
        hr.addWidget(label("كمّل اللعب", "secTitle"))
        ln = QtWidgets.QFrame()
        ln.setObjectName("hline")
        ln.setFixedHeight(1)
        hr.addWidget(ln, 1, Qt.AlignmentFlag.AlignVCenter)
        sv.addLayout(hr)
        rts = []
        for e in recent:
            t = Tile(self, e)
            t.ago_pill = pill("▶  " + (fmt_ago(e.get("last_played")) or ""), None)
            t.ago_pill.setObjectName("agoPill")
            t.ago_pill.setParent(t.art)
            t.ago_pill.adjustSize()
            t.ago_pill.show()
            rts.append(t)
        row = RecentRow(rts, lambda: self.lib_scroll.viewport().width() - 12)
        sv.addWidget(row)
        self.sections_box.insertWidget(pos, sec)
        pos += 1
        self.sections.append(sec)
        self.recent_row = row
    for title, part in parts:
        if not part:
            continue
        sec = QtWidgets.QWidget()
        sv = QtWidgets.QVBoxLayout(sec)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(22)
        hr = QtWidgets.QHBoxLayout()
        hr.setSpacing(12)
        hr.addWidget(label(title, "secTitle"))
        hr.addWidget(label("(%d)" % len(part), "secCount"), 0, Qt.AlignmentFlag.AlignBottom)
        ln = QtWidgets.QFrame()
        ln.setObjectName("hline")
        ln.setFixedHeight(1)
        hr.addWidget(ln, 1, Qt.AlignmentFlag.AlignVCenter)
        sv.addLayout(hr)
        g = TileGrid()
        g.avail = lambda: self.lib_scroll.viewport().width() - 12
        widgets = []
        for e in part:
            t = Tile(self, e)
            widgets.append(t)
            self.tiles[e.get("path")] = t
            fresh = time.time() - (e.get("cover_tried") or 0) > 86400
            want_sgdb = bool(cfg.get("sgdb_key")) and not e.get("cover") and not os.path.exists(auto_cover_path(e["path"]))
            if fresh and (want_sgdb or not find_cover(e, allow_net=False)):
                self.fetch_cover(e)
            if time.time() - (e.get("wide_tried2") or 0) > 86400 and \
                    not os.path.exists(_art_path(e["path"], "_wide.jpg")):
                self.fetch_wide(e)
        g.set_items(widgets)
        sv.addWidget(g)
        self.sections_box.insertWidget(pos, sec)
        pos += 1
        self.sections.append(sec)
        self.grids.append(g)
    if not self.sections and every:
        sec = empty_state("search", "لا توجد ألعاب بهذا البحث أو الفلتر",
                          "جرّب كلمة أخرى، أو اعرض كل الألعاب.", "اعرض كل الألعاب", self.lib_reset_view)
        self.sections_box.insertWidget(pos, sec)
        self.sections.append(sec)
    elif not every:
        sec = empty_state("library", "مكتبتك فارغة",
                          "أضف مجلد لعبة، أو اربط حساباتك في المنصات لتظهر ألعابك هنا وتعرّبها بضغطة.",
                          "اكتشف ألعابي المثبتة", self.discover_ui)
        self.sections_box.insertWidget(pos, sec)
        self.sections.append(sec)
    if self.pages.currentIndex() == 4 and getattr(self, "game_path", None) and lib_get(self.game_path):
        self.open_game(self.game_path)

def fetch_wide(self, e):
    p = e.get("path")
    lib_set(p, wide_tried2=time.time())

    def job():
        c = find_wide(e, allow_net=True)
        if c:
            self.bridge.ui.emit(lambda: self.tiles.get(p) and self.tiles[p].set_cover(c))
    threading.Thread(target=job, daemon=True).start()

