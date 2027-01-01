# @arabizer-part indent=8
# ================= الإعدادات: «التخزين». الصفحة (ما يمكن تنظيفه وسببه)، ثم المراجعة، ثم النتيجة =================
def settings_storage(self):
    """ثلاث شاشات في القسم نفسه تظهر واحدة منها: home وreview وresult. البنود من storage_items."""
    group, srow = self.set_group, self.set_srow
    ui = self.stor_ui = {"gen": 0, "data": None, "t": 0, "on": {}, "scan": False, "view": "home"}
    STORAGE_HOLD[0] = lambda: bool(self.sessions)  # الفحص يقف ما دامت لعبة تعمل

    def screen(name):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(DS_SPACE[5])
        if name != "home":  # set_off لا setVisible: بحث الإعدادات يخفي ويظهر أيضاً
            set_off(w, "view", True)
        ui[name] = w
        return v

    def items(key, title):
        """مجموعة بنود تُملأ بعد الفحص، ومجموع حجمها في طرف عنوانها."""
        ui[key + "_sum"] = label("", "setDesc")
        ui[key] = group(title, [], ui[key + "_sum"])
        set_off(ui[key], "empty", True)
        return ui[key]

    v = screen("home")
    ui["intro"] = ar_label("جارٍ حساب المساحة…", "setDesc", True)
    v.addWidget(ui["intro"])
    hero = QtWidgets.QFrame()
    hero.setObjectName("storCard")
    hl = QtWidgets.QHBoxLayout(hero)
    hl.setContentsMargins(20, 16, 20, 16)
    hl.setSpacing(DS_SPACE[3])
    tv = QtWidgets.QVBoxLayout()
    ui["sum"] = ar_label("…", "storTotal")
    ui["hint"] = ar_label("", "setDesc", True)
    tv.addWidget(ui["sum"])
    tv.addWidget(ui["hint"])
    hl.addLayout(tv, 1)
    ui["go"] = button("مراجعة وتنظيف", "accentPill", lambda: self.storage_review())
    ui["go"].setEnabled(False)
    hl.addWidget(ui["go"])
    v.addWidget(hero)
    space = QtWidgets.QWidget()
    sl = QtWidgets.QVBoxLayout(space)
    sl.setContentsMargins(0, 0, 0, 0)
    sl.setSpacing(14)
    ui["bar"] = StorageBar()
    sl.addWidget(ui["bar"])
    ui["legend"] = QtWidgets.QWidget()
    ui["lf"] = FlowLayout(ui["legend"], 16)
    sl.addWidget(ui["legend"])
    ui["note"] = ar_label("", "setDesc", True)
    ui["note"].hide()
    sl.addWidget(ui["note"])
    v.addWidget(space)
    v.addWidget(items("safe", "آمن"))
    v.addWidget(items("ask", "يحتاج قرارك"))
    grid_w = QtWidgets.QWidget()
    grid = ui["grid"] = QtWidgets.QGridLayout(grid_w)
    grid.setContentsMargins(0, DS_SPACE[2], 0, 0)
    grid.setSpacing(14)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    ui["games"] = group("الألعاب المعرّبة", [grid_w])
    set_off(ui["games"], "empty", True)
    v.addWidget(ui["games"])
    v.addWidget(group("الملفات على جهازك", [
        srow("إعادة حساب المساحة", "بعد أن تحذف أو تنقل ملفات بنفسك.", button("حساب", "pillBtn", lambda: self.storage_refresh(force=True))),
        srow("مجلد بيانات البرنامج", "ذاكرة الترجمة والأغلفة والسجلات محفوظة هنا على جهازك.",
             button("فتح", "pillBtn", lambda: self.open_folder(CACHE_DIR)))]))

    v = screen("review")
    head = QtWidgets.QVBoxLayout()
    head.setSpacing(4)
    head.addWidget(ar_label("مراجعة قبل التنظيف", "h2"))
    head.addWidget(ar_label("لن يُحذف إلا ما تحدده هنا. الترجمات والحفظ والأغلفة التي اخترتها وأصول الألعاب لا تظهر، لأنها لا تُحذف.",
                            "setDesc", True))
    v.addLayout(head)
    v.addWidget(items("r_safe", "آمن، ويعود وحده"))
    v.addWidget(items("r_ask", "يحتاج قرارك، ويذهب إلى سلة المحذوفات"))
    ui["pick"] = ar_label("", "setDesc", True)
    ui["clean"] = button("تنظيف المحدد", "accentPill", self.storage_clean_run)
    v.addLayout(self.storage_foot(ui["pick"], button("رجوع", "pillBtn", lambda: self.storage_show("home")), ui["clean"]))

    v = screen("result")
    v.addWidget(ar_label("انتهى التنظيف", "h2"))
    nums = QtWidgets.QWidget()
    ui["nums"] = FlowLayout(nums, 14)
    v.addWidget(nums)
    v.addWidget(items("done", "ما جرى"))
    ui["trash"] = button("فتح السلة", "pillBtn", lambda: self.open_folder(ui["kept"]) if ui.get("kept") else open_trash())
    ui["ok"] = button("تم", "accentPill", lambda: self.storage_show("home"))
    v.addLayout(self.storage_foot(ar_label("لم يُمس حفظ ولا ترجمة.", "setDesc", True), ui["trash"], ui["ok"]))
    return [ui["home"], ui["review"], ui["result"]]


