# @arabizer-part indent=0
# =====================================================================
# لغة التصميم: المصدر الوحيد لقيم الواجهة (الألوان، الزوايا، أحجام الخط، المسافات، الحركة)
# الوثيقة: docs/superpowers/specs/2026-12-25-ui-redesign-design.md. لا تُكتب قيمة من هذه في صفحة مباشرة.
# =====================================================================
DS_RADIUS = (8, 12, 16)  # العناصر، البطاقات والأغلفة، النوافذ ورأس اللعبة. 20 فأكثر = دائرة أو شريحة كاملة
DS_RADIUS_OK = (0, 3, 4) + DS_RADIUS  # 3 لخطوط التقدّم والتمرير، 4 للشارات الصغيرة
DS_FONT = (12, 13, 14, 16, 20, 26)  # الشرح، عنوان المجموعة، النص، عنوان النافذة، عنوان الصفحة، عنوان اللعبة. الأكبر في DS_FONT_DISPLAY
DS_FONT_DISPLAY = (32, 56)  # حرف أيقونة الترحيب، ونسبة التعريب الجاري: لا عناوين بهذه الأحجام
DS_SPACE = (4, 8, 12, 16, 20, 24, 32)
DS_RAIL_W = 200  # الشريط الجانبي بأسماء الأقسام
DS_NAV_H = 36  # صف القسم في الشريط
DS_MOTION = {"fast": 150, "base": 200, "dialog": 350, "page": 420}  # تمرير وضغط، رفع ومفاتيح، نافذة، دخول صفحة
DS_PAGE_RISE = 6  # صعود الصفحة عند دخولها (بكسل)

DS_PALETTE = {
    # السطوح: side الشريط، bg الخلفية، panel البطاقة، panel2 المرفوع والنافذة، panel3 ما فوقه.
    # النص أبيض بثلاث درجات على الخلفية: text 92%، muted 62%، faint 40%. الحدود 7% و11%.
    "dark": dict(bg="#141414", side="#101011", panel="#1C1D1F", panel2="#242527", panel3="#2E2F32",
                 text="#EBEBEB", muted="#A6A6A6", faint="#727272", border="#242424", border2="#2E2F32",
                 accent="#E0BC72", accent2="#ECCB88", on_accent="#1A1408", sel="#2A2A2C",
                 ok="#8CCB9B", warn="#F2C94C", bad="#FF8A75", info="#A6A6A6",
                 okbg="#242527", warnbg="#242527", infobg="#242527", badbg="#2E1C1C",
                 track="#2E2F32", wait="#3A3B3E"),
    "light": dict(bg="#f4f5f8", side="#ffffff", panel="#ffffff", panel2="#eceef3", panel3="#e2e5ec",
                  text="#15171d", muted="#5f6575", faint="#6B7180", border="#dcdfe7", border2="#cfd3dd",
                  accent="#1fa971", accent2="#17945f", on_accent="#ffffff", sel="#dff3ea",
                  ok="#1f9d61", warn="#b26b00", bad="#c93c3c", info="#3346b8",
                  okbg="#dff3ea", warnbg="#fbefd9", infobg="#e3e8ff", badbg="#fbe1e1",
                  track="#DCDFE7", wait="#B4BAC6"),
}


def ds_palette(theme):
    """نسخة من ألوان المظهر («light» أو الداكن)، يضيف إليها `qss` لون التمييز وما يُشتق منه."""
    return dict(DS_PALETTE["light" if theme == "light" else "dark"])


def ds_radius(px):
    """أقرب زاوية من السلّم لا تزيد على المطلوب (الزاوية الأكبر من نصف العنصر يتجاهلها Qt)."""
    if px >= 20:
        return px
    return max([r for r in DS_RADIUS_OK if r <= px] or [0])


def ds_font(px):
    """أقرب حجم خط من السلّم؛ أرقام العرض (30 فأكثر) كما هي."""
    if px >= 30:
        return px
    return min(DS_FONT, key=lambda f: (abs(f - px), f))
