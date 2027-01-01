# @arabizer-part indent=0
# ================= مدير التنزيلات: إيقاف مؤقت، استئناف، تحديث، وإعادة تثبيت من الملف المحمّل =================
DL_STATE = os.path.join(CACHE_DIR, "store_downloads.json")
DL_LOCK = threading.RLock()


class DlStopped(Exception):
    """أوقفه المستخدم (إيقاف مؤقت أو إلغاء)."""


def dl_archive_dir(store, title):
    """أين تُحفظ ملفات اللعبة المحمّلة (لإعادة التثبيت دون تحميل): ~/Games/<المنصة>/_archives/<اللعبة>."""
    return os.path.join(store_games_dir(store), "_archives", _safe_dirname(title))


_ARC_EXT = r"\.(zip|rar|7z|exe|dmg|pkg|apk|tar\.gz|tgz|tar\.xz|tar|app)$"


def upload_part_label(title, up):
    """ما يميّز ملفاً من ملفات اللعبة (Part I، Scene test…) — أو "" إن كان مجرد اسم ملف/نسخة/نظام
    (edgefield_v0.4.0_mac.zip) فتبقى اللعبة باسمها الرسمي."""
    lbl = re.sub(_ARC_EXT, "", (up.get("display_name") or up.get("filename") or "").strip(), flags=re.I)
    words = [w for w in re.split(r"[^a-z0-9]+", (title or "").lower()) if w]
    rest = lbl
    for w in words:
        rest = re.sub(r"(?i)(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(w), " ", rest)
    rest = re.sub(r"(?i)(?<![a-z0-9])(v?\d+([._]\d+)*[a-z]?|mac|osx|macos|win(dows)?|pc|linux|x64|x86|64bit|32bit|"
                  r"android|eng?|english|full|public|release|version|ver|build|game|final|steam|itch)(?![a-z0-9])", " ", rest)
    rest = re.sub(r"[\s\-_.,:()\[\]{}|+]+", " ", rest).strip()
    if len(re.sub(r"[^\w]", "", rest)) < 2:
        return ""
    clean = lbl
    for w in words:
        clean = re.sub(r"(?i)(?<![a-z0-9])%s(?![a-z0-9])" % re.escape(w), "", clean)
    clean = re.sub(r"\s*[-_]\s*$|^\s*[-_:]\s*", "", re.sub(r"\s{2,}", " ", clean)).strip(" -_")
    return clean or lbl


def dl_base_key(key):
    """مفتاح اللعبة في المنصة (التنزيل قد يكون لجزء منها: itch:123#456)."""
    return str(key).split("#", 1)[0]


# حالات التنزيل المفتوح (لم يكتمل ولم يُلغَ)، بترتيب ظهوره في المكتبة
DL_OPEN_STATES = ("downloading", "installing", "queued", "app", "paused", "browser", "error")


def dl_library_jobs(jobs, lib, busy=()):
    """تنزيلات تظهر بطاقات في المكتبة: لم تكتمل بعد (أو تُضاف إليها الآن: busy)، وليست تحديثاً أو باتشاً للعبة فيها."""
    have = [os.path.abspath(x["path"]) for x in lib if x.get("path")]

    def owned(j):
        d = os.path.abspath(j["dest"]) if j.get("dest") else None
        return bool(d) and any(p == d or p.startswith(d + os.sep) for p in have)

    def rank(j):
        st = j.get("status")
        return DL_OPEN_STATES.index("installing" if j["key"] in busy and st not in DL_OPEN_STATES else st)
    out = [j for j in jobs if (j.get("status") in DL_OPEN_STATES or j["key"] in busy and j.get("status") != "cancelled")
           and not j.get("update_of") and not j.get("patch_for") and not owned(j)]
    return sorted(out, key=lambda j: (rank(j), -(j.get("t") or 0)))


def dl_art_key(j):
    """التنزيل بصيغة لعبة من المنصة، لدوال الأغلفة (store_cover_fetch): غلاف اللعبة نفسه لكل أجزائها."""
    return {"key": j.get("base_key") or dl_base_key(j["key"]), "store": j.get("store"), "id": j.get("id"),
            "image": j.get("image"), "tall": j.get("tall")}


_DL_SEEN = [None, {}]  # [الملف، {المفتاح: حاله}]: آخر ما قُرئ أو حُفظ


def _dl_seen(d):
    _DL_SEEN[:] = DL_STATE, {k: j.get("status") for k, j in d.items() if isinstance(j, dict)}


def dl_load():
    with DL_LOCK:
        try:
            with open(DL_STATE, encoding="utf-8") as f:
                d = json.load(f)
            d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            d = {}
        _dl_seen(d)
        return d


def dl_status(key):
    """حال تنزيل من الذاكرة، أو None. للرسم: يُسأل لكل بطاقة في كل رسمة، فلا يقرأ القرص ولا ينتظر من يكتب فيه."""
    path, seen = _DL_SEEN
    if path != DL_STATE:
        dl_load()
        seen = _DL_SEEN[1]
    return seen.get(key)


def dl_save(d):
    with DL_LOCK:
        os.makedirs(os.path.dirname(DL_STATE), exist_ok=True)
        tmp = DL_STATE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        replace_busy(tmp, DL_STATE)
        _dl_seen(d)


def dl_update(key, **kw):
    with DL_LOCK:
        d = dl_load()
        j = d.get(key)
        if j is None:
            return None
        j.update(kw)
        dl_save(d)
        return j


def dl_jobs():
    """كل التنزيلات بالترتيب: الجارية ثم المنتظرة ثم الموقوفة ثم المكتملة (الأحدث أولاً)."""
    order = {"downloading": 0, "installing": 0, "app": 1, "browser": 1, "queued": 1, "paused": 2, "error": 2, "done": 3}
    return sorted(dl_load().values(), key=lambda j: (order.get(j.get("status"), 4), -(j.get("t") or 0)))


def dl_enqueue(g, upload=None, opts=None):
    """يضيف لعبة من المنصة لقائمة التنزيل. upload: ملف محدد من ملفاتها (جزء أو نسخة) حين يكون لها أكثر من ملف؛
    يصير تنزيلاً مستقلاً بمجلد خاص. opts: خيارات نافذة التثبيت (install_sheet). يعيد سجله."""
    with DL_LOCK:
        d = dl_load()
        key, title = g["key"], g["title"]
        if upload:
            key = "%s#%s" % (g["key"], upload["id"])
            part = upload_part_label(g["title"], upload)
            title = "%s — %s" % (g["title"], part) if part else g["title"]
        j = d.get(key) or {}
        j.pop("via", None)  # كانت من تطبيق ستيم، والآن ينزّلها البرنامج
        opts = opts or {}
        dest = os.path.join(opts["dest_root"], _safe_dirname(title)) if opts.get("dest_root") else \
            j.get("dest") or os.path.join(store_games_dir(g["store"]), _safe_dirname(title))
        j.update({k: opts[k] for k in ("branch", "dlc_off", "shortcut") if k in opts})
        j.update(key=key, base_key=g["key"], store=g["store"], id=g["id"], title=title, url=g.get("url"),
                 image=g.get("image"), dl_key=g.get("dl_key"), dest=dest, status="queued", err=None, t=time.time())
        if g["store"] == "gog":  # تُحفظ مع اللعبة: تغيير اللغة لاحقاً لا يظهر كأنه تحديث لها
            j["lang"] = gog_lang()
        if g["store"] in STORE_TOKENS:
            j["works"] = g.get("works") or j.get("works") or next(
                (x.get("works") for x in store_owned_cached(g["store"]) if x["key"] == g["key"]), None) or []
        if upload:
            j.update(upload_id=upload["id"], ext_host=upload.get("host") if upload.get("storage") == "external" else None)
        j.setdefault("files", [])
        d[key] = j
        dl_save(d)
        return j


def dl_resolve(j):
    """الملفات المطلوبة الآن بروابطها الحقيقية (روابط المنصات مؤقتة: تُطلب من جديد عند كل استئناف).
    يعيد (قائمة {name,url,size}، النظام، رقم النسخة)."""
    kind = j["store"]
    if j.get("direct"):  # رابط أخذه البرنامج من المتصفح المدمج (مع الكوكيز): ينزّله المحرك بنفسه
        d = j["direct"]
        return [{"name": d["name"], "url": d["url"], "size": d.get("size") or 0, "headers": d.get("headers") or {}}], \
            j.get("plat") or "", j.get("ver") or ""
    if kind == "gog":
        hd = {"Authorization": "Bearer " + _gog_token()}
        d = _sreq("https://api.gog.com/products/%s?expand=downloads" % j["id"], headers=hd)
        inst, plat = gog_pick_installer((d.get("downloads") or {}).get("installers"), lang=j.get("lang") or "en")
        if not inst:
            raise StoreError("لا يوجد مثبّت متاح لهذه اللعبة في GOG.")
        out = []
        for i, f in enumerate(inst["files"]):
            real = _dl_no_redirect_location(f["downlink"], hd)
            if not real:
                raise StoreError("GOG لم يُرجع رابط التنزيل.")
            name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(real).path)) or "setup_%d" % i
            out.append({"name": name, "url": real, "size": f.get("size") or 0})
        return out, plat, str(inst.get("version") or "") + "|" + ",".join(str(f.get("id")) for f in inst["files"])
    if kind == "itch":
        q = ("?download_key_id=%s" % j["dl_key"]) if j.get("dl_key") else ""
        ups = (itch_api("games/%s/uploads%s" % (j["id"], q)) or {}).get("uploads") or []
        up = next((u for u in ups if str(u.get("id")) == str(j.get("upload_id"))), None) if j.get("upload_id") else None
        plat = None
        if up is not None:
            plat = _upload_plat(up)
        else:
            up, plat = itch_pick_upload(ups)
            if not up:  # كل الملفات مستضافة خارج itch (MediaFire / Google Drive / Mega): نأخذ أنسبها
                ch = itch_upload_choices(ups)
                up = ch[0] if ch else None
                plat = _upload_plat(up) if up else None
        if not up:
            raise StoreError("لا يوجد ملف تنزيل لهذه اللعبة في itch.io." if ups else
                             "itch.io لم يُرجع أي ملف لهذه اللعبة: قد تحتاج شراءها أو المطالبة بها (Claim) من صفحتها.")
        real = _dl_no_redirect_location("https://api.itch.io/uploads/%s/download%s" % (up["id"], q),
                                        {"Authorization": "Bearer " + _itch_key(), "User-Agent": "GameArabizer/" + VERSION})
        ver = "%s|%s|%s" % (up.get("id"), up.get("build_id") or "", up.get("updated_at") or up.get("md5_hash") or "")
        if up.get("storage") == "external":
            if not real:
                raise StoreError("itch.io لم يُرجع رابط الملف الخارجي.")
            direct = ext_direct_url(real)
            if not direct:
                raise DlNeedsBrowser(real, up.get("host") or urllib.parse.urlparse(real).netloc)
            return [{"name": "%s.download" % up["id"], "url": direct, "size": 0, "sniff": True}], plat, ver
        return [{"name": up.get("filename") or "game.zip", "url": real, "size": up.get("size") or 0}], plat, ver
    if kind == "f95":  # روابط F95 (Mega / Gofile …) تُنزَّل من صفحة اللعبة في المتجر المدمج
        raise DlNeedsBrowser(j.get("url") or F95, "f95zone.to")
    raise StoreError("التنزيل المباشر غير متاح لهذه المنصة")


