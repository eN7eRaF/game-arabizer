# @arabizer-part indent=0
# ---------------- واجهة المتجر: لعبة بارزة ثم صفوف (العروض، الأكثر مبيعاً، الجديد) من قوائم المتجر نفسه ----------------
# بيانات فقط. تُقرأ من الموقع عند فتح المتجر، وتُعد قديمة بعد SHOP_FRONT_AGE فتُجلب من جديد: الأسعار والعروض تتغير.
SHOP_FRONT_AGE = 1800
STEAM_ART = "https://shared.fastly.steamstatic.com/store_item_assets/"
# كل صف: (الاسم، العنوان، الشكل، العدد، ترتيب «عرض الكل»، فلاترها)
SHOP_FRONT = {
    "steam": (("deals", "العروض", "deal", 3, "top", {"price": ["specials=1"]}), ("top", "الأكثر مبيعاً", "rank", 8, "top", {}),
              ("new", "الجديد", "poster", 6, "new", {})),
    "gog": (("deals", "العروض", "deal", 3, "bestselling", {"price": ["discounted=eq:true"]}),
            ("top", "الأكثر مبيعاً", "rank", 8, "bestselling", {}), ("new", "الجديد", "poster", 6, "storeReleaseDate", {})),
    "itch": (("pick", "ألعاب تستحق وقتك", "feature", 3, "", {}), ("deals", "مخفّضة الآن", "mini", 6, "", {"السعر": ["on-sale"]}),
             ("free", "العبها مجاناً", "small", 5, "", {"السعر": ["free"]})),
    "f95": (("new", "آخر التحديثات", "tile", 8, "date", {}), ("top", "الأعلى تقييماً", "rank", 8, "rating", {}),
            ("likes", "الأكثر إعجاباً", "mini", 6, "likes", {}))}
ITCH_MADE = (("made-with-renpy", "Ren'Py"), ("made-with-godot", "Godot"), ("made-with-rpg-maker", "RPG Maker"),
             ("made-with-unity", "Unity"))  # صفحات itch.io حسب المحرك: القائمة العادية لا تذكره
SHOP_HERO_N = 4


def steam_art(games):
    """صور الواجهة ووصفها من Steam: مساراتها فيها رمز يتغير لكل لعبة، فلا تُبنى من رقمها."""
    if not games:
        return
    q = {"ids": [{"appid": int(g["id"])} for g in games], "context": {"language": "arabic", "country_code": "SA"},
         "data_request": {"include_assets": True, "include_basic_info": True}}
    d = json.loads(_http_text("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?" + urllib.parse.urlencode(
        {"input_json": json.dumps(q, separators=(",", ":"))}), timeout=25))
    got = {str(x.get("appid") or x.get("id")): x for x in (d.get("response") or {}).get("store_items") or []}
    for g in games:
        x = got.get(g["id"]) or {}
        a = x.get("assets") or {}

        def url(*names, a=a):
            f = next((a[n] for n in names if a.get(n)), "")
            return STEAM_ART + a["asset_url_format"].replace("${FILENAME}", f) if f and a.get("asset_url_format") else ""
        g["hero"], g["tall"] = url("library_hero"), url("library_capsule_2x", "library_capsule")
        g["image"] = url("header") or g["image"]
        g["short"] = html_text((x.get("basic_info") or {}).get("short_description"))


def shop_turns(lists):
    """واحد من كل قائمة بالدور، بلا تكرار: لا يملأ محرك واحد الصف كله."""
    out, seen = [], set()
    for i in range(max([len(x) for x in lists] or [0])):
        for x in lists:
            if i < len(x) and x[i]["key"] not in seen:
                seen.add(x[i]["key"])
                out.append(x[i])
    return out


