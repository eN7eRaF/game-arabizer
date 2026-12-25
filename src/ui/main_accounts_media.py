# @arabizer-part indent=8
# ---------- استيراد معلومات اللعبة من رابط ----------
def import_page_url(self, p, url):
    url = (url or "").strip()
    if url and not re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}(/|$)", url, re.I):
        QtWidgets.QMessageBox.information(self, "رابط غير صحيح", "الصق رابط صفحة اللعبة كاملاً، مثل:\n"
                                          "https://store.steampowered.com/app/123456\nhttps://dev.itch.io/game")
        return
    e = lib_get(p) or {}
    # نحذف الصور المجلوبة تلقائياً سابقاً (لا الصور التي اخترتها أنت) لتُجلب من الرابط الجديد
    for f in (_art_path(p, "_media.json"), _art_path(p, "_wide.jpg"), hero_path(p), auto_cover_path(p)):
        try:
            os.remove(f)
        except OSError:
            pass
    lib_set(p, page_url=url or None, media_tried2=0, wide_tried2=0, cover_tried=0)
    self.statusBar().showMessage("⏳ جاري جلب معلومات اللعبة وصورها من الرابط..." if url else "أُلغي الرابط", 8000)

    def job():
        ent = dict(lib_get(p) or e)
        err = None
        try:
            m = game_media(ent, allow_net=True)
            if url and not m and ent.get("_page_login"):
                def ask_login():
                    if self.f95_login_dialog(ent.get("_page_err")):
                        self.import_page_url(p, url)
                self.bridge.ui.emit(ask_login)
                return
            if url and not m:
                err = "لم أستطع قراءة معلومات من هذه الصفحة."
                if ent.get("_page_err"):
                    pe = ent["_page_err"]  # رسالتنا العربية كما هي (friendly_error يحوّل أي 403 إلى «مفتاح API»)
                    err += "\n\nالسبب: " + (pe if has_arabic(pe) else friendly_error(Exception(pe)))
                ent.pop("_page_err", None)
            find_wide(ent, allow_net=True)
            find_hero(ent, allow_net=True)
            find_cover(ent, allow_net=True)
            lib_set(p, media_tried2=time.time(), wide_tried2=time.time(), cover_tried=time.time())
        except Exception as ex:  # noqa
            err = friendly_error(ex)

        def done():
            if err:
                QtWidgets.QMessageBox.warning(self, "استيراد معلومات اللعبة", err)
            else:
                self.statusBar().showMessage("✔ استُوردت معلومات اللعبة وصورها", 6000)
            self.refresh_library()
            if self.game_path == p:
                self.open_game(p)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

# ---------------- الحسابات ----------------
def accounts_refresh(self):
    """يحدّث حالة الحسابات في الإعدادات (يتحقق من الإنترنت في الخلفية)."""
    rows = getattr(self, "acct_rows", None) or {}
    for kind, (st, b) in rows.items():
        acc = store_account(kind)
        try:
            t_ = ("⏳ جاري التحقق..." if kind in ("f95", "itch") else
                  "✔ متصل" + (" باسم: %s" % acc["name"] if acc.get("name") else "")) if acc else "غير مرتبط"
            if kind == "steam" and acc and sys.platform == "darwin":  # الدخول الموحّد: حالة تحميل ألعاب ويندوز
                t_ += "\nتحميل ألعاب ويندوز: " + ("جاهز" if steamcmd_user() else "يطلب الدخول عند أول تحميل")
            st.setText(t_)
            b.setText("تسجيل الخروج" if acc else "ربط الحساب")
        except RuntimeError:
            return
    c = load_cfg()

    def job():
        res = {}
        if c.get("f95_cookie"):
            try:
                n = f95_whoami()
                res["f95"] = "✔ متصل باسم: %s" % n if n else "⚠ انتهت الجلسة، سجّل الدخول من جديد"
            except Exception as ex:  # noqa
                _diag("F95 whoami: %r" % ex)
                res["f95"] = "⚠ " + (("لا يمكن الوصول إلى f95zone.to من شبكتك الآن (قد يكون محجوباً لديك، "
                                      "جرّب مع VPN). جلسة الدخول ما زالت محفوظة.")
                                     if re.search(r"nodename|servname|getaddrinfo|Name or service|reset by peer", str(ex))
                                     else friendly_error(ex))
        if c.get("itch_key"):
            try:
                n = itch_whoami()
                res["itch"] = "✔ متصل باسم: %s" % n if n else "⚠ المفتاح غير صالح"
            except Exception as ex:  # noqa
                res["itch"] = "⚠ المفتاح غير صالح أو تعذر الاتصال: %s" % friendly_error(ex)

        def apply():
            for k, t in res.items():
                try:
                    rows[k][0].setText(t)
                except (RuntimeError, KeyError):
                    pass
        self.bridge.ui.emit(apply)
    if c.get("f95_cookie") or c.get("itch_key"):
        threading.Thread(target=job, daemon=True).start()

