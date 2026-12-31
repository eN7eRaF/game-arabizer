# @arabizer-part indent=8
# ================= ترجمة الشاشة (OCR) لأي لعبة =================
def screen_init(self):
    self.screen = None          # الجلسة الحالية (ScreenSession)
    self.screen_hk = None       # الاختصار العام
    self.screen_hk_err = ""
    self.screen_sc = None       # الاختصار داخل البرنامج
    self.screen_wait = None     # لعبة شُغّلت وننتظر ظهور نافذتها
    self._screen_wait_busy = False
    self._pad_held = set()
    self.screen_wait_t = QtCore.QTimer(self)
    self.screen_wait_t.timeout.connect(self._screen_wait_tick)
    self.screen_hotkey_apply()
    QtCore.QTimer.singleShot(2000, self._screen_pad_hook)  # يد التحكم تُنشأ بعد النافذة

def screen_hotkey_apply(self):
    if self.screen_hk is not None:
        self.screen_hk.stop()
        self.screen_hk = None
    seq = cfg.get("screen_hotkey") or SCREEN_HOTKEY_DEFAULT
    if self.screen_sc is None:
        self.screen_sc = QtGui.QShortcut(self)
        self.screen_sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self.screen_sc.activated.connect(lambda *_: self.screen_toggle())
    self.screen_sc.setKey(QtGui.QKeySequence(seq))
    self.screen_hk_err = ""
    if cfg.get("screen_global", True) is False or os.environ.get("ARABIZER_NO_GLOBAL_HOTKEY"):
        return
    hk = GlobalHotkey(seq, lambda: self.bridge.ui.emit(lambda: self.screen_toggle(from_hotkey=True)))
    if hk.start():
        self.screen_hk = hk
    else:
        self.screen_hk_err = hk.error
    # تحديد مناطق الترجمة من داخل اللعبة (اختصار ثانٍ ثابت؛ فشله لا يؤثر على الأول)
    if getattr(self, "screen_rhk", None) is not None:
        self.screen_rhk.stop()
    rhk = GlobalHotkey(SCREEN_REGION_HOTKEY, lambda: self.bridge.ui.emit(lambda: self.screen_region_ui()))
    self.screen_rhk = rhk if rhk.start() else None
    # تصوير اللعبة للتقرير من داخلها
    if getattr(self, "shot_hk", None) is not None:
        self.shot_hk.stop()
    shk = GlobalHotkey(cfg.get("shot_hotkey") or SHOT_HOTKEY_DEFAULT,
                       lambda: self.bridge.ui.emit(lambda: self.game_shot_now(from_hotkey=True)))
    self.shot_hk = shk if shk.start() else None

def game_shot_now(self, p=None, from_hotkey=False, grab=None):
    """يصوّر نافذة اللعبة الجارية ويحفظها مع لقطاتها، ليرفقها اللاعب بتقريره إن أراد. يعيد مسار الصورة أو None.
    grab: دالة تصوير بديلة (للفحص بلا شاشة) تأخذ النافذة وتعيد بايتات PNG."""
    if gamescope_session() and grab is None:  # وضع الألعاب: نافذة واحدة ظاهرة؛ زر ستيم يصوّر اللعبة نفسها
        self.toast("📸 صوّر بزر Steam", "داخل اللعبة اضغط Steam + R1، ثم أرفق الصورة حين تبلغ عن مشكلة.", "info")
        return None
    keys = screen_hotkey_text(cfg.get("shot_hotkey") or SHOT_HOTKEY_DEFAULT)
    games = [(0, p, None)] if p else self._screen_running_games()
    if not games:
        self.toast("لا توجد لعبة تعمل الآن", "شغّل اللعبة، ثم اضغط %s وأنت داخلها." % keys, "warn")
        return None
    try:
        wins = list_windows()
    except Exception:  # noqa
        wins = []
    win = self._screen_pick_auto(wins, p, from_hotkey)
    if win is None:
        self.toast("لم أجد نافذة اللعبة", "اضغط %s وأنت داخل اللعبة لتصويرها." % keys, "warn")
        return None
    g = p or self._screen_root_for(win) or games[0][1]
    try:
        data = (grab or self._window_png)(win)
        if not data:
            raise RuntimeError("صورة فارغة")
    except Exception as ex:  # noqa
        self.toast("تعذر تصوير اللعبة", str(ex), "warn")
        return None
    e = lib_get(g) or {"path": g, "name": game_name(g)}
    f = save_game_shot(e, data)
    self.shot_flash("📸 صُوّرت «%s». أرفقها حين تبلغ عن مشكلة" % (e.get("name") or game_name(g)))
    if getattr(self, "rep_ui", None) and self.rep_ui["game"].currentData() == g:
        self.report_form_shots_btn()
        if not from_hotkey:  # ضغط «صوّر اللعبة الآن» في النموذج نفسه: هذه إرفاق منه
            self.report_form_add([f])
    return f

