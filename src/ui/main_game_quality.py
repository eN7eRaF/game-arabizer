# @arabizer-part indent=8
# ================= صفحة اللعبة: زر التعريب بحالاته + بطاقة جودة التعريب (جولة GameHub) =================
def arabize_btn_click(self, p):
    """أثناء التعريب أو الانتظار يفتح «العمليات» (إيقاف / ترتيب)، وإلا يبدأ التعريب أو يكمله."""
    ab = (getattr(self, "gp", None) or {}).get("abtn")
    if getattr(ab, "state", "") in ("running", "queued"):
        self.open_ops()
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
    ab.setVisible(ab.state != "done")
    stage = getattr(self, "game_stage", None)
    if stage is not None:
        stage.relayout_bar()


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
        return "أرسل تقرير", lambda: self.report_ui(p)
    if "ترجمة سريعة" in msg:
        return None
    return "إصلاح", lambda: self.start_job(p)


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
        total, done = e.get("total") or 0, e.get("done") or 0
        if total and done < total:
            rows.append(("warn", "%s نص من %s لم يُترجم بعد" % ("{:,}".format(total - done), "{:,}".format(total))))
        if upd and not upd.get("fresh"):
            g["updated"] = True
            rows.append(("warn", "تحدّثت اللعبة بعد آخر تعريب (%d ملف تغيّر): أعد التعريب ليشمل الجديد"
                         % max(1, len(upd.get("files") or []))))
        for st, msg in items:
            if st != "ok" and not ("لم يُترجم" in msg and total):
                rows.append((st, msg))
        if not rows:
            ok_ = QtWidgets.QLabel()
            ok_.setObjectName("qOk")
            ok_.setText("✔  التعريب سليم: لا توجد ملاحظات")
            ql.addWidget(ok_)
        for st, msg in rows[:6]:
            f = QtWidgets.QFrame()
            f.setObjectName("qRow")
            f.setProperty("tone", st)
            hl = QtWidgets.QHBoxLayout(f)
            hl.setContentsMargins(14, 10, 14, 10)
            hl.setSpacing(10)
            ic = QtWidgets.QLabel("✘" if st == "bad" else "⚠")
            ic.setObjectName("qIcon")
            ic.setProperty("tone", st)
            hl.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
            hl.addWidget(label(msg, "qText", True), 1)
            fx = self.quality_fix(p, msg)
            if fx:
                hl.addWidget(button(fx[0], "pillBtn", fx[1]), 0, Qt.AlignmentFlag.AlignVCenter)
            ql.addWidget(f)
        self.gp_job_refresh()
    except RuntimeError:
        pass