def account_toggle(self, kind):
    """زر الحساب في الإعدادات: ربط أو تسجيل خروج."""
    if store_account(kind):
        if QtWidgets.QMessageBox.question(self, STORE_NAMES[kind], "تسجيل الخروج من %s في البرنامج؟\n" % STORE_NAMES[kind]
                                          + ("يشمل قائمة الألعاب وتحميل ألعاب ويندوز معاً.\n" if kind == "steam" else "")
                                          + "ألعابك المثبتة تبقى كما هي.") != \
                QtWidgets.QMessageBox.StandardButton.Yes:
            return
        store_logout(kind)
        self.acct_info.pop(kind, None)
        self.accounts_after_link()
    else:
        self.store_link_dialog(kind)

def accounts_after_link(self):
    try:
        self.accounts_refresh()
    except (RuntimeError, AttributeError):
        pass
    self.accounts_check(force=True)
    if getattr(self, "shop_list", None) is not None:
        self.shop_after_link()
    if getattr(self, "stores_list", None) is not None:
        self.stores_build_chips()
        self.stores_populate()

def f95_login_dialog(self, why="", manual=False):
    """نافذة تسجيل الدخول إلى F95zone. يكتب المستخدم بياناته بنفسه، ونحفظ كوكي الجلسة فقط.
    إن توفّر المتصفح المدمج: صفحة الدخول الرسمية (تتجاوز الكابتشا والتحقق بخطوتين لأنك من يحلّها)."""
    if not manual and web_engine() is not None:
        # دخول واحد فقط: نافذة متجر F95zone نفسها تفتح صفحة الدخول، وبعد الدخول تبقى مفتوحة على المتجر
        self.open_f95_store("https://f95zone.to/login/?_xfRedirect=" + urllib.parse.quote(F95_STORE, safe=""))
        return False
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("تسجيل الدخول إلى F95zone")
    d.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    d.setMinimumWidth(460)
    lay = QtWidgets.QVBoxLayout(d)
    info = QtWidgets.QLabel((why + "\n\n" if why else "") +
                            "سجّل دخولك بحسابك في F95zone مرة واحدة، فيحفظ البرنامج جلسة الدخول فقط "
                            "(لا يحفظ كلمة المرور) ليجلب صور ألعابك من الموقع.")
    info.setWordWrap(True)
    lay.addWidget(info)
    form = QtWidgets.QFormLayout()
    u = QtWidgets.QLineEdit()
    u.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
    pw = QtWidgets.QLineEdit()
    pw.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    pw.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
    form.addRow("اسم المستخدم أو البريد:", u)
    form.addRow("كلمة المرور:", pw)
    lay.addLayout(form)
    alt = QtWidgets.QLabel("أو إن كان حسابك عليه تحقق بخطوتين: انسخ قيمة الكوكي <b>xf_user</b> من متصفحك "
                           "(أدوات المطور ← Storage/Application ← Cookies ← f95zone.to) والصقها هنا:")
    alt.setWordWrap(True)
    lay.addWidget(alt)
    ck = QtWidgets.QLineEdit()
    ck.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
    ck.setPlaceholderText("xf_user=...")
    lay.addWidget(ck)
    msg = QtWidgets.QLabel("")
    msg.setWordWrap(True)
    msg.setStyleSheet("color:%s" % colors["bad"])
    lay.addWidget(msg)
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                    QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("دخول")
    bb.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
    lay.addWidget(bb)
    bb.rejected.connect(d.reject)

    def go():
        msg.setText("")
        try:
            if ck.text().strip():
                f95_set_cookie(ck.text())
            elif u.text().strip() and pw.text():
                msg.setText("⏳ جاري تسجيل الدخول...")
                QtWidgets.QApplication.processEvents()
                f95_login(u.text().strip(), pw.text())
            else:
                msg.setText("اكتب اسم المستخدم وكلمة المرور، أو الصق الكوكي.")
                return
            pw.clear()
            d.accept()
        except Exception as ex:  # noqa
            pw.clear()
            msg.setText(str(ex) if re.search(r"[\u0600-\u06FF]", str(ex)) else friendly_error(ex))
    bb.accepted.connect(go)
    return d.exec() == QtWidgets.QDialog.DialogCode.Accepted

