# @arabizer-part indent=0
# =====================================================================
# Pixel Game Maker MV: نصوص اللعبة في Resources/data/project.json (قائمة textList بكل اللغات).
# الملفات مخفية بـ Twofish-CBC ومفتاحها مكتوب في info.json بجانبها (إخفاء ملفات المحرك، لا حماية نسخ).
# طريقة الفك من pgmm_decrypt (blluv، رخصة MIT). Twofish هنا بايثون خالص لأن النسخ المثبتة بلا مترجم C.
# =====================================================================
PGMM_IV = bytes.fromhex("A047E93D230A4C62A744B1A4EE857FBA")
_TF_T = (
    ((8, 1, 7, 13, 6, 15, 3, 2, 0, 11, 5, 9, 14, 12, 10, 4), (14, 12, 11, 8, 1, 2, 3, 5, 15, 4, 10, 6, 7, 0, 9, 13),
     (11, 10, 5, 14, 6, 13, 9, 0, 12, 8, 15, 3, 2, 4, 7, 1), (13, 7, 15, 4, 1, 2, 6, 14, 9, 11, 3, 0, 8, 5, 12, 10)),
    ((2, 8, 11, 13, 15, 7, 6, 14, 3, 1, 9, 4, 0, 10, 12, 5), (1, 14, 2, 11, 4, 12, 3, 7, 6, 13, 10, 5, 15, 9, 0, 8),
     (4, 12, 7, 5, 1, 6, 9, 10, 0, 14, 13, 8, 2, 11, 3, 15), (11, 9, 5, 1, 12, 3, 13, 14, 6, 4, 7, 15, 2, 0, 8, 10)))
_TF_MDS = ((0x01, 0xEF, 0x5B, 0x5B), (0x5B, 0xEF, 0xEF, 0x01), (0xEF, 0x5B, 0x01, 0xEF), (0xEF, 0x01, 0xEF, 0x5B))
_TF_RS = ((0x01, 0xA4, 0x55, 0x87, 0x5A, 0x58, 0xDB, 0x9E), (0xA4, 0x56, 0x82, 0xF3, 0x1E, 0xC6, 0x68, 0xE5),
          (0x02, 0xA1, 0xFC, 0xC1, 0x47, 0xAE, 0x3D, 0x19), (0xA4, 0x55, 0x87, 0x5A, 0x58, 0xDB, 0x9E, 0x03))
_TF_Q = []


def _tf_gf(a, b, poly):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a <<= 1
        if a & 0x100:
            a ^= poly
        b >>= 1
    return r


def _tf_q():
    if not _TF_Q:
        def ror4(b):
            return ((b >> 1) | ((b & 1) << 3)) & 15
        for t in _TF_T:
            row = []
            for x in range(256):
                a, b = x >> 4, x & 15
                a, b = a ^ b, (a ^ ror4(b) ^ (8 * a)) & 15
                a, b = t[0][a], t[1][b]
                a, b = a ^ b, (a ^ ror4(b) ^ (8 * a)) & 15
                row.append((t[3][b] << 4) | t[2][a])
            _TF_Q.append(row)
    return _TF_Q


def _tf_rol(x, n):
    return ((x << n) | (x >> (32 - n))) & 0xFFFFFFFF


def _tf_hbytes(x, L):
    """دالة h في Twofish قبل ضرب MDS: بايتات x الأربعة بعد صناديق q ومفاتيح L."""
    q0, q1 = _tf_q()
    k = len(L)
    y = [(x >> (8 * i)) & 255 for i in range(4)]
    lb = [[(w >> (8 * i)) & 255 for i in range(4)] for w in L]
    if k == 4:
        y = [q1[y[0]] ^ lb[3][0], q0[y[1]] ^ lb[3][1], q0[y[2]] ^ lb[3][2], q1[y[3]] ^ lb[3][3]]
    if k >= 3:
        y = [q1[y[0]] ^ lb[2][0], q1[y[1]] ^ lb[2][1], q0[y[2]] ^ lb[2][2], q0[y[3]] ^ lb[2][3]]
    return [q1[q0[q0[y[0]] ^ lb[1][0]] ^ lb[0][0]], q0[q0[q1[y[1]] ^ lb[1][1]] ^ lb[0][1]],
            q1[q1[q0[y[2]] ^ lb[1][2]] ^ lb[0][2]], q0[q1[q1[y[3]] ^ lb[1][3]] ^ lb[0][3]]]


