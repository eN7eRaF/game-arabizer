# @arabizer-part indent=0
# ===================== جنس المتكلم والمخاطَب: «أنا سعيدة» من Lena، و«هل تعرفين» لها =====================
# الإنجليزية لا تكتب جنس I وyou، فيكتبهما المترجم مذكراً. يُعرفان من السطر (Mom نداءً، I'm your sister)، ومن صاحب السطر في ملفات
# اللعبة (said)، وجنس كل شخصية من cast_learn. ما لم يُعرف بلا شك يبقى كما هو. والعكس أيضاً: «انا خائفة» من ولد ← «خائف».
_TALK_F = ("mom|mommy|mother|mum|mama|ma['’]?am|madam|miss|missy|girl|sis|sister|milady|my lady|lady|princess|queen|your highness the queen|aunt|auntie|grandma|granny|grandmother|mistress|goddess|empress|duchess|woman|young lady")
_TALK_NAMES = set("""Alice Amanda Amber Amy Andrea Angela Anna Anne Ashley Barbara Betty Brenda Brianna Carla Carmen Carol Caroline Cassie Catherine Charlotte Chloe Christina Cindy Claire Clara Crystal Cynthia Evangeline Penny Alexandra Alicia Bella Bianca Camila Carly Cecilia Celeste Eleanor Eliza Erika Esther Felicia Gabriella Gina Hilda Ingrid Isabel Isabelle Jade Jasmin Josephine Juliet Kayla Kendra Kira Lara Leah
Lydia Maddie Madison Margaret Marina Maya Miranda Molly Natasha Nicola Paige Phoebe Priscilla Regina Rosie Sabrina Scarlett Selena Serena Sheila Sonia Tanya Teresa Tracy Ursula Valerie Vivian Yasmine
Saki Miyuki Miu Sakura Yui Hina Akane Asuka Ayaka Ayame Ayumi Azusa Chihiro Chika Chiyo Emi Eri Fumiko Hanako Haruka Haruko Hitomi Honoka Kaori Kaede Kana Kanako Kasumi Keiko Kotone Kumiko Madoka Mai Maki Mami Mayu Mayumi Megumi
Michiko Midori Mika Miku Misaki Mitsuki Miyako Miyu Mizuki Momoka Momoko Nanako Nanami Natsuki Natsumi Noriko Reiko Rika Riko Rin Rina Risa Ritsuko Sachiko Saori Satsuki Sayaka Sayuri Setsuna Shiori Shizuka Sumire Suzu Tomoko Tomoyo Tsubaki
Umi Yoko Yoshiko Yukari Yukiko Yumi Yumiko Yuna Yuriko Daisy Dana
Deborah Debbie Diana Diane Donna Doris Dorothy Elena Elizabeth Ella Ellen Emily Emma Erica Eva Evelyn Fiona Gloria Grace Hannah Heather Helen Holly Irene Iris Isabella Jane Janet Jasmine Jennifer Jenny Jessica Jill Joanna
Judy Julia Julie Karen Kate Katherine Kathy Katie Kelly Kimberly Laura Lauren Lena Lily Linda Lisa Lucy Maria Marie Martha Mary Megan Melissa Mia Michelle Monica Nancy Naomi Natalie Nicole Nina Nora Olivia Pamela Patricia
Paula Penelope Rachel Rebecca Rita Rosa Rose Roxanne Ruby Samantha Sandra Sara Sarah Sharon Sofia Sophia Sophie Stella Stephanie Susan Sylvia Tiffany Tina Vanessa Vera Veronica Victoria Violet Wendy Yvonne Zoe""".split())
_TALK_MEN = set("""Adam Adrian Alan Albert Alexander Alfred Andrew Anthony Arthur Benjamin Bernard Bob Brandon Brian Bruce Carl Charles Christopher Craig Daniel David Dennis Derek Donald Douglas Edgar Edward Eric Ethan Frank Fred Gary George
Gerald Gilbert Greg Gregory Harold Harry Henry Howard Hugo Ivan Jack Jacob James Jason Jeff Jeffrey Jeremy Jim Joe John Johnny Jonathan Joseph Joshua Kenneth Kevin Kyle Larry Leonard Louis Lucas Luke Marcus Mark Martin Matthew Michael Nathan
Nicholas Oliver Oscar Patrick Paul Peter Philip Ralph Raymond Richard Robert Roger Ronald Roy Ryan Samuel Scott Sebastian Simon Stephen Steve Steven Theodore Thomas Timothy Tom Tommy Tyler Victor Vincent Walter William
Takuma Kaito Minoru Shuuji Shuji Akira Atsushi Daichi Daisuke Eiji Fumio Goro Haruto Hayato Hideki Hideo Hiroki Hiroshi Hiroto Ichiro Isamu Jiro Junichi Katsuo Kazuki Kazuo Kazuya Keisuke Keita Kenichi Kenji Kenta Kentaro Koichi Koji Kosuke
Makoto Manabu Masaki Masaru Masato Mitsuo Naoki Noboru Osamu Ren Ryoichi Ryosuke Ryota Ryuji Satoru Satoshi Shigeru Shinichi Shinji Shiro Shota Susumu Tadashi Taichi Takahiro Takashi Takeru Takeshi Takuya Taro Tatsuya Tetsuya Toshio Tsutomu
Yamato Yasuo Yoichi Yoshio Yuichi Yuji Yusuke Yuta Yuto""".split())
_TALK_M = "boy|man|guy|father|dad|daddy|husband|boyfriend|brother|son|uncle|king|prince|gentleman|grandpa|grandfather|mr|sir|lord|monk|priest|old man|young man"
_TALK_TITLE = r"(?:(?:my |oh |dear |sweet |hey |Miss |Mrs\.? |Ms\.? |Aunt |Auntie |Lady |Queen |Princess |Mistress |Sister |Mother )*)"
_TALK_GAP = r"(?:\{[^{}]*\}|<[^<>]*>|[\s\"“])*"
_TALK_CALL = re.compile(r"(?:(?P<start>^)|(?P<comma>,)|[.!?…~-])" + _TALK_GAP + r"(?P<title>" + _TALK_TITLE + r")(?P<who>[A-Z][a-z]{2,}|(?i:" + _TALK_F + r"))" + _TALK_GAP + r"(?=(?P<end>$|[,.!?…~]))")   # العلامة لا تُستهلك: «Hey, Mika!» نداءان متتاليان
_TALK_ME_F = re.compile(r"\bI(?:['’]m| am| was|['’]ll be) (?:just |only |still |also |really )?(?:a|an|your|his|her|their|the|such a)(?: (?!(?:with|of|to|for|and|or|like|about|from|in|at|on)\b)[\w-]+){0,2} (?:girl|woman|mother|mom|mommy|wife|girlfriend|sister|daughter|aunt|lady|queen|princess|maid|mistress|witch|goddess|nun|waitress|actress|housewife|widow)\b(?!['’]s| of an?\b|-| ?fuck)")
_TALK_ME_M = re.compile(r"\bI(?:['’]m| am| was|['’]ll be) (?:just |only |still |also |really )?(?:a|an|your|his|her|their|the|such a)(?: (?!(?:with|of|to|for|and|or|like|about|from|in|at|on)\b)[\w-]+){0,2} (?:boy|man|guy|father|dad|husband|boyfriend|brother|son|uncle|king|prince|gentleman)\b(?!['’]s)")


