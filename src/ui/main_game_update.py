# @arabizer-part indent=8
# ================= تحديث الألعاب وإصداراتها (زر «تحديث» في صفحة اللعبة) =================
def game_update_start(self, p):
    """ينزّل النسخة الجديدة إلى مجلد جديد: F95zone من المتجر المدمج (تختار رابط التحميل)، و itch.io من المتصفح
    (يُلتقط الملف من مجلد التنزيلات). بعد التثبيت: game_update_installed."""
    e = lib_get(p) or {}
    ver, src = e.get("new_ver"), game_update_source(e)
    if not ver or not src:
        return
    key = game_update_key(e, ver)
    title = "%s v%s" % (game_versions_base_name(e), ver)
    self.dl_boot()
    if src == "f95":
        dl_enqueue({"store": "f95", "id": upd_f95_thread(e["page_url"]), "key": key, "title": title, "url": e["page_url"]})
        dl_update(key, status="browser", update_of=p, ver=ver, ext_url=e["page_url"], ext_host="f95zone.to",
                  browser_t=time.time())
        self.open_f95_store(e["page_url"], pick=True)
        how = "اختر رابط التنزيل من صفحة اللعبة في F95zone، ويكمل البرنامج الباقي وحده."
    else:
        dl_enqueue({"store": "itch", "id": "", "key": key, "title": title, "url": e["page_url"]})
        dl_update(key, status="browser", update_of=p, ver=ver, ext_url=e["page_url"], ext_host="itch.io",
                  browser_t=time.time())
        QtGui.QDesktopServices.openUrl(QtCore.QUrl(e["page_url"]))
        how = "نزّل الملف من صفحة اللعبة في المتصفح، ويلتقطه البرنامج من مجلد التنزيلات ويكمل وحده."
    lib_set(p, upd_key=key, upd_to=ver)
    self.toast("⬇ تحديث %s إلى v%s" % (e.get("name") or game_name(p), ver), how)
    self.ops_refresh()
    if self.game_path == p:
        self.open_game(p)


def game_update_progress_card(self, p, e):
    """مكان إشعار «نسخة جديدة»: تقدّم التحديث (التنزيل ← التثبيت ← نقل الحفظ والترجمات ← تعريب الجديد)."""
    # بعد إعادة فتح البرنامج والتحديث ينتظر: مدير التنزيلات لم يبدأ بعد (Sentry GAME-ARABIZER-APP-4:
    # «'Main' object has no attribute 'dl_prog'»)، وبدونه لا يُلتقط ملف التحديث من مجلد التنزيلات أيضاً
    self.dl_boot()
    box = QtWidgets.QFrame()
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(6)
    row = QtWidgets.QHBoxLayout()
    ttl = label("⬇  تحديث إلى v%s…" % (e.get("upd_to") or ""), "cardTitle")
    row.addWidget(ttl)
    row.addStretch(1)
    amt = label("", "muted")
    row.addWidget(amt)
    key = e.get("upd_key")
    row.addWidget(button("إلغاء", "pillBtn", lambda: (self.dl_cancel_ui(key) if hasattr(self, "dl_cancel_ui")
                                                      else dl_cancel(key), lib_set(p, upd_key=None, upd_to=None),
                                                      QtCore.QTimer.singleShot(300, lambda: self.open_game(p)))))
    v.addLayout(row)
    bar = ProgressLine(3)
    v.addWidget(bar)
    steps = label("", "muted", True)
    v.addWidget(steps)
    names = ("التنزيل", "التثبيت", "نقل الحفظ والترجمات", "تعريب الجديد")

    def tick():
        try:
            j = dl_load().get(key) or {}
            st = j.get("status")
            a, b, _sp = self.dl_prog.get(key, (0, j.get("size") or 0, 0))
            if st == "browser":
                amt.setText("بانتظار اختيارك رابط التنزيل" if (j.get("ext_host") == "f95zone.to") else "بانتظار الملف في التنزيلات")
                bar.setRange(0, 0)
                cur = 0
            elif st in ("downloading", "queued", "paused"):
                amt.setText("%d / %d ميغابايت" % (a >> 20, b >> 20) if b else "")
                bar.setRange(0, 100)
                bar.setValue(int(100 * a / b) if b else 0)
                cur = 0
            elif st == "installing":
                amt.setText("")
                bar.setRange(0, 0)
                cur = 1
            elif st == "error":
                amt.setText(j.get("err") or "تعذر التنزيل")
                bar.setRange(0, 100)
                bar.setValue(0)
                cur = 0
            else:
                cur = 2
            steps.setText("     ".join(("● " if i == cur else "✔ " if i < cur else "○ ") + n for i, n in enumerate(names)))
            if st in (None, "done", "cancelled"):
                tm.stop()
        except RuntimeError:  # الصفحة أُغلقت
            tm.stop()
    tm = QtCore.QTimer(box)
    tm.timeout.connect(tick)
    tm.start(1000)
    tick()
    return box


