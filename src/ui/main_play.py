# @arabizer-part indent=8
# ================= تشغيل الألعاب =================
def unity_fix_before(self, p, e, then):
    """ترجمات لعبة Unity تُصحَّح بعد كل إصدار قبل تشغيلها. في خيط آخر: كانت النافذة تتجمّد حتى 9 ثوانٍ (Digimon Survive، 48 ألف نص)."""
    busy = self.__dict__.setdefault("_unity_fix", {})
    if busy.get(p) == "run":
        return True
    if e.get("engine") != "unity" or busy.pop(p, None) == "ok":
        return False
    try:
        root = detect_game(p).get("root") or p
        if not [f for f in _xunity_files(root) if not files_fixed([f]) and os.path.getsize(f) > 200000]:
            return False
    except Exception:  # noqa
        return False
    busy[p] = "run"
    self.statusBar().showMessage("جارٍ تجهيز ترجمة %s ثم تُفتح..." % (e.get("name") or game_name(p)), 30000)

    def job():
        try:
            unity_sounds(root)
        except Exception:  # noqa
            pass

        def done():
            busy[p] = "ok"
            then()
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()
    return True


def play(self, p, skip_upd=False, part_ok=False):
    e = lib_get(p)
    if not e:
        return
    arcs = game_dir_archives(p)
    if arcs:  # المجلد فيه ملف مضغوط أو مثبّت فقط: لا شيء يُشغَّل قبل فكه (كان يظهر «لم أجد ملف تشغيل»)
        if self.game_path == p:
            self.set_play_state(p, "idle")
        return self.game_unpack_ui(p, arcs[0])
    # الأجزاء: قائمة اختيار؛ أما الإصدارات فيُشغَّل المختار (من صفحة اللعبة) مباشرة
    parts = lib_group_members(e) if e.get("group") and not part_ok and e.get("group_kind") != "versions" else []
    if len(parts) > 1:  # لعبة بأجزاء: قائمة تختار منها الجزء (آخر جزء لُعب معلَّم)
        last = max(parts, key=lambda x: x.get("last_played") or 0)
        m = QtWidgets.QMenu(self)
        m.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        hdr = m.addAction("أي جزء تريد أن تلعب؟")
        hdr.setEnabled(False)
        m.addSeparator()
        for x in parts:
            a = m.addAction(("▶  " if x is last and x.get("last_played") else "     ") + lib_part_label(x))
            a.setEnabled(os.path.exists(x.get("path") or ""))
            a.triggered.connect(lambda *_, q=x["path"]: self.play(q, skip_upd, part_ok=True))
        m.exec(QtGui.QCursor.pos())
        return
    skipped = getattr(self, "_upd_skip", set())
    if not skip_upd and p not in skipped and (e.get("done") or e.get("updated")) and not e.get("restored") and not e.get("original") \
            and p != getattr(self, "job_root", None):
        r = game_update_check(p)
        if r:
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("اللعبة تحدّثت")
            box.setIcon(QtWidgets.QMessageBox.Icon.Information)
            box.setText("«%s» تحدّثت بعد تعريبها، فبعض نصوصها رجعت إنجليزي." % e.get("name", game_name(p)))
            box.setInformativeText("أعيد تعريبها الآن؟ تُستخدم الترجمات المحفوظة ويُترجم الجديد فقط (عادةً ثوانٍ).")
            re_ = box.addButton("⟳ أعد التعريب", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
            box.addButton("شغّل كما هي", QtWidgets.QMessageBox.ButtonRole.RejectRole)
            box.exec()
            if box.clickedButton() is re_:
                game_update_adopt(p, r["files"])
                lib_set(p, outdated=time.time())
                self.start_job(p)
                return
            self._upd_skip = skipped | {p}  # لا نسأل مرة ثانية في هذه الجلسة
    if self.store_files_hold(p, lambda: self.play(p, True, True)):
        return
    if self.save_return_before(p, lambda: self.play(p, True, True)):  # قبل المزامنة: فلا ينزل حفظ أقدم مكانه
        return
    if self.store_cloud_before(p, lambda: self.play(p, True, True)) or \
            self.epic_before(p, lambda: (self._cloud_ok.update({p: time.time()}), self.play(p, True, True))) or \
            self.amazon_before(p, lambda: self.play(p, True, True)):  # زامن قبل الدخول، فلا يعيدها
        return
    if self.unity_fix_before(p, e, lambda: self.play(p, True, True)):
        return
    try:  # تبديل «بلغتها الأصلية / بالعربية» من إصدار سابق ترك ملفات اللعبة ناقصة (ألعاب WOLF): تُكمَل قبل التشغيل
        for _br in find_backups(p):
            orig_left_recover(_br)
    except Exception:  # noqa
        pass
    if e.get("engine") == "unreal":  # إعداد UE4SS الآمن لتثبيتات قبل 5.66.4 (منع توقف اللعبة عند التشغيل)
        try:
            _ur = detect_game(p).get("root") or p
            if ue_live_crash_guard(_ur):
                self.toast("أُوقفت إضافة الترجمة أثناء اللعب لـ «%s»" % e.get("name", game_name(p)),
                           "اللعبة توقفت معها. ستعمل الآن كما كانت، وتترجمها «ترجمة الشاشة» (%s)."
                           % screen_hotkey_text(), "warn")
            ue_live_profile_existing(_ur)
            ue_sounds(_ur)
        except Exception:  # noqa
            pass
    if e.get("engine") == "wolf":
        try:
            if wolf_live_before_run(p, self.live):
                self.toast("توقفت الترجمة أثناء اللعب لـ «%s»" % e.get("name", game_name(p)),
                           "أُغلقت اللعبة مرتين بعد فتحها. لإعادتها أوقف خيارها من قائمة اللعبة ثم فعّله.", "warn")
        except Exception:  # noqa
            pass
    if IS_LINUX:  # ستيم دك: Proton يحمّل ملفات الإضافات (UE4SS / BepInEx) — يُعاد كل تشغيل (أول تشغيل يُنشئ مجلده)
        try:
            _dl = proton_overrides_for(detect_game(p).get("root") or p)
            if _dl:
                proton_dll_override(detect_game(p).get("root") or p, _dl, lambda m: None)
        except Exception:  # noqa
            pass
    if e.get("engine") in ("godot3", "godot4"):
        try:  # إضافة الترجمة أثناء اللعب من إصدار أقدم: نحدّثها قبل التشغيل (مثل مفاتيح الترجمة في Godot 4)
            _gi = detect_game(p)
            _gs = os.path.join(_gi.get("root") or p, GODOT_LIVE_SCRIPT)
            if os.path.isfile(_gs) and VERSION not in open(_gs, encoding="utf-8", errors="replace").read(400):
                install_godot_live(_gi, lambda m: None)
        except Exception:  # noqa
            pass
    if e.get("engine") == "unity":
        try:
            unity_clean_autotr(p)
        except Exception:  # noqa
            pass
        try:  # تسريع الترجمة أثناء اللعب للألعاب المعرّبة سابقاً
            _r = detect_game(p).get("root") or p
            xunity_source_auto(_r)  # تعريب سابق خمّن لغة اللعبة فأسكت غيرها: يُصحَّح بلا إعادة تعريب
            _ic = os.path.join(_r, "BepInEx", "config", "AutoTranslatorConfig.ini")
            if os.path.isfile(_ic) and "127.0.0.1:%d" % LIVE_PORT in open(_ic, encoding="utf-8-sig",
                                                                      errors="replace").read():
                _set_ini(_ic, {"Custom": {"EnableShortDelay": "True", "DisableSpamChecks": "True"},
                              "Behaviour": XUNITY_BEHAVIOUR})
        except Exception:  # noqa
            pass
    proc, err = launch_game(dict(e, store_args=self.epic_args_take(p)))
    if need_spec(err)[0]:
        self.resolve_need(p, err)
        return
    if err == "WINE_ROSETTA":
        if QtWidgets.QMessageBox.question(
                self, "Wine يحتاج Rosetta 2",
                "Wine على جهازك يحتاج Rosetta 2 ليعمل على معالجات Apple.\nتثبيته وإصلاح Wine الآن؟") \
                == QtWidgets.QMessageBox.StandardButton.Yes:
            self.wine_doctor_ui()
        return
    if err:
        QtWidgets.QMessageBox.warning(self, "تشغيل اللعبة", err)
        return
    lib_set(p, last_played=time.time())
    self.launches[p] = time.time()
    live = e.get("engine") in ("unity", "renpy")
    how = find_launch(e) or {}
    via = ""
    if how.get("kind") == "steam":
        via = " عبر Steam"
    elif how.get("kind") == "gamehub":
        via = " عبر GameHub"
        QtCore.QTimer.singleShot(90000, lambda p=p: self.gamehub_bepinex_hint(p))  # بعد دقيقة ونصف: هل عمل ملف الترجمة؟
    elif how.get("kind") in ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "electron", "godot", "love"):
        via = " (تشغيل أصلي بدون Wine)"
    elif how.get("kind") == "win":
        rk, _t = pick_runner(e.get("runner") or cfg.get("win_runner", ""), e.get("runner_app") or cfg.get("win_runner_app"),
                             e.get("proton") or cfg.get("win_proton"))
        via = " عبر " + runner_name(rk, e, cfg)
        if rk in ("gamehub", "custom"):
            via += " (إن فُتح GameHub دون بدء اللعبة: قائمة ⋯ ← «إضافة اللعبة إلى GameHub»)"
    msg = "▶ تم تشغيل %s%s" % (e.get("name"), via)
    if live:
        msg += " — اترك البرنامج مفتوحاً لترجمة أي نص جديد مباشرة"
    self.statusBar().showMessage(msg, 15000)
    if proc is not None:
        self.sessions[p] = GameSession(p, proc=proc)
        if e.get("engine") in ("unity", "unreal") and how.get("kind") != "gamehub":
            _t0 = time.time()  # بعد دقيقة ونصف: هل عملت إضافة الترجمة؟ وإلا ترجمة الشاشة تلقائياً
            QtCore.QTimer.singleShot(90000, lambda pp=p, t=_t0: self.live_plugin_watch(pp, t))
        self.sync_running(p)
        if not self.run_timer.isActive():
            self.run_timer.start(2000)
    try:
        self.screen_after_play(p, proc)  # ترجمة الشاشة مفعّلة لهذه اللعبة: تبدأ حين تظهر نافذتها
    except Exception:  # noqa
        pass

