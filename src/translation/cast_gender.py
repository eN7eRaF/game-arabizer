# @arabizer-part indent=0
# ===================== المذكر والمؤنث: «Aiko smiles» ← «تبتسم» لا «يبتسم» =====================
# المترجم يقرأ السطر وحده فلا يعرف أن Aiko فتاة. نصوص اللعبة نفسها تقول ذلك (she / he مع الاسم وحده)، فيُصحَّح أول فعل بعد
# الاسم أو She وHe، وما عُطف عليه. ما لم يتضح (اسم بلا دليل كافٍ، أو فعل يحتمل وجهين) يبقى كما هو.
_CAST_ADV = r"(?:(?:\w+ly|just|then|also|still|always|never|now|once|even|soon) )?"
_CAST_PAST = (r"(?!need|bed|red|shed|speed|hundred|indeed)[a-z]+ed|was|had|did|went|took|put|gave|came|said|told|stood|sat|felt|found|left|made|got|ran|saw|heard|held|kept|knew|let|lost|met|read|began|broke|caught|"
              r"drew|fell|grew|hit|leaned|led|lay|paid|rose|sent|shook|slid|spoke|threw|thought|turned|woke|won|wore|wrote")
_CAST_SUBJ = re.compile(r"^(?:\{[^{}]*\}|<[^<>]*>|\\+\w+\[\w*\]|[^\w{<\\])*(?:(She|He)(?:['’]s)?|([A-Z][a-z]{2,})) " + _CAST_ADV + r"(%s|(?!this\b|his\b|as\b|us\b|less\b|yes\b)[a-z]{2,}s)\b" % _CAST_PAST)
_CAST_NOT = set("The She He It You They We This That There What When But And Then As If In On At Oh Yes No Well Just His Her My Your Now So Not Why How Who Where Mom Dad Each Every One Everyone Someone".split())
_CAST_STOP = re.compile(r"[يت](?:وم|د[اهي]?|دها|ديه\w*|مين|سار|حت|لك|مام\w*|قريب\w*|مكن\w*|جب|بدو|نبغي|تعين|لزم|كفي|حتمل|وجد|تم|بلغ|سبق|تبقى?|فوح|رتسم|عجب\w*|ؤلم\w*|سعد\w*|جاه|ارة|ارات)")
_CAST_NOUN = re.compile(r"[وف]?سي(?:طر\w*|د|دة|دت\w+|دي|ئ\w*|ارة|ارت\w+|ف|جارة|نما)|.{3,}(?:ان|ون|وا)")  # اسم، أو فعل اثنين وجمع
_CAST_MASDAR = re.compile(r"ت[ء-ي]{2}ي[ء-ي]")   # تعبير، تغيير: اسم لا فعل
# ماضٍ يبدأ بتاء («توقف ديريك»): صحيح للمذكر ولا يُقلب إلى «يوقف»
_CAST_TA = set("تعرف توقف تحرك تقدم تنهد تراجع تردد تمكن تحدث تذكر تناول تجاهل تحول تعثر تأوه تنفس تلعثم تسلل تأكد تغير تظاهر تخلى تلقى تجمد تعلم تبع ترك تأمل تفاجأ تمتم تجهم تصرف تولى توجه تساءل تمنى تبادل تخيل "
               "تعامل تعرض تسلق تكلم تشكل توفي تعافى ترنح تلمس تفقد تصلب تحطم تسبب تزوج تخرج تثاءب تدحرج تدخل تابع تجول تفحص تقلص تصاعد تبدل تعمق تسارع توسل تمدد تقيأ تقلب تلوى تململ توتر تدفق تجاوز".split())
_CAST_DID = set("ابتسم نظر ضحك همس وقف جلس فتح أغلق حمل دفع سحب رفع أمسك أخذ وضع أعطى هز أومأ صرخ سأل أجاب رد شعر عاد دخل خرج اقترب ابتعد استدار التفت انحنى لمس قبل عانق لعق انتظر حاول بدأ أراد كان قال ذهب جاء وصل "
                "ترك توقف تحرك تقدم تنهد تراجع تردد تحدث تناول تأوه وافق رفض قرر ركض قفز سقط نهض استيقظ نام أكل شرب كتب قرأ لاحظ أدرك أدار أرسل شاهد سمع عرف نسي ساعد طلب دعا أظهر عبس احمر ارتجف لهث".split())
