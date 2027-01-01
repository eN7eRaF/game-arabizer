# @arabizer-part indent=8
# ================= التنزيلات في صفحة العمليات: إيقاف مؤقت، استئناف، إلغاء، تحديث، إعادة تثبيت =================
def dl_boot(self):
    """عند فتح البرنامج: ما كان يتنزّل حين أُغلق يصير «موقوفاً» (الملف الجزئي باقٍ ويُستأنف من حيث توقف)."""
    if getattr(self, "dl_ready", False):
        return
    self.dl_ready = True
    dl_game_busy[0] = self.store_game_busy
    self.dl_active = None      # مفتاح التنزيل الجاري
    self.dl_stop_ev = None
    self.dl_cancel_after = set()
    self.dl_prog = {}          # مفتاح ← (المحمّل، الكل، السرعة بايت/ث)
    self.dl_busy_ops = set()   # إعادة تثبيت أو فحص تحديث يعمل الآن
    for j in dl_jobs():
        if j.get("status") in ("downloading", "installing", "queued"):
            dl_update(j["key"], status="paused")
    self.dlw_timer = QtCore.QTimer(self)
    self.dlw_timer.timeout.connect(self.dl_watch_browser)
    self.dlw_timer.timeout.connect(self.dl_app_watch)
    self.dlw_timer.start(3000)


def store_dl_start(self, g, opts=None):
    """زر «تحميل» في صفحة المنصات: يضيف للقائمة ويبدأ إن لم يكن تنزيل آخر يعمل. لعبة itch فيها أكثر من ملف
    (أجزاء I / II / III أو نسخ متعددة): تختار ما تريد، وكل جزء يُثبَّت في مجلده."""
    self.dl_boot()
    ups = []
    if g.get("store") == "itch":
        QtWidgets.QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            q = ("?download_key_id=%s" % g["dl_key"]) if g.get("dl_key") else ""
            ups = itch_upload_choices((itch_api("games/%s/uploads%s" % (g["id"], q)) or {}).get("uploads"))
        except Exception:  # noqa
            ups = []
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
    picks = [None]
    if len(ups) > 1:
        picks = self.dl_pick_uploads(g, ups)
        if not picks:
            return
    for up in picks:
        dl_enqueue(g, up, opts)
    self._dl_after_enqueue(g)


def dl_pick_uploads(self, g, ups):
    """نافذة اختيار ملفات اللعبة (الأجزاء / النسخ). يعيد قائمة الملفات المختارة."""
    d = QtWidgets.QDialog(self)
    d.setWindowTitle(g["title"])
    d.setMinimumWidth(520)
    v = QtWidgets.QVBoxLayout(d)
    v.addWidget(label("لهذه اللعبة أكثر من ملف — اختر ما تريد تنزيله (كل جزء يُثبَّت في مجلده):", None, True))
    boxes = []
    for i, u in enumerate(ups):
        pl = sorted(_itch_plats(u))
        sz = u.get("size") or 0
        ext = u.get("storage") == "external"
        txt = "%s   •   %s%s" % (u.get("display_name") or u.get("filename") or u["id"],
                                 "/".join(STORE_OS.get(x, x) for x in pl) or "—",
                                 ("   •   %s" % fmt_size(sz)) if sz else "")
        if ext:
            txt += "   •   🔗 %s" % (u.get("host") or "رابط خارجي").replace("www.", "")
        cb = QtWidgets.QCheckBox(txt)
        cb.setChecked(i == 0)
        v.addWidget(cb)
        boxes.append((cb, u))
    if any(u.get("storage") == "external" for u in ups):
        v.addWidget(label("🔗 الملفات الخارجية: تُنزَّل مباشرة من Google Drive و MediaFire و Pixeldrain و Dropbox؛ "
                          "وغيرها (مثل Mega) يُفتح في المتصفح ويلتقطه البرنامج من مجلد التنزيلات تلقائياً.", "muted", True))
    row = QtWidgets.QHBoxLayout()
    row.addStretch(1)
    row.addWidget(button("إلغاء", None, d.reject))
    row.addWidget(button("⬇ تنزيل المختار", "pillBtn", d.accept))
    v.addLayout(row)
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return []
    return [u for cb, u in boxes if cb.isChecked()]


def _dl_after_enqueue(self, g):
    self.stores_busy.add(g["key"])
    self.lib_touch(g["key"])
    self.dl_kick()
    self.toast("⬇ " + g["title"], "أُضيفت إلى التنزيلات: يمكنك إيقافها مؤقتاً واستئنافها من صفحة «التنزيلات».",
               actions=(("عرض التنزيلات", lambda: self.open_downloads()),))
    self.ops_refresh()


