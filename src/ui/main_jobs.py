# @arabizer-part indent=8
# ================= تشغيل التعريب =================
def pick_folder(self):
    d = QtWidgets.QFileDialog.getExistingDirectory(self, "اختر مجلد اللعبة")
    if d:
        self.start_job(d)

def pick_file(self):
    f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر ملف تشغيل اللعبة", "",
                                                 "ملفات الألعاب (*.exe *.app *.x86_64 *.sh);;كل الملفات (*)")
    if f:
        self.start_job(f if f.endswith(".app") else os.path.dirname(f))

def need_key(self):
    p = cfg.get("provider", "google")
    sp = provider_spec(p)
    if (sp["key"] and not cfg.get("api_key", "").strip()) or (p == "custom" and not cfg.get("base_url")):
        QtWidgets.QMessageBox.warning(self, "إعداد مطلوب",
                                      "أدخل مفتاح %s في الإعدادات، أو اختر خدمة مجانية مثل Google أو Microsoft." % sp["name"])
        self.show_settings("translate")
        return True
    return False

def callbacks(self):
    b = self.bridge
    return Callbacks(log=b.log.emit, status=b.status.emit, progress=b.progress.emit, stage=b.stage.emit,
                     stop=self.stop)

def set_busy(self, busy):
    self.busy = busy
    for w in (self.save_btn,):  # الإضافة تبقى متاحة: تدخل قائمة الانتظار
        w.setEnabled(not busy)
    QtCore.QTimer.singleShot(0, self.gp_job_refresh)  # أزرار صفحة اللعبة (تعريب / قائمة الانتظار)

