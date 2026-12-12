# @arabizer-part indent=8
# ================= ألعابي في المنصات (Steam / Epic / GOG / itch.io) =================
def build_stores_page(self):
    w = QtWidgets.QWidget()
    outer = QtWidgets.QVBoxLayout(w)
    outer.setContentsMargins(28, 22, 28, 18)
    outer.setSpacing(12)
    head = QtWidgets.QHBoxLayout()
    head.addWidget(label("ألعابي في المنصات", "h1"))
    head.addStretch(1)
    self.stores_search = QtWidgets.QLineEdit()
    self.stores_search.setPlaceholderText("ابحث في ألعابك...")
    self.stores_search.setClearButtonEnabled(True)
    self.stores_search.setMinimumWidth(240)
    self.stores_search.textChanged.connect(lambda *_: self.stores_populate())
    head.addWidget(self.stores_search)
    self.stores_os = QtWidgets.QComboBox()
    self.stores_os.setToolTip("النظام")
    for t, k in (("كل الأنظمة", "all"), ("تعمل على جهازي", "here"), ("Windows", "windows"), ("macOS", "mac"),
                 ("Linux", "linux"), ("Steam Deck: موثّقة أو تعمل", "deck")):
        if k in ("all", "here"):
            self.stores_os.addItem(t, k)
        else:  # الشعارات الرسمية بدل الرموز التعبيرية
            self.stores_os.addItem(brand_icon(k, "#E8EAF0", 16), t, k)
    self.stores_show = QtWidgets.QComboBox()
    self.stores_show.setToolTip("الحالة")
    for t, k in (("كل الألعاب", "all"), ("المثبتة", "inst"), ("غير المثبتة", "not"), ("في مكتبتي", "lib"),
                 ("المعرّبة", "ar"), ("مثبتة ولم تُعرّب", "notar")):
        self.stores_show.addItem(t, k)
    self.stores_sort = QtWidgets.QComboBox()
    self.stores_sort.setToolTip("الترتيب")
    for t, k in (("ترتيب: المثبتة أولاً", "name"), ("ترتيب: الأكثر لعباً", "time"), ("ترتيب: حسب المنصة", "store")):
        self.stores_sort.addItem(t, k)
    self.stores_filter_btn = button("فلترة", "pillBtn", lambda: self.open_glass_filters(
        self.stores_filter_btn, [("النظام", self.stores_os), ("الحالة", self.stores_show)], self.stores_filter_label))
    self.stores_filter_btn.setIcon(make_icon("filter", "#E8EAF0", 16))
    head.addWidget(self.stores_filter_btn)
    QtCore.QTimer.singleShot(0, self.stores_filter_label)
    for cb in (self.stores_os, self.stores_show, self.stores_sort):
        cb.currentIndexChanged.connect(lambda *_: self.stores_populate())
        cb.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents)
        cb.setIconSize(QtCore.QSize(16, 16))
        try:  # القائمة المنسدلة بعرض أطول عنصر فيها فلا يُقص النص
            cb.view().setMinimumWidth(cb.view().sizeHintForColumn(0) + 48)
        except Exception:  # noqa
            pass
        head.addWidget(cb)
        cb.setVisible(cb is self.stores_sort)  # النظام والحالة في لوحة «فلترة»
    rb = button("", "pillIcon", lambda: self.stores_refresh(True), "تحديث قوائم ألعابك من المنصات")
    rb.setIcon(make_icon("refresh", "#C9CDD6", 18))
    head.addWidget(rb)
    outer.addLayout(head)
    self.stores_chips_row = QtWidgets.QHBoxLayout()
    self.stores_chips_row.setSpacing(8)
    outer.addLayout(self.stores_chips_row)
    self.stores_filter = "all"
    self.stores_chips = {}
    self.stores_msg = label("", "muted", True)
    outer.addWidget(self.stores_msg)
    self.stores_empty = empty_state("globe", "اربط حساباتك في المنصات",
                                    "سجّل دخولك في Steam أو Epic Games أو GOG أو itch.io لتظهر كل ألعابك هنا، "
                                    "وثبّت أي لعبة بضغطة ثم عرّبها.", "اربط حساباتك",
                                    lambda: self.show_settings("accounts"))
    self.stores_empty.hide()
    outer.addWidget(self.stores_empty, 1)
    lw = QtWidgets.QListWidget()
    lw.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
    lw.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
    lw.setMovement(QtWidgets.QListView.Movement.Static)
    lw.setIconSize(QtCore.QSize(230, 108))
    lw.setGridSize(QtCore.QSize(250, 170))
    lw.setWordWrap(True)
    lw.setUniformItemSizes(True)
    lw.setSpacing(6)
    lw.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    lw.setObjectName("storesGrid")  # التحديد واضح من بعيد (ستيم دك / يد التحكم)
    lw.setStyleSheet("#storesGrid::item{border-radius:12px;padding:6px;}"
                     "#storesGrid::item:selected{background:rgba(127,227,201,0.22);border:2px solid #7FE3C9;}")
    lw.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    lw.customContextMenuRequested.connect(self.stores_menu)
    lw.itemActivated.connect(lambda it: self.store_action(self.stores_game(it)))
    lw.currentItemChanged.connect(lambda *_: self.stores_sel_changed())
    outer.addWidget(lw, 1)
    self.stores_list = lw
    bar = QtWidgets.QHBoxLayout()
    self.stores_sel = label("", "muted")
    bar.addWidget(self.stores_sel, 1)
    self.stores_page_btn = button("🔗 صفحة المتجر", None, lambda: self.open_url((self.stores_game() or {}).get("url")))
    bar.addWidget(self.stores_page_btn)
    self.stores_act = button("", "accent", lambda: self.store_action(self.stores_game()))
    bar.addWidget(self.stores_act)
    outer.addLayout(bar)
    self.stores_games = {}
    self.stores_items = {}
    self.stores_art_req = set()
    self.stores_pending = set()
    self.stores_busy = set()
    self.stores_blank = QtGui.QIcon(QtGui.QPixmap(230, 108))
    t = QtCore.QTimer(w)  # ألعاب طلبنا تثبيتها من Steam/Epic: نضيفها للمكتبة حين يكتمل التثبيت
    t.timeout.connect(lambda: self.stores_watch())
    t.start(45000)
    self.stores_build_chips()
    self.stores_sel_changed()
    return w