def game_update_installed(self, old, new, ver):
    """ثُبّتت النسخة الجديدة: إصداران لبطاقة واحدة، ونقل الحفظ والإعدادات، ثم تعريب الجديد فقط."""
    if not new or not os.path.isdir(new):
        self.toast("تعذر تثبيت التحديث", "لم أجد مجلد النسخة الجديدة.", tone="warn")
        return
    self.statusBar().showMessage("⏳ نقل حفظ اللعبة وإعداداتها إلى v%s…" % ver)

    def job():  # في الخلفية: بيئة Windows للعبة قد تكون كبيرة
        bad = []
        try:
            n, got = game_version_adopt(old, new, ver, failed=bad)
            err = None
        except Exception as ex:  # noqa
            n, got, err = 0, None, friendly_error(ex)
        self.bridge.ui.emit(lambda: done(n, got, err, bad))

    def done(n, got, err, bad):
        self.statusBar().clearMessage()
        if err:
            self.toast("تعذر ربط النسخة الجديدة", err, tone="warn")
            return
        lib_set(got, upd_ask_old=old, upd_saves=n, upd_save_err=bad[0] if bad else None)
        self.refresh_library()
        self.open_game(got)
        if bad:
            self.toast("ثُبّتت v%s، ولم يُنقل كل الحفظ" % ver, "حفظك باقٍ مع النسخة القديمة. السبب: %s" % bad[0], tone="warn")
        else:
            self.toast("✔ ثُبّتت v%s" % ver, "نُقل الحفظ والإعدادات — يُعرَّب الجديد الآن." if n else
                       "نُقلت الإعدادات، ولم نجد حفظاً ننقله — يُعرَّب الجديد الآن.")
        self.start_job(got)
    threading.Thread(target=job, daemon=True).start()


def game_update_ask_old(self, new, old, r):
    """بعد تعريب النسخة الجديدة: حذف القديمة أم إبقاؤها (تبقى في قائمة الإصدارات وتُحذف لاحقاً من ⋯)."""
    eo, en = lib_get(old), lib_get(new) or {}
    if not eo or not os.path.isdir(old):
        return

    def job():
        sz = dir_size(old)
        self.bridge.ui.emit(lambda: show(sz))

    def show(sz):
        d = QtWidgets.QDialog(self)
        d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        d.setWindowTitle("تحديث اللعبة")
        d.setMinimumWidth(480)
        v = QtWidgets.QVBoxLayout(d)
        v.addWidget(label("✔ حُدّثت «%s» إلى v%s" % (en.get("group_name") or en.get("name") or game_name(new),
                                                    en.get("ver_label") or ""), "h2"))
        err = en.get("upd_save_err")
        v.addWidget(label(("نُقلت الترجمات، ولم يُنقل كل الحفظ: %s. لا تحذف النسخة القديمة قبل أن تتأكد من حفظك في الجديدة. " % err if err else
                           "نُقل الحفظ والترجمات. " if en.get("upd_saves") else
                           "نُقلت الترجمات، ولم نجد حفظاً ننقله. افتح الجديدة وتأكد قبل حذف القديمة. ")
                          + (r.get("title") or "").lstrip("✔ ").strip(), None, True))
        v.addWidget(label("النسخة القديمة (v%s، %s) ما زالت في مكانها." % (eo.get("ver_label") or "?", fmt_size(sz)),
                          "muted", True))
        row = QtWidgets.QHBoxLayout()
        sure = en.get("upd_saves") and not err  # وإلا فالخيار الظاهر إبقاؤها: قد يكون الحفظ فيها وحدها
        dele = button("حذف النسخة القديمة", "accentPill" if sure else "pillBtn", d.accept)
        dele.setAccessibleName("updDeleteOld")
        keep = button("إبقاؤها", "pillBtn" if sure else "accentPill", d.reject)
        for b_ in (dele, keep) if sure else (keep, dele):
            row.addWidget(b_)
        row.addStretch(1)
        v.addLayout(row)
        if d.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.game_version_delete(old, ask=False)
    threading.Thread(target=job, daemon=True).start()


