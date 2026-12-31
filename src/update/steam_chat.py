# @arabizer-part indent=0
# ================= دردشة أصدقاء ستيم في نافذة من البرنامج =================
# صفحة ستيم الرسمية (steamcommunity.com/chat) بدخول اللاعب نفسه، في عملية مستقلة كالمتصفح المدمج: `arabizer.py --chat '<json>'`.
# لماذا الويب لا تطبيق ستيم: ستيم يفصل الحساب من أحد التطبيقين إن عملا على الجهاز نفسه («Session Replaced» في سجل جهاز
# المستخدم)، فمحادثة في ستيم الماك كانت تفصل اللعبة التي تعمل عبر ستيم المخفي. الدخول يصلها عبر stdin ولا يُكتب في القرص.
STEAM_CHAT_HOME = "https://steamcommunity.com/chat/"


def steam_chat_url(sid=""):
    """صفحة الدردشة، أو محادثة صديق برقم حسابه."""
    return STEAM_CHAT_HOME + ("friend/%d" % (int(sid) - 76561197960265728) if sid else "")


def steam_chat_site(host):
    """المواقع التي تبقى داخل نافذة الدردشة: ستيم نفسه، ولا غير. الروابط التي يرسلها الأصدقاء تُفتح في متصفح الجهاز."""
    host = (host or "").lower()
    return any(host == d or host.endswith("." + d) for d in ("steamcommunity.com", "steampowered.com"))


# واجهة الدردشة نفسها تعرضها الصفحة باسم g_FriendsUIApp. كل نداء محروس: تغيّرها عند Valve يعيد false ولا يعطل الصفحة
_STEAM_CHAT_OPEN = """(function(){try{var a=window.g_FriendsUIApp;if(!a||!a.UIStore||!a.UIStore.ShowFriendChatDialog)return false;
a.UIStore.ShowFriendChatDialog(a.GetDefaultBrowserContext(),%d,true);return true}catch(e){return false}})()"""
_STEAM_CHAT_STATE = """(function(){try{var a=window.g_FriendsUIApp;if(!a||!a.FriendStore||!a.FriendStore.SetUserPersonaState)
return false;a.FriendStore.SetUserPersonaState(%d);return true}catch(e){return false}})()"""


