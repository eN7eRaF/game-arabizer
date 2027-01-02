# @arabizer-part indent=0
# ===================== كلام القوائم والقتال داخل الجمل: دور لا «منعطف»، ومؤشر حر لا «مجاني»، وضوء لا «خفيف» =====================
# الأزرار نفسها ترجمتها ثابتة (GAME_TERMS في controller.py). وهنا ما يأتي منها وسط جملة شرح، واسم زر أو مهارة تركه المترجم بالإنجليزية.
_TURN_NOT = re.compile(r"\b(?:twist\w*|corner\w*|roads?|paths?|halls?|stair\w*|worse|better|took|takes?|taken|odd|strange|unexpected|key|lock|sharp|left|right|wrong|drive|driving)\b|\bat every turn|\bany turn", re.I)
_TURN_GAME = re.compile(r"\bend turn\b|\b(?:start|end|beginning) of (?:\w+ ){0,2}turns?\b|\bturn (?:start|order|ends?|count|limit)\b"
                        r"|^(?=.*\bturns?\b)(?=.*(?:\b(?:HP|SP|MP|AP|TP|ATK|DEF)\b|\b(?i:enem\w+|units?|battle|defend\w*|attack\w*|skills?|next turn|guard\w*|cooldown|buffs?|dice|cards?)\b))", re.S)
_TURN_AR = re.compile(r"(?<![ء-ي])((?:[وف]?[بكل])?(?:ال)?|[وف]?لل)(?:منعطف|انعطاف|دوران)(?![ء-ي])")
_FREE_GAME = re.compile(r"\b[Ff]ree (?:[Cc]ursor|[Cc]amera|[Bb]attles?|[Aa]ctions?|[Mm]ovement|[Rr]oam(?:ing)?|[Mm]ode|[Aa]im|[Ll]ook|[Ee]xploration|[Pp]hase|Monsters?|Talk|Move|Play|Part)\b")
_FREE_NOT = re.compile(r"\bfor free\b|\bprice|\bpay\b|\bcosts?\b|free (?:of charge|to play|trial|gift|food|drink)|play for", re.I)
_LIGHT_GAME = re.compile(r"\bLight (?:[Dd]amage|[Aa]ttacks?|[Ss]kills?|[Ee]lement\w*|[Mm]agic|[Rr]esist\w*)\b")
_DARK_GAME = re.compile(r"\bDark (?:[Dd]amage|[Aa]ttacks?|[Ss]kills?|[Ee]lement\w*|[Mm]agic|[Rr]esist\w*)\b")
_BACKUP = re.compile(r"\bbackup\b", re.I)
_BACKUP_NOT = re.compile(r"\b(?:sav(?:e|es|ed|ing)|files?|data|plans?|cop(?:y|ies)|drives?|disks?|restor\w+|generators?|power|phones?|singers?|servers?|cloud|batter(?:y|ies)|keys?|computers?|photos?)\b", re.I)
_BACKUP_AR = [(re.compile(p), to) for p, to in (
    (r"معركة النسخ الاحتياطي|النسخ الاحتياطي (?:لل|في ال)معركة|المعركة الاحتياطية", "دعم القتال"), (r"نسخ(?:ة|تك?)? احتياطي?ة", "دعم"), (r"نسخك الاحتياطي", "دعمك"),
    (r"نسخ احتياطي", "دعم"), (r"(?<![ء-ي])(و?)للنسخ الاحتياطي", r"\1للدعم"), (r"النسخ الاحتياطي", "الدعم"))]
_MENU_BAD = re.compile(r"منعطف|انعطاف|الدوران|مجاني|خفيف|داكن|عنصري|احتياطي|[A-Z][A-Za-z]+ [A-Z]")
# اسم من كلمتين إلى أربع بحروف كبيرة، كما يُكتب زر أو مهارة: «End Turn»، «Blue Blaster»، «PHYS ATK»
_LABEL_LEFT = re.compile(r"(?<![A-Za-z0-9<\\/={\[«.&-])[A-Z][A-Za-z'’\-]+(?: [A-Z][A-Za-z'’\-]+){1,3}(?![A-Za-z0-9=\]}»]|/>)")


