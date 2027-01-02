# @arabizer-part indent=0
# ---------------- كلمات يقرؤها المترجم الآلي معنى آخر (HP «حصان»، 500 G «جرام»، Cum «نائب الرئيس»، my «بلدي») ----------------
# طلب المستخدم (2027-01-02). مصدران للإصلاح: ask_words وabbr_mask قبل الإرسال، وwords_fix لما رجع أو حُفظ خاطئاً. وwords_fix لا
# يمس إلا المقابل الخاطئ نفسه، وإن كان في الأصل ما يبرره (vice، horse، country) تركه.

# ---------- قبل الإرسال ----------
_CUM_RX = re.compile(r"(?<![\w'’\-])(c+u+m+(?:m+ed|m*i+n+g*|s|m+y)?)(?![\w’\-]|'(?!s\b))(?! laude)", re.I)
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


def ask_words(masked):
    """النص كما يُرسل للمترجم الآلي: كلمة يخطئ في قراءتها يحل محلها مرادف يقرؤه صحيحاً."""
    def rep(m):
        w = _CUM_ASK[_cum_kind(masked, m)]
        return w.capitalize() if m.group(1)[:1].isupper() else w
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


def _cum_fix(src, tr):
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


_WORDS_BAD = re.compile("حصان|تش بي|نائب|نواب|ميجابكسل|م\\.ب|م بي|ميينيكو|ليرة|س بي|الاستشاري|جيل|[جغ]رام|[\\d\\]}]\\s*[زجغ](?![ء-ي])|كومينغ|بلدي")


def words_fix(src, tr):
    """الترجمة وقد صُحّح فيها ما قرأه المترجم معنى آخر، والباقي كما هو."""
    if not isinstance(tr, str) or not isinstance(src, str) or not _WORDS_BAD.search(tr):
        return tr
    masked, toks = protect(tr) if "{" in tr or "<" in tr or "\\" in tr else (tr, [])
    out = masked
    for s, no, bad, good in _ABBR_FIX:
        if bad.search(out) and s.search(src) and not (no and no.search(src)):
            out = bad.sub(lambda m: m.group(1) + good, out)
    if _G_SRC.search(src) and not _G_NOT.search(src):
        out = re.sub(r"(⟧)(\s*)(?:[جغ]رام(?:ًا|اً|ا)?|[زجغ])(?![%s])" % _AR_L, r"\1\2G", _G_BAD.sub(r"\1G", out))
    out = _my_fix(src, _cum_fix(src, out))
    return tr if out == masked else _sound_back(out, toks)


def saved_fix(src, tr, names=()):
    """كل ما يُصحَّح في ترجمة رجعت أو حُفظت، بلا ترجمة جديدة: الأصوات (speech_sounds.py) ثم الكلمات."""
    return words_fix(src, sound_fix(src, tr, names))