def live_plugin_watch(self, p, t0):
    """إضافة الترجمة لم تُحمَّل مع اللعبة (اللعبة تعمل لكن سجل الإضافة لم يُكتب): نشغّل ترجمة الشاشة بدلها بلا سؤال،
    حتى لا يلعب المستخدم بالإنجليزي دون أن يعرف لماذا (هدف البرنامج: لا جهد إضافي على اللاعب)."""
    if p not in self.running or self.running[p][1] > t0 + 5 or self.__dict__.get("screen") is not None:
        return  # أُغلقت، أو شُغّلت من جديد، أو ترجمة الشاشة تعمل
    e = lib_get(p) or {}
    try:
        ok = live_plugin_loaded(e.get("engine"), e.get("path") or p, t0)
    except Exception:  # noqa
        ok = None
    if ok is True and e.get("live_failed"):
        lib_set(p, live_failed=None)
    if ok is True:
        self.unity_letter_check(p)
    if ok is not False:
        return
    lib_set(p, live_failed=time.time())
    told = False  # إشعار واحد لا اثنان: إشعار ثانٍ مع أي إشعار آخر يُغلق الأول (حدّ الإشعارين) فيضيع زرّه
    if e.get("engine") == "unity" and unity_live_dead(e.get("path") or p, {"live_failed": 1}) \
            and not e.get("unity_infile"):
        # نسخة أصلية (ماك/لينكس): BepInEx لم يعمل ← الترجمة تُكتب داخل ملفات اللعبة (لا تحتاج الإضافة)
        lib_set(p, unity_infile=True)
        nm = e.get("name") or game_name(p)
        self.toast("إضافة الترجمة لم تعمل مع «%s»" % nm,
                   "يمكن كتابة الترجمة داخل ملفات اللعبة نفسها فتظهر بلا إضافة. أغلق اللعبة ثم اضغط «عرّبها داخل ملفاتها».",
                   "warn", actions=(("عرّبها داخل ملفاتها", lambda pp=p: self.start_job(pp)),), ms=20000)
        told = True
    try:
        u_ = unity_info(e.get("path") or p) if e.get("engine") == "unity" else {}
        tel_game_problem("live_plugin", e.get("name") or game_name(p), e.get("engine"), "",
                         {"unity": u_.get("version"), "il2cpp": u_.get("il2cpp")}, path=e.get("path") or p)
    except Exception:  # noqa
        pass
    name = e.get("name") or game_name(p)
    win = None
    try:
        if screen_backend()[0]:
            win = self._screen_pick_auto(list_windows(), p, False)
    except Exception:  # noqa
        win = None
    if win is not None and self.screen_start(p, win=win):
        if told:
            return
        self.toast("الترجمة أثناء اللعب لم تعمل مع «%s»" % name,
                   "شغّلت «ترجمة الشاشة» بدلها، فالنص يظهر بالعربية فوق اللعبة. (%s للإيقاف)" % screen_hotkey_text())
    elif not told:
        self.toast("الترجمة أثناء اللعب لم تعمل مع «%s»" % name,
                   "اضغط %s أثناء اللعب لتشغيل «ترجمة الشاشة»، فيظهر النص بالعربية فوق اللعبة." % screen_hotkey_text(),
                   "warn")

