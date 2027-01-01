# @arabizer-part indent=0
# ---------------- SteamGridDB: أغلفة وأيقونات لكل الألعاب ----------------
SGDB_API = "https://www.steamgriddb.com/api/v2"
SGDB_KEY_URL = "https://www.steamgriddb.com/profile/preferences/api"
SGDB_KINDS = {  # النوع -> (المسار، أبعاد مفضلة)
    "grids": ("grids", "600x900,342x482,660x930"),
    "icons": ("icons", ""),
    "heroes": ("heroes", ""),
    "logos": ("logos", ""),
}


def _sgdb(path, key, timeout=20):
    r = _http(SGDB_API + path, None, {"Authorization": "Bearer " + key.strip()}, timeout=timeout)
    if isinstance(r, dict) and r.get("success") is False:
        raise RuntimeError("; ".join(r.get("errors") or ["SteamGridDB error"]))
    return r.get("data") if isinstance(r, dict) else r


def sgdb_search(name, key):
    """بحث عن لعبة بالاسم. يعيد [{id, name, year}]."""
    data = _sgdb("/search/autocomplete/" + urllib.parse.quote(name.strip()), key) or []
    out = []
    for g in data:
        y = ""
        if g.get("release_date"):
            try:
                y = time.strftime("%Y", time.gmtime(int(g["release_date"])))
            except Exception:  # noqa
                pass
        out.append({"id": g.get("id"), "name": g.get("name", ""), "year": y})
    return out


def sgdb_name_match(a, b):
    """هل الاسمان للعبة نفسها؟ (مطابقة صارمة: لا نقبل «قريب من الاسم»)"""
    def clean(t):
        t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", t or "")  # [18+] و(Demo) وما شابه
        return _norm_name(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", t.strip()))
    x, y = clean(a), clean(b)
    if not x or not y:
        return False
    if x == y:
        return True
    short, long_ = sorted((x, y), key=len)
    # فرق بسيط فقط (مثل The أو علامة ترقيم أو كلمة Demo) وليس اسماً مختلفاً
    return len(short) >= 6 and long_.startswith(short) and len(long_) - len(short) <= 4


def sgdb_find(entry, key):
    """رقم اللعبة في SteamGridDB: من رقم Steam، وإلا بالاسم بمطابقة صارمة. None إن لم نتأكد."""
    if entry.get("appid"):
        try:
            gid = sgdb_game_by_steam(entry["appid"], key)
            if gid:
                return gid
        except Exception:  # noqa
            pass
    if entry.get("name"):
        for g in sgdb_search(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", entry["name"]), key)[:8]:
            if sgdb_name_match(g["name"], entry["name"]):
                return g["id"]
    return None


def sgdb_game_by_steam(appid, key):
    d = _sgdb("/games/steam/%s" % appid, key)
    return d.get("id") if isinstance(d, dict) else None


def sgdb_images(game_id, key, kind="grids"):
    """صور اللعبة: [{url, thumb, width, height, style}] (الأفضل تقييماً أولاً)."""
    path, dims = SGDB_KINDS.get(kind, SGDB_KINDS["grids"])
    q = "?dimensions=" + dims if dims else ""
    data = _sgdb("/%s/game/%s%s" % (path, game_id, q), key) or []
    if not data and dims:  # لا توجد بالأبعاد المفضلة: نأخذ أي أبعاد
        data = _sgdb("/%s/game/%s" % (path, game_id), key) or []
    return [{"url": d.get("url"), "thumb": d.get("thumb") or d.get("url"), "width": d.get("width"),
             "height": d.get("height"), "style": d.get("style", ""), "score": d.get("score", 0)}
            for d in data if d.get("url")]


def sgdb_auto_cover(entry, key, out):
    """يختار غلافاً طولياً تلقائياً من SteamGridDB. يعيد المسار أو None."""
    gid = entry.get("sgdb_id") if entry.get("sgdb_ok") else None
    if not gid:
        gid = sgdb_find(entry, key)  # لا نأخذ أول نتيجة إن لم يطابق الاسم: صور لعبة أخرى أسوأ من لا شيء
    if not gid:
        return None
    lib_set(entry.get("path", ""), sgdb_id=gid, sgdb_ok=True)
    imgs = sgdb_images(gid, key, "grids")
    if not imgs:
        return None
    download(imgs[0]["url"], out, timeout=30, curl_timeout=60)
    return out if os.path.getsize(out) > 1000 else None


def auto_cover_path(root):
    import hashlib
    return os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".jpg")


def _sgdb_key():
    try:
        return (load_cfg().get("sgdb_key") or "").strip()
    except Exception:  # noqa
        return ""


def find_cover(entry, allow_net=True):
    """يعيد مسار صورة غلاف للعبة (مخصص ← Steam المحلي ← Steam CDN ← صور اللعبة ← بحث المتجر)."""
    import hashlib
    import shutil
    import glob
    if entry.get("cover") and os.path.isfile(entry["cover"]):
        return entry["cover"]
    root = entry.get("path", "")
    out = os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + ".jpg")
    if os.path.isfile(out) and os.path.getsize(out) > 1000:
        return out
    if entry.get("page_url") and allow_net:  # رابط صفحة أضافه المستخدم: صوره وحدها (لا SteamGridDB ولا بحث بالاسم)
        return media_image(entry, "cover", out)
    appid = entry.get("appid") or steam_info(root)[0]
    if appid:
        for sr in steam_roots():
            lc = os.path.join(sr, "appcache", "librarycache")
            for c in [os.path.join(lc, "%s_library_600x900.jpg" % appid)] + \
                    glob.glob(os.path.join(lc, str(appid), "**", "*600x900*.jpg"), recursive=True):
                if os.path.isfile(c):
                    os.makedirs(COVER_DIR, exist_ok=True)
                    shutil.copyfile(c, out)
                    return out
        if allow_net and _sgdb_key():
            try:
                if sgdb_auto_cover(entry, _sgdb_key(), out):
                    return out
            except Exception:  # noqa
                pass
        if allow_net:
            for u in STEAM_CDN:
                try:
                    download(u % appid, out, timeout=15, curl_timeout=40)
                    if os.path.getsize(out) > 1000:
                        return out
                except Exception:  # noqa
                    pass
    if allow_net and _sgdb_key() and not appid:
        try:
            if sgdb_auto_cover(entry, _sgdb_key(), out):
                return out
        except Exception:  # noqa
            pass
    if allow_net and not appid:  # غلاف من منصة اللعبة (itch.io / GOG / بحث بالاسم)
        r = media_image(entry, "cover", out)
        if r:
            return r
    art = game_art(root)
    if art:
        return art
    if allow_net and entry.get("name"):
        try:
            q = urllib.parse.quote(entry["name"])
            r = _http("https://store.steampowered.com/api/storesearch/?term=%s&l=english&cc=US" % q, timeout=15)
            want = _norm_name(entry["name"])
            for item in (r.get("items") or [])[:8]:
                got = _norm_name(item.get("name"))
                if got and (got == want or (len(want) > 4 and (got.startswith(want) or want.startswith(got))
                                            and min(len(got), len(want)) / max(len(got), len(want)) > 0.6)):
                    for u in STEAM_CDN:
                        try:
                            download(u % item["id"], out, timeout=15, curl_timeout=40)
                            if os.path.getsize(out) > 1000:
                                lib_set(root, store_id=str(item["id"]))
                                return out
                        except Exception:  # noqa
                            pass
                    break
        except Exception:  # noqa
            pass
    return None


