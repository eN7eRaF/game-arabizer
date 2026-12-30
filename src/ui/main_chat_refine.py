# @arabizer-part indent=8
# ================= «حسّن عبر المحادثة»: نافذة الدفعات (المنطق في translation/chat_refine.py) =================
def chat_refine_open(self, p, tries=240):
    """يفتح النافذة بعد أن يتوقف تحسين اللعبة في الخلفية: لو حفظ الاثنان معاً لمحا أحدهما عمل الآخر."""
    if (self.busy and p == getattr(self, "job_root", None)) or p in self.jq:
        QtWidgets.QMessageBox.information(self, "حسّن عبر المحادثة", "انتظر حتى ينتهي تعريب اللعبة، ثم حسّن ترجمتها.")
        return
    mine = p not in self.refine_paused  # أوقفناه نحن ← نكمله عند الإغلاق
    self.refine_paused.add(p)

    def resume():
        if mine:
            self.refine_paused.discard(p)
        QtCore.QTimer.singleShot(0, self._next_refine)

    def begin(left):
        if p in (self.refine_root, self.glossary_root):  # يُنهي الطلب الذي بيده ويحفظ
            if left <= 0:
                resume()
                self.statusBar().showMessage("تحسين اللعبة في الخلفية لم يتوقف بعد. جرّب بعد قليل.", 8000)
                return
            (self.pause_refine if self.refine_root == p else self.pause_glossary)()
            self.statusBar().showMessage("إيقاف تحسين اللعبة في الخلفية أولاً…", 2000)
            QtCore.QTimer.singleShot(500, lambda: begin(left - 1))
            return
        self.chat_root = p  # لا يبدأ تعريبها من جديد والنافذة مفتوحة
        try:
            self.chat_refine_dialog(p)
        except Exception as ex:  # noqa
            QtWidgets.QMessageBox.warning(self, "تعذر", friendly_error(str(ex)))
        finally:
            self.chat_root = None
            resume()
    begin(tries)


