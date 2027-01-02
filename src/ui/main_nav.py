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
        self.navs[self.nav_page.index(0 if i == 8 and self.shop_from_lib else nav_section_page(i))].setChecked(True)
    finally:
        self._nav_sync = False
    if i in (5, PAGE_DOWNLOADS):
        self.ops_refresh()
    if i == 7:
        self.shop_shown()
    if i == PAGE_FREE:
        self.free_load()
    if i == 0:
        self.refresh_library()
        self.stores_scan()

def nav_open(self, pg):
    """ضغطة على قسم في الشريط. «الترجمة» وأنت في أحد تبويباتها، أو أي قسم وأنت في صفحته، لا تفعل شيئاً."""
    cur = self.pages.currentIndex()
    if cur == pg or (pg == 5 and nav_section_page(cur) == 5):
        return
    self.go(pg)

def build_tr_tabs(self):
    """شريط تبويبات قسم «الترجمة»: الجاري والانتظار، مراجعة الترجمة، المسرد. الصفحات الثلاث تبقى صفحات
    مستقلة في `pages` (بأرقامها)، وهذا الشريط يظهر فوقها ويبدّل بينها."""
    class TrTabs(QtWidgets.QFrame):
        def resizeEvent(self, ev):  # هوامش الصفحات نفسها: 48 في النافذة العريضة و28 في الضيقة
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            h.setContentsMargins(m, DS_SPACE[5], m, 0)
    f = TrTabs()
    f.setObjectName("trTabs")
    h = QtWidgets.QHBoxLayout(f)
    self.tr_seg = segment([(pg, t) for pg, t in TR_TABS], lambda pg: self.pages.currentIndex() != pg and self.go(pg))
    h.addWidget(self.tr_seg)
    h.addStretch(1)
    return f

def tr_tabs_sync(self, i):
    on = nav_section_page(i) == 5
    self.tr_tabs.setVisible(on)
    if on and i in self.tr_seg.btns:
        self.tr_seg.btns[i].setChecked(True)

def build_shop_switch(self):
    """شريط قسم «المتاجر»: يظهر فوق صفحة المتجر ويبدّل بين المتاجر بلا صفحة وسيطة."""
    class ShopSwitch(QtWidgets.QFrame):
        def resizeEvent(self, ev):  # هوامش الصفحات نفسها
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            h.setContentsMargins(m, DS_SPACE[5], m, 0)
    f = ShopSwitch()
    h = QtWidgets.QHBoxLayout(f)
    self.shop_seg = segment([("free", "مجانية الآن")] + [(k, STORE_NAMES[k]) for k in SHOP_KINDS], self.shop_switch_to)
    h.addWidget(self.shop_seg)
    h.addStretch(1)
    return f

def shop_switch_to(self, k):
    """ضغطة على متجر: يُفتح مباشرة. وعلى المتجر المفتوح نفسه: ترجع من الشبكة إلى واجهته."""
    if k == "free":
        self.go(PAGE_FREE)
    elif self.pages.currentIndex() == 7 and k == self.shop:
        self.shop_to_front()
    else:
        self.open_shop(k)

def shop_switch_sync(self, i=None):
    if getattr(self, "shop_seg", None) is None:
        return
    i = self.pages.currentIndex() if i is None else i
    self.shop_bar_top.setVisible(i in (7, PAGE_FREE))
    self.shop_seg.btns["f95"].setVisible(bool(store_account("f95")))  # متجره لا يُقرأ بلا حساب
    if i not in (7, PAGE_FREE):  # يُنادى أيضاً وصفحات البرنامج تُبنى، قبل أن يوجد متجر مختار
        return
    k = self.shop if i == 7 else "free"
    self.shop_seg.last = k  # تبديل من البرنامج لا ضغطة: لا يفتح شيئاً
    self.shop_seg.btns[k].setChecked(True)