def import_page_url_ask(self, p):
    e = lib_get(p) or {}
    url, ok = QtWidgets.QInputDialog.getText(self, "رابط صفحة اللعبة",
                                             "الصق رابط صفحة اللعبة (F95zone أو Steam أو itch.io أو GOG أو أي موقع):",
                                             text=e.get("page_url") or "")
    if ok:
        self.import_page_url(p, url)

# ---------- أسماء الشخصيات ----------
def save_names_ui(self, p):
    try:
        names_save(p, [[en, ed.text().strip()] for en, ed in self._name_edits])
        self.statusBar().showMessage("✔ حُفظت الأسماء", 3000)
    except RuntimeError:
        pass

def apply_names_ui(self, p):
    if not self.game_closed_ok(p):
        return
    if getattr(self, "_name_edits", None):
        self.save_names_ui(p)
    old = names_applied(p)
    if old is None:
        old = getattr(self, "_names_orig", {}) if getattr(self, "_names_orig_for", None) == p else {}
    self.statusBar().showMessage("⏳ تطبيق الأسماء على الترجمات…")

    def job():
        try:
            n = names_apply(p, old)
            res = (n, None)
        except Exception as ex:  # noqa
            res = (0, ex)

        def done():
            n, ex = res
            if ex is not None:
                QtWidgets.QMessageBox.warning(self, "تطبيق الأسماء", friendly_error(ex))
                return
            self.statusBar().showMessage("✔ تغيّرت الأسماء في %d نص — جاري تطبيقها على اللعبة…" % n, 8000)
            self.start_job(p)  # يعيد كتابة ملفات اللعبة من الترجمات المحفوظة (بدون ترجمة جديدة)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def detect_names_ui(self, p):
    self.statusBar().showMessage("جاري اكتشاف أسماء الشخصيات...", 10000)

    def job():
        try:
            info = detect_game(p)
            proj = None
            if info.get("engine") == "rpgmaker":
                proj = Project()
                for f in info.get("files") or []:
                    h = handler_for(f)
                    if h and os.path.isfile(f):
                        try:
                            proj.files.append({"entries": h.extract(f)})
                        except Exception:  # noqa
                            pass
            before = len(names_load(p))
            pairs = ensure_names(info, proj, dict(cfg, auto_names=True))
            msg = "✔ وُجد %d اسم جديد" % (len(pairs) - before) if len(pairs) > before else "لم أجد أسماء جديدة"
        except Exception as ex:  # noqa
            msg = "تعذر اكتشاف الأسماء: %s" % friendly_error(ex)
        self.bridge.ui.emit(lambda: (self.statusBar().showMessage(msg, 6000),
                                     self.game_path == p and self.open_game(p)))
    threading.Thread(target=job, daemon=True).start()

# ---------- إدارة صور معرض اللعبة ----------
def _media_reopen(self, p):
    QtCore.QTimer.singleShot(0, lambda: self.game_path == p and self.open_game(p))

def media_add(self, p):
    import hashlib
    import shutil
    fs, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "اختر صوراً لمعرض اللعبة", os.path.expanduser("~"),
                                                   "صور (*.png *.jpg *.jpeg *.webp *.gif *.bmp)")
    if not fs:
        return
    d = os.path.join(COVER_DIR, "user")
    os.makedirs(d, exist_ok=True)
    tag = hashlib.md5(os.path.abspath(p).encode("utf-8")).hexdigest()[:12]
    extra = list((lib_get(p) or {}).get("media_extra") or [])
    for k, f in enumerate(fs):
        dst = os.path.join(d, "%s_%d_%d%s" % (tag, int(time.time()), k, os.path.splitext(f)[1].lower() or ".jpg"))
        try:
            shutil.copyfile(f, dst)
            extra.append(dst)
        except OSError:
            pass
    lib_set(p, media_extra=extra)
    self.statusBar().showMessage("✔ أُضيفت %d صورة إلى المعرض" % len(fs), 5000)
    self._media_reopen(p)

def media_hide(self, p, it):
    e = lib_get(p) or {}
    key = it.get("key")
    if it.get("user"):
        lib_set(p, media_extra=[x for x in (e.get("media_extra") or []) if x != key])
        for k_ in ("hero", "wide"):
            if e.get(k_) == key:
                lib_set(p, **{k_: None})
        try:
            os.remove(key)
        except OSError:
            pass
    else:
        lib_set(p, media_hidden=list(dict.fromkeys(list(e.get("media_hidden") or []) + [key])))
    self.statusBar().showMessage("✔ حُذفت الصورة من المعرض", 5000)
    self._media_reopen(p)