def dl_kick(self):
    """يبدأ أول تنزيل منتظر (واحد في كل مرة حتى لا تتقاسم الألعاب سرعة الإنترنت)."""
    self.dl_boot()
    if self.dl_active:
        return
    nxt = next((j for j in dl_jobs() if j.get("status") == "queued"), None)
    if not nxt:
        return
    key = nxt["key"]
    self.dl_active = key
    ev = threading.Event()
    self.dl_stop_ev = ev
    self.stores_busy.add(dl_base_key(key))
    spd = {}

    def prog(a, b):
        self.dl_prog[key] = (a, b, dl_speed_update(spd, a))

    def log(t):
        self.bridge.ui.emit(lambda t=t: self.statusBar().showMessage(t, 4000))

    def job():
        path = msg = None
        root = None
        try:
            path, msg = dl_run(key, ev.is_set, prog, log)
            if path and msg not in ("PATCH", "IMPORT"):
                j = dl_load().get(key) or {}
                try:
                    root = store_add_to_library({"store": j.get("store"), "id": j.get("id"), "key": key,
                                                 "title": j.get("title"), "url": j.get("url"), "path": path})
                    if root and j.get("store") == "steam":
                        lib_set(root, steamcmd=True)  # نسخة ويندوز بلا برنامج ستيم: لرسالة الحماية إن توقفت
                    elif root and j.get("did") == "install" and j.get("os") == "windows":
                        args = gog_launch_task(root)[1]  # وسائط حددها GOG (ألعاب DOSBox لا تبدأ إلا بها)
                        if args:
                            launch_set(root, "auto", args=args.replace("\\", "\\\\"))  # shlex يأكل الشرطة الواحدة
                except Exception:  # noqa
                    root = None
        except Exception as ex:  # noqa
            msg = friendly_error(ex)
        if key in self.dl_cancel_after:
            self.dl_cancel_after.discard(key)
            dl_cancel(key)
        self.bridge.ui.emit(lambda: self.dl_finished(key, path, msg, root))
    threading.Thread(target=job, daemon=True).start()
    self.ops_refresh()


def dl_finished(self, key, path, msg, root):
    self.dl_active = None
    self.dl_stop_ev = None
    a, b = (self.dl_prog.pop(key, None) or (0, 0))[:2]
    self.stores_busy.discard(dl_base_key(key))
    j = dl_load().get(key) or {}
    if b and j.get("status") in ("paused", "error"):  # النسبة تبقى ظاهرة وهو متوقف (ستيم يحفظ ملفاته عنده لا عندنا)
        dl_update(key, got=a, size=b)
    title = j.get("title") or ""
    if path and msg == "IMPORT":  # تنزيل F95 أخذه المحرك من المتصفح: يُثبَّت كما كان
        self.dl_import_ui(key, path)
    elif path and msg == "PATCH":
        self.dl_patch_ready(key, path)
    elif path and j.get("update_of"):  # تحديث لعبة في المكتبة: إصدار جديد بجانب القديم
        self.game_update_installed(j["update_of"], root, j.get("ver") or "")
    elif path and j.get("did") in ("update", "verify"):  # لعبة مثبتة: ملفاتها حُدّثت أو فُحصت في مكانها
        self.toast("✔ " + title, (msg or "").replace("✔ ", ""))
        self.store_files_done(j, root)
    elif path:
        self.toast("✔ " + title, msg or "")
        if root:
            lib_installed(root)
            if j.get("shortcut"):
                self.install_shortcut(root)
        left = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(path, "_download"))
                for f in fs if f.lower().endswith((".pkg", ".dmg"))]
        if left:
            self.open_url(QtCore.QUrl.fromLocalFile(left[0]).toString())
            self.stores_pending.add(key)
        self.refresh_library()
    elif msg == "LOGIN":  # SteamCMD لا يحتفظ بدخول الحساب: نافذة الدخول، ثم يكمل التحميل
        steamcmd_logout()  # الدخول المحفوظ انتهى: دخول جديد
        if steam_agent_sid() and not steamwin_logged_in():  # دخول QR: ستيم لويندوز يحمّل بعد تجهيزه
            self.steam_unified_login(lambda: self.dl_resume(key), page=2)
        else:
            self.steam_unified_login(lambda: self.dl_resume(key), pw_first=True)
    elif msg == "BROWSER":
        self.dl_open_browser(key)
    elif msg == "RELINK" or msg == "TAKE" and not self.web_dl_take(key):
        self.dl_relink_told(key)
    elif j.get("status") == "error":
        self.toast("تعذر تنزيل " + title, j.get("err") or msg or "", tone="warn",
                   actions=(("إعادة المحاولة", lambda: self.dl_resume(key)),))
    try:
        self.stores_populate()
    except Exception:  # noqa
        pass
    self.dl_page_refresh(True)
    QtCore.QTimer.singleShot(300, self.dl_kick)


