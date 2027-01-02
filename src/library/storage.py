# @arabizer-part indent=0
# ================= التخزين: كم يأخذ البرنامج من القرص، وما يُنظَّف منه بأمان =================
STORAGE_KINDS = [  # (المفتاح، الاسم، اللون في الشريط)
    ("backup", "نسخ الملفات الأصلية", "#5B9BFF"),
    ("work", "ملفات العمل", "#B58CFF"),
    ("memory", "ذاكرة الترجمة", "#3DDC97"),
    ("envs", "بيئات ألعاب Windows", "#E58BE0"),
    ("profiles", "حفظ الألعاب ومتصفحاتها", "#9BD34F"),
    ("steamwin", "Steam لنظام Windows", "#66C0F4"),
    ("patches", "نسخ الباتشات", "#4FD1E8"),
    ("tools", "أدوات التشغيل", "#FF7A90"),
    ("media", "الصور والمقاطع", "#FFB547"),
    ("web", "المتصفح المدمج", "#C9A26B"),
    ("downloads", "ملفات التنزيل", "#F2784B"),
    ("logs", "السجلات والتقارير", "#7C8DB5"),
    ("app", "البرنامج نفسه", "#D8C05A"),
    ("other", "بيانات أخرى", "#8A90A0"),
]
# السجل الوحيد لما يحفظه البرنامج في مجلد بياناته. ميزة جديدة تحفظ ملفات تضيف سطرها هنا، وفحص StorageSafety يرفض مجلداً
# غير مسجّل. المفتاح: اسم المجلد أو الملف (أو نمط بـ *). القيمة: (نوعه في الصفحة، لماذا وُجد، من يستخدمه، هل يعود، قاعدته).
STORAGE_BACK = ("no", "self", "download")  # لا يعود، يعود وحده، يعود بالتنزيل
STORAGE_RULES = (
    "never",  # حفظ وترجمات وحسابات واختيارات اللاعب: لا يُنظَّف أبداً
    "game",   # يخص لعبة بعينها، وقد يكون فيه حفظ
    "tool",   # أداة تشغيل: لا تلزم حين لا تحتاجها لعبة
    "temp",   # مؤقت: يُنظَّف بأمان ما لم يكن قيد الاستعمال
)
STORAGE_DIRS = {
    # حفظ وترجمات وحسابات
    "memories": ("memory", "ترجمات الألعاب", "كل لعبة معرّبة", "no", "never"),
    "names": ("memory", "قواميس الأسماء", "كل لعبة معرّبة", "no", "never"),
    "manual": ("memory", "تعديلات اللاعب على الترجمة", "كل لعبة معرّبة", "no", "never"),
    "drafts": ("memory", "مسودات الترجمة", "التعريب والتحسين", "no", "never"),
    "flags": ("memory", "سطور أبلغ عنها اللاعب", "التعريب والتحسين", "no", "never"),
    "refused": ("memory", "نصوص رفضها المترجم", "التعريب", "no", "never"),
    "split": ("memory", "جمل تُرجمت كاملة", "التعريب", "self", "never"),
    "shared": ("memory", "ترجمات تتشاركها الألعاب", "كل لعبة معرّبة", "no", "never"),
    "screen": ("memory", "ترجمات الشاشة ومناطقها وأدواتها", "ترجمة الشاشة", "no", "never"),
    "live_memory.json": ("memory", "ترجمات أثناء اللعب", "الترجمة أثناء اللعب", "no", "never"),
    "library.json*": ("other", "مكتبة الألعاب", "البرنامج كله", "no", "never"),
    "stores.json": ("other", "المنصات وما ثُبّت منها", "المنصات", "no", "never"),
    "store_downloads.json": ("other", "سجل التنزيلات", "التنزيلات", "no", "never"),
    "*.token": ("other", "رمز دخول منصة", "حسابات المنصات", "no", "never"),
    "steam_agent.json": ("other", "حساب Steam", "Steam", "no", "never"),
    "steam_profile.json": ("other", "ملف حساب Steam", "Steam", "self", "never"),
    "steam_regions.json": ("other", "مناطق تنزيل Steam", "إعدادات Steam", "self", "never"),
    "save-backups": ("profiles", "نسخ الحفظ قبل مزامنته", "الحفظ السحابي", "no", "never"),
    "saved-games": ("profiles", "حفظ ألعاب حُذفت بيئاتها، يرجع حين تعود اللعبة", "تنظيف التخزين", "no", "never"),
    "*_cloud": ("profiles", "سجل مزامنة الحفظ", "الحفظ السحابي", "no", "never"),
    "qnav_saves": ("profiles", "حفظ ألعاب QSP", "ألعاب QSP", "no", "never"),
    "covers": ("media", "أغلفة الألعاب، ومنها ما اختاره اللاعب. المؤقت منها مجلد media وحده", "المكتبة وصفحات الألعاب", "no", "game"),
    "shots": ("logs", "لقطات التقطها اللاعب لمشكلة", "الإبلاغ عن مشكلة", "no", "game"),
    # ما يخص لعبة بعينها
    "wine-games": ("envs", "بيئة Windows لكل لعبة وحفظها، وبيئة Steam", "ألعاب Windows على macOS", "no", "game"),
    "proton": ("envs", "بيئة Windows لكل لعبة وحفظها", "ألعاب Windows على Linux وSteam Deck", "no", "game"),
    "wineprefix": ("envs", "بيئة Windows مشتركة قديمة، وقد يكون فيها حفظ", "mkxp-z والمشغّل القديم", "no", "game"),
    "nwjs_profiles": ("profiles", "ملف المتصفح لكل لعبة وحفظ بعضها", "ألعاب RPG Maker وHTML وQSP", "no", "game"),
    "steam-library": ("steamwin", "ألعاب Steam لنظام Windows نفسها", "Steam لنظام Windows", "download", "never"),
    "patches": ("patches", "الملفات الأصلية التي استبدلها الباتش", "إزالة الباتش", "no", "never"),
    "patch_copies": ("patches", "نسخة من الباتش نفسه", "إعادة تركيبه بعد تثبيت اللعبة من جديد", "no", "game"),
    "love_games": ("tools", "نسخة مفكوكة من اللعبة", "ألعاب LÖVE", "self", "game"),
    "nw_apps": ("tools", "نسخة مفكوكة من اللعبة، وقد يكون فيها حفظ", "ألعاب NW.js المضغوطة", "self", "game"),
    "renpyweb": ("tools", "نسخة مفكوكة من اللعبة", "ألعاب Ren'Py للمتصفح", "self", "game"),
    "gog_play": ("other", "طريقة تشغيل كل لعبة", "ألعاب GOG", "self", "game"),
    "*_files": ("other", "قائمة ملفات كل لعبة مثبتة", "التحديث والإصلاح وإزالة الإضافات", "self", "game"),
    "dlc": ("other", "إضافات كل لعبة", "صفحة اللعبة", "self", "game"),
    "game_fixes": ("other", "إصلاحات لألعاب بعينها", "ألعاب QSP", "download", "game"),
    # أدوات التشغيل
    "renpy_sdk": ("tools", "محرك Ren'Py، مجلد لكل إصدار", "ألعاب Ren'Py التي بلا نسخة لهذا النظام", "download", "tool"),
    "godot": ("tools", "محرك Godot، مجلد لكل إصدار", "ألعاب Godot", "download", "tool"),
    "electron": ("tools", "محرك Electron، مجلد لكل إصدار", "ألعاب Electron", "download", "tool"),
    "love": ("tools", "محرك LÖVE، مجلد لكل إصدار", "ألعاب LÖVE", "download", "tool"),
    "nwjs": ("tools", "مشغّل NW.js", "ألعاب RPG Maker وHTML", "download", "tool"),
    "mkxpz": ("tools", "مشغّل mkxp-z", "ألعاب RPG Maker القديمة", "download", "tool"),
    "qspider": ("tools", "مشغّل qSpider", "ألعاب QSP", "download", "tool"),
    "qnav": ("tools", "محرك QSP", "ألعاب QSP", "download", "tool"),
    "java": ("tools", "Java", "ألعاب Java", "download", "tool"),
    "wine-alt": ("tools", "نسخة Wine ثانية", "ألعاب يتوقف معها Wine الأول", "download", "tool"),
    "wine-steam": ("steamwin", "نسخة Wine الخاصة بـ Steam", "Steam لنظام Windows", "download", "tool"),
    "wine-redist": ("tools", "مكونات Microsoft مفكوكة", "ألعاب Windows", "download", "tool"),
    "graphics": ("tools", "طرق الرسوميات", "ألعاب Windows", "download", "tool"),
    "dxvk": ("tools", "طريقة الرسوميات DXVK", "ألعاب Windows", "download", "tool"),
    "ollama": ("tools", "الترجمة على الجهاز", "الترجمة الذكية", "download", "tool"),
    "tesseract": ("tools", "قارئ نص الشاشة", "ترجمة الشاشة", "download", "tool"),
    "rapidocr": ("tools", "قارئ نص الشاشة", "ترجمة الشاشة", "download", "tool"),
    "tools": ("tools", "أدوات مقاطع YouTube", "مقاطع الألعاب", "download", "tool"),
    "steamcmd": ("tools", "أداة تنزيل ألعاب Steam", "Steam", "download", "tool"),
    "epic": ("tools", "أداة Epic Games ودخولها", "ألعاب Epic Games", "no", "never"),
    "amazon": ("tools", "مكونات ألعاب Amazon Games", "ألعاب Amazon Games", "download", "tool"),
    # مؤقت
    "kept_trash.json": ("other", "ما نُقل إلى مجلد محفوظ لأن قرصه بلا سلة", "تنظيف التخزين", "no", "never"),
    "removing": ("tools", "مجلدات تُحذف الآن، أو بقيت من حذف لم يكتمل", "تنظيف التخزين", "self", "temp"),
    "downloads": ("downloads", "مثبّتات الأدوات وأجزاء تنزيلها", "تثبيت الأدوات", "download", "temp"),
    "tmp_fonts*": ("tools", "خطوط جاهزة لألعاب Unity", "تعريب ألعاب Unity", "download", "temp"),
    "store_art": ("media", "صور المتاجر", "المتاجر", "download", "temp"),
    "sgdb_thumbs": ("media", "صور اختيار الغلاف", "اختيار الغلاف", "download", "temp"),
    "web": ("web", "المتصفح المدمج: مؤقته مجلد cache، ودخول المواقع في storage ولا يُمس", "المتاجر والدردشة", "self", "temp"),
    "logs": ("logs", "سجلات البرنامج والألعاب", "الإبلاغ عن مشكلة", "no", "temp"),
    "outbox": ("logs", "تقارير تنتظر الإرسال، ونسخ ما أُرسل شهراً", "الإبلاغ عن مشكلة", "no", "never"),
    "reports": ("logs", "التقارير المحفوظة", "الإبلاغ عن مشكلة", "no", "temp"),
    "shops": ("media", "قوائم المتاجر", "المتاجر", "download", "temp"),
    "steam-art*": ("media", "صور البرنامج في Steam", "مكتبة Steam", "download", "temp"),
    "store_owned_*.json": ("other", "ألعاب الحساب", "المكتبة", "self", "temp"),
    "itch_owned.json": ("other", "ألعاب حساب itch.io", "المكتبة", "self", "temp"),
    "epic_catalog.json": ("other", "بيانات ألعاب Epic Games", "المكتبة", "self", "temp"),
    "patch_index.json": ("other", "دليل الباتشات الرسمية", "صفحة اللعبة", "download", "temp"),
    # البرنامج نفسه
    "desc_ar": ("app", "أوصاف الألعاب مترجمة", "صفحة اللعبة", "self", "never"),
    "app": ("app", "البرنامج المثبت والإصدار السابق للرجوع", "البرنامج", "no", "never"),
    "fonts": ("app", "خطوط البرنامج والتعريب", "الواجهة والتعريب", "download", "never"),
    "sounds": ("app", "أصوات الواجهة", "الواجهة", "self", "never"),
    "icons": ("app", "أيقونة البرنامج", "الواجهة", "self", "never"),
    "shortcut-icons": ("app", "أيقونات اختصارات الألعاب", "اختصارات الألعاب", "self", "never"),
    "*.svg": ("app", "رسوم الواجهة", "الواجهة", "self", "never"),
    "fixed_files.json": ("app", "ما صُحّح من ترجمات محفوظة", "الترجمة", "self", "never"),
    "label_checked.json": ("app", "ما فُحص من أسماء", "الترجمة", "self", "never"),
    "mac_bundle.txt": ("app", "مكان التطبيق", "التحديث", "self", "never"),
    "restart.flag": ("app", "علامة إعادة التشغيل", "التحديث", "self", "never"),
}
# ما تعرضه الصفحة للتنظيف (الاسم، السبب). المؤقت محدد مسبقاً ويُحذف مباشرة؛ وما في STORAGE_ASK غير محدد
STORAGE_CLEAN = {
    "media": ("الصور والمقاطع المؤقتة", "تُنزَّل من جديد عند فتح صفحة اللعبة. الأغلفة التي اخترتها تبقى"),
    "art": ("صور المتاجر", "تُنزَّل من جديد عند فتح المتجر"),
    "web": ("مؤقت المتصفح المدمج", "يعود وحده عند فتح المتاجر. دخولك إلى المواقع يبقى"),
    "profiles": ("مؤقت الألعاب المشغّلة بالمتصفح", "تبنيه اللعبة وحدها حين تشغّلها. حفظها يبقى"),
    "fonts": ("خطوط Unity الجاهزة", "تُنزَّل من جديد حين تحتاجها لعبة تعرّبها"),
    "downloads": ("ملفات التنزيل", "مثبّتات أدوات استُخدمت. ما يُنزَّل الآن أو لم يكتمل يبقى"),
    "tools": ("أدوات تشغيل لا تحتاجها لعبة", "تعود بالتنزيل إن احتاجتها لعبة"),
    "logs": ("السجلات والتقارير القديمة", "ما مضى عليه أكثر من 7 أيام"),
    "archives": ("ملفات الألعاب المنزّلة", "لا تحتاجه اللعبة لتعمل، ويفيد إعادة التثبيت بلا إنترنت. بعد حذفه تحتاج إعادة التثبيت تنزيلاً جديداً"),
    "patches": ("نسخ باتشات مركّبة", "الباتش مركّب في اللعبة. تلزم نسخته إن أعدت تثبيت اللعبة أو مسحه تحديثها، وبعد حذفها تنزّله بيدك"),
    "dupes": ("نسخ ألعاب مكررة", "تركها مثبّت اللعبة، واللعبة تعمل من مجلدها. يُنقل المطابق لها وحده، وما يختلف عنها، كالحفظ، يبقى"),
    "envs": ("بيئات Windows لألعاب محذوفة", "لعبتها لم تعد على جهازك. حفظها يُنقل أولاً إلى محفوظات البرنامج، ويرجع وحده إن ثبّتّ اللعبة"),
    "kept": ("محفوظ على قرص بلا سلة", "الحذف الآن نهائي"),
    "orphans": ("باتشات ألعاب محذوفة", "نسخة محفوظة من الباتش، واللعبة لم تعد على جهازك. إن ثبّتّها من جديد يلزمك تنزيله بيدك"),
}
STORAGE_ASK = ("archives", "orphans", "patches", "dupes", "envs", "kept")  # لا يُحذف إلا ما اختاره اللاعب بنداً بنداً، ويذهب إلى سلة المحذوفات
_PARTIAL = (".part", ".part.json", ".part.json.tmp", ".ytdl", ".tmp", ".crdownload")


