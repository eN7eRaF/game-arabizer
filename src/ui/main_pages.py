# @arabizer-part indent=8
# ================= صفحة المراجعة =================
def build_editor(self):
    main_ = self

    class EdPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            w = self.width()
            m = 48 if w >= 900 else 28
            v.setContentsMargins(m, 36, m, 20)
            body.setSpacing(36 if w >= 900 else 20)
            main_.ed_gloss.setVisible(w >= 1000)  # ضيقة: المسرد من صفحته، والجمل تأخذ العرض كله
            main_.search.setFixedWidth(300 if w >= 900 else 210)
    page = EdPage()
    v = QtWidgets.QVBoxLayout(page)
    v.setSpacing(18)
    hdr = QtWidgets.QHBoxLayout()
    hdr.setSpacing(12)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(0)
    tv.addWidget(label("مراجعة الترجمة", "pageH1"))
    self.ed_title = ElideLabel("", "pageSub")
    tv.addWidget(self.ed_title)
    hdr.addLayout(tv, 1)
    self.search = QtWidgets.QLineEdit()
    self.search.setObjectName("searchBox")
    self.search.setPlaceholderText("ابحث في الأصل أو الترجمة")
    self.search.setToolTip("Ctrl+F")
    self.search.setClearButtonEnabled(True)
    self.search.addAction(make_icon("search", colors["faint"], 20), QtWidgets.QLineEdit.ActionPosition.LeadingPosition)
    self.search.textChanged.connect(lambda t: (self.fmodel.set(text=t), self.update_stats()))
    hdr.addWidget(self.search, 0, Qt.AlignmentFlag.AlignVCenter)
    self.save_btn = button("احفظ على اللعبة", "white", self.save_to_game, "يكتب تعديلاتك في ملفات اللعبة (Ctrl+S)")
    self.save_btn.hide()  # يظهر حين توجد تعديلات لم تُكتب في اللعبة
    hdr.addWidget(self.save_btn, 0, Qt.AlignmentFlag.AlignVCenter)
    v.addLayout(hdr)

    self.model = TextModel()
    self.model.edited.connect(self.mark_dirty)
    self.fmodel = FilterModel()
    self.fmodel.setSourceModel(self.model)
    # ---- التبويبات وإعادة الترجمة ----
    bar = QtWidgets.QWidget()
    self.ed_bar = bar
    tb = QtWidgets.QHBoxLayout(bar)
    tb.setContentsMargins(0, 0, 0, 0)
    tb.setSpacing(12)
    tabs = QtWidgets.QHBoxLayout()
    tabs.setSpacing(22)
    self.ed_tabs = {}
    for k, t in (("all", "الكل"), ("look", "تحتاج نظرة"), ("edited", "عدّلتها"), ("none", "لم تُترجم")):
        b = SourceTab(t, 0)
        b.clicked.connect(lambda *_, k=k: self.ed_filter(k))
        tabs.addWidget(b)
        self.ed_tabs[k] = b
    self.ed_tabs["look"].setToolTip("وسوم أو رموز ناقصة في الترجمة، وما رفضه الذكاء الاصطناعي، وما أبلغت عنه بـ F8 داخل اللعبة")
    tb.addLayout(tabs)
    tb.addStretch(1)
    self.ed_retr = button("", "pillBtn", self.ed_retranslate)
    tb.addWidget(self.ed_retr)
    more = QtWidgets.QToolButton()
    more.setIcon(make_icon("dots", colors["muted"], 20))
    more.setObjectName("more")
    more.setToolTip("المزيد")
    more.setAccessibleName("المزيد")
    more.setFixedHeight(42)
    more.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
    menu = QtWidgets.QMenu(more)
    menu.addAction("ترجم ما لم يُترجم", lambda *_: self.translate_missing())
    menu.addAction("أعد ترجمة المحدد", lambda *_: self.translate_selected())
    menu.addAction("مسح الترجمات المحددة", lambda *_: self.clear_selected())
    menu.addSeparator()
    menu.addAction("بحث واستبدال…", lambda *_: self.find_replace())
    menu.addAction("اعرض المترجمة فقط", lambda *_: self.ed_filter("done"))
    menu.addSeparator()
    menu.addAction("تصدير CSV (للترجمة في Excel)", lambda *_: self.export_csv())
    menu.addAction("استيراد CSV", lambda *_: self.import_csv())
    menu.addAction("فتح ملفات نصوص يدوياً…", lambda *_: self.open_manual())
    more.setMenu(menu)
    tb.addWidget(more)
    v.addWidget(bar)

    # ---- الجمل ومحررها، والمسرد بجانبها ----
    self.ed_split = QtWidgets.QWidget()
    body = QtWidgets.QHBoxLayout(self.ed_split)
    body.setContentsMargins(0, 0, 0, 0)
    col = QtWidgets.QVBoxLayout()
    col.setSpacing(14)
    self.table = QtWidgets.QTableView()
    self.table.setObjectName("review")
    self.table.setModel(self.fmodel)
    self.table.setItemDelegate(ReviewDelegate(self.table))
    self.table.setShowGrid(False)
    self.table.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    self.table.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
    self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
    self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.DoubleClicked
                               | QtWidgets.QAbstractItemView.EditTrigger.EditKeyPressed)
    self.table.verticalHeader().hide()
    self.table.verticalHeader().setDefaultSectionSize(54)
    hh = self.table.horizontalHeader()
    hh.hide()
    hh.setMinimumSectionSize(40)
    self.table.setColumnHidden(0, True)
    hh.moveSection(hh.visualIndex(2), 0)  # الترجمة أول السطر، ثم الأصل، ثم الشارة
    hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
    hh.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeMode.Stretch)
    hh.setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeMode.Fixed)
    self.table.setColumnWidth(3, 124)
    self.table.selectionModel().currentRowChanged.connect(self.on_row)
    col.addWidget(self.table, 1)
    self.empty_find = empty_state("search", "لا توجد نصوص هنا", "جرّب كلمة أخرى أو اعرض كل النصوص.",
                                  "اعرض كل النصوص", lambda: (self.search.clear(), self.ed_filter("all")), compact=True)
    self.empty_find.hide()
    col.addWidget(self.empty_find, 1)

    det = card()
    self.ed_card = det
    dv = QtWidgets.QVBoxLayout(det)
    dv.setContentsMargins(22, 18, 22, 18)
    dv.setSpacing(12)
    self.d_src = QtWidgets.QPlainTextEdit()
    self.d_src.setObjectName("edSrc")
    self.d_src.setReadOnly(True)
    self.d_src.setFixedHeight(46)
    self.d_src.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    dv.addWidget(self.d_src)
    self.d_tr = QtWidgets.QPlainTextEdit()
    self.d_tr.setObjectName("edTr")
    self.d_tr.setFixedHeight(72)
    self.d_tr.setAccessibleName("الترجمة")
    to_ = self.d_tr.document().defaultTextOption()
    to_.setTextDirection(Qt.LayoutDirection.RightToLeft)
    to_.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    self.d_tr.document().setDefaultTextOption(to_)
    dv.addWidget(self.d_tr)
    db = QtWidgets.QHBoxLayout()
    db.setSpacing(6)
    self.tok_lbl = ElideLabel("", "stepSub")
    db.addWidget(self.tok_lbl, 1)
    db.addWidget(button("انسخ الأصل", "quiet", lambda: self.d_tr.setPlainText(self.d_src.toPlainText())))
    db.addWidget(button("ترجمة آلية", "quiet", self.detail_auto))
    db.addWidget(button("تراجع", "quiet", lambda: self.d_tr.setPlainText(
        self.proj.memory.get(getattr(self, "_cur", None) or "", "")), "يرجع آخر نص محفوظ لهذه الجملة"))
    db.addSpacing(8)
    db.addWidget(button("احفظ", "white", self.detail_save, "يحفظ وينتقل للجملة التالية (Ctrl+Enter)"))
    dv.addLayout(db)
    sc = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+Return"), self.d_tr)
    sc.setContext(Qt.ShortcutContext.WidgetShortcut)
    sc.activated.connect(lambda *_: self.detail_save())
    col.addWidget(det)
    body.addLayout(col, 1)

    gc = card()
    self.ed_gloss = gc
    gc.setFixedWidth(300)
    gv = QtWidgets.QVBoxLayout(gc)
    gv.setContentsMargins(22, 20, 22, 20)
    gv.setSpacing(12)
    gh = QtWidgets.QHBoxLayout()
    gh.addWidget(label("المسرد", "h2"))
    gh.addStretch(1)
    gh.addWidget(button("أضف كلمة", "goldLink", self.gloss_quick_add))
    gv.addLayout(gh)
    gv.addWidget(label("أسماء وكلمات تُترجم دائماً بالطريقة نفسها في كل ألعابك.", "stepSub", True))
    self.ed_gloss_rows = QtWidgets.QVBoxLayout()
    self.ed_gloss_rows.setSpacing(0)
    gv.addLayout(self.ed_gloss_rows)
    self.ed_gloss_all = button("", "quiet", lambda: self.go(2))
    gv.addWidget(self.ed_gloss_all, 0, Qt.AlignmentFlag.AlignLeft)
    body.addWidget(gc, 0, Qt.AlignmentFlag.AlignTop)
    v.addWidget(self.ed_split, 1)
    # لا لعبة مفتوحة
    self.empty_ed = empty_state("book", "لا توجد لعبة مفتوحة للمراجعة",
                                "افتح صفحة لعبة معرّبة واختر «مراجعة الترجمة» لتعديل نصوصها هنا.",
                                "اذهب للمكتبة", lambda: self.go(0))
    v.addWidget(self.empty_ed, 1)
    self.ed_split.hide()
    bar.hide()
    self.search.hide()
    self.ed_filter("all")
    return page

