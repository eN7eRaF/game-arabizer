# @arabizer-part indent=0
# ---------------- أسماء الشخصيات اليابانية (romaji): تُكتب بالحروف العربية بدل ترجمتها ----------------
# مثال: «AOI» كانت تُترجم «الهيئة العربية للتصنيع»، و«Takuma Momozuka» إلى كلام لا معنى له
_ROMAJI_RE = re.compile(r"^(?:(?:sh|ch|ts|[kgsztdnhbpmyrwfj]y?)?[aiueo]|n(?![aiueoy]))+$", re.I)
_NAME_ACRONYMS = set("HP MP SP TP AP BP EP XP EXP ATK DEF INT AGI DEX LUK LUC STR VIT MND SPD ACC EVA CRT LV LVL "
                     "NPC OK NEW BGM SE UI PC CPU GPU AI ID KO TV DLC FAQ".split())
_ROMAJI_ENGLISH = set("""data name note time game home make take tone rope ride side wide hide bike mine fine line
nine wine dine pine kite site bite more sore core bore tore wore zone done gone bone none cone hope rose nose pose
dose rate gate late date mate fate save wave cave gave have move rude tube cute mute use fame same came lame tame
safe sane cane mane pane wane bane yoke joke poke woke sumo tuna area idea yoga karate menu tofu sake sushi banana
umami emoji anime manga ninja samurai tokyo osaka japan hawaii fire hero zero pure sure cure tire wire hire dire
mire sire tune rune dune june nuke duke puke fume dome pope mope nope cope robe lobe tube cube nude dude mule rule
yule fuse muse ruse hone wake bake fake lake rake kate sale tale bale male pale dare care fare hare mare rare ware
bare lane mite tide bide rice dice mice nice vote tote rote mote hose tome bore gore pore yore mere here were
tomato potato karaoke kimono bonus genre minute music humane obese ozone opera mama papa nana baby bare
homemade remote resume retire refine define demise derive desire domino hurricane hyena kimono""".split())
# كلمات إنجليزية شائعة شكلها مقاطع يابانية (You/Are/One/Open/Women): ليست أسماء. «YOU» في لوحة المتحدث كانت تُحفظ
# اسماً فتُكتب «يو» في كل جملة فيها You. (أشيع كلمات الإنجليزية من wordfreq بهذا الشكل، عدا أسماء يابانية شائعة)
_ROMAJI_ENGLISH |= set("""
aaa aaron abandon abe abide abu abuse ada adobe adore again age agenda ago aha aide aka akin amanda amazon
amen amino ana animation anime anita ann anna anne annie antenna anti anton antonio anyone apache api arabia
arabian are area arena ari arise arizona arose ashore asia asian aside ate audi audio audition aura aurora
auto automation awake aware awe awesome aye baba babe baden bae bake ban banana bare baron base basin baton
bean beaten beau bee been before began begin begun ben benjamin benson beside beta beware biden bike bikini
bin binge bingo bio bite bohemian bon bone bonnie boo boogie booze bore bowen bowie buchanan bun bureau bye
cha chain chan change chase cheese chen chennai chi chin china chinese choi choke choose chose chosen chu
dakota damage dame damien damon dan dana dante dare data database date dean debate dee defense define definite
definition dementia demise demo demon den denise dense deposition desire detention diana diane die diego dime
dimension din dire disease doe doin domain dome dominate domination dominion don donate donation done donna
doo dope dosage dose dozen dubai dude due duke dundee dungeon dunn dunno duo duration dye ease eaten echo eden
edison edition ego emotion endure engage engine ensure entire epa episode era erase erie erin erosion eugene
euro europa europe european eye faa fade fake fame famine fan fare fashion fate fatigue fauna feature
federation fee feminine fifa figure fiji fin fine finite finn fiona fire foe footage fore foreman foundation
fountain fun fuse fusion future fyi gaga gain game garage gate gauge gaza gaze gee gen gene generate
generation genome genre genuine geo gin gina goin gone gonna goose gore guarantee guide guinea gun gunfire
guru hague haha hahaha hai haiti han hanna hansen hanson hare hate hawaii hawaiian headache hee hen henri here
herein heritage hero heroin heroine hesitate hesitation hide hike hindi hindu hire hogan homage home homemade
homo hon honda hope horizon hose house howe huge hugo human humane humanitarian hungarian ian idaho idea ieee
iii image imagination imagine imo inauguration india indian indiana indie indonesia indonesian infinite info
initiate initiation inmate inn insane inside intake intense intention intimate into intuition ion iowa ira
iran iranian irene iron isa iso jade jaime jake jamie jan jane janeiro japan japanese jason jean jedi jen
jenna jensen jerome jin joan joanna joe join joke jon jose joshua juan june kane kangaroo kanye kara karachi
karate karen kate katie keen kenya kenyan kin kinda kite kobe korea korean machine madame made madison madonna
mae mafia magazine maiden main maine maintain make mama man manage mandarin mandate manga mango mann mansion
mao mare maria marie marijuana marina marine mario marion maritime mason mate mature maya mayo maze mean
meantime measure media median mediation meditation mega megan meme memo men mention menu mere mesa meta mia
miami michigan mike min mine mini miniature minimize minnesota minute miranda misuse mitigate mode moderate
modi moe mon mona mono monroe montana monte moon moore moose more moron motion mountain mourinho mouse muse
mutation mute nairobi name naomi nasa nate nation nationwide nato nature nausea nazi nba negotiate negotiation
neo neon niagara niche nigeria nigerian nike nina nine nineteen ninja nintendo node noise nokia nominate
nomination nominee non none nonsense noon nope nora nose note notion noun nsa nude nun obama obese ohio omaha
omega one onion ontario onto open opera operate operation opinion orange ore oregon orientation origin osaka
outside owe owen pagan page paige pain pan panama panda papa para parachute parade paradise parasite pause pea
pee pen penguin penn pension pentagon peru pete petition piano pie pigeon pike pin pine pipe pirate poe poison
poke pokemon poo pope pose position potato pun pure putin radiation radio rage rain raise ran range rape rare
rate ratio reagan reason referee refuge refugee refuse regain regeneration regime regina region remain remake
remote reno reputation reside residue resin resume retain retention retire reunion richie ride ripe rise risen
rita rite robe robin robinson rode rogue roma roman romania romanian rome romeo ron ronnie rookie rope rosa
rose rosie rotate rotation rouge route routine rude rue ruin run ryan rye sabotage safari safe saga sage sake
same samurai san sane sanitation santa santiago sara sasha satan satire saudi sausage sayin sea sean seaside
season sedan see seen seize seizure semi sen senate sensation sense seo separate separation serena sewage
shade shake shaken shame shane shannon shape share sharon shaun she shine shoe shore side siege simon simone
sin singapore site situation size soda sofa sofia some someone sometime son sonia soo soon sore sudan sue
suite sun sunrise sunshine sure susan sushi suzanne tae tai taiwan take taken tame tan tango tanzania tape
tara tate tea tease tee teen teenage ten tense tension tenure teresa tibetan tide tie time tin tina tire titan
toe token tokyo tomato ton tone tongue toni too tore toronto toyota tsunami tube tuition tuna tune tunisia uae
uefa uganda unaware undo uni union unite unsafe unseen unsure unto upon urine usa usage use wade wage wagon
wake wan wanna ware warehouse watson weapon wee were wide wife wifi wii wiki wikipedia win wine wipe wire wise
woke woman women won woo wooden wore yahoo yan yankee yea yemen yen yoga you youre youtube yuan yuri zen zero
zoe zone zoo
""".split())

