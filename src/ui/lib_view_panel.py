# @arabizer-part indent=4
class LibViewPanel(GlassFilters):
    """لوحة «شكل العرض» في المكتبة: الأشكال، ثم حجم الشكل المختار. كل اختيار يظهر في الصفحة فوراً واللوحة مفتوحة."""
    GLASS = False

    def __init__(self, host, anchor, main):
        QtWidgets.QFrame.__init__(self, host)
        self.setObjectName("glassPanel")
        self.host, self.anchor, self.main, self.bg = host, anchor, main, None
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(12, 14, 12, 16)
        v.setSpacing(2)
        t = label("شكل العرض", "glassTitle")
        t.setContentsMargins(8, 0, 8, 6)
        v.addWidget(t)
        self.opts = {}
        for i, (k, x) in enumerate(LIB_VIEWS.items()):
            b = QtWidgets.QPushButton("  " + x["name"])
            b.setObjectName("viewOpt")
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setIcon(make_icon(x["icon"], colors["text"], 20))
            b.setIconSize(QtCore.QSize(20, 20))
            b.setToolTip(lib_view_keys(i))
            b.toggled.connect(lambda on, k=k: on and self.main.lib_view_set(k))  # لا clicked: الأسهم وVoiceOver تختار بلا ضغطة
            v.addWidget(b)
            self.opts[k] = b
        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(8, 12, 8, 0)
        row.setSpacing(12)
        row.addWidget(label("الحجم", "glassH"))
        self.size_ = QtWidgets.QSlider(Qt.Orientation.Horizontal)
        self.size_.setObjectName("sizeSlider")
        self.size_.setPageStep(1)
        self.size_.setAccessibleName("حجم البطاقات")
        self.size_.valueChanged.connect(lambda n: self.main.lib_view_set(size=n))
        row.addWidget(self.size_, 1)
        v.addLayout(row)
        self.sync()
        self.setFixedWidth(260)
        self.adjustSize()
        self.place()
        QtWidgets.QApplication.instance().installEventFilter(self)
        self.show()
        self.raise_()
        self.opts[self.main.lib_view_now()[0]].setFocus(Qt.FocusReason.PopupFocusReason)

    def sync(self):
        """ما اختير الآن، من اللوحة أو من لوحة المفاتيح."""
        view, size = self.main.lib_view_now()
        for w in list(self.opts.values()) + [self.size_]:
            w.blockSignals(True)
        self.opts[view].setChecked(True)
        self.size_.setRange(0, len(LIB_VIEWS[view]["sizes"]) - 1)
        self.size_.setValue(size)
        for w in list(self.opts.values()) + [self.size_]:
            w.blockSignals(False)

    def close_panel(self):
        back = self.isAncestorOf(QtWidgets.QApplication.focusWidget() or self.anchor)
        super().close_panel()
        if back:
            self.anchor.setFocus()


def lib_view_keys(i):
    return QtGui.QKeySequence("Ctrl+%d" % (i + 1)).toString(QtGui.QKeySequence.SequenceFormat.NativeText)
