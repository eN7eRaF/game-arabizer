# @arabizer-part indent=8
# ================= صفحة المراجعة =================
def build_editor(self):
    page = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(page)
    v.setContentsMargins(24, 20, 24, 16)
    v.setSpacing(10)
    hdr = QtWidgets.QHBoxLayout()
    self.ed_title = label("مراجعة الترجمة", "h1")
    hdr.addWidget(self.ed_title, 1)
    self.ed_stats = label("", "muted")
    hdr.addWidget(self.ed_stats)
    v.addLayout(hdr)

    tb = QtWidgets.QHBoxLayout()
    self.search = QtWidgets.QLineEdit()
    self.search.setPlaceholderText("🔍 ابحث في الأصل أو الترجمة...  (Ctrl+F)")
    self.search.setClearButtonEnabled(True)
    self.search.textChanged.connect(lambda t: (self.fmodel.set(text=t), self.update_stats()))
    tb.addWidget(self.search, 2)
    self.filter_cb = QtWidgets.QComboBox()
    self.filter_cb.addItems(["كل النصوص", "غير المترجمة", "المترجمة", "مشاكل الوسوم ⚠", "🚩 المُبلّغ عنها (F8)"])
    self.filter_cb.setToolTip("🚩: الجمل التي ضغطت عليها F8 داخل اللعبة لأنها غلط. تختفي من القائمة بعد تعديلها.")
    self.filter_cb.currentIndexChanged.connect(lambda i: (self.fmodel.set(mode=i), self.update_stats()))
    tb.addWidget(self.filter_cb)
    tb.addWidget(button("🌐 ترجمة المحدد", None, self.translate_selected, "ترجمة الأسطر المحددة آلياً من جديد"))
    tb.addWidget(button("ترجمة الناقص", None, self.translate_missing, "ترجمة كل ما لم يُترجم بعد"))
    tb.addWidget(button("🔁 بحث واستبدال", None, self.find_replace))
    more = QtWidgets.QToolButton()
    more.setText("⋯ المزيد")
    more.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
    menu = QtWidgets.QMenu(more)
    menu.addAction("تصدير CSV (للترجمة في Excel)", lambda *_: self.export_csv())
    menu.addAction("استيراد CSV", lambda *_: self.import_csv())
    menu.addSeparator()
    menu.addAction("فتح ملفات نصوص يدوياً...", lambda *_: self.open_manual())
    menu.addAction("مسح الترجمات المحددة", lambda *_: self.clear_selected())
    more.setMenu(menu)
    tb.addWidget(more)
    self.save_btn = button("💾 حفظ على اللعبة", "accent", self.save_to_game, "Ctrl+S")
    tb.addWidget(self.save_btn)
    v.addLayout(tb)

    split = QtWidgets.QSplitter(Qt.Orientation.Vertical)
    self.model = TextModel()
    self.model.edited.connect(self.mark_dirty)
    self.fmodel = FilterModel()
    self.fmodel.setSourceModel(self.model)
    self.table = QtWidgets.QTableView()
    self.table.setModel(self.fmodel)
    self.table.setAlternatingRowColors(True)
    self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
    self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.DoubleClicked
                               | QtWidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
    self.table.verticalHeader().hide()
    hh = self.table.horizontalHeader()
    hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
    hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
    hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
    hh.setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
    self.table.selectionModel().currentRowChanged.connect(self.on_row)
    split.addWidget(self.table)

    det = card()
    dv = QtWidgets.QVBoxLayout(det)
    dv.setContentsMargins(14, 10, 14, 10)
    dh = QtWidgets.QHBoxLayout()
    dh.addWidget(label("النص الأصلي", "muted"))
    dh.addStretch(1)
    self.tok_lbl = label("", "muted")
    dh.addWidget(self.tok_lbl)
    dv.addLayout(dh)
    self.d_src = QtWidgets.QPlainTextEdit()
    self.d_src.setReadOnly(True)
    self.d_src.setMaximumHeight(70)
    self.d_src.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    dv.addWidget(self.d_src)
    dv.addWidget(label("الترجمة — Ctrl+Enter للحفظ والانتقال للتالي", "muted"))
    self.d_tr = QtWidgets.QPlainTextEdit()
    self.d_tr.setMaximumHeight(90)
    dv.addWidget(self.d_tr)
    db = QtWidgets.QHBoxLayout()
    db.addWidget(button("✔ حفظ والتالي", "accent", self.detail_save))
    db.addWidget(button("🌐 ترجمة آلية", None, self.detail_auto))
    db.addWidget(button("نسخ الأصل", None, lambda: self.d_tr.setPlainText(self.d_src.toPlainText())))
    db.addStretch(1)
    dv.addLayout(db)
    sc = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Return"), self.d_tr)
    sc.setContext(Qt.ShortcutContext.WidgetShortcut)
    sc.activated.connect(lambda *_: self.detail_save())
    split.addWidget(det)
    split.setStretchFactor(0, 4)
    split.setStretchFactor(1, 1)
    v.addWidget(split, 1)
    self.ed_split = split
    # حالات فارغة: لا لعبة مفتوحة / البحث لا يطابق شيئاً
    self.empty_ed = empty_state("book", "لا توجد لعبة مفتوحة للمراجعة",
                                "افتح صفحة لعبة معرّبة واختر «مراجعة الترجمة» لتعديل نصوصها هنا.",
                                "اذهب للمكتبة", lambda: self.go(0))
    v.addWidget(self.empty_ed, 1)
    self.empty_find = empty_state("search", "لا توجد نصوص تطابق البحث", "جرّب كلمة أخرى أو اعرض كل النصوص.",
                                  "اعرض كل النصوص", lambda: (self.search.clear(), self.filter_cb.setCurrentIndex(0)),
                                  compact=True)
    self.empty_find.hide()
    v.addWidget(self.empty_find)
    split.hide()
    return page

