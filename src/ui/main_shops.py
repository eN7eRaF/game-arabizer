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
    self.shop_sort = {k: SHOP_SORTS[k][0][0] for k in SHOP_KINDS}
    self.shop_fac, self.shop_sel = {}, {k: {} for k in SHOP_KINDS}  # خيارات كل متجر، وما اخترته منها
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
    site.setIcon(make_icon("globe", colors["text"], 17))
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
    self.shop_filter_btn = button("", "pillBtn", lambda: self.shop_filters_open())
    self.shop_filter_btn.setIcon(make_icon("filter", colors["text"], 16))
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
    b.setIcon(make_icon("back", colors["muted"], 16))
    b.setIconSize(QtCore.QSize(16, 16))
    return b


def open_shop(self, kind):
    """زر «المتجر» في صفحة المنصات."""
    if self.shop != kind or not self.shop_items:
        self.shop = kind
        self.shop_search.clear()
        self.shop_search_t.stop()  # تُجلب القائمة الآن، لا بعد المهلة
        self.shop_search.setPlaceholderText("ابحث باسم اللعبة أو المطوّر" if kind == "f95" else "ابحث في %s" % STORE_NAMES[kind])
        self.shop_title.setText(STORE_NAMES[kind])
        self.shop_filter_label()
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
                                      "تصفّح بلا حساب، واربط حسابك لتنزل ألعابك هنا" if self.shop != "f95" else
                                      "تحتاج القائمة إلى تسجيل الدخول بحسابك"))


def shop_filters_open(self):
    """لوحة الفلترة: كل أنواع المتجر ووسومه، وتختار أكثر من وسم. ضغطة ثانية على الزر تغلقها."""
    old = getattr(self, "_glass", None)
    self._glass = None
    try:
        if old is not None and old.isVisible():
            old.close_panel()
            return
    except RuntimeError:
        pass
    fac = self.shop_fac.get(self.shop)
    if fac:
        self._glass = FacetPanel(self.centralWidget(), self.shop_filter_btn, fac, self.shop_sel[self.shop], self.shop_sel_changed)


def shop_adult_ok(self):
    """وسم للكبار في itch.io: الموقع يطلب تأكيد العمر، فنسأل المستخدم مرة ونحفظ جوابه. لا: يُلغى الوسم."""
    sel = self.shop_sel[self.shop]
    bad = [v for v in sel.get("tags") or [] if SHOP_ADULT_RX.search(v)] if self.shop == "itch" else []
    if not bad or cfg.get("adult_ok"):
        return
    if QtWidgets.QMessageBox.question(self, "ألعاب للكبار", "هذا الوسم لألعاب الكبار. هل عمرك 18 سنة أو أكثر؟") == \
            QtWidgets.QMessageBox.StandardButton.Yes:
        cfg["adult_ok"] = True
        save_cfg(cfg)
        return
    sel["tags"] = [v for v in sel["tags"] if v not in bad]
    if getattr(self, "_glass", None) is not None:
        self._glass.sync()


def shop_sel_changed(self):
    self.shop_adult_ok()
    self.shop_filter_label()
    self.shop_search_t.start()  # عدة اختيارات متتالية: طلب واحد


def shop_filter_label(self):
    sel = self.shop_sel[self.shop]
    on = [t for g in self.shop_fac.get(self.shop) or [] for v, t, _o in g["items"] if v in (sel.get(g["id"]) or [])]
    self.shop_filter_btn.setText("  " + ("الأنواع والوسوم" if not on else "، ".join(on) if len(on) < 4 else
                                         "%s و%d غيرها" % ("، ".join(on[:2]), len(on) - 2)))
    self.shop_filter_btn.setProperty("active", bool(on))
    repolish(self.shop_filter_btn)


