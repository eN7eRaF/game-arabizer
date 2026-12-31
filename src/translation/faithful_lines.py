# @arabizer-part indent=0
# ---------------- «بلا تلطيف» لمن ليس عنده ذكاء اصطناعي ----------------
# Google لا يقبل تعليمات، فيخفف أحياناً الشتيمة والتهديد. بعد ترجمته مباشرة، وفي هذه اللعبة وحدها: ما خفّفه يعود إلى قوته
# في الأصل، وما لا يُصحَّح بثقة يبقى كما هو ويظهر في «مراجعة الترجمة». الشتائم والعنف فقط: بلا نموذج لا يُعرف هل يشمل
# استثناء القاصرين (FAITHFUL_RULE) مشهداً جنسياً، فلا تُمس جملة منه ولا ما حولها.

# لفظ الأصل ← جذور يكفي أحدها دليلاً على أن الترجمة بقوته
_HARD = (
    (r"sons? of (?:a )?bitch(?:es)?|motherfuckers?", "عاهر كلب قحب زاني شرموط"),
    (r"bitch(?:es)?", "عاهر كلب قحب ساقط"),
    (r"bastards?", "وغد أوغاد لقيط لقطاء نغل نذل أنذال حقير حقراء"),
    (r"assholes?", "حقير حقراء وغد أوغاد شرج مؤخر نذل أنذال قذر"),
    (r"fuck (?:you|off)", "لعن نيك سحق قذر انقلع جحيم"),
    (r"(?:what|who|how|where|why) the fuck|shut the fuck up", "لعن جحيم خرا قذر بحق"),
    (r"fucking (?:idiot|moron|liar|coward|traitor)s?", "لعين ملاعين ملعون قذر حقير حقراء وغد أوغاد خرا"),
    (r"pieces? of shit", "خرا قذار قذر براز حثال زبال"),
    (r"go to hell|burn in hell|rot in hell", "جحيم جهنم"),
    (r"(?:god ?)?damn (?:you|it|them|him|her)", "لعن تب سحق"),
    (r"(?:kill|murder|slaughter)(?:s|ed|ing)?|murderers?|killers?",
     "قتل قاتل قتيل مقتل ذبح ذابح مذبح جزر جزار سفاح سفك قضي قضى قضا موت مات ميت صرع أجهز إجهاز أباد إبادة أبيد اغتال اغتيال"),
)
_HARD_RX = tuple((re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % rx, re.I), roots.split()) for rx, roots in _HARD)
# القتل مجازاً: لا يُترجم بالقتل
_IDIOM_RX = re.compile(r"\bkill(?:s|ed|ing)? (?:some |the |a |my )?(?:time|engines?|lights?|power|mood|vibe|buzz|switch|streak|"
                       r"count|two birds)\b|\b(?:is|are|'s|'re) killing (?:me|us)\b|\bdressed to kill\b|\bkill(?:s|ed)? me to\b|"
                       r"\bkiller (?:whale|instinct|app|smile|outfit|look|deal)s?\b|\bmake a killing\b|\blady ?killers?\b", re.I)
_CURSE_OK = re.compile(  # شتيمة بلا معنى جنسي مهما كان المشهد
    r"\bmotherfuck\w*|\bfuck (?:you|off|this|that|it)\b(?! (?:hard|good|all night))|(?:n't|\b(?:the|not|so|too|a|an|my|your|this|"
    r"that|these|those|you|every|no|are|is|it's|he's|she's|they're|you're|i'm)) fucking (?!me\b|you\b|her\b|him\b|them\b|us\b|"
    r"hard\b|with\b|each\b|my\b|your\b)|\bfucking (?:idiot|moron|liar|coward|traitor|bastard|hell|asshole|bitch)\w*|"
    r"\bthe fuck\b|\bfuck(?=\s*[.!?…,]|$)|\bfucked up\b", re.I)
_ADULT_RX = re.compile(
    r"\b(?:sex\w*|fuck\w*|rap(?:e|es|ed|ing|ist|ists)|molest\w*|nud(?:e|es|ity)|naked|undress\w*|strip(?:s|ped|ping)?|topless|"
    r"breasts?|boob\w*|tits?|titties|nipples?|cocks?|dicks?|penis\w*|puss(?:y|ies)|vagina\w*|cunts?|cum|cums|cumming|semen|sperm|"
    r"orgasm\w*|climax\w*|moan\w*|horny|arous\w*|erotic\w*|lust\w*|porn\w*|sluts?|slutt\w*|whor\w*|hookers?|prostitut\w*|"
    r"brothels?|pant(?:y|ies)|bras?|lingerie|underwear|erect\w*|erection\w*|virgin\w*|masturbat\w*|blow ?jobs?|hand ?jobs?|"
    r"hentai|incest\w*|crotch\w*|groin|genital\w*|thighs?|buttocks|butt|ass|asses|anal|penetrat\w*|thrust\w*|suck\w*|"
    r"lick\w*|grop\w*|fondl\w*|kink\w*|bdsm|make love|making love|made love)\b", re.I)