# ================= صفحة المسرد =================
def build_glossary(self):
    page = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(page)
    v.setContentsMargins(32, 24, 32, 20)
    v.setSpacing(12)
    v.addWidget(label("المسرد والسياق", "h1"))
    v.addWidget(label("أضف أسماء الشخصيات والمصطلحات لتُترجم دائماً بنفس الطريقة. اترك خانة الترجمة فارغة "
                      "لإبقاء الكلمة كما هي (مثل أسماء الشخصيات).", "muted", True))
    self.gloss = QtWidgets.QTableWidget(0, 2)
    self.gloss.setHorizontalHeaderLabels(["المصطلح الأصلي", "الترجمة (فارغ = لا تترجم)"])
    self.gloss.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
    self.gloss.verticalHeader().hide()
    for term, tr in cfg.get("glossary", []):
        self.add_gloss_row(term, tr)
    self.gloss.itemChanged.connect(self.save_gloss)
    v.addWidget(self.gloss, 1)
    self.gloss_empty = empty_state("book", "المسرد فارغ",
                                   "أضف أسماء الشخصيات والمصطلحات لتُترجم دائماً بنفس الطريقة في كل ألعابك.",
                                   "أضف أول مصطلح", lambda: self.add_gloss_row("", "", True))
    v.addWidget(self.gloss_empty, 1)
    self.gloss_empty_sync()
    gb = QtWidgets.QHBoxLayout()
    gb.addWidget(button("➕ إضافة مصطلح", "accent", lambda: self.add_gloss_row("", "", True)))
    gb.addWidget(button("🗑 حذف المحدد", None, self.del_gloss))
    gb.addStretch(1)
    v.addLayout(gb)
    v.addWidget(label("سياق اللعبة (يُرسل مع الترجمة عبر Claude / OpenAI)", "h2"))
    self.notes = QtWidgets.QPlainTextEdit(cfg.get("notes", ""))
    self.notes.setPlaceholderText("مثال: لعبة فانتازيا. البطل يتحدث بأسلوب ودّي. استخدم لغة عربية فصحى بسيطة.")
    self.notes.setMaximumHeight(110)
    self.notes.textChanged.connect(lambda: (cfg.__setitem__("notes", self.notes.toPlainText()), save_cfg(cfg)))
    v.addWidget(self.notes)
    return page

def gloss_empty_sync(self):
    e_ = getattr(self, "gloss_empty", None)
    if e_ is not None:
        empty = self.gloss.rowCount() == 0
        e_.setVisible(empty)
        self.gloss.setVisible(not empty)


def add_gloss_row(self, term, tr, focus=False):
    self.gloss.blockSignals(True)
    r = self.gloss.rowCount()
    self.gloss.insertRow(r)
    self.gloss.setItem(r, 0, QtWidgets.QTableWidgetItem(term))
    self.gloss.setItem(r, 1, QtWidgets.QTableWidgetItem(tr))
    self.gloss.blockSignals(False)
    self.gloss_empty_sync()
    if focus:
        self.gloss.setCurrentCell(r, 0)
        self.gloss.editItem(self.gloss.item(r, 0))

def save_gloss(self, *_):
    rows = []
    for r in range(self.gloss.rowCount()):
        a = self.gloss.item(r, 0)
        b = self.gloss.item(r, 1)
        if a and a.text().strip():
            rows.append([a.text().strip(), b.text().strip() if b else ""])
    cfg["glossary"] = rows
    save_cfg(cfg)

def del_gloss(self):
    for r in sorted({i.row() for i in self.gloss.selectedIndexes()}, reverse=True):
        self.gloss.removeRow(r)
    self.save_gloss()
    self.gloss_empty_sync()