def storage_entry(name):
    """سطر ملف أو مجلد من مجلد البيانات في STORAGE_DIRS، أو None إن لم يصنعه البرنامج."""
    import fnmatch
    if name in STORAGE_DIRS:
        return STORAGE_DIRS[name]
    return next((v for k, v in STORAGE_DIRS.items() if "*" in k and fnmatch.fnmatchcase(name, k)), None)


# ---------------- الحجم الصادق: ما سيتحرر فعلاً لا الحجم الظاهر ----------------
# بيئات الألعاب على macOS نسخ تتشارك المساحة مع أصلها (cp -c)، والروابط الصلبة كذلك: حذف نسخة وحدها لا يحرر المشترك.
_APFS = {}
_APFS_LOCK = threading.Lock()


def _apfs_info(path):
    """(الحجم الخاص بالملف وحده، رقم عائلة النسخ، عدد أفرادها) من نظام ملفات macOS، أو None."""
    import ctypes
    import struct
    with _APFS_LOCK:  # فحص الصفحة والتنظيف خيطان
        if not _APFS:
            class AttrList(ctypes.Structure):
                _fields_ = [("n", ctypes.c_ushort), ("r", ctypes.c_ushort)] + [(x, ctypes.c_uint32) for x in "cvdfk"]
            _APFS.update(lib=ctypes.CDLL(None, use_errno=True),
                         want=AttrList(5, 0, 0, 0, 0, 0, 0x8 | 0x100 | 0x1000))  # PRIVATESIZE | CLONEID | CLONE_REFCNT
    buf = ctypes.create_string_buffer(64)
    try:
        if _APFS["lib"].getattrlist(os.fsencode(path), ctypes.byref(_APFS["want"]), buf, 64, 0x21) != 0:  # NOFOLLOW | EXTENDED
            return None
    except (AttributeError, OSError, ValueError):
        return None
    return struct.unpack_from("<qQI", buf.raw, 4)


