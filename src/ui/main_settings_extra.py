# @arabizer-part indent=8
# ================= الإعدادات: «التخزين» وملاحظات التحديث والتقارير =================
def settings_storage(self):
    """المساحة بشريط ملوّن ودليل ألوان، ثم تنظيف المؤقت، ثم بطاقة لكل لعبة معرّبة، ثم مجلد البيانات."""
    group, srow = self.set_group, self.set_srow
    sumc = QtWidgets.QFrame()
    sl = QtWidgets.QVBoxLayout(sumc)
    sl.setContentsMargins(0, DS_SPACE[2], 0, 0)
    sl.setSpacing(14)
    top = QtWidgets.QHBoxLayout()
    top.addWidget(label("إجمالي ما يأخذه البرنامج", "setDesc"))
    top.addStretch(1)
    total = label("…", "storTotal")
    top.addWidget(total)
    sl.addLayout(top)
    bar = StorageBar()
    sl.addWidget(bar)
    legend = QtWidgets.QWidget()
    lf = FlowLayout(legend, 16)
    sl.addWidget(legend)
    note = ar_label("", "setDesc", True)
    note.hide()
    sl.addWidget(note)
    descs = {k: ar_label(desc + ".", "setDesc", True) for k, (_t, desc) in STORAGE_CLEAN.items()}

    gamesw = QtWidgets.QWidget()
    gv = QtWidgets.QVBoxLayout(gamesw)
    gv.setContentsMargins(0, DS_SPACE[2], 0, 0)
    status = label("جارٍ حساب المساحة…", "muted")
    status.setAlignment(Qt.AlignmentFlag.AlignCenter)
    gv.addWidget(status)
    grid_w = QtWidgets.QWidget()
    grid = QtWidgets.QGridLayout(grid_w)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setSpacing(14)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    gv.addWidget(grid_w)
    self.stor_ui = dict(total=total, bar=bar, legend=legend, lf=lf, status=status, grid=grid, gen=0, data=None, note=note, descs=descs)
    return [
        group("المساحة", [sumc]),
        group("التنظيف", [srow(title, descs[k], button("حذف" if k in STORAGE_ASK else "تنظيف", "pillBtn",
                                                            lambda k=k: self.storage_clean_ui(k)))
                          for k, (title, _d) in STORAGE_CLEAN.items()],
              button("تنظيف المؤقت كله", "pillBtn", self.cache_clear_ui)),
        group("الألعاب المعرّبة", [gamesw], button("إعادة الحساب", "pillBtn", lambda: self.storage_refresh(force=True))),
        group("الملفات على جهازك", [srow("مجلد بيانات البرنامج", "ذاكرة الترجمة والأغلفة والسجلات محفوظة هنا على جهازك.", button(
            "فتح", "pillBtn", lambda: self.open_folder(CACHE_DIR)))])]


def storage_refresh(self, force=False):
    ui = getattr(self, "stor_ui", None)
    if not ui:
        return
    if ui.get("data") is not None and not force and time.time() - ui.get("t", 0) < 120:
        return
    ui["gen"] += 1
    gen = ui["gen"]
    try:
        if ui.get("data") is None:  # أول حساب فقط؛ إعادة الحساب تبقي النتائج السابقة ظاهرة
            ui["status"].setText("جارٍ حساب المساحة…")
            ui["status"].show()
    except RuntimeError:
        return

    def job():
        try:
            data = storage_usage(stop=lambda: ui.get("gen") != gen)
        except Exception as ex:  # noqa
            data = {"error": str(ex)}
        self.bridge.ui.emit(lambda: ui.get("gen") == gen and self.storage_render(data))
    threading.Thread(target=job, daemon=True).start()