_RJ_CONS = [("sh", "ش"), ("ch", "تش"), ("ts", "تس"), ("ky", "كي"), ("gy", "غي"), ("ny", "ني"), ("hy", "هي"),
            ("my", "مي"), ("ry", "ري"), ("by", "بي"), ("py", "بي"), ("j", "ج"), ("k", "ك"), ("g", "غ"), ("s", "س"),
            ("z", "ز"), ("t", "ت"), ("d", "د"), ("n", "ن"), ("h", "ه"), ("b", "ب"), ("p", "ب"), ("m", "م"), ("y", "ي"),
            ("r", "ر"), ("w", "و"), ("f", "ف")]
_RJ_VOW = {"a": "ا", "i": "ي", "u": "و", "e": "ي", "o": "و"}
_RJ_VOW0 = {"a": "آ", "i": "إي", "u": "أو", "e": "إي", "o": "أو"}


def _romaji_word(w):
    w = re.sub(r"([aiueo])\1", r"\1", w.lower()).replace("ou", "o").replace("uu", "u")
    out, i, first = [], 0, True
    while i < len(w):
        for a, b in _RJ_CONS:
            if w.startswith(a, i):
                out.append(b)
                i += len(a)
                first = False
                break
        else:
            c = w[i]
            if c in _RJ_VOW:
                out.append(_RJ_VOW0[c] if first else ("ئ" + _RJ_VOW[c][1:] if False else _RJ_VOW[c]))
                first = False
            i += 1
    return "".join(out)


def looks_like_name(s):
    """اسم ياباني مكتوب بالحروف اللاتينية: كلمة بأحرف كبيرة مثل AOI/TAKUMA، أو كلمتان/ثلاث كل منها بحرف كبير."""
    t = (s or "").strip()
    if not t or len(t) > 32 or KNOWN_UI.get(t):
        return False
    words = t.split()
    if not 1 <= len(words) <= 3 or not all(w.isalpha() and w.isascii() for w in words) or all(map(is_sound, words)):
        return False
    if any(w.upper() in _NAME_ACRONYMS or w.lower() in _ROMAJI_ENGLISH or len(w) < 3 for w in words):
        return False
    if not all(_ROMAJI_RE.match(w) for w in words):
        return False
    if len(words) == 1:
        return t.isupper()  # كلمة واحدة: فقط إن كانت بأحرف كبيرة (لوحة اسم المتحدث)
    return all(w[0].isupper() for w in words)


def _name_candidate(s):
    """كلمة مفردة شكلها اسم ياباني (Aoi، Saki) لكنها ليست مؤكدة: نحكم بعد رؤية الترجمة."""
    t = (s or "").strip()
    return (t.isalpha() and t.isascii() and 3 <= len(t) <= 12 and t[0].isupper() and not KNOWN_UI.get(t)
            and t.upper() not in _NAME_ACRONYMS and t.lower() not in _ROMAJI_ENGLISH and bool(_ROMAJI_RE.match(t)) and not is_sound(t))


def box_name(n, saved):
    """اسم صندوق المتحدث بالعربية. اسم وحده عند Google كلمة («Rio» ← «نهر»)، وهنا موضع اسم بلا شك: يُكتب بحروفه إن كان
    شكله اسماً، إلا إن كان المحفوظ كتابةً قريبة له (القاموس أو اللاعب)."""
    if not n.split() or not (looks_like_name(n) or all(map(_name_candidate, n.split()))):
        return saved
    ar = learned_names().get(n) or name_translit(n)
    return saved if saved and _form_near(saved, ar) >= 0.8 else ar


_LEARNED = [None]  # الأسماء التي اكتُشفت (Aoi → آوي): تثبت في كل جملة تذكرها لاحقاً (Aoi's، Aoi!، AOI)


def _learned_path():
    return os.path.join(CACHE_DIR, "names", "_learned.json")


def _english_name(en):
    """اسم محفوظ كل كلماته إنجليزية شائعة (YOU، Are You): حُفظ خطأً في إصدارات قديمة."""
    return all(w.lower() in _ROMAJI_ENGLISH for w in en.split())


