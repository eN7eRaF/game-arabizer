# @arabizer-part indent=8
# ================= الإعدادات: أقسامها وصفوفها وبحثها. الأسماء والترتيب والمفاتيح القديمة في library/settings_map.py =================
# كل قسم دالة تعيد قائمة مجموعاته (set_group). خيار جديد = صف في مجموعته، ومنصة جديدة = main_platform_settings.py.
def build_settings(self):
    self.set_blocks = {}  # القسم ← مجموعاته، والمنصة ← مجموعاتها: للبحث
    self._loading = True  # لا يُحفظ شيء أثناء البناء
    made = {
        "translate": self.settings_translate, "platforms": self.settings_platforms, "library": self.settings_library,
        "look": self.settings_look, "windows": self.settings_windows if os.name != "nt" else None,
        "storage": self.settings_storage, "app": self.settings_app, "help": self.settings_help}
    parts = []
    for key, title in SETTINGS_SECTIONS:
        if made[key] is None:
            continue
        try:
            blocks = made[key]()
        except Exception as ex:  # noqa: خطأ في قسم لا يمنع فتح الإعدادات
            if key == "translate":
                raise
            print("settings %s:" % key, ex)
            blocks = [label("تعذر عرض هذا القسم. أرسل تقريراً ليصلنا السبب.", "setDesc", True)]
        parts.append((key, title, blocks))
        if key != "platforms":
            self.set_blocks[key] = blocks
    return self.build_settings_shell(parts)

def cfg_switch(self, key, default, after=None, name=None):
    """مفتاح تشغيل يحفظ خياراً واحداً. after(on): ما يحدث بعد الحفظ."""
    sw = Switch()
    if name:
        sw.setObjectName(name)
    sw.setChecked(cfg.get(key, default) is not False if default else bool(cfg.get(key)))

    def save(on):
        cfg[key] = bool(on)
        save_cfg(cfg)
        if after:
            after(on)
    sw.toggled.connect(save)
    return sw

