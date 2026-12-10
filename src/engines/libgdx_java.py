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
        # الأزرار والقوائم بخطوط نقطية (‎.fnt‎) كانت تظهر فارغة: نضيف لها صفحة حروف عربية
        _ensure_module("PIL", "pillow")
        with zipfile.ZipFile(info["jar"]) as z:
            all_names = set(z.namelist())
        bm = java_bmfonts_arabic(info["jar"], all_names, assets, _pack_chars(assets), ar_font, log)
        if bm:
            log("libGDX: أُضيفت العربية إلى %d خطاً نقطياً (أزرار وقوائم)." % bm)
            fonts += bm
    except Exception as ex:  # noqa
        log("libGDX: تعذر تجهيز الخطوط العربية: %s" % friendly_error(ex))
    log("libGDX: حزمة الترجمة العربية جاهزة في translations/%s (%d ملف نصوص، %d خط). "
        "اختر «%s» من خيارات اللغة داخل اللعبة." % (JAVA_TR_LANG, n, fonts, "العربية"))


# ---------- الخطوط النقطية (BMFont ‎.fnt‎): أزرار وقوائم كثيرة لا تستخدم TTF ----------
_AR_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


def _is_ar_char(c):
    o = ord(c)
    return any(a <= o <= b for a, b in _AR_RANGES)


def _bm_kv(line):
    """«char id=65 x=1 …» أو «page id=0 file="a.png"» ← قاموس."""
    return {k: (v[1:-1] if v.startswith('"') else v) for k, v in re.findall(r'(\w+)=("[^"]*"|\S+)', line)}


