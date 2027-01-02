# @arabizer-part indent=0
# ---------------- fuck حسب معناها في السطر ----------------
# المترجم يكتب «سخيف» مكان fucking، و«مارس الجنس» بأي صيغة مكان الباقي. قرار المستخدم (2027-01-02): الجنسي الصريح «ينيك»،
# والشتيمة «لعين» و«بحق الجحيم» و«أفسدت الأمر»: بقوة الأصل. ما لا يُعرف موضعه يبقى كما هو.
_FUCK = re.compile(r"f+u+c+k+", re.I)
_FUCK_YOUNG = re.compile(r"\b(?:child|children|kids?|toddlers?|minors?|under-?\s?aged?|preteens?|school ?(?:girl|boy)s?|loli\w*|shota\w*|1[0-7][- ]years?[- ]old)\b", re.I)
_SILLY = re.compile(r"\b(?:ridicul|absurd|sill|ludicr|laugh|stupid|goof|trivial|inane|nonsens|petty|lame|cheesy|corny)\w*", re.I)
_FW, _FE = _AR_IN, _AR_OUT
_SEX_N = r" (?:ال)?جنس" + _FE

# ---------- المعنى الجنسي ----------
_SEX_MA = re.compile(_FW + r"([وف]?[لبك]?|[وف]?[لبك]?ال)م(?:مارسة(?: ال| )جنس|ضاجع[ةت])(ني|نا|ك|كم|ها|ه|هم|هن|ي)?" + r"(?: (مع)(ي|ك|كم|ه|ها|هم|هن|نا)?)?" + _FE)
_SEX_VERB = re.compile(_FW + r"([وف]?)(س|ل)?([أتينُ]{0,2}|ا)(مارس|ضاجع)(ت|نا|وا|ون|ان|ن|ين|ي|ا)?(ني|نا|ك|كم|ها|ه|هم|هن)?" + _FE
                       + r"(?(4)((?: ال| )جنس" + _FE + r")?)((?: مع(?:ي|ك|كم|ه|ها|هم|هن|نا)?" + _FE + r")?)")
_SEX_OBJ = {"ي": "ني"}
_SEX_ME = re.compile(r"\b(?:i(?:'m|’m| am|'ll|’ll|'d|’d)?|let me|(?:want|wants|wanted|need|needs|like|asked|beg\w*|told) me) (?:(?!you\b|him\b|her\b|them\b|he\b|she\b|they\b|we\b)[\w'’]+ ){0,4}?fuck(?:ing)?\b", re.I)
_SEX_YOU = re.compile(r"\byou(?:'re|’re| are|'ll|’ll|'d|’d)? (?:(?!me\b|him\b|her\b|them\b|i\b|he\b|she\b|they\b|we\b)[\w'’]+ ){0,4}?fuck(?:ing)?\b", re.I)
_SEX_DO = re.compile(r"(?:^|[.!?…~,;\"“(*}]|\band|\bthen|\bplease|\bnow|\bjust|\bcome here)\s*(?:\w-)?(?:fuck) (?:me|my|her|his|him|us|that|it|them|this)\b", re.I)
_SEX_HARD = re.compile(r"\bfuck (me|her|him|us|them|my \w+|her \w+|his \w+|that \w+)\b(?=[^.!?]{0,20}\b(?:hard\w*|faster|deep\w*|senseless|raw|silly|like)\b)|\bfuck my (?:\w+ )?(?:ass|arse|pussy|mouth|throat|face|cunt|hole|tits|brains)\b", re.I)
_FUCKED_UP = re.compile(r"\bfuck(?:ed|s|ing)? (?:(?:it|this|that|things|everything|all|one|something|him|her|me|you|us|them)(?: all)? )?up\b", re.I)
_SEX_GET_UP = re.compile(r"\bget(?:s|ting)? fucked up\b", re.I)
_SEX_SRC = re.compile(r"\bf+u+c+k+(?:s|ed|ing|in['’]?)?\b", re.I)
_SEX_BY = re.compile(r"\b(?:get|gets|getting|got|gettin['’]|be|being|been|is|was|were|are) (?:\w+ )?fucked\b", re.I)


