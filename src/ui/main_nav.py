# @arabizer-part indent=8
# ================= التنقل والسمات =================
def go(self, i):
    if self.pages.currentIndex() == 1 and i != 1 and self.dirty:
        self.ask_save()
    if i == 0 and time.time() - getattr(self, "_last_track", 0) > 30:
        self._last_track = time.time()
        self.track_moved_games()
        self.gamehub_auto_sync()
    if i != 4 and getattr(self, "game_stage", None) is not None:
        try:
            self.game_stage.stop_video()
        except RuntimeError:
            pass
    changed = self.pages.currentIndex() != i
    self.pages.setCurrentIndex(i)
    if changed:
        self.fade_in(self.pages.currentWidget())
    self._nav_sync = True
    try:
        self.navs[self.nav_page.index(i) if i in self.nav_page else 0].setChecked(True)
    finally:
        self._nav_sync = False
    if i == 5:
        self.ops_refresh()
    if i == 6 and changed:
        self.stores_shown()
    if i == 0:
        self.refresh_library()

def fade_in(self, w, ms=220, slide=True):
    """انتقال الصفحات مثل GameHub: ظهور تدريجي سريع (وانزلاق خفيف للأعلى إن slide)."""
    if w is None:
        return
    try:
        fx = QtWidgets.QGraphicsOpacityEffect(w)
        fx.setOpacity(0.0)
        w.setGraphicsEffect(fx)
        an = QtCore.QPropertyAnimation(fx, b"opacity", w)
        an.setDuration(ms)
        an.setStartValue(0.0)
        an.setEndValue(1.0)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
        try:  # انزلاق خفيف للأعلى مع الظهور
            if not slide:
                raise RuntimeError
            p0 = w.pos()
            sl = QtCore.QPropertyAnimation(w, b"pos", w)
            sl.setDuration(ms + 80)
            sl.setStartValue(QtCore.QPoint(p0.x(), p0.y() + 16))
            sl.setEndValue(p0)
            sl.setEasingCurve(QtCore.QEasingCurve.Type.OutCubic)
            sl.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
        except RuntimeError:
            pass

        def done(w=w):
            try:
                w.setGraphicsEffect(None)  # نزيل التأثير بعد الحركة: لا يبطئ الفيديو والتمرير
            except RuntimeError:
                pass
        an.finished.connect(done)
        an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
    except RuntimeError:
        pass

def on_page_changed(self, i):
    prev = getattr(self, "_cur_page", 0)
    gl = getattr(self, "_glass", None)  # لوحة الفلاتر تخص الصفحة التي فُتحت فيها
    if gl is not None:
        try:
            gl.close_panel()
        except RuntimeError:
            pass
        self._glass = None
    if prev != i and i == 3:  # الإعدادات تفتح على «عام» (كانت على آخر قسم زرته، مثل «الإبلاغ عن مشكلة»)
        f_ = getattr(self, "set_secs", {}).get("general")  # show_settings(قسم) يختار قسمه بعد هذا
        if f_:
            try:
                f_()
                for sa_ in self.pages.widget(3).findChildren(QtWidgets.QScrollArea):
                    sa_.verticalScrollBar().setValue(0)  # من أعلى القسم (كان يبقى حيث تركته آخر مرة)
            except RuntimeError:
                pass
    if prev != i:
        if i in (4, 3):  # صفحة لعبة أو الإعدادات: نتذكر من أين جئنا
            if not self.page_hist or self.page_hist[-1] != prev:
                self.page_hist.append(prev)
            self.page_hist = self.page_hist[-10:]
        elif i in self.nav_page and i != 4:
            self.page_hist = []
    self._cur_page = i
    back = i == 4
    b = self.logo_btn
    b.setProperty("back", "true" if back else "false")
    if back:
        b.setText("")
        b.setIcon(make_icon("back", colors.get("text", "#E8EAF0"), 22))
        b.setToolTip("رجوع")
    else:
        b.setIcon(QtGui.QIcon())
        b.setText("ع")
        b.setToolTip("معرّب الألعاب — المكتبة")
    repolish(b)
    # الإعدادات لها قائمتها الجانبية الخاصة بزر «رجوع» (مثل GameHub)
    self.side_wrap.setVisible(i != 3 and not BIGMODE["on"])
    self.big_sync(i)

def open_spot(self):
    if getattr(self, "spot", None) is None:
        self.spot = SearchOverlay(self)
    if self.spot.isVisible():
        self.spot.close_()
    else:
        self.spot.open()

def resizeEvent(self, ev):
    super().resizeEvent(ev)
    sp = getattr(self, "spot", None)
    if sp is not None and sp.isVisible():
        sp.setGeometry(self.centralWidget().rect())
    if getattr(self, "_toasts", None):
        QtCore.QTimer.singleShot(0, self._toast_layout)
    ob = getattr(self, "_onb", None)
    if ob is not None:
        try:
            ob.setGeometry(self.centralWidget().rect())
        except RuntimeError:
            self._onb = None

def go_back(self):
    target = self.page_hist.pop() if self.page_hist else 0
    if target in (3, 4):
        target = 0
    self.go(target)

def logo_clicked(self):
    if self.pages.currentIndex() == 4:
        self.go_back()
    else:
        self.go(0)

def set_accent(self, k):
    nonlocal colors
    cfg["accent"] = k
    save_cfg(cfg)
    colors, sh = qss(cfg["theme"], cfg.get("accent"))
    theme_palette(colors)
    app.setStyleSheet(big_sheet(sh))
    for k_, b_ in getattr(self, "accent_btns", {}).items():
        try:
            b_.setChecked(k_ == k)
        except RuntimeError:
            pass
    self.model.refresh()
    self.refresh_library()

def toggle_theme(self):
    nonlocal colors
    cfg["theme"] = "light" if cfg.get("theme") == "dark" else "dark"
    save_cfg(cfg)
    colors, sh = qss(cfg["theme"], cfg.get("accent"))
    theme_palette(colors)
    app.setStyleSheet(big_sheet(sh))
    self.model.refresh()

def focus_search(self):
    self.go(1)
    self.search.setFocus()
    self.search.selectAll()

def toggle_log(self):
    vis = not self.logw.isVisible()
    self.logw.setVisible(vis)
    self.log_toggle.setText("إخفاء التفاصيل ▴" if vis else "عرض التفاصيل ▾")

# ================= السحب والإفلات =================
def dragEnterEvent(self, e):
    if e.mimeData().hasUrls():
        e.acceptProposedAction()
        self.drop.setProperty("hover", "true")
        repolish(self.drop)

def dragLeaveEvent(self, e):
    self.drop.setProperty("hover", "false")
    repolish(self.drop)

def dropEvent(self, e):
    self.drop.setProperty("hover", "false")
    repolish(self.drop)
    urls = e.mimeData().urls()
    if urls:
        p = urls[0].toLocalFile()
        gp = getattr(self, "game_path", None)
        if self.pages.currentIndex() == 4 and gp and (
                (os.path.isfile(p) and p.lower().endswith(PATCH_EXTS)
                 and not os.path.abspath(p).startswith(os.path.abspath(gp) + os.sep)) or  # ملف تشغيل اللعبة نفسها ليس باتش
                (os.path.isdir(p) and os.path.abspath(p) != os.path.abspath(gp))):
            self.install_patch_ui(gp, p)  # ملف مضغوط أو مجلد مفكوك على صفحة لعبة = باتش لها
            return
        if os.path.isfile(p):
            p = os.path.dirname(p)
        self.go(0)
        self.start_job(p)

