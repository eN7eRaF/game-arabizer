# @arabizer-part indent=8
# ================= الإعدادات: ملاحظات التحديث والتقارير =================
def build_patch_notes_section(self):
    """«ملاحظات التحديث»: صف لكل إصدار — رقمه وتاريخه، نوعه (تحديث كبير / إصلاح سريع)، وما تغيّر."""
    rows = []
    for n in PATCH_NOTES:
        try:
            y, mo, d = (int(x) for x in n.get("date", "").split("-"))
            when = "%d %s %d" % (d, AR_MONTHS[mo - 1], y)
        except (ValueError, IndexError):
            when = n.get("date", "")
        text = "\n".join("• " + it for it in n.get("items", []))
        if n.get("rearabize"):
            text += "\n↻ أعد تعريب ألعابك المعرّبة من قبل ليصلها هذا الإصلاح."
        tags = QtWidgets.QWidget()
        tl = QtWidgets.QHBoxLayout(tags)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(6)
        if n.get("v") == VERSION:
            tl.addWidget(label("إصدارك الحالي", "badge"))
        big = patch_kind(n) == "big"
        tl.addWidget(label("تحديث كبير" if big else "إصلاح سريع", "badgeBig" if big else "badge"))
        rows.append(self.set_row("%s · %s" % (n.get("v"), when), text, tags))
    return self.set_card(rows)


def show_update_card(self, seen):
    """بطاقة مرة واحدة بعد التحديث: ما تغيّر منذ آخر إصدار رآه المستخدم، وتنبيه إعادة التعريب، وزر للملاحظات."""
    notes = patch_notes_since(seen)
    if not notes:
        return None
    big = any(patch_kind(n) == "big" for n in notes)
    items = [it for n in notes for it in n.get("items", [])]
    body = "\n".join("• " + it for it in items[:2])
    if len(items) > 2:
        body += "\nو%d تغييرات أخرى." % (len(items) - 2)
    if any(n.get("rearabize") for n in notes):
        body += "\n↻ أعد تعريب ألعابك المعرّبة من قبل ليصلها الإصلاح."
    self.toast("تحديث %s · %s" % (VERSION, "تحديث كبير" if big else "إصلاح سريع"), body, "ok",
               [("ما الجديد", lambda: self.show_settings("notes")), ("حسناً", lambda: None)], 14000)
    return (getattr(self, "_toasts", None) or [None])[-1]