def _sex_verb(src, m):
    """الفعل بصيغته: يمارس الجنس معها ← ينيكها، مارسنا الجنس ← تنايكنا. None: ليس فعل جنس أو لا تُعرف صيغته."""
    conj, pre, head, root, end, obj, sex, with_ = m.groups()
    head, end, obj, with_ = (head or "").replace("ُ", ""), end or "", obj or "", (with_ or "").strip()
    if root == "مارس" and not sex:
        return None
    who = with_[2:] if with_.startswith("مع") else ""
    obj = obj or _SEX_OBJ.get(who, who)
    has_obj = bool(obj or with_ == "مع")
    past = not head
    if _SEX_BY.search(src) and len(_SEX_SRC.findall(src)) == 1 and obj != "ني" and not (root == "ضاجع" and obj):  # مبني للمجهول: تُناك، نيكت
        if with_ == "مع" or end in ("نا", "وا", "ون", "ان"):
            return None
        return conj + (pre or "") + (head + "ُناك" + end if head else "نيك" + end)
    order = past and not pre and end in ("", "ي", "وا") and not re.search("fucked", src, re.I) and bool(re.search(r"\bfuck\b", src, re.I))
    if head == "ي" and not end and not pre and obj == "ني" and _SEX_DO.search(src) and not re.search(r"(?:أن|سوف|لن|لا|لم|الذي|هو|كان|كيف|قد|\]) $", m.string[:m.start()]):
        head, order = "", True
    elif head == "ي" and not end and len(_SEX_SRC.findall(src)) == 1 and pre != "ل":  # «تريد أن يمارس الجنس معها» عن «You want to fuck her»
        if _SEX_DO.search(src):
            head, order = "", True
        elif _SEX_YOU.search(src) and not _SEX_ME.search(src) and obj not in ("ك", "كم"):
            head = "ت"
        elif _SEX_ME.search(src) and not _SEX_YOU.search(src) and obj not in ("ني", "نا"):
            head = "أ"
    if not has_obj and (head == "ن" or end in ("نا", "وا", "ون", "ان")) and not order:
        stem = head + "تنايك" if head else "تنايك"
    elif head:
        stem = head + "نيك"
    elif order:
        stem = "نيك"
    elif end == "ت":
        stem = "ناك" if re.search(r"\b(?:she|her|mother|mom|wife|girl|sister)\b", src, re.I) and not re.search(r"\b(?:i|you)(?:'ve|’ve)? (?:\w+ )?fucked\b", src, re.I) else "نك"
    elif end == "نا" or end == "ن":
        stem = "نك"
    else:
        stem = "ناك"
    if end == "وا" and obj:
        end = "و"
    tail = " " if with_ == "مع" else ""
    return (conj + (pre or "") + stem + end + obj + tail).rstrip()


