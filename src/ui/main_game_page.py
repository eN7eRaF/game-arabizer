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
    b.setIcon(make_icon("back", colors["muted"], 16))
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
        if not mem:  # لعبة تُعرَّب أثناء اللعب: نصوصها ما جمعته الإضافة
            try:
                mem = ue_live_memory(p)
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
    """صفحة اللعبة تُبنى كاملة أو لا تتغير: خطأ في منتصف البناء (مثل «Too many open files» عند قراءة مجلد اللعبة) كان
    يترك القطع المبنية («العب»، بطاقة الملاحظات) نوافذ طافية فوق البرنامج، ونصف حالة الصفحة الجديدة في الذاكرة."""
    if (lib_get(p) or {}).get("dl_fresh"):  # رآها: زر «عرّب الآن» على بطاقتها أدّى دوره
        lib_set(p, dl_fresh=False)
        self.refresh_library()
    app_ = QtWidgets.QApplication.instance()
    tops0 = set(app_.topLevelWidgets())
    state0 = dict(self.__dict__)
    try:
        return self.open_game_build(p)
    except Exception:
        for x in app_.topLevelWidgets():
            if x not in tops0:
                x.hide()
                x.deleteLater()
        nb = self.__dict__.get("game_body")
        if nb is not None and nb is not state0.get("game_body") and nb.parent() is None:
            nb.deleteLater()
        self.__dict__.clear()
        self.__dict__.update(state0)  # الصفحة السابقة تبقى كما هي وتعمل
        raise  # يصل لمعالج الأخطاء: يُسجَّل ويُبلَّغ