def _disk_alloc(path, st):
    """المحجوز على القرص لملف."""
    if os.name != "nt":
        return st.st_blocks * 512 or (0 if sys.platform == "darwin" else min(st.st_size, 4096))
    if getattr(st, "st_file_attributes", 0) & 0xA00:  # مضغوط أو متفرّق
        import ctypes
        high = ctypes.c_ulong(0)
        f = ctypes.windll.kernel32.GetCompressedFileSizeW
        f.restype = ctypes.c_ulong
        low = f(ctypes.c_wchar_p(path), ctypes.byref(high))
        if low != 0xFFFFFFFF or not ctypes.GetLastError():
            return (high.value << 32) + low
    return -(-st.st_size // 4096) * 4096


def disk_row(path):
    """(المحجوز، الخاص به وحده، عائلة المشاركة أو None، عدد أفرادها)، أو None لاختصار أو ملف لا يُقرأ."""
    import stat
    try:
        st = os.lstat(path)
        if not stat.S_ISREG(st.st_mode):
            return None
        n = _disk_alloc(path, st)
        if st.st_nlink > 1:
            return n, 0, ("link", st.st_dev, st.st_ino), st.st_nlink
    except OSError:
        return None
    a = _apfs_info(path) if sys.platform == "darwin" else None
    if a and a[2] > 1:
        return n, a[0], ("clone", st.st_dev, a[1]), a[2]
    return n, n, None, 1


def _disk_files(path, stop=None):
    """كل ملفات مجلد (أو الملف نفسه) بلا تتبّع الاختصارات: داخل بيئة Windows تشير إلى Documents وDownloads الحقيقيين."""
    if os.path.isfile(path) and not os.path.islink(path):
        yield path
        return
    if os.path.islink(path):
        return
    for dp, ds, fs in os.walk(path):
        if stop is not None and stop():
            return
        ds[:] = [d for d in ds if not os.path.islink(os.path.join(dp, d))]
        for f in fs:
            yield os.path.join(dp, f)


STORAGE_HOLD = [None]  # دالة تضعها الواجهة: هل تعمل لعبة الآن؟ الفحص يقف حتى تُغلق


def storage_breathe(stop):
    """بين دفعات الفحص: يترك المعالج لحظة، ويقف كله ما دامت لعبة تعمل. للفحص وحده (له stop)، لا للتنظيف الذي طلبه اللاعب."""
    time.sleep(0.002)
    while stop is not None and STORAGE_HOLD[0] is not None and STORAGE_HOLD[0]() and not stop():
        time.sleep(0.3)


def disk_rows(path, stop=None):
    """disk_row لكل ملفات المجلد."""
    out = []
    for i, f in enumerate(_disk_files(path, stop), 1):
        r = disk_row(f)
        if r:
            out.append(r)
        if i % 400 == 0:
            storage_breathe(stop)
    return out


def disk_freed(rows):
    """كم يتحرر بحذف هذه الملفات معاً: المشترك يُحسب مرة واحدة، ولا يُحسب إن بقي فرد من عائلته خارجها."""
    total, fam = 0, {}
    for r in rows:
        if r[2] is None or r[3] <= 1:
            total += r[1]
        else:
            fam.setdefault(r[2], []).append(r)
    for v in fam.values():
        total += sum(r[1] for r in v)
        if len(v) >= v[0][3]:
            total += max(r[0] - r[1] for r in v)
    return total


def disk_shares(path):
    """هل يتشارك نظام ملفات هذا المكان المساحة بين الملفات دون أن نستطيع قياسها؟ فالحجم عندها تقديري."""
    if sys.platform == "darwin":
        return False  # نقيسها
    if os.name == "nt":
        try:
            import ctypes
            name = ctypes.create_unicode_buffer(64)
            drive = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
            ok = ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(drive), None, 0, None, None, None, name, 64)
            return bool(ok) and name.value.upper() == "REFS"
        except Exception:  # noqa
            return False
    best = ("", "")
    try:
        with open("/proc/self/mounts", encoding="utf-8", errors="replace") as f:
            for ln in f:
                x = ln.split()
                m = x[1].replace("\\040", " ") if len(x) > 2 else ""
                if m and (os.path.realpath(path) + os.sep).startswith(m.rstrip("/") + "/") and len(m) >= len(best[0]):
                    best = (m, x[2])
    except OSError:
        pass
    return best[1] in ("btrfs", "xfs", "zfs", "bcachefs")