def storage_render(self, data):
    ui = self.stor_ui
    try:
        if data.get("error"):
            ui["status"].setText("تعذر حساب المساحة: " + data["error"])
            return
        ui["data"], ui["t"] = data, time.time()
        ui["total"].setText(fmt_size(data["total"]))
        segs = [(data["kinds"].get(k, 0), col) for k, _n, col in STORAGE_KINDS]
        ui["bar"].set_segments(segs)
        lf = ui["lf"]
        while lf.count():
            it = lf.takeAt(0)
            if it is not None and it.widget() is not None:
                it.widget().deleteLater()
        for k, name, col in STORAGE_KINDS:
            n = data["kinds"].get(k, 0)
            if not n:
                continue
            lb = QtWidgets.QLabel('\u200f<span style="color:%s">●</span>&nbsp; %s&nbsp; <b>%s</b>' % (col, name, "\u2068%s\u2069" % fmt_size(n)))
            lb.setObjectName("setDesc")
            lf.addWidget(lb)
        for k, lb in ui["descs"].items():
            n = (data.get("clean") or {}).get(k, 0)
            lb.setText("%s %s. %s." % ("يتحرر" if k != "orphans" else "حجمها", "\u2068%s\u2069" % fmt_size(n), STORAGE_CLEAN[k][1])
                       if n else "لا شيء منها الآن. %s." % STORAGE_CLEAN[k][1])
        ui["note"].setText(storage_note(data))
        ui["note"].show()
        grid = ui["grid"]
        while grid.count():
            it = grid.takeAt(0)
            if it is not None and it.widget() is not None:
                it.widget().deleteLater()
        games = data.get("games") or []
        ui["status"].setVisible(not games)  # «جارٍ الحساب» يختفي مع النتائج
        ui["status"].setText("لا توجد ألعاب معرّبة تأخذ مساحة بعد.")
        cols = 2
        for n, g in enumerate(games[:40]):
            grid.addWidget(self.storage_game_card(g), n // cols, n % cols)
    except RuntimeError:
        pass


def storage_game_card(self, g):
    c = QtWidgets.QFrame()
    c.setObjectName("storCard")
    c.setMinimumWidth(0)
    c.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
    hl = QtWidgets.QHBoxLayout(c)
    hl.setContentsMargins(14, 12, 14, 12)
    hl.setSpacing(14)
    art = WideArt(10)
    art.setFixedSize(112, 63)
    e = lib_get(g["path"]) or {"path": g["path"], "name": g["name"]}
    try:
        art.set_image(find_wide(e, allow_net=False) or find_hero(e, allow_net=False), g["name"])
    except Exception:  # noqa
        art.set_image(None, g["name"])
    hl.addWidget(art)
    col = QtWidgets.QVBoxLayout()
    col.setSpacing(4)
    nm = ElideLabel(g["name"], "setTitle")  # اسم طويل لا يمدّ الصفحة خارج النافذة
    col.addWidget(nm)
    for key, txt in (("backup", "نسخ أصلية"), ("work", "ملفات عمل"), ("memory", "ذاكرة الترجمة")):
        if g.get(key):
            r = QtWidgets.QHBoxLayout()
            r.addWidget(label(txt, "setDesc"))
            r.addStretch(1)
            r.addWidget(label(fmt_size(g[key]), "setDesc"))
            col.addLayout(r)
    hl.addLayout(col, 1)
    fb = QtWidgets.QToolButton()
    fb.setObjectName("progBtn")
    fb.setIcon(make_icon("file", colors["muted"], 18))
    fb.setFixedSize(34, 34)
    fb.setToolTip("فتح مجلد اللعبة")
    fb.setCursor(Qt.CursorShape.PointingHandCursor)
    fb.clicked.connect(lambda *_, p=g["path"]: self.open_folder(p))
    hl.addWidget(fb, 0, Qt.AlignmentFlag.AlignTop)
    return c


def storage_busy(self):
    """ما لا يُنظَّف الآن لأنه قيد الاستعمال: مؤقت متصفح مفتوح، وخطوط Unity أثناء التعريب."""
    web, out = os.path.join(CACHE_DIR, "web"), []
    if self.web_open():
        out.append(os.path.join(web, "cache"))
    if self.steam_chat_running():
        out.append(os.path.join(web, "steam-chat", "cache"))
    if self.busy:
        out.append(os.path.join(CACHE_DIR, "tmp_fonts"))
    return out


def storage_clean_ui(self, kind):
    """تنظيف نوع واحد. المؤقت مباشرة، وما يحتاج قرار اللاعب (STORAGE_ASK) بعد أن يرى بنوده وأحجامها."""
    title = STORAGE_CLEAN.get(kind, ("", ""))[0]
    if kind not in STORAGE_ASK:
        return self.storage_clean_run([kind], title)

    def ask(items):
        if not items:
            return self.toast(title, "لا شيء منها الآن")
        lines = ["• \u2068%s\u2069: \u2068%s\u2069" % (x["name"], fmt_size(x["size"])) for x in items[:12]]
        if len(items) > 12:
            lines.append("وبقيتها: %d" % (len(items) - 12))
        r = QtWidgets.QMessageBox.question(
            self, "حذف " + title, "%s\n\n%s.\n\nحذفها؟" % ("\n".join(lines), STORAGE_CLEAN[kind][1]),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No)
        if r == QtWidgets.QMessageBox.StandardButton.Yes:
            self.storage_clean_run([kind], title)

    def job():
        items = storage_clean_list(kind)
        self.bridge.ui.emit(lambda: ask(items))
    threading.Thread(target=job, daemon=True).start()


def storage_clean_run(self, kinds, title):
    """ينظّف في الخلفية، ثم يقول كم زادت المساحة الحرة فعلاً بقياسها قبل التنظيف وبعده."""
    busy = self.storage_busy()

    def job():
        r = storage_clean_measured(kinds, busy)
        self.bridge.ui.emit(lambda: (self.toast(title, storage_result_text(r, kinds, busy)), self.storage_refresh(force=True)))
    threading.Thread(target=job, daemon=True).start()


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
                 "ولا تُرفق صورة إلا بضغطتك.", "setDesc", True)
    srow_.addWidget(hint, 1)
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
                       shot=shot_btn, shots=shots_btn)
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
    p = ui["game"].currentData() or None
    note = {"kind": ui["kind"].currentData(), "text": ui["desc"].toPlainText(), "images": list(ui["imgs"])}
    ui["send"].setEnabled(False)
    ui["send"].setText("جارٍ الإرسال…")

    def after(ok):
        try:
            ui["send"].setText("إرسال التقرير")
            if ok:
                ui["desc"].clear()
                ui["kind"].setCurrentIndex(0)
                self.report_form_clear_images()
                self.toast("✔ أُرسل التقرير", "قل في المحادثة «رفعت تقرير» وأطّلع عليه، ووصفك داخله.")
            else:
                ui["send"].setEnabled(True)
            self.report_history()
        except RuntimeError:
            pass
    self.report_ui(p, note, after)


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
def open_glass_filters(self, anchor, groups, after=None):
    old = getattr(self, "_glass", None)
    if old is not None:
        try:
            if old.isVisible() and old.anchor is anchor:  # ضغطة ثانية على الزر تغلقها
                old.close_panel()
                self._glass = None
                return
            old.close_panel()
        except RuntimeError:
            pass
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


SETTINGS_KEEP = ("glossary", "notes", "notes_seen", "onboarded", "search_hist", "f95_user", "shared_gh_login",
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


def cache_clear_ui(self):
    """«تنظيف المؤقت كله»: كل ما في STORAGE_TEMP، بعد سؤال واحد."""
    r = QtWidgets.QMessageBox.question(
        self, "تنظيف المؤقت كله",
        "يُنظَّف المؤقت فقط: %s.\n\n"
        "لا تُمس ترجماتك ولا ألعابك ولا حفظها ولا الأغلفة التي اخترتها بنفسك. متابعة؟"
        % "، و".join(STORAGE_CLEAN[k][0] for k in STORAGE_TEMP))
    if r == QtWidgets.QMessageBox.StandardButton.Yes:
        self.storage_clean_run(STORAGE_TEMP, "تنظيف المؤقت كله")
