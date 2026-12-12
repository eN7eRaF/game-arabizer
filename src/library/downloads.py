# @arabizer-part indent=0
# ================= مدير التنزيلات: إيقاف مؤقت، استئناف، تحديث، وإعادة تثبيت من الملف المحمّل =================
DL_STATE = os.path.join(CACHE_DIR, "store_downloads.json")
DL_LOCK = threading.RLock()


class DlStopped(Exception):
    """أوقفه المستخدم (إيقاف مؤقت أو إلغاء)."""


def dl_archive_dir(store, title):
    """أين تُحفظ ملفات اللعبة المحمّلة (لإعادة التثبيت دون تحميل): ~/Games/<المنصة>/_archives/<اللعبة>."""
    return os.path.join(store_games_dir(store), "_archives", _safe_dirname(title))


def dl_archive_roots():
    return [os.path.join(store_games_dir(k), "_archives") for k in ("itch", "gog")]


def dl_load():
    with DL_LOCK:
        try:
            with open(DL_STATE, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}


def dl_save(d):
    with DL_LOCK:
        os.makedirs(os.path.dirname(DL_STATE), exist_ok=True)
        tmp = DL_STATE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, DL_STATE)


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
    order = {"downloading": 0, "installing": 0, "queued": 1, "paused": 2, "error": 2, "done": 3}
    return sorted(dl_load().values(), key=lambda j: (order.get(j.get("status"), 4), -(j.get("t") or 0)))


def dl_enqueue(g):
    """يضيف لعبة من المنصة لقائمة التنزيل. يعيد سجلها."""
    with DL_LOCK:
        d = dl_load()
        j = d.get(g["key"]) or {}
        dest = j.get("dest") or os.path.join(store_games_dir(g["store"]), _safe_dirname(g["title"]))
        j.update(key=g["key"], store=g["store"], id=g["id"], title=g["title"], url=g.get("url"),
                 image=g.get("image"), dl_key=g.get("dl_key"), dest=dest, status="queued", err=None, t=time.time())
        j.setdefault("files", [])
        d[g["key"]] = j
        dl_save(d)
        return j


def dl_resolve(j):
    """الملفات المطلوبة الآن بروابطها الحقيقية (روابط المنصات مؤقتة: تُطلب من جديد عند كل استئناف).
    يعيد (قائمة {name,url,size}، النظام، رقم النسخة)."""
    kind = j["store"]
    if kind == "gog":
        hd = {"Authorization": "Bearer " + _gog_token()}
        d = _sreq("https://api.gog.com/products/%s?expand=downloads" % j["id"], headers=hd)
        inst, plat = gog_pick_installer((d.get("downloads") or {}).get("installers"))
        if not inst:
            raise StoreError("لا يوجد مثبّت متاح لهذه اللعبة في GOG.")
        out = []
        for i, f in enumerate(inst["files"]):
            real = _dl_no_redirect_location(f["downlink"], hd)
            if not real:
                raise StoreError("GOG لم يُرجع رابط التحميل.")
            name = urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(real).path)) or "setup_%d" % i
            out.append({"name": name, "url": real, "size": f.get("size") or 0})
        return out, plat, str(inst.get("version") or "") + "|" + ",".join(str(f.get("id")) for f in inst["files"])
    if kind == "itch":
        q = ("?download_key_id=%s" % j["dl_key"]) if j.get("dl_key") else ""
        ups = (itch_api("games/%s/uploads%s" % (j["id"], q)) or {}).get("uploads") or []
        up, plat = itch_pick_upload(ups)
        if not up:
            ext_ = [u for u in ups if u.get("storage") == "external"]
            if ext_ and len(ext_) == len(ups):
                hosts = sorted({(u.get("host") or "").replace("www.", "") for u in ext_ if u.get("host")})
                raise StoreError("ملفات هذه اللعبة مستضافة خارج itch.io (%s)، فلا يمكن تنزيلها من البرنامج. "
                                 "افتح صفحتها ونزّلها من هناك، ثم أضف مجلدها إلى المكتبة."
                                 % ("، ".join(hosts) or "موقع خارجي"))
            raise StoreError("لا يوجد ملف تحميل لهذه اللعبة في itch.io." if ups else
                             "itch.io لم يُرجع أي ملف لهذه اللعبة: قد تحتاج شراءها أو المطالبة بها (Claim) من صفحتها.")
        real = _dl_no_redirect_location("https://api.itch.io/uploads/%s/download%s" % (up["id"], q),
                                        {"Authorization": "Bearer " + _itch_key(), "User-Agent": "GameArabizer/" + VERSION})
        ver = "%s|%s|%s" % (up.get("id"), up.get("build_id") or "", up.get("updated_at") or up.get("md5_hash") or "")
        return [{"name": up.get("filename") or "game.zip", "url": real, "size": up.get("size") or 0}], plat, ver
    raise StoreError("التحميل المباشر غير متاح لهذه المنصة")


