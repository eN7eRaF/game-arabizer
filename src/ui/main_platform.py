# @arabizer-part indent=8
# ================= الأساس المشترك للمنصات: بطاقة الحساب في المكتبة، وأعمال قسم الإعدادات =================
# كل منصة تعطي ما عندها فقط (حالة، سطر تحت الاسم، صفوف، أرقام)، وما لا تعطيه لا يظهر له مكان.
# ستيم: main_steam_card.py وmain_steam_settings.py. وGOG: main_store_card.py وmain_store_settings.py
PLATFORM_CARD_W = 300
PLATFORM_CARD_MIN = 1000  # عرض صفحة المكتبة الذي تتسع عنده البطاقات بجانب الألعاب
PLATFORM_AR = {"steam": "ستيم"}  # اسم المنصة داخل جملة عربية؛ وغيرها باسمه في STORE_NAMES


def platform_ar(self, kind):
    return self.PLATFORM_AR.get(kind) or STORE_NAMES[kind]


def platform_card(self, kind, title, refresh, account, stats, state=None, sub=None, rows=(), foot=None):
    """بطاقة حساب. refresh وaccount: زرا الرأس. stats: [(المفتاح، العنوان)]. state وsub وrows وfoot: عناصر المنصة إن كان عندها.
    تُطوى إلى سطر فيه اسمها واسم الحساب."""
    c = PlatformCardFrame()
    c.kind, c.fetching = kind, False
    c.setObjectName("platformCard")
    c.setFixedWidth(self.PLATFORM_CARD_W)
    ov = QtWidgets.QVBoxLayout(c)
    ov.setContentsMargins(0, 0, 0, 0)
    ov.setSpacing(0)

    # ---- الرأس: المنصة، الحالة، الحساب، التحديث ----
    top = QtWidgets.QHBoxLayout()
    top.setContentsMargins(12, 10, 16, 10)
    top.setSpacing(0)
    logo = QtWidgets.QLabel()
    logo.setPixmap(brand_icon(kind, colors["text"], 20).pixmap(20, 20))
    top.addWidget(logo)
    top.addSpacing(8)
    top.addWidget(label(title, "acctName"))
    top.addStretch(1)
    c.short = ElideLabel("", "acctSub")  # وهي مطوية: اسم الحساب، أو ما يحتاج انتباهك
    c.short.setTextFormat(Qt.TextFormat.PlainText)
    c.short.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
    top.addWidget(c.short, 6)
    c.tools = QtWidgets.QWidget()
    c.tools.setObjectName("scrollBody")
    tools = QtWidgets.QHBoxLayout(c.tools)
    tools.setContentsMargins(0, 0, 0, 0)
    tools.setSpacing(0)  # للأزرار حوافها. الرأس ضيق، وخط الماك أعرض: يُقص نص الحالة
    top.addWidget(c.tools)
    if state is not None:
        tools.addWidget(state)
    for k, icon, tip, fn in (("sw", "swap", "الحساب", account), ("re", "refresh", "حدّث بيانات الحساب", refresh)):
        b = button("", "cardIcon", fn, tip)
        b.setAccessibleName(tip)
        b.setIcon(make_icon(icon, colors["muted"], 16))
        setattr(c, k, b)
        tools.addWidget(b)
    c.fold = button("", "cardIcon", lambda: self.platform_card_fold(c), "")
    top.addWidget(c.fold)
    ov.addLayout(top)
    c.body = QtWidgets.QWidget()
    c.body.setObjectName("scrollBody")
    bv = QtWidgets.QVBoxLayout(c.body)
    bv.setContentsMargins(0, 0, 0, 0)
    bv.setSpacing(0)
    ov.addWidget(c.body)
    ln = QtWidgets.QFrame()
    ln.setObjectName("hline")
    ln.setFixedHeight(1)
    bv.addWidget(ln)

    # ---- صاحب الحساب ----
    v = QtWidgets.QVBoxLayout()
    v.setContentsMargins(16, 14, 16, 16)
    v.setSpacing(12)
    bv.addLayout(v)
    who = QtWidgets.QHBoxLayout()
    who.setSpacing(12)
    c.pic = AccountAvatar()
    who.addWidget(c.pic)
    nv = QtWidgets.QVBoxLayout()
    nv.setSpacing(2)
    c.nm = ElideLabel("", "platformName")
    c.nm.setTextFormat(Qt.TextFormat.PlainText)
    c.nm.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
    nv.addStretch(1)
    nv.addWidget(c.nm)
    if sub is not None:
        nv.addWidget(sub, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    nv.addStretch(1)
    who.addLayout(nv, 1)
    v.addLayout(who)
    for r in rows:
        v.addWidget(r)

    # ---- أرقام الحساب ----
    box = QtWidgets.QFrame()
    box.setObjectName("cardStats")
    row = QtWidgets.QHBoxLayout(box)
    row.setContentsMargins(4, 12, 4, 12)
    row.setSpacing(0)
    c.nums = {}
    for i, (k, t) in enumerate(stats):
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
    if foot is not None:
        v.addWidget(foot)
    tab = [x for x in (state, c.sw, c.re, c.fold, sub, *rows, foot) if x is not None]  # التنقل بلوحة المفاتيح بترتيب الظهور
    for a, b in zip(tab, tab[1:]):
        QtWidgets.QWidget.setTabOrder(a, b)
    self.platform_card_folded(c, kind in (cfg.get("cards_folded") or ()))
    return c


def platform_card_folded(self, c, on):
    """شكل البطاقة: مطوية إلى سطر، أو مفتوحة."""
    c.is_folded = on
    c.body.setVisible(not on)
    c.tools.setVisible(not on)
    c.short.setVisible(on)
    tip = ("افتح بطاقة " if on else "اطوِ بطاقة ") + self.platform_ar(c.kind)
    c.fold.setToolTip(tip)
    c.fold.setAccessibleName(tip)
    c.fold.setIcon(make_icon("chev_d" if on else "chev_u", colors["muted"], 16))


def platform_card_fold(self, c):
    self.platform_card_folded(c, not c.is_folded)
    f = [k for k, x in self.platform_cards.items() if x.is_folded]
    d = load_cfg()
    d["cards_folded"] = cfg["cards_folded"] = f
    save_cfg(d)


def platform_card_row(self, icon, title, fn, tip, extra=None):
    """صف يُضغط في البطاقة: أيقونة وعنوان، ثم extra (إن وُجد) وعدد (‎.count) وسهم."""
    b = button("", "cardRow", fn, tip)
    b.setMinimumHeight(46)
    h = QtWidgets.QHBoxLayout(b)
    h.setContentsMargins(10, 0, 12, 0)
    h.setSpacing(8)
    ic, ch = QtWidgets.QLabel(), QtWidgets.QLabel()
    ic.setPixmap(make_icon(icon, colors["text"], 18).pixmap(18, 18))
    ch.setPixmap(make_icon("chev_l", colors["muted"], 14).pixmap(14, 14))
    b.count = label("", "cardCount")
    b.title = ar_label(title, "acctName")
    b.title.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Preferred)  # خط الماك أعرض
    h.addWidget(ic)
    h.addWidget(b.title)
    h.addStretch(1)
    for x in (extra, b.count, ch):
        if x is not None:
            h.addWidget(x, 0, Qt.AlignmentFlag.AlignVCenter)
    for x in b.findChildren(QtWidgets.QLabel):
        x.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return b


