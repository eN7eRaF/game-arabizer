# @arabizer-part indent=0
# ---------------- متجرا F95zone وitch.io داخل البرنامج: القائمة والبحث والفلاتر وصفحة اللعبة ----------------
# بيانات فقط (بلا واجهة). روابط تنزيل F95zone موقّعة باسم حساب المستخدم وبينها رابط مخفي يكشف التنزيل الآلي:
# لا نقرأ عناوينها ولا نفتحها هنا أبداً. نعرض أسماء المواقع فقط، والمستخدم يختار الرابط بنفسه في نافذة الموقع.
SHOP_DIR = os.path.join(CACHE_DIR, "shops")
SHOP_KINDS = ("steam", "gog", "itch", "f95")  # Epic يمنع القراءة الآلية لمتجره، فلا نقرؤه
SHOP_HOME = {"steam": "https://store.steampowered.com/", "gog": "https://www.gog.com/games", "itch": "https://itch.io/games"}
SHOP_SORTS = {"f95": (("date", "الأحدث"), ("rating", "الأعلى تقييماً"), ("likes", "الأكثر إعجاباً"), ("views", "الأكثر مشاهدة")),
              "itch": (("", "الرائجة"), ("newest", "الأحدث"), ("top-rated", "الأعلى تقييماً"), ("top-sellers", "الأكثر مبيعاً")),
              "steam": (("", "الرائجة"), ("new", "الأحدث"), ("rating", "الأعلى تقييماً"), ("top", "الأكثر مبيعاً")),
              "gog": (("trending", "الرائجة"), ("storeReleaseDate", "الأحدث"), ("reviewsRating", "الأعلى تقييماً"),
                      ("bestselling", "الأكثر مبيعاً"))}
F95_ENGINES = ("Ren'Py", "RPGM", "Unity", "Unreal Engine", "HTML", "QSP", "Wolf RPG", "Godot", "Java", "Flash", "RAGS",
               "ADRIFT", "Tads", "WebGL", "Others")
F95_TYPES = {"VN": "رواية مرئية", "Collection": "مجموعة ألعاب", "SiteRip": "أرشيف موقع"}
F95_STATUS = {"Completed": "مكتملة", "Onhold": "متوقفة مؤقتاً", "Abandoned": "متروكة"}
F95_PREFIX0 = {"7": "Ren'Py", "2": "RPGM", "13": "VN", "18": "Completed", "22": "Abandoned"}  # المؤكدة؛ البقية من الموقع نفسه
SHOP_AR_ENGINES = ("Ren'Py", "RPGM", "Unity", "Unreal Engine", "HTML", "QSP", "Wolf RPG", "Godot")  # يدعمها التعريب
# كل خيارات صفحة itch.io الجانبية (المسار كما في الموقع)؛ وسومه تُجلب من قائمته الكاملة
ITCH_GROUPS = (
    ("النوع", (("genre-action", "حركة"), ("genre-adventure", "مغامرات"), ("genre-rpg", "تقمص أدوار"),
               ("genre-visual-novel", "رواية مرئية"), ("tag-interactive-fiction", "قصة تفاعلية"), ("genre-puzzle", "ألغاز"),
               ("genre-platformer", "منصات"), ("genre-simulation", "محاكاة"), ("genre-strategy", "استراتيجية"),
               ("genre-shooter", "تصويب"), ("tag-survival", "بقاء"), ("tag-fighting", "قتال"), ("tag-racing", "سباقات"),
               ("tag-rhythm", "إيقاع"), ("tag-card-game", "بطاقات"), ("tag-educational", "تعليمية"), ("genre-sports", "رياضة"),
               ("genre-other", "أخرى"))),
    ("النظام", (("platform-windows", "Windows"), ("platform-osx", "macOS"), ("platform-linux", "Linux"),
                ("platform-web", "في المتصفح"))),
    ("السعر", (("free", "مجانية"), ("on-sale", "مخفّضة"), ("store", "مدفوعة"), ("5-dollars-or-less", "5 دولارات فأقل"),
               ("15-dollars-or-less", "15 دولاراً فأقل"))),
    ("النشر", (("last-day", "آخر يوم"), ("last-7-days", "آخر أسبوع"), ("last-30-days", "آخر شهر"))),
    ("مدة الجلسة", (("duration-minutes", "دقائق"), ("duration-half-hour", "نصف ساعة"), ("duration-hour", "ساعة"),
                    ("duration-hours", "ساعات"), ("duration-days", "أيام"))),
    ("اللاعبون", (("local-multiplayer", "جماعي على الجهاز نفسه"), ("multiplayer-server", "جماعي عبر الإنترنت"),
                  ("multiplayer-adhoc", "جماعي على الشبكة"))))
# وسوم الكبار: لا يذكرها itch.io في قائمة وسومه، وصفحاتها موجودة فيه
ITCH_ADULT = (("tag-adult", "Adult"), ("tag-nsfw", "NSFW"), ("tag-erotic", "Erotic"), ("tag-eroge", "Eroge"))
SHOP_ADULT_RX = re.compile(r"adult|nsfw|erotic|eroge|hentai|porn|\bsex|lewd|18", re.I)
STEAM_GENRES = ("Action", "Adventure", "RPG", "Strategy", "Simulation", "Casual", "Indie", "Sports", "Racing", "Puzzle",
                "Platformer", "Shooter", "Fighting", "Horror", "Survival", "Visual Novel", "Roguelike", "Metroidvania",
                "Point & Click", "Hidden Object", "Card Game", "Board Game", "Tower Defense", "City Builder", "MMORPG",
                "Rhythm", "Early Access")
