# @arabizer-part indent=0
# ===================== اسم واحد كُتب بأكثر من شكل في اللعبة نفسها: «أجومون» و«أغومون» و«آغومون» =====================
# المترجم يكتب الاسم كل مرة كما يسمعه، فيظنه اللاعب شخصيتين. يُختار أكثر الأشكال وروداً في اللعبة ويُكتب في كل مكان.
# الشكل = كلمة عربية لا تكاد تأتي إلا في أسطر الاسم، وحروفها الساكنة حروفه. فلا يُمسّ اسمان كُتبا كتابة واحدة، ولا كلمة عادية.
_FORM_EN = [("ph", "f"), ("sh", "s"), ("ch", "s"), ("th", "t"), ("gh", "k"), ("x", "ks"), (r"c(?=[eiy])", "s"), ("[cgjkq]", "k"), ("v", "f"), ("p", "b"), ("d", "t"), ("z", "s"), ("[^bfkstrlmn]", "")]
_FORM_AR = str.maketrans("بفڤجغقكخسصزشثذظتطدضرلمن", "bffkkkkkssssssstttt" + "rlmn", "اأإآىيويةهحعءئؤ\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652ـ")
_FORM_PRE = r"(?<![ء-ي])([وف]?(?:[بلك]?ال|لل|[بلك])?)"
_FORM_NAME = re.compile(r"(?<![A-Za-z\\\[{<])[A-Z][a-z]+(?:[A-Z][a-z]+)*(?![A-Za-z\]}>])")


def _form_names(s):
    """أسماء النص، ومعها الاسم داخل المركب: «MetalGreymon» فيه «Greymon» أيضاً."""
    names = set(_FORM_NAME.findall(s))
    return names | {p for n in names for p in re.findall("[A-Z][a-z]{3,}", n)}


def _form_en(n):
    n = n.lower()
    for a, b in _FORM_EN:
        n = re.sub(a, b, n)
    return re.sub(r"(.)\1+", r"\1", n)


def _form_ar(w):
    return re.sub(r"(.)\1+", r"\1", w.translate(_FORM_AR))


