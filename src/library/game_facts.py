# @arabizer-part indent=0
# ---------------- حقائق اللعبة المثبتة: إضافاتها (DLC) وما يملكه اللاعب منها ----------------
# الحالة (مملوكة، مثبتة) من ملفات Steam على الجهاز كل مرة، فهي تتغير بضغطة. وقائمة المتجر وأسعارها من الإنترنت وتُحفظ.
# البطاقة نفسها في ui/main_game_addons.py.
DLC_AGE = 12 * 3600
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


def _sar(text):
    """سعر المتجر كما نعرضه: «22.49 SAR»."""
    m = re.search(r"\d[\d.,]*", text or "")
    return m.group() + " SAR" if m else ""


def gog_dlc_store(pid):
    """إضافات اللعبة في متجر GOG: قائمتها من صفحة اللعبة، وأسعارها بالريال من كتالوج المتجر (يبحث بالاسم وحده)."""
    d = json.loads(_http_text("https://api.gog.com/products/%s?expand=expanded_dlcs" % pid, timeout=25))
    dlcs, game = [x for x in d.get("expanded_dlcs") or [] if x.get("title")], d.get("title") or ""
    shown = {str(x["id"]): x for x in dlcs if not x.get("is_secret") and (x.get("links") or {}).get("product_card")}
    got = {}

    def ask(text):
        q = gog_catalog(query="like:" + text, productType="in:dlc,extras,pack,game", countryCode="SA", currencyCode="SAR")
        got.update({str(x.get("id")): x for x in q.get("products") or [] if str(x.get("id")) in shown})
    if shown:
        common = os.path.commonprefix([x["title"] for x in shown.values()] + [game])
        ask(re.sub(r"[\s:\-–—]+$", "", common) if len(common) > 4 else game)
        for k in [k for k in shown if k not in got][:10]:  # اسمها لا يبدأ باسم اللعبة
            ask(shown[k]["title"])
    items = []
    for x in dlcs:
        k, name = str(x["id"]), dlc_short_name(x["title"], game)
        pr = (got.get(k) or {}).get("price") or {}
        price, off = _sar(pr.get("final")), int(re.sub(r"\D", "", pr.get("discount") or "") or 0)
        cost = (pr.get("finalMoney") or {}).get("amount")
        free = cost is not None and not float(cost)  # بلا مبلغ: سعرها غير معروف، لا مجانية
        items.append({"id": k, "name": name, "kind": dlc_kind(name), "price": "" if free else price,
                      "was": _sar(pr.get("base")) if off else "", "off": off, "free": free, "shown": k in shown,
                      "url": (x.get("links") or {}).get("product_card") or ""})
    return items


def gog_parts(j):
    """ما للعبة وإضافاتها من ملفات في نسخة هذا الجهاز: {owned: أرقام ما يملكه الحساب، base: [ما ينزل، ما يشغل] للعبة وحدها،
    parts: {رقم الإضافة: [ما ينزل، ما يشغل]}، names}."""
    pid = str(j["id"])
    out, got = {"owned": sorted(gog_owned_ids()), "base": [0, 0], "parts": {}, "names": {}}, gog_pick_build(j)
    if got:
        meta = gog_json(got[1]["link"])
        names = {str(x.get("productId")): x.get("name") or "" for x in meta.get("products") or []}
        for d in gog_depots(meta, list(names) + [pid], j.get("lang") or "en"):
            k = str(d.get("productId"))
            to = out["base"] if k == pid else out["parts"].setdefault(k, [0, 0])
            to[0] += int(d.get("compressedSize") or d.get("size") or 0)
            to[1] += int(d.get("size") or 0)
        out["names"] = {k: dlc_short_name(n, names.get(pid)) for k, n in names.items()}
    return out


def gog_dlc_fetch(j):
    """إضافات لعبة GOG: {t, items، ومعها حقول gog_parts إن دخل اللاعب بحسابه، وإلا owned = None}."""
    out = {"t": time.time(), "items": gog_dlc_store(j["id"]), "owned": None}
    if store_account("gog"):
        out.update(gog_parts(j))
        known = {x["id"] for x in out["items"]}
        out["items"] += [{"id": k, "name": n, "kind": dlc_kind(n), "price": "", "was": "", "off": 0, "free": False, "shown": False,
                          "url": ""} for k, n in out.pop("names").items() if n and k in out["parts"] and k not in known]
    return out