# أسماء الوسوم بالعربية؛ ما ليس هنا يظهر باسمه في المتجر
TAGS_AR = dict(x.split("=") for x in """action=حركة|adventure=مغامرات|rpg=تقمص أدوار|role playing=تقمص أدوار|strategy=استراتيجية
simulation=محاكاة|casual=خفيفة|indie=مستقلة|sports=رياضة|racing=سباقات|puzzle=ألغاز|platformer=منصات|platform=منصات|shooter=تصويب
fighting=قتال|combat=قتال|horror=رعب|psychological horror=رعب نفسي|survival=بقاء|survival horror=رعب وبقاء|visual novel=رواية مرئية
roguelike=روغلايك|roguelite=روغلايت|roguevania=روغفانيا|metroidvania=ميترويدفانيا|point & click=أشر واضغط|point and click=أشر واضغط
hidden object=أغراض مخفية|card game=بطاقات|board game=ألعاب طاولة|tower defense=دفاع أبراج|city builder=بناء مدن|mmorpg=أدوار جماعية ضخمة
rhythm=إيقاع|music=موسيقى|early access=وصول مبكر|free to play=مجانية|singleplayer=لاعب واحد|single player=لاعب واحد
multiplayer=جماعي|co op=تعاوني|online co op=تعاوني عبر الإنترنت|local co op=تعاوني محلي|local multiplayer=جماعي محلي|pvp=لاعب ضد لاعب
pve=لاعبون ضد البيئة|open world=عالم مفتوح|sandbox=عالم حر|story rich=قصة غنية|atmospheric=أجواء مميزة|fantasy=خيال|dark fantasy=خيال مظلم
sci fi=خيال علمي|space=فضاء|mystery=غموض|detective=تحقيق|romance=رومانسية|comedy=كوميديا|humor=فكاهة|funny=مضحكة|drama=دراما
thriller=تشويق|crime=جريمة|historical=تاريخية|medieval=قرون وسطى|western=غرب أمريكي|war=حرب|military=عسكرية|zombies=زومبي
vampire=مصاصو دماء|dragons=تنانين|magic=سحر|mythology=أساطير|post apocalyptic=ما بعد الكارثة|cyberpunk=سايبربانك|steampunk=ستيمبانك
futuristic=مستقبلية|robots=روبوتات|aliens=كائنات فضائية|pirates=قراصنة|ninja=نينجا|2d=ثنائية الأبعاد|3d=ثلاثية الأبعاد
pixel graphics=رسوم بكسل|pixel art=رسوم بكسل|anime=أنمي|cartoony=كرتونية|cute=لطيفة|colorful=ملونة|dark=مظلمة|retro=كلاسيكية الطابع
classic=كلاسيكية|old school=على الطراز القديم|minimalist=بسيطة|stylized=بأسلوب فني|realistic=واقعية|hand drawn=مرسومة باليد
first person=منظور الشخص الأول|third person=منظور الشخص الثالث|top down=من الأعلى|isometric=متساوية القياس|side scroller=تمرير جانبي
turn based=بالأدوار|turn based combat=قتال بالأدوار|turn based strategy=استراتيجية بالأدوار|turn based tactics=تكتيك بالأدوار
tactical rpg=أدوار تكتيكية|tactical=تكتيكية|action rpg=أدوار وحركة|jrpg=أدوار يابانية|crpg=أدوار كلاسيكية|party based rpg=أدوار بفريق
rts=استراتيجية آنية|real time=وقت حقيقي|grand strategy=استراتيجية كبرى|4x=استراتيجية توسع|wargame=حربية|fps=تصويب من منظور الأول
hack and slash=ضرب وتقطيع|beat 'em up=عراك شوارع|souls like=سولزلايك|bullet hell=جحيم الرصاص|shoot 'em up=إطلاق نار متواصل
stealth=تسلل|parkour=باركور|exploration=استكشاف|crafting=صناعة|building=بناء|base building=بناء قواعد|management=إدارة
resource management=إدارة موارد|economy=اقتصاد|farming sim=محاكاة مزرعة|farming=زراعة|life sim=محاكاة حياة|dating sim=محاكاة مواعدة
cooking=طبخ|fishing=صيد|driving=قيادة|flight=طيران|trains=قطارات|education=تعليمية|educational=تعليمية|logic=منطق|physics=فيزياء
word game=كلمات|trivia=معلومات|typing=كتابة|interactive fiction=قصة تفاعلية|text based=نصية|choices matter=خيارات مؤثرة
choose your own adventure=اختر مغامرتك|multiple endings=نهايات متعددة|character customization=تخصيص الشخصية|deckbuilding=بناء مجموعة أوراق
procedural generation=عوالم مولّدة|perma death=موت دائم|loot=غنائم|inventory management=إدارة الحقيبة|difficult=صعبة|relaxing=مريحة
short=قصيرة|cozy=دافئة|emotional=مؤثرة|great soundtrack=موسيقى رائعة|soundtrack=موسيقى|female protagonist=بطلة أنثى|family friendly=للعائلة
nature=طبيعة|cats=قطط|dogs=كلاب|animals=حيوانات|dinosaurs=ديناصورات|underwater=تحت الماء|vr=واقع افتراضي|controller=يد تحكم
moddable=قابلة للتعديل|remake=إعادة صنع|remaster=نسخة محسّنة|gothic=قوطية|noir=نوار|surreal=سريالية|lore rich=عالم غني بالتفاصيل
violent=عنف|gore=دموية|mature=للبالغين|nudity=عُري|sexual content=محتوى جنسي|achievements=إنجازات|good old game=ألعاب قديمة جيدة
superpowers=قوى خارقة|mystery dungeon=زنزانة غامضة|dungeon crawler=زنزانات|creature collector=جمع مخلوقات|voiced=أصوات
animated=مشاهد متحركة|2dcg=رسوم 2D|3dcg=رسوم 3D|2d game=لعبة 2D|3d game=لعبة 3D|male protagonist=بطل ذكر|school setting=مدرسة
adult=للكبار|erotic=إيروتيكية|single=لاعب واحد|multi=جماعي|coop=تعاوني|leaderboards=لوحات صدارة|controller support=دعم يد التحكم|cloud saves=حفظ سحابي
in game overlay=واجهة GOG أثناء اللعب|overlay=واجهة GOG أثناء اللعب|galaxy multiplayer=جماعي عبر Galaxy""".replace("\n", "|").split("|"))


