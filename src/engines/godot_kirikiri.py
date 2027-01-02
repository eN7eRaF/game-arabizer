# @arabizer-part indent=0
# ---------- Godot: أرشيف ‎.pck‎ (منفصل أو مدمج في الملف التنفيذي) ----------
GODOT_TEXT_EXT = (".json", ".csv", ".tscn", ".tres", ".dtl", ".dialogue")


def pck_open(path):
    """يقرأ فهرس الأرشيف: {start, ver, flags, files:[{path, off(مطلق), size, md5, flags}]}"""
    import struct
    with open(path, "rb") as fh:
        start = 0
        if fh.read(4) != b"GDPC":  # مدمج في آخر الملف التنفيذي: [pck][u64 الحجم]["GDPC"]
            fh.seek(-12, 2)
            size, magic = struct.unpack("<Q4s", fh.read(12))
            if magic != b"GDPC":
                raise ValueError("ليس أرشيف Godot")
            fh.seek(-12 - size, 2)
            start = fh.tell()
            if fh.read(4) != b"GDPC":
                raise ValueError("أرشيف Godot المدمج تالف")
        ver, major, minor, patch = struct.unpack("<IIII", fh.read(16))
        flags, base, diroff = 0, 0, None
        if ver >= 2:
            flags, base = struct.unpack("<IQ", fh.read(12))
            if ver >= 3:
                diroff = struct.unpack("<Q", fh.read(8))[0]
        fh.read(64)
        if flags & 1:
            raise ValueError("أرشيف Godot مشفّر (مفتاح خاص باللعبة)")
        if diroff is not None:
            fh.seek(start + diroff)
        n = struct.unpack("<I", fh.read(4))[0]
        files = []
        for _ in range(n):
            ln = struct.unpack("<I", fh.read(4))[0]
            p = fh.read(ln).rstrip(b"\x00").decode("utf-8", "replace")
            off, size = struct.unpack("<QQ", fh.read(16))
            md5 = fh.read(16)
            ff = struct.unpack("<I", fh.read(4))[0] if ver >= 2 else 0
            absoff = start + (base + off if ver >= 2 else off)
            files.append({"path": p, "off": absoff, "size": size, "md5": md5, "flags": ff})
    return {"start": start, "ver": ver, "gv": (major, minor, patch), "flags": flags, "files": files}


def pck_read(path, ent):
    with open(path, "rb") as fh:
        fh.seek(ent["off"])
        return fh.read(ent["size"])


def pck_rewrite(path, repl, log=print):
    """يعيد بناء الأرشيف بنفس صيغته مع استبدال ملفات: repl = {res://المسار: بايتات}."""
    import hashlib
    import struct
    info = pck_open(path)
    ver, start = info["ver"], info["start"]
    ents = info["files"]
    tmp = path + ".arabizer_tmp"

    def enc_path(p):
        b = p.encode("utf-8")
        pad = (4 - len(b) % 4) % 4
        return struct.pack("<I", len(b) + pad) + b + b"\x00" * pad
    with open(path, "rb") as src, open(tmp, "wb") as o:
        if start:  # ملف تنفيذي: ننسخ الجزء التنفيذي كما هو
            src.seek(0)
            left = start
            while left:
                b = src.read(min(left, 1 << 20))
                o.write(b)
                left -= len(b)
        p0 = o.tell()

        def datum(e):
            if e["path"] in repl:
                return repl[e["path"]]
            src.seek(e["off"])
            return src.read(e["size"])
        gv = info["gv"]
        head = b"GDPC" + struct.pack("<IIII", ver, *gv)
        dirb = b""
        if ver == 1:
            hdr_len = len(head) + 64 + 4
            dir_len = sum(len(enc_path(e["path"])) + 16 + 16 for e in ents)
            off = hdr_len + dir_len
            meta, blobs = [], []
            for e in ents:
                d = datum(e)
                meta.append((e, off, d))
                off += len(d)
            o.write(head + b"\x00" * 64 + struct.pack("<I", len(ents)))
            for e, off2, d in meta:
                o.write(enc_path(e["path"]) + struct.pack("<QQ", off2, len(d)) + hashlib.md5(d).digest())
            for e, off2, d in meta:
                o.write(d)
        else:
            flags = (info["flags"] & ~1) | 2  # PACK_REL_FILEBASE
            ent_len = sum(len(enc_path(e["path"])) + 16 + 16 + 4 for e in ents)
            fixed = len(head) + 4 + 8 + (8 if ver >= 3 else 0) + 64
            base = fixed + (0 if ver >= 3 else 4 + ent_len)
            base += (32 - base % 32) % 32
            rel, metas = 0, []
            for e in ents:
                d = datum(e)
                metas.append((e, rel, d))
                rel += len(d) + ((32 - len(d) % 32) % 32)
            diroff = base + rel if ver >= 3 else None
            o.write(head + struct.pack("<IQ", flags, base))
            if ver >= 3:
                o.write(struct.pack("<Q", diroff))
            o.write(b"\x00" * 64)
            for e, r, d in metas:
                dirb += enc_path(e["path"]) + struct.pack("<QQ", r, len(d)) + hashlib.md5(d).digest() + \
                    struct.pack("<I", e["flags"] & ~1)
            if ver < 3:
                o.write(struct.pack("<I", len(ents)) + dirb)
            o.write(b"\x00" * (p0 + base - o.tell()))
            for e, r, d in metas:
                o.write(d + b"\x00" * ((32 - len(d) % 32) % 32))
            if ver >= 3:
                o.write(struct.pack("<I", len(ents)) + dirb)
        if start:
            size = o.tell() - p0
            o.write(struct.pack("<Q", size) + b"GDPC")
    os.replace(tmp, path)
    log("حُدّث أرشيف Godot %s (%d ملف)" % (os.path.basename(path), len(repl)))


