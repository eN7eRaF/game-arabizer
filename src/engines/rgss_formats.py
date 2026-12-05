# @arabizer-part indent=0
# =====================================================================
# Ruby Marshal 4.8 (قراءة وكتابة) — ملفات بيانات RPG Maker XP / VX / VX Ace
# =====================================================================
class RObj:
    """كائن Ruby عام: اسم الصنف + المتغيرات (@name...)."""
    __slots__ = ("cls", "ivars")

    def __init__(self, cls, ivars=None):
        self.cls, self.ivars = cls, ivars if ivars is not None else {}


class RStr:
    """نص Ruby: بايتات + متغيراته (الترميز E/encoding)."""
    __slots__ = ("data", "ivars")

    def __init__(self, data, ivars=None):
        self.data, self.ivars = data, ivars

    def text(self):
        return self.data.decode("utf-8", "replace")


class RSym(str):
    pass


class RUser:
    """كائن بـ _dump (Table / Color / Tone): بايتات خام."""
    __slots__ = ("cls", "data", "ivars")

    def __init__(self, cls, data, ivars=None):
        self.cls, self.data, self.ivars = cls, data, ivars


class RHash:
    __slots__ = ("items", "default", "ivars")

    def __init__(self, items=None, default=None):
        self.items, self.default, self.ivars = items if items is not None else [], default, None


class RFloat:
    __slots__ = ("raw",)

    def __init__(self, raw):
        self.raw = raw


class RBig:
    __slots__ = ("sign", "data")

    def __init__(self, sign, data):
        self.sign, self.data = sign, data


class RArr(list):
    __slots__ = ("ivars",)

    def __init__(self, *a):
        super().__init__(*a)
        self.ivars = None


class ROther:
    """أنواع نادرة تُحفظ كما هي (صنف/وحدة/تعبير نمطي/بنية/امتداد)."""
    __slots__ = ("tag", "payload", "ivars")

    def __init__(self, tag, payload, ivars=None):
        self.tag, self.payload, self.ivars = tag, payload, ivars


class MarshalReader:
    def __init__(self, data):
        self.d, self.i = data, 0
        self.syms, self.objs = [], []

    def byte(self):
        b = self.d[self.i]
        self.i += 1
        return b

    def bytes_(self, n):
        b = self.d[self.i:self.i + n]
        if len(b) != n:
            raise ValueError("ملف Marshal مقطوع")
        self.i += n
        return b

    def long(self):
        c = self.byte()
        if c >= 128:
            c -= 256
        if c == 0:
            return 0
        if 5 <= c < 128:
            return c - 5
        if -129 < c < -4:
            return c + 5
        if c > 0:
            x = 0
            for k in range(c):
                x |= self.byte() << (8 * k)
            return x
        n = -c
        x = -1
        for k in range(n):
            x &= ~(0xFF << (8 * k))
            x |= self.byte() << (8 * k)
        return x

    def rawstr(self):
        return self.bytes_(self.long())

    def sym(self):
        t = chr(self.byte())
        if t == ":":
            s = RSym(self.rawstr().decode("utf-8", "replace"))
            self.syms.append(s)
            return s
        if t == ";":
            return self.syms[self.long()]
        if t == "I":  # رمز بترميز
            s = self.sym()
            for _ in range(self.long()):
                self.sym()
                self.read()
            return s
        raise ValueError("رمز غير متوقع %r" % t)

    def _reg(self, o):
        self.objs.append(o)
        return o

    def ivars_(self, n):
        out = []
        for _ in range(n):
            k = self.sym()
            out.append((k, self.read()))
        return out

    def load(self):
        if self.bytes_(2) != b"\x04\x08":
            raise ValueError("ليس ملف Ruby Marshal 4.8")
        return self.read()

    def read(self):
        t = chr(self.byte())
        if t == "0":
            return None
        if t == "T":
            return True
        if t == "F":
            return False
        if t == "i":
            return self.long()
        if t in ":;":
            self.i -= 1
            return self.sym()
        if t == "@":
            return self.objs[self.long()]
        if t == "I":
            if self.d[self.i:self.i + 1] in (b":", b";"):
                self.i -= 1
                return self.sym()
            idx = len(self.objs)
            o = self.read()
            iv = self.ivars_(self.long())
            try:
                o.ivars = iv
            except AttributeError:
                self.objs[idx] = ROther("I", (o, iv))
            return o
        if t == '"':
            return self._reg(RStr(self.rawstr()))
        if t == "[":
            a = self._reg(RArr())
            for _ in range(self.long()):
                a.append(self.read())
            return a
        if t in "{}":
            h = self._reg(RHash())
            for _ in range(self.long()):
                k = self.read()
                h.items.append((k, self.read()))
            if t == "}":
                h.default = self.read()
            return h
        if t == "o":
            o = self._reg(RObj(None))
            o.cls = self.sym()
            o.ivars = dict(self.ivars_(self.long()))
            return o
        if t == "u":
            cls = self.sym()
            return self._reg(RUser(cls, self.rawstr()))
        if t == "f":
            return self._reg(RFloat(self.rawstr()))
        if t == "l":
            sign = chr(self.byte())
            n = self.long()
            return self._reg(RBig(sign, self.bytes_(n * 2)))
        if t in "cm":
            return self._reg(ROther(t, self.rawstr()))
        if t == "/":
            o = self._reg(ROther("/", None))
            o.payload = (self.rawstr(), self.byte())
            return o
        if t == "S":
            o = self._reg(ROther("S", None))
            cls = self.sym()
            o.payload = (cls, self.ivars_(self.long()))
            return o
        if t == "e":
            mod = self.sym()
            return ROther("e", (mod, self.read()))
        if t == "C":
            cls = self.sym()
            return ROther("C", (cls, self.read()))
        if t == "U":
            o = self._reg(ROther("U", None))
            cls = self.sym()
            o.payload = (cls, self.read())
            return o
        if t == "d":
            raise ValueError("نوع Marshal غير مدعوم: d")
        raise ValueError("نوع Marshal غير معروف %r عند %d" % (t, self.i - 1))