def media_unhide(self, p):
    lib_set(p, media_hidden=[])
    self._media_reopen(p)

def _media_local(self, it):
    """مسار الصورة كاملة على الجهاز (تُنزَّل إن لزم)."""
    f = it.get("full_local")
    if f and os.path.isfile(f):
        return f
    if it.get("full"):
        return fetch_media_file(it["full"])
    return it.get("thumb_local")

def media_set(self, p, it, kind):
    import hashlib
    import shutil

    def job():
        src = self._media_local(it)
        if not src:
            self.bridge.ui.emit(lambda: self.statusBar().showMessage("تعذر تنزيل الصورة", 5000))
            return
        d = os.path.join(COVER_DIR, "user")
        os.makedirs(d, exist_ok=True)
        tag = hashlib.md5(os.path.abspath(p).encode("utf-8")).hexdigest()[:12]
        dst = os.path.join(d, "%s_%s_%d%s" % (tag, kind, int(time.time()), os.path.splitext(src)[1] or ".jpg"))
        shutil.copyfile(src, dst)
        old = (lib_get(p) or {}).get(kind)

        def apply():
            lib_set(p, **{kind: dst})
            if old and os.path.dirname(old) == d and old not in ((lib_get(p) or {}).get("media_extra") or []):
                try:
                    os.remove(old)
                except OSError:
                    pass
            self.statusBar().showMessage("✔ تم تعيين " + ("صورة الخلفية" if kind == "hero" else "صورة البطاقة"), 5000)
            if kind == "wide" and self.tiles.get(p):
                self.tiles[p].set_cover(dst)
            self._media_reopen(p)
        self.bridge.ui.emit(apply)
    threading.Thread(target=job, daemon=True).start()

def media_save(self, it):
    import shutil

    def job():
        src = self._media_local(it)
        self.bridge.ui.emit(lambda: ask(src))

    def ask(src):
        if not src:
            return
        dst, _ = QtWidgets.QFileDialog.getSaveFileName(self, "حفظ الصورة", os.path.join(
            os.path.expanduser("~"), "Downloads", os.path.basename(src)))
        if dst:
            shutil.copyfile(src, dst)
            self.statusBar().showMessage("✔ حُفظت الصورة", 5000)
    threading.Thread(target=job, daemon=True).start()

def video_fallback(self, url, store=None, retry=None):
    """تشغيل المقطع من مصدره مباشرة دون تنزيل أي إضافة: Safari على ماك (يشغّل مقاطع Steam فوراً)،
            وصفحة اللعبة في المتجر على الأنظمة الأخرى."""
    import subprocess
    if sys.platform == "darwin" and url:
        try:
            subprocess.Popen(["open", "-a", "Safari", url])
            self.statusBar().showMessage("▶ يُشغَّل المقطع في Safari مباشرة من Steam", 6000)
            return
        except Exception:  # noqa
            pass
    QtGui.QDesktopServices.openUrl(QtCore.QUrl(store if (store and ".m3u8" in (url or "")) else url))
    self.statusBar().showMessage("▶ فُتح المقطع في المتصفح", 6000)

def install_runtime_ui(self, installer, what, first_msg, then=None, title="تشغيل بدون Wine", optional=False):
    if getattr(self, "_nw_busy", False):
        return
    self._nw_busy = True
    dlg = QtWidgets.QProgressDialog(first_msg, None, 0, 0, self)
    dlg.setWindowTitle(title)
    dlg.setMinimumWidth(460)
    dlg.setCancelButton(None)
    dlg.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
    dlg.show()

    def ui(fn):
        self.bridge.ui.emit(fn)

    def prog(a, b):
        if b:
            ui(lambda: (dlg.setRange(0, 100), dlg.setValue(int(a * 100 / b)),
                        dlg.setLabelText("⏳ تحميل %s: %d / %d ميغابايت" % (what, a >> 20, b >> 20))))

    def step(t):
        ui(lambda: (dlg.setRange(0, 0), dlg.setLabelText(t)))

    def done(err):
        self._nw_busy = False
        dlg.close()
        if err and optional:
            # مكوّن إضافي (مثل أصوات MIDI) لم يُثبَّت: لا نحجب اللعبة بنافذة، تعمل بدونه وإشعار يقول ذلك
            self.toast("تعمل بدون %s" % what, err, "warn", [], 9000)
            if then:
                then()
        elif err:
            QtWidgets.QMessageBox.warning(self, title, err + "\n\nتأكد من الاتصال بالإنترنت ثم حاول مرة أخرى.")
        elif then:
            then()

    def job():
        try:
            installer(prog, step)
            ui(lambda: done(None))
        except Exception as e:  # noqa
            ui(lambda m=str(e): done(m))
    threading.Thread(target=job, daemon=True).start()

