# @arabizer-part indent=8
# ================= إرسال التقارير: الموافقة مرة واحدة، و«اعرض ما سيُرسل»، وما أُرسل من هذا الجهاز =================
REPORT_TERMS = (
    "حين يتعطل البرنامج أو يفشل تعريب لعبة، يرسل البرنامج تقريراً إلى مطوّره ليعرف السبب.",
    (("يُرسل", ("نوع المشكلة ومكانها في البرنامج", "اسم اللعبة ومحركها، وأسماء ما في مجلدها", "إصدار البرنامج وإعداداته ونظام جهازك",
                "سجل البرنامج واللعبة، بعد حذف مسارات جهازك", "رقم عشوائي لهذا الجهاز: يعدّ الأجهزة المتأثرة، وبه تحذف تقاريرك")),
     ("لا يُرسل", ("الصور وملفات الألعاب ونصوصها", "كلمات المرور والمفاتيح والكوكيز والحسابات", "اسمك واسم جهازك ومسارات مجلداتك"))),
    "تقارير الألعاب تُحفظ عند Cloudflare في الاتحاد الأوروبي 30 يوماً، وأخطاء البرنامج نفسه عند Sentry في ألمانيا حتى 90 يوماً، ثم "
    "تُحذف. البرنامج يعمل كاملاً في الحالتين، وتغيّر رأيك متى شئت من %s. إن كنت دون 18 فليوافق وليّ أمرك.")

def reports_start(self):
    """يرسل ما انتظر (بلا إنترنت، أو أثناء لعبة)، ويسأل عن الموافقة حين تكون أول مشكلة بانتظار الجواب."""
    self._report_asked = False
    self.report_t = QtCore.QTimer(self)
    self.report_t.timeout.connect(self.reports_tick)
    self.report_t.start(20000)

def welcome_open(self):
    try:
        return bool(getattr(self, "_onb", None)) and self._onb.isVisible()
    except RuntimeError:  # أُغلقت جولة الترحيب
        return False

def reports_tick(self):
    if PLAYING[0]() or not outbox_waiting():
        return

    def job():  # القراءة والبناء والإرسال خارج الواجهة
        outbox_flush()
        if not self._report_asked and outbox_asks():
            self.bridge.ui.emit(self.reports_ask)
    threading.Thread(target=job, daemon=True).start()

def reports_ask(self):
    """يسأل مرة في الجلسة، حين لا يقاطع شيئاً."""
    if not PLAYING[0]() and not self._report_asked and self.isActiveWindow() and not self.busy and not self.welcome_open() and \
            not (QtWidgets.QApplication.activeModalWidget() or QtWidgets.QApplication.activePopupWidget()):
        self._report_asked = True
        self.report_consent()

def report_consent(self):
    """نافذة الموافقة. الزران متساويان، والإغلاق بلا اختيار «لا». تعيد True إن وافق."""
    d, v = self.ds_dialog("إرسال تقارير المشاكل", 560)
    v.addWidget(ar_label("هل ترسل تقارير المشاكل لإصلاحها؟", "setH1", True))
    why, lists, foot = self.REPORT_TERMS
    v.addWidget(ar_label(why, "setDesc", True))
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(DS_SPACE[4])
    for title, items in lists:
        box = QtWidgets.QVBoxLayout()
        box.setSpacing(DS_SPACE[0] + 2)
        box.addWidget(ar_label(title, "setTitle"))
        for it in items:
            box.addWidget(ar_label("• " + it, "setDesc", True))
        box.addStretch(1)
        row.addLayout(box, 1)
    v.addLayout(row)
    v.addWidget(ar_label(foot % settings_path("help"), "setDesc", True))
    btns = QtWidgets.QHBoxLayout()
    yes = button("نعم، أرسل", "pillBtn", d.accept)
    no = button("لا ترسل", "pillBtn", d.reject)
    for b in (yes, no):
        b.setAutoDefault(False)
        b.setMinimumHeight(40)
        btns.addWidget(b, 1)
    v.addLayout(btns)
    if outbox_waiting():
        v.addWidget(button("اعرض ما سيُرسل", "link", lambda: self.outbox_show()), 0, Qt.AlignmentFlag.AlignHCenter)
    d.setFocus()  # لا زر مختار مسبقاً: إطار التركيز على أحدهما ترجيح له
    ok = d.exec() == QtWidgets.QDialog.DialogCode.Accepted
    self.report_answer(ok)
    return ok

def report_answer(self, ok):
    """يحفظ الجواب بوقته. «لا» يحذف ما كان ينتظر، و«نعم» يرسله."""
    cfg["telemetry"] = bool(ok)
    if ok:
        cfg["telemetry_ok"] = {"terms": TEL_TERMS, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "app": VERSION}
    else:
        cfg.pop("telemetry_ok", None)
    save_cfg(cfg)
    if ok:
        threading.Thread(target=outbox_flush, daemon=True).start()
    else:
        outbox_drop()
    self.report_row_sync()

def report_rows(self):
    """صفوف «الخصوصية»: مفتاح الإرسال التلقائي، وما أُرسل من هذا الجهاز."""
    self.tel_cb = Switch()
    self.tel_cb.setChecked(tel_answer() == "yes")

    def flip(on):
        if on != (tel_answer() == "yes"):
            if on:
                self.report_consent()  # التشغيل موافقة: تظهر الشروط نفسها
            else:
                self.report_answer(False)
    self.tel_cb.toggled.connect(flip)
    self.tel_lbl = label("")
    rows = [self.set_srow("إرسال تقارير المشاكل تلقائياً", "حين يتعطل البرنامج أو يفشل تعريب يصل المطوّر تقرير صغير بلا صور ولا "
                          "ملفات ألعاب. لا يُرسل شيء قبل موافقتك.", self.tel_cb),
            self.set_srow("ما أُرسل من جهازك", self.tel_lbl, button("عرض", "pillBtn", lambda: self.outbox_show())),
            self.set_srow("حذف تقاريري", "يحذف الآن من خادم التقارير كل ما أرسله هذا الجهاز عن الألعاب، وما كتبته بنفسك. ومن جهاز آخر: "
                          "أرسل رقم التقرير إلى المطوّر فيحذفه.", button("حذف", "pillBtn", self.report_forget_ui))]
    self.report_row_sync()
    return rows

