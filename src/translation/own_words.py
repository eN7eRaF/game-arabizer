# @arabizer-part indent=0
# ===================== «الخاص بك» مكان الضمير: «الكمبيوتر الخاص بك» ← «كمبيوترك» =====================
# Google يكتب your phone «الهاتف الخاص بك»: صحيحة وثقيلة، وفي كل سطر تقريباً. الضمير يُلحق بالاسم نفسه إن عُرف مكانه بلا شك.
_OWN_PRON = {"بك": "ك", "بكم": "كم", "بها": "ها", "به": "ه", "بهم": "هم", "بنا": "نا", "بي": "ي"}
_OWN = re.compile(r"(?<![ء-ي\u064b-\u0652])(?:([ء-ي\u064b-\u0652]+) )?([ء-ي\u064b-\u0652]+) الخاصة? (%s)(?![ء-ي])" % "|".join(_OWN_PRON))
# وصف بعد الاسم («هاتفك الجديد»): ما آخره ياء النسب، وهذه. غيرها («ضرب الرجل الكرة») لا يُعرف أيهما المقصود فيبقى
_OWN_ADJ = re.compile(r"ال(?:.{2,}ية?|محمولة?|صغيرة?|كبيرة?|ساخنة?|جديدة?|قديمة?|مفضلة?|حاد|حادة|أقصى|أول|أولى|أخيرة?|محرز|سمينة?|لذيذة?|لعينة?|قصيرة?|طويلة?|لطيفة?|رائعة?|جميلة?|آخر|أخرى|ضيقة?|قويّ?ة?|ثانية?|مريحة?|خفيفة?|"
                      r"جذابة?|رخيصة?|كاملة?|ضخمة?|جيدة?|آمنة?|حساسة?|قبيحة?|مثيرة?|سميكة?|بذيئة?|قذرة?|أكبر|أصغر|وحيدة?|رطبة?|ميتة?|معتادة?|مملة?|أصلية?|فريدة?|مفيدة?|ثقيلة?|فاسدة?|بسيطة?|محرجة?|ثابتة?|كريمة?|ثمينة?|مهمة?|سريعة?|"
                      r"مصغرة?|عزيزة?|ناعمة?|صلبة?|منتصبة?|متدلية?|سابقة?|جديد|خاصرة|لامعة?|باردة?|دافئة?|نائمة?|غالية?|مسكينة?|أسود|أبيض|أحمر|أزرق|سوداء|بيضاء|حمراء|زرقاء|وردية?|مكسورة?|مخفوق|مقدد|افتراضية?|يمنى|يسرى|أيمن|أيسر)")
# بلا «ال» قبل «الخاص» («أحب قضيب الخاص بك»): لا يُعرف أنه اسم إلا لهذه
_OWN_BARE = set("انتصاب كس قضيب بظر مؤخرة عاهرة وقحة سراويل وتيرة ندرة ملابس عبدة لعبة غرفة كلبة".split())
# لا يقبل الضمير مباشرة أو يلتبس: «منيك» شتيمة، و«الشيء» يُكتب «شيئك»، وما ليس اسماً
_OWN_NOT = re.compile(r"ال(?:مني|حالي|تالي|آن|يوم|ليلة|ذي|تي|ذين|كل|جميع|بعض|أنا|سمو|.*(?:ون|ات هن))|.*[اىوؤ]|.{0,2}")

_OWN_YA = re.compile("ال(?:كرسي|زي|وعي|سعي|أنثى|نادي|وصي|حي|ثدي|مشتري|راعي|شاي|محامي|كيميائي|راديو)")   # آخرها ياء وليست وصفاً
# «زي الخادمة»: نوع الزي، فلو صار «زي خادمتك» لصار لشخص آخر
_OWN_DRESS = re.compile(r"[وف]?[بكل]?(?:زي|أزياء|فستان|تنورة|ملابس|قميص|قبعة|بدلة|بذلة) ال(?:خادمات?|خادمة|جوكر|ساحرة|ممرضة|مشجعة|مشجعات|أرنب|ملكة|أميرة|راهبة|بحار|شرطية?|عروس|عاهرة|فتاة|طالبة?|بطل|نادلة|سكرتيرة)")