# ================= صفحة الإعدادات =================
def build_settings(self):
    page = QtWidgets.QWidget()
    outer = QtWidgets.QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = QtWidgets.QScrollArea()
    scroll.setWidgetResizable(True)
    outer.addWidget(scroll)
    body = QtWidgets.QWidget()
    scroll.setWidget(body)
    v = QtWidgets.QVBoxLayout(body)
    v.setContentsMargins(32, 24, 32, 24)
    v.setSpacing(14)
    v.addWidget(label("الإعدادات", "h1"))

    c1 = card()
    f1 = QtWidgets.QFormLayout(c1)
    f1.setContentsMargins(20, 16, 20, 16)
    f1.setSpacing(10)
    self.f1 = f1
    f1.addRow(label("خدمة الترجمة", "h2"))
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
    f1.addRow("الخدمة:", self.prov)
    dr = QtWidgets.QHBoxLayout()
    self.prov_desc = label("", "muted", True)
    dr.addWidget(self.prov_desc, 1)
    self.get_key_btn = button("🔗 احصل على مفتاح", "link", lambda: self.open_url(provider_spec(self.cur_prov()).get("url")))
    dr.addWidget(self.get_key_btn)
    f1.addRow(dr)
    self.key = QtWidgets.QLineEdit()
    self.key.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    f1.addRow("مفتاح API:", self.key)
    self.region_e = QtWidgets.QLineEdit(cfg.get("region", ""))
    self.region_e.setPlaceholderText("مثال: westeurope أو uaenorth (اتركه فارغاً للمورد العالمي)")
    f1.addRow("المنطقة (Region):", self.region_e)
    mr = QtWidgets.QHBoxLayout()
    self.model_cb = QtWidgets.QComboBox()
    self.model_cb.setEditable(True)
    self.model_cb.setMinimumWidth(260)
    mr.addWidget(self.model_cb, 1)
    self.fetch_btn = button("🔄 جلب النماذج", None, self.fetch_models, "جلب أحدث النماذج المتاحة من الخدمة")
    mr.addWidget(self.fetch_btn)
    self.model_w = QtWidgets.QWidget()
    self.model_w.setLayout(mr)
    f1.addRow("النموذج:", self.model_w)
    self.base_e = QtWidgets.QLineEdit()
    self.base_e.setPlaceholderText("https://.../v1")
    f1.addRow("عنوان الخدمة:", self.base_e)

    # لوحة النماذج المحلية (Ollama)
    self.local_w = QtWidgets.QFrame()
    lv = QtWidgets.QVBoxLayout(self.local_w)
    lv.setContentsMargins(0, 4, 0, 4)
    ram = total_ram_gb()
    sug = suggest_local_model()
    lv.addWidget(label("ذاكرة جهازك: %.0f غيغابايت — النموذج المقترح لك: %s" % (ram, sug), "muted", True))
    lr = QtWidgets.QHBoxLayout()
    self.local_cb = QtWidgets.QComboBox()
    for name, desc, size, need in OLLAMA_CATALOG:
        self.local_cb.addItem("%s  •  %s  •  %.1f GB  •  يحتاج %d GB ذاكرة" % (name, desc, size, need), name)
    cur_local = (cfg.get("models") or {}).get("ollama") or sug
    if self.local_cb.findData(cur_local) < 0:
        self.local_cb.addItem(cur_local, cur_local)
    self.local_cb.setCurrentIndex(max(0, self.local_cb.findData(cur_local)))
    lr.addWidget(self.local_cb, 1)
    self.local_btn = button("⬇️ تثبيت وتجهيز", "accent", lambda: self.install_local())
    lr.addWidget(self.local_btn)
    lv.addLayout(lr)
    self.local_pb = QtWidgets.QProgressBar()
    self.local_pb.setTextVisible(False)
    self.local_pb.setFixedHeight(8)
    self.local_pb.hide()
    lv.addWidget(self.local_pb)
    self.local_lbl = label("", "muted", True)
    lv.addWidget(self.local_lbl)
    f1.addRow(self.local_w)

    self.src_lang = QtWidgets.QComboBox()
    for code, name in [("auto", "تلقائي"), ("en", "الإنجليزية"), ("ja", "اليابانية"), ("zh", "الصينية"),
                       ("ko", "الكورية"), ("ru", "الروسية"), ("es", "الإسبانية"), ("fr", "الفرنسية"),
                       ("de", "الألمانية"), ("pt", "البرتغالية")]:
        self.src_lang.addItem(name, code)
    i = self.src_lang.findData(cfg.get("source_lang", "auto"))
    self.src_lang.setCurrentIndex(max(0, i))
    f1.addRow("لغة اللعبة الأصلية:", self.src_lang)
    tr = QtWidgets.QHBoxLayout()
    tr.addWidget(button("🧪 اختبار الاتصال", None, self.test_conn))
    self.test_lbl = label("", "muted", True)
    tr.addWidget(self.test_lbl, 1)
    f1.addRow(tr)
    v.addWidget(c1)
    self._loading = False
    self.load_provider_fields()

    c2 = card()
    f2 = QtWidgets.QFormLayout(c2)
    f2.setContentsMargins(20, 16, 20, 16)
    f2.setSpacing(10)
    f2.addRow(label("عرض النص داخل اللعبة", "h2"))
    self.wrap = QtWidgets.QSpinBox()
    self.wrap.setRange(0, 300)
    _w0 = int(cfg.get("wrap") or 0)
    self.wrap.setValue(_w0 if _w0 >= 12 else 0)
    self.wrap.setSpecialValueText("تلقائي حسب المحرك")
    self.wrap.setToolTip("تلقائي: يُقسَّم النص الطويل على الأسطر حسب عرض نافذة الحوار في ألعاب RPG Maker.\n"
                         "أو حدد عدد الأحرف في السطر لكل الألعاب (مثلاً 40). ويمكن تغييره لكل لعبة من صفحتها.")
    f2.addRow("كسر السطر بعد (حرف):", self.wrap)
    self.strip = QtWidgets.QCheckBox("حذف التشكيل (يفيد مع الخطوط التي تعرضه بشكل سيئ)")
    self.strip.setChecked(bool(cfg.get("strip")))
    f2.addRow(self.strip)
    self.live_fast = QtWidgets.QCheckBox("عند اختيار نموذج محلي: استخدم Google للترجمة أثناء اللعب (أسرع بكثير)")
    self.live_fast.setChecked(cfg.get("live_fast", True))
    self.live_fast.setToolTip("النماذج المحلية تتأخر ثواني في كل جملة. يبقى نموذجك المحلي لتعريب اللعبة كاملة مسبقاً.")
    self.live_fast.toggled.connect(lambda on: (cfg.__setitem__("live_fast", bool(on)), save_cfg(cfg)))
    f2.addRow(self.live_fast)
    self.fast_first = QtWidgets.QCheckBox("عند اختيار نموذج محلي: ترجم بسرعة أولاً لألعب فوراً، ثم حسّن الترجمة بالنموذج في الخلفية")
    self.fast_first.setChecked(cfg.get("fast_first", True))
    self.fast_first.setToolTip("بدل انتظار ساعات: تصبح اللعبة جاهزة خلال دقائق، ويستبدل نموذجك المحلي الترجمات تدريجياً بترجمة أفضل.")
    self.fast_first.toggled.connect(lambda on: (cfg.__setitem__("fast_first", bool(on)), save_cfg(cfg),
                                                self.resume_refines() if on else self.pause_refine()))
    f2.addRow(self.fast_first)
    self.auto_refine = QtWidgets.QCheckBox("بعد تعريب أي لعبة بـ Google أو Microsoft: حسّن ترجمتها تلقائياً بالذكاء الاصطناعي "
                                           "(إن كان عندك مفتاح)")
    self.auto_refine.setObjectName("autoRefine")
    self.auto_refine.setChecked(bool(cfg.get("auto_refine")))
    self.auto_refine.setToolTip("يبدأ في الخلفية بعد التعريب وأنت تلعب، ويستهلك من حصة الخدمة اليومية. "
                                "بدونه يظهر اقتراح التحسين في صفحة اللعبة.")
    self.auto_refine.toggled.connect(lambda on: (cfg.__setitem__("auto_refine", bool(on)), save_cfg(cfg)))
    f2.addRow(self.auto_refine)
    self.unity_prefill = QtWidgets.QCheckBox("ألعاب Unity بالترجمة المباشرة: ترجم نصوص ملفاتها كلها مقدماً "
                                             "(القصة معرّبة من أول سطر، بلا تعديل ملفات اللعبة)")
    self.unity_prefill.setObjectName("unityPrefill")
    self.unity_prefill.setChecked(cfg.get("unity_prefill", True) is not False)
    self.unity_prefill.setToolTip("يقرأ ملفات اللعبة دون تعديلها ويترجم ما فيها مع التعريب. "
                                  "أول مرة أبطأ لكثرة النصوص، وبعدها تُترجم الجديدة فقط.")
    self.unity_prefill.toggled.connect(lambda on: (cfg.__setitem__("unity_prefill", bool(on)), save_cfg(cfg)))
    f2.addRow(self.unity_prefill)
    v.addWidget(c2)

    if os.name != "nt":
        c4 = card()
        f4 = QtWidgets.QFormLayout(c4)
        f4.setContentsMargins(20, 16, 20, 16)
        f4.setSpacing(10)
        f4.addRow(label("ألعاب ويندوز على ماك / لينكس", "h2"))
        f4.addRow(label("اختر التطبيق الذي يشغّل ألعاب ويندوز (.exe). البرنامج لا يختار من نفسه؛ "
                        "إن لم تحدد شيئاً سيسألك عند أول تشغيل. وتقدر تحدد تطبيقاً مختلفاً لكل لعبة من قائمة ⋯.",
                        "muted", True))
        self.runner = QtWidgets.QComboBox()
        for k, t in WIN_RUNNERS:
            if k == "gamehub" and sys.platform != "darwin":
                continue
            self.runner.addItem(t, k)
        _wr = cfg.get("win_runner", "")
        self.runner.setCurrentIndex(max(0, self.runner.findData("" if _wr == "auto" else _wr)))
        f4.addRow("التشغيل عبر:", self.runner)
        if IS_LINUX and find_protons():  # نسخة Proton لكل ألعاب ويندوز (ولكل لعبة نسختها من صفحتها)
            self.proton_ver = self.proton_combo(cfg.get("win_proton"))
            self.proton_ver.currentIndexChanged.connect(lambda *_: (cfg.__setitem__("win_proton", self.proton_ver.currentData()),
                                                                     save_cfg(cfg), self.update_runner_status()))
            f4.addRow("نسخة Proton:", self.proton_ver)
        rr = QtWidgets.QHBoxLayout()
        self.runner_app_lbl = label(os.path.basename(cfg.get("win_runner_app") or "") or "لم يُختر", "muted")
        rr.addWidget(button("اختيار تطبيق...", None, self.pick_runner_app))
        rr.addWidget(self.runner_app_lbl, 1)
        f4.addRow("تطبيق آخر:", rr)
        self.runner_found = label("", "muted", True)
        f4.addRow("المكتشف على جهازك:", self.runner_found)
        if not WINE_HIDDEN:
            wr = QtWidgets.QHBoxLayout()
            wr.addWidget(button("🍷 تثبيت / إصلاح Wine", "accent", lambda: self.wine_doctor_ui(),
                                "يفحص Wine ويصلح مشاكله الشائعة خطوة بخطوة"))
            wr.addStretch(1)
            f4.addRow(wr)
        self.runner.currentIndexChanged.connect(lambda *_: (cfg.__setitem__("win_runner", self.runner.currentData()),
                                                             save_cfg(cfg), self.update_runner_status()))
        v.addWidget(c4)
        self.update_runner_status()

    c5 = card()
    f5 = QtWidgets.QFormLayout(c5)
    f5.setContentsMargins(20, 16, 20, 16)
    f5.setSpacing(10)
    f5.addRow(label("الحسابات والمنصات", "h2"))
    f5.addRow(label("اربط حساباتك لتظهر كل ألعابك في «ألعابي في المنصات» وتثبّتها بضغطة، ويجلب البرنامج صورها "
                    "ومعلوماتها. الدخول يكون من صفحة المنصة الرسمية؛ البرنامج لا يرى كلمة المرور ولا يحفظها، "
                    "يحفظ رمز الدخول فقط على جهازك.", "muted", True))
    self.acct_rows = {}
    for kind in ACCT_KINDS:
        r_ = QtWidgets.QHBoxLayout()
        bi_ = QtWidgets.QLabel()
        bi_.setPixmap(brand_icon(kind, "#E8EAF0", 20).pixmap(20, 20))
        bi_.setFixedWidth(26)
        r_.addWidget(bi_)
        nm_ = label(STORE_NAMES[kind], "h3")
        nm_.setMinimumWidth(110)
        r_.addWidget(nm_)
        st_ = label("", "muted")
        r_.addWidget(st_, 1)
        b_ = button("", None, lambda k=kind: self.account_toggle(k))
        r_.addWidget(b_)
        f5.addRow(r_)
        self.acct_rows[kind] = (st_, b_)

    # SteamGridDB
    f5.addRow(label("SteamGridDB (أغلفة الألعاب)", "h3"))
    f5.addRow(label("مع مفتاحه المجاني يجلب البرنامج أغلفة لكل الألعاب وليس ألعاب Steam فقط، "
                    "وتقدر تختار الغلاف أو الأيقونة من قائمة ⋯ على أي لعبة.", "muted", True))
    sr = QtWidgets.QHBoxLayout()
    self.sgdb_e = QtWidgets.QLineEdit(cfg.get("sgdb_key", ""))
    self.sgdb_e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    self.sgdb_e.setPlaceholderText("مفتاح SteamGridDB")
    self.sgdb_e.setMinimumWidth(340)
    self.sgdb_e.textChanged.connect(lambda t: (cfg.__setitem__("sgdb_key", t.strip()), save_cfg(cfg)))
    sr.addWidget(self.sgdb_e, 1)
    sr.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(SGDB_KEY_URL)))
    f5.addRow("المفتاح:", sr)
    rr2 = QtWidgets.QHBoxLayout()
    rr2.addWidget(button("🔄 تحديث أغلفة كل الألعاب الآن", None, self.refetch_all_covers))
    rr2.addStretch(1)
    f5.addRow(rr2)
    v.addWidget(c5)
    self.accounts_refresh()

    c3 = card()
    f3 = QtWidgets.QVBoxLayout(c3)
    f3.setContentsMargins(20, 16, 20, 16)
    f3.addWidget(label("الذاكرة والبيانات", "h2"))
    f3.addWidget(label("ذاكرة الترجمة تحفظ كل جملة تُرجمت لتُعاد استخدامها دون ترجمتها مرة أخرى.", "muted", True))
    r3 = QtWidgets.QHBoxLayout()
    r3.addWidget(button("📂 فتح مجلد بيانات البرنامج", None, lambda: self.open_folder(CACHE_DIR)))
    r3.addWidget(button("📤 إنشاء تقرير مشكلة", None, lambda: self.report_ui(None),
                        "ملف واحد فيه السجلات ومعلومات الجهاز، بدون مفاتيحك السرية"))
    r3.addStretch(1)
    f3.addLayout(r3)
    v.addWidget(c3)
    v.addStretch(1)

    for w in (self.key, self.base_e, self.region_e):
        w.textChanged.connect(self.save_settings)
    self.model_cb.currentTextChanged.connect(self.save_settings)
    self.local_cb.currentIndexChanged.connect(lambda *_: (self.save_settings(), self.check_local(True)))
    self.prov.currentIndexChanged.connect(self.on_prov_changed)
    self.src_lang.currentIndexChanged.connect(self.save_settings)
    self.wrap.valueChanged.connect(self.save_settings)
    self.strip.toggled.connect(self.save_settings)
    return self.build_settings_shell([c1, c2, locals().get("c4"), c5, c3])