# ---------- الترجمة ----------
def settings_translate(self):
    group, srow = self.set_group, self.set_srow
    c1 = self.settings_provider()
    self.src_lang = QtWidgets.QComboBox()
    for code, name in [("auto", "تلقائي"), ("en", "الإنجليزية"), ("ja", "اليابانية"), ("zh", "الصينية"),
                       ("ko", "الكورية"), ("ru", "الروسية"), ("es", "الإسبانية"), ("fr", "الفرنسية"),
                       ("de", "الألمانية"), ("pt", "البرتغالية")]:
        self.src_lang.addItem(name, code)
    i = self.src_lang.findData(cfg.get("source_lang", "auto"))
    self.src_lang.setCurrentIndex(max(0, i))
    self.src_lang.setMinimumWidth(170)
    self.wrap = QtWidgets.QSpinBox()
    self.wrap.setRange(0, 300)
    _w0 = int(cfg.get("wrap") or 0)
    self.wrap.setValue(_w0 if _w0 >= 12 else 0)
    self.wrap.setSpecialValueText("تلقائي حسب المحرك")
    self.wrap.setToolTip("تلقائي: يُقسَّم النص الطويل على الأسطر حسب عرض نافذة الحوار في ألعاب RPG Maker.\n"
                         "أو حدد عدد الأحرف في السطر لكل الألعاب (مثلاً 40). ويمكن تغييره لكل لعبة من صفحتها.")
    self.wrap.setMinimumWidth(170)
    self.wrap.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
    self.wrap.setSuffix(" حرفاً")
    self.strip = Switch()
    self.strip.setChecked(bool(cfg.get("strip")))
    self.faithful = self.cfg_switch("faithful", True, name="faithfulTr")
    self.auto_refine = self.cfg_switch("auto_refine", False, name="autoRefine")
    self.auto_refine.setToolTip("يبدأ في الخلفية بعد التعريب وأنت تلعب، ويستهلك من حصة الخدمة اليومية. "
                                "بدونه يظهر اقتراح التحسين في صفحة اللعبة.")
    self.ai_order_btn = button("ترتيب", "pillBtn", self.ai_order_dialog)
    self.ai_order_btn.setObjectName("aiOrder")
    self.fast_first = self.cfg_switch("fast_first", True, lambda on: self.resume_refines() if on else self.pause_refine())
    self.fast_first.setToolTip("بدل انتظار ساعات: تصبح اللعبة جاهزة خلال دقائق، ويستبدل نموذجك المحلي الترجمات تدريجياً بترجمة أفضل.")
    self.live_fast = self.cfg_switch("live_fast", True)
    self.live_fast.setToolTip("النماذج المحلية تتأخر ثواني في كل جملة. يبقى نموذجك المحلي لتعريب اللعبة كاملة مسبقاً.")
    self.unity_prefill = self.cfg_switch("unity_prefill", True, name="unityPrefill")
    self.unity_prefill.setToolTip("يقرأ ملفات اللعبة دون تعديلها ويترجم ما فيها مع التعريب. "
                                  "أول مرة أبطأ لكثرة النصوص، وبعدها تُترجم الجديدة فقط.")
    blocks = [
        group("خدمة الترجمة", [c1]),
        group("جودة الترجمة", [
            srow("بلا تلطيف", "الشتائم والألفاظ الجريئة بقوتها كما كتبها المؤلف. مع Google وMicrosoft "
                 "يصحح البرنامج الواضح منها، وتجد الباقي في «مراجعة الترجمة».", self.faithful),
            srow("التحسين التلقائي", "بعد Google وMicrosoft: يحسّن الذكاء الاصطناعي الترجمة وأنت تلعب، إن كان عندك مفتاح.",
                 self.auto_refine),
            srow("ترتيب خدمات الذكاء الاصطناعي", "إن نفد رصيد خدمة أو رفضت جملة، يكمل التحسين بالتالية من خدماتك.",
                 self.ai_order_btn),
            srow("إعادة التعريب بعد تحديث اللعبة",
                 "إذا حدّث Steam أو itch.io لعبة معرّبة، يعيد تعريبها من الترجمات المحفوظة، ولا يترجم إلا الجديد.",
                 self.cfg_switch("auto_rearabize", True)),
            srow("مزامنة التعريبات بين أجهزتك", "بمفتاح «رفع التقارير إلى GitHub»: تُرفع ترجمات كل لعبة بعد تعريبها، وتُجلب على "
                 "جهازك الآخر فلا تُترجم من جديد.", self.cfg_switch("tr_sync", True))]),
        group("النص داخل اللعبة", [
            srow("طول السطر", "عدد الحروف قبل الانتقال إلى سطر جديد. التلقائي يناسب عرض نافذة الحوار، ويمكن تغييره لكل لعبة.",
                 self.wrap),
            srow("حذف التشكيل", "لخطوط الألعاب التي تعرضه بشكل سيئ.", self.strip)]),
        group("متقدم", [
            srow("ترجمة سريعة ثم تحسين", "مع النموذج المحلي: تلعب خلال دقائق، ويستبدل النموذج الترجمات تدريجياً في الخلفية.",
                 self.fast_first),
            srow("Google أثناء اللعب", "مع النموذج المحلي: ما يظهر لأول مرة وأنت تلعب يترجمه Google، فهو أسرع بكثير.",
                 self.live_fast),
            srow("ترجمة ملفات Unity مسبقاً", "القصة معرّبة من أول سطر، بلا تعديل ملفات اللعبة.", self.unity_prefill),
            srow("لغة اللعبة الأصلية", "اتركها تلقائية إلا إن أخطأ التعرّف عليها.", self.src_lang),
            srow("حالة الترجمة أثناء اللعب", self.live_lbl, None)])]
    self._loading = False
    self.load_provider_fields()
    for w in (self.key, self.base_e, self.region_e):
        w.textChanged.connect(self.save_settings)
    self.model_cb.currentTextChanged.connect(self.save_settings)
    self.local_cb.currentIndexChanged.connect(lambda *_: (self.save_settings(), self.check_local(True)))
    self.prov.currentIndexChanged.connect(self.on_prov_changed)
    self.src_lang.currentIndexChanged.connect(self.save_settings)
    self.wrap.valueChanged.connect(self.save_settings)
    self.strip.toggled.connect(self.save_settings)
    return blocks

