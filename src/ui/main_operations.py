# @arabizer-part indent=8
# ---------- تحسين الترجمة السريعة بالنموذج المحلي في الخلفية ----------
# ================= صفحة العمليات (بأسلوب قسم التحميلات) =================
def build_ops_page(self):
    w = QtWidgets.QWidget()
    outer = QtWidgets.QVBoxLayout(w)
    outer.setContentsMargins(28, 22, 28, 18)
    head = QtWidgets.QHBoxLayout()
    head.addWidget(label("العمليات", "h1"))
    head.addStretch(1)
    self.ops_hold_cb = QtWidgets.QCheckBox("إيقاف التحسين بالذكاء الاصطناعي في الخلفية")
    self.ops_hold_cb.toggled.connect(lambda on: self.refine_set_hold(on))
    head.addWidget(self.ops_hold_cb)
    head.addWidget(button("➕ إضافة ألعاب للتعريب…", "pillBtn", self.ops_add_menu))
    outer.addLayout(head)
    sa = QtWidgets.QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QtWidgets.QWidget()
    inner.setObjectName("scrollBody")
    self.ops_v = QtWidgets.QVBoxLayout(inner)
    self.ops_v.setContentsMargins(4, 8, 6, 8)
    self.ops_v.setSpacing(10)
    sa.setWidget(inner)
    outer.addWidget(sa, 1)
    self.ops_page = w
    self.ops_sig = None
    self.ops_rows = {}
    t = QtCore.QTimer(w)
    t.timeout.connect(lambda: self.pages.currentIndex() == 5 and self.ops_page_refresh())
    t.start(1000)
    return w

def ops_items(self):
    """[(القسم، المفتاح، الجذر، النوع)] بالترتيب المعروض."""
    out = []
    if self.busy and getattr(self, "job_root", None):
        out.append(("run", ("job", self.job_root), self.job_root, "تعريب"))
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
    h = QtWidgets.QHBoxLayout()
    h.setContentsMargins(0, 14, 0, 2)
    h.setSpacing(12)
    h.addWidget(label(title, "secTitle"))
    if n:
        h.addWidget(label("(%d)" % n, "secCount"), 0, Qt.AlignmentFlag.AlignBottom)
    line = QtWidgets.QFrame()
    line.setObjectName("hline")
    line.setFixedHeight(1)
    h.addWidget(line, 1, Qt.AlignmentFlag.AlignVCenter)
    if extra is not None:
        h.addWidget(extra, 0, Qt.AlignmentFlag.AlignVCenter)
    return h

def ops_clear_done(self, i=None):
    """مسح المكتملة: عنصر واحد أو الكل (مثل «مسح» في قائمة التنزيلات)."""
    if i is None:
        self.ops_done.clear()
    elif 0 <= i < len(self.ops_done):
        del self.ops_done[i]
    self.ops_page_refresh(True)

