# @arabizer-part indent=0
# ---------------- كلمات يقرؤها المترجم الآلي معنى آخر (HP «حصان»، 500 G «جرام»، Cum «نائب الرئيس»، my «بلدي») ----------------
# طلب المستخدم (2027-01-02). مصدران للإصلاح: ask_words وabbr_mask قبل الإرسال، وwords_fix لما رجع أو حُفظ خاطئاً. وwords_fix لا
# يمس إلا المقابل الخاطئ نفسه، وإن كان في الأصل ما يبرره (vice، horse، country) تركه.

# ---------- قبل الإرسال ----------
_CUM_RX = re.compile(r"(?<![\w'’\-])(?:c-)*(c+u+m+(?:m+ed|m*i+n+g*|s|m+y)?)(?![\w’\-]|'(?!s\b))(?! laude)", re.I)
# ما قبلها يدل على أنها اسم («your cum»، «of cum») لا فعل. «her cum» فعل بعد make/let/watch وحدها
_CUM_NOUN = re.compile(r"(?:\b(?:the|my|your|his|our|their|its|of|hot|warm|sticky|thick|fresh|more|some|any|much|this|that|with|in|into|"
                       r"swallow\w*|drink\w*|taste\w*|eat\w*|lick\w*|drip\w*|leak\w*|pump\w*|shoot\w*|spill\w*|full of)|"
                       r"(?<!make )(?<!made )(?<!makes )(?<!making )(?<!let )(?<!watch )(?<!see )(?<!feel )(?<!have )(?<!want )\bher)\s+$", re.I)
_CUM_NOT_NOUN = re.compile(r"\b(?:want|need|make|made|let|watch|see|feel|hear|have|help)\s+(?:my|your|his|our|their|the)\s+[\w'’]+\s+$", re.I)


def _cum_kind(text, m):
    """"n" اسم، "v" فعل، "ing"، "s"، "ed"."""
    w = m.group(1).lower()
    if re.search(r"m+i+n+g*$", w):
        return "ing"
    if w.endswith("ed"):
        return "ed"
    if w.endswith("s"):
        return "s"
    before = text[:m.start()]
    return "n" if w.endswith("y") or _CUM_NOUN.search(before) and not _CUM_NOT_NOUN.search(before) else "v"


_CUM_ASK = {"n": "semen", "v": "ejaculate", "ing": "ejaculating", "s": "ejaculates", "ed": "ejaculated"}


# brand ← «العلامة التجارية» في كل معانيها: جديد تماماً، ونوع من، ومعهود عنه
_BRAND_ASK = [(re.compile(p, re.I), to) for p, to in (
    (r"\bbrand[- ]new\b", "completely new"), (r"\b(?:very |so )?on[- ]brand\b(?! new)", "typical"),
    (r"\bbrand of (?=[a-z])", "kind of "),
    (r"\btrademark (?=(?:\w+ )?(?:grin|smile|smirk|laugh|look|wink|style|move|frown|scowl|glare|pose|attitude)\b)", "usual "))]


# اختصارات المحادثات، وتأتأة «Wh-»: المترجم يقرؤها أسماء مؤسسات أو يكتبها بحروفها
_CHAT_ASK = {"wtf": "what the fuck", "stfu": "shut the fuck up", "jk": "just kidding", "pls": "please", "plz": "please", "thx": "thanks", "idk": "I don't know", "tbh": "to be honest",
             "hmu": "text me", "nvm": "never mind", "rn": "right now", "bc": "because", "smh": "unbelievable", "whaddaya": "what do you", "whaddya": "what do you", "shaddup": "shut up",
             "lemme": "let me", "gimme": "give me", "dunno": "don't know"}
_CHAT_RX = re.compile(r"(?<![\w'’.\-/])(?:%s)(?![\w'’\-/]|\.\w)" % "|".join(_CHAT_ASK), re.I)
_WH_RX = re.compile(r"(?<![\w'’])(W|w)h-(?:[Ww]h-)*(?=[Ww]h)|(?<![\w'’])([Ww]h)(?=\s*(?:[-–—]|…|\.\.))")


def _chat_word(m):
    w = m.group(0)
    if w.lower() in ("rn", "bc", "jk") and (not w.islower() or re.search(r"\d ?$", m.string[:m.start()])):
        return w  # 44 BC، ولقب الممرضة RN
    full = _CHAT_ASK[w.lower()]
    return full[0].upper() + full[1:] if w[0].isupper() else full


# كلمة ممدودة الصوت («Sounds laaame» ← «يبدو لاااام»): تُرسل بكتابتها العادية. الصيحات (Waaah) والأصوات تبقى كما هي
_STRETCH = re.compile(r"(?<![\w⟦\[{<\\/'’-])(?=[A-Za-z]{4})[A-Za-z]*([A-Za-z])\1\1[A-Za-z]*(?![\w⟧\]}>/-])", re.I)
_STRETCH_TWO = frozenset("""good look cool food fool soon too noon room mood tooth see free need feel feeling sleep sweet three seen been week keep deep green meet
street freeze agree hell tell well all small kill will still pull full call ball fall miss kiss boss off stuff speed heel week boo moon school book cook
took foot blood door poor really happy pretty little better hello goodness sorry funny silly""".split())
_STRETCH_ONE = frozenset("""lame guy guys man men dude so way ways yes yep yup please and but up go going move moving save me my mine you your hey hi bye sure nice
fine time love hate cute boring bored super huge big bad sad mad glad real hot cold run stop wait help now how wow hard fast slow late long
alone home here there where why what who when ready done dead mean gross damn stupid fun run dumb tired hungry sleepy beautiful amazing crazy
delicious tasty awesome perfect gone over open come on coming welcome yay very much many always never ever hungry right wrong think like
is it he she we they this that these those a the not for more day night mom dad bro sis brother sister baby honey dear
can sir found are hurt hurts scared silence wake awake again evil fault do pissed professor""".split())


def _stretch_word(m):
    w = m.group(0)
    one, two = (re.sub(r"([A-Za-z])\1{2,}", to, w, flags=re.I) for to in (r"\1", r"\1\1"))
    if two.lower() in _STRETCH_TWO:
        return two
    if one.lower() in _STRETCH_ONE or one.lower() in _STRETCH_TWO:
        return one
    # اسم يُنادى به: «Kaitooo!»
    name = w[0].isupper() and w[1:].islower() and len(one) >= 3 and re.search("[aeiou]", one.lower()[1:]) and not is_sound(w) \
        and not re.match(r"[GHRUAB]r|[UWAO]w?a|Eek", one) and not re.search("[hwr]$", one)
    return one if name else w


def unstretch(text):
    """«Sounds laaame» ← «Sounds lame»، و«Kaitooo!» ← «Kaito!»."""
    return _STRETCH.sub(_stretch_word, text) if re.search(r"([A-Za-z])\1\1", text, re.I) else text


