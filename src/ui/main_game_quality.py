# @arabizer-part indent=8
# ================= صفحة اللعبة: زر التعريب بحالاته + بطاقة جودة التعريب (جولة GameHub) =================
def arabize_btn_click(self, p):
    """أثناء التعريب أو الانتظار يفتح «العمليات» (إيقاف / ترتيب)، وإلا يبدأ التعريب أو يكمله."""
    ab = (getattr(self, "gp", None) or {}).get("abtn")
    if getattr(ab, "state", "") in ("running", "queued"):
        self.open_ops()
        return
    arcs = game_dir_archives(p) if (lib_get(p) or {}).get("engine") in (None, "", "custom") else []
    if arcs:  # اللعبة ما زالت ملفاً مضغوطاً: نفكها ثم نعرّبها مباشرة، بلا خطوة إضافية من اللاعب
        self.game_unpack_ui(p, arcs[0], then_arabize=True)
        return
    self.start_job(p)


def gp_abtn_refresh(self, g, mine):
    ab = g.get("abtn")
    if ab is None:
        return
    root = os.path.abspath(g["root"])
    queued = [os.path.abspath(x) for x in self.jq]
    e = lib_get(g["root"]) or {}
    st, tone = game_status(e)
    if mine:
        i = getattr(self, "job_stage", 0)
        d, n = getattr(self, "job_prog", (0, 0))
        if n > 0:
            ab.set_state("running", "جارٍ التعريب %d%%" % (d * 100 // n), d / float(n),
                         "اضغط لعرض التقدم أو إيقافه")
        else:
            ab.set_state("running", STAGES[min(i, len(STAGES) - 1)] + "…", -1, "اضغط لعرض التقدم أو إيقافه")
    elif root in queued:
        ab.set_state("queued", "في الانتظار (%d)" % (queued.index(root) + 1), None, "اضغط لترتيب قائمة الانتظار")
    elif tone in ("plain", "bad"):
        ab.set_state("plain", "أضف للانتظار" if self.busy else "عرّب الآن")
    elif g.get("updated"):
        ab.set_state("update", "تحديث التعريب", None, "ملفات اللعبة تغيّرت بعد آخر تعريب (تحديث من المنصة)")
    elif tone == "warn":
        ab.set_state("partial", "أكمل التعريب (%s)" % st)
    else:
        ab.set_state("done", "عرّب من جديد")
    # «أكمل التعريب» بجانب عدد ما بقي: لا نكرره في زر آخر
    # وأثناء التعريب: النسبة والخط و«إيقاف» في الصفحة نفسها
    ab.setVisible(ab.state not in ("done", "running") and not (ab.state == "partial" and not g["left"].isHidden()))


def gp_mid_sync(self, g):
    g["mid"].setVisible(bool(not g["left"].isHidden() or g["qbox"].count() or not g["box"].isHidden()))


def quality_start(self, p, e):
    """يفحص التعريب في الخلفية (بلا تشغيل اللعبة) ويعرض كل ملاحظة بزر يصلحها، ويكشف إن تحدّثت اللعبة."""
    def job():
        items, upd = [], None
        try:
            items = verify_game(p)
        except Exception as ex:  # noqa
            items = [("warn", "تعذر الفحص: %s" % ex)]
        try:
            upd = game_update_check(p)
            if upd is None:
                r_ = os.path.abspath(detect_game(p).get("root") or p)
                if r_ != os.path.abspath(p):
                    upd = game_update_check(r_)
        except Exception:  # noqa
            upd = None
        self.bridge.ui.emit(lambda: self.quality_render(p, e, items, upd))
    threading.Thread(target=job, daemon=True).start()


def quality_fix(self, p, msg):
    """زر الإصلاح المناسب لكل ملاحظة: (النص، الدالة) أو None."""
    if "لم يُترجم" in msg:
        return "أكمل التعريب", lambda: self.start_job(p)
    if "رموز" in msg:
        return "مراجعة", lambda: self.open_editor(p)
    if "موقوف مؤقتاً" in msg:
        return "إعادة التفعيل", lambda: (self.toggle_renpy_script(p, True), self.open_game(p))
    if "انتهى بخطأ" in msg:
        return "إرسال تقرير", lambda: self.report_ui(p)
    if msg.startswith("توقف التحسين"):
        return "أكمل", lambda: self.refine_continue(p)
    if "ترجمة سريعة" in msg:
        return None
    return "إصلاح", lambda: self.start_job(p)


def quality_row_fill(self, f, tone, text, btns):
    """محتوى ملاحظة: الأيقونة والنص، وأزرارها تحته (العمود ضيق فلا تُعصر بجانب النص)."""
    fv = QtWidgets.QVBoxLayout(f)
    fv.setContentsMargins(14, 12, 14, 12)
    fv.setSpacing(10)
    hl = QtWidgets.QHBoxLayout()
    hl.setSpacing(10)
    ic = QtWidgets.QLabel()
    col = {"ai": "accent", "bad": "bad"}.get(tone, "warn")
    ic.setPixmap(make_icon("sparkle" if tone == "ai" else "info", colors.get(col, "#F2C94C"), 18).pixmap(18, 18))
    hl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
    hl.addWidget(label(text, "qText", True), 1)
    fv.addLayout(hl)
    if btns:
        br = FlowLayout(None, 8)  # تلتف لسطر ثانٍ في النافذة الضيقة بدل أن تُقص
        for b in btns:
            br.addWidget(b)
        fv.addLayout(br)


def quality_ai_row(self, p, e, ql):
    prov = provider_spec(e.get("tr_provider") or cfg.get("provider") or "google")["name"]
    f = QtWidgets.QFrame()
    f.setObjectName("qRow")
    f.setProperty("tone", "ai")
    f.setProperty("aiHint", True)
    self.quality_row_fill(f, "ai", "الترجمة الحالية آلية (%s): تترجم كل جملة وحدها فتخطئ أحياناً في المتكلم والمذكر "
                          "والمؤنث. الذكاء الاصطناعي يترجم المشهد كاملاً فتطلع الحوارات طبيعية." % prov, (
                              button("حسّن الترجمة", "pillBtn", lambda: self.ai_refine_ask(p)),
                              button("عبر محادثة", "pillBtn", lambda: self.chat_refine_open(p),
                                     "بلا مفتاح: تلصق النص في محادثة مثل DeepSeek وتنسخ ردها"),
                              button("✕", "pillBtn", lambda: (lib_set(p, refine_hint_off=True), f.hide()),
                                     "إخفاء هذا الاقتراح")))
    ql.addWidget(f)
    return f


def quality_render(self, p, e, items, upd):
    g = getattr(self, "gp", None)
    if not g or g.get("root") != p:
        return
    try:
        ql = g["qbox"]
        while ql.count():
            it = ql.takeAt(0)
            if it is not None and it.widget() is not None:
                it.widget().deleteLater()
        rows = []
        total = e.get("total") or 0  # «بقي … بلا ترجمة» له سطره في الصفحة (gp["left"])
        font = next((m_ for st_, m_ in items if m_.startswith("الخط العربي")), None)
        if font:
            for w_ in g["font"]:
                w_.show()
            g["font"][1].setText(font[len("الخط العربي"):].split(":")[0].strip())
        if upd and not upd.get("fresh"):
            g["updated"] = True
            rows.append(("warn", "تحدّثت اللعبة بعد آخر تعريب (%d ملف تغيّر): أعد التعريب ليشمل الجديد"
                         % max(1, len(upd.get("files") or []))))
        for st, msg in items:
            if st != "ok" and not ("لم يُترجم" in msg and total):
                rows.append((st, msg))
        en = lib_get(p) or e
        hint = (machine_translated(en, cfg) and not en.get("refine_hint_off") and p != self.refine_root
                and p not in self.refine_queue and not drafts_load(p))
        if hint:  # الترجمة آلية (Google): أهم تحسين ممكن، فيظهر أولاً بزر واحد
            self.quality_ai_row(p, en, ql)
        if not rows and not hint and g["left"].isHidden():
            ok_ = QtWidgets.QLabel()
            ok_.setObjectName("qOk")
            ok_.setText("✔  التعريب سليم: لا توجد ملاحظات")
            ql.addWidget(ok_)
        for st, msg in rows[:6]:
            f = QtWidgets.QFrame()
            f.setObjectName("qRow")
            f.setProperty("tone", st)
            fx = self.quality_fix(p, msg)
            self.quality_row_fill(f, st, msg, (button(fx[0], "pillBtn", fx[1]),) if fx else ())
            ql.addWidget(f)
        self.gp_job_refresh()
    except RuntimeError:
        pass
