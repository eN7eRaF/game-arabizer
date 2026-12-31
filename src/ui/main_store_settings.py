# @arabizer-part indent=8
# ================= الإعدادات ← GOG وEpic Games: الحساب، ومكان التثبيت، ولغة الألعاب، والإصلاح =================
def store_section(self, kind):
    """بطاقات القسم. بلا حساب مرتبط يبقى صف الدخول وحده."""
    if not hasattr(self, "store_set"):
        self.store_set = {}
    s = self.store_set[kind] = types.SimpleNamespace()
    srow, nm = self.set_srow, STORE_NAMES[kind]
    s.acc = label("", "setDesc", True)
    s.acc.setTextFormat(Qt.TextFormat.PlainText)
    s.enter = button("دخول", "accentPill", lambda: self.store_link_dialog(kind))
    s.swap = button("بدّل الحساب", "pillBtn", lambda: self.platform_account_swap(kind))
    s.out = button("خروج", "dangerPill", lambda: self.account_toggle(kind))
    out = [self.set_group("الحساب", [srow("حسابك في " + nm, s.acc, self.set_ctl(s.enter, s.swap, s.out))])]
    s.where = label("", "setDesc", True)
    s.where.setTextFormat(Qt.TextFormat.PlainText)
    rows = [] if kind == "epic" else [srow("مكان التثبيت", s.where, button("غيّره…", "pillBtn", lambda: self.store_root_pick(kind)))]
    if kind == "gog":
        s.lang = QtWidgets.QComboBox()
        s.lang.setObjectName("gogLang")
        s.lang.setAccessibleName("لغة الألعاب")
        s.lang.setMinimumWidth(180)
        for k, t in GOG_LANGS:
            s.lang.addItem(t, k)
        s.lang.setCurrentIndex(max(0, s.lang.findData(gog_lang())))
        s.lang.currentIndexChanged.connect(self.gog_lang_pick)
        rows.append(srow("لغة الألعاب", "اللغة التي تنزل بها اللعبة ثم تُعرّب، لما تثبّته من الآن. الإنجليزية أدق للترجمة، "
                         "وتنزل بها اللعبة إن لم تتوفر لغتك.", s.lang))
    s.fix = button("إصلاح", "pillBtn", lambda: self.store_repair_ui(kind))
    keep = []
    if kind == "gog":
        s.cloud = Switch()
        s.cloud.setObjectName("gogCloud")
        s.cloud.setAccessibleName("الحفظ السحابي لألعاب GOG")
        s.cloud.setChecked(gog_cloud_on())
        s.cloud.toggled.connect(self.gog_cloud_toggle)
        keep = [self.set_group("الحفظ", [srow(
            "الحفظ السحابي", "ينقل حفظ ألعابك بين أجهزتك عبر حساب GOG، في الألعاب التي تدعمه: ينزل قبل اللعب ويُرفع بعده. "
            "إن اختلف حفظ جهازين سألك أيهما يبقى، وما يُستبدل تُحفظ منه نسخة. هذا الخيار لهذا الجهاز وحده.", s.cloud)])]
    s.more = ([self.set_group("التثبيت", rows)] if rows else []) + keep + [self.set_group("إن واجهت مشكلة", [
        srow("إصلاح بيانات " + nm, "إن لم تظهر ألعابك أو صورها: يجلب القائمة والصور من جديد. لا يمس حسابك ولا ألعابك ولا حفظك.",
             s.fix)])]
    self.store_settings_load()
    return out + s.more


def store_settings_load(self):
    """حالة الحساب ومكان التثبيت كما هما الآن."""
    for kind, s in getattr(self, "store_set", {}).items():
        if not hasattr(s, "more"):
            continue
        acc, key = store_account(kind), (self.acct_info.get(kind) or ("",))[0]
        try:
            name = (acc or {}).get("name") or ""
            n = len(store_owned_cached(kind)) if acc else 0
            state = {"bad": "انتهت الجلسة. ألعابك المثبتة تعمل كالمعتاد.", "net": "تعذر الوصول إلى %s الآن." % STORE_NAMES[kind],
                     "ok": "متصل."}.get(key, "مرتبط.")
            s.acc.setText("\u200f" + (("\u2068%s\u2069، " % name if name else "") + state + (
                " " + ar_n(n, "لعبة واحدة", "لعبتان", "ألعاب", "لعبة") + " في حسابك." if n else "")
                if acc else "لم تدخل بعد. ادخل لترى ألعابك هنا وتنزّلها من البرنامج."))
            s.enter.setText("ادخل من جديد" if acc else "دخول")
            s.enter.setVisible(not acc or key == "bad")
            s.swap.setVisible(bool(acc) and key != "bad")
            s.out.setVisible(bool(acc))
            s.where.setText("\u2068%s\u2069" % install_root_name(self.install_root_last(kind)))
            for g in s.more:
                g.setVisible(bool(acc))
        except RuntimeError:  # أُعيد بناء الإعدادات
            return


def store_root_pick(self, kind):
    p = QtWidgets.QFileDialog.getExistingDirectory(self, "أين تُثبَّت ألعاب %s؟" % STORE_NAMES[kind], self.install_root_last(kind))
    if not p:
        return
    p = os.path.abspath(p)
    if not os.access(p, os.W_OK):
        self.toast("اختر مجلداً آخر", "لا يستطيع البرنامج الكتابة في هذا المجلد.", "warn")
        return
    self.install_root_use(kind, p)
    self.store_settings_load()
    self.statusBar().showMessage("تُثبَّت ألعاب %s الجديدة في: %s" % (STORE_NAMES[kind], install_root_name(p)), 6000)


def gog_lang_pick(self, _i):
    c = load_cfg()
    c["gog_lang"] = cfg["gog_lang"] = self.store_set["gog"].lang.currentData()
    save_cfg(c)


def store_repair_ui(self, kind):
    nm = STORE_NAMES[kind]

    def after():
        self.acct_info.pop(kind, None)
        self.store_card_fetch(kind)
    self.platform_repair(kind, self.store_set[kind].fix, "إصلاح بيانات %s الآن؟\nيجلب قائمة ألعابك وصورها من جديد. حسابك وألعابك كما هي." % nm,
                         lambda: store_repair(kind), "وصلت قائمة ألعابك من جديد، والصور تُجلب حين تظهر في المكتبة.", after)