def ed_filter(self, k):
    """التبويب المعروض: all / look / edited / none، و«done» من قائمة المزيد."""
    self.fmodel.set(mode=k)
    for k_, b in self.ed_tabs.items():
        b.setChecked(k_ == k)
    self.ed_retr.setText("ترجم ما لم يُترجم" if k == "none" else "أعد ترجمة ما يحتاج نظرة")
    self.update_stats()
    if self.fmodel.rowCount():
        self.table.setCurrentIndex(self.fmodel.index(0, 2))

def ed_retranslate(self):
    if self.fmodel.mode == "none":
        self.translate_missing()
    else:
        self.run_translate([s for s in self.model.rows if self.model.needs_look(s)])

def gloss_side_refresh(self):
    """بطاقة المسرد بجانب المراجعة: آخر ما أُضيف، والبقية في صفحته."""
    if getattr(self, "ed_gloss_rows", None) is None:
        return
    lay = self.ed_gloss_rows
    while lay.count():
        x = lay.takeAt(0).widget()
        x.hide()
        x.deleteLater()
    rows = [r for r in cfg.get("glossary", []) if r and r[0]]
    for term, tr in rows[::-1][:8]:
        f = QtWidgets.QFrame()
        f.setObjectName("opsRow")
        h = QtWidgets.QHBoxLayout(f)
        h.setContentsMargins(0, 9, 0, 9)
        h.setSpacing(12)
        a, b = ElideLabel(tr or "كما هي", "recAr"), ElideLabel(term, "recEn")
        b.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)
        h.addWidget(a, 1)
        h.addWidget(b, 1)
        lay.addWidget(f)
    self.ed_gloss_all.setText("كل المسرد (%d)" % len(rows) if len(rows) > 8 else "افتح المسرد")
    self.model.terms = {r[0].strip().lower() for r in rows}
    self.model.refresh()