def settings_provider(self):
    """ثلاثة اختيارات كبيرة: Google، والنموذج المحلي، وأي خدمة أخرى (قائمتها self.prov وحقولها تظهر مع اختيارها)."""
    c1 = QtWidgets.QFrame()
    c1.setObjectName("setCard")
    v1 = QtWidgets.QVBoxLayout(c1)
    v1.setContentsMargins(0, 0, 0, 0)
    v1.setSpacing(12)
    self.prov = QtWidgets.QComboBox()
    self.prov.setMaxVisibleItems(25)
    grp = None
    for k, sp in PROVIDER_SPECS.items():
        if sp["group"] != grp:
            grp = sp["group"]
            self.prov.addItem("──  " + grp + "  ──", None)
            it = self.prov.model().item(self.prov.count() - 1)
            it.setEnabled(False)
        self.prov.addItem("    " + sp["name"], k)
    self.prov.setCurrentIndex(max(1, self.prov.findData(cfg.get("provider", "google"))))
    self.prov_radios = {}
    rg = QtWidgets.QButtonGroup(c1)
    for k, t_, d_, tag_ in (("google", "Google Translate", "مجانية وسريعة، تحتاج إنترنت.", "مستحسنة"),
                            ("ollama", "Ollama على جهازك", "تعمل بلا إنترنت، وأبطأ. ينزّل البرنامج النموذج بضغطة.", ""),
                            ("other", "ذكاء اصطناعي أو خدمة أخرى", "Claude وChatGPT وGemini وغيرها بمفتاحك: أدق في الحوار "
                             "والأسماء. ومعها Microsoft وDeepL.", "")):
        b_ = ChoiceCard(t_, d_, tag_)
        rg.addButton(b_)
        v1.addWidget(b_)
        b_.clicked.connect(lambda _=False, k=k: self.prov_pick(k))
        self.prov_radios[k] = b_
    self.prov.setMinimumWidth(200)
    self.prov_desc = label("", "setDesc", True)
    self.get_key_btn = button("احصل على مفتاح", "goldLink", lambda: self.open_url(provider_spec(self.cur_prov()).get("url")))
    self.key = QtWidgets.QLineEdit()
    self.key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    self.key.setMinimumWidth(240)
    self.region_e = QtWidgets.QLineEdit(cfg.get("region", ""))
    self.region_e.setPlaceholderText("مثال: westeurope")
    self.region_e.setMinimumWidth(200)
    self.model_cb = QtWidgets.QComboBox()
    self.model_cb.setEditable(True)
    self.model_cb.setMinimumWidth(200)
    self.fetch_btn = button("جلب النماذج", "pillBtn", self.fetch_models, "جلب أحدث النماذج المتاحة من الخدمة")
    self.base_e = QtWidgets.QLineEdit()
    self.base_e.setPlaceholderText("https://.../v1")
    self.base_e.setMinimumWidth(240)

    # النموذج المحلي (Ollama): القائمة طويلة فتأخذ عرض الصف كله تحت عنوانه
    self.local_cb = QtWidgets.QComboBox()
    sug = suggest_local_model()
    for name, desc, size, need in OLLAMA_CATALOG:
        self.local_cb.addItem("%s  •  %s  •  %.1f GB  •  يحتاج %d GB ذاكرة" % (name, desc, size, need), name)
    cur_local = (cfg.get("models") or {}).get("ollama") or sug
    if self.local_cb.findData(cur_local) < 0:
        self.local_cb.addItem(cur_local, cur_local)
    self.local_cb.setCurrentIndex(max(0, self.local_cb.findData(cur_local)))
    self.local_cb.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
    self.local_btn = button("تثبيت وتجهيز", "accent", lambda: self.install_local())
    self.local_pb = ProgressLine(3)
    self.local_pb.hide()
    self.local_lbl = label("", "setDesc", True)
    local_box = QtWidgets.QWidget()
    lv = QtWidgets.QVBoxLayout(local_box)
    lv.setContentsMargins(0, 0, 0, 0)
    lv.setSpacing(DS_SPACE[1])
    lv.addWidget(self.local_cb)
    lv.addWidget(self.local_pb)
    lv.addWidget(self.local_lbl)
    self.test_lbl = label("يرسل جملة قصيرة ويعرض ردها.", "setDesc", True)
    rows_ = [
        (self.prov, self.set_row("الخدمة", self.prov_desc, self.set_ctl(self.get_key_btn, self.prov))),
        (self.key, self.set_row("مفتاح API", None, self.key)),
        (self.region_e, self.set_row("المنطقة (Region)", "اتركها فارغة للمورد العالمي.", self.region_e)),
        (self.model_cb, self.set_row("النموذج", "فارغ: يختار البرنامج نموذجاً مناسباً.", self.set_ctl(self.model_cb, self.fetch_btn))),
        (self.base_e, self.set_row("عنوان الخدمة", None, self.base_e)),
        (self.local_cb, self.set_row("النموذج المحلي", "ذاكرة جهازك %.0f غيغابايت، والمقترح لك: %s." % (total_ram_gb(), sug),
                                     self.local_btn, below=local_box)),
    ]
    self.prov_rows = dict(rows_)  # الحقل ← صفه: يظهر ويختفي حسب الخدمة المختارة
    v1.addWidget(self.set_card([r_ for _w, r_ in rows_] + [
        self.set_row("اختبار الاتصال", self.test_lbl, button("اختبار", "pillBtn", self.test_conn))]))

    return c1

# ---------- المكتبة ----------
def settings_library(self):
    group, srow = self.set_group, self.set_srow
    self.start_combo = QtWidgets.QComboBox()
    self.start_combo.setObjectName("startPage")
    self.lib_recent_sw = self.cfg_switch("lib_recent", True, lambda on: self.refresh_library())
    self.start_combo.addItems(["المكتبة", "آخر لعبة لعبتها"])
    self.start_combo.setCurrentIndex(1 if cfg.get("start_page") == "last" else 0)
    self.start_combo.currentIndexChanged.connect(
        lambda i: (cfg.__setitem__("start_page", "last" if i == 1 else "library"), save_cfg(cfg)))
    self.sgdb_e = QtWidgets.QLineEdit(cfg.get("sgdb_key", ""))
    self.sgdb_e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    self.sgdb_e.setPlaceholderText("مفتاح SteamGridDB")
    self.sgdb_e.setMinimumWidth(200)
    self.sgdb_e.textChanged.connect(lambda t: (cfg.__setitem__("sgdb_key", t.strip()), save_cfg(cfg)))
    return [
        group("العرض", [
            srow("الصفحة عند فتح البرنامج", "المكتبة، أو صفحة آخر لعبة لعبتها.", self.start_combo),
            srow("صف «آخر ما لعبت»", "ما لعبته وثبّته واكتمل تعريبه أخيراً، في صف أعلى المكتبة.", self.lib_recent_sw)]),
        group("صفحة اللعبة", [
            srow("شكل صفحة اللعبة", "مدمج: المعرض وبجانبه بطاقتا التعريب والتشغيل. لوحة معلومات: «العب» تحت المعرض ومعلومات اللعبة بجانبه.",
                 self.game_layout_combo()),
            srow("تشغيل المقطع تلقائياً", "بلا صوت بعد ثانيتين. ضغطة عليه تشغّل الصوت.", self.cfg_switch("media_autoplay", True))]),
        group("أغلفة الألعاب", [
            srow("مفتاح SteamGridDB", "مع مفتاحه المجاني يجلب البرنامج أغلفة لكل الألعاب وليس ألعاب Steam فقط، "
                 "وتختار الغلاف أو الأيقونة من قائمة أي لعبة.",
                 self.set_ctl(button("احصل على مفتاح", "goldLink", lambda: self.open_url(SGDB_KEY_URL)), self.sgdb_e)),
            srow("تحديث أغلفة كل الألعاب", "يجلبها من جديد لكل ألعاب المكتبة.",
                 button("تحديث", "pillBtn", self.refetch_all_covers))])]

