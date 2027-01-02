# @arabizer-part indent=8
# ---------- تحسين الترجمة السريعة بالنموذج المحلي في الخلفية ----------
# ================= صفحة العمليات (بأسلوب قسم التحميلات) =================
def build_ops_page(self):
    """«السهل الممتنع»: التعريب الجاري كبيراً (النسبة، المراحل، آخر الجمل)، ثم التنزيلات والانتظار والمكتملة صفوفاً رفيعة."""
    main_ = self

    class OpsPage(QtWidgets.QWidget):
        def resizeEvent(self, ev):
            super().resizeEvent(ev)
            m = 48 if self.width() >= 900 else 28
            main_.ops_v.setContentsMargins(m, 36, m, 40)
            main_.ops_cols.setSpacing(56 if self.width() >= 900 else 32)
    w = OpsPage()
    outer = QtWidgets.QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QtWidgets.QWidget()
    inner.setObjectName("scrollBody")
    v = QtWidgets.QVBoxLayout(inner)
    v.setSpacing(0)
    self.ops_v = v
    sa.setWidget(inner)
    outer.addWidget(sa, 1)

    # ---- الرأس: «العمليات»، أو اللعبة التي تُعرّب الآن مع الإيقاف ----
    hd = QtWidgets.QHBoxLayout()
    hd.setSpacing(12)
    tv = QtWidgets.QVBoxLayout()
    tv.setSpacing(2)
    self.ops_cap = label("", "pageSub")
    self.ops_name = ElideLabel("الترجمة", "pageH1")
    self.ops_sub = label("", "pageSub")
    for x in (self.ops_cap, self.ops_name, self.ops_sub):
        tv.addWidget(x)
    hd.addLayout(tv, 1)
    self.ops_pause_btn = button(" إيقاف مؤقت", "pillBtn", lambda: (self.job_pause(), self.ops_page_refresh(True)),
                                "يُحفظ ما تُرجم، وتبقى اللعبة أول القائمة حتى تستأنفها")
    self.ops_pause_btn.setIcon(make_icon("pause", colors["text"], 18))
    self.ops_cancel_btn = button("إلغاء", "quiet", lambda: (self.cancel(), self.ops_page_refresh(True)),
                                 "يتوقف التعريب، ويُحفظ ما تُرجم")
    for x in (self.ops_pause_btn, self.ops_cancel_btn):
        hd.addWidget(x, 0, Qt.AlignmentFlag.AlignVCenter)
    v.addLayout(hd)

    # ---- النسبة والوقت الباقي، والخط ----
    job = QtWidgets.QWidget()
    self.ops_job = job
    jv = QtWidgets.QVBoxLayout(job)
    jv.setContentsMargins(0, 30, 0, 0)
    jv.setSpacing(12)
    pr = QtWidgets.QHBoxLayout()
    self.ops_pct = label("", "opsPct")
    self.ops_eta = label("", "pageSub")
    pr.addWidget(self.ops_pct)
    pr.addStretch(1)
    pr.addWidget(self.ops_eta, 0, Qt.AlignmentFlag.AlignVCenter)
    jv.addLayout(pr)
    self.ops_line = ProgressLine(4)
    jv.addWidget(self.ops_line)
    # ---- المراحل، وبجانبها آخر الجمل ----
    cols = QtWidgets.QHBoxLayout()
    cols.setContentsMargins(0, 22, 0, 0)
    self.ops_cols = cols
    self.ops_steps_box = QtWidgets.QWidget()
    sv = QtWidgets.QVBoxLayout(self.ops_steps_box)
    sv.setContentsMargins(0, 0, 0, 0)
    sv.setSpacing(0)
    self.ops_steps = []
    for i, t in enumerate(("فحص اللعبة", "تجهيز النصوص", "الترجمة", "التطبيق على ملفات اللعبة")):
        row = QtWidgets.QFrame()
        row.setObjectName("opsRow0" if i == 0 else "opsRow")
        rh = QtWidgets.QHBoxLayout(row)
        rh.setContentsMargins(0, 14, 0, 14)
        rh.setSpacing(16)
        dot = StepDot()
        rh.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
        rv = QtWidgets.QVBoxLayout()
        rv.setSpacing(2)
        nm, sub, ln = label(t, "stepName"), ElideLabel("", "stepSub"), ProgressLine(2)
        sub.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
        row.setMinimumHeight(78)  # السطر الثاني يظهر لاحقاً: بلا حدّ أدنى تنضغط الصفوف فوق بعضها حتى التحديث التالي
        for x in (nm, sub):
            rv.addWidget(x)
        rv.addSpacing(6)
        rv.addWidget(ln)
        ln.setVisible(False)
        rh.addLayout(rv, 1)
        sv.addWidget(row)
        self.ops_steps.append((dot, nm, sub, ln))
    sv.addStretch(1)
    cols.addWidget(self.ops_steps_box, 1)
    rec = QtWidgets.QWidget()
    self.ops_recent = rec
    rv = QtWidgets.QVBoxLayout(rec)
    rv.setContentsMargins(0, 0, 0, 0)
    rv.setSpacing(4)
    rv.addWidget(label("تُترجم الآن", "h2"))
    self.ops_recent_sub = label("آخر الجمل التي وصلت، لترى أن الترجمة تسير كما ينبغي.", "stepSub", True)
    rv.addWidget(self.ops_recent_sub)
    rv.addSpacing(6)
    self.ops_recent_rows = []
    for i in range(4):
        row = QtWidgets.QFrame()
        row.setObjectName("opsRow")
        rh = QtWidgets.QHBoxLayout(row)
        rh.setContentsMargins(0, 11, 0, 11)
        rh.setSpacing(20)
        ar, en = label("", "recAr", True), label("", "recEn", True)
        ar.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute)
        en.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignAbsolute)
        for x in (ar, en):
            x.setTextFormat(Qt.TextFormat.PlainText)
            rh.addWidget(x, 1)
        rv.addWidget(row)
        self.ops_recent_rows.append((row, ar, en))
    rv.addStretch(1)
    cols.addWidget(rec, 1)
    jv.addLayout(cols)
    v.addWidget(job)

    # ---- سجل العملية: للتشخيص، مطوي ----
    self.ops_log_btn = button("سجل التفاصيل", "quiet", lambda: (self.ops_log.setVisible(self.ops_log.isHidden()),
                                                               self.ops_log_sync()))
    v.addSpacing(8)
    v.addWidget(self.ops_log_btn, 0, Qt.AlignmentFlag.AlignLeft)
    self.ops_log = QtWidgets.QPlainTextEdit()
    self.ops_log.setObjectName("opsLog")
    self.ops_log.setReadOnly(True)
    self.ops_log.setFixedHeight(180)
    self.ops_log.setMaximumBlockCount(3000)
    self.ops_log.hide()
    v.addWidget(self.ops_log)

    self.ops_list = QtWidgets.QVBoxLayout()  # الأقسام: يُعاد بناؤها حين تتغير القوائم
    self.ops_list.setSpacing(0)
    v.addLayout(self.ops_list)
    v.addSpacing(28)
    self.ops_hold_cb = QtWidgets.QCheckBox("إيقاف التحسين بالذكاء الاصطناعي في الخلفية")
    self.ops_hold_cb.toggled.connect(lambda on: self.refine_set_hold(on))
    v.addWidget(self.ops_hold_cb)
    v.addStretch(1)
    self.ops_page = w
    self.ops_sig = None
    self.ops_rows = {}
    t = QtCore.QTimer(w)
    t.timeout.connect(lambda: self.pages.currentIndex() == 5 and self.ops_page_refresh())
    t.start(1000)
    return w

def ops_log_sync(self, line=None):
    """سطر جديد في السجل المفتوح، أو إعادة ملئه كله (line=None)."""
    if getattr(self, "ops_page", None) is None:
        return
    self.ops_log_btn.setVisible(bool(self.job_log))
    if self.ops_log.isHidden():
        return
    if line is None:
        self.ops_log.setPlainText("\n".join(self.job_log))
    else:
        self.ops_log.appendPlainText(line)

def ops_items(self):
    """[(القسم، المفتاح، الجذر، النوع)] بالترتيب المعروض."""
    out = []
    if self.refine_root:
        out.append(("run", ("ref", self.refine_root), self.refine_root, "تحسين"))
    batch = list(getattr(self, "batch", None) or [])
    for p in self.jq + [b for b in batch if b not in self.jq]:
        out.append(("queue", ("jq", p), p, "تعريب"))
    for p in self.refine_queue:
        out.append(("queue", ("rq", p), p, "تحسين"))
    for i, (p, kind, msg, t) in enumerate(self.ops_done[:30]):
        out.append(("done", ("done", i, p, t), p, kind))
    return out

def ops_section(self, title, n, extra=None):
    f = QtWidgets.QFrame()
    h = QtWidgets.QHBoxLayout(f)
    h.setContentsMargins(0, 30, 0, 8)
    h.setSpacing(8)
    h.addWidget(label(title, "h2"))
    if n:
        h.addWidget(label(str(n), "tabCount"))
    h.addStretch(1)
    if extra is not None:
        h.addWidget(extra, 0, Qt.AlignmentFlag.AlignVCenter)
    return f

def ops_clear_done(self, i=None):
    """مسح المكتملة: عنصر واحد أو الكل (مثل «مسح» في قائمة التنزيلات)."""
    if i is None:
        self.ops_done.clear()
    elif 0 <= i < len(self.ops_done):
        del self.ops_done[i]
    self.ops_page_refresh(True)

def ops_icon(self, ic, tip, cb=None):
    """زر برمز في طرف صف من صفوف العمليات."""
    b = QtWidgets.QToolButton()
    b.setObjectName("rowIcon")
    b.setIcon(make_icon(ic, colors["muted"], 20))
    b.setIconSize(QtCore.QSize(18, 18))
    b.setFixedSize(36, 36)
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if cb is not None:
        b.clicked.connect(lambda *_: cb())
    return b