def dl_fetch(url, dest, progress=None, stop=None, timeout=60):
    """تحميل قابل للاستئناف: يكمل الملف الجزئي (‎.part‎) بطلب Range. stop() تعيد True لإيقافه."""
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    tmp = dest + ".part"
    have = os.path.getsize(tmp) if os.path.exists(tmp) else 0
    hd = {"User-Agent": "GameArabizer/" + VERSION}
    if have:
        hd["Range"] = "bytes=%d-" % have
    req = urllib.request.Request(url, headers=hd)
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 416 and have:  # الملف مكتمل أصلاً
            os.replace(tmp, dest)
            return dest
        raise
    with r:
        partial = r.status == 206
        if have and not partial:
            have = 0  # الخادم لا يدعم الاستئناف: نبدأ من جديد
        total = int(r.headers.get("Content-Length") or 0) + (have if partial else 0)
        with open(tmp, "ab" if have else "wb") as f:
            got = have
            if progress:
                progress(got, total)
            while True:
                if stop is not None and stop():
                    raise DlStopped()
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                got += len(chunk)
                if progress:
                    progress(got, total)
    if total and os.path.getsize(tmp) < total:
        raise StoreError("انقطع التحميل قبل اكتماله (يمكنك استئنافه).")
    os.replace(tmp, dest)
    return dest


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
        if os.path.exists(c) and c.lower().endswith((".zip", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar")):
            os.remove(c)
    _store_rm_empty(work)
    d = stores_load()
    d.setdefault("installs", {})[j["key"]] = dest
    stores_save(d)
    return dest, ("✔ حُدّثت اللعبة." if update and msg.startswith("✔") else msg)


def dl_run(key, stop, progress=None, log=print):
    """ينفّذ تنزيلاً من القائمة حتى نهايته أو إيقافه. يعيد (المجلد أو None، رسالة)."""
    j = (dl_load() or {}).get(key)
    if not j:
        return None, "التنزيل غير موجود"
    adir = dl_archive_dir(j["store"], j["title"])
    try:
        dl_update(key, status="downloading", err=None)
        files_, plat, ver = dl_resolve(j)
        update = bool(j.get("installed_ver")) and ver != j.get("installed_ver")
        tot = sum(f.get("size") or 0 for f in files_)
        dl_update(key, plat=plat, ver=ver, size=tot, files=[{"name": f["name"], "size": f.get("size") or 0}
                                                              for f in files_])
        if update or (j.get("ver") and j["ver"] != ver):  # نسخة جديدة: ملفات التنزيل القديمة لا تصلح
            for n in os.listdir(adir) if os.path.isdir(adir) else []:
                if not any(n in (f["name"], f["name"] + ".part") for f in files_):
                    try:
                        os.remove(os.path.join(adir, n))
                    except OSError:
                        pass
        paths, base = [], 0
        for f in files_:
            dst = os.path.join(adir, f["name"])
            if os.path.isfile(dst) and (not f.get("size") or os.path.getsize(dst) == f["size"]):
                base += os.path.getsize(dst)
                paths.append(dst)
                continue
            log("تحميل %s ..." % f["name"])

            def prog(a, b, base=base):
                if progress:
                    progress(base + a, max(tot, base + b))
            paths.append(dl_fetch(f["url"], dst, prog, stop))
            base += os.path.getsize(dst)
        dl_update(key, status="installing")
        dest, msg = dl_install(j, paths, update, log)
        dl_update(key, status="done", installed_ver=ver, done_t=time.time(), err=None, update_ver=None)
        return dest, msg
    except DlStopped:
        if (dl_load().get(key) or {}).get("status") != "cancelled":
            dl_update(key, status="paused")
        return None, None
    except Exception as e:  # noqa
        dl_update(key, status="error", err=str(e) if isinstance(e, StoreError) else friendly_error(e))
        _store_rm_empty(j.get("dest") or "")
        return None, str(e)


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
        if j.get("installed_ver"):
            j.update(status="done", err=None)
        else:
            d.pop(key, None)
            _store_rm_empty(j.get("dest") or "")
        dl_save(d)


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
        raise StoreError("ملفات اللعبة المحمّلة غير موجودة (حُذفت). نزّلها من جديد.")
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
            _files, _plat, ver = dl_resolve(j)
        except Exception:  # noqa
            continue
        if ver != j["installed_ver"]:
            dl_update(key, update_ver=ver)
            out.append(key)
        else:
            dl_update(key, update_ver=None)
    return out
