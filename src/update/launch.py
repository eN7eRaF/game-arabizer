# @arabizer-part indent=0
def _record_mac_bundle():
    """نحفظ مكان «Game Arabizer.app» حين يُشغَّل منه (لنضع أيقونته)."""
    me = os.path.abspath(__file__)
    if sys.platform == "darwin" and ".app" + os.sep + "Contents" + os.sep + "Resources" in me:
        b = me[:me.index(".app" + os.sep) + 4]
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            open(os.path.join(CACHE_DIR, "mac_bundle.txt"), "w", encoding="utf-8").write(b)
        except OSError:
            pass


def _use_newest_copy():
    """أي نسخة يفتحها المستخدم تشغّل أحدث نسخة موجودة على الجهاز، وتحفظ نفسها إن كانت هي الأحدث.
    هكذا لا يعلق المستخدم مع إصدار قديم إن فتح المجلد القديم بالخطأ."""
    if os.environ.pop("ARABIZER_NO_REDIRECT", None):
        return  # نحذفه حتى لا يرثه التشغيل التالي (زر إعادة التشغيل) فيفتح نسخة قديمة
    me = os.path.abspath(__file__)
    _record_mac_bundle()
    inst = os.path.join(CACHE_DIR, "app", "arabizer.py")
    if os.path.abspath(inst) == me:
        return
    iv = _file_version(inst)
    # إصدار «معطوب» (توقف عند التشغيل ورجعنا عنه) لا يُشغَّل ولا يُثبَّت، حتى لو فتحه المستخدم من مجلد قديم
    bad_me, bad_inst = _guard_is_bad(VERSION), _guard_is_bad(iv)
    try:
        if iv and not bad_inst and (_ver_tuple(iv) > _ver_tuple(VERSION) or bad_me):
            os.environ["ARABIZER_NO_REDIRECT"] = "1"
            os.execv(sys.executable, [sys.executable, inst] + sys.argv[1:])
        if not bad_me and (not iv or bad_inst or _ver_tuple(VERSION) > _ver_tuple(iv)):
            import shutil
            os.makedirs(os.path.dirname(inst), exist_ok=True)
            if iv and not bad_inst:  # نحتفظ بالإصدار السابق للرجوع إليه إن تعطل الجديد
                shutil.copyfile(inst, os.path.join(os.path.dirname(inst), "arabizer_prev.py"))
            shutil.copyfile(me, inst + ".tmp")
            os.replace(inst + ".tmp", inst)
    except Exception:  # noqa
        pass


def gui():
    _use_newest_copy()
    if os.environ.get("ARABIZER_UI") != "tk":
        _guard_begin()  # قبل _setup_crash_log: يقرأ سجل الجلسة السابقة ليعرف إن انهار هذا الإصدار فيها
    _setup_crash_log()
    if os.environ.get("ARABIZER_UI") != "tk" and _ensure_pyside6():
        try:
            rc = qt_gui()
            _guard_mark_healthy()  # أُغلق طبيعياً قبل مهلة الفحص: الإصدار سليم
            _exit_after_gui(rc)
        except Exception as e:  # noqa
            import traceback
            traceback.print_exc()
            if _GUARD["active"] and not _GUARD["healthy"]:
                # إصدار جديد توقف عند التشغيل: نرجع للسابق تلقائياً (لا يعود إن نجح)
                _guard_rollback("خطأ أثناء فتح البرنامج: %s" % e, traceback.format_exc())
            from PySide6 import QtWidgets
            if QtWidgets.QApplication.instance() is not None:
                # لا نشغّل Tk بعد Qt: الجمع بينهما يسبب انهياراً على الماك
                QtWidgets.QApplication.clipboard().setText(traceback.format_exc())
                prev = os.path.join(CACHE_DIR, "app", "arabizer_prev.py")
                pv = _file_version(prev)
                box = QtWidgets.QMessageBox()
                box.setIcon(QtWidgets.QMessageBox.Icon.Critical)
                box.setWindowTitle("معرّب الألعاب")
                box.setText("حدث خطأ أثناء فتح البرنامج:\n%s\n\nنسخت تفاصيل الخطأ إلى الحافظة — الصقها في المحادثة." % e)
                back = None
                if pv and pv != VERSION:
                    back = box.addButton("تشغيل الإصدار السابق (%s)" % pv, QtWidgets.QMessageBox.ButtonRole.AcceptRole)
                box.addButton("إغلاق", QtWidgets.QMessageBox.ButtonRole.RejectRole)
                box.exec()
                if back is not None and box.clickedButton() is back:
                    os.environ["ARABIZER_NO_REDIRECT"] = "1"
                    _mark_clean_exit()
                    os.execv(sys.executable, [sys.executable, prev])
                return 1
    _guard_cancel()  # الواجهة البديلة (Tk) لا تُتابَع
    return tk_gui()


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--web":  # نافذة المتصفح المدمج (عملية مستقلة يشغّلها البرنامج)
        sys.exit(web_helper_main(sys.argv[2:]))
    if len(sys.argv) > 2 and sys.argv[1] == "--chat":  # نافذة دردشة ستيم (عملية مستقلة كذلك)
        sys.exit(steam_chat_main(sys.argv[2:]))
    if len(sys.argv) > 2 and sys.argv[1] == "--steam-exit":  # يغلق ستيم المخفي بعد إغلاق البرنامج
        sys.exit(steam_exit_main(sys.argv[2:]))
    if len(sys.argv) > 1 and sys.argv[1] == "--overlay":  # طبقة الترجمة على شاشة وضع الألعاب الأولى (ستيم دك)
        sys.exit(overlay_helper_main(sys.argv[2:]))
    sys.exit(cli(sys.argv[1:]) if len(sys.argv) > 1 else gui())