def unity_letter_check(self, p):
    """الإضافة تعمل لكنها لا ترى إلا حروفاً مفردة (حوار يُرسم حرفاً حرفاً بنظام لا نعرفه): الترجمة تُكتب داخل ملفات
    اللعبة، بإشعار واحد فيه الزر، ومرة واحدة لكل لعبة؛ ويصل للمطوّر فيُضاف دعم النظام نفسه."""
    e = lib_get(p) or {}
    if e.get("engine") != "unity" or e.get("unity_infile") or e.get("letter_told"):
        return False
    try:
        if not unity_letter_texts(e.get("path") or p):
            return False
    except Exception:  # noqa
        return False
    lib_set(p, unity_infile=True, letter_told=time.time())
    nm = e.get("name") or game_name(p)
    self.toast("«%s» ترسم الحوار حرفاً حرفاً" % nm,
               "فلا تراه الترجمة أثناء اللعب. يمكن كتابة الترجمة داخل ملفات اللعبة نفسها: أغلق اللعبة ثم اضغط «عرّبها داخل ملفاتها».",
               "warn", actions=(("عرّبها داخل ملفاتها", lambda pp=p: self.start_job(pp)),), ms=20000)
    try:
        u_ = unity_info(e.get("path") or p)
        tel_game_problem("letter_dialogue", nm, "unity", "",
                         {"unity": u_.get("version"), "il2cpp": u_.get("il2cpp")}, path=e.get("path") or p)
    except Exception:  # noqa
        pass
    return True

@property
def running(self):
    """الألعاب التي شغّلناها نحن: {المسار: (Popen، وقت البدء)}."""
    return {p: (s.proc, s.t0) for p, s in self.sessions.items() if s.proc is not None}

@property
def ext_running(self):
    """الألعاب التي يشغّلها برنامج آخر (ستيم، GameHub): {المسار: [pid]}."""
    return {p: s.pids for p, s in self.sessions.items() if s.proc is None and s.pids}

def adopt_sessions(self):
    """ألعاب خارجية ما زالت تعمل منذ ما قبل فتح البرنامج: «إنهاء اللعبة» ووقت لعبها من الآن."""
    roots = [e["path"] for e in lib_load() if e.get("path") and (e.get("appid") or e.get("gh_launch"))
             and e["path"] not in self.sessions and os.path.isdir(e["path"])]

    def job():
        got = session_adopt(roots)

        def done():
            for r, s in got.items():
                if r not in self.sessions:
                    self.sessions[r] = s
                    self.watch_external(r, 0, 0)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def graphics_fallback(self, p, sess, gfx, why):
    """طريقة الرسوميات فشلت مع اللعبة: تُسجَّل، وتُجرَّب التالية وحدها (حتى 3 في التشغيلة). True إن أُعيد التشغيل."""
    e = lib_get(p) or {}
    tried = self.__dict__.setdefault("_gfx_tried", {}).setdefault(p, [])
    tried.append(gfx)  # كل محاولة تُحسب (لا الطرق المختلفة فقط): حد 3 يوقف أي حلقة
    launch_history_add(p, {"graphics": gfx, "ok": False, "why": why})
    how = find_launch(e) or {}
    dx = game_dx_api(e.get("path") or p, how.get("target") or "")
    nxt = next_graphics(launch_profile(e), dx, tried)
    if not nxt:
        self._gfx_tried.pop(p, None)
        launch_set(p, "trial", graphics="auto")
        if "graphics" in launch_profile(e).get("_user", ()):
            self.toast("%s لم تعمل مع هذه اللعبة" % GRAPHICS_STACKS[gfx]["title"],
                       "اخترتها في «خصائص التشغيل» فلم أغيّرها. (%s)" % why, "warn", [], 9000)
        return False
    launch_set(p, "trial", graphics=nxt)  # تجربة فقط: تُحفظ للعبة إن نجحت (graphics_confirm)
    self.toast("جرّبت %s فلم تعمل" % GRAPHICS_STACKS[gfx]["title"],
               "أشغّل «%s» الآن بـ %s. (%s)" % (e.get("name") or game_name(p), GRAPHICS_STACKS[nxt]["title"], why),
               "warn", [], 9000)
    QtCore.QTimer.singleShot(1500, lambda: self.play(p, True, True))
    return True

def graphics_confirm(self, p, proc):
    """اللعبة ما زالت تعمل بعد 20 ثانية: طريقة الرسوميات نجحت، تُحفظ لهذه اللعبة."""
    proc.arabizer_gfx_ok = True
    gfx = proc.arabizer_graphics
    self.__dict__.setdefault("_gfx_tried", {}).pop(p, None)
    e = lib_get(p) or {}
    if "graphics" not in launch_profile(e).get("_user", ()):
        launch_set(p, "auto", graphics=gfx)
    launch_set(p, "trial", graphics="auto")
    launch_history_add(p, {"graphics": gfx, "ok": True})

def poll_running(self):
    for p, (proc, t0) in list(self.running.items()):
        logp = self.sessions[p].log
        if getattr(proc, "arabizer_graphics", None) and not getattr(proc, "arabizer_gfx_ok", False) \
                and proc.poll() is None and time.time() - t0 > FALLBACK_EARLY_SECS:
            self.graphics_confirm(p, proc)
        if proc.poll() is None and logp and os.path.basename(logp).startswith("nwjs_") and time.time() - t0 < 45 \
                and not getattr(proc, "arabizer_fatal_seen", False):
            try:  # اللعبة لم تُغلق لكنها توقفت بخطأ JavaScript في أول ثوانٍ (شاشة خطأ RPG Maker)
                with open(logp, encoding="utf-8", errors="replace") as f:
                    fatal = nwjs_fatal_error(f.read())
            except OSError:
                fatal = None
            if fatal:
                proc.arabizer_fatal_seen = True
                QtCore.QTimer.singleShot(0, lambda pp=p, pr=proc, ft=fatal, lp=logp: self.native_js_failure(pp, pr, ft, lp))
        if proc.poll() is not None:
            sess = self.sessions.pop(p)
            self.sync_running(p)
            logp = sess.log
            gfx = getattr(proc, "arabizer_graphics", None)
            if gfx and not getattr(proc, "arabizer_gfx_ok", False):
                why = launch_failed(sess, proc.returncode, self._log_tail(logp, 20000) if logp else "", sess.user_quit, gfx)
                if why and self.graphics_fallback(p, sess, gfx, why):
                    session_close(sess)
                    continue
            fatal = None
            if logp and os.path.basename(logp).startswith("nwjs_") and time.time() - t0 < 45 \
                    and not getattr(proc, "arabizer_fatal_seen", False):
                try:  # أُغلقت بسرعة بعد خطأ إضافة (My Secret Summer Vacation 2): نفس عرض Wine
                    with open(logp, encoding="utf-8", errors="replace") as f:
                        fatal = nwjs_fatal_error(f.read())
                except OSError:
                    pass
            if fatal:
                QtCore.QTimer.singleShot(0, lambda pp=p, pr=proc, ft=fatal, lp=logp: self.native_js_failure(pp, pr, ft, lp))
            elif logp and proc.returncode == 0 and time.time() - t0 < 25 and (lib_get(p) or {}).get("steamcmd") \
                    and uses_steamworks(p):  # حماية ستيم تُغلق اللعبة بلا خطأ حين لا يعمل برنامج ستيم لويندوز
                QtCore.QTimer.singleShot(0, lambda lp=logp, pp=p: self.steam_drm_hint(pp, 0, self._log_tail(lp)))
            elif logp and proc.returncode not in (0, None) and time.time() - t0 < 25:
                if not self.wow64_retry(p, logp):
                    QtCore.QTimer.singleShot(0, lambda lp=logp, rc=proc.returncode, pp=p: self.show_launch_failure(lp, rc, pp))
            else:
                self.__dict__.setdefault("_wow_retry", {}).pop(p, None)
                if logp and proc.returncode not in (0, None):
                    self.wow64_midgame(p, logp)
            session_close(sess)
            e = lib_get(p) or {}
            if e.get("engine") == "renpy":
                QtCore.QTimer.singleShot(300, lambda pp=p: self.check_game_errors(pp))
            elif e.get("engine") == "unity":
                QtCore.QTimer.singleShot(300, lambda pp=p: self.unity_letter_check(pp))
            self.statusBar().showMessage("⏹ أُغلقت %s" % e.get("name", ""), 6000)
            self.store_cloud_after(p)
            self.wolf_session_done(p, t0)
            if self.pages.currentIndex() == 0:
                self.refresh_library()
            if getattr(self, "quit_after_game", None) and os.path.abspath(p) == self.quit_after_game:
                self.close_after_cloud(p, time.time() + 60)  # من اختصار Steam: يعود اللاعب لمكتبة Steam
    if not self.running:
        self.run_timer.stop()