def ask_words(masked):
    """النص كما يُرسل للمترجم الآلي: كلمة يخطئ في قراءتها يحل محلها مرادف يقرؤه صحيحاً."""
    masked = unstretch(masked)
    def rep(m):
        w = _CUM_ASK[_cum_kind(masked, m)]
        return w.capitalize() if m.group(1)[:1].isupper() else w
    if re.search("brand|trademark", masked, re.I):
        for rx, to in _BRAND_ASK:
            masked = rx.sub(lambda m, to=to: to.capitalize() if m.group(0)[:1].isupper() else to, masked)
        if _BRAND_BURN.search(masked) and not _BRAND_SHOP.search(masked):
            masked = re.sub(r"\b(b)rand(ed|ing|s)?\b", lambda m: ("M" if m.group(1) == "B" else "m") + "ark" + (m.group(2) or ""), masked, flags=re.I)
    masked = _WH_RX.sub(lambda m: m.group(2) + "at" if m.group(2) else "", _CHAT_RX.sub(_chat_word, masked))
    return _CUM_RX.sub(rep, masked) if re.search("c+u+m", masked, re.I) else masked


_GIL_AR = "غيل"  # عملة Final Fantasy: «جيل» تُقرأ generation
# G عملةً بعد رقم أو متغير («500 G»، «[gold] G»)، وgil بحروف صغيرة، وhp وmp: تُحفظ رموزاً محمية فلا يقرؤها المترجم
_ABBR_MASK = re.compile(r"(?<=\d )G(?![\w'’\-])|(?<=⟧ )G(?=\s*(?:$|[).,!?]))|(?<![\w'’\-])(?:gil|hp|mp)(?![\w'’\-])|(?<=\d )(?:Gil|GIL)(?!\w)")


def abbr_mask(masked, toks, names=()):
    def rep(m):
        w = m.group(0)
        if w.lower() in names:
            return w
        toks.append(_GIL_AR if w.lower() == "gil" else w.upper())
        return "⟦%d⟧" % (len(toks) - 1)
    return _ABBR_MASK.sub(rep, masked)


# ---------- ما رجع أو حُفظ خاطئاً ----------
_AR_L = "ء-ي\u064B-\u0652\u0670"
# المختصر في الأصل | ما يبرر ترجمته في الأصل | ما كتبه المترجم مكانه | الصحيح
_ABBR_FIX = [(re.compile(s), re.compile(no, re.I) if no else None, re.compile(r"(?<![%s])([وفبلك]?)(?:%s)(?![%s])" % (_AR_L, bad, _AR_L)), good)
             for s, no, bad, good in (
    (r"(?<![A-Za-z])(?:HP|hp|Hp)(?![A-Za-z])", r"\b(?:horse|mare|pon(?:y|ies)|steed|stallion|mount|knight|engine|car|truck)", r"(?:ال)?حصان(?:ًا|اً|ا)?|[إا]تش بي", "HP"),
    (r"(?<![A-Za-z])(?:MP|mp|Mp)(?![A-Za-z])", r"\b(?:parliament|minister|deput|vice|politic|senat|military|police|member of|elect)",
     r"(?:ال)?نائب(?! الرئيس)|(?:ال)?نوابه?ا?|ميجابكسل|م\.ب|[إا]م بي|يوينيكوكو ميينيكو", "MP"),
    (r"(?<![A-Za-z])SP(?![A-Za-z])", "", r"ليرة سورية|[إا]س بي", "SP"),
    (r"(?<![A-Za-z])NPCs?(?![A-Za-z])", r"\b(?:china|chinese|congress)", r"المجلس الوطني لنواب الشعب(?: الصيني)?", "NPC"),
    (r"(?<![A-Za-z])CGs?(?![A-Za-z])", "", r"الفريق الاستشاري", "CG"),
    (r"(?<![\w'’])Mio(?!\w)", r"\d ?mio|million|euro|eur\b|usd|dollar", r"(?:ال)?مليون", "ميو"),  # اسم ياباني شائع، والألمانية تختصر به المليون
    (r"(?<![\w'’])mc(?![\w'’])", "", r"(?:ال)?مولودية", "MC"), (r"(?<![\w'’])TT(?![\w'’])", r"\b(?:trinidad|tobago)", r"ترينيداد وتوباغو", "TT"),
    (r"(?<![\w'’])(?:wtf|WTF|Wtf)(?![\w'’])", r"\.(?:otf|ttf)", r"وتف", "ما هذا بحق الجحيم"), (r"(?i)(?<![\w'’])stfu(?![\w'’])", "", "ستفو", "اخرس"),
    (r"(?<![\w'’])(?<!\d )bc(?![\w'’])", r"\d ?bc\b|century", r"قبل الميلاد", "لأن"), (r"(?i)(?<![\w'’])fyp(?![\w'’])", r"five|year", r"(?:ال)?خطة الخمسية", "FYP"),
    (r"(?<![\w'’])B\.?S\.?(?![\w'’])", r"degree|bachelor|universit|college|diploma|major|B\.?S\.? in\b", r"(?:شهادة |درجة )?(?:ال)?بكالوريوس(?: الخاصة بك)?", "هراء"),
    (r"(?i)\bwho\b", r"health|w\.h\.o", r"منظمة الصحة العالمية", "من"), (r"\bBachelor\b", r"degree|universit|college|science|arts|diploma", r"(?:ال)?بكالوريوس", "العزوبية"),
    (r"\bMaster\b", r"degree|universit|college|thesis|diploma|bachelor|ph\.?d|competitive", r"(?<!تعرف على )الماجستير", "السيد"),
    (r"(?<![\w'’\-])gil(?![\w'’\-])|\d (?:Gil|GIL)\b", r"\bgeneration", r"(?:ال)?جيل", _GIL_AR),
)]
_G_SRC, _G_NOT = re.compile(r"(?:\d ?|[\]}] )G(?![\w'’\-])"), re.compile(r"\b(?:gram|kg|weigh|flour|sugar|powder)", re.I)
_G_BAD = re.compile(r"(?<=[\d\]}])(\s*)(?:[جغ]رام(?:ًا|اً|ا)?|[زجغ])(?![%s])" % _AR_L)

