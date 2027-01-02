# @arabizer-part indent=0
# ===================== جنس من يُحكى عنه أينما جاء في الجملة: «Where did Mia go?» ← «أين ذهبت ميا» لا «ذهب ميا» =====================
# cast_gender.py يصحح الفاعل في أول الجملة. وهنا الاسم وسطها، بشرطين: الأصل يقول إنه الفاعل، والفعل العربي ملاصق لاسمه.
_ANY_AUX = (r"(?:is|was|isn['’]t|wasn['’]t|has|had|hasn['’]t|hadn['’]t|does|doesn['’]t|did|didn['’]t|will|won['’]t|would|wouldn['’]t|can|can['’]t|could|couldn['’]t|should|shouldn['’]t|might|must|may)")
_ANY_ADV = r"(?:\w+ly |not |just |still |already |always |never |really |so |too |very |a bit |pretty |quite |even |also |probably |kind of |kinda )*"
# «Mia's leaving» و«Mia's not hurt» فعل، و«Mia's stories» ملك
_ANY_VERB = (r"(?:['’](?:ll|d) |['’]s (?=" + _ANY_ADV + r"(?:(?!being\b)\w+ing|been|gone|got|gotta|not|here|there|back|fine|safe|okay|right|scared|hurt|worried|happy|upset|mad|angry|alive|dead|sick|tired|the|a|an|my|our|in|on|at|with|like|no|important|strong|weak|amazing|special|brave|smart|cute|kind|nice|great|awake|asleep)\b)"
             r"| (?:\w+ly |just |still |also |always |never |even |really )?(?:%s|%s|(?!this\b|his\b|as\b|us\b|less\b|yes\b|its\b|alias\b)[a-z]{2,}s)\b)" % (_ANY_AUX, _CAST_PAST))
# ما يسبق الاسم وهو فاعل. «Saving Mia is…» و«with Mia was» ليس الاسم فيهما فاعلاً
_ANY_LEAD = (r"(?:^|[.!?…,;:—(\[\"“«\n]\s*|(?:^|[\s(])(?:and|but|that|if|when|whenever|because|cause|how|what|where|why|so|then|now|while|since|until|unless|though|although|whether|before|after|maybe|perhaps|think|thought|know|knew|"
             r"hope|guess|bet|said|says|wonder|wish|sure|glad|afraid|see|saw|like|than|yes|no|well|only|even|guessing|believe|realize|realized|figure|figured|heard|noticed|swear|suppose|assume|assumed|feel|felt|means?)\s+)")
_ANY_NAME = r"(?!(?:%s|Did|Does|Was|Has|Had|Will|Would|Can|Could|Should|Might|Must|May)\b)[A-Z][a-z]{2,}" % "|".join(sorted(_CAST_NOT))
_ANY_SUBJ = re.compile(r"(?i:%s)(?P<a>%s)(?P<v>%s)|(?<![\w'’])(?i:(?P<x>%s)|(?:what|where|who|how|why|when)['’](?:s|d|ll))\s+(?P<b>%s)(?![\w'’]| (?:and|or)\b)" % (_ANY_LEAD, _ANY_NAME, _ANY_VERB, _ANY_AUX, _ANY_NAME))
_ANY_AR = re.compile(r"[ء-ي\u064b-\u0652]+")
_ANY_PRONOUN = re.compile(r"(?<![A-Za-z'’])([A-Z][a-z]{2,})\b(?=[^.!?…A-Z]*?[ \n](she|her|herself|he|his|him|himself)\b|[^.!?…A-Z]*[.!?…]+\s+(She|He)\b)")
_ANY_KEEP = {"أنها", "أنه", "قبل"}
_ANY_PREP = set("من يتم تم بعد قبل على في إلى حتى عن مع بدون دون عند كل أي".split())   # «من قبل ميا»، «يتم أخذ ميا»: ليس فعلاً لها
_ANY_MID = set("لا لم لن حقا فعلا أيضا دائما بالتأكيد بالفعل للتو".split())
_ANY_HARAKA = re.compile("[\u064b-\u0652]")


def cast_near(texts, cast):
    """أسماء لم يحسمها cast_learn: أول ضمير بعد الاسم في جملته أو في أول التي تليها («Mia left because she…»)، بأغلبية واضحة."""
    seen, low, high = {}, collections.Counter(), collections.Counter()
    for t in paced(texts):
        if not isinstance(t, str) or len(t) > 600:
            continue
        low.update(re.findall(r"\b[a-z]{3,}\b", t))
        high.update(re.findall(r"(?<=[a-z,;] )[A-Z][a-z]{2,}\b", t.replace("\n", " ")))
        for m in _ANY_PRONOUN.finditer(t):
            n, p = m.group(1), (m.group(2) or m.group(3)).lower()
            g = "f" if p in ("she", "her", "herself") else "m"
            if n not in _CAST_NOT and n not in cast and not re.search(r"\b(?:she|hers?)\b" if g == "f" else r"(?i:\b(?:he|his|him)\b)|[a-z,;] [A-Z][a-z]{2}|^\W*[A-Z][a-z]{2,}['’ ]", t[:m.start(1)], re.I if g == "f" else 0):
                seen.setdefault(n, []).append(g)   # «He watches Mia as he…»: الضمير لمن سبق
    out = {}
    for n, got in seen.items():
        f = got.count("f")
        m = len(got) - f
        if max(f, m) >= 8 and max(f, m) >= 4 * min(f, m) and low[n.lower()] * 20 < high[n]:
            out[n] = "f" if f > m else "m"
    return out


