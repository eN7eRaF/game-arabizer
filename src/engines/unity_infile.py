# @arabizer-part indent=0
# ---------------- Unity: تعريب داخل ملفات اللعبة نفسها (بدون BepInEx) ----------------
# قارئ/كاتب مستقل لملفات Unity (SerializedFile و حزم UnityFS / Addressables) — لا يحتاج أي مكتبة خارجية.
# طريقة الكتابة: لا نعيد بناء الملف؛ نُلحق الكائنات المعدّلة في آخره ونوجّه جدول الكائنات إليها
# (القديمة تبقى بلا استخدام). في الحزم نعيد ضغط/نسخ الكتل كما هي إلا الكتل التي تغيّرت، فيبقى التعديل
# سريعاً حتى مع حزم بمئات الميغابايت، ولا نفك إلا الكتل التي فيها نصوص أو خطوط.
import struct as _st

UF_CLASS_TEXTASSET, UF_CLASS_MONOBEHAVIOUR, UF_CLASS_MONOSCRIPT, UF_CLASS_FONT, UF_CLASS_TEXTMESH = 49, 114, 115, 128, 102
UF_TEXT_CLASSES = re.compile(r"(^|\.)(SuperTextMesh|TextMeshProUGUI|TextMeshPro|TMP_Text|Text|UILabel|TextMesh|"
                             r"LanguageSource\w*|Localiz\w*|I2\w*|\w*Dialog\w*|\w*Subtitle\w*|\w*Label\w*|"
                             # جداول ترجمة شائعة: GoogleSpreadsheetLoader.SheetContent (Smash Girls)، StringTable...
                             r"\w*Sheet(Content|Data)?|\w*StringTable\w*|\w*TextTable\w*|\w*TextData|\w*Language\w*|"
                             r"\w*Translation\w*|\w*Messages?(Data|Table|Master)?)$", re.I)
UF_SFNT = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")
UF_CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯＀-￯]")
UF_STR_RE = re.compile(rb"[\x20-\x7e\t\n\r\xc2-\xf4][\x20-\x7e\t\n\r\x80-\xbf\xc2-\xf4]+")


def _lz4_decompress(src, usize):
    # حجم غير معقول (حزمة تالفة أو مشفّرة): lz4 يطلب الذاكرة كلها فيتوقف البرنامج («Aborted» على ستيم دك).
    # LZ4 لا يتجاوز 255 ضعفاً تقريباً
    if usize < 0 or usize > len(src) * 255 + 64 or usize > 1 << 30:
        raise ValueError("حجم الكتلة بعد الفك غير معقول (%d من %d بايت)" % (usize, len(src)))
    try:
        import lz4.block  # أسرع بكثير إن كانت مثبتة
        return lz4.block.decompress(src, uncompressed_size=usize)
    except ImportError:
        pass
    dst = bytearray()
    i, n = 0, len(src)
    while i < n:
        tok = src[i]
        i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]
                i += 1
                lit += b
                if b != 255:
                    break
        if lit:
            dst += src[i:i + lit]
            i += lit
        if i >= n:
            break
        off = src[i] | (src[i + 1] << 8)
        i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]
                i += 1
                ml += b
                if b != 255:
                    break
        ml += 4
        start = len(dst) - off
        if off >= ml:
            dst += dst[start:start + ml]
        else:
            chunk = bytes(dst[start:])
            q, r = divmod(ml, off)
            dst += chunk * q + chunk[:r]
    return bytes(dst)


def _uf_decompress(data, ctype, usize):
    if ctype == 0:
        return bytes(data)
    if ctype in (2, 3):
        return _lz4_decompress(bytes(data), usize)
    if ctype == 1:
        import lzma
        props = data[0]
        pb, rem = divmod(props, 45)
        lp, lc = divmod(rem, 9)
        dict_size = _st.unpack("<I", data[1:5])[0]
        dec = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[{"id": lzma.FILTER_LZMA1, "dict_size": dict_size,
                                                               "lc": lc, "lp": lp, "pb": pb}])
        return dec.decompress(bytes(data[5:]), max_length=usize)
    raise RuntimeError("ضغط غير مدعوم في الحزمة (%d)" % ctype)


def _cstr(buf, pos):
    e = buf.find(b"\x00", pos)
    if e < 0:
        raise ValueError("bad string")
    return buf[pos:e].decode("utf-8", "replace"), e + 1


class UFBundle:
    """حزمة UnityFS: قراءة كسولة للكتل (نفك فقط ما نحتاجه)."""

    def __init__(self, path):
        import mmap
        self.path = path
        self._f = open(path, "rb")
        self.mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)
        mm = self.mm
        sig, p = _cstr(mm, 0)
        if sig != "UnityFS":
            raise ValueError("ليست حزمة UnityFS")
        self.sig_end = p
        self.version = _st.unpack(">I", mm[p:p + 4])[0]
        p += 4
        self.uver, p = _cstr(mm, p)
        self.urev, p = _cstr(mm, p)
        self.size, csz, usz, self.flags = _st.unpack(">qIII", mm[p:p + 20])
        p += 20
        if self.version >= 7:
            p = (p + 15) & ~15
        if self.flags & 0x80:
            bi = mm[len(mm) - csz:]
            data_off = p
        else:
            bi = mm[p:p + csz]
            data_off = p + csz
        if self.flags & 0x200:
            data_off = (data_off + 15) & ~15
        info = _uf_decompress(bi, self.flags & 0x3F, usz)
        self.hash = info[:16]
        q = 16
        nb = _st.unpack(">i", info[q:q + 4])[0]
        q += 4
        self.blocks = []  # [usize, csize, flags, coff, uoff]
        coff, uoff = data_off, 0
        for _ in range(nb):
            us, cs, fl = _st.unpack(">IIH", info[q:q + 10])
            q += 10
            self.blocks.append([us, cs, fl, coff, uoff])
            coff += cs
            uoff += us
        nn = _st.unpack(">i", info[q:q + 4])[0]
        q += 4
        self.nodes = []  # [offset, size, flags, path]
        for _ in range(nn):
            o, s, fl = _st.unpack(">qqI", info[q:q + 20])
            q += 20
            name, q = _cstr(info, q)
            self.nodes.append([o, s, fl, name])
        self._cache = {}

    def close(self):
        try:
            self.mm.close()
            self._f.close()
        except Exception:  # noqa
            pass

    def _block(self, i):
        b = self._cache.get(i)
        if b is None:
            us, cs, fl, coff, _ = self.blocks[i]
            b = _uf_decompress(self.mm[coff:coff + cs], fl & 0x3F, us)
            if len(self._cache) > 64:
                self._cache.clear()
            self._cache[i] = b
        return b

    def _first_block(self, uoff):
        lo, hi = 0, len(self.blocks) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.blocks[mid][4] <= uoff:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def read(self, uoff, n):
        out = bytearray()
        i = self._first_block(uoff)
        while n > 0 and i < len(self.blocks):
            b = self._block(i)
            s = uoff - self.blocks[i][4]
            take = b[s:s + n]
            out += take
            n -= len(take)
            uoff += len(take)
            i += 1
        return bytes(out)

    def write(self, dest, edits):
        """edits: {اسم العقدة: (patches [(offset داخل العقدة, bytes)], tail bytes)}. يكتب حزمة جديدة إلى dest."""
        CH = 0x20000
        ins = {}  # موضع الإدراج المطلق (نهاية العقدة) ← tail
        pts = []  # (offset مطلق، bytes)
        for nd in self.nodes:
            e = edits.get(nd[3])
            if not e:
                continue
            for off, b in e[0]:
                pts.append((nd[0] + off, b))
            if e[1]:
                ins[nd[0] + nd[1]] = ins.get(nd[0] + nd[1], b"") + e[1]
        new_blocks, chunks = [], []  # chunks: (أصل مضغوط من الملف (coff,cs) | bytes)

        def emit_raw(data):
            for k in range(0, len(data), CH):
                part = data[k:k + CH]
                new_blocks.append((len(part), len(part), 0))
                chunks.append(part)

        for i, (us, cs, fl, coff, uoff) in enumerate(self.blocks):
            u1 = uoff + us
            if uoff in ins:
                emit_raw(ins.pop(uoff))
            mine = [(o, b) for o, b in pts if o < u1 and o + len(b) > uoff]
            inner = [o for o in ins if uoff < o < u1]
            if not mine and not inner:
                new_blocks.append((us, cs, fl))
                chunks.append((coff, cs))
                continue
            data = bytearray(self._block(i))
            for o, b in mine:
                for k in range(len(b)):
                    if uoff <= o + k < u1:
                        data[o + k - uoff] = b[k]
            cuts = sorted(inner)
            last = 0
            for o in cuts:
                emit_raw(bytes(data[last:o - uoff]))
                emit_raw(ins.pop(o))
                last = o - uoff
            emit_raw(bytes(data[last:]))
        end = self.blocks[-1][4] + self.blocks[-1][0] if self.blocks else 0
        if end in ins:
            emit_raw(ins.pop(end))
        # العقد بعد كل إدراج تُزاح
        tails = sorted((nd[0] + nd[1], len(edits[nd[3]][1])) for nd in self.nodes if edits.get(nd[3]) and edits[nd[3]][1])
        nodes = []
        for o, s, fl, name in self.nodes:
            shift = sum(L for at, L in tails if at <= o and not (at == o + s))
            grow = len(edits[name][1]) if edits.get(name) else 0
            nodes.append((o + shift, s + grow, fl, name))
        info = bytearray(self.hash)
        info += _st.pack(">i", len(new_blocks))
        for us, cs, fl in new_blocks:
            info += _st.pack(">IIH", us, cs, fl)
        info += _st.pack(">i", len(nodes))
        for o, s, fl, name in nodes:
            info += _st.pack(">qqI", o, s, fl) + name.encode("utf-8") + b"\x00"
        flags = (self.flags & ~0x3F & ~0x80)
        head = bytearray(self.mm[:self.sig_end]) + _st.pack(">I", self.version)
        head += self.uver.encode() + b"\x00" + self.urev.encode() + b"\x00"
        size_pos = len(head)
        head += _st.pack(">qIII", 0, len(info), len(info), flags)
        if self.version >= 7:
            head += b"\x00" * (((len(head) + 15) & ~15) - len(head))
        head += info
        if flags & 0x200:
            head += b"\x00" * (((len(head) + 15) & ~15) - len(head))
        total = len(head) + sum(cs for _, cs, _ in new_blocks)
        head[size_pos:size_pos + 8] = _st.pack(">q", total)
        tmp = dest + ".arabizer_tmp"
        with open(tmp, "wb") as out:
            out.write(head)
            for c in chunks:
                if isinstance(c, tuple):
                    co, cs = c
                    for k in range(co, co + cs, 1 << 24):
                        out.write(self.mm[k:min(co + cs, k + (1 << 24))])
                else:
                    out.write(c)
        return tmp


UF_COMMON = ("AABB\0AnimationClip\0AnimationCurve\0AnimationState\0Array\0Base\0BitField\0bitset\0bool\0char\0ColorRGBA\0"
             "Component\0data\0deque\0double\0dynamic_array\0FastPropertyName\0first\0float\0Font\0GameObject\0"
             "Generic Mono\0GradientNEW\0GUID\0GUIStyle\0int\0list\0long long\0map\0Matrix4x4f\0MdFour\0MonoBehaviour\0"
             "MonoScript\0m_ByteSize\0m_Curve\0m_EditorClassIdentifier\0m_EditorHideFlags\0m_Enabled\0m_ExtensionPtr\0"
             "m_GameObject\0m_Index\0m_IsArray\0m_IsStatic\0m_MetaFlag\0m_Name\0m_ObjectHideFlags\0m_PrefabInternal\0"
             "m_PrefabParentObject\0m_Script\0m_StaticEditorFlags\0m_Type\0m_Version\0Object\0pair\0PPtr<Component>\0"
             "PPtr<GameObject>\0PPtr<Material>\0PPtr<MonoBehaviour>\0PPtr<MonoScript>\0PPtr<Object>\0PPtr<Prefab>\0"
             "PPtr<Sprite>\0PPtr<TextAsset>\0PPtr<Texture>\0PPtr<Texture2D>\0PPtr<Transform>\0Prefab\0Quaternionf\0"
             "Rectf\0RectInt\0RectOffset\0second\0set\0short\0size\0SInt16\0SInt32\0SInt64\0SInt8\0staticvector\0string\0"
             "TextAsset\0TextMesh\0Texture\0Texture2D\0Transform\0TypelessData\0UInt16\0UInt32\0UInt64\0UInt8\0"
             "unsigned int\0unsigned long long\0unsigned short\0vector\0Vector2f\0Vector3f\0Vector4f\0"
             "m_ScriptingClassIdentifier\0Gradient\0Type*\0int2_storage\0int3_storage\0BoundsInt\0"
             "m_CorrespondingSourceObject\0m_PrefabInstance\0m_PrefabAsset\0FileSize\0Hash128\0")


