# @arabizer-part indent=0
# ---------------- خطوط عربية للعبة Unreal لا تُقرأ خطوطها (أرشيف مشفّر الفهرس) ----------------
# الترجمة أثناء اللعب تضع النص العربي، وخطوط اللعبة بلا حروف عربية فيظهر فراغاً. خطوط Unreal ملفات ‎.ufont‎ تُقرأ
# بمسارها عند أول استعمال، فملف بالمسار نفسه في أرشيف ‎*_P.pak‎ يحل محلها. المسارات تكتبها إضافتنا من داخل اللعبة
# (fonts.txt)، فلا حاجة لفتح الأرشيف الأصلي. الخط البديل يُضبط ليأخذ مكان خط اللعبة بلا أن يكسر تخطيطها.
# كل ما هنا جُرّب على DRAGON QUEST III HD-2D على جهاز المستخدم (2026-12-27).

_GF = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl/"
UE_GAME_FONTS = {  # خطوط متغيرة الوزن برخصة OFL. upem أكبر = حروف أصغر؛ dy رفع خط الكتابة (ذيول الحروف)
    "naskh": {"title": "Noto Naskh Arabic", "file": "NotoNaskhArabic-wght.ttf", "upem": 950, "dy": 80,
              "url": _GF + "notonaskharabic/NotoNaskhArabic%5Bwght%5D.ttf",
              "sha256": "67b5a525a661b607971fbd3f96a81b89d3a768e74534fca84f18ac97e6fab72f"},
    "cairo": {"title": "Cairo", "file": "Cairo-slnt-wght.ttf", "upem": 1120, "dy": 50,
              "url": _GF + "cairo/Cairo%5Bslnt%2Cwght%5D.ttf",
              "sha256": "667c987182391c91f4e57a2f455b1794fb5e3ee6ca4ef3383e86bb690fa9c964"},
}
UE_GAME_FONT_DEFAULT = "naskh"
UE_GAME_FONT_VER = "2"  # يُرفع حين يتغير الضبط فيُعاد بناء أرشيف الخطوط
UE_FONTS_PAK = "zz_arabizer_fonts_P.pak"
# خط اللعبة الياباني مربع: السطر = حجم الخط، وخط الكتابة عند 0.88 منه. نسمح للذيول العربية بـ 0.30 تحت السطر
UE_GAME_FONT_ASCENT, UE_GAME_FONT_DESCENT = 0.88, 0.30
_UE_FONT_SYMBOLS = (0x266A, 0x266B, 0x2605, 0x2606, 0x2665, 0x2661, 0x2190, 0x2191, 0x2192, 0x2193, 0x25CF, 0x25CB,
                    0x25CE, 0x25A0, 0x25A1, 0x25B2, 0x25BC, 0x25B6, 0x25C0, 0x203B, 0x2026, 0x00D7, 0x221E,
                    0x2117, 0x00A9, 0x00AE, 0x2122)  # ℗ © ® ™: سطور الحقوق في الشاشة الرئيسية
_UE_FONT_BOLD = re.compile(r"(?i)(?<!semi)(?<!demi)(bold|black|heavy)|[-_](b|eb|ub|h)$")


def ue_game_font_weight(face_name):
    """وزن الخط البديل من اسم خط اللعبة: العريض 700 وغيره 600 (النص أبيض على خلفية داكنة: الأخف يبهت)."""
    return 700 if _UE_FONT_BOLD.search(os.path.splitext(face_name)[0]) else 600