def build_settings_shell(self, cards):
    """الإعدادات بأسلوب GameHub: قائمة أقسام جانبية بزر «رجوع»، وكل قسم صفحة بعنوان كبير وبطاقات."""
    c1, c2, c4, c5, c3 = cards
    for c in cards:
        if c is not None:
            c.setObjectName("setCard")

    set_rows = []  # (الصف، نصه) للبحث في الإعدادات

    def srow(icon, title, desc, control):
        f = QtWidgets.QFrame()
        set_rows.append((f, (title or "") + " " + (desc or "")))
        hl = QtWidgets.QHBoxLayout(f)
        hl.setContentsMargins(22, 16, 22, 16)
        hl.setSpacing(16)
        ic = QtWidgets.QLabel()
        ic.setPixmap(make_icon(icon, "#C9CDD6", 24).pixmap(24, 24))
        ic.setFixedWidth(28)
        hl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        tv = QtWidgets.QVBoxLayout()
        tv.setSpacing(3)
        tv.addWidget(label(title, "setTitle"))
        if desc:
            d = label(desc, "setDesc", True)
            tv.addWidget(d)
        hl.addLayout(tv, 1)
        if control is not None:
            if isinstance(control, QtWidgets.QCheckBox) and not control.text() and not control.objectName():
                control.setObjectName("toggle")  # مفتاح تشغيل بدل مربع الاختيار (مثل GameHub)
                control.setCursor(Qt.CursorShape.PointingHandCursor)
            hl.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        return f

    def rows_card(rows):
        c = QtWidgets.QFrame()
        c.setObjectName("setCard")
        cv = QtWidgets.QVBoxLayout(c)
        cv.setContentsMargins(0, 8, 0, 8)
        cv.setSpacing(0)
        for r in rows:
            cv.addWidget(r)
        return c

    # قسم «عام»: صفوف بأيقونة وعنوان ووصف والزر في الطرف
    theme_b = button("تبديل", "pillBtn", self.toggle_theme)
    hero_cb = QtWidgets.QCheckBox()
    hero_cb.setChecked(bool(cfg.get("lib_hero", False)))
    hero_cb.toggled.connect(lambda on: (cfg.__setitem__("lib_hero", bool(on)), save_cfg(cfg), self.refresh_library()))
    rep_tok = QtWidgets.QLineEdit(cfg.get("gh_report_token") or "")
    rep_tok.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    rep_tok.setPlaceholderText("مفتاح GitHub (github_pat_…)")
    rep_tok.setMinimumWidth(240)
    rep_tok.editingFinished.connect(
        lambda: (cfg.__setitem__("gh_report_token", rep_tok.text().strip()), save_cfg(cfg),
                 self.statusBar().showMessage("✔ حُفظ مفتاح رفع التقارير", 5000)))
    tel_cb = QtWidgets.QCheckBox()
    self.tel_cb = tel_cb
    tel_cb.setChecked(cfg.get("telemetry", True) is not False)
    tel_cb.toggled.connect(lambda on: (cfg.__setitem__("telemetry", bool(on)), save_cfg(cfg)))
    sync_cb = QtWidgets.QCheckBox()
    sync_cb.setChecked(cfg.get("tr_sync", True) is not False)
    sync_cb.toggled.connect(lambda on: (cfg.__setitem__("tr_sync", bool(on)), save_cfg(cfg)))
    rear_cb = QtWidgets.QCheckBox()
    rear_cb.setChecked(cfg.get("auto_rearabize", True) is not False)
    rear_cb.toggled.connect(lambda on: (cfg.__setitem__("auto_rearabize", bool(on)), save_cfg(cfg)))
    auto_cb = QtWidgets.QCheckBox()
    auto_cb.setChecked(cfg.get("auto_update", True) is not False)
    auto_cb.toggled.connect(lambda on: (cfg.__setitem__("auto_update", bool(on)), save_cfg(cfg)))
    sw_box = QtWidgets.QWidget()
    swl = QtWidgets.QHBoxLayout(sw_box)
    swl.setContentsMargins(0, 0, 0, 0)
    swl.setSpacing(8)
    self.accent_btns = {}
    for k_, pal in ACCENTS.items():
        b_ = QtWidgets.QToolButton()
        b_.setFixedSize(26, 26)
        b_.setCheckable(True)
        b_.setChecked((cfg.get("accent") or "mint") == k_)
        b_.setToolTip(ACCENT_NAMES.get(k_, k_))
        b_.setCursor(Qt.CursorShape.PointingHandCursor)
        b_.setStyleSheet("QToolButton{background:%s;border:2px solid transparent;border-radius:13px;}"
                         "QToolButton:hover{border-color:rgba(255,255,255,0.5);}"
                         "QToolButton:checked{border:2px solid %s;}" % (pal[0], "#FFFFFF"))
        b_.clicked.connect(lambda *_, k_=k_: self.set_accent(k_))
        swl.addWidget(b_)
        self.accent_btns[k_] = b_
    self.big_combo = QtWidgets.QComboBox()
    self.big_combo.addItems(["تلقائي (وضع الألعاب في ستيم دك)", "مفعّل دائماً", "متوقف"])
    self.big_combo.setCurrentIndex({"auto": 0, "on": 1, "off": 2}.get(cfg.get("big_mode", "auto"), 0))

    def _big_pick(i):
        cfg["big_mode"] = ("auto", "on", "off")[i]
        save_cfg(cfg)
        self.set_big(big_wanted())
    self.big_combo.currentIndexChanged.connect(_big_pick)
    rail_cb = QtWidgets.QCheckBox()
    rail_cb.setChecked(bool(cfg.get("rail_hover", False)))

    def _rail_hover(on):
        cfg["rail_hover"] = bool(on)
        save_cfg(cfg)
        try:
            self.rail_fx.hover = bool(on)
        except AttributeError:
            pass
    rail_cb.toggled.connect(_rail_hover)
    snd_cb = QtWidgets.QCheckBox()
    snd_cb.setChecked(cfg.get("ui_sounds", True) is not False)
    snd_cb.toggled.connect(lambda on: (cfg.__setitem__("ui_sounds", bool(on)), save_cfg(cfg),
                                       on and getattr(qt_gui, "snd", None) and qt_gui.snd.play("chime")))
    amb_cb = QtWidgets.QCheckBox()
    amb_cb.setChecked(cfg.get("ambient", True) is not False)
    amb_cb.toggled.connect(lambda on: (cfg.__setitem__("ambient", bool(on)), save_cfg(cfg)))
    vid_cb = QtWidgets.QCheckBox()
    vid_cb.setChecked(cfg.get("media_autoplay", True) is not False)
    vid_cb.toggled.connect(lambda on: (cfg.__setitem__("media_autoplay", bool(on)), save_cfg(cfg)))
    self.start_combo = QtWidgets.QComboBox()
    self.start_combo.setObjectName("startPage")
    self.start_combo.addItems(["المكتبة", "آخر لعبة لعبتها"])
    self.start_combo.setCurrentIndex(1 if cfg.get("start_page") == "last" else 0)
    self.start_combo.currentIndexChanged.connect(
        lambda i: (cfg.__setitem__("start_page", "last" if i == 1 else "library"), save_cfg(cfg)))
    rec_cb = QtWidgets.QCheckBox()
    rec_cb.setChecked(cfg.get("lib_recent", True) is not False)
    rec_cb.toggled.connect(lambda on: (cfg.__setitem__("lib_recent", bool(on)), save_cfg(cfg), self.refresh_library()))
    def group(title, rows):
        """عنوان فرعي صغير فوق بطاقة (مثل «Discord» في GameHub)."""
        box = QtWidgets.QWidget()
        bl = QtWidgets.QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(10)
        if title:
            bl.addWidget(label(title, "setH2"))
        bl.addWidget(rows_card(rows))
        return box

    gen_cards = [
        group("", [
            srow("check", "الإصدار", "معرّب الألعاب %s" % VERSION,
                 button("فحص التحديث", "pillBtn", self.check_update_now)),
            srow("ops", "التحديث التلقائي",
                 "يفحص GitHub عند الفتح وكل 10 دقائق، ويُظهر «تحديث جاهز» إن وجد إصداراً أحدث", auto_cb),
            srow("translate", "إعادة التعريب بعد تحديث اللعبة",
                 "إذا حدّث Steam أو itch لعبة معرّبة، يعيد تعريبها تلقائياً من الترجمات المحفوظة (الجديد فقط يُترجم)",
                 rear_cb),
        ]),
        group("المظهر", [
            srow("theme", "المظهر", "التبديل بين الوضع الداكن والفاتح", theme_b),
            srow("palette", "لون التمييز", "لون الأزرار والمؤشرات وأشرطة التقدم في البرنامج كله", sw_box),
            srow("bolt", "أصوات الواجهة", "نقرة خفيفة في الشريط الجانبي ونغمة عند اكتمال التعريب", snd_cb),
            srow("sparkle", "إضاءة الغلاف", "الخلفية تأخذ لون الغلاف أو المشهد المعروض في المكتبة وصفحة اللعبة",
                 amb_cb),
            srow("panel_open", "تمديد الشريط الجانبي عند الوقوف عليه",
                 "يظهر أسماء الأقسام وحده حين تقف عليه بالفأرة. بدونه: زر «توسيع الشريط» أسفل الشريط", rail_cb),
        ]),
        group("المكتبة والشاشة الكبيرة", [
            srow("home", "الصفحة عند فتح البرنامج", "تبدأ من المكتبة، أو من صفحة آخر لعبة لعبتها",
                 self.start_combo),
            srow("monitor", "تشغيل المقطع تلقائياً", "في صفحة اللعبة يبدأ المقطع وحده بلا صوت بعد ثانيتين، "
                 "وضغطة عليه تشغّل الصوت", vid_cb),
            srow("gamepad", "وضع الشاشة الكبيرة",
                 "واجهة مكبّرة بملء الشاشة تُدار بيد التحكم (مثل Big Picture وستيم دك). F11 للتبديل",
                 self.big_combo),
            srow("history", "صف «كمّل اللعب»", "آخر 3 ألعاب لعبتها ببطاقات عريضة أعلى المكتبة", rec_cb),
            srow("image", "لافتة «تابع اللعب»", "عرض آخر لعبة لعبتها بصورة كبيرة أعلى المكتبة", hero_cb),
            srow("flag", "جولة الترحيب", "الشاشات التعريفية التي تظهر لأول مرة",
                 button("عرض", "pillBtn",
                        lambda: setattr(self, "_onb", Onboarding(self.centralWidget(), lambda: None)))),
        ]),
        group("المزامنة والتقارير", [
            srow("refresh", "مزامنة التعريبات بين أجهزتك",
                 "بنفس مفتاح GitHub: بعد كل تعريب تُرفع ترجمات اللعبة، وقبل التعريب على جهاز آخر تُجلب فلا تُترجم من جديد",
                 sync_cb),
            srow("globe", "رفع التقارير إلى GitHub",
                 "ضع مفتاحاً يكتب على مستودع التقارير الخاص (%s) فقط، فيرتفع كل تقرير تلقائياً بدل إرفاقه يدوياً"
                 % REPORT_REPO, rep_tok),
            srow("bug", "إرسال تقارير الأخطاء تلقائياً",
                 "حين يتعطل البرنامج أو يفشل تعريب يصل الخطأ للمطوّر فوراً ليُصلَح: نوع الخطأ ومكانه، والإصدار والنظام "
                 "واسم اللعبة. بلا مفاتيحك ولا كلمات مرورك، ومسارات جهازك تُخفى",
                 tel_cb),
            srow("bug", "الإبلاغ عن مشكلة", "اكتب ما حدث وأرفق صوراً، ويُرسل مع السجلات بدون مفاتيحك السرية",
                 button("فتح", "pillBtn", lambda: self.show_settings("support"))),
        ]),
        group("البيانات", [
            srow("folder", "مجلد بيانات البرنامج", "ذاكرة الترجمة والأغلفة والسجلات محفوظة هنا على جهازك",
                 button("فتح المجلد", "pillBtn", lambda: self.open_folder(CACHE_DIR))),
            srow("disk", "المساحة المستخدمة", "كم يأخذ التعريب والصور والأدوات من القرص، وتنظيف المؤقت منها",
                 button("عرض", "pillBtn", lambda: self.show_settings("storage"))),
        ]),
        self.danger_card(srow),
    ]
    sections = [("general", "عام", "settings", gen_cards),
                ("translate", "الترجمة", "translate", [c1]),
                ("display", "عرض النص", "book", [c2]),
                ("accounts", "الحسابات", "globe", [c5])]
    try:
        sections.insert(3, ("screen", "ترجمة الشاشة", "screen", [self.build_screen_settings(srow, rows_card)]))
    except Exception as _ex:  # noqa — قسم إضافي: لا يمنع فتح الإعدادات
        print("screen settings:", _ex)
    if c4 is not None:
        sections.append(("windows", "ألعاب ويندوز", "app_window", [c4]))
    for key_, title_, icon_, fn_ in (("storage", "التخزين", "disk", self.build_storage_section),
                                     ("support", "الإبلاغ عن مشكلة", "bug", self.build_support_section),
                                     ("about", "حول", "info", self.build_about_section)):
        try:
            sections.append((key_, title_, icon_, [fn_(srow, rows_card)]))
        except Exception as _ex:  # noqa — قسم إضافي: لا يمنع فتح الإعدادات
            print("settings %s:" % key_, _ex)
    if c3 is not None:
        c3.hide()  # محتواه صار في «عام»

    page = QtWidgets.QWidget()
    hl = QtWidgets.QHBoxLayout(page)
    hl.setContentsMargins(12, 14, 26, 14)
    hl.setSpacing(26)
    nav = QtWidgets.QFrame()
    nav.setObjectName("setNav")
    nav.setFixedWidth(210)
    nv = QtWidgets.QVBoxLayout(nav)
    nv.setContentsMargins(12, 22, 12, 16)
    nv.setSpacing(6)
    back = QtWidgets.QToolButton()
    back.setObjectName("setNavBtn")
    back.setText("  رجوع")
    back.setIcon(make_icon("back", "#C9CDD6", 20))
    back.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    back.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
    back.setCursor(Qt.CursorShape.PointingHandCursor)
    back.clicked.connect(lambda *_: self.go_back())
    nv.addWidget(back)
    nv.addSpacing(10)
    sfind = QtWidgets.QLineEdit()
    sfind.setObjectName("setFind")
    sfind.setPlaceholderText("ابحث في الإعدادات…")
    sfind.setClearButtonEnabled(True)
    nv.addWidget(sfind)
    self.set_find = sfind
    nv.addSpacing(8)
    stack = QtWidgets.QStackedWidget()
    grp = QtWidgets.QButtonGroup(nav)
    self.set_secs = {}
    nav_btns = []
    for i, (key, title, icon, cards_) in enumerate(sections):
        b = QtWidgets.QToolButton()
        b.setObjectName("setNavBtn")
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # النقر لا يترك القسم السابق مظللاً
        b.setText("  " + title)
        b.setIcon(make_icon(icon, "#C9CDD6", 20))
        b.setIconSize(QtCore.QSize(20, 20))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        grp.addButton(b)
        nav_btns.append(b)
        nv.addWidget(b)
        sc = QtWidgets.QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QtWidgets.QWidget()
        body.setObjectName("scrollBody")
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(10, 26, 10, 26)
        bv.setSpacing(18)
        bv.addWidget(label(title, "setH1"))
        for c in cards_:
            bv.addWidget(c)
        bv.addStretch(1)
        sc.setWidget(body)
        stack.addWidget(sc)

        def _show(_=False, i=i, b=b, key=key):
            b.setChecked(True)
            changed = stack.currentIndex() != i
            stack.setCurrentIndex(i)
            cfg["settings_sec"] = key
            if changed and page.isVisible():  # انتقال ناعم بين الأقسام
                self.fade_in(stack.currentWidget().widget(), 200)
            if key == "storage":
                self.storage_refresh()
            elif key == "support":
                self.report_form_games()
                self.report_history()
        # toggled وليس clicked: يعمل بالفأرة ولوحة المفاتيح وأدوات الوصول (VoiceOver يبدّل الزر ولا «ينقره»)
        b.toggled.connect(lambda on, f=_show: on and f())
        self.set_secs[key] = _show
    nv.addStretch(1)
    hl.addWidget(nav)
    hl.addWidget(stack, 1)
    empty = label("لا يوجد إعداد بهذا الاسم.", "setDesc")
    empty.hide()
    nv.insertWidget(nv.indexOf(sfind) + 1, empty)

    def _norm(t):
        return re.sub(r"[\u064B-\u0652ـ]", "", (t or "").lower()).replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")

    def _find(q):
        """يبقي الأقسام والصفوف التي فيها الكلمة، وينتقل لأول قسم مطابق."""
        q = _norm(q.strip())
        first = None
        for i, b_ in enumerate(nav_btns):
            body = stack.widget(i).widget()
            hit = not q
            if q:
                hit = any(q in _norm(l_.text()) for l_ in body.findChildren(QtWidgets.QLabel)) or \
                    any(q in _norm(x_.text()) for x_ in body.findChildren(QtWidgets.QAbstractButton)) or \
                    q in _norm(b_.text())
            b_.setVisible(hit)
            if hit and first is None:
                first = b_
        for f_, t_ in set_rows:
            try:
                f_.setVisible(not q or q in _norm(t_))
            except RuntimeError:
                pass
        if q:  # صف عام لا يطابق يختفي، لكن قسماً كاملاً طابق بعنوانه يبقى كاملاً
            for i, b_ in enumerate(nav_btns):
                if b_.isVisible() and q in _norm(b_.text()):
                    for f_, _t in set_rows:
                        if stack.widget(i).widget().isAncestorOf(f_):
                            f_.setVisible(True)
        empty.setVisible(first is None)
        cur = stack.currentIndex()
        if first is not None and not nav_btns[cur].isVisible():
            first.setChecked(True)
    sfind.textChanged.connect(_find)
    (self.set_secs.get(cfg.get("settings_sec")) or self.set_secs["general"])()
    return page