def dir_size(path, stop=None):
    """الحجم الظاهر لمجلد بالبايت (بدون تتبّع الاختصارات): كم يأخذ نسخه أو تنزيله. لما يتحرر: disk_freed."""
    total = 0
    for f in _disk_files(path, stop):
        try:
            if not os.path.islink(f):
                total += os.path.getsize(f)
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
    """ما يأخذه التعريب من لعبة واحدة: {backup, work, memory, total}، بما سيتحرر فعلاً."""
    root = entry.get("path") or ""
    dirs = _game_arabizer_dirs(root)
    r = {k: disk_freed([x for d in v for x in disk_rows(d, stop)]) for k, v in dirs.items()}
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
    """حساب المساحة كلها بما سيتحرر فعلاً: {"kinds": {نوع: بايت}، "total"، "games": [{path,name,backup,work,memory,total}]،
    "items": ما يمكن تنظيفه (storage_items)، "clean": {نوع التنظيف: بايت}، "unknown": [(اسم، بايت)] لما لم يصنعه البرنامج، "estimated": الأحجام تقديرية، "free": المساحة الحرة}."""
    kinds = {k: 0 for k, _n, _c in STORAGE_KINDS}
    games, rows, unknown = [], {k: [] for k in kinds}, []
    for e in lib_load():
        storage_breathe(stop)
        if stop is not None and stop():
            break
        if not e.get("path") or not os.path.isdir(e["path"]):
            continue
        g = storage_game(e, stop)
        if g["total"] <= 0:
            continue
        g.update(path=e["path"], name=e.get("name") or os.path.basename(e["path"]))
        games.append(g)
        for k in ("backup", "work"):  # ذاكرة اللعبة داخل مجلد البيانات، فتُحسب معه
            kinds[k] += g[k]
    games.sort(key=lambda g: -g["total"])
    if os.path.isdir(CACHE_DIR):
        for n in sorted(os.listdir(CACHE_DIR)):
            if stop is not None and stop():
                break
            e, got = storage_entry(n), disk_rows(os.path.join(CACHE_DIR, n), stop)
            rows[e[0] if e else "other"] += got
            if e is None and got:
                unknown.append((n, disk_freed(got)))
    for k, v in rows.items():
        kinds[k] += disk_freed(v)
    items = storage_items(stop)
    clean = {k: sum(x["size"] for x in items if x["kind"] == k) for k in STORAGE_CLEAN}
    return {"kinds": kinds, "total": sum(kinds.values()), "games": games, "items": items, "clean": clean,
            "unknown": sorted(unknown, key=lambda x: -x[1]), "estimated": disk_shares(CACHE_DIR), "free": disk_free(CACHE_DIR)}