def shop_by_tag(self, g, name):
    """ضغطة على وسم في صفحة اللعبة: كل ألعاب المتجر بهذا الوسم."""
    if self.shop != g["shop"]:
        self.open_shop(g["shop"])
    want = name.lower().replace("-", " ")
    hit = None
    for grp in self.shop_fac.get(self.shop) or []:
        hit = hit or next(((grp["id"], v) for v, t, orig in grp["items"]
                           if orig.lower().replace("-", " ") == want or t == name), None)
        if not hit and grp.get("free") and grp["free"](name):  # وسم ليس في القائمة: مساره من اسمه
            grp["items"].append((grp["free"](name), shop_tag_ar(name), name))
            hit = (grp["id"], grp["free"](name))
    if not hit:
        return
    self.shop_sel[self.shop] = {hit[0]: [hit[1]]}
    self.shop_adult_ok()
    if not self.shop_sel[self.shop][hit[0]]:
        return
    self.shop_search.clear()
    self.shop_search_t.stop()  # تُجلب القائمة الآن، لا بعد المهلة
    self.shop_filter_label()
    self.shop_load()
    self.go(7)


def shop_load(self, more=False):
    """يجلب القائمة في الخلفية. more: الصفحة التالية. نتيجة طلب قديم (غيّرت التبويب قبل وصولها) تُهمل."""
    if more and (self.shop_loading or not self.shop_more):
        return
    kind, q, sort = self.shop, self.shop_search.text().strip(), self.shop_sort[self.shop]
    sel = {k: list(v) for k, v in self.shop_sel[kind].items()}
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
        items, nxt, err = [], False, None
        try:
            if kind == "f95":
                if not _f95_cookie():
                    raise F95LoginNeeded("سجّل الدخول بحسابك في F95zone لتظهر القائمة هنا.")
            items, nxt = shop_list(kind, n, q, sort, sel)
        except Exception as ex:  # noqa
            err = ex

        def done():
            if tok != self.shop_token:
                return
            self.shop_loading = False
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
        if any(g["id"] == "tags" for g in self.shop_fac.get(kind) or []) or isinstance(err, F95LoginNeeded):
            return
        try:  # خيارات الفلترة بعد القائمة: تأخرها أو تعطلها لا يمنع الألعاب، ويُعاد طلبها مع القائمة التالية
            fac = shop_facets(kind)
        except Exception:  # noqa
            return

        def filters():
            self.shop_fac[kind] = fac
            if kind == self.shop:
                self.shop_filter_label()
        self.bridge.ui.emit(filters)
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


def shop_art(self, url, spare=""):
    """صورة من المتجر إن كانت على الجهاز، وإلا تُطلب مرة واحدة وتُرسم حين تصل."""
    if not url:
        return None
    p = media_file(url)
    if os.path.isfile(p) and os.path.getsize(p) > 500:
        return p
    if spare and os.path.isfile(media_file(spare)):
        return media_file(spare)
    if url not in self.shop_art_req:
        self.shop_art_req.add(url)
        if self.shop_art_pool is None:
            from concurrent.futures import ThreadPoolExecutor
            self.shop_art_pool = ThreadPoolExecutor(6, thread_name_prefix="shop-art")
        self.shop_art_pool.submit(lambda: (fetch_media_file(url) or spare and fetch_media_file(spare)) and self.bridge.ui.emit(lambda: self.shop_art_t.start()))
    return None


def shop_open_site(self, g=None):
    url = g["url"] if g else SHOP_HOME.get(self.shop)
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


def shop_entry(self, g):
    """اللعبة في مكتبتك (مدخلها)، أو None."""
    return shop_lib_entry(g, self.shop_lib) or (self.stores_games.get(g["key"]) or {}).get("entry")


def shop_steam_size(self, g):
    """حجم تنزيل لعبة ستيم تملكها، من بيانات ستيم المحفوظة؛ أو نص فارغ إن لم يُعرف."""
    if g["shop"] != "steam" or not self.stores_games.get(g["key"]) or not steamwin_installed():
        return ""
    down, disk = steam_download_size(g["id"])
    return "%s (تشغل %s)" % (fmt_size(down), fmt_size(disk)) if down else ""


def shop_action_text(self, g):
    e, mine = self.shop_entry(g), self.stores_games.get(g["key"])
    if e:
        return "حدّثها" if e.get("new_ver") else "افتحها"
    if mine:
        return self.stores_action_text(mine)
    if g["shop"] in ("steam", "gog"):
        return ("ثبّت من Steam" if g["shop"] == "steam" else "احصل عليها من GOG") if g.get("free") else \
            "اشترها من %s" % STORE_NAMES[g["shop"]]
    return "اشترها من الموقع" if g.get("price") and not g.get("files") else "نزّل وثبّت"


