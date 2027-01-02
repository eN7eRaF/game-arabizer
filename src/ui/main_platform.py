# @arabizer-part indent=8
# ================= الأساس المشترك للمنصات: بطاقة الحساب في المكتبة، وأعمال قسم الإعدادات =================
# كل منصة تعطي ما عندها فقط (حالة، سطر تحت الاسم، صفوف، أرقام)، وما لا تعطيه لا يظهر له مكان.
# ستيم: main_steam_card.py وmain_steam_settings.py. وGOG: main_store_card.py وmain_store_settings.py
PLATFORM_CARD_W = 300
PLATFORM_CARD_MIN = 1000  # عرض صفحة المكتبة الذي تتسع عنده البطاقات بجانب الألعاب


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
    for k, icon, tip, fn in (("sw", "swap", "الحساب", account), ("re", "refresh", "تحديث بيانات الحساب", refresh)):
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
    tip = ("افتح بطاقة " if on else "اطوِ بطاقة ") + STORE_NAMES[c.kind]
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
    """البطاقات لمن ارتبط حسابه ولم يُخفها اللاعب، وزر الحسابات في رأس المكتبة، ولوحته إن كانت مفتوحة."""
    on = self.platform_linked()
    hide = cards_hidden(cfg, list(self.platform_cards))
    self.platform_cards_show({k for k in on if k not in hide})
    self.platform_chip.setVisible(bool(on))
    if on:
        self.platform_chip.set_accounts([(k, self.account_key(k)) for k in on], self.accounts_picture(on))
    gl = getattr(self, "_glass", None)
    if isinstance(gl, AccountsPanel):
        QtCore.QTimer.singleShot(0, gl.sync)  # بعد أن يأخذ الزر مكانه الجديد


def account_key(self, kind):
    """حال الاتصال بالحساب: ok، أو bad (يحتاج دخولاً)، أو net، أو فارغ (لم يُتحقق بعد)."""
    return (self.acct_info.get(kind) or ("",))[0]


def accounts_picture(self, kinds):
    """صورة الحساب المحفوظة على الجهاز: Steam أولاً، ثم أول حساب له صورة. None إن لم توجد."""
    for k in kinds:
        u = steam_profile_cached().get("avatar") if k == "steam" else (store_account(k) or {}).get("avatar")
        f = media_file(u) if u else None
        if f and os.path.isfile(f):
            return f
    return None


def accounts_open(self):
    """زر الحسابات: لوحة فيها كل حساب وحاله، وإظهار بطاقته بجانب المكتبة."""
    if not self.glass_close(self.platform_chip):
        self._glass = AccountsPanel(self.centralWidget(), self.platform_chip, self)


def account_menu_open(self, kind):
    """قائمة حساب واحد تحت زر الحسابات."""
    self.glass_close()
    at = self.platform_chip
    self.steam_account_menu(at) if kind == "steam" else self.store_card_menu(kind, at)


def account_line(self, kind):
    """(اسم الحساب، عدد ألعابه أو None إن لم يُعرف بعد)."""
    acc = store_account(kind) or {}
    if kind == "steam":
        p = steam_profile_cached()
        return p.get("name") or acc.get("name") or "", p.get("games")
    return acc.get("name") or "", (self.store_nums.get(kind) or {}).get("games") if store_list_time(kind) else None


def platform_card_hide(self, kind, hide):
    """يُظهر بطاقة منصة بجانب المكتبة أو يخفيها، ويحفظ ذلك."""
    d, kinds = load_cfg(), list(self.platform_cards)
    for c in (cfg, d):
        cards_hidden_put(c, kinds, kind, hide)
    save_cfg(d)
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
    ar = STORE_NAMES[c.kind]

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


def platform_account_menu(self, c, page=None, at=None, first=None):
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
    m.addAction("إعدادات " + STORE_NAMES[c.kind], lambda: self.show_settings(c.kind))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(at.mapToGlobal(QtCore.QPoint(0, at.height() + 6)))


def platform_account_swap(self, kind):
    """يبدّل الحساب. GOG وEpic Games وitch.io: الحالي يبقى حتى ينجح الدخول بالآخر. ستيم: خروج من الحالي ثم نافذة الدخول."""
    if kind in STORE_LOGINS:
        self.store_login(kind, swap=True)
        return
    if QtWidgets.QMessageBox.question(
            self, "حساب " + STORE_NAMES[kind], "يخرج البرنامج من «%s» ثم تدخل بالحساب الآخر.\nألعابك المثبتة وتعريبها يبقيان كما هما."
            % ((store_account(kind) or {}).get("name") or STORE_NAMES[kind])) != QtWidgets.QMessageBox.StandardButton.Yes:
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
    ar = STORE_NAMES[kind]
    if QtWidgets.QMessageBox.question(self, "إصلاح " + ar, ask) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    btn.setEnabled(False)
    btn.setText("جارٍ الإصلاح…")

    def done(freed, err):
        btn.setEnabled(True)
        btn.setText("إصلاح")
        if err:
            self.toast("لم يُصلَح " + ar, err, "warn")
        else:
            self.toast("أُصلحت بيانات " + ar, said % fmt_size(freed) if "%s" in said else said, "ok")
        after()
    self.platform_bg(work, done)
