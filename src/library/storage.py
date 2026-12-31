# @arabizer-part indent=0
# ================= التخزين: كم يأخذ البرنامج من القرص (مثل صفحة Storage في GameHub) =================
STORAGE_KINDS = [  # (المفتاح، الاسم، اللون في الشريط)
    ("backup", "نسخ الملفات الأصلية", "#5B9BFF"),
    ("work", "ملفات العمل", "#B58CFF"),
    ("memory", "ذاكرة الترجمة", "#3DDC97"),
    ("patches", "نسخ الباتشات", "#4FD1E8"),
    ("media", "الصور والمقاطع", "#FFB547"),
    ("tools", "أدوات التشغيل", "#FF7A90"),
    ("other", "بيانات أخرى", "#8A90A0"),
]
_STORE_MEDIA = ("covers", "sgdb_thumbs", "store_art", "steam-art", "steam-art-2")
_STORE_TOOLS = ("nwjs", "renpy_sdk", "mkxpz", "qspider", "qnav", "tesseract", "ollama", "java", "wineprefix",
                "love", "love_games", "nw_apps", "proton",
                "downloads", "app")
_STORE_MEMORY = ("memories", "screen", "shared", "names", "manual")
_STORE_PATCHES = ("patches", "patch_copies")
# ما يُنظَّف بأمان: يُعاد تنزيله أو إنشاؤه عند الحاجة (الأغلفة التي اخترتها بنفسك لا تُمس)
STORAGE_CLEAN = {
    "media": ("الصور والمقاطع المؤقتة", "تُنزَّل من جديد عند فتح صفحة اللعبة"),
    "downloads": ("ملفات التنزيل", "مثبّتات استُخدمت ولم تعد لازمة"),
    "archives": ("ملفات الألعاب المنزّلة", "محفوظة لإعادة التثبيت دون تنزيل؛ بعد حذفها تحتاج إعادة التثبيت تنزيلاً جديداً"),
    "logs": ("السجلات والتقارير القديمة", "ما مضى عليه أكثر من 7 أيام"),
    "orphans": ("نسخ باتشات ألعاب ليست في مكتبتك", "نسخ محفوظة لإعادة تركيب باتش لعبة حذفتها من المكتبة"),
}
if sys.platform == "darwin":  # Wine لا يعمل على كل أجهزة الماك (Apple Silicon بلا Rosetta/CrossOver)
    STORAGE_CLEAN["wine"] = ("ملفات Wine", "بيئة Windows لتشغيل ألعابها؛ تُنشأ من جديد إن احتجتها")