def _any_word(word, who, past):
    """الفعل الملاصق للاسم بجنسه، أو None إن كان صحيحاً أو غير معروف."""
    m = re.fullmatch(r"([وف]?)(.+)", word)
    core = m.group(2) if m.group(1) else word
    if core in _CAST_IS or core in _ANY_KEEP:
        return None
    to = (_CAST_TWIN if who == "f" else _CAST_UNTWIN).get(core)
    return m.group(1) + to if to else _cast_verb(word, who, past)


def cast_any_line(src, tr, cast):
    for got in _ANY_SUBJ.finditer(src):
        name = got.group("a") or got.group("b")
        who = cast.get(name)
        if not who or len(re.findall(r"\b%s\b" % name, src)) > 1 or re.search(r"\b(?:[A-Z][a-z]+|me|you|him|her|them|us),? and\s+$", src[:got.start("a") if got.group("a") else got.start("b")]):
            continue
        verb, rest = got.group("v") or "", src[got.end():]
        past = bool(re.search(r"\b(?:%s|did|didn['’]t)\b" % _CAST_PAST, verb or got.group("x") or ""))
        if who == "m" and re.search(r"(?:\b(?:is|was)|['’]s) ?$", verb) and not re.match(r" ?\w+ing\b", rest):
            continue   # «Leo is your student»: «تلميذك» اسم لا فعل
        words = list(_ANY_AR.finditer(tr))
        plain = [_ANY_HARAKA.sub("", w.group(0)) for w in words]
        at = [i for i, w in enumerate(plain) if len(w) > 1 and _cast_same(name, w)]
        if len(at) != 1:
            continue
        at, edits = at[0], {}

        def touch(i, j):   # لا فاصلة بين الكلمتين
            return 0 <= i and j < len(words) and not tr[words[i].end():words[j].start()].strip()

        def put(i):
            new = _any_word(plain[i], who, past)
            if new:
                edits[i] = new
            return bool(new)
        link = None
        known = lambda w: re.sub("^[وف](?=.{3})", "", w) in _CAST_TWIN or re.sub("^[وف](?=.{3})", "", w) in _CAST_UNTWIN  # noqa: E731
        joined = plain[at][0] == "و" and name[0] not in "WVOU"   # «يلعب وميا»: الفعل لمن سبق
        if touch(at - 1, at) and not joined and plain[at - 1] not in _CAST_IS and (known(plain[at - 1]) or not (at > 1 and plain[at - 2] in _ANY_PREP)):
            if known(plain[at - 1]):
                link = at - 1
            if at + 1 < len(plain) and plain[at + 1].startswith(("لدي", "علي")):
                link = None
            else:
                put(at - 1)
        if not edits and link is None:
            after = at + 1
            if touch(at, after) and plain[after] in ("لا", "لم", "لن") and touch(after, after + 1):
                after += 1
            if touch(at, after) and not plain[after].startswith("و"):
                if plain[after] in ("هو", "هي") and verb:
                    link = after
                    if (plain[after] == "هي") != (who == "f"):
                        edits[after] = "هي" if who == "f" else "هو"
                elif known(plain[after]):
                    link = after
                    if after + 1 < len(plain) and plain[after + 1] in ("لديه", "لديها"):   # «آوي كان لديه»: الفاعل ما بعدها
                        edits[after + 1], link = "لديها" if who == "f" else "لديه", None
                    else:
                        put(after)
                elif who == "f" and verb and plain[after] in _CAST_ADJ | {"مهم", "قوي", "ضعيف", "شجاع", "مميز", "عظيم"} and re.search(r"(?:\bis|\bwas|['’]s)\b", verb):   # «ميا مهم حقًا»
                    edits[after] = plain[after] + "ة"
                elif not (re.search(r"\bby\b", src) and re.fullmatch(r"[يت].+(?:ه|ها)", plain[after])):   # «تطارده روح»
                    put(after)
        # خبر كان وأخواتها: «كان ميا محتجزًا» ← «كانت ميا محتجزة»، و«كان ميا يبحث» ← «كانت ميا تبحث»
        if link is not None:
            say = max(link, at) + 1
            while touch(say - 1, say) and plain[say] in _ANY_MID:
                say += 1
            if touch(say - 1, say):
                w = plain[say]
                base = w[:-1] if w.endswith("ا") and "ً" in words[say].group(0) else w
                if w in ("هو", "هي"):
                    edits[say] = "هي" if who == "f" else "هو"
                elif who == "f" and (base in _CAST_ADJ or base == "جيد" or base != w and re.fullmatch(r"م[ء-ي]{3,6}", base)):
                    edits[say] = base + "ة"
                elif who == "f" and w == "الوحيد":
                    edits[say] = "الوحيدة"
                    if touch(say, say + 1) and plain[say + 1] == "الذي":
                        edits[say + 1] = "التي"
                        if touch(say + 1, say + 2):
                            put(say + 2)
                elif re.match("[يت]", w):
                    new = _cast_verb(w, who, False)
                    if new:
                        edits[say] = new
        for i in sorted(edits, reverse=True):
            tr = tr[:words[i].start()] + edits[i] + tr[words[i].end():]
    return tr


def cast_any_repair(mem, mine=None, cast=None):
    """يصحح جنس من يُحكى عنه وسط الجمل في ترجمات لعبة واحدة، إلا ما كتبه اللاعب. يعيد {النص: ترجمته الجديدة}."""
    cast, fixed = cast_learn(mem) if cast is None else cast, {}
    if cast:
        rx = re.compile(r"\b(?:%s)\b" % "|".join(map(re.escape, cast)))
        for k, v in paced(mem.items()):
            if isinstance(k, str) and isinstance(v, str) and len(k) < 600 and (mine or {}).get(k) != v and rx.search(k) and has_arabic(v):
                new = cast_any_line(k, v, cast)
                if new != v:
                    fixed[k] = new
        mem.update(fixed)
    return fixed