def dl_pause(self, key):
    wr = getattr(self, "web_dls", {}).get(key)
    if wr is not None:  # تنزيل من المتصفح المدمج (F95zone)
        if wr.pause() is False:  # النافذة لم تعد تعمل: التنزيل انقطع فعلاً
            self.web_dls.pop(key, None)
            dl_update(key, status="error", err="أُغلقت نافذة F95zone — افتح صفحة اللعبة ونزّلها من جديد")
        else:
            dl_update(key, status="paused")
        self.ops_refresh()
        return
    if key == self.dl_active and self.dl_stop_ev is not None:
        self.dl_stop_ev.set()
    else:
        dl_update(key, status="paused")
        self.stores_busy.discard(dl_base_key(key))
    self.ops_refresh()


def dl_resume(self, key):
    """استئناف (يكمل من حيث توقف) أو إعادة المحاولة بعد خطأ."""
    self.dl_boot()
    wr = getattr(self, "web_dls", {}).get(key)
    if wr is not None:
        if wr.resume() is not False:
            dl_update(key, status="downloading", err=None)
            self.dl_page_refresh(True)
            return
        self.web_dls.pop(key, None)  # النافذة أُغلقت: نفتح صفحة اللعبة لتنزيلها من جديد (المسار التالي)
    jj = dl_load().get(key) or {}
    if jj.get("via") == "app":  # ثبّتها تطبيق ستيم: وهو من يعيد تنزيلها
        self.steam_app_install(jj)
        return
    if jj.get("store") in STORE_LOGINS and "انتهت جلسة" in (jj.get("err") or "") and \
            (self.acct_info.get(jj["store"]) or ("",))[0] != "ok":  # يدخل، ثم يكمل التنزيل وحده
        self.store_login(jj["store"], then=lambda: (dl_update(key, err=None), self.dl_resume(key)))
        return
    if jj.get("store") in ("f95", "patch") and not jj.get("direct") or jj.get("relink"):
        self.dl_open_browser(key)
        return
    dl_update(key, status="queued", err=None)
    self.stores_busy.add(dl_base_key(key))
    self.dl_kick()
    self.dl_page_refresh(True)


def dl_cancel_ui(self, key):
    j = dl_load().get(key) or {}
    if QtWidgets.QMessageBox.question(
            self, j.get("title") or "", "إلغاء التنزيل وحذف ما نزل منه؟") != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    wr = getattr(self, "web_dls", {}).pop(key, None)
    if wr is not None:
        dl_update(key, status="cancelled")
        wr.cancel()
        dl_cancel(key)
    elif key == self.dl_active and self.dl_stop_ev is not None:
        self.dl_cancel_after.add(key)
        dl_update(key, status="cancelled")
        self.dl_stop_ev.set()
    else:
        dl_cancel(key)
        self.stores_busy.discard(dl_base_key(key))
    self.dl_page_refresh(True)


def dl_update_game(self, key):
    """تحميل النسخة الأحدث وتثبيتها فوق الحالية (حفظات اللعبة تبقى)."""
    self.dl_resume(key)


