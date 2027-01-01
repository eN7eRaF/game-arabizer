# @arabizer-part indent=0
# ---------------- Rolling Crown (Demonheart): محرك HTML خاص على Electron / NW.js ----------------
# النصوص في chapters/*/merged_*.js وjs/merged_base.js بصيغة ‎{ en: "...", de: "...", ru: ... }‎،
# وأزرار الواجهة في index.html بصيغة ‎<span class="lang-en">...</span>‎. نستبدل الإنجليزي بالعربي.
_LAMB_JS = re.compile(r'(?<![\w$.])(en\s*:\s*)("((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\')')
_LAMB_HTML = re.compile(r'(<(span|div|p|h\d|li|label|a)\b[^>]*class="[^"]*\blang-en\b[^"]*"[^>]*>)(.*?)(</\2>)', re.S)
# زر خروج صغير (اللعبة بملء الشاشة بلا أزرار نافذة، والخروج من قائمتها فقط) + Ctrl+Q
_LAMB_EXIT = """<div id="arabizer-exit" title="خروج (Ctrl+Q)" style="position:fixed;top:10px;left:10px;z-index:2147483647;
width:38px;height:38px;border-radius:19px;background:rgba(0,0,0,.55);color:#fff;font:bold 20px/38px sans-serif;
text-align:center;cursor:pointer;opacity:.35;user-select:none;transition:opacity .2s,background .2s">✕</div>
<script>(function(){var b=document.getElementById('arabizer-exit'),armed=0,t=null;
function quit(){try{require('electron').ipcRenderer.send('confirmed-close');}catch(e){}
try{nw.App.quit();}catch(e){}setTimeout(function(){try{window.close();}catch(e){}},400);}
function ask(){if(armed){quit();return;}armed=1;b.style.opacity=1;b.style.background='rgba(200,30,60,.9)';
b.style.width='auto';b.style.padding='0 14px';b.textContent='اضغط مرة ثانية للخروج';
clearTimeout(t);t=setTimeout(function(){armed=0;b.style.opacity=.35;b.style.background='rgba(0,0,0,.55)';
b.style.width='38px';b.style.padding='0';b.textContent='✕';},3000);}
b.addEventListener('mouseenter',function(){if(!armed)b.style.opacity=.9;});
b.addEventListener('mouseleave',function(){if(!armed)b.style.opacity=.35;});
b.addEventListener('click',function(e){e.stopPropagation();ask();});
document.addEventListener('keydown',function(e){if(e.ctrlKey&&(e.key==='q'||e.key==='Q')){quit();}},true);})();</script>
"""
_LAMB_RTL_CSS = ('<style id="arabizer-rtl">.lang-en, #npc-line-space, #speaker-name, #pc-responses-list, '
                 '#pc-responses-list li, #log, .scroll-pane, #exploration-title, .tw-line-wrapper '
                 '{ direction: rtl; unicode-bidi: plaintext; }'
                 ' #npc-line-space, #pc-responses-list li, #log p, .scroll-pane p { text-align: right; }</style>')


_LAMB_MOD = re.compile(r'var\s+m\s*=\s*Modules\.(\w+)\s*\[')
_LAMB_FIELD = re.compile(r'(?<![\w$.])(speaker|text)\s*:\s*(?:"((?:[^"\\\n]|\\.)*)"|\[((?:\s*"(?:[^"\\\n]|\\.)*"\s*,)+)\s*(?=[\d.]+\s*\]))')


def _lamb_split(text, n):
    """نقسم الترجمة إلى n أسطر متقاربة الطول (كما كانت الجملة الأصلية مقسّمة)."""
    if n <= 1:
        return [text]
    words = text.split()
    total = len(text)
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(out) < n - 1 and len(" ".join(cur)) >= total / n:
            out.append(" ".join(cur))
            cur = []
    out.append(" ".join(cur))
    while len(out) < n:
        out.append("")
    return out