# ---------- المظهر ----------
def settings_look(self):
    group, srow = self.set_group, self.set_srow
    sw_box = QtWidgets.QWidget()
    swl = QtWidgets.QHBoxLayout(sw_box)
    swl.setContentsMargins(0, 0, 0, 0)
    swl.setSpacing(8)
    self.accent_btns = {}
    for k_, pal in ACCENTS.items():
        b_ = QtWidgets.QToolButton()
        b_.setFixedSize(26, 26)
        b_.setCheckable(True)
        b_.setChecked((cfg.get("accent") or "gold") == k_)
        b_.setToolTip(ACCENT_NAMES.get(k_, k_))
        b_.setCursor(Qt.CursorShape.PointingHandCursor)
        b_.setStyleSheet("QToolButton{background:%s;border:2px solid transparent;border-radius:13px;}"
                         "QToolButton:hover{border-color:rgba(255,255,255,0.5);}"
                         "QToolButton:checked{border:2px solid %s;}" % (pal[0], "#FFFFFF"))
        b_.clicked.connect(lambda *_, k_=k_: self.set_accent(k_))
        swl.addWidget(b_)
        self.accent_btns[k_] = b_
    self.big_combo = QtWidgets.QComboBox()
    self.big_combo.addItems(["تلقائي (وضع الألعاب في Steam Deck)", "مفعّل دائماً", "متوقف"])
    self.big_combo.setCurrentIndex({"auto": 0, "on": 1, "off": 2}.get(cfg.get("big_mode", "auto"), 0))

    def big_pick(i):
        cfg["big_mode"] = ("auto", "on", "off")[i]
        save_cfg(cfg)
        self.set_big(big_wanted())
    self.big_combo.currentIndexChanged.connect(big_pick)

    def rail_hover(on):
        try:
            self.rail_fx.hover = bool(on)
        except AttributeError:
            pass
    return [
        group("الألوان", [
            srow("المظهر", "داكن أو فاتح.", button("تغيير", "pillBtn", self.toggle_theme)),
            srow("لون التمييز", "لون الأزرار الأساسية وخط التقدّم في البرنامج كله.", sw_box),
            srow("إضاءة الغلاف", "الخلفية تأخذ لون الغلاف أو المشهد المعروض.", self.cfg_switch("ambient", False))]),
        group("الواجهة", [
            srow("تمديد الشريط الجانبي", "وهو مطوي: تظهر أسماء الأقسام حين تقف عليه بالفأرة.",
                 self.cfg_switch("rail_hover", False, rail_hover)),
            srow("أصوات الواجهة", "نقرة خفيفة عند التنقل، ونغمة عند اكتمال التعريب.", self.cfg_switch(
                "ui_sounds", True, lambda on: on and getattr(qt_gui, "snd", None) and qt_gui.snd.play("chime"))),
            srow("الشاشة الكبيرة", "واجهة مكبّرة بملء الشاشة تُدار بيد التحكم، للتلفاز وSteam Deck. تفتحها وتغلقها بالمفتاح F11.", self.big_combo)])]

