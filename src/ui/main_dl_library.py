# @arabizer-part indent=8
# ================= التنزيلات في المكتبة وفي صفحة اللعبة =================
def dl_busy_keys(self):
    """تنزيلات يعمل عليها البرنامج الآن بعد وصول ملفاتها: تثبيت أو إضافة إلى المكتبة."""
    return self.dl_busy_ops | ({self.dl_active} if self.dl_active else set())


def lib_downloads(self):
    self.dl_boot()
    return dl_library_jobs(dl_jobs(), lib_load(), self.dl_busy_keys())


def dl_state(self, j):
    """حالة التنزيل كما تُعرض: ما وصلت ملفاته ويُثبَّت أو يُضاف إلى المكتبة الآن «installing»."""
    st = j.get("status")
    return "installing" if j["key"] in self.dl_busy_ops or st == "done" else st


def dl_ratio(self, j):
    """نسبة ما نُزّل (0–1): من التنزيل الجاري، وإلا مما حُفظ عند توقفه."""
    if self.dl_state(j) == "installing":
        return 1.0
    a, b = (self.dl_prog.get(j["key"]) or (j.get("got") or 0, j.get("size") or 0))[:2]
    if not a and b and j.get("status") != "downloading":
        a = dl_dir_done(dl_archive_dir(j["store"], j["title"]))
    return max(0.0, min(1.0, a / b)) if b else 0.0


def dl_card_state(self, j):
    """حال التنزيل تحت الغلاف: (النص القصير، لونه، النسبة، متوقف؟)."""
    st, r = self.dl_state(j), self.dl_ratio(j)
    pc = "%d٪" % int(r * 100)
    if st == "downloading":
        a, b, sp = self.dl_prog.get(j["key"], (0, 0, 0))
        if j.get("net") or not b:
            return j.get("net") or "يبدأ التنزيل…", "accent", r, False
        parts = [pc]
        if sp > 1:
            mins = max(1, round((b - a) / sp / 60))
            parts += [_ltr(fmt_size(sp) + "/s"), "%d س" % round(mins / 60) if mins >= 90 else "%d د" % mins]
        return " · ".join(parts), "accent", r, False
    if st == "app":
        return ("ينزّلها Steam · " + pc if j["key"] in self.dl_prog else "وافق عليها في Steam"), "accent", r, False
    return {"queued": ("في انتظار دورها", "faint", r, True), "installing": ("تُثبَّت الآن…", "accent", 1.0, False),
            "paused": ("موقوفة" + (" عند " + pc if r else ""), "muted", r, True),
            "browser": ("بانتظار الملف من المتصفح", "muted", r, True)}.get(st, ("تعذر التنزيل", "bad", r, True))


def dl_actions(self, key):
    """ما يمكن فعله بتنزيل الآن: [(النص، الدالة)]، الأساسي أولاً ثم الإلغاء."""
    st = self.dl_state(dl_load().get(key) or {"key": key})
    if st == "app":
        return [("افتح Steam", lambda: self.dl_app_open(key)), ("إزالة من القائمة", lambda: self.dl_forget(key))]
    first = {"downloading": ("إيقاف مؤقت", self.dl_pause), "queued": ("إيقاف مؤقت", self.dl_pause),
             "paused": ("استئناف", self.dl_resume), "error": ("أعد المحاولة", self.dl_resume),
             "browser": ("افتح الرابط", self.dl_open_browser)}.get(st)
    if not first:  # يُثبَّت أو اكتمل
        return []
    return [(first[0], lambda: first[1](key)), ("إلغاء التنزيل", lambda: self.dl_cancel_ui(key))]


def dl_tiles_sync(self, dls=None):
    """يحدّث بطاقات التنزيل في مكانها، ويطلب أغلفتها الناقصة."""
    for j in self.lib_downloads() if dls is None else dls:
        t = self.dl_tiles.get(j["key"])
        if t is None:
            continue
        try:
            t.sync_job(j)
        except RuntimeError:
            continue
        g = dl_art_key(j)
        want = (j["key"], g.get("image"))
        if t.art.pm is None and want not in self.dl_cover_req:
            self.dl_cover_req.add(want)
            t.art.start_skeleton()
            threading.Thread(target=lambda k=j["key"], g=g: self.dl_cover_job(k, g), daemon=True).start()