def ops_row(self, sect, key, root, kind):
    """صف رفيع: اسم اللعبة، وما يحدث لها خافتاً، وأزرار برموز في الطرف."""
    row = QtWidgets.QFrame()
    row.setObjectName("opsRow")
    v = QtWidgets.QVBoxLayout(row)
    v.setContentsMargins(0, 9, 0, 9)
    v.setSpacing(6)
    h = QtWidgets.QHBoxLayout()
    h.setSpacing(16)
    v.addLayout(h)
    e = lib_get(root) or {}
    nm = ElideLabel(e.get("name") or game_name(root), "rowName")
    h.addWidget(nm, 2)
    info = ElideLabel("", "rowInfo")
    h.addWidget(info, 3)
    bar = ProgressLine(2)
    bar.setVisible(sect == "run")
    v.addWidget(bar)

    def ico(ic, tip, cb):
        h.addWidget(self.ops_icon(ic, tip, cb))
    k0 = key[0]
    if k0 == "ref":
        ico("pause", "إيقاف مؤقت", lambda: (self.refine_pause_current(), self.ops_page_refresh(True)))
    elif k0 in ("jq", "rq"):
        paused = root in (self.jq_paused if k0 == "jq" else self.refine_paused)
        ico("play" if paused else "pause", "استئناف" if paused else "إيقاف مؤقت", lambda: self.ops_toggle(k0, root))
        ico("arrow_up", "تقديم في القائمة", lambda: self.ops_move(k0, root, -1))
        ico("arrow_down", "تأخير في القائمة", lambda: self.ops_move(k0, root, 1))
        ico("close", "إزالة من القائمة", lambda: self.ops_remove(k0, root))
    else:
        h.addWidget(button("فتح", "quiet", lambda: self.open_game(root)))
        ico("close", "إزالة من القائمة", lambda: self.ops_clear_done(key[1]))
    row._info, row._bar, row._key = info, bar, key
    return row

