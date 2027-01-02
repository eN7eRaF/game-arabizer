# @arabizer-part indent=8
# ================= صفحة اللعبة قبل التنزيل (من المتاجر ومن «غير مثبتة») =================
# الصفحة نفسها التي تراها بعد التثبيت (main_game_page): القطع نفسها في B، والترتيب نفسه من game_layout.
# الفرق في المحتوى فقط: «نزّل وثبّت» مكان «العب»، وبطاقتا التنزيل وروابطه.
def build_shop_game(self):
    self.shop_game_scroll = PageScroll()
    self.shop_game_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    self.shop_game_scroll.setWidget(QtWidgets.QWidget())
    self.shop_game = self.shop_gl = None
    return self.shop_game_scroll


def shop_open_game(self, g, from_lib=False):
    """يعرض ما في القائمة فوراً، ثم يكمل الوصف والصور والروابط من صفحة اللعبة."""
    if not g:
        return
    if g["shop"] in ("epic", "prime"):  # لا صفحة لها هنا: صفحتها في المتجر، أو حالها في مكتبتك
        self.shop_download(g)
        return
    self.shop_game, self.shop_from_lib = g["key"], from_lib
    self.shop_game_render(g, "جارٍ جلب صفحة اللعبة…")
    self.go(8)

    def job():
        d, err = g, ""
        try:
            d = shop_detail(g)
        except Exception as ex:  # noqa
            err = str(ex) if isinstance(ex, F95LoginNeeded) else "تعذر جلب صفحة اللعبة: " + friendly_error(ex)
        self.bridge.ui.emit(lambda: self.shop_game == g["key"] and self.shop_game_render(d, err))
    threading.Thread(target=job, daemon=True).start()


def shop_stage(self, g):
    """معرض الصور: المحفوظ منها يظهر فوراً، والباقي يُجلب في الخلفية."""
    urls = [u for u in g.get("shots") or [g.get("image")] if u][:12]

    def have(u):
        p = media_file(u)
        return p if os.path.isfile(p) and os.path.getsize(p) > 500 else None
    stage = MediaStage(self, [{"kind": "image", "thumb": u, "full": u, "key": u, "thumb_local": have(u),
                               "full_local": have(u)} for u in urls], g["title"])

    def job():
        for i, u in enumerate(urls):
            if self.shop_game != g["key"]:
                return
            p = have(u) or fetch_media_file(u)
            if p:
                self.bridge.ui.emit(lambda i=i, p=p: stage.set_thumb(i, p))
    threading.Thread(target=job, daemon=True).start()
    return stage


def shop_cover(self, g, parent, then=None, shown=True):
    """الغلاف الصغير بجانب الاسم، نفسه الذي يبقى بعد التثبيت. له أب من البداية: إظهار عنصر بلا أب يفتحه نافذة مستقلة.
    shown=False: الشكل لا يعرض غلافاً (لوحة معلومات)، وتبقى صورته لألوان الخلفية."""
    path, done = store_cover_cached(g)
    cv = self.game_cover(path, g["title"])
    cv.setParent(parent)
    cv.setVisible(shown and bool(path))  # بلا غلاف: اسم اللعبة لا يتسع في هذا المقاس
    if not path and not done:
        def job():
            p = store_cover_fetch(g)

            def put():
                try:
                    cv.set_image(p, g["title"])
                    cv.setVisible(shown)
                    if then is not None:
                        then()
                except RuntimeError:  # أُغلقت الصفحة قبل وصوله
                    pass
            if p:
                self.bridge.ui.emit(put)
        threading.Thread(target=job, daemon=True).start()
    return cv


def shop_links(self, g):
    """روابط التنزيل التي وضعها ناشر اللعبة، أو None."""
    names = {"windows": "Windows", "mac": "macOS", "linux": "Linux"}
    rows = [(n, sysn, "تختاره في نافذة صغيرة، ثم يكمل هنا") for sysn, hosts in g.get("hosts") or []
            if "android" not in sysn.lower() for n in hosts]
    for f in g.get("files") or []:
        rows.append((f["name"], " / ".join(names.get(x, x) for x in f["os"]),
                     "ينزل هنا مباشرة" + ("، " + fmt_size(f["size"]) if f["size"] else "")))
    if not rows:
        return None
    box = QtWidgets.QVBoxLayout()
    box.setSpacing(12)
    for i, (n, sysn, note) in enumerate(rows[:12]):
        if i:
            ln = QtWidgets.QFrame()
            ln.setObjectName("hline")
            ln.setFixedHeight(1)
            box.addWidget(ln)
        h = QtWidgets.QHBoxLayout()
        h.setSpacing(12)
        cv = QtWidgets.QVBoxLayout()
        cv.setSpacing(1)
        nl = ElideLabel(n)
        nl.setObjectName("acctName")
        nl.setTextFormat(Qt.TextFormat.PlainText)
        nl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute | Qt.AlignmentFlag.AlignVCenter)
        cv.addWidget(nl)
        nt = ar_label(note, "acctSub", True)
        if g["shop"] == "itch":
            set_tone(nt, "ok")
        cv.addWidget(nt)
        h.addLayout(cv, 1)
        h.addWidget(label(sysn, "acctSub"))
        b = button("", "pillIcon", lambda: self.shop_download(g), "نزّل من %s" % n)
        b.setAccessibleName("نزّل من %s" % n)
        b.setIcon(make_icon("ops", colors["text"], 17))
        h.addWidget(b)
        box.addLayout(h)
    return box


