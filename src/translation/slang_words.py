# @arabizer-part indent=0
# ===================== عامية الألعاب: كلمات يقرؤها المترجم بمعنى آخر =====================
# من مسح كل الترجمات المحفوظة (docs/project/STATUS.md): كل صف = الأصل الإنجليزي، ما يمنع الصف، الخطأ العربي، صوابه.
# «@» أول الخطأ = السوابق (و ف ب ل ك ال)، وتبقى في \1. لا يُغيَّر إلا الخطأ نفسه، ولا سطر جنسي فيه طفل أو قاصر.
_SL_P = r"([وف]?[بلك]?(?:ال)?|[وف]?لل)"
_SL_HELL = r"\bwhat the (?:actual |bloody |ever ?loving )?fuck\b"
_SL_TALK = [
    (r"\bmiss\b", r"pageant|beauty|contest|miss (?:world|universe)|crown", r"(يا )?ملكة جمال(?=(\s*(?:[….!؟?،,]|$))?)", lambda m: "يا آنسة" if m.group(1) else "آنستي" if m.group(2) is not None else "الآنسة"),
    (r"\bright ?\?", r"\bleft\b", r"يمين(?=\s*؟)", "صحيح"),
    (r"\bholy (?:shit|fuck|hell)\b", None, r"(?:يا )?(?:لل|ال)?(?:قرف|قذارة|حماقة|لعنة|هراء|جحيم|براز|خراء|تبا) (?:ال)?مقدسة?", "اللعنة"),
    (r"\bholy (?:crap|cow|moly|smokes)\b", None, r"(?:يا )?(?:لل|ال)?(?:قرف|قذارة|حماقة|بقرة|هراء|مولي|خراء|دخان) (?:ال)?مقدسة?", "يا للهول"),
    (r"\bheck no\b", None, r"(?:ال)?هيك،? لا", "بالطبع لا"),
    (r"\bheck (?:yeah|yes)\b", None, r"(?:ال)?هيك،? نعم", "بالتأكيد"),
    (r"\bas heck\b", None, r"(?:كما|مثل|ك) ?(?:ال)?هيك", "جدًا"),
    (r"\bheck if i know\b", None, r"(?:ال)?هيك إذا كنت أعرف", "لا أعرف إطلاقًا"),
    (r"\bthe heck\b", None, r"(ما|ماذا|من|أين|لماذا|كيف|متى) (?:ال)?هيك((?: [^؟?!.،,…]*[^\s؟?!.،,…])?)", lambda m: _sl_ask(m.group(1), m.group(2))),
    (r"\bhell (?:yeah|yes)\b", None, r"(?:ال)?جحيم،? نعم|نعم،? (?:ال)?جحيم", "بالتأكيد"),
    (r"\bhell no\b", None, r"(?:ال)?جحيم،? لا|لا،? (?:ال)?جحيم", "بالطبع لا"),
    (r"\b(?:jeez|geez)\b", None, r"(?:يا )?(?:ال)?جيزر?", "يا إلهي"),
    (r"\bmy lords?\b", r"\b(?:oh,? my lord|dear lord|god|pray\w*|jesus|church|heaven\w*)\b", r"([وف]?[لب]?)رب[يّ]", r"\1سيدي"),
    (_SL_HELL, None, r"(?:ما|يا لها من|يا لل?) ?(?:هي |هذه |هذا )?(?:ال)?لعنة(?=\s*(?:[؟?!.،,…]|$))", "ما هذا بحق الجحيم"),
    (_SL_HELL, None, r"ما (?:هي |هذه |هذا )?اللعنة( الذي| التي)?", lambda m: "ما" + m.group(1) + " بحق الجحيم" if m.group(1) else "ماذا بحق الجحيم"),
    (r"^\W*oh,? dear\s*(?:[.,!…?{<]|$)", r"\bdear [a-z]+", r"(?:يا )?عزيز(?:ي|تي)", "يا إلهي"),
    (r"\b(?:a|some|random|another) (?:\w+ )?dude\b", None, r"(?:بعض )?(?:ال)?متأنق", "رجل"),
    (r"\b(?:the|this|that|other) (?!fuck|hell|heck)(?:\w+ )?dude\b", None, r"@متأنق", r"\1رجل"),
    (r"\blittle dude\b", None, r"(?:أيها |يا )?(?:ال)?متأنق", "يا صاحبي"),
    (r"\bdude\b", None, r"(?:أيها |يا )?(?:ال)?متأنق", "يا صاح"),
    (r"^\W*why,? (?:yes\b|no[,.!]|thank|of course|hello|certainly|sure|indeed)", r"\?\s*$", r"لماذا،? (?=نعم|لا|شكر|أشكر|بالطبع|بالتأكيد|مرحب|في الواقع)", ""),
    (r"\bgross\b", r"\b(?:income|profit|sales|total|weight|domestic|margin|net|per|week|revenue)\b", r"(?:ال)?[إا]جمالي(?:ًا|اً|ا)?", "مقرف"),
    (r"\bmy bad\b", r"\bbad\b.*\bbad\b", r"(?:يا|بلدي|هذا|إنه|هذا أمر|إنها|إنه أمر) ?سي(?:ئ|ئة|ء|ئًا)|سيئة?ء? (?:بلدي|لي)|سيئتي", "خطئي"),
    (r"\bhere (?:it|he|she) comes\b", None, r"([وف]?)هنا (ي|ت)أتي", lambda m: m.group(1) + ("ها هي قادمة" if m.group(2) == "ت" else "ها هو قادم")),
    (r"\bhere you go\b", None, r"هنا تذهب(?:ين)?|ها أنت تذهب", "تفضل"),
    (r"\bhere we go\b", None, r"هنا نذهب", "ها نحن ذا"),
    (r"\bfor real\b", r"madrid", r"ل?ريال(?: مدريد)?", "حقًا"),
    (r"^\W*sweet[!.,]|[.!?…] \W*sweet!", r"like you|candy|sugar|taste|cake|chocolate|dessert", r"حلوة?(?=\s*[!.،,])", "رائع"),
    (r"\bscrew (?:you|him|her|them)\b", r"driver|bolt|\bup\b|\bscrew (?:it|this|that)\b", r"(?:ال)?(?:مسمار|برغي)(?: اللولبي)? (?:ل|أن)(ك|ه|ها|هم|ت)", lambda m: "تبًا ل" + m.group(1).replace("ت", "ك")),
    (r"\bscrew (?:it|that|this|you|him|her|them)\b", r"driver|bolt|\bup\b", r"(?:ال)?(?:مسمار|برغي)(?: اللولبي)?(?: (?:ذلك|هذا|هذه|عليه|لك|له|لها|لهم|أنت))?", "تبًا لهذا"),
    (r"\bhang(?:ing)? in there\b", None, r"(?:ال)?شنق(?: هناك| في هناك)?|معلقة? هناك", "اصمد"),
    (r"\bhang(?:ing)? (?:out|around)\b", r"hanged|noose|gallows|rope", r"(أن )?(?:ال)?شنق", lambda m: "أن نتسكع" if m.group(1) else "تسكع"),
    (r"\bhold still\b", r"still\b.*\bstill", r"(?:لا|ما) [يت]زال(?: (?:ثابت|ساكن|صامد)(?:ًا|اً|ا|ة)?)?", "لا تتحرك"),
    (r"^\W*so much for\b", None, r"(?:الكثير|كثير[اً]{1,2}) (?:من أجل |بالنسبة )?ل(ل?)(?=[ء-ي])", lambda m: "انتهى أمر " + ("ال" if m.group(1) else "")),
    (r"\bfreak(?:ing)? out\b", None, r"([يت])نقط", r"\1فزع"),
    (r"\bno\W+freaking\W+way\b", None, r"لا توجد طريقة [يت]نقط|لا[.!]* [يت]نقط[.!]* طريقة", "مستحيل"),
    (r"(?:'s|’s|'m|’m|'re|’re|\bso|\bis|\bam|\bare) freaking\b", None, r"(\S+) [يت]نقط", r"\1"),
    (r"\bfreaking\b", None, r"(?:إنها |إنه )?[يت]نقط", "لعين"),
    (r"\bbench\b", r"\b(?:coach|team|player|match|benched|substitut\w*|season)\b", r"([وف]?[بلك]?)مق(?:اعد|عد) البدلاء", lambda m: m.group(1) + "المقعد"),
    (r"\bfloor (?:record|meeting|\d+|boss|number)\b|\b\d+(?:st|nd|rd|th)? floor\b", None, r"([وف]?[بك]?)الكلمة", lambda m: m.group(1) + "الطابق"),
    (r"\bfloor\b", r"\b(?:words?|speak\w*|speech|microphone|debate)\b", r"([وف]?[بك]?)الكلمة|([وف]?)للكلمة", lambda m: (m.group(2) or "") + "للأرض" if m.group(1) is None else m.group(1) + "الأرض"),
    (r"(?:^|[.!?…—-] *)\W*(?:\w-)?fine\s*[,.!…—-]", r"\b(?:a|the|pay\w*|paid|little|big|parking) (?:\w+ )?fines?\b", r"(?:([وف]?ا?و?[غفو])-)?(?:ال)?غرامة", lambda m: "ح-حسنًا" if m.group(1) else "حسنًا"),
    (r"(?:'s|’s|\bis|\bare|\bbe|'m|’m|\bwas|\bjust|'re|’re) fine\b", r"\b(?:a|the|pay\w*|paid|little|big) fines?\b", r"(?:ال)?غرامة", "جيد"),
    (r"\b(?:having|have|got|had|some|enjoy\w*|appreciat\w* (?:the|your|her|his)|good|dull|decent|better|keep\w* (?:\w+ )?|for the|lov\w+ (?:the|your)|in (?:your|his|her|my)|of your|expecting) ?company\b",
     r"\b(?:job|business|boss|work\w*|office|ceo|employee\w*|client\w*|manager|building|hire\w*|own\w*|stocks?|invest\w*|contract)\b", r"([وف]?[بلك]?(?:ال)?|[وف]?لل)شركة", r"\1رفقة"),
    (r"\b(?:you're|you’re|you are) all mine\b", None, r"أنتم? كل (?:ال)?(?:ألغام|منجم|لغم)", "أنت لي وحدي"),
    (r"\ball mine\b", None, r"كل (?:ال)?(?:ألغام|منجم|لغم)", "كلها لي"),
    (r"(?:^|[.!?…] )\W*(?:all |fucking |she's |he's |you're |you are |is |be |it's )*mine\s*(?:[.,!…~{<]|$)|\b(?:is|are|be|be all|you're|she's|he's|it's|all|make \w+) mine\b",
     r"\b(?:a|an|the|this|that|old|gold|iron|salt|coal|abandoned|our|of|into|in) mine\b|\b(?:mines|miners?|mining|ores?|dig\w*|tunnels?|explo\w+|cave\w*|crystals?|dwar\w+)\b", r"(?:ال)?(?:ألغام|منجم|لغم)", "لي"),
    (r"(?<!a )(?<!the )(?<!this )(?<!that )\bmine\b", r"\b(?:a|an|the|this|that|old|gold|iron|salt|coal|abandoned|our|into|in) mine\b|\b(?:mines|miners?|mining|ores?|dig\w*|tunnels?|explo\w+|cave\w*|crystals?|dwar\w+|kobold\w*|minefield)\b|^mine \w+ly|\bmine(?:'s|’s)? (?:shaft|entrance|cart|wall)s?\b",
     r"(?:ال)?(?:ألغام|لغم)|منجم", "خاصتي"),
    (r"\b(?:first|our|second|dinner|blind|hot|big|dream|on a|it's a|it a) date\b|\ba date (?:with|tonight|night)\b", r"\b(?:birth|release|expir\w*|due|calendar|stamp\w*|by|sign\w*|deadline|save|print\w*|dated?s)\b", r"@تاريخ(?:ًا|اً|ا)?", r"\1موعد"),
    (r"\bpool\b", r"\b(?:talent|prize|gene|dna|phenomenon|motor|blood|events?|of)\b", r"@تجمع", r"\1مسبح"),
    (r"^\W*got it\s*[.,!]|^\W*got it\W*$", None, r"حصلت عليه(?:ا)?", "فهمت"),
    (r"^\W*come on\s*(?:[.,!…]|$)", r"\b(?:here|over|in|inside|closer|up)\b", r"تعال(?:ي|وا)?(?=\s*(?:[.,،!…]|$))", "هيا"),
    (r"^\W*hold on\s*(?:[.,!…]|$)", None, r"يتمسك|تمسك|عقد على", "انتظر"),
    (r"^\W*keep going\s*(?:[.,!…]|$)", None, r"يستمر(?: في التقدم)?", "استمر"),
    (r"\bthat(?:'s|’s| is) too bad\b", None, r"سيئ?ء?ة? (?:للغاية|جد[ًا]{1,2})", "مؤسف"),
    (r"(?<!not )(?<!be )(?<!that )\btoo bad\s*(?:[.,!…]|$)", r"\b(?:not|nothing|anything|feel\w*|looks?)\b|n't|’t", r"سيئ?ء?ة? (?:للغاية|جد[ًا]{1,2})", "للأسف"),
    (r"^\W*lead the way\b", None, r"قيادة الطريق", "تقدّم أمامي"),
    (r"^\W*shoot\s*!|\? shoot\s*!", None, r"تبادل ل?إ?طلاق النار", "تبًا"),
    (r"\b(?:the|photo|a|this|our|next|last|\w+) ?shoot\b", r"\b(?:gun\w*|enem\w+|arrow\w*|to shoot|bullet\w*)\b", r"تبادل ل?إ?طلاق النار", "جلسة التصوير"),
    (r"\b(?:fuck|piss|sod) off\b", None, r"(?:اللعنة|التبول|تبول|تبا) قبالة", "انقلع"),
    (r"\bnail(?:ed)? it\b", None, r"(?:انها |إنها )?مسمرة?|دققت المسمار فيه", "أتقنتها"),
    (r"\byou(?:'re|’re| are) welcome\b(?! to)", None, r"فنحن نرحب بك|يو مرحب[ًا]{1,2} بكم", "على الرحب والسعة"),
]
_SL_GAME = [
    (r"\borcs?\b", None, r"([وف]?[بلك]?)(?:شركة )?مصفاة نفط عمان", r"\1أورك"),
    (r"\borc(?:s|ish)?\b", r"\b(?:goblins?|imps?|sprites?|demons?|hobgoblins?|gremlins?|genies?|elf|elves|devils?)\b", r"@(?:عفاريت|عفريت(?:ًا|اً|ا)?)", r"\1أورك"),
    (r"\bdamage\b", None, r"@داماغي?", r"\1ضرر"),
    (r"\bpotions?\b", None, r"@بوتيون", r"\1جرعة"),
    (r"\bforg(?:e|ed|ing)\b", r"\b(?:documents?|signatures?|letters?|papers?|passports?|magazines?|money|notes?|ids?|identity|seal|fake)\b", r"@مزور(ة?)", r"\1مصنوع\2"),
    (r"\bforg(?:e|ing)\b", r"\b(?:documents?|signatures?|letters?|papers?|passports?|magazines?|money|notes?|ids?|identity|seal|fake)\b", r"@تزوير", r"\1صنع"),
    (r"\bpage\b", None, r"@باغي", r"\1صفحة"),
    (r"\b(?:de)?buffs\b", r"\bamateur|\b(?:history|movie|chess|film|music|car|art|fitness|war|sports?|wine) buffs?\b", r"@هواة", r"\1تعزيزات"),
    (r"\bbuff\b", r"\b(?:history|movie|chess|film|music|car|art|fitness|war|sports?|wine) buff\b|\b(?:orange|amateur\w*|muscular|guy|body|so buff)\b", r"@(?:هواة|برتقالي|مصقول)", r"\1تعزيز"),
    (r"^\W*tab\W*$", None, r"فاتورة غير مدفوعة|علامة (?:ال)?تبويب", "Tab"),
    (r"^\W*ctrl\W*$", None, r"السيطرة|كنترول", "Ctrl"),
    (r"^\W*([yxba])/(top|bottom|left|right) button\W*$", None, r"(?:زر )?[ء-ي]{1,3}/", ""),
    (r"^\W*right (?:trigger|shoulder|bumper|stick)\W*$", None, r"(الزناد|الكتف|المصد|العصا) الصحيحة?", r"\1 الأيمن"),
]
_SL_SEX = [
    (r"\b(?:be|being|such|you|a|little|fucking) (?:a |such a )?(?:fucking |little |big )?puss(?:y|ies)\s*(?:[.!?…]|$)", r"\b(?:my|your|her|this|that|the|wet|tight|own|eat\w*|lick\w*|fuck\w* (?:her|my|your)|in) (?:\w+ )?pussy\b", r"(?:ال)?بوسي?", "جبان"),
    (r"\bpuss(?:y|ies)\b", r"\b(?:boss\w*|kiss\w*)\b", r"([وف]?[بلك]?)(ال)?بوس(ي|ك|ها|ه|هن)?", lambda m: m.group(1) + ("الكس" if m.group(2) else "كس" + (m.group(3) or ""))),
    (r"\bcunts?\b", None, r"(?:أيها|أيتها) (?:ال)?عضو التناسلي النسوي", "أيتها العاهرة"),
    (r"\bcunts?\b", None, r"([وف]?[بلك]?)(ال)?عضو(ي|ك|ها|ه)? التناسلي النسوي(?: (?:الخاص ب|ل)(ي|ك|ها|ه)(?![ء-ي]))?", lambda m: m.group(1) + ("كس" + (m.group(3) or m.group(4)) if m.group(3) or m.group(4) else ("ال" if m.group(2) else "") + "كس")),
    (r"\bhorn(?:y|ier|iest)\b", None, r"@(?:قرني|متقرن)(ة|ًا|اً|ا|ين|ون)?", lambda m: m.group(1) + "هائج" + (m.group(2) or "")),
    (r"\bhorn(?:y|ier|iest)\b", r"\b(?:excit\w*|eager\w*|enthusias\w*|thrill\w*)\b", r"@متحمس(ة|ًا|اً|ا|ين|ون)?", lambda m: m.group(1) + "هائج" + (m.group(2) or "")),
    (r"\bharder\b", r"\bharder (?:to|than|for)\b|\b(?:work|try|stud|find|breath)\w* (?:\w+ )?harder\b|\b(?:breathing|life|finding)\b", r"(?:بشكل )?[أا]صعب و([أا]صعب|[أا]سرع)", lambda m: "أقوى و" + ("أسرع" if "سرع" in m.group(1) else "أقوى")),
    (r"\bharder\b(?=\W*(?:$|[.!~…,{<)*\"”-]|and|please))", r"\b(?:work|try|stud|make|making|makes|getting|gets|is|was|be)\w* (?:\w+ )?(?:\w+ )?harder\b|\b(?:difficult|life|exam|level|test|game|fight|battle|puzzle)\b", r"(بشكل )?[أا]صعب", lambda m: "بقوة أكبر" if m.group(1) else "أقوى"),
    (r"\b(?:fuck\w*|suck\w*|thrust\w*|push\w*|pound\w*|squeez\w*|grip\w*|spank\w*|press\w*|strok\w*|grind\w*|rid\w*|bit\w*|pull\w*|slam\w*|kiss\w*|rub\w*|me|it|her|him) (?:\w+ ){0,3}harder\b", r"\bharder (?:to|than|for)\b|\b(?:work|try|mak)\w* (?:\w+ )?harder\b|\b(?:made|makes?|times|will|sometimes|be)\b", r"(بشكل )?[أا]صعب", lambda m: "بقوة أكبر" if m.group(1) else "أقوى"),
    (r"\bblow ?jobs?\b", r"\b(?:tongue\w*|lick\w*)\b", r"(?:([وف]?[بك]?)ال|([وف]?ل)ل)?لسان|([وف]?)للسان", lambda m: (m.group(3) + "للمص" if m.group(3) is not None else (m.group(1) + "المص" if m.group(1) is not None else "مص"))),
    (r"\bhand ?jobs?\b", None, r"([وف]?[بلك]?)(?:ال)?(?:وظيفة|وظائف|عمل) (?:ال)?(?:يد(?:وية|وي)?|أيدي)", r"\1استمناء باليد"),
    (r"\bbutt ?-?plugs?\b", None, r"([وف]?[بلك]?)(?:ال)?(?:بعقب (?:ال)?(?:مكونات|قابس|مقابس)|(?:مكونات|قابس|مقابس) (?:ال)?(?:بعقب|مؤخرة))", r"\1سدادة المؤخرة"),
    (r"\bplugs?\b", r"\bplug(?:ged|s)? (?:\w+ )?in(?:to)?\b(?! (?:my|your|her|his) ass)|\b(?:unplug\w*|outlet|charg\w+|cables?|sockets?|electric\w*|ear ?plugs?|spark|power cord|wires?|drain|lamp|computer)\b",
     r"([وف]?[بلك]?)(?:(ال)?(?:قابس|مكونات)(ي|ك|ها|ه)?(?:ًا|اً|ا)?|(المقابس|مقابس))((?: (?:ال)?(?:كبير|ضخم|صغير|جديد|معدني|شرجي|سميك)(?:ًا|اً|ا)?)?)(?![ء-ي])", lambda m: _sl_plug(m)),
    (r"\bturned on\b", r"\b(?:it|voicing|mode|lights?|tv|phone|power|machine|collar|options?|settings?|screen|device|lamp|console|radio|alarm|engine|water|camera|music)\b(?:'s|’s| is| was| are| were| gets?| being)? (?:\w+ )?turned on\b|\bturned on (?:the|his|her|my|your|a) ",
     r"(?:([وف]?)([يت]?)تم )?تشغيل(ي|ك|ها|ه|نا|هم)", lambda m: (m.group(1) + ("تتم " if m.group(2) else "تمت ") if m.group(1) is not None else "") + "إثارت" + m.group(3)),
    (r"\bstroke (?:it|him)\b", None, r"(?:ال)?سكتة (?:ال)?دماغية(?: (?:عليه|له))?", "داعبه"),
    (r"\bstroke her\b(?! \w)", None, r"(?:ال)?سكتة (?:ال)?دماغية(?: (?:عليها|لها))?", "داعبها"),
    (r"\bstroke\W+(?:stroke|rub)\b|\brub\W+stroke\b|\*stroke\*", r"\b(?:heart|brain|doctor|hospital)\b", r"(?:ال)?سكتة (?:ال)?دماغية", "مداعبة"),
    (r"(?:\*|^|[.!?,…] *|\bnow |\bthen )\W*(?:stroke|rub)\b(?! \*|\*)", r"\b(?:heart|brain|doctor|hospital|heat|pens?|brush\w*|swim\w*|luck|genius|midnight|paint\w*|sword|die[ds]?)\b", r"(?:ال)?سكتة (?:ال)?دماغية(?! ?\*)", "داعب"),
    (r"\b(?:strok|rub)\w*\b", r"\b(?:heart|brain|doctor|hospital|heat|pens?|brush\w*|swim\w*|luck|genius|midnight|paint\w*|sword|die[ds]?|having a|have a|had a|suffer\w*)\b", r"([وف]?[بلك]?)(ال)?سكت(ة|ات) (?:ال)?دماغية", lambda m: m.group(1) + (m.group(2) or "") + ("مداعبات" if m.group(3) == "ات" else "مداعبة")),
    (r"\b(?:cock|dick)s?\b", r"\b(?:rooster|chickens?|hens?|farm|crow\w*|parents?|cockpit)\b", r"(ب?ال)?ديك(ي|ك|ها|ه)?", lambda m: (m.group(1) or "") + "قضيب" + (m.group(2) or "")),
    (r"\b(?:don't|don’t|not|stop) teas\w+ me\b", None, r"لا ندف(?: لي)?", "لا تغظني"),
    (r"\blet me tease you\b", None, r"أن ندف(?: ل(?:ك|كم))?", "أن أغيظك"),
    (r"\bsuch (?:a|an) (?:\w+ )?tease\b", None, r"(?:مثل )?(?:هذا |يا له من )?ندف", "تغيظني كثيرًا"),
    (r"\b(?:this|such a|what a) tease\b", None, r"(?:هذا |يا له من |مثل هذا )ندف", "يا لها من إغاظة"),
    (r"\bi\b[^.!?]* to tease\b", None, r"أن ندف", "أن أغيظ"),
    (r"\bteas(?:e|ing|er)\b", r"\b(?:snow|cotton|wool)\b", r"@ندف", r"\1إغاظة"),
    (r"\bass\b", r"\bso+ ass\b|\bass is (?:\w+ )?grass\b|\b(?:donkeys?|mules?|horses?)\b|\b(?:an|dumb|smart|jack|stupid|lazy|such an|silly|pompous|bad|kick|hard|weird|big|punk) ?-?ass\b(?! (?:is|was|cheek))", r"([وف]?[بلك]?)(ال)?حمار(ي|ك|ها|ه)?(?:ًا|اً|ا)?((?: ال(?:سمين|كبير|جميل|ضيق|مثالي|صغير|رائع|مستدير))?)",
     lambda m: m.group(1) + ("مؤخرت" + m.group(3) if m.group(3) else (m.group(2) or "") + "مؤخرة") + (m.group(4) + "ة" if m.group(4) else "")),
    (r"\b(?:to|gonna|going to|wanna|i'll|must|can|did|just|you|he|i) nut\b|\bnutt(?:ing|ed)\b", r"\b(?:eat\w*|food|tree|walnut|peanut|crack)\b", r"([وف]?[بلك]?)(?:ال)?جوز", r"\1القذف"),
    (r"\b(?:my|your|his|their|blue|heavy|full|tight|swollen|churning|empty|drain|suck|lick|kick\w*|cage and|dick and|cock and|(?:his|her|my|your|boy's) \w+) balls\b", r"\bballs of\b|dough|\b(?:snow|rice|meat|tennis|fire|basket|soccer|crystal|golf|pool|cannon|throw\w*|catch\w*|juggl\w*|dragon|pinball|cue)\b",
     r"([وف]?[بلك]?)(ال)?كرات(?:(?: الخاصة ب)?(ي|ك|ه|ها|هم))?(?! (?:قدم|ثلج|نار|تنس|سلة))", lambda m: m.group(1) + ("خصيتي" + (m.group(3) if m.group(3) != "ي" else "") if m.group(3) else (m.group(2) or "") + "خصيتين")),
    (r"\bjust the tip\b", None, r"@نصيحة", lambda m: "الطرف"),
    (r"\bjerk\w* off\b", None, r"قبالة النطر|رعشة قبالة(?: ل(?:ي|ك|ه|ها)(?![ء-ي]))?", "استمناء"),
]