def gloss_quick_add(self):
    """«أضف كلمة» من المراجعة: الكلمة المحددة في الأصل، أو الجملة نفسها إن كانت قصيرة."""
    src = self.d_src.textCursor().selectedText() or self.d_src.toPlainText().strip()
    d, v = self.ds_dialog("أضف كلمة للمسرد", 420)
    a = QtWidgets.QLineEdit(src if len(src) <= 40 else "")
    b = QtWidgets.QLineEdit(self.d_tr.toPlainText().strip() if a.text() == self.d_src.toPlainText().strip() else "")
    v.addWidget(self.ds_field("الكلمة الأصلية", a))
    v.addWidget(self.ds_field("ترجمتها دائماً", b, "اتركها فارغة لتبقى الكلمة كما هي بلا ترجمة."))
    self.ds_dialog_buttons(d, v, "إضافة")
    if d.exec() == QtWidgets.QDialog.DialogCode.Accepted and a.text().strip():
        self.add_gloss_row(a.text().strip(), b.text().strip())
        self.save_gloss()

# ================= صفحة المسرد =================
def build_glossary(self):
    main_ = self

    class GlPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            v.setContentsMargins(m, 36, m, 28)
    page = GlPage()
    v = QtWidgets.QVBoxLayout(page)
    v.setSpacing(18)
    hd = QtWidgets.QHBoxLayout()
    hd.setSpacing(12)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(0)
    tv.addWidget(label("المسرد", "pageH1"))
    self.gloss_sub = label("", "pageSub")
    tv.addWidget(self.gloss_sub)
    hd.addLayout(tv, 1)
    self.gloss_del = button("احذف المحدد", "quiet", self.del_gloss)
    hd.addWidget(self.gloss_del, 0, Qt.AlignmentFlag.AlignVCenter)
    hd.addWidget(button("أضف كلمة", "white", lambda: self.add_gloss_row("", "", True)), 0, Qt.AlignmentFlag.AlignVCenter)
    v.addLayout(hd)
    self.gloss = QtWidgets.QTableWidget(0, 2)
    self.gloss.setObjectName("glossTable")
    self.gloss.setHorizontalHeaderLabels(["الكلمة الأصلية", "ترجمتها دائماً (فارغة: تبقى كما هي)"])
    hh = self.gloss.horizontalHeader()
    hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
    hh.setHighlightSections(False)
    hh.setMinimumHeight(38)
    hh.setDefaultAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignAbsolute)
    self.gloss.verticalHeader().hide()
    self.gloss.verticalHeader().setDefaultSectionSize(46)
    self.gloss.setShowGrid(False)
    self.gloss.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    self.gloss.setItemDelegate(HairDelegate(self.gloss))
    for term, tr in cfg.get("glossary", []):
        self.add_gloss_row(term, tr)
    self.gloss.itemChanged.connect(self.save_gloss)
    self.gloss.itemSelectionChanged.connect(lambda: self.gloss_del.setVisible(bool(self.gloss.selectedIndexes())))
    self.gloss_del.hide()
    v.addWidget(self.gloss, 3)
    self.gloss_empty = empty_state("book", "المسرد فارغ",
                                   "أضف أسماء الشخصيات والمصطلحات لتُترجم دائماً بنفس الطريقة في كل ألعابك.",
                                   "أضف أول كلمة", lambda: self.add_gloss_row("", "", True), compact=True)
    v.addWidget(self.gloss_empty, 3)
    self.gloss_empty_sync()
    v.addWidget(label("سياق اللعبة", "h2"))
    v.addWidget(ar_label("يُرسل مع الترجمة لخدمات الذكاء الاصطناعي، ولا يؤثر في Google Translate.", "stepSub", True))
    self.notes = QtWidgets.QPlainTextEdit(cfg.get("notes", ""))
    self.notes.setPlaceholderText("مثال: لعبة فانتازيا. البطل يتحدث بأسلوب ودّي. استخدم لغة عربية فصحى بسيطة.")
    self.notes.setFixedHeight(96)
    self.notes.textChanged.connect(lambda: (cfg.__setitem__("notes", self.notes.toPlainText()), save_cfg(cfg)))
    v.addWidget(self.notes)
    main_.gloss_side_refresh()
    return page

def gloss_empty_sync(self):
    e_ = getattr(self, "gloss_empty", None)
    if e_ is not None:
        n = self.gloss.rowCount()
        e_.setVisible(n == 0)
        self.gloss.setVisible(n > 0)
        self.gloss_sub.setText("أسماء وكلمات تُترجم دائماً بالطريقة نفسها" + (
            "، " + ar_n(n, "كلمة واحدة", "كلمتان", "كلمات", "كلمة") if n else ""))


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
    self.gloss_side_refresh()

