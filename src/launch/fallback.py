# @arabizer-part indent=0
# ---------------- سلسلة البدائل: طريقة رسوميات فشلت ← التالية ----------------
# فشل الرسوميات = خروج بخطأ في أول ثوانٍ، أو سطر خطأ رسوميات معروف في سجل Wine. خروج اللاعب بنفسه، أو خروج سليم
# سريع (رمز 0 بلا أخطاء)، أو انهيار بعد لعب طويل ليس فشلاً في الرسوميات. اختيار اللاعب لا يُستبدل أبداً.

FAIL_PATTERNS = ("shared handle", "D3D11CreateDevice", "InitializeEngineGraphics failed", "VK_ERROR_",
                 "Failed to create device")
FALLBACK_EARLY_SECS = 20
FALLBACK_MAX = 3


def launch_failed(session, exit_code, log_text, user_quit):
    """سبب فشل الرسوميات، أو None إن لم يكن فشلاً فيها."""
    if user_quit:
        return None
    hit = next((p for p in FAIL_PATTERNS if p.lower() in (log_text or "").lower()), None)
    if hit and session.elapsed() < 180:
        return "خطأ رسوميات في السجل: %s" % hit
    if session.elapsed() < FALLBACK_EARLY_SECS and exit_code not in (0, None):
        return "أُغلقت بعد %d ثانية برمز %s" % (int(session.elapsed()), exit_code)
    return None


def next_graphics(profile, dx, tried):
    """الطريقة التالية في الترتيب التلقائي (جاهزة أو قابلة للتنزيل)، أو None: اختيار اللاعب، أو نفدت، أو 3 محاولات."""
    if "graphics" in (profile or {}).get("_user", ()) or len(tried) >= FALLBACK_MAX:
        return None
    for st in graphics_auto_order(dx):
        if st in tried:
            continue
        if st == "d3dmetal" and graphics_ready(st) is None:
            continue
        return st
    return None
