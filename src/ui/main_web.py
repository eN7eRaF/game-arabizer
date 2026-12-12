# @arabizer-part indent=8
# ================= الدخول من الموقع الرسمي + متجر F95zone داخل البرنامج =================
def web_ready(self):
    """المتصفح المدمج متاح؟ إن لم يكن: يعرض تثبيت إضافة PySide6 (مرة واحدة) ثم إعادة التشغيل."""
    if web_engine() is not None:
        return True
    if web_engine_installed():  # مثبتة لكن لم تُحمَّل: لا نعيد تثبيتها (كان ذلك يدور بلا نهاية)
        _diag("web engine: " + str(getattr(web_engine, "err", "")))
        QtWidgets.QMessageBox.warning(
            self, "المتصفح المدمج",
            "المتصفح المدمج مثبت لكنه لم يعمل على جهازك:\n%s\n\nأعد تشغيل البرنامج؛ وإن تكرر أرسل «تقرير مشكلة»."
            % (getattr(web_engine, "err", "") or "")[:300])
        return False
    if QtWidgets.QMessageBox.question(
            self, "المتصفح المدمج",
            "صفحات الدخول الرسمية ومتجر F95zone تُفتح داخل البرنامج بمتصفح مدمج يحتاج إضافة (مرة واحدة، حوالي 150 ميغابايت).\n"
            "تثبيتها الآن؟ سيُعاد تشغيل البرنامج بعدها.") != QtWidgets.QMessageBox.StandardButton.Yes:
        return False
    self.install_runtime_ui(lambda pr, st: install_video_addon(pr, st), "المتصفح المدمج",
                            "⏳ تثبيت المتصفح المدمج...", lambda: self.restart_new_version(), title="المتصفح المدمج")
    return False