_VP_BAD = re.compile(r"(?<![%s])([وفبلك]?)(?:ال)?نائب الرئيس(?![%s])" % (_AR_L, _AR_L))
_VP_OK = re.compile(r"vice|vize|\bvp\b|v\.p\.|deputy|president|вице|замести|副|부", re.I)
_COMING_BAD = re.compile(r"(?<![%s])([وفبلك]?)كومينغ[جغ]*(?![%s])" % (_AR_L, _AR_L))
_DEP_BAD = re.compile(r"(?<![%s])([وفبلك]?)(?:ال)?نائب(?: الرئيس)?(?![%s])" % (_AR_L, _AR_L))  # «املأني بالنائب»
_V, _N = "\x01", "\x02"  # مكان الفعل، ومكان الاسم
_NOUN_SURE = re.compile(r"(?:وجود|طعم|رائحة|ابتلاع|ابتلعت|تذوق|لعق|ضخ|خذ|[وف]?يقطر|[وف]?يتدفق|[وف]?يتسرب|[وف]?اندفع)\s+$")
_NOUN_BEFORE = re.compile(r"(?:^|\s)(?:من|مع|بعض|كل|تفريغ|أكل)\s+$")
_NOUN_AFTER = re.compile(r"\s+(?:الخاصة?|الساخنة?|الدافئة?|يقطر|يتدفق|يتسرب|تقطر|لملء)(?![%s])" % _AR_L)
_SUFFIX_VERB = {"ني": "أقذف", "ك": "تقذف", "ها": "تقذف", "ه": "يقذف", "هم": "يقذفون", "نا": "نقذف"}
_I, _YOU = r"(?:[أا]نا )", r"(?:[أا]نت )"
_V_RULES = [(re.compile(p), r) for p, r in (
    (r"%sذاهبة? (?:إلى |ل)%s" % (_YOU, _V), "ستقذف"),
    (r"%s?ذاهبة? (?:إلى |ل)%s" % (_I, _V), "سأقذف"),
    (r"([%s]*جعل[%s]*?)(ني|نا|هم|ها|ه|ك) (?:أن )?%s" % (_AR_L, _AR_L, _V), lambda m: "%s%s %s" % (m.group(1), m.group(2), _SUFFIX_VERB[m.group(2)])),
    (r"(أريد|تريد|يريد|نريد|أراد|أحتاج)(ني|نا|هم|ها|ه|ك) أن %s" % _V, lambda m: "%s%s أن %s" % (m.group(1), m.group(2), _SUFFIX_VERB[m.group(2)])),
    (r"(مني|لي) أن %s" % _V, r"\1 أن أقذف"), (r"(منك|لك) أن %s" % _V, r"\1 أن تقذف"),
    (r"(أنك|أنكِ) %s" % _V, r"\1 تقذف"), (r"(أنني|أني|إنني) %s" % _V, r"\1 أقذف"), (r"(أراك|رأيتك) %s" % _V, r"\1 تقذف"),
    (r"سوف %s" % _V, "سوف أقذف"), (r"ستعمل %s" % _V, "سأقذف"), (r"(?<![%s])كنت %s" % (_AR_L, _V), "كنت أقذف"),
    (r"(?<![%s])هل %s" % (_AR_L, _V), "هل تقذف"), (r"([أا]نا(?: على وشك أن| فقط| سوف)?) %s" % _V, r"\1 أقذف"), (r"([أا]نتِ?) %s" % _V, r"\1 تقذف"),
    (r"(?<![%s])هو %s" % (_AR_L, _V), "هو يقذف"), (r"(?<![%s])هي %s" % (_AR_L, _V), "هي تقذف"), (r"(دعونا|دعنا) %s" % _V, r"\1 نقذف"),
    (r"(?<![%s])لا %s" % (_AR_L, _V), "لا تقذف"), (r"(?<![%s])بأن %s" % (_AR_L, _V), "بالقذف"), (r"(?<![%s])أن %s" % (_AR_L, _V), "القذف"),
    (r"((?:^|[.!؟?،…\"«»~*}\])]|فضلك|هيا|ثم|الآن|فقط|نعم|عزيزتي|عزيزي)\s*)%s(?=\s+(?:في|على|داخل|بداخل|بالنسبة|مع|من أجل|لأجل|لي|بقدر|بالخارج))" % _V, r"\1اقذف"),
    (r"(?:إلى |ل)%s" % _V, "للقذف"), (r"ب%s" % _V, "بالقذف"), (r"([وفك]?)%s" % _V, r"\1القذف"),
    (r"اقذف بالنسبة (?:لي|إلي)(?![%s])" % _AR_L, "اقذف من أجلي"),
    (r"ل%s" % _N, "للمني"), (r"([وفبك]?)%s" % _N, r"\1المني"))]


_CUM_LEFT = re.compile(r"(?<![\w'’\-])((?:[cCجسك]-)*)(c+u+m+(?:i+n+g+|s)?)(?![\w'’\-])(?! laude)", re.I)
_CUM_SHE = re.compile(r"(?:^|\s)(?:هي|[إاأ]نها|الأم|أمك|أمي|والدتك|الفتاة)\s+$")


def _cum_left(src, tr):
    """الكلمة التي تركها المترجم بحروفها («C-Cum؟!»، «هي cums») ← العربية، والتأتأة معها."""
    masked, toks = protect(tr)
    kinds = [_cum_kind(src, m) for m in _CUM_RX.finditer(src)]
    she = re.search(r"\b(?:she|her|mom|mommy|girl)\b", src, re.I) and not re.search(r"\b(?:he|his|him)\b", src, re.I)

    def rep(m):
        w, before = m.group(2).lower(), masked[:m.start()]
        if not (m.group(2)[1:].islower() or m.group(2).isupper()):
            return m.group(0)  # CuM: اسم
        if w.endswith("s"):
            to = "تقذف" if she or _CUM_SHE.search(before) else "يقذف"
        elif re.search(r"(?:^|\s)(?:عن|من|على وشك)\s+$", before):
            to = "القذف"
        elif re.search(r"(?:^|\s)كس\S*\s+$", before):
            to = "يقذف"
        elif not w.endswith("g") and len(set(kinds)) == 1 and kinds[0] == "n":
            to = "المني"
        elif re.search(r"(?:^|\s)أريد\s+$", before):
            to = "أن أقذف"
        else:
            to = "أقذف"
        return (to[0] + "-") * m.group(1).count("-") + to
    out = re.sub(r"سأفعل (?=أقذف)", "سوف ", _CUM_LEFT.sub(rep, masked))
    return _sound_back(re.sub(r"(?<=[تي]قذف) في (?=(?:جميع|كل) )|(?<=[تي]قذف) في (?=(?:على|داخل|في|من) )", " ", out), toks)