def report_forget_ui(self):
    def job():
        try:
            n = report_forget()
        except OSError:
            n = None
        self.bridge.ui.emit(lambda: done(n))

    def done(n):
        if n is None:
            self.toast("تعذر الوصول إلى خادم التقارير", "لم يُحذف شيء. تحقق من الإنترنت ثم اضغط «حذف» مرة أخرى.", "warn")
        else:
            self.toast("حُذفت تقاريرك" if n else "لا تقارير لهذا الجهاز على الخادم", "عدد ما حُذف: %d." % n if n else "")
        self.report_row_sync()
    threading.Thread(target=job, daemon=True).start()

def report_row_sync(self):
    if getattr(self, "tel_cb", None) is None:
        return
    self.tel_cb.setChecked(tel_answer() == "yes")
    sent, wait = len(_outbox_list("sent")), outbox_waiting()
    self.tel_lbl.setText("أُرسل في آخر 30 يوماً: %d. ينتظر الإرسال: %d." % (sent, wait))

def outbox_show(self):
    """التقارير كما تخرج من الجهاز حرفاً بحرف: المنتظر ثم المُرسل ومعه رقمه."""
    items = []
    for sub, name in (("", "ينتظر"), ("sent", "أُرسل")):
        for _p, at, ev in reversed(outbox_read(sub)):
            no = " · رقمه %s" % ev["id"] if ev.get("id") else ""
            items.append(("%s · %s%s" % (name, fmt_ago(at) or "الآن", no),
                          "\n\n".join(t if i == 0 else "===== %s =====\n%s" % (n, t) for i, (n, t) in enumerate(report_shown(ev)))))
    self.report_view("ما يُرسل من جهازك", "هذا نص التقرير نفسه الذي يخرج من جهازك.", items, "لا تقارير في آخر 30 يوماً.")

def report_view(self, title, intro, items, empty):
    """عارض نصوص: قائمة بالأجزاء فوق، ونص المختار تحتها."""
    d, v = self.ds_dialog(title, 720, intro)
    text = QtWidgets.QPlainTextEdit()
    text.setReadOnly(True)
    text.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    text.setFont(QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont))
    text.setMinimumHeight(360)
    pick = QtWidgets.QComboBox()
    pick.currentIndexChanged.connect(lambda i: text.setPlainText(items[i][1] if 0 <= i < len(items) else ""))
    pick.addItems([n for n, _t in items])
    if items:
        v.addWidget(pick)
        v.addWidget(text, 1)
    else:
        v.addWidget(ar_label(empty, "setDesc", True))
    row = QtWidgets.QHBoxLayout()
    row.addStretch(1)
    if items:
        row.addWidget(button("نسخ", "quiet", lambda: QtWidgets.QApplication.clipboard().setText(text.toPlainText())))
    row.addWidget(button("إغلاق", "accent", d.accept))
    v.addLayout(row)
    d.exec()

# ---------- «اعرض ما سيُرسل» في نموذج الإبلاغ: يُجهَّز التقرير ويُعرض، ثم يُرسل الملف نفسه ----------
def report_form_note(self):
    ui = self.rep_ui
    return ui["game"].currentData() or None, {"kind": ui["kind"].currentData(), "text": ui["desc"].toPlainText(),
                                              "images": list(ui["imgs"])}

def report_form_preview(self):
    ui = self.rep_ui
    p, note = self.report_form_note()
    full = bool((cfg.get("gh_report_token") or "").strip())
    ui["show"].setEnabled(False)
    ui["show"].setText("جارٍ التجهيز…")

    def job():
        try:
            entry = (lib_get(p) or {"path": p, "name": game_name(p)}) if p else None
            out, why = make_report(entry, note, preview=True, brief=not full), ""
            items = report_parts(out) if full else report_shown(*report_user_item(out, entry, note))  # ما يخرج نفسه، لا أكثر منه
        except Exception as ex:  # noqa
            out, items, why = None, [], str(ex)
        self.bridge.ui.emit(lambda: done(out, items, why))

    def done(out, items, why):
        try:
            ui["show"].setEnabled(True)
            ui["show"].setText("اعرض ما سيُرسل")
        except RuntimeError:
            return  # أُعيد بناء الإعدادات
        if out is None:
            QtWidgets.QMessageBox.warning(self, "الإبلاغ عن مشكلة", "تعذر إنشاء التقرير: %s" % why)
            return
        ui["ready"] = (p, note, out, time.time())
        self.report_view("ما سيُرسل", "كل ما في التقرير، بعد حذف اسمك واسم جهازك وحساباتك ومفاتيحك. «إرسال التقرير» يرسل "
                         "هذا الملف نفسه ما دمت لم تغيّر شيئاً في النموذج.", items, "")
    threading.Thread(target=job, daemon=True).start()

def report_form_ready(self, p, note):
    """التقرير الذي عرضناه، إن لم يتغير النموذج بعده ولم يمض عليه ربع ساعة."""
    got = self.rep_ui.pop("ready", None)
    return got[2] if got and got[:2] == (p, note) and time.time() - got[3] < 900 and os.path.isfile(got[2]) else None
