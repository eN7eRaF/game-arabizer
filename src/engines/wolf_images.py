# @arabizer-part indent=0
# ================= WOLF 2.x: الكتابة المرسومة داخل صور الواجهة (أزرار البداية والقائمة) =================
# الصورة تُقرأ بقارئ الشاشة، وكل كتابة على خلفية سادة تُمسح ويُرسم مكانها العربي بلونها وحجمها. الأصل في النسخة الاحتياطية.
WOLF_IMG_MARK = "Arabizer"  # علامة داخل كل صورة نكتبها: بها يُعرف الأرشيف المعرّب من الأصلي
WOLF_IMG_SKIP = {"basicdata", "mapdata", "bgm", "bgs", "se", "voice", "mapchip", "charachip", "battleeffect", "enemygraphic"}
WOLF_IMG_ARC_MAX = 32 << 20  # أرشيف أكبر: صور مشاهد كاملة، وفكه يطول
WOLF_IMG_MAX = (640, 480)  # صورة أكبر منهما معاً خلفية أو مشهد، لا زر
WOLF_IMG_COUNT = 600
_WOLF_IMG_MEMO = {}


def _wolf_img_open(data):
    from io import BytesIO
    from PIL import Image
    return Image.open(BytesIO(data))


def _wolf_img_small(data):
    """صورة PNG بمقاس عنصر واجهة؟ من رأسها وحده."""
    import struct
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 24:
        return False
    w, h = struct.unpack(">II", data[16:24])
    return w >= 24 and h >= 12 and not (w >= WOLF_IMG_MAX[0] and h >= WOLF_IMG_MAX[1]) and w * h <= 4000000


def _wolf_img_marked(data):
    return data[:8] == b"\x89PNG\r\n\x1a\n" and b"tEXt" + WOLF_IMG_MARK.encode() in data[:4096]


def wolf_archive_arabized(path):
    """هل في الأرشيف صورة كتبناها؟"""
    try:
        st = os.stat(path)
        sig = ("ar", path, st.st_size, st.st_mtime_ns)
        if sig not in _WOLF_IMG_MEMO:
            _WOLF_IMG_MEMO[sig] = st.st_size <= WOLF_IMG_ARC_MAX * 2 and _dxa_head(path, 3) != b"" and \
                any(map(_wolf_img_marked, (dxa_read(path) or {}).values()))
        return _WOLF_IMG_MEMO[sig]
    except Exception:  # noqa — أرشيف لا يُقرأ ليس من كتابتنا
        return False


def _wolf_img_archive_ok(path):
    """أرشيف نستطيع كتابته من جديد (الإصدار 6)، وفيه صور قد تكون واجهة."""
    if os.path.splitext(os.path.basename(path))[0].lower() in WOLF_IMG_SKIP or not 48 <= os.path.getsize(path) <= WOLF_IMG_ARC_MAX:
        return False
    raw = _dxa_head(path)
    if not any(_dxa_xor(raw[:4], k, 0) == b"DX\x06\0" for k in _dxa_keys(raw, os.path.getsize(path))):
        return False
    return any(n.lower().endswith(".png") for n in dxa_read(path, names_only=True) or {})


def _wolf_img_cache(path):
    """ما قُرئ من صور هذه اللعبة (بصمة الصورة ← أسطرها): القراءة تطول، وتُعاد مع كل «تحديث التعريب»."""
    root = os.path.abspath(path)
    sep = os.sep + BACKUP_DIR + os.sep
    if sep in root:
        root = root.split(sep)[0]
    else:
        root = re.split(r"[\\/]Data[\\/]", root)[0] if re.search(r"[\\/]Data[\\/]", root) else os.path.dirname(root)
    fp = os.path.join(root, "_arabizer_work", "wolf", "images.json")
    if _WOLF_IMG_MEMO.get("fp") != fp:
        try:
            with open(fp, encoding="utf-8") as fh:
                got = json.load(fh)
        except (OSError, ValueError):
            got = {}
        _WOLF_IMG_MEMO.update(fp=fp, got=got if isinstance(got, dict) else {})
    return fp, _WOLF_IMG_MEMO["got"]


