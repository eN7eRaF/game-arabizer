# @arabizer-part indent=0
# ---------------- GameMaker (data.win / game.unx / game.ios) ----------------
# الملف أرشيف IFF: «FORM» ثم كتل (GEN8, STRG, FONT, TPAG, TXTR, CODE, AUDO ...) فيها مؤشرات مطلقة.
# لا نعيد بناء الملف (تختلف حقوله بين إصدارات GameMaker): نضيف ما نحتاجه في آخر الكتلة الأخيرة ونغيّر مؤشرات قليلة:
#   - النصوص: نصوص الكود (push.s برقم النص في STRG) تُكتب نصوصاً جديدة في الذيل ويُوجَّه مؤشرها في STRG إليها.
#     النص الذي تشير إليه كتل أخرى مباشرة (أسماء الكائنات والصور) لا يُترجم.
#   - الخطوط: خطوط GameMaker صور حروف جاهزة بلا عربية. نرسم الحروف العربية (أشكالها المتصلة) في مكان فارغ من صفحة
#     الصورة نفسها، ونكتب سجل خط جديداً في الذيل فيه حروف الخط القديمة والعربية معاً.
# المحرك لا يشكّل العربية ولا يعكسها: النص يُكتب بأشكال الحروف ومعكوساً (mode reshape_reverse).

GM_NAMES = ("data.win", "game.unx", "game.ios", "game.droid")
# أشكال الحروف المتصلة وعلامات الترقيم. التشكيل يُحذف من النص: GameMaker يرسم كل حرف بجانب الآخر فلا يضعه فوق حرفه
GM_AR_CHARS = ([0x60C, 0x61B, 0x61F, 0x640] + list(range(0x660, 0x66A)) + list(range(0xFE80, 0xFEFD))
               + list(range(0xFB56, 0xFB5A)) + list(range(0xFB7A, 0xFB7E)) + [0xFB8A, 0xFB8B]
               + list(range(0xFB8E, 0xFB96)) + list(range(0xFBFC, 0xFC00)) + [0xAB, 0xBB, 0x2026])
GM_HARAKAT = re.compile("[\u064B-\u065F\u0670\uFE70-\uFE7F]")


def gm_chunk_table(path):
    """{اسم الكتلة: (البداية، الحجم)} بقراءة رؤوس الكتل فقط (الملف قد يكون بحجم غيغابايت)."""
    import struct
    out = {}
    with open(path, "rb") as fh:
        head = fh.read(8)
        if head[:4] != b"FORM":
            return None
        end = 8 + struct.unpack_from("<I", head, 4)[0]
        p = 8
        while p + 8 <= end:
            fh.seek(p)
            h = fh.read(8)
            if len(h) < 8:
                break
            size = struct.unpack_from("<I", h, 4)[0]
            out[h[:4].decode("ascii", "replace")] = (p + 8, size)
            p += 8 + size
    return out


def gm_data_file(f):
    cands = [(), ("assets",), ("Contents", "Resources")]
    try:
        cands += [(n, "Contents", "Resources") for n in os.listdir(f) if n.endswith(".app")]
    except OSError:
        pass
    for c in cands:
        for n in GM_NAMES:
            p = os.path.join(f, *(c + (n,)))
            try:
                with open(p, "rb") as fh:
                    if fh.read(4) == b"FORM":
                        return p
            except OSError:
                continue
    return None


