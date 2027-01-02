# @arabizer-part indent=8
# ================= المكتبة: إجراءات =================
def open_folder(self, p):
    QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(p))

def restore(self, p, anchor=None):
    """قائمة: إزالة (مع حفظ الترجمات) / استعادة التعريب المحفوظ / إزالة كاملة بلا تعريب تلقائي."""
    e = lib_get(p) or {}
    mpath = tr_memory_path(p)
    saved = len(tr_load(mpath)) if os.path.isfile(mpath) else 0
    arabized = bool(find_backups(p) or os.path.exists(os.path.join(p, BACKUP_DIR))) and not e.get("restored")
    m = QtWidgets.QMenu(self)
    a_keep = m.addAction("↩  إزالة التعريب — وأحتفظ بالترجمات")
    a_keep.setEnabled(arabized)
    a_back = m.addAction("🔁  استعادة التعريب المحفوظ" + ("  (%d ترجمة)" % saved if saved else ""))
    a_back.setEnabled(saved > 0)
    m.addSeparator()
    a_full = m.addAction("🗑  إزالة كاملة — وحذف الترجمات المحفوظة")
    a_full.setEnabled(arabized or saved > 0)
    try:
        pos = anchor.mapToGlobal(QtCore.QPoint(0, anchor.height() + 4)) if anchor is not None else QtGui.QCursor.pos()
    except RuntimeError:
        pos = QtGui.QCursor.pos()
    pick = m.exec(pos)
    if pick is None:
        return
    if pick is a_back:
        lib_set(p, restored=False)
        self.statusBar().showMessage("🔁 أستعيد التعريب من الترجمات المحفوظة (بدون ترجمة جديدة)…", 8000)
        self.start_job(p)
        return
    if pick is a_full:
        if QtWidgets.QMessageBox.question(
                self, "إزالة كاملة",
                "ترجع ملفات «%s» الأصلية، وتُحذف كل ترجماتها المحفوظة (%d) من هذا الجهاز.\n\n"
                "لن يبدأ التعريب تلقائياً، وحين تعرّبها لاحقاً تُترجم من الصفر.\n\nمتابعة؟"
                % (game_name(p), saved)) != QtWidgets.QMessageBox.StandardButton.Yes:
            return

    class _B:  # توافق مع بقية الدالة
        def __init__(self, full):
            self.full = full
    box = _B(pick is a_full)
    keep, full = (None, box) if box.full else (box, None)
    box.clickedButton = lambda: full if box.full else keep
    if self.busy:
        QtWidgets.QMessageBox.information(self, "انتظر", "هناك عملية تعمل الآن.")
        return
    if not self.game_closed_ok(p):
        return
    if p in self.refine_queue:
        self.refine_queue.remove(p)
    lib_set(p, restored=True)  # يمنع التحسين في الخلفية من الكتابة فوق الأصل
    if self.refine_root == p:
        self.refine_stop.set()
        self.statusBar().showMessage("جارٍ إيقاف تحسين الترجمة قبل الإزالة...", 5000)
        which = "full" if box.clickedButton() is full else "keep"
        QtCore.QTimer.singleShot(500, lambda: self._restore_after_refine(p, which, 0))
        return
    self._do_restore(p, box.clickedButton() is full)

def _restore_after_refine(self, p, which, tries):
    if self.refine_root == p and tries < 120:
        QtCore.QTimer.singleShot(500, lambda: self._restore_after_refine(p, which, tries + 1))
        return
    self._do_restore(p, which == "full")

