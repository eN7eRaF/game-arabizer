# @arabizer-part indent=8
# ================= ألعاب ينزّلها تطبيق ستيم الرسمي، وتقدّمها في «التنزيلات» =================
def steam_app_install(self, g):
    """يفتح تثبيت اللعبة في تطبيق ستيم، ويتابعه البرنامج من صفحة «التنزيلات» حتى يضيفها إلى المكتبة."""
    if not steam_app_here():
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle(g["title"])
        box.setText("تطبيق Steam غير مثبت على جهازك.")
        box.setInformativeText("هذه اللعبة ينزّلها تطبيق Steam الرسمي. ثبّته وادخل فيه بحسابك، ثم أعد المحاولة.")
        get = box.addButton("تنزيل Steam", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is get:
            self.open_url(STEAM_APP_GET)
        return
    self.dl_boot()
    self.open_url(store_install_uri(g))
    dl_app_add(g)
    self.stores_update_item(g["key"])
    self.dl_page_refresh(True)
    self.toast("فُتح التثبيت في Steam", "وافق على التثبيت في نافذته. تتابع «%s» من «التنزيلات»، وتُضاف إلى مكتبتك عند اكتمالها."
               % g["title"], actions=(("عرض التنزيلات", lambda: self.open_downloads()),))


def dl_app_watch(self):
    """كل 3 ثوانٍ: أين وصل تطبيق ستيم في ألعابه؟"""
    jobs = [j for j in dl_jobs() if j.get("status") == "app"]
    if not jobs or getattr(self, "_dl_app_busy", False):
        return
    self._dl_app_busy = True

    def job():
        got = []
        for j in jobs:
            try:
                st, a, b, path = steam_app_install_state(j["id"])
                root = store_add_to_library({"store": "steam", "id": j["id"], "key": j["key"], "title": j["title"],
                                             "url": j.get("url"), "path": path}) if st == "done" else None
                got.append((j, st, a, b, path, root))
            except Exception as ex:  # noqa — لعبة لا تُقرأ لا توقف متابعة غيرها
                _diag("steam app install %s: %r" % (j.get("id"), ex))

        def done():
            self._dl_app_busy = False
            for x in got:
                self.dl_app_apply(*x)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def dl_app_apply(self, j, st, a, b, path, root):
    key = j["key"]
    if (dl_load().get(key) or {}).get("status") != "app":  # أُزيلت من القائمة أثناء القراءة
        return
    if st != "done":
        spd = self.__dict__.setdefault("_dl_app_spd", {}).setdefault(key, {})
        if st == "get" and b:
            self.dl_prog[key] = (a, b, dl_speed_update(spd, a))
        else:
            self.dl_prog.pop(key, None)
        self.stores_update_item(key)
        return
    self.dl_prog.pop(key, None)
    self.__dict__.get("_dl_app_spd", {}).pop(key, None)
    dl_update(key, status="done", dest=path, done_t=time.time())
    if root:
        lib_set(root, dl_fresh=True)
    self.toast("✔ ثُبّتت «%s»" % j["title"], "أضيفت إلى مكتبتك وجاهزة للتعريب.",
               actions=(("افتحها", lambda: self.open_game(root)),) if root else ())
    self.refresh_library()
    self.stores_populate()
    self.dl_page_refresh(True)


def dl_app_text(self, j):
    """سطر الحال تحت اسم اللعبة."""
    a, b, sp = self.dl_prog.get(j["key"], (0, 0, 0))
    if not b:
        return "وافق على التثبيت في نافذة Steam"
    t = "ينزّلها Steam، %s" % _ltr("%s / %s" % (fmt_size(a), fmt_size(b)))
    return t + ("، %s" % _ltr(fmt_size(sp) + "/s") if sp > 1 else "")


def dl_app_open(self, key):
    """نافذة ستيم: تنزيلاته إن بدأ، وإلا نافذة التثبيت نفسها من جديد."""
    j = dl_load().get(key)
    if j:
        self.open_url("steam://open/downloads" if key in self.dl_prog else store_install_uri(j))