def detect_gamemaker(f, names):
    p = gm_data_file(f)
    if not p:
        return None
    note = ""
    try:
        t = gm_chunk_table(p) or {}
        if "STRG" not in t:
            raise ValueError("لا توجد كتلة النصوص")
        if t.get("CODE", (0, 0))[1] < 8:
            note = ("هذه لعبة GameMaker مترجمة إلى كود الجهاز (YYC)، فنصوص حوارها ليست في ملف بياناتها.\n"
                    "استخدم «ترجمة الشاشة» من صفحة اللعبة.")
    except Exception as ex:  # noqa
        note = "تعذّرت قراءة ملف بيانات GameMaker: %s" % ex
    d = os.path.dirname(p)
    # ملفات النصوص المرفقة باللعبة (Included Files) بجانب ملف البيانات: بعض الألعاب تضع حوارها فيها
    extra = [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.lower().endswith((".json", ".csv", ".po"))
             and os.path.getsize(os.path.join(d, n)) > 0]
    return {"engine": "gamemaker", "label": ENGINE_PRESETS["gamemaker"][0], "root": f,
            "files": ([] if note else [p]) + extra, "note": note, "gm_data": p}


# ---------- QOI بصيغة GameMaker (تختلف قليلاً عن QOI القياسية) ----------
def _gm_sx(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


def gm_qoi_decode(b):
    """يعيد (العرض، الارتفاع، بايتات RGBA)."""
    import struct
    if b[:4] != b"fioq":
        raise ValueError("ليست صورة QOI")
    w, h, n = struct.unpack_from("<HHI", b, 4)
    src, pos, end = b, 12, 12 + n
    out = bytearray(w * h * 4)
    index = [0] * 64
    r = g = bl = 0
    a = 255
    run = 0
    for o in range(0, len(out), 4):
        if run > 0:
            run -= 1
        elif pos < end:
            b1 = src[pos]
            pos += 1
            if b1 < 0x40:
                v = index[b1]
                r, g, bl, a = v >> 24, (v >> 16) & 255, (v >> 8) & 255, v & 255
            elif b1 < 0x60:
                run = b1 & 0x1F
            elif b1 < 0x80:
                run = (((b1 & 0x1F) << 8) | src[pos]) + 32
                pos += 1
            elif b1 < 0xC0:
                r = (r + _gm_sx((b1 >> 4) & 3, 2)) & 255
                g = (g + _gm_sx((b1 >> 2) & 3, 2)) & 255
                bl = (bl + _gm_sx(b1 & 3, 2)) & 255
            elif b1 < 0xE0:
                m = (b1 << 8) | src[pos]
                pos += 1
                r = (r + _gm_sx((m >> 8) & 31, 5)) & 255
                g = (g + _gm_sx((m >> 4) & 15, 4)) & 255
                bl = (bl + _gm_sx(m & 15, 4)) & 255
            elif b1 < 0xF0:
                m = (b1 << 16) | (src[pos] << 8) | src[pos + 1]
                pos += 2
                r = (r + _gm_sx((m >> 15) & 31, 5)) & 255
                g = (g + _gm_sx((m >> 10) & 31, 5)) & 255
                bl = (bl + _gm_sx((m >> 5) & 31, 5)) & 255
                a = (a + _gm_sx(m & 31, 5)) & 255
            else:
                if b1 & 8:
                    r = src[pos]
                    pos += 1
                if b1 & 4:
                    g = src[pos]
                    pos += 1
                if b1 & 2:
                    bl = src[pos]
                    pos += 1
                if b1 & 1:
                    a = src[pos]
                    pos += 1
            index[(r ^ g ^ bl ^ a) & 63] = (r << 24) | (g << 16) | (bl << 8) | a
        out[o] = r
        out[o + 1] = g
        out[o + 2] = bl
        out[o + 3] = a
    return w, h, bytes(out)


def gm_qoi_encode(w, h, rgba):
    import struct
    out = bytearray(b"fioq" + struct.pack("<HHI", w, h, 0))
    index = [0] * 64
    prev = 0xFF  # r=g=b=0 a=255
    run = 0
    n = len(rgba)
    for o in range(0, n, 4):
        r, g, bl, a = rgba[o], rgba[o + 1], rgba[o + 2], rgba[o + 3]
        v = (r << 24) | (g << 16) | (bl << 8) | a
        if v == prev:
            run += 1
        if run > 0 and (run == 0x2020 or v != prev or o == n - 4):
            if run < 33:
                out.append(0x40 | (run - 1))
            else:
                run -= 33
                out += bytes((0x60 | (run >> 8), run & 255))
            run = 0
        if v != prev:
            k = (r ^ g ^ bl ^ a) & 63
            if index[k] == v:
                out.append(k)
            else:
                index[k] = v
                vr, vg, vb, va = r - (prev >> 24), g - ((prev >> 16) & 255), bl - ((prev >> 8) & 255), a - (prev & 255)
                if -17 < vr < 16 and -17 < vg < 16 and -17 < vb < 16 and -17 < va < 16:
                    if va == 0 and -3 < vr < 2 and -3 < vg < 2 and -3 < vb < 2:
                        out.append(0x80 | ((vr << 4) & 48) | ((vg << 2) & 12) | (vb & 3))
                    elif va == 0 and -9 < vg < 8 and -9 < vb < 8:
                        out += bytes((0xC0 | (vr & 31), ((vg << 4) & 240) | (vb & 15)))
                    else:
                        out += bytes((0xE0 | ((vr >> 1) & 15), ((vr << 7) & 128) | ((vg << 2) & 124) | ((vb >> 3) & 3),
                                      ((vb << 5) & 224) | (va & 31)))
                else:
                    out.append(0xF0 | (8 if vr else 0) | (4 if vg else 0) | (2 if vb else 0) | (1 if va else 0))
                    out += bytes(c for c, d in ((r, vr), (g, vg), (bl, vb), (a, va)) if d)
        prev = v
    struct.pack_into("<I", out, 8, len(out) - 12)
    return bytes(out)


def gm_blob_size(b, p, limit):
    """طول صورة صفحة تبدأ عند p (PNG أو QOI أو QOI مضغوطة بـ bz2)."""
    import struct
    if b[p:p + 8] == b"\x89PNG\r\n\x1a\n":
        q = p + 8
        while q + 8 <= limit:
            ln, typ = struct.unpack_from(">I4s", b, q)
            q += 12 + ln
            if typ == b"IEND":
                return q - p
        raise ValueError("صورة PNG ناقصة")
    if b[p:p + 4] == b"fioq":
        return 12 + struct.unpack_from("<I", b, p + 8)[0]
    if b[p:p + 4] == b"2zoq":
        import bz2
        hs = 8 if b[p + 8:p + 11] == b"BZh" else 12
        d = bz2.BZ2Decompressor()
        d.decompress(bytes(b[p + hs:limit]))
        return limit - p - len(d.unused_data)
    raise ValueError("صيغة صورة غير معروفة")


def gm_blob_decode(blob):
    """(صيغة، عرض، ارتفاع، RGBA، رأس bz2)"""
    if blob[:4] == b"fioq":
        w, h, px = gm_qoi_decode(blob)
        return "qoi", w, h, px, None
    if blob[:4] == b"2zoq":
        import bz2
        hs = 8 if blob[8:11] == b"BZh" else 12
        w, h, px = gm_qoi_decode(bz2.decompress(blob[hs:]))
        return "bz2", w, h, px, hs
    _ensure_module("PIL", "pillow")
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(blob)).convert("RGBA")
    return "png", im.width, im.height, im.tobytes(), None