def add_to_steam(self, p, quiet=False):
    """يضيف اللعبة المعرّبة لمكتبة Steam (لعبة خارجية بغلافها). تُفتح عبر البرنامج فتعمل الترجمة أثناء اللعب."""
    e = lib_get(p) or {}
    name = e.get("name") or game_name(p)
    launcher = os.path.join(CACHE_DIR, "app", "arabizer.py")  # النسخة المثبتة التي تحدّث نفسها
    if not os.path.isfile(launcher):
        launcher = os.path.abspath(sys.argv[0] if sys.argv and sys.argv[0].endswith(".py") else __file__)
    cover = e.get("cover") if e.get("cover") and os.path.isfile(e.get("cover") or "") else None
    art = {"icon": cover or "", "grid": {"p": cover, "": cover}} if cover else None
    try:
        n = steam_add_shortcut(name, sys.executable, os.path.dirname(launcher),
                               '"%s" play "%s"' % (launcher, os.path.abspath(p)), art, print)
    except Exception as ex:  # noqa
        n = 0
        print("steam shortcut:", ex)
    if n:
        lib_set(p, steam_shortcut=True)
        if not quiet:
            self.toast("أُضيفت «%s» إلى Steam" % name, "تظهر في مكتبة Steam بعد إعادة تشغيله، وتفتح معرّبة مباشرة.")
    elif not quiet:
        self.toast("لم أجد Steam على هذا الجهاز", "ثبّت Steam وافتحه مرة واحدة، ثم أعد المحاولة.", "warn")
    return n

def change_cover(self, p):
    f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر صورة الغلاف", "",
                                                 "الصور (*.png *.jpg *.jpeg *.webp *.bmp)")
    if not f:
        return
    import hashlib
    import shutil
    os.makedirs(COVER_DIR, exist_ok=True)
    dst = os.path.join(COVER_DIR, "custom_" + hashlib.md5(p.encode("utf-8")).hexdigest()[:12]
                       + os.path.splitext(f)[1].lower())
    shutil.copyfile(f, dst)
    lib_set(p, cover=dst)
    self.refresh_library()

def refetch_cover(self, p):
    import hashlib
    auto = os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(p).encode("utf-8")).hexdigest()[:12] + ".jpg")
    if os.path.exists(auto):
        os.remove(auto)
    lib_set(p, cover=None, cover_tried=0)
    self.refresh_library()
    e = lib_get(p)
    if e:
        self.fetch_cover(e)

def refetch_all_covers(self):
    if not cfg.get("sgdb_key") and not self.ask_sgdb_key():
        return
    import hashlib
    n = 0
    for e in lib_load():
        if e.get("cover"):
            continue  # غلاف اختاره المستخدم يبقى
        auto = os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(e["path"]).encode("utf-8")).hexdigest()[:12] + ".jpg")
        if os.path.exists(auto):
            os.remove(auto)
        lib_set(e["path"], cover_tried=0)
        n += 1
    self.go(0)
    self.refresh_library()
    QtCore.QTimer.singleShot(300, lambda: [self.fetch_cover(x) for x in lib_load() if not x.get("cover")])
    self.statusBar().showMessage("⏳ جارٍ جلب الأغلفة لـ %d لعبة من SteamGridDB..." % n, 8000)

def change_exe(self, p):
    f, _ = QtWidgets.QFileDialog.getOpenFileName(self, "اختر ملف تشغيل اللعبة", p,
                                                 "ملفات التشغيل (*.exe *.app *.sh *.x86_64 *.x86);;كل الملفات (*)")
    if f:
        lib_set(p, exe=f, launch="direct")
        self.statusBar().showMessage("✔ سيتم تشغيل اللعبة من: " + os.path.basename(f), 6000)

def add_to_gamehub(self, p, exe):
    import subprocess
    gh = detect_runners().get("gamehub")
    if not gh:
        return
    subprocess.Popen(["open", "-a", gh])
    subprocess.Popen(["open", "-R", exe])  # إظهار ملف اللعبة في Finder
    QtWidgets.QMessageBox.information(
        self, "إضافة إلى GameHub",
        "فتحت لك GameHub، وأظهرت ملف اللعبة في Finder:\n%s\n\n"
        "في GameHub اختر استيراد لعبة محلية (Import local game)، أو اسحب الملف إليه.\n"
        "بعدها يعمل زر «تشغيل» هنا مباشرة." % os.path.basename(exe))

def changeEvent(self, ev):
    super().changeEvent(ev)
    try:
        if ev.type() == QtCore.QEvent.Type.ActivationChange and self.isActiveWindow():
            # ألعاب شُغّلت عبر Steam أو open لا نتتبع عمليتها: نفحص أخطاءها عند العودة للبرنامج
            for p in list(self.launches):
                if p not in self.running:
                    QtCore.QTimer.singleShot(200, lambda pp=p: self.check_game_errors(pp))
    except Exception:  # noqa
        pass

def check_game_errors(self, p):
    t0 = self.launches.get(p)
    e = lib_get(p) or {}
    if not t0 or e.get("engine") != "renpy" or getattr(self, "_err_box_open", False):
        return
    r = renpy_crash_info(p, t0)
    if not r:
        return
    path, text = r
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return
    if e.get("tb_seen") and abs(e.get("tb_seen") - mt) < 1:
        return
    lib_set(p, tb_seen=mt)
    self.launches.pop(p, None)
    ours, why = explain_renpy_error(text)
    self._err_box_open = True
    try:
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("حدث خطأ داخل اللعبة")
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setText("«%s» توقفت بسبب خطأ.\n\n%s" % (e.get("name", ""), why))
        box.setDetailedText(text[-4000:])
        off = None
        if ours is not False and renpy_script_enabled(p):
            off = box.addButton("⏸ إيقاف التعريب مؤقتاً وتشغيل اللعبة", QtWidgets.QMessageBox.ButtonRole.ActionRole)
        rep = box.addButton("📤 إرسال تقرير", QtWidgets.QMessageBox.ButtonRole.ActionRole)
        box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if off is not None and box.clickedButton() is off:
            if renpy_set_script(p, False):
                self.statusBar().showMessage("⏸ أُوقف التعريب مؤقتاً. أعد تفعيله من قائمة ⋯ للعبة.", 10000)
                self.play(p)
        elif box.clickedButton() is rep:
            self.report_ui(p)
    finally:
        self._err_box_open = False