def talk_called(src, cast):
    """جنس من يُنادى في السطر («Are you ready, Lena?»)، أو None. رجل وامرأة معاً: لا يُعرف."""
    got = set()
    for m in _TALK_CALL.finditer(src):
        who, title = m.group("who"), m.group("title")
        if not m.group("comma") and m.group("end") in ("", ".", "!", "?", "…", "~") and not (m.group("start") and len(src) > m.end("end")) and len(re.findall("[A-Za-z]+", src)) > 3 and not re.search(r"[.!?…~]" + _TALK_GAP + "$", src[:m.start() + 1]):
            continue
        if re.match(r"\s*(?:and|or|,\s*and)\b", src[m.end("end"):]) or re.search(r"\b(?:you|and|or|with),?\s*$", src[:m.start() + 1]):   # «you, Azami, and me»: سرد لا نداء
            continue
        if who in ("Mrs", "Mr", "Ms") or is_sound(who) or re.search(r"(.)\1\1", who):   # «Hmmm, look»
            continue
        low = who.lower()
        g = "f" if re.search(r"(?:Miss|Mrs|Ms|Aunt|Lady|Queen|Princess|Mistress|Sister|Mother)\b", title) or re.fullmatch(_TALK_F, low) else cast.get(who) or ("f" if who in _TALK_NAMES else None)
        if g:
            got.add(g)
        elif re.fullmatch(r"(?:dad|daddy|father|sir|man|dude|bro|brother|boy|uncle|master|mister|guys|girls|ladies|everyone|king|prince)", low):
            got.add("m")
    return got.pop() if len(got) == 1 else None


