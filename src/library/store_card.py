# @arabizer-part indent=0
# ================= بيانات بطاقة المتجر (GOG وEpic Games وitch.io): صاحب الحساب وأرقام ألعابه، ولغة التنزيل، والإصلاح =================
# لغات ألعاب GOG كما يسميها. الأولى المعتادة: الترجمة منها أدق
GOG_LANGS = (("en", "الإنجليزية"), ("ar", "العربية"), ("fr", "الفرنسية"), ("de", "الألمانية"), ("es", "الإسبانية"),
             ("it", "الإيطالية"), ("br", "البرتغالية"), ("ru", "الروسية"), ("pl", "البولندية"), ("tr", "التركية"),
             ("jp", "اليابانية"), ("ko", "الكورية"), ("cn", "الصينية"))


def cards_hidden(c, kinds):
    """المنصات التي أخفى اللاعب بطاقتها بجانب المكتبة. steam_card=False من إصدار سابق: أخفاها كلها بزر واحد."""
    h = c.get("cards_hidden")
    return [k for k in kinds if k in h] if isinstance(h, list) else list(kinds) if c.get("steam_card") is False else []


def cards_hidden_put(c, kinds, kind, hide):
    """يُظهر بطاقة منصة أو يخفيها، والبقية كما هي."""
    c["cards_hidden"] = [k for k in kinds if (hide if k == kind else k in cards_hidden(c, kinds))]
    c.pop("steam_card", None)


def gog_lang():
    """اللغة التي تنزل بها ألعاب GOG الجديدة."""
    c = load_cfg().get("gog_lang")
    return c if c in dict(GOG_LANGS) else "en"


def _gog_avatar(url):
    """GOG يرسل رابط الصورة بلا امتداد، ولا يفتح إلا به (‎.jpg‎ = ‏256×256)."""
    u = str(url or "")
    u = "https:" + u if u.startswith("//") else u
    if not u.startswith("https://"):
        return ""
    return u if re.search(r"\.(jpe?g|png|webp)$", u) else u + ".jpg"


def store_profile_fetch(kind):
    """اسم صاحب الحساب وصورته من المنصة، ويحفظهما مع الحساب. لا يُحفظ من الرد غيرهما (فيه بريد اللاعب ورصيده).
    Epic: الاسم يصل مع كل تجديد للرمز، ولا يعطي صورة."""
    if kind not in ("gog", "itch"):
        return
    was = (store_account(kind) or {}).get("id")
    if kind == "itch":
        new = itch_profile()
    else:
        u = _sreq("https://embed.gog.com/userData.json", headers={"Authorization": "Bearer " + _gog_token()})
        new = {"name": u.get("username"), "avatar": _gog_avatar(u.get("avatar"))}
    with _STORES_LOCK:
        cur = store_account(kind)
        if cur and cur.get("id") == was and new["name"]:  # لم يتبدل الحساب أثناء الطلب
            _store_set(kind, dict(cur, **new))


def store_list_time(kind):
    """متى جُلبت قائمة ألعاب الحساب آخر مرة (0 = لم تُجلب)."""
    try:
        return os.path.getmtime(_owned_cache(kind))
    except OSError:
        return 0


def store_counts(kinds):
    """{المنصة: {games: ألعاب الحساب، here: المثبتة، ar: المعرّبة}}، بلا إنترنت."""
    out = {k: {"games": 0, "here": 0, "ar": 0} for k in kinds}
    for g in store_all(kinds):
        n = out[g["store"]]
        n["games"] += 1
        n["here"] += bool(g.get("path"))
        n["ar"] += bool(g.get("arabized"))
    return out


def store_repair(kind):
    """إصلاح بيانات المتجر: رمز وصول جديد، وقائمة وصور تُجلب من جديد. القائمة القديمة تبقى حتى تصل الجديدة.
    لا يمس الحساب ولا الألعاب ولا حفظها. يعيد حجم الصور المحذوفة."""
    old = store_owned_cached(kind)
    with _STORE_LOCK[kind]:
        _store_access.pop(kind, None)
        with _STORES_LOCK:
            a = store_account(kind)
            if a and a.get("access"):
                _store_set(kind, {k: v for k, v in a.items() if k not in ("access", "expires")})
    if kind == "epic":
        _epic_catalog_save({k: dict(v, t=0) for k, v in _epic_catalog_load().items()})
    new = store_owned(kind, True)
    store_profile_fetch(kind)
    freed = 0
    urls = {g.get(k) for g in old + new for k in ("image", "tall")} | {(store_account(kind) or {}).get("avatar")}
    for p in {media_file(u) for u in urls if u}:
        try:
            n = os.path.getsize(p)
            os.remove(p)
            freed += n
        except OSError:
            pass
    return freed
