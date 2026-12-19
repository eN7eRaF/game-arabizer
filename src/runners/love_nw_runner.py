# @arabizer-part indent=0
# ================= ألعاب ويندوز بلا نسخة ماك: LÖVE وتطبيقات NW.js (Construct / Tyrano / HTML5) بلا Wine =================
# LÖVE: اللعبة أرشيف zip (‎.love‎) ملصق بآخر love.exe؛ نسخة LÖVE الرسمية للماك تشغّل الأرشيف نفسه.
# NW.js: كود اللعبة HTML/JavaScript داخل package.nw أو ملصق بآخر ملف التشغيل؛ NW.js للماك (الموجود أصلاً
# لألعاب RPG Maker) يشغّله. يُستخرج الأرشيف لنسخة في ~/.game_arabizer، وتُجدَّد كلما تغيّر الملف الأصلي
# (بعد التعريب مثلاً)، فلا يُكتب شيء في مجلد اللعبة.
LOVE_RELEASES = "https://github.com/love2d/love/releases/download/"
# الإصدار ← (اسم الملف، بصمة SHA-256): لا نشغّل محركاً نُزّل إن لم تطابق بصمته
LOVE_MAC_BUILDS = {
    "11.5": ("love-11.5-macos.zip", "6795bb3a1656af6a2fdfe741e150787b481886d3a280327a261a3fdded586913"),
    "0.10.2": ("love-0.10.2-macosx-x64.zip", "88c6f96791978e72100122949c71d60fabd072aa86b43be11aa3b6d50c791561"),
    "0.9.2": ("love-0.9.2-macosx-x64.zip", "a1c76e0bdafbfc596c0001dae9009a683a7e4a0a042c25cb29d95c11e051c4e4"),
}


def _zip_names(path):
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            return z.namelist()
    except (OSError, zipfile.BadZipFile, ValueError):
        return []


def love_version(src):
    """إصدار LÖVE الذي بُنيت به اللعبة (من t.version في conf.lua) مقرّباً لنسخة ماك متاحة."""
    import zipfile
    txt = ""
    try:
        if os.path.isdir(src):
            with open(os.path.join(src, "conf.lua"), encoding="utf-8", errors="replace") as f:
                txt = f.read()
        else:
            with zipfile.ZipFile(src) as z:
                if "conf.lua" in z.namelist():
                    txt = z.read("conf.lua").decode("utf-8", "replace")
    except (OSError, zipfile.BadZipFile, ValueError, KeyError):
        pass
    m = re.search(r"""\.version\s*=\s*["']([\d.]+)""", txt)
    v = m.group(1) if m else "11"
    if v.startswith("0.9"):
        return "0.9.2"
    if v.startswith("0.10"):
        return "0.10.2"
    return "11.5"


def love_native_plan(root, exes=None):
    """(مصدر اللعبة، إصدار LÖVE) للعبة LÖVE بنسخة ويندوز: ‎.love‎ بجانبها، أو مدمجة في ‎.exe‎ مع love.dll."""
    try:
        names = os.listdir(root)
    except OSError:
        return None
    for n in sorted(names):
        p = os.path.join(root, n)
        if n.lower().endswith(".love") and "main.lua" in _zip_names(p):
            return p, love_version(p)
    if "love.dll" not in [n.lower() for n in names]:
        return None
    for e in exes if exes is not None else [os.path.join(root, n) for n in names if n.lower().endswith(".exe")]:
        if "main.lua" in _zip_names(e):
            return e, love_version(e)
    return None


def _cache_copy(src, kind):
    """مجلد/ملف في ~/.game_arabizer/<kind>/ خاص بهذا الأصل، ومعه وقت تعديل الأصل لمعرفة هل تغيّر."""
    import hashlib
    key = os.path.abspath(src)
    slug = re.sub(r"[^\w.-]+", "_", os.path.basename(os.path.dirname(key)) or "game")[:40]
    return os.path.join(CACHE_DIR, kind, "%s-%s" % (slug, hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]))


def love_game_file(src):
    """ما يُعطى لـ LÖVE: ‎.love‎ أو المجلد كما هو، أما ‎.exe‎ فنعيد كتابة أرشيفه إلى ‎.love‎ مستقل (يُجدَّد إن تغيّر)."""
    import zipfile
    if not src.lower().endswith(".exe"):
        return src
    out = _cache_copy(src, "love_games") + ".love"
    if os.path.isfile(out) and os.path.getmtime(out) >= os.path.getmtime(src):
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for i in zin.infolist():
            if not i.is_dir():
                zout.writestr(i.filename, zin.read(i))
    os.replace(tmp, out)
    return out