# ---------------- التنظيف ----------------
def _clean_targets(kind, stop=None):
    if kind == "media":
        return [os.path.join(COVER_DIR, "media")]
    if kind == "art":
        return [os.path.join(CACHE_DIR, "sgdb_thumbs"), os.path.join(CACHE_DIR, "store_art")]
    if kind == "web":  # بجانبها storage: دخول المواقع، لا يُمس
        return [os.path.join(CACHE_DIR, "web", "cache"), os.path.join(CACHE_DIR, "web", "steam-chat", "cache")]
    if kind == "profiles":
        return profile_temp_dirs()
    if kind == "fonts":
        import glob
        return glob.glob(os.path.join(glob.escape(CACHE_DIR), "tmp_fonts*"))
    if kind == "downloads":
        return [os.path.join(CACHE_DIR, "downloads"), tools_remove_dir()]
    if kind == "logs":
        return [os.path.join(CACHE_DIR, "logs"), os.path.join(CACHE_DIR, "reports")]
    if kind == "tools":
        return [p for _t, _v, p in tools_unused(stop)]
    return []


def _clean_keep(kind, path, now):
    """ملف لا يُنظَّف الآن: تنزيل جارٍ أو لم يكتمل، أو مثبّت نزل للتو وقد يُفك الآن، أو سجل حديث."""
    try:
        age = now - os.path.getmtime(path)
    except OSError:
        return True
    if kind in ("logs", "downloads", "media") and path.lower().endswith(_PARTIAL):
        return age < 7 * 86400
    return age < {"logs": 7 * 86400, "downloads": 3600}.get(kind, float("-inf"))


