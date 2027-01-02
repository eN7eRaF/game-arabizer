# @arabizer-part indent=0
# ---------------- أصوات الكلام (Hm، Ugh، Хм، えっ) ----------------
# المترجم يقرؤها كلمات أو اختصارات: «Hm?» ← «جلالة الملك؟»، وMmm ← «ط ط ط»، وWhoa ← «قف». فلا تُرسل إليه: الجدول يعطي مقابلها
# بطوله وعلاماته، وتُترجم بقية الجملة وحدها. الجدول وافق عليه صاحب المشروع (DECISIONS.md، 2027-01-01).

# المقابل العربي | الحرف الذي يُمدّ | كتابات الصوت بأقصر طولها. كل حرف زائد في الأصل حرف زائد في العربي (Hmmmm ← هممممم)
_SOUND_TABLE = [
    ("همم", "م", "hm хм hrm hmh"),
    ("ممم", "م", "mm мм mnh mn mngh mh mhn hmnh mnm"),
    ("أها", "ا", "mhm mmhm mmhmm uhhuh aha угу ага"),
    ("تؤ تؤ", "", "uhuh nuhuh неа"),
    ("هاه", "ا", "huh hunh"),
    ("إيه", "ي", "eh э"),
    ("أمم", "م", "um erm эм"),
    ("آآ", "آ", "uh er ээ"),
    ("أوه", "و", "oh uoh ouh ohgh ongh ngoh о ох ой"),
    ("أووه", "و", "ooh ooo uooh ngooh whoa woah whoah ого оо"),
    ("آه", "آ", "ah aaa anhh ах аа"),
    ("واو", "ا", "wow вау"),
    ("أوو", "و", "aw uww"),
    ("آي", "آ", "ow ай"),
    ("آخ", "آ", "ouch"),
    ("أرغ", "ر", "argh urgh agh"),
    ("نغه", "غ", "ngh нгх нгхх nh hn nnh nngg"),
    ("هنغ", "ن", "hng hngh"),
    ("أفف", "ف", "ugh"),
    ("أوف", "و", "oof"),
    ("ممف", "م", "mph mmph mmf mff mnf"),
    ("آك", "آ", "ack"),
    ("غاه", "ا", "gah"),
    ("غوه", "و", "guh"),
    ("أووف", "و", "phew whew фух уф"),
    ("هاه", "ا", "hah haa ха"),
    ("هه", "ه", "heh хе"),
    ("ها", "ا", "ha"),
    ("بفف", "ف", "pft pfft pff пф psh"),
    ("همف", "م", "hmph humph hmpf hrmph"),
    ("باه", "ا", "bah"),
    ("تش", "ش", "tch тц"),
    ("تسك", "س", "tsk"),
    ("يع", "ع", "ew фу"),
    ("ششش", "ش", "sh shh тсс шш"),
    ("بسست", "س", "pst psst псс"),
    ("أوبس", "و", "oops whoops woops упс"),
    ("ياي", "ا", "yay"),
    ("ووهوو", "و", "woohoo"),
    ("إييي", "ي", "eek eep ihh"),
    ("كياا", "ا", "kya kyaa kyah"),
    ("غررر", "ر", "grr grrh гр грр"),
    ("بررر", "ر", "brr бр брр"),
    ("ززز", "ز", "zzz"),
    ("احم", "م", "ahem кхм"),
    ("أتشو", "و", "achoo апчхи"),
    ("هيك", "ي", "hic"),
    ("نيا", "ا", "nya ня"),
    ("مواه", "ا", "mwah чмок"),
]
# اليابانية: تعبير (بالهيراغانا)، والمقابل، والحرف الذي يُمدّ، والطول الذي لا مدّ قبله. الترتيب مهم: الأخص أولاً
_SOUND_JA = [(re.compile(p), ar, st, n) for p, ar, st, n in [
    (r"ふ[ーうぅ]*む[ーぅっ]*", "همم", "م", 2), (r"う[ーぅう]*ー[ーぅう]*ん|んー+っ?", "همم", "م", 2), (r"ん{2,}", "ممم", "م", 2),
    (r"はあ|はぁ[ーぁっ]*|はー+っ?", "هاه", "ا", 2), (r"へ[ーえぇ]+っ?", "هاه", "ا", 2),
    (r"え[っー]*と[ーぉ]*|ええっ?と[ーぉ]*", "أمم", "م", 2), (r"え[ーえぇ]*っ*", "إيه", "ي", 1), (r"あー+", "آآ", "آ", 2),
    (r"あ[あぁ]*っ*", "آه", "آ", 2), (r"おお+っ+", "أووه", "و", 2), (r"お[ーおぉ]*っ*", "أوه", "و", 2), (r"うわ[ーあぁ]*っ*", "أووه", "و", 2),
    (r"わ[ーあぁ]+っ*", "واو", "ا", 2), (r"いた[ーぁ]*っ+|痛っ+", "آي", "آ", 2), (r"うぐ[ーぅ]*っ+|ぐ[ーぅ]*っ+", "أرغ", "ر", 2),
    (r"んぐ?っ+|んぐ[ーぅ]*", "نغه", "غ", 2), (r"うえっ+|うげ[ーぇ]*っ*", "يع", "ع", 2), (r"う[うぅ]+っ*|うっ+", "أفف", "ف", 2),
    (r"む[ーぅ]*ぐ[ーぅ]*っ*", "ممف", "م", 2), (r"ふ[ーうぅ]+っ*", "أووف", "و", 2), (r"へっ+", "هه", "ه", 1), (r"はっ+", "ها", "ا", 1),
    (r"ぷっ+", "بفف", "ف", 1), (r"ふんっ*", "همف", "م", 2), (r"ちっ+", "تش", "ش", 1), (r"し[ーぃ]+っ*|しっ+", "ششش", "ش", 2),
    (r"わ[ーぁ]*い[ーぃ]*っ*", "ياي", "ا", 3), (r"ひ[ーぃ]+っ*|ひっ+", "إييي", "ي", 2), (r"きゃ[ーあぁ]*っ*", "كياا", "ا", 3),
    (r"ぐ?るる+", "غررر", "ر", 3), (r"ぶるぶる", "بررر", "ر", 4), (r"[こご]ほんっ?", "احم", "م", 3), (r"はっ?くしょ[ーん]*", "أتشو", "و", 5),
    (r"にゃ[ーあぁ]*ん?っ*", "نيا", "ا", 2), (r"ちゅ[ーぅ]*っ*", "مواه", "ا", 2)]]