def dl_check_updates_ui(self, keys=None):
    self.dl_boot()
    if "check" in self.dl_busy_ops:
        return
    self.dl_busy_ops.add("check")
    self.dl_page_refresh(True)

    def job():
        try:
            found = dl_check_updates(keys)
        except Exception:  # noqa
            found = []

        def done():
            self.dl_busy_ops.discard("check")
            names = [(dl_load().get(k) or {}).get("title") for k in found]
            self.toast("تحديثات الألعاب", ("نسخة أحدث متوفرة: " + "، ".join(n for n in names if n)) if found else
                       "كل الألعاب المنزّلة بآخر نسخة.", tone="ok" if not found else "info")
            self.dl_page_refresh(True)
            if found and self.game_path and self.pages.currentIndex() in (4, PAGE_GAME_SETTINGS):
                self.open_game(self.game_path)  # زر «حدّث» يظهر فيها
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def dl_reinstall_ui(self, key):
    j = dl_load().get(key) or {}
    if QtWidgets.QMessageBox.question(
            self, j.get("title") or "",
            "إعادة تثبيت «%s» من الملف المنزّل دون تنزيل؟\n\nسيُحذف مجلد اللعبة الحالي ويُفك من جديد "
            "(احفظ حفظاتك إن كانت داخل مجلد اللعبة). ستحتاج إعادة التعريب بعدها — الترجمة محفوظة في الذاكرة "
            "فتكون سريعة." % (j.get("title") or "")) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    self.dl_busy_ops.add(key)
    self.dl_page_refresh(True)

    def job():
        err = msg = None
        root = None
        try:
            path, msg = dl_reinstall(key)
            root = store_add_to_library({"store": j.get("store"), "id": j.get("id"), "key": key,
                                         "title": j.get("title"), "url": j.get("url"), "path": path})
        except Exception as ex:  # noqa
            err = str(ex) if isinstance(ex, StoreError) else friendly_error(ex)

        def done():
            self.dl_busy_ops.discard(key)
            if err:
                QtWidgets.QMessageBox.warning(self, j.get("title") or "", "تعذرت إعادة التثبيت:\n" + err)
            else:
                self.toast("✔ أُعيد تثبيت " + (j.get("title") or ""), msg or "",
                           actions=(("فتح", lambda: root and self.open_game(root)),))
                self.refresh_library()
            self.dl_page_refresh(True)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def dl_delete_archive(self, key):
    j = dl_load().get(key) or {}
    ok, sz = dl_archive_info(j)
    if QtWidgets.QMessageBox.question(
            self, j.get("title") or "", "حذف الملف المنزّل (%s)؟\nاللعبة المثبتة تبقى، لكن إعادة تثبيتها "
            "ستحتاج تنزيلاً جديداً." % fmt_size(sz)) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    import shutil
    shutil.rmtree(dl_archive_dir(j["store"], j["title"]), ignore_errors=True)
    self.dl_page_refresh(True)


def dl_relink_told(self, key):
    self.toast("انتهى رابط «%s»" % ((dl_load().get(key) or {}).get("title") or ""), "افتح صفحته وابدأ التنزيل مرة أخرى: يكمل الملف من حيث توقف.",
               tone="warn", actions=(("افتح صفحته", lambda: self.dl_open_browser(key)),))


def dl_patch_ready(self, key, path):
    """باتش نُزّل من صفحة لعبة: تُفتح نافذة «تركيب باتش» للعبة في المكتبة، وإلا يُحفظ في مجلد التنزيلات."""
    import shutil
    j = dl_load().get(key) or {}
    game = j.get("patch_for")
    with DL_LOCK:
        d = dl_load()
        d.pop(key, None)
        dl_save(d)
    self.dl_page_refresh(True)
    if game and os.path.isdir(game):
        self.install_patch_ui(game, path, source=j.get("patch_src") or patch_source(j.get("store"), j.get("ext_url") or j.get("url")))
        return
    dst = os.path.join(downloads_dir(), os.path.basename(path))
    try:
        if os.path.abspath(dst) != os.path.abspath(path):
            shutil.move(path, dst)
    except OSError:
        dst = path
    self.toast("✔ نُزّل الباتش " + os.path.basename(dst),
               "اللعبة ليست في مكتبتك بعد: حفظته في مجلد التنزيلات. افتح اللعبة واضغط «تركيب باتش».",
               actions=(("إظهار الملف", lambda: self.open_folder(os.path.dirname(dst))),))


def dl_forget(self, key):
    """إزالة من القائمة (الملف المحمّل يُحذف، واللعبة المثبتة لا تُمس)."""
    import shutil
    j = dl_load().get(key) or {}
    if j:
        shutil.rmtree(dl_archive_dir(j["store"], j["title"]), ignore_errors=True)
        with DL_LOCK:
            d = dl_load()
            d.pop(key, None)
            dl_save(d)
        self.dl_prog.pop(key, None)
        self.lib_touch(dl_base_key(key))
    self.dl_page_refresh(True)


