# @arabizer-part indent=0
# =====================================================================
# 0) حارس بدء التشغيل: إن توقف إصدار جديد عند التشغيل يرجع البرنامج للإصدار السابق وحده ويحفظ تقرير الخطأ
# =====================================================================
# كل إصدار يُعتبر «جديداً على هذا الجهاز» حتى يفتح نافذته ويبقى سليماً بضع ثوانٍ (أو يُغلق بشكل طبيعي).
# وهو جديد، أي خطأ غير معالج في الواجهة، أو انهيار (Fatal Python error) في الجلسة السابقة، أو تشغيلتان
# متتاليتان لم تكتملا (تجمّد / إغلاق قسري) = توقف عند التشغيل: نعيد arabizer_prev.py مكانه، نسجّل الإصدار
# «معطوباً» فلا يُنزَّل مرة أخرى (يُنزَّل الإصدار الذي بعده فقط)، ونحفظ التقرير في logs/rollback-*.log.
# هذا الجزء في أول الملف ولا يعتمد إلا على مكتبات Python الأساسية، ليعمل حتى لو تعطّل ما بعده.
_GUARD_HOME = os.path.join(os.path.expanduser("~"), ".game_arabizer")
_GUARD_APP = os.path.join(_GUARD_HOME, "app")
_GUARD_FILE = os.path.join(_GUARD_APP, "startup.json")
_GUARD_LOGS = os.path.join(_GUARD_HOME, "logs")
_GUARD = {"active": False, "healthy": False, "errors": [], "hook0": None, "uhook0": None}


def _guard_load():
    try:
        with open(_GUARD_FILE, encoding="utf-8") as f:
            st = json.load(f)
        if isinstance(st, dict):
            st.setdefault("healthy", [])
            st.setdefault("bad", {})
            return st
    except Exception:  # noqa
        pass
    return {"healthy": [], "bad": {}}


