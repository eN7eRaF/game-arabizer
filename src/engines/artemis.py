# @arabizer-part indent=0
# ================= Artemis Engine (أرشيفات ‎root.pfs‎ + نصوص ‎scenario/*.txt‎) =================
# المحرك يحمّل root.pfs ثم root.pfs.000، root.pfs.001 … والأحدث يغلب: نكتب أرشيفاً جديداً بعد آخر أرشيف فيه
# النصوص المعرّبة وخطاً فيه الحروف العربية، فلا نلمس ملفات اللعبة.
# نسخ Artemis القديمة تقرأ النصوص بترميز Shift-JIS فقط: الحروف العربية (بأشكالها المتصلة) تُكتب بحروف كانجي نادرة،
# وفي الخط الذي نضعه مكان خط اللعبة ترسم هذه الحروف أشكالاً عربية.
ARTEMIS_TEXT_DIRS = ("scenario/",)
ARTEMIS_MARK = "arabizer.txt"
ARTEMIS_WORK_EXT = ".artemis"


def pfs_list(path):
    """فهرس أرشيف PFS (الإصدار pf2: بلا تشفير). يعيد (الإصدار، [{name, off, size}])."""
    import struct
    with open(path, "rb") as f:
        head = f.read(15)
        if head[:3] != b"pf2":
            return head[:3].decode("latin-1"), []
        isz, _res, cnt = struct.unpack("<III", head[3:15])
        data = f.read(isz - 8)
    out, p = [], 0
    for _ in range(cnt):
        n = struct.unpack_from("<I", data, p)[0]
        p += 4
        name = data[p:p + n].decode("cp932", "replace").replace("\\", "/")
        p += n
        _a, _b, _c, off, size = struct.unpack_from("<5I", data, p)
        p += 20
        out.append({"name": name, "off": off, "size": size})
    return "pf2", out


def pfs_read(path, e):
    with open(path, "rb") as f:
        f.seek(e["off"])
        return f.read(e["size"])


def pfs_write(path, files):
    """أرشيف pf2 جديد: files = {المسار بشرطة /: بايتات}."""
    import struct
    names = sorted(files)
    ent = bytearray()
    for n in names:
        nb = n.replace("/", "\\").encode("cp932")
        ent += struct.pack("<I", len(nb)) + nb + struct.pack("<5I", 0x10, 0, 0, 0, 0)
    isz = 8 + len(ent)
    off = 7 + isz
    p = 0
    for n in names:
        p += 4 + len(n.replace("/", "\\").encode("cp932"))
        struct.pack_into("<II", ent, p + 12, off, len(files[n]))
        p += 20
        off += len(files[n])
    tmp = path + ".arabizer_tmp"
    with open(tmp, "wb") as o:
        o.write(b"pf2" + struct.pack("<III", isz, 0, len(names)) + bytes(ent))
        for n in names:
            o.write(files[n])
    os.replace(tmp, path)


def artemis_volumes(root, skip=None):
    """root.pfs ثم root.pfs.000، .001 … بترتيب التحميل (أرشيفنا مستبعد)."""
    try:
        names = os.listdir(root)
    except OSError:
        return []
    vols = []
    for n in names:
        m = re.match(r"(?i)root\.pfs(?:\.(\d+))?$", n)
        if m and n != skip:
            vols.append((-1 if m.group(1) is None else int(m.group(1)), n))
    return [os.path.join(root, n) for _, n in sorted(vols)]


def _artemis_own(root):
    try:
        return open(os.path.join(root, BACKUP_DIR, "artemis_patch.txt"), encoding="utf-8").read().strip() or None
    except OSError:
        return None


def artemis_index(root):
    """{المسار: (الأرشيف، المدخل)} — الأرشيف الأحدث يغلب."""
    own = _artemis_own(root)
    idx = {}
    for v in artemis_volumes(root, skip=own):
        try:
            ver, ents = pfs_list(v)
        except Exception:  # noqa
            continue
        if any(e["name"] == ARTEMIS_MARK for e in ents):
            continue  # أرشيف كتبناه سابقاً (حتى لو ضاع سجله)
        for e in ents:
            idx[e["name"]] = (v, e)
    return idx