def shop_game_render(self, g, msg=""):
    body = AmbientBody()
    v = QtWidgets.QVBoxLayout(body)
    v.setSpacing(24)
    if not BIGMODE["on"]:
        v.addWidget(self.shop_back_link("المكتبة" if self.shop_from_lib else STORE_NAMES[g["shop"]], self.go_back), 0,
                    Qt.AlignmentFlag.AlignLeft)
    B = {"info_title": "معلومات اللعبة"}
    who = " ".join(x for x in (g.get("genre"), ("من " + g["dev"]) if g.get("dev") else "") if x)
    t, B["head"] = self.game_head(g["title"], "، ".join(x for x in (
        who, ("محرك " + g["engine"]) if g.get("engine") else "", "عبر " + STORE_NAMES[g["shop"]]) if x))
    if msg:
        B["head"].addWidget(ar_label(msg, "muted", True))
    B["cover"] = self.shop_cover(g, body, shown=self.game_layout_kind() != "hub")
    B["stage"] = stage = self.shop_stage(g)

    # ---- «نزّل وثبّت»، وأثناء التنزيل شريطه وأزراره ----
    old_g, self.shop_g, j = self.shop_g, g, self.shop_job(g)
    go_b = self.shop_go = button(" " + self.shop_action_text(g), "playBig", lambda: self.shop_download(g))
    go_b.setParent(body)
    go_b.setIcon(make_icon("ops", colors["on_accent"], 20))
    go_b.setIconSize(QtCore.QSize(20, 20))
    self.shop_dl = self.dl_panel(j) if j else None
    if j:
        go_b.hide()
        B["dl"] = self.shop_dl
    else:
        B["play"] = go_b
        B["links"] = self.shop_links(g)
    site = button(" افتح في الموقع", "pillBtn", lambda: self.shop_open_site(g))
    site.setIcon(make_icon("globe", colors["text"], 17))
    B["settings"] = site

    # ---- التعريب والمعلومات والوصف ----
    can = shop_engine_ok(g)
    st = ar_label({True: "البرنامج يدعم محركها: تعرّبها بضغطة بعد التثبيت",
                   False: "محركها غير مدعوم: تبقى لها «ترجمة الشاشة»"}.get(
                       can, "يفحصها البرنامج بعد التثبيت ويخبرك كيف تُعرَّب"), "gpState", True)
    if can:
        set_tone(st, "ok")
    B["status"] = st
    f95 = g["shop"] == "f95"
    B["details"], _rows = self.game_facts([(k, "\u2068%s\u2069" % x) for k, x in (
        ("النوع", g.get("genre")), ("المطوّر", g.get("dev")),
        ("آخر تحديث" if f95 else "تاريخ الإصدار", g.get("when") if f95 else date_ar(g.get("date")) or g.get("when")),
        ("المحرك", g.get("engine")), ("النسخة", g.get("ver")), ("الحالة", g.get("status")),
        ("النظام", "، ".join({"windows": "Windows", "mac": "macOS", "linux": "Linux"}.get(x, x)
                             for x in g.get("works") or [])),
        ("التقييم", shop_rate(g)), ("السعر", shop_price(g)), ("حجم التنزيل", self.shop_steam_size(g))) if x])
    tags = [button(shop_tag_ar(x), "tagPill", lambda x=x: self.shop_by_tag(g, x), "كل ألعاب المتجر بهذا الوسم")
            for x in (g.get("tags") or [])[:20]]
    if g.get("desc") or tags:
        B["desc"] = self.game_about(g.get("desc"), None, tags)

    self.shop_gl = self.game_layout_kind()
    fit = self.game_layout(self.shop_gl, B, v, t, g["title"])
    v.addStretch(1)
    self.game_body_swap(self.shop_game_scroll, body, fit, lambda: stage.art.pm or B["cover"].pm)
    if not old_g or old_g["key"] != g["key"]:  # لعبة أخرى: من أول الصفحة
        self.shop_game_scroll.verticalScrollBar().setValue(0)
    pad = getattr(self, "pad", None)
    if pad is not None and pad.cur is not None:  # يد التحكم: التحديد على زر التنزيل لا على صفحة اختفت
        QtCore.QTimer.singleShot(80, pad._recheck)