def storage_foot(self, text, *buttons):
    h = QtWidgets.QHBoxLayout()
    h.setSpacing(DS_SPACE[1])
    h.addWidget(text, 1)
    for b in buttons:
        h.addWidget(b)
    return h


def storage_show(self, view):
    """ينتقل بين شاشات القسم، والتحديد (ويد التحكم) على زرها الأول."""
    ui = self.stor_ui
    ui["view"] = view
    for k in ("home", "review", "result"):
        set_off(ui[k], "view", k != view)
    sc = ui["home"].parentWidget()
    while sc is not None and not isinstance(sc, QtWidgets.QScrollArea):
        sc = sc.parentWidget()
    if sc is not None:
        sc.verticalScrollBar().setValue(0)
    if not ui[view].isVisible():
        return
    b = {"home": ui["go"], "review": ui["clean"], "result": ui["ok"]}[view]
    if view == "review":  # أول بند: اللاعب يراجع من الأعلى، والزر في آخر القائمة
        b = next(iter(ui["review"].findChildren(Switch)), b)

    def focus():
        try:
            if getattr(self, "pad", None) and (BIGMODE["on"] or self.pad.ring.isVisible()):
                self.pad._set(b)
            else:
                b.setFocus(Qt.FocusReason.OtherFocusReason)
        except RuntimeError:
            pass
    QtCore.QTimer.singleShot(0, focus)


def storage_back(self):
    """B في يد التحكم: من المراجعة أو النتيجة إلى صفحة التخزين. False: لا شاشة يُرجع منها."""
    ui = getattr(self, "stor_ui", None)
    if not ui or ui["view"] == "home" or not ui[ui["view"]].isVisible():
        return False
    self.storage_show("home")
    return True


def storage_fill(self, key, rows, total):
    """يملأ مجموعة بنود من جديد. rows: [(البند، الشرح، عنصر الطرف)]."""
    ui = self.stor_ui
    lay = ui[key].card.layout()
    while lay.count():
        w = lay.takeAt(0).widget()
        if w is not None:
            w.setParent(None)  # وإلا وجد التحديد مفتاح الصف القديم قبل حذفه
            w.deleteLater()
    for name, why, ctl in rows:
        lay.addWidget(self.set_row(name, why, ctl))
    ui[key + "_sum"].setText(fmt_size(total) if total else "")
    set_off(ui[key], "empty", not rows)


def storage_refresh(self, force=False):
    ui = getattr(self, "stor_ui", None)
    if not ui:
        return
    try:
        if not force and ui["view"] != "home":
            self.storage_show("home")
        if ui["scan"] or (ui["data"] is not None and not force and time.time() - ui["t"] < 120):
            if not (ui["scan"] and force):
                return
        ui["gen"] += 1
        gen, ui["scan"] = ui["gen"], True
        self.storage_intro()
    except RuntimeError:
        return

    def job():
        try:
            data = storage_usage(stop=lambda: ui["gen"] != gen)
        except Exception as ex:  # noqa
            data = {"error": str(ex)}
        self.bridge.ui.emit(lambda: ui["gen"] == gen and self.storage_render(data))
    threading.Thread(target=job, daemon=True).start()