def talk_other(src, near):
    """السطر ينادي غير من حوله («Come, [name]» و«Evan, wait»): لا يُؤخذ جنس المخاطَب من الجيران."""
    called = re.findall(r"(?:^|, )(\[\w+\]|[A-Z][a-z]{2,})(?=,)|, (\[\w+\]|[A-Z][a-z]{2,})(?=[.!?…])", src)
    return any((a or b) not in _CAST_NOT and (a or b) not in near for a, b in called)


def name_gender(name, cast):
    """جنس صاحب السطر من اسمه فوق الحوار: «Lena»، و«Aunt Diane»، و«Mom»."""
    words = re.findall(r"[A-Za-z'’]+", name or "")
    for w in words:
        if re.fullmatch(_TALK_F + "|maid|waitress|nurse|witch|mrs|ms|nun|housewife|girls?", w.lower()):
            return "f"
        if re.fullmatch(_TALK_M, w.lower()):
            return "m"
        if cast.get(w):
            return cast[w]
    return "f" if _TALK_NAMES & set(words) else "m" if _TALK_MEN & set(words) else None


def talk_cast(said, cast):
    """{النص: (جنس المتكلم، جنس المخاطَب)} من [(النص، اسم صاحبه أو None للراوي)] بترتيب اللعبة. المخاطَب: من تحيط أسطره بالسطر وحده."""
    out = {}
    for i, (text, who) in enumerate(said):
        if not who:
            continue
        near = [n for _, n in said[max(0, i - 4):i][::-1] + said[i + 1:i + 5] if n and n != who]
        other = near[0] if near and len(set(near)) == 1 and len(near) >= 2 else None
        got = (name_gender(who, cast), name_gender(other, cast) if other and not talk_other(text, other) else None)
        if out.setdefault(text, got) != got:
            # سطر واحد يقوله ولد وبنت، واللعبة تعرض له ترجمة واحدة: المذكر أصل العربية
            out[text] = tuple(a if a == b else "m" if "m" in (a, b) else None for a, b in zip(out[text], got))
    return {t: g for t, g in out.items() if any(g)}


# ---------- «أنا سعيدة» ----------
_TALK_ADJ = _CAST_ADJ | set("حر بارع فضولي متفرغ عاجز بخيل سخيف شجاع قوي ضعيف بطيء سريع خبير مجبر مضطر مدين ملزم آسف نادم معجب مولع مهتم راغب عازم مصمم مخطئ محق متعجب متشوق مشتاق متلهف خائب حائر فقير غني مشهور مبلل عار مبتل سكران ثمل "
                          "صادق مخمور نعسان غاضبا عاطل متزوج مطلق مخطوب مستلق واقف جالس ممدد مقيد مدرك واع منهك متفاجئا معتاد مهووس متيم مسحور ممتلئ أنانيا أناني متأخر مبكر جديد كبير صغير طبيعي مميز فاشل ناجح كاذب صادق مخلص وفي مطيع عنيف بريء".split())
