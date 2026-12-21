# @arabizer-part indent=8
# ================= متجرا F95zone وitch.io داخل البرنامج: القائمة وصفحة اللعبة =================
def build_shop_page(self):
    """قائمة المتجر: تحديثات ألعابك، ثم الألعاب بصورها، وتُجلب صفحات أخرى كلما نزلت."""
    main_ = self

    class ShopPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            wide = self.width() >= 900
            m = 48 if wide else 28
            outer.setContentsMargins(m - 14, 32, m, 0)
            main_.shop_search.setFixedWidth(280 if wide else 200)

    class UpdRow(QtWidgets.QWidget):
        cards, H = [], 92

        def place(self):
            n = 3 if self.width() >= 900 else 2 if self.width() >= 560 else 1
            w = (self.width() - 18 * (n - 1)) // n
            for i, c_ in enumerate(self.cards):
                c_.setVisible(i < n)
                c_.setGeometry(self.width() - (w + 18) * i - w, 0, w, self.H)

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            self.place()

    self.shop, self.shop_items, self.shop_lib = "f95", {}, {}
    self.shop_sort = {"f95": "date", "itch": ""}
    self.shop_token, self.shop_page_n, self.shop_more, self.shop_loading = 0, 0, False, False
    self.shop_art_req, self.shop_art_pool = set(), None
    self.shop_go = None
    page = ShopPage()
    outer = QtWidgets.QVBoxLayout(page)
    outer.setSpacing(24)
    top = QtWidgets.QVBoxLayout()
    top.setContentsMargins(14, 0, 0, 0)
    top.setSpacing(8)
    self.shop_back = self.shop_back_link("المنصات", self.go_back)
    top.addWidget(self.shop_back, 0, Qt.AlignmentFlag.AlignLeft)
    head = QtWidgets.QHBoxLayout()
    head.setSpacing(12)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(0)
    self.shop_title = label("", "pageH1")
    self.shop_title.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    self.shop_sub = ar_label("", "pageSub")
    tv.addWidget(self.shop_title)
    tv.addWidget(self.shop_sub)
    head.addLayout(tv, 1)
    self.shop_search = QtWidgets.QLineEdit()
    self.shop_search.setObjectName("searchBox")
    self.shop_search.setClearButtonEnabled(True)
    self.shop_search_t = QtCore.QTimer(page)  # نبحث حين تتوقف عن الكتابة، لا مع كل حرف
    self.shop_search_t.setSingleShot(True)
    self.shop_search_t.setInterval(600)
    self.shop_search_t.timeout.connect(lambda: self.shop_load())
    self.shop_search.textChanged.connect(lambda *_: self.shop_search_t.start())
    head.addWidget(self.shop_search, 0, Qt.AlignmentFlag.AlignVCenter)
    site = button(" افتح في الموقع", "pillBtn", lambda: self.shop_open_site())
    site.setIcon(make_icon("globe", "#EEEDEA", 17))
    head.addWidget(site, 0, Qt.AlignmentFlag.AlignVCenter)
    top.addLayout(head)
    outer.addLayout(top)

    scroll = self.shop_scroll = QtWidgets.QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QtWidgets.QWidget()
    body.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(body)
    v.setContentsMargins(14 if sys.platform == "darwin" else 4, 0, 0, 40)
    v.setSpacing(24)
    scroll.setWidget(body)
    outer.addWidget(scroll, 1)

    self.shop_upd_box = QtWidgets.QWidget()
    uv = QtWidgets.QVBoxLayout(self.shop_upd_box)
    uv.setContentsMargins(0, 0, 0, 0)
    uv.setSpacing(12)
    uv.addWidget(ar_label("نزلت نسخة أحدث من ألعابك", "setH2"))
    self.shop_upd = UpdRow()
    self.shop_upd.setFixedHeight(UpdRow.H)
    uv.addWidget(self.shop_upd)
    self.shop_upd_box.hide()
    v.addWidget(self.shop_upd_box)

    self.shop_bar = QtWidgets.QWidget()
    bl = QtWidgets.QHBoxLayout(self.shop_bar)
    bl.setContentsMargins(0, 2, 0, 0)
    tabs = QtWidgets.QFrame()
    tabs.setObjectName("libTabs")
    self.shop_tabs_l = QtWidgets.QHBoxLayout(tabs)
    self.shop_tabs_l.setContentsMargins(0, 0, 0, 0)
    self.shop_tabs_l.setSpacing(22)
    self.shop_tabs = {}
    bl.addWidget(tabs)
    bl.addStretch(1)
    self.shop_filters = [QtWidgets.QComboBox(self.shop_bar) for _ in range(3)]  # مخفية: تختار منها لوحة الفلترة
    self.shop_filter_names = ("", "", "")
    for cb in self.shop_filters:
        cb.hide()
        cb.currentIndexChanged.connect(lambda *_: (self.shop_filter_label(), self.shop_load()))
    self.shop_filter_btn = button("", "pillBtn", lambda: self.open_glass_filters(
        self.shop_filter_btn, [(n, cb) for n, cb in zip(self.shop_filter_names, self.shop_filters) if cb.count() > 1],
        self.shop_filter_label))
    self.shop_filter_btn.setIcon(make_icon("filter", "#E8EAF0", 16))
    bl.addWidget(self.shop_filter_btn)
    v.addWidget(self.shop_bar)

    lw = self.shop_list = ShopGrid(self)
    lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    lw.customContextMenuRequested.connect(lambda pos: self.shop_menu(pos))
    lw.itemActivated.connect(lambda it: self.shop_open_game(self.shop_items.get(it.data(Qt.ItemDataRole.UserRole))))
    self.shop_host = StoreGridHost(lw)
    v.addWidget(self.shop_host)
    self.shop_msg = ar_label("", "muted", True)
    self.shop_msg.hide()
    v.addWidget(self.shop_msg)
    self.shop_retry = button("", "accentPill", lambda: self.shop_retry_click())
    self.shop_retry.hide()
    v.addWidget(self.shop_retry, 0, Qt.AlignmentFlag.AlignLeft)
    v.addStretch(1)
    self.shop_art_t = QtCore.QTimer(page)
    self.shop_art_t.setSingleShot(True)
    self.shop_art_t.setInterval(120)
    self.shop_art_t.timeout.connect(lambda: lw.viewport().update())
    sb = scroll.verticalScrollBar()
    sb.valueChanged.connect(lambda val: val > sb.maximum() - 700 and self.shop_load(more=True))
    return page