def wine_doctor_ui(self):
    """نافذة فحص وإصلاح Wine خطوة بخطوة."""
    mac = sys.platform == "darwin"
    wine, app = find_wine()
    if not wine and not mac:
        QtWidgets.QMessageBox.information(self, "Wine", "ثبّت Wine من مدير الحزم في توزيعتك، ثم أعد المحاولة.\n"
                                          "على Steam Deck الأسهل تشغيل ألعاب ويندوز عبر Steam (Proton).")
        return
    if not wine and QtWidgets.QMessageBox.question(
            self, "تثبيت Wine", "Wine غير مثبت. تحميل Wine Staging %s الرسمي وتثبيته الآن؟\n"
                               "(حوالي 200 ميغابايت، يُثبَّت في مجلد Applications الخاص بك)" % WINE_TAG) \
            != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    gst = False
    if wine_needs_gst():
        gst = QtWidgets.QMessageBox.question(
            self, "GStreamer", "Wine على الماك يحتاج GStreamer لتشغيل الفيديو والصوت في كثير من الألعاب، "
                               "وغيابه سبب شائع للأخطاء.\nتثبيته الآن؟ (سيطلب النظام كلمة المرور)") \
            == QtWidgets.QMessageBox.StandardButton.Yes
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("تثبيت / إصلاح Wine")
    d.resize(640, 460)
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("فحص Wine وإصلاحه", "h2"))
    steps = QtWidgets.QListWidget()
    v.addWidget(steps, 1)
    pb = ProgressLine(3)
    pb.setRange(0, 0)
    v.addWidget(pb)
    logw = QtWidgets.QPlainTextEdit()
    logw.setReadOnly(True)
    logw.setMaximumHeight(110)
    v.addWidget(logw)
    row = QtWidgets.QHBoxLayout()
    cp = button("نسخ التقرير", None, lambda: QtWidgets.QApplication.clipboard().setText(
        "\n".join(steps.item(i).text() for i in range(steps.count())) + "\n\n" + logw.toPlainText()))
    row.addWidget(cp)
    row.addStretch(1)
    close = button("إغلاق", "accent", d.accept)
    close.setEnabled(False)
    row.addWidget(close)
    v.addLayout(row)

    def ui(fn):
        self.bridge.ui.emit(fn)

    def step(t):
        ui(lambda: (steps.addItem(t), steps.scrollToBottom()))

    def log(t):
        ui(lambda: logw.appendPlainText(t))

    def prog(a, b):
        if b:
            ui(lambda: (pb.setRange(0, 100), pb.setValue(int(a * 100 / b))))

    def job():
        try:
            rep_ = wine_doctor(step, log, install_wine=True, install_gst=gst, progress=prog)
            ok = rep_ and all(r[1] for r in rep_ if r[0] != "GStreamer")
        except Exception as e:  # noqa
            rep_, ok = [], False
            step("✘ خطأ: %s" % e)

        def done():
            pb.setRange(0, 1)
            pb.setValue(1)
            close.setEnabled(True)
            steps.addItem("")
            steps.addItem("✅ Wine جاهز لتشغيل الألعاب." if ok else
                          "⚠ بقيت مشكلة — انسخ التقرير وأرسله لي.")
            if hasattr(self, "runner_found"):
                self.update_runner_status()
        ui(done)
    threading.Thread(target=job, daemon=True).start()
    d.exec()

def proton_combo(self, cur=None):
    """قائمة منسدلة بنسخ Proton المثبتة (لينكس وستيم دك)؛ القيمة = اسم النسخة. الافتراضية أحدث نسخة مستقرة."""
    cb = QtWidgets.QComboBox()
    cb.setObjectName("protonVer")
    for pv in find_protons():
        where = "Steam" if pv["kind"] == "steam" else "مثبّت يدوياً"
        if pv["sd"]:
            where += " · بطاقة SD"
        cb.addItem("%s   —   %s" % (pv["name"], where), pv["name"])
    if cb.count():
        cb.setItemText(0, cb.itemText(0) + " · الافتراضية")
    cb.setCurrentIndex(max(0, cb.findData(cur)))
    return cb