def build_support_section(self):
    """«الإبلاغ عن مشكلة» مثل Feedback في GameHub: اللعبة، نوع المشكلة، وصف بعدّاد، صور، ثم سجل التقارير.
    الوصف والصور تدخل التقرير نفسه فأعرف المشكلة من أول قراءة."""
    card = QtWidgets.QFrame()
    fl = QtWidgets.QVBoxLayout(card)
    fl.setContentsMargins(0, DS_SPACE[2], 0, 0)
    fl.setSpacing(10)
    fl.addWidget(label("اللعبة", "setTitle"))
    game_cb = QtWidgets.QComboBox()
    fl.addWidget(game_cb)
    fl.addWidget(label("نوع المشكلة *", "setTitle"))
    kind_cb = QtWidgets.QComboBox()
    kind_cb.addItem("اختر…", "")
    for k, t in REPORT_KINDS:
        kind_cb.addItem(t, k)
    fl.addWidget(kind_cb)
    fl.addWidget(label("الوصف *", "setTitle"))
    desc = QtWidgets.QPlainTextEdit()
    desc.setPlaceholderText("صف المشكلة بالتفصيل:\n1. ماذا فعلت (مثلاً: عرّبت اللعبة ثم شغّلتها)\n"
                            "2. ماذا ظهر (مثلاً: الكلمات معكوسة في الحوار فقط)\n3. ماذا كنت تتوقع")
    desc.setMinimumHeight(120)
    desc.setMaximumHeight(200)
    fl.addWidget(desc)
    cnt = label("0/1000", "setDesc")
    cnt.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)
    fl.addWidget(cnt)
    fl.addWidget(label("صور من اللعبة (اختياري، حتى 4)", "setTitle"))
    irow = QtWidgets.QHBoxLayout()
    imgs_lbl = label("لا توجد صور", "setDesc")
    irow.addWidget(button("إرفاق صورة…", "pillBtn", lambda: self.report_form_add_image()))
    shot_btn = button("📸 صوّر اللعبة الآن", "pillBtn", lambda: self.report_form_shot())
    shot_btn.setToolTip("يصوّر نافذة اللعبة المفتوحة ولو كانت خلف البرنامج")
    shot_btn.setVisible(not gamescope_session())  # وضع الألعاب: نافذة واحدة ظاهرة؛ Steam + R1 يصوّر اللعبة
    irow.addWidget(shot_btn)
    shots_btn = button("إرفاق لقطات اللعب", "pillBtn", lambda: self.report_form_add(self.report_form_shots()))
    shots_btn.setToolTip("ما صوّرته من هذه اللعبة في آخر ساعة")
    irow.addWidget(shots_btn)
    irow.addWidget(imgs_lbl, 1)
    irow.addWidget(button("إزالة", "link", lambda: self.report_form_clear_images()))
    fl.addLayout(irow)
    srow_ = QtWidgets.QHBoxLayout()
    hint = label("يُرفق تلقائياً: سجلات البرنامج ومعلومات النظام واللعبة. يُحذف منها اسمك واسم جهازك وحساباتك ومفاتيحك، "
                 "ولا تُرفق صورة إلا بضغطتك. الضغط على «إرسال التقرير» موافقة عليه وحده: يُحفظ عند Cloudflare في الاتحاد الأوروبي "
                 "90 يوماً ثم يُحذف.", "setDesc", True)
    srow_.addWidget(hint, 1)
    show = button("اعرض ما سيُرسل", "link", lambda: self.report_form_preview())
    srow_.addWidget(show)
    send = button("إرسال التقرير", "white", lambda: self.report_form_send())
    send.setEnabled(False)
    srow_.addWidget(send)
    fl.addLayout(srow_)
    hist = QtWidgets.QFrame()
    hl = QtWidgets.QVBoxLayout(hist)
    hl.setContentsMargins(0, 8, 0, 8)
    hl.setSpacing(0)

    def _changed():
        n = len(desc.toPlainText())
        if n > 1000:
            c = desc.textCursor()
            desc.setPlainText(desc.toPlainText()[:1000])
            c.setPosition(1000)
            desc.setTextCursor(c)
            n = 1000
        cnt.setText("%d/1000" % n)
        send.setEnabled(bool(kind_cb.currentData()) and n >= 5)
    desc.textChanged.connect(_changed)
    kind_cb.currentIndexChanged.connect(lambda *_: _changed())
    self.rep_ui = dict(game=game_cb, kind=kind_cb, desc=desc, imgs=[], imgs_lbl=imgs_lbl, send=send, hist=hl,
                       shot=shot_btn, shots=shots_btn, show=show)
    game_cb.currentIndexChanged.connect(lambda *_: self.report_form_new_game())
    self.report_form_games()
    self.report_history()
    return [self.set_group("الإبلاغ عن مشكلة", [card]),
            self.set_group("التقارير السابقة", [hist], button("فتح المجلد", "pillBtn", lambda: self.open_folder(
                os.path.join(CACHE_DIR, "reports"))))]


def report_form_games(self, select=None):
    ui = getattr(self, "rep_ui", None)
    if not ui:
        return
    cb = ui["game"]
    cur = select if select is not None else cb.currentData()
    cb.blockSignals(True)
    cb.clear()
    cb.addItem("البرنامج نفسه (بدون لعبة)", "")
    items = sorted(lib_load(), key=lambda e: -(e.get("last_played") or e.get("updated") or e.get("added") or 0))
    for e in items[:80]:
        if e.get("path"):
            cb.addItem(e.get("name") or game_name(e["path"]), e["path"])
    i = cb.findData(cur or "")
    cb.setCurrentIndex(max(0, i))
    cb.blockSignals(False)
    self.report_form_new_game()


def report_form_new_game(self):
    """لعبة أخرى في النموذج: صور اللعبة السابقة لا تذهب مع تقريرها."""
    ui = getattr(self, "rep_ui", None)
    if ui and ui.get("for") != ui["game"].currentData():
        ui["for"] = ui["game"].currentData()
        self.report_form_clear_images()
    self.report_form_shots_btn()


def report_form_shots(self):
    p = self.rep_ui["game"].currentData()
    return game_shots(lib_get(p) or {"path": p, "name": game_name(p)}) if p else []


def report_form_shots_btn(self):
    """زر «لقطات اللعب» يظهر حين توجد لقطات حديثة لهذه اللعبة. لا تُرفق إلا بضغطه."""
    ui = getattr(self, "rep_ui", None)
    if ui:
        n = len(self.report_form_shots())
        ui["shots"].setText("إرفاق لقطات اللعب (%d)" % n)
        ui["shots"].setVisible(bool(n))


def report_form_add(self, files):
    """صور اختارها اللاعب، حتى أربع."""
    ui = self.rep_ui
    ui["imgs"] += [f for f in files if f not in ui["imgs"]][:max(0, 4 - len(ui["imgs"]))]
    self.report_form_imgs_label()