def steam_chat_main(argv):
    """نافذة الدردشة. تطبع أحداثاً JSON: state (login / ready)، notify، hidden، persona. وتقرأ أوامر: cookie، load (بلا
    نافذة)، open، persona، click، quit."""
    import queue as _q
    args = json.loads(argv[0]) if argv else {}

    def emit(**kw):
        sys.stdout.write(json.dumps(kw, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    from PySide6 import QtCore, QtGui, QtNetwork, QtWidgets
    from PySide6.QtCore import Qt
    QtCore.QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    from PySide6 import QtWebEngineCore as C, QtWebEngineWidgets as W
    app = QtWidgets.QApplication([sys.argv[0]])
    app.setApplicationName("Game Arabizer Chat")
    app.setQuitOnLastWindowClosed(False)
    if sys.platform == "darwin":  # بلا أيقونة ثانية في الـDock: النافذة جزء من البرنامج
        mac_accessory_mode(True)
    base = os.path.join(CACHE_DIR, "web", "steam-chat")
    os.makedirs(base, exist_ok=True)
    prof = C.QWebEngineProfile("steam-chat", app)
    prof.setPersistentStoragePath(os.path.join(base, "storage"))
    prof.setCachePath(os.path.join(base, "cache"))
    # الكوكيز في الذاكرة فقط: مع AllowPersistentCookies كتب المتصفح رمز الدخول على القرص رغم أنه بلا تاريخ انتهاء
    prof.setPersistentCookiesPolicy(C.QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    prof.setHttpUserAgent(re.sub(r"\s*QtWebEngine/[\d.]+", "", prof.httpUserAgent() or "").strip())

    class Win(QtWidgets.QWidget):
        def closeEvent(self, ev):  # تبقى الدردشة متصلة لتصل الرسائل والمكالمات؛ تُغلق مع البرنامج
            ev.ignore()
            self.hide()
            emit(hidden=True)
    w = Win()
    w.setWindowTitle("دردشة Steam")
    w.setStyleSheet("background: #1e2024;")
    w.resize(1000, 700)
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)

    class Page(C.QWebEnginePage):
        def acceptNavigationRequest(self, url, kind, is_main):
            if is_main and url.scheme() in ("http", "https") and not steam_chat_site(url.host()):
                QtGui.QDesktopServices.openUrl(url)
                return False
            return super().acceptNavigationRequest(url, kind, is_main)

        def createWindow(self, _t):  # رابط في نافذة جديدة: متصفح الجهاز
            p = C.QWebEnginePage(prof, self)

            def go(u):
                if u.scheme() in ("http", "https"):
                    QtGui.QDesktopServices.openUrl(u)
                    p.deleteLater()
            p.urlChanged.connect(go)
            return p
    page = Page(prof, w)
    page.setBackgroundColor(QtGui.QColor("#1e2024"))
    view = W.QWebEngineView(w)
    view.setPage(page)
    v.addWidget(view)

    def show():
        w.showNormal()
        w.raise_()
        w.activateWindow()

    if hasattr(page, "permissionRequested"):  # الإشعارات والميكروفون لصفحة ستيم وحدها
        def ask(p):
            T = C.QWebEnginePermission.PermissionType
            ok = p.permissionType() in (T.Notifications, T.MediaAudioCapture) and steam_chat_site(p.origin().host())
            p.grant() if ok else p.deny()
        page.permissionRequested.connect(ask)
    else:  # PySide6 قبل 6.8
        def ask_old(origin, feat):
            F, P = C.QWebEnginePage.Feature, C.QWebEnginePage.PermissionPolicy
            ok = feat in (F.Notifications, F.MediaAudioCapture) and steam_chat_site(origin.host())
            page.setFeaturePermission(origin, feat, P.PermissionGrantedByUser if ok else P.PermissionDeniedByUser)
        page.featurePermissionRequested.connect(ask_old)
    notes = {}

    def notify(n):
        notes[str(len(notes))] = n
        n.show()
        emit(notify={"id": str(len(notes) - 1), "title": n.title(), "body": n.message()})
    prof.setNotificationPresenter(notify)
    state = {"now": "", "persona": args.get("persona"), "tries": 0}

    def persona():
        """بعد تحميل الصفحة تحتاج واجهتها ثواني حتى تتصل: نعيد المحاولة."""
        if state["persona"] is None:
            return

        def got(ok):
            state["tries"] += 1
            if ok or state["tries"] > 15:
                emit(persona=bool(ok))
            else:
                QtCore.QTimer.singleShot(2000, persona)
        page.runJavaScript(_STEAM_CHAT_STATE % int(state["persona"]), 0, got)

    def loaded(ok):
        now = "login" if "/login" in view.url().path() else "ready" if ok else "error"
        if ok and now != state["now"] or not ok:
            state["now"] = now
            emit(state=now)
        if now == "ready":
            state["tries"] = 0
            persona()
    view.loadFinished.connect(loaded)

    def cookie(val):
        c = QtNetwork.QNetworkCookie(b"steamLoginSecure", urllib.parse.quote(val, safe="").encode())
        c.setDomain("steamcommunity.com")
        c.setPath("/")
        c.setSecure(True)
        c.setHttpOnly(True)
        prof.cookieStore().setCookie(c, QtCore.QUrl(STEAM_CHAT_HOME))  # بلا تاريخ انتهاء: في الذاكرة فقط

    def open_friend(sid):
        show()
        if state["now"] != "ready" or not sid:
            if state["now"] != "ready":
                view.load(QtCore.QUrl(steam_chat_url(sid)))
            return
        page.runJavaScript(_STEAM_CHAT_OPEN % (int(sid) - 76561197960265728), 0,  # بلا إعادة تحميل: لا تنقطع مكالمة جارية
                           lambda ok: None if ok else view.load(QtCore.QUrl(steam_chat_url(sid))))
    cmds = _q.Queue()

    def reader():
        for line in sys.stdin:
            try:
                cmds.put(json.loads(line))
            except ValueError:
                pass
        cmds.put({"cmd": "quit"})
    threading.Thread(target=reader, daemon=True).start()

    def poll():
        while not cmds.empty():
            c = cmds.get_nowait()
            k = c.get("cmd")
            if k == "cookie":
                cookie(c["value"])
            elif k == "load":  # تتصل بلا نافذة: حالتك تظهر لأصدقائك وتصلك إشعاراتهم
                if state["now"] != "ready":
                    view.load(QtCore.QUrl(STEAM_CHAT_HOME))
            elif k == "open":
                open_friend(c.get("sid") or "")
            elif k == "persona":
                state.update(persona=c["value"], tries=0)
                persona()
            elif k == "click":
                show()
                n = notes.get(c.get("id"))
                if n is not None:
                    n.click()
            elif k == "quit":
                app.quit()
    t = QtCore.QTimer(w)
    t.timeout.connect(poll)
    t.start(200)
    emit(ready=True)
    return app.exec()