def del_gloss(self):
    for r in sorted({i.row() for i in self.gloss.selectedIndexes()}, reverse=True):
        self.gloss.removeRow(r)
    self.save_gloss()
    self.gloss_empty_sync()

# ================= صفحة الإعدادات =================
def build_settings(self):
    c1 = QtWidgets.QFrame()
    v1 = QtWidgets.QVBoxLayout(c1)
    v1.setContentsMargins(0, 0, 0, 0)
    v1.setSpacing(12)
    v1.addWidget(label("تُستعمل لكل لعبة جديدة، ويمكنك تغييرها لكل لعبة من صفحتها.", "setDesc", True))
    # ثلاثة اختيارات كبيرة: جوجل، النموذج المحلي، وأي خدمة أخرى (قائمتها self.prov تظهر مع الاختيار الثالث)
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
    self.test_lbl = label("يرسل جملة قصيرة للخدمة المختارة ويعرض ردها.", "setDesc", True)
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

    self.src_lang = QtWidgets.QComboBox()
    for code, name in [("auto", "تلقائي"), ("en", "الإنجليزية"), ("ja", "اليابانية"), ("zh", "الصينية"),
                       ("ko", "الكورية"), ("ru", "الروسية"), ("es", "الإسبانية"), ("fr", "الفرنسية"),
                       ("de", "الألمانية"), ("pt", "البرتغالية")]:
        self.src_lang.addItem(name, code)
    i = self.src_lang.findData(cfg.get("source_lang", "auto"))
    self.src_lang.setCurrentIndex(max(0, i))
    self.src_lang.setMinimumWidth(170)
    self._loading = False
    self.load_provider_fields()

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
    self.live_fast = Switch()
    self.live_fast.setChecked(cfg.get("live_fast", True))
    self.live_fast.setToolTip("النماذج المحلية تتأخر ثواني في كل جملة. يبقى نموذجك المحلي لتعريب اللعبة كاملة مسبقاً.")
    self.live_fast.toggled.connect(lambda on: (cfg.__setitem__("live_fast", bool(on)), save_cfg(cfg)))
    self.fast_first = Switch()
    self.fast_first.setChecked(cfg.get("fast_first", True))
    self.fast_first.setToolTip("بدل انتظار ساعات: تصبح اللعبة جاهزة خلال دقائق، ويستبدل نموذجك المحلي الترجمات تدريجياً بترجمة أفضل.")
    self.fast_first.toggled.connect(lambda on: (cfg.__setitem__("fast_first", bool(on)), save_cfg(cfg),
                                                self.resume_refines() if on else self.pause_refine()))
    self.auto_refine = Switch()
    self.auto_refine.setObjectName("autoRefine")
    self.auto_refine.setChecked(bool(cfg.get("auto_refine")))
    self.auto_refine.setToolTip("يبدأ في الخلفية بعد التعريب وأنت تلعب، ويستهلك من حصة الخدمة اليومية. "
                                "بدونه يظهر اقتراح التحسين في صفحة اللعبة.")
    self.auto_refine.toggled.connect(lambda on: (cfg.__setitem__("auto_refine", bool(on)), save_cfg(cfg)))
    self.ai_order_btn = button("ترتيب", "pillBtn", self.ai_order_dialog)
    self.ai_order_btn.setObjectName("aiOrder")
    self.faithful = Switch()
    self.faithful.setObjectName("faithfulTr")
    self.faithful.setChecked(cfg.get("faithful", True) is not False)
    self.faithful.toggled.connect(lambda on: (cfg.__setitem__("faithful", bool(on)), save_cfg(cfg)))
    self.unity_prefill = Switch()
    self.unity_prefill.setObjectName("unityPrefill")
    self.unity_prefill.setChecked(cfg.get("unity_prefill", True) is not False)
    self.unity_prefill.setToolTip("يقرأ ملفات اللعبة دون تعديلها ويترجم ما فيها مع التعريب. "
                                  "أول مرة أبطأ لكثرة النصوص، وبعدها تُترجم الجديدة فقط.")
    self.unity_prefill.toggled.connect(lambda on: (cfg.__setitem__("unity_prefill", bool(on)), save_cfg(cfg)))

    self._set_rows = []  # (الصف، نصه) للبحث في الإعدادات
    srow = self.set_srow
    c4 = None
    if os.name != "nt":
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
        self.runner_app_lbl = label(os.path.basename(cfg.get("win_runner_app") or "") or "لم يُختر", "setDesc", True)
        wrows.append(srow("تطبيق آخر", self.runner_app_lbl, button("اختيار تطبيق…", "pillBtn", self.pick_runner_app)))
        self.runner_found = label("", "setDesc", True)
        wrows.append(srow("المكتشف على جهازك", self.runner_found, None))
        if not WINE_HIDDEN:
            wrows.append(srow("تثبيت أو إصلاح Wine", "يفحص Wine ويصلح مشاكله الشائعة خطوة بخطوة.",
                              button("فحص وإصلاح", "pillBtn", lambda: self.wine_doctor_ui())))
        c4 = self.set_card(wrows)
        self.runner.currentIndexChanged.connect(lambda *_: (cfg.__setitem__("win_runner", self.runner.currentData()),
                                                             save_cfg(cfg), self.update_runner_status()))
        self.update_runner_status()

    self.acct_rows = {}
    self.acct_icons = {}
    arows = []
    for kind in ACCT_KINDS:
        st_ = label("", "setDesc", True)
        b_ = button("", "pillBtn", lambda k=kind: self.account_toggle(k))
        bi_ = QtWidgets.QLabel()
        bi_.setFixedWidth(26)
        self.acct_icons[kind] = bi_
        arows.append(srow(STORE_NAMES[kind], st_, b_, icon=bi_))
        self.acct_rows[kind] = (st_, b_)
    self.acct_icons_sync()
    self.sgdb_e = QtWidgets.QLineEdit(cfg.get("sgdb_key", ""))
    self.sgdb_e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    self.sgdb_e.setPlaceholderText("مفتاح SteamGridDB")
    self.sgdb_e.setMinimumWidth(200)
    self.sgdb_e.textChanged.connect(lambda t: (cfg.__setitem__("sgdb_key", t.strip()), save_cfg(cfg)))
    c5 = QtWidgets.QWidget()
    v5 = QtWidgets.QVBoxLayout(c5)
    v5.setContentsMargins(0, 0, 0, 0)
    v5.setSpacing(DS_SPACE[5])
    v5.addWidget(label("ادخل بحساباتك لتظهر ألعابك في المكتبة وتثبّت غير المثبتة منها بضغطة. الدخول من صفحة المنصة الرسمية: "
                       "البرنامج لا يرى كلمة المرور ولا يحفظها، ويحفظ رمز الدخول فقط على جهازك.", "setDesc", True))
    v5.addWidget(self.set_group("المنصات", arows))
    v5.addWidget(self.set_group("أغلفة الألعاب", [
        srow("مفتاح SteamGridDB", "مع مفتاحه المجاني يجلب البرنامج أغلفة لكل الألعاب وليس ألعاب Steam فقط، "
             "وتختار الغلاف أو الأيقونة من قائمة أي لعبة.",
             self.set_ctl(button("احصل على مفتاح", "goldLink", lambda: self.open_url(SGDB_KEY_URL)), self.sgdb_e)),
        srow("تحديث أغلفة كل الألعاب", "يجلبها من جديد لكل ألعاب المكتبة.",
             button("تحديث الآن", "pillBtn", self.refetch_all_covers))]))
    self.accounts_refresh()

    for w in (self.key, self.base_e, self.region_e):
        w.textChanged.connect(self.save_settings)
    self.model_cb.currentTextChanged.connect(self.save_settings)
    self.local_cb.currentIndexChanged.connect(lambda *_: (self.save_settings(), self.check_local(True)))
    self.prov.currentIndexChanged.connect(self.on_prov_changed)
    self.src_lang.currentIndexChanged.connect(self.save_settings)
    self.wrap.valueChanged.connect(self.save_settings)
    self.strip.toggled.connect(self.save_settings)
    return self.build_settings_shell(c1, c4, c5)

