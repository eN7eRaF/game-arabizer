# @arabizer-part indent=8
# ================= الأساس المشترك للمنصات: بطاقة الحساب في المكتبة، وأعمال قسم الإعدادات =================
# كل منصة تعطي ما عندها فقط (حالة، سطر تحت الاسم، صفوف، أرقام)، وما لا تعطيه لا يظهر له مكان.
# ستيم: main_steam_card.py وmain_steam_settings.py
PLATFORM_CARD_W = 300
PLATFORM_CARD_MIN = 1000  # عرض صفحة المكتبة الذي تتسع عنده البطاقات بجانب الألعاب
PLATFORM_AR = {"steam": "ستيم"}  # اسم المنصة داخل جملة عربية؛ وغيرها باسمه في STORE_NAMES


def platform_ar(self, kind):
    return self.PLATFORM_AR.get(kind) or STORE_NAMES[kind]


def platform_card(self, kind, title, refresh, account, stats, state=None, sub=None, rows=()):
    """بطاقة حساب. refresh وaccount: زرا الرأس. stats: [(المفتاح، العنوان)]. state وsub وrows: عناصر المنصة إن كان عندها."""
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
    top.setSpacing(4)
    logo = QtWidgets.QLabel()
    logo.setPixmap(brand_icon(kind, colors["text"], 20).pixmap(20, 20))
    top.addWidget(logo)
    top.addSpacing(4)
    top.addWidget(label(title, "acctName"))
    top.addStretch(1)
    if state is not None:
        top.addWidget(state)
    for k, icon, tip, fn in (("sw", "swap", "الحساب", account), ("re", "refresh", "حدّث بيانات الحساب", refresh)):
        b = button("", "cardIcon", fn, tip)
        b.setAccessibleName(tip)
        b.setIcon(make_icon(icon, colors["muted"], 16))
        setattr(c, k, b)
        top.addWidget(b)
    ov.addLayout(top)
    ln = QtWidgets.QFrame()
    ln.setObjectName("hline")
    ln.setFixedHeight(1)
    ov.addWidget(ln)

    # ---- صاحب الحساب ----
    v = QtWidgets.QVBoxLayout()
    v.setContentsMargins(16, 14, 16, 16)
    v.setSpacing(12)
    ov.addLayout(v)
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
    tab = [x for x in (state, c.sw, c.re, sub, *rows) if x is not None]  # التنقل بلوحة المفاتيح بترتيب الظهور
    for a, b in zip(tab, tab[1:]):
        QtWidgets.QWidget.setTabOrder(a, b)
    return c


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
    """عمود البطاقات بجانب الألعاب: البطاقات أعلاه، وما تحتها فراغ."""
    col = self.platform_col = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(col)
    v.setContentsMargins(14, 0, 0, 0)  # بمحاذاة رأس الصفحة (هامشها الأيسر أصغر لشريط التمرير)
    v.setSpacing(14)
    self.platform_cards = {c.kind: c for c in cards}
    for c in cards:
        v.addWidget(c)
    v.addStretch(1)
    return col


def platform_cards_fit(self):
    return self.home_page.width() >= self.PLATFORM_CARD_MIN


def platform_cards_show(self, shown):
    """shown: المنصات التي تظهر بطاقتها الآن. العمود يختفي كله إن لم تبق بطاقة أو لم تتسع لها الصفحة."""
    for k, c in self.platform_cards.items():
        c.setVisible(k in shown)
    self.platform_col.setVisible(bool(shown) and self.platform_cards_fit())


def platform_card_who(self, c, name, avatar):
    """اسم الحساب وصورته المحفوظة، ولون البطاقة منها. بلا صورة: أول حرف من الاسم."""
    c.nm.setText(name)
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


def platform_account_menu(self, c, page=None):
    """قائمة زر الحساب. page: (النص، الرابط) لصفحة اللاعب في المنصة، إن كانت لها صفحة."""
    m = QtWidgets.QMenu(self)
    a = m.addAction(c.nm.text())
    a.setCheckable(True)
    a.setChecked(True)
    m.addAction("ادخل بحساب آخر…", lambda: self.platform_account_swap(c))
    m.addSeparator()
    if page:
        m.addAction(page[0], lambda: self.open_url(page[1]))
    m.addAction("إعدادات الحسابات", lambda: self.show_settings("accounts"))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(c.sw.mapToGlobal(QtCore.QPoint(0, c.sw.height() + 6)))


def platform_account_swap(self, c):
    """يبدّل الحساب: خروج من الحالي ثم نافذة الدخول."""
    if QtWidgets.QMessageBox.question(
            self, "حساب " + self.platform_ar(c.kind), "يخرج البرنامج من «%s» ثم تدخل بالحساب الآخر.\nألعابك المثبتة وتعريبها يبقيان كما هما."
            % c.nm.text()) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    store_logout(c.kind)
    self.acct_info.pop(c.kind, None)
    self.accounts_after_link()
    self.store_link_dialog(c.kind)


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
    """زر «إصلاح»: يسأل، ثم work() في الخلفية، ثم يقول كم تحرّر (said فيه ‎%s للحجم) ويعيد قراءة القسم بـ after()."""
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
            self.toast("أُصلحت بيانات " + ar, said % fmt_size(freed), "ok")
        after()
    self.platform_bg(work, done)