def _uf_tt_str(buf, off):
    if off & 0x80000000:
        off &= 0x7FFFFFFF
        src = UF_COMMON.encode()
    else:
        src = buf
    e = src.find(b"\x00", off)
    return src[off:e if e >= 0 else len(src)].decode("utf-8", "replace") if 0 <= off < len(src) else "?%d" % off


def uf_tt_parse(meta, q, ver, e="<"):
    """شجرة الأنواع (TypeTree) بصيغة blob: [(level, isArray, byteSize, metaFlag, type, name)]."""
    nc, sb = _st.unpack(e + "ii", meta[q:q + 8])
    q += 8
    sz = 32 if ver >= 19 else 24
    raw = meta[q:q + nc * sz]
    buf = meta[q + nc * sz:q + nc * sz + sb]
    nodes = []
    for k in range(nc):
        b = raw[k * sz:(k + 1) * sz]
        _v, lvl, flags, toff, noff, bsz, _ix, mf = _st.unpack(e + "HBBIIiiI", b[:24])
        nodes.append((lvl, flags & 1, bsz, mf, _uf_tt_str(buf, toff), _uf_tt_str(buf, noff)))
    return nodes


def uf_tt_fields(nodes, data):
    """يقرأ كائناً بحسب شجرة أنواعه: {اسم الحقل في المستوى الأول: (موضع، طول، النوع)}."""
    out = {}
    n = len(nodes)
    kids = [[] for _ in range(n)]
    stack = []
    for i, nd in enumerate(nodes):
        while stack and nodes[stack[-1]][0] >= nd[0]:
            stack.pop()
        if stack:
            kids[stack[-1]].append(i)
        stack.append(i)

    def rd(i, pos):
        lvl, arr, bsz, mf, typ, name = nodes[i]
        start = pos
        if arr:
            cnt = _st.unpack("<i", data[pos:pos + 4])[0]
            pos += 4
            el = kids[i][1]
            if not kids[el] and nodes[el][2] > 0:
                pos += cnt * nodes[el][2]
            else:
                for _ in range(cnt):
                    pos = rd(el, pos)
        elif not kids[i]:
            pos += max(bsz, 0)
        else:
            for c in kids[i]:
                pos = rd(c, pos)
        if mf & 0x4000:
            pos = (pos + 3) & ~3
        if lvl == 1:
            out[name] = (start, pos - start, typ)
        return pos
    rd(0, 0)
    return out


class UFSerialized:
    """ملف Unity (SerializedFile): نقرأ الترويسة وجدول الأنواع والكائنات والملفات الخارجية."""

    def __init__(self, read, size, name=""):
        self.read, self.size, self.name = read, size, name
        h = read(0, 48)
        ms, fs, ver, do = _st.unpack(">IIII", h[:16])
        if ver < 17 or ver > 40:
            raise ValueError("إصدار ملف Unity غير مدعوم (%d)" % ver)
        self.version = ver
        self.big_endian = bool(h[16])
        pos = 20
        if ver >= 22:
            ms, fs, do = _st.unpack(">IQQ", h[20:40])
            pos = 48
        self.meta_size, self.file_size, self.data_offset, self.header_size = ms, fs, do, pos
        self.meta = read(pos, ms)
        e = ">" if self.big_endian else "<"
        self.e = e
        m, q = self.meta, 0
        self.unity_version, q = _cstr(m, q)
        q += 4  # platform
        self.type_tree = bool(m[q])
        q += 1
        nt = _st.unpack(e + "i", m[q:q + 4])[0]
        q += 4
        self.types = []
        self.type_nodes = []  # شجرة الأنواع لكل نوع (إن وُجدت: الحزم غالباً)
        for _ in range(nt):
            cid, q = self._read_type(q, False)
            self.types.append(cid)
        no = _st.unpack(e + "i", m[q:q + 4])[0]
        q += 4
        self.objects = []  # [pathID, byteStart, byteSize, classID, موضع byteStart في الملف]
        for _ in range(no):
            q = (q + pos + 3 & ~3) - pos
            pid = _st.unpack(e + "q", m[q:q + 8])[0]
            q += 8
            at = pos + q
            if ver >= 22:
                bs = _st.unpack(e + "q", m[q:q + 8])[0]
                q += 8
            else:
                bs = _st.unpack(e + "I", m[q:q + 4])[0]
                q += 4
            sz, tid = _st.unpack(e + "Ii", m[q:q + 8])
            q += 8
            cid = self.types[tid] if 0 <= tid < len(self.types) else tid
            self.objects.append([pid, bs, sz, cid, at, tid])
        ns = _st.unpack(e + "i", m[q:q + 4])[0]
        q += 4
        for _ in range(ns):
            q += 4
            q = (q + pos + 3 & ~3) - pos
            q += 8
        ne = _st.unpack(e + "i", m[q:q + 4])[0]
        q += 4
        self.externals = []
        for _ in range(ne):
            _, q = _cstr(m, q)
            q += 20
            path, q = _cstr(m, q)
            self.externals.append(path)

    def _read_type(self, q, is_ref):
        m, e, ver = self.meta, self.e, self.version
        cid = _st.unpack(e + "i", m[q:q + 4])[0]
        q += 4
        q += 1  # stripped
        sti = _st.unpack(e + "h", m[q:q + 2])[0]
        q += 2
        if (is_ref and sti >= 0) or cid == 114:
            q += 16
        q += 16
        if self.type_tree:
            nc, sb = _st.unpack(e + "ii", m[q:q + 8])
            if not is_ref:
                try:
                    self.type_nodes.append(uf_tt_parse(m, q, ver, e))
                except Exception:  # noqa
                    self.type_nodes.append(None)
            q += 8 + nc * (32 if ver >= 19 else 24) + sb
            if ver >= 21:
                if is_ref:
                    for _ in range(3):
                        _, q = _cstr(m, q)
                else:
                    nd = _st.unpack(e + "i", m[q:q + 4])[0]
                    q += 4 + 4 * nd
        return cid, q

    def fields(self, o, data=None):
        """حقول كائن بحسب شجرة أنواعه، أو None إن لم تكن في الملف."""
        tn = self.type_nodes[o[5]] if self.type_tree and 0 <= o[5] < len(self.type_nodes) else None
        if not tn:
            return None
        try:
            return uf_tt_fields(tn, data if data is not None else self.obj_data(o))
        except Exception:  # noqa
            return None

    def obj_data(self, o):
        return self.read(self.data_offset + o[1], o[2])

    def edits(self, changed):
        """changed: {pathID: bytes جديدة}. يعيد (تعديلات في أماكنها [(offset, bytes)], ذيل يُلحق)."""
        e = self.e
        end = self.size
        tail = bytearray()
        patches = []
        for o in self.objects:
            nb = changed.get(o[0])
            if nb is None:
                continue
            pad = (-(end + len(tail))) & 7
            tail += b"\x00" * pad
            start = end + len(tail) - self.data_offset
            tail += nb
            if self.version >= 22:
                patches.append((o[4], _st.pack(e + "qI", start, len(nb))))
            else:
                patches.append((o[4], _st.pack(e + "II", start, len(nb))))
        new_size = end + len(tail)
        if self.version >= 22:
            patches.append((24, _st.pack(">Q", new_size)))
        else:
            patches.append((4, _st.pack(">I", new_size)))
        return patches, bytes(tail)


def _uf_str(data, p, e="<"):
    n = _st.unpack(e + "i", data[p:p + 4])[0]
    if n < 0 or p + 4 + n > len(data):
        raise ValueError("bad string")
    s = data[p + 4:p + 4 + n].decode("utf-8", "replace")
    return s, (p + 4 + n + 3) & ~3


def uf_scan_strings(data, start=0):
    """يجد النصوص المخزّنة بصيغة Unity (طول 4 بايت ثم UTF-8 ثم حشو أصفار حتى مضاعف 4) داخل بيانات كائن.
    يعيد [(موضع الطول، طول البايتات، النص)]."""
    out = []
    for m in UF_STR_RE.finditer(data, start + 4):
        s0 = m.start()
        L = _st.unpack("<i", data[s0 - 4:s0])[0]
        if L < 2 or L > m.end() - s0 or L > 200000:
            continue
        end = s0 + L
        pad = (-end) & 3
        if end + pad > len(data) or any(data[end:end + pad]):
            continue
        try:
            s = data[s0:end].decode("utf-8")
        except UnicodeDecodeError:
            continue
        out.append((s0 - 4, L, s))
    return out


def uf_replace_strings(data, repl):
    """repl: [(موضع الطول، طول البايتات القديم، نص جديد)] — يعيد بيانات الكائن بعد الاستبدال.
    بعد كل نص تحاذي Unity إلى 4 بايت، فنعيد الحشو ليبدأ ما بعده محاذياً كما كان."""
    out = bytearray()
    last = 0
    for pos, L, new in sorted(repl):
        b = new.encode("utf-8")
        old_end = pos + 4 + L
        out += data[last:pos]
        out += _st.pack("<i", len(b)) + b
        out += b"\x00" * ((-len(out)) & 3)
        last = old_end + ((-old_end) & 3)
    out += data[last:]
    return bytes(out)


def uf_font_parse(data):
    """يقرأ كائن Font (Unity 2017+): الاسم، موضع m_FontData وطوله، وأسماء خطوط النظام. None إن لم يتطابق."""
    try:
        name, p = _uf_str(data, 0)
        p += 4 + 12 + 4 + 12 + 4 + 4 + 4 + 4 + 4  # LineSpacing, DefaultMaterial, FontSize, Texture, ..., ConvertCase
        n = _st.unpack("<i", data[p:p + 4])[0]
        if not 0 <= n < 100000:
            return None
        p += 4 + n * 44  # m_CharacterRects
        n = _st.unpack("<i", data[p:p + 4])[0]
        if not 0 <= n < 1000000:
            return None
        p += 4 + n * 8 + 4  # m_KerningValues + m_PixelScale
        fd = p
        L = _st.unpack("<i", data[p:p + 4])[0]
        if not 0 <= L <= len(data) - p - 4:
            return None
        if L and data[p + 4:p + 8] not in UF_SFNT:
            return None
        p += 4 + L + ((-(p + 4 + L)) & 3) + 12  # Ascent, Descent, DefaultStyle
        cnt = _st.unpack("<i", data[p:p + 4])[0]
        if not 0 <= cnt <= 64:
            return None
        np0 = p
        p += 4
        names = []
        for _ in range(cnt):
            nm, p = _uf_str(data, p)
            names.append(nm)
        return {"name": name, "fd": fd, "len": L, "names": names, "names_at": (np0, p)}
    except Exception:  # noqa
        return None


UF_OS_ARABIC = {"mac": ["Arial Unicode MS", "Arial"], "win": ["Arial", "Tahoma", "Segoe UI"],
                "linux": ["Noto Sans Arabic", "DejaVu Sans", "Arial"]}


def uf_font_add_names(data, fp, extra):
    """يضيف أسماء خطوط نظام فيها كل أشكال الحروف العربية لقائمة الخطوط الاحتياطية (m_FontNames):
    حين ينقص خطَّ اللعبة حرفٌ يبحث Unity فيها أولاً بدل خط نظام عشوائي ينقصه بعض الأشكال."""
    names = list(fp["names"])
    add = [n for n in extra if n not in names]
    if not add:
        return None
    a, b = fp["names_at"]
    vec = _st.pack("<i", len(names) + len(add)) + b"".join(
        _st.pack("<i", len(x.encode("utf-8"))) + x.encode("utf-8") + b"\x00" * ((-len(x.encode("utf-8"))) & 3)
        for x in names + add)
    return data[:a] + vec + data[b:]