def _form_like(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def _form_near(a, b):
    """قرب الكتابتين حرفاً حرفاً، والجيم والغين والقاف والهمزات عنده سواء."""
    same = str.maketrans("غقأإآى", "ججاااي")
    return _form_like(a.translate(same), b.translate(same))


def _form_same(a, b):
    """الساكنة نفسها، أو ينقص اسماً طويلاً واحد منها («ابرامون»). «راف» لا تساوي «رافين»: قد تكون اسم دلع."""
    return a == b or max(len(a), len(b)) >= 5 and _form_like(a, b) >= 0.85


def _form_stems(w):
    """الكلمة بلا سوابقها: «ولابرامون» ← «لابرامون». كل تقسيم ممكن، والكلمة نفسها أولاً."""
    out = [w]
    for p in ("وال", "فال", "بال", "كال", "لل", "ال", "ول", "وب", "فل", "و", "ف", "ب", "ل"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            out.append(w[len(p):])
    return out


def name_forms(mem, known=None):
    """{الاسم: (كتابته، [كتاباته الأخرى])} من ترجمات لعبة واحدة. known: أسماء كتابتها معروفة (القاموس)."""
    lines, rows, total, low, high = [], {}, collections.Counter(), collections.Counter(), collections.Counter()
    for k, v in paced(mem.items()):
        if not isinstance(k, str) or not isinstance(v, str) or len(k) >= 1500 or not re.search("[ء-ي]", v):
            continue
        low.update(set(re.findall(r"\b[a-z]{3,}\b", k)))
        names = {n for n in _form_names(k) if len(n) > 2}
        high.update(names)
        raw = set(re.findall("[ء-ي]{3,}", v))
        words = {s for w in raw for s in _form_stems(w)}
        total.update(words)
        if names:
            lines.append((names, words, raw))
        for n in names:
            rows.setdefault(n, collections.Counter()).update(words)
    like = {}
    for n, c in rows.items():
        bones = _form_en(n)
        if high[n] < 5 or not bones or low[n.lower()] * 20 >= high[n] or n in _CAST_NOT or n in _LEFT_KIN or n.lower() in _PLAIN_WORDS or is_sound(n):
            continue
        short = len(bones) < 3   # «Miu»: ساكن واحد، فيلزم تطابقه وكثرته
        need, sure = (max(4, 0.03 * high[n]), 0.97) if short else (1, 0.9)
        forms = {w: x for w, x in c.items() if x >= need and x >= sure * total[w] and len(w) <= len(n) + 4
                 and (_form_ar(w) == bones if short else _form_like(_form_ar(w), bones) >= 0.75)}
        if not forms:
            continue
        top = max(forms.values())
        whole = {w: x for w, x in forms.items() if _form_ar(w) == bones and x * 4 >= top} or forms
        best = (known or {}).get(n) or max(whole, key=lambda w: (whole[w], len(w), w))
        if forms.get(best, 0) >= 3 and not best.startswith("ال"):
            like[n] = (best, {w for w in forms if w != best and (short or _form_near(w, best) >= 0.7 and _form_same(_form_ar(w), _form_ar(best)))})
    bests = {b for b, _o in like.values()}
    alone, seen = collections.Counter(), collections.Counter()
    for names, words, raw in lines:   # الشكل الآخر يأتي مكان الاسم لا معه: «تعاملكم» في سطر فيه «تاكوما» كلمة عادية
        for n in names & set(like):
            best, forms = like[n]
            mine = {w for r in raw if best not in _form_stems(r) for w in _form_stems(r)}   # «ابرامون» من «لابرامون» نفسها ليست شكلاً آخر
            for w in forms & mine:
                seen[n, w] += 1
                alone[n, w] += best not in words
    out = {}
    for n, (best, forms) in like.items():
        others = set()
        for w in forms:
            core = max(_form_stems(w), key=lambda s: (_form_near(s, best), len(s)))   # «وأجومون» ← «أجومون»: الواو تبقى
            if core not in bests and alone[n, w] >= 0.8 * seen[n, w] and not any(s in bests for s in _form_stems(w)):
                others.add(core)
        known_well = high[n] >= 12 and rows[n][best] >= 0.6 * high[n]   # الاسم وحده في نص ومترجَم بمعناه («Tyrannomon» ← «طغيان»)
        if others or known_well:
            out[n] = (best, sorted(others, key=len, reverse=True))
    return out


def name_forms_fix(src, tr, forms):
    """الأسماء في سطر واحد بكتابة واحدة، بسوابقها («وأجومون» ← «وآغومون»)."""
    for n in _form_names(src) & set(forms):
        best, others = forms[n]
        if src.strip() == n and len(tr.split()) < 4 and not any(s in tr for s in [best] + others) and has_arabic(tr):
            return best
        if re.search("[A-Za-z]%s|%s[A-Z]" % (n, n), src):   # «WarGreymon» كله في كلمة واحدة: لا يُختصر إلى جزئه
            others = [o for o in others if _form_ar(o) == _form_en(n)]
        if not others:
            continue
        tr = re.sub(_FORM_PRE + "(%s)(?![ء-ي])" % "|".join(map(re.escape, others)), lambda m: m.group(0) if best in _form_stems(m.group(0)) else m.group(1) + best, tr)
    return tr


def name_forms_repair(mem, mine=None, known=None):
    """يوحّد كتابة الأسماء في ترجمات لعبة واحدة في مكانها، إلا ما كتبه اللاعب بيده. يعيد {النص: ترجمته الجديدة}."""
    forms, fixed = name_forms(mem, known), {}
    if not forms:
        return fixed
    for k, v in paced(mem.items()):
        if isinstance(k, str) and isinstance(v, str) and (mine or {}).get(k) != v:
            new = name_forms_fix(k, v, forms)
            if new != v:
                fixed[k] = new
    mem.update(fixed)
    return fixed
