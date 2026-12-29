# @arabizer-part indent=8
# ---------- تحديث إلى إصدار أحدث وصل للجهاز ----------
def check_new_version(self):
    try:
        inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
        iv = _file_version(inst)
        if iv and _ver_tuple(iv) > _ver_tuple(VERSION):
            self.update_btn.setIcon(make_icon("refresh", colors["on_accent"], 18))
            self.update_btn.setText("أعد التشغيل للتحديث" if self.rail_fx.pinned else "")
            self.update_btn.setToolTip("الإصدار %s جاهز: يغلق البرنامج ويفتحه به فوراً" % iv)
            self.update_btn.setAccessibleName("أعد التشغيل للتحديث إلى %s" % iv)
            self.update_btn.show()
            if getattr(self, "_upd_toasted", None) != iv:  # إشعار مرة واحدة لكل إصدار، مع زر إعادة التشغيل
                self._upd_toasted = iv
                self.toast("⟳ تحديث جاهز %s" % iv,
                           "نُزّل في الخلفية. أعد التشغيل الآن، أو يُستخدم تلقائياً في المرة القادمة التي تفتح فيها البرنامج.",
                           actions=(("أعد التشغيل الآن", self.restart_new_version),))
    except Exception:  # noqa
        pass

def github_update_bg(self):
    def job():
        v = github_update_fetch()
        if v:
            self.bridge.ui.emit(self.check_new_version)
    threading.Thread(target=job, daemon=True).start()

def tr_export_ui(self, p):
    nm = re.sub(r"[^\w\-]+", "_", game_name(p))[:50]
    out, _ = QtWidgets.QFileDialog.getSaveFileName(
        self, "تصدير التعريب", os.path.join(os.path.expanduser("~/Desktop"), nm + ".arabizer.zip"),
        "تعريب (*.arabizer.zip *.zip)")
    if not out:
        return
    try:
        n = tr_export_file(p, out)
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "تصدير التعريب", friendly_error(ex))
        return
    reveal_file(out)
    QtWidgets.QMessageBox.information(
        self, "تصدير التعريب", "صدّرت %d ترجمة ✔\n\nانقل الملف لجهازك الآخر، ثم من صفحة نفس اللعبة هناك: "
        "⋮ ← «استيراد تعريب…» — يطبَّق فوراً بدون ترجمة من جديد." % n)

def tr_import_ui(self, p):
    src, _ = QtWidgets.QFileDialog.getOpenFileName(self, "استيراد تعريب", os.path.expanduser("~"),
                                                   "تعريب (*.arabizer.zip *.zip)")
    if not src:
        return
    try:
        n = tr_import_file(p, src)
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "استيراد تعريب", "الملف ليس تعريباً صالحاً: %s" % friendly_error(ex))
        return
    if not n:
        QtWidgets.QMessageBox.information(self, "استيراد تعريب", "كل ترجمات هذا الملف موجودة عندك أصلاً.")
        return
    self.statusBar().showMessage("✔ استُوردت %d ترجمة — جاري تطبيقها على اللعبة…" % n, 10000)
    self.start_job(p)

def unity_debug_toggle(self, p, on):
    """يجعل XUnity يسجّل كل نص يمر عليه ومساره، لنعرف لماذا لا تُترجم الحوارات (ثم نرفع تقريراً)."""
    if not self.game_closed_ok(p):
        return
    ucfg = os.path.join(p, "BepInEx", "config", "AutoTranslatorConfig.ini")
    try:
        _set_ini(ucfg, {"Behaviour": {"EnableSilentMode": "False" if on else "True",
                                      "EnableTextPathLogging": "True" if on else "False"},
                        "Debug": {"EnableLog": "True" if on else "False"}})
    except Exception as ex:  # noqa
        QtWidgets.QMessageBox.warning(self, "وضع التشخيص", friendly_error(ex))
        return
    if on:
        QtWidgets.QMessageBox.information(
            self, "وضع التشخيص",
            "فعّلت وضع التشخيص ✔\n\nشغّل اللعبة، وافتح مشهداً فيه حوار وانتظر عليه قليلاً، ثم أغلقها "
            "وأنشئ «تقرير مشكلة» لهذه اللعبة.\n\nبعد حل المشكلة أطفئه من نفس القائمة (يبطئ اللعبة قليلاً).")
    else:
        self.statusBar().showMessage("أُطفئ وضع التشخيص", 6000)