def choose_runner(self, p, for_launch):
    """نافذة اختيار التطبيق الذي يشغّل ألعاب ويندوز. يعيد True إذا اختار المستخدم."""
    e = lib_get(p) or {}
    found = detect_runners()
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("تشغيل لعبة ويندوز")
    d.setMinimumWidth(460)
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("«%s» لعبة ويندوز." % e.get("name", ""), "h2"))
    v.addWidget(label("اختر التطبيق الذي تريد تشغيلها به على هذا الجهاز:", "muted", True))
    grp = QtWidgets.QButtonGroup(d)
    opts = []
    cur = e.get("runner") or cfg.get("win_runner", "")
    for k, t in WIN_RUNNERS[1:]:
        if k == "custom":
            continue
        ok = k in found or k == "builtin"  # المدمج يُجهَّز تلقائياً عند أول تشغيل
        rb = QtWidgets.QRadioButton(t + ("" if k in found else (
            "   (غير مثبت — ثبّته من Steam)" if k == "proton" else
            "   (يُجهَّز تلقائياً أول مرة)" if k == "builtin" else "   (غير مثبت)")))
        rb.setObjectName("runner_" + k)
        rb.setEnabled(ok)
        rb.setChecked(k == cur and ok)
        grp.addButton(rb)
        v.addWidget(rb)
        opts.append((rb, k, None))
        if k == "proton" and k in found:  # نسخة Proton: قائمة منسدلة تحت الخيار، تعمل حين يُختار
            pcb = self.proton_combo(e.get("proton") or cfg.get("win_proton"))
            pcb.setEnabled(rb.isChecked())
            rb.toggled.connect(pcb.setEnabled)
            v.addWidget(pcb)
            v.addWidget(label("لكل لعبة مجلد Proton خاص بها (حفظها وإعداداتها).", "muted", True))
        if k == "builtin":
            v.addWidget(label("مجاني ومدمج: DirectX 9 و10 و11، وكل لعبة لها بيئة خاصة. "
                              "ألعاب DirectX 12 تحتاج GameHub أو CrossOver.", "muted", True))
    app_path = [e.get("runner_app") or cfg.get("win_runner_app") or ""]
    rc = QtWidgets.QRadioButton("تطبيق آخر: " + (os.path.basename(app_path[0]) or "اختر..."))
    rc.setChecked(cur == "custom")
    grp.addButton(rc)
    v.addWidget(rc)

    def pick_app():
        start = "/Applications" if sys.platform == "darwin" else os.path.expanduser("~")
        f, _ = QtWidgets.QFileDialog.getOpenFileName(d, "اختر التطبيق", start, "تطبيقات (*.app);;كل الملفات (*)")
        if f:
            app_path[0] = f
            rc.setText("تطبيق آخر: " + os.path.basename(f))
            rc.setChecked(True)
    rc.clicked.connect(lambda *_: (not app_path[0]) and pick_app())
    v.addWidget(button("📂 اختيار تطبيق آخر...", "link", pick_app))
    if not WINE_HIDDEN:
        v.addWidget(button("🍷 تثبيت / إصلاح Wine...", "link", lambda: (d.reject(), self.wine_doctor_ui())))
    v.addSpacing(6)
    scope_all = QtWidgets.QRadioButton("استخدمه لكل ألعاب ويندوز")
    scope_one = QtWidgets.QRadioButton("لهذه اللعبة فقط")
    (scope_one if e.get("runner") else scope_all).setChecked(True)
    sg = QtWidgets.QButtonGroup(d)
    sg.addButton(scope_all)
    sg.addButton(scope_one)
    v.addWidget(scope_all)
    v.addWidget(scope_one)
    if not found:
        v.addWidget(label("لم أجد Proton أو CrossOver أو Wine على جهازك. ثبّت أحدها أو اختر تطبيقاً آخر."
                          if IS_LINUX else "لم أجد GameHub أو CrossOver أو Wine على جهازك. ثبّت أحدها أو اختر تطبيقاً آخر.",
                          "muted", True))
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                    | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("▶ تشغيل" if for_launch else "حفظ")
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return False
    choice = None
    for rb, k, _ in opts:
        if rb.isChecked():
            choice = k
    if rc.isChecked():
        if not app_path[0]:
            return False
        choice = "custom"
    if not choice:
        return False
    pver = d.findChild(QtWidgets.QComboBox, "protonVer")
    pver = pver.currentData() if (pver is not None and choice == "proton") else None
    if scope_all.isChecked():
        cfg["win_runner"] = choice
        if choice == "custom":
            cfg["win_runner_app"] = app_path[0]
        if pver:
            cfg["win_proton"] = pver
        save_cfg(cfg)
        lib_set(p, runner=None, runner_app=None, proton=None)
        if hasattr(self, "runner"):
            self.runner.setCurrentIndex(max(0, self.runner.findData(choice)))
            if pver and getattr(self, "proton_ver", None) is not None:
                self.proton_ver.setCurrentIndex(max(0, self.proton_ver.findData(pver)))
            self.update_runner_status()
    else:
        lib_set(p, runner=choice, runner_app=app_path[0] if choice == "custom" else None, proton=pver)
    self.statusBar().showMessage("✔ ستُشغَّل ألعاب ويندوز عبر " + runner_name(choice, lib_get(p), cfg), 6000)
    return True

