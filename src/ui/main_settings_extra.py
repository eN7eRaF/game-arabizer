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
    sl.setContentsMargins(24, 20, 24, 20)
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
        clean_rows.append(srow("refresh", title, desc,
                               button("تنظيف", "pillBtn", lambda k=k: self.storage_clean_ui(k))))
    v.addWidget(label("تنظيف", "setH2"))
    v.addWidget(rows_card(clean_rows))

    gh = QtWidgets.QHBoxLayout()
    gh.addWidget(label("الألعاب المعرّبة", "setH2"))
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
        ui["status"].setVisible(not games)
        ui["status"].setText("لا توجد ألعاب معرّبة تأخذ مساحة بعد.")
        cols = 2
        for n, g in enumerate(games[:40]):
            grid.addWidget(self.storage_game_card(g), n // cols, n % cols)
    except RuntimeError:
        pass


def storage_game_card(self, g):
    c = QtWidgets.QFrame()
    c.setObjectName("storCard")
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
    nm = label(g["name"], "setTitle")
    nm.setWordWrap(False)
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
    fb.setIcon(make_icon("file", "#C9CDD6", 18))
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
        srow("refresh", "فحص التحديث", "يتحدث البرنامج تلقائياً، وهذا يفحص الآن",
             button("فحص", "pillBtn", self.check_update_now)),
        srow("globe", "صفحة المشروع", "الكود والإصدارات على GitHub",
             button("فتح", "pillBtn", lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(repo)))),
        srow("chart", "الإبلاغ عن مشكلة", "تقرير فيه السجلات ومعلومات الجهاز، بدون مفاتيحك السرية",
             button("إنشاء تقرير", "pillBtn", lambda: self.report_ui(None))),
        srow("file", "سجلات البرنامج", "مجلد السجلات وتقارير الرجوع التلقائي",
             button("فتح", "pillBtn", lambda: self.open_folder(os.path.join(CACHE_DIR, "logs")))),
    ]))
    return box
