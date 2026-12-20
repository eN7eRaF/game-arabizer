# @arabizer-part indent=8
# ================= صفحة اللعبة (بأسلوب منصات الألعاب) =================
def build_game_page(self):
    self.game_scroll = QtWidgets.QScrollArea()
    self.game_scroll.setWidgetResizable(True)
    self.game_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    self.game_scroll.setWidget(QtWidgets.QWidget())
    self.game_path = None
    return self.game_scroll

def open_game(self, p):
    e = lib_get(p)
    if not e:
        return
    old_stage = getattr(self, "game_stage", None)
    if old_stage is not None:
        try:
            old_stage.stop_video()
        except RuntimeError:
            pass
    self.game_path = p
    exists = os.path.exists(p)
    try:
        how = find_launch(e) if exists else None
    except Exception:  # noqa
        how = None
    st, tone = game_status(e)
    rl = runner_label(e, how)
    ver = str(how.get("ver")) if how and how.get("kind") == "renpy_sdk" and how.get("ver") else None
    eng = (e.get("label") or "").split(" (")[0]
    media = game_media(e, allow_net=False)
    body = AmbientBody()
    self.game_body = body
    v = QtWidgets.QVBoxLayout(body)
    v.setContentsMargins(26, 22, 34, 40)
    v.setSpacing(24)

    # ---- العنوان: رجوع + اسم اللعبة كبير + شارات ----
    tr = QtWidgets.QHBoxLayout()
    tr.setSpacing(16)
    back = QtWidgets.QToolButton()
    back.setObjectName("backBtn")
    back.setIcon(make_icon("back", "#C9CDD6", 22))
    back.setIconSize(QtCore.QSize(22, 22))
    back.setFixedSize(40, 40)
    back.setToolTip("العودة للمكتبة")
    back.setCursor(Qt.CursorShape.PointingHandCursor)
    back.clicked.connect(lambda *_: self.go(0))
    back.hide()  # الرجوع صار من شعار الشريط الجانبي (مثل GameHub)، فلا نكرره هنا
    _parts = lib_group_members(e) if e.get("group") else []
    t = label((e.get("group_name") or e.get("name", "")) if len(_parts) > 1 else e.get("name", ""), "pageTitle")
    t.setWordWrap(True)
    tr.addWidget(t, 1)
    _vers = e.get("group_kind") == "versions"
    if len(_parts) > 1:  # لعبة بأجزاء أو بإصدارات: التبديل بينها (كل واحد تعريبه وحفظه وتشغيله مستقلة)
        pc = QtWidgets.QComboBox()
        pc.setObjectName("partCombo")
        pc.setToolTip("إصدارات هذه اللعبة: «العب» يشغّل المختار" if _vers else "أجزاء هذه اللعبة")
        for i_, x in enumerate(_parts):
            lab_ = lib_part_label(x)
            if _vers:
                pct_ = int(100 * (x.get("done") or 0) / x["total"]) if x.get("total") else 0
                lab_ += ("   ·   الأحدث" if i_ == 0 else "") + ("   ·   معرّبة %d%%" % pct_ if pct_ else "")
            pc.addItem(lab_, x["path"])
        pc.setCurrentIndex(max(0, [x["path"] for x in _parts].index(p) if p in [x["path"] for x in _parts] else 0))
        pc.currentIndexChanged.connect(lambda i, c=pc: c.itemData(i) != p and QtCore.QTimer.singleShot(
            0, lambda q=c.itemData(i): (_vers and game_version_select(q), self.open_game(q))))
        tr.addWidget(pc)
        if _vers:  # حجم كل إصدار في الخلفية (مجلدات الألعاب كبيرة)
            self.game_versions_sizes(pc)
    if len(_parts) > 1 and not _vers:
        allb = button("🌐 عرّب كل الأجزاء", "flat", lambda: self.arabize_all_parts(p))
        allb.setObjectName("allPartsBtn")
        allb.setToolTip("يعرّب الأجزاء الـ%d واحداً تلو الآخر؛ النصوص المشتركة تُترجم مرة واحدة" % len(_parts))
        allb.setEnabled(exists)
        tr.addWidget(allb)
    pills = QtWidgets.QHBoxLayout()
    pills.setSpacing(6)
    total, done = e.get("total") or 0, e.get("done") or 0
    full_ = bool(total) and done >= total
    pills.addWidget(pill(st if st != "معرّبة" else ("معرّبة 100%" if full_ or not total
                                                   else "معرّبة %d%%" % (done * 100 // total)), tone))
    if rl:
        pills.addWidget(pill(("تشغيل أصلي بدون Wine" if rl == "أصلي" else "عبر " + rl), "info"))
    tr.addLayout(pills)
    v.addLayout(tr)
    self.big_play = None
    if BIGMODE["on"]:  # الشاشة الكبيرة: أربعة أزرار كبيرة أعلى الصفحة (العب، عرّب، حسّن، الإعدادات)
        act = QtWidgets.QHBoxLayout()
        act.setSpacing(16)
        running_ = p in self.running or bool(getattr(self, "ext_running", {}).get(p))
        bp = QtWidgets.QPushButton("■  إنهاء اللعبة" if running_ else "▶  العب")
        bp.setObjectName("bigActMain")
        bp.setEnabled(exists)
        bp.clicked.connect(lambda *_: self.play_or_end(p))
        act.addWidget(bp)
        self.big_play = bp
        ba = QtWidgets.QPushButton("🌐  عرّب" if tone == "plain" else "🌐  تحديث التعريب")
        ba.setObjectName("bigAct")
        ba.setEnabled(exists)
        ba.clicked.connect(lambda *_: self.start_job(p))
        act.addWidget(ba)
        br = QtWidgets.QPushButton("✨  حسّن الترجمة")
        br.setObjectName("bigAct")
        br.setEnabled(exists and tone != "plain")
        br.clicked.connect(lambda *_: self.ai_refine_ask(p))
        act.addWidget(br)
        bs = QtWidgets.QPushButton("⚙  الإعدادات")
        bs.setObjectName("bigAct")
        bs.clicked.connect(lambda *_, bs=bs: self.build_game_menu(p, lib_get(p) or e).popup(
            bs.mapToGlobal(QtCore.QPoint(0, bs.height()))))
        act.addWidget(bs)
        act.addStretch(1)
        v.addLayout(act)
    if not exists:
        mrow = QtWidgets.QHBoxLayout()
        mrow.addWidget(label("⚠ مجلد اللعبة غير موجود في مكانه. إن نقلتها، حدّد مكانها الجديد وينتقل معها "
                             "تعريبها وكل بياناتها.", "muted", True), 1)
        mrow.addWidget(button("📂 حدّد مكانها الجديد…", "accentPill", lambda: self.relocate_game(p)))
        v.addLayout(mrow)

    cols = QtWidgets.QHBoxLayout()
    cols.setSpacing(28)
    mainc = QtWidgets.QVBoxLayout()
    mainc.setSpacing(24)

    # ---- المعرض: صورة كبيرة + مصغّرات (صور ومقاطع Steam) + شريط التشغيل العائم ----
    items = []
    hero = find_hero(e, allow_net=False)
    if hero:
        items.append({"kind": "image", "thumb_local": hero, "full_local": hero, "key": "hero"})
    for x in e.get("media_extra") or []:  # صور أضافها المستخدم
        if os.path.isfile(x):
            items.append({"kind": "image", "thumb_local": x, "full_local": x, "key": x, "user": True})
    for mv in (media or {}).get("movies", [])[:3]:
        items.append({"kind": "video", "thumb": mv.get("thumb"), "url": mv.get("url"), "title": mv.get("name"),
                      "key": mv.get("url"),
                      "store": media.get("page"), "external": mv.get("external"),
                      "thumb_local": media_file(mv["thumb"]) if mv.get("thumb") and
                      os.path.isfile(media_file(mv["thumb"])) else None})
    for sh in (media or {}).get("shots", [])[:12]:
        items.append({"kind": "image", "thumb": sh.get("thumb"), "full": sh.get("full"), "key": sh.get("full"),
                      "thumb_local": media_file(sh["thumb"]) if sh.get("thumb") and
                      os.path.isfile(media_file(sh["thumb"])) else None,
                      "full_local": media_file(sh["full"]) if os.path.isfile(media_file(sh["full"])) else None})
    hidden = set(e.get("media_hidden") or [])
    n_hidden = sum(1 for it in items if it.get("key") in hidden)
    items = [it for it in items if it.get("key") not in hidden]
    if not items:
        w_ = find_wide(e, allow_net=False)
        if w_:
            items.append({"kind": "image", "thumb_local": w_, "full_local": w_, "key": "wide"})
    bar = QtWidgets.QFrame()
    bar.setObjectName("playBar")
    bl = QtWidgets.QHBoxLayout(bar)
    bl.setContentsMargins(12, 12, 12, 12)
    bl.setSpacing(10)
    abtn = None
    if exists:  # زر التعريب الواحد: يتغير حسب الحالة (gp_abtn_refresh)
        abtn = ArabizeButton(lambda: self.arabize_btn_click(p))
        bl.addWidget(abtn)
    running = p in self.running
    self.game_play = button("", "playWhite", lambda: self.play_or_end(p))
    self.game_play.setIconSize(QtCore.QSize(18, 18))
    running = running or bool(getattr(self, "ext_running", {}).get(p))
    self.set_play_state(p, "running" if running else "idle")
    if exists and (find_launch(e) or {}).get("kind") in ("gamehub", "steam") \
            and p not in getattr(self, "ext_running", {}):
        QtCore.QTimer.singleShot(300, lambda: self.watch_external(p, 40))  # شغّلتها من GameHub نفسه؟
    bl.addWidget(self.game_play)
    more = QtWidgets.QToolButton()
    more.setObjectName("dotsBtn")
    more.setIcon(make_icon("dots", "#E8EAF0", 22))
    more.setIconSize(QtCore.QSize(22, 22))
    more.setFixedSize(46, 46)
    more.setToolTip("كل خيارات اللعبة")
    more.setCursor(Qt.CursorShape.PointingHandCursor)
    more.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
    more.setMenu(self.build_game_menu(p, e))
    self.hover_open(more, more.showMenu)
    bl.addWidget(more)
    stage = MediaStage(self, items, e.get("name", ""), bar, p)
    stage.n_hidden = n_hidden
    self.game_stage = stage
    mainc.addWidget(stage)
    # تحميل المصغّرات في الخلفية
    pend = [(i, it["thumb"]) for i, it in enumerate(items) if it.get("thumb") and not it.get("thumb_local")]
    if pend:
        def thumbs_job(pend=pend, stage=stage):
            for i, u in pend:
                fp = fetch_media_file(u)
                if fp:
                    self.bridge.ui.emit(lambda i=i, fp=fp: stage.set_thumb(i, fp))
        threading.Thread(target=thumbs_job, daemon=True).start()
    # جلب الصور والمقاطع والمعلومات من Steam مرة يومياً، ثم إعادة فتح الصفحة
    if media is None and time.time() - (e.get("media_tried2") or 0) > 86400 and exists:
        lib_set(p, media_tried2=time.time())

        def media_job():
            if game_media(e, allow_net=True):
                self.bridge.ui.emit(lambda: self.game_path == p and self.pages.currentIndex() == 4
                                    and self.open_game(p))
        threading.Thread(target=media_job, daemon=True).start()
    if not hero:
        self.ensure_hero(e, lambda path: self.game_path == p and self.open_game(p))

    # ---- التعريب (مثل بطاقة الإنجازات) ----
    total, done = e.get("total") or 0, e.get("done") or 0
    ac = QtWidgets.QFrame()
    ac.setObjectName("bigCard")
    al = QtWidgets.QVBoxLayout(ac)
    al.setContentsMargins(26, 22, 26, 22)
    al.setSpacing(14)
    ah = QtWidgets.QHBoxLayout()
    ah.setSpacing(10)
    ah.addWidget(label("التعريب", "cardTitle"))
    gi = QtWidgets.QLabel()
    gi.setPixmap(make_icon("globe", "#8A90A0", 20).pixmap(20, 20))
    ah.addWidget(gi)
    ah.addStretch(1)
    _scr_on = bool(e.get("screen_tr"))
    _sb = button("ترجمة الشاشة: تعمل" if _scr_on else "ترجمة الشاشة", "accentPill" if _scr_on else "pillBtn",
                 lambda: self.screen_game_toggle(p, not bool((lib_get(p) or {}).get("screen_tr"))))
    _sb.setToolTip("يقرأ نص اللعبة من الشاشة ويعرض العربية فوقه — لأي لعبة، حتى التي لا يدعم البرنامج محركها.\n"
                   "تبدأ تلقائياً مع تشغيل اللعبة، و%s يشغّلها ويوقفها من داخل اللعبة." % screen_hotkey_text())
    _orig = bool(e.get("original")) and exists
    self.game_orig_btn = None
    if exists and (_orig or orig_mode_available(p)):
        _ob = button("بدون تعريب: مفعّل" if _orig else "العب بدون تعريب", "warnPill" if _orig else "pillBtn",
                     lambda: self.orig_mode_toggle(p))
        _ob.setToolTip("ترجع ملفات اللعبة الأصلية فوراً، ويبقى التعريب محفوظاً جانباً.\n"
                       "اضغط مرة ثانية لإرجاع التعريب كما كان، بلا ترجمة من جديد.")
        self.game_orig_btn = _ob
        ah.addWidget(_ob)
    ah.addWidget(_sb)
    _rb = button("📐 تحديد منطقة", "pillBtn", lambda: self.screen_region_ui(p))
    _rb.setAccessibleName("screenRegionBtn")
    _rb.setToolTip("ترجمة الشاشة تقرأ مناطق تحددها فقط (مربع الحوار، الاسم، الخيارات) بدل النافذة كلها.\n"
                   "من داخل اللعبة: %s" % screen_hotkey_text(SCREEN_REGION_HOTKEY))
    ah.addWidget(_rb)
    _vb = button("فحص التعريب", "pillBtn", lambda: self.verify_ui(p))
    ah.addWidget(_vb)
    # أيقونات مرسومة بأسلوب البرنامج بدل الرموز التعبيرية (🖥 🔤 🩺 🌍)
    for b_, ic_, on_ in ((_sb, "screen", _scr_on), (_vb, "shield_check", False),
                         (getattr(self, "game_orig_btn", None), "lang_off", _orig)):
        if b_ is not None:
            b_.setIcon(make_icon(ic_, colors.get("on_accent" if on_ and b_ is _sb else "warn" if on_ else "text",
                                                 "#E8EAF0"), 16))
            b_.setIconSize(QtCore.QSize(16, 16))
            b_.setText(" " + b_.text().strip())  # مسافة بين الأيقونة والنص
    al.addLayout(ah)
    cnt = QtWidgets.QHBoxLayout()
    cnt.setSpacing(8)
    if total:
        big = label("{:,}/{:,}".format(done, total), "bigCount")
        pct = label("(%d%%)" % (done * 100 // max(total, 1)), "muted")
    else:
        big = label("تُعرّب أثناء اللعب" if e.get("engine") in ("unity", "renpy") and e.get("updated")
                    else "لم تُعرّب بعد", "bigCount")
        pct = label("", "muted")
    if _orig:
        big.setText("النسخة الأصلية")
        pct.setText("التعريب محفوظ جانباً")
    cnt.addWidget(big)
    cnt.addWidget(pct, 0, Qt.AlignmentFlag.AlignBottom)
    cnt.addStretch(1)
    al.addLayout(cnt)
    pb = QtWidgets.QProgressBar()
    pb.setObjectName("greenBar")
    pb.setTextVisible(False)
    pb.setFixedHeight(10)
    pb.setMaximum(max(total, 1))
    pb.setValue(done if total else (1 if tone in ("ok", "info") else 0))
    al.addWidget(pb)
    # ---- جودة التعريب: تنبيهات بأزرار إصلاح (مثل بطاقة الإنجازات في GameHub) ----
    qbox = QtWidgets.QFrame()
    qbox.setObjectName("qualityBox")
    ql = QtWidgets.QVBoxLayout(qbox)
    ql.setContentsMargins(0, 0, 0, 0)
    ql.setSpacing(8)
    al.addWidget(qbox)
    if e.get("upd_key") and (dl_load().get(e["upd_key"]) or {}).get("status") not in (None, "done", "cancelled"):
        al.addWidget(self.game_update_progress_card(p, e))  # التحديث جارٍ: التقدّم في مكان الإشعار نفسه
    elif e.get("new_ver"):
        nv = QtWidgets.QHBoxLayout()
        cur_v = installed_version(e)
        nv.addWidget(label("⬆  نسخة جديدة متوفرة: v%s%s" % (e["new_ver"], ("   (عندك v%s)" % cur_v) if cur_v else ""),
                           "cardTitle"))
        nv.addStretch(1)
        can_upd = bool(game_update_source(e)) and exists
        if can_upd:
            ub = button("⬇  تحديث", "accentPill", lambda: self.game_update_start(p))
            ub.setAccessibleName("gameUpdateBtn")
            nv.addWidget(ub)
        nv.addWidget(button("فتح صفحة اللعبة", "pillBtn" if can_upd else "accentPill",
                            lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(e.get("page_url") or ""))))
        nv.addWidget(button("✕", "pillBtn", lambda: (lib_set(p, new_ver=None, ver_dismiss=e.get("new_ver")),
                                                     self.refresh_library(), self.open_game(p)), "تجاهل هذه النسخة"))
        al.addLayout(nv)
        al.addWidget(label("التحديث يُثبَّت بجانب نسختك، وتنتقل إليه ترجماتك وحفظك، ولا يُترجم إلا الجديد."
                           if can_upd else
                           "بعد ما تنزّلها: أضف مجلدها الجديد، وتنتقل له ترجمات هذه النسخة تلقائياً فلا يُترجم إلا الجديد.",
                           "muted", True))
    _arcs = game_dir_archives(p) if exists and e.get("engine") in (None, "", "custom") else []
    if _arcs:  # مجلد اللعبة فيه ملف مضغوط فقط (تقرير Futa Concoction)
        al.addWidget(self.game_unpack_card(p, _arcs[0]))
    # ---- المكتبة المشتركة: تعريب جاهز من لاعبين آخرين / المطبّق وتقييمه ----
    try:
        self.shared_section(p, e, al, exists)
    except Exception as ex:  # noqa
        print("shared_section:", ex)
    # ---- تقدّم التعريب الجاري لهذه اللعبة (نفس عدّاد المكتبة، يتحدث لحظياً) ----
    jb = QtWidgets.QFrame()
    jl = QtWidgets.QVBoxLayout(jb)
    jl.setContentsMargins(0, 0, 0, 0)
    jl.setSpacing(6)
    jrow = QtWidgets.QHBoxLayout()
    jstage = label("", "cardTitle")
    jrow.addWidget(jstage)
    jrow.addStretch(1)
    jstop = button("■ إيقاف", "pillBtn", self.cancel)
    jrow.addWidget(jstop)
    jl.addLayout(jrow)
    jstatus = label("", "muted", True)
    jl.addWidget(jstatus)
    jb.hide()
    al.addWidget(jb)
    self.gp = dict(root=p, big=big, pct=pct, bar=pb, box=jb, stage=jstage, status=jstatus,
                   total=total, done=done, abtn=abtn, qbox=ql, updated=False)
    if exists and tone != "plain" and not _orig:
        self.quality_start(p, e)
    QtCore.QTimer.singleShot(0, self.gp_job_refresh)  # إن فُتحت الصفحة والتعريب جارٍ
    live = e.get("engine") in ("unity", "renpy")
    prov = PROVIDER_SPECS.get(cfg.get("provider", "google"), {}).get("name", "")
    al.addWidget(label(("الترجمة الحية تعمل أثناء اللعب: أي نص جديد يُترجم ويُحفظ تلقائياً. " if live else "")
                       + "خدمة الترجمة الحالية: " + prov, "muted", True))
    br = QtWidgets.QHBoxLayout()
    br.setSpacing(10)
    for txt, nm_, cb, en in (("متابعة التعريب / تحديث", "accentPill", lambda: self.start_job(p), exists),
                             ("مراجعة الترجمة", "pillBtn", lambda: self.open_editor(p), exists)):
        bb = button(txt, nm_, cb)
        bb.setEnabled(en)
        br.addWidget(bb)
        if nm_ == "accentPill" and abtn is not None:
            bb.hide()  # زر «تحديث التعريب» فوق الصورة يقوم بالعمل نفسه: لا نكرره
        self.gp.setdefault("btns", []).append(bb)
    if e.get("engine") == "renpy" and exists:
        stt = renpy_script_enabled(p)
        if stt is True:
            br.addWidget(button("إيقاف التعريب مؤقتاً", "pillBtn",
                                lambda: (self.toggle_renpy_script(p, False), self.open_game(p))))
        elif stt is False:
            br.addWidget(button("إعادة تفعيل التعريب", "accentPill",
                                lambda: (self.toggle_renpy_script(p, True), self.open_game(p))))
    shb = button("مشاركة التعريب", "pillBtn", lambda: self.shared_share_ui(p),
                 "شارك ترجمتك وتصحيحاتك وأسماء الشخصيات مع لاعبين آخرين")
    shb.setIcon(make_icon("share", colors.get("text", "#E8EAF0"), 16))
    shb.setIconSize(QtCore.QSize(16, 16))
    shb.setText(" " + shb.text().strip())
    shb.setEnabled(exists and done > 0)
    br.addWidget(shb)
    br.addStretch(1)
    rb = button("إزالة / استعادة…", "dangerPill", lambda: self.restore(p, rb))
    rb.setEnabled(exists)
    self.hover_open(rb, lambda: self.restore(p, rb))
    br.addWidget(rb)
    al.addLayout(br)
    mainc.addWidget(ac)

    # ---- عن اللعبة (وصف Steam) ----
    if media and media.get("desc"):
        dc = QtWidgets.QFrame()
        dc.setObjectName("bigCard")
        dl = QtWidgets.QVBoxLayout(dc)
        dl.setContentsMargins(26, 22, 26, 22)
        dl.setSpacing(10)
        dh = QtWidgets.QHBoxLayout()
        dh.addWidget(label("عن اللعبة", "cardTitle"))
        dh.addStretch(1)
        d_sw = button("", "progLink", None)
        d_sw.hide()
        dh.addWidget(d_sw)
        dl.addLayout(dh)
        orig = media["desc"]
        dd = label(orig, "descText", True)
        dd.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        dl.addWidget(dd)
        mainc.addWidget(dc)
        if not has_arabic(orig) and cfg.get("desc_ar", True) is not False:
            import hashlib
            cpath = os.path.join(CACHE_DIR, "desc_ar",
                                 hashlib.md5(orig.encode("utf-8")).hexdigest()[:16] + ".txt")
            st_ = {"ar": None, "show_ar": True}

            def _show(dd=dd, d_sw=d_sw, st_=st_, orig=orig):
                try:
                    if st_["ar"] and st_["show_ar"]:
                        dd.setText(st_["ar"])
                        dd.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
                        d_sw.setText("عرض النص الأصلي")
                    else:
                        dd.setText(orig)
                        dd.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)
                        d_sw.setText("عرض الترجمة" if st_["ar"] else "")
                    d_sw.setVisible(bool(st_["ar"]))
                    fx = QtWidgets.QGraphicsOpacityEffect(dd)
                    dd.setGraphicsEffect(fx)
                    an = QtCore.QPropertyAnimation(fx, b"opacity", dd)
                    an.setDuration(300)
                    an.setStartValue(0.2)
                    an.setEndValue(1.0)
                    an.finished.connect(lambda: dd.setGraphicsEffect(None))
                    an.start(QtCore.QAbstractAnimation.DeletionPolicy.DeleteWhenStopped)
                except RuntimeError:
                    pass
            d_sw.clicked.connect(lambda *_: (st_.__setitem__("show_ar", not st_["show_ar"]), _show()))
            if os.path.isfile(cpath):
                try:
                    st_["ar"] = open(cpath, encoding="utf-8").read()
                    _show()
                except OSError:
                    pass
            else:
                d_sw.setText("⏳ أترجم الوصف…")
                d_sw.setEnabled(False)
                d_sw.show()

                def _tr_desc(root=p, orig=orig, cpath=cpath):
                    out = None
                    try:
                        paras = [x.strip() for x in re.split(r"\n\s*\n|\n", orig) if x.strip()]
                        tr = make_live_translator(cfg, root)
                        res, _ = tr.translate(paras)
                        if paras and all(res.get(x) for x in paras):
                            out = "\n\n".join(res[x] for x in paras)
                            os.makedirs(os.path.dirname(cpath), exist_ok=True)
                            with open(cpath, "w", encoding="utf-8") as f:
                                f.write(out)
                    except Exception:  # noqa
                        out = None

                    def ui_():
                        try:
                            d_sw.setEnabled(True)
                            st_["ar"] = out
                            _show()
                        except RuntimeError:
                            pass
                    self.bridge.ui.emit(ui_)
                threading.Thread(target=_tr_desc, daemon=True).start()

    # ---- التشغيل ----
    mainc.addWidget(label("التشغيل", "secTitle"))
    fc = QtWidgets.QFrame()
    fc.setObjectName("bigCard")
    fcl = QtWidgets.QVBoxLayout(fc)
    fcl.setContentsMargins(26, 20, 26, 20)
    fcl.setSpacing(10)
    fcl.addWidget(label("ملف التشغيل", "cardTitle"))
    tgt = (how or {}).get("exe") or (how or {}).get("target") or ""
    if (how or {}).get("kind") == "steam":
        cur_txt = "عبر Steam (رقم اللعبة %s)" % tgt
    elif (how or {}).get("kind") == "gamehub":
        cur_txt = "عبر GameHub مباشرة (رقم اللعبة %s)" % tgt
    else:
        cur_txt = os.path.relpath(tgt, p) if tgt and str(tgt).startswith(p) else (str(tgt) or "لم يُعثر عليه")
    fcl.addWidget(label(("مختار يدوياً: " if e.get("exe") else "اختيار تلقائي: ") + cur_txt, "muted", True))
    frow = QtWidgets.QHBoxLayout()
    frow.addWidget(button("تغيير ملف التشغيل…", "pillBtn", lambda: (self.change_exe(p), self.open_game(p))))
    if e.get("exe"):
        frow.addWidget(button("العودة للاختيار التلقائي", "link", lambda: (lib_set(p, exe=None), self.open_game(p))))
    frow.addStretch(1)
    fcl.addLayout(frow)
    if sys.platform == "darwin" and gamehub_appid(p, e):
        ghc = QtWidgets.QCheckBox("التشغيل عبر GameHub (بدون علامة: يشغّلها البرنامج بنفسه)")
        ghc.setChecked(gamehub_prefers(e, p))
        ghc.toggled.connect(lambda on: (lib_set(p, gh_launch=bool(on), **({} if on else {"native": None, "runner": None})),
                                        self.open_game(p)))
        fcl.addWidget(ghc)
    elif e.get("appid"):
        stc = QtWidgets.QCheckBox("التشغيل عبر Steam")
        stc.setChecked(e.get("launch") != "direct")
        stc.toggled.connect(lambda on: (lib_set(p, launch="steam" if on else "direct"), self.open_game(p)))
        fcl.addWidget(stc)
    mainc.addWidget(fc)
    if exists:
        pats = patch_list(p)
        copies = patch_copies(p)
        inst_by_pid = {m.get("pid"): ok for m, ok in copies}

        def _stale(pt):
            """سجل باتش لا تطابقه ملفات اللعبة (أُعيد تنزيلها في نفس المكان)."""
            if pt.get("id") in inst_by_pid:
                return not inst_by_pid[pt["id"]]
            new = [it for it in pt.get("files") or [] if not it.get("had_game")]
            return bool(new) and not any(os.path.isfile(os.path.join(p, it["rel"])) for it in new)
        pats = [pt for pt in pats if not _stale(pt)]
        pending = [m for m, ok in copies if not ok]
        tried = getattr(self, "_bf_tried", set())
        self._bf_tried = tried
        nocopy = [pt for pt in pats if pt.get("id") not in inst_by_pid and pt.get("id") not in tried]
        tried.update(pt.get("id") for pt in nocopy)
        if nocopy:  # باتشات رُكّبت قبل هذه الميزة: نحفظ نسختها في الخلفية
            def _bf(nocopy=nocopy):
                for pt in nocopy:
                    try:
                        patch_backfill_copy(p, pt)
                    except Exception as ex:  # noqa
                        print("patch backfill:", ex)
            threading.Thread(target=_bf, daemon=True).start()
        pc = QtWidgets.QFrame()
        pc.setObjectName("bigCard")
        pcl = QtWidgets.QVBoxLayout(pc)
        pcl.setContentsMargins(26, 20, 26, 20)
        pcl.setSpacing(10)
        ph = QtWidgets.QHBoxLayout()
        ph.addWidget(label("الباتشات", "cardTitle"), 1)
        ph.addWidget(button("📦 تركيب باتش…", "pillBtn", lambda: self.install_patch_ui(p)))
        pcl.addLayout(ph)
        for m in pending:
            rw = QtWidgets.QHBoxLayout()
            rw.addWidget(label("💾 %s" % m.get("name"), "contName"))
            rw.addWidget(label("باتش ركّبته سابقاً وغير موجود الآن (أُعيد تنزيل اللعبة؟) · %s"
                               % time.strftime("%Y-%m-%d", time.localtime(m.get("time") or 0)), "muted"), 1)
            zp = os.path.join(patch_copy_dir(p), m.get("zip", ""))
            rw.addWidget(button("ركّبه", "accentPill",
                                lambda zp=zp, nm=m.get("name"): self.install_patch_ui(p, zp, saved_name=nm)))
            rw.addWidget(button("✕", "pillBtn", lambda m=m: self.patch_copy_forget(p, m), "حذف النسخة المحفوظة"))
            pcl.addLayout(rw)
        if not pats and not pending:
            pcl.addWidget(label("لعبة ناقصة محتوى؟ ركّب الباتش من هنا أو اسحب ملفه (zip) أو مجلده المفكوك وأفلته على هذه الصفحة. "
                                "تقدر تزيله متى ما بغيت وترجع اللعبة كما كانت.", "muted", True))
        for pt in pats:
            rw = QtWidgets.QHBoxLayout()
            rw.addWidget(label("📦 %s" % pt.get("name"), "contName"))
            rw.addWidget(label("%d ملف · %s" % (len(pt.get("files") or []),
                                                 time.strftime("%Y-%m-%d", time.localtime(pt.get("time") or 0))),
                               "muted"), 1)
            rw.addWidget(button("إزالة", "dangerPill", lambda pid=pt["id"], nm=pt.get("name"): self.remove_patch_ui(p, pid, nm)))
            pcl.addLayout(rw)
        mainc.addWidget(pc)
        if pats:
            self.patch_autofix(p, pats, e.get("engine"))
    if e.get("engine") not in ("renpy", "unity") and exists:
        mc = QtWidgets.QFrame()
        mc.setObjectName("bigCard")
        mcl = QtWidgets.QVBoxLayout(mc)
        mcl.setContentsMargins(26, 20, 26, 20)
        mcl.setSpacing(10)
        mcl.addWidget(label("طريقة عرض العربي داخل اللعبة", "cardTitle"))
        mcl.addWidget(label("إن ظهر النص معكوساً أو بحروف مفككة، جرّب طريقة أخرى. يُعاد تطبيق التعريب فوراً "
                            "دون ترجمة جديدة.", "muted", True))
        mcb = QtWidgets.QComboBox()
        default_m = ENGINE_PRESETS.get(e.get("engine"), ("", "reshape_reverse"))[1] or "reshape_reverse"
        mcb.addItem("تلقائي (%s)" % MODES.get(default_m, ""), "")
        for mk, mt in MODES.items():
            mcb.addItem(mt, mk)
        mcb.setCurrentIndex(max(0, mcb.findData(e.get("ar_mode") or "")))

        def _mode_changed(_i, p=p, mcb=mcb):
            lib_set(p, ar_mode=mcb.currentData() or None)
            self.start_job(p)
        mcb.currentIndexChanged.connect(_mode_changed)
        mcl.addWidget(mcb)
        wr = QtWidgets.QHBoxLayout()
        wr.addWidget(label("طول السطر في نافذة الحوار:", "muted"))
        wsp = QtWidgets.QSpinBox()
        wsp.setRange(0, 200)
        auto_w = AUTO_WRAP.get(e.get("engine"), 0)
        wsp.setSpecialValueText("تلقائي (%s)" % (("%d حرف" % auto_w) if auto_w else "بدون تقسيم"))
        wsp.setValue(max(0, int(e.get("wrap") or 0)))
        wsp.setToolTip("تلقائي، أو عدد الأحرف في السطر. يقسّم الجمل العربية الطويلة حتى لا تخرج عن نافذة الحوار.\n"
                       "لإيقاف التقسيم ضع رقماً كبيراً مثل 200.")
        wr.addWidget(wsp)
        wr.addWidget(button("تطبيق", "pillBtn", lambda wsp=wsp: (lib_set(p, wrap=wsp.value()), self.start_job(p))))
        wr.addStretch(1)
        mcl.addLayout(wr)
        mainc.addWidget(mc)
    if e.get("engine") == "unity" and exists:
        uc = QtWidgets.QFrame()
        uc.setObjectName("bigCard")
        ucl = QtWidgets.QVBoxLayout(uc)
        ucl.setContentsMargins(26, 20, 26, 20)
        ucl.setSpacing(8)
        ucl.addWidget(label("طول السطر", "cardTitle"))
        ucl.addWidget(label("إذا خرج النص العربي عن نافذة الحوار، حدد عدد الأحرف في السطر (جرّب 50 ثم عدّل). "
                            "يُطبَّق على الترجمات المحفوظة وعلى الجديدة أثناء اللعب.", "muted", True))
        ur = QtWidgets.QHBoxLayout()
        usp = QtWidgets.QSpinBox()
        usp.setRange(0, 200)
        usp.setSpecialValueText("بدون تقسيم (حسب أسطر النص الأصلي)")
        usp.setValue(max(0, int(e.get("wrap") or 0)))
        ur.addWidget(usp)

        def _uw(usp=usp, p=p):
            lib_set(p, wrap=usp.value())
            n_ = unity_clean_autotr(p, usp.value())
            self.toast("طول السطر: " + (("%d حرف" % usp.value()) if usp.value() >= 12 else "بدون تقسيم"),
                       "أُعيد تقسيم %d ترجمة. أعد تشغيل اللعبة لترى التغيير." % n_, "ok", (), 6000)
        ur.addWidget(button("تطبيق", "pillBtn", _uw))
        ur.addStretch(1)
        ucl.addLayout(ur)
        mainc.addWidget(uc)
    # ---- أسماء الشخصيات ----
    nc = QtWidgets.QFrame()
    nc.setObjectName("bigCard")
    ncl = QtWidgets.QVBoxLayout(nc)
    ncl.setContentsMargins(26, 20, 26, 20)
    ncl.setSpacing(8)
    nh = QtWidgets.QHBoxLayout()
    nh.addWidget(label("أسماء الشخصيات", "cardTitle"))
    nh.addStretch(1)
    nh.addWidget(button("اكتشاف الأسماء الآن", "pillBtn", lambda: self.detect_names_ui(p)))
    pairs = names_load(p)
    if pairs and (e.get("done") or 0) > 0:
        nh.addWidget(button("✔ تطبيق الأسماء على اللعبة", "pillBtn", lambda: self.apply_names_ui(p)))
    ncl.addLayout(nh)
    ncl.addWidget(label("تُكتب الأسماء بالعربية مرة واحدة وتثبت في كل الترجمة. عدّل أي اسم ثم اضغط "
                        "«تطبيق الأسماء على اللعبة»: يتغيّر في كل النصوص المعرّبة فوراً بدون ترجمة من جديد.",
                        "muted", True))
    if names_applied(p) is None and getattr(self, "_names_orig_for", None) != p:
        self._names_orig = {x[0]: x[1] for x in pairs}  # الكتابة الحالية = المطبّقة في الترجمات
        self._names_orig_for = p
    ngrid = QtWidgets.QGridLayout()
    ngrid.setHorizontalSpacing(12)
    ngrid.setVerticalSpacing(6)
    self._name_edits = []
    for r_, (en, ar) in enumerate(pairs[:60]):
        ngrid.addWidget(label(en, "infoVal"), r_, 0)
        ed = QtWidgets.QLineEdit(ar)
        ed.setMaximumWidth(260)
        ed.editingFinished.connect(lambda p=p: self.save_names_ui(p))
        ngrid.addWidget(ed, r_, 1)
        rm = button("✕", "flat", lambda en=en, p=p: (names_save(p, [x for x in names_load(p) if x[0] != en]),
                                                     self.open_game(p)), "حذف الاسم")
        ngrid.addWidget(rm, r_, 2)
        self._name_edits.append((en, ed))
    if pairs:
        ncl.addLayout(ngrid)
    else:
        ncl.addWidget(label("لا توجد أسماء بعد. تُكتشف تلقائياً عند التعريب، أو اضغط «اكتشاف الأسماء الآن».", "muted", True))
    add_r = QtWidgets.QHBoxLayout()
    n_en = QtWidgets.QLineEdit()
    n_en.setPlaceholderText("الاسم كما في اللعبة (مثل Akane)")
    n_ar = QtWidgets.QLineEdit()
    n_ar.setPlaceholderText("بالعربي (مثل أكاني)")
    add_r.addWidget(n_en)
    add_r.addWidget(n_ar)
    add_r.addWidget(button("إضافة", "pillBtn", lambda: n_en.text().strip() and n_ar.text().strip() and (
        names_save(p, [x for x in names_load(p) if x[0] != n_en.text().strip()] + [[n_en.text().strip(), n_ar.text().strip()]]),
        self.open_game(p))))
    ncl.addLayout(add_r)
    mainc.addWidget(nc)
    win_game = os.name != "nt" and how and how.get("kind") in ("win", "nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love")
    if win_game:
        rc = QtWidgets.QFrame()
        rc.setObjectName("bigCard")
        rcl = QtWidgets.QVBoxLayout(rc)
        rcl.setContentsMargins(26, 20, 26, 20)
        rcl.setSpacing(10)
        rcl.addWidget(label("طريقة تشغيل هذه اللعبة على جهازك", "cardTitle"))
        rgrp = QtWidgets.QButtonGroup(rc)
        native_ok = bool(rpgm_app_dir(p) or renpy_native_plan(p) or nw_native_plan(p, unpack=False)
                         or (sys.platform == "darwin" and (is_rgss_folder(p) or love_native_plan(p))))
        found = detect_runners()
        cur_native = how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love")
        cur = e.get("runner") or ""
        opts = []
        if native_ok:
            opts.append(("native", "أصلي بدون Wine (موصى به)", "الأسرع والأكثر استقراراً", True))
        for k, nm in WIN_RUNNERS[1:]:
            if k == "custom":
                app_ = e.get("runner_app") or cfg.get("win_runner_app")
                if app_:
                    opts.append((k, "تطبيق آخر: " + os.path.basename(app_.rstrip("/")), "", True))
                continue
            opts.append((k, nm, "مثبت على جهازك" if k in found else "غير مثبت", k in found))
        for k, nm, note, ok in opts:
            r_ = QtWidgets.QRadioButton(nm + (("   —   " + note) if note else ""))
            r_.setObjectName("runOpt")
            r_.setEnabled(ok)
            r_.setChecked((k == "native" and cur_native) or (not cur_native and k == (cur or cfg.get("win_runner", ""))))
            r_.toggled.connect(lambda on, k=k: on and self.set_game_runner(p, k))
            rgrp.addButton(r_)
            rcl.addWidget(r_)
            if k == "proton" and ok:  # نسخة Proton لهذه اللعبة
                pcb = self.proton_combo(e.get("proton") or cfg.get("win_proton"))
                pcb.setEnabled(r_.isChecked())
                r_.toggled.connect(pcb.setEnabled)
                pcb.activated.connect(lambda *_, cb=pcb: (lib_set(p, proton=cb.currentData()),
                                                          self.set_game_runner(p, "proton")))
                rcl.addWidget(pcb)
        rcl.addWidget(button("📂 اختيار تطبيق آخر لتشغيلها...", "link", lambda: (self.choose_runner(p, False), self.open_game(p))))
        if not WINE_HIDDEN:
            rcl.addWidget(button("🍷 تثبيت / إصلاح Wine", "link", self.wine_doctor_ui))
        mainc.addWidget(rc)
    cols.addLayout(mainc, 1)

    # ---- اللوحة الجانبية: معلومات اللعبة بصفوف مفصولة بخطوط ----
    side = QtWidgets.QVBoxLayout()
    side.setSpacing(18)
    ip = QtWidgets.QFrame()
    ip.setObjectName("infoPanel")
    ip.setFixedWidth(310)
    ipl = QtWidgets.QVBoxLayout(ip)
    ipl.setContentsMargins(22, 20, 22, 14)
    ipl.setSpacing(0)
    # «معرّبة» تعني 99% فأكثر: لا نقول «بالكامل» و«100%» وما زالت نصوص لم تُترجم (كانت الصفحة تعرض 100% و99% معاً)
    head = label(st if st != "معرّبة" else ("معرّبة بالكامل" if full_ or not total else "معرّبة تقريباً"), "infoHead")
    hrow = QtWidgets.QHBoxLayout()
    hrow.setSpacing(14)
    if total:
        hrow.addWidget(PctRing(done * 100.0 / max(1, total), 64, tone), 0, Qt.AlignmentFlag.AlignVCenter)
    hcol = QtWidgets.QVBoxLayout()
    hcol.setSpacing(2)
    hcol.addWidget(head)
    if total:
        hcol.addWidget(label("{:,} من {:,} نص".format(done, total), "infoSub"))
    hrow.addLayout(hcol, 1)
    ipl.addLayout(hrow)
    ipl.addSpacing(14)
    srcs = []
    if media and media.get("source"):
        srcs.append(media["source"])
    elif e.get("appid"):
        srcs.append("Steam")
    elif "itch" in p.lower():
        srcs.append("itch.io")
    elif "gog" in p.lower():
        srcs.append("GOG")
    chips = QtWidgets.QHBoxLayout()
    chips.setSpacing(6)
    for c_ in srcs + ([eng] if eng else []):
        chips.addWidget(brand_chip(c_) if c_ in srcs else label(c_, "chipOut"))
    chips.addStretch(1)
    ipl.addLayout(chips)
    ipl.addSpacing(10)
    kind_txt = {"steam": "عبر Steam", "nwjs": "أصلي بدون Wine", "easyrpg": "EasyRPG Player (بالعربية)", "renpy_sdk": "أصلي بدون Wine", "mkxpz": "أصلي بدون Wine (mkxp-z)", "qspider": "أصلي بدون Wine (qSpider)", "qnav": "أصلي بدون Wine (Quest Navigator)",
                "app": "تطبيق ماك", "sh": "أصلي", "bin": "أصلي", "exe": "مباشر", "open": "مشغّل QSP"}
    launch_txt = kind_txt.get((how or {}).get("kind"), "") or ("عبر " + rl if rl else "—")
    rows = []
    if media:
        rows += [("المطوّر", media.get("dev")), ("الناشر", media.get("pub")), ("تاريخ الإصدار", media.get("date")),
                 ("النوع", media.get("genres"))]
    rows += [("المحرك", eng + ((" " + ver) if ver else "")), ("التشغيل", launch_txt),
             ("النصوص المعرّبة", ("{:,} / {:,}".format(done, total)) if total else "—"),
             ("وقت اللعب", fmt_playtime(e.get("playtime")) or "لم تُلعب بعد"),
             ("آخر لعب", fmt_ago(e.get("last_played")) or "—"),
             ("خدمة الترجمة", prov)]
    rows = [(k_, v_) for k_, v_ in rows if v_]
    for n_, (k_, v_) in enumerate(rows):
        rr = QtWidgets.QHBoxLayout()
        rr.setContentsMargins(0, 11, 0, 11)
        rr.addWidget(label(k_, "infoKey"))
        rr.addStretch(1)
        vv = label(v_, "infoVal")
        vv.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        vv.setWordWrap(len(v_) > 22)
        vv.setMaximumWidth(210)
        rr.addWidget(vv)
        ipl.addLayout(rr)
        if n_ < len(rows) - 1:
            sp = QtWidgets.QFrame()
            sp.setObjectName("infoSep")
            sp.setFixedHeight(1)
            ipl.addWidget(sp)
    side.addWidget(ip)
    if total and done:
        cmp_box = QtWidgets.QFrame()
        cmp_box.setObjectName("infoPanel")
        cmp_box.setFixedWidth(310)
        cbl = QtWidgets.QVBoxLayout(cmp_box)
        cbl.setContentsMargins(16, 14, 16, 12)
        cbl.setSpacing(10)
        ch = QtWidgets.QHBoxLayout()
        ch.addWidget(label("قبل وبعد", "infoHead"))
        ch.addStretch(1)
        nb = QtWidgets.QToolButton()
        nb.setObjectName("progBtn")
        nb.setIcon(make_icon("refresh", "#C9CDD6", 16))
        nb.setIconSize(QtCore.QSize(14, 14))
        nb.setFixedSize(28, 28)
        nb.setToolTip("مثال آخر")
        nb.setCursor(Qt.CursorShape.PointingHandCursor)
        ch.addWidget(nb)
        cbl.addLayout(ch)
        hold = QtWidgets.QVBoxLayout()
        cbl.addLayout(hold)
        cmp_box.hide()
        side.addWidget(cmp_box)

        def _load_samples(root=p, box=cmp_box, hold=hold, nb=nb):
            import random
            try:
                mem = tr_load(tr_memory_path(root))
            except Exception:  # noqa
                mem = {}
            good = [(k_, v_) for k_, v_ in mem.items()
                    if isinstance(v_, str) and has_arabic(v_) and 30 <= len(k_) <= 170
                    and re.search(r"[A-Za-z]{3}", k_) and "\\" not in k_ and "<" not in k_ and "[" not in k_]
            random.shuffle(good)
            good = good[:25]

            def ui_():
                try:
                    if not good:
                        return
                    cs = CompareSlider(good)
                    hold.addWidget(cs)
                    nb.clicked.connect(lambda *_: cs.next_sample())
                    box.show()
                except RuntimeError:
                    pass
            self.bridge.ui.emit(ui_)
        threading.Thread(target=_load_samples, daemon=True).start()
    lk = QtWidgets.QFrame()
    lk.setObjectName("infoPanel")
    lk.setFixedWidth(310)
    lkl = QtWidgets.QVBoxLayout(lk)
    lkl.setContentsMargins(18, 16, 18, 16)
    lkl.setSpacing(8)
    lkl.addWidget(label("رابط صفحة اللعبة", "cardTitle"))
    lkl.addWidget(label("الصق رابطها من F95zone أو Steam أو itch.io أو GOG أو أي موقع (أو رابط قائمة F95 فأبحث فيها باسم اللعبة)، فأجلب منه الصور والمقاطع والمعلومات.",
                        "muted", True))
    link_ed = QtWidgets.QLineEdit(e.get("page_url") or (media or {}).get("page") or "")
    link_ed.setPlaceholderText("https://...")
    link_ed.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    lkl.addWidget(link_ed)
    lrow = QtWidgets.QHBoxLayout()
    lrow.addWidget(button("استيراد", "accentPill", lambda: self.import_page_url(p, link_ed.text())))
    if e.get("page_url"):
        lrow.addWidget(button("إلغاء الرابط", "link", lambda: self.import_page_url(p, "")))
    if media and media.get("title") and media["title"].strip() != e.get("name", "").strip():
        lkl.addWidget(button("اعتماد الاسم: " + media["title"][:40], "link",
                             lambda t=media["title"].strip(): (lib_set(p, name=t), self.refresh_library())))
    lrow.addStretch(1)
    lkl.addLayout(lrow)
    side.addWidget(lk)
    acts = QtWidgets.QFrame()
    acts.setObjectName("infoPanel")
    acts.setFixedWidth(310)
    acl = QtWidgets.QVBoxLayout(acts)
    acl.setContentsMargins(12, 12, 12, 12)
    acl.setSpacing(2)
    if media and media.get("page"):
        acl.addWidget(button("فتح صفحة اللعبة على " + media.get("source", "المتجر"), "flat",
                             lambda u=media["page"]: QtGui.QDesktopServices.openUrl(QtCore.QUrl(u))))
    acl.addWidget(button("إضافة صور إلى المعرض…", "flat", lambda: self.media_add(p)))
    if n_hidden:
        acl.addWidget(button("إظهار الصور المحذوفة (%d)" % n_hidden, "flat", lambda: self.media_unhide(p)))
    for txt, cb in (("اختيار صور اللعبة من SteamGridDB", lambda: self.pick_cover_sgdb(p)),
                    ("تغيير الغلاف (صورة من جهازك)", lambda: self.change_cover(p)),
                    ("إعادة التسمية", lambda: (self.rename_game(p), self.open_game(p))),
                    ("فتح مجلد اللعبة", lambda: self.open_folder(p)),
                    ("إنشاء تقرير مشكلة", lambda: self.report_ui(p)),
                    ("🗑 إلغاء التثبيت…", lambda: self.uninstall_ui(p))):
        acl.addWidget(button(txt, "flat", cb))
    side.addWidget(acts)
    side.addStretch(1)
    cols.addLayout(side)
    v.addLayout(cols)
    v.addStretch(1)
    old_body = self.game_scroll.takeWidget()  # لا نحذف الصفحة القديمة فوراً (قد تكون قائمتها مفتوحة)
    if old_body is not None:
        old_body.hide()
        old_body.deleteLater()
    body.setObjectName("scrollBody")
    # خلفية الصفحة تأخذ لون الغلاف أولاً، ثم تتبع الصورة أو الفيديو المعروض (مثل GameHub)
    try:
        glow_src = hero or find_wide(e, allow_net=False)
        body.set_tone(image_tone(QtGui.QImage(glow_src)) if glow_src else None)
    except Exception:  # noqa
        pass
    # الصفحة الظاهرة أولاً ثم المحتوى: كان يُرتَّب بعرض صفحة مخفية قديم، ويُرسم لحظةً مقصوصاً ومنزاحاً
    # (العنوان مقطوع وعمود فارغ) قبل أن يُعاد ترتيبه. ولا انزلاق بالموضع: يثبّت الموضع القديم إن تغيّر العرض.
    if self.pages.currentIndex() != 4:
        self.go(4)
    self.game_scroll.setWidget(body)
    try:
        body.resize(self.game_scroll.viewport().width(), max(body.sizeHint().height(), body.height()))
        body.layout().activate()
    except RuntimeError:
        pass
    self.fade_in(body, 260, slide=False)

def discover_ui(self):
    """نافذة اكتشاف الألعاب المثبتة واختيار ما يُضاف إلى المكتبة."""
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("اكتشاف ألعابي")
    d.resize(720, 560)
    v = QtWidgets.QVBoxLayout(d)
    v.setSpacing(10)
    v.addWidget(label("اكتشاف الألعاب المثبتة على جهازك", "h2"))
    v.addWidget(label("أبحث في Steam وitch.io وGOG وEpic وHeroic ومجلدات الألعاب، وأعرض فقط الألعاب التي "
                      "يعرف البرنامج تعريبها. الإضافة لا تغيّر أي ملف في اللعبة.", "muted", True))
    status = label("⏳ جاري البحث...", "muted")
    v.addWidget(status)
    lst = QtWidgets.QListWidget()
    lst.setAlternatingRowColors(False)
    v.addWidget(lst, 1)
    row = QtWidgets.QHBoxLayout()
    sel_all = button("تحديد الكل", None, None)
    row.addWidget(sel_all)
    row.addStretch(1)
    cancel = button("إغلاق", None, d.reject)
    row.addWidget(cancel)
    add = button("إضافة المحدد إلى المكتبة", "accent", d.accept)
    add.setEnabled(False)
    row.addWidget(add)
    v.addLayout(row)
    found = []

    def toggle_all():
        for i in range(lst.count()):
            it = lst.item(i)
            if it.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                it.setCheckState(Qt.CheckState.Checked)
    sel_all.clicked.connect(lambda *_: toggle_all())

    def prog(n, total, name):
        self.bridge.ui.emit(lambda: status.setText("⏳ فحص %d من %d: %s" % (n, total, name)))

    def done(res):
        found[:] = res
        try:
            lst.clear()
        except RuntimeError:
            return
        new = [g for g in res if not g["in_lib"]]
        status.setText(("وجدت %d لعبة قابلة للتعريب، منها %d ليست في مكتبتك." % (len(res), len(new)))
                       if res else "لم أجد ألعاباً قابلة للتعريب في الأماكن المعتادة. أضف لعبتك بزر «إضافة لعبة».")
        for g in res:
            eng = (g.get("label") or "").split(" (")[0]
            it = QtWidgets.QListWidgetItem("%s\n%s · %s%s" % (g["name"], g["source"], eng,
                                                              "   (موجودة في مكتبتك)" if g["in_lib"] else ""))
            it.setToolTip(g["path"])
            if g["in_lib"]:
                it.setFlags(Qt.ItemFlag.ItemIsEnabled)
            else:
                it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked)
            lst.addItem(it)
        add.setEnabled(bool(new))

    def job():
        try:
            res = discover_games(prog)
        except Exception as ex:  # noqa
            res = []
            self.bridge.ui.emit(lambda m=str(ex): status.setText("تعذر البحث: " + m))
        self.bridge.ui.emit(lambda: done(res))
    threading.Thread(target=job, daemon=True).start()
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return
    n = 0
    for i, g in enumerate(found):
        it = lst.item(i)
        if it is not None and not g["in_lib"] and it.checkState() == Qt.CheckState.Checked:
            n += 1 if lib_add_discovered(g) else 0
    self.refresh_library()
    if n:
        self.statusBar().showMessage("✔ أُضيفت %d لعبة إلى مكتبتك. افتح أي لعبة واضغط «متابعة التعريب» لتعريبها." % n, 12000)

