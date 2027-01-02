# @arabizer-part indent=0
# ===================== تعبير وسط الجملة تُرجم بحروفه: «Everyone's on edge» ← «الجميع متوترون» لا «على حافة الهاوية» =====================
# الصف: ما يلزم في الأصل | ما يكتبه المترجم خطأً | المعنى. الجملة القصيرة القائمة بنفسها في short_lines.py.
_IDIOM_TEXT = r"""
\bon edge\b(?! of) ;; (?:علي |على )حافة(?: الهاوية)? ;; في توتر
\bon the same page\b ;; (?:على|في) (?:نفس )?الصفحة(?: نفسها)?|(?:على|في) نفس (?:ال)?صفحة ;; على رأي واحد
\bon board\b(?!.*\b(?:ships?|boats?|planes?|trains?|aircraft|vessel|crew)\b) ;; على متن(?: الطائرة| السفينة)? ;; مع الفكرة
\bgot (?:your|ya) back\b ;; لقد حصلت على ظهرك ;; أنا أسندك
\bgot my back\b ;; (?:حصلت على|تحمي|لديك) ظهري ;; تسندني
(?<!even )\bif you say so\b(?! i\b|, i\b) ;; (?:لو|إذا) (?:كنت )?(?:قلت|تقول) (?:ذلك|هذا) ;; كما تقول
(?<!even )\bif you say so\b(?! i\b|, i\b) ;; (?:لو|إذا) (?:كنت )?تقولين (?:ذلك|هذا) ;; كما تقولين
\bserves? you right\b ;; (?:إنه )?(?:يخدمك|تخدمك|يخدم لك) (?:الحق|بشكل صحيح|جيدًا|الصحيح) ;; تستحق ما جرى لك
\bcount me in\b ;; (?:قم )?(?:بإعتباري|باعتباري|عد لي|عدني|احسبني)(?: في)?(?![ء-ي]) ;; أنا معكم
\bdon't beat yourself up\b ;; لا ت(?:تغلب على|ضرب|هزم) نفسك ;; لا تلم نفسك
\bbeating yourself up\b ;; تضربين نفسك ;; تلومين نفسك
\bbeating yourself up\b ;; تضرب نفسك ;; تلوم نفسك
\bbeating himself up\b ;; يضرب نفسه ;; يلوم نفسه
\bbeating herself up\b ;; تضرب نفسها ;; تلوم نفسها
\bbeating myself up\b ;; أضرب نفسي ;; ألوم نفسي
\b(?:gotta|better|should|must|to|let's|can|we'll|we|you|everyone|all) stick together\b ;; (?:ن|أن ن)لتزم معًا|نلتزم معا|نلتصق معًا ;; نبقى معًا
\bstick together\b ;; عصا معًا?ا? ;; ابقوا معًا
\bcall it a day\b ;; (?:أن )?نسميها? (?:اليوم|يومًا|يوما) ;; نكتفي بهذا اليوم
\bcall it a day\b ;; سأ(?:نهيه|سميه) يومًا ;; سأكتفي بهذا اليوم
\bget a grip\b(?! on) ;; احصل على (?:قبضة|السيطرة) ;; تمالك نفسك
\bget it together\b ;; احصل عليها? معًا ;; تمالك نفسك
\bget a load of (?:this|that)\b ;; (?:احصل|الحصول|احصلوا) على حمولة من (?:هذا|ذلك) ;; انظروا إلى هذا
\bout of the blue\b ;; (?:من|خارج) (?:اللون )?الأزرق ;; فجأة
\brain check\b ;; (?:إجراء |أخذ )?(?:فحص|شيك) المطر ;; التأجيل
\bpissed off\b ;; متبول ;; غاضب
\bbuzzkill\b ;; قاتلاً? ?للطنين|قاتل(?:ًا|اً)? (?:لل)?(?:طنين|الطنين) ;; مفسدًا للمتعة
\bon a dime\b ;; بسنت واحد|على (?:عشرة )?سنت(?:ات)?|بعشرة سنتات ;; في لحظة
\bsucks that\b ;; تمتص أن|يمتص أن|مص أن ;; مؤسف أن
\b(?:that|this|it|which) sucks\b ;; (?:هذا |ذلك |إنه |إنها )?(?:يمتص|تمتص|مقرف جدًا)(?![ء-ي]) ;; هذا سيئ
\bwhat took you so long\b ;; ما الذي (?:أخذك|استغرقك|أخذ منك)(?: وقتًا)?(?: وقتا)? (?:طويلاً|طويلًا|طويلا|كل هذا الوقت) ;; لماذا تأخرت
\bwhat's taking \w+ so long\b ;; ما الذي (?:يأخذك|يستغرقك) (?:وقتًا |وقتا )?(?:طويلاً|طويلًا|طويلا) ;; لماذا تتأخر
\bain't (?:that|you|it|he|she) a hoot\b ;; ليس هذا صيحة|أليس كذلك ;; يا له من أمر مضحك
\bbe a hoot\b ;; (?:سيكون ذلك|ستكون) صيحة ;; سيكون ذلك ممتعًا
\bthis is messed up\b|\bthat's messed up\b ;; هذا (?:عابث|معيب|افسدت|أفسد|مشوش|فوضوي)(?![ء-ي]) ;; هذا غير معقول
\byou bet (?:i|we|it|they|he|she) (?:do|did|will|am|are|is|have|can)\b(?= ?(?:$|[.!,]| and\b)) ;; (?:أنت تراهن|أراهن|أنت تراهنين)(?: على ذلك| أن(?:نا|ني|ها|ه|هم)(?: كذلك| سوف| أفعل ذلك| فعلت ذلك| سأفعل ذلك| أفعل| فعلت| سأفعل| سنفعل| نفعل)?)(?![ء-ي]) ;; بالتأكيد
\bdown in the dumps\b ;; (?:للنظر|النظر|تنظر|تبدو|لتبدو|أن تبدو) (?:إلى الأسفل )?في (?:مقالب|مكبات) (?:النفايات|القمامة) ;; للحزن هكذا
\bshort end of the stick\b ;; (?:أعلق )?(?:بالنهاية|بالطرف|في النهاية|النهاية|الطرف) (?:القصيرة|القصير) (?:للعصا|من العصا) ;; أخرج بالنصيب الأسوأ
\bheebie-? ?jeebies\b ;; (?:الهيبي|هيبي)-?\s*(?:جيبي|الجيبي|جيبيز) ;; القشعريرة
\bgive (?:her|him|them) back\b ;; أعط(?:ها|ه|هم|يها|يه) ظهر(?:ها|ه|هم) ;; أعدها إلينا
\bput (?:us |me )?through (?:our|my) paces\b ;; (?:مررنا|مررت) بخطوات(?:نا|ي) ;; اختُبرنا بقسوة
\bi know, right\b ;; أنا أوافق|أعلم، صحيح|أعرف، صحيح|أنا أعلم، أليس كذلك ;; أليس كذلك
\b(?:been|was|is|had|be) a blast\b ;; انفجار(?:ًا|اً|ا)? ;; ممتعًا
\b(?:i'm|i am) not mad\b ;; (?:أنا )?لست مجنون(?:ًا|اً|ا|ة)? ;; لست غاضبًا
\bno telling what\b ;; لا يمكننا إخبارنا بما|ليس هناك ما يمكن أن يخبرنا بما|لا أقول ما ;; لا أحد يعلم ما
^\W*yo\b\s*[,!] ;; يو(?=\s*[،,!]) ;; هيه
(?<!come )\bevolve to{2,}\b ;; (?:(?:الاعوجاج|الالتواء) )?(?:ي|ت)?تطور (?:أيض(?:ًا|اً|ا)|كذلك) ;; تطور إلى
\b(?:no|sorry|well),? i'm afraid not\b ;; لا أخشى ذلك ;; للأسف لا
\bcome to think of it\b ;; تعال للتفكير في (?:الأمر|ذلك) ;; بعد التفكير في الأمر
(?:^|[.!?…] )\W*to think\b(?! about| of) ;; للتفكير في أن|أعتقد أن ;; من كان يظن أن
\bfirst things first\b ;; (?:أول الأشياء|الأشياء الأولى) أول(?:ًا|اً|ا) ;; الأهم أولًا
\bthat's not it\b ;; (?:هذا|ذلك) ليس (?:كل شيء(?: على الإطلاق)?|هو(?: الأمر)?) ;; ليس الأمر كذلك
(?:^|[.!?…] |so, )\W*this is it\b ;; (?:هذا|ذلك) كل شيء ;; حانت اللحظة
\byes!? that's it! ;; هذا كل شيء ;; هذا هو
\bcalm yourself\b ;; (?:يرجى )?تهدئة نفسك ;; اهدأ
\bjust watch me\b ;; فقط شاهد(?:ني| me) ;; راقبني فحسب
\bjust (?:teasing|kidding|messing|joking)\b ;; كنت مجرد (?:إغاظة|مزاح|مزحة|العبث) ;; كنت أمزح
\bmake it out okay\b ;; (?:سوف )?نجعل الأمر على ما يرام ;; سننجو
\bmy bad\b ;; يا سيئ?ء? ;; خطئي
\bforget i said\b ;; ننسى أنني ;; انسَ أنني
^(?!.*\b(?:stop|halt|stand)\b).*\bwhoa\b ;; قف(?: قف)* ;; مهلًا
^(?!.*\b(?:stop|halt|stand)\b).*\bwhoa\b.*\bwhoa\b ;; مهل(?:ًا|اً|ا)، مهل(?:ًا|اً|ا) ;; مهلًا مهلًا
\bwhoops(?:y|ie)?\b ;; صيحة ;; عفوًا
\*cough ;; السعال ;; سعال
\bwhat gives\b ;; ماذا يعطي ;; ما الحكاية
\bwebs\b(?!ite) ;; الويب ;; شباك العنكبوت
\btall tales?\b ;; (?:حكايات|قصص) طويلة ;; حكايات خيالية
\bpint-? ?sized\b ;; بحجم (?:نصف لتر|باينت|مكيال) ;; صغار
\ball sizzle and no steak\b ;; كل شيء أزيز ولا (?:يوجد )?شريحة لحم ;; كلام كثير بلا فعل
\bego trip\b ;; تذهب في رحلة (?:الأنا|غرور) ;; تتعالى على غيرك
\b(?:when|as) (?:i|we) came to ?(?:$|[.,…]) ;; (?:وصلنا|أتينا|جئنا) إلى ;; استعدنا وعينا
\b(?:easy|simple) as pie\b ;; مثل (?:ال)?فطيرة ;; للغاية
\brunning on empty\b ;; الركض وأنت فارغ ;; أن تكمل وأنت منهك
\bfish in a barrel\b ;; (?:مثل )?(?:ال)?سمك في (?:ال)?برميل ;; صيد سهل
\bpay you back for (?:saving|rescuing|helping)\b ;; أدفع لك المال ;; أرد لك الجميل
\bwhadda ?ya care\b|\bwhat do you care\b ;; ماذا يهمني ;; ما شأنك
\b(?:there|there,) you see! ;; هناك، ترى ;; أرأيت
\bcleared out of\b ;; (?:قد )?تم تطهيرهم من هنا ;; غادروا المكان
\bsilence your phone\b ;; هل صمت هاتفك ;; هل كتمت صوت هاتفك
\bout of it\b ;; أنك خرجت قليل(?:ًا|اً|ا) عن ذلك ;; أنك لست على طبيعتك
\btip of the iceberg\b ;; (?:طرف|قمة) جبل الجليد ;; غيض من فيض
\bcost an arm and a leg\b ;; (?:كلف|يكلف|تكلف)(?:ني|ك|ه|نا)? ذراعًا وساقًا ;; كلف ثمنًا باهظًا
\bpiece of cake\b ;; (?:لقد )?(?:كانت |ستكون |سيكون )?قطعة (?:من )?(?:ال)?كعك(?:ة)? ;; أمر سهل
\bwork(?:ed)? up\b(?! (?:a|an|the|some|to)\b) ;; ما الذي (?:اشتغلت|عملت) عليه(?: جميعًا)? ;; ما الذي يزعجك هكذا
"""
_IDIOM_ROWS, _IDIOM_ANY = [], []
# «لدينا لإنقاذ ريو» ← «علينا إنقاذ ريو». «everything I have to protect her» ملك، لا وجوب
_MUST_SRC = re.compile(r"\b(?:have|has|had|gotta) (?:got )?to\b|\bgotta\b")
_MUST_OWN = re.compile(r"\b(?:everything|all|what|whatever|nothing|anything|something|reason|time|chance|power|strength|no one|nobody)(?: that)? (?:\w+ )?(?:\w+ )?(?:have|has|had|got) to\b")
_MUST_AR = re.compile(r"(?<![ء-ي])(?<!ما )(?<!شيء )(و|ف)?لدي(نا|ك|كم|ه|ها|هم)?(\s+)ل((?:ل[ء-ي]{4,}|[ء-ي]+ة|[أإا][ء-ي]{3,}|م(?:ساعد|واجه|حارب|قابل|تابع|غادر|قاتل)[ةت][ء-ي]*))(?![ء-ي])")
_TALK_OF = re.compile(r"(?:تحدث|الحديث|نتحدث|يتحدث) عن (?:أمر )?([ء-ي]+(?: ال[ء-ي]+)?)")
_ALL_DO = {"كن": "كونوا", "انتظر": "انتظروا", "اهدأ": "اهدؤوا", "توقف": "توقفوا", "انظر": "انظروا", "اسمع": "اسمعوا", "استمع": "استمعوا", "أسرع": "أسرعوا", "اركض": "اركضوا",
           "احذر": "احذروا", "ابق": "ابقوا", "تعال": "تعالوا", "استعد": "استعدوا", "اتبعني": "اتبعوني", "تماسك": "تماسكوا", "اهرب": "اهربوا", "تراجع": "تراجعوا", "استيقظ": "استيقظوا"}


