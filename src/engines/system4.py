# @arabizer-part indent=0
# =====================================================================
# AliceSoft System 4 (Dohna Dohna، Rance X، Evenicle 2 …)
# النصوص: قسم MSG1 (أو MSG0) داخل ‎.ain‎ (مضغوط zlib بترويسة AI2). المحرك يكتب بترميز Shift-JIS ولا يعرف
# العربية، فنحجز رموزاً من كانجي المستوى الثاني (لا تستعملها النسخ الإنجليزية) لأشكال الحروف العربية،
# ونرسم الحروف العربية مكانها في مكتبة خطوط اللعبة ‎.fnl‎ (FNA). النص يُكتب مشكّلاً ومعكوساً (المحرك لا يشكّل).
# =====================================================================
S4_FIRST_CODE = 0xE040  # أول رمز محجوز (Shift-JIS) — كانجي المستوى الثاني
S4_PUNCT = {"«": '"', "»": '"', "“": '"', "”": '"', "‘": "'", "’": "'",
            "…": "...", "‏": "", "‎": "", "‭": "", "‮": "", "‬": ""}


def s4_ar_chars():
    """كل الأشكال العربية التي قد تظهر بعد التشكيل، بترتيب ثابت (الترتيب = الرمز المحجوز)."""
    cs = set()
    for forms in _FORMS.values():
        cs.update(forms)
    for forms in _LAM_ALEF.values():
        cs.update(forms)
    cs.update("،؛؟ـ")  # ، ؛ ؟ ـ
    cs.update(chr(c) for c in range(0x0660, 0x066A))  # ٠-٩
    return sorted(cs)


def _s4_codes(n):
    out, s1 = [], S4_FIRST_CODE >> 8
    while len(out) < n:
        for s2 in range(0x40, 0xFD):
            if s2 != 0x7F:
                out.append((s1 << 8) | s2)
        s1 += 1
    return out[:n]


S4_MAP = dict(zip(s4_ar_chars(), _s4_codes(len(s4_ar_chars()))))


def _s4_run_re(n=4):
    by = {}
    for c in S4_MAP.values():
        by.setdefault(c >> 8, []).append(c & 0xFF)
    alts = [re.escape(bytes([hi])) + b"[" + b"".join(re.escape(bytes([x])) for x in sorted(lo)) + b"]"
            for hi, lo in sorted(by.items())]
    return re.compile(b"(?:" + b"|".join(alts) + b"){%d}" % n)


# أربعة رموز محجوزة متتالية = كلمة عربية كتبناها نحن. في اليابانية الحقيقية هذه كانجي نادر لا يتتابع هكذا.
S4_RUN_RE = _s4_run_re()


def s4_has_arabic(b):
    """في البايتات نص عربي كتبه البرنامج بالرموز المحجوزة (WOLF 2.x و System 4)؟ هذا لا يكون في ملف أصلي أبداً."""
    return bool(S4_RUN_RE.search(b))


def s4_clean_memory(mem):
    """ذاكرة الترجمة بلا ما مصدره عربي مرموز: ملف معرّب قُرئ كانجي وتُرجم هذياناً (Leanna's Slice of Life)."""
    def ours(t):
        return isinstance(t, str) and s4_has_arabic(t.encode("cp932", "replace"))
    return {k: v for k, v in mem.items() if not ours(k)} if isinstance(mem, dict) else mem


def s4_encode(text):
    """نص مشكّل (بترتيب العرض) ← بايتات Shift-JIS، والحروف العربية برموزها المحجوزة."""
    out = bytearray()
    for ch in text:
        if ch in S4_MAP:
            c = S4_MAP[ch]
            out += bytes((c >> 8, c & 0xFF))
            continue
        if _is_harakah(ch):
            continue  # الحركات لا تُرسم فوق الحرف في هذا المحرك
        ch = S4_PUNCT.get(ch, ch)
        try:
            out += ch.encode("cp932")
        except UnicodeEncodeError:
            out += b"?"
    return bytes(out)


def s4_unicode_map():
    """{الرمز المحجوز بصيغة يونيكود (كما يفكه المحرك من Shift-JIS): الحرف العربي} — لرسمها في خط TTF."""
    out = {}
    for ch, c in S4_MAP.items():
        try:
            u = bytes((c >> 8, c & 0xFF)).decode("cp932")
        except UnicodeDecodeError:
            continue
        if len(u) == 1:
            out[ord(u)] = ord(ch)
    return out


