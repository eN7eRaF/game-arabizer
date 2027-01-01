# @arabizer-part indent=8
# ================= أقسام «إعدادات اللعبة» =================
# كل دالة تضيف بطاقاتها إلى قسمها في sec (GAME_SET_SECTIONS). تُبنى مع صفحة اللعبة وتعرضها game_settings_fill.

def game_sections(self, p, e, sec, how, media, info):
    """كل أقسام إعدادات اللعبة بترتيب ظهورها. info: ما حسبته صفحة اللعبة (المحرك ونسخته والمشغّل والصور المخفية)."""
    exists = os.path.exists(p)
    self.game_sec_file(p, e, sec, how)
    if exists:
        self.game_sec_steam(p, e, sec)
        self.game_sec_store(p, e, sec)
        self.game_sec_patches(p, e, sec)
        self.game_sec_text(p, e, sec)
    self.game_sec_names(p, e, sec)
    if os.name != "nt" and how and how.get("kind") in ("win", "nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love"):
        self.game_sec_runner(p, e, sec, how)
    self.game_sec_info(p, e, sec, how, media, info)

def game_sec_file(self, p, e, sec, how):
    """ملف التشغيل، والتشغيل عبر Steam أو GameHub."""
    tgt = (how or {}).get("exe") or (how or {}).get("target") or ""
    if (how or {}).get("kind") == "steam":
        cur_txt = "عبر Steam (رقم اللعبة %s)" % tgt
    elif (how or {}).get("kind") == "gamehub":
        cur_txt = "عبر GameHub مباشرة (رقم اللعبة %s)" % tgt
    else:
        cur_txt = os.path.relpath(tgt, p) if tgt and str(tgt).startswith(p) else (str(tgt) or "لم يُعثر عليه")
    frows = [self.set_row("ملف التشغيل", ("مختار يدوياً: " if e.get("exe") else "اختيار تلقائي: ") + cur_txt,
                          button("تغيير ملف التشغيل…", "pillBtn", lambda: (self.change_exe(p), self.open_game(p))))]
    if e.get("exe"):
        frows.append(self.set_row("الاختيار التلقائي", "يترك للبرنامج اختيار ملف التشغيل.",
                                  button("العودة للاختيار التلقائي", "pillBtn",
                                         lambda: (lib_set(p, exe=None), self.open_game(p)))))
    if sys.platform == "darwin" and gamehub_appid(p, e):
        ghc = QtWidgets.QCheckBox()
        ghc.setChecked(gamehub_prefers(e, p))
        ghc.toggled.connect(lambda on: (lib_set(p, gh_launch=bool(on), **({} if on else {"native": None, "runner": None})),
                                        self.open_game(p)))
        frows.append(self.set_row("التشغيل عبر GameHub", "بدون علامة: يشغّلها البرنامج بنفسه.", ghc))
    elif e.get("appid"):
        stc = QtWidgets.QCheckBox()
        stc.setChecked(e.get("launch") != "direct")
        stc.toggled.connect(lambda on: (lib_set(p, launch="steam" if on else "direct"), self.open_game(p)))
        frows.append(self.set_row("التشغيل عبر Steam", "للألعاب التي تتحقق من حسابك.", stc))
    fc = self.set_group("ملف التشغيل", frows)
    sec["run"].append(fc)

def game_sec_steam(self, p, e, sec):
    """لعبة تعمل عبر ستيم لويندوز: اللعب بلا اتصال، وإضافاتها، وفحص ملفاتها."""
    if not (e.get("steamcmd") and e.get("appid") and steamwin_installed()):
        return
    ofc = QtWidgets.QCheckBox()
    ofc.setChecked(bool(e.get("steam_offline")))
    ofc.toggled.connect(lambda on: lib_set(p, steam_offline=bool(on) or None))
    rows = [self.set_row(
        "اللعب بلا اتصال", "يشغّل Steam بوضعه بلا اتصال مع هذه اللعبة: لا تظهر لأصدقائك، ولا يُرفع حفظك إلى السحابة حتى "
        "تشغّلها متصلاً. تحتاج أن تكون شغّلتها مرة والإنترنت متصل. وحين ينقطع الإنترنت يفعل البرنامج هذا وحده.", ofc)]
    if steam_verify_kind(e, p) == "win":
        rows += [self.set_row("إضافات اللعبة", "ما تملكه من إضافاتها، وتختار ما يبقى على جهازك.",
                              button("إدارة الإضافات", "pillBtn", lambda: self.addons_show(p))),
                 self.set_row("ملفات اللعبة", "يفحصها Steam وينزّل التالف والناقص منها فقط.",
                              button("تحقق وأصلح…", "pillBtn", lambda: self.steam_verify_ui(p)))]
    sec["run"].append(self.set_group("Steam", rows))