def _uf_dataless_font(cache, ar_font, extra_cps, ulog=lambda *_: None):
    if "dataless" not in cache:
        try:
            cache["dataless"] = font_add_arabic(open(_uf_latin_base(), "rb").read(), ar_font, extra_cps)
        except Exception as e:  # noqa
            ulog("تعذر بناء خط عربي: %r" % e)
            cache["dataless"] = None
    return cache["dataless"]


def _uf_latin_base():
    """خط لاتيني من النظام نبني عليه خطاً كاملاً لخطوط اللعبة التي بلا بيانات (تعتمد على خطوط النظام)."""
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
              os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "arial.ttf"),
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if os.path.isfile(f):
            return f
    return None


def uf_tmp_font_diag(rel, data, fonts):
    """سطر تشخيص لخط TextMeshPro: مصدره (كائن Font في الملف نفسه) وطريقة ملء أطلسه.
    في TMP 3.2+ بعد m_SourceFontFile (PPtr: int fileID + long pathID) يأتي m_SourceFontFilePath ثم
    m_AtlasPopulationMode (0 ثابت: الحروف في الأطلس فقط، 1 ديناميكي: يرسمها من الخط، 2 من خطوط النظام).
    الخط الثابت لا يأخذ الحروف العربية المدموجة في الخطوط (تقرير NTR Isekai: النص فارغ)."""
    try:
        name, _ = _uf_str(data, 28)
    except Exception:  # noqa
        name = "?"
    src, mode = "none", "?"
    for pid, fname in fonts.items():
        k = data.find(_st.pack("<iq", 0, pid), 28)
        if k < 0:
            continue
        src = "%s(%d)" % (fname, pid)
        try:
            n = _st.unpack("<i", data[k + 12:k + 16])[0]
            if 0 <= n < 1024:
                q = k + 16 + n
                q += (-q) & 3
                mode = str(_st.unpack("<i", data[q:q + 4])[0])
        except _st.error:
            pass
        break
    return "TMP_FontAsset %s | %s | %d bytes | source %s | atlasPopulationMode %s | head %s" % (
        rel, name, len(data), src, mode, data[28:28 + 400].hex())


def uf_font_blob(data):
    """موضع بيانات ملف الخط (TTF/OTF) داخل كائن Font: (موضع الطول، الطول) أو None."""
    for sig in UF_SFNT:
        k = data.find(sig, 4)
        while k >= 4:
            L = _st.unpack("<i", data[k - 4:k])[0]
            if 1000 < L <= len(data) - k:
                return k - 4, L
            k = data.find(sig, k + 1)
    return None


# ---- طبقة التعريب فوق القارئ ----
UF_INDEX = "unity_assets.json"


def _uf_data_dir(root):
    u = unity_info(root)
    return u, u.get("data")


def _uf_candidates(data_dir):
    """ملفات Unity القابلة للتعريب: ‎.assets / level / ‎.bundle وأي ملف يبدأ بـ UnityFS."""
    out = []
    skip_ext = (".ress", ".resource", ".dll", ".dylib", ".so", ".json", ".xml", ".txt", ".usm", ".acb", ".awb",
                ".png", ".jpg", ".mp4", ".bank", ".wem", ".bnk", ".pck", ".db", ".ini", ".dat", ".info", ".config",
                ".h", ".playable", ".manifest", ".hash")
    for dp, dns, fns in os.walk(data_dir):
        dns[:] = [d for d in dns if d not in ("Managed", "il2cpp_data", "MonoBleedingEdge", "Plugins", "CRIVideo_PC",
                                               "CRISound", BACKUP_DIR)]
        for fn in fns:
            low = fn.lower()
            if low.endswith(skip_ext) or low.startswith("."):
                continue
            p = os.path.join(dp, fn)
            try:
                with open(p, "rb") as f:
                    head = f.read(20)
            except OSError:
                continue
            if head.startswith(b"UnityFS\x00"):
                out.append((p, "bundle"))
            elif low.endswith(".assets") or re.fullmatch(r"level\d+", low) or low in ("globalgamemanagers", "mainData"):
                try:
                    ver = _st.unpack(">I", head[8:12])[0]
                except _st.error:
                    continue
                if 17 <= ver <= 40:
                    out.append((p, "assets"))
    return out


def _uf_open(path, kind, log=print):
    """يعيد [(اسم الملف الداخلي، UFSerialized)] و الحزمة (أو None)."""
    if kind == "assets":
        f = open(path, "rb")
        size = os.path.getsize(path)

        def rd(off, n, f=f):
            f.seek(off)
            return f.read(n)
        return [(os.path.basename(path), UFSerialized(rd, size, os.path.basename(path)))], f
    b = UFBundle(path)
    out = []
    for o, s, fl, name in b.nodes:
        if name.lower().endswith((".ress", ".resource")) or s < 64:
            continue
        try:
            out.append((name, UFSerialized(lambda off, n, o=o: b.read(o + off, n), s, name)))
        except Exception:  # noqa
            pass
    return out, b


def _uf_close(h):
    try:
        h.close()
    except Exception:  # noqa
        pass


def _uf_mono_scripts(sf, scripts):
    for o in sf.objects:
        if o[3] != UF_CLASS_MONOSCRIPT:
            continue
        try:
            d = sf.obj_data(o)
            _, p = _uf_str(d, 0)
            p += 4 + 16
            cls, p = _uf_str(d, p)
            ns, p = _uf_str(d, p)
            scripts[(sf.name.lower(), o[0])] = (ns + "." + cls) if ns else cls
        except Exception:  # noqa
            pass


def _uf_script_of(sf, data, scripts):
    try:
        fid, pid = _st.unpack("<iq", data[16:28])
    except _st.error:
        return ""
    if fid == 0:
        key = sf.name.lower()
    elif 0 < fid <= len(sf.externals):
        key = re.split(r"[\\/]", sf.externals[fid - 1])[-1].lower()
    else:
        return ""
    return scripts.get((key, pid), "")


UF_PLACEHOLDER = {"new text", "enter text...", "option a", "option b", "option c", "button", "toggle", "text", "label",
                  "sample text", "placeholder", "abc", "aaa", "test", "debug", "todo", "dummy", "sample", "hoge", "fuga",
                  "new", "none", "null", "empty", "temp", "tmp", "lorem ipsum", "item", "object", "platform"}
UF_CODE = re.compile(r"\w\s*\(.*\)|==|!=|<-|->|\bgoto\b|;\s*$|[{}\[\]=|\\@#$^~`]|\.(json|txt|png|jpe?g|asset|prefab|bundle|"
                     r"cs|lua|unity|mat|anim|controller|wav|ogg|mp3|csv|xml)\b|^[\w ]{1,24}\s:\s*$|/\s*$|^\s*/|\w_\w|"
                     r"\b[A-Za-z]{1,3}\d+[A-Za-z]*\b(?![.,])|^\r|\r(?!\n)", re.I)
UF_PASCAL = re.compile(r"[A-Z][a-z]+(?:[A-Z][a-z0-9]*)+|[a-z]+(?:[A-Z][a-z0-9]*)+")
UF_LANG_SEG = re.compile(r"^(de|fr|it|es|es_n|es_la|pt|pt_br|br|ko|kr|ja|jp|zh|zh_tw|zh_cn|zh_hans|zh_hant|cn|tw|chs|cht|"
                         r"ru|pl|tr|th|vi|id|nl|sv|fi|da|no|cs|hu|uk|ar)$", re.I)


UF_CJK_LANGS = ("ja", "zh", "ko")
_UF_CJK_SEEN = set()  # جمل آسيوية مرّت في الملف الجاري فحصه بلغة «تلقائي»


def _cjk_script(s):
    return "ja" if re.search("[\u3040-\u30ff]", s) else "ko" if re.search("[\uac00-\ud7af]", s) else "zh"


def uf_src_lang(src_lang):
    """لغة المصدر لاختيار ملفات اللغة: «تلقائي» = الإنجليزية (وإلا استُبعدت ‎.../text/en مع باقي اللغات
    فلم تُستخرج قصة Digimon Survive)."""
    s = (src_lang or "").strip().lower()
    return "en" if s in ("", "auto") else s


def _uf_other_lang_path(rel, src_lang="en"):
    """ملفات لغات أخرى (‎.../text/de، ‎.../ko/...) لا نترجمها: نعرّب نسخة لغة المصدر فقط."""
    src = uf_src_lang(src_lang)
    for seg in re.split(r"[\\/]", rel.lower()):
        seg = re.sub(r"\.(bundle|unity3d|assets|txt|bytes|json)$", "", seg)
        if UF_LANG_SEG.match(seg) and seg.split("_")[0] != src:
            return True
    return False


def _uf_other_lang_name(name, src_lang="en"):
    src = uf_src_lang(src_lang)
    toks = [x for x in re.split(r"[_\-.\s/]+", (name or "").lower()) if x]
    for i, tk in enumerate(toks[1:], 1):
        two = tk + "_" + toks[i + 1] if i + 1 < len(toks) else ""
        for c in (two, tk):
            if c and UF_LANG_SEG.match(c) and c.split("_")[0] != src:
                return True
    return False


def unity_assets_revert(root, log=print):
    """يعيد ملفات اللعبة التي كتبنا فيها (طبقة التعريب داخل الملفات) إلى أصلها ويحذف الفهرس."""
    import shutil
    idx = unity_assets_index(root)
    if not idx:
        return 0
    u, data_dir = _uf_data_dir(root)
    rels = list((idx.get("files") or {}).keys()) + list((idx.get("sqlite") or {}).keys()) + \
        ([idx["il2cpp"]] if idx.get("il2cpp") else [])
    for dp, _, fns in os.walk(data_dir or root):
        rels += [os.path.relpath(os.path.join(dp, f), root) for f in fns if f.startswith("catalog") and f.endswith(".json")]
    n = 0
    for rel in rels:
        b = os.path.join(root, BACKUP_DIR, rel)
        if os.path.isfile(b):
            shutil.copyfile(b, os.path.join(root, rel))
            n += 1
    try:
        os.remove(os.path.join(root, BACKUP_DIR, UF_INDEX))
    except OSError:
        pass
    if n and u.get("platform") == "mac":
        _mac_resign(os.path.join(root, u["exe"]), log)
    if n:
        log("أُعيدت %d ملف من ملفات اللعبة لأصلها (التعريب داخل الملفات غير مفعّل لهذه اللعبة)." % n)
    return n


def _uf_text_ok(s, src_lang="en"):
    """نص من ملف بيانات نصي معروف (عمود الإنجليزي في قاعدة بيانات، جدول ترجمة، مفتاح text في JSON):
    نقبل الوسوم و\\n والمتغيرات {0}، ونرفض فقط المعرّفات البرمجية الواضحة."""
    if not looks_translatable(s) or len(s) > 20000:
        return False
    if src_lang in ("en", "", "auto") and UF_CJK.search(s):
        if _uf_cjk_wanted(s.strip(), False):
            _UF_CJK_SEEN.add(s.strip())
        return False
    t = s.strip()
    if " " not in t and ("_" in t or UF_PASCAL.fullmatch(t) or re.search(r"[A-Za-z]\d|\d[A-Za-z]", t)):
        return False
    return True


def _uf_cjk_wanted(t, liberal):
    """جملة يابانية أو صينية أو كورية؟ قواعد الإنجليزية (المسافات والحروف الكبيرة) لا تنطبق عليها."""
    if UF_CODE.search(t):
        return False
    letters = [c for c in t if c.isalpha()]
    n = len(UF_CJK.findall(t))
    if not letters or n < 0.5 * len(letters):
        return False
    return liberal or n >= 2 and (t[-1:] in "。！？…」』♪～.!?" or n >= 8)


