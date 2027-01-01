# @arabizer-part indent=8
# ================= شكل عرض المكتبة: زره، وتبديله، والبقاء في المكان نفسه =================
def build_lib_view_btn(self):
    self.lib_view_btn = button("", "pillIcon", self.lib_view_open)
    for i, k in enumerate(LIB_VIEWS):
        QtGui.QShortcut(QtGui.QKeySequence("Ctrl+%d" % (i + 1)), self).activated.connect(
            lambda k=k: self.pages.currentIndex() == 0 and not BIGMODE["on"] and self.lib_view_set(k))
    self.lib_view_btn_sync()
    return self.lib_view_btn


def lib_view_now(self):
    return lib_view_get(cfg, BIGMODE["on"])


def lib_view_btn_sync(self):
    """أيقونة الزر هي الشكل الحالي."""
    x = LIB_VIEWS[self.lib_view_now()[0]]
    b = self.lib_view_btn
    b.setIcon(make_icon(x["icon"], colors["text"], 20))
    b.setIconSize(QtCore.QSize(20, 20))
    b.setToolTip("شكل العرض وحجمه: %s" % x["name"])
    b.setAccessibleName("شكل العرض: %s" % x["name"])
    b.setVisible(not BIGMODE["on"])


def lib_view_open(self):
    old = getattr(self, "_glass", None)
    self._glass = None
    if old is not None:
        try:
            same = old.isVisible() and old.anchor is self.lib_view_btn
            old.close_panel()
            if same:  # ضغطة ثانية على الزر تغلقها
                return
        except RuntimeError:
            pass
    self._glass = LibViewPanel(self.centralWidget(), self.lib_view_btn, self)


def lib_view_set(self, view=None, size=None):
    """يبدّل الشكل أو حجمه فوراً، والألعاب التي أمام اللاعب تبقى أمامه."""
    if lib_view_put(cfg, view, size):
        save_cfg(cfg)
        bar = self.lib_scroll.verticalScrollBar()
        spot, at = getattr(self, "_lib_spot", (None, -1))
        if at != bar.value():  # تحرّكت الصفحة بعد آخر تبديل. وإلا فاللعبة نفسها: لا ينزلق المكان مع تبديل بعد تبديل
            spot = self.lib_spot()
        self.lib_view_apply()
        self.lib_spot_back(spot)
        self._lib_spot = spot, bar.value()
    gl = getattr(self, "_glass", None)
    if isinstance(gl, LibViewPanel):
        try:
            gl.sync()
        except RuntimeError:  # أُغلقت
            self._glass = None


def lib_view_apply(self):
    """الشكل المحفوظ على كل أقسام المكتبة، بلا إعادة بنائها."""
    v = self.lib_view_now()
    for s in self.sections:
        s.set_view(*v)
    self.sections_box.setSpacing(12 if v[0] == "list" else 26)  # العناوين قريبة من سطورها
    self.lib_head.sync()
    self.lib_view_btn_sync()


def lib_spot(self):
    """(اللعبة، بُعدها عن أعلى الشاشة): التي عليها التحديد إن كانت ظاهرة، وإلا أول لعبة كاملة. None: أول المكتبة ظاهر."""
    top, h = self.lib_scroll.verticalScrollBar().value(), self.lib_scroll.viewport().height()
    body = self.lib_scroll.widget()
    first = None
    for g in self.grids:
        if first is None and g.mapTo(body, QtCore.QPoint(0, 0)).y() >= top:
            return None
        first = first or g
        y0 = g.mapTo(body, QtCore.QPoint(0, 0)).y() - top
        cells = [(y0 + g.visualRect(g.model().index(i, 0)).y(), i) for i in range(g.count())]
        seen = [(y, i) for y, i in cells if 0 <= y < h]
        if not seen:
            continue
        y, i = next((x for x in seen if x[1] == g.currentRow() and g.is_current(g.currentIndex())), min(seen))
        return g.cards[i].key, y
    return None


def lib_spot_back(self, spot):
    body, bar = self.lib_scroll.widget(), self.lib_scroll.verticalScrollBar()
    for x in [s.layout() for s in self.sections] + [self.sections_box]:  # طول كل قسم أولاً ثم طول الصفحة
        x.activate()
    h = self.lib_scroll.viewport().height()  # طول الصفحة ومدى التمرير الآن، لا بعد أول رسمة: وإلا قفزت الصفحة أمام اللاعب
    body.resize(body.width(), max(h, self.sections_box.totalMinimumSize().height()))
    bar.setRange(0, body.height() - h)
    card = self.lib_cards.get(spot[0]) if spot else None
    if card is None:
        return
    g = card.grid
    y = g.mapTo(body, QtCore.QPoint(0, 0)).y() + g.visualRect(g.model().index(g.rows[card.key], 0)).y()
    bar.setValue(y - spot[1])