class MarshalWriter:
    def __init__(self):
        self.out = bytearray(b"\x04\x08")
        self.syms, self.objs = {}, {}

    def long(self, x):
        o = self.out
        if x == 0:
            o.append(0)
        elif 0 < x < 123:
            o.append(x + 5)
        elif -124 < x < 0:
            o.append((x - 5) & 0xFF)
        else:
            buf = []
            for _ in range(4):
                buf.append(x & 0xFF)
                x >>= 8
                if x == 0 or x == -1:
                    break
            n = len(buf)
            o.append(n if x == 0 else (256 - n))
            o.extend(buf)

    def rawstr(self, b):
        self.long(len(b))
        self.out.extend(b)

    def sym(self, s):
        if s in self.syms:
            self.out.append(ord(";"))
            self.long(self.syms[s])
            return
        self.syms[s] = len(self.syms)
        b = s.encode("utf-8")
        if any(c > 127 for c in b):  # رمز بترميز UTF-8
            self.out.append(ord("I"))
            self.out.append(ord(":"))
            self.rawstr(b)
            self.long(1)
            self.sym(RSym("E"))
            self.write(True)
            return
        self.out.append(ord(":"))
        self.rawstr(b)

    def _link(self, o):
        k = id(o)
        if k in self.objs:
            self.out.append(ord("@"))
            self.long(self.objs[k][0])
            return True
        self.objs[k] = (len(self.objs), o)  # نحتفظ بالكائن حتى لا يُعاد استخدام id
        return False

    def _ivars(self, iv):
        self.long(len(iv))
        for k, v in iv:
            self.sym(k)
            self.write(v)

    def dump(self, obj):
        self.write(obj)
        return bytes(self.out)

    def write(self, v):
        o = self.out
        if v is None:
            o.append(ord("0"))
        elif v is True:
            o.append(ord("T"))
        elif v is False:
            o.append(ord("F"))
        elif isinstance(v, RSym):
            self.sym(v)
        elif isinstance(v, int):
            if -(1 << 31) <= v < (1 << 31):
                o.append(ord("i"))
                self.long(v)
            else:  # عدد كبير
                if self._link(v):
                    return
                o.append(ord("l"))
                o.append(ord("+" if v >= 0 else "-"))
                a = abs(v)
                b = a.to_bytes((a.bit_length() + 7) // 8 or 1, "little")
                if len(b) % 2:
                    b += b"\x00"
                self.long(len(b) // 2)
                o.extend(b)
        elif isinstance(v, RStr):
            if self._link(v):
                return
            if v.ivars:
                o.append(ord("I"))
            o.append(ord('"'))
            self.rawstr(v.data)
            if v.ivars:
                self._ivars(v.ivars)
        elif isinstance(v, RArr):
            if self._link(v):
                return
            if getattr(v, "ivars", None):
                o.append(ord("I"))
            o.append(ord("["))
            self.long(len(v))
            for x in v:
                self.write(x)
            if getattr(v, "ivars", None):
                self._ivars(v.ivars)
        elif isinstance(v, RHash):
            if self._link(v):
                return
            if v.ivars:
                o.append(ord("I"))
            o.append(ord("}" if v.default is not None else "{"))
            self.long(len(v.items))
            for k, x in v.items:
                self.write(k)
                self.write(x)
            if v.default is not None:
                self.write(v.default)
            if v.ivars:
                self._ivars(v.ivars)
        elif isinstance(v, RObj):
            if self._link(v):
                return
            o.append(ord("o"))
            self.sym(v.cls)
            self._ivars(list(v.ivars.items()))
        elif isinstance(v, RUser):
            if self._link(v):
                return
            if v.ivars:
                o.append(ord("I"))
            o.append(ord("u"))
            self.sym(v.cls)
            self.rawstr(v.data)
            if v.ivars:
                self._ivars(v.ivars)
        elif isinstance(v, RFloat):
            if self._link(v):
                return
            o.append(ord("f"))
            self.rawstr(v.raw)
        elif isinstance(v, RBig):
            if self._link(v):
                return
            o.append(ord("l"))
            o.append(ord(v.sign))
            self.long(len(v.data) // 2)
            o.extend(v.data)
        elif isinstance(v, ROther):
            t, p = v.tag, v.payload
            if t == "I":
                inner, iv = p
                o.append(ord("I"))
                self.write(inner)
                self._ivars(iv)
            elif t in "cm":
                if self._link(v):
                    return
                o.append(ord(t))
                self.rawstr(p)
            elif t == "/":
                if self._link(v):
                    return
                if v.ivars:
                    o.append(ord("I"))
                o.append(ord("/"))
                self.rawstr(p[0])
                o.append(p[1])
                if v.ivars:
                    self._ivars(v.ivars)
            elif t == "S":
                if self._link(v):
                    return
                o.append(ord("S"))
                self.sym(p[0])
                self._ivars(p[1])
            elif t in "eC":
                o.append(ord(t))
                self.sym(p[0])
                self.write(p[1])
            elif t == "U":
                if self._link(v):
                    return
                o.append(ord("U"))
                self.sym(p[0])
                self.write(p[1])
        else:
            raise TypeError("لا يمكن كتابة %r" % type(v))


def marshal_load(data):
    return MarshalReader(data).load()


def marshal_dump(obj):
    return MarshalWriter().dump(obj)


# ---------- أرشيفات RGSS المشفّرة (‎.rgssad / ‎.rgss2a / ‎.rgss3a) ----------
RGSS_ARCHIVES = ("Game.rgss3a", "Game.rgss2a", "Game.rgssad")


def _rgss_adv(k):
    return (k * 7 + 3) & 0xFFFFFFFF


def _rgss_xor_data(data, key):
    import struct
    n4 = len(data) // 4
    out = bytearray(len(data))
    ks = []
    k = key
    for _ in range(n4 + 1):
        ks.append(k)
        k = _rgss_adv(k)
    if n4:
        words = struct.unpack("<%dI" % n4, data[:n4 * 4])
        out[:n4 * 4] = struct.pack("<%dI" % n4, *[w ^ ks[i] for i, w in enumerate(words)])
    rest = data[n4 * 4:]
    if rest:
        kb = ks[n4].to_bytes(4, "little")
        out[n4 * 4:] = bytes(b ^ kb[i] for i, b in enumerate(rest))
    return bytes(out)


def rgss_list(path):
    """يعيد قائمة (الاسم، الإزاحة، الحجم، مفتاح البيانات) لملفات الأرشيف."""
    import struct
    with open(path, "rb") as fh:
        head = fh.read(8)
        if head[:7] != b"RGSSAD\x00":
            raise ValueError("ليس أرشيف RGSS")
        ver = head[7]
        out = []
        if ver == 3:
            key = (struct.unpack("<I", fh.read(4))[0] * 9 + 3) & 0xFFFFFFFF
            while True:
                raw = fh.read(16)
                if len(raw) < 16:
                    break
                off, size, fkey, nlen = [x ^ key for x in struct.unpack("<4I", raw)]
                if off == 0:
                    break
                kb = key.to_bytes(4, "little")
                name = bytes(b ^ kb[i % 4] for i, b in enumerate(fh.read(nlen)))
                out.append((name.decode("utf-8", "replace").replace("\\", "/"), off, size, fkey))
        elif ver == 1:
            key = 0xDEADCAFE
            while True:
                raw = fh.read(4)
                if len(raw) < 4:
                    break
                nlen = struct.unpack("<I", raw)[0] ^ key
                key = _rgss_adv(key)
                nb = bytearray()
                for b in fh.read(nlen):
                    nb.append(b ^ (key & 0xFF))
                    key = _rgss_adv(key)
                size = struct.unpack("<I", fh.read(4))[0] ^ key
                key = _rgss_adv(key)
                off = fh.tell()
                out.append((bytes(nb).decode("utf-8", "replace").replace("\\", "/"), off, size, key))
                fh.seek(size, 1)
        else:
            raise ValueError("إصدار أرشيف RGSS غير مدعوم: %d" % ver)
    return out


def rgss_extract(path, dest, only_missing=True, log=print):
    """يفك أرشيف RGSS إلى مجلد اللعبة. يعيد قائمة المسارات النسبية التي كُتبت."""
    written = []
    entries = rgss_list(path)
    with open(path, "rb") as fh:
        for name, off, size, k in entries:
            rel = os.path.normpath(name)
            if rel.startswith("..") or os.path.isabs(rel):
                continue
            dst = os.path.join(dest, rel)
            if only_missing and os.path.exists(dst):
                continue
            fh.seek(off)
            data = _rgss_xor_data(fh.read(size), k)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as o:
                o.write(data)
            written.append(rel)
    log("فُك أرشيف %s (%d ملف)" % (os.path.basename(path), len(written)))
    return written


def rgss_pack_v3(files, path, key_seed=0):
    """ينشئ أرشيف ‎.rgss3a‎ (للاختبارات). files: [(الاسم، البايتات)]."""
    import struct
    key = (key_seed * 9 + 3) & 0xFFFFFFFF
    head = b"RGSSAD\x00\x03" + struct.pack("<I", key_seed)
    tsize = sum(16 + len(n.encode("utf-8")) for n, _ in files) + 16
    off = len(head) + tsize
    table, blobs = bytearray(), bytearray()
    kb = key.to_bytes(4, "little")
    for i, (n, data) in enumerate(files):
        nb = n.replace("/", "\\").encode("utf-8")
        fkey = (0x1234567 + i) & 0xFFFFFFFF
        table += struct.pack("<4I", off ^ key, len(data) ^ key, fkey ^ key, len(nb) ^ key)
        table += bytes(b ^ kb[j % 4] for j, b in enumerate(nb))
        blobs += _rgss_xor_data(data, fkey)
        off += len(data)
    table += struct.pack("<4I", 0 ^ key, 0, 0, 0)
    with open(path, "wb") as o:
        o.write(head + table + blobs)


# ---------- نصوص RPG Maker XP / VX / VX Ace ----------
RGSS_FILES = re.compile(r"^(Actors|Armors|Classes|CommonEvents|Enemies|Items|Map\d{3}|Skills|States|System|Troops|Weapons)"
                        r"\.(rxdata|rvdata|rvdata2)$", re.I)
RGSS_KEYS = {"@name", "@nickname", "@description", "@message1", "@message2", "@message3", "@message4",
             "@display_name", "@game_title", "@currency_unit"}
RGSS_NAME_OK = {"RPG::Actor", "RPG::Class", "RPG::Skill", "RPG::Item", "RPG::Weapon", "RPG::Armor", "RPG::Enemy",
                "RPG::State", "RPG::BaseItem", "RPG::UsableItem", "RPG::EquipItem"}
RGSS_LISTS = {"@elements", "@skill_types", "@weapon_types", "@armor_types"}


class _RgssMsg:
    """أسطر رسالة واحدة (أوامر 401 أو 405 المتتالية): تُترجم معاً جملةً كاملة ثم تُوزَّع على الأسطر."""
    __slots__ = ("lst", "cmds", "strs")

    def __init__(self, lst, cmds):
        self.lst, self.cmds = lst, cmds
        self.strs = [c.ivars["@parameters"][0] for c in cmds]

    def text(self):
        lines = [x.text() for x in self.strs]
        out = lines[0]
        for ln in lines[1:]:
            prev = out.rstrip()
            if not prev or not ln.strip() or prev.endswith(":") or re.match(r"^\s*(\\[A-Za-z]|[\"'\-«*(])", ln):
                out += "\n" + ln
            else:
                out += " " + ln.strip()
        return out

    def apply(self, v):
        lines = v.split("\n")
        n = len(self.cmds)
        if len(lines) > n:  # الأسطر الزائدة تُكمَل في آخر أمر (المحرك يفتح صفحة جديدة تلقائياً)
            lines = lines[:n - 1] + ["\n".join(lines[n - 1:])]
        for k, c in enumerate(self.cmds[:len(lines)]):
            self.strs[k].data = lines[k].encode("utf-8")
        extra = {id(c) for c in self.cmds[len(lines):]}
        if extra:
            self.lst[:] = [x for x in self.lst if id(x) not in extra]


def _is_msg_cmd(x, code):
    return isinstance(x, RObj) and str(x.cls) == "RPG::EventCommand" and x.ivars.get("@code") == code and \
        isinstance(x.ivars.get("@parameters"), list) and x.ivars["@parameters"] and \
        isinstance(x.ivars["@parameters"][0], RStr)


class RgssHandler(Handler):
    name = "RPG Maker XP/VX/VX Ace"

    def _strs(self, node, ctx=None, seen=None):
        """يمر على كائنات البيانات ويعيد (كائن RStr) لكل نص قابل للترجمة بترتيب ثابت."""
        if seen is None:
            seen = set()
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, RObj):
            cls = str(node.cls)
            iv = node.ivars
            if cls == "RPG::EventCommand":
                code, prm = iv.get("@code"), iv.get("@parameters")
                if not isinstance(prm, list):
                    return
                if code in (401, 405) and prm and isinstance(prm[0], RStr):
                    yield prm[0]
                elif code in (320, 324, 325, 402) and len(prm) > 1 and isinstance(prm[1], RStr):
                    yield prm[1]
                elif code == 102 and prm and isinstance(prm[0], list):
                    for ch in prm[0]:
                        if isinstance(ch, RStr):
                            yield ch
                return
            terms = cls.startswith("RPG::System::") or ctx == "terms"
            for k, v in iv.items():
                if isinstance(v, RStr):
                    if (terms and not cls.startswith("RPG::AudioFile")) or \
                            (k in RGSS_KEYS and (k != "@name" or cls in RGSS_NAME_OK)):
                        yield v
                elif isinstance(v, list) and (k in RGSS_LISTS or terms):
                    for x in v:
                        if isinstance(x, RStr):
                            yield x
                        else:
                            yield from self._strs(x, "terms" if terms else None, seen)
                else:
                    yield from self._strs(v, "terms" if (k in ("@terms", "@words") or terms) else None, seen)
        elif isinstance(node, list):
            i, n = 0, len(node)
            while i < n:
                x = node[i]
                code = x.ivars.get("@code") if isinstance(x, RObj) else None
                if code in (401, 405) and _is_msg_cmd(x, code):
                    j = i
                    while j < n and _is_msg_cmd(node[j], code):
                        j += 1
                    yield _RgssMsg(node, node[i:j])
                    i = j
                    continue
                if not isinstance(x, RStr):
                    yield from self._strs(x, ctx, seen)
                i += 1
        elif isinstance(node, RHash):
            for _k, x in node.items:
                yield from self._strs(x, ctx, seen)

    def _load(self, path):
        with open(path, "rb") as fh:
            return marshal_load(fh.read())

    def _items(self, data, assets=frozenset()):
        done = set()
        for s in self._strs(data):
            key = id(s.cmds[0]) if isinstance(s, _RgssMsg) else id(s)
            if key in done:
                continue
            done.add(key)
            t = s.text()
            # نص يطابق اسم ملف صورة/صوت في اللعبة (بعض السكربتات تبني اسم الملف من اسم الشخصية): لا نترجمه
            if t.strip() and looks_translatable(t) and not has_arabic(t) and t.strip().lower() not in assets:
                yield s, t

    def extract(self, path):
        return [("s%d" % i, t) for i, (_s, t) in enumerate(self._items(self._load(path), rgss_assets(path)))]

    def write(self, path, out_path, tr):
        data = self._load(path)
        for i, (s, _t) in enumerate(list(self._items(data, rgss_assets(path)))):
            v = tr.get("s%d" % i)
            if v is not None:
                if isinstance(s, _RgssMsg):
                    s.apply(v)
                else:
                    s.data = v.encode("utf-8")
        tmp = out_path + ".arabizer_tmp"
        with open(tmp, "wb") as o:
            o.write(marshal_dump(data))
        os.replace(tmp, out_path)


_RGSS_ASSETS = {}


def rgss_assets(path):
    """أسماء ملفات الصور والأصوات في اللعبة (بلا امتداد، بحروف صغيرة)، من المجلدات ومن الأرشيف."""
    d = os.path.dirname(os.path.abspath(path))
    root = None
    for _ in range(4):
        if any(os.path.exists(os.path.join(d, n)) for n in ("Game.ini", "Graphics") + RGSS_ARCHIVES):
            root = d
            break
        d = os.path.dirname(d)
    if not root:
        return frozenset()
    if os.path.basename(root) == BACKUP_DIR:
        root = os.path.dirname(root)
    if root in _RGSS_ASSETS:
        return _RGSS_ASSETS[root]
    names = set()
    for sub in ("Graphics", "Audio", "Movies"):
        for dp, _dn, fn in os.walk(os.path.join(root, sub)):
            names.update(os.path.splitext(f)[0].lower() for f in fn)
    for base in (root, os.path.join(root, BACKUP_DIR)):
        for n in RGSS_ARCHIVES:
            a = os.path.join(base, n)
            if os.path.isfile(a):
                try:
                    names.update(os.path.splitext(os.path.basename(x))[0].lower() for x, *_ in rgss_list(a)
                                 if x.split("/")[0] in ("Graphics", "Audio", "Movies"))
                except Exception:  # noqa
                    pass
    _RGSS_ASSETS[root] = frozenset(names)
    return _RGSS_ASSETS[root]


RGSS_FONT_URL = "https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.zip"
RGSS_FONT_FILE = "DejaVuSans.ttf"
RGSS_FONT_FAMILY = "DejaVu Sans"


def _rgss_font(log=print):
    """خط فيه اللاتينية وأشكال الحروف العربية (DejaVu Sans): محركات RGSS لا تبدّل الخط حرفاً بحرف."""
    import zipfile
    import shutil
    # أجمل من DejaVu: خطوط الماك/ويندوز التي فيها العربية واللاتينية وأشكال الحروف المتصلة معاً
    for src, fam in ((os.path.join(CACHE_DIR, "fonts", "Tahoma.ttf"), "Tahoma"),
                     ("/System/Library/Fonts/Supplemental/Tahoma.ttf", "Tahoma"),
                     ("/Library/Fonts/Tahoma.ttf", "Tahoma"),
                     ("C:\\Windows\\Fonts\\tahoma.ttf", "Tahoma"),
                     ("/System/Library/Fonts/Supplemental/Arial.ttf", "Arial")):
        if os.path.isfile(src) and os.path.getsize(src) > 100000:
            try:
                dst = os.path.join(CACHE_DIR, "fonts", os.path.basename(src))
                if not os.path.isfile(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(src, dst)
                log("خط RPG Maker: %s" % fam)
                return dst, fam
            except OSError:
                pass
    dst = os.path.join(CACHE_DIR, "fonts", RGSS_FONT_FILE)
    if os.path.isfile(dst) and os.path.getsize(dst) > 100000:
        return dst, RGSS_FONT_FAMILY
    try:
        z = os.path.join(CACHE_DIR, "downloads", "dejavu.zip")
        download(RGSS_FONT_URL, z, timeout=30, curl_timeout=120)
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.endswith("/" + RGSS_FONT_FILE):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with open(dst, "wb") as o:
                        o.write(zf.read(n))
                    return dst, RGSS_FONT_FAMILY
    except Exception as e:  # noqa
        log("تعذر تحميل خط DejaVu: %s — سيُستخدم Noto Sans Arabic" % e)
    try:
        return _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log), "Noto Sans Arabic"
    except Exception:  # noqa
        return None, None


RGSS_FONT_SCRIPT = """# Arabizer: Arabic font for all game text (kept first even if the game sets its own font)
def arabizer_log(m)
  File.open(File.join(ENV["HOME"].to_s, ".game_arabizer", "logs", "rgss_arabizer.txt"), "a") { |f| f.puts(Time.now.to_s + " " + m.to_s) }
rescue Exception
end
arabizer_log("script loaded, RGSS " + (defined?(RGSS_VERSION) ? RGSS_VERSION.to_s : "?"))
begin
  $arabizer_font = %s
  class << Font
    alias_method :arabizer_set_default_name, :default_name=
    def default_name=(v)
      arabizer_set_default_name(([$arabizer_font] + Array(v)).uniq)
    end
  end
  class Font
    alias_method :arabizer_set_name, :name=
    def name=(v)
      arabizer_set_name(([$arabizer_font] + Array(v)).uniq)
    end
  end
  Font.default_name = Font.default_name
rescue Exception
end
# Arabizer: right-to-left alignment for Arabic lines (evaluated safely: older engines simply skip it)
begin
  eval(%%q{
    $arabizer_ar = Regexp.new("[\\u0600-\\u06FF\\uFB50-\\uFDFF\\uFE70-\\uFEFF]")
    # مجلد اللعبة: النسبي يعمل في Windows/Wine، والمطلق في mkxp-z على الماك
    $arabizer_dir = (File.exist?("Game.ini") || File.exist?("Game.exe")) ? "." : "@ARABIZER_ROOT@"
    arabizer_log("ui dir=" + $arabizer_dir + " pwd=" + Dir.pwd.to_s)
    $arabizer_ui = {}
    $arabizer_ui_seen = {}
    $arabizer_ui_mt = nil
    $arabizer_ui_chk = -999
    def arabizer_ui_reload
      f = File.join($arabizer_dir, "arabizer_ui.tsv")
      m = File.exist?(f) ? File.mtime(f) : nil
      return if m.nil? || m == $arabizer_ui_mt
      $arabizer_ui_mt = m
      h = {}
      File.open(f, "rb") do |io|
        io.each_line do |l|
          k, v = l.force_encoding("UTF-8").chomp.split("\t", 2)
          h[k] = v if k && v && !v.empty?
        end
      end
      $arabizer_ui = h
      arabizer_log("ui map loaded: #{h.size}")
    rescue Exception => e
      arabizer_log("ui reload failed: #{e.class}: #{e.message}")
    end
    # Arabizer: live UI translation - English text drawn by the game's own scripts (menus, options...)
    # is written to arabizer_ui_missing.txt; Game Arabizer translates it into arabizer_ui.tsv while you play
    def arabizer_ui_tr(s)
      fc = Graphics.frame_count
      if (fc - $arabizer_ui_chk).abs >= 90
        $arabizer_ui_chk = fc
        arabizer_ui_reload
      end
      t = $arabizer_ui[s]
      return t if t
      unless $arabizer_ui_seen[s]
        $arabizer_ui_seen[s] = true
        begin
          File.open(File.join($arabizer_dir, "arabizer_ui_missing.txt"), "ab") do |io|
            io.write(s.tr("\t\n", "  ") + "\n")
          end
        rescue Exception => e
          arabizer_log("ui missing write failed: #{e.class}: #{e.message}") if $arabizer_ui_seen.size < 3
        end
      end
      s
    end
    class Bitmap
      alias_method :arabizer_draw_text, :draw_text
      def draw_text(*a)
        i = a[0].is_a?(Rect) ? 2 : 5
        s = a[i - 1]
        if s.is_a?(String) && s.length > 1 && s =~ /[a-z]/ && s !~ $arabizer_ar
          begin
            t = arabizer_ui_tr(s)
            if t != s
              a[i - 1] = t
              s = t
            end
          rescue Exception
          end
        end
        if s.is_a?(String) && s.length > 1 && (a[i].nil? || a[i] == 0) && s =~ $arabizer_ar
          a[i] = 2
        end
        arabizer_draw_text(*a)
      end
    end
    class Window_Base
      def arabizer_rtl_x(text, x)
        line = text.to_s.split("\\n", 2)[0].to_s
        return x unless line =~ $arabizer_ar
        plain = line.gsub(/\\e[A-Z]+\\[[^\\]]*\\]|\\e[A-Z]+|\\e./i, "")
        # الرسائل تُرسم حرفاً حرفاً، فنقيس العرض بنفس الطريقة (مجموع عرض كل حرف)
        w = plain.each_char.inject(0) { |sum, c| sum + text_size(c).width }
        nx = contents_width - w - 4
        $arabizer_dbg = ($arabizer_dbg || 0) + 1
        if $arabizer_dbg < 40
          arabizer_log("line cw=#{contents_width} x=#{x} w=#{w} whole=#{text_size(plain).width} font=#{contents.font.name.inspect}/#{contents.font.size} nx=#{nx} text=#{plain.inspect}")
        end
        nx > x ? nx : x
      end
      if method_defined?(:process_new_line) && method_defined?(:draw_text_ex)
        alias_method :arabizer_process_new_line, :process_new_line
        def process_new_line(text, pos)
          arabizer_log("  line ended at x=#{pos[:x]}") if ($arabizer_dbg || 0) < 40
          arabizer_process_new_line(text, pos)
          pos[:x] = arabizer_rtl_x(text, pos[:x])
        end
        def draw_text_ex(x, y, text)
          reset_font_settings
          text = convert_escape_characters(text)
          pos = {:x => x, :y => y, :new_x => x, :height => calc_line_height(text)}
          pos[:x] = arabizer_rtl_x(text, x)
          process_character(text.slice!(0, 1), text, pos) until text.empty?
        end
      end
    end
    if defined?(Window_Message) && Window_Message.method_defined?(:new_page)
      class Window_Message
        alias_method :arabizer_new_page, :new_page
        def new_page(text, pos)
          arabizer_new_page(text, pos)
          pos[:x] = arabizer_rtl_x(text, pos[:x])
        end
      end
    end
    # F8: «هذه الجملة غلط» - the current message is saved for review in Game Arabizer
    def arabizer_flag_text
      t = nil
      t = $game_message.all_text if defined?($game_message) && $game_message && $game_message.respond_to?(:all_text)
      t = $game_temp.message_text if (t.nil? || t.empty?) && defined?($game_temp) && $game_temp.respond_to?(:message_text)
      t.to_s
    rescue Exception
      ""
    end
    if defined?(Window_Message)
      class Window_Message
        alias_method :arabizer_flag_update, :update
        def update
          arabizer_flag_update
          hit = (Input.trigger?(:F8) rescue false)
          hit ||= (defined?(Input::F8) && Input.trigger?(Input::F8)) rescue false
          return unless hit
          t = arabizer_flag_text
          return if t.empty?
          line = '{"hex": "' + t.dup.force_encoding("ASCII-8BIT").unpack("H*")[0] + '"}' + 10.chr
          File.open(File.join($arabizer_dir, "arabizer_flags.txt"), "ab") { |io| io.write(line) }
          (Sound.play_ok rescue nil) if defined?(Sound)
        rescue Exception => e
          arabizer_log("flag failed: #{e.class}: #{e.message}")
        end
      end
    end
    arabizer_log("RTL alignment ready; process_new_line=" + Window_Base.method_defined?(:process_new_line).to_s + " new_page=" + (defined?(Window_Message) && Window_Message.method_defined?(:new_page)).to_s)
  })
rescue Exception => e
  arabizer_log("RTL alignment failed: #{e.class}: #{e.message}")
end
"""


def install_rgss_font(info, log=print):
    """ينسخ الخط إلى Fonts/ اللعبة (VX/VX Ace) وإلى خطوط Wine، ويضيف سكربتاً يجعله الخط الافتراضي."""
    import shutil
    import zlib
    root = info["root"]
    font, fam = _rgss_font(log)
    if not font:
        return
    fdir = os.path.join(root, "Fonts")
    new_dir = not os.path.isdir(fdir)
    os.makedirs(fdir, exist_ok=True)
    dst = os.path.join(fdir, os.path.basename(font))
    if not os.path.exists(dst):
        shutil.copy2(font, dst)
        _record_installed(root, ["Fonts"] if new_dir else [os.path.relpath(dst, root)])
    wfonts = os.path.join(CACHE_DIR, "wineprefix", "drive_c", "windows", "Fonts")
    if os.path.isdir(wfonts) and not os.path.exists(os.path.join(wfonts, os.path.basename(font))):
        try:
            shutil.copy2(font, os.path.join(wfonts, os.path.basename(font)))  # XP لا يقرأ مجلد Fonts الخاص باللعبة
        except OSError:
            pass
    sp = info.get("scripts")
    if not sp or not os.path.isfile(sp):
        return
    try:
        data = marshal_load(open(sp, "rb").read())
        _backup_once(root, sp)
        # نحذف نسختنا السابقة ونضع الجديدة قبل سكربت Main مباشرة: بعد أي خط تضعه اللعبة لنفسها
        data[:] = [x for x in data if not (isinstance(x, list) and len(x) > 1 and isinstance(x[1], RStr)
                                            and x[1].data == b"Arabizer")]
        code = (RGSS_FONT_SCRIPT % ('"%s"' % fam)).replace(
            "@ARABIZER_ROOT@", root.replace("\\", "/").replace('"', '')).encode("utf-8")
        name = RStr(b"Arabizer")
        if sp.endswith(".rvdata2"):
            name.ivars = [(RSym("E"), True)]
        pos = None
        # نضعه قبل السكربت الذي يشغّل اللعبة (rgss_main / SceneManager.run)، فما بعده لا يُنفَّذ أبداً
        for key in (b"rgss_main", b"SceneManager.run", b"$scene.main"):
            for k in range(len(data) - 1, -1, -1):  # آخر سكربت يحتويه = Main عادةً
                x = data[k]
                try:
                    src = zlib.decompress(x[2].data)
                except Exception:
                    continue
                if key in src:
                    pos = k
                    break
            if pos is not None:
                break
        if pos is None:
            pos = len(data)
            for k, x in enumerate(data):
                if isinstance(x, list) and len(x) > 1 and isinstance(x[1], RStr) and b"main" in x[1].data.strip().lower():
                    pos = k
        log("سكربت الخط/الاتجاه في الموضع %d من %d" % (pos, len(data)))
        try:
            with open(os.path.join(CACHE_DIR, "logs", "rgss_install.txt"), "a", encoding="utf-8") as _f:
                _f.write("%s %s font=%s pos=%d/%d names=%r\n" % (time.strftime("%H:%M:%S"), sp, fam, pos, len(data),
                         [bytes(x[1].data[:20]).decode("utf-8", "replace") for x in data[max(0, pos - 3):pos + 2]
                          if isinstance(x, list) and len(x) > 1 and isinstance(x[1], RStr)]))
        except Exception:
            pass
        data.insert(pos, RArr([77700, name, RStr(zlib.compress(code))]))
        with open(sp + ".arabizer_tmp", "wb") as o:
            o.write(marshal_dump(data))
        os.replace(sp + ".arabizer_tmp", sp)
        log("أُضيف الخط العربي (%s) إلى سكربتات اللعبة" % fam)
    except Exception as e:  # noqa
        log("تعذر تعديل سكربتات اللعبة لإضافة الخط: %s" % e)


# ---------- Twine (SugarCube / Harlowe / Chapbook) و TyranoScript ----------
_INLINE_TAGS = {"b", "i", "em", "strong", "u", "s", "span", "small", "big", "sup", "sub", "mark", "font", "a", "q", "code"}
_TW_LINK_MACROS = {"link", "button", "linkreplace", "linkappend", "linkprepend", "choice", "click", "actions",
                   "link-goto", "link-reveal", "link-repeat", "link-reveal-goto", "link-undo", "link-rerun",
                   "link-show", "cycling-link", "seq-link", "dropdown"}
_TW_INLINE_MACROS = {"print", "=", "-", "upper", "lower", "capitalize"}
_TW_SKIP_PASSAGES = {"StoryInit", "PassageReady", "PassageDone", "StoryInterface", "StoryShare", "StoryData",
                     "StoryTitle", "StorySettings"}


class _Runs:
    """يجمع مقاطع النص: raw (يبقى كما هو) أو text (يُترجم) أو fn (رابط/وسم يُعاد بناؤه بالترجمة)."""
    def __init__(self):
        self.segs = []
        self.buf = []

    def ch(self, s):
        self.buf.append(s)

    def flush(self):
        if not self.buf:
            return
        run = "".join(self.buf)
        self.buf = []
        core = run.strip()
        if core and looks_translatable(core):
            lead = run[:len(run) - len(run.lstrip())]
            trail = run[len(run.rstrip()):]
            if lead:
                self.segs.append(("raw", lead))
            self.segs.append(("text", core))
            if trail:
                self.segs.append(("raw", trail))
        else:
            self.segs.append(("raw", run))

    def raw(self, s):
        self.flush()
        self.segs.append(("raw", s))

    def fn(self, label, build):
        """مقطع قابل للترجمة داخل بنية (رابط/وسيط ماكرو): build(النص) يعيد الشكل النهائي."""
        self.flush()
        if label.strip() and looks_translatable(label):
            self.segs.append(("fn", label, build))
        else:
            self.segs.append(("raw", build(label)))

    def done(self):
        self.flush()
        return self.segs


def _segs_items(segs):
    return [s[1] for s in segs if s[0] in ("text", "fn")]


def _segs_join(segs, tr):
    """tr: قائمة الترجمات بالترتيب (None = اترك الأصل)."""
    out, k = [], 0
    for s in segs:
        if s[0] == "raw":
            out.append(s[1])
        else:
            t = tr[k] if k < len(tr) else None
            k += 1
            if s[0] == "text":
                out.append(t if t is not None else s[1])
            else:
                out.append(s[2](t if t is not None else s[1]))
    return "".join(out)


def _first_literal(raw, r):
    """في ماكرو رابط: يجعل أول نص بين علامتي تنصيص قابلاً للترجمة."""
    m = re.search(r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'', raw)
    if not m:
        r.raw(raw)
        return
    q = '"' if m.group(1) is not None else "'"
    val = m.group(1) if m.group(1) is not None else m.group(2)
    pre, post = raw[:m.start()], raw[m.end():]
    r.raw(pre)
    r.fn(val, lambda t, q=q: q + t.replace(q, "\\" + q) + q)
    r.raw(post)


def _twine_link(inner, r):
    """[[نص|هدف]] و[[نص->هدف]] و[[هدف<-نص]] و[[هدف]]: يُترجم النص ويبقى الهدف."""
    link, setter = (inner.split("][", 1) + [None])[:2] if "][" in inner else (inner, None)
    tail = ("][" + setter if setter is not None else "") + "]]"
    if "|" in link:
        label, target = link.split("|", 1)
        r.fn(label, lambda t: "[[" + t + "|" + target + tail)
    elif "->" in link:
        label, target = link.rsplit("->", 1)
        r.fn(label, lambda t: "[[" + t + "->" + target + tail)
    elif "<-" in link:
        target, label = link.split("<-", 1)
        r.fn(label, lambda t: "[[" + target + "<-" + t + tail)
    else:
        r.fn(link, lambda t: "[[" + (link if t == link else t + "|" + link) + tail)


def _balanced(s, i, open_, close):
    depth, j, q = 0, i, None
    while j < len(s):
        c = s[j]
        if q:
            if c == "\\":
                j += 2
                continue
            if c == q:
                q = None
        elif c in "\"'":
            q = c
        elif c == open_:
            depth += 1
        elif c == close:
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return len(s)


def twine_segments(src):
    r = _Runs()
    i, n = 0, len(src)
    low = src.lower()
    while i < n:
        c = src[i]
        two = src[i:i + 2]
        if two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            r.raw(src[i:j]); i = j; continue
        if two == "/%":
            j = src.find("%/", i + 2)
            j = n if j < 0 else j + 2
            r.raw(src[i:j]); i = j; continue
        if src.startswith("<!--", i):
            j = src.find("-->", i + 4)
            j = n if j < 0 else j + 3
            r.raw(src[i:j]); i = j; continue
        if low.startswith("<<script", i) or low.startswith("<script", i) or low.startswith("<style", i):
            end = "<</script>>" if low.startswith("<<script", i) else ("</script>" if low.startswith("<script", i) else "</style>")
            j = low.find(end, i)
            j = n if j < 0 else j + len(end)
            r.raw(src[i:j]); i = j; continue
        if two == "<<":
            j = src.find(">>", i + 2)
            j = n if j < 0 else j + 2
            raw = src[i:j]
            name = re.match(r"<<\s*/?\s*([\w=\-]*)", raw).group(1).lower()
            if name in _TW_INLINE_MACROS:
                r.ch(raw)
            elif name in _TW_LINK_MACROS and not raw.startswith("<</"):
                inner_link = re.search(r"\[\[(.*?)\]\]", raw)
                if inner_link:
                    r.raw(raw[:inner_link.start()])
                    _twine_link(inner_link.group(1), r)
                    r.raw(raw[inner_link.end():])
                else:
                    _first_literal(raw, r)
            else:
                r.raw(raw)
            i = j
            continue
        if two == "[[":
            j = src.find("]]", i + 2)
            if j < 0:
                r.raw(src[i:]); break
            _twine_link(src[i + 2:j], r)
            i = j + 2
            continue
        m = re.match(r"\((?:[\w-]+):", src[i:i + 40]) if c == "(" else None
        if m:  # ماكرو Harlowe
            j = _balanced(src, i, "(", ")")
            raw = src[i:j]
            name = raw[1:raw.index(":")].lower()
            if name in _TW_LINK_MACROS:
                _first_literal(raw, r)
            elif name in ("print",):
                r.ch(raw); i = j; continue
            else:
                r.raw(raw)
            i = j
            continue
        if c == "<":
            m = re.match(r"</?([A-Za-z][\w-]*)[^<>]*>", src[i:i + 400])
            if m:
                if m.group(1).lower() in _INLINE_TAGS:
                    r.ch(m.group(0))
                else:
                    r.raw(m.group(0))
                i += len(m.group(0))
                continue
        if c in "[]" or c == "\n":
            r.raw(c); i += 1; continue
        m = re.match(r"\|[\w-]+>|<[\w-]+\||@@[#.\w-]*;|@@", src[i:i + 60]) if c in "|<@" else None
        if m:
            r.raw(m.group(0)); i += len(m.group(0)); continue
        r.ch(c)
        i += 1
    return r.done()


_TW2_RE = re.compile(r'(<tw-passagedata\b[^>]*>)(.*?)(</tw-passagedata>)', re.S)
_TW1_RE = re.compile(r'(<div\s+tiddler="[^"]*"[^>]*>)(.*?)(</div>)', re.S)
TWINE_RTL_CSS = ('<style id="arabizer-rtl">tw-story,tw-passage,tw-sidebar,#story,#passages,.passage,#ui-bar,'
                 '#ui-dialog-body,.macro-linkreplace{direction:rtl;text-align:right;}</style>')


def _attr(tag, name):
    m = re.search(r'\b%s="([^"]*)"' % name, tag)
    return html_unescape(m.group(1)) if m else ""


def html_unescape(s):
    import html
    return html.unescape(s)