def _uf_wanted(s, liberal, src_lang="en"):
    if not looks_translatable(s) or len(s) > 20000:
        return False
    t = s.strip()
    if uf_src_lang(src_lang) in UF_CJK_LANGS and UF_CJK.search(t):
        return _uf_cjk_wanted(t, liberal)
    if src_lang in ("en", "", "auto"):
        if UF_CJK.search(s):
            if _uf_cjk_wanted(t, False):
                _UF_CJK_SEEN.add(t)  # لا نأخذه الآن، ونعدّه: قد تكون هذه لغة اللعبة الوحيدة
            return False
        letters = [c for c in t if c.isalpha()]
        if not letters or sum(1 for c in letters if c.isascii()) < 0.9 * len(letters):
            return False  # بايتات عشوائية تشبه النص (^ͨX)
    if t.lower() in UF_PLACEHOLDER or UF_CODE.search(s) or "  " in t.replace(".  ", ". "):
        return False
    if any(UF_PASCAL.fullmatch(w.strip(".,:;!?'\"()")) for w in t.split()):
        return False  # أسماء برمجية: OtherBg / MapPosX / ScriptId
    if re.search(r"[A-Za-z]:[A-Za-z]|:\s+$|[a-z][A-Z]\b|\b[A-Za-z]+\d+\b|\b\d+[A-Za-z]{2,}\b", s):
        return False  # CamDir:SW / «X : » / handsD / Equip1
    core = re.sub(r"[^A-Za-z]", "", t)
    if src_lang in ("en", "", "auto") and (len(core) < 2 or (" " not in t and t.islower())):
        return False  # D / U / topdown / walking / usiro: معرّفات لا نصوص
    if (len(core) >= 3 and len(set(core.lower())) <= 2) or (len(core) <= 2 and not core.isupper()):
        return False  # aaaa / ssss / Bg / v'
    if sum(1 for c in t if c.isalnum() or c in " .,!?'’-…:\"()") < 0.8 * len(t):
        return False
    if liberal:
        return True
    w = t.split()
    return len(w) >= 3 and (t[-1:] in ".!?…" or len(w) >= 5) and t[:1].isupper()


UF_JSON_TEXT_KEY = re.compile(r"(^|_)(text|texts|message|messages|msg|desc|description|caption|dialog|dialogue|line|lines|"
                              r"talk|title|subtitle|tips?|hint|body|content|speech|sentence|display_?name|label_?text|"
                              r"en|english|value)$", re.I)


def _uf_json_ok(v, key, src_lang="en"):
    """نصوص JSON: تحت مفاتيح نصية فقط (text/message/desc...)، أو جملة كاملة واضحة. ملفات الخرائط وسكربتات
    الأحداث والذكاء الاصطناعي مليئة بمعرّفات (Main / Wait / tilelayer) ترجمتها تكسر اللعبة."""
    k = re.sub(r"([a-z])([A-Z])", r"\1_\2", str(key or ""))
    if UF_JSON_TEXT_KEY.search(k):
        return _uf_text_ok(v, src_lang)
    return _uf_wanted(v, False, src_lang)


def _uf_json_walk(v, fn, key=None, rebuild=False):
    if isinstance(v, str):
        r = fn(v, key)
        return r if rebuild else None
    if isinstance(v, list):
        out = [_uf_json_walk(x, fn, key, rebuild) for x in v]
        return out if rebuild else None
    if isinstance(v, dict):
        out = {k: _uf_json_walk(x, fn, k, rebuild) for k, x in v.items()}
        return out if rebuild else None
    return v if rebuild else None


def _uf_ta_parse(body, src_lang="en"):
    """صيغة ملف TextAsset ونصوصه: json / tsv / kv (مفتاح=قيمة) / csv (عمود الإنجليزي). يعيد (الصيغة، النصوص)."""
    t = body.strip()
    if not t:
        return None, []
    if t[:1] in "{[" and t[-1:] in "}]":
        try:
            j = json.loads(body)
        except ValueError:
            return None, []
        acc = []
        _uf_json_walk(j, lambda v, key: acc.append(v) if _uf_json_ok(v, key, src_lang) else None)
        return "json", acc
    lines = [ln for ln in body.split("\n") if ln.strip()]
    if len(lines) < 2:
        return None, []
    head = [c.strip().lower() for c in re.split(r"[\t,]", lines[0])]
    en_col = next((i for i, c in enumerate(head) if c in ("en", "english", "en_us", "en-us", "eng", "text_en")), None)
    if sum(1 for ln in lines if "\t" in ln) >= 0.6 * len(lines):
        rows = [ln.rstrip("\r").split("\t") for ln in lines[1 if en_col is not None else 0:]]
        if en_col is not None:
            return "tsv:%d" % en_col, [r[en_col] for r in rows if len(r) > en_col and _uf_text_ok(r[en_col], src_lang)]
        # جدول بلا ترويسة: الحقل الأول معرّف غالباً، ونترجم الحقول النصية الأخرى
        kv2 = all(len(r) <= 2 for r in rows) and all(re.fullmatch(r"[\w.\-]+", r[0].strip()) for r in rows if r[0].strip())
        return "tsv", [f for r in rows for f in r[1:] if (_uf_text_ok(f, src_lang) if kv2 else _uf_wanted(f, False, src_lang))]
    if sum(1 for ln in lines if re.match(r"^\s*[\w.\-\[\]]+\s*=", ln)) >= 0.6 * len(lines):
        return "kv", [ln.split("=", 1)[1].strip().rstrip("\r") for ln in lines
                      if "=" in ln and _uf_text_ok(ln.split("=", 1)[1].strip().rstrip("\r"), src_lang)]
    if en_col is not None and "," in lines[0]:
        import csv
        rows = list(csv.reader(io.StringIO(body)))
        return "csv:%d" % en_col, [r[en_col] for r in rows[1:] if len(r) > en_col and _uf_text_ok(r[en_col], src_lang)]
    return None, []


def _uf_ta_rebuild(body, fmt, tr):
    if fmt == "json":
        j = json.loads(body)
        j = _uf_json_walk(j, lambda v, key: tr.get(v, v) if _uf_json_ok(v, key) else v, rebuild=True)
        return json.dumps(j, ensure_ascii=False, indent=1 if "\n" in body[:200] else None)
    if fmt.startswith("tsv"):
        col = int(fmt.split(":")[1]) if ":" in fmt else None
        rows = [ln.rstrip("\r").split("\t") for ln in body.split("\n") if ln.strip()]
        kv2 = all(len(r) <= 2 for r in rows) and all(re.fullmatch(r"[\w.\-]+", r[0].strip()) for r in rows if r[0].strip())
        out = []
        for i, ln in enumerate(body.split("\n")):
            cr = "\r" if ln.endswith("\r") else ""
            fs = ln[:len(ln) - len(cr)].split("\t")
            for k in range(len(fs)):
                if (col is None and k > 0 and (_uf_text_ok(fs[k]) if kv2 else _uf_wanted(fs[k], False))) or k == col:
                    fs[k] = tr.get(fs[k], fs[k])
            out.append("\t".join(fs) + cr)
        return "\n".join(out)
    if fmt == "kv":
        out = []
        for ln in body.split("\n"):
            if "=" in ln:
                k, v = ln.split("=", 1)
                cr = "\r" if v.endswith("\r") else ""
                core = v[:len(v) - len(cr)]
                lead = core[:len(core) - len(core.lstrip())]
                val = core.strip()
                ln = k + "=" + lead + (tr.get(val, val) if _uf_text_ok(val) else val) + cr
            out.append(ln)
        return "\n".join(out)
    if fmt.startswith("csv"):
        import csv
        col = int(fmt.split(":")[1])
        rows = list(csv.reader(io.StringIO(body)))
        for r in rows[1:]:
            if len(r) > col:
                r[col] = tr.get(r[col], r[col])
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\r\n" if "\r\n" in body else "\n").writerows(rows)
        return buf.getvalue()
    return body


UF_STORY_CLASSES = re.compile(r"(^|\.)\w*(Scenario|Story|Novel|Dialog(ue)?Data|Conversation|Script(Data|Asset)|Chapter|"
                              r"Episode|Talk(Data)?|Event(Text|Message)s?)\w*$", re.I)


def _uf_story_ok(s, src_lang="en"):
    if not _uf_wanted(s, True, src_lang):
        return False
    t = s.strip()
    return len(t.split()) >= 2 or t[-1:] in ".!?…。！？」』" or len(UF_CJK.findall(t)) >= 6


def _uf_object_texts(sf, o, data, scripts, src_lang):
    """النصوص القابلة للترجمة في كائن: [(موضع، طول، نص)] أو للنصوص النصية JSON: [(None, None, نص)]."""
    cid = o[3]
    if cid == UF_CLASS_MONOBEHAVIOUR:
        cls = _uf_script_of(sf, data, scripts)
        liberal = bool(cls and UF_TEXT_CLASSES.search(cls))
        if not liberal and cls and UF_STORY_CLASSES.search(cls):
            # سيناريو قصة (CizaNovel.Implement.Scenario في Smash Girls): الحوار قد يكون قصيراً بلا علامة ترقيم،
            # لكن الكلمة الواحدة بلا ترقيم قد تكون اسم متحدث أو أمراً يقارن به الكود فلا نلمسها
            return [(p, L, s) for p, L, s in uf_scan_strings(data, 28) if p >= 28 + 4 and _uf_story_ok(s, src_lang)]
        return [(p, L, s) for p, L, s in uf_scan_strings(data, 28) if p >= 28 + 4 and _uf_wanted(s, liberal, src_lang)]
    if cid == UF_CLASS_TEXTMESH:
        try:
            s, _ = _uf_str(data, 12)
        except Exception:  # noqa
            return []
        return [(12, len(s.encode("utf-8")), s)] if _uf_wanted(s, True, src_lang) else []
    if cid == UF_CLASS_TEXTASSET:
        try:
            nm, p = _uf_str(data, 0)
            if _uf_other_lang_name(nm, src_lang):
                return []  # system_de / story_ja ...: ملف لغة أخرى
            n = _st.unpack("<i", data[p:p + 4])[0]
            body = data[p + 4:p + 4 + n].decode("utf-8")
        except Exception:  # noqa
            return []
        fmt, found = _uf_ta_parse(body.lstrip("\ufeff"), src_lang)
        return [(None, fmt, x) for x in found]
    return []


UF_MEDIA_EXT = (".mp4", ".webm", ".mov", ".avi", ".ogv", ".usm", ".acb", ".awb", ".bank", ".wem", ".bnk", ".pck",
                ".wav", ".ogg", ".mp3", ".png", ".jpg", ".jpeg", ".json", ".xml", ".txt", ".csv", ".hash", ".manifest",
                ".db", ".sqlite", ".bytes", ".dat", ".ini", ".cfg", ".srt", ".vtt", ".ttf", ".otf")


def unity_encrypted_bundles(root):
    """حزم في StreamingAssets ليست UnityFS ولا ملف وسائط معروف (مثل game_bin في SiNiSistar 2): أصول اللعبة
    مشفّرة بطريقة المطوّر. لا نفك تشفيرها؛ نكتشفها لنقترح ترجمة الشاشة. يعيد (عدد الملفات، الحجم)."""
    try:
        _, data_dir = _uf_data_dir(root)
    except Exception:  # noqa
        return 0, 0
    sa = os.path.join(data_dir or "", "StreamingAssets")
    n = size = 0
    if not os.path.isdir(sa):
        return 0, 0
    for dp, dns, fns in os.walk(sa):
        dns[:] = [d for d in dns if d != BACKUP_DIR]
        for fn in fns:
            if fn.startswith(".") or fn.lower().endswith(UF_MEDIA_EXT):
                continue
            p = os.path.join(dp, fn)
            try:
                sz = os.path.getsize(p)
                if sz < 4096:
                    continue
                with open(p, "rb") as f:
                    head = f.read(16)
            except OSError:
                continue
            if head.startswith((b"UnityFS", b"UnityWeb", b"UnityRaw", b"SQLite format", b"PK\x03\x04", b"\x1f\x8b",
                                b"RIFF", b"OggS", b"ID3", b"CRID", b"AKPK", b"BKHD", b"FSB5")):
                continue
            n += 1
            size += sz
    return n, size


# ---- نصوص مكتوبة داخل كود اللعبة (IL2CPP): جدول String Literals في global-metadata.dat ----
IL2CPP_SANITY = 0xFAB11BAF


