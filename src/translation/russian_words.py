# @arabizer-part indent=0
# ===================== المذكر والمؤنث في النصوص الروسية: «Я рада» ← «أنا سعيدة» لا «أنا سعيد» =====================
# الروسية تكتب جنس المتكلم في الكلمة نفسها (рада لا рад، пришла لا пришёл)، فالدليل في السطر ولا يلزم معرفة الشخصية.
# صف جديد في _RU_TRAIT: جذر الوصف الروسي القصير، ونهايته للمذكر (كما هي)، وما يأتي به المترجم عربياً.
_RU_TRAIT = [(re.compile(r"\b(?:%s)%s\b" % (stem, "а"), re.I), re.compile(r"\b(?:%s)%s\b" % (male, "")), ar.split()) for stem, male, ar in (
    ("рад", "рад", "سعيد مسرور"), ("счастлив", "счастлив", "سعيد مسرور"), ("довольн", "доволен", "سعيد مسرور"), ("готов", "готов", "مستعد جاهز"),
    ("уверен", "уверен", "متأكد واثق"), ("устал", "устал", "متعب مرهق"), ("согласн", "согласен", "موافق متفق"), ("голодн", "голоден", "جائع"),
    ("занят", "занят", "مشغول"), ("удивлен", "удивлен|удивлён", "مندهش متفاجئ"), ("благодарн", "благодарен", "ممتن شاكر"), ("способн", "способен", "قادر"),
    ("виноват", "виноват", "مذنب مخطئ آسف"), ("свободн", "свободен", "حر متفرغ"), ("возбужден|возбуждён", "возбужден|возбуждён", "متحمس مثار هائج"),
    ("спокойн", "спокоен", "هادئ مطمئن"), ("обязан", "обязан", "مدين ملزم مجبر"), ("вынужден", "вынужден", "مضطر مجبر"), ("больн", "болен", "مريض"),
    ("возмущен", "возмущен|возмущён", "غاضب ساخط"), ("осторожн", "осторожен", "حذر"), ("серьезн|серьёзн", "серьезен|серьёзен", "جاد"), ("одн", "один", "وحيد"),
    ("расстроен", "расстроен", "منزعج مستاء حزين"), ("смущен", "смущен|смущён", "محرج"), ("напуган", "напуган", "خائف مرعوب"), ("заинтригован", "заинтригован", "مفتون مهتم فضولي"))]
_RU_ME = re.compile(r"(?<![ء-ي])(?:[وف]?[أا]نا|[وفل]?[أإ]نني|[وف]?لست|[وف]?كنت|[وف]?س?أكون) (?:حق[اً]+ |غير )?$")
_RU_WHO = re.compile(r"\b(?:я|ты|она)\b", re.I)
_RU_ALONE = re.compile(r"(?:^|[.,!?…:—-]|\b(?:не|очень|так|была|буду|бы|всегда|и|но|а|ну|да|вполне|совсем|только))\W*$", re.I)
_RU_SUBJ = re.compile(r"^(?:\{[^{}]*\}|<[^<>]*>|\\+\w+\[\w*\]|[^\w{<\\])*(?:(Она|Он)|([А-ЯЁ][а-яё]{2,})) (?:(?:\w+о|уже|снова|ещё|тут|опять|всё|резко|затем|потом|не) )?([а-яё]{2,}?)(?:(ла(?:сь)?)|(л(?:ся)?)|([еёи]т(?:ся)?))(?![\w-])")
_RU_LAT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", "a b v g d e e z z i i k l m n o p r s t u f h s ch sh sh - i - e u a".split()))


def _ru_latin(name):
    return "".join(_RU_LAT.get(c, "").replace("-", "") for c in name.lower()).capitalize()