def storage_is_busy(path, busy):
    return any(path == b or path.startswith(b + os.sep) for b in busy)


def storage_clean_list(kind, now=None, busy=(), stop=None):
    """ما سيحذفه تنظيف هذا النوع الآن: [{path، name، files، size}]، وsize ما سيتحرر فعلاً. لا يحذف شيئاً.
    busy: مجلدات قيد الاستعمال الآن (متصفح مفتوح، تعريب جارٍ)."""
    if kind not in STORAGE_CLEAN:
        return []
    now, out = now or time.time(), []
    if kind in STORAGE_ASK:
        return [x for x in storage_ask_items(stop, (kind,)) if not storage_is_busy(x["path"], busy)]
    for d in _clean_targets(kind, stop):
        if storage_is_busy(d, busy) or not os.path.isdir(d) or os.path.islink(d):
            continue
        files = [(f, disk_row(f)) for f in _disk_files(d) if not _clean_keep(kind, f, now)]
        files = [(f, r) for f, r in files if r]
        if files:
            out.append({"path": d, "name": os.path.basename(d), "files": [f for f, _r in files],
                        "size": disk_freed([r for _f, r in files])})
    return out


def patch_copies_game(d):
    """اسم اللعبة التي حُفظت لها نسخ الباتشات في هذا المجلد (من سجل أي نسخة)."""
    for m in _patch_copy_metas(d):
        if m.get("game"):
            return m["game"]
    return ""