_SOUND_LAUGH = [(re.compile(p), pre, unit, ch) for p, pre, unit, ch in [
    (r"(?:ha+h*){2,}|(?:ха+х*){2,}|は{2,}ー*っ*", "", "ها", "haхaは"), (r"a+(?:ha+h*){2,}|а+(?:ха+х*){2,}|あは{2,}ー*っ*", "آ", "ها", "hхは"),
    (r"[mb]wa+h*(?:ha+h*)+", "موا", "ها", "h"),
    (r"(?:he+h*){2,}|(?:хе+х*){2,}|え?へ{2,}ー*っ*", "", "هي", "hхへ"), (r"(?:hi+h*){2,}|te+he+|(?:хи+х*){2,}|い?ひ{2,}ー*っ*|う?ふ{2,}ー*っ*", "", "هي", "htхひふ"),
    (r"(?:ho+h*){2,}|(?:хо+х*){2,}|お?ほ{2,}ー*っ*", "", "هو", "hхほ")]]
# وصف الصوت لا الصوت: بين نجمتين أو قوسين («‎*sigh*‎»)، أو هو النص كله بعلامته («Sigh...»)
_SOUND_ACTS = {"sigh": "تنهد", "sighs": "تنهد", "gasp": "شهقة", "gasps": "شهقة", "gulp": "بلع ريق", "gulps": "بلع ريق", "yawn": "تثاؤب",
               "yawns": "تثاؤب", "sob": "نحيب", "sobs": "نحيب", "вздох": "تنهد"}