def _sex_fix(src, tr):
    if _FUCK_YOUNG.search(src) or not _SEX_SRC.search(src) or _FUCKING_WITH.search(src):
        return tr
    if _SEX_HARD.search(src):
        tr = re.sub(r"(?:اللعنة|تبا?ً?ا?) (?:علي|ل)(ها|ه|هم|نا|ي)?" + _FE + "(?= )",
                    lambda m: "نيك" + {"ي": "ني", None: "ني"}.get(m.group(1), m.group(1) or ""), tr, count=1)
        tr = re.sub(r"(?:اللعنة على|تبا?ً?ا? ل) ?(?=(?:مؤخرت|كس|فم|حلق|وجه|ثدي|ديك|قضيب))", "نيك ", tr, count=1)
    if re.search(r"\b(?:well|freshly|thoroughly|just)[- ]fucked\b", src, re.I):
        tr = re.sub(r"(?<= )(?:الذي |التي )?(?:يمارس|مارست?)" + _SEX_N + r"(?: جيد[اًا]*| بشكل جيد)?", "المنيوك", tr, count=1)
    if _SEX_BY.search(src):  # «You get fucked» ← «تحصل على مارس الجنس»
        tr = re.sub(_FW + r"([وفس]?)([أتين])(?:حصل) على (?:مارس|ممارسة)" + _SEX_N + "(?! مع)", r"\1\2ُناك", tr)
        tr = re.sub(_FW + r"(?:أن )?([أتين])كون (?:قد )?مارس" + _SEX_N + "(?! مع)", lambda m: ("أن " if "أن " in m.group(0) else "") + m.group(1) + "ُناك", tr)
        tr = re.sub(r"(?:إلى )?الحصول على (?:مارس|ممارسة)" + _SEX_N + "(?! مع)", "أن تُناك", tr)
        if re.search(r"(?<!أن )(?:يتم|ليتم) (?:ممارسة|مارس)" + _SEX_N, tr):
            tr = re.sub(r"(ل)?يتم (?:ممارسة|مارس)" + _SEX_N + "(?: معه[اما]*| مع)?", lambda m: ("ل" if m.group(1) else "") + "تُناك", tr)

    def noun(m):
        pre, mine, with_, who = m.groups()
        after = re.match(r" \W*([ء-ي]+)", tr[m.end():])
        if not with_ and not mine and after and not re.match(r"(?:في|على|من|حتى|مثل|مع|هو|هي|هذ\w|ذلك|أو|ثم|بـ?|الآن|قريب|بعد|قبل|أثناء|عن|إلى|كما|عندما|أليس|الشرجي|أمام[ء-ي]*|خلف[ء-ي]*|فوق[ء-ي]*|تحت[ء-ي]*|كل|سويًا|بعنف|لفترة|معًا|معا|طوال|أكثر|مرة|بال|بشكل|بق\w+|و[ء-ي]{3,}|ك[ء-ي]{2,}|ل[ء-ي]{2,}|ب[ء-ي]{2,}|ال[ء-ي]+ي?ة?)$", after.group(1)):
            with_ = "مع"
        if not with_ and not mine and re.match(r" ?[\[{]", tr[m.end():]) and re.search(r"\bfuck(?:ing)? [\[{]", src, re.I):
            with_ = "مع"
        if with_ and not mine and _SEX_BY.search(src) and len(_SEX_SRC.findall(src)) == 1:
            return pre + ("لنيك" if pre.endswith("ل") else "النيك") + " مع" + (who or "")  # «getting fucked by him»: ليس هو المفعول
        if "ال" in pre:
            return m.group(0)
        pro = who or mine or ""
        return pre + ("نيك" + pro if pro or with_ else "النيك" if not pre.endswith("ل") else "لنيك")
    # «مضاجعتها» و«ممارسة الجنس معها» ← «نيكها»، و«ممارسة الجنس مع فمك» ← «نيك فمك»
    tr = _SEX_MA.sub(noun, tr)
    return _SEX_VERB.sub(lambda m: _sex_verb(src, m) or m.group(0), tr)


# ---------- الشتيمة ----------
_SILLY_AR = r"([وفبكل]?(?:ال)?)سخيف(ة|ين|ون|ًا|اً|ا)?" + _FE
_SO = r"(?:جد[اًا]+|للغاية)"
_ADJ = r"(?!و|في |على |من |مع |الآن|ذلك|أليس|يا |لا )(?:ال)?([ء-ي]{2,}(?:ة|ًا|اً)?)"
_NOT_ADJ = r"(?:بشكل )?(لا ي[ء-ي]+)"
_FUCKING = re.compile(r"\bfuckin(?:g|['’])?(?!\w)", re.I)
_FUCKING_DO = re.compile(r"(?i:\bfuckin(?:g|['’])? with (?:me|you|us|him|her|them)\b)|(?i:\b(?:is|was|were|are|['’]m|['’]s|['’]re) fucking )(?:[\[{]|(?i:m-me|me|my|a girl)\b)|(?i:\bmother fucking )|(?i:\ba good fucking\b)|(?i:no, fucking\b)|(?:\b(?:was|were|are|is|am|be|been|keep|kept|love|loves|like|stop|start\w*|no|this|brutal|animalistic|of|by|for)|['’](?:m|re|s)) (?:just |still )?fucking "
                         r"(?:me|you|her|him|them|us|my|your|his|their|each|myself|yourself|himself|herself|again|until|just now|[A-Z]|\[|someone|like)|\bnot fucking\s*[.!]|\bno fucking until|\b(?:two|we(?:'|’)re|is|brutal|animalistic|this) fucking(?:,|\?| again| was| just now)|\bfucking (?:me|you|her|him|them|yourself|myself|herself|himself)\b")
