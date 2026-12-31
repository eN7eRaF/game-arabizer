# @arabizer-part indent=8
# ================= بطاقة حساب المتجر (GOG وEpic Games وitch.io وAmazon Games) في المكتبة (store_card.py) =================
# شكلها من الأساس المشترك (main_platform.py). لا يظهر فيها إلا ما تعطيه المنصة: الاسم والصورة وأرقام الألعاب
STORE_CARDS = ("gog", "epic", "itch", "amazon")
STORE_PICS = ("gog", "itch")  # منصات تعطي صورة الحساب. غيرها: أول حرف من الاسم
STORE_CARD_AGE = 3600  # ثوانٍ: قائمة أقدم منها تُجلب من جديد والبطاقة ظاهرة
STORE_CARD_STATE = {"ok": ("متصل", "ok"), "bad": ("انتهت الجلسة", "warn"), "net": ("لا اتصال", "muted"), "": ("جارٍ التحقق", "muted")}


def build_store_cards(self):
    self.store_cards, self.store_nums, self._store_try = {}, {}, {}
    for kind in self.STORE_CARDS:
        st, sub = QtWidgets.QLabel(), ar_label("", "cardNumKey")
        st.setObjectName("cardPill")
        again = button("ادخل من جديد", "accent", lambda k=kind: self.store_link_dialog(k))
        c = self.store_cards[kind] = self.platform_card(
            kind, STORE_NAMES[kind].replace(" Games", ""), lambda k=kind: self.store_card_fetch(k, True), lambda k=kind: self.store_card_menu(k),
            (("games", "الألعاب"), ("here", "المثبتة"), ("ar", "المعرّبة")), sub=sub, foot=again)
        c.tools.layout().insertWidget(0, st)
        c.state, c.sub, c.again = st, sub, again
    self.store_count_t = QtCore.QTimer(self)  # دفعة تحديثات للمكتبة = عدّ واحد
    self.store_count_t.setSingleShot(True)
    self.store_count_t.setInterval(400)
    self.store_count_t.timeout.connect(self.store_counts_run)
    self.store_card_t = QtCore.QTimer(self)
    self.store_card_t.setInterval(5000)
    self.store_card_t.timeout.connect(self.store_cards_tick)
    self.store_card_t.start()
    return list(self.store_cards.values())


def store_cards_sync(self):
    """يعرض ما هو محفوظ: الاسم والصورة والحالة وعمر القائمة والأرقام. بلا إنترنت."""
    if not getattr(self, "platform_cards", None) or not getattr(self, "store_cards", None):
        return
    self.platform_cards_sync()
    for kind in self.platform_linked():
        if kind not in self.store_cards:
            continue
        c, acc, nm = self.store_cards[kind], store_account(kind) or {}, STORE_NAMES[kind]
        key = (self.acct_info.get(kind) or ("",))[0]
        name = acc.get("name") or "حساب " + nm
        self.platform_card_who(c, name, acc.get("avatar"))
        text, tone = self.STORE_CARD_STATE[key]
        c.state.setText(text)
        for w in (c.state, c.short):
            set_tone(w, "warn" if key == "bad" else None)
        c.short.setText(text if key == "bad" else name)
        c.pic.set_ring(tone)
        t = store_list_time(kind)
        c.sub.setText("\u200f" + ("حُدّثت القائمة: " if key in ("ok", "") else "آخر قائمة محفوظة: ") + fmt_ago(t) if t else "")
        c.sub.setVisible(bool(t))
        c.note.setText("\u200f" + {"bad": "ألعابك المثبتة تعمل كالمعتاد. ادخل من جديد لتنزيل الألعاب وتحديثها.",
                                   "net": "تعذر الوصول إلى %s الآن. نعيد المحاولة وحدنا." % nm}.get(key, ""))
        c.note.setVisible(key in ("bad", "net"))
        c.again.setVisible(key == "bad")
        n = self.store_nums.get(kind)
        for k, w in c.nums.items():
            w.setText("\u200f" + ("{:,}".format(n[k]) if n and t else "—"))


def store_counts_soon(self):
    if getattr(self, "store_cards", None) and any(k in self.store_cards for k in self.platform_linked()):
        self.store_count_t.start()


def store_counts_run(self):
    """يعدّ ألعاب الحساب والمثبت والمعرّب منها في الخلفية (يقرأ مجلدات المتاجر كلها)."""
    if getattr(self, "_store_counting", False):
        self.store_count_t.start()
        return
    self._store_counting = True
    kinds = [k for k in self.platform_linked() if k in self.store_cards]

    def job():
        try:
            res = store_counts(kinds)
        except Exception as ex:  # noqa
            _diag("store counts: %r" % ex)
            res = {}

        def done():
            self._store_counting = False
            self.store_nums.update(res)
            self.store_cards_sync()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def store_cards_tick(self):
    """والبطاقة ظاهرة: يجلب القائمة إن قدمت، ويعيد المحاولة كل دقيقتين إن انقطع الاتصال."""
    for kind, c in self.store_cards.items():
        if not c.isVisible() or not store_account(kind) or getattr(self, "_acct_checking", False):
            continue
        key, now = (self.acct_info.get(kind) or ("",))[0], time.time()
        if key == "bad" or now - self._store_try.get(kind, 0) < 120:
            continue
        if key == "net" or now - store_list_time(kind) > self.STORE_CARD_AGE or (
                kind in self.STORE_PICS and "avatar" not in (store_account(kind) or {})):
            self.store_card_fetch(kind)


def store_card_fetch(self, kind, asked=False):
    """يجلب الاسم والصورة وقائمة الألعاب في الخلفية، والحالة تتبع النتيجة."""
    c, res = self.store_cards[kind], []
    if c.fetching:
        return
    self._store_try[kind] = time.time()

    def work():
        try:
            store_owned(kind, True)
        except Exception as ex:  # noqa
            res.append(store_check_state(ex))
            raise
        res.append("ok")
        try:  # القائمة وصلت: الصورة وحدها تنتظر
            store_profile_fetch(kind)
            pic = (store_account(kind) or {}).get("avatar")
            pic and fetch_media_file(pic)
        except Exception as ex:  # noqa
            _diag("%s profile: %r" % (kind, ex))

    def sync():
        acc = store_account(kind)
        if acc and res:
            self.acct_info[kind] = (res[0], acc.get("name") if res[0] == "ok" else None)
        self.accounts_side_update()
        if acc and res[:1] == ["ok"]:  # قائمة جديدة: تُقرأ في الخلفية، والبطاقة تُحدَّث وأنت تتصفح
            self._stores_scan_t = 0
            self.stores_scan()
    self.platform_card_fetch(c, work, sync, asked)


def store_card_menu(self, kind, at=None):
    acc = store_account(kind) or {}
    url = acc.get("url") if kind == "itch" else acc.get("name") and "https://www.gog.com/u/" + urllib.parse.quote(acc["name"])
    page = ("حسابي في Epic Games", "https://www.epicgames.com/account/personal") if kind == "epic" else \
        ("صفحة Amazon Games", "https://gaming.amazon.com/home") if kind == "amazon" else \
        ("صفحتي في " + STORE_NAMES[kind], url) if url else None
    first = ("ادخل من جديد", lambda: self.store_link_dialog(kind)) if (self.acct_info.get(kind) or ("",))[0] == "bad" else None
    self.platform_account_menu(self.store_cards[kind], page, at, first)
