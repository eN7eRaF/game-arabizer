# @arabizer-part indent=0
def qt_gui():
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt, Signal

    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    def _excepthook(t, v, tb):
        import traceback
        traceback.print_exception(t, v, tb)  # يذهب لسجل الجلسة
        if _qt_deleted_error(t, v):
            return  # عنصر أُغلق قبل أن يصله مؤقّته (تنقّل سريع): غير ضار، لا نزعج المستخدم بنافذة
        tel_capture_exc(t, v, tb, tags={"kind": "ui"})
        _guard_on_error(t, v, tb)  # إصدار جديد يتعطل أثناء الفتح: رجوع تلقائي للسابق (لا يعود إن نجح)
        try:
            QtWidgets.QMessageBox.warning(None, "خطأ", "حدث خطأ غير متوقع:\n%s\n\nلم يُغلق البرنامج، وسُجّل الخطأ." % v)
        except Exception:  # noqa
            pass
    sys.excepthook = _excepthook
    if os.name == "nt":  # شريط المهام يعرض أيقونة البرنامج لا أيقونة بايثون
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GameArabizer.App")
        except Exception:  # noqa
            pass
    if QtWidgets.QApplication.instance() is None:
        _plat = qt_prefer_xcb()
        if _plat:  # ترجمة الشاشة تحتاج X11 (تقرير ستيم دك: «الطبقة الشفافة تحتاج جلسة X11» في وضع سطح المكتب)
            os.environ["QT_QPA_PLATFORM"] = _plat
        # المتصفح المدمج (QtWebEngine) لا يُحمَّل بعد إنشاء التطبيق إلا بهذا الإعداد قبله — وإلا رُفض استيراده
        # فظل البرنامج يطلب تثبيته بعد كل إعادة تشغيل
        try:
            QtCore.QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
        except Exception:  # noqa
            pass
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setApplicationName("Game Arabizer")
    try:  # أيقونة النافذة وشريط المهام / الـDock
        _pm = QtGui.QPixmap()
        _pm.loadFromData(app_icon_bytes())
        if sys.platform == "darwin":  # أيقونات الـDock لها هامش حولها، وبدونه تبدو أكبر من جاراتها
            _mp = QtGui.QPixmap(_pm.size())
            _mp.fill(Qt.GlobalColor.transparent)
            _k = round(_pm.width() * 0.0975)
            _pt = QtGui.QPainter(_mp)
            _pt.setRenderHint(QtGui.QPainter.RenderHint.SmoothPixmapTransform)
            _pt.drawPixmap(_mp.rect().adjusted(_k, _k, -_k, -_k), _pm)
            _pt.end()
            _pm = _mp
        app.setWindowIcon(QtGui.QIcon(_pm))
    except Exception:  # noqa
        pass
    _icon_mark = os.path.join(CACHE_DIR, "icons", "installed.txt")
    try:
        _icon_done = open(_icon_mark).read().strip() == APP_ICON_VER
    except OSError:
        _icon_done = False
    if not _icon_done:  # الأيقونة على الاختصار / تطبيق الماك / قائمة لينكس — مرة واحدة
        def _icons_job():
            try:
                install_app_icons(lambda m: None)
                open(_icon_mark, "w").write(APP_ICON_VER)
            except Exception:  # noqa
                pass
        threading.Thread(target=_icons_job, daemon=True).start()
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    try:
        _qtr = QtCore.QTranslator(app)
        if _qtr.load("qtbase_ar", QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(_qtr)
    except Exception:  # noqa
        pass

    # تحذير Qt «Failed to compute left/right minimum bearings» يتكرر آلاف المرات على ستيم دك (2900 سطر في سجل
    # واحد): كتابته كل مرة في سجل الجلسة على بطاقة SD تبطئ الواجهة. نكتبه 3 مرات فقط، وبقية رسائل Qt كما هي.
    _qt_warned = {}

    def _qt_msg(mode, ctx, msg):
        if "minimum bearings" in msg:
            _qt_warned[msg] = _qt_warned.get(msg, 0) + 1
            if _qt_warned[msg] > 3:
                return
        try:
            sys.stderr.write(msg + "\n")
        except Exception:  # noqa
            pass
    try:
        QtCore.qInstallMessageHandler(_qt_msg)
    except Exception:  # noqa
        pass

    # ---- الخط العربي للواجهة ----
    fam = None
    _fr = []
    _t = threading.Thread(target=lambda: _fr.append(ensure_ui_font()), daemon=True)
    _t.start()
    # عنده خط من إصدار سابق: لا نؤخر الفتح لتنزيل الخط الجديد (يكمل في الخلفية ويظهر في الفتح التالي)
    _t.join(8 if os.path.exists(UI_FONT_PATH) else 20)
    for fp in (_fr[0] if _fr else [UI_FONT_PATH] if os.path.exists(UI_FONT_PATH) else []):
        fid = QtGui.QFontDatabase.addApplicationFont(fp)
        fams = QtGui.QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        fam = fam or (fams[0] if fams else None)
    base_font = app.font()
    if fam:
        base_font.setFamilies([fam, base_font.family()])
    base_font.setPixelSize(15)  # بالبكسل كبقية المقاييس: النقاط على الماك تصغّر النص (11 نقطة = 11 بكسل)
    app.setFont(base_font)

    cfg = load_cfg()
    cfg.setdefault("provider", "google")
    cfg.setdefault("theme", "dark")
    cfg.setdefault("glossary", [])
    colors, sheet = qss(cfg["theme"], cfg.get("accent"))
    app.setStyleSheet(sheet)

    def theme_palette(c):
        """النوافذ الصغيرة (اختيار التشغيل، الرسائل، منتقي الملفات) تأخذ خلفيتها من لوحة ألوان النظام لا من QSS:
        على ستيم دك (لوحة فاتحة) ظهرت بيضاء ونصها الفاتح لا يُقرأ. لوحة البرنامج بألوان المظهر المختار."""
        pal = QtGui.QPalette()
        role = QtGui.QPalette.ColorRole
        for r_, k_ in ((role.Window, "panel"), (role.WindowText, "text"), (role.Base, "bg"), (role.AlternateBase, "panel2"),
                       (role.Text, "text"), (role.Button, "panel2"), (role.ButtonText, "text"),
                       (role.ToolTipBase, "panel2"), (role.ToolTipText, "text"), (role.Highlight, "accent"),
                       (role.HighlightedText, "on_accent"), (role.PlaceholderText, "muted"), (role.Link, "accent")):
            pal.setColor(r_, QtGui.QColor(c[k_]))
        for r_ in (role.WindowText, role.Text, role.ButtonText):
            pal.setColor(QtGui.QPalette.ColorGroup.Disabled, r_, QtGui.QColor(c["muted"]))
        app.setPalette(pal)
    theme_palette(colors)

    # ---- وضع الشاشة الكبيرة (مثل Big Picture في Steam): ستيم دك وشاشات التلفاز ويد التحكم ----
    BIGMODE = {"on": False}  # اسم فريد: «big» مستخدم كمتغير محلي في دوال كثيرة
    BIG_QSS = """
    QStackedWidget#pages QPushButton, QDialog QPushButton, QMessageBox QPushButton {
        min-height: 46px; padding: 6px 22px; border-radius: 12px; }
    QStackedWidget#pages QLineEdit, QStackedWidget#pages QComboBox, QStackedWidget#pages QAbstractSpinBox,
    QDialog QLineEdit, QDialog QComboBox { min-height: 46px; padding: 2px 14px; border-radius: 12px; }
    QStackedWidget#pages QPushButton#acctState, QStackedWidget#pages QPushButton#f95StoreBtn,
    QStackedWidget#pages QPushButton#itchStoreBtn, QStackedWidget#pages QPushButton#steamStoreBtn,
    QStackedWidget#pages QPushButton#gogStoreBtn { min-height: 28px; padding: 0 4px; }
    QStackedWidget#pages QPushButton#setNavBtn { min-height: 28px; padding: 4px 14px; }
    QCheckBox { spacing: 14px; }
    QCheckBox::indicator { width: 48px; height: 28px; }
    QMenu { padding: 10px; }
    QMenu::item { padding: 14px 34px 14px 26px; border-radius: 10px; }
    QScrollBar:vertical { width: 14px; }
    QToolTip { font-size: 18px; padding: 8px 12px; }
    QFrame#bigBar { background: transparent; border: none; }
    QLabel#bigLogo { font-size: 20px; font-weight: 600; color: %(on_accent)s; background: %(accent)s; border-radius: 11px; }
    QLabel#bigClock { font-size: 18px; color: %(muted)s; padding: 0 10px; }
    QPushButton#bigTab, QPushButton#bigBack, QPushButton#bigQuit { background: transparent; border: 1px solid transparent;
        border-radius: 12px; padding: 6px 16px; min-height: 44px; font-size: 18px; font-weight: 400; color: %(muted)s; }
    QPushButton#bigTab:hover, QPushButton#bigBack:hover, QPushButton#bigQuit:hover { color: %(text)s; }
    QPushButton#bigTab:checked { color: %(text)s; font-weight: 500; }
    QStackedWidget#pages QPushButton#bigFilter { background: transparent; border: 1px solid transparent; border-radius: 12px;
        padding: 4px 12px; min-height: 36px; font-size: 16px; color: %(muted)s; }
    QStackedWidget#pages QPushButton#bigFilter:hover { color: %(text)s; }
    QStackedWidget#pages QPushButton#bigFilter:checked { color: %(text)s; border-color: %(border2)s; }
    QPushButton#bigAct { background: %(panel2)s; border: 1px solid %(border2)s; border-radius: 18px;
        min-height: 64px; padding: 6px 26px; font-size: 20px; font-weight: 400; }
    QPushButton#bigAct:hover { background: %(panel3)s; }
    QPushButton#bigActMain { background: %(accent)s; color: %(on_accent)s; border: none; border-radius: 18px;
        min-height: 64px; padding: 6px 44px; font-size: 22px; font-weight: 600; }
    QFrame#oskPanel { background: %(panel)s; border-top: 1px solid %(border2)s; border-radius: 0px;
                      border-top-left-radius: 18px; border-top-right-radius: 18px; }
    QLineEdit#oskEcho { font-size: 26px; min-height: 56px; border-radius: 14px; padding: 2px 16px; }
    QPushButton#oskKey { background: %(panel2)s; border: 2px solid transparent; border-radius: 12px;
        min-height: 54px; min-width: 54px; font-size: 24px; font-weight: 600; padding: 0 6px; }
    QPushButton#oskKey[cur="true"] { background: %(accent)s; color: %(on_accent)s; border-color: %(accent2)s; }
    QPushButton#oskKey[on="true"] { border-color: %(accent)s; color: %(accent)s; }
    QPushButton#oskKey:hover { background: %(panel3)s; }
    QPushButton#oskKey[cur="true"]:hover { background: %(accent)s; }
    """

    def big_sheet(sh):
        """في الشاشة الكبيرة: كل أحجام الخطوط في ورقة الأنماط ×1.3، مع أزرار وحقول أكبر تناسب 1280×800."""
        if not BIGMODE["on"]:
            return sh
        sh = re.sub(r"font-size:\s*(\d+)px", lambda m: "font-size: %dpx" % round(int(m.group(1)) * 1.3), sh)
        return sh + BIG_QSS % colors

    def game_mode_session():
        """البرنامج يعمل داخل وضع الألعاب في ستيم دك (Gamescope / واجهة Steam للتحكم)."""
        return bool(os.environ.get("SteamGamepadUI") or os.environ.get("SteamDeck") == "1"
                    or "gamescope" in (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower())

    def big_wanted():
        m = cfg.get("big_mode", "auto")
        return m == "on" or (m == "auto" and game_mode_session())