_ADJ_SRC = re.compile(r"\bfuckin(?:g|['’])? (?:hot|hard|good|wet|big|huge|strong|deep|tight|perfect|beautiful|gorgeous|sexy|cute|amazing|awesome|great|weird|cold|tired|thirsty|hungry|angry|horny|insane|crazy|scared|"
                      r"serious|sick|bad|easy|close|small|tiny|long|thick|sweet|delicious|insatiable|tragic|embarrassing|miserable|brilliant|terrifying|scary|disgusting|gross|unbelievable|fantastic|massive|giant|rude|lucky|sorry|funny|boring|slow|fast|old|drunk|late|heavy|loud|incredible|stubborn|expensive|nice|pretty)\b", re.I)


_FUCKING_VERB = re.compile(r"\bfuckin(?:g|['’])? (?:lov|hat|know|knew|want|need|swear|said|say|told|tell|did|do|hope|wish|kill|call|dare|get|got|go|giv|mak|made|believ|stop|wait|mean|tr(?:y|ied)|care|deserv|help|"
                           r"talk|look|listen|shut|leav|left|take|took|hurt|die|beg|promis|think|thought|understand|hear|mov|com|look)\w*\b", re.I)
_FUCKING_WITH = re.compile(r"\bfuck(?:ing|in['’]?|ed|s)? with (?:me|you|us|him|her|them|my (?:head|mind))\b", re.I)
# «أنا سخيف بلدي…» عن «I'm fucking my…»: سخيف مكان الفعل نفسه
_SILLY_VERB = [(re.compile(_FW + p + _FE), to) for p, to in (
    (r"(أنا|كنت|أنني|الآن أنا) سخيف(?: لك)?", r"\1 أنيك"), (r"(أنت|كنتِ|أنك) سخيف", r"\1 تنيك"), (r"(هي|كانت|إنها|انها|أنها|والدتك|أمك|أمي|أختك|أختي) سخيفة?", r"\1 تنيك"),
    (r"(هو|كان|إنه|انه|أنه|ابني|ابنك|أخي|والدي) سخيف", r"\1 ينيك"), (r"(نحن|كنا|أننا|إننا) سخيف(?:ين|ون)?", r"\1 نتنايك"), (r"(أنتما|كنتما) سخيف(?:ين|ان)?", r"\1 تتنايكان"),
    (r"((?:أ|ت|ي|ن)حب|أحببت|استمر في|توقف عن) سخيف لك", r"\1 نيكك"), (r"((?:أ|ت|ي|ن)حب|أحببت|استمر في|توقف عن|لا|ليس|وليس) سخيف", r"\1 نيك"))]