_CAST_ENDS = {"أعطى": "أعطت", "انحنى": "انحنت", "نسي": "نسيت", "دعا": "دعت", "رد": "ردت", "هز": "هزت"}
_CAST_BACK = dict({v: k for k, v in _CAST_ENDS.items()}, **{w + "ت": w for w in _CAST_DID if w not in _CAST_ENDS})
_CAST_SKIP = {"لا", "لم", "لن", "سوف", "قد", "لقد", "أيضا", "أيضًا", "فقط", "الآن", "ثم", "دائما", "دائمًا"}
_CAST_IS = {"هي": "f", "إنها": "f", "انها": "f", "هو": "m", "إنه": "m", "انه": "m"}
_CAST_CUT = re.compile(r"(?<=[.!?…؟])[\"”»]?\s+|(?:\{[wp][^{}]*\}\s*)+|\n")
_CAST_WHILE = re.compile(r"(?<![ء-ي])(وهو |وهي |دون أن |قبل أن )([يت][ء-ي]{2,})")
_CAST_LAT = [("sh|ch", "س"), ("th", "ت"), ("ph|f|v", "ف"), ("b|p", "ب"), ("t", "ت"), ("x", "كس"), ("s|z", "س"), ("c|k|q|g|j", "ك"), ("d", "د"), ("r", "ر"), ("l", "ل"), ("m", "م"), ("n", "ن"), ("h", "ه"), ("[a-z]", "")]
_CAST_BONES = {}
# الوصف بعد الاسم: «Lena is excited» ← «لينا متحمسة». المذكر وحده في القائمة، والمؤنث بزيادة ة
_CAST_ADJ = set("سعيد مسرور متعب مرهق متحمس متوتر منزعج غاضب قلق خائف حزين مستعد جاهز متأكد واثق محرج محبط مرتاح مندهش متفاجئ مصدوم هادئ لطيف جميل رائع غريب غبي ذكي خجول غيور نائم مستيقظ عالق غارق وحيد جائع عطشان "
                "مشغول مريض مجنون هائج مثار مثير متوهج شاحب عنيد مغرم فخور ممتن مذنب مرتبك متردد مستاء ساحر مذهل مقتنع يائس موجود جاد حذر قادر محظوظ عبقري وقح كسول مدهش متعاون مسؤول مشتت ضائع مهذب طيب".split())
_CAST_LINK = set("كان كانت يكون تكون سيكون ستكون يكن تكن ليس ليست يزال تزال زال زالت يبدو تبدو بدا بدت يشعر تشعر شعر شعرت أصبح أصبحت ظل ظلت غير جدا للغاية حقا أيضا بالفعل لا لم لن ما لقد قد أن إن الآن دائما فقط تماما "
                 "هي هو إنها انها إنه انه أنها أنه بالتأكيد".split())
_CAST_TWIN = {"كان": "كانت", "يكون": "تكون", "سيكون": "ستكون", "يكن": "تكن", "ليس": "ليست", "يزال": "تزال", "زال": "زالت", "يبدو": "تبدو", "بدا": "بدت", "يشعر": "تشعر", "شعر": "شعرت", "أصبح": "أصبحت", "ظل": "ظلت", "هو": "هي", "إنه": "إنها",
              "انه": "انها", "أنه": "أنها"}
