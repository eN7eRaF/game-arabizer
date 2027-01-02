# @arabizer-part indent=0
# ===================== ما بقي بالإنجليزية وسط الترجمة: جملة كاملة، أو اسم لم يُكتب بالعربية في اللعبة أبداً =====================
# جملة بقيت كما هي («هاهاها this is so much fun...!»): كلماتها من هذه، فلا تُحسب الفرنسية والأسماء والأكواد
_EN_COMMON = set("the a an and or but if is are was were be been am do does did have has had will would can could should not to of in on at for from with by as it its this that these those you your "
                 "i my me we our us he his him she her they their them what who why how when where there here so just like want know see get let all no up out about into again".split())
_EN_RUN = re.compile(r"(?<![\w⟦\[{<\\/%$@#&.'’=-])[A-Za-z][a-z'’]*(?:,? [A-Za-z][a-z'’]*){2,}(?![\w⟧=/@-])")
_EN_NOT = re.compile(r"copyright|licen[cs]e|https?:|[a-z]:b\d|;\s*$|\w\(['\"]", re.I)


def english_runs(src, tr):
    """جمل إنجليزية بقيت كما هي داخل ترجمة عربية، بالترتيب من آخرها. ثلاث كلمات فأكثر، نصفها تقريباً شائع."""
    if not isinstance(tr, str) or not isinstance(src, str) or not re.search("[a-z] [a-z]", tr) or not has_arabic(tr) or _EN_NOT.search(src):
        return []
    masked, out = protect(tr)[0], []
    plain = " ".join(protect(src)[0].split())
    for m in _EN_RUN.finditer(masked):
        words = re.findall(r"[A-Za-z'’]+", m.group(0))
        if sum(w.lower().split("'")[0].split("’")[0] in _EN_COMMON for w in words) * 5 >= len(words) * 2 and " ".join(m.group(0).split()) in plain:
            out.append(m.group(0))
    return out


_TR_BROKEN = re.compile("[⟦⟧]|[\u064e-\u0650\u0652][^\u064e-\u0650\u0652]*[\u064e-\u0650\u0652]")


_TR_STRAY = re.compile(r"\s*⟦(?!G)[^⟦⟧]{0,12}⟧\s*")


def stray_fix(src, tr):
    """«⟦0⟧ هذا الصوت!»: رمز حماية بقي في ترجمة نص لا وسم فيه ولا متغير، فيُحذف بلا ترجمة جديدة."""
    if not isinstance(tr, str) or "⟦" not in tr or re.search(r"[⟦<>{}\[\]\\%]", src):
        return tr
    return _TR_STRAY.sub(" ", tr).strip()


def marks_only(tr):
    """«Get up،»: لم يُترجم إلا فاصلته، فحُسب معرّباً."""
    return has_arabic(tr) and not re.search("[\u0621-\u064a\ufb50-\ufefc]", tr) and bool(re.search("[A-Za-z]{2}", tr))


def english_redo(src, tr):
    """ترجمة محفوظة تُطلب من جديد: بقيت فيها كلمة بين وسمَي تأكيد، أو جملة، أو رمز حماية («⟧G1029⟧ الظل»)، أو تشكيل كثير في نص قصير («مُتّحِس»)."""
    bad = _TR_BROKEN.search(tr) if isinstance(tr, str) and isinstance(src, str) and len(tr) < 400 and not has_arabic(src) else None
    if bad and (bad.group(0) in "⟦⟧" and not re.search("[⟦⟧]", src) or bad.group(0) not in "⟦⟧" and len(tr) < 40) and len(re.findall("[A-Za-z]", src)) > 2 and "\ufffd" not in src:
        return True
    return isinstance(tr, str) and (marks_only(tr) or tag_word_left(src, tr) or bool(color_left(src, tr)) or bool(english_runs(src, tr)))


def english_runs_put(src, tr, said):
    """الجمل الباقية وقد تُرجمت وحدها (said) في مكانها."""
    masked, toks = protect(tr)
    for run in english_runs(src, tr):
        new = said.get(run)
        if new and has_arabic(new):
            masked = masked.replace(run, new.strip(" .…"), 1)
    return restore_tokens(masked, toks)