def ops_row(self, sect, key, root, kind):
    card_ = QtWidgets.QFrame()
    card_.setObjectName("bigCard")
    h = QtWidgets.QHBoxLayout(card_)
    h.setContentsMargins(14, 10, 14, 10)
    h.setSpacing(14)
    art = WideArt(radius=10)
    art.setFixedSize(150, 70)
    e = lib_get(root) or {"path": root, "name": game_name(root)}
    try:
        art.set_image(find_wide(e, allow_net=False), e.get("name"))
    except Exception:  # noqa
        art.set_image(None, e.get("name"))
    h.addWidget(art)
    mid = QtWidgets.QVBoxLayout()
    mid.setSpacing(4)
    top = QtWidgets.QHBoxLayout()
    top.addWidget(label(e.get("name") or game_name(root), "cardTitle"))
    top.addWidget(pill(kind, "ok" if kind == "تعريب" else None))
    top.addStretch(1)
    mid.addLayout(top)
    info = label("", "muted")
    mid.addWidget(info)
    bar = QtWidgets.QProgressBar()
    bar.setTextVisible(False)
    bar.setFixedHeight(6)
    bar.setVisible(sect == "run")
    mid.addWidget(bar)
    h.addLayout(mid, 1)
    btns = QtWidgets.QHBoxLayout()
    btns.setSpacing(6)
    k0 = key[0]
    if k0 == "job":
        btns.addWidget(button("⏸ إيقاف مؤقت", None, lambda: (self.job_pause(), self.ops_page_refresh(True))))
        btns.addWidget(button("⏹ إيقاف", "danger", lambda: (self.cancel(), self.ops_page_refresh(True))))
    elif k0 == "ref":
        btns.addWidget(button("⏸ إيقاف مؤقت", None, lambda: (self.refine_pause_current(), self.ops_page_refresh(True))))
    elif k0 in ("jq", "rq"):
        paused = root in (self.jq_paused if k0 == "jq" else self.refine_paused)
        btns.addWidget(button("▶ استئناف" if paused else "⏸ إيقاف مؤقت", None,
                              lambda k0=k0, root=root: self.ops_toggle(k0, root)))
        btns.addWidget(button("⬆", None, lambda k0=k0, root=root: self.ops_move(k0, root, -1), "تقديم في القائمة"))
        btns.addWidget(button("⬇", None, lambda k0=k0, root=root: self.ops_move(k0, root, 1), "تأخير في القائمة"))
        btns.addWidget(button("إزالة", None, lambda k0=k0, root=root: self.ops_remove(k0, root)))
    else:
        btns.addWidget(button("فتح", None, lambda root=root: self.open_game(root)))
        x = button("✕", None, lambda i=key[1]: self.ops_clear_done(i), "إزالة من القائمة")
        x.setFixedWidth(40)
        btns.addWidget(x)
    h.addLayout(btns)
    card_._info, card_._bar, card_._key = info, bar, key
    return card_

def ops_page_refresh(self, force=False):
    items = self.ops_items()
    dls = self.dl_section_items()
    sig = [(s_, k) for s_, k, _, _ in items] + [("p", tuple(sorted(self.jq_paused)), tuple(sorted(self.refine_paused)))] + \
        [("dl", j["key"], j.get("status"), bool(j.get("update_ver")), j["key"] in self.dl_busy_ops,
          dl_archive_info(j)[0] if j.get("status") == "done" else None) for j in dls] + \
        [("chk", "check" in self.dl_busy_ops)]
    if force or sig != self.ops_sig:
        self.ops_sig = sig
        while self.ops_v.count():
            it = self.ops_v.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                lay = it.layout()
                while lay.count():
                    x = lay.takeAt(0)
                    if x.widget():
                        x.widget().deleteLater()
        self.ops_rows = {}
        if dls:  # التنزيلات أولاً (تظهر فقط إن حمّلت ألعاباً من المنصات)
            chk = button("⏳ جارٍ الفحص…" if "check" in self.dl_busy_ops else "⬆ فحص التحديثات", "pillBtn",
                         lambda: self.dl_check_updates_ui(), "هل لألعابك المحمّلة نسخ أحدث في itch.io / GOG؟")
            chk.setEnabled("check" not in self.dl_busy_ops)
            self.ops_v.addLayout(self.ops_section("التنزيلات", len(dls), chk))
            for j in dls:
                row = self.dl_row(j)
                self.ops_rows[("dl", j["key"])] = row
                self.ops_v.addWidget(row)
        names = {"run": "يعمل الآن", "queue": "قائمة الانتظار", "done": "المكتملة"}
        for sect in ("run", "queue", "done"):
            rows = [x for x in items if x[0] == sect]
            clr = None
            if sect == "done" and rows:
                clr = button("🧹  مسح المكتملة", "pillBtn", lambda: self.ops_clear_done(), "إزالة كل العمليات المكتملة من القائمة")
            self.ops_v.addLayout(self.ops_section(names[sect], len(rows), clr))
            if not rows:
                self.ops_v.addWidget(label({"run": "لا توجد عملية تعمل الآن.",
                                            "queue": "القائمة فارغة.",
                                            "done": "لا شيء بعد في هذه الجلسة."}[sect], "muted"))
            for s_, k, root, kind in rows:
                row = self.ops_row(s_, k, root, kind)
                self.ops_rows[k] = row
                self.ops_v.addWidget(row)
        self.ops_v.addStretch(1)
    self.ops_hold_cb.blockSignals(True)
    self.ops_hold_cb.setChecked(bool(self.refine_hold))
    self.ops_hold_cb.blockSignals(False)
    # تحديث النصوص والتقدم دون إعادة البناء
    for k, row in self.ops_rows.items():
        try:
            if k[0] == "dl":
                self.dl_row_tick(row)
            elif k[0] == "job":
                d, n = getattr(self, "job_prog", (0, 0))
                st = STAGES[min(getattr(self, "job_stage", 0), len(STAGES) - 1)]
                row._info.setText("%s%s" % (st, ("   %s / %s" % ("{:,}".format(d), "{:,}".format(n))) if n else ""))
                row._bar.setRange(0, n or 0)
                row._bar.setValue(d if n else 0)
            elif k[0] == "ref":
                ri = self.refine_info
                if ri:
                    _, _, how, d, n = ri
                    row._info.setText("تحسين %s   %s / %s" % (how, "{:,}".format(d), "{:,}".format(n)))
                    row._bar.setRange(0, n or 0)
                    row._bar.setValue(d)
            elif k[0] == "jq":
                b = list(getattr(self, "batch", None) or [])
                row._info.setText("⏸ موقوفة — اضغط «استئناف» لتعود للدور" if k[1] in self.jq_paused else
                                  ("ضمن «تحديث الكل»" if k[1] in b and k[1] not in self.jq else
                                   "⌛ في الانتظار — رقم %d" % (self.jq.index(k[1]) + 1 if k[1] in self.jq else 0)))
            elif k[0] == "rq":
                row._info.setText("⏸ موقوفة" if k[1] in self.refine_paused else
                                  ("⏸ التحسين موقوف كلياً" if self.refine_hold else
                                   ("⌛ تبدأ بعد انتهاء التعريب" if self.busy else "⌛ في الانتظار")))
            else:
                _, _, msg, t = self.ops_done[k[1]]
                row._info.setText("%s   •   %s" % (msg[:90], time.strftime("%H:%M", time.localtime(t))))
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
    if getattr(self, "ops_page", None) is not None and self.pages.currentIndex() == 5:
        try:
            self.ops_page_refresh()
        except RuntimeError:
            pass
    d = getattr(self, "ops_dlg", None)
    if d is not None:
        try:
            d.refresh()
        except RuntimeError:
            self.ops_dlg = None

