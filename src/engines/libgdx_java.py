# @arabizer-part indent=0
# =====================================================================
# ألعاب Java / libGDX بنظام «حزم الترجمة» (Tales of Androgyny وأمثالها)
# =====================================================================
# اللعبة تقرأ حزم الترجمة من مجلد translations/<اللغة>/ بجانب ملف تشغيلها: manifest.json (اسم اللغة)
# و assets/ (أي ملف فيه يحل محل الملف نفسه داخل ‎.jar‎: النصوص والخطوط). لا نلمس ملف اللعبة نفسه أبداً.
# libGDX لا يشكّل العربية ولا يرتبها من اليمين: النص يُكتب بالشكل المرئي، وخطوط اللعبة تُضاف لها الحروف العربية.
JAVA_TR_LANG = "ar"
JAVA_TR_TEXT = ("translation/strings.properties", "script/encounters.json")
JAVA_WORK = "libgdx"


def _jar_names(jar):
    import zipfile
    try:
        with zipfile.ZipFile(jar) as z:
            return z.namelist()
    except (OSError, zipfile.BadZipFile):
        return []


def java_tr_jar(folder):
    """ملف ‎.jar‎ للعبة تدعم حزم الترجمة (فيه translation/strings.properties وصنف TranslationManifest)،
    في المجلد نفسه أو مجلد واحد داخله (أرشيفات itch: «Tales Of Androgyny Win64/»). يعيد (jar, أسماء ملفاته) أو None."""
    dirs = [folder]
    try:
        subs = [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                if os.path.isdir(os.path.join(folder, n)) and not n.startswith((".", "_"))]
    except OSError:
        return None
    dirs += subs[:6]
    for d in dirs:
        try:
            jars = [os.path.join(d, n) for n in os.listdir(d) if n.lower().endswith(".jar")]
        except OSError:
            continue
        for jar in sorted(jars, key=lambda p: -os.path.getsize(p)):
            names = _jar_names(jar)
            if "translation/strings.properties" in names and any(n.endswith("TranslationManifest.class") for n in names):
                return jar, names
    return None


def detect_java_tr(f):
    hit = java_tr_jar(f)
    if not hit:
        return None
    jar, names = hit
    root = os.path.dirname(jar)  # المجلد الذي تبحث فيه اللعبة عن translations/
    work = os.path.join(root, "_arabizer_work", JAVA_WORK)
    rels = [n for n in JAVA_TR_TEXT if n in names]
    return {"engine": "libgdx", "label": ENGINE_PRESETS["libgdx"][0], "root": root,
            "files": [os.path.join(work, *n.split("/")) for n in rels], "note": "",
            "jar": jar, "jar_text": rels, "jar_fonts": sorted(n for n in names if n.lower().endswith(".ttf")),
            "work": work}


def java_tr_prepare(info, log=print):
    """يستخرج ملفات النصوص من ‎.jar‎ إلى مجلد عمل (اللعبة نفسها لا تتغير)."""
    import zipfile
    work, root = info["work"], info["root"]
    if not os.path.isdir(work):
        _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
    with zipfile.ZipFile(info["jar"]) as z:
        for n in info["jar_text"]:
            dst = os.path.join(work, *n.split("/"))
            if os.path.exists(dst) and os.path.getsize(dst) > 0:
                continue
            data = z.read(n)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst + ".tmp", "wb") as o:
                o.write(data)
            os.replace(dst + ".tmp", dst)
    log("libGDX: استُخرج %d ملف نصوص من %s" % (len(info["jar_text"]), os.path.basename(info["jar"])))