def _window_png(self, win):
    """بايتات PNG لنافذة: الماك بـ screencapture (ولو كانت خلف البرنامج)، وغيره بـ Qt ثم المنطقة من الشاشة."""
    if sys.platform == "darwin":
        tmp = mac_shot_tmp("gameshot")
        mac_capture(win["id"], tmp)
        try:
            with open(tmp, "rb") as fh:
                return fh.read()
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    scr = QtGui.QGuiApplication.primaryScreen()
    img = scr.grabWindow(int(win.get("id") or 0)).toImage() if win.get("id") else QtGui.QImage()
    if img.isNull() or ScreenSession._blank(img):
        img = qt_grab_rect(qt_window_rect(win)[0])
    buf = QtCore.QBuffer()
    buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())

def shot_flash(self, text, ms=1800):
    """رسالة قصيرة فوق كل النوافذ (اللعبة في المقدمة)، لا تأخذ التركيز ولا النقر."""
    w = QtWidgets.QLabel(text)
    w.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                     | Qt.WindowType.WindowTransparentForInput)
    w.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    w.setStyleSheet("QLabel{background:rgba(20,20,24,230);color:#fff;border-radius:12px;padding:10px 18px;"
                    "font-size:16px;}")
    w.adjustSize()
    g = QtGui.QGuiApplication.primaryScreen().availableGeometry()
    w.move(g.center().x() - w.width() // 2, g.top() + 40)
    w.show()
    self._shot_flash_w = w
    QtCore.QTimer.singleShot(ms, w.close)

def _screen_pad_hook(self):
    rd = getattr(getattr(self, "pad", None), "reader", None)
    if rd is not None:
        try:
            rd.button.connect(self._screen_pad_btn)
        except Exception:  # noqa
            pass

def _screen_pad_btn(self, name, down):
    if down:
        self._pad_held.add(name)
    else:
        self._pad_held.discard(name)
        return
    if cfg.get("screen_pad", True) is False or not set(SCREEN_PAD_COMBO) <= self._pad_held:
        return
    # داخل البرنامج نفسه هذان الزران للتنقل؛ الاختصار للعبة في المقدمة (أو لإيقاف ترجمة تعمل)
    if self.screen is not None or QtWidgets.QApplication.applicationState() != Qt.ApplicationState.ApplicationActive:
        self._pad_held.clear()
        self.screen_toggle(from_hotkey=True)

def screen_btn_sync(self):
    """قسم «ترجمة الشاشة» في الشريط يصير ذهبياً وهي تعمل، وزر صفحتها يصير «أوقف»."""
    on = self.__dict__.get("screen") is not None  # لا getattr: قبل screen_init يعيد دالة Qt بنفس الاسم
    b = self.screen_btn
    b.setIcon(make_icon("screen", colors["accent" if on else "text"], 26))
    b.setAccessibleName("ترجمة الشاشة (تعمل الآن)" if on else "ترجمة الشاشة")
    go_b = getattr(self, "screen_go_btn", None)
    if go_b is not None:
        try:
            go_b.setText("أوقف ترجمة الشاشة" if on else "ابدأ الآن…")
        except RuntimeError:
            pass

def build_screen_page(self):
    """قسم «ترجمة الشاشة»: صفحة فيها التشغيل والإيقاف وكل إعداداتها (كانت زر أمر في الشريط وقسماً في الإعدادات)."""
    main_ = self

    class ScreenPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            main_.scr_v.setContentsMargins(m, 36, m, 40)
    w = ScreenPage()
    outer = QtWidgets.QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QtWidgets.QWidget()
    inner.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(inner)
    v.setSpacing(DS_SPACE[4])
    self.scr_v = v
    inner.setMaximumWidth(720 + 2 * 48)  # عمود قراءة واحد مثل الإعدادات، في بداية السطر
    sa.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignAbsolute)
    sa.setWidget(inner)
    outer.addWidget(sa, 1)
    v.addWidget(label("ترجمة الشاشة", "pageH1"))
    try:
        self.screen_card = self.build_screen_settings(self.set_row, self.set_card)
        v.addWidget(self.screen_card)
    except Exception as ex:  # noqa — خطأ في القسم لا يمنع فتح البرنامج
        print("screen page:", ex)
        v.addWidget(label("تعذر عرض إعدادات ترجمة الشاشة.", "muted"))
    v.addStretch(1)
    return w