def _artemis_decode(raw):
    for enc in ("utf-8-sig", "cp932"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("cp932", "replace")


def detect_artemis(f, names):
    if not any(n.lower() == "root.pfs" for n in names):
        return None
    try:
        with open(os.path.join(f, next(n for n in names if n.lower() == "root.pfs")), "rb") as fh:
            ver = fh.read(3)
    except OSError:
        return None
    base = {"engine": "artemis", "label": ENGINE_PRESETS["artemis"][0], "root": f, "files": []}
    if ver != b"pf2":
        return dict(base, note="أرشيفات هذه اللعبة (Artemis بصيغة %s) مشفّرة، ولا يدعمها البرنامج بعد.\n"
                               "استخدم «ترجمة الشاشة» من صفحة اللعبة، واستخدم «الإبلاغ عن مشكلة» لندعمها."
                               % ver.decode("latin-1", "replace"))
    idx = artemis_index(f)
    src = sorted(n for n in idx if n.lower().endswith(".txt") and n.lower().startswith(ARTEMIS_TEXT_DIRS))
    if not src:
        return dict(base, note="لم أجد نصوص القصة (scenario) داخل أرشيفات Artemis.")
    work = os.path.join(f, "_arabizer_work", "artemis")
    return dict(base, note="", files=[os.path.join(work, *k.split("/")) + ARTEMIS_WORK_EXT for k in src],
                artemis_src=src, work=work)


def artemis_prepare(info, log=print):
    """يستخرج نصوص القصة بترميز UTF-8 إلى مجلد عمل (ملفات ‎.artemis‎ يقرؤها ArtemisHandler)."""
    root, work = info["root"], info["work"]
    if not os.path.isdir(work):
        _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
    idx = artemis_index(root)
    files = []
    for k in info["artemis_src"]:
        dst = os.path.join(work, *k.split("/")) + ARTEMIS_WORK_EXT
        files.append(dst)
        if not os.path.exists(dst) and k in idx:
            txt = _artemis_decode(pfs_read(*idx[k]))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst + ".tmp", "w", encoding="utf-8", newline="") as o:
                o.write(txt)
            os.replace(dst + ".tmp", dst)
    info["files"] = files
    log("Artemis: استُخرج %d ملف نصوص" % len(files))


_ART_TAG = re.compile(r'\[(?:"[^"\n]*"|[^\[\]"\n])*\]')  # أوامر بقيم فيها أقواس: [&autoinsert command="[行頭]"]
_ART_RUBY = re.compile(r"\[ruby\s+text=\"[^\"]*\"\]([^\[]*)\[/ruby\]")
_ART_ATTR = re.compile(r"(\[(?:title|sel_text)\b[^\]]*?\btext=\")([^\"]*)(\")")
_ART_NAME = re.compile(r"^(\s*#name\s+)([^,\n]+)(,.*)?$")


class ArtemisHandler(Handler):
    """نصوص Artemis: كل مجموعة أسطر متتالية بين الأوامر رسالة واحدة، واسم المتحدث في ‎#name الاسم،المعرّف‎،
    وعناوين المشاهد ونصوص الخيارات في الخاصية text."""
    name = "Artemis"

    def _units(self, lines):
        """يعيد [(النوع، المفتاح، أرقام الأسطر، النص)]."""
        out, block, in_lua, nb = [], [], False, 0

        def flush():
            nonlocal block, nb
            if block:
                txt = [lines[i].strip() for i in block]
                joiner = " " if re.search(r"[A-Za-z]", "".join(txt)) else ""
                out.append(("b", "b%d" % nb, list(block), joiner.join(_ART_RUBY.sub(r"\1", t) for t in txt)))
                nb += 1
                block = []
        for i, ln in enumerate(lines):
            s = ln.strip()
            low = s.lower()
            if in_lua:
                if low.startswith("[/lua]"):
                    in_lua = False
                continue
            if low.startswith("[lua]"):
                flush()
                in_lua = True
                continue
            if not s or s.startswith(("//", "*", ";")):
                flush()
                continue
            if s.startswith("#"):
                flush()
                m = _ART_NAME.match(ln)
                if m and not m.group(2).strip().startswith("『"):
                    out.append(("n", "n%d" % i, [i], m.group(2).strip()))
                continue
            if s.startswith("["):
                rest = _ART_TAG.sub("", s).strip()
                if not rest:  # سطر أوامر فقط (قد يحمل عنوان مشهد أو نص خيار)
                    flush()
                    for k, m in enumerate(_ART_ATTR.finditer(ln)):
                        if re.search(r"\w", m.group(2)):
                            out.append(("a", "a%d.%d" % (i, k), [i], m.group(2)))
                    continue
            block.append(i)
        flush()
        return out

    def extract(self, path):
        txt, _ = _read_text(path)
        return [(key, t) for kind, key, _ln, t in self._units(txt.split("\n")) if t.strip()]

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        lines = txt.split("\n")
        repl = {}
        for kind, key, nos, _t in self._units(lines):
            v = tr.get(key)
            if v is None:
                continue
            if kind == "n":
                m = _ART_NAME.match(lines[nos[0]])
                repl[nos[0]] = [m.group(1) + v.replace(",", "،").replace("\n", " ") + (m.group(3) or "")]
            elif kind == "a":
                k = int(key.split(".")[1])
                ms = list(_ART_ATTR.finditer(lines[nos[0]]))
                m = ms[k]
                ln = lines[nos[0]]
                repl[nos[0]] = [ln[:m.start(2)] + v.replace("\"", "”").replace("\n", " ") + ln[m.end(2):]]
            else:
                lead = re.match(r"\s*", lines[nos[0]]).group(0)
                new = []
                for x in v.split("\n"):
                    x = x.strip()
                    if x[:1] in ("/", "*", "#", ";", "["):
                        x = " " + x  # لا يُقرأ السطر أمراً
                    new.append(lead + x)
                repl[nos[0]] = new
                for i in nos[1:]:
                    repl[i] = []
        out = []
        for i, ln in enumerate(lines):
            out.extend(repl.get(i, [ln]))
        _write_text(out_path, "\n".join(out), bom)