def _curse_fix(src, tr):
    """«سخيف» مكان fucking ← «لعين» بعد الاسم، و«بشكل لعين» مع الصفة، و«بحق الجحيم» في السؤال."""
    if "سخيف" in tr and _FUCKING_DO.search(src) and not _SILLY.search(src) and not _FUCK_YOUNG.search(src) and len(_FUCKING.findall(src)) == 1:
        for rx, to in (((re.compile(r"(?:[أا]نت|[أا]نا|هو|هي) سخيف مع"), "تعبث مع"),) if _FUCKING_WITH.search(src) else _SILLY_VERB):
            tr = rx.sub(to, tr)
    if "سخيف" in tr and _FUCKING.search(src) and not _SILLY.search(src) and not _FUCKING_DO.search(src):
        tr = re.sub(r"(?:لا توجد|ليست هناك|لا يوجد|ليس هناك) (?:أي )?(?:طريقة|وسيلة) سخيفة?" + _FE, "مستحيل، اللعنة" if re.search(r"fucking way\W*$", src, re.I) else "مستحيل", tr)
        tr = re.sub(r"(?<![%s])مستحيل (?=ي[ء-ي])" % _AR_L, "مستحيل أن ", tr)
        tr = re.sub(r"^(\W*)سخيفة? أخير[اًا]+" + _FE, r"\1أخيرًا، اللعنة", tr)
        tr = re.sub(r"(?<![%s])سخيف(?:ة|ًا|اً)? " % _AR_L + _NOT_ADJ + _FE, r"\1 بشكل لعين", tr)
        if _ADJ_SRC.search(src):
            tr = re.sub(r"(?<![%s])سخيفة? " % _AR_L + _SO + " " + _ADJ + _FE, r"\1 بشكل لعين", tr)
            tr = re.sub(r"(?<![%s])سخيفة? " % _AR_L + _ADJ + "(?: " + _SO + ")?" + _FE, r"\1 بشكل لعين", tr) if not re.search(r"[ء-ي]+ سخيفة? ?(?:[.!؟،…]|$)", tr) else tr
            tr = re.sub(r"(?<= )" + _ADJ + " سخيفة?" + _FE, r"\1 بشكل لعين", tr)
        if _FUCKING_VERB.search(src):  # «I fucking knew» ← «كنت أعرف، اللعنة»
            tr = re.sub(r"(?<=[ء-ي]) سخيفة?(?=\s*(?:[.!؟?…~-]|$))", "، اللعنة", tr, count=1)
        ends = {"ة": "ة", "ين": "ين", "ون": "ون"}

        def adj(m):
            pre, end = m.group(1), m.group(2) or ""
            if end in ("ين", "ون"):
                return pre + "ملاعين"
            before = re.search(r"([%s]+) $" % _AR_L, tr[:m.start()])
            word = before.group(1) if before else ""
            if not end and word.endswith("ون"):
                return ("ال" if word.startswith("ال") else "") + "ملاعين"
            if not end and (word.endswith("ة") or word == "فوضى") or ends.get(end):
                end = "ة"
            return ("ال" if not pre and word.startswith("ال") and len(word) > 4 else pre) + "لعين" + ("ًا" if end in ("ًا", "اً", "ا") else end)
        verb = _FUCKING_VERB.search(src) and re.search(r"(?<![%s])(?:([أا]نا|نحن|[أا]نت|هو|هي|[إا]نها?|أنني|أنه|أنها)) سخيفة? (?=[أنتي][ء-ي]{2,})" % _AR_L, tr)
        if verb:
            cut = re.search(r"\s*(?:[.!؟?…،]|$)", tr[verb.end():])
            at = verb.end() + cut.start()
            tr = tr[:verb.start()] + verb.group(1) + " " + tr[verb.end():at] + "، اللعنة" + tr[at:]
        tr = re.sub(r"(?<![%s])" % _AR_L + _SILLY_AR, adj, tr)
    tr = re.sub(_SO + "(?= بشكل لعين)", "", tr).replace("  بشكل لعين", " بشكل لعين") if "بشكل لعين" in tr else tr
    tr = re.sub(_FW + r"(هذا|إنه|انه) ([ء-ي]{2,})ة بشكل لعين", r"\1 \2 بشكل لعين", tr)
    if re.search(r"\b(?:what|who|why|how|where) the fuck\b", src, re.I):
        tr = re.sub(r"(?<=[ء-ي]) واللعنة(?=\s*[؟?!])", " بحق الجحيم", tr)
    if re.search(r"\bget the fuck (?:out|off|away)\b", src, re.I):
        tr = re.sub(_FW + r"(?:اخرج|ابتعد|انزل)(?: من هنا)?،? اللعنة" + _FE, "انقلع من هنا", tr)
    if re.search(r"mother ?fuck", src, re.I):
        tr = re.sub(_FW + r"(?:ال)?موظر" + _FE, "ابن العاهرة", tr)
    return tr