_YOUNG_RX = re.compile(
    r"\b(?:child\w*|kids?|kiddo|bab(?:y|ies)|toddlers?|minors?|teen\w*|under-?\s?aged?|preteens?|boys?|girls?|schoolgirls?|"
    r"schoolboys?|students?|pupils?|classmates?|school\w*|class(?:room|es)?|homework|little (?:sister|brother|one)|"
    r"daughters?|loli\w*|shota\w*|young(?:er|est)?|1[0-7][- ]years?[- ]old)\b", re.I)
_BITCH_RX = re.compile(r"(?<!son of a )(?<!sons of )\bbitch(?:es)?\b", re.I)
SCENE_LINES = 12  # كم جملة قبل الجملة وبعدها تُعدّ من مشهدها

# الشتيمة ← (منادى، مفرداً بلا نداء، صفة fucking لها)
_NAMES = {
    "bastard": ("أيها الوغد", "وغد", "اللعين"), "bastards": ("أيها الأوغاد", "أوغاد", "الملاعين"),
    "bitch": ("أيتها العاهرة", "عاهرة", "اللعينة"), "bitches": ("أيتها العاهرات", "عاهرات", "الملعونات"),
    "asshole": ("أيها الحقير", "حقير", "اللعين"), "assholes": ("أيها الحقراء", "حقراء", "الملاعين"),
    "son of a bitch": ("يا ابن العاهرة", "ابن العاهرة", "اللعين"),
    "sons of bitches": ("يا أبناء العاهرات", "أبناء العاهرات", "الملاعين"),
    "motherfucker": ("يا ابن العاهرة", "ابن العاهرة", "اللعين"),
    "motherfuckers": ("يا أبناء العاهرات", "أبناء العاهرات", "الملاعين"),
    "piece of shit": ("يا قطعة الخراء", "قطعة خراء", "اللعينة"),
    "idiot": ("أيها الأحمق", "", "اللعين"), "idiots": ("أيها الحمقى", "", "الملاعين"),
    "moron": ("أيها الأبله", "", "اللعين"), "morons": ("أيها البلهاء", "", "الملاعين"),
    "liar": ("أيها الكاذب", "", "اللعين"), "liars": ("أيها الكاذبون", "", "الملاعين"),
    "coward": ("أيها الجبان", "", "اللعين"), "cowards": ("أيها الجبناء", "", "الملاعين"),
    "traitor": ("أيها الخائن", "", "اللعين"), "traitors": ("أيها الخونة", "", "الملاعين"),
}
_WHOLE = {
    "fuck you": "اللعنة عليك", "fuck you all": "اللعنة عليكم جميعاً", "fuck off": "انقلع من هنا",
    "what the fuck": "ما هذه اللعنة", "shut the fuck up": "أغلق فمك اللعين", "go to hell": "اذهب إلى الجحيم",
    "burn in hell": "احترق في الجحيم", "rot in hell": "تعفّن في الجحيم", "damn you": "اللعنة عليك",
    "damn you all": "اللعنة عليكم جميعاً", "damn it": "اللعنة", "goddamn it": "اللعنة", "god damn it": "اللعنة",
    "i'll kill you": "سأقتلك", "i will kill you": "سأقتلك", "i'm going to kill you": "سأقتلك", "i'm gonna kill you": "سأقتلك",
    "i'll kill you all": "سأقتلكم جميعاً", "i will kill you all": "سأقتلكم جميعاً", "kill them all": "اقتلوهم جميعاً",
}
# كلمة أخف وضعها Google مكان الشتيمة ← الشتيمة. كلمة أخرى في الأصل قد تكون هي المقصودة (_MILD_EN) ← لا تُستبدل
_MILD = (
    (r"bastard", {"أحمق": "وغد", "شرير": "وغد", "لئيم": "وغد", "سافل": "وغد"}),
    (r"bastards", {"حمقى": "أوغاد", "أشرار": "أوغاد", "لئام": "أوغاد"}),
    (r"asshole", {"أحمق": "حقير", "غبي": "حقير", "مغفل": "حقير", "لئيم": "حقير"}),
    (r"assholes", {"حمقى": "حقراء", "أغبياء": "حقراء", "مغفلين": "حقراء", "مغفلون": "حقراء"}),
    (r"bitch", {"حقيرة": "عاهرة", "لئيمة": "عاهرة", "شريرة": "عاهرة", "لعينة": "عاهرة", "حمقاء": "عاهرة"}),
)
_MILD_EN = re.compile(r"\b(?:fool\w*|idiot\w*|stupid\w*|dumb\w*|moron\w*|imbecile\w*|jerk\w*|evil\w*|wicked\w*|villain\w*|mean|"
                      r"nasty|vile|sil(?:ly|lier)|damn\w*|fucking|bloody|cursed|naive|gullible|crazy|vicious|scoundrel\w*)\b", re.I)