def wolf_image_ocr(png):
    """أسطر الكتابة في صورة: [{"text","x","y","w","h"}]، أو None إن لم يكن على الجهاز قارئ."""
    be = screen_backend()[0]
    return None if be is None else ocr_lines(png, be)


def wolf_image_lines(path, images):
    """{الاسم: [[النص، x، y، w، h]]} لصور فيها كتابة تُترجم. الصورة الصغيرة تُكبَّر ضعفين على خلفية محايدة ليقرأها القارئ."""
    import hashlib
    import tempfile
    from PIL import Image
    fp, got = _wolf_img_cache(path)
    out, new = {}, 0
    for name, data in images:
        key = hashlib.sha1(data).hexdigest()
        if key not in got:
            try:
                im = _wolf_img_open(data).convert("RGBA")
            except Exception:  # noqa — صورة تالفة
                got[key] = []
                continue
            bg = Image.new("RGBA", im.size, (70, 70, 80, 255))
            bg.alpha_composite(im)
            k = 2 if max(im.size) <= 1000 else 1
            fd, tmp = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            try:
                bg.convert("RGB").resize((im.width * k, im.height * k)).save(tmp)
                lines = wolf_image_ocr(tmp)
            except Exception:  # noqa — قارئ تعطّل في هذه الصورة: تُعاد في المرة القادمة
                continue
            finally:
                os.remove(tmp)
            if lines is None:
                return {}
            got[key] = [[t, r["x"] / k, r["y"] / k, r["w"] / k, r["h"] / k] for t, r in _wolf_img_join(lines)]
            new += 1
        if got[key]:
            out[name] = got[key]
    if new:
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        _write_text(fp, json.dumps(got, ensure_ascii=False))
    return out


def _wolf_img_join(lines):
    """كلمات على السطر نفسه بينها مسافة قصيرة نص واحد («New» و«Game»). الأرقام والحروف المفردة تبقى في الصورة."""
    rows = []
    for ln in sorted(lines, key=lambda r: (r["y"] + r["h"] / 2, r["x"])):
        r = next((r for r in rows if abs(r["y"] + r["h"] / 2 - ln["y"] - ln["h"] / 2) < 0.4 * r["h"]
                  and -0.3 * r["h"] <= max(ln["x"] - r["x"] - r["w"], r["x"] - ln["x"] - ln["w"]) < 0.8 * r["h"]), None)
        if r is None:
            rows.append(dict(ln))
            continue
        a, b = sorted((r, ln), key=lambda q: q["x"])
        x, y = a["x"], min(a["y"], b["y"])
        r.update(text=a["text"].strip() + " " + b["text"].strip(), w=b["x"] + b["w"] - x, h=max(a["y"] + a["h"], b["y"] + b["h"]) - y, x=x, y=y)
    out = []
    for r in sorted(rows, key=lambda q: (q["y"], q["x"])):
        t = re.sub(r"(?<=[^\W\d_])/(?=[^\W\d_])", " / ", clean_ocr(r["text"]))  # «Save/Load» كلمتان لا مسار ملف
        if ocr_worth(t) and looks_translatable(t):
            out.append((t, r))
    return out