class DlNeedsBrowser(Exception):
    """الملف على موقع خارجي لا يُنزَّل مباشرة (Mega، صفحة فيها تحقق…): يُفتح في المتصفح ويُلتقط من مجلد التنزيلات."""

    def __init__(self, url, host=""):
        super().__init__(url)
        self.url, self.host = url, host


def _upload_plat(up):
    pl = _itch_plats(up)
    me = "mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux"
    return me if me in pl or not pl else ("windows" if "windows" in pl else sorted(pl)[0])


def itch_upload_choices(ups):
    """ملفات اللعبة التي يمكن تثبيتها (بلا أندرويد ولا موسيقى ولا كتب)، الأنسب لنظامك أولاً — المستضافة في itch
    والخارجية (MediaFire / Google Drive / Mega). لكل لعبة فيها أجزاء أو نسخ متعددة يختار المستخدم منها."""
    me = "mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux"
    out = []
    for u in ups or []:
        if (u.get("type") or "default") not in ("default", "executable", "html") or u.get("demo"):
            continue
        pl = _itch_plats(u)
        fn = (u.get("filename") or "").lower()
        if (pl and pl <= {"android"}) or fn.endswith(".apk") or re.search(r"\bandroid\b", u.get("display_name") or "", re.I):
            continue
        out.append(u)
    out.sort(key=lambda u: (me not in _itch_plats(u) and bool(_itch_plats(u)),
                            "windows" not in _itch_plats(u) and bool(_itch_plats(u)),
                            u.get("storage") == "external", u.get("position") or 0))
    return out