# قد تكون لقباً أو وحدة أو اسم زر: بأحرف كبيرة لا تُحوَّل إلا بعلامة كلام (HM? HM...)
_SOUND_ABBR = {"HM", "MM", "ER", "UM", "HA", "EW", "AA", "EH", "AH", "UH", "OW", "OH", "AW", "SH", "ХМ", "ММ",
               "HRM", "MN", "MH", "NH", "HN", "MNM", "MFF", "MPH", "PSH"}


def _sound_runs(w):
    """[(الحرف، تكراره)]."""
    return [(m.group(1), len(m.group(0))) for m in re.finditer(r"(.)\1*", w)]


_SOUND_INDEX = {}
for _ar, _st, _forms in _SOUND_TABLE:
    for _f in _forms.split():
        _SOUND_INDEX.setdefault("".join(c for c, _n in _sound_runs(_f)), []).append((_sound_runs(_f), len(_f), _ar, _st, _forms.split()[0]))
_SOUND_LATIN = r"A-Za-zА-Яа-яЁё"
_SOUND_LEX = re.compile(r"(?P<t>⟦[^⟧]*⟧)|(?P<w>[%s]+(?:-[%s]+)*|[ぁ-ゖァ-ヺー痛]+)|(?P<o>[^\W_]+)|(?P<s>\s+)|(?P<p>.)" % ((_SOUND_LATIN,) * 2), re.S)
_SOUND_QUICK = re.compile(r"[%sぁ-ゖァ-ヺ]" % _SOUND_LATIN)
_SOUND_END = set(".!?…~～〜♥♡♪♫★☆。！？,،、—–―-")  # ما يفصل الصوت عن بقية الكلام
_SOUND_OPEN, _SOUND_CLOSE = set("\"'“‘«(（「『*"), set("\"'”’»)）」』*")
_SOUND_AR = str.maketrans({",": "،", "、": "،", "?": "؟", "？": "؟", "！": "!", "。": ".", "「": "«", "」": "»", "『": "«", "』": "»"})


def _sound_stretch(ar, letter, extra):
    i = ar.rfind(letter) if letter else -1
    return ar if extra <= 0 or i < 0 else ar[:i] + letter * extra + ar[i:]


_SOUND_MEMO = {}


def _sound_word(w):
    """(المقابل، اسم صفه) لكلمة هي صوت، أو None. لا تنظر إلى ما حولها: ذلك في _sound_scan."""
    if w not in _SOUND_MEMO:
        if len(_SOUND_MEMO) > 20000:
            _SOUND_MEMO.clear()
        _SOUND_MEMO[w] = _sound_word_new(w)
    return _SOUND_MEMO[w]


def _sound_word_new(w):
    low = w.lower()
    if re.match(r"[ぁ-ゖァ-ヺー痛]", low):
        low = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in low)
    flat, parts = low.replace("-", ""), low.split("-")
    if len(parts) > 1 and len(parts[-1]) > 1 and all(len(p) == 1 and parts[-1].startswith(p) for p in parts[:-1]):  # تأتأة: O-oh
        last = _sound_word(parts[-1])
        return ("-".join([last[0][0]] * (len(parts) - 1) + [last[0]]), last[1]) if last else None
    for rx, pre, unit, ch in _SOUND_LAUGH:
        if rx.fullmatch(flat):
            n = len(re.findall("[%s](?=[aeiaеиоoaа])|[はへひふほ]" % re.escape(ch), flat)) or 2
            return pre + unit * (n - (1 if pre == "موا" else 0)), "ha"
    if not re.match("[a-zа-яё]", low):
        for rx, ar, st, n in _SOUND_JA:
            if rx.fullmatch(low):
                return _sound_stretch(ar, st, len(low.replace("っ", "")) - n), "ja"
        return None
    runs, best = _sound_runs(flat), None
    for base, size, ar, st, row in _SOUND_INDEX.get("".join(c for c, _n in runs), ()):
        if all(n >= m for (_c, n), (_d, m) in zip(runs, base)) and (best is None or size > best[0]):
            best = (size, ar, st, row)
    if best:
        return _sound_stretch(best[1], best[2], len(flat) - best[0]), best[3]
    if len(parts) > 1:  # أصوات موصولة: Ah-uh
        got = [_sound_word(p) for p in parts]
        return ("-".join(g[0] for g in got), got[-1][1]) if all(got) else None
    return None


