# @arabizer-part indent=8
# ================= بطاقة حساب ستيم في المكتبة (steam_profile.py) =================
STEAM_CARD_W = 300
STEAM_CARD_MIN = 1000  # عرض صفحة المكتبة الذي تتسع عنده البطاقة بجانب الألعاب


def build_steam_card(self):
    """عمود بجانب الألعاب: حالة الظهور، الحساب ومستواه، الأصدقاء، وأرقامه. يُطوى من زر ستيم في رأس المكتبة."""
    c = self.steam_card = SteamCardFrame()
    c.setObjectName("steamCard")
    c.setFixedWidth(self.STEAM_CARD_W)
    ov = QtWidgets.QVBoxLayout(c)
    ov.setContentsMargins(0, 0, 0, 0)
    ov.setSpacing(0)
    start = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter

    # ---- الرأس: ستيم، كيف يراك أصدقاؤك، الحساب، التحديث ----
    top = QtWidgets.QHBoxLayout()
    top.setContentsMargins(12, 10, 16, 10)
    top.setSpacing(4)
    logo = QtWidgets.QLabel()
    logo.setPixmap(brand_icon("steam", colors["text"], 20).pixmap(20, 20))
    top.addWidget(logo)
    top.addSpacing(4)
    top.addWidget(label("Steam", "acctName"))
    top.addStretch(1)
    c.state = button("", "cardState", self.steam_persona_menu, "كيف يراك أصدقاؤك في ستيم")
    c.state.setIconSize(QtCore.QSize(10, 10))
    top.addWidget(c.state)
    c.sw = button("", "cardIcon", self.steam_account_menu, "الحساب")
    c.sw.setAccessibleName("الحساب")
    c.sw.setIcon(make_icon("swap", colors["muted"], 16))
    c.re = button("", "cardIcon", lambda: self.steam_card_fetch(True), "حدّث بيانات الحساب")
    c.re.setAccessibleName("حدّث بيانات الحساب")
    c.re.setIcon(make_icon("refresh", colors["muted"], 16))
    top.addWidget(c.sw)
    top.addWidget(c.re)
    ov.addLayout(top)
    ln = QtWidgets.QFrame()
    ln.setObjectName("hline")
    ln.setFixedHeight(1)
    ov.addWidget(ln)

    v = QtWidgets.QVBoxLayout()
    v.setContentsMargins(16, 14, 16, 16)
    v.setSpacing(12)
    ov.addLayout(v)
    who = QtWidgets.QHBoxLayout()
    who.setSpacing(12)
    c.pic = SteamAvatar()
    who.addWidget(c.pic)
    nv = QtWidgets.QVBoxLayout()
    nv.setSpacing(2)
    c.nm = ElideLabel("", "steamName")
    c.nm.setTextFormat(Qt.TextFormat.PlainText)
    c.nm.setAlignment(start)
    c.sid = button("", "cardSid", self.steam_copy_sid, "انسخ رقم الحساب")
    c.sid.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    c.sid.setIcon(make_icon("copy", colors["muted"], 13))
    c.sid.setIconSize(QtCore.QSize(13, 13))
    nv.addStretch(1)
    nv.addWidget(c.nm)
    nv.addWidget(c.sid, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    nv.addStretch(1)
    who.addLayout(nv, 1)
    v.addLayout(who)

    # ---- الأصدقاء: وجوه المتصلين الآن وعددهم ----
    c.fr = button("", "cardRow", self.steam_friends_dialog, "من المتصل من أصدقائك الآن")
    c.fr.setMinimumHeight(46)
    fh = QtWidgets.QHBoxLayout(c.fr)
    fh.setContentsMargins(10, 0, 12, 0)
    fh.setSpacing(8)
    ui = QtWidgets.QLabel()
    ui.setPixmap(make_icon("users", colors["text"], 18).pixmap(18, 18))
    ch = QtWidgets.QLabel()
    ch.setPixmap(make_icon("chev_l", colors["muted"], 14).pixmap(14, 14))
    c.faces = FaceRow()
    c.fr_n = label("", "cardCount")
    fh.addWidget(ui)
    c.fr_t = ar_label("الأصدقاء", "acctName")
    c.fr_t.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Preferred)  # خط الماك أعرض
    fh.addWidget(c.fr_t)
    fh.addStretch(1)
    for x in (c.faces, c.fr_n, ch):
        fh.addWidget(x, 0, Qt.AlignmentFlag.AlignVCenter)
    for x in c.fr.findChildren(QtWidgets.QLabel):
        x.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    v.addWidget(c.fr)

    # ---- أرقام الحساب ----
    box = QtWidgets.QFrame()
    box.setObjectName("cardStats")
    row = QtWidgets.QHBoxLayout(box)
    row.setContentsMargins(4, 12, 4, 12)
    row.setSpacing(0)
    c.nums = {}
    for i, (k, t) in enumerate((("age", "العمر"), ("games", "الألعاب"), ("hours", "وقت اللعب"))):
        if i:
            vl = QtWidgets.QFrame()
            vl.setObjectName("hline")
            vl.setFixedWidth(1)
            row.addWidget(vl)
        cell = QtWidgets.QVBoxLayout()
        cell.setSpacing(2)
        c.nums[k] = ar_label("—", "cardNum")
        for x in (c.nums[k], ar_label(t, "cardNumKey")):
            x.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cell.addWidget(x)
        row.addLayout(cell, 1)
    v.addWidget(box)
    c.note = ar_label("", "acctSub", True)
    v.addWidget(c.note)

    col = QtWidgets.QWidget()  # البطاقة أعلى العمود، وما تحتها فراغ
    cv = QtWidgets.QVBoxLayout(col)
    cv.setContentsMargins(14, 0, 0, 0)  # بمحاذاة رأس الصفحة (هامشها الأيسر أصغر لشريط التمرير)
    cv.addWidget(c)
    cv.addStretch(1)
    self.steam_col = col
    self.steam_ses, self.steam_fetching, self.steam_dlg = "", False, None
    self.steam_card_t = QtCore.QTimer(self)
    self.steam_card_t.setInterval(5000)
    self.steam_card_t.timeout.connect(self.steam_card_tick)
    self.steam_card_t.start()
    return col


