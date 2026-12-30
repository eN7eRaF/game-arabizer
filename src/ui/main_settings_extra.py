# @arabizer-part indent=8
# ================= الإعدادات: «التخزين» و«حول» (بأسلوب GameHub) =================
def build_storage_section(self, srow, rows_card):
    """ملخص المساحة بشريط ملوّن ودليل ألوان، ثم تنظيف المؤقت، ثم بطاقة لكل لعبة معرّبة."""
    box = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(18)
    sumc = QtWidgets.QFrame()
    sumc.setObjectName("setCard")
    sl = QtWidgets.QVBoxLayout(sumc)
    sl.setContentsMargins(0, 0, 0, 0)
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
    v.addWidget(sumc)

    clean_rows = []
    for k, (title, desc) in STORAGE_CLEAN.items():
        clean_rows.append(srow(title, desc,
                               button("تنظيف", "pillBtn", lambda k=k: self.storage_clean_ui(k))))
    v.addWidget(label("تنظيف", "setGroup"))
    v.addWidget(rows_card(clean_rows))

    gh = QtWidgets.QHBoxLayout()
    gh.addWidget(label("الألعاب المعرّبة", "setGroup"))
    gh.addStretch(1)
    gh.addWidget(button("إعادة الحساب", "pillBtn", lambda: self.storage_refresh(force=True)))
    v.addLayout(gh)
    status = label("جارٍ حساب المساحة…", "muted")
    status.setAlignment(Qt.AlignmentFlag.AlignCenter)
    v.addWidget(status)
    grid_w = QtWidgets.QWidget()
    grid = QtWidgets.QGridLayout(grid_w)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setSpacing(14)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    v.addWidget(grid_w)
    self.stor_ui = dict(total=total, bar=bar, legend=legend, lf=lf, status=status, grid=grid, gen=0, data=None)
    return box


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
            ui["status"].setText("تعذّر حساب المساحة: " + data["error"])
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
            lb = QtWidgets.QLabel('<span style="color:%s">●</span>&nbsp; %s&nbsp; <b>%s</b>' % (col, name, fmt_size(n)))
            lb.setObjectName("setDesc")
            lf.addWidget(lb)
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


def storage_clean_ui(self, kind):
    title = STORAGE_CLEAN.get(kind, ("", ""))[0]

    def job():
        freed = storage_clean(kind)
        self.bridge.ui.emit(lambda: (self.toast("✔ تنظيف: " + title, "حُرّرت %s" % fmt_size(freed)
                                                if freed else "لا شيء يحتاج تنظيفاً"),
                                     self.storage_refresh(force=True)))
    threading.Thread(target=job, daemon=True).start()


def build_patch_notes_section(self, srow, rows_card):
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
        rows.append(srow("%s · %s" % (n.get("v"), when), text, tags))
    return rows_card(rows)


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


def build_about_section(self, srow, rows_card):
    box = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(16)
    head = QtWidgets.QVBoxLayout()
    head.setSpacing(6)
    ic = QtWidgets.QLabel()
    try:
        ic.setPixmap(QtWidgets.QApplication.instance().windowIcon().pixmap(72, 72))
    except Exception:  # noqa
        pass
    ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
    head.addWidget(ic)
    nm = label("معرّب الألعاب", "setH1")
    nm.setAlignment(Qt.AlignmentFlag.AlignCenter)
    head.addWidget(nm)
    vv = label("الإصدار %s" % VERSION, "setDesc")
    vv.setAlignment(Qt.AlignmentFlag.AlignCenter)
    head.addWidget(vv)
    v.addLayout(head)
    repo = "https://github.com/%s" % SHARED_REPO
    v.addWidget(rows_card([
        srow("فحص التحديث", "يتحدث البرنامج تلقائياً، وهذا يفحص الآن",
             button("فحص", "pillBtn", self.check_update_now)),
        srow("صفحة المشروع", "الكود والإصدارات على GitHub",
             button("فتح", "pillBtn", lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(repo)))),
        srow("الإبلاغ عن مشكلة", "تقرير فيه السجلات ومعلومات الجهاز، بدون مفاتيحك السرية",
             button("إنشاء تقرير", "pillBtn", lambda: self.report_ui(None))),
        srow("سجلات البرنامج", "مجلد السجلات وتقارير الرجوع التلقائي",
             button("فتح", "pillBtn", lambda: self.open_folder(os.path.join(CACHE_DIR, "logs")))),
    ]))
    return box


def build_support_section(self):
    """«الإبلاغ عن مشكلة» مثل Feedback في GameHub: اللعبة، نوع المشكلة، وصف بعدّاد، صور، ثم سجل التقارير.
    الوصف والصور تدخل التقرير نفسه فأعرف المشكلة من أول قراءة."""
    box = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(18)
    card = QtWidgets.QFrame()
    card.setObjectName("setCard")
    fl = QtWidgets.QVBoxLayout(card)
    fl.setContentsMargins(0, 0, 0, 0)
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
    irow.addWidget(imgs_lbl, 1)
    irow.addWidget(button("مسح", "link", lambda: self.report_form_clear_images()))
    fl.addLayout(irow)
    srow_ = QtWidgets.QHBoxLayout()
    hint = label("يُرفق تلقائياً: سجلات البرنامج ومعلومات الجهاز واللعبة، بدون مفاتيحك السرية.", "setDesc", True)
    srow_.addWidget(hint, 1)
    send = button("إرسال التقرير", "white", lambda: self.report_form_send())
    send.setEnabled(False)
    srow_.addWidget(send)
    fl.addLayout(srow_)
    v.addWidget(card)

    hh = QtWidgets.QHBoxLayout()
    hh.addWidget(label("التقارير السابقة", "setGroup"))
    hh.addStretch(1)
    hh.addWidget(button("فتح المجلد", "pillBtn", lambda: self.open_folder(os.path.join(CACHE_DIR, "reports"))))
    v.addLayout(hh)
    hist = QtWidgets.QFrame()
    hist.setObjectName("setCard")
    hl = QtWidgets.QVBoxLayout(hist)
    hl.setContentsMargins(0, 8, 0, 8)
    hl.setSpacing(0)
    v.addWidget(hist)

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
                       auto=False, shot=shot_btn)
    game_cb.currentIndexChanged.connect(lambda *_: self.report_form_autoshots())
    self.report_form_games()
    self.report_history()
    return box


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
    self.report_form_autoshots()