def storage_intro(self):
    """السطر الأول: كم يأخذ البرنامج، أو أين وصل الفحص. يتابع نفسه ما دام الفحص يعمل."""
    ui = self.stor_ui
    d = ui["data"]
    try:
        if ui["scan"] and self.sessions:
            ui["intro"].setText("الفحص متوقف ما دامت لعبة تعمل، ويكمل وحده حين تغلقها.")
        elif ui["scan"] and d is None:
            ui["intro"].setText("جارٍ حساب المساحة…")
        elif d is not None:
            iso = "\u2068%s\u2069"
            ui["intro"].setText("البرنامج يأخذ %s، والمساحة الحرة %s." % (iso % fmt_size(d["total"]), iso % fmt_size(d.get("free"))))
    except RuntimeError:
        return
    if ui["scan"]:
        QtCore.QTimer.singleShot(1000, lambda gen=ui["gen"]: ui["scan"] and ui["gen"] == gen and self.storage_intro())


def storage_render(self, data):
    ui = self.stor_ui
    ui["scan"] = False
    try:
        if data.get("error"):
            ui["intro"].setText("تعذر حساب المساحة: " + data["error"])
            return
        ui["data"], ui["t"] = data, time.time()
        self.storage_intro()
        parts = storage_bar(data["kinds"])
        ui["bar"].set_segments([(n, c) for _name, c, n in parts])
        lf = ui["lf"]
        while lf.count():
            it = lf.takeAt(0)
            if it is not None and it.widget() is not None:
                it.widget().deleteLater()
        for name, col, n in parts:
            lb = QtWidgets.QLabel('\u200f<span style="color:%s">●</span>&nbsp; %s&nbsp; <b>%s</b>' % (col, name, "\u2068%s\u2069" % fmt_size(n)))
            lb.setObjectName("setDesc")
            lf.addWidget(lb)
        ui["note"].setText(storage_note(data))
        ui["note"].show()
        items = data.get("items") or []
        for key, safe in (("safe", True), ("ask", False)):
            got = [x for x in items if x["safe"] == safe]
            self.storage_fill(key, [(x["name"], x["why"] + ".", label(fmt_size(x["size"]), "setTitle")) for x in got],
                              sum(x["size"] for x in got))
        n = sum(x["size"] for x in items if x["safe"])
        ui["sum"].setText(fmt_size(n))
        ui["sum"].setVisible(bool(n))
        ui["hint"].setText("يمكن تنظيفها بأمان، وكلها تعود وحدها إن احتجتها." if n else
                           "لا شيء مؤقت ينتظر التنظيف. بقي ما يحتاج قرارك." if items else "لا شيء يحتاج تنظيفاً الآن.")
        ui["go"].setEnabled(bool(items))
        ui["go"].setVisible(bool(items))
        grid = ui["grid"]
        while grid.count():
            it = grid.takeAt(0)
            if it is not None and it.widget() is not None:
                it.widget().deleteLater()
        games = data.get("games") or []
        set_off(ui["games"], "empty", not games)
        for i, g in enumerate(games[:40]):
            grid.addWidget(self.storage_game_card(g), i // 2, i % 2)
    except RuntimeError:
        pass


def storage_game_card(self, g):
    c = QtWidgets.QFrame()
    c.setObjectName("storCard")
    c.setMinimumWidth(0)
    c.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred)
    hl = QtWidgets.QHBoxLayout(c)
    hl.setContentsMargins(14, 12, 14, 12)
    hl.setSpacing(14)
    art = WideArt(10)
    art.setFixedSize(112, 63)
    e = lib_get(g["path"]) or {"path": g["path"], "name": g["name"]}
    try:
        art.set_image(find_wide(e, allow_net=False) or find_hero(e, allow_net=False), g["name"])
    except Exception:  # noqa
        art.set_image(None, g["name"])
    hl.addWidget(art)
    col = QtWidgets.QVBoxLayout()
    col.setSpacing(4)
    nm = ElideLabel(g["name"], "setTitle")  # اسم طويل لا يمدّ الصفحة خارج النافذة
    col.addWidget(nm)
    for key, txt in (("backup", "نسخ أصلية"), ("work", "ملفات عمل"), ("memory", "ذاكرة الترجمة")):
        if g.get(key):
            r = QtWidgets.QHBoxLayout()
            r.addWidget(label(txt, "setDesc"))
            r.addStretch(1)
            r.addWidget(label(fmt_size(g[key]), "setDesc"))
            col.addLayout(r)
    hl.addLayout(col, 1)
    fb = QtWidgets.QToolButton()
    fb.setObjectName("progBtn")
    fb.setIcon(make_icon("file", colors["muted"], 18))
    fb.setFixedSize(34, 34)
    fb.setToolTip("فتح مجلد اللعبة")
    fb.setCursor(Qt.CursorShape.PointingHandCursor)
    fb.clicked.connect(lambda *_, p=g["path"]: self.open_folder(p))
    hl.addWidget(fb, 0, Qt.AlignmentFlag.AlignTop)
    return c