def stores_build_chips(self):
    lay = self.stores_chips_row
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
    self.stores_chips = {}
    grp = QtWidgets.QButtonGroup(self.stores_list)
    for k in ("all",) + STORE_ORDER:
        acc = store_account(k) if k != "all" else True
        if not acc:
            continue
        b = button("الكل" if k == "all" else STORE_NAMES[k], "pillBtn")
        if k != "all":
            brand_button(b, k)
        b.setCheckable(True)
        b.setChecked(self.stores_filter == k)
        b.clicked.connect(lambda _=False, k=k: (setattr(self, "stores_filter", k), self.stores_populate()))
        grp.addButton(b)
        lay.addWidget(b)
        self.stores_chips[k] = b
    lay.addStretch(1)
    for k in ACCT_KINDS:  # المنصات غير المرتبطة: زر ربط صغير
        if k != "f95" and not store_account(k):
            lb_ = button("اربط " + STORE_NAMES[k], "link", lambda k=k: self.store_link_dialog(k))
            brand_button(lb_, k, 14, "#C9CDD6")
            lay.addWidget(lb_)
    self._stores_grp = grp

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
    self.stores_msg.setText("⏳ جاري جلب ألعابك من %s..." % "، ".join(STORE_NAMES[k] for k in kinds))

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
            try:
                self.accounts_side_update()
            except (RuntimeError, AttributeError):
                pass
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def stores_status(self, g):
    if g["key"] in self.stores_busy:
        return "⏳ جاري التحميل"
    if g.get("in_lib"):
        return "✔ في مكتبتك"
    if g.get("path"):
        return "مثبتة — أضفها للمكتبة"
    if g["key"] in self.stores_pending:
        return "⏳ بانتظار اكتمال التثبيت"
    return "غير مثبتة"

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
    sel = (self.stores_game() or {}).get("key")
    lw.setUpdatesEnabled(False)
    lw.clear()
    self.stores_items = {}
    n = 0
    shown = store_filter(games, flt, self.stores_os.currentData(), self.stores_show.currentData(),
                         self.stores_search.text(), self.stores_sort.currentData())
    for g in shown:
        it = QtWidgets.QListWidgetItem(self.stores_item_text(g))
        it.setData(Qt.ItemDataRole.UserRole, g["key"])
        it.setToolTip(self.stores_item_tip(g))
        p = store_art_path(g)
        if os.path.exists(p):
            it.setIcon(QtGui.QIcon(p))
        else:  # بلا صورة (ولا رابط صورة): غلاف بديل باسمها بدل مربع رمادي
            it.setIcon(self.stores_placeholder(g))  # تُستبدل بالصورة حين تُنزّل
        lw.addItem(it)
        self.stores_items[g["key"]] = it
        if g["key"] == sel:
            lw.setCurrentItem(it)
        n += 1
    lw.setUpdatesEnabled(True)
    linked = [k for k in STORE_ORDER if store_account(k)]
    errs = getattr(self, "stores_errs", None) or []
    self.stores_empty.setVisible(not linked)
    lw.setVisible(bool(linked))
    if not linked:
        self.stores_msg.setText("")
    elif not games and not getattr(self, "_stores_loading", False):
        self.stores_msg.setText("⚠ " + "\n".join(errs) if errs else "لا توجد ألعاب بعد — اضغط 🔄 للتحديث.")
    elif not getattr(self, "_stores_loading", False):
        inst = sum(1 for g in games if g.get("path"))
        self.stores_msg.setText("%d لعبة في حساباتك، %d منها مثبتة على هذا الجهاز%s. اضغط مرتين على لعبة لتثبيتها أو فتحها."
                                % (len(games), inst, ("، المعروض %d" % n) if n != len(games) else "") +
                                ("\n⚠ " + "\n".join(errs) if errs else ""))
    self.stores_sel_changed()
    self.stores_load_art()