def shop_back_link(self, text, cb):
    b = button(text, "quiet", cb)
    b.setAccessibleName("رجوع")
    b.setIcon(make_icon("back", "#9197A3", 16))
    b.setIconSize(QtCore.QSize(16, 16))
    return b


def open_shop(self, kind):
    """زر «المتجر» في صفحة المنصات."""
    if self.shop != kind or not self.shop_items:
        self.shop = kind
        self.shop_search_t.stop()
        self.shop_search.blockSignals(True)
        self.shop_search.clear()
        self.shop_search.blockSignals(False)
        self.shop_search.setPlaceholderText("ابحث باسم اللعبة أو المطوّر" if kind == "f95" else "ابحث في itch.io")
        self.shop_title.setText(STORE_NAMES[kind])
        self.shop_filters_fill()
        self.shop_load()
    self.shop_who()
    self.go(7)


def shop_shown(self):
    """عند فتح الصفحة: التبويبات بحجم الوضع الحالي (عادي أو شاشة كبيرة)، وما تغيّر في مكتبتك."""
    now = (self.shop, BIGMODE["on"])
    if now != getattr(self, "_shop_tabs_now", None):
        self._shop_tabs_now = now
        while self.shop_tabs_l.count():
            w = self.shop_tabs_l.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.shop_tabs = {}
        for k, t in SHOP_SORTS[self.shop]:
            b = SourceTab(t, "")
            b.clicked.connect(lambda *_, k=k: (self.shop_sort.__setitem__(self.shop, k), self.shop_load()))
            self.shop_tabs_l.addWidget(b)
            self.shop_tabs[k] = b
            b.setChecked(k == self.shop_sort[self.shop])
    self.shop_back.setVisible(not BIGMODE["on"])  # فيها «رجوع» في الشريط العلوي
    self.shop_lib_sync()