def _guard_save(st):
    try:
        os.makedirs(_GUARD_APP, exist_ok=True)
        with open(_GUARD_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
        os.replace(_GUARD_FILE + ".tmp", _GUARD_FILE)
    except Exception:  # noqa
        pass


def _guard_file_version(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            m = re.search(r'^VERSION = "([0-9.]+)"', f.read(4000), re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def _guard_is_bad(v):
    """إصدار توقف عند التشغيل على هذا الجهاز ورجعنا عنه: لا نثبّته ولا نشغّله مرة أخرى."""
    return bool(v) and v in _guard_load().get("bad", {})


def _guard_write_report(reason, details=""):
    """يحفظ تقرير التوقف (السبب + التفاصيل + سجل الجلسة) ويعيد مساره."""
    try:
        os.makedirs(_GUARD_LOGS, exist_ok=True)
        path = os.path.join(_GUARD_LOGS, "rollback-%s-%s.log" % (VERSION, time.strftime("%Y%m%d-%H%M%S")))
        sess = ""
        try:
            with open(os.path.join(_GUARD_LOGS, "session.log"), encoding="utf-8", errors="replace") as f:
                sess = f.read()[-20000:]
        except OSError:
            pass
        with open(path, "w", encoding="utf-8") as f:
            f.write("Game Arabizer %s | %s | Python %s\n" % (VERSION, sys.platform, sys.version.split()[0]))
            f.write("توقف عند التشغيل: %s\n\n%s\n" % (reason, details or ""))
            if sess:
                f.write("\n----- session.log -----\n" + sess)
        return path
    except Exception:  # noqa
        return None


def _guard_rollback(reason, details=""):
    """يرجع للإصدار السابق ويشغّله بدل هذا الإصدار. لا يعود إن نجح؛ يعيد False إن لم يوجد إصدار سابق صالح."""
    import shutil
    report = _guard_write_report(reason, details)
    inst = os.path.join(_GUARD_APP, "arabizer.py")
    prev = os.path.join(_GUARD_APP, "arabizer_prev.py")
    pv = _guard_file_version(prev)
    st = _guard_load()
    st["bad"][VERSION] = {"time": time.strftime("%Y-%m-%d %H:%M"), "reason": reason, "report": report}
    st.pop("pending", None)
    if not pv or pv == VERSION or pv in st["bad"]:
        st["bad"].pop(VERSION, None)  # لا بديل نرجع إليه: لا نحظر الإصدار الوحيد الموجود
        _guard_save(st)
        return False
    try:
        if os.path.isfile(inst) and _guard_file_version(inst) == VERSION:
            shutil.copyfile(inst, os.path.join(_GUARD_APP, "arabizer_bad.py"))  # للتشخيص
        shutil.copyfile(prev, inst + ".tmp")
        os.replace(inst + ".tmp", inst)
    except Exception:  # noqa
        st["bad"].pop(VERSION, None)
        _guard_save(st)
        return False
    _guard_save(st)
    _GUARD["active"] = False
    try:  # يصلنا أن هذا الإصدار تعطّل على جهاز ما، قبل أن يُبلّغ أحد
        tel_capture_msg("رجوع تلقائي من %s إلى %s: %s" % (VERSION, pv, reason), level="fatal",
                        tags={"kind": "rollback", "rolled_to": pv}, extra={"details": (details or "")[-8000:]},
                        wait=True, fingerprint="rollback:%s:%s" % (VERSION, reason[:60]))
    except Exception:  # noqa
        pass
    try:
        sys.stderr.write("\nROLLBACK %s -> %s: %s\n" % (VERSION, pv, reason))
        sys.stderr.flush()
    except Exception:  # noqa
        pass
    os.environ["ARABIZER_NO_REDIRECT"] = "1"
    os.environ["ARABIZER_ROLLED_BACK"] = json.dumps({"from": VERSION, "to": pv, "report": report or ""})
    os.execv(sys.executable, [sys.executable, inst])
    return False  # لا نصل هنا


def _guard_excepthook(tp, val, tb):
    hook0 = _GUARD["hook0"] or sys.__excepthook__
    try:
        hook0(tp, val, tb)
    except Exception:  # noqa
        pass
    _guard_on_error(tp, val, tb, fatal=True)  # خطأ لم يعالجه أحد: البرنامج لا يعمل


def _guard_prev_known_good():
    """هل الإصدار السابق فتح سليماً على هذا الجهاز من قبل؟"""
    pv = _guard_file_version(os.path.join(_GUARD_APP, "arabizer_prev.py"))
    return bool(pv) and pv != VERSION and pv in _guard_load()["healthy"]


def _qt_deleted_error(tp, val):
    """«Internal C++ object … already deleted»: مؤقت أو حركة وصلت بعد إغلاق عنصرها (تنقّل سريع).
    و«Signal source has been deleted»: خيط خلفي أنهى عمله بعد إغلاق النافذة وأراد إشعارها.
    غير ضار: لا نافذة خطأ للمستخدم ولا يُحسب توقفاً."""
    return tp is not None and issubclass(tp, RuntimeError) and (
        "already deleted" in str(val) or "Signal source has been deleted" in str(val))


def _guard_on_error(tp, val, tb, fatal=False):
    """خطأ غير معالج والإصدار ما زال «جديداً» (لم تكتمل مهلة الفتح).
    fatal: البرنامج لم يستطع الفتح أصلاً ← نرجع للسابق دائماً.
    غير ذلك (خطأ داخل الواجهة والنافذة مفتوحة، مثل توقف 5.60.1): نرجع فقط إن كان الإصدار السابق فتح سليماً
    على هذا الجهاز — أي أن الخطأ جديد في هذا الإصدار وليس مشكلة قديمة في جهاز المستخدم أو مكتبته.
    تستدعيه أيضاً معالجة الأخطاء الخاصة بالواجهة (qt_gui تستبدل sys.excepthook بنافذة رسالة)."""
    if not _GUARD["active"] or _GUARD["healthy"] or issubclass(tp, (KeyboardInterrupt, SystemExit)):
        return
    if not fatal and _qt_deleted_error(tp, val):
        return
    import traceback
    det = "".join(traceback.format_exception(tp, val, tb))
    _GUARD["errors"].append(det)
    if fatal or _guard_prev_known_good():
        _guard_rollback("خطأ أثناء فتح البرنامج: %s: %s" % (tp.__name__, val), det)


def _guard_unraisablehook(u):
    """PySide6 يبلّغ عن أخطاء دوال الواجهة (مثل resizeEvent — سبب توقف 5.60.1) عبر unraisablehook لا excepthook."""
    hook0 = _GUARD.get("uhook0") or sys.__unraisablehook__
    try:
        hook0(u)
    except Exception:  # noqa
        pass
    if not _GUARD["active"] or _GUARD["healthy"] or u.exc_type is None:
        return
    if issubclass(u.exc_type, (KeyboardInterrupt, SystemExit)) or _qt_deleted_error(u.exc_type, u.exc_value):
        return
    import traceback
    me = os.path.abspath(__file__)
    frames = traceback.extract_tb(u.exc_traceback) if u.exc_traceback else []
    if not any(os.path.abspath(f.filename) == me for f in frames):
        return  # خطأ من مكتبة أخرى أثناء التنظيف: ليس من البرنامج
    det = "%s\n%s" % (u.err_msg or "", "".join(traceback.format_exception(u.exc_type, u.exc_value, u.exc_traceback)))
    _GUARD["errors"].append(det)
    if _guard_prev_known_good():
        _guard_rollback("خطأ في الواجهة أثناء الفتح: %s: %s" % (u.exc_type.__name__, u.exc_value), det)


def _guard_install_hooks():
    if sys.excepthook is not _guard_excepthook:
        _GUARD["hook0"] = sys.excepthook
        sys.excepthook = _guard_excepthook
    if getattr(sys, "unraisablehook", None) is not None and sys.unraisablehook is not _guard_unraisablehook:
        _GUARD["uhook0"] = sys.unraisablehook
        sys.unraisablehook = _guard_unraisablehook


def _guard_restore_hooks():
    if _GUARD["hook0"] is not None and sys.excepthook is _guard_excepthook:
        sys.excepthook = _GUARD["hook0"]
    if _GUARD.get("uhook0") is not None and getattr(sys, "unraisablehook", None) is _guard_unraisablehook:
        sys.unraisablehook = _GUARD["uhook0"]


def _guard_session_crashed():
    try:
        with open(os.path.join(_GUARD_LOGS, "session.log"), encoding="utf-8", errors="replace") as f:
            old = f.read()
    except OSError:
        return None
    if "CLEAN_EXIT" in old:
        return None
    if "Fatal Python error" in old or "Segmentation" in old or "Traceback" in old:
        return old[-20000:]
    return None


def _guard_begin():
    """يُستدعى قبل فتح الواجهة. إصدار لم يثبت سلامته بعد: نتابعه، ونرجع عنه إن كانت محاولاته السابقة فشلت."""
    st = _guard_load()
    if VERSION in st["healthy"]:
        _GUARD["active"] = False
        _GUARD["healthy"] = True  # سبق أن فتح سليماً على هذا الجهاز
        return
    pend = st.get("pending") or {}
    tries = int(pend.get("tries") or 0) if pend.get("version") == VERSION else 0
    if tries:
        crash = _guard_session_crashed()
        if crash or tries >= 2:
            why = "انهار في التشغيل السابق" if crash else "لم يكتمل فتحه %d مرات متتالية (تجمّد أو أُغلق قسراً)" % tries
            _guard_rollback(why, crash or "")
            st = _guard_load()  # لم يوجد إصدار سابق: نكمل بهذا
    st["pending"] = {"version": VERSION, "tries": tries + 1, "time": time.time()}
    _guard_save(st)
    _GUARD["active"] = True
    _guard_install_hooks()


def _guard_mark_healthy(ok=True):
    """النافذة فُتحت وبقيت سليمة (أو أُغلق البرنامج طبيعياً): هذا الإصدار صالح على هذا الجهاز."""
    if not _GUARD["active"] or _GUARD["healthy"]:
        return
    if not ok:
        return  # النافذة لم تظهر: يبقى «قيد التجربة»، وتشغيلتان كهذه = رجوع للسابق
    st = _guard_load()
    st.pop("pending", None)
    if _GUARD["errors"]:
        # فتح مع أخطاء في الواجهة لكن لا إصدار سابق سليم نقارن به: لا نرجع، ونحفظ التقرير للتشخيص (مرة لكل إصدار)
        if (st.get("warn") or {}).get("version") != VERSION:
            st["warn"] = {"version": VERSION, "time": time.strftime("%Y-%m-%d %H:%M"),
                          "report": _guard_write_report("فتح مع أخطاء في الواجهة",
                                                        "\n\n".join(_GUARD["errors"])[-20000:])}
    else:
        _GUARD["healthy"] = True
        st["healthy"] = ([v for v in st["healthy"] if v != VERSION] + [VERSION])[-30:]
        st["bad"].pop(VERSION, None)
    _GUARD["active"] = False
    _guard_save(st)
    _guard_restore_hooks()


def _guard_cancel():
    """إيقاف المتابعة لهذه الجلسة (مثلاً حين تُستخدم الواجهة البديلة)."""
    _GUARD["active"] = False
    _guard_restore_hooks()
    st = _guard_load()
    if (st.get("pending") or {}).get("version") == VERSION:
        st.pop("pending", None)
        _guard_save(st)


def _guard_delay_ms():
    try:
        return max(500, int(os.environ.get("ARABIZER_HEALTHY_MS") or 8000))
    except ValueError:
        return 8000


def _guard_rolled_back_info():
    """بعد الرجوع التلقائي: معلومات الإصدار الذي توقف (لإظهار إشعار للمستخدم)، مرة واحدة."""
    raw = os.environ.pop("ARABIZER_ROLLED_BACK", None)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


if __name__ == "__main__" and len(sys.argv) == 1:
    # تشغيل الواجهة: أي خطأ يوقف تحميل الملف نفسه (قبل أن تُفتح النافذة) يرجع للإصدار السابق أيضاً
    _GUARD["active"] = VERSION not in _guard_load()["healthy"]
    _guard_install_hooks()