# ---------- SteamGridDB ----------
def ask_sgdb_key(self):
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("مفتاح SteamGridDB")
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("SteamGridDB فيه أغلفة وأيقونات لآلاف الألعاب. يحتاج مفتاحاً مجانياً:", None, True))
    v.addWidget(label("1) سجّل الدخول في الموقع (بحساب Steam مثلاً)\n2) افتح صفحة المفتاح واضغط Generate\n3) الصق المفتاح هنا", "muted"))
    v.addWidget(button("🔗 فتح صفحة المفتاح", "link", lambda: self.open_url(SGDB_KEY_URL)))
    ed = QtWidgets.QLineEdit(cfg.get("sgdb_key", ""))
    ed.setPlaceholderText("الصق مفتاح SteamGridDB هنا")
    v.addWidget(ed)
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                    | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    if d.exec() == QtWidgets.QDialog.DialogCode.Accepted and ed.text().strip():
        cfg["sgdb_key"] = ed.text().strip()
        save_cfg(cfg)
        if hasattr(self, "sgdb_e"):
            self.sgdb_e.setText(cfg["sgdb_key"])
        return True
    return False

def pick_cover_sgdb(self, p):
    """نافذة اختيار غلاف أو أيقونة من SteamGridDB."""
    if not cfg.get("sgdb_key") and not self.ask_sgdb_key():
        return
    e = lib_get(p) or {}
    key = cfg["sgdb_key"]
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("اختيار غلاف من SteamGridDB")
    d.resize(980, 700)
    v = QtWidgets.QVBoxLayout(d)
    top = QtWidgets.QHBoxLayout()
    q = QtWidgets.QLineEdit(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", e.get("name", "")))
    q.setPlaceholderText("اسم اللعبة بالإنجليزية")
    top.addWidget(q, 1)
    sb = button("🔍 بحث", "accent")
    top.addWidget(sb)
    v.addLayout(top)
    mid = QtWidgets.QHBoxLayout()
    games = QtWidgets.QListWidget()
    games.setMaximumWidth(260)
    mid.addWidget(games)
    right = QtWidgets.QVBoxLayout()
    kind = QtWidgets.QComboBox()
    for k, t in [("grids", "أغلفة طولية"), ("icons", "أيقونات"), ("heroes", "صور عريضة"), ("logos", "شعارات")]:
        kind.addItem(t, k)
    right.addWidget(kind)
    grid = QtWidgets.QListWidget()
    grid.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
    grid.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
    grid.setMovement(QtWidgets.QListView.Movement.Static)
    grid.setIconSize(QtCore.QSize(150, 225))
    grid.setSpacing(8)
    right.addWidget(grid, 1)
    mid.addLayout(right, 1)
    v.addLayout(mid, 1)
    status = label("", "muted")
    v.addWidget(status)
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                    | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText("✔ استخدام الصورة المحددة")
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    tdir = os.path.join(CACHE_DIR, "sgdb_thumbs")
    gen = [0]

    def run(fn, done):
        def job():
            try:
                r, err = fn(), None
            except Exception as ex:  # noqa
                r, err = None, str(ex)
            self.bridge.ui.emit(lambda: done(r, err))
        threading.Thread(target=job, daemon=True).start()

    def do_search():
        status.setText("⏳ جاري البحث...")
        games.clear()
        grid.clear()

        def find():
            res = sgdb_search(q.text(), key)
            steam_id = None
            if e.get("appid"):
                try:
                    steam_id = sgdb_game_by_steam(e["appid"], key)
                except Exception:  # noqa
                    steam_id = None
            return res, steam_id

        def done(r, err):
            if err:
                status.setText("✘ " + err[:150] + ("  — تأكد من المفتاح" if "401" in err or "403" in err else ""))
                return
            res, steam_id = r
            if steam_id and all(g["id"] != steam_id for g in res):
                res = [{"id": steam_id, "name": e.get("name", ""), "year": ""}] + res
            sure = None  # اللعبة التي نتأكد أنها هي: رقم Steam، أو اختيارك السابق، أو اسم مطابق تماماً
            for g in res:
                mark = ""
                if steam_id and g["id"] == steam_id:
                    mark = "✔ Steam  "
                elif e.get("sgdb_ok") and g["id"] == e.get("sgdb_id"):
                    mark = "✔ "
                it = QtWidgets.QListWidgetItem(mark + g["name"] + (" (%s)" % g["year"] if g["year"] else ""))
                it.setData(Qt.ItemDataRole.UserRole, g["id"])
                games.addItem(it)
                if sure is None and (mark or sgdb_name_match(g["name"], e.get("name", ""))):
                    sure = games.count() - 1
            if not games.count():
                status.setText("لا نتائج — جرّب اسماً آخر")
            elif sure is not None:
                games.setCurrentRow(sure)
            else:
                status.setText("%d نتيجة — لم أجد اسماً مطابقاً تماماً: اختر لعبتك الصحيحة من القائمة" % games.count())
        run(find, done)

    def load_images(*_):
        it = games.currentItem()
        if not it:
            return
        gid, k = it.data(Qt.ItemDataRole.UserRole), kind.currentData()
        gen[0] += 1
        my = gen[0]
        grid.clear()
        status.setText("⏳ جاري تحميل الصور...")
        big = k in ("heroes", "logos")
        grid.setIconSize(QtCore.QSize(300, 100) if big else (QtCore.QSize(128, 128) if k == "icons" else QtCore.QSize(150, 225)))

        def done(imgs, err):
            if my != gen[0]:
                return
            if err:
                status.setText("✘ " + err[:150])
                return
            status.setText("%d صورة — اختر واحدة ثم اضغط «استخدام»" % len(imgs) if imgs else "لا توجد صور من هذا النوع")
            for n, im in enumerate(imgs[:60]):
                li = QtWidgets.QListWidgetItem("%sx%s" % (im["width"], im["height"]))
                li.setData(Qt.ItemDataRole.UserRole, im["url"])
                grid.addItem(li)

                def thumb(im=im, li=li):
                    import hashlib
                    fp = os.path.join(tdir, hashlib.md5(im["thumb"].encode()).hexdigest() + os.path.splitext(im["thumb"])[1][:5])
                    if not os.path.exists(fp):
                        download(im["thumb"], fp, timeout=20, curl_timeout=40)
                    return fp

                def set_icon(fp, err, li=li):
                    if fp and my == gen[0]:
                        try:
                            li.setIcon(QtGui.QIcon(fp))
                        except RuntimeError:
                            pass
                run(thumb, set_icon)
        run(lambda: sgdb_images(gid, key, k), done)
    sb.clicked.connect(lambda *_: do_search())
    q.returnPressed.connect(do_search)
    games.currentItemChanged.connect(load_images)
    kind.currentIndexChanged.connect(load_images)
    grid.itemDoubleClicked.connect(lambda *_: d.accept())
    do_search()
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted or not grid.currentItem():
        return
    url = grid.currentItem().data(Qt.ItemDataRole.UserRole)
    import hashlib
    dst = os.path.join(COVER_DIR, "sgdb_" + hashlib.md5(p.encode("utf-8")).hexdigest()[:12]
                       + (os.path.splitext(url)[1][:5] or ".png"))
    try:
        download(url, dst, timeout=60)
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "SteamGridDB", "تعذر تحميل الصورة: %s" % ex)
        return
    gi = games.currentItem()
    field = {"heroes": "hero", "logos": "logo"}.get(kind.currentData(), "cover")
    lib_set(p, **{field: dst, "sgdb_id": gi.data(Qt.ItemDataRole.UserRole) if gi else e.get("sgdb_id"),
                  "sgdb_ok": True})
    if getattr(self, "game_path", None) == p and self.pages.currentIndex() == 4:
        self.open_game(p)
    self.refresh_library()
    self.statusBar().showMessage("✔ تم تغيير الصورة", 5000)

def rename_game(self, p):
    e = lib_get(p) or {}
    name, ok = QtWidgets.QInputDialog.getText(self, "إعادة التسمية", "اسم اللعبة:", text=e.get("name", ""))
    if ok and name.strip():
        lib_set(p, name=name.strip(), name_user=True)  # لا يغيّره التنظيف التلقائي
        self.refresh_library()