def shop_who(self):
    acc = store_account(self.shop)
    info = self.acct_info.get(self.shop) or ("", "")
    name = info[1] if info[0] == "ok" else ""
    self.shop_sub.setText("\u200f" + (("حسابك متصل باسم \u2068%s\u2069" % name if name else "حسابك متصل") if acc else
                                      "تصفّح بلا حساب، واربط حسابك لتنزل الألعاب هنا مباشرة" if self.shop == "itch" else
                                      "تحتاج القائمة إلى تسجيل الدخول بحسابك"))


def shop_filters_fill(self, meta=None):
    """خيارات الفلترة. لـF95zone تأتي أرقامها من الموقع نفسه، فلا يظهر خيار لا نعرف رقمه."""
    if self.shop == "f95":
        meta = meta or {"prefixes": F95_PREFIX0, "tags": {}}
        ids = {n: i for i, n in meta["prefixes"].items()}
        tags = {n.lower(): i for i, n in meta["tags"].items()}
        want = (("romance", "رومانسية"), ("adventure", "مغامرات"), ("rpg", "تقمص أدوار"), ("sandbox", "عالم مفتوح"),
                ("fantasy", "خيال"), ("sci-fi", "خيال علمي"), ("horror", "رعب"), ("humor", "فكاهة"),
                ("superpowers", "قوى خارقة"), ("management", "إدارة"), ("mystery", "غموض"), ("combat", "قتال"),
                ("turn based combat", "قتال بالأدوار"), ("puzzle", "ألغاز"), ("2dcg", "رسوم 2D"), ("3dcg", "رسوم 3D"),
                ("animated", "مشاهد متحركة"), ("voiced", "أصوات"))
        self.shop_filter_names = ("المحرك", "الحالة", "الوسم")
        groups = ([("كل المحركات", "")] + [(n, ids[n]) for n in F95_ENGINES if n in ids],
                  [("كل الحالات", "")] + [(t, ids[n]) for n, t in F95_STATUS.items() if n in ids],
                  [("كل الوسوم", "")] + [(t, tags[n]) for n, t in want if n in tags])
    else:
        self.shop_filter_names = ("النظام", "السعر", "النوع")
        groups = ([("كل الأنظمة", ""), ("Windows", "platform-windows"), ("macOS", "platform-osx"), ("Linux", "platform-linux")],
                  [("كل الأسعار", ""), ("المجانية", "free")], [("كل الأنواع", "")] + [(t, k) for k, t in ITCH_GENRES])
    for cb, items in zip(self.shop_filters, groups):
        now = cb.currentData()
        cb.blockSignals(True)
        cb.clear()
        for t, k in items:
            cb.addItem(t, k)
        cb.setCurrentIndex(max(0, cb.findData(now)))
        cb.blockSignals(False)
    self.shop_filter_label()


def shop_filter_label(self):
    self.filter_btn_text(self.shop_filter_btn, list(zip(self.shop_filter_names, self.shop_filters)),
                         "فلترة" if any(cb.currentIndex() > 0 for cb in self.shop_filters) else
                         "فلترة: " + ("المحرك والوسوم والحالة" if self.shop == "f95" else "النظام والسعر والنوع"))