def _ruin_fix(src, tr):
    """fucked up: «مارس الجنس» ← «أفسدت الأمر» لمن فعل، و«مقرف» لما وُصف. و«I'm fucked» ← «انتهى أمري»."""
    if _FUCKED_UP.search(src) and not re.search(r"\bgot (?:me|you) fucked", src, re.I) and not _SEX_GET_UP.search(src) and not re.search(r"\bup (?:the|her|his|my|your) (?:ass|arse|butt)|\bup against", src, re.I):
        if re.search(r"\b(?:is|was|it's|it’s|that's|that’s|so|how|pretty|really|a|of|some|this|kinda|totally|completely|something) (?:so |really |pretty |kinda )?fucked up\b", src, re.I):
            tr = re.sub(r"كيف مارس" + _SEX_N + " (?=هذا|ذلك)", "كم هو مقرف ", tr)
            return re.sub(_FW + r"(?:مارس|يمارس)(?:ت)?" + _SEX_N, "مقرف", tr)
        me = bool(re.search(r"\bi\b", src, re.I)) and not re.search(r"\b(?:he|she|they|you)\b", src, re.I)

        def what(m, k):  # «مع كل شيء» ← « كل شيء»، و«مع شعرك» ← « شعرك»، وبلا مفعول ← « الأمر»
            return " " if m.group(k) else " الأمر"
        tr = re.sub(_FW + r"([وسف]?)([أتين])مارس" + _SEX_N + "( مع )?", lambda m: "%s%sفسد%s" % (m.group(1), "أ" if me and m.group(2) == "ي" else m.group(2), what(m, 3)), tr)
        tr = re.sub(r"ممارسة" + _SEX_N + "( مع )?", lambda m: "إفساد" + what(m, 1), tr)
        return re.sub(_FW + r"مارس(ت|نا|وا)?" + _SEX_N + r"( مع | (?=كل شيء|هذا الأمر|ذلك|هذا))?",
                      lambda m: "أفسد" + (m.group(1) or ("ت" if me else "")) + what(m, 2), tr)
    who = re.search(r"\b(i(?:'|’)?m|i am|we(?:'|’)re|we are|you(?:'|’)re|you are|they(?:'|’)re|they are|he(?:'|’)s|she(?:'|’)s) (?:(?!getting|got)\w+ )?fucked\b(?=\s*(?:[.!?…,]|$|if\b|now\b))", src, re.I)
    if who and not re.search(r"\b(?:cock|pussy|ass|cum|hard|deep)\b", src, re.I):
        end = {"i": "ي", "w": "نا", "y": "ك", "t": "هم", "h": "ه", "s": "ها"}[who.group(1)[0].lower()]
        tr = re.sub(_FW + r"(?:(?:[أا]نا|نحن|[أا]نت|هو|هي|هم|[إوا]?[أا]?نني|[إوا]?[أا]?نا) )?(?:بالتأكيد )?(?:مارس(?:ت|نا|وا)?|نمارس|أمارس)" + _SEX_N + "(?! مع)", "انتهى أمر" + end, tr)
    return tr


def fuck_fix(src, tr):
    """ترجمة سطر فيه fuck وقد أخذت كل كلمة معناها. ما لا تعرفه القواعد يبقى."""
    if not _FUCK.search(src) or not re.search("سخيف|جنس|ضاجع|اللعنة|تبا|موظر", tr):
        return tr
    return _sex_fix(src, _curse_fix(src, _ruin_fix(src, tr)))