def is_sound(w):
    """كلمة واحدة هي صوت كلام: ليست اسماً ولا كلمة إنجليزية كُتبت بحروفها."""
    return bool(_sound_word((w or "").strip()))


def _sound_scan(masked, names=()):
    """(الأجزاء، المجموعات): كل مجموعة أصوات متتالية منفصلة بعلاماتها عما حولها (أول جزء، آخر جزء)."""
    parts = [(m.lastgroup, m.group(0)) for m in _SOUND_LEX.finditer(masked)]
    n, groups, i = len(parts), [], 0
    words = [p for p in parts if p[0] in "wo"]
    marks = {c for k, t in parts if k == "p" for c in t if c in _SOUND_END and c not in ",،、-"}
    strong = bool(marks - {"."}) or ".." in masked
    mixed = any(c.islower() for k, t in words for c in t)

    def sound(j):
        k, t = parts[j]
        if k != "w" or t.lower() in names:
            return None
        if t.lower() == "а":  # حرف عطف في الروسية، وصوت استغراب حين يكون وحده سؤالاً
            return ("هاه", "huh") if j + 1 < n and parts[j + 1][1] == "?" else None
        if t.lower() in _SOUND_ACTS:
            a, b = parts[j - 1][1] if j else "", parts[j + 1][1] if j + 1 < n else ""
            inside = (a, b) in (("*", "*"), ("(", ")"), ("[", "]")) or (len(words) > 1 and all(x[1].lower() in _SOUND_ACTS for x in words))
            return (_SOUND_ACTS[t.lower()], t.lower()) if inside or (len(words) == 1 and marks) else None
        return _sound_word(t)
    while i < n:
        if not sound(i):
            i += 1
            continue
        a = b = i
        while True:  # Ha ha، Mm mm: الأصوات بينها مسافات فقط
            j = b + 1
            while j < n and parts[j][0] in "st":
                j += 1
            if j < n and j > b + 1 and sound(j):
                b = j
            else:
                break
        i = b + 1
        # ما قبلها: أول النص أو علامة. وما بعدها: علامة أو آخر النص
        p = a - 1
        while p >= 0 and (parts[p][0] in "st" or parts[p][1] in _SOUND_OPEN):
            p -= 1
        q = b + 1
        while q < n and (parts[q][0] in "st" or parts[q][1] in _SOUND_CLOSE):
            q += 1
        if p >= 0 and parts[p][1] not in _SOUND_END and parts[p][1] not in ":：" and not (groups and groups[-1][1] == p):  # «‎*gulp* *gulp*‎»
            continue
        closed = b + 1 < n and parts[b + 1][1] in ("*", ")", "）", '"', "”", "»", "」", "』")
        if q < n and not closed and parts[q][1] not in _SOUND_END:
            continue
        first = parts[a][1]
        nxt = parts[q][1] if q < n else ""
        if a == b:
            if len(words) == 1 and not strong:  # تسمية لا كلام: HM، MM، mm، え
                if first in _SOUND_ABBR or first in ("mm", "мм") or (len(first) == 1) or (not marks and first.lower() == "er"):
                    continue
            elif first in _SOUND_ABBR and nxt in (",", ".", "،") and mixed and ".." not in "".join(t for _k, t in parts[q:q + 2]):
                continue  # «HM, the King»
            if first.lower() in ("о", "э") and not nxt:
                continue  # حرف جر في الروسية
            if len(first) == 1 and "ぁ" <= first <= "ヺ" and nxt not in ("?", "？", "！", "!", "…"):
                continue
        groups.append((a, b))
    return parts, groups, sound