def report_form_autoshots(self):
    """لقطات اللعبة الأخيرة (ستيم أو اختصار التصوير) تملأ صور التقرير، ما لم يختر المستخدم صوره بنفسه."""
    ui = getattr(self, "rep_ui", None)
    if not ui or (ui["imgs"] and not ui.get("auto")):
        return
    p = ui["game"].currentData()
    ui["imgs"] = game_shots(lib_get(p) or {"path": p, "name": game_name(p)}) if p else []
    ui["auto"] = True
    self.report_form_imgs_label()


def report_form_add_shot(self, f):
    """لقطة جديدة من البرنامج: أول صور التقرير."""
    ui = self.rep_ui
    ui["auto"] = ui.get("auto") or not ui["imgs"]  # لم يختر صوراً بنفسه: تبقى «من اللعب» وتتجدد
    if f not in ui["imgs"]:
        ui["imgs"] = ([f] + ui["imgs"])[:4]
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
    ui = self.rep_ui
    fs, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "صور من اللعبة", os.path.expanduser("~"),
                                                   "صور (*.png *.jpg *.jpeg *.webp *.gif *.bmp)")
    for f in fs:
        if f not in ui["imgs"] and len(ui["imgs"]) < 4:
            ui["imgs"].append(f)
            ui["auto"] = False
    self.report_form_imgs_label()


def report_form_clear_images(self):
    self.rep_ui["imgs"] = []
    self.rep_ui["auto"] = False
    self.report_form_imgs_label()


def report_form_imgs_label(self):
    ui = self.rep_ui
    names = "، ".join(os.path.basename(x) for x in ui["imgs"])
    ui["imgs_lbl"].setText(("📸 من اللعب: " + names if ui.get("auto") else names) if names else "لا توجد صور")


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


# ================= لوحة الفلاتر الزجاجية (المكتبة و«ألعابي في المنصات») =================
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


def stores_filter_label(self):
    self.filter_btn_text(self.stores_filter_btn, [("", self.stores_os), ("", self.stores_show)], "فلترة وترتيب")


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


SETTINGS_KEEP = ("glossary", "notes", "notes_seen", "onboarded", "ui_seen", "search_hist", "f95_user", "shared_gh_login",
                 "gh_report_repo", "keys", "models", "bases", "ai_order", "ai_skip", "win_runner", "win_runner_app", "win_proton")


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
    """مسح الذاكرة المؤقتة: الصور والمقاطع والتنزيلات والسجلات القديمة (تُعاد عند الحاجة)."""
    r = QtWidgets.QMessageBox.question(
        self, "مسح الذاكرة المؤقتة",
        "يُحذف المؤقت فقط: صور ومقاطع صفحات الألعاب، ملفات التنزيل المستخدمة، والسجلات الأقدم من 7 أيام.\n\n"
        "لا تُمس ترجماتك ولا ألعابك ولا الأغلفة التي اخترتها بنفسك. متابعة؟")
    if r != QtWidgets.QMessageBox.StandardButton.Yes:
        return

    def job():
        freed = sum(storage_clean(k) for k in ("media", "downloads", "logs"))
        self.bridge.ui.emit(lambda: (self.toast("✔ مُسحت الذاكرة المؤقتة", "حُرّرت %s" % fmt_size(freed)),
                                     self.storage_refresh(force=True)))
    threading.Thread(target=job, daemon=True).start()


def danger_card(self, srow):
    """ما لا يُتراجع عنه، آخر «التخزين»: مسح المؤقت وإعادة ضبط الإعدادات."""
    box = QtWidgets.QWidget()
    bl = QtWidgets.QVBoxLayout(box)
    bl.setContentsMargins(0, 0, 0, 0)
    bl.setSpacing(10)
    c = QtWidgets.QFrame()
    c.setObjectName("dangerCard")
    cl = QtWidgets.QVBoxLayout(c)
    cl.setContentsMargins(0, 0, 0, 0)
    cl.setSpacing(0)
    for t, d, bt, cb in (
            ("مسح الذاكرة المؤقتة", "الصور والمقاطع والتنزيلات والسجلات القديمة — تُعاد عند الحاجة",
             "مسح", self.cache_clear_ui),
            ("إعادة ضبط الإعدادات", "يرجع كل الإعدادات لقيمها الأصلية؛ مكتبتك وترجماتك ومفاتيحك تبقى",
             "إعادة ضبط", self.settings_reset_ui)):
        cl.addWidget(srow(t, d, button(bt, "dangerPill", cb)))
    bl.addWidget(c)
    return box
