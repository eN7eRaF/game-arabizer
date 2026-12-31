# @arabizer-part indent=8
# ================= «غير مثبتة» في المكتبة: ألعاب حساباتك التي ليست على الجهاز =================
def build_lib_owned(self):
    """شبكة الألعاب غير المثبتة، مخفية حتى تختارها من صف التبويبات. بياناتها من قوائم المنصات (store_all)."""
    lw = self.owned_list = OwnedGrid(self)
    lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    lw.customContextMenuRequested.connect(lw.menu)
    self.owned_host = StoreGridHost(lw)
    self.owned_host.hide()
    return self.owned_host


def build_owned_tools(self, host):
    """زرّان بجانب التبويبات، وأنت في «غير مثبتة» فقط: النظام الذي تعمل عليه، و«حدّث القوائم»."""
    self.owned_os = QtWidgets.QComboBox(host)  # مخفية: تختار منها لوحة الفلترة
    for t, k in (("كل الأنظمة", "all"), ("تعمل على جهازي", "here"), ("Windows", "windows"), ("macOS", "mac"),
                 ("Linux", "linux"), ("تعمل على Steam Deck", "deck")):
        if k in ("all", "here"):
            self.owned_os.addItem(t, k)
        else:
            self.owned_os.addItem(brand_icon(k, colors["text"], 16), t, k)
    self.owned_os.hide()
    self.owned_os.currentIndexChanged.connect(lambda *_: (self.owned_filter_label(), self.refresh_library(), self.lib_fade()))
    self.owned_filter = button("", "pillBtn", lambda: self.open_glass_filters(
        self.owned_filter, [("النظام", self.owned_os)], self.owned_filter_label))
    self.owned_filter.setIcon(make_icon("filter", colors["text"], 16))
    self.owned_rb = button("", "pillIcon", self.owned_refresh, "تحديث القوائم: يجلب ألعابك من حساباتك من جديد")
    self.owned_rb.setAccessibleName("تحديث القوائم")
    self.owned_rb.setIcon(make_icon("refresh", colors["text"], 18))
    for b in (self.owned_filter, self.owned_rb):
        b.hide()
    self.owned_filter_label()
    return self.owned_filter, self.owned_rb


def owned_filter_label(self):
    self.filter_btn_text(self.owned_filter, [("", self.owned_os)], "النظام")
    if getattr(self, "lib_bar", None) is not None:
        QtCore.QTimer.singleShot(0, self.lib_bar.fit)


def owned_refresh(self):
    """«حدّث القوائم»: ألعاب كل الحسابات من الإنترنت، والتحقق من الاتصال بها."""
    self.acct_info.clear()
    self.stores_refresh(True)


def owned_sync(self, on):
    """أدوات «غير مثبتة» وشبكتها تظهر معها وتختفي معها."""
    self.owned_host.setVisible(on)
    changed = self.owned_rb.isHidden() == on
    for b in (self.owned_filter, self.owned_rb):
        b.setVisible(on)
    self.owned_rb.setEnabled(not self._stores_loading)
    if changed:
        QtCore.QTimer.singleShot(0, self.lib_bar.fit)