def ue_game_font_tune(font, upem, dy, symbols=None):
    """يضبط خطاً ثابت الوزن (TTFont بجدول glyf) ليأخذ مكان خط لعبة، في مكانه:
    - upem: يغيّر حجم الحروف كلها (وجداول الربط معها) بلا لمس إحداثياتها.
    - dy: يرفع خط الكتابة برفع كل الأشكال البسيطة بالمقدار نفسه (المركّبة تتبع مكوناتها، ونقاط الربط تبقى متسقة).
    - قياس السطر في hhea وOS/2، **وصندوق head مساوٍ له**: المحرك يحسب ارتفاع الصفوف من صندوق head؛ صندوق خط النسخ
      الحقيقي ضعف السطر (حركات متراكبة) فتمددت الصفوف وانقص النص حتى صُحح.
    - symbols: خط آخر تؤخذ منه رموز الحوار الناقصة (♪ ★ والأسهم)."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    glyf, hmtx, cmap = font["glyf"], font["hmtx"], font.getBestCmap()
    if symbols is not None:
        sset, scm = symbols.getGlyphSet(), symbols.getBestCmap()
        k = font["head"].unitsPerEm / symbols["head"].unitsPerEm
        for cp in _UE_FONT_SYMBOLS:
            if cp in cmap or cp not in scm:
                continue
            rec = DecomposingRecordingPen(sset)
            sset[scm[cp]].draw(rec)
            pen = TTGlyphPen(None)
            rec.replay(TransformPen(pen, (k, 0, 0, k, 0, 0)))
            name = "arabizer%04X" % cp
            glyf[name] = pen.glyph()
            hmtx[name] = (round(sset[scm[cp]].width * k), 0)
            for t in font["cmap"].tables:
                if t.isUnicode():
                    t.cmap[cp] = name
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours > 0:
            g.coordinates.translate((0, dy))
    for name in font.getGlyphOrder():
        glyf[name].recalcBounds(glyf)
    a, d = round(UE_GAME_FONT_ASCENT * upem), round(UE_GAME_FONT_DESCENT * upem)
    font["head"].unitsPerEm = upem
    font["hhea"].ascent, font["hhea"].descent, font["hhea"].lineGap = a, -d, 0
    o = font["OS/2"]
    o.sTypoAscender, o.sTypoDescender, o.sTypoLineGap, o.usWinAscent, o.usWinDescent = a, -d, 0, a, d
    font.recalcBBoxes = False
    font["head"].yMax, font["head"].yMin = a, -d
    return font


def ue_game_font(kind, weight, log=print):
    """بيانات الخط البديل مضبوطاً بوزن معين. الخط المتغير يُنزَّل مرة من مستودع Google Fonts ويُتحقق من بصمته."""
    import hashlib
    import io
    spec = UE_GAME_FONTS[kind]
    src = _cached(spec["url"], spec["file"], log)
    with open(src, "rb") as f:
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
        try:
            os.remove(src)
        except OSError:
            pass
        raise RuntimeError("ملف خط %s المحمّل لا يطابق النسخة المعتمدة؛ لم يُستخدم" % spec["title"])
    _ensure_module("fontTools", "fonttools", log)
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    vf = TTFont(io.BytesIO(raw))
    pins = {a.axisTag: (min(max(weight, a.minValue), a.maxValue) if a.axisTag == "wght" else a.defaultValue)
            for a in vf["fvar"].axes}
    font = instancer.instantiateVariableFont(vf, pins)
    sym = os.path.join(CACHE_DIR, "fonts", "DejaVuSans.ttf")
    ue_game_font_tune(font, spec["upem"], spec["dy"], TTFont(sym) if os.path.isfile(sym) else None)
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def ue_live_font_faces(mod_dir):
    """ملفات خطوط اللعبة كما كتبتها الإضافة في fonts.txt، بمسار الأرشيف («Game/Content/…/X.ufont»). خطوط المحرك
    (Engine/…: واجهة المحرك نفسه) لا تُستبدل."""
    out = []
    try:
        with open(os.path.join(mod_dir, "fonts.txt"), encoding="utf-8", errors="replace") as f:
            for ln in f:
                p = ln.strip().replace("\\", "/")
                if not p.startswith("../../../"):  # مسار المحرك النسبي من مجلد التشغيل: ‎../../../<مشروع>/Content/…‎
                    continue
                p = p[9:]
                if p.lower().endswith(".ufont") and "/Content/" in p and not p.startswith(("Engine/", "/", "..")) \
                        and "/../" not in p and p not in out:
                    out.append(p)
    except OSError:
        pass
    return sorted(out)


def ue_live_fonts_pak(root, mod_dir, log=print, kind=None):
    """يبني أرشيف الخطوط العربية للعبة من fonts.txt إن تغيّرت قائمته أو الخط المختار. يعيد True إن كُتب الآن
    (يظهر أثره من التشغيل التالي: اللعبة تحمّل الأرشيفات عند بدئها)."""
    import glob
    import hashlib
    faces = ue_live_font_faces(mod_dir)
    paks = sorted(glob.glob(os.path.join(glob.escape(root), "*", "Content", "Paks")))
    if not faces or not paks:
        return False
    # اللعبة تحمّل خطوطها عند الحاجة، فقائمة fonts.txt تختلف من تشغيل لآخر (11 ثم 12 على جهاز المستخدم) وكان
    # الأرشيف يُعاد بناؤه مع كل تشغيل. كل خط رأيناه مرة يبقى في الأرشيف.
    known = os.path.join(mod_dir, "fonts.seen")
    try:
        old = [ln for ln in open(known, encoding="utf-8").read().split("\n") if ln]
    except OSError:
        old = []
    faces = sorted(set(faces) | set(old))
    if faces != old:
        _write_text(known, "\n".join(faces) + "\n")
    kind = kind if kind in UE_GAME_FONTS else (lib_get(root) or {}).get("ue_font") or UE_GAME_FONT_DEFAULT
    kind = kind if kind in UE_GAME_FONTS else UE_GAME_FONT_DEFAULT
    key = hashlib.sha1(("%s|%s|%s" % (UE_GAME_FONT_VER, kind, "\n".join(faces))).encode("utf-8")).hexdigest()
    stamp, pak = os.path.join(mod_dir, "fonts.built"), os.path.join(paks[0], UE_FONTS_PAK)
    try:
        if os.path.isfile(pak) and open(stamp, encoding="utf-8").read().strip() == key:
            return False
    except OSError:
        pass
    by_weight = {}
    files = {}
    for p in faces:
        w = ue_game_font_weight(os.path.basename(p))
        if w not in by_weight:
            by_weight[w] = ue_game_font(kind, w, log)
        files[p] = by_weight[w]
    if not os.path.isfile(pak):
        _record_installed(root, [os.path.relpath(pak, root)])
    pak_write(pak, "../../../", files)
    _write_text(stamp, key)
    log("Unreal: خط %s العربي وُضع مكان %d من خطوط اللعبة (%s) — يظهر من التشغيل التالي"
        % (UE_GAME_FONTS[kind]["title"], len(files), UE_FONTS_PAK))
    return True


_UE_FONTS_READABLE = {}


def ue_fonts_readable(root):
    """هل تُقرأ خطوط اللعبة نفسها من أرشيفاتها على هذا الجهاز؟ فهرس مفتوح لا يكفي: خطوط DRAGON QUEST VII ظاهرة فيه
    ومضغوطة بـ Oodle. النتيجة تُحفظ لكل لعبة ما دام البرنامج مفتوحاً."""
    import glob
    if root not in _UE_FONTS_READABLE:
        seen = ok = 0
        for pak in sorted(glob.glob(os.path.join(glob.escape(root), "*", "Content", "Paks", "*.pak"))):
            if os.path.basename(pak) in (UE_FONTS_PAK, UE_PATCH):
                continue
            try:
                info = pak_open(pak)
            except Exception:  # noqa — فهرس مشفّر
                continue
            for n, e in info["files"].items():
                if not n.lower().endswith(".ufont") or _ue_full_name(info.get("mount"), n).startswith("Engine/"):
                    continue
                seen += 1
                try:
                    pak_codec(pak, info, e)
                    ok += 1
                except Exception:  # noqa
                    pass
        _UE_FONTS_READABLE[root] = bool(seen) and ok == seen
    return _UE_FONTS_READABLE[root]


def ue_needs_font_pak(root):
    """هل تحتاج اللعبة أرشيف الخط العربي (ue_live_fonts_pak)؟ نعم، إلا إن دُمجت العربية في خطوطها نفسها: يحدث ذلك مع
    كتابة أرشيف الترقيع (ue_font_patches) حين تُقرأ خطوطها. لعبة تُعرَّب أثناء اللعب فقط ليس لها أرشيف ترقيع."""
    import glob
    patched = glob.glob(os.path.join(glob.escape(root), "*", "Content", "Paks", UE_PATCH))
    return not (patched and ue_fonts_readable(root))


_UE_FONTS_JOBS = {}  # اللعبة ← {"running", "retry" (وقت أقرب محاولة بعد فشل), "seen" (بصمة fonts.txt المعالجة)}
UE_FONTS_RETRY = 300


def ue_fonts_log(root, text):
    """سطر في logs/unreal_fonts.log (يدخل التقرير): ماذا حدث لخطوط هذه اللعبة ولماذا."""
    try:
        p = os.path.join(CACHE_DIR, "logs", "unreal_fonts.log")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write("[%s] %s: %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), os.path.basename(root.rstrip("/\\")), text))
    except OSError:
        pass


def ue_live_fonts_kick(root, mod_dir):
    """يبدأ بناء أرشيف الخطوط في خيط خاص إن تغيّر fonts.txt، ولا ينتظره: حلقة الترجمة لا تتوقف على تنزيل أو تثبيت.
    الفشل يُكتب بسببه في السجل ويُعاد بعد UE_FONTS_RETRY ثانية لا في كل دورة. يعيد True إن بدأ بناءً الآن."""
    import threading
    import traceback
    try:
        st_ = os.stat(os.path.join(mod_dir, "fonts.txt"))
    except OSError:
        return False
    seen = (st_.st_mtime_ns, st_.st_size, (lib_get(root) or {}).get("ue_font"))
    job = _UE_FONTS_JOBS.setdefault(root, {"running": False, "retry": 0, "seen": None})
    if job["running"] or job["seen"] == seen or time.time() < job["retry"]:
        return False
    job["running"] = True

    def run():
        try:
            ue_live_fonts_pak(root, mod_dir, lambda m: ue_fonts_log(root, m))
            job["seen"] = seen
        except Exception as ex:  # noqa — بلا إنترنت، بلا fontTools، قرص ممتلئ…: السبب في السجل
            job["retry"] = time.time() + UE_FONTS_RETRY
            ue_fonts_log(root, "تعذر بناء أرشيف الخط العربي: %s\n%s" % (friendly_error(ex), traceback.format_exc()))
        finally:
            job["running"] = False
    threading.Thread(target=run, daemon=True).start()
    return True


def ue_game_font_prefetch(root, log=print):
    """أثناء «إعادة التعريب»: ينزّل الخط العربي ويجهّز أداة الخطوط للعبة لم تُدمج العربية في خطوطها، حيث يرى اللاعب التقدم
    والخطأ، فلا يبقى لوقت اللعب إلا البناء."""
    if not ue_needs_font_pak(root):
        return
    kind = (lib_get(root) or {}).get("ue_font")
    kind = kind if kind in UE_GAME_FONTS else UE_GAME_FONT_DEFAULT
    try:
        ue_game_font(kind, 600, log)
        log("Unreal: خط %s جاهز — يوضع مكان خطوط اللعبة بعد أول تشغيل لها" % UE_GAME_FONTS[kind]["title"])
    except Exception as ex:  # noqa
        log("Unreal: تعذر تجهيز الخط العربي (%s) — النص العربي سيظهر فارغاً حتى يُحل" % friendly_error(ex))
        ue_fonts_log(root, "تعذر تجهيز الخط: %s" % friendly_error(ex))
