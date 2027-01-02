# @arabizer-part indent=8
# ================= متجرا F95zone وitch.io داخل البرنامج: القائمة وصفحة اللعبة =================
def build_shop_page(self):
    """صفحة المتجر: واجهته، أو شبكة كل الألعاب بصورها، وتُجلب صفحات أخرى كلما نزلت."""
    main_ = self

    class ShopPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            wide = self.width() >= 900
            m = 48 if wide else 28
            outer.setContentsMargins(m - 14, DS_SPACE[4], m, 0)
            main_.shop_search.setFixedWidth(280 if wide else 200)
            site.setText(" افتح في الموقع" if wide else "")  # الضيقة: الأيقونة وحدها، وإلا قُصّ سطر الحساب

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

    self.shop = cfg.get("shop_last") if cfg.get("shop_last") in SHOP_KINDS else "steam"  # آخر متجر فتحته
    self.shop_opened, self.shop_items, self.shop_lib = False, {}, {}
    self.shop_sort = {k: SHOP_SORTS[k][0][0] for k in SHOP_KINDS}
    self.shop_fac, self.shop_sel = {}, {k: {} for k in SHOP_KINDS}  # خيارات كل متجر، وما اخترته منها
    self.shop_token, self.shop_page_n, self.shop_more, self.shop_loading = 0, 0, False, False
    self.shop_art_req, self.shop_art_pool = set(), None
    self.shop_go, self.shop_login = None, False
    self.shop_all, self.shop_fronts = False, {}  # «عرض الكل» مفتوح، وواجهة كل متجر: (وقت جلبها، صفوفها)
    self.shop_front_now, self.shop_hero, self.shop_front_busy = None, None, set()
    page = ShopPage()
    outer = QtWidgets.QVBoxLayout(page)
    outer.setSpacing(24)
    top = QtWidgets.QVBoxLayout()
    top.setContentsMargins(14, 0, 0, 0)
    top.setSpacing(8)
    self.shop_back = self.shop_back_link("", lambda: self.go_back())
    top.addWidget(self.shop_back, 0, Qt.AlignmentFlag.AlignLeft)
    head = QtWidgets.QHBoxLayout()
    head.setSpacing(12)
    self.shop_sub = ar_label("", "pageSub")  # اسم المتجر في الشريط فوق الصفحة
    head.addWidget(self.shop_sub, 1)
    self.shop_search = QtWidgets.QLineEdit()
    self.shop_search.setObjectName("searchBox")
    self.shop_search.setClearButtonEnabled(True)
    self.shop_search_t = QtCore.QTimer(page)  # نبحث حين تتوقف عن الكتابة، لا مع كل حرف
    self.shop_search_t.setSingleShot(True)
    self.shop_search_t.setInterval(600)
    self.shop_search_t.timeout.connect(lambda: self.shop_load())
    self.shop_search.textChanged.connect(lambda *_: self.shop_search_t.start())
    head.addWidget(self.shop_search, 0, Qt.AlignmentFlag.AlignVCenter)
    self.shop_all_btn = button("كل الألعاب", "pillBtn", lambda: self.shop_show_all(), "كل ألعاب المتجر، بالأنواع والوسوم")
    head.addWidget(self.shop_all_btn, 0, Qt.AlignmentFlag.AlignVCenter)
    site = button(" افتح في الموقع", "pillBtn", lambda: self.shop_open_site(), "افتح في الموقع")
    site.setAccessibleName("افتح في الموقع")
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

    self.shop_front_box = QtWidgets.QWidget()  # البارزة، ثم تحديثات ألعابك، ثم صفوف المتجر
    fl = QtWidgets.QVBoxLayout(self.shop_front_box)
    self.shop_hero_l, self.shop_front_l = QtWidgets.QVBoxLayout(), QtWidgets.QVBoxLayout()
    for x in (fl, self.shop_hero_l, self.shop_front_l):
        x.setContentsMargins(0, 0, 0, 0)
        x.setSpacing(DS_SPACE[6])
    fl.addLayout(self.shop_hero_l)
    fl.addWidget(self.shop_upd_box)
    fl.addLayout(self.shop_front_l)
    v.addWidget(self.shop_front_box)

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
    self.shop_art_t.timeout.connect(lambda: (lw.viewport().update(), self.shop_front_art()))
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
    """يفتح المتجر، ويتذكره لتبدأ منه «المتاجر» في المرة القادمة."""
    if not self.shop_opened or self.shop != kind or not (self.shop_items or self.shop_fronts.get(kind)):
        self.shop_set(kind)
    self.go(7)
    self.shop_switch_sync()