def ops_job_sync(self):
    """رأس الصفحة والتعريب الجاري: يُحدَّث كل ثانية ومع كل دفعة، بلا إعادة بناء."""
    root = getattr(self, "job_root", None)
    run = bool(self.busy)
    self.ops_job.setVisible(run)
    self.ops_cap.setVisible(run)
    self.ops_sub.setVisible(not run)
    self.ops_pause_btn.setVisible(run and bool(root))  # ترجمة نصوص المراجعة لا تُستأنف من القائمة
    self.ops_cancel_btn.setVisible(run)
    self.ops_log_btn.setVisible(bool(self.job_log))
    if not run:
        self.ops_name.setText("الترجمة")
        n = len(self.jq)
        ri = self.refine_info if self.refine_root else None
        self.ops_sub.setText(("تُحسَّن ترجمة \u2068%s\u2069 في الخلفية" % ri[1] if ri else "لا شيء يعمل الآن") + ("، وفي الانتظار " + ar_n(n, "لعبة", "لعبتان", "ألعاب", "لعبة") if n else ""))
        return
    root = root or self.job_log_root or ""
    e = lib_get(root) or {}
    d, n = getattr(self, "job_prog", (0, 0))
    i = min(getattr(self, "job_stage", 0), len(self.ops_steps) - 1)
    stopping = self.stop.is_set()
    self.ops_cap.setText("يتوقف الآن" if stopping else "يُعرّب الآن" if self.job_root else "تُترجم نصوص المراجعة")
    self.ops_name.setText(e.get("name") or game_name(root))
    self.ops_pct.setText("%d٪" % (d * 100 // n) if n else "…")
    prov = PROVIDER_SPECS.get(cfg.get("provider", "google"), {}).get("name", "")
    left = job_eta_text(time.time() - self.t0, d, n) if i == 2 else ""
    self.ops_eta.setText("يُحفظ ما تُرجم" if stopping else "، ".join(x for x in (left, prov and "بخدمة " + prov) if x))
    self.ops_line.setRange(0, n or 0)
    self.ops_line.setValue(d if n else 0)
    self.ops_steps_box.setVisible(bool(self.job_root))
    subs = [e.get("label") or "", ar_texts(self.job_total) if self.job_total else "",
            "{:,} من {:,}".format(d, n) if n and i == 2 else "", "يُحفظ الأصل قبل أي تعديل"]
    for k, (dot, nm, sub, ln) in enumerate(self.ops_steps):
        st = "done" if k < i else "now" if k == i else "wait"
        dot.set_state(st)
        if nm.property("state") != st:
            nm.setProperty("state", st)
            repolish(nm)
        txt = subs[k] or (self.job_status if k == i else "")
        sub.setText(txt)
        sub.setVisible(bool(txt))
        ln.setVisible(k == i == 2)
        ln.setRange(0, n or 0)
        ln.setValue(d if n else 0)
    try:
        rec = list(getattr(self.stop, "recent", None) or ())[::-1][:len(self.ops_recent_rows)]
    except RuntimeError:  # المترجم أضاف إليها في اللحظة نفسها
        return
    self.ops_recent_sub.setText("آخر الجمل التي وصلت، لترى أن الترجمة تسير كما ينبغي." if rec else
                                "تظهر هنا آخر الجمل بعد أول دفعة.")
    for k, (row, ar, en) in enumerate(self.ops_recent_rows):
        row.setVisible(k < len(rec))
        if k < len(rec) and en.text() != rec[k][0]:
            en.setText(rec[k][0].strip())
            ar.setText(rec[k][1].strip())

def ops_page_refresh(self, force=False):
    self.ops_job_sync()
    items = self.ops_items()
    sig = [(s_, k) for s_, k, _, _ in items] + [("p", tuple(sorted(self.jq_paused)), tuple(sorted(self.refine_paused)))]
    if force or sig != self.ops_sig:
        self.ops_sig = sig
        while self.ops_list.count():
            it = self.ops_list.takeAt(0)
            if it.widget():
                it.widget().hide()
                it.widget().deleteLater()
        self.ops_rows = {}
        names = {"run": "يُحسَّن في الخلفية", "queue": "في الانتظار", "done": "المكتملة"}
        for sect in ("run", "queue", "done"):
            rows = [x for x in items if x[0] == sect]
            if not rows and sect != "queue":
                continue
            extra = {"queue": lambda: button("أضف ألعاباً", "goldLink", self.ops_add_menu, "ألعاب من مكتبتك تُعرّب بالدور"),
                     "done": lambda: button("مسح المكتملة", "goldLink", lambda: self.ops_clear_done())}.get(sect)
            self.ops_list.addWidget(self.ops_section(names[sect], len(rows), extra and extra()))
            if not rows:
                self.ops_list.addWidget(label("لا ألعاب في الانتظار.", "muted"))
            for s_, k, root, kind in rows:
                row = self.ops_row(s_, k, root, kind)
                self.ops_rows[k] = row
                self.ops_list.addWidget(row)
    self.ops_hold_cb.blockSignals(True)
    self.ops_hold_cb.setChecked(bool(self.refine_hold))
    self.ops_hold_cb.blockSignals(False)
    # تحديث النصوص والتقدم دون إعادة البناء
    for k, row in self.ops_rows.items():
        try:
            if k[0] == "ref":
                ri = self.refine_info
                if ri:
                    _, _, how, d, n = ri
                    row._info.setText("%s، %s" % (how, "{:,} من {:,}".format(d, n)))
                    row._bar.setRange(0, n or 0)
                    row._bar.setValue(d)
            elif k[0] == "jq":
                b = list(getattr(self, "batch", None) or [])
                q = [p for p in self.jq if p not in self.jq_paused]
                row._info.setText("موقوفة، اضغط ▶ لتعود للدور" if k[1] in self.jq_paused else
                                  "ضمن «تحديث الكل»" if k[1] in b and k[1] not in self.jq else
                                  ("بعد هذه اللعبة" if self.busy else "تبدأ الآن") if q and q[0] == k[1] else "بعدها")
            elif k[0] == "rq":
                row._info.setText("تحسين الترجمة: " + (
                    "موقوف" if k[1] in self.refine_paused or self.refine_hold else
                    "بعد انتهاء التعريب" if self.busy else "في الانتظار"))
            else:
                _, _, msg, t = self.ops_done[k[1]]
                row._info.setText("%s، %s" % (msg.lstrip("✔⚠✘■ ")[:90], time.strftime("%H:%M", time.localtime(t))))
        except (RuntimeError, IndexError, ValueError, OSError, KeyError):
            pass

def ops_toggle(self, k0, root):
    if k0 == "jq":
        if root in self.jq_paused:
            self.jq_paused.discard(root)
            QtCore.QTimer.singleShot(0, self.jq_next)
        else:
            self.jq_paused.add(root)
            if root not in self.jq:
                self.jq.append(root)
                b = getattr(self, "batch", None)
                if b and root in b:
                    b.remove(root)
    else:
        if root in self.refine_paused:
            self.refine_paused.discard(root)
            if self.refine_hold:
                self.refine_set_hold(False)
            QtCore.QTimer.singleShot(0, self._next_refine)
        else:
            self.refine_paused.add(root)
    self.ops_page_refresh(True)

def ops_move(self, k0, root, d):
    lst = self.jq if k0 == "jq" else self.refine_queue
    if root in lst:
        i = lst.index(root)
        j = max(0, min(len(lst) - 1, i + d))
        lst.insert(j, lst.pop(i))
    self.ops_page_refresh(True)

def ops_remove(self, k0, root):
    if k0 == "jq":
        if root in self.jq:
            self.jq.remove(root)
        self.jq_paused.discard(root)
        b = getattr(self, "batch", None)
        if b and root in b:
            b.remove(root)
    else:
        if root in self.refine_queue:
            self.refine_queue.remove(root)
        self.refine_paused.add(root)
    self.ops_page_refresh(True)

def ops_add_menu(self):
    menu = QtWidgets.QMenu(self)
    for e in sorted(lib_load(), key=lambda e: (e.get("name") or "").lower()):
        p = e.get("path")
        if not p or p in self.jq or p == getattr(self, "job_root", None) or not os.path.exists(p):
            continue
        menu.addAction(e.get("name") or game_name(p), lambda *_, p=p: (self.start_job(p), self.ops_page_refresh(True)))
    menu.exec(QtGui.QCursor.pos())

# ================= العمليات وقائمة الانتظار =================
def jq_next(self):
    """يبدأ أول لعبة غير موقوفة في قائمة انتظار التعريب."""
    if self.busy or getattr(self, "batch", None):
        return
    nxt = next((f for f in self.jq if f not in self.jq_paused), None)
    if nxt:
        self.start_job(nxt, batch_label="📋 ", from_queue=True)
    self.ops_refresh()

def job_pause(self):
    """إيقاف مؤقت للتعريب الجاري: يُحفظ ما تُرجم، وتعود اللعبة لأول القائمة موقوفة حتى تستأنفها."""
    r = getattr(self, "job_root", None)
    if not (self.busy and r):
        return
    if r in self.jq:
        self.jq.remove(r)
    self.jq.insert(0, r)
    self.jq_paused.add(r)
    self.cancel()
    self.ops_refresh()

def refine_pause_current(self):
    if self.refine_root:
        self.refine_paused.add(self.refine_root)
        self.pause_refine()
    self.ops_refresh()

def refine_set_hold(self, hold):
    self.refine_hold = bool(hold)
    cfg["refine_hold"] = self.refine_hold
    save_cfg(cfg)
    if hold:
        self.pause_refine()
    else:
        self.resume_refines()
    self.ops_refresh()

def ops_refresh(self):
    """يحدّث الصفحة المعروضة من الاثنتين: التعريب الجاري وانتظاره، أو التنزيلات."""
    cur = self.pages.currentIndex()
    try:
        if cur == 5 and getattr(self, "ops_page", None) is not None:
            self.ops_page_refresh()
        elif cur == PAGE_DOWNLOADS:
            self.dl_page_refresh()
    except RuntimeError:
        pass

def open_ops(self):
    self.go(5)

def open_downloads(self):
    self.go(PAGE_DOWNLOADS)

def resume_refines(self):
    if self.busy or self.refine_hold:
        return
    for e in lib_load():
        r = e.get("path")
        if e.get("restored") or e.get("original") or e.get("refine_on") is False:
            continue
        if not fast_first_enabled(cfg) and not e.get("refine_provider"):
            continue
        if time.time() < self.refine_wait.get(r, 0) or (e.get("refine_halt") or {}).get("kind") == "refused":
            continue  # توقف التحسين (رصيد، مفتاح، …): «أكمل» في صفحة اللعبة يعيده الآن، وفتح البرنامج يجرّب مرة
        if r and os.path.exists(r) and drafts_load(r) and r not in self.refine_queue and r != self.refine_root:
            self.refine_queue.append(r)
    self._next_refine()

def refine_continue(self, p):
    """«أكمل» في صفحة اللعبة بعد توقف التحسين (شحن الرصيد، أصلح المفتاح، عاد الاتصال)."""
    self.refine_wait.pop(p, None)
    self.refine_down.clear()
    lib_set(p, refine_halt=None)
    if p != self.refine_root and p not in self.refine_queue:
        self.refine_queue.insert(0, p)
    self._next_refine()
    self.quality_start(p, lib_get(p) or {})

def refine_halted(self, root):
    """توقفت خدمة الذكاء الاصطناعي: السبب في «العمليات» وصفحة اللعبة، بلا إشعار منبثق (قرار المستخدم).
    الباقي في الانتظار. يعيد True إن توقفت."""
    e = lib_get(root) or {}
    why = refine_halt_text(e)
    if not why:
        return False
    long = e["refine_halt"].get("kind") in ("balance", "key", "refused")
    self.refine_wait[root] = time.time() + (86400 if long else 600)
    # سطر واحد لكل لعبة مهما تكررت المحاولة
    self.ops_done[:] = [x for x in self.ops_done if not (x[0] == root and x[2].startswith("⚠ توقف التحسين"))]
    self.ops_done.insert(0, (root, "تحسين", "⚠ " + why, time.time()))
    self.ops_refresh()
    if getattr(self, "gp", None) and self.gp.get("root") == root:
        self.quality_start(root, e)
    return True

def refine_down_now(self):
    """خدمات تعذرت قريباً، فلا تُجرَّب مع كل لعبة: {الخدمة: السبب}. مفتاح جديد لها يعيد تجربتها."""
    keys = cfg.get("keys") or {}
    return {p: k for p, (k, until, key) in self.refine_down.items() if time.time() < until and key == keys.get(p)}

def refine_down_note(self, down):
    keys = cfg.get("keys") or {}
    for p, k in down.items():
        if p not in self.refine_down_now():
            self.refine_down[p] = (k, time.time() + (86400 if k in ("balance", "key") else 600), keys.get(p))

def pause_refine(self):
    if self.refine_root:
        if self.refine_root not in self.refine_queue:
            self.refine_queue.insert(0, self.refine_root)
        self.refine_stop.set()

def _next_refine(self):
    if self.refine_root or self.busy or not self.refine_queue or self.refine_hold:
        return
    root = next((r for r in self.refine_queue if r not in self.refine_paused and not self.glossary_holds(r)), None)
    if not root:
        return  # بعد القاموس تُستأنف القائمة (_next_glossary)
    self.refine_queue.remove(root)
    self.refine_root = root
    self.refine_stop = threading.Event()
    stop, snap = self.refine_stop, dict(cfg)
    name = (lib_get(root) or {}).get("name") or game_name(root)
    total = [len(drafts_load(root))]

    ep = (lib_get(root) or {}).get("refine_provider")
    how = [("بـ" + provider_spec(ep)["name"]) if ep else "بنموذجك المحلي"]  # الخدمة التي تعمل الآن
    mixed = []

    def prog(d, n):
        self.refine_info = (root, name, how[0], d, n)
        self.bridge.ui.emit(self.rail_job.sync)

    def service(p, why):
        how[0] = "بـ" + provider_spec(p)["name"]  # يظهر في «العمليات»
        if why:
            mixed.append(p)
    cb = Callbacks(log=lambda m: None, status=lambda m: None, progress=prog, stop=stop, service=service)
    prog(0, total[0])
    down = self.refine_down_now()

    def job():
        n, err = 0, None
        try:
            n = refine_game(root, snap, cb, stop, down=down)
        except Exception as ex:  # noqa
            err = str(ex)

        def done():
            self.refine_root = None
            self.refine_info = None
            self.refine_down_note(down)
            how_ = "بخدماتك للذكاء الاصطناعي" if mixed else how[0]
            self.rail_job.sync()
            self.ops_refresh()
            if err:
                self.statusBar().showMessage("تعذر تحسين ترجمة %s: %s" % (name, friendly_error(err)), 10000)
            elif not stop.is_set() and self.refine_halted(root):
                pass
            elif n and not stop.is_set():
                self.ops_done.insert(0, (root, "تحسين", "✔ حُسّن %d نص %s" % (n, how_), time.time()))
                self.statusBar().showMessage("✔ حُسّنت ترجمة %s %s (%d نص). أعد تشغيل اللعبة لترى التحسين." % (name, how_, n), 15000)
                self.refresh_library()
                self.refine_share_ask(root, name)
            if not stop.is_set():
                QtCore.QTimer.singleShot(2000, self._next_refine)
            QtCore.QTimer.singleShot(2500, self._next_glossary)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def refine_share_ask(self, root, name):
    """اكتمل تحسين الترجمة كله: إشعار يقترح مشاركة التعريب (نافذة المشاركة نفسها، لا يُرفع شيء بلا موافقة).
    لا يظهر إن بقيت ترجمات سريعة، أو شاركها من قبل، أو اختار «لا تسألني لهذه اللعبة»."""
    e = lib_get(root) or {}
    if drafts_load(root) or e.get("shared_shared") or e.get("share_ask_off"):
        return False
    # عنوان بسطر واحد وأزرار قصيرة: عرض الإشعار ثابت (360)، والعنوان الطويل يُقص
    self.toast("✨ اكتمل تحسين الترجمة",
               "شارك تعريب «%s» مع اللاعبين؟ يصلهم جاهزاً بدل الترجمة الآلية." % name, "ok",
               [("🌍 مشاركة", lambda r=root: self.shared_share_ui(r)),
                ("لا تسألني عنها", lambda r=root: lib_set(r, share_ask_off=True))], 15000)
    return True

def build_game_menu(self, p, it):
    """قائمة اللعبة (على الغلاف بالزر الأيمن، وزر ⋮ في صفحة اللعبة) مرتّبة في أقسام فرعية."""
    m = QtWidgets.QMenu(self)  # أب ثابت: لا تُحذف القائمة مع البطاقة
    main = self
    it = it or {}
    if p and not os.path.exists(p):  # حُذفت من مكانها (من itch أو Steam أو يدوياً): الإزالة أولاً
        m.addAction("🗑  إزالة من المكتبة", lambda *_: main.lib_forget_missing([p]))
        n_miss = sum(1 for x in lib_load() if x.get("path") and not os.path.exists(x["path"]))
        if n_miss > 1:
            m.addAction("🧹  إزالة كل الألعاب غير الموجودة (%d)" % n_miss, lambda *_: main.lib_forget_missing())
        m.addSeparator()

    if BIGMODE["on"] and p and os.path.exists(p):  # ستيم دك: ما كان على X وY في صف الأغلفة صار أول القائمة (☰)
        if orig_mode_available(p):
            m.addAction("🔤  العب بالعربية" if orig_mode_on(p) else "🔤  العب بلغتها الأصلية",
                        lambda *_: main.orig_mode_toggle(p, then=lambda: main.play(p)))
        _on = bool((lib_get(p) or {}).get("screen_tr"))
        m.addAction("🖥  أوقف ترجمة الشاشة" if _on else "🖥  ترجمة الشاشة مع هذه اللعبة",
                    lambda *_: main.screen_game_toggle(p, not _on))
        m.addSeparator()

    # ─── التعريب ───
    t = m.addMenu("🌐  التعريب")
    t.addAction("🌐  متابعة التعريب / تحديث", lambda *_: main.start_job(p))
    _np = len(lib_group_members(it)) if it.get("group") else 1
    if _np > 1:
        t.addAction("🌐  عرّب كل الأجزاء (%d)" % _np, lambda *_: main.arabize_all_parts(p))
    t.addAction("✏️  مراجعة الترجمة", lambda *_: main.open_editor(p))
    t.addAction("🚩  الجمل المُبلّغ عنها (F8 داخل اللعبة)", lambda *_: main.open_flags(p))
    ra = t.addAction("✨  تحسين الترجمة بالذكاء الاصطناعي في الخلفية")
    ra.setCheckable(True)
    ra.setChecked(it.get("refine_on", True) is not False)
    ra.setToolTip("الترجمة الأساسية دائماً بـ Google وMicrosoft؛ هذا يحسّنها بالذكاء الاصطناعي المختار في الإعدادات")
    ra.toggled.connect(lambda on, p=p: main.refine_toggle(p, on))
    t.addAction("✨  حسّن الآن بخدمة أخرى…", lambda *_: main.ai_refine_ask(p))
    t.addAction("✨  حسّن عبر محادثة مجانية (بلا مفتاح)…", lambda *_: main.chat_refine_open(p))
    if it.get("engine") == "renpy" and os.path.exists(p):
        st = renpy_script_enabled(p)
        if st is True:
            t.addAction("⏸  إيقاف التعريب مؤقتاً", lambda *_: main.toggle_renpy_script(p, False))
        elif st is False:
            t.addAction("▶  إعادة تفعيل التعريب", lambda *_: main.toggle_renpy_script(p, True))
    if it.get("engine") in ("qsp", "unity", "renpy", "rpgmaker", "godot3", "godot4", "unreal", "wolf"):
        a = t.addAction("🪄  ترجمة احتياطية تلقائية أثناء اللعب")
        a.setCheckable(True)
        a.setChecked(it.get("live_tr", True) is not False)
        a.setToolTip("أي نص فات التعريب يُترجم عند ظهوره ويُحفظ للمرات القادمة")
        a.toggled.connect(lambda on, p=p: main.live_tr_toggle(p, on))
    sa = t.addAction("🖥  ترجمة الشاشة أثناء اللعب (%s)" % screen_hotkey_text())
    sa.setCheckable(True)
    sa.setChecked(bool(it.get("screen_tr")))
    sa.setToolTip("لأي لعبة لا يدعم البرنامج محركها: يقرأ النص من الشاشة ويعرض العربية فوقه، "
                  "ويحفظ الترجمات للمرات القادمة")
    sa.toggled.connect(lambda on, p=p: main.screen_game_toggle(p, on))
    if p and os.path.isdir(p):
        t.addAction("🎯  تحديد منطقة ترجمة الشاشة…", lambda *_: main.screen_region_ui(p))
    t.addSeparator()
    t.addAction("📤  تصدير التعريب (لجهاز آخر)…", lambda *_: main.tr_export_ui(p))
    t.addAction("📥  استيراد تعريب…", lambda *_: main.tr_import_ui(p))
    t.addSeparator()
    if it.get("engine") == "unreal" and ue_live_active(p):
        t.addAction("⛔  إيقاف إضافة الترجمة أثناء اللعب (إن كانت اللعبة تتوقف)",
                    lambda *_: main.ue_live_off_ui(p))
    t.addAction("↩  إزالة / استعادة التعريب…", lambda *_: main.restore(p))

    # ─── الغلاف والمعلومات ───
    c = m.addMenu("🖼  الغلاف والمعلومات")
    c.addAction("🎨  اختيار غلاف من SteamGridDB...", lambda *_: main.pick_cover_sgdb(p))
    c.addAction("🖼  تغيير الغلاف (صورة من جهازك)...", lambda *_: main.change_cover(p))
    c.addAction("🔄  البحث عن غلاف تلقائياً", lambda *_: main.refetch_cover(p))
    c.addAction("🔗  استيراد معلومات وصور من رابط صفحة اللعبة…", lambda *_: main.import_page_url_ask(p))
    c.addSeparator()
    c.addAction("✏  إعادة التسمية", lambda *_: main.rename_game(p))

    # ─── التشغيل ───
    r = m.addMenu("▶  التشغيل")
    r.addAction("🎯  تغيير ملف التشغيل...", lambda *_: main.change_exe(p))
    gh_game = sys.platform == "darwin" and bool(gamehub_appid(p, it))
    if gh_game:
        a = r.addAction("🎮  التشغيل عبر GameHub")
        a.setCheckable(True)
        a.setChecked(gamehub_prefers(it, p))
        a.setToolTip("بدون علامة: يشغّلها البرنامج بنفسه (مفيد إذا GameHub لا يشغّلها)")
        a.toggled.connect(lambda on: (lib_set(p, gh_launch=bool(on), **({} if on else {"native": None, "runner": None})),
                                      main.refresh_library(),
                                      main.game_path == p and main.open_game(p)))
    elif it.get("appid"):
        a = r.addAction("التشغيل عبر Steam")
        a.setCheckable(True)
        a.setChecked(it.get("launch") != "direct")
        a.toggled.connect(lambda on: (lib_set(p, launch="steam" if on else "direct"), main.refresh_library()))
    how = find_launch(it) if os.path.exists(p) else None
    if os.name != "nt" and os.path.exists(p) and how and how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "love", "win") \
            and (how.get("kind") != "win" or rpgm_app_dir(p) or renpy_native_plan(p) or nw_native_plan(p, unpack=False)
                 or (sys.platform == "darwin" and (is_rgss_folder(p) or love_native_plan(p)))):
        a = r.addAction("⚡  تشغيل أصلي بدون Wine (أسرع وأكثر استقراراً)")
        a.setCheckable(True)
        a.setChecked(how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "love"))
        a.toggled.connect(lambda on: (lib_set(p, native=None, runner=None) if on else lib_set(p, native=False),
                                      main.refresh_library()))
    if how and how.get("kind") == "win":
        r.addAction("🍷  اختيار تطبيق تشغيل لعبة Windows...", lambda *_: main.choose_runner(p, False))
        if sys.platform == "darwin" and builtin_ready():
            r.addAction("🧩  مكونات Windows…", lambda *_: main.wine_packages_pick(p)).setToolTip(
                "DirectX وVisual C++ وأصوات MIDI: تثبيت ما تحتاجه اللعبة يدوياً")
        if "gamehub" in detect_runners():
            r.addAction("📥  إضافة اللعبة إلى GameHub يدوياً", lambda *_: main.add_to_gamehub(p, how["target"]))

    # ─── أدوات ───
    _ue = lib_get(p) or {}
    if _ue.get("new_ver") and game_update_source(_ue) and os.path.isdir(p) and not _ue.get("upd_key"):
        m.addAction("⬆  تحديث إلى v%s" % _ue["new_ver"], lambda *_: main.game_update_start(p))
    tl = m.addMenu("🛠  أدوات")
    if os.path.isdir(p):
        tl.addAction("📦  الباتشات والمودات…", lambda *_: main.patches_show(p))
    tl.addAction("📂  فتح مجلد اللعبة", lambda *_: main.open_folder(p))
    if "f95zone.to" in (it.get("page_url") or "") or ".itch.io/" in (it.get("page_url") or ""):
        tl.addAction("⬆  فحص وجود نسخة جديدة", lambda *_: (lib_set(p, ver_chk=0, ver_dismiss=None),
                                                            main.statusBar().showMessage("⏳ أفحص صفحة اللعبة…", 5000),
                                                            main.new_versions_bg()))
    if os.path.isdir(p) and steam_verify_kind(it, p):
        tl.addAction("🩺  التحقق من ملفات اللعبة وإصلاحها…", lambda *_: main.steam_verify_ui(p))
    if os.path.isdir(p) and main.store_game_job(p):
        tl.addAction("🩺  التحقق من ملفات اللعبة وإصلاحها…", lambda *_: main.store_verify_ui(p))
    if os.path.isdir(p) and (steam_verify_kind(it, p) or dlc_job_for(p)):
        tl.addAction("📦  إضافات اللعبة…", lambda *_: main.addons_show(p))
    tl.addAction("📤  الإبلاغ عن مشكلة", lambda *_: main.report_ui(p))
    if it.get("engine") == "unity" and os.path.isdir(os.path.join(p, "BepInEx")):
        tl.addAction("🔤  مربعات بدل الحروف؟ اختر الخط…", lambda *_: main.tmp_font_cycle_ui(p))
        ucfg = os.path.join(p, "BepInEx", "config", "AutoTranslatorConfig.ini")
        try:
            dbg_on = "EnableSilentMode=False" in open(ucfg, encoding="utf-8", errors="replace").read()
        except OSError:
            dbg_on = False
        a = tl.addAction("🩺  وضع التشخيص لإضافة الترجمة (يسجّل كل نص تراه)")
        a.setCheckable(True)
        a.setChecked(dbg_on)
        a.toggled.connect(lambda on, p=p: main.unity_debug_toggle(p, on))
        b = tl.addAction("🧪  تعريب داخل ملفات اللعبة أيضاً (تجريبي — يطبَّق عند إعادة التعريب)")
        b.setCheckable(True)
        b.setChecked(bool(it.get("unity_infile")))
        b.toggled.connect(lambda on, p=p: lib_set(p, unity_infile=bool(on)))

    m.addSeparator()
    _old = [x for x in game_versions_old(_ue) if os.path.isdir(x.get("path") or "")]
    for x in _old:  # إصدارات أخرى من اللعبة: فتحها أو حذفها في أي وقت
        m.addAction("📂  فتح مجلد v%s" % (x.get("ver_label") or "?"), lambda *_, q=x["path"]: main.open_folder(q))
        m.addAction("🗑  حذف إصدار v%s…" % (x.get("ver_label") or "?"), lambda *_, q=x["path"]: main.game_version_delete(q))
    if len(_old) > 1:
        m.addAction("🗑  حذف كل الإصدارات الأخرى…", lambda *_: main.game_versions_delete_all(p))
    a = m.addAction("🗑  إلغاء التثبيت…", lambda *_: main.uninstall_ui(p))
    a.setToolTip("إزالة اللعبة من المكتبة، مع حذف ملفاتها أو الاحتفاظ بها")
    return m