# ---------- ألعاب Windows (على macOS وLinux) ----------
def settings_windows(self):
    srow = self.set_srow
    self.runner = QtWidgets.QComboBox()
    for k, t in WIN_RUNNERS:
        if k == "gamehub" and sys.platform != "darwin":
            continue
        self.runner.addItem(t, k)
    _wr = cfg.get("win_runner", "")
    self.runner.setCurrentIndex(max(0, self.runner.findData("" if _wr == "auto" else _wr)))
    wrows = [srow("التشغيل عبر", "التطبيق الذي يشغّل ألعاب Windows (.exe). إن لم تحدد شيئاً سألك البرنامج عند أول "
                  "تشغيل، ولكل لعبة اختيارها من إعداداتها.", self.runner)]
    if IS_LINUX and find_protons():  # نسخة Proton لكل ألعاب ويندوز (ولكل لعبة نسختها من صفحتها)
        self.proton_ver = self.proton_combo(cfg.get("win_proton"))
        self.proton_ver.currentIndexChanged.connect(lambda *_: (cfg.__setitem__("win_proton", self.proton_ver.currentData()),
                                                                 save_cfg(cfg), self.update_runner_status()))
        wrows.append(srow("نسخة Proton", "لكل ألعاب Windows، ولكل لعبة نسختها من إعداداتها.", self.proton_ver))
    self.runner_app_lbl = label(os.path.basename(cfg.get("win_runner_app") or "") or "لم يُختر.", "setDesc", True)
    wrows.append(srow("تطبيق آخر", self.runner_app_lbl, button("اختيار تطبيق…", "pillBtn", self.pick_runner_app)))
    self.runner_found = label("", "setDesc", True)
    wrows.append(srow("المكتشف على جهازك", self.runner_found, None))
    self.runner.currentIndexChanged.connect(lambda *_: (cfg.__setitem__("win_runner", self.runner.currentData()),
                                                         save_cfg(cfg), self.update_runner_status()))
    self.update_runner_status()
    blocks = [self.set_group("المشغّل", wrows)]
    if not WINE_HIDDEN:
        blocks.append(self.set_group("إن واجهت مشكلة", [srow(
            "إصلاح Wine", "يفحص Wine ويثبّته إن لم يكن موجوداً، ويصلح مشاكله الشائعة خطوة بخطوة.",
            button("إصلاح", "pillBtn", lambda: self.wine_doctor_ui()))]))
    return blocks

# ---------- البرنامج والتحديثات ----------
def settings_app(self):
    group, srow = self.set_group, self.set_srow
    reset = srow("إعادة ضبط الإعدادات", "ترجع كل الإعدادات لقيمها الأصلية. تبقى مكتبتك وترجماتك ومفاتيحك.",
                 button("إعادة ضبط", "dangerPill", self.settings_reset_ui))
    danger = group("إعادة الضبط", [reset])
    danger.card.setObjectName("dangerCard")
    return [
        group("التحديث", [
            srow("الإصدار", "معرّب الألعاب %s" % VERSION, button("فحص التحديث", "pillBtn", self.check_update_now)),
            srow("التحديث التلقائي", "يفحص GitHub عند الفتح وكل 10 دقائق، ويخبرك حين يجهز إصدار أحدث.",
                 self.cfg_switch("auto_update", True)),
            srow("ملاحظات التحديث", "ما تغيّر في كل إصدار.", button("عرض", "pillBtn", lambda: self.settings_open("notes")))]),
        group("عن البرنامج", [
            srow("صفحة المشروع", "الكود والإصدارات على GitHub.",
                 button("فتح", "pillBtn", lambda: self.open_url("https://github.com/%s" % SHARED_REPO))),
            srow("جولة الترحيب", "الشاشات التعريفية التي تظهر أول مرة.", button("عرض", "pillBtn", lambda: setattr(
                self, "_onb", Onboarding(self.centralWidget(), lambda: None))))]),
        danger]

# ---------- المساعدة والخصوصية ----------
def settings_help(self):
    group, srow = self.set_group, self.set_srow
    tok = QtWidgets.QLineEdit(cfg.get("gh_report_token") or "")
    tok.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    tok.setPlaceholderText("مفتاح GitHub (github_pat_…)")
    tok.setMinimumWidth(200)
    tok.editingFinished.connect(lambda: (cfg.__setitem__("gh_report_token", tok.text().strip()), save_cfg(cfg),
                                         self.statusBar().showMessage("✔ حُفظ مفتاح رفع التقارير", 5000)))
    self.tel_cb = self.cfg_switch("telemetry", True)
    # الشاشة الكبيرة بيد التحكم: النموذج يحتاج لوحة مفاتيح، فيبقى الإرسال بضغطة
    self.report_now = group("إرسال سريع", [srow(
        "إرسال تقرير بلا كتابة", "تقرير فيه السجلات ومعلومات النظام، بلا اسمك ولا حساباتك ولا مفاتيحك.",
        button("إرسال تقرير", "pillBtn", lambda: self.report_ui(None)))])
    set_off(self.report_now, "mode", True)
    return [self.report_now] + self.build_support_section() + [
        group("السجلات", [srow("سجلات البرنامج", "مجلد السجلات وتقارير الرجوع التلقائي.", button(
            "فتح", "pillBtn", lambda: self.open_folder(os.path.join(CACHE_DIR, "logs"))))]),
        group("الخصوصية", [
            srow("إرسال تقارير الأخطاء تلقائياً",
                 "حين يتعطل البرنامج أو يتعذر تعريب يصل الخطأ للمطوّر: نوعه ومكانه، والإصدار والنظام واسم اللعبة. "
                 "بلا مفاتيحك ولا كلمات مرورك، ومسارات جهازك تُخفى.", self.tel_cb),
            srow("رفع التقارير إلى GitHub",
                 "ضع مفتاحاً يكتب على مستودع التقارير الخاص (%s) فقط، فيرتفع كل تقرير وحده." % REPORT_REPO, tok)])]

