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
\btip of the iceberg\b ;; (?:طرف|قمة) جبل الجليد ;; غيض من فيض
\bcost an arm and a leg\b ;; (?:كلف|يكلف|تكلف)(?:ني|ك|ه|نا)? ذراعًا وساقًا ;; كلف ثمنًا باهظًا
\bpiece of cake\b ;; (?:لقد )?(?:كانت |ستكون |سيكون )?قطعة (?:من )?(?:ال)?كعك(?:ة)? ;; أمر سهل
\bwork(?:ed)? up\b(?! (?:a|an|the|some|to)\b) ;; ما الذي (?:اشتغلت|عملت) عليه(?: جميعًا)? ;; ما الذي يزعجك هكذا
"""
_IDIOM_ROWS, _IDIOM_ANY = [], []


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
    if not _IDIOM_ANY[0].search(low):
        return tr
    for en, bad, good in rows:
        if en.search(low) and bad.search(tr):
            tr = bad.sub(lambda m, g=good: m.group(1) + g, tr)
    return tr