def steam_busy_for(self, p, title, kind="win"):
    """عمل يعيد تشغيل ستيم المخفي (فحص، إضافات) لا يبدأ ولعبة تعمل عبره أو تنزيل جارٍ. يقول للاعب السبب ويعيد True."""
    live = set(self.running) | set(getattr(self, "ext_running", {}) or {}) | set(getattr(self, "launching", ()))
    busy = [x for x in live if x == p or (kind == "win" and (lib_get(x) or {}).get("steamcmd"))]
    text = ""
    if busy:
        text = "«%s» تعمل الآن. أغلقها أولاً ثم أعد المحاولة." % ((lib_get(busy[0]) or {}).get("name") or game_name(busy[0]))
    elif kind == "win" and any(j.get("state") in ("downloading", "queued", "installing") and j.get("store") == "steam"
                               for j in dl_jobs()):
        text = "Steam ينزّل لعبة الآن، وهذا يعيد تشغيله. أعد المحاولة بعد انتهاء التنزيل."
    if text:
        QtWidgets.QMessageBox.information(self, title, text)
    return bool(text)

def steam_verify_ui(self, p):
    """«التحقق من ملفات اللعبة»: ستيم يعيد كل ملف تالف أو ناقص أو معدّل، ثم يعود التعريب من الذاكرة إن أُزيل."""
    e = lib_get(p) or {}
    name, appid = e.get("name") or game_name(p), str(e.get("appid") or "")
    kind = steam_verify_kind(e, p)
    if not kind:
        return
    if self.steam_busy_for(p, "التحقق من الملفات", kind):
        return
    ar = bool(e.get("done") or e.get("updated")) and not e.get("restored")
    text = "يقارن Steam ملفات «%s» بالنسخة الأصلية، وينزّل التالف والناقص منها فقط. حفظك لا يتغير." % name
    if ar:
        text += "\n\nملفات اللعبة التي عدّلها التعريب ترجع لأصلها، ثم يعيد البرنامج تعريبها من الذاكرة تلقائياً."
    if QtWidgets.QMessageBox.question(self, "التحقق من الملفات", text + "\n\nأبدأ الفحص؟") \
            != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    if kind == "app":
        self.open_url("steam://validate/%s" % appid)
        return
    got = []

    def then():
        if got[0]:
            self.toast("✔ أُصلحت ملفات «%s»" % name, "نزّل Steam %s بدل الملفات التالفة أو المعدّلة." % fmt_size(got[0]))
        else:
            self.toast("✔ ملفات «%s» سليمة" % name, "لم يجد Steam ملفاً تالفاً أو ناقصاً.")
        if ar:
            self.game_updates_bg({p}, settled=True)
    self.install_runtime_ui(lambda pr, st: got.append(steamwin_verify(p, appid, pr, st)), "الملفات التالفة",
                            "⏳ أجهّز الفحص…", then, title="التحقق من الملفات")

