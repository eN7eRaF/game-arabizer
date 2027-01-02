# @arabizer-part indent=8
# ================= «مجانية الآن»: أول ما في شريط المتاجر. ضغطة التأكيد في صفحة المتجر الرسمية من اللاعب دائماً =================
def build_free_page(self):
    class FreePage(QtWidgets.QWidget):
        def resizeEvent(self, ev):  # هوامش صفحة المتجر نفسها
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            outer.setContentsMargins(m - 14, DS_SPACE[4], m, 0)
    self.free_at, self.free_games, self.free_busy, self.free_hero, self.free_claimed = 0, [], False, None, None
    self.prime_at, self.prime_games, self.prime_busy, self.prime_row = 0, [], False, None
    page = FreePage()
    outer = QtWidgets.QVBoxLayout(page)
    scroll = QtWidgets.QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QtWidgets.QWidget()
    body.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(body)
    v.setContentsMargins(14 if sys.platform == "darwin" else 4, 0, 0, 40)
    v.setSpacing(DS_SPACE[4])
    scroll.setWidget(body)
    outer.addWidget(scroll)
    h = QtWidgets.QHBoxLayout()
    h.setSpacing(12)
    h.addWidget(label("Epic Games", "pageH1"))
    self.free_sub = ar_label("", "pageSub")
    h.addWidget(self.free_sub, 1)
    self.free_login = button("دخول", "pillBtn", lambda: self.store_link_dialog("epic"), "ادخل بحسابك في Epic Games")
    h.addWidget(self.free_login)
    v.addLayout(h)
    self.free_box = QtWidgets.QVBoxLayout()
    v.addLayout(self.free_box)
    self.free_msg = ar_label("", "muted", True)
    v.addWidget(self.free_msg)
    self.free_retry = button("أعد المحاولة", "accentPill", lambda: self.free_load(True))
    v.addWidget(self.free_retry, 0, Qt.AlignmentFlag.AlignLeft)
    h = QtWidgets.QHBoxLayout()
    h.setSpacing(12)
    h.setContentsMargins(0, DS_SPACE[4], 0, 0)
    h.addWidget(ar_label("مع اشتراك Prime", "pageH1"))
    self.prime_sub = ar_label("", "pageSub")
    h.addWidget(self.prime_sub, 1)
    h.addWidget(button("افتح صفحة Amazon", "pillBtn", lambda: self.open_url(PRIME_PAGE)))
    v.addLayout(h)
    self.prime_box = QtWidgets.QVBoxLayout()
    v.addLayout(self.prime_box)
    v.addStretch(1)
    self.free_say("")
    return page


def free_say(self, msg, retry=False):
    self.free_msg.setText("\u200f" + msg)
    self.free_msg.setVisible(bool(msg))
    self.free_retry.setVisible(retry)


def free_load(self, force=False):
    """عند فتح الصفحة: القائمة المحفوظة، وتُجلب إن مر عليها نصف ساعة."""
    self.free_sync()
    self.prime_load()
    if self.free_busy or not force and time.time() - self.free_at < SHOP_FRONT_AGE:
        return
    self.free_busy = True
    self.free_say("" if self.free_games else "جارٍ جلب الألعاب…")

    def job():
        new, err = None, None
        try:
            new = epic_free_games()
        except Exception as ex:  # noqa
            err = ex
            _diag("epic free: %r" % ex)

        def done():
            self.free_busy = False
            if err is None:
                self.free_at, self.free_games = time.time(), new
                self.free_render()
            elif not self.free_games:
                self.free_say("تعذر جلب القائمة: " + friendly_error(err), True)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def free_render(self):
    if self.free_hero is not None:
        self.free_hero.hide()
        self.free_hero.deleteLater()
        self.free_hero = None
    self.free_sync(False)
    if self.free_games:
        self.free_hero = ShopHero(self, self.free_games)
        self.free_box.addWidget(self.free_hero)
    self.free_say("" if self.free_games else "لا لعبة مجانية في Epic Games الآن.")


def prime_load(self):
    """قائمة Prime تُقرأ من صفحة Amazon العامة في الخلفية، مرة كل ست ساعات. إن تعذرت يبقى زر الصفحة وحده."""
    if self.prime_busy or time.time() - self.prime_at < 6 * 3600 or not self.web_ready(ask=False):
        return
    self.prime_busy, got = True, []

    def end(_crashed, _n):
        self.prime_busy = False
        try:
            new = prime_games(got[0] if got else "")
        except ValueError:
            new = []
        if new:
            self.prime_at, self.prime_games = time.time(), new
            self.prime_render()
        else:
            self.prime_at = time.time() - 6 * 3600 + SHOP_FRONT_AGE  # لا محاولة مع كل فتح للصفحة
            _diag("prime page: no games read")
            self.free_sync()
    self.web_spawn({"url": PRIME_PAGE, "js": PRIME_JS}, lambda ev: ev.get("text") and got.append(ev["text"]), end, flag="--read")
    self.free_sync()