STEAM_HERO_CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/library_hero.jpg",
                  "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/library_hero.jpg"]


def hero_path(root):
    import hashlib
    return os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + "_hero2.jpg")


def find_hero(entry, allow_net=True):
    """الصورة العريضة للعبة (أعلى صفحة اللعبة): مختارة ← Steam المحلي ← Steam CDN ← SteamGridDB. أو None."""
    import glob
    import shutil
    if entry.get("hero") and os.path.isfile(entry["hero"]):
        return entry["hero"]
    root = entry.get("path", "")
    out = hero_path(root)
    if os.path.isfile(out) and os.path.getsize(out) > 1000:
        return out
    if entry.get("page_url") and allow_net:  # رابط صفحة أضافه المستخدم: صوره وحدها (لا SteamGridDB ولا بحث بالاسم)
        return media_image(entry, "hero", out)
    appid = entry.get("appid") or entry.get("store_id") or steam_info(root)[0]
    if appid:
        for sr in steam_roots():
            lc = os.path.join(sr, "appcache", "librarycache")
            for c in [os.path.join(lc, "%s_library_hero.jpg" % appid)] + \
                    [os.path.join(lc, str(appid), "library_hero.jpg")] + \
                    [g for g in glob.glob(os.path.join(lc, str(appid), "**", "library_hero*.jpg"), recursive=True)
                     if "blur" not in os.path.basename(g).lower()]:
                if os.path.isfile(c):
                    os.makedirs(COVER_DIR, exist_ok=True)
                    shutil.copyfile(c, out)
                    return out
    if not allow_net:
        return None
    if appid:
        for u in STEAM_HERO_CDN:
            try:
                download(u % appid, out, timeout=15, curl_timeout=40)
                if os.path.getsize(out) > 5000:
                    return out
            except Exception:  # noqa
                pass
    if not appid:  # ألعاب itch.io وGOG وغيرها: صورة من صفحة اللعبة في منصتها
        r = media_image(entry, "hero", out)
        if r:
            return r
    key = _sgdb_key()
    if key:
        try:
            gid = (entry.get("sgdb_id") if entry.get("sgdb_ok") else None) or sgdb_find(entry, key)
            if gid:
                imgs = sgdb_images(gid, key, "heroes")
                if imgs:
                    download(imgs[0]["url"], out, timeout=30, curl_timeout=60)
                    if os.path.getsize(out) > 5000:
                        return out
        except Exception:  # noqa
            pass
    try:
        if os.path.exists(out) and os.path.getsize(out) <= 5000:
            os.remove(out)
    except OSError:
        pass
    return None


STEAM_WIDE_CDN = ["https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/header.jpg",
                  "https://cdn.cloudflare.steamstatic.com/steam/apps/%s/header.jpg"]


def _art_path(root, suffix):
    import hashlib
    return os.path.join(COVER_DIR, hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12] + suffix)


def find_wide(entry, allow_net=True):
    """صورة عريضة لبطاقة المكتبة: مختارة ← رأس Steam (محلي ثم الإنترنت) ← الصورة العريضة ← الغلاف."""
    import glob
    import shutil
    if entry.get("wide") and os.path.isfile(entry["wide"]):
        return entry["wide"]
    root = entry.get("path", "")
    out = _art_path(root, "_wide.jpg")
    if os.path.isfile(out) and os.path.getsize(out) > 1000:
        return out
    if entry.get("page_url") and allow_net:  # رابط صفحة أضافه المستخدم: صوره وحدها (لا SteamGridDB ولا بحث بالاسم)
        return media_image(entry, "wide", out)
    appid = entry.get("appid") or entry.get("store_id") or steam_info(root)[0]
    if appid:
        for sr in steam_roots():
            lc = os.path.join(sr, "appcache", "librarycache")
            for c in [os.path.join(lc, "%s_header.jpg" % appid)] + \
                    glob.glob(os.path.join(lc, str(appid), "**", "header*.jpg"), recursive=True):
                if os.path.isfile(c):
                    os.makedirs(COVER_DIR, exist_ok=True)
                    shutil.copyfile(c, out)
                    return out
        if allow_net:
            for u in STEAM_WIDE_CDN:
                try:
                    download(u % appid, out, timeout=15, curl_timeout=40)
                    if os.path.getsize(out) > 3000:
                        return out
                except Exception:  # noqa
                    pass
            try:
                if os.path.exists(out) and os.path.getsize(out) <= 3000:
                    os.remove(out)
            except OSError:
                pass
    if allow_net and not appid:
        r = media_image(entry, "wide", out)
        if r:
            return r
    h = find_hero(entry, allow_net=False)
    return h or find_cover(entry, allow_net=False)


BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _http_page(url, timeout=25, referer=None):
    """جلب صفحة ويب كما يطلبها المتصفح (بعض المواقع ترفض الطلبات الآلية)، مع curl كبديل."""
    hdrs = {"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9"}
    if referer:
        hdrs["Referer"] = referer
    if "f95zone.to" in url and _f95_cookie():
        hdrs["Cookie"] = _f95_cookie()
    try:
        req = urllib.request.Request(url, headers=hdrs)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                import gzip
                raw = gzip.decompress(raw)
            return raw
    except Exception as e:  # noqa
        args = ["--compressed"]
        for k, v in hdrs.items():
            args += ["-H", "%s: %s" % (k, v)]
        try:
            return _curl(args + [url], timeout + 10)
        except Exception:  # noqa
            raise e


def _http_text(url, timeout=20):
    try:
        return _http_raw(url, timeout=timeout).decode("utf-8", "replace")
    except Exception:  # noqa
        return _http_page(url, timeout=timeout).decode("utf-8", "replace")


