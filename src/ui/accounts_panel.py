# @arabizer-part indent=4
class AccountsPanel(GlassFilters):
    """لوحة زر الحسابات: سطر لكل منصة مرتبطة (صاحبها وعدد ألعابه وحال الاتصال)، ومفتاح لبطاقتها بجانب المكتبة."""
    GLASS = False
    STATE = {"ok": "متصل", "net": "لا اتصال", "": "جارٍ التحقق"}

    def __init__(self, host, anchor, main):
        QtWidgets.QFrame.__init__(self, host)
        self.setObjectName("glassPanel")
        self.host, self.anchor, self.main, self.bg = host, anchor, main, None
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(12, 14, 12, 12)
        v.setSpacing(4)
        top = QtWidgets.QHBoxLayout()
        top.setContentsMargins(8, 0, 4, 6)
        top.addWidget(label("الحسابات", "glassTitle"))
        top.addStretch(1)
        self.cap = label("البطاقة", "acctSub")
        self.cap.setToolTip("أظهر بطاقة الحساب بجانب المكتبة")
        top.addWidget(self.cap)
        v.addLayout(top)
        self.rows = {k: self.row(k, v) for k in main.platform_linked()}
        ln = QtWidgets.QFrame()
        ln.setObjectName("hline")
        ln.setFixedHeight(1)
        v.addSpacing(6)
        v.addWidget(ln)
        v.addSpacing(4)
        end = QtWidgets.QHBoxLayout()
        end.setSpacing(8)
        self.again = button(" حدّث القوائم", "viewOpt", main.owned_refresh)
        self.again.setIcon(make_icon("refresh", colors["muted"], 16))
        self.add_ = button(" أضف حساباً", "viewOpt", lambda: (self.close_panel(), main.show_settings("platforms")))
        self.add_.setIcon(make_icon("plus", colors["muted"], 16))
        for b in (self.again, self.add_):
            end.addWidget(b, 1)
        v.addLayout(end)
        self.setFixedWidth(400)
        self.sync()
        self.pop(next(iter(self.rows.values())).open_)

    def row(self, kind, v):
        """سطر حساب: يُضغط لقائمته، وبجانبه «ادخل من جديد» إن انتهت جلسته، ومفتاح البطاقة."""
        m, name = self.main, STORE_NAMES[kind]
        r = QtWidgets.QWidget()
        r.setObjectName("scrollBody")
        h = QtWidgets.QHBoxLayout(r)
        h.setContentsMargins(0, 0, 4, 0)
        h.setSpacing(8)
        r.open_ = button("", "acctRow", lambda: m.account_menu_open(kind), None)
        r.open_.setMinimumHeight(56)
        b = QtWidgets.QHBoxLayout(r.open_)
        b.setContentsMargins(10, 6, 10, 6)
        b.setSpacing(12)
        logo = QtWidgets.QLabel()
        logo.setPixmap(brand_icon(kind, colors["text"], 20).pixmap(20, 20))
        b.addWidget(logo)
        t = QtWidgets.QVBoxLayout()
        t.setSpacing(1)
        r.sub = ElideLabel("", "acctSub")
        r.sub.setTextFormat(Qt.TextFormat.PlainText)
        r.sub.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        t.addWidget(ar_label(name, "acctName"))
        t.addWidget(r.sub)
        b.addLayout(t, 1)
        r.state = label("", "acctSub")
        b.addWidget(r.state)
        for x in r.open_.findChildren(QtWidgets.QLabel):
            x.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        h.addWidget(r.open_, 1)
        r.enter = button("ادخل من جديد", "accent", lambda: (self.close_panel(), m.store_link_dialog(kind)))
        h.addWidget(r.enter)
        r.show_ = Switch()
        r.show_.setAccessibleName("بطاقة %s بجانب المكتبة" % name)
        r.show_.setToolTip("أظهر بطاقة %s بجانب المكتبة" % name)
        r.show_.clicked.connect(lambda on: m.platform_card_hide(kind, not on))
        h.addWidget(r.show_)
        v.addWidget(r)
        return r

    def sync(self):
        """ما تغيّر واللوحة مفتوحة: حال الاتصال، والأعداد، واتساع الصفحة للبطاقات."""
        m = self.main
        try:
            if list(self.rows) != m.platform_linked():  # دخل حساب أو خرج
                return self.close_panel()
            hide, fit = cards_hidden(cfg, list(m.platform_cards)), m.platform_cards_fit()
            self.cap.setVisible(fit)
            self.again.setEnabled(not getattr(m, "_stores_loading", False))
            for k, r in self.rows.items():
                key, (name, n) = m.account_key(k), m.account_line(k)
                games = ar_n(n, "لعبة واحدة", "لعبتان", "ألعاب", "لعبة") if n else ""
                r.sub.setText("\u200f" + "، ".join(x for x in ("\u2068%s\u2069" % name if name else "", games) if x))
                r.sub.setVisible(bool(name or games))
                r.state.setText(self.STATE.get(key, ""))
                r.state.setVisible(key != "bad")
                r.enter.setVisible(key == "bad")
                r.show_.setVisible(fit)
                r.show_.setChecked(k not in hide)
                r.open_.setAccessibleName("%s، %s" % (STORE_NAMES[k], "انتهت الجلسة" if key == "bad" else self.STATE.get(key, "")))
            self.layout().activate()
            self.adjustSize()
            self.place()
        except RuntimeError:  # أُغلقت
            pass