def open_ops(self):
    self.go(5)
    return
    if self.ops_dlg is not None:
        try:
            self.ops_dlg.show()
            self.ops_dlg.raise_()
            self.ops_dlg.activateWindow()
            self.ops_dlg.refresh()
            return
        except RuntimeError:
            self.ops_dlg = None
    self.ops_dlg = OpsDialog(self)
    self.ops_dlg.show()

def resume_refines(self):
    if self.busy or self.refine_hold:
        return
    for e in lib_load():
        r = e.get("path")
        if e.get("restored") or e.get("original") or e.get("refine_on") is False:
            continue
        if not fast_first_enabled(cfg) and not e.get("refine_provider"):
            continue
        if r and os.path.exists(r) and drafts_load(r) and r not in self.refine_queue and r != self.refine_root:
            self.refine_queue.append(r)
    self._next_refine()

def pause_refine(self):
    if self.refine_root:
        if self.refine_root not in self.refine_queue:
            self.refine_queue.insert(0, self.refine_root)
        self.refine_stop.set()

def _next_refine(self):
    if self.refine_root or self.busy or not self.refine_queue or self.refine_hold:
        return
    root = next((r for r in self.refine_queue if r not in self.refine_paused), None)
    if not root:
        return
    self.refine_queue.remove(root)
    self.refine_root = root
    self.refine_stop = threading.Event()
    stop, snap = self.refine_stop, dict(cfg)
    name = (lib_get(root) or {}).get("name") or game_name(root)
    total = [len(drafts_load(root))]

    ep = (lib_get(root) or {}).get("refine_provider")
    how = ("بـ" + provider_spec(ep)["name"]) if ep else "بنموذجك المحلي"

    def prog(d, n):
        self.refine_info = (root, name, how, d, n)
        self.bridge.ui.emit(lambda: (self.refine_lbl.setText("✨ تحسين ترجمة %s %s: %d / %d" % (name, how, d, n)),
                                     self.refine_lbl.show()))
    cb = Callbacks(log=lambda m: None, status=lambda m: None, progress=prog, stop=stop)
    prog(0, total[0])

    def job():
        n, err = 0, None
        try:
            n = refine_game(root, snap, cb, stop)
        except Exception as ex:  # noqa
            err = str(ex)

        def done():
            self.refine_root = None
            self.refine_info = None
            self.refine_lbl.hide()
            self.ops_refresh()
            if err:
                self.statusBar().showMessage("تعذر تحسين ترجمة %s: %s" % (name, friendly_error(err)), 10000)
            elif n and not stop.is_set():
                self.ops_done.insert(0, (root, "تحسين", "✔ حُسّن %d نص %s" % (n, how), time.time()))
                self.statusBar().showMessage("✔ حُسّنت ترجمة %s %s (%d نص). أعد تشغيل اللعبة لترى التحسين." % (name, how, n), 15000)
                self.refresh_library()
                self.refine_share_ask(root, name)
            if not stop.is_set():
                QtCore.QTimer.singleShot(2000, self._next_refine)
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
    if it.get("engine") == "renpy" and os.path.exists(p):
        st = renpy_script_enabled(p)
        if st is True:
            t.addAction("⏸  إيقاف التعريب مؤقتاً", lambda *_: main.toggle_renpy_script(p, False))
        elif st is False:
            t.addAction("▶  إعادة تفعيل التعريب", lambda *_: main.toggle_renpy_script(p, True))
    if it.get("engine") in ("qsp", "unity", "renpy", "rpgmaker", "godot3", "godot4", "unreal"):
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
        r.addAction("🍷  اختيار تطبيق تشغيل لعبة ويندوز...", lambda *_: main.choose_runner(p, False))
        if "gamehub" in detect_runners():
            r.addAction("📥  إضافة اللعبة إلى GameHub يدوياً", lambda *_: main.add_to_gamehub(p, how["target"]))

    # ─── أدوات ───
    _ue = lib_get(p) or {}
    if _ue.get("new_ver") and game_update_source(_ue) and os.path.isdir(p) and not _ue.get("upd_key"):
        m.addAction("⬆  تحديث إلى v%s" % _ue["new_ver"], lambda *_: main.game_update_start(p))
    tl = m.addMenu("🛠  أدوات")
    if os.path.isdir(p):
        tl.addAction("📦  تركيب باتش…", lambda *_: main.install_patch_ui(p))
    tl.addAction("📂  فتح مجلد اللعبة", lambda *_: main.open_folder(p))
    if "f95zone.to" in (it.get("page_url") or "") or ".itch.io/" in (it.get("page_url") or ""):
        tl.addAction("⬆  فحص وجود نسخة جديدة", lambda *_: (lib_set(p, ver_chk=0, ver_dismiss=None),
                                                            main.statusBar().showMessage("⏳ أفحص صفحة اللعبة…", 5000),
                                                            main.new_versions_bg()))
    tl.addAction("📤  إنشاء تقرير مشكلة (أرسله لي)", lambda *_: main.report_ui(p))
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
    steam = bool((e.get("appid") or steam_info(p)[0]) and "steamapps" in os.path.abspath(p).split(os.sep))
    info = label("", "muted", True)
    info.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.addWidget(info)

    def upd():
        info.setText("تبقى ملفات اللعبة في مكانها، ويمكنك إضافتها للمكتبة مرة أخرى في أي وقت." if keep.isChecked() else
                     ("سيفتح Steam نافذة إلغاء التثبيت ويحذف ملفات اللعبة بنفسه." if steam else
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
    QtWidgets.QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        st, msg = uninstall_game(e, keep_files=keep.isChecked())
    finally:
        QtWidgets.QApplication.restoreOverrideCursor()
    if st == "error":
        QtWidgets.QMessageBox.warning(self, "إلغاء التثبيت", msg)
        return
    if st == "steam":
        self.open_url(msg)
        self.toast("أُزيلت «%s» من المكتبة" % name, "أكمل إلغاء التثبيت في نافذة Steam.")
    elif st == "trashed":
        self.toast("🗑 أُلغي تثبيت «%s»" % name, "نُقلت ملفاتها إلى سلة المهملات.")
    else:
        self.toast("أُزيلت «%s» من المكتبة" % name, "ملفات اللعبة باقية في مكانها.")
    if self.pages.currentIndex() == 4:
        self.go(0)
    self.refresh_library()
    if getattr(self, "stores_list", None) is not None:
        self.stores_populate()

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
    if QtWidgets.QMessageBox.question(self, "إغلاق", msg) == QtWidgets.QMessageBox.StandardButton.Yes:
        self.close()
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
                   "اختر خدمة ذكاء اصطناعي من الإعدادات ← الترجمة ليبدأ التحسين.", "ok", (), 6000)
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

def hover_open(self, btn, opener, delay=220):
    """يفتح قائمة الزر بمجرد مرور الماوس عليه، ويغلقها إذا ابتعد الماوس عنها وعن الزر."""
    main = self

    class _Hover(QtCore.QObject):
        def __init__(s):
            super().__init__(btn)
            s.t = QtCore.QTimer(s, singleShot=True, interval=delay)
            s.t.timeout.connect(s.fire)

        def eventFilter(s, obj, ev):
            k = ev.type()
            if k == QtCore.QEvent.Type.Enter:
                s.t.start()
            elif k in (QtCore.QEvent.Type.Leave, QtCore.QEvent.Type.MouseButtonPress):
                s.t.stop()
            return False

        def fire(s):
            try:
                if not btn.isVisible() or not btn.isEnabled() or not btn.underMouse():
                    return
            except RuntimeError:
                return
            if QtWidgets.QApplication.activePopupWidget() is not None or not main.isActiveWindow():
                return
            guard = QtCore.QTimer(btn, interval=150)
            miss = [0]

            def check():
                pop = QtWidgets.QApplication.activePopupWidget()
                if pop is None:
                    guard.stop()
                    guard.deleteLater()
                    return
                cur = QtGui.QCursor.pos()
                try:
                    inside = btn.rect().contains(btn.mapFromGlobal(cur))
                except RuntimeError:
                    inside = False
                for w in QtWidgets.QApplication.topLevelWidgets():
                    if isinstance(w, QtWidgets.QMenu) and w.isVisible() \
                            and w.frameGeometry().adjusted(-24, -24, 24, 24).contains(cur):
                        inside = True
                        break
                miss[0] = 0 if inside else miss[0] + 1
                if miss[0] >= 4:  # ~0.6 ثانية بعيد عن القائمة والزر
                    guard.stop()
                    while QtWidgets.QApplication.activePopupWidget() is not None:
                        QtWidgets.QApplication.activePopupWidget().close()
            guard.timeout.connect(check)
            guard.start()
            opener()

    h = _Hover()
    btn.installEventFilter(h)
    btn._hover_open = h
    return h

def verify_ui(self, p):
    try:
        info, proj = load_project(p, Callbacks(log=lambda m: None, status=lambda m: None))
        items = verify_game(p, proj)
    except Exception as ex:  # noqa
        items = [("bad", "تعذر الفحص: %s" % ex)]
    worst = "bad" if any(st == "bad" for st, _ in items) else ("warn" if any(st == "warn" for st, _ in items) else "ok")
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("فحص التعريب")
    box.setIcon({"ok": QtWidgets.QMessageBox.Icon.Information, "warn": QtWidgets.QMessageBox.Icon.Warning,
                 "bad": QtWidgets.QMessageBox.Icon.Critical}[worst])
    box.setText({"ok": "التعريب سليم ✔", "warn": "التعريب يعمل مع ملاحظات", "bad": "وجدت مشكلة تحتاج إصلاحاً"}[worst])
    box.setInformativeText(verify_summary(items))
    fix = None
    if worst != "ok":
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
    """زر التشغيل بأسلوب GameHub: تشغيل ← جاري التشغيل… ← إنهاء اللعبة."""
    bb = getattr(self, "big_play", None)  # الزر الكبير في وضع الشاشة الكبيرة
    if bb is not None:
        try:
            bb.setText({"running": "■  إنهاء اللعبة", "starting": "…  جاري التشغيل"}.get(state, "▶  العب"))
            bb.setEnabled(state != "starting" and os.path.exists(p))
        except RuntimeError:
            self.big_play = None
    b = getattr(self, "game_play", None)
    if b is None:
        return
    try:
        b.setProperty("pstate", state)
        if state == "running":
            b.setIcon(make_icon("stop", "#1A1A1C", 18))
            b.setText("  إنهاء اللعبة")
            b.setEnabled(True)
        elif state == "starting":
            b.setIcon(QtGui.QIcon())
            b.setText("جاري التشغيل…")
            b.setEnabled(False)
        else:
            b.setIcon(make_icon("play", "#1A1A1C", 18))
            try:  # لعبة معرّبة: «العب معرّبة» بدل «تشغيل» (زر التعريب يختفي)
                e_ = lib_get(p) or {}
                arab = game_status(e_)[1] in ("ok", "info") and not e_.get("original")
            except Exception:  # noqa
                arab = False
            b.setText("  العب معرّبة" if arab else "  تشغيل")
            b.setEnabled(os.path.exists(p))
        b.adjustSize()
        st = getattr(self, "game_stage", None)
        if st is not None:
            st.relayout_bar()
    except RuntimeError:
        pass

def install_patch_ui(self, p, archive=None, saved_name=None):
    """تركيب باتش: نفكه، نعرض أين ستوضع ملفاته، نركّبه بنسخ احتياطية، ثم نعرّب الجديد تلقائياً."""
    if not archive:
        m = QtWidgets.QMenu(self)
        a_file = m.addAction("🗜  ملف باتش (zip / 7z / rar / exe)…")
        a_dir = m.addAction("📂  مجلد مفكوك…")
        pick = m.exec(QtGui.QCursor.pos())
        if pick is a_file:
            archive, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "اختر ملف الباتش", os.path.expanduser("~/Downloads"),
                "ملفات الباتش (*.zip *.7z *.rar *.exe);;كل الملفات (*)")
        elif pick is a_dir:
            archive = QtWidgets.QFileDialog.getExistingDirectory(
                self, "اختر مجلد الباتش", os.path.expanduser("~/Downloads"))
        else:
            return
    if not archive or not self.game_closed_ok(p):
        return
    e = lib_get(p) or {}
    name = os.path.basename(archive.rstrip("/")) if os.path.isdir(archive) else os.path.splitext(os.path.basename(archive))[0]
    name = saved_name or name
    self.statusBar().showMessage("⏳ فك الباتش «%s»…" % name)

    def job():
        try:
            src = patch_unpack(archive)
            plan = patch_plan(p, src, e.get("engine"))
            res = (plan, None)
        except PatchNeedsRun as nr:  # الباتش برنامج يعدّل اللعبة بنفسه: يُشغَّل بدل أن يُفك
            self.bridge.ui.emit(lambda k=nr.kind: (self.statusBar().clearMessage(),  # nr يُمحى بعد except
                                                   self._patch_exe_run(p, archive, name, k)))
            return
        except Exception as ex:  # noqa
            res = (None, ex)
        self.bridge.ui.emit(lambda: self._patch_confirm(p, name, *res, from_copy=bool(saved_name)))
    threading.Thread(target=job, daemon=True).start()

