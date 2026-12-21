# @arabizer-part indent=0
# ---------------- متجرا F95zone وitch.io داخل البرنامج: القائمة والبحث والفلاتر وصفحة اللعبة ----------------
# بيانات فقط (بلا واجهة). روابط تنزيل F95zone موقّعة باسم حساب المستخدم وبينها رابط مخفي يكشف التنزيل الآلي:
# لا نقرأ عناوينها ولا نفتحها هنا أبداً. نعرض أسماء المواقع فقط، والمستخدم يختار الرابط بنفسه في نافذة الموقع.
SHOP_DIR = os.path.join(CACHE_DIR, "shops")
SHOP_SORTS = {"f95": (("date", "الأحدث"), ("rating", "الأعلى تقييماً"), ("likes", "الأكثر إعجاباً"), ("views", "الأكثر مشاهدة")),
              "itch": (("", "الرائجة"), ("newest", "الأحدث"), ("top-rated", "الأعلى تقييماً"), ("top-sellers", "الأكثر مبيعاً"))}
F95_ENGINES = ("Ren'Py", "RPGM", "Unity", "Unreal Engine", "HTML", "QSP", "Wolf RPG", "Godot", "Java", "Flash", "RAGS",
               "ADRIFT", "Tads", "WebGL", "Others")
F95_STATUS = {"Completed": "مكتملة", "Onhold": "متوقفة مؤقتاً", "Abandoned": "متروكة"}
F95_PREFIX0 = {"7": "Ren'Py", "2": "RPGM", "18": "Completed", "22": "Abandoned"}  # المؤكدة؛ البقية من الموقع نفسه
SHOP_AR_ENGINES = ("Ren'Py", "RPGM", "Unity", "Unreal Engine", "HTML", "QSP", "Wolf RPG", "Godot")  # يدعمها التعريب
ITCH_GENRES = (("genre-action", "حركة"), ("genre-adventure", "مغامرات"), ("genre-rpg", "تقمص أدوار"),
               ("genre-visual-novel", "رواية مرئية"), ("genre-puzzle", "ألغاز"), ("genre-platformer", "منصات"),
               ("genre-simulation", "محاكاة"), ("genre-strategy", "استراتيجية"), ("genre-shooter", "تصويب"),
               ("tag-interactive-fiction", "قصة تفاعلية"), ("tag-horror", "رعب"), ("tag-survival", "بقاء"),
               ("tag-card-game", "بطاقات"), ("genre-sports", "رياضة"))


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
    known = {k.lower(): k for k in F95_ENGINES + tuple(F95_STATUS)}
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
                    "genre": one("game_genre"), "price": "" if price in ("", "$0") else price, "short": one("game_text"),
                    "tags": [], "url": url, "web": bool(re.search(r"(?i)web_flag|Play in browser", c)) and not plats})
    return out


def itch_list(page=1, search="", sort="", platform="", free=False, genre=""):
    """قائمة ألعاب itch.io: (الألعاب، هل توجد صفحة بعدها)."""
    if search:
        u = "https://itch.io/search?" + urllib.parse.urlencode({"type": "games", "q": search, "page": page})
        cells = itch_cells(_http_text(u, timeout=25))
        return cells, len(cells) >= 20
    path = "/games" + "".join("/" + x for x in (sort, "free" if free else "", platform, genre) if x)
    raw = _http_text("https://itch.io%s?page=%d&format=json" % (path, page), timeout=25)
    try:
        raw = json.loads(raw).get("content") or ""
    except ValueError:
        pass  # الصفحة نفسها بدل JSON
    cells = itch_cells(raw)
    return cells, len(cells) >= 20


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
        elif ".itch.io/" in u:
            out["itch:" + re.sub(r"^https?://", "", u).split("?")[0].rstrip("/").lower()] = e
    return out


def shop_lib_entry(it, idx):
    if it["shop"] == "f95":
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