def web_login(self, kind):
    """يفتح صفحة الدخول الرسمية للمنصة داخل البرنامج، ويربط الحساب تلقائياً بعد الدخول (والتحقق). يعيد True إن رُبط."""
    if not self.web_ready():
        return None
    url, title = WEB_LOGIN[kind]
    d = WebPortal(self, title, url, size=(980, 760))
    d.note.setText("🔒 الصفحة الرسمية — البرنامج لا يرى كلمة المرور")
    man = QtWidgets.QToolButton()
    man.setText("إدخال يدوي")
    man.setToolTip("الطريقة القديمة: مفتاح API / لصق الرمز")
    man.clicked.connect(lambda: (state.update(manual=True), d.reject()))
    d.bar_layout.addWidget(man)
    state = {"busy": False, "done": None}

    def finish(fn):
        """fn تعمل في الخلفية (تجلب قائمة ألعابك) ثم تُغلق النافذة."""
        if state["busy"]:
            return
        state["busy"] = True
        d.note.setText("⏳ تم الدخول — جاري ربط الحساب وجلب ألعابك...")

        def job():
            try:
                state["done"] = fn()
            except Exception as ex:  # noqa
                state["err"] = str(ex) if isinstance(ex, StoreError) or re.search(r"[؀-ۿ]", str(ex)) \
                    else friendly_error(ex)

            def ui():
                try:
                    if state.get("err"):
                        state["busy"] = False
                        d.note.setText("⚠ " + state.pop("err"))
                    else:
                        d.accept()
                except RuntimeError:
                    pass
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    if kind == "gog":
        def on_url(u):
            if u.startswith(GOG_REDIRECT) and "code=" in u:
                finish(lambda: (gog_login(u), "✔ رُبط GOG — %d لعبة" % len(store_owned("gog", refresh=True)))[1])
        d.on_url = on_url
    elif kind == "epic":
        def on_load(u):
            if "/id/api/redirect" in u:
                d.text(lambda t: "authorizationCode" in (t or "") and finish(
                    lambda: (epic_login(t), "✔ رُبط Epic — %d لعبة" % len(store_owned("epic", refresh=True)))[1]))
        d.on_load = on_load
    elif kind == "f95":
        def on_cookie():
            v = web_cookie(d.prof, "f95zone.to", "xf_user")
            if v:
                ck = "; ".join("%s=%s" % kv for kv in web_cookies_for(d.prof, "f95zone.to", "xf_").items())

                def fn():
                    c = load_cfg()
                    c["f95_cookie"] = ck
                    save_cfg(c)
                    return "✔ تم الدخول إلى F95zone"
                finish(fn)
        d.on_cookie = on_cookie
    elif kind == "steam":
        def on_cookie():
            v = web_cookie(d.prof, "steamcommunity.com", "steamLoginSecure")
            if v:
                sid = urllib.parse.unquote(v).split("||")[0].split("|")[0]
                if not sid.isdigit():
                    return
                ck = "steamLoginSecure=" + v
                sess = web_cookie(d.prof, "steamcommunity.com", "sessionid")
                if sess:
                    ck += "; sessionid=" + sess

                def fn():
                    acc, n = steam_link(sid, (store_account("steam") or {}).get("key", ""), cookie=ck)
                    return "✔ رُبط Steam%s — %d لعبة" % ((" «%s»" % acc["name"]) if acc.get("name") else "", n)
                finish(fn)
        d.on_cookie = on_cookie
    elif kind == "itch":
        # بعد الدخول نفتح صفحة مفاتيح API الرسمية: نقرأ مفتاحك، أو ننشئ واحداً إن لم يكن لديك
        tried = {"gen": False}
        key_js = ("(function(){var t=[];document.querySelectorAll('input,code,pre,td,span,div').forEach(function(e){"
                  "var v=(e.value||e.textContent||'').trim();if(/^[A-Za-z0-9]{40}$/.test(v))t.push(v);});return t[0]||'';})()")
        gen_js = ("(function(){var f=[].slice.call(document.forms).filter(function(f){return /api.keys/.test(f.action)})[0];"
                  "if(f){f.submit();return 1}var b=[].slice.call(document.querySelectorAll('button,input[type=submit]'))"
                  ".filter(function(b){return /generate|create/i.test(b.textContent||b.value)})[0];if(b){b.click();return 1}return 0})()")

        def on_load(u):
            if "itch.io" not in u:
                return
            if "/user/settings/api-keys" in u:
                def got(k):
                    if k:
                        def fn():
                            n = itch_whoami(k)
                            if not n:
                                raise StoreError("لم أستطع التحقق من مفتاح itch.io.")
                            c = load_cfg()
                            c["itch_key"], c["itch_user"] = k, n
                            save_cfg(c)
                            return "✔ رُبط itch.io باسم «%s» — %d لعبة" % (n, len(store_owned("itch", refresh=True)))
                        finish(fn)
                    elif not tried["gen"]:
                        tried["gen"] = True
                        d.js(gen_js)
                d.js(key_js, got)
            elif "/login" not in u and "/register" not in u and (
                    web_cookie(d.prof, "itch.io", "itchio_token") is not None or
                    re.search(r"itch\.io/(my-feed|dashboard|my-purchases|my-collections)", u)):
                d.view.load(QtCore.QUrl(ITCH_KEYS_URL))
        d.on_load = on_load
    d.exec()
    if state.get("manual"):
        return self.f95_login_dialog(manual=True) if kind == "f95" else self.store_link_dialog(kind, manual=True)
    if state.get("done"):
        self.toast(state["done"], "ألعابك الآن في «ألعابي في المنصات»." if kind != "f95" else "",
                   actions=(("اعرضها", lambda: self.stores_open(kind)),) if kind != "f95" else ())
        self.accounts_after_link()
        return True
    return False


# ---------- متجر F95zone داخل البرنامج ----------
def open_f95_store(self, url=None):
    """صفحة «آخر التحديثات» الرسمية في F95zone بكل فلاترها داخل البرنامج: ما تنزّله منها يُحفظ ويُثبَّت
    ويُضاف لمكتبتك تلقائياً (Mega و Pixeldrain و Gofile… كلها تعمل لأنها داخل المتصفح نفسه)."""
    if not self.web_ready():
        return
    w = getattr(self, "f95_portal", None)
    if w is not None:
        try:
            if url:
                w.view.load(QtCore.QUrl(url))
            w.show()
            w.raise_()
            w.activateWindow()
            return
        except RuntimeError:
            self.f95_portal = None
    w = WebPortal(self, "متجر F95zone", url or F95_STORE, home=F95_STORE, size=(1280, 860))
    w.setModal(False)
    w.note.setText("⬇ ما تنزّله من صفحة لعبة يُثبَّت ويُضاف لمكتبتك تلقائياً")
    w.thread = None  # آخر صفحة لعبة فُتحت: التنزيل التالي يُنسب لها

    def on_url(u):
        m = re.search(r"f95zone\.to/threads/(?:[^/]*\.)?(\d+)/?", u)
        if m:
            w.thread = {"id": m.group(1), "url": u.split("#")[0], "title": None}

            def t(_ok=None):
                tt = re.sub(r"\s*\|\s*F95zone.*$", "", w.view.title() or "").strip()
                if w.thread and w.thread["id"] == m.group(1) and tt:
                    w.thread["title"] = tt
            QtCore.QTimer.singleShot(1500, t)
    w.on_url = on_url
    w.on_load = lambda u: w.thread and re.search(r"/threads/", u) and w.thread.update(
        title=re.sub(r"\s*\|\s*F95zone.*$", "", w.view.title() or "").strip() or w.thread.get("title"))
    if not getattr(w.prof, "_dl_hooked", False):
        w.prof.downloadRequested.connect(lambda req: self.web_download(req))
        w.prof._dl_hooked = True
    self.f95_portal = w
    w.show()