def report_form_shot(self):
    self.game_shot_now(self.rep_ui["game"].currentData() or None)


def report_form_game(self, p):
    """فتح النموذج على لعبة معيّنة (من قائمة اللعبة أو بعد خطأ)."""
    self.report_form_games(select=p or "")
    try:
        self.rep_ui["desc"].setFocus()
    except (KeyError, RuntimeError):
        pass


def report_form_add_image(self):
    fs, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "صور من اللعبة", os.path.expanduser("~"),
                                                   "صور (*.png *.jpg *.jpeg *.webp *.gif *.bmp)")
    self.report_form_add(fs)


def report_form_clear_images(self):
    self.rep_ui["imgs"] = []
    self.report_form_imgs_label()


def report_form_imgs_label(self):
    ui = self.rep_ui
    names = "، ".join(os.path.basename(x) for x in ui["imgs"])
    ui["imgs_lbl"].setText("المرفق: %d" % len(ui["imgs"]) if names else "لا توجد صور")
    ui["imgs_lbl"].setToolTip(names)


def report_form_send(self):
    ui = self.rep_ui
    p, note = self.report_form_note()
    ui["send"].setEnabled(False)
    ui["send"].setText("جارٍ الإرسال…")

    def after(ok):
        try:
            ui["send"].setText("إرسال التقرير")
            if ok:
                ui["desc"].clear()
                ui["kind"].setCurrentIndex(0)
                self.report_form_clear_images()
            else:
                ui["send"].setEnabled(True)
            self.report_history()
        except RuntimeError:
            pass
    self.report_ui(p, note, after, self.report_form_ready(p, note))


def report_history(self):
    ui = getattr(self, "rep_ui", None)
    if not ui:
        return
    hl = ui["hist"]
    while hl.count():
        it = hl.takeAt(0)
        if it is not None and it.widget() is not None:
            it.widget().deleteLater()
    d = os.path.join(CACHE_DIR, "reports")
    try:
        fs = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".zip")), key=os.path.getmtime,
                    reverse=True)[:8]
    except OSError:
        fs = []
    if not fs:
        e_ = label("لم ترسل تقارير بعد.", "setDesc")
        e_.setContentsMargins(0, 12, 0, 12)
        hl.addWidget(e_)
        return
    for f in fs:
        m = re.match(r"GameArabizer-report-(.+)-(\d{8})-(\d{6})\.zip$", os.path.basename(f))
        nm = (m.group(1).replace("_", " ") if m else os.path.basename(f))
        if nm == "general":
            nm = "البرنامج نفسه"
        r = QtWidgets.QFrame()
        rl = QtWidgets.QHBoxLayout(r)
        rl.setContentsMargins(0, 10, 0, 10)
        ic = QtWidgets.QLabel()
        ic.setPixmap(make_icon("file", colors["muted"], 18).pixmap(18, 18))
        rl.addWidget(ic)
        rl.addWidget(label(nm, "setTitle"), 1)
        rl.addWidget(label(fmt_ago(os.path.getmtime(f)) or "", "setDesc"))
        rl.addWidget(button("إظهار", "link", lambda f=f: reveal_file(f)))
        hl.addWidget(r)


# ================= لوحة الفلاتر الزجاجية (المكتبة) =================
def glass_close(self, anchor=None):
    """يغلق اللوحة المفتوحة. يعيد True إن كانت لوحة anchor نفسه: ضغطة ثانية على الزر تغلقها."""
    old, self._glass = getattr(self, "_glass", None), None
    if old is None:
        return False
    try:
        same = old.isVisible() and old.anchor is anchor
        old.close_panel()
        return same
    except RuntimeError:
        return False


def open_glass_filters(self, anchor, groups, after=None):
    if self.glass_close(anchor):
        return
    self._glass = GlassFilters(self.centralWidget(), anchor, groups, after)
    after and after()


def filter_btn_text(self, btn, groups, name="فلترة"):
    on = [cb.currentText() for _t, cb in groups if cb.currentIndex() > 0]
    try:
        btn.setText("  " + name + (": " + "، ".join(on) if on else ""))
        btn.setProperty("active", bool(on))
        btn.style().unpolish(btn)
        btn.style().polish(btn)
    except RuntimeError:
        pass


# ================= حالات فارغة ومنطقة الخطر (جولة GameHub) =================
def lib_reset_view(self):
    """«اعرض كل الألعاب»: يمسح البحث ويرجع الفلتر للكل."""
    try:
        if hasattr(self, "lib_search"):
            self.lib_search.clear()
        cfg["lib_win"] = False
        self.lib_source = "all"
        self.lib_filter_set("all")
    except RuntimeError:
        pass
    self.refresh_library()


