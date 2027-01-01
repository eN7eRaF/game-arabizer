# @arabizer-part indent=8
# ================= لعبة من متجر برموز (GOG وEpic Games وAmazon Games) في صفحتها: تحديثها، والتحقق من ملفاتها =================
STORE_UPD_AGE = 20 * 3600  # ثوانٍ بين فحصين لوجود نسخة أحدث من اللعبة


def store_game_busy(self, dest):
    """سبب يمنع تبديل ملفات اللعبة الآن (تعمل، أو تُعرَّب)، أو None. يُسأل من خيط التنزيل قبل نقل الملفات."""
    d = os.path.abspath(dest)

    def mine(p):
        p = os.path.abspath(p or "/")
        return p == d or p.startswith(d + os.sep)
    if any(mine(p) for p in set(self.running) | set(getattr(self, "ext_running", {}) or {}) | set(getattr(self, "launching", ()))):
        return "اللعبة تعمل الآن. أغلقها ثم أعد المحاولة. ما نزل محفوظ."
    if self.busy and mine(getattr(self, "job_root", None)):
        return "اللعبة تُعرَّب الآن. أعد المحاولة بعد انتهاء التعريب. ما نزل محفوظ."
    return None


def store_files_busy(self, p):
    """سبب يمنع لمس ملفات اللعبة: التحديث يكتب فيها الآن. أو None."""
    if p in self.patching:
        return "الباتش «%s» يُركَّب الآن على هذه اللعبة. انتظر حتى ينتهي." % self.patching[p][0]
    j = epic_job_for(p)  # GOG وAmazon ينزّلان جانباً وينقلان في الآخر، وEpic يكتب في مكانها
    return "ملفات اللعبة تُحدَّث أو تُفحص الآن. انتظر حتى يكتمل ذلك في «التنزيلات»." if j and \
        j["key"] == getattr(self, "dl_active", None) else None