def shop_load(self, more=False):
    """يجلب القائمة في الخلفية. more: الصفحة التالية. نتيجة طلب قديم (غيّرت التبويب قبل وصولها) تُهمل."""
    if more and (self.shop_loading or not self.shop_more):
        return
    kind, q, sort = self.shop, self.shop_search.text().strip(), self.shop_sort[self.shop]
    f = [cb.currentData() or "" for cb in self.shop_filters]
    n = self.shop_page_n + 1 if more else 1
    self.shop_token += 1
    tok = self.shop_token
    self.shop_loading = True
    for k, b in self.shop_tabs.items():
        b.setChecked(k == sort)
    self.shop_bar.setVisible(not (kind == "itch" and q))  # بحث itch.io بلا ترتيب ولا فلاتر
    if not more:
        self.shop_items, self.shop_more = {}, False
        self.shop_list.clear()
        self.shop_host.fit()
        self.shop_scroll.verticalScrollBar().setValue(0)
    self.shop_say("جارٍ جلب الألعاب…")

    def job():
        items, nxt, err, meta = [], False, None, None
        try:
            if kind == "f95":
                if not _f95_cookie():
                    raise F95LoginNeeded("سجّل الدخول بحسابك في F95zone لتظهر القائمة هنا.")
                meta = f95_meta()
                rows, pages = f95_query(n, q, sort, f[:2], f[2:])
                items, nxt = [f95_item(r, meta) for r in rows], n < pages
            else:
                items, nxt = itch_list(n, q, sort, f[0], bool(f[1]), f[2])
        except Exception as ex:  # noqa
            err = ex

        def done():
            if tok != self.shop_token:
                return
            self.shop_loading = False
            if meta:
                self.shop_filters_fill(meta)
            if err is not None:
                login = isinstance(err, F95LoginNeeded)
                self.shop_say(str(err) if login else "تعذر جلب القائمة: " + friendly_error(err),
                              "سجّل الدخول" if login else "أعد المحاولة")
                return
            self.shop_page_n, self.shop_more = n, nxt and bool(items)
            for g in items:
                if g["key"] in self.shop_items:
                    continue
                self.shop_items[g["key"]] = g
                it = QtWidgets.QListWidgetItem(g["title"])
                it.setData(Qt.ItemDataRole.UserRole, g["key"])
                it.setToolTip(g["title"] + ("\n" + g["dev"] if g["dev"] else ""))
                self.shop_list.addItem(it)
            self.shop_host.fit()
            self.shop_say("" if self.shop_items else "لا ألعاب بهذا الاختيار.")
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def shop_say(self, msg, act=""):
    self.shop_msg.setText("\u200f" + msg)
    self.shop_msg.setVisible(bool(msg))
    self.shop_retry.setText(act)
    self.shop_retry.setVisible(bool(act))


def shop_retry_click(self):
    if self.shop == "f95" and not _f95_cookie():
        self.store_link_dialog("f95")
    else:
        self.shop_load(more=bool(self.shop_items))


def shop_after_link(self):
    """رُبط حساب والمتجر ينتظره: تُجلب القائمة من جديد."""
    self.shop_who()
    if self.shop_title.text() and not self.shop_items and not self.shop_loading:
        self.shop_load()


def shop_lib_sync(self):
    """شارة «في مكتبتك»، وبطاقات النسخ الأحدث من ألعابك في هذا المتجر."""
    lib = lib_load()
    self.shop_lib = shop_lib_index(lib)
    new = [e for k, e in self.shop_lib.items() if k.startswith(self.shop + ":") and e.get("new_ver")
           and os.path.isdir(e.get("path") or "")]
    for c in self.shop_upd.cards:
        c.hide()
        c.deleteLater()
    self.shop_upd.cards = [self.shop_upd_card(e) for e in new[:3]]
    for c in self.shop_upd.cards:
        c.setParent(self.shop_upd)
    self.shop_upd_box.setVisible(bool(new))
    self.shop_upd.place()


def shop_upd_card(self, e):
    import html
    f = QtWidgets.QFrame()
    f.setObjectName("readyCard")
    h = QtWidgets.QHBoxLayout(f)
    h.setContentsMargins(14, 14, 14, 14)
    h.setSpacing(16)
    art = QtWidgets.QLabel()
    art.setFixedSize(112, 64)
    d = self.devicePixelRatioF()
    pm = wide_cover(find_wide(e, allow_net=False) or find_cover(e, allow_net=False), round(112 * d), round(64 * d),
                    e.get("name") or "", round(10 * d))
    pm.setDevicePixelRatio(d)
    art.setPixmap(pm)
    h.addWidget(art)
    cv = QtWidgets.QVBoxLayout()
    cv.setSpacing(2)
    cv.addStretch(1)
    nm = ElideLabel(e.get("name") or "")
    nm.setObjectName("readyName")
    nm.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
    cv.addWidget(nm)
    have = installed_version(e)
    vl = ar_label("<span style='color:%s'>\u2068v%s\u2069</span>%s" % (
        colors["accent"], html.escape(e["new_ver"]), "، عندك \u2068v%s\u2069" % html.escape(have) if have else ""), "acctSub")
    vl.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
    cv.addWidget(vl)
    cv.addStretch(1)
    h.addLayout(cv, 1)
    b = button("حدّث", "accentPill", lambda: self.game_update_start(e["path"]))
    b.setAccessibleName("حدّث %s" % (e.get("name") or ""))
    h.addWidget(b)
    return f