def dl_status_text(self, j):
    st = j.get("status")
    key = j["key"]
    if key in self.dl_busy_ops:
        return "إعادة التثبيت من الملف المنزّل…"
    if st == "downloading":
        a, b, sp = self.dl_prog.get(key, (0, j.get("size") or 0, 0))
        # كل قيمة إنجليزية (94.1 MB) محصورة باتجاه يسار←يمين داخل سطر عربي، وإلا تتداخل الأرقام والوحدات
        # في العرض («1.9 MB 94.1 • …MB / 78.2 GB») — سؤال المستخدم «ليش فيه رقمين بين الوحدة»
        t = "\u200f%s، %s" % (j.get("net") or "ينزل", _ltr("%s / %s" % (fmt_size(a), fmt_size(b)) if b else fmt_size(a)))
        if sp > 1 and not j.get("net"):
            t += "، %s" % _ltr(fmt_size(sp) + "/s")
            if b > a:
                t += "، %s" % _ltr(fmt_eta((b - a) / sp) + " left")
        return t
    if st == "app":
        return self.dl_app_text(j)
    if st == "installing":
        return "تُفك الملفات وتُثبَّت اللعبة…"
    if st == "queued":
        return "في الانتظار"
    if st == "cancelled":
        return "يُلغى…"
    if st == "browser" and j.get("relink"):
        return "انتهى رابط التنزيل: افتح صفحة اللعبة وابدأ التنزيل مرة أخرى، ويكمل من حيث توقف"
    if st == "browser":
        return ("على %s: نزّله من المتصفح ويلتقطه البرنامج من مجلد التنزيلات، أو اختر الملف بنفسك"
                % (j.get("ext_host") or "موقع خارجي").replace("www.", ""))
    if st == "paused":
        # ستيم يكتب في مجلد تنزيله هو، لا في مجلد ملفات التثبيت: كان الموقوف يعرض «0 B»
        part = steamwin_staged(j["id"]) if j["store"] == "steam" and steamwin_installed() else \
            dl_dir_done(dl_archive_dir(j["store"], j["title"])) or j.get("got") or 0
        tot = j.get("size") or 0
        return "موقوف" + ("، %s من %s" % (_ltr(fmt_size(part)), _ltr(fmt_size(tot))) if tot else
                            ("، %s" % fmt_size(part) if part else ""))
    if st == "error":
        return (j.get("err") or "تعذر التنزيل")[:120]
    ok, sz = dl_archive_info(j)
    t = "مثبتة"
    if j.get("update_ver"):
        t = "نسخة أحدث متوفرة"
    store = STORE_NAMES.get(j.get("store"), j.get("store") or "")
    return "، ".join(x for x in (t, store, "ملف التثبيت محفوظ %s" % _ltr(fmt_size(sz)) if ok else "") if x)