def game_sec_patches(self, p, e, sec):
    """الباتشات المركّبة، وما مسحه منها تحديث اللعبة أو إعادة تنزيلها، وما أُزيل وبقيت نسخته."""
    pats = patches_state(p)
    tried = self.__dict__.setdefault("_bf_tried", set())
    nocopy = [x["id"] for x in pats if x["state"] == "on" and not x["copy"] and x["id"] not in tried]
    tried.update(nocopy)
    if nocopy:  # باتشات رُكّبت قبل النسخ المحفوظة: تُحفظ نسختها في الخلفية
        def _bf():
            for m in patch_list(p):
                try:
                    if m["id"] in nocopy and not m.get("exe"):
                        patch_backfill_copy(p, m)
                except Exception as ex:  # noqa
                    print("patch backfill:", ex)
        threading.Thread(target=_bf, daemon=True).start()
    prows = [self.patch_row(p, x) for x in pats]
    if not prows:
        prows.append(self.set_row("لا باتشات مركّبة", "لعبة ناقصة محتوى؟ ركّب الباتش من هنا أو اسحب ملفه (zip) أو مجلده "
                                  "المفكوك وأفلته على هذه الصفحة. تقدر تزيله متى أردت وترجع اللعبة كما كانت.", None))
    sec["run"].append(self.set_group("الباتشات", prows,
                                     button("تركيب باتش…", "pillBtn", lambda: self.install_patch_ui(p))))
    on = [m for m in patch_list(p) if any(x["id"] == m["id"] and x["state"] == "on" for x in pats)]
    if on:
        self.patch_autofix(p, on, e.get("engine"))


def patch_row(self, p, x):
    """سطر باتش: مصدره وتاريخه وحاله، وزر ما يُفعل به."""
    when = time.strftime("%Y-%m-%d", time.localtime(x["time"]))
    src = x["src"] or {}
    site = src.get("name") or ("ملف من جهازك" if src.get("site") == "file" else STORE_NAMES.get(src.get("site")))
    what = {"on": "مركّب", "part": "مسح تحديث اللعبة بعض ملفاته", "gone": "مسحه تحديث اللعبة أو إعادة تنزيلها",
            "off": "أزلته، ونسخته محفوظة"}[x["state"]]
    what = {"stale": "مركّب، وحُدّثت اللعبة بعده فقد لا يناسب إصدارها الجديد", "unfit": "مركّب، ولا يناسب نسختك"}.get(x.get("why"), what)
    bits = [what, "%s %s" % ("بتاريخ", when)] + (["من \u2068%s\u2069" % site if src.get("site") != "file" else site] if site else [])
    ctl, m = [], x["copy"]
    if m and x["state"] != "on":
        ctl.append(button("أعد تركيبه", "accentPill" if x["state"] != "off" else "pillBtn",
                          lambda: self.install_patch_ui(p, os.path.join(patch_copy_dir(p), m["zip"]), saved=m)))
    elif x["state"] in ("part", "gone"):
        bits.append("لا نسخة محفوظة منه لكبر حجمه، فيُنزَّل من جديد")
        if (src.get("url") or "").startswith("https://"):
            ctl.append(button("فتح صفحته", "pillBtn", lambda: self.open_url(src["url"])))
    elif x.get("why") in ("stale", "unfit") and (src.get("url") or "").startswith("https://"):
        ctl.append(button("فتح صفحته", "pillBtn", lambda: self.open_url(src["url"])))
    if x["undo"]:
        ctl.append(button("إزالة", "dangerPill", lambda: self.remove_patch_ui(p, x["id"], x["name"])))
    elif x["state"] == "on" and x["files"]:
        bits.append("شُغّل بلا نسخة احتياطية، فلا يُزال إلا بإعادة تثبيت اللعبة")
    elif m and x["state"] != "on":
        ctl.append(button("حذف النسخة", "pillBtn", lambda: self.patch_copy_forget(p, m)))
    r = self.set_row("\u2068%s\u2069" % x["name"], " · ".join(bits), self.set_ctl(*ctl) if ctl else None)
    r.key = x["id"]
    return r