def shop_art(self, url):
    """صورة من المتجر إن كانت على الجهاز، وإلا تُطلب مرة واحدة وتُرسم حين تصل."""
    if not url:
        return None
    p = media_file(url)
    if os.path.isfile(p) and os.path.getsize(p) > 500:
        return p
    if url not in self.shop_art_req:
        self.shop_art_req.add(url)
        if self.shop_art_pool is None:
            from concurrent.futures import ThreadPoolExecutor
            self.shop_art_pool = ThreadPoolExecutor(6, thread_name_prefix="shop-art")
        self.shop_art_pool.submit(lambda: fetch_media_file(url) and self.bridge.ui.emit(lambda: self.shop_art_t.start()))
    return None


def shop_open_site(self, g=None):
    url = g["url"] if g else ("https://itch.io/games" if self.shop == "itch" else None)
    if (g["shop"] if g else self.shop) == "f95":
        self.open_f95_store(url)
    else:
        self.open_url(url)


def shop_menu(self, pos):
    it = self.shop_list.itemAt(pos)
    g = self.shop_items.get(it.data(Qt.ItemDataRole.UserRole)) if it is not None else None
    if not g:
        return
    m = QtWidgets.QMenu(self)
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.addAction("افتح صفحتها", lambda: self.shop_open_game(g))
    m.addAction(self.shop_action_text(g), lambda: self.shop_download(g))
    m.addAction("افتح في الموقع", lambda: self.shop_open_site(g))
    m.popup(self.shop_list.viewport().mapToGlobal(pos))


def shop_action_text(self, g):
    e = shop_lib_entry(g, self.shop_lib)
    if e:
        return "حدّثها" if e.get("new_ver") else "افتحها"
    return "اشترها من الموقع" if g.get("price") and not g.get("files") else "نزّل وثبّت"


def shop_download(self, g):
    """«نزّل وثبّت»: itch.io ينزل هنا مباشرة بحسابك. وF95zone يفتح نافذته الصغيرة على روابط التنزيل: تختار الرابط
    وتجتاز تحقق الموقع بنفسك، ثم يكمل البرنامج التنزيل والتثبيت."""
    e = shop_lib_entry(g, self.shop_lib)
    if e and os.path.isdir(e.get("path") or ""):
        if e.get("new_ver"):
            self.game_update_start(e["path"])
        else:
            self.open_game(e["path"])
        return
    if g["shop"] == "f95":
        self.open_f95_store(g["url"], pick=True)
        return
    if g.get("price") and not g.get("files"):
        self.open_url(g["url"])
        self.toast("الشراء من موقع itch.io", "بعد الشراء تظهر «%s» في صفحة المنصات وتنزل من هناك." % g["title"])
        return
    job = {"key": g["key"], "store": "itch", "id": g["id"], "title": g["title"], "url": g["url"], "image": g["image"]}
    if store_account("itch"):
        self.store_dl_start(job)
        return
    self.dl_boot()
    dl_enqueue(job)
    dl_update(g["key"], status="browser", ext_url=g["url"], ext_host="itch.io", browser_t=time.time())
    self.open_url(g["url"])
    self.ops_refresh()
    self.toast("نزّلها من صفحتها في المتصفح", "يلتقط البرنامج الملف من مجلد التنزيلات ويثبّته. "
               "اربط حسابك في itch.io لتنزل الألعاب هنا مباشرة.",
               actions=(("اربط الحساب", lambda: self.store_link_dialog("itch")),))


# ---------- صفحة اللعبة في المتجر ----------
def build_shop_game(self):
    self.shop_game_scroll = QtWidgets.QScrollArea()
    self.shop_game_scroll.setWidgetResizable(True)
    self.shop_game_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    self.shop_game_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    self.shop_game_scroll.setWidget(QtWidgets.QWidget())
    self.shop_game = None
    return self.shop_game_scroll