def dir_size(path, stop=None):
    """حجم مجلد بالبايت (بدون تتبّع الاختصارات)."""
    total = 0
    if os.path.isfile(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return 0
    for dp, ds, fs in os.walk(path):
        if stop is not None and stop():
            break
        ds[:] = [d for d in ds if not os.path.islink(os.path.join(dp, d))]
        for f in fs:
            try:
                fp = os.path.join(dp, f)
                if not os.path.islink(fp):
                    total += os.path.getsize(fp)
            except OSError:
                pass
    return total


def fmt_size(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return ("%d %s" % (n, u)) if u == "B" else ("%.1f %s" % (n, u)).replace(".0 ", " ")
        n /= 1024.0
    return "%.1f TB" % n


def _game_arabizer_dirs(root, depth=4):
    """مجلدات البرنامج داخل لعبة: النسخ الأصلية (_arabizer_backup) وملفات العمل (_arabizer_work)."""
    out = {"backup": [], "work": []}
    if not os.path.isdir(root):
        return out
    base = root.rstrip(os.sep).count(os.sep)
    for dp, ds, _fs in os.walk(root):
        if dp.count(os.sep) - base >= depth:
            ds[:] = []
        keep = []
        for d in ds:
            if d == BACKUP_DIR:
                out["backup"].append(os.path.join(dp, d))
            elif d == "_arabizer_work":
                out["work"].append(os.path.join(dp, d))
            elif not d.startswith(".") and not os.path.islink(os.path.join(dp, d)):
                keep.append(d)
        ds[:] = keep
    return out


def storage_game(entry, stop=None):
    """ما يأخذه التعريب من لعبة واحدة: {backup, work, memory, total}."""
    root = entry.get("path") or ""
    dirs = _game_arabizer_dirs(root)
    r = {k: sum(dir_size(x, stop) for x in v) for k, v in dirs.items()}
    mem = 0
    try:
        for f in _memory_files(root):
            if os.path.isfile(f) and BACKUP_DIR not in f and "_arabizer_work" not in f:
                mem += os.path.getsize(f)
    except Exception:  # noqa
        pass
    r["memory"] = mem
    r["total"] = r["backup"] + r["work"] + mem
    return r


def storage_usage(stop=None):
    """حساب المساحة كلها: {"kinds": {مفتاح: بايت}, "total", "games": [{path,name,backup,work,memory,total}]}."""
    kinds = {k: 0 for k, _n, _c in STORAGE_KINDS}
    games = []
    for e in lib_load():
        if stop is not None and stop():
            break
        if not e.get("path") or not os.path.isdir(e["path"]):
            continue
        g = storage_game(e, stop)
        if g["total"] <= 0:
            continue
        g.update(path=e["path"], name=e.get("name") or os.path.basename(e["path"]))
        games.append(g)
        for k in ("backup", "work", "memory"):
            kinds[k] += g[k]
    games.sort(key=lambda g: -g["total"])
    if os.path.isdir(CACHE_DIR):
        for n in os.listdir(CACHE_DIR):
            if stop is not None and stop():
                break
            sz = dir_size(os.path.join(CACHE_DIR, n), stop)
            k = ("media" if n in _STORE_MEDIA else "tools" if n in _STORE_TOOLS else
                 "patches" if n in _STORE_PATCHES else
                 "memory" if n in _STORE_MEMORY or n.endswith("memory.json") else "other")
            kinds[k] += sz
    return {"kinds": kinds, "total": sum(kinds.values()), "games": games}


def _clean_targets(kind):
    if kind == "media":
        return [os.path.join(COVER_DIR, "media"), os.path.join(CACHE_DIR, "sgdb_thumbs"),
                os.path.join(CACHE_DIR, "store_art")]
    if kind == "downloads":
        return [os.path.join(CACHE_DIR, "downloads")]
    if kind == "logs":
        return [os.path.join(CACHE_DIR, "logs"), os.path.join(CACHE_DIR, "reports")]
    if kind == "wine":
        return [os.path.join(CACHE_DIR, "wineprefix")]
    if kind == "orphans":
        return storage_orphan_patch_copies()
    return []


def storage_orphan_patch_copies():
    """مجلدات patch_copies لألعاب لم تعد في المكتبة (المفتاح tr_game_key: رقم ستيم أو الاسم المبسّط)."""
    d = os.path.join(CACHE_DIR, "patch_copies")
    if not os.path.isdir(d):
        return []
    keys = set()
    for e in lib_load():
        try:
            if e.get("path"):
                keys.add(tr_game_key(e["path"]))
        except Exception:  # noqa
            return []  # لا نعرف مفاتيح كل الألعاب: لا نحذف شيئاً
    return [os.path.join(d, n) for n in os.listdir(d) if n not in keys and os.path.isdir(os.path.join(d, n))]


def storage_clean(kind, now=None):
    """ينظّف نوعاً آمناً من STORAGE_CLEAN ويرجع عدد البايتات المحررة. لا يمس ذاكرة الترجمة ولا الألعاب."""
    if kind not in STORAGE_CLEAN:
        return 0
    now = now or time.time()
    freed = 0
    if kind == "archives":  # ملفات الألعاب المثبتة فقط؛ التنزيلات الموقوفة تبقى لتُستأنف
        import shutil
        for j in dl_jobs():
            adir = dl_archive_dir(j["store"], j["title"])
            if j.get("status") == "done" and os.path.isdir(adir):
                freed += dir_size(adir)
                shutil.rmtree(adir, ignore_errors=True)
        return freed
    for d in _clean_targets(kind):
        if not os.path.isdir(d):
            continue
        for dp, ds, fs in os.walk(d, topdown=False):
            for f in fs:
                fp = os.path.join(dp, f)
                try:
                    if os.path.islink(fp):
                        continue
                    if kind == "logs" and now - os.path.getmtime(fp) < 7 * 86400:
                        continue
                    sz = os.path.getsize(fp)
                    os.remove(fp)
                    freed += sz
                except OSError:
                    pass
            if dp != d or kind in ("orphans", "wine"):
                try:
                    os.rmdir(dp)  # يُحذف المجلد الفرعي فقط إن صار فارغاً
                except OSError:
                    pass
    return freed