def shop_tag_ar(name):
    """اسم الوسم بالعربية إن عُرف، وإلا كما هو في المتجر."""
    n = re.sub(r"[\s\-_]+", " ", (name or "").replace("’", "'")).strip()
    return TAGS_AR.get(n.lower()) or n


def itch_tag_slug(name):
    """اسم الوسم ← مساره في itch.io («2.5D» ← tag-25d)."""
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[.'’]", "", (name or "").lower())).strip("-")
    return "tag-" + s if s else ""


def itch_all_tags():
    """كل وسوم itch.io: قائمة التصفّح، ثم ما تزيده صفحات الوسوم نفسها، ثم وسوم الكبار."""
    from concurrent.futures import ThreadPoolExecutor
    d = json.loads(_http_text("https://itch.io/tags.json?format=browse&classification=game", timeout=25))
    r = [(t["url"].strip("/"), t["name"], bool(t.get("primary"))) for t in d["tags"] if t.get("name") and t.get("url")]
    out = dict((v, n) for v, n, _p in sorted(r, key=lambda x: not x[2]))

    def page(i):
        try:
            return _http_text("https://itch.io/tags?page=%d" % i, timeout=25)
        except Exception:  # noqa — صفحة ناقصة لا تمنع البقية
            return ""
    first = page(1)
    last = min(40, max([int(x) for x in re.findall(r"tags\?page=(\d+)", first)] or [1]))
    with ThreadPoolExecutor(4) as ex:
        for pg in [first] + list(ex.map(page, range(2, last + 1))):
            for v, n in re.findall(r'href="(?:https://itch\.io)?/games/(tag-[\w-]+)"[^>]*>([^<]{2,40})</a>', pg):
                out.setdefault(v, html_text(n))
    items = list(out.items())
    return items[:8] + [x for x in ITCH_ADULT if x[0] not in out] + items[8:]


def shop_cache(name, make, days=7):
    """قائمة من الموقع تُحفظ أياماً. تعذر جلبها: القديمة، وإلا None (المتجر يعمل بلا خياراتها)."""
    p = os.path.join(SHOP_DIR, name + ".json")
    old = None
    try:
        with open(p, encoding="utf-8") as f:
            old = json.load(f)
        if time.time() - os.path.getmtime(p) < days * 86400:
            return old
    except (OSError, ValueError):
        pass
    try:
        d = make()
    except Exception:  # noqa
        d = None
    if not d:
        return old
    try:
        os.makedirs(SHOP_DIR, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError:
        pass
    return d


def shop_facets(kind):
    """خيارات الفلترة كلها كما في المتجر: [{"id", "title", "multi", "items": [(القيمة، النص، الاسم الأصلي)]}].
    الوسوم تُجلب من الموقع، فلا ينقص منها شيء ولا نثبّت أرقامها في البرنامج."""
    def grp(i, title, items, multi=False):
        return {"id": i, "title": title, "multi": multi, "items": [tuple(x) if len(x) > 2 else (x[0], x[1], x[1]) for x in items]}
    ar = lambda items: [(v, shop_tag_ar(n), n) for v, n in items]  # noqa: E731
    if kind == "f95":
        m = f95_meta()
        ids = {n: i for i, n in m["prefixes"].items()}
        tags = sorted(ar(m["tags"].items()), key=lambda x: (not has_arabic(x[1]), x[2].lower()))
        out = [grp("engine", "المحرك", [(ids[n], n) for n in F95_ENGINES if n in ids]),
               grp("type", "النوع", [(ids[n], t) for n, t in F95_TYPES.items() if n in ids]),
               grp("status", "الحالة", [(ids[n], t) for n, t in F95_STATUS.items() if n in ids]),
               grp("tags", "الوسوم", tags, True)]
    elif kind == "itch":
        known = {v for _t, items in ITCH_GROUPS for v, _n in items}
        tags = [x for x in shop_cache("itch_tags2", itch_all_tags) or [] if x[0] not in known]
        out = [grp(t, t, items) for t, items in ITCH_GROUPS] + [dict(grp("tags", "الوسوم", ar(tags), True), free=itch_tag_slug)]
    elif kind == "steam":
        tags = shop_cache("steam_tags", lambda: [(str(x["tagid"]), x["name"]) for x in json.loads(_http_text(
            "https://store.steampowered.com/tagdata/populartags/english", timeout=25))]) or []
        by = {n: v for v, n in tags}
        gen = [n for n in STEAM_GENRES if n in by]
        out = [grp("genre", "النوع", ar([(by[n], n) for n in gen]), True),
               grp("os", "النظام", [("win", "Windows"), ("mac", "macOS"), ("linux", "Linux / SteamOS")]),
               grp("price", "السعر", [("maxprice=free", "مجانية"), ("specials=1", "مخفّضة")]),
               grp("tags", "الوسوم", ar([x for x in tags if x[1] not in gen]), True)]
    else:
        g = shop_cache("gog_filters", gog_filters) or {}
        out = [grp("genres", "النوع", ar(g.get("genres") or []), True),
               grp("systems", "النظام", [("windows", "Windows"), ("osx", "macOS"), ("linux", "Linux")]),
               grp("price", "السعر", [("price=between:0,0", "مجانية"), ("discounted=eq:true", "مخفّضة")]),
               grp("features", "المزايا", ar(g.get("features") or []), True),
               grp("tags", "الوسوم", ar(g.get("tags") or []), True)]
    return [x for x in out if x["items"]]


def shop_list(kind, page=1, search="", sort="", sel=None):
    """صفحة من أي متجر: (الألعاب، هل توجد صفحة بعدها). sel: {المجموعة: [القيم المختارة]}."""
    sel = sel or {}
    pick = lambda *k: [v for i in k for v in sel.get(i) or []]  # noqa: E731
    if kind == "f95":
        if not _f95_cookie():
            raise F95LoginNeeded("سجّل الدخول بحسابك في F95zone لتظهر ألعابه هنا.")
        rows, pages = f95_query(page, search, sort, pick("engine", "type", "status"), pick("tags"))
        meta = f95_meta()
        return [f95_item(r, meta) for r in rows], page < pages
    if kind == "itch":
        return itch_list(page, search, sort, pick(*(t for t, _i in ITCH_GROUPS), "tags"))
    if kind == "steam":
        return steam_list(page, search, sort, pick("genre", "tags"), pick("os"), pick("price"))
    return gog_list(page, search, sort, sel)


def shop_ago_ar(s):
    """«6 mins» / «3 hrs» / «2 days» ← «قبل 6 دقائق» …؛ ما لا يُعرف يعود فارغاً."""
    s = (s or "").strip().lower()
    if s in ("just now", "now"):
        return "الآن"
    if s == "yesterday":
        return "أمس"
    m = re.match(r"(\d+|an?)\s*(min|hr|hour|day|week|month|year)", s)
    if not m:
        return ""
    n = 1 if m.group(1).startswith("a") else int(m.group(1))
    f = {"min": ("دقيقة", "دقيقتين", "دقائق", "دقيقة"), "hr": ("ساعة", "ساعتين", "ساعات", "ساعة"),
         "day": ("يوم", "يومين", "أيام", "يوماً"), "week": ("أسبوع", "أسبوعين", "أسابيع", "أسبوعاً"),
         "month": ("شهر", "شهرين", "أشهر", "شهراً"), "year": ("سنة", "سنتين", "سنوات", "سنة")}
    f = f["hr" if m.group(2) == "hour" else m.group(2)]
    return "قبل " + (f[0] if n == 1 else f[1] if n == 2 else "%d %s" % (n, f[2] if n <= 10 else f[3]))


# ---------- F95zone ----------
def f95_meta_parse(page):
    """أرقام المحركات والحالات والوسوم من صفحة القائمة: {"prefixes": {"7": "Ren'Py"}, "tags": {"45": "2dcg"}}."""
    def txt(s):
        try:
            return html.unescape(json.loads('"%s"' % s))
        except ValueError:
            return html.unescape(s)
    import html
    known = {k.lower(): k for k in F95_ENGINES + tuple(F95_STATUS) + tuple(F95_TYPES)}
    pre = {}
    for m in re.finditer(r"\{[^{}]{0,300}\}", page or ""):
        i = re.search(r'"(?:prefix_)?id"\s*:\s*"?(\d+)', m.group(0))
        n = re.search(r'"(?:name|title)"\s*:\s*"((?:[^"\\]|\\.)*)"', m.group(0))
        name = known.get(txt(n.group(1)).lower()) if i and n else None
        if name:
            pre[i.group(1)] = name
    tags = {}
    m = re.search(r'["\']?tags["\']?\s*[:=]\s*\{([^{}]+)\}', page or "")
    for k, v in re.findall(r'"(\d+)"\s*:\s*"((?:[^"\\]|\\.)+)"', m.group(1) if m else ""):
        tags[k] = txt(v)
    return {"prefixes": pre, "tags": tags}


def f95_meta():
    """أرقام الفلاتر (تُحفظ أسبوعاً). إن تغيّر شكل الصفحة: المؤكد منها فقط، والقائمة تبقى تعمل."""
    p = os.path.join(SHOP_DIR, "f95_meta.json")
    old = None
    try:
        with open(p, encoding="utf-8") as f:
            old = json.load(f)
        if time.time() - os.path.getmtime(p) < 7 * 86400:
            return old
    except (OSError, ValueError):
        pass
    try:
        d = f95_meta_parse(_http_page(F95 + "/sam/latest_alpha/", timeout=25, referer=F95 + "/").decode("utf-8", "replace"))
    except Exception:  # noqa
        d = {"prefixes": {}, "tags": {}}
    if not d["prefixes"] and old:
        return old
    d["prefixes"] = dict(F95_PREFIX0, **d["prefixes"])
    try:
        os.makedirs(SHOP_DIR, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError:
        pass
    return d


def f95_query(page=1, search="", sort="date", prefixes=(), tags=(), rows=30):
    """قائمة F95zone كما تطلبها صفحته: (الألعاب، عدد الصفحات)."""
    q = [("cmd", "list"), ("cat", "games"), ("page", page)]
    q += [("prefixes[]", x) for x in prefixes if x] + [("tags[]", x) for x in tags if x]
    if search:
        q.append(("search", search))
    q += [("sort", sort), ("rows", rows), ("_", int(time.time() * 1000))]
    u = F95 + "/sam/latest_alpha/latest_data.php?" + urllib.parse.urlencode(q, quote_via=urllib.parse.quote)
    try:
        raw = _http_page(u, timeout=20, referer=F95 + "/sam/latest_alpha/")
    except Exception as ex:  # noqa
        body = b""
        try:
            body = ex.read()[:4000]
        except Exception:  # noqa
            pass
        try:
            with open(os.path.join(CACHE_DIR, "logs", "last_f95_list.json"), "wb") as f:
                f.write(("ERROR %r\n%s\n" % (ex, u)).encode("utf-8") + body)
        except Exception:  # noqa
            pass
        if b"logged in" in body:
            raise F95LoginNeeded("قائمة F95zone تتطلب تسجيل الدخول بحسابك.")
        raise
    try:
        with open(os.path.join(CACHE_DIR, "logs", "last_f95_list.json"), "wb") as f:
            f.write(raw)
    except Exception:  # noqa
        pass
    data = json.loads(raw.decode("utf-8", "replace"))
    msg = data.get("msg")
    if isinstance(msg, str) and "log" in msg.lower():
        raise F95LoginNeeded("قائمة F95zone تتطلب تسجيل الدخول بحسابك.")
    msg = msg if isinstance(msg, dict) else {}
    return msg.get("data") or data.get("data") or [], int((msg.get("pagination") or {}).get("total") or 1)


def f95_item(r, meta):
    """سطر من القائمة ← لعبة بالشكل الموحّد لصفحة المتجر."""
    import html
    names = [meta["prefixes"].get(str(x)) for x in r.get("prefixes") or []]
    img = str(r.get("cover") or (r.get("screens") or [""])[0] or "")
    try:
        rate = round(float(r.get("rating") or 0), 1)
    except (TypeError, ValueError):
        rate = 0
    ver = html.unescape(str(r.get("version") or ""))
    return {"key": "f95:%s" % r.get("thread_id"), "shop": "f95", "id": str(r.get("thread_id")),
            "title": html.unescape(str(r.get("title") or "")), "ver": "" if ver.lower() == "unknown" else ver,
            "dev": html.unescape(str(r.get("creator") or "")), "rating": rate, "when": shop_ago_ar(str(r.get("date") or "")),
            "image": ("https:" + img) if img.startswith("//") else img,
            "engine": next((x for x in names if x in F95_ENGINES), ""),
            "status": next((F95_STATUS[x] for x in names if x in F95_STATUS), ""),
            "tags": [meta["tags"].get(str(t)) or "" for t in r.get("tags") or []],
            "url": "%s/threads/%s/" % (F95, r.get("thread_id")), "raw": r}


def f95_thread_extra(page, first):
    """من صفحة اللعبة: النسخة والأنظمة واللغة والتقييم والوسوم، وأسماء مواقع التنزيل الظاهرة لكل نظام (بلا روابط)."""
    text = _strip_html(first, 20000)

    def field(n):
        m = re.search(r"(?im)^\s*%s\s*:\s*(.+)$" % n, text)
        return m.group(1).strip()[:80] if m else ""
    rate = re.search(r'"ratingValue"\s*:\s*([\d.]+)', page)
    pre = [html_text(x) for x in re.findall(r'(?is)prefix_id=\d+"[^>]*class="labelLink".*?<span[^>]*>(.*?)</span>',
                                            (re.search(r"(?is)<h1[^>]*p-title-value.*?</h1>", page) or [""])[0])]
    hosts = []
    # عناصر مخفية عن القارئ: ليست جزءاً مما يراه، فلا نعرضها
    vis = re.sub(r'(?is)<span[^>]*class="[^"]*u-hidden[^"]*"[^>]*>.*?</span>', "", first)
    heads = [m.end() for m in re.finditer(r"(?i)>\s*downloads?\s*:?\s*<", vis)]
    for line in re.split(r"(?i)<br\s*/?>|</div>", vis[heads[-1]:] if heads else "")[:14]:
        names = [html_text(x) for x in re.findall(r"(?is)<a\b[^>]*>(.*?)</a>", line)]
        names = [x.title() if x.isupper() else x for x in names if x and len(x) < 26]
        lab = html_text(line.split("<a", 1)[0]).strip(" :-–")
        if names and len(lab) < 40:
            hosts.append((lab, list(dict.fromkeys(names))))
    return {"ver": field("Version"), "os": field("OS"), "lang": field("Language"), "updated": field("Thread Updated"),
            "rating": round(float(rate.group(1)), 1) if rate else 0,
            "engine": next((x for x in pre if x in F95_ENGINES), ""),
            "status": next((F95_STATUS[x] for x in pre if x in F95_STATUS), ""),
            "tags": [html_text(x) for x in re.findall(r'(?is)<a[^>]*class="tagItem[^>]*>(.*?)</a>', page)][:24], "hosts": hosts}


def html_text(s):
    import html
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


# ---------- itch.io ----------
def itch_cells(page):
    """بطاقات الألعاب من صفحة قائمة أو بحث في itch.io."""
    import html
    out = []
    parts = re.split(r'(?=<div[^>]*\bclass="[^"]*\bgame_cell\b)', page or "")[1:]
    for c in parts:
        a = re.search(r'(?is)<a\b(?=[^>]*class="[^"]*\btitle\b[^"]*game_link)[^>]*href="([^"]+)"[^>]*>(.*?)</a>', c)
        gid = re.search(r'data-game_id="(\d+)"', c)
        if not a or not gid:
            continue
        url = html.unescape(a.group(1)).split("?")[0]
        img = re.search(r'(?i)(?:data-lazy_src|data-src|src)="(https?://[^"]+)"', c)

        def one(cls, c=c):
            m = re.search(r'(?is)<div[^>]*class="[^"]*\b%s\b[^"]*"[^>]*>(.*?)</div>' % cls, c)
            return html_text(m.group(1)) if m else ""
        rate = re.search(r"([\d.]+) average rating", c) or re.search(r"Rated ([\d.]+) out of 5", c)
        price = one("price_value")
        plats = [k for k, w in (("windows", "windows"), ("mac", "apple|macos"), ("linux", "tux|linux"))
                 if re.search(r'(?i)(?:icon-|Download for )(?:%s)' % w, c)]
        out.append({"key": "itch:" + gid.group(1), "shop": "itch", "id": gid.group(1), "title": html_text(a.group(2)),
                    "ver": "", "dev": one("game_author"), "rating": round(float(rate.group(1)), 1) if rate else 0, "when": "",
                    "image": html.unescape(img.group(1)) if img else "", "engine": "", "status": "", "works": plats,
                    "genre": one("game_genre"), "price": "" if price in ("", "$0") else price, "off": one("sale_tag"), "short": one("game_text"),
                    "tags": [], "url": url, "web": bool(re.search(r"(?i)web_flag|Play in browser", c)) and not plats})
    return out


def itch_list(page=1, search="", sort="", parts=()):
    """قائمة ألعاب itch.io: (الألعاب، هل توجد صفحة بعدها). parts: أجزاء المسار (genre-rpg، tag-horror، free…)."""
    if search:
        u = "https://itch.io/search?" + urllib.parse.urlencode({"type": "games", "q": search, "page": page})
        cells = itch_cells(_http_text(u, timeout=25))
        return cells, len(cells) >= 20
    path = "/games" + "".join("/" + x for x in [sort] + list(parts) if x)
    raw = _http_text("https://itch.io%s?page=%d&format=json" % (path, page), timeout=25)
    try:
        raw = json.loads(raw).get("content") or ""
    except ValueError:
        pass  # الصفحة نفسها بدل JSON
    cells = itch_cells(raw)
    return cells, len(cells) >= 20


# ---------- Steam ----------
def steam_rows(page):
    """صفوف بحث متجر Steam (results_html) ← ألعاب بالشكل الموحّد."""
    import html
    out = []
    for c in re.split(r'(?=<a\b[^>]*\bsearch_result_row\b)|(?=<a\b(?=[^>]*data-ds-appid)[^>]*search_result_row)', page or ""):
        aid = re.search(r'data-ds-appid="(\d+)"', c)  # حزم الألعاب بأرقام عدة مفصولة بفواصل: لا صفحة لعبة لها
        title = re.search(r'(?is)<span[^>]*class="title"[^>]*>(.*?)</span>', c)
        if not aid or not title:
            continue

        def one(cls, c=c):
            m = re.search(r'(?is)<div[^>]*class="[^"]*\b%s\b[^"]*"[^>]*>(.*?)</div>' % cls, c)
            return html_text(m.group(1)) if m else ""
        img = re.search(r'(?i)<img[^>]*src="([^"]+)"', c)
        rev = re.search(r'search_review_summary[^>]*data-tooltip-html="([^"]*)"', c)
        pct = re.search(r"(\d{1,3})\s*[%٪]", html.unescape(rev.group(1))) if rev else None
        price = one("discount_final_price")
        final = re.search(r'data-price-final="(\d+)"', c)
        free = "free" in (re.search(r'class="([^"]*discount_final_price[^"]*)"', c) or ["", ""])[1].split() or \
            bool(final and final.group(1) == "0")
        i = aid.group(1)
        out.append({"key": "steam:" + i, "shop": "steam", "id": i, "title": html_text(title.group(1)), "ver": "", "dev": "",
                    "rating": 0, "rate": "%s٪ إيجابية" % pct.group(1) if pct else "", "when": one("search_released"),
                    "image": "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/%s/header.jpg" % i,
                    "image2": html.unescape(img.group(1)) if img else "", "engine": "", "status": "", "tags": [],
                    "tag_ids": re.findall(r"\d+", (re.search(r'data-ds-tagids="([^"]*)"', c) or ["", ""])[1]),
                    "price": "" if free else price, "free": free, "off": one("discount_pct"), "base": one("discount_original_price"),
                    "works": [k for k, w in (("windows", "win"), ("mac", "mac"), ("linux", "linux"))
                              if re.search(r"platform_img %s\b" % w, c)],
                    "url": "https://store.steampowered.com/app/%s/" % i})
    return out


def steam_list(page=1, search="", sort="", tags=(), os_=(), price=()):
    q = [("query", ""), ("start", (page - 1) * 50), ("count", 50), ("infinite", 1), ("json", 1), ("category1", 998),
         ("l", "arabic")]
    q += {"new": [("sort_by", "Released_DESC"), ("filter", "popularnew")], "rating": [("sort_by", "Reviews_DESC")],
          "top": [("filter", "topsellers")]}.get(sort, []) if not search else [("term", search)]
    if tags:
        q.append(("tags", ",".join(tags)))
    if os_:
        q.append(("os", ",".join(os_)))
    q += [tuple(p.split("=", 1)) for p in price]
    d = json.loads(_http_text("https://store.steampowered.com/search/results/?" + urllib.parse.urlencode(q), timeout=25))
    return steam_rows(d.get("results_html") or ""), page * 50 < int(d.get("total_count") or 0)


# ---------- GOG ----------
def gog_catalog(**kw):
    q = dict({"limit": 48, "productType": "in:game,pack", "countryCode": "US", "locale": "en-US", "currencyCode": "USD"}, **kw)
    return json.loads(_http_text("https://catalog.gog.com/v1/catalog?" + urllib.parse.urlencode(q, safe=":,"), timeout=25))


def gog_filters():
    """أنواع GOG ومزاياه من قائمته. وسومه: القائمة تعطي عشرة فقط، فنجمعها من ألعابه نفسها، الأكثر تكراراً أولاً."""
    out, n, names = {"genres": [], "features": []}, {}, {}
    for page in range(1, 9):
        try:
            d = gog_catalog(page=page, limit=100, order="desc:trending")
        except Exception:  # noqa
            if page == 1:
                raise
            break
        f = d.get("filters") or {}
        for k in ("genres", "features"):
            out[k] = out[k] or [(x["slug"], x["name"]) for x in f.get(k) or []]
        for x in [t for g in d.get("products") or [] for t in g.get("tags") or []] + list(f.get("tags") or []):
            n[x["slug"]] = n.get(x["slug"], 0) + 1
            names[x["slug"]] = x["name"]
        if page >= int(d.get("pages") or 1):
            break
    out["tags"] = [(s, names[s]) for s in sorted(n, key=lambda s: -n[s])]
    return out


def gog_item(g):
    fix = lambda u: (("https:" + u) if (u or "").startswith("//") else (u or "")).replace("_{formatter}", "")  # noqa: E731
    pr = g.get("price") or {}
    amount = float((pr.get("finalMoney") or {}).get("amount") or re.sub(r"[^\d.]", "", pr.get("final") or "") or 0)
    r = g.get("reviewsRating") or 0
    return {"key": "gog:%s" % g.get("id"), "shop": "gog", "id": str(g.get("id")), "title": g.get("title") or "", "ver": "",
            "dev": "، ".join(g.get("developers") or []), "rating": round(r / 10.0, 1) if r else 0,
            "when": (g.get("storeReleaseDate") or g.get("releaseDate") or "")[:4], "date": g.get("releaseDate") or "",
            "image": fix(g.get("coverHorizontal") or g.get("logo")), "engine": "", "status": "",
            "genre": "، ".join(shop_tag_ar(x["name"]) for x in (g.get("genres") or [])[:2]),
            "price": pr.get("final") or "" if amount else "", "free": bool(pr) and not amount, "off": pr.get("discount") or "",
            "base": (pr.get("base") or "") if pr.get("discount") else "", "tall": fix(g.get("coverVertical")),
            "hero": fix(g.get("galaxyBackgroundImage")),
            "tags": [x["name"] for x in g.get("tags") or []],
            "works": [{"osx": "mac"}.get(x, x) for x in g.get("operatingSystems") or []],
            "url": g.get("storeLink") or "https://www.gog.com/en/game/%s" % (g.get("slug") or "")}


def gog_list(page=1, search="", sort="trending", sel=None):
    q = {"page": page, "order": "desc:" + (sort or "trending")}
    if search:
        q.update(query="like:" + search, order="desc:score")
    for k in ("genres", "systems", "features", "tags"):
        if (sel or {}).get(k):
            q[k] = "in:" + ",".join(sel[k])
    for p in (sel or {}).get("price") or []:
        k, v = p.split("=", 1)
        q[k] = v
    d = gog_catalog(**q)
    return [gog_item(g) for g in d.get("products") or []], page < int(d.get("pages") or 1)


def shop_rate(it):
    """تقييم اللعبة بصيغة متجرها."""
    return it.get("rate") or ("%s من 5" % it["rating"] if it.get("rating") else "")


def shop_price(it):
    """السعر والخصم، محصوران باتجاه يسار←يمين (وإلا صارت «-15%» «15%-» في السطر العربي)."""
    t = " ".join(x for x in (it.get("price"), it.get("off")) if x)
    return "مجانية" if it.get("free") else "\u2066%s\u2069" % t if t else ""


def shop_detail(it):
    """كل ما تعرضه صفحة اللعبة: وصف وصور ووسوم وحقائق، ومواقع التنزيل (F95zone) أو ملفاته (itch.io)."""
    if it["shop"] == "f95":
        m = _media_f95_thread(it["url"], hint=it.get("raw") or {"title": it["title"]})
        if not m:
            raise RuntimeError("لم أستطع قراءة صفحة اللعبة")
        ex = m.get("extra") or {}
        out = dict(it, desc=m["desc"], shots=[s["full"] for s in m["shots"]] or [m["cover"]], date=m.get("date") or "",
                   hosts=ex.get("hosts") or [], os=ex.get("os") or "", lang=ex.get("lang") or "")
        for k in ("ver", "rating", "engine", "status"):
            out[k] = it.get(k) or ex.get(k) or ""
        out["tags"] = ex.get("tags") or [t for t in it.get("tags") or [] if t]
        out["dev"] = it.get("dev") or m.get("dev") or ""
        return out
    if it["shop"] in ("steam", "gog"):
        m = _media_steam(it["id"]) if it["shop"] == "steam" else _media_gog(it["id"])
        if not m:
            raise RuntimeError("لا يعرض المتجر بيانات هذه اللعبة لمنطقتك")
        names = dict(shop_cache("steam_tags", lambda: None, 3650) or []) if it["shop"] == "steam" else {}
        return dict(it, desc=m["desc"], shots=[s["full"] for s in m["shots"]] or [m["wide"]], dev=it.get("dev") or m["dev"],
                    date=m["date"] or it.get("date") or it.get("when") or "", hosts=[], genre=m["genres"] or it.get("genre") or "",
                    tags=it.get("tags") or [names[i] for i in it.get("tag_ids") or [] if i in names], engine="", status="")
    pg = _itch_page(it["url"])
    rows = pg["rows"]
    out = dict(it, desc=pg["desc"] or it.get("short") or "", shots=[s["full"] for s in pg["shots"]] or [pg["og"] or it["image"]],
               date=rows.get("release date") or rows.get("published") or "", hosts=[], os=rows.get("platforms", ""),
               lang=rows.get("languages", ""), engine=rows.get("made with", ""), status=rows.get("status", ""),
               tags=[t.strip() for t in rows.get("tags", "").split(",") if t.strip()], files=None)
    out["dev"] = it.get("dev") or rows.get("author", "")
    if _itch_key():
        try:
            ups = itch_upload_choices((itch_api("games/%s/uploads" % it["id"]) or {}).get("uploads"))
            out["files"] = [{"name": u.get("display_name") or u.get("filename") or "", "size": u.get("size") or 0,
                             "os": sorted(_itch_plats(u))} for u in ups]
        except Exception:  # noqa — لعبة مدفوعة لم تُشترَ
            out["files"] = []
    return out


def shop_lib_index(items=None):
    """ألعاب المكتبة حسب صفحتها: {"f95:123" أو "itch:url": مدخل المكتبة}."""
    out = {}
    for e in items if items is not None else lib_load():
        u = e.get("page_url") or ""
        t = upd_f95_thread(u)
        if t:
            out["f95:" + t] = e
        elif e.get("appid"):
            out["steam:%s" % e["appid"]] = e
        elif ".itch.io/" in u:
            out["itch:" + re.sub(r"^https?://", "", u).split("?")[0].rstrip("/").lower()] = e
    return out


def shop_lib_entry(it, idx):
    if it["shop"] != "itch":
        return idx.get(it["key"])
    return idx.get("itch:" + re.sub(r"^https?://", "", it["url"]).rstrip("/").lower())


def shop_engine_ok(it):
    """محرك يدعم البرنامج تعريبه؟ (None: غير معروف)"""
    e = (it.get("engine") or "").lower().replace(" ", "")
    if not e:
        return None
    if any(x.lower().replace(" ", "") in e for x in SHOP_AR_ENGINES) or "rpgmaker" in e or "renpy" in e or "twine" in e:
        return True
    return False if it["shop"] == "f95" else None