def _sl_rows(rows):
    flag = re.I
    return [(re.compile(s, flag), re.compile(no, flag) if no else None, re.compile(_AR_IN + "(?:" + bad.replace("@", _SL_P, 1) + ")" + _AR_OUT), to) for s, no, bad, to in rows]


def _sl_ask(word, rest):
    """«ما هيك كان ذلك» ← «ماذا كان ذلك بحق الجحيم»."""
    if word == "ما" and not re.match(r" (?:هو|هي|هذ|الذي|التي)", rest):
        word, rest = ("ماذا", rest) if rest else ("ما", " هذا")
    return word + rest + " بحق الجحيم"


def _sl_plug(m):
    pre, al, own, many, adj = m.groups()
    adj = re.sub("[اً]+$", "", adj)
    if many:
        return pre + ("السدادات" if many.startswith("ال") else "سدادات") + (adj + "ة" if adj else "")
    return pre + ("سدادت" + own if own else (al or "") + "سدادة") + (adj + "ة" if adj else "")


# «You» بقيت «يو» (المترجم نقلها حروفاً) والفعل بعدها بصيغة الأمر أو الغائب: «يو اشرح» ← «تشرح»
_YOU_YO = re.compile(_AR_IN + r"يو(?: ((?:سوف |لا |لن |لم )?)([ء-ي]+))?" + _AR_OUT)
_YOU_PAST = {"قال": "قلت", "كان": "كنت", "رأى": "رأيت", "أخذ": "أخذت", "جاء": "جئت", "نام": "نمت", "عاد": "عدت", "فعل": "فعلت", "وجد": "وجدت", "نسي": "نسيت", "ترك": "تركت", "ذهب": "ذهبت", "ليس": "لست", "ليست": "لست",
             "أدر": "تدير", "قم": "تقوم", "كن": "تكون", "ضع": "تضع", "خذ": "تأخذ", "عد": "تعود", "قف": "تقف", "قل": "تقول", "تناول": "تتناول"}


