# @arabizer-part indent=4
# ================= نافذة المواقع الرسمية: تسجيل الدخول للمنصات ومتجر F95zone =================
# متصفح مدمج (QtWebEngine من PySide6-Addons) بملف تعريف دائم خاص بالبرنامج: تكتب اسمك وكلمة المرور في صفحة
# المنصة نفسها (ومعها التحقق بخطوتين، Steam Guard بالباركود، الكابتشا…)، والبرنامج يأخذ جلسة الدخول فقط.
WEB_LOGIN = {
    "steam": ("https://steamcommunity.com/login/home/?goto=%2Fmy%2F", "Steam — ادخل أو امسح الباركود بتطبيق Steam"),
    "epic": (EPIC_LOGIN_URL, "Epic Games — الدخول"),
    "gog": (GOG_LOGIN_URL, "GOG — الدخول"),
    "itch": (ITCH_AUTH_URL, "itch.io — الدخول"),
    "amazon": (AMAZON_RETURN, "Amazon Games — الدخول"),
    "f95": ("https://f95zone.to/login/", "F95zone — الدخول"),
}
F95_STORE = "https://f95zone.to/sam/latest_alpha/"


def web_engine_installed():
    """المتصفح المدمج (QtWebEngine) مثبت؟ لا نستورده هنا: يعمل في عملية مستقلة (انهياره لا يُسقط البرنامج)."""
    import importlib.util
    try:
        return importlib.util.find_spec("PySide6.QtWebEngineWidgets") is not None
    except Exception:  # noqa
        return False


def web_engine():
    """True إن كان المتصفح المدمج مثبتاً، وإلا None (للتوافق مع الاستدعاءات القديمة)."""
    return True if web_engine_installed() else None


DL_THUMB_W, DL_THUMB_H = 80, 45  # صورة صف التنزيل (16:9)


class _WebDl:
    """تنزيل يجري داخل نافذة F95zone أو صفحة ناشر (عملية منفصلة): أوامر صفحة التنزيلات تُرسل لها عبر stdin."""

    def __init__(self, win, key, proc="f95_proc"):
        self.win, self.key, self.proc = win, key, proc

    def _send(self, cmd):
        pr = getattr(self.win, self.proc, None)
        if pr is not None and pr.state() == QtCore.QProcess.ProcessState.Running:
            self.win.web_send(pr, cmd=cmd, key=self.key)
            return True
        return False  # النافذة أُغلقت: المتصل يتصرف (مراجعة Graphify لـ #86)

    def pause(self):
        return self._send("pause")

    def resume(self):
        return self._send("resume")

    def cancel(self):
        return self._send("cancel")