def font_alias_cps(data, alias):
    """خط TTF تشير فيه رموز إضافية إلى أشكال حروف موجودة فيه: alias = {رمز جديد: رمز موجود}."""
    from fontTools.ttLib import TTFont
    f = TTFont(io.BytesIO(data))
    cm = f.getBestCmap() or {}
    for t in f["cmap"].tables:
        if not t.isUnicode():
            continue
        for new, old in alias.items():
            g = cm.get(old)
            if g and (t.format != 4 or new <= 0xFFFF):
                t.cmap[new] = g
    out = io.BytesIO()
    f.save(out)
    return out.getvalue()


def font_add_missing(data, src):
    """خط TTF ‎data‎ وفيه كل حرف ينقصه من خط TTF آخر ‎src‎ (بمقاسه). ما فيه من حروف لا يتغير."""
    from fontTools.ttLib import TTFont
    from fontTools.ttLib.scaleUpem import scale_upem
    f, s = TTFont(io.BytesIO(data)), TTFont(src)
    cm, new = f.getBestCmap() or {}, {}
    if s["head"].unitsPerEm != f["head"].unitsPerEm:
        scale_upem(s, f["head"].unitsPerEm)
    gs, gd, names = s["glyf"], f["glyf"], {}

    def take(g):  # الحرف وأجزاؤه المركبة، بأسماء لا تختلط بأسماء الخط الأول
        if g not in names:
            names[g] = "ja." + g
            x = gs[g]
            x.removeHinting()  # تعليمات الرسم تخص خطها
            if x.isComposite():
                for c in x.components:
                    c.glyphName = take(c.glyphName)
            gd[names[g]] = x
            f["hmtx"][names[g]] = s["hmtx"][g]
        return names[g]
    room = 0xFFFF - len(f.getGlyphOrder()) - 1000  # حد عدد الأشكال في الخط، مع هامش للأجزاء
    for c, g in sorted((s.getBestCmap() or {}).items()):
        if c not in cm and c <= 0xFFFF and len(names) < room:
            new[c] = take(g)
    for t in f["cmap"].tables:
        if t.isUnicode():
            t.cmap.update(new)
    for t in ("hdmx", "LTSH", "VDMX", "DSIG"):  # جداول بعدد الأشكال القديم، وتوقيع لم يعد صحيحاً
        if t in f:
            del f[t]
    out = io.BytesIO()
    f.save(out)
    return out.getvalue()


def s4_glyph_index(code):
    """رمز Shift-JIS ← رقم الحرف في ‎.fnl‎: 0x20-0x7E، ثم 0xA1-0xDF، ثم جدول JIS (94×94)."""
    if code < 0x100:
        if 0x20 <= code <= 0x7E:
            return code - 0x20
        if 0xA1 <= code <= 0xDF:
            return 95 + code - 0xA1
        return None
    s1, s2 = code >> 8, code & 0xFF
    if s1 >= 0xE0:
        s1 -= 0x40
    if s2 >= 0x9F:
        ku, ten = (s1 - 0x81) * 2 + 2, s2 - 0x9E
    else:
        ku, ten = (s1 - 0x81) * 2 + 1, s2 - 0x40 - (1 if s2 > 0x7F else 0)
    return 158 + (ku - 1) * 94 + (ten - 1)


# ---------- ‎.ain‎ ----------
def s4_ain_load(path):
    """يعيد (بيانات ‎.ain‎ مفكوكة، مضغوط؟). يدعم AI2 (zlib) والملف غير المضغوط (VERS…)."""
    import zlib
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:4] == b"AI2\0":
        return zlib.decompress(raw[16:]), True
    if raw[:4] == b"VERS":
        return raw, False
    raise ValueError("ملف ‎.ain‎ مشفّر (إصدار قديم من System 4) — غير مدعوم")


def s4_ain_save(path, data, compressed=True):
    import struct
    import zlib
    if compressed:
        z = zlib.compress(data, 9)
        out = b"AI2\0" + struct.pack("<III", 0, len(data), len(z)) + z
    else:
        out = data
    with open(path + ".tmp", "wb") as o:
        o.write(out)
    os.replace(path + ".tmp", path)


_S4_TAGS = (b"VERS", b"KEYC", b"CODE", b"FUNC", b"GLOB", b"GSET", b"STRT", b"MSG0", b"MSG1", b"MAIN", b"MSGF",
            b"HLL0", b"SWI0", b"GVER", b"STR0", b"FNAM", b"OJMP", b"FNCT", b"DELG", b"OBJG", b"ENUM")


