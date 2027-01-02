# @arabizer-part indent=0
# =====================================================================
# 8c) وحدة التحكم المشتركة بين الواجهات: التعريب بضغطة + مكتبة الألعاب + الحفظ
# =====================================================================
def rgss_ui_live_loop(live, stop=None):
    """ترجمة مباشرة لواجهات ألعاب RPG Maker XP/VX/Ace: اللعبة تكتب النصوص الإنجليزية التي ترسمها سكربتاتها
    في arabizer_ui_missing.txt، فنترجمها ونكتبها في arabizer_ui.tsv لتقرأها اللعبة وهي تعمل."""
    offs = {}
    while not (stop and stop.is_set()):
        try:
            for g in lib_load():
                if g.get("engine") != "rgss" or not g.get("path"):
                    continue
                miss = os.path.join(g["path"], "arabizer_ui_missing.txt")
                try:
                    size = os.path.getsize(miss)
                except OSError:
                    continue
                off = offs.get(miss)
                tsv = os.path.join(g["path"], "arabizer_ui.tsv")
                if off is None:
                    off = 0
                if size <= off:
                    offs[miss] = min(off, size)
                    continue
                with open(miss, "rb") as f:
                    f.seek(off)
                    chunk = f.read()
                cut = chunk.rfind(b"\n") + 1
                offs[miss] = off + cut
                have = set()
                try:
                    with open(tsv, encoding="utf-8", errors="replace") as f:
                        have = {ln.split("\t", 1)[0] for ln in f}
                except OSError:
                    pass
                todo = []
                for ln in chunk[:cut].decode("utf-8", "replace").split("\n"):
                    ln = ln.strip("\r")
                    if ln and ln not in have and ln not in todo and looks_translatable(ln) and len(ln) < 300:
                        todo.append(ln)
                rows = []
                for t in todo:
                    try:
                        out = live.translate(t, "reshape_reverse", wait=60, wrap=0)
                    except Exception:  # noqa
                        continue
                    if out and out != t:
                        rows.append("%s\t%s\n" % (t, out.replace("\t", " ").replace("\n", " ")))
                if rows:
                    with open(tsv, "a", encoding="utf-8") as f:
                        f.writelines(rows)
                try:
                    with open(os.path.join(CACHE_DIR, "logs", "rgss_ui.txt"), "a", encoding="utf-8") as f:
                        f.write("%s %s: %d new, %d translated\n" % (time.strftime("%H:%M:%S"), g.get("name"), len(todo), len(rows)))
                except OSError:
                    pass
        except Exception:  # noqa
            pass
        time.sleep(2)


LIB_PATH = os.path.join(CACHE_DIR, "library.json")


class Callbacks:
    """قنوات التواصل بين المحرك والواجهة (أي واجهة)."""

    def __init__(self, log=print, status=print, progress=None, stage=None, stop=None, service=None):
        self.log = log
        self.status = status
        self.progress = progress or (lambda d, n: None)
        self.stage = stage or (lambda i: None)
        self.stop = stop or threading.Event()
        self.service = service or (lambda p, why: None)  # انتقل التحسين إلى خدمة p لأن why


SLOW_PROVIDERS = ("ollama", "lmstudio", "custom")


def is_ai_provider(p):
    """خدمة ذكاء اصطناعي (بطيئة/بحصة): تُستخدم لتحسين الترجمة في الخلفية لا للترجمة الأساسية."""
    return p in SLOW_PROVIDERS or (PROVIDER_SPECS.get(p) or {}).get("group") == "ذكاء اصطناعي"


def refine_enabled(root):
    """تحسين الترجمة بالذكاء الاصطناعي مفعّل لهذه اللعبة؟ (يُطفأ من قائمة اللعبة)."""
    return (lib_get(root) or {}).get("refine_on", True) is not False


def make_live_translator(cfg, root=None):
    """للترجمة أثناء اللعب: النماذج المحلية بطيئة جداً، فنستخدم خدمة سريعة إلا إذا اختار المستخدم غير ذلك."""
    if is_ai_provider(cfg.get("provider")) and cfg.get("live_fast", True):
        t = Translator(cfg.get("live_fast_provider", "google"), source_lang=(cfg.get("source_lang") or "auto"),
                       glossary=list(cfg.get("glossary") or []) + names_glossary(root), expand=actor_words(root))
        t.faithful = cfg.get("faithful", True) is not False
        return t
    return make_translator(cfg, root)


def make_translator(cfg, root=None):
    notes = cfg.get("notes", "")
    e = lib_get(root) if root else None
    if e and e.get("name"):
        notes = ("Game title: %s\n" % e["name"]) + notes
    kin = [(a, b) for a, b, _cs, soft in names_glossary(root) if soft]
    if kin:  # للذكاء الاصطناعي: كلمات القرابة تُترجم بمعناها مع الضمير الصحيح (your Sis ← أختك)
        notes += ("\nFamily terms used as character names (translate by meaning with the right possessive, "
                  "e.g. 'your Sis' = أختك): " + ", ".join("%s = %s" % (a, b) for a, b in kin[:20]))
    t = Translator(cfg.get("provider", "google"), cfg.get("api_key", "").strip(), cfg.get("model", "").strip(),
                      cfg.get("base_url", "").strip(), (cfg.get("source_lang") or "auto").strip(),
                      notes, glossary=list(cfg.get("glossary") or []) + names_glossary(root), region=cfg.get("region", ""),
                      expand=actor_words(root))
    t.faithful = cfg.get("faithful", True) is not False
    if root:
        t.card, t.card_kinds = game_card(root)
    return t


