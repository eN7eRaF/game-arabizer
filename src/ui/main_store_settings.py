# @arabizer-part indent=8
# ================= الإعدادات ← المنصات ← GOG وEpic Games وitch.io: مكان التثبيت، ولغة الألعاب، والحفظ السحابي، والإصلاح =================
def store_groups(self, kind, s):
    """صفوف المنصة لقالب platform_section. تظهر بعد الدخول بالحساب."""
    srow, nm = self.set_srow, STORE_NAMES[kind]
    s.where = label("", "setDesc", True)
    s.where.setTextFormat(Qt.TextFormat.PlainText)
    rows = [srow("مكان التثبيت", s.where, button("تغيير", "pillBtn", lambda: self.store_root_pick(kind)))]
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
    out = {
        "install": rows,
        "fix": [srow("إصلاح بيانات " + nm, "إن لم تظهر ألعابك أو صورها: يجلب القائمة والصور من جديد. لا يمس حسابك ولا ألعابك "
                     "ولا حفظك.", s.fix)]}
    if kind in STORE_TOKENS:  # itch.io بلا حفظ سحابي
        s.cloud = Switch()
        s.cloud.setObjectName(kind + "Cloud")
        s.cloud.setAccessibleName("الحفظ السحابي لألعاب " + nm)
        s.cloud.setChecked(store_cloud_on(kind))
        s.cloud.toggled.connect(lambda on: self.store_cloud_toggle(kind, on))
        out["cloud"] = [
            srow("الحفظ السحابي", "ينقل حفظ ألعابك بين أجهزتك عبر حساب %s، في الألعاب التي تدعمه: ينزل قبل اللعب ويُرفع "
                       "بعده. إن اختلف حفظ جهازين سألك أيهما يبقى، وما يُستبدل تُحفظ منه نسخة. هذا الخيار لهذا الجهاز وحده." % nm,
                 s.cloud)]
    return out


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
