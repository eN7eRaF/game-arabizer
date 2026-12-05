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
    try:
        if iv and _ver_tuple(iv) > _ver_tuple(VERSION):
            os.environ["ARABIZER_NO_REDIRECT"] = "1"
            os.execv(sys.executable, [sys.executable, inst] + sys.argv[1:])
        if not iv or _ver_tuple(VERSION) > _ver_tuple(iv):
            import shutil
            os.makedirs(os.path.dirname(inst), exist_ok=True)
            if iv:  # نحتفظ بالإصدار السابق للرجوع إليه إن تعطل الجديد
                shutil.copyfile(inst, os.path.join(os.path.dirname(inst), "arabizer_prev.py"))
            shutil.copyfile(me, inst + ".tmp")
            os.replace(inst + ".tmp", inst)
    except Exception:  # noqa
        pass


def gui():
    _use_newest_copy()
    _setup_crash_log()
    if os.environ.get("ARABIZER_UI") != "tk" and _ensure_pyside6():
        try:
            return qt_gui()
        except Exception as e:  # noqa
            import traceback
            traceback.print_exc()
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
    return tk_gui()


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]) if len(sys.argv) > 1 else gui())