def shop_set(self, kind):
    self.shop, self.shop_all, self.shop_opened = kind, False, True
    if cfg.get("shop_last") != kind:
        cfg["shop_last"] = kind
        save_cfg(cfg)
    self.shop_sel[kind] = {}  # كل متجر يُفتح على واجهته، لا على فلتر بقي من زيارة سابقة
    self.shop_search.clear()
    self.shop_search_t.stop()  # تُجلب القائمة الآن، لا بعد المهلة
    self.shop_search.setPlaceholderText("ابحث باسم اللعبة أو المطوّر" if kind == "f95" else "ابحث في %s" % STORE_NAMES[kind])
    self.shop_filter_label()
    self.shop_load()


def shop_shown(self):
    """عند فتح الصفحة: التبويبات بحجم الوضع الحالي (عادي أو شاشة كبيرة)، وما تغيّر في مكتبتك."""
    if self.shop == "f95" and not store_account("f95"):  # سجّلت الخروج منه: لا تبويب له
        self.shop_set("steam")
    elif not self.shop_opened:
        self.shop_set(self.shop)
    self.shop_switch_sync()
    self.shop_who()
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
    self.shop_lib_sync()
    if self.shop_view_sync():  # عدت إلى المتجر: تتجدد الواجهة إن مر عليها نصف ساعة
        self.shop_front_load()


def shop_who(self):
    acc = store_account(self.shop)
    info = self.acct_info.get(self.shop) or ("", "")
    name = info[1] if info[0] == "ok" else ""
    self.shop_sub.setText("\u200f" + (("حسابك متصل باسم \u2068%s\u2069" % name if name else "حسابك متصل") if acc else
                                      "تصفّح بلا حساب، وادخل بحسابك لتنزل ألعابك هنا" if self.shop != "f95" else
                                      "تحتاج القائمة إلى الدخول بحسابك"))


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
    self.shop_all = True  # إزالة آخر فلتر تعرض كل الألعاب، ولا تقفز بك إلى الواجهة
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
    if self.shop != g["shop"] or not self.shop_opened:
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
    self.shop_sel[self.shop], self.shop_all = {hit[0]: [hit[1]]}, True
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
    if more and (self.shop_loading or not self.shop_more or self.shop_front_on()):
        return
    if not more and self.shop_view_sync():
        self.shop_scroll.verticalScrollBar().setValue(0)
        self.shop_front_load()
        return
    kind, q, sort = self.shop, self.shop_search.text().strip(), self.shop_sort[self.shop]
    sel = {k: list(v) for k, v in self.shop_sel[kind].items()}
    n = self.shop_page_n + 1 if more else 1
    self.shop_token += 1
    tok = self.shop_token
    self.shop_loading = True
    for k, b in self.shop_tabs.items():
        b.setChecked(k == sort)
    if not more:
        self.shop_items, self.shop_more = {}, False
        self.shop_list.clear()
        self.shop_host.fit()
        self.shop_scroll.verticalScrollBar().setValue(0)
    self.shop_say("جارٍ جلب الألعاب…")

    def job():
        items, nxt, err = [], False, None
        try:
            items, nxt = shop_list(kind, n, q, sort, sel)
        except Exception as ex:  # noqa
            err = ex

        def done():
            if tok != self.shop_token:
                return
            self.shop_loading = False
            if err is not None:
                self.shop_say_error(err, "تعذر جلب القائمة: ")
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
        if not isinstance(err, F95LoginNeeded):
            self.shop_fac_load(kind)
    threading.Thread(target=job, daemon=True).start()


def shop_fac_load(self, kind):
    """خيارات الفلترة بعد القائمة (في خيط الجلب): تأخرها أو تعطلها لا يمنع الألعاب، ويُعاد طلبها مع القائمة التالية."""
    if any(g["id"] == "tags" for g in self.shop_fac.get(kind) or []):
        return
    try:
        fac = shop_facets(kind)
    except Exception:  # noqa
        return

    def filters():
        self.shop_fac[kind] = fac
        if kind == self.shop:
            self.shop_filter_label()
    self.bridge.ui.emit(filters)


