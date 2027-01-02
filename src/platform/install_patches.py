# @arabizer-part indent=0
# =====================================================================
# 8b) التثبيت التلقائي للإضافات + الخطوط العربية + الترجمة المباشرة أثناء اللعب
# =====================================================================
CACHE_DIR = os.path.join(os.path.expanduser("~"), ".game_arabizer")
LIVE_PORT = 47811

BEPINEX5_URL = "https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.5/BepInEx_%s_5.4.23.5.zip"
BEPINEX6_URL = ("https://builds.bepinex.dev/projects/bepinex_be/793/"
                "BepInEx-Unity.IL2CPP-win-%s-6.0.0-be.793%%2Bdbc82f0.zip")
XUNITY_URL = "https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.6.3.1/XUnity.AutoTranslator-BepInEx-5.6.3.1.zip"
XUNITY_IL2CPP_URL = ("https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.6.3.1/"
                     "XUnity.AutoTranslator-BepInEx-IL2CPP-5.6.3.1.zip")
# مكتبات Mono و Unity الكاملة لكل إصدار (ينشرها مشروع BepInEx) للألعاب التي قُصّت مكتباتها
UNSTRIPPED_URLS = ("https://unity.bepinex.dev/corlibs/%s.zip", "https://unity.bepinex.dev/libraries/%s.zip")
UNSTRIPPED_DIR = "unstripped"  # داخل BepInEx/
TMP_FONTS_URL = "https://github.com/bbepis/XUnity.AutoTranslator/releases/download/v5.5.0/TMP_Font_AssetBundles_2025-12-08.7z"
ARABIC_FONT_URL = "https://notofonts.github.io/arabic/fonts/NotoSansArabic/full/ttf/NotoSansArabic-Regular.ttf"
ARABIC_FONT_NAME = "NotoSansArabic-Regular.ttf"
# خط عربي + لاتيني كامل لداخل الألعاب (Ren'Py)
GAME_FONTS = [
    ("https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexsansarabic/IBMPlexSansArabic-Regular.ttf",
     "IBMPlexSansArabic-Regular.ttf", "arabizer_font.ttf"),
    ("https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexsansarabic/IBMPlexSansArabic-Bold.ttf",
     "IBMPlexSansArabic-Bold.ttf", "arabizer_font_bold.ttf"),
]
AR_RANGES = "U+0600-06FF, U+0750-077F, U+08A0-08FF, U+FB50-FDFF, U+FE70-FEFF, U+202D"


def _cached(url, name, log=print, progress=None):
    p = os.path.join(CACHE_DIR, "downloads", name)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return p
    log("تنزيل %s ..." % name)
    return download(url, p, progress)


# ---------------- تركيب الباتشات (محتوى إضافي يأتي في ملف مضغوط مستقل) ----------------
PATCH_EXTS = (".zip", ".7z", ".rar", ".exe", ".rpa", ".rpy", ".rpyc")
# باتش من ملف واحد يوضع كما هو (أرشيف Ren'Py أو سكربت) بلا فك
PATCH_SINGLE = (".rpa", ".rpy", ".rpyc")
_PATCH_DOC = re.compile(r"(?i)(^|/)(read[ _-]?me|changelog|change[ _-]?log|credits|licen[cs]e|install(ation)?)[^/]*\.(txt|md|html?|rtf|pdf)$")
_VER_RE = re.compile(r"(?<![\d.])(\d+\.\d+(?:\.\d+){0,2})(?![\d.])")
PATCH_SKIP = re.compile(r"(^|/)(__MACOSX|\.DS_Store|Thumbs\.db|desktop\.ini|\._[^/]*)(/|$)", re.I)


def patch_store(root):
    """نسخ الملفات التي استبدلها الباتش تُحفظ خارج مجلد اللعبة (لا تختلط بملفاتها ولا يقرأها المترجم)."""
    import hashlib
    h = hashlib.md5(os.path.abspath(root).encode("utf-8")).hexdigest()[:12]
    return os.path.join(CACHE_DIR, "patches", h)