def stores_item_text(self, g):
    """سطران قصيران لا يُقصّان: الاسم، ثم المنصة والحالة (الأنظمة في التلميح). \u200f يثبّت الاتجاه العربي."""
    st = self.stores_status(g) + (" · معرّبة" if g.get("arabized") else "")
    return "%s\n\u200f%s · %s" % (g["title"], st, STORE_NAMES[g["store"]])


def stores_item_tip(self, g):
    ic = " / ".join(STORE_OS[w] for w in g.get("works") or [] if w in STORE_OS)
    if (g.get("deck") or 0) == 3:
        ic += (" · " if ic else "") + "Steam Deck ✓"
    return "%s\n%s%s" % (g["title"], STORE_NAMES[g["store"]], ("\nيعمل على: " + ic) if ic else "")


def stores_placeholder(self, g):
    """غلاف بديل للعبة بلا صورة: تدرّج بلون من اسمها، واسمها في الوسط، وشعار منصتها."""
    import hashlib
    w, h = 230, 108
    pm = QtGui.QPixmap(w, h)
    hue = int(hashlib.md5(g["title"].encode("utf-8")).hexdigest()[:2], 16) * 360 // 256
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    gr = QtGui.QLinearGradient(0, 0, w, h)
    gr.setColorAt(0, QtGui.QColor.fromHsv(hue, 120, 90))
    gr.setColorAt(1, QtGui.QColor.fromHsv((hue + 40) % 360, 140, 40))
    p.fillRect(0, 0, w, h, gr)
    f = p.font()
    f.setPixelSize(16)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QtGui.QColor(255, 255, 255, 230))
    p.drawText(QtCore.QRect(12, 10, w - 24, h - 20),
               int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), g["title"][:60])
    try:
        p.drawPixmap(w - 26, h - 26, brand_icon(g["store"], "#FFFFFF", 16).pixmap(16, 16))
    except Exception:  # noqa
        pass
    p.end()
    return QtGui.QIcon(pm)