def _sound_text(parts, a, b, sound, toks):
    """الأجزاء ‎[a:b)‎ بالعربي: الأصوات بمقابلها، والعلامات العربية، والرموز كما هي."""
    out = []
    for j in range(a, b):
        k, t = parts[j]
        if k == "w":
            s = sound(j)
            nxt = next((x[1] for x in parts[j + 1:] if x[0] == "p"), "")
            if t.lower() == "э" and nxt != "?":
                s = ("آآ", "uh")
            out.append(s[0] if s else t)
        else:
            out.append(t if k == "t" else t.translate(_SOUND_AR))
    return _sound_back("".join(out), toks)


def _sound_back(s, toks):
    for _ in range(4):
        new = re.sub(r"⟦(\d+)⟧", lambda m: toks[int(m.group(1))] if int(m.group(1)) < len(toks) else m.group(0), s)
        if new == s:
            break
        s = new
    return s


def sound_split(text, names=()):
    """(بالعربي قبل، ما يُترجم، بالعربي بعد) لنص أوله أو آخره أو كله صوت، أو None. الكل صوت ← ما يُترجم فارغ."""
    if not isinstance(text, str) or not _SOUND_QUICK.search(text) or has_arabic(text):
        return None
    masked, toks = protect(text)
    parts, groups, sound = _sound_scan(masked, names)
    if not groups:
        return None
    inside = {j for a, b in groups for j in range(a, b + 1) if parts[j][0] == "w"}

    def other(j):  # كلام غير الأصوات، أو متغير يحل محل كلمة ([name]، %s)
        k, t = parts[j]
        return j not in inside and (k in "wo" or (k == "t" and not re.match(r"[<{\\&\[\]](?![A-Za-z_]\w*\])(?!\d)", _sound_back(t, toks))))
    rest = [j for j in range(len(parts)) if other(j)]
    if not any(parts[j][0] in "wo" for j in rest):
        return _sound_text(parts, 0, len(parts), sound, toks), "", ""
    lo, hi, n = 0, len(parts), len(parts)
    if any(a < rest[0] for a, _b in groups):
        lo = rest[0]
        while lo and parts[lo - 1][0] == "p" and parts[lo - 1][1] in _SOUND_OPEN and (lo < 2 or parts[lo - 2][0] != "w"):
            lo -= 1  # «"Hm?" "What?"»: علامة الفتح للجملة التالية
    if any(b > rest[-1] for _a, b in groups):
        hi = rest[-1] + 1
        while hi < n and parts[hi][0] in "pt" and parts[hi][1] not in ",،、—–-" and parts[hi][1] not in _SOUND_OPEN - _SOUND_CLOSE:
            hi += 1
    if lo == 0 and hi == n:
        return None  # الأصوات في الوسط فقط: sound_mask
    while hi < n and hi - 1 > lo and parts[hi - 1][1] == "*":
        hi -= 1
    # علامة إغلاق فتحتها مع الصوت: تبقى خارج ما يُترجم
    body = "".join(t for _k, t in parts[lo:hi])
    while hi - 1 > lo and parts[hi - 1][0] in "ps" and (parts[hi - 1][0] == "s" or (
            parts[hi - 1][1] in "\"”»」』)）" and body.count(parts[hi - 1][1]) % 2 == 1
            and not any(o in body for o, c in zip("“«「『(（", "”»」』)）") if c == parts[hi - 1][1]))):
        hi -= 1
        body = "".join(t for _k, t in parts[lo:hi])
    head = _sound_text(parts, 0, lo, sound, toks)
    if head and not head[-1].isspace() and re.search("[ぁ-ヺ]", "".join(t for _k, t in parts[:lo])) and head[-1] not in "«\"'(":
        head += " "
    return head, _sound_back(body, toks), _sound_text(parts, hi, n, sound, toks)


def sound_mask(masked, toks, names=()):
    """صوت بين جملتين («Yes. Hm? What?»): يُحفظ مكانه رمزاً محمياً مقابله العربي، فلا يقرؤه المترجم ولا ينقطع الكلام."""
    parts, groups, sound = _sound_scan(masked, names)
    for a, b in reversed(groups):
        toks.append(_sound_text(parts, a, b + 1, sound, toks))
        parts[a:b + 1] = [("t", "⟦%d⟧" % (len(toks) - 1))]
    return "".join(t for _k, t in parts)


