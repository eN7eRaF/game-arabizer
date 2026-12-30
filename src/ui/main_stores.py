# @arabizer-part indent=8
# ================= ألعاب حساباتك (Steam / Epic / GOG / itch.io) =================
# لا صفحة لها: تعرضها المكتبة (main_lib_owned.py)، والمتاجر والتنزيلات تقرأ منها.
def build_stores_state(self):
    """قوائم الحسابات وما يتنزّل منها. تُجهَّز قبل الصفحات لأن المكتبة أول من يقرؤها."""
    self.stores_games, self.acct_info = {}, {}
    self.stores_art_req, self.stores_pending, self.stores_busy = set(), set(), set()
    self.stores_art_pool, self.stores_errs = None, []
    self._stores_loading, self._stores_seq, self._stores_scan_t = False, 0, 0
    t = self.stores_art_t = QtCore.QTimer(self)  # عدة أغلفة تصل معاً: رسمة واحدة
    t.setSingleShot(True)
    t.setInterval(120)
    t.timeout.connect(self.stores_art_arrived)
    t = self.stores_watch_t = QtCore.QTimer(self)  # ألعاب طلبنا تثبيتها من Steam/Epic: نضيفها للمكتبة حين يكتمل التثبيت
    t.timeout.connect(self.stores_watch)
    t.start(45000)
    t = self.stores_busy_t = QtCore.QTimer(self)  # نسبة التحميل تتقدم وأنت تنظر
    t.timeout.connect(lambda: self.stores_busy and self.owned_host.isVisible() and self.owned_list.viewport().update())
    t.start(1000)
    QtCore.QTimer.singleShot(1500, lambda: self.accounts_check())


def stores_linked(self):
    return [k for k in STORE_ORDER if store_account(k)]


def stores_open(self, kind="all"):
    """ألعاب حسابك التي ليست على جهازك: في المكتبة، «غير مثبتة»، ومن متجر واحد إن حُدّد."""
    self.lib_search.clear()
    self.lib_source = STORE_NAMES[kind] if kind in self.stores_linked() else "all"
    self.owned_os.setCurrentIndex(0)
    self.lib_filter_set("not" if self.stores_linked() else "all")
    self.go(0)


def stores_shown(self):
    """يعرض المحفوظ فوراً، ويجلب من الإنترنت ما لم يُجلب من قبل."""
    self.stores_populate()
    if any(not os.path.exists(_owned_cache(k)) for k in self.stores_linked()):
        self.stores_refresh(False)


def stores_scan(self):
    """لعبة ثبّتها متجرها أو حُذفت والبرنامج مفتوح: تُقرأ حالة الجهاز في الخلفية عند العودة للمكتبة."""
    if not self.stores_linked() or self._stores_loading or time.time() - self._stores_scan_t < 60:
        return
    self._stores_scan_t = time.time()
    seq = self._stores_seq

    def job():
        try:
            all_ = store_all()
        except Exception as ex:  # noqa
            _diag("stores scan: %r" % ex)
            return
        self.bridge.ui.emit(lambda: seq == self._stores_seq and self.stores_populate(all_))  # عُرض أحدث منها: تُهمل
    threading.Thread(target=job, daemon=True).start()