def s4_messages(data):
    """رسائل الحوار: (بداية القسم، نهايته، [بايتات كل رسالة]، نوع القسم، الحقول الإضافية)."""
    import struct
    for tag in (b"MSG1", b"MSG0"):
        start = 0
        while True:
            i = data.find(tag, start)
            if i < 0:
                break
            start = i + 1
            o = i + 4
            try:
                n, = struct.unpack_from("<I", data, o)
                o += 4
                extra = b""
                if tag == b"MSG1":
                    extra = data[o:o + 4]
                    o += 4
                msgs = []
                for _ in range(n):
                    if tag == b"MSG1":
                        ln, = struct.unpack_from("<I", data, o)
                        o += 4
                        b = data[o:o + ln]
                        if len(b) != ln:
                            raise ValueError
                        msgs.append(bytes((x - 0x60 - k) & 0xFF for k, x in enumerate(b)))
                        o += ln
                    else:
                        e = data.index(b"\0", o)
                        msgs.append(data[o:e])
                        o = e + 1
            except (struct.error, ValueError):
                continue
            if data[o:o + 4] in _S4_TAGS or o == len(data):  # القسم انتهى عند بداية قسم معروف: هذا هو
                return i, o, msgs, tag, extra
    return None


def s4_build_messages(tag, msgs, extra):
    import struct
    out = bytearray(tag + struct.pack("<I", len(msgs)))
    if tag == b"MSG1":
        out += extra
        for m in msgs:
            out += struct.pack("<I", len(m)) + bytes((x + 0x60 + k) & 0xFF for k, x in enumerate(m))
    else:
        for m in msgs:
            out += m + b"\0"
    return bytes(out)


_S4_END = re.compile(r'(\s|["」』)])$')


def s4_groups(texts):
    """أسطر الرسالة الواحدة (كل سطر رسالة مستقلة في المحرك) ← فقرات تُترجم معاً: [(البداية، العدد)]."""
    groups, i, n = [], 0, len(texts)
    while i < n:
        j = i
        while j < n - 1 and j - i < 7 and texts[j].strip() and not _S4_END.search(texts[j]) \
                and texts[j + 1].strip() and not texts[j + 1].lstrip().startswith(('"', "「")):
            j += 1
        groups.append((i, j - i + 1))
        i = j + 1
    return groups


class System4Handler(Handler):
    """حوار ألعاب AliceSoft (System 4): رسائل ‎.ain‎؛ كل فقرة تُترجم كاملة ثم توزَّع على أسطرها الأصلية."""
    name = "AliceSoft System 4"

    def _load(self, path):
        data, comp = s4_ain_load(path)
        sec = s4_messages(data)
        if not sec:
            raise ValueError("لم أجد قسم الرسائل في ‎.ain‎")
        texts = [m.decode("cp932", "replace") for m in sec[2]]
        return data, comp, sec, texts

    def extract(self, path):
        _d, _c, _s, texts = self._load(path)
        out = []
        for st, cnt in s4_groups(texts):
            src = " ".join(t.strip() for t in texts[st:st + cnt]).strip()
            if re.search(r"[A-Za-z]{2}", src):
                out.append(("%d:%d" % (st, cnt), src))
        return out

    def write(self, path, out_path, tr):
        data, comp, (a, b, msgs, tag, extra), texts = self._load(path)
        msgs = list(msgs)
        for eid, t in tr.items():
            st, cnt = (int(x) for x in eid.split(":"))
            orig = texts[st:st + cnt]
            if not has_arabic(t):
                continue
            width = max(24, max(len(x.strip()) for x in orig))
            lines = arabize(re.sub(r"\s*\n\s*", " ", t).strip(), "reshape_reverse", width, True).split("\n")
            if len(lines) > cnt:  # أسطر أكثر من الأصل: الزائد يلحق بالسطر الأخير (اللعبة تعرض ما تسمح به)
                extra_l = lines[cnt - 1:]
                lines = lines[:cnt - 1] + [" ".join(reversed(extra_l))]
            lines += [""] * (cnt - len(lines))
            for k in range(cnt):
                tail = orig[k][len(orig[k].rstrip()):]  # المسافة في آخر الفقرة علامة نهاية للمحرك
                msgs[st + k] = s4_encode(lines[k]) + tail.encode("cp932", "replace")
        new = data[:a] + s4_build_messages(tag, msgs, extra) + data[b:]
        s4_ain_save(out_path, new, comp)