def _ru_line(src, tr):
    if "а" in src:
        for her, him, ar in _RU_TRAIT:
            got = her.search(src)
            # بلا я/ты/она: الوصف أول الكلام («Рада, что…»)، لا بعد اسم («Команда рада» ← «الفريق سعيد»)
            if got and (_RU_WHO.search(src) or _RU_ALONE.search(src[:got.start()])) and not him.search(src) and not re.search(r"(?<![ء-ي])[وف]?(?:%s)ة(?![ء-ي])" % "|".join(ar), tr):
                found = list(re.finditer(r"(?<![ء-ي])([وف]?(?:%s))[\u064b-\u0652]*ا?[\u064b-\u0652]*(?![ء-ي])" % "|".join(ar), tr))
                # وصفان في السطر («إن كان السيد سعيدًا فأنا سعيد»): ما بعد «أنا» أولاً
                at = next((m for m in found if len(found) > 1 and _RU_ME.search(tr[:m.start()])), found[0] if found else None)
                if at:
                    tr = tr[:at.start()] + at.group(1) + "ة" + tr[at.end():]
    got = _RU_SUBJ.match(src)
    if not got or got.group(6) and not got.group(1):
        return tr
    who = {"Она": "f", "Он": "m"}.get(got.group(1)) or ("f" if got.group(4) else "m")
    if got.group(1) == "Он" and got.group(4) or got.group(1) == "Она" and got.group(5):
        return tr
    name = _ru_latin(got.group(2)) if got.group(2) else None
    more = len(re.findall(r"(?:\bи|,) (?:\w+о )?[а-яё]{2,}%s\b" % ("ла(?:сь)?" if who == "f" else "л(?:ся)?"), src[got.end():]))
    if re.search(r"\b(?:он|она|они|я|ты)\b", src[got.end():], re.I):
        more = 0
    people = [_ru_latin(n) for n in re.findall(r"\b[А-ЯЁ][а-яё]{2,}\b", src) if n not in ("Она",)]
    return _cast_act(tr, who, name, not got.group(6), more, people)


def russian_gender_fix(src, tr):
    """الوصف والفعل بجنس صاحبهما كما كتبته الروسية، في كل جملة إن تساوى عددها في الأصل والترجمة، وإلا في أولها."""
    if not isinstance(src, str) or not isinstance(tr, str) or not re.search("[а-яё]", src) or not has_arabic(tr):
        return tr
    a, b = _CAST_CUT.split(src), _CAST_CUT.split(tr)
    if len(a) != len(b):
        return _ru_line(src, tr)
    return "".join(x + y for x, y in zip([_ru_line(x, y) for x, y in zip(a, b)], _CAST_CUT.findall(tr) + [""]))


# ---------- كلمات روسية يقرؤها المترجم معنى آخر (بعد مرورها بالإنجليزية): ширинка ← fly ← «ذبابة» ----------
# الأصل، الخطأ، صوابه. صف جديد = سطر في test_russian_words
_RU_BAD = [(re.compile(s, re.I), re.compile(_AR_IN + b + _AR_OUT), good) for s, b, good in (
    (r"\b(?:хозяин|господин)\b", r"[أا]ستاذي?", "سيدي"),
    (r"\bширинк", r"(?:سحاب )?ذباب(?:ة|ت) ?(?:الخاصة? ب)?(ك|كم|ه|ها|ي)", r"سحاب بنطال\1"), (r"\bширинк", r"ذبابة(?= (?:ال)?(?:جينز|بنطال|بدل|سروال)[ء-ي]*)", "سحاب"), (r"\bширинк", r"(ب?)(?:ال)?ذبابة", r"\1سحاب البنطال"),
    (r"\bпонял[аи]?\b(?!.*\bполуч)", r"حصلت علي(?:ه|ك)", "فهمت"), (r"\bкакого (?:хуя|хера|хрена|ч[её]рта)\b", r"ما (?:هي|هذه) اللعنة(?! ال[تذ])", "ما هذا بحق الجحيم"),
    (r"(?:^|[.!?…] ?)(?:(?:ох|ух|бля\w*|ах),? )?сука\b", r"(?:ال|يا )?كلبة(?= ?(?:[،,.!?؟…]|$))", "اللعنة"), (r", сука\b", r"(?<!يا )(?:ال)?كلبة(?= ?(?:[،,.!?؟…]|$))", "يا كلبة"))]