def dl_row(self, j, thumb=True):
    """صف تنزيل رفيع مثل بقية صفوف العمليات: صورة صغيرة، والاسم وتحته حاله، وإجراء بالنص والباقي رموز."""
    row = QtWidgets.QFrame()
    row.setObjectName("opsRow")
    h = QtWidgets.QHBoxLayout(row)
    h.setContentsMargins(0, 10, 0, 10)
    h.setSpacing(16)
    key, st = j["key"], j.get("status")
    # صورة مصغرة للعبة (غلاف المنصة، أو غلافها في المكتبة)، وأيقونة خافتة إن لم توجد
    if thumb:
        pic = QtWidgets.QLabel()
        pic.setObjectName("dlThumb")
        pic.setFixedSize(DL_THUMB_W, DL_THUMB_H)
        pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pic.setPixmap(make_icon("image", colors["faint"], 18).pixmap(18, 18))
        h.addWidget(pic)
        self.dl_thumb_load(pic, j)
    mid = QtWidgets.QVBoxLayout()
    mid.setSpacing(2)
    right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter
    nm, info = ElideLabel(j.get("title") or key, "rowName"), ElideLabel("", "rowInfo")
    for x in (nm, info):
        x.setTextFormat(Qt.TextFormat.PlainText)
        x.setAlignment(right)
        mid.addWidget(x)
    bar = ProgressLine(2)
    bar.setVisible(st in ("downloading", "app", "paused", "installing"))
    mid.addWidget(bar)
    h.addLayout(mid, 1)
    busy = key in self.dl_busy_ops

    def act(text, cb, tip=None, gold=False, name=None):
        b_ = button(text, "goldLink" if gold else "quiet", cb, tip)
        b_.setProperty("act", name)
        h.addWidget(b_)

    def ico(ic, tip, cb=None):
        b_ = self.ops_icon(ic, tip, cb)
        h.addWidget(b_)
        return b_
    if st in ("downloading", "queued"):
        ico("pause", "إيقاف مؤقت", lambda: self.dl_pause(key))
        ico("close", "إلغاء", lambda: self.dl_cancel_ui(key))
    elif st == "paused":
        act("استئناف", lambda: self.dl_resume(key), gold=True)
        ico("close", "إلغاء", lambda: self.dl_cancel_ui(key))
    elif st == "app":
        act("افتح Steam", lambda: self.dl_app_open(key), gold=True)
        ico("close", "إزالة من القائمة. التنزيل في Steam لا يتوقف", lambda: self.dl_forget(key))
    elif st == "browser":
        act("افتح الرابط", lambda: self.dl_open_browser(key), gold=True)
        act("اختر الملف", lambda: self.dl_import_ui(key), "ملف نزّلته بنفسك من الرابط", name="dlImport")
        ico("close", "إلغاء", lambda: self.dl_cancel_ui(key))
    elif st == "error":
        act("أعد المحاولة", lambda: self.dl_resume(key), gold=True)
        if j.get("ext_url"):
            act("اختر الملف", lambda: self.dl_import_ui(key), name="dlImport")
        ico("close", "إلغاء", lambda: self.dl_cancel_ui(key))
    elif st == "done" and not busy:
        ok, _ = dl_archive_info(j)
        if j.get("update_ver"):
            act("تحديث", lambda: self.dl_update_game(key), "تنزيل النسخة الأحدث وتثبيتها فوق الحالية", gold=True)
        if ok:
            act("إعادة التثبيت", lambda: self.dl_reinstall_ui(key), "من الملف المنزّل، دون تنزيل", name="dlReinstall")
        elif (j.get("gog_files") or j.get("epic_files") or j.get("amazon_files")) and os.path.isdir(j.get("dest") or ""):
            act("تحقق وأصلح", lambda: self.store_verify_ui(j["dest"]), "يفحص ملفات اللعبة وينزّل التالف والناقص منها وحده")
        else:
            act("تنزيل من جديد", lambda: self.dl_resume(key))
        if os.path.isdir(j.get("dest") or ""):
            ico("folder", "فتح مجلد اللعبة", lambda: self.open_folder(j["dest"]))
        more = ico("dots", "خيارات أخرى")
        m = QtWidgets.QMenu(more)
        m.addAction("فحص وجود نسخة أحدث", lambda: self.dl_check_updates_ui([key]))
        if ok:
            m.addAction("حذف الملف المنزّل (توفير المساحة)", lambda: self.dl_delete_archive(key))
            m.addAction("إظهار الملف المنزّل", lambda: self.open_folder(dl_archive_dir(j["store"], j["title"])))
        m.addAction("إزالة من القائمة", lambda: self.dl_forget(key))
        more.clicked.connect(lambda *_: m.popup(more.mapToGlobal(QtCore.QPoint(0, more.height() + 4))))
    row._info, row._bar, row._key, row._job = info, bar, ("dl", key), j
    return row


def dl_thumb_load(self, lbl, j):
    def show(path):
        try:
            if path and lbl is not None:
                d = lbl.devicePixelRatioF()
                pm = wide_cover(path, round(DL_THUMB_W * d), round(DL_THUMB_H * d), j.get("title") or "", round(8 * d))
                pm.setDevicePixelRatio(d)
                lbl.setPixmap(pm)
        except RuntimeError:  # الصف أُعيد بناؤه قبل وصول الصورة
            pass
    p = dl_thumb_path(j, allow_net=False)
    if p:
        show(p)
        return
    if j.get("image"):
        def job():
            pth = dl_thumb_path(j, allow_net=True)
            if pth:
                self.bridge.ui.emit(lambda: show(pth))
        threading.Thread(target=job, daemon=True).start()


# ================= صفحة «التنزيلات» =================
def build_downloads_page(self):
    """قسم «التنزيلات»: تنزيل الألعاب وما ثبّته البرنامج فقط. التعريب وانتظاره في قسم «الترجمة»."""
    main_ = self

    class DlPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            main_.dlp_v.setContentsMargins(m, 36, m, 40)
    w = DlPage()
    outer = QtWidgets.QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QtWidgets.QWidget()
    inner.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(inner)
    v.setSpacing(0)
    self.dlp_v = v
    sa.setWidget(inner)
    outer.addWidget(sa, 1)
    v.addWidget(label("التنزيلات", "pageH1"))
    self.dlp_sub = label("", "pageSub")
    v.addWidget(self.dlp_sub)
    self.dlp_list = QtWidgets.QVBoxLayout()  # الأقسام: يُعاد بناؤها حين تتغير القوائم
    self.dlp_list.setSpacing(0)
    v.addLayout(self.dlp_list)
    v.addStretch(1)
    self.dl_page = w
    self.dl_sig = None
    self.dl_show_all = False  # «ثبّتها البرنامج»: آخر خمس أو كلها
    self.dl_rows = {}
    t = QtCore.QTimer(w)
    t.timeout.connect(lambda: self.pages.currentIndex() == PAGE_DOWNLOADS and self.dl_page_refresh())
    t.start(1000)
    return w