def must_fix(low, tr):
    if not _MUST_SRC.search(low) or _MUST_OWN.search(low):
        return tr

    def put(m):
        verb = m.group(4)
        said = "ال" + verb[1:] if verb[0] == "ل" else "أن " + verb if re.match("[أنيت]", verb) and not re.match("إ|أ[ء-ي]+ة$|أخذ|أكل|ت[ء-ي]{2,}[يو][ء-ي]", verb) else verb
        return "%sعلي%s%s%s" % (m.group(1) or "", m.group(2) or "", m.group(3), said)
    return _MUST_AR.sub(put, tr)


def everyone_fix(src, tr):
    """«كن حذرا، الجميع!» ← «كونوا حذرين يا رفاق!». «Agumon, everyone…» نداء لاثنين لا يُمس."""
    if "، الجميع" not in tr or not re.search(r", ?everyone\b", src) or re.search(r"(?:^|[.!?…]\s*)\W*(?:[A-Z][a-z]+ )?(?!Okay|Hey|Hi\b|Hello|Right|Alright|Sorry|Thanks|Well|Yeah|Yes|No\b|Listen|Hurry|Quick|Wait|Run|Stop|Look|Attention|Careful|Welcome|Goodbye|Bye|Morning|Quiet|Cheers)[A-Z][a-z]+, ?everyone\b", src):
        return tr

    def put(m):
        said = re.sub(r"^(\W*)([ء-ي]+)", lambda w: w.group(1) + _ALL_DO.get(w.group(2), w.group(2)), m.group(1))
        return re.sub(r"(?<=كونوا )(حذر|مستعد|هادئ)(?:ًا|اً|ا)?(?![ء-ي])", r"\1ين", said) + " يا رفاق"
    return re.sub(r"([^.!?؟…\n]*)، الجميع(?=\s*(?:[.!؟?…]|$))", put, tr)


