# @arabizer-part indent=8
# ================= قاموس اللعبة في الخلفية (المنطق في translation/game_glossary.py) =================
def wolf_session_done(self, p, t0):
    """أُغلقت اللعبة: ما تُرجم أثناءها لأول مرة يصله القاموس و«بلا تلطيف» والتحسين كبقية نصوصها."""
    try:
        new = (lib_get(p) or {}).get("engine") == "wolf" and \
            any(os.path.getmtime(os.path.join(r, WOLF_LIVE_BOXES)) > t0 for r in wolf_live_roots(p))
    except OSError:
        return
    if new and not (p in self.glossary_queue and p not in self.glossary_live):
        self.glossary_queue_add(p)
        self.glossary_live.add(p)


def glossary_queue_add(self, p):
    """بعد التعريب أو بعد تعديل مصطلح: بلا سؤال ولا إشعار."""
    self.glossary_live.discard(p)
    if p and p != self.glossary_root:
        if p in self.glossary_queue:
            self.glossary_queue.remove(p)
        self.glossary_queue.insert(0, p)
        self.glossary_since.setdefault(p, time.time())
    QtCore.QTimer.singleShot(0, self._next_glossary)


def glossary_after_job(self, p):
    """بعد تعريب ناجح: يُبنى القاموس في التعريب الأول، أو إن لم يكتمل، أو تغيّرت مصطلحاته. لا يمر على الألعاب
    السابقة وحده: قراءة نصوص المكتبة كلها أثقلت جهاز المستخدم (5.179.1)."""
    if not (lib_get(p) or {}).get("glossary_at") or (names_applied(p) or {}) != {x[0]: x[1] for x in names_load(p)}:
        self.glossary_queue_add(p)


def glossary_holds(self, p):
    """القاموس يعمل على هذه اللعبة الآن (لا يكتب معه أحد)، أو دوره قريب."""
    return p == self.glossary_root or (p in self.glossary_queue
                                       and time.time() - self.glossary_since.get(p, 0) < GLOSSARY_WAIT)


def pause_glossary(self):
    if self.glossary_root:
        if self.glossary_root not in self.glossary_queue:
            self.glossary_queue.insert(0, self.glossary_root)
        self.glossary_stop.set()


def _next_glossary(self):
    if self.glossary_root or not self.glossary_queue:
        return
    root = None if self.busy else next((p for p in self.glossary_queue if p not in self.running and p != self.refine_root
                 and p != self.chat_root), None)
    if root is None:  # تعريب يعمل، أو اللعبة مفتوحة، أو يُحسّنها الذكاء الاصطناعي: بعدها
        if not self.glossary_timer.isActive():
            self.glossary_timer.start(20000)
            self._next_refine()
        return
    self.glossary_queue.remove(root)
    self.glossary_root, self.glossary_stop = root, threading.Event()
    stop, snap = self.glossary_stop, dict(cfg)
    since = self.glossary_since.setdefault(root, time.time())
    e = lib_get(root) or {}
    build = root not in self.glossary_live or bool(e.get("glossary_at"))  # لعبة سابقة لا يُبنى قاموسها وحده
    self.glossary_live.discard(root)
    if drafts_load(root) and e.get("refine_on", True) is not False and (fast_first_enabled(snap) or e.get("refine_provider")):
        QtCore.QTimer.singleShot(int(max(1, GLOSSARY_WAIT - (time.time() - since)) * 1000), stop.set)

    def say(text):
        def show():
            self.glossary_text = text
            try:
                if self.game_path == root and getattr(self, "glossary_line", None) is not None:
                    self.glossary_line.setText(text)
                    self.glossary_line.setVisible(bool(text))
            except RuntimeError:  # أُغلقت الصفحة
                pass
        self.bridge.ui.emit(show)

    def prog(d, n):
        say("يصحح الجمل المتأثرة: {:,} من {:,}".format(d, n))
    cb = Callbacks(log=lambda m: None, status=say, progress=prog, stop=stop)

    def job():
        r = None
        try:
            r = glossary_run(root, snap, cb, stop, build)
        except Exception as ex:  # noqa
            _diag("glossary: %r" % ex)

        def done():
            self.glossary_root, self.glossary_text = None, ""
            if r and r["fixed"]:
                self.ops_done.insert(0, (root, "القاموس", "✔ صُحّحت المصطلحات في " + ar_texts(r["fixed"]), time.time()))
                self.ops_refresh()
            if root not in self.glossary_queue:
                self.glossary_since.pop(root, None)
            say(self.glossary_state(root))
            self.world_refresh(root)
            QtCore.QTimer.singleShot(500, self._next_glossary)
            QtCore.QTimer.singleShot(800, self.resume_refines)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def glossary_state(self, p):
    """سطر الحال فوق المصطلحات في صفحة اللعبة."""
    if p == self.glossary_root:
        return self.glossary_text
    if p in self.glossary_queue:
        return "يُراجع القاموس بعد قليل."
    return world_source(glossary_meta(p))