# ---------- كتابة الاسم الإنجليزي بالعربية: Roxxy «روكسي» ----------
_EN_NAME = {"Grace": "غريس", "Jane": "جين", "June": "جون", "Lee": "لي", "Lucy": "لوسي", "Smith": "سميث", "Chad": "تشاد", "Ivy": "آيفي", "John": "جون", "Mary": "ماري", "Karl": "كارل", "Kate": "كيت",
            "Rose": "روز", "Claire": "كلير", "Chloe": "كلوي", "Zoe": "زوي", "Alice": "أليس", "Jade": "جايد", "Eve": "إيف", "Eva": "إيفا", "Leo": "ليو", "Mia": "ميا", "Ryan": "رايان", "Kyle": "كايل", "Luke": "لوك",
            "Jack": "جاك", "James": "جيمس", "George": "جورج", "Joe": "جو", "Mike": "مايك", "Steve": "ستيف", "Sean": "شون", "Ian": "إيان", "Hugh": "هيو", "Jean": "جين", "Tyrone": "تايرون", "Yui": "يوي",
            "Henrietta": "هنرييتا", "Cedric": "سيدريك", "Diane": "ديان", "Louise": "لويز", "Michelle": "ميشيل", "Charlotte": "شارلوت", "Sophie": "صوفي", "Rachel": "راشيل", "Jennifer": "جينيفر", "Gothic": None}
_EN_LETTERS = [(re.compile(a), b) for a, b in (
    (r"^wh|^wr(?=i)", "و"), (r"^kn", "ن"), (r"^wr", "ر"), ("tch|ch", "تش"), ("sch|sh", "ش"), ("ph", "ف"), ("th", "ث"), ("ck", "ك"), ("qu", "كو"), ("gh(?=[aeiou])", "غ"), ("igh", "اي"), ("gh", ""), ("kh", "خ"), ("dg(?=e)", "دج"),
    (r"([b-df-hj-np-tv-z])\1", None), ("x", "كس"), (r"c(?=[eiy])", "س"), ("c", "ك"), (r"g(?=[eiy](?!r))", "ج"), ("g", "غ"),
    (r"(?<=.)[iy](?=[b-df-hj-np-tv-z]e(?:$|s$)|[rt]e)", "اي"), ("zh", "ج"), (r"(?<=.)ea$", "يا"), (r"(?<=h)ear", "ار"), (r"(?<=.)a(?=[b-df-hj-np-tv-z]e$)", "ي"), (r"(?<=[a-z][a-z])e$", ""), (r"^(?:ei|ai|ey|ay)", "اي"), ("ee|ea|ie|ei|ey|ay|ai|ii", "ي"), ("oo|ou|ow(?=.)", "و"), ("au|aw(?=.)", "او"),
    (r"^a", "ا"), (r"^e", "إ"), (r"^i", "إ"), (r"^o", "او"), (r"^u", "او"), (r"a", "ا"), (r"o", "و"), (r"u", "و"), (r"[iy]", "ي"), (r"e(?=r?$)", ""), (r"(?<=^.)e|(?<=^..)e(?=.$)", "ي"), (r"e", ""),
    ("b", "ب"), ("d", "د"), ("f", "ف"), ("h", "ه"), ("j", "ج"), ("k", "ك"), ("l", "ل"), ("m", "م"), ("n", "ن"), ("p", "ب"), ("q", "ك"), ("r", "ر"), ("s", "س"), ("t", "ت"), ("v", "ف"), ("w", "و"), ("z", "ز"))]


def english_name(name):
    """Whitescar «وايتسكار». كتابة تقريبية: للأسماء التي لا كتابة لها في اللعبة."""
    if name in _EN_NAME:
        return _EN_NAME[name]
    low, at, out = name.lower(), 0, ""
    while at < len(low):
        for rx, ar in _EN_LETTERS:
            m = rx.match(low, at)
            if m and m.end() > at:
                if ar is None:   # حرف مضاعف: يُكتب مرة
                    at += 1
                else:
                    out, at = out + ar, m.end()
                break
        else:
            at += 1
    return out