_EDGE = r"(?:\{[^{}]*\}|<[^<>]*>|\\[A-Za-z]+(?:\[[^\]]*\])?|[^A-Za-z{<\\])*"
_CORE_RX = re.compile(r"(%s)([A-Za-z][A-Za-z' ]*?)(%s)" % (_EDGE, _EDGE), re.S)
_CALL = r"you (?:(?:fucking|goddamn|damn(?:ed)?) )?(?:%s)" % "|".join(sorted(map(re.escape, _NAMES), key=len, reverse=True))
_TAIL_RX = re.compile(r"(.*[A-Za-z].*?)([,.!?…]+)\s+(%s)([.!?…]*)" % _CALL, re.I | re.S)
_HEAD_RX = re.compile(r"(%s)([,.!?…]+)\s+(\S.*[A-Za-z].*)" % _CALL, re.I | re.S)


def _hard_missing(en, ar):
    """هل في الأصل شتيمة أو قتل بلا أثر في الترجمة؟ الأطول أولاً، وما حُسب منها لا يُحسب ثانية."""
    left = _IDIOM_RX.sub(" ", (en or "").replace("’", "'"))
    plain = re.sub(r"[\u064b-\u0652\u0640]", "", ar)
    for rx, roots in _HARD_RX:
        if rx.search(left):
            if not any(r in plain for r in roots):
                return True
            left = rx.sub(" ", left)
    return False


def line_softened(en, ar):
    return bool(ar) and has_arabic(ar) and _hard_missing(en, ar)


def softens_again(en, old, new):
    """ترجمة جديدة من Google أخف من الموجودة: لا تُستبدل بها."""
    return line_softened(en, new) and not line_softened(en, old)


def _ar_marks(s):
    return s.replace("?", "؟").replace(",", "،").replace(";", "؛")


def _call_ar(t):
    """«you fucking bastard» ← «أيها الوغد اللعين»، أو None."""
    m = re.fullmatch(r"(you )?((?:fucking|goddamn|damn(?:ed)?) )?(.+)", " ".join(t.replace("’", "'").lower().split()))
    name = _NAMES.get(m.group(3)) if m else None
    if not name or not (name[1] or m.group(2)) or (m.group(2) and not m.group(1)):
        return None  # idiot وحدها ليست مما نستعيده
    return (name[0] if m.group(1) else name[1]) + (" " + name[2] if m.group(2) else "")


def line_restore(en, ar):
    """الترجمة بقوة الأصل بلا إنترنت، أو None إن لم يكن التصحيح مؤكداً."""
    en = en.replace("’", "'")
    m = _CORE_RX.fullmatch(en)
    if m:
        core = " ".join(m.group(2).lower().split())
        whole = _WHOLE.get(core) or _call_ar(core)
        if whole:
            return _ar_marks(m.group(1)) + whole + _ar_marks(m.group(3))
    if _MILD_EN.search(en):
        return None
    for rx, words in _MILD:
        if len(re.findall(r"\b%s\b" % rx, en, re.I)) != 1 or re.search(r"\bsons? of (?:a )?%s" % rx, en, re.I):
            continue
        hits = list(re.finditer(r"(?<![\w])([وف]?(?:ال|لل|بال|كال|[بلك])?)(%s)(?![\w])" % "|".join(words), ar))
        if len(hits) == 1:
            h = hits[0]
            new = ar[:h.start(2)] + words[h.group(2)] + ar[h.end(2):]
            if not line_softened(en, new):
                return new
    return None