def _patch_copy_metas(d):
    out = []
    for n in sorted(os.listdir(d)):
        if n.endswith(".json"):
            try:
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    m = json.load(f)
                if isinstance(m, dict):
                    out.append(m)
            except (OSError, ValueError):
                pass
    return out


def storage_orphan_patch_copies():
    """مجلدات patch_copies لألعاب لم تعد على الجهاز (المفتاح tr_game_key: رقم Steam أو الاسم المبسّط). لعبة أزيلت من المكتبة
    وملفاتها باقية، أو على قرص غير موصول، ليست محذوفة. وإن لم نعرف كل الألعاب لا نقترح شيئاً."""
    d = os.path.join(CACHE_DIR, "patch_copies")
    lib = lib_load()
    if not os.path.isdir(d) or not lib:  # مكتبة فارغة أو تالفة
        return []
    keys, here = set(), set()
    try:
        cfg = load_cfg()
        for e in lib:
            if e.get("path"):
                keys.add(tr_game_key(e["path"]))
        saved = cfg.get("lib_removed_keys") or {}
        for p in set(cfg.get("lib_removed") or []) | set(saved):
            if os.path.exists(p) or not os.path.isdir(os.path.dirname(p)):
                here.add(p)
                keys.update(k for k in (saved.get(p), tr_game_key(p)) if k)
        for k, p in store_installed_map().items():  # مثبتة من منصتها وليست في المكتبة
            here.add(p)
            keys.update(("steam-" + k[6:] if k.startswith("steam:") else tr_game_key(p), tr_game_key(p)))
        for j in dl_jobs():
            if j.get("status") != "done" or os.path.isdir(j.get("dest") or ""):
                keys.add(_name_key(j.get("title") or ""))
    except Exception:  # noqa
        return []
    out = []
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n)
        if n in keys or not os.path.isdir(p):
            continue
        samples = [m for m in _patch_copy_metas(p) if m.get("sample")]
        if not any(patch_copy_installed(g, m) for g in here if os.path.isdir(g) for m in samples):
            out.append(p)
    return out