def orig_mode_toggle(self, p, then=None):
    """«العب بدون تعريب»: يبدّل فوراً بين الملفات الأصلية والمعرّبة (التعريب يبقى محفوظاً جانباً)."""
    off = not orig_mode_on(p)
    if self.busy and getattr(self, "job_root", None) and os.path.abspath(self.job_root) == os.path.abspath(p):
        QtWidgets.QMessageBox.information(self, "انتظر", "هذه اللعبة تُعرّب الآن؛ جرّب بعد انتهاء التعريب.")
        return
    if not self.game_closed_ok(p):
        return
    if off and self.refine_root == p:
        self.refine_stop.set()  # تحسين الترجمة في الخلفية لا يكتب في الملفات الأصلية
    self.statusBar().showMessage("…أرجع ملفات اللعبة الأصلية" if off else "…أرجع التعريب", 5000)
    QtWidgets.QApplication.processEvents()
    try:
        n = orig_mode_set(p, off)
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "التعريب", "تعذر التبديل:\n%s\n\nاضغط الزر مرة ثانية لإكمال ما بقي." % ex)
        n = None
    if n is not None:
        self.statusBar().showMessage(("🔤 اللعبة الآن بنصها الأصلي (%d ملف). التعريب محفوظ جانباً." if off else
                                      "✔ رجع التعريب (%d ملف).") % n, 8000)
    self.refresh_library()
    if then:
        then()
    elif getattr(self, "game_path", None) == p and self.pages.currentIndex() == 4:
        self.open_game(p)

def toggle_renpy_script(self, p, enable):
    if renpy_set_script(p, enable):
        self.statusBar().showMessage("▶ أُعيد تفعيل التعريب" if enable else
                                     "⏸ أُوقف التعريب مؤقتاً (الترجمات محفوظة)", 8000)
    else:
        QtWidgets.QMessageBox.warning(self, "التعريب", "تعذر تغيير حالة التعريب في هذه اللعبة.")
    self.refresh_library()

def report_ui(self, p, note=None, after=None, ready=None):
    """تقرير مشكلة: بدون وصف (من قائمة اللعبة) يفتح نموذج «الإبلاغ عن مشكلة» في الإعدادات بهذه اللعبة؛
    في الشاشة الكبيرة (يد التحكم بلا لوحة مفاتيح) أو مع وصف جاهز يُنشأ التقرير ويُرسل إلى خادم التقارير (أو كاملاً إلى GitHub لمن وضع مفتاحه). ready: تقرير عرضناه على اللاعب فيُرسل هو."""
    if note is None and not BIGMODE["on"] and "help" in getattr(self, "set_secs", {}) \
            and getattr(self, "rep_ui", None):
        self.show_settings("help")
        self.report_form_game(p)
        return
    entry = (lib_get(p) or {"path": p, "name": game_name(p)}) if p else None
    if note is None and entry:  # بلا نموذج (الشاشة الكبيرة): اللقطات لا تُرفق إلا إن وافق عليها الآن
        shots = game_shots(entry)
        if shots and QtWidgets.QMessageBox.question(
                self, "الإبلاغ عن مشكلة", "أرفق آخر لقطات اللعبة بالتقرير؟\nعددها %d، ويظهر فيها ما كان على شاشتك."
                % len(shots)) == QtWidgets.QMessageBox.StandardButton.Yes:
            note = {"kind": "other", "text": "بلا وصف (الشاشة الكبيرة)", "images": shots}
    tok = (cfg.get("gh_report_token") or "").strip()
    self.statusBar().showMessage("⏳ يُجهَّز التقرير…")

    def job():  # التجهيز والتنظيف والرفع خارج الواجهة: تقرير لعبة كبيرة يأخذ ثواني
        out = None
        try:
            out = report_keep_preview(ready) if ready else make_report(entry, note, brief=not tok)
            if tok:  # رفع تلقائي إلى مستودع التقارير الخاص على GitHub
                github_upload_report(out, tok, cfg.get("gh_report_repo") or REPORT_REPO)
                res = ("github", "")
            else:
                res = report_user_send(out, entry, note)
        except Exception as ex:  # noqa
            res = ("bad", str(ex))
        self.bridge.ui.emit(lambda: self.report_done(out, res, after))
    threading.Thread(target=job, daemon=True).start()

def report_done(self, out, res, after=None):
    """نتيجة التقرير: وصل، أو ينتظر الإنترنت، أو تعذر فيرفقه اللاعب بيده. يُقال له رقمه ليطلب حذفه من أي جهاز."""
    how, info = res
    self.statusBar().clearMessage()
    if after:
        after(how != "bad")
    self.report_row_sync()
    title = "الإبلاغ عن مشكلة"
    if out is None:
        QtWidgets.QMessageBox.warning(self, title, "تعذر إنشاء التقرير: %s" % info)
    elif how == "github":
        self.statusBar().showMessage("✔ رُفع التقرير إلى GitHub", 10000)
        QtWidgets.QMessageBox.information(
            self, title, "رفعت التقرير إلى مستودع التقارير الخاص على GitHub ✔\n\n%s\n\n"
            "قل في المحادثة «رفعت تقرير» وأطّلع عليه مباشرة." % os.path.basename(out))
    elif how == "sent":
        QtWidgets.QMessageBox.information(
            self, title, "وصل التقرير إلى المطوّر ✔%s\n\nيُحذف بعد 90 يوماً، وتحذفه متى شئت من %s ← حذف تقاريري." % (
                "\n\nرقمه: \u2068%s\u2069" % info if info else "", settings_path("help")))
    elif how == "wait":
        QtWidgets.QMessageBox.information(
            self, title, "حُفظ التقرير، وسيُرسل وحده لاحقاً: %s" % (
                "أرسلت اليوم أقصى عدد من التقارير." if info == "limit" else "تعذر الوصول إلى خادم التقارير الآن."))
    else:
        reveal_file(out)
        QtWidgets.QMessageBox.warning(self, title, "تعذر إرسال التقرير: %s\n\nبقي ملفه على جهازك، وفتحت لك مكانه." % info)