def detect_godot_pck(f, names):
    cands = [os.path.join(f, n) for n in names if n.lower().endswith(".pck")]
    cands += [os.path.join(f, n) for n in names if n.lower().endswith((".exe", ".x86_64", ".64")) and
              os.path.getsize(os.path.join(f, n)) > 1 << 20]
    for n in names:
        if n.endswith(".app"):
            res = os.path.join(f, n, "Contents", "Resources")
            if os.path.isdir(res):
                cands += [os.path.join(res, x) for x in os.listdir(res) if x.lower().endswith(".pck")]
    for pk in cands:
        try:
            info = pck_open(pk)
        except Exception as ex:  # noqa
            if "مشفّر" in str(ex):
                return {"engine": "godot4", "label": ENGINE_PRESETS["godot4"][0], "root": f, "files": [], "gd_pck": pk,
                        "note": "أرشيف هذه اللعبة مشفّر بمفتاح خاص بها، فلا يمكن تعريب ملفاتها؛ تُترجم نصوصها أثناء اللعب."}
            continue
        txt = [e for e in info["files"] if e["path"].lower().endswith(GODOT_TEXT_EXT)
               and not e["path"].startswith(("res://.godot/", "res://addons/", ".godot/", "addons/"))]
        eng = "godot3" if info["gv"][0] == 3 else "godot4"
        if not txt:
            has_tr = any(e["path"].lower().endswith(".translation") for e in info["files"])
            return {"engine": eng, "label": ENGINE_PRESETS[eng][0], "root": f, "files": [], "gd_pck": pk,
                    "note": ("نصوص اللعبة في ملف ترجمة Godot مضغوط (‎.translation‎): تُعرَّب أثناء اللعب — "
                             "شغّلها والبرنامج مفتوح، فتُترجم حواراتها وقوائمها كلها في الخلفية من أول تشغيل."
                             if has_tr else
                             "لم أجد نصوصاً قابلة للتعريب داخل أرشيف اللعبة (نصوصها مخزنة بصيغة ثنائية مضغوطة).")}
        work = os.path.join(f, "_arabizer_work", "godot")
        rels = {e["path"]: e for e in txt}

        def loc(p):
            return os.path.join(work, *p.replace("res://", "").split("/"))
        return {"engine": eng, "label": ENGINE_PRESETS[eng][0] + " (‎.pck‎)", "root": f,
                "files": [loc(p) for p in sorted(rels)] + [pk], "note": "",
                "pck": pk, "gd_pck": pk, "pck_files": sorted(rels), "work": work}
    return None


# ---------- Kirikiri: أرشيف ‎.xp3‎ (قراءة، وكتابة أرشيف ترقيع ‎patch.xp3‎) ----------
XP3_MAGIC = b"XP3\r\n \n\x1a\x8b\x67\x01"


def xp3_list(path):
    """يعيد قائمة ملفات الأرشيف: [{name, segs:[(flags, off, orig, packed)], enc}]."""
    import struct
    import zlib
    with open(path, "rb") as fh:
        if fh.read(11) != XP3_MAGIC:
            raise ValueError("ليس أرشيف XP3")
        off = struct.unpack("<Q", fh.read(8))[0]
        if off == 0x17:  # صيغة Kirikiri Z: رأس إضافي
            fh.seek(0x17)
            fh.read(1 + 8)
            off = struct.unpack("<Q", fh.read(8))[0]
        while True:
            fh.seek(off)
            flag = fh.read(1)[0]
            if flag & 0x07 == 1:
                packed, orig = struct.unpack("<QQ", fh.read(16))
                idx = zlib.decompress(fh.read(packed))
            else:
                size = struct.unpack("<Q", fh.read(8))[0]
                idx = fh.read(size)
            if flag & 0x80:  # فهرس مؤجل (نادر)
                off = struct.unpack("<Q", idx[:8])[0]
                continue
            break
    out, p = [], 0
    while p + 12 <= len(idx):
        tag = idx[p:p + 4]
        size = struct.unpack("<Q", idx[p + 4:p + 12])[0]
        body = idx[p + 12:p + 12 + size]
        p += 12 + size
        if tag != b"File":
            continue
        ent = {"name": None, "segs": [], "enc": False}
        q = 0
        while q + 12 <= len(body):
            t2 = body[q:q + 4]
            s2 = struct.unpack("<Q", body[q + 4:q + 12])[0]
            b2 = body[q + 12:q + 12 + s2]
            q += 12 + s2
            if t2 == b"info":
                fl = struct.unpack("<I", b2[:4])[0]
                nl = struct.unpack("<H", b2[20:22])[0]
                ent["name"] = b2[22:22 + nl * 2].decode("utf-16-le", "replace")
                ent["enc"] = bool(fl & 0x80000000)
            elif t2 == b"segm":
                for k in range(0, len(b2) - 27, 28):
                    ent["segs"].append(struct.unpack("<IQQQ", b2[k:k + 28]))
        if ent["name"]:
            out.append(ent)
    return out