def f95_hero(games):
    """البارزة في F95zone: الأعلى تقييماً مما تحدّث حديثاً ويدعم البرنامج محركه، فتتبدل مع الموقع لا القائمة الثابتة نفسها."""
    ok = [g for g in games if g["image"] and shop_engine_ok(g)]
    best = shop_turns([sorted(ok, key=lambda g: -g["rating"])])[:SHOP_HERO_N]
    return [dict(g, short="، ".join(x for x in (g["dev"] and "من تطوير \u2068%s\u2069" % g["dev"], g["ver"] and "الإصدار \u2068%s\u2069" % g["ver"],
                                               g["when"] and "تحدّثت " + g["when"]) if x)) for g in best]


def shop_front(kind):
    """صفوف واجهة المتجر: [{id, title, style, games, sort, sel}]، والأول «hero» إلا في itch.io.
    صف تعذر جلبه يُترك وحده؛ وإن تعذرت كلها يُرفع الخطأ."""
    from concurrent.futures import ThreadPoolExecutor
    rows = SHOP_FRONT[kind]
    jobs = {r[0]: (lambda r=r: shop_list(kind, 1, "", r[4], r[5])[0]) for r in rows if r[0] not in ("pick", "free")}
    if kind == "itch":
        for slug, name in ITCH_MADE:
            jobs[slug] = lambda slug=slug, name=name: [dict(g, engine=name) for g in itch_list(1, "", "", (slug,))[0]]
    if kind == "f95":
        jobs["new2"] = lambda: shop_list(kind, 2, "", "date", {})[0]
    got, err = {}, None
    with ThreadPoolExecutor(len(jobs)) as ex:
        fut = {k: ex.submit(f) for k, f in jobs.items()}
        for k, f in fut.items():
            try:
                got[k] = f.result()
            except Exception as e:  # noqa — صف واحد لا يمنع البقية
                err = e
    if err is not None and not any(got.values()):
        raise err
    if kind == "itch":
        ok = lambda g: g["image"] and not SHOP_ADULT_RX.search(g["title"] + " " + g.get("short", ""))  # noqa: E731
        made = shop_turns([[g for g in got.get(s) or [] if ok(g) and g["works"]] for s, _n in ITCH_MADE])
        got["pick"] = [g for g in made if g.get("short")][:3]
        used = {g["key"] for g in got["pick"]}
        got["free"] = [g for g in made if not g["price"] and g["key"] not in used]
        got["deals"] = [g for g in got.get("deals") or [] if ok(g) and g["price"]]
    else:
        got["deals"] = [g for g in got.get("deals") or [] if g.get("off")]
    hero = f95_hero((got.get("new") or []) + (got.pop("new2", None) or []) or got.get("top") or []) if kind == "f95" else []
    if kind in ("steam", "gog"):
        pool = shop_turns([got["deals"] + (got.get("top") or [])])
        cand = pool[:SHOP_HERO_N * 2]
        if kind == "steam":
            show = {g["key"]: g for r in rows for g in (got.get(r[0]) or [])[:r[3] + SHOP_HERO_N]}
            show.update((g["key"], g) for g in cand)
            try:
                steam_art(list(show.values()))
            except Exception:  # noqa — بلا الصور الكبيرة تبقى صورة القائمة
                pass
            for r in rows:  # اللعبة نفسها في صفين: نسختان من القائمة، والصور جُلبت لواحدة
                got[r[0]] = [dict(g, **{k: show[g["key"]][k] for k in ("hero", "tall", "image", "short") if k in show[g["key"]]})
                             if g["key"] in show else g for g in got.get(r[0]) or []]
            cand = [show[g["key"]] for g in cand]
        hero = ([g for g in cand if g.get("hero")] or cand)[:SHOP_HERO_N]
    used = {g["key"] for g in hero}
    out = [{"id": "hero", "title": "", "style": "hero", "games": hero, "sort": "", "sel": {}}] if hero else []
    for rid, title, style, n, sort, sel in rows:
        games = [g for g in got.get(rid) or [] if rid != "deals" or g["key"] not in used][:n]
        if games:
            out.append({"id": rid, "title": title, "style": style, "games": games, "sort": sort, "sel": sel})
    if not out:
        raise RuntimeError("لم يعرض المتجر أي لعبة")
    return out