# ---------- الصف والبطاقة والمجموعة ----------
def set_row(self, title, desc, control, below=None, icon=None):
    """صف الإعداد، المكوّن الأساسي في لغة التصميم: عنوان، شرح، وعنصر تحكم واحد في الطرف.
    desc نص ثابت أو QLabel يتغير نصه (حالة حساب مثلاً). below: محتوى عريض تحت العنوان بعرض الصف. icon: QLabel قبل العنوان."""
    f = QtWidgets.QFrame()
    f.setObjectName("setRow")
    f.title = title
    fv = QtWidgets.QVBoxLayout(f)
    fv.setContentsMargins(0, 15, 0, 15)
    fv.setSpacing(DS_SPACE[2])
    hl = QtWidgets.QHBoxLayout()
    hl.setSpacing(DS_SPACE[3])
    fv.addLayout(hl)
    if icon is not None:
        hl.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(3)
    tv.addWidget(ar_label(title, "setTitle"))
    if isinstance(desc, QtWidgets.QLabel):
        desc.setObjectName("setDesc")
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
        tv.addWidget(desc)
    elif desc:
        tv.addWidget(ar_label(desc, "setDesc", True))
    hl.addLayout(tv, 1)
    if control is not None:
        if isinstance(control, QtWidgets.QCheckBox):
            control.setAccessibleName(title)
            switch_only(control)
            control.setCursor(Qt.CursorShape.PointingHandCursor)
        hl.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
    if below is not None:
        fv.addWidget(below)
    return f

def set_srow(self, title, desc, control, below=None, icon=None):
    """صف في الإعدادات العامة: مثل set_row ويدخل وحده في بحث الإعدادات."""
    f = self.set_row(title, desc, control, below, icon)
    f.setProperty("setting", title)
    return f

def acct_icons_sync(self):
    """شعارات المنصات في «المنصات» بلون المظهر الحالي."""
    for kind, lb in (getattr(self, "acct_icons", None) or {}).items():
        try:
            lb.setPixmap(brand_icon(kind, colors["text"], 20).pixmap(20, 20))
        except RuntimeError:
            return

def set_card(self, rows):
    """مجموعة صفوف إعداد في بطاقة واحدة."""
    c = QtWidgets.QFrame()
    c.setObjectName("setCard")
    cv = QtWidgets.QVBoxLayout(c)
    cv.setContentsMargins(0, 0, 0, 0)
    cv.setSpacing(0)
    for r in rows:
        cv.addWidget(r)
    return c

def set_ctl(self, *widgets):
    """عناصر تحكم متجاورة تُعامل كعنصر واحد في صف الإعداد (حقل وزرّه مثلاً)."""
    w = QtWidgets.QWidget()
    h = QtWidgets.QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(DS_SPACE[1])
    for x in widgets:
        h.addWidget(x)
    return w

def set_group(self, title, rows, action=None):
    """مجموعة إعدادات: عنوانها (ومعه فعل اختياري في طرفه) فوق صفوفها. w.card: بطاقة الصفوف."""
    w = QtWidgets.QWidget()
    w.setProperty("group", title)
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(DS_SPACE[1])
    h = QtWidgets.QHBoxLayout()
    h.addWidget(label(title, "setGroup"), 1)
    if action is not None:
        h.addWidget(action)
    v.addLayout(h)
    w.card = self.set_card(rows)
    v.addWidget(w.card)
    return w

# ---------- الهيكل: قائمة الأقسام وصفحاتها ----------
SETTINGS_INTRO = {
    "translate": "تُستعمل لكل لعبة جديدة، ويمكنك تغييرها لكل لعبة من صفحتها.",
    "platforms": "ادخل بحساباتك لتظهر ألعابك في المكتبة وتثبّت غير المثبتة منها بضغطة. الدخول من صفحة المنصة الرسمية: "
                 "البرنامج لا يرى كلمة المرور ولا يحفظها، ويحفظ رمز الدخول فقط على جهازك."}

def settings_page(self, key, title, blocks, action=None):
    """صفحة قسم: عنوانه، ثم مجموعاته صفوفاً يفصلها خط رفيع بعرض 640."""
    sc = QtWidgets.QScrollArea()
    sc.setWidgetResizable(True)
    sc.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QtWidgets.QWidget()
    body.setObjectName("scrollBody")
    bv = QtWidgets.QVBoxLayout(body)
    bv.setContentsMargins(0, 4, 0, 40)
    bv.setSpacing(DS_SPACE[5])
    head = QtWidgets.QHBoxLayout()
    head.addWidget(label(title, "setH1"), 1)
    if action is not None:
        head.addWidget(action)
    bv.addLayout(head)
    if key in self.SETTINGS_INTRO:
        bv.addWidget(label(self.SETTINGS_INTRO[key], "setDesc", True))
    for b in blocks:
        bv.addWidget(b)
    bv.addStretch(1)
    body.setMaximumWidth(820 if key == "storage" else 640)
    sc.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignAbsolute)
    sc.setWidget(body)
    return sc