def set_row(self, title, desc, control, below=None, icon=None):
    """صف الإعداد، المكوّن الأساسي في لغة التصميم: عنوان، شرح، وعنصر تحكم واحد في الطرف.
    desc نص ثابت أو QLabel يتغير نصه (حالة حساب مثلاً). below: محتوى عريض تحت العنوان بعرض الصف. icon: QLabel قبل العنوان."""
    f = QtWidgets.QFrame()
    f.setObjectName("setRow")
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
    """صف في الإعدادات العامة: مثل set_row ويدخل في بحث الإعدادات."""
    f = self.set_row(title, desc, control, below, icon)
    self._set_rows.append((f, (title or "") + " " + (desc if isinstance(desc, str) else "")))
    return f

def acct_icons_sync(self):
    """شعارات المنصات في «الحسابات» بلون المظهر الحالي."""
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
    """مجموعة إعدادات: عنوانها (ومعه فعل اختياري في طرفه) فوق صفوفها."""
    w = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(DS_SPACE[1])
    h = QtWidgets.QHBoxLayout()
    h.addWidget(label(title, "setGroup"), 1)
    if action is not None:
        h.addWidget(action)
    v.addLayout(h)
    v.addWidget(self.set_card(rows))
    return w

def build_settings_shell(self, c1, c4, c5):
    """«السهل الممتنع»: عنوان كبير، قائمة أقسام يميناً، وبجانبها محتوى القسم بعرض 640 صفوفاً يفصلها خط رفيع."""
    c1.setObjectName("setCard")

    set_rows = self._set_rows
    srow = self.set_srow
    rows_card = self.set_card

    # قسم «عام»: صفوف بأيقونة وعنوان ووصف والزر في الطرف
    theme_b = button("تبديل", "pillBtn", self.toggle_theme)
    rep_tok = QtWidgets.QLineEdit(cfg.get("gh_report_token") or "")
    rep_tok.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    rep_tok.setPlaceholderText("مفتاح GitHub (github_pat_…)")
    rep_tok.setMinimumWidth(200)
    rep_tok.editingFinished.connect(
        lambda: (cfg.__setitem__("gh_report_token", rep_tok.text().strip()), save_cfg(cfg),
                 self.statusBar().showMessage("✔ حُفظ مفتاح رفع التقارير", 5000)))
    tel_cb = Switch()
    self.tel_cb = tel_cb
    tel_cb.setChecked(cfg.get("telemetry", True) is not False)
    tel_cb.toggled.connect(lambda on: (cfg.__setitem__("telemetry", bool(on)), save_cfg(cfg)))
    sync_cb = Switch()
    sync_cb.setChecked(cfg.get("tr_sync", True) is not False)
    sync_cb.toggled.connect(lambda on: (cfg.__setitem__("tr_sync", bool(on)), save_cfg(cfg)))
    rear_cb = Switch()
    rear_cb.setChecked(cfg.get("auto_rearabize", True) is not False)
    rear_cb.toggled.connect(lambda on: (cfg.__setitem__("auto_rearabize", bool(on)), save_cfg(cfg)))
    auto_cb = Switch()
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

    def _big_pick(i):
        cfg["big_mode"] = ("auto", "on", "off")[i]
        save_cfg(cfg)
        self.set_big(big_wanted())
    self.big_combo.currentIndexChanged.connect(_big_pick)
    rail_cb = Switch()
    rail_cb.setChecked(bool(cfg.get("rail_hover", False)))

    def _rail_hover(on):
        cfg["rail_hover"] = bool(on)
        save_cfg(cfg)
        try:
            self.rail_fx.hover = bool(on)
        except AttributeError:
            pass
    rail_cb.toggled.connect(_rail_hover)
    snd_cb = Switch()
    snd_cb.setChecked(cfg.get("ui_sounds", True) is not False)
    snd_cb.toggled.connect(lambda on: (cfg.__setitem__("ui_sounds", bool(on)), save_cfg(cfg),
                                       on and getattr(qt_gui, "snd", None) and qt_gui.snd.play("chime")))
    amb_cb = Switch()
    amb_cb.setChecked(bool(cfg.get("ambient", False)))
    amb_cb.toggled.connect(lambda on: (cfg.__setitem__("ambient", bool(on)), save_cfg(cfg)))
    vid_cb = Switch()
    vid_cb.setChecked(cfg.get("media_autoplay", True) is not False)
    vid_cb.toggled.connect(lambda on: (cfg.__setitem__("media_autoplay", bool(on)), save_cfg(cfg)))
    self.start_combo = QtWidgets.QComboBox()
    self.start_combo.setObjectName("startPage")
    self.start_combo.addItems(["المكتبة", "آخر لعبة لعبتها"])
    self.start_combo.setCurrentIndex(1 if cfg.get("start_page") == "last" else 0)
    self.start_combo.currentIndexChanged.connect(
        lambda i: (cfg.__setitem__("start_page", "last" if i == 1 else "library"), save_cfg(cfg)))
    rec_cb = Switch()
    rec_cb.setChecked(cfg.get("lib_recent", True) is not False)
    rec_cb.toggled.connect(lambda on: (cfg.__setitem__("lib_recent", bool(on)), save_cfg(cfg), self.refresh_library()))
    group = self.set_group

    upd_b = button("فحص التحديث", "pillBtn", self.check_update_now)
    bug_b = button(" أبلغ عن مشكلة", "pillBtn", lambda: self.show_settings("support"))
    bug_b.setIcon(make_icon("bug", colors["text"], 18))
    live_row = srow("الترجمة أثناء اللعب", self.live_lbl, None)
    during = [
        srow("بلا تلطيف", "الشتائم والألفاظ الجريئة بقوتها كما كتبها المؤلف. مع Google وMicrosoft "
             "يصحح البرنامج الواضح منها، وتجد الباقي في «مراجعة الترجمة».", self.faithful),
        srow("ترجم بسرعة أولاً، ثم حسّن", "مع النموذج المحلي: تلعب خلال دقائق، ويستبدل النموذج الترجمات تدريجياً في الخلفية.",
             self.fast_first),
        srow("حسّن تلقائياً بعد Google وMicrosoft", "يمر الذكاء الاصطناعي على الترجمة وأنت تلعب، إن كان عندك مفتاح.",
             self.auto_refine),
        srow("ترتيب خدمات الذكاء الاصطناعي", "إن نفد رصيد خدمة أو رفضت جملة، يكمل التحسين بالتالية من خدماتك.",
             self.ai_order_btn),
        srow("ترجم ملفات Unity مقدماً", "القصة معرّبة من أول سطر، بلا تعديل ملفات اللعبة.", self.unity_prefill),
        srow("Google أثناء اللعب", "مع النموذج المحلي: ما يظهر لأول مرة وأنت تلعب يترجمه Google، فهو أسرع بكثير.",
             self.live_fast),
        live_row,
        srow("لغة اللعبة الأصلية", "اتركها تلقائية إلا إن أخطأ التعرّف عليها.", self.src_lang),
    ]
    sections = [
        ("translate", "الترجمة", "خدمة الترجمة", [
            c1, group("أثناء الترجمة", during),
            rows_card([srow("لعبة لم تتعرّب كما ينبغي؟", "أرسل تقريراً بوصف وصورة، ونصلحها في إصدار قادم.", bug_b)])]),
        ("display", "الخطوط والنص", "عرض النص داخل اللعبة", [rows_card([
            srow("طول السطر", "عدد الحروف قبل الانتقال لسطر جديد. التلقائي يناسب عرض نافذة الحوار، ويمكن تغييره لكل لعبة.",
                 self.wrap),
            srow("حذف التشكيل", "يفيد مع خطوط الألعاب التي تعرضه بشكل سيئ.", self.strip)])]),
        ("big", "الشاشة الكبيرة", None, [rows_card([
            srow("وضع الشاشة الكبيرة",
                 "واجهة مكبّرة بملء الشاشة تُدار بيد التحكم، تناسب التلفاز وSteam Deck. F11 للتبديل.", self.big_combo)])]),
        ("general", "المظهر والمكتبة", "المظهر", [
            rows_card([
                srow("المظهر", "داكن أو فاتح.", theme_b),
                srow("لون التمييز", "لون الأزرار الأساسية وخط التقدّم في البرنامج كله.", sw_box),
                srow("أصوات الواجهة", "نقرة خفيفة عند التنقل، ونغمة عند اكتمال التعريب.", snd_cb),
                srow("إضاءة الغلاف", "الخلفية تأخذ لون الغلاف أو المشهد المعروض.", amb_cb),
                srow("تمديد الشريط الجانبي عند الوقوف عليه", "وهو مطوي: يظهر أسماء الأقسام حين تقف عليه بالفأرة.", rail_cb)]),
            group("المكتبة", [
                srow("الصفحة عند فتح البرنامج", "المكتبة، أو صفحة آخر لعبة لعبتها.", self.start_combo),
                srow("بطاقة «آخر ما لعبت»", "آخر لعبة لعبتها ببطاقة عريضة أعلى المكتبة.", rec_cb),
                srow("شكل صفحة اللعبة", "مدمج: المعرض وبجانبه بطاقتا التعريب والتشغيل. لوحة معلومات: «العب» تحت المعرض ومعلومات اللعبة بجانبه.",
                     self.game_layout_combo()),
                srow("تشغيل المقطع تلقائياً", "في صفحة اللعبة، بلا صوت بعد ثانيتين. ضغطة عليه تشغّل الصوت.", vid_cb),
                srow("جولة الترحيب", "الشاشات التعريفية التي تظهر أول مرة.",
                     button("عرض", "pillBtn",
                            lambda: setattr(self, "_onb", Onboarding(self.centralWidget(), lambda: None))))])]),
        ("accounts", "الحسابات", None, [c5]),
        ("updates", "التحديثات", None, [rows_card([
            srow("الإصدار", "معرّب الألعاب %s" % VERSION, upd_b),
            srow("التحديث التلقائي", "يفحص GitHub عند الفتح وكل 10 دقائق، ويخبرك حين يجهز إصدار أحدث.", auto_cb),
            srow("إعادة التعريب بعد تحديث اللعبة",
                 "إذا حدّث Steam أو itch لعبة معرّبة، يعيد تعريبها من الترجمات المحفوظة، ولا يترجم إلا الجديد.", rear_cb)])]),
    ]

    def add(at, key_, title_, head_, fn_):
        """قسم إضافي: خطأ فيه لا يمنع فتح الإعدادات."""
        try:
            sections.insert(len(sections) if at is None else at, (key_, title_, head_, fn_()))
        except Exception as _ex:  # noqa
            print("settings %s:" % key_, _ex)
    if steamwin_installed() or steam_agent_known():
        add(next(i for i, s_ in enumerate(sections) if s_[0] == "accounts") + 1, "steam", "Steam", None, self.steam_section)
    for k_ in self.STORE_CARDS:
        add(next(i for i, s_ in enumerate(sections) if s_[0] == "updates"), k_, STORE_NAMES[k_], None,
            lambda k_=k_: self.store_section(k_))
    add(next(i for i, s_ in enumerate(sections) if s_[0] == "updates") + 1, "notes", "ملاحظات التحديث",
        None, lambda: [self.build_patch_notes_section(srow, rows_card)])
    if c4 is not None:
        sections.append(("windows", "ألعاب Windows", None, [c4]))
    add(None, "storage", "التخزين", None, lambda: [
        self.build_storage_section(srow, rows_card),
        rows_card([srow("مجلد بيانات البرنامج", "ذاكرة الترجمة والأغلفة والسجلات محفوظة هنا على جهازك.",
                        button("فتح المجلد", "pillBtn", lambda: self.open_folder(CACHE_DIR)))]),
        self.danger_card(srow)])
    add(None, "support", "الخصوصية والتقارير", "الإبلاغ عن مشكلة", lambda: [
        self.build_support_section(),
        group("الخصوصية", [
            srow("إرسال تقارير الأخطاء تلقائياً",
                 "حين يتعطل البرنامج أو يتعذر تعريب يصل الخطأ للمطوّر: نوعه ومكانه، والإصدار والنظام واسم اللعبة. "
                 "بلا مفاتيحك ولا كلمات مرورك، ومسارات جهازك تُخفى.", tel_cb),
            srow("رفع التقارير إلى GitHub",
                 "ضع مفتاحاً يكتب على مستودع التقارير الخاص (%s) فقط، فيرتفع كل تقرير وحده." % REPORT_REPO, rep_tok),
            srow("مزامنة التعريبات بين أجهزتك",
                 "بنفس المفتاح: تُرفع ترجمات كل لعبة بعد تعريبها، وتُجلب على جهازك الآخر فلا تُترجم من جديد.", sync_cb)])])
    add(None, "about", "حول", None, lambda: [self.build_about_section(srow, rows_card)])

    main_ = self

    class SetPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            wide = self.width() >= 900
            pv.setContentsMargins(48 if wide else 28, 36, 48 if wide else 28, 0)
            hl.setSpacing(56 if wide else 28)
            nav.setFixedWidth((280 if BIGMODE["on"] else 200) if wide else 180)
            main_.set_find.setVisible(self.height() >= 560)
    page = SetPage()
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
    sfind = QtWidgets.QLineEdit()
    sfind.setObjectName("setFind")
    sfind.setPlaceholderText("ابحث في الإعدادات…")
    sfind.setClearButtonEnabled(True)
    nv.addWidget(sfind)
    self.set_find = sfind
    nv.addSpacing(8)
    stack = self.set_stack = QtWidgets.QStackedWidget()
    grp = QtWidgets.QButtonGroup(nav)
    self.set_secs = {}
    nav_btns = []
    for i, (key, title, head_, cards_) in enumerate(sections):
        b = QtWidgets.QPushButton()
        b.setObjectName("setNavBtn")
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # النقر لا يترك القسم السابق مظللاً
        b.setText(title)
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
        bv.setContentsMargins(0, 4, 0, 40)
        bv.setSpacing(12)
        bv.addWidget(label(head_ or title, "setH1"))
        for n_, c in enumerate(cards_):
            if n_:
                bv.addSpacing(24)
            bv.addWidget(c)
        bv.addStretch(1)
        body.setMaximumWidth(820 if key == "storage" else 640)
        sc.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignAbsolute)
        sc.setWidget(body)
        stack.addWidget(sc)

        def _show(_=False, i=i, b=b, key=key):
            b.setChecked(True)
            changed = stack.currentIndex() != i
            stack.setCurrentIndex(i)
            cfg["settings_sec"] = key
            if changed and page.isVisible():  # انتقال ناعم بين الأقسام
                self.fade_in(stack.currentWidget().widget(), DS_MOTION["base"])
            if key == "storage":
                self.storage_refresh()
            elif key == "steam":
                self.steam_settings_load()
            elif key in self.STORE_CARDS:
                self.store_settings_load()
            elif key == "support":
                self.report_form_games()
                self.report_history()
        # toggled وليس clicked: يعمل بالفأرة ولوحة المفاتيح وأدوات الوصول (VoiceOver يبدّل الزر ولا «ينقره»)
        b.toggled.connect(lambda on, f=_show: on and f())
        self.set_secs[key] = _show
    nv.addStretch(1)
    self.set_pill = SlidePill(nav, nav_btns)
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
    (self.set_secs.get(cfg.get("settings_sec")) or self.set_secs["translate"])()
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
    f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر التطبيق الذي يشغّل ألعاب Windows", start,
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
    self.prov_radios[p if p in ("google", "ollama") else "other"].setChecked(True)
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
           self.prov: p not in ("google", "ollama"), self.model_cb: llm, self.base_e: p in ("custom", "lmstudio"),
           self.local_cb: p == "ollama"}
    for w, on in vis.items():
        self.prov_rows[w].setVisible(on)
    self.prov_desc.setText(sp.get("desc", ""))
    self.prov_desc.setVisible(p not in ("google", "ollama"))
    self.get_key_btn.setText("احصل على مفتاح" if sp["key"] else ("الموقع" if sp.get("url") else ""))
    self.get_key_btn.setVisible(bool(sp.get("url")) and p not in ("google", "ollama"))
    self._loading = False
    self.save_settings()