def learned_names():
    if _LEARNED[0] is None:
        try:
            d = dict(json.load(open(_learned_path(), encoding="utf-8")))
        except Exception:  # noqa
            d = {}
        bad = [k for k in d if _english_name(k)]
        for k in bad:
            del d[k]
        if bad:
            try:
                json.dump(d, open(_learned_path(), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            except OSError:
                pass
        _LEARNED[0] = d
    return _LEARNED[0]


def english_as_name(src, tr, fmt=None):
    """ترجمة كتبت كلمة إنجليزية شائعة بحروفها كأنها اسم (You ← «يو»): تُعاد ترجمتها.
    fmt: شكل العربي في الترجمة المحفوظة (مثل الحروف المعالجة المعكوسة في ملفات XUnity)."""
    if not src or not tr or not has_arabic(tr):
        return False
    for w in set(re.findall(r"(?<![A-Za-z])[A-Za-z]{3,12}(?![A-Za-z])", src)):
        if w.lower() in _ROMAJI_ENGLISH and _ROMAJI_RE.match(w) and not is_sound(w):  # Haha ← «هاها» صوت لا اسم
            ar = name_translit(w)
            if re.search(r"(?<!\w)" + re.escape(fmt(ar) if fmt else ar) + r"(?!\w)", tr):
                return True
    return False


def learn_name(src):
    """يحفظ الاسم بأشكاله (Aoi / AOI) وكل كلمة منه، ليُكتب بالعربية داخل الجمل أيضاً."""
    d = learned_names()
    new = False
    words = (src or "").split()
    forms = [" ".join(words)] + (words if len(words) > 1 else [])
    for f in forms:
        if len(f) < 3 or _english_name(f):
            continue
        ar = name_translit(f)
        for v in {f, f.upper(), " ".join(w.capitalize() for w in f.split())}:
            if d.get(v) != ar:
                d[v] = ar
                new = True
    if new:
        try:
            os.makedirs(os.path.dirname(_learned_path()), exist_ok=True)
            json.dump(d, open(_learned_path(), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except OSError:
            pass


def names_wrong(src, tr):
    """هل في الجملة اسم معروف لم يُكتب بالعربية الصحيحة في ترجمتها؟ (فتُعاد ترجمتها)."""
    if not src or not tr:
        return False
    for en, ar in learned_names().items():
        if en in src and re.search(r"(?<!\w)" + re.escape(en) + r"(?!\w)", src) and ar not in tr:
            return True
    return False


_LATIN_WORD = re.compile(r"(?<![\w⟦])[A-Z][A-Za-z]{2,11}(?![\w⟧])")


def fix_latin_names(tr):
    """ترجمة عربية بقي فيها اسم ياباني بالحروف اللاتينية (… أن Shuuji هو …): نكتبه بالعربية ونحفظه."""
    if not tr or not has_arabic(tr) or not re.search(r"[A-Za-z]", tr):
        return tr

    def rep(m):
        w = m.group(0)
        if len(w) >= 4 and (_name_candidate(w) or (w.isupper() and looks_like_name(w))):
            learn_name(w)
            return name_translit(w)
        return w
    return _LATIN_WORD.sub(rep, tr)


_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_AR_L = "\u0621-\u0652"
_HALF_WORD = re.compile(r"(?<![A-Za-z%s])(?:[%s]+[A-Za-z]+|[A-Za-z]+[%s]+)[A-Za-z%s]*" % ((_AR_L,) * 4))


_HTML_ENT = re.compile(r"&(?:gt|lt|amp|quot|apos|nbsp|#39|#x27);")


def repair_translation(src, tr):
    """يصلح ما يفسده المترجم في شكل النص لا في معناه:
    - كلمة نصفها عربي ونصفها لاتيني («فrizz» عن Frizz): تُكتب كلمة الأصل كاملة بحروف عربية. كلمة لاتينية كاملة
      كما في الأصل بعد سابقة عربية («الـGPU») مقصودة وتبقى.
    - رموز صفحات الويب (&gt; مكان >) إن لم تكن في الأصل.
    - أرقام كتبتها اللعبة 0-9 وأعادها المترجم هندية: ترجع كما هي (رقم النسخة، و{0} في القوالب)."""
    if not tr or not isinstance(src, str):
        return tr
    tr = saved_fix(src, tr)
    if "&" in tr:
        tr = _HTML_ENT.sub(lambda m: m.group(0) if m.group(0) in src else html_unescape(m.group(0)).replace("\u00a0", " "), tr)
    if re.search("[0-9]", src) and not re.search("[٠-٩۰-۹]", src):
        tr = tr.translate(_AR_DIGITS)
    if not re.search("[A-Za-z]", tr) or not has_arabic(tr):
        return tr
    words = re.findall("[A-Za-z]+", src)

    def rep(m):
        latin = max(re.findall("[A-Za-z]+", m.group(0)), key=len)
        if latin in words:
            return m.group(0)
        low = latin.lower()
        for w in words:
            if w.lower().endswith(low) or w.lower().startswith(low):
                return name_translit(w)
        return m.group(0)
    return _HALF_WORD.sub(rep, tr)


_SPELL_VERB = re.compile(r"\b(?:mis)?spell(?:ed|ing|s)?\s+(?:it|out|that|this|your|my|his|her|the|their|correctly|right|wrong)\b"
                         r"|\b(?:you|to|i|we|can|how|is)\s+spell|\bspelling\b|\bletters?\b|\balphabet\b", re.I)


_WRONG_SPELL = re.compile("تهجئ(?=[ةات])|(?<![ء-ي])(?:ال)?(?:نوبات|إملاء)(?![ء-ي])")


def game_sense(src, tr):
    """كلمة لها في الألعاب معنى واحد، وأعطاها المترجم معناها الآخر. القياس على Google (2026-12-31): spells «نوبات»،
    وspell points «نقاط الإملاء»، وDraw your bow «ارسم القوس». ومن Loren: stamina/spell «التحمل/التهجئة»."""
    if not src or not tr:
        return tr
    if re.search(r"\bspells?\b", src, re.I) and not _SPELL_VERB.search(src):
        tr = _WRONG_SPELL.sub(lambda m: "تعويذ" if m.group(0) == "تهجئ" else (
            "ال" if m.group(0).startswith("ال") else "") + "تعويذات", tr)
    if re.search(r"\bdraw (?:your|my|his|her|the|a) (?:\w+ )?(?:bow|sword|blade|weapon|dagger)s?\b", src, re.I):
        tr = re.sub("(?<![ء-ي])ارسم(?![ء-ي])", "اسحب", tr)
    return tr


def fix_name_tr(src, tr):
    """يعيد كتابة الاسم بالحروف العربية إذا كان اسماً: مؤكداً (AOI، Takuma Momozuka)، أو كلمة مفردة شكلها اسم
    ياباني ترجمها المترجم إلى عدة كلمات (Aoi ← «الهيئة العربية للتصنيع») أو أبقاها لاتينية."""
    if looks_like_name(src):
        learn_name(src.strip())
        return name_translit(src)
    if tr and _name_candidate(src):
        w = tr.split()
        if len(w) >= 2 or not has_arabic(tr):
            learn_name(src.strip())
            return name_translit(src)
    return tr


def name_translit(s):
    return " ".join(_romaji_word(w) for w in (s or "").split())


_LINE_HANG = frozenset("""من في على إلى الى عن أن إن لا لم لن هل قد ما يا أو و ثم هذا هذه ذلك تلك كل بعض أي غير مثل بين عند مع منذ حتى
الذي التي الذين لكن لأن كما إذا لو سوف كان كانت ليس ليست لـ بـ أنا أنت هو هي نحن""".split())


def match_lines(src, tr):
    """إذا كان النص الأصلي مقسوماً على أسطر (\\n) والترجمة جاءت سطراً واحداً، نقسم الترجمة على نفس عدد الأسطر
    بأطوال متقاربة — وإلا خرج النص العربي عن صندوقه (اللعبة لا تلفّ النص بنفسها)."""
    if not src or not tr or not isinstance(tr, str):
        return tr
    sep = "\n" if "\n" in src else ("\\n" if "\\n" in src else None)
    if not sep:
        return tr
    k = src.count(sep) + 1
    if tr.count(sep) + 1 >= k or k > 8:
        return tr
    words = tr.replace(sep, " ").split()
    if len(words) < k:
        return tr
    total = sum(len(w) for w in words) + len(words) - 1
    target = total / float(k)
    lines, cur, done_len = [], [], 0
    for i, w in enumerate(words):
        cur.append(w)
        left_words = len(words) - i - 1
        left_lines = k - len(lines) - 1
        ln = len(" ".join(cur))
        if left_lines > 0 and (ln >= target * 0.95 or left_words <= left_lines - 1 + 1 and left_words == left_lines):
            if left_words >= left_lines:
                hang = []   # «دعنا نعود إلى / الصيد»: حرف الجر والنفي ينزلان مع كلمتهما
                while len(cur) > 1 and len(hang) < 2 and cur[-1] in _LINE_HANG:
                    hang.insert(0, cur.pop())
                lines.append(" ".join(cur))
                cur = hang
    if cur:
        lines.append(" ".join(cur))
    return sep.join(lines)


_PCT_VAR = re.compile(r"%\([A-Za-z_]\w*\)[-+0#]*\d*(?:\.\d+)?[sdifr]")
_PCT_ANY = re.compile(r"%\s?\([^()\n]*\)(?:[-+0#]*\d*(?:\.\d+)?[sdifr])?")


def _repair_pct(src, tr):
    """متغيرات Ren'Py القديم ‎%(pname)s: المترجم يغيّر الاسم داخلها («%(هو)») فتتوقف اللعبة (تقرير Loren). التالف يعود
    إن عُرف أيها هو (الناقص متغير واحد)، وإلا تُرفض الترجمة."""
    left = _PCT_VAR.findall(src or "")
    if not left:
        return tr
    bad = []
    for m in _PCT_ANY.finditer(tr):
        if m.group(0) in left:
            left.remove(m.group(0))
        else:
            bad.append(m.span())
    if len(bad) != len(left) or len(set(left)) > 1:
        return None
    for a, b in reversed(bad):
        tr = tr[:a] + left[0] + tr[b:]
    return tr


def repair_interp(src, tr):
    """Ren'Py: ما بين [ ] كود يُنفَّذ و{ } وسوم؛ إن غيّرها المترجم نعيدها كما في الأصل، أو نرفض الترجمة."""
    tr = _repair_pct(src, tr) if tr else tr
    if not tr:
        return tr
    for rx in (_RPY_INTERP, _RPY_TAG):
        a, b = rx.findall(src or ""), rx.findall(tr)
        if sorted(a) == sorted(b):
            continue
        if len(a) != len(b):
            return None
        it = iter(a)
        tr = rx.sub(lambda m: next(it), tr)
    return tr


# صوت كل حرف: الحروف المتقاربة في الكتابة بين اللغتين صنف واحد (ج/غ = j/g، ف/و = f/v/w، ك/ق = c/k/q/x…)
_NAME_LAT = {"b": "b", "p": "b", "c": "k", "k": "k", "q": "k", "x": "k", "d": "d", "f": "f", "v": "f", "w": "f",
             "g": "j", "j": "j", "h": "h", "l": "l", "m": "m", "n": "n", "r": "r", "s": "s", "z": "s", "t": "t"}
_NAME_AR = {"ب": "b", "پ": "b", "ك": "k", "ق": "k", "خ": "k", "د": "d", "ض": "d", "ف": "f", "ڤ": "f", "و": "f",
            "ج": "j", "غ": "j", "ه": "h", "ح": "h", "ل": "l", "م": "m", "ن": "n", "ر": "r", "س": "s", "ص": "s",
            "ز": "s", "ذ": "s", "ظ": "s", "ش": "s", "ث": "s", "ت": "t", "ط": "t"}


def name_tr_plausible(src, ar):
    """هل ar كتابةٌ عربية للاسم اللاتيني src (Jasper ← جاسبر) لا ترجمة أو كلمة أخرى («أمي»، Rich ← «غني»)؟
    نقارن الحروف الساكنة بترتيبها: أغلب سواكن الاسم يجب أن تظهر في العربي، وأولها في أوله."""
    s, a = (src or "").strip().lower(), (ar or "").strip()
    if not s or not a or not has_arabic(a) or re.search(r"[A-Za-z]", a) or len(a.split()) != len(s.split()):
        return False
    s = ("z" + s[1:] if s[0] == "x" else s).replace("ch", "s").replace("sh", "s").replace("ph", "f").replace("ck", "k").replace("th", "t")
    lat = [_NAME_LAT[c] for c in s if c in _NAME_LAT]
    arc = [_NAME_AR[c] for c in a if c in _NAME_AR]
    if not lat:  # اسم كله حروف علة (Yui): يكفي أن العربي كذلك وبطول قريب
        return not arc or len(a) <= len(s) + 2 and len(arc) <= 1
    i = hit = 0
    for c in lat:
        try:
            i = arc.index(c, i) + 1
            hit += 1
        except ValueError:
            pass
    first = bool(arc) and (arc[0] == lat[0] or s[0] in "aeiouy" or (len(arc) > 1 and arc[1] == lat[0]))
    return first and hit * 3 >= len(lat) * 2 and len(arc) <= len(lat) + 2


_NAME_AR_WORD = re.compile("[\u0621-\u064A\u066E-\u06D3]+")


def name_spelling_in_game(name, game_dir):
    """كيف كتبت ترجمات اللعبة نفسها هذا الاسم؟ (Ava ← «آفا» في «الافتراضي: آفا»). الأكثر وروداً، ثم الأسبق.
    اسم واحد بكتابة واحدة في اللعبة كلها، لا كتابة لكل مصدر (تقرير Best Mom: آفا في جملة و«افا» في أخرى)."""
    try:
        with open(os.path.join(game_dir, "arabizer_ar.json"), encoding="utf-8") as f:
            mem = json.load(f)
    except Exception:  # noqa
        return None
    rx = re.compile(r"(?<![A-Za-z\[])" + re.escape(name) + r"(?![A-Za-z\]])")
    count = {}
    for k, v in mem.items():
        if k[:1] in "\x01\x02" or k.strip() == name or not isinstance(v, str) or not rx.search(k):
            continue
        for w in _NAME_AR_WORD.findall(v):
            for cand in (w, w[1:] if w[:1] in "وبلفك" else ""):  # «وآفا»، «لآفا»
                if cand and name_tr_plausible(name, cand):
                    count[cand] = count.get(cand, 0) + 1
                    break
    return max(count, key=count.get) if count else None  # max يعيد الأسبق عند التساوي


def renpy_safe_memory(memory):
    out = {}
    for k, v in paced((memory or {}).items()):
        r = repair_interp(k, v)
        if k[:1] == "\x01":  # مفتاح أسماء 5.150.3 (كتابة Google وحدها): أُبدل بـ \x02
            continue
        if r and (k[:1] == "\x02" or short_label_tr_ok(k, r)):  # عنوان «تُرجم» جملة: يُعاد طلبه أثناء اللعب
            out[k] = r
    return out


def renpy_install(info, memory, log=print):
    """يكتب ملف الترجمات وسكربت التفعيل داخل مجلد game."""
    g, root = info["game_dir"], info["root"]
    n0 = len(memory or {})
    memory = renpy_safe_memory(memory)
    if len(memory) < n0:
        log("أُعيدت %d ترجمة للإنجليزي لأن المترجم أفسد فيها كوداً بين [ ]؛ ستُترجم من جديد بحماية أفضل" % (n0 - len(memory)))
    for _off in ("zz_arabizer.rpy.off", "zz_arabizer.rpyc.off"):
        try:
            os.remove(os.path.join(g, _off))
        except OSError:
            pass
    mp = os.path.join(g, "arabizer_ar.json")
    _write_text(mp, json.dumps(memory, ensure_ascii=False, indent=0))
    import shutil
    rel = lambda p: os.path.relpath(p, root)  # noqa
    fonts = []
    for url, cache_name, game_name_ in GAME_FONTS:
        dst = os.path.join(g, game_name_)
        try:
            if not (os.path.isfile(dst) and os.path.getsize(dst) > 20000):
                src = _cached(url, cache_name, log)
                if os.path.getsize(src) < 20000:
                    raise RuntimeError("ملف الخط غير صالح")
                shutil.copyfile(src, dst)
            fonts.append(game_name_)
            _record_installed(root, [rel(dst)])
        except Exception as e:  # noqa
            log("تعذر تجهيز الخط العربي (%s) — سيُستخدم خط Ren'Py المدمج" % e)
            break
    reg = fonts[0] if fonts else "DejaVuSans.ttf"
    bold = fonts[1] if len(fonts) > 1 else ("DejaVuSans-Bold.ttf" if not fonts else reg)
    script = renpy_script_text(reg, bold)
    sp = os.path.join(g, "zz_arabizer.rpy")
    for stale in (sp + "c", os.path.join(g, "zz_arabic_rtl.rpy"), os.path.join(g, "zz_arabic_rtl.rpyc")):
        try:
            os.remove(stale)  # نجبر Ren'Py على قراءة النسخة الجديدة
        except OSError:
            pass
    _write_text(sp, script)
    _record_installed(root, [rel(mp), rel(sp), rel(sp + "c"), rel(os.path.join(g, "arabizer_debug.txt"))])
    try:
        cp = _game_cache_path(g)
        os.makedirs(os.path.dirname(cp), exist_ok=True)
        json.dump(memory, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:  # noqa
        pass
    log("أُضيف تفعيل العربية والخط وملف الترجمات (%d نص)" % len(memory))


def _game_cache_path(game_dir):
    import hashlib
    h = hashlib.md5(os.path.abspath(game_dir).encode("utf-8")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, "memories", h + ".json")


def renpy_load_memory(info, extra_dirs=()):
    """يجمع الترجمات السابقة: من ملف اللعبة، ونسخة البرنامج، والنسخ الاحتياطية القديمة."""
    mem = {}
    srcs = [_game_cache_path(info["game_dir"]), os.path.join(info["game_dir"], "arabizer_ar.json")]
    for d in extra_dirs:
        srcs.append(os.path.join(d, BACKUP_DIR, "memory.json"))
    for p in srcs:
        try:
            d = json.load(open(p, encoding="utf-8"))
            d = d.get("memory", d) if isinstance(d, dict) else {}
            mem.update({k: v for k, v in d.items() if isinstance(v, str) and v.strip()})
        except Exception:  # noqa
            pass
    # الترجمات القديمة قد تكون مُعالجة (حروف متصلة معكوسة)؛ Ren'Py يحتاج النص الطبيعي
    mem = {k: _drop_stray_tokens(k, v) for k, v in paced(mem.items())}
    mem = {k: _repair_pct(k, v) for k, v in paced(mem.items()) if v}  # تلفت متغيراتها: تُترجم من جديد
    if not files_fixed(srcs):
        sounds_repair(mem, manual_load(info.get("root") or info["game_dir"]))
    return {k: v for k, v in mem.items() if v and not re.search(r"[\uFB50-\uFDFF\uFE70-\uFEFF]", v)}


def _drop_stray_tokens(src, tr):
    """ترجمة محفوظة بقي فيها قوس حماية: «ضعيف⟦weak⟧» ← «ضعيف» (الأصل مكرر بعدها). وغيرها تُترجم من جديد (None)."""
    if "⟦" not in tr or "⟦" in src:
        return tr
    out = tr.replace("⟦%s⟧" % src, "").strip()
    return out if out and "⟦" not in out and "⟧" not in out else None


# ---------------- خادم الترجمة المباشرة (يستقبل نصوص اللعبة من XUnity) ----------------
def live_finish(text, t):
    """ترجمة محفوظة كما تظهر في اللعبة."""
    t = known_ui(text) or repair_translation(text, fix_latin_names(fix_name_tr(text, t)))
    t = repair_interp(text, t) or text  # لا نُفسد كود Ren'Py بين [ ] أو الوسوم { }
    return match_lines(text, t)  # نفس عدد أسطر الأصل (وإلا خرج النص عن الشاشة)


def live_saved(memory, text):
    """ترجمة النص من الذاكرة المشتركة memory، أو None إن لم تكن فيها أو كان فيها اسم خاطئ."""
    if known_ui(text) or looks_like_name(text):
        return live_finish(text, known_ui(text) or name_translit(text))
    t = memory.get(text)
    return live_finish(text, t) if t and not marks_only(t) and not names_wrong(text, t) else None


class LiveServer:
    current = None  # الذي يعمل الآن في هذا البرنامج

    def __init__(self, get_translator, get_wrap=lambda: 0, on_event=None):
        self.get_translator = get_translator
        self.get_wrap = get_wrap
        self.on_event = on_event or (lambda kind, text: None)
        self.mem_path = os.path.join(CACHE_DIR, "live_memory.json")
        self.memory = {}
        self.new = {}  # ما تُرجم هنا ولم يُحفظ بعد: نضيفه إلى الملف ولا نكتب نسختنا كلها فوقه
        self.mem_sig = None
        self.lock = threading.Lock()
        self.reload_lock = threading.Lock()
        self.reload()
        self.count = 0
        self.httpd = None
        self.q = queue.Queue()
        self.pre = set()  # نصوص في صف الترجمة المسبقة لم تُطلب بعد
        self.pq = queue.Queue()  # ترجمة مسبقة لكل نصوص اللعبة (Godot: ملف الترجمة الإنجليزي كاملاً)
        self.wolf = WolfLive(self)
        LiveServer.current = self
        self.inflight = {}  # نص -> حدث الانتظار (نص واحد لا يُترجم مرتين)
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        """يجمع الطلبات التي تصل معاً (قوائم، رسائل هاتف) ويترجمها في طلب واحد."""
        while True:
            try:  # ما تعرضه اللعبة الآن أولاً، ثم الترجمة المسبقة (/prefill) في الخلفية
                batch = [self.q.get(timeout=0.25)]
                src = self.q
            except queue.Empty:
                try:
                    batch = [self.pq.get_nowait()]
                    src = self.pq
                except queue.Empty:
                    continue
            t0 = time.time()
            # نجمع ما يصل متتابعاً فقط: XUnity يرسل جملة جملة، فانتظار ثابت 0.35 ثانية كان يبطئ كل سطر
            while len(batch) < 30 and time.time() - t0 < 0.35:
                try:
                    batch.append(src.get(timeout=0.04) if src is self.q else src.get_nowait())
                except queue.Empty:
                    break
            texts = list(dict.fromkeys(batch))
            if src is self.pq:  # ما طلبته اللعبة أثناء الانتظار نُقل للصف الأول وقد تُرجم
                with self.lock:
                    texts = [t for t in texts if t in self.pre and t not in self.memory]
                    self.pre.difference_update(texts)
                if not texts:
                    continue
            else:
                with self.lock:
                    self.pre.difference_update(texts)
            err = None
            tr0 = None
            res = {}
            # الخدمة المختارة فشلت قبل قليل؟ لا ننتظر محاولاتها البطيئة مع كل جملة: Google مباشرة لـ 10 دقائق
            skip_primary = time.time() < getattr(self, "_bad_until", 0)
            if not skip_primary:
                try:
                    tr0 = self.get_translator()
                    tr0.local_short = False  # النموذج المحلي يأخذ ذاكرة اللعبة (4 غ.ب) ويؤخّر بقية الشاشة
                    res, errs = tr0.translate(texts)
                    if errs and not res:
                        err = errs[0][1]
                except Exception as e:  # noqa
                    res, err = {}, str(e)
                if texts and not res and getattr(tr0, "provider", "") not in ("google", "ms_free", ""):
                    self._bad_until = time.time() + 600
            left = [t for t in texts if not res.get(t)]
            if left and (skip_primary or getattr(tr0, "provider", "") not in ("google", "ms_free")):
                # الخدمة المختارة فشلت (مفتاح منتهٍ/حصة/شبكة): نكمل بـ Google المجاني بدل ترك اللعبة بلا ترجمة؛
                # XUnity يوقف الترجمة كلياً بعد 5 أخطاء متتالية
                try:
                    alt = Translator("google", source_lang=getattr(tr0, "source_lang", "auto") or "auto",
                                     glossary=list(getattr(tr0, "glossary", []) or []))
                    alt.local_short = False
                    r2, _e2 = alt.translate(left)
                    res = dict(res)
                    res.update({k: v for k, v in r2.items() if v})
                    if r2 and err:
                        err = "الخدمة المختارة فشلت (%s) — أكملت بـ Google" % str(err)[:120]
                except Exception:  # noqa
                    pass
            self.remember(res)
            with self.lock:
                evs = [self.inflight.pop(t, None) for t in texts]
            if err:
                self.on_event("err", err)
            for ev in evs:
                if ev:
                    ev.set()

    def remember(self, res):
        """يحفظ ترجمات وصلت (هنا أو من ترجمة الشاشة) في الذاكرة المشتركة."""
        with self.lock:
            for t, v in res.items():
                if v and not marks_only(v):
                    self.memory[t] = self.new[t] = v
                    self.count += 1
        if self.count and self.count % 10 < len(res):
            self.save()

    def reload(self):
        """لعبة عُرّبت أو حُسّنت والبرنامج مفتوح: ترجماتها الجديدة من الملف تصل للعبة فوراً.
        الملف كبير (17 م.ب عند المستخدم) وقراءته توقف بقية البرنامج: طلبات متزامنة تكفيها قراءة واحدة."""
        with self.reload_lock:
            try:
                st = os.stat(self.mem_path)
                sig = (st.st_mtime_ns, st.st_size)
            except OSError:
                return
            if sig == self.mem_sig:
                return
            self._merge(_live_memory(), sig)

    def _merge(self, d, sig):
        with self.lock:
            self.mem_sig = sig
            self.memory.update(d)
            self.memory.update(self.new)

    def translate(self, text, mode="reshape_reverse", wait=120, wrap=None):
        self.reload()
        if is_data_text(text):  # أسماء حفظ/معرّفات/تواريخ: تبقى كما هي (اللعبة قد تقرأها من الواجهة)
            return text
        if looks_like_name(text) or known_ui(text):
            if looks_like_name(text):
                learn_name(text.strip())
            with self.lock:
                self.memory[text] = known_ui(text) or name_translit(text)
        with self.lock:
            t = self.memory.get(text)
            # ترجمة قديمة كُتب فيها الاسم خطأً، أو تلفت متغيراتها: نعيد ترجمتها
            if t and (marks_only(t) or names_wrong(text, t) or not _repair_pct(text, t)):
                self.memory.pop(text, None)
                t = None
            if not t:
                ev = self.inflight.get(text)
                if ev is None:
                    ev = self.inflight[text] = threading.Event()
                    self.q.put(text)
                    for m in _RPGM_NAMEBOX.finditer(text) if "<" in text and "\\" in text else ():  # اسم صندوق المتحدث مع رسالته
                        n = m.group(2).strip()
                        if re.search(r"[A-Za-z]{2}", n) and n not in self.memory and n not in self.inflight:
                            self.inflight[n] = threading.Event()
                            self.q.put(n)
                elif text in self.pre:  # في صف الترجمة المسبقة: اللعبة تعرضه الآن فيتقدّم
                    self.pre.discard(text)
                    self.q.put(text)
        if not t:
            ev.wait(wait)
            with self.lock:
                t = self.memory.get(text)
            if not t:
                raise RuntimeError("لم تكتمل الترجمة بعد")
        return self._finish(text, t, mode, wrap)

    def _finish(self, text, t, mode, wrap):
        t = live_finish(text, t)
        if mode == "none":
            return t
        mode = mode if mode in MODES else "reshape_reverse"
        wrap = self.get_wrap() if wrap is None else wrap
        return arabize(self._namebox(t, mode), mode, row_wrap(text, wrap) if mode == "reshape_reverse_lro" else wrap)

    def _namebox(self, t, mode):
        """اسم المتحدث في صندوق RPG Maker (\\nl<Man>) بترجمته. اسم جديد يُطلب الآن ويظهر من الرسالة التالية."""
        def rep(m):
            n = m.group(2).strip()
            with self.lock:
                ar = box_name(n, self.memory.get(n))
            if not re.search(r"\w", n) or has_arabic(n):
                return m.group(0)
            if not ar:
                self.prefill([n])
            if not ar or not has_arabic(ar) or TOKEN_RE.search(ar):
                return m.group(0)
            return m.group(1) + arabize(re.sub(r"[<>\n\\]", "", ar).strip(), mode) + m.group(3)
        return _RPGM_NAMEBOX.sub(rep, t) if "<" in t and "\\" in t else t

    def peek(self, text, mode="reshape_reverse", wrap=None):
        """الترجمة إن كانت جاهزة (كما يعيدها translate)، وإلا None فوراً بلا طلب ولا انتظار. للترجمة المسبقة:
        prefill يضع النصوص في الصف، وهذه تسأل عمّا اكتمل."""
        if is_data_text(text):
            return text
        with self.lock:
            t = live_saved(self.memory, text)
        return None if t is None else self._finish(text, t, mode, wrap)

    def name(self, text, game_dir=None):
        """اسم شخصية (قيمة متغير في حوار Ren'Py، أو ما كتبه اللاعب) مكتوباً بالعربية، أو None إن لم نتأكد.
        يُسأل عنه وحده، بلا النموذج المحلي ولا الترجمات المحفوظة: تلك أعطت Jasper ← «أمي» (تقرير Best Mom)."""
        t = (text or "").strip()
        if not t or len(t) > 40 or len(t.split()) > 3 or not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]*", t):
            return None
        if game_dir and not is_kin(t):
            ar = name_spelling_in_game(t, game_dir)
            if ar:
                return ar
        key = "\x01" + t
        with self.lock:
            got = self.memory.get(key)
        if got is not None:
            return got or None
        if is_kin(t):  # اللعبة تسأل اللاعب عن صلة القرابة أيضاً (Mom، Son) وتضعها في الحوار
            ar = kin_ar(t) or ""
        elif looks_like_name(t):
            ar = name_translit(t)
        else:
            ar, g = "", Translator("google", source_lang="en")
            # الاسم وحده قد يُترجم بمعناه (Jasper ← «يشب»، Rich ← «ثري»)؛ بعد «Mr.» يكتبه المترجم اسماً («السيد جاسبر»)
            for q, cut in ((t, ""), ("Mr. " + t, "السيد")):
                try:
                    got = re.sub("[\u064B-\u0652\u0670]", "", g._google(q)).strip()
                except Exception:  # noqa
                    return None  # الشبكة: نحاول في المرة القادمة
                if cut:
                    got = got[len(cut):].strip() if got.startswith(cut + " ") else ""
                if name_tr_plausible(t, got):
                    ar = got
                    break
        with self.lock:
            self.memory[key] = self.new[key] = ar  # الفارغ يُحفظ أيضاً: لا نسأل عن الاسم نفسه كل سطر
        return ar or None

    def prefill(self, texts):
        """يضع نصوص اللعبة كلها في الانتظار لتُترجم في الخلفية قبل أن تظهر. يعيد عدد ما أُضيف."""
        n = 0
        with self.lock:
            for t in texts:
                if not isinstance(t, str) or not t.strip() or has_arabic(t) or is_button_token(t) or is_data_text(t):
                    continue
                if t in self.memory or t in self.inflight or looks_like_name(t) or known_ui(t) or \
                        re.fullmatch(r"[A-Za-z0-9]+([_.][A-Za-z0-9]+)+", t.strip()):
                    continue
                self.inflight[t] = threading.Event()
                self.pre.add(t)
                self.pq.put(t)
                n += 1
        return n

    def save(self):
        with self.lock:
            new, self.new = self.new, {}
        try:
            with self.reload_lock:
                got = live_memory_add(new)
                if got:
                    self._merge(*got)  # حفظنا نحن: لا حاجة لقراءة الملف كله ثانية
        except Exception as ex:  # noqa
            print("live_memory:", ex)
            with self.lock:
                self.new = dict(new, **self.new)

    def start(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                u = urllib.parse.urlparse(self.path)
                body, code = b"0", 200
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    if u.path == "/wolf":
                        return self.wolf(u, self.rfile.read(min(n, 1 << 16)))
                    data = json.loads(self.rfile.read(min(n, 8 << 20)).decode("utf-8", "replace") or "[]")
                    if u.path == "/prefill" and isinstance(data, list):
                        body = str(srv.prefill(data[:20000])).encode()
                    else:
                        code = 404
                except Exception as e:  # noqa
                    body, code = str(e).encode("utf-8"), 400
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def wolf(self, u, text):
                """إضافة WOLF: النص كما جهّزه المحرك ← العربي جاهزاً للرسم، أو 204 إن لم يكن فيه ما يُترجم."""
                try:
                    body, wide = srv.wolf.post(text, (urllib.parse.parse_qs(u.query).get("g") or [""])[0], self.headers.get("X-Box"),
                                               self.headers.get("X-Lead"))
                    code = 200 if body else 204
                    if body:
                        srv.on_event("ok", "")
                except Exception as e:  # noqa
                    body, code, wide = b"", 500, 0
                    srv.on_event("err", str(e))
                try:
                    self.send_response(code)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("X-Width", str(wide))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(u.query)
                text = (qs.get("text") or [""])[0]
                if u.path == "/ping":
                    body, code = b"ok", 200
                elif u.path == "/name":
                    nm = srv.name(text, (qs.get("dir") or [None])[0])
                    body, code = (nm or "").encode("utf-8"), (200 if nm else 404)
                elif live_skip_text(text):
                    body, code = text.encode("utf-8"), 200
                else:
                    try:
                        wq = (qs.get("wrap") or [None])[0]
                        out = srv.translate(text, (qs.get("mode") or ["reshape_reverse"])[0],
                                            float((qs.get("wait") or ["120"])[0]),
                                            int(wq) if wq not in (None, "") and wq.lstrip("-").isdigit() else None)
                        body, code = out.encode("utf-8"), 200
                        srv.on_event("ok", text)
                    except Exception as e:  # noqa
                        body, code = str(e).encode("utf-8"), 500
                        srv.on_event("err", str(e))
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # اللعبة لم تعد تنتظر؛ الترجمة محفوظة للمرة القادمة
        self.httpd = None
        for _i in range(12):  # بعد إعادة التشغيل قد تحتاج النسخة السابقة لحظات حتى تُغلق
            try:
                self.httpd = ThreadingHTTPServer(("127.0.0.1", LIVE_PORT), H)
                break
            except OSError:
                try:
                    recent = time.time() - float(open(os.path.join(CACHE_DIR, "restart.flag")).read()) < 30
                except Exception:  # noqa
                    recent = False
                if not recent:
                    return False  # نسخة أخرى من البرنامج تعمل بالفعل
                time.sleep(0.5)
        if self.httpd is None:
            return False
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        if self.memory:
            threading.Thread(target=self._keep_sounds, daemon=True).start()
        return True

    def _keep_sounds(self):
        """أول تشغيل بعد جدول الأصوات: الذاكرة صُحّحت عند قراءتها، فتُكتب مرة واحدة ولا يعود الفحص."""
        try:
            with open(self.mem_path, encoding="utf-8") as f:
                done = json.load(f).get(SOUNDS_DONE) == FIXES_REV
            if not done:
                live_memory_add({SOUNDS_DONE: FIXES_REV})
        except Exception as ex:  # noqa
            print("live_memory:", ex)

    def stop(self):
        self.save()
        if self.httpd:
            self.httpd.shutdown()