def native_js_failure(self, p, proc, fatal, logp):
    msg, plugin = fatal
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("توقفت اللعبة في التشغيل الأصلي")
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
    box.setText("توقفت «%s» بخطأ%s لا يعمل مع المشغّل الأصلي.\nالحل: تشغيلها عبر تطبيق Windows "
                "(بمشغّلها الأصلي المرفق باللعبة) — وسيتذكر البرنامج ذلك لهذه اللعبة."
                % ((lib_get(p) or {}).get("name") or game_name(p), (" في إضافة %s" % plugin) if plugin else ""))
    box.setDetailedText(msg)
    alt = box.addButton("🍷 تشغيلها عبر تطبيق Windows", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    box.addButton("إبقاء التشغيل الأصلي", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is alt:
        try:
            proc.terminate()
        except Exception:  # noqa
            pass
        lib_set(p, native=False)
        QtCore.QTimer.singleShot(1500, lambda: self.play(p))

def wow64_retry(self, p, logp, limit=2):
    """انهيار WoW64 العشوائي في أول لحظة (ألعاب 32 بت عبر Wine على الماك): نعيد التشغيل بأنفسنا حتى مرتين،
    بدل رسالة خطأ تطلب من اللاعب إعادة المحاولة بيده. يعيد True إن أُعيد التشغيل."""
    if not os.path.basename(logp or "").startswith("builtin_"):
        return False
    try:
        with open(logp, encoding="utf-8", errors="replace") as fh:
            text = fh.read()[-4000:]
    except OSError:
        return False
    tries = self.__dict__.setdefault("_wow_retry", {})
    if not wine_wow64_flake(text):
        tries.pop(p, None)
        return False
    if tries.get(p, 0) >= limit:
        tries.pop(p, None)
        e = lib_get(p) or {}
        if sys.platform != "darwin" or e.get("wine_alt"):
            return False
        # Wine الحالي ينهار مع اللعبة مرة بعد مرة: ننقلها لنسخة Wine الثانية (تُنزَّل أول مرة) ونحاول من جديد
        lib_set(p, wine_alt=True)
        self.statusBar().showMessage("Wine ينهار مع هذه اللعبة: أجرّب نسخة Wine ثانية...", 10000)
        QtCore.QTimer.singleShot(500, lambda pp=p: self.play(pp, True, True))
        return True
    tries[p] = tries.get(p, 0) + 1
    self.statusBar().showMessage("Wine أغلق اللعبة في أول لحظة (خلل معروف فيه): أعيد تشغيلها (%d من %d)..."
                                 % (tries[p], limit), 8000)
    QtCore.QTimer.singleShot(1500, lambda pp=p: self.play(pp, True, True))
    return True

def wow64_midgame(self, p, logp):
    """انهيار WoW64 في منتصف اللعب (Legend of the Master Baiter بعد 40 ثانية على Wine 11.18): لا إعادة تشغيل
    تلقائية (اللاعب كان يلعب)، لكن المرة القادمة تعمل اللعبة بنسخة Wine الثانية. يعيد True إن انتقلت إليها."""
    if sys.platform != "darwin" or not os.path.basename(logp or "").startswith("builtin_"):
        return False
    e = lib_get(p) or {}
    if e.get("wine_alt"):
        return False
    try:
        with open(logp, encoding="utf-8", errors="replace") as fh:
            text = fh.read()[-4000:]
    except OSError:
        return False
    if not wine_wow64_flake(text):
        return False
    lib_set(p, wine_alt=True)
    self.toast("Wine أغلق «%s» أثناء اللعب" % (e.get("name") or game_name(p)),
               "خلل معروف في Wine مع هذه الألعاب. من المرة القادمة تعمل بنسخة Wine ثانية أثبت (تُنزَّل مرة واحدة).",
               "warn", actions=(("شغّلها الآن", lambda pp=p: self.play(pp, True, True)),), ms=20000)
    return True

def show_launch_failure(self, logp, rc, p=None):
    try:
        tail = open(logp, encoding="utf-8", errors="replace").read()[-2500:]
    except OSError:
        tail = ""
    if os.path.basename(logp or "").startswith(("nwjs_", "renpysdk_")):
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("أُغلقت اللعبة فوراً")
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setText("لم تعمل اللعبة بالتشغيل الأصلي (رمز %s).\nبعض الألعاب تحتاج إضافات Windows خاصة، "
                    "جرّب تشغيلها عبر تطبيق Windows بدلاً من ذلك." % rc)
        box.setDetailedText(tail)
        alt = box.addButton("🍷 تشغيلها عبر تطبيق Windows", QtWidgets.QMessageBox.ButtonRole.ActionRole)
        cp = box.addButton("نسخ السجل", QtWidgets.QMessageBox.ButtonRole.ActionRole)
        box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is alt and p:
            lib_set(p, native=False)
            self.play(p)
        elif box.clickedButton() is cp:
            QtWidgets.QApplication.clipboard().setText(tail)
        return
    if p and (lib_get(p) or {}).get("steamcmd") and self.steam_drm_hint(p, rc, tail):
        return
    if p and os.path.basename(logp or "").startswith("builtin_"):  # سجل Wine يقول إن مكتبة ناقصة: نثبّت حزمتها ونعيد
        try:
            e = lib_get(p) or {}
            miss = [n for n in wine_log_package_needs(tail) if n not in wine_packages_installed(builtin_game_prefix(p))
                    and n not in (e.get("wine_pkgs_skip") or [])]
        except Exception:  # noqa
            miss = []
        if miss:
            self.wine_packages_ui(p, miss, lambda: self.play(p))
            return
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("أُغلقت اللعبة فوراً")
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
    box.setText("أُغلقت اللعبة بعد التشغيل مباشرة (رمز %s).\nغالباً المشكلة في Wine نفسه." % rc)
    box.setDetailedText(tail)
    fix = box.addButton("🔧 إصلاح Wine", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    cp = box.addButton("نسخ السجل", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is fix:
        self.wine_doctor_ui()
    elif box.clickedButton() is cp:
        QtWidgets.QApplication.clipboard().setText(tail)

def resolve_need(self, p, code):
    """ما ينقص قبل التشغيل (LAUNCH_NEEDS): يُثبَّت أو يُعرض حواره، ثم تُعاد محاولة التشغيل."""
    spec, arg = need_spec(code)
    replay = lambda: self.play(p, *spec.get("replay", ()))  # noqa: E731
    ui = spec.get("ui")
    if ui == "choose_runner":
        if self.choose_runner(p, True):
            self.play(p)
        return
    if ui == "steamwin_play":
        return self.steamwin_play(p)
    if ui == "wine_packages_ui":
        return self.wine_packages_ui(p, None, replay)
    if ui == "install_nwjs_ui":
        return self.install_nwjs_ui(replay)
    ask = spec.get("ask")
    if ask and QtWidgets.QMessageBox.question(self, ask[0], ask[1]) != QtWidgets.QMessageBox.StandardButton.Yes:
        return
    shown = GRAPHICS_STACKS[arg]["title"] if code.startswith("NEED_GRAPHICS:") else arg
    title = spec["title"] % shown if "%s" in spec["title"] else spec["title"]
    msg = spec["msg"] % shown if "%s" in spec["msg"] else spec["msg"]
    self.install_runtime_ui(lambda pr, st: spec["installer"](pr, st, arg), title, msg, replay,
                            title=spec.get("window", "تشغيل بدون Wine"), optional=spec.get("optional", False))


def install_nwjs_ui(self, then=None):
    """تحميل مشغّل ألعاب RPG Maker الأصلي (مرة واحدة) ثم المتابعة."""
    self.install_runtime_ui(install_nwjs, "مشغّل ألعاب RPG Maker",
                            "⏳ تجهيز التشغيل الأصلي لألعاب RPG Maker (مرة واحدة فقط)...", then)



def steam_drm_hint(self, p, rc, tail):
    """لعبة حمّلها SteamCMD وأُغلقت فوراً: كثير من ألعاب ستيم محمية فلا تعمل إلا وبرنامج ستيم لويندوز يعمل معها.
    GameHub يشغّل ستيم لويندوز على الماك. يعيد True إن عرض الرسالة."""
    gh = next((a for a in ("/Applications/GameHub.app", os.path.expanduser("~/Applications/GameHub.app"))
               if os.path.isdir(a)), None)
    box = QtWidgets.QMessageBox(self)
    box.setWindowTitle("أُغلقت اللعبة فوراً")
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
    box.setText("أُغلقت «%s» بعد التشغيل مباشرة (رمز %s)." % (game_name(p), rc))
    box.setInformativeText("كثير من ألعاب Steam محمية فلا تعمل إلا وبرنامج Steam لنظام Windows يعمل معها. "
                           + ("GameHub المثبت عندك يشغّلها بـ Steam لنظام Windows: ثبّتها فيه، وعرّبها من هنا بإضافة مجلدها."
                              if gh else "شغّلها عبر GameHub (يشغّل Steam لنظام Windows على Mac)، وعرّبها من هنا بإضافة مجلدها."))
    box.setDetailedText(tail)
    op = box.addButton("افتح GameHub", QtWidgets.QMessageBox.ButtonRole.ActionRole) if gh else None
    fix = box.addButton("🔧 إصلاح Wine", QtWidgets.QMessageBox.ButtonRole.ActionRole)
    box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if op is not None and box.clickedButton() is op:
        self.open_url(QtCore.QUrl.fromLocalFile(gh).toString())
    elif box.clickedButton() is fix:
        self.wine_doctor_ui()
    return True


def _log_tail(self, logp, n=2500):
    try:
        with open(logp, encoding="utf-8", errors="replace") as f:
            return f.read()[-n:]
    except OSError:
        return ""


def wine_packages_ui(self, p, names=None, then=None):
    """تثبيت مكونات ويندوز للعبة في بيئتها (مرة واحدة)، ثم then (تشغيلها)."""
    e = lib_get(p) or {}
    if names is None:
        r = builtin_ready()
        if not r:
            return then() if then else None
        names = builtin_package_needs(e, builtin_wine_for(e, r[0]) or r[0], builtin_game_prefix(p))
    if not names:
        return then() if then else None
    titles = "، ".join(WINE_PACKAGES[n]["title"] for n in names)
    self.install_runtime_ui(lambda pr, st: builtin_install_for(p, names, pr, st), "مكونات Windows",
                            "⏳ «%s» تحتاج من مكونات Windows: %s (مرة واحدة)..." % (e.get("name") or game_name(p), titles),
                            then, title="المشغّل المدمج", optional=True)


def wine_packages_pick(self, p):
    """اختيار مكونات ويندوز للعبة يدوياً (حين تحتاج اللعبة مكوناً لا يُكتشف من ملفاتها)."""
    have = wine_packages_installed(builtin_game_prefix(p))
    dlg = QtWidgets.QDialog(self)
    dlg.setWindowTitle("مكونات Windows — %s" % game_name(p))
    lay = QtWidgets.QVBoxLayout(dlg)
    lay.addWidget(QtWidgets.QLabel("تُثبَّت في بيئة Wine الخاصة بهذه اللعبة فقط، من ملفات Microsoft الرسمية."))
    boxes = {}
    for n, pk in WINE_PACKAGES.items():
        cb = QtWidgets.QCheckBox(pk["title"] + ("  ✔ مثبّت" if n in have else ""))
        cb.setChecked(n in have)
        cb.setEnabled(n not in have)
        lay.addWidget(cb)
        boxes[n] = cb
    bb = QtWidgets.QDialogButtonBox()
    bb.addButton("ثبّت", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
    bb.addButton("إلغاء", QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addWidget(bb)
    self._wine_pkg_dlg = (dlg, boxes)
    if dlg.exec() != QtWidgets.QDialog.DialogCode.Accepted:
        return
    names = [n for n, cb in boxes.items() if cb.isChecked() and n not in have]
    if names:
        e = lib_get(p) or {}
        lib_set(p, wine_pkgs_skip=[x for x in (e.get("wine_pkgs_skip") or []) if x not in names])
        self.wine_packages_ui(p, names, lambda: self.toast("✔ مكونات Windows", "ثُبّتت في بيئة «%s»." % game_name(p)))


def steam_eula_dialog(self, p, e, eulas):
    """اتفاقية الاستخدام التي يطلبها ناشر اللعبة قبل أول تشغيل، في برنامجنا بدل نافذة ستيم.
    «أوافق» تكتب الموافقة في حساب ستيم كما يكتبها ستيم، ثم تُشغَّل اللعبة."""
    import html as _html
    name = e.get("name") or game_name(p)
    dlg = QtWidgets.QDialog(self)
    dlg.setWindowTitle("اتفاقية الاستخدام — %s" % name)
    dlg.setLayoutDirection(QtCore.Qt.LayoutDirection.RightToLeft)
    dlg.resize(760, 640)
    lay = QtWidgets.QVBoxLayout(dlg)
    head = QtWidgets.QLabel("<b>%s</b>" % _html.escape(eulas[0].get("name") or "اتفاقية الاستخدام"))
    head.setObjectName("setH2")
    lay.addWidget(head)
    info = QtWidgets.QLabel("ناشر «%s» يطلب موافقتك على هذه الاتفاقية قبل أن تلعب أول مرة. النص من Steam كما هو، "
                            "وموافقتك تُحفظ في حسابك في Steam فلا تُطلب ثانية." % _html.escape(name))
    info.setWordWrap(True)
    lay.addWidget(info)
    view = QtWidgets.QTextBrowser()
    view.setOpenExternalLinks(True)
    view.setLayoutDirection(QtCore.Qt.LayoutDirection.LeftToRight)
    view.setPlainText("⏳ جارٍ تنزيل نص الاتفاقية من Steam...")
    lay.addWidget(view, 1)
    link = QtWidgets.QLabel()
    link.setOpenExternalLinks(True)
    lay.addWidget(link)
    row = QtWidgets.QHBoxLayout()
    ok_b = QtWidgets.QPushButton("أوافق وألعب")
    ok_b.setDefault(True)
    no_b = QtWidgets.QPushButton("إلغاء")
    row.addWidget(ok_b)
    row.addWidget(no_b)
    row.addStretch(1)
    lay.addLayout(row)
    self._eula_dlg = (dlg, view, ok_b)

    def load():
        parts, err = [], None
        for x in eulas:
            try:
                parts.append(steamwin_eula_html(x["url"]))
            except Exception as ex:  # noqa
                err = friendly_error(ex)

        def show():
            if parts:
                view.setHtml("<hr>".join(parts))
            else:
                view.setPlainText("تعذر تنزيل النص هنا (%s). اقرأه من الرابط أسفل قبل الموافقة." % err)
            link.setText("  ".join('<a href="%s">اقرأها في المتصفح</a>' % _html.escape(x["url"]) for x in eulas))
        self.bridge.ui.emit(show)
    threading.Thread(target=load, daemon=True).start()

    def accept():
        ok_b.setEnabled(False)
        no_b.setEnabled(False)
        ok_b.setText("⏳ حفظ موافقتك...")

        def job():
            try:
                steamwin_eula_accept(e["appid"], eulas)
                err = None
            except Exception as ex:  # noqa
                err = friendly_error(ex)

            def done():
                dlg.accept()
                if err:  # ستيم يعرض نافذته كما كان، واللعبة تعمل
                    self.toast("لم تُحفظ الموافقة هنا", "سيعرضها Steam عليك مرة واحدة: %s" % err, "warn", [], 9000)
                    self._eula_skip = set(getattr(self, "_eula_skip", set())) | {str(e["appid"])}
                self.steamwin_play(p)
            self.bridge.ui.emit(done)
        threading.Thread(target=job, daemon=True).start()
    ok_b.clicked.connect(accept)
    no_b.clicked.connect(dlg.reject)
    dlg.show()


def steam_prewarm(self, p):
    """صفحة لعبة تُشغَّل من ستيم لويندوز فُتحت: ستيم يبدأ في الخلفية الآن بدل أن يبدأ عند «العب» (45–60 ثانية)."""
    e = lib_get(p) or {}
    if not (e.get("steamcmd") and e.get("appid")):
        return

    slog = os.path.join(CACHE_DIR, "logs", "steamwin.log")

    def job():
        try:
            if NEED_STEAMWIN not in plan_launch(e)["needs"]:
                return
            note = "prewarm %s: %s" % (e["appid"], steamwin_prewarm(e, slog))
        except Exception as ex:  # noqa — التجهيز المسبق لا يمنع شيئاً: «العب» يبدأ ستيم بنفسه
            note = "prewarm failed: %s" % ex
        try:
            with open(slog, "a", encoding="utf-8") as f:
                f.write("[arabizer] %s @%d\n" % (note, time.time()))
        except OSError:
            pass
    threading.Thread(target=job, daemon=True).start()


def steamwin_play(self, p):
    """لعبة ستيم محمية: ستيم لويندوز (يُثبَّت مرة، والدخول فيه مرة)، ومكونات ويندوز في بيئته، ثم ‎-applaunch‎."""
    e = lib_get(p) or {}
    if p in getattr(self, "launching", ()) or p in self.ext_running:  # ضغطة ثانية: أمران لستيم على اللعبة نفسها
        self.statusBar().showMessage("«%s» تبدأ أو تعمل الآن" % (e.get("name") or game_name(p)), 6000)
        return
    if not steamwin_installed() or not steamwin_logged_in():  # معالج الدخول على صفحة «تشغيل الألعاب المحمية»
        self.steam_unified_login(lambda: self.steamwin_play(p), page=2)
        return
    r = builtin_ready()
    if not r:
        return self.play(p)
    wine = steamwin_wine() or r[0]  # الحزم في بيئة ستيم بـ Wine الخاص بها
    needs = builtin_package_needs(e, wine, steamwin_prefix())
    if needs:
        self.install_runtime_ui(lambda pr, st: steamwin_install_for(p, wine, needs, pr, st),
                                "مكونات Windows", "⏳ «%s» تحتاج من مكونات Windows: %s (مرة واحدة)..." % (
                                    e.get("name") or game_name(p), "، ".join(WINE_PACKAGES[n]["title"] for n in needs)),
                                lambda: self.steamwin_play(p), title="Steam لنظام Windows", optional=True)
        return
    try:  # اتفاقية الناشر (Square Enix…): تُعرض هنا لا في نافذة ستيم
        pend = [] if str(e["appid"]) in getattr(self, "_eula_skip", ()) else steamwin_eula_pending(e["appid"])
    except Exception:  # noqa — بلاها يعرض ستيم نافذته كما كان
        pend = []
    if pend:
        self.steam_eula_dialog(p, e, pend)
        return
    exe = (find_launch(dict(e, launch="direct")) or {}).get("target") or ""
    prof = launch_profile(e)
    dx = game_dx_api(p, exe) if exe else ""
    steamwin_video_check(p, e["appid"])
    pick = steamwin_pick(prof, dx, p)
    if pick in STEAMWIN_DXMT and graphics_ready(pick) is None:  # طريقة لم تُنزَّل بعد: مرة واحدة
        self.resolve_need(p, "NEED_GRAPHICS:" + pick)
        return
    self.statusBar().showMessage("⏳ تشغيل «%s» من Steam لنظام Windows..." % (e.get("name") or game_name(p)), 15000)
    self.launching = getattr(self, "launching", set()) | {p}  # حتى تبدأ عملية اللعبة أو يفشل التشغيل
    stop = threading.Event()  # زر «إلغاء» أثناء الانتظار
    self.launch_wait = dict(getattr(self, "launch_wait", {}), **{p: {"t0": time.time(), "text": "", "stop": stop}})
    self.launch_ticker()
    if self.game_path == p:  # الزر يقول ما يفعله ستيم الآن (يبدأ، يتصل، يزامن الحفظ…) حتى تبدأ اللعبة
        self.set_play_state(p, "starting")

    slog = os.path.join(CACHE_DIR, "logs", "steamwin.log")
    step = lambda text: self.bridge.ui.emit(lambda: self.play_step(p, text))  # noqa: E731

    def job():
        err, clash = None, False
        try:
            if exe:  # طريقة الرسوميات لهذه اللعبة (DXMT أو DXVK) قبل أن يشغّلها ستيم؛ فشلها لا يمنع اللعب
                stack = steamwin_stack(prof, dx, p)
                try:
                    steamwin_apply_graphics(game_process_names(p, exe), stack)
                    note = "graphics %s" % stack
                except Exception as ex:  # noqa
                    note = "graphics %s failed: %s" % (stack, ex)
                try:  # في سجل ستيم نفسه: بأي طريقة رسوميات بدأت هذه اللعبة، أو لماذا لم تُطبَّق
                    with open(slog, "a", encoding="utf-8") as f:
                        f.write("[arabizer] %s %s @%d\n" % (e["appid"], note, time.time()))
                except OSError:
                    pass
            steamwin_launch(p, e["appid"], slog, step, cancelled=stop.is_set)
            if not stop.is_set():
                lib_set(p, last_played=time.time())
        except SteamCloudConflict:
            clash = True
        except Exception as ex:  # noqa
            err = friendly_error(ex)

        def done():
            self.launching = self.launching - {p}
            self.launch_wait.pop(p, None)
            if stop.is_set():
                self.statusBar().showMessage("أُلغي التشغيل وأُوقف Steam.", 8000)
                if self.game_path == p:
                    self.set_play_state(p, "idle")
                return
            if clash:
                if self.game_path == p:
                    self.set_play_state(p, "idle")
                self.cloud_conflict_ui(p, lambda: self.steamwin_play(p))
            elif err:
                if self.game_path == p:
                    self.set_play_state(p, "idle")
                QtWidgets.QMessageBox.warning(self, "Steam لنظام Windows", "تعذر تشغيل اللعبة من Steam: %s" % err)
            else:
                self.toast("▶ «%s» تعمل عبر Steam لنظام Windows" % (e.get("name") or game_name(p)),
                           "Steam يعمل في الخلفية معها. أول مرة قد يتأخر ظهورها قليلاً.")
                # البرنامج يتابع عملية اللعبة نفسها: «جاري التشغيل» ثم «إنهاء اللعبة» ووقت اللعب، كأي لعبة
                if self.game_path == p:
                    self.set_play_state(p, "starting")
                self.watch_external(p, 0, 100)
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()