def steam_card_sync(self):
    """يعرض آخر بيانات محفوظة، ويُظهر البطاقة وزرها فقط والحساب مرتبط والصفحة تتسع."""
    linked = bool(store_account("steam")) and not BIGMODE["on"]
    fits = self.home_page.width() >= self.STEAM_CARD_MIN
    self.steam_chip.setVisible(linked)
    self.steam_col.setVisible(linked and fits and cfg.get("steam_card", True) is not False)
    if not linked:
        return
    c, p = self.steam_card, steam_profile_cached()
    acc = store_account("steam") or {}
    c.nm.setText(p.get("name") or acc.get("name") or "حساب ستيم")
    sid = str(p.get("sid") or "")
    c.sid.setText(sid)
    c.sid.setVisible(bool(sid))
    c.pic.set_level(p.get("level", ""))
    n = steam_profile_numbers(p)
    for k, w in c.nums.items():
        w.setText("\u200f" + n[k])
    fr = p.get("friends")
    c.fr_n.setText(_ltr(n["friends"]))
    c.fr_n.setVisible(fr is not None)
    c.fr.setAccessibleName("الأصدقاء، المتصلون %s" % n["friends"])
    c.fr.setEnabled(bool(fr))
    c.faces.set_faces([(self.steam_face(f), f["name"]) for f in steam_friends_online(p)[:3]])
    pic = media_file(p["avatar"]) if p.get("avatar") else None
    pic = pic if pic and os.path.isfile(pic) else None
    if pic != getattr(c, "pic_path", 0):
        c.pic_path = pic
        c.pic.set_image(pic, c.nm.text()[:1].upper())
        c.set_tone(image_tone(c.pic.pm) if c.pic.pm is not None else None)
    self.steam_state_paint()


def steam_face(self, f):
    """صورة الصديق المحفوظة، أو None."""
    p = media_file(f["avatar"]) if f.get("avatar") else None
    return p if p and os.path.isfile(p) else None


def steam_state_paint(self):
    """شارة الظهور وزر الرأس: الحالة التي اخترتها، وتنبيه إن كان ستيم مغلقاً (فلا يراك أحد متصلاً)."""
    c, key, ses = self.steam_card, steam_persona(), self.steam_ses
    here = steam_persona_here()
    c.state.setVisible(here)
    live = ses == "ready"
    name = STEAM_PERSONA.get(key, (0, "حالة الظهور"))[1]
    dot = {"online": "ok", "away": "warn"}.get(key, "muted") if live else "muted"
    c.state.setText(" " + name)
    c.state.setIcon(dot_icon(colors[dot]))
    c.pic.set_ring(dot if here else "muted")
    self.steam_chip.setToolTip("حساب ستيم" + ("، " + (name if live else "ستيم مغلق") if here else ""))
    c.note.setText("" if live or not here or not ses else
                   "ستيم مغلق الآن، فتظهر لأصدقائك غير متصل. يبدأ بحالة «%s»." % name if ses == "stopped" else
                   STEAM_STATES[ses] if ses == "offline_mode" else STEAM_STATES.get(ses, "") + "…")
    c.note.setVisible(bool(c.note.text()))