def java_tr_finish(info, log=print):
    """يكتب حزمة الترجمة العربية: translations/ar/manifest.json + assets/(النصوص المعرّبة + خطوط فيها العربية)."""
    import zipfile
    import shutil
    root = info["root"]
    pack = os.path.join(root, "translations", JAVA_TR_LANG)
    assets = os.path.join(pack, "assets")
    if not os.path.isdir(os.path.join(root, "translations")):
        _record_installed(root, ["translations"])
    elif not os.path.isdir(pack):
        _record_installed(root, [os.path.join("translations", JAVA_TR_LANG)])
    os.makedirs(assets, exist_ok=True)
    with open(os.path.join(pack, "manifest.json"), "w", encoding="utf-8") as f:
        # قائمة اللغات في اللعبة تعرض الاسم كما هو (بلا تشكيل): الشكل المرئي
        json.dump({"languageName": arabize("العربية", "reshape_reverse")}, f, ensure_ascii=False)
    n = 0
    for rel in info["jar_text"]:
        src = os.path.join(info["work"], *rel.split("/"))
        if os.path.isfile(src):
            dst = os.path.join(assets, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            n += 1
    fonts = 0
    try:
        ar_font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
        _ensure_module("fontTools", "fonttools")
        with zipfile.ZipFile(info["jar"]) as z:
            for rel in info.get("jar_fonts") or []:
                dst = os.path.join(assets, *rel.split("/"))
                if os.path.exists(dst):
                    fonts += 1
                    continue
                try:
                    new = font_add_arabic(z.read(rel), ar_font, keep_existing=True)
                except Exception as ex:  # noqa
                    log("libGDX: تعذر إضافة العربية إلى %s: %s" % (rel, ex))
                    continue
                if new:  # الخطوط التي فيها العربية أصلاً (Unifont) تبقى من اللعبة نفسها
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        o.write(new)
                    fonts += 1
    except Exception as ex:  # noqa
        log("libGDX: تعذر تجهيز الخطوط العربية: %s" % friendly_error(ex))
    log("libGDX: حزمة الترجمة العربية جاهزة في translations/%s (%d ملف نصوص، %d خط). "
        "اختر «%s» من خيارات اللغة داخل اللعبة." % (JAVA_TR_LANG, n, fonts, "العربية"))


# ---------- strings.properties بصيغة ICU MessageFormat ----------
def _props_unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            d = s[i + 1]
            if d == "u" and re.match(r"[0-9a-fA-F]{4}", s[i + 2:i + 6]):
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            out.append({"n": "\n", "t": "\t", "r": "\r", "f": "\f"}.get(d, d))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _props_escape(s):
    """نكتب غير ASCII بصيغة ‎\\uXXXX‎ فيقرؤها Java بأي ترميز يفتح به الملف."""
    out = []
    for i, c in enumerate(s):
        o = ord(c)
        if c == "\\":
            out.append("\\\\")
        elif c == "\n":
            out.append("\\n")
        elif c == "\t":
            out.append("\\t")
        elif c == "\r":
            out.append("\\r")
        elif c in "=:#!" and i == 0:
            out.append("\\" + c)
        elif c == " " and i == 0:
            out.append("\\ ")
        elif o > 0x7E or o < 0x20:
            if o > 0xFFFF:
                hi, lo = 0xD800 + ((o - 0x10000) >> 10), 0xDC00 + ((o - 0x10000) & 0x3FF)
                out.append("\\u%04x\\u%04x" % (hi, lo))
            else:
                out.append("\\u%04x" % o)
        else:
            out.append(c)
    return "".join(out)


def _props_lines(txt):
    """أسطر منطقية: [(أول سطر, آخر سطر, المفتاح, القيمة الخام)] مع الأسطر المكملة بـ \\ في آخرها."""
    lines = txt.split("\n")
    out, i = [], 0
    while i < len(lines):
        start = i
        line = lines[i].rstrip("\r")
        s = line.lstrip()
        if not s or s[0] in "#!":
            i += 1
            continue
        full = s
        while re.search(r"(?<!\\)(\\\\)*\\$", full) and i + 1 < len(lines):
            i += 1
            full = full[:-1] + lines[i].rstrip("\r").lstrip()
        m = re.match(r"((?:\\.|[^=:\s\\])+)\s*[=:\s]\s*(.*)$", full, re.S)
        if m:
            out.append((start, i, m.group(1), m.group(2)))
        i += 1
    return out


def _icu_args(msg):
    """يقسم رسالة ICU على مستوى واحد: [("t", نص) | ("a", "{...}" كامل)] — والأقواس داخل '...' نص حرفي."""
    parts, buf, i, n = [], [], 0, len(msg)
    while i < n:
        c = msg[i]
        if c == "'" and i + 1 < n and msg[i + 1] in "{}'":
            j = msg.find("'", i + 1) if msg[i + 1] != "'" else i + 1
            j = n - 1 if j < 0 else j
            buf.append(msg[i:j + 1])
            i = j + 1
            continue
        if c == "{":
            depth, j = 0, i
            while j < n:
                if msg[j] == "{":
                    depth += 1
                elif msg[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth != 0:
                buf.append(msg[i:])
                break
            if buf:
                parts.append(("t", "".join(buf)))
                buf = []
            parts.append(("a", msg[i:j + 1]))
            i = j + 1
            continue
        buf.append(c)
        i += 1
    if buf:
        parts.append(("t", "".join(buf)))
    return parts


_ICU_COMPLEX = re.compile(r"^\{\s*([^,{}]+?)\s*,\s*(select|plural|selectordinal)\s*,(.*)\}$", re.S)


def _icu_branches(body):
    """«one {…} other {…}» ← [(المحدِّد, الرسالة)] أو None إن لم تكن بهذه الصيغة."""
    out, i, n = [], 0, len(body)
    while i < n:
        m = re.compile(r"\s*((?:offset:\s*\d+\s+)?\\?=?[\w.\-]+)\s*\{").match(body, i)
        if not m:
            if body[i:].strip():
                return None
            break
        depth, j = 0, m.end() - 1
        while j < n:
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if depth:
            return None
        out.append((m.group(1), body[m.end():j]))
        i = j + 1
    return out or None


def icu_units(msg, path=""):
    """وحدات الترجمة في رسالة ICU: النص الرئيسي (المتغيرات البسيطة {0} تبقى فيه، والمعقدة select/plural
    تصير {#c0}) ثم نص كل فرع داخلها. يعيد [(المسار, النص)]."""
    top, units, k = [], [], 0
    for kind, s in _icu_args(msg):
        if kind == "t":
            top.append(s)
            continue
        m = _ICU_COMPLEX.match(s)
        br = _icu_branches(m.group(3)) if m else None
        if not br:
            top.append(s)
            continue
        top.append("{#c%d}" % k)
        for sel, sub in br:
            units += icu_units(sub, "%s/c%d:%s" % (path, k, sel))
        k += 1
    t = "".join(top)
    return [(path, t)] + units if looks_translatable(re.sub(r"\{[^{}]*\}", " ", t)) else units


def icu_rebuild(msg, tr, path=""):
    """يعيد بناء رسالة ICU من الترجمات (tr: المسار ← النص). ما لم يُترجم يبقى كما هو."""
    pieces, comps, k = [], {}, 0
    for kind, s in _icu_args(msg):
        if kind == "t":
            pieces.append(s)
            continue
        m = _ICU_COMPLEX.match(s)
        br = _icu_branches(m.group(3)) if m else None
        if not br:
            pieces.append(s)
            continue
        inner = ", ".join(["%s, %s" % (m.group(1), m.group(2))] +
                          [" ".join("%s {%s}" % (sel, icu_rebuild(sub, tr, "%s/c%d:%s" % (path, k, sel)))
                                    for sel, sub in br)])
        comps["{#c%d}" % k] = "{" + inner + "}"
        pieces.append("{#c%d}" % k)
        k += 1
    out = tr.get(path, "".join(pieces))
    for tok, full in comps.items():
        out = out.replace(tok, full) if tok in out else out + full  # لم يحتفظ المترجم بالرمز: لا نفقد الجزء
    return out


class IcuPropertiesHandler(Handler):
    """translation/strings.properties: مفتاح=رسالة ICU (Tales of Androgyny). نترجم النص فقط، والمتغيرات
    {0} {poss0} وصيغ select/plural تبقى كما هي، ونصوص فروعها تُترجم كلٌ وحده."""
    name = "Java .properties (ICU)"

    def _load(self, path):
        txt, bom = _read_text(path)
        return txt, bom, _props_lines(txt)

    def extract(self, path):
        txt, _, items = self._load(path)
        out = []
        for a, b, key, raw in items:
            for sub, t in icu_units(_props_unescape(raw)):
                out.append((_props_unescape(key) + sub, t))
        return out

    def write(self, path, out_path, tr):
        txt, bom, items = self._load(path)
        lines = txt.split("\n")
        drop = set()
        for a, b, key, raw in items:
            k = _props_unescape(key)
            mine = {i[len(k):]: v for i, v in tr.items() if i == k or i.startswith(k + "/")}
            if not mine:
                continue
            val = icu_rebuild(_props_unescape(raw), mine)
            cr = "\r" if lines[a].endswith("\r") else ""
            lines[a] = key + "=" + _props_escape(val) + cr
            drop.update(range(a + 1, b + 1))
        _write_text(out_path, "\n".join(l for i, l in enumerate(lines) if i not in drop), bom)


class EncounterJsonHandler(JsonHandler):
    """script/encounters.json: نصوص الحوار (text) وأسماء المتحدثين (speaker) فقط."""
    name = "libGDX encounters (JSON)"

    def want(self, parent, key, value, path):
        return key in ("text", "speaker") and looks_translatable(value)


def java_tr_handler(path):
    p = path.replace(os.sep, "/")
    if "/_arabizer_work/%s/" % JAVA_WORK not in p:
        return None
    if p.endswith(".properties"):
        return IcuPropertiesHandler()
    if p.endswith("encounters.json"):
        return EncounterJsonHandler()
    return None


# ---------- التشغيل: ألعاب Java المحزومة بـ packr (ملف json فيه mainClass) ----------
def _java_home():
    return os.path.join(CACHE_DIR, "java")


def packr_config(folder):
    """ملف إعداد packr بجانب ملف التشغيل (TalesOfAndrogyny.json): (مجلده، الإعداد) أو None.
    يبحث في المجلد نفسه ومجلد واحد داخله."""
    dirs = [folder]
    try:
        dirs += [os.path.join(folder, n) for n in sorted(os.listdir(folder))
                 if os.path.isdir(os.path.join(folder, n)) and not n.startswith((".", "_"))][:6]
    except OSError:
        return None
    for d in dirs:
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if not n.lower().endswith(".json") or n.lower() in ("package.json", "manifest.json"):
                continue
            try:
                with open(os.path.join(d, n), encoding="utf-8") as f:
                    c = json.load(f)
            except (OSError, ValueError):
                continue
            if isinstance(c, dict) and c.get("mainClass") and c.get("classPath"):
                cp = [os.path.join(d, x) for x in c["classPath"]]
                if all(os.path.isfile(x) for x in cp):
                    return d, c
    return None


def java_binary(game_dir=None, log=print, install=False):
    """Java لتشغيل لعبة على هذا الجهاز: Java المرفقة باللعبة إن كانت لنظامنا، ثم ما نزّله البرنامج،
    ثم Java مثبتة في النظام. install=True ينزّل Java مستقلة (Adoptium Temurin) داخل مجلد البرنامج."""
    import shutil
    import glob
    import subprocess
    exe = "java.exe" if os.name == "nt" else "java"
    if game_dir:
        p = os.path.join(game_dir, "jre", "bin", exe)
        if os.path.isfile(p) and (os.name == "nt" or not os.path.isfile(p + ".exe")):
            return p
    for p in glob.glob(os.path.join(_java_home(), "*", "Contents", "Home", "bin", exe)) + \
            glob.glob(os.path.join(_java_home(), "*", "bin", exe)):
        if os.access(p, os.X_OK) or os.name == "nt":
            return p
    if sys.platform == "darwin":
        try:  # /usr/bin/java موجود دائماً على الماك لكنه يطلب التثبيت إن لم تكن Java مثبتة
            r = subprocess.run(["/usr/libexec/java_home"], capture_output=True, text=True, timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                p = os.path.join(r.stdout.strip(), "bin", "java")
                if os.path.isfile(p):
                    return p
        except Exception:  # noqa
            pass
    else:
        p = shutil.which(exe)
        if p:
            return p
    if not install:
        return None
    return java_install(log)


def java_install(log=print, progress=None):
    import tarfile
    import zipfile
    import platform
    import subprocess
    osn = "mac" if sys.platform == "darwin" else "windows" if os.name == "nt" else "linux"
    arch = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x64", "amd64": "x64"}.get(platform.machine().lower(), "x64")
    url = "https://api.adoptium.net/v3/binary/latest/21/ga/%s/%s/jre/hotspot/normal/eclipse" % (osn, arch)
    os.makedirs(_java_home(), exist_ok=True)
    arc = os.path.join(_java_home(), "jre.zip" if osn == "windows" else "jre.tar.gz")
    log("تنزيل Java لتشغيل اللعبة (مرة واحدة، حوالي 50 ميغابايت)...")
    download(url, arc, progress)
    if arc.endswith(".zip"):
        with zipfile.ZipFile(arc) as z:
            z.extractall(_java_home())
    else:
        with tarfile.open(arc) as t:
            t.extractall(_java_home())
    os.remove(arc)
    p = java_binary(None, log, install=False)
    if not p:
        raise RuntimeError("تعذر تجهيز Java")
    if sys.platform == "darwin":
        subprocess.run(["/usr/bin/xattr", "-dr", "com.apple.quarantine", _java_home()], capture_output=True)
    return p


def java_launch_cmd(game_dir, cfg_, java):
    """أمر تشغيل لعبة packr بـ Java: نفس إعداداتها (الذاكرة، الصنف الرئيسي). على الماك LWJGL يحتاج
    ‎-XstartOnFirstThread‎."""
    sep = ";" if os.name == "nt" else ":"
    args = [java] + [a for a in (cfg_.get("vmArgs") or []) if isinstance(a, str)]
    if sys.platform == "darwin" and "-XstartOnFirstThread" not in args:
        args.append("-XstartOnFirstThread")
    args += ["-cp", sep.join(os.path.join(game_dir, x) for x in cfg_["classPath"]), cfg_["mainClass"]]
    return args