def dl_page_section(self, installed, jobs):
    """قسم «يُنزَّل وينتظر» (ما يعمل الآن أو يحتاجك)، أو قسم «ثبّتها البرنامج»: آخر خمس، والبقية بضغطة."""
    if not jobs:
        return
    chk = None
    if installed:
        chk = button("يفحص الآن…" if "check" in self.dl_busy_ops else "فحص التحديثات", "goldLink",
                     lambda: self.dl_check_updates_ui(), "هل لألعابك المنزّلة نسخ أحدث في itch.io / GOG؟")
        chk.setEnabled("check" not in self.dl_busy_ops)
    self.dlp_list.addWidget(self.ops_section("ثبّتها البرنامج" if installed else "يُنزَّل وينتظر", len(jobs), chk))
    shown = jobs if not installed or self.dl_show_all else jobs[:5]
    for j in shown:
        row = self.dl_row(j)
        self.dl_rows[("dl", j["key"])] = row
        self.dlp_list.addWidget(row)
    if installed and len(jobs) > 5:
        b = button("عرض أقل" if self.dl_show_all else "عرض الكل (%d)" % len(jobs), "quiet",
                   lambda: (setattr(self, "dl_show_all", not self.dl_show_all), self.dl_page_refresh(True)))
        self.dlp_list.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)

def dl_page_refresh(self, force=False):
    if getattr(self, "dl_page", None) is None:
        return
    dls = self.dl_section_items()
    sig = [(j["key"], j.get("status"), bool(j.get("update_ver")), j["key"] in self.dl_busy_ops,
            dl_archive_info(j)[0] if j.get("status") == "done" else None) for j in dls] + \
        [("chk", "check" in self.dl_busy_ops), ("all", self.dl_show_all)]
    if force or sig != self.dl_sig:
        self.dl_sig = sig
        while self.dlp_list.count():
            it = self.dlp_list.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        self.dl_rows = {}

        def installed_(j):
            return j.get("status") == "done" and not j.get("update_ver") and j["key"] not in self.dl_busy_ops
        active = [j for j in dls if not installed_(j)]
        self.dl_page_section(False, active)
        self.dl_page_section(True, [j for j in dls if installed_(j)])
        self.dlp_sub.setText("لا تنزيلات بعد. نزّل لعبة من «المتاجر» فتظهر هنا." if not dls else
                             "لا شيء يُنزَّل الآن." if not active else "")
        self.dlp_sub.setVisible(bool(self.dlp_sub.text()))
    for row in self.dl_rows.values():
        try:
            self.dl_row_tick(row)
        except (RuntimeError, IndexError, ValueError, OSError, KeyError):
            pass

def dl_section_items(self):
    self.dl_boot()
    return dl_jobs()


def dl_row_tick(self, row):
    j = dl_load().get(row._key[1]) or row._job
    row._info.setText("\u200f" + self.dl_status_text(j))
    st = j.get("status")
    row._bar.set_waiting(st == "paused")
    if st in ("downloading", "app"):
        a, b, _ = self.dl_prog.get(j["key"], (0, j.get("size") or 0, 0))
        row._bar.setRange(0, 1000)
        row._bar.setValue(int(1000 * a / b) if b else 0)
    elif st == "installing" or j["key"] in self.dl_busy_ops:
        row._bar.setVisible(True)
        row._bar.setRange(0, 0)
    elif st == "paused":
        row._bar.setRange(0, 1000)
        row._bar.setValue(int(1000 * self.dl_ratio(j)))