def steam_card_toggle(self):
    """زر ستيم في رأس المكتبة: يُظهر البطاقة أو يطويها. في نافذة ضيقة لا تتسع لها: قائمة الحالة مباشرة."""
    if self.home_page.width() < self.STEAM_CARD_MIN:
        self.steam_persona_menu(self.steam_chip)
        return
    cfg["steam_card"] = self.steam_col.isHidden()
    c = load_cfg()
    c["steam_card"] = cfg["steam_card"]
    save_cfg(c)
    self.steam_card_sync()
    self.steam_card_tick()


def steam_card_tick(self):
    """كل 5 ثوانٍ والبطاقة ظاهرة: حالة ستيم من سجلاته، وبيانات الحساب إن مضى عليها STEAM_PROFILE_AGE."""
    if not self.steam_card.isVisible() or getattr(self, "_steam_card_busy", False):
        return
    if time.time() - (steam_profile_cached().get("t") or 0) > STEAM_PROFILE_AGE and \
            time.time() - getattr(self, "_steam_card_try", 0) > 120:
        self.steam_card_fetch()
    if not steam_persona_here():
        return
    self._steam_card_busy = True

    def job():
        try:
            ses = steamwin_session()[0]
        except Exception as ex:  # noqa
            _diag("steam card session: %r" % ex)
            ses = ""

        def done():
            self._steam_card_busy = False
            if ses != self.steam_ses:
                self.steam_ses = ses
                self.steam_state_paint()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def steam_card_fetch(self, asked=False):
    """يجلب بيانات الحساب في الخلفية. asked: ضغط اللاعب زر التحديث، فيُقال له إن تعذّر."""
    if self.steam_fetching:
        return
    self.steam_fetching, self._steam_card_try = True, time.time()
    self.steam_card.re.setEnabled(False)

    def job():
        err = ""
        try:
            p = steam_profile_fetch()
            p.get("avatar") and fetch_media_file(p["avatar"])
            for f in steam_friends_online(p)[:3]:
                f.get("avatar") and fetch_media_file(f["avatar"])
        except Exception as ex:  # noqa
            err = "انتهى دخول ستيم. ادخل من جديد من زر الحساب." if store_check_state(ex, "steam card") == "bad" else \
                "تعذر الوصول إلى ستيم الآن."

        def done():
            self.steam_fetching = False
            self.steam_card.re.setEnabled(True)
            self.steam_card_sync()
            if err and asked:
                self.toast("حساب ستيم", err, tone="warn")
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def steam_persona_menu(self, at=None):
    at = at or self.steam_card.state
    m = QtWidgets.QMenu(self)
    cur = steam_persona()
    if steam_persona_here():
        for k, (_n, t) in STEAM_PERSONA.items():
            a = m.addAction(t, lambda k=k: self.steam_persona_pick(k))
            a.setCheckable(True)
            a.setChecked(k == cur)
        if self.steam_ses == "stopped":
            m.addSeparator()
            m.addAction("شغّل ستيم في الخلفية", self.steam_card_start)
    else:
        m.addAction("حدّث بيانات الحساب", lambda: self.steam_card_fetch(True))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(at.mapToGlobal(QtCore.QPoint(0, at.height() + 6)))


def steam_persona_pick(self, key):
    self.steam_card.state.setText(" جارٍ التغيير…")
    def job():
        err = ""
        try:
            now = steam_persona_set(key)
        except Exception as ex:  # noqa
            now, err = False, friendly_error(ex)

        def done():
            self.steam_state_paint()
            t = STEAM_PERSONA[key][1]
            if err:
                self.toast("حالة الظهور", "تعذر تغييرها: " + err, tone="warn")
            elif not now:
                self.toast("حالة الظهور: " + t, "ستيم مغلق الآن. يبدأ بهذه الحالة حين يعمل.", tone="info")
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def steam_card_start(self):
    self.steam_ses = "starting"
    self.steam_state_paint()

    def job():
        try:
            steamwin_start(["-silent"], os.path.join(CACHE_DIR, "logs", "steamwin.log"))
        except Exception as ex:  # noqa
            self.bridge.ui.emit(lambda t=friendly_error(ex): self.toast("ستيم لويندوز", "تعذر تشغيله: " + t, tone="warn"))
    threading.Thread(target=job, daemon=True).start()