def _you_fix(src, tr):
    if "يو" not in tr or not re.search(r"\byou\b", src, re.I) or re.search(r"\b(?:yo|yu|yoo|yew)\b", src, re.I):
        return tr

    def one(m):
        lead, w = m.group(1) or "", m.group(2)
        if not w or w == "أنت":
            return "أنت"
        if re.fullmatch(r"(?:ي|ت)?مكن(?:ه|ك)?", w):
            return lead + "يمكنك"
        if re.match(r"ل?قد$", w) or w == "ليس" and m.string.startswith(" من", m.end()):
            return lead + w
        if w in _YOU_PAST:
            return lead + _YOU_PAST[w]
        if re.fullmatch(r"س?ي[ء-ي]{3,}", w):
            return lead + w.replace("ي", "ت", 1)
        past = re.search(r"\byou (?:\w+ly |just |never )?(?:\w+ed|took|put|made|went|got|came|found|left|said|told|gave|sat|stood)\b", src, re.I)
        if re.fullmatch(r"[اأ][ء-ي]{2,}", w) and not re.fullmatch(r"(?:ال|ألا|أن|أي|أو|إ|أك|أف|أق|أح|أص)[ء-ي]*", w):
            return lead + (w + "ت" if past else "ت" + w[1:])
        return "أنت " + lead + w
    return _YOU_YO.sub(one, tr)