def il2cpp_metadata_path(data_dir):
    p = os.path.join(data_dir or "", "il2cpp_data", "Metadata", "global-metadata.dat")
    return p if os.path.isfile(p) else None


def il2cpp_literals(data):
    """يقرأ نصوص الكود من global-metadata.dat (الإصدارات 24–31: Unity 2018–2022).
    يعيد (الإصدار، [النصوص]) أو يرفع ValueError إن كان الملف مشفّراً أو بصيغة لا نعرفها (لا نفك التشفير)."""
    if len(data) < 64:
        raise ValueError("ملف قصير")
    sanity, ver, lo, ls, do, ds = _st.unpack_from("<Iiiiii", data, 0)
    if sanity != IL2CPP_SANITY:
        raise ValueError("global-metadata.dat مشفّر أو معدّل من المطوّر")
    if not 24 <= ver <= 31:
        raise ValueError("إصدار metadata %d غير مدعوم بعد" % ver)
    if ls % 8 or lo < 0 or do < 0 or lo + ls > len(data) or do + ds > len(data):
        raise ValueError("جدول النصوص غير متوقع")
    out = []
    for i in range(ls // 8):
        n, di = _st.unpack_from("<Ii", data, lo + 8 * i)
        if di < 0 or di + n > ds:
            raise ValueError("جدول النصوص غير متوقع (%d)" % i)
        out.append(data[do + di:do + di + n].decode("utf-8", "replace"))
    return ver, out


def il2cpp_literals_write(data, tr):
    """يعيد بناء بيانات النصوص مع الترجمات (tr: نص أصلي ← نص جديد) ويضعها في آخر الملف.
    بقية الملف كما هو؛ يتغير فقط مكان وطول بيانات النصوص في الرأس وجدول الأطوال. يعيد (البيانات، عدد المكتوب)."""
    _, lits = il2cpp_literals(data)
    _, _, lo, ls, _, _ = _st.unpack_from("<Iiiiii", data, 0)
    out = bytearray(data)
    pad = (-len(out)) & 7
    out += b"\x00" * pad
    base = len(out)
    blob = bytearray()
    k = 0
    for i, s in enumerate(lits):
        t = tr.get(s)
        if t is not None and t != s:
            k += 1
            s = t
        b = s.encode("utf-8")
        _st.pack_into("<Ii", out, lo + 8 * i, len(b), len(blob))
        blob += b
    if not k:
        return data, 0
    out += blob
    _st.pack_into("<ii", out, 16, base, len(blob))
    return bytes(out), k


def _uf_code_wanted(s, src_lang="en"):
    """نص من كود اللعبة: الجمل كاملة، وعبارات الواجهة القصيرة (كلمتان فأكثر تبدأ بحرف كبير: «New Game»).
    الكلمة الواحدة لا نلمسها: قد تكون اسم حالة أو مفتاحاً يقارن به الكود."""
    if _uf_wanted(s, False, src_lang):
        return True
    t = s.strip()
    w = t.split()
    return (2 <= len(w) <= 12 and t[:1].isupper() and "\n" not in t and _uf_wanted(s, True, src_lang)
            and all(re.fullmatch(r"[A-Za-z][A-Za-z'’\-]*[.,!?:…]?|[\d.,%]+|&", x) for x in w))


UF_WEAK_TEXTS = 150


def unity_weak_reason(root, n_texts):
    """تعريب ملفات Unity وجد نصوصاً قليلة (قوائم فقط) والترجمة أثناء اللعب غير متاحة: سبب مختصر للمستخدم، أو None."""
    if n_texts >= UF_WEAK_TEXTS:
        return None
    n, size = unity_encrypted_bundles(root)
    if n and size > 1 << 20:
        return ("وُجد %d نص فقط؛ بقية نصوص اللعبة داخل حزم مشفّرة (%d ملف) لا يقرؤها البرنامج" % (n_texts, n))
    return ("وُجد %d نص فقط في ملفات اللعبة؛ غالباً بقية النصوص مبنية داخل كود اللعبة (IL2CPP) "
            "ولا تصلها الترجمة أثناء اللعب على هذا الجهاز" % n_texts)


UF_SCAN_CACHE = "unity_scan_cache.json"


# كلمات شائعة لا تخلو منها جملة عادية: تكفي للتفريق بين لغات الحروف اللاتينية
_LANG_WORDS = {k: set(v.split()) for k, v in {
    "en": "the and you is are of to it that this for with your have not what was be i we my can will do me on in he she they",
    "de": "der die das und ist nicht ich du sie wir ein eine mit für auf den dem zu es sich was wie hast habe kann keine wird",
    "fr": "l d qu n à au aux en le la les et est vous je tu nous un une des pour dans que qui ne pas avec ce cette sur il elle votre être du",
    "es": "el los las y es usted yo tú un una para en que no con por este esta se lo su pero más como está del",
    "it": "il gli e è che non un una per in con sono ho hai questo questa del della si ma come mi ti di",
    "pt": "o os as e é você eu não um uma para em que com por este esta se seu mas mais como está do da",
    "pl": "i w nie jest to się na z że do co jak ja ty mam ale tak był być dla",
    "tr": "ve bir bu ne için ben sen değil ile çok var yok da de mi ama daha gibi",
    "nl": "de het een en is niet ik je wij van op dat met voor zijn heb wat maar ook"}.items()}


def text_lang(s):
    """لغة جملة لاتينية من كلماتها الشائعة، أو None إن لم تكن واضحة (كلمة أو كلمتان، أو تعادل)."""
    ws = re.findall(r"[^\W\d_]+", s.lower())
    if len(ws) < 3:
        return None
    n = sorted(((sum(1 for w in ws if w in v), k) for k, v in _LANG_WORDS.items()), reverse=True)
    return n[0][1] if n[0][0] >= 2 and n[0][0] > n[1][0] else None


def cjk_main_lang(texts):
    """لغة لعبة نصوصها آسيوية في معظمها: ja أو ko أو zh، وإلا None."""
    c = [s for s in texts if UF_CJK.search(s)]
    if len(c) < 40 or len(c) < 0.6 * len(texts):
        return None
    # فيها نسخة إنجليزية حقيقية (جمل لا قوائم): اللاعب يلعبها بالإنجليزية غالباً، وFromLanguage آسيوية تجعل
    # XUnity يتجاهل الإنجليزي (Digimon Survive: «New Game» وكل القوائم بقيت بلا ترجمة)
    if sum(1 for s in texts if text_lang(s) == "en") >= 100:
        return None
    n = [_cjk_script(s) for s in c]
    return next((k for k in ("ja", "ko") if n.count(k) > 0.3 * len(c)), "zh")


def xunity_set_source(root, lang):
    """لغة اللعبة لإضافة الترجمة أثناء اللعب (كانت الإنجليزية دائماً في الوضع التلقائي)."""
    p = os.path.join(root, "BepInEx", "config", "AutoTranslatorConfig.ini")
    if not lang or not os.path.isfile(p):
        return False
    txt, bom = _read_text(p)
    new = re.sub(r"(?m)^FromLanguage=.*$", "FromLanguage=" + lang, txt)
    if new != txt:
        _write_text(p, new, bom)
    return new != txt


UF_EN_SEG = re.compile(r"^(en|en_us|en_gb|eng|english)$", re.I)


def unity_english_files(root):
    """في ملفات اللعبة نسخة إنجليزية باسم اللغة بجانب لغة أخرى (‎.../text/en و‎.../text/ko). أسماء فقط، بلا فتح ملفات.
    أثبت من عدّ الجمل: نصوص Digimon Survive المقروءة 213 ومعظمها ياباني، وقصتها الإنجليزية في حزم لا تُقرأ."""
    data_dir = _uf_data_dir(root)[1]
    if not data_dir or not os.path.isdir(data_dir):
        return False
    en = other = False
    for dp, dns, fns in os.walk(data_dir):
        dns[:] = [d for d in dns if d not in ("Managed", "il2cpp_data", "MonoBleedingEdge", "Plugins", BACKUP_DIR)]
        for n in dns + fns:
            seg = re.sub(r"\.(bundle|unity3d|assets|txt|bytes|json)$", "", n.lower())
            en = en or bool(UF_EN_SEG.match(seg))
            other = other or bool(UF_LANG_SEG.match(seg))
        if en and other:
            return True
    return False


def xunity_fix_source(root):
    """تعريب سابق اختار لغة آسيوية للعبة فيها نسخة إنجليزية: ترجع الإنجليزية قبل التشغيل، بلا إعادة تعريب."""
    p = os.path.join(root, "BepInEx", "config", "AutoTranslatorConfig.ini")
    try:
        cur = re.search(r"(?m)^FromLanguage=(\S*)", _read_text(p)[0])
    except OSError:
        return False
    return bool(cur and cur.group(1) in UF_CJK_LANGS and unity_english_files(root) and xunity_set_source(root, "en"))


def english_version_only(texts, log=print):
    """لعبة فيها قصتها بالإنجليزية وبلغات أخرى (Chained Echoes): نترجم الإنجليزية وحدها. لغة أخرى تُستبعد فقط إن كان
    حجمها يقارب الإنجليزية (نسخة كاملة)، ولا يُستبعد من النصوص إلا الواضح أنه منها. وإلا يبقى كل شيء كما هو."""
    langs = [text_lang(s) for s in texts]
    n = {k: langs.count(k) for k in set(langs) if k}
    en = n.get("en", 0)
    drop = {k for k, c in n.items() if k != "en" and en >= 100 and c >= 0.3 * en}
    if not drop:
        return texts
    out = [s for s, k in zip(texts, langs) if k not in drop]
    log("اللعبة بعدة لغات (%s): تُرجمت النسخة الإنجليزية فقط، وتُرك %d نصاً من اللغات الأخرى" % (
        "، ".join(sorted(drop)), len(texts) - len(out)))
    return out


def unity_assets_extract(root, log=print, src_lang="en", progress=None, write_index=True):
    """نصوص ملفات اللعبة بلغتها. تلقائي: الإنجليزية إن وُجدت، وإلا (نصوص قليلة) نبحث عن اليابانية فالصينية فالكورية."""
    if (src_lang or "auto").strip().lower() not in ("", "auto"):
        return _unity_assets_scan(root, log, src_lang, progress, write_index=write_index)
    texts = _unity_assets_scan(root, log, "auto", progress, write_index=write_index)
    # لا نجمع اللغات الآسيوية معاً: لعبة بالإنجليزية واليابانية والصينية والكورية فيها ثلاثة أضعاف الإنجليزية
    seen, (_u, data_dir) = _unity_assets_scan.cjk, _uf_data_dir(root)
    folders = {seg.split("_")[0] for p, _k in (_uf_candidates(data_dir) if data_dir and len(texts) < UF_WEAK_TEXTS else ())
               for seg in re.split(r"[\\/.]", os.path.relpath(p, data_dir).lower()) if UF_LANG_SEG.match(seg)}
    for lang in UF_CJK_LANGS:
        if not (seen.get(lang, 0) >= 40 and seen[lang] > 2 * len(texts) or lang in folders):
            continue
        got = _unity_assets_scan(root, lambda *_: None, lang, progress, write_index=write_index)
        n = sum(1 for s in got if UF_CJK.search(s))
        if n >= 40 and n > 2 * (len(got) - n):  # كلمات إنجليزية قليلة (Start وSave) لا تعني نسخة إنجليزية
            log("اللعبة بلا نسخة إنجليزية: وُجد %d نص (%s)" % (len(got), lang))
            return got
        if write_index:
            _unity_assets_scan(root, lambda *_: None, "auto", progress, write_index=True)  # الفهرس للنتيجة المعتمدة
    return texts


def _unity_assets_scan(root, log=print, src_lang="en", progress=None, _nocache=False, write_index=True):
    """يمسح ملفات اللعبة (‎.assets والحزم) ويحفظ فهرساً بأماكن النصوص والخطوط. يعيد قائمة النصوص."""
    u, data_dir = _uf_data_dir(root)
    _unity_assets_scan.cjk = {}
    if not data_dir or not os.path.isdir(data_dir):
        return []
    files = [(p, k) for p, k in _uf_candidates(data_dir) if not _uf_other_lang_path(os.path.relpath(p, data_dir), src_lang)]
    log("Unity: فحص %d ملف بيانات داخل اللعبة..." % len(files))
    diag = []  # ملخص تشخيصي يدخل في تقرير المشكلة
    fdiag = []
    # ذاكرة الفحص: الملفات التي لم تتغير منذ آخر فحص لا تُفتح من جديد (Digimon Survive: 6 آلاف حزمة، 6.7 GB
    # كانت تُفك كلها في كل «تحديث التعريب»). تُبطل مع كل إصدار جديد من البرنامج أو تغيّر أصناف السكربتات.
    cache_p = os.path.join(root, BACKUP_DIR, UF_SCAN_CACHE)
    cache = {}
    if not _nocache:
        try:
            with open(cache_p, encoding="utf-8") as f:
                cache = json.load(f)
            if cache.get("v") != VERSION or cache.get("src_lang") != src_lang:
                cache = {}
        except (OSError, ValueError):
            cache = {}
    cfiles = cache.get("files") or {}
    scripts, plan, reused = {}, [], 0
    for i, (p, kind) in enumerate(files):
        rel = os.path.relpath(p, root)
        src = _clean_original(root, rel, p)
        try:
            st = os.stat(src)
            sig = [os.path.relpath(src, root), st.st_size, st.st_mtime_ns]
        except (OSError, TypeError, ValueError):
            sig = None
        ce = cfiles.get(rel)
        if ce and sig and ce.get("sig") == sig:
            for k0, k1, nm in ce.get("scripts") or []:
                scripts[(k0, k1)] = nm
            plan.append((p, kind, rel, None, None, ce))
            reused += 1
            continue
        if kind == "bundle" and not getattr(_unity_assets_scan, "_lz4", False):
            _unity_assets_scan._lz4 = True  # فك أسرع للحزم (وإلا نفك بطريقة بطيئة مدمجة): مرة واحدة فقط
            _ensure_module("lz4", "lz4", lambda *_: None)
        try:
            sfs, h = _uf_open(src, kind, log)
        except Exception as e:  # noqa
            log("تخطي %s: %s" % (os.path.basename(p), e))
            continue
        fs_ = {}
        for _, sf in sfs:
            _uf_mono_scripts(sf, fs_)
        scripts.update(fs_)
        plan.append((p, kind, rel, sfs, h, {"sig": sig, "scripts": [[k[0], k[1], v] for k, v in fs_.items()]}))
    import hashlib
    sh = hashlib.md5(json.dumps(sorted([list(k) + [v] for k, v in scripts.items()]),
                                ensure_ascii=False).encode()).hexdigest()
    if reused and cache.get("sh") != sh:  # أصناف السكربتات تغيّرت: نتائج الملفات المحفوظة قد لا تصح
        for _p, _k, _r, _sfs, h, _ce in plan:
            if h is not None:
                _uf_close(h)
        return _unity_assets_scan(root, log, src_lang, progress, _nocache=True, write_index=write_index)
    if reused:
        log("Unity: %d ملف لم يتغير منذ آخر فحص (لا يُفتح من جديد)" % reused)
    texts, seen, index, fonts = [], set(), {}, 0
    mb_diag = {}
    new_cache = {}

    def _take(strs):
        for s_ in strs:
            if s_ not in seen:
                seen.add(s_)
                texts.append(s_)

    def _mb_merge(dst, src_):
        for cls, v in src_.items():
            c = dst.setdefault(cls, [0, 0, 0, []])
            c[0] += v[0]
            c[1] += v[1]
            c[2] += v[2]
            c[3].extend(x for x in v[3] if len(c[3]) < 6)

    for i, (p, kind, rel, sfs, h, ce) in enumerate(plan):
        if progress:
            progress(i, len(plan))
        if sfs is None:  # من ذاكرة الفحص
            if ce.get("index"):
                index[rel] = ce["index"]
            _take(ce.get("texts") or [])
            fonts += ce.get("fonts") or 0
            fdiag.extend(ce.get("fdiag") or [])
            if len(diag) < 400:
                diag.extend(ce.get("diag") or [])
            _mb_merge(mb_diag, ce.get("mb") or {})
            new_cache[rel] = ce
            continue
        fi = {"kind": kind, "nodes": {}}
        f_texts, f_fonts, f_fdiag, f_diag, f_mb = [], 0, [], [], {}
        f_seen = set()
        _UF_CJK_SEEN.clear()
        for node, sf in sfs:
            sf_fonts = {}  # pathID ← اسم الخط: لمعرفة مصدر كل خط TextMeshPro
            for o in sf.objects:
                if o[3] == UF_CLASS_FONT and o[2] <= 64 << 20:
                    try:
                        sf_fonts[o[0]] = (uf_font_parse(sf.obj_data(o)) or {}).get("name") or "?"
                    except Exception:  # noqa
                        pass
            for o in sf.objects:
                if o[3] not in (UF_CLASS_MONOBEHAVIOUR, UF_CLASS_TEXTASSET, UF_CLASS_TEXTMESH, UF_CLASS_FONT):
                    continue
                if o[2] > 64 << 20:
                    continue
                try:
                    data = sf.obj_data(o)
                except Exception:  # noqa
                    continue
                if o[3] == UF_CLASS_FONT:
                    fp = uf_font_parse(data)
                    blob = uf_font_blob(data)
                    f_fdiag.append("Font %s | %s | data %s | names %s" % (
                        rel, fp["name"] if fp else "?", (fp or {}).get("len", "?") if fp else (blob[1] if blob else "?"),
                        ",".join((fp or {}).get("names") or [])))
                    if blob or fp:
                        fi["nodes"].setdefault(node, []).append(o[0])
                        f_fonts += 1
                    continue
                found = _uf_object_texts(sf, o, data, scripts, src_lang)
                if o[3] == UF_CLASS_MONOBEHAVIOUR:
                    try:  # تشخيص: أي أصناف فيها نصوص قصيرة لم نأخذها؟ (جداول ترجمة بأسماء غير معروفة)
                        cls = _uf_script_of(sf, data, scripts) or "?"
                        if cls.endswith("TMP_FontAsset") and len(f_fdiag) < 30:
                            f_fdiag.append(uf_tmp_font_diag(rel, data, sf_fonts))
                        lib_s = [x for q, _, x in uf_scan_strings(data, 28) if q >= 32 and _uf_wanted(x, True, src_lang)]
                        if lib_s:
                            c = f_mb.setdefault(cls, [0, 0, 0, []])
                            c[0] += 1
                            c[1] += len(lib_s)
                            c[2] += len(found)
                            taken = {x for _, _, x in found}
                            c[3].extend(x for x in lib_s[:40] if x not in taken and len(c[3]) < 6)
                    except Exception:  # noqa
                        pass
                if o[3] == UF_CLASS_TEXTASSET and len(f_diag) < 60:
                    try:
                        nm, q = _uf_str(data, 0)
                        n = _st.unpack("<i", data[q:q + 4])[0]
                        pv = data[q + 4:q + 4 + min(n, 160)]
                    except Exception:  # noqa
                        nm, n, pv = "?", 0, b""
                    f_diag.append("TextAsset %s | %s | %d bytes | %s | %d نص | %r" % (
                        rel, nm, n, (found[0][1] if found else "-"), len(found), pv))
                if not found:
                    continue
                fi["nodes"].setdefault(node, []).append(o[0])
                for _, _, s_ in found:
                    if s_ not in f_seen:
                        f_seen.add(s_)
                        f_texts.append(s_)
        _uf_close(h)
        if fi["nodes"]:
            index[rel] = fi
        _take(f_texts)
        fonts += f_fonts
        fdiag.extend(f_fdiag)
        if len(diag) < 400:
            diag.extend(f_diag)
        _mb_merge(mb_diag, f_mb)
        ce.update(index=fi if fi["nodes"] else None, texts=f_texts, fonts=f_fonts, fdiag=f_fdiag[:20],
                  diag=f_diag, mb=f_mb, cjk=[_cjk_script(s) for s in _UF_CJK_SEEN])
        if ce.get("sig"):
            new_cache[rel] = ce
    try:
        os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
        _write_text(cache_p, json.dumps({"v": VERSION, "src_lang": src_lang, "sh": sh, "files": new_cache},
                                        ensure_ascii=False))
    except Exception:  # noqa
        pass
    _all = [x for ce_ in new_cache.values() for x in ce_.get("cjk") or []]
    _unity_assets_scan.cjk = {k: _all.count(k) for k in UF_CJK_LANGS}
    sql = {}
    for p in _uf_sqlite_files(data_dir):
        rel = os.path.relpath(p, root)
        try:
            cols, found = _uf_sqlite_scan(_clean_original(root, rel, p), src_lang)
        except Exception as e:  # noqa
            log("تخطي %s: %s" % (os.path.basename(p), e))
            continue
        if cols:
            sql[rel] = cols
            for s in found:
                if s not in seen:
                    seen.add(s)
                    texts.append(s)
            log("قاعدة بيانات %s: %d جدول فيه نصوص" % (os.path.basename(p), len(cols)))
    il2 = None
    mp = il2cpp_metadata_path(data_dir)
    if mp:
        rel = os.path.relpath(mp, root)
        try:
            with open(_clean_original(root, rel, mp), "rb") as f:
                ver, lits = il2cpp_literals(f.read())
            got = [x for x in dict.fromkeys(lits) if _uf_code_wanted(x, src_lang)]
            for x in got:
                if x not in seen:
                    seen.add(x)
                    texts.append(x)
            if got:
                il2 = rel
            fdiag.append("IL2CPP metadata v%d: %d نص في الكود، المأخوذ %d" % (ver, len(lits), len(got)))
            log("نصوص داخل كود اللعبة (IL2CPP): %d" % len(got))
        except Exception as e:  # noqa
            fdiag.append("IL2CPP metadata: %s" % e)
            log("نصوص كود اللعبة (IL2CPP): %s" % e)
    if uf_src_lang(src_lang) == "en":
        texts = english_version_only(texts, log)
    if not write_index:  # قراءة فقط (ترجمة مسبقة لإضافة XUnity): لا فهرس، فلا يُكتب شيء داخل ملفات اللعبة
        log("Unity: %d نص في ملفات اللعبة (قراءة فقط)" % len(texts))
        return texts
    os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
    with open(os.path.join(root, BACKUP_DIR, UF_INDEX), "w", encoding="utf-8") as f:
        json.dump({"version": VERSION, "files": index, "sqlite": sql, "il2cpp": il2, "texts": texts, "src_lang": src_lang},
                  f, ensure_ascii=False)
    try:
        lines = ["Game Arabizer %s — Unity %s %s" % (VERSION, u.get("version"), "IL2CPP" if u.get("il2cpp") else "Mono"),
                 "ملفات مفحوصة: %d | فيها نصوص: %d | نصوص: %d | خطوط: %d | SQLite: %s" % (
                     len(files), len(index), len(texts), fonts, ", ".join(sql) or "-"), ""]
        lines += ["%s: %d كائن" % (r, sum(len(v) for v in e["nodes"].values())) for r, e in index.items()]
        top = sorted(mb_diag.items(), key=lambda kv: -kv[1][1])[:40]
        if top:
            lines += ["", "MonoBehaviour (صنف | كائنات | نصوص محتملة | مأخوذة):"]
            for k, v in top:
                lines.append("  %s | %d | %d | %d" % (k, v[0], v[1], v[2]))
                if v[1] - v[2] >= 20 and v[3]:  # أمثلة لما لم نأخذه: يكفي التقرير القادم لمعرفة السبب
                    lines += ["      ✗ %r" % x[:100] for x in v[3]]
        enc = unity_encrypted_bundles(root)
        if enc[0]:
            lines += ["", "حزم غير مقروءة (مشفّرة أو بصيغة خاصة): %d ملف، %.1f MB" % (enc[0], enc[1] / 1e6)]
        # التقرير يأخذ آخر الملف: الملخص في الآخر
        lines = diag[:120] + ["", "عينة النصوص:"] + [repr(t[:120]) for t in texts[:250]] + [""] + fdiag[:80] + [""] + lines
        _write_text(os.path.join(root, BACKUP_DIR, "unity_assets_summary.txt"), "\n".join(lines) + "\n")
    except Exception:  # noqa
        pass
    log("Unity: %d نص في %d ملف، و%d خط داخل ملفات اللعبة" % (len(texts), len(index), fonts))
    return texts


def unity_assets_index(root):
    try:
        with open(os.path.join(root, BACKUP_DIR, UF_INDEX), encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa
        return None


def _ensure_module(mod, pip_name, log=print):
    import importlib
    import subprocess
    try:
        return importlib.import_module(mod)
    except ImportError:
        pass
    log("تثبيت %s ..." % pip_name)
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", pip_name],
                   capture_output=True, creationflags=_NOWIN)
    importlib.invalidate_caches()
    try:
        return importlib.import_module(mod)
    except ImportError:
        return None


UF_AR_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


UF_NORM = {"«": '"', "»": '"', "“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "—": "-", "–": "-", "…": "...",
           "\u00a0": " ", "\u202f": " "}


def _uf_norm_ar(v):
    """خطوط الألعاب كثيراً ما تخلو من «» و… و— وعلامات الاتجاه الخفية فتظهر مربعات: نستبدلها بمقابلات بسيطة."""
    v = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", v)
    return "".join(UF_NORM.get(c, c) for c in v)


def _uf_cff_to_glyf(font):
    """يحوّل خطاً بمنحنيات CFF ‏(OpenType ‏«OTTO») إلى منحنيات TrueType ‏(glyf) حتى يمكن دمج الحروف العربية فيه.
    خطوط GTA SA DE ‏(TwCen-Bold و Arial-BlackItalic: أزرار الخريطة) من هذا النوع، فكانت تُترك بلا عربية."""
    from fontTools.pens.cu2quPen import Cu2QuPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import newTable
    order = font.getGlyphOrder()
    gs = font.getGlyphSet()
    glyphs = {}
    for name in order:
        pen = TTGlyphPen(None)
        gs[name].draw(Cu2QuPen(pen, 1.0, reverse_direction=True))
        glyphs[name] = pen.glyph()
    for t in ("CFF ", "CFF2", "VORG"):
        if t in font:
            del font[t]
    glyf = font["glyf"] = newTable("glyf")
    glyf.glyphOrder = order
    glyf.glyphs = glyphs
    font["loca"] = newTable("loca")
    maxp = font["maxp"]
    maxp.tableVersion = 0x00010000
    for a in ("maxZones", "maxTwilightPoints", "maxStorage", "maxFunctionDefs", "maxInstructionDefs",
              "maxStackElements", "maxSizeOfInstructions", "maxComponentElements", "maxComponentDepth"):
        setattr(maxp, a, 0)
    maxp.maxZones = 1
    post = font["post"]
    post.formatType = 2.0
    post.extraNames = []
    post.mapping = {}
    post.glyphOrder = None
    font["head"].glyphDataFormat = 0
    font.sfntVersion = "\x00\x01\x00\x00"


def font_add_arabic(base_bytes, arabic_path, extra_cps=(), keep_existing=False, remap=None):
    """يضيف حروف الخط العربي (مع أشكال العرض المربوطة) لخط اللعبة نفسه، فتبقى حروفها اللاتينية كما هي.
    keep_existing: لا نستبدل حروفاً عربية موجودة في الخط (محركات تشكّل النص بجداول الخط نفسه مثل Unreal:
    استبدالها يفصل الحروف لأن قواعد الربط في الخط تعرف حروفه الأصلية فقط) — نضيف الناقص فقط.
    يعيد بيانات الخط الجديد أو None إن لم ينقص شيء (أو كان الخط العربي نفسه بلا glyf).
    خطوط CFF تُحوَّل أولاً إلى TrueType.
    remap: {رمز بديل: رمز عربي} — يرسم الحرف البديل بشكل الحرف العربي (محركات لا تقرأ إلا Shift-JIS مثل Artemis)."""
    import copy
    from fontTools.ttLib import TTFont
    base = TTFont(io.BytesIO(base_bytes), lazy=False)
    ar = TTFont(arabic_path, lazy=False)
    if "glyf" not in ar:
        return None
    if "glyf" not in base and ("CFF " in base or "CFF2" in base):
        _uf_cff_to_glyf(base)
    if "glyf" not in base:
        return None
    if "fvar" in base:
        # خط متغيّر (Caveat و Playpen Sans في NTR Isekai): جدول gvar مقاس على عدد حروفه، فإضافة حروف تجعله غير صالح
        # (fontTools: gvar 1034 حرفاً والخط 2201). نثبّته على الوزن الافتراضي أولاً فيصير خطاً عادياً
        try:
            from fontTools.varLib import instancer
            base = instancer.instantiateVariableFont(
                base, {a.axisTag: a.defaultValue for a in base["fvar"].axes}, updateFontNames=False)
        except Exception:  # noqa
            for t in ("fvar", "gvar", "HVAR", "VVAR", "MVAR", "avar", "STAT", "cvar"):
                if t in base:
                    del base[t]
    if "vmtx" in base:
        try:  # مقاييس عمودية تالفة (Playpen Sans في NTR Isekai: «not enough 'vmtx' table data»): النص أفقي فلا نحتاجها
            base["vmtx"].metrics
        except Exception:  # noqa
            for t in ("vmtx", "vhea"):
                if t in base:
                    del base[t]
    if base["head"].unitsPerEm != ar["head"].unitsPerEm:
        from fontTools.ttLib.scaleUpem import scale_upem
        scale_upem(ar, base["head"].unitsPerEm)
    bc = base.getBestCmap() or {}
    extra = set(extra_cps or ())
    # الحروف العربية نأخذها دائماً من الخط العربي حتى لو كان خط اللعبة «يحتويها»: بعض الخطوط تربط هذه المدى
    # بمربع فارغ أو بأشكال ناقصة (ظهرت مربعات في ﺠ و ﻤ في ANNO). وبقية الحروف فقط إن كانت ناقصة.
    want = {cp: g for cp, g in (ar.getBestCmap() or {}).items()
            if (any(a <= cp <= b for a, b in UF_AR_RANGES) and not (keep_existing and cp in bc))
            or (cp in extra and cp not in bc)}
    if remap is not None:
        acm = ar.getBestCmap() or {}
        want = {ph: acm[a] for ph, a in remap.items() if a in acm}
    if not want:
        return None
    order = list(base.getGlyphOrder())
    names = set(order)
    glyf, hmtx = base["glyf"], base["hmtx"]
    amap = {}

    def add(g):
        if g in amap:
            return amap[g]
        new = "ar." + g
        while new in names:
            new += "_"
        amap[g] = new
        names.add(new)
        gl = copy.deepcopy(ar["glyf"][g])
        gl.expand(ar["glyf"])
        # تعليمات التلميح (hinting) في الخط العربي تستدعي دوال وجداول خاصة به (fpgm / cvt) غير موجودة في خط
        # اللعبة، فيفشل رسم بعض الحروف ويظهر مربع (ﺠ ﻤ في ANNO): نحذفها من الحروف المنقولة
        gl.removeHinting()
        if gl.isComposite():
            for c in gl.components:
                c.glyphName = add(c.glyphName)
        order.append(new)
        glyf.glyphs[new] = gl
        hmtx.metrics[new] = ar["hmtx"].metrics[g]
        if "vmtx" in base:  # خط فيه مقاييس عمودية (Playpen Sans): كل حرف يحتاج سطراً فيها وإلا فشل الحفظ
            base["vmtx"].metrics[new] = (base["head"].unitsPerEm, 0)
        return new
    for cp, g in sorted(want.items()):
        n = add(g)
        for t in base["cmap"].tables:
            if t.isUnicode() and (t.format != 4 or cp <= 0xFFFF):
                t.cmap[cp] = n
    base.setGlyphOrder(order)
    glyf.glyphOrder = order
    if "post" in base and base["post"].formatType == 3.0:
        pass
    out = io.BytesIO()
    base.save(out)
    return out.getvalue()


def _uf_catalog_no_crc(data_dir, root, log=print):
    """Addressables يتحقق من CRC للحزم المحلية: نصفّره في الكتالوج (بنفس الطول) لتقبل اللعبة الحزم المعدّلة."""
    import base64
    n = 0
    for dp, _, fns in os.walk(data_dir):
        for fn in fns:
            if not (fn.startswith("catalog") and fn.endswith(".json")):
                continue
            p = os.path.join(dp, fn)
            src = _clean_original(root, os.path.relpath(p, root), p)
            try:
                txt = open(src, encoding="utf-8").read()
                m = re.search(r'"m_ExtraDataString"\s*:\s*"([A-Za-z0-9+/=]*)"', txt)
                if not m:
                    continue
                raw = base64.b64decode(m.group(1))
                pat = re.compile(re.escape('"m_Crc":'.encode("utf-16-le")) + rb"((?:[0-9]\x00)+)")

                def z(mm):
                    k = len(mm.group(1)) // 2
                    return mm.group(0)[:-len(mm.group(1))] + ("0" + " " * (k - 1)).encode("utf-16-le")
                new = pat.sub(z, raw)
                if new == raw and src == p:
                    continue
                _backup_once(root, p)
                txt = txt[:m.start(1)] + base64.b64encode(new).decode() + txt[m.end(1):]
                with open(p, "w", encoding="utf-8") as f:
                    f.write(txt)
                n += 1
            except Exception as e:  # noqa
                log("تعذر تعديل %s: %s" % (fn, e))
    return n


def _mac_resign(app, log=print):
    """بعد تعديل ملفات داخل تطبيق الماك ينكسر توقيعه فيرفض النظام تشغيله: نعيد توقيعه محلياً."""
    import subprocess
    if sys.platform != "darwin" or not os.path.isdir(app):
        return False
    try:
        r = subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], capture_output=True, text=True, timeout=600)
        subprocess.run(["xattr", "-cr", app], capture_output=True, timeout=120)
        if r.returncode != 0:
            log("تعذر إعادة توقيع التطبيق: %s" % (r.stderr or "").strip()[:300])
            return False
        log("أُعيد توقيع تطبيق اللعبة محلياً (لازم بعد تعديل ملفاته).")
        return True
    except Exception as ex:  # noqa
        log("تعذر إعادة توقيع التطبيق: %s" % ex)
        return False