def _tf_mds(y):
    out = 0
    for i in range(4):
        z = 0
        for j in range(4):
            z ^= _tf_gf(_TF_MDS[i][j], y[j], 0x169)
        out |= z << (8 * i)
    return out


class Twofish:
    """Twofish (كتلة 16 بايت). المفتاح 0..32 بايت يُكمَّل بأصفار إلى 16 أو 24 أو 32 مثل مكتبة Niels Ferguson."""

    def __init__(self, key):
        key = bytes(key)
        k = max(2, (len(key) + 7) // 8)
        key = key + b"\0" * (8 * k - len(key))
        m = [int.from_bytes(key[4 * i:4 * i + 4], "little") for i in range(2 * k)]
        me, mo = m[0::2], m[1::2]
        s = []
        for i in range(k):
            blk = key[8 * i:8 * i + 8]
            w = 0
            for r in range(4):
                v = 0
                for c in range(8):
                    v ^= _tf_gf(_TF_RS[r][c], blk[c], 0x14D)
                w |= v << (8 * r)
            s.append(w)
        s = s[::-1]
        rho = 0x01010101
        self.K = []
        for i in range(20):
            a = _tf_mds(_tf_hbytes(2 * i * rho, me))
            b = _tf_rol(_tf_mds(_tf_hbytes((2 * i + 1) * rho, mo)), 8)
            self.K += [(a + b) & 0xFFFFFFFF, _tf_rol((a + 2 * b) & 0xFFFFFFFF, 9)]
        # صناديق S كاملة بالمفتاح مع ضرب MDS: g(x) = S0[b0] ^ S1[b1] ^ S2[b2] ^ S3[b3]
        self.S = [[0] * 256 for _ in range(4)]
        for x in range(256):
            y = _tf_hbytes(x * rho, s)
            for j in range(4):
                v = 0
                for i in range(4):
                    v |= _tf_gf(_TF_MDS[i][j], y[j], 0x169) << (8 * i)
                self.S[j][x] = v

    def _g(self, x):
        S = self.S
        return S[0][x & 255] ^ S[1][(x >> 8) & 255] ^ S[2][(x >> 16) & 255] ^ S[3][x >> 24]

    def encrypt(self, block):
        K, g, M = self.K, self._g, 0xFFFFFFFF
        r0, r1, r2, r3 = (int.from_bytes(block[4 * i:4 * i + 4], "little") ^ K[i] for i in range(4))
        for r in range(16):
            t0 = g(r0)
            t1 = g(((r1 << 8) | (r1 >> 24)) & M)
            f0 = (t0 + t1 + K[2 * r + 8]) & M
            f1 = (t0 + 2 * t1 + K[2 * r + 9]) & M
            x = r2 ^ f0
            r2 = ((x >> 1) | (x << 31)) & M
            r3 = (((r3 << 1) | (r3 >> 31)) & M) ^ f1
            r0, r1, r2, r3 = r2, r3, r0, r1
        return b"".join((w ^ K[4 + i]).to_bytes(4, "little") for i, w in enumerate((r2, r3, r0, r1)))

    def decrypt(self, block):
        K, g, M = self.K, self._g, 0xFFFFFFFF
        c = [int.from_bytes(block[4 * i:4 * i + 4], "little") ^ K[4 + i] for i in range(4)]
        r2, r3, r0, r1 = c
        for r in range(15, -1, -1):
            r0, r1, r2, r3 = r2, r3, r0, r1
            t0 = g(r0)
            t1 = g(((r1 << 8) | (r1 >> 24)) & M)
            f0 = (t0 + t1 + K[2 * r + 8]) & M
            f1 = (t0 + 2 * t1 + K[2 * r + 9]) & M
            r2 = (((r2 << 1) | (r2 >> 31)) & M) ^ f0
            x = r3 ^ f1
            r3 = ((x >> 1) | (x << 31)) & M
        return b"".join((w ^ K[i]).to_bytes(4, "little") for i, w in enumerate((r0, r1, r2, r3)))


class _Weakfish:
    """ما يفعله المحرك حين يكون المفتاح أقصر من 8 بايت: تدوير بايتات فقط."""

    @staticmethod
    def decrypt(b):
        b = b[3:4] + b[0:3] + b[5:8] + b[4:5] + b[11:12] + b[8:11] + b[13:16] + b[12:13]
        return b[8:] + b[:8]

    @staticmethod
    def encrypt(b):
        b = b[8:] + b[:8]
        return b[1:4] + b[0:1] + b[7:8] + b[4:7] + b[9:12] + b[8:9] + b[15:16] + b[12:15]


def _pgm_cbc(cipher, data, enc):
    out, prev = [], PGMM_IV
    for o in range(0, len(data), 16):
        blk = data[o:o + 16]
        if enc:
            prev = cipher.encrypt(bytes(a ^ b for a, b in zip(blk, prev)))
            out.append(prev)
        else:
            out.append(bytes(a ^ b for a, b in zip(cipher.decrypt(blk), prev)))
            prev = blk
    return b"".join(out)


def _pgm_cipher(key, pt_len):
    if key is None or len(key) <= 8:
        return _Weakfish
    k = key if len(key) >= 8 else key + b"\0" * (8 - len(key))
    pl = pt_len.to_bytes(8, "little").rstrip(b"\0")
    x = bytes(a ^ b for a, b in zip(pl, k)).replace(b"\0", b"\1")
    return Twofish(x + k[len(x):])


def pgm_key(data_dir):
    """مفتاح الملفات من info.json (مخفي هو أيضاً بنفس الطريقة). None إن لم يوجد."""
    import base64
    try:
        with open(os.path.join(data_dir, "info.json"), encoding="utf-8-sig") as fh:
            k = json.load(fh).get("key")
        raw = base64.b64decode(k) if k else b""
    except (OSError, ValueError, AttributeError):
        return None
    if not raw or len(raw) % 16:
        return None
    return _pgm_cbc(_Weakfish, raw, False)


def pgm_decrypt(raw, key):
    """يعيد (بيانات الملف، هل كان مخفياً)."""
    if raw[:3] != b"enc":
        return raw, False
    n = len(raw) - 4 - raw[3]
    return _pgm_cbc(_pgm_cipher(key, n), raw[4:], False)[:n], True


def pgm_encrypt(data, key):
    pad = (-len(data)) % 16
    return b"enc" + bytes([pad]) + _pgm_cbc(_pgm_cipher(key, len(data)), data + b"\0" * pad, True)


def _pgm_data_dirs(f):
    return [os.path.join(f, "Resources", "data"), os.path.join(f, "data"), os.path.join(f, "Resources"), f]


def _pgm_is_project(path):
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    return head[:3] == b"enc" or b'"textList"' in head or b'"fontList"' in head or b'"objectList"' in head


def detect_pgmmv(f, names):
    for d in _pgm_data_dirs(f):
        pj = os.path.join(d, "project.json")
        if os.path.isfile(pj) and (os.path.isfile(os.path.join(d, "info.json")) or
                                   os.path.isfile(os.path.join(f, "Player.exe"))) and _pgm_is_project(pj):
            return {"engine": "pgmmv", "label": ENGINE_PRESETS["pgmmv"][0], "root": f, "files": [pj],
                    "note": "", "pgm_data": d}
    return None


def _pgm_game_path(path):
    """مسار الملف داخل اللعبة (التعريب يقرأ النسخة الاحتياطية، والمفتاح في info.json بجانب الأصل)."""
    p = os.path.abspath(path)
    sep = re.escape(os.sep)
    return re.sub(sep + re.escape(BACKUP_DIR) + r"[^" + sep + "]*" + sep, lambda m: os.sep, p, count=1)


def _pgm_load(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    key = pgm_key(os.path.dirname(_pgm_game_path(path)))
    data, enc = pgm_decrypt(raw, key)
    return json.loads(data.decode("utf-8-sig")), key if enc else None, enc


_PGM_EN = ("en_US", "en", "en_GB")


def _pgm_texts(node, path=()):
    """عقد textList: {"children": [...]} أو {"text": {"en_US": "...", "ja_JP": "..."}}."""
    if isinstance(node, list):
        for i, c in enumerate(node):
            yield from _pgm_texts(c, path + (i,))
    elif isinstance(node, dict):
        t = node.get("text")
        if isinstance(t, dict) and t:
            yield path, t
        if isinstance(node.get("children"), list):
            yield from _pgm_texts(node["children"], path + ("children",))


def _pgm_src(t):
    """النص الذي نترجمه: الإنجليزي إن وُجد، وإلا أول لغة فيها نص."""
    for k in _PGM_EN:
        if isinstance(t.get(k), str) and t[k].strip():
            return t[k]
    for v in t.values():
        if isinstance(v, str) and v.strip():
            return v
    return None


class PgmmvHandler(Handler):
    """textList في project.json: نترجم نص كل عقدة ونكتب العربية مكان كل لغاتها، فتظهر أياً كانت لغة اللعبة."""
    name = "Pixel Game Maker MV"

    def extract(self, path):
        data, _k, _e = _pgm_load(path)
        out = []
        for p, t in _pgm_texts(data.get("textList") if isinstance(data, dict) else None):
            s = _pgm_src(t)
            if s and looks_translatable(s):
                out.append((json.dumps(list(p)), s))
        return out

    def write(self, path, out_path, tr):
        data, key, enc = _pgm_load(path)
        for p, t in _pgm_texts(data.get("textList")):
            pid = json.dumps(list(p))
            if pid in tr:
                for k in list(t):
                    if isinstance(t[k], str):
                        t[k] = tr[pid]
        out = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if enc:
            out = pgm_encrypt(out, key)
        with open(out_path, "wb") as fh:
            fh.write(out)


def is_pgm_project(path):
    return os.path.basename(path) == "project.json" and _pgm_is_project(path) and (
        os.path.isfile(os.path.join(os.path.dirname(_pgm_game_path(path)), "info.json")) or
        os.path.isfile(os.path.join(os.path.dirname(path), "info.json")))


def install_pgmmv_fonts(info, log=print):
    """تضيف الحروف العربية لخطوط TTF/OTF في اللعبة (الحروف اللاتينية تبقى). الخطوط المخفية تُفك ثم تُخفى ثانية."""
    root = info["root"]
    key = pgm_key(info.get("pgm_data") or "")
    bdir = os.path.join(root, BACKUP_DIR)
    fonts = []
    for dp, ds, fs in os.walk(os.path.join(root, "Resources") if os.path.isdir(os.path.join(root, "Resources")) else root):
        ds[:] = [d for d in ds if not d.startswith((BACKUP_DIR, "_arabizer"))]
        fonts += [os.path.join(dp, n) for n in fs if n.lower().endswith((".ttf", ".otf"))]
    if not fonts:
        log("Pixel Game Maker MV: لم أجد خطوط TTF في اللعبة — إن ظهرت مربعات فخطها صور (يحتاج تقريراً)")
        return 0
    if not _ensure_module("fontTools", "fonttools", log):
        log("Pixel Game Maker MV: أداة دمج الخطوط (fontTools) غير متاحة — قد تظهر مربعات")
        return 0
    ar_font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
    n = 0
    for p in fonts:
        orig = os.path.join(bdir, os.path.relpath(p, root))
        try:
            with open(orig if os.path.isfile(orig) else p, "rb") as fh:
                raw = fh.read()
            data, enc = pgm_decrypt(raw, key)
            nf = font_add_arabic(data, ar_font)
        except Exception as ex:  # noqa — خط واحد لا يوقف التعريب
            log("Pixel Game Maker MV: تعذر دمج العربية في %s: %s" % (os.path.basename(p), ex))
            continue
        if not nf:
            continue
        _backup_once(root, p)
        with open(p, "wb") as o:
            o.write(pgm_encrypt(nf, key) if enc else nf)
        n += 1
    log("Pixel Game Maker MV: أضيفت الحروف العربية إلى %d خط من %d" % (n, len(fonts)))
    return n