def _strip_html(s, limit=700):
    import html
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s).strip()
    if len(s) > limit:
        s = s[:limit].rsplit(" ", 1)[0] + "…"
    return s


def itch_receipt(root):
    """بيانات اللعبة من تطبيق itch (‎.itch/receipt.json.gz‎) في مجلدها أو ما فوقه."""
    import gzip
    p = os.path.abspath(root)
    for _ in range(4):
        r = os.path.join(p, ".itch", "receipt.json.gz")
        if os.path.isfile(r):
            try:
                with gzip.open(r, "rt", encoding="utf-8") as f:
                    return (json.load(f) or {}).get("game") or None
            except Exception:  # noqa
                return None
        np_ = os.path.dirname(p)
        if np_ == p:
            break
        p = np_
    return None


def gog_id(root):
    """رقم لعبة GOG من ملف goggame-*.info في مجلدها."""
    import glob
    for pat in ("goggame-*.info", os.path.join("*", "goggame-*.info"), os.path.join("Contents", "Resources", "goggame-*.info")):
        for fp in glob.glob(os.path.join(root, pat)):
            try:
                d = json.load(open(fp, encoding="utf-8"))
                return str(d.get("gameId") or d.get("rootGameId") or "")
            except Exception:  # noqa
                m = re.search(r"goggame-(\d+)", fp)
                if m:
                    return m.group(1)
    return None


def _yt_id(u):
    m = re.search(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/)([\w-]{6,})", u or "")
    return m.group(1) if m else None


def _itch_page(url):
    """صور ومقاطع ومعلومات صفحة لعبة على itch.io."""
    import html
    page = _http_text(url, timeout=25)
    shots = []
    sl = re.search(r'(?is)<div[^>]*class="[^"]*screenshot_list[^"]*"[^>]*>(.*?)</div>', page)
    if sl:
        for m in re.finditer(r'(?is)<a[^>]*href="([^"]+)"[^>]*>\s*<img[^>]*?(?:data-src|src)="([^"]+)"', sl.group(1)):
            shots.append({"full": html.unescape(m.group(1)), "thumb": html.unescape(m.group(2))})
    movies = []
    for m in re.finditer(r'(?is)<iframe[^>]*src="([^"]+)"', page):
        vid = _yt_id(html.unescape(m.group(1)))
        if vid:
            movies.append({"url": "https://www.youtube.com/watch?v=" + vid, "external": True,
                           "thumb": "https://img.youtube.com/vi/%s/hqdefault.jpg" % vid, "name": "YouTube"})
    rows = {}
    for m in re.finditer(r'(?is)<tr>\s*<td>([^<]+)</td>\s*<td>(.*?)</td>\s*</tr>', page):
        when = re.search(r'(?is)<abbr[^>]*title="(\d{1,2} \w+ \d{4})[^"]*"', m.group(2))  # «11 days ago» تصير غلطاً غداً
        rows[m.group(1).strip().lower()] = when.group(1) if when else _strip_html(m.group(2), 160)
    desc = re.search(r'(?is)<div class="formatted_description[^"]*"[^>]*>(.*?)</div>\s*(?:<div class="more_information|<div class="game_info)', page)
    og = re.search(r'(?i)<meta[^>]*property="og:image"[^>]*content="([^"]+)"', page)
    return {"shots": shots[:20], "movies": movies[:3], "rows": rows,
            "desc": _strip_html(desc.group(1)) if desc else "", "og": html.unescape(og.group(1)) if og else ""}