_SL_BAD = re.compile("ملكة جمال|يمين|مقدس|هيك|جحيم|جيز|رب[يّ]|لعنة|عزيز|متأنق|^.{0,6}لماذا|جمالي|سي[ئء]|هنا [تين]|ريال|حلو|مسمار|برغي|شنق|معلق|زال|الكثير|كثير|نقط|البدلاء|كلمة|غرامة|شركة|ألغام|منجم|لغم|تاريخ|تجمع|حصلت عليه|تعال|تمسك|عقد على|يستمر|قيادة الطريق|تبادل|قبالة|مسمر|المسمار|نرحب|مرحب"
                     "|مصفاة|عفاريت|عفريت|داماغ|بوتيون|مزور|تزوير|باغي|هواة|برتقالي|مصقول|فاتورة|تبويب|السيطرة|كنترول|/|الصحيح|بوس|نسوي|قرني|متقرن|متحمس|صعب|لسان|للسان|وظيف|عمل|قابس|مكونات|تشغيل|سكت|ديك|ندف|حمار|جوز|كرات|نصيحة")
_SL_RULES = []          # تُبنى أول مرة تلزم: كل صف بتعبيراته


def slang_fix(src, tr):
    """صفوف الجداول الثلاثة ثم «يو». الجنسي لا يُطبَّق على سطر فيه طفل أو قاصر."""
    tr = _you_fix(src, tr)
    if not _SL_BAD.search(tr):
        return tr
    if not _SL_RULES:
        _SL_RULES.extend([_sl_rows(_SL_TALK + _SL_GAME), _sl_rows(_SL_SEX)])
    young = _FUCK_YOUNG.search(src)
    for rows in _SL_RULES[:1] if young else _SL_RULES:
        for s, no, bad, to in rows:
            if bad.search(tr) and s.search(src) and not (no and no.search(src)):
                tr = bad.sub(to, tr)
    return tr