# ---------- الترجمات المحفوظة قبل الجدول ----------
# ما كتبه المترجم مكان الصوت، لكل صف (بلا تشكيل ولا همزات). غيره لا يُمس: «نعم» لـ Mhm و«رائع» لـ Wow صحيحان
_SOUND_BAD = {k: re.compile(v) for k, v in {
    "hm": r"(?:يا )?(?:جلالة الملك|صاحب[ةه]? الجلالة|حسنا)|(?:نظام )?(?:ادارة )?الموارد البشرية|هرم+",
    "mm": r"[طش](?: [طش])*|حسنا|ملم|مليمتر|منه|مهه?|مها|مهن?|من|مان|منح", "mhm": r"[طش](?: [طش])+|جلالة الملك",
    "um": "واحد", "uh": "واحد|خطا|يخطئ|اخطا|اخطات", "ooh": "قف|توقف", "aw": "واو|عذرا|(?:فصيل )?عبد الواحد", "ow": "واو|نعم", "ouch": "واو",
    "oof": "عفوا", "pst": "توقيت المحيط الهاد[يئ]ء?", "mph": r"(?:ميلا? )+في الساعة|ميل/ساعة|فهيم|ام اف اف", "pft": "بس", "grr": r"[غج]رام|جر+", "ngh": "ان جي اتش", "hng": "ان جي اتش", "ugh": "لاف", "ahem": "مهم",
    "gulp": "جلب|غلب", "gasp": "اللحظات|غاسب"}.items()}
_SOUND_NEVER = re.compile(r"(?:نظام )?(?:ادارة )?الموارد البشرية|فهيم|جلالة الملك|صاحب[ةه]? الجلالة|[طش](?: [طش])+|ان جي اتش|(?:فصيل )?عبد الواحد|توقيت المحيط الهاد[يئ]ء?")  # في أي مكان
_SOUND_ROYAL = re.compile(r"majest|highness|\bgrace\b|\bking|queen|величеств|высочеств|корол|陛下|殿下|王", re.I)
_SOUND_BAD_ANY = re.compile("موارد|ميل|فهيم|رام|جر|هرم|بس|(?<![ء-ي])م[نها]|جلال|حسن|قف|ا[تن] جي|إن جي|واو|خط|طئ|عذر|عبد|عفو|محيط|واحد|لاف|مهم|لب|حظات|غاسب|نعم|ملم|مليم|(?<![ء-ي])[طش](?![ء-ي])|جَ|جُ|حَ")
# أول الجملة وقد ابتلع المترجم الفاصلة: «Aww, man» ← «واو يا رجل»
_SOUND_GLUED = {"aw": re.compile("واو (?=.)"), "uh": re.compile("خطا (?=.)"), "ooh": re.compile("قف (?=.)")}
# غربلة سريعة للأصل: ذاكرة اللعبة عشرات الآلاف من الجمل، وأكثرها بلا صوت
_SOUND_SRC = re.compile("(?<![%s])(?:%s)(?![%s])|[ぁ-ヺ]" % (_SOUND_LATIN, "|".join(sorted(
    {"".join(c + "+" for c in k) for k, v in _SOUND_INDEX.items() if any(x[4] in _SOUND_BAD for x in v)} | set(_SOUND_ACTS))), _SOUND_LATIN), re.I)
_SOUND_SEG = re.compile(r"(?:[^\W_]|[\u064B-\u0652\u0670])+(?:[ \u00a0](?:[^\W_]|[\u064B-\u0652\u0670])+)*")


def _sound_plain(s):
    return re.sub("[أإآ]", "ا", re.sub("[\u064B-\u0652\u0670\u0640]", "", s)).replace("\u00a0", " ")