_BONER = re.compile(r"\bстояк|\bboners?\b|\bhard-?ons?\b", re.I)
_RU_YOUNG = re.compile(r"реб[её]н|\bдет(?:и|ей|ям|ск)|школьни|малолет|несовершеннолет|подрост|девочк|мальчик|\b1?\d лет\b", re.I)
_RU_SEX = [(re.compile(s, re.I), re.compile(_AR_IN + b + _AR_OUT), good) for s, b, good in (
    (r"^(?!.*\bязык).*\bминет", r"([وفبلك]*)(?:ال)لسان", r"\1المص"),
    (r"\bкончил[аи]?(?=\s*(?:[.!?…,]|$))|\bкончить(?=\s*(?:[.!?…,]|$))", r"([وف]?)(?:انتهي(ت|نا)|انته(ت))", r"\1قذف\2\3"), (r"(?:быстр|скор)\w+ кончить|\bкончить(?=\s*(?:[.!?…,]|$))", r"([أتين])نهي(?: الأمر)?", r"\1قذف"))]
_RU_FUCK = re.compile(r"\b(?:по|от|за|вы)?трах(?:(ни|ай|нем|аем)(?:те)?|а?н?у?л[аи]?|\w+)(ся|сь)?\b", re.I)
_RU_EN = {"я": "I", "ты": "you", "вы": "you", "тебе": "you", "вам": "you", "она": "she", "он": "he", "хочу": "want", "хочешь": "want", "хотите": "want", "хотел": "want", "хотела": "want"}
_RU_OBJ = {"меня": "me", "тебя": "you", "вас": "you", "её": "her", "ее": "her", "его": "him", "их": "them", "нас": "us"}


def _ru_as_english(src):
    """السطر الروسي وكلماته التي تقرؤها قواعد fuck_words.py بالإنجليزية: «Я хочу тебя трахнуть» ← «I want fuck you»."""
    obj = []

    def word(m):
        w = m.group(0).lower()
        if w in _RU_OBJ:
            obj.append(_RU_OBJ[w])
            return "" if _RU_FUCK.search(src[m.end():m.end() + 30]) else _RU_OBJ[w]
        if _RU_FUCK.fullmatch(w):
            return ("fucked" if re.search("л[аи]?(?:ся|сь)?$", w) and "чтоб" not in src.lower() else "fuck") + (" " + obj[-1] if obj and not re.match(r"\W*(?:%s)\b" % "|".join(_RU_OBJ), src[m.end():], re.I) else "")
        return _RU_EN.get(w, m.group(0))
    return re.sub(" +", " ", re.sub(r"[А-Яа-яЁё]+", word, re.sub(r",? чтобы?\b", "", src)))


def russian_words_fix(src, tr):
    for s, bad, good in _RU_BAD:
        if s.search(src):
            tr = bad.sub(good, tr)
    if _RU_YOUNG.search(src) or _FUCK_YOUNG.search(src):
        return tr
    for s, bad, good in _RU_SEX:
        if s.search(src):
            tr = bad.sub(good, tr)
    return _sex_fix(_ru_as_english(src), tr) if _RU_FUCK.search(src) else tr


def russian_fix(src, tr):
    """كل ما يُصحَّح في ترجمة من الروسية: الكلمات ثم المذكر والمؤنث. غير الروسي يرجع كما هو."""
    if not isinstance(src, str) or not isinstance(tr, str):
        return tr
    if "بونر" in tr and _BONER.search(src):
        tr = re.sub(_AR_IN + r"([وفبلك]*(?:ال)?)بونر", r"\1انتصاب", tr)
    return russian_gender_fix(src, russian_words_fix(src, tr)) if re.search("[а-яё]", src) and has_arabic(tr) else tr