def love_home():
    return os.path.join(CACHE_DIR, "love")


def find_love(ver):
    exe = os.path.join(love_home(), ver, "love.app", "Contents", "MacOS", "love")
    return exe if os.path.isfile(exe) else None


def install_love(ver, progress=None, step=print):
    """يحمّل LÖVE الرسمي للماك بالإصدار الذي تحتاجه اللعبة (مرة واحدة، 5 إلى 11 ميغابايت) ويتحقق من بصمته."""
    import hashlib
    import shutil
    name, sha = LOVE_MAC_BUILDS[ver]
    step("⏳ تحميل LÖVE %s (مرة واحدة لكل الألعاب بهذا الإصدار)..." % ver)
    arc = download(LOVE_RELEASES + "%s/%s" % (ver, name), os.path.join(CACHE_DIR, "downloads", name), progress)
    h = hashlib.sha256()
    with open(arc, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    if h.hexdigest() != sha:
        os.remove(arc)
        raise RuntimeError("ملف LÖVE المحمّل لا يطابق النسخة الرسمية؛ لم يُشغَّل")
    step("⏳ فك الضغط...")
    d = os.path.join(love_home(), ver)
    shutil.rmtree(d, ignore_errors=True)
    _unzip_to(arc, d)
    exe = find_love(ver)
    if not exe:
        raise RuntimeError("لم أجد LÖVE بعد فك الضغط")
    os.chmod(exe, os.stat(exe).st_mode | 0o111)
    try:
        os.remove(arc)
    except OSError:
        pass
    return exe


def run_love(src, exe):
    import subprocess
    root = os.path.dirname(os.path.abspath(src))
    game = love_game_file(src)
    logp = os.path.join(CACHE_DIR, "logs", "love_%s.log" % re.sub(r"\W+", "_", os.path.basename(root))[:60])
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    lf = open(logp, "w", encoding="utf-8", errors="replace")
    lf.write("$ %s %s\n" % (exe, game))
    lf.flush()
    p = subprocess.Popen([exe, game], cwd=root, stdout=lf, stderr=subprocess.STDOUT)
    p.arabizer_log = logp
    p.arabizer_native = True
    return p


def nw_native_plan(root, exes=None, unpack=True):
    """تطبيق NW.js لويندوز (Construct / Tyrano / HTML5): مجلد فيه package.json يشغّله NW.js للماك.
    المصدر: مجلد package.nw، أو أرشيف package.nw، أو أرشيف ملصق بآخر ملف التشغيل. يعيد مجلد التشغيل أو None.
    unpack=False للفحص فقط (الواجهة): يعيد مسار الأرشيف بلا فك."""
    try:
        names = os.listdir(root)
    except OSError:
        return None
    low = [n.lower() for n in names]
    if "nw.dll" not in low and "nw_elf.dll" not in low:
        return None  # ليست لعبة NW.js
    pnw = os.path.join(root, "package.nw")
    if os.path.isdir(pnw) and os.path.isfile(os.path.join(pnw, "package.json")):
        return pnw
    srcs = [pnw] if os.path.isfile(pnw) else []
    srcs += exes if exes is not None else [os.path.join(root, n) for n in names if n.lower().endswith(".exe")]
    for s in srcs:
        if "package.json" in _zip_names(s):
            return nw_unpacked(s) if unpack else s
    return None


def nw_unpacked(src):
    """يفك أرشيف التطبيق إلى نسخة في ~/.game_arabizer/nw_apps/ (من جديد إن تغيّر الأصل بعد آخر فك)."""
    import shutil
    d = _cache_copy(src, "nw_apps")
    stamp = os.path.join(d, ".arabizer_src_mtime")
    try:
        with open(stamp, encoding="utf-8") as f:
            if float(f.read().strip()) >= os.path.getmtime(src):
                return d
    except (OSError, ValueError):
        pass
    shutil.rmtree(d, ignore_errors=True)
    safe_extract(src, d)
    with open(stamp, "w", encoding="utf-8") as f:
        f.write(repr(os.path.getmtime(src)))
    return d