_TALK_ME = re.compile(r"(?<![ء-ي])((?:[وف]?[أا]نا|[وفل]?[أإا]نني|[وفل]?[أإ]ني|[وف]?لست|[وف]?كنت|[وف]?س?أكون|[وف]?سأظل|[وف]?ما زلت|[وف]?لا أزال|أصبحت|أبدو|[وف]?[يت]جعلني|[وف]?جعلني|[وف]?جعلتني) (?:(?:لست|أيضا|أيضًا|حقا|حقًا|جدا|جدًا|غير|فقط|مجرد|دائما|دائمًا|الآن|بالفعل|فعلا|فعلًا|حاليا|حاليًا|كنت|لم أكن|ما زلت|لا زلت) )*)([ء-ي]+?)(ا|اً|ًا)?(?![ء-ي\u064b-\u0652])")
_TALK_YOU = re.compile(r"(?<![ء-ي])((?:[وف]?[أا]نتِ?|[وفل]?[أإا]نكِ?|[وف]?لستِ?|[وف]?كنتِ?|[وف]?س?تكونين?|[وف]?ما زلتِ?|[وف]?لا تزالين|[وف]?لا تزال|أصبحتِ?|[وف]?تبدوي?ن?|[وف]?تبدين) (?:(?:لست|أيضا|أيضًا|حقا|حقًا|جدا|جدًا|غير|فقط|مجرد|دائما|دائمًا|الآن|بالفعل|فعلا|فعلًا|كنت|ما زلت) )*)([ء-ي]+?)(ا|اً|ًا)?(?![ء-ي\u064b-\u0652])")


def _talk_trait(rx, tr):
    """الوصف بعد أنا أو أنت، وما عُطف عليه («أنا سعيد ومتحمس») بتاء التأنيث."""
    def put(m):
        word = m.group(2)
        return m.group(1) + word + "ة" if word in _TALK_ADJ and not word.endswith(("ا", "ة")) else m.group(0)
    new = rx.sub(put, tr)
    if new != tr:
        new = re.sub(r"(?<=ة)( و)([ء-ي]+)(ا|اً|ًا)?(?![ء-ي\u064b-\u0652])", lambda m: m.group(1) + m.group(2) + "ة" if m.group(2) in _TALK_ADJ else m.group(0), new)
    return new


_TALK_WAS = re.compile(r"(?<![ء-ي])[وف]?(?:كنت|أكن|لست|س?أكون|سأظل|ما زلت|لا زلت|لا أزال|أصبحت|تكن|س?تكون|لا تزال)(?![ء-ي])")


def _talk_trait_m(rx, tr):
    """العكس: «انا خائفة» ← «انا خائف»، و«كنت قلقة» ← «كنت قلقًا»."""
    def put(m):
        word = m.group(2)
        if not word.endswith("ة") or word[:-1] not in _TALK_ADJ:
            return m.group(0)
        return m.group(1) + word[:-1] + ("ًا" if _TALK_WAS.search(m.group(1)) else "")
    new = rx.sub(put, tr)
    if new != tr:
        new = re.sub(r"(?<=[ء-يً])( و)([ء-ي]+)ة(?![ء-يً-ْ])", lambda m: m.group(1) + m.group(2) if m.group(2) in _TALK_ADJ else m.group(0), new)
    return new