def uninstall_ui(self, p):
    """مثل GameHub: «إلغاء تثبيت X؟» مع خيار الاحتفاظ بملفات اللعبة."""
    e = lib_get(p) or {"path": p}
    name = e.get("name") or game_name(p)
    if p in self.running:
        QtWidgets.QMessageBox.information(self, "إلغاء التثبيت", "«%s» تعمل الآن؛ أغلقها أولاً." % name)
        return
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("إلغاء التثبيت")
    d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    d.setMinimumWidth(460)
    lay = QtWidgets.QVBoxLayout(d)
    lay.setSpacing(14)
    t = label("إلغاء تثبيت «%s»؟" % name, "h2", True)
    t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(t)
    keep = QtWidgets.QCheckBox("الاحتفاظ بملفات اللعبة (إزالتها من المكتبة فقط)")
    lay.addWidget(keep, 0, Qt.AlignmentFlag.AlignHCenter)
    steam = bool((e.get("appid") or steam_info(p)[0]) and "steamapps" in os.path.abspath(p).split(os.sep) and
                 not gamehub_appid(p))
    info = label("", "muted", True)
    info.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(info)

    def upd():
        info.setText("تبقى ملفات اللعبة في مكانها، ويمكنك إضافتها للمكتبة مرة أخرى في أي وقت." if keep.isChecked() else
                     ("سيفتح Steam نافذة إلغاء التثبيت ويحذف ملفات اللعبة بنفسه." if steam and IS_LINUX else
                      "تُنقل ملفات اللعبة (ومعها التعريب) إلى سلة المهملات، وتُزال من Steam. إن كان Steam مفتوحاً يُغلق لحظة "
                      "ثم يعود في الخلفية." if steam else
                      "تُنقل ملفات اللعبة (ومعها التعريب) إلى سلة المهملات، ويمكنك استرجاعها منها."))
    keep.toggled.connect(lambda *_: upd())
    upd()
    row = QtWidgets.QHBoxLayout()
    cancel = button("إلغاء", None, d.reject)
    ok = button("تأكيد", "danger", d.accept)
    row.addWidget(cancel, 1)
    row.addWidget(ok, 1)
    lay.addLayout(row)
    cancel.setDefault(True)
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return
    keep_ = keep.isChecked()
    if self.pages.currentIndex() in (4, PAGE_GAME_SETTINGS):  # لا تبقى صفحة لعبة لم تعد في المكتبة ولا يُرجع إليها
        self.go(0)
        self.game_path = None
    if not keep_:
        self.toast("جارٍ إلغاء تثبيت «%s»" % name, "تُنقل ملفاتها إلى سلة المهملات.")

    def done(st, msg, places=()):
        if st == "error":
            QtWidgets.QMessageBox.warning(self, "إلغاء التثبيت", msg)
        elif st == "steam":
            self.open_url(msg)
            self.toast("أُزيلت «%s» من المكتبة" % name, "أكمل إلغاء التثبيت في نافذة Steam.")
        elif st == "trashed":
            self.toast("🗑 أُلغي تثبيت «%s»" % name, "نُقلت ملفاتها إلى سلة المهملات.")
            self.storage_after_remove(name, places)
        else:
            self.toast("أُزيلت «%s» من المكتبة" % name, "ملفات اللعبة باقية في مكانها.")
        self.refresh_library()
        self.stores_populate()

    def job():  # إغلاق ستيم ونقل لعبة كبيرة إلى قرص آخر قد يطولان: لا تتجمد النافذة
        places = ()
        try:
            places = storage_of_game(e)
            r = uninstall_game(e, keep_files=keep_)
        except Exception as ex:  # noqa
            r = "error", friendly_error(ex)
        self.bridge.ui.emit(lambda: done(*r, places))
    threading.Thread(target=job, daemon=True).start()