def _do_restore(self, p, is_full):
    if orig_mode_on(p):  # «بدون تعريب» مفعّل: نرجع الملفات لمكانها أولاً ثم نزيل التعريب كالعادة
        orig_mode_set(p, False)
    try:
        n = restore_original(p) if (find_backups(p) or os.path.exists(os.path.join(p, BACKUP_DIR))) else 0
    except RestoreBlocked as ex:
        lib_set(p, restored=False)  # التعريب ما زال على اللعبة
        QtWidgets.QMessageBox.warning(self, "تعذرت إزالة التعريب", str(ex))
        if ex.mac_app:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl(
                "x-apple.systempreferences:com.apple.preference.security?Privacy_AppBundles"))
        return
    if is_full:
        forget_translations(p)
        # لا نجلب ترجمات أجهزتك الأخرى في التعريب القادم: أردتها من الصفر
        lib_set(p, done=0, total=0, restored=True, updated=None, arabized_at=None, tr_fresh=True)
        self.statusBar().showMessage("✔ أُزيل التعريب وحُذفت الترجمات المحفوظة (%d ملف أصلي)." % n, 10000)
        self.refresh_library()
        QtWidgets.QMessageBox.information(
            self, "إزالة كاملة", "رجعت اللعبة لأصلها (%d ملف) وحُذفت ترجماتها.\n\n"
            "اضغط «متابعة التعريب» متى أردت لتعريبها من الصفر." % n)
        return
    lib_set(p, done=0, restored=True, arabized_at=None)
    if RESTORE_DIRTY:
        e = lib_get(p) or {}
        how = ("في Steam: كليك يمين على اللعبة ← الخصائص ← الملفات المثبتة ← «التحقق من سلامة ملفات اللعبة»."
               if e.get("source") == "Steam" or "steamapps" in p else
               "أعد تنزيل اللعبة أو انسخ ملفاتها الأصلية من جديد.")
        QtWidgets.QMessageBox.warning(self, "الأصل غير سليم",
                                      "أُرجعت %d ملف، لكن %d منها ما زال فيه نص عربي، لأن نسخته الاحتياطية "
                                      "حُفظت بعد التعريب.\n\nلإرجاع الأصل الإنجليزي:\n%s\n\n"
                                      "بعدها يمكنك تعريبها من جديد بأمان." % (n, len(RESTORE_DIRTY), how))
    else:
        QtWidgets.QMessageBox.information(self, "تم", "تم استرجاع اللعبة الأصلية (%d ملف).\n"
                                          "بقيت اللعبة في مكتبتك؛ اضغط «متابعة التعريب» لإعادة تعريبها متى شئت." % n)
    self.refresh_library()

def open_flags(self, p):
    self.open_editor(p)
    if getattr(self, "info", None) and os.path.abspath(self.info["root"]) == os.path.abspath(p):
        if not self.flags:
            QtWidgets.QMessageBox.information(
                self, "الجمل المُبلّغ عنها",
                "ما فيه جمل مُبلّغ عنها في هذه اللعبة.\n\nأثناء اللعب، اضغط F8 على أي جملة ترجمتها غلط "
                "(Ren'Py وRPG Maker)، وتظهر هنا لتعدّلها.")
        self.ed_filter("look")

def open_editor(self, p):
    try:
        info, proj = load_project(p, self.callbacks())
    except Exception as e:  # noqa
        QtWidgets.QMessageBox.warning(self, "خطأ", str(e))
        return
    self.load_into_editor(info, proj)
    self.go(1)

# ================= المحرر: منطق =================
def load_into_editor(self, info, proj):
    self.info, self.proj = info, proj
    try:
        self.flags = set(collect_flags(info["root"], info, proj)) if info else set()
    except Exception:  # noqa
        self.flags = set()
    self.model.flagged = self.flags
    self.model.refused = refused_load(info["root"]) if info else set()
    self.model.softened = softened_load(info["root"], proj.memory) if info and cfg.get("faithful", True) is not False else set()
    self._mem0 = dict(proj.memory)  # لنعرف ما عدّله المستخدم بيده (التصحيحات اليدوية تُحفظ وتُشارك)
    self.model.mem0 = self._mem0
    self.model.manual = manual_load(info["root"]) if info else {}
    self.model.load(proj.sources(), proj.memory)
    has = bool(proj.sources())
    self.empty_ed.setVisible(not has)
    for w_ in (self.ed_split, self.ed_bar, self.search):
        w_.setVisible(has)
    self.dirty = False
    self.gloss_side_refresh()
    self.ed_filter("all")

def update_stats(self):
    total, look, edited, none = self.model.counts()
    for k, n in (("all", total), ("look", look), ("edited", edited), ("none", none)):
        self.ed_tabs[k].set_count(n)
    root = self.info["root"] if self.info else ""
    self.ed_title.setText("%s، %s" % ((lib_get(root) or {}).get("name") or game_name(root),
                                      "عدّلت %s حتى الآن" % ar_n(edited, "جملة واحدة", "جملتين", "جمل", "جملة") if edited
                                      else "كل جملة تعدّلها تبقى كما كتبتها") if total else "صحّح جملة، وتثبت في اللعبة كما كتبتها")
    shown = self.fmodel.rowCount()
    self.ed_retr.setVisible(bool(none if self.fmodel.mode == "none" else look))
    self.save_btn.setVisible(bool(self.dirty and total))
    self.table.setVisible(shown > 0)
    self.ed_card.setVisible(shown > 0)
    self.empty_find.setVisible(bool(total) and shown == 0)

def mark_dirty(self):
    self.dirty = True
    self.update_stats()

def ask_save(self):
    r = QtWidgets.QMessageBox.question(self, "تعديلات غير محفوظة", "حفظ تعديلاتك على اللعبة الآن؟")
    if r == QtWidgets.QMessageBox.StandardButton.Yes:
        self.save_to_game()
    else:
        self.dirty = False
        self.update_stats()

def selected_sources(self):
    rows = {self.fmodel.mapToSource(i).row() for i in self.table.selectionModel().selectedRows()}
    return [self.model.rows[r] for r in sorted(rows)]