def game_sec_text(self, p, e, sec):
    """عرض العربي داخل اللعبة: الطريقة وطول السطر."""
    if e.get("engine") not in ("renpy", "unity"):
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
        wsp = QtWidgets.QSpinBox()
        wsp.setRange(0, 200)
        auto_w = AUTO_WRAP.get(e.get("engine"), 0)
        wsp.setSpecialValueText("تلقائي (%s)" % (("%d حرف" % auto_w) if auto_w else "بدون تقسيم"))
        wsp.setValue(max(0, int(e.get("wrap") or 0)))
        wsp.setToolTip("تلقائي، أو عدد الأحرف في السطر. يقسّم الجمل العربية الطويلة حتى لا تخرج عن نافذة الحوار.\n"
                       "لإيقاف التقسيم ضع رقماً كبيراً مثل 200.")
        sec["ar"].append(self.set_group("عرض العربي داخل اللعبة", [
            self.set_row("طريقة العرض", "إن ظهر النص معكوساً أو بحروف مفككة، جرّب طريقة أخرى. يُعاد تطبيق الترجمة المحفوظة "
                         "دون ترجمة جديدة.", mcb),
            self.set_row("طول السطر في نافذة الحوار", "تلقائي، أو عدد الأحرف في السطر. يقسّم الجمل الطويلة حتى لا تخرج عن "
                         "النافذة. لإيقاف التقسيم ضع رقماً كبيراً مثل 200.",
                         self.set_ctl(wsp, button("تطبيق", "pillBtn",
                                                  lambda wsp=wsp: (lib_set(p, wrap=wsp.value()), self.start_job(p)))))]))
    if e.get("engine") == "unity":
        usp = QtWidgets.QSpinBox()
        usp.setRange(0, 200)
        usp.setSpecialValueText("بدون تقسيم (حسب أسطر النص الأصلي)")
        usp.setValue(max(0, int(e.get("wrap") or 0)))

        def _uw(usp=usp, p=p):
            lib_set(p, wrap=usp.value())
            n_ = unity_clean_autotr(p, usp.value())
            self.toast("طول السطر: " + (("%d حرف" % usp.value()) if usp.value() >= 12 else "بدون تقسيم"),
                       "أُعيد تقسيم %d ترجمة. أعد تشغيل اللعبة لترى التغيير." % n_, "ok", (), 6000)
        sec["ar"].append(self.set_group("طول السطر", [
            self.set_row("عدد الأحرف في السطر", "إذا خرج النص العربي عن نافذة الحوار حدّده (جرّب 50 إلى 60). يُطبَّق على "
                         "الترجمات المحفوظة وعلى الجديدة أثناء اللعب.", self.set_ctl(usp, button("تطبيق", "pillBtn", _uw)))]))