def gm_blob_encode(kind, w, h, px, hs):
    import struct
    if kind == "qoi":
        return gm_qoi_encode(w, h, px)
    if kind == "bz2":
        import bz2
        q = gm_qoi_encode(w, h, px)
        z = bz2.compress(q, 9)
        return b"2zoq" + struct.pack("<HH", w, h) + (struct.pack("<I", len(q)) if hs == 12 else b"") + z
    import io
    from PIL import Image
    bio = io.BytesIO()
    Image.frombytes("RGBA", (w, h), px).save(bio, "PNG")
    return bio.getvalue()


class GmData:
    """قراءة ما نحتاجه من ملف بيانات GameMaker، بلا افتراض إصدار: الحقول المتغيرة تُعرف من شكل البيانات نفسها."""

    def __init__(self, path=None, data=None):
        import struct
        if data is None:
            with open(path, "rb") as fh:
                data = fh.read()
        self.b = bytearray(data)
        b = self.b
        if b[:4] != b"FORM":
            raise ValueError("ليس ملف GameMaker")
        self.form_end = 8 + struct.unpack_from("<I", b, 4)[0]
        self.chunks, p = {}, 8
        self.order = []
        while p + 8 <= self.form_end:
            name = bytes(b[p:p + 4]).decode("ascii", "replace")
            size = struct.unpack_from("<I", b, p + 4)[0]
            self.chunks[name] = (p + 8, size)
            self.order.append(name)
            p += 8 + size
        if p != self.form_end or "STRG" not in self.chunks:
            raise ValueError("بنية الملف غير متوقعة")

    def u32(self, p):
        import struct
        return struct.unpack_from("<I", self.b, p)[0]

    def plist(self, name):
        """قائمة مؤشرات الكتلة: [(موضع المؤشر، قيمته)]"""
        if name not in self.chunks:
            return []
        s, size = self.chunks[name]
        if size < 4:
            return []
        n = self.u32(s)
        if n > size // 4:
            raise ValueError("قائمة %s غير صالحة" % name)
        return [(s + 4 + 4 * i, self.u32(s + 4 + 4 * i)) for i in range(n)]

    def strings(self):
        out = []
        for _, ptr in self.plist("STRG"):
            ln = self.u32(ptr)
            out.append(bytes(self.b[ptr + 4:ptr + 4 + ln]).decode("utf-8", "replace"))
        return out

    def code_strings(self):
        """أرقام النصوص التي يدفعها الكود (push.s): opcode 0xC0 (أو 0x84 في bytecode 14) ونوع النص 6."""
        if "CODE" not in self.chunks:
            return set()
        s, size = self.chunks["CODE"]
        nstr = len(self.plist("STRG"))
        b, out = self.b, set()
        for p in range(s, s + size - 7, 4):
            if b[p + 3] in (0xC0, 0x84) and b[p + 2] == 6:
                k = self.u32(p + 4)
                if k < nstr:
                    out.add(k)
        return out

    def _direct_refs(self, targets):
        """مؤشرات النصوص (موضع الحروف) المذكورة في الكتل الأخرى: هذه أسماء يستعملها المحرك ولا تُلمس."""
        found = set()
        skip = {"STRG", "TXTR", "AUDO", "CODE"}
        _ensure_module("numpy", "numpy", lambda *_: None)
        try:
            import numpy as np
            t = np.fromiter(sorted(targets), dtype=np.uint32)
            for name, (s, size) in self.chunks.items():
                if name in skip or size < 4:
                    continue
                buf = np.frombuffer(bytes(self.b[s:s + size]), dtype=np.uint8)
                for k in range(4):
                    m = (len(buf) - k) // 4
                    v = buf[k:k + 4 * m].view("<u4")
                    found.update(int(x) for x in np.unique(v[np.isin(v, t)]))
        except ImportError:
            import struct
            for name, (s, size) in self.chunks.items():
                if name in skip:
                    continue
                for p in range(s, s + size - 3):
                    v = struct.unpack_from("<I", self.b, p)[0]
                    if v in targets:
                        found.add(v)
        return found

    def text_entries(self):
        """[(رقم النص، النص)] للنصوص التي يعرضها الكود."""
        strs, ptrs = self.strings(), self.plist("STRG")
        code = self.code_strings()
        refs = self._direct_refs({ptr + 4 for _, ptr in ptrs})
        out = []
        for i, s in enumerate(strs):
            if i not in code or ptrs[i][1] + 4 in refs or not s.strip():
                continue
            if looks_translatable(s) and (" " in s.strip() or len(s.strip()) > 12) and not re.match(r"^[\w./\\-]+$", s):
                out.append((str(i), s))
        return out


