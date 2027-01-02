# @arabizer-part indent=0
# ---------------- قاموس اللعبة: نوع كل مصطلح، والبحث في الويكي، وتصحيح الجمل المتأثرة وحدها في الخلفية ----------------
# المصطلحات نفسها في ملف الأسماء (names_load) كما كانت. هنا نوعها ومصدرها وما كتبه البرنامج لها: ما اختلف عنه كتبه
# اللاعب بيده (أو جاء مع تعريب مشترك)، فلا يُستبدل أبداً.
TERM_KINDS = {"person": "شخصية", "place": "مكان", "spell": "مهارة أو تعويذة", "item": "غرض", "monster": "وحش"}
GLOSSARY_WAIT = 120  # ثوانٍ: لا ينتظر التحسين بالذكاء الاصطناعي القاموس أكثر منها
TERM_RULES = (("kind", "حسب النوع"), ("sound", "الكل بلفظه"), ("meaning", "الكل بمعناه"))
_KIND_WORDS = (  # آخر كلمة في تصنيف الويكي («Dragon Quest VII locations»). عند التعادل يُقدَّم الأول
    ("person", "character protagonist antagonist npc people human party member villager hero heroine companion"),
    ("place", "location town city village dungeon place region country kingdom area planet island castle continent world"),
    ("spell", "spell ability magic skill technique attack"),
    ("item", "item weapon armor armour equipment accessory shield material consumable sword helmet ring relic food"),
    ("monster", "monster enemy creature boss bestiary summon esper demon species"))
_KIND_OF = {w: k for k, ws in _KIND_WORDS for w in ws.split()}
# ويكيات عامة لكل الألعاب: تصنيفاتها عن الشركات والأجهزة لا عن عالم اللعبة
_WIKI_GENERAL = {"gamicus", "nintendo", "nes", "snes", "video-game-databank", "videogames", "playstation", "xbox", "sega",
                 "steam", "games", "gaming", "speedrun", "strategywiki", "codex-gamicus", "mobygames", "microsoft"}
# لفظ صريح في المصطلح ← ما يجب أن يبقى منه في العربية (جذور). بلا أي منها فالترجمة أخف من الأصل
_STRONG = ((r"bitch\w*", "عاهر كلبة قحب ساقط"), (r"whor\w+|slut\w*|hookers?", "عاهر قحب ساقط شرموط مومس فاجر"),
           (r"bastards?", "وغد لقيط أوغاد حقير نغل"), (r"\w*fuck\w*", "نيك لعين سحق تب مضاجع اللعنة قذر"),
           (r"\w*shit\w*", "خراء قذار هراء تب براز"), (r"cunts?", "عاهر كس قحب وغد"), (r"assholes?", "وغد حقير مؤخر شرج"),
           (r"cocks?|dicks?", "قضيب زب أير ديك"), (r"rap(?:e|ed|ist|ists)", "غتصب غتصاب"),
           (r"kill\w*|murder\w*|slaughter\w*", "قتل قاتل ذبح مذبح مجزر سفاح جزار"))


def glossary_meta_path(root):
    return names_path(root)[:-5] + "_kinds.json"