# ---------- الروابط الخارجية: المتصفح + الالتقاط التلقائي من مجلد التنزيلات ----------
def dl_open_browser(self, key):
    j = dl_load().get(key) or {}
    if not j.get("ext_url"):
        return
    if j.get("store") == "f95":  # صفحة اللعبة في المتجر المدمج: التنزيل منها يُلتقط مباشرة
        dl_update(key, status="browser", browser_t=time.time())
        game = j.get("patch_for")
        self.open_f95_store(j.get("url") or j["ext_url"], game=game if game and os.path.isdir(game) else None)
        self.dl_page_refresh(True)
        return
    if j.get("store") == "patch":  # صفحة ناشر: تُفتح من بطاقة لعبته بمواقع ملفاته، وإلا في متصفح الجهاز
        x = next((x for v in patch_index().values() for x in v if x["pub"] == j["id"]), None)
        if x and os.path.isdir(j.get("patch_for") or ""):
            dl_update(key, status="browser", browser_t=time.time())
            self.open_patch_page(j["patch_for"], dict(x, page=j["ext_url"]))
            self.dl_page_refresh(True)
            return
    dl_update(key, browser_t=time.time(), status="browser")
    self.open_url(j["ext_url"])
    self.toast("🔗 " + (j.get("title") or ""),
               "ملفها على %s: نزّله من المتصفح الذي فُتح — سألتقطه من مجلد التنزيلات وأثبّته تلقائياً."
               % ((j.get("ext_host") or "موقع خارجي").replace("www.", "")), tone="info", ms=12000)
    self.dl_page_refresh(True)


def dl_watch_browser(self):
    """كل بضع ثوانٍ: هل اكتمل في مجلد التنزيلات ملف لتنزيل ينتظر المتصفح؟ (الملف يثبت حجمه مرتين متتاليتين)"""
    if getattr(self, "_dlw_busy", False):
        return
    # F95 لا يُلتقط من مجلد التنزيلات: ملفاته تصل من المتصفح المدمج نفسه (وإلا يُلتقط ملف لا علاقة له)
    jobs = [j for j in dl_jobs() if j.get("status") == "browser" and j.get("store") not in ("f95", "patch")]
    if not jobs:
        return
    self._dlw_busy = True
    sizes = getattr(self, "_dlw_sizes", {})
    self._dlw_sizes = sizes

    def job():
        found = []
        try:
            used = set()
            for j in jobs:
                cands, _partial = dl_browser_candidates(j)
                for p in cands:
                    if p in used:
                        continue
                    try:
                        sz = os.path.getsize(p)
                    except OSError:
                        continue
                    if sizes.get(p) == sz:
                        found.append((j["key"], p))
                        used.add(p)
                        break
                    sizes[p] = sz
        except Exception:  # noqa
            pass

        def done():
            self._dlw_busy = False
            for key, p in found:
                self.dl_import_ui(key, p, ask=False)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def dl_import_ui(self, key, path=None, ask=True):
    """تثبيت لعبة من ملف نزّلته بنفسك (يُنقل إلى ملفاتها المحفوظة)."""
    j = dl_load().get(key) or {}
    if path is None:
        path, _f = QtWidgets.QFileDialog.getOpenFileName(
            self, "اختر ملف «%s» الذي نزّلته" % (j.get("title") or ""), downloads_dir(),
            "ملفات الألعاب (*.zip *.rar *.7z *.exe *.dmg *.pkg *.tar.gz *.tgz *.tar.xz *.001);;كل الملفات (*)")
        if not path:
            return
    if j.get("patch_for"):  # باتش: يُركَّب للعبته، ولا يُثبَّت كلعبة
        self.dl_patch_ready(key, path)
        return
    self.dl_busy_ops.add(key)
    self.dl_page_refresh(True)
    title = j.get("title") or ""

    def job():
        err = msg = None
        root = None
        try:
            dest, msg = dl_import_file(key, path)
            root = store_add_to_library({"store": j.get("store"), "id": j.get("id"), "key": key, "title": title,
                                         "url": j.get("url"), "path": dest})
        except Exception as ex:  # noqa
            err = str(ex) if isinstance(ex, StoreError) else friendly_error(ex)

        def done():
            self.dl_busy_ops.discard(key)
            self.stores_busy.discard(j.get("base_key") or key)
            if err:
                self.toast("تعذر تثبيت " + title, err, tone="warn")
            elif j.get("update_of"):  # تحديث لعبة في المكتبة: إصدار جديد بجانب القديم
                self.game_update_installed(j["update_of"], root, j.get("ver") or "")
            else:
                if root:
                    lib_installed(root)
                self.toast("✔ " + title, msg or "", actions=(("فتح", lambda: root and self.open_game(root)),))
                self.refresh_library()
            try:
                self.stores_populate()
            except Exception:  # noqa
                pass
            self.dl_page_refresh(True)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()
