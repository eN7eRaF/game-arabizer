# @arabizer-part indent=0
# =====================================================================
# خريطة الإعدادات: الأقسام وأسماؤها، والمفاتيح القديمة، ومكان كل قسم كما يُكتب للاعب
# =====================================================================
SETTINGS_SECTIONS = (("translate", "الترجمة"), ("platforms", "المنصات"), ("library", "المكتبة"), ("look", "المظهر"),
                     ("windows", "ألعاب Windows"), ("storage", "التخزين"), ("app", "البرنامج والتحديثات"),
                     ("help", "المساعدة والخصوصية"))
SETTINGS_PLATFORMS = ("steam", "gog", "epic", "itch", "amazon", "f95")  # ترتيب شريط «المنصات»؛ منصة جديدة = مفتاحها هنا
SETTINGS_PAGES = {"notes": ("app", "ملاحظات التحديث")}  # صفحة تُفتح من داخل قسم
# مفاتيح ما قبل 5.196: محفوظة عند اللاعبين (settings_sec)
SETTINGS_OLD = {"display": "translate", "accounts": "platforms", "general": "look", "big": "look", "updates": "app",
                "about": "app", "support": "help"}
# كلمة البحث كما يكتبها اللاعب ← الاسم المكتوب في الإعدادات. الأطول أولاً
SETTINGS_WORDS = (("ستيم ديك", "steam deck"), ("ستيم دك", "steam deck"), ("ستيم", "steam"), ("ويندوز", "windows"), ("الماك", "mac"),
                  ("ماك", "mac"), ("لينكس", "linux"), ("قوقل", "google"), ("جوجل", "google"), ("غوغل", "google"),
                  ("مايكروسوفت", "microsoft"), ("يوتيوب", "youtube"), ("ايبك", "epic"), ("ابيك", "epic"), ("جوج", "gog"),
                  ("ايتش", "itch"), ("امازون", "amazon"), ("يونيتي", "unity"), ("بروتون", "proton"), ("واين", "wine"), ("اولاما", "ollama"))


def settings_path(key):
    """مكان القسم كما يراه اللاعب: «الإعدادات ← المنصات ← Steam»."""
    names = dict(SETTINGS_SECTIONS)
    key = SETTINGS_OLD.get(key, key)
    if key in SETTINGS_PLATFORMS:
        way = [names["platforms"], STORE_NAMES[key]]
    elif key in SETTINGS_PAGES:
        way = [names[SETTINGS_PAGES[key][0]], SETTINGS_PAGES[key][1]]
    else:
        way = [names[key]]
    return " ← ".join(["الإعدادات"] + way)


def settings_norm(t):
    """نص للمقارنة في البحث: بلا تشكيل ولا علامات اتجاه، والهمزات واحدة، والأسماء المعرّبة بالإنجليزية كما تُكتب في الواجهة."""
    t = re.sub("[\u064B-\u0652ـ\u200e\u200f\u2066-\u2069]", "", (t or "").lower())
    t = re.sub("[أإآ]", "ا", t)
    for ar, en in SETTINGS_WORDS:
        t = t.replace(ar, en)
    return t