def gog_install_info(g):
    """ما تعرضه نافذة التثبيت للعبة GOG (كما في steam_install_info)، أو None إن كان مثبّت GOG هو الطريق."""
    d = gog_parts({"id": g["id"], "works": g.get("works"), "lang": gog_lang()})
    if not d["base"][1]:
        return None
    mine = [k for k in d["parts"] if k in d["owned"] and d["names"].get(k)]
    return {"info": None, "base": tuple(d["base"]), "branches": [], "more": len([k for k in d["parts"] if k not in d["owned"]]),
            "dlc": [{"id": k, "name": d["names"][k], "down": d["parts"][k][0], "disk": d["parts"][k][1]} for k in mine]}


def gog_dlc_local(j, store):
    """إضافات لعبة GOG التي على الجهاز أو يملكها الحساب ولها ملفات: [{id, name, down, disk, on}]."""
    here = set((str(j.get("installed_ver") or "").partition("|")[2] if j.get("gog_files") else "").split(",")) - {""}
    for p in glob.glob(os.path.join(glob.escape(j["dest"]), "**", "goggame-*.info"), recursive=True) if not j.get("gog_files") else []:
        try:
            with open(p, encoding="utf-8-sig") as f:
                d = json.load(f)
            if str(d.get("rootGameId")) == str(j["id"]) != str(d.get("gameId")):
                here.add(str(d["gameId"]))
        except (OSError, ValueError, AttributeError, KeyError):
            continue
    parts, owned = (store or {}).get("parts") or {}, set((store or {}).get("owned") or [])
    return [{"id": k, "name": "", "down": (parts.get(k) or [0, 0])[0], "disk": (parts.get(k) or [0, 0])[1], "on": k in here,
             "can": k in parts} for k in sorted(here | (set(parts) & owned))]


def epic_dlc_fetch(j):
    """إضافات لعبة Epic التي يملكها الحساب. متجر Epic يمنع القراءة الآلية، فلا أسعار ولا ما لا يملكه."""
    d = epic_parts(str(j["id"]), (epic_ours().get(str(j["id"])) or {}).get("platform") or "Windows")
    return {"t": time.time(), "owned": list(d["names"]), "parts": d["parts"], "items": [_epic_item(j, k, n) for k, n in d["names"].items()]}


def _epic_item(j, k, name):
    name = dlc_short_name(name, j.get("title"))
    return {"id": k, "name": name, "kind": dlc_kind(name), "price": "", "was": "", "off": 0, "free": False, "shown": False, "url": ""}


def epic_install_info(g):
    """ما تعرضه نافذة التثبيت للعبة Epic (كما في steam_install_info)."""
    d = epic_parts(str(g["id"]), _epic_plat(g.get("works")))
    return {"info": None, "base": tuple(d["base"]), "branches": [], "more": 0, "dlc": [
        {"id": k, "name": dlc_short_name(d["names"][k], g.get("title")), "down": x[0], "disk": x[1]} for k, x in d["parts"].items()]}


def epic_dlc_local(j, store):
    """إضافات لعبة Epic كما في gog_dlc_local."""
    ours, parts = epic_ours(), dict((store or {}).get("parts") or {})
    for k, _t in _epic_dlc(str(j["id"]), (ours.get(str(j["id"])) or {}).get("platform") or "Windows"):
        parts.setdefault(k, [0, 0])
    return [{"id": k, "name": dlc_short_name((ours.get(k) or {}).get("title") or "", j.get("title")), "down": n[0],
             "disk": int((ours.get(k) or {}).get("install_size") or n[1]), "on": k in ours, "can": True} for k, n in sorted(parts.items())]


def files_dlc_local(j, store):
    return (epic_dlc_local if j["store"] == "epic" else gog_dlc_local)(j, store)


