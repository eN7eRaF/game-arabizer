# @arabizer-part indent=0
# ---------------- حقائق اللعبة المثبتة: إضافاتها (DLC) وما يملكه اللاعب منها ----------------
# الحالة (مملوكة، مثبتة) من ملفات Steam على الجهاز كل مرة، فهي تتغير بضغطة. وقائمة المتجر وأسعارها من الإنترنت وتُحفظ.
# البطاقة نفسها في ui/main_game_addons.py.
STEAM_DLC_AGE = 12 * 3600
DLC_EXTRA = (("music", r"\bsound\s?tracks?\b|\bost\b"),  # ملفات بجانب اللعبة لا تغيّرها. Steam يصف كتاب الرسومات «محتوى إضافي»
             ("art", r"\bart\s?books?\b|\bart of\b|\bwallpapers?\b|\bcomic books?\b|\b(?:strategy|official|digital) guides?\b"))


def dlc_short_name(name, game):
    """اسم الإضافة بلا اسم لعبتها: «Echoes: Ashes» ← «Ashes»."""
    rest = name[len(game):] if game and name.startswith(game) else ""
    return (re.sub(r"^[\s:\-–—]+", "", rest) if rest[:1] and not rest[0].isalnum() else "") or name


def dlc_kind(name, steam_type=4):
    """"play" محتوى لعب، أو "music" أو "art": ملفات مرافقة لا تغيّر اللعبة."""
    if steam_type == 11:
        return "music"
    return next((k for k, rx in DLC_EXTRA if re.search(rx, name, re.I)), "play")


def steam_dlc_fetch(appid, more=()):
    """إضافات اللعبة في متجر Steam بأسعار السعودية: {t, items: [{id, name, kind, price, was, off, free, shown}]}.
    more: أرقام إضافات يعرفها الجهاز وقد لا تذكرها صفحة اللعبة. shown: للإضافة صفحة ظاهرة في المتجر."""
    d = _sreq("https://store.steampowered.com/api/appdetails?appids=%s&filters=basic&l=english" % appid)
    page = (d or {}).get(str(appid)) or {}
    if not page.get("success"):
        raise RuntimeError("لا صفحة للعبة %s في Steam" % appid)
    info = page.get("data") or {}
    ids, items = list(dict.fromkeys([int(x) for x in info.get("dlc") or []] + [int(x) for x in more])), []
    for i in range(0, len(ids), 100):
        q = {"ids": [{"appid": a} for a in ids[i:i + 100]], "context": {"language": "english", "country_code": "SA"},
             "data_request": {"include_basic_info": False}}
        d = _sreq("https://api.steampowered.com/IStoreBrowseService/GetItems/v1/?input_json=" +
                  urllib.parse.quote(json.dumps(q, separators=(",", ":"))))
        for x in ((d or {}).get("response") or {}).get("store_items") or []:
            if x.get("success") != 1 or not x.get("name"):
                continue
            buy = x.get("best_purchase_option") or {}
            price, was = (re.sub(r"\bSR$", "SAR", buy.get(k) or "") for k in ("formatted_final_price", "formatted_original_price"))
            name = dlc_short_name(x["name"], info.get("name") or "")
            items.append({"id": str(x["appid"]), "name": name, "kind": dlc_kind(name, x.get("type")), "price": price,
                          "was": was, "off": int(buy.get("discount_pct") or 0), "free": bool(x.get("is_free")),
                          "shown": bool(x.get("visible"))})
    if ids and not items:
        raise RuntimeError("لم يذكر Steam إضافات اللعبة %s" % appid)
    return {"t": time.time(), "items": items}


def _steam_dlc_file(appid):
    return os.path.join(CACHE_DIR, "dlc", "steam_%s.json" % appid)


def steam_dlc_saved(appid):
    """آخر قائمة من المتجر، أو None."""
    try:
        with open(_steam_dlc_file(appid), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def steam_dlc_save(appid, store):
    p = _steam_dlc_file(appid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False)
    os.replace(p + ".part", p)


def steam_dlc_old(store):
    """الأسعار تتغير: القائمة تُجلب من جديد بعد STEAM_DLC_AGE."""
    return not store or not 0 <= time.time() - store["t"] < STEAM_DLC_AGE


def game_dlc_facts(path, entry):
    """ما يعرفه الجهاز عن إضافات لعبة Steam، أو None إن لم تكن من Steam.
    {id، by: من يثبّت الإضافات ("win" البرنامج عبر Steam المخفي، "app" تطبيق Steam، None لا أحد هنا)،
     owned: أرقام ما يملكه الحساب أو None إن لم يُعرف، local: [{id, name, down, disk, on}]}"""
    e = entry or {}
    appid, by, local = str(e.get("appid") or ""), steam_verify_kind(e, path), []
    if not appid or not (by or e.get("steamcmd")):
        return None
    if by == "app":
        appid = str(steam_info(path)[0])
        owned = set().union(*(steam_owned_apps(os.path.join(r, "appcache", "packageinfo.vdf")) for r in steam_roots()))
        st, here = {}, {}
        try:
            with open(steam_app_manifest(path, appid) or "", encoding="utf-8", errors="replace") as f:
                st = vdf_load(f.read()).get("AppState") or {}
        except OSError:
            pass
        for x in (st.get("InstalledDepots") or {}).values():
            if isinstance(x, dict) and str(x.get("dlcappid") or "").isdigit():
                here[x["dlcappid"]] = here.get(x["dlcappid"], 0) + int(x.get("size") or 0)
        off = [x for x in str((st.get("UserConfig") or {}).get("DisabledDLC") or "").split(",") if x.isdigit() and x not in here]
        local = [{"id": k, "name": "", "down": 0, "disk": n, "on": True} for k, n in here.items()] + \
                [{"id": k, "name": "", "down": 0, "disk": 0, "on": False} for k in off]
    else:
        owned = steam_owned_apps()
        if by == "win":
            local = (steam_dlc_state(appid) or {}).get("dlc") or []
    if int(appid) not in owned:  # تراخيص حساب آخر، أو لم تُقرأ: لا نقول «لا تملكها»
        owned = None
    return {"id": appid, "by": by, "owned": owned, "local": local}


def steam_dlc_card(facts, store):
    """محتوى البطاقة: {mine: عدد ما يملكه أو None، all: عدد الكل أو None بلا قائمة المتجر، by، rows}، أو None إن لم يكن فيها شيء.
    الصف: {id, name, kind, own, on, down, disk, price, was, off, free, url}. own أو on = None: غير معروف."""
    local, owned = {x["id"]: x for x in facts["local"]}, facts["owned"]
    items = {x["id"]: x for x in (store or {}).get("items") or []}
    rows = []
    for k in list(items) + [k for k in local if k not in items]:
        s, x = items.get(k) or {}, local.get(k) or {}
        own = True if x else None if owned is None else int(k) in owned
        name = s.get("name") or x.get("name")
        if not name or not (own or s.get("shown")):  # مخفية في المتجر ولا يملكها: لا تُشترى ولا تُثبَّت
            continue
        rows.append({"id": k, "name": name, "kind": s.get("kind") or dlc_kind(name), "own": own, "on": x.get("on"),
                     "down": x.get("down") or 0, "disk": x.get("disk") or 0, "price": s.get("price") or "",
                     "was": s.get("was") or "", "off": s.get("off") or 0, "free": bool(s.get("free")),
                     "url": "https://store.steampowered.com/app/%s/" % k})
    if not rows:
        return None
    return {"mine": None if owned is None else sum(x["own"] is True for x in rows), "all": len(rows) if items else None,
            "by": facts["by"], "rows": rows}
