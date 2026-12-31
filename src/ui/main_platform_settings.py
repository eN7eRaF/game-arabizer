# @arabizer-part indent=8
# ================= الإعدادات ← المنصات: شريط يبدّل بينها، وقالب واحد لكل منصة =================
# القالب: الحساب، ثم التثبيت، ثم الحفظ السحابي، ثم خيارات المنصة، ثم «إن واجهت مشكلة». ما لا تدعمه المنصة لا يظهر.
# منصة جديدة: مفتاحها في SETTINGS_PLATFORMS، ومجموعاتها في platform_section.
def settings_platforms(self):
    self.store_set, self.plat_boxes, self.acct_icons = {}, {}, {}
    self.set_plat = cfg.get("settings_sec") if cfg.get("settings_sec") in SETTINGS_PLATFORMS else SETTINGS_PLATFORMS[0]
    self.plat_seg = segment([(k, STORE_NAMES[k]) for k in SETTINGS_PLATFORMS], self.settings_open)
    bar = QtWidgets.QWidget()
    h = QtWidgets.QHBoxLayout(bar)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(self.plat_seg)
    h.addStretch(1)
    for k in SETTINGS_PLATFORMS:
        box = self.plat_boxes[k] = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(DS_SPACE[5])
        try:
            self.set_blocks[k] = self.platform_section(k)
        except Exception as ex:  # noqa: خطأ في منصة لا يخفي بقية المنصات
            print("settings %s:" % k, ex)
            self.set_blocks[k] = [label("تعذر عرض إعدادات %s. أرسل تقريراً ليصلنا السبب." % STORE_NAMES[k], "setDesc", True)]
        for b in self.set_blocks[k]:
            v.addWidget(b)
        box.setVisible(False)
    self.settings_platform(self.set_plat)
    self.store_settings_load()
    self.acct_icons_sync()
    return [bar] + list(self.plat_boxes.values())


def settings_platform(self, kind):
    """يعرض منصة واحدة تحت الشريط."""
    self.set_plat = kind
    for k, box in self.plat_boxes.items():
        if k != kind:
            box.hide()
    if self.plat_boxes[kind].parentWidget() is not None:
        self.plat_boxes[kind].show()
    self.plat_seg.last = kind  # تبديل من البرنامج لا ضغطة
    self.plat_seg.btns[kind].setChecked(True)


def platform_section(self, kind):
    """مجموعات منصة واحدة بترتيب القالب."""
    s = self.store_set[kind] = types.SimpleNamespace()
    nm = STORE_NAMES[kind]
    s.acc = label("", "setDesc", True)
    s.acc.setTextFormat(Qt.TextFormat.PlainText)
    s.enter = button("دخول", "accentPill", lambda: self.store_link_dialog(kind))
    s.swap = button("تغيير الحساب", "pillBtn", lambda: self.platform_account_swap(kind))
    s.out = button("خروج", "dangerPill", lambda: self.account_toggle(kind))
    ic = self.__dict__.setdefault("acct_icons", {})[kind] = QtWidgets.QLabel()
    ic.setFixedWidth(26)
    acc = self.set_group("الحساب", [self.set_srow("حسابك في " + nm, s.acc, self.set_ctl(s.enter, s.swap, s.out), icon=ic)])
    own = self.steam_groups() if kind == "steam" else self.store_groups(kind, s) if kind in self.STORE_CARDS else {}
    s.more = [self.set_group(title, own[k]) for k, title in (
        ("install", "التثبيت"), ("cloud", "الحفظ السحابي"), ("own", "خيارات " + nm), ("fix", "إن واجهت مشكلة")) if own.get(k)]
    return [acc] + s.more


ACCOUNT_STATES = {"ok": "متصل.", "bad": "انتهت الجلسة. ألعابك المثبتة تعمل كالمعتاد.", "net": "تعذر الوصول إلى %s الآن."}

def store_settings_load(self):
    """حالة كل حساب ومكان التثبيت كما هما الآن، ولون الحالة في الشريط."""
    dots = {}
    for kind, s in getattr(self, "store_set", {}).items():
        if not hasattr(s, "more"):
            continue
        acc, key = store_account(kind), (self.acct_info.get(kind) or ("",))[0]
        try:
            name = ((self.acct_info.get(kind) or ("", ""))[1:] or ("",))[0] or (acc or {}).get("name") or ""
            n = len(store_owned_cached(kind)) if acc and kind != "f95" else 0
            state = "جارٍ التحقق…" if not key and getattr(self, "_acct_checking", False) else \
                self.ACCOUNT_STATES.get(key, self.ACCOUNT_STATES["ok"]).replace("%s", STORE_NAMES[kind])
            if key == "net" and kind == "f95":
                state += " قد يكون محجوباً لديك، فجرّب مع VPN. دخولك محفوظ."
            t = "لم تدخل بعد. ادخل لترى ألعابك هنا وتنزّلها من البرنامج."
            if acc:
                t = ("\u2068%s\u2069، " % name if name else "") + state + (
                    " " + ar_n(n, "لعبة واحدة", "لعبتان", "ألعاب", "لعبة") + " في حسابك." if n else "")
                if kind == "steam" and sys.platform == "darwin":  # الدخول الموحّد: تنزيل ألعاب Windows بالحساب نفسه
                    t += "\nتنزيل ألعاب Windows: " + ("جاهز." if steamcmd_user() else "يطلب الدخول عند أول تنزيل.")
            s.acc.setText("\u200f" + t)
            s.enter.setText("ادخل من جديد" if acc else "دخول")
            s.enter.setVisible(not acc or key == "bad")
            s.swap.setVisible(bool(acc) and key != "bad")
            s.out.setVisible(bool(acc))
            if hasattr(s, "where"):
                s.where.setText("\u2068%s\u2069" % install_root_name(self.install_root_last(kind)))
            on = bool(acc) if kind != "steam" else hasattr(getattr(self, "steam_set", None), "cloud") or steam_agent_known()
            for g in s.more:
                set_off(g, "account", not on)
            dots[kind] = (None if not acc else "warn" if key in ("bad", "net") else "ok", state if acc else "لم تدخل بعد")
        except RuntimeError:  # أُغلقت صفحتها
            continue
    for kind, (tone, state) in dots.items():
        b = getattr(self, "plat_seg", None) and self.plat_seg.btns.get(kind)
        if b:
            b.setIcon(dot_icon(colors[tone], 8, 5) if tone else QtGui.QIcon())
            b.setIconSize(QtCore.QSize(13, 8))
            b.setToolTip(state)
            b.setAccessibleDescription(state)