def _cum_fix(src, tr):
    if _CUM_LEFT.search(tr) and re.search("[ء-ي]", tr):
        tr = _cum_left(src, tr)
    dep = _DEP_BAD if _CUM_RX.search(src) and not re.search(r"(?<![A-Za-z])mp(?![A-Za-z])", src, re.I) else _VP_BAD
    vp = not _VP_OK.search(src) and dep.search(tr)
    ing = re.search(r"c+u+m+i+n", src, re.I) and _COMING_BAD.search(tr)
    if not vp and not ing:
        return tr
    kinds = ["n" if _cum_kind(src, m) == "n" else "v" for m in _CUM_RX.finditer(src)]
    rx = re.compile("|".join(x.pattern for x, on in ((dep, vp), (_COMING_BAD, ing)) if on))
    hits = list(rx.finditer(tr))
    out, last = [], 0
    for i, m in enumerate(hits):
        pre = next((g for g in m.groups() if g is not None), "")
        before, after = tr[:m.start()], tr[m.end():]
        if len(kinds) == len(hits):
            noun = kinds[i] == "n"
        else:
            noun = bool(_NOUN_BEFORE.search(before) or pre == "ب")
        noun = noun or bool(_NOUN_AFTER.match(after) or _NOUN_SURE.search(before))
        out += [tr[last:m.start()], pre, _N if noun else _V]
        last = m.end()
    tr = "".join(out) + tr[last:]
    tr = tr.replace("لم " + _V, "لم أقذف" if re.search(r"\bI\b", src) else "لم يقذف")
    for r, to in _V_RULES:
        tr = r.sub(to, tr)
    return tr


_MY_OK = re.compile(r"\b(?:countr(?:y|ies)|towns?|nation|homelands?|motherland|hometown|villages?|local|municipal|patria|pays|pa[ií]s|land)\b|стран|родин|деревн|город|国|故郷", re.I)
_MY_STOP = frozenset("على في من عن مع هو هي يا إلى الى هذا هذه ذلك أين ما يكون كان أن إن انه إنه انها إنها لأن مثل مجرد كثيرا لي نعم هل لا أو ثم كل بالكاد للمس بلدي".split())
_MY_PREP = frozenset("على في من عن مع إلى الى هذا هذه هو هي مثل كل للمس".split())
_MY_RX = re.compile(r"(?<![%s\w])([%s]{2,}) بلدي(?![%s])(?:( )([%s]{3,}))?" % ((_AR_L,) * 4))


def _with_my(w):
    """«حفرة» ← «حفرتي»، و«الثدي» ← «ثديي»."""
    w = w[2:] if w.startswith("ال") and len(w) > 4 else w
    if w.endswith("ة"):
        return w[:-1] + "تي"
    if w.endswith("ى"):
        return w[:-1] + "اي"
    if w.endswith("اء"):
        return w[:-1] + "ئي"
    if w.endswith("ين") and len(w) > 5:
        return w[:-1]
    return w + "ي"


def _my_fix(src, tr):
    """«حفرة بلدي» ← «حفرتي» (my hole)، و«يا بلدي» ← «يا إلهي» (oh my). ما لا يُعرف صاحبه يبقى كما هو."""
    if "بلدي" not in tr or _MY_OK.search(src):
        return tr
    tr = re.sub(r"(?<![%s])(?:يا )?بلدي سيئة(?![%s])" % (_AR_L, _AR_L), "خطئي", tr) if re.search(r"\bmy bad\b", src, re.I) else tr
    tr = re.sub(r"(?<![%s])يا بلدي(?=\s*(?:$|[^%s\s]))" % (_AR_L, _AR_L), "يا إلهي", tr)

    if re.search(r"\bmy,? my\b", src, re.I):
        tr = re.sub(r"(?<![%s])بلدي(?:[،,]? بلدي)+(?![%s])" % (_AR_L, _AR_L), "يا إلهي", tr)
    tr = re.sub(r"((?:^|[.!؟…،])\s*)بلدي (ال[%s]{3,})" % _AR_L, lambda m: m.group(1) + _with_my(m.group(2)), tr)  # «بلدي البطيخ» ← «بطيخي»

    def rep(m):
        w, gap, nxt = m.group(1), m.group(2) or "", m.group(3) or ""
        if w in _MY_STOP or len(w) > 4 and w.endswith("ت") and not w.endswith("ات"):  # «أحضرت بلدي»: فعل لا مملوك
            return "%s %s" % (w, _with_my(nxt)) if w in _MY_PREP and nxt.startswith("ال") else m.group(0)
        return _with_my(w) + gap + nxt
    return _MY_RX.sub(rep, tr)


_AR_IN, _AR_OUT = r"(?<![%s])" % _AR_L, r"(?![%s])" % _AR_L
_NEW_SRC = re.compile(r"\bbrand[- ]?new|flambant neuf|(?:совсем|совершенно|абсолютно) нов|новеньк", re.I)
_BRAND_BURN = re.compile(  # brand وسم على الجسد أو لعنة، لا اسم شركة: الدليل كلمة أخرى في السطر
    r"\bbrand(?:ed|ing|s)? (?:up)?on (?:her|his|my|your|their|its|our|me|him|them|us|you|the (?:body|soul|neck|hand|chest|womb|forehead|back|arm))\b"
    r"|\b(?:because|power|effects?|strength|curse|pain) of (?:the|her|his|my|your|this|that) brand\b|\b(?:lust|sin|blood|soul|holy|dark|hero'?s?) brand\b"
    r"|\b(?:plac|put|left|leav|bear|bore|carr|seal|engrav|carv|etch|inflict|remov|eras)\w* (?:\S+ ){0,3}brands?\b"
    r"|\bbrand(?:ed|ing|s)?\b(?=.*\b(?:%s))|\b(?:%s).*\bbrand|\bmarque\b|[烙刻]印|клейм" % ((
        r"(?:iron|burn|skin|flesh|slave|mark|curse|demon|devil|magic|spell|sigil|goddess|beast|monster|ritual|witch|torture|whip|horror|cattle)\w*",) * 2), re.I | re.S)
_BRAND_SHOP = re.compile(r"\b(?:de marque|grande marque|marque (?:de|d.)|logo|trademark|company|product|shop|buy|(?:only|other|one|same|new|best) brand|[a-z]+-brand|perfume|make-?up|cosmetic|soap|lube|lotion|cream|brands)", re.I)
_TM = r"(?:ال)?علامة (?:ال)?تجارية"


def _brand_fix(src, tr):
    """«العلامة التجارية الجديدة» ← «جديدة تماماً» (brand new)، و«افحص العلامة التجارية» ← «افحص العلامة» (marque). غيرهما يبقى."""
    if _NEW_SRC.search(src):
        tr = re.sub(r"(ال[%s]+ )(?:ذات )?%s (?:ال)?جديدة%s" % (_AR_L, _TM, _AR_OUT), r"\1الجديدة تماماً", tr)
        return re.sub(r"%s(?:ذات )?%s (?:ال)?جديدة%s" % (_AR_IN, _TM, _AR_OUT), "جديدة تماماً", tr)
    if re.search(r"\bon[- ]brand\b", src, re.I):
        return re.sub(r"(جدا )?على (?:ال)?علامة (?:ال)?تجارية" + _AR_OUT, lambda m: "معتاد" + (" جداً" if m.group(1) else ""), tr)
    if re.fullmatch(r"\W*branded\W*", src, re.I):
        return re.sub(r"(?:ذات |ذو )?" + _TM + _AR_OUT, "موسوم", tr)
    if _BRAND_BURN.search(src) and not _BRAND_SHOP.search(src):
        return re.sub(r"(علامة) (?:ال)?تجارية" + _AR_OUT, r"\1", tr)
    return tr