def talk_about_fix(low, tr):
    """«Talk about pathetic» تعجب لا طلب حديث: «يا له من مثير للشفقة»."""
    if not re.search(r"(?:^|[.!?…] )\W*talk about (?!it\b|that\b|this\b|what|how|them|him|her|me\b|us\b|your|our|my|the\b)", low):
        return tr
    return _TALK_OF.sub(lambda m: "يا له من " + re.sub(r"(?<![ء-ي])ال(?=[ء-ي]{3})", "", m.group(1)), tr, count=1)


def _idiom_rows():
    if not _IDIOM_ROWS:
        for line in _IDIOM_TEXT.strip().split("\n"):
            en, bad, good = (x.strip() for x in line.split(";;"))
            bad = re.sub(r"([اً]{2}|ًا|اً)(?=[ )|]|$)", "(?:ًا|اً|ا)", bad)   # التنوين يُكتب قبل الألف أو بعدها أو لا يُكتب
            _IDIOM_ROWS.append((re.compile(en), re.compile(r"(?<![ء-ي])((?:[وف](?=[ء-ي]))?)(?:%s)(?![ء-ي])" % bad.replace(" ", r"\s+")), good))
        _IDIOM_ANY.append(re.compile("|".join(en.pattern for en, _bad, _good in _IDIOM_ROWS)))
    return _IDIOM_ROWS


def idiom_fix(src, tr):
    """التعبير بمعناه في مكانه، والباقي كما هو بلا ترجمة جديدة."""
    if not isinstance(src, str) or not isinstance(tr, str) or len(src) > 1500 or not has_arabic(tr):
        return tr
    rows = _idiom_rows()
    low = re.sub(r"\s+", " ", src.lower().replace("’", "'"))
    tr = talk_about_fix(low, everyone_fix(src, must_fix(low, tr)))
    if not _IDIOM_ANY[0].search(low):
        return tr
    for en, bad, good in rows:
        if en.search(low) and bad.search(tr):
            tr = bad.sub(lambda m, g=good: m.group(1) + g, tr)
    return tr
