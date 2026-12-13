# @arabizer-part indent=0
# ================= المتصفح المدمج في عملية مستقلة =================
# QtWebEngine (Chromium) داخل عملية البرنامج نفسه كان يُسقط البرنامج كله على الماك (Segmentation fault عند فتح صفحة
# الدخول: MachPortRendezvous … Permission denied). الآن يعمل في عملية منفصلة: `arabizer.py --web '<json>'`،
# تتواصل مع البرنامج بأسطر JSON (stdout) وأوامر (stdin). إن انهارت لا يتأثر البرنامج، ويُعاد فتحها بوضع آمن.
WEB_AD_HOSTS = (
    "exoclick.com", "exosrv.com", "exdynsrv.com", "realsrv.com", "magsrv.com", "tsyndicate.com", "trafficjunky.net",
    "trafficjunky.com", "juicyads.com", "jads.co", "adsterra.com", "adsterratech.com", "popads.net", "popcash.net",
    "propellerads.com", "onclickads.net", "onclckmn.com", "clickadu.com", "hilltopads.net", "adtng.com", "a-ads.com",
    "crakrevenue.com", "trafficstars.com", "tsyndicate.com", "adspyglass.com", "ad-maven.com", "admaven.com",
    "pemsrv.com", "mnaspm.com", "doubleclick.net", "googlesyndication.com", "adnxs.com", "taboola.com",
    "outbrain.com", "trafficfactory.biz", "plugrush.com", "adxpansion.com", "eroadvertising.com", "ero-advertising.com",
    "twinrdsrv.com", "tsyndicate.com", "aucdn.net", "highperformanceformat.com", "profitablecpmrate.com",
    "dolohen.com", "bobabillydirect.org", "awempire.com", "livejasmin.com", "stripchat.com", "chaturbate.com")


def f95_title_parse(title, tid=""):
    """«Ren'Py - Completed - My Game [v1.2] [Dev] | F95zone» ← («My Game», «v1.2»)."""
    t = re.sub(r"\s*\|\s*F95zone.*$", "", title or "")
    t = re.sub(r"^(\s*(VN|Ren'Py|RPGM|Unity|Unreal Engine|HTML|Others|Completed|Onhold|Abandoned|Godot|Flash|QSP|"
               r"Java|Wolf RPG|ADRIFT|Tads|WebGL|RAGS|Collection|Mod|Cheat Mod|Tool|Unchecked)\s*-?\s*)+", "", t, flags=re.I)
    ver = re.search(r"\[(v?[\d][^\]]*|Final[^\]]*|Ep[^\]]*|Ch[^\]]*)\]", t, re.I)
    name = re.sub(r"\s*\[[^\]]*\]", "", t).strip(" -")
    return name or ("F95 %s" % (tid or "game")), (ver.group(1) if ver else "")