def sound_fix(src, tr, names=()):
    """الترجمة وقد صُحّح فيها ما كُتب مكان الصوت خطأً، والباقي كما هو بلا ترجمة جديدة."""
    if not isinstance(tr, str) or not isinstance(src, str) or not _SOUND_BAD_ANY.search(tr) or not _SOUND_SRC.search(src):
        return tr
    masked, toks = protect(src)
    parts, groups, sound = _sound_scan(masked, names)
    if not groups:
        return tr
    said = []  # (صفوف المجموعة، مقابلها)
    for a, b in groups:
        said.append(({sound(j)[1] for j in range(a, b + 1) if parts[j][0] == "w" and sound(j)}, _sound_text(parts, a, b + 1, sound, toks)))
    inside = {j for a, b in groups for j in range(a, b + 1)}
    rest = [j for j, p in enumerate(parts) if p[0] in "wo" and j not in inside]
    mtr, ttoks = protect(tr)
    segs = [(m.start(), m.end(), _sound_plain(m.group(0))) for m in _SOUND_SEG.finditer(re.sub("⟦[^⟧]*⟧", lambda m: "\x00" * len(m.group(0)), mtr))]

    def bad(rows, seg):
        return any(r in _SOUND_BAD and _SOUND_BAD[r].fullmatch(seg) for r in rows)
    if not rest:
        if any(bad(rows, s[2]) for rows, _t in said for s in segs):
            return _sound_text(parts, 0, len(parts), sound, toks)
        return tr
    edits = {}
    if groups[0][0] < rest[0] and segs and bad(said[0][0], segs[0][2]):
        edits[0] = said[0][1]
    elif groups[0][0] < rest[0] and segs and any(x in _SOUND_GLUED and _SOUND_GLUED[x].match(segs[0][2]) for x in said[0][0]):
        a, b, _t = segs[0]
        segs[0], edits[0] = (a, a + mtr[a:b].index(" "), ""), said[0][1]
    if groups[-1][1] > rest[-1] and len(segs) > 1 and bad(said[-1][0], segs[-1][2]):
        edits[len(segs) - 1] = said[-1][1]
    left = [n for n, s in enumerate(segs) if n not in edits and _SOUND_NEVER.fullmatch(s[2])] if not _SOUND_ROYAL.search(src) else []
    mid = [t for (a, b), (rows, t) in zip(groups, said) if rest[0] < a and b < rest[-1]
           and any(r in _SOUND_BAD and _SOUND_BAD[r].fullmatch(segs[x][2]) for x in left for r in rows)]
    if left and len(left) == len(mid):
        edits.update(zip(left, mid))
    if not edits:
        return tr
    for n in sorted(edits, reverse=True):
        mtr = mtr[:segs[n][0]] + edits[n] + mtr[segs[n][1]:]
    return _sound_back(mtr, ttoks)


_SOUND_LATIN_LEFT = re.compile(r"(?<![\w'’\-\[{\\/])[A-Za-z]{2,}(?:-[A-Za-z]+)*(?![\w'’\-\]}=/])")


def sound_left(src, tr, names=()):
    """صوت في الأصل تركه المترجم بحروفه («أنت...؟ Anhhh!») ← مقابله العربي. ما ليس صوتاً منفصلاً في الأصل لا يُمس."""
    left = {w.lower() for w in _SOUND_LATIN_LEFT.findall(tr) if is_sound(w)} if isinstance(tr, str) and isinstance(src, str) else ()
    if not left:
        return tr
    if not has_arabic(tr):
        got = sound_split(src, names) if src.strip() == tr.strip() else None
        return got[0] if got and not got[1] else tr
    parts, groups, sound = _sound_scan(protect(src)[0], names)
    said = {parts[j][1].lower(): sound(j)[0] for a, b in groups for j in range(a, b + 1) if parts[j][0] == "w" and sound(j)}
    if not left & set(said):
        return tr
    mtr, toks = protect(tr)
    return _sound_back(_SOUND_LATIN_LEFT.sub(lambda m: said.get(m.group(0).lower(), m.group(0)), mtr), toks)