def xp3_read(path, ent):
    import zlib
    parts = []
    with open(path, "rb") as fh:
        for fl, off, orig, packed in ent["segs"]:
            fh.seek(off)
            b = fh.read(packed)
            parts.append(zlib.decompress(b) if fl & 0x07 == 1 else b)
    return b"".join(parts)


def xp3_write(path, files):
    """أرشيف XP3 بسيط (غير مضغوط البيانات، فهرس مضغوط) يقرؤه كل إصدارات Kirikiri."""
    import struct
    import zlib
    tmp = path + ".tmp"
    with open(tmp, "wb") as o:
        o.write(XP3_MAGIC + struct.pack("<Q", 0))
        index = b""
        for name, data in files.items():
            off = o.tell()
            o.write(data)
            nm = name.encode("utf-16-le")
            info = struct.pack("<IQQH", 0, len(data), len(data), len(name)) + nm
            segm = struct.pack("<IQQQ", 0, off, len(data), len(data))
            adlr = struct.pack("<I", zlib.adler32(data) & 0xFFFFFFFF)
            body = (b"info" + struct.pack("<Q", len(info)) + info + b"segm" + struct.pack("<Q", len(segm)) + segm +
                    b"adlr" + struct.pack("<Q", len(adlr)) + adlr)
            index += b"File" + struct.pack("<Q", len(body)) + body
        ioff = o.tell()
        z = zlib.compress(index, 9)
        o.write(b"\x01" + struct.pack("<QQ", len(z), len(index)) + z)
        o.seek(11)
        o.write(struct.pack("<Q", ioff))
    os.replace(tmp, path)