class GmWriter:
    """يضيف بيانات في ذيل الكتلة الأخيرة ويعدّل المؤشرات."""

    def __init__(self, gm):
        self.gm = gm
        self.tail = bytearray()
        self.base = gm.form_end

    def add(self, data, align=4):
        while (self.base + len(self.tail)) % align:
            self.tail.append(0)
        p = self.base + len(self.tail)
        self.tail += data
        return p

    def finish(self):
        import struct
        b = self.gm.b
        last = self.gm.order[-1]
        s, size = self.gm.chunks[last]
        out = b[:self.base] + self.tail + b[self.base:]
        struct.pack_into("<I", out, s - 4, size + len(self.tail))
        struct.pack_into("<I", out, 4, self.base - 8 + len(self.tail))
        return out


def _gm_find_glyphs(gm, fp):
    """مكان قائمة حروف الخط داخل سجله: بعد 40 بايتاً و0–4 حقول اختيارية حسب الإصدار. القائمة تليها السجلات مباشرة."""
    for k in range(0, 6):
        q = fp + 40 + 4 * k
        n = gm.u32(q)
        if 0 < n < 70000 and gm.u32(q + 4) == q + 4 + 4 * n:
            return q, n
    return None, 0


def _gm_glyph_layout(gm, ptrs):
    """حجم سجل الحرف: 14 بايتاً ثم (حقل جديد في 2024.11) ثم قائمة المسافات [عدد u16 + 4 بايت لكلٍّ]."""
    import struct
    p0 = ptrs[0]
    nxt = ptrs[1] if len(ptrs) > 1 else None
    for extra in (0, 2):
        k = struct.unpack_from("<H", gm.b, p0 + 14 + extra)[0]
        if nxt is None or nxt - p0 == 16 + extra + 4 * k:
            return extra
    raise ValueError("سجل حروف الخط بصيغة غير معروفة")


