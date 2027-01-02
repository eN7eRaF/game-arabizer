# @arabizer-part indent=0
# ===================== الأرقام الرومانية في آخر العناوين: Fishing I ← «صيد السمك 1» لا «صيد السمك أنا» =====================
# المترجم يقرأ كل عنوان وحده: I «أنا»، وII «٢» أو «الثاني» أو II، فتخرج السلسلة الواحدة بأشكال مختلفة. كلها تُكتب 1 و2 و3.
_ROMAN = {r: i + 1 for i, r in enumerate("I II III IV V VI VII VIII IX X XI XII XIII XIV XV".split())}
_ROMAN_SRC = re.compile(r"(?:(.*?[^\s:–-])(?: | ?[-–:] ?))?(%s)([ .:!)\]]*)" % "|".join(sorted(_ROMAN, key=len, reverse=True)))
_ROMAN_ORD = ("أول|أولى|واحد", "ثاني|ثانية|ثان", "ثالث|ثالثة", "رابع|رابعة", "خامس|خامسة", "سادس|سادسة", "سابع|سابعة", "ثامن|ثامنة", "تاسع|تاسعة", "عاشر|عاشرة")
# I ضمير بعد هذه («Neither am I»، «You and I»)، أو في كلام قُطع سطره («Mother I»)
_ROMAN_ME = re.compile(r"(?:^|.*[\s'’])(?:i|am|was|were|are|is|do|does|did|have|has|had|can|could|will|would|shall|should|may|might|must|need|dare|\w+n['’]t|cant|dont|wont|didnt|and|or|nor|than|as|but|if|that|what|when|where|"
                       r"how|who|whom|why|which|like|so|then|yes|no|not|now|because|only|also|just|even|till|until|since|once|while|though|although|unless|whether|before|after|maybe|perhaps|please|sorry|"
                       r"here|there|this|these|those|it|you|he|she|we|they|me|him|her|them|us|all|ever|never|always|today|yesterday|tomorrow|tonight|sometimes|someday|everything|something|nothing|anything|"
                       r"oh|ah|uh|um|hey|well|okay|ok|god|sir|mother|father|mom|mum|dad|mommy|daddy|master|mistress|know|think|hope|believe|say|said|guess|means?|sure|thing|one|first|time|way|man|guys?)", re.I)
# «الجزء الأول» و«الملك التاسع» بالكلمة صحيحان
_ROMAN_WORD = re.compile(r"(?:.*[\s:–-])?(?:part|chapter|volume|vol\.?|act|episode|book|scene|season|world war|war|(?:king|queen|emperor|empress|pope|prince|princess|lord|lady|duke|sir|tsar|czar)(?: [\w'’-]+){0,3}|"
                         r"henry|louis|george|charles|edward|james|richard|william|elizabeth|nicholas|alexander|philip|napoleon|ramses|catherine|frederick|peter|john paul|leo|pius)", re.I)
_ROMAN_SMALL = re.compile(r"(?:of|the|and|with|in|to|a|an|on|for|at|by|from|or|vs\.?|de|la|&|\W*\d+\W*)")
_ROMAN_CUT = re.compile(r"[.!?…,;\"“”█\n]")


def _roman_read(src):
    """(العنوان، الرقم الروماني) لنص آخره رقم روماني بعد عنوان، أو رقم وحده («II»). غيره None."""
    got = _ROMAN_SRC.fullmatch(src) if isinstance(src, str) and len(src) < 80 else None
    if not got:
        return None
    base = got.group(1) or ""
    if _ROMAN_CUT.search(base) or base and not re.search("[A-Za-z]", base) or got.group(2) == "I" and ".." in got.group(3):   # «I-I...»
        return None
    return base, got.group(2)


def _roman_title(base, num):
    """عنوان بلا شك ولو لم تُعرف بقية سلسلته: كلماته بحروف كبيرة. V وX حرفان أيضاً («D-Pad X»)، فلا يكفيهما هذا."""
    words = re.sub(r"[\[({<][^\])}>]*[\])}>]", " ", base).split()
    return num not in ("V", "X") and bool(words) and all(w[:1].isupper() or not w[:1].isalpha() or _ROMAN_SMALL.fullmatch(w) for w in words) and not _ROMAN_SMALL.fullmatch(words[-1])


def roman_fix(src, tr, series=False):
    """رقم العنوان 1 و2 و3 مكان «أنا» و«٢» و«الثالث» وIII. series: في اللعبة بقية السلسلة (Fishing II)، فالأول رقم لا ضمير."""
    got = _roman_read(src) if isinstance(tr, str) and "\n" not in tr else None
    if not got or not tr:
        return tr
    base, num = got
    n = _ROMAN[num]
    if not base:
        if num == "I" and not series:   # قد يكون زراً في لوحة المفاتيح
            return re.sub(r"^(?:أنا|انا|أنا)$", "I", tr)
        if num in ("V", "X") and not series:
            return tr
    elif not series and (num == "I" and _ROMAN_ME.fullmatch(base) or not _roman_title(base, num)):
        return tr
    words = _ROMAN_ORD[n - 1] if n <= 10 else None
    digits = "%d|%s" % (n, str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")))
    tail = re.search(r"(?:(?<=[ء-ي\u064b-\u0652])|^|[\s:–-]+)(?:(?:رقم )?(?:%s)|%s%s)([\s.:!)\]]*)$"
                     % (digits, num, "|[أا]نا|آي|إ" if n == 1 else ""), tr)
    said = re.search(r"(?:^|[\s:–-]+)(?:ال)?(?:%s)[\u064b-\u0652]*ا?[\u064b-\u0652]*([\s.:!)\]]*)$" % words, tr) if words else None
    if said and not _ROMAN_WORD.fullmatch(base):
        tail = said
    if tail:
        head = tr[:tail.start()]
        if base and not has_arabic(head):
            return tr
        return head + (re.match(r"\s*[:–-]\s*", tr[tail.start():]) or re.match(" ?", " ")).group(0) * bool(head) + str(n) + tail.group(1)
    if not base or not series or said or re.search(r"[0-9٠-٩⟦⟧]", tr) or not has_arabic(tr) or words and re.search(r"(?<![ء-ي])(?:ال)?(?:%s)ا?(?![ء-ي])" % words, tr):
        return tr
    end = re.search(r"[\s.:!)\]]*$", tr).start()
    return tr[:end] + " %d" % n + tr[end:]   # ضاع الرقم كله


def roman_repair(mem, mine=None):
    """سلاسل لعبة واحدة: Fishing I وFishing II معاً في ذاكرتها. يعيد {النص: ترجمته الجديدة}."""
    sets, fixed = {}, {}
    for k, v in paced(mem.items()):
        got = _roman_read(k) if k[-1:] in "IVX.:!)] " else None
        if got and isinstance(v, str):
            sets.setdefault(got[0].lower(), {}).setdefault(got[1], []).append(k)
    for nums in sets.values():
        if len(nums) > 1 and ("II" in nums or "III" in nums):
            for k in (k for ks in nums.values() for k in ks):
                new = roman_fix(k, mem[k], True)
                if new != mem[k] and (mine or {}).get(k) != mem[k]:
                    fixed[k] = new
    mem.update(fixed)
    return fixed