SETTINGS_KEEP = ("telemetry", "telemetry_ok", "glossary", "notes", "notes_seen", "onboarded", "search_hist", "f95_user", "shared_gh_login",
                 "gh_report_repo", "keys", "models", "bases", "ai_order", "ai_skip", "chat_batch", "win_runner", "win_runner_app", "win_proton")


def settings_reset_ui(self):
    """إعادة ضبط الإعدادات: يرجع المظهر والترجمة والعرض لقيمها الأصلية، ويبقي مفاتيحك وحساباتك ومسردك ومكتبتك."""
    r = QtWidgets.QMessageBox.question(
        self, "إعادة ضبط الإعدادات",
        "ترجع كل الإعدادات لقيمها الأصلية (المظهر، خدمة الترجمة، عرض النص، ترجمة الشاشة…).\n\n"
        "لا يُمس: مكتبتك، ترجماتك المحفوظة، مسردك، مفاتيح الخدمات وحساباتك في المنصات.\n\nمتابعة؟")
    if r != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    keep = {k: v for k, v in cfg.items()
            if k in self.SETTINGS_KEEP or any(x in k for x in ("key", "token", "secret"))}
    cfg.clear()
    cfg.update(keep)
    save_cfg(cfg)
    m = QtWidgets.QMessageBox(self)
    m.setWindowTitle("تمت إعادة الضبط")
    m.setText("رجعت الإعدادات لقيمها الأصلية. أعد تشغيل البرنامج ليظهر كل شيء بالقيم الجديدة.")
    later = m.addButton("لاحقاً", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    now = m.addButton("أعد التشغيل الآن", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    m.exec()
    if m.clickedButton() is now and later is not None:
        if os.path.isfile(os.path.join(CACHE_DIR, "app", "arabizer.py")) or sys.platform == "darwin":
            self.restart_new_version()


def ai_order_dialog(self):
    """ترتيب خدمات اللاعب للذكاء الاصطناعي: بأيها يكمل التحسين حين تتعذر الأولى، وأيها لا تُستخدم وحدها."""
    provs = sorted(ai_providers_ready(cfg), key=lambda x: _ai_rank(cfg, x))
    if len(provs) < 2:
        QtWidgets.QMessageBox.information(
            self, "ترتيب خدمات الذكاء الاصطناعي",
            "الانتقال يحتاج خدمتين على الأقل. أضف مفتاح خدمة ثانية من «خدمة الترجمة» في الإعدادات، ثم أعد خدمتك الأساسية.")
        return
    d, v = self.ds_dialog("ترتيب خدمات الذكاء الاصطناعي", 520,
                          "يبدأ التحسين بالخدمة التي تختارها للعبة. إن نفد رصيدها أو تعطلت، يكمل بأول خدمة مفعّلة هنا. "
                          "الخدمة المطفأة لا تُستخدم إلا إن اخترتها بنفسك.")
    skip = set(cfg.get("ai_skip") or ())
    card = self.set_card([])
    v.addWidget(card)

    def cost(p):
        return "فيها حصة مجانية" if p in AI_FREE else "على جهازك" if p in SLOW_PROVIDERS else "مدفوعة حسب الاستخدام"

    def move(p, step):
        i = provs.index(p)
        provs.insert(i + step, provs.pop(i))
        draw()

    def arrow(p, i, step):
        up = step < 0
        b = self.ops_icon("arrow_up" if up else "arrow_down",
                          ("تقديم " if up else "تأخير ") + provider_spec(p)["name"], lambda: move(p, step))
        b.setProperty("aiMove", "%s:%d" % (p, step))
        if not 0 <= i + step < len(provs):  # أول الصف وآخره: مكان السهم فارغ فتبقى الأعمدة متحاذية
            b.setEnabled(False)
            b.setIcon(QtGui.QIcon())
        return b

    def draw():
        lay = card.layout()
        while lay.count():
            w = lay.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for i, p in enumerate(provs):
            sw = Switch()
            sw.setObjectName("aiUse_" + p)
            sw.setAccessibleName("استخدام " + provider_spec(p)["name"])
            switch_only(sw)
            sw.setChecked(p not in skip)
            sw.toggled.connect(lambda on, p=p: (skip.discard if on else skip.add)(p))
            lay.addWidget(self.set_row("%d. %s" % (i + 1, provider_spec(p)["name"]), cost(p),
                                       self.set_ctl(arrow(p, i, -1), arrow(p, i, 1), sw)))
    draw()

    def save():
        cfg["ai_order"] = provs + [p for p in cfg.get("ai_order") or () if p not in provs]
        cfg["ai_skip"] = sorted(skip)
        save_cfg(cfg)
        d.accept()
    self.ds_dialog_buttons(d, v, "حفظ", save)
    d.exec()