def game_sec_names(self, p, e, sec):
    """«عالم اللعبة»: بطاقتها، وقاعدة كتابة أسمائها، وقاموسها حسب النوع. كل تعديل يُطبَّق وحده في الخلفية."""
    self.glossary_line = label(self.glossary_state(p), "setDesc", True)
    self.glossary_line.setContentsMargins(0, 0, 0, 12)
    if not self.glossary_line.text():  # setVisible(True) قبل وضعه في الصفحة يفتحه نافذة وحده
        self.glossary_line.hide()
    rule = QtWidgets.QComboBox()
    rule.setObjectName("namesRule")
    for k, nm in TERM_RULES:
        rule.addItem(nm, k)
    rule.setCurrentIndex(max(0, rule.findData(e.get("names_rule") or "kind")))
    rule.activated.connect(lambda *_: self.names_rule_set(p, rule.currentData()))
    self._name_edits, self._term_notes, self.world_kind = [], {}, "all"
    self.world_box = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(self.world_box)
    v.setContentsMargins(0, 0, 0, 0)
    self.world_card = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(self.world_card)
    v.setContentsMargins(0, 0, 0, 0)
    sec["ar"].append(self.set_group("عالم اللعبة", [
        self.glossary_line, self.world_card,
        self.set_row("كتابة الأسماء", "حسب النوع: الشخصيات والأماكن بلفظها، والتعاويذ والأغراض بمعناها إن كان واضحاً.", rule),
        self.world_box]))
    self.world_card_fill(p)
    self.world_terms_fill(p)


def _world_swap(self, box, w):
    """يضع w مكان ما في box."""
    lay = box.layout()
    while lay.count():
        old = lay.takeAt(0).widget()
        old.hide()
        old.deleteLater()
    lay.addWidget(w)