# عضو الجسم واسم الحيوان كلمة واحدة في الإنجليزية: cock «ديك»، وpussy «هرة»، وass «حمار»
_COCK_SRC, _COCK_OK = re.compile(r"\b(?:cock|dick)s?\b|\bчлен|\bху[йяею]\b", re.I), re.compile(r"rooster|chicken|turkey|\bhens?\b|farm|cockatrice|crow|\bcocks? (?:his|her|my|the|your|their|an?) (?:head|gun|eye|brow|hammer)|пету[хш]", re.I)
_CAT_SRC, _CAT_OK = re.compile(r"\bpuss(?:y|ies)\b|киск", re.I), re.compile(r"\b(?:cats?|kitt\w+|pussy ?cats?)\b|кош|кот", re.I)
_ASS_SRC, _ASS_OK = re.compile(r"\bass(?:es)?\b|задниц|жоп", re.I), re.compile(r"donkey|jackass|mule|\b(?:dumb|smart|bad|an|you|such an|lazy|wise)[- ]?ass|ос[её]л", re.I)
_HONEY_SRC, _HONEY_OK = re.compile(r"\bhoney\b", re.I), re.compile(r"\bbees?\b|hive|\bjar|sweet|mead|taste|honeymoon|milk|syrup|\b(?:of|with|some|the|and) honey\b|honey ?(?:comb|pot)", re.I)
_COCK_BAD = re.compile(_AR_IN + r"([وف]?[بك]?(?:ال)?|[وف]?لل)(ديك|ديوك)(ي|ك|ه|ها|هم)?" + _AR_OUT)
_CAT_BAD = re.compile(_AR_IN + r"([وف]?[بك]?ال|[وف]?لل)هرة" + _AR_OUT)
_ASS_BAD = re.compile(_AR_IN + r"(?:([وفبل]?)(هذا|ذلك) )?([وفبك]?ال|لل)حمار" + _AR_OUT + r"((?: ال(?!ي|ذي)[%s]+){0,2})" % _AR_L)
_HONEY_BAD = re.compile(r"((?:^|[.!؟?،…~*\"«}>⟧\])(\-])\s*)و?(?:ال)?عسل(?=\s*(?:$|[.!؟?،…~*\"»{<⟦\[)(\-]))")


def _body_fix(src, tr):
    if _COCK_SRC.search(src) and not _COCK_OK.search(src):
        tr = _COCK_BAD.sub(lambda m: m.group(1) + ("قضبان" if m.group(2) == "ديوك" else "قضيب") + (m.group(3) or ""), tr)
    if _CAT_SRC.search(src) and not _CAT_OK.search(src):
        tr = _CAT_BAD.sub(r"\1كس", tr)
    if _ASS_SRC.search(src) and not _ASS_OK.search(src) and not re.search("(?:أنت|يا) (?:ال)?حمار", tr):
        def rep(m):
            adj = re.sub(r"(ال[%s]+?)ة?(?= |$)" % _AR_L, r"\1ة", m.group(4))
            return (m.group(1) or "") + ({"هذا": "هذه ", "ذلك": "تلك "}.get(m.group(2), "")) + m.group(3) + "مؤخرة" + adj
        tr = _ASS_BAD.sub(rep, tr)
    if _HONEY_SRC.search(src) and not _HONEY_OK.search(src):
        tr = _HONEY_BAD.sub(r"\1عزيزي", tr)
    return tr


_WORDS_BAD = re.compile("مليون|الدهون|دهني|تحميل بلدي|تحميلي|حمل[يك]|سخيف|جنس|ضاجع|اللعنة|موظر|[cC]+[uU]+[mM]|حفل|حزب|مشاغب|شقي|مولودية|ترينيداد|وتف|ستفو|الميلاد|الخمسية|بكالوريوس|الصحة العالمية|الماجستير|تجارية|القادم|التالي|المقبل|بعد ذلك|دي[كو]|هرة|حمار|عسل|حصان|تش بي|نائب|نواب|ميجابكسل|م\\.ب|م بي|ميينيكو|ليرة|س بي|الاستشاري|جيل|[جغ]رام|[\\d\\]}]\\s*[زجغ](?![ء-ي])|كومينغ|بلدي")


# عدّاد الخبرة في القوائم: «Next 50» و«50 Next» ليست «50 القادمة». العدد رقم أو متغير لعبة
# أو متغير لعبة (‎\cself[92]‎ وَ ‎\V[5]‎ وَ ‎{0}‎، وَ ‎[exp]‎ بعد الكلمة وحدها)، ورموز اللون والخط قبلهما وبعدهما تبقى مكانها
_NEXT_NUM = r"\d[\d.,]*|\\(?:c?self|[vsucn]db|sys|v)\[[\w:]+\]|\{\d*\}"
_NEXT_CODE = r"((?:\\(?!(?:c?self|[vsucn]db|sys|v)\[)[a-z]+\[\w*\]|<[^<>]+>|\{[a-z/][^{}]*\}|\s)*)"
_NEXT_RX = re.compile(_NEXT_CODE + r"(?:(%s)\s*(?:exp )?(?:to )?(?:the )?next( level| lv\.?)?|(?:exp )?(?:to )?(?:the )?next( level| lv\.?)?\s*:?\s*(%s|\[\w+\]|\{\w+\}))" % (_NEXT_NUM, _NEXT_NUM) + _NEXT_CODE, re.I)


def next_count(src):
    """«التالي: 50» لعدّاد «Next 50» وحده في السطر، وإلا None."""
    m = _NEXT_RX.fullmatch(src) if len(src) < 120 and "next" in src.lower() else None
    return m and "%s%s: %s%s" % (m.group(1), "للمستوى التالي" if m.group(3) or m.group(4) else "التالي", m.group(2) or m.group(5), m.group(6))


# كلمة أمر وحدها بين علامتين («Sit.»، «Come, now»): المترجم يقرؤها «يجلس» و«يأتي»
_ORDERS = dict(x.split("=") for x in (
    "sit=اجلس|go=اذهب|relax=استرخِ|look=انظر|come=تعال|listen=اسمع|stay=ابقَ|leave=غادر|talk=تكلم|speak=تكلم|watch=شاهد|run=اركض|promise=وعد|move=تحرك|"
    "understand=مفهوم|sleep=نم|enjoy=استمتع|die=مت|hold=تمسك|breathe=تنفس|pick=اختر|proceed=متابعة|clean=نظف|enter=ادخل|eat=كُل|continue=متابعة|apologize=اعتذر|"
    "think=فكر|practice=تدرب|open=افتح|close=إغلاق|hide=اختبئ|fight=قاتل|trust=ثق بي|strip=تعرَّ|release=أطلق|pull=اسحب|pay=ادفع|laugh=اضحك|inhale=استنشق|give=أعطِ|"
    "escape=اهرب|take=خذ|strike=اضرب|start=ابدأ|begin=ابدأ|spit=ابصق|rise=انهض|read=اقرأ|join=انضم|explain=اشرح|check=تحقق|buy=اشترِ|enough=كفى|worship=اعبد|rub=افرك|"
    "walk=امشِ|remember=تذكر|smile=ابتسم|rest=استرح|follow=اتبعني|kneel=اركع|obey=أطع|drink=اشرب|wait=انتظر|stop=توقف|push=ادفع|jump=اقفز|sing=غنِّ|dance=ارقص|see=انظر|help=ساعدني").split("|"))