def game_sec_runner(self, p, e, sec, how):
    """المشغّل، وخصائص الرسوميات والأداء لألعاب ويندوز."""
    native_ok = bool(rpgm_app_dir(p) or renpy_native_plan(p) or nw_native_plan(p, unpack=False)
                     or (sys.platform == "darwin" and (is_rgss_folder(p) or love_native_plan(p))))
    found = detect_runners()
    cur_native = how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love")
    cur = e.get("runner") or ""
    opts = []
    if native_ok:
        opts.append(("native", "أصلي بدون Wine (موصى به)", True))
    for k, nm in WIN_RUNNERS[1:]:
        if k == "custom":
            app_ = e.get("runner_app") or cfg.get("win_runner_app")
            if app_:
                opts.append((k, "تطبيق آخر: " + os.path.basename(app_.rstrip("/")), True))
            continue
        opts.append((k, nm + ("" if k in found else " (غير مثبت)"), k in found))
    rcb = QtWidgets.QComboBox()  # طريقة التشغيل: قائمة واحدة، وغير المثبت معطّل فيها
    for k, nm, ok in opts:
        rcb.addItem(nm, k)
        rcb.model().item(rcb.count() - 1).setEnabled(ok)
    now_ = "native" if cur_native else (cur or cfg.get("win_runner", ""))
    if rcb.findData(now_) < 0:  # مشغّل البرنامج المدمج أو لم يُحدَّد بعد: يظهر كما هو، لا أول خيار في القائمة
        rcb.insertItem(0, "مشغّل البرنامج المدمج" if now_ == "builtin" else "تلقائي: يختاره البرنامج عند التشغيل", now_)
    rcb.setCurrentIndex(rcb.findData(now_))
    rcb.activated.connect(lambda *_: rcb.currentData() != now_ and self.set_game_runner(p, rcb.currentData()))
    rrows = [self.set_row("طريقة التشغيل", "الأصلي بدون Wine هو الأسرع والأكثر استقراراً حين يتوفر.", rcb)]
    if any(k == "proton" and ok for k, _nm, ok in opts):  # نسخة Proton لهذه اللعبة
        pcb = self.proton_combo(e.get("proton") or cfg.get("win_proton"))
        pcb.setEnabled(rcb.currentData() == "proton")
        pcb.activated.connect(lambda *_, cb=pcb: (lib_set(p, proton=cb.currentData()),
                                                  self.set_game_runner(p, "proton")))
        rrows.append(self.set_row("نسخة Proton", "تُستعمل حين تكون طريقة التشغيل Proton.", pcb))
    rrows.append(self.set_row("تطبيق آخر", "شغّلها بتطبيق تختاره من جهازك.",
                              button("اختيار تطبيق…", "pillBtn", lambda: (self.choose_runner(p, False), self.open_game(p)))))
    if not WINE_HIDDEN:
        rrows.append(self.set_row("Wine", "تثبيته أو إصلاحه إن تعطّل.", button("تثبيت / إصلاح Wine", "pillBtn", self.wine_doctor_ui)))
    sec["run"].insert(0, self.set_group("المشغّل", rrows))
    if how.get("kind") == "win":  # خصائص التشغيل: صفوف في قسمي «الرسوميات» و«الأداء»
        try:
            lr = self.launch_rows(p)
            sec["gfx"] += lr["gfx"]
            sec["perf"] += lr["perf"]
        except Exception as ex:  # noqa — خطأ في القسم لا يمنع فتح صفحة اللعبة
            print("launch rows:", ex)