_CAST_UNTWIN = {v: k for k, v in _CAST_TWIN.items()}
_CAST_BE = re.compile(r"^(?:\{[^{}]*\}|<[^<>]*>|\\+\w+\[\w*\]|[^\w{<\\])*(?:(She|He)|([A-Z][a-z]{2,}))(?:['’]s| is| was| looks?| looked| seems?| seemed| feels?| felt| became| becomes| gets| got)(?: been)?"
                      r"(?: (?:\w+ly|so|very|still|already|not|too|just|also|a bit|a little|kind of|kinda|sort of|always|now|pretty|quite|even))* (?!\w+ly\b)([a-z]+)(?=\s*(?:$|[^\w\s'’]|\n|(?:and|but|to|with|about|that|at|for|by|in|of|now|today|"
                      r"again|when|because|as|from|or|enough|right|until|huh|too|here|there|already|tonight|if|she|he|like|after|while)\b))")
_CAST_AR = str.maketrans(dict({a: b for group, b in (("شصزثظذ", "س"), ("ط", "ت"), ("پ", "ب"), ("ڤ", "ف"), ("قجغخ", "ك"), ("ض", "د"), ("ح", "ه")) for a in group}, **dict.fromkeys("اأإآويىةءؤئع")))


def _cast_bones(name):
    """حروف الاسم الساكنة بالعربية: Aiko وأيكو ← «ك»."""
    if name in _CAST_BONES:
        return _CAST_BONES[name]
    out, low = "", name.lower()
    while low:
        rx, ar = next((x for x in _CAST_LAT if re.match(x[0], low)), ("", ""))
        n = re.match(rx, low).end() if rx else 1
        out, low = out + ar, low[n:]
    return _CAST_BONES.setdefault(name, re.sub(r"(.)\1+", r"\1", out))


def _cast_same(name, word):
    a, b = _cast_bones(name), re.sub(r"(.)\1+", r"\1", word.translate(_CAST_AR))
    return a == b or len(a) > 1 and (a.rstrip("ه") == b.rstrip("ه") or len(a) == len(b) > 2 and sum(x != y for x, y in zip(a, b)) == 1)


def cast_learn(texts):
    """{الاسم: f أو m} من نصوص اللعبة: كم مرة جاء she أو he مع الاسم وحده في سطر. الاسم الذي يُكتب أيضاً كلمة عادية (water) يُترك."""
    seen, low, high, his = {}, collections.Counter(), collections.Counter(), {}
    for t in paced(texts):
        if not isinstance(t, str) or len(t) > 600:
            continue
        low.update(re.findall(r"\b[a-z]{3,}\b", t))
        high.update(re.findall(r"\b[A-Z][a-z]{2,}\b", t))
        one = re.match(r"\W*([A-Z][a-z]{2,}) [a-z]", t)
        if one and bool(re.search(r"\bhis\b", t)) != bool(re.search(r"\bher\b", t)):  # فاعل السطر وضمير الملك فيه: دليل مضاد إن خالف
            his.setdefault(one.group(1), []).append("m" if " his" in t else "f")
        f, m = len(re.findall(r"\b(?:she|herself)\b", t, re.I)), len(re.findall(r"\b(?:he|himself)\b", t, re.I))
        if bool(f) == bool(m):
            continue
        names = {n for n in re.findall(r"\b[A-Z][a-z]{2,}\b", t) if n not in _CAST_NOT}
        names = {n for n in names if re.search(r"(?:[a-z,;] |^\W*)%s\b" % n, t)}
        if len(names) == 1:
            seen.setdefault(names.pop(), []).append("f" if f else "m")
    out = {}
    for n, got in seen.items():
        f = got.count("f")
        m = len(got) - f
        if low[n.lower()] * 20 < high[n] and max(f, m) >= 4 and max(f, m) >= 5 * min(f, m):
            g, own = "f" if f > m else "m", his.get(n, ())
            if len(own) < 3 or own.count(g) * 2 >= len(own):
                out[n] = g
    return out