def _kag_decode(raw):
    """نصوص KAG: UTF-16 (BOM) أو UTF-8 أو Shift-JIS (الأكثر في الألعاب اليابانية)."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp932", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


KAG_PATCH = "patch_arabizer.xp3"


def detect_kirikiri(f, names):
    """Kirikiri 2 / Z (نظام KAG): نصوص ‎*.ks‎ داخل ‎data.xp3‎ (أو أرشيفات ترقيع) أو في مجلد data مفكوك."""
    if os.path.isdir(os.path.join(f, "tyrano")):
        return None
    xp3s = [n for n in names if n.lower().endswith(".xp3") and n != KAG_PATCH]
    loose_dir = os.path.join(f, "data")
    has_loose = os.path.isfile(os.path.join(loose_dir, "startup.tjs")) or os.path.isfile(
        os.path.join(loose_dir, "system", "Config.tjs")) and not xp3s
    if not xp3s and not has_loose:
        return None
    work = os.path.join(f, "_arabizer_work", "kag")
    if not xp3s:
        ks = _walk_files(loose_dir, {".ks"})
        if not ks:
            return None
        return {"engine": "kirikiri", "label": ENGINE_PRESETS["kirikiri"][0], "root": f, "files": [], "note": "",
                "kag_loose": loose_dir, "kag_src": {os.path.relpath(p, loose_dir).replace(os.sep, "/"): (None, p)
                                                     for p in ks}, "work": work,
                "files_pending": True}

    def prio(n):  # data.xp3 أولاً ثم patch.xp3 ثم patch2.xp3 … (الأحدث يغلب)
        low = n.lower()
        if low == "data.xp3":
            return (0, 0)
        m = re.match(r"patch(\d*)\.xp3$", low)
        return (2, int(m.group(1) or 1)) if m else (1, 0)
    src, enc = {}, 0
    for n in sorted(xp3s, key=prio):
        try:
            for e in xp3_list(os.path.join(f, n)):
                if e["name"].lower().endswith(".ks"):
                    if e["enc"]:
                        enc += 1
                        continue
                    src[e["name"].replace("\\", "/")] = (os.path.join(f, n), e)
        except Exception:  # noqa
            continue
    if not src:
        note = ("نصوص هذه اللعبة مشفّرة داخل أرشيف ‎.xp3‎ بتشفير خاص بالناشر، فلا يمكن تعريبها تلقائياً."
                if enc else "لم أجد نصوص KAG ‎(.ks)‎ داخل أرشيفات اللعبة.")
        return {"engine": "kirikiri", "label": ENGINE_PRESETS["kirikiri"][0], "root": f, "files": [], "note": note}
    return {"engine": "kirikiri", "label": ENGINE_PRESETS["kirikiri"][0], "root": f,
            "files": [os.path.join(work, *k.split("/")) for k in sorted(src)], "note": "",
            "kag_src": {k: (v[0], v[1]) for k, v in src.items()}, "work": work}


def engine_pre_prepare(info, log=print):
    """تجهيز خاص قبل النسخ الاحتياطي: فك أرشيف RGSS، واستخراج نصوص Tyrano من app.asar."""
    root = info["root"]
    arch = info.get("archive")
    if arch and os.path.isfile(arch):
        before = set(os.listdir(root))
        written = rgss_extract(arch, root, only_missing=True, log=log)
        newtop = [n for n in os.listdir(root) if n not in before]
        inner = [w for w in written if w.split(os.sep)[0] not in newtop]
        _record_installed(root, newtop + inner)
        bdst = os.path.join(root, BACKUP_DIR, os.path.relpath(arch, root))
        os.makedirs(os.path.dirname(bdst), exist_ok=True)
        if not os.path.exists(bdst):
            os.replace(arch, bdst)  # الأصل محفوظ؛ اللعبة تقرأ الآن الملفات المفكوكة
        else:
            os.remove(arch)
        info["files"] = [p for p in info["files"] if p != arch]
        info.pop("archive", None)
    if info.get("ue_pak") and os.path.isfile(info["ue_pak"]):  # Unreal: نستخرج ملفات locres
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
        pinfo = pak_open(info["ue_pak"])
        for n in info["ue_locres"]:
            dst = os.path.join(work, *n.split("/"))
            if not os.path.exists(dst) or os.path.getsize(dst) == 0:  # ملف فارغ من محاولة فشلت سابقاً
                data = pak_read(info["ue_pak"], pinfo, pinfo["files"][n])  # نقرأ أولاً: لا نترك ملفاً فارغاً
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst + ".tmp", "wb") as o:
                    o.write(data)
                os.replace(dst + ".tmp", dst)
    if info.get("pck") and os.path.isfile(info["pck"]):  # Godot: نستخرج ملفات النصوص من الأرشيف
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
        # الأرشيف الأصلي (النسخة الاحتياطية) لا المعرّب: ملف عمل فيه عربي بقي من تعريب سابق يُستخرج من جديد
        # (Sentry APP-C: «تحديث التعريب» في My Shrine Maiden Sister قرأ ملفات مترجمة فلم يجد نصوصاً)
        bpk = os.path.join(root, BACKUP_DIR, os.path.relpath(info["pck"], root))
        src_pk = bpk if os.path.isfile(bpk) else info["pck"]
        idx = None
        for p in info["pck_files"]:
            dst = os.path.join(work, *p.replace("res://", "").split("/"))
            if os.path.exists(dst) and not _has_arabic_file(dst):
                continue
            if idx is None:
                idx = {e["path"]: e for e in pck_open(src_pk)["files"]}
            if p in idx:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as o:
                    o.write(pck_read(src_pk, idx[p]))
    if info.get("engine") == "wolf":  # WOLF 2.x: أرشيفا النصوص يُفكان أولاً (والنسخة الاحتياطية بعدها)
        try:
            wolf_unpark(root)
            wolf2_unpack(root, log)
        except Exception as ex:  # noqa
            log("WOLF 2: %s" % friendly_error(ex))
        try:
            have = set(info["files"])
            info["files"] = list(info["files"]) + [p for p in wolf_image_files(root, log) if p not in have]
        except Exception as ex:  # noqa — الصور زيادة: تعذرها لا يوقف تعريب النصوص
            log("WOLF: تعذر تعريب كتابة الصور (%s)" % friendly_error(ex))
    if info.get("artemis_src"):  # Artemis: نصوص القصة من أرشيفات root.pfs إلى مجلد عمل
        artemis_prepare(info, log)
    if info.get("kag_src"):  # Kirikiri: نستخرج النصوص بترميز UTF-8 إلى مجلد عمل
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(os.path.dirname(work), root)])
        files = []
        for k, (arch, ent) in sorted(info["kag_src"].items()):
            dst = os.path.join(work, *k.split("/"))
            files.append(dst)
            if not os.path.exists(dst):
                raw = xp3_read(arch, ent) if arch else open(ent, "rb").read()
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w", encoding="utf-8-sig", newline="") as o:
                    o.write(_kag_decode(raw))
        info["files"] = files
        log("Kirikiri: استُخرج %d ملف نصوص" % len(files))
    if info.get("jar") and info.get("jar_text"):  # Java / libGDX: النصوص من داخل ‎.jar‎ إلى مجلد عمل
        java_tr_prepare(info, log)
    if info.get("asar") and os.path.isfile(info["asar"]):
        work = info["work"]
        if not os.path.isdir(work):
            _record_installed(root, [os.path.relpath(work, root)])
        for k in info["asar_ks"]:
            dst = os.path.join(work, *k.split("/"))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as o:
                    o.write(asar_read(info["asar"], k))


def engine_post_finish(info, log=print):
    if info.get("engine") == "libgdx" and info.get("jar"):
        java_tr_finish(info, log)
    if info.get("engine") == "rgss":
        install_rgss_font(info, log)
    if info.get("engine") == "system4" and info.get("s4_fonts"):
        install_system4_font(info, log)
    if info.get("engine") == "electron" and info.get("electron_css"):
        install_electron_css(info, log)
    if info.get("engine") == "pgmmv":
        try:
            install_pgmmv_fonts(info, log)
        except Exception as ex:  # noqa
            log("Pixel Game Maker MV: تعذر تجهيز الخطوط: %s" % friendly_error(ex))
    if info.get("engine") == "wolf":
        try:
            wolf_unshadow(info["root"], log)
        except OSError as ex:
            log("WOLF: تعذر نقل أرشيفات البيانات: %s — احذف Data/BasicData.wolf و Data/MapData.wolf يدوياً" % ex)
        try:
            install_wolf_font(info, log)
        except Exception as ex:  # noqa
            log("WOLF: تعذر تغيير الخط: %s" % friendly_error(ex))
        try:  # بعد الخط: Game.dat المعدّل يدخل الأرشيف أيضاً، ثم يُبعد المجلد المفكوك عن طريق اللعبة
            wolf_repack(info["root"], log)
            wolf_park(info["root"], log)
        except Exception as ex:  # noqa
            log("WOLF: تعذر كتابة Data.wolf المعرّب: %s" % friendly_error(ex))
    if info.get("ue_pak"):  # Unreal: أرشيف ترقيع ‎*_P.pak‎ يُحمَّل فوق الأصل (الأصل لا يُلمس)
        files = {}
        for n in info["ue_locres"]:
            fp = os.path.join(info["work"], *n.split("/"))
            if os.path.isfile(fp):
                files[n] = open(fp, "rb").read()
        if files:
            try:  # خطوط اللعبة بلا عربية (القوائم تظهر فارغة) ← نسخ منها فيها العربية داخل أرشيف الترقيع نفسه
                files.update(ue_font_patches(info, log))
            except Exception as ex:  # noqa
                log("Unreal: تعذر تجهيز الخطوط العربية: %s" % friendly_error(ex))
            target = os.path.join(os.path.dirname(info["ue_pak"]), UE_PATCH)
            pak_write(target, info.get("ue_mount") or "../../../", files)
            _record_installed(info["root"], [os.path.relpath(target, info["root"])])
            log("Unreal: كُتب أرشيف الترقيع %s (%d ملف)" % (UE_PATCH, len(files)))
    if info.get("pck") and os.path.isfile(info["pck"]):
        repl = {}
        for p in info["pck_files"]:
            fp = os.path.join(info["work"], *p.replace("res://", "").split("/"))
            if os.path.isfile(fp):
                repl[p] = open(fp, "rb").read()
        if repl:
            pck_rewrite(info["pck"], repl, log)
    if info.get("artemis_src") and info.get("work"):
        artemis_finish(info, log)
    if info.get("kag_src") and info.get("work"):
        # Kirikiri يقرأ أرشيفات الترقيع تلقائياً: نضع النصوص المعرّبة في أرشيف خاص بنا (UTF-16 كما يحب المحرك)
        root, work = info["root"], info["work"]
        files = {}
        for k in info["kag_src"]:
            p = os.path.join(work, *k.split("/"))
            if os.path.isfile(p):
                txt = open(p, encoding="utf-8-sig").read()
                files[k] = b"\xff\xfe" + txt.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le")
        if info.get("kag_loose"):
            for k, data in files.items():  # لعبة مفكوكة: نكتب فوق الملفات نفسها (الأصل في النسخة الاحتياطية)
                dst = os.path.join(info["kag_loose"], *k.split("/"))
                bdst = os.path.join(root, BACKUP_DIR, os.path.relpath(dst, root))
                if not os.path.exists(bdst):
                    os.makedirs(os.path.dirname(bdst), exist_ok=True)
                    import shutil
                    shutil.copy2(dst, bdst)
                with open(dst, "wb") as o:
                    o.write(data)
        elif files:
            # Kirikiri يحمّل patch.xp3 ثم patch2.xp3 …: نأخذ أول اسم بعد آخر ترقيع موجود
            names = os.listdir(root)
            used = [int(m.group(1) or 1) for m in (re.match(r"patch(\d*)\.xp3$", n.lower()) for n in names) if m]
            nxt = max(used + [0]) + 1
            target = os.path.join(root, "patch.xp3" if nxt == 1 else "patch%d.xp3" % nxt)
            old = info.get("kag_patch_name")
            prev = os.path.join(root, BACKUP_DIR, "kag_patch.txt")
            try:
                old = old or open(prev, encoding="utf-8").read().strip()
            except OSError:
                pass
            if old and os.path.isfile(os.path.join(root, old)):
                target = os.path.join(root, old)  # نحدّث أرشيفنا السابق بدل إنشاء جديد
            xp3_write(target, files)
            rel = os.path.basename(target)
            os.makedirs(os.path.join(root, BACKUP_DIR), exist_ok=True)
            open(prev, "w", encoding="utf-8").write(rel)
            _record_installed(root, [rel])
            log("Kirikiri: كُتب أرشيف الترقيع %s (%d ملف)" % (rel, len(files)))
    if info.get("asar") and os.path.isfile(info["asar"]):
        repl = {}
        for k in info["asar_ks"]:
            p = os.path.join(info["work"], *k.split("/"))
            if os.path.isfile(p):
                repl[k] = open(p, "rb").read()
        if repl:
            asar_replace(info["asar"], repl, log)


def _original_from_engine(info, rel, b, skipped, log):
    """الملف (ونسخته الاحتياطية) معرّبان: الأصل من مصدر المحرك نفسه إن وُجد (أرشيف WOLF المحفوظ). يعيد True إن كتبه.
    وإن لم يوجد والملف مؤكد أنه من كتابتنا (رموز محجوزة لا تكون في ملف أصلي): يُسجَّل في skipped ولا يُترجم ثانية،
    فترجمة ملف معرّب تنتج هذياناً. العربي UTF-8 قد يكون من اللعبة نفسها (اسم لغة في قائمتها)، فيبقى كما كان."""
    data = wolf_original_bytes(info["root"], rel) if info.get("engine") == "wolf" else None
    if data is not None:
        os.makedirs(os.path.dirname(b), exist_ok=True)
        with open(b + ".tmp", "wb") as o:
            o.write(data)
        os.replace(b + ".tmp", b)
        log("أصل %s أُعيد من أرشيف اللعبة (نسخته المحفوظة كانت معرّبة)" % rel)
        return True
    src = b if os.path.isfile(b) else os.path.join(info["root"], rel)
    try:
        with open(src, "rb") as fh:
            sure = s4_has_arabic(fh.read())
    except OSError:
        sure = False
    if sure:
        skipped.add(rel)
        log("⚠ %s معرّب ولا أصل له في ملفات اللعبة: تُرك كما هو ولم يُترجم مرة ثانية" % rel)
    return False


def prepare_in_place(info, log=print):
    """ينسخ الأصول إلى مجلد احتياطي ويجهّز مشروعاً يكتب فوق ملفات اللعبة."""
    engine_pre_prepare(info, log)
    root = info["root"]
    bdir = os.path.join(root, BACKUP_DIR)
    proj = Project()
    import shutil
    orig_left_recover(root)  # تبديل لغة قديم ترك الملفات ناقصة: تُكمَل قبل أن يُبنى عليها
    skipped = set()  # ملفات معرّبة بلا أصل: لا تُترجم مرة ثانية
    # النسخ الاحتياطية كلها أولاً ثم الاستخراج: معرّفات JSON تُعرف من ملفات المجلد معاً، وأول ملف وحده لا يكفي
    # (My Shrine Maiden Sister: «f» في ملف قصير لم يُعرف رمزاً فأُرسلت تعابير الوجه للترجمة)
    for p in info["files"]:
        rel = os.path.relpath(p, root)
        b = os.path.join(bdir, rel)
        if not os.path.exists(b):
            os.makedirs(os.path.dirname(b), exist_ok=True)
            src = _clean_original(root, rel, p) or p  # الأصل الحقيقي إن وُجد من إزالة سابقة
            if not _has_arabic_file(src) or not _original_from_engine(info, rel, b, skipped, log):
                if rel not in skipped:
                    shutil.copy2(src, b)
        elif os.path.getsize(p) < 32 << 20 and _has_arabic_file(b):
            if not _has_arabic_file(p):
                shutil.copy2(p, b)  # نسخة احتياطية أُخذت من ملف معرّب، والملف نفسه صار أصلياً (استُخرج من جديد)
            else:
                _original_from_engine(info, rel, b, skipped, log)
    for p in info["files"]:
        rel = os.path.relpath(p, root)
        b = os.path.join(bdir, rel)
        if not os.path.exists(b) or rel in skipped:
            continue
        h = WolfImageHandler() if info.get("engine") == "wolf" and b.lower().endswith((".wolf", ".png")) else handler_for(b)
        if not h:
            continue
        try:
            entries = h.extract(b)
        except Exception as e:  # noqa
            log("تخطي %s: %s" % (rel, e))
            continue
        if entries:
            proj.files.append({"path": b, "root": bdir, "handler": h, "entries": entries, "out": p})
    mem = os.path.join(bdir, "memory.json")
    if os.path.exists(mem):
        proj.load_memory(mem)
    return proj


def finish_in_place(info, proj, mode, wrap=0, strip_harakat=False, log=print):
    n = proj.export(None, mode, wrap, strip_harakat, log=log)
    proj.save_memory(os.path.join(info["root"], BACKUP_DIR, "memory.json"))
    if info["engine"] in ("choicescript", "inkweb"):
        idx = _cs_index(info) if info["engine"] == "choicescript" else \
            os.path.join(info.get("web_dir") or info["root"], "index.html")
        if idx and os.path.isfile(idx):
            web_rtl_inject(idx, info["root"], log)
    if info["engine"] == "rpgmaker" and info.get("data_dir"):
        for _dd in info.get("data_dirs") or [info["data_dir"]]:
            install_rpgmaker_font(_dd, info["root"], log)
            if load_cfg().get("live_rpgm", True):
                install_rpgm_live(os.path.dirname(_dd), info["root"], mode, wrap, log)
    engine_post_finish(info, log)
    if info.get("engine") in LIVE_ENGINES:
        install_engine_live(info, log)
    if info.get("engine") == "wolf":
        wolf_live_refresh(info["root"])
    return n


def _old_backup(root):
    """أحدث نسخة احتياطية مستعادة سابقاً (_arabizer_backup_restored_*) أو None."""
    import glob
    c = [d for d in glob.glob(os.path.join(root, BACKUP_DIR + "_restored_*")) if os.path.isdir(d)]
    return max(c, key=lambda d: int(re.sub(r"\D", "", d.rsplit("_", 1)[-1]) or 0)) if c else None


_AR_FILE_RE = re.compile(rb"[\xd8-\xdb][\x80-\xbf]|\xef(?:\xad[\x90-\xbf]|[\xae-\xb7][\x80-\xbf]|\xb9[\xb0-\xbf]|\xba[\x80-\xbf]|\xbb[\x80-\xbc])|\\u(?:06[0-9a-fA-F]{2}|[fF][bBcCdD][0-9a-fA-F]{2}|[fF][eE][7-9a-eA-E][0-9a-fA-F])")


_AR_RUN_RE = re.compile(rb"(?:[\xd8-\xdb][\x80-\xbf]){4}|(?:\xef(?:\xad[\x90-\xbf]|[\xae-\xb7][\x80-\xbf]|"
                        rb"\xb9[\xb0-\xbf]|\xba[\x80-\xbf]|\xbb[\x80-\xbc])){3}")


def _unity_bundle_has_arabic(path):
    """نص عربي داخل حزمة UnityFS بعد فك ضغطها (4 حروف متتالية على الأقل، لا بايتات عشوائية)."""
    b = None
    try:
        b = UFBundle(path)
        prev = b""
        for i in range(len(b.blocks)):
            data = b._block(i)
            b._cache.clear()
            if _AR_RUN_RE.search(prev + data[:64]) or _AR_RUN_RE.search(data):
                return True
            prev = data[-16:]
        return False
    except Exception:  # noqa
        return False
    finally:
        if b is not None:
            b.close()


_AR_FILE_MEMO = {}


def _has_arabic_file(path):
    try:
        st = os.stat(path)
        key = (path, st.st_size, st.st_mtime_ns)
    except OSError:
        return False
    if key not in _AR_FILE_MEMO:
        _AR_FILE_MEMO[key] = _has_arabic_file_scan(path)
    return _AR_FILE_MEMO[key]


def _has_arabic_file_scan(path):
    """هل في الملف نص عربي (حروف عادية أو أشكال العرض أو \\u06xx)؟"""
    low = path.lower()
    if low.endswith((".rxdata", ".rvdata", ".rvdata2")):
        try:
            data = marshal_load(open(path, "rb").read())
            return any(has_arabic(s.text()) for s in RgssHandler()._strs(data))  # noqa (رسائل أو نصوص)
        except Exception:  # noqa
            return False
    if low.endswith(".asar"):
        try:
            return any(_AR_FILE_RE.search(asar_read(path, k)) for k in asar_files(path) if k.endswith(".ks"))
        except Exception:  # noqa
            return False
    try:
        with open(path, "rb") as fh:
            head = fh.read(8)
    except OSError:
        return False
    if head.startswith(b"UnityFS"):
        # حزمة Unity مضغوطة (بلا امتداد غالباً: battle، common في Digimon Survive): البايتات المضغوطة تشبه
        # العربي صدفةً، فكانت كل النسخ الاحتياطية تُعدّ «معرّبة» ويُقرأ الملف المعرّب بدل الأصل
        return _unity_bundle_has_arabic(path)
    if low.endswith((".assets", ".bundle", ".unity3d", ".ress", ".resource")) or \
            re.fullmatch(r"level\d+|globalgamemanagers|maindata", os.path.basename(low)):
        return False  # ملفات Unity ثنائية: أي بايتات عشوائية قد تشبه العربي
    if low.endswith((".dat", ".mps")):  # WOLF 2.x: العربي رموز Shift-JIS محجوزة، لا UTF-8
        try:
            with open(path, "rb") as fh:
                b = fh.read()
        except OSError:
            return False
        if b[:6] == WOLF_MAGIC or b[10:16] == b"WOLFM\0" or low.endswith(".mps"):
            return s4_has_arabic(b) or bool(_AR_FILE_RE.search(b))
    if low.endswith(".wolf"):
        return wolf_archive_arabized(path)
    if low.endswith(".png"):
        with open(path, "rb") as fh:
            return _wolf_img_marked(fh.read(4096))
    if low.endswith((".rgssad", ".rgss2a", ".rgss3a", ".png", ".jpg", ".ogg", ".m4a", ".mp3", ".wav", ".webm",
                     ".mp4", ".ttf", ".otf", ".dll", ".exe", ".pck", ".pak", ".ain", ".fnl", ".afa")):
        return False
    try:
        with open(path, "rb") as fh:
            return bool(_AR_FILE_RE.search(fh.read()))
    except OSError:
        return False


def _walk_backup_files(d):
    for r, _, names in os.walk(d):
        for nm in names:
            if not (r == d and nm in ("memory.json", "installed.json", "unity_assets.json", "unity_assets_summary.txt", "unity_assets_apply.log",
                                  "unity_scan_cache.json", "fingerprint.json")):
                yield os.path.join(r, nm)


def _backup_dirs(root):
    """كل النسخ الاحتياطية: الحالية أولاً ثم المستعادة من الأحدث للأقدم."""
    import glob
    out = []
    b = os.path.join(root, BACKUP_DIR)
    if os.path.isdir(b):
        out.append(b)
    old = [d for d in glob.glob(os.path.join(root, BACKUP_DIR + "_restored_*")) if os.path.isdir(d)]
    old.sort(key=lambda d: int(re.sub(r"\D", "", d.rsplit("_", 1)[-1]) or 0), reverse=True)
    return out + old


def _clean_original(root, rel, fallback=None):
    """أنظف نسخة أصلية للملف: أول نسخة احتياطية بلا عربي، وإلا الأقدم، وإلا fallback."""
    cands = [os.path.join(d, rel) for d in _backup_dirs(root)]
    cands = [c for c in cands if os.path.isfile(c)]
    if fallback and os.path.isfile(fallback):
        cands.append(fallback)
    if not cands:
        return None
    # الأخير يُعاد على أي حال: لا داعي لفحصه (كان يفك كل حزم Unity مرتين في كل تحديث: Digimon 6 آلاف ملف)
    for c in cands[:-1]:
        if not _has_arabic_file(c):
            return c
    return cands[-1]


class RestoreBlocked(PermissionError):
    """النظام يمنع الكتابة في ملفات اللعبة: يُرفع قبل تغيير أي ملف، فلا تبقى اللعبة نصفها أصلي ونصفها معرّب."""
    def __init__(self, path):
        self.mac_app = sys.platform == "darwin" and ".app/Contents/" in path
        super().__init__("النظام منع تعديل ملفات اللعبة، فلم يتغير فيها شيء:\n%s\n\n%s" % (path, (
            "افتح «إعدادات النظام ← الخصوصية والأمن ← إدارة التطبيقات» وفعّل «Game Arabizer»، ثم أعد المحاولة."
            if self.mac_app else "أغلق اللعبة وتأكد أن ملفاتها ليست للقراءة فقط، ثم أعد المحاولة.")))


def _check_writable(paths):
    for p in paths:
        try:
            with open(p, "r+b"):  # فتح للكتابة بلا تغيير المحتوى ولا تاريخ التعديل
                pass
        except PermissionError:
            raise RestoreBlocked(p) from None
        except OSError:
            pass  # غير موجود: يُنشأ عند الاسترجاع


def _restore_one(root):
    import shutil
    dirs = _backup_dirs(root)
    if not dirs:
        return 0
    bdir = os.path.join(root, BACKUP_DIR)
    if not os.path.isdir(bdir):
        bdir = dirs[0]
    rels = []
    for d in dirs:
        for r, _, names in os.walk(d):
            for nm in names:
                if r == d and nm in ("memory.json", "installed.json", "unity_assets.json", "unity_assets_summary.txt", "unity_assets_apply.log",
                                  "unity_scan_cache.json", "system4_fonts.json", "fingerprint.json"):
                    continue
                rels.append(os.path.relpath(os.path.join(r, nm), d))
    first = set()
    if os.path.isdir(os.path.join(root, BACKUP_DIR)):
        first = set(rels[:sum(1 for _ in _walk_backup_files(dirs[0]))])
    n = 0
    lines = ["%s  restore %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), root)]
    lines += ["  backup: %s (%d files)" % (os.path.basename(d), sum(1 for _ in _walk_backup_files(d))) for d in dirs]
    for rel in dict.fromkeys(rels):
        b = _clean_original(root, rel)
        dst = os.path.join(root, rel)
        if not b or (first and rel not in first and not os.path.exists(dst)):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(b, dst)  # تاريخ تعديل جديد ليعيد Ren'Py ترجمة السكربت
        if dst.endswith(".rpy") and os.path.exists(dst + "c"):
            os.remove(dst + "c")
        n += 1
        dirty = _has_arabic_file(dst)
        if dirty:
            RESTORE_DIRTY.append(rel)
        lines.append("  %s <- %s%s" % (rel, os.path.relpath(b, root).split(os.sep)[0], "  [ARABIC!]" if dirty else ""))
    try:
        os.makedirs(os.path.join(CACHE_DIR, "logs"), exist_ok=True)
        with open(os.path.join(CACHE_DIR, "logs", "restore.log"), "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except Exception:  # noqa
        pass
    inst = os.path.join(bdir, "installed.json")
    if os.path.exists(inst):
        try:
            for rel in json.load(open(inst, encoding="utf-8")):
                p = os.path.join(root, rel)
                if os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
                elif os.path.exists(p):
                    os.remove(p)
            os.remove(inst)
        except Exception:  # noqa
            pass
    # بقايا الإصدارات السابقة
    for r, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (BACKUP_DIR, "cache", "saves", "renpy", "lib")]
        for nm in names:
            if nm in ("zz_arabic_rtl.rpy", "zz_arabic_rtl.rpyc"):
                os.remove(os.path.join(r, nm))
    # ملفات أُعيدت داخل تطبيق ماك (تعريب Unity داخل الملفات): نعيد توقيعه ليقبل النظام تشغيله
    apps = {rel.split(".app" + os.sep, 1)[0] + ".app" for rel in rels if ".app" + os.sep + "Contents" in rel}
    for a in apps:
        _mac_resign(os.path.join(root, a), lambda *_: None)
    # نُبقي النسخة الأصلية في مكانها لكن نعلّمها كمستعادة
    if os.path.basename(bdir) == BACKUP_DIR:
        try:
            os.replace(bdir, bdir + "_restored_%d" % int(time.time()))
        except OSError:
            pass
    return n


def forget_translations(root):
    """يحذف كل الترجمات المحفوظة لهذه اللعبة (لإعادة تعريبها من الصفر). يعيد عدد الملفات المحذوفة."""
    import glob
    n = 0
    paths = []
    for c in [root] + find_backups(root):
        paths += glob.glob(os.path.join(c, BACKUP_DIR + "*", "memory.json"))
    try:
        info = detect_game(root)
        g = info.get("game_dir")
        if g:
            paths += [_game_cache_path(g), os.path.join(g, "arabizer_ar.json")]
    except Exception:  # noqa
        pass
    paths += [_draft_path(root), refused_path(root)]
    for p in dict.fromkeys(paths):
        try:
            if os.path.isfile(p):
                os.remove(p)
                n += 1
        except OSError:
            pass
    return n


RESTORE_DIRTY = []


def restore_original(folder):
    """يعيد الملفات الأصلية من كل النسخ الاحتياطية الموجودة في المجلد أو حوله."""
    del RESTORE_DIRTY[:]
    n = 0
    roots = find_backups(folder)
    # Sentry APP-6 (SiNiSistar 2 على الماك): منع الكتابة كان يوقف الاسترجاع في منتصفه، فنفحص كل الملفات أولاً
    for root in roots:
        _check_writable(os.path.join(root, os.path.relpath(f, d)) for d in _backup_dirs(root) for f in _walk_backup_files(d))
    for root in roots:
        n += _restore_one(root)
    return n