_ORDER_SEG = re.compile(r"[^.!?…,;:~؟،؛。\n]+")
_ORDER_SRC = re.compile(r"(?:^|[.!?…,;:~\n\"“(*])\W*(?:%s)\W*(?:$|[.!?…,;:~\n])" % "|".join(_ORDERS), re.I)
_ORDER_BAD = re.compile(r"(\W*)ي[ء-ي]{2,}(\W*)")
_ORDER_EDGE = " \t\"'“”‘’«»()*-—"
# تأتأة: «W-What» ← «ث-ماذا»، و«Y-You» ← «ص-أنت». الحرف يتبع الكلمة العربية بعده
_STAMMER = re.compile(r"(?<![^\W_])([^\W\d_]{1,2})[-–—] ?\1", re.I)
_STAMMER_AR = re.compile(r"(?<![\w\-])((?:(?:[ء-ي]|[A-Za-z]{1,2}|تي|سي|جي|دي|بي|كي|[إا][فسلمن])- ?)+)(?=([ء-ي])[ء-ي])(?!شيرت)")
_ALEF = str.maketrans("أإآ", "ااا")
_HELMETS = re.compile(r"(?:ال)?ذوي الخوذات البيضاء(?:([-–—]) ?(?=([ء-ي])))?")


def _order_fix(src, tr):
    a = [(m.group(0).strip(_ORDER_EDGE).lower(), m.end()) for m in _ORDER_SEG.finditer(src) if m.group(0).strip(_ORDER_EDGE)]
    b = [m for m in _ORDER_SEG.finditer(tr) if m.group(0).strip(_ORDER_EDGE)]
    n = len(a) if len(a) == len(b) else min(1, len(a), len(b))
    for (w, end), m in reversed(list(zip(a[:n], b[:n]))):
        bad = w in _ORDERS and _ORDER_BAD.fullmatch(m.group(0))
        if bad:
            ar = "أرأيت" if w == "see" and src[end:end + 1] == "?" else "قريب" if w == "close" and len(a) > 1 else _ORDERS[w]
            tr = tr[:m.start()] + bad.group(1) + ar + bad.group(2) + tr[m.end():]
    return tr


def _stammer_fix(src, tr):
    if "الخوذات" in tr and not re.search("helmet|каск|шлем", src, re.I):
        tr = _HELMETS.sub(lambda m: m.group(2) + m.group(1) if m.group(1) else "ما", tr)
    said = {m.group(1).lower() for m in _STAMMER.finditer(src)}

    def rep(m):
        had = re.findall(r"[^\W_]+", m.group(1))
        same = {x[0].translate(_ALEF) for x in had} == {m.group(2).translate(_ALEF)}
        if same and max(map(len, had)) == 1 or any(x.isascii() and x.lower() not in said for x in had):
            return m.group(0)
        return (m.group(2) + "-") * len(had)
    return _STAMMER_AR.sub(rep, tr) if said else tr


# naughty ← «بذيء»، أو «داعر» حين يكون السطر جنسياً صريحاً، لا «مشاغب» ولا «شقي» (قرار المستخدم 2027-01-02)، إلا عن طفل أو حيوان أو مخلوق صغير: هناك مشاغبة فعلاً
_NAUGHTY = re.compile(r"\bnaught(?:y|ier|iest)\b", re.I)
_NAUGHTY_OK = re.compile(r"\b(?:kid|child|student|pupil|toddler|imp|goblin|pupp|kitt|cat|dog|pet|monkey|santa|nice list|naughty list|corner|brother|sister|daughter|son|school\w*|study\w*|homework|exam|grade|teacher|little (?:girl|boy|one))(?:s|ies|y|en|ren|ten)?\b", re.I)
_NAUGHTY_AR = re.compile(_AR_IN + r"([وفبكل]?(?:ال)?|[وف]?لل)(?:مشاغب|شقي|أشقي(?=اء))(ة|ون|ين|ات|اء|ًا|اً|ا|ه)?" + _AR_OUT)
_NAUGHTY_SEX = re.compile(r"\b(?:cocks?|dicks?|puss(?:y|ies)|cunts?|fuck\w*|c+u+m+(?:s|ming|med)?|sluts?|slutty|whores?|bitch\w*|ass(?:es|hole)?|tits?|titties|boobs?|breasts?|nipples?|"
                          r"clits?|sex\w*|suck\w*|lick\w*|orgasm\w*|horny|naked|nudes?|spank\w*|moan\w*|panties|erection|hard-on|blowjobs?|thrust\w*|penetrat\w*|semen|masturbat\w*)\b", re.I)
_NAUGHTY_END = {"": "بذيء", "اء": "بذيئين", "ا": "بذيئًا", "اً": "بذيئًا", "ه": "بذيئة"}


def _naughty_fix(src, tr):
    if not _NAUGHTY.search(src) or _NAUGHTY_OK.search(src) or re.search(r"\bbrat|troublemak", src, re.I):
        return tr
    if _NAUGHTY_SEX.search(src):
        return _NAUGHTY_AR.sub(lambda m: m.group(1) + "داعر" + {"اء": "ين", "ه": "ة"}.get(m.group(2), m.group(2) or ""), tr)
    return _NAUGHTY_AR.sub(lambda m: m.group(1) + _NAUGHTY_END.get(m.group(2) or "", "بذيئ" + (m.group(2) or "")), tr)


# party ← «الفريق» حين يقول السطر نفسه إنها جماعة المغامرين، وإلا بقيت حفلة (قرار المستخدم 2027-01-02)
_PARTY = re.compile(r"\bpart(?:y|ies)\b", re.I)
_PARTY_VERB = (r"(?:(?:has|have|had|will|must|can|could|cannot|can't|didn't|did not|doesn't|was|were|is|are|then|quickly|finally|slowly|all|now|also) )*"
               r"(?:lost|loses|found|finds|rush\w*|scamper\w*|encounter\w*|defeat\w*|approach\w*|stop(?:s|ped)?(?! being)|rest(?:s|ed)|march\w*|travel\w*|walk\w*|enter\w*|head(?:s|ed)|"
               r"recover\w*|heal\w*|gain(?:s|ed)?|receiv\w*|obtain\w*|attack\w*|flee\w*|fled|escap\w*|surviv\w*|fought|fights?|retreat\w*|advanc\w*|pelted|ambush\w*|surround\w*|"
               r"reach\w*|reveal\w*|discover\w*|investigat\w*|explor\w*|wiped|has \{|came across|comment|offered|follow\w*|cleared|kicked out|thrown out|put at risk)\b")