def on_row(self, cur, prev):
    if not cur.isValid():
        return
    s = self.model.rows[self.fmodel.mapToSource(cur).row()]
    self.d_src.setPlainText(s)
    self.d_tr.setPlainText(self.proj.memory.get(s, ""))
    toks = self.model.tokens(s)
    gl = [t for t, _ in cfg.get("glossary", []) if t and re.search(r"(?<!\w)%s(?!\w)" % re.escape(t), s, re.I)]
    self.tok_lbl.setText("أبقِ هذه الرموز في الترجمة: " + "  ".join(toks) if toks else
                         "«%s» من المسرد" % "»، «".join(gl[:3]) if gl else "")
    self._cur = s

def detail_save(self):
    s = getattr(self, "_cur", None)
    if s is None:
        return
    v = self.d_tr.toPlainText()
    if v.strip():
        self.proj.memory[s] = v
    else:
        self.proj.memory.pop(s, None)
    if s in getattr(self, "flags", ()) and self.info:
        self.flags.discard(s)
        flags_save(self.info["root"], [x for x in flags_load(self.info["root"]) if x != s])
    self._refused_drop([s])
    self.model.refresh()
    self.mark_dirty()
    r = self.table.currentIndex().row()
    if r + 1 < self.fmodel.rowCount():
        self.table.setCurrentIndex(self.fmodel.index(r + 1, 2))
    self.d_tr.setFocus()

def _refused_drop(self, srcs):
    """جمل رفضها النموذج وراجعها اللاعب أو تُرجمت من جديد: تخرج من «تحتاج نظرة»."""
    seen = self.model.refused & set(srcs)
    if seen and self.info:
        self.model.refused -= seen
        refused_mark(self.info["root"], drop=seen)
    seen = self.model.softened & set(srcs)
    if seen and self.info:
        self.model.softened -= seen
        softened_seen(self.info["root"], seen)

def detail_auto(self):
    s = getattr(self, "_cur", None)
    if s is None or self.need_key():
        return
    self.d_tr.setPlainText("⏳ ...")

    def job():
        res, errs = make_translator(cfg).translate([s])
        txt = res.get(s) or ("✘ " + (errs[0][1] if errs else "تعذرت الترجمة"))
        self.bridge.ui.emit(lambda: self.d_tr.setPlainText(txt))
    threading.Thread(target=job, daemon=True).start()

def run_translate(self, todo):
    if not todo:
        QtWidgets.QMessageBox.information(self, "ترجمة", "لا توجد نصوص للترجمة.")
        return
    if self.busy or self.need_key():
        return
    self.stop.clear()
    self.job_reset(self.info["root"] if self.info else "")
    self.on_stage(2)
    self.set_busy(True)
    cb = self.callbacks()
    proj, snap = self.proj, dict(cfg)
    self._tr_todo = list(todo)

    def job():
        try:
            ok, bad = translate_project(proj, snap, cb, todo)
            self.bridge.status.emit("✔ تُرجم %d نص%s — اضغط «حفظ على اللعبة» لتطبيقها" %
                                    (ok, ("، وتعذر %d" % bad) if bad else ""))
        except Exception as e:  # noqa
            self.bridge.status.emit("✘ " + str(e))
        self.bridge.ui.emit(self._after_translate)
    threading.Thread(target=job, daemon=True).start()

def _after_translate(self):
    m0 = getattr(self, "_mem0", None)
    if m0 is not None:  # ترجمة آلية: ليست تصحيحاً يدوياً
        self._refused_drop([s for s in getattr(self, "_tr_todo", ()) if m0.get(s) != self.proj.memory.get(s)])
        for s in getattr(self, "_tr_todo", ()):
            m0[s] = self.proj.memory.get(s)
    self.set_busy(False)
    self.model.refresh()
    self.mark_dirty()
    self.statusBar().showMessage(self.job_status, 8000)

def translate_selected(self):
    self.run_translate(self.selected_sources())

def translate_missing(self):
    self.run_translate(self.proj.missing())

def clear_selected(self):
    for s in self.selected_sources():
        self.proj.memory.pop(s, None)
    self.model.refresh()
    self.mark_dirty()

