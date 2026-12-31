# @arabizer-part indent=0
# ---------------- بطاقة اللعبة: ما يعرفه النموذج عنها قبل أن يحسّن ترجمتها ----------------
# ما هي (مقدمة ويكيبيديا، وإلا وصف المتجر المحفوظ)، ونبرتها من نصوصها هي لا من وصف غيرها. تُحفظ مع أنواع المصطلحات
# (glossary_meta)، وتصل كل خدمة قبل FAITHFUL_RULE التي تغلب أي وصف قبلها.
_KIND_EN = {"person": "a character", "place": "a place", "spell": "a skill or spell", "item": "an item", "monster": "a monster"}
_TONES = (  # (النمط، أقل عدد جمل، أقل نسبة من الجمل، الوصف)
    (re.compile(r"\b(?:bastard|bitch|asshole|damn|goddamn|fuck\w*|motherfuck\w*|shit\w*|bullshit|crap|hell|scum|idiot|moron)s?\b",
                re.I), 3, .004, "characters swear and insult each other bluntly"),
    (re.compile(r"\b(?:kill|murder|slaughter|blood|corpse|stab|torture|slay|slain|behead)\w*\b", re.I), 3, .01,
     "violence and threats"),
    (re.compile(r"\b(?:thou|thee|thy|thine|hath|doth|hast|dost|'tis|'twas|forsooth|verily)\b", re.I), 3, .01,
     "archaic, solemn speech"),
    (re.compile(r"\b(?:gonna|wanna|gotta|ain't|dude|bro|lol|omg|yeah|nah|kinda|sorta)\b", re.I), 3, .02, "casual modern speech"),
    (_ADULT_RX, 3, .004, "adult content"),
    (_YOUNG_RX, 3, .002, "some characters may be children or students"))
_AGE_CLAIM = re.compile(r"\b18\b|\beighteen\b|\badults? only\b|\blegal age\b|\bof age\b|\byears? old\b|\bconsenting\b", re.I)


def card_text_clean(s, room=500):
    """وصف قصير في سطر واحد. ادعاء أعمار الشخصيات يُحذف: لا شيء في البطاقة يضعف استثناء القاصرين."""
    s = re.sub(r"https?://\S+|[⟦⟧{}\[\]]", " ", s or "")
    out = ""
    for x in re.split(r"(?<=[.!?。])\s+|\n+", s):
        x = " ".join(x.split())
        if not x or _AGE_CLAIM.search(x):
            continue
        if len(out) + len(x) > room:
            return out or x[:room].rsplit(" ", 1)[0]
        out = (out + " " + x).strip()
    return out


_STORY_RX = re.compile(r"\b(?:set in|sets? (?:on|during)|takes? place|story|plot|follows?|centers?|centres?|narrative|protagonist|"
                       r"world of|players? (?:controls?|assumes?|takes?)|theme[sd]?|humou?r|tone|war|kingdom|empire|rebel\w*)\b", re.I)


def intro_story(s):
    """من مقدمة ويكيبيديا: الجملة الأولى (نوع اللعبة) وما يحكي قصتها وعالمها، بلا المبيعات والأجهزة والمطوّرين."""
    xs = re.split(r"(?<=[.!?])\s+|\n+", s or "")
    return " ".join(xs[:1] + [x for x in xs[1:] if _STORY_RX.search(x)])


def game_tone(texts):
    """نبرة اللعبة كما هي في نصوصها الإنجليزية: قائمة أوصاف، أو فارغة."""
    texts = [t.replace("’", "'") for t in texts if t]
    out = []
    for rx, least, share, say in _TONES:
        n = sum(1 for t in texts if rx.search(t))
        if n >= max(least, share * len(texts)):
            out.append(say)
    return out


def wiki_intro(title):
    """مقدمة صفحة اللعبة في ويكيبيديا، أو "". لا يُرسل إلا عنوان الصفحة."""
    if not title:
        return ""
    time.sleep(1)
    d = _wiki_get("en.wikipedia.org", {"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1,
                                       "titles": title})
    return next((p.get("extract") or "" for p in ((d.get("query") or {}).get("pages") or {}).values()), "")


def card_ensure(root, proj):
    """لعبة عُرّبت قبل البطاقة: تُبنى من نصوصها حين تُحسَّن هي، بلا إنترنت."""
    meta = glossary_meta(root)
    if not meta.get("card"):
        meta["card"] = {"about": "", "src": "", "tone": game_tone(proj.sources())}
        glossary_meta_save(root, meta)


def game_card(root):
    """(نص البطاقة للنموذج، {المصطلح: نوعه بالإنجليزية})."""
    meta = glossary_meta(root)
    c = meta.get("card") or {}
    about = c.get("about") or ""
    if not about:
        try:
            about = card_text_clean((game_media(dict(lib_get(root) or {}, path=root), allow_net=False) or {}).get("desc"))
        except Exception:  # noqa
            about = ""
    lines = (["About the game: " + about] if about else []) + \
            (["Tone, from the game's own lines: " + "; ".join(c["tone"]) + "."] if c.get("tone") else [])
    return "\n".join(lines), {en: _KIND_EN[t["kind"]] for en, t in meta["terms"].items() if (t or {}).get("kind") in _KIND_EN}