def _patch_confirm(self, p, name, plan, err, from_copy=False):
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
    if plan["score"] == 0 and plan["replace"] == 0:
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
            man = patch_install(p, plan, name)
            res = (man, None)
            if not from_copy:
                try:  # نسخة محفوظة: إن حُذفت اللعبة وأُعيد تنزيلها يُعاد تركيبه بضغطة
                    patch_save_copy(p, plan, name, man["id"])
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
    box.setWindowTitle("تعريب جزئي" if partial else "تعذّر التعريب العادي" if reason else "لم يُعثر على نصوص")
    box.setIcon(QtWidgets.QMessageBox.Icon.Information)
    box.setText(("عُرّب جزء من «%s»: %s." % (game_name(p), reason)) if partial else
                ("تعذّر تعريب «%s» بالطريقة العادية: %s" % (game_name(p), reason)) if reason else
                "ما عرفت مكان نصوص «%s» — غالباً محركها غير مدعوم بعد." % game_name(p))
    box.setInformativeText("العبها مترجمة الآن بـ«ترجمة الشاشة»: يقرأ البرنامج النص من الشاشة ويعرض العربية "
                           "فوقه (%s للتشغيل والإيقاف).\nوأرسل تقريراً بقائمة ملفاتها (بدون ملفات اللعبة نفسها) "
                           "لنضيف دعم محركها." % screen_hotkey_text())
    scr = box.addButton("🖥 العب بترجمة الشاشة", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    send = box.addButton("📤 أرسل تقرير", QtWidgets.QMessageBox.ButtonRole.ActionRole)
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
        pend = [m for m, ok in patch_copies(p) if not ok and m.get("pid") not in asked]
    except Exception:  # noqa
        return
    if not pend or self.busy:
        return
    m = pend[-1]
    for x in pend:
        asked.add(x.get("pid"))
    r = QtWidgets.QMessageBox.question(
        self, "باتش محفوظ",
        "«%s» كان مركّباً عليها الباتش «%s» (%s)، وهو غير موجود الآن.\n\nأركّبه من النسخة المحفوظة؟"
        % ((lib_get(p) or {}).get("name") or game_name(p), m.get("name"),
           time.strftime("%Y-%m-%d", time.localtime(m.get("time") or 0))))
    if r == QtWidgets.QMessageBox.StandardButton.Yes:
        self.install_patch_ui(p, os.path.join(patch_copy_dir(p), m.get("zip", "")), saved_name=m.get("name"))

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

def _patch_exe_run(self, p, exe, name, kind, size=None):
    """باتش ‎.exe‎ يعدّل ملفات اللعبة بنفسه: نشغّله على مجلدها (مباشرة على ويندوز، وعبر Proton / Wine / CrossOver
    على غيره)، بعد سؤال المستخدم عن نسخة احتياطية كاملة (تُختصر بعد انتهائه إلى أصول ما تغيّر فقط)."""
    if size is None:  # حجم اللعبة في الخلفية (مجلدات كبيرة)
        threading.Thread(target=lambda: self.bridge.ui.emit(
            lambda s=dir_size(p): self._patch_exe_run(p, exe, name, kind, s)), daemon=True).start()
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
    box.setInformativeText(
        "إن سألك عن مكان اللعبة فاختر:\n%s\n\nنسخة احتياطية كاملة من اللعبة (%s) تمكّنك من إزالة الباتش لاحقاً؛ "
        "بعد انتهائه أحتفظ فقط بأصول الملفات التي غيّرها. بدونها لا يمكن إزالته إلا بإعادة تثبيت اللعبة."
        % (p, fmt_size(size)))
    b_bak = box.addButton("نسخة احتياطية ثم تشغيل", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    b_run = box.addButton("تشغيل بلا نسخة", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    backup = box.clickedButton() is b_bak
    if box.clickedButton() not in (b_bak, b_run) or not self.game_closed_ok(p):
        return
    if backup:
        import shutil
        try:
            free = shutil.disk_usage(CACHE_DIR if os.path.isdir(CACHE_DIR) else os.path.expanduser("~")).free
        except OSError:
            free = None
        if free is not None and free < size * 1.1:
            QtWidgets.QMessageBox.warning(self, "تركيب باتش", "لا توجد مساحة كافية للنسخة الاحتياطية (تحتاج %s، المتاح %s)."
                                          % (fmt_size(size), fmt_size(free)))
            return
    self.statusBar().showMessage("⏳ " + ("نسخة احتياطية ثم " if backup else "") + "تشغيل الباتش «%s»…" % name)
    finished = threading.Event()

    def job():
        import shutil
        import subprocess
        full = staged = None
        try:
            before = patch_snapshot(p)
            full = patch_full_backup(p) if backup else None
            staged = os.path.join(p, os.path.basename(exe))  # بجانب ملفات اللعبة: أغلب الباتشات تبحث عنها حولها
            if os.path.exists(staged):
                staged = os.path.join(p, "_arabizer_patch_" + os.path.basename(exe))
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
            man = patch_exe_finalize(p, before, name, full)
            full = None
            res = (man, None)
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
            man, ex = res
            if ex is not None:
                QtWidgets.QMessageBox.warning(self, "تركيب باتش", "تعذر تشغيل الباتش:\n" + friendly_error(ex))
                return
            n = len(man["files"])
            self.statusBar().showMessage("✔ انتهى الباتش «%s»: %d ملف تغيّر%s" % (
                name, n, "" if backup else " (بلا نسخة احتياطية)"), 10000)
            if self.game_path == p:
                self.open_game(p)
            en = lib_get(p) or {}
            if n and en.get("engine") != "unity" and (en.get("done") or 0) > 0:
                self.start_job(p)  # يكمل التعريب: الجديد فقط يُترجم
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def remove_patch_ui(self, p, pid, name):
    if QtWidgets.QMessageBox.question(
            self, "إزالة باتش", "إزالة الباتش «%s» وإرجاع ملفات اللعبة كما كانت قبله؟" % name) \
            != QtWidgets.QMessageBox.StandardButton.Yes or not self.game_closed_ok(p):
        return
    try:
        patch_uninstall(p, pid)
        self.statusBar().showMessage("✔ أزلت الباتش «%s»" % name, 8000)
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "إزالة باتش", friendly_error(ex))
    if self.game_path == p:
        self.open_game(p)

def watch_external(self, p, tries=0):
    """لعبة يشغّلها GameHub/Steam: نتابع عمليتها لنعرض «إنهاء اللعبة» ثم نعيد الزر بعد إغلاقها."""
    if not hasattr(self, "ext_running"):
        self.ext_running = {}

    def job():
        pids = external_game_pids(p)

        def done():
            try:
                if pids:
                    first = p not in self.ext_running
                    self.ext_running[p] = pids
                    if first:
                        lib_set(p, last_played=time.time())
                        self.ext_t0 = getattr(self, "ext_t0", {})
                        self.ext_t0[p] = time.time()
                    if self.game_path == p:
                        self.set_play_state(p, "running")
                    QtCore.QTimer.singleShot(3000, lambda: self.watch_external(p, 0))
                elif p in self.ext_running:  # انتهت اللعبة
                    del self.ext_running[p]
                    t0 = getattr(self, "ext_t0", {}).pop(p, None)
                    if t0:
                        e = lib_get(p) or {}
                        lib_set(p, playtime=(e.get("playtime") or 0) + (time.time() - t0), last_played=time.time())
                    if self.game_path == p:
                        self.set_play_state(p, "idle")
                elif tries < 40:  # ما زالت تبدأ (GameHub يجهّزها): نعيد الفحص حتى دقيقتين
                    QtCore.QTimer.singleShot(3000, lambda: self.watch_external(p, tries + 1))
                elif self.game_path == p:
                    self.set_play_state(p, "idle")
            except RuntimeError:
                pass
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def play_or_end(self, p):
    ext = getattr(self, "ext_running", {}).get(p)
    if ext:
        if QtWidgets.QMessageBox.question(self, "إنهاء اللعبة", "إغلاق اللعبة الآن؟ احفظ تقدمك أولاً.") \
                != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        import signal
        for pid in ext:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        return
    if p in self.running:
        proc = self.running[p][0]
        if QtWidgets.QMessageBox.question(self, "إنهاء اللعبة", "إغلاق اللعبة الآن؟ احفظ تقدمك أولاً.") \
                != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            proc.terminate()
        except Exception:  # noqa
            pass
        return
    self.set_play_state(p, "starting")
    QtCore.QTimer.singleShot(50, lambda: self.play(p))
    # الألعاب التي يشغّلها Steam أو GameHub: نتابع عملية اللعبة نفسها
    how = find_launch(lib_get(p) or {"path": p}) or {}
    if how.get("kind") in ("gamehub", "steam"):
        QtCore.QTimer.singleShot(4000, lambda: self.watch_external(p))
    else:
        QtCore.QTimer.singleShot(6000, lambda: p not in self.running and self.game_path == p
                                 and self.set_play_state(p, "idle"))

def sync_running(self, p):
    """تحديث أزرار التشغيل في المكتبة وصفحة اللعبة."""
    on = p in self.running
    if p in self.tiles:
        self.tiles[p].set_running(on)
    try:
        if getattr(self, "game_path", None) == p and hasattr(self, "game_play"):
            self.set_play_state(p, "running" if on else "idle")
        if getattr(self, "hero_path", None) == p:
            self.hero_play.setText("●  قيد التشغيل" if on else "▶  تشغيل")
            self.hero_play.setEnabled(not on)
    except RuntimeError:
        pass

def fetch_cover(self, e):
    p = e.get("path")
    lib_set(p, cover_tried=time.time())

    def job():
        c = find_cover(e, allow_net=True)
        if c:
            self.bridge.ui.emit(lambda: self.tiles.get(p) and self.tiles[p].set_cover(find_wide(e, allow_net=False) or c))
    threading.Thread(target=job, daemon=True).start()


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