# ---------- ‎.fnl‎ (مكتبة خطوط FNA) ----------
def fnl_read_table(path):
    """يعيد (fonts, table_end): fonts = [[{height, uk, glyphs:[[w,pos,size]], off}]] — off = موضع جدول الوجه."""
    import struct
    with open(path, "rb") as fh:
        head = fh.read(20)
        if head[:4] != b"FNA\0":
            raise ValueError("ليس ملف خطوط FNA")
        nfonts, = struct.unpack_from("<I", head, 16)
        o, fonts = 20, []
        for _ in range(nfonts):
            fh.seek(o)
            nfaces, = struct.unpack("<I", fh.read(4))
            o += 4
            faces = []
            for _ in range(nfaces):
                fh.seek(o)
                hgt, uk, ng = struct.unpack("<III", fh.read(12))
                o += 12
                tab = fh.read(10 * ng)
                gl = [list(struct.unpack_from("<HII", tab, 10 * j)) for j in range(ng)]
                faces.append({"height": hgt, "uk": uk, "glyphs": gl, "off": o})
                o += 10 * ng
            fonts.append(faces)
    return fonts, o


def _fnl_bitmap(fh, g, h):
    import zlib
    w, pos, size = g
    fh.seek(pos)
    d = zlib.decompress(fh.read(size))
    st = len(d) // h if h else 0
    rows = [d[i * st:(i + 1) * st] for i in range(h)][::-1]  # مخزّنة من الأسفل للأعلى
    return [[(r[x >> 3] >> (7 - (x & 7))) & 1 for x in range(st * 8)] for r in rows]


def _fnl_metrics(fh, face):
    """خط الأساس وارتفاع الحرف الكبير وسماكة الخط من حرف H في هذا الوجه."""
    h = face["height"]
    bm = _fnl_bitmap(fh, face["glyphs"][ord("H") - 0x20], h)
    ink = [y for y, r in enumerate(bm) if any(r)]
    if not ink:
        return int(h * 0.8), int(h * 0.55), 0.0
    cov = sum(map(sum, bm)) / float(max(1, (ink[-1] - ink[0] + 1) * face["glyphs"][ord("H") - 0x20][0]))
    return ink[-1] + 1, ink[-1] - ink[0] + 1, cov