def shop_open_game(self, g):
    """يعرض ما في القائمة فوراً، ثم يكمل الوصف والصور والروابط من صفحة اللعبة."""
    if not g:
        return
    self.shop_game = g["key"]
    self.shop_game_render(g, "جارٍ جلب صفحة اللعبة…")
    self.go(8)

    def job():
        d, err = g, ""
        try:
            d = shop_detail(g)
        except Exception as ex:  # noqa
            err = str(ex) if isinstance(ex, F95LoginNeeded) else "تعذر جلب صفحة اللعبة: " + friendly_error(ex)
        self.bridge.ui.emit(lambda: self.shop_game == g["key"] and self.shop_game_render(d, err))
    threading.Thread(target=job, daemon=True).start()


def shop_game_render(self, g, msg=""):
    right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter

    class Body(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            wide = self.width() >= 860
            m = 48 if self.width() >= 900 else 28
            v.setContentsMargins(m, 32, m, 40)
            cols.setDirection(QtWidgets.QBoxLayout.Direction.LeftToRight if wide else
                              QtWidgets.QBoxLayout.Direction.TopToBottom)
            cols.setStretch(0, 135 if wide else 0)
            cols.setStretch(1, 100 if wide else 0)
    body = Body()
    body.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(body)
    v.setSpacing(24)
    if not BIGMODE["on"]:
        v.addWidget(self.shop_back_link(STORE_NAMES[g["shop"]], self.go_back), 0, Qt.AlignmentFlag.AlignLeft)
    cols = QtWidgets.QBoxLayout(QtWidgets.QBoxLayout.Direction.LeftToRight)
    cols.setSpacing(40)
    lw, rw = QtWidgets.QWidget(), QtWidgets.QWidget()
    lc, rc = QtWidgets.QVBoxLayout(lw), QtWidgets.QVBoxLayout(rw)
    for c in (lc, rc):
        c.setContentsMargins(0, 0, 0, 0)
    lc.setSpacing(16)
    rc.setSpacing(20)
    cols.addWidget(lw)
    cols.addWidget(rw)
    v.addLayout(cols)
    v.addStretch(1)

    # ---- الصور والوصف والوسوم ----
    urls = [u for u in g.get("shots") or [g.get("image")] if u][:12]

    def have(u):
        p = media_file(u)
        return p if os.path.isfile(p) and os.path.getsize(p) > 500 else None
    stage = MediaStage(self, [{"kind": "image", "thumb": u, "full": u, "key": u, "thumb_local": have(u),
                               "full_local": have(u)} for u in urls], g["title"])
    lc.addWidget(stage)

    def art():
        for i, u in enumerate(urls):
            if self.shop_game != g["key"]:
                return
            p = have(u) or fetch_media_file(u)
            if p:
                self.bridge.ui.emit(lambda i=i, p=p: stage.set_thumb(i, p))
    threading.Thread(target=art, daemon=True).start()
    if g.get("desc"):
        dd, sw = self.desc_translated(g["desc"])
        dd.setStyleSheet("font-size: %dpx;" % (17 if BIGMODE["on"] else 15))
        lc.addWidget(dd)
        lc.addWidget(sw, 0, Qt.AlignmentFlag.AlignLeft)
    if g.get("tags"):
        tw = QtWidgets.QWidget()
        fl = FlowLayout(tw, 8)
        for t in g["tags"][:16]:
            w = label(t, "pill")
            w.setTextFormat(Qt.TextFormat.PlainText)
            fl.addWidget(w)
        lc.addWidget(tw)
    lc.addStretch(1)

    # ---- الاسم والحقائق والأزرار ----
    hv = QtWidgets.QVBoxLayout()
    hv.setSpacing(4)
    for t, n in ((g["title"], "gameName"), (g.get("dev") or "", "pageSub")):
        if t:
            w = label(t, n, True)
            w.setTextFormat(Qt.TextFormat.PlainText)
            w.setAlignment(right)
            hv.addWidget(w)
    rc.addLayout(hv)
    ok_ = shop_engine_ok(g)
    facts = [("النسخة", g.get("ver"), ""), ("التقييم", "%s من 5" % g["rating"] if g.get("rating") else "", "accent"),
             ("آخر تحديث", g.get("when") or g.get("date"), ""), ("المحرك", g.get("engine"), ""),
             ("الحالة", g.get("status"), ""), ("السعر", g.get("price"), ""),
             ("التعريب", {True: "يدعمه البرنامج", False: "محركها غير مدعوم"}.get(ok_, ""), "ok" if ok_ else "muted")]
    gr = QtWidgets.QGridLayout()
    gr.setHorizontalSpacing(24)
    gr.setVerticalSpacing(16)
    for i, (k, t, tone) in enumerate([x for x in facts if x[1]]):
        cell = QtWidgets.QVBoxLayout()
        cell.setSpacing(2)
        cell.addWidget(ar_label(k, "acctSub"))
        w = label("\u2068%s\u2069" % t, "gpVal", True)
        w.setTextFormat(Qt.TextFormat.PlainText)
        w.setAlignment(right)
        if tone:
            w.setStyleSheet("color: %s;" % colors[tone])
        cell.addWidget(w)
        gr.addLayout(cell, i // 3, i % 3)
    for i in range(3):
        gr.setColumnStretch(i, 1)
    rc.addLayout(gr)
    acts = QtWidgets.QHBoxLayout()
    acts.setSpacing(12)
    go_b = self.shop_go = button(" " + self.shop_action_text(g), "accentPill", lambda: self.shop_download(g))
    go_b.setIcon(make_icon("ops", colors["on_accent"], 18))
    go_b.setMinimumHeight(48)
    site = button(" افتح في الموقع", "pillBtn", lambda: self.shop_open_site(g))
    site.setIcon(make_icon("globe", colors["text"], 17))
    site.setMinimumHeight(48)
    acts.addWidget(go_b)
    acts.addWidget(site)
    acts.addStretch(1)
    rc.addLayout(acts)
    if msg:
        rc.addWidget(ar_label(msg, "muted", True))

    # ---- روابط التنزيل ----
    rows = []
    for sysn, names in g.get("hosts") or []:
        if "android" not in sysn.lower():
            rows += [(n, sysn, "تختاره في نافذة صغيرة، ثم يكمل هنا") for n in names]
    for f in g.get("files") or []:
        osn = " / ".join({"windows": "Windows", "mac": "macOS", "linux": "Linux"}.get(x, x) for x in f["os"])
        rows.append((f["name"], osn, "ينزل هنا مباشرة" + ("، " + fmt_size(f["size"]) if f["size"] else "")))
    if rows:
        rc.addWidget(ar_label("روابط التنزيل", "setH2"))
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(12)
        for n, sysn, note in rows[:12]:
            ln = QtWidgets.QFrame()
            ln.setObjectName("hline")
            ln.setFixedHeight(1)
            box.addWidget(ln)
            h = QtWidgets.QHBoxLayout()
            h.setSpacing(12)
            cv = QtWidgets.QVBoxLayout()
            cv.setSpacing(1)
            nl = ElideLabel(n)
            nl.setObjectName("acctName")
            nl.setTextFormat(Qt.TextFormat.PlainText)
            nl.setAlignment(right)
            cv.addWidget(nl)
            nt = ar_label(note, "acctSub")
            if g["shop"] == "itch":
                nt.setStyleSheet("color: %s;" % colors["ok"])
            cv.addWidget(nt)
            h.addLayout(cv, 1)
            h.addWidget(label(sysn, "acctSub"))
            b = button("", "pillIcon", lambda: self.shop_download(g), "نزّل من %s" % n)
            b.setAccessibleName("نزّل من %s" % n)
            b.setIcon(make_icon("ops", colors["text"], 17))
            h.addWidget(b)
            box.addLayout(h)
        rc.addLayout(box)
    rc.addStretch(1)
    old = self.shop_game_scroll.takeWidget()
    if old is not None:
        old.hide()
        old.deleteLater()
    self.shop_game_scroll.setWidget(body)
    pad = getattr(self, "pad", None)
    if pad is not None and pad.cur is not None:  # يد التحكم: التحديد على زر التنزيل لا على صفحة اختفت
        QtCore.QTimer.singleShot(80, pad._recheck)