def gm_arabic_font_patch(gm, w, log=print):
    """يضيف الحروف العربية لكل خطوط اللعبة. يعيد عدد الخطوط التي أُضيفت لها."""
    import struct
    _ensure_module("PIL", "pillow")
    from PIL import Image, ImageDraw, ImageFont
    fonts = gm.plist("FONT")
    tex = gm.plist("TXTR")
    if not fonts or not tex:
        return 0
    stride = (tex[1][1] - tex[0][1]) if len(tex) > 1 else None
    tpags = [p for _, p in gm.plist("TPAG")]

    def tex_ptr_field(e):
        """موضع مؤشر صورة الصفحة داخل سجلها: آخر حقل في السجل (يُعرف بأنه يشير لبداية صورة)."""
        for k in (1, 2, 3, 6):
            v = gm.u32(e + 4 * k)
            if v and v < len(gm.b) and (gm.b[v:v + 4] in (b"fioq", b"2zoq") or gm.b[v:v + 4] == b"\x89PNG"):
                if stride is None or stride == 4 * (k + 1):
                    return k
        return None

    pages = {}  # رقم الصفحة ← [صيغة، عرض، ارتفاع، بكسلات، رأس، الحقل]

    def page(i):
        if i not in pages:
            e = tex[i][1]
            k = tex_ptr_field(e)
            if k is None:
                raise ValueError("صفحة الصورة %d خارجية أو بصيغة غير معروفة" % i)
            bp = gm.u32(e + 4 * k)
            nxt = [gm.u32(t + 4 * k) for _, t in tex if gm.u32(t + 4 * k) > bp]
            limit = min(nxt) if nxt else gm.chunks["TXTR"][0] + gm.chunks["TXTR"][1]
            n = gm_blob_size(gm.b, bp, limit)
            kind, pw, ph, px, hs = gm_blob_decode(bytes(gm.b[bp:bp + n]))
            pages[i] = [kind, pw, ph, bytearray(px), hs, k, e]
        return pages[i]

    def rects_on(i):
        out = []
        for t in tpags:
            sx, sy, sw, sh = struct.unpack_from("<4H", gm.b, t)
            if struct.unpack_from("<h", gm.b, t + 20)[0] == i:
                out.append((sx, sy, sw, sh))
        return out

    font_file = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
    done = 0
    for slot, fp in fonts:
        try:
            gq, n = _gm_find_glyphs(gm, fp)
            if not gq:
                raise ValueError("لم أجد قائمة الحروف")
            gptrs = [gm.u32(gq + 4 + 4 * i) for i in range(n)]
            extra = _gm_glyph_layout(gm, gptrs)
            chars = {struct.unpack_from("<H", gm.b, p)[0]: p for p in gptrs}
            if 0xFE8D in chars:
                continue  # فيه عربية من قبل
            tp = gm.u32(fp + 28)
            ox, oy, ow, oh = struct.unpack_from("<4H", gm.b, tp)
            pi = struct.unpack_from("<h", gm.b, tp + 20)[0]
            kind, pw, ph, px, hs, k, e = page(pi)
            aa = gm.b[fp + 23]
            # مقاسات الخط من حرف لاتيني: ارتفاع الخلية وخط القاعدة وارتفاع الحرف الكبير
            ref = next((chars[c] for c in (ord("H"), ord("E"), ord("A"), ord("x"), ord("o")) if c in chars), gptrs[0])
            gx, gy, gw, gh = struct.unpack_from("<4H", gm.b, ref + 2)
            cell_h = max(struct.unpack_from("<H", gm.b, p + 8)[0] for p in gptrs)
            top = bot = None
            color = (255, 255, 255)
            for yy in range(gh):
                row = (oy + gy + yy) * pw
                for xx in range(gw):
                    o = 4 * (row + ox + gx + xx)
                    if px[o + 3] > 96:
                        top = yy if top is None else top
                        bot = yy
                        color = (px[o], px[o + 1], px[o + 2])
            if top is None:
                top, bot = gh // 5, gh * 4 // 5
            base, cap = bot + 1, max(4, bot + 1 - top)
            f100 = ImageFont.truetype(font_file, 100, layout_engine=ImageFont.Layout.BASIC)
            alef = f100.getbbox("\ufe8d", anchor="ls")
            size = max(6, int(round(100.0 * cap / max(1, -alef[1]))))
            ft = ImageFont.truetype(font_file, size, layout_engine=ImageFont.Layout.BASIC)
            new = []
            for c in GM_AR_CHARS:
                ch = chr(c)
                x0, y0, x1, y1 = ft.getbbox(ch, anchor="ls")
                adv = ft.getlength(ch)
                cw = max(1, x1 - x0 + 2)
                chh = max(cell_h, base + max(0, y1) + 1)
                im = Image.new("L", (cw, chh), 0)
                ImageDraw.Draw(im).text((1 - x0, base), ch, font=ft, fill=255, anchor="ls")
                if not aa:
                    im = im.point(lambda v: 255 if v >= 128 else 0)
                new.append((c, im, int(round(x0 - 1)), int(round(adv))))
            # مكان فارغ في الصفحة: تحت كل الصور الموجودة فيها، وإلا نزيد ارتفاع الصفحة
            used_bottom = max([y + hh for (_, y, _, hh) in rects_on(pi)] + [0]) + 2
            shelf_h = max(im.height for _, im, _, _ in new) + 1
            x = y = 0
            places = []
            for c, im, off, adv in new:
                if x + im.width + 1 > pw:
                    x, y = 0, y + shelf_h
                places.append((x, used_bottom + y))
                x += im.width + 1
            need = used_bottom + y + shelf_h
            if need > ph:
                if need > 8192:
                    raise ValueError("لا مكان في صفحة الصورة")
                px.extend(bytes(4 * pw * (need - ph)))
                pages[pi][2] = ph = need
            for (c, im, off, adv), (xx, yy) in zip(new, places):
                a = im.tobytes()
                for r in range(im.height):
                    o = 4 * ((yy + r) * pw + xx)
                    for q in range(im.width):
                        v = a[r * im.width + q]
                        if v:
                            px[o + 4 * q:o + 4 * q + 4] = bytes((color[0], color[1], color[2], v))
            # سجل الصورة في TPAG يصبح الصفحة كلها (الحروف تُحسب من زاويتها)، فتُزاح إحداثيات الحروف القديمة
            recs = []
            for p in gptrs:
                ln = 16 + extra + 4 * struct.unpack_from("<H", gm.b, p + 14 + extra)[0]
                r = bytearray(gm.b[p:p + ln])
                gx_, gy_ = struct.unpack_from("<HH", r, 2)
                struct.pack_into("<HH", r, 2, gx_ + ox, gy_ + oy)
                recs.append(bytes(r))
            for (c, im, off, adv), (xx, yy) in zip(new, places):
                r = struct.pack("<HHHHHhh", c, xx, yy, im.width, im.height, adv, off) + b"\0\0" * (extra // 2) + b"\0\0"
                recs.append(r)
            # السجل الجديد: رأس الخط كما هو، ثم قائمة الحروف، ثم سجلات الحروف بعدها مباشرة (كما يكتبها GameMaker)
            head = bytes(gm.b[fp:gq])
            nf = w.add(b"", 4)
            p = nf + len(head) + 4 + 4 * len(recs)
            gp = []
            for r in recs:
                gp.append(p)
                p += len(r)
            rec = bytearray(head) + struct.pack("<I", len(gp)) + b"".join(struct.pack("<I", q) for q in gp) + b"".join(recs)
            struct.pack_into("<I", rec, 24, max(gm.u32(fp + 24), 0xFEFC))  # RangeEnd
            w.add(bytes(rec), 1)
            struct.pack_into("<I", gm.b, slot, nf)
            struct.pack_into("<8H", gm.b, tp, 0, 0, pw, ph, 0, 0, pw, ph)
            struct.pack_into("<HH", gm.b, tp + 16, pw, ph)
            done += 1
        except Exception as ex:  # noqa
            log("خط GameMaker رقم %d بقي بلا عربية: %s" % (fonts.index((slot, fp)), ex))
    for i, (kind, pw, ph, px, hs, k, e) in pages.items():
        blob = gm_blob_encode(kind, pw, ph, bytes(px), hs)
        bp = w.add(blob, 128)
        struct.pack_into("<I", gm.b, e + 4 * k, bp)
        if k >= 3:  # 2022.3+: حجم الصورة قبل المؤشر بحقل (أو بأربعة في 2022.9+)
            struct.pack_into("<I", gm.b, e + 8, len(blob))
        if k >= 6:
            struct.pack_into("<ii", gm.b, e + 12, pw, ph)
    return done


class GameMakerHandler(Handler):
    name = "GameMaker (data.win)"

    def extract(self, path):
        return GmData(path).text_entries()

    def write(self, path, out_path, tr, log=print):
        import struct
        gm = GmData(path)
        w = GmWriter(gm)
        ptrs = gm.plist("STRG")
        for i, _ in gm.text_entries():
            t = tr.get(i)
            if t is None:
                continue
            data = GM_HARAKAT.sub("", t).encode("utf-8")
            p = w.add(struct.pack("<I", len(data)) + data + b"\0", 4)
            struct.pack_into("<I", gm.b, ptrs[int(i)][0], p)
        try:
            gm_arabic_font_patch(gm, w, log)
        except Exception as ex:  # noqa
            log("تعذّر إضافة الحروف العربية لخطوط GameMaker: %s" % ex)
        out = w.finish()
        GmData(data=out)  # تحقق: البنية سليمة بعد التعديل
        tmp = out_path + ".arabizer_tmp"
        with open(tmp, "wb") as f:
            f.write(out)
        os.replace(tmp, out_path)