def check_update_now(self):
    """زر «فحص التحديث»: يسأل GitHub الآن ويخبرك بالنتيجة."""
    self.statusBar().showMessage("⏳ أفحص التحديثات على GitHub…")

    def job():
        st, info = github_update_fetch(manual=True)

        def done():
            if st in ("new", "ready"):
                self.check_new_version()
                self.statusBar().showMessage("✔ تحديث جاهز %s — اضغط زر «إعادة التشغيل» أسفل النافذة" % info, 15000)
                if QtWidgets.QMessageBox.question(
                        self, "تحديث جاهز", "الإصدار %s جاهز.\nإعادة تشغيل البرنامج الآن عليه؟" % info) == \
                        QtWidgets.QMessageBox.StandardButton.Yes:
                    self.restart_new_version()
            elif st == "latest":
                self.statusBar().showMessage("✔ أنت على آخر إصدار (%s)" % VERSION, 8000)
                QtWidgets.QMessageBox.information(self, "التحديث", "أنت على آخر إصدار (%s)." % VERSION)
            else:
                self.statusBar().clearMessage()
                QtWidgets.QMessageBox.warning(self, "التحديث", info or "تعذّر فحص التحديث.")
        self.bridge.ui.emit(done)
    threading.Thread(target=job, daemon=True).start()

def restart_new_version(self):
    if self.busy:
        QtWidgets.QMessageBox.information(self, "انتظر", "هناك عملية تعريب تعمل الآن؛ أعد التشغيل بعد انتهائها.")
        return
    self.restarting = True
    inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
    try:
        self.live.stop() if hasattr(self, "live") and hasattr(self.live, "stop") else None
    except Exception:  # noqa
        pass
    import subprocess
    if sys.platform == "darwin":
        # على الماك يجب أن يُفتح التطبيق نفسه من جديد (لا Python وحده)، بعد أن يُغلق هذا
        # نفتح نفس نسخة التطبيق التي تعمل الآن (لا أي نسخة قديمة أخرى على الجهاز)، ثم نُغلق هذه
        bundle = None
        for pid in (os.getpid(), os.getppid()):
            try:
                r = subprocess.run(["/usr/bin/lsappinfo", "info", "-only", "bundlepath", "-app", "pid=%d" % pid],
                                   capture_output=True, text=True, timeout=5)
                m = re.search(r'"LSBundlePath"\s*=\s*"([^"]+\.app)"', r.stdout or "")
                if m:
                    bundle = m.group(1)
                    break
            except Exception:  # noqa
                pass
        try:
            with open(os.path.join(CACHE_DIR, "restart.flag"), "w") as f:
                f.write(str(time.time()))
        except OSError:
            pass
        cmd = ["/usr/bin/open", "-n", "-a", bundle] if bundle else ["/usr/bin/open", "-n", "-b", "app.gamearabizer"]
        _env = {k: v for k, v in os.environ.items() if k != "ARABIZER_NO_REDIRECT"}
        subprocess.Popen(cmd, env=_env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.live.stop()
        except Exception:  # noqa
            pass
        QtCore.QTimer.singleShot(800, QtWidgets.QApplication.quit)
        return
    os.environ["ARABIZER_NO_REDIRECT"] = "1"
    QtWidgets.QApplication.processEvents()
    os.execv(sys.executable, [sys.executable, inst] + sys.argv[1:])