def show_settings(self, key):
    self.go(3)
    f = getattr(self, "set_secs", {}).get(key)
    if f:
        f()

def update_runner_status(self):
    found = detect_runners()
    names = dict(WIN_RUNNERS)
    parts = [("✔ " if k in found else "✘ ") + names[k].split(" (")[0]
             for k in (["gamehub", "builtin"] if sys.platform == "darwin" else ["proton"] if IS_LINUX else []) + ["crossover"]
             + ([] if WINE_HIDDEN else ["wine"])]
    k, _ = pick_runner(cfg.get("win_runner", ""), cfg.get("win_runner_app"), cfg.get("win_proton"))
    self.runner_found.setText("   ".join(parts) + ("   ←  المختار: " + runner_name(k, None, cfg) if k else
                                                   "   ←  لم تختر بعد؛ سيسألك البرنامج عند أول تشغيل"))

def pick_runner_app(self):
    start = "/Applications" if sys.platform == "darwin" else os.path.expanduser("~")
    f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر التطبيق الذي يشغّل ألعاب ويندوز", start,
                                                 "تطبيقات (*.app);;كل الملفات (*)")
    if f:
        cfg.update(win_runner_app=f, win_runner="custom")
        save_cfg(cfg)
        self.runner_app_lbl.setText(os.path.basename(f))
        self.runner.setCurrentIndex(max(0, self.runner.findData("custom")))
        self.update_runner_status()