# ---------------- باتشات بصيغة ‎.exe‎ ----------------
# ثلاثة أنواع: أرشيف يفك نفسه (zip / 7z / rar)، برنامج تثبيت (NSIS / Inno Setup)، أو برنامج يعدّل ملفات اللعبة بنفسه.
# الأولان تُستخرج ملفاتهما وتُركّب كأي باتش (تمكن إزالتها)، والثالث يُشغَّل (Proton / Wine / CrossOver …).
_EXE_SIGS = ((b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!\x1a\x07\x01\x00", "rar"), (b"Rar!\x1a\x07\x00", "rar"),
             (b"\xef\xbe\xad\xdeNullsoftInst", "nsis"), (b"Inno Setup Setup Data", "inno"), (b"Inno Setup", "inno"))


class PatchNeedsRun(Exception):
    """الباتش برنامج لا أرشيف: لا يُستخرج، بل يُشغَّل على مجلد اللعبة."""

    def __init__(self, path, kind):
        super().__init__(kind)
        self.path, self.kind = path, kind


def exe_patch_kind(path):
    """نوع باتش ‎.exe‎: (النوع، موضع بداية الأرشيف داخله). النوع: zip / 7z / rar / nsis / inno / program."""
    import zipfile
    try:
        if zipfile.is_zipfile(path):
            return "zip", 0
        with open(path, "rb") as f:
            head = f.read(16 << 20)  # أرشيف الفك الذاتي يأتي بعد برنامج صغير في بداية الملف
    except OSError:
        return "program", 0
    if head[:2] != b"MZ":
        return "program", 0
    hits = [(head.find(sig, 2), kind) for sig, kind in _EXE_SIGS]
    hits = [h for h in hits if h[0] > 0]
    return (min(hits)[1], min(hits)[0]) if hits else ("program", 0)


def nsis_app_packages(path):
    """أرشيفات 7z المضمّنة كما هي داخل مثبّت NSIS: [(الموضع، الطول)]. مثبّتات electron-builder تحمل اللعبة هكذا
    (‎app-64.7z‎، ومعه ‎app-32.7z‎ إن بُنيت للمعماريتين) بلا ضغط فوقها، فتُستخرج بلا تشغيل المثبّت.
    الأرشيف يُعرف بترويسته: التوقيع، ومجموع تحقق الترويسة، وطول يقع داخل الملف (توقيع عارض في البيانات لا يكفي)."""
    import struct
    import zlib
    sig = b"7z\xbc\xaf\x27\x1c"
    out = []
    try:
        total = os.path.getsize(path)
        with open(path, "rb") as f:
            if f.read(2) != b"MZ":
                return []
            pos, keep = 0, b""
            f.seek(0)
            while True:
                chunk = f.read(8 << 20)
                if not chunk:
                    break
                buf = keep + chunk
                base = pos - len(keep)
                i = buf.find(sig)
                while i >= 0:
                    off = base + i
                    if not out or off >= out[-1][0] + out[-1][1]:  # ليس داخل أرشيف وُجد
                        here = f.tell()
                        f.seek(off)
                        head = f.read(32)
                        f.seek(here)
                        if len(head) == 32:
                            crc, nxt, size, _ = struct.unpack("<IQQI", head[8:32])
                            length = 32 + nxt + size
                            if zlib.crc32(head[12:32]) & 0xffffffff == crc and size and off + length <= total:
                                out.append((off, length))
                    i = buf.find(sig, i + 1)
                pos += len(chunk)
                keep = buf[-5:]
                if out and pos < out[-1][0] + out[-1][1]:  # تخطَّ محتوى الأرشيف نفسه
                    pos = out[-1][0] + out[-1][1]
                    f.seek(pos)
                    keep = b""
    except OSError:
        return []
    return out


def _run_tools(cmds):
    import shutil
    import subprocess
    for cmd in cmds:
        if shutil.which(cmd[0]):
            try:
                if subprocess.run(cmd, capture_output=True, timeout=1800).returncode == 0:
                    return True
            except Exception:  # noqa
                pass
    return False


def _exe_slice(path, off, ext):
    """الأرشيف المضمّن في ملف التشغيل كملف مستقل (من موضع توقيعه إلى النهاية)."""
    import shutil
    import tempfile
    fd, out = tempfile.mkstemp(prefix="arabizer_sfx_", suffix=ext)
    with os.fdopen(fd, "wb") as o, open(path, "rb") as f:
        f.seek(off)
        shutil.copyfileobj(f, o, 1 << 20)
    return out


def _unpack_exe(path, tmp, log=print):
    kind, off = exe_patch_kind(path)
    log("باتش exe: %s" % kind)
    if kind == "zip":
        return "zip"
    if kind in ("7z", "rar"):
        part = _exe_slice(path, off, "." + kind)
        try:
            if kind == "7z":
                _extract_7z(part, tmp, log)
            elif not _unrar(part, tmp):
                raise RuntimeError("تعذر فك أرشيف rar داخل الباتش على هذا الجهاز.")
        except Exception as ex:  # noqa — توقيع عارض داخل برنامج عادي: يُشغَّل بدل أن يُفك
            log("لم يُفك كأرشيف (%s): يُعامل كبرنامج" % ex)
            raise PatchNeedsRun(path, "program")
        finally:
            try:
                os.remove(part)
            except OSError:
                pass
        return kind
    if kind == "nsis" and _run_tools((["7z", "x", "-y", "-o" + tmp, path], ["7zz", "x", "-y", "-o" + tmp, path],
                                      ["unar", "-q", "-f", "-o", tmp, path])):
        return kind
    if kind == "inno" and _run_tools((["innoextract", "-s", "-d", tmp, path], ["unar", "-q", "-f", "-o", tmp, path])):
        return kind
    raise PatchNeedsRun(path, kind)


def _unrar(archive, tmp):
    """rar: أدوات الفك المتوفرة على الجهاز (tar في الماك يدعم rar)."""
    return _run_tools((["unar", "-q", "-f", "-o", tmp, archive], ["7z", "x", "-y", "-o" + tmp, archive],
                       ["7zz", "x", "-y", "-o" + tmp, archive], ["tar", "-xf", archive, "-C", tmp]))


def patch_unpack(archive, log=print):
    """يفك الباتش في مجلد مؤقت (مع حماية من المسارات الخارجة عن المجلد). يعيد مسار المجلد."""
    import tempfile
    import zipfile
    import shutil
    if os.path.isdir(archive):
        return archive
    tmp = tempfile.mkdtemp(prefix="arabizer_patch_")
    low = archive.lower()
    if low.endswith(PATCH_SINGLE):
        shutil.copy2(archive, os.path.join(tmp, os.path.basename(archive)))
        return tmp
    if low.endswith(".exe"):
        try:
            if _unpack_exe(archive, tmp, log) != "zip":
                return tmp
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    if low.endswith((".zip", ".exe")):
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                n = info.filename.replace("\\", "/")
                if info.is_dir() or PATCH_SKIP.search(n):
                    continue
                parts = [x for x in n.split("/") if x not in ("", ".")]
                if not parts or ".." in parts:
                    continue
                dst = os.path.join(tmp, *parts)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with z.open(info) as src, open(dst, "wb") as out:
                    shutil.copyfileobj(src, out)
    elif low.endswith(".7z"):
        _extract_7z(archive, tmp, log)
    elif not _unrar(archive, tmp):
        raise RuntimeError("تعذر فك ملف rar على هذا الجهاز. فكّه بنفسك ثم اختر المجلد بدل الملف.")
    return tmp


def _versions_in(text):
    return [tuple(int(x) for x in v.split(".")) for v in _VER_RE.findall(text or "")]


def game_version_hint(root):
    """رقم إصدار اللعبة إن ظهر: في اسم مجلدها، أو أول عنوان في changelog.txt، أو config.version في options.rpy."""
    for n in (os.path.basename(os.path.abspath(root)),):
        v = _versions_in(n)
        if v:
            return v[0]
    g = find_renpy_game_dir(root)
    for f, pat in (("changelog.txt", r"^#+\s*v?(\d+\.\d+(?:\.\d+){0,2})\b"),
                   ("options.rpy", r"config\.version\s*=\s*[\"']v?(\d+\.\d+(?:\.\d+){0,2})")):
        try:
            with open(os.path.join(g or root, f), encoding="utf-8", errors="replace") as fh:
                m = re.search(pat, fh.read(200000), re.M)
        except OSError:
            continue
        if m:
            return tuple(int(x) for x in m.group(1).split("."))
    return None


def patch_version_mismatch(root, name):
    """(إصدار الباتش، إصدار اللعبة) كنصين حين يذكر اسم الباتش إصداراً غير إصدار اللعبة، وإلا None."""
    pv, gv = _versions_in(name), game_version_hint(root)
    if not pv or not gv:
        return None
    pv = pv[0]
    k = min(len(pv), len(gv))
    if pv[:k] == gv[:k]:
        return None
    return ".".join(map(str, pv)), ".".join(map(str, gv))


def patch_dests(root):
    """الأماكن المحتملة لملفات الباتش: مجلد اللعبة ومجلدات المحرك، وداخل تطبيق الماك (.app)
    حيث تكون ملفات اللعبة فعلاً في نسخ ماك (app.nw لـ RPG Maker، autorun/game لـ Ren'Py، Data لـ Unity)."""
    j = os.path.join
    bases = [root]
    try:
        bases += [j(root, n) for n in sorted(os.listdir(root)) if n.endswith(".app")]
    except OSError:
        pass
    if root.endswith(".app"):
        bases = [root]
    out = [root]
    for b in bases:
        res = j(b, "Contents", "Resources")
        for sub in ([] if b == root and not root.endswith(".app") else [res]) + [
                j(res, "app.nw"), j(res, "app.nw", "www"), j(res, "app.nw", "www", "data"), j(res, "app.nw", "data"),
                j(res, "app"), j(res, "app", "www"), j(res, "autorun"), j(res, "autorun", "game"), j(res, "Data")]:
            if os.path.isdir(sub) and sub not in out:
                out.append(sub)
    for sub in ("game", "www", "www/data", "data"):
        d = j(root, sub)
        if os.path.isdir(d) and d not in out:
            out.append(d)
    return out


def patch_plan(root, src, engine=None, files=None, own=None):
    """يحدد أين توضع ملفات الباتش داخل اللعبة: يجرب حذف المجلدات الزائدة في أول المسار ومجلدات المحرك
    (game لـ Ren'Py، www لـ RPG Maker، وداخل تطبيق الماك)، ويختار الأكثر تطابقاً مع ملفات اللعبة الموجودة.
    own: ملفات الباتش نفسه (عند فحص باتش مركّب) لا تُحسب تطابقاً."""
    own = own or set()
    if files is None:
        files = []
        for r, ds, ns in os.walk(src):
            ds[:] = [d for d in ds if not PATCH_SKIP.search(d)]
            for n in ns:
                if not PATCH_SKIP.search(n):
                    files.append(os.path.relpath(os.path.join(r, n), src).replace(os.sep, "/"))
    if not files:
        raise RuntimeError("الباتش فاضي.")
    all_files = list(files)
    prefs = {""}
    for f in files:
        parts = f.split("/")[:-1]
        for i in range(1, min(len(parts), 4) + 1):
            prefs.add("/".join(parts[:i]) + "/")
    dests = patch_dests(root)
    inbundle = lambda d: ".app" + os.sep in d + os.sep and os.sep + "Contents" + os.sep in d + os.sep
    best = None
    for pr in prefs:
        sel = [f for f in files if f.startswith(pr)]
        if len(sel) < max(1, int(len(files) * 0.6)):
            continue
        for d in dests:
            score = 0
            for f in sel:
                rel = f[len(pr):]
                t = os.path.join(d, *rel.split("/"))
                if t in own:
                    continue
                if os.path.isfile(t):
                    score += 2
                elif "/" in rel and os.path.isdir(os.path.join(d, rel.split("/")[0])) \
                        and os.path.join(d, rel.split("/")[0]) not in own:
                    score += 1
            # بلا تطابق: نسخة ماك ملفاتها داخل التطبيق، فالتطبيق أولى من مجلد اللعبة الخارجي
            key = (score, len(sel), inbundle(d) if score == 0 else 0, -len(pr), d == root)
            if best is None or key > best[0]:
                best = (key, pr, d)
    score, pr, d = best[0][0], best[1], best[2]
    if score == 0:  # لا تطابق: ملفات سكربت Ren'Py مثلاً بدون مجلد game
        exts = {os.path.splitext(f)[1].lower() for f in files}
        gdir = find_renpy_game_dir(root) if (engine == "renpy" or exts & {".rpy", ".rpyc", ".rpa"}) else None
        if gdir:  # مجلد game، أو داخل تطبيق الماك (Contents/Resources/autorun/game)
            d = gdir
            files = [f for f in files if not _PATCH_DOC.search(f)] or files  # ملف الشرح لا يُنسخ للعبة
            dirs = [f.split("/")[:-1] for f in files]
            common = []
            for parts in zip(*dirs) if dirs and all(dirs) else []:
                if len(set(parts)) == 1:
                    common.append(parts[0])
                else:
                    break
            pr = ("/".join(common) + "/") if common else ""
    kept = set(files)
    mapping, ignored = [], [f for f in all_files if f not in kept]
    for f in files:
        if f.startswith(pr):
            mapping.append((os.path.join(src, *f.split("/")), os.path.join(d, *f[len(pr):].split("/"))))
        else:
            ignored.append(f)
    new = [m for m in mapping if not os.path.exists(m[1])]
    return {"src": src, "dest": d, "strip": pr, "files": mapping, "new": len(new),
            "replace": len(mapping) - len(new), "ignored": ignored, "score": score}


def _patch_new_id(root):
    """اسم سجل جديد بوقته، ولا يتكرر إن رُكّب باتشان في الثانية نفسها."""
    pid = base = time.strftime("%Y%m%d-%H%M%S")
    n = 1
    while os.path.exists(os.path.join(patch_store(root), pid)):
        n += 1
        pid = "%s-%d" % (base, n)
    return pid


def _file_sum(path):
    """بصمة محتوى الملف: [الحجم، CRC32]، كالتي يحفظها zip لكل ملف فيه."""
    import zlib
    size = crc = 0
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            size += len(b)
            crc = zlib.crc32(b, crc)
    return [size, crc]


def patch_list(root):
    out = []
    base = patch_store(root)
    try:
        for pid in sorted(os.listdir(base)):
            try:
                out.append(json.load(open(os.path.join(base, pid, "manifest.json"), encoding="utf-8")))
            except (OSError, ValueError):
                pass
    except OSError:
        pass
    return out


# ---------------- نسخ محفوظة من الباتشات (لإعادة تركيبها إن أُعيد تنزيل اللعبة) ----------------
PATCH_COPY_MAX = 3 * 1024 ** 3
_PATCH_TEXT_EXT = (".json", ".txt", ".rpy", ".rpyc", ".qsp", ".gam", ".js", ".csv", ".tsv", ".xml", ".ks", ".po",
                   ".ini", ".cfg", ".yml", ".yaml", ".lua", ".rxdata", ".rvdata", ".rvdata2", ".tjs", ".html", ".css")


PATCH_STAGED = "_arabizer_patch_"  # نسخة ملف الباتش المؤقتة في مجلد اللعبة حين يكون اسمه مأخوذاً فيه
_PATCH_LOCK = threading.RLock()  # سجلات الباتشات تتغير في الخلفية بينما تقرؤها البطاقة


def patch_copy_dir(root):
    return os.path.join(CACHE_DIR, "patch_copies", tr_game_key(root))


def patch_save_copy(root, plan, name, pid, log=print, src_info=None):
    """يحفظ نسخة مضغوطة من الباتش في مجلد البرنامج + عيّنة ملفات نعرف منها هل هو مركّب في اللعبة."""
    import zipfile
    src = plan["src"]
    total = 0
    for dp, _, fns in os.walk(src):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    if total > PATCH_COPY_MAX:
        log("الباتش كبير جداً (%.1f GB) — لم أحفظ نسخة منه" % (total / 1024 ** 3))
        return None
    d = patch_copy_dir(root)
    os.makedirs(d, exist_ok=True)
    zp = os.path.join(d, pid + ".zip")
    with zipfile.ZipFile(zp + ".tmp", "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for dp, _, fns in os.walk(src):
            for fn in fns:
                fp = os.path.join(dp, fn)
                z.write(fp, os.path.relpath(fp, src))
    os.replace(zp + ".tmp", zp)
    return _patch_copy_meta(root, pid, name, zp, total, plan["files"], src_info)


def patch_save_exe_copy(root, man, exe, src_info=None):
    """نسخة من باتش ‎.exe‎ نفسه: إن مسحه تحديث اللعبة يُشغَّل من جديد. يعيد سجلها أو None إن كان أكبر من أن يُحفظ."""
    import shutil
    size = os.path.getsize(exe)
    if size > PATCH_COPY_MAX:
        return None
    d = patch_copy_dir(root)
    os.makedirs(d, exist_ok=True)
    to = os.path.join(d, man["id"] + ".exe")
    shutil.copy2(exe, to + ".tmp")
    os.replace(to + ".tmp", to)
    here = [os.path.join(root, it["rel"]) for it in man["files"] if not it.get("gone")]
    return _patch_copy_meta(root, man["id"], man["name"], to, size, [(f, f) for f in here], src_info)


def _patch_record(path, data):
    """يكتب سجل باتش دفعة واحدة: من يقرؤه الآن، أو انقطاع الكهرباء، لا يجد نصفه."""
    with _PATCH_LOCK:
        _write_text(path + ".tmp", json.dumps(data, ensure_ascii=False))
        os.replace(path + ".tmp", path)


def _patch_copy_meta(root, pid, name, path, total, pairs, src_info):
    sample = []
    files = sorted(pairs, key=lambda sd: sd[1].lower().endswith(_PATCH_TEXT_EXT))  # الصور والأصوات أولاً
    for s_, d_ in files[:30]:
        try:
            sample.append([os.path.relpath(d_, root), os.path.getsize(s_), d_.lower().endswith(_PATCH_TEXT_EXT)])
        except OSError:
            pass
    meta = {"pid": pid, "name": name, "time": time.time(), "zip": os.path.basename(path), "size": total, "src": src_info,
            "game": (lib_get(root) or {}).get("name") or game_name(root), "sample": sample}
    _patch_record(os.path.join(patch_copy_dir(root), pid + ".json"), meta)
    return meta


def patch_copy_set(root, pid, new_pid=None, **fields):
    """يغيّر سجل نسخة محفوظة: fields، أو رقم سجلها في اللعبة بعد إعادة تركيبها (new_pid)."""
    d = patch_copy_dir(root)
    p = os.path.join(d, pid + ".json")
    with _PATCH_LOCK:
        try:
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
            m.update(fields)
            new_pid = new_pid if new_pid != pid else None
            if new_pid:
                z = new_pid + os.path.splitext(m["zip"])[1]
                os.replace(os.path.join(d, m["zip"]), os.path.join(d, z))
                m.update(pid=new_pid, zip=z)
            _patch_record(os.path.join(d, m["pid"] + ".json"), m)
            if new_pid:
                os.remove(p)
        except (OSError, ValueError, KeyError) as ex:
            _diag("patch copy %s: %r" % (pid, ex))


# ---------------- حالة الباتشات: المركّب، وما مسحه تحديث اللعبة، وما أزاله اللاعب ----------------
def _patch_alive(it, man, root, ours):
    """فحص سريع لا يقرأ الملفات الكبيرة (أكبر من 1 م.ب): هل بقي ملف الباتش (أو تعريبنا له) في اللعبة؟"""
    path, orig = os.path.join(root, it["rel"]), os.path.join(root, BACKUP_DIR, it["rel"])
    if it.get("gone"):
        return not os.path.exists(path)
    if not os.path.isfile(path):
        return False
    size = (it.get("sum") or [None])[0]
    if size is None:  # سجل قديم بلا بصمات
        return _patch_is(it, man.get("time") or 0, path) or _patch_is(it, man.get("time") or 0, orig) or _has_arabic_file(path)
    if os.path.getsize(path) == size and (size > 1 << 20 or list(_file_sum(path)) == list(it["sum"])):
        return True
    if not (os.path.isfile(orig) and os.path.getsize(orig) == size):
        return False
    return (ours.get(it["rel"]) or 0) == _fp_stat(path) or _has_arabic_file(path)


def patches_state(root):
    """كل باتشات اللعبة: [{id, name, time, files: عددها، src: مصدره، ver: إصدار اللعبة حين رُكّب، undo: تمكن إزالته، copy: نسخته المحفوظة أو None،
    state: "on" مركّب، "part" بقي بعضه، "gone" مسحه تحديث اللعبة أو إعادة تنزيلها، "off" أزاله اللاعب وبقيت نسخته}]."""
    with _PATCH_LOCK:
        mans, copies = patch_list(root), {m.get("pid"): (m, ok) for m, ok in patch_copies(root)}
    try:
        with open(os.path.join(root, BACKUP_DIR, FP_NAME), encoding="utf-8") as f:
            ours = json.load(f).get("files") or {}
    except (OSError, ValueError):
        ours = {}
    out, over, names = [], set(), set()
    for man in reversed(mans):  # الأحدث أولاً: ملف استبدله باتش بعده لا يُحسب مفقوداً
        copy = copies.pop(man["id"], (None, None))[0]
        mine = [it for it in man.get("files") or [] if not it["rel"].startswith(PATCH_STAGED)]
        if man.get("exe") and [it["rel"].lower() for it in mine] == ["game.ini"]:  # 5.220.1 وما قبله: غيّره البرنامج نفسه قبل تشغيل مثبّت لم يكتمل
            continue
        its = [it for it in mine if it["rel"] not in over]
        over.update(it["rel"] for it in mine)
        if mine and not its and man.get("name") in names:  # رُكّب الباتش نفسه مرتين: سطر واحد، وبإزالته يظهر الأول
            continue
        names.add(man.get("name"))
        its = sorted(its, key=lambda it: it["rel"].lower().endswith(_PATCH_TEXT_EXT))[:40]
        n = sum(_patch_alive(it, man, root, ours) for it in its)
        out.append({"id": man["id"], "name": man.get("name") or man["id"], "time": man.get("time") or 0, "files": len(man.get("files") or []),
                    "src": man.get("src") or (copy or {}).get("src"), "undo": not man.get("no_undo"), "copy": copy, "ver": man.get("game_ver"),
                    "state": "on" if n >= 0.8 * len(its) else "part" if n else "gone"})
    for m, ok in copies.values():  # نسخ بلا سجل في اللعبة: أُعيد تنزيلها في مكان آخر، أو أزالها اللاعب
        out.append({"id": m.get("pid"), "name": m.get("name"), "time": m.get("time") or 0, "files": 0, "src": m.get("src"), "undo": False, "ver": None,
                    "copy": m, "state": "off" if m.get("off") else "on" if ok else "gone"})
    return sorted(out, key=lambda x: x["id"] or "")


def patch_drop_old(root, pid):
    """قبل إعادة تركيب باتش مسحه تحديث اللعبة: يزول سجله القديم وما بقي من ملفاته، وإلا ظهر مرتين."""
    import shutil
    man = next((m for m in patch_list(root) if m["id"] == pid), None)
    if man and man.get("no_undo"):
        shutil.rmtree(os.path.join(patch_store(root), pid), ignore_errors=True)
    elif man:
        patch_uninstall(root, pid)
    return bool(man)


def patch_copy_installed(root, meta):
    """هل هذا الباتش مركّب فعلاً في ملفات اللعبة الحالية؟ (نقارن الملفات نفسها لا السجل)."""
    sample = meta.get("sample") or []
    if not sample:
        return True
    ok = 0
    for rel, size, is_text in sample:
        fp = os.path.join(root, rel)
        if not os.path.isfile(fp):
            continue
        if is_text or os.path.getsize(fp) == size:  # الملفات النصية يغيّرها التعريب فنكتفي بوجودها
            ok += 1
    return ok >= max(1, int(len(sample) * 0.8))


def patch_copies(root):
    """الباتشات المحفوظة لهذه اللعبة: [(meta, مركّب؟)]."""
    d = patch_copy_dir(root)
    out = []
    try:
        for n in sorted(os.listdir(d)):
            if n.endswith(".json"):
                try:
                    m = json.load(open(os.path.join(d, n), encoding="utf-8"))
                    if os.path.isfile(os.path.join(d, m.get("zip", ""))):
                        out.append((m, patch_copy_installed(root, m)))
                except Exception:  # noqa
                    pass
    except OSError:
        pass
    return out


def patch_backfill_copy(root, man, log=print):
    """باتش رُكّب قبل ميزة النسخ المحفوظة: نبني نسخته من ملفاته الموجودة في اللعبة
    (والنسخة غير المعرّبة من نسخة الأصل الاحتياطية إن وُجدت)."""
    import tempfile
    import shutil
    tmp = tempfile.mkdtemp(prefix="arabizer_pcopy_")
    files = []
    try:
        if sum((it.get("sum") or [0])[0] for it in man.get("files") or []) > PATCH_COPY_MAX:
            return None
        for it in man.get("files") or []:
            rel = it["rel"]
            src = os.path.join(root, BACKUP_DIR, rel) if it.get("had_orig") else os.path.join(root, rel)
            if not os.path.isfile(src):
                return None  # ناقص: لا نحفظ نسخة غير كاملة
            dst = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            if it.get("sum") and _file_sum(dst) != it["sum"]:
                return None  # تحديث اللعبة غيّره: ليس ملف الباتش
            files.append((dst, os.path.join(root, rel)))
        if not files:
            return None
        return patch_save_copy(root, {"src": tmp, "files": files}, man.get("name") or man.get("id"), man["id"], log,
                               man.get("src"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def patch_install(root, plan, name, log=print, src_info=None):
    """يركّب الباتش: يحفظ كل ملف سيستبدله (ونسخته الأصلية المستخدمة للتعريب)، ثم ينسخ الملفات.
    الملف الذي له نسخة أصلية للتعريب: نسخة الباتش تصير هي الأصل الجديد، فالتعريب القادم يترجمها هي.
    src_info: {site, url, official} من أين جاء."""
    off = orig_mode_on(root)
    if off:  # «العب بدون تعريب»: ملفات التعريب جانباً، وترجع فوق الباتش لو رُكّب الآن
        orig_mode_set(root, False)
    try:
        wolf_unpacked_drop(root, log)
        return _patch_put(root, plan, name, log, src_info)
    finally:
        if off:
            orig_mode_set(root, True)


def _patch_put(root, plan, name, log, src_info):
    import shutil
    pid = _patch_new_id(root)
    bak = os.path.join(patch_store(root), pid)
    items = []
    for src, dst in plan["files"]:
        rel = os.path.relpath(dst, root)
        it = {"rel": rel, "had_game": os.path.isfile(dst), "had_orig": False, "sum": _file_sum(src)}
        if it["had_game"]:
            g = os.path.join(bak, "game", rel)
            os.makedirs(os.path.dirname(g), exist_ok=True)
            shutil.copy2(dst, g)
        b = os.path.join(root, BACKUP_DIR, rel)
        if os.path.isfile(b):
            o = os.path.join(bak, "orig", rel)
            os.makedirs(os.path.dirname(o), exist_ok=True)
            shutil.copy2(b, o)
            shutil.copy2(src, b)
            it["had_orig"] = True
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        items.append(it)
    man = {"id": pid, "name": name, "time": time.time(), "files": items,
           "new": plan["new"], "replace": plan["replace"], "src": src_info,
           "game_ver": game_copy_facts(root, lib_get(root))["ver"]}
    os.makedirs(bak, exist_ok=True)
    _patch_record(os.path.join(bak, "manifest.json"), man)
    log("ركّبت %d ملف (%d جديد، %d مستبدل)" % (len(items), plan["new"], plan["replace"]))
    return man


def _patch_skip_rel(rel):
    top = rel.replace("\\", "/").split("/", 1)[0]
    return top in (BACKUP_DIR, "_arabizer_work", "_download") or top.startswith(".arabizer")


def patch_snapshot(root):
    """حالة ملفات اللعبة قبل تشغيل باتش برنامج: {المسار النسبي: (الحجم، وقت التعديل)}."""
    out = {}
    for dp, ds, fs in os.walk(root):
        rd = os.path.relpath(dp, root)
        ds[:] = [d for d in ds if not _patch_skip_rel(os.path.normpath(os.path.join(rd, d)))]
        for f in fs:
            if rd == "." and f.startswith(PATCH_STAGED):
                continue
            p = os.path.join(dp, f)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            out[os.path.normpath(os.path.join(rd, f))] = (st.st_size, st.st_mtime_ns)
    return out


def patch_full_backup(root, log=print):
    """نسخة كاملة من ملفات اللعبة قبل تشغيل باتش برنامج (تُختصر بعده إلى ما تغيّر فقط). يعيد مجلدها."""
    import shutil
    dst = os.path.join(patch_store(root), "_full_" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copytree(root, dst, symlinks=True,
                    ignore=lambda d, names: [n for n in names if os.path.abspath(d) == os.path.abspath(root)
                                             and _patch_skip_rel(n)])
    log("نسخة احتياطية كاملة: %s" % dst)
    return dst


def patch_exe_finalize(root, before, name, full=None, log=print, src_info=None):
    """بعد انتهاء باتش برنامج: يقارن الملفات بما قبله ويسجّله كباتش. مع النسخة الكاملة تُحفظ أصول ما تغيّر
    أو حُذف فقط (فتمكن إزالته كأي باتش) ثم تُحذف بقيتها."""
    import shutil
    after = patch_snapshot(root)
    changed = sorted(r for r in after if r in before and after[r] != before[r])
    added = sorted(r for r in after if r not in before)
    removed = sorted(r for r in before if r not in after)
    pid = _patch_new_id(root)
    bak = os.path.join(patch_store(root), pid)
    items = []
    for rel in changed + removed:
        it = {"rel": rel, "had_game": bool(full), "had_orig": False}
        it.update({"sum": _file_sum(os.path.join(root, rel))} if rel in after else {"gone": True})
        if full:
            g = os.path.join(bak, "game", rel)
            os.makedirs(os.path.dirname(g), exist_ok=True)
            shutil.copy2(os.path.join(full, rel), g)
        items.append(it)
    items += [{"rel": rel, "had_game": False, "had_orig": False, "sum": _file_sum(os.path.join(root, rel))} for rel in added]
    man = {"id": pid, "name": name, "time": time.time(), "files": items, "new": len(added),
           "replace": len(changed) + len(removed), "exe": True, "no_undo": not full, "src": src_info,
           "game_ver": game_copy_facts(root, lib_get(root))["ver"]}
    if items:  # أُغلق المثبّت قبل أن يكتمل: لا باتش يُسجَّل
        os.makedirs(bak, exist_ok=True)
        _patch_record(os.path.join(bak, "manifest.json"), man)
    if full:
        shutil.rmtree(full, ignore_errors=True)
    log("باتش برنامج: %d ملف تغيّر، %d جديد، %d حُذف" % (len(changed), len(added), len(removed)))
    return man


def _patch_old_sums(root, man):
    """باتش ركّبه إصدار أقدم من البرنامج بلا بصمات: نأخذها من نسخته المحفوظة إن وُجدت."""
    import zipfile
    if man.get("exe") or all(it.get("sum") for it in man["files"]):
        return
    by_name = {}
    try:
        with zipfile.ZipFile(os.path.join(patch_copy_dir(root), man["id"] + ".zip")) as z:
            for i in z.infolist():
                parts = i.filename.split("/")
                by_name.setdefault(parts[-1], []).append((parts, [i.file_size, i.CRC]))
    except (OSError, zipfile.BadZipFile):
        return
    for it in man["files"]:
        rel = it["rel"].replace(os.sep, "/").split("/")
        best = (0, None)
        for parts, sm in by_name.get(rel[-1], []):
            n = 0  # كم جزءاً يتطابق من آخر المسارين: الأطول هو الملف نفسه
            while n < min(len(parts), len(rel)) and parts[-1 - n] == rel[-1 - n]:
                n += 1
            if n > best[0]:
                best = (n, sm)
        if best[1] and not it.get("sum"):
            it["sum"] = best[1]


def _patch_is(it, t, path):
    """هل هذا هو ملف الباتش نفسه؟ بلا بصمة (سجل قديم): لم يُكتب بعد تركيبه."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    if it.get("sum"):
        return st.st_size == it["sum"][0] and _file_sum(path) == it["sum"]
    return st.st_mtime <= t + 2


def _patch_still(it, man, game, orig, ours=None):
    """هل ملف اللعبة ما زال كما تركه الباتش (أو معرّباً منه)؟ لا = كتبه تحديث اللعبة أو غيره بعد الباتش.
    orig: أصله المحفوظ للتعريب. ours: بصمة ما كتبه آخر تعريب."""
    t = man.get("time") or 0
    if it.get("gone") or (man.get("exe") and not it.get("sum") and not os.path.exists(game)):
        return not os.path.exists(game)  # حذفه الباتش
    if not os.path.isfile(game):
        return False
    return _patch_is(it, t, game) or (_patch_is(it, t, orig)
                                      and (bool(ours) and ours == _fp_stat(game) or _has_arabic_file(game)))


def _patch_hand_over(it, man, bak, later):
    """باتش أحدث استبدل الملف نفسه: ملف اللعبة له، فلا نلمسه. وما حفظه قبله هو ملف الباتش الذي نزيله،
    فيأخذ مكانه ما كان قبلهما، حتى تعيد إزالته اللعبة كما كانت."""
    import shutil
    bak2, man2, it2 = later
    if man2.get("no_undo"):
        return
    rel = it["rel"]
    if not _patch_still(it, man, os.path.join(bak2, "game", rel), os.path.join(bak2, "orig", rel)):
        return  # حدّثت اللعبة الملف بين التركيبين: ما حفظه الأحدث صحيح
    for kind, had in (("game", "had_game"), ("orig", "had_orig")):
        dst = os.path.join(bak2, kind, rel)
        if it.get(had):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(bak, kind, rel), dst)
        elif os.path.isfile(dst):
            os.remove(dst)
        it2[had] = bool(it.get(had))
    _write_text(os.path.join(bak2, "manifest.json"), json.dumps(man2, ensure_ascii=False))


def patch_uninstall(root, pid, log=print):
    """يزيل الباتش ويعيد الملفات كما كانت قبله. الملف الذي تغيّر بعد التركيب (حدّثته اللعبة) يبقى كما هو:
    إعادة نسخته القديمة تخلط إصدارين. يعيد السجل، وفيه "kept": ما بقي لأنه تغيّر."""
    bak = os.path.join(patch_store(root), pid)
    with open(os.path.join(bak, "manifest.json"), encoding="utf-8") as f:
        man = json.load(f)
    if man.get("no_undo"):
        raise RuntimeError("هذا الباتش شُغّل بلا نسخة احتياطية، فلا يمكن إزالته. لإرجاع اللعبة: احذفها وأعد تثبيتها.")
    off = orig_mode_on(root)
    if off:  # «العب بدون تعريب»: ملفات الباتش المعرّبة محفوظة جانباً، فترجع لتُزال ثم يعود الوضع كما كان
        orig_mode_set(root, False)
    try:
        wolf_unpacked_drop(root, log)
        _patch_undo(root, man, bak)
    finally:
        if off:
            orig_mode_set(root, True)
    log("أزلت الباتش «%s»%s" % (man.get("name"), " (بقي %d ملف تغيّر بعده)" % len(man["kept"]) if man["kept"] else ""))
    return man


def _patch_undo(root, man, bak):
    import shutil
    _patch_old_sums(root, man)
    try:
        with open(os.path.join(root, BACKUP_DIR, FP_NAME), encoding="utf-8") as f:
            ours = json.load(f).get("files") or {}
    except (OSError, ValueError):
        ours = {}
    later = {}
    for m in patch_list(root):  # أقرب باتش ركّب بعده الملف نفسه
        if m["id"] > man["id"]:
            for it in m["files"]:
                later.setdefault(it["rel"], (os.path.join(patch_store(root), m["id"]), m, it))
    man["kept"] = []
    for it in reversed(man["files"]):
        rel = it["rel"]
        if rel in later:
            _patch_hand_over(it, man, bak, later[rel])
            continue
        dst, orig = os.path.join(root, rel), os.path.join(root, BACKUP_DIR, rel)
        stale = _patch_is(it, man.get("time") or 0, orig)  # أصل التعريب هو ملف الباتش
        if not _patch_still(it, man, dst, orig, ours.get(rel)):
            if os.path.isfile(dst):
                man["kept"].append(rel)
                if stale:
                    shutil.copy2(dst, orig)
            elif stale:
                os.remove(orig)
            continue
        if it["had_game"]:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(bak, "game", rel), dst)
        elif os.path.isfile(dst):
            os.remove(dst)
        if it.get("had_orig"):
            os.makedirs(os.path.dirname(orig), exist_ok=True)
            shutil.copy2(os.path.join(bak, "orig", rel), orig)
        elif stale:
            os.remove(orig)
    shutil.rmtree(bak, ignore_errors=True)
    if os.path.isfile(os.path.join(patch_copy_dir(root), man["id"] + ".json")):  # أزاله اللاعب: لا يُعرض عليه «باتش مفقود»
        patch_copy_set(root, man["id"], off=True)


def patch_misplaced(root, man, engine=None):
    """باتش رُكّب في مكان لا تقرأه اللعبة (مثلاً www خارج تطبيق الماك): يعيد المكان الصحيح أو None."""
    its = man.get("files") or []
    if not its or any(it.get("had_game") or it.get("had_orig") for it in its):
        return None
    rels = [it["rel"].replace(os.sep, "/") for it in its if os.path.isfile(os.path.join(root, it["rel"]))]
    if not rels:
        return None
    own = {os.path.join(root, *r.split("/")) for r in rels}
    own |= {os.path.dirname(x) for x in own}
    try:
        plan = patch_plan(root, root, engine, files=rels, own=own)
    except Exception:  # noqa
        return None
    if plan["score"] <= 0 or plan["replace"] <= 0:
        return None
    return plan


def patch_relocate(root, pid, engine=None, log=print):
    """ينقل باتش مركّب في المكان الخطأ إلى المكان الصحيح (بنسخ احتياطية للملفات التي سيستبدلها)."""
    import shutil
    import tempfile
    bak = os.path.join(patch_store(root), pid)
    man = json.load(open(os.path.join(bak, "manifest.json"), encoding="utf-8"))
    if not patch_misplaced(root, man, engine):
        raise RuntimeError("الباتش في مكانه الصحيح.")
    tmp = tempfile.mkdtemp(prefix="arabizer_patch_")
    dirs = set()
    for it in man["files"]:
        a = os.path.join(root, it["rel"])
        if os.path.isfile(a):
            b = os.path.join(tmp, it["rel"])
            os.makedirs(os.path.dirname(b), exist_ok=True)
            shutil.move(a, b)
            dirs.add(os.path.dirname(a))
    for d in sorted(dirs, key=len, reverse=True):  # المجلدات التي أنشأها الباتش وصارت فاضية
        while d.startswith(root + os.sep) and d != root:
            try:
                os.rmdir(d)
            except OSError:
                break
            d = os.path.dirname(d)
    shutil.rmtree(bak, ignore_errors=True)
    plan = patch_plan(root, tmp, engine)
    try:
        return patch_install(root, plan, man.get("name") or pid, log)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _backup_once(root, path):
    """ينسخ الملف الأصلي إلى مجلد النسخ الاحتياطي قبل أول تعديل."""
    import shutil
    if not os.path.exists(path):
        return
    b = os.path.join(root, BACKUP_DIR, os.path.relpath(path, root))
    if not os.path.exists(b):
        os.makedirs(os.path.dirname(b), exist_ok=True)
        shutil.copy2(path, b)


def _record_installed(root, names):
    p = os.path.join(root, BACKUP_DIR, "installed.json")
    old = []
    if os.path.exists(p):
        try:
            old = json.load(open(p, encoding="utf-8"))
        except Exception:  # noqa
            old = []
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(sorted(set(old) | set(names)), open(p, "w", encoding="utf-8"), ensure_ascii=False)


def _extract_zip(zpath, dest, root):
    """يفك الضغط ويسجّل الملفات الجديدة (لإزالتها عند الاسترجاع)."""
    import zipfile
    new = []
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            target = os.path.join(dest, n)
            top = os.path.relpath(os.path.join(dest, n.split("/")[0]), root)
            if not os.path.exists(target) and top not in new:
                new.append(top)
    safe_extract(zpath, dest)  # يرفض المسارات الخارجة ويحفظ صلاحيات التشغيل
    _record_installed(root, [n for n in new if n != BACKUP_DIR])


def _pe_arch(path):
    try:
        with open(path, "rb") as f:
            d = f.read(4096)
        off = int.from_bytes(d[0x3C:0x40], "little")
        m = int.from_bytes(d[off + 4:off + 6], "little")
        return {0x8664: "x64", 0x14C: "x86", 0xAA64: "x64"}.get(m, "x64")
    except Exception:  # noqa
        return "x64"


def _managed_has_tmp(managed):
    """هل في اللعبة TextMeshPro؟ من محتوى المكتبات لا من اسم ملف واحد: قبل Unity 2018 كان يأتي من متجر الأصول
    باسم آخر (TextMeshPro-2017.3-1.0.56-Runtime.dll في Jessika's Curse) أو داخل Assembly-CSharp، فلا يُركَّب له خط
    ويظهر كل النص مربعات."""
    if os.path.exists(os.path.join(managed, "Unity.TextMeshPro.dll")):
        return True
    try:
        names = sorted(n for n in os.listdir(managed) if n.lower().endswith(".dll")
                       and not n.lower().startswith(("system", "mscorlib", "mono.", "unityengine")))
    except OSError:
        return False
    for n in names:
        try:
            with open(os.path.join(managed, n), "rb") as f:
                if b"TMP_FontAsset" in f.read():
                    return True
        except OSError:
            continue
    return False


def unity_info(root):
    """يجمع معلومات لعبة Unity: النظام، المعمارية، Mono/IL2CPP، الإصدار، TextMeshPro."""
    names = os.listdir(root)
    info = {"root": root, "platform": None, "arch": "x64", "il2cpp": False, "version": "", "year": 0,
            "tmp": False, "exe": None, "data": None}
    for n in names:
        if n.endswith("_Data") and os.path.isdir(os.path.join(root, n)):
            info["data"] = os.path.join(root, n)
            base = n[:-5]
            for cand in (base + ".exe", base + ".x86_64", base + ".x86", base):
                if os.path.isfile(os.path.join(root, cand)):
                    info["exe"] = cand
                    break
    apps = [n for n in names if n.endswith(".app") and os.path.isdir(os.path.join(root, n, "Contents", "Resources", "Data"))]
    if info["data"] and info["exe"] and info["exe"].endswith(".exe"):
        info["platform"] = "win"
        dll = os.path.join(root, "UnityPlayer.dll")
        info["arch"] = _pe_arch(dll if os.path.exists(dll) else os.path.join(root, info["exe"]))
        info["il2cpp"] = os.path.exists(os.path.join(root, "GameAssembly.dll"))
    elif apps:
        info["platform"] = "mac"
        info["exe"] = apps[0]
        info["data"] = os.path.join(root, apps[0], "Contents", "Resources", "Data")
        info["il2cpp"] = os.path.exists(os.path.join(root, apps[0], "Contents", "Frameworks", "GameAssembly.dylib"))
    elif info["data"]:
        info["platform"] = "linux"
        info["arch"] = "x86" if (info["exe"] or "").endswith(".x86") else "x64"
        info["il2cpp"] = os.path.exists(os.path.join(root, "GameAssembly.so"))
    d = info["data"]
    if d:
        for fn in ("globalgamemanagers", "data.unity3d", "mainData"):
            p = os.path.join(d, fn)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    head = f.read(1 << 16)
                m = re.search(rb"((?:20\d\d|5|6000)\.\d+\.\d+[abfp]\d+)", head)
                if m:
                    info["version"] = m.group(1).decode()
                    y = int(info["version"].split(".")[0])
                    info["year"] = 2024 if y >= 6000 else (2016 if y == 5 else y)
                    break
        if _managed_has_tmp(os.path.join(d, "Managed")):
            info["tmp"] = True
        else:
            meta = os.path.join(d, "il2cpp_data", "Metadata", "global-metadata.dat")
            if os.path.exists(meta):
                with open(meta, "rb") as f:
                    info["tmp"] = b"TMPro" in f.read()
    return info


def xunity_installed(root):
    pl = os.path.join(root, "BepInEx", "plugins")
    return os.path.isdir(pl) and any("XUnity" in n for n in os.listdir(pl))


def _set_ini(path, values):
    """يعدّل مفاتيح ملف INI مع الإبقاء على بقية الإعدادات."""
    lines = open(path, encoding="utf-8-sig").read().splitlines() if os.path.exists(path) else []
    for sec, kv in values.items():
        start = None
        for i, l in enumerate(lines):
            if l.strip().lower() == "[%s]" % sec.lower():
                start = i
                break
        if start is None:
            lines += ["", "[%s]" % sec]
            start = len(lines) - 1
        end = start + 1
        while end < len(lines) and not lines[end].strip().startswith("["):
            end += 1
        for k, v in kv.items():
            for i in range(start + 1, end):
                if lines[i].split("=", 1)[0].strip().lower() == k.lower():
                    lines[i] = "%s=%s" % (k, v)
                    break
            else:
                lines.insert(end, "%s=%s" % (k, v))
                end += 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def _extract_7z(archive, dest, log=print):
    import shutil
    import subprocess
    os.makedirs(dest, exist_ok=True)
    tries = [["7z", "x", "-y", "-o" + dest, archive], ["7za", "x", "-y", "-o" + dest, archive],
             ["7zz", "x", "-y", "-o" + dest, archive], ["bsdtar", "-xf", archive, "-C", dest]]
    if sys.platform in ("win32", "darwin"):
        tries.append(["tar", "-xf", archive, "-C", dest])  # tar في ويندوز وماك يدعم 7z
    for cmd in tries:
        if shutil.which(cmd[0]):
            r = subprocess.run(cmd, capture_output=True, creationflags=_NOWIN)
            if r.returncode == 0 and os.listdir(dest):
                return True
    import importlib.util
    if importlib.util.find_spec("py7zr") is None:
        log("تثبيت أداة فك 7z ...")
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "py7zr"],
                       capture_output=True, creationflags=_NOWIN)
        importlib.invalidate_caches()
    safe_extract(archive, dest, kind="7z")
    return True


def _pick_tmp_bundle(folder, year):
    """يختار حزمة خط TextMeshPro الأقرب لإصدار Unity، مع تفضيل الخطوط الشاملة (Arial Unicode / Noto)."""
    best = None
    for r, _, names in os.walk(folder):
        for n in names:
            low = n.lower()
            if low.endswith((".txt", ".md", ".png", ".jpg", ".manifest")):
                continue
            # Unity 6 (6000.x) يُعامل كـ 2024 كما في unity_info؛ حزمة u6000 كانت تُتخطى فلا تُختار أبداً
            years = ([int(y) for y in re.findall(r"(20[12]\d)", low)] + [2024 for _ in re.findall(r"u6\d{3}", low)]) \
                or ([2017] if "u5" in low else [])
            by = max([y for y in years if y <= (year or 2019)] or [0])
            pref = 3 if ("arialuni" in low or "arial_uni" in low) else 2 if "noto" in low and "cjk" not in low else 1 if "arial" in low else 0
            score = (by, pref)
            if by and (best is None or score > best[0]):
                best = (score, os.path.join(r, n))
    return best[1] if best else None


def _mac_unharden(app, log=print):
    """ألعاب الماك الموثّقة (Notarized) تمنع تحميل الإضافات (BepInEx عبر DYLD_INSERT_LIBRARIES).
    نعيد توقيعها توقيعاً محلياً بلا «Hardened Runtime» — الطريقة المعتادة لتعديل ألعاب Unity على الماك.
    (Steam «تحقق من الملفات» يعيدها كما كانت)."""
    import subprocess
    if sys.platform != "darwin" or not os.path.isdir(app):
        return False
    try:
        out = subprocess.run(["codesign", "-dv", app], capture_output=True, text=True, timeout=30)
        info = (out.stderr or "") + (out.stdout or "")
    except Exception:  # noqa
        return False
    if "runtime" not in info.lower():
        return False
    log("اللعبة موثّقة بحماية تمنع الإضافات — أعيد توقيعها محلياً لتعمل إضافة الترجمة…")
    try:
        r = subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            log("تعذر إعادة التوقيع: %s" % (r.stderr or "").strip()[:300])
            return False
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", app], capture_output=True, timeout=60)
        return True
    except Exception as ex:  # noqa
        log("تعذر إعادة التوقيع: %s" % ex)
        return False


TMP_PLUGIN_URL = "https://raw.githubusercontent.com/eN7eRaF/game-arabizer/main/unity-plugin/build/ArabizerTMPFont.dll"
TMP_PLUGIN_NAME = "ArabizerTMPFont"
TMP_GLYPHS_NAME = "ArabizerGlyphs.bin"  # أطلس حروف جاهز لنسخة الإضافة القديمة (tools/make_arabic_atlas.py)
TMP_RUNTIME = "runtime|" + TMP_PLUGIN_NAME  # خيار «جرّب خطاً آخر» الخاص بالإضافة


def _tmp_plugin_kind(u):
    """نسخة إضافة الخط المناسبة: «modern» لـ Unity 2018.3+ (تبني الخط من ملف خط)، «legacy» لـ 5.4 حتى 2018.2
    (TMP أقدم من 1.4 ومكتبة Unity ملف واحد: تبنيه من أطلس جاهز)، و"" حين لا تعمل (IL2CPP أو بلا TextMeshPro)."""
    if not u.get("tmp") or u.get("il2cpp"):
        return ""
    m = re.match(r"(\d+)\.(\d+)", u.get("version") or "")
    if not m:
        return "modern" if (u.get("year") or 0) >= 2019 else ""
    v = (int(m.group(1)), int(m.group(2)))
    return "modern" if v >= (2018, 3) else "legacy" if v >= (5, 4) else ""


def _tmp_runtime_ok(u):
    """هل تكون الإضافة هي الخط الافتراضي؟ (2018.0–2018.2 تبقى على الحزم الجاهزة، والإضافة فيها خيار من «اختر الخط»)."""
    kind = _tmp_plugin_kind(u)
    return kind == "modern" or (kind == "legacy" and not (u.get("version") or "").startswith("2018."))


def _tmp_plugin_paths(root):
    d = os.path.join(root, "BepInEx", "plugins", TMP_PLUGIN_NAME)
    return d, os.path.join(d, TMP_PLUGIN_NAME + ".dll"), os.path.join(root, "BepInEx", "config", "com.arabizer.tmpfont.cfg")


def _tmp_plugin_enabled(root):
    _, dll, cfg = _tmp_plugin_paths(root)
    if not os.path.isfile(dll):
        return False
    try:
        return not re.search(r"(?mi)^\s*Enabled\s*=\s*false\s*$", open(cfg, encoding="utf-8-sig").read())
    except OSError:
        return True


def _tmp_plugin_file(name, magic):
    return _fresh_file(TMP_PLUGIN_URL.rsplit("/", 1)[0] + "/" + name, name, magic)


def _fresh_file(url, name, magic):
    """ينزّل ملفاً من ملفات إضافاتنا ويعيد مساره. نحدّثه في كل تعريب، ونرجع للنسخة المحفوظة إن تعذّر الاتصال."""
    cache = os.path.join(CACHE_DIR, "downloads", name)
    try:
        data = _http_raw("%s?t=%d" % (url, int(time.time())), timeout=20)
        if not data.startswith(magic) or len(data) < 4096:
            raise RuntimeError("ملف غير صالح")
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache + ".tmp", "wb") as f:
            f.write(data)
        os.replace(cache + ".tmp", cache)
    except Exception:  # noqa
        if not os.path.isfile(cache):
            raise
    return cache


def install_tmp_plugin(root, enabled=True, log=print):
    """يركّب إضافة ArabizerTMPFont (تبني خط TextMeshPro عربياً داخل اللعبة من خط النظام وتضيفه احتياطياً
    لكل خطوط اللعبة)، مع خط Noto Sans Arabic بجانبها احتياطاً إن لم يوجد خط عربي في النظام."""
    import shutil
    d, dll, cfg = _tmp_plugin_paths(root)
    legacy = _tmp_plugin_kind(unity_info(root)) == "legacy"
    try:
        cache = _tmp_plugin_file(TMP_PLUGIN_NAME + ("Legacy" if legacy else "") + ".dll", b"MZ")
        glyphs = _tmp_plugin_file(TMP_GLYPHS_NAME, b"ARZGLYF1") if legacy else None
    except Exception as ex:  # noqa
        log("تعذر تنزيل إضافة الخط العربي لـ TextMeshPro: %s" % ex)
        return False
    os.makedirs(d, exist_ok=True)
    shutil.copyfile(cache, dll)
    if glyphs:
        shutil.copyfile(glyphs, os.path.join(d, TMP_GLYPHS_NAME))
    try:
        font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
        if not os.path.isfile(os.path.join(d, ARABIC_FONT_NAME)):
            shutil.copyfile(font, os.path.join(d, ARABIC_FONT_NAME))
    except Exception:  # noqa
        pass  # الإضافة تبحث عن خطوط النظام أولاً
    _set_ini(cfg, {"General": {"Enabled": "true" if enabled else "false"}})
    try:  # بعض الألعاب تحذف كائن BepInEx عند تحميل المشاهد فتتوقف الإضافات بصمت
        _set_ini(os.path.join(root, "BepInEx", "config", "BepInEx.cfg"),
                 {"Chainloader": {"HideManagerGameObject": "true"}})
    except Exception:  # noqa
        pass
    _record_installed(root, [os.path.relpath(d, root), os.path.relpath(cfg, root),
                             os.path.join("BepInEx", "ArabizerTMPFont.status.txt")])
    return True


def _tmp_bundle_fonts(log=print, progress=None):
    """حزم خطوط TextMeshPro الجاهزة (تُحمَّل عند الحاجة فقط)."""
    ex = os.path.join(CACHE_DIR, "tmp_fonts")
    if not os.path.isdir(ex) or not os.listdir(ex):
        arc = _cached(TMP_FONTS_URL, "TMP_Font_AssetBundles.7z", log, progress)
        log("فك حزم خطوط TextMeshPro ...")
        _extract_7z(arc, ex, log)
    return ex


def _apply_tmp_choice(root, u, choice, log=print):
    """يطبّق خيار خط TextMeshPro: TMP_RUNTIME (الإضافة) أو «Override|ملف» / «Fallback|ملف» (حزمة جاهزة)."""
    import shutil
    cfgp = os.path.join(root, "BepInEx", "config", "AutoTranslatorConfig.ini")
    sys_font = "Arial" if u.get("platform") == "win" else ("Arial Unicode MS" if u.get("platform") == "mac" else "Noto Sans Arabic")
    if choice == TMP_RUNTIME:
        if not install_tmp_plugin(root, True, log):
            return False
        # لا نحمّل حزم XUnity معها (قد تتعارض أو تظهر مربعات)؛ Unity 2023+ يقبل اسم خط النظام أيضاً
        _set_ini(cfgp, {"Behaviour": {"OverrideFontTextMeshPro": "",
                                      "FallbackFontTextMeshPro": sys_font if (u.get("year") or 0) >= 2023 else ""}})
        return True
    key, name = choice.split("|", 1)
    src = os.path.join(_tmp_bundle_fonts(log), name)
    if not os.path.isfile(src):
        return False
    dst = os.path.join(root, "ArabizerFonts", name)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.isfile(dst):
        shutil.copy2(src, dst)
    _record_installed(root, ["ArabizerFonts"])
    other = "FallbackFontTextMeshPro" if key == "OverrideFontTextMeshPro" else "OverrideFontTextMeshPro"
    # على الماك/لينكس «مجلد اللعبة» عند الإضافة داخل التطبيق (‎.app/Contents/Resources‎) فنعطيها المسار الكامل
    _set_ini(cfgp, {"Behaviour": {key: dst if u.get("platform") != "win" else "ArabizerFonts/" + name, other: ""}})
    if os.path.isfile(_tmp_plugin_paths(root)[1]):
        _set_ini(_tmp_plugin_paths(root)[2], {"General": {"Enabled": "false"}})
    return True


def unity_tmp_font_options(root, log=print):
    """قائمة خيارات خط TextMeshPro: [(القيمة، الوصف)] مرتبة (الأنسب أولاً) + الخيار المفعّل الآن."""
    u = unity_info(root)
    runtime = bool(_tmp_plugin_kind(u))
    fonts = []
    try:
        ex = _tmp_bundle_fonts(log)
        fonts = sorted(n for n in os.listdir(ex) if "sdf" in n.lower())
    except Exception as e:  # noqa
        if not runtime:
            raise RuntimeError("تعذر تجهيز خطوط TextMeshPro: %s" % e)
    cfgp = os.path.join(root, "BepInEx", "config", "AutoTranslatorConfig.ini")
    cur = ""
    if runtime and _tmp_plugin_enabled(root):
        cur = TMP_RUNTIME
    else:
        try:
            for line in open(cfgp, encoding="utf-8", errors="replace"):
                m = re.match(r"\s*(OverrideFontTextMeshPro|FallbackFontTextMeshPro)\s*=\s*(.+?)\s*$", line)
                if m and m.group(2):
                    cur = "%s|%s" % (m.group(1), os.path.basename(m.group(2)))
        except OSError:
            pass
    combos = ["OverrideFontTextMeshPro|" + f for f in fonts] + ["FallbackFontTextMeshPro|" + f for f in fonts]
    y = u.get("year") or 2019
    def near(c):
        ys = [int(v) for v in re.findall(r"(20[12]\d|6000)", c)] or [2017]
        return (0 if c.startswith("Override") else 1, abs((2024 if ys[0] == 6000 else ys[0]) - y))
    combos.sort(key=near)
    if runtime:
        combos.insert(0, TMP_RUNTIME)
    if not combos:
        raise RuntimeError("لا توجد خطوط TextMeshPro محفوظة — عرّب اللعبة مرة أولاً.")
    return [(c, _tmp_choice_label(c)) for c in combos], cur


def _tmp_choice_label(c):
    if c == TMP_RUNTIME:
        return "خط عربي يُبنى داخل اللعبة من خط النظام (مستحسن)"
    name = c.split("|", 1)[1]
    ys = re.findall(r"(?:u|-)(20[12]\d|6000)", name)
    rng = re.search(r"u(\d{2,4})to(\d{2,4})", name)
    if rng:
        lo, hi = rng.groups()
        ver = "Unity %s–%s" % (lo[0] + "." + lo[1:] if len(lo) == 2 else lo, hi)
    elif ys:
        ver = "Unity %s" % ys[-1]
    else:
        ver = name
    return "%s — %s" % (ver, "خط أساسي (يستبدل خط اللعبة)" if c.startswith("Override") else "خط احتياطي (يكمّل خط اللعبة)")


def unity_tmp_font_set(root, choice, log=print):
    """يفعّل خيار خط TextMeshPro المحدد ويحفظه ليبقى بعد إعادة التعريب."""
    u = unity_info(root)
    if not _apply_tmp_choice(root, u, choice, log):
        raise RuntimeError("تعذر تطبيق خط TextMeshPro (تحقق من الاتصال بالإنترنت).")
    try:
        lib_set(root, tmp_font=choice)
    except Exception:  # noqa
        pass
    d = _tmp_choice_label(choice)
    log("خط TextMeshPro: " + d)
    return d


_NO_BUNDLE_MARKS = ("AssetBundle does not have a corresponding IL2CPP class pointer",
                    "AssetBundle::LoadFromFile_Internal(System.String,System.UInt32,System.UInt64) was not resolved")


def xunity_no_bundles(root):
    """لعبة IL2CPP حذف منها Unity وحدة AssetBundle (لا تستخدمها): XUnity لا يحمّل أي حزمة خط، فكل خيارات
    «اختر الخط» تبقى مربعات (تقرير NTR Isekai، Unity 6000.2). يُعرف من سجل BepInEx بعد أول تشغيل."""
    try:
        with open(os.path.join(root, "BepInEx", "LogOutput.log"), encoding="utf-8", errors="replace") as f:
            t = f.read(2_000_000)
    except OSError:
        return False
    return any(m in t for m in _NO_BUNDLE_MARKS)


def unity_mono_stripped(u):
    """هل قُصّت مكتبات Mono/Unity في هذه اللعبة (managed code stripping) حتى لا يستطيع BepInEx 5 أن يبدأ؟
    ‏Preloader يحتاج FusionLog في mscorlib، و Chainloader يحتاج حدث logMessageReceived في UnityEngine؛ غيابهما يُسقطه
    بصمت (Stuck at Home: لا LogOutput.log)."""
    if u.get("il2cpp") or not u.get("data"):
        return False
    for name, need in (("mscorlib.dll", b"get_FusionLog\0"), ("UnityEngine.CoreModule.dll", b"logMessageReceived\0")):
        try:
            with open(os.path.join(u["data"], "Managed", name), "rb") as f:
                if need not in f.read():
                    return True
        except OSError:
            pass
    return False


def _doorstop_search_path(root):
    """يجعل Doorstop يقرأ BepInEx/unstripped قبل مجلد Managed الأصلي (الذي يبقى احتياطاً)."""
    sh = os.path.join(root, "run_bepinex.sh")
    if os.path.isfile(sh):
        with open(sh, encoding="utf-8") as f:
            t = f.read()
        line = 'dll_search_path_override="$(cd "$(dirname "$0")" && pwd -P)/BepInEx/%s"' % UNSTRIPPED_DIR
        t = re.sub(r"(?m)^dll_search_path_override=.*$", lambda m: line, t, count=1)
        with open(sh, "w", encoding="utf-8") as f:
            f.write(t)
    ini = os.path.join(root, "doorstop_config.ini")
    if os.path.isfile(ini):
        _set_ini(ini, {"UnityMono": {"dll_search_path_override": "BepInEx\\" + UNSTRIPPED_DIR}})


def unity_full_mono(root, u, log=print, progress=None):
    """ينزّل المكتبات الكاملة لإصدار Unity نفسه إلى BepInEx/unstripped. ملفات اللعبة لا تُمسّ. يعيد True إن جهزت."""
    m = re.match(r"\d+\.\d+\.\d+", u.get("version") or "")
    if not m:
        return False
    d = os.path.join(root, "BepInEx", UNSTRIPPED_DIR)
    if not os.path.isfile(os.path.join(d, "mscorlib.dll")):
        log("مكتبات Unity في هذه اللعبة مقصوصة فلا تعمل معها إضافة الترجمة: تجهيز المكتبات الكاملة (%s) ..." % m.group(0))
        try:
            zips = [_cached(url % m.group(0), "unity_%s_%s.zip" % (url.split("/")[3], m.group(0)), log, progress)
                    for url in UNSTRIPPED_URLS]
            os.makedirs(d, exist_ok=True)
            for z in reversed(zips):  # mscorlib آخراً: وجوده علامة أن الفك اكتمل
                safe_extract(z, d)
        except Exception as e:  # noqa
            log("تعذر تجهيز المكتبات الكاملة: %s" % e)
            return False
    _doorstop_search_path(root)
    return True


def unity_letter_dialogue(u):
    """لعبة ترسم الحوار حرفاً حرفاً (كل حرف كائن مستقل، Stuck at Home): XUnity لا يرى إلا حروفاً مفردة فلا يترجمها،
    فالترجمة تُكتب داخل الملفات، وإضافة ArabizerTMPFont تعطي الحروف العربية عرضها فلا تتراكب."""
    try:
        with open(os.path.join(u["data"], "Managed", "Assembly-CSharp.dll"), "rb") as f:
            t = f.read()
    except (OSError, TypeError, KeyError):
        return False
    return all(x in t for x in (b"CharLetter\0", b"GetCharData\0", b"CreateCharacterData\0"))


def install_unity_mod(root, log=print, progress=None, source_lang="en"):
    """يثبّت BepInEx + XUnity.AutoTranslator ويضبطهما للعربية والخط العربي والترجمة المباشرة."""
    u = unity_info(root)
    if not u["platform"]:
        raise RuntimeError("لم أتعرف على ملفات تشغيل لعبة Unity في هذا المجلد.")
    log("Unity %s — %s %s — %s%s" % (u["version"] or "?", u["platform"], u["arch"],
                                   "IL2CPP" if u["il2cpp"] else "Mono", " — TextMeshPro" if u["tmp"] else ""))
    if xunity_installed(root) and u["platform"] == "mac":
        _mac_unharden(os.path.join(root, u["exe"]), log)
    if not xunity_installed(root):
        if u["il2cpp"]:
            if u["platform"] != "win":
                raise RuntimeError("ألعاب Unity بنظام IL2CPP مدعومة تلقائياً لنسخ Windows فقط.")
            bep = _cached(BEPINEX6_URL % u["arch"], "BepInEx6_il2cpp_%s.zip" % u["arch"], log, progress)
            xu = _cached(XUNITY_IL2CPP_URL, "XUnity_IL2CPP.zip", log, progress)
        else:
            plat = {"win": "win_" + u["arch"], "linux": "linux_" + u["arch"], "mac": "macos_universal"}[u["platform"]]
            bep = _cached(BEPINEX5_URL % plat, "BepInEx5_%s.zip" % plat, log, progress)
            xu = _cached(XUNITY_URL, "XUnity_BepInEx5.zip", log, progress)
        if not os.path.isdir(os.path.join(root, "BepInEx", "core")):
            log("تثبيت BepInEx ...")
            _extract_zip(bep, root, root)
        log("تثبيت XUnity.AutoTranslator ...")
        _extract_zip(xu, root, root)
        if u["platform"] == "mac":
            _mac_unharden(os.path.join(root, u["exe"]), log)
        if u["platform"] in ("mac", "linux"):
            sh = os.path.join(root, "run_bepinex.sh")
            if os.path.exists(sh):
                t = open(sh, encoding="utf-8").read()
                t = re.sub(r'(?m)^executable_name=".*"', 'executable_name="%s"' % u["exe"], t)
                open(sh, "w", encoding="utf-8").write(t)
                os.chmod(sh, 0o755)
    if unity_mono_stripped(u):
        unity_full_mono(root, u, log, progress)
    # ---- الخطوط ----
    ugui_font = "Arial" if u["platform"] == "win" else ("Arial Unicode MS" if u["platform"] == "mac" else "Noto Sans Arabic")
    choice = (lib_get(root) or {}).get("tmp_font")  # خيار اختاره المستخدم من «جرّب خطاً آخر»
    runtime = _tmp_runtime_ok(u) if not choice else (choice == TMP_RUNTIME and bool(_tmp_plugin_kind(u)))
    tmp_font = ""
    tmp_bundle = False
    if runtime:
        # الحل الأساسي: إضافة تبني خط TMP عربياً داخل اللعبة بنسخة TMP نفسها (لا مربعات بسبب اختلاف النسخ)
        if install_tmp_plugin(root, True, log):
            log("خط TextMeshPro: يُبنى داخل اللعبة من خط النظام (إضافة ArabizerTMPFont)")
            if u["year"] >= 2023:
                tmp_font = ugui_font
        else:
            runtime = False
    elif os.path.isfile(_tmp_plugin_paths(root)[1]):
        _set_ini(_tmp_plugin_paths(root)[2], {"General": {"Enabled": "false"}})
    no_bundles = u["tmp"] and u["il2cpp"] and xunity_no_bundles(root)
    if no_bundles:
        # لا حزم خطوط في هذه اللعبة: العربية تُدمج في خطوط اللعبة نفسها (التعريب داخل الملفات)، ولا نطلب من XUnity
        # خطاً لا يستطيع تحميله
        log("خط TextMeshPro: اللعبة بلا AssetBundle — تُدمج الحروف العربية في خطوط اللعبة نفسها")
    if u["tmp"] and not runtime and not no_bundles:
        # TextMeshPro 3.2+ يقبل اسم خط النظام مباشرة — إلا في ألعاب IL2CPP: XUnity لا يبني فيها خطاً من اسم
        # خط النظام (تقرير NTR Isekai: «Could not find the TextMeshPro font asset: Arial» ← كل النص مربعات)،
        # فتأخذ حزمة الخط الجاهزة لإصدار Unity نفسه.
        if u["year"] >= 2023 and not u["il2cpp"]:
            tmp_font = ugui_font
        else:
            try:
                ex = _tmp_bundle_fonts(log, progress)
                pick = _pick_tmp_bundle(ex, u["year"])
                if pick:
                    import shutil
                    dst = os.path.join(root, "ArabizerFonts", os.path.basename(pick))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(pick, dst)
                    _record_installed(root, ["ArabizerFonts"])
                    tmp_font = "ArabizerFonts/" + os.path.basename(pick)
                    if u["platform"] != "win":
                        # على الماك/لينكس «مجلد اللعبة» عند الإضافة داخل التطبيق (‎.app/Contents/Resources‎)
                        # فلا تجد المسار النسبي — نعطيها المسار الكامل
                        tmp_font = dst
                    tmp_bundle = True
                    log("خط TextMeshPro: " + os.path.basename(pick))
            except Exception as e:  # noqa
                log("تعذر تجهيز خط TextMeshPro: %s" % e)
            if not tmp_font:
                tmp_font = ugui_font
    cfg = os.path.join(root, "BepInEx", "config", "AutoTranslatorConfig.ini")
    _set_ini(cfg, {
        "Service": {"Endpoint": "CustomTranslate", "FallbackEndpoint": ""},
        # auto: الإضافة ترسل كل نص مهما كانت لغته، والخادم المحلي يعرف اللغة (xunity_source_auto)
        "General": {"Language": "ar", "FromLanguage": "auto"},
        # الخادم محلي على نفس الجهاز: لا داعي لتأخير XUnity بين الطلبات ولا لحماية الإغراق (كانت تبطئ كل جملة)
        "Custom": {"Url": "http://127.0.0.1:%d/translate" % LIVE_PORT, "EnableShortDelay": "True",
                   "DisableSpamChecks": "True"},
        # الخط العربي كخط أساسي لنصوص TextMeshPro: «الخط الاحتياطي» لا يعمل في بعض الألعاب (مثل Digimon Survive)
        # فتظهر مربعات. ولا نضعه في الاثنين معاً: حزمة الخط لا تُحمَّل مرتين.
        "Behaviour": {**XUNITY_BEHAVIOUR, "OverrideFont": ugui_font,
                      "OverrideFontTextMeshPro": tmp_font if tmp_bundle else "",
                      "FallbackFontTextMeshPro": "" if tmp_bundle else tmp_font},
    })
    # لعبة بلا AssetBundle: «اختر الخط» القديم (حزمة) لا يُحمَّل أبداً، فلا نعيد كتابته في إعدادات XUnity
    if choice and choice != TMP_RUNTIME and "|" in choice and u["tmp"] and not no_bundles:
        try:
            if _apply_tmp_choice(root, u, choice, log):
                log("خط TextMeshPro (اختيارك): " + choice.split("|", 1)[1])
        except Exception as e:  # noqa
            log("تعذر تطبيق خط TextMeshPro المختار: %s" % e)
    _record_installed(root, [os.path.relpath(cfg, root)])
    return u