def stores_load_art(self):
    want = [g for k, g in self.stores_games.items() if k in self.stores_items and k not in self.stores_art_req
            and g.get("image") and not os.path.exists(store_art_path(g))]
    if not want:
        return
    for g in want:
        self.stores_art_req.add(g["key"])

    def job():
        from concurrent.futures import ThreadPoolExecutor

        def one(g):
            p = store_art_fetch(g)
            if p:
                self.bridge.ui.emit(lambda k=g["key"], p=p: self.stores_set_art(k, p))
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(one, want))
    threading.Thread(target=job, daemon=True).start()

def stores_set_art(self, key, path):
    it = self.stores_items.get(key)
    if it is None:
        return
    try:
        pm = QtGui.QPixmap(path)
        if not pm.isNull():
            pm = pm.scaled(230, 108, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                           Qt.TransformationMode.SmoothTransformation)
            x = max(0, (pm.width() - 230) // 2)
            y = max(0, (pm.height() - 108) // 2)
            it.setIcon(QtGui.QIcon(pm.copy(x, y, 230, 108)))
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
        return "⏳ جاري التحميل"
    if g.get("in_lib"):
        return "▶ افتح في مكتبتك"
    if g.get("path"):
        return "➕ أضف إلى مكتبتك"
    if g["store"] in ("gog", "itch"):
        return "⬇ حمّل وثبّت"
    return "⬇ ثبّت من %s" % STORE_NAMES[g["store"]]

def stores_sel_changed(self):
    g = self.stores_game()
    self.stores_act.setVisible(bool(g))
    self.stores_page_btn.setVisible(bool(g and g.get("url")))
    self.stores_act.setText(self.stores_action_text(g))
    self.stores_act.setEnabled(bool(g) and g["key"] not in self.stores_busy)
    self.stores_sel.setText(("%s — %s" % (g["title"], self.stores_status(g))) if g else "")

def stores_menu(self, pos):
    g = self.stores_game(self.stores_list.itemAt(pos))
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
    m.exec(self.stores_list.viewport().mapToGlobal(pos))

def stores_update_item(self, key):
    g = self.stores_games.get(key)
    it = self.stores_items.get(key)
    if g and it is not None:
        try:
            it.setText(self.stores_item_text(g))
        except RuntimeError:
            pass
    self.stores_sel_changed()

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
    self.stores_busy.add(g["key"])
    self.stores_update_item(g["key"])
    sb = self.statusBar()

    def prog(a, b):
        if b:
            self.bridge.ui.emit(lambda a=a, b=b: sb.showMessage("⬇ %s: %d%% (%.0f من %.0f MB)" % (
                g["title"], 100 * a / b, a / 1e6, b / 1e6), 3000))

    def job():
        err = msg = None
        root = None
        try:
            path, msg = store_download(g, lambda t: self.bridge.ui.emit(lambda t=t: sb.showMessage(t, 5000)), prog)
            g2 = dict(g, path=path)
            try:
                root = store_add_to_library(g2)
            except Exception:  # noqa
                root = None
        except Exception as ex:  # noqa
            err = str(ex) if isinstance(ex, StoreError) else friendly_error(ex)
            _store_rm_empty(os.path.join(store_games_dir(g["store"]), _safe_dirname(g["title"])))

        def done():
            self.stores_busy.discard(g["key"])
            if err:
                QtWidgets.QMessageBox.warning(self, g["title"], "تعذر التحميل:\n" + err)
            else:
                self.toast("✔ " + g["title"], msg)
                left = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(store_games_dir(g["store"]),
                                                                                 _safe_dirname(g["title"]), "_download"))
                        for f in fs if f.lower().endswith((".pkg", ".dmg"))]
                if left:
                    self.open_url(QtCore.QUrl.fromLocalFile(left[0]).toString())
                    self.stores_pending.add(g["key"])
                self.refresh_library()
            self.stores_populate()
            if root and not err:
                self.open_game(root)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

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
def store_link_dialog(self, kind):
    """ربط حساب منصة: الدخول من صفحتها الرسمية في متصفحك، ثم لصق ما يظهر لك. لا نرى كلمة المرور."""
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
    msg.setStyleSheet("color:#ff7a7a")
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
        msg.setStyleSheet("")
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
                        msg.setStyleSheet("color:#ff7a7a")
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
