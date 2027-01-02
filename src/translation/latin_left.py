# @arabizer-part indent=0
# ===================== ما بقي لاتينياً وتُعرف كتابته من اللعبة: اسم مركب، وشخصية، وأمر، وعنصر، وترجمة معها أصلها =====================
# «وMetalGreymon» واللعبة تكتب Greymon «جريمون» ← «وميتال جريمون». و«أمر Talk» وزره «تكلم» ← «أمر «تكلم»».
_CAMEL_NAME = re.compile(r"\b((?:[A-Z][a-z]+){1,2})([A-Z][a-z]{3,})\b")
_CAMEL_HEAD = {"War": "وار", "Were": "وير", "Metal": "ميتال", "Skull": "سكال", "Marine": "مارين", "Mega": "ميغا", "Jewel": "جويل", "Bancho": "بانشو", "Black": "بلاك", "Giga": "غيغا",
               "Dark": "دارك", "Holy": "هولي", "Blue": "بلو", "Red": "ريد", "White": "وايت", "King": "كينغ", "Lady": "ليدي", "Shadow": "شادو", "Fire": "فاير", "Ice": "آيس", "Iron": "آيرون"}
_TWICE = re.compile(r"^\s*\(?\s*([^()A-Za-z]*[ء-ي][^()A-Za-z]*?)\s*\)?\s*\(([^()]*[A-Za-z]{2}[^()]*)\)\s*$")
_ORDER_LEFT = re.compile(r"((?<![ء-ي])[ولب]?(?:أمر|الأمر|زر|خيار)) [\"“«]?([A-Z][a-z]{2,})[\"”»]?(?![A-Za-z]| [A-Z])")
_ELEMENT_SRC = re.compile(r"\b(?:Light|Dark)(?: and (?:Light|Dark))? (?:[Dd]amage|[Aa]ttacks?|[Ss]kills?|[Ee]lement\w*|[Mm]agic|[Rr]esist\w*)\b")
_ELEMENT_LEFT = re.compile(r"(?<![A-Za-z])(Light|Dark)(?! ?[A-Za-z])")


def twice_fix(src, tr):
    """«كايتو؟ (Is that كايتو?)»: المترجم كتب الترجمة ثم أعاد الأصل بين قوسين."""
    m = _TWICE.match(tr) if src.strip()[:1] == "(" and src.strip()[-1:] == ")" and src.count("(") == 1 else None
    return "(%s)" % m.group(1).strip() if m else tr


def element_fix(src, tr):
    """«هجمات Dark» ← «هجمات الظلام»، في شرح مهارة وحده."""
    if not _ELEMENT_LEFT.search(tr) or not _ELEMENT_SRC.search(src):
        return tr
    tr = _ELEMENT_LEFT.sub(lambda m: {"Light": "الضوء", "Dark": "الظلام"}[m.group(1)], re.sub(r"\b(Light|Dark) and (Light|Dark)\b", r"\1 و\2", tr))
    return re.sub(r"(?<![ء-ي])و (?=ال(?:ضوء|ظلام)(?![ء-ي]))", "و", tr)


def latin_fix(src, tr):
    return element_fix(src, twice_fix(src, tr)) if isinstance(tr, str) and isinstance(src, str) and re.search("[A-Za-z]{2}", tr) else tr


_COLOR_EMPTY = re.compile(r"((?:[ء-ي]+ ){0,3}[ء-ي]+)(\s*)(<color=[^<>]*>)\s*(</color>)")


def color_filled(src, tr):
    """«غرفة الموسيقى<color></color>»: المترجم أخرج الكلمة من لونها، فتعود إليه بعدد كلماتها في الأصل."""
    m = _COLOR_EMPTY.search(tr) if "<color" in tr else None
    said = re.findall(r"<color=[^<>]*>([^<>]*)</color>", src) if m else ()
    if len(said) != 1 or not said[0].strip():
        return tr
    words = m.group(1).split(" ")
    n = min(len(words), len(said[0].split()))
    return tr[:m.start()] + " ".join(words[:-n] + [m.group(3) + " ".join(words[-n:]) + m.group(4)]) + (m.group(2) if tr[m.end():m.end() + 1] not in "،.؟!" else "") + tr[m.end():]