def fade_in(self, w, ms=None, slide=True):
    """انتقال الصفحات: ظهور تدريجي (وانزلاق خفيف للأعلى إن slide). تبدأ الحركة بعد أن تجهز الصفحة: لو بدأ عدّها
    قبله لانتهى وقتها أثناء التجهيز على جهاز بطيء (ستيم دك) فتظهر الصفحة فجأة."""
    if w is None:
        return
    ms = ms or DS_MOTION["page"]
    try:
        old = getattr(w, "_slide_an", None)  # حركة سابقة لم تنته: نعيد الصفحة لمكانها أولاً
        if old is not None:
            old.setCurrentTime(old.duration())
            w._slide_an = None
        fx = QtWidgets.QGraphicsOpacityEffect(w)
        fx.setOpacity(0.0)
        w.setGraphicsEffect(fx)
    except RuntimeError:
        return

    def done():
        try:
            if w.graphicsEffect() is fx:
                w.setGraphicsEffect(None)  # نزيل التأثير بعد الحركة: لا يبطئ الفيديو والتمرير
        except RuntimeError:
            pass

    def start():
        try:
            if w.graphicsEffect() is not fx:
                return  # انتقال أحدث أخذ مكانه
            an = QtCore.QPropertyAnimation(fx, b"opacity", fx)
            an.setDuration(ms)
            an.setStartValue(0.0)
            an.setEndValue(1.0)
            an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuint)
            an.finished.connect(done)
            if slide:
                p0 = w.pos()
                sl = w._slide_an = QtCore.QPropertyAnimation(w, b"pos", w)
                sl.setDuration(ms)
                sl.setStartValue(QtCore.QPoint(p0.x(), p0.y() + DS_PAGE_RISE))
                sl.setEndValue(p0)
                sl.setEasingCurve(QtCore.QEasingCurve.Type.OutQuint)
                sl.start()
            an.start()
        except RuntimeError:
            pass
    QtCore.QTimer.singleShot(0, start)

def on_page_changed(self, i):
    prev = getattr(self, "_cur_page", 0)
    gl = getattr(self, "_glass", None)  # لوحة الفلاتر تخص الصفحة التي فُتحت فيها
    if gl is not None:
        try:
            gl.close_panel()
        except RuntimeError:
            pass
        self._glass = None
    if prev != i and i == 3:  # الإعدادات تفتح على «الترجمة» من أعلاها (كانت على آخر قسم زرته)
        f_ = getattr(self, "set_secs", {}).get("translate")  # show_settings(قسم) يختار قسمه بعد هذا
        if f_:
            try:
                f_()
                for sa_ in self.pages.widget(3).findChildren(QtWidgets.QScrollArea):
                    sa_.verticalScrollBar().setValue(0)
            except RuntimeError:
                pass
    self.big_col.update()  # خلفية صف الأغلفة تخص صفحة المكتبة وحدها
    pad = getattr(self, "pad", None)
    if pad is not None:
        pad.hints()
    if prev != i:
        if i in (4, 3, 8):  # صفحة لعبة أو الإعدادات: نتذكر من أين جئنا
            if prev != PAGE_GAME_SETTINGS and (not self.page_hist or self.page_hist[-1] != prev):
                self.page_hist.append(prev)
            self.page_hist = self.page_hist[-10:]
        elif i in self.nav_page or i in NAV_GROUP:
            self.page_hist = []
    self._cur_page = i
    self.tr_tabs_sync(i)
    self.shop_switch_sync(i)
    if i == 4 and getattr(self, "game_path", None) and \
            getattr(self, "_gl_built", None) not in (None, self.game_layout_kind()):
        QtCore.QTimer.singleShot(0, lambda: self.open_game(self.game_path))  # تغيّر شكل صفحة اللعبة من الإعدادات
    if i == 8 and self.shop_gl not in (None, self.game_layout_kind()) and self.shop_g and \
            self.shop_g["key"] == self.shop_game:
        QtCore.QTimer.singleShot(0, lambda: self.shop_game_render(self.shop_g))
    self.side_wrap.setVisible(not BIGMODE["on"])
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
    if self.pages.currentIndex() == 8 and self.shop_from_lib:  # لعبة تتنزّل فُتحت من المكتبة
        self.go(0)
        return
    if self.pages.currentIndex() == 7 and self.shop_to_front():  # «عرض الكل» أو بحث ← واجهة المتجر
        return
    if self.pages.currentIndex() == 8:  # صفحة اللعبة في المتجر ← المتجر
        self.go(7)
        return
    target = self.page_hist.pop() if self.page_hist else 0
    if target in (3, 4):
        target = 0
    self.go(target)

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
    self.icons_sync()

def icons_sync(self):
    """أيقونات الشريط والأزرار الملوّنة بلون المظهر الحالي (كانت فاتحة على أبيض في المظهر الفاتح)."""
    for b in self.navs:
        b.setIcon(make_icon(b.icon_name, colors["text"], 26))
    self.screen_btn_sync()
    self.main_btn.setIcon(make_icon("plus", colors["bg"], 20))
    self.lib_view_btn_sync()
    self.lib_recent.icons()
    self.ops_pause_btn.setIcon(make_icon("pause", colors["text"], 18))
    self.ops_sig = self.dl_sig = None  # رموز صفوف «الترجمة» و«التنزيلات» تُرسم من جديد
    self.acct_icons_sync()
    self.store_settings_load()  # نقاط الحالة بلون المظهر

def focus_search(self):
    self.go(1)
    self.search.setFocus()
    self.search.selectAll()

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