_PARTY_SURE = re.compile(
    r"\bparty(?:'s|’s)? (?:members?|leader|formation|management|inventory|menu|screen|tab|slots?|size|attack|defen[sc]e|loot|gold|hp|mp|sp|tp|level|wipe|composition|skills?|buffs?)\b"
    r"|[‘'\"“]party[’'\"”] (?:tab|menu|screen)|\b(?:adventur\w+|search|rescue|hunting|scout\w*|raid\w*|war|landing|boarding|active|current|reserve|battle|hero'?s?|full) part(?:y|ies)\b"
    r"|\b(?:remove\w*|add(?:ed)?|swap\w*) (?:\S+ ){0,3}(?:from|to|into|in) (?:the |your |my |our )?party\b|^\W*(?:remove from|add to) party\W*$"
    r"|\b(?:has|have)(?: officially| now)? (?:joined|left) (?:the|your|my|our) party|\bjoin(?:s|ed|ing)? (?:your|my|our) party\b|\] (?:joined|left) the party|\} (?:joined|left) the party|%s (?:joined|left) the party|^\W*joined the party"
    r"|\bmust be in (?:the|your) party|\bin (?:your|my) party\b(?=.*\b(?:battle|combat|level|skills?)\b)|\bparty (?:is|was|are|made) (?:\w+ )?(?:pelted|up of|wiped)\b"
    r"|\b(?:the|your|our|my) party " + _PARTY_VERB + r"|\b(?:attack|pummel|ambush|surround|approach|damage|heal|restore|revive|strike|hit)(?:s|e[ds]|ed|ing)? (?:the |your |our )?(?:whole |entire )?party\b"
    r"|\brest of (?:the|your|our|my) party (?:waited|stood|followed|looked|watched)|\baway from the rest of the party|\bdungeon\b.*\bpart(?:y|ies)\b|\bpart(?:y|ies)\b.*\bdungeon\b", re.I)
_PARTY_GAME = re.compile(r"\b(?:[HMST]P|monsters?|goblins?|damage|attacks?|battles?|combat|buffs?|relics?|in a fight|allies|ally|quests?|inn|turns?|cast|heals?|inventory)\b|パーティ", re.I)
_PARTY_FUN = re.compile(
    r"\b(?:beach|birthday|pool|surprise|welcom\w*|farewell|dinner|cocktail|tea|garden|house|dance|dancing|halloween|christmas|costume|slumber|bachelor\w*|after|orgy|office|engagement|wedding|"
    r"frat|sex|party (?:dress\w*|time|pooper|pill|planning|decorations?|hat|favors?)|parties|guests?|invit\w+|host\w*|throw(?:s|ing)? (?:a|an|the|this|that|him|her|you|me|us|one)|threw|drinks?|drunk|music|dj|celebrat\w*|festiv\w*|noble\w*|"
    r"tonight|tomorrow|w(?:ound|ind\w*|inding) down|last night|(?:satur|sun|fri|mon|tues|wednes|thurs)day|weekend|at (?:the|this|a|that|your|my) party|party(?:'s|’s)? (?:over|started)|party (?:is|was|isn't|wasn't) over|class|school|college|balloons?|cake)\b|\b(?:thanks? (?:you )?for|tired of|crash|life of|not|enjoy\w*) the party\b", re.I)
_PARTY_AR = re.compile(_AR_IN + r"([وف]?[بكل]?(?:ال)?|[وف]?لل)(?:حفل(?:ة|(?=ت[يكهن])|ًا|اً|ا)?|حزب(?:ًا|اً)?)(ت?(?:ي|ك|نا|ها|هم|ه|كم))?(ات)?" + _AR_OUT
                       + r"( (?:بأكملها|كلها|بكاملها|بأسرها)" + _AR_OUT + r")?")
_PARTY_SUBJ = re.compile(r"\b(?:the|your|our|my) party (?:" + _PARTY_VERB + r"|[a-z]{2,}ed\b|went|knew|heard|felt|made|took|left|came|can|will)", re.I)
_PARTY_POLITICS = re.compile(r"\bpolitic\w*|\belect\w*|\bvot(?:e|ing)\w*|\bminister|\bcommunis\w*|\bthird[- ]part|\bcandidate|\bparliament|\bboth parties|\bgovernment", re.I)
_PARTY_DID = re.compile(_AR_IN + r"([وف]?[ء-ي]{1,6}[ء-ئبت-ي])(ت) (?=(?:ال)?حفل[ةت])|" + _AR_IN + r"([وف]?س?)ت([ء-ي]{2,7}) (?=(?:ال)?حفل[ةت])")
_PARTY_NOUN = re.compile(r"^(?:[وفبل]?(?:تحت|وقت|بيت|تشكيل|تكوين|تجهيز|تجاه|تقدم|ترتيب|تدريب|تخطيط|تنظيم|توقيت))$")
_PARTY_ADJ = {"مكونة": "مكون", "مؤلفة": "مؤلف", "بها": "به", "التي": "الذي", "نفسها": "نفسه", "المعتادة": "المعتاد", "كاملة": "كامل", "الكاملة": "الكامل",
              "صغيرة": "صغير", "الصغيرة": "الصغير", "كبيرة": "كبير", "الكبيرة": "الكبير", "قوية": "قوي", "جديدة": "جديد", "الجديدة": "الجديد",
              "مغامرة": "مغامرين", "مداهمة": "مداهمة"}


def _party_sure(src, tr):
    """هل يقول السطر نفسه إن party جماعة اللاعب لا حفلة؟"""
    if re.search(r"\bpart(?:y|ies) (?:pill|dress|time|pooper)|\w/\w", src, re.I) and not _PARTY_SURE.search(src):
        return False
    if _PARTY_SURE.search(src):
        return True
    if _PARTY_FUN.search(src):
        return False
    if "حزب" in tr and re.search(r"\b(?:the|your|our|my|his|her|'s) party\b", src, re.I) and not _PARTY_POLITICS.search(src):
        return True  # «الحزب» بلا كلام سياسة خطأ دائماً
    return any(_PARTY.search(x) and _PARTY_GAME.search(x) for x in re.split(r"[.!?\n]", src))


def _party_verb(m):
    word = m.group(0).strip()
    if _PARTY_NOUN.match(word):
        return m.group(0)
    return m.group(1) + " " if m.group(2) else m.group(3) + "ي" + m.group(4) + " "


