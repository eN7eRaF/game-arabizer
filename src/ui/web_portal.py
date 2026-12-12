# @arabizer-part indent=4
# ================= نافذة المواقع الرسمية: تسجيل الدخول للمنصات ومتجر F95zone =================
# متصفح مدمج (QtWebEngine من PySide6-Addons) بملف تعريف دائم خاص بالبرنامج: تكتب اسمك وكلمة المرور في صفحة
# المنصة نفسها (ومعها التحقق بخطوتين، Steam Guard بالباركود، الكابتشا…)، والبرنامج يأخذ جلسة الدخول فقط.
WEB_LOGIN = {
    "steam": ("https://steamcommunity.com/login/home/?goto=%2Fmy%2F", "Steam — سجّل دخولك أو امسح الباركود بتطبيق Steam"),
    "epic": (EPIC_LOGIN_URL, "Epic Games — تسجيل الدخول"),
    "gog": (GOG_LOGIN_URL, "GOG — تسجيل الدخول"),
    "itch": ("https://itch.io/login", "itch.io — تسجيل الدخول"),
    "f95": ("https://f95zone.to/login/", "F95zone — تسجيل الدخول"),
}
F95_STORE = "https://f95zone.to/sam/latest_alpha/"


def web_engine():
    """(QtWebEngineWidgets, QtWebEngineCore) أو None إن لم تكن الإضافة مثبتة أو تعذّر تحميلها (السبب في web_engine.err)."""
    try:
        from PySide6 import QtWebEngineCore, QtWebEngineWidgets
        web_engine.err = None
        return QtWebEngineWidgets, QtWebEngineCore
    except Exception as ex:  # noqa
        web_engine.err = "%s: %s" % (type(ex).__name__, ex)
        return None


def web_engine_installed():
    """الإضافة مثبتة (حتى لو تعذّر تحميلها) — حتى لا نطلب تثبيتها مرة بعد مرة."""
    import importlib.util
    try:
        return importlib.util.find_spec("PySide6.QtWebEngineWidgets") is not None
    except Exception:  # noqa
        return False


def web_profile():
    """ملف تعريف واحد دائم للبرنامج (كوكيز المواقع تبقى بين المرات: لا تسجّل الدخول كل مرة)."""
    app = QtWidgets.QApplication.instance()
    prof = getattr(app, "_arabizer_web_profile", None)
    if prof is not None:
        return prof
    _W, C = web_engine()
    prof = C.QWebEngineProfile("arabizer", app)
    base = os.path.join(CACHE_DIR, "web")
    os.makedirs(base, exist_ok=True)
    prof.setPersistentStoragePath(os.path.join(base, "storage"))
    prof.setCachePath(os.path.join(base, "cache"))
    try:
        prof.setPersistentCookiesPolicy(C.QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
    except Exception:  # noqa
        pass
    prof.setHttpUserAgent(BROWSER_UA)
    prof._cookies = {}

    def added(c):
        try:
            def _s(x):
                return x if isinstance(x, str) else bytes(x.data()).decode("utf-8", "replace")
            prof._cookies[(_s(c.domain()).lstrip("."), _s(c.name()))] = _s(c.value())
        except Exception:  # noqa
            pass
        for cb in list(getattr(prof, "_cookie_cbs", [])):
            try:
                cb()
            except Exception:  # noqa
                pass
    prof._cookie_cbs = []
    prof.cookieStore().cookieAdded.connect(added)
    prof.cookieStore().loadAllCookies()
    app._arabizer_web_profile = prof
    return prof


def web_cookie(prof, host, name):
    for (dom, n), v in prof._cookies.items():
        if n == name and (host == dom or host.endswith("." + dom) or dom.endswith(host)):
            return v
    return None


def web_cookies_for(prof, host, prefix=""):
    out = {}
    for (dom, n), v in prof._cookies.items():
        if (host == dom or host.endswith("." + dom) or dom.endswith(host)) and n.startswith(prefix):
            out[n] = v
    return out


class WebPortal(QtWidgets.QDialog):
    """نافذة متصفح بسيطة: رجوع/تقدّم/تحديث وعنوان الصفحة. on_url / on_load / on_cookie تُستدعى للتحقق من الدخول."""

    def __init__(self, parent, title, url, home=None, size=(1100, 780)):
        super().__init__(parent)
        W, C = web_engine()
        self.setWindowTitle(title)
        self.resize(*size)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.home = home or url
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        bar = QtWidgets.QFrame()
        bar.setObjectName("webBar")
        h = QtWidgets.QHBoxLayout(bar)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(6)
        self.prof = web_profile()
        self.page_ = C.QWebEnginePage(self.prof, self)
        portal = self

        class View(W.QWebEngineView):
            def createWindow(self, _t):  # الروابط التي تفتح نافذة جديدة (Mega، روابط التحميل) تُفتح هنا
                return portal.view
        self.view = View(self)
        self.view.setPage(self.page_)
        for txt, tip, cb in (("→", "رجوع", self.view.back), ("←", "تقدّم", self.view.forward),
                             ("⟳", "تحديث", self.view.reload), ("⌂", "الرئيسية", lambda: self.view.load(QtCore.QUrl(self.home)))):
            b = QtWidgets.QToolButton()
            b.setText(txt)
            b.setToolTip(tip)
            b.clicked.connect(cb)
            h.addWidget(b)
        self.addr = QtWidgets.QLabel("")
        self.addr.setObjectName("muted")
        self.addr.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        h.addWidget(self.addr, 1)
        self.note = QtWidgets.QLabel("")
        self.note.setObjectName("muted")
        h.addWidget(self.note)
        self.bar_layout = h
        v.addWidget(bar)
        self.prog = QtWidgets.QProgressBar()
        self.prog.setFixedHeight(3)
        self.prog.setTextVisible(False)
        v.addWidget(self.prog)
        v.addWidget(self.view, 1)
        self.view.urlChanged.connect(self._url)
        self.view.loadProgress.connect(lambda p: (self.prog.setValue(p), self.prog.setVisible(p < 100)))
        self.view.loadFinished.connect(self._loaded)
        self.on_url = self.on_load = self.on_cookie = None
        self.prof._cookie_cbs.append(self._cookie)
        self.finished.connect(lambda *_: self._cleanup())
        self.view.load(QtCore.QUrl(url))

    def _cleanup(self):
        try:
            self.prof._cookie_cbs.remove(self._cookie)
        except ValueError:
            pass

    def _url(self, u):
        s = u.toString()
        self.addr.setText(s[:120])
        if self.on_url:
            self.on_url(s)

    def _loaded(self, ok):
        if self.on_load:
            self.on_load(self.view.url().toString())

    def _cookie(self):
        if self.on_cookie:
            self.on_cookie()

    def text(self, cb):
        self.page_.toPlainText(cb)

    def js(self, code, cb=None):
        if cb:
            self.page_.runJavaScript(code, 0, cb)
        else:
            self.page_.runJavaScript(code)