def _artemis_pool(avoid):
    """حروف كانجي نادرة (المستوى الثاني في Shift-JIS) لا تظهر في نصوص اللعبة، بديلاً عن الحروف العربية."""
    out = []
    for lead in range(0xEA, 0xE0 - 1, -1):
        for trail in list(range(0x40, 0x7F)) + list(range(0x80, 0xFD)):
            try:
                ch = bytes((lead, trail)).decode("cp932")
            except UnicodeDecodeError:
                continue
            if len(ch) == 1 and "\u4e00" <= ch <= "\u9fff" and ch not in avoid:
                out.append(ch)
    return out


def artemis_encode(texts, avoid):
    """يحوّل النصوص المعرّبة إلى Shift-JIS: كل حرف عربي ← حرف كانجي بديل. يعيد ({المسار: بايتات}، {بديل: عربي})."""
    ar = sorted({ch for t in texts.values() for ch in t
                 if "\u0600" <= ch <= "\u06ff" or "\ufb50" <= ch <= "\ufdff" or "\ufe70" <= ch <= "\ufeff"})
    pool = _artemis_pool(avoid)
    if len(ar) > len(pool):
        raise RuntimeError("حروف عربية أكثر من البدائل المتاحة")
    fwd = dict(zip(ar, pool))
    out = {}
    for k, t in texts.items():
        t = "".join(fwd.get(ch, ch) for ch in t.replace("\u200f", "").replace("\u200e", "").replace("\u202d", ""))
        out[k] = t.replace("\r\n", "\n").replace("\n", "\r\n").encode("cp932", "replace")
    return out, {ph: a for a, ph in fwd.items()}


def artemis_msg_patch(raw):
    """طبقة الرسائل: محاذاة لليمين. تقارب الحروف (kerning) يبقى كما في اللعبة: بدونه ظهرت فراغات بين الحروف
    العربية المتصلة (تقرير Busty Mom Impregnation Netori)."""
    t = _artemis_decode(raw)
    t2 = re.sub(r'(\balign\s*=\s*")left(")', r"\1right\2", t)
    if t2 == t:
        return None
    return t2.encode("cp932", "replace")


def artemis_finish(info, log=print):
    """يكتب أرشيف الترقيع: النصوص المعرّبة + خط اللعبة وفيه الحروف العربية + طبقة رسائل لليمين."""
    root, work = info["root"], info["work"]
    idx = artemis_index(root)
    texts = {}
    for k in info["artemis_src"]:
        p = os.path.join(work, *k.split("/")) + ARTEMIS_WORK_EXT
        if os.path.isfile(p):
            texts[k] = _read_text(p)[0]
    if not texts:
        return
    avoid = set()
    for n, (v, e) in idx.items():
        if n.lower().endswith((".txt", ".iet", ".csv", ".ini")):
            avoid.update(ch for ch in _artemis_decode(pfs_read(v, e)) if "\u4e00" <= ch <= "\u9fff")
    files, back = artemis_encode(texts, avoid)
    fonts = sorted(n for n in idx if n.lower().endswith((".ttf", ".otf")))
    if back and fonts and _ensure_module("fontTools", "fonttools", log):
        ar_font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
        for n in fonts:
            try:
                nf = font_add_arabic(pfs_read(*idx[n]), ar_font, remap={ord(ph): ord(a) for ph, a in back.items()})
                if nf:
                    files[n] = nf
            except Exception as ex:  # noqa
                log("Artemis: تعذر إضافة الحروف العربية للخط %s: %s" % (n, friendly_error(ex)))
    for n in idx:
        if n.lower() == "system/msg.iet":
            new = artemis_msg_patch(pfs_read(*idx[n]))
            if new:
                files[n] = new
    files[ARTEMIS_MARK] = ("Game Arabizer %s\r\n" % VERSION).encode("ascii")
    own = _artemis_own(root)
    if own and os.path.isfile(os.path.join(root, own)):
        target = os.path.join(root, own)  # نحدّث أرشيفنا السابق
    else:
        nums = [int(m.group(1)) for m in (re.match(r"(?i)root\.pfs\.(\d+)$", n) for n in os.listdir(root)) if m]
        target = os.path.join(root, "root.pfs.%03d" % (max(nums + [-1]) + 1))
    pfs_write(target, files)
    rel = os.path.basename(target)
    os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
    with open(os.path.join(root, BACKUP_DIR, "artemis_patch.txt"), "w", encoding="utf-8") as o:
        o.write(rel)
    _record_installed(root, [rel])
    log("Artemis: كُتب أرشيف الترقيع %s (%d ملف، %d حرفاً عربياً)" % (rel, len(files), len(back)))
