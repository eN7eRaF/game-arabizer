# @arabizer-part indent=8
# ================= «خصائص التشغيل» لألعاب ويندوز (الرسوميات والأداء) =================
# كل خيار أوله «تلقائي»: البرنامج يختار ويجرّب البدائل وحده (src/launch/). ما يغيّره اللاعب هنا يُحفظ في
# launch_props["user"] ويغلب التلقائي، و«رجوع للتلقائي» يمسحه.

def open_launch_panel(self, p):
    """خصائص التشغيل: قسم «الرسوميات» في صفحة إعدادات اللعبة (كانت نافذة منفصلة)."""
    self.open_game_settings(p, "gfx")

def launch_rows(self, p):
    """صفوف «الرسوميات» و«الأداء» في إعدادات اللعبة. كل تغيير يُحفظ فوراً في launch_props["user"]."""
    e = lib_get(p) or {}
    prof = launch_profile(e)
    user = (e.get("launch_props") or {}).get("user") or {}
    how = find_launch(e) or {}
    dx = game_dx_api(e.get("path") or p, how.get("target") or "") if how.get("kind") == "win" else ""
    in_steam = bool(e.get("steamcmd") and e.get("appid")) and uses_steamworks(e.get("path") or p)
    auto = dict(prof, _user=[]) if "graphics" not in user else prof
    picked = steamwin_pick(auto, dx, e.get("path") or p) if in_steam else graphics_pick(auto, dx)
    gcb = QtWidgets.QComboBox()
    gcb.addItem("تلقائي (المختار الآن: %s)" % GRAPHICS_STACKS[picked]["title"], "auto")
    for sid, st in GRAPHICS_STACKS.items():
        if st.get("steam_only") or st["import"] and graphics_ready(sid) is None:
            continue  # D3DMetal: الاستيراد من Game Porting Toolkit قادم بعد التحقق من محتوى الحزمة
        state = "" if graphics_ready(sid) is not None else "  — يُنزَّل عند التشغيل"
        gcb.addItem(st["title"] + state, sid)
    gcb.setCurrentIndex(max(0, gcb.findData(user.get("graphics", "auto"))))
    mcb = QtWidgets.QComboBox()
    for t_, v_ in (("تلقائي (حين يدعمه Wine)", "auto"), ("تشغيل", True), ("إيقاف", False)):
        mcb.addItem(t_, v_)
    mcb.setCurrentIndex(max(0, mcb.findData(user.get("msync", "auto"))))
    hud = QtWidgets.QCheckBox()
    hud.setChecked(bool(prof.get("hud")))
    fps = QtWidgets.QSpinBox()
    fps.setRange(0, 240)
    fps.setSpecialValueText("بلا حد")
    fps.setValue(int(prof.get("fps_limit") or 0))
    fps.setMinimumWidth(120)
    args = QtWidgets.QLineEdit(prof.get("args") or "")
    args.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    args.setMinimumWidth(220)
    envt = QtWidgets.QPlainTextEdit("\n".join("%s=%s" % kv for kv in (prof.get("env") or {}).items()))
    envt.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    envt.setPlaceholderText("KEY=VALUE  (سطر لكل متغير)")
    envt.setFixedSize(260, 80)
    hist = (e.get("launch_props") or {}).get("history") or []
    lines = ["%s  %s  %s%s" % (time.strftime("%m-%d %H:%M", time.localtime(h.get("t") or 0)), "✔" if h.get("ok") else "✖",
                               GRAPHICS_STACKS.get(h.get("graphics"), {}).get("title", h.get("graphics")),
                               ("  — " + h["why"]) if h.get("why") else "") for h in reversed(hist)]

    def _save(*_):
        env = {}
        for ln in envt.toPlainText().splitlines():
            k_, sep, v_ = ln.partition("=")
            if sep and k_.strip():
                env[k_.strip()] = v_.strip()
        launch_set(p, "user", graphics=gcb.currentData(), msync=mcb.currentData(),
                   hud=True if hud.isChecked() else "auto", fps_limit=fps.value() or "auto",
                   args=args.text().strip() or "auto", env=env or "auto")

    def _reset():
        lc = dict((lib_get(p) or {}).get("launch_props") or {})
        lc.pop("user", None)
        lib_set(p, launch_props=lc)
        self.statusBar().showMessage("✔ رجعت خصائص التشغيل للتلقائي", 6000)
        self.open_game(p)
    env_t = QtCore.QTimer(envt)  # متغيرات البيئة تُحفظ بعد توقف الكتابة، لا مع كل حرف
    env_t.setSingleShot(True)
    env_t.setInterval(700)
    env_t.timeout.connect(_save)
    gcb.activated.connect(_save)
    mcb.activated.connect(_save)
    hud.toggled.connect(_save)
    fps.valueChanged.connect(_save)
    args.editingFinished.connect(_save)
    envt.textChanged.connect(env_t.start)
    reset_b = button("رجوع للتلقائي", "pillBtn", _reset)
    self._launch_ctl = {"graphics": gcb, "msync": mcb, "hud": hud, "fps": fps, "args": args, "env": envt,
                        "save": _save, "reset": reset_b}
    row, card = self.set_row, self.set_card
    return {
        "gfx": [card([
            row("طريقة الرسوميات", "DirectX في هذه اللعبة: %s. «تلقائي» يختار ويجرّب غيرها إن لم تنجح." % (dx or "غير معروف"), gcb),
            row("عدّاد الأداء", "يظهر في زاوية اللعبة أثناء اللعب.", hud),
            row("حد الإطارات", "يخفّف الحرارة واستهلاك البطارية.", fps)])],
        "perf": [card([
            row("Msync", "أخف على المعالج حين يدعمه Wine.", mcb),
            row("وسائط التشغيل", "تضاف إلى أمر تشغيل اللعبة.", args),
            row("متغيرات البيئة", "للحالات الخاصة فقط.", envt),
            row("سجل آخر محاولات التشغيل", "\n".join(lines) or "لا محاولات بعد.", None),
            row("رجوع للتلقائي", "يمسح كل ما غيّرته في الرسوميات والأداء لهذه اللعبة.", reset_b)])],
    }
