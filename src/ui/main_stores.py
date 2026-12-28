# @arabizer-part indent=8
# ================= ألعابي في المنصات (Steam / Epic / GOG / itch.io) =================
def build_stores_page(self):
    """حساباتك في سطر، ثم ما ينتظر التعريب على جهازك، ثم كل ألعابك بأغلفتها. الصفحة كلها تتحرك معاً."""
    main_ = self

    class StoresPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            w = self.width()
            m = 48 if w >= 900 else 28
            outer.setContentsMargins(m - 14, 32, m, 0)
            wide = w >= 900
            main_.stores_search.setFixedWidth(260 if wide else 180)
            main_.stores_rb.setText(" حدّث القوائم" if wide else "")
            main_.stores_rb.setObjectName("pillBtn" if wide else "pillIcon")
            repolish(main_.stores_rb)
            if main_.stores_ready.todo and len(main_.stores_ready.cards) != min(main_.stores_ready.cols(),
                                                                                len(main_.stores_ready.todo)):
                main_.stores_ready_sync(list(main_.stores_games.values()))
            QtCore.QTimer.singleShot(0, main_.stores_list.viewport().update)

    class Strip(QtWidgets.QWidget):
        """الحسابات المرتبطة جنباً إلى جنب بينها خط، وتنزل لسطر ثانٍ إن ضاق العرض."""
        def fit(self):
            on = [ui["card"] for ui in main_.acct_ui.values() if not ui["card"].isHidden()]
            cols = max(1, min(len(on), self.width() // (230 if BIGMODE["on"] else 185)))
            w = self.width() / cols
            for i, c_ in enumerate(on):
                first = i % cols == 0
                c_.layout().setContentsMargins(22, 0, 0 if first else 22, 0)
                if c_.property("first") != first:
                    c_.setProperty("first", first)
                    repolish(c_)
            h = max([c_.sizeHint().height() for c_ in on] or [0])
            for i, c_ in enumerate(on):  # من اليمين، بأعمدة متساوية
                x = round(self.width() - w * (i % cols + 1))
                c_.setGeometry(x, i // cols * (h + 18), round(self.width() - w * (i % cols)) - x, h)
            self.setFixedHeight(((len(on) + cols - 1) // cols) * (h + 18) - 18 if on else 0)

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.fit()

    class ReadyRow(QtWidgets.QWidget):
        cards, todo = [], []

        def cols(self):
            w = self.width() if self.isVisible() else main_.stores_scroll.viewport().width()
            return 3 if w >= 860 else 2 if w >= 520 else 1

        def place(self):
            n = self.cols()
            w = (self.width() - 18 * (n - 1)) // n
            for i, c_ in enumerate(self.cards):
                c_.setParent(self)
                c_.setGeometry(self.width() - (w + 18) * i - w, 0, w, 116)
                c_.show()

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.place()

    self.stores_games = {}
    self.stores_art_req, self.stores_pending, self.stores_busy = set(), set(), set()
    self.stores_art_pool = None
    self.stores_filter = "all"
    self.stores_chips = {}
    self.acct_ui, self.acct_info = {}, {}
    page = StoresPage()
    outer = QtWidgets.QVBoxLayout(page)
    outer.setSpacing(24)

    # ---- العنوان، والبحث، والتحديث، وربط منصة ----
    head = QtWidgets.QHBoxLayout()
    head.setContentsMargins(14, 0, 0, 0)
    head.setSpacing(12)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(0)
    tv.addWidget(label("المنصات", "pageH1"))
    self.stores_sub = label("", "pageSub")
    tv.addWidget(self.stores_sub)
    head.addLayout(tv, 1)
    self.stores_search = QtWidgets.QLineEdit()
    self.stores_search.setObjectName("searchBox")
    self.stores_search.setPlaceholderText("ابحث في ألعابك")
    self.stores_search.setClearButtonEnabled(True)
    self.stores_search.textChanged.connect(lambda *_: self.stores_populate())
    head.addWidget(self.stores_search, 0, Qt.AlignmentFlag.AlignVCenter)
    self.stores_rb = button("", "pillBtn", lambda: (self.acct_info.clear(), self.stores_refresh(True)),
                            "تحديث قوائم ألعابك من المنصات، والتحقق من الحسابات")
    self.stores_rb.setAccessibleName("حدّث القوائم")
    self.stores_rb.setIcon(make_icon("refresh", colors["text"], 18))
    head.addWidget(self.stores_rb, 0, Qt.AlignmentFlag.AlignVCenter)
    self.stores_link_btn = button(" اربط منصة", "white", self.stores_link_menu, "أضف حساباً لتظهر ألعابه هنا")
    self.stores_link_btn.setIcon(make_icon("plus", colors["on_accent"], 18))
    head.addWidget(self.stores_link_btn, 0, Qt.AlignmentFlag.AlignVCenter)
    outer.addLayout(head)

    scroll = self.stores_scroll = QtWidgets.QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QtWidgets.QWidget()
    body.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(body)
    v.setContentsMargins(14 if sys.platform == "darwin" else 4, 0, 0, 40)
    v.setSpacing(26)
    scroll.setWidget(body)
    outer.addWidget(scroll, 1)

    # ---- الحسابات ----
    self.acct_strip = Strip()
    for kind in ACCT_KINDS:
        f = QtWidgets.QFrame(self.acct_strip)
        f.setObjectName("acctCell")
        fv = QtWidgets.QVBoxLayout(f)
        fv.setContentsMargins(22, 0, 22, 0)
        fv.setSpacing(2)
        r1 = QtWidgets.QHBoxLayout()
        r1.setSpacing(8)
        r1.addWidget(label(STORE_NAMES[kind], "acctName"))
        r1.addStretch(1)
        st = button("", "acctState", lambda k=kind: self.store_link_dialog(k))
        r1.addWidget(st)
        fv.addLayout(r1)
        nm, sub_ = label("", "acctSub"), label("", "acctSub")
        for w_ in (nm, sub_):
            w_.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
            w_.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
        fv.addWidget(nm)
        if kind in SHOP_KINDS:  # متجر الموقع داخل البرنامج
            r2 = QtWidgets.QHBoxLayout()
            r2.addWidget(sub_, 1)
            fb = button("المتجر", "link", lambda k=kind: self.open_shop(k),
                        "تصفّح ألعاب %s داخل البرنامج" % STORE_NAMES[kind])
            fb.setObjectName(kind + "StoreBtn")
            r2.addWidget(fb)
            fv.addLayout(r2)
        else:
            fv.addWidget(sub_)
        fv.addStretch(1)
        f.hide()
        self.acct_ui[kind] = dict(card=f, state=st, name=nm, sub=sub_)
    v.addWidget(self.acct_strip)

    # ---- مثبتة ولم تُعرّب بعد ----
    box = self.stores_ready_box = QtWidgets.QWidget()
    bv = QtWidgets.QVBoxLayout(box)
    bv.setContentsMargins(0, 0, 0, 0)
    bv.setSpacing(12)
    rh = QtWidgets.QHBoxLayout()
    rh.addWidget(label("مثبتة ولم تُعرّب بعد", "setH2"))
    rh.addStretch(1)
    self.stores_ready_all = button("", "link", lambda: self.stores_show.setCurrentIndex(self.stores_show.findData("notar")))
    rh.addWidget(self.stores_ready_all)
    bv.addLayout(rh)
    self.stores_ready = ReadyRow()
    self.stores_ready.setFixedHeight(116)
    bv.addWidget(self.stores_ready)
    box.hide()
    v.addWidget(box)

    # ---- التبويبات والحالة والفلترة ----
    class Bar(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.fit()

        def fit(self):
            need = main_.stores_tabs.sizeHint().width() + tail.sizeHint().width() + 24
            d_ = QtWidgets.QBoxLayout.Direction
            want = d_.TopToBottom if need > self.width() else d_.LeftToRight
            if bl.direction() != want:
                bl.setDirection(want)
    bar = self.stores_bar = Bar()
    bl = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight, bar)
    bl.setContentsMargins(0, 2, 0, 0)
    bl.setSpacing(14)
    self.stores_tabs = QtWidgets.QFrame()
    self.stores_tabs.setObjectName("libTabs")
    tl = QtWidgets.QHBoxLayout(self.stores_tabs)
    tl.setContentsMargins(0, 0, 0, 0)
    tl.setSpacing(22)
    bl.addWidget(self.stores_tabs, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    bl.addStretch(1)
    tail = QtWidgets.QWidget()
    tr = QtWidgets.QHBoxLayout(tail)
    tr.setContentsMargins(0, 0, 0, 0)
    tr.setSpacing(8)
    self.stores_seg = segment([("all", "الكل"), ("inst", "على جهازي"), ("not", "غير مثبتة")],
                              lambda k: self.stores_show.setCurrentIndex(self.stores_show.findData(k)))
    self.stores_seg.btns["all"].group().setExclusive(False)  # حالة أخرى من «فلترة»: لا شيء مختار هنا
    tr.addWidget(self.stores_seg)
    # قوائم الفلترة مخفية: تختار منها لوحة «فلترة وترتيب»
    self.stores_os, self.stores_show, self.stores_sort = (QtWidgets.QComboBox(tail) for _ in range(3))
    for t, k in (("كل الأنظمة", "all"), ("تعمل على جهازي", "here"), ("Windows", "windows"), ("macOS", "mac"),
                 ("Linux", "linux"), ("Steam Deck: موثّقة أو تعمل", "deck")):
        if k in ("all", "here"):
            self.stores_os.addItem(t, k)
        else:
            self.stores_os.addItem(brand_icon(k, colors["text"], 16), t, k)
    for t, k in (("كل الألعاب", "all"), ("المثبتة", "inst"), ("غير المثبتة", "not"), ("في مكتبتي", "lib"),
                 ("المعرّبة", "ar"), ("مثبتة ولم تُعرّب", "notar")):
        self.stores_show.addItem(t, k)
    for t, k in (("المثبتة أولاً", "name"), ("الأكثر لعباً", "time"), ("حسب المنصة", "store")):
        self.stores_sort.addItem(t, k)
    self.stores_filter_btn = button("", "pillBtn", lambda: self.open_glass_filters(
        self.stores_filter_btn, [("النظام", self.stores_os), ("الحالة", self.stores_show), ("الترتيب", self.stores_sort)],
        self.stores_filter_label))
    self.stores_filter_btn.setIcon(make_icon("filter", colors["text"], 16))
    tr.addWidget(self.stores_filter_btn)
    for cb in (self.stores_os, self.stores_show, self.stores_sort):
        cb.hide()
        cb.currentIndexChanged.connect(lambda *_: (self.stores_populate(), self.stores_filter_label(),
                                                   self.fade_in(self.stores_host, 200, slide=False)))
    bl.addWidget(tail, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    v.addWidget(bar)

    self.stores_msg = label("", "muted", True)
    self.stores_msg.hide()
    v.addWidget(self.stores_msg)
    self.stores_empty = empty_state("globe", "اربط حساباتك في المنصات",
                                    "سجّل دخولك في Steam أو Epic Games أو GOG أو itch.io لتظهر كل ألعابك هنا، "
                                    "وثبّت أي لعبة بضغطة ثم عرّبها.", "اربط منصة", self.stores_link_menu)
    self.stores_empty.hide()
    v.addWidget(self.stores_empty, 1)
    lw = self.stores_list = StoreGrid(self)
    lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    lw.customContextMenuRequested.connect(self.stores_menu)
    lw.itemActivated.connect(lambda it: self.store_action(self.stores_game(it)))
    self.stores_host = StoreGridHost(lw)
    v.addWidget(self.stores_host)
    v.addStretch(1)
    self.stores_art_t = QtCore.QTimer(page)  # عدة أغلفة تصل معاً: رسمة واحدة
    self.stores_art_t.setSingleShot(True)
    self.stores_art_t.setInterval(120)
    self.stores_art_t.timeout.connect(lambda: self.stores_art_arrived())
    t = QtCore.QTimer(page)  # ألعاب طلبنا تثبيتها من Steam/Epic: نضيفها للمكتبة حين يكتمل التثبيت
    t.timeout.connect(lambda: self.stores_watch())
    t.start(45000)
    t2 = QtCore.QTimer(page)  # نسبة التحميل تتقدم وأنت تنظر
    t2.timeout.connect(lambda: self.stores_busy and page.isVisible() and lw.viewport().update())
    t2.start(1000)
    QtCore.QTimer.singleShot(0, self.stores_filter_label)
    QtCore.QTimer.singleShot(1500, lambda: self.accounts_check())
    self.stores_build_chips()
    return page

def stores_link_menu(self):
    """المنصات غير المرتبطة: ضغطة تفتح صفحة الدخول الرسمية."""
    m = QtWidgets.QMenu(self)
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    for k in ACCT_KINDS:
        if not store_account(k):
            m.addAction(brand_icon(k, colors["text"], 18), STORE_NAMES[k], lambda k=k: self.store_link_dialog(k))
    m.addSeparator()  # متاجر تُتصفح بلا حساب، وبطاقة الحساب (وفيها زر المتجر) لا تظهر قبل الربط
    for k in SHOP_KINDS:
        if k != "f95" and not store_account(k):
            m.addAction(brand_icon(k, colors["text"], 18), "تصفّح متجر %s بلا حساب" % STORE_NAMES[k], lambda k=k: self.open_shop(k))
    b = self.stores_link_btn
    m.popup(b.mapToGlobal(QtCore.QPoint(0, b.height() + 6)))

def stores_build_chips(self):
    """تبويبات المنصات المرتبطة بأعداد ألعابها."""
    n = {}
    for g in self.stores_games.values():
        n[g["store"]] = n.get(g["store"], 0) + 1
    want = [("all", "الكل", len(self.stores_games))] + [(k, STORE_NAMES[k], n.get(k, 0)) for k in STORE_ORDER
                                                       if store_account(k)] + [BIGMODE["on"]]
    if want != getattr(self, "_stores_tabs_now", None):
        self._stores_tabs_now = want
        lay = self.stores_tabs.layout()
        while lay.count():
            w = lay.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.stores_chips = {}
        for k, t, c in want[:-1]:
            b = SourceTab(t, c)
            b.clicked.connect(lambda *_, k=k: (setattr(self, "stores_filter", k), self.stores_populate(),
                                               self.fade_in(self.stores_host, 200, slide=False)))
            lay.addWidget(b)
            self.stores_chips[k] = b
        QtCore.QTimer.singleShot(0, self.stores_bar.fit)
    for k, b in self.stores_chips.items():
        b.setChecked(k == self.stores_filter)

def stores_open(self, kind="all"):
    self.stores_filter = kind if store_account(kind) or kind == "all" else "all"
    self.stores_build_chips()
    self.go(6)

def stores_shown(self):
    """عند فتح الصفحة: نعرض المحفوظ فوراً ونحدّث من الإنترنت إن كانت القوائم قديمة."""
    self.stores_build_chips()
    self.stores_populate()
    stale = [k for k in STORE_ORDER if store_account(k) and not os.path.exists(_owned_cache(k))]
    if stale:
        self.stores_refresh(False)

def stores_refresh(self, force=False):
    if getattr(self, "_stores_loading", False):
        return
    kinds = [k for k in STORE_ORDER if store_account(k)]
    if not kinds:
        self.stores_populate()
        return
    self._stores_loading = True
    self.stores_populate()

    def job():
        errs = []
        for k in kinds:
            try:
                store_owned(k, refresh=force)
            except Exception as ex:  # noqa
                errs.append("%s: %s" % (STORE_NAMES[k], ex if isinstance(ex, StoreError) else friendly_error(ex)))
        all_ = store_all()

        def done():
            self._stores_loading = False
            self.stores_errs = errs
            self.stores_populate(all_)
            self.accounts_check()  # حالة الحسابات (القوائم وصلت للتو فلا تُطلب ثانية)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def stores_status(self, g):
    """(النص، لونه): حالة اللعبة تحت غلافها."""
    if g["key"] in self.stores_busy:
        pr = (getattr(self, "dl_prog", None) or {}).get(g["key"]) or (0, 0, 0)
        return "تُحمّل الآن" + (" %d٪" % (pr[0] * 100 // pr[1]) if pr[1] else ""), "accent"
    if g.get("entry"):
        return tile_state(self, g["entry"])[:2]
    if g.get("path"):
        return "على جهازك", "text"
    if g["key"] in self.stores_pending:
        return "بانتظار اكتمال التثبيت", "accent"
    return "غير مثبتة", "faint"

def stores_populate(self, games=None):
    lw = getattr(self, "stores_list", None)
    if lw is None:
        return
    if games is None:
        games = store_all()
    self.stores_games = {g["key"]: g for g in games}
    flt = self.stores_filter
    if flt != "all" and not store_account(flt):
        flt = self.stores_filter = "all"
    state = self.stores_show.currentData()
    for k, b in self.stores_seg.btns.items():
        b.setChecked(k == state)
    shown = store_filter(games, flt, self.stores_os.currentData(), state,
                         self.stores_search.text(), self.stores_sort.currentData())
    lw.fill(shown)
    linked = [k for k in STORE_ORDER if store_account(k)]
    errs = getattr(self, "stores_errs", None) or []
    loading = getattr(self, "_stores_loading", False)
    here = sum(1 for g in games if g.get("path"))
    n1 = ("لعبة واحدة", "لعبتان", "ألعاب", "لعبة")
    self.stores_sub.setText("%s في حساباتك، %d منها على جهازك" % (ar_n(len(games), *n1), here) if games else
                            "ألعابك في Steam وEpic وGOG وitch.io في مكان واحد")
    any_acc = any(store_account(k) for k in ACCT_KINDS)
    self.stores_empty.setVisible(not linked)
    self.acct_strip.setVisible(any_acc)
    for w in (self.stores_bar, self.stores_host, self.stores_search, self.stores_rb):
        w.setVisible(bool(linked))
    msg = ""
    if loading:
        msg = "جارٍ جلب ألعابك…"
    elif linked and errs:
        msg = "\n".join(errs)
    elif linked and not games:
        msg = "لا توجد ألعاب بعد. اضغط «حدّث القوائم»."
    elif linked and not shown:
        msg = "لا ألعاب بهذا الاختيار."
    self.stores_msg.setText(msg)
    self.stores_msg.setVisible(bool(msg))
    self.stores_build_chips()
    self.stores_ready_sync(games)
    self.stores_host.fit()
    self.lib_seg.btns["not"].setVisible(bool(linked))
    if self.lib_filter == "not":  # المكتبة تعرض القائمة نفسها
        self.refresh_library()
    self.accounts_side_update()


def stores_ready_sync(self, games):
    """«مثبتة ولم تُعرّب بعد»: أول الألعاب التي على الجهاز وتنتظر التعريب، بزر «عرّب» لكل منها."""
    def waits(g):
        if not g.get("path") or g.get("arabized"):
            return False
        return not g.get("entry") or tile_state(self, g["entry"])[1] == "faint" and g["entry"]["path"] not in self.jq
    todo = [g for g in games if waits(g)]
    todo.sort(key=lambda g: -(g.get("playtime") or 0))
    n = self.stores_ready.cols()
    for c in self.stores_ready.cards:
        c.hide()
        c.deleteLater()
    self.stores_ready.cards = [ReadyCard(self, g) for g in todo[:n]]
    self.stores_ready.todo = todo
    self.stores_ready.place()
    self.stores_ready_box.setVisible(bool(todo))
    self.stores_ready_all.setVisible(len(todo) > n)
    self.stores_ready_all.setText("عرضها كلها (%d)" % len(todo))


def stores_arabize(self, g):
    """زر «عرّب»: تُضاف للمكتبة إن لم تكن فيها، ثم يبدأ التعريب (أو تدخل قائمة الانتظار)."""
    p = store_lib_path(g) if g.get("in_lib") else store_add_to_library(g)
    if not p:
        QtWidgets.QMessageBox.information(self, g["title"], "لم أجد ملفات اللعبة في مجلدها:\n%s" % g["path"])
        return
    self.refresh_library()
    self.start_job(p)
    self.stores_populate()


def stores_item_tip(self, g):
    ic = " / ".join(STORE_OS[w] for w in g.get("works") or [] if w in STORE_OS)
    if (g.get("deck") or 0) == 3:
        ic += (" · " if ic else "") + "Steam Deck ✓"
    return "%s\n%s%s" % (g["title"], STORE_NAMES[g["store"]], ("\nتعمل على: " + ic) if ic else "")


def stores_want_art(self, g):
    """غلاف لعبة ظاهرة الآن وليس على الجهاز: يُطلب مرة واحدة، والشبكة تُرسم من جديد حين يصل."""
    if g["key"] in self.stores_art_req:
        return
    self.stores_art_req.add(g["key"])
    if self.stores_art_pool is None:
        from concurrent.futures import ThreadPoolExecutor
        self.stores_art_pool = ThreadPoolExecutor(6, thread_name_prefix="store-art")

    def one():
        if store_cover_fetch(g):
            self.bridge.ui.emit(lambda: self.stores_art_t.start())
    self.stores_art_pool.submit(one)


def stores_art_arrived(self):
    try:
        self.stores_list.viewport().update()
        self.owned_list.viewport().update()
        for c in self.stores_ready.cards:
            c.sync_art()
    except RuntimeError:
        pass


def stores_game(self, it=None):
    it = it or (self.stores_list.currentItem() if getattr(self, "stores_list", None) is not None else None)
    if it is None:
        return None
    return self.stores_games.get(it.data(Qt.ItemDataRole.UserRole))

def stores_action_text(self, g):
    if not g:
        return ""
    if g["key"] in self.stores_busy:
        return "جارٍ التحميل"
    if g.get("in_lib"):
        return "افتحها"
    if g.get("path"):
        return "أضفها إلى مكتبتك"
    if g["store"] in ("gog", "itch"):
        return "حمّل وثبّت"
    if steam_needs_windows_copy(g):
        return "حمّل نسخة ويندوز"
    return "ثبّت من %s" % STORE_NAMES[g["store"]]

def stores_menu(self, pos, lw=None):
    lw = lw or self.stores_list
    g = self.stores_games.get(lw.itemAt(pos).data(Qt.ItemDataRole.UserRole)) if lw.itemAt(pos) is not None else None
    if not g:
        return
    m = QtWidgets.QMenu(self)
    m.addAction(self.stores_action_text(g), lambda: self.store_action(g))
    if g.get("url"):
        m.addAction("🔗 صفحة المتجر", lambda: self.open_url(g["url"]))
    if g.get("path"):
        m.addAction("📂 افتح مجلد اللعبة", lambda: self.open_url(QtCore.QUrl.fromLocalFile(g["path"]).toString()))
    m.addSeparator()
    m.addAction("🔄 تحديث القائمة", lambda: self.stores_refresh(True))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(lw.viewport().mapToGlobal(pos))

def stores_update_item(self, key):
    """تغيّرت حالة لعبة (تحميل أو تثبيت): يُعاد رسم الشبكة فقط."""
    try:
        self.stores_list.viewport().update()
        self.owned_list.viewport().update()
    except (RuntimeError, AttributeError):
        pass

def store_action(self, g):
    """الضغطة الواحدة: مثبتة ← افتحها في المكتبة (أو أضفها)، غير مثبتة ← ثبّتها."""
    if not g or g["key"] in self.stores_busy:
        return
    if g.get("path"):
        p = store_add_to_library(g) if not g.get("in_lib") else store_lib_path(g)
        if not p:
            QtWidgets.QMessageBox.information(self, g["title"], "لم أجد ملفات اللعبة في مجلدها:\n%s" % g["path"])
            return
        self.refresh_library()
        self.open_game(p)
        return
    if steam_needs_windows_copy(g):  # ستيم على الماك يرفض لعبة بلا نسخة ماك: SteamCMD يحمّل نسخة ويندوز
        self.steam_windows_download(g)
        return
    if g["store"] == "steam" and sys.platform == "darwin" and "windows" in (g.get("works") or []) \
            and steamwin_installed() and steamwin_logged_in():  # لها نسختان: لا نفتح تطبيق ستيم بلا سؤال
        pick = self.steam_copy_ask(g)
        if pick == "win":
            self.steam_windows_download(g)
        if pick != "mac":
            return
    if g["store"] in ("steam", "epic"):
        uri = store_install_uri(g)
        if g["store"] == "epic" and (IS_LINUX or not store_launcher_present("epic")):
            QtWidgets.QMessageBox.information(
                self, g["title"], "تثبيت ألعاب Epic يحتاج برنامج Epic Games Launcher" +
                (" — وعلى لينكس / Steam Deck استخدم برنامج Heroic (ادخل فيه بحساب Epic نفسه)." if IS_LINUX else
                 ".\nثبّته من epicgames.com ثم أعد المحاولة."))
            if IS_LINUX:
                return
        if not uri:
            self.open_url(g.get("url"))
            return
        self.open_url(uri)
        self.stores_pending.add(g["key"])
        self.stores_update_item(g["key"])
        self.toast("فُتح التثبيت في %s" % STORE_NAMES[g["store"]],
                   "أكمل التثبيت هناك؛ ستظهر «%s» في مكتبتك تلقائياً عند اكتماله." % g["title"])
        return
    dest = store_games_dir(g["store"])
    if QtWidgets.QMessageBox.question(
            self, g["title"], "تحميل «%s» من %s وتثبيتها في:\n%s" % (g["title"], STORE_NAMES[g["store"]], dest)) != \
            QtWidgets.QMessageBox.StandardButton.Yes:
        return
    self.store_dl_start(g)

def stores_watch(self):
    """يتحقق من الألعاب التي فُتح تثبيتها في Steam/Epic: عند اكتماله تُضاف للمكتبة ويظهر إشعار."""
    if not self.stores_pending or getattr(self, "_stores_watching", False):
        return
    self._stores_watching = True
    keys = set(self.stores_pending)

    def job():
        found = []
        try:
            inst = store_installed_map()
            for k in keys:
                if inst.get(k):
                    g = dict(self.stores_games.get(k) or {"key": k, "store": k.split(":")[0], "id": k.split(":", 1)[1],
                                                         "title": ""}, path=inst[k])
                    root = store_add_to_library(g)
                    if root:
                        found.append((k, g.get("title") or game_name(root), root))
        except Exception:  # noqa
            pass

        def done():
            self._stores_watching = False
            for k, t, root in found:
                self.stores_pending.discard(k)
                self.toast("✔ ثُبّتت «%s»" % t, "أضيفت إلى مكتبتك وجاهزة للتعريب.",
                           actions=(("افتحها", lambda r=root: self.open_game(r)),))
            if found:
                self.refresh_library()
                if self.pages.currentIndex() == 6:
                    self.stores_populate()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

# ---------- نافذة ربط حساب ----------
def store_link_dialog(self, kind, manual=False):
    """ربط حساب منصة: صفحة الدخول الرسمية داخل البرنامج (بالتحقق بخطوتين وباركود Steam)، يُربط الحساب وحده بعدها.
    manual: الطريقة القديمة (مفتاح API / لصق الرمز من متصفحك)."""
    if not manual and kind == "f95" and web_engine() is not None:
        return self.f95_login_dialog()
    if not manual and kind == "steam" and sys.platform == "darwin":  # دخول واحد لقائمة الألعاب وSteamCMD
        return self.steam_unified_login()
    if not manual and kind in WEB_LOGIN:
        r = self.web_login(kind)
        if r is not None:
            return r
        if web_engine() is None:
            return False
    if kind == "f95":
        if self.f95_login_dialog():
            self.accounts_after_link()
        return
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("ربط حساب %s" % STORE_NAMES[kind])
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setMinimumWidth(520)
    lay = QtWidgets.QVBoxLayout(d)
    lay.setSpacing(10)
    ltr = Qt.LayoutDirection.LeftToRight
    fields = {}
    if kind == "steam":
        lay.addWidget(label("اختر حسابك في Steam، أو الصق رابط ملفك الشخصي. يقرأ البرنامج قائمة ألعابك فقط.", None, True))
        users = steam_local_users()
        combo = QtWidgets.QComboBox()
        combo.setEditable(True)
        combo.lineEdit().setLayoutDirection(ltr)
        combo.lineEdit().setPlaceholderText("https://steamcommunity.com/id/اسمك")
        for sid, nm in users:
            combo.addItem("%s  (%s)" % (nm, sid), sid)
        fields["id"] = combo
        lay.addWidget(combo)
        lay.addWidget(label("إن كانت قائمة ألعابك خاصة: أضف مفتاح Steam Web API المجاني (اختياري):", "muted", True))
        kr = QtWidgets.QHBoxLayout()
        ke = QtWidgets.QLineEdit((store_account("steam") or {}).get("key", ""))
        ke.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        ke.setLayoutDirection(ltr)
        ke.setPlaceholderText("مفتاح Web API")
        kr.addWidget(ke, 1)
        kr.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(STEAM_KEY_URL)))
        lay.addLayout(kr)
        fields["key"] = ke
    elif kind == "itch":
        lay.addWidget(label("الصق مفتاح API من صفحة إعدادات حسابك في itch.io. يقرأ البرنامج ألعابك المشتراة "
                            "ويحمّلها مباشرة.", None, True))
        kr = QtWidgets.QHBoxLayout()
        ke = QtWidgets.QLineEdit()
        ke.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        ke.setLayoutDirection(ltr)
        ke.setPlaceholderText("مفتاح API")
        kr.addWidget(ke, 1)
        kr.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(ITCH_KEYS_URL)))
        lay.addLayout(kr)
        fields["key"] = ke
    else:
        url = EPIC_LOGIN_URL if kind == "epic" else GOG_LOGIN_URL
        what = ("ستظهر صفحة فيها نص يبدأ بـ { ويحتوي authorizationCode — انسخه كله والصقه هنا."
                if kind == "epic" else
                "بعد الدخول تصل لصفحة فارغة: انسخ رابطها من شريط العنوان (فيه code=) والصقه هنا.")
        lay.addWidget(label("1) افتح صفحة الدخول الرسمية وسجّل دخولك هناك (البرنامج لا يرى كلمة المرور):", None, True))
        lay.addWidget(button("🌐 افتح صفحة دخول %s" % STORE_NAMES[kind], "accent", lambda: self.open_url(url)))
        lay.addWidget(label("2) " + what, None, True))
        pe = QtWidgets.QPlainTextEdit()
        pe.setLayoutDirection(ltr)
        pe.setFixedHeight(80)
        lay.addWidget(pe)
        fields["paste"] = pe
    msg = label("", None, True)
    set_tone(msg, "bad")
    lay.addWidget(msg)
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                    QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    ok = bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
    ok.setText("ربط")
    bb.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
    lay.addWidget(bb)
    bb.rejected.connect(d.reject)
    result = {}

    def work():
        if kind == "steam":
            c = fields["id"]
            sid = c.currentData() if c.currentIndex() >= 0 and c.currentText() == c.itemText(c.currentIndex()) else c.currentText()
            acc, n = steam_link(sid or "", fields["key"].text())
            return "✔ رُبط حساب Steam%s — %d لعبة" % ((" «%s»" % acc["name"]) if acc.get("name") else "", n)
        if kind == "itch":
            k = fields["key"].text().strip()
            if not k:
                raise StoreError("الصق المفتاح أولاً.")
            n = itch_whoami(k)
            if not n:
                raise StoreError("المفتاح غير صالح.")
            c = load_cfg()
            c["itch_key"] = k
            c["itch_user"] = n
            save_cfg(c)
            games = store_owned("itch", refresh=True)
            return "✔ رُبط itch.io باسم «%s» — %d لعبة" % (n, len(games))
        txt = fields["paste"].toPlainText()
        acc = epic_login(txt) if kind == "epic" else gog_login(txt)
        games = store_owned(kind, refresh=True)
        return "✔ رُبط %s%s — %d لعبة" % (STORE_NAMES[kind], (" باسم «%s»" % acc["name"]) if acc.get("name") else "",
                                           len(games))

    def go():
        ok.setEnabled(False)
        set_tone(msg)
        msg.setText("⏳ جاري الربط وجلب قائمة ألعابك...")

        def job():
            try:
                result["ok"] = work()
            except Exception as ex:  # noqa
                result["err"] = str(ex) if isinstance(ex, StoreError) or re.search(r"[؀-ۿ]", str(ex)) \
                    else friendly_error(ex)

            def done():
                try:
                    if "err" in result:
                        ok.setEnabled(True)
                        set_tone(msg, "bad")
                        msg.setText(result.pop("err"))
                    else:
                        d.accept()
                except RuntimeError:
                    pass
            self.bridge.ui.emit(done)
        threading.Thread(target=job, daemon=True).start()
    bb.accepted.connect(go)
    if d.exec() == QtWidgets.QDialog.DialogCode.Accepted:
        self.toast(result.get("ok", "✔ تم الربط"), "ألعابك الآن في «ألعابي في المنصات».",
                   actions=(("اعرضها", lambda: self.stores_open(kind)),))
        self.accounts_after_link()
        return True
    return False


def steam_copy_ask(self, g):
    """لعبة ستيم لها نسخة ماك ونسخة ويندوز: "win" أو "mac" أو None (إلغاء)."""
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle(g["title"])
    box.setText("للعبة نسختان. أيهما تنزّل؟\n\n"
                "• نسخة ويندوز: تنزل وتعمل من داخل البرنامج.\n"
                "• نسخة الماك: ينزّلها تطبيق ستيم في نافذته، وقد تكون أسرع في اللعب.")
    win = box.addButton("نسخة ويندوز", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    mac = box.addButton("نسخة الماك", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(win)
    box.exec()
    return {win: "win", mac: "mac"}.get(box.clickedButton())


def steam_windows_download(self, g):
    """«حمّل نسخة ويندوز»: عبر ستيم لويندوز المخفي إن كان داخلاً (دخول QR)، وإلا SteamCMD بكلمة المرور."""
    if steamwin_installed() and steamwin_logged_in():
        self.dl_boot()
        dl_enqueue(g)
        self._dl_after_enqueue(g)
        return
    if sys.platform == "darwin" and steam_agent_sid():  # دخلت برمز QR: يبقى تجهيز ستيم لويندوز (صفحة 3)
        self.steam_unified_login(lambda: self.steam_windows_download(g), page=2)
        return
    if not steamcmd_path():
        self.install_runtime_ui(install_steamcmd, "SteamCMD", "⏳ تجهيز SteamCMD (أداة Valve لتحميل ألعاب ستيم)...",
                                then=lambda: self.steam_windows_download(g), title="ألعاب ستيم لويندوز")
        return
    if not steamcmd_user():
        self.steam_unified_login(lambda: self.steam_windows_download(g), pw_first=True)
        return
    self.dl_boot()
    dl_enqueue(g)
    self._dl_after_enqueue(g)


def qr_pixmap(self, text, size):
    """رمز QR بحجم size نقطة (بدقة الشاشة)، أو None إن لم تتوفر مكتبة segno."""
    segno = _ensure_module("segno", "segno", lambda *_: None)
    if segno is None:
        return None
    m = [list(r) for r in segno.make(text, error="m", boost_error=False).matrix_iter(border=2)]
    n = len(m)
    scr = QtWidgets.QApplication.primaryScreen()
    dpr = scr.devicePixelRatio() if scr else 1.0
    px = int(size * dpr)
    img = QtGui.QImage(px, px, QtGui.QImage.Format.Format_RGB32)
    img.fill(QtGui.QColor("#ffffff"))
    p = QtGui.QPainter(img)
    cell = px / n
    for y, row in enumerate(m):
        for x, on in enumerate(row):
            if on:
                p.fillRect(QtCore.QRectF(x * cell, y * cell, cell + 0.5, cell + 0.5), QtGui.QColor("#171a21"))
    p.end()
    pm = QtGui.QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm


def steam_logo_badge(self, badge, height=22):
    """يضع شعار ستيم الرسمي في الشارة بدقة الشاشة (Retina)، ويبقي الكلمة إن لم يتوفر الشعار."""
    def show(path):
        rd = QtGui.QImageReader(path)
        sz = rd.size()
        if not sz.isValid() or sz.height() <= 0:
            return False
        dpr = max(1.0, badge.devicePixelRatioF())
        w = round(sz.width() * height / sz.height())
        rd.setScaledSize(QtCore.QSize(round(w * dpr), round(height * dpr)))
        img = rd.read()
        if img.isNull():
            return False
        pm = QtGui.QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        badge.setPixmap(pm)
        badge.setToolTip("Steam")
        badge.setAccessibleName("Steam")
        return True
    p = steam_logo_file()
    if p and show(p):
        return
    got = {}
    threading.Thread(target=lambda: got.setdefault("p", fetch_steam_logo()), daemon=True).start()
    tries = [0]

    def poll():
        tries[0] += 1
        if "p" in got:
            if got["p"]:
                try:
                    show(got["p"])
                except RuntimeError:  # أُغلقت النافذة
                    pass
            return
        if tries[0] < 40:
            QtCore.QTimer.singleShot(250, poll)
    QtCore.QTimer.singleShot(250, poll)


def steam_unified_login(self, then=None, page=0, pw_first=False):
    """معالج دخول ستيم على الماك، ثلاث صفحات: (1) حسابك: الاسم وكلمة المرور (تذهب إلى SteamCMD ولا تُحفظ)،
    (2) تأكيد الدخول: موافقة الجوال أو رمز Steam Guard، ثم قائمة الألعاب من الدخول نفسه، (3) الألعاب المحمية: تجهيز ستيم
    لويندوز والدخول فيه برمز QR. page=2: من أول لعبة محمية. يعيد True إن اكتمل."""
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("الدخول إلى ستيم")
    d.setFixedWidth(620)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(32, 28, 32, 24)
    v.setSpacing(14)
    hdr = QtWidgets.QHBoxLayout()
    dots = []
    for _i in range(3):
        dl = QtWidgets.QLabel()
        dl.setObjectName("wizDot")
        dots.append(dl)
        hdr.addWidget(dl)
    hdr.addStretch(1)
    stepl = label("", "muted")
    hdr.addWidget(stepl)
    v.addLayout(hdr)
    top = QtWidgets.QHBoxLayout()
    badge = QtWidgets.QLabel("Steam")
    badge.setObjectName("steamLogo")
    top.addWidget(badge)
    self.steam_logo_badge(badge)
    title = label("", "h1")
    top.addWidget(title)
    top.addStretch(1)
    v.addLayout(top)
    body = label("", "muted", True)
    v.addWidget(body)
    stack = QtWidgets.QStackedWidget()
    v.addWidget(stack)
    v.addStretch(1)
    foot = QtWidgets.QHBoxLayout()
    foot.addStretch(1)
    back = button("→  رجوع")
    nxt = button("التالي  ←", "accent")
    nxt.setObjectName("wizNext")
    for b_ in (back, nxt):
        b_.setMinimumHeight(40)
        foot.addWidget(b_)
    v.addLayout(foot)

    def card():
        f = QtWidgets.QFrame()
        f.setObjectName("card")
        lay = QtWidgets.QVBoxLayout(f)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        return f, lay

    def line(name, pw=False, ph=""):
        e = QtWidgets.QLineEdit()
        e.setObjectName(name)
        e.setMinimumHeight(42)
        e.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
        if pw:
            e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        if ph:
            e.setPlaceholderText(ph)
        return e
    # الصفحة 1: حسابك — برمز QR من جوالك (وكيلنا، بلا كلمة مرور)، أو باسم الحساب وكلمة المرور (SteamCMD)
    f1, l1 = card()
    qbox = QtWidgets.QWidget()
    qbox.setMinimumHeight(200)
    ql = QtWidgets.QHBoxLayout(qbox)
    ql.setContentsMargins(0, 0, 0, 0)
    ql.setSpacing(18)
    qr = QtWidgets.QLabel()
    qr.setObjectName("wizQr")
    qr.setFixedSize(196, 196)
    qr.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
    ql.addWidget(qr)
    qtx = QtWidgets.QVBoxLayout()
    qtx.addWidget(label("ادخل بجوالك", "cardTitle"))
    qtx.addWidget(label("1.  افتح تطبيق ستيم في جوالك\n2.  اضغط أيقونة الدرع أسفل التطبيق\n3.  امسح هذا الرمز ووافق",
                        None, True))
    qst = label("⏳  تجهيز الرمز...", "muted", True)
    qst.setObjectName("wizQrState")
    qtx.addWidget(qst)
    qtx.addStretch(1)
    ql.addLayout(qtx, 1)
    l1.addWidget(qbox)
    pwmode = QtWidgets.QPushButton("أو ادخل باسم الحساب وكلمة المرور")
    pwmode.setObjectName("wizPwMode")
    pwmode.setFlat(True)
    pwmode.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
    l1.addWidget(pwmode)
    pwbox = QtWidgets.QWidget()
    pl_ = QtWidgets.QVBoxLayout(pwbox)
    pl_.setContentsMargins(0, 0, 0, 0)
    pl_.setSpacing(DS_SPACE[3])
    user = line("wizUser", ph="اسم الحساب (لا البريد)")
    user.setText(steamcmd_user())
    pw = line("wizPass", True)
    pl_.addWidget(self.ds_field("اسم الحساب", user))
    pl_.addWidget(self.ds_field("كلمة المرور", pw))
    pl_.addWidget(label("🔒  كلمة المرور تذهب مباشرة إلى SteamCMD (أداة Valve الرسمية)، والبرنامج لا يحفظها ولا يسجّلها.",
                        "muted", True))
    pwbox.setVisible(False)
    l1.addWidget(pwbox)
    err1 = label("", "dlgError", True)
    l1.addWidget(err1)
    stack.addWidget(f1)
    # الصفحة 2: تأكيد الدخول
    f2, l2 = card()
    wait = label("⏳  الاتصال بستيم...", "setH2", True)
    l2.addWidget(wait)
    hint = label("", "muted", True)
    l2.addWidget(hint)
    crow = QtWidgets.QHBoxLayout()
    code = line("wizCode", ph="الرمز")
    code.setMaximumWidth(160)
    cgo = button("تأكيد", "accent")
    cgo.setObjectName("wizCodeGo")
    crow.addWidget(code)
    crow.addWidget(cgo)
    crow.addStretch(1)
    l2.addLayout(crow)
    okl = label("", None, True)
    okl.setObjectName("wizOk")
    l2.addWidget(okl)
    stack.addWidget(f2)
    # الصفحة 3: الألعاب المحمية
    f3, l3 = card()
    now = QtWidgets.QRadioButton("جهّزه الآن  (مستحسن)")
    later = QtWidgets.QRadioButton("لاحقاً، عند أول لعبة محمية")
    now.setChecked(True)
    rr = QtWidgets.QHBoxLayout()
    rr.addWidget(now)
    rr.addWidget(later)
    rr.addStretch(1)
    l3.addLayout(rr)
    pb = QtWidgets.QProgressBar()
    pb.setTextVisible(False)
    pb.setFixedHeight(10)
    pb.setVisible(False)
    l3.addWidget(pb)
    STEP3_QR = "امسح رمز QR في نافذة ستيم التي ستُفتح، أو وافق من جوالك"
    steps3 = [label(t, None, True) for t in ("تحميل ستيم لويندوز وتثبيته", STEP3_QR,
                                             "ستيم لويندوز جاهز للألعاب المحمية")]
    for x in steps3:
        l3.addWidget(x)
    stack.addWidget(f3)
    TITLES = (("حسابك في ستيم", "دخول واحد يُظهر كل ألعابك في «المنصات» مع وقت لعبك، ويسمح بتحميل ألعاب ويندوز "
                                "على الماك. بلا كلمة مرور: وافق من تطبيق ستيم في جوالك."),
              ("تأكيد الدخول", "ستيم يطلب التأكد أنك صاحب الحساب (Steam Guard)."),
              ("تشغيل الألعاب المحمية", "بعض ألعاب ستيم لا تعمل إلا وبرنامج ستيم يعمل معها. يجهّز البرنامج ستيم لويندوز داخله "
                                        "مرة واحدة (حوالي 850 ميغابايت)، ثم تدخل فيه برمز QR من جوالك، فتعمل كل الألعاب "
                                        "بعدها بلا أي دخول."))
    st = {"lg": None, "sid": None, "phase": "", "s3": "", "user": "", "qr": None, "via": ""}

    def qr_show(url):
        pm = self.qr_pixmap(url, 180)
        if pm is None:  # بلا مكتبة الرمز: الرابط نفسه يُفتح من الجوال
            qr.setText(url)
            qr.setWordWrap(True)
        else:
            qr.setPixmap(pm)

    def qr_start():
        st["qr"] = None
        qst.setText("⏳  تجهيز الرمز...")

        def job():
            try:
                s_ = steam_qr_begin()
                err = None
            except Exception as ex:  # noqa
                s_, err = None, ex

            def ui():
                if err is not None:
                    qst.setText("✘ تعذّر تجهيز الرمز: %s" % friendly_error(err))
                    return
                st["qr"] = s_
                qr_show(s_["url"])
                qst.setText("📱  بانتظار المسح والموافقة من جوالك...")
                QtCore.QTimer.singleShot(int(s_["interval"] * 1000), qr_poll)
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def qr_poll():
        s_ = st["qr"]
        if s_ is None or not d.isVisible() or pwbox.isVisible() or st["sid"]:
            return
        old = s_["url"]

        def job():
            try:
                acc, err = steam_qr_poll(s_), None
            except Exception as ex:  # noqa
                acc, err = None, ex

            def ui():
                if st["qr"] is not s_:
                    return
                if err is not None:  # انتهت الجلسة (مثلاً تُرك الرمز طويلاً): رمز جديد
                    qr_start()
                    return
                if acc is None:
                    if s_["url"] != old:
                        qr_show(s_["url"])
                    QtCore.QTimer.singleShot(int(s_["interval"] * 1000), qr_poll)
                    return
                st.update(sid=acc["sid"], user=acc["name"], via="agent")
                qst.setText("✔  دخلت باسم %s — أجلب قائمة ألعابك..." % (acc["name"] or acc["sid"]))
                agent_list(acc)
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def agent_list(acc):
        def job():
            try:
                store_logout_list_only("steam")
                _acc, n = steam_link(acc["sid"], "", via="agent")
                msg = "✔  دخلت باسم %s — %s لعبة في قائمتك" % (acc["name"] or acc["sid"], "{:,}".format(n))
            except Exception as ex:  # noqa
                msg = "✔  دخلت إلى ستيم، لكن تعذّر جلب قائمة ألعابك الآن: %s" % friendly_error(ex)

            def ui():
                qst.setText(msg)
                set_tone(qst, "ok")
                nxt.setEnabled(True)
                self.accounts_after_link()
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def pw_mode():
        qbox.setVisible(False)
        pwmode.setVisible(False)
        pwbox.setVisible(True)
        st["qr"] = None
        nxt.setEnabled(True)
        user.setFocus()
    pwmode.clicked.connect(pw_mode)
    if pw_first:  # تحميل ألعاب ويندوز ما زال عبر SteamCMD: يحتاج دخوله (مرة واحدة)
        pw_mode()

    def mark(i, state):  # حالة سطر في الصفحة 3: wait / now / done
        t = steps3[i].text().split("  ", 1)[-1]
        ic, tone = {"wait": ("○", "muted"), "now": ("⏳", "accent"), "done": ("✔", "ok")}[state]
        steps3[i].setText("%s  %s" % (ic, t))
        set_tone(steps3[i], tone)

    def go(i):
        d.setProperty("page", i)
        stack.setCurrentIndex(i)
        title.setText(TITLES[i][0])
        body.setText(TITLES[i][1])
        stepl.setText("الخطوة %d من 3" % (i + 1))
        for k_, dl in enumerate(dots):
            dl.setFixedSize(32 if k_ == i else 8, 8)
            if dl.property("on") != ("true" if k_ <= i else "false"):
                dl.setProperty("on", "true" if k_ <= i else "false")
                repolish(dl)
        back.setText("إلغاء" if i == page else "→  رجوع")  # أول صفحة: إلغاء؛ بعدها: رجوع
        nxt.setText("إنهاء  ✔" if i == 2 else "التالي  ←")
        nxt.setEnabled((i == 0 and (pwbox.isVisible() or bool(st["sid"]))) or (i == 1 and bool(st["sid"]))
                       or (i == 2 and st["s3"] in ("", "done")))
        if i == 0 and not pwbox.isVisible() and not st["sid"] and st["qr"] is None:
            qr_start()
        if i == 1 and not st["sid"]:
            for w_ in (code, cgo):
                w_.setVisible(False)
        if i == 2 and not st["s3"]:
            for k_ in range(3):
                mark(k_, "done" if (k_ == 0 and steamwin_installed()) else "wait")
            if steamwin_installed() and steamwin_logged_in():
                for k_ in range(3):
                    mark(k_, "done")
                st["s3"] = "done"
                nxt.setEnabled(True)

    def on_event(kind, val):
        def ui():
            lg = st["lg"]
            if kind == "password":
                lg.send(pw.text())
                pw.clear()  # لا تبقى كلمة المرور في النافذة
                wait.setText("⏳  الدخول إلى ستيم...")
            elif kind in ("guard", "email"):
                wait.setText("اكتب رمز Steam Guard " + ("من تطبيق ستيم في جوالك" if kind == "guard" else "الذي وصلك في البريد"))
                hint.setText("")
                for w_ in (code, cgo):
                    w_.setVisible(True)
                code.clear()
                code.setFocus()
            elif kind == "mobile":
                wait.setText("📱  وافق على الدخول من تطبيق ستيم في جوالك")
                hint.setText("⏳ بانتظار موافقتك... (تنتقل الصفحة وحدها بعدها)")
            elif kind == "ok":
                st["sid"] = val
                steamcmd_save_account(st["user"], val)
                for w_ in (code, cgo):
                    w_.setVisible(False)
                wait.setText("✔  دخلت إلى ستيم")
                hint.setText("⏳ جلب قائمة ألعابك...")
                link_list(val)
            elif kind == "fail":
                st["lg"] = None
                err1.setText("✘ " + (val or "تعذّر الدخول"))
                go(0)
            elif kind == "exit" and not st["sid"] and d.property("page") == 1 and st["lg"] is not None:
                st["lg"] = None
                err1.setText("✘ توقف SteamCMD قبل اكتمال الدخول. حاول مرة أخرى.")
                go(0)
        self.bridge.ui.emit(ui)

    def link_list(sid):
        def job():
            try:
                store_logout_list_only("steam")
                _acc, n = steam_link(sid, "", via="steamcmd")
                msg = "✔  دخلت باسم %s — %s لعبة في قائمتك" % (st["user"], "{:,}".format(n))
            except Exception as ex:  # noqa
                msg = "✔  دخلت إلى ستيم، لكن تعذّر جلب قائمة ألعابك الآن: %s" % friendly_error(ex)

            def ui():
                hint.setText("")
                okl.setText(msg)
                nxt.setEnabled(True)
                self.accounts_after_link()
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def send_code():
        if code.text().strip() and st["lg"]:
            st["lg"].send(code.text().strip())
            code.clear()
            for w_ in (code, cgo):
                w_.setVisible(False)
            wait.setText("⏳  التحقق من الرمز...")
    cgo.clicked.connect(send_code)
    code.returnPressed.connect(send_code)

    def steam3():
        """الصفحة 3 «جهّزه الآن»: تثبيت ستيم لويندوز (إن لزم) ← نافذته باسمك ← انتظار الدخول فيه."""
        st["s3"] = "busy"
        nxt.setEnabled(False)
        now.setEnabled(False)
        later.setEnabled(False)
        name = st["user"] or steamcmd_user()

        def prog(a, b):
            self.bridge.ui.emit(lambda: (pb.setRange(0, 100), pb.setValue(int(a * 100 / max(b, 1)))))

        def job():
            err = None
            try:
                if not steamwin_installed():
                    self.bridge.ui.emit(lambda: (pb.setVisible(True), pb.setRange(0, 0), mark(0, "now")))
                    install_steamwin(prog, lambda t: None)
                self.bridge.ui.emit(lambda: (pb.setVisible(False), mark(0, "done"), mark(1, "now")))
                if not steamwin_logged_in():
                    steamwin_set_user(name)
                    steamwin_start([], os.path.join(CACHE_DIR, "logs", "steamwin.log"))
            except Exception as ex:  # noqa
                err = friendly_error(ex)

            def ui():
                if err:
                    st["s3"] = ""
                    pb.setVisible(False)
                    steps3[0].setText("✘  تعذّر تجهيز ستيم لويندوز: %s" % err)
                    set_tone(steps3[0], "bad")
                    nxt.setText("حاول مرة أخرى")
                    nxt.setEnabled(True)
                    for r_ in (now, later):
                        r_.setEnabled(True)
                    return
                poll()
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def poll():
        if not d.isVisible():
            return
        upd = steamwin_update_progress()
        if upd:  # ستيم يحدّث نفسه أول مرة (حوالي 600 ميغابايت على جهاز المستخدم) قبل نافذة الدخول
            steps3[1].setText("⏳  ستيم يحدّث نفسه قبل فتح نافذة الدخول: %d من %d ميغابايت" % (upd[0] // 1024,
                                                                                         upd[1] // 1024))
            pb.setVisible(True)
            pb.setRange(0, 100)
            pb.setValue(int(upd[0] * 100 / max(upd[1], 1)))
        elif st.get("upd"):
            pb.setVisible(False)
            steps3[1].setText("⏳  " + STEP3_QR)
        st["upd"] = bool(upd)
        if steamwin_logged_in():
            pb.setVisible(False)
            for k_ in range(3):
                mark(k_, "done")
            st["s3"] = "done"
            nxt.setText("إنهاء  ✔")
            nxt.setEnabled(True)
            return
        QtCore.QTimer.singleShot(2000, poll)

    def on_next():
        i = d.property("page")
        if i == 0:
            if st["via"] == "agent" and st["sid"]:  # دخلت برمز QR: لا صفحة تأكيد
                go(2)
                return
            if not steamcmd_path():  # الدخول بكلمة المرور يحتاج أداة Valve الرسمية (مرة واحدة)
                d.reject()
                self.install_runtime_ui(install_steamcmd, "SteamCMD",
                                        "⏳ تجهيز أداة الدخول إلى ستيم (من Valve، مرة واحدة)...",
                                        then=lambda: self.steam_unified_login(then), title="الدخول إلى ستيم")
                return
            if not user.text().strip() or not pw.text():
                err1.setText("اكتب اسم الحساب وكلمة المرور.")
                return
            err1.setText("")
            st.update(user=user.text().strip(), sid=None)
            okl.setText("")
            hint.setText("")
            wait.setText("⏳  الاتصال بستيم...")
            st["lg"] = SteamCmdLogin(st["user"], on_event)
            go(1)
            try:
                st["lg"].start()
            except Exception as ex:  # noqa
                st["lg"] = None
                err1.setText("✘ %s" % ex)
                go(0)
        elif i == 1:
            go(2)
        elif later.isChecked() or st["s3"] == "done":
            d.accept()
        elif st["s3"] in ("", "fail"):
            steam3()
    nxt.clicked.connect(on_next)
    back.clicked.connect(lambda: d.reject() if d.property("page") == page else
                         go(0 if st["via"] == "agent" else max(page, d.property("page") - 1)))
    pw.returnPressed.connect(on_next)
    if page == 2:
        st["user"] = steamcmd_user()
        st["sid"] = steamcmd_sid() or "-"
    go(page)
    self._steam_login_dlg = d
    ok = d.exec() == QtWidgets.QDialog.DialogCode.Accepted
    if st["lg"] is not None and not st["sid"]:
        st["lg"].stop()
    pw.clear()
    if ok and then:
        then()
    return ok and (page == 2 or bool(st["sid"]))