def prov_pick(self, k):
    """اختيار بطاقة خدمة: «أخرى» ترجع لآخر خدمة استُعملت غير جوجل والمحلي."""
    if k == "other":
        if self.cur_prov() not in ("google", "ollama"):
            return
        k = cfg.get("prov_other")
        if k not in PROVIDER_SPECS or k in ("google", "ollama"):
            k = next((x for x in cfg.get("keys") or {} if (cfg["keys"][x] or "") and x in PROVIDER_SPECS), "gemini")
    self.prov.setCurrentIndex(self.prov.findData(k))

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
    if p not in ("google", "ollama"):
        cfg["prov_other"] = p
    cfg.setdefault("keys", {})[p] = self.key.text().strip()
    cfg.setdefault("models", {})[p] = model
    cfg.setdefault("bases", {})[p] = self.base_e.text().strip()
    cfg.update(provider=p, api_key=self.key.text().strip(), model=model,
               base_url=self.base_e.text().strip() if p in ("custom", "lmstudio") else "",
               region=self.region_e.text().strip(), source_lang=self.src_lang.currentData(),
               wrap=self.wrap.value() if hasattr(self, "wrap") else cfg.get("wrap", 0),
               strip=self.strip.isChecked() if hasattr(self, "strip") else cfg.get("strip", False))
    save_cfg(cfg)