def fnl_add_arabic(src, dst, fonts_ttf, log=print):
    """ينسخ ‎.fnl‎ ويرسم الحروف العربية (كل الأشكال) مكان الرموز المحجوزة في كل الخطوط وكل الأحجام."""
    import shutil
    import struct
    import zlib
    from PIL import Image, ImageDraw, ImageFont
    fonts, _end = fnl_read_table(src)
    tmp = dst + ".tmp"
    shutil.copyfile(src, tmp)
    chars = s4_ar_chars()
    n = 0
    with open(src, "rb") as fin, open(tmp, "r+b") as fo:
        fo.seek(0, 2)
        tail = fo.tell()
        for faces in fonts:
            for face in faces:
                h = face["height"]
                base, cap, cov = _fnl_metrics(fin, face)
                ttf = fonts_ttf[0]
                if len(fonts_ttf) > 1:  # خط عريض إن كان خط اللعبة أسمك من العادي
                    probe = ImageFont.truetype(fonts_ttf[0], max(8, cap))
                    im = Image.new("L", (cap * 2, cap * 2))
                    ImageDraw.Draw(im).text((0, cap * 2 - 2), "H", font=probe, fill=255, anchor="ls")
                    bb = im.getbbox() or (0, 0, 1, 1)
                    reg = sum(1 for v in im.crop(bb).getdata() if v > 127) / float(max(1, (bb[2] - bb[0]) * (bb[3] - bb[1])))
                    if cov > reg * 1.25:
                        ttf = fonts_ttf[1]
                size = max(8, cap)
                font = ImageFont.truetype(ttf, size)
                l_, t_, r_, b_ = font.getbbox("ﺍ", anchor="ls")  # ألف
                if b_ - t_ > 0:
                    size = max(8, int(round(size * cap * 1.08 / (b_ - t_))))
                    font = ImageFont.truetype(ttf, size)
                # الذيول تحت السطر (ي، ى، ن) والهمزات فوقه يجب أن تبقى داخل ارتفاع الوجه، وإلا قُصّت (نقاط الياء)
                core = [c for c in chars if not 0xFB50 <= ord(c) <= 0xFBFF]  # الأشكال الفارسية الطويلة لا تحدد الحجم
                lo = max(font.getbbox(c, anchor="ls")[3] for c in core)
                hi = -min(font.getbbox(c, anchor="ls")[1] for c in core)
                fit = max(0.8, min(1.0, (h - base - 1) / float(max(1, lo)), base / float(max(1, hi))))
                if fit < 1.0:
                    size = max(6, int(size * fit))
                    font = ImageFont.truetype(ttf, size)
                for ch in chars:
                    idx = s4_glyph_index(S4_MAP[ch])
                    if idx is None or idx >= len(face["glyphs"]):
                        continue
                    adv = max(1, int(round(font.getlength(ch))))
                    st = -(-adv // 32) * 4
                    im = Image.new("L", (st * 8, h), 0)
                    # ذيل الحرف يتجاوز أسفل الوجه (نقاط الياء الأخيرة): نرفعه بقدر التجاوز بدل قصّه
                    over = max(0, base + font.getbbox(ch, anchor="ls")[3] - (h - 1))
                    ImageDraw.Draw(im).text((0, base - over), ch, font=font, fill=255, anchor="ls")
                    # 1 بت لكل نقطة (أعلى بت أولاً)، والأسطر من الأسفل للأعلى كما يخزّنها المحرك
                    rows = im.point(lambda v: 255 if v > 110 else 0).convert("1") \
                        .transpose(getattr(Image, "Transpose", Image).FLIP_TOP_BOTTOM).tobytes()
                    z = zlib.compress(bytes(rows), 9)
                    fo.seek(tail)
                    fo.write(z)
                    fo.seek(face["off"] + 10 * idx)
                    fo.write(struct.pack("<HII", adv, tail, len(z)))
                    tail += len(z)
                    n += 1
        fo.seek(8)
        fo.write(struct.pack("<I", tail))
    os.replace(tmp, dst)
    log("System 4: رُسمت الحروف العربية في خط اللعبة (%d حرفاً في كل الأحجام)." % n)
    return n


def detect_system4(f, names):
    ini = os.path.join(f, "AliceStart.ini")
    ain = None
    if os.path.isfile(ini):
        try:
            with open(ini, "rb") as fh:
                m = re.search(rb'CodeName\s*=\s*"([^"]+)"', fh.read())
            if m and os.path.isfile(os.path.join(f, m.group(1).decode("cp932", "replace"))):
                ain = os.path.join(f, m.group(1).decode("cp932", "replace"))
        except OSError:
            pass
    if not ain:
        ains = [n for n in names if n.lower().endswith(".ain")]
        if not ains:
            return None
        ain = os.path.join(f, ains[0])
    fnls = [os.path.join(f, n) for n in names if n.lower().endswith(".fnl")]
    info = {"engine": "system4", "label": ENGINE_PRESETS["system4"][0], "root": f, "files": [], "note": ""}
    if not fnls:
        info["note"] = ("لعبة AliceSoft (System 4) قديمة تستخدم خطوط النظام اليابانية، فلا تستطيع عرض العربية.\n"
                        "استخدم «ترجمة الشاشة» من صفحة اللعبة.")
        return info
    try:
        s4_ain_load(ain)
    except Exception as e:  # noqa
        info["note"] = "AliceSoft System 4: %s\nاستخدم «ترجمة الشاشة» من صفحة اللعبة." % e
        return info
    info["files"] = [ain] + fnls
    info["s4_fonts"] = fnls
    return info


def install_system4_font(info, log=print):
    """بعد كتابة ‎.ain‎: خطوط اللعبة ‎.fnl‎ ← نسخ فيها الحروف العربية (الأصل في النسخة الاحتياطية)."""
    root = info["root"]
    bdir = os.path.join(root, BACKUP_DIR)
    _ensure_module("PIL", "pillow")
    ttfs = []
    for url, name, _dst in GAME_FONTS:
        try:
            ttfs.append(_cached(url, name, log))
        except Exception as e:  # noqa
            log("تعذر تنزيل الخط %s: %s" % (name, e))
    if not ttfs:
        ttfs = [_cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)]
    stamp = "%s|%d" % (VERSION, len(S4_MAP))
    mpath = os.path.join(bdir, "system4_fonts.json")
    try:
        marks = json.load(open(mpath, encoding="utf-8"))
    except (OSError, ValueError):
        marks = {}
    for p in info.get("s4_fonts") or []:
        rel = os.path.relpath(p, root)
        b = os.path.join(bdir, rel)
        try:
            if marks.get(rel) == stamp and os.path.getsize(p) > os.path.getsize(b):
                continue  # رُسمت سابقاً بهذا الإصدار
        except OSError:
            pass
        fnl_add_arabic(b if os.path.isfile(b) else p, p, ttfs, log)
        marks[rel] = stamp
        with open(mpath, "w", encoding="utf-8") as o:
            json.dump(marks, o)