def web_helper_env(safe=False):
    """بيئة عملية المتصفح.
    على الماك: عمليات Chromium الفرعية داخل «صندوق الحماية» لا يُسمح لها بالبحث عن خدمة البرنامج (اسمها مبني على هوية
    تطبيق غير هويتها: MachPortRendezvous … Permission denied) فتنهار؛ نشغّلها بلا صندوق الحماية. وضع العملية الواحدة
    (safe) يتجنب ذلك أيضاً، لكن فحص Cloudflare (Turnstile) يفشل فيه — فهو احتياط فقط إن انهارت."""
    env = dict(os.environ)
    flags = env.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if safe:
        flags += " --single-process"
    if sys.platform == "darwin":
        env["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
    env["QTWEBENGINE_CHROMIUM_FLAGS"] = flags.strip()
    return env


def _web_skip(name):
    """تعطيل جزء من نافذة المتصفح لتحديد سبب انهيار (ARABIZER_WEB_SKIP=mousenav,page,…) — للفحص."""
    return name in (os.environ.get("ARABIZER_WEB_SKIP") or "").split(",")


def web_helper_main(argv):
    """نافذة المتصفح: argv[0] = JSON {mode: login|store, kind, url, title, home}. تطبع أحداثاً JSON سطراً سطراً."""
    import queue as _q
    args = json.loads(argv[0]) if argv else {}
    out_lock = threading.Lock()

    def emit(**kw):
        with out_lock:
            sys.stdout.write(json.dumps(kw, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    from PySide6 import QtCore, QtWidgets
    from PySide6.QtCore import Qt
    QtCore.QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    from PySide6 import QtWebEngineCore as C, QtWebEngineWidgets as W
    app = QtWidgets.QApplication([sys.argv[0]])
    app.setApplicationName("Game Arabizer Web")
    base = os.path.join(CACHE_DIR, "web")
    os.makedirs(base, exist_ok=True)
    prof = C.QWebEngineProfile("arabizer", app)
    prof.setPersistentStoragePath(os.path.join(base, "storage"))
    prof.setCachePath(os.path.join(base, "cache"))
    try:
        prof.setPersistentCookiesPolicy(C.QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
    except Exception:  # noqa
        pass
    # هوية المتصفح: نسخة Chrome الحقيقية التي يعمل بها (بلا كلمة QtWebEngine). كنا نضع هوية Safari/Chrome ثابتة لا
    # تطابق المحرك الفعلي، فيرفض فحص Cloudflare (Turnstile) في صفحة دخول F95zone: «Verification failed»
    ua = prof.httpUserAgent() or ""
    ua = re.sub(r"\s*QtWebEngine/[\d.]+", "", ua).strip()
    if "Chrome/" in ua:
        if not _web_skip("ua"):
            prof.setHttpUserAgent(ua)
    cookies = {}

    def _s(x):
        return x if isinstance(x, str) else bytes(x.data()).decode("utf-8", "replace")

    reqs = {}

    class Win(QtWidgets.QWidget):
        def closeEvent(self, ev):  # تنزيل جارٍ: تختفي النافذة ويكمل التنزيل في الخلفية
            if reqs:
                ev.ignore()
                self.hide()
                emit(hidden=True)
            else:
                ev.accept()
                app.quit()
    app.setQuitOnLastWindowClosed(False)
    w = Win()
    w.setWindowTitle(args.get("title") or "Game Arabizer")
    w.resize(*(args.get("size") or (1100, 800)))
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(0)
    bar = QtWidgets.QHBoxLayout()
    bar.setContentsMargins(8, 4, 8, 4)
    def _ad(u):
        try:
            h = u.host().lower()
        except Exception:  # noqa
            return False
        return any(h == d or h.endswith("." + d) for d in WEB_AD_HOSTS)

    class Page(C.QWebEnginePage):
        """حجب الانتقال إلى صفحات شبكات الإعلانات (في خيط الواجهة؛ اعتراض الطلبات في خيط الشبكة كان يُسقط النافذة)."""

        def acceptNavigationRequest(self, url, _type, is_main):
            if is_main and _ad(url):
                return False
            return super().acceptNavigationRequest(url, _type, is_main)
    page = Page(prof, w) if not _web_skip("page") else C.QWebEnginePage(prof, w)

    popups = []

    class Popup(QtWidgets.QWidget):
        """النوافذ الجديدة (روابط التحميل، Mega، الإعلانات) في نافذة منفصلة: الصفحة الأساسية لا تُخطف."""

        def __init__(self):
            super().__init__(None)
            self.setWindowTitle("نافذة مؤقتة — أغلقها للعودة")
            self.resize(1000, 720)
            lv = QtWidgets.QVBoxLayout(self)
            lv.setContentsMargins(0, 0, 0, 0)
            hb = QtWidgets.QHBoxLayout()
            hb.setContentsMargins(8, 4, 8, 4)
            self.lbl = QtWidgets.QLabel("")
            hb.addWidget(self.lbl, 1)
            cb_ = QtWidgets.QPushButton("✕ إغلاق والعودة")
            cb_.clicked.connect(self.close)
            hb.addWidget(cb_)
            lv.addLayout(hb)
            self.view = PopView(self)
            self.view.setPage(Page(prof, self.view))
            self.view.urlChanged.connect(lambda u: self.lbl.setText(u.toString()[:110]))
            lv.addWidget(self.view, 1)
            popups.append(self)

        def closeEvent(self, ev):
            if self in popups:
                popups.remove(self)
            self.view.setUrl(QtCore.QUrl("about:blank"))
            ev.accept()
            w.raise_()
            w.activateWindow()

    class PopView(W.QWebEngineView):
        def createWindow(self, _t):
            return self  # داخل النافذة المؤقتة نفسها

    class View(W.QWebEngineView):
        def createWindow(self, _t):
            pw = Popup()
            pw.show()
            return pw.view
    view = View(w)
    view.setPage(page)
    home = args.get("home") or args.get("url")
    good = []  # آخر صفحات الموقع الأساسي (لزر «↩» حين تعلق «رجوع» بصفحات التحويل)

    def smart_back():
        h = view.history()
        if h.canGoBack():
            cur = view.url().toString()
            items = h.backItems(50)
            for it in reversed(items):  # أقرب صفحة سابقة ليست الصفحة نفسها ولا تحويلاً
                u = it.url().toString()
                if u and u != cur and not u.startswith("about:"):
                    h.goToItem(it)
                    return
            view.back()
        elif good:
            view.load(QtCore.QUrl(good[-1]))

    def to_site():
        cur = view.url().toString()
        for u in reversed(good):
            if u != cur:
                view.load(QtCore.QUrl(u))
                return
        view.load(QtCore.QUrl(home))
    for txt, tip, cb in (("←", "رجوع", smart_back), ("→", "تقدّم", view.forward), ("⟳", "تحديث", view.reload),
                         ("⌂", "الصفحة الرئيسية", lambda: view.load(QtCore.QUrl(home))),
                         ("↩", "العودة لآخر صفحة في الموقع (تتخطى الإعلانات والتحويلات)", to_site)):
        b = QtWidgets.QToolButton()
        b.setText(txt)
        b.setToolTip(tip)
        b.clicked.connect(cb)
        bar.addWidget(b)
    from PySide6 import QtGui
    for seq in (() if _web_skip("shortcuts") else ("Ctrl+[", "Alt+Left", "Meta+[")):
        QtGui.QShortcut(QtGui.QKeySequence(seq), w, smart_back)
    for seq in ("Ctrl+]", "Alt+Right"):
        QtGui.QShortcut(QtGui.QKeySequence(seq), w, view.forward)

    class MouseNav(QtCore.QObject):  # زرا الرجوع والتقدم في الماوس
        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.Type.MouseButtonPress:
                if ev.button() == Qt.MouseButton.BackButton:
                    smart_back()
                    return True
                if ev.button() == Qt.MouseButton.ForwardButton:
                    view.forward()
                    return True
            return False
    mnav = MouseNav(app)
    if not _web_skip("mousenav"):
        app.installEventFilter(mnav)
    addr = QtWidgets.QLabel("")
    bar.addWidget(addr, 1)
    note = QtWidgets.QLabel(args.get("note") or "")
    bar.addWidget(note)
    v.addLayout(bar)
    v.addWidget(view, 1)
    state = {"done": False, "thread": None, "gen": False}

    def finish(**kw):
        if state["done"]:
            return
        state["done"] = True
        emit(result=kw)
        QtCore.QTimer.singleShot(300, app.quit)

    kind, mode = args.get("kind"), args.get("mode")

    def check_login():
        if mode != "login" or state["done"]:
            return
        u = view.url().toString()
        if kind == "steam":
            vv = cookies.get(("steamcommunity.com", "steamLoginSecure"))
            if vv:
                sid = urllib.parse.unquote(vv).split("||")[0].split("|")[0]
                if sid.isdigit():
                    ck = "steamLoginSecure=" + vv
                    if cookies.get(("steamcommunity.com", "sessionid")):
                        ck += "; sessionid=" + cookies[("steamcommunity.com", "sessionid")]
                    finish(kind="steam", steamid=sid, cookie=ck)
        elif kind == "f95":
            if cookies.get(("f95zone.to", "xf_user")):
                finish(kind="f95", cookie="; ".join("%s=%s" % (n, val) for (d, n), val in cookies.items()
                                                    if d.endswith("f95zone.to") and n.startswith("xf_")))
        elif kind == "gog":
            if u.startswith(GOG_REDIRECT) and "code=" in u:
                finish(kind="gog", url=u)
        elif kind == "epic":
            if "/id/api/redirect" in u:
                page.toPlainText(lambda t: "authorizationCode" in (t or "") and finish(kind="epic", text=t))
        elif kind == "itch":
            if "/user/settings/api-keys" in u:
                key_js = ("(function(){var t=[];document.querySelectorAll('input,code,pre,td,span,div').forEach(function(e){"
                          "var v=(e.value||e.textContent||'').trim();if(/^[A-Za-z0-9]{40}$/.test(v))t.push(v);});return t[0]||'';})()")
                gen_js = ("(function(){var f=[].slice.call(document.forms).filter(function(f){return /api.keys/.test(f.action)})[0];"
                          "if(f){f.submit();return 1}return 0})()")

                def got(k):
                    if k:
                        finish(kind="itch", key=k)
                    elif not state["gen"]:
                        state["gen"] = True
                        page.runJavaScript(gen_js, 0, lambda *_: None)
                page.runJavaScript(key_js, 0, got)
            elif "itch.io" in u and "/login" not in u and "/register" not in u and (
                    cookies.get(("itch.io", "itchio_token")) or re.search(r"itch\.io/(my-feed|dashboard|my-purchases)", u)):
                view.load(QtCore.QUrl(ITCH_KEYS_URL))

    sent = {"f95": None}

    def added(c):
        try:
            cookies[(_s(c.domain()).lstrip("."), _s(c.name()))] = _s(c.value())
        except Exception:  # noqa
            return
        check_login()
        if mode == "store" and cookies.get(("f95zone.to", "xf_user")):
            # الدخول من نافذة المتجر نفسها: البرنامج يحفظ الجلسة (لا يُطلب الدخول مرة ثانية)
            ck = "; ".join("%s=%s" % (n, val) for (d, n), val in cookies.items()
                           if d.endswith("f95zone.to") and n.startswith("xf_"))
            if ck != sent["f95"]:
                sent["f95"] = ck
                emit(f95_cookie=ck)
    if not _web_skip("cookies"):
        prof.cookieStore().cookieAdded.connect(added)
        prof.cookieStore().loadAllCookies()

    site = urllib.parse.urlparse(home or "").netloc.replace("www.", "")

    def url_changed(qu):
        u = qu.toString()
        addr.setText(u[:110])
        if site and urllib.parse.urlparse(u).netloc.replace("www.", "").endswith(site) and (not good or good[-1] != u):
            good.append(u)
            del good[:-30]
        m = re.search(r"f95zone\.to/threads/(?:[^/]*\.)?(\d+)/?", u)
        if m and mode == "store":
            state["thread"] = {"id": m.group(1), "url": u.split("#")[0], "title": ""}
        check_login()
    view.urlChanged.connect(url_changed)

    def loaded(_ok):
        th = state["thread"]
        if th and "/threads/" in view.url().toString():
            th["title"] = view.title() or th.get("title")
        check_login()
    view.loadFinished.connect(loaded)

    # ---------- التنزيلات (متجر F95zone) ----------

    def on_download(req):
        th = state["thread"]
        name = req.downloadFileName() or "download.bin"
        if not th:
            p, _f = QtWidgets.QFileDialog.getSaveFileName(w, "حفظ", os.path.join(os.path.expanduser("~"), "Downloads", name))
            if not p:
                req.cancel()
                return
            req.setDownloadDirectory(os.path.dirname(p))
            req.setDownloadFileName(os.path.basename(p))
            req.accept()
            return
        title, ver = f95_title_parse(th.get("title") or view.title(), th["id"])
        key = "f95:%s" % th["id"]
        adir = dl_archive_dir("f95", title)
        os.makedirs(adir, exist_ok=True)
        req.setDownloadDirectory(adir)
        req.setDownloadFileName(name)
        reqs[key] = req
        emit(dl="start", key=key, id=th["id"], title=title, ver=ver, url=th["url"])

        def prog(*_a):
            emit(dl="prog", key=key, a=req.receivedBytes(), b=max(0, req.totalBytes()))

        def st(*_a):
            s_ = req.state()
            S = type(s_)
            if s_ == S.DownloadCompleted:
                reqs.pop(key, None)
                tmr.stop()
                emit(dl="done", key=key, path=os.path.join(req.downloadDirectory(), req.downloadFileName()))
                if not reqs and not w.isVisible():
                    QtCore.QTimer.singleShot(500, app.quit)
            elif s_ in (S.DownloadCancelled, S.DownloadInterrupted):
                reqs.pop(key, None)
                tmr.stop()
                emit(dl="fail", key=key)
        tmr = QtCore.QTimer(w)
        tmr.timeout.connect(prog)
        tmr.start(700)
        req.stateChanged.connect(st)
        req.accept()
        try:
            src_page = req.page()
        except Exception:  # noqa
            src_page = None
        for pw in list(popups):  # التنزيل بدأ: النافذة المؤقتة لم تعد لازمة
            if src_page is not None and pw.view.page() is src_page:
                QtCore.QTimer.singleShot(800, pw.close)
    if not _web_skip("downloads"):
        prof.downloadRequested.connect(on_download)

    # أوامر البرنامج عبر stdin: إيقاف/استئناف/إلغاء تنزيل، فتح رابط، إظهار النافذة
    cmds = _q.Queue()

    def reader():
        for line in sys.stdin:
            try:
                cmds.put(json.loads(line))
            except ValueError:
                pass
        cmds.put({"cmd": "parent_gone"})
    threading.Thread(target=reader, daemon=True).start()

    def poll():
        while not cmds.empty():
            c = cmds.get_nowait()
            k, r = c.get("key"), reqs.get(c.get("key"))
            if c.get("cmd") == "pause" and r:
                r.pause()
            elif c.get("cmd") == "resume" and r:
                r.resume()
            elif c.get("cmd") == "cancel" and r:
                r.cancel()
            elif c.get("cmd") == "open" and c.get("url"):
                view.load(QtCore.QUrl(c["url"]))
                w.showNormal()
                w.raise_()
                w.activateWindow()
            elif c.get("cmd") in ("quit", "parent_gone") and not reqs:
                app.quit()
            elif c.get("cmd") == "parent_gone":
                for r_ in list(reqs.values()):  # البرنامج أُغلق: لا معنى لإكمال تنزيل لن يُثبَّت
                    r_.cancel()
                app.quit()
            elif k and c.get("cmd") == "has":
                emit(has=k, active=bool(r))
    pt = QtCore.QTimer(w)
    pt.timeout.connect(poll)
    pt.start(300)
    view.load(QtCore.QUrl(args.get("url") or home))
    w.show()
    w.raise_()
    emit(ready=True)
    rc = app.exec()
    if not state["done"] and mode == "login":
        emit(result={"cancel": True})
    return rc