def cur_prov(self):
    d = self.prov.currentData()
    if isinstance(d, str) and d in PROVIDER_SPECS:
        return d
    p = cfg.get("provider", "google")
    return p if isinstance(p, str) and p in PROVIDER_SPECS else "google"

def open_url(self, u):
    if u:
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(u))

def load_provider_fields(self):
    """يعرض الحقول المناسبة للخدمة المختارة ويملؤها بقيمها المحفوظة."""
    self._loading = True
    p = self.cur_prov()
    sp = provider_spec(p)
    kind = sp["kind"]
    self.key.setText((cfg.get("keys") or {}).get(p, cfg.get("api_key", "") if cfg.get("provider") == p else ""))
    self.key.setPlaceholderText("الصق المفتاح هنا" + (" (اختياري)" if not sp["key"] else ""))
    self.model_cb.clear()
    m = (cfg.get("models") or {}).get(p) or sp.get("model", "")
    if m:
        self.model_cb.addItem(m)
    self.model_cb.setEditText(m)
    self.model_cb.lineEdit().setPlaceholderText("فارغ = يختار البرنامج نموذجاً مناسباً تلقائياً")
    self.base_e.setText((cfg.get("bases") or {}).get(p) or sp.get("base", ""))
    llm = kind in ("anthropic", "oai") and p != "ollama"
    vis = {self.key: sp["key"] or p == "custom", self.region_e: bool(sp.get("region")),
           self.model_w: llm, self.base_e: p in ("custom", "lmstudio"), self.local_w: p == "ollama"}
    for w, on in vis.items():
        try:
            self.f1.setRowVisible(w, on)
        except Exception:  # Qt أقدم من 6.4
            w.setVisible(on)
    self.prov_desc.setText(sp.get("desc", ""))
    self.get_key_btn.setText("🔗 احصل على مفتاح" if sp["key"] else ("🔗 الموقع" if sp.get("url") else ""))
    self.get_key_btn.setVisible(bool(sp.get("url")))
    self._loading = False
    self.save_settings()