# ---- مثبتة وليست في المكتبة: ثبّتها متجرها من خارج البرنامج ----
def build_lib_new(self):
    main_ = self

    class NewRow(QtWidgets.QWidget):
        cards, todo, wide = [], [], False

        def cols(self):
            w = self.width() if self.isVisible() else main_.lib_scroll.viewport().width()
            return 3 if w >= 860 else 2 if w >= 520 else 1

        def place(self):
            n = self.cols()
            w = (self.width() - 18 * (n - 1)) // n
            for i, c in enumerate(self.cards):
                c.setGeometry(self.width() - (w + 18) * (i % n) - w, i // n * 134, w, 116)
                c.show()
            self.setFixedHeight(max(1, (len(self.cards) + n - 1) // n) * 134 - 18)

        def fill(self):
            """يعيد بناء البطاقات إن تغيّرت. الظاهر سطر واحد حتى تطلبها كلها."""
            want = self.todo if self.wide else self.todo[:self.cols()]
            if [g["key"] for g in want] != [c.g["key"] for c in self.cards]:
                for c in self.cards:
                    c.hide()
                    c.deleteLater()
                self.cards = [ReadyCard(main_, g) for g in want]
                for c in self.cards:
                    c.setParent(self)
            self.place()
            main_.lib_new_all.setVisible(len(want) < len(self.todo))

        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            if ev.size().width() != ev.oldSize().width():
                QtCore.QTimer.singleShot(0, self.fill)
    box = self.lib_new_box = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(12)
    h = QtWidgets.QHBoxLayout()
    h.addWidget(label("مثبتة وليست في مكتبتك", "setH2"))
    h.addStretch(1)
    self.lib_new_all = button("", "link", lambda: (setattr(self.lib_new, "wide", True), self.lib_new.fill()))
    h.addWidget(self.lib_new_all)
    v.addLayout(h)
    self.lib_new = NewRow()
    v.addWidget(self.lib_new)
    box.hide()
    return box


def lib_new_sync(self):
    """تظهر في «الكل» و«بانتظار التعريب» بلا بحث، ومن المصدر المختار."""
    row = self.lib_new
    row.todo = []
    if self.lib_filter in ("all", "wait") and not self.lib_search.text().strip() and any(
            g.get("path") and not g.get("in_lib") for g in self.stores_games.values()):
        row.todo = [g for g in store_new_games(self.stores_games.values(), lib_load(), load_cfg().get("lib_removed") or [])
                    if self.lib_source in ("all", STORE_NAMES[g["store"]])]
    self.lib_new_all.setText("عرضها كلها (%d)" % len(row.todo))
    self.lib_new_box.setVisible(bool(row.todo))
    row.fill()


def owned_open(self, g):
    """صفحة اللعبة قبل تثبيتها: صورها ووصفها وزر التنزيل. متجر Epic لا يُقرأ، فالضغطة تثبّتها مباشرة."""
    if not g:
        return
    if g["store"] not in SHOP_KINDS or not g.get("url"):
        self.store_action(g)
        return
    self.shop_open_game({"key": g["key"], "shop": g["store"], "id": str(g["id"]), "title": g["title"],
                         "url": g["url"], "image": g.get("image") or ""}, from_lib=True)


def owned_show(self, q):
    """يعرض ألعاب حساباتك غير المثبتة مكان أغلفة المكتبة، بالبحث والمصدر والترتيب المختار نفسه."""
    games = [g for g in self.stores_games.values() if not g.get("path") and not g.get("in_lib")]
    every, os_ = len(games), self.owned_os.currentData()
    games = [g for g in games if store_runs_on(g, os_)]
    if q:
        games = [g for g in games if q in g["title"].lower()]
    self.lib_tabs_sync([{"source": STORE_NAMES[g["store"]]} for g in games])
    if self.lib_source != "all":
        games = [g for g in games if STORE_NAMES[g["store"]] == self.lib_source]
    if self.lib_sort == 2:
        games.sort(key=lambda g: (-(g.get("playtime") or 0), g["title"].lower()))
    elif self.lib_sort == 0:
        games.sort(key=lambda g: (-(g.get("last_played") or 0), g["title"].lower()))
    else:
        games.sort(key=lambda g: g["title"].lower())
    self.owned_list.fill(games)
    self.owned_host.show()
    self.owned_host.fit()
    n = ar_n(len(games), "لعبة واحدة", "لعبتان", "ألعاب", "لعبة")
    self.lib_count.setText("جارٍ جلب ألعابك…" if self._stores_loading else
                           ("%s لهذا البحث" % n if q else "%s في حساباتك ليست على جهازك" % n) if games else
                           "لا نتائج لهذا البحث" if q else "لا ألعاب لهذا النظام" if every else "لا ألعاب غير مثبتة")
    if self.stores_errs and not self._stores_loading:  # «Steam: السبب» لكل حساب لم تصل قائمته: السبب كاملاً عند الوقوف عليها
        self.lib_count.setText(self.lib_count.text() + "، ولم تتحدّث قائمة " + " و".join(e.split(":")[0] for e in self.stores_errs))
        self.lib_count.setToolTip("\n".join(self.stores_errs))