def ext_direct_url(url):
    """رابط تنزيل مباشر من رابط موقع خارجي معروف، أو None (يُفتح في المتصفح)."""
    u = urllib.parse.urlparse(url)
    host = u.netloc.lower().replace("www.", "")
    ua = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)"}
    try:
        if host in ("drive.google.com", "docs.google.com", "drive.usercontent.google.com"):
            m = re.search(r"/file/d/([\w-]{10,})", u.path) or re.search(r"[?&]id=([\w-]{10,})", url)
            if not m:
                return None  # مجلد Drive: من المتصفح
            dl = "https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t" % m.group(1)
            req = urllib.request.Request(dl, headers=ua)
            with urllib.request.urlopen(req, timeout=40) as r:
                if "text/html" not in (r.headers.get("Content-Type") or ""):
                    return dl
                page = r.read(400000).decode("utf-8", "replace")
            # ملف كبير: صفحة «لا يمكن فحصه من الفيروسات» فيها نموذج بالرابط الحقيقي
            act = re.search(r'<form[^>]+action="([^"]+)"', page)
            fields = dict(re.findall(r'<input[^>]+name="([^"]+)"[^>]+value="([^"]*)"', page))
            if act and fields.get("id"):
                return act.group(1).replace("&amp;", "&") + "?" + urllib.parse.urlencode(fields)
            return None
        if host.endswith("mediafire.com"):
            req = urllib.request.Request(url, headers=ua)
            with urllib.request.urlopen(req, timeout=40) as r:
                page = r.read(800000).decode("utf-8", "replace")
            m = re.search(r'href="(https?://download\d*\.mediafire\.com/[^"]+)"', page)
            if m:
                return m.group(1).replace("&amp;", "&")
            m = re.search(r'data-scrambled-url="([^"]+)"', page)
            if m:
                import base64
                return base64.b64decode(m.group(1)).decode("utf-8", "replace")
            return None
        if host == "pixeldrain.com":
            m = re.search(r"/u/(\w+)", u.path)
            return "https://pixeldrain.com/api/file/%s?download" % m.group(1) if m else None
        if host in ("dropbox.com", "dl.dropboxusercontent.com"):
            q = dict(urllib.parse.parse_qsl(u.query))
            q["dl"] = "1"
            return urllib.parse.urlunparse(u._replace(query=urllib.parse.urlencode(q)))
    except Exception:  # noqa — نرجع للمتصفح
        return None
    return None