# ---------- «هل تعرفين» و«انظري» ----------
_TALK_VERBS = set("""تعرف تريد تحب تفعل تقول تظن تعتقد تفهم تحتاج تستطيع تتذكر تذكر تشعر تعمل تذهب تأخذ تأكل تشرب تنام تجلس تقف تسمع تنظر تتحدث تتكلم تفكر تعني تقصد تخبر تسأل تساعد تعيش تسكن تلعب تكره تفضل تنتظر تبحث تجد تحصل تعطي
تترك تدخل تخرج تصل تعود ترجع تبدأ تتوقف تحاول تستمر تستمتع تثق تصدق تكذب تخاف تقلق تهتم تبكي تضحك تبتسم تمزح تشتاق تشاهد تقرأ تكتب تفتح تغلق تلبس ترتدي تخلع تستخدم تدفع تشتري تبيع تربح تخسر تفوز تكسب تموت تقتل تهرب
تختبئ تحمي تقاتل تستسلم تقرر تختار توافق ترفض تقبل تعترف تعتذر تسامح تغفر تشكر تزور تتصل ترسل تلتقي تقابل تنسى ترى تبقى تتخيل تتوقع تتصرف تدرك تلاحظ تلمس تمسك تحمل تضع ترفع تسحب تتحرك تمشي تركض تقفز تسبح تطبخ تنظف تغسل
تستيقظ تستحق تملك تمتلك تعلم تتعلم تدرس تنجح تفشل تكمل تنهي تجرب تقنع تحلم تتمنى تأمل تخطط تشارك تنضم تتبع تقود توجه تشرح تجيب ترد تنادي تصرخ تهمس تزعج تغضب تهدأ ترتاح تسترخي تتأخر تسرع تستعد تجهز تحضر تغير تتغير تكبر
تهين تؤذي تجرح تعاني تتألم تستعيد تخفي تكشف تظهر تراقب تتجسس تسرق تجعل تدع تسمح تمنع تطلب تأمر تطيع تخدم تعامل تحترم تقدر تحسد تغار تتزوج تحبس تطلق تربط تفك تكسر تصلح تبني تصنع تخلق تجمع ترمي تسقط تضرب تصيب تتجاهل
تقلل تبالغ تفتقد تعتمد تعتني تهتف تغني ترقص تسافر تتجول تستكشف تأتي تجيء تعتاد تؤمن تواجه تقترب تبتعد تغادر تودع تستقبل تضيف تمانع تتفق تعارض تناقش تتظاهر تدعي تجرؤ تضيع تهدر توفر تحتفظ تنوي تشك""".split())
_TALK_TAIL = r"(ني|نا|ها|هم|هما|ه|هن)?"
_TALK_VERB = re.compile(r"(?<![ء-ي\u064b-\u0652])([وف]?)(س|ل)?(ت[ء-ي]+?)" + _TALK_TAIL + r"(?![ء-ي\u064b-\u0652])")
# قبل الفعل: يدل أن فاعله you لا she ولا it. أن/لن/لم… تحذف النون
_TALK_LEAD = re.compile(r"(?<![ء-ي])([وف]?(?:أنتِ?|هل|ألا|كيف|لماذا|ماذا|متى|أين|كما|إذا|إن|عندما|حين|بينما|كنتِ?|ما|الذي|التي|ربما|أنكِ?|إنكِ?|لأنكِ?|لا|لم|لن|ألن|ألم|أن|ألا|لكي|كي|حتى|سوف|قد|فقط|دائما|حقا)) $")
_TALK_CUT_NUN = re.compile(r"[وف]?(?:لم|لن|ألن|ألم|أن|لكي|كي|حتى)")
_TALK_DO = {"انظر": "look|see|watch", "تعال": "come", "توقف": "stop|quit", "انتظر": "wait|hold", "اسمع": "listen|hear|hey|look", "استمع": "listen", "خذ": "take|have|here", "كن": "be", "قل": "say|tell", "اذهب": "go", "اجلس": "sit", "أخبرني": "tell", "أخبرنا": "tell",
            "دعني": "let|leave", "دعنا": "let", "دع": "let|leave", "أعطني": "give", "أعطيني": "give", "ساعدني": "help", "سامحني": "forgive", "اسمح": "let|allow|excuse", "اهدأ": "calm|relax|easy|quiet", "استيقظ": "wake", "ابق": "stay|keep", "افتح": "open", "أغلق": "close|shut", "اترك": "leave|let",
            "اتركني": "leave|let", "حاول": "try", "استرخ": "relax", "اسأل": "ask", "احذر": "careful|watch|beware", "انهض": "get up|stand|rise|wake", "قف": "stand|stop|halt", "اخرج": "get out|leave|come out", "ادخل": "come in|enter|get in", "اتبعني": "follow", "ثق": "trust", "صدقني": "trust|believe",
            "اعتن": "take care", "استمر": "keep|continue|go on", "اسرع": "hurry", "أسرع": "hurry|quick|faster", "تفضل": "go ahead|here|please|come", "فكر": "think", "تخيل": "imagine", "ارتد": "wear|put", "اخلع": "take off|strip", "استمتع": "enjoy|have", "اركض": "run", "اهرب": "run", "اصمت": "shut|quiet|silence|hush",
            "اسكت": "shut|quiet|silence|hush", "انس": "forget", "احصل": "get", "ضع": "put", "اعذرني": "excuse|pardon", "قابلني": "meet", "اتصل": "call"}