def screen_toggle(self, p=None, from_hotkey=False):
    now = time.time()
    if now - getattr(self, "_screen_last_toggle", 0) < 0.5:  # ضغطة واحدة وصلت من طريقين
        return
    self._screen_last_toggle = now
    if self.screen is not None:
        self.screen_stop()
    else:
        self.screen_start(p, from_hotkey)

def screen_stop(self, msg="⏸ أوقفت ترجمة الشاشة"):
    s, self.screen = self.screen, None
    self.screen_btn_sync()
    if s is not None:
        s.stop()
        if s.n_tr:
            msg += " — حُفظت %d ترجمة جديدة للمرات القادمة" % s.n_tr
    self.statusBar().showMessage(msg, 8000)

def _screen_ended(self, s, msg):
    if self.screen is s:
        self.screen = None
        self.screen_btn_sync()
    if msg == "NEED_TESSERACT":
        self.screen_install_tesseract(lambda: self.screen_start(s.root, win=s.win))
        return
    if msg == "NO_WIN_LANG":
        QtWidgets.QMessageBox.warning(
            self, "ترجمة الشاشة",
            "قارئ النصوص المدمج في Windows لا يعرف لغة هذه اللعبة بعد.\n\n"
            "أضفها مرة واحدة: إعدادات Windows ← الوقت واللغة ← اللغة والمنطقة ← «إضافة لغة» ← English (United States) "
            "(أو لغة اللعبة) ثم أعد تشغيل ترجمة الشاشة.")
        return
    self.statusBar().showMessage(msg, 12000)