def on_prov_changed(self, *_):
    if self.prov.currentData() is None:  # عنوان مجموعة
        self.prov.setCurrentIndex(self.prov.currentIndex() + 1)
        return
    self.load_provider_fields()
    self.test_lbl.setText("")
    if self.cur_prov() == "ollama":
        self.check_local(True)

def save_settings(self, *_):
    if getattr(self, "_loading", False):
        return
    p = self.cur_prov()
    model = self.local_cb.currentData() if p == "ollama" else self.model_cb.currentText().strip()
    cfg.setdefault("keys", {})[p] = self.key.text().strip()
    cfg.setdefault("models", {})[p] = model
    cfg.setdefault("bases", {})[p] = self.base_e.text().strip()
    cfg.update(provider=p, api_key=self.key.text().strip(), model=model,
               base_url=self.base_e.text().strip() if p in ("custom", "lmstudio") else "",
               region=self.region_e.text().strip(), source_lang=self.src_lang.currentData(),
               wrap=self.wrap.value() if hasattr(self, "wrap") else cfg.get("wrap", 0),
               strip=self.strip.isChecked() if hasattr(self, "strip") else cfg.get("strip", False))
    save_cfg(cfg)
    self.update_prov_label()

def update_prov_label(self):
    p = cfg.get("provider", "google")
    m = cfg.get("model")
    extra = ("  •  %s" % m) if isinstance(m, str) and m and provider_spec(p)["kind"] in ("anthropic", "oai") else ""
    self.prov_lbl.setText("الترجمة: " + provider_spec(p)["name"] + extra + "  ")