def build_settings_shell(self, parts):
    """عنوان كبير، قائمة أقسام يميناً، وبجانبها القسم المفتوح."""
    main_ = self

    class SetPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            wide = self.width() >= 900
            pv.setContentsMargins(48 if wide else 28, 36, 48 if wide else 28, 0)
            hl.setSpacing(56 if wide else 28)
            nav.setFixedWidth((280 if BIGMODE["on"] else 200) if wide else 180)
            main_.set_find.setVisible(self.height() >= 560)
    page = self.set_page = SetPage()
    pv = QtWidgets.QVBoxLayout(page)
    pv.setSpacing(20)
    pv.addWidget(label("الإعدادات", "pageH1"))
    hl = QtWidgets.QHBoxLayout()
    pv.addLayout(hl, 1)
    nav = QtWidgets.QFrame()
    nav.setObjectName("setNav")
    nv = QtWidgets.QVBoxLayout(nav)
    nv.setContentsMargins(0, 0, 0, 16)
    nv.setSpacing(2)
    self.set_find = QtWidgets.QLineEdit()
    self.set_find.setObjectName("setFind")
    self.set_find.setPlaceholderText("ابحث في الإعدادات…")
    self.set_find.setClearButtonEnabled(True)
    nv.addWidget(self.set_find)
    self.set_none = label("لا يوجد إعداد بهذا الاسم.", "setDesc", True)
    self.set_none.hide()
    nv.addWidget(self.set_none)
    nv.addSpacing(8)
    self.set_stack = QtWidgets.QStackedWidget()
    keep = self.set_stack.sizePolicy()
    keep.setRetainSizeWhenHidden(True)  # بحث بلا نتيجة يخفي القسم ولا يحرّك القائمة
    self.set_stack.setSizePolicy(keep)
    grp = QtWidgets.QButtonGroup(nav)
    self.set_nav, self.set_index = {}, {}  # القسم ← زره، والصفحة ← مكانها في set_stack
    for key, title, blocks in parts:
        b = self.set_nav[key] = QtWidgets.QPushButton(title)
        b.setObjectName("setNavBtn")
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # النقر لا يترك القسم السابق مظللاً
        b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        grp.addButton(b)
        nv.addWidget(b)
        self.set_index[key] = self.set_stack.addWidget(self.settings_page(key, title, blocks))
        # toggled: يعمل بالفأرة ولوحة المفاتيح وأدوات الوصول (VoiceOver يبدّل الزر ولا «ينقره»)
        b.toggled.connect(lambda on, k=key: on and self.settings_open(k))
        b.clicked.connect(lambda _=False, k=key: self.settings_open(k))  # القسم مفتوح على صفحة داخله: يرجع إليه
    nv.addSpacing(DS_SPACE[3])
    self.set_else = self.settings_else()
    nv.addWidget(self.set_else)
    nv.addStretch(1)
    self.set_pill = SlidePill(nav, list(self.set_nav.values()))
    hl.addWidget(nav)
    hl.addWidget(self.set_stack, 1)
    keys = list(self.set_nav) + list(SETTINGS_PLATFORMS) + list(SETTINGS_PAGES) + list(SETTINGS_OLD)
    self.set_secs = {k: (lambda k=k: self.settings_open(k)) for k in keys}  # كل مفتاح يفتح قسماً، والقديم منها كذلك
    self.set_find.textChanged.connect(self.settings_find)
    self.settings_open(cfg.get("settings_sec") if cfg.get("settings_sec") in self.set_secs else "translate")
    return page

def settings_open(self, key):
    """يفتح قسماً أو منصة أو صفحة داخل قسم، بمفتاحه الجديد أو القديم."""
    if getattr(self, "_set_opening", False):
        return
    key = SETTINGS_OLD.get(key, key)
    sec = "platforms" if key in SETTINGS_PLATFORMS else SETTINGS_PAGES[key][0] if key in SETTINGS_PAGES else key
    if key == "notes" and "notes" not in self.set_index:  # صفوف كثيرة: تُبنى حين تُطلب
        back = button("رجوع", "pillBtn", lambda: self.settings_open("app"))
        self.set_index["notes"] = self.set_stack.addWidget(self.settings_page(
            "notes", SETTINGS_PAGES["notes"][1], [self.build_patch_notes_section()], back))
    self._set_opening = True
    try:
        self.set_nav[sec].setChecked(True)
    finally:
        self._set_opening = False
    if key in SETTINGS_PLATFORMS:
        self.settings_platform(key)
    i = self.set_index[key if key in SETTINGS_PAGES else sec]
    changed = self.set_stack.currentIndex() != i
    self.set_stack.setCurrentIndex(i)
    cfg["settings_sec"] = self.set_plat if sec == "platforms" else key
    if changed and self.set_page.isVisible():  # انتقال ناعم بين الأقسام
        self.fade_in(self.set_stack.currentWidget().widget(), DS_MOTION["base"])
    if sec == "storage":
        self.storage_refresh()
    elif sec == "platforms":
        self.store_settings_load()
        if self.set_plat == "steam":
            self.steam_settings_load()
            self.steam_refresh()  # حالته الآن، لا بعد أول دورة للمؤقت
    elif sec == "help":
        set_off(self.report_now, "mode", not BIGMODE["on"])
        self.report_form_games()
        self.report_history()