def _js_unescape(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n == "u" and re.match(r"[0-9a-fA-F]{4}", s[i + 2:i + 6]):
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
                continue
            out.append({"n": "\n", "t": "\t", "r": "\r"}.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _js_escape(s, q):
    return s.replace("\\", "\\\\").replace(q, "\\" + q).replace("\n", "\\n").replace("\r", "")


class LambHandler(Handler):
    name = "Rolling Crown HTML"

    def _items(self, txt, html):
        if html:
            for k, m in enumerate(_LAMB_HTML.finditer(txt)):
                inner = m.group(3)
                if "<span" in inner or "<div" in inner:
                    continue
                if re.search(r"[A-Za-z]{2}", re.sub(r"<[^>]+>", "", inner)):
                    yield "h%d" % k, m.start(3), m.end(3), inner.strip(), None
            return
        # الحوارات: كتل لكل لغة تبدأ بـ ‎var m = Modules.english["c1_010"];‎ — نعرّب الإنجليزية فقط
        heads = list(_LAMB_MOD.finditer(txt))
        for si, h in enumerate(heads):
            if h.group(1).lower() not in ("english", "en"):
                continue
            a0 = h.end()
            b0 = heads[si + 1].start() if si + 1 < len(heads) else len(txt)
            seg = txt[a0:b0]
            for k, m in enumerate(_LAMB_FIELD.finditer(seg)):
                if m.group(2) is not None:  # نص واحد (speaker: "..." أو text: "...")
                    val = _js_unescape(m.group(2))
                    if re.search(r"[A-Za-z]{2}", re.sub(r"<[^>]+>", "", val)):
                        yield "m%d.%d" % (si, k), a0 + m.start(2) - 1, a0 + m.end(2) + 1, val, '"'
                else:  # text: ["سطر", "سطر", 0.45] — نجمع الأسطر جملة واحدة ونقسمها بعد الترجمة بنفس العدد
                    lines = [_js_unescape(x) for x in re.findall(r'"((?:[^"\\\n]|\\.)*)"', m.group(3))]
                    val = " ".join(x.strip() for x in lines)
                    if lines and re.search(r"[A-Za-z]{2}", re.sub(r"<[^>]+>", "", val)):
                        yield "m%d.%d" % (si, k), a0 + m.start(3), a0 + m.end(3), val, ("[", len(lines))
        for k, m in enumerate(_LAMB_JS.finditer(txt)):
            raw = m.group(3) if m.group(3) is not None else m.group(4)
            q = '"' if m.group(3) is not None else "'"
            val = _js_unescape(raw)
            if not re.search(r"[A-Za-z]{2}", re.sub(r"<[^>]+>", "", val)) or re.fullmatch(r"[\w./-]+\.(png|jpg|ogg|tex|bg|eff|webp)", val):
                continue
            yield "j%d" % k, m.start(2), m.end(2), val, q

    def extract(self, path):
        txt, _ = _read_text(path)
        html = path.lower().endswith((".html", ".htm"))
        return [(k, v) for k, _a, _b, v, _q in self._items(txt, html)]

    def write(self, path, out_path, tr):
        txt, bom = _read_text(path)
        html = path.lower().endswith((".html", ".htm"))
        edits = []
        for k, a, b, _v, q in self._items(txt, html):
            if k in tr and tr[k]:
                if html:
                    edits.append((a, b, tr[k]))
                elif isinstance(q, tuple):  # مصفوفة أسطر
                    parts = _lamb_split(tr[k], q[1])
                    edits.append((a, b, ", ".join('"' + _js_escape(p, '"') + '"' for p in parts) + ", "))
                else:
                    edits.append((a, b, q + _js_escape(tr[k], q) + q))
        # من آخر الملف لأوله حتى لا يُزيح أي تعديل مواضع ما قبله، ونتخطى أي تداخل
        last = len(txt) + 1
        for a, b, t in sorted(edits, key=lambda e: e[0], reverse=True):
            if b > last:
                continue
            txt = txt[:a] + t + txt[b:]
            last = a
        if html and "arabizer-rtl" not in txt:
            txt = re.sub(r"(?i)</head>", lambda m: _LAMB_RTL_CSS + m.group(0), txt, count=1)
        if html and "arabizer-exit" not in txt:
            if re.search(r"(?i)</body>", txt):
                txt = re.sub(r"(?i)</body>", lambda m: _LAMB_EXIT + m.group(0), txt, count=1)
            else:
                txt += _LAMB_EXIT
        _write_text(out_path, txt, bom)


def _is_lamb_html(path):
    try:
        t = open(path, encoding="utf-8", errors="replace").read(200000)
    except OSError:
        return False
    return "merged_base.js" in t and 'class="lang-en"' in t


def detect_lamb(f, names):
    """ألعاب Rolling Crown (Demonheart …): index.html + chapters/*/merged_*.js، داخل app أو resources/app أو تطبيق ماك."""
    bases = [f, os.path.join(f, "resources", "app"), os.path.join(f, "Contents", "Resources", "app"), os.path.join(f, "www")]
    for n in names:
        if n.endswith(".app"):
            bases.append(os.path.join(f, n, "Contents", "Resources", "app"))
    files = []
    for b in bases:
        idx = os.path.join(b, "index.html")
        if not os.path.isfile(idx) or not _is_lamb_html(idx):
            continue
        files.append(idx)
        base_js = os.path.join(b, "js", "merged_base.js")
        if os.path.isfile(base_js):
            files.append(base_js)
        ch = os.path.join(b, "chapters")
        if os.path.isdir(ch):
            for d in sorted(os.listdir(ch)):
                dp = os.path.join(ch, d)
                if os.path.isdir(dp):
                    files += [os.path.join(dp, n) for n in sorted(os.listdir(dp)) if n.startswith("merged_") and n.endswith(".js")]
    if not files:
        return None
    return {"engine": "lamb", "label": ENGINE_PRESETS["lamb"][0], "root": f, "files": files, "note": ""}


def detect_tyrano(f, names):
    """TyranoScript: data/scenario/*.ks في المجلد أو داخل تطبيق/‏app.nw أو أرشيف app.asar."""
    bases = [f, os.path.join(f, "resources", "app"), os.path.join(f, "Contents", "Resources", "app.nw"),
             os.path.join(f, "Contents", "Resources", "app"), os.path.join(f, "package.nw")]
    for n in names:
        if n.endswith(".app"):
            bases += [os.path.join(f, n, "Contents", "Resources", "app.nw"), os.path.join(f, n, "Contents", "Resources", "app")]
    for b in bases:
        sd = os.path.join(b, "data", "scenario")
        if os.path.isfile(os.path.join(b, "data", "startup.tjs")) and not os.path.isdir(os.path.join(b, "tyrano")):
            continue  # هذه لعبة Kirikiri مفكوكة (نفس شكل المجلدات)، لا Tyrano
        if os.path.isdir(sd):
            ks = _walk_files(sd, {".ks"})
            if ks:
                return {"engine": "tyrano", "label": ENGINE_PRESETS["tyrano"][0], "root": f, "files": sorted(ks), "note": ""}
    asars = [os.path.join(f, "resources", "app.asar"), os.path.join(f, "Contents", "Resources", "app.asar")]
    asars += [os.path.join(f, n, "Contents", "Resources", "app.asar") for n in names if n.endswith(".app")]
    for a in asars:
        if not os.path.isfile(a):
            continue
        try:
            ks = [p for p in asar_files(a) if p.endswith(".ks") and "data/scenario/" in p]
        except Exception:  # noqa
            continue
        if ks:
            work = os.path.join(f, "_arabizer_work")
            return {"engine": "tyrano", "label": ENGINE_PRESETS["tyrano"][0] + " (app.asar)", "root": f,
                    "files": [os.path.join(work, *k.split("/")) for k in sorted(ks)] + [a], "note": "",
                    "asar": a, "asar_ks": sorted(ks), "work": work}
    return None


# ---------- Unreal Engine: أرشيف ‎.pak‎ وملفات الترجمة ‎.locres‎ ----------
PAK_MAGIC = 0x5A6F12E1
LOCRES_MAGIC = bytes.fromhex("0E147475674A03FC4A15909DC3377F1B")


def _ue_fstring(b, p):
    import struct
    n = struct.unpack_from("<i", b, p)[0]
    p += 4
    if n == 0:
        return "", p
    if n < 0:
        raw = b[p:p - n * 2]
        return raw.decode("utf-16-le", "replace").rstrip("\x00"), p - n * 2
    return b[p:p + n].decode("latin-1").rstrip("\x00"), p + n


def _ue_wstring(s):
    import struct
    if not s:
        return struct.pack("<i", 0)
    try:
        b = s.encode("ascii") + b"\x00"
        return struct.pack("<i", len(b)) + b
    except UnicodeEncodeError:
        b = s.encode("utf-16-le") + b"\x00\x00"
        return struct.pack("<i", -(len(b) // 2)) + b


def pak_open(path):
    """يقرأ فهرس أرشيف Unreal (الإصدارات 1 إلى 11، غير المشفّر). يعيد {ver, mount, files:{مسار: entry}, comp:[...]}"""
    import struct
    with open(path, "rb") as fh:
        fh.seek(0, 2)
        end = fh.tell()
        fh.seek(max(0, end - 512))
        tail = fh.read()
    k = tail.rfind(struct.pack("<I", PAK_MAGIC))
    if k < 0:
        raise ValueError("ليس أرشيف Unreal")
    ver, ioff, isize = struct.unpack_from("<iqq", tail, k + 4)
    enc_index = ver >= 4 and tail[k - 1] == 1
    if enc_index:
        raise ValueError("فهرس الأرشيف مشفّر (مفتاح AES خاص باللعبة)")
    comp = ["None"]
    if ver >= 8:
        q = k + 4 + 4 + 8 + 8 + 20
        while q + 32 <= len(tail):
            nm = tail[q:q + 32].split(b"\x00")[0].decode("ascii", "replace")
            q += 32
            if nm:
                comp.append(nm)
    with open(path, "rb") as fh:
        fh.seek(ioff)
        idx = fh.read(isize)

    def entry(b, p):  # FPakEntry المسلسل
        off, size, usize = struct.unpack_from("<qqq", b, p)
        p += 24
        if ver >= 8:
            cm = struct.unpack_from("<I", b, p)[0]
            p += 4
        else:
            cm = struct.unpack_from("<i", b, p)[0]
            p += 4
        if ver == 1:
            p += 8
        p += 20
        blocks = []
        if ver >= 3:
            if cm:
                n = struct.unpack_from("<I", b, p)[0]
                p += 4
                for _ in range(n):
                    blocks.append(struct.unpack_from("<qq", b, p))
                    p += 16
            flags = b[p]
            p += 1
            bsz = struct.unpack_from("<I", b, p)[0]
            p += 4
        else:
            flags, bsz = 0, 0
        return {"off": off, "size": size, "usize": usize, "cm": cm, "blocks": blocks, "enc": bool(flags & 1),
                "bsz": bsz}, p

    mount, p = _ue_fstring(idx, 0)
    n = struct.unpack_from("<i", idx, p)[0]
    p += 4
    files = {}
    if ver < 10:
        for _ in range(n):
            name, p = _ue_fstring(idx, p)
            e, p = entry(idx, p)
            files[name] = e
    else:
        p += 8  # PathHashSeed
        has_ph = struct.unpack_from("<i", idx, p)[0]
        p += 4
        if has_ph:
            p += 8 + 8 + 20
        has_fd = struct.unpack_from("<i", idx, p)[0]
        p += 4
        fd_off = fd_size = None
        if has_fd:
            fd_off, fd_size = struct.unpack_from("<qq", idx, p)
            p += 16 + 20
        enc_size = struct.unpack_from("<i", idx, p)[0]
        p += 4
        encoded = idx[p:p + enc_size]
        p += enc_size
        nfiles = struct.unpack_from("<i", idx, p)[0]
        p += 4
        plain = []
        for _ in range(nfiles):
            e, p = entry(idx, p)
            plain.append(e)
        if fd_off is None:
            raise ValueError("أرشيف بلا فهرس مسارات")
        with open(path, "rb") as fh:
            fh.seek(fd_off)
            fdi = fh.read(fd_size)

        def decode(o):
            v = struct.unpack_from("<I", encoded, o)[0]
            o += 4
            bsz = (v & 0x3F) << 11
            if (v & 0x3F) == 0x3F:
                bsz = struct.unpack_from("<I", encoded, o)[0]
                o += 4
            nblk = (v >> 6) & 0xFFFF
            enc = bool((v >> 22) & 1)
            cm = (v >> 23) & 0x3F
            def num(big):
                nonlocal o
                if big:
                    x = struct.unpack_from("<I", encoded, o)[0]
                    o += 4
                else:
                    x = struct.unpack_from("<q", encoded, o)[0]
                    o += 8
                return x
            off = num(v & (1 << 31))
            usize = num(v & (1 << 30))
            size = num(v & (1 << 29)) if cm else usize
            blocks = []
            hdr = 8 + 8 + 8 + 4 + 20 + (4 + 16 * nblk if cm else 0) + 1 + 4
            if cm:
                if nblk == 1 and not enc:
                    blocks = [(off + hdr, off + hdr + size)]
                else:
                    cur = off + hdr
                    for _ in range(nblk):
                        bs = struct.unpack_from("<I", encoded, o)[0]
                        o += 4
                        blocks.append((cur, cur + bs))
                        cur += (bs + 15) // 16 * 16 if enc else bs
            return {"off": off, "size": size, "usize": usize, "cm": cm, "blocks": blocks, "enc": enc, "bsz": bsz}
        q = 0
        ndirs = struct.unpack_from("<i", fdi, q)[0]
        q += 4
        for _ in range(ndirs):
            d, q = _ue_fstring(fdi, q)
            nf = struct.unpack_from("<i", fdi, q)[0]
            q += 4
            for _ in range(nf):
                fn, q = _ue_fstring(fdi, q)
                eo = struct.unpack_from("<i", fdi, q)[0]
                q += 4
                name = (d.lstrip("/") + fn).lstrip("/")
                try:
                    files[name] = decode(eo) if eo >= 0 else plain[-eo - 1]
                except Exception:  # noqa
                    pass
    return {"ver": ver, "mount": mount, "files": files, "comp": comp}


_OODLE = {}


def oodle_dll(pak_path):
    """أداة فك Oodle التي تأتي مع اللعبة نفسها (oo2core_*_win64.dll) — نبحث صعوداً من مجلد الأرشيف."""
    d = os.path.dirname(os.path.abspath(pak_path))
    for _ in range(6):
        for sub in ("", os.path.join("Engine", "Binaries", "ThirdParty", "Oodle", "Win64")):
            base = os.path.join(d, sub) if sub else d
            try:
                names = sorted((n for n in os.listdir(base) if re.match(r"(?i)oo2core_\d+_win64\.dll$", n)),
                               reverse=True)
            except OSError:
                continue
            if names:
                return os.path.join(base, names[0])
        for root_, _dirs, fs in os.walk(os.path.join(d, "Engine", "Binaries")):  # لا شيء إن لم يوجد المجلد
            for n in fs:
                if re.match(r"(?i)oo2core_\d+_win64\.dll$", n):
                    return os.path.join(root_, n)
        nd = os.path.dirname(d)
        if nd == d:
            break
        d = nd
    return None


NEEDS_WINDOWS = "يحتاج Windows"  # تعرف الواجهة به لعبةً لا تُفك هنا فتعرض «ترجمة الشاشة»


def oodle_decompressor(pak_path):
    """دالة (بيانات مضغوطة، الحجم الأصلي) ← بيانات، عبر مكتبة اللعبة نفسها. ويندوز فقط."""
    if os.name != "nt":
        raise ValueError("ضغط Oodle: فكّه %s (أداته مرفقة مع اللعبة كملف Windows). "
                         "على هذا الجهاز استخدم «ترجمة الشاشة»" % NEEDS_WINDOWS)
    dll = oodle_dll(pak_path)
    if not dll:
        raise ValueError("ضغط Oodle: لم أجد أداة فكّه (oo2core) في مجلد اللعبة")
    if dll not in _OODLE:
        import ctypes
        lib = ctypes.WinDLL(dll)
        f = lib.OodleLZ_Decompress
        f.restype = ctypes.c_int64
        f.argtypes = [ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_int64, ctypes.c_int, ctypes.c_int,
                      ctypes.c_int, ctypes.c_void_p, ctypes.c_int64, ctypes.c_void_p, ctypes.c_void_p,
                      ctypes.c_void_p, ctypes.c_int64, ctypes.c_int]

        def dec(data, raw_len, _f=f, _c=ctypes):
            src = _c.create_string_buffer(bytes(data), len(data))
            dst = _c.create_string_buffer(raw_len)
            n = _f(src, len(data), dst, raw_len, 1, 0, 0, None, 0, None, None, None, 0, 3)
            if n != raw_len:
                raise ValueError("تعذر فك ضغط Oodle (%d من %d)" % (n, raw_len))
            return dst.raw
        _OODLE[dll] = dec
    return _OODLE[dll]


def pak_codec(path, info, e):
    """(نوع ضغط الملف أو ""، أداة فك Oodle أو None). يرمي ValueError بالسبب إن كان الملف لا يُقرأ على هذا الجهاز."""
    if e["enc"]:
        raise ValueError("الملف مشفّر داخل الأرشيف")
    if not e["cm"]:
        return "", None
    name = info["comp"][e["cm"]] if e["cm"] < len(info["comp"]) else "Zlib"
    if info["ver"] < 8:
        name = {1: "Zlib", 2: "Gzip", 4: "Custom"}.get(e["cm"], "Zlib")
    kind = name.lower()
    if kind not in ("zlib", "gzip", "oodle"):
        raise ValueError("ضغط %s غير مدعوم" % name)
    return kind, oodle_decompressor(path) if kind == "oodle" else None


def pak_read(path, info, e):
    """يقرأ ملفاً من الأرشيف: غير مضغوط، أو zlib/gzip، أو Oodle (بمكتبة اللعبة نفسها على ويندوز)."""
    import zlib
    kind, oodle = pak_codec(path, info, e)
    ver = info["ver"]
    hdr = 8 + 8 + 8 + 4 + (8 if ver == 1 else 0) + 20 + ((4 + 16 * len(e["blocks"])) if (e["cm"] and ver >= 3) else 0) + \
        (5 if ver >= 3 else 0)
    with open(path, "rb") as fh:
        if not e["cm"]:
            fh.seek(e["off"] + hdr)
            return fh.read(e["usize"])
        bsz = e.get("bsz") or e["usize"]
        out = b""
        nb = len(e["blocks"])
        for bi, (a, b) in enumerate(e["blocks"]):
            fh.seek(a if ver >= 5 else a)  # الإزاحات نسبية للملف منذ الإصدار 5
            if ver >= 5 and a < e["off"]:
                fh.seek(e["off"] + a)
            chunk = fh.read(b - a)
            if oodle:
                # الكتلة الأخيرة (أو الوحيدة) = ما بقي من الحجم: حجم الكتلة المخزّن في الفهرس مقرّب لمضاعفات 2048،
                # فملف من كتلة واحدة (خط Pricedown: ‏45120 بايت) كان يُطلب فكّه بحجم 45056 فيفشل Oodle
                left = e["usize"] - len(out)
                out += oodle(chunk, left if bi == nb - 1 else min(bsz, left))
            else:
                out += zlib.decompress(chunk, 47 if kind == "gzip" else 15)
        return out


def pak_write(path, mount, files):
    """أرشيف ترقيع بسيط (الإصدار 3، بلا ضغط) يحمّله Unreal فوق الأصل عند تسميته ‎*_P.pak‎."""
    import hashlib
    import struct

    def ent(off, data):
        return struct.pack("<qqqi", off, len(data), len(data), 0) + hashlib.sha1(data).digest() + b"\x00" + \
            struct.pack("<I", 0)
    body, index = b"", b""
    for name, data in files.items():
        off = len(body)
        body += ent(0, data) + data
        index += _ue_wstring(name) + ent(off, data)
    index = _ue_wstring(mount) + struct.pack("<i", len(files)) + index
    foot = struct.pack("<Iiqq", PAK_MAGIC, 3, len(body), len(index)) + hashlib.sha1(index).digest()
    with open(path + ".tmp", "wb") as o:
        o.write(body + index + foot)
    os.replace(path + ".tmp", path)


def locres_parse(b):
    """يعيد (الإصدار، إزاحة جدول النصوص، النصوص[، عدادات الاستخدام])."""
    import struct
    if b[:16] != LOCRES_MAGIC:
        raise ValueError("ملف locres قديم (غير مدعوم)")
    ver = b[16]
    off = struct.unpack_from("<q", b, 17)[0]
    p = off
    n = struct.unpack_from("<i", b, p)[0]
    p += 4
    strs, refs = [], []
    for _ in range(n):
        s, p = _ue_fstring(b, p)
        strs.append(s)
        if ver >= 3:
            refs.append(struct.unpack_from("<i", b, p)[0])
            p += 4
    return ver, off, strs, refs


def locres_build(b, new_strs):
    import struct
    ver, off, strs, refs = locres_parse(b)
    out = b[:off] + struct.pack("<i", len(new_strs))
    for i, s in enumerate(new_strs):
        out += _ue_wstring(s)
        if ver >= 3:
            out += struct.pack("<i", refs[i] if i < len(refs) else 1)
    return out


def locres_keys(b):
    """المفاتيح: [(تجزئة النطاق، النطاق، [(تجزئة المفتاح، المفتاح، تجزئة المصدر، رقم النص)])]."""
    import struct
    ver = b[16]
    p = 25 + (4 if ver >= 2 else 0)
    nns = struct.unpack_from("<I", b, p)[0]
    p += 4
    out = []
    for _ in range(nns):
        nsh = 0
        if ver >= 2:
            nsh = struct.unpack_from("<I", b, p)[0]
            p += 4
        ns, p = _ue_fstring(b, p)
        nk = struct.unpack_from("<I", b, p)[0]
        p += 4
        keys = []
        for _ in range(nk):
            kh = 0
            if ver >= 2:
                kh = struct.unpack_from("<I", b, p)[0]
                p += 4
            k, p = _ue_fstring(b, p)
            sh, idx = struct.unpack_from("<Ii", b, p)
            p += 8
            keys.append((kh, k, sh, idx))
        out.append((nsh, ns, keys))
    return out


def locres_build_keyed(b, new_strs, per_key):
    """يبني الملف من جديد ليُعطى كل مفتاح نصه الخاص: per_key(النطاق، المفتاح، النص) ← النص النهائي.
    (النص الواحد قد يشترك فيه مفتاحان يحتاجان شكلين مختلفين، مثل «Continue» في القائمة والحوار)."""
    import struct
    ver = b[16]
    nss = locres_keys(b)
    table, refs, index = [], [], {}
    body = b""
    total = 0
    for nsh, ns, keys in nss:
        body += (struct.pack("<I", nsh) if ver >= 2 else b"") + _ue_wstring(ns) + struct.pack("<I", len(keys))
        for kh, k, sh, idx in keys:
            t = per_key(ns, k, new_strs[idx] if 0 <= idx < len(new_strs) else "")
            j = index.get(t)
            if j is None:
                j = index[t] = len(table)
                table.append(t)
                refs.append(0)
            refs[j] += 1
            total += 1
            body += (struct.pack("<I", kh) if ver >= 2 else b"") + _ue_wstring(k) + struct.pack("<Ii", sh, j)
    head = b[:17]
    pre = (struct.pack("<I", total) if ver >= 2 else b"") + struct.pack("<I", len(nss))
    off = len(head) + 8 + len(pre) + len(body)
    out = head + struct.pack("<q", off) + pre + body + struct.pack("<i", len(table))
    for j, t in enumerate(table):
        out += _ue_wstring(t) + (struct.pack("<i", refs[j]) if ver >= 3 else b"")
    return out


_GTA_LOC = re.compile(r"(?i)[\\/]Gameface[\\/]Content[\\/]Localization[\\/](Common|GTA\w*)[\\/]")


def gta_de_visual(path):
    """GTA الثلاثية DE: واجهاتها (القوائم والإعدادات) لا تشكّل العربية ولا تعكس اتجاهها، والحوارات تفعل.
    يعيد دالة تحدد المفاتيح التي تحتاج نصاً معكوساً مشكّلاً مسبقاً، أو None لغير هذه اللعبة."""
    m = _GTA_LOC.search(path)
    if not m:
        return None
    common = m.group(1).lower() == "common"

    def vis(ns, k, t=""):
        ku = k.upper()
        # أسئلة النوافذ المنبثقة (بدء لعبة جديدة، الخروج...) تعرضها نافذة تعكس الاتجاه بنفسها: تبقى منطقية
        if (ns in ("", "GTACommon") or ku.startswith("FE")) and _gta_question(t):
            return False
        # رتب التصنيف الجنائي (RATNG*) وصفوف الإحصائيات (STAT*): شاشة الإحصائيات ترسم يساراً←يميناً بلا عكس ولا تشكيل
        return common or ku.startswith(("FE", "RATNG", "STAT"))
    return vis


def _gta_menu_key(ns, k, src):
    """القائمة الرئيسية الجديدة في DE (استئناف، خريطة، لعبة...): مفاتيح بلا اسم (رمز ست عشري) نصها الإنجليزي
    بحروف صغيرة كله، تكبّره الواجهة وتعرضه بخط Pricedown بلا تشكيل ولا عكس، فيحتاج نصاً معكوساً مشكّلاً."""
    return not ns and bool(re.fullmatch(r"[0-9A-Fa-f]{32}", k)) and any(c.isalpha() for c in src) \
        and src == src.lower()


# شريط أزرار الخريطة (مفاتيح بلا اسم في Common): واجهة تعكس الاتجاه وتشكّل بنفسها، فالنص المعكوس يُعكس مرتين
_GTA_BIDI_SRC = {"key", "back", "zoom", "move", "place waypoint", "remove waypoint"}
# ترجمات قصيرة تخطئ فيها الترجمة الآلية لغياب السياق
_GTA_FIXED = {"FEST_OO": "من"}  # «0 out of 50» في الإحصائيات: «خارج» ← «من»


def _gta_bidi_key(ns, k, src):
    return not ns and bool(re.fullmatch(r"[0-9A-Fa-f]{32}", k)) and (src or "").strip().lower() in _GTA_BIDI_SRC


def _gta_question(t):
    t = (t or "").rstrip()
    return t.endswith(("؟", "?")) and len(t.split()) >= 3


# رموز GTA داخل النصوص: ‎~n~‎ سطر جديد، ‎~s~ ~r~ ~y~‎... ألوان، ‎~1~‎ رقم، ‎~m~~widget_attack~‎ زر التحكم.
# المترجم يفسدها أحياناً (‎~ن~‎ و ‎~ n ~‎ و ‎~m~widget_x~‎ بلا مدّة) فتظهر في اللعبة كما هي.
_GTA_TOK = re.compile(r"~[a-zA-Z]~~[A-Za-z]+_\w*~|~[a-zA-Z0-9<>]~")
_GTA_TOK_BAD = re.compile(r"~\s*[a-zA-Z]\s*~\s*~?\s*[A-Za-z]+_\w*\s*~|~\s*[^\s~]{1,2}\s*~")


def gta_fix_tokens(src, tr):
    """يعيد رموز GTA في الترجمة كما هي في الأصل: يصحّح المفسود منها، ويحذف أي «~» شاردة."""
    if not tr or "~" not in tr:
        return tr
    # رمزان متلاصقان في الأصل (‎~n~~w~‎) يصيران في الترجمة ‎~n~w~‎: نعيد المدّة الناقصة
    for x, y in re.findall(r"(~[a-zA-Z0-9]~)(?=(~[a-zA-Z0-9<>]~))", src or ""):
        if x + y not in tr and x + y[1:] in tr:
            tr = tr.replace(x + y[1:], x + y, 1)
    want = _GTA_TOK.findall(src or "")
    left = list(want)
    out, pos, pend = [], 0, []
    for mm in _GTA_TOK_BAD.finditer(tr):
        out.append(tr[pos:mm.start()])
        pos = mm.end()
        raw = re.sub(r"\s+", "", mm.group(0))
        if "_" in raw and not raw.startswith("~", 1) and raw.count("~") == 3:
            raw = raw[:3] + "~" + raw[3:]  # ‎~m~widget_x~‎ ← ‎~m~~widget_x~‎
        hit = next((w for w in left if w == raw), None) or next((w for w in left if w.lower() == raw.lower()), None)
        if hit:
            left.remove(hit)
            out.append(hit)
        else:
            pend.append(len(out))
            out.append(None)
    out.append(tr[pos:])
    for i in pend:  # رموز لم تُعرف (حرف عربي بدل اللاتيني): تأخذ الرموز الباقية من الأصل بالترتيب، أو تُحذف
        out[i] = left.pop(0) if left else ""
    res = "".join(out)
    for w in [w for w in left if w[1].isdigit()]:  # ‎~1~‎ صار «1» مجرداً: لا يظهر الرقم الحقيقي
        res, n = re.subn(r"(?<!\d)%s(?![\d~])" % w[1], w, res, count=1)
        if n:
            left.remove(w)
    parts = _GTA_TOK.split(res)
    toks = _GTA_TOK.findall(res)
    res = "".join(p.replace("~", "") + (toks[i] if i < len(toks) else "") for i, p in enumerate(parts))
    return re.sub(r"  +", " ", res)


class LocresHandler(Handler):
    name = "Unreal .locres"

    def extract(self, path):
        _, _, strs, _ = locres_parse(open(path, "rb").read())
        return [(str(i), s) for i, s in enumerate(strs) if s and looks_translatable(s)]

    def write(self, path, out_path, tr):
        b = open(path, "rb").read()
        _, _, strs, _ = locres_parse(b)
        new = [tr.get(str(i), s) for i, s in enumerate(strs)]
        vis = gta_de_visual(path)
        if vis:
            new = [gta_fix_tokens(s, n) if n is not s else n for s, n in zip(strs, new)]
            keyed = [(ns, k, strs[i]) for _, ns, keys in locres_keys(b) for _, k, _, i in keys if 0 <= i < len(strs)]
            menu = {(ns, k) for ns, k, src in keyed if _gta_menu_key(ns, k, src)}
            bidi = {(ns, k) for ns, k, src in keyed if _gta_bidi_key(ns, k, src)}

            def per_key(ns, k, t):
                t = _GTA_FIXED.get(k, t)
                if (ns, k) in bidi:  # واجهة تعكس الاتجاه وتشكّل بنفسها
                    return t
                return arabize(t, "reshape_reverse") if (ns, k) in menu or vis(ns, k, t) else t
            data = locres_build_keyed(b, new, per_key)
        else:
            data = locres_build(b, new)
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "wb") as o:
            o.write(data)


UE_PATCH = "zz_arabizer_P.pak"
_UE_FONT_SKIP = re.compile(r"(?i)(^|/)(ko-|zh-|ja-|ru-)|msgothic|(?<!bank)gothic|bengali|thai|devanagari|hangul|cjk|chinese|"
                           r"japan|korean|simp|trad|mhei|droid|emoji")


def _ue_full_name(mount, name):
    """اسم الملف كما يُكتب في أرشيف الترقيع (نقطة التحميل ‎../../../‎): نقطة تحميل الأرشيف الأصلي + اسمه."""
    m = (mount or "").replace("\\", "/")
    while m.startswith("../"):
        m = m[3:]
    return (m.strip("/") + "/" + name.lstrip("/")).lstrip("/") if m.strip("/") else name.lstrip("/")


def _ue_font_log(msg):
    try:
        d = os.path.join(CACHE_DIR, "logs")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "unreal_fonts.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


# خط المحرك الافتراضي (Roboto) تستعمله كل واجهة لم يحدد مصممها خطاً — مثل شريط أزرار الخريطة في GTA SA DE
_UE_ENGINE_FONTS = re.compile(r"(?i)^Engine/Content/EngineFonts/Faces/Roboto\w*\.ufont$")

UE_FONT_CACHE_VER = "3"  # 3: خطوط CFF ‏(TwCen-Bold) كانت تُعلَّم «لا يحتاج» وBankGothic كان يُتخطّى. يتغير حين تتغير طريقة الدمج: النسخ القديمة تُعاد


def ue_font_patches(info, log=print, max_size=6 * 1024 * 1024):
    """خطوط اللعبة (‎.ufont‎ = ملف الخط نفسه) تُضاف لها الحروف العربية وأشكالها المربوطة، فتظهر العربية في
    القوائم التي لا يحتوي خطها عربياً (مثل Pricedown في GTA). النتيجة تُحفظ وتُعاد في المرات القادمة."""
    paks_dir = os.path.dirname(info["ue_pak"])
    cache = os.path.join(info["work"], "fonts" + UE_FONT_CACHE_VER)
    out, ar_font, ready = {}, None, None
    for r, ds, fs in os.walk(paks_dir):
        for fn in sorted(fs):
            if not fn.lower().endswith(".pak") or fn == UE_PATCH:
                continue
            pak = os.path.join(r, fn)
            try:
                pinfo = pak_open(pak)
            except Exception:  # noqa
                continue
            for name, e in pinfo["files"].items():
                full = _ue_full_name(pinfo.get("mount"), name)
                if not full.lower().endswith(".ufont") or (full.startswith("Engine/") and not _UE_ENGINE_FONTS.match(full)) \
                        or e["usize"] > max_size \
                        or _UE_FONT_SKIP.search(full) or full in out:
                    continue
                cp = os.path.join(cache, *full.split("/"))
                if os.path.isfile(cp) and os.path.getsize(cp):
                    with open(cp, "rb") as f:
                        out[full] = f.read()
                    continue
                if os.path.isfile(cp + ".none"):  # لا يحتاج دمجاً (فيه العربية أصلاً)
                    continue
                if ready is None:  # أداة دمج الخطوط تُثبَّت مرة واحدة (غير مرفقة في نسخة ويندوز)
                    ready = bool(_ensure_module("fontTools", "fonttools", log))
                    if not ready:
                        log("Unreal: أداة دمج الخطوط (fontTools) غير متاحة — القوائم قد تظهر بلا عربية")
                if not ready:
                    return out
                try:
                    if ar_font is None:
                        ar_font = _cached(ARABIC_FONT_URL, ARABIC_FONT_NAME, log)
                    nf = font_add_arabic(pak_read(pak, pinfo, e), ar_font, keep_existing=True)
                except Exception as ex:  # noqa — خط واحد لا يوقف التعريب، ويُعاد في المرة القادمة
                    log("Unreal: تعذر دمج العربية في الخط %s: %s" % (os.path.basename(full), ex))
                    _ue_font_log("%s: خطأ %r" % (full, ex))
                    continue
                _ue_font_log("%s: %s" % (full, "دُمجت (%d بايت)" % len(nf) if nf else "لا يحتاج (فيه العربية)"))
                os.makedirs(os.path.dirname(cp), exist_ok=True)
                if not nf:
                    with open(cp + ".none", "wb"):
                        pass
                    continue
                with open(cp, "wb") as o:
                    o.write(nf)
                if nf:
                    out[full] = nf
                    log("Unreal: أضيفت الحروف العربية إلى خط اللعبة %s" % os.path.basename(full))
    return out


def ue_usable_locres(pk, info, locs, work):
    """(ملفات النصوص التي تُقرأ على هذا الجهاز، سبب تركها). القائمة فارغة إن لم يكن في ملفات اللعبة نفسها نص: ملفات
    المحرك (Engine/…) رسائل داخلية لا يراها اللاعب، ولعبة نصوصها في مكان آخر تُعرَّب أثناء اللعب.
    DRAGON QUEST VII: ‏Game.locres فارغ ونصوصها في ‎.ucas‎، وملفات المحرك بضغط Oodle كانت توقف التعريب."""
    ok, why, has_text = [], "", False
    for n in locs:
        dst = os.path.join(work, *n.split("/"))
        own = not _ue_full_name(info.get("mount"), n).startswith("Engine/")
        try:
            if os.path.isfile(dst) and os.path.getsize(dst):  # استُخرج من قبل: engine_pre_prepare يستعمله كما هو
                with open(dst, "rb") as f:
                    data = f.read() if own and not has_text else b""
            else:
                pak_codec(pk, info, info["files"][n])
                data = pak_read(pk, info, info["files"][n]) if own and not has_text else b""
            has_text = has_text or bool(own and data and any(t.strip() for t in locres_parse(data)[2]))
            ok.append(n)
        except Exception as ex:  # noqa — ملف واحد لا يُقرأ لا يوقف البقية
            if own:
                why = str(ex)
    return (ok, "") if has_text else ([], why or "ملفات ‎.locres‎ في هذه اللعبة فارغة؛ نصوصها في مكان آخر من ملفاتها.")


def detect_unreal_pak(f, names):
    """لعبة Unreal: نبحث في ‎*/Content/Paks/*.pak‎ عن ملفات الترجمة ‎.locres‎ (لغة المصدر، غالباً en)."""
    paks = []
    for r, ds, fs in os.walk(f):
        ds[:] = [d for d in ds if d not in (BACKUP_DIR, "_arabizer_work") and not d.startswith(".")]
        if os.path.basename(r) == "Paks":
            paks += [os.path.join(r, x) for x in fs if x.endswith(".pak") and x != UE_PATCH]
        if r.count(os.sep) - f.count(os.sep) > 4:
            ds[:] = []
    if not paks:
        return None
    note, best = "", None
    work = os.path.join(f, "_arabizer_work", "unreal")
    for pk in sorted(paks, key=os.path.getsize):
        try:
            info = pak_open(pk)
        except Exception as ex:  # noqa
            note = str(ex)
            continue
        locs = [n for n in info["files"] if n.lower().endswith(".locres")]
        if not locs:
            continue
        by = {}
        for n in locs:
            parts = n.split("/")
            cul = parts[-2].lower() if len(parts) >= 2 else ""
            by.setdefault(cul, []).append(n)
        cul = "en" if "en" in by else next((c for c in by if c.startswith("en")), sorted(by)[0])
        use, why = ue_usable_locres(pk, info, by[cul], work)
        if use:
            best = (pk, info, use, cul)
            break
        note = why
    if not best:
        return {"engine": "unreal", "label": ENGINE_PRESETS["unreal"][0], "root": f, "files": [],
                "note": note or "لم أجد ملفات ترجمة ‎(.locres)‎ في أرشيفات اللعبة؛ نصوصها مكتوبة داخل ملفاتها مباشرة."}
    pk, info, locs, cul = best
    return {"engine": "unreal", "label": ENGINE_PRESETS["unreal"][0] + " (‎.locres‎ — %s)" % cul, "root": f,
            "files": [os.path.join(work, *n.split("/")) for n in locs], "note": "",
            "ue_pak": pk, "ue_locres": locs, "work": work, "ue_mount": info["mount"]}


# ---------- WOLF RPG Editor 3.x (‎Data/BasicData/*.dat و Data/MapData/*.mps‎ مفكوكة، UTF-8) ----------
# النصوص مسبوقة بطولها (int32 يشمل الصفر الأخير). لا توجد في الملفات إزاحات أو أحجام كلية، بل أعداد فقط،
# فنستبدل النصوص بأطوالها الجديدة ثم نعيد تحليل الملف الناتج للتحقق قبل حفظه.
# الأمر: [عدد الأرقام+1 (بايت)] [رقم الأمر] [الأرقام] [المسافة البادئة] [عدد النصوص] [النصوص] [0، أو 1 + مسار حركة]
WOLF_MAGIC = b"\x00W\x00\x00OL"
WOLF_DB_FILES = ("DataBase.dat", "CDataBase.dat")
WOLF_FILE_RE = re.compile(r"\.(png|jpe?g|bmp|gif|webp|ogg|wav|mp3|mid|midi|ttf|otf|mps|dat|txt|csv|json|sav|wolf|avi|mp4|wmv)\b", re.I)
WOLF_SKIP_FIELD = re.compile(r"ファイル|画像|ｸﾞﾗﾌｨｯｸ|グラフィック|効果音|音声|ＢＧＭ|BGM|BGS|ﾌｫﾝﾄ|フォント|"
                             r"(?i:file|image|graphic|sound|font|path)")
WOLF_LEAD = re.compile(r"^(?:@\d+\r?\n)?(?:\\E)?")
WOLF_PLACE = re.compile(r"(?:\\(?:mx|my|ax|ay|f|m|space)\[-?\d+\])+(?=[^\\]+$)")
# حروف يابانية لما لا يُترجم (رخصة OFL)
WOLF_JA_FONT_URL = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl/mplus1p/MPLUS1p-Regular.ttf"
WOLF_FONT = "Arabizer Sans"  # اسم عائلة فريد: لا يختلط بخط Tahoma الخاص بـ Wine
WOLF_FONT_FILE = "ArabizerSans.ttf"
AUTO_WRAP_WOLF = 55


class _WolfBad(Exception):
    pass


def _wu32(b, p):
    import struct
    return struct.unpack_from("<I", b, p)[0]


def _wolf_cmd(b, p, n):
    """أمر واحد. يعيد (النهاية، (رقم الأمر، الأرقام، [(موضع النص، طوله)]))."""
    import struct
    if p + 8 > n:
        raise _WolfBad
    na = b[p]
    if na < 1 or na > 64:
        raise _WolfBad
    cid = _wu32(b, p + 1)
    if cid > 1000:
        raise _WolfBad
    q = p + 5 + 4 * (na - 1)
    if q + 2 > n:
        raise _WolfBad
    args = struct.unpack_from("<%di" % (na - 1), b, p + 5)
    sc = b[q + 1]
    if b[q] > 120 or sc > 64:
        raise _WolfBad
    q += 2
    strs = []
    for _ in range(sc):
        if q + 4 > n:
            raise _WolfBad
        ln = _wu32(b, q)
        if ln > 1000000 or q + 4 + ln > n or (ln and b[q + 3 + ln] != 0):
            raise _WolfBad
        strs.append((q, ln))
        q += 4 + ln
    if q >= n:
        raise _WolfBad
    t = b[q]
    q += 1
    if t == 1:  # مسار حركة: 5 بايت + بايت خيارات + عدد + أوامر الحركة (كل منها ينتهي بـ 01 00)
        q += 6
        if q + 4 > n:
            raise _WolfBad
        rc = _wu32(b, q)
        q += 4
        if rc > 100000:
            raise _WolfBad
        for _ in range(rc):
            if q + 2 > n:
                raise _WolfBad
            q += 2 + 4 * b[q + 1]
            if q + 2 > n or b[q] != 1 or b[q + 1] != 0:
                raise _WolfBad
            q += 2
    elif t != 0:
        raise _WolfBad
    return q, (cid, args, strs)


def _wolf_cmds(b, p, n):
    """قائمة أوامر: عدد ثم الأوامر، وآخرها أمر النهاية (رقم 0 بلا نصوص)."""
    cnt = _wu32(b, p)
    if cnt > 200000:
        raise _WolfBad
    q, cmds = p + 4, []
    for _ in range(cnt):
        q, c = _wolf_cmd(b, q, n)
        cmds.append(c)
    if cmds and (cmds[-1][0] != 0 or cmds[-1][2]):
        raise _WolfBad
    return q, cmds


def _wolf_common_lists(b, names=None):
    """أوامر كل حدث مشترك، وأسماؤها (بايتات) في names إن أُعطيت."""
    import struct
    n = len(b)
    if b[:6] != WOLF_MAGIC or b[7:9] != b"FC" or b[6] not in (0x00, 0x55):
        raise _WolfBad("ليس ملف أحداث WOLF")
    cnt, p, out = _wu32(b, 0x0b), 0x0f, []
    for i in range(cnt):
        if b[p] != 0x8E or _wu32(b, p + 1) != i:
            raise _WolfBad("بنية الحدث المشترك %d غير متوقعة" % i)
        q = p + 16
        if names is not None:
            names.append(b[q + 4:q + 3 + _wu32(b, q)])
        q += 4 + _wu32(b, q)  # الاسم
        q2, cmds = _wolf_cmds(b, q, n)
        out.append(cmds)
        if i + 1 < cnt:
            p = b.find(b"\x8e" + struct.pack("<I", i + 1), q2)
            if p < 0:
                raise _WolfBad("لم أجد الحدث المشترك %d" % (i + 1))
    return out


def _wolf_map_lists(b):
    import struct
    n = len(b)
    if b[10:16] != b"WOLFM\0" or b[0x10] not in (0x00, 0x55):
        raise _WolfBad("ليس ملف خريطة WOLF")
    q = 0x19
    q += 4 + _wu32(b, q)  # موسيقى/وصف
    _ts, w, h, nev = struct.unpack_from("<4I", b, q)
    q += 16
    if _wu32(b, q) == 0xFFFFFFFF and b[q + 4:q + 5] in (b"\x6f", b"\x66"):
        q += 4  # خريطة بلا بلاطات
    else:
        q += w * h * 12
    out = []
    for e in range(nev):
        if b[q:q + 5] != b"\x6f\x39\x30\x00\x00":
            raise _WolfBad("بنية الحدث %d في الخريطة غير متوقعة" % e)
        q += 9
        q += 4 + _wu32(b, q)  # الاسم
        npg = _wu32(b, q + 8)
        q += 16
        for _pg in range(npg):
            if b[q] != 0x79:
                raise _WolfBad("بنية صفحة الحدث %d غير متوقعة" % e)
            q += 5
            q += 4 + _wu32(b, q)  # صورة الحدث
            q += 4 + 37 + 6  # اتجاه/إطار/شفافية + الشروط + الحركة
            rc = _wu32(b, q)
            q += 4
            for _ in range(rc):
                q += 2 + 4 * b[q + 1]
                if b[q:q + 2] != b"\x01\x00":
                    raise _WolfBad("مسار حركة غير متوقع")
                q += 2
            q, cmds = _wolf_cmds(b, q, n)
            out.append(cmds)
            if b[q + 7] != 0x7A:
                raise _WolfBad("نهاية صفحة غير متوقعة")
            q += 8
        if b[q] != 0x70:
            raise _WolfBad("نهاية حدث غير متوقعة")
        q += 1
    return out


def _wolf_project(path):
    """أسماء الحقول من ملف ‎.project‎ المرافق: [[أسماء حقول كل نوع]]، أو None."""
    cand = [os.path.splitext(path)[0] + ".project"]
    sep = os.sep + BACKUP_DIR + os.sep
    if sep in path:  # الملف مقروء من النسخة الاحتياطية: ‎.project‎ في مكانه الأصلي
        cand.append(cand[0].replace(sep, os.sep, 1))
    for pp in cand:
        try:
            b = open(pp, "rb").read()
        except OSError:
            continue
        try:
            q, out = 4, []
            for _ in range(_wu32(b, 0)):
                q += 4 + _wu32(b, q)  # اسم النوع
                nf = _wu32(b, q)
                q += 4
                fields = []
                for _ in range(nf):
                    ln = _wu32(b, q)
                    fields.append(b[q + 4:q + 3 + ln].decode("utf-8", "replace") if ln else "")
                    q += 4 + ln
                nd = _wu32(b, q)
                q += 4
                for _ in range(nd):  # أسماء البيانات
                    q += 4 + _wu32(b, q)
                q += 4 + _wu32(b, q)  # الوصف
                q += 4 + _wu32(b, q)  # أنواع الحقول (بايت لكل حقل)
                nu = _wu32(b, q)  # نص إضافي لكل حقل
                q += 4
                for _ in range(nu):
                    q += 4 + _wu32(b, q)
                nsp = _wu32(b, q)  # قوائم الخيارات النصية لكل حقل
                q += 4
                for _ in range(nsp):
                    k = _wu32(b, q)
                    q += 4
                    for _ in range(k):
                        q += 4 + _wu32(b, q)
                nip = _wu32(b, q)
                q += 4
                for _ in range(nip):
                    q += 4 + 4 * _wu32(b, q)
                q += 4 + 4 * _wu32(b, q)  # القيم الافتراضية
                out.append(fields)
            if q == len(b):
                return out
        except Exception:  # noqa
            pass
    return None


def _wolf_db_strings(b, fields=None):
    """قيم قاعدة البيانات النصية: [(الموضع، الطول، اسم الحقل)]."""
    if b[:6] != WOLF_MAGIC or b[7:9] != b"FM" or b[6] not in (0x00, 0x55):
        raise _WolfBad("ليست قاعدة بيانات WOLF")
    q, out = 0x0f, []
    for t in range(_wu32(b, 0x0b)):
        if _wu32(b, q) != 0xFFFFFFFE:
            raise _WolfBad("بنية قاعدة البيانات غير متوقعة")
        nf = _wu32(b, q + 8)
        q += 12
        idx = [_wu32(b, q + 4 * i) for i in range(nf)]
        q += 4 * nf
        nd = _wu32(b, q)
        q += 4
        ints = sum(1 for x in idx if x < 2000)
        sidx = [i for i, x in enumerate(idx) if 2000 <= x < 3000]
        if ints + len(sidx) != nf:
            raise _WolfBad("نوع حقل غير معروف في قاعدة البيانات")
        names = fields[t] if fields and t < len(fields) else []
        for _ in range(nd):
            q += 4 * ints
            for i in sidx:
                ln = _wu32(b, q)
                if q + 4 + ln > len(b):
                    raise _WolfBad("قاعدة البيانات مقطوعة")
                out.append((q, ln, names[i] if i < len(names) else ""))
                q += 4 + ln
    if q != len(b) - 1:
        raise _WolfBad("قاعدة البيانات لم تُقرأ كاملة")
    return out


def _wolf_sentence(s):
    """نص جملة حقيقي (كلمتان فأكثر) وليس مفتاحاً أو اسم ملف."""
    core = TOKEN_RE.sub(" ", s)
    return len(re.findall(r"[A-Za-z]{2,}", core)) >= 2 and " " in core.strip() and not WOLF_FILE_RE.search(s)


_WOLF_CALLS_MEMO = {}


class _WolfCalls:
    """نص يُمرَّر لحدث مشترك (الأمر 300 باسمه، و210 برقمه) يصله في ‎\\cself[5]‎ وما بعدها. في Leanna's Slice of Life هكذا
    يُعرض أغلب الحوار. يُترجم ما ثبت أن الحدث يعرضه، لا ما يستعمله اسماً (قاعدة بيانات، ملف، كلمة يقارن بها) ولا ما لا نعرف
    أين يذهب (في Living With Sister قد يكون اسم المتحدث الذي تُختار به صورته)."""

    def __init__(self, b):
        self.names, self.memo = [], {}
        self.lists = _wolf_common_lists(b, self.names)
        self.text = lambda q, ln: b[q + 4:q + 3 + ln] if ln else b""
        self.arabic = s4_has_arabic if wolf_sjis(b) else re.compile("[\u0600-\u06ff\ufb50-\ufeff]+").search
        self.enc = "cp932" if wolf_sjis(b) else "utf-8"

    def _word(self, t):
        """كلمة يُقارن بها (لا جملة: الجمل تُترجم في المقارنة وفي ما يُمرَّر إليها، وقد تكون تُرجمت)."""
        s = t.decode(self.enc, "replace")
        return bool(t) and not _wolf_sentence(s) and not self.arabic(t if self.enc == "cp932" else s)

    def use(self, events, i, depth=0):
        """استعمال النص رقم i (من 0) في الأحداث: {"show"، "same": جملة يقارن بها، "key"} أو بعضها."""
        out = set()
        for e in events:
            if (e, i) not in self.memo:
                self.memo[e, i] = set()  # حدث يستدعي نفسه
                self.memo[e, i] = self._use(e, i, depth)
            out |= self.memo[e, i]
        return out

    def _use(self, e, i, depth):
        ref, out = b"\\cself[%d]" % (5 + i), set()
        for cid, args, strs in self.lists[e]:
            txt = [self.text(q, ln) for q, ln in strs]
            if cid == 112 and any(txt) and any(a & 0xFFFFFF == 1600005 + i for a in args[1:]):
                out.add("key" if any(map(self._word, txt)) else "same")
            if not any(ref in t for t in txt) or cid in (103, 106):
                continue
            picture = cid == 150 and not (args and (args[0] & 0x70) == 0x20)
            if cid == 140 or picture or any(ref in t and b"/" in t for t in txt) or (cid == 250 and any(ref in t for t in txt[1:])):
                out.add("key")
            elif cid in (101, 102, 150):
                out.add("show")
            elif cid in (210, 300):
                if ref in txt[0]:
                    out.add("key")
                for j, t in enumerate(txt[1:]):
                    if ref in t and depth < 5:
                        out |= self.use(self.called(cid, args, txt), j, depth + 1)
        return out

    def shown(self, e, j):
        """هل الكلمة التي يضعها الأمر j في متغير الحدث e تُعرض ولا تُستعمل لغير العرض؟ («File» و«Playtime:» في شاشة الحفظ)"""
        num = self.lists[e][j][1][0]
        if (e, num, "returned") not in self.memo:  # حدث يعيد قيمة لمن استدعاه: لا نعرف ما يفعله بها
            self.memo[e, num, "returned"] = any(
                cid in (210, 300) and len(args) > 1 and args[1] & 0x1000000 and e in self.called(cid, args, [self.text(*q) for q in strs[:1]])
                for cmds in self.lists for cid, args, strs in cmds)
        if self.memo[e, num, "returned"]:
            return False
        ref, seen, path = b"\\cself[%d]" % (num - 1600000), False, False
        for cid, args, strs in self.lists[e]:
            txt = [self.text(q, ln) for q, ln in strs]
            hit = any(ref in t for t in txt)
            if cid in (103, 106):
                continue
            if cid == 122:
                if hit or any(a & 0xFFFFFF == num for a in args[1:]):
                    return False  # يُنسخ إلى متغير آخر
                if args and args[0] == num and not (len(args) > 1 and args[1] & 0xF00 == 0x100):
                    path = bool(txt) and b"/" in txt[0]
            elif cid == 150 and args and (args[0] & 0x70) != 0x20:
                if hit or (any(a & 0xFFFFFF == num for a in args) and not path):  # اسم صورة: إلا إن وُضع فيه مسارها قبلها مباشرة
                    return False
            elif any(a & 0xFFFFFF == num for a in args):
                return False
            elif hit:
                if cid not in (101, 102, 150):
                    return False
                seen = True
        return seen

    def called(self, cid, args, txt):
        if cid == 300:
            return [k for k, n in enumerate(self.names) if n == txt[0]]
        k = args[0] - 500000 if args else -1
        return [k] if 0 <= k < len(self.lists) else []

    def slots(self, args, strs, cid, text):
        """[(الموضع، الطول، صارم)] لما يُترجم من نصوص استدعاء: 2 = جملة، أو كلمة في رسالة."""
        txt, out = [text(q, ln) for q, ln in strs], []
        events = self.called(cid, args, txt)
        for i, (q, ln) in enumerate(strs[1:]):
            use = self.use(events, i) if ln > 1 else ()
            if use and "key" not in use:
                out.append((q, ln, 2))
        return out


def _wolf_calls(path, b):
    """أحداث اللعبة المشتركة (ملف الأحداث نفسه، أو الذي بجانب الخريطة)، أو None."""
    if b[7:9] == b"FC":
        return _WolfCalls(b)
    p = next((p for p in _wolf_event_files(path)[1] if os.path.basename(p) == "CommonEvent.dat"), None)
    if p is None:
        return None
    sig = (p, os.path.getsize(p), os.stat(p).st_mtime_ns)
    if sig not in _WOLF_CALLS_MEMO:
        with open(p, "rb") as fh:
            raw = fh.read()
        _WOLF_CALLS_MEMO.clear()
        try:
            _WOLF_CALLS_MEMO[sig] = _WolfCalls(raw)
        except Exception:  # noqa
            _WOLF_CALLS_MEMO[sig] = None  # ملف أحداث لا يُقرأ: لا نعرف ما يفعله الحدث بالنص
    return _WOLF_CALLS_MEMO[sig]


def wolf_slots(path, b=None):
    """مواضع النصوص القابلة للترجمة في ملف WOLF: [(الموضع، الطول، صارم؟)] — «صارم» = الجمل فقط (2: _WolfCalls.slots)."""
    b = b if b is not None else open(path, "rb").read()
    if os.path.basename(path) in WOLF_DB_FILES:
        fields = _wolf_project(path)
        return [(q, ln, False) for q, ln, fname in _wolf_db_strings(b, fields)
                if ln > 1 and not WOLF_SKIP_FIELD.search(fname or "")]
    lists = _wolf_map_lists(b) if path.lower().endswith(".mps") else _wolf_common_lists(b)
    out, calls = [], None
    for e, cmds in enumerate(lists):
        for j, (cid, args, strs) in enumerate(cmds):
            if not strs:
                continue
            if cid in (210, 300) and any(ln > 1 for _, ln in strs[1:]):
                calls = calls or _wolf_calls(path, b)
                if calls:
                    out += calls.slots(args, strs, cid, lambda q, ln: b[q + 4:q + 3 + ln] if ln else b"")
            elif cid in (101, 102):  # رسالة، خيارات
                out += [(q, ln, False) for q, ln in strs if ln > 1]
            elif cid == 150 and args and (args[0] & 0x70) == 0x20:  # صورة نصية
                out.append(strs[0] + (False,))
            elif cid == 122 and len(args) > 1 and (args[1] & 0xF00) in (0x000, 0x100):  # تعيين نص لمتغير
                word = b[7:9] == b"FC" and strs[0][1] > 1 and 1600000 <= args[0] < 1600100
                if word:
                    calls = calls or _wolf_calls(path, b)
                out.append(strs[0] + (not (word and calls and calls.shown(e, j)),))
            elif cid == 112:  # نصوص قوائم: الكلمات المفردة قد تكون مفاتيح
                out += [(q, ln, True) for q, ln in strs if ln > 1]
    return out


# قيم قاعدة البيانات التي تستعملها اللعبة ولا تعرضها (Leanna's Slice of Life: «data name does not exist in type23»، وصور
# عدادات ناقصة): ما يبحث عنه أمر بنصه، أو يقارن به، أو يدخل في اسم ملف. ترجمتها تقطع ما بينها وبين الأحداث أو الملفات.
_WOLF_VAR = re.compile(r"\\[A-Za-z]+\d*\[(?:[^\[\]]|\[[^\[\]]*\])*\]")
_WOLF_KEYS_MEMO = {}


def _wolf_template(t):
    """نص فيه متغيرات ← تعبير يلتقط قيمها، أو None إن لم يبق فيه حرف ثابت."""
    parts = _WOLF_VAR.split(t)
    if len(parts) < 2 or not re.search(r"\w", "".join(parts)):
        return None
    return re.compile("(.+?)".join(re.escape(x) for x in parts), re.I | re.S)


def _wolf_dir_files(data, top):
    """أسماء الملفات تحت ‎Data/<top>‎ (بلا ‎<top>/‎): من المجلد ومن أرشيفه."""
    root, out = os.path.dirname(data), set()
    for r, _d, names in os.walk(os.path.join(data, top)):
        out |= {os.path.relpath(os.path.join(r, n), os.path.join(data, top)).replace(os.sep, "/") for n in names}
    for a, pre in ((os.path.join(data, top + ".wolf"), ""), (os.path.join(root, top + ".wolf"), ""),
                   (os.path.join(root, "Data.wolf"), top.lower() + "/")):
        try:
            if os.path.isfile(a) and wolf_archive_ok(a):
                out |= {n[len(pre):] for n in dxa_read(a, names_only=True) or {} if n.lower().startswith(pre)}
        except Exception:  # noqa
            continue  # أرشيف لا يُقرأ: لا نعرف أسماء ملفاته
    return out


def _wolf_event_files(path):
    """(مجلد Data في اللعبة، ملفات الأحداث والخرائط): من مجلد قاعدة البيانات نفسه، وما ينقص النسخة الاحتياطية من اللعبة."""
    import glob
    here = live = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    sep = os.sep + BACKUP_DIR + os.sep
    if sep in here:
        live = here.replace(sep, os.sep, 1)
    files = {}
    for base in (live, here):
        for p in [os.path.join(base, "BasicData", "CommonEvent.dat")] + \
                glob.glob(os.path.join(glob.escape(base), "MapData", "*.mps")):
            if os.path.isfile(p):
                files[os.path.relpath(p, base)] = p
    return live, sorted(files.values())


def wolf_keys(path):
    """(نصوص، [تعابير]، أجزاء أسماء ملفات بحروف صغيرة): قيم قاعدة البيانات ‎path‎ التي لا تُترجم."""
    data, files = _wolf_event_files(path)
    sig = (data,) + tuple((p, os.path.getsize(p), os.stat(p).st_mtime_ns) for p in files)
    if sig in _WOLF_KEYS_MEMO:
        return _WOLF_KEYS_MEMO[sig]
    names, paths = set(), set()
    for p in files:
        with open(p, "rb") as fh:
            b = fh.read()
        enc = "cp932" if wolf_sjis(b) else "utf-8"
        try:
            lists = _wolf_map_lists(b) if p.lower().endswith(".mps") else _wolf_common_lists(b)
        except Exception:  # noqa
            continue  # ملف أحداث لا يُقرأ لا يُترجم أيضاً
        for cid, _args, strs in (c for cmds in lists for c in cmds):
            if cid in (103, 106):  # تعليق، نص تصحيح
                continue
            txt = [b[q + 4:q + 3 + ln].decode(enc, "replace") if ln else "" for q, ln in strs]
            if cid == 250:  # قاعدة البيانات: القيمة، النوع، اسم البيانات، الحقل
                names.update(txt[2:3])
            elif cid == 112:  # مقارنة نص: الجمل تُترجم في الطرفين، والكلمة المفردة تبقى في الأمر فتبقى هنا
                names.update(t for t in txt if not _wolf_sentence(t))
            paths.update(t for t in txt if "/" in t and "\n" not in t)
    names.discard("")
    parts, seen = set(), {}
    for t in paths:
        t = re.sub(r"^(?:\./)?Data/", "", t, flags=re.I)
        top, _, rest = t.partition("/")
        if not top or "\\" in top or top in (".", ".."):
            continue
        if rest == "" or rest.endswith("/"):  # «voice/» تُكمَّل باسم الملف بعدها
            rest += "\\s[0]"
        # اسم بلا امتداد، أو المجلد وحده: القيمة هي الاسم كله أو بلا امتداده
        rx = _wolf_template(rest) or (re.compile("(.+)", re.S) if _WOLF_VAR.fullmatch(rest) else None)
        if rx is None:
            continue
        if top.lower() not in seen:
            seen[top.lower()] = _wolf_dir_files(data, top)
        for f in seen[top.lower()]:
            for name in (f, os.path.splitext(f)[0]):
                m = rx.fullmatch(name)
                if m:
                    parts.update(x.lower() for x in m.groups())
    out = ({n for n in names if not _WOLF_VAR.search(n)},
           [r for r in map(_wolf_template, (n for n in names if _WOLF_VAR.search(n))) if r], parts)
    _WOLF_KEYS_MEMO.clear()
    _WOLF_KEYS_MEMO[sig] = out
    return out


def _wolf_count(path, b):
    """عدد النصوص في كل أمر (أو عدد قيم قاعدة البيانات): بنية الملف، لا تتغير بالترجمة."""
    if os.path.basename(path) in WOLF_DB_FILES:
        return len(_wolf_db_strings(b))
    lists = _wolf_map_lists(b) if path.lower().endswith(".mps") else _wolf_common_lists(b)
    return [(cid, len(strs)) for cmds in lists for cid, _args, strs in cmds]


class WolfHandler(Handler):
    name = "WOLF RPG Editor"

    @staticmethod
    def _split(s):
        """(بداية، نص، نهاية): رموز البداية (‎@1↵‎ و ‎\\E‎) والمسافات حول النص تبقى كما هي خارج الترجمة،
        و‎\\E‎ الملتصقة بكلمة في وسط النص تُفصل بمسافة (تُزال بعد الترجمة)."""
        m = WOLF_LEAD.match(s)
        lead = m.group(0) if m else ""
        body = s[len(lead):]
        core = body.strip()
        if not core:
            return s, "", ""
        i = body.index(core)
        return lead + body[:i], re.sub(r"\\E(?=[^\s\\])", r"\\E ", core), body[i + len(core):]

    def _texts(self, path, b):
        """[(الموضع، الطول، رموز البداية، النص للترجمة)] — نفس النتيجة عند الاستخراج والكتابة."""
        out, called = [], None
        enc = "cp932" if wolf_sjis(b) else "utf-8"
        names, rxs, parts = wolf_keys(path) if os.path.basename(path) in WOLF_DB_FILES else ((), (), ())
        for q, ln, strict in wolf_slots(path, b):
            s = b[q + 4:q + 3 + ln].decode(enc, "replace")
            if s in names or s.lower() in parts or any(r.fullmatch(s) for r in rxs):
                continue
            lead, core, tail = self._split(s)
            m = WOLF_PLACE.match(core)
            if m and " " not in core:  # ‎\\my[-3]File‎: رمز المكان ليس من الكلمة
                lead, core = lead + m.group(0), core[m.end():]
            if strict == 2:  # نص ممرَّر لحدث: ليس اسماً يبحث عنه أمر، وكلمة واحدة فيه رسالة إن كان فيه سطران أو علامة وقف
                called = called or wolf_keys(path)
                if s in called[0]:
                    continue
                strict = not re.search(r"[\n.!?…]", core)
            if WOLF_FILE_RE.search(core) and " " not in core.strip():
                continue
            if not looks_translatable(core) or not _has_words(core) or (strict and not _wolf_sentence(core)):
                continue
            out.append((q, ln, lead, core, tail))
        return out

    def extract(self, path):
        return [(str(q), core) for q, ln, lead, core, tail in self._texts(path, open(path, "rb").read())]

    def write(self, path, out_path, tr):
        b = open(path, "rb").read()
        sjis = wolf_sjis(b)
        reps = {}
        for q, ln, lead, core, tail in self._texts(path, b):
            t = tr.get(str(q))
            if t:
                full = lead + re.sub(r"\\E ", r"\\E", t) + tail
                # WOLF 2.x لا يقرأ إلا Shift-JIS: الحروف العربية برموز محجوزة يرسمها خط اللعبة عربية
                reps[q] = (ln, (s4_encode(full) if sjis else full.encode("utf-8")) + b"\0")
        parts, last = [], 0
        for q in sorted(reps):
            ln, data = reps[q]
            parts += [b[last:q], len(data).to_bytes(4, "little"), data]
            last = q + 4 + ln
        parts.append(b[last:])
        nb = b"".join(parts)
        if reps:  # تحقق: الملف الجديد يُقرأ كاملاً بنفس البنية
            if _wolf_count(path, nb) != _wolf_count(path, b):
                raise RuntimeError("تحقق WOLF فشل: تغيّرت بنية %s" % os.path.basename(path))
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "wb") as o:
            o.write(nb)


# مفاتيح أرشيفات WOLF 2.x الثابتة (محرك DXLib، كما في أداة WolfDec مفتوحة المصدر): للتعرّف على الإصدار فقط
_DXA_V2_KEYS = (bytes([0x0f, 0x53, 0xe1, 0x3e, 0x04, 0x37, 0x12, 0x17, 0x60, 0x0f, 0x53, 0xe1]),  # 2.01
                bytes([0x4c, 0xd9, 0x2a, 0xb7, 0x28, 0x9b, 0xac, 0x07, 0x3e, 0x77, 0xec, 0x4c]),  # 2.10
                bytes([0x38, 0x50, 0x40, 0x28, 0x72, 0x4f, 0x21, 0x70, 0x3b, 0x73, 0x35, 0x38]))  # 2.20


def _dxa_key(src):
    """مفتاح XOR من نص المفتاح (KeyCreate في أرشيف DXLib الإصدار 5 و 6)."""
    k = bytearray((src * 12)[:12])

    def rot(b, n):
        return ((b >> n) | (b << (8 - n))) & 0xff
    k[0] = ~k[0] & 0xff
    k[1] = rot(k[1], 4)
    k[2] ^= 0x8a
    k[3] = ~rot(k[3], 4) & 0xff
    k[4] = ~k[4] & 0xff
    k[5] ^= 0xac
    k[6] = ~k[6] & 0xff
    k[7] = ~rot(k[7], 3) & 0xff
    k[8] = rot(k[8], 5)
    k[9] ^= 0x7f
    k[10] = rot(k[10], 4) ^ 0xd6
    k[11] ^= 0xcc
    return bytes(k)


def _dxa_keys(raw, size=None):
    """مفاتيح الأرشيف: مفاتيح 2.x المعروفة، ثم مفتاح يُستنتج من رأس الإصدار 6 نفسه (Imouto! Life: مفتاح خاص باللعبة).
    الرأس 48 بايتاً وأعلى أربعة بايتات من حقوله ‎(64 بت)‎ أصفار، والمفتاح يتكرر كل 12 بايتاً: الأصفار تكشف المفتاح كله."""
    import struct
    for src in _DXA_V2_KEYS:
        yield _dxa_key(src)
    if len(raw) >= 48:
        k = bytes(raw[12:16]) + bytes(raw[28:32]) + bytes(raw[20:24])
        h = _dxa_xor(raw[:48], k, 0)
        if h[:2] == b"DX" and h[2] == 6 and h[3] == 0:
            hsize, _ds, ntab = struct.unpack_from("<IQQ", h, 4)
            if 0 < hsize and ntab >= 48 and ntab + hsize <= (len(raw) if size is None else size):
                yield k


def _dxa_head(path, n=48):
    try:
        with open(path, "rb") as fh:
            return fh.read(n)
    except OSError:
        return b""


def wolf_archive_ok(path):
    """هل نستطيع فك هذا الأرشيف ‎.wolf‎؟ من WOLF 2.x (رأسه يُفك بأحد مفاتيحها إلى «DX» الإصدار 5 أو 6) أو من 3.x."""
    if wolf3_archive(path):
        return True
    raw = _dxa_head(path)
    head = raw[:4]
    if len(head) < 4:
        return False
    for k in _dxa_keys(raw, os.path.getsize(path)):
        h = bytes(head[i] ^ k[i] for i in range(len(head)))
        if h[:2] == b"DX" and h[2] in (5, 6) and h[3] == 0:
            return True
    return False


def _dxa_xor(data, key, pos):
    pos %= 12
    n = len(data)
    ks = (key[pos:] + key * (n // 12 + 2))[:n]
    return bytes(a ^ b for a, b in zip(data, ks))


def _dxa_unpress(src):
    """فك ضغط DXLib (LZ بسيط: بايت مفتاح يعلن نسخة من الخلف)."""
    import struct
    dsize, psize = struct.unpack_from("<II", src, 0)
    kc, sp, out = src[8], 9, bytearray()
    while sp < psize:
        c = src[sp]
        if c != kc:
            out.append(c)
            sp += 1
            continue
        if src[sp + 1] == kc:
            out.append(kc)
            sp += 2
            continue
        code = src[sp + 1] - (1 if src[sp + 1] > kc else 0)
        sp += 2
        run = code >> 3
        if code & 4:
            run |= src[sp] << 5
            sp += 1
        run += 4
        isz = code & 3
        idx = src[sp] if isz == 0 else (src[sp] | src[sp + 1] << 8) if isz == 1 else \
            (src[sp] | src[sp + 1] << 8 | src[sp + 2] << 16)
        sp += isz + 1
        st = len(out) - idx - 1
        if idx + 1 >= run:
            out += out[st:st + run]
        else:
            for i in range(run):
                out.append(out[st + i])
    return bytes(out[:dsize])


def dxa_read(path, names_only=False):
    """يفك أرشيف ‎.wolf‎ من WOLF RPG Editor 2.x (DXLib الإصدار 5 أو 6) أو 3.x (الإصدار 8). يعيد {المسار: بايتات} أو None.
    البنية كما في أداة WolfDec مفتوحة المصدر (مكتبة DXLib)."""
    if wolf3_archive(path):
        return dxa8_read(path, names_only)
    with _dxa_open(path, names_only) as raw:
        return _dxa_parse(raw, names_only)


def _dxa_open(path, names_only):
    """بايتات الأرشيف. للأسماء وحدها يُفتح دون قراءته: جدوله في آخره، وأرشيف الأصوات مئات الميغابايت."""
    import contextlib
    import mmap
    with open(path, "rb") as fh:
        if names_only and os.path.getsize(path):
            return contextlib.closing(mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ))
        return contextlib.nullcontext(fh.read())


def _dxa_parse(raw, names_only):
    import struct
    for key in _dxa_keys(raw):
        h = _dxa_xor(raw[:4], key, 0)
        if h[:2] != b"DX" or h[3] != 0:
            continue
        if h[2] == 6:
            _h, _v, hsize, dstart, ntab, ftab, dtab, _cp = struct.unpack("<HHIQQQQQ", _dxa_xor(raw[:48], key, 0))
            ffmt, fsz, dfmt, nopress = "<QQ24xQQQ", 64, "<QQQQ", 0xFFFFFFFFFFFFFFFF
        elif h[2] == 5:
            _h, _v, hsize, dstart, ntab, ftab, dtab, _cp = struct.unpack("<HHIIIIII", _dxa_xor(raw[:28], key, 0))
            ffmt, fsz, dfmt, nopress = "<II24xIII", 44, "<IIII", 0xFFFFFFFF
        else:
            continue
        hb = _dxa_xor(raw[ntab:ntab + hsize], key, 0)
        ft, dt = hb[ftab:], hb[dtab:]
        files = {}

        def name_at(a):
            n = struct.unpack_from("<H", hb, a)[0]
            s = hb[a + 4 + n * 4:]
            return s[:s.index(b"\0")].decode("cp932", "replace") if b"\0" in s else s.decode("cp932", "replace")

        def walk(daddr, pre, depth=0):
            if depth > 32:
                raise ValueError("أرشيف WOLF: مجلدات متداخلة بلا نهاية")
            _da, _pa, num, fha = struct.unpack_from(dfmt, dt, daddr)
            for i in range(num):
                na, attr, da, size, press = struct.unpack_from(ffmt, ft, fha + i * fsz)
                nm = name_at(na)
                if attr & 0x10:
                    walk(da, pre + nm + "/", depth + 1)
                    continue
                off = dstart + da
                if names_only:
                    files[pre + nm] = None
                    continue
                if press != nopress:
                    files[pre + nm] = _dxa_unpress(_dxa_xor(raw[off:off + press], key, size))
                else:
                    files[pre + nm] = _dxa_xor(raw[off:off + size], key, size)
                if len(files[pre + nm]) != size:
                    raise ValueError("أرشيف WOLF: حجم %s غير صحيح" % nm)
        walk(0, "")
        return files
    return None


def dxa_repack(src, dst, new_data):
    """يكتب أرشيف ‎.wolf‎ (DXLib الإصدار 6) جديداً من الأصلي: نفس المفتاح والمجلدات والأسماء، والملفات التي يعيد
    ‎new_data(path)‎ لها بايتات تُكتب بدل الأصل (بلا ضغط)، والباقي يُنسخ كما هو. بعض ألعاب WOLF لا تقرأ إلا أرشيفها
    (Imouto! Life: المجلد المفكوك وحده يُسقطها حتى بملفاتها الأصلية). يعيد عدد الملفات المستبدلة."""
    import struct
    with open(src, "rb") as fh:
        raw = fh.read()
    for key in _dxa_keys(raw, len(raw)):
        h = _dxa_xor(raw[:48], key, 0)
        if h[:2] != b"DX" or h[2] != 6 or h[3] != 0:
            continue
        _h, _v, hsize, dstart, ntab, ftab, dtab, cp = struct.unpack("<HHIQQQQQ", h)
        hb = bytearray(_dxa_xor(raw[ntab:ntab + hsize], key, 0))
        nopress, fsz = 0xFFFFFFFFFFFFFFFF, 64
        out, n = bytearray(), [0]

        def name_at(a):
            ln = struct.unpack_from("<H", hb, a)[0]
            t = bytes(hb[a + 4 + ln * 4:])
            return t[:t.index(b"\0")].decode("cp932", "replace")

        def walk(daddr, pre, depth=0):
            if depth > 32:
                raise ValueError("أرشيف WOLF: مجلدات متداخلة بلا نهاية")
            _da, _pa, num, fha = struct.unpack_from("<QQQQ", hb, dtab + daddr)
            for i in range(num):
                rec = ftab + fha + i * fsz
                na, attr, da, size, press = struct.unpack_from("<QQ24xQQQ", hb, rec)
                nm = name_at(na)
                if attr & 0x10:
                    walk(da, pre + nm + "/", depth + 1)
                    continue
                body = new_data(pre + nm)
                if body is not None:
                    blob, size, press = _dxa_xor(body, key, len(body)), len(body), nopress
                    n[0] += 1
                else:
                    off = dstart + da
                    blob = raw[off:off + (size if press == nopress else press)]
                struct.pack_into("<QQQ", hb, rec + 40, len(out), size, press)
                out.extend(blob)
        walk(0, "")
        head = struct.pack("<HHIQQQQQ", 0x5844, 6, hsize, dstart, dstart + len(out), ftab, dtab, cp)
        with open(dst + ".tmp", "wb") as o:
            o.write(_dxa_xor(head, key, 0) + raw[48:dstart] + bytes(out) + _dxa_xor(bytes(hb), key, 0))
        os.replace(dst + ".tmp", dst)
        return n[0]
    raise ValueError("ليس أرشيف WOLF 2.x (DXLib 6)")


def wolf_repack(root, log=print):
    """‎Data.wolf‎ الواحد بجانب Game.exe: نكتب الملفات المعرّبة في أرشيف جديد بدل نقل الأرشيف (اللعبة لا تقرأ غيره).
    المصدر دائماً الأرشيف الأصلي في النسخة الاحتياطية، فإعادة التعريب لا تبني على أرشيف معرّب."""
    arc = os.path.join(root, "Data.wolf")
    orig = os.path.join(root, BACKUP_DIR, "Data.wolf")
    if not os.path.isfile(orig):
        if not (os.path.isfile(arc) and wolf_archive_ok(arc)):
            return 0
        _backup_once(root, arc)
    if not os.path.isfile(orig) or not os.path.isdir(os.path.join(root, "Data", "BasicData")):
        return 0
    data = os.path.join(root, "Data")
    src_files = dxa_read(orig) or {}

    def new_data(rel):
        p = os.path.join(data, *rel.split("/"))
        try:
            with open(p, "rb") as fh:
                b = fh.read()
        except OSError:
            return None
        return None if b == src_files.get(rel) else b
    n = dxa_repack(orig, arc, new_data)
    log("WOLF: كُتب %d ملف معرّب داخل Data.wolf (اللعبة تقرأ أرشيفها لا المجلد)" % n)
    return n


def _wolf_parked(root):
    return os.path.join(root, "_arabizer_work", "wolf", "Data")


def wolf_park(root, log=print):
    """بعد كتابة ‎Data.wolf‎ المعرّب: المجلد المفكوك يُنقل من طريق اللعبة (تفضّله على أرشيفها فتسقط: Imouto! Life)،
    ويبقى في مجلد العمل لإعادة التعريب. يعيد True إن نُقل."""
    import shutil
    data = os.path.join(root, "Data")
    if not (os.path.isfile(os.path.join(root, "Data.wolf")) and os.path.isfile(os.path.join(root, BACKUP_DIR, "Data.wolf"))
            and os.path.isdir(os.path.join(data, "BasicData"))):
        return False
    dst = _wolf_parked(root)
    if os.path.isdir(dst):
        shutil.rmtree(dst, ignore_errors=True)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    os.replace(data, dst)
    log("WOLF: نُقل مجلد Data المفكوك إلى مجلد العمل؛ اللعبة تقرأ Data.wolf المعرّب")
    return True


def wolf_unpark(root):
    """قبل إعادة التعريب: مجلد العمل يعود ‎Data/‎ (ثم يكمل wolf2_unpack ما ينقصه)."""
    src, data = _wolf_parked(root), os.path.join(root, "Data")
    if os.path.isdir(src) and not os.path.exists(data):
        os.replace(src, data)
        return True
    return False


WOLF2_ARCS = ("BasicData", "MapData")
_WOLF_ARC_MEMO = {}


def wolf_original_bytes(root, rel):
    """الملف كما في أرشيف اللعبة الأصلي (المحفوظ في النسخة الاحتياطية، أو الباقي في مكانه)، أو None.
    الأرشيف هو المرجع: نسخة الملفات المفكوكة قد تكون أُخذت من ملف معرّب."""
    parts = rel.replace("\\", "/").split("/")
    if len(parts) < 3 or parts[0] != "Data":
        return None
    stem, inner = parts[1], "/".join(parts[2:])
    for base in (os.path.join(root, BACKUP_DIR), root):
        for a, key in ((os.path.join(base, "Data", stem + ".wolf"), inner), (os.path.join(base, stem + ".wolf"), inner),
                       (os.path.join(base, "Data.wolf"), stem + "/" + inner)):
            try:
                st = os.stat(a)
            except OSError:
                continue
            mk = (a, st.st_size, st.st_mtime_ns)
            if mk not in _WOLF_ARC_MEMO:
                _WOLF_ARC_MEMO.clear()  # أرشيف واحد في الذاكرة (قد يكون مئات الميغابايت)
                try:
                    _WOLF_ARC_MEMO[mk] = {k.replace("\\", "/").lower(): v for k, v in (dxa_read(a) or {}).items()} \
                        if wolf_archive_ok(a) else {}
                except Exception:  # noqa
                    _WOLF_ARC_MEMO[mk] = {}
            data = _WOLF_ARC_MEMO[mk].get(key.lower())
            if data is not None and not s4_has_arabic(data):
                return data
    return None


def wolf_files(f):
    """ملفات النصوص في لعبة WOLF مفكوكة، أو (None، سبب)."""
    bd = os.path.join(f, "Data", "BasicData")
    gd = os.path.join(bd, "Game.dat")
    if not os.path.isfile(gd):
        arcs = glob.glob(os.path.join(glob.escape(f), "*.wolf")) or glob.glob(os.path.join(glob.escape(f), "Data", "*.wolf"))
        v2 = [a for a in arcs if os.path.splitext(os.path.basename(a))[0] in WOLF2_ARCS + ("Data",)
              and wolf_archive_ok(a) and not wolf3_whole(a)]
        if any(os.path.basename(a).lower() in ("basicdata.wolf", "data.wolf") for a in v2):
            # WOLF 2.x (Sister Travel، Leanna): نفك أرشيفي النصوص عند التعريب، والنصوص Shift-JIS بحروف بديلة للعربية
            return wolf2_plan(f, v2), ""
        if arcs:
            return None, ("بيانات هذه اللعبة في أرشيفات ‎.wolf‎ لا يستطيع البرنامج فتحها. شغّل لها «ترجمة الشاشة»: "
                          "تعرض العربية فوق اللعبة أثناء اللعب.")
        return None, "لم أجد Data/BasicData/Game.dat."
    head = open(gd, "rb").read(16)
    if head[:6] != WOLF_MAGIC:
        return None, "Game.dat ليس ملف WOLF RPG Editor."
    files = [os.path.join(bd, n) for n in ("CommonEvent.dat",) + WOLF_DB_FILES if os.path.isfile(os.path.join(bd, n))]
    files += sorted(glob.glob(os.path.join(glob.escape(f), "Data", "MapData", "*.mps")))
    return files, ""


def _ttf_rename(src, dst, family):
    """ينسخ خط TTF مع تغيير اسم عائلته (جدول name) واسمه الكامل، ويعيد حساب المجاميع."""
    import struct
    d = open(src, "rb").read()
    if d[:4] not in (b"\x00\x01\x00\x00", b"true"):
        raise ValueError("ليس خط TTF مفرداً")
    nt = struct.unpack_from(">H", d, 4)[0]
    tables = {}
    for i in range(nt):
        tag, _cs, off, ln = struct.unpack_from(">4sIII", d, 12 + 16 * i)
        tables[tag] = d[off:off + ln]
    ps = re.sub(r"\s", "", family)
    recs = []
    for nid, val in ((1, family), (2, "Regular"), (3, family), (4, family), (6, ps), (16, family), (17, "Regular")):
        recs.append((3, 1, 0x409, nid, val.encode("utf-16-be")))
        recs.append((1, 0, 0, nid, val.encode("latin-1")))
    recs.sort()
    store, hdr = b"", b""
    for pid, eid, lid, nid, raw in recs:
        hdr += struct.pack(">6H", pid, eid, lid, nid, len(raw), len(store))
        store += raw
    tables[b"name"] = struct.pack(">3H", 0, len(recs), 6 + 12 * len(recs)) + hdr + store
    if b"head" in tables:
        h = bytearray(tables[b"head"])
        h[8:12] = b"\0\0\0\0"
        tables[b"head"] = bytes(h)

    def csum(x):
        x = x + b"\0" * ((4 - len(x) % 4) % 4)
        return sum(struct.unpack(">%dI" % (len(x) // 4), x)) & 0xFFFFFFFF
    tags = sorted(tables)
    n = len(tags)
    es = 1 << (n.bit_length() - 1)
    out = bytearray(d[:4] + struct.pack(">HHHH", n, es * 16, es.bit_length() - 1, n * 16 - es * 16))
    off = 12 + 16 * n
    dirs, blobs = b"", b""
    for t in tags:
        x = tables[t]
        dirs += struct.pack(">4sIII", t, csum(x), off + len(blobs), len(x))
        blobs += x + b"\0" * ((4 - len(x) % 4) % 4)
    out += dirs + blobs
    if b"head" in tables:
        ho = 12 + 16 * n + sum(len(tables[t]) + (4 - len(tables[t]) % 4) % 4 for t in tags[:tags.index(b"head")])
        adj = (0xB1B0AFBA - csum(bytes(out))) & 0xFFFFFFFF
        out[ho + 8:ho + 12] = struct.pack(">I", adj)
    with open(dst, "wb") as o:
        o.write(out)


def wolf2_plan(f, arcs):
    """ملفات النصوص التي ستُفك من أرشيفات WOLF 2.x (قبل فكها)."""
    out = []
    for a in arcs:
        stem = os.path.splitext(os.path.basename(a))[0]
        try:
            names = sorted(dxa_read(a, names_only=True) or {})
        except Exception:  # noqa
            names = []
        for n in names:
            low = n.lower()
            if stem == "Data":  # أرشيف واحد لكل البيانات (Imouto! Life): المسارات داخله BasicData/… و MapData/…
                sub, _, rest = n.partition("/")
                if (sub == "BasicData" and rest in ("CommonEvent.dat",) + WOLF_DB_FILES) or \
                        (sub == "MapData" and low.endswith(".mps")):
                    out.append(os.path.join(f, "Data", *n.split("/")))
            elif (stem == "BasicData" and n in ("CommonEvent.dat",) + WOLF_DB_FILES) or \
                    (stem == "MapData" and low.endswith(".mps")):
                out.append(os.path.join(f, "Data", stem, *n.split("/")))  # تقرأ اللعبة Data/BasicData المفكوك
    return out


def wolf2_unpack(root, log=print):
    """يفك أرشيفي النصوص (BasicData و MapData) إلى مجلديهما، وتقرأ اللعبة المجلدات بعد نقل الأرشيفين."""
    n = 0
    # ‎Data.wolf‎ واحد: يُفك كله في ‎Data/‎ (فيه الصور والأصوات أيضاً، واللعبة ستقرأ المجلد بعد نقل الأرشيف)
    for d, stem in [(os.path.join(root, "Data"), s) for s in WOLF2_ARCS] + [(root, s) for s in WOLF2_ARCS] + \
            [(root, "Data")]:
        a = os.path.join(d, stem + ".wolf")
        out = os.path.join(root, "Data") if stem == "Data" else os.path.join(root, "Data", stem)
        if not os.path.isfile(a) or not wolf_archive_ok(a) or wolf3_whole(a):
            continue
        files = dxa_read(a)
        if not files:
            raise RuntimeError("تعذر فك %s" % os.path.basename(a))
        if not os.path.isdir(out):
            _record_installed(root, [os.path.relpath(out, root)])
        for rel, data in files.items():
            p = os.path.join(out, *rel.split("/"))
            if os.path.exists(p):
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p + ".tmp", "wb") as o:
                o.write(data)
            os.replace(p + ".tmp", p)
            n += 1
        log("WOLF 2: فُك %s (%d ملف)" % (os.path.basename(a), len(files)))
    return n


def wolf_fix_misrooted(data):
    """تعريب سابق (5.125–5.126) عامل مجلد Data كأنه اللعبة: نقل أرشيفي النصوص إلى Data/_arabizer_backup وفكّهما في
    Data/Data. نعيد الأرشيفين لمكانهما فتعمل اللعبة كما كانت، ويُعرَّب المجلد الصحيح من جديد."""
    import shutil
    bak = os.path.join(data, BACKUP_DIR)
    n = 0
    for stem in WOLF2_ARCS:
        src = os.path.join(bak, stem + ".wolf")
        dst = os.path.join(data, stem + ".wolf")
        if os.path.isfile(src) and not os.path.exists(dst):
            try:
                os.replace(src, dst)
                n += 1
            except OSError:
                pass
    if n:
        for junk in (os.path.join(data, "Data"), os.path.join(data, WOLF_FONT_FILE)):
            if os.path.isdir(junk):
                shutil.rmtree(junk, ignore_errors=True)
            elif os.path.isfile(junk):
                try:
                    os.remove(junk)
                except OSError:
                    pass
    return n


def wolf_wine_softmode(root):
    """ألعاب WOLF في Wine (الماك وستيم دك): وضع الرسم بالبطاقة يفشل عند الإقلاع، واللعبة نفسها تقترح
    «SoftModeFlag=1» في Game.ini (تقرير Living With Sister)، أو يعمل ثقيلاً: خيط الرسم 95% من وقته في النظام، و5% بعد
    الإعداد (Leanna على الماك). نضبطه قبل التشغيل (والأصل في النسخة الاحتياطية)."""
    ini = os.path.join(root or "", "Game.ini")
    if root and not os.path.exists(ini) and os.path.isfile(os.path.join(root, "Game.exe")) and any(
            os.path.isfile(os.path.join(root, *n)) for n in
            (("Data.wolf",), ("Data", "BasicData.wolf"), ("Data", "BasicData", "Game.dat"))):
        with open(ini, "wb") as o:  # لم تعمل بعد: تكتب اللعبة بقية الإعدادات عند خروجها وتبقي هذا
            o.write(b"SoftModeFlag=1\n")
        return True
    try:
        with open(ini, "rb") as fh:
            raw = fh.read()
    except OSError:
        return False
    m = re.search(rb"(?im)^([ \t]*SoftModeFlag[ \t]*=[ \t]*)0(?=[ \t]*\r?$)", raw)
    if not m:
        return False
    _backup_once(root, ini)
    with open(ini, "wb") as o:
        o.write(raw[:m.start()] + m.group(1) + b"1" + raw[m.end():])
    return True


def wolf_sjis(b):
    """ملف WOLF 2.x (نصوص Shift-JIS) أم 3.x (UTF-8)؟"""
    if b[10:16] == b"WOLFM\0":
        return b[0x10] == 0
    return b[:6] == WOLF_MAGIC and b[6] == 0


def wolf_unshadow(root, log=print):
    """WOLF يقرأ الأرشيف ‎Data/X.wolf‎ قبل المجلد ‎Data/X‎: إن وُجد الاثنان ننقل أرشيفي النصوص (BasicData و MapData)
    إلى النسخة الاحتياطية لتقرأ اللعبة المجلدات المعرّبة («استرجاع الأصل» يعيدهما)."""
    data = os.path.join(root, "Data")
    n = 0
    found = []
    for d in (data, root):  # WOLF 2.x: الأرشيفات قد تكون بجانب Game.exe
        try:
            found += [(d, nm) for nm in os.listdir(d)]
        except OSError:
            pass
    for d, nm in found:
        stem, ext = os.path.splitext(nm)
        whole = d == root and stem.lower() == "data"  # ‎Data.wolf‎ الواحد: يُعاد بناؤه معرّباً (wolf_repack) ولا يُنقل
        if ext.lower() != ".wolf" or whole or stem.lower() not in ("basicdata", "mapdata"):
            continue
        folder = os.path.join(data, "BasicData") if whole else os.path.join(data, stem)
        if not os.path.isdir(folder) or not os.listdir(folder):
            continue
        src = os.path.join(d, nm)
        dst = os.path.join(root, BACKUP_DIR, os.path.relpath(src, root))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            os.remove(src)  # نسخته الأصلية محفوظة من قبل
        else:
            os.replace(src, dst)
        n += 1
        log("WOLF: نُقل الأرشيف %s إلى النسخة الاحتياطية لتقرأ اللعبة المجلد المعرّب %s/" % (nm, stem))
    return n


def wolf_unpacked_drop(root, log=print):
    """قبل تركيب باتش أو إزالته: أرشيفا النصوص يعودان من النسخة الاحتياطية إلى مكانهما، ويُحذف ما فكّه التعريب منهما. وإلا بقيت نصوص
    نسخة مع صور الأخرى. ما ليس في الأرشيف، ومجلد فيه ملفات باتش مفكوكة، لا يُلمس. يعيد True إن تغيّر شيء (فيلزم إعادة التعريب)."""
    import shutil
    changed = wolf_images_drop(root)
    parked = _wolf_parked(root)
    if os.path.isdir(parked) and os.path.isfile(os.path.join(root, BACKUP_DIR, "Data.wolf")):
        shutil.rmtree(parked, ignore_errors=True)
        changed = True
    try:
        with open(os.path.join(root, BACKUP_DIR, "installed.json"), encoding="utf-8") as f:
            ours = {n.replace("\\", "/") for n in json.load(f)}
    except (OSError, ValueError):
        return changed
    loose = [it["rel"].replace("\\", "/") for m in patch_list(root) for it in m.get("files") or []]
    for stem in WOLF2_ARCS:
        out = os.path.join(root, "Data", stem)
        kept = next((a for a in (os.path.join(root, BACKUP_DIR, d, stem + ".wolf") for d in ("Data", "")) if os.path.isfile(a)), None)
        if not kept or "Data/" + stem not in ours or not os.path.isdir(out) or any(r.startswith("Data/%s/" % stem) for r in loose):
            continue
        try:
            names = list(dxa_read(kept, names_only=True) or ())
        except Exception as ex:  # noqa
            log("WOLF: تعذرت قراءة %s (%s)" % (os.path.basename(kept), ex))
            continue
        arc = os.path.join(root, os.path.relpath(kept, os.path.join(root, BACKUP_DIR)))
        if not os.path.exists(arc):
            os.replace(kept, arc)  # أولاً: اللعبة تقرأ الأرشيف قبل المجلد، فانقطاع هنا لا يعطلها
        for base in (out, os.path.join(root, BACKUP_DIR, "Data", stem)):
            for n in names:
                p = os.path.join(base, *n.split("/"))
                if os.path.isfile(p):
                    os.remove(p)
            for dp, _ds, _fs in os.walk(base, topdown=False):
                if not os.listdir(dp):
                    os.rmdir(dp)
        changed = True
    return changed


WOLF_LANG = 17  # مكان إعداد لغة النص في إعدادات Game.dat


def install_wolf_font(info, log=print):
    """يضع خطاً عربياً (باسم عائلة فريد) في مجلد اللعبة ومجلد Data، ويجعله كل خطوط Game.dat."""
    import struct
    root = info["root"]
    src, fam = _rgss_font(log)
    if not src:
        log("WOLF: تعذر تجهيز خط عربي")
        return False
    dsts = [os.path.join(root, WOLF_FONT_FILE), os.path.join(root, "Data", WOLF_FONT_FILE)]
    try:
        _ttf_rename(src, dsts[0], WOLF_FONT)
    except Exception as ex:  # noqa
        log("WOLF: تعذر تجهيز الخط (%s)" % ex)
        return False
    gd = os.path.join(root, "Data", "BasicData", "Game.dat")
    b = open(gd, "rb").read()
    if wolf_sjis(b):  # WOLF 2.x: الرموز المحجوزة في النص ← أشكال الحروف العربية في الخط نفسه
        if not _ensure_module("fontTools", "fonttools", log):
            log("WOLF 2: تعذر تجهيز fontTools لرسم الحروف العربية في الخط")
            return False
        with open(dsts[0], "rb") as fh:
            nf = font_alias_cps(fh.read(), s4_unicode_map())
        try:  # ما بقي يابانياً في اللعبة، والرموز (★ ■ ：): بلا أشكالها في الخط تظهر مربعات
            nf = font_add_missing(nf, _cached(WOLF_JA_FONT_URL, "MPLUS1p-Regular.ttf", log))
        except Exception as ex:  # noqa
            log("WOLF: تعذر إضافة الحروف اليابانية إلى الخط (%s) — ما لم يُترجم منها يظهر مربعات" % friendly_error(ex))
        with open(dsts[0], "wb") as o:
            o.write(nf)
        # لغة النص (الإعداد 17، والعدّ من صفر): 5 في Leanna الإنجليزية، فيرسم المحرك كل بايت وحده ويظهر نصف كل حرف: «xvルィ» مكان
        # «طيبة». جُرّبت القيم على محرك WOLF 2: بـ 0 و1 (Shift-JIS) يُرسم الرمز كاملاً، وبغيرهما ينكسر أو لا يظهر
        if _wu32(b, 0x0a) > WOLF_LANG and b[0x0e + WOLF_LANG] > 1:
            b = b[:0x0e + WOLF_LANG] + b"\x01" + b[0x0f + WOLF_LANG:]
    import shutil
    shutil.copyfile(dsts[0], dsts[1])
    _record_installed(root, [os.path.relpath(p, root) for p in dsts])
    q = 0x0a
    q += 4 + _wu32(b, q)
    ns = _wu32(b, q)
    q += 4
    slots = []
    for _ in range(ns):
        ln = _wu32(b, q)
        slots.append((q, ln, b[q + 4:q + 3 + ln].decode("cp932" if wolf_sjis(b) else "utf-8", "replace") if ln else ""))
        q += 4 + ln
    if ns < 7:
        log("WOLF: بنية Game.dat غير متوقعة — لم يُغيَّر الخط")
        return False
    enc = WOLF_FONT.encode("utf-8") + b"\0"
    parts, last, n = [], 0, 0
    for i, (p, ln, s) in enumerate(slots):
        if 3 <= i <= 6 and s and not WOLF_FILE_RE.search(s):  # الخط الأساسي والخطوط الفرعية
            parts += [b[last:p], struct.pack("<I", len(enc)), enc]
            last = p + 4 + ln
            n += 1
    parts.append(b[last:])
    nb = b"".join(parts)
    # بعد النصوص خانة بحجم الملف ناقص واحد (WOLF 2.2x، Imouto! Life): تُحدَّث وإلا رفضت اللعبة الملف
    # «Basic info data Game.dat is corrupted»
    # قريبة من الحجم لا مساوية له: ملف عُرّب قبل هذا الإصلاح كبر ولم تُحدَّث خانته (فيُصلح بإعادة التعريب)
    if q + 4 <= len(b) and abs(_wu32(b, q) - (len(b) - 1)) <= 256:
        nq = q + len(nb) - len(b)
        nb = nb[:nq] + struct.pack("<I", len(nb) - 1) + nb[nq + 4:]
    _backup_once(root, gd)
    with open(gd, "wb") as o:
        o.write(nb)
    log("WOLF: الخط العربي «%s» (من %s) صار خط اللعبة (%d خانة في Game.dat)" % (WOLF_FONT, fam, n))
    return True


