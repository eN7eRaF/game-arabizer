# @arabizer-part indent=0
# ================= رأس نافذة الدخول إلى المنصات =================
def web_login_head(args, view):
    """رأس نافذة الدخول بشكل البرنامج بدل شريط المتصفح: شعار المنصة، ومن يرى كلمة المرور، واسم الموقع المفتوح الآن.
    يعمل في عملية المتصفح المستقلة. args["head"]: ما ترسمه الواجهة (الاسم، الشعار، الأيقونات، المظهر)."""
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt
    hd = args["head"]
    c = qss(hd.get("theme"), hd.get("accent"))[0]
    fam = [f for p in [_plex_path(x) for x in UI_PLEX] if os.path.exists(p)
           for f in QtGui.QFontDatabase.applicationFontFamilies(QtGui.QFontDatabase.addApplicationFont(p))]
    host = QtWidgets.QWidget()
    host.setObjectName("loginHead")
    host.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    if fam:
        fo = QtWidgets.QApplication.font()
        fo.setFamilies(list(dict.fromkeys(fam)) + [fo.family()])
        QtWidgets.QApplication.setFont(fo)
    host.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    host.setStyleSheet("""
        QWidget#loginHead { background: %(panel2)s; }
        QLabel { color: %(muted)s; font-size: 13px; }
        QLabel#loginTitle { color: %(text)s; font-size: 16px; font-weight: 600; }
        QLabel#loginWhy { color: %(accent)s; }
        QFrame#loginSite { background: %(panel)s; }
        QToolButton { border: 1px solid transparent; border-radius: 8px; padding: 6px; }
        QToolButton:hover { background: %(panel3)s; }
        QToolButton:focus { border-color: %(muted)s; }
        QProgressBar { background: %(panel)s; border: none; max-height: 2px; min-height: 2px; }
        QProgressBar::chunk { background: %(accent)s; }""" % c)

    def pic(svg, color, size):
        pm = QtGui.QPixmap()
        pm.loadFromData(svg.replace("{c}", color).replace("{s}", str(size * 2)).encode("utf-8"), "SVG")
        pm.setDevicePixelRatio(2.0)
        return pm

    def text(t, name=None):
        lb = QtWidgets.QLabel("\u200f" + t)
        lb.setObjectName(name or "")
        lb.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        lb.setWordWrap(True)
        return lb
    v = QtWidgets.QVBoxLayout(host)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    top = QtWidgets.QHBoxLayout()
    top.setContentsMargins(20, 12, 20, 12)
    top.setSpacing(12)
    logo = QtWidgets.QLabel()
    logo.setPixmap(pic(hd["logo"], c["text"], 26))
    top.addWidget(logo)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(2)
    tv.addWidget(text("الدخول إلى " + hd["name"], "loginTitle"))
    if hd.get("why"):
        tv.addWidget(text(hd["why"], "loginWhy"))
    tv.addWidget(text("كلمة المرور تكتبها في صفحة %s نفسها. البرنامج لا يراها ولا يحفظها." % hd["name"]))
    top.addLayout(tv, 1)
    v.addLayout(top)
    site = QtWidgets.QFrame()
    site.setObjectName("loginSite")
    sh = QtWidgets.QHBoxLayout(site)
    sh.setContentsMargins(20, 4, 14, 4)
    sh.setSpacing(8)
    lock, addr = QtWidgets.QLabel(), QtWidgets.QLabel("")
    addr.setObjectName("loginHost")
    addr.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lock.setPixmap(pic(hd["icons"]["lock"], c["ok"], 14))
    sh.addWidget(lock)
    sh.addWidget(addr)
    sh.addStretch(1)
    for ic, tip, fn in (("refresh", "أعد تحميل الصفحة", view.reload), ("back", "رجوع", view.back)):
        b = QtWidgets.QToolButton()
        b.setIcon(QtGui.QIcon(pic(hd["icons"][ic], c["muted"], 16)))
        b.setIconSize(QtCore.QSize(16, 16))
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.clicked.connect(lambda *_, f=fn: f())
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        sh.addWidget(b)
    v.addWidget(site)
    bar = QtWidgets.QProgressBar()
    bar.setTextVisible(False)
    v.addWidget(bar)

    def where(u):
        safe = u.scheme() == "https"
        lock.setVisible(safe)
        addr.setText("\u200e" + (u.host() or ""))
        addr.setStyleSheet("color: %s;" % c["ok" if safe else "warn"])

    def progress(n):
        bar.setValue(n if n < 100 else 0)
    view.urlChanged.connect(where)
    view.loadProgress.connect(progress)
    where(QtCore.QUrl(args.get("url") or ""))
    return host


def web_forget_sites(db, sites):
    """الدخول بحساب آخر: يحذف كوكيز هذه المواقع وحدها قبل أن يفتح المتصفح ملفها، وإلا دخل الموقع بالحساب الذي يتذكره.
    (من واجهة المتصفح لا تُعرف الكوكيز المحفوظة قبل فتح الموقع: loadAllCookies لا يعيدها.)"""
    if not sites or not os.path.isfile(db):
        return
    import contextlib
    import sqlite3
    try:
        with contextlib.closing(sqlite3.connect(db, timeout=5)) as c, c:
            for d in sites:
                c.execute("DELETE FROM cookies WHERE host_key IN (?, ?) OR host_key LIKE ?", (d, "." + d, "%." + d))
    except sqlite3.Error as ex:
        _diag("forget sites: %r" % ex)
