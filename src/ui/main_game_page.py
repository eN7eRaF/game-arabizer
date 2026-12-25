# @arabizer-part indent=8
# ================= صفحة اللعبة (بأسلوب منصات الألعاب) =================
def build_game_page(self):
    self.game_scroll = QtWidgets.QScrollArea()
    self.game_scroll.setWidgetResizable(True)
    self.game_scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    self.game_scroll.setWidget(QtWidgets.QWidget())
    self.game_path = None
    return self.game_scroll

def game_back_link(self):
    b = button("المكتبة", "quiet", self.go_back)
    b.setAccessibleName("رجوع")
    b.setIcon(make_icon("back", "#A6A6A6", 16))
    b.setIconSize(QtCore.QSize(16, 16))
    prev = self.page_hist[-1] if self.page_hist and self.pages.currentIndex() == 4 else self.pages.currentIndex()
    b.setText(next((t for _ic, t, pg in NAV_SECTIONS if pg == nav_section_page(prev)), "المكتبة"))
    return b


def desc_translated(self, orig, root=None):
    """وصف اللعبة بالعربية بخدمتك المختارة (يُحفظ فلا يُترجم مرتين): (النص، زر «عرض النص الأصلي»)."""
    dd = label(orig, "descText", True)
    dd.setTextFormat(Qt.TextFormat.PlainText)
    dd.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    d_sw = button("", "progLink", None)
    d_sw.hide()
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
                an.setDuration(DS_MOTION["dialog"])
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

            def _tr_desc(root=root, orig=orig, cpath=cpath):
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
    return dd, d_sw


def game_lang_pick(self, p, orig):
    """«بالعربية / بلغتها الأصلية»: يبدّل ملفات اللعبة إن اختلف الاختيار عن حالها، ثم يعرض حالها الفعلي."""
    if orig != orig_mode_on(p):
        self.orig_mode_toggle(p)
    try:
        (self.game_orig_btn if orig_mode_on(p) else self.game_ar_btn).setChecked(True)
    except (AttributeError, RuntimeError):
        pass