def storage_clean(kind, now=None, busy=(), only=None, info=None):
    """ينظّف نوعاً من STORAGE_CLEAN ويعيد ما تحرر من القرص بالبايت (ولما في STORAGE_ASK: حجم ما نُقل إلى سلة المحذوفات، ولا
    يتحرر حتى تُفرغ). only: هذه المجلدات وحدها من بنود النوع.
    info["kept"]: المجلد الذي حُفظ فيه ما نُقل من قرص بلا سلة.
    القائمة تُحسب من جديد لحظة الحذف: ما صار قيد الاستعمال بعد عرضها لا يُحذف."""
    import shutil
    done = 0
    for x in storage_clean_list(kind, now, busy):
        d = x["path"]
        if only is not None and d not in only:
            continue
        if kind in STORAGE_ASK:  # لا تعود وحدها: إلى السلة، وإن تعذرت السلة لا يُحذف شيء
            done += storage_clean_ask(x, {} if info is None else info)
            continue
        if kind == "tools":
            done += x["size"] if storage_drop_dir(d) else 0
            continue
        if kind == "fonts":  # المجلد كله أو لا شيء: بقاؤه ناقصاً يمنع تنزيل الخطوط ثانية
            gone = d if d.endswith(".del") else d + ".del"
            try:
                if gone != d:
                    os.replace(d, gone)
            except OSError:
                continue
            shutil.rmtree(gone, ignore_errors=True)
            left = disk_freed(disk_rows(gone)) if os.path.isdir(gone) else 0  # ملف مفتوح على Windows: يُنظَّف المرة القادمة
            done += max(0, x["size"] - left)
            continue
        rows = []
        for f in x["files"]:
            r = disk_row(f)
            try:
                os.remove(f)
                rows.append(r)
            except OSError:
                pass
        done += x["size"] if len(rows) == len(x["files"]) else disk_freed([r for r in rows if r])
        for dp, _ds, _fs in os.walk(d, topdown=False):
            if dp != d:
                try:
                    os.rmdir(dp)  # يُحذف المجلد إن صار فارغاً فقط
                except OSError:
                    pass
    return done
