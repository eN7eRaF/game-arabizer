# @arabizer-part indent=8
# ================= «مجانية الآن»: أول ما في شريط المتاجر. ضغطة التأكيد في صفحة المتجر الرسمية من اللاعب دائماً =================
def build_free_page(self):
    class FreePage(QtWidgets.QWidget):
        def resizeEvent(self, ev):  # هوامش صفحة المتجر نفسها
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            outer.setContentsMargins(m - 14, DS_SPACE[4], m, 0)
    self.free_at, self.free_games, self.free_busy, self.free_hero, self.free_claimed = 0, [], False, None, None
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


def free_sync(self, draw=True):
    """ما انتهى وقته يختفي، وما في حسابك يأخذ حاله وزره من مكتبتك."""
    if getattr(self, "free_sub", None) is None:
        return
    on = bool(store_account("epic"))
    self.free_sub.setText("\u200f" + ("ما تأخذه يبقى لك، ويظهر في مكتبتك" if on else "ما تأخذه يبقى لك. ادخل بحسابك لتظهر ألعابك هنا"))
    self.free_login.setVisible(not on)
    live = [g for g in self.free_games if g["until"] > time.time()]
    if draw and len(live) != len(self.free_games):
        self.free_games = live
        return self.free_render()
    mine = {g["ns"]: k for k, g in self.stores_games.items() if g["store"] == "epic" and g.get("ns")}
    for g in self.free_games:
        g["key"] = mine.get(g["ns"]) or "epic-free:" + g["id"]
    if draw and self.free_hero is not None:
        self.free_hero.sync()


def free_claim(self, g):
    """صفحة اللعبة الرسمية في المتصفح المدمج. الدخول وتاريخ الميلاد والتأكيد من اللاعب، والبرنامج لا يضغط شيئاً في الصفحة."""
    if not self.web_ready():
        return
    self.free_claimed = g
    pr = getattr(self, "free_proc", None)
    if self.web_alive(pr):
        self.web_send(pr, cmd="open", url=g["url"])
        return
    self.web_dls = getattr(self, "web_dls", {})
    self.web_dl_window("free_proc", {"mode": "shop", "url": g["url"], "home": EPIC_FREE_PAGE, "title": "Epic Games", "size": [1200, 860],
                                     "note": "اضغط Get ثم أكّد الطلب، وأغلق النافذة"}, "Epic Games", on_end=self.free_claim_end)


def free_claim_end(self):
    """أُغلقت الصفحة: تُجلب قائمة الحساب من جديد، ومنها وحدها نعرف هل أُضيفت اللعبة."""
    g, self.free_claimed = self.free_claimed, None
    if g is None or not store_account("epic"):
        return

    def job():
        try:
            store_owned("epic", True)
            all_ = store_all()
        except Exception as ex:  # noqa
            _diag("epic after claim: %r" % ex)
            return

        def done():
            self.stores_populate(all_)
            x = self.stores_games.get(g["key"])
            if x is not None:
                self.toast("صارت «%s» لك" % g["title"], "في مكتبتك، «غير مثبتة».", "ok", (("تنزيل وتثبيت", lambda: self.store_action(x)),))
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()