def game_closed_ok(self, p):
    """إن كانت اللعبة مفتوحة من البرنامج يعرض إغلاقها أولاً. يعيد True إن أمكن المتابعة."""
    why = self.store_files_busy(p)
    if why:
        QtWidgets.QMessageBox.information(self, "انتظر", why)
        return False
    key = next((k for k in self.running if os.path.abspath(k) == os.path.abspath(p)), None)
    if not key:
        return True
    proc = self.running[key][0]
    try:
        if proc.poll() is not None:
            return True
    except Exception:  # noqa
        return True
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("اللعبة مفتوحة")
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
    box.setText("اللعبة مفتوحة الآن.")
    box.setInformativeText("اللعبة تحفظ نصوصها في الذاكرة، فلن يظهر التغيير وقد يختلط عليها. "
                           "احفظ تقدمك داخل اللعبة ثم اضغط «أغلق اللعبة وتابع».")
    close = box.addButton("أغلق اللعبة وتابع", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    box.addButton("إلغاء", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is not close:
        return False
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:  # noqa
        try:
            proc.kill()
        except Exception:  # noqa
            pass
    return True

# ================= تحسين ترجمة لعبة بالذكاء الاصطناعي =================
def ai_refine_ask(self, p):
    provs = ai_providers_ready(cfg)
    if not provs:
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("تحسين الترجمة بالذكاء الاصطناعي")
        box.setIcon(QtWidgets.QMessageBox.Icon.Information)
        box.setText("يحتاج مفتاح خدمة ذكاء اصطناعي")
        box.setInformativeText("الذكاء الاصطناعي يترجم المشهد كاملاً: يعرف المتكلم ويطابق المذكر والمؤنث "
                               "ويثبّت الأسماء، فتطلع الجمل طبيعية أكثر من Google.\n\n"
                               "فيه خدمات بحصة مجانية يومية: Google Gemini وGroq وOpenRouter. "
                               "أضف مفتاح أي منها في الإعدادات (بدون تغيير خدمة الترجمة الأساسية) ثم ارجع هنا.\n\n"
                               "وبلا مفتاح: الصق النص بنفسك في محادثة مجانية مثل DeepSeek وانسخ ردها.")
        chat = box.addButton("عبر محادثة مجانية", QtWidgets.QMessageBox.ButtonRole.ActionRole)
        go = box.addButton("فتح الإعدادات", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        box.addButton("لاحقاً", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is go:
            self.show_settings("translate")
        elif box.clickedButton() is chat:
            self.chat_refine_open(p)
        return
    prov = provs[0]
    if len(provs) > 1:
        names = [provider_spec(x)["name"] for x in provs]
        pick, ok = QtWidgets.QInputDialog.getItem(self, "تحسين الترجمة", "الخدمة:", names, 0, False)
        if not ok:
            return
        prov = provs[names.index(pick)]
    try:
        srcs = self._refine_sources(p)
    except Exception as e:  # noqa
        QtWidgets.QMessageBox.warning(self, "تعذر", friendly_error(str(e)))
        return
    if not srcs:
        QtWidgets.QMessageBox.information(self, "تحسين الترجمة", "عرّب اللعبة أولاً، ثم حسّن ترجمتها.")
        return
    r = QtWidgets.QMessageBox.question(
        self, "تحسين الترجمة بالذكاء الاصطناعي",
        "سيعيد %s ترجمة %d نص من «%s» مشهداً مشهداً بالترتيب، في الخلفية وأنت تستخدم البرنامج أو تلعب.\n\n"
        "• الترجمة الحالية تبقى شغالة، وتُستبدل بالأحسن أولاً بأول (تظهر بعد إعادة تشغيل اللعبة).\n"
        "• تقدر توقفه وتكمله لاحقاً من نفس المكان.\n• يستهلك من حصة الخدمة اليومية.%s\n\nأبدأ؟"
        % (provider_spec(prov)["name"], len(srcs), game_name(p),
           "\n• إن نفد رصيدها أو رفضت جملة، يكمل بخدماتك الأخرى (ترتيبها في الإعدادات)."
           if len(refine_services(cfg, prov)) > 1 else ""))
    if r != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    self.refine_down.clear()  # بدأه اللاعب بنفسه: تُجرَّب خدمته الآن
    self.ai_refine_start(p, prov, srcs)


def _refine_sources(self, p):
    info, proj = load_project(p, Callbacks(log=lambda m: None, status=lambda m: None))
    mine = manual_load(p)  # ما كتبه اللاعب بيده لا يُحسَّن
    return [s for s in dict.fromkeys(proj.sources()) if proj.memory.get(s) and s not in mine]


def ai_refine_start(self, p, prov, srcs=None):
    """يبدأ تحسين ترجمة اللعبة في الخلفية (بلا أسئلة)."""
    if srcs is None:
        try:
            srcs = self._refine_sources(p)
        except Exception:  # noqa
            return False
    if not srcs:
        return False
    lib_set(p, refine_hint_off=None)
    drafts_save(p, drafts_load(p) | set(srcs))
    lib_set(p, refine_provider=prov, refine_on=True, refine_halt=None)
    self.refine_wait.pop(p, None)
    if p != self.refine_root:
        if p in self.refine_queue:
            self.refine_queue.remove(p)
        self.refine_queue.insert(0, p)
    self.statusBar().showMessage("✨ بدأ تحسين ترجمة %s في الخلفية" % game_name(p), 8000)
    self._next_refine()
    if getattr(self, "gp", None) and self.gp.get("root") == p:
        QtCore.QTimer.singleShot(300, lambda: self.quality_start(p, lib_get(p) or {}))
    return True


def after_machine_tr(self, rt, r):
    """بعد تعريب ناجح: سجّل خدمة الترجمة، وإن كانت آلية (Google) وعندك مفتاح ذكاء اصطناعي
    وفعّلت «حسّن تلقائياً» يبدأ التحسين وحده. يعيد True إن كانت الترجمة آلية ولم تُحسَّن."""
    try:
        if r.get("ok") and r.get("total"):
            lib_set(rt, tr_provider=cfg.get("provider") or "google")
        e = lib_get(rt) or {}
        if not machine_translated(e, cfg) or drafts_load(rt):
            return False
        provs = [x for x in ai_providers_ready(cfg) if x not in (cfg.get("ai_skip") or ())]
        if cfg.get("auto_refine") and provs:
            QtCore.QTimer.singleShot(1200, lambda: self.ai_refine_start(rt, provs[0]))
            return False
        return True
    except Exception:  # noqa
        return False

# ================= تعريب/تحديث عدة ألعاب ورا بعض =================
def batch_ui(self):
    if self.busy:
        QtWidgets.QMessageBox.information(self, "انتظر", "هناك عملية تعمل الآن.")
        return
    games = [g for g in lib_load() if g.get("path") and os.path.isdir(g["path"])]
    if not games:
        QtWidgets.QMessageBox.information(self, "تحديث الكل", "مكتبتك فارغة.")
        return
    d = QtWidgets.QDialog(self)
    d.setWindowTitle("تحديث / تعريب عدة ألعاب")
    d.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    d.resize(520, 560)
    lay = QtWidgets.QVBoxLayout(d)
    info = QtWidgets.QLabel("اختر الألعاب، وسيمرّ عليها البرنامج واحدة واحدة: يطبّق آخر الإصلاحات على المعرّبة "
                            "ويكمل تعريب غير المكتملة. ما تُرجم سابقاً لا يُعاد ترجمته، فتحديث لعبة معرّبة يأخذ ثواني.")
    info.setWordWrap(True)
    lay.addWidget(info)
    lst = QtWidgets.QListWidget()
    for g in games:
        tot, done = int(g.get("total") or 0), int(g.get("done") or 0)
        state = "معرّبة" if tot and done >= tot else ("%d%%" % (done * 100 // tot) if tot else "غير معرّبة")
        it = QtWidgets.QListWidgetItem("%s   —   %s" % (g.get("name") or game_name(g["path"]), state))
        it.setData(QtCore.Qt.ItemDataRole.UserRole, g["path"])
        # النقر على أي مكان في السطر يبدّل الاختيار (نديره بأنفسنا كي لا يتبدل مرتين)
        it.setFlags(it.flags() & ~QtCore.Qt.ItemFlag.ItemIsUserCheckable)
        # افتراضياً: الألعاب المعرّبة (90% فأكثر) فقط، فالتحديث سريع ولا يبدأ ترجمات طويلة
        it.setCheckState(QtCore.Qt.CheckState.Checked if tot and done * 10 >= tot * 9
                         else QtCore.Qt.CheckState.Unchecked)
        lst.addItem(it)

    def toggle(it):
        it.setCheckState(QtCore.Qt.CheckState.Unchecked if it.checkState() == QtCore.Qt.CheckState.Checked
                         else QtCore.Qt.CheckState.Checked)
    lst.itemClicked.connect(toggle)
    lay.addWidget(lst, 1)
    row = QtWidgets.QHBoxLayout()

    def set_all(state):
        for i in range(lst.count()):
            lst.item(i).setCheckState(state)
    b1 = QtWidgets.QPushButton("تحديد الكل")
    b1.clicked.connect(lambda: set_all(QtCore.Qt.CheckState.Checked))
    b2 = QtWidgets.QPushButton("إلغاء التحديد")
    b2.clicked.connect(lambda: set_all(QtCore.Qt.CheckState.Unchecked))
    row.addWidget(b1)
    row.addWidget(b2)
    row.addStretch(1)
    go = QtWidgets.QPushButton("ابدأ")
    go.setObjectName("accentPill")
    go.clicked.connect(d.accept)
    cancel = QtWidgets.QPushButton("إلغاء")
    cancel.clicked.connect(d.reject)
    row.addWidget(cancel)
    row.addWidget(go)
    lay.addLayout(row)
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return
    picked = [lst.item(i).data(QtCore.Qt.ItemDataRole.UserRole) for i in range(lst.count())
              if lst.item(i).checkState() == QtCore.Qt.CheckState.Checked]
    if not picked:
        return
    # الألعاب المفتوحة: نسأل مرة واحدة الآن بدل التوقف في المنتصف
    picked = [p for p in picked if self.game_closed_ok(p)]
    if not picked:
        return
    if self.need_key():
        return
    self.batch = list(picked)
    self.batch_total = len(picked)
    self.batch_results = []
    self.batch_next()

def arabize_all_parts(self, p):
    """لعبة بأجزاء (Futa Quest Part I/II/III): يعرّب كل الأجزاء الموجودة واحداً تلو الآخر.
    النصوص المشتركة بين الأجزاء تُترجم مرة واحدة (ذاكرة الترجمة)، فالأجزاء التالية أسرع."""
    parts = [x["path"] for x in lib_group_members(lib_get(p) or {}) if os.path.isdir(x.get("path") or "")]
    if len(parts) < 2:
        self.start_job(p)
        return
    parts = [q for q in parts if self.game_closed_ok(q)]
    if not parts or self.need_key():
        return
    if self.busy or getattr(self, "batch", None):  # عملية جارية: تنضم الأجزاء لقائمة الانتظار
        for q in parts:
            self.start_job(q)
        return
    self.batch = list(parts)
    self.batch_total = len(parts)
    self.batch_results = []
    self.statusBar().showMessage("🌐 تعريب كل الأجزاء (%d)…" % len(parts), 6000)
    self.batch_next()

def batch_next(self):
    if not getattr(self, "batch", None):
        self.batch_done()
        return
    if self.stop.is_set() and self.batch_results:
        self.batch = []
        self.batch_done()
        return
    folder = self.batch.pop(0)
    n = self.batch_total - len(self.batch)
    self.start_job(folder, batch_label="(%d من %d) " % (n, self.batch_total))

def batch_done(self):
    res = getattr(self, "batch_results", None)
    self.batch = None
    self.batch_results = None
    QtCore.QTimer.singleShot(1500, self.resume_refines)
    if not res:
        return
    ok = [r for r in res if r[1]]
    bad = [r for r in res if not r[1]]
    QtWidgets.QApplication.alert(self)
    lines = ["✔ " + r[0] for r in ok] + ["⚠ %s — %s" % (r[0], r[2]) for r in bad]
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("معرّب الألعاب")
    box.setIcon(QtWidgets.QMessageBox.Icon.Information if not bad else QtWidgets.QMessageBox.Icon.Warning)
    box.setText("<h3>انتهى: %d لعبة%s</h3>" % (len(ok), (" و%d بها مشكلة" % len(bad)) if bad else ""))
    box.setInformativeText("\n".join(lines[:40]))
    box.exec()

def game_updates_bg(self, only=None, settled=False):
    """يفحص في الخلفية الألعاب المعرّبة: إن تحدّثت ملفاتها يعيد تعريبها من الذاكرة (بلا ترجمة من الصفر).
    settled: التحديث انتهى فعلاً (فحص ستيم)، فلا ننتظر أن تهدأ الملفات."""
    if getattr(self, "_gupd_busy", False):
        return
    self._gupd_busy = True
    running = set(self.running) | set(getattr(self, "ext_running", {}) or {})
    ents = [e for e in lib_load() if e.get("path") and (only is None or e.get("path") in only)
            and (e.get("done") or e.get("updated")) and not e.get("restored") and not e.get("original")]
    every = [e for e in lib_load() if e.get("path") and (only is None or e["path"] in only) and e["path"] not in running]

    def job():
        hits = []
        try:
            for e in ents:
                p = e["path"]
                if p in running or not os.path.isdir(p):
                    continue
                if not os.path.isfile(os.path.join(p, BACKUP_DIR, FP_NAME)):
                    try:  # ألعاب عُرّبت قبل هذه الميزة: نأخذ بصمتها الآن كنقطة بداية
                        update_fp_save(p)
                    except Exception:  # noqa
                        pass
                    continue
                r = game_update_check(p)
                if r and (settled or not r["fresh"]):
                    hits.append((p, r))
        finally:
            self.bridge.ui.emit(lambda: self._game_updates_found(hits))
        self.patches_watch([e for e in every if os.path.isdir(e["path"])])
    threading.Thread(target=job, daemon=True).start()

def wine_base_bg(self):
    """يبني البيئة الأساسية لألعاب ويندوز في الخلفية (مرة لكل نسخة Wine). بلا نافذة: إشعار عند الجاهزية فقط."""
    r = builtin_ready()
    if getattr(self, "_wbase_busy", False) or not r or not wine_base_due(r[0]):
        return
    self._wbase_busy = True
    logp = os.path.join(CACHE_DIR, "logs", "wine_base.log")

    def job():
        res = None
        try:
            os.makedirs(os.path.dirname(logp), exist_ok=True)
            with open(logp, "w", encoding="utf-8") as lf:
                res = wine_base_build(r[0], None, lambda t: (lf.write(t + "\n"), lf.flush()))
                lf.write(json.dumps(res, ensure_ascii=False) + "\n")
        except Exception as ex:  # noqa
            wine_base_mark_failed(r[0], ex)
            print("wine base:", ex)

        def done():
            self._wbase_busy = False
            if res:
                self.toast("✔ بيئة ألعاب Windows جاهزة",
                           "مكونات Windows الشائعة (DirectX وVisual C++) مثبتة مسبقاً: ألعاب Windows الجديدة تعمل من أول مرة "
                           "بلا تنزيل قبل التشغيل.")
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()


def new_versions_bg(self, force=False):
    if getattr(self, "_nver_busy", False):
        return
    now = time.time()
    ents = [e for e in lib_load() if e.get("page_url") and os.path.isdir(e.get("path") or "")
            and ("f95zone.to" in e["page_url"] or ".itch.io/" in e["page_url"])
            and (force or now - (e.get("ver_chk") or 0) > 20 * 3600)]
    if not ents:
        return
    self._nver_busy = True

    def job():
        res = []
        for e in ents[:40]:
            try:
                res.append((e["path"], game_newer_version(e)))
            except Exception:  # noqa
                res.append((e["path"], None))
            time.sleep(1.5)

        def done():
            self._nver_busy = False
            changed = False
            for p, v in res:
                if v and v == (lib_get(p) or {}).get("ver_dismiss"):
                    v = None
                old = (lib_get(p) or {}).get("new_ver")
                lib_set(p, ver_chk=time.time(), new_ver=v)
                if v and v != old:
                    changed = True
                    self.statusBar().showMessage("⬆ نسخة جديدة من «%s»: v%s" % ((lib_get(p) or {}).get("name", game_name(p)), v), 10000)
                elif old and not v:
                    changed = True
            if len(res) == 1 and not res[0][1]:
                e1 = lib_get(res[0][0]) or {}
                self.statusBar().showMessage(
                    "✔ عندك آخر نسخة (v%s)" % installed_version(e1) if installed_version(e1)
                    else "⚠ ما عرفت رقم نسختك من اسم المجلد — ما أقدر أقارن", 8000)
            if changed:
                self.refresh_library()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def _game_updates_found(self, hits):
    self._gupd_busy = False
    seen = self.__dict__.setdefault("_gupd_seen", {})  # اللعبة ← التحديث الذي عولج: الفحص يتكرر كل 20 دقيقة، والبصمة لا
    changed = False                                    # تتجدد إلا بعد تعريب ناجح
    for p, r in hits:
        if p in self.running or p in (getattr(self, "job_root", None), self.chat_root) or p in self.jq or seen.get(p) == r["newest"]:
            continue
        seen[p] = r["newest"]
        changed = True
        game_update_adopt(p, r["files"])
        lib_set(p, outdated=time.time())
        auto = cfg.get("auto_rearabize", True) is not False
        self.statusBar().showMessage(
            ("⟳ «%s» تحدّثت — أعيد تعريبها من الذاكرة (الجديد فقط يُترجم)…" if auto else
             "⟳ «%s» تحدّثت بعد تعريبها. أعد تعريبها من صفحتها (الجديد فقط يُترجم).")
            % (lib_get(p) or {}).get("name", game_name(p)), 10000)
        if auto:
            self.start_job(p, batch_label="⟳ تحديث: ")
    if changed:
        self.refresh_library()

def start_job(self, folder, batch_label="", from_queue=False):
    if self.busy:
        if getattr(self, "job_root", None) and os.path.abspath(self.job_root) == os.path.abspath(folder):
            self.statusBar().showMessage("هذه اللعبة تُعرّب الآن.", 5000)
            return
        if folder not in self.jq:
            self.jq.append(folder)
        self.jq_paused.discard(folder)
        self.statusBar().showMessage("📋 أُضيفت %s إلى قائمة الانتظار (رقم %d)، وتبدأ بعد العملية الحالية."
                                     % (game_name(folder), self.jq.index(folder) + 1), 8000)
        self.ops_refresh()
        self.gp_job_refresh()
        return
    if not batch_label and not from_queue:  # أول تعريب للعبة: هل في المكتبة المشتركة تعريب جاهز لها؟
        asked = getattr(self, "_shared_asked", None)
        if asked is None:
            asked = self._shared_asked = set()
        k_ = os.path.abspath(folder)
        if k_ not in asked:
            asked.add(k_)
            try:
                offer = shared_should_offer(folder)
            except Exception:  # noqa
                offer = False
            if offer:
                self.shared_offer_then(folder, lambda: self.start_job(folder))
                return
    why = self.store_files_busy(folder)
    if why:
        self.statusBar().showMessage(why, 9000)
        return
    if orig_mode_on(folder):  # «بدون تعريب» مفعّل: نرجع التعريب أولاً ثم نكمل فوقه
        orig_mode_set(folder, False)
    if folder in self.jq:
        self.jq.remove(folder)
    self.jq_paused.discard(folder)
    self.job_from_queue = from_queue
    if not batch_label:
        if not self.game_closed_ok(folder):
            return
        if self.need_key():
            return
    self.pause_refine()
    self.pause_glossary()
    self.stop.clear()
    self.job_root, self.job_stage, self.job_prog, self.job_status = folder, 0, (0, 0), ""
    self.job_reset(folder)
    self.on_stage(0)
    self.set_busy(True)
    self.gp_job_refresh()
    cb = self.callbacks()
    snap = dict(cfg)

    def job():
        try:
            try:
                tr_local_carry(folder, self.bridge.log.emit)
            except Exception:  # noqa
                pass
            try:
                tr_sync_pull(folder, snap, self.bridge.log.emit)
            except Exception:  # noqa
                pass
            res = arabize_game(folder, snap, cb)
            try:  # فشل بلا تقرير من اللاعب: محرك غير معروف أو لا نصوص — يصل للمطوّر مرة لكل لعبة
                if isinstance(res, dict) and not res.get("ok") and not self.stop.is_set():
                    _i = res.get("info") or {}
                    _eng = _i.get("engine")
                    tel_game_problem("unknown_engine" if _eng == "custom" else "no_texts" if "نصوص" in
                                     (res.get("title") or "") else "arabize_failed",
                                     game_name(folder), _eng, res.get("title") or "",
                                     dict(tel_folder_shape(_i.get("root") or folder), label=_i.get("label")))
            except Exception:  # noqa
                pass
            if not self.stop.is_set():
                threading.Thread(target=lambda: tr_sync_push(folder, snap, self.bridge.log.emit),
                                 daemon=True).start()
            self.bridge.finished.emit(res)
        except Exception as e:  # noqa
            import traceback
            self.bridge.log.emit(traceback.format_exc())
            try:
                _inf = detect_game(folder)
            except Exception:  # noqa
                _inf = {}
            tel_capture_exc(*sys.exc_info(), tags={"kind": "arabize", "engine": _inf.get("engine"),
                                                   "game": os.path.basename(os.path.abspath(folder))})
            self.bridge.failed.emit(str(e))
    threading.Thread(target=job, daemon=True).start()

def job_reset(self, root):
    """بداية عملية: سجل جديد وآخر الجمل المترجمة (تُعرض في «العمليات»)."""
    self.job_log_root = root
    self.job_log.clear()
    self.job_total = 0
    self.stop.recent = collections.deque(maxlen=8)  # المترجم يضيف إليها كل دفعة وصلت (tr_recent_add)
    self.ops_log_sync()

def cancel(self):
    self.stop.set()
    if self.busy:
        self.on_status("يتوقف بعد الدفعة الحالية، وما تُرجم يُحفظ…")

def on_log(self, m):
    self.job_log.append(m)
    self.ops_log_sync(m)

def gp_job_refresh(self):
    """يعرض تقدم التعريب الجاري داخل صفحة اللعبة نفسها إذا كانت هي المفتوحة."""
    self.rail_job.sync()
    self.lib_touch(getattr(self, "job_root", None))  # «يُعرّب الآن 64٪» تحت غلافها
    g = getattr(self, "gp", None)
    if not g:
        return
    try:
        mine = self.busy and getattr(self, "job_root", None) and \
            os.path.abspath(self.job_root) == os.path.abspath(g["root"])
        self.gp_abtn_refresh(g, mine)
        total, done = g["total"], g["done"]
        g["qbox"].parentWidget().setVisible(not mine)
        if not mine:
            g["box"].hide()
            st, tone = game_status(lib_get(g["root"]) or {})
            g["bar"].setRange(0, max(total, 1))
            g["bar"].setValue(done if total else int(tone in ("ok", "info")))
            g["bar"].set_waiting(g["orig"])
            if g["orig"]:
                txt = "بنصها الأصلي، والتعريب محفوظ"
            elif total:
                txt = "معرّبة" if done >= total else "معرّبة %d٪" % (done * 100 // total)
            else:
                txt = {"plain": "لم تُعرّب بعد", "info": "تُعرّب أثناء اللعب"}.get(tone, st)
            g["big"].setText(txt)
            g["pct"].setText("{:,} من {}".format(done, ar_texts(total)) if total else "")
            self.gp_mid_sync(g)
            return
        g["box"].show()
        g["left"].hide()
        i = getattr(self, "job_stage", 0)
        g["stage"].setText("%s (%d من %d)" % (STAGES[min(i, len(STAGES) - 1)], i + 1, len(STAGES)))
        g["status"].setText(getattr(self, "job_status", "") or "")
        d, n = getattr(self, "job_prog", (0, 0))
        g["bar"].setRange(0, n or 0)  # شريط متحرك حتى يُعرف العدد
        g["bar"].setValue(d if n else 0)
        g["big"].setText("يُعرّب الآن" + (" %d٪" % (d * 100 // n) if n else ""))
        g["pct"].setText("{:,} من {}".format(d, ar_texts(n)) if n else "")
        self.gp_mid_sync(g)
    except RuntimeError:  # الصفحة أُغلقت
        self.gp = None

def on_status(self, m):
    self.job_status = m
    self.gp_job_refresh()

def on_stage(self, i):
    self.job_stage = i
    self.job_prog = (0, 0)
    self.job_status = ""
    self.gp_job_refresh()
    if i == 2:
        self.t0 = time.time()

def on_progress(self, d, n):
    if n <= 0:
        return
    self.job_prog = (d, n)
    if self.job_stage == 2:
        self.job_total = n
    self.gp_job_refresh()
    self.ops_refresh()

def _live_root(self):
    try:
        la = getattr(self, "launches", {}) or {}
        return max(la, key=lambda k: la[k]) if la else None
    except Exception:  # noqa
        return None

def _live_wrap(self):
    """طول السطر للترجمة أثناء اللعب: إعداد آخر لعبة شُغّلت من البرنامج، وإلا الإعداد العام."""
    try:
        la = getattr(self, "launches", {}) or {}
        if la:
            p = max(la, key=lambda k: la[k])
            w = int((lib_get(p) or {}).get("wrap") or 0)
            if w >= 12:
                return w
    except Exception:  # noqa
        pass
    return cfg_wrap(cfg)

def ambient(self, pm):
    """لون غلاف اللعبة تحت الماوس ينعكس بخفة على خلفية المكتبة (مثل Apple TV)."""
    if not cfg.get("ambient", False):
        return
    if pm is not None:
        try:
            k = pm.cacheKey()
            cache = self.__dict__.setdefault("_amb_cache", {})
            c = cache.get(k)
            if c is None:
                img = pm.scaled(8, 8, Qt.AspectRatioMode.IgnoreAspectRatio,
                                Qt.TransformationMode.SmoothTransformation).toImage()
                best, bs = None, -1
                for yy in range(8):
                    for xx in range(8):
                        cc = img.pixelColor(xx, yy)
                        sc = cc.hsvSaturation() * (cc.value() / 255.0)
                        if sc > bs:
                            best, bs = cc, sc
                c = QtGui.QColor.fromHsv(best.hsvHue(), min(200, max(90, best.hsvSaturation())), 230)
                cache[k] = c
            if c != getattr(self, "_amb_c", None):  # من غلاف إلى غلاف: التوهّج كامل أصلاً فلا حركة ترسم الصفحة، ويبقى
                self._amb_c = c                     # لون قديم حول الألعاب ولون جديد خلفها
                self.home_page.update()
        except Exception:  # noqa
            return
    an = getattr(self, "_amb_an", None)
    if an is None:
        an = self._amb_an = QtCore.QVariantAnimation(self)
        an.setEasingCurve(QtCore.QEasingCurve.Type.OutQuart)

        def st(v):
            self._amb_v = float(v)
            hp = getattr(self, "home_page", None)
            hp is not None and hp.update()
        an.valueChanged.connect(st)
    an.stop()
    an.setStartValue(float(getattr(self, "_amb_v", 0.0)))
    an.setEndValue(1.0 if pm is not None else 0.0)
    an.setDuration(450 if pm is not None else 700)
    an.start()

TOAST_MAX = 2  # أكثر من إشعارين متراصّين يغطي المحتوى (التعريب الجماعي كان يكدّس إشعاراً لكل لعبة)


def toast(self, title, body="", tone="ok", actions=(), ms=7000, group=None):
    """إشعار منبثق أسفل يسار النافذة (بعيداً عن الشريط الجانبي)، ويتراص إشعاران على الأكثر.
    group: إشعارات من نوع واحد (مثل «تم تعريب» في التعريب الجماعي) تُجمع في إشعار ملخّص واحد."""
    try:
        host = self.centralWidget()
        self._toasts = [x for x in getattr(self, "_toasts", []) if not getattr(x, "closing", True)]
        if group:
            prev = [x for x in self._toasts if getattr(x, "group", None) == group]
            names = []
            for x in prev:
                names += getattr(x, "names", [x.property("titleText") or ""])
                x.dismiss()
            if prev:
                names.append(title)
                n = len(names)
                title = {"arabized": "تم تعريب %d ألعاب" % n}.get(group, "%d إشعارات" % n)
                body = "، ".join(nm.replace("تم تعريب ", "") for nm in names[-3:]) + ("…" if n > 3 else "")
                actions = (("الترجمة", self.open_ops),)
                ms = max(ms, 9000)
            self._toasts = [x for x in self._toasts if not x.closing]
        while len(self._toasts) >= self.TOAST_MAX:  # الأقدم يُغلق (تفاصيله باقية في «العمليات»)
            self._toasts.pop(0).dismiss()
        t = Toast(host, title, body, tone, actions, ms)
        t.group = group
        t.setProperty("titleText", title)
        if group and prev:
            t.names = names
        self._toasts.append(t)
        t.adjustSize()
        QtWidgets.QApplication.alert(self)
        self._toast_layout(new=t)
        snd = getattr(qt_gui, "snd", None)
        if snd and tone == "ok" and ms:
            snd.play("chime")
    except Exception:  # noqa
        self.statusBar().showMessage(title + ("  —  " + body if body else ""), 10000)

def _toast_layout(self, new=None):
    host = self.centralWidget()
    try:
        live = [x for x in getattr(self, "_toasts", []) if not x.closing]
    except RuntimeError:
        live = []
    self._toasts = live
    y = host.height() - 20
    for t in reversed(live):
        y -= t.height()
        pos = QtCore.QPoint(24, y)
        if t is new:
            t.show_at(pos)
        else:
            t.glide(pos)
        y -= 10

def on_finished(self, r):
    _upd_old = (lib_get(r["info"]["root"]) or {}).get("upd_ask_old")
    if _upd_old:  # تحديث لعبة: بعد تعريب النسخة الجديدة نسأل عن القديمة
        lib_set(r["info"]["root"], upd_ask_old=None)
        QtCore.QTimer.singleShot(900, lambda rt=r["info"]["root"], o=_upd_old: self.game_update_ask_old(rt, o, r))
    if r.get("ok") and not self.stop.is_set():
        self.glossary_after_job(r["info"]["root"])
    QtCore.QTimer.singleShot(300, self._gp_reload_after_job)
    QtCore.QTimer.singleShot(1500, lambda rt=r["info"]["root"]: self.patch_copy_offer(rt))
    if r.get("ok") and game_mode_session():  # ستيم دك: لعبة من خارج Steam تُضاف لمكتبته مرة واحدة
        _e = lib_get(r["info"]["root"]) or {}
        if not _e.get("steam_shortcut") and not _e.get("appid") and not steam_appid_for(r["info"]["root"]):
            QtCore.QTimer.singleShot(2500, lambda rt=r["info"]["root"]: self.add_to_steam(rt))
    if not r.get("ok") and not r.get("proj") and "لم يُعثر" in (r.get("title") or ""):
        QtCore.QTimer.singleShot(600, lambda rt=r["info"]["root"]: self.unsupported_offer(rt))
    elif r.get("ok") and r.get("screen_offer") and not (lib_get(r["info"]["root"]) or {}).get("screen_tr"):
        QtCore.QTimer.singleShot(900, lambda rt=r["info"]["root"], w=r["screen_offer"][:200]:
                                 self.unsupported_offer(rt, w, partial=True))
    elif not r.get("ok") and not r.get("proj"):
        _why = re.search(r"(ضغط \S+[^\n]*?(غير مدعوم|%s)|مشفّر[^\n]*)" % NEEDS_WINDOWS, "%s\n%s" % (
            r.get("title") or "", r.get("message") or ""))
        if _why:  # النصوص موجودة لكن في أرشيف لا نستطيع فتحه هنا: ترجمة الشاشة تعمل الآن
            QtCore.QTimer.singleShot(600, lambda rt=r["info"]["root"], w=_why.group(0)[:160]:
                                     self.unsupported_offer(rt, w))
    if getattr(self, "batch_results", None) is not None:
        self.set_busy(False)
        _rt = r["info"]["root"]
        self.after_machine_tr(_rt, r)
        self.batch_results.append(((lib_get(_rt) or {}).get("name") or game_name(_rt), bool(r.get("ok")), r.get("title", "")))
        self.refresh_library()
        QtCore.QTimer.singleShot(400, self.batch_next)
        return
    self.set_busy(False)
    self.ops_done.insert(0, (r["info"]["root"], "تعريب", ("✔ " if r.get("ok") else "⚠ ") + r.get("title", ""),
                             time.time()))
    QtCore.QTimer.singleShot(1200, self.jq_next)
    if self.job_from_queue or (self.jq and not self.stop.is_set()):
        # عملية من قائمة الانتظار: لا نوقف القائمة بنافذة، نكتفي برسالة
        self.refresh_library()
        self.statusBar().showMessage(("✔ " if r.get("ok") else "⚠ ") + game_name(r["info"]["root"]) + ": " +
                                     r["title"], 15000)
        _rt = r["info"]["root"]
        _acts = [("▶  العب الآن", lambda rt=_rt: self.play(rt))] if r.get("ok") else []
        if r.get("ok") and self.after_machine_tr(_rt, r):
            _acts.append(("✨ حسّن الترجمة", lambda rt=_rt: self.ai_refine_ask(rt)))
        self.toast(("تم تعريب " if r.get("ok") else "تعذر تعريب ") + ((lib_get(_rt) or {}).get("name") or game_name(_rt)),
                   r.get("title", "").lstrip("✔ ").strip(), "ok" if r.get("ok") else "warn", _acts,
                   group="arabized" if r.get("ok") else None)
        QtCore.QTimer.singleShot(1500, self.resume_refines)
        self.ops_refresh()
        return
    if self.stop.is_set() and r.get("ok"):
        r["title"] = "■ أُوقف التعريب وحُفظ ما تُرجم"
        r["message"] = ("طُبّق على اللعبة ما تُرجم حتى الآن، والباقي يظهر بالإنجليزي.\n"
                        "للإكمال اضغط «متابعة التعريب / تحديث»، ويكمل من حيث توقف.\n\n") + r.get("message", "")
    QtCore.QTimer.singleShot(1500, self.resume_refines)
    self.refresh_library()
    if r.get("proj") is not None:
        self.load_into_editor(r["info"], r["proj"])
    if r.get("ok"):  # نجاح: إشعار منبثق أنيق بدل النافذة (التفاصيل بزر)
        _rt = r["info"]["root"]
        acts = [("▶  العب الآن", lambda rt=_rt: self.play(rt))]
        if self.after_machine_tr(_rt, r):  # ترجمة Google حرفية: أهم خطوة تالية هي تحسينها
            acts.append(("✨ حسّن الترجمة", lambda rt=_rt: self.ai_refine_ask(rt)))
        elif r.get("total"):
            acts.append(("✏️ مراجعة", lambda: self.go(1)))
        acts.append(("التفاصيل", lambda rr=dict(r): QtWidgets.QMessageBox.information(
            self, "معرّب الألعاب", "%s\n\n%s" % (rr.get("title", ""), rr.get("message", "")))))
        nm = (lib_get(_rt) or {}).get("name") or game_name(_rt)
        body = ("%s نص مترجم" % "{:,}".format(r["total"])) if r.get("total") else r.get("title", "")
        self.toast("تم تعريب " + nm, body, "ok", acts, 9000, group="arabized")
        return
    QtWidgets.QApplication.alert(self)
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("معرّب الألعاب")
    box.setText("<h3>%s</h3>" % r["title"])
    box.setInformativeText(r["message"])
    box.setIcon(QtWidgets.QMessageBox.Icon.Information if r.get("ok") else QtWidgets.QMessageBox.Icon.Warning)
    rev = None
    if r.get("ok") and r.get("total"):
        rev = box.addButton("✏️ مراجعة الترجمات", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("حسناً", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    box.exec()
    if rev is not None and box.clickedButton() is rev:
        self.go(1)

def _gp_reload_after_job(self):
    g = getattr(self, "gp", None)
    root = getattr(self, "job_root", None)
    self.job_root = None
    if g and root and getattr(self, "game_path", None) == g.get("root") and self.pages.currentIndex() == 4 and \
            os.path.abspath(root) == os.path.abspath(g["root"]):
        try:
            self.open_game(g["root"])
        except Exception:  # noqa
            pass
    else:
        self.gp_job_refresh()

def on_failed(self, msg):
    QtCore.QTimer.singleShot(300, self._gp_reload_after_job)
    root = getattr(self, "job_root", "") or ""
    name = (lib_get(root) or {}).get("name") or game_name(root)
    if getattr(self, "batch_results", None) is not None:
        self.set_busy(False)
        self.batch_results.append((name, False, msg[:120]))
        QtCore.QTimer.singleShot(400, self.batch_next)
        return
    self.set_busy(False)
    self.ops_done.insert(0, (root, "تعريب", "✘ " + msg, time.time()))
    QtCore.QTimer.singleShot(1200, self.jq_next)
    self.ops_refresh()
    if self.job_from_queue or self.jq:  # لا نوقف القائمة بنافذة: إشعار، والسبب باقٍ في «العمليات»
        self.toast("تعذر تعريب " + name, msg[:150], "bad", (("الترجمة", self.open_ops),), 12000)
        return
    box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Icon.Critical, "خطأ",
                                "حدث خطأ:\n%s\n\nانسخ التفاصيل وأرسلها لي إن تكرر." % msg, parent=self)
    box.setDetailedText("\n".join(self.job_log))
    box.exec()

def on_live(self, kind, text):
    if kind == "ok":
        self.live_n += 1
        self.live_lbl.setText("تعمل الآن: عُرّب %s أثناء اللعب." % ar_texts(self.live_n))
    else:
        self.live_lbl.setText(text[:120])