def _px_far(a, b):
    """فرق لونين مع الشفافية: لون بكسل شفاف لا يُرى."""
    return max(abs(a[i] * a[3] - b[i] * b[3]) // 255 for i in range(3)) + abs(a[3] - b[3]) // 2


def _wolf_img_ink(px, size, box):
    """الكتابة على خلفية سادة أفقياً: {"box": حدودها، "fill"، "stroke"، "free": (يسار، يمين، فوق، تحت) الفراغ حولها،
    "bg": لون الخلفية في كل صف}، أو None إن كان خلفها رسم لا يُمسح بلا أثر."""
    import collections
    W, H = size
    x, y, w, h = box
    mx, my = max(3, h * 0.25), max(2, h * 0.18)
    x0, y0, x1, y1 = (int(max(0, x - mx)), int(max(0, y - my)), int(min(W, x + w + mx)), int(min(H, y + h + my)))
    if x1 - x0 < 6 or y1 - y0 < 6:
        return None
    left, right = {}, {}
    for r in range(y0, y1):
        left[r], right[r] = px[x0, r], px[x1 - 1, r]
    if sum(_px_far(left[r], right[r]) > 40 for r in left) > 0.1 * len(left):
        return None
    ink = {(c, r) for r in range(y0, y1) for c in range(x0, x1) if min(_px_far(px[c, r], left[r]), _px_far(px[c, r], right[r])) > 28}
    if len(ink) < 12 or len(ink) > 0.75 * (x1 - x0) * (y1 - y0):
        return None
    cols, rows = [c for c, _ in ink], [r for _, r in ink]
    bx = (min(cols), min(rows), max(cols) + 1, max(rows) + 1)
    edge = sum(1 for c, r in ink if r in (y0, y1 - 1))
    if edge > 0.5 * (x1 - x0):  # إطار أو خط يقطع المكان: يُرسم فوقه فيتلف
        return None
    near = ((1, 0), (-1, 0), (0, 1), (0, -1))
    total, outer = collections.Counter(), collections.Counter()
    for c, r in ink:
        if px[c, r][3] > 200:
            k = tuple(v >> 5 for v in px[c, r][:3])
            total[k] += 1
            outer[k] += any((c + a, r + b) not in ink for a, b in near)
    big = [k for k, n in total.items() if n >= 0.12 * sum(total.values())]
    if not big or sum(total[k] for k in big) < 0.3 * len(ink):  # حروف متدرجة الألوان: شعار مرسوم
        return None
    mean = lambda k: tuple(sum(v[i] for v in vs) // len(vs) for i in range(3)) if (  # noqa: E731
        vs := [px[p] for p in ink if tuple(v >> 5 for v in px[p][:3]) == k and px[p][3] > 200]) else None
    fk = min(big, key=lambda k: (outer[k] / total[k], -total[k]))
    fill = mean(fk)
    sk = max(total, key=lambda k: outer[k])
    stroke = mean(sk) if max(abs(a - b) for a, b in zip(mean(sk), fill)) > 110 else None
    same = lambda c, a, b: all(_px_far(px[c, r], left[r]) <= 28 for r in range(a, b, max(1, (b - a) // 12)))  # noqa: E731
    lo, hi = bx[0], bx[2]
    while lo > 0 and same(lo - 1, bx[1], bx[3]):
        lo -= 1
    while hi < W and same(hi, bx[1], bx[3]):
        hi += 1
    top, bot, ref = bx[1], bx[3], left[bx[1]]
    flat = lambda r, q: all(_px_far(px[c, r], q) <= 28 for c in range(bx[0], bx[2], max(1, (bx[2] - bx[0]) // 16)))  # noqa: E731
    while top > 0 and bx[1] - top < h and flat(top - 1, ref):
        top -= 1
    ref = left[bx[3] - 1]
    while bot < H and bot - bx[3] < h and flat(bot, ref):
        bot += 1
    return {"box": bx, "fill": fill, "stroke": stroke, "free": (bx[0] - lo, hi - bx[2], bx[1] - top, bot - bx[3]), "area": (x0, y0, x1, y1), "ink": ink,
            "left": left, "right": right}


def _wolf_img_erase(px, ink):
    """كل بكسل كتابة (وما يلاصقها من حواف مخففة) يأخذ لون خلفية صفه."""
    x0, y0, x1, y1 = ink["area"]
    spots = {(c + a, r + b) for c, r in ink["ink"] for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)}
    for c, r in spots:
        if x0 <= c < x1 and y0 <= r < y1:
            k = (c - x0) / max(1, x1 - 1 - x0)
            px[c, r] = tuple(int(round(a * (1 - k) + b * k)) for a, b in zip(ink["left"][r], ink["right"][r]))


def _wolf_img_font(ttf, size):
    from PIL import ImageFont
    return ImageFont.truetype(ttf, size, layout_engine=ImageFont.Layout.BASIC)  # النص مشكَّل ومرتّب للرسم من اليسار


def _wolf_img_fit(ink, src, text, ttf):
    """(أكبر حجم خط يسع المكان، المرساة): حرف الألف بارتفاع الحرف الكبير في الأصل، والعرض داخل الخلفية السادة."""
    x0, y0, x1, y1 = ink["box"]
    fl, fr, ft, fb = ink["free"]
    cap = (y1 - y0) * (0.78 if re.search(r"[gjpqy,]", src) else 1.0)
    centered = abs(fl - fr) <= 0.2 * (fl + fr + x1 - x0)
    room = (x1 - x0) + (2 * min(fl, fr) * 0.8 if centered else min(fr * 0.5, 0.25 * (x1 - x0)))
    tall = (y1 - y0) + 2 * min(ft, fb) * 0.9
    size = max(8, int(cap * 1.5))
    while size > 7:
        f = _wolf_img_font(ttf, size)
        alef = f.getbbox("\ufe8d", anchor="ls")
        bb = f.getbbox(text, anchor="ls")
        if -alef[1] <= cap * 1.08 and bb[2] - bb[0] <= room and bb[3] - bb[1] <= max(tall, cap):
            break
        size -= 1
    return size, centered, cap


def _wolf_img_draw(im, ink, text, ttf, size, centered, cap):
    from PIL import Image, ImageDraw
    x0, y0, x1, _y1 = ink["box"]
    f = _wolf_img_font(ttf, size)
    bb = f.getbbox(text, anchor="ls")
    x = (x0 + x1) / 2 - (bb[0] + bb[2]) / 2 if centered else x0 - bb[0]
    y = y0 + cap / 2 - (bb[1] + bb[3]) / 2  # وسط الكلمة كلها: «خروج» تنزل حروفها تحت السطر
    y = min(max(y, -bb[1]), im.height - bb[3])
    for color, sw in ((ink["stroke"], max(1, round(size / 16))), (ink["fill"], 0)):
        if color:
            m = Image.new("L", im.size, 0)
            ImageDraw.Draw(m).text((x, y), text, font=f, fill=255, anchor="ls", stroke_width=sw)
            layer = Image.new("RGBA", im.size, color + (255,))
            layer.putalpha(m)
            im.alpha_composite(layer)


def wolf_images_draw(images, lines, tr, ttf):
    """يرسم الترجمات في الصور: {الاسم: بايتات PNG}. tr: ‎{"اسم|رقم السطر": نص مشكَّل}‎. صور بمقاس واحد واسم واحد عدا رقمه (أزرار قائمة)
    حروفها بحجم واحد."""
    from io import BytesIO
    from PIL import PngImagePlugin
    jobs, sizes, out = [], {}, {}
    for name, rows in lines.items():
        if not any(tr.get("%s|%d" % (name, i)) for i in range(len(rows))):
            continue
        im = _wolf_img_open(images[name]).convert("RGBA")
        px = im.load()
        for i, (src, x, y, w, h) in enumerate(rows):
            t = tr.get("%s|%d" % (name, i))
            ink = _wolf_img_ink(px, im.size, (x, y, w, h)) if t else None
            if ink:
                t = " ".join(t.split())
                size, centered, cap = _wolf_img_fit(ink, src, t, ttf)
                group = (re.sub(r"\d+", "", name), im.size, round(cap / 6))
                sizes[group] = min(size, sizes.get(group, size))
                jobs.append((name, im, ink, t, group, centered, cap))
    for name, im, ink, *_rest in jobs:
        _wolf_img_erase(im.load(), ink)
    for name, im, ink, t, group, centered, cap in jobs:
        _wolf_img_draw(im, ink, t, ttf, sizes[group], centered, cap)
        out[name] = im
    meta = PngImagePlugin.PngInfo()
    meta.add_text(WOLF_IMG_MARK, VERSION)
    for name, im in out.items():
        buf = BytesIO()
        im.save(buf, "PNG", pnginfo=meta)
        out[name] = buf.getvalue()
    return out


class _AnyId:
    def __contains__(self, _eid):
        return True


class WolfImageHandler(Handler):
    """أرشيف صور ‎.wolf‎، أو صورة PNG وحدها في لعبة مفكوكة."""
    name = "WOLF RPG Editor (صور)"
    one_line = _AnyId()

    @staticmethod
    def _images(path):
        if path.lower().endswith(".png"):
            with open(path, "rb") as fh:
                got = {os.path.basename(path): fh.read()}
        else:
            got = {n: d for n, d in (dxa_read(path) or {}).items() if n.lower().endswith(".png")}
        return {n: d for n, d in got.items() if _wolf_img_small(d)}

    def extract(self, path):
        im = self._images(path)
        return [("%s|%d" % (n, i), r[0]) for n, rows in wolf_image_lines(path, sorted(im.items())[:WOLF_IMG_COUNT]).items()
                for i, r in enumerate(rows)]

    def write(self, path, out_path, tr):
        images = self._images(path)
        ttf = _rgss_font()[0]
        new = wolf_images_draw(images, wolf_image_lines(path, sorted(images.items())[:WOLF_IMG_COUNT]), tr, ttf) if tr and ttf else {}
        if path.lower().endswith(".png"):
            data = new.get(os.path.basename(path))
            if data is None:
                with open(path, "rb") as fh:
                    data = fh.read()
            with open(out_path + ".tmp", "wb") as o:
                o.write(data)
            os.replace(out_path + ".tmp", out_path)
        else:
            dxa_repack(path, out_path, new.get)


def wolf_image_files(root, log=print):
    """ملفات الصور التي فيها كتابة تُترجم: أرشيفات ‎Data/*.wolf‎، وصور المجلدات المفكوكة. النسخة الاحتياطية تُجدَّد إن حدّثت
    اللعبة أرشيفها بعدها."""
    if not _ensure_module("PIL", "pillow", log) or screen_backend()[0] is None:
        log("WOLF: كتابة الصور تبقى كما هي (لا قارئ للصور على هذا الجهاز)")
        return []
    data, out, h = os.path.join(root, "Data"), [], WolfImageHandler()
    cands = [a for d in (data, root) for a in sorted(glob.glob(os.path.join(glob.escape(d), "*.wolf")))
             if os.path.basename(a).lower() != "data.wolf"]
    for d in sorted(os.listdir(data)) if os.path.isdir(data) else ():
        if d.lower() not in WOLF_IMG_SKIP and os.path.isdir(os.path.join(data, d)):
            cands += _walk_files(os.path.join(data, d), (".png",))[:WOLF_IMG_COUNT]
    for p in cands:
        try:
            if p.lower().endswith(".wolf") and not _wolf_img_archive_ok(p):
                continue
            b = os.path.join(root, BACKUP_DIR, os.path.relpath(p, root))
            ours = _has_arabic_file(p)
            if os.path.isfile(b) and not ours and not _wolf_same_file(p, b):
                os.remove(b)  # تحديث اللعبة بدّل الملف: أصله الجديد هو الذي في مكانه
            src = b if os.path.isfile(b) else p if not ours else _clean_original(root, os.path.relpath(p, root), p)
            if src and not _has_arabic_file(src) and h.extract(src):
                out.append(p)
        except Exception as ex:  # noqa — أرشيف واحد لا يوقف التعريب
            log("WOLF: تُركت صور %s كما هي (%s)" % (os.path.basename(p), friendly_error(ex)))
    log("WOLF: %d ملف صور فيه كتابة تُترجم" % len(out))
    return out


def _wolf_same_file(a, b):
    import filecmp
    return filecmp.cmp(a, b, shallow=False)


def wolf_images_drop(root):
    """قبل تركيب باتش أو إزالته: أرشيفات الصور المعرّبة تعود كما كانت، فيُقارن الباتش بملفات اللعبة نفسها. True إن تغيّر شيء."""
    changed = False
    for d in ("Data", ""):
        for b in glob.glob(os.path.join(glob.escape(os.path.join(root, BACKUP_DIR, d)), "*.wolf")):
            p = os.path.join(root, d, os.path.basename(b))
            if os.path.splitext(os.path.basename(b))[0] in WOLF2_ARCS + ("Data",) or not os.path.isfile(p):
                continue
            if wolf_archive_arabized(p):
                os.replace(b, p)
                changed = True
            else:
                os.remove(b)
    return changed