def _cast_verb(word, who, past):
    """الفعل بصيغة who، أو None إن لم يكن فعلاً يُعرف أو كان صحيحاً."""
    m = re.fullmatch(r"([وف]?)(س?)([يت])([ء-ي]{2,})", word)
    if m and not _CAST_NOUN.fullmatch(word) and not _CAST_STOP.fullmatch(m.group(3) + m.group(4)) and not (m.group(3) == "ت" and _CAST_MASDAR.fullmatch(m.group(3) + m.group(4))):
        right = "ت" if who == "f" else "ي"
        core = m.group(3) + m.group(4)
        if m.group(3) != right and not (core in _CAST_TA or core in _CAST_BACK or core[-1] == "ت" and core[:-1] in _CAST_TA) and not (past and m.group(3) == "ت" and not m.group(2)):
            return m.group(1) + m.group(2) + right + m.group(4)
    m = re.fullmatch(r"([وف]?)([ء-ي]{2,})", word)
    if past and m:
        to = (_CAST_ENDS.get(m.group(2)) or (m.group(2) + "ت" if m.group(2) in _CAST_DID else None)) if who == "f" else _CAST_BACK.get(m.group(2))
        return m.group(1) + to if to else None
    return None


def _cast_line(src, tr, cast, people=()):
    tr = _cast_adj(src, tr, cast)
    got = _CAST_SUBJ.match(src)
    who = got and ({"She": "f", "He": "m"}.get(got.group(1)) or cast.get(got.group(2)))
    if not who:
        return tr
    past, more = bool(re.fullmatch(_CAST_PAST, got.group(3))), len(re.findall(r"(?:\band|,|\bthen) (?:then )?%s(?:%s|[a-z]{2,}s)\b" % (_CAST_ADV, _CAST_PAST), src))
    if re.search(r"\b(?:she|he|they|i)\b", src[got.end():], re.I):
        more = 0
    was, tr = tr, _cast_act(tr, who, got.group(2), past, more, people)
    if tr != was and not re.search(r"\b(?:he|his|him)\b" if who == "f" else r"\b(?:she|hers?)\b", src, re.I):  # «وهو يلوح»، «دون أن ينظر»: الفاعل نفسه
        tr = _CAST_WHILE.sub(lambda m: (("وهي " if who == "f" else "وهو ") if m.group(1).startswith("وه") else m.group(1)) + (_cast_verb(m.group(2), who, False) or m.group(2)), tr)
    return tr


def _cast_adj(src, tr, cast):
    """«Lena is excited» ← «لينا متحمسة»، وما ربطها بالاسم («كانت لينا»). لا يُمس إن سبق الوصفَ اسم آخر («شعرت بفخر غريب»)."""
    got = _CAST_BE.match(src)
    who = got and ({"She": "f", "He": "m"}.get(got.group(1)) or cast.get(got.group(2)))
    return _cast_trait(tr, who, got.group(2)) if who else tr


def _cast_trait(tr, who, name=None):
    words, edits, hit, named = list(re.finditer(r"[ء-ي\u064b-\u0652]+", tr)), {}, False, not name
    for i, w in enumerate(words[:8]):
        x = re.sub("[\u064b-\u0652]", "", w.group(0))
        y = x[1:] if hit and x[0] == "و" and x not in _CAST_ADJ and x[:-1] not in _CAST_ADJ else x
        if not hit and x in _CAST_LINK:
            to = _CAST_TWIN.get(x) if who == "f" else _CAST_UNTWIN.get(x)
            if to and not (re.fullmatch("[يت]بدو|بدا|بدت", x) and tr[w.end():].startswith((" أن", " ان", " وكأن", " كأن"))):  # «يبدو أنها»: بلا فاعل
                edits[i] = to
            continue
        if not named and _cast_same(name, x):
            named = True
            continue
        base = next((b for b in (y, y[:-1]) if b in _CAST_ADJ), None) if named else None
        if base and y in (base, base + "ا", base + "ة"):
            hit = True
            if (y == base + "ة") != (who == "f"):
                edits[i] = x[:len(x) - len(y)] + base + ("ة" if who == "f" else "ا" if y.endswith("ا") else "")
            continue
        break
    if not hit:
        return tr
    for i in sorted(edits, reverse=True):
        tr = tr[:words[i].start()] + edits[i] + tr[words[i].end():]
    return tr