def chat_refine_dialog(self, p):
    ses = ChatRefine(p, cfg)
    if not ses.left():
        QtWidgets.QMessageBox.information(self, "حسّن عبر المحادثة",
                                          "لا توجد جمل تنتظر التحسين في هذه اللعبة." if lib_get(p) else
                                          "عرّب اللعبة أولاً، ثم حسّن ترجمتها.")
        return
    clip = QtWidgets.QApplication.clipboard()
    d, v = self.ds_dialog("حسّن عبر المحادثة", 560,
                          "محادثة مجانية تحسّن ترجمة «%s» بلا مفتاح: الصق الدفعة فيها، ثم انسخ ردها. "
                          "البرنامج يأخذ الرد من الحافظة وينسخ لك الدفعة التالية." % game_name(p))
    count = label("", "cardTitle")
    v.addWidget(count)
    state = label("", "setDesc", True)
    state.setObjectName("chatState")
    v.addWidget(state)

    def row(*btns):
        r = QtWidgets.QHBoxLayout()
        r.setSpacing(DS_SPACE[1])
        for b in btns:
            r.addWidget(b)
        r.addStretch(1)
        v.addLayout(r)
        return btns

    def size():
        n = cfg.get("chat_batch")
        return n if n in CHAT_SIZES else CHAT_SIZES[1]

    def show(note=""):
        n = ses.left()
        if not n:
            count.setText("✔ اكتملت كل الجمل")
        else:
            count.setText("الدفعة %d  •  بقي %s، نحو %s" % (
                box["no"], ar_n(n, "جملة واحدة", "جملتان", "جمل", "جملة"),
                ar_n(-(-n // size()), "دفعة واحدة", "دفعتين", "دفعات", "دفعة")))
        state.setText(note)
        for b in acts:
            b.setEnabled(bool(n))

    def copy(note=""):
        t = ses.prompt(size())
        if t:
            clip.setText(t)
            note += ("\n" if note else "") + "نُسخت الدفعة. الصقها في المحادثة، ثم انسخ الرد كاملاً."
        else:
            note += "\nأعد تشغيل اللعبة لترى التحسين."
        show(note.strip())

    def store():
        def job():
            try:
                msg = "" if ses.save() else "أُزيل تعريب اللعبة، فلم يُحفظ شيء."
            except Exception as ex:  # noqa
                msg = "تعذر الحفظ: " + friendly_error(str(ex))
            if msg:
                self.bridge.ui.emit(lambda: failed(msg))
        th = threading.Thread(target=job, daemon=True)
        box["saves"].append(th)
        th.start()

    def failed(msg):
        try:
            state.setText("✘ " + msg)
        except RuntimeError:  # أُغلقت النافذة
            self.statusBar().showMessage("✘ " + msg, 10000)

    def take(asked=False):
        r = ses.feed(clip.text())
        if r is None:
            if asked:
                show("✘ ليس في الحافظة رد هذه الدفعة. انسخ رد المحادثة كاملاً، ثم اضغط «ألصق الرد».")
            return
        box["no"] += 1
        store()
        out = ["✔ وصل الرد: حُسّنت %s." % ar_n(r["ok"], "جملة واحدة", "جملتان", "جمل", "جملة") if r["ok"] else
               "وصل الرد ولم يحسّن شيئاً."]
        if r["refused"]:
            out.append("رفضت المحادثة %s: بقيت ترجمتها السابقة، وتجدها في «مراجعة الترجمة»."
                       % ar_n(r["refused"], "جملة واحدة", "جملتين", "جمل", "جملة"))
        if r["same"]:
            out.append("لم يصلح رد %s: بقيت ترجمتها السابقة." % ar_n(r["same"], "جملة واحدة", "جملتين", "جمل", "جملة"))
        if r["missing"]:
            out.append("نقصت من الرد %s، وتعود في دفعة لاحقة." % ar_n(r["missing"], "جملة واحدة", "جملتان", "جمل", "جملة"))
        copy(" ".join(out))

    def skip():
        ses.skip()
        box["no"] += 1
        store()
        copy("بقيت الدفعة بترجمتها السابقة، وتجدها في «مراجعة الترجمة».")

    def resize(i):
        cfg["chat_batch"] = CHAT_SIZES[i]
        save_cfg(cfg)
        copy()

    def active(st):  # الماك لا يخبر بتغيّر الحافظة إلا عند الرجوع إلى البرنامج
        if st == Qt.ApplicationState.ApplicationActive:
            take()

    box = {"no": 1, "saves": []}
    row(*[button("افتح " + name, "pillBtn", lambda *_, u=url: QtGui.QDesktopServices.openUrl(QtCore.QUrl(u)))
          for name, url in CHAT_SITES])
    acts = row(button("ألصق الرد", "pillBtn", lambda: take(True)),
               button("انسخ الدفعة من جديد", "pillBtn", lambda: copy()),
               button("تخطَّ الدفعة", "pillBtn", skip, "حين ترفضها المحادثة كلها: تبقى ترجمتها السابقة"))
    sizes = QtWidgets.QComboBox()
    sizes.setObjectName("chatSize")
    sizes.addItems([ar_n(n, "", "", "جمل", "جملة") for n in CHAT_SIZES])
    sizes.setCurrentIndex(CHAT_SIZES.index(size()))
    sizes.currentIndexChanged.connect(resize)
    v.addWidget(self.ds_field("حجم الدفعة", sizes, "إن قالت المحادثة إن النص طويل، أو توقف ردها في منتصفه، فاختر أقل."))
    v.addWidget(label("تنفع أي محادثة أخرى أيضاً. وقد ترفض المحادثات الجمل الجنسية أو المسيئة. "
                      "توقف متى شئت: ما وصل محفوظ، وتكمل لاحقاً من المكان نفسه.", "setDesc", True))
    end = QtWidgets.QHBoxLayout()
    end.addStretch(1)
    end.addWidget(button("إغلاق", "quiet", d.reject))
    v.addLayout(end)

    copy()
    app_ = QtWidgets.QApplication.instance()
    clip.dataChanged.connect(take)
    app_.applicationStateChanged.connect(active)
    try:
        d.exec()
    finally:
        clip.dataChanged.disconnect(take)
        app_.applicationStateChanged.disconnect(active)
        for th in box["saves"]:  # يُكمل الحفظ قبل أن يعود التحسين في الخلفية إلى الملفات نفسها
            th.join()
    if ses.done:
        self.ops_done.insert(0, (p, "تحسين", "✔ حُسّن %d نص عبر المحادثة" % ses.done, time.time()))
        self.ops_refresh()
        self.refresh_library()
        self.quality_start(p, lib_get(p) or {})
