# @arabizer-part indent=0
# ---------------- Ren'Py نسخة الويب (renpy.wasm + game.zip) ----------------
# تقرير MILFs In Your Area: اللعبة نسخة ويب تعمل في المتصفح. ملفاتها كلها داخل game.zip، فنفكها نسخةً في ذاكرة البرنامج
# ونعرّبها بطريقة Ren'Py العادية، ثم نضيف ملفات التعريب إلى game.zip (بعد نسخة احتياطية منه)، وتُشغَّل بخادم محلي ومتصفح.
RENPY_WEB_FILES = ("arabizer_ar.json", "zz_arabizer.rpy")


def is_renpy_web(root):
    return bool(root) and all(os.path.isfile(os.path.join(root, n)) for n in ("renpy.wasm", "game.zip", "index.html"))


def _renpy_web_dir(root):
    import hashlib
    key = os.path.abspath(root)
    slug = re.sub(r"[^\w.-]+", "_", os.path.basename(key.rstrip("/")))[:40] or "game"
    return os.path.join(CACHE_DIR, "renpyweb", "%s-%s" % (slug, hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]))


def _renpy_web_prefix(names):
    """game.zip: الملفات تحت «game/» أو في جذره مباشرة."""
    return "game/" if any(n.startswith("game/") for n in names) else ""


def renpy_web_prepare(root):
    """يفك game.zip (الأصلي، من النسخة الاحتياطية إن وُجدت) إلى مجلد في ذاكرة البرنامج مرة لكل نسخة منه.
    يعيد مجلد game المفكوك، أو None."""
    import zipfile
    zp = os.path.join(root, "game.zip")
    src = os.path.join(root, BACKUP_DIR, "game.zip")
    if not os.path.isfile(src):
        src = zp
    try:
        st = os.stat(src)
    except OSError:
        return None
    base = _renpy_web_dir(root)
    gd = os.path.join(base, "game")
    sig = "%d:%d" % (st.st_size, int(st.st_mtime))
    mark = os.path.join(base, ".source")
    try:
        if open(mark, encoding="utf-8").read() == sig and os.path.isdir(gd):
            return gd
    except OSError:
        pass
    import shutil
    shutil.rmtree(base, ignore_errors=True)
    os.makedirs(gd, exist_ok=True)
    try:
        with zipfile.ZipFile(src) as z:
            pre = _renpy_web_prefix(z.namelist())
            tmp = os.path.join(base, "_unzip")
            safe_extract(src, tmp)
            inner = os.path.join(tmp, pre.rstrip("/")) if pre else tmp
            for n in os.listdir(inner):
                shutil.move(os.path.join(inner, n), os.path.join(gd, n))
            shutil.rmtree(tmp, ignore_errors=True)
    except Exception:  # noqa
        shutil.rmtree(base, ignore_errors=True)
        return None
    with open(mark, "w", encoding="utf-8") as f:
        f.write(sig)
    return gd


def renpy_web_pack(root, game_dir, log=print):
    """يضيف ملفات التعريب (والخط) إلى game.zip: نسخة احتياطية من الأصل أولاً، ثم أرشيف جديد = الأصل + ملفاتنا."""
    import zipfile
    zp = os.path.join(root, "game.zip")
    _backup_once(root, zp)
    orig = os.path.join(root, BACKUP_DIR, "game.zip")
    ours = [n for n in RENPY_WEB_FILES if os.path.isfile(os.path.join(game_dir, n))]
    ours += [n for _u, _c, n in GAME_FONTS if os.path.isfile(os.path.join(game_dir, n))]
    tmp = zp + ".arabizer_tmp"
    with zipfile.ZipFile(orig) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        pre = _renpy_web_prefix(zin.namelist())
        skip = {pre + n for n in ours} | {pre + "zz_arabizer.rpyc"}
        for it in zin.infolist():
            if it.filename not in skip:
                zout.writestr(it, zin.read(it.filename))
        for n in ours:
            zout.write(os.path.join(game_dir, n), pre + n)
    os.replace(tmp, zp)
    log("Ren'Py (ويب): أُضيف التعريب إلى game.zip (%d ملف، والأصل محفوظ في النسخة الاحتياطية)" % len(ours))


_RENPY_WEB_SERVERS = {}


def renpy_web_serve(root):
    """خادم محلي لمجلد اللعبة (المتصفح لا يشغّل renpy.wasm من ملف مباشرة). يعيد الرابط."""
    import http.server
    import functools
    key = os.path.abspath(root)
    srv = _RENPY_WEB_SERVERS.get(key)
    if srv is None:
        class _H(http.server.SimpleHTTPRequestHandler):
            extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map, **{".wasm": "application/wasm"})

            def log_message(self, *a, **k):
                pass
        h = functools.partial(_H, directory=key)
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        _RENPY_WEB_SERVERS[key] = srv
    return "http://127.0.0.1:%d/index.html" % srv.server_address[1]
