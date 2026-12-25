# @arabizer-part indent=8
# ================= «خصائص التشغيل» لألعاب ويندوز (الرسوميات والأداء) =================
# كل خيار أوله «تلقائي»: البرنامج يختار ويجرّب البدائل وحده (src/launch/). ما يغيّره اللاعب هنا يُحفظ في
# launch_props["user"] ويغلب التلقائي، و«رجوع للتلقائي» يمسحه.

def open_launch_panel(self, p):
    e = lib_get(p) or {}
    prof = launch_profile(e)
    user = (e.get("launch_props") or {}).get("user") or {}
    how = find_launch(e) or {}
    dx = game_dx_api(e.get("path") or p, how.get("target") or "") if how.get("kind") == "win" else ""
    dlg = QtWidgets.QDialog(self)
    dlg.setWindowTitle("خصائص التشغيل — %s" % (e.get("name") or game_name(p)))
    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    dlg.setMinimumWidth(560)
    lay = QtWidgets.QVBoxLayout(dlg)
    lay.addWidget(label("كل خيار على «تلقائي» يختاره البرنامج ويجرّب غيره إن لم ينجح. ما تغيّره هنا يُحفظ لهذه اللعبة فقط.",
                        "hint", wrap=True))
    tabs = QtWidgets.QTabWidget()
    lay.addWidget(tabs, 1)
    # ---- الرسوميات ----
    gt = QtWidgets.QWidget()
    gl = QtWidgets.QFormLayout(gt)
    picked = graphics_pick(dict(prof, _user=[]) if "graphics" not in user else prof, dx, online=False)
    gcb = QtWidgets.QComboBox()
    gcb.addItem("تلقائي (المختار الآن: %s)" % GRAPHICS_STACKS[picked]["title"], "auto")
    for sid, st in GRAPHICS_STACKS.items():
        state = "" if graphics_ready(sid) is not None else ("  — يُستورد" if st["import"] else "  — يُنزَّل عند التشغيل")
        gcb.addItem(st["title"] + state, sid)
    gcb.setCurrentIndex(max(0, gcb.findData(user.get("graphics", "auto"))))
    gl.addRow("طريقة الرسوميات:", gcb)
    gl.addRow("", label("DirectX في هذه اللعبة: %s" % (dx or "غير معروف"), "hint"))

    def _import():
        f, _ = QtWidgets.QFileDialog.getOpenFileName(dlg, "ملف Game Porting Toolkit من Apple", os.path.expanduser("~/Downloads"),
                                                     "Disk image (*.dmg)")
        if f:
            self.install_runtime_ui(lambda pr, st: graphics_import_d3dmetal(f, pr, st), "D3DMetal",
                                    "⏳ استيراد D3DMetal من Game Porting Toolkit...", None, title="خصائص التشغيل")
    gl.addRow("", button("استيراد D3DMetal من Game Porting Toolkit…", "link", _import))
    tabs.addTab(gt, "الرسوميات")
    # ---- الأداء ----
    pt = QtWidgets.QWidget()
    pl = QtWidgets.QFormLayout(pt)
    mcb = QtWidgets.QComboBox()
    for t_, v_ in (("تلقائي (حين يدعمه Wine)", "auto"), ("تشغيل", True), ("إيقاف", False)):
        mcb.addItem(t_, v_)
    mcb.setCurrentIndex(max(0, mcb.findData(user.get("msync", "auto"))))
    pl.addRow("Msync:", mcb)
    hud = QtWidgets.QCheckBox("إظهار عدّاد الأداء أثناء اللعب")
    hud.setChecked(bool(prof.get("hud")))
    pl.addRow("", hud)
    fps = QtWidgets.QSpinBox()
    fps.setRange(0, 240)
    fps.setSpecialValueText("بلا حد")
    fps.setValue(int(prof.get("fps_limit") or 0))
    pl.addRow("حد الإطارات:", fps)
    args = QtWidgets.QLineEdit(prof.get("args") or "")
    args.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    pl.addRow("وسائط التشغيل:", args)
    envt = QtWidgets.QPlainTextEdit("\n".join("%s=%s" % kv for kv in (prof.get("env") or {}).items()))
    envt.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    envt.setPlaceholderText("KEY=VALUE  (سطر لكل متغير)")
    envt.setFixedHeight(80)
    pl.addRow("متغيرات البيئة:", envt)
    tabs.addTab(pt, "الأداء")
    # ---- سجل المحاولات ----
    hist = (e.get("launch_props") or {}).get("history") or []
    lines = ["%s  %s  %s%s" % (time.strftime("%m-%d %H:%M", time.localtime(h.get("t") or 0)), "✔" if h.get("ok") else "✖",
                               GRAPHICS_STACKS.get(h.get("graphics"), {}).get("title", h.get("graphics")),
                               ("  — " + h["why"]) if h.get("why") else "") for h in reversed(hist)]
    hv = QtWidgets.QPlainTextEdit("\n".join(lines) or "لا محاولات بعد.")
    hv.setReadOnly(True)
    hv.setFixedHeight(90)
    lay.addWidget(label("سجل آخر محاولات التشغيل", "cardTitle"))
    lay.addWidget(hv)
    row = QtWidgets.QHBoxLayout()

    def _save():
        env = {}
        for ln in envt.toPlainText().splitlines():
            k_, sep, v_ = ln.partition("=")
            if sep and k_.strip():
                env[k_.strip()] = v_.strip()
        launch_set(p, "user", graphics=gcb.currentData(), msync=mcb.currentData(),
                   hud=True if hud.isChecked() else "auto", fps_limit=fps.value() or "auto",
                   args=args.text().strip() or "auto", env=env or "auto")
        dlg.accept()
        self.statusBar().showMessage("✔ حُفظت خصائص التشغيل لهذه اللعبة", 6000)

    def _reset():
        lc = dict((lib_get(p) or {}).get("launch_props") or {})
        lc.pop("user", None)
        lib_set(p, launch_props=lc)
        dlg.accept()
        self.statusBar().showMessage("✔ رجعت خصائص التشغيل للتلقائي", 6000)
    save_b = button("حفظ", "primary", _save)
    reset_b = button("رجوع للتلقائي", "quiet", _reset)
    row.addWidget(save_b)
    row.addWidget(reset_b)
    row.addStretch(1)
    row.addWidget(button("إغلاق", "quiet", dlg.reject))
    lay.addLayout(row)
    self._launch_panel = dlg, {"graphics": gcb, "msync": mcb, "hud": hud, "fps": fps, "args": args, "env": envt,
                               "save": save_b, "reset": reset_b}
    dlg.show()
    return dlg