def shop_download(self, g):
    """«نزّل وثبّت»: itch.io ينزل هنا مباشرة بحسابك. وF95zone يفتح نافذته الصغيرة على روابط التنزيل: تختار الرابط
    وتجتاز تحقق الموقع بنفسك، ثم يكمل البرنامج التنزيل والتثبيت."""
    e = self.shop_entry(g)
    if e and os.path.isdir(e.get("path") or ""):
        if e.get("new_ver"):
            self.game_update_start(e["path"])
        else:
            self.open_game(e["path"])
        return
    if g["shop"] == "f95":
        self.open_f95_store(g["url"], pick=True)
        return
    if self.stores_games.get(g["key"]):  # تملكها: التثبيت المعتاد من صفحة المنصات
        self.store_action(self.stores_games[g["key"]])
        return
    if g["shop"] in ("steam", "gog"):  # الشراء والإضافة إلى حسابك في الموقع الرسمي دائماً
        here = g["shop"] == "steam" and g.get("free") and store_launcher_present("steam")
        self.open_url("steam://install/%s" % g["id"] if here else g["url"])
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


def shop_open_game(self, g, from_lib=False):
    """يعرض ما في القائمة فوراً، ثم يكمل الوصف والصور والروابط من صفحة اللعبة."""
    if not g:
        return
    self.shop_game, self.shop_from_lib = g["key"], from_lib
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
        v.addWidget(self.shop_back_link("المكتبة" if self.shop_from_lib else STORE_NAMES[g["shop"]], self.go_back), 0, Qt.AlignmentFlag.AlignLeft)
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
        dd.setObjectName("shopDesc")
        lc.addWidget(dd)
        lc.addWidget(sw, 0, Qt.AlignmentFlag.AlignLeft)
    if g.get("tags"):
        tw = QtWidgets.QWidget()
        fl = FlowLayout(tw, 8)
        for t in g["tags"][:20]:
            fl.addWidget(button(shop_tag_ar(t), "tagPill", lambda t=t: self.shop_by_tag(g, t), "كل ألعاب المتجر بهذا الوسم"))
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
    facts = [("النسخة", g.get("ver"), ""), ("التقييم", shop_rate(g), "accent"),
             ("آخر تحديث" if g["shop"] == "f95" else "الصدور", g.get("when") if g["shop"] == "f95" else g.get("date") or g.get("when"), ""),
             ("النوع", g.get("genre"), ""), ("المحرك", g.get("engine"), ""),
             ("حجم التنزيل", self.shop_steam_size(g), ""), ("الحالة", g.get("status"), ""), ("السعر", shop_price(g), ""),
             ("النظام", "، ".join({"windows": "Windows", "mac": "macOS", "linux": "Linux"}.get(x, x) for x in g.get("works") or []), ""),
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
            set_tone(w, tone)
        cell.addWidget(w)
        gr.addLayout(cell, i // 3, i % 3)
    for i in range(3):
        gr.setColumnStretch(i, 1)
    rc.addLayout(gr)
    self.shop_g, j = g, self.shop_job(g)
    acts = QtWidgets.QHBoxLayout()
    acts.setSpacing(12)
    go_b = self.shop_go = button(" " + self.shop_action_text(g), "accentPill", lambda: self.shop_download(g))
    go_b.setIcon(make_icon("ops", colors["on_accent"], 18))
    go_b.setMinimumHeight(48)
    site = button(" افتح في الموقع", "pillBtn", lambda: self.shop_open_site(g))
    site.setIcon(make_icon("globe", colors["text"], 17))
    site.setMinimumHeight(48)
    self.shop_dl = self.dl_panel(j, (site,)) if j else None
    if j:  # أثناء التنزيل: الشريط وأزراره مكان «نزّل وثبّت»
        go_b.setParent(body)
        go_b.hide()
        rc.addWidget(self.shop_dl)
    else:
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
    if rows and not j:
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
                set_tone(nt, "ok")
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