def build_platform_col(self, cards):
    """عمود البطاقات بجانب الألعاب: البطاقات أعلاه، وما تحتها فراغ. يُمرَّر إن لم تتسع لها النافذة."""
    col = self.platform_col = QtWidgets.QScrollArea()
    col.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    col.setWidgetResizable(True)
    col.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    col.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    col.setFixedWidth(self.PLATFORM_CARD_W + 14)  # بمحاذاة رأس الصفحة (هامشها الأيسر أصغر لشريط التمرير)
    box = QtWidgets.QWidget()
    box.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(14)
    self.platform_cards = {c.kind: c for c in cards}
    for c in cards:
        v.addWidget(c, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    v.addStretch(1)
    col.setWidget(box)
    return col


def platform_cards_fit(self):
    return self.home_page.width() >= self.PLATFORM_CARD_MIN


def platform_cards_show(self, shown):
    """shown: المنصات التي تظهر بطاقتها الآن. العمود يختفي كله إن لم تبق بطاقة أو لم تتسع لها الصفحة."""
    for k, c in self.platform_cards.items():
        c.setVisible(k in shown)
    self.platform_col.setVisible(bool(shown) and self.platform_cards_fit())


def platform_linked(self):
    """المنصات المرتبطة التي لها بطاقة، بترتيبها."""
    return [] if BIGMODE["on"] else [k for k in self.platform_cards if store_account(k)]


def platform_cards_sync(self):
    """البطاقات وزرها في رأس المكتبة: للحسابات المرتبطة فقط، والعمود يُطوى كله من الزر."""
    on = self.platform_linked()
    self.platform_chip.setVisible(bool(on))
    self.platform_cards_show(set(on) if cfg.get("steam_card", True) is not False else set())
    if on and on != getattr(self, "_chip_kinds", None):
        self._chip_kinds = on
        icon, size = brand_row_icon(on, colors["text"])
        self.platform_chip.setIcon(icon)
        self.platform_chip.setIconSize(size)
        tip = "حساب " + self.platform_ar(on[0]) if len(on) == 1 else "حساباتك: " + "، ".join(map(self.platform_ar, on))
        self.platform_chip.setToolTip(tip)
        self.platform_chip.setAccessibleName(tip)


def platform_cards_toggle(self):
    """زر الحسابات: يُظهر البطاقات أو يخفيها. في نافذة ضيقة لا تتسع لها: قائمة الحساب مباشرة."""
    if not self.platform_cards_fit():
        on = self.platform_linked()
        menus = {"steam": self.steam_persona_menu}
        opens = {k: menus.get(k) or (lambda at, k=k: self.store_card_menu(k, at)) for k in on}
        if len(on) == 1:
            opens[on[0]](self.platform_chip)
            return
        m = QtWidgets.QMenu(self)
        for k in on:
            m.addAction(brand_icon(k, colors["text"], 18), "حساب " + self.platform_ar(k), lambda k=k: opens[k](self.platform_chip))
        m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        m.popup(self.platform_chip.mapToGlobal(QtCore.QPoint(0, self.platform_chip.height() + 6)))
        return
    c = load_cfg()
    c["steam_card"] = cfg["steam_card"] = self.platform_col.isHidden()
    save_cfg(c)
    self.steam_card_sync()
    self.steam_card_tick()
    self.store_cards_sync()


def platform_card_who(self, c, name, avatar):
    """اسم الحساب وصورته المحفوظة، ولون البطاقة منها. بلا صورة: أول حرف من الاسم."""
    c.nm.setText(name)
    c.short.setText(name)
    pic = media_file(avatar) if avatar else None
    pic = pic if pic and os.path.isfile(pic) else None
    if pic != getattr(c, "pic_path", 0):
        c.pic_path = pic
        c.pic.set_image(pic, name[:1].upper())
        c.set_tone(image_tone(c.pic.pm) if c.pic.pm is not None else None)


def platform_card_fetch(self, c, work, sync, asked=False):
    """work() يجلب بيانات الحساب في الخلفية ثم sync(). asked: ضغط اللاعب زر التحديث، فيُقال له إن تعذّر."""
    if c.fetching:
        return
    c.fetching = True
    c.re.setEnabled(False)
    ar = self.platform_ar(c.kind)

    def job():
        err = ""
        try:
            work()
        except Exception as ex:  # noqa
            err = "انتهى دخول %s. ادخل من جديد من زر الحساب." % ar if store_check_state(ex, c.kind + " card") == "bad" else \
                "تعذر الوصول إلى %s الآن." % ar

        def done():
            c.fetching = False
            c.re.setEnabled(True)
            sync()
            if err and asked:
                self.toast("حساب " + ar, err, tone="warn")
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def platform_account_menu(self, c, page=None, at=None, settings=("إعدادات الحسابات", "accounts"), first=None):
    """قائمة زر الحساب. page: (النص، الرابط) لصفحة اللاعب في المنصة، إن كانت لها صفحة. first: (النص، الفعل) قبل البقية."""
    at = at or c.sw
    m = QtWidgets.QMenu(self)
    a = m.addAction(c.nm.text())
    a.setCheckable(True)
    a.setChecked(True)
    if first:
        m.addAction(*first)
    m.addAction("ادخل بحساب آخر…", lambda: self.platform_account_swap(c.kind))
    m.addSeparator()
    if page:
        m.addAction(page[0], lambda: self.open_url(page[1]))
    m.addAction(settings[0], lambda: self.show_settings(settings[1]))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(at.mapToGlobal(QtCore.QPoint(0, at.height() + 6)))


def platform_account_swap(self, kind):
    """يبدّل الحساب. GOG وEpic: الحالي يبقى حتى ينجح الدخول بالآخر. ستيم: خروج من الحالي ثم نافذة الدخول."""
    if kind in STORE_TOKENS:
        self.store_login(kind, swap=True)
        return
    if QtWidgets.QMessageBox.question(
            self, "حساب " + self.platform_ar(kind), "يخرج البرنامج من «%s» ثم تدخل بالحساب الآخر.\nألعابك المثبتة وتعريبها يبقيان كما هما."
            % self.platform_cards[kind].nm.text()) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    store_logout(kind)
    self.acct_info.pop(kind, None)
    self.accounts_after_link()
    self.store_link_dialog(kind)


# ---------- قسم المنصة في الإعدادات ----------
def platform_bg(self, work, done):
    """work() في الخلفية ثم done(النتيجة، الخطأ) في الواجهة، ولا شيء إن أُغلقت الإعدادات قبلها."""
    def job():
        res = err = None
        try:
            res = work()
        except Exception as ex:  # noqa
            err = friendly_error(ex)
            if not isinstance(ex, (RuntimeError, StoreError)):
                _diag("platform settings: %r" % ex)

        def ui():
            try:
                done(res, err)
            except RuntimeError:
                pass
        self.bridge.ui.emit(ui)
    threading.Thread(target=job, daemon=True).start()


def platform_repair(self, kind, btn, ask, work, said, after):
    """زر «إصلاح»: يسأل، ثم work() في الخلفية، ثم يقول ما حدث (said، و‎%s‎ فيه للحجم الذي تحرّر) ويعيد قراءة القسم بـ after()."""
    ar = self.platform_ar(kind)
    if QtWidgets.QMessageBox.question(self, "إصلاح " + ar, ask) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    btn.setEnabled(False)
    btn.setText("جاري الإصلاح…")

    def done(freed, err):
        btn.setEnabled(True)
        btn.setText("إصلاح")
        if err:
            self.toast("لم يُصلَح " + ar, err, "warn")
        else:
            self.toast("أُصلحت بيانات " + ar, said % fmt_size(freed) if "%s" in said else said, "ok")
        after()
    self.platform_bg(work, done)