def prime_render(self):
    if self.prime_row is not None:
        self.prime_row.hide()
        self.prime_row.deleteLater()
    self.prime_row = ShopRow([PrimeCard(self, g) for g in self.prime_games], "prime")
    self.prime_box.addWidget(self.prime_row)
    self.free_sync()


def free_sync(self, draw=True):
    """ما انتهى وقته يختفي، وما في حسابك يأخذ حاله وزره من مكتبتك."""
    if getattr(self, "free_sub", None) is None:
        return
    on, now = bool(store_account("epic")), (self.free_claimed or {}).get("g") or {"shop": ""}
    self.free_sub.setText("\u200f" + (
        "فُتحت «\u2068%s\u2069» في متصفحك: اضغط Get وأكّد الطلب، ثم ارجع إلى هنا" % now["title"] if now["shop"] == "epic" else
        "ما تأخذه يبقى لك، ويظهر في مكتبتك" if on else "ما تأخذه يبقى لك. ادخل بحسابك لتظهر ألعابك هنا"))
    self.free_login.setVisible(not on)
    self.prime_sub.setText("\u200f" + (
        "فُتحت «\u2068%s\u2069» في متصفحك. بعد تفعيل رمزها ارجع إلى هنا" % now["title"] if now["shop"] == "prime" else
        "جارٍ قراءة القائمة…" if self.prime_busy and not self.prime_games else
        "تأخذ الرمز من Amazon، ثم تفعّله في منصة اللعبة" if self.prime_games else "ألعاب كل شهر في صفحة Amazon"))
    for g in self.prime_games:
        g["key"] = free_owned_key(g, self.stores_games) or "prime:" + g["id"]
    if self.prime_row is not None:
        for c in self.prime_row.cards:
            c.sync()
    live = [g for g in self.free_games if g["until"] > time.time()]
    if draw and len(live) != len(self.free_games):
        self.free_games = live
        return self.free_render()
    for g in self.free_games:
        g["key"] = free_owned_key(g, self.stores_games) or "epic-free:" + g["id"]
    if draw and self.free_hero is not None:
        self.free_hero.sync()
        for c in self.free_hero.thumbs:
            c.update()


def free_claim(self, g, url=""):
    """صفحة اللعبة الرسمية (أو url: صفحة تفعيل رمزها) في متصفح الجهاز، والطلب كله فيها من اللاعب. المتصفح المدمج لا يصلح هنا: يدخل اللاعب بحسابه ثم
    يرفضه فحص «لست روبوتاً» من Epic (تجربة حقيقية على Mac في 5.228.0)، ولا نتجاوز هذا الفحص."""
    if self.free_claimed is None:
        QtWidgets.QApplication.instance().applicationStateChanged.connect(self.free_back)
    self.free_claimed = {"g": g, "until": time.time() + 3600, "at": time.time(), "busy": False,
                         "store": "epic" if g["shop"] == "epic" else g["on"] or "amazon"}
    self.open_url(url or g["url"])
    self.free_sync()


def free_back(self, state):
    """عاد اللاعب إلى البرنامج بعد فتح المتصفح: تُجلب قائمة حسابه، ومنها وحدها نعرف هل أُضيفت اللعبة. يتكرر مع كل عودة
    حتى تظهر أو تمر ساعة."""
    c = self.free_claimed
    if state != Qt.ApplicationState.ApplicationActive or c is None or c["busy"]:
        return
    if time.time() > c["until"]:
        return self.free_claim_over()
    if time.time() - c["at"] < 5 or not store_account(c["store"]):
        return
    c["busy"] = True

    def job():
        all_ = None
        try:
            store_owned(c["store"], True)
            all_ = store_all()
        except Exception as ex:  # noqa
            _diag("%s after claim: %r" % (c["store"], ex))

        def done():
            c.update(busy=False, at=time.time())
            if all_ is None or self.free_claimed is not c:
                return
            self.stores_populate(all_)
            self.free_sync()
            x = self.stores_games.get(free_owned_key(c["g"], self.stores_games))
            if x is not None:
                self.free_claim_over()
                self.toast("صارت «%s» لك" % c["g"]["title"], "في مكتبتك، «غير مثبتة».", "ok", (("تنزيل وتثبيت", lambda: self.store_action(x)),))
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def free_claim_over(self):
    self.free_claimed = None
    QtWidgets.QApplication.instance().applicationStateChanged.disconnect(self.free_back)
    self.free_sync()