def f95_game_title(self, thread):
    """اسم اللعبة من عنوان الصفحة: «Game Name [v0.5] [Dev]» ← (الاسم، الإصدار)."""
    t = re.sub(r"\s*\|\s*F95zone.*$", "", (thread or {}).get("title") or "")
    t = re.sub(r"^(\s*(VN|Ren'Py|RPGM|Unity|Unreal Engine|HTML|Others|Completed|Onhold|Abandoned|Godot|Flash|QSP|"
               r"Java|Wolf RPG|ADRIFT|Tads|WebGL|RAGS|Collection|Mod|Cheat Mod|Tool|Unchecked)\s*-?\s*)+", "", t, flags=re.I)
    ver = re.search(r"\[(v?[\d][^\]]*|Final[^\]]*|Ep[^\]]*|Ch[^\]]*)\]", t, re.I)
    name = re.sub(r"\s*\[[^\]]*\]", "", t).strip(" -")
    return name or ("F95 %s" % (thread or {}).get("id", "game")), (ver.group(1) if ver else "")


def web_download(self, req):
    """تنزيل من المتصفح المدمج: يُحفظ في ملفات اللعبة، ويظهر في التنزيلات (إيقاف/استئناف/إلغاء)، ثم يُثبَّت."""
    self.dl_boot()
    w = getattr(self, "f95_portal", None)
    th = getattr(w, "thread", None) if w is not None else None
    name = req.downloadFileName() or "download.bin"
    if not th:  # تنزيل ليس من صفحة لعبة: نسأل أين يُحفظ كأي متصفح
        p, _f = QtWidgets.QFileDialog.getSaveFileName(self, "حفظ", os.path.join(downloads_dir(), name))
        if not p:
            req.cancel()
            return
        req.setDownloadDirectory(os.path.dirname(p))
        req.setDownloadFileName(os.path.basename(p))
        req.accept()
        return
    title, ver = self.f95_game_title(th)
    g = {"store": "f95", "id": th["id"], "key": "f95:%s" % th["id"], "title": title, "url": th["url"]}
    j = dl_enqueue(g)
    key = j["key"]
    adir = dl_archive_dir("f95", title)
    os.makedirs(adir, exist_ok=True)
    req.setDownloadDirectory(adir)
    req.setDownloadFileName(name)
    dl_update(key, status="downloading", ver=ver or None, ext_url=th["url"], ext_host="f95zone.to", web=True)
    self.web_dls = getattr(self, "web_dls", {})
    self.web_dls[key] = req
    t0 = [time.time(), 0, 0.0]

    def prog(*_a):
        a, b = req.receivedBytes(), req.totalBytes()
        now = time.time()
        if now - t0[0] >= 0.7:
            sp = (a - t0[1]) / max(now - t0[0], 1e-3)
            t0[2] = sp if not t0[2] else 0.6 * t0[2] + 0.4 * sp
            t0[0], t0[1] = now, a
        self.dl_prog[key] = (a, b if b > 0 else 0, t0[2])

    def state(*_a):
        st = req.state()
        S = type(st)
        try:
            done_, bad = S.DownloadCompleted, (S.DownloadCancelled, S.DownloadInterrupted)
        except AttributeError:
            return
        if st == done_:
            self.web_dls.pop(key, None)
            self.dl_prog.pop(key, None)
            path = os.path.join(req.downloadDirectory(), req.downloadFileName())
            self.dl_import_ui(key, path)
        elif st in bad:
            self.web_dls.pop(key, None)
            self.dl_prog.pop(key, None)
            if (dl_load().get(key) or {}).get("status") != "cancelled":
                dl_update(key, status="error", err="انقطع التنزيل — افتح صفحة اللعبة ونزّلها من جديد")
            self.ops_refresh()
    req.receivedBytesChanged.connect(prog)
    req.stateChanged.connect(state)
    req.accept()
    self.toast("⬇ " + title, "يتنزّل الآن من F95zone — تابعه في العمليات ← التنزيلات، وسيُثبَّت تلقائياً.",
               actions=(("عرض التنزيلات", lambda: self.open_ops()),))
    self.ops_refresh()