_SNIFF = ((b"PK\x03\x04", ".zip"), (b"Rar!", ".rar"), (b"7z\xbc\xaf\x27\x1c", ".7z"), (b"\x1f\x8b", ".tar.gz"),
          (b"MZ", ".exe"), (b"\xfd7zXZ", ".tar.xz"))


def _sniff_ext(path):
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return ""
    for sig, ext in _SNIFF:
        if head.startswith(sig):
            return ext
    if head[:5].lower() in (b"<!doc", b"<html"):
        return ".html"
    return ""


DL_PARTIAL = (".crdownload", ".part", ".download", ".partial", ".opdownload", ".tmp")
DL_GAME_EXT = (".zip", ".rar", ".7z", ".exe", ".dmg", ".pkg", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar", ".apk")


def downloads_dir():
    return os.path.join(os.path.expanduser("~"), "Downloads")


def dl_browser_candidates(j, folder=None):
    """ملفات لعبة اكتملت في مجلد التنزيلات بعد فتح الرابط في المتصفح (الأحدث أولاً)."""
    folder = folder or downloads_dir()
    t0 = (j.get("browser_t") or 0) - 10
    out = []
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    partial = any(n.lower().endswith(DL_PARTIAL) for n in names)
    for n in names:
        p = os.path.join(folder, n)
        low = n.lower()
        if not os.path.isfile(p) or low.endswith(DL_PARTIAL) or not low.endswith(DL_GAME_EXT) or low.endswith(".apk"):
            continue
        try:
            st = os.stat(p)
        except OSError:
            continue
        if max(st.st_mtime, getattr(st, "st_birthtime", 0)) < t0 or st.st_size < 1 << 20:
            continue
        if os.path.exists(p + ".crdownload") or os.path.exists(p + ".download"):
            continue
        out.append((st.st_mtime, p))
    out.sort(reverse=True)
    return [p for _, p in out], partial


def dl_import_file(key, path, move=True, log=print):
    """يعتمد ملفاً نزّلته بنفسك (من المتصفح أو موقع خارجي) لهذه اللعبة: يُحفظ مع ملفاتها ويُثبَّت. يعيد (المجلد، رسالة)."""
    import shutil
    j = dl_load().get(key)
    if not j:
        raise StoreError("التنزيل غير موجود")
    adir = dl_archive_dir(j["store"], j["title"])
    os.makedirs(adir, exist_ok=True)
    name = os.path.basename(path)
    parts = _archive_parts(path) if re.search(r"(?i)\.(part0*1\.rar|7z\.0*1)$", name) else [path]
    for x in parts:
        d2 = os.path.join(adir, os.path.basename(x))
        if os.path.abspath(x) != os.path.abspath(d2):
            (shutil.move if move else shutil.copy2)(x, d2)
    files = [{"name": os.path.basename(x), "size": os.path.getsize(os.path.join(adir, os.path.basename(x)))}
             for x in parts]
    dl_update(key, files=files, status="installing", err=None, ext_url=j.get("ext_url"))
    j = dl_load()[key]
    try:
        dest, msg = dl_install(j, [os.path.join(adir, f["name"]) for f in files], False, log)
    except Exception as e:  # noqa
        dl_update(key, status="error", err=friendly_error(e))
        raise
    dl_update(key, status="done", installed_ver=j.get("ver") or "manual", done_t=time.time())
    return dest, msg


def dl_fetch(url, dest, progress=None, stop=None, timeout=60, headers=None, status=None, reject_html=False):
    """تحميل قابل للاستئناف على عدة اتصالات (محرك التنزيل في dl_engine.py). stop() تعيد True لإيقافه."""
    return dl_engine_fetch(url, dest, progress, stop, headers=headers, status=status, reject_html=reject_html)


def dl_install(j, files, update=False, log=print):
    """يفك الملفات المحمّلة إلى مجلد اللعبة ويبقيها محفوظة لإعادة التثبيت. يعيد (المجلد، رسالة)."""
    import shutil
    dest = j["dest"]
    plat = j.get("plat") or ""
    os.makedirs(dest, exist_ok=True)
    work = os.path.join(dest, "_download")
    os.makedirs(work, exist_ok=True)
    copies = []
    for f in files:  # store_unpack يحذف الأرشيف بعد فكه: نعطيه نسخة ونبقي الأصل
        c = os.path.join(work, os.path.basename(f))
        try:
            os.link(f, c)
        except OSError:
            shutil.copy2(f, c)
        copies.append(c)
    msg = store_unpack(copies, dest, plat, log)
    for c in copies:
        if os.path.exists(c) and c.lower().endswith((".zip", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar", ".rar", ".7z")):
            os.remove(c)
    _store_rm_empty(work)
    store_install_set([k for k in (j["key"], j.get("base_key")) if k], dest)
    return dest, ("✔ حُدّثت اللعبة." if update and msg.startswith("✔") else msg)


def dl_run(key, stop, progress=None, log=print):
    """ينفّذ تنزيلاً من القائمة حتى نهايته أو إيقافه. يعيد (المجلد أو None، رسالة)."""
    j = (dl_load() or {}).get(key)
    if not j:
        return None, "التنزيل غير موجود"
    adir = dl_archive_dir(j["store"], j["title"])
    try:
        dl_update(key, status="downloading", err=None, relink=None)
        if j["store"] == "steam":  # نسخة ويندوز من لعبة ستيم على الماك: ستيم لويندوز المخفي، أو SteamCMD
            try:
                if steamwin_installed() and steamwin_logged_in():  # دخول ستيم برمز QR يكفي: بلا كلمة مرور
                    log("التنزيل عبر Steam لنظام Windows (في الخلفية)")
                    dest = steamwin_download(j, stop, progress, log)
                else:
                    dest = steamcmd_download(j, stop, progress, log)
            except StoreError as e:
                if str(e) == "LOGIN":
                    dl_update(key, status="error", err="يحتاج الدخول إلى Steam مرة واحدة", net=None, login=True)
                    return None, "LOGIN"
                raise
            dl_update(key, status="done", done_t=time.time(), err=None, net=None, login=None)
            return dest, None
        if j["store"] in ("epic", "amazon") or gog_files_mode(j):  # بالملفات: ينزّل الناقص والمختلف وحده
            said = lambda t, key=key: dl_update(key, net=t)  # noqa: E731
            r = {"epic": epic_files_run, "amazon": amazon_files_run}.get(j["store"], gog_files_run)(j, stop, progress, log, said)
            if r:
                dl_update(key, status="done", done_t=time.time(), err=None, net=None, **r[2])
                return r[:2]
        files_, plat, ver = dl_resolve(j)
        update = bool(j.get("installed_ver")) and ver != j.get("installed_ver")
        tot = sum(f.get("size") or 0 for f in files_)
        dl_update(key, plat=plat, ver=ver, size=tot, files=[{"name": f["name"], "size": f.get("size") or 0}
                                                              for f in files_])
        if update or (j.get("ver") and j["ver"] != ver):  # نسخة جديدة: ملفات التنزيل القديمة لا تصلح
            for n in os.listdir(adir) if os.path.isdir(adir) else []:
                if not any(n in (f["name"], f["name"] + ".part", f["name"] + ".part.json") for f in files_):
                    try:
                        os.remove(os.path.join(adir, n))
                    except OSError:
                        pass
        paths, base = [], 0
        for f in files_:
            if f.get("sniff"):  # ملف من موقع خارجي: اسمه الحقيقي يُعرف بعد تنزيله (من أول بايتاته)
                stem = f["name"].rsplit(".", 1)[0] + "."
                done_ = [n for n in (os.listdir(adir) if os.path.isdir(adir) else [])
                         if n.startswith(stem) and not n.endswith((".part", ".download", ".part.json"))]
                if done_:
                    paths.append(os.path.join(adir, done_[0]))
                    continue
            dst = os.path.join(adir, f["name"])
            if os.path.isfile(dst) and (not f.get("size") or os.path.getsize(dst) == f["size"]):
                base += os.path.getsize(dst)
                paths.append(dst)
                continue
            log("تنزيل %s ..." % f["name"])

            def prog(a, b, base=base):
                if progress:
                    progress(base + a, max(tot, base + b))
            def net(t, key=key):
                dl_update(key, net=t)
            relinked = redone = False
            while True:
                try:
                    got = dl_fetch(f["url"], dst, prog, stop, headers=f.get("headers"), status=net,
                                   reject_html=bool(j.get("direct")))
                except DlLinkExpired:
                    if j.get("direct") or relinked:
                        raise
                    relinked = True  # روابط المنصات مؤقتة: رابط جديد للملف نفسه، والأجزاء المحمّلة تبقى
                    nf = next((x for x in dl_resolve(j)[0] if x["name"] == f["name"]), None)
                    if not nf:
                        raise
                    f["url"] = nf["url"]
                    continue
                if not f.get("sniff") and dl_archive_broken(got):
                    os.remove(got)
                    if redone:
                        raise StoreError("الملف المنزّل تالف حتى بعد إعادة تنزيله. جرّب لاحقاً أو من رابط آخر.")
                    redone = True
                    log("الملف المنزّل تالف: يُعاد تنزيله")
                    continue
                break
            if f.get("sniff"):
                ext = _sniff_ext(got)
                if ext in ("", ".html"):
                    os.remove(got)
                    raise DlNeedsBrowser(j.get("ext_url") or f["url"], j.get("ext_host") or "")
                nm = f["name"].rsplit(".", 1)[0] + ext
                os.replace(got, os.path.join(adir, nm))
                got = os.path.join(adir, nm)
                f["name"], f["size"] = nm, os.path.getsize(got)
                dl_update(key, files=[{"name": x["name"], "size": x.get("size") or 0} for x in files_])
            paths.append(got)
            base += os.path.getsize(got)
        if j.get("patch_for"):  # باتش للعبة في المكتبة: لا يُثبَّت كلعبة، بل يُفتح «تركيب باتش» لها
            dl_update(key, status="done", done_t=time.time(), err=None, net=None)
            return paths[0], "PATCH"
        if j.get("direct"):  # تنزيل F95: يُثبَّت كما كان من المتصفح (ومنه جمع أجزاء rar)
            dl_update(key, net=None)
            return paths[0], "IMPORT"
        dl_update(key, status="installing", net=None)
        dest, msg = dl_install(j, paths, update, log)
        dl_update(key, status="done", installed_ver=ver, done_t=time.time(), err=None, update_ver=None)
        return dest, msg
    except DlStopped:
        if (dl_load().get(key) or {}).get("status") != "cancelled":
            dl_update(key, status="paused", net=None)
        return None, None
    except (DlLinkExpired, DlHtmlInstead) as e:
        if not j.get("direct"):
            dl_update(key, status="error", err=str(e), net=None)
            return None, str(e)
        if isinstance(e, DlHtmlInstead):  # موقع الاستضافة يحتاج المتصفح نفسه: التنزيلات القادمة منه تبقى فيه
            dl_web_host_add(urllib.parse.urlparse(j["direct"].get("url") or "").hostname or "")
        early = not dl_dir_done(adir)  # رُفض من أوله: الملف مربوط بجلسة المتصفح، فينزّله المتصفح (dl_web_take)
        # رابط F95 الذي أُخذ من المتصفح انتهى (أو تغيّر عنوانك بإغلاق الـ VPN): تبدأ التنزيل من صفحة اللعبة
        # مرة أخرى، والملف نفسه يكمل من حيث توقف
        dl_update(key, status="browser", relink=True, err=None, net=None, browser_t=time.time())
        return None, "TAKE" if early else "RELINK"
    except DlNeedsBrowser as e:
        # لا يُنزَّل مباشرة: يُفتح في المتصفح، ويُلتقط الملف من مجلد التنزيلات حين يكتمل
        dl_update(key, status="browser", ext_url=e.url, ext_host=e.host or j.get("ext_host"), browser_t=time.time(),
                  err=None)
        return None, "BROWSER"
    except Exception as e:  # noqa
        dl_update(key, status="error", err=str(e) if isinstance(e, StoreError) else friendly_error(e), net=None)
        _store_rm_empty(j.get("dest") or "")
        return None, str(e)


def dl_web_hosts():
    """مواقع استضافة تنزيلاتها تبقى في المتصفح المدمج (تحقق داخل الصفحة، أو تشفير مثل Mega، أو ملف لا يُعطى إلا لمن فتح صفحته مثل gofile)."""
    return sorted(set(load_cfg().get("dl_web_hosts") or []) | {"mega.nz", "mega.io", "mega.co.nz", "gofile.io"})


def dl_web_host_add(host):
    host = (host or "").lower().replace("www.", "")
    if not host:
        return
    c = load_cfg()
    hs = c.get("dl_web_hosts") or []
    if host not in hs:
        c["dl_web_hosts"] = (hs + [host])[-50:]
        save_cfg(c)


def dl_cancel(key, delete_files=True):
    """يلغي التنزيل ويحذف ما حُمّل منه (والسجل إن لم تكن اللعبة مثبتة)."""
    import shutil
    with DL_LOCK:
        d = dl_load()
        j = d.get(key)
        if not j:
            return
        if delete_files:
            adir = dl_archive_dir(j["store"], j["title"])
            if os.path.isdir(adir):
                shutil.rmtree(adir, ignore_errors=True)
            if j["store"] in ("gog", "amazon") and j.get("dest"):  # ما نزل بالملفات، واللعبة المثبتة لا تُمس
                shutil.rmtree(os.path.join(j["dest"], "_download"), ignore_errors=True)
            if j["store"] == "epic" and j.get("installed_ver") and j.get("dest"):  # انقطع البرنامج وسط تحديثها: يرجع التعريب
                epic_arabic_on(str(j["id"]), j["dest"])
            elif j["store"] == "epic" and j.get("fresh") and j.get("dest"):  # مجلد أنشأه هذا التنزيل ولم يكتمل
                shutil.rmtree(j["dest"], ignore_errors=True)
                epic_forget_gone(str(j["id"]))
        if j.get("installed_ver"):
            j.update(status="done", err=None, verify=None)
            if j.get("dlc_was") is not None:  # لم يُطبَّق اختيار الإضافات
                j.update(dlc_off=j["dlc_was"], dlc_was=None)
        else:
            d.pop(key, None)
            _store_rm_empty(j.get("dest") or "")
        dl_save(d)
    if j["store"] == "steam" and not j.get("installed_ver") and j.get("status") != "done":  # وما نزل منها في مكتبة ستيم
        threading.Thread(target=steamwin_library_change, args=(str(j["id"]), "forget"), daemon=True).start()


def dl_archive_info(j):
    """(موجودة كاملة؟، حجمها) لملفات اللعبة المحمّلة."""
    adir = dl_archive_dir(j["store"], j["title"])
    names = [f["name"] for f in j.get("files") or []]
    if not names or not os.path.isdir(adir):
        return False, 0
    sz = 0
    for n in names:
        p = os.path.join(adir, n)
        if not os.path.isfile(p):
            return False, dir_size(adir)
        sz += os.path.getsize(p)
    return True, sz


def dl_reinstall(key, log=print):
    """يعيد تثبيت اللعبة من ملفاتها المحمّلة دون تحميل: يحذف مجلدها ثم يفكها من جديد."""
    import shutil
    j = dl_load().get(key)
    if not j:
        raise StoreError("التنزيل غير موجود")
    ok, _ = dl_archive_info(j)
    if not ok:
        raise StoreError("ملفات اللعبة المنزّلة غير موجودة (حُذفت). نزّلها من جديد.")
    adir = dl_archive_dir(j["store"], j["title"])
    dest = j["dest"]
    base = os.path.abspath(store_games_dir(j["store"]))
    if os.path.isdir(dest) and os.path.abspath(dest).startswith(base + os.sep) and \
            os.path.abspath(dest) != base and "_archives" not in os.path.abspath(dest):
        shutil.rmtree(dest, ignore_errors=True)
    dl_update(key, status="installing")
    try:
        r = dl_install(j, [os.path.join(adir, f["name"]) for f in j["files"]], False, log)
    finally:
        dl_update(key, status="done")
    return r


def dl_check_updates(keys=None):
    """يفحص المثبتة: هل في المنصة نسخة أحدث؟ يعيد مفاتيح التي لها تحديث."""
    out = []
    for key, j in list(dl_load().items()):
        if keys and key not in keys:
            continue
        if j.get("status") != "done" or not j.get("installed_ver"):
            continue
        try:
            ver = {"epic": epic_latest_ver, "amazon": amazon_latest_ver}.get(
                j.get("store"), gog_latest_ver if gog_files_mode(j) else lambda j: dl_resolve(j)[2])(j)
        except Exception:  # noqa
            continue
        if ver and ver != j["installed_ver"]:
            dl_update(key, update_ver=ver)
            out.append(key)
        else:
            dl_update(key, update_ver=None)
    return out


def dl_speed_update(st, a, now=None, window=6.0):
    """سرعة التنزيل الحقيقية: الفرق بين أول وآخر قياس خلال آخر 6 ثوانٍ (ثانية واحدة على الأقل).
    كانت تُحسب بين حدثين متتاليين، وأحداث المتصفح تصل أحياناً دفعة واحدة بفارق جزء من الألف من الثانية
    فتظهر سرعات خيالية (78 GB/ث، باقٍ 7 ث). st: قاموس يحفظه المتصل لكل تنزيل."""
    now = time.time() if now is None else now
    win = st.setdefault("win", [])
    if win and a < win[-1][1]:  # بدأ من جديد (استئناف/إعادة)
        win.clear()
        st["sp"] = 0.0
    win.append((now, a))
    while len(win) > 2 and now - win[0][0] > window:
        win.pop(0)
    span = win[-1][0] - win[0][0]
    if span >= 1.0:
        st["sp"] = (win[-1][1] - win[0][1]) / span
    return st.get("sp", 0.0)


def fmt_eta(secs):
    """الوقت الباقي بالإنجليزي مثل باقي سطر التنزيل (طلب المستخدم): «45s»، «3m 20s»، «2h 15m»، «1d 4h»."""
    s = max(0, int(round(secs)))
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if d:
        return "%dd %dh" % (d, h) if h else "%dd" % d
    if h:
        return "%dh %dm" % (h, m) if m else "%dh" % h
    if m:
        return "%dm %ds" % (m, s) if s else "%dm" % m
    return "%ds" % s


def _ltr(s):
    """نص إنجليزي/أرقام داخل سطر عربي: تضمين يسار←يمين ثم علامة يمين←يسار بعده."""
    return "\u202a%s\u202c\u200f" % s


def dl_thumb_path(j, allow_net=False):
    """صورة مصغرة لتنزيل: غلاف المنصة المحفوظ (أو يُنزَّل)، وإلا غلاف اللعبة المثبتة في المكتبة."""
    base = j.get("base_key") or (j.get("key") or "").split("#")[0]
    if base:
        g = {"key": base, "image": j.get("image")}
        p = store_art_path(g)
        if os.path.isfile(p):
            return p
        if allow_net and j.get("image"):
            p = store_art_fetch(g)
            if p:
                return p
    dest = os.path.abspath(j.get("dest") or "")
    if dest and os.path.isdir(dest):
        for e in lib_load():
            ep = os.path.abspath(e.get("path") or "")
            if ep == dest or ep.startswith(dest + os.sep):
                try:
                    c = find_cover(e, allow_net=False)
                except Exception:  # noqa
                    c = None
                if c:
                    return c
    return None