def tmp_font_cycle_ui(self, p):
    try:
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            opts, cur = unity_tmp_font_options(p)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "خط TextMeshPro", friendly_error(ex))
        return
    dlg = QtWidgets.QDialog(self)
    dlg.setWindowTitle("اختيار خط TextMeshPro")
    dlg.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    dlg.resize(520, 440)
    v = QtWidgets.QVBoxLayout(dlg)
    lab = QtWidgets.QLabel("إن ظهرت مربعات بدل الحروف العربية، اختر خطاً ثم اقفل اللعبة وشغّلها من جديد.\n"
                           "✓ = المفعّل الآن.")
    lab.setWordWrap(True)
    v.addWidget(lab)
    lst = QtWidgets.QListWidget()
    for i, (c, d) in enumerate(opts):
        itw = QtWidgets.QListWidgetItem(("✓  " if c == cur else "     ") + "%d. %s" % (i + 1, d))
        itw.setData(QtCore.Qt.ItemDataRole.UserRole, c)
        itw.setToolTip(c)
        lst.addItem(itw)
        if c == cur:
            lst.setCurrentRow(i)
    if lst.currentRow() < 0:
        lst.setCurrentRow(0)
    v.addWidget(lst, 1)
    bb = QtWidgets.QDialogButtonBox()
    bb.addButton("تفعيل", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
    bb.addButton("إلغاء", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lst.itemDoubleClicked.connect(lambda *_: dlg.accept())
    v.addWidget(bb)
    if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted or not lst.currentItem():
        return
    choice = lst.currentItem().data(QtCore.Qt.ItemDataRole.UserRole)
    try:
        d = unity_tmp_font_set(p, choice)
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "خط TextMeshPro", friendly_error(ex))
        return
    QtWidgets.QMessageBox.information(
        self, "خط TextMeshPro",
        "فعّلت الآن:\n%s\n\nاقفل اللعبة إن كانت مفتوحة وشغّلها من جديد من البرنامج." % d)

def quit_app(self):
    msg = "إغلاق معرّب الألعاب؟"
    if self.busy:
        msg += "\n\nفيه تعريب يعمل الآن — يُحفظ ما تُرجم ويكمل من حيث وقف حين تفتح البرنامج."
    if sys.platform == "darwin" and steamwin_installed() and steamwin_game_open():
        msg += "\n\nلعبة تعمل عبر Steam الآن: تُغلق النافذة، ويُغلق البرنامج وSteam بعد أن تنهي اللعبة."
    if QtWidgets.QMessageBox.question(self, "إغلاق", msg) == QtWidgets.QMessageBox.StandardButton.Yes and self.close():
        QtWidgets.QApplication.quit()

def refine_toggle(self, p, on):
    lib_set(p, refine_on=bool(on))
    nm = (lib_get(p) or {}).get("name") or game_name(p)
    if not on:
        if p in self.refine_queue:
            self.refine_queue.remove(p)
        if self.refine_root == p:
            self.refine_stop.set()
        self.toast("أوقفت تحسين الترجمة لـ " + nm, "تبقى ترجمة Google الحالية كما هي.", "ok", (), 5000)
    else:
        ai = is_ai_provider(cfg.get("provider"))
        self.toast("فعّلت تحسين الترجمة لـ " + nm,
                   ("يبدأ في الخلفية بـ " + provider_spec(cfg.get("provider"))["name"]) if ai else
                   "اختر خدمة ذكاء اصطناعي من %s ليبدأ التحسين." % settings_path("translate"), "ok", (), 6000)
        QtCore.QTimer.singleShot(500, self.resume_refines)
    try:
        self.ops_refresh()
    except Exception:  # noqa
        pass

def live_tr_toggle(self, p, on):
    lib_set(p, live_tr=bool(on))
    try:
        live_apply_flag(p)
    except Exception:  # noqa
        pass
    running = p in self.running or p in (getattr(self, "ext_running", {}) or {})
    self.statusBar().showMessage(("🪄 فعّلت" if on else "⏸ أوقفت") + " الترجمة الاحتياطية أثناء اللعب لهذه اللعبة"
                                 + (" — تسري من التشغيل القادم" if running else ""), 8000)

def verify_ui(self, p):
    try:
        info, proj = load_project(p, Callbacks(log=lambda m: None, status=lambda m: None))
        items = verify_game(p, proj)
    except Exception as ex:  # noqa
        items = [("bad", "تعذر الفحص: %s" % ex)]
    worst, title = verify_verdict(lib_get(p) or {"path": p}, items)
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("فحص التعريب")
    box.setIcon({"warn": QtWidgets.QMessageBox.Icon.Warning, "bad": QtWidgets.QMessageBox.Icon.Critical}.get(
        worst, QtWidgets.QMessageBox.Icon.Information))
    box.setText(title)
    if worst != "none":
        box.setInformativeText(verify_summary(items))
    fix = None
    if worst in ("warn", "bad"):
        fix = box.addButton("إصلاح (متابعة التعريب / تحديث)", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("حسناً", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    box.exec()
    if fix is not None and box.clickedButton() is fix:
        self.start_job(p)

def set_game_runner(self, p, k):
    if k == "native":
        lib_set(p, native=None, runner=None)
        msg = "✔ ستعمل اللعبة أصلياً بدون Wine"
    else:
        lib_set(p, native=False, runner=k)
        msg = "✔ ستعمل اللعبة عبر " + runner_name(k, lib_get(p), cfg)
    self.statusBar().showMessage(msg, 6000)
    QtCore.QTimer.singleShot(0, lambda: self.game_path == p and self.open_game(p))

def set_play_state(self, p, state):
    """زر التشغيل بأسلوب GameHub: تشغيل ← جاري التشغيل… ← إنهاء اللعبة. ما دام ستيم يشغّل اللعبة لا يرجع لـ «العب»
    (إعادة بناء الصفحة وتحديث حالة المكتبة كانا يرجعانه)، ويبقى عليه نص الخطوة الحالية."""
    step = ""
    if state != "running" and p in getattr(self, "launching", ()):
        state, step = "starting", (getattr(self, "launch_wait", {}).get(p) or {}).get("text") or ""
    step = step and step + "…"
    bb = getattr(self, "big_play", None)  # الزر الكبير في وضع الشاشة الكبيرة
    if bb is not None:
        try:
            bb.setText({"running": " إنهاء اللعبة", "starting": step or " جارٍ التشغيل…"}.get(state, " العب"))
            bb.setIcon(make_icon("stop" if state == "running" else "play", colors["on_accent"], 28))
            bb.setEnabled(state != "starting" and os.path.exists(p))
        except RuntimeError:
            self.big_play = None
    b = getattr(self, "game_play", None)
    if b is None:
        return
    try:
        b.setProperty("pstate", state)
        if state == "running":
            b.setIcon(make_icon("stop", colors["on_accent"], 18))
            b.setText(" إنهاء اللعبة")
            b.setEnabled(True)
        elif state == "starting":
            b.setIcon(QtGui.QIcon())
            b.setText(step or "جارٍ التشغيل…")
            b.setEnabled(False)
        else:
            b.setIcon(make_icon("play", colors["on_accent"], 18))
            b.setText(" العب")  # بالعربية أو بلغتها الأصلية: يختارها السطر الذي فوق الزر
            b.setEnabled(os.path.exists(p))
    except RuntimeError:
        pass

def play_step(self, p, text):
    """أثناء «جاري التشغيل»: الزر يعرض الخطوة الحالية (ستيم يبدأ، مزامنة الحفظ السحابي…)."""
    if p in getattr(self, "launch_wait", {}):
        self.launch_wait[p]["text"] = text
    if self.game_path != p:
        return
    self.statusBar().showMessage("⏳ %s…" % text, 20000)
    for name in ("game_play", "big_play"):
        b = getattr(self, name, None)
        try:
            if b is not None and p in getattr(self, "launching", ()):
                b.setEnabled(False)
                b.setText(" %s…" % text if name == "big_play" else "%s…" % text)
        except RuntimeError:
            pass

def install_patch_ui(self, p, archive=None, saved=None, source=None):
    """تركيب باتش: نفكه، نعرض أين ستوضع ملفاته، نركّبه بنسخ احتياطية، ثم نعرّب الجديد تلقائياً.
    saved: سجل نسخته المحفوظة (إعادة تركيب). source: {site, url, official} إن نُزّل من صفحة."""
    if not archive:
        m = QtWidgets.QMenu(self)
        a_file = m.addAction("🗜  ملف باتش (zip / 7z / rar / exe / rpa)…")
        a_dir = m.addAction("📂  مجلد مفكوك…")
        pick = m.exec(QtGui.QCursor.pos())
        if pick is a_file:
            archive, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "اختر ملف الباتش", os.path.expanduser("~/Downloads"),
                "ملفات الباتش (*.zip *.7z *.rar *.exe *.rpa *.rpy *.rpyc);;كل الملفات (*)")
        elif pick is a_dir:
            archive = QtWidgets.QFileDialog.getExistingDirectory(
                self, "اختر مجلد الباتش", os.path.expanduser("~/Downloads"))
        else:
            return
    if not archive or not self.game_closed_ok(p):
        return
    guard = "" if (source or (saved or {}).get("src") or {}).get("official") else anti_cheat(p)
    if guard:
        QtWidgets.QMessageBox.information(self, "تركيب باتش", "في هذه اللعبة حماية ضد الغش (%s)، وتعديل ملفاتها قد يحظر حسابك. "
                                          "لا يركّب البرنامج عليها إلا باتش ناشرها." % guard)
        return
    e = lib_get(p) or {}
    name = os.path.basename(archive.rstrip("/")) if os.path.isdir(archive) else os.path.splitext(os.path.basename(archive))[0]
    name, source = (saved["name"], saved.get("src")) if saved else (name, source or patch_source("file", None))
    self.statusBar().showMessage("⏳ فك الباتش «%s»…" % name)

    def job():
        try:
            src = patch_unpack(archive)
            plan = patch_plan(p, src, e.get("engine"))
            res = (plan, None)
        except PatchNeedsRun as nr:  # الباتش برنامج يعدّل اللعبة بنفسه: يُشغَّل بدل أن يُفك
            self.bridge.ui.emit(lambda k=nr.kind: (self.statusBar().clearMessage(),  # nr يُمحى بعد except
                                                   self._patch_exe_run(p, archive, name, k, source, saved)))
            return
        except Exception as ex:  # noqa
            res = (None, ex)
        self.bridge.ui.emit(lambda: self._patch_confirm(p, name, *res, source, saved))
    threading.Thread(target=job, daemon=True).start()

def _patch_confirm(self, p, name, plan, err, source, saved=None):
    self.statusBar().clearMessage()
    if err is not None:
        QtWidgets.QMessageBox.warning(self, "تركيب باتش", "تعذر قراءة الباتش:\n" + friendly_error(err))
        return
    dest = os.path.relpath(plan["dest"], p)
    txt = ("سيُركّب «%s» في %s\n\n• %d ملف جديد\n• %d ملف سيُستبدل (تُحفظ نسخته وتقدر ترجعه بإزالة الباتش)"
           % (name, "مجلد اللعبة" if dest == "." else "مجلد «%s»" % dest, plan["new"], plan["replace"]))
    if plan["strip"]:
        txt += "\n\nملاحظة: تجاهلت المجلد الزائد «%s» في بداية الباتش." % plan["strip"].rstrip("/")
    if plan["ignored"]:
        txt += "\nملفات خارج محتوى الباتش لن تُركّب: %d" % len(plan["ignored"])
    mism = patch_version_mismatch(p, name)
    if mism:
        txt += ("\n\n⚠ اسم الباتش يذكر الإصدار %s، واللعبة عندك %s. باتش لإصدار آخر قد يوقف اللعبة"
                " أو يخلط حوارها، فتأكد أنه لهذا الإصدار." % mism)
    elif plan["score"] == 0 and plan["replace"] == 0 and not (
            {os.path.splitext(d)[1].lower() for _s, d in plan["files"]} <= set(PATCH_SINGLE)):
        txt += "\n\n⚠ ما لقيت ملفات مشتركة مع اللعبة. تأكد أن الباتش لهذه اللعبة."
    e = lib_get(p) or {}
    auto = e.get("engine") != "unity" and (e.get("done") or 0) > 0
    if auto:
        txt += "\n\nبعد التركيب أعرّب النصوص الجديدة تلقائياً."
    r = QtWidgets.QMessageBox.question(self, "تركيب باتش", txt)
    if r != QtWidgets.QMessageBox.StandardButton.Yes:
        return

    def job():
        try:
            if saved:
                patch_drop_old(p, saved["pid"])
            man = patch_install(p, plan, name, src_info=source)
            res = (man, None)
            if saved:
                patch_copy_set(p, saved["pid"], man["id"], off=None)
            else:
                try:  # نسخة محفوظة: إن مسحه تحديث اللعبة أو أُعيد تنزيلها يُعاد تركيبه بضغطة
                    patch_save_copy(p, plan, name, man["id"], src_info=source)
                except Exception as ex2:  # noqa
                    print("patch copy:", ex2)
        except Exception as ex:  # noqa
            res = (None, ex)

        def done():
            man, ex = res
            if ex is not None:
                QtWidgets.QMessageBox.warning(self, "تركيب باتش", "تعذر التركيب:\n" + friendly_error(ex))
                return
            self.statusBar().showMessage("✔ ركّبت الباتش «%s» (%d ملف)" % (name, len(man["files"])), 10000)
            if self.game_path == p:
                self.open_game(p)
            if auto:
                self.start_job(p)  # يكمل التعريب: الجديد فقط يُترجم، والقديم من الذاكرة
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def unsupported_offer(self, p, reason=None, partial=False):
    """لعبة لم يُعثر فيها على نصوص (أو نصوصها في صيغة/ضغط غير مدعوم): ترجمة الشاشة الآن + تقرير لدعمها.
    partial: عُرّب جزء (القوائم) وبقية النصوص لا نصلها — ترجمة الشاشة تكمل الباقي."""
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("تعريب جزئي" if partial else "تعذر التعريب العادي" if reason else "لم يُعثر على نصوص")
    box.setIcon(QtWidgets.QMessageBox.Icon.Information)
    box.setText(("عُرّب جزء من «%s»: %s." % (game_name(p), reason)) if partial else
                ("تعذر تعريب «%s» بالطريقة العادية: %s" % (game_name(p), reason)) if reason else
                "ما عرفت مكان نصوص «%s» — غالباً محركها غير مدعوم بعد." % game_name(p))
    box.setInformativeText("العبها مترجمة الآن بـ«ترجمة الشاشة»: يقرأ البرنامج النص من الشاشة ويعرض العربية "
                           "فوقه (%s للتشغيل والإيقاف).\nوأرسل تقريراً بقائمة ملفاتها (بدون ملفات اللعبة نفسها) "
                           "لنضيف دعم محركها." % screen_hotkey_text())
    scr = box.addButton("🖥 العب بترجمة الشاشة", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    send = box.addButton("📤 إرسال تقرير", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("لاحقاً", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is scr:
        lib_set(p, screen_tr=True)
        self.play(p)
    elif box.clickedButton() is send:
        self.report_ui(p)

def patch_copy_offer(self, p):
    """بعد التعريب: لعبة كان لها باتش محفوظ غير مركّب الآن (أُعيد تنزيلها) — نعرض تركيبه مرة في الجلسة."""
    asked = getattr(self, "_patch_offered", set())
    self._patch_offered = asked
    try:
        pend = [x["copy"] for x in patches_state(p) if x["state"] == "gone" and x["copy"] and x["id"] not in asked]
    except Exception:  # noqa
        return
    if not pend or self.busy:
        return
    m = pend[-1]
    for x in pend:
        asked.add(x.get("pid"))
    r = QtWidgets.QMessageBox.question(
        self, "باتش محفوظ",
        "«%s» كان مركّباً عليها الباتش «%s» (%s)، ومسحه تحديث اللعبة أو إعادة تنزيلها.\n\nأركّبه من النسخة المحفوظة؟"
        % ((lib_get(p) or {}).get("name") or game_name(p), m.get("name"),
           time.strftime("%Y-%m-%d", time.localtime(m.get("time") or 0))))
    if r == QtWidgets.QMessageBox.StandardButton.Yes:
        self.install_patch_ui(p, os.path.join(patch_copy_dir(p), m.get("zip", "")), saved=m)

def patch_copy_forget(self, p, m):
    if QtWidgets.QMessageBox.question(self, "باتش محفوظ", "أحذف النسخة المحفوظة من «%s»؟" % m.get("name")) \
            != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    d = patch_copy_dir(p)
    for n in (m.get("zip"), (m.get("pid") or "") + ".json"):
        try:
            os.remove(os.path.join(d, n))
        except OSError:
            pass
    self.open_game(p)

def patch_autofix(self, p, pats, engine):
    """باتش رُكّب سابقاً في مكان لا تقرأه اللعبة (نسخ الماك: الملفات داخل التطبيق): ننقله تلقائياً."""
    done_ids = getattr(self, "_patch_fixed", set())
    self._patch_fixed = done_ids
    todo = [pt for pt in pats if pt.get("id") not in done_ids]
    if not todo or p in getattr(self, "running", {}) or p in getattr(self, "ext_running", {}):
        return
    for pt in todo:
        done_ids.add(pt.get("id"))

    def job():
        fixed = []
        for pt in todo:
            try:
                if patch_misplaced(p, pt, engine):
                    patch_relocate(p, pt["id"], engine)
                    fixed.append(pt.get("name"))
            except Exception as ex:  # noqa
                print("patch relocate:", ex)
        if not fixed:
            return

        def done():
            self.statusBar().showMessage("✔ نقلت الباتش «%s» إلى داخل ملفات اللعبة (كان في مكان لا تقرأه)"
                                         % "، ".join(fixed), 15000)
            if self.game_path == p:
                self.open_game(p)
            e = lib_get(p) or {}
            if engine != "unity" and (e.get("done") or 0) > 0:
                self.start_job(p)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def _patch_exe_run(self, p, exe, name, kind, source, saved=None, size=None):
    """باتش ‎.exe‎ يعدّل ملفات اللعبة بنفسه: نشغّله على مجلدها (مباشرة على ويندوز، وعبر Proton / Wine / CrossOver
    على غيره)، بعد موافقة اللاعب. تسبقه دائماً نسخة احتياطية كاملة، تُختصر بعد انتهائه إلى أصول ما تغيّر فقط."""
    if size is None:  # حجم اللعبة في الخلفية (مجلدات كبيرة)
        threading.Thread(target=lambda: self.bridge.ui.emit(
            lambda s=dir_size(p): self._patch_exe_run(p, exe, name, kind, source, saved, s)), daemon=True).start()
        return
    e = lib_get(p) or {}
    rk = tool = None
    if os.name != "nt":
        rk, tool = pick_runner(e.get("runner") or cfg.get("win_runner", ""), e.get("runner_app") or cfg.get("win_runner_app"),
                               e.get("proton") or cfg.get("win_proton"))
        if not rk:
            if not self.choose_runner(p, False):
                return
            e = lib_get(p) or {}
            rk, tool = pick_runner(e.get("runner") or cfg.get("win_runner", ""),
                                   e.get("runner_app") or cfg.get("win_runner_app"), e.get("proton") or cfg.get("win_proton"))
            if not rk:
                return
    what = "برنامج تثبيت" if kind in ("inno", "nsis") else "برنامج باتش"
    via = "" if os.name == "nt" else " عبر " + runner_name(rk, e, cfg)
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("تركيب باتش")
    box.setIcon(QtWidgets.QMessageBox.Icon.Question)
    box.setText("«%s» %s يعدّل ملفات اللعبة بنفسه، فلا يُفك كأرشيف. سأشغّله%s على مجلد اللعبة." % (name, what, via))
    risk = "" if (source or {}).get("official") else \
        "⚠ هذا برنامج من مصدر غير رسمي، ويعمل على جهازك كأي برنامج. لا تشغّله إلا إن كنت تثق بمن نشره.\n\n"
    box.setInformativeText(
        "%sإن سألك عن مكان اللعبة فاختر:\n%s\n\nيأخذ البرنامج قبله نسخة احتياطية كاملة من اللعبة (%s)، "
        "ويُبقي منها بعد انتهائه أصول الملفات التي غيّرها، فتزيله متى شئت.%s" % (risk, p, fmt_size(size), (
            "\n\nنافذته تحتاج مؤشراً: استعمل اللمس أو لوحة اللمس. وإن لم تظهر فركّبه من وضع سطح المكتب." if gamescope_session() else "")))
    b_go = box.addButton("نسخة احتياطية ثم تشغيل", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    box.setDefaultButton(box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole))
    box.exec()
    if box.clickedButton() is not b_go or not self.game_closed_ok(p):
        return
    import shutil
    try:
        free = shutil.disk_usage(CACHE_DIR if os.path.isdir(CACHE_DIR) else os.path.expanduser("~")).free
    except OSError:
        free = None
    if free is not None and free < size * 1.1:
        QtWidgets.QMessageBox.warning(self, "تركيب باتش", "لا توجد مساحة كافية للنسخة الاحتياطية (تحتاج %s، المتاح %s). "
                                      "لا يُشغَّل الباتش بلا نسخة، لأن إزالته لا تكون إلا منها." % (fmt_size(size), fmt_size(free)))
        return
    self.statusBar().showMessage("⏳ نسخة احتياطية ثم تشغيل الباتش «%s»…" % name)
    self.patching[p] = (name, "نسخة احتياطية للعبة أولاً، ثم تُفتح نافذة الباتش.")
    self.patch_dl_tick()
    finished = threading.Event()

    def job():
        import shutil
        import subprocess
        full = staged = None
        redo = False  # نصوصها المعرّبة أُزيلت لأجل الباتش: تُعرَّب بعده ولو لم يكتمل
        try:
            if saved:
                redo = bool(patch_drop_old(p, saved["pid"]))
            redo = wolf_unpacked_drop(p) or redo
            if os.name != "nt":
                wolf_wine_softmode(p)  # يضبطه التشغيل عبر Wine: قبل اللقطة، وإلا حُسب من ملفات الباتش
            before = patch_snapshot(p)
            full = patch_full_backup(p)
            self.patching[p] = (name, "الباتش مفتوح الآن في نافذته. أكمل خطواته فيها.")
            self.bridge.ui.emit(self.patch_dl_tick)
            staged = os.path.join(p, os.path.basename(exe))  # بجانب ملفات اللعبة: أغلب الباتشات تبحث عنها حولها
            if os.path.exists(staged):
                staged = os.path.join(p, PATCH_STAGED + os.path.basename(exe))
            shutil.copy2(exe, staged)
            proc = subprocess.Popen([staged], cwd=p) if os.name == "nt" else run_windows_exe(staged, rk, tool, p)
            if proc is not None:
                proc.wait()
            else:  # يفتحه تطبيق آخر (GameHub / تطبيق مخصص): لا نعرف متى ينتهي فنسأل المستخدم
                self.bridge.ui.emit(lambda: (QtWidgets.QMessageBox.information(
                    self, "تركيب باتش", "اضغط «حسناً» بعد أن ينتهي الباتش «%s»." % name), finished.set()))
                finished.wait()
            os.remove(staged)
            staged = None
            man = patch_exe_finalize(p, before, name, full, src_info=source)
            full = None
            res = (man, None)
            if not man["files"]:
                pass
            elif saved:
                patch_copy_set(p, saved["pid"], man["id"], off=None)
            else:
                patch_save_exe_copy(p, man, exe, source)
        except Exception as ex:  # noqa
            res = (None, ex)
        finally:
            if staged:
                try:
                    os.remove(staged)
                except OSError:
                    pass
            if full:
                shutil.rmtree(full, ignore_errors=True)

        def done():
            self.statusBar().clearMessage()
            self.patching.pop(p, None)
            self.patch_dl_tick()
            man, ex = res
            en = lib_get(p) or {}
            again = (redo or man and man["files"]) and en.get("engine") != "unity" and (en.get("done") or 0) > 0
            if ex is not None:
                if again:
                    self.start_job(p)
                QtWidgets.QMessageBox.warning(self, "تركيب باتش", "تعذر تشغيل الباتش:\n" + friendly_error(ex))
                return
            n = len(man["files"])
            if not n:
                if self.game_path == p:
                    self.open_game(p)
                if again:
                    self.start_job(p)
                QtWidgets.QMessageBox.information(self, "تركيب باتش", "انتهى «%s» ولم يغيّر شيئاً في اللعبة، فلم يُركَّب. شغّله مرة أخرى، وأكمل خطوات نافذته "
                                                  "إلى آخرها، وإن سألك عن مكان اللعبة فاختر:\n%s" % (name, p))
                return
            self.statusBar().showMessage("✔ انتهى الباتش «%s»: %d ملف تغيّر" % (name, n), 10000)
            if self.game_path == p:
                self.open_game(p)
            if again:
                self.start_job(p)  # يكمل التعريب: الجديد فقط يُترجم
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def remove_patch_ui(self, p, pid, name):
    e = lib_get(p) or {}
    auto = e.get("engine") != "unity" and (e.get("done") or 0) > 0
    if QtWidgets.QMessageBox.question(
            self, "إزالة باتش", "إزالة الباتش «%s» وإرجاع ملفات اللعبة كما كانت قبله؟%s" % (
                name, "\n\nبعدها يُعرَّب ما رجع من نصوصها، وتبقى ترجماتك وتعديلاتك." if auto else "")) \
            != QtWidgets.QMessageBox.StandardButton.Yes or not self.game_closed_ok(p):
        return
    self.statusBar().showMessage("⏳ إزالة الباتش «%s»…" % name)

    def job():  # يقارن محتوى الملفات: دقيقة في الباتشات الكبيرة
        kept, err = [], None
        try:
            kept = patch_uninstall(p, pid)["kept"]
        except Exception as ex:  # noqa
            err = ex

        def done():
            self.statusBar().clearMessage()
            if err is not None:
                QtWidgets.QMessageBox.warning(self, "إزالة باتش", friendly_error(err))
            elif kept:
                QtWidgets.QMessageBox.information(
                    self, "إزالة باتش", "أزلت الباتش «%s».\n\nملفات تغيّرت بعد تركيبه (%d)، غالباً بتحديث اللعبة، فأبقيتها كما هي. "
                    "إرجاع نسختها القديمة قد يعطّل اللعبة." % (name, len(kept)))
            else:
                self.statusBar().showMessage("✔ أزلت الباتش «%s»" % name, 8000)
            if self.game_path == p:
                self.open_game(p)
            if auto and err is None:
                self.start_job(p)  # الملفات التي رجعت بلغتها: تُعرَّب من الذاكرة، ولا يُترجم إلا الجديد
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def watch_external(self, p, tries=0, max_tries=40):
    """لعبة يشغّلها GameHub/Steam: نتابع جلستها لنعرض «إنهاء اللعبة» ثم نعيد الزر بعد إغلاقها.
    ستيم لويندوز يحتاج أطول (يبدأ ستيم ثم اللعبة داخل Wine): max_tries=100 (5 دقائق)."""
    sess = self.sessions.get(p)
    if sess is not None and sess.proc is not None:
        return  # عملية شغّلناها نحن: يتابعها poll_running
    if sess is None:
        sess = GameSession(p, kind="external")

    def job():
        on = sess.alive()

        def done():
            try:
                if on:
                    if p not in self.sessions:
                        self.sessions[p] = sess
                        sess.t0 = time.time()
                        lib_set(p, last_played=time.time())
                    if self.game_path == p:
                        self.set_play_state(p, "running")
                    QtCore.QTimer.singleShot(3000, lambda: self.watch_external(p, 0, max_tries))
                elif self.sessions.get(p) is sess:  # انتهت اللعبة
                    del self.sessions[p]
                    session_close(sess)
                    self.wolf_session_done(p, sess.t0)
                    if self.game_path == p:
                        self.set_play_state(p, "idle")
                elif tries < max_tries:  # ما زالت تبدأ (GameHub يجهّزها): نعيد الفحص حتى دقيقتين
                    QtCore.QTimer.singleShot(3000, lambda: self.watch_external(p, tries + 1, max_tries))
                elif self.game_path == p:
                    self.set_play_state(p, "idle")
            except RuntimeError:
                pass
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def play_or_end(self, p):
    if self.launch_cancel(p):  # ستيم ما زال يشغّل اللعبة: الزر الآن «إلغاء»
        return
    sess = self.sessions.get(p)
    if sess is not None:
        if QtWidgets.QMessageBox.question(self, "إنهاء اللعبة", "إغلاق اللعبة الآن؟ احفظ تقدمك أولاً.") \
                != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        sess.user_quit = True
        sess.stop()
        return
    self.set_play_state(p, "starting")
    QtCore.QTimer.singleShot(50, lambda: self.play(p))
    # الألعاب التي يشغّلها Steam أو GameHub: نتابع عملية اللعبة نفسها
    how = find_launch(lib_get(p) or {"path": p}) or {}
    if how.get("kind") in ("gamehub", "steam"):
        QtCore.QTimer.singleShot(4000, lambda: self.watch_external(p))
    else:
        # تشغيل ما زال جارياً (ستيم لويندوز يبدأ ثم يشغّل اللعبة: 15–60 ثانية) يبقى «جاري التشغيل» بخطواته
        QtCore.QTimer.singleShot(6000, lambda: p not in self.running and p not in getattr(self, "launching", ())
                                 and self.game_path == p and self.set_play_state(p, "idle"))

def sync_running(self, p):
    """تحديث أزرار التشغيل في المكتبة وصفحة اللعبة."""
    on = p in self.running
    if p in self.sessions:
        threading.Thread(target=local_model_rest, daemon=True).start()
    self.lib_touch(p)
    try:
        if getattr(self, "game_path", None) == p and hasattr(self, "game_play"):
            self.set_play_state(p, "running" if on else "idle")
    except RuntimeError:
        pass

def fetch_cover(self, e):
    """يجلب غلاف لعبة طلب اللاعب تجديده."""
    p = e.get("path")
    lib_set(p, cover_tried=time.time())
    self.covers.net.put(p, lambda: find_cover(e, allow_net=True) and self.bridge.ui.emit(lambda: self.covers.renew(p)))


def lib_forget_missing(self, paths=None):
    """يزيل من المكتبة ألعاباً لم تعد مجلداتها موجودة (ذاكرة الترجمة تبقى فتعود لو أعدت تثبيتها)."""
    paths = paths or [x["path"] for x in lib_load() if x.get("path") and not os.path.exists(x["path"])]
    for q in paths:
        lib_remove(q)
    if paths:
        self.toast("أُزيلت %s من المكتبة" % ("«%s»" % game_name(paths[0]) if len(paths) == 1 else "%d ألعاب" % len(paths)),
                   "ترجمتها محفوظة: لو أعدت تثبيتها تعود معرّبة.")
    if self.pages.currentIndex() == 4:
        self.go(0)
    self.refresh_library()