def line_split(en):
    """نداء بالشتيمة في أول الجملة أو آخرها ← (بقية الجملة لتُترجم وحدها، دالة تجمعهما)، أو None."""
    en = en.replace("’", "'")
    m = _TAIL_RX.fullmatch(en)
    if m and _call_ar(m.group(3)):
        rest = m.group(1) if m.group(2) == "," else m.group(1) + m.group(2)
        return rest, lambda ar: "%s%s %s%s" % (ar.rstrip(" ،."), "،" if m.group(2) == "," else
                                               "" if ar.rstrip()[-1:] in "؟!…" else "." if "." in m.group(2) else _ar_marks(m.group(2)),
                                               _call_ar(m.group(3)), _ar_marks(m.group(4)))
    m = _HEAD_RX.fullmatch(en)
    if m and _call_ar(m.group(1)):
        return m.group(3), lambda ar: "%s%s %s" % (_call_ar(m.group(1)), _ar_marks(m.group(2)), ar.strip())
    return None


def unclear_lines(files):
    """جمل لا يُعرف بلا نموذج هل يشملها استثناء القاصرين: مشهد فيه كلام جنسي كله، وجملة تذكر صغيراً، و«bitch» في مشهد
    فيه صغار. files: جمل كل ملف بترتيب اللعبة. الجملة المكررة يكفيها مشهد واحد."""
    out = set()
    for lines in files:
        adult = [i for i, s in enumerate(lines) if _ADULT_RX.search(_CURSE_OK.sub(" ", s.replace("’", "'")))]
        young = [i for i, s in enumerate(lines) if _YOUNG_RX.search(s)]
        for i in adult:
            out.update(lines[max(0, i - SCENE_LINES):i + SCENE_LINES + 1])
        for i in young:
            out.add(lines[i])
            out.update(s for s in lines[max(0, i - SCENE_LINES):i + SCENE_LINES + 1] if _BITCH_RX.search(s))
    return out


def _softened_path(root):
    return refused_path(root)[:-5] + ".soft.json"


def _softened_file(root):
    try:
        d = json.load(open(_softened_path(root), encoding="utf-8"))
        return dict(d["soft"]), dict(d["seen"])
    except Exception:  # noqa
        return {}, {}


def _softened_save(root, soft, seen):
    p = _softened_path(root)
    if soft or seen or os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        _write_text(p, json.dumps({"soft": soft, "seen": seen}, ensure_ascii=False))


def softened_load(root, memory):
    """جمل بقيت أخف من الأصل، ما دامت ترجمتها كما كانت: ما عُدّل أو حُسّن بعدها يخرج وحده."""
    return {s for s, t in _softened_file(root)[0].items() if memory.get(s) == t}


def softened_seen(root, srcs):
    """راجعها اللاعب ورضي بترجمتها: لا تُعرض ثانية ولا تُستبدل ما دامت كما هي."""
    soft, seen = _softened_file(root)
    done = {s: soft.pop(s) for s in srcs if s in soft}
    if done:
        _softened_save(root, soft, dict(seen, **done))


def restore_strength(proj, cfg, root, fresh, stop=None):
    """بعد الترجمة وقبل الكتابة في اللعبة. fresh: ما ترجمه Google الآن. وما قبله في هذه اللعبة يُصحَّح أيضاً، إلا ما كتبه
    اللاعب أو حسّنه النموذج أو رفضه، أو جاء من تعريب مشترك. يعيد عدد ما صُحّح."""
    e = lib_get(root) or {}
    keep = set(manual_load(root)) | refused_load(root) | _chat_seen_load(root)
    seen = {s: t for s, t in _softened_file(root)[1].items() if proj.memory.get(s) == t}
    keep |= set(seen)
    drafts = drafts_load(root) if e.get("refined_with") or e.get("refine_some") else None
    soft = [s for s in proj.sources() if s not in keep and line_softened(s, proj.memory.get(s))
            and (s in fresh or not (e.get("shared_pack") or (drafts is not None and s not in drafts)))]
    if soft:
        unclear = unclear_lines([[t for _, t in f["entries"]] for f in proj.files])
        soft = [s for s in soft if s not in unclear]
    known, ask, n = softened_load(root, proj.memory), {}, 0
    for s in soft:
        new = line_restore(s, proj.memory[s])
        if new and code_intact(s, new):
            proj.memory[s] = new
            n += 1
        elif s not in known:  # جُرّبت من قبل ولم تنجح: لا تُطلب كل مرة
            parts = line_split(s)
            if parts and not line_softened(parts[0], "ء"):
                ask[s] = parts
    if ask and not (stop and stop.is_set()):
        got, _errs = make_live_translator(cfg, root).translate(sorted({r for r, _ in ask.values()}), None, stop)
        for s, (rest, build) in ask.items():
            new = build(got[rest]) if has_arabic(got.get(rest) or "") else None
            if new and code_intact(s, new) and not any(x not in new for x in protect(s)[1]):
                proj.memory[s] = new
                n += 1
    _softened_save(root, {s: proj.memory[s] for s in soft if line_softened(s, proj.memory[s])}, seen)
    return n