def fetch_models(self):
    p, key, base = self.cur_prov(), self.key.text().strip(), self.base_e.text().strip()
    self.fetch_btn.setEnabled(False)
    self.test_lbl.setText("⏳ جارٍ جلب النماذج...")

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
                   "no_model": "Ollama يعمل، والنموذج غير منزّل بعد.",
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
                    "سينزّل البرنامج %s ويجهّزه تلقائياً.\n"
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
                                         self.local_lbl.setText("⬇️ جارٍ التنزيل... %d%%" % pct)))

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
    self.test_lbl.setText("⏳ جارٍ الاختبار...")

    def job():
        try:
            res, errs = make_translator(cfg).translate(["Start the game"])
            msg = ("✔ يعمل: " + res["Start the game"]) if res else ("✘ " + friendly_error(errs[0][1] if errs else "لم تصل الترجمة"))
            if res and time.time() < _GOOGLE_BLOCK["until"] and cfg.get("provider") == "google":
                msg = "✔ يعمل (عبر Microsoft مؤقتاً، لأن Google أوقف الطلبات لكثرتها): " + res["Start the game"]
        except Exception as e:  # noqa
            msg = "✘ " + friendly_error(e)
        self.bridge.ui.emit(lambda: self.test_lbl.setText(msg[:160]))
    threading.Thread(target=job, daemon=True).start()