def store_files_hold(self, p, then):
    """قبل التشغيل: لعبة تُحدَّث الآن لا تُفتح. وما لم يكتمل تحديثها يُسأل عنها. True إن مُنع التشغيل."""
    why = self.store_files_busy(p)
    if why:
        self.toast("لا تُفتح اللعبة الآن", why, "warn", () if p in self.patching else (("عرض التنزيلات", lambda: self.open_downloads()),), 9000)
        return True
    j = epic_job_for(p)
    skip = self.__dict__.setdefault("_part_ok", set())
    if not j or not j.get("part") or p in skip:
        return False
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("تحديث لم يكتمل")
    box.setText("تحديث «%s» توقف قبل أن يكتمل، فبعض ملفاتها جديد وبعضها قديم. قد لا تعمل." % j["title"])
    go = box.addButton("أكمل التحديث", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    play = box.addButton("شغّلها كما هي", QtWidgets.QMessageBox.ButtonRole.DestructiveRole)
    box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is go:
        self.store_game_update(j["key"])
    elif box.clickedButton() is play:
        skip.add(p)
        then()
    return True


def store_game_job(self, p):
    """سجل اللعبة في التنزيلات إن كان البرنامج يدير ملفاتها، أو None."""
    j = files_job_for(p) or epic_job_for(p)
    return j if j and (j.get("gog_files") or j.get("epic_files") or j.get("amazon_files") or glob.glob(os.path.join(glob.escape(j["dest"]), "goggame-*.info"))) else None


def store_game_update(self, key):
    """ينزّل ما تغيّر في النسخة الأحدث وحده، ثم يعود التعريب من الذاكرة."""
    self.dl_resume(key)
    self.toast("⬇ تحديث " + ((dl_load().get(key) or {}).get("title") or ""),
               "ينزل ما تغيّر وحده، وحفظك وتعريبك باقيان. لا تفتح اللعبة حتى يكتمل.",
               actions=(("عرض التنزيلات", lambda: self.open_downloads()),))


def store_verify_ui(self, p):
    j = self.store_game_job(p)
    if not j:
        return
    title = "التحقق من الملفات"
    if j.get("status") in ("downloading", "installing", "queued"):
        QtWidgets.QMessageBox.information(self, title, "«%s» في التنزيلات الآن. أعد المحاولة بعد انتهائها." % j["title"])
        return
    why = self.store_game_busy(j["dest"])
    if why:
        QtWidgets.QMessageBox.information(self, title, why)
        return
    text = ("يقارن البرنامج ملفات «%s» بآخر نسخة في %s، وينزّل الناقص والتالف منها وحده. "
            "إعداداتك التي تحفظها اللعبة داخل مجلدها قد ترجع لأصلها." % (j["title"], STORE_NAMES[j["store"]]))
    e = lib_get(p) or {}
    if e.get("done") or e.get("updated"):
        text += "\n\nتعريبك يبقى. وما يُستبدل من ملفاته يُعاد تعريبه من الذاكرة."
    if QtWidgets.QMessageBox.question(self, title, text + "\n\nأبدأ الفحص؟") != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    dl_update(j["key"], verify=True)
    self.dl_resume(j["key"])
    self.toast("بدأ فحص «%s»" % j["title"], "تجد تقدّمه في «التنزيلات».",
               actions=(("عرض التنزيلات", lambda: self.open_downloads()),))


def store_files_done(self, j, root):
    """اكتمل تحديث لعبة مثبتة أو فحصها: ما تبدّل من ملفات لعبة معرّبة يُعاد تعريبه من الذاكرة."""
    e = lib_get(root) or {} if root else {}
    if root and j.get("changed"):
        lib_set(root, original=None)
        if (e.get("done") or e.get("updated")) and not e.get("restored"):
            r = game_update_check(root) or {"files": []}
            self._game_updates_found([(root, dict(r, newest=time.time()))])
    self.refresh_library()
    if root and self.game_path == root and self.pages.currentIndex() in (4, PAGE_GAME_SETTINGS):
        self.open_game(root)


def store_game_note(self, p, card):
    """تنبيه «نسخة أحدث» في صفحة اللعبة، وتقدّم التحديث في مكانه."""
    j = self.store_game_job(p)
    if not j or not j.get("update_ver") and j.get("status") == "done":
        return
    busy = j.get("status") != "done"
    row = QtWidgets.QHBoxLayout()
    text = self.dl_status_text(j) if busy else "نسخة أحدث متوفرة في " + STORE_NAMES[j["store"]]
    t = ar_label(text, "cardTitle", True)
    t.setTextFormat(Qt.TextFormat.PlainText)
    row.addWidget(t, 1)
    b = button("عرض التنزيلات", "pillBtn", lambda: self.open_downloads()) if busy else \
        button("تحديث", "accentPill", lambda: (self.store_game_update(j["key"]), self.open_game(p)))
    b.setAccessibleName("storeUpdateBtn")
    row.addWidget(b)
    box = card()
    box.addLayout(row)
    if not busy:
        box.addWidget(ar_label("ينزل ما تغيّر وحده. حفظك وتعريبك باقيان، ولا يُترجم إلا الجديد.", "muted", True))


def game_sec_store(self, p, e, sec):
    """قسم المتجر في إعدادات اللعبة: نسختها، وفحص ملفاتها."""
    j = self.store_game_job(p)
    if not j:
        return
    have = j.get("ver_name") or ""
    state = "نسخة أحدث متوفرة." if j.get("update_ver") else "تُفحص كل يوم، ويظهر الجديد هنا وفي صفحة اللعبة."
    upd = button("تحديث", "accentPill", lambda: self.store_game_update(j["key"])) if j.get("update_ver") else \
        button("فحص التحديث", "pillBtn", lambda: self.dl_check_updates_ui([j["key"]]))
    cloud = self.store_cloud_row(p, j) if j["store"] in STORE_CLOUDS else None
    sec["run"].append(self.set_group("\u200f" + STORE_NAMES[j["store"]], [
        self.set_row("نسخة اللعبة", "\u200f" + ("عندك \u2068%s\u2069. " % have if have else "") + state, upd),
        self.set_row("ملفات اللعبة", "يفحصها البرنامج وينزّل التالف والناقص منها وحده.",
                     button("تحقق وأصلح…", "pillBtn", lambda: self.store_verify_ui(p)))] + ([self.set_row(
            "إضافات اللعبة", "ما تملكه من إضافاتها، وتختار ما يبقى على جهازك.",
            button("إدارة الإضافات", "pillBtn", lambda: self.addons_show(p)))] if j["store"] in ("gog", "epic") else []) + ([cloud] if cloud else [])))


def store_updates_bg(self):
    """يفحص في الخلفية نسخ ألعاب المتاجر المثبتة، مرة كل يوم لكل لعبة. النتيجة في صفحة اللعبة والتنزيلات."""
    if getattr(self, "_store_upd_busy", False):
        return
    self._store_upd_busy = True

    def job():
        now = time.time()
        try:  # السجل والمجلدات تُقرأ هنا لا في خيط الواجهة: قرص نائم يوقفها ثواني
            keys = [j["key"] for j in dl_load().values()
                    if (j.get("gog_files") or j.get("epic_files") or j.get("amazon_files")) and j.get("status") == "done"
                    and store_account(j["store"]) and os.path.isdir(j.get("dest") or "") and now - (j.get("chk_t") or 0) > self.STORE_UPD_AGE]
            for k in keys:
                dl_update(k, chk_t=now)
            found = dl_check_updates(keys) if keys else []
        except Exception as ex:  # noqa
            _diag("store updates: %r" % ex)
            found = []

        def done():
            self._store_upd_busy = False
            names = [(dl_load().get(k) or {}).get("title") or "" for k in found]
            if names:
                self.statusBar().showMessage("نسخة أحدث متوفرة: " + "، ".join(names), 10000)
                self.dl_page_refresh(True)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()