def stores_refresh(self, force=False):
    if getattr(self, "_stores_loading", False):
        return
    kinds = self.stores_linked()
    if not kinds:
        self.stores_populate()
        return
    self._stores_loading = True
    self.stores_populate()

    def job():
        errs = []
        for k in kinds:
            try:
                store_owned(k, refresh=force)
            except Exception as ex:  # noqa
                errs.append("%s: %s" % (STORE_NAMES[k], ex if isinstance(ex, StoreError) else friendly_error(ex)))
        all_ = store_all()

        def done():
            self._stores_loading = False
            self.stores_errs = errs
            self.stores_populate(all_)
            self.accounts_check()  # حالة الحسابات (القوائم وصلت للتو فلا تُطلب ثانية)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def stores_status(self, g):
    """(النص، لونه): حالة اللعبة تحت غلافها."""
    if g["key"] in self.stores_busy:
        pr = (getattr(self, "dl_prog", None) or {}).get(g["key"]) or (0, 0, 0)
        return "تُحمّل الآن" + (" %d٪" % (pr[0] * 100 // pr[1]) if pr[1] else ""), "accent"
    if g.get("entry"):
        return tile_state(self, g["entry"])[:2]
    if g.get("path"):
        return "على جهازك", "text"
    app = (dl_load().get(g["key"]) or {}).get("status") == "app"
    if app or g["key"] in self.stores_pending:
        pr = (getattr(self, "dl_prog", None) or {}).get(g["key"]) if app else None
        if pr:
            return "ينزّلها ستيم %d٪" % (pr[0] * 100 // pr[1]), "accent"
        return "بانتظار اكتمال التثبيت", "accent"
    return "غير مثبتة", "faint"

def stores_populate(self, games=None):
    """قائمة ألعاب الحسابات تغيّرت: كل ما يعرضها في المكتبة يتبعها."""
    self._stores_seq += 1
    self.stores_games = {g["key"]: g for g in (store_all() if games is None else games)}
    self.lib_seg.btns["not"].setVisible(bool(self.stores_linked()))
    if self.lib_filter == "not":
        self.refresh_library()
    else:
        self.lib_new_sync()
    self.accounts_side_update()


def stores_arabize(self, g):
    """زر «عرّب»: تُضاف للمكتبة إن لم تكن فيها، ثم يبدأ التعريب (أو تدخل قائمة الانتظار)."""
    p = store_lib_path(g) if g.get("in_lib") else store_add_to_library(g)
    if not p:
        QtWidgets.QMessageBox.information(self, g["title"], "لم أجد ملفات اللعبة في مجلدها:\n%s" % g["path"])
        return
    self.refresh_library()
    self.start_job(p)
    self.stores_populate()


def stores_item_tip(self, g):
    ic = " / ".join(STORE_OS[w] for w in g.get("works") or [] if w in STORE_OS)
    if (g.get("deck") or 0) == 3:
        ic += (" · " if ic else "") + "Steam Deck ✓"
    return "%s\n%s%s" % (g["title"], STORE_NAMES[g["store"]], ("\nتعمل على: " + ic) if ic else "")


def stores_want_art(self, g):
    """غلاف لعبة ظاهرة الآن وليس على الجهاز: يُطلب مرة واحدة، والشبكة تُرسم من جديد حين يصل."""
    if g["key"] in self.stores_art_req:
        return
    self.stores_art_req.add(g["key"])
    if self.stores_art_pool is None:
        from concurrent.futures import ThreadPoolExecutor
        self.stores_art_pool = ThreadPoolExecutor(6, thread_name_prefix="store-art")

    def one():
        if store_cover_fetch(g):
            self.bridge.ui.emit(lambda: self.stores_art_t.start())
    self.stores_art_pool.submit(one)


def stores_art_arrived(self):
    try:
        self.owned_list.viewport().update()
        for c in self.lib_new.cards:
            c.sync_art()
    except RuntimeError:
        pass


def stores_action_text(self, g):
    if not g:
        return ""
    if g["key"] in self.stores_busy:
        return "جارٍ التحميل"
    if g.get("in_lib"):
        return "افتحها"
    if g.get("path"):
        return "أضفها إلى مكتبتك"
    if g["store"] in ("gog", "itch"):
        return "حمّل وثبّت"
    if steam_needs_windows_copy(g):
        return "حمّل نسخة ويندوز"
    return "ثبّت من %s" % STORE_NAMES[g["store"]]

def stores_menu(self, pos, lw):
    g = self.stores_games.get(lw.itemAt(pos).data(Qt.ItemDataRole.UserRole)) if lw.itemAt(pos) is not None else None
    if not g:
        return
    m = QtWidgets.QMenu(self)
    m.addAction(self.stores_action_text(g), lambda: self.store_action(g))
    if g.get("url"):
        m.addAction("🔗 صفحة المتجر", lambda: self.open_url(g["url"]))
    if g.get("path"):
        m.addAction("📂 افتح مجلد اللعبة", lambda: self.open_url(QtCore.QUrl.fromLocalFile(g["path"]).toString()))
    m.addSeparator()
    m.addAction("🔄 حدّث القوائم", self.owned_refresh)
    m.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    m.popup(lw.viewport().mapToGlobal(pos))

def stores_update_item(self, key):
    """تغيّرت حالة لعبة (تحميل أو تثبيت): يُعاد رسم الشبكة فقط."""
    try:
        self.owned_list.viewport().update()
    except (RuntimeError, AttributeError):
        pass

def store_action(self, g):
    """الضغطة الواحدة: مثبتة ← افتحها في المكتبة (أو أضفها)، غير مثبتة ← ثبّتها."""
    if not g or g["key"] in self.stores_busy:
        return
    if g.get("path"):
        p = store_add_to_library(g) if not g.get("in_lib") else store_lib_path(g)
        if not p:
            QtWidgets.QMessageBox.information(self, g["title"], "لم أجد ملفات اللعبة في مجلدها:\n%s" % g["path"])
            return
        self.refresh_library()
        self.stores_populate()
        self.open_game(p)
        return
    if steam_needs_windows_copy(g):  # ستيم على الماك يرفض لعبة بلا نسخة ماك: SteamCMD يحمّل نسخة ويندوز
        self.steam_windows_download(g)
        return
    if g["store"] == "steam" and sys.platform == "darwin" and "windows" in (g.get("works") or []) \
            and steamwin_installed() and steamwin_logged_in():  # لها نسختان: لا نفتح تطبيق ستيم بلا سؤال
        self.steam_windows_download(g, mac=lambda: self.store_open_install(g))
        return
    if g["store"] in ("steam", "epic"):
        self.store_open_install(g)
        return
    self.install_sheet(g, lambda opts: self.store_dl_start(g, opts))

def store_open_install(self, g):
    """يفتح تثبيت اللعبة في برنامج متجرها، وتُضاف إلى المكتبة وحدها بعد اكتماله."""
    if g["store"] == "steam":
        self.steam_app_install(g)
        return
    uri = store_install_uri(g)
    if g["store"] == "epic" and (IS_LINUX or not store_launcher_present("epic")):
        QtWidgets.QMessageBox.information(
            self, g["title"], "تثبيت ألعاب Epic يحتاج برنامج Epic Games Launcher" +
            (" — وعلى لينكس / Steam Deck استخدم برنامج Heroic (ادخل فيه بحساب Epic نفسه)." if IS_LINUX else
             ".\nثبّته من epicgames.com ثم أعد المحاولة."))
        if IS_LINUX:
            return
    if not uri:
        self.open_url(g.get("url"))
        return
    self.open_url(uri)
    self.stores_pending.add(g["key"])
    self.stores_update_item(g["key"])
    self.toast("فُتح التثبيت في %s" % STORE_NAMES[g["store"]],
               "أكمل التثبيت هناك؛ ستظهر «%s» في مكتبتك تلقائياً عند اكتماله." % g["title"])

def stores_watch(self):
    """يتحقق من الألعاب التي فُتح تثبيتها في Steam/Epic: عند اكتماله تُضاف للمكتبة ويظهر إشعار."""
    if not self.stores_pending or getattr(self, "_stores_watching", False):
        return
    self._stores_watching = True
    keys = set(self.stores_pending)

    def job():
        found = []
        try:
            inst = store_installed_map()
            for k in keys:
                if inst.get(k):
                    g = dict(self.stores_games.get(k) or {"key": k, "store": k.split(":")[0], "id": k.split(":", 1)[1],
                                                         "title": ""}, path=inst[k])
                    root = store_add_to_library(g)
                    if root:
                        found.append((k, g.get("title") or game_name(root), root))
        except Exception:  # noqa
            pass

        def done():
            self._stores_watching = False
            for k, t, root in found:
                self.stores_pending.discard(k)
                self.toast("✔ ثُبّتت «%s»" % t, "أضيفت إلى مكتبتك وجاهزة للتعريب.",
                           actions=(("افتحها", lambda r=root: self.open_game(r)),))
            if found:
                self.refresh_library()
                self.stores_populate()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

# ---------- نافذة ربط حساب ----------
def store_link_dialog(self, kind, manual=False):
    """ربط حساب منصة: صفحة الدخول الرسمية داخل البرنامج (بالتحقق بخطوتين وباركود Steam)، يُربط الحساب وحده بعدها.
    manual: الطريقة القديمة (مفتاح API / لصق الرمز من متصفحك)."""
    if not manual and kind == "f95" and web_engine() is not None:
        return self.f95_login_dialog()
    if not manual and kind == "steam" and sys.platform == "darwin":  # دخول واحد لقائمة الألعاب وSteamCMD
        return self.steam_unified_login()
    if not manual and kind in STORE_TOKENS:
        return self.store_login(kind)
    if not manual and kind in WEB_LOGIN:
        r = self.web_login(kind)
        if r is not None:
            return r
        if web_engine() is None:
            return False
    if kind == "f95":
        if self.f95_login_dialog():
            self.accounts_after_link()
        return
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("ربط حساب %s" % STORE_NAMES[kind])
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setMinimumWidth(520)
    lay = QtWidgets.QVBoxLayout(d)
    lay.setSpacing(10)
    ltr = Qt.LayoutDirection.LeftToRight
    fields = {}
    if kind == "steam":
        lay.addWidget(label("اختر حسابك في Steam، أو الصق رابط ملفك الشخصي. يقرأ البرنامج قائمة ألعابك فقط.", None, True))
        users = steam_local_users()
        combo = QtWidgets.QComboBox()
        combo.setEditable(True)
        combo.lineEdit().setLayoutDirection(ltr)
        combo.lineEdit().setPlaceholderText("https://steamcommunity.com/id/اسمك")
        for sid, nm in users:
            combo.addItem("%s  (%s)" % (nm, sid), sid)
        fields["id"] = combo
        lay.addWidget(combo)
        lay.addWidget(label("إن كانت قائمة ألعابك خاصة: أضف مفتاح Steam Web API المجاني (اختياري):", "muted", True))
        kr = QtWidgets.QHBoxLayout()
        ke = QtWidgets.QLineEdit((store_account("steam") or {}).get("key", ""))
        ke.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        ke.setLayoutDirection(ltr)
        ke.setPlaceholderText("مفتاح Web API")
        kr.addWidget(ke, 1)
        kr.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(STEAM_KEY_URL)))
        lay.addLayout(kr)
        fields["key"] = ke
    elif kind == "itch":
        lay.addWidget(label("الصق مفتاح API من صفحة إعدادات حسابك في itch.io. يقرأ البرنامج ألعابك المشتراة "
                            "ويحمّلها مباشرة.", None, True))
        kr = QtWidgets.QHBoxLayout()
        ke = QtWidgets.QLineEdit()
        ke.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        ke.setLayoutDirection(ltr)
        ke.setPlaceholderText("مفتاح API")
        kr.addWidget(ke, 1)
        kr.addWidget(button("🔗 احصل على مفتاح", "link", lambda: self.open_url(ITCH_KEYS_URL)))
        lay.addLayout(kr)
        fields["key"] = ke
    else:
        url = EPIC_LOGIN_URL if kind == "epic" else GOG_LOGIN_URL
        what = ("ستظهر صفحة فيها نص يبدأ بـ { ويحتوي authorizationCode — انسخه كله والصقه هنا."
                if kind == "epic" else
                "بعد الدخول تصل لصفحة فارغة: انسخ رابطها من شريط العنوان (فيه code=) والصقه هنا.")
        lay.addWidget(label("1) افتح صفحة الدخول الرسمية وسجّل دخولك هناك (البرنامج لا يرى كلمة المرور):", None, True))
        lay.addWidget(button("🌐 افتح صفحة دخول %s" % STORE_NAMES[kind], "accent", lambda: self.open_url(url)))
        lay.addWidget(label("2) " + what, None, True))
        pe = QtWidgets.QPlainTextEdit()
        pe.setLayoutDirection(ltr)
        pe.setFixedHeight(80)
        lay.addWidget(pe)
        fields["paste"] = pe
    msg = label("", None, True)
    set_tone(msg, "bad")
    lay.addWidget(msg)
    bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                    QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    ok = bb.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
    ok.setText("ربط")
    bb.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText("إلغاء")
    lay.addWidget(bb)
    bb.rejected.connect(d.reject)
    result = {}

    def work():
        if kind == "steam":
            c = fields["id"]
            sid = c.currentData() if c.currentIndex() >= 0 and c.currentText() == c.itemText(c.currentIndex()) else c.currentText()
            acc, n = steam_link(sid or "", fields["key"].text())
            return "✔ رُبط حساب Steam%s — %d لعبة" % ((" «%s»" % acc["name"]) if acc.get("name") else "", n)
        if kind == "itch":
            k = fields["key"].text().strip()
            if not k:
                raise StoreError("الصق المفتاح أولاً.")
            n = itch_whoami(k)
            if not n:
                raise StoreError("المفتاح غير صالح.")
            c = load_cfg()
            c["itch_key"] = k
            c["itch_user"] = n
            save_cfg(c)
            games = store_owned("itch", refresh=True)
            return "✔ رُبط itch.io باسم «%s» — %d لعبة" % (n, len(games))
        txt = fields["paste"].toPlainText()
        acc = epic_login(txt) if kind == "epic" else gog_login(txt)
        games = store_owned(kind, refresh=True)
        return "✔ رُبط %s%s — %d لعبة" % (STORE_NAMES[kind], (" باسم «%s»" % acc["name"]) if acc.get("name") else "",
                                           len(games))

    def go():
        ok.setEnabled(False)
        set_tone(msg)
        msg.setText("⏳ جاري الربط وجلب قائمة ألعابك...")

        def job():
            try:
                result["ok"] = work()
            except Exception as ex:  # noqa
                result["err"] = str(ex) if isinstance(ex, StoreError) or re.search(r"[؀-ۿ]", str(ex)) \
                    else friendly_error(ex)

            def done():
                try:
                    if "err" in result:
                        ok.setEnabled(True)
                        set_tone(msg, "bad")
                        msg.setText(result.pop("err"))
                    else:
                        d.accept()
                except RuntimeError:
                    pass
            self.bridge.ui.emit(done)
        threading.Thread(target=job, daemon=True).start()
    bb.accepted.connect(go)
    if d.exec() == QtWidgets.QDialog.DialogCode.Accepted:
        self.toast(result.get("ok", "✔ تم الربط"), "ألعابك الآن في المكتبة، والتي ليست على جهازك في «غير مثبتة».",
                   actions=(("اعرضها", lambda: self.stores_open(kind)),))
        self.accounts_after_link()
        return True
    return False


def steam_windows_download(self, g, mac=None):
    """«حمّل نسخة ويندوز»: عبر ستيم لويندوز المخفي إن كان داخلاً (دخول QR)، وإلا SteamCMD بكلمة المرور."""
    def start(opts):
        self.dl_boot()
        dl_enqueue(g, None, opts)
        self._dl_after_enqueue(g)
    if steamwin_installed() and steamwin_logged_in():
        self.install_sheet(g, start, mac)
        return
    if sys.platform == "darwin" and steam_agent_sid():  # دخلت برمز QR: يبقى تجهيز ستيم لويندوز (صفحة 3)
        self.steam_unified_login(lambda: self.steam_windows_download(g), page=2)
        return
    if not steamcmd_path():
        self.install_runtime_ui(install_steamcmd, "SteamCMD", "⏳ تجهيز SteamCMD (أداة Valve لتحميل ألعاب ستيم)...",
                                then=lambda: self.steam_windows_download(g), title="ألعاب ستيم لويندوز")
        return
    if not steamcmd_user():
        self.steam_unified_login(lambda: self.steam_windows_download(g), pw_first=True)
        return
    self.install_sheet(g, start)


def qr_pixmap(self, text, size):
    """رمز QR بحجم size نقطة (بدقة الشاشة)، أو None إن لم تتوفر مكتبة segno."""
    segno = _ensure_module("segno", "segno", lambda *_: None)
    if segno is None:
        return None
    m = [list(r) for r in segno.make(text, error="m", boost_error=False).matrix_iter(border=2)]
    n = len(m)
    scr = QtWidgets.QApplication.primaryScreen()
    dpr = scr.devicePixelRatio() if scr else 1.0
    px = int(size * dpr)
    img = QtGui.QImage(px, px, QtGui.QImage.Format.Format_RGB32)
    img.fill(QtGui.QColor("#ffffff"))
    p = QtGui.QPainter(img)
    cell = px / n
    for y, row in enumerate(m):
        for x, on in enumerate(row):
            if on:
                p.fillRect(QtCore.QRectF(x * cell, y * cell, cell + 0.5, cell + 0.5), QtGui.QColor("#171a21"))
    p.end()
    pm = QtGui.QPixmap.fromImage(img)
    pm.setDevicePixelRatio(dpr)
    return pm


def steam_logo_badge(self, badge, height=22):
    """يضع شعار ستيم الرسمي في الشارة بدقة الشاشة (Retina)، ويبقي الكلمة إن لم يتوفر الشعار."""
    def show(path):
        rd = QtGui.QImageReader(path)
        sz = rd.size()
        if not sz.isValid() or sz.height() <= 0:
            return False
        dpr = max(1.0, badge.devicePixelRatioF())
        w = round(sz.width() * height / sz.height())
        rd.setScaledSize(QtCore.QSize(round(w * dpr), round(height * dpr)))
        img = rd.read()
        if img.isNull():
            return False
        pm = QtGui.QPixmap.fromImage(img)
        pm.setDevicePixelRatio(dpr)
        badge.setPixmap(pm)
        badge.setToolTip("Steam")
        badge.setAccessibleName("Steam")
        return True
    p = steam_logo_file()
    if p and show(p):
        return
    got = {}
    threading.Thread(target=lambda: got.setdefault("p", fetch_steam_logo()), daemon=True).start()
    tries = [0]

    def poll():
        tries[0] += 1
        if "p" in got:
            if got["p"]:
                try:
                    show(got["p"])
                except RuntimeError:  # أُغلقت النافذة
                    pass
            return
        if tries[0] < 40:
            QtCore.QTimer.singleShot(250, poll)
    QtCore.QTimer.singleShot(250, poll)


def steam_unified_login(self, then=None, page=0, pw_first=False):
    """معالج دخول ستيم على الماك، ثلاث صفحات: (1) حسابك: الاسم وكلمة المرور (تذهب إلى SteamCMD ولا تُحفظ)،
    (2) تأكيد الدخول: موافقة الجوال أو رمز Steam Guard، ثم قائمة الألعاب من الدخول نفسه، (3) الألعاب المحمية: تجهيز ستيم
    لويندوز والدخول فيه برمز QR. page=2: من أول لعبة محمية. يعيد True إن اكتمل."""
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("الدخول إلى ستيم")
    d.setFixedWidth(620)
    v = QtWidgets.QVBoxLayout(d)
    v.setContentsMargins(32, 28, 32, 24)
    v.setSpacing(14)
    hdr = QtWidgets.QHBoxLayout()
    dots = []
    for _i in range(3):
        dl = QtWidgets.QLabel()
        dl.setObjectName("wizDot")
        dots.append(dl)
        hdr.addWidget(dl)
    hdr.addStretch(1)
    stepl = label("", "muted")
    hdr.addWidget(stepl)
    v.addLayout(hdr)
    top = QtWidgets.QHBoxLayout()
    badge = QtWidgets.QLabel("Steam")
    badge.setObjectName("steamLogo")
    top.addWidget(badge)
    self.steam_logo_badge(badge)
    title = label("", "h1")
    top.addWidget(title)
    top.addStretch(1)
    v.addLayout(top)
    body = label("", "muted", True)
    v.addWidget(body)
    stack = QtWidgets.QStackedWidget()
    v.addWidget(stack)
    v.addStretch(1)
    foot = QtWidgets.QHBoxLayout()
    foot.addStretch(1)
    back = button("→  رجوع")
    nxt = button("التالي  ←", "accent")
    nxt.setObjectName("wizNext")
    for b_ in (back, nxt):
        b_.setMinimumHeight(40)
        foot.addWidget(b_)
    v.addLayout(foot)

    def card():
        f = QtWidgets.QFrame()
        f.setObjectName("card")
        lay = QtWidgets.QVBoxLayout(f)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)
        return f, lay

    def line(name, pw=False, ph=""):
        e = QtWidgets.QLineEdit()
        e.setObjectName(name)
        e.setMinimumHeight(42)
        e.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
        if pw:
            e.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        if ph:
            e.setPlaceholderText(ph)
        return e
    # الصفحة 1: حسابك — برمز QR من جوالك (وكيلنا، بلا كلمة مرور)، أو باسم الحساب وكلمة المرور (SteamCMD)
    f1, l1 = card()
    qbox = QtWidgets.QWidget()
    qbox.setMinimumHeight(200)
    ql = QtWidgets.QHBoxLayout(qbox)
    ql.setContentsMargins(0, 0, 0, 0)
    ql.setSpacing(18)
    qr = QtWidgets.QLabel()
    qr.setObjectName("wizQr")
    qr.setFixedSize(196, 196)
    qr.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
    ql.addWidget(qr)
    qtx = QtWidgets.QVBoxLayout()
    qtx.addWidget(label("ادخل بجوالك", "cardTitle"))
    qtx.addWidget(label("1.  افتح تطبيق ستيم في جوالك\n2.  اضغط أيقونة الدرع أسفل التطبيق\n3.  امسح هذا الرمز ووافق",
                        None, True))
    qst = label("⏳  تجهيز الرمز...", "muted", True)
    qst.setObjectName("wizQrState")
    qtx.addWidget(qst)
    qtx.addStretch(1)
    ql.addLayout(qtx, 1)
    l1.addWidget(qbox)
    pwmode = QtWidgets.QPushButton("أو ادخل باسم الحساب وكلمة المرور")
    pwmode.setObjectName("wizPwMode")
    pwmode.setFlat(True)
    pwmode.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
    l1.addWidget(pwmode)
    pwbox = QtWidgets.QWidget()
    pl_ = QtWidgets.QVBoxLayout(pwbox)
    pl_.setContentsMargins(0, 0, 0, 0)
    pl_.setSpacing(DS_SPACE[3])
    user = line("wizUser", ph="اسم الحساب (لا البريد)")
    user.setText(steamcmd_user())
    pw = line("wizPass", True)
    pl_.addWidget(self.ds_field("اسم الحساب", user))
    pl_.addWidget(self.ds_field("كلمة المرور", pw))
    pl_.addWidget(label("🔒  كلمة المرور تذهب مباشرة إلى SteamCMD (أداة Valve الرسمية)، والبرنامج لا يحفظها ولا يسجّلها.",
                        "muted", True))
    pwbox.setVisible(False)
    l1.addWidget(pwbox)
    err1 = label("", "dlgError", True)
    l1.addWidget(err1)
    stack.addWidget(f1)
    # الصفحة 2: تأكيد الدخول
    f2, l2 = card()
    wait = label("⏳  الاتصال بستيم...", "setH2", True)
    l2.addWidget(wait)
    hint = label("", "muted", True)
    l2.addWidget(hint)
    crow = QtWidgets.QHBoxLayout()
    code = line("wizCode", ph="الرمز")
    code.setMaximumWidth(160)
    cgo = button("تأكيد", "accent")
    cgo.setObjectName("wizCodeGo")
    crow.addWidget(code)
    crow.addWidget(cgo)
    crow.addStretch(1)
    l2.addLayout(crow)
    okl = label("", None, True)
    okl.setObjectName("wizOk")
    l2.addWidget(okl)
    stack.addWidget(f2)
    # الصفحة 3: الألعاب المحمية
    f3, l3 = card()
    now = QtWidgets.QRadioButton("جهّزه الآن  (مستحسن)")
    later = QtWidgets.QRadioButton("لاحقاً، عند أول لعبة محمية")
    now.setChecked(True)
    rr = QtWidgets.QHBoxLayout()
    rr.addWidget(now)
    rr.addWidget(later)
    rr.addStretch(1)
    l3.addLayout(rr)
    pb = QtWidgets.QProgressBar()
    pb.setTextVisible(False)
    pb.setFixedHeight(10)
    pb.setVisible(False)
    l3.addWidget(pb)
    STEP3_QR = "امسح رمز QR في نافذة ستيم التي ستُفتح، أو وافق من جوالك"
    steps3 = [label(t, None, True) for t in ("تحميل ستيم لويندوز وتثبيته", STEP3_QR,
                                             "ستيم لويندوز جاهز للألعاب المحمية")]
    for x in steps3:
        l3.addWidget(x)
    stack.addWidget(f3)
    TITLES = (("حسابك في ستيم", "دخول واحد يُظهر كل ألعابك في المكتبة مع وقت لعبك، ويسمح بتحميل ألعاب ويندوز "
                                "على الماك. بلا كلمة مرور: وافق من تطبيق ستيم في جوالك."),
              ("تأكيد الدخول", "ستيم يطلب التأكد أنك صاحب الحساب (Steam Guard)."),
              ("تشغيل الألعاب المحمية", "بعض ألعاب ستيم لا تعمل إلا وبرنامج ستيم يعمل معها. يجهّز البرنامج ستيم لويندوز داخله "
                                        "مرة واحدة (حوالي 850 ميغابايت)، ثم تدخل فيه برمز QR من جوالك، فتعمل كل الألعاب "
                                        "بعدها بلا أي دخول."))
    st = {"lg": None, "sid": None, "phase": "", "s3": "", "user": "", "qr": None, "via": ""}

    def qr_show(url):
        pm = self.qr_pixmap(url, 180)
        if pm is None:  # بلا مكتبة الرمز: الرابط نفسه يُفتح من الجوال
            qr.setText(url)
            qr.setWordWrap(True)
        else:
            qr.setPixmap(pm)

    def qr_start():
        st["qr"] = None
        qst.setText("⏳  تجهيز الرمز...")

        def job():
            try:
                s_ = steam_qr_begin()
                err = None
            except Exception as ex:  # noqa
                s_, err = None, ex

            def ui():
                if err is not None:
                    qst.setText("✘ تعذّر تجهيز الرمز: %s" % friendly_error(err))
                    return
                st["qr"] = s_
                qr_show(s_["url"])
                qst.setText("📱  بانتظار المسح والموافقة من جوالك...")
                QtCore.QTimer.singleShot(int(s_["interval"] * 1000), qr_poll)
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def qr_poll():
        s_ = st["qr"]
        if s_ is None or not d.isVisible() or pwbox.isVisible() or st["sid"]:
            return
        old = s_["url"]

        def job():
            try:
                acc, err = steam_qr_poll(s_), None
            except Exception as ex:  # noqa
                acc, err = None, ex

            def ui():
                if st["qr"] is not s_:
                    return
                if err is not None:  # انتهت الجلسة (مثلاً تُرك الرمز طويلاً): رمز جديد
                    qr_start()
                    return
                if acc is None:
                    if s_["url"] != old:
                        qr_show(s_["url"])
                    QtCore.QTimer.singleShot(int(s_["interval"] * 1000), qr_poll)
                    return
                st.update(sid=acc["sid"], user=acc["name"], via="agent")
                qst.setText("✔  دخلت باسم %s — أجلب قائمة ألعابك..." % (acc["name"] or acc["sid"]))
                agent_list(acc)
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def agent_list(acc):
        def job():
            try:
                store_logout_list_only("steam")
                _acc, n = steam_link(acc["sid"], "", via="agent")
                msg = "✔  دخلت باسم %s — %s لعبة في قائمتك" % (acc["name"] or acc["sid"], "{:,}".format(n))
            except Exception as ex:  # noqa
                msg = "✔  دخلت إلى ستيم، لكن تعذّر جلب قائمة ألعابك الآن: %s" % friendly_error(ex)

            def ui():
                qst.setText(msg)
                set_tone(qst, "ok")
                nxt.setEnabled(True)
                self.accounts_after_link()
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def pw_mode():
        qbox.setVisible(False)
        pwmode.setVisible(False)
        pwbox.setVisible(True)
        st["qr"] = None
        nxt.setEnabled(True)
        user.setFocus()
    pwmode.clicked.connect(pw_mode)
    if pw_first:  # تحميل ألعاب ويندوز ما زال عبر SteamCMD: يحتاج دخوله (مرة واحدة)
        pw_mode()

    def mark(i, state):  # حالة سطر في الصفحة 3: wait / now / done
        t = steps3[i].text().split("  ", 1)[-1]
        ic, tone = {"wait": ("○", "muted"), "now": ("⏳", "accent"), "done": ("✔", "ok")}[state]
        steps3[i].setText("%s  %s" % (ic, t))
        set_tone(steps3[i], tone)

    def go(i):
        d.setProperty("page", i)
        stack.setCurrentIndex(i)
        title.setText(TITLES[i][0])
        body.setText(TITLES[i][1])
        stepl.setText("الخطوة %d من 3" % (i + 1))
        for k_, dl in enumerate(dots):
            dl.setFixedSize(32 if k_ == i else 8, 8)
            if dl.property("on") != ("true" if k_ <= i else "false"):
                dl.setProperty("on", "true" if k_ <= i else "false")
                repolish(dl)
        back.setText("إلغاء" if i == page else "→  رجوع")  # أول صفحة: إلغاء؛ بعدها: رجوع
        nxt.setText("إنهاء  ✔" if i == 2 else "التالي  ←")
        nxt.setEnabled((i == 0 and (pwbox.isVisible() or bool(st["sid"]))) or (i == 1 and bool(st["sid"]))
                       or (i == 2 and st["s3"] in ("", "done")))
        if i == 0 and not pwbox.isVisible() and not st["sid"] and st["qr"] is None:
            qr_start()
        if i == 1 and not st["sid"]:
            for w_ in (code, cgo):
                w_.setVisible(False)
        if i == 2 and not st["s3"]:
            for k_ in range(3):
                mark(k_, "done" if (k_ == 0 and steamwin_installed()) else "wait")
            if steamwin_installed() and steamwin_logged_in():
                for k_ in range(3):
                    mark(k_, "done")
                st["s3"] = "done"
                nxt.setEnabled(True)

    def on_event(kind, val):
        def ui():
            lg = st["lg"]
            if kind == "password":
                lg.send(pw.text())
                pw.clear()  # لا تبقى كلمة المرور في النافذة
                wait.setText("⏳  الدخول إلى ستيم...")
            elif kind in ("guard", "email"):
                wait.setText("اكتب رمز Steam Guard " + ("من تطبيق ستيم في جوالك" if kind == "guard" else "الذي وصلك في البريد"))
                hint.setText("")
                for w_ in (code, cgo):
                    w_.setVisible(True)
                code.clear()
                code.setFocus()
            elif kind == "mobile":
                wait.setText("📱  وافق على الدخول من تطبيق ستيم في جوالك")
                hint.setText("⏳ بانتظار موافقتك... (تنتقل الصفحة وحدها بعدها)")
            elif kind == "ok":
                st["sid"] = val
                steamcmd_save_account(st["user"], val)
                for w_ in (code, cgo):
                    w_.setVisible(False)
                wait.setText("✔  دخلت إلى ستيم")
                hint.setText("⏳ جلب قائمة ألعابك...")
                link_list(val)
            elif kind == "fail":
                st["lg"] = None
                err1.setText("✘ " + (val or "تعذّر الدخول"))
                go(0)
            elif kind == "exit" and not st["sid"] and d.property("page") == 1 and st["lg"] is not None:
                st["lg"] = None
                err1.setText("✘ توقف SteamCMD قبل اكتمال الدخول. حاول مرة أخرى.")
                go(0)
        self.bridge.ui.emit(ui)

    def link_list(sid):
        def job():
            try:
                store_logout_list_only("steam")
                _acc, n = steam_link(sid, "", via="steamcmd")
                msg = "✔  دخلت باسم %s — %s لعبة في قائمتك" % (st["user"], "{:,}".format(n))
            except Exception as ex:  # noqa
                msg = "✔  دخلت إلى ستيم، لكن تعذّر جلب قائمة ألعابك الآن: %s" % friendly_error(ex)

            def ui():
                hint.setText("")
                okl.setText(msg)
                nxt.setEnabled(True)
                self.accounts_after_link()
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def send_code():
        if code.text().strip() and st["lg"]:
            st["lg"].send(code.text().strip())
            code.clear()
            for w_ in (code, cgo):
                w_.setVisible(False)
            wait.setText("⏳  التحقق من الرمز...")
    cgo.clicked.connect(send_code)
    code.returnPressed.connect(send_code)

    def steam3():
        """الصفحة 3 «جهّزه الآن»: تثبيت ستيم لويندوز (إن لزم) ← نافذته باسمك ← انتظار الدخول فيه."""
        st["s3"] = "busy"
        nxt.setEnabled(False)
        now.setEnabled(False)
        later.setEnabled(False)
        name = st["user"] or steamcmd_user()

        def prog(a, b):
            self.bridge.ui.emit(lambda: (pb.setRange(0, 100), pb.setValue(int(a * 100 / max(b, 1)))))

        def job():
            err = None
            try:
                if not steamwin_installed():
                    self.bridge.ui.emit(lambda: (pb.setVisible(True), pb.setRange(0, 0), mark(0, "now")))
                    install_steamwin(prog, lambda t: None)
                self.bridge.ui.emit(lambda: (pb.setVisible(False), mark(0, "done"), mark(1, "now")))
                if not steamwin_logged_in():
                    steamwin_set_user(name)
                    steamwin_start([], os.path.join(CACHE_DIR, "logs", "steamwin.log"))
            except Exception as ex:  # noqa
                err = friendly_error(ex)

            def ui():
                if err:
                    st["s3"] = ""
                    pb.setVisible(False)
                    steps3[0].setText("✘  تعذّر تجهيز ستيم لويندوز: %s" % err)
                    set_tone(steps3[0], "bad")
                    nxt.setText("حاول مرة أخرى")
                    nxt.setEnabled(True)
                    for r_ in (now, later):
                        r_.setEnabled(True)
                    return
                poll()
            self.bridge.ui.emit(ui)
        threading.Thread(target=job, daemon=True).start()

    def poll():
        if not d.isVisible():
            return
        upd = steamwin_update_progress()
        if upd:  # ستيم يحدّث نفسه أول مرة (حوالي 600 ميغابايت على جهاز المستخدم) قبل نافذة الدخول
            steps3[1].setText("⏳  ستيم يحدّث نفسه قبل فتح نافذة الدخول: %d من %d ميغابايت" % (upd[0] // 1024,
                                                                                         upd[1] // 1024))
            pb.setVisible(True)
            pb.setRange(0, 100)
            pb.setValue(int(upd[0] * 100 / max(upd[1], 1)))
        elif st.get("upd"):
            pb.setVisible(False)
            steps3[1].setText("⏳  " + STEP3_QR)
        st["upd"] = bool(upd)
        if steamwin_logged_in():
            pb.setVisible(False)
            for k_ in range(3):
                mark(k_, "done")
            st["s3"] = "done"
            nxt.setText("إنهاء  ✔")
            nxt.setEnabled(True)
            return
        QtCore.QTimer.singleShot(2000, poll)

    def on_next():
        i = d.property("page")
        if i == 0:
            if st["via"] == "agent" and st["sid"]:  # دخلت برمز QR: لا صفحة تأكيد
                go(2)
                return
            if not steamcmd_path():  # الدخول بكلمة المرور يحتاج أداة Valve الرسمية (مرة واحدة)
                d.reject()
                self.install_runtime_ui(install_steamcmd, "SteamCMD",
                                        "⏳ تجهيز أداة الدخول إلى ستيم (من Valve، مرة واحدة)...",
                                        then=lambda: self.steam_unified_login(then), title="الدخول إلى ستيم")
                return
            if not user.text().strip() or not pw.text():
                err1.setText("اكتب اسم الحساب وكلمة المرور.")
                return
            err1.setText("")
            st.update(user=user.text().strip(), sid=None)
            okl.setText("")
            hint.setText("")
            wait.setText("⏳  الاتصال بستيم...")
            st["lg"] = SteamCmdLogin(st["user"], on_event)
            go(1)
            try:
                st["lg"].start()
            except Exception as ex:  # noqa
                st["lg"] = None
                err1.setText("✘ %s" % ex)
                go(0)
        elif i == 1:
            go(2)
        elif later.isChecked() or st["s3"] == "done":
            d.accept()
        elif st["s3"] in ("", "fail"):
            steam3()
    nxt.clicked.connect(on_next)
    back.clicked.connect(lambda: d.reject() if d.property("page") == page else
                         go(0 if st["via"] == "agent" else max(page, d.property("page") - 1)))
    pw.returnPressed.connect(on_next)
    if page == 2:
        st["user"] = steamcmd_user()
        st["sid"] = steamcmd_sid() or "-"
    go(page)
    self._steam_login_dlg = d
    ok = d.exec() == QtWidgets.QDialog.DialogCode.Accepted
    if st["lg"] is not None and not st["sid"]:
        st["lg"].stop()
    pw.clear()
    if ok and then:
        then()
    return ok and (page == 2 or bool(st["sid"]))