def glossary_meta(root):
    try:
        d = json.load(open(glossary_meta_path(root), encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("terms"), dict) else {"terms": {}}
    except Exception:  # noqa
        return {"terms": {}}


def glossary_meta_save(root, meta):
    p = glossary_meta_path(root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    _write_text(p, json.dumps(meta, ensure_ascii=False, indent=1))


def term_softened(en, ar):
    """مصطلح لفظه صريح في الأصل وترجمته أخف منه: لا يُفرض، لأن القاموس يصل كل جملة."""
    return any(re.search(r"(?<!\w)(?:%s)(?!\w)" % rx, en or "", re.I) and not any(r in (ar or "") for r in roots.split())
               for rx, roots in _STRONG)


# ---------------- المصطلحات من ملفات اللعبة ----------------
_DATA_KINDS = {"actors": "person", "skills": "spell", "items": "item", "weapons": "item", "armors": "item",
               "enemies": "monster"}


def glossary_candidates(info, proj):
    """{المصطلح: نوعه إن عُرف من ملف اللعبة نفسه، أو None}: الأسماء، ونصوص قائمة بذاتها شكلها اسم."""
    out, texts = {}, [t for t in proj.sources() if t]
    for f in proj.files:
        path = f.get("path") or ""
        base = os.path.splitext(os.path.basename(path))[0].lower()
        for eid, t in f.get("entries") or []:
            kind = _DATA_KINDS.get(base) if re.fullmatch(r'\[\d+, "name"\]', str(eid)) else \
                "place" if str(eid) == '["displayName"]' else None
            if kind and _term_shape(t):
                out.setdefault(t.strip(), kind)
    for n in find_names(info, proj) + game_terms(texts):
        out.setdefault(n, None)
    for t in texts:  # كلمة وحدها في قائمة (Cyan، Ultima): الويكي يقول أهي اسم
        if _term_shape(t):
            out.setdefault(t.strip(), None)
    return out


def _term_shape(t):
    t = (t or "").strip()
    return (3 <= len(t) <= 40 and bool(re.fullmatch(r"[A-Z][A-Za-z'’\-]+(?: (?:of|the|[A-Z][A-Za-z'’\-]*)){0,3}", t))
            and not (t.isupper() and " " not in t) and known_ui(t) is None and not is_kin(t) and t.lower() not in NAME_STOP
            and t.lower() not in _NOT_NAMES)


def _term_uses(terms, texts):
    """{المصطلح: (مرات وروده وسط الجمل بحرف كبير، هل يرد بحروف صغيرة ككلمة عادية)}."""
    if not terms:
        return {}
    mid, low = {}, set()
    want = {t.lower(): t for t in terms}
    rx = re.compile(r"(?<!\w)(" + "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True)) + r")(?!\w)", re.I)
    for t in texts:
        if len(t) > 4000:
            continue
        for m in rx.finditer(t):
            en = want[m.group(1).lower()]
            if m.group(1) == en.lower():
                low.add(en)
            elif m.group(1) == en:
                before = t[:m.start()].rstrip()
                if before and before[-1] not in ".!?:;\"“«(—-…":
                    mid[en] = mid.get(en, 0) + 1
    return {t: (mid.get(t, 0), t in low) for t in terms}


# ---------------- البحث: Wikidata ثم ويكي اللعبة ----------------
def _wiki_get(host, params):
    """طلب واحد من واجهة MediaWiki. لا يُرسل إلا اسم اللعبة ومصطلحاتها."""
    path = "/api.php" if host.endswith(".fandom.com") else "/w/api.php"
    return json.loads(_http_raw("https://" + host + path + "?" + urllib.parse.urlencode(dict(params, format="json")),
                                timeout=15, once=True).decode("utf-8", "replace"))


def _slug(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _claims(ent, prop):
    out = []
    for c in (ent.get("claims") or {}).get(prop) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        out.append(v.get("id") if isinstance(v, dict) else v)
    return [x for x in out if isinstance(x, str)]


def _label(ent, lang):
    ls = ent.get("labels") or {}
    return ((ls.get(lang) or (ls.get("mul") if lang == "en" else None) or {}).get("value") or "").strip()


def _wikidata_entities(ids, props):
    got = {}
    for i in range(0, len(ids), 50):
        time.sleep(1)
        got.update(_wiki_get("www.wikidata.org", {"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]), "props": props,
                                                  "languages": "en|mul|ar"}).get("entities") or {})
    return got


def wiki_game(name, appid=""):
    """اللعبة في Wikidata برقم Steam، وإلا بالاسم مع التأكد أنها لعبة فيديو: {"wikis": أسماء ويكياتها، "ar": أسماء
    شخصياتها المنشورة بالعربية، "page": صفحتها في ويكيبيديا}. لعبة لا صفحة لها: قائمتان فارغتان."""
    ids = []
    if appid and str(appid).isdigit():
        d = _wiki_get("www.wikidata.org", {"action": "query", "list": "search", "srlimit": 3,
                                           "srsearch": "haswbstatement:P1733=%s" % appid})
        ids = [x.get("title") for x in (d.get("query") or {}).get("search") or []]
        time.sleep(1)
    by_name = not ids
    if by_name and name:
        d = _wiki_get("www.wikidata.org", {"action": "wbsearchentities", "search": name, "language": "en", "limit": 5})
        ids = [x.get("id") for x in d.get("search") or [] if _slug(x.get("label")) == _slug(name)]
    out = {"wikis": [], "ar": {}, "page": ""}
    for ent in _wikidata_entities([x for x in ids if x][:5], "labels|claims|sitelinks").values() if ids else ():
        if by_name and not {"Q7889", "Q7058673", "Q21125433"} & set(_claims(ent, "P31")):  # لعبة فيديو، أو سلسلة، أو مشروع
            continue
        out["page"] = ((ent.get("sitelinks") or {}).get("enwiki") or {}).get("title") or ""
        out["wikis"] = [w.split(":", 1)[0] for w in _claims(ent, "P6262") if ":" in w]
        for c in _wikidata_entities(_claims(ent, "P674")[:50], "labels").values():
            en, ar = _label(c, "en"), _label(c, "ar")
            if en and has_arabic(ar):
                out["ar"][en] = re.sub(r"\s*\(.*?\)\s*$", "", ar)
                if len(en.split()) == len(out["ar"][en].split()):  # Celes Chere ← سيليس شير: وCeles وحدها «سيليس»
                    for a, b in zip(en.split(), out["ar"][en].split()):
                        out["ar"].setdefault(a, b)
        break
    return out


def wiki_slugs(name, known=()):
    """ويكيات محتملة بالترتيب: ما ذكره Wikidata (الأقرب لاسم اللعبة أولاً)، ثم اسم اللعبة أو سلسلتها بلا رقمها."""
    n = _slug(name)
    out = sorted((w for w in known if w not in _WIKI_GENERAL), key=lambda w: _slug(w) not in n)
    base = re.split(r"\s*[:\-–—]\s+|:", name or "")[0]
    series = re.split(r"\s+(?:[IVX]+|\d+)\b", base)[0]
    for s in (_slug(base), _slug(series)):
        if len(s) >= 4 and s not in _WIKI_GENERAL:
            out.append(s)
    return list(dict.fromkeys(out))[:3]


def wiki_kind(cats, game=""):
    """نوع الصفحة من تصنيفاتها. تصنيفات اللعبة نفسها أولى من تصنيفات بقية السلسلة."""
    votes = {}
    g = [w for w in re.findall(r"[a-z0-9]+", (game or "").lower())][:3]
    for c in cats:
        ws = re.findall(r"[a-z0-9]+", re.sub(r"^category:", "", c.lower()))
        if not ws:
            continue
        last = re.sub(r"ies$", "y", ws[-1])
        k = _KIND_OF.get(last) or _KIND_OF.get(re.sub(r"s$", "", last))
        if k:
            votes[k] = votes.get(k, 0) + (3 if g and ws[:len(g)] == g else 1)
    order = [k for k, _ in _KIND_WORDS]
    return min(votes, key=lambda k: (-votes[k], order.index(k))) if votes else None


def wiki_kinds(slug, terms, game="", stop=None):
    """{المصطلح: نوعه} من ويكي اللعبة. ويكي لا يعرف إلا قليلاً جداً منها ليس ويكيها: {}."""
    out, all_ = {}, len(terms)
    # الويكي يكتب «Medicinal herb» واللعبة «Medicinal Herb»: عنوان الصفحة حساس لحالة الحروف
    same = {t[0] + t[1:].lower(): t for t in terms if " " in t and t[1:] != t[1:].lower()}
    terms = list(dict.fromkeys(list(terms) + [t for t in same if t not in terms]))
    for i in range(0, len(terms), 50):
        if stop is not None and stop.is_set():
            return {}
        if i:
            time.sleep(1)
        part, cats, back = terms[i:i + 50], {}, {}
        q = {"action": "query", "titles": "|".join(part), "prop": "categories", "cllimit": "max", "redirects": 1}
        for _ in range(6):  # تصنيفات كثيرة تأتي على دفعات
            d = _wiki_get(slug + ".fandom.com", q)
            r = d.get("query") or {}
            for x in (r.get("normalized") or []) + (r.get("redirects") or []):
                back[x.get("to")] = back.get(x.get("from"), x.get("from"))
            for pg in (r.get("pages") or {}).values():
                cats.setdefault(pg.get("title"), []).extend(c.get("title") or "" for c in pg.get("categories") or [])
            if not d.get("continue"):
                break
            q.update(d["continue"])
        for title, cs in cats.items():
            en, k = back.get(title, title), wiki_kind(cs, game)
            if k and en in part:
                out.setdefault(same.get(en, en), k)
    return out if len(out) >= min(3, all_) and len(out) * 50 >= all_ else {}


def glossary_search(root, terms, stop=None):
    """({المصطلح: نوعه}، {الاسم: المنشور بالعربية}، الويكي أو ""، مقدمتها في ويكيبيديا، هل اكتمل البحث). خطأ الشبكة لا يُرمى."""
    e = lib_get(root) or {}
    name = clean_game_name(e.get("name") or game_name(root))
    try:
        appid = e.get("appid") or steam_appid_for(root) or ""
    except Exception:  # noqa
        appid = ""
    found, ok, about = {"wikis": [], "ar": {}}, True, ""
    try:
        found = wiki_game(name, appid)
    except Exception as ex:  # noqa
        _diag("glossary wikidata: %r" % ex)
        ok = False
    try:
        about = card_text_clean(intro_story(wiki_intro(found.get("page"))))
    except Exception as ex:  # noqa
        _diag("glossary wikipedia: %r" % ex)
    for slug in wiki_slugs(name, found["wikis"]):
        if stop is not None and stop.is_set():
            return {}, {}, "", "", False
        try:
            kinds = wiki_kinds(slug, terms, name, stop)
        except Exception as ex:  # noqa
            _diag("glossary wiki %s: %r" % (slug, ex))  # ويكي غير موجود يعيد صفحة لا JSON
            ok = ok and (isinstance(ex, ValueError) or getattr(ex, "code", 0) in (404, 410))
            continue
        if kinds:
            return kinds, found["ar"], slug, about, True
    return {}, found["ar"], "", about, ok


# ---------------- اختيار العربية ----------------
def glossary_ar(en, kind, rule, sound, meaning, label=""):
    """عربية المصطلح حسب نوعه وقاعدة اللعبة. sound لفظه، meaning ترجمته، label اسمه المنشور بالعربية."""
    clear = has_arabic(meaning) and not re.search("[A-Za-z]", meaning)
    by_sound = {"sound": True, "meaning": False}.get(rule, kind == "person" or (kind == "place" and " " not in en))
    if label and by_sound:
        return label
    if by_sound:
        return sound or (meaning if clear else "")
    return meaning if clear else sound or ""


def glossary_build(info, proj, cfg, cb, stop=None):
    """يحدّث قاموس اللعبة: الأنواع من ملفاتها ومن الويكي، والعربية حسب النوع. يعيد (المعلومات، هل اكتمل البحث)."""
    root = info["root"]
    meta, pairs = glossary_meta(root), [x[:2] for x in names_load(root)]
    terms, ar_of, now = meta["terms"], dict(pairs), time.time()
    first, off = dict(ar_of), terms_removed(root)
    cand = glossary_candidates(info, proj)
    uses = _term_uses([t for t in cand if t not in ar_of], [t for t in proj.sources() if t])
    ask = [t for t in list(dict.fromkeys(list(ar_of) + list(cand)))[:400] if t not in set(meta.get("asked") or ())]
    kinds, labels, searched, about = {}, meta.get("labels") or {}, False, ""
    if ask:
        cb.status("يبحث عن اللعبة ومصطلحاتها…")
        kinds, got, wiki, about, searched = glossary_search(root, ask, stop)
        labels.update(got)
        if searched:
            meta.update(asked=sorted(set(meta.get("asked") or ()) | set(ask)), wiki=wiki or meta.get("wiki") or "",
                        labels=labels, searched=now)
    if stop is not None and stop.is_set():
        return meta, False
    card = meta.get("card") or {}
    meta["card"] = {"about": about or card.get("about") or "", "src": "wikipedia" if about else card.get("src") or "",
                    "tone": game_tone(proj.sources())}
    rule = (lib_get(root) or {}).get("names_rule") or "kind"
    todo = {}
    for en in list(dict.fromkeys(list(ar_of) + list(cand))):
        t = terms.get(en) or {}
        kind = cand.get(en) or kinds.get(en) or t.get("kind") or ("person" if en in labels else None)
        if not kind or is_kin(en) or en in off:
            continue
        src = "اللعبة" if cand.get(en) else "الويكي" if en in kinds or en in labels else t.get("src") or ""
        if en in ar_of:
            if ar_of[en] != t.get("ar"):  # كتبها اللاعب، أو من قبل القاموس: يُعرف نوعها ولا تتغير
                terms[en] = dict(t, kind=kind, src=src)
                continue
        else:
            mid, low = uses.get(en, (0, False))
            name_like = kind in ("person", "place")
            if low and mid < 3:
                continue  # كلمة عادية في هذه اللعبة (Fire، Shield)
            if not mid and not name_like:
                continue  # لا ترد في جملة: ترجمتها وحدها تكفي
        if t.get("how") != [kind, rule]:
            todo[en] = (kind, src)
    if todo:
        cb.status("يثبّت مصطلحات اللعبة (%d)…" % len(todo))
        names = list(todo)[:300]
        try:
            sound = transliterate_names(names, cfg)
        except Exception:  # noqa
            sound = {}
        try:
            mean, _errs = make_live_translator(cfg).translate(names)
        except Exception:  # noqa
            mean = {}
        held = meta.setdefault("held", {})
        for en in names:
            kind, src = todo[en]
            m = (mean.get(en) or "").strip()
            ar = glossary_ar(en, kind, rule, (sound.get(en) or "").strip(), m, labels.get(en, ""))
            if not ar or len(ar) > 60 or "\n" in ar or TOKEN_RE.search(ar):
                continue
            t = terms.get(en) or {}
            if term_softened(en, ar):
                held[en] = ar  # يُعرض على اللاعب ولا يُفرض
                continue
            old = [x for x in dict.fromkeys((t.get("old") or []) + [ar_of.get(en), sound.get(en), m]) if x and x != ar]
            terms[en] = {"kind": kind, "src": src, "ar": ar, "how": [kind, rule], "old": old}
            ar_of[en] = ar
        cur = {x[0]: x[1] for x in names_load(root)}  # البحث يأخذ دقائق: ما عدّله اللاعب أو حذفه أثناءها يبقى كما صار
        off = terms_removed(root)
        cur.update({a: b for a, b in ar_of.items() if b != first.get(a) and cur.get(a) == first.get(a) and a not in off})
        names_save(root, [[a, b] for a, b in cur.items()])
    glossary_meta_save(root, meta)
    return meta, searched


# ---------------- التصحيح: المصطلح وحده داخل الجملة ----------------
_AR_PRE = r"(?<!\w)([وف]?[بلك]?)"


def _ar_form_rx(ar):
    """الكلمة العربية في جملة، بحروف الجر والعطف الملتصقة بها («وبالظل»، «للظل»)."""
    rx = _AR_PRE + re.escape(ar) + r"(?!\w)"
    if ar.startswith("ال") and len(ar) >= 4:
        rx = "(?:%s|(?<!\\w)([وف]?ل)ل%s(?!\\w))" % (rx, re.escape(ar[2:]))
    return re.compile(rx)


def _ar_bones(w):
    return re.sub("[اأإآويىءئؤةه\u064b-\u0652]", "", w)


def glossary_rules(pairs, olds=None):
    """قواعد التصحيح من [(المصطلح، عربيته)]، الأطول أولاً. olds: كتابات عربية سابقة لكل مصطلح."""
    out = []
    for en, ar in sorted(((x[0], x[1]) for x in pairs if x[0] and x[1] and not is_kin(x[0])), key=lambda x: -len(x[0])):
        old = [o for o in dict.fromkeys((olds or {}).get(en) or ()) if o and o != ar and len(o) >= 3 and has_arabic(o)]
        out.append((en, ar, re.compile(r"(?<!\w)" + re.escape(en) + r"(?!\w)"), _ar_form_rx(ar),
                    [_ar_form_rx(o) for o in sorted(old, key=len, reverse=True)]))
    return out


def glossary_fix(src, tr, rules):
    """يعيد (الترجمة، هل بقي مصطلح لم يُعرف مكانه فيها). ما كُتب صحيحاً يبقى كما هو، والشكل المعروف يُستبدل وحده."""
    rest, new, missing, right = src, tr, False, []
    hits = []
    for r in rules:
        if r[0] in rest and r[2].search(rest):
            rest = r[2].sub("\0", rest)
            hits.append(r)
    for en, ar, _rx, _arx, _olds in hits:
        if src.strip() == en:
            return src.replace(en, ar), False
        right.append(ar)
    for en, ar, rx, arx, olds in hits:
        if has_arabic(new):
            new = rx.sub(lambda m, ar=ar: ar, new)
        if arx.search(new):
            continue
        plain = re.search(r"(?<!\w)" + re.escape(en.lower()) + r"(?!\w)", rest)  # الكلمة العادية في الجملة نفسها
        for o in () if plain else olds:
            got = o.sub(lambda m, ar=ar: next((g for g in m.groups() if g), "") + ar, new)
            if got != new:
                new = got
                break
        else:
            bones, other = _ar_bones(ar), {w for a in right if a != ar for w in a.split()}
            near = [w for w in dict.fromkeys(re.findall(r"\w+", new)) if len(w) >= 3 and w not in other and re.sub("[أإآ]", "ا", w[0]) == re.sub("[أإآ]", "ا", ar[0])
                    and _ar_bones(w) == bones] if " " not in ar and len(bones) >= 2 and not plain else []
            if len(near) == 1:  # شكل آخر للاسم نفسه (ريز، راز)
                new = re.sub(r"(?<!\w)" + re.escape(near[0]) + r"(?!\w)", lambda m, ar=ar: ar, new)
            else:
                missing = True
    return new, missing


def memory_refresh(root, mem, mem0):
    """قبل حفظ المحرر: الجمل التي لم يغيّرها اللاعب تأخذ ترجمتها الحالية في اللعبة. القاموس والتحسين يعملان في
    الخلفية والمحرر مفتوح، وكان حفظه يعيدها كما فتحها. mem0: الترجمات كما فُتحت."""
    try:
        now = load_project(root, Callbacks(log=lambda m: None, status=lambda m: None))[1].memory
    except Exception:  # noqa
        return
    for s, t in now.items():
        if t and s in mem and mem[s] == mem0.get(s) != t:
            mem[s] = mem0[s] = t


def _glossary_write(root, cfg, changes, quiet):
    """يحفظ {الجملة: (القديمة، الجديدة)} فوق ما في اللعبة الآن: ما تغيّر أثناء العمل (المحرر، التحسين) يبقى كما صار."""
    if not changes or _refine_blocked(root):
        return 0
    info, proj = load_project(root, quiet)
    mine = manual_load(root)
    new = {s: b for s, (a, b) in changes.items() if s not in mine and proj.memory.get(s) == a and a != b}
    if new:
        proj.memory.update(new)
        proj.memory.update({s: t for s, t in mine.items() if s in proj.memory})
        save_project(info, proj, cfg, quiet)
    return len(new)


def glossary_run(root, cfg, cb, stop, build=True):
    """في الخلفية بعد الترجمة الأولى، أو بعد إغلاق لعبة تُرجم أثناءها جديد (build=False: بلا بناء القاموس من الصفر): يبني القاموس ثم يصحح الجمل المتأثرة وحدها. تبقى ترجمتها القديمة حتى تصل
    الصحيحة. يعيد {"fixed"، "searched"، "wiki"}، أو None للعبة أُزيل تعريبها."""
    if _refine_blocked(root):
        return None
    quiet = Callbacks(log=lambda m: None, status=lambda m: None)
    info, proj = load_project(root, quiet)
    meta, searched = glossary_meta(root), False
    wolf_live_settle(info, proj, cfg, cb, root)
    if build and cfg.get("auto_names", True):
        meta, searched = glossary_build(info, proj, cfg, cb, stop)
    out = {"fixed": 0, "searched": searched, "wiki": meta.get("wiki") or ""}
    pairs = names_load(root)
    if stop.is_set() or not pairs:
        return out
    plain = names_ordinary(root)
    applied, mine = names_applied(root) or {}, manual_load(root)
    olds = {en: list((meta["terms"].get(en) or {}).get("old") or []) + [applied.get(en), proj.memory.get(en)]
            for en, *_ in pairs}
    rules = glossary_rules([x for x in pairs if x[0] not in plain], olds)
    e, drafts = lib_get(root) or {}, drafts_load(root)
    ai = e.get("refined_with") or e.get("refine_some")  # جمل حسّنها النموذج: يُصحَّح المصطلح فيها ولا تعود إلى Google
    seen, tried = _chat_seen_load(root), dict(meta.get("tried") or {})
    now, later = {}, {}
    for s in dict.fromkeys(proj.sources()):
        t = proj.memory.get(s)
        if not t or s in mine:
            continue
        new, missing = glossary_fix(s, t, rules)
        if new != t:
            now[s] = (t, new)
        if missing and not (ai and s not in drafts) and s not in seen:
            sig = "|".join(r[1] for r in rules if r[0] in s)
            if tried.get(s) != sig:
                later[s] = (new, sig)
    if stop.is_set():
        return out
    out["fixed"] += _glossary_write(root, cfg, now, quiet)
    names_applied_save(root, pairs)
    if later:
        tr = make_live_translator(cfg, root)
        todo = sorted(later, key=len)  # القوائم والأسماء قبل الحوار
        cb.progress(0, len(todo))
        ready = {}
        for i in range(0, len(todo), 60):
            part = todo[i:i + 60]
            got, _errs = tr.translate(part, None, stop)
            if stop.is_set():
                break
            for s in part:
                if s not in got:
                    continue  # تعذر الطلب: تُجرَّب المرة القادمة
                new, missing = glossary_fix(s, got[s], rules)
                if has_arabic(new) and not marks_only(new) and not missing and not (cfg.get("faithful", True) is not False
                                                            and softens_again(s, later[s][0], new)):
                    ready[s] = (later[s][0], new)
                else:
                    tried[s] = later[s][1]
            cb.progress(min(i + 60, len(todo)), len(todo))
            if len(ready) >= 300:
                out["fixed"] += _glossary_write(root, cfg, ready, quiet)
                ready = {}
        out["fixed"] += _glossary_write(root, cfg, ready, quiet)
        meta = glossary_meta(root)
        meta["tried"] = tried
        glossary_meta_save(root, meta)
    if build and not stop.is_set():
        lib_set(root, glossary_at=time.time() if searched or not cfg.get("auto_names", True) or meta.get("asked") else None)
    return out