def unity_assets_apply(root, mem, mode="reshape_reverse", wrap=0, log=print, progress=None):
    """يكتب الترجمات داخل ملفات اللعبة ويضيف الحروف العربية لخطوطها. يبدأ دائماً من الملفات الأصلية
    (النسخة الاحتياطية) فيمكن إعادة التطبيق بأمان. يعيد عدد النصوص المكتوبة."""
    import shutil
    idx = unity_assets_index(root)
    if not idx or not (idx.get("files") or idx.get("sqlite") or idx.get("il2cpp")):
        return 0
    u, data_dir = _uf_data_dir(root)
    src_lang = idx.get("src_lang") or "en"
    ulog_lines = ["%s  Game Arabizer %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION)]

    def ulog(m):
        ulog_lines.append(m)
    tr = {k: arabize(_uf_norm_ar(v), mode, wrap) for k, v in mem.items() if v and has_arabic(v)}
    extra_cps = {ord(c) for v in tr.values() for c in v if ord(c) > 0x7F}
    ar_font = None
    try:
        ar_font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
        if not _ensure_module("fontTools", "fonttools", log):
            ulog("fontTools غير متاح (فشل التثبيت) — لا دمج للخطوط، فقط خطوط احتياطية من النظام")
            ar_font = None
    except Exception as e:  # noqa
        ulog("تعذر تجهيز الخط العربي: %r" % e)
        log("تعذر تجهيز الخط العربي: %s" % e)
    _ensure_module("lz4", "lz4", lambda *_: None)
    font_cache = {}
    # MonoScripts لمعرفة نوع كل مكوّن (نص أم غيره) كما في الاستخراج
    scripts = {}
    try:  # من ذاكرة الفحص (الاستخراج قبل قليل): بدل فتح آلاف الحزم مرة ثانية
        with open(os.path.join(root, BACKUP_DIR, UF_SCAN_CACHE), encoding="utf-8") as f:
            sc_ = json.load(f)
        if sc_.get("v") == VERSION and sc_.get("files"):
            for ce in sc_["files"].values():
                for k0, k1, nm in ce.get("scripts") or []:
                    scripts[(k0, k1)] = nm
    except (OSError, ValueError, TypeError):
        scripts = {}
    if not scripts:
        for p, kind in _uf_candidates(data_dir):
            src = _clean_original(root, os.path.relpath(p, root), p)
            try:
                sfs, h = _uf_open(src, kind)
                for _, sf in sfs:
                    _uf_mono_scripts(sf, scripts)
                _uf_close(h)
            except Exception:  # noqa
                pass
    written, changed_files, fonts_done = 0, 0, 0
    items = list(idx["files"].items())
    for i, (rel, ent) in enumerate(items):
        if progress:
            progress(i, len(items))
        target = os.path.join(root, rel)
        if not os.path.isfile(target):
            continue
        src = _clean_original(root, rel, target)
        try:
            sfs, h = _uf_open(src, ent["kind"])
        except Exception as e:  # noqa
            log("تخطي %s: %s" % (rel, e))
            continue
        edits = {}
        for node, sf in sfs:
            want = set(ent["nodes"].get(node) or [])
            if not want:
                continue
            changed = {}
            for o in sf.objects:
                if o[0] not in want:
                    continue
                data = sf.obj_data(o)
                if o[3] == UF_CLASS_FONT:
                    nd = data
                    fp = uf_font_parse(data)
                    # موضع بيانات الخط من بنية الكائن نفسه؛ البحث عن توقيع الخط قد يقع على بايتات داخل خط CFF
                    fb = (fp["fd"], fp["len"]) if fp and fp["len"] else uf_font_blob(data)
                    nf = None
                    if ar_font and fb:
                        pos, L = fb
                        blob = data[pos + 4:pos + 4 + L]
                        key = hash(blob)
                        if key not in font_cache:
                            try:
                                font_cache[key] = font_add_arabic(blob, ar_font, extra_cps)
                                if not font_cache[key]:
                                    ulog("دمج الخط تخطّى %s (خط CFF أو بلا حروف ناقصة)" % (fp or {}).get("name"))
                            except Exception as e:  # noqa
                                ulog("تعذر دمج الخط العربي في %s: %r" % ((fp or {}).get("name"), e))
                                font_cache[key] = None
                        nf = font_cache[key]
                        if not nf and blob[:4] == b"OTTO" and src_lang not in ("zh", "ja", "ko") and _uf_latin_base():
                            # خط CFF (مثل Source Han Sans) لا ندمج فيه: نستبدله بخط كامل (لاتيني من النظام + العربي)؛
                            # الحروف الصينية/اليابانية إن ظهرت تأتي من خطوط النظام الاحتياطية (Arial Unicode MS)
                            nf = _uf_dataless_font(font_cache, ar_font, extra_cps, ulog)
                            if nf:
                                ulog("خط %s (CFF): استُبدل بخط لاتيني + عربي" % (fp or {}).get("name"))
                        if nf:
                            nd = data[:pos] + _st.pack("<i", len(nf)) + nf + \
                                b"\x00" * ((-(pos + 4 + len(nf))) & 3) + data[pos + 4 + L + ((-(pos + 4 + L)) & 3):]
                    elif ar_font and fp and fp["len"] == 0 and _uf_latin_base():
                        # خط بلا بيانات (يرسم من خطوط النظام): نعطيه خطاً كاملاً = لاتيني من النظام + العربي
                        nf = _uf_dataless_font(font_cache, ar_font, extra_cps, ulog)
                        if nf:
                            pos = fp["fd"]
                            nd = data[:pos] + _st.pack("<i", len(nf)) + nf + \
                                b"\x00" * ((-(pos + 4 + len(nf))) & 3) + data[pos + 4:]
                    # وفي كل الأحوال: خطوط نظام عربية كاملة في قائمة الاحتياط (يعمل حتى بلا fontTools)
                    fp2 = uf_font_parse(nd)
                    if fp2:
                        r = uf_font_add_names(nd, fp2, UF_OS_ARABIC.get(u.get("platform") or "", ["Arial"]))
                        if r:
                            nd = r
                    else:
                        ulog("تعذر قراءة بنية الخط %s" % (fp or {}).get("name"))
                    if nd != data:
                        changed[o[0]] = nd
                        fonts_done += 1
                        ulog("خط %s: %s%s" % ((fp or {}).get("name"), "دُمجت الحروف العربية" if nf else "بلا دمج",
                                              "، أضيفت خطوط احتياطية" if fp2 else ""))
                    continue
                found = _uf_object_texts(sf, o, data, scripts, src_lang)
                if o[3] == UF_CLASS_TEXTASSET:
                    hits = sum(1 for _, _, s in found if s in tr)
                    if not hits:
                        continue
                    _, p = _uf_str(data, 0)
                    n = _st.unpack("<i", data[p:p + 4])[0]
                    raw = data[p + 4:p + 4 + n].decode("utf-8")
                    bom = "\ufeff" if raw.startswith("\ufeff") else ""
                    nb = bom + _uf_ta_rebuild(raw[len(bom):], found[0][1], tr)
                    written += hits
                    changed[o[0]] = uf_replace_strings(data, [(p, n, nb)])
                    continue
                repl = [(pp, L, tr[s]) for pp, L, s in found if s in tr]
                if repl:
                    written += len(repl)
                    changed[o[0]] = uf_replace_strings(data, repl)
            if changed:
                edits[node] = sf.edits(changed)
        if not edits:
            _uf_close(h)
            if src != target and os.path.isfile(src):
                shutil.copy2(src, target)  # لم يعد فيه ما يُترجم: نعيده لأصله
            continue
        _backup_once(root, target)
        try:
            if ent["kind"] == "bundle":
                tmp = h.write(target, edits)
                _uf_close(h)
            else:
                _uf_close(h)
                tmp = target + ".arabizer_tmp"
                shutil.copyfile(src, tmp)
                patches, tail = list(edits.values())[0]
                with open(tmp, "r+b") as f:
                    for off, b in patches:
                        f.seek(off)
                        f.write(b)
                    f.seek(0, 2)
                    f.write(tail)
            os.replace(tmp, target)
            changed_files += 1
        except Exception as e:  # noqa
            _uf_close(h)
            log("تعذر كتابة %s: %s" % (rel, e))
            ulog("تعذر كتابة %s: %r" % (rel, e))
    for rel, cols in (idx.get("sqlite") or {}).items():
        target = os.path.join(root, rel)
        if not os.path.isfile(target):
            continue
        src = _clean_original(root, rel, target)
        _backup_once(root, target)
        if src == target:
            src = _clean_original(root, rel, target)
        try:
            k = _uf_sqlite_apply(src, target, cols, tr)
            written += k
            changed_files += 1 if k else 0
        except Exception as e:  # noqa
            log("تعذر كتابة %s: %s" % (rel, e))
    rel = idx.get("il2cpp")
    if rel and os.path.isfile(os.path.join(root, rel)):
        target = os.path.join(root, rel)
        src = _clean_original(root, rel, target)
        try:
            with open(src, "rb") as f:
                nd, k = il2cpp_literals_write(f.read(), tr)
            _backup_once(root, target)
            tmp = target + ".arabizer_tmp"
            with open(tmp, "wb") as f:
                f.write(nd)
            os.replace(tmp, target)
            written += k
            changed_files += 1 if k else 0
            ulog("IL2CPP: كُتب %d نص داخل global-metadata.dat" % k)
        except Exception as e:  # noqa
            log("تعذر كتابة نصوص كود اللعبة: %s" % e)
            ulog("IL2CPP: %r" % e)
    if changed_files and any(ent["kind"] == "bundle" for ent in idx["files"].values()):
        _uf_catalog_no_crc(data_dir, root, log)
    if u.get("platform") == "mac" and changed_files:
        _mac_resign(os.path.join(root, u["exe"]), log)
    log("Unity: كُتب %d نص عربي داخل %d ملف، وعُدّل %d خط" % (written, changed_files, fonts_done))
    ulog("النتيجة: %d نص، %d ملف، %d خط" % (written, changed_files, fonts_done))
    try:
        with open(os.path.join(root, BACKUP_DIR, "unity_assets_apply.log"), "w", encoding="utf-8") as f:
            f.write("\n".join(ulog_lines) + "\n")
    except OSError:
        pass
    return written


# ---- قواعد بيانات SQLite داخل StreamingAssets (بعض الألعاب تحفظ الحوارات والجداول فيها) ----
UF_SQL_SKIP = re.compile(r"^(_?save|_auto|autosave|empty|savedata|preload|cache|user|player)", re.I)
UF_SQL_EN_COL = re.compile(r"(^|_)(en|eng|english|en_?us)$|^text_?en|^en_?text", re.I)
UF_SQL_LANG_COL = re.compile(r"(^|_)(cn|zh|chs|cht|tw|jp|ja|kr|ko|ru|de|fr|es|pt|it|tr|th|vi|ar)(_\w+)?$", re.I)
UF_SQL_TEXT_COL = re.compile(r"(text|desc|content|name|title|dialog|msg|message|tips?|label|info|story|talk|line|"
                             r"caption|hint|subtitle|quest|word)", re.I)


def _uf_sqlite_files(data_dir):
    out = []
    for dp, dns, fns in os.walk(data_dir):
        dns[:] = [d for d in dns if d not in ("CRIVideo_PC", "CRISound", BACKUP_DIR, "il2cpp_data", "Managed")]
        for fn in fns:
            if UF_SQL_SKIP.match(fn):
                continue
            p = os.path.join(dp, fn)
            try:
                if os.path.getsize(p) < 4096:
                    continue
                with open(p, "rb") as f:
                    if f.read(16) != b"SQLite format 3\x00":
                        continue
            except OSError:
                continue
            out.append(p)
    return out


def _uf_sqlite_scan(path, src_lang="en"):
    """يعيد ({جدول: [أعمدة]}, [نصوص]) للأعمدة التي فيها نصوص قابلة للترجمة."""
    import sqlite3
    con = sqlite3.connect("file:%s?mode=ro&immutable=1" % path.replace("?", "%3f"), uri=True)
    try:
        cols_out, texts = {}, []
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        for t in tables:
            try:
                cols = [(r[1], (r[2] or "").upper()) for r in con.execute('PRAGMA table_info("%s")' % t.replace('"', '""'))]
            except Exception:  # noqa
                continue
            names = [c for c, _ in cols]
            has_langs = any(UF_SQL_LANG_COL.search(c) for c in names)
            for c, typ in cols:
                if typ and not any(k in typ for k in ("TEXT", "CHAR", "CLOB", "VARCHAR")):
                    continue
                en_col = bool(UF_SQL_EN_COL.search(c))
                if has_langs and not en_col:
                    continue  # أعمدة لغات أخرى (صيني/ياباني...) نتركها
                if not en_col and not UF_SQL_TEXT_COL.search(c):
                    continue
                try:
                    vals = [r[0] for r in con.execute('SELECT "%s" FROM "%s"' % (c.replace('"', '""'), t.replace('"', '""')))
                            if isinstance(r[0], str)]
                except Exception:  # noqa
                    continue
                good = [v for v in vals if _uf_text_ok(v, src_lang)]
                if not good or (not en_col and len(good) < max(1, len(vals) // 5)):
                    continue
                cols_out.setdefault(t, []).append(c)
                texts += good
        return cols_out, texts
    finally:
        con.close()


def _uf_sqlite_apply(src, target, cols, tr):
    import sqlite3
    import shutil
    tmp = target + ".arabizer_tmp"
    shutil.copyfile(src, tmp)
    con = sqlite3.connect(tmp)
    n = 0
    try:
        for t, cs in cols.items():
            qt = '"%s"' % t.replace('"', '""')
            for c in cs:
                qc = '"%s"' % c.replace('"', '""')
                try:
                    rows = list(con.execute("SELECT rowid, %s FROM %s" % (qc, qt)))
                except Exception:  # noqa
                    continue  # جدول WITHOUT ROWID
                for rid, v in rows:
                    if isinstance(v, str) and v in tr:
                        con.execute("UPDATE %s SET %s=? WHERE rowid=?" % (qt, qc), (tr[v], rid))
                        n += 1
        con.commit()
    finally:
        con.close()
    os.replace(tmp, target)
    return n

