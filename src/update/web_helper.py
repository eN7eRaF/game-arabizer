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


# اسم ملف يشبه باتشاً لا لعبة كاملة (يُسأل المستخدم قبل التنزيل)
WEB_PATCH_NAME = re.compile(r"(?i)(patch|[^a-z]fix|hotfix|(^|[^a-z])mods?([^a-z]|$)|incest|uncens|translat|walkthrough|"
                            r"cheat|add-?on|(^|[^a-z])dlc([^a-z]|$)|\.rpa$|\.rpyc?$)")


def f95_title_parse(title, tid=""):
    """«Ren'Py - Completed - My Game [v1.2] [Dev] | F95zone» ← («My Game», «v1.2»)."""
    t = re.sub(r"\s*\|\s*F95zone.*$", "", title or "")
    t = re.sub(r"^\s*\(\d+\)\s*", "", t)  # «(7) …»: عدد التنبيهات غير المقروءة في عنوان الصفحة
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
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt
    QtCore.QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    from PySide6 import QtWebEngineCore as C, QtWebEngineWidgets as W
    app = QtWidgets.QApplication([sys.argv[0]])
    app.setApplicationName("Game Arabizer Web")
    base = os.path.join(CACHE_DIR, "web")
    os.makedirs(base, exist_ok=True)
    web_forget_sites(os.path.join(base, "storage", "Cookies"), args.get("fresh"))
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
    sz = args.get("size") or (1100, 800)
    scr = app.primaryScreen().availableGeometry() if app.primaryScreen() else QtCore.QRect(0, 0, 1280, 800)
    w.resize(min(sz[0], scr.width()), min(sz[1], scr.height() - 40))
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

    class View(W.QWebEngineView):
        def createWindow(self, _t):
            # روابط النوافذ الجديدة (روابط التحميل، Mega، Gofile…) تُفتح في الصفحة نفسها: في نافذة منفصلة لم تعد
            # التنزيلات تصل للبرنامج (5.89.3–5.89.5). صفحات الإعلانات محجوبة، و«↩» يعيدك لآخر صفحة في الموقع.
            return view

        def contextMenuEvent(self, ev):
            # الزر الأيمن: نسخ الرابط، فتحه في متصفح الجهاز، وتنزيله كباتش للعبة (فوق قائمة المتصفح المعتادة)
            menu = self.createStandardContextMenu()
            try:
                link = self.lastContextMenuRequest().linkUrl()
            except Exception:  # noqa
                link = QtCore.QUrl()
            first = menu.actions()[0] if menu.actions() else None
            acts = []
            if link.isValid() and not link.isEmpty():
                acts.append(("نسخ الرابط", lambda: copy_text(link.toString())))
                acts.append(("فتح في متصفح الجهاز", lambda: QtGui.QDesktopServices.openUrl(link)))
                if state.get("thread"):
                    acts.append(("تنزيل كباتش لهذه اللعبة", lambda: patch_link(link)))
            acts.append(("نسخ رابط الصفحة", lambda: copy_text(self.url().toString())))
            for txt, cb in acts:
                a = QtGui.QAction(txt, menu)
                a.triggered.connect(cb)
                menu.insertAction(first, a)
            if first is not None:
                menu.insertSeparator(first)
            menu.popup(ev.globalPos())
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
    for seq in (() if _web_skip("shortcuts") else ("Ctrl+[", "Alt+Left", "Meta+[")):
        QtGui.QShortcut(QtGui.QKeySequence(seq), w, smart_back)
    for seq in ("Ctrl+]", "Alt+Right"):
        QtGui.QShortcut(QtGui.QKeySequence(seq), w, view.forward)

    # زرا الرجوع/التقدم في الماوس يتعامل معهما المتصفح نفسه. (مرشّح أحداث على مستوى التطبيق كان يُسقط النافذة
    # على الماك: Segmentation fault في كل صفحة — كشفه فحص tests/test_web_helper.py)
    addr = QtWidgets.QLineEdit("")  # شريط عنوان حقيقي: يُحدد ويُنسخ، ويُلصق فيه رابط ويُفتح بـ Enter
    addr.setObjectName("webAddr")
    addr.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    addr.setPlaceholderText("الصق رابطاً واضغط Enter")

    def go_addr():
        t = addr.text().strip()
        if not t:
            return
        if not re.match(r"(?i)^[a-z][a-z0-9+.-]*:", t):
            t = "https://" + t
        view.load(QtCore.QUrl(t))
        view.setFocus()
    addr.returnPressed.connect(go_addr)
    bar.addWidget(addr, 1)

    def copy_text(t):
        QtWidgets.QApplication.clipboard().setText(t)
        note.setText("✔ نُسخ الرابط")
        QtCore.QTimer.singleShot(2500, lambda: note.setText(args.get("note") or ""))
    cp = QtWidgets.QToolButton()
    cp.setObjectName("webCopy")
    cp.setText("⧉")
    cp.setToolTip("نسخ رابط الصفحة")
    cp.clicked.connect(lambda: copy_text(view.url().toString()))
    bar.addWidget(cp)
    note = QtWidgets.QLabel(args.get("note") or "")
    bar.addWidget(note)
    barw = QtWidgets.QWidget()
    barw.setLayout(bar)
    if args.get("head"):  # نافذة دخول: رأسها بشكل البرنامج، وشريط المتصفح مخفي
        v.addWidget(web_login_head(args, view))
        barw.hide()
    v.addWidget(barw)
    findbar = QtWidgets.QWidget()  # البحث داخل الصفحة (Ctrl+F)، Esc يغلقه
    fl = QtWidgets.QHBoxLayout(findbar)
    fl.setContentsMargins(8, 0, 8, 4)
    find = QtWidgets.QLineEdit()
    find.setObjectName("webFind")
    find.setPlaceholderText("ابحث في الصفحة")
    fcount = QtWidgets.QLabel("")
    fl.addWidget(find, 1)
    fl.addWidget(fcount)
    for txt, tip, back in (("▲", "السابق", True), ("▼", "التالي", False), ("✕", "إغلاق", None)):
        b = QtWidgets.QToolButton()
        b.setText(txt)
        b.setToolTip(tip)
        b.clicked.connect((lambda bk=back: do_find(bk)) if back is not None else (lambda: close_find()))
        fl.addWidget(b)
    findbar.hide()

    def do_find(back=False):
        t = find.text()
        fl_ = C.QWebEnginePage.FindFlag.FindBackward if back else C.QWebEnginePage.FindFlag(0)
        page.findText(t, fl_)

    def found(res):
        try:
            n, i = res.numberOfMatches(), res.activeMatch()
            fcount.setText("%d / %d" % (i, n) if n else ("لا نتائج" if find.text() else ""))
        except Exception:  # noqa
            pass
    try:
        page.findTextFinished.connect(found)
    except Exception:  # noqa
        pass
    find.textChanged.connect(lambda *_: do_find())
    find.returnPressed.connect(lambda: do_find())

    def open_find():
        findbar.show()
        find.setFocus()
        find.selectAll()

    def close_find():
        page.findText("")
        fcount.setText("")
        findbar.hide()
        view.setFocus()
    QtGui.QShortcut(QtGui.QKeySequence.StandardKey.Find, w, open_find)
    QtGui.QShortcut(QtGui.QKeySequence("Esc"), findbar, close_find)
    QtGui.QShortcut(QtGui.QKeySequence("Ctrl+L"), w, lambda: (addr.setFocus(), addr.selectAll()))
    v.addWidget(findbar)
    v.addWidget(view, 1)
    state = {"done": False, "thread": args.get("thread"), "pick": args.get("pick")}  # thread: للفحص التلقائي

    def finish(**kw):
        if state["done"]:
            return
        state["done"] = True
        w.hide()  # صفحة Epic الأخيرة تعرض رمز الدخول نصاً: لا تبقى أمامه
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
        elif kind == "amazon":
            if amazon_code(u):
                finish(kind="amazon", url=u)
        elif kind == "epic":
            if "/id/api/redirect" in u:
                page.toPlainText(lambda t: "authorizationCode" in (t or "") and finish(kind="epic", text=t))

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
        if not addr.hasFocus():
            addr.setText(u)
            addr.setCursorPosition(0)
        if site and urllib.parse.urlparse(u).netloc.replace("www.", "").endswith(site) and (not good or good[-1] != u):
            good.append(u)
            del good[:-30]
        m = re.search(r"f95zone\.to/threads/(?:[^/]*\.)?(\d+)/?", u)
        if m and mode == "store":
            state["thread"] = {"id": m.group(1), "url": u.split("#")[0], "title": ""}
        check_login()
    view.urlChanged.connect(url_changed)

    def loaded(_ok):
        if args.get("net_end") and not state.get("opened"):  # أول صفحة: بلا إنترنت تظهر صفحة خطأ إنجليزية من المتصفح
            state["opened"], state["loading"] = _ok, False
            if not _ok:  # تحويل يقطع التحميل الأول يصل هنا أيضاً: لا يُعدّ فشلاً إن بدأ تحميل بعده
                QtCore.QTimer.singleShot(2000, lambda: state["opened"] or state["loading"] or finish(net=True))
                return
        th = state["thread"]
        if th and "/threads/" in view.url().toString():
            th["title"] = view.title() or th.get("title")
            if state["pick"]:  # جاء من صفحة اللعبة في البرنامج: نقف على قسم التنزيل، والمستخدم يختار الرابط
                page.runJavaScript(
                    "(function(){var p=document.querySelector('.message--post .bbWrapper');if(!p)return;var a=[].slice.call("
                    "p.querySelectorAll('b,strong,span')).filter(function(e){return /^\\s*downloads?\\s*:?\\s*$/i.test("
                    "e.textContent)});if(a.length)a[a.length-1].scrollIntoView({block:'center'});})()", 0, lambda *_: None)
        check_login()
    view.loadStarted.connect(lambda: state.__setitem__("loading", True))
    view.loadFinished.connect(loaded)

    # ---------- التنزيلات (متجر F95zone) ----------
    state["owned"] = set(str(x) for x in args.get("owned") or [])
    state["web_hosts"] = list(args.get("web_hosts") or [])
    state["for_game"] = args.get("for_game")
    given = {}  # ما سُلّم لمحرك البرنامج: إن رفضه الموقع أعاده البرنامج إلى هنا (أمر take)

    def patch_link(link):
        """«تنزيل كباتش لهذه اللعبة»: أول تنزيل يبدأ من هذا الرابط يُعامل باتشاً بلا سؤال."""
        state["next_patch"] = time.time()
        view.load(link)

    def card_game(tid):
        """اللعبة التي فُتحت النافذة من بطاقة باتشاتها: مودها قد يكون في موضوع آخر. لا تُحسب لموضوع لعبة أخرى في المكتبة."""
        fg = state.get("for_game")
        return fg if fg and (str(tid) == str(fg["tid"]) or str(tid) not in state["owned"]) else None

    def web_is_patch(name, tid):
        """True باتش، False اللعبة نفسها، None ألغى. يُسأل حين تكون اللعبة في المكتبة أو يشبه الاسم باتشاً."""
        if time.time() - state.get("next_patch", 0) < 600:
            state["next_patch"] = 0
            return True
        fg = card_game(tid)
        if _web_skip("askpatch"):
            return bool(fg)
        looks = bool(fg or WEB_PATCH_NAME.search(name or ""))
        if str(tid) not in state["owned"] and not looks:
            return False
        box = QtWidgets.QMessageBox(w)
        box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        box.setWindowTitle("تنزيل من صفحة اللعبة")
        box.setText("«%s»\n\nهذا الملف هو اللعبة نفسها، أم باتش لها؟" % name)
        box.setInformativeText("الباتش يُنزَّل في بطاقة «الباتشات والمودات» للعبة «%s»، ثم تُفتح نافذة تركيبه." % fg["name"] if fg else
                               "الباتش يُنزَّل ثم تُفتح نافذة «تركيب باتش» للعبة في مكتبتك."
                               if str(tid) in state["owned"] else "اللعبة ليست في مكتبتك بعد: الباتش يُحفظ في مجلد التنزيلات.")
        b_patch = box.addButton("باتش لها", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        b_game = box.addButton("اللعبة نفسها", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(b_patch if looks else b_game)
        box.exec()
        c = box.clickedButton()
        return True if c is b_patch else False if c is b_game else None

    pub = args.get("patch") if mode == "patch" else None  # صفحة ناشر: كل ما يُنزَّل منها باتش للعبة التي فُتحت من بطاقتها

    def on_download(req):
        again, state["take"] = state.get("take"), None
        if again:
            if "html" in (req.mimeType() or ""):  # صفحة لا ملف: يلزم أن يفتحها اللاعب
                req.cancel()
                return
            keep(req, again)
            return
        th = pub or state["thread"]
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
        title, ver = (pub["title"], "") if pub else f95_title_parse(th.get("title") or view.title(), th["id"])
        key = "f95:%s" % th["id"]
        patch = True if pub else web_is_patch(name, th["id"])
        if patch is None:  # ألغى سؤال «اللعبة أم باتش»
            req.cancel()
            return
        if patch:
            import hashlib
            key = "%s:%s:%s" % ("pub" if pub else "f95patch", th["id"], hashlib.md5(name.encode("utf-8")).hexdigest()[:8])
            title = "%s — %s" % (title, os.path.splitext(name)[0])
        u = req.url()
        host = (u.host() or "").lower()
        more = {"src": patch_source("f95", th["url"])} if patch else {}
        if patch and not pub and card_game(th["id"]):
            more["game"] = card_game(th["id"])["path"]
        if pub:  # Mega وأمثاله: الملف يُبنى داخل الصفحة بلا عنوان، فموقعه موقع الصفحة التي بنته
            from_ = host or (QtCore.QUrl(u.path()).host() or view.url().host() or "").lower()
            more = {"store": "patch", "game": pub["game"], "src": patch_source(
                "pub", th["url"], pub=pub["id"], name=pub["name"], official=_host_in(from_, pub["hosts"]))}
        web_only = u.scheme() not in ("http", "https") or any(
            host == h or host.endswith("." + h) for h in state.get("web_hosts") or [])
        if not web_only and not _web_skip("handoff"):
            # الملف ينزّله البرنامج نفسه (عدة اتصالات، استئناف، يصمد عند إغلاق الـ VPN) بالكوكيز نفسها
            ck = "; ".join("%s=%s" % (n, val) for (d, n), val in cookies.items() if host == d or host.endswith("." + d))
            hd = {"User-Agent": prof.httpUserAgent(), "Referer": view.url().toString()}
            if ck:
                hd["Cookie"] = ck
            req.cancel()
            ev = dict(more, key=key, id=th["id"], title=title, ver=ver, url=th["url"], patch=patch)
            given[key] = dict(ev, name=name)
            emit(dl="handoff", **ev, file={"name": name, "url": bytes(u.toEncoded()).decode("ascii"), "headers": hd})
            if state["pick"]:
                state["pick"] = False
                QtCore.QTimer.singleShot(1200, w.hide)
            return
        if state["pick"]:
            state["pick"] = False
            QtCore.QTimer.singleShot(1200, w.hide)  # بدأ التنزيل: البقية في البرنامج
        keep(req, dict(more, key=key, id=th["id"], title=title, ver=ver, url=th["url"], patch=patch, name=name))

    def keep(req, ev):
        """المتصفح نفسه ينزّل الملف، والبرنامج يعرض تقدمه."""
        key, name = ev["key"], ev["name"]
        adir = dl_archive_dir(ev.get("store") or "f95", ev["title"])
        os.makedirs(adir, exist_ok=True)
        req.setDownloadDirectory(adir)
        req.setDownloadFileName(name)
        reqs[key] = req
        emit(dl="start", **{k: x for k, x in ev.items() if k != "name"})
        # صورة اللعبة لصف التنزيل: og:image في صفحة الموضوع، وإلا أول صورة في أول مشاركة
        view.page().runJavaScript(
            "(function(){var m=document.querySelector('meta[property=\"og:image\"]');if(m&&m.content)return m.content;"
            "var i=document.querySelector('.message-threadStarterPost .bbWrapper img, .bbWrapper img');"
            "return i?(i.getAttribute('data-src')||i.src||''):'';})()",
            lambda u, key=key: emit(dl="img", key=key, url=u) if u and str(u).startswith("http") else None)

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
            elif c.get("cmd") == "take" and k in given:
                state["take"] = given[k]
                view.page().download(QtCore.QUrl.fromEncoded(c["url"].encode("ascii", "ignore")), given[k]["name"])
            elif c.get("cmd") == "open" and c.get("url"):
                state["pick"] = c.get("pick")
                state["for_game"] = c.get("for_game")
                if c.get("owned") is not None:
                    state["owned"] = set(str(x) for x in c["owned"])
                if c.get("web_hosts") is not None:
                    state["web_hosts"] = list(c["web_hosts"])
                view.load(QtCore.QUrl(c["url"]))
                w.showNormal()
                w.raise_()
                w.activateWindow()
            elif c.get("cmd") == "raise":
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
    if os.environ.get("ARABIZER_WEB_SHOT"):  # صورة النافذة للمراجعة (الفحص التلقائي)
        if os.environ.get("ARABIZER_WEB_SHOT_FIND"):
            QtCore.QTimer.singleShot(1500, lambda: (open_find(), find.setText(os.environ["ARABIZER_WEB_SHOT_FIND"])))
        QtCore.QTimer.singleShot(int(os.environ.get("ARABIZER_WEB_SHOT_MS") or 3500),
                                 lambda: w.grab().save(os.environ["ARABIZER_WEB_SHOT"]))
    w.show()
    w.raise_()
    view.setFocus()
    emit(ready=True)
    rc = app.exec()
    if not state["done"] and mode == "login":
        emit(result={"cancel": True})
    return rc