def dl_cover_job(self, key, g):
    try:
        c = store_cover_fetch(g)
    except Exception:  # noqa — بلا غلاف يبقى الاسم على لون هادئ
        c = None
    if c:
        self.bridge.ui.emit(lambda: self.dl_tiles.get(key) and self.dl_tiles[key].set_cover(c))


def dl_lib_tick(self):
    """كل ثانية: المكتبة تُعاد إن دخل تنزيل أو خرج، وإلا تتحرك أشرطتها. وصفحة اللعبة التي تتنزّل كذلك."""
    page = self.pages.currentIndex()
    if page not in (0, 8) or not self.isVisible():
        return
    self.dl_boot()
    try:
        stamp = (page, os.path.getmtime(DL_STATE))
    except OSError:  # لم يُنزَّل شيء بعد
        stamp = (page, 0)
    if stamp == self._dl_stamp and not self.dl_prog and not self.dl_busy_keys():
        return
    self._dl_stamp = stamp
    if page == 8:
        self.dl_game_tick()
        return
    dls = self.lib_downloads()
    if [j["key"] for j in dls] != self.lib_dl_keys:
        self.refresh_library()
    else:
        self.dl_tiles_sync(dls)


def arabize_fresh(self, p):
    """«عرّب الآن» على بطاقة لعبة اكتمل تنزيلها."""
    lib_set(p, dl_fresh=False)
    self.start_job(p)
    self.refresh_library()


# ---------- صفحة اللعبة أثناء تنزيلها ----------
def dl_open_game(self, key):
    """صفحة لعبة تتنزّل: صورها ووصفها من متجرها، وفيها شريط التنزيل مكان الزر."""
    j = dl_load().get(key)
    if not j:
        return
    self.shop_open_game({"key": dl_base_key(key), "shop": j["store"], "id": str(j.get("id") or ""), "title": j.get("title") or "",
                         "url": j.get("url") or "", "image": j.get("image") or "", "dl": key}, from_lib=True)


def shop_job(self, g):
    """تنزيل هذه اللعبة إن لم يكتمل بعد، أو None."""
    self.dl_boot()
    jobs = [j for j in dl_jobs() if (j["key"] == g["dl"] if g.get("dl") else dl_base_key(j["key"]) == g["key"])]
    return next(iter(dl_library_jobs(jobs, lib_load(), self.dl_busy_keys())), None)


def dl_panel(self, j, extra=()):
    """شريط التنزيل وأزراره في صفحة اللعبة."""
    box = QtWidgets.QWidget()
    box.setAccessibleName("dlPanel")
    v = QtWidgets.QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(10)
    box._info = ElideLabel("", "rowInfo")
    box._info.setTextFormat(Qt.TextFormat.PlainText)
    box._info.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
    box._bar = ProgressLine(8)
    box._key, box._job, box._st = ("dl", j["key"]), j, self.dl_state(j)
    v.addWidget(box._bar)
    v.addWidget(box._info)
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(12)
    for i, (text, cb) in enumerate(self.dl_actions(j["key"])):
        b = button(text, "accentPill" if i == 0 else "pillBtn", cb)
        b.setMinimumHeight(48)
        row.addWidget(b)
    for b in extra:
        row.addWidget(b)
    row.addStretch(1)
    v.addLayout(row)
    self.dl_row_tick(box)
    return box


def dl_game_tick(self):
    """صفحة المتجر المفتوحة: يظهر شريط التنزيل حين يبدأ ويتحدّث، وعند الاكتمال تُفتح صفحة اللعبة في المكتبة."""
    g = self.shop_g
    if not g or self.shop_game != g["key"]:
        return
    j, pan = self.shop_job(g), self.shop_dl
    if j is None and pan is None:
        return
    if j and pan is not None and (pan._key[1], pan._st) == (j["key"], self.dl_state(j)):
        self.dl_row_tick(pan)
        return
    if j is None:
        done = dl_load().get(pan._key[1]) or {}
        root = store_lib_path({"path": done["dest"]}) if done.get("dest") and done.get("status") == "done" else None
        if root:  # اكتمل: صفحة اللعبة نفسها، وفيها «العب» و«عرّب»
            self.open_game(root)
            return
        if self.shop_from_lib:  # أُلغي
            self.go(0)
            return
    self.shop_game_render(g)