_TALK_ORDER = re.compile(r"(^|[.!?…،,؛:\"“~}>\n-]\s*|(?<![ء-ي])(?:لذا|هيا|أرجوك|أرجوكِ|الآن|من فضلك|أو|ثم|فقط) |(?<![ء-ي])(?=[وف]))([وف]?)(" + "|".join(sorted(_TALK_DO, key=len, reverse=True)) + r")(?![ء-ي\u064b-\u0652])")


def _talk_verb_f(stem, tail, short):
    """تعرف ← تعرفين، وبعد «أن» تعرفي. تنسى ← تنسين، وتمشي ← تمشين."""
    weak = stem[-1] in "ىي" or stem in ("ترى", "تبقى", "تنسى")
    core = stem[:-1] if weak else stem
    if core[-1:] == "أ":   # تبدأ ← تبدئين
        core = core[:-1] + "ئ"
    if core[-1:] == "ؤ":
        return None
    return core + ("ي" if short else "ين") + tail


def _talk_verbs(src, tr):
    """أفعال المخاطَب في جملة فاعلها you. ليس فيها she ولا it ولا اسم امرأة فاعلاً، وإلا بقيت."""
    ban = not re.search(r"\byou\b", src, re.I) and re.search(r"\b(?:don['’]t|do not|never)\b", src, re.I)
    if not ban and (not re.search(r"\byou\b(?! (?:guys|two|all|girls|both|boys)\b)", src, re.I) or re.search(r"\b(?:she|it|he|they|that|this|which)(?:['’](?:s|d|ll|re))?(?: \w+ly)? [a-z]+|\bwho (?!(?:are|were|do|did|have|will|would) you)[a-z]+|\b(?:does|did|is|was|has|can|will) (?:your|my|the|his|her|our|this|that|every\w+|any\w+|some\w+|no ?(?:one|body)|(?!(?i:not|you)\b)(?-i:[A-Z])[a-z]+ (?!you))\b", src, re.I)):
        return tr
    no = bool(re.search(r"(?:^|[,.!?…;] ?|\b(?:so|and|but|please|just|hey) )(?:[A-Z][a-z]+, )?(?:please )?(?:don['’]t|do not|never)\b", src, re.I))

    def put(m):
        stem, tail, lead = m.group(3), m.group(4) or "", _TALK_LEAD.search(tr[:m.start()])
        if stem not in _TALK_VERBS:
            if stem + tail in _TALK_VERBS:   # «تكره» ليست «تكر» + ه
                stem, tail = stem + tail, ""
            else:
                other = next((v for v in (stem[:-1] + "ى", stem[:-1] + "ي") if stem.endswith("ا") and v in _TALK_VERBS), None)   # تراها، تنساني
                if not other or not tail:
                    return m.group(0)
                stem = other
        if not lead and not (re.fullmatch(r"[^ء-ي(*]*", tr[:m.start()]) and re.match(r"\W*(?:you|(?:do|did|can|could|will|would|have|are) you)\b", src, re.I) or m.group(2) == "ل"):
            return m.group(0)
        said = lead.group(1) if lead else ""
        short = m.group(2) == "ل" or bool(_TALK_CUT_NUN.fullmatch(said)) or said.lstrip("وف") == "لا" and (no or ban) or said.lstrip("وف") == "ألا" and "?" not in src
        new = _talk_verb_f(stem, tail, bool(short))
        return m.group(1) + (m.group(2) or "") + new if new else m.group(0)
    return _TALK_VERB.sub(put, tr)


def _talk_you_m(tr):
    """العكس: «هل تعرفين» لرجل ← «هل تعرف»، و«لا تقلقي» ← «لا تقلق»، و«أنتِ» ← «أنت»."""
    if not _TALK_BACK:
        for v in sorted(_TALK_VERBS):
            for short in (False, True):
                _TALK_BACK.setdefault(_talk_verb_f(v, "", short), v)

    def put(m):
        word, tail = m.group(3), m.group(4) or ""
        verb = _TALK_BACK.get(word) or (_TALK_BACK.get(word + tail) if tail else None)
        if verb and word not in _TALK_BACK:
            tail = ""
        if not verb or not word.endswith("ين") and not _TALK_CUT.search(tr[:m.start()]) and m.group(2) != "ل":
            return m.group(0)
        return m.group(1) + (m.group(2) or "") + (verb[:-1] + "ا" if tail and verb[-1] == "ى" else verb) + tail
    return re.sub(r"(?<![ء-ي])([وف]?(?:أنت|إنك|أنك|لأنك|لك|منك|معك|عليك|بك))ِ", r"\1", _TALK_VERB.sub(put, tr))