def find_replace(self):
    d, v = self.ds_dialog("بحث واستبدال في الترجمات", 420)
    a, b = QtWidgets.QLineEdit(), QtWidgets.QLineEdit()
    v.addWidget(self.ds_field("ابحث عن", a))
    v.addWidget(self.ds_field("استبدل بـ", b))
    only = QtWidgets.QCheckBox("في النصوص المعروضة حالياً فقط")
    only.setChecked(True)
    v.addWidget(only)
    self.ds_dialog_buttons(d, v, "استبدال")
    if d.exec() != QtWidgets.QDialog.DialogCode.Accepted or not a.text():
        return
    if only.isChecked():
        srcs = [self.model.rows[self.fmodel.mapToSource(self.fmodel.index(r, 0)).row()]
                for r in range(self.fmodel.rowCount())]
    else:
        srcs = self.model.rows
    n = 0
    for s in srcs:
        t = self.proj.memory.get(s)
        if t and a.text() in t:
            self.proj.memory[s] = t.replace(a.text(), b.text())
            n += 1
    self.model.refresh()
    if n:
        self.mark_dirty()
    QtWidgets.QMessageBox.information(self, "بحث واستبدال", "تم التعديل في %d نص." % n)

def save_to_game(self):
    if not self.info or not self.proj.sources():
        QtWidgets.QMessageBox.information(self, "حفظ", "لا توجد لعبة مفتوحة للحفظ عليها.")
        return
    if self.busy:
        return
    try:
        if self.proj.files and self.proj.files[0].get("handler") is not None and not self.proj.in_place():
            out = QtWidgets.QFileDialog.getExistingDirectory(self, "اختر مجلد الإخراج")
            if not out:
                return
            mode = ENGINE_PRESETS.get(self.info.get("engine"), (None, None))[1] or "reshape_reverse"
            n = self.proj.export(out, mode, cfg_wrap(cfg), bool(cfg.get("strip")), log=self.on_log)
            QtWidgets.QMessageBox.information(self, "تم", "صُدِّر %d ملف إلى:\n%s" % (n, out))
        else:
            if getattr(self, "_mem0", None) is not None:
                memory_refresh(self.info["root"], self.proj.memory, self._mem0)
            save_project(self.info, self.proj, cfg, self.callbacks())
            m0, mem = getattr(self, "_mem0", None), self.proj.memory
            if m0 is not None:
                try:
                    manual_mark(self.info["root"], {s: mem.get(s) for s in set(m0) | set(mem) if m0.get(s) != mem.get(s)})
                    if self.info.get("engine") == "wolf":
                        wolf_live_refresh(self.info["root"])  # بعد manual_mark: منه أسماء المتحدثين
                except Exception:  # noqa
                    pass
                self._mem0 = self.model.mem0 = dict(mem)
                self.model.manual = manual_load(self.info["root"])
                self._refused_drop(self.model.manual)
            self.statusBar().showMessage("✔ حُفظت تعديلاتك على اللعبة", 6000)
        self.dirty = False
        self.model.refresh()
        self.update_stats()
    except Exception as e:  # noqa
        QtWidgets.QMessageBox.warning(self, "خطأ", str(e))

def export_csv(self):
    p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "تصدير CSV", "translations.csv", "CSV (*.csv)")
    if p:
        self.proj.export_csv(p)
        self.statusBar().showMessage("✔ صُدِّرت النصوص", 5000)

def import_csv(self):
    p, _ = QtWidgets.QFileDialog.getOpenFileName(self, "استيراد CSV", "", "CSV (*.csv)")
    if p:
        n = self.proj.import_csv(p)
        self.model.refresh()
        self.mark_dirty()
        QtWidgets.QMessageBox.information(self, "استيراد", "استُورد %d ترجمة." % n)

def open_manual(self):
    ps, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "اختر ملفات النصوص", "",
                                                   "ملفات النصوص (%s)" % " ".join("*" + e for e in sorted(SUPPORTED_EXT)))
    if not ps:
        return
    proj = Project()
    proj.add(ps, log=self.on_log)
    info = {"engine": "custom", "label": "ملفات يدوية", "root": os.path.dirname(ps[0]), "files": ps}
    self.load_into_editor(info, proj)
    self.go(1)

def closeEvent(self, e):
    if self.dirty:
        r = QtWidgets.QMessageBox.question(self, "تعديلات غير محفوظة", "حفظ تعديلاتك على اللعبة قبل الخروج؟",
                                           QtWidgets.QMessageBox.StandardButton.Yes
                                           | QtWidgets.QMessageBox.StandardButton.No
                                           | QtWidgets.QMessageBox.StandardButton.Cancel)
        if r == QtWidgets.QMessageBox.StandardButton.Cancel:
            self.restarting = False
            e.ignore()
            return
        if r == QtWidgets.QMessageBox.StandardButton.Yes:
            self.save_to_game()
    if self.steam_keeps_app():
        e.ignore()
        return
    self.stop.set()
    try:
        if getattr(self, "screen", None) is not None:
            self.screen.stop()
            self.screen = None
        if getattr(self, "screen_hk", None) is not None:
            self.screen_hk.stop()
        if getattr(self, "shot_hk", None) is not None:
            self.shot_hk.stop()
    except Exception:  # noqa
        pass
    try:
        self.live.stop()
        ollama_stop()
    except Exception:  # noqa
        pass
    e.accept()