def open_game_build(self, p):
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
    B = {}  # قطع الصفحة: تُبنى هنا مرة واحدة، وترتّبها game_layout حسب الشكل المختار في الإعدادات
    _parts = lib_group_members(e) if e.get("group") else []
    nm_ = (e.get("group_name") or e.get("name", "")) if len(_parts) > 1 else e.get("name", "")
    src_ = game_source_name(e)
    who_ = " ".join(x for x in (genre_ar((media or {}).get("genres")),
                                ("من " + media["dev"]) if media and media.get("dev") else "") if x)
    sub_ = "، ".join(x for x in (who_,
                                 ("محرك " + eng) if eng else "",
                                 "على جهازك" if src_ == "جهازي" else "عبر " + src_) if x)
    t, B["head"] = self.game_head(nm_, sub_)
    _cov = find_cover(e, allow_net=False)
    if _cov and os.path.isfile(_cov):  # غلاف صغير بجانب الاسم (الشكل المدمج)
        B["cover"] = self.game_cover(_cov, nm_)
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
        B["parts"] = tr
    total, done = e.get("total") or 0, e.get("done") or 0
    self.big_play = None
    if BIGMODE["on"]:  # الشاشة الكبيرة: ثلاثة أزرار كبيرة أعلى الصفحة (العب، عرّب، حسّن). قائمة اللعبة من زر «خيارات» و☰ فقط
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
        act.addStretch(1)
        v.addLayout(act)
    if not exists:
        mrow = note_card()
        mrow.addWidget(label("مجلد اللعبة غير موجود في مكانه. إن نقلتها، حدّد مكانها الجديد وينتقل معها "
                             "تعريبها وكل بياناتها.", "muted", True))
        mrow.addWidget(button("حدّد مكانها الجديد…", "accentPill", lambda: self.relocate_game(p)), 0,
                       Qt.AlignmentFlag.AlignLeft)

    # بطاقات الإعدادات تحت التصميم: ملف التشغيل والباتشات والأسماء وغيرها (تُفتح بزر «إعدادات هذه اللعبة»)
    sec = {k: [] for k, _t in GAME_SET_SECTIONS}  # محتوى صفحة «إعدادات اللعبة» بأقسامها (game_settings_fill)
    shared_box = QtWidgets.QWidget()
    shared_l = QtWidgets.QVBoxLayout(shared_box)
    shared_l.setContentsMargins(0, 0, 0, 0)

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
    B["stage"] = stage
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
    B["status"] = pv
    # ---- «بالعربية / بلغتها الأصلية» ثم «العب» ----
    self.game_orig_btn = self.game_ar_btn = None
    if exists and (_orig or orig_mode_available(p)):
        seg = segment([("ar", "بالعربية"), ("orig", "بلغتها الأصلية")], lambda k: self.game_lang_pick(p, k == "orig"))
        self.game_ar_btn, self.game_orig_btn = seg.btns["ar"], seg.btns["orig"]
        (self.game_orig_btn if _orig else self.game_ar_btn).setChecked(True)
        self.game_orig_btn.setToolTip("ترجع ملفات اللعبة الأصلية فوراً، ويبقى التعريب محفوظاً جانباً.")
        self.game_ar_btn.setToolTip("يرجع التعريب كما كان، بلا ترجمة من جديد.")
        B["seg"] = seg
    self.game_play = button("", "playBig", lambda: self.play_or_end(p))
    self.game_play.setParent(body)  # قبل أي إظهار: عنصر بلا أب يصير نافذة مستقلة لحظة setVisible(True)
    self.game_play.setIconSize(QtCore.QSize(20, 20))
    running = p in self.running or bool(getattr(self, "ext_running", {}).get(p))
    launching = p in getattr(self, "launching", ())  # عاد للصفحة وستيم ما زال يشغّل اللعبة
    self.set_play_state(p, "running" if running else "starting" if launching else "idle")
    if exists and not running and not launching:
        self.steam_prewarm(p)
    if exists and (find_launch(e) or {}).get("kind") in ("gamehub", "steam") \
            and p not in getattr(self, "ext_running", {}):
        QtCore.QTimer.singleShot(300, lambda: self.watch_external(p, 40))  # شغّلتها من GameHub نفسه؟
    B["play"] = self.game_play
    self.game_play.setVisible(not BIGMODE["on"])  # الشاشة الكبيرة لها زرها أعلى الصفحة
    abtn = None
    if exists:  # زر التعريب الواحد: يتغير حسب الحالة (gp_abtn_refresh)
        abtn = ArabizeButton(lambda: self.arabize_btn_click(p))
        B["abtn"] = abtn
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
    _vb = None if tone == "plain" or _orig else button(" فحص التعريب", "pillBtn", lambda: self.verify_ui(p))  # لا تعريب يُفحص
    for b_, ic_ in ((_sb, "screen"), (_vb, "shield_check")):
        if b_ is None:
            continue
        b_.setIcon(make_icon(ic_, colors.get("accent" if b_ is _sb and _scr_on else "text", "#EBEBEB"), 17))
        b_.setIconSize(QtCore.QSize(17, 17))
        two.addWidget(b_, 1)
    B["tools"] = two
    gs_b = button(" إعدادات اللعبة", "pillBtn", lambda: self.open_game_settings(),
                  "التعريب، التشغيل، الرسوميات، الأداء، وكل ما يخص هذه اللعبة")
    gs_b.setAccessibleName("gameSettingsBtn")
    gs_b.setIcon(make_icon("settings", colors.get("text", "#EBEBEB"), 17))
    gs_b.setIconSize(QtCore.QSize(17, 17))
    B["settings"] = gs_b

    def hair(lay):
        ln = QtWidgets.QFrame()
        ln.setObjectName("hline")
        ln.setFixedHeight(1)
        lay.addWidget(ln)
    mid = QtWidgets.QWidget(body)  # تختفي كلها مع خطها إن لم يكن فيها شيء (gp_mid_sync)
    midl = QtWidgets.QVBoxLayout(mid)
    midl.setContentsMargins(0, 0, 0, 0)
    midl.setSpacing(16)
    hair(midl)
    mid.hide()
    B["mid"] = mid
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
    if exists:
        self.store_game_note(p, note_card)
    _arcs = game_dir_archives(p) if exists and e.get("engine") in (None, "", "custom") else []
    if _arcs:  # مجلد اللعبة فيه ملف مضغوط فقط (تقرير Futa Concoction)
        note_card().addWidget(self.game_unpack_card(p, _arcs[0]))
    # ---- المكتبة المشتركة: تعريب جاهز (تنبيه) / المطبّق وتقييمه (مع الإعدادات) ----
    try:
        self.shared_section(p, e, shared_l if (e.get("shared_pack") or {}).get("id") else notes, exists)
        if shared_l.count():
            sec["ar"].append(shared_box)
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
    live = e.get("engine") in ("unity", "renpy")
    prov = PROVIDER_SPECS.get(e.get("tr_provider") or cfg.get("provider", "google"), {}).get("name", "")
    pt_, ago_ = fmt_playtime(e.get("playtime")), fmt_ago(e.get("last_played"))
    facts = [(k_, str(x_)) for k_, x_ in (
        ("النوع", genres_ar((media or {}).get("genres"))), ("المطوّر", (media or {}).get("dev")),
        ("الناشر", (media or {}).get("pub")), ("تاريخ الإصدار", (media or {}).get("date")),
        ("المحرك", eng + ((" " + ver) if ver else ""))) if x_]
    cloud_ = steamwin_cloud_state(e["appid"]) if e.get("steamcmd") and e.get("appid") and steamwin_installed() else None
    if cloud_:  # من سجل ستيم لويندوز نفسه
        facts.append(("الحفظ السحابي", "متزامن، %s" % fmt_ago(cloud_)))
    elif exists and self.store_cloud_text(p):
        facts.append(("الحفظ السحابي", self.store_cloud_text(p)))
    elif exists:
        self.store_cloud_probe(p)
    gog_pt = fmt_playtime(self.store_play(p).get("secs"))
    B["details"], rows_ = self.game_facts(facts + [
        ("الخدمة", prov), ("الخط", ""),
        ("وقت اللعب", "%s، آخرها %s" % (pt_, ago_) if pt_ and ago_ else pt_ or ("أقل من دقيقة، %s" % ago_ if ago_ else
                                                                               "لم تُلعب من البرنامج بعد" if gog_pt else "لم تُلعب بعد"))]
        + ([("وقت اللعب في GOG", gog_pt)] if gog_pt else []))
    if gog_pt:
        rows_["وقت اللعب في GOG"][1].setToolTip("ما سجّله GOG في حسابك. اللعب من هذا البرنامج يُحسب في «وقت اللعب» وحده.")
    font_row = rows_["الخط"]  # يُعرف بعد فحص التعريب (quality_render)
    for x_ in font_row:
        x_.hide()
    if live:
        rows_["الخدمة"][1].setToolTip("الترجمة الحية تعمل أثناء اللعب: أي نص جديد يُترجم ويُحفظ تلقائياً.")
    try:
        ach = self.ach_block(e)
        if ach is not None:
            B["ach"], B["ach_title"] = ach, "إنجازات " + self.ach_of(e)[0]
    except Exception as ex:  # noqa — بيانات المنصة المحفوظة لا تمنع فتح الصفحة
        print("achievements:", ex)
    more = button("", "pillIcon", None, "خيارات: إزالة التعريب، فتح مجلد اللعبة، إرسال تقرير")  # بجانب «إعدادات اللعبة»
    more.setAccessibleName("gameMoreBtn")
    more.setIcon(make_icon("dots", colors["text"], 18))
    more.clicked.connect(lambda *_: self.build_game_menu(p, lib_get(p) or e).popup(
        more.mapToGlobal(QtCore.QPoint(0, more.height() + 4))))
    B["more"] = more
    self.gp = dict(root=p, big=big, pct=pct, bar=pb, box=jb, stage=jstage, status=jstatus, left=left_w, mid=mid,
                   total=total, done=done, abtn=abtn, qbox=ql, font=font_row, orig=_orig, updated=False)
    if exists and tone != "plain" and not _orig:
        self.quality_start(p, e)

    # ---- «في اللعبة الآن / النص الأصلي» ----
    if exists and done:
        B["sample"] = self.game_sample_card(p, done)

    # ---- عن اللعبة (وصف Steam) ----
    if media and media.get("desc"):
        B["desc"] = self.game_about(media["desc"], p)  # وصف اللعبة من نظرتها العامة، لا من إعداداتها

    self.game_sections(p, e, sec, how, media, {"eng": eng, "ver": ver, "rl": rl, "n_hidden": n_hidden})
    B["addons"] = self.game_addons(p)
    self._gl_built = self.game_layout_kind()
    _fit = self.game_layout(self._gl_built, B, v, t, nm_)
    v.addStretch(1)
    # من هنا يبدأ التبديل: ما قبله بناء لا يمس الصفحة المعروضة (open_game يرجع عنه إن فشل)، وما بعده يستبدلها
    self.game_settings_fill(p, nm_, sec)  # الإعدادات في صفحتها، بزر «إعدادات اللعبة»
    self.gp_job_refresh()  # الحالة والنسبة، أو تقدّم التعريب الجاري: قبل ظهور الصفحة، لا بعدها بلحظة
    self.game_page_show(body, _fit, lambda: hero or find_wide(e, allow_net=False))