def latin_name(name, mem):
    """كتابة الاسم بالعربية كما في اللعبة: سطر فيه الاسم وحده، أو آخر اسم مركب معروف فيها. None إن لم تُعرف."""
    own = mem.get(name)
    if isinstance(own, str) and not _cast_bones(name) and re.fullmatch("[اأإآويىةعئؤء]{2,7}", own.strip()):   # Aoi «آوي»: كله حروف علة
        return own.strip()
    if isinstance(own, str) and re.fullmatch(r"[ء-ي]{2,14}", own.strip()) and _cast_bones(name) and re.sub(r"(.)\1+", r"\1", own.strip().translate(_CAST_AR)).rstrip("ه") == _cast_bones(name).rstrip("ه"):
        return own.strip()
    m = _CAMEL_NAME.fullmatch(name)
    if not m or name in _LEFT_KEEP:
        return None
    tail = latin_name(m.group(2), mem)
    return " ".join([_CAMEL_HEAD.get(w) or english_name(w) for w in re.findall("[A-Z][a-z]+", m.group(1))] + [tail]) if tail else None


def latin_repair(mem, mine=None):
    """يصحح ما بقي لاتينياً في ترجمات لعبة واحدة، إلا ما كتبه اللاعب. يعيد {النص: ترجمته الجديدة}."""
    known, fixed = {}, {}
    vowels = {k: v.strip() for k, v in mem.items() if isinstance(k, str) and isinstance(v, str) and re.fullmatch("[A-Z][a-z]{1,5}", k) and not _cast_bones(k)
              and len(re.sub("[^aeiou]", "", k.lower())) >= 2 and re.fullmatch("[اأإآويى]{2,7}", v.strip())}
    same = str.maketrans("أإآى", "اااي")

    def spelled(src, tr):
        """«اوي» و«أوي» ← «آوي» كما تكتبه اللعبة: اسم كله حروف علة لا تعرفه name_forms."""
        for n, ar in vowels.items():
            if n in src and re.search(r"\b%s\b" % n, src):
                tr = re.sub(r"(?<![ء-ي])([وف]?[لب]?)([اأإآويى]{2,7})(?![ء-ي])", lambda m: m.group(1) + ar if m.group(2).translate(same) == ar.translate(same) else m.group(0), tr)
        return tr

    def called(src, tr):
        """«Aoi. What do you…» ← «الهيئة العربية للتصنيع. ما…»: الاسم وحده في أول النص قُرئ اختصاراً."""
        a, b = re.match(r"\W*([A-Z][a-z]{2,})(?=[.!?…])", src), re.match(r"\W*([ء-ي]+(?: [ء-ي]+){1,5})(?=[.!؟?…])", tr)
        ar = name_of(a.group(1)) if a and b else None
        return tr[:b.start(1)] + ar + tr[b.end(1):] if ar and ar not in tr and len(b.group(1).split()) > len(ar.split()) else tr

    def name_of(n):
        if n not in known:
            known[n] = None if n.lower() in _PLAIN_WORDS or n in _LEFT_KEEP else latin_name(n, mem)
        return known[n]

    def order(m):
        ar = KNOWN_UI.get(m.group(2)) or mem.get(m.group(2))
        return "%s «%s»" % (m.group(1), ar.strip(" .")) if isinstance(ar, str) and re.fullmatch("[ء-ي ]{2,20}", ar.strip(" .")) else m.group(0)
    for k, v in paced(mem.items()):
        if not isinstance(k, str) or not isinstance(v, str) or not has_arabic(v) or (mine or {}).get(k) == v:
            continue
        new = v if k in vowels else spelled(k, called(k, v))
        if not re.search("[A-Z][a-z]{2}|<color", new):
            if new != v:
                fixed[k] = new
            continue
        new = color_filled(k, new)
        new = _ORDER_LEFT.sub(lambda m: order(m) if m.group(2) in k else m.group(0), new)
        put = {n: name_of(n) for n in set(re.findall(r"(?<![A-Za-z])[A-Z][A-Za-z]{2,}", new)) if n in k}
        for n, ar in put.items():
            if ar:
                new = re.sub(r"(?<![ء-ي])([وف]?[لبك])ـ ?(?=%s)" % n, r"\1", new)
                new = re.sub(_LEFT_NAME % re.escape(n), ar, new)
        if new != v:
            fixed[k] = new
    mem.update(fixed)
    return fixed