def steam_copy_sid(self):
    QtWidgets.QApplication.clipboard().setText(self.steam_card.sid.text())
    self.statusBar().showMessage("نُسخ رقم الحساب", 3000)


def steam_account_menu(self):
    m = QtWidgets.QMenu(self)
    sid = str(steam_profile_cached().get("sid") or "")
    a = m.addAction(self.steam_card.nm.text())
    a.setCheckable(True)
    a.setChecked(True)
    m.addAction("ادخل بحساب آخر…", self.steam_account_swap)
    m.addSeparator()
    if sid:
        m.addAction("صفحتي في ستيم", lambda: self.open_url("https://steamcommunity.com/profiles/" + sid))
    m.addAction("إعدادات الحسابات", lambda: self.show_settings("accounts"))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(self.steam_card.sw.mapToGlobal(QtCore.QPoint(0, self.steam_card.sw.height() + 6)))


def steam_account_swap(self):
    """يبدّل الحساب: خروج من الحالي ثم نافذة الدخول."""
    if QtWidgets.QMessageBox.question(
            self, "حساب ستيم", "يخرج البرنامج من «%s» ثم تدخل بالحساب الآخر.\nألعابك المثبتة وتعريبها يبقيان كما هما."
            % self.steam_card.nm.text()) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    store_logout("steam")
    self.acct_info.pop("steam", None)
    self.accounts_after_link()
    self.steam_card_sync()
    self.store_link_dialog("steam")


def steam_chat_open(self, sid):
    """محادثة صديق في تطبيق ستيم، وفي المتصفح إن لم يكن التطبيق مثبتاً (مجلده قد يبقى بعد حذفه: لا أحد يفتح الرابط)."""
    for u in steam_chat_urls(sid):
        if QtGui.QDesktopServices.openUrl(QtCore.QUrl(u)):
            return u
    return None


def steam_friends_dialog(self):
    """قائمة الأصدقاء: من يلعب أولاً ثم المتصلون. الضغط على صديق يفتح محادثته في ستيم."""
    fr = steam_profile_cached().get("friends") or []
    d = self.steam_dlg = QtWidgets.QDialog(self)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    d.setWindowTitle("أصدقاء ستيم")
    d.resize(420, 560)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(20, 20, 20, 20)
    v.setSpacing(12)
    find = QtWidgets.QLineEdit()
    find.setObjectName("searchBox")
    find.setPlaceholderText("ابحث عن صديق")
    v.addWidget(find)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    box = QtWidgets.QWidget()
    box.setObjectName("scrollBody")
    bv = QtWidgets.QVBoxLayout(box)
    bv.setContentsMargins(0, 0, 0, 0)
    bv.setSpacing(4)
    rows, want = [], []
    for f in fr:
        st = "يلعب " + _ltr(f["game"]) if f["game"] else STEAM_FRIEND_STATES.get(f["state"], "متصل")
        b = button("", "cardRow", lambda s=f["sid"]: self.steam_chat_open(s), "افتح المحادثة في ستيم")
        b.setAccessibleName("%s، %s" % (f["name"], st))
        b.setMinimumHeight(48)
        h = QtWidgets.QHBoxLayout(b)
        h.setContentsMargins(12, 0, 8, 0)
        h.setSpacing(10)
        face = FaceRow(34)
        face.set_faces([(self.steam_face(f), f["name"])])
        if f.get("avatar") and not self.steam_face(f):
            want.append((face, f))
        h.addWidget(face)
        nm = ElideLabel(f["name"], "acctName")
        nm.setTextFormat(Qt.TextFormat.PlainText)
        nm.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(nm, 1)
        sl = ElideLabel("\u200f" + st, "acctSub")
        sl.setTextFormat(Qt.TextFormat.PlainText)
        set_tone(sl, "accent" if f["game"] else "ok" if f["state"] else "muted")
        h.addWidget(sl, 1)
        for w in (nm, sl):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        bv.addWidget(b)
        rows.append((f["name"].lower(), b))
    bv.addStretch(1)
    find.textChanged.connect(lambda t: [b.setVisible(t.strip().lower() in n) for n, b in rows])
    sa.setWidget(box)
    v.addWidget(sa, 1)
    d.show()

    def faces_job():
        for face, f in want:
            if fetch_media_file(f["avatar"]):
                def put(face=face, f=f):
                    try:
                        face.set_faces([(self.steam_face(f), f["name"])])
                    except RuntimeError:  # أُغلقت النافذة
                        pass
                self.bridge.ui.emit(put)
    if want:
        threading.Thread(target=faces_job, daemon=True).start()