def game_sec_info(self, p, e, sec, how, media, info):
    """معلومات اللعبة وصفحتها، والأفعال (الغلاف، المجلد، التقرير، إلغاء التثبيت)."""
    eng, ver, rl, n_hidden = info["eng"], info["ver"], info["rl"], info["n_hidden"]
    srcs = []
    if media and media.get("source"):
        srcs.append(media["source"])
    elif e.get("appid"):
        srcs.append("Steam")
    elif "itch" in p.lower():
        srcs.append("itch.io")
    elif "gog" in p.lower():
        srcs.append("GOG")
    kind_txt = {"steam": "عبر Steam", "nwjs": "أصلي بدون Wine", "easyrpg": "EasyRPG Player (بالعربية)", "renpy_sdk": "أصلي بدون Wine", "mkxpz": "أصلي بدون Wine (mkxp-z)", "qspider": "أصلي بدون Wine (qSpider)", "qnav": "أصلي بدون Wine (Quest Navigator)",
                "app": "تطبيق macOS", "sh": "أصلي", "bin": "أصلي", "exe": "مباشر", "open": "مشغّل QSP"}
    launch_txt = kind_txt.get((how or {}).get("kind"), "") or ("عبر " + rl if rl else "—")
    rows = []
    if media:
        rows += [("المطوّر", media.get("dev")), ("الناشر", media.get("pub")), ("تاريخ الإصدار", media.get("date")),
                 ("النوع", genres_ar(media.get("genres")))]
    rows += [("المحرك", eng + ((" " + ver) if ver else "")), ("التشغيل", launch_txt),
             ("آخر لعب", fmt_ago(e.get("last_played")) or "—")]
    rows = [(k_, v_) for k_, v_ in rows if v_]
    if srcs:
        rows.insert(0, ("المتجر", srcs[0]))
    irows = []
    for k_, v_ in rows:
        if k_ == "المتجر":
            vv = brand_chip(v_)
        else:
            vv = label(v_, "infoVal")
            vv.setWordWrap(len(v_) > 30)
            vv.setMaximumWidth(320)
        irows.append(self.set_row(k_, "", vv))
    link_ed = QtWidgets.QLineEdit(e.get("page_url") or (media or {}).get("page") or "")
    link_ed.setPlaceholderText("https://...")
    link_ed.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    link_ed.setFixedWidth(260)
    lrows = [self.set_row("رابط صفحة اللعبة", "الصق رابطها من F95zone أو Steam أو itch.io أو GOG أو أي موقع (أو رابط قائمة F95 "
                          "فأبحث فيها باسم اللعبة)، فأجلب منه الصور والمقاطع والمعلومات.",
                          self.set_ctl(link_ed, button("استيراد", "accentPill",
                                                       lambda: self.import_page_url(p, link_ed.text()))))]
    if e.get("page_url"):
        lrows.append(self.set_row("إلغاء الرابط", "يرجع لما يجده البرنامج وحده.",
                                  button("إلغاء الرابط", "pillBtn", lambda: self.import_page_url(p, ""))))
    if media and media.get("title") and media["title"].strip() != e.get("name", "").strip():
        lrows.append(self.set_row("اسم اللعبة في صفحتها", media["title"][:60],
                                  button("اعتماد الاسم", "pillBtn",
                                         lambda t=media["title"].strip(): (lib_set(p, name=t), self.refresh_library()))))
    arows = []
    if media and media.get("page"):
        arows.append(("صفحة اللعبة على " + media.get("source", "المتجر"), "تفتح في المتصفح.", "افتح", "pillBtn",
                      lambda u=media["page"]: QtGui.QDesktopServices.openUrl(QtCore.QUrl(u))))
    arows.append(("صور المعرض", "أضف صوراً من جهازك إلى معرض اللعبة.", "إضافة صور…", "pillBtn", lambda: self.media_add(p)))
    if n_hidden:
        arows.append(("الصور المحذوفة", "%d صورة أخفيتها من المعرض." % n_hidden, "إظهارها", "pillBtn",
                      lambda: self.media_unhide(p)))
    arows += [("صور من SteamGridDB", "غلاف وصور جاهزة للعبة.", "اختيار…", "pillBtn", lambda: self.pick_cover_sgdb(p)),
              ("الغلاف", "صورة من جهازك.", "تغيير الغلاف…", "pillBtn", lambda: self.change_cover(p)),
              ("اسم اللعبة", "كما يظهر في مكتبتك.", "إعادة التسمية…", "pillBtn",
               lambda: (self.rename_game(p), self.open_game(p))),
              ("مجلد اللعبة", "يفتحه في مدير الملفات.", "فتح المجلد", "pillBtn", lambda: self.open_folder(p)),
              ("مكتبة Steam", "تظهر اللعبة في Steam وتُشغَّل منه.", "إضافة إلى Steam", "pillBtn", lambda: self.add_to_steam(p)),
              ("الإبلاغ عن مشكلة", "ملف فيه ما يلزم لمعرفة سبب المشكلة.", "إرسال تقرير", "pillBtn", lambda: self.report_ui(p)),
              ("إلغاء التثبيت", "يحذف اللعبة من جهازك بعد تأكيدك.", "إلغاء التثبيت…", "dangerPill", lambda: self.uninstall_ui(p))]
    sec["adv"] += [self.set_group("معلومات اللعبة", irows), self.set_group("صفحة اللعبة", lrows),
                   self.set_group("أفعال", [self.set_row(t_, d_, button(b_, s_, cb)) for t_, d_, b_, s_, cb in arows])]
