# @arabizer-part indent=0
# ===================== جملة على سطرين تُرجمت قديماً سطراً سطراً: تُترجم كاملة مرة واحدة، ومعها الكلمة الممدودة =====================
# منذ 5.223.0 تصل الجملة إلى Google كاملة (join_split_lines)، لكن المحفوظ قبلها بقي كما هو: «بعض وحوش / الأخرى». في Digimon Survive
# 19,831 جملة من هذه. الجديدة تحل محل القديمة إن كانت القديمة من Google أيضاً، ولا تمس ما كتبه اللاعب ولا ما حسّنه الذكاء الاصطناعي.
_SPLIT_LOOSE = re.compile(r"(?:^|\s)(?:[وف]?(?:لـ|بـ|كـ|أن|إلى|من|عن|على|في|هذه?|و|ال))[ \t]*(?:\r?\n|\\n)")
_SPLIT_TRY = 300   # أول دفعة: إن لم تشبه القديمة ترجمة Google فاللعبة حسّنها الذكاء الاصطناعي، فتُترك


def split_path(root):
    import hashlib
    return os.path.join(CACHE_DIR, "split", hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".json")


def _split_key(s):
    import hashlib
    return hashlib.md5(s.encode("utf-8", "surrogatepass")).hexdigest()[:10]


def split_kind(s):
    """هل تُرجم هذا النص قديماً مكسوراً؟ جملة على سطرين، أو كلمة ممدودة الصوت كُتبت بحروفها («laaame» ← «لاااام»)."""
    return bool("\n" in s and join_split_lines(s)[1]) or unstretch(s) != s


def split_done(root):
    try:
        return set(json.load(open(split_path(root), encoding="utf-8")))
    except Exception:  # noqa
        return set()


def split_mark(root, texts):
    """هذه الجمل تُرجمت كاملة: لا تُعاد."""
    have = split_done(root)
    new = have | {_split_key(s) for s in texts if split_kind(s)}
    if new == have:
        return
    p = split_path(root)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        _write_text(p, json.dumps(sorted(new)))
    except OSError:
        pass


def split_todo(proj, root, mine=None, cfg=None):
    """جمل اللعبة المقسومة التي لم تُترجم كاملة بعد، وأوضحها خطأً أولاً."""
    cfg = cfg or {}
    if not root or is_ai_provider(cfg.get("provider")) and not fast_first_enabled(cfg):
        return []
    done, out = split_done(root), []
    chat = _chat_seen_load(root)
    later = drafts_load(root) if is_ai_provider(cfg.get("provider")) and refine_enabled(root) else ()   # سيحسّنها الذكاء الاصطناعي
    for s in proj.sources():
        t = proj.memory.get(s)
        if t and has_arabic(t) and s not in (mine or {}) and s not in later and s not in chat and split_kind(s) and _split_key(s) not in done:
            out.append(s)
    return sorted(out, key=lambda s: not _SPLIT_LOOSE.search(proj.memory[s]))


def _split_words(s):
    return re.findall(r"[^\W_]+", re.sub("[\u064b-\u0652]", "", s))


def split_alike(a, b):
    import difflib
    return difflib.SequenceMatcher(None, _split_words(a), _split_words(b), autojunk=False).ratio()


def split_pick(src, old, new):
    """الترجمة التي تبقى: الجديدة إن سلمت وكانت القديمة من المترجم نفسه أو مكسورة ظاهراً، وإلا القديمة."""
    if not new or not has_arabic(new) or not code_intact(src, new) or english_redo(src, new):
        return old
    for w in set(re.findall(r"(?<![A-Za-z])[A-Z]{3,}(?![A-Za-z])", new)):   # «يا AOI»: Google يكبّر الاسم
        if w not in src and w.capitalize() in src:
            new = new.replace(w, w.capitalize())
    return new if split_alike(old, new) >= 0.4 or _SPLIT_LOOSE.search(old) or unstretch(src) != src else old


def split_redo(proj, cfg, cb, root, mine=None):
    """يعيد ترجمة الجمل المقسومة كاملة. يعيد عدد ما تغيّر. الإيقاف يحفظ ما وصل، والبقية في المرة التالية."""
    todo, n = split_todo(proj, root, mine, cfg), 0
    if not todo or cb.stop.is_set():
        return 0
    cb.status("إعادة ترجمة %d جملة كانت ترجمتها ناقصة... (مرة واحدة، وتستطيع الإيقاف)" % len(todo))
    tr, total = make_live_translator(dict(cfg, live_fast=True), root), len(todo)
    for at in (0, _SPLIT_TRY):
        part = todo[:_SPLIT_TRY] if not at else todo[_SPLIT_TRY:]
        if not part or cb.stop.is_set():
            break
        res, _errs = tr.translate(part, progress=(lambda d, *_a, at=at: cb.progress(at + d, total)), stop=cb.stop)
        same = sorted(split_alike(proj.memory[s], t) for s, t in res.items())
        if not at and len(same) >= 20 and same[len(same) // 2] < 0.6:
            split_mark(root, todo)
            return 0
        for s, t in res.items():
            new = split_pick(s, proj.memory[s], t)
            n += new != proj.memory[s]
            proj.memory[s] = new
        split_mark(root, res)
    if n:
        cb.log("جمل كانت ترجمتها ناقصة تُرجمت من جديد: %d" % n)
    return n