def fetch_models(self):
    p, key, base = self.cur_prov(), self.key.text().strip(), self.base_e.text().strip()
    self.fetch_btn.setEnabled(False)
    self.test_lbl.setText("⏳ جاري جلب النماذج...")

    def job():
        try:
            ids = sorted(list_models(p, key, base))
            err = None
        except Exception as e:  # noqa
            ids, err = [], str(e)

        def done():
            self.fetch_btn.setEnabled(True)
            if err or not ids:
                self.test_lbl.setText("✘ تعذر جلب النماذج: " + (err or "لا توجد نماذج")[:120])
                return
            cur = self.model_cb.currentText()
            self.model_cb.blockSignals(True)
            self.model_cb.clear()
            self.model_cb.addItems(ids)
            self.model_cb.setEditText(cur if cur in ids else pick_model(ids))
            self.model_cb.blockSignals(False)
            self.save_settings()
            self.test_lbl.setText("✔ %d نموذج متاح. اختيار تلقائي: %s" % (len(ids), self.model_cb.currentText()))
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

# ---------- النماذج المحلية ----------
def check_local(self, ask=False):
    model = self.local_cb.currentData()

    def job():
        st = local_status(model)

        def done():
            txt = {"ready": "✔ جاهز — النموذج مثبت ويعمل على جهازك.",
                   "no_model": "Ollama يعمل، والنموذج غير محمّل بعد.",
                   "installed": "Ollama مثبت لكنه غير مشغّل (سيُشغَّل تلقائياً).",
                   "missing": "غير مثبت. اضغط «تثبيت وتجهيز» وسيتولى البرنامج كل شيء."}[st]
            self.local_lbl.setText(txt)
            self.local_btn.setText("✔ جاهز" if st == "ready" else "⬇️ تثبيت وتجهيز")
            self.local_btn.setEnabled(st != "ready")
            if ask and st != "ready" and self.cur_prov() == "ollama":
                size = dict((n, sz) for n, _, sz, _ in OLLAMA_CATALOG).get(model, 0)
                what = ("Ollama (حوالي 100–300 ميغابايت) و" if st == "missing" else "") + \
                       "النموذج %s (حوالي %.1f غيغابايت)" % (model, size)
                r = QtWidgets.QMessageBox.question(
                    self, "تثبيت نموذج محلي",
                    "سيحمّل البرنامج %s ويجهّزه تلقائياً.\n"
                    "بعدها تعمل الترجمة مجاناً على جهازك وبدون إنترنت.\n\nالمتابعة الآن؟" % what)
                if r == QtWidgets.QMessageBox.StandardButton.Yes:
                    self.install_local()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def install_local(self):
    model = self.local_cb.currentData()
    self.local_btn.setEnabled(False)
    self.local_pb.show()
    self.local_pb.setRange(0, 0)
    last = [-1]

    def prog(d, n):
        pct = int(d * 100 / n) if n else 0
        if pct != last[0]:
            last[0] = pct
            self.bridge.ui.emit(lambda: (self.local_pb.setRange(0, 100), self.local_pb.setValue(pct),
                                         self.local_lbl.setText("⬇️ جاري التحميل... %d%%" % pct)))

    def log(m):
        self.bridge.ui.emit(lambda: self.local_lbl.setText(m))

    def job():
        try:
            ensure_local_model(model, prog, log, self.stop)
            ok, msg = True, "✔ جاهز! الترجمة الآن تعمل على جهازك مجاناً وبدون إنترنت."
        except Exception as e:  # noqa
            ok, msg = False, "✘ تعذر التثبيت: %s" % e

        def done():
            self.local_pb.hide()
            self.local_lbl.setText(msg)
            self.local_btn.setText("✔ جاهز" if ok else "⬇️ إعادة المحاولة")
            self.local_btn.setEnabled(not ok)
            if ok:
                self.statusBar().showMessage("✔ النموذج المحلي %s جاهز" % model, 8000)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def test_conn(self):
    self.test_lbl.setText("⏳ جاري الاختبار...")

    def job():
        try:
            res, errs = make_translator(cfg).translate(["Start the game"])
            msg = ("✔ يعمل: " + res["Start the game"]) if res else ("✘ " + friendly_error(errs[0][1] if errs else "فشل"))
            if res and time.time() < _GOOGLE_BLOCK["until"] and cfg.get("provider") == "google":
                msg = "✔ يعمل (عبر Microsoft مؤقتاً، لأن Google أوقف الطلبات لكثرتها): " + res["Start the game"]
        except Exception as e:  # noqa
            msg = "✘ " + friendly_error(e)
        self.bridge.ui.emit(lambda: self.test_lbl.setText(msg[:160]))
    threading.Thread(target=job, daemon=True).start()