def game_version_delete(self, path, ask=True):
    """حذف إصدار من إصدارات اللعبة: مجلده إلى سلة المهملات، ويبقى الإصدار المختار للعب كما هو."""
    e = lib_get(path)
    if not e:
        return
    if ask and QtWidgets.QMessageBox.question(
            self, "حذف إصدار", "حذف إصدار v%s؟ يُنقل مجلده إلى سلة المهملات (ومعه حفظه في مجلده)." % (
                e.get("ver_label") or "?")) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    st, info = uninstall_game(e, keep_files=False)
    if st == "error":
        self.toast("تعذر حذف الإصدار", info or "", tone="warn")
    else:
        self.toast("🗑 حُذف إصدار v%s" % (e.get("ver_label") or "?"), "نُقل مجلده إلى سلة المهملات.")
    self.refresh_library()
    if self.game_path == path:
        rest = [x for x in lib_load() if x.get("group") == e.get("group")]
        if rest:
            self.open_game(next((x for x in rest if x.get("ver_current")), rest[0])["path"])
        else:
            self.go(0)
    elif self.game_path:
        self.open_game(self.game_path)


def game_versions_sizes(self, combo):
    """يضيف حجم كل إصدار لقائمة الإصدارات في الخلفية."""
    paths = [combo.itemData(i) for i in range(combo.count())]

    def job():
        out = [(i, fmt_size(dir_size(q))) for i, q in enumerate(paths) if q and os.path.isdir(q)]

        def apply():
            try:
                for i, s in out:
                    if combo.itemData(i) == paths[i] and s not in combo.itemText(i):
                        combo.setItemText(i, combo.itemText(i) + "   ·   " + s)
            except RuntimeError:
                pass
        self.bridge.ui.emit(apply)
    threading.Thread(target=job, daemon=True).start()


def game_versions_delete_all(self, p):
    """حذف كل إصدارات اللعبة عدا المختار للعب."""
    old = [x for x in game_versions_old(lib_get(p) or {}) if os.path.isdir(x.get("path") or "")]
    if not old or QtWidgets.QMessageBox.question(
            self, "حذف الإصدارات الأخرى", "حذف %d إصدار (%s)؟ تُنقل مجلداتها إلى سلة المهملات." % (
                len(old), "، ".join("v" + (x.get("ver_label") or "?") for x in old))) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    for x in old:
        self.game_version_delete(x["path"], ask=False)

# ---------- لعبة لم تُفك بعد: مجلدها فيه ملف مضغوط فقط (تقرير Futa Concoction) ----------
def game_unpack_card(self, p, arc):
    box = QtWidgets.QFrame()
    box.setAccessibleName("gameUnpackCard")
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)
    v.addWidget(label("📦  اللعبة لم تُفك بعد", "cardTitle"))
    try:
        sz = fmt_size(os.path.getsize(arc))
    except OSError:
        sz = ""
    v.addWidget(label(os.path.basename(arc) + ("   ·   " + sz if sz else ""), "muted", True))
    row = QtWidgets.QHBoxLayout()
    ub = button("📦  فك الضغط هنا", "accentPill", lambda: self.game_unpack_ui(p, arc))
    ub.setAccessibleName("gameUnpackBtn")
    row.addWidget(ub)
    row.addWidget(button("فتح المجلد", "pillBtn", lambda: self.open_folder(p)))
    row.addStretch(1)
    v.addLayout(row)
    return box

def game_unpack_ui(self, p, arc, then_arabize=False):
    """يفك الأرشيف داخل مجلد اللعبة، يعيد فحصها، ثم يسأل: حذف الملف المضغوط أم إبقاؤه؟"""
    def installer(prog, step):
        step("⏳ فك %s ... (الملفات الكبيرة تأخذ دقائق)" % os.path.basename(arc))
        game_unpack(p, arc)

    def then():
        info = detect_game(p)
        lib_set(p, engine=info.get("engine"), label=info.get("label"))
        self.refresh_library()
        self.open_game(p)
        if then_arabize:  # من «عرّب الآن»: الملف المضغوط يبقى، والتعريب يبدأ وحده
            if info.get("engine") != "custom":
                self.start_job(p)
            return
        eng = info.get("label") if info.get("engine") != "custom" else "لم أتعرف على محركها"
        try:
            sz = fmt_size(os.path.getsize(arc))
        except OSError:
            return
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("فُكّت اللعبة")
        box.setText("✔ فُكّت اللعبة — %s\n\nحذف الملف المضغوط (%s)؟" % (eng, sz))
        b_del = box.addButton("حذف", QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("إبقاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is b_del:
            for x in _archive_parts(arc):
                try:
                    os.remove(x)
                except OSError:
                    pass
            self.open_game(p)
    self.install_runtime_ui(installer, "فك الضغط", "⏳ فك ضغط اللعبة...", then, title="فك الضغط")