# ---------- المراجعة والحذف والنتيجة ----------
def storage_review(self, items=None):
    """كل بند وسببه وحجمه ومفتاحه. المؤقت محدد، وما يحتاج قرار اللاعب غير محدد. items: بنود لعبة أُزيلت بدل بنود الصفحة."""
    ui = self.stor_ui
    ui["chosen"] = items if items is not None else list((ui["data"] or {}).get("items") or [])
    ui["on"] = {x["id"]: x["safe"] for x in ui["chosen"]}
    for key, safe in (("r_safe", True), ("r_ask", False)):
        rows = []
        for x in (x for x in ui["chosen"] if x["safe"] == safe):
            sw = Switch()
            sw.setAccessibleName(x["name"])
            switch_only(sw)
            sw.setChecked(safe)
            sw.toggled.connect(lambda on, i=x["id"]: (ui["on"].__setitem__(i, on), self.storage_picked()))
            rows.append((x["name"], x["why"] + ".", self.set_ctl(label(fmt_size(x["size"]), "setTitle"), sw)))
        self.storage_fill(key, rows, sum(x["size"] for x in ui["chosen"] if x["safe"] == safe))
    self.storage_picked()
    self.storage_show("review")


def storage_picked(self):
    """سطر أسفل المراجعة: كم سيتحرر الآن، وكم يبقى في السلة حتى تُفرغ."""
    ui = self.stor_ui
    now, later = (sum(x["size"] for x in ui["chosen"] if ui["on"][x["id"]] and storage_final(x) == s) for s in (True, False))
    iso = "\u2068%s\u2069"
    ui["pick"].setText("لم تحدد شيئاً." if not now and not later else "، ".join(
        t for n, t in ((now, "يتحرر الآن %s" % iso % fmt_size(now)),
                     (later, ("و" if now else "") + "يبقى %s في السلة حتى تفرغها" % iso % fmt_size(later))) if n) + ".")
    ui["clean"].setEnabled(bool(now or later))


def storage_busy(self):
    """ما لا يُنظَّف الآن لأنه قيد الاستعمال: مؤقت متصفح مفتوح، وخطوط Unity أثناء التعريب."""
    web, out = os.path.join(CACHE_DIR, "web"), []
    if self.web_open():
        out.append(os.path.join(web, "cache"))
    if self.steam_chat_running():
        out.append(os.path.join(web, "steam-chat", "cache"))
    if self.busy:
        out.append(os.path.join(CACHE_DIR, "tmp_fonts"))
    if self.sessions:  # لعبة تعمل: أداتها مفتوحة الآن
        out += [tool_root(t) for t in STORAGE_TOOLS] + [os.path.join(CACHE_DIR, "wine-games"), os.path.join(CACHE_DIR, "proton"), profiles_dir()]
    if self.sessions or self.busy:
        out.append(os.path.join(CACHE_DIR, "patch_copies"))
    return out