def show_settings(self, key):
    self.go(3)
    if key in getattr(self, "set_secs", {}):
        self.settings_open(key)

# ---------- البحث ----------
def settings_else(self):
    """ما ليس في الإعدادات بل في صفحة «ترجمة الشاشة»: البحث يدل عليه."""
    w = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(DS_SPACE[2])
    w.said = label("", "setDesc", True)
    v.addWidget(w.said)
    w.go = button("فتح «ترجمة الشاشة»", "pillBtn", lambda: self.go(PAGE_SCREEN))
    v.addWidget(w.go, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    w.hide()
    return w

def settings_find(self, q):
    """يبقي الأقسام والمجموعات والصفوف التي فيها الكلمة، وينتقل إلى أول قسم مطابق. يجد «ستيم» كما يجد Steam."""
    q = settings_norm(q.strip())

    def words(w):
        t = [x.text() for k in (QtWidgets.QLabel, QtWidgets.QAbstractButton) for x in w.findChildren(k)]
        return settings_norm(" ".join(t + [x.placeholderText() for x in w.findChildren(QtWidgets.QLineEdit)]))

    def rows_of(w):
        return [r for r in w.findChildren(QtWidgets.QFrame, "setRow") if r.property("setting")]

    def sift(blocks, whole):
        any_ = False
        for b in blocks:
            all_ = not q or whole or q in settings_norm(b.property("group") or "")
            rows = rows_of(b)
            hits = [all_ or q in words(r) for r in rows]
            for r, on in zip(rows, hits):
                set_off(r, "find", not on)
            on = all_ or any(hits) or (not rows and q in words(b))
            set_off(b, "find", not on)
            any_ = any_ or on
        return any_
    names = dict(SETTINGS_SECTIONS)
    plats = [k for k in SETTINGS_PLATFORMS if sift(self.set_blocks.get(k, ()), q in settings_norm(
        names["platforms"] + " " + STORE_NAMES[k]))]
    first = None
    for key, b in self.set_nav.items():
        hit = bool(plats) if key == "platforms" else sift(self.set_blocks[key], q in settings_norm(names[key]))
        b.setVisible(hit)
        if hit and first is None:
            first = key
    for k, b in self.plat_seg.btns.items():
        b.setVisible(k in plats)
    for k in plats:  # الخيار موجود لكنه يظهر بعد الدخول: يبقى صف الدخول ظاهراً
        bl = self.set_blocks[k]
        if all(b.isHidden() for b in bl):
            for w in [bl[0]] + rows_of(bl[0]):
                set_off(w, "find", False)
    titles = [r.title for r in self.screen_card.findChildren(QtWidgets.QFrame, "setRow")
              if q in settings_norm(r.title) or first is None and q in words(r)] if q and hasattr(self, "screen_card") else []
    if titles:
        self.set_else.said.setText("في صفحة «ترجمة الشاشة»: %s." % "، ".join(titles[:3]))
    self.set_else.setVisible(bool(titles))
    self.set_none.setVisible(first is None and not titles)
    self.set_stack.setVisible(first is not None)
    if not q:
        return
    named = [k for k in plats if q in settings_norm(STORE_NAMES[k])] + [k for k in self.set_nav if q in settings_norm(names[k])]
    if plats and self.set_plat not in plats:
        self.settings_platform(plats[0])
    if len(q) > 1 and named:  # اسم قسم أو منصة: يُفتح هو لا أول قسم يذكره
        self.settings_open(named[0])
    elif first is not None and not any(b.isChecked() and not b.isHidden() for b in self.set_nav.values()):
        self.settings_open(first)

def update_runner_status(self):
    found = detect_runners()
    names = dict(WIN_RUNNERS)
    parts = [("✔ " if k in found else "✘ ") + "\u2068%s\u2069" % names[k].split(" (")[0]
             for k in (["gamehub", "builtin"] if sys.platform == "darwin" else ["proton"] if IS_LINUX else []) + ["crossover"]
             + ([] if WINE_HIDDEN else ["wine"])]
    k, _ = pick_runner(cfg.get("win_runner", ""), cfg.get("win_runner_app"), cfg.get("win_proton"))
    self.runner_found.setText("   ".join(parts) + ("   ←  المختار: " + runner_name(k, None, cfg) if k else
                                                   "   ←  لم تختر بعد؛ سيسألك البرنامج عند أول تشغيل"))

def pick_runner_app(self):
    start = "/Applications" if sys.platform == "darwin" else os.path.expanduser("~")
    f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر التطبيق الذي يشغّل ألعاب Windows", start,
                                                 "تطبيقات (*.app);;كل الملفات (*)")
    if f:
        cfg.update(win_runner_app=f, win_runner="custom")
        save_cfg(cfg)
        self.runner_app_lbl.setText(os.path.basename(f))
        self.runner.setCurrentIndex(max(0, self.runner.findData("custom")))
        self.update_runner_status()