def screen_ready(self, then=None):
    """محرك القراءة وأذونات النظام جاهزة؟ (وإلا نعرض الحل) — يعيد اسم المحرك أو None."""
    be, why = screen_backend()
    if not be:
        if why == "NEED_TESSERACT":
            self.screen_install_tesseract(then)
        else:
            QtWidgets.QMessageBox.warning(self, "ترجمة الشاشة", why)
        return None
    if QtGui.QGuiApplication.platformName() == "wayland":
        QtWidgets.QMessageBox.warning(
            self, "ترجمة الشاشة",
            "الطبقة الشفافة تحتاج X11، والبرنامج يعمل الآن بـ Wayland (لم يتوفر XWayland أو تعذر تشغيله).\n"
            "أغلق البرنامج وافتحه من جديد؛ وإن تكررت الرسالة ارفع تقريراً من %s.\n"
            "في Steam Deck: ترجمة الشاشة تعمل أيضاً في وضع الألعاب." % settings_path("help"))
        return None
    if sys.platform == "darwin" and mac_screen_access() is False:
        mac_screen_access(request=True)
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("إذن تسجيل الشاشة")
        box.setIcon(QtWidgets.QMessageBox.Icon.Information)
        box.setText("ترجمة الشاشة تحتاج إذن «تسجيل الشاشة» من macOS لتقرأ نافذة اللعبة.")
        box.setInformativeText("إعدادات النظام ← الخصوصية والأمن ← تسجيل الشاشة والصوت ← فعّل «معرّب الألعاب»، "
                               "ثم أغلق البرنامج وافتحه مرة أخرى. الصور تُقرأ على جهازك ولا تُرسل لأي مكان.")
        op = box.addButton("فتح الإعدادات", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("لاحقاً", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is op:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(
                "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"))
        return None
    return be

def screen_install_tesseract(self, then=None):
    if not sys.platform.startswith("linux"):
        QtWidgets.QMessageBox.warning(self, "ترجمة الشاشة",
                                      "قراءة الشاشة هنا تحتاج Tesseract.\nثبّته من github.com/UB-Mannheim/tesseract/wiki "
                                      "ثم أعد المحاولة.")
        return
    # بلا سؤال (طلب المستخدم: «الأدوات تتحمّل وتتثبت وتتضبط تلقائياً، المستخدم يلعب مباشرة»): الأداة تُثبَّت عادةً
    # في الخلفية عند فتح البرنامج؛ هنا فقط إن لم تكتمل بعد (بلا إنترنت وقتها، أو فتح الترجمة قبل انتهائها)
    self.install_runtime_ui(lambda pr, st: tesseract_install(pr, st), "Tesseract",
                            "⏳ تجهيز قراءة الشاشة (مرة واحدة، حوالي 40 ميغابايت — داخل مجلد البرنامج)...",
                            then, title="ترجمة الشاشة")

def screen_start(self, p=None, from_hotkey=False, win=None, grab=None):
    """grab: دالة تصوير بديلة (للفحص التلقائي بلا شاشة)."""
    be = self.screen_ready(lambda: self.screen_start(p, from_hotkey, win))
    if not be:
        return
    if be == "tesseract":
        lang = tess_lang(cfg.get("source_lang"))

        def _lang_job():  # ملف قراءة لغة اللعبة (يُنزّل مرة واحدة): ستيم دك بلا أي ملف، حتى الإنجليزية
            try:
                ok_ = tess_ensure_lang(lang, lambda m: self.bridge.ui.emit(
                    lambda: self.statusBar().showMessage("تنزيل ملف قراءة النصوص (مرة واحدة)…", 15000)))
            except Exception:  # noqa
                ok_ = False
            if not ok_ and lang != "eng":
                self.bridge.ui.emit(lambda: self.statusBar().showMessage(
                    "⚠ لم أستطع تنزيل ملف قراءة لغة اللعبة (%s)، ستُقرأ بالإنجليزية" % lang, 10000))
        threading.Thread(target=_lang_job, daemon=True).start()
    grab_bg = False
    if win is None and grab is None and gamescope_session():
        # وضع الألعاب في ستيم دك: لعبة واحدة ظاهرة دائماً، فلا نافذة «اختر اللعبة» (قائمتها فارغة هنا):
        # الشاشة كلها تُصوَّر من gamescope عبر PipeWire
        win, grab = self._screen_gamescope()
        if win is None:
            return
        grab_bg = True
    if win is None:
        try:
            wins = list_windows()
        except Exception as e:  # noqa
            QtWidgets.QMessageBox.warning(self, "ترجمة الشاشة", "تعذرت قراءة نوافذ النظام:\n%s" % e)
            return
        win = self._screen_pick_auto(wins, p, from_hotkey)
        if win is None:
            win = self.screen_pick_dialog(wins, p)
            if not win:
                return
    root = p or self._screen_root_for(win)
    guard = anti_cheat_once(root)
    if guard and not from_hotkey and QtWidgets.QApplication.applicationState() == Qt.ApplicationState.ApplicationActive:
        if not self._screen_guard_ask(guard):
            return
        anti_cheat_told(root)
        guard = ""
    s = ScreenSession(self, win, root, backend=be, grab=grab, on_end=self._screen_ended, grab_bg=grab_bg)
    self.screen = s
    self.screen_btn_sync()
    s.start()
    if guard:  # اللاعب داخل اللعبة: لا نافذة فوقها، والتنبيه في الطبقة نفسها
        anti_cheat_told(root)
        s.overlay.flash("تنبيه: في اللعبة حماية ضد الغش (%s). الأسلم إيقاف الترجمة في اللعب مع الآخرين: %s"
                        % (guard, screen_hotkey_text()), 12000)
    name = (lib_get(root) or {}).get("name") if root else None
    self.statusBar().showMessage("🖥 ترجمة الشاشة تعمل على «%s» — %s للإيقاف"
                                 % (name or window_label(win), screen_hotkey_text()), 12000)
    return s

def _screen_guard_ask(self, guard):
    """لعبة فيها حماية ضد الغش، أول مرة: يعرف اللاعب ما تفعله الترجمة ويقرر."""
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("ترجمة الشاشة")
    box.setIcon(QtWidgets.QMessageBox.Icon.Information)
    box.setText("في هذه اللعبة حماية ضد الغش (%s)." % guard)
    box.setInformativeText("ترجمة الشاشة تصوّر نافذة اللعبة من خارجها، ولا تغيّر ملفاتها ولا ذاكرتها. لكن الحماية هي التي "
                           "تقرر ما تقبله، ولا نضمن قرارها.\n\nالأسلم ألا تستخدمها في اللعب مع الآخرين عبر الإنترنت. "
                           "لن نسألك عن هذه اللعبة مرة أخرى.")
    go = box.addButton("شغّل الترجمة", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is go

def _screen_gamescope(self, capture=None):
    """(نافذة = الشاشة كلها، دالة تصوير) لوضع الألعاب، أو (None, None) مع رسالة إن لم تتوفر صورة gamescope."""
    capture = capture or gamescope_capture
    try:
        node = gamescope_node()
        if not node or not node[1]:
            raise RuntimeError("لا يوجد مصدر فيديو في PipeWire")
    except Exception as e:  # noqa
        screen_log("gamescope: %s" % e)
        QtWidgets.QMessageBox.warning(self, "ترجمة الشاشة",
                                      "لم أستطع الوصول لصورة الشاشة في وضع الألعاب:\n%s\n\n"
                                      "ارفع تقريراً من %s ليصلني السبب." % (e, settings_path("help")))
        return None, None
    scr = QtGui.QGuiApplication.primaryScreen()
    g = scr.geometry()
    d = float(scr.devicePixelRatio() or 1.0)
    win = {"id": 0, "pid": 0, "owner": "gamescope", "title": "شاشة اللعبة", "x": int(g.x() * d), "y": int(g.y() * d),
           "w": int(g.width() * d), "h": int(g.height() * d), "scale": 1.0}
    screen_log("gamescope: مصدر %d بمقاس %dx%d، والطبقة %dx%d" % (node[0], node[1], node[2], win["w"], win["h"]))

    def grab(_win):
        data, w_, h_, stride = capture(node)
        return QtGui.QImage(data, w_, h_, stride, QtGui.QImage.Format.Format_RGB888).copy()
    return win, grab

def _screen_running_games(self):
    out = []
    for g, (proc, t0) in list(getattr(self, "running", {}).items()):
        out.append((t0, g, getattr(proc, "pid", None)))
    for g, pids in list(getattr(self, "ext_running", {}).items()):
        for pid in pids or []:
            out.append((0, g, pid))
    out.sort(key=lambda x: -x[0])
    return out

def _screen_hints(self, g):
    e = lib_get(g) or {}
    hints = [e.get("name") or "", game_name(g), os.path.basename(g.rstrip("/\\"))]
    try:
        how = find_launch(e) or {}
        if how.get("target"):
            hints.append(os.path.splitext(os.path.basename(str(how["target"])))[0])
    except Exception:  # noqa
        pass
    return [h for h in hints if h]

def _screen_pick_auto(self, wins, p, from_hotkey):
    if not wins:
        return None
    if from_hotkey and QtWidgets.QApplication.applicationState() != Qt.ApplicationState.ApplicationActive:
        return wins[0]  # الاختصار ضُغط داخل اللعبة: النافذة الأمامية هي اللعبة
    games = [(0, p, None)] if p else self._screen_running_games()
    for _t, g, pid in games:
        pids = set()
        if pid:
            pids = descendant_pids(pid)
        elif g in getattr(self, "running", {}):
            pids = descendant_pids(self.running[g][0].pid)
        w = guess_game_window(wins, self._screen_hints(g), pids)
        if w:
            return w
    return None

def _screen_root_for(self, win):
    for _t, g, pid in self._screen_running_games():
        if pid and win.get("pid") in descendant_pids(pid):
            return g
    return None

def screen_pick_dialog(self, wins, p=None):
    dlg = QtWidgets.QDialog(self)
    dlg.setWindowTitle("ترجمة الشاشة — اختر نافذة اللعبة")
    dlg.setMinimumWidth(520)
    v = QtWidgets.QVBoxLayout(dlg)
    v.addWidget(label("اختر النافذة التي تريد ترجمة نصوصها:" if wins else
                      "لا أرى أي نافذة مفتوحة. شغّل اللعبة أولاً ثم أعد المحاولة.", "muted", True))
    lst = QtWidgets.QListWidget()
    for w in wins:
        lst.addItem(window_label(w))
    if wins:
        lst.setCurrentRow(0)
    lst.itemDoubleClicked.connect(lambda *_: dlg.accept())
    v.addWidget(lst, 1)
    v.addWidget(label("نصيحة: شغّل اللعبة بنافذة أو «ملء الشاشة بلا حدود» (Borderless)، ثم اضغط %s "
                      "وأنت داخل اللعبة." % screen_hotkey_text(), "muted", True))
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                    | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    v.addWidget(bb)
    if not dlg.exec() or not wins or lst.currentRow() < 0:
        return None
    return wins[lst.currentRow()]

def screen_game_toggle(self, p, on):
    """من قائمة اللعبة: ترجمة الشاشة تبدأ تلقائياً كلما شُغّلت هذه اللعبة."""
    lib_set(p, screen_tr=bool(on))
    if on:
        if self.screen is None and any(g == p for _t, g, _pid in self._screen_running_games()):
            self.screen_start(p)
        else:
            self.statusBar().showMessage("🖥 ترجمة الشاشة ستعمل تلقائياً عند تشغيل «%s» — %s للتشغيل والإيقاف"
                                         % ((lib_get(p) or {}).get("name") or game_name(p), screen_hotkey_text()),
                                         12000)
    elif self.screen is not None and self.screen.root == p:
        self.screen_stop()
    if self.game_path == p:
        self.open_game(p)

def screen_after_play(self, p, proc):
    """بعد تشغيل لعبة فُعّلت لها ترجمة الشاشة: ننتظر نافذتها ثم نبدأ."""
    if not (lib_get(p) or {}).get("screen_tr") or self.screen is not None:
        return
    self.screen_wait = {"p": p, "pid": getattr(proc, "pid", None), "t0": time.time(), "until": time.time() + 180}
    self.screen_wait_t.start(2500)

def _screen_wait_tick(self):
    w = self.screen_wait
    if not w or self.screen is not None:
        self.screen_wait_t.stop()
        self.screen_wait = None
        return
    if time.time() > w["until"]:
        self.screen_wait_t.stop()
        self.screen_wait = None
        self.statusBar().showMessage("لم أتعرف على نافذة اللعبة تلقائياً — اضغط %s داخل اللعبة لتشغيل ترجمة الشاشة"
                                     % screen_hotkey_text(), 15000)
        return
    if time.time() - w["t0"] < 5 or self._screen_wait_busy:  # نترك اللعبة تفتح نافذتها الحقيقية أولاً
        return
    if gamescope_session():
        # وضع الألعاب في ستيم دك: نوافذ الألعاب لا تظهر لنا فلا تُطابَق أبداً (كانت ترجمة الشاشة لا تبدأ إلا
        # بالاختصار). الشاشة كلها تُصوَّر من gamescope كما يفعل الاختصار، بعد أن تفتح اللعبة نافذتها
        if time.time() - w["t0"] < 8:
            return
        self.screen_wait_t.stop()
        self.screen_wait = None
        self.screen_start(w["p"])
        return
    self._screen_wait_busy = True
    hints = self._screen_hints(w["p"])

    def job():
        win = None
        try:
            pids = descendant_pids(w["pid"]) if w.get("pid") else set()
            win = guess_game_window(list_windows(), hints, pids)
        except Exception:  # noqa
            pass

        def done():
            self._screen_wait_busy = False
            if win and self.screen_wait is w and self.screen is None:
                self.screen_wait_t.stop()
                self.screen_wait = None
                self.screen_start(w["p"], win=win)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def build_screen_settings(self, srow, rows_card):
    """صفوف صفحة «ترجمة الشاشة»: التشغيل والإيقاف، ثم إعداداتها."""
    be, why = screen_backend()
    if be == "vision":
        eng = "Vision المدمج في macOS (بلا تنزيل)"
    elif be == "winocr":
        eng = "قارئ النصوص المدمج في Windows (بلا تنزيل)"
    elif be == "rapidocr":
        eng = "RapidOCR (قارئ دقيق على جهازك، بلا إنترنت)"
    elif be == "tesseract":
        eng = "Tesseract — %s" % (tesseract_binary() or "")
    else:
        eng = "غير جاهز: " + ("يحتاج Tesseract" if why == "NEED_TESSERACT" else why)
    eng_btn = None
    if why == "NEED_TESSERACT":
        eng_btn = button("تنزيل Tesseract", "accentPill",
                         lambda: self.screen_install_tesseract(lambda: self.go(PAGE_SCREEN)))
    elif sys.platform == "darwin":
        eng_btn = button("إذن تسجيل الشاشة", "pillBtn", lambda: (mac_screen_access(request=True), QtGui.QDesktopServices.openUrl(
            QtCore.QUrl("x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture"))))
    key = QtWidgets.QKeySequenceEdit(QtGui.QKeySequence(cfg.get("screen_hotkey") or SCREEN_HOTKEY_DEFAULT))
    key.setMinimumWidth(170)
    try:
        key.setMaximumSequenceLength(1)
    except AttributeError:
        pass
    hk_note = label("", "setDesc", True)

    def _hk_status():
        if cfg.get("screen_global", True) is False:
            hk_note.setText("يعمل داخل البرنامج فقط (الاختصار العام متوقف)")
        elif getattr(self, "screen_hk", None) is not None:
            hk_note.setText("")  # يعمل: وصف الصف يكفي
        elif not hasattr(self, "screen_hk"):  # الإعدادات تُبنى قبل تسجيل الاختصار عند الفتح
            hk_note.setText("")
        else:
            hk_note.setText("⚠ " + (getattr(self, "screen_hk_err", "") or "لم يُسجَّل") + " — يبقى يعمل داخل البرنامج")
        hk_note.setVisible(bool(hk_note.text()))

    def _hk_save():
        s_ = key.keySequence().toString(QtGui.QKeySequence.SequenceFormat.PortableText)
        if not s_:
            return
        cfg["screen_hotkey"] = s_
        save_cfg(cfg)
        self.screen_hotkey_apply()
        _hk_status()
    key.editingFinished.connect(_hk_save)
    shot_key = QtWidgets.QKeySequenceEdit(QtGui.QKeySequence(cfg.get("shot_hotkey") or SHOT_HOTKEY_DEFAULT))
    shot_key.setMinimumWidth(170)
    try:
        shot_key.setMaximumSequenceLength(1)
    except AttributeError:
        pass

    def _shot_save():
        s_ = shot_key.keySequence().toString(QtGui.QKeySequence.SequenceFormat.PortableText)
        if s_:
            cfg["shot_hotkey"] = s_
            save_cfg(cfg)
            self.screen_hotkey_apply()
    shot_key.editingFinished.connect(_shot_save)
    _hk_status()
    kw = QtWidgets.QWidget()
    kl = QtWidgets.QVBoxLayout(kw)
    kl.setContentsMargins(0, 0, 0, 0)
    kl.setSpacing(4)
    kl.addWidget(key)
    kl.addWidget(hk_note)
    glob_cb = Switch()
    glob_cb.setChecked(cfg.get("screen_global", True) is not False)
    glob_cb.toggled.connect(lambda on: (cfg.__setitem__("screen_global", bool(on)), save_cfg(cfg),
                                        self.screen_hotkey_apply(), _hk_status()))
    pad_cb = Switch()
    pad_cb.setChecked(cfg.get("screen_pad", True) is not False)
    pad_cb.toggled.connect(lambda on: (cfg.__setitem__("screen_pad", bool(on)), save_cfg(cfg)))
    spd = QtWidgets.QComboBox()
    spd_vals = [(700, "سريع (كل 0.7 ثانية)"), (1200, "عادي (كل 1.2 ثانية)"), (2500, "موفّر للبطارية (كل 2.5 ثانية)")]
    for _v, t_ in spd_vals:
        spd.addItem(t_)
    cur = int(cfg.get("screen_interval") or 1200)
    spd.setCurrentIndex(min(range(3), key=lambda i: abs(spd_vals[i][0] - cur)))

    def _spd(i):
        cfg["screen_interval"] = spd_vals[i][0]
        save_cfg(cfg)
        if getattr(self, "screen", None) is not None:
            self.screen.timer.setInterval(spd_vals[i][0])
    spd.currentIndexChanged.connect(_spd)
    bgc = QtWidgets.QComboBox()
    bg_vals = [("blend", "تلقائية: كأنها جزء من اللعبة"), (None, "صندوق بلون اللعبة"), (1.0, "سوداء معتمة"), (0.9, "سوداء شبه معتمة"),
               (0.7, "سوداء شفافة قليلاً")]
    for _v, t_ in bg_vals:
        bgc.addItem(t_)
    cur_a = float(cfg.get("screen_alpha", 0.9))
    bgc.setCurrentIndex(0 if cfg.get("screen_adapt") is None else 1 if cfg["screen_adapt"] is not False else
                        min(range(2, 5), key=lambda i: abs(bg_vals[i][0] - cur_a)))

    def _bg(i):
        cfg["screen_adapt"] = None if i == 0 else i == 1
        if i > 1:
            cfg["screen_alpha"] = bg_vals[i][0]
        save_cfg(cfg)
        if getattr(self, "screen", None) is not None:
            self.screen.overlay.adapt = i <= 1
            self.screen.overlay.blend = i == 0
            self.screen.overlay.alpha = float(cfg.get("screen_alpha", 0.9))
            self.screen.render()
    bgc.currentIndexChanged.connect(_bg)
    nfiles, nmem = screen_memory_stats()
    mem_lbl = "%d ترجمة محفوظة في %d لعبة" % (nmem, nfiles) if nmem else "لا توجد ترجمات محفوظة بعد"

    def _clear():
        if QtWidgets.QMessageBox.question(self, "ترجمة الشاشة", "حذف كل ترجمات الشاشة المحفوظة؟ "
                                          "ستُترجم النصوص من جديد عند ظهورها.") != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        import shutil
        for d in ("memory", "refine"):
            shutil.rmtree(os.path.join(SCREEN_DIR, d), ignore_errors=True)
        self.statusBar().showMessage("✔ حُذفت ترجمات الشاشة المحفوظة", 6000)
    self.screen_go_btn = button("ابدأ الآن…", "accentPill", lambda: self.screen_toggle())
    return rows_card([
        srow("ترجمة الشاشة",
             "لأي لعبة لا يدعم البرنامج محركها: يقرأ النص من نافذة اللعبة ويعرض العربية فوقه في طبقة شفافة "
             "تتبع النافذة. شغّل اللعبة بنافذة أو «ملء الشاشة بلا حدود».",
             self.screen_go_btn),
        srow("محرك القراءة", eng, eng_btn),
        srow("اختصار التشغيل والإيقاف", "يعمل وأنت داخل اللعبة. في Steam Deck يمكنك ربطه بزر خلفي من إعدادات "
             "التحكم في Steam", kw),
        srow("اختصار تصوير اللعبة", "يصوّر اللعبة وأنت داخلها، ثم ترفق الصورة بتقريرها بضغطة. في Steam Deck: Steam + R1",
             shot_key),
        srow("الاختصار العام", "يلتقط الاختصارين حتى لو كانت اللعبة في المقدمة", glob_cb),
        srow("زر يد التحكم", "View (Select) + R1 معاً يشغّل ويوقف ترجمة الشاشة", pad_cb),
        srow("سرعة القراءة", "الأسرع يُظهر الترجمة أبكر ويستهلك معالجاً أكثر", spd),
        srow("خلفية الترجمة", "الصندوق الذي يغطي النص الأصلي. التلقائية: جملة الحوار في صندوق داكن بخط أكبر، والقوائم بألوان اللعبة", bgc),
        srow("الترجمات المحفوظة", mem_lbl + " — تظهر فوراً بلا إنترنت في المرات القادمة",
             button("حذف", "pillBtn", _clear)),
    ])

def ue_live_off_ui(self, p):
    """اللعبة تتوقف مع إضافة الترجمة أثناء اللعب (UE4SS): نوقفها بضغطة، وتبقى «ترجمة الشاشة»."""
    try:
        ok = ue_live_disable(p, "manual")
    except OSError as ex:
        QtWidgets.QMessageBox.warning(self, "إيقاف الإضافة", friendly_error(ex))
        return
    if ok:
        self.toast("أُوقفت إضافة الترجمة أثناء اللعب", "شغّل اللعبة الآن، واضغط %s داخلها لترجمة الشاشة."
                   % screen_hotkey_text(), "ok")
        if self.game_path == p:
            self.open_game(p)

# ---------- مناطق ترجمة الشاشة: مربع الحوار فقط بدل النافذة كلها ----------
def screen_region_ui(self, p=None):
    """زر «📐 تحديد منطقة» أو ⌘⌥R / Ctrl+Alt+R: لقطة من نافذة اللعبة، تسحب عليها حتى 3 مناطق، وتُحفظ للعبة."""
    s = self.screen
    if s is None or not s.alive:
        self.screen_start(p)  # تبدأ ترجمة الشاشة أولاً (نحتاج نافذة اللعبة)، ثم تفتح النافذة
        if self.screen is not None:
            QtCore.QTimer.singleShot(1500, lambda: self.screen_region_ui(p))
        return
    try:
        if s.mac:
            w = window_by_id(s.win["id"]) or s.win
            img = s.mac_shot(w)[0]
        else:
            img = s._grab_qt()
    except Exception as e:  # noqa
        img = None
        screen_log("لقطة تحديد المنطقة: %s" % e)
    if img is None or img.isNull():
        QtWidgets.QMessageBox.warning(self, "تحديد منطقة", "تعذر تصوير نافذة اللعبة. تأكد أنها ظاهرة ثم حاول مرة أخرى.")
        return
    key = screen_mem_key(s.root, s.win)
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("📐 منطقة ترجمة الشاشة")
    d.resize(min(1100, max(700, img.width())), 640)
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("اسحب على مربع الحوار (والاسم أو الخيارات إن أردت): تُقرأ هذه المناطق فقط، أسرع وأدق.",
                      "muted", True))
    cv = RegionCanvas(img, s.regions, d)
    v.addWidget(cv, 1)
    row = QtWidgets.QHBoxLayout()
    res = {}
    sv = button("✔ حفظ", "white", lambda: (res.update(r=cv.regions), d.accept()))
    sv.setAccessibleName("regionSave")
    row.addWidget(sv)
    row.addWidget(button("مسح الكل", "pillBtn", cv.clear))
    full = button("النافذة كاملة", "pillBtn", lambda: (res.update(r=[]), d.accept()))
    full.setAccessibleName("regionFull")
    row.addWidget(full)
    row.addStretch(1)
    row.addWidget(button("إلغاء", "pillBtn", d.reject))
    v.addLayout(row)
    s.timer.stop()  # لا قراءة أثناء التحديد
    try:
        ok_ = d.exec() == QtWidgets.QDialog.DialogCode.Accepted and "r" in res
    finally:
        if s.alive:
            s.timer.start()
    if not ok_:
        return
    s.regions = screen_regions_set(key, res["r"])
    s.sig = None  # تُقرأ المناطق الجديدة فوراً
    s.overlay.flash("✔ تُقرأ %d منطقة فقط" % len(s.regions) if s.regions else "✔ تُقرأ النافذة كاملة", 3000)
    self.statusBar().showMessage("✔ حُفظت مناطق ترجمة الشاشة لهذه اللعبة" if s.regions else
                                 "✔ ترجمة الشاشة تقرأ النافذة كاملة", 6000)
