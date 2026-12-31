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

# ================= خدمة الترجمة المختارة =================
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