def labels_fix(src, tr, labels):
    """اسم زر أو مهارة بقي بالإنجليزية وسط الترجمة ← ترجمته نفسها حيث يظهر وحده. labels: دالة تعطيها، أو None."""
    if not has_arabic(tr):
        return tr

    def rep(m):
        words = m.group(0).split(" ")
        for n in range(len(words), 1, -1):   # «Free Battle Mode»: أطول اسم معروف
            for at in range(len(words) - n + 1):
                name = " ".join(words[at:at + n])
                ar = labels(name) if name in src and name != src.strip() else None
                if ar and has_arabic(ar):
                    said = ar if name.isupper() else "«%s»" % ar
                    return " ".join(words[:at] + [said] + words[at + n:])
        return m.group(0)
    new = _LABEL_LEFT.sub(rep, tr)
    return new if new == tr else re.sub(r"([ء-ي][ء-ي ]{3,30}) \(«?\1»?\)", r"\1", new)  # «الحركة العمودية (VERT MOVE)»: لا تُكتب مرتين


def menu_fix(src, tr):
    """ترجمة شرح أو قائمة وقد صُحّحت فيها كلمات القتال، والباقي كما هو."""
    if not isinstance(tr, str) or not isinstance(src, str) or not _MENU_BAD.search(tr):
        return tr
    if _TURN_GAME.search(src) and not _TURN_NOT.search(src):
        tr = _TURN_AR.sub(r"\1دور", tr)
    if "مجاني" in tr and _FREE_GAME.search(src) and not _FREE_NOT.search(src):
        tr = re.sub(r"(?<![ء-ي])((?:[وف]?[بكل])?(?:ال)?|[وف]?لل)مجاني(ة|ًا|اً|ا)?(?![ء-ي])", r"\1حر\2", tr)
    if "خفيف" in tr and _LIGHT_GAME.search(src):
        tr = re.sub(r"(?<![ء-ي])(ال)?خفيف(ة|ًا|اً|ا)?(?![ء-ي])", r"\1ضوئي\2", tr)
    if "داكن" in tr and _DARK_GAME.search(src):
        tr = re.sub(r"(?<![ء-ي])(ال)?داكن(ة|ًا|اً|ا)?(?![ء-ي])", r"\1مظلم\2", tr)
    if "عنصري" in tr and re.search(r"\bnon-?elemental", src, re.I):   # «غير عنصري» تُقرأ ضد العنصرية
        tr = re.sub(r"(?:ال)?غير (?:ال)?عنصري(?:ة|ًا|اً|ا)?(?![ء-ي])", "بلا عنصر", tr)
    if "احتياطي" in tr and _BACKUP.search(src) and not _BACKUP_NOT.search(src):
        for rx, to in _BACKUP_AR:
            tr = rx.sub(to, tr)
    return labels_fix(src, tr, KNOWN_UI.get)


def labels_repair(mem, mine=None):
    """الشيء نفسه بأسماء اللعبة نفسها: «Blue Blaster» في الشرح كما في قائمة المهارات. يعيد {النص: ترجمته الجديدة}."""
    def label(name):
        ar = KNOWN_UI.get(name) or mem.get(name)
        return ar.strip(" .") if isinstance(ar, str) and len(ar) <= 40 and not re.search("[A-Za-z]{2}", ar) and not _TR_BROKEN.search(ar) else None
    fixed = {}
    for k, v in paced(mem.items()):
        if isinstance(k, str) and isinstance(v, str) and " " in k and _LABEL_LEFT.search(v) and (mine or {}).get(k) != v:
            new = labels_fix(k, v, label)
            if new != v:
                fixed[k] = new
    mem.update(fixed)
    return fixed