def sounds_repair(mem, mine=None, names=(), one_game=True):
    """يصحح الأصوات والكلمات (saved_fix) في ذاكرة ترجمة في مكانها، إلا ما كتبه اللاعب بيده (mine). يعيد {النص: ترجمته الجديدة}.
    one_game=False: ذاكرة ألعاب كثيرة، فالاسم الواحد قد يكون لشخصيتين ولا يُصحَّح جنسه ولا كتابته (left_names.py)."""
    fixed = {}
    for k, v in paced(mem.items() if isinstance(mem, dict) else ()):
        new = saved_fix(k, v, names) if isinstance(v, str) else v
        if new != v and (mine or {}).get(k) != v:
            fixed[k] = new
    mem.update(fixed) if fixed else None
    if one_game and isinstance(mem, dict):
        fixed.update(game_repair(mem, mine))
    return fixed


def sound_misread(key, tr):
    """مفتاح ذاكرة الشاشة بلا علامات («hm what is it»): الصوت الخاطئ في أوله أو آخره يكفي لطلب ترجمته من جديد."""
    if not _SOUND_BAD_ANY.search(tr):
        return False
    words, segs = key.split(), [_sound_plain(x) for x in _SOUND_SEG.findall(tr)]
    if not words or not segs:
        return False
    return any(s and s[1] in _SOUND_BAD and _SOUND_BAD[s[1]].fullmatch(seg)
               for s, seg in ((_sound_word(words[0]), segs[0]), (_sound_word(words[-1]), segs[-1])))


def manual_all():
    """{النص: ترجمة} ما كتبه اللاعب بيده في كل ألعابه: الذاكرة المشتركة لا تعرف لعبة النص."""
    import glob
    out = {}
    for p in glob.glob(os.path.join(CACHE_DIR, "manual", "*.json")):
        try:
            with open(p, encoding="utf-8") as f:
                out.update(json.load(f))
        except Exception:  # noqa
            continue  # ملف تالف: manual_load يتجاهله أيضاً
    return out


def _shown_fix(src, shown, wrap=0):
    """كما saved_fix لنص كُتب للعبة بحروف متصلة معكوسة. يعيد الجديد أو None."""
    plain = unarabize(shown) if has_arabic(shown) else None
    new = saved_fix(src, plain) if plain else None
    return arabize(match_lines(src, new), "reshape_reverse", wrap) if new and new != plain else None


def unity_sounds(root):
    """ملفات XUnity في اللعبة تسبق الذاكرة المشتركة: تُصحَّح أصواتها قبل التشغيل. يعيد عدد ما تغيّر."""
    n, mine = 0, manual_all()
    for path in _xunity_files(root):
        if files_fixed([path]):
            continue
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                lines = f.read().split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        ch = 0
        for i, ln in paced(enumerate(lines)):
            m = re.search(r"(?<!\\)=", ln)
            if not m or ln.startswith("//"):
                continue
            src = ln[:m.start()].replace("\\=", "=").replace("\\n", "\n")
            end = "\r" if ln.endswith("\r") else ""
            val = ln[m.end():].rstrip("\r").replace("\\=", "=").replace("\\n", "\n")
            new = _shown_fix(src, val) if src not in mine else None
            if new:
                lines[i] = ln[:m.end()] + new.replace("\n", "\\n").replace("=", "\\=") + end
                ch += 1
        if ch:
            try:
                tmp = "%s.%d.tmp" % (path, threading.get_ident())   # قد يصححه خيطان معاً (فتح البرنامج، وتشغيل اللعبة)
                with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                    f.write("\n".join(lines))
                os.replace(tmp, path)
                n += ch
            except OSError:
                continue
        files_fixed_mark([path])
    return n


def ue_sounds(root):
    """الشيء نفسه لملف ترجمة ألعاب Unreal أثناء اللعب (ar.tsv)."""
    fixed, mine = {}, manual_all()
    for md in ue_live_mod_dirs(root):
        for k, v in _ue_tsv_rows(os.path.join(md, "ar.tsv")):
            if "\v" in k or k in mine:
                continue
            plain = (unarabize(v) or "") if has_arabic(v) else ""
            new = saved_fix(k, plain)
            if new != plain:
                fixed[k] = new
    return ue_live_save(root, fixed, lambda m: None) if fixed else 0
