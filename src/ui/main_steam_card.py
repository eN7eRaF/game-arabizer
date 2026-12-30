# @arabizer-part indent=8
# ================= بطاقة حساب ستيم في المكتبة (steam_profile.py) =================
# شكلها من الأساس المشترك (main_platform.py)، وهنا ما يخص ستيم وحده
def build_steam_card(self):
    """بطاقة ستيم: حالة الظهور، الحساب ومستواه، الأصدقاء، وأرقامه. يُطوى عمودها من زر ستيم في رأس المكتبة."""
    state = button("", "cardState", self.steam_persona_menu, "كيف يراك أصدقاؤك في ستيم")
    state.setIconSize(QtCore.QSize(10, 10))
    sid = button("", "cardSid", self.steam_copy_sid, "انسخ رقم الحساب")
    sid.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    sid.setIcon(make_icon("copy", colors["muted"], 13))
    sid.setIconSize(QtCore.QSize(13, 13))
    faces = FaceRow()  # وجوه المتصلين الآن
    fr = self.platform_card_row("users", "الأصدقاء", self.steam_friends_dialog, "من المتصل من أصدقائك الآن", faces)
    c = self.steam_card = self.platform_card(
        "steam", "Steam", lambda: self.steam_card_fetch(True), self.steam_account_menu,
        (("age", "العمر"), ("games", "الألعاب"), ("hours", "وقت اللعب")), state, sid, (fr,))
    c.state, c.sid, c.fr, c.faces, c.fr_n, c.fr_t = state, sid, fr, faces, fr.count, fr.title
    self.steam_ses, self.steam_dlg = "", None
    self.steam_card_t = QtCore.QTimer(self)
    self.steam_card_t.setInterval(5000)
    self.steam_card_t.timeout.connect(self.steam_card_tick)
    self.steam_card_t.start()
    return c


def steam_card_sync(self):
    """يعرض آخر بيانات محفوظة، ويُظهر البطاقة وزرها فقط والحساب مرتبط والصفحة تتسع."""
    linked = bool(store_account("steam")) and not BIGMODE["on"]
    self.steam_chip.setVisible(linked)
    self.platform_cards_show({"steam"} if linked and cfg.get("steam_card", True) is not False else set())
    if not linked:
        return
    c, p = self.steam_card, steam_profile_cached()
    acc = store_account("steam") or {}
    self.platform_card_who(c, p.get("name") or acc.get("name") or "حساب ستيم", p.get("avatar"))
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
    self.steam_state_paint()


def steam_face(self, f):
    """صورة الصديق المحفوظة، أو None."""
    p = media_file(f["avatar"]) if f.get("avatar") else None
    return p if p and os.path.isfile(p) else None


def steam_state_paint(self):
    """شارة الظهور وزر الرأس: الحالة التي اخترتها، وتنبيه إن كانت الدردشة مغلقة (فلا يراك أحد متصلاً)."""
    c, key, ses = self.steam_card, steam_persona(), self.steam_ses
    here = steam_persona_here()
    c.state.setVisible(here)
    live = getattr(self, "steam_chat_state", "") == "ready"
    name = STEAM_PERSONA.get(key, (0, "حالة الظهور"))[1]
    dot = {"online": "ok", "away": "warn"}.get(key, "muted") if live else "muted"
    c.state.setText(" " + name)
    c.state.setIcon(dot_icon(colors[dot]))
    c.pic.set_ring(dot if here else "muted")
    self.steam_chip.setToolTip("حساب ستيم" + ("، " + (name if live else "غير متصل بالدردشة") if here else ""))
    c.note.setText("" if not here or not ses else
                   STEAM_STATES[ses] if ses == "offline_mode" else STEAM_STATES[ses] + "…" if ses in ("starting", "connecting") else
                   "تتصل بأصدقائك…" if self.steam_chat_running() and not getattr(self, "steam_chat_state", "") else
                   "تظهر لأصدقائك غير متصل حتى تفتح الدردشة." if not live else
                   # دردشة ستيم تتجاهل NotifyOneOnOneChatRequested وأنت غير مرئي (قُرئ من كودها)
                   "«غير مرئي»: تصلك الرسائل، ولا تصلك المكالمات." if key == "invisible" else "")
    c.note.setVisible(bool(c.note.text()))


def steam_card_toggle(self):
    """زر ستيم في رأس المكتبة: يُظهر البطاقة أو يطويها. في نافذة ضيقة لا تتسع لها: قائمة الحالة مباشرة."""
    if not self.platform_cards_fit():
        self.steam_persona_menu(self.steam_chip)
        return
    cfg["steam_card"] = self.platform_col.isHidden()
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
            ses = steamwin_session()[0] if steamwin_installed() else "none"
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
    if not self.steam_card.fetching:
        self._steam_card_try = time.time()

    def work():
        p = steam_profile_fetch()
        p.get("avatar") and fetch_media_file(p["avatar"])
        for f in steam_friends_online(p)[:3]:
            f.get("avatar") and fetch_media_file(f["avatar"])
    self.platform_card_fetch(self.steam_card, work, self.steam_card_sync, asked)


def steam_persona_menu(self, at=None):
    at = at or self.steam_card.state
    m = QtWidgets.QMenu(self)
    cur = steam_persona()
    if steam_persona_here():
        for k, (_n, t) in STEAM_PERSONA.items():
            a = m.addAction(t, lambda k=k: self.steam_persona_pick(k))
            a.setCheckable(True)
            a.setChecked(k == cur)
        m.addSeparator()
        m.addAction("افتح الدردشة", lambda: self.steam_chat_open())
        if self.steam_ses == "stopped":
            m.addAction("شغّل ستيم في الخلفية", self.steam_card_start)
    else:
        m.addAction("حدّث بيانات الحساب", lambda: self.steam_card_fetch(True))
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(at.mapToGlobal(QtCore.QPoint(0, at.height() + 6)))


def steam_persona_pick(self, key):
    steam_persona_set(key)
    if self.steam_chat_running():
        self.web_send(self.steam_chat_proc, cmd="persona", value=STEAM_PERSONA[key][0])
    else:
        self.steam_chat_background()
    self.steam_state_paint()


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
    sid = str(steam_profile_cached().get("sid") or "")
    self.platform_account_menu(self.steam_card, ("صفحتي في ستيم", "https://steamcommunity.com/profiles/" + sid) if sid else None)


def steam_friends_dialog(self):
    """قائمة الأصدقاء: من يلعب أولاً ثم المتصلون. الضغط على صديق يفتح محادثته."""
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
        b = button("", "cardRow", lambda s=f["sid"]: (d.accept(), self.steam_chat_open(s)), "افتح المحادثة")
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