def bmfont_add_arabic(fnt_text, page_png, chars, ttf_path, page_file):
    """يضيف إلى خط BMFont (نصي) صفحة جديدة فيها الحروف العربية المطلوبة، بحجم الخط الأصلي وخط الأساس نفسه
    ولون حروفه (وحدّها الداكن إن كان له حد)، فتظهر العربية في أزرار وقوائم الخطوط النقطية بدل الفراغ.
    يرجع (نص ‎.fnt‎ الجديد، PNG الصفحة الجديدة) أو None إن لم يلزم شيء."""
    import io
    from PIL import Image, ImageDraw, ImageFont
    lines = fnt_text.splitlines()
    info = next((_bm_kv(x) for x in lines if x.startswith("info ")), {})
    common = next((_bm_kv(x) for x in lines if x.startswith("common ")), {})
    have = {int(_bm_kv(x).get("id", -1)) for x in lines if x.startswith("char ")}
    need = sorted({c for c in chars if _is_ar_char(c) and ord(c) not in have})
    if not need or not common:
        return None
    line_h, base = int(common.get("lineHeight", 32)), int(common.get("base", 26))
    pages = [x for x in lines if x.startswith("page ")]
    page_ids = [int(_bm_kv(x).get("id", 0)) for x in pages]
    new_id = (max(page_ids) + 1) if page_ids else 0
    # لون الحروف الأصلية: الأكثر تكراراً بين البكسلات المعتمة، والحد: الأغمق منها إن كان مختلفاً بوضوح
    fill, edge = (255, 255, 255, 255), None
    try:
        img = Image.open(io.BytesIO(page_png)).convert("RGBA")
        img.thumbnail((256, 256))
        cols = [p for p in img.getdata() if p[3] > 200]
        if cols:
            from collections import Counter
            q = Counter((r // 16 * 16, g // 16 * 16, b // 16 * 16) for r, g, b, _a in cols).most_common(6)
            lum = lambda c: c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11  # noqa: E731
            top = max(q[:3], key=lambda kv: lum(kv[0]))[0]
            dark = min(q, key=lambda kv: lum(kv[0]))
            fill = tuple(min(255, v + 8) for v in top) + (255,)
            if lum(top) - lum(dark[0]) > 90 and dark[1] > len(cols) * 0.12:
                edge = tuple(dark[0]) + (255,)
    except Exception:  # noqa
        pass
    # الحجم: ارتفاع حرف كبير لاتيني في الخط الأصلي ← حجم الخط العربي، وسماكته (عريض؟) من تغطية حرف H
    cap, heavy = None, False
    byid = {}
    for x in lines:
        if x.startswith("char "):
            d_ = _bm_kv(x)
            byid[d_.get("id")] = x
    for key in ("72", "69", "65"):  # H ثم E ثم A
        x = byid.get(key)
        if x:
            d = _bm_kv(x)
            if d:
                cap = int(d.get("height", 0)) - 2 * int(info.get("outline", 0) or 0)
                try:
                    if d.get("id") == "72" and d.get("page", "0") == "0":
                        im0 = Image.open(io.BytesIO(page_png)).convert("RGBA")
                        bx = (int(d["x"]), int(d["y"]), int(d["x"]) + int(d["width"]), int(d["y"]) + int(d["height"]))
                        a = [p[3] for p in im0.crop(bx).getdata()]
                        heavy = bool(a) and sum(1 for v in a if v > 128) / len(a) > 0.5
                except Exception:  # noqa
                    pass
                break
    size = abs(int(info.get("size", line_h))) or line_h
    font = ImageFont.truetype(ttf_path, size)
    if cap and cap > 4:
        probe = font.getbbox("\u0627", anchor="ls")  # ألف
        h = probe[3] - probe[1]
        if h > 0:
            size = max(6, int(round(size * cap * 1.05 / h)))
            font = ImageFont.truetype(ttf_path, size)
    ow = max(1, size // 14) if edge else 0
    if heavy and not edge:  # خط عريض (أزرار): نسمّك العربية بحدٍّ بلون الحرف نفسه
        edge, ow = fill, max(1, size // 16)
    pad = 2 + ow
    cells, x, y, row_h, W = [], pad, pad, 0, 512
    for c in need:
        l, t, r, b = font.getbbox(c, anchor="ls")
        w, h = max(1, r - l) + 2 * ow, max(1, b - t) + 2 * ow
        if x + w + pad > W:
            x, y, row_h = pad, y + row_h + pad, 0
        cells.append((c, x, y, w, h, l, t))
        x += w + pad
        row_h = max(row_h, h)
    H = 1
    while H < y + row_h + pad:
        H *= 2
    H = max(H, min(int(common.get("scaleH", H) or H), 2048)) if H <= int(common.get("scaleH", 0) or 0) else H
    page = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(page)
    out_chars = []
    for c, cx, cy, w, h, l, t in cells:
        dr.text((cx + ow - l, cy + ow - t), c, font=font, fill=fill, anchor="ls",
                stroke_width=ow, stroke_fill=edge if edge else None)
        adv = int(round(font.getlength(c)))
        out_chars.append("char id=%d x=%d y=%d width=%d height=%d xoffset=%d yoffset=%d xadvance=%d page=%d chnl=15"
                         % (ord(c), cx, cy, w, h, l - ow, base + t - ow, adv, new_id))
    buf = io.BytesIO()
    page.save(buf, "PNG")
    out, done_pages, last_char = [], False, -1
    for i, ln in enumerate(lines):
        if ln.startswith("common "):
            ln = re.sub(r"\bpages=\d+", "pages=%d" % (len(pages) + 1), ln)
        if ln.startswith("chars "):
            ln = re.sub(r"count=\d+", "count=%d" % (len(have) + len(out_chars)), ln)
        out.append(ln)
        if ln.startswith("page ") and not done_pages and (i + 1 >= len(lines) or not lines[i + 1].startswith("page ")):
            out.append('page id=%d file="%s"' % (new_id, page_file))
            done_pages = True
        if ln.startswith("char "):
            last_char = len(out)
    if last_char < 0:
        last_char = len(out)
    out[last_char:last_char] = out_chars
    return "\n".join(out) + "\n", buf.getvalue()


def java_bmfonts_arabic(jar, names, assets, chars, ttf_path, log=print):
    """كل خطوط ‎.fnt‎ في اللعبة (عدا مكتبات com/) ← نسخ فيها العربية داخل حزمة الترجمة، مع صفحاتها الأصلية."""
    import zipfile
    import posixpath
    done = 0
    made = set()
    with zipfile.ZipFile(jar) as z:
        for rel in names:
            if not rel.lower().endswith(".fnt") or rel.startswith(("com/", "org/", "META-INF/")):
                continue
            try:
                txt = z.read(rel).decode("utf-8", "replace")
                d = posixpath.dirname(rel)
                pfiles = [_bm_kv(x).get("file", "") for x in txt.splitlines() if x.startswith("page ")]
                first = posixpath.normpath(posixpath.join(d, pfiles[0])) if pfiles else None
                png0 = z.read(first) if first and first in names else b""
                stem = posixpath.splitext(posixpath.basename(rel))[0]
                if not pfiles or not all(posixpath.normpath(posixpath.join(d, pf)) in names for pf in pfiles):
                    # صفحات الخط غير موجودة بأسمائها (مثل caligostro128_outline): نسخة منه في الحزمة تجعل
                    # اللعبة تبحث عن صفحات غير موجودة فتتوقف، فنتركه كما هو
                    continue
                # أسماء لا تطابق منطقة في atlas ولا صورة باسم الخط: Skin يحمّل الخط حينها بكل صفحاته
                # (وإلا يحمّله بصورة واحدة فيتوقف: «index can't be >= size: 1 >= 1»)
                res = bmfont_add_arabic(txt, png0, chars, ttf_path, "%s_arpage.png" % stem)
                if not res:
                    continue
                new_txt, new_png = res
                dst_dir = os.path.join(assets, *d.split("/")) if d else assets
                os.makedirs(dst_dir, exist_ok=True)
                for nm in (posixpath.basename(rel), "%s_ar.fnt" % stem):  # الثاني لملفات Skin
                    with open(os.path.join(dst_dir, nm), "w", encoding="utf-8") as f:
                        f.write(new_txt)
                with open(os.path.join(dst_dir, "%s_arpage.png" % stem), "wb") as f:
                    f.write(new_png)
                try:  # صفحة 5.78.1 القديمة باسم «X_ar.png» تجعل Skin يحمّل «X_ar.fnt» بصورة واحدة
                    os.remove(os.path.join(dst_dir, "%s_ar.png" % stem))
                except OSError:
                    pass
                for pf in pfiles:  # الصفحات الأصلية بجانب ‎.fnt‎ الجديد (اللعبة تقرأها من مجلده)
                    src = posixpath.normpath(posixpath.join(d, pf))
                    if src in names:
                        out = os.path.join(dst_dir, *pf.split("/"))
                        os.makedirs(os.path.dirname(out), exist_ok=True)
                        with open(out, "wb") as f:
                            f.write(z.read(src))
                done += 1
                made.add(rel)
            except Exception as ex:  # noqa
                log("libGDX: تعذر إضافة العربية إلى الخط النقطي %s: %s" % (rel, ex))
        # ملفات Skin (‎.json‎) تقرأ خطوطها من مجلدها هي لا من مجلد الترجمة: ننسخها بجانب الخطوط الجديدة
        # فتقرأها اللعبة من حزمة الترجمة ومعها الخطوط العربية (شاشة اختيار الفئة كانت فارغة بسبب هذا)
        for rel in sorted(names):
            if not rel.lower().endswith(".json") or rel.startswith(("com/", "org/", "META-INF/", "script/")):
                continue
            try:
                txt = z.read(rel).decode("utf-8", "replace")
            except Exception:  # noqa
                continue
            if "BitmapFont" not in txt:
                continue
            d = posixpath.dirname(rel)
            refs = re.findall(r"file\s*:\s*\"?([^,}\"\n]+?\.fnt)", txt)
            # كل خطوطه يجب أن تكون في الحزمة، وإلا تبحث اللعبة عن خط غير موجود بجانب النسخة فتتوقف
            if not refs or not all(posixpath.normpath(posixpath.join(d, f.strip())) in made for f in refs):
                continue
            out = os.path.join(assets, *rel.split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            txt = re.sub(r"(file\s*:\s*\"?)([^,}\"\n]+?)\.fnt", lambda m: m.group(1) + m.group(2).rstrip() + "_ar.fnt", txt)
            with open(out, "w", encoding="utf-8") as f:
                f.write(txt)
            # اللعبة تأخذ مسار الـ atlas من مكان ملف Skin الجديد: ننسخه مع صفحاته وإلا تتوقف عند الفتح
            atlas = rel[:-5] + ".atlas"
            if atlas in names:
                at = z.read(atlas)
                with open(os.path.join(assets, *atlas.split("/")), "wb") as f:
                    f.write(at)
                for pg in re.findall(r"(?m)^([^\s:][^:\n]*\.(?:png|jpe?g))\s*$", at.decode("utf-8", "replace")):
                    src = posixpath.normpath(posixpath.join(d, pg.strip()))
                    if src in names:
                        o = os.path.join(assets, *src.split("/"))
                        if not os.path.exists(o):
                            with open(o, "wb") as f:
                                f.write(z.read(src))
    return done


def _pack_chars(assets):
    """كل الحروف في نصوص حزمة الترجمة (properties بـ ‎\\uXXXX‎ و JSON)."""
    chars = set()
    for dp, _ds, fs in os.walk(assets):
        for f in fs:
            p = os.path.join(dp, f)
            try:
                if f.endswith(".properties"):
                    chars.update(_props_unescape(open(p, encoding="latin-1").read()))
                elif f.endswith(".json"):
                    chars.update(open(p, encoding="utf-8").read())
            except OSError:
                pass
    return chars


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