def _cast_act(tr, who, name, past, more, people=()):
    """أول فعل في السطر وما عُطف عليه (more) بجنس who. name: اسم الفاعل كما في الأصل، أو None لـ She وHe."""
    words = list(re.finditer(r"[ء-ي\u064b-\u0652]+", tr))
    plain = [re.sub("[\u064b-\u0652]", "", w.group(0)) for w in words[:5]]
    if len(plain) < 2 or re.search(r"[A-Za-z]", tr[:words[0].start()].replace("{", "").split("}")[-1]):
        return tr
    at, edits = None, {}
    if name:
        at = 1 if _cast_same(name, plain[0]) else 0 if _cast_same(name, plain[1]) else None
    elif plain[0] in _CAST_IS:
        at = 1
    else:
        at = 0
    while at is not None and at < len(plain) - 1 and plain[at] in _CAST_SKIP:
        at += 1
    if at is None or at >= len(plain):
        return tr
    # بلا فاعل ظاهر («يجعلها سعيدة»، «يبتسم الرجل»): الفاعل قد يكون ما بعد الفعل
    if not name and at == 0 and (plain[0].endswith(("ها", "ه", "هم", "ني", "ك")) or plain[1].endswith(("ها", "ه")) or re.match(r"(?:ال|ل?كل|هذ|صوت|قلب|وجه|عين|جسد|شعر)", plain[1])):
        return tr
    if re.fullmatch(r"[وف]?(?:كانت?|[يت]كن|[يت]كون|[يت]زال)", plain[at]) and at + 1 < len(plain) and re.match(r"(?:لدي|علي|ل(?:ه|ها|هم|نا|ك|ي)$|هناك|من|عند|في|ذلك|هذ|كل|ه[وي]$)" if name else "", plain[at + 1]):
        return tr   # «كان لديها عمل»: الفاعل هو العمل
    if not name and any(_cast_same(n, w) for n in people for w in plain[at + 1:at + 2] if len(w) > 2):
        return tr   # «كان أندراس» مكان «He was»: الفاعل مسمّى
    new = _cast_verb(plain[at], who, past)
    if not new:
        return tr
    edits[at] = new
    if not name and _CAST_IS.get(plain[0], who) != who:
        if plain[0] not in ("هي", "هو"):
            return tr
        edits[0] = "هي" if who == "f" else "هو"
    if more:
        for i in range(at + 1, len(words)):
            w = re.sub("[\u064b-\u0652]", "", words[i].group(0))
            if more and w.startswith("و") and len(w) > 4:
                to = _cast_verb(w, who, past)
                if to:
                    edits[i] = to
                    more -= 1
    for i in sorted(edits, reverse=True):
        tr = tr[:words[i].start()] + edits[i] + tr[words[i].end():]
    return tr


def cast_fix(src, tr, cast):
    """فعل الشخصية بجنسها في كل جملة من السطر، إن تساوى عدد الجمل في الأصل والترجمة، وإلا في أولها."""
    if not isinstance(src, str) or not isinstance(tr, str) or not has_arabic(tr) or not re.search(r"[A-Z]", src):
        return tr
    a, b = _CAST_CUT.split(src), _CAST_CUT.split(tr)
    seps = _CAST_CUT.findall(tr)
    n = len(a) if len(a) == len(b) < 6 else 1
    people = set(re.findall(r"\b[A-Z][a-z]{2,}\b", src)) - _CAST_NOT
    b[:n] = [_cast_line(x, y, cast, people) for x, y in zip(a[:n], b[:n])]
    return "".join(x + y for x, y in zip(b, seps + [""]))


def cast_repair(mem, mine=None, cast=None):
    """يصحح جنس فعل الشخصيات في ترجمات لعبة واحدة في مكانها، إلا ما كتبه اللاعب بيده. يعيد {النص: ترجمته الجديدة}."""
    cast, fixed = cast_learn(mem) if cast is None else cast, {}
    for k, v in paced(mem.items()):
        new = cast_fix(k, v, cast)
        if new != v and (mine or {}).get(k) != v:
            fixed[k] = new
    mem.update(fixed)
    return fixed
