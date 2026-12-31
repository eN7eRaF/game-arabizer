# @arabizer-part indent=0
# ---------------- ما ينقص قبل التشغيل: وصف واحد لكل رمز NEED_… ----------------
# installer(progress, step, arg): تثبيت مرة واحدة ثم تُعاد المحاولة. ui: اسم دالة في النافذة لحالة تحتاج حواراً
# (اختيار أداة التشغيل، ستيم لويندوز، مكونات ويندوز). ask: سؤال قبل التثبيت (حجم كبير أو كلمة مرور النظام).
# replay: وسائط play() بعد التثبيت (Wine الثاني: تشغيل بلا فحص تحديث ولا أجزاء).

LAUNCH_NEEDS = {
    NEED_BUILTIN: {"title": "المشغّل المدمج", "window": "المشغّل المدمج",
                   "installer": lambda pr, st, a: install_builtin(pr, st),
                   "msg": "⏳ تجهيز المشغّل المدمج لألعاب Windows: Wine و DXVK (مرة واحدة، حوالي 200 ميغابايت)..."},
    NEED_WINE_ALT: {"title": "نسخة Wine الثانية", "window": "المشغّل المدمج", "replay": (True, True),
                    "installer": lambda pr, st, a: install_wine_alt(pr, st),
                    "msg": "⏳ Wine الحالي ينهار مع هذه اللعبة: تجهيز نسخة Wine ثانية لها (مرة واحدة، حوالي 215 ميغابايت)..."},
    NEED_STEAMWIN: {"title": "Steam لنظام Windows", "ui": "steamwin_play"},
    NEED_WINE_PACKAGES: {"title": "مكونات Windows", "ui": "wine_packages_ui"},
    NEED_RUNNER: {"title": "أداة التشغيل", "ui": "choose_runner"},
    "NEED_NWJS": {"title": "NW.js", "ui": "install_nwjs_ui"},
    "NEED_GRAPHICS": {"title": "طريقة الرسوميات", "window": "المشغّل المدمج", "optional": True,
                      "installer": lambda pr, st, a: graphics_install(a, pr, st),
                      "msg": "⏳ تجهيز طريقة رسوميات أسرع لهذه اللعبة: %s (مرة واحدة)..."},
    "NEED_JAVA": {"title": "Java", "window": "تشغيل بدون Wine",
                  "installer": lambda pr, st, a: java_install(st or (lambda m: None), pr),
                  "msg": "⏳ تجهيز Java لتشغيل اللعبة بدون Wine (مرة واحدة، حوالي 50 ميغابايت)..."},
    "NEED_QSPIDER": {"title": "qSpider", "window": "تشغيل بدون Wine",
                     "installer": lambda pr, st, a: install_qspider(pr, st),
                     "msg": "⏳ تجهيز تشغيل ألعاب QSP على Mac بدون Wine (مرة واحدة)..."},
    "NEED_MKXPZ": {"title": "mkxp-z", "window": "تشغيل بدون Wine",
                   "installer": lambda pr, st, a: install_mkxpz(pr, st),
                   "msg": "⏳ تجهيز تشغيل ألعاب RPG Maker XP/VX/Ace بدون Wine (مرة واحدة، 35 ميغابايت)..."},
    "NEED_GODOT": {"title": "Godot %s", "window": "تشغيل بدون Wine",
                   "installer": lambda pr, st, a: install_godot(a, pr, st),
                   "msg": "⏳ تجهيز تشغيل ألعاب Godot بدون Wine (مرة واحدة، حوالي 70 ميغابايت)..."},
    "NEED_LOVE": {"title": "LÖVE %s", "window": "تشغيل بدون Wine",
                  "installer": lambda pr, st, a: install_love(a, pr, st),
                  "msg": "⏳ تجهيز تشغيل ألعاب LÖVE بدون Wine (مرة واحدة، حوالي 10 ميغابايت)..."},
    "NEED_ELECTRON": {"title": "Electron %s", "window": "تشغيل بدون Wine",
                      "installer": lambda pr, st, a: install_electron(a, pr, st),
                      "msg": "⏳ تجهيز تشغيل هذه اللعبة بدون Wine (Electron %s، مرة واحدة، حوالي 100 ميغابايت)..."},
    "NEED_RENPY_SDK": {"title": "Ren'Py %s", "window": "تشغيل بدون Wine",
                       "installer": lambda pr, st, a: install_renpy_sdk(a, pr, st),
                       "msg": "⏳ تجهيز تشغيل ألعاب Ren'Py %s بدون Wine (مرة واحدة لهذا الإصدار)..."},
    "NEED_RTP": {"title": "RTP", "window": "تشغيل بدون Wine",
                 "installer": lambda pr, st, a: install_rtp(pr, st), "msg": "⏳ تنزيل حزمة RTP...",
                 "ask": ("حزمة RTP", "هذه اللعبة تعتمد على صور وأصوات RPG Maker الأساسية (حزمة RTP) غير المرفقة معها.\n"
                                     "تنزيلها الآن؟ (حوالي 250 ميغابايت، مرة واحدة لكل الألعاب)")},
    "NEED_ROSETTA": {"title": "Rosetta 2", "window": "تشغيل بدون Wine",
                     "installer": lambda pr, st, a: install_rosetta(pr, st), "msg": "⏳ تثبيت Rosetta 2...",
                     "ask": ("Rosetta 2", "هذه اللعبة مبنية بإصدار Ren'Py قديم يحتاج Rosetta 2 من Apple ليعمل على معالجك.\n"
                                          "تثبيته الآن؟ (مجاني، سيطلب النظام كلمة المرور مرة واحدة)")},
}


def need_spec(code):
    """(وصف الرمز، الوسيط بعد «:») أو (None, None) لنص ليس رمزاً."""
    if not isinstance(code, str) or not code.startswith("NEED_"):
        return None, None
    key, _, arg = code.partition(":")
    spec = LAUNCH_NEEDS.get(key)
    return (spec, arg if _ else None) if spec else (None, None)