def storage_clean_run(self):
    """يحذف ما حدده اللاعب وحده في الخلفية، ثم شاشة النتيجة بالمساحة الحرة قبله وبعده."""
    ui = self.stor_ui
    if ui.get("cleaning"):  # رجع وفتح المراجعة ثانية قبل أن ينتهي
        return
    ui["cleaning"] = True
    items, busy = [x for x in ui["chosen"] if ui["on"][x["id"]]], self.storage_busy()
    ui["clean"].setEnabled(False)
    ui["pick"].setText("جارٍ التنظيف…")

    def job():
        r = storage_clean_items(items, busy)
        self.bridge.ui.emit(lambda: self.storage_done(r))
    threading.Thread(target=job, daemon=True).start()


def storage_done(self, r):
    ui = self.stor_ui
    ui["cleaning"] = False
    nums = storage_result_lines(r)
    try:
        while ui["nums"].count():
            ui["nums"].takeAt(0).widget().deleteLater()
        for n, text in nums:
            c = QtWidgets.QFrame()
            c.setObjectName("storCard")
            v = QtWidgets.QVBoxLayout(c)
            v.setContentsMargins(16, 12, 16, 12)
            v.addWidget(ar_label("\u2068%s\u2069" % n, "storTotal"))
            v.addWidget(ar_label(text, "setDesc"))
            ui["nums"].addWidget(c)
        self.storage_fill("done", [
            (x["name"], (x["left"] or ("حُذف، ويعود وحده عند الحاجة" if x["safe"] else "حُذف نهائياً" if storage_final(x) else
                                         "قرصه بلا سلة، فنُقل إلى مجلد \u2068%s\u2069 عليه. بعد %d يوماً يسألك البرنامج عن حذفه" % (KEPT_DIR, KEPT_DAYS)
                                         if x["kept"] else "في سلة المحذوفات، ويمكنك استرجاعه منها")) + ".",
             label(fmt_size(x["done"]) if x["done"] else "بقي", "setTitle")) for x in r["items"]], 0)
        ui["kept"] = r["kept"]
        ui["trash"].setText("فتح المجلد" if r["kept"] else "فتح السلة")
        ui["trash"].setVisible(bool(r["trash"]))
        if ui["view"] == "review":
            self.storage_show("result")
        if not ui["result"].isVisible():  # خرج من الصفحة قبل أن ينتهي
            self.toast("انتهى التنظيف", "%s %s" % ("\u2068%s\u2069" % nums[0][0], nums[0][1]))
    except RuntimeError:
        return
    self.storage_refresh(force=True)


# ---------- منع التراكم ----------
def storage_after_remove(self, name, places):
    """لعبة أُزيلت: إن بقي منها شيء فإشعار واحد يفتح مراجعته. لا يُحذف شيء وحده."""
    def job():
        try:
            items = storage_leftovers(places)
        except Exception as ex:  # noqa
            _diag("leftovers: %r" % ex)
            return
        if items:
            self.bridge.ui.emit(lambda: self.toast(
                "بقي من «%s» ما لا تحتاجه لعبة" % name, "يمكن تنظيف %s: %s." % ("\u2068%s\u2069" % fmt_size(sum(x["size"] for x in items)),
                                                                    "، ".join(x["name"] for x in items[:3])),
                actions=(("مراجعة", lambda: (self.show_settings("storage"), self.storage_review(items))),), ms=15000))
    threading.Thread(target=job, daemon=True).start()


def low_disk_check(self):
    """كل 10 دقائق: تنبيه واحد حين تقل المساحة الحرة، لا وقت اللعب."""
    if self.sessions:
        return
    free = disk_free(CACHE_DIR)
    tell, told = low_disk_step(free, bool(cfg.get("low_disk_told")))
    if told != bool(cfg.get("low_disk_told")):
        cfg["low_disk_told"] = told
        save_cfg(cfg)
    if tell:
        self.toast("المساحة الحرة قليلة", "بقي %s على قرصك. افتح «التخزين» لترى ما يمكن تنظيفه." % ("\u2068%s\u2069" % fmt_size(free)),
                   tone="warn", actions=(("فتح التخزين", lambda: self.show_settings("storage")),), ms=15000)
