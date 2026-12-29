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
        if ev.type() == QtCore.QEvent.Type.Wheel:
            return self._page_wheel(obj, ev)
        return False

    @staticmethod
    def _page_wheel(obj, ev):
        """تمرير صفحات البرنامج: عجلة الفأرة كانت تحرّك الصفحة قليلاً جداً (أبطأ من GameHub بست مرات تقريباً).
        نقرة العجلة = 100 نقطة، ولوحة اللمس تتبع إصبعك كما هي."""
        try:
            sa = obj.parentWidget() if isinstance(obj, QtWidgets.QWidget) else None
            if not isinstance(sa, QtWidgets.QScrollArea) or obj is not sa.viewport():
                return False
            if ev.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                                 | Qt.KeyboardModifier.MetaModifier | Qt.KeyboardModifier.ShiftModifier):
                return False
            ad, pd = ev.angleDelta(), ev.pixelDelta()
            if abs(ad.x()) > abs(ad.y()) or abs(pd.x()) > abs(pd.y()):
                return False  # تمرير أفقي: كما هو
            bar = sa.verticalScrollBar()
            if bar.maximum() <= bar.minimum():
                return False
            if ev.phase() != Qt.ScrollPhase.NoScrollPhase and not pd.isNull():
                dy = pd.y()  # لوحة اللمس
            else:
                dy = ad.y() / 120.0 * 100
            if not dy:
                return False
            bar.setValue(int(round(bar.value() - dy)))
            return True
        except Exception:  # noqa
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
if cfg.get("start_page") == "last" and not big_wanted():  # الصفحة عند الفتح: آخر لعبة لعبتها
    try:
        _last = max((e for e in lib_load() if e.get("last_played") and e.get("path")
                     and os.path.exists(e["path"])), key=lambda e: e["last_played"], default=None)
        if _last:
            QtCore.QTimer.singleShot(350, lambda p=_last["path"]: w.open_game(p))
    except Exception:  # noqa
        pass
if PLAY_ON_START[0]:  # من اختصار Steam: تشغيل اللعبة مباشرة، والبرنامج يُغلق بعد انتهائها
    w.quit_after_game = PLAY_ON_START[0]
    QtCore.QTimer.singleShot(600, lambda p=PLAY_ON_START[0]: w.play(p))
if cfg.get("notes_seen") != VERSION:  # بطاقة «ما الجديد» مرة واحدة بعد كل تحديث (لا تظهر لمستخدم جديد)
    _seen = cfg.get("notes_seen")
    _new_user = not cfg.get("onboarded")
    cfg["notes_seen"] = VERSION
    save_cfg(cfg)
    if not _new_user:
        QtCore.QTimer.singleShot(2400, lambda s=_seen: w.show_update_card(s))
if not cfg.get("onboarded"):
    def _onb():
        cfg["onboarded"] = True
        cfg["ui_seen"] = "5.112"  # مستخدم جديد: لا داعي لإشعار «الجديد»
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
if cfg.get("ui_seen") != "5.112":  # تعريف بالواجهة الجديدة (مرة واحدة)
    cfg["ui_seen"] = "5.112"
    save_cfg(cfg)
    QtCore.QTimer.singleShot(1800, lambda: w.toast(
        "صفحة المنصات الجديدة", "حساباتك في سطر واحد، وألعابك المثبتة التي تنتظر التعريب أمامك بزر «عرّب».",
        "ok", [("حسناً", lambda: None)], 9000))
_rb = _guard_rolled_back_info()
if _rb:
    # رجعنا تلقائياً من إصدار توقف عند التشغيل: إشعار واضح بدل «أُغلق فجأة»
    PREV_CRASH[0] = None

    def _rb_copy(rp=_rb.get("report")):
        try:
            QtWidgets.QApplication.clipboard().setText(open(rp, encoding="utf-8", errors="replace").read()[-15000:])
            w.statusBar().showMessage("✔ نُسخ تقرير الخطأ — الصقه في المحادثة", 8000)
        except Exception:  # noqa
            pass
    QtCore.QTimer.singleShot(900, lambda: w.toast(
        "رجعتُ للإصدار %s تلقائياً" % _rb.get("to", VERSION),
        "الإصدار %s توقف عند التشغيل، فلن يُثبَّت مرة أخرى (يصلك الإصدار الذي بعده). حُفظ تقرير الخطأ%s."
        % (_rb.get("from", "?"), (" في: " + _rb["report"]) if _rb.get("report") else ""),
        "warn", [("نسخ التقرير", _rb_copy)] if _rb.get("report") else [], 15000))
if PREV_CRASH[0]:
    def _report():
        QtWidgets.QApplication.clipboard().setText(PREV_CRASH[0])
        QtWidgets.QMessageBox.information(
            w, "تقرير الإغلاق المفاجئ",
            "أُغلق البرنامج فجأة في المرة السابقة.\n\n"
            "نسخت لك تقرير الخطأ إلى الحافظة — الصقه في المحادثة لأعرف السبب بالضبط.\n"
            "(محفوظ أيضاً في: %s)" % os.path.join(os.path.dirname(CRASH_LOG), "last_crash.log"))
    QtCore.QTimer.singleShot(800, _report)


def _healthy_check():
    # النافذة فُتحت وبقيت سليمة: الإصدار صالح على هذا الجهاز (حارس بدء التشغيل)
    _guard_mark_healthy(w.isVisible())
    if os.environ.get("ARABIZER_EXIT_AFTER_HEALTHY"):  # فحص تلقائي: يفتح ثم يُغلق نفسه
        print("ARABIZER_HEALTHY %s %s" % (VERSION, "ok" if _GUARD["healthy"] else "fail"), flush=True)
        app.quit()
QtCore.QTimer.singleShot(_guard_delay_ms(), _healthy_check)
try:  # مراقب التجمّد: نبضة من الواجهة، وخيط يسجّل مكان التوقف إن تأخرت
    _ui_hb = [time.monotonic()]
    _ui_hb_t = QtCore.QTimer(app)
    _ui_hb_t.timeout.connect(lambda: (_ui_hb.__setitem__(0, time.monotonic()), ui_hang_arm()))
    _ui_hb_t.start(200)
    ui_freeze_watch(_ui_hb, threading.main_thread().ident)
    fd_limit_raise()
    fd_watch()
    steam_quiet_watch()
except Exception:  # noqa
    pass
# تنظيف الذاكرة الدوري في خيط الواجهة وحده: حين يعمل داخل خيط خلفي قد يحذف عناصر Qt من غير خيطها فيُغلق البرنامج
gc.disable()
_gc_last = [time.monotonic()]


def _gc_tick():
    c0, c1, c2 = gc.get_count()
    t0, t1, t2 = gc.get_threshold()
    if c0 <= t0:
        return
    if c2 > t2 and time.monotonic() - _gc_last[0] > 60:
        gc.collect()
        _gc_last[0] = time.monotonic()
    else:
        gc.collect(1 if c1 > t1 else 0)


_gc_t = QtCore.QTimer(app)
_gc_t.timeout.connect(_gc_tick)
_gc_t.start(1000)
rc = app.exec()
if not getattr(w, "restarting", False):  # إعادة تشغيل بعد تحديث: ستيم يبقى للنسخة الجديدة
    steam_exit_begin()
_mark_clean_exit()
return _quit_fast(rc)