def _own_join(word, pron):
    """الاسم وقد لحقه الضمير، أو None إن لم يُعرف كيف يُكتب. «الغرفة» + ك ← «غرفتك»."""
    w = re.sub("[\u064b-\u0652]", "", word)
    m = re.fullmatch(r"([وف]?[بك]?)ال(.{2,})", w)
    pre, core = m.groups() if m else ("", w)
    if _OWN_NOT.fullmatch("ال" + core) or core.endswith("ين") and core[:-2] not in ("تمر", "عر", "جب", "تدخ", "تلو", "تأم", "تخم", "تكو", "سك", "عج") or core.startswith("ل") and not m:
        return None
    if core.endswith("ء"):
        if core != "شيء":
            return None
        core = "شيئ"
    if core.endswith("ة"):
        core = core[:-1] + "ت"
    elif pron == "ي" and core.endswith("ي"):
        return None
    return pre + core + pron


# الألقاب: Your Highness «صاحب السمو الخاص بك» ← «سموك». بلا «صاحب» ولا «صاحبة»: الإنجليزية لا تقول أمير هو أم أميرة
_TITLE_SRC = re.compile(r"\byour (?:royal |imperial |serene )?(highness|majesty|excellency)\b|\b(?:Your|YOUR) (Grace|GRACE)\b(?! (?:and|is|of)\b)", re.I)
_TITLE_GRACE = re.compile(r"\bY(?:our|OUR) G(?:race|RACE)\b")
_TITLE_AR = {"highness": "سموك", "majesty": "جلالتك", "excellency": "سعادتك", "grace": "سموك"}
_TITLE_OTHER = re.compile(r"\b(?:his|her|their) (?:royal |imperial )?(?:highness|majesty|excellency|grace)", re.I)
_TITLE_BAD = re.compile(r"(?<![ء-ي])(?:(?:أيها |يا )?([وف]?[لب]?)صاحبة? (?:السمو|الجلالة|السعادة|المعالي|الفخامة|النعمة)(?: (?:الملكي|الإمبراطوري)ة?)?( الخاصة? بكم?)?|(?:يا )?([وف]?[لب]?)نعمتكم?())(?![ء-ي])")


def title_fix(src, tr):
    """ألقاب المخاطَب بصيغة واحدة تصح للذكر والأنثى. السطر الذي فيه صاحب لقب آخر (his Majesty) لا يُصحَّح منه إلا «الخاص بك»."""
    if "صاحب" not in tr and "نعمت" not in tr or not isinstance(src, str):
        return tr
    kinds = {(m.group(1) or "grace").lower() for m in _TITLE_SRC.finditer(src) if m.group(1) or _TITLE_GRACE.search(m.group(0))}
    if len(kinds) != 1:
        return tr
    kind, other = kinds.pop(), _TITLE_OTHER.search(src)

    def put(m):
        if other and not m.group(2) or m.group(3) is not None and kind != "grace":
            return m.group(0)
        return (m.group(1) or m.group(3) or "") + _TITLE_AR[kind]
    return _TITLE_BAD.sub(put, tr)


def own_fix(src, tr):
    """«هاتفك» مكان «الهاتف الخاص بك». ما بينه وبين «الخاص» أكثر من وصف واحد، أو لا يُعرف أنه وصف، يبقى."""
    tr = title_fix(src, tr) if isinstance(tr, str) else tr
    if not isinstance(tr, str) or "الخاص" not in tr:
        return tr

    def put(m):
        a, b, pron = m.group(1), m.group(2), _OWN_PRON[m.group(3)]
        lead = m.group(1) + " " if a else ""
        if re.match(r"[وف]?[بك]?ال", b):
            if a and re.match(r"(?:[وف]?[بك]?ال|[وف]?لل)", a):   # اسم ووصفه: الضمير على الاسم
                if re.match("[وف]?لل", a) or not _OWN_ADJ.fullmatch(b) or _OWN_YA.fullmatch(b):
                    return m.group(0)
                new = _own_join(a, pron)
                return new + " " + b if new else m.group(0)
            new = None if _OWN_ADJ.fullmatch(b) and not _OWN_YA.fullmatch(b) or a and _OWN_DRESS.fullmatch(a + " " + b) else _own_join(b, pron)
            return lead + new if new else m.group(0)
        if b in _OWN_BARE:
            return lead + _own_join("ال" + b, pron)
        return m.group(0)
    return _OWN.sub(put, tr)
