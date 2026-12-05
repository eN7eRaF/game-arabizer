# @arabizer-part indent=4
class _WheelGuard(QtCore.QObject):
    """عجلة الفأرة / لوحة اللمس فوق خانة أرقام أو قائمة منسدلة لا تغيّر قيمتها إلا إن ضغطت عليها أولاً
        (كانت تتغير بالخطأ أثناء تمرير الصفحة، مثل «كسر السطر» الذي صار 3 فقطعت كل كلمة في سطر)."""
    def eventFilter(self, obj, ev):
        if ev.type() == QtCore.QEvent.Type.Wheel and isinstance(obj, (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox)) \
                and not obj.hasFocus():
            p = obj.parentWidget()
            while p is not None and not isinstance(p, QtWidgets.QAbstractScrollArea):
                p = p.parentWidget()
            if p is not None:  # نمرّر العجلة للصفحة نفسها فتتحرك كالمعتاد
                QtWidgets.QApplication.sendEvent(p.viewport(), ev)
            return True
        return False
try:  # تصحيح قيمة كسر السطر إن تغيّرت بالخطأ (مثل 3)
    _c = load_cfg()
    if 0 < int(_c.get("wrap") or 0) < 12:
        _c["wrap"] = 0
        save_cfg(_c)
except Exception:  # noqa
    pass
_wg = _WheelGuard(app)
app.installEventFilter(_wg)

try:
    qt_gui.snd = UiSound()
except Exception:  # noqa
    qt_gui.snd = None
try:  # حركة الأيقونات في كل البرنامج
    qt_gui.icon_fx = IconFx(app)
    app.installEventFilter(qt_gui.icon_fx)
except Exception:  # noqa
    pass
w = qt_gui.main = Main()
try:
    w.pad = PadNav(w)
except Exception as _ex:  # noqa — يد التحكم ميزة إضافية: لا تمنع تشغيل البرنامج
    print("pad init:", _ex)
if big_wanted():
    w.set_big(True)  # وضع الشاشة الكبيرة: تلقائياً في وضع الألعاب على ستيم دك، أو من الإعدادات
elif game_mode_session():
    w.showFullScreen()
w.show()
if not cfg.get("onboarded"):
    def _onb():
        cfg["onboarded"] = True
        cfg["ui_seen"] = "5.54"  # مستخدم جديد: لا داعي لإشعار «الجديد»
        save_cfg(cfg)
        try:
            w._onb = Onboarding(w.centralWidget(), lambda: None)
        except Exception:  # noqa
            pass
    if not lib_load():
        QtCore.QTimer.singleShot(700, _onb)
    else:
        cfg["onboarded"] = True
        save_cfg(cfg)
if cfg.get("ui_seen") != "5.54":  # تعريف بالواجهة الجديدة (مرة واحدة)
    cfg["ui_seen"] = "5.54"
    save_cfg(cfg)
    QtCore.QTimer.singleShot(1800, lambda: w.toast(
        "واجهة جديدة ✨", "ألوان تمييز تختارها من الإعدادات، أصوات خفيفة، إضاءة الغلاف، وتجميع المكتبة حسب المحرك أو المصدر.",
        "ok", [("جميل", lambda: None)], 9000))
if PREV_CRASH[0]:
    def _report():
        QtWidgets.QApplication.clipboard().setText(PREV_CRASH[0])
        QtWidgets.QMessageBox.information(
            w, "تقرير الإغلاق المفاجئ",
            "أُغلق البرنامج فجأة في المرة السابقة.\n\n"
            "نسخت لك تقرير الخطأ إلى الحافظة — الصقه في المحادثة لأعرف السبب بالضبط.\n"
            "(محفوظ أيضاً في: %s)" % os.path.join(os.path.dirname(CRASH_LOG), "last_crash.log"))
    QtCore.QTimer.singleShot(800, _report)
rc = app.exec()
_mark_clean_exit()
return rc