def _party_fix(src, tr):
    """party «الفريق» لا «الحفلة» ولا «الحزب»، والفعل والتوكيد قبلها وبعدها بالمذكر."""
    if not ("حفل" in tr or "حزب" in tr) or not _PARTY.search(src) or not _party_sure(src, tr):
        return tr
    if _PARTY_SUBJ.search(src):
        tr = _PARTY_DID.sub(_party_verb, tr)
    tr = re.sub(r"(فقد|خسر)ت (?=(?:ال)?حفل[ةت])", r"\1 ", tr)

    def one(m):
        if m.group(3):
            return m.group(0)
        tail = {"بأكملها": " بأكمله", "كلها": " كله", "بكاملها": " بكامله", "بأسرها": " بأسره"}.get((m.group(4) or "").strip(), "")
        return m.group(1) + "فريق" + (m.group(2) or "").lstrip("ت") + ("ًا" if re.search(r"(?:ًا|اً)$", m.group(0)) else "") + tail
    fem = bool(re.search(r"حفل[ةت]", tr))
    tr = re.sub(_AR_IN + r"((?:[وف]?[بكل])?(?:ال)?|[وف]?لل)حفلات" + _AR_OUT, r"\1فرق", _PARTY_AR.sub(one, tr))
    return re.sub(r"(فريق(?:ك|ي|نا|ها|ه)?) ([ء-ي]+)" + _AR_OUT, lambda m: m.group(1) + " " + _PARTY_ADJ.get(m.group(2), m.group(2)), tr) if fem else tr


# load وfat load ← «الدهون» و«التحميل» و«الحمل»: هي المني حين يكون السطر جنسياً، وfat stack كومة كبيرة
_LOAD = re.compile(r"\bloads?\b", re.I)
_LOAD_SEX = re.compile(r"\bfat load|\b(?:shoot\w*|shot|blow\w*|dump\w*|swallow\w*|spurt\w*|releas\w*|pump\w*|burst\w*|take|taking|ready for)\b(?: \S+){0,4} loads?\b(?! of (?!cum|semen|jizz))", re.I)
_LOAD_WORK = re.compile(r"\b(?:truck|cargo|ship|laundry|gun|rifle|ammo|bullets?|crates?|game|file|save|screen|carry|wagon|cart|boxes)\b", re.I)
_LOAD_FIX = [(re.compile(_AR_IN + p + _AR_OUT), to) for p, to in (
    (r"(كمية|حمولة|دفعة|كتلة)((?: [ء-ي]+ة){0,2}) من (?:الدهون|الدهن|الشحم)", r"\1\2 من المني"), (r"(?:ال)?(?:حمل|حمولة) (?:ال)?دهنية?", "المني الغزير"),
    (r"([وف]?)لتحميل(?: بلدي|ي)", r"\1لسائلي"), (r"([وف]?[بل]?)حمل(ي|ك)", r"\1سائل\2"))]


def _load_fix(src, tr):
    if "الدهون" in tr and re.search(r"\bfat (?:stack|wad|pile|roll)", src, re.I):
        tr = re.sub(r"(كومة|رزمة|حزمة)(?: سميكة)? من الدهون", r"\1 كبيرة", tr)
    if not _LOAD.search(src) or _FUCK_YOUNG.search(src) or _LOAD_WORK.search(src) or not (_LOAD_SEX.search(src) or _NAUGHTY_SEX.search(src)):
        return tr
    for rx, to in _LOAD_FIX:
        tr = rx.sub(to, tr)
    return tr


def words_fix(src, tr):
    """الترجمة وقد صُحّح فيها ما قرأه المترجم معنى آخر، والباقي كما هو."""
    if not isinstance(tr, str) or not isinstance(src, str):
        return tr
    order, stammer = "ي" in tr and _ORDER_SRC.search(src), "الخوذات" in tr or "-" in tr and _STAMMER.search(src)
    if not order and not stammer and not _WORDS_BAD.search(tr) and not _SL_BAD.search(tr) and "يو" not in tr:
        return tr
    if next_count(src):
        return next_count(src)
    masked, toks = protect(tr) if "{" in tr or "<" in tr or "\\" in tr else (tr, [])
    out = masked
    for s, no, bad, good in _ABBR_FIX:
        if bad.search(out) and s.search(src) and not (no and no.search(src)):
            out = bad.sub(lambda m: m.group(1) + good, out)
            if good == "لأن":
                out = re.sub(r"لأن ([أإا]نا|[أإا]نت|[إا]نه|[إا]نها)(?![ء-ي])", lambda m: {"نا": "لأنني", "نت": "لأنك", "نه": "لأنه"}.get(m.group(1)[1:], "لأنها"), out)
    if _G_SRC.search(src) and not _G_NOT.search(src):
        out = re.sub(r"(⟧)(\s*)(?:[جغ]رام(?:ًا|اً|ا)?|[زجغ])(?![%s])" % _AR_L, r"\1\2G", _G_BAD.sub(r"\1G", out))
    out = _body_fix(src, _my_fix(src, _brand_fix(src, _cum_fix(src, out))))
    out = _load_fix(src, out)
    out = slang_fix(src, fuck_fix(src, _party_fix(src, _naughty_fix(src, out))))
    out = _order_fix(protect(src)[0], out) if order else out
    out = _stammer_fix(src, out) if stammer else out
    return tr if out == masked else _sound_back(out, toks)


_TEX_QUOTE = re.compile("``|\'\'|[\"”«»]")


def quote_fix(src, tr):
    """Google يرد على قوس الحوار الياباني 「 بعلامة `` (2027-01-02: 「お前か。 ← «``هل أنت؟»)، وقد يغلقه بـ '' أو " أو لا يغلقه."""
    if not isinstance(tr, str) or "``" not in tr or not isinstance(src, str) or "``" in src:
        return tr
    opened = []

    def mark(m):
        q, before, after = m.group(0), tr[:m.start()][-1:], tr[m.end():][:1]
        if q in ("``", "«") or q == '"' and after.strip() and not before.strip() and opened[-1:] != [q]:
            opened.append(q)
            return q if q == '"' else "«"
        if not opened:
            return q if q == '"' else "»"
        return '"' if opened.pop() == '"' else "»"
    return _TEX_QUOTE.sub(mark, tr)


def saved_fix(src, tr, names=()):
    """كل ما يُصحَّح في ترجمة رجعت أو حُفظت، بلا ترجمة جديدة: الأصوات (speech_sounds.py) ثم الكلمات."""
    return line_mark_fix(src, latin_fix(src, menu_fix(src, idiom_fix(src, short_fix(src, roman_fix(src, quote_fix(src, stray_fix(src, own_fix(src, russian_fix(src, words_fix(src, sound_left(src, sound_fix(src, tr, names), names))))))))))))