def game_page_show(self, body, fit, glow):
    """يستبدل الصفحة المعروضة بالجديدة بعد اكتمال بنائها."""
    # الصفحة الظاهرة أولاً ثم المحتوى: كان يُرتَّب بعرض صفحة مخفية قديم، ويُرسم لحظةً مقصوصاً ومنزاحاً
    # (العنوان مقطوع وعمود فارغ) قبل أن يُعاد ترتيبه. ولا انزلاق بالموضع: يثبّت الموضع القديم إن تغيّر العرض.
    def show_page():
        if self.pages.currentIndex() not in (4, PAGE_GAME_SETTINGS):  # تغيير من صفحة إعداداتها يبقيك فيها
            self.go(4)
    self.game_body_swap(self.game_scroll, body, fit, glow, show_page)
    self.fade_in(body, DS_MOTION["base"], slide=False)

def game_body_swap(self, scroll, body, fit, glow, before=None):
    """يضع محتوى صفحة لعبة (قبل التنزيل أو بعده) مكان السابق، مرتّباً بعرضه الصحيح ولونه من صورته.
    glow: مسار الصورة أو الصورة نفسها."""
    body.on_width = fit
    old_body = scroll.takeWidget()  # لا نحذف الصفحة القديمة فوراً (قد تكون قائمتها مفتوحة)
    if old_body is not None:
        old_body.hide()
        old_body.deleteLater()
    body.setObjectName("scrollBody")
    # خلفية الصفحة تأخذ لون الغلاف أولاً، ثم تتبع الصورة أو الفيديو المعروض (مثل GameHub)
    try:
        src = glow()
        body.set_tone(image_tone(QtGui.QImage(src) if isinstance(src, str) else src) if src else None)
    except Exception:  # noqa
        pass
    if before is not None:
        before()
    # بعد إظهار الصفحة لا قبله: أول فتح يكون مكانها بمقاسه الابتدائي الصغير. وكل تغيّر بعده يصل بالمرشّح
    fit(scroll.viewport().width())
    scroll.viewport().installEventFilter(body)  # AmbientBody.eventFilter، ويزول مع الصفحة
    scroll.setWidget(body)
    try:
        body.resize(scroll.viewport().width(), max(body.sizeHint().height(), body.height()))
        body.layout().activate()
        QtCore.QCoreApplication.sendPostedEvents(scroll, 0)  # ظهر شريط التمرير: يضيق مكان الصفحة الآن لا لاحقاً
        body.layout().activate()
    except RuntimeError:
        pass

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
    status = label("⏳ جارٍ البحث...", "muted")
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