def world_card_fill(self, p, edit=False):
    """بطاقة اللعبة: ما هي، ونبرتها كما هي في نصوصها. edit: يكتبها اللاعب في مكانها، بلا نافذة."""
    c = card_view(p)
    tone = "نبرة الحوار كما هي في نصوصها: %s." % "، ".join(c["tone"]) if c["tone"] else ""
    if edit:
        ed = QtWidgets.QPlainTextEdit(c["about"])
        ed.setObjectName("worldCardEdit")
        ed.setAccessibleName("عن ماذا تتحدث اللعبة")
        ed.setPlaceholderText("عن ماذا تتحدث اللعبة، وكيف يتكلم أهلها")
        ed.setFixedHeight(120)

        def save(text):
            _got, cut = card_about_save(p, text)
            self.statusBar().showMessage("✔ حُفظت البطاقة بلا ما يذكر أعمار الشخصيات، ولا تزيد على 500 حرف" if cut else
                                         "✔ حُفظت البطاقة", 6000)
            self.world_card_fill(p)
        btns = [button("حفظ", "accentPill", lambda: save(ed.toPlainText())),
                button("إلغاء", "pillBtn", lambda: self.world_card_fill(p))]
        if c["mine"]:
            btns.append(button("أعد نص البرنامج", "pillBtn", lambda: save("")))
        return self._world_swap(self.world_card, self.set_row("البطاقة", tone, self.set_ctl(*btns), ed))
    body = None
    if c["about"]:
        body = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(body)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(DS_SPACE[1])
        dd, sw = self.desc_translated(c["about"], p)
        v.addWidget(dd)
        v.addWidget(sw, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    desc = "، ".join(x for x in ("كتبتها بيدك" if c["mine"] else "", tone) if x) or \
        ("" if body else "تُبنى وحدها عند تعريب اللعبة، ويقرؤها الذكاء الاصطناعي قبل أن يحسّن الترجمة.")
    b = button("تعديل", "pillBtn", lambda: self.world_card_fill(p, True))
    b.setAccessibleName("تعديل البطاقة")
    self._world_swap(self.world_card, self.set_row("البطاقة", desc, b, body))


def world_terms_fill(self, p, kind=None, room=60):
    """المصطلحات حسب النوع. تُبنى 60 صفاً في المرة: مئات الصفوف تبطئ فتح الصفحة."""
    self.world_kind = kind = kind or self.world_kind
    rows = world_terms(p)
    of = {k: [r for r in rows if k == "all" or r["kind"] == k or (k == "look" and r["look"])] for k, _ in TERM_GROUPS}
    if not of[kind]:
        self.world_kind = kind = "all"
    out = [self.set_row("القاموس", "كل مصطلح يُكتب بطريقة واحدة. عدّل أيها شئت: تُصحَّح جمله وحدها، وما كتبته لا يتغير."
                        if rows else "لا توجد مصطلحات بعد. تُكتشف تلقائياً عند التعريب.",
                        button("اكتشاف المصطلحات الآن", "pillBtn", lambda: self.detect_names_ui(p)))]
    if sum(1 for k, _ in TERM_GROUPS if of[k]) > 1:
        box = QtWidgets.QWidget()
        sp = box.sizePolicy()
        sp.setHeightForWidth(True)
        box.setSizePolicy(sp)
        fl = FlowLayout(box, 8)
        for k, nm in TERM_GROUPS:
            if of[k]:
                b = button("%s %d" % (nm, len(of[k])), "chipBtn", lambda k=k: self.world_terms_show(p, k))
                b.setCheckable(True)
                b.setChecked(k == kind)
                b.setProperty("termKind", k)
                fl.addWidget(b)
        pad = QtWidgets.QWidget()
        pv = QtWidgets.QVBoxLayout(pad)
        pv.setContentsMargins(0, 4, 0, 14)
        pv.addWidget(box)
        out.append(pad)
    self._name_edits, self._term_notes = [], {}
    for r in of[kind][:room]:
        en = r["en"]
        ed = QtWidgets.QLineEdit(r["ar"])
        ed.setFixedWidth(220)
        ed.setAccessibleName("عربية " + en)
        ed.editingFinished.connect(lambda p=p: self.save_names_ui(p))
        rm = button("✕", "flat", lambda en=en: self.world_term_remove(p, en), "حذف المصطلح")
        self._term_notes[en] = QtWidgets.QLabel(r["note"])
        out.append(self.set_row(en, self._term_notes[en], self.set_ctl(ed, rm)))
        self._name_edits.append((en, ed))
    left = len(of[kind]) - room
    if left > 0:
        out.append(self.set_row("بقي " + ar_n(left, "مصطلح واحد", "مصطلحان", "مصطلحات", "مصطلحاً", "مصطلح"), "تُطبَّق كلها على اللعبة.",
                                button("اعرض المزيد", "pillBtn", lambda: self.world_terms_show(p, kind, room + 60))))
    n_en = QtWidgets.QLineEdit()
    n_en.setPlaceholderText("كما في اللعبة (مثل Akane)")
    n_en.setFixedWidth(180)
    n_ar = QtWidgets.QLineEdit()
    n_ar.setPlaceholderText("بالعربي (مثل أكاني)")
    n_ar.setFixedWidth(160)

    def add():
        en, ar = n_en.text().strip(), n_ar.text().strip()
        if en and ar:
            self.save_names_ui(p)
            if terms_edit(p, {en: ar}):
                self.glossary_changed(p)
            self.world_terms_fill(p, "all")
    out.append(self.set_row("إضافة مصطلح", "", self.set_ctl(n_en, n_ar, button("إضافة", "pillBtn", add))))
    self._world_swap(self.world_box, self.set_card(out))


def world_refresh(self, p):
    """انتهى القاموس أو اكتُشفت مصطلحات والصفحة مفتوحة: تُعرض الجديدة، إلا أثناء كتابة اللاعب."""
    if self.game_path != p:
        return
    try:
        now = QtWidgets.QApplication.focusWidget()
        if now is None or not self.world_box.isAncestorOf(now):
            self.world_terms_fill(p)
        if self.world_card.findChild(QtWidgets.QPlainTextEdit) is None:
            self.world_card_fill(p)
    except RuntimeError:  # أُغلقت الصفحة
        pass


def world_terms_show(self, p, kind, room=60):
    self.save_names_ui(p)  # زر الماك لا يأخذ التركيز: الحقل المفتوح لم يُحفظ بعد
    self.world_terms_fill(p, kind, room)


def world_term_remove(self, p, en):
    self.save_names_ui(p)
    terms_remove(p, en)
    self.world_terms_fill(p)


def save_names_ui(self, p):
    """يحفظ ما كتبه اللاعب في الحقول المعروضة. لا شيء إن لم يتغير شيء."""
    try:
        now = {en: ed.text() for en, ed in self._name_edits}
    except RuntimeError:  # أُغلقت الصفحة
        return
    if not terms_edit(p, now):
        return
    notes = {r["en"]: r["note"] for r in world_terms(p)}
    for en, lb in self._term_notes.items():
        lb.setText(notes.get(en, ""))
        lb.setVisible(bool(lb.text()))
    self.glossary_changed(p)


def glossary_changed(self, p):
    """اللاعب غيّر مصطلحاً أو القاعدة: تُصحَّح الجمل المتأثرة وحدها في الخلفية، بلا زر. ينتظر 3 ثوانٍ ليجمع تعديلاته."""
    if ((lib_get(p) or {}).get("done") or 0) <= 0:
        return self.statusBar().showMessage("✔ حُفظ، ويُطبَّق عند تعريب اللعبة", 4000)
    self.statusBar().showMessage("✔ حُفظ، وتُصحَّح جمله في الخلفية", 4000)
    self.glossary_edited.add(p)
    self.glossary_edit_timer.start(3000)


def _glossary_edits_go(self):
    for p in list(self.glossary_edited):
        self.glossary_edited.discard(p)
        if p == self.glossary_root:  # يعمل الآن بالمصطلحات السابقة: يبدأ من جديد بما كتبه اللاعب
            self.pause_glossary()
        self.glossary_queue_add(p)


def names_rule_set(self, p, rule):
    lib_set(p, names_rule=rule)
    self.glossary_changed(p)
