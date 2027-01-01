# @arabizer-part indent=0
# ---------------- أرشيفات WOLF RPG Editor 3.x ‎(.wolf بصيغة DXLib الإصدار 8)‎ ----------------
# البنية كما في مكتبة DXLib وأداة UberWolf ‎(MIT، Sinflower)‎: رأس 64 بايتاً واضح، ثم جداول الأسماء والملفات مضغوطة
# ‎(Huffman ثم LZ)‎، ولكل ملف مفتاح XOR من كلمة المحرك واسم الملف. الكلمات هنا ثابتة في المحرك نفسه لكل ألعابه.
# الألعاب التي وضع لها مطوّرها كلمة خاصة ‎(WOLF Pro)‎ لا نفتحها: لها «ترجمة الشاشة».
_WOLF3_WORDS = {
    0x12C: bytes.fromhex("0F53E13E8EB54191521655AE34C98F79592F596B95199B1B359A2FDEC97C1296C314B50F53E13E8E"),  # 3.00
    0x13A: bytes.fromhex("31F90136A3E38D3C7BC37D25AD6328191BF78E6CC4E5E27682EA4FED61DAE0445BB6463B06D5CEB67858D07C82"),  # 3.14
}


def _dxa8_key(word):
    """مفتاح 7 بايتات: CRC32 للحروف الزوجية ثم الفردية من الكلمة."""
    import zlib
    return zlib.crc32(word[::2]).to_bytes(4, "little") + zlib.crc32(word[1::2]).to_bytes(4, "little")[:3]


def _dxa8_xor(data, key, pos):
    pos %= len(key)
    n = len(data)
    ks = (key[pos:] + key * (n // len(key) + 2))[:n]
    return (int.from_bytes(data, "little") ^ int.from_bytes(ks, "little")).to_bytes(n, "little")


def _dxa_unhuffman(src):
    """فك Huffman كما تكتبه DXLib: الحجمان، ثم فروق أوزان البايتات الـ256، ثم البتات (الأدنى أولاً داخل كل بايت)."""
    pos = 0

    def bits(n):  # رأس البيانات: البت الأعلى أولاً
        nonlocal pos
        end = pos + n
        v = int.from_bytes(src[pos >> 3:(end + 7) >> 3], "big") >> (-end & 7) & ((1 << n) - 1)
        pos = end
        return v
    size = bits(bits(6) + 1)
    bits(bits(6) + 1)
    weight = []
    for _i in range(256):
        n, minus = (bits(3) + 1) * 2, bits(1)
        d = bits(n)
        weight.append(((weight[-1] if weight else 0) + (-d if minus and weight else d)) & 0xFFFF)
    child, alive = [None] * 256, list(range(256))
    while len(alive) > 1:
        a = b = -1  # الأقل وزناً ثم الذي يليه، والأسبق عند التساوي (كما يبنيها الضاغط)
        for i in alive:
            if a < 0 or weight[a] > weight[i]:
                a, b = i, a
            elif b < 0 or weight[b] > weight[i]:
                b = i
        weight.append(weight[a] + weight[b])
        child.append((a, b))
        alive = [i for i in alive if i != a and i != b] + [len(child) - 1]
    root, out, node = len(child) - 1, bytearray(), len(child) - 1
    for byte in memoryview(src)[(pos + 7) >> 3:]:
        for _b in range(8):
            node = child[node][byte & 1]
            byte >>= 1
            if node < 256:
                out.append(node)
                if len(out) == size:
                    return bytes(out)
                node = root
    if len(out) != size:
        raise ValueError("أرشيف WOLF: بيانات Huffman ناقصة")
    return bytes(out)


def wolf3_archive(path):
    """هل نستطيع فك هذا الأرشيف؟ (DXLib الإصدار 8 بكلمة معروفة للمحرك)"""
    h = _dxa_head(path, 64)
    return len(h) == 64 and h[:4] == b"DX\x08\x00" and int.from_bytes(h[46:48], "little") in _WOLF3_WORDS


def wolf3_whole(path):
    """أرشيف 3.x واحد لكل البيانات ‎(Data.wolf)‎: لا نكتب هذه الصيغة، واللعبة لا تقرأ غيره. لا يُعرَّب من ملفاته."""
    return os.path.basename(path).lower() == "data.wolf" and wolf3_archive(path)


def dxa8_read(path, names_only=False):
    """يفك أرشيف WOLF 3.x: ‎{المسار: بايتات}‎، أو None إن كانت كلمته غير معروفة."""
    with _dxa_open(path, names_only) as raw:
        return _dxa8_parse(raw, names_only)


def _dxa8_parse(raw, names_only):
    import struct
    if raw[:4] != b"DX\x08\x00" or len(raw) < 64:
        return None
    _hd, _v, hsize, dstart, ntab, ftab, dtab, _cp, flags, hkb = struct.unpack_from("<HHIQQQQIIB", raw, 0)
    word = _WOLF3_WORDS.get(flags >> 16)
    if word is None:
        return None
    nokey, none = bool(flags & 1), 0xFFFFFFFFFFFFFFFF

    def plain(data, key, at):
        return data if nokey else _dxa8_xor(data, key, at)
    if flags & 2:
        hb = plain(raw[ntab:ntab + hsize], _dxa8_key(word), 0)
    else:
        hb = _dxa_unpress(_dxa_unhuffman(plain(raw[ntab:], _dxa8_key(word), 0)))
    if len(hb) != hsize:
        raise ValueError("أرشيف WOLF: جدول الملفات غير سليم")
    kb = hkb * 1024
    files = {}

    def cstr(i):
        return hb[i:hb.index(b"\0", i)]

    def names(a):
        """(الاسم بحروف كبيرة كما يدخل في المفتاح، الاسم الأصلي)"""
        up = cstr(a + 4)
        return up, cstr(a + 4 + struct.unpack_from("<H", hb, a)[0] * 4) or up

    def content(off, size, press, huff, key):
        body = press if press != none else size  # ما بعد فك Huffman
        if huff == none:
            data = plain(raw[off:off + body], key, size)
        else:
            data = _dxa_unhuffman(plain(raw[off:off + huff], key, size))
            if hkb != 0xFF and body > kb * 2:  # Huffman لأول الملف وآخره فقط، والوسط كما هو
                mid = plain(raw[off + huff:off + huff + body - kb * 2], key, size + huff)
                data = data[:kb] + mid + data[kb:]
        return _dxa_unpress(data) if press != none else data

    def walk(daddr, pre, tail, depth=0):
        if depth > 32:
            raise ValueError("أرشيف WOLF: مجلدات متداخلة بلا نهاية")
        _da, _pa, num, fha = struct.unpack_from("<QQQQ", hb, dtab + daddr)
        for i in range(num):
            na, attr, da, size, press, huff = struct.unpack_from("<QQ24xQQQQ", hb, ftab + fha + i * 72)
            up, nm = names(na)
            rel = pre + nm.decode("cp932", "replace")
            if attr & 0x10:
                walk(da, rel + "/", up + tail, depth + 1)
                continue
            if names_only:
                files[rel] = None
                continue
            data = content(dstart + da, size, press, huff, _dxa8_key(word + up + tail)) if size else b""
            if len(data) != size:
                raise ValueError("أرشيف WOLF: حجم %s غير صحيح" % rel)
            files[rel] = data
    walk(0, "", b"")
    return files
