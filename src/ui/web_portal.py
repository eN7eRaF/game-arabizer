# @arabizer-part indent=4
# ================= نافذة المواقع الرسمية: تسجيل الدخول للمنصات ومتجر F95zone =================
# متصفح مدمج (QtWebEngine من PySide6-Addons) بملف تعريف دائم خاص بالبرنامج: تكتب اسمك وكلمة المرور في صفحة
# المنصة نفسها (ومعها التحقق بخطوتين، Steam Guard بالباركود، الكابتشا…)، والبرنامج يأخذ جلسة الدخول فقط.
WEB_LOGIN = {
    "steam": ("https://steamcommunity.com/login/home/?goto=%2Fmy%2F", "Steam — سجّل دخولك أو امسح الباركود بتطبيق Steam"),
    "epic": (EPIC_LOGIN_URL, "Epic Games — تسجيل الدخول"),
    "gog": (GOG_LOGIN_URL, "GOG — تسجيل الدخول"),
    "itch": ("https://itch.io/login", "itch.io — تسجيل الدخول"),
    "f95": ("https://f95zone.to/login/", "F95zone — تسجيل الدخول"),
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