# ---------------- ترجمة سريعة أولاً ثم تحسين بالنموذج المحلي في الخلفية ----------------
def _draft_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "drafts", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def drafts_load(root):
    try:
        return set(json.load(open(_draft_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return set()


def drafts_save(root, drafts):
    p = _draft_path(root)
    try:
        if not drafts:
            if os.path.exists(p):
                os.remove(p)
            return
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(sorted(drafts), f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


# ---------------- «هذه الجملة غلط»: F8 داخل اللعبة ----------------
def _flags_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "flags", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def flags_load(root):
    try:
        return list(json.load(open(_flags_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return []


def flags_save(root, flags):
    p = _flags_path(root)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(list(dict.fromkeys(flags)), f, ensure_ascii=False)
        os.replace(p + ".tmp", p)
    except OSError:
        pass


def _flag_words(t):
    """كلمات النص العربي بترتيبها المنطقي، سواء كان النص مكتوباً عادياً أو مجهّزاً للعرض (أشكال الحروف + معكوس)."""
    import unicodedata
    t = t or ""
    vis = bool(re.search("[\uFB50-\uFDFF\uFE70-\uFEFF\u202d\u202e]", t))
    if vis:  # لام-ألف المركّبة: نفكّها بالعكس كي تعود صحيحة بعد قلب الكلمة
        t = re.sub("[\uFEF5-\uFEFC]", lambda m: unicodedata.normalize("NFKC", m.group())[::-1], t)
    t = unicodedata.normalize("NFKC", t)
    t = re.sub(r"\x1b\S*|\\[A-Za-z]+(\[[^\]]*\]|<[^>]*>)?|<[^>]*>|\{[^}]*\}|\[[^\]]*\]", " ", t)
    t = re.sub("[\u064B-\u065F\u0670\u0640]", "", t)
    words = re.findall("[\u0621-\u064A]+", t)
    return {w[::-1] if vis else w for w in words}


def collect_flags(root, info, proj):
    """يقرأ ما أبلغت عنه داخل اللعبة (F8) ويطابقه مع نصوص المشروع. يعيد قائمة النصوص الأصلية المُبلّغ عنها."""
    flags = flags_load(root)
    dirs = {root, os.path.join(root, "www"), os.path.join(root, "game")}
    for k in ("game_dir", "data_dir"):
        if info and info.get(k):
            dirs.add(info[k])
            dirs.add(os.path.dirname(info[k]))
    entries = []
    for d in dirs:
        fp = os.path.join(d, "arabizer_flags.txt")
        if not os.path.isfile(fp):
            continue
        try:
            raw = open(fp, encoding="utf-8", errors="replace").read()
            os.replace(fp, fp + ".read")
        except OSError:
            continue
        for ln in raw.splitlines():
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if isinstance(e, dict):
                if e.get("hex"):
                    try:
                        e["text"] = bytes.fromhex(e["hex"]).decode("utf-8", "replace")
                    except ValueError:
                        pass
                entries.append(e)
    if not entries:
        return flags
    srcs = list(dict.fromkeys(proj.sources()))
    have = set(srcs)
    words = None
    for e in entries:
        s = e.get("src")
        if s and s in have:
            flags.append(s)
            continue
        text = e.get("text") or ""
        if text in have:
            flags.append(text)
            continue
        W = _flag_words(text)
        if not W:
            continue
        if words is None:
            words = [(x, _flag_words(proj.memory.get(x, ""))) for x in srcs if proj.memory.get(x)]
        scored = []
        for x, T in words:
            if T and len(T & W) >= max(1, int(len(T) * 0.8 + 0.5)):
                scored.append((len(T & W), x))
        scored.sort(key=lambda a: -a[0])
        flags.extend(x for _, x in scored[:6])
    flags = list(dict.fromkeys(flags))
    flags_save(root, flags)
    return flags


def fast_first_enabled(cfg):
    """الترجمة الأساسية بـ Google/Microsoft أولاً (لتلعب فوراً) ثم يحسّنها الذكاء الاصطناعي المختار في الخلفية."""
    return is_ai_provider(cfg.get("provider")) and cfg.get("fast_first", True)


# عبارات قوائم الألعاب الشائعة: ترجمتها ثابتة (المترجم الآلي يخطئ فيها، مثل Quit = «الإقلاع عن التدخين»)
KNOWN_UI = {
    "Are you sure you want to quit?": "هل أنت متأكد أنك تريد الخروج؟",
    "Are you sure you want to quit the game?": "هل أنت متأكد أنك تريد الخروج من اللعبة؟",
    "Are you sure you want to return to the main menu?\nThis will lose unsaved progress.":
        "هل أنت متأكد أنك تريد العودة إلى القائمة الرئيسية؟\nسيضيع التقدم غير المحفوظ.",
    "Are you sure you want to return to the main menu?": "هل أنت متأكد أنك تريد العودة إلى القائمة الرئيسية؟",
    "Are you sure you want to overwrite your save?": "هل أنت متأكد أنك تريد الحفظ فوق هذا الحفظ؟",
    "Are you sure you want to delete this save?": "هل أنت متأكد أنك تريد حذف هذا الحفظ؟",
    "Loading will lose unsaved progress.\nAre you sure you want to do this?":
        "التحميل سيُضيّع التقدم غير المحفوظ.\nهل أنت متأكد؟",
    "Are you sure you want to skip unseen dialogue to the next choice?":
        "هل تريد تخطي الحوار غير المقروء حتى الخيار التالي؟",
    "Are you sure you want to skip to the next choice?": "هل تريد التخطي إلى الخيار التالي؟",
    "Are you sure you want to end the replay?": "هل تريد إنهاء الإعادة؟",
    "Are you sure you want to begin skipping?": "هل تريد بدء التخطي؟",
    "Yes": "نعم", "No": "لا", "Quit": "خروج", "Exit": "خروج", "Shutdown": "خروج", "Exit Game": "الخروج من اللعبة",
    "Start": "ابدأ", "Load": "تحميل", "Save": "حفظ", "Preferences": "الإعدادات", "Prefs": "الإعدادات",
    "Options": "الخيارات", "Settings": "الإعدادات", "About": "حول اللعبة", "Help": "مساعدة", "Return": "رجوع",
    "Back": "رجوع", "History": "السجل", "Skip": "تخطي", "Auto": "تلقائي", "Q.Save": "حفظ سريع",
    "Q.Load": "تحميل سريع", "Quick Save": "حفظ سريع", "Quick Load": "تحميل سريع", "Main Menu": "القائمة الرئيسية",
    "New Game": "لعبة جديدة", "Continue": "متابعة", "To Title": "إلى الشاشة الرئيسية", "Title": "الشاشة الرئيسية",
    "Display": "العرض", "Window": "نافذة", "Fullscreen": "ملء الشاشة", "Rollback Side": "جهة الرجوع",
    "Disable": "تعطيل", "Left": "يسار", "Right": "يمين", "Unseen Text": "النص غير المقروء",
    "After Choices": "بعد الخيارات", "Transitions": "الانتقالات", "Text Speed": "سرعة النص",
    "Auto-Forward Time": "وقت التقدم التلقائي", "Music Volume": "مستوى الموسيقى", "Sound Volume": "مستوى المؤثرات",
    "Voice Volume": "مستوى الأصوات", "Mute All": "كتم الكل", "Automatic saves": "حفظ تلقائي",
    "Quick saves": "حفظات سريعة", "Empty Slot": "خانة فارغة", "Language": "اللغة", "Gallery": "المعرض",
    "Extras": "إضافات", "Credits": "الشكر", "Replay": "إعادة", "Patreon": "Patreon", "Discord": "Discord",
    "On": "تشغيل", "Off": "إيقاف", "OK": "موافق", "Ok": "موافق", "Confirm": "تأكيد", "Cancel": "إلغاء",
    "Close": "إغلاق", "Apply": "تطبيق", "Default": "افتراضي", "Reset": "إعادة ضبط", "Select": "اختيار",
    "Next": "التالي", "Previous": "السابق", "Up": "أعلى", "Down": "أسفل", "Keyboard": "لوحة المفاتيح",
    "Gamepad": "يد التحكم", "Controller": "يد التحكم", "Mouse": "الماوس", "Sound": "الصوت", "Graphics": "الرسوميات",
    "Steam Settings": "إعدادات Steam", "Normal": "عادي", "Slow": "بطيء", "Fast": "سريع", "Medium": "متوسط",
    "High": "عالٍ", "Low": "منخفض", "Read": "المقروء", "Battle": "المعركة", "Vibration": "الاهتزاز",
    "Press Any Button": "اضغط أي زر", "Press any button": "اضغط أي زر", "Press Any Key": "اضغط أي مفتاح",
    "Loading": "جارٍ التحميل", "Loading...": "جارٍ التحميل...", "Saving": "جارٍ الحفظ", "Saving...": "جارٍ الحفظ...",
}
# مصطلحات قوائم ألعاب تقمّص الأدوار والحركة: المترجم الآلي يعطي الكلمة وحدها معناها العام
# (FINAL FANTASY: Party «حفلة» أو «حزب»، Scenario «سيناريو»)، فترجمتها هنا كما في الألعاب المعرّبة
GAME_TERMS = {
    "Party": "الفريق", "Party Members": "أعضاء الفريق", "Formation": "التشكيل", "Reserve": "الاحتياط",
    "Monster": "الوحش", "Monsters": "الوحوش", "Enemy": "العدو", "Enemies": "الأعداء", "Boss": "الزعيم",
    "Bestiary": "موسوعة الوحوش", "Scenario": "القصة", "Story": "القصة", "Chapter": "الفصل", "Quest": "المهمة",
    "Quests": "المهام", "Main Quest": "المهمة الرئيسية", "Side Quest": "مهمة جانبية", "Objective": "الهدف",
    "Item": "عنصر", "Items": "العناصر", "Key Items": "العناصر المهمة", "Consumables": "المستهلكات",
    "Inventory": "الحقيبة", "Leave": "مغادرة", "Equip": "التجهيز", "Equipment": "العتاد", "Optimize": "تجهيز تلقائي",
    "Unequip": "نزع", "Remove All": "نزع الكل", "Weapon": "السلاح", "Weapons": "الأسلحة", "Armor": "الدرع",
    "Shield": "الترس", "Helmet": "الخوذة", "Accessory": "الإكسسوار", "Accessories": "الإكسسوارات", "Magic": "السحر", "White Magic": "السحر الأبيض",
    "Black Magic": "السحر الأسود", "Spell": "التعويذة", "Spells": "التعاويذ", "Skill": "المهارة",
    "Skills": "المهارات", "Abilities": "القدرات", "Ability": "القدرة", "Status": "الحالة", "Stats": "الخصائص",
    "Job": "المهنة", "Class": "الفئة", "Level": "المستوى", "Level Up": "رفع المستوى", "Level Up!": "رفع المستوى!",
    "Experience": "الخبرة", "Gold": "الذهب", "Gil": "جيل", "Money": "المال", "Attack": "هجوم", "Defend": "دفاع",
    "Defense": "الدفاع", "Strength": "القوة", "Agility": "الرشاقة", "Intellect": "الذكاء",
    "Intelligence": "الذكاء", "Stamina": "التحمل", "Vitality": "الحيوية", "Luck": "الحظ", "Spirit": "الروح",
    "Accuracy": "الدقة", "Evasion": "المراوغة", "Speed": "السرعة", "Critical": "ضربة حاسمة", "Flee": "هروب",
    "Fight": "قتال", "Victory": "النصر", "Defeat": "الهزيمة",
    "Game Over": "انتهت اللعبة", "Shop": "المتجر", "Buy": "شراء", "Sell": "بيع", "Inn": "النُزل",
    "Weapon Shop": "متجر الأسلحة", "Armor Shop": "متجر الدروع", "Item Shop": "متجر العناصر",
    "Magic Shop": "متجر السحر", "Rest": "استراحة", "Use": "استخدام", "Discard": "رمي", "Sort": "ترتيب",
    "Map": "الخريطة", "World Map": "خريطة العالم", "Config": "الإعدادات", "Configuration": "الإعدادات",
    "Music Player": "مشغّل الموسيقى", "Art Gallery": "معرض الرسومات",
    "Hit Points": "نقاط الصحة", "Magic Points": "نقاط السحر", "Encounters": "المواجهات",
    "Auto-Battle": "قتال تلقائي", "Auto Battle": "قتال تلقائي", "Target": "الهدف", "All": "الكل",
    "Ally": "حليف", "Allies": "الحلفاء", "Poison": "تسمم", "Sleep": "نوم", "Paralysis": "شلل",
    "Damage": "الضرر", "Damage Type": "نوع الضرر", "Critical Hit": "ضربة حاسمة", "Critical Chance": "فرصة الضربة الحاسمة",
    "Price": "السعر", "Amount": "الكمية", "Quantity": "الكمية", "Category": "الفئة", "Type": "النوع",
    "Discount": "الخصم", "Vendor": "البائع", "Vendor's Offer": "عرض البائع", "Merchant": "التاجر", "One-Handed": "بيد واحدة", "Two-Handed": "بيدين",
    "HPRegen": "تجدد HP", "HP Regen": "تجدد HP", "MPRegen": "تجدد MP", "MP Regen": "تجدد MP",
    "SPRegen": "تجدد SP", "SP Regen": "تجدد SP",
    # أزرار القتال وشروح الأزرار: Google يقرأ End Turn «نهاية المنعطف»، وMenu «قائمة طعام»، وFree Cursor «المؤشر مجاني»
    "End Turn": "إنهاء الدور", "End Turn Command": "أمر إنهاء الدور", "Turn Order": "ترتيب الأدوار", "Your Turn": "دورك", "Enemy Turn": "دور العدو",
    "Turn Camera": "تدوير الكاميرا", "Rotate Camera": "تدوير الكاميرا", "Zoom Camera": "تقريب الكاميرا", "Camera Zoom": "تقريب الكاميرا",
    "Move Camera": "تحريك الكاميرا", "Stow Camera": "إخفاء الكاميرا", "Reset Camera": "إعادة الكاميرا", "Free Camera": "كاميرا حرة",
    "Free Cursor": "مؤشر حر", "Move Cursor": "تحريك المؤشر", "Free Battle": "معركة حرة", "Free Battles": "معارك حرة", "Free Action": "تحرك حر", "Free Action!": "تحرك حر!",
    "Free Actions": "التحرك الحر", "Free Roam": "تجوال حر", "Free Talk": "حديث حر", "Battle Backup": "دعم القتال",
    "Pause Menu": "قائمة الإيقاف", "Battle Menu": "قائمة المعركة", "Open Menu": "فتح القائمة", "Close Menu": "إغلاق القائمة", "Open Pause Menu": "فتح قائمة الإيقاف",
    "Back Log": "سجل الحوار", "Open Backlog": "فتح سجل الحوار", "Open Backlog Screen": "فتح سجل الحوار", "Message Log": "سجل الحوار", "Text Log": "سجل الحوار",
    "Skip Mode": "وضع التخطي", "Auto Mode": "الوضع التلقائي", "SE Volume": "مستوى المؤثرات", "SFX Volume": "مستوى المؤثرات", "BGM Volume": "مستوى الموسيقى",
    "Switch Page": "تبديل الصفحة", "Switch Tab": "تبديل التبويب", "Switch Tabs": "تبديل التبويب", "Switch Details": "تبديل التفاصيل",
    "Switch Units": "تبديل الوحدات", "Switch Profile": "تبديل الملف", "Change Page": "تغيير الصفحة", "Full Screen": "ملء الشاشة",
    "Attack Break": "كسر الهجوم", "Guard Break": "كسر الدفاع", "Defense Break": "كسر الدفاع", "Armor Break": "كسر الدرع", "Speed Break": "كسر السرعة",
    "Attack Charge": "شحن الهجوم", "Guard Charge": "شحن الدفاع", "Speed Charge": "شحن السرعة", "Attack Up": "زيادة الهجوم", "Attack Down": "خفض الهجوم",
    "Defense Up": "زيادة الدفاع", "Defense Down": "خفض الدفاع", "Speed Up": "زيادة السرعة", "Speed Down": "خفض السرعة",
    "PHYS ATK": "الهجوم الجسدي", "PHYS DEF": "الدفاع الجسدي", "SP ATK": "الهجوم الخاص", "SP DEF": "الدفاع الخاص",
    "MOVE TYPE": "نوع الحركة", "MOVE AMT": "مسافة الحركة", "VERT MOVE": "الحركة العمودية", "All-Rounder": "متعدد المهارات",
    "Type Advantage": "تفوّق الأنواع", "Type Chart": "جدول الأنواع", "Type Strengths & Weaknesses": "قوة الأنواع وضعفها",
    "Silence": "صمت", "Blind": "عمى", "Confusion": "ارتباك", "Revive": "إحياء", "Heal": "علاج",
}
for _k, _v in GAME_TERMS.items():
    KNOWN_UI.setdefault(_k, _v)
# كلمة وحدها: لا تدخل GAME_TERMS لأن المصطلح هناك يُطابق ما يشبهه بحرف (Scroll ← Stroll)
KNOWN_UI.update({"Menu": "القائمة", "Backlog": "سجل الحوار", "Scroll": "تمرير", "Information": "معلومات", "Execute": "تنفيذ", "Turn": "الدور",
                 "Command": "الأمر", "Commands": "الأوامر", "Cursor": "المؤشر", "Camera": "الكاميرا"})
# مختصرات الخصائص: تبقى بحروفها اللاتينية كما في الألعاب المعرّبة (Google يجعل MP «النائب»)
GAME_ABBR = frozenset(("HP", "MP", "SP", "AP", "TP", "BP", "CP", "JP", "PP", "LV", "Lv", "LVL", "Lvl", "EXP", "Exp", "EP",
                       "XP", "ATK", "DEF", "MAG", "MDEF", "MATK", "SPD", "AGI", "STR", "VIT", "INT", "DEX", "LUK",
                       "LCK", "MND", "SPR", "EVA", "ACC", "CRIT", "DMG", "KO", "MAX", "Max", "MAX HP", "MAX MP",
                       "Max HP", "Max MP", "HP/MP", "NPC", "CG", "GP", "HUD"))
# أسماء أزرار يد التحكم ولوحة المفاتيح: تبقى كما هي (ترجمة «Y» إلى «ي» أو «R1» إلى «1ر» تُفسد أيقونات الأزرار)
BUTTON_TOKEN_RE = re.compile(r"^(?:[A-Z]|[LR][1-3]|[LR][BTS]|Z[LR]|SL|SR|LSB|RSB|Esc|Tab|Enter|Space|Shift|Ctrl|Alt|"
                             r"F\d{1,2}|PgUp|PgDn|Del|Ins|Home|End|[↑↓←→]|D-?Pad)$")


_DATA_IDENT_RE = re.compile(r"^[\w.\-:/\\]+$")
_DATA_DATE_RE = re.compile(r"^\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}(?:[ T,]+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp]\.?[Mm]\.?)?)?$")
_DATA_TIME_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp]\.?[Mm]\.?)?$")


def live_skip_text(t):
    """نص لا يُطلب له ترجمة أثناء اللعب: فارغ، عربي، بلا حروف (أرقام ورموز)، زر، أو بيانات. يرجع للعبة كما هو."""
    return (not (t or "").strip() or has_arabic(t) or not re.search(r"[^\W\d_]", t) or is_button_token(t)
            or is_data_text(t))


def is_data_text(s):
    """نص بيانات لا يُترجم أثناء اللعب: أسماء ملفات الحفظ والمعرّفات والتواريخ والأوقات والأرقام الطويلة.
    بعض الألعاب تقرأ هذه النصوص من الواجهة نفسها (مثل اسم الحفظ في قائمة التحميل)، فترجمتها تُفسد
    التحميل: في Third Crisis ظهرت الشخصيات بلا ملابس ولا شعر بعد ترجمة ‎Autosave-133616…‎."""
    t = (s or "").strip()
    if not t:
        return False
    if len(t) == 1 and ord(t) < 128:  # حرف إنجليزي وحده (حوار يُرسم حرفاً حرفاً، Stuck at Home): ترجمته حرف عربي عشوائي (a=أ، i=أنا)
        return True
    if _DATA_DATE_RE.match(t) or _DATA_TIME_RE.match(t):
        return True
    if re.search(r"\d{6,}", t):  # معرّفات وطوابع زمنية طويلة
        return True
    return " " not in t and bool(_DATA_IDENT_RE.match(t)) and bool(re.search(r"\d", t)) \
        and bool(re.search(r"[_\-.]", t))


def is_button_token(s):
    return bool(BUTTON_TOKEN_RE.match((s or "").strip()))
_KNOWN_UI_LOW = {k.lower(): v for k, v in KNOWN_UI.items()}


_RICH_TAG = re.compile(r"</?[A-Za-z][\w-]*(?:=[^<>]*)?>")


def unity_clean_autotr(root, wrap=None):
    """ينظّف ملف ترجمات XUnity التلقائية قبل التشغيل: يحذف ترجمات أسماء الأزرار (تُفسد أيقوناتها)،
    ويصحّح عبارات القوائم الشائعة بترجمتها الثابتة."""
    try:
        r = detect_game(root).get("root") or root
    except Exception:  # noqa
        r = root
    unity_sounds(r)
    path = os.path.join(r, "BepInEx", "Translation", "ar", "Text", "_AutoGeneratedTranslations.txt")
    if not os.path.isfile(path):
        return 0
    try:
        lines = open(path, encoding="utf-8-sig").read().split("\n")
    except OSError:
        return 0
    out, ch = [], 0
    live = None
    if wrap is None:
        try:
            wrap = int((lib_get(root) or {}).get("wrap") or 0)
        except (TypeError, ValueError):
            wrap = 0
    wrap = wrap if wrap >= 12 else 0
    if wrap:
        try:
            live = json.load(open(os.path.join(CACHE_DIR, "live_memory.json"), encoding="utf-8"))
        except Exception:  # noqa
            live = {}
    for ln in paced(lines):
        _m = re.search(r"(?<!\\)=", ln)
        if _m and not ln.startswith("//"):
            k = ln[:_m.start()]  # المفتاح قد يحوي «\=» (وسوم <color\=#…>)
            kk = k.replace("\\=", "=")
            if is_button_token(kk) or is_data_text(kk.replace("\\n", "\n")):
                ch += 1
                continue
            try:
                _src = kk.replace("\\n", "\n")
                _v = ln[_m.end():]
                bad = False
                for en, ar in learned_names().items():
                    if en in _src and re.search(r"(?<!\w)" + re.escape(en) + r"(?!\w)", _src) \
                            and arabize(ar, "reshape_reverse", 0) not in _v:
                        bad = True
                        break
                if not bad and has_arabic(_v):
                    bad = any(_name_candidate(w) for w in _LATIN_WORD.findall(_v))
                if not bad:
                    bad = english_as_name(_src, _v, lambda a: arabize(a, "reshape_reverse", 0))
                if bad:  # الاسم مكتوب خطأ في هذه الترجمة المحفوظة: نحذفها لتُترجم من جديد بالاسم الصحيح
                    ch += 1
                    continue
            except Exception:  # noqa
                pass
            if _RICH_TAG.search(kk):
                # نص فيه وسوم (<color>…): XUnity كان يترجم ما بين الوسوم قطعاً ويعيد جمعها بترتيبها الإنجليزي، فتنقلب
                # الجملة العربية («؟» في أول السطر في Digimon Survive). نعيد بناءها من ترجمة الجملة كاملة، أو نحذفها
                # لتُترجم كاملة (HandleRichText=False)
                if live is None:
                    try:
                        live = json.load(open(os.path.join(CACHE_DIR, "live_memory.json"), encoding="utf-8"))
                    except Exception:  # noqa
                        live = {}
                src = kk.replace("\\n", "\n")
                lt = live.get(src)
                if not (lt and has_arabic(lt)):
                    ch += 1
                    continue
                nl = k + "=" + arabize(match_lines(src, lt), "reshape_reverse", wrap).replace("\n", "\\n").replace("=", "\\=")
                if nl != ln:
                    ch += 1
                out.append(nl)
                continue
            if wrap and live:  # طول سطر محدد لهذه اللعبة: نعيد تقسيم كل ترجمة معروفة
                src = kk.replace("\\n", "\n")
                lt = live.get(src)
                if lt and not is_button_token(src):
                    nv = arabize(match_lines(src, known_ui(src) or fix_name_tr(src, lt)),
                                 "reshape_reverse", wrap).replace("\n", "\\n").replace("=", "\\=")
                    nl = k + "=" + nv
                    if nl != ln:
                        ch += 1
                    out.append(nl)
                    continue
            if "\\n" in kk:  # الأصل على عدة أسطر: نعيد بناء الترجمة بنفس عدد الأسطر
                if live is None:
                    try:
                        live = json.load(open(os.path.join(CACHE_DIR, "live_memory.json"), encoding="utf-8"))
                    except Exception:  # noqa
                        live = {}
                src = kk.replace("\\n", "\n")
                lt = live.get(src) or live.get(xunity_joined(src))
                cur_v = ln[_m.end():]
                if lt and cur_v.count("\\n") < src.count("\n"):
                    nv = arabize(match_lines(src, lt), "reshape_reverse", 0).replace("\n", "\\n").replace("=", "\\=")
                    ln = k + "=" + nv
                    ch += 1
                    out.append(ln)
                    continue
            kv = known_ui(kk.strip()) or (name_translit(kk) if looks_like_name(kk) else None)
            if not kv and _name_candidate(kk.strip()) and "=" in ln:
                v0 = ln[_m.end():]
                if len(v0.split()) >= 2 or not has_arabic(v0):
                    kv = name_translit(kk.strip())
            if kv:
                nv = arabize(kv, "reshape_reverse", 0).replace("=", "\\=")
                nl = k + "=" + nv
                if nl != ln:
                    ln = nl
                    ch += 1
        out.append(ln)
    if ch:
        try:
            with open(path + ".tmp", "w", encoding="utf-8-sig") as f:
                f.write("\n".join(out))
            os.replace(path + ".tmp", path)
        except OSError:
            return 0
    return ch


def _edit1(a, b):
    """هل بين الكلمتين حرف واحد مختلف أو زائد أو ناقص؟"""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


_TYPO_KEYS = None


def _known_ui_typo(core):
    """خطأ إملائي في اللعبة نفسها (FINAL FANTASY: Scenerio): كلمة واحدة طويلة يقابلها مصطلح واحد بفرق حرف."""
    global _TYPO_KEYS
    if " " in core or len(core) < 6 or not core.isalpha() or not core.isascii():
        return None
    if _TYPO_KEYS is None:
        _TYPO_KEYS = [(k.lower(), v) for k, v in GAME_TERMS.items() if " " not in k and len(k) >= 6]
    low = core.lower()
    hits = {v for k, v in _TYPO_KEYS if _edit1(low, k)}
    return hits.pop() if len(hits) == 1 else None


# مسار ملف («images/CG/a 2.png») أو رسالة Ren'Py للمطوّر («Image 'x' not found.»، «game/script.rpy 2831»)، لا كلام للاعب
_DEV_TEXT = re.compile(r"""(?:[\w\-.()\[\]%{}&+]+(?: [\w\-.()\[\]%{}&+,]+)*[/\\])*[\w\-.()\[\]%{}&+]+(?:,? [\w\-.()\[\]%{}&+]+){0,7}\.(?:png|jpe?g|webp|gif|ogg|mp3|wav|opus|m4a|webm|mp4|avi|ogv|json|ttf|otf|rpyc?)(?: \d+)?"""
                       r"""|(?:Image|Label|Sound|Font|File|Screen) ['"“‘].{1,120}['"”’] (?:is )?not found\.?""")


def known_ui(s):
    """ترجمة ثابتة لعبارة قائمة شائعة (مع الإبقاء على المسافات حولها)، أو None."""
    if not s:
        return None
    core = s.strip()
    if not core:
        return None
    if core == "G" or core in GAME_ABBR or core.upper() in GAME_ABBR:
        return s  # G (العملة) وMP وHP وLV تبقى كما هي
    if ("." in core or "not found" in core) and _DEV_TEXT.fullmatch(core):
        return s  # اسم ملف أو رسالة للمطوّر: لا يُترجم
    import unicodedata
    if len(core) == 1 and not core.isascii() and not unicodedata.category(core).startswith("Lo"):
        return s  # رمز وحده (α، ★، →): المترجم يكتبه كلمة («ألفا»)
    v = KNOWN_UI.get(core) or _KNOWN_UI_LOW.get(core.lower()) or _known_ui_typo(core)
    if v is None:
        m = re.fullmatch(r"(Tip: |)([^+:]{3,40}?)(\+{0,3})", core)  # «Tip: Free Cursor»، و«Guard Break+»
        v = (m.group(1) or m.group(3)) and _KNOWN_UI_LOW.get(m.group(2).lower()) if m else None
        v = ("نصيحة: " if m.group(1) else "") + v + m.group(3) if v else None
    if v is None:
        return next_count(s)
    return s[:len(s) - len(s.lstrip())] + v + s[len(s.rstrip()):]


# ---------------- جمل رفضها النموذج: تبقى ترجمتها السابقة وتظهر في «مراجعة الترجمة» ----------------
def refused_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "refused", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def refused_load(root):
    try:
        return set(json.load(open(refused_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return set()


def refused_mark(root, add=(), drop=()):
    """يضيف ما رفضه النموذج ويزيل ما تُرجم بعدها أو صحّحه اللاعب."""
    cur = refused_load(root)
    new = (cur - set(drop)) | set(add)
    if new == cur:
        return
    p = refused_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    _write_text(p, json.dumps(sorted(new), ensure_ascii=False))


def _strength_step(proj, cfg, cb, root, fresh):
    """«بلا تلطيف» مع Google (translation/faithful_lines.py). خطأ فيه لا يوقف التعريب."""
    if not root or cfg.get("faithful", True) is False or (is_ai_provider(cfg.get("provider")) and not fast_first_enabled(cfg)):
        return
    try:
        n = restore_strength(proj, cfg, root, fresh, cb.stop)
        if n:
            cb.log("بلا تلطيف: أُعيدت %s إلى قوتها في الأصل" % ar_n(n, "جملة واحدة", "جملتان", "جمل", "جملة"))
    except Exception as ex:  # noqa
        _diag("strength: %r" % ex)


def translate_project(proj, cfg, cb, todo=None, draft_root=None, said=()):
    _mine = manual_load(draft_root) if draft_root else {}
    for _s in list(proj.sources()):  # العبارات الشائعة بترجمتها الصحيحة دائماً (وتصحيح أي ترجمة خاطئة سابقة)
        _k = known_ui(_s)
        if _k and _s not in _mine:  # إلا ما صحّحه المستخدم بيده
            proj.memory[_s] = _k
    sounds_repair(proj.memory, _mine, {x[0].lower() for x in list(cfg.get("glossary") or []) + names_glossary(draft_root) if x and x[0]})
    _old, _seen = {}, _label_checked()
    for _s, _t in list(proj.memory.items()) if todo is None else ():  # بقيت فيها كلمة إنجليزية بين وسمَي تأكيد أو جملة: تُترجم من جديد مرة واحدة
        if _s not in _mine and english_redo(_s, _t) and (marks_only(_t) or "%s\t%s" % (_s, _t.strip()) not in _seen):
            _old[_s] = proj.memory.pop(_s)
    if todo is None:  # ما تُرجم أثناء اللعب (الترجمة المباشرة) لا نترجمه مرة أخرى
        live = _live_memory()
        if live:
            for _s in proj.missing():
                _t = live.get(_s)
                if _t and has_arabic(_t) and code_intact(_s, _t) and not english_redo(_s, _t) and _repair_pct(_s, _t):
                    proj.memory[_s] = _t
    todo = proj.missing() if todo is None else list(todo)
    if not todo:
        if split_redo(proj, cfg, cb, draft_root, _mine) or said:   # لا جديد يُترجم، لكن ملفات اللعبة تقول من يتكلم
            game_repair(proj.memory, _mine, said)
        _strength_step(proj, cfg, cb, draft_root, ())
        return 0, 0
    cb.stop.clear()
    if draft_root and fast_first_enabled(cfg):
        # الترجمة الأساسية بـ Google/Microsoft الآن لتلعب فوراً، ثم يحسّنها الذكاء الاصطناعي في الخلفية (إن كان مفعّلاً للعبة)
        cb.status(("ترجمة %d نص بـ Google، ثم يحسّنها الذكاء الاصطناعي في الخلفية..." if refine_enabled(draft_root)
                   else "ترجمة %d نص بـ Google (التحسين بالذكاء الاصطناعي معطّل لهذه اللعبة)...") % len(todo))
        res, errs = make_live_translator(dict(cfg, live_fast=True), draft_root).translate(todo, progress=cb.progress, stop=cb.stop)
        if res:
            d = drafts_load(draft_root)
            d.update(res)
            drafts_save(draft_root, d)
        if errs and not cb.stop.is_set() and refine_enabled(draft_root):  # ما فشل سريعاً يترجمه الذكاء الاصطناعي مباشرة
            cb.status("إكمال %d نص بالنموذج المحلي..." % len(errs))
            res2, errs = make_translator(cfg, draft_root).translate([s for s, _ in errs], progress=None, stop=cb.stop)
            res.update(res2)
    else:
        cb.status("جارٍ ترجمة %d نص... (يمكنك الإيقاف في أي وقت، وما تُرجم يُحفظ)" % len(todo))
        res, errs = make_translator(cfg, draft_root).translate(todo, progress=cb.progress, stop=cb.stop)
    proj.memory.update(res)
    if draft_root:
        split_mark(draft_root, res)
        split_redo(proj, cfg, cb, draft_root, _mine)
    for _s in _old:   # لم تصل ترجمتها الجديدة: القديمة أفضل من لا شيء
        proj.memory.setdefault(_s, _old[_s])
    label_checked_add((_s, _t) for _s, _t in res.items() if english_redo(_s, _t))
    game_repair(proj.memory, _mine, said)  # بعد اكتمال النصوص: منها يُعرف جنس كل شخصية وكتابة اسمها
    _strength_step(proj, cfg, cb, draft_root, res)
    label_checked_add((s, t) for s, t in res.items() if _is_short_ui(s))
    for s, e in errs[:10]:
        cb.log("  ✘ %s → %s" % (s[:50], friendly_error(e)))
    if len(errs) > 10:
        cb.log("  ... و %d أخطاء أخرى" % (len(errs) - 10))
    return len(res), len(errs)


# ---------------- أسماء الشخصيات: تُستخرج وتُكتب بالعربية مرة واحدة وتثبت في كل الترجمات ----------------
NAME_STOP = set("""i you he she it we they me him her us them my your his our their mom dad mother father sister
brother son daughter wife husband uncle aunt grandma grandpa granny master mistress lady lord sir madam king queen
prince princess guard soldier man woman girl boy kid child teacher student doctor nurse boss maid butler narrator
voice unknown stranger everyone all both player hero heroine villain monster demon angel god goddess will may rose
hope grace faith joy mark bill sky summer april june august art fox wolf cat dog bear lion tiger crow raven dawn
night day morning evening rain snow storm star moon sun river wood stone ash ivy holly lily daisy violet ruby
amber jade pearl crystal honey candy sugar sweet cookie policewoman policeman police cop officer detective waiter
waitress bartender secretary neighbor neighbour landlady landlord manager driver clerk cashier receptionist principal
crowd customer client friend coach photographer""".split())


# كلمات عادية تكتبها الألعاب بحرف كبير وسط الجملة (زر، أو أول عبارة) فتبدو أسماء: «Wait for me» ← «انتظر لي»،
# و«a Core» ← «كور». لا تُثبَّت إلا لشخصية بهذا الاسم، أو إن كتبها اللاعب بيده. ما هو اسم شخص أيضاً ليس هنا (Chase، Grant)
_PLAIN_WORDS = set("""wait yawn core begin stop continue finish cancel confirm accept decline select choose press hold release open close enter
leave return back next previous come came gone going get got give gave given take took taken make made let lets put keep
kept see saw seen look looking watch listen hear heard speak talk tell told say said ask answer read write written think
thought know known understand remember forget forgot forgotten believe want need like love hate feel felt find found lose
lost win won fight attack defend guard run walk jump climb swim fly sit stand sleep wake rest eat drink cook buy sell pay
trade use using used equip remove add drop pick throw catch caught push pull turn move follow lead bring carry send sent
receive build create destroy break broken repair fix change changed improve upgrade increase decrease raise lower began end
ended die died dead live alive born grow kill killed hurt healed help helped save saved protect try tried fail failed
succeed please thanks thank sorry hello goodbye welcome congratulations yes yeah yep nope maybe perhaps sure fine good great
nice bad worse worst better best big little large huge tiny short high low old new early late fast slow easy hard strong
weak full empty hot cold warm cool heavy soft clean dirty wet dry dear real true false right wrong same different other
another such only even also too very much many more most less least some any every each none nothing something anything
everything someone somebody anyone anybody everybody nobody somewhere anywhere everywhere nowhere here there where when why
how what who which whose whom while until unless because since before after during again always never often sometimes soon
now then today tonight tomorrow yesterday already still yet ever once twice later just really quite almost enough instead
together alone away far near inside outside above below under over between behind around across along through without within
against about up down off out into onto upon from with this that these those and but not nor one two three four five six
seven eight nine ten hundred thousand first second third last half time times day days week weeks month months year years
hour hours minute minutes moment thing things way ways place places part parts piece pieces people person name names number
level levels point points item items option options setting settings chapter episode mission quest task reward money damage
health power energy speed strength defense skill skills type size color colour amount total result results information
warning error note hint tip question problem reason idea plan game games player players enemy enemies friend friends family
house home room door window table chair bed kitchen bathroom bedroom school class work job food floor wall street road car
phone letter book picture music song""".split())


def names_ordinary(root, pairs=None):
    """ما في قاموس اللعبة من كلمات عادية (Wait، Core) لا تُفرض داخل الجمل: تُترجم مع جملتها. القاموس نفسه لا يُمس."""
    cand = [en for en, *_ in (names_load(root) if pairs is None else pairs) if en.lower() in _PLAIN_WORDS]
    if not cand:
        return set()
    terms, mine = glossary_meta(root)["terms"], set((lib_get(root) or {}).get("terms_mine") or ())
    return {en for en in cand if en not in mine and (terms.get(en) or {}).get("kind") != "person"
            and (terms.get(en) or {}).get("ar") in (None, dict((x[0], x[1]) for x in pairs or names_load(root)).get(en))}


def names_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "names", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def names_load(root):
    try:
        return [list(x) for x in json.load(open(names_path(root), encoding="utf-8")) if len(x) >= 2]
    except Exception:  # noqa
        return []


def names_save(root, pairs):
    p = names_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump([[a, b] for a, b in pairs if a], open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _name_ok(n):
    n = (n or "").strip()
    if not (2 <= len(n) <= 30) or has_arabic(n) or TOKEN_RE.search(n):
        return False
    words = n.split()
    if not (1 <= len(words) <= 3):
        return False
    if not all(re.fullmatch(r"[A-Z][A-Za-z'\-\.]*", w) for w in words):
        return False
    return not (len(words) == 1 and n.lower() in NAME_STOP)


# كلمات تُكتب بحرف كبير دائماً وليست أسماء شخصيات: تُترجم بمعناها
_NOT_NAMES = set("""monday tuesday wednesday thursday friday saturday sunday january february march april june july
august september october november december english japanese chinese korean french german spanish arabic russian
christmas halloween easter internet okay mister miss mrs ms dr button click trigger wheel mouse key keyboard escape enter
space shift ctrl alt tab menu save load quit start skip auto rollback stick pad gamepad controller left right""".split())
_NAME_TOKEN = re.compile(r"(?<![\w'’-])([A-Z][a-z]{2,15})(?![\w'’-])")
_SPEAKER = re.compile(r"^\s*([A-Z][A-Za-z]{2,15}(?: [A-Z][A-Za-z]{2,15})?)\s*:\s+\S")


def names_in_texts(texts, min_count=3, limit=40):
    """أسماء الشخصيات والأماكن من النصوص نفسها، لأي محرك: كلمة بحرف كبير تتكرر في وسط الجمل (لا في أولها)
    ولا تظهر أبداً بحروف صغيرة، أو اسم متحدث «الاسم: الكلام». هكذا يُكتب الاسم بطريقة واحدة في اللعبة كلها
    بدل أن يترجمه المترجم كلمةً (Hope ← أمل) أو يكتبه بثلاث طرق."""
    import collections
    mid, lower, speakers = collections.Counter(), set(), collections.Counter()
    texts = [t for t in texts if t and len(t) <= 2000]
    langs = [text_lang(t) for t in texts]
    if "en" in langs:  # لعبة بلغات كثيرة في ملفاتها (FINAL FANTASY VI): الألمانية تكتب كل اسم بحرف كبير (Zeit، Welt)
        texts = [t for t, g in zip(texts, langs) if g in (None, "en")]
    for t in texts:
        m = _SPEAKER.match(t)
        if m:
            speakers[m.group(1)] += 1
        for w in re.findall(r"\b[a-z]{3,16}\b", t):
            lower.add(w)
        for m in _NAME_TOKEN.finditer(t):
            i = m.start()
            before = t[:i].rstrip()
            if not before or before[-1] in ".!?:;\"“«(—-" or before.endswith(("...", "…")):
                continue  # أول الجملة: الحرف الكبير لا يدل على اسم
            mid[m.group(1)] += 1
    out = [w for w, c in mid.most_common() if c >= min_count and w.lower() not in lower
           and w.lower() not in KIN_WORDS and w.lower() not in NAME_STOP and w.lower() not in _NOT_NAMES
           and w.lower() not in _PLAIN_WORDS and not is_sound(w)]
    out += [s for s, c in speakers.most_common() if c >= 2 and s.lower() not in KIN_WORDS and s not in out]
    return out[:limit]


_TERM_RE = re.compile(r"[A-Z][A-Za-z'’\-]+(?: (?:of|the|[A-Z0-9][A-Za-z0-9'’\-]*)){1,3}")


def game_terms(texts, limit=300):
    """مصطلحات اللعبة: نص قائم بذاته من كلمتين إلى أربع بحروف كبيرة (اسم مكان، وحش، مهارة، مهمة: «Noble Bird Bar»،
    «Frost Bear») ويرد كما هو داخل جملة أخرى. يُكتب في الجمل بترجمته هو، لا كما يخمّنه المترجم في كل جملة
    (تقرير Niplheim's Hunter: اللوحة «بار الطيور نبيل» والحوار «[Noble الطيور Bar]» و«شريط الطيور النبيل»)."""
    cand = {}
    for t in texts:
        k = (t or "").strip()
        if 5 <= len(k) <= 40 and _TERM_RE.fullmatch(k) and known_ui(k) is None and not is_kin(k):
            cand.setdefault(k, 0)
    if not cand:
        return []
    rx = re.compile(r"(?<![\w])(" + "|".join(re.escape(k) for k in sorted(cand, key=len, reverse=True)) + r")(?![\w])")
    for t in texts:
        if t and len(t) <= 4000 and t.strip() not in cand:
            for k in set(rx.findall(t)):
                cand[k] += 1
    return [k for k, c in sorted(cand.items(), key=lambda kv: (-kv[1], kv[0])) if c][:limit]


# من NAME_STOP: كلمات هي أيضاً أسماء أشخاص. متحدث اسمه Mark اسمه «مارك» لا «علامة»، لكنها لا تُثبَّت داخل الجمل
# («Will you…»، «Mark my words»)
_WORD_NAMES = set("""will may rose hope grace faith joy mark bill summer april june august art raven dawn ash ivy holly
lily daisy violet ruby amber jade pearl crystal honey candy""".split())


def renpy_speakers(info):
    """أسماء المتحدثين (RenpySpeakers) من ملفات لعبة Ren'Py: ‎.rpy و‎.rpyc وأرشيفات ‎.rpa."""
    if info.get("speakers") is None:
        got = []
        renpy_extract(info.get("game_dir") or "", names=got)
        info["speakers"] = got
    return info["speakers"]


def _speakers_path(root):
    return names_path(root)[:-5] + "_speakers.json"


def speakers_load(root):
    """{اسم المتحدث: بالعربي} المحفوظ لهذه اللعبة."""
    try:
        with open(_speakers_path(root), encoding="utf-8") as f:
            return dict(json.load(f))
    except Exception:  # noqa
        return {}


def speakers_save(root, saved):
    os.makedirs(os.path.dirname(_speakers_path(root)), exist_ok=True)
    _write_text(_speakers_path(root), json.dumps(saved, ensure_ascii=False, indent=1))


_SAID = re.compile(r"\s*و?(?:قال|قالت|ألقى|ألقت)\s+(.+?)\s+(?:مرحب|أهلا|التحية|السلام)")


def speakers_ar(names):
    """{اسم المتحدث: بالعربي}: اللقب بمعناه والاسم كما يُنطق. الكلمة وحدها يقرؤها المترجم فعلاً (Master ← «يتقن»)، فنسأل عنها
    في جملتين: «The Master said hello.» تعطي اللقب، و«My name is Rita.» تعطي الاسم. ما لم يتضح لا يُعاد."""
    out = {n: kin_ar(n) for n in names if is_kin(n) and kin_ar(n)}
    out.update({n: name_translit(n) for n in names if n not in out and looks_like_name(n)})
    left = [n for n in names if n not in out]
    if not left:
        return out
    said, mine, mr = "The %s said hello.", "My name is %s.", "Mr. %s said hello."
    words = [n for n in left if n.lower() in _WORD_NAMES]  # Rose وMark اسمان هنا
    res, _errs = Translator("google", source_lang="en").translate(
        [f % n for n in left for f in (said, mine)] + [mr % n for n in words])
    for n in left:
        role = _SAID.match(res.get(said % n) or "")
        own = re.search(r"(?:اسمي|إسمي)\s+(.+?)\s*[.۔!]?\s*$", res.get(mine % n) or "")
        sir = _SAID.match(res.get(mr % n) or "")
        role, own = role.group(1) if role else "", own.group(1) if own else ""
        sir = re.sub(r"^السيد\s+", "", sir.group(1)) if sir else ""
        heard = [x for x in (own, sir if n in words else "") if name_tr_plausible(n, x)]
        if heard and (n in words or name_tr_plausible(n, role) or not role):
            out[n] = heard[0]
        elif has_arabic(role) and not re.search("[A-Za-z]{2}", role):
            out[n] = role
    return out


def speakers_apply(info, proj, cfg, pairs):
    """اسم المتحدث وحده فوق الحوار يُكتب كاسمه، ولو تُرجم بمعناه من قبل (Lust in suburbs: Mark ← «علامة»).
    ما صحّحه اللاعب بيده يبقى."""
    if info.get("engine") == "wolf" and proj:
        proj.memory.update({n: ar for n, ar in wolf_cast(info["root"], True).items() if ar})
        return
    if info.get("engine") != "renpy" or not proj:
        return
    root, fixed = info["root"], dict(pairs)
    speakers = renpy_speakers(info)
    words = [n for n in speakers if n.lower() in _WORD_NAMES and n[:1].isupper() and n not in fixed]
    if words:
        saved = speakers_load(root)
        new = [n for n in words if n not in saved]
        if new:
            try:
                saved.update(transliterate_names(new, cfg))
            except Exception:  # noqa
                pass
            speakers_save(root, saved)
        fixed.update({n: saved[n] for n in words if saved.get(n)})
    mine = manual_load(root)
    for n in speakers:  # ولو لم يكن من النصوص المستخرجة: قد يُترجم أثناء اللعب
        if fixed.get(n) and n not in mine:
            proj.memory[n] = fixed[n]
        if name_tr_plausible(n, proj.memory.get(n)):  # والاسم داخل الحوار (‎%(pname)s) من نفس الكتابة، والبرنامج مغلق أيضاً
            proj.memory["\x02" + n] = proj.memory[n]


def find_names(info, proj=None):
    """أسماء الشخصيات حسب المحرك (الممثلون، أسماء المتحدثين، Character في Ren'Py...)."""
    eng, out = info.get("engine"), []
    try:
        if eng == "rpgmaker":
            for d in info.get("data_dirs") or [info.get("data_dir")]:
                fp = os.path.join(d or "", "Actors.json")
                if os.path.isfile(fp):
                    out += [a.get("name", "") for a in json.load(open(fp, encoding="utf-8")) if isinstance(a, dict)]
            for f in (proj.files if proj else []):
                for eid, t in f.get("entries") or []:
                    if eid.endswith('"parameters", 4]'):  # اسم المتحدث في MZ
                        out.append(t)
        elif eng == "rgss":
            for f in info.get("files") or []:
                if re.match(r"Actors\.", os.path.basename(f)) and os.path.isfile(f):
                    assets = rgss_assets(f)
                    for a in marshal_load(open(f, "rb").read()):
                        if isinstance(a, RObj) and isinstance(a.ivars.get("@name"), RStr) and \
                                a.ivars["@name"].text().strip().lower() not in assets:
                            out.append(a.ivars["@name"].text())
        elif eng == "renpy":
            out += renpy_speakers(info)
        elif eng == "tyrano":
            for fp in info.get("files") or []:
                if fp.endswith(".ks") and os.path.isfile(fp):
                    out += re.findall(r'jname\s*=\s*"([^"]+)"', open(fp, encoding="utf-8", errors="replace").read())
    except Exception:  # noqa
        pass
    try:  # لكل المحركات: أسماء تتكرر في النصوص نفسها (قاموس اللعبة التلقائي)
        out += names_in_texts(proj.sources() if proj else [])
    except Exception:  # noqa
        pass
    seen, res = set(), []
    for n in out:
        n = (n or "").strip()
        if _name_ok(n) and n not in seen:
            seen.add(n)
            res.append(n)
    return res[:80]


def transliterate_names(names, cfg):
    """يكتب الأسماء بحروف عربية (نقل صوتي لا ترجمة معنى). يعيد {الاسم: بالعربي}."""
    if not names:
        return {}
    t = Translator(cfg.get("provider", "google"), cfg.get("api_key", "").strip(), cfg.get("model", "").strip(),
                   cfg.get("base_url", "").strip(), "en", "", glossary=[], region=cfg.get("region", ""))
    out = {}
    if t.kind in ("oai", "anthropic"):
        t._prompt = lambda: ("Transliterate each character name in the JSON array into Arabic script phonetically "
                             "(how it sounds, never translate its meaning). Return ONLY a JSON array of the same length.")
        try:
            for i in range(0, len(names), 40):
                part = names[i:i + 40]
                for n, a in zip(part, t._llm(part)):
                    if has_arabic(a):
                        out[n] = a.strip()
            return out
        except Exception:  # noqa
            pass
        t = Translator("google", source_lang="en")
    sent = {"My name is %s." % n: n for n in names}
    res, _errs = t.translate(list(sent))
    for s, tr in res.items():
        m = re.search(r"(?:اسمي|إسمي)\s+(.+?)\s*[.۔!]?\s*$", tr or "")
        if m and has_arabic(m.group(1)) and len(m.group(1).split()) <= len(sent[s].split()) + 1:
            out[sent[s]] = m.group(1).strip()
    return out


# أسماء ألعاب معروفة (رقم Steam): أسماء الشخصيات والأماكن التي تُترجم حرفياً خطأً (Smoke ← دخان)
_GTA_SA_NAMES = [
    ("Carl Johnson", "كارل جونسون"), ("Carl", "كارل"), ("CJ", "سي جي"), ("Big Smoke", "بيغ سموك"),
    ("Smoke", "سموك"), ("Sweet", "سويت"), ("Ryder", "رايدر"), ("Kendl", "كيندل"), ("OG Loc", "أو جي لوك"),
    ("Jeffrey", "جيفري"), ("Cesar Vialpando", "سيزار فيالباندو"), ("Cesar", "سيزار"), ("Tenpenny", "تينبيني"),
    ("Pulaski", "بولاسكي"), ("Hernandez", "هيرنانديز"), ("Catalina", "كاتالينا"), ("The Truth", "ذا تروث"),
    ("Truth", "تروث"), ("Zero", "زيرو"), ("Woozie", "ووزي"), ("Wu Zi Mu", "وو زي مو"), ("Mike Toreno", "مايك تورينو"),
    ("Toreno", "تورينو"), ("Madd Dogg", "ماد دوغ"), ("Kent Paul", "كينت بول"), ("Maccer", "ماكر"),
    ("Rosenberg", "روزنبرغ"), ("Salvatore", "سالفاتوري"), ("Big Bear", "بيغ بير"), ("Emmet", "إيميت"),
    ("Jizzy", "جيزي"), ("T-Bone Mendez", "تي بون مينديز"), ("Jethro", "جيثرو"), ("Dwaine", "دواين"),
    ("Denise", "دينيس"), ("Millie", "ميلي"), ("Grove Street", "غروف ستريت"), ("Los Santos", "لوس سانتوس"),
    ("San Fierro", "سان فييرو"), ("Las Venturas", "لاس فينتوراس"), ("Ballas", "بالاس"), ("Vagos", "فاغوس"),
    ("Grove Street Families", "عائلات غروف ستريت"), ("San Andreas", "سان أندرياس"), ("Liberty City", "ليبرتي سيتي"),
    ("Vice City", "فايس سيتي"), ("Tommy Vercetti", "تومي فيرسيتي"), ("Tommy", "تومي"), ("Lance", "لانس"),
    ("Ken Rosenberg", "كين روزنبرغ"), ("Claude", "كلود"), ("Catalina", "كاتالينا"), ("8-Ball", "إيت بول"),
    ("Luigi", "لويجي"), ("Joey", "جوي"), ("Toni", "توني"), ("Salvatore Leone", "سالفاتوري ليوني"),
]
KNOWN_GAME_NAMES = {"1547000": _GTA_SA_NAMES, "12120": _GTA_SA_NAMES,   # San Andreas: DE والأصلية
                    "1546990": _GTA_SA_NAMES, "12110": _GTA_SA_NAMES,   # Vice City
                    "1546970": _GTA_SA_NAMES, "12100": _GTA_SA_NAMES}   # GTA III


def known_names_for(root):
    e = lib_get(root) or {}
    aid = str(e.get("appid") or "")
    if not aid:
        try:
            aid = steam_appid_for(root) or ""
        except Exception:  # noqa
            aid = ""
    return list(dict(KNOWN_GAME_NAMES.get(aid) or []).items())


def ensure_names(info, proj, cfg, cb=None):
    """يكتشف الأسماء الجديدة ويكتبها بالعربية ويحفظها لهذه اللعبة. يعيد الأزواج [الاسم، بالعربي]."""
    try:
        return _ensure_names(info, proj, cfg, cb)
    finally:
        try:
            actor_words_sync(info, proj, cb)
        except Exception:  # noqa
            pass


def _ensure_names(info, proj, cfg, cb=None):
    known = [(a, b) for a, b in known_names_for(info["root"])]
    if known:  # أسماء لعبة معروفة: تُضاف مرة واحدة، وما تُرجم حرفياً قبلها يُعاد ترجمته بالاسم الصحيح
        pairs = names_load(info["root"])
        have = {a for a, _ in pairs} | terms_removed(info["root"])
        add = [[a, b] for a, b in known if a not in have]
        if add:
            names_save(info["root"], pairs + add)
            names_retranslate(info["root"], proj, [a for a, _ in add], cb)
    if not cfg.get("auto_names", True):
        return names_load(info["root"])
    pairs = names_load(info["root"])
    have = {a for a, _ in pairs} | terms_removed(info["root"])
    new = [n for n in find_names(info, proj) if n not in have]
    if new:
        if cb:
            cb.status("كتابة أسماء الشخصيات بالعربية (%d اسم) لتثبت في كل الترجمة..." % len(new))
        try:
            tr = transliterate_names(new, cfg)
        except Exception:  # noqa
            tr = {}
        pairs += [[n, tr[n]] for n in new if tr.get(n)]
        names_save(info["root"], pairs)
        if cb and tr:
            cb.log("أسماء الشخصيات: " + "، ".join("%s ← %s" % (n, tr[n]) for n in new if tr.get(n))[:400])
    speakers_apply(info, proj, cfg, pairs)
    return _ensure_terms(info, proj, cfg, pairs, cb)


def _ensure_terms(info, proj, cfg, pairs, cb=None):
    """مصطلحات اللعبة (game_terms) تُثبَّت مع الأسماء: ترجمتها القائمة بذاتها هي ما يُكتب في كل جملة تذكرها."""
    have = {a for a, _ in pairs} | terms_removed(info["root"])
    terms = [t for t in game_terms(proj.sources()) if t not in have] if proj else []
    if not terms:
        return pairs
    ok = lambda v: bool(v) and has_arabic(v) and "\n" not in v and not TOKEN_RE.search(v) and len(v) <= 60  # noqa: E731
    tr = {t: proj.memory[t].strip() for t in terms if ok(proj.memory.get(t))}
    left = [t for t in terms if t not in tr]
    if left:
        if cb:
            cb.status("تثبيت مصطلحات اللعبة (%d) لتُكتب بطريقة واحدة..." % len(left))
        try:
            res, _errs = make_live_translator(cfg, info["root"]).translate(left)
        except Exception:  # noqa
            res = {}
        tr.update({t: v.strip() for t, v in res.items() if ok(v)})
        proj.memory.update({t: tr[t] for t in left if t in tr})
    add = [[t, tr[t]] for t in terms if t in tr]
    if add:
        pairs = pairs + add
        names_save(info["root"], pairs)
        own = {t: proj.memory.get(t) for t, _ in add}
        names_retranslate(info["root"], proj, [t for t, _ in add], cb)
        proj.memory.update({t: v for t, v in own.items() if v})  # المصطلح نفسه مترجم: الجمل حوله هي التي تُعاد
        if cb:
            cb.log("مصطلحات اللعبة: " + "، ".join("%s ← %s" % (a, b) for a, b in add)[:400])
    return pairs


def names_retranslate(root, proj, names, cb=None):
    """الترجمات المحفوظة التي فيها هذه الأسماء (كُتبت قبل معرفتها) تُحذف لتُترجم من جديد بالاسم الصحيح.
    التصحيحات اليدوية تبقى كما هي."""
    if not proj or not getattr(proj, "memory", None) or not names:
        return 0
    try:
        mine = manual_load(root)
    except Exception:  # noqa
        mine = {}
    rx = re.compile(r"(?<![\w])(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w])")
    drop = [s for s in list(proj.memory) if rx.search(s) and s not in mine]
    for s in drop:
        proj.memory.pop(s, None)
    if drop and cb:
        cb.log("أسماء الشخصيات: %d ترجمة فيها أسماء (مثل Smoke) تُعاد بالاسم الصحيح" % len(drop))
    return len(drop)


def _names_applied_path(root):
    return names_path(root)[:-5] + "_applied.json"


def names_applied(root):
    """الأسماء كما طُبّقت آخر مرة على الترجمات المحفوظة (لنعرف الكتابة القديمة التي نستبدلها)."""
    try:
        return dict(json.load(open(_names_applied_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return None


def _memory_files(root):
    import glob
    paths = []
    for c in [root] + find_backups(root):
        paths += glob.glob(os.path.join(c, BACKUP_DIR + "*", "memory.json"))
    try:
        info = detect_game(root)
        g = info.get("game_dir")
        if g:
            paths += [_game_cache_path(g), os.path.join(g, "arabizer_ar.json")]
    except Exception:  # noqa
        pass
    paths.append(_draft_path(root))
    return [p for p in dict.fromkeys(paths) if os.path.isfile(p)]


def names_apply(root, old=None):
    """يطبّق أسماء الشخصيات الحالية على كل الترجمات المحفوظة دون ترجمة جديدة:
    الكتابة العربية القديمة للاسم تُستبدل بالجديدة، والاسم الذي بقي بالإنجليزي في الترجمة يُكتب بالعربي.
    يعيد عدد الترجمات التي تغيّرت. ما كتبه اللاعب بيده لا يتغيّر."""
    mine = manual_load(root)
    pairs = [(a, b) for a, b in ((x[0], x[1]) for x in names_load(root)) if a and b]
    old = names_applied(root) if old is None else old
    old = old or {}
    plain = names_ordinary(root)
    rules = glossary_rules([x for x in pairs if x[0] not in plain], {en: [o] for en, o in old.items()})
    changed = 0
    for fp in _memory_files(root):
        try:
            d = json.load(open(fp, encoding="utf-8"))
        except Exception:  # noqa
            continue
        mem = d.get("memory", d) if isinstance(d, dict) else None
        if not isinstance(mem, dict):
            continue
        n = 0
        for src, tr in list(mem.items()):
            if not isinstance(tr, str) or not tr or src in mine:
                continue
            new = glossary_fix(src, tr, rules)[0]
            if new != tr:
                mem[src] = new
                n += 1
        if n:
            _write_text(fp, json.dumps(d, ensure_ascii=False, indent=1))
            changed += n
    names_applied_save(root, pairs)
    return changed


def names_applied_save(root, pairs):
    p = _names_applied_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    _write_text(p, json.dumps({x[0]: x[1] for x in pairs}, ensure_ascii=False))


def names_glossary(root):
    """أسماء اللعبة بصيغة المسرد (حساسة لحالة الأحرف حتى لا تُستبدل كلمات عادية).
    العنصر الرابع: كلمة قرابة (Sis، Mommy) تُترجم بمعناها داخل الجمل ولا تُجمَّد."""
    pairs = names_load(root) if root else []
    plain = names_ordinary(root, pairs) if pairs else ()
    return [(a, b, True, is_kin(a)) for a, b in pairs if a and b and a not in plain]


KIN_WORDS = set("""mom mommy mommie momma mama mum mummy mother dad daddy father papa sis sister sissy bro brother
son daughter aunt auntie aunty uncle nephew niece cousin grandma grandpa granny grandmother grandfather nana
stepmom stepmother stepdad stepfather stepsister stepbrother stepson stepdaughter wife husband landlady landlord
roommate tenant""".split())


KIN_AR = {"mom": "ماما", "mommy": "ماما", "mommie": "ماما", "momma": "ماما", "mama": "ماما", "mum": "ماما",
          "mummy": "ماما", "mother": "الأم", "dad": "بابا", "daddy": "بابا", "papa": "بابا", "father": "الأب",
          "sis": "أختي", "sister": "الأخت", "sissy": "أختي", "big sis": "الأخت الكبرى", "little sis": "الأخت الصغرى",
          "big sister": "الأخت الكبرى", "little sister": "الأخت الصغرى", "older sister": "الأخت الكبرى",
          "younger sister": "الأخت الصغرى", "bro": "أخي", "brother": "الأخ", "big bro": "الأخ الأكبر",
          "little bro": "الأخ الأصغر", "big brother": "الأخ الأكبر", "little brother": "الأخ الأصغر",
          "son": "الابن", "daughter": "الابنة", "aunt": "العمة", "auntie": "العمة", "aunty": "العمة", "uncle": "العم",
          "nephew": "ابن الأخ", "niece": "ابنة الأخ", "cousin": "ابن العم", "grandma": "الجدة", "granny": "الجدة",
          "grandmother": "الجدة", "nana": "الجدة", "grandpa": "الجد", "grandfather": "الجد",
          "stepmom": "زوجة الأب", "stepmother": "زوجة الأب", "stepdad": "زوج الأم", "stepfather": "زوج الأم",
          "stepsister": "الأخت غير الشقيقة", "stepbrother": "الأخ غير الشقيق", "stepson": "ابن الزوج",
          "stepdaughter": "ابنة الزوج", "wife": "الزوجة", "husband": "الزوج", "landlady": "صاحبة البيت",
          "landlord": "صاحب البيت", "roommate": "شريك السكن", "tenant": "المستأجر"}


def kin_ar(word):
    """ترجمة ثابتة لكلمة قرابة وحدها (اسم شخصية في Actors.json أو صندوق المتكلم)."""
    w = re.sub(r"\s+", " ", (word or "").strip().lower()).replace("-", "")
    return KIN_AR.get(w) or KIN_AR.get(re.sub(r"^(?:my|your) ", "", w), "")


def is_kin(word):
    """كلمة قرابة تستخدمها اللعبة اسماً لشخصية (Sis، Big Sis، Mommy)؟"""
    w = re.sub(r"\s+", " ", (word or "").strip().lower())
    w = re.sub(r"^(?:big|little|lil|older|younger|elder|step|my|your) ", "", w)
    return w.replace("-", "") in KIN_WORDS


_ACTOR_WORDS = {}


def actor_words(root):
    """RPG Maker: {رقم الممثل: اسمه} للممثلين الذين اسمهم كلمة قرابة (Sis، Mommy)، من ملفات اللعبة الأصلية.
    يُستثنى من يُكتب اسمه عند اللعب (إدخال الاسم) أو يتغيّر لاسم ليس قرابة."""
    if not root:
        return {}
    try:
        info = detect_game(root)
    except Exception:  # noqa
        return {}
    if info.get("engine") != "rpgmaker":
        return {}
    out = {}
    for d in info.get("data_dirs") or [info.get("data_dir")]:
        if not d:
            continue
        src = rpgm_original_dir(info.get("root") or root, d)
        fp = os.path.join(src, "Actors.json")
        try:
            sig = (fp, os.path.getmtime(fp))
        except OSError:
            continue
        if sig in _ACTOR_WORDS:
            out.update(_ACTOR_WORDS[sig])
            continue
        words = actor_words_from(src)
        _ACTOR_WORDS[sig] = words
        out.update(words)
    return out


def rpgm_original_dir(root, data_dir):
    """مجلد بيانات RPG Maker الأصلي (النسخة الاحتياطية قبل التعريب إن وُجدت)."""
    try:
        bak = os.path.join(root, BACKUP_DIR, os.path.relpath(data_dir, root))
    except ValueError:
        return data_dir
    return bak if os.path.isfile(os.path.join(bak, "Actors.json")) else data_dir


_RX_RENAME = re.compile(r'"code":\s*(303|320)\s*,\s*"indent":\s*\d+\s*,\s*"parameters":\s*\[\s*(\d+)\s*,\s*'
                        r'("(?:[^"\\]|\\.)*"|\d+)')
_RX_SETNAME = re.compile(r"""actors?\(\s*(\d+)\s*\)\.setName\(\s*\\?["']([^"'\\]*)""")


def actor_words_from(data_dir):
    try:
        actors = json.load(open(os.path.join(data_dir, "Actors.json"), encoding="utf-8-sig"))
    except Exception:  # noqa
        return {}
    names = {}
    for a in actors or []:
        if isinstance(a, dict) and isinstance(a.get("id"), int) and isinstance(a.get("name"), str):
            names[a["id"]] = a["name"].strip()
    # كثير من الألعاب تدع اللاعب يكتب اسم القرابة (إدخال الاسم) أو تبدّله في «نسخة آمنة» (Sister ← Tutor).
    # نكتب كلمة القرابة الافتراضية: هي ما يراه أغلب اللاعبين، والعربية تحتاج الكلمة لتصرّف الجملة
    later = {}
    try:
        fs = [f for f in os.listdir(data_dir) if f.lower().endswith(".json")]
    except OSError:
        fs = []
    for f in fs:
        try:
            t = open(os.path.join(data_dir, f), encoding="utf-8-sig", errors="replace").read()
        except OSError:
            continue
        found = [(aid, val) for code, aid, val in _RX_RENAME.findall(t) if code == "320"]
        found += [(aid, json.dumps(v)) for aid, v in _RX_SETNAME.findall(t)]
        for aid, val in found:
            try:
                v = json.loads(val) if val.startswith('"') else ""
            except ValueError:
                v = ""
            if is_kin(v) and not has_arabic(v):
                later.setdefault(int(aid), v.strip())
    out = {}
    for aid in set(names) | set(later):
        w = names.get(aid) or ""
        if not (w and is_kin(w) and not has_arabic(w)):
            w = later.get(aid) or ""
        if w:
            out[aid] = w
    return out


def actor_words_sync(info, proj, cb=None):
    """بعد تغيّر كلمات القرابة لممثلي اللعبة: الترجمات التي فيها رموزهم (\\n[7]) تُحذف لتُترجم من جديد بالمعنى،
    والنصوص التي هي كلمة القرابة وحدها تأخذ ترجمتها من أسماء اللعبة. التصحيحات اليدوية تبقى."""
    root = info.get("root")
    if not root or not proj or not getattr(proj, "memory", None):
        return 0
    e = lib_get(root)
    if not e:  # لعبة جديدة: تُترجم بالكلمات من البداية، ويحفظها lib_update
        return 0
    words = actor_words(root)
    old = {int(k): v for k, v in (e.get("actor_words") or {}).items()}
    try:
        mine = manual_load(root)
    except Exception:  # noqa
        mine = {}
    n = 0
    fixed = dict((a, b) for a, b in names_load(root) if a and b and is_kin(a))
    for w in words.values():
        fixed.setdefault(w, kin_ar(w))
    for s in [x for x in proj.memory if x.strip() in fixed or (is_kin(x) and kin_ar(x))]:
        b = fixed.get(s.strip()) or kin_ar(s)
        if b and proj.memory.get(s) != b and s not in mine:
            proj.memory[s] = b
            n += 1
    new_ids = {k for k, v in words.items() if old.get(k) != v}
    if new_ids:
        drop = []
        for s in list(proj.memory):
            if s in mine or "\\" not in s:
                continue
            for part in _NAMEBOX.split(s)[::2]:
                if any(int(x) in new_ids for x in _ACTOR_CODE.findall(part)):
                    drop.append(s)
                    break
        for s in drop:
            proj.memory.pop(s, None)
        n += len(drop)
        if drop and cb:
            cb.log("كلمات القرابة (%s): %d جملة تُترجم من جديد بالمعنى الصحيح"
                   % ("، ".join(sorted(set(words.values())))[:120], len(drop)))
    if words != old:
        lib_set(root, actor_words={str(k): v for k, v in words.items()})
    return n