_TALK_BACK = {}
_TALK_CUT = re.compile(r"(?<![ء-ي])[وف]?(?:لا|لم|لن|ألن|ألم|أن|لكي|كي|حتى) $")


def _talk_orders(src, tr):
    low = src.lower()

    def put(m):
        do = m.group(3)
        if not re.search(r"(?:^|[^a-z]|\b(?:please|just|now|and|then|so|to) )(?:%s)\b" % _TALK_DO[do], low) or re.search(r"\b(?:he|she|it|they|i|we) (?:%s)" % _TALK_DO[do], low):
            return m.group(0)
        tail = next((t for t in ("ني", "نا") if do.endswith(t) and len(do) > 3), "")
        core = do[:-len(tail)] if tail else do
        new = {"قل": "قولي", "كن": "كوني", "أعطي": "أعطي", "اهدأ": "اهدئي", "نم": "نامي"}.get(core) or core + "ي"
        return m.group(1) + m.group(2) + new + tail
    return _TALK_ORDER.sub(put, tr)


def talk_fix(src, tr, me=None, you=None):
    """السطر بجنس متكلمه (me) ومخاطَبه (you) إن عُرفا."""
    a, b = _CAST_CUT.split(src), _CAST_CUT.split(tr)
    seps = _CAST_CUT.findall(tr)
    if len(a) != len(b):
        a, b, seps = [src], [tr], []
    for i, (s, t) in enumerate(zip(a, b)):
        if me == "f" and re.search(r"\bI(?:['’]m| am| was|['’]ll| will| feel| look|['’]ve| have| seem| became|['’]d)\b|\bam I\b|\bI\b.*\bbe\b|\b(?:mak(?:e|es|ing)|made) me\b", s):
            t = _talk_trait(_TALK_ME, t)
        if you == "f":
            if re.search(r"\byou(?:['’]re| are| were|['’]ll| will| look| seem|['’]ve| have|['’]d| would| could)\b|\b(?:are|were) you\b|\byou\b.*\bbe\b", s, re.I):
                t = _talk_trait(_TALK_YOU, t)
            t = _talk_orders(s, _talk_verbs(s, t))
        if me == "m":
            t = _talk_trait_m(_TALK_ME, t)
        if you == "m" and re.search(r"\byou\b|\bdon['’]t\b", s, re.I):
            t = _talk_you_m(_talk_trait_m(_TALK_YOU, t))
        b[i] = t
    return "".join(x + y for x, y in zip(b, seps + [""]))


def talk_repair(mem, mine=None, said=(), cast=None):
    """جنس المتكلم والمخاطَب في ترجمات لعبة واحدة في مكانها، إلا ما كتبه اللاعب بيده. يعيد {النص: ترجمته الجديدة}."""
    cast, fixed = cast_learn(mem) if cast is None else cast, {}
    talk = talk_cast(said, cast) if said else {}
    for k, v in paced(mem.items()):
        if not isinstance(k, str) or not isinstance(v, str) or len(k) > 900 or not re.search(r"\b(?:I|[Yy]ou|YOU)\b|^\W*[A-Z]", k) or not has_arabic(v):
            continue
        me, you = talk.get(k, (None, None))
        line = re.match(r"([A-Z][\w ]{1,20}): \S", k)
        me = "f" if _TALK_ME_F.search(k) else "m" if _TALK_ME_M.search(k) else me or (name_gender(line.group(1), cast) if line else None)
        you = talk_called(k, cast) or you
        if not (me or you):
            continue
        new = talk_fix(k, v, me, you)
        if new != v and (mine or {}).get(k) != v:
            fixed[k] = new
    mem.update(fixed)
    return fixed