def shop_say(self, msg, act=""):
    self.shop_msg.setText("\u200f" + msg)
    self.shop_msg.setVisible(bool(msg))
    self.shop_retry.setText(act)
    self.shop_retry.setVisible(bool(act))


def shop_say_error(self, err, what):
    self.shop_login = isinstance(err, F95LoginNeeded)  # بلا دخول، أو انتهت جلسته: الزر يفتح الدخول لا المحاولة نفسها
    self.shop_say(str(err) if self.shop_login else what + friendly_error(err), "دخول" if self.shop_login else "أعد المحاولة")


def shop_retry_click(self):
    if self.shop_login:
        self.store_link_dialog("f95")
    elif self.shop_front_on():
        self.shop_front_load(force=True)
    else:
        self.shop_load(more=bool(self.shop_items))


def shop_after_link(self):
    """رُبط حساب والمتجر ينتظره: تُجلب القائمة من جديد."""
    self.shop_who()
    if self.shop_opened and (self.shop_login or not self.shop_items) and not self.shop_loading:
        self.shop_login = False
        self.shop_front_load(force=True) if self.shop_front_on() else self.shop_load()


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
    aw, ah = 112, 64
    art.setFixedSize(aw, ah)
    d = self.devicePixelRatioF()
    pm = wide_cover(find_wide(e, allow_net=False) or find_cover(e, allow_net=False), round(aw * d), round(ah * d),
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
    b = button("تحديث", "accentPill", lambda: self.game_update_start(e["path"]))
    b.setAccessibleName("تحديث %s" % (e.get("name") or ""))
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
    self.shop_menu_for(self.shop_items.get(it.data(Qt.ItemDataRole.UserRole)) if it is not None else None,
                       self.shop_list.viewport().mapToGlobal(pos))


def shop_menu_for(self, g, at):
    if not g:
        return
    m = QtWidgets.QMenu(self)
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    if g["shop"] not in ("epic", "prime"):
        m.addAction("افتح صفحتها", lambda: self.shop_open_game(g))
    m.addAction(self.shop_action_text(g), lambda: self.shop_download(g))
    if g["shop"] == "prime" and g["on"] == "gog" and g["key"] not in self.stores_games:
        m.addAction("فعّل الرمز في GOG", lambda: self.free_claim(g, GOG_REDEEM))
    m.addAction("افتح في الموقع", lambda: self.shop_open_site(g))
    m.popup(at)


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
        return "تحديث" if e.get("new_ver") else "افتحها"
    if mine:
        return self.stores_action_text(mine)
    if g["shop"] in ("epic", "prime"):
        return "احصل عليها"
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
    if self.stores_games.get(g["key"]):  # تملكها: التثبيت المعتاد
        self.store_action(self.stores_games[g["key"]])
        return
    if g["shop"] in ("epic", "prime"):
        self.free_claim(g)
        return
    if g["shop"] in ("steam", "gog"):  # الشراء والإضافة إلى حسابك في الموقع الرسمي دائماً
        if g["shop"] == "steam" and g.get("free") and steam_app_here():
            self.steam_app_install(dict(g, store="steam"))
        else:
            self.open_url(g["url"])
        return
    if g.get("price") and not g.get("files"):
        self.open_url(g["url"])
        self.toast("الشراء من موقع itch.io", "بعد الشراء تظهر «%s» في المكتبة، «غير مثبتة»، وتنزل من هناك." % g["title"])
        return
    job = {"key": g["key"], "store": "itch", "id": g["id"], "title": g["title"], "url": g["url"], "image": g["image"]}
    if store_account("itch"):
        self.install_sheet(job, lambda opts: self.store_dl_start(job, opts))
        return
    self.dl_boot()
    dl_enqueue(job)
    dl_update(g["key"], status="browser", ext_url=g["url"], ext_host="itch.io", browser_t=time.time())
    self.open_url(g["url"])
    self.ops_refresh()
    self.toast("نزّلها من صفحتها في المتصفح", "يلتقط البرنامج الملف من مجلد التنزيلات ويثبّته. "
               "ادخل بحسابك في itch.io لتنزل الألعاب هنا مباشرة.",
               actions=(("دخول", lambda: self.store_link_dialog("itch")),))