def _itch_search(name):
    """يبحث في itch.io عن لعبة بالاسم ويعيد رابطها إن تطابق الاسم."""
    import html
    q = urllib.parse.quote(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", name))
    page = _http_text("https://itch.io/search?q=%s" % q, timeout=20)
    want = _norm_name(name)
    for m in re.finditer(r'(?is)<a[^>]*class="[^"]*title game_link[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page):
        got = _norm_name(_strip_html(m.group(2)))
        if got and (got == want or (len(want) > 5 and (got.startswith(want) or want.startswith(got)))):
            return html.unescape(m.group(1))
    return None


def _media_itch(game, url=None):
    url = url or (game or {}).get("url")
    if not url:
        return None
    try:
        pg = _itch_page(url)
    except Exception:  # noqa
        pg = {"shots": [], "movies": [], "rows": {}, "desc": "", "og": ""}
    g = game or {}
    rows = pg["rows"]
    user = g.get("user") or {}
    cover = g.get("cover_url") or g.get("still_cover_url") or pg["og"]
    return {"source": "itch.io", "page": url, "cover": cover, "wide": cover,
            "hero": (pg["shots"][0]["full"] if pg["shots"] else ""),
            "movies": pg["movies"], "shots": pg["shots"],
            "dev": user.get("display_name") or user.get("username") or rows.get("author", ""),
            "pub": "", "date": (g.get("published_at") or "")[:10] or rows.get("release date", "") or rows.get("published", ""),
            "genres": rows.get("genre", ""), "desc": g.get("short_text") or pg["desc"]}


def _media_gog(gid):
    d = _http("https://api.gog.com/products/%s?expand=description,screenshots,videos&locale=en-US" % gid, timeout=20)
    if not d or not d.get("id"):
        return None
    fix = lambda u: ("https:" + u) if (u or "").startswith("//") else (u or "")  # noqa
    im = d.get("images") or {}
    shots = []
    for s in d.get("screenshots") or []:
        t = s.get("formatter_template_url") or ""
        if t:
            shots.append({"thumb": fix(t.replace("{formatter}", "ggvgm")), "full": fix(t.replace("{formatter}", "ggvgl_2x"))})
    movies = []
    for v in d.get("videos") or []:
        vid = _yt_id(v.get("video_url"))
        if vid:
            movies.append({"url": "https://www.youtube.com/watch?v=" + vid, "external": True,
                           "thumb": fix(v.get("thumbnail_url")) or "https://img.youtube.com/vi/%s/hqdefault.jpg" % vid,
                           "name": "YouTube"})
    return {"source": "GOG", "page": fix((d.get("links") or {}).get("product_card")),
            "cover": fix(im.get("logo2x") or im.get("logo")), "wide": fix(im.get("logo2x") or im.get("logo")),
            "hero": fix(im.get("background")), "movies": movies[:3], "shots": shots[:20],
            "dev": "", "pub": "", "date": (d.get("release_date") or "")[:10], "genres": "",
            "desc": _strip_html((d.get("description") or {}).get("lead") or (d.get("description") or {}).get("full"))}


def _media_steam(appid):
    d = {}
    # بعض الألعاب (خصوصاً ألعاب الكبار) لا يعرض Steam بياناتها لمنطقتك: نعيد الطلب بمنطقة أخرى
    for cc in ("", "&cc=us", "&cc=de"):
        try:
            r = _http("https://store.steampowered.com/api/appdetails?appids=%s&l=arabic%s" % (appid, cc), timeout=20)
        except Exception:  # noqa
            continue
        d = ((r or {}).get(str(appid)) or {}).get("data") or {}
        if d:
            break
    if not d:
        return None
    movies = []
    for m in d.get("movies") or []:
        mp4, webm = m.get("mp4") or {}, m.get("webm") or {}
        url = (mp4.get("max") or mp4.get("480") or webm.get("max") or webm.get("480")
               or m.get("hls_h264") or m.get("dash_h264") or "")
        if url:
            movies.append({"thumb": m.get("thumbnail", ""), "url": url, "name": m.get("name", "")})
    shots = [{"thumb": x.get("path_thumbnail", ""), "full": x.get("path_full", "")}
             for x in d.get("screenshots") or [] if x.get("path_full")]
    cdn = "https://shared.cloudflare.steamstatic.com/store_item_assets/steam/apps/%s/" % appid
    return {"source": "Steam", "appid": str(appid), "page": "https://store.steampowered.com/app/%s" % appid,
            "title": d.get("name", ""), "cover": cdn + "library_600x900.jpg", "wide": cdn + "header.jpg",
            "hero": cdn + "library_hero.jpg",
            "movies": movies[:4], "shots": shots[:20],
            "dev": "، ".join(d.get("developers") or []), "pub": "، ".join(d.get("publishers") or []),
            "date": (d.get("release_date") or {}).get("date", ""),
            "genres": "، ".join(g.get("description", "") for g in (d.get("genres") or [])[:3]),
            "desc": _strip_html(d.get("short_description") or "")}


GENRES_AR = (("role", "تقمص أدوار"), ("rpg", "تقمص أدوار"), ("visual novel", "رواية مرئية"), ("adventure", "مغامرات"),
             ("action", "حركة"), ("strategy", "استراتيجية"), ("simulation", "محاكاة"), ("puzzle", "ألغاز"),
             ("platformer", "منصات"), ("shooter", "تصويب"), ("sport", "رياضة"), ("racing", "سباقات"),
             ("survival", "بقاء"), ("horror", "رعب"), ("interactive fiction", "قصة تفاعلية"), ("card", "بطاقات"))


def genre_ar(genres):
    """نوع اللعبة الأول بالعربية، أو "" إن لم يُعرف (لا نعرض وسوم المواقع الإنجليزية كما هي)."""
    for g in re.split(r"[،,]", genres or ""):
        g = g.strip()
        if has_arabic(g):
            return g
        ar = next((a for k, a in GENRES_AR if re.search(r"\b" + k, g.lower())), "")
        if ar:
            return ar
    return ""


def genres_ar(genres):
    """كل أنواع اللعبة بالعربية؛ ما لا نعرف ترجمته يبقى كما هو."""
    out = []
    for g in re.split(r"[،,]", genres or ""):
        g = genre_ar(g) or g.strip()
        if g and g not in out:
            out.append(g)
    return "، ".join(out)


MONTHS_AR = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


def date_ar(s, seen=None):
    """تاريخ الإصدار بشكل واحد («17 ديسمبر 2026») من كل المتاجر. seen: متى جُلب، لتاريخ نسبي مثل «11 days ago»."""
    s = (s or "").strip()
    en = "jan feb mar apr may jun jul aug sep oct nov dec".split()
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", s)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        return "%d %s %d" % (d, MONTHS_AR[mo - 1], y) if 1 <= mo <= 12 else s
    m = re.match(r"(\d{1,2}) ([A-Za-z]{3})[a-z]*\.?,? (\d{4})", s) or re.match(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", s)
    if m:
        d, mo = (m.group(1), m.group(2)) if m.group(1).isdigit() else (m.group(2), m.group(1))
        return "%d %s %s" % (int(d), MONTHS_AR[en.index(mo.lower())], m.group(3)) if mo.lower() in en else s
    m = re.match(r"(\d+|an?) (minute|hour|day|week|month|year)s? ago$", s, re.I)
    if m:
        if not seen:
            return ""
        n, days = 1 if m.group(1)[0] in "aA" else int(m.group(1)), {"day": 1, "week": 7, "month": 30.4, "year": 365.25}
        unit = m.group(2).lower()
        t = time.localtime(seen - n * days.get(unit, 0) * 86400)
        if unit == "year":
            return str(t.tm_year)
        return ("%s %d" % (MONTHS_AR[t.tm_mon - 1], t.tm_year)) if unit == "month" else \
            "%d %s %d" % (t.tm_mday, MONTHS_AR[t.tm_mon - 1], t.tm_year)
    return re.sub(r"[,،] (?=\d{4}$)", " ", s)


def _page_imgs(page, url):
    """صور المحتوى في الصفحة (<img>) دون الشعار والأيقونات وصور «ألعاب مشابهة» والإعلانات:
    تُتجاهل أي صورة داخل رابط إلى صفحة أخرى، وما بعد أقسام المقترحات والتعليقات."""
    import html
    body = re.sub(r"(?is)<(script|style|noscript|header|nav|footer|aside)\b.*?</\1>", " ", page)
    cut = re.search(r"(?is)>\s*(?:More Like This|Related (?:Games|Posts)|You May Also Like|Similar Games|"
                    r"Leave a (?:Reply|Comment)|Comments?)\s*<|class=[\"'][^\"']*(?:related|comments?-area|"
                    r"yarpp|jp-relatedposts|similar)", body)
    if cut:
        body = body[:cut.start()]
    linked = []
    for a in re.finditer(r"(?is)<a\b([^>]*)>(.*?)</a>", body):
        h = re.search(r"(?i)href=[\"']([^\"']+)", a.group(1))
        if not (h and re.search(r"(?i)\.(?:png|jpe?g|webp)(?:\?|$)", h.group(1))):
            linked.append((a.start(), a.end()))
    out = []
    for m in re.finditer(r"(?is)<img\b[^>]*>", body):
        if any(a <= m.start() < b for a, b in linked):
            continue
        tag = m.group(0)
        src = ""
        ss = re.search(r"(?i)\b(?:data-lazy-srcset|data-srcset|srcset)=[\"']([^\"']+)", tag)
        if ss:
            best = 0
            for part in ss.group(1).split(","):
                bits = part.strip().split()
                w = int(re.sub(r"\D", "", bits[1]) or 0) if len(bits) > 1 else 0
                if bits and w >= best:
                    best, src = w, bits[0]
        if not src:
            for attr in ("data-lazy-src", "data-src", "data-original", "src"):
                g = re.search(r"(?i)\b%s=[\"']([^\"']+)" % attr, tag)
                if g and not g.group(1).startswith("data:"):
                    src = g.group(1)
                    break
        if not src:
            continue
        u = urllib.parse.urljoin(url, html.unescape(src))
        name = urllib.parse.urlparse(u).path.lower()
        if not re.search(r"\.(?:png|jpe?g|webp)$", name):
            continue
        if re.search(r"logo|favicon|icon|avatar|gravatar|emoji|badge|button|banner|sprite|spinner|loading|placeholder", name):
            continue
        dims = re.search(r"-(\d{2,4})x(\d{2,4})\.(?:png|jpe?g|webp)", name)
        if dims and max(int(dims.group(1)), int(dims.group(2))) < 400:
            continue
        w = re.search(r"(?i)\bwidth=[\"']?(\d+)", tag)
        if w and int(w.group(1)) < 200:
            continue
        if u not in out:
            out.append(u)
    return out


def _steam_find(name):
    """رقم اللعبة في Steam بالبحث عن اسمها (تطابق الاسم أو بدايته)، أو None."""
    q = urllib.parse.quote(name)
    r = _http("https://store.steampowered.com/api/storesearch/?term=%s&l=english&cc=US" % q, timeout=15)
    want = _norm_name(name)
    for item in (r.get("items") or [])[:8]:
        got = _norm_name(item.get("name"))
        if got and (got == want or (len(want) > 4 and (got.startswith(want) or want.startswith(got))
                                    and min(len(got), len(want)) / max(len(got), len(want)) > 0.6)):
            return str(item["id"])
    return None


def _media_generic(url):
    """أي موقع آخر: العنوان والصورة والوصف من وسوم المشاركة (Open Graph) وأكبر الصور في الصفحة."""
    import html
    try:
        page = _http_page(url, timeout=25).decode("utf-8", "replace")
    except Exception as ex:  # noqa
        if not re.search(r"\b(401|403|429|503)\b|Forbidden|Too Many", str(ex)):
            raise
        # مواقع تحجب البرامج (Cloudflare — متجر Kagura Games): نبحث في Steam باسم اللعبة من الرابط نفسه
        slug = re.sub(r"[-_]+", " ", urllib.parse.unquote(urllib.parse.urlparse(url).path.rstrip("/").split("/")[-1]))
        slug = re.sub(r"\.\w{2,5}$|\b(v?\d+(\.\d+)+)\b", "", slug).strip()
        appid = _steam_find(slug) if len(slug) > 3 else None
        if appid:
            return _media_steam(appid)
        host = urllib.parse.urlparse(url).netloc.replace("www.", "")
        raise RuntimeError("موقع %s يرفض طلبات البرامج (حماية من الروبوتات)، فلم أستطع قراءة الصفحة، ولم أجد اللعبة "
                           "في Steam باسمها. الصق رابطها في Steam أو itch.io أو F95zone بدلاً منه." % host)
    _save_last_page(page)

    def meta(*names):
        for n in names:
            m = re.search(r'(?is)<meta[^>]*(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']+)' % re.escape(n), page) or \
                re.search(r'(?is)<meta[^>]*content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']%s["\']' % re.escape(n), page)
            if m:
                return html.unescape(m.group(1)).strip()
        return ""
    img = urllib.parse.urljoin(url, meta("og:image", "twitter:image", "og:image:url")) if meta("og:image", "twitter:image", "og:image:url") else ""
    shots, seen = [], {img}
    for m in re.finditer(r'(?is)<a[^>]*href=["\']([^"\']+\.(?:png|jpe?g|webp))(?:\?[^"\']*)?["\']', page):
        u = urllib.parse.urljoin(url, html.unescape(m.group(1)))
        if u not in seen:
            seen.add(u)
            shots.append({"full": u, "thumb": u})
    for u in _page_imgs(page, url):
        if u not in seen:
            seen.add(u)
            shots.append({"full": u, "thumb": u})
    movies = []
    for m in re.finditer(r'(?is)(?:src|href)=["\']([^"\']*(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=)|youtu\.be/)[^"\']+)', page):
        vid = _yt_id(html.unescape(m.group(1)))
        if vid and all(vid not in x["url"] for x in movies):
            movies.append({"url": "https://www.youtube.com/watch?v=" + vid, "external": True,
                           "thumb": "https://img.youtube.com/vi/%s/hqdefault.jpg" % vid, "name": "YouTube"})
    title = meta("og:title", "twitter:title")
    if not title:
        t = re.search(r"(?is)<title>(.*?)</title>", page)
        title = _strip_html(t.group(1), 120) if t else ""
    host = urllib.parse.urlparse(url).netloc.replace("www.", "")
    return {"source": host, "page": url, "title": title, "cover": img, "wide": img,
            "hero": shots[0]["full"] if shots else img, "movies": movies[:3], "shots": shots[:20],
            "dev": meta("author"), "pub": "", "date": meta("article:published_time")[:10], "genres": "",
            "desc": _strip_html(meta("og:description", "description", "twitter:description"))}


F95 = "https://f95zone.to"


class F95LoginNeeded(RuntimeError):
    pass


def _f95_cookie():
    try:
        return (load_cfg().get("f95_cookie") or "").strip()
    except Exception:  # noqa
        return ""


def f95_login(user, pwd):
    """تسجيل الدخول إلى F95zone بحساب المستخدم. لا نحفظ كلمة المرور: نحفظ كوكي الجلسة فقط."""
    import http.cookiejar
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", BROWSER_UA), ("Accept-Language", "en-US,en;q=0.9")]
    page = op.open(F95 + "/login/", timeout=25).read().decode("utf-8", "replace")
    tok = re.search(r'name="_xfToken"\s+value="([^"]+)"', page) or re.search(r'data-csrf="([^"]+)"', page)
    form = {"login": user, "password": pwd, "remember": "1", "_xfRedirect": F95 + "/",
            "_xfToken": tok.group(1) if tok else ""}
    req = urllib.request.Request(F95 + "/login/login", data=urllib.parse.urlencode(form).encode("utf-8"),
                                 headers={"Referer": F95 + "/login/", "Content-Type": "application/x-www-form-urlencoded"})
    try:
        body = op.open(req, timeout=25).read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
    names = {c.name: c.value for c in jar}
    if "xf_user" not in names:
        if re.search(r"(?i)two-step|two_step|/login/two-step", body):
            raise RuntimeError("حسابك عليه تحقق بخطوتين: استخدم «لصق الكوكي» بدلاً من كلمة المرور.")
        if re.search(r"(?i)captcha|recaptcha|hcaptcha|turnstile", body):
            raise RuntimeError("طلب الموقع إثبات أنك لست روبوتاً: استخدم «لصق الكوكي» بدلاً من كلمة المرور.")
        m = re.search(r'(?is)<div class="blockMessage[^"]*">(.*?)</div>', body)
        raise RuntimeError(_strip_html(m.group(1), 200) if m else "لم ينجح الدخول. تأكد من الاسم وكلمة المرور.")
    cookie = "; ".join("%s=%s" % (k, v) for k, v in names.items() if k.startswith("xf_"))
    cfg = load_cfg()
    cfg["f95_cookie"] = cookie
    save_cfg(cfg)
    return cookie


def f95_set_cookie(text):
    """كوكي منسوخ من المتصفح: إما السطر كاملاً أو قيمة xf_user وحدها."""
    t = (text or "").strip().strip('"').strip()
    if t.lower().startswith("cookie:"):
        t = t[7:].strip()
    if t and "=" not in t:
        t = "xf_user=" + t
    cfg = load_cfg()
    cfg["f95_cookie"] = t
    save_cfg(cfg)
    return t


def _diag(msg):
    try:
        os.makedirs(os.path.join(CACHE_DIR, "logs"), exist_ok=True)
        with open(os.path.join(CACHE_DIR, "logs", "accounts.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:  # noqa
        pass


def f95_whoami():
    """اسم المستخدم المسجّل في F95zone (من جلسة الدخول المحفوظة)، أو None إن انتهت الجلسة."""
    if not _f95_cookie():
        return None
    page = ""
    for u in (F95 + "/account/", F95 + "/"):
        try:
            page = _http_page(u, timeout=30, referer=F95 + "/").decode("utf-8", "replace")
            break
        except Exception as ex:  # noqa
            err = ex
    if not page:
        raise err
    if 'data-logged-in="true"' not in page and "/logout/" not in page:
        return None
    m = re.search(r'(?is)<span class="p-navgroup-linkText">\s*([^<]+?)\s*</span>', page) or \
        re.search(r'data-username="([^"]+)"', page)
    name = (m.group(1).strip() if m else "") or "?"
    cfg = load_cfg()
    if cfg.get("f95_user") != name:
        cfg["f95_user"] = name
        save_cfg(cfg)
    return name


def f95_logout():
    cfg = load_cfg()
    cfg.pop("f95_cookie", None)
    cfg.pop("f95_user", None)
    save_cfg(cfg)


def _itch_key():
    """مفتاح حساب itch.io: من الإعدادات (دخول بإصدار سابق لم يُنقل بعد)، ثم الذاكرة، ثم سلسلة المفاتيح. "" = لا حساب.
    لا يُسأل من خيط الواجهة (سلسلة المفاتيح قد تتأخر): وجود الحساب من store_account."""
    old = (load_cfg().get("itch_key") or "").strip()
    if old:
        return old
    with _STORE_LOCK["itch"]:
        if not store_account("itch"):
            return ""
        key = (_store_access.get("itch") or ("",))[0] or secret_load("itch")
        if not key:
            raise StoreError("انتهت جلسة itch.io. ادخل من جديد.")
        _store_access["itch"] = (key, float("inf"))
        return key


def itch_api(path, key=None):
    key = key or _itch_key()
    if not key:
        raise RuntimeError("لا يوجد مفتاح itch.io")
    try:
        return _http("https://api.itch.io/" + path.lstrip("/"), headers={"Authorization": "Bearer " + key}, timeout=25)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise StoreError("انتهت جلسة itch.io. ادخل من جديد.", http=401)
        raise


def itch_owned(refresh=False):
    """ألعابك المشتراة/المملوكة في itch.io (تُحفظ يوماً كاملاً)."""
    if not store_account("itch"):
        return []
    cache = os.path.join(CACHE_DIR, "itch_owned.json")
    try:
        if not refresh and time.time() - os.path.getmtime(cache) < 86400:
            return json.load(open(cache, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    games, page = [], 1
    while page <= 40:
        d = itch_api("profile/owned-keys?page=%d" % page) or {}
        keys = d.get("owned_keys") or []
        for k in keys:
            g = k.get("game")
            if g and g.get("url") and all(x.get("id") != g.get("id") for x in games):
                games.append(g)
        if len(keys) < int(d.get("per_page") or 50):
            break
        page += 1
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        json.dump(games, open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass
    return games


def itch_owned_match(name):
    """لعبة من مكتبتك في itch.io يطابق اسمها اسم اللعبة."""
    want = _norm_name(re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", name or ""))
    if len(want) < 3:
        return None
    try:
        games = itch_owned()
    except Exception:  # noqa
        return None
    for g in games:
        got = _norm_name(g.get("title"))
        if got and (got == want or (len(want) > 5 and (got.startswith(want) or want.startswith(got)))):
            return g
    return None


def _save_last_page(page):
    """آخر صفحة جُلبت للاستيراد (للتشخيص إن لم تظهر الصور)."""
    try:
        d = os.path.join(CACHE_DIR, "logs")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "last_page.html"), "w", encoding="utf-8") as f:
            f.write(page)
    except Exception:  # noqa
        pass


def _f95_img(u):
    """صورة F95 بحجمها الكامل: المصغّرات على preview.f95zone.to لها أصل بنفس المسار على attachments."""
    u = (u or "").strip()
    if u.startswith("//"):
        u = "https:" + u
    return re.sub(r"^https?://preview\.f95zone\.(to|com)/", r"https://attachments.f95zone.\1/", u)


def _media_f95_thread(url, hint=None):
    """صفحة لعبة على F95zone (‎/threads/...‎): الغلاف ولقطات الشاشة والوصف من أول مشاركة فقط."""
    import html
    page = _http_page(url, timeout=25, referer=F95 + "/").decode("utf-8", "replace")
    _save_last_page(page)
    hint = hint or {}
    first = page
    a = re.search(r'(?is)<article[^>]*class="[^"]*message--post', page)
    if a:
        b = re.search(r'(?is)<article[^>]*class="[^"]*message--post', page[a.end():])
        first = page[a.start(): a.end() + b.start()] if b else page[a.start():]
    body = re.search(r'(?is)<div class="bbWrapper">(.*)', first)
    body = body.group(1) if body else first
    imgs = []

    def add(u):
        u = _f95_img(html.unescape(u)).replace("/thumb/", "/")
        if re.search(r"attachments\.f95zone\.(?:to|com)/", u) and re.search(r"(?i)\.(png|jpe?g|webp|gif)(\?|$)", u) and u not in imgs:
            imgs.append(u)
    for m in re.finditer(r'(?is)<a[^>]*href=["\']([^"\']+)["\'][^>]*>\s*<img|<img[^>]*?(?:data-src|data-url|src)=["\']([^"\']+)', body):
        add(m.group(1) or m.group(2))
    t = re.search(r'(?is)<h1[^>]*class="[^"]*p-title-value[^"]*"[^>]*>(.*?)</h1>', page)
    full = _strip_html(re.sub(r'(?is)<a[^>]*labelLink.*?</a>|<span[^>]*class="[^"]*label[^"]*".*?</span>', " ", t.group(1)), 200) \
        if t else (hint.get("title") or "")
    br = re.findall(r"\[([^\]]+)\]", full)
    title = re.sub(r"\s*\[[^\]]*\]", "", full).strip() or hint.get("title") or ""
    dev = br[-1] if len(br) >= 2 else (hint.get("creator") or "")
    text = _strip_html(body, 4000)
    ov = re.search(r"(?is)Overview\s*:?\s*(.+?)(?:\n\s*(?:Thread Updated|Release Date|Developer|Censored|Version|OS)\s*:|$)", text)
    desc = (ov.group(1) if ov else text)[:700].strip()
    rel = re.search(r"(?i)Release Date\s*:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})", text)
    tid = re.search(r"/threads/(?:[^/]*\.)?(\d+)", url)
    if not imgs and "Log in or register to see attachments" in body:
        raise F95LoginNeeded("F95zone يُخفي صور الألعاب عن الزوار: ادخل بحسابك مرة واحدة.")
    if not imgs and not hint and tid and title:  # الزائر لا يرى المرفقات: نأخذها من القائمة برقم الموضوع
        for q in (title, re.sub(r"[^\w\s]", " ", title).strip()):
            try:
                hit = [r for r in _f95_rows(q) if str(r.get("thread_id")) == tid.group(1)]
            except Exception:  # noqa
                hit = []
            if hit:
                hint = hit[0]
                dev = dev or hint.get("creator") or ""
                break
    cover = imgs[0] if imgs else _f95_img(hint.get("cover") or "")
    shots = imgs[1:] or [_f95_img(x) for x in (hint.get("screens") or [])]
    if not cover and not shots:  # بنية غير متوقعة: نجرب الطريقة العامة على نفس الصفحة
        og = re.search(r'(?is)<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']+)', page)
        cover = _f95_img(html.unescape(og.group(1))) if og and "logo" not in og.group(1).lower() else ""
        shots = [u for u in (_f95_img(x) for x in _page_imgs(first, url)) if u != cover]
        if not cover and shots:
            cover = shots.pop(0)
        if not cover:
            return None
    tags = hint.get("tags") or []
    return {"source": "F95zone", "page": url, "title": title, "cover": cover, "wide": cover,
            "hero": shots[0] if shots else cover, "movies": [],
            "shots": [{"full": u, "thumb": u} for u in shots[:20]],
            "dev": dev, "pub": "", "date": rel.group(1) if rel else "",
            "genres": ", ".join(str(x) for x in tags[:8]) if tags and isinstance(tags[0], str) else "",
            "desc": desc, "extra": f95_thread_extra(page, body)}


def _f95_search(name):
    """يبحث في قائمة F95zone (‎/sam/latest_alpha‎) عن لعبة بالاسم. يعيد بيانات أفضل تطابق أو None."""
    base = re.sub(r"[\s_\-]+(v?\d+(\.\d+)+.*)$", "", name or "")
    base = re.sub(r"(?i)[\s_\-]+(v?\d[\w.]*|final|demo|pc|mac|windows|linux|avenger|completed?)$", "", base)
    base = re.sub(r"[_]+", " ", base).strip()
    if len(_norm_name(base)) < 3:
        return None
    rows = _f95_rows(base)
    want = _norm_name(base)
    best = None
    for r in rows:
        got = _norm_name(r.get("title"))
        if not got:
            continue
        if got == want:
            return r
        if best is None and len(want) > 5 and (got.startswith(want) or want.startswith(got)):
            best = r
    return best


def _f95_rows(text):
    """نتائج بحث قائمة F95zone (‎latest_alpha‎): تظهر فيها الأغلفة واللقطات حتى دون تسجيل دخول."""
    return f95_query(search=text, sort="likes")[0]


def _media_f95(url, name=None):
    """F95zone: رابط موضوع لعبة، أو رابط قائمة latest_alpha (نبحث فيها باسم اللعبة)."""
    m = re.search(r"f95zone\.to/threads/(?:[^/]*\.)?(\d+)", url)
    if m:
        return _media_f95_thread(url.split("#")[0])
    s = re.search(r"search=([^/&#]+)", url)
    q = urllib.parse.unquote_plus(s.group(1)) if s else (name or "")
    r = _f95_search(q) if q else None
    if not r:
        raise RuntimeError("لم أجد اللعبة «%s» في F95zone. افتح صفحة اللعبة هناك والصق رابطها (‎f95zone.to/threads/...‎)." % (q or "?"))
    turl = "%s/threads/%s/" % (F95, r.get("thread_id"))
    try:
        return _media_f95_thread(turl, hint=r)
    except Exception:  # noqa
        cover = _f95_img(r.get("cover") or "")
        shots = [_f95_img(x) for x in (r.get("screens") or [])]
        return {"source": "F95zone", "page": turl, "title": r.get("title") or "", "cover": cover, "wide": cover,
                "hero": shots[0] if shots else cover, "movies": [], "shots": [{"full": u, "thumb": u} for u in shots],
                "dev": r.get("creator") or "", "pub": "", "date": "", "genres": "", "desc": ""}


def media_from_url(url, name=None):
    """يستورد معلومات اللعبة وصورها من رابط صفحتها: Steam أو itch.io أو GOG أو أي موقع."""
    url = (url or "").strip()
    if not re.match(r"^https?://", url):
        url = "https://" + url
    m = re.search(r"store\.steampowered\.com/app/(\d+)|steamcommunity\.com/app/(\d+)", url)
    if m:
        return _media_steam(m.group(1) or m.group(2))
    if "f95zone.to" in url:
        return _media_f95(url, name)
    if ".itch.io/" in url:
        return _media_itch(None, url.split("#")[0].split("?")[0])
    if "gog.com" in url:
        page = _http_text(url, timeout=25)
        g = re.search(r'(?:card-product|data-product-id|productId)["\']?\s*[:=]\s*["\']?(\d{6,})', page)
        if g:
            r = _media_gog(g.group(1))
            if r:
                r["page"] = url
                return r
    return _media_generic(url)


def game_media(entry, allow_net=True):
    """صور ومقاطع ومعلومات اللعبة من منصتها (Steam ← itch.io ← GOG ← بحث itch بالاسم). تُحفظ محلياً."""
    root = entry.get("path", "")
    out = _art_path(root, "_media.json")
    if os.path.isfile(out):
        try:
            d = json.load(open(out, encoding="utf-8"))
            d.setdefault("source", "Steam")
            if d.get("source") == "Steam" and d.get("appid") and not d.get("page"):
                d["page"] = "https://store.steampowered.com/app/%s" % d["appid"]
            d["date"] = date_ar(d.get("date"), os.path.getmtime(out))
            return d
        except Exception:  # noqa
            pass
    if not allow_net:
        return None
    info = None
    if entry.get("page_url"):  # رابط أضافه المستخدم: مصدره الوحيد (لا نخلطه بصور لعبة أخرى بنفس الاسم)
        try:
            info = media_from_url(entry["page_url"], entry.get("name"))
        except Exception as ex:  # noqa
            entry["_page_err"] = str(ex)
            if isinstance(ex, F95LoginNeeded):
                entry["_page_login"] = True
            info = None
        if not info:
            return None
    try:
        appid = entry.get("appid") or entry.get("store_id") or steam_info(root)[0]
        if appid and not info:
            info = _media_steam(appid)
        if not info:
            g = itch_receipt(root)
            if g:
                info = _media_itch(g)
        if not info:
            gid = gog_id(root)
            if gid:
                info = _media_gog(gid)
        if not info and entry.get("name") and store_account("itch"):
            g = itch_owned_match(entry["name"])  # من مكتبتك في itch.io (يشمل الألعاب المخفية عن الزوار)
            if g:
                info = _media_itch(g)
        if not info and entry.get("name"):
            u = _itch_search(entry["name"])
            if u:
                info = _media_itch(None, u)
    except Exception:  # noqa
        info = None
    if not info:
        return None
    try:
        os.makedirs(COVER_DIR, exist_ok=True)
        json.dump(info, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass
    return info


def media_image(entry, kind, out):
    """ينزّل صورة (cover / wide / hero) من بيانات منصة اللعبة إلى out. يعيد المسار أو None."""
    m = game_media(entry, allow_net=True) or {}
    u = m.get(kind) or (m.get("hero") if kind == "wide" else "") or \
        ((m.get("shots") or [{}])[0].get("full") if kind in ("hero", "wide") else "")
    if not u:
        return None
    try:
        download(u, out, timeout=20, curl_timeout=60)
        if os.path.getsize(out) > 2000:
            return out
    except Exception:  # noqa
        pass
    try:
        os.remove(out)
    except OSError:
        pass
    return None


def media_file(url):
    """مسار التخزين المحلي لصورة من الإنترنت (يُحمّل عند الطلب)."""
    import hashlib
    ext = os.path.splitext(urllib.parse.urlparse(url).path)[1][:5] or ".jpg"
    p = os.path.join(COVER_DIR, "media", hashlib.md5(url.encode("utf-8")).hexdigest()[:16] + ext)
    if "f95zone" in url and os.path.isfile(p):
        _fix_avif(p)  # نسخ قديمة نزلت بصيغة AVIF
    return p


def fetch_media_file(url):
    p = media_file(url)
    if os.path.isfile(p) and os.path.getsize(p) > 500:
        return _fix_avif(p)
    try:
        download(url, p, timeout=20, curl_timeout=60)
        return p if os.path.getsize(p) > 500 else None
    except Exception:  # noqa
        return None


def fmt_ago(ts):
    if not ts:
        return ""
    d = max(0, time.time() - ts)
    if d < 90:
        return "الآن"
    if d < 3600:
        m = int(d // 60)
        return "منذ دقيقة" if m == 1 else ("منذ دقيقتين" if m == 2 else "منذ %d دقائق" % m if m <= 10 else "منذ %d دقيقة" % m)
    if d < 86400:
        h = int(d // 3600)
        return "منذ ساعة" if h == 1 else ("منذ ساعتين" if h == 2 else "منذ %d ساعات" % h if h <= 10 else "منذ %d ساعة" % h)
    return ago_days(int(d // 86400))


def ago_days(days):
    return "أمس" if days == 1 else ("منذ يومين" if days == 2 else "منذ %d أيام" % days if days <= 10 else "منذ %d يوماً" % days)


def game_status(e, here=None):
    """حالة التعريب لعرضها على الغلاف: (النص، النوع ok|warn|info|bad). here: هل مجلدها موجود، إن عُرف من قبل (الرسم لا يسأل القرص)."""
    if not (os.path.exists(e.get("path", "")) if here is None else here):
        return "غير موجودة", "bad"
    total, done = e.get("total") or 0, e.get("done") or 0
    if e.get("original") and (total or e.get("updated")):
        return "بدون تعريب", "info"  # «العب بدون تعريب»: التعريب محفوظ جانباً
    if not total and not e.get("updated"):
        return "غير معرّبة", "plain"  # أُضيفت بالاكتشاف ولم تُعرّب بعد
    if total:
        pct = done * 100 // total
        return ("معرّبة", "ok") if pct >= 99 else ("%d%%" % pct, "warn")
    if e.get("engine") in ("unity", "renpy"):
        return "تعريب حي", "info"
    return "جديدة", "info"


def runner_label(e, how=None):
    """طريقة التشغيل باختصار لعرضها على الغلاف، أو "" إن لم تكن مهمة (ويندوز)."""
    if os.name == "nt":
        return "Steam" if (how or {}).get("kind") == "steam" else ""
    try:
        how = how or (find_launch(e) if os.path.exists(e.get("path", "")) else None)
    except Exception:  # noqa
        how = None
    if not how:
        return ""
    k = how.get("kind")
    if k == "steam":
        return "Steam"
    if k == "gamehub":
        return "GameHub"
    if k == "win":
        c = load_cfg()
        pref = e.get("runner") or c.get("win_runner", "")
        return runner_name(pref, e, c) if pref else "تطبيق Windows"
    return "أصلي"


