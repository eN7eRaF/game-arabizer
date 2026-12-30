# @arabizer-part indent=8
# ================= قاموس اللعبة في الخلفية (المنطق في translation/game_glossary.py) =================
def glossary_queue_add(self, p):
    """بعد التعريب، أو عند فتح صفحة اللعبة، أو بعد تعديل مصطلح: بلا سؤال ولا إشعار، وقبل ألعاب glossary_resume."""
    if p and p != self.glossary_root:
        if p in self.glossary_queue:
            self.glossary_queue.remove(p)
        self.glossary_queue.insert(0, p)
        self.glossary_since.setdefault(p, time.time())
    QtCore.QTimer.singleShot(0, self._next_glossary)


def glossary_due(self, p, e):
    """لعبة معرّبة لم يكتمل قاموسها (عُرّبت قبل 5.178.0، أو انقطع الإنترنت أثناء البحث)."""
    return bool(p and (e.get("done") or 0) > 0 and not e.get("restored") and not e.get("original")
                and cfg.get("auto_names", True) and not e.get("glossary_at") and p not in self.glossary_tried)


def glossary_page_opened(self, p, e):
    if self.glossary_due(p, e):
        self.glossary_queue_add(p)


def glossary_resume(self):
    """بعد فتح البرنامج ثم كل 3 ساعات: يمر وحده على كل الألعاب المعرّبة التي لم يكتمل قاموسها، بلا فتح صفحتها."""
    self.glossary_bg.start(3 * 3600 * 1000)
    self.glossary_tried.clear()
    for e in lib_load():
        p = e.get("path")
        if self.glossary_due(p, e) and p != self.glossary_root and p not in self.glossary_queue and os.path.exists(p):
            self.glossary_queue.append(p)  # بلا glossary_since: لا يؤخر التحسين بالذكاء الاصطناعي
    self._next_glossary()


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
    self.glossary_tried.add(root)
    self.glossary_root, self.glossary_stop = root, threading.Event()
    stop, snap = self.glossary_stop, dict(cfg)
    since = self.glossary_since.setdefault(root, time.time())
    e = lib_get(root) or {}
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
            r = glossary_run(root, snap, cb, stop)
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
            # ما عرّبه اللاعب الآن يبدأ فوراً، والألعاب السابقة بينها مهلة فلا يثقل الجهاز
            now = any(q in self.glossary_since for q in self.glossary_queue)
            QtCore.QTimer.singleShot(500 if now else 15000, self._next_glossary)
            QtCore.QTimer.singleShot(800, self.resume_refines)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def glossary_state(self, p):
    """سطر الحال فوق المصطلحات في صفحة اللعبة."""
    if p == self.glossary_root:
        return self.glossary_text
    if p in self.glossary_queue:
        return "يُراجع القاموس بعد قليل."
    m = glossary_meta(p)
    if m.get("wiki"):
        return "أنواع المصطلحات من ويكي اللعبة: %s.fandom.com" % m["wiki"]
    return "لم أجد ويكي لهذه اللعبة، فبُني القاموس من نصوصها." if m.get("asked") else ""


def game_sec_names(self, p, e, sec):
    """قاموس اللعبة: كل مصطلح ونوعه وعربيته."""
    pairs = names_load(p)
    if names_applied(p) is None and getattr(self, "_names_orig_for", None) != p:
        self._names_orig = {x[0]: x[1] for x in pairs}  # الكتابة الحالية = المطبّقة في الترجمات
        self._names_orig_for = p
    meta = glossary_meta(p)
    self.glossary_page_opened(p, e)
    nbtns = [button("اكتشاف المصطلحات الآن", "pillBtn", lambda: self.detect_names_ui(p))]
    if pairs and (e.get("done") or 0) > 0:
        nbtns.append(button("✔ تطبيق على اللعبة", "pillBtn", lambda: self.apply_names_ui(p)))
    nrows = [self.set_row("أسماء اللعبة ومصطلحاتها", "تُكتب بطريقة واحدة في كل الترجمة. عدّل أي مصطلح ثم اضغط «تطبيق على "
                          "اللعبة»: تُصحَّح جمله وحدها، وما كتبته بيدك لا يتغير." if pairs else
                          "لا توجد مصطلحات بعد. تُكتشف تلقائياً عند التعريب.", self.set_ctl(*nbtns))]
    self.glossary_line = label(self.glossary_state(p), "setDesc", True)
    if not self.glossary_line.text():  # setVisible(True) قبل وضعه في الصفحة يفتحه نافذة وحده
        self.glossary_line.hide()
    nrows.append(self.glossary_line)
    rule = QtWidgets.QComboBox()
    rule.setObjectName("namesRule")
    for k, nm in TERM_RULES:
        rule.addItem(nm, k)
    rule.setCurrentIndex(max(0, rule.findData(e.get("names_rule") or "kind")))
    rule.activated.connect(lambda *_: self.names_rule_set(p, rule.currentData()))
    nrows.append(self.set_row("كتابة المصطلحات", "حسب النوع: الشخصيات والأماكن بلفظها، والتعاويذ والأغراض بمعناها إن كان "
                              "واضحاً.", rule))
    for en, ar in list((meta.get("held") or {}).items())[:20]:
        if en not in {x[0] for x in pairs}:
            nrows.append(self.set_row(en, "ترجمته «%s» أخف من الأصل، فلم تُفرض. أضفه بالعربية التي تريدها." % ar,
                                      self.set_ctl()))
    self._name_edits = []
    for en, ar in [x[:2] for x in pairs][:60]:
        ed = QtWidgets.QLineEdit(ar)
        ed.setFixedWidth(220)
        ed.editingFinished.connect(lambda p=p: self.save_names_ui(p))
        rm = button("✕", "flat", lambda en=en, p=p: (names_save(p, [x[:2] for x in names_load(p) if x[0] != en]),
                                                     self.open_game(p)), "حذف المصطلح")
        t = meta["terms"].get(en) or {}
        nrows.append(self.set_row(en, TERM_KINDS.get(t.get("kind"), ""), self.set_ctl(ed, rm)))
        self._name_edits.append((en, ed))
    if len(pairs) > 60:
        nrows.append(label("و%s أخرى تُطبَّق ولا تظهر هنا." % ar_n(len(pairs) - 60, "مصطلح واحد", "مصطلحان", "مصطلحات",
                                                                   "مصطلحاً", "مصطلح"), "setDesc", True))
    n_en = QtWidgets.QLineEdit()
    n_en.setPlaceholderText("كما في اللعبة (مثل Akane)")
    n_en.setFixedWidth(180)
    n_ar = QtWidgets.QLineEdit()
    n_ar.setPlaceholderText("بالعربي (مثل أكاني)")
    n_ar.setFixedWidth(160)

    def add():
        en, ar = n_en.text().strip(), n_ar.text().strip()
        if en and ar:
            names_save(p, [[en, ar]] + [x[:2] for x in names_load(p) if x[0] != en])
            self.open_game(p)
    nrows.append(self.set_row("إضافة مصطلح", "", self.set_ctl(n_en, n_ar, button("إضافة", "pillBtn", add))))
    sec["ar"].append(self.set_group("قاموس اللعبة", nrows))


def names_rule_set(self, p, rule):
    lib_set(p, names_rule=rule)
    self.glossary_queue_add(p)