def game_sample_card(self, p, done):
    """جملة من تعريب اللعبة بجانب أصلها، و«راجع الترجمة»، و«مشاركة التعريب»."""
    w = QtWidgets.QWidget()
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(10)
    card_ = QtWidgets.QFrame()
    card_.setObjectName("sampleCard")
    ch = QtWidgets.QHBoxLayout(card_)
    ch.setContentsMargins(0, 0, 0, 0)
    ch.setSpacing(0)
    txt = []
    for i, (cap, nm) in enumerate((("في اللعبة الآن", "sampleAr"), ("النص الأصلي", "sampleSrc"))):
        half = QtWidgets.QFrame()
        half.setObjectName("sampleHalf%d" % i)
        hv = QtWidgets.QVBoxLayout(half)
        hv.setContentsMargins(22, 18, 22, 20)
        hv.setSpacing(8)
        hv.addWidget(label(cap, "sampleCap"))
        lb = label("", nm, True)
        lb.setAlignment((Qt.AlignmentFlag.AlignLeft if i else Qt.AlignmentFlag.AlignRight)
                        | Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignAbsolute)
        if i:
            lb.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        lb.setTextFormat(Qt.TextFormat.PlainText)
        hv.addWidget(lb, 1)
        ch.addWidget(half, 1)
        txt.append(lb)
    card_.hide()
    v.addWidget(card_)
    row = QtWidgets.QHBoxLayout()
    row.setSpacing(14)
    row.addWidget(button("راجع الترجمة", "goldLink", lambda: self.open_editor(p)))
    nxt = button("جملة من {:,}".format(done), "quiet", None, "اعرض جملة أخرى")
    nxt.hide()
    row.addWidget(nxt)
    row.addStretch(1)
    row.addWidget(button("مشاركة التعريب", "quiet", lambda: self.shared_share_ui(p),
                         "شارك ترجمتك وتصحيحاتك وأسماء الشخصيات مع لاعبين آخرين"))
    v.addLayout(row)

    def load():
        import random
        try:
            mem = tr_load(tr_memory_path(p))
        except Exception:  # noqa
            mem = {}
        good = [(a, b) for a, b in mem.items()
                if isinstance(b, str) and has_arabic(b) and 30 <= len(a) <= 170
                and re.search(r"[A-Za-z]{3}", a) and "\\" not in a and "<" not in a and "[" not in a]
        random.shuffle(good)
        good = good[:25]

        def show(i=0):
            src, ar = good[i % len(good)]
            txt[0].setText(" ".join(ar.split()))
            txt[1].setText(" ".join(src.split()))

        def ui_():
            try:
                if not good:
                    return
                pos = [0]
                show()
                nxt.clicked.connect(lambda *_: (pos.__setitem__(0, pos[0] + 1), show(pos[0])))
                nxt.show()
                card_.show()
            except RuntimeError:
                pass
        self.bridge.ui.emit(ui_)
    threading.Thread(target=load, daemon=True).start()
    return w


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
    v.setSpacing(24)
    if not BIGMODE["on"]:  # فيها «رجوع» في الشريط العلوي
        v.addWidget(self.game_back_link(), 0, Qt.AlignmentFlag.AlignLeft)  # Left = بداية السطر (اليمين)
    # تنبيهات تحتاج قراراً (نسخة جديدة، ملف لم يُفك، تعريب جاهز…): فوق العمودين، ولا تظهر إلا عند الحاجة
    notes = QtWidgets.QVBoxLayout()
    notes.setSpacing(14)
    v.addLayout(notes)

    def note_card():
        f = QtWidgets.QFrame()
        f.setObjectName("bigCard")
        l_ = QtWidgets.QVBoxLayout(f)
        l_.setContentsMargins(22, 16, 22, 16)
        l_.setSpacing(8)
        notes.addWidget(f)
        return l_
    right_w = QtWidgets.QWidget()  # عمود الاسم والتشغيل (يمين)
    rcol = QtWidgets.QVBoxLayout(right_w)
    rcol.setContentsMargins(0, 0, 0, 0)
    rcol.setSpacing(18)
    lcol = QtWidgets.QVBoxLayout()  # عمود الصور والنصين (يسار)
    lcol.setSpacing(14)
    _parts = lib_group_members(e) if e.get("group") else []
    nm_ = (e.get("group_name") or e.get("name", "")) if len(_parts) > 1 else e.get("name", "")
    t = label(nm_, "gameName", True)
    t.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
    hv = QtWidgets.QVBoxLayout()
    hv.setSpacing(6)
    hv.addWidget(t)
    src_ = game_source_name(e)
    who_ = " ".join(x for x in (genre_ar((media or {}).get("genres")),
                                ("من " + media["dev"]) if media and media.get("dev") else "") if x)
    sub_ = "، ".join(x for x in (who_,
                                 ("محرك " + eng) if eng else "",
                                 "على جهازك" if src_ == "جهازي" else "عبر " + src_) if x)
    hv.addWidget(ar_label(sub_, "pageSub", True))
    rcol.addLayout(hv)
    tr = QtWidgets.QVBoxLayout()
    tr.setSpacing(8)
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
    if tr.count():
        rcol.addLayout(tr)
    total, done = e.get("total") or 0, e.get("done") or 0
    self.big_play = None
    if BIGMODE["on"]:  # الشاشة الكبيرة: أربعة أزرار كبيرة أعلى الصفحة (العب، عرّب، حسّن، الإعدادات)
        act = QtWidgets.QHBoxLayout()
        act.setSpacing(16)
        running_ = p in self.running or bool(getattr(self, "ext_running", {}).get(p))
        bp = QtWidgets.QPushButton(" إنهاء اللعبة" if running_ else " العب")
        bp.setObjectName("bigActMain")
        bp.setIcon(make_icon("stop" if running_ else "play", colors["on_accent"], 28))
        bp.setEnabled(exists)
        bp.clicked.connect(lambda *_: self.play_or_end(p))
        act.addWidget(bp)
        self.big_play = bp
        ba = QtWidgets.QPushButton(" عرّب" if tone == "plain" else " تحديث التعريب")
        ba.setObjectName("bigAct")
        ba.setIcon(make_icon("translate", colors["text"], 28))
        ba.setEnabled(exists)
        ba.clicked.connect(lambda *_: self.start_job(p))
        act.addWidget(ba)
        br = QtWidgets.QPushButton(" حسّن الترجمة")
        br.setObjectName("bigAct")
        br.setIcon(make_icon("sparkle", colors["text"], 28))
        br.setEnabled(exists and tone != "plain")
        br.clicked.connect(lambda *_: self.ai_refine_ask(p))
        act.addWidget(br)
        bs = QtWidgets.QPushButton(" الإعدادات")
        bs.setObjectName("bigAct")
        bs.setIcon(make_icon("settings", colors["text"], 28))
        bs.clicked.connect(lambda *_, bs=bs: self.build_game_menu(p, lib_get(p) or e).popup(
            bs.mapToGlobal(QtCore.QPoint(0, bs.height()))))
        act.addWidget(bs)
        act.addStretch(1)
        v.addLayout(act)
    if not exists:
        mrow = note_card()
        mrow.addWidget(label("مجلد اللعبة غير موجود في مكانه. إن نقلتها، حدّد مكانها الجديد وينتقل معها "
                             "تعريبها وكل بياناتها.", "muted", True))
        mrow.addWidget(button("حدّد مكانها الجديد…", "accentPill", lambda: self.relocate_game(p)), 0,
                       Qt.AlignmentFlag.AlignLeft)

    # بطاقات الإعدادات تحت التصميم: ملف التشغيل والباتشات والأسماء وغيرها (تُفتح بزر «إعدادات هذه اللعبة»)
    mainc = QtWidgets.QVBoxLayout()
    mainc.setSpacing(18)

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
    stage = MediaStage(self, items, e.get("name", ""), p)
    stage.n_hidden = n_hidden
    self.game_stage = stage
    lcol.addWidget(stage)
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

    # ---- نسبة التعريب وخطها ----
    _orig = bool(e.get("original")) and exists
    pv = QtWidgets.QVBoxLayout()
    pv.setSpacing(10)
    cnt = QtWidgets.QHBoxLayout()
    big, pct = label("", "gpState"), label("", "gpCount")
    cnt.addWidget(big, 1)
    cnt.addWidget(pct)
    pv.addLayout(cnt)
    pb = ProgressLine(2)
    pv.addWidget(pb)
    rcol.addLayout(pv)
    # ---- «بالعربية / بلغتها الأصلية» ثم «العب» ----
    play_v = QtWidgets.QVBoxLayout()
    play_v.setSpacing(10)
    self.game_orig_btn = self.game_ar_btn = None
    if exists and (_orig or orig_mode_available(p)):
        seg = segment([("ar", "بالعربية"), ("orig", "بلغتها الأصلية")], lambda k: self.game_lang_pick(p, k == "orig"))
        self.game_ar_btn, self.game_orig_btn = seg.btns["ar"], seg.btns["orig"]
        (self.game_orig_btn if _orig else self.game_ar_btn).setChecked(True)
        self.game_orig_btn.setToolTip("ترجع ملفات اللعبة الأصلية فوراً، ويبقى التعريب محفوظاً جانباً.")
        self.game_ar_btn.setToolTip("يرجع التعريب كما كان، بلا ترجمة من جديد.")
        play_v.addWidget(seg, 0, Qt.AlignmentFlag.AlignLeft)
    self.game_play = button("", "playBig", lambda: self.play_or_end(p))
    self.game_play.setIconSize(QtCore.QSize(20, 20))
    running = p in self.running or bool(getattr(self, "ext_running", {}).get(p))
    self.set_play_state(p, "running" if running else "idle")
    if exists and (find_launch(e) or {}).get("kind") in ("gamehub", "steam") \
            and p not in getattr(self, "ext_running", {}):
        QtCore.QTimer.singleShot(300, lambda: self.watch_external(p, 40))  # شغّلتها من GameHub نفسه؟
    play_v.addWidget(self.game_play)
    self.game_play.setVisible(not BIGMODE["on"])  # الشاشة الكبيرة لها زرها أعلى الصفحة
    abtn = None
    if exists:  # زر التعريب الواحد: يتغير حسب الحالة (gp_abtn_refresh)
        abtn = ArabizeButton(lambda: self.arabize_btn_click(p))
        play_v.addWidget(abtn)
    rcol.addLayout(play_v)
    # ---- «ترجمة الشاشة» و«فحص التعريب» ----
    _scr_on = bool(e.get("screen_tr"))
    two = QtWidgets.QHBoxLayout()
    two.setSpacing(8)
    _sb = button(" ترجمة الشاشة", "pillBtn",
                 lambda: self.screen_game_toggle(p, not bool((lib_get(p) or {}).get("screen_tr"))))
    _sb.setProperty("active", "true" if _scr_on else "false")
    _sb.setToolTip(("تعمل مع هذه اللعبة؛ اضغط لإيقافها.\n" if _scr_on else "") +
                   "يقرأ نص اللعبة من الشاشة ويعرض العربية فوقه — لأي لعبة، حتى التي لا يدعم البرنامج محركها.\n"
                   "تبدأ تلقائياً مع تشغيل اللعبة، و%s يشغّلها ويوقفها من داخل اللعبة." % screen_hotkey_text())
    _vb = button(" فحص التعريب", "pillBtn", lambda: self.verify_ui(p))
    for b_, ic_ in ((_sb, "screen"), (_vb, "shield_check")):
        b_.setIcon(make_icon(ic_, colors.get("accent" if b_ is _sb and _scr_on else "text", "#EBEBEB"), 17))
        b_.setIconSize(QtCore.QSize(17, 17))
        two.addWidget(b_, 1)
    rcol.addLayout(two)

    def hair(lay):
        ln = QtWidgets.QFrame()
        ln.setObjectName("hline")
        ln.setFixedHeight(1)
        lay.addWidget(ln)
    mid = QtWidgets.QWidget()  # تختفي كلها مع خطها إن لم يكن فيها شيء (gp_mid_sync)
    midl = QtWidgets.QVBoxLayout(mid)
    midl.setContentsMargins(0, 0, 0, 0)
    midl.setSpacing(16)
    hair(midl)
    mid.hide()
    rcol.addWidget(mid)
    # ---- ما بقي، والملاحظات بأزرار إصلاحها ----
    left_w = QtWidgets.QWidget()
    lw_ = QtWidgets.QHBoxLayout(left_w)
    lw_.setContentsMargins(0, 0, 0, 0)
    left_lbl = label("بقي %s بلا ترجمة" % ar_texts(max(0, total - done)), "gpState")
    lw_.addWidget(left_lbl, 1)
    lw_.addWidget(button("أكمل التعريب", "goldLink", lambda: self.arabize_btn_click(p)))
    left_w.setVisible(exists and 0 < done < total)
    midl.addWidget(left_w)
    qbox = QtWidgets.QFrame()
    qbox.setObjectName("qualityBox")
    ql = QtWidgets.QVBoxLayout(qbox)
    ql.setContentsMargins(0, 0, 0, 0)
    ql.setSpacing(8)
    midl.addWidget(qbox)
    # ---- التنبيهات فوق العمودين ----
    if e.get("upd_key") and (dl_load().get(e["upd_key"]) or {}).get("status") not in (None, "done", "cancelled"):
        note_card().addWidget(self.game_update_progress_card(p, e))  # التحديث جارٍ: التقدّم في مكان الإشعار نفسه
    elif e.get("new_ver"):
        nl = note_card()
        nv = QtWidgets.QHBoxLayout()
        cur_v = installed_version(e)
        nv.addWidget(label("نسخة جديدة متوفرة: v%s%s" % (e["new_ver"], ("   (عندك v%s)" % cur_v) if cur_v else ""),
                           "cardTitle", True), 1)
        can_upd = bool(game_update_source(e)) and exists
        if can_upd:
            ub = button("تحديث", "accentPill", lambda: self.game_update_start(p))
            ub.setAccessibleName("gameUpdateBtn")
            nv.addWidget(ub)
        nv.addWidget(button("فتح صفحة اللعبة", "pillBtn" if can_upd else "accentPill",
                            lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(e.get("page_url") or ""))))
        nv.addWidget(button("✕", "pillBtn", lambda: (lib_set(p, new_ver=None, ver_dismiss=e.get("new_ver")),
                                                     self.refresh_library(), self.open_game(p)), "تجاهل هذه النسخة"))
        nl.addLayout(nv)
        nl.addWidget(label("التحديث يُثبَّت بجانب نسختك، وتنتقل إليه ترجماتك وحفظك، ولا يُترجم إلا الجديد."
                           if can_upd else
                           "بعد ما تنزّلها: أضف مجلدها الجديد، وتنتقل له ترجمات هذه النسخة تلقائياً فلا يُترجم إلا الجديد.",
                           "muted", True))
    _arcs = game_dir_archives(p) if exists and e.get("engine") in (None, "", "custom") else []
    if _arcs:  # مجلد اللعبة فيه ملف مضغوط فقط (تقرير Futa Concoction)
        note_card().addWidget(self.game_unpack_card(p, _arcs[0]))
    # ---- المكتبة المشتركة: تعريب جاهز (تنبيه) / المطبّق وتقييمه (مع الإعدادات) ----
    try:
        self.shared_section(p, e, mainc if (e.get("shared_pack") or {}).get("id") else notes, exists)
    except Exception as ex:  # noqa
        print("shared_section:", ex)
    # ---- تقدّم التعريب الجاري لهذه اللعبة (نفس عدّاد المكتبة، يتحدث لحظياً) ----
    jb = QtWidgets.QFrame()
    jl = QtWidgets.QVBoxLayout(jb)
    jl.setContentsMargins(0, 0, 0, 0)
    jl.setSpacing(6)
    jrow = QtWidgets.QHBoxLayout()
    jstage = label("", "gpState")
    jrow.addWidget(jstage, 1)
    jrow.addWidget(button("إيقاف", "goldLink", self.cancel))
    jl.addLayout(jrow)
    jstatus = label("", "muted", True)
    jl.addWidget(jstatus)
    jb.hide()
    midl.addWidget(jb)
    # ---- التفاصيل ----
    hair(rcol)
    live = e.get("engine") in ("unity", "renpy")
    prov = PROVIDER_SPECS.get(e.get("tr_provider") or cfg.get("provider", "google"), {}).get("name", "")
    dg = QtWidgets.QGridLayout()
    dg.setHorizontalSpacing(20)
    dg.setVerticalSpacing(8)
    dg.setColumnStretch(1, 1)
    pt_, ago_ = fmt_playtime(e.get("playtime")), fmt_ago(e.get("last_played"))
    font_lbl = label("", "gpVal", True)
    for r_, (k_, v_) in enumerate((("الخدمة", label(prov, "gpVal", True)), ("الخط", font_lbl),
                                   ("وقت اللعب", label("%s، آخرها %s" % (pt_, ago_) if pt_ and ago_ else
                                                       pt_ or "لم تُلعب بعد", "gpVal", True)))):
        kl_ = label(k_, "gpKey")
        dg.addWidget(kl_, r_, 0, Qt.AlignmentFlag.AlignTop)
        v_.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
        dg.addWidget(v_, r_, 1)
        if v_ is font_lbl:  # يُعرف بعد فحص التعريب (quality_render)
            kl_.hide()
            v_.hide()
            font_row = (kl_, v_)
        elif k_ == "الخدمة" and live:
            v_.setToolTip("الترجمة الحية تعمل أثناء اللعب: أي نص جديد يُترجم ويُحفظ تلقائياً.")
    rcol.addLayout(dg)
    more = button(" خيارات أخرى: إزالة التعريب، فتح مجلد اللعبة، إرسال تقرير", "quiet", None)
    more.setAccessibleName("gameMoreBtn")
    more.setIcon(make_icon("dots", "#A6A6A6", 18))
    more.clicked.connect(lambda *_: self.build_game_menu(p, lib_get(p) or e).popup(
        more.mapToGlobal(QtCore.QPoint(0, more.height() + 4))))
    rcol.addWidget(more, 0, Qt.AlignmentFlag.AlignLeft)
    rcol.addStretch(1)
    self.gp = dict(root=p, big=big, pct=pct, bar=pb, box=jb, stage=jstage, status=jstatus, left=left_w, mid=mid,
                   total=total, done=done, abtn=abtn, qbox=ql, font=font_row, orig=_orig, updated=False)
    if exists and tone != "plain" and not _orig:
        self.quality_start(p, e)

    # ---- «في اللعبة الآن / النص الأصلي» ----
    if exists and done:
        lcol.addSpacing(10)
        lcol.addWidget(self.game_sample_card(p, done))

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
        dd, d_sw = self.desc_translated(media["desc"], p)
        dh.addWidget(d_sw)
        dl.addLayout(dh)
        dl.addWidget(dd)
        mainc.addWidget(dc)

    # ---- التشغيل ----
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
        if how.get("kind") == "win":
            rcl.addWidget(button("⚙ خصائص التشغيل: الرسوميات والأداء…", "link", lambda: self.open_launch_panel(p)))
        rcl.addWidget(button("📂 اختيار تطبيق آخر لتشغيلها...", "link", lambda: (self.choose_runner(p, False), self.open_game(p))))
        if not WINE_HIDDEN:
            rcl.addWidget(button("🍷 تثبيت / إصلاح Wine", "link", self.wine_doctor_ui))
        mainc.addWidget(rc)
    # ---- معلومات اللعبة بصفوف مفصولة بخطوط ----
    side = QtWidgets.QVBoxLayout()
    side.setSpacing(18)
    ip = QtWidgets.QFrame()
    ip.setObjectName("infoPanel")
    ip.setFixedWidth(310)
    ipl = QtWidgets.QVBoxLayout(ip)
    ipl.setContentsMargins(22, 18, 22, 10)
    ipl.setSpacing(0)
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
             ("آخر لعب", fmt_ago(e.get("last_played")) or "—")]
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
                    ("إضافة إلى مكتبة Steam", lambda: self.add_to_steam(p)),
                    ("إنشاء تقرير مشكلة", lambda: self.report_ui(p)),
                    ("🗑 إلغاء التثبيت…", lambda: self.uninstall_ui(p))):
        acl.addWidget(button(txt, "flat", cb))
    side.addWidget(acts)
    side.addStretch(1)
    mainc.addStretch(1)
    cols = QtWidgets.QHBoxLayout()
    cols.addWidget(right_w, 0, Qt.AlignmentFlag.AlignTop)
    lcol.addStretch(1)
    cols.addLayout(lcol, 1)
    v.addLayout(cols)
    # ---- إعدادات هذه اللعبة: مطوية حتى تحتاجها (يُحفظ اختيارك) ----
    set_w = QtWidgets.QWidget()
    set_l = QtWidgets.QHBoxLayout(set_w)
    set_l.setContentsMargins(0, 0, 0, 0)
    set_l.setSpacing(18)
    set_l.addLayout(mainc, 1)
    set_l.addLayout(side)
    set_b = button("", "quiet", None)
    set_b.setAccessibleName("gameSettingsBtn")
    set_b.setIcon(make_icon("settings", "#A6A6A6", 18))

    def _set_open(on, save=True):
        set_w.setVisible(on)
        set_b.setText(" إخفاء إعدادات اللعبة" if on else " إعدادات اللعبة: التشغيل، الباتشات، الأسماء، الصور والروابط")
        if save:
            cfg["game_settings_open"] = on
            save_cfg(cfg)
    set_b.clicked.connect(lambda *_: _set_open(set_w.isHidden()))
    _set_open(bool(cfg.get("game_settings_open")), save=False)
    v.addWidget(set_b, 0, Qt.AlignmentFlag.AlignLeft)
    v.addWidget(set_w)
    v.addStretch(1)

    def _fit(w):  # العمود الأيمن 400 كما في التصميم، ويضيق مع النافذة الصغيرة
        m = 48 if w >= 900 else 28
        v.setContentsMargins(m, 28, m, 40)
        right_w.setFixedWidth((460 if BIGMODE["on"] else 400) if w >= 1080 else 340 if w >= 880 else 300)
        cols.setSpacing(48 if w >= 1080 else 32 if w >= 880 else 22)
        n = len(nm_) * (1 if w >= 1080 else 1.25 if w >= 880 else 1.6)  # الاسم الطويل أو العمود الضيق: خط أصغر
        lg = "2" if n > 44 else "1" if n >= 19 else "0"
        if t.property("long") != lg:
            t.setProperty("long", lg)
            repolish(t)
    self.gp_job_refresh()  # الحالة والنسبة، أو تقدّم التعريب الجاري: قبل ظهور الصفحة، لا بعدها بلحظة
    body.on_width = _fit
    _fit(self.game_scroll.viewport().width())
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
        QtCore.QCoreApplication.sendPostedEvents(self.game_scroll, 0)  # ظهر شريط التمرير: يضيق مكان الصفحة الآن لا لاحقاً
        body.layout().activate()
    except RuntimeError:
        pass
    self.fade_in(body, DS_MOTION["base"], slide=False)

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