def dlc_job_for(path):
    """تنزيل لعبة يثبّت البرنامج إضافاتها بنفسه (GOG وEpic)، أو None."""
    return files_job_for(path, ("gog",)) or epic_job_for(path)


# ---------- القائمة المحفوظة ----------
def _dlc_file(store, gid):
    return os.path.join(CACHE_DIR, "dlc", "%s_%s.json" % (store, re.sub(r"\W", "", str(gid))))


def dlc_saved(store, gid):
    """آخر قائمة من المتجر، أو None."""
    try:
        with open(_dlc_file(store, gid), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def dlc_save(store, gid, data):
    p = _dlc_file(store, gid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".part", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(p + ".part", p)


def dlc_old(data):
    """الأسعار تتغير: القائمة تُجلب من جديد بعد DLC_AGE. وكذلك بعد فتح صفحة إضافة: قد يكون اللاعب اشتراها (t = 0)."""
    return not data or not 0 <= time.time() - data["t"] < DLC_AGE


def dlc_fetch(facts):
    if facts["store"] == "gog":
        return gog_dlc_fetch(facts["job"])
    if facts["store"] == "epic":
        return epic_dlc_fetch(facts["job"])
    return steam_dlc_fetch(facts["id"], [x["id"] for x in facts["local"]])


def game_dlc_facts(path, entry):
    """ما يعرفه الجهاز عن إضافات اللعبة، أو None إن لم يعرف متجرها.
    {store، id، by: من يثبّت الإضافات ("win" البرنامج عبر Steam المخفي، "app" تطبيق Steam، "files" البرنامج نفسه، None لا أحد هنا)،
     owned: أرقام ما يملكه الحساب أو None إن لم يُعرف، local: [{id, name, down, disk, on}]، job: تنزيلها في GOG أو Epic}"""
    e, j = entry or {}, dlc_job_for(path)
    if j:
        return {"store": j["store"], "id": str(j["id"]), "by": "files" if store_account(j["store"]) else None, "owned": None, "local": [],
                "job": j, "busy": j.get("status") != "done"}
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
    return {"store": "steam", "id": appid, "by": by, "owned": owned, "local": local}


def dlc_card(facts, store):
    """محتوى البطاقة: {mine: عدد ما يملكه أو None، all: عدد الكل أو None بلا قائمة المتجر، store، by، busy، rows}، أو None إن لم
    يكن فيها شيء. الصف: {id, name, kind, own, on, can: يثبّتها البرنامج ويزيلها, down, disk, price, was, off, free, url}.
    own أو on = None: غير معروف."""
    local, owned = facts["local"], facts["owned"]
    if facts.get("job"):
        local = files_dlc_local(facts["job"], store)
        owned = None if (store or {}).get("owned") is None else set(store["owned"])
    local = {x["id"]: x for x in local}
    items = {x["id"]: x for x in (store or {}).get("items") or []}
    rows = []
    for k in list(items) + [k for k in local if k not in items]:
        s, x = items.get(k) or {}, local.get(k) or {}
        own = True if x else None if owned is None else (k if facts.get("job") else int(k)) in owned
        name = s.get("name") or x.get("name")
        if not name or not (own or s.get("shown")):  # مخفية في المتجر ولا يملكها: لا تُشترى ولا تُثبَّت
            continue
        rows.append({"id": k, "name": name, "kind": s.get("kind") or dlc_kind(name), "own": own, "on": x.get("on"),
                     "can": facts["by"] in ("win", "files") and bool(x.get("can", x.get("disk"))) and not facts.get("busy"),
                     "down": x.get("down") or 0, "disk": x.get("disk") or 0, "price": s.get("price") or "",
                     "was": s.get("was") or "", "off": s.get("off") or 0, "free": bool(s.get("free")),
                     "url": s.get("url") or "https://store.steampowered.com/app/%s/" % k})
    if not rows:
        return None
    return {"mine": None if owned is None else sum(x["own"] is True for x in rows), "all": len(rows) if items else None,
            "store": facts["store"], "by": facts["by"], "busy": bool(facts.get("busy")), "rows": rows}
